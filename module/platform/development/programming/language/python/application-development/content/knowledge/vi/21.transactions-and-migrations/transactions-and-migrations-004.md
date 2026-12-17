# Phối hợp nhiều thay đổi qua unit of work và kiểm chứng rollback khi một bước thất bại

> **Trọng tâm bài học:** Phối hợp giảm kho, tạo đơn và ghi sự kiện trong một unit of work, rồi chứng minh rollback bằng lỗi xảy ra sau các lần ghi hợp lệ. **Nguyên tắc cốt lõi:** Các repository phải dùng cùng giao dịch, chỉ công bố thành công sau commit và kiểm tra dữ liệu đã lưu bằng một kết nối độc lập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định tập thay đổi nào phải thành công hoặc thất bại cùng nhau.
- Tách trách nhiệm giữa application service, repository và unit of work.
- Kiểm chứng các repository tham gia cùng một kết nối và một giao dịch.
- Truyền ngoại lệ qua ranh giới giao dịch đúng cách, thay vì vô tình commit dữ liệu dở dang.
- Viết kiểm thử tích hợp gây lỗi sau khi đã có ghi dữ liệu, rồi kiểm tra trạng thái bằng kết nối mới.
- Phân tích giới hạn của rollback với HTTP, email, hàng đợi và các cơ sở dữ liệu khác.

Một ca sử dụng thường sửa nhiều nơi: tạo đơn, giảm tồn kho và ghi sự kiện nghiệp vụ. Nếu mỗi bước tự `commit`, ứng dụng có thể lưu một đơn hàng nhưng chưa trừ kho, hoặc đã trừ kho nhưng chưa có đơn. Việc từng câu lệnh SQL chạy đúng không bảo đảm toàn bộ ca sử dụng đúng.

**Unit of work (UoW)** đặt các thay đổi thuộc cùng một quyết định nghiệp vụ vào một ranh giới giao dịch. Chúng cùng được commit hoặc cùng bị rollback. Bài này xây dựng một ví dụ Python dùng `sqlite3` trong thư viện chuẩn, sau đó dùng cơ sở dữ liệu tạm để chứng minh rằng lỗi ở bước cuối không để lại các thay đổi của những bước trước.

Trong phát triển ứng dụng Python, ranh giới này hữu ích cho công cụ dòng lệnh, HTTP API và tác vụ nền. Dù được gọi từ đâu, một hàm nghiệp vụ vẫn nên có cùng quy tắc lưu dữ liệu; bộ điều hợp CLI, WSGI hoặc ASGI không cần tự triển khai lại quy tắc giao dịch.

Ví dụ chỉ thao tác với dữ liệu giả trong SQLite cục bộ. Không cần dịch vụ mạng, tài khoản, máy chủ cơ sở dữ liệu hay thư viện bên ngoài. Các tệp mã trong bài là gợi ý để người học tự tạo trong một thư mục thực hành riêng.

## Từ bất biến nghiệp vụ đến ranh giới giao dịch

Giả sử một ứng dụng nhận yêu cầu tạo đơn cho một mã hàng. Một lần xử lý thành công phải thực hiện đủ ba thay đổi:

1. Giảm số lượng còn bán được trong `inventory`.
2. Thêm đơn vào `orders`.
3. Ghi sự kiện `order.created` vào `audit_events` để có dấu vết kiểm tra.

Bất biến cần giữ là:

> Không tồn tại một phần kết quả của lần tạo đơn: hoặc cả việc giữ hàng, đơn hàng và sự kiện được lưu, hoặc không thay đổi nào của lần đó được lưu.

Giả sử kho đang có 10 sản phẩm. Nếu giữ 3 sản phẩm xong nhưng ghi sự kiện thất bại, kết quả sau rollback phải vẫn là 10 sản phẩm, không có đơn mới và không có sự kiện mới. Không được “chữa” bằng cách xóa tất cả đơn hàng hoặc cộng lại một số lượng đoán trước; những dữ liệu đã commit từ trước phải còn nguyên.

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| Application service | Điều phối một ca sử dụng và chọn phạm vi nguyên tử | Để tầng HTTP quyết định từng lần commit của nghiệp vụ |
| Repository | Đọc, ghi dữ liệu theo mục đích rõ ràng | Tự mở giao dịch và commit từng phương thức |
| Unit of work | Mở giao dịch, cung cấp các repository dùng chung tài nguyên, kết thúc giao dịch | Chứa toàn bộ quy tắc nghiệp vụ |
| Cơ sở dữ liệu | Thực thi giao dịch và các ràng buộc dữ liệu | Thay thế mọi kiểm tra đầu vào và chính sách nghiệp vụ |

UoW là cách tổ chức mã, không phải một cơ chế giao dịch mới đứng ngoài cơ sở dữ liệu. Nếu hai repository tự mở hai kết nối riêng thì đặt chúng vào cùng một đối tượng Python vẫn chưa tạo ra tính nguyên tử.

### Chọn ranh giới theo ca sử dụng

Với ví dụ này, một lần gọi `create_order` là một UoW. Không mở giao dịch suốt vòng đời tiến trình web, và không chia giao dịch thành “một transaction cho mỗi bảng”.

Giữ giao dịch ngắn: kiểm tra hình dạng đầu vào trước khi mở giao dịch; đọc và ghi dữ liệu liên quan trong giao dịch; trả kết quả thành công sau khi commit. Không chờ người dùng nhập tiếp hoặc gọi dịch vụ mạng trong khi giữ giao dịch mở.

UoW cũng không tự giải quyết mọi vấn đề đồng thời. Quy tắc “không bán quá tồn kho” còn cần câu lệnh ghi có điều kiện, khóa hoặc cơ chế kiểm soát xung đột thích hợp với cơ sở dữ liệu đang dùng.

## Quy ước của unit of work trong ví dụ

Có hai giao diện UoW thường gặp:

- **Commit tường minh:** application service gọi `work.commit()`; thoát khối mà chưa commit thì rollback.
- **Commit khi thoát bình thường:** không có lỗi thì commit; có lỗi thì rollback.

Bài này chọn cách thứ hai và dùng nhất quán. Với giao diện này, việc bắt rồi nuốt lỗi ngay bên trong khối `with` có thể khiến UoW tưởng công việc đã thành công. Đây là điểm phải hiểu trước khi dùng.

Vòng đời mong muốn:

```mermaid
flowchart TD
    A["Kiểm tra đầu vào hợp lệ"] --> B["Mở kết nối và BEGIN"]
    B --> C["Giữ hàng có điều kiện"]
    C --> D["Ghi đơn"]
    D --> E["Ghi sự kiện"]
    E --> F["COMMIT"]
    F -->|Thành công| G["Đóng kết nối"]
    G --> H["Trả kết quả thành công"]
    C -->|Lỗi| R["ROLLBACK các thay đổi chưa commit"]
    D -->|Lỗi| R
    E -->|Lỗi| R
    F -->|Lỗi| R
    R --> S["Đóng kết nối lỗi"]
    S --> T["Truyền ngoại lệ ra tầng gọi"]
```

Sơ đồ mô tả nhánh xử lý sau khi đầu vào hợp lệ và mở giao dịch thành công; nếu `BEGIN` thất bại, `__enter__` đóng kết nối rồi ném lại lỗi, không chạy các bước nghiệp vụ.

Mỗi UoW chỉ dùng một lần. Nó sở hữu kết nối; các repository chỉ mượn kết nối đó. Không chia sẻ UoW giữa các request, luồng hoặc tác vụ bất đồng bộ.

Trong ví dụ, kết nối dùng `isolation_level=None` và UoW tự gửi `BEGIN`. Điều này làm ranh giới bắt đầu giao dịch hiện rõ trong mã, thay vì phụ thuộc vào việc driver tự bắt đầu giao dịch ở câu lệnh nào. Các phương thức `commit()` và `rollback()` vẫn kết thúc giao dịch đã mở. Không thêm tùy chọn `autocommit=True` vào ví dụ này vì nó thay đổi cách các phương thức đó hoạt động.

## Sản phẩm mẫu: tạo đơn nguyên tử bằng thư viện chuẩn

Tạo tệp `uow_example.py` với nội dung dưới đây. Phần tạo schema dành riêng cho thiết lập dữ liệu thực hành; nó không nằm trong ca sử dụng tạo đơn.

Kịch bản đầu-cuối trọng tâm dùng một tệp SQLite mới với `NOTEBOOK = 10`: tạo `existing-order`, số lượng 1, sự kiện `shared-event` thành công; sau đó thử tạo `new-order`, số lượng 3, nhưng dùng lại `shared-event`. Đầu ra bắt buộc là `sqlite3.IntegrityError` ở lần thứ hai, tồn kho vẫn bằng 9, chỉ có `existing-order` và sự kiện cũ. Nhánh thành công phải lưu đủ cả ba thay đổi, không chỉ trả về mã đơn.

Sản phẩm hoàn chỉnh gồm mã ứng dụng dưới đây và bộ kiểm thử ở mục kế tiếp: mỗi test có cơ sở dữ liệu tạm riêng, kiểm tra trạng thái qua kết nối mới và tự dọn tài nguyên. Các quyết định thiết kế được phân tích sau mã; ca trùng sự kiện là nhánh ngoại lệ có chủ đích, không phải lỗi hạ tầng ngẫu nhiên.

```python
import logging
import sqlite3


logger = logging.getLogger(__name__)


SCHEMA = """
CREATE TABLE inventory (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE audit_events (
    id INTEGER PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    order_id TEXT NOT NULL REFERENCES orders(id),
    kind TEXT NOT NULL CHECK (kind = 'order.created')
);
"""


def initialize_database(db_path):
    """Chỉ dùng với một tệp SQLite mới dành cho thực hành/kiểm thử."""
    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        conn.execute("BEGIN")
        try:
            conn.execute(
                "INSERT INTO inventory (sku, available) VALUES (?, ?)",
                ("NOTEBOOK", 10),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
    finally:
        conn.close()


class StockUnavailable(Exception):
    pass


class InventoryRepository:
    def __init__(self, conn):
        self._conn = conn

    def reserve(self, sku, quantity):
        cursor = self._conn.execute(
            """
            UPDATE inventory
            SET available = available - ?
            WHERE sku = ? AND available >= ?
            """,
            (quantity, sku, quantity),
        )
        if cursor.rowcount != 1:
            raise StockUnavailable("Mã hàng không tồn tại hoặc không đủ hàng")


class OrderRepository:
    def __init__(self, conn):
        self._conn = conn

    def add(self, order_id, sku, quantity):
        self._conn.execute(
            "INSERT INTO orders (id, sku, quantity) VALUES (?, ?, ?)",
            (order_id, sku, quantity),
        )


class AuditRepository:
    def __init__(self, conn):
        self._conn = conn

    def record_order_created(self, order_id, event_key):
        self._conn.execute(
            """
            INSERT INTO audit_events (event_key, order_id, kind)
            VALUES (?, ?, ?)
            """,
            (event_key, order_id, "order.created"),
        )


class SqliteUnitOfWork:
    def __init__(self, db_path):
        self._db_path = db_path
        self._connection = None
        self._entered = False

    def __enter__(self):
        if self._entered:
            raise RuntimeError("Mỗi unit of work chỉ được sử dụng một lần")
        self._entered = True

        conn = sqlite3.connect(
            self._db_path,
            isolation_level=None,
            timeout=5.0,
        )
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("BEGIN")
        except BaseException:
            conn.close()
            raise

        self._connection = conn
        self.inventory = InventoryRepository(conn)
        self.orders = OrderRepository(conn)
        self.audit = AuditRepository(conn)
        return self

    def _rollback_preserving_error(self):
        try:
            self._connection.rollback()
        except sqlite3.Error:
            # Giữ lỗi gốc để phía gọi biết ca sử dụng đã thất bại.
            # Kết nối vẫn bị đóng trong __exit__, không được tái sử dụng.
            logger.exception("Rollback cũng thất bại; đang đóng kết nối")

    def __exit__(self, exc_type, exc_value, traceback):
        conn = self._connection
        try:
            if exc_type is None:
                try:
                    conn.commit()
                except BaseException:
                    self._rollback_preserving_error()
                    raise
            else:
                self._rollback_preserving_error()
        finally:
            conn.close()
            self._connection = None

        # Không biến ngoại lệ từ application service thành thành công.
        return False


def create_order(db_path, order_id, sku, quantity, event_key):
    if (
        not isinstance(quantity, int)
        or isinstance(quantity, bool)
        or quantity <= 0
    ):
        raise ValueError("quantity phải là số nguyên dương")

    with SqliteUnitOfWork(db_path) as work:
        work.inventory.reserve(sku, quantity)
        work.orders.add(order_id, sku, quantity)
        work.audit.record_order_created(order_id, event_key)

    # Chỉ tới đây sau khi __exit__ commit thành công.
    return order_id
```

### Những chi tiết quyết định tính đúng

**Cùng kết nối:** ba repository nhận chính biến `conn` được tạo bởi UoW. Không có repository nào gọi `sqlite3.connect()`, `commit()` hoặc `rollback()`.

**Ghi tồn kho có điều kiện:** câu `UPDATE ... WHERE available >= ?` kết hợp điều kiện đủ hàng với việc giảm kho. Cách “đọc thấy đủ rồi cập nhật bằng giá trị đã đọc” có thể bị xen ngang bởi giao dịch khác. Câu lệnh trên loại bỏ khoảng hở đó trong thao tác giảm kho của ví dụ, nhưng không loại bỏ khả năng gặp lỗi khóa hay xung đột khi có tải đồng thời.

**Ràng buộc nằm ở cơ sở dữ liệu:** số lượng không được âm, mã đơn không trùng, sự kiện phải tham chiếu đơn và `event_key` là duy nhất. SQLite cần bật `PRAGMA foreign_keys = ON` trên từng kết nối; thiết lập một lần khi tạo schema không đủ cho những kết nối về sau.

**Lỗi ở commit cũng là lỗi của ca sử dụng:** thoát thân khối `with` không đồng nghĩa dữ liệu đã bền vững. `commit()` có thể thất bại. UoW cố rollback, đóng kết nối và truyền lỗi ra ngoài; application service không trả về thành công trước bước đó.

**Dọn dẹp không phải xử lý nghiệp vụ:** các nhánh bắt `BaseException` trong ví dụ chỉ để dọn dẹp rồi ném lại, không phải để chuyển mọi loại lỗi thành kết quả bình thường. Nếu rollback cũng lỗi, mã ghi nhận lỗi phụ và không tái sử dụng kết nối. Kiểm thử bên dưới chứng minh đường rollback thông thường, không mô phỏng hỏng ổ đĩa hay bảo đảm khôi phục khi phần cứng gặp sự cố.

**Schema không phải dữ liệu của đơn hàng:** `executescript()` chỉ dùng khi khởi tạo cơ sở dữ liệu thực hành mới, ngoài UoW nghiệp vụ. Không đưa nó vào giữa các bước đang cần rollback chung; hành vi điều khiển giao dịch của nó có thể làm mất ranh giới mà bạn đang dựa vào.

## Kiểm thử rollback bằng trạng thái đã lưu

Một kiểm thử chỉ xác nhận `rollback()` được gọi trên mock chưa trả lời được những câu hỏi quan trọng:

- Có repository nào đã commit sớm không?
- Các repository có dùng cùng kết nối không?
- Những thay đổi trước lỗi có thực sự biến mất không?
- Dữ liệu cũ có được giữ nguyên không?

Ta cần kiểm thử tích hợp với cơ sở dữ liệu thật nhưng hoàn toàn tạm thời. Mỗi test tạo một tệp SQLite riêng; sau khi ca sử dụng kết thúc, test mở kết nối mới để quan sát dữ liệu. Không dùng cùng kết nối còn mở trong UoW, vì nó có thể nhìn thấy thay đổi chưa commit và gây hiểu nhầm.

Tạo tệp `test_uow_example.py` cạnh tệp mã trên:

```python
import sqlite3
import tempfile
import unittest
from pathlib import Path

from uow_example import (
    StockUnavailable,
    create_order,
    initialize_database,
)


def read_state(db_path):
    """Đọc trạng thái qua kết nối độc lập, không tái sử dụng UoW."""
    conn = sqlite3.connect(db_path)
    try:
        inventory = conn.execute(
            "SELECT sku, available FROM inventory ORDER BY sku"
        ).fetchall()
        orders = conn.execute(
            "SELECT id, sku, quantity FROM orders ORDER BY id"
        ).fetchall()
        events = conn.execute(
            """
            SELECT event_key, order_id, kind
            FROM audit_events
            ORDER BY event_key
            """
        ).fetchall()
        return inventory, orders, events
    finally:
        conn.close()


class CreateOrderTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = str(Path(self.temp_dir.name) / "orders.sqlite3")
        initialize_database(self.db_path)

    def test_success_commits_all_changes(self):
        result = create_order(
            self.db_path,
            order_id="order-001",
            sku="NOTEBOOK",
            quantity=3,
            event_key="event-001",
        )

        self.assertEqual(result, "order-001")
        self.assertEqual(
            read_state(self.db_path),
            (
                [("NOTEBOOK", 7)],
                [("order-001", "NOTEBOOK", 3)],
                [("event-001", "order-001", "order.created")],
            ),
        )

    def test_failure_at_last_step_rolls_back_earlier_writes(self):
        # Dữ liệu hợp lệ đã commit trước lần thử gây lỗi.
        create_order(
            self.db_path,
            order_id="existing-order",
            sku="NOTEBOOK",
            quantity=1,
            event_key="shared-event",
        )
        before = read_state(self.db_path)
        self.assertEqual(before[0], [("NOTEBOOK", 9)])

        # Giữ thêm 3 hàng và thêm new-order đều hợp lệ.
        # Bước ghi sự kiện cuối cùng vi phạm UNIQUE(event_key).
        with self.assertRaises(sqlite3.IntegrityError):
            create_order(
                self.db_path,
                order_id="new-order",
                sku="NOTEBOOK",
                quantity=3,
                event_key="shared-event",
            )

        after = read_state(self.db_path)
        self.assertEqual(after, before)
        self.assertEqual(after[0], [("NOTEBOOK", 9)])
        self.assertNotIn(
            "new-order",
            [order_id for order_id, sku, quantity in after[1]],
        )

    def test_business_failure_leaves_database_unchanged(self):
        before = read_state(self.db_path)

        with self.assertRaises(StockUnavailable):
            create_order(
                self.db_path,
                order_id="too-large",
                sku="NOTEBOOK",
                quantity=11,
                event_key="event-too-large",
            )

        self.assertEqual(read_state(self.db_path), before)

    def test_invalid_input_does_not_write_anything(self):
        before = read_state(self.db_path)

        with self.assertRaises(ValueError):
            create_order(
                self.db_path,
                order_id="invalid-order",
                sku="NOTEBOOK",
                quantity=0,
                event_key="invalid-event",
            )

        self.assertEqual(read_state(self.db_path), before)


if __name__ == "__main__":
    unittest.main()
```

Trong thư mục thực hành chứa hai tệp, chạy:

```bash
python -m unittest -v test_uow_example
```

Kết quả mong đợi là bốn test đều đạt. Đây là kỳ vọng để người học tự kiểm chứng trên máy thực hành, không phải kết quả chạy được ghi nhận sẵn trong bài.

### Vì sao ca lỗi cuối đủ mạnh hơn ca “không đủ hàng”?

Ở ca “không đủ hàng”, không có bản ghi nào được sửa thành công trước khi lỗi phát sinh. Test đó cần thiết cho quy tắc nghiệp vụ nhưng chưa chứng minh được các thay đổi đã ghi có bị hoàn tác hay không.

Ở ca lỗi cuối:

| Thời điểm trong lần tạo `new-order` | Thay đổi đang nằm trong giao dịch |
|---|---|
| Trước khi bắt đầu | Kho 9; đã có `existing-order` và `shared-event` |
| Sau khi giữ 3 hàng | Kho tạm còn 6 |
| Sau khi thêm đơn | Có thêm `new-order` trong giao dịch |
| Khi thêm sự kiện | Bị từ chối vì `shared-event` đã tồn tại |
| Sau khi UoW rollback và đóng kết nối | Kho trở về 9; chỉ còn dữ liệu đã commit trước đó |

Các điều kiện đầu vào khiến bước giữ hàng và ghi đơn đều hợp lệ. Ràng buộc duy nhất của sự kiện tạo lỗi có chủ đích ở bước thứ ba. Test không chỉ kiểm tra ngoại lệ: nó so sánh toàn bộ trạng thái nghiệp vụ trước và sau qua kết nối độc lập.

SQLite có thể chỉ hủy câu lệnh gây vi phạm ràng buộc mà chưa hủy toàn bộ giao dịch. Vì vậy, không được suy luận “SQL cuối bị lỗi thì các SQL trước tự biến mất”. Chính UoW phải rollback giao dịch đang mở.

Việc so sánh trạng thái ở đây phù hợp vì mỗi test có cơ sở dữ liệu riêng và không có tiến trình ghi đồng thời. Khi kiểm thử trên một cơ sở dữ liệu dùng chung, việc so sánh toàn bộ bảng dễ bị ảnh hưởng bởi ca khác; tốt hơn là tạo namespace dữ liệu riêng và kiểm tra các bản ghi thuộc ca kiểm thử.

Không dùng hai kết nối tới `:memory:` để thay cho tệp tạm rồi kỳ vọng chúng thấy cùng dữ liệu. Một cơ sở dữ liệu `:memory:` thông thường thuộc riêng từng kết nối. Tệp tạm giúp bài kiểm tra kết nối mới rõ ràng hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `OrderRepository.add` tự gọi `commit()` | Giao dịch kết thúc trước khi ghi sự kiện; lỗi cuối không hoàn tác được kho và đơn đã chốt | Bỏ commit khỏi repository, để duy nhất UoW quyết định commit; giữ test lỗi cuối so sánh trước/sau |
| Mỗi repository gọi `sqlite3.connect()` | Các lệnh thuộc nhiều giao dịch độc lập; rollback một nơi không bảo vệ nơi khác | Truyền cùng `conn` của UoW vào cả ba repository như sản phẩm mẫu |
| Bắt `IntegrityError` rồi `pass` ngay trong `with` | `__exit__` không thấy ngoại lệ nên có thể commit hai bước đầu | Bắt lỗi bên ngoài `with`, hoặc ném lại ngoại lệ nghiệp vụ từ bên trong thay vì nuốt lỗi |
| Test chỉ xác nhận `rollback()` trên mock được gọi | Không phát hiện kết nối riêng hoặc commit sớm, dù test vẫn xanh | Gây lỗi ở bước ba sau hai lần ghi hợp lệ, rồi dùng kết nối mới so sánh cả kho, đơn và sự kiện |
| Tạo schema bằng một kết nối `:memory:`, đọc bằng kết nối khác | Hai cơ sở dữ liệu riêng khiến test báo thiếu bảng, không đo được rollback | Dùng cùng đường dẫn tệp trong `TemporaryDirectory`, mỗi test một tệp như ví dụ |
| Gửi email hoặc gọi API trong `record_order_created` | Tác dụng phụ ngoài SQLite không được rollback; thông báo có thể đã đi dù đơn thất bại | Giữ audit cục bộ; nếu phải phát sự kiện, ghi outbox cùng giao dịch và gửi sau commit với xử lý trùng lặp |
| Retry riêng câu SQL cuối trên UoW đã lỗi | Dữ liệu trước đó có thể đã rollback và kết nối đã đóng; không còn đầy đủ ca sử dụng | Phân loại lỗi tạm thời, giới hạn retry và chạy lại toàn bộ ca sử dụng với UoW mới; không tự retry vi phạm UNIQUE |

Các lỗi về quyền sở hữu và truyền ngoại lệ quan trọng nhất được phân tích kỹ hơn dưới đây.

### Repository commit sớm

Ví dụ sai về trách nhiệm:

```python
# Không dùng trong repository tham gia UoW.
def add_order_incorrectly(conn, order_id, sku, quantity):
    conn.execute(
        "INSERT INTO orders (id, sku, quantity) VALUES (?, ?, ?)",
        (order_id, sku, quantity),
    )
    conn.commit()  # Đóng giao dịch trước khi application service kết thúc.
```

Một `commit()` ở tầng dưới có thể chốt cả những thay đổi trước đó trên cùng kết nối. Lỗi ở bước ghi sự kiện sau này không thể rollback các thay đổi đã commit. Kiểm thử lỗi cuối sẽ phát hiện sai lệch này.

Quy tắc đơn giản: thành phần mở và sở hữu giao dịch phải là thành phần quyết định kết thúc giao dịch. Không sửa lỗi bằng cách thêm `rollback()` vào mọi repository.

### Bắt lỗi bên trong khối rồi tiếp tục bình thường

Với UoW commit-khi-thành-công của bài này, cấu trúc sau là sai nếu sự kiện là phần bắt buộc của ca sử dụng:

```python
# Minh họa lỗi thiết kế, không phải cách xử lý được khuyến nghị.
with SqliteUnitOfWork(db_path) as work:
    work.inventory.reserve("NOTEBOOK", 3)
    work.orders.add("order-002", "NOTEBOOK", 3)
    try:
        work.audit.record_order_created("order-002", "already-used")
    except sqlite3.IntegrityError:
        pass
    # Không còn ngoại lệ thoát ra: UoW có thể commit kho và đơn.
```

Hãy bắt và chuyển lỗi ở **bên ngoài** khối giao dịch hoặc để lỗi đi lên tầng gọi. Khi đó UoW đã nhận biết thất bại và rollback trước khi adapter tạo phản hồi lỗi. Nếu cần đổi sang ngoại lệ nghiệp vụ, vẫn phải ném ngoại lệ đó ra khỏi khối `with`, có thể dùng `raise DomainError(...) from exc` để giữ nguyên nguyên nhân.

Không coi mọi `IntegrityError` là “trùng sự kiện” trong mã sản xuất: loại lỗi này còn có thể biểu thị vi phạm khóa ngoại hoặc ràng buộc khác. Việc ánh xạ lỗi cần dựa trên thông tin ràng buộc mà driver cung cấp và ngữ cảnh của thao tác.

### Mỗi repository có kết nối riêng

Repository tự mở kết nối có thể đọc một trạng thái khác, bị khóa hoặc tự lưu dữ liệu nằm ngoài transaction của UoW. Rollback một kết nối không rollback được kết nối khác.

Với ORM, quy tắc tương tự là dùng cùng một session hoặc transaction context phù hợp cho ca sử dụng. `flush` thường chỉ đẩy thay đổi xuống cơ sở dữ liệu trong giao dịch hiện tại, không đồng nghĩa `commit`; cần hiểu rõ API của ORM trước khi thay thế ví dụ này.

### Tái sử dụng UoW sau khi lỗi

Sau khi một giao dịch thất bại, không tiếp tục thêm lệnh vào UoW cũ. Ví dụ đóng kết nối ở mọi đường thoát và cấm dùng lại UoW. Nếu có chính sách retry, hãy tạo UoW mới cho **toàn bộ ca sử dụng**, không chỉ chạy lại câu SQL cuối.

Retry cần giới hạn và chỉ dành cho lỗi tạm thời đã xác định, chẳng hạn xung đột khóa. Không tự retry lỗi đầu vào hoặc ràng buộc duy nhất mà không hiểu nguyên nhân. `event_key` duy nhất trong ví dụ là một ràng buộc và điểm gây lỗi kiểm thử; nó chưa tạo thành một giao thức idempotency đầy đủ cho yêu cầu lặp lại.

## Đưa UoW vào ứng dụng CLI, web và tác vụ nền

Application service nên trả thành công sau khi rời khỏi UoW. Nhờ vậy:

- CLI chỉ in thông báo tạo đơn thành công khi commit đã thành công.
- HTTP adapter chỉ tạo phản hồi thành công sau khi hàm nghiệp vụ trả về.
- Worker tác vụ nền chỉ xác nhận xử lý thành công sau khi phần lưu dữ liệu hoàn tất.

Không để giao dịch phụ thuộc vào lúc response streaming kết thúc hoặc lúc tiến trình chuẩn bị thoát. Các mốc đó thường dài hơn và khó kiểm soát hơn một ca sử dụng.

Với ứng dụng ASGI, `sqlite3` trong ví dụ là API đồng bộ. Không chép nguyên mã rồi thực hiện trực tiếp các thao tác có thể chặn trên event loop. Khi triển khai thực tế, chọn driver/UoW bất đồng bộ tương thích, hoặc đưa toàn bộ thao tác đồng bộ sang cơ chế thực thi phù hợp; không chuyển cùng một kết nối đang dùng dở qua các luồng một cách tùy tiện.

Cần kiểm thử thêm trên hệ quản trị cơ sở dữ liệu triển khai thực tế. SQLite hữu ích để học ranh giới giao dịch, nhưng không thay thế kiểm thử hành vi khóa, mức cô lập, deadlock hay lỗi commit của PostgreSQL hoặc một máy chủ cơ sở dữ liệu khác.

### Transaction không bao trùm được mọi tác dụng phụ

Nếu gửi email hoặc gọi API thanh toán rồi cơ sở dữ liệu rollback, email không tự thu hồi và hệ thống thanh toán không tự hoàn tác. Tương tự, hai cơ sở dữ liệu độc lập không tự có chung một giao dịch chỉ nhờ cùng được gọi từ một UoW Python.

Với sự kiện cần chuyển ra hàng đợi, có thể dùng **transactional outbox**:

1. Ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng giao dịch cơ sở dữ liệu.
2. Commit xong mới để một bộ chuyển tiếp đọc outbox và gửi ra ngoài.
3. Thiết kế việc gửi lại và phía nhận để xử lý trùng lặp an toàn.

`audit_events` của bài là dấu vết cục bộ, chưa phải một triển khai outbox hoàn chỉnh. Chỉ chuyển nó thành outbox khi đã thiết kế trạng thái gửi, retry, định danh sự kiện và xử lý trùng lặp. Không gọi mạng ngay bên trong phương thức `record_order_created` rồi kỳ vọng rollback SQL sẽ hoàn tác tác dụng phụ bên ngoài.

### Giao dịch nghiệp vụ khác với migration

Schema của bài được tạo một lần cho từng cơ sở dữ liệu tạm. Trong ứng dụng đã phát hành, migration thay đổi cấu trúc dữ liệu theo phiên bản và thường chạy qua một quy trình triển khai riêng, không chạy khi mỗi request tạo UoW.

Khả năng rollback DDL tùy hệ quản trị và loại lệnh. Một kiểm thử rollback cho các lệnh `UPDATE`/`INSERT` ở bài này không chứng minh migration bất kỳ có thể rollback an toàn. Với migration dữ liệu, cũng cần xét thời gian khóa, kích thước lô và chiến lược phục hồi riêng.

## Bài thực hành

Dùng đúng dữ liệu giả, không kết nối tới cơ sở dữ liệu dùng thật. Mỗi bài khởi tạo một cơ sở dữ liệu tạm riêng với `NOTEBOOK = 10`, dùng các hàm và lớp trong sản phẩm mẫu. Không cộng dồn dữ liệu giữa các bài.

1. **Rollback cơ bản khi trùng mã đơn:** Thêm test tạo thành công `order-a`, `NOTEBOOK`, số lượng 2, `event-a`. Sau đó tạo lại `order-a`, số lượng 3, nhưng dùng `event-b`. Đầu ra: bắt đúng `sqlite3.IntegrityError`, kiểm tra kho bằng 8, chỉ có đơn/sự kiện của lần đầu và toàn bộ trạng thái sau lỗi bằng trạng thái trước lần thử thứ hai.
2. **Biên mã hàng không tồn tại:** Gọi tạo `missing-order` cho `MISSING`, số lượng 2, `event-missing`. Đầu ra: test bắt `StockUnavailable`, kho `NOTEBOOK` vẫn bằng 10, hai bảng đơn/sự kiện vẫn rỗng; so sánh trước/sau bằng `read_state`.
3. **Truyền lỗi qua tầng gọi:** Trước tiên tạo `existing-order`, số lượng 1, `shared-event`. Viết một hàm bao ngoài lời gọi `create_order` để thử tạo `new-order`, số lượng 3, cũng dùng `shared-event`. Hàm bao phải bắt `IntegrityError`, đọc lại trạng thái bằng kết nối mới, xác nhận bằng trạng thái trước lần thử rồi ném lại lỗi. Đầu ra: test bên ngoài hàm bao vẫn bắt được `IntegrityError`, kho bằng 9 và không có `new-order`. Không dùng việc đếm lời gọi `rollback()` làm bằng chứng duy nhất.
4. **Kiểm chứng sức mạnh bộ test bằng lỗi chủ đích:** Trong thư mục thực hành riêng, tạm thêm `self._conn.commit()` vào cuối `OrderRepository.add`. Chạy test `test_failure_at_last_step_rolls_back_earlier_writes` với fixture có sẵn trong test đó. Đầu ra: ghi lại assertion nào thất bại và trạng thái sai quan sát được; giải thích vì sao vẫn có `IntegrityError` nhưng rollback không cứu được kho/đơn. Bỏ commit sai, chạy lại toàn bộ bốn test và chỉ chấp nhận khi chúng đều đạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Sau lần thành công, lưu `before = read_state(self.db_path)`, bao lần gọi thứ hai trong `self.assertRaises(sqlite3.IntegrityError)`, rồi so sánh `read_state(self.db_path)` với `before`. Kho phải là `[("NOTEBOOK", 8)]`, đơn là `[("order-a", "NOTEBOOK", 2)]`, sự kiện là `[("event-a", "order-a", "order.created")]`. Lần thử giảm tạm kho xuống 5 nhưng lỗi khóa chính ở bước thêm đơn phải làm UoW rollback về 8; `event-b` chưa được ghi.
2. Lưu trạng thái ban đầu, gọi `create_order(self.db_path, "missing-order", "MISSING", 2, "event-missing")` trong `self.assertRaises(StockUnavailable)`, sau đó kiểm tra trạng thái bằng `([("NOTEBOOK", 10)], [], [])` và bằng trạng thái ban đầu. `UPDATE` không sửa hàng nào nên `reserve` ném lỗi trước khi thêm đơn; không được tạo mã hàng mới để làm test đạt.
3. Một cách triển khai hàm bao trong test là:

   ```python
   before = read_state(self.db_path)

   def call_and_reraise():
       try:
           return create_order(
               self.db_path, "new-order", "NOTEBOOK", 3, "shared-event"
           )
       except sqlite3.IntegrityError:
           self.assertEqual(read_state(self.db_path), before)
           raise

   with self.assertRaises(sqlite3.IntegrityError):
       call_and_reraise()
   self.assertEqual(read_state(self.db_path), before)
   ```

   Đặt đoạn này sau khi đã tạo đơn cũ như đề bài. `except` nằm ngoài lời gọi `create_order`, nên UoW đã rollback và đóng kết nối trước khi hàm bao quan sát dữ liệu. `raise` giữ lỗi đi đến tầng gọi; trạng thái vẫn là kho 9, một đơn cũ và một sự kiện cũ.
4. Assertion `self.assertEqual(after, before)` trong test lỗi cuối phải thất bại. Với commit sai, kho là 6 và `new-order` đã được lưu cùng `existing-order`; bảng sự kiện chỉ có `shared-event` cũ. Commit trong repository đã chốt cả giảm kho và thêm đơn trước khi bước sự kiện vi phạm UNIQUE, nên rollback sau đó không thể hoàn tác chúng. Test chỉ dùng `assertRaises` sẽ bỏ lọt lỗi này; bỏ commit sai phải phục hồi kết quả trước/sau bằng nhau và bốn test đạt. Đây là kết quả kỳ vọng cần tự chạy kiểm chứng, không phải báo cáo đã chạy.

</details>

## Câu hỏi tự kiểm tra

1. Một lớp chứa ba repository có đủ để gọi là ranh giới nguyên tử không? Điều kiện tài nguyên còn thiếu là gì?
2. Với quy ước commit khi thoát bình thường, điều gì xảy ra nếu bắt lỗi SQL rồi không ném lại trong `with`?
3. Vì sao phải có ca lỗi ở bước cuối, dù đã có test “không đủ hàng”?
4. Vì sao `flush` của ORM không nên được coi là tương đương `commit`?
5. Nếu `commit()` thất bại sau khi thân `with` chạy xong, application service có nên trả mã đơn thành công không?
6. Rollback đơn hàng có thu hồi được email đã gửi không? Outbox thay đổi ranh giới bảo đảm như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Các repository phải dùng cùng giao dịch và tài nguyên kết nối/session thích hợp, với một chủ sở hữu quyết định commit/rollback. Gom ba kết nối độc lập vào một lớp chỉ gom cấu trúc mã, không tạo giao dịch chung.
2. `__exit__` nhận `exc_type is None` và có thể commit những bước đã ghi, vì lỗi không còn thoát khỏi khối. Bắt ở ngoài hoặc ném lại lỗi bên trong giúp UoW nhận biết thất bại trước khi adapter tạo phản hồi.
3. Không đủ hàng thất bại trước lần ghi thành công đầu tiên nên chưa chứng minh được hoàn tác. Lỗi bước cuối buộc test chứng minh các thay đổi trước lỗi biến mất và dữ liệu đã commit từ trước vẫn được giữ.
4. `flush` thường đồng bộ thay đổi đang chờ với cơ sở dữ liệu trong giao dịch hiện tại; nó chưa kết thúc giao dịch. Commit mới là điểm chốt thành công; cần tra đúng ORM đang dùng vì API và hành vi tự động khác nhau.
5. Không. Hàm chỉ trả thành công sau khi rời `with` không lỗi; lỗi commit phải được truyền ra, đồng thời cố rollback và đóng kết nối. Thân khối chạy xong chưa phải bằng chứng dữ liệu đã được commit.
6. Không, email nằm ngoài giao dịch SQLite. Outbox đưa ý định phát sự kiện vào cùng giao dịch với đơn, rồi gửi sau commit; việc giao hàng vẫn cần retry và xử lý trùng lặp, không tự bảo đảm chỉ gửi đúng một lần.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê rõ ba thay đổi nguyên tử và kết quả phải giữ khi một bước thất bại.
- [ ] Cả ba repository nhận cùng kết nối của UoW, không tự mở kết nối khác.
- [ ] Repository không chứa `commit()`/`rollback()`; UoW là nơi kết thúc giao dịch.
- [ ] Bật khóa ngoại trên từng kết nối và giữ các ràng buộc CHECK, khóa chính, UNIQUE trong schema.
- [ ] Kiểm tra số lượng nguyên dương trước giao dịch; test mã hàng thiếu và số lượng vượt tồn không ghi dữ liệu.
- [ ] Gây lỗi sau các lần ghi hợp lệ, đọc bằng kết nối mới và so sánh cả ba tập dữ liệu với snapshot trước lỗi.
- [ ] Dữ liệu đã commit từ trước vẫn nguyên vẹn sau lỗi; không dùng thao tác xóa bù toàn bảng.
- [ ] Lỗi thoát khỏi `with`, lỗi commit không bị biến thành thành công và kết nối đóng ở mọi đường thoát đã thiết kế.
- [ ] Mỗi test có tệp tạm riêng và dọn tài nguyên; không trỏ đường dẫn kiểm thử vào cơ sở dữ liệu dùng thật.
- [ ] CLI/API/worker chỉ báo thành công sau commit; không đặt lời gọi mạng hay chạy migration trong UoW nghiệp vụ.
- [ ] Nếu thêm retry hoặc phát sự kiện ra ngoài, có UoW mới cho mỗi lần thử và chính sách xử lý trùng lặp được kiểm chứng riêng.

## Tóm tắt để áp dụng

Một unit of work có ích khi nó thể hiện đúng ranh giới nguyên tử của ca sử dụng, không chỉ vì nó gom các repository vào một lớp. Hãy giữ các nguyên tắc sau:

- Cùng ca sử dụng nguyên tử thì dùng cùng giao dịch và cùng tài nguyên kết nối thích hợp.
- Repository không tự commit; UoW sở hữu điểm commit và rollback.
- Với quy ước commit khi thoát bình thường, lỗi bắt buộc phải thoát khỏi khối UoW để được nhận diện là thất bại.
- Chỉ công bố thành công sau khi commit hoàn tất.
- Chứng minh rollback bằng lỗi xảy ra sau các lần ghi hợp lệ, rồi đọc trạng thái qua kết nối độc lập.
- Rollback chỉ hoàn tác những gì thực sự nằm trong giao dịch đó; tác dụng phụ bên ngoài cần một thiết kế phối hợp khác.

Dấu hiệu kiểm thử tốt nhất trong ví dụ không phải là nhìn thấy dòng `rollback()` chạy, mà là sau lỗi cuối cùng, kho, đơn và sự kiện vẫn đúng như trước khi ca sử dụng bắt đầu.

## Tài liệu tham khảo

- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra mục Transaction control, `isolation_level`, `Connection.commit`, `rollback` và `executescript` để đối chiếu ranh giới giao dịch của driver.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): Tra `BEGIN`, `COMMIT`, `ROLLBACK` và hành vi giao dịch khi gặp lỗi để phân biệt lỗi một câu lệnh với hủy cả giao dịch.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): Tra cách bật và kiểm chứng khóa ngoại theo từng kết nối, áp dụng cho liên kết giữa kho, đơn và sự kiện.
- [Python — unittest](https://docs.python.org/3/library/unittest.html): Tra `assertRaises`, `assertEqual`, `setUp` và `addCleanup` để xây dựng kiểm thử rollback có fixture độc lập.
