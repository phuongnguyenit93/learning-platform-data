# Đặt ranh giới commit và rollback cho một thao tác nghiệp vụ qua CLI, API hoặc worker

> **Trọng tâm bài học:** Đặt một ranh giới commit/rollback cho toàn bộ thay đổi bắt buộc của một thao tác nghiệp vụ, dù đầu vào đến từ CLI, API hay worker. **Nguyên tắc cốt lõi:** Chỉ một tầng sở hữu giao dịch; chỉ báo thành công sau commit, còn lỗi trước commit phải thoát ra để rollback toàn bộ phần bắt buộc.

## Mục tiêu học tập

- Xác định những thay đổi phải cùng commit và tách tác dụng ngoài cơ sở dữ liệu khỏi giao dịch nghiệp vụ.
- Phân chia trách nhiệm giữa adapter, application service và hàm truy cập dữ liệu để chỉ có một chủ sở hữu giao dịch.
- Áp dụng giao dịch SQLite tường minh để giảm tồn, tạo đơn và ghi outbox nguyên tử.
- Phân biệt rollback, retry và kết quả commit chưa xác định; chọn cách phục hồi bằng khóa yêu cầu ổn định.
- Kiểm chứng thành công, phát lại và lỗi giữa chừng bằng dữ liệu đọc từ kết nối mới.

Một ứng dụng Python có thể nhận cùng một yêu cầu từ lệnh CLI, HTTP API hoặc hàng đợi. Giao thức đầu vào thay đổi, nhưng quy tắc nghiệp vụ không đổi: nếu xác nhận đơn hàng cần vừa giữ tồn kho vừa lưu đơn, không được để một nửa thao tác trở thành dữ liệu chính thức.

Bài học này dùng cơ sở dữ liệu SQLite cục bộ và đơn hàng giả lập để xác định nơi bắt đầu giao dịch, nơi được phép commit, cách rollback và cách xử lý yêu cầu chạy lại. Đây là ranh giới vận hành dữ liệu của chương **Giao dịch và migration**, không phải hướng dẫn viết migration thay đổi lược đồ. Những nguyên tắc tương tự áp dụng khi ứng dụng được đóng gói thành CLI, chạy dưới máy chủ WSGI/ASGI hoặc triển khai thành worker; cú pháp và đặc điểm khóa phải được điều chỉnh theo cơ sở dữ liệu thực tế.

## 1. Chọn đơn vị nguyên tử theo nghiệp vụ

**Transaction, hay giao dịch cơ sở dữ liệu**, gom một nhóm thay đổi thành một đơn vị: tất cả được commit hoặc các thay đổi trong giao dịch được rollback. **Commit** xác nhận giao dịch ở cơ sở dữ liệu. **Rollback** hủy các thay đổi chưa commit của giao dịch đó.

Ranh giới nên xuất phát từ một phát biểu nghiệp vụ cụ thể:

> Xác nhận một đơn hàng giả lập chỉ thành công khi tồn kho đã giảm đúng số lượng, đơn đã được lưu và sự kiện chờ phát đã được ghi nhận.

Ba việc này dùng chung một cơ sở dữ liệu, nên có thể nằm trong một giao dịch:

```mermaid
flowchart TD
    A["Kiểm tra hình dạng đầu vào"] --> B["BEGIN giao dịch ghi"]
    B --> C{"Khóa yêu cầu đã tồn tại?"}
    C -->|Chưa| D["Giảm tồn có điều kiện"]
    D --> E["Lưu đơn"]
    E --> F["Ghi outbox"]
    F --> G["COMMIT"]
    C -->|Có, cùng nội dung| H["Lấy kết quả cũ"]
    H --> G
    C -->|Có, khác nội dung| I["ROLLBACK rồi báo lỗi"]
    D -->|Lỗi hoặc thiếu tồn| I
    E -->|Lỗi ghi| I
    F -->|Lỗi ghi| I
    G -->|Thành công| J["Trả kết quả hoặc ACK"]
    G -->|Lỗi, giao dịch còn mở| I
```

Sơ đồ mô tả đường đi thông thường của ví dụ cục bộ. Nếu bên gọi không nhận được xác nhận commit, phải xử lý như kết quả chưa xác định theo mục 5, không suy ra mọi lỗi đều chứng minh rollback đã hoàn tất.

Outbox là bảng ghi các sự kiện cần gửi đi sau này. Ghi một hàng outbox là thao tác trong cơ sở dữ liệu, khác với việc gửi sự kiện ra broker.

### Những việc nào thuộc giao dịch?

| Công việc | Vị trí phù hợp | Lý do |
|---|---|---|
| Kiểm tra số lượng có phải số nguyên dương | Trước khi mở giao dịch | Không cần đọc dữ liệu và không nên giữ khóa cho đầu vào sai |
| Kiểm tra yêu cầu đã được xử lý chưa | Trong giao dịch | Phải gắn với kết quả lưu và cơ chế chống cạnh tranh |
| Kiểm tra tồn khả dụng và giảm tồn | Trong giao dịch | Một lần đọc ngoài giao dịch có thể đã cũ khi cập nhật |
| Tạo đơn và bản ghi outbox | Cùng giao dịch giảm tồn | Chúng là các thành phần bắt buộc của cùng kết quả |
| Gọi API, gửi email, chờ người dùng xác nhận | Ngoài giao dịch | Chậm, dễ lỗi và rollback cơ sở dữ liệu không thu hồi được tác dụng bên ngoài |
| Trả phản hồi thành công hoặc ACK | Sau commit | Không thông báo hoàn tất khi dữ liệu còn có thể bị hủy |

Không có quy tắc “một request luôn bằng một giao dịch” cho mọi ứng dụng. Một request có thể chỉ đọc, hoặc khởi tạo một quy trình dài gồm nhiều giao dịch. Một worker xử lý cả lô cũng không mặc nhiên phải gom cả lô thành một giao dịch. Hãy hỏi: **những thay đổi nào bắt buộc cùng thành công để một thao tác nghiệp vụ có nghĩa?**

Nếu việc gọi dịch vụ ngoài là một phần bắt buộc của quy trình, giao dịch cơ sở dữ liệu đơn lẻ không đủ bảo đảm nguyên tử cho toàn bộ quy trình. Khi đó cần trạng thái trung gian, cơ chế thực hiện lại hoặc thao tác bù, thay vì giữ khóa trong lúc chờ mạng.

## 2. Một tầng chịu trách nhiệm commit

Phân chia trách nhiệm rõ ràng giúp cùng một nghiệp vụ dùng lại qua nhiều đầu vào:

- **Adapter CLI/API/worker**: đọc dữ liệu, xác định khóa yêu cầu ổn định, gọi nghiệp vụ và chuyển kết quả thành mã thoát, HTTP response hoặc ACK/NACK.
- **Application service**: xác định phạm vi của một thao tác và sở hữu giao dịch.
- **Hàm truy cập dữ liệu**: dùng kết nối được truyền vào, thực thi truy vấn, không tự commit hoặc đóng kết nối.
- **Cơ sở dữ liệu**: thực thi khóa, ràng buộc duy nhất, khóa ngoại và kiểm tra dữ liệu.

Một lỗi thiết kế thường gặp:

```python
# Không dùng thiết kế này cho một thao tác nguyên tử.
def confirm_order(conn, command):
    decrease_stock(conn, command)  # Hàm này tự commit.
    save_order(conn, command)      # Lỗi ở đây không hoàn tác được phần đã commit.
```

Đặt `rollback()` trong `except` của `confirm_order` không cứu được dữ liệu đã commit ở `decrease_stock`. Cần bỏ commit khỏi hàm con và gom toàn bộ vào một giao dịch do tầng gọi sở hữu.

Không dùng một kết nối toàn cục có giao dịch đang mở cho nhiều request hoặc nhiều thông điệp. Kết nối hay phiên làm việc phải có phạm vi sử dụng rõ ràng; không chia sẻ một phiên đang có giao dịch cho các tác vụ đồng thời.

## 3. Sản phẩm mẫu: xác nhận đơn và giữ tồn kho cục bộ

### 3.1. Giả định và bất biến

Ví dụ dùng **Python 3.12 trở lên**, thư viện chuẩn `sqlite3`, một tệp dữ liệu cục bộ và một mặt hàng `BOOK-DEMO` ban đầu có 5 đơn vị. Không có dịch vụ mạng hay đơn hàng thật.

Một lệnh chứa `request_key`, `sku` và `quantity`. Khóa yêu cầu được bên gọi tạo trước lần gửi đầu tiên và giữ nguyên khi gửi lại cùng một thao tác. Không tạo khóa mới mỗi lần thử lại.

Sau mỗi lần gọi:

1. Tồn kho không âm.
2. Với một khóa yêu cầu đã thành công, có đúng một đơn và một hàng outbox.
3. Gọi lại cùng khóa và cùng nội dung trả đơn cũ, không trừ tồn thêm.
4. Dùng lại khóa cũ với nội dung khác bị từ chối.
5. Lỗi trước khi commit không để lại thay đổi dở dang của lần gọi đó.

Trong hệ thống nhiều khách hàng, khóa thường phải được giới hạn theo khách hàng hoặc tài khoản, chẳng hạn ràng buộc duy nhất trên `(customer_id, request_key)`. Ví dụ chỉ có một miền dữ liệu nên dùng khóa duy nhất toàn bảng.

### 3.2. Lược đồ và khởi tạo dữ liệu

Các đoạn Python ở mục 3 có thể đặt liên tiếp trong một tệp `orders_demo.py`. Chỉ gọi `init_demo` khi chuẩn bị cơ sở dữ liệu minh họa, không chạy khởi tạo lược đồ ở mỗi request.

```python
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4


SCHEMA = """
CREATE TABLE IF NOT EXISTS inventory (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    request_key TEXT NOT NULL UNIQUE,
    sku TEXT NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE IF NOT EXISTS outbox (
    event_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE REFERENCES orders(order_id),
    event_type TEXT NOT NULL,
    payload TEXT NOT NULL,
    dispatched_at TEXT
);
"""


def open_db(db_path):
    # autocommit=True: chủ động dùng BEGIN/COMMIT/ROLLBACK bằng SQL.
    conn = sqlite3.connect(db_path, timeout=5.0, autocommit=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_demo(db_path):
    conn = open_db(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.execute(
            """INSERT INTO inventory(sku, available)
               VALUES (?, ?)
               ON CONFLICT(sku) DO NOTHING""",
            ("BOOK-DEMO", 5),
        )
    finally:
        conn.close()
```

Lệnh khởi tạo không đặt lại tồn kho nếu mặt hàng đã tồn tại. Muốn thực hiện lại bài tập từ đầu, hãy dùng một tệp dữ liệu thử nghiệm mới. Hàm này không phải ví dụ về migration nguyên tử; không gọi `executescript()` bên trong giao dịch nghiệp vụ ở phần tiếp theo.

Các ràng buộc `CHECK`, `UNIQUE` và khóa ngoại bảo vệ dữ liệu ngay cả khi có lỗi từ một đường ghi khác. Kiểm tra ở Python giúp báo lỗi dễ hiểu, nhưng không thay thế ràng buộc cơ sở dữ liệu.

### 3.3. Bộ quản lý giao dịch

```python
@contextmanager
def transaction(db_path):
    conn = open_db(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
```

Quy tắc của bộ quản lý này:

- Chỉ mở giao dịch khi bắt đầu thao tác cần dữ liệu nhất quán.
- Thoát khối `with` bình thường thì commit.
- Ngoại lệ từ thân khối hoặc từ commit đi qua nhánh xử lý lỗi. Nếu giao dịch còn mở thì rollback, sau đó ném lại lỗi.
- Luôn đóng kết nối sau khi kết thúc phạm vi sử dụng.

`BaseException` được dùng ở đây chỉ để dọn dẹp rồi ném lại, không phải để biến mọi lỗi thành thành công. Nó còn bao phủ ngắt từ bàn phím. Không có mã `finally` nào được bảo đảm chạy khi tiến trình bị kết thúc cưỡng bức hoặc máy mất điện; cơ sở dữ liệu phải tự phục hồi giao dịch chưa hoàn tất khi mở lại.

`BEGIN IMMEDIATE` yêu cầu quyền ghi sớm trong SQLite. Điều này giúp ví dụ đọc khóa yêu cầu và ghi dữ liệu trong cùng một giao dịch ghi; các bên ghi khác có thể phải chờ hoặc nhận lỗi bận khi hết thời gian chờ. Đây không phải công thức khóa dùng nguyên xi cho PostgreSQL hoặc MySQL.

**Lưu ý về chế độ kết nối:** khi dùng `autocommit=True` của `sqlite3` trong Python 3.12+, phương thức `conn.commit()` và `conn.rollback()` không có tác dụng. Ví dụ cố ý dùng câu lệnh SQL `COMMIT` và `ROLLBACK` cho giao dịch mở bằng `BEGIN IMMEDIATE`. Không trộn ví dụ này với một ORM hoặc cấu hình transaction khác mà chưa xác định bên sở hữu giao dịch.

Trong mã vận hành thực tế, nếu chính rollback gặp lỗi, cần giữ lại thông tin lỗi ban đầu, ghi nhận lỗi dọn dẹp và loại bỏ kết nối hỏng. Ví dụ ngắn này tập trung vào đường lỗi thông thường; không nên dùng một lỗi rollback để kết luận rằng thao tác đã thành công.

### 3.4. Nghiệp vụ không tự commit ở các hàm con

```python
class InvalidCommand(ValueError):
    pass


class InsufficientStock(Exception):
    pass


class RequestKeyConflict(Exception):
    pass


@dataclass(frozen=True)
class PlaceOrder:
    request_key: str
    sku: str
    quantity: int


@dataclass(frozen=True)
class Receipt:
    order_id: str
    sku: str
    quantity: int
    replayed: bool


def validate(command):
    if not isinstance(command.request_key, str) or not command.request_key.strip():
        raise InvalidCommand("Thiếu request_key")
    if not isinstance(command.sku, str) or not command.sku.strip():
        raise InvalidCommand("Thiếu sku")
    if type(command.quantity) is not int or command.quantity <= 0:
        raise InvalidCommand("quantity phải là số nguyên dương")


def insert_outbox(conn, order_id, command):
    conn.execute(
        """INSERT INTO outbox(event_id, order_id, event_type, payload)
           VALUES (?, ?, ?, ?)""",
        (
            uuid4().hex,
            order_id,
            "OrderConfirmed",
            json.dumps(
                {
                    "order_id": order_id,
                    "sku": command.sku,
                    "quantity": command.quantity,
                },
                ensure_ascii=False,
            ),
        ),
    )


def apply_order(conn, command):
    existing = conn.execute(
        """SELECT order_id, sku, quantity
           FROM orders WHERE request_key = ?""",
        (command.request_key,),
    ).fetchone()

    if existing is not None:
        if (existing["sku"], existing["quantity"]) != (
            command.sku,
            command.quantity,
        ):
            raise RequestKeyConflict("Khóa đã dùng cho nội dung khác")
        return Receipt(
            existing["order_id"],
            existing["sku"],
            existing["quantity"],
            replayed=True,
        )

    changed = conn.execute(
        """UPDATE inventory
           SET available = available - ?
           WHERE sku = ? AND available >= ?""",
        (command.quantity, command.sku, command.quantity),
    )
    if changed.rowcount != 1:
        raise InsufficientStock("Mặt hàng không tồn tại hoặc không đủ tồn")

    order_id = uuid4().hex
    conn.execute(
        """INSERT INTO orders(order_id, request_key, sku, quantity)
           VALUES (?, ?, ?, ?)""",
        (order_id, command.request_key, command.sku, command.quantity),
    )
    insert_outbox(conn, order_id, command)
    return Receipt(order_id, command.sku, command.quantity, replayed=False)


def place_order(db_path, command):
    validate(command)
    with transaction(db_path) as conn:
        receipt = apply_order(conn, command)
    # Đã đi qua COMMIT thành công mới đến dòng này.
    return receipt
```

Điểm cần nhận ra trong luồng trên:

- `place_order` là chủ sở hữu giao dịch; `apply_order` và `insert_outbox` không commit.
- Kiểm tra khóa đã xử lý diễn ra trước khi trừ tồn. Với cùng khóa và nội dung, lần gọi lại không tạo đơn hoặc sự kiện thứ hai.
- Điều kiện `available >= ?` nằm ngay trong câu `UPDATE`. Không dùng một lần `SELECT` tồn kho rồi cập nhật vô điều kiện theo giá trị cũ.
- Tất cả giá trị đầu vào được truyền bằng tham số SQL, không ghép chuỗi vào truy vấn.
- Nếu ghi đơn hoặc ghi outbox thất bại, ngoại lệ thoát khỏi khối `with`, nên phần giảm tồn chưa commit cũng bị hủy.
- Khóa duy nhất là hàng rào bảo vệ cuối. Ở cơ sở dữ liệu khác, cách xử lý hai yêu cầu cùng khóa chạy đồng thời còn phụ thuộc mức cô lập và cách xử lý xung đột; không chỉ chép riêng đoạn `SELECT` này rồi bỏ ràng buộc duy nhất.

Ví dụ chỉ ghi nhớ các yêu cầu **đã thành công**. Một yêu cầu bị từ chối do thiếu tồn không được lưu lại; nếu tồn kho được bổ sung, lần gọi sau có thể thành công. Nếu hợp đồng API cần trả lại cả kết quả lỗi ban đầu, hãy thiết kế thêm bản ghi yêu cầu và trạng thái xử lý với chính sách riêng.

### 3.5. Chạy trọn kịch bản và đối chiếu đầu ra

Đặt lần lượt các khối Python ở mục 3.2, 3.3, 3.4 và khối dưới đây vào `orders_demo.py`, rồi chạy `python orders_demo.py` bằng Python 3.12+. Tệp dữ liệu nằm trong thư mục tạm riêng, được khởi tạo và dọn dẹp trong lần chạy; không trỏ ví dụ vào cơ sở dữ liệu đang sử dụng.

```python
def demo():
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as directory:
        db_path = Path(directory) / "orders.db"
        init_demo(db_path)
        command = PlaceOrder("req-demo", "BOOK-DEMO", 2)

        first = place_order(db_path, command)
        replay = place_order(db_path, command)
        assert not first.replayed
        assert replay.replayed and first.order_id == replay.order_id
        print("Đơn đã commit; phát lại trả cùng order_id")

        try:
            place_order(db_path, PlaceOrder("req-over", "BOOK-DEMO", 4))
        except InsufficientStock:
            print("Không đủ tồn; yêu cầu mới đã rollback")
        else:
            raise AssertionError("Đã chấp nhận đơn vượt tồn")

        # Kết nối mới chỉ quan sát trạng thái sau các giao dịch ở trên.
        conn = open_db(db_path)
        try:
            snapshot = (
                conn.execute(
                    "SELECT available FROM inventory WHERE sku = ?",
                    ("BOOK-DEMO",),
                ).fetchone()["available"],
                conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0],
            )
        finally:
            conn.close()
        assert snapshot == (3, 1, 1), snapshot
        print("Tồn, số đơn, số outbox:", snapshot)


if __name__ == "__main__":
    demo()
```

Đầu ra mong đợi:

```text
Đơn đã commit; phát lại trả cùng order_id
Không đủ tồn; yêu cầu mới đã rollback
Tồn, số đơn, số outbox: (3, 1, 1)
```

Ba lựa chọn thiết kế quyết định kết quả này là: giao dịch được bao tại `place_order` nên không thể lưu riêng phần giảm tồn; khóa yêu cầu được kiểm tra trước cập nhật nên phát lại không trừ kho lần nữa; outbox được ghi cùng đơn nên dữ liệu đã xác nhận luôn có ý định phát sự kiện. Nhánh biên yêu cầu 4 khi chỉ còn 3 bị từ chối mà không thêm đơn hay outbox. UUID có thể khác giữa các lần chạy độc lập, nhưng trong một lần chạy, hai lời gọi cùng khóa phải trả cùng `order_id`.

## 4. Dùng cùng giao dịch từ ba loại đầu vào

### CLI: mã thoát thành công chỉ sau commit

Một lệnh CLI minh họa có thể nhận các tham số rồi gọi `place_order`. Với dữ liệu mới, lần đặt 2 sản phẩm sẽ làm tồn kho từ 5 xuống 3.

```python
# Đoạn adapter minh họa, dùng các định nghĩa ở mục 3.
import argparse
import sys


def cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--request-key", required=True)
    parser.add_argument("--sku", required=True)
    parser.add_argument("--quantity", required=True, type=int)
    args = parser.parse_args(argv)

    command = PlaceOrder(args.request_key, args.sku, args.quantity)
    try:
        receipt = place_order(args.db, command)
    except (InvalidCommand, InsufficientStock, RequestKeyConflict) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except sqlite3.Error:
        print(
            "Không xác nhận được kết quả; kiểm tra hoặc thử lại cùng request-key.",
            file=sys.stderr,
        )
        return 1

    print(f"order_id={receipt.order_id} replayed={receipt.replayed}")
    return 0
```

Đoạn adapter chưa tự gọi `cli()` hay khởi tạo cơ sở dữ liệu. Khi đóng gói thành điểm vào CLI, lớp khởi chạy truyền mã trả về cho `SystemExit`; việc chuẩn bị dữ liệu minh họa là một bước riêng. Nếu người dùng chạy lại vì không thấy kết quả, phải giữ nguyên `--request-key`, không sinh một khóa mới vô điều kiện.

Nếu CLI nhập một tệp gồm nhiều đơn độc lập, có thể gọi `place_order` cho từng dòng và báo kết quả từng đơn. Chỉ dùng giao dịch bao toàn bộ tệp khi yêu cầu thật sự là “một dòng lỗi thì cả tệp không có hiệu lực”, và kích thước lô cho phép giữ giao dịch đủ ngắn.

### API: trả thành công sau giao dịch, không chỉ sau `INSERT`

Adapter HTTP thực hiện trình tự sau, bất kể framework:

```text
Đọc và xác thực JSON + khóa yêu cầu
  -> tạo PlaceOrder
  -> gọi place_order
  -> chỉ khi hàm trả về mới tạo response thành công
```

Một hợp đồng HTTP khả dĩ:

| Kết quả | Cách phản hồi minh họa |
|---|---|
| Dữ liệu sai kiểu hoặc số lượng không dương | 400 hoặc 422, theo hợp đồng API |
| Không đủ tồn hoặc khóa bị dùng cho nội dung khác | 409, kèm mã lỗi nghiệp vụ |
| Đơn mới đã commit | 201, kèm `order_id` |
| Yêu cầu cũ được phát lại | 200, kèm cùng `order_id` và dấu hiệu phát lại |
| Lỗi lưu trữ tạm thời | Phản hồi lỗi phù hợp, chẳng hạn 503, kèm hướng dẫn thử lại cùng khóa |

Đây là lựa chọn hợp đồng, không phải ánh xạ bắt buộc cho mọi API. Không đưa nguyên chuỗi lỗi SQL, đường dẫn tệp hay thông tin kết nối vào phản hồi công khai.

Không bắt ngoại lệ bên trong giao dịch rồi trả một đối tượng lỗi như thể đường đi bình thường:

```python
# Sai: ngoại lệ đã bị nuốt, khối with có thể commit phần đã làm.
with transaction(db_path) as conn:
    try:
        receipt = apply_order(conn, command)
    except InsufficientStock:
        response = {"error": "out_of_stock"}
```

Trong ví dụ hiện tại, lỗi thiếu tồn xảy ra trước khi ghi đơn, nhưng kiểu xử lý này sẽ nguy hiểm khi nghiệp vụ được mở rộng có thêm thay đổi trước điểm lỗi. Hãy để ngoại lệ đi ra khỏi `with`, rollback xong mới chuyển lỗi thành response ở adapter.

Với ASGI, không chạy trực tiếp các thao tác `sqlite3` đồng bộ chặn luồng trên event loop. Dùng cách chạy đồng bộ mà framework hỗ trợ hoặc lớp truy cập dữ liệu bất đồng bộ phù hợp. Dù dùng mô hình nào, một phiên/giao dịch vẫn không được dùng chung tùy tiện cho nhiều tác vụ đồng thời.

### Worker: commit trước, ACK sau

Worker có thêm một ranh giới ngoài cơ sở dữ liệu: xác nhận với broker rằng thông điệp đã được xử lý. Trình tự mong muốn là:

```text
Nhận thông điệp, chưa ACK
  -> lấy khóa ổn định từ mã nghiệp vụ/thông điệp
  -> place_order
  -> COMMIT thành công
  -> ACK
```

Nếu ACK trước commit rồi tiến trình dừng, broker có thể không giao lại trong khi dữ liệu chưa được lưu. Nếu commit trước ACK rồi tiến trình dừng, broker có thể giao lại; khóa yêu cầu giúp lần xử lý tiếp theo nhận ra kết quả đã có.

| Tình huống | Hành động của worker |
|---|---|
| Thành công hoặc nhận ra yêu cầu đã thành công trước đó | ACK sau khi `place_order` trả về |
| Lỗi lưu trữ có thể phục hồi | Không ACK thành công; retry có giới hạn và khoảng nghỉ |
| Thông điệp sai dữ liệu hoặc xung đột không thể tự hết | Đưa sang luồng lỗi/dead-letter hoặc từ chối theo chính sách broker |
| Lỗi chưa phân loại | Ghi nhận lỗi và áp dụng chính sách thất bại, không giả vờ hoàn tất |

ACK, NACK và dead-letter có API khác nhau giữa các broker; cần kiểm tra cấu hình retry và quy tắc giao lại của hệ thống được dùng. Không diễn giải “commit rồi ACK” thành bảo đảm thực thi đúng một lần trên toàn hệ thống.

## 5. Phân biệt rollback, retry và tác dụng ngoài cơ sở dữ liệu

### Rollback không thu hồi mọi thứ

Nếu trong giao dịch ta gọi dịch vụ gửi email rồi lần ghi đơn tiếp theo thất bại, rollback chỉ hủy dữ liệu chưa commit trong cơ sở dữ liệu. Email có thể đã gửi. Tương tự, rollback không hoàn tác tệp đã ghi, thông báo đã phát hay yêu cầu đã được một dịch vụ ngoài chấp nhận.

Mẫu outbox xử lý khoảng hở giữa dữ liệu nghiệp vụ và ý định phát sự kiện:

1. Cùng một giao dịch, ghi đơn và ghi hàng outbox.
2. Một tiến trình khác đọc các hàng chưa phát.
3. Tiến trình đó gửi sự kiện với `event_id` ổn định.
4. Sau khi nhận xác nhận gửi, nó cập nhật `dispatched_at` trong một giao dịch ngắn khác.

Vẫn có thể dừng sau bước 3 nhưng trước bước 4. Vì vậy sự kiện có thể được gửi lại; bên nhận cần xử lý trùng theo `event_id`. Khi có nhiều tiến trình phát outbox, còn phải thiết kế cơ chế nhận quyền xử lý hàng, timeout và phục hồi. Bảng outbox một mình không giải quyết phần điều phối đó.

“Commit xong rồi gửi ngay trong request” không thay thế được outbox nếu yêu cầu là không làm mất ý định gửi. Tiến trình có thể dừng ngay sau commit và trước lệnh gửi.

### Khi không biết commit đã thành công hay chưa

Không phải lỗi nào ở phía ứng dụng cũng chứng minh cơ sở dữ liệu đã rollback. Đặc biệt với cơ sở dữ liệu qua mạng:

```text
Ứng dụng gửi COMMIT -> cơ sở dữ liệu có thể đã commit
                   -> kết nối đứt trước khi ứng dụng nhận phản hồi
```

Đây là **kết quả chưa xác định từ phía bên gọi**. Một lệnh rollback trên kết nối đã mất không thể đảo ngược commit đã hoàn tất. Cách phục hồi là tra cứu bằng khóa yêu cầu hoặc thực hiện lại cùng khóa qua một giao dịch mới. Không báo chắc chắn “không có thay đổi” chỉ vì người gọi thấy timeout.

Ngay cả với SQLite cục bộ, phản hồi HTTP, đầu ra CLI hoặc ACK có thể bị mất sau commit. Bên gọi cần phân biệt “tôi không nhận được kết quả” với “nghiệp vụ chắc chắn chưa xảy ra”.

### Retry chỉ khi có chiến lược

- Không tự retry lỗi dữ liệu đầu vào hoặc khóa trùng nhưng khác nội dung.
- Phân loại lỗi tạm thời theo driver và cơ sở dữ liệu: bận khóa, deadlock hoặc serialization failure có thể cần thực hiện lại **toàn bộ giao dịch**.
- Mỗi lần thử dùng một giao dịch mới, giữ nguyên khóa yêu cầu và các tham số nghiệp vụ.
- Giới hạn số lần, thời gian chờ và tổng thời hạn. Tránh vòng lặp retry ngay lập tức làm tranh khóa nặng hơn.
- Không tiếp tục dùng một phiên đang ở trạng thái lỗi. Với ORM/driver tương ứng, phải rollback hoặc loại bỏ phiên trước khi làm tiếp.

Trong ví dụ SQLite, hết `timeout` có thể gây lỗi bận khóa. Không xem mọi `sqlite3.Error` là lỗi tạm thời: lỗi lược đồ hoặc ràng buộc có thể cần sửa chương trình hay dữ liệu, không phải chờ thêm.

## 6. Độ dài giao dịch, mức cô lập và savepoint

Atomicity chỉ nói về việc nhóm thay đổi cùng thành công hoặc cùng bị hủy. Nó không tự loại bỏ mọi lỗi cạnh tranh khi nhiều người cùng cập nhật.

Ví dụ hai request cùng đọc tồn kho là 5, mỗi request muốn lấy 4. Nếu cả hai dùng giá trị đọc cũ để ghi tồn là 1, dữ liệu có thể cho thấy hai đơn đã được chấp nhận dù kho không đủ. Trong ví dụ này, câu `UPDATE ... WHERE available >= ?` và cách mở giao dịch ghi của SQLite được dùng cùng ràng buộc dữ liệu để tránh chấp nhận quá tồn.

Ở hệ quản trị khác, tùy nghiệp vụ có thể cần cập nhật có điều kiện, khóa hàng, số phiên bản để kiểm soát cạnh tranh hoặc mức cô lập mạnh hơn. Kiểm thử trên SQLite không chứng minh hành vi khóa hoặc retry tương đương PostgreSQL/MySQL.

Để giảm tranh chấp và nguy cơ deadlock:

- Chuẩn bị đầu vào và kết quả tính toán không phụ thuộc dữ liệu thay đổi trước khi lấy khóa.
- Mở giao dịch gần bước đọc/ghi cần bảo vệ, đóng ngay sau phần ghi cuối cùng.
- Khi cập nhật nhiều tài nguyên, dùng thứ tự nhất quán, chẳng hạn sắp xếp mã sản phẩm trước khi lấy khóa.
- Không giữ giao dịch qua thao tác chờ mạng, chờ người dùng hoặc vòng xử lý lớn không có giới hạn.

Nếu một hàm nghiệp vụ gọi hàm nghiệp vụ khác, không tự mở `BEGIN` lồng nhau trên cùng kết nối. Hãy cho hàm trong dùng giao dịch của tầng ngoài, hoặc thiết kế rõ một unit of work được truyền qua.

**Savepoint** đánh dấu một điểm có thể rollback cục bộ trong giao dịch đang mở. Nó hữu ích khi nghiệp vụ cho phép bỏ một bước tùy chọn mà vẫn tiếp tục phần chính. `RELEASE SAVEPOINT` không tương đương commit giao dịch ngoài; rollback giao dịch ngoài vẫn hủy những thay đổi đã release. Không dùng savepoint để bỏ qua thất bại ở bước bắt buộc như ghi đơn hoặc ghi outbox trong ví dụ này.

## 7. Kiểm chứng ranh giới bằng dữ liệu sau lỗi

Không chỉ kiểm tra hàm có ném ngoại lệ hay không. Phải mở một kết nối khác sau khi thao tác kết thúc để kiểm tra dữ liệu đã commit. Đọc lại bằng chính kết nối còn giao dịch có thể nhìn thấy thay đổi chưa được lưu chính thức.

Với mỗi ca độc lập, bắt đầu bằng cơ sở dữ liệu mới có tồn kho 5:

| Ca kiểm tra | Kết quả mong đợi sau khi kết thúc |
|---|---|
| Khóa `req-1`, số lượng 2 | Tồn 3; một đơn; một hàng outbox |
| Gọi lại `req-1`, cùng mặt hàng và số lượng | Cùng `order_id`; tồn vẫn 3; số hàng không tăng |
| Gọi lại `req-1`, đổi số lượng thành 1 | `RequestKeyConflict`; trạng thái sau lần thành công không đổi |
| Khóa mới, yêu cầu 6 | `InsufficientStock`; tồn 5; không có đơn/outbox |
| Gây lỗi sau khi giảm tồn, trước khi lưu đơn | Tồn 5; không có đơn/outbox |
| Gây lỗi khi ghi outbox sau khi lưu đơn | Tồn 5; không có đơn/outbox |
| Giả lập mất phản hồi sau commit rồi gọi lại cùng khóa | Một đơn duy nhất; trả lại kết quả cũ |

Hai ca retry trong bảng tiếp nối lần thành công của chính chúng; những ca lỗi độc lập phải dùng cơ sở dữ liệu mới để tránh nhầm tồn đầu kỳ.

Một kiểm thử lỗi ở cuối giao dịch bằng thư viện chuẩn, đặt ở tệp kiểm thử riêng khi người học triển khai ví dụ:

```python
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import orders_demo as app


class TransactionBoundaryTests(unittest.TestCase):
    def test_outbox_failure_rolls_back_order_and_stock(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "orders.db"
            app.init_demo(db_path)
            command = app.PlaceOrder("req-fail", "BOOK-DEMO", 2)

            with patch.object(
                app, "insert_outbox", side_effect=RuntimeError("injected failure")
            ):
                with self.assertRaises(RuntimeError):
                    app.place_order(db_path, command)

            conn = app.open_db(db_path)
            try:
                available = conn.execute(
                    "SELECT available FROM inventory WHERE sku = ?",
                    ("BOOK-DEMO",),
                ).fetchone()["available"]
                self.assertEqual(available, 5)
                self.assertEqual(
                    conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0
                )
                self.assertEqual(
                    conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0], 0
                )
            finally:
                conn.close()
```

Lỗi giả lập được đặt sau phần giảm tồn và lưu đơn, nên phép thử xác nhận cả hai phần đó đều được rollback. Đây là bài kiểm tra với dữ liệu tạm, không phải lý do để chèn lỗi vào môi trường đang phục vụ người dùng. Cần bổ sung kiểm thử cạnh tranh và lỗi tích hợp trên đúng loại cơ sở dữ liệu triển khai; kiểm thử trên không thay thế các kiểm thử đó.

Khi ghi log, nên ghi mã thao tác, khóa yêu cầu đã được xử lý phù hợp với chính sách dữ liệu, kết quả `committed`/`rolled_back`/`unknown`, thời gian giao dịch và số lần retry. Không ghi “đã tạo đơn” ngay sau `INSERT` nếu commit chưa hoàn tất. Không đưa payload nhạy cảm hoặc bí mật kết nối vào log để phục vụ kiểm tra ranh giới.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hàm giảm tồn gọi `commit()` trước khi lưu đơn | Tồn đã thành dữ liệu chính thức; lỗi lưu đơn không thể rollback phần này | Bỏ commit khỏi hàm con, truyền cùng kết nối vào các bước; chỉ application service commit sau cả đơn và outbox |
| Bắt lỗi ngay trong `with transaction(...)` rồi trả một đối tượng lỗi | Context manager thấy khối kết thúc bình thường và có thể commit những thay đổi đã làm | Để ngoại lệ thoát khỏi `with`; bắt lỗi và đổi thành mã thoát/response ở adapter sau rollback |
| Gửi email hoặc gọi dịch vụ ngoài trong giao dịch | Giữ khóa lâu; rollback dữ liệu không thu hồi được tác dụng đã xảy ra bên ngoài | Ghi ý định vào outbox trong giao dịch, gửi sau đó bằng tiến trình riêng và giữ `event_id` ổn định |
| Worker ACK trước khi nghiệp vụ commit | Tiến trình có thể dừng sau ACK, khiến thông điệp mất nhưng đơn chưa được lưu | Chỉ ACK sau khi service trả kết quả đã commit; dùng khóa chống trùng để chịu được giao lại |
| Mỗi lần retry tạo một `request_key` mới | Cơ sở dữ liệu xem đó là các yêu cầu độc lập và có thể trừ tồn nhiều lần | Tạo khóa trước lần gửi đầu tiên; giữ nguyên khóa và nội dung khi retry, từ chối dùng lại khóa cho nội dung khác |
| Đọc tồn bằng `SELECT` rồi cập nhật vô điều kiện từ số cũ | Hai bên có thể cùng chấp nhận lượng hàng vượt tồn dù từng giao dịch vẫn nguyên tử | Dùng `UPDATE` có điều kiện và kiểm tra `rowcount`, kèm ràng buộc; chọn cơ chế khóa/cô lập theo hệ quản trị thực tế |
| Với cấu hình `autocommit=True` của ví dụ, gọi `conn.commit()` để kết thúc `BEGIN IMMEDIATE` | Phương thức này không có tác dụng trong chế độ đó; ứng dụng có thể báo xong khi giao dịch SQL còn mở | Dùng SQL `COMMIT`/`ROLLBACK` nhất quán như context manager, hoặc chọn hẳn một chế độ quản lý giao dịch khác và sửa toàn bộ vòng đời tương ứng |
| Dùng chung một kết nối hoặc phiên có giao dịch cho nhiều tác vụ đồng thời | Các request có thể can thiệp vào cùng trạng thái giao dịch, làm sai ranh giới commit/rollback | Tạo phạm vi kết nối/phiên theo thao tác; với ASGI dùng cách truy cập dữ liệu phù hợp mà không chia sẻ phiên đang hoạt động tùy tiện |

## Bài thực hành

Mỗi bài dùng dữ liệu thử riêng; không cộng dồn trạng thái giữa các bài. Các bài 1–3 dùng lược đồ ở mục 3 với `BOOK-DEMO` có tồn ban đầu 5, không có đơn hoặc outbox.

### Bài 1. Đặt ranh giới cho một API đơn giản

API nhận `request_key="ex-1"`, `sku="BOOK-DEMO"`, `quantity=2`. Trình tự đang có là: xác thực JSON → giảm tồn → commit → lưu đơn → ghi outbox → trả HTTP 201. Cả ba thay đổi dữ liệu đều bắt buộc.

**Đầu ra:** Viết lại trình tự có `BEGIN`, `COMMIT` và nhánh `ROLLBACK`; chỉ rõ tầng sở hữu giao dịch và thời điểm trả HTTP 201. Ghi bộ ba `(tồn, số đơn, số outbox)` sau thành công và khi lưu đơn thất bại trên một cơ sở dữ liệu mới độc lập.

### Bài 2. Mất phản hồi và dùng lại khóa

Lần lượt xử lý trên cùng một cơ sở dữ liệu của bài này:

1. `ex-2`, `BOOK-DEMO`, số lượng 2 đã commit, nhưng bên gọi không nhận được phản hồi.
2. Bên gọi gửi lại `ex-2`, cùng mặt hàng và số lượng 2.
3. Bên gọi gửi `ex-2`, cùng mặt hàng nhưng số lượng 1.

**Đầu ra:** Lập bảng kết quả cho ba lần gọi, gồm trạng thái quan sát được, `replayed` nếu có kết quả, quan hệ giữa các `order_id`, tồn và số hàng đơn/outbox. Giải thích tại sao không đổi khóa chỉ vì timeout.

### Bài 3. Chứng minh lỗi cuối giao dịch không để lại dữ liệu dở

Lệnh `ex-3`, `BOOK-DEMO`, số lượng 3 đã giảm tồn và chèn đơn trong giao dịch. Ngay khi gọi `insert_outbox`, phép thử chủ động ném `RuntimeError("outbox unavailable")` thay vì ghi. Đây là lỗi giả lập trong fixture cục bộ, không phải thử trên dữ liệu vận hành.

**Đầu ra:** Viết khung kiểm thử hoặc mô tả chính xác vị trí tiêm lỗi, ngoại lệ mong đợi và ba truy vấn kiểm tra sau khi service thoát. Nêu kết quả của từng truy vấn trên kết nối mới và giải thích vì sao chỉ `assertRaises` chưa đủ.

### Bài 4. Tổng hợp: worker tạo phiếu xuất kho

Một worker xử lý thông điệp tạo phiếu xuất kho gồm ba bước:

1. Giảm tồn của hai sản phẩm.
2. Lưu phiếu xuất và các dòng chi tiết.
3. Gửi thông báo cho hệ thống khác.

Yêu cầu nghiệp vụ: thiếu một sản phẩm thì không được xuất sản phẩm còn lại; worker có thể nhận lại cùng thông điệp; không được làm mất ý định thông báo khi phiếu đã được lưu. Thông điệp có khóa ổn định `export-4`, xuất 3 đơn vị `SKU-A` và 2 đơn vị `SKU-B`.

Ba ca độc lập đều bắt đầu chưa có phiếu, chi tiết hay outbox:

- **Ca A:** Tồn `SKU-A=7`, `SKU-B=1`; xử lý sản phẩm A trước B.
- **Ca B:** Tồn `SKU-A=7`, `SKU-B=4`; giả lập lỗi khi ghi dòng chi tiết thứ hai, sau khi đã giảm tồn cả hai sản phẩm.
- **Ca C:** Tồn `SKU-A=7`, `SKU-B=4`; xử lý thành công, nhưng tiến trình dừng sau commit trước ACK, rồi thông điệp được giao lại.

**Đầu ra:** Vẽ hoặc liệt kê ranh giới giao dịch và gửi thông báo; trả lời năm câu dưới đây; lập bảng tồn hai sản phẩm, số phiếu, số dòng chi tiết và số outbox sau mỗi ca (ca C tính cả lần giao lại).

- Giao dịch bắt đầu và kết thúc ở đâu, phần nào nằm ngoài giao dịch?
- Có được commit sau khi giảm tồn sản phẩm thứ nhất không?
- Lưu dấu hiệu nào để chống xử lý trùng và để phục hồi việc gửi thông báo?
- Điều gì xảy ra nếu tiến trình dừng sau commit nhưng trước ACK?
- Cần kiểm tra những hàng nào sau khi việc ghi dòng chi tiết thứ hai bị lỗi?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Xác thực JSON và giá trị trước → application service mở `BEGIN` → kiểm tra khóa → giảm tồn có điều kiện → lưu đơn → ghi outbox → `COMMIT` → adapter trả HTTP 201. Ngoại lệ ở các bước bắt buộc hoặc commit phải được xử lý bởi chủ sở hữu giao dịch; nếu giao dịch còn mở thì rollback rồi ném lại. Thành công cho `(3, 1, 1)`; lỗi lưu đơn trên dữ liệu mới cho `(5, 0, 0)`. Không commit giữa chừng vì giảm tồn mà không có đơn là trạng thái nghiệp vụ không hợp lệ.

**Bài 2.**

| Lần gọi | Kết quả ở bên gọi | `replayed` và `order_id` | Tồn, đơn, outbox |
|---|---|---|---|
| 1 | Chưa biết kết quả do mất phản hồi; theo dữ kiện, cơ sở dữ liệu đã commit | Service đã tạo đơn mới với một mã X, nhưng bên gọi có thể chưa nhận được X | `(3, 1, 1)` |
| 2 | Thành công, nhận lại kết quả cũ | `True`, trả chính X | `(3, 1, 1)` |
| 3 | `RequestKeyConflict` | Không trả receipt thành công | `(3, 1, 1)` |

Timeout mô tả điều bên gọi quan sát, không chứng minh rollback. Giữ khóa cho phép tìm lại X; đổi khóa sẽ bỏ qua cơ chế nhận diện yêu cầu cũ và có thể tạo đơn thứ hai.

**Bài 3.** Dùng `patch.object(app, "insert_outbox", side_effect=RuntimeError("outbox unavailable"))` bao lời gọi `place_order`, rồi kiểm tra `RuntimeError` thoát ra. Sau khi lời gọi kết thúc, mở kết nối mới và chạy:

```sql
SELECT available FROM inventory WHERE sku = 'BOOK-DEMO';
SELECT COUNT(*) FROM orders;
SELECT COUNT(*) FROM outbox;
```

Kết quả phải lần lượt là `5`, `0`, `0`. Các chuỗi SQL này chỉ chứa hằng của fixture; khi nhận giá trị bên ngoài phải truyền tham số như trong mã mẫu. `assertRaises` chỉ chứng minh có lỗi, không chứng minh hàm con chưa lỡ commit phần giảm tồn hoặc đơn trước đó. Đọc lại dữ liệu là phần xác nhận tính nguyên tử.

**Bài 4.**

- Xác thực hình dạng đầu vào trước; mở giao dịch cho phần kiểm tra trạng thái cần bảo vệ, giảm tồn cả hai sản phẩm, lưu phiếu, chi tiết và bản ghi outbox; commit một lần khi toàn bộ phần bắt buộc hoàn tất.
- Không commit sau sản phẩm thứ nhất. Thiếu tồn hoặc lỗi ghi chi tiết phải làm rollback tất cả thay đổi của phiếu đó.
- Dùng khóa thao tác ổn định có ràng buộc duy nhất, gắn với nội dung nghiệp vụ; lưu outbox cùng phiếu. Bộ phát outbox gửi ngoài giao dịch nghiệp vụ và bên nhận chịu được sự kiện trùng.
- Dừng sau commit nhưng trước ACK có thể khiến broker giao lại. Worker tra khóa và trả kết quả đã có, không giảm tồn lần nữa.
- Sau lỗi ghi chi tiết, mở kết nối mới và xác nhận tồn cả hai sản phẩm không đổi, không có phiếu dở, không có dòng chi tiết và không có hàng outbox của thao tác thất bại.

| Ca | Tồn A, B | Phiếu | Chi tiết | Outbox | Giải thích |
|---|---|---|---|---|---|
| A | `7, 1` | 0 | 0 | 0 | Thiếu B hủy cả phần giảm A trước đó |
| B | `7, 4` | 0 | 0 | 0 | Ghi chi tiết là bước bắt buộc nên lỗi phải rollback toàn bộ |
| C, sau giao lại | `4, 2` | 1 | 2 | 1 | Cùng khóa trả phiếu đã commit, không tạo thêm hàng và chỉ ACK sau khi xác nhận kết quả |

</details>

## Câu hỏi tự kiểm tra

1. Atomicity khác với việc ngăn mọi lỗi cạnh tranh dữ liệu như thế nào?
2. Với cấu hình `sqlite3` của bài, vì sao dùng SQL `COMMIT` thay cho `conn.commit()`?
3. Vì sao `RELEASE SAVEPOINT` không phải là commit của toàn bộ thao tác nghiệp vụ?
4. Outbox đã được ghi cùng đơn có bảo đảm sự kiện chỉ được gửi đúng một lần không? Khoảng hở nào còn tồn tại?
5. Khi nào có thể kết luận một lần gọi lại phải trả kết quả cũ, và khi nào cần từ chối do xung đột khóa?
6. Vì sao chỉ đọc lại bằng kết nối đang có giao dịch chưa đủ để chứng minh dữ liệu đã commit?
7. Nếu lần ghi gặp lỗi lược đồ, tăng số lần retry có sửa được vấn đề không? Khác gì với lỗi bận khóa tạm thời?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Atomicity gom các thay đổi thành cùng thành công hoặc cùng bị hủy. Cạnh tranh còn phụ thuộc cách cập nhật, khóa và mức cô lập; hai giao dịch nguyên tử vẫn có thể dùng dữ liệu đọc cũ nếu thiết kế không bảo vệ bất biến.
2. `autocommit=True` khiến phương thức `commit()`/`rollback()` không có tác dụng. Vì bài mở giao dịch bằng SQL `BEGIN IMMEDIATE`, nó kết thúc giao dịch bằng SQL tương ứng để không báo thành công khi giao dịch còn mở.
3. Savepoint chỉ là mốc bên trong giao dịch ngoài. Release bỏ mốc đó nhưng giao dịch ngoài vẫn có thể rollback cả những thay đổi đã release, nên không được báo hoàn tất dựa vào release.
4. Không. Bộ phát có thể gửi thành công rồi dừng trước khi đánh dấu đã gửi; lần chạy sau sẽ gửi lại. Cần `event_id` ổn định và phía nhận xử lý trùng, ngoài cơ chế điều phối các bộ phát.
5. Chỉ phát lại khi khóa thuộc đúng phạm vi và nội dung nghiệp vụ khớp với kết quả đã lưu. Cùng khóa nhưng khác mặt hàng hoặc số lượng phải bị từ chối, vì trả kết quả cũ sẽ che giấu một yêu cầu khác.
6. Kết nối trong giao dịch thấy cả thay đổi chưa commit của chính nó. Kết nối mới sau khi service kết thúc giúp phép thử quan sát dữ liệu chính thức thay vì vô tình xác nhận trạng thái tạm.
7. Không. Lỗi lược đồ cần sửa lược đồ hoặc mã tương ứng, không phải lặp lại cùng thao tác. Lỗi bận khóa có thể hết khi bên giữ khóa kết thúc, nhưng vẫn phải phân loại, giới hạn retry và bắt đầu giao dịch mới với cùng khóa yêu cầu.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ những thay đổi bắt buộc cùng thành công cho một đơn vị nghiệp vụ.
- [ ] Kiểm tra hàm truy cập dữ liệu không tự commit hoặc đóng kết nối của tầng gọi.
- [ ] Đối chiếu cấu hình driver và câu lệnh kết thúc giao dịch, không trộn hai cơ chế quản lý.
- [ ] Xác nhận nhánh lỗi thoát khỏi giao dịch và được rollback trước khi adapter chuyển thành phản hồi lỗi.
- [ ] Chạy ca lỗi sau giảm tồn và ca lỗi ghi outbox trên dữ liệu thử; kết nối mới phải thấy toàn bộ thay đổi của lần gọi bị hủy.
- [ ] Kiểm tra gọi lại cùng khóa và nội dung trả cùng mã đơn, không tăng số đơn/outbox hoặc giảm tồn thêm.
- [ ] Kiểm tra cùng khóa nhưng khác nội dung bị từ chối và dữ liệu cũ không thay đổi.
- [ ] Xác nhận thành công CLI/API và ACK của worker chỉ xuất hiện sau commit, kể cả đường xử lý phát lại.
- [ ] Tách việc gửi ra ngoài khỏi giao dịch nghiệp vụ; ghi outbox cùng đơn và xác định cách xử lý sự kiện trùng.
- [ ] Kiểm thử cập nhật tồn có cạnh tranh trên đúng hệ quản trị triển khai, không suy diễn hành vi khóa từ SQLite.
- [ ] Giới hạn retry theo loại lỗi, số lần và thời hạn; giữ khóa ổn định và không tái dùng phiên lỗi.
- [ ] Kiểm tra log phân biệt `committed`, `rolled_back`, `unknown` mà không lộ payload nhạy cảm hoặc thông tin kết nối.

## Tổng kết

Điểm cốt lõi là một chủ sở hữu giao dịch, một đơn vị nghiệp vụ rõ ràng và một thời điểm thông báo thành công nằm sau commit. CLI, API và worker chỉ khác cách nhận việc và báo kết quả; chúng không được tạo ra ba cách hiểu khác nhau về lúc dữ liệu đã chính thức có hiệu lực.

## Tài liệu tham khảo

- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu `Connection.autocommit`, điều khiển giao dịch, `in_transaction`, tham số SQL và vòng đời kết nối; chú ý phiên bản Python khi áp dụng cấu hình của bài.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): Tra cứu `BEGIN DEFERRED/IMMEDIATE/EXCLUSIVE`, `COMMIT`, `ROLLBACK` và các điều kiện giao dịch có thể gặp lỗi bận khóa.
- [SQLite — Isolation](https://www.sqlite.org/isolation.html): Đối chiếu khả năng nhìn thấy thay đổi và cách SQLite điều phối đọc/ghi; dùng để phân biệt tính nguyên tử với hành vi cạnh tranh.
- [SQLite — Savepoints](https://www.sqlite.org/lang_savepoint.html): Tra cứu `SAVEPOINT`, `ROLLBACK TO` và `RELEASE`, đặc biệt việc release savepoint bên trong không đồng nghĩa commit giao dịch ngoài.
