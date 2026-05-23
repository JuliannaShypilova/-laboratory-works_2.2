import sys
import os
import unittest
import sqlite3

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from app import WarehouseDBIO

class TestWarehouseSystem(unittest.TestCase):
    def setUp(self):
        # Створюємо ізольовану тестову базу на диску, де з'єднання не будуть зникати
        self.test_db = "test_warehouse.db"
        self.io = WarehouseDBIO(db_name=self.test_db)

    def tearDown(self):
        # Видаляємо тимчасовий файл тестової бази, щоб після тестів усе залишалося чистим
        if os.path.exists(self.test_db):
            try:
                os.remove(self.test_db)
            except OSError:
                pass

    def test_add_and_cascade_read(self):
        #Тест: Перевірка коректності додавання партії та каскадної побудови об'єктів
        self.io.write_new_batch(
            p_name="Тестовий Монітор 24",
            c_name="Тестова Електроніка",
            quantity="10 шт",
            building="1",
            section="А",
            shelf="5"
        )

        categories = self.io.read_warehouse(search_name="Тестовий")

        self.assertEqual(len(categories), 1)
        self.assertEqual(categories[0].name, "Тестова Електроніка")
        self.assertEqual(categories[0].products[0].name, "Тестовий Монітор 24")
        self.assertEqual(categories[0].products[0].batches[0].quantity, "10 шт")
        self.assertEqual(categories[0].products[0].batches[0].shelf, "5")

    def test_release_goods_to_status(self):
        # Перевірка маркування партії як відпущеної без її видалення з бази
        self.io.write_new_batch("Тестовий Сік", "Тестові Продукти", "15 шт", "2", "Б", "1")

        categories = self.io.read_warehouse(search_name="Тестовий Сік")
        batch_id = categories[0].products[0].batches[0].id

        success, msg = self.io.release_batch_completely(batch_id)

        self.assertTrue(success)
        self.assertEqual(msg, "Успішно відпущено")

        categories_after = self.io.read_warehouse(search_name="Тестовий Сік")
        current_qty = categories_after[0].products[0].batches[0].quantity

        self.assertIn("Відпущено", current_qty)


if __name__ == "__main__":
    unittest.main()