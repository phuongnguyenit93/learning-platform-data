# Kiểm thử adapter dữ liệu với cơ sở dữ liệu thực, ràng buộc, rollback và dọn tài nguyên khi thất bại

> **Trọng tâm bài học:** Dùng adapter thật trên tệp SQLite tạm để kiểm chứng ràng buộc, commit, rollback và vòng đời tài nguyên bằng trạng thái dữ liệu quan sát được. **Nguyên tắc cốt lõi:** Một exception chưa đủ chứng minh thao tác an toàn; cần kiểm tra dữ liệu còn lại, trạng thái giao dịch và việc đóng kết nối ở cả đường thành công lẫn thất bại.

## Mục tiêu học tập

- Phân biệt lỗi mà mock phát hiện được với lỗi cần một bộ máy cơ sở dữ liệu thật.
- Thiết lập fixture có lược đồ, khóa ngoại và vòng đời xác định.
- Chứng minh dữ liệu đã commit tồn tại sau khi mở kết nối mới.
- Kiểm tra `UNIQUE`, `NOT NULL`, `CHECK`, khóa ngoại và tính nguyên tử của thao tác nhiều câu lệnh.
- Chứng minh rollback không để lại bản ghi dở dang, đồng thời kiểm tra kết nối được đóng khi thao tác thất bại.
- Xác định giới hạn bằng chứng khi hệ quản trị triển khai thực tế không phải SQLite.

## Bối cảnh và phạm vi

Trong ứng dụng Python, adapter dữ liệu chuyển thao tác của ứng dụng thành câu lệnh mà cơ sở dữ liệu hiểu, rồi chuyển kết quả hoặc lỗi trở lại cho lớp gọi. Một adapter có thể được dùng từ công cụ dòng lệnh, dịch vụ web WSGI/ASGI hoặc tác vụ nền. Dù được gọi ở đâu, nó vẫn phải giữ đúng ràng buộc dữ liệu, ranh giới giao dịch và trách nhiệm giải phóng tài nguyên.

Bài này xây dựng kiểm thử tích hợp với **SQLite thật, chạy cục bộ trên tệp tạm riêng cho từng ca kiểm thử**. Không dùng máy chủ ngoài, tài khoản thật, dữ liệu sản xuất hay kết nối mạng. Dữ liệu chỉ là mặt hàng giả định và sự kiện ghi nhận tương ứng.

Mã mẫu dùng Python 3.11 trở lên và chỉ thư viện chuẩn: `sqlite3`, `unittest`, `tempfile`, `pathlib`, `contextlib`. Lệnh chạy trong phần sản phẩm mẫu là hướng dẫn cho người học, không phải báo cáo rằng bộ kiểm thử đã được chạy trong môi trường của bạn.

## 1. Tại sao mock chưa đủ?

Một unit test có thể gán cho `cursor.execute()` một giá trị trả về và kiểm tra rằng adapter gọi nó. Điều đó hữu ích để kiểm tra cách ánh xạ dữ liệu hoặc điều phối nhánh xử lý, nhưng không chứng minh câu SQL thực thi được.

| Điều cần kiểm tra | Mock đơn lẻ có đủ không? | Bằng chứng từ cơ sở dữ liệu thật |
|---|---|---|
| Chọn nhánh xử lý khi không tìm thấy mặt hàng | Thường đủ ở lớp nghiệp vụ | Adapter thực sự trả về trạng thái “không có” đúng hợp đồng |
| Cú pháp SQL, tên bảng, thứ tự tham số | Không | Câu lệnh chạy trên lược đồ thật |
| Trùng mã mặt hàng | Không | Bộ máy từ chối theo ràng buộc `UNIQUE` |
| Ghi sự kiện với khóa ngoại không tồn tại | Không | Khóa ngoại được bật và thực sự có hiệu lực |
| Câu lệnh thứ hai lỗi sau câu lệnh thứ nhất thành công | Không | Không còn thay đổi một phần sau rollback |
| Không rò rỉ kết nối khi lỗi | Chỉ kiểm tra được việc gọi mock | Kết nối thật không còn sử dụng được sau khi phạm vi sở hữu kết thúc |

Kiểm thử tích hợp không thay thế toàn bộ unit test. Nó bổ sung bằng chứng ở đúng ranh giới Python ↔ trình điều khiển ↔ cơ sở dữ liệu. Tránh viết một bài kiểm tra chỉ khẳng định “SQLite có hỗ trợ `UNIQUE`”; nên gọi **phương thức adapter mà ứng dụng sẽ dùng**, rồi kiểm tra cả lỗi và trạng thái dữ liệu còn lại.

## 2. Định nghĩa hợp đồng trước khi viết kiểm thử

Ví dụ có hai bảng:

```text
items
  id, sku, label, quantity
    │
    └── item_events.item_id
          id, item_id, description
```

Hợp đồng của `ItemAdapter.create_item()`:

1. Thêm một mặt hàng với mã `sku`, nhãn và số lượng ban đầu.
2. Thêm một sự kiện mô tả việc tạo mặt hàng.
3. Hai lần ghi thuộc **một giao dịch**: hoặc cả hai cùng tồn tại, hoặc không có lần ghi nào của lời gọi đó tồn tại.
4. Chỉ trả về ID sau khi commit thành công.
5. Khi vi phạm ràng buộc, ví dụ đơn giản này để nguyên `sqlite3.IntegrityError` cho lớp gọi nhận biết.
6. Adapter mượn kết nối; bên tạo kết nối chịu trách nhiệm đóng nó.

`append_event()` là một thao tác độc lập, cũng có giao dịch riêng. Nó không được tạo sự kiện mồ côi. `find_item()` trả về một tuple đã đọc xong hoặc `None`, không trả cursor còn phụ thuộc vào kết nối đang mở.

Để ranh giới giao dịch không mơ hồ, mẫu này **không cho phép giao dịch lồng nhau**. Nếu một use case cần gọi nhiều adapter trong cùng một giao dịch lớn hơn, nên chuyển quyền sở hữu giao dịch lên một Unit of Work. Không để mỗi adapter tự commit làm phá vỡ tính nguyên tử của use case đó.

### Các ràng buộc cần quan sát

| Ràng buộc | Đầu vào kiểm thử | Trạng thái mong đợi sau lỗi |
|---|---|---|
| `UNIQUE(items.sku)` | Tạo lại cùng SKU | Bản ghi cũ không đổi, không thêm sự kiện |
| `NOT NULL(items.label)` | `label=None` | Không có mặt hàng hoặc sự kiện mới |
| `CHECK(items.quantity >= 0)` | Số lượng `-1` | Không có lần ghi mới |
| `CHECK(length(trim(description)) > 0)` | Mô tả sự kiện rỗng | Mặt hàng vừa chèn trước đó cũng bị rollback |
| `FOREIGN KEY(item_id)` | Ghi sự kiện cho ID chưa tồn tại | Không có sự kiện mồ côi |

Các đầu vào sai ở đây chỉ là fixture thông thường để chứng minh ràng buộc hoạt động trong môi trường do mình kiểm soát.

## 3. Thiết kế fixture an toàn và độc lập

Fixture không chỉ là vài bản ghi mẫu. Nó gồm nơi lưu dữ liệu, lược đồ, cấu hình kết nối, dữ liệu khởi tạo và cách dọn dẹp.

### Tệp riêng cho từng ca

Mỗi test tạo một `TemporaryDirectory` và một tệp `adapter-test.sqlite3` bên trong. Khi mở kết nối mới tới cùng đường dẫn trong test đó, chúng vẫn nhìn thấy cùng cơ sở dữ liệu. Test khác có thư mục khác, nên không phụ thuộc thứ tự chạy và không tranh nhau dữ liệu.

Dùng tệp thay vì `:memory:` trong bài này có chủ đích: với cách dùng SQLite thông thường, mỗi kết nối tới `:memory:` có cơ sở dữ liệu riêng. Một test “đóng rồi mở lại” có thể vô tình tạo một cơ sở dữ liệu mới, chứ không kiểm tra dữ liệu đã commit trước đó.

Không lấy đường dẫn kiểm thử từ biến môi trường của ứng dụng. Không có nhánh “nếu thiếu cấu hình test thì dùng database mặc định”. Tệp đích được tạo ngay bên trong thư mục tạm của test. Nhờ đó, việc chạy kiểm thử không thể trỏ nhầm sang tệp dữ liệu thật do một cấu hình còn sót lại.

### Bật khóa ngoại trên từng kết nối

Với SQLite, không được suy ra khóa ngoại đang được thi hành chỉ vì lược đồ có chữ `REFERENCES`. Hàm mở kết nối phải bật `PRAGMA foreign_keys = ON` **trước khi bắt đầu giao dịch**, rồi đọc lại để xác nhận. Thiết lập này phải áp dụng cho từng kết nối mới, không chỉ kết nối tạo lược đồ.

### Tách giao dịch khỏi vòng đời kết nối

```mermaid
flowchart TD
    A["Tạo thư mục tạm riêng và đăng ký cleanup"] --> B["Tạo lược đồ rồi đóng kết nối setup"]
    B --> C["Mở kết nối test và xác nhận khóa ngoại"]
    C --> D["BEGIN và gọi adapter thật"]
    D --> E{"Hai lần ghi và COMMIT thành công?"}
    E -->|Có| F["Đóng kết nối ghi và mở kết nối mới"]
    F --> G["Kiểm tra dữ liệu đã commit và quan hệ"]
    E -->|Không| H["ROLLBACK nếu còn giao dịch và ném lại lỗi"]
    H --> I["Đóng kết nối và kiểm tra dữ liệu còn lại"]
    G --> J["Đóng mọi kết nối rồi dọn thư mục tạm"]
    I --> J
```

`with connection:` của `sqlite3` không đồng nghĩa với đóng kết nối. Ví dụ dưới đây dùng một context manager riêng để đóng kết nối, và SQL giao dịch tường minh để tránh dựa vào thời điểm trình điều khiển tự mở giao dịch.

## 4. Sản phẩm mẫu: bộ kiểm thử adapter tự chứa

Kịch bản là một ứng dụng quản lý mặt hàng giả định. Với cơ sở dữ liệu trống, lời gọi `create_item("FIXTURE-A", "Hộp mẫu A", 3, "Khởi tạo dữ liệu thử")` phải tạo đúng một mặt hàng và một sự kiện tham chiếu ID được trả về. Sau khi đóng và mở lại kết nối, SKU, nhãn, số lượng và nội dung sự kiện vẫn phải khớp. Ở nhánh ngoại lệ, mô tả sự kiện `""` làm lần ghi thứ hai thất bại; cả mặt hàng vừa ghi trước đó cũng phải biến mất sau rollback.

Sản phẩm đầu ra là một tệp Python chứa lược đồ, adapter, helper giao dịch và tám test độc lập. Các lựa chọn thiết kế quan trọng:

1. **Tệp tạm thay cho cơ sở dữ liệu dùng chung:** Cho phép mở kết nối mới để chứng minh commit mà vẫn cách ly từng test và tránh dữ liệu thật.
2. **Adapter mượn kết nối, helper sở hữu giao dịch:** Tách rõ rollback khỏi đóng kết nối; caller có thể kiểm tra trạng thái sạch sau lỗi rồi mới kết thúc phạm vi sở hữu.
3. **Làm sai riêng một ràng buộc ở mỗi ca:** Giúp xác định test đạt vì đúng nguyên nhân, không vì một dữ kiện sai khác vô tình chặn trước.
4. **Kiểm tra cả lỗi và trạng thái sau lỗi:** Phát hiện commit sớm, dữ liệu một phần hoặc giao dịch còn mở mà phép kiểm tra exception đơn thuần bỏ sót.

Lưu toàn bộ khối sau vào `test_item_adapter.py` trong một thư mục thực hành riêng. Trong dự án thật, các hàm kết nối và adapter thường nằm trong mã nguồn ứng dụng, còn test import chúng. Đặt chung ở đây để người học có thể đọc trọn ranh giới được kiểm tra.

```python
import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager
from pathlib import Path


SCHEMA = """
CREATE TABLE items (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL CHECK (length(trim(label)) > 0),
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

CREATE TABLE item_events (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES items(id),
    description TEXT NOT NULL CHECK (length(trim(description)) > 0)
);
"""


def statement(conn, sql, params=()):
    """Chạy một câu lệnh; không để cursor thoát khỏi phạm vi này."""
    with closing(conn.execute(sql, params)) as cursor:
        return cursor.lastrowid


def one(conn, sql, params=()):
    """Đọc một hàng đã được vật chất hóa, rồi đóng cursor."""
    with closing(conn.execute(sql, params)) as cursor:
        return cursor.fetchone()


@contextmanager
def open_database(path):
    # isolation_level=None: không dùng BEGIN ngầm của sqlite3.
    # Các giao dịch bên dưới dùng SQL BEGIN/COMMIT/ROLLBACK tường minh.
    conn = sqlite3.connect(str(path), isolation_level=None, timeout=1.0)
    try:
        statement(conn, "PRAGMA foreign_keys = ON")
        if one(conn, "PRAGMA foreign_keys")[0] != 1:
            raise RuntimeError("Không bật được khóa ngoại cho kết nối test")
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn):
    if conn.in_transaction:
        raise RuntimeError("Ví dụ này không cho phép giao dịch lồng nhau")

    statement(conn, "BEGIN")
    try:
        yield
        statement(conn, "COMMIT")
    except BaseException as original:
        # Bao gồm cả lỗi khi COMMIT, nếu giao dịch vẫn còn hoạt động.
        try:
            if conn.in_transaction:
                statement(conn, "ROLLBACK")
        except sqlite3.Error:
            # Không thay lỗi gốc bằng lỗi dọn dẹp. Kết nối rollback lỗi
            # không được đưa trở lại sử dụng như một kết nối khỏe mạnh.
            original.add_note("Rollback thất bại; đã yêu cầu đóng kết nối.")
            try:
                conn.close()
            except sqlite3.Error:
                original.add_note("Đóng kết nối cũng báo lỗi sqlite3.")
        raise


class ItemAdapter:
    def __init__(self, conn):
        self._conn = conn

    def create_item(self, sku, label, quantity, event_text):
        with transaction(self._conn):
            item_id = statement(
                self._conn,
                "INSERT INTO items(sku, label, quantity) VALUES (?, ?, ?)",
                (sku, label, quantity),
            )
            statement(
                self._conn,
                "INSERT INTO item_events(item_id, description) VALUES (?, ?)",
                (item_id, event_text),
            )
        # Chỉ đến đây nếu cả hai INSERT và COMMIT đều thành công.
        return item_id

    def append_event(self, item_id, description):
        with transaction(self._conn):
            statement(
                self._conn,
                "INSERT INTO item_events(item_id, description) VALUES (?, ?)",
                (item_id, description),
            )

    def find_item(self, sku):
        return one(
            self._conn,
            "SELECT id, sku, label, quantity FROM items WHERE sku = ?",
            (sku,),
        )


def counts(conn):
    return (
        one(conn, "SELECT COUNT(*) FROM items")[0],
        one(conn, "SELECT COUNT(*) FROM item_events")[0],
    )


class ItemAdapterIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="item-adapter-test-")
        # Đăng ký ngay: cleanup vẫn chạy nếu phần setup tiếp theo bị lỗi.
        self.addCleanup(self.tmp.cleanup)
        self.db_path = Path(self.tmp.name) / "adapter-test.sqlite3"
        with open_database(self.db_path) as conn:
            # Chỉ có SQL lược đồ hằng, không ghép dữ liệu đầu vào.
            with closing(conn.executescript(SCHEMA)):
                pass

    def test_commit_survives_reconnect_and_success_closes_connection(self):
        with open_database(self.db_path) as conn:
            adapter = ItemAdapter(conn)
            item_id = adapter.create_item(
                "FIXTURE-A", "Hộp mẫu A", 3, "Khởi tạo dữ liệu thử"
            )
            self.assertIsInstance(item_id, int)
            self.assertFalse(conn.in_transaction)

        # Phạm vi sở hữu đã kết thúc: kết nối cũ phải thực sự đóng.
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")

        # Không chỉ đọc lại bằng cùng kết nối vừa ghi.
        with open_database(self.db_path) as reopened:
            self.assertEqual(
                ItemAdapter(reopened).find_item("FIXTURE-A"),
                (item_id, "FIXTURE-A", "Hộp mẫu A", 3),
            )
            self.assertEqual(counts(reopened), (1, 1))
            self.assertEqual(
                one(
                    reopened,
                    "SELECT item_id, description FROM item_events",
                ),
                (item_id, "Khởi tạo dữ liệu thử"),
            )

    def test_unique_sku_preserves_previously_committed_rows(self):
        with open_database(self.db_path) as conn:
            adapter = ItemAdapter(conn)
            original_id = adapter.create_item(
                "FIXTURE-A", "Bản gốc", 3, "Tạo bản gốc"
            )
            with self.assertRaises(sqlite3.IntegrityError):
                adapter.create_item("FIXTURE-A", "Bản trùng", 9, "Không lưu")
            self.assertFalse(conn.in_transaction)
            self.assertEqual(counts(conn), (1, 1))
            self.assertEqual(
                adapter.find_item("FIXTURE-A"),
                (original_id, "FIXTURE-A", "Bản gốc", 3),
            )

    def test_null_label_is_rejected_without_partial_rows(self):
        with open_database(self.db_path) as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                ItemAdapter(conn).create_item(
                    "FIXTURE-A", None, 3, "Không lưu"
                )
            self.assertFalse(conn.in_transaction)
            self.assertEqual(counts(conn), (0, 0))

    def test_negative_quantity_is_rejected_without_partial_rows(self):
        with open_database(self.db_path) as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                ItemAdapter(conn).create_item(
                    "FIXTURE-A", "Hộp mẫu A", -1, "Không lưu"
                )
            self.assertFalse(conn.in_transaction)
            self.assertEqual(counts(conn), (0, 0))

    def test_foreign_key_blocks_orphan_event(self):
        with open_database(self.db_path) as conn:
            self.assertEqual(one(conn, "PRAGMA foreign_keys"), (1,))
            self.assertIsNone(
                one(conn, "SELECT id FROM items WHERE id = ?", (999,))
            )
            with self.assertRaises(sqlite3.IntegrityError):
                ItemAdapter(conn).append_event(999, "Sự kiện thử")
            self.assertFalse(conn.in_transaction)
            self.assertEqual(counts(conn), (0, 0))

    def test_second_insert_failure_rolls_back_first_and_allows_retry(self):
        with open_database(self.db_path) as conn:
            adapter = ItemAdapter(conn)
            with self.assertRaises(sqlite3.IntegrityError):
                # INSERT items hợp lệ; INSERT item_events vi phạm CHECK.
                adapter.create_item("FIXTURE-A", "Hộp mẫu A", 3, "")
            self.assertFalse(conn.in_transaction)
            self.assertIsNone(adapter.find_item("FIXTURE-A"))
            self.assertEqual(counts(conn), (0, 0))

            # Cùng SKU và cùng kết nối: rollback phải trả lại trạng thái sạch.
            item_id = adapter.create_item(
                "FIXTURE-A", "Hộp mẫu A", 3, "Thử lại hợp lệ"
            )
            self.assertEqual(counts(conn), (1, 1))
            self.assertEqual(adapter.find_item("FIXTURE-A")[0], item_id)

        with open_database(self.db_path) as reopened:
            self.assertEqual(counts(reopened), (1, 1))

    def test_failure_propagates_closes_connection_and_leaves_no_rows(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with open_database(self.db_path) as conn:
                ItemAdapter(conn).create_item(
                    "FIXTURE-A", "Hộp mẫu A", 3, ""
                )

        # Không bắt và nuốt lỗi bên trong phạm vi mở kết nối.
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")
        with open_database(self.db_path) as reopened:
            self.assertEqual(counts(reopened), (0, 0))
            # Một thao tác mới vẫn làm việc trên cùng tệp sau lỗi trước đó.
            ItemAdapter(reopened).create_item(
                "FIXTURE-B", "Hộp mẫu B", 1, "Tạo sau lỗi"
            )
            self.assertEqual(counts(reopened), (1, 1))

    def test_non_database_failure_rolls_back_and_closes_connection(self):
        # Mô phỏng lỗi điều phối Python bên trong giao dịch, không giả lỗi DB.
        with self.assertRaisesRegex(RuntimeError, "Lỗi thử có kiểm soát"):
            with open_database(self.db_path) as conn:
                with transaction(conn):
                    statement(
                        conn,
                        "INSERT INTO items(sku, label, quantity) VALUES (?, ?, ?)",
                        ("FIXTURE-A", "Hộp mẫu A", 3),
                    )
                    raise RuntimeError("Lỗi thử có kiểm soát")

        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")
        with open_database(self.db_path) as reopened:
            self.assertEqual(counts(reopened), (0, 0))


if __name__ == "__main__":
    unittest.main()
```

Chạy tại thư mục chứa tệp thực hành:

```bash
python -m unittest -v test_item_adapter
```

Có tám ca kiểm thử. Kết quả đúng là cả tám đều đạt và tiến trình kết thúc với mã thành công. Nếu có lỗi setup, lỗi đó phải làm test thất bại, không được đổi thành “bỏ qua” để bảng kết quả trông xanh. Không cần tải gói hay mở dịch vụ ngoài để chạy ví dụ này.

## 5. Đọc bằng chứng của từng nhóm kiểm thử

### Commit không phải chỉ là đọc lại trên cùng kết nối

Một kết nối có thể đọc thấy thay đổi chưa commit của chính nó. Vì vậy, test chỉ `INSERT` rồi `SELECT` ngay trên cùng kết nối vẫn có thể đạt dù adapter quên commit.

Ca thành công ở trên đóng kết nối ghi, mở kết nối mới tới cùng tệp rồi kiểm tra:

- Đúng SKU, nhãn, số lượng và ID đã trả về.
- Có một sự kiện, tham chiếu đúng mặt hàng và có đúng nội dung.
- Không còn giao dịch đang mở sau lời gọi adapter.

Đây là bằng chứng về commit và khả năng đọc lại sau khi nối lại trong điều kiện kiểm thử bình thường, **không phải** bằng chứng về độ bền khi mất điện hoặc tiến trình bị dừng cưỡng bức.

Không mặc định ID phải là `1`, không dựa vào ID tăng liên tiếp sau rollback. Test chỉ dùng ID do adapter trả về và kiểm tra quan hệ dữ liệu.

### Mỗi test ràng buộc chỉ làm sai một điều

Ở test `NOT NULL`, SKU là duy nhất, số lượng hợp lệ và mô tả sự kiện hợp lệ; chỉ nhãn là `None`. Ở test `CHECK` số lượng, mọi dữ kiện khác vẫn hợp lệ. Cách này giảm khả năng test đạt vì một ràng buộc khác đã chặn trước.

Chỉ bắt `sqlite3.IntegrityError`, không bắt `Exception` chung chung. Lỗi gõ sai tên bảng thường là lỗi lập trình, không được tính là kiểm thử ràng buộc thành công. Không khẳng định nguyên văn thông báo lỗi SQLite vì chi tiết thông báo có thể khác giữa phiên bản. Nếu ứng dụng có tầng ánh xạ lỗi, test thêm lỗi công khai như `DuplicateSku` và không ánh xạ mọi `IntegrityError` thành lỗi trùng SKU.

Ràng buộc và kiểm tra nghiệp vụ không hoàn toàn thay thế nhau. `CHECK(quantity >= 0)` bảo vệ bất biến số lượng không âm ở tầng lưu trữ; nó không tự chứng minh mọi đầu vào Python đã có kiểu dữ liệu hay ý nghĩa nghiệp vụ đúng. SQLite có quy tắc kiểu riêng, nên không dùng lược đồ ví dụ để suy ra hành vi ép kiểu của hệ quản trị khác.

### Lỗi phải xảy ra sau một lần ghi hợp lệ

Test trùng SKU làm hỏng ngay câu lệnh đầu, nên chưa đủ để chứng minh nguyên tử của hai lần ghi. Ca `test_second_insert_failure_rolls_back_first_and_allows_retry` cố ý để:

```text
BEGIN
  INSERT items                 → hợp lệ
  INSERT item_events với ""    → vi phạm CHECK
ROLLBACK
```

Điều quan trọng không chỉ là có exception. Sau exception phải không còn mặt hàng, không còn sự kiện và không còn giao dịch mở. Lần thử lại cùng SKU kiểm tra rằng lần ghi dở dang trước đó không còn chiếm mã đó, và kết nối vẫn sử dụng được sau một rollback bình thường.

Ngược lại, test trùng SKU bảo đảm rollback **không xóa dữ liệu đã commit từ lời gọi trước**. Rollback chỉ hủy giao dịch hiện tại, không phải khôi phục cơ sở dữ liệu về trạng thái rỗng ban đầu của test.

### Lỗi Python cũng phải đi qua đường dọn dẹp

Không phải mọi thất bại đều là `sqlite3.Error`. Một bước điều phối có thể ném `RuntimeError` sau khi đã ghi dữ liệu. Ca cuối kiểm tra trực tiếp helper giao dịch trong tình huống đó. Nó không giả vờ đây là một nhánh API mới của adapter; mục đích là kiểm tra thành phần quản lý giao dịch mà adapter đang dùng.

`except BaseException` trong helper chỉ làm rollback rồi **ném lại lỗi gốc**, không nuốt cả tín hiệu ngắt. Nếu rollback gặp lỗi SQLite, kết nối bị loại bỏ thay vì được sử dụng tiếp. Ghi chú lỗi dùng `add_note()` để không thay thế lỗi ban đầu bằng lỗi cleanup.

Các test trong ví dụ chưa cưỡng bức lỗi của chính `ROLLBACK` hoặc `close()`. Với hệ thống có pool hoặc trình điều khiển khác, cần kiểm thử riêng cách đánh dấu kết nối hỏng, giữ nguyên nguyên nhân lỗi và đóng/trả kết nối theo hợp đồng của thư viện đó. Đừng diễn giải một nhánh xử lý có trong mã thành bằng chứng rằng nhánh ấy đã được kiểm thử.

## 6. Dọn tài nguyên khi thất bại

Cần phân biệt các lớp dọn dẹp:

| Tài nguyên/trạng thái | Ai sở hữu trong ví dụ? | Khi thành công | Khi thất bại |
|---|---|---|---|
| Giao dịch | `transaction()` | Commit | Rollback nếu còn hoạt động |
| Cursor | `statement()`, `one()`, phạm vi tạo lược đồ | Đóng khi dùng xong | `closing()` vẫn đóng |
| Kết nối | `open_database()` | Đóng trong `finally` | Vẫn đóng trong `finally` |
| Tệp SQLite và thư mục tạm | Fixture của từng test | `addCleanup()` xóa | Cleanup vẫn được gọi kể cả khi setup sau đăng ký bị lỗi |

Thứ tự đúng là kết thúc giao dịch, đóng cursor/kết nối, rồi dọn thư mục. Đừng xóa tệp dữ liệu khi kết nối vẫn được giữ mở; một số hệ điều hành có thể cho phép xóa tên tệp đang mở, trong khi hệ điều hành khác từ chối. Vì vậy “xóa tệp được” không phải bằng chứng đáng tin rằng kết nối đã đóng. Mẫu kiểm tra trực tiếp việc kết nối cũ từ chối `SELECT 1`.

`TemporaryDirectory` dọn cả những tệp phụ trong thư mục tạm nếu SQLite tạo chúng. Không liệt kê một mẫu tên rộng bên ngoài thư mục test để xóa tệp journal hoặc WAL. Không dùng `sleep()` để chờ tài nguyên tự biến mất. Nếu cleanup báo lỗi, coi đó là tín hiệu tài nguyên chưa được giải phóng đúng hoặc môi trường có vấn đề; đừng tắt cảnh báo để che đi.

Trong ứng dụng web hoặc tác vụ nền, phạm vi sở hữu thường là một request hoặc một job. Nếu dùng pool, “giải phóng” có thể là trả kết nối đã sạch về pool, chứ không đóng socket vật lý. Khi đó phải kiểm tra rằng giao dịch cũ không theo kết nối sang request/job tiếp theo. Bộ kiểm thử SQLite trong bài chỉ chứng minh vòng đời kết nối trực tiếp, không kiểm thử một pool chưa có trong ví dụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ `SELECT` bằng kết nối vừa ghi rồi kết luận đã commit | Kết nối thấy thay đổi chưa commit của chính nó; adapter thiếu commit vẫn có thể đạt | Đóng kết nối ghi, mở kết nối mới tới cùng tệp và đối chiếu nội dung lẫn quan hệ |
| Chỉ chờ `IntegrityError` rồi kết thúc test | Adapter có thể đã commit mặt hàng trước khi thêm sự kiện lỗi | Sau lỗi kiểm tra cả hai bảng, dữ liệu cũ và `conn.in_transaction`; thử lại dữ kiện hợp lệ |
| Mọi test dùng một tệp cố định | Dữ liệu và giao dịch của test trước gây phụ thuộc thứ tự hoặc tranh chấp khi chạy song song | Tạo `TemporaryDirectory` riêng trong mỗi `setUp()` và đăng ký `addCleanup()` ngay |
| Dùng `with conn:` rồi xem như đã đóng kết nối | Context manager của kết nối quản lý giao dịch, không bảo đảm đóng kết nối | Đặt `conn.close()` trong `finally` của bên sở hữu; xác nhận kết nối cũ từ chối `SELECT 1` |
| Tạo `REFERENCES` nhưng không bật khóa ngoại trên kết nối mới | Khai báo lược đồ chưa đủ bảo đảm SQLite thi hành khóa ngoại | Đặt `PRAGMA foreign_keys = ON` trước giao dịch trên từng kết nối và đọc lại giá trị `1` |
| Bắt `Exception` trong test vi phạm ràng buộc | Lỗi tên bảng hoặc lỗi điều phối cũng có thể làm test đạt sai | Chỉ mong đợi `sqlite3.IntegrityError`, giữ các dữ kiện còn lại hợp lệ và đối chiếu hậu trạng thái |
| Mock chính phương thức adapter trong integration test | SQL và ranh giới giao dịch cần kiểm tra bị bỏ qua | Gọi adapter thật trên lược đồ thật; dành mock cho unit test của lớp gọi |
| Dùng kết quả SQLite để kết luận tương thích hệ quản trị khác | Kiểu dữ liệu, khóa và mức cô lập có thể khác, tạo bảo đảm vượt quá bằng chứng | Ghi rõ phạm vi SQLite; dự án dùng bộ máy khác cần bộ test hợp đồng riêng trên môi trường được phép |

### Những cách viết test dễ tạo cảm giác an toàn giả

#### Bọc toàn bộ test trong giao dịch rồi rollback ở cuối

Cách này có thể tăng tốc một số bộ test, nhưng không phù hợp để chứng minh adapter thực sự commit. Nếu adapter dùng chung kết nối hoặc tự commit, fixture có thể bị phá vỡ; nếu fixture giữ thay đổi chưa commit, test có thể không phát hiện lỗi thiếu commit. Khi cần kiểm tra hợp đồng commit, dùng cơ sở dữ liệu tách biệt và đọc bằng kết nối mới như trong bài.

Nếu dự án có fixture dùng savepoint, cần hiểu thư viện quản lý giao dịch ra sao và giữ riêng các test kiểm chứng commit thực. Không giả định một savepoint fixture có cùng ý nghĩa với giao dịch ở ranh giới ứng dụng.

#### Chỉ kiểm tra exception, không kiểm tra dữ liệu

Một adapter có thể chèn mặt hàng, commit quá sớm rồi mới gặp lỗi thêm sự kiện. Test chỉ đợi `IntegrityError` vẫn đạt, dù dữ liệu đã dở dang. Kiểm tra số dòng, nội dung, quan hệ và khả năng đọc lại là phần bắt buộc của kiểm thử rollback.

#### Dùng chung cơ sở dữ liệu cho nhiều test

Test có thể đạt khi chạy một mình nhưng hỏng khi chạy cả bộ do SKU đã tồn tại, còn transaction mở hoặc các ca chạy song song dùng cùng tệp. Tạo tài nguyên theo từng ca và không dựa vào thứ tự phương thức. Chạy lặp lại bộ test không được làm tăng dữ liệu tồn dư hay yêu cầu xóa tay.

#### Thay adapter thật bằng mock trong integration test

Mock `ItemAdapter.create_item()` khiến test bỏ qua toàn bộ SQL đang cần kiểm tra. Hãy gọi adapter thật. Mock có thể dùng ở unit test của lớp gọi; nó không phải bằng chứng rằng ràng buộc và rollback của adapter đúng.

#### Dùng SQLite để tuyên bố tương thích mọi hệ quản trị

SQLite là một bộ máy thật, nhưng không phải PostgreSQL, MySQL hay hệ quản trị mà ứng dụng có thể sẽ dùng. Khác biệt bao gồm kiểu dữ liệu, cách xử lý thời gian, collation, cú pháp upsert, mức cô lập, khóa, lỗi deadlock và migration.

Nếu ứng dụng triển khai với hệ quản trị khác, giữ một bộ kiểm thử hợp đồng tương đương trên **đúng bộ máy và lược đồ triển khai**, trong môi trường kiểm thử riêng được cho phép. Kiểm tra migration thực thay vì chỉ dùng bản DDL chép tay. Bài này không cấu hình hay kết nối máy chủ đó. Cũng không kiểm thử đồng thời hoặc giả định `timeout=1.0` là một chiến lược retry đúng cho sản phẩm.

## 7. Đưa vào dự án Python và quy trình phát hành

Một cách chia lớp hợp lý:

```text
Lớp nghiệp vụ / handler CLI, HTTP, job
    ↓ gọi hợp đồng lưu trữ
Adapter dữ liệu
    ↓ SQL có tham số
Quản lý giao dịch và kết nối
    ↓
SQLite cục bộ trong bộ kiểm thử này
```

Khi tách mã mẫu vào dự án:

1. Để code kết nối, transaction và adapter trong package ứng dụng. Test import chúng, không duy trì một “adapter dành riêng cho test” có hành vi khác.
2. Dùng cùng cách tạo lược đồ hoặc migration với ứng dụng nếu có thể. Lược đồ hằng trong ví dụ giúp bài tự chứa, nhưng có nguy cơ lệch nếu sao chép lâu dài.
3. Giữ test tích hợp trong một nhóm rõ ràng. Chạy chúng cùng unit test trước khi đóng gói/phát hành; không loại khỏi quy trình chỉ vì chúng dùng bộ máy thật.
4. Dùng đường dẫn tạm độc lập khi chạy song song. Không chia sẻ một tệp chỉ vì các test cùng thuộc một module.
5. Khi lỗi, ghi tên test, bước thất bại, loại exception và trạng thái mong đợi/thực tế. Không đưa dữ liệu người dùng hoặc thông tin kết nối nhạy cảm vào thông báo.

Đối với ứng dụng ASGI dùng trình điều khiển bất đồng bộ, không bê nguyên các lời gọi SQLite đồng bộ này vào event loop rồi xem đó là thiết kế bất đồng bộ. Hợp đồng cần giữ vẫn là nguyên tử, lỗi rõ ràng, rollback và giải phóng tài nguyên; cách mở, `await`, hủy tác vụ và trả kết nối cần được kiểm thử theo driver thực tế.

## Bài thực hành

Chỉ sử dụng tệp SQLite tạm do fixture tạo và dữ liệu giả định tương tự ví dụ.

1. **Biên của ràng buộc nhãn:** Trên fixture trống, gọi `create_item("SPACE-A", "   ", 2, "Tạo thử")`. Viết test chỉ ra loại exception, tên ràng buộc liên quan, số dòng của hai bảng và trạng thái giao dịch sau lỗi.
2. **Đọc lại hai sự kiện:** Tạo `("EVENT-A", "Hộp sự kiện", 2, "Khởi tạo")`, rồi gọi `append_event(item_id, "Kiểm kê")`. Đóng kết nối và mở lại. Viết test khẳng định còn một mặt hàng, hai sự kiện cùng tham chiếu `item_id`, với nội dung lần lượt `"Khởi tạo"`, `"Kiểm kê"` khi sắp xếp theo ID sự kiện.
3. **Thiết kế cập nhật nguyên tử:** Bổ sung `rename_item(sku, new_label, event_text="Đổi nhãn")`; việc tìm mặt hàng, đổi nhãn và thêm sự kiện thuộc cùng một giao dịch. Không có SKU thì ném `LookupError`, không ghi sự kiện. Từ fixture có `("RENAME-A", "Nhãn cũ", 2, "Khởi tạo")`, viết ba test độc lập: đổi sang `"Nhãn mới"`, đổi SKU `"MISSING-A"`, và đổi nhãn thành `"   "`. Mỗi test phải đối chiếu nhãn, sự kiện và giao dịch; nhánh thành công phải đọc lại bằng kết nối mới.
4. **Rollback sau UPDATE và dọn tài nguyên:** Trong fixture riêng có `("ROLLBACK-A", "Nhãn gốc", 2, "Khởi tạo")`, dùng hợp đồng `rename_item()` ở bài 3 để đổi sang `"Nhãn tạm"` nhưng truyền `event_text=""`. Viết test để lỗi thoát khỏi phạm vi `open_database()`. Đầu ra cần chứng minh là `IntegrityError`, kết nối cũ đã đóng, kết nối mới vẫn thấy `"Nhãn gốc"`, chỉ một sự kiện `"Khởi tạo"` và không có giao dịch bỏ dở. Bài này tự tạo dữ liệu, không dùng kết quả chạy bài 3.

Không sửa adapter để bỏ qua ràng buộc chỉ nhằm làm test đạt. Không thử dữ liệu trên cơ sở dữ liệu làm việc hoặc tệp chưa được fixture tạo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Dùng `assertRaises(sqlite3.IntegrityError)` quanh lời gọi, sau đó khẳng định `counts(conn) == (0, 0)` và `conn.in_transaction` là `False`. Nhãn khoảng trắng bị `CHECK(length(trim(label)) > 0)` từ chối; `NOT NULL` không tự cấm chuỗi rỗng hoặc khoảng trắng. Các trường khác đều hợp lệ nên test nhắm đúng ràng buộc này.
2. Giữ lại ID do `create_item()` trả về; sau hai thao tác và khi mở lại, khẳng định `counts(reopened) == (1, 2)`. Đọc `SELECT item_id, description FROM item_events ORDER BY id`, vật chất hóa toàn bộ kết quả trước khi đóng cursor rồi so với `[(item_id, "Khởi tạo"), (item_id, "Kiểm kê")]`. Sắp xếp tường minh tránh dựa vào thứ tự tự nhiên của SQL, còn kết nối mới kiểm tra dữ liệu đã commit.
3. Có thể thêm phương thức dưới đây vào `ItemAdapter`. Trường hợp thành công phải còn nhãn `"Nhãn mới"`, số lượng `2`, một mặt hàng và hai sự kiện, gồm sự kiện `"Đổi nhãn"`. Trường hợp thiếu SKU phải ném `LookupError`; nhãn cũ và sự kiện khởi tạo vẫn nguyên. Nhãn khoảng trắng phải ném `IntegrityError` và cũng giữ dữ liệu cũ. Cả ba ca đều khẳng định `conn.in_transaction` là `False` sau lời gọi hoặc sau khối bắt lỗi. Mỗi test tự tạo mặt hàng ban đầu, không nối tiếp nhau.

```python
def rename_item(self, sku, new_label, event_text="Đổi nhãn"):
    with transaction(self._conn):
        row = one(
            self._conn,
            "SELECT id FROM items WHERE sku = ?",
            (sku,),
        )
        if row is None:
            raise LookupError("Không tìm thấy mặt hàng")
        item_id = row[0]
        statement(
            self._conn,
            "UPDATE items SET label = ? WHERE id = ?",
            (new_label, item_id),
        )
        statement(
            self._conn,
            "INSERT INTO item_events(item_id, description) VALUES (?, ?)",
            (item_id, event_text),
        )
```

4. Trước tiên commit mặt hàng và sự kiện khởi tạo trong phạm vi setup riêng của test. Sau đó đặt `assertRaises(sqlite3.IntegrityError)` **bên ngoài** `with open_database(self.db_path)`, bên trong gọi `rename_item("ROLLBACK-A", "Nhãn tạm", "")`. `UPDATE` hợp lệ nhưng sự kiện vi phạm `CHECK`, vì vậy rollback phải phục hồi nhãn gốc, không xóa dữ liệu đã commit trước đó. Sau khi lỗi thoát ra, `conn.execute("SELECT 1")` phải ném `ProgrammingError`. Mở kết nối mới để kiểm tra nhãn `"Nhãn gốc"`, `counts == (1, 1)`, sự kiện duy nhất là `"Khởi tạo"`; trong cấu hình giao dịch tường minh của bài, kết nối mới có `in_transaction == False`. Nếu muốn kiểm tra cả kết nối gây lỗi đã hết giao dịch **trước khi đóng**, bổ sung một test riêng bắt lỗi bên trong phạm vi mở kết nối; không đọc `in_transaction` trên kết nối đã đóng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đọc dữ liệu trên chính kết nối vừa ghi chưa chứng minh commit? Có chứng minh được độ bền khi mất điện bằng cách đóng rồi mở kết nối không?
2. `with conn:` và `with open_database(path):` khác nhau ở trách nhiệm dọn dẹp nào trong ví dụ?
3. Vì sao phải bật rồi đọc lại `PRAGMA foreign_keys` trên từng kết nối, trước giao dịch?
4. Test trùng SKU và test lỗi sự kiện ở lần ghi thứ hai cung cấp hai loại bằng chứng khác nhau như thế nào?
5. Vì sao xóa được tệp SQLite chưa phải bằng chứng kết nối đã đóng?
6. Tại sao chỉ mong đợi `IntegrityError` thay vì bắt mọi `Exception`, và tại sao không so khớp nguyên văn thông báo lỗi?
7. Tám test SQLite đạt có chứng minh được adapter chạy đúng với mọi hệ quản trị và pool kết nối không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Một kết nối thấy thay đổi chưa commit của chính nó; cần quan sát từ kết nối mới tới cùng tệp sau khi kết nối ghi đóng. Cách đó chỉ chứng minh đọc lại sau nối lại bình thường, không mô phỏng hay chứng minh độ bền khi mất điện.
2. Context manager sẵn có của `sqlite3.Connection` commit hoặc rollback giao dịch phù hợp nhưng không đóng kết nối. `open_database()` trong bài bật khóa ngoại và đóng kết nối trong `finally`; helper `transaction()` mới sở hữu ranh giới giao dịch tường minh.
3. Việc thi hành khóa ngoại là cấu hình theo kết nối, không được bảo đảm chỉ bởi `REFERENCES`. Bật trong lúc giao dịch đang mở không có hiệu lực như mong muốn; đọc lại trước `BEGIN` giúp fixture thất bại rõ ràng nếu cấu hình chưa đúng.
4. Trùng SKU ở lần ghi đầu kiểm tra dữ liệu đã commit từ trước không bị thay đổi. Lỗi ở lần ghi thứ hai chứng minh lần ghi thứ nhất của chính lời gọi đó bị hủy, nên cần cả hai để kiểm tra đúng phạm vi rollback.
5. Hệ điều hành khác nhau xử lý tệp đang mở khác nhau; có nơi cho phép xóa tên tệp dù kết nối vẫn tồn tại. Kiểm tra kết nối cũ từ chối truy vấn phản ánh vòng đời kết nối trực tiếp hơn.
6. Bắt quá rộng có thể tính một lỗi lập trình như sai tên bảng là test ràng buộc đạt. Loại exception và trạng thái dữ liệu là hợp đồng ổn định hơn câu chữ thông báo có thể thay đổi giữa các phiên bản SQLite.
7. Không. Bằng chứng chỉ thuộc SQLite, lược đồ và các nhánh đã chạy; kiểu dữ liệu, mức cô lập và hợp đồng trả kết nối về pool có thể khác. Pool cũng chưa xuất hiện trong mã mẫu nên chưa được kiểm thử.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi test tự tạo tệp SQLite trong thư mục tạm riêng, không đọc đường dẫn cơ sở dữ liệu của ứng dụng.
- [ ] Cleanup thư mục được đăng ký ngay khi tạo và chạy sau khi mọi kết nối đã đóng.
- [ ] Mỗi kết nối bật khóa ngoại trước `BEGIN` và xác nhận giá trị đọc lại bằng `1`.
- [ ] Test gọi adapter thật và dùng lược đồ đúng với mã nguồn cần kiểm tra.
- [ ] Ca thành công đọc lại nội dung và quan hệ bằng kết nối mới tới cùng tệp.
- [ ] Các test `UNIQUE`, `NOT NULL`, `CHECK` và khóa ngoại chỉ thay một dữ kiện thành không hợp lệ.
- [ ] Ca lỗi ở lần ghi thứ hai xác nhận không có dữ liệu một phần và không còn giao dịch mở.
- [ ] Ca trùng SKU xác nhận dữ liệu đã commit từ lời gọi trước không bị rollback mất.
- [ ] Có phép kiểm tra kết nối cũ đã đóng ở cả đường thành công và đường lỗi; không suy ra từ việc xóa tệp.
- [ ] Cursor không thoát khỏi phạm vi sở hữu, lỗi không bị nuốt và cleanup không bị bỏ qua để làm kết quả xanh.
- [ ] Kết quả mô tả rõ phạm vi SQLite, không tuyên bố đã kiểm thử pool, lỗi rollback/close hoặc độ bền khi mất điện.
- [ ] Khi người học chạy bộ test nhiều lần hoặc chạy độc lập từng ca, không cần xóa tay dữ liệu tồn dư.

## Kết luận

Một kiểm thử adapter có giá trị không dừng ở “SQL chạy không lỗi”. Nó chứng minh hợp đồng: dữ liệu đúng sau commit, dữ liệu không dở dang sau lỗi, ràng buộc thực sự được thi hành và tài nguyên được giải phóng đúng người, đúng thời điểm. SQLite trên tệp tạm cung cấp một môi trường thật, nhỏ và kiểm soát được để luyện các kỹ năng đó; kết quả chỉ nên được diễn giải trong phạm vi bộ máy và các nhánh đã được kiểm thử.

## Tài liệu tham khảo

- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu điều khiển giao dịch, `isolation_level`, context manager của kết nối và các lớp exception; lưu ý khác biệt theo phiên bản Python.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): Tra cứu cách bật khóa ngoại trên từng kết nối, điều kiện có hiệu lực của pragma và hành vi kiểm tra quan hệ.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): Tra cứu `BEGIN`, `COMMIT`, `ROLLBACK` và giới hạn của giao dịch lồng nhau.
- [Python — unittest](https://docs.python.org/3/library/unittest.html): Tra cứu `setUp()`, `addCleanup()`, `assertRaises()` và cách biểu diễn một test thất bại thay vì bỏ qua lỗi setup.
- [Python — tempfile](https://docs.python.org/3/library/tempfile.html): Tra cứu vòng đời `TemporaryDirectory`, cleanup và các lưu ý khi tài nguyên vẫn đang mở.
