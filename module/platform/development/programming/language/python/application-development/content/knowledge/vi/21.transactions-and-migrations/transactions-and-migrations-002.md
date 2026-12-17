# Kiểm chứng tính nhất quán khi nhiều yêu cầu cập nhật cùng dữ liệu với mức cô lập đã chọn

> **Trọng tâm bài học:** Kiểm chứng rằng mọi giao dịch đã commit đều giữ bất biến kho và nhật ký khi nhiều yêu cầu cùng cập nhật dữ liệu. **Nguyên tắc cốt lõi:** Phải kết hợp mức cô lập đã chọn với cập nhật có điều kiện, ranh giới giao dịch và khóa yêu cầu; kiểm tra đồng thời cần quan sát cả quyết định trả về lẫn trạng thái dữ liệu trong cùng ảnh chụp.

## Mục tiêu học tập

- Viết các bất biến về tồn kho, tổng lượng đã giữ và tính duy nhất của quyết định yêu cầu.
- Phân biệt mức cô lập, chế độ WAL và cách bắt đầu giao dịch bằng `BEGIN IMMEDIATE`.
- Thiết kế thao tác giữ hàng nguyên tử, có kiểm tra đầu vào và xử lý yêu cầu lặp.
- Dùng `Barrier`, `Event` và kết nối riêng để kiểm chứng các lịch thực hiện có chủ đích.
- Đối chiếu dữ liệu sau commit, rollback và lỗi khóa bận; xác định phạm vi phải kiểm chứng lại khi đổi hệ quản trị.

Một hàm cập nhật chạy đúng khi gọi riêng lẻ chưa chắc giữ đúng dữ liệu khi hai yêu cầu chạy đồng thời. Vấn đề không chỉ là mỗi câu SQL có thành công hay không, mà là các quyết định đọc, cập nhật, ghi nhận kết quả và xác nhận giao dịch có cùng bảo vệ một quy tắc nghiệp vụ hay không.

Bài học này xây dựng một phép kiểm chứng phòng vệ cho ứng dụng Python: nhiều yêu cầu giữ hàng cùng truy cập một kho thử nghiệm cục bộ. Ta chọn cách cô lập cụ thể, viết bất biến, điều khiển thời điểm xen kẽ giữa các giao dịch, rồi kiểm tra trạng thái đã commit. Không dùng dữ liệu thật, không kết nối dịch vụ bên ngoài và không thực hiện thử nghiệm trên hệ thống đang phục vụ người dùng.

## Từ yêu cầu HTTP đến bất biến trong cơ sở dữ liệu

Giả sử một dịch vụ web có thao tác giữ `q` đơn vị hàng. Hai máy chủ WSGI hoặc ASGI có thể xử lý hai yêu cầu cùng lúc; một tác vụ nền cũng có thể cập nhật chính mặt hàng đó. Vì vậy, khóa trong bộ nhớ của một tiến trình Python không đủ bảo vệ dữ liệu chung giữa các tiến trình.

Dữ kiện của bài thực hành được cố định như sau:

| Thành phần | Quy ước |
|---|---|
| Mặt hàng | `p1` |
| Tồn ban đầu | 10 đơn vị |
| Một yêu cầu giữ hàng | Có khóa yêu cầu, mã hàng và số lượng nguyên dương |
| Hai yêu cầu độc lập để kiểm tra tranh chấp | `A` và `B`, mỗi yêu cầu giữ 6 đơn vị |
| Hoạt động trong một lần kiểm tra | Chỉ giữ hàng, không nhập bổ sung hoặc hủy giữ hàng |
| Yêu cầu gửi lại | Cùng khóa và cùng nội dung phải nhận lại quyết định đã lưu |

Các bất biến cần bảo vệ:

1. **Không giữ vượt tồn:** `available >= 0`.
2. **Bảo toàn số lượng:**

   ```text
   available + tổng quantity của các yêu cầu accepted = 10
   ```

3. **Không trừ hai lần:** mỗi khóa yêu cầu chỉ có một bản ghi quyết định; gửi lại đúng yêu cầu không làm thay đổi tồn kho.
4. **Tồn kho và sổ quyết định đi cùng nhau:** một yêu cầu được chấp nhận phải đồng thời trừ kho và ghi quyết định. Nếu giao dịch thất bại trước commit thì cả hai thay đổi đều không tồn tại.
5. **Không tái sử dụng khóa cho nội dung khác:** cùng khóa nhưng khác mã hàng hoặc số lượng là lỗi, không phải một lần giữ hàng mới.

Với hai yêu cầu khác khóa cùng giữ 6 đơn vị, kết quả đúng là một yêu cầu được chấp nhận, một yêu cầu bị từ chối do thiếu hàng, tồn cuối bằng 4. Không bắt buộc `A` hay `B` thắng. Nếu phép kiểm tra cố định người thắng mà không chủ động sắp lịch, nó đang kiểm tra thứ tự chạy tình cờ thay vì tính nhất quán.

Một kết quả trả về `False` do không đủ hàng vẫn là một **quyết định nghiệp vụ đã commit**. Nó khác với lỗi khóa bận, lỗi kết nối hoặc giao dịch bị hủy. Không được biến tất cả các trường hợp đó thành “hết hàng”.

## Chốt mức cô lập và phạm vi kết luận trước khi kiểm tra

Trong bài thực hành, ta dùng:

- Python từ 3.12 với thư viện chuẩn `sqlite3`.
- Một tệp SQLite tạm trên máy cục bộ, không dùng cơ sở dữ liệu dùng chung với ứng dụng khác.
- Các kết nối riêng, cache riêng, `read_uncommitted=OFF`.
- Chế độ WAL để một kết nối đọc có thể quan sát dữ liệu đã commit trong khi kết nối khác đang giữ giao dịch ghi.
- Mỗi thao tác giữ hàng bắt đầu bằng `BEGIN IMMEDIATE` và kết thúc bằng SQL `COMMIT` hoặc `ROLLBACK`.

Trong cấu hình này, SQLite cô lập các giao dịch theo hướng tuần tự hóa và chỉ cho một giao dịch ghi hoạt động tại một thời điểm trên tệp cơ sở dữ liệu. `BEGIN IMMEDIATE` xin quyền ghi ngay từ đầu, trước khi thực hiện các quyết định đọc của thao tác giữ hàng.

**`BEGIN IMMEDIATE` không phải tên một mức cô lập mới.** Nó là cách bắt đầu giao dịch và xác định thời điểm lấy quyền ghi. WAL cũng không phải mức cô lập: nó thay đổi cơ chế lưu nhật ký và khả năng đọc đồng thời, không biến SQLite thành cơ sở dữ liệu có nhiều người ghi cùng lúc.

Việc chọn cơ chế ghi tương đối thô ở đây là có chủ ý: ta có một fixture ngoại tuyến, dễ tái lập, không cần cài thư viện phụ thuộc hoặc kết nối máy chủ. Đổi lại, các cập nhật lên những mặt hàng khác nhau vẫn tranh quyền ghi trên cùng tệp. Kết quả bài này không phải một phép đo năng lực xử lý của dịch vụ web lớn.

Không dùng `:memory:` một cách mặc định cho phép kiểm tra nhiều kết nối. Các kết nối độc lập có thể nhìn vào những cơ sở dữ liệu trong bộ nhớ khác nhau, khiến phép kiểm tra “đồng thời” thực ra không chia sẻ dữ liệu.

### Mức cô lập không thay thế thiết kế cập nhật

Một thiết kế đầy đủ gồm cả:

```text
bất biến nghiệp vụ
+ ràng buộc của lược đồ
+ câu cập nhật và điều kiện cập nhật
+ ranh giới giao dịch
+ cơ chế cô lập/khóa
+ xử lý lỗi và yêu cầu lặp
```

Chỉ đọc một số tồn kho rồi ghi đè một giá trị đã tính trong Python là một thiết kế cần xem xét đặc biệt khi chuyển sang cơ chế cô lập khác. Không nên suy ra rằng “đã đặt trong transaction” đồng nghĩa với “mọi kiểu đan xen đều an toàn”. Trong ví dụ này, ta vẫn dùng câu trừ kho có điều kiện và kiểm tra số dòng bị tác động, dù đã xin quyền ghi từ đầu.

## Sản phẩm mẫu: thao tác giữ hàng và bộ kiểm tra đầu-cuối

Đầu vào của sản phẩm là kho `p1` có 10 đơn vị, hai yêu cầu `A`, `B` khác khóa cùng giữ 6 đơn vị và các ca độc lập về gửi lại, lỗi trước commit, tranh quyền ghi. Đầu ra là hai tệp Python bên dưới: một fixture tạo cơ sở dữ liệu tạm và một bộ sáu ca `unittest`. Khi các ca đạt, ca hai khóa khác nhau phải trả một `True`, một `False`, với ảnh chụp cuối `(available, accepted_quantity, request_count) = (4, 6, 2)`; không quy định khóa nào thắng.

Một lần gọi dịch vụ đi theo luồng dưới đây. Sau kiểm tra đầu vào, phần đọc quyết định, cập nhật kho và ghi log nằm trong cùng giao dịch:

```mermaid
flowchart TD
    A["Kiểm tra đầu vào"] --> B["BEGIN IMMEDIATE"]
    B --> C{"Khóa yêu cầu đã tồn tại?"}
    C -->|Có| D{"Nội dung trùng khớp?"}
    D -->|Có| E["COMMIT và trả quyết định đã lưu"]
    D -->|Không| F["ROLLBACK và báo xung đột khóa"]
    C -->|Chưa| G["UPDATE có điều kiện đủ tồn"]
    G --> H{"Mặt hàng có tồn tại?"}
    H -->|Không| I["ROLLBACK và báo mã hàng không tồn tại"]
    H -->|Có| J["Ghi accepted hoặc rejected theo số dòng cập nhật"]
    J --> K["COMMIT cả kho và nhật ký"]
    K --> L["Trả quyết định cho bên gọi"]
```

Sơ đồ mô tả đường nghiệp vụ. Lỗi khi xin quyền ghi hoặc lỗi SQL ở các bước sau vẫn phải được truyền ra; nếu giao dịch đã mở thì rollback trước khi đóng kết nối, không đi vào nhánh “thiếu hàng”.

Lược đồ dùng các hàng rào bổ sung:

- Khóa chính của mặt hàng bảo đảm nhận diện rõ dữ liệu cập nhật.
- `CHECK (available >= 0)` ngăn tồn âm ngay tại cơ sở dữ liệu.
- Khóa chính của khóa yêu cầu ngăn ghi hai quyết định cho cùng khóa.
- Khóa ngoại bảo đảm nhật ký quyết định tham chiếu mặt hàng có thật.
- `CHECK (quantity > 0)` ngăn số lượng không hợp lệ lọt qua đường ghi khác.

Các ràng buộc này chưa tự chứng minh công thức bảo toàn giữa hai bảng. Ranh giới giao dịch và cách cập nhật mới kết nối chúng thành một đơn vị nhất quán.

Ba lựa chọn thiết kế cần đối chiếu khi đọc mã:

1. **Lấy quyền ghi trước quyết định đọc:** `BEGIN IMMEDIATE` làm các đơn vị ghi chờ nhau từ đầu, tránh để hai quyết định mới cùng dựa vào một trạng thái cũ. Đánh đổi là chỉ một người ghi trên cả tệp.
2. **Trừ kho và ghi log trong cùng giao dịch:** điều kiện của `UPDATE` cùng `rowcount` quyết định accepted; lỗi tại `before_log` phải trả kho về 10 và không để lại quyết định. Đây là nhánh ngoại lệ được kiểm tra, không phải chỉ ghi lại exception.
3. **Lưu cả từ chối và kiểm tra nội dung theo khóa:** gửi lại không tính lại một quyết định đã commit; đổi số lượng trên cùng khóa gây `IdempotencyConflict`. Thiết kế này giữ hợp đồng yêu cầu lặp rõ ràng kể cả ở biên không đủ hàng.

### Mã fixture cục bộ

Tạo `inventory_fixture.py` trong một thư mục học tập riêng. Đây là mã minh họa cho cơ sở dữ liệu tạm, không phải yêu cầu sửa dự án thật. Không đặt khóa truy cập, địa chỉ máy chủ hoặc dữ liệu của khách hàng vào fixture.

```python
from collections.abc import Callable
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE inventory (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE request_log (
    request_key TEXT PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    accepted INTEGER NOT NULL CHECK (accepted IN (0, 1))
);

INSERT INTO inventory (sku, available) VALUES ('p1', 10);
"""


class IdempotencyConflict(ValueError):
    """Một khóa yêu cầu đã được dùng cho nội dung khác."""


def connect_db(path: Path, *, timeout: float = 5.0):
    # cache=private tránh chia sẻ cache giữa các kết nối của fixture.
    uri = path.resolve().as_uri() + "?cache=private"
    conn = sqlite3.connect(
        uri,
        uri=True,
        timeout=timeout,
        autocommit=True,
    )
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA read_uncommitted = OFF")
    return conn


def initialize(path: Path) -> None:
    conn = connect_db(path)
    try:
        mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
        if mode.lower() != "wal":
            raise RuntimeError("Fixture yêu cầu chế độ WAL")
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def reserve(
    path: Path,
    request_key: str,
    sku: str,
    quantity: int,
    *,
    timeout: float = 5.0,
    before_log: Callable[[], None] | None = None,
) -> bool:
    if not request_key or not sku:
        raise ValueError("Thiếu khóa yêu cầu hoặc mã hàng")
    if (
        not isinstance(quantity, int)
        or isinstance(quantity, bool)
        or quantity <= 0
    ):
        raise ValueError("Số lượng phải là số nguyên dương")

    conn = connect_db(path, timeout=timeout)
    try:
        conn.execute("BEGIN IMMEDIATE")

        previous = conn.execute(
            """SELECT sku, quantity, accepted
               FROM request_log WHERE request_key = ?""",
            (request_key,),
        ).fetchone()

        if previous is not None:
            old_sku, old_quantity, old_accepted = previous
            if (old_sku, old_quantity) != (sku, quantity):
                raise IdempotencyConflict(request_key)
            conn.execute("COMMIT")
            return bool(old_accepted)

        changed = conn.execute(
            """UPDATE inventory
               SET available = available - ?
               WHERE sku = ? AND available >= ?""",
            (quantity, sku, quantity),
        ).rowcount

        if changed not in (0, 1):
            raise RuntimeError("Số dòng cập nhật nằm ngoài dự kiến")

        if changed == 0:
            exists = conn.execute(
                "SELECT 1 FROM inventory WHERE sku = ?", (sku,)
            ).fetchone()
            if exists is None:
                raise LookupError("Mã hàng không tồn tại")

        accepted = changed == 1

        # Chỉ là điểm điều khiển của phép kiểm tra cục bộ.
        # Không nhận callback này từ HTTP hoặc người dùng cuối.
        if before_log is not None:
            before_log()

        conn.execute(
            """INSERT INTO request_log
               (request_key, sku, quantity, accepted)
               VALUES (?, ?, ?, ?)""",
            (request_key, sku, quantity, int(accepted)),
        )
        conn.execute("COMMIT")
        return accepted
    except BaseException:
        # Bắt rộng chỉ để dọn giao dịch rồi ném lại nguyên lỗi.
        # Không coi lỗi hạ tầng là một quyết định từ chối giữ hàng.
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def snapshot(path: Path) -> tuple[int, int, int]:
    """Đọc các giá trị đối chiếu từ cùng một ảnh chụp giao dịch."""
    conn = connect_db(path)
    try:
        conn.execute("BEGIN")
        available = conn.execute(
            "SELECT available FROM inventory WHERE sku = 'p1'"
        ).fetchone()[0]
        accepted_quantity, request_count = conn.execute(
            """SELECT
                   COALESCE(SUM(CASE WHEN accepted = 1
                                     THEN quantity ELSE 0 END), 0),
                   COUNT(*)
               FROM request_log"""
        ).fetchone()
        conn.execute("COMMIT")
        return available, accepted_quantity, request_count
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
```

Ở đây `autocommit=True` điều khiển cách driver Python quản lý giao dịch tự động. Mã chủ động gửi `BEGIN`, `COMMIT`, `ROLLBACK` bằng SQL. Sau `BEGIN`, các câu SQL vẫn nằm trong giao dịch cho đến lệnh kết thúc. Không đổi các lệnh kết thúc đó thành `conn.commit()` hoặc `conn.rollback()` một cách máy móc: với chế độ driver này, hai phương thức đó không thực hiện giao dịch do mã đang quản lý như trên.

`before_log` là một điểm chèn dành riêng cho kiểm tra. Nó cho phép dừng sau câu cập nhật kho nhưng trước khi ghi nhật ký, hoặc tạo một lỗi giả lập tại ranh giới đó. Trong ứng dụng thực, không đặt thao tác mạng, chờ người dùng hay công việc lâu vào vị trí này.

Fixture ghi cả quyết định chấp nhận lẫn từ chối. Vì thế, nếu yêu cầu `B` đã bị từ chối, gửi lại cùng khóa `B` vẫn nhận lại quyết định đó. Muốn thử giữ hàng mới sau khi nhập thêm hàng phải dùng một khóa yêu cầu mới. Đây là hợp đồng nghiệp vụ được chọn, không phải thuộc tính tự có của transaction.

## Vì sao thiết kế này giữ được các bất biến?

Giả sử tất cả thay đổi trong phạm vi bài học đều đi qua `reserve`, trạng thái ban đầu có 10 đơn vị và nhật ký rỗng.

- **Một yêu cầu mới được chấp nhận:** câu cập nhật trừ đúng `q`; điều kiện `available >= q` và ràng buộc không âm cùng bảo vệ giới hạn. Cùng giao dịch đó ghi thêm đúng `q` vào tổng các yêu cầu accepted. Tổng bảo toàn không đổi.
- **Một yêu cầu mới bị từ chối do thiếu hàng:** không trừ kho. Nhật ký chỉ có thêm một dòng `accepted=0`, không góp vào tổng hàng đã giữ.
- **Gửi lại yêu cầu:** đọc quyết định đã lưu, không trừ kho và không chèn thêm dòng.
- **Có lỗi trước commit:** rollback bỏ cả cập nhật kho lẫn quyết định nếu đã ghi.
- **Hai người ghi cùng lúc:** quyền ghi được lấy từ `BEGIN IMMEDIATE`, nên hai đơn vị công việc không đồng thời đi qua đoạn đọc quyết định rồi cập nhật. Một giao dịch hoàn thành hoặc bỏ cuộc trước khi giao dịch kia được thực hiện phần ghi.

Đây là lập luận dựa trên từng phép chuyển trạng thái và bảo đảm của cơ sở dữ liệu. Kiểm tra tự động bên dưới tìm sai sót trong cách hiện thực lập luận đó. Một nghìn lượt chạy thành công vẫn không thể tự thay thế lập luận về mọi cách xen kẽ có thể xảy ra.

## Điều khiển phép kiểm tra thay vì trông chờ may rủi

Một phép kiểm tra đồng thời đáng tin cần ba yếu tố:

1. Mỗi người thực hiện có kết nối và giao dịch riêng.
2. Có điểm đồng bộ thể hiện chính xác trạng thái cần quan sát.
3. Kiểm tra cả kết quả từng yêu cầu và dữ liệu cuối cùng.

`time.sleep()` chỉ làm một luồng chậm hơn; nó không chứng minh luồng kia đã tới câu SQL cần kiểm tra. Bài này dùng:

- `Barrier`: cho hai người thực hiện cùng sẵn sàng trước khi bắt đầu thao tác.
- `Event`: giữ giao dịch đầu tiên tại một điểm xác định cho đến khi phép kiểm tra cho phép tiếp tục.
- Timeout: tránh treo vô hạn nếu có lỗi trong phép kiểm tra.

Không đặt một barrier đòi cả hai người ghi cùng tới nơi **sau** `BEGIN IMMEDIATE`. Người ghi đầu đang giữ quyền ghi, người thứ hai không thể tới barrier; bản thân phép kiểm tra sẽ tự gây kẹt.

### Bộ kiểm tra tự chứa

Đặt tệp sau cạnh `inventory_fixture.py`, với tên `test_inventory_fixture.py`. Mỗi ca kiểm tra tạo một thư mục và tệp cơ sở dữ liệu mới; không dùng lại trạng thái của ca trước.

```python
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import sqlite3
import unittest

from inventory_fixture import (
    IdempotencyConflict,
    initialize,
    reserve,
    snapshot,
)


class InjectedFailure(RuntimeError):
    pass


class InventoryTransactionTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db = Path(self.directory.name) / "inventory.sqlite3"
        initialize(self.db)

    def assert_state(self, available, accepted_quantity, request_count):
        observed = snapshot(self.db)
        self.assertEqual(
            observed, (available, accepted_quantity, request_count)
        )
        actual_available, actual_accepted, _ = observed
        self.assertGreaterEqual(actual_available, 0)
        self.assertEqual(actual_available + actual_accepted, 10)

    def run_pair(self, first, second):
        # Mỗi bộ dữ liệu là (request_key, quantity).
        ready = Barrier(2)

        def call(data):
            key, quantity = data
            ready.wait(timeout=5)
            # reserve mở kết nối trong chính luồng đang sử dụng nó.
            return reserve(self.db, key, "p1", quantity, timeout=5.0)

        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(call, first)
            b = pool.submit(call, second)
            return a.result(timeout=10), b.result(timeout=10)

    def test_exact_remaining_quantity_can_be_reserved(self):
        self.assertTrue(reserve(self.db, "A", "p1", 6))
        self.assertTrue(reserve(self.db, "B", "p1", 4))
        self.assert_state(0, 10, 2)

    def test_two_different_requests_do_not_overreserve(self):
        answers = self.run_pair(("A", 6), ("B", 6))
        self.assertEqual(sorted(answers), [False, True])
        self.assert_state(4, 6, 2)

    def test_same_request_is_applied_once(self):
        answers = self.run_pair(("same-key", 6), ("same-key", 6))
        self.assertEqual(answers, (True, True))
        self.assert_state(4, 6, 1)

    def test_failure_between_update_and_log_rolls_everything_back(self):
        def fail_before_log():
            raise InjectedFailure("Lỗi giả lập trước khi ghi quyết định")

        with self.assertRaises(InjectedFailure):
            reserve(
                self.db, "A", "p1", 6, before_log=fail_before_log
            )
        self.assert_state(10, 0, 0)

        self.assertTrue(reserve(self.db, "A", "p1", 6))
        self.assert_state(4, 6, 1)

    def test_same_key_with_different_payload_is_rejected(self):
        self.assertTrue(reserve(self.db, "A", "p1", 6))
        with self.assertRaises(IdempotencyConflict):
            reserve(self.db, "A", "p1", 2)
        self.assert_state(4, 6, 1)

    def test_uncommitted_write_is_hidden_and_busy_is_not_rejection(self):
        writer_paused = Event()
        release_writer = Event()

        def pause_before_log():
            writer_paused.set()
            if not release_writer.wait(timeout=10):
                raise TimeoutError("Phép kiểm tra không mở khóa người ghi")

        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(
                reserve,
                self.db,
                "A",
                "p1",
                6,
                before_log=pause_before_log,
            )
            try:
                self.assertTrue(writer_paused.wait(timeout=5))

                # A đã cập nhật trong giao dịch nhưng chưa commit.
                # Người đọc khác vẫn thấy trạng thái đã commit ban đầu.
                self.assert_state(10, 0, 0)

                # Không chờ quyền ghi: xác nhận đây là lỗi bận thật sự.
                with self.assertRaises(sqlite3.OperationalError) as error:
                    reserve(self.db, "B", "p1", 6, timeout=0.0)
                primary_code = error.exception.sqlite_errorcode & 0xFF
                self.assertEqual(primary_code, sqlite3.SQLITE_BUSY)
                self.assert_state(10, 0, 0)
            finally:
                release_writer.set()

            self.assertTrue(first.result(timeout=5))

        # B chưa có quyết định nghiệp vụ; thử lại sau khi A commit.
        self.assertFalse(reserve(self.db, "B", "p1", 6))
        self.assertFalse(reserve(self.db, "B", "p1", 6))
        self.assert_state(4, 6, 2)


if __name__ == "__main__":
    unittest.main()
```

Chạy trong thư mục học tập với Python phù hợp:

```bash
python -m unittest -v test_inventory_fixture
```

Đầu ra cần thể hiện cả sáu ca thành công. Đây là tiêu chí để người học tự kiểm tra mã trong môi trường của mình, không phải khẳng định mã đã được chạy trên một máy cụ thể. Nếu có timeout, lỗi mở tệp hoặc SQLite không cung cấp WAL trong môi trường đó, phải ghi nhận lỗi thiết lập hoặc lỗi tiến triển; không bỏ qua ca kiểm tra rồi coi như tính nhất quán đã được xác nhận.

### Lịch thực hiện của ca giữ quyền ghi

```text
Người ghi A              Người đọc kiểm tra        Người ghi B
-----------              ------------------        -----------
BEGIN IMMEDIATE
UPDATE: 10 -> 4
chưa ghi log
phát writer_paused
chờ release_writer       BEGIN đọc
                         thấy tồn 10, log rỗng
                         COMMIT
                                                  BEGIN IMMEDIATE
                                                  nhận SQLITE_BUSY
                                                  không có quyết định
nhận release_writer
INSERT log accepted
COMMIT
                                                  thử lại giao dịch mới
                                                  thấy chỉ còn 4
                                                  ghi rejected, COMMIT
```

Các điểm quan trọng trong lịch này:

- Người đọc không thấy riêng phần kho đã trừ của một giao dịch chưa hoàn tất.
- Người ghi B không trả `False` tại lần bị bận. Lần đó chưa ra quyết định nghiệp vụ.
- Sau khi A commit, B thử lại toàn bộ thao tác và ra quyết định từ trạng thái hiện tại.
- Việc gửi lại B sau quyết định rejected không thêm dòng và không đổi kho.

Ca dùng barrier bổ sung kiểm tra hai lời gọi hoàn tất qua cơ chế chờ khóa bình thường. Nó không buộc cả hai phải cùng thực thi một câu SQL. Điều ta cần là các yêu cầu có thể được tiếp nhận đồng thời mà kết quả vẫn tương đương một thứ tự xử lý hợp lệ.

## Đọc kết quả kiểm tra cho đúng

| Quan sát | Điều đã được kiểm tra | Điều chưa thể suy ra |
|---|---|---|
| Hai khóa khác nhau cho kết quả một nhận, một từ chối | Không giữ vượt tồn trong tình huống cố định | Không chứng minh mọi nghiệp vụ khác đều an toàn |
| Cùng khóa trả hai lần `True`, log chỉ có một dòng | Yêu cầu lặp không trừ hai lần | Không chứng minh việc gửi email hoặc gọi cổng thanh toán chỉ xảy ra một lần |
| Lỗi trước log để lại kho 10, log rỗng | Rollback tại ranh giới cập nhật kho/ghi log | Không phải kiểm tra mất điện hoặc độ bền của thiết bị lưu trữ |
| Đọc khi A dừng vẫn thấy kho 10 | Không lộ cập nhật chưa commit trong cấu hình fixture | Không chứng minh mọi hệ quản trị có cùng ngữ nghĩa đọc |
| B nhận lỗi bận rồi có thể chạy lại | Xung đột được phân biệt với từ chối nghiệp vụ | Không chứng minh đã có chiến lược retry và deadline phù hợp cho dịch vụ thật |

Không chỉ kiểm tra tổng tồn cuối. Ví dụ, tồn cuối 4 nhưng không có log accepted là thất bại về tính nhất quán. Ngược lại, hai câu trả lời “thành công” có thể hợp lệ nếu chúng cùng một khóa yêu cầu và chỉ được áp dụng một lần.

Đọc nhiều bảng để đối chiếu cũng cần cùng một ảnh chụp giao dịch. Nếu lấy số tồn trước một commit rồi lấy tổng log sau commit, bộ số liệu tự ghép có thể vi phạm công thức dù từng trạng thái đã commit đều đúng. Hàm `snapshot` bắt đầu một giao dịch đọc để tránh lỗi đo lường này.

## Khi đưa thiết kế vào dịch vụ web hoặc tác vụ nền

Fixture tập trung vào tính đúng, chưa phải lớp truy cập dữ liệu hoàn chỉnh của ứng dụng. Khi tích hợp vào API, worker nền hoặc công cụ dòng lệnh, cần giữ những ranh giới sau.

### Một đơn vị công việc sở hữu một giao dịch

Không để tầng route đọc tồn kho, một repository khác cập nhật kho, rồi một tác vụ nền mới ghi log trong ba giao dịch tách rời. Phần dịch vụ thực hiện toàn bộ quyết định cần nhất quán trong một giao dịch có chủ sở hữu rõ ràng.

Nếu dùng pool kết nối, phải hoàn tất hoặc rollback giao dịch trước khi trả kết nối về pool. Không để yêu cầu kế tiếp kế thừa một giao dịch đang lỗi hoặc các thiết lập phiên ngoài dự kiến. Không dùng chung một kết nối đang có giao dịch cho nhiều yêu cầu chỉ để giảm chi phí mở kết nối.

Thêm `async` vào hàm xử lý không làm các thao tác cơ sở dữ liệu trở nên tuần tự hóa. Mức cô lập nằm ở cơ sở dữ liệu và giao dịch; cách ứng dụng lập lịch tác vụ là một lớp khác.

### Trả thành công sau commit

Trước `COMMIT`, quyết định vẫn có thể bị rollback. Vì vậy, không trả lời thành công, phát sự kiện “đã giữ hàng” hoặc gửi thông báo cuối cùng trước khi biết giao dịch đã commit.

Nếu phải phát sự kiện sau commit một cách đáng tin cậy, có thể lưu một bản ghi outbox cùng giao dịch với thay đổi nghiệp vụ, rồi để worker phát đi. Bên nhận vẫn cần xử lý lặp. Khóa yêu cầu của cơ sở dữ liệu không tự tạo bảo đảm “đúng một lần” cho mọi tác dụng phụ bên ngoài.

### Retry cần gắn với loại lỗi và toàn bộ đơn vị công việc

Với lỗi khóa bận được phép thử lại:

1. Kết thúc/rollback giao dịch hiện tại nếu nó còn mở.
2. Chờ theo chính sách có giới hạn số lần và tổng thời gian.
3. Mở giao dịch mới và thực hiện lại toàn bộ đơn vị công việc.
4. Giữ nguyên khóa yêu cầu và nội dung của lần gọi ban đầu.
5. Nếu vượt deadline, trả lỗi tạm thời rõ ràng; không đổi thành “thiếu hàng”.

Không retry mọi `OperationalError`, mọi vi phạm ràng buộc hay mọi lỗi xác thực. Ví dụ khóa yêu cầu bị dùng cho nội dung khác cần được xử lý như xung đột hợp đồng, không phải tranh chấp tạm thời.

Nếu mất liên lạc sau khi gửi lệnh commit trên cơ sở dữ liệu máy chủ, bên gọi có thể chưa biết commit đã thành công hay chưa. Thiết kế khóa yêu cầu giúp gửi lại cùng nội dung để tra quyết định đã lưu thay vì tự động trừ thêm lần nữa. Ca kiểm tra hai lần cùng khóa mới xác nhận phần lưu quyết định; kiểm tra đường truyền không chắc chắn phải được bổ sung riêng trong môi trường kiểm thử phù hợp.

### Đừng nhầm an toàn với tiến triển

Từ chối mọi cập nhật cũng có thể giữ tồn không âm, nhưng không tạo ra dịch vụ hữu ích. Ngoài bất biến, cần quan sát:

- Tỷ lệ giao dịch hoàn tất và tỷ lệ phải thử lại.
- Thời gian chờ khóa, thời lượng giao dịch và deadline của yêu cầu.
- Số giao dịch bị hủy do timeout hoặc bị hủy bởi người gọi.
- Khả năng xử lý một yêu cầu hợp lệ sau khi xung đột đã kết thúc.

Bộ kiểm tra có yêu cầu giao dịch hoàn tất và có ca chạy lại B để phân biệt phần nào hai mục tiêu này. Nó chưa phải phép kiểm tra tải, độ công bằng hoặc thông lượng.

## Chuyển sang hệ quản trị khác phải kiểm chứng lại điều gì?

Không chuyển nguyên kết luận “đã qua test SQLite” sang PostgreSQL, MySQL hoặc một dịch vụ dữ liệu khác. Cùng một tên mức cô lập có thể đi kèm cơ chế đọc, khóa và báo lỗi khác nhau; cú pháp `BEGIN IMMEDIATE` cũng không phải cú pháp chung của các máy chủ SQL.

Một kế hoạch kiểm chứng cần ghi rõ:

| Thiết kế được cân nhắc | Câu hỏi cần trả lời trên hệ quản trị đích |
|---|---|
| Cập nhật có điều kiện ở mức `READ COMMITTED` | Hai câu cập nhật cùng hàng được phối hợp thế nào? Điều kiện có được đánh giá trên phiên bản phù hợp sau khi chờ không? Số dòng cập nhật được driver trả về ra sao? |
| Đọc rồi cập nhật với khóa hàng | Hàng nào phải khóa? Khóa được giữ tới lúc nào? Mọi đường ghi có theo cùng quy tắc không? |
| Khóa lạc quan bằng cột phiên bản | Điều kiện cập nhật có chứa phiên bản đã đọc không? Khi không cập nhật được dòng nào, ứng dụng có đọc lại và tính lại toàn bộ quyết định không? |
| `SERIALIZABLE` | Những giao dịch nào có thể bị hủy để giữ khả năng tuần tự hóa? Ứng dụng có retry toàn bộ giao dịch theo đúng loại lỗi không? |
| Bất biến trên nhiều hàng | Cần bảo vệ hàng chung, một tập hàng hay cả điều kiện truy vấn? Việc thêm hàng mới có làm thay đổi tập dữ liệu quyết định không? |

Ví dụ, bất biến “tổng lượng giữ của nhiều kho không vượt hạn mức chung” không còn chỉ nằm trên một hàng tồn kho. Bảo vệ riêng từng hàng khỏi tồn âm chưa đủ để chứng minh hạn mức tổng. Cần thiết kế một điểm phối hợp có ý nghĩa, hoặc mức cô lập và cơ chế phát hiện xung đột phù hợp, rồi viết lại bất biến và lịch kiểm tra tương ứng.

Khi dùng mức cô lập mạnh hơn, việc một giao dịch bị hủy có thể là kết quả đúng của cơ chế phòng vệ. Phép kiểm tra không nên đòi mọi lần thử đều thành công; nó nên đòi mọi giao dịch đã commit đều giữ bất biến và mỗi yêu cầu được xử lý theo chính sách retry đã công bố.

Đối với migration, thêm ràng buộc không âm hoặc khóa duy nhất là một phần của thay đổi lược đồ, không nên chạy trong mỗi yêu cầu giữ hàng. Phải xử lý dữ liệu cũ không hợp lệ và bảo đảm các phiên bản ứng dụng còn chạy đồng thời đều tuân theo hợp đồng mới. Một đường ghi cũ không ghi khóa yêu cầu có thể phá vỡ thiết kế dù đường ghi mới đã qua kiểm tra.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `:memory:` cho từng kết nối rồi báo kiểm tra đồng thời đã đạt | Các kết nối có thể dùng cơ sở dữ liệu riêng, nên không hề kiểm tra tranh chấp chung | Tạo một đường dẫn tệp trong `TemporaryDirectory`, truyền cùng đường dẫn cho các lời gọi; mỗi lời gọi vẫn mở kết nối riêng |
| Dùng chung một kết nối giữa các luồng hoặc chỉ khóa bằng biến Python | Giao dịch bị chia sẻ ngoài ý muốn hoặc khóa chỉ bao phủ một tiến trình, không bao phủ các WSGI worker khác | Để `reserve` sở hữu kết nối và giao dịch của nó; dùng cơ chế phối hợp của cơ sở dữ liệu cho các đường ghi |
| Chờ barrier của cả hai người ghi sau `BEGIN IMMEDIATE` | Người ghi thứ hai đang chờ quyền ghi, không thể tới barrier; phép kiểm tra tự kẹt | Đặt barrier trước thao tác; dùng một `Event` riêng để dừng người ghi đầu, luôn mở event trong `finally` |
| Bắt mọi `OperationalError` rồi trả `False` | Che lấp lỗi khóa bận hoặc lỗi thiết lập thành “thiếu hàng”, làm sai hợp đồng quyết định | Chỉ trả `False` từ nhánh thiếu hàng đã ghi log và commit; kiểm tra mã `SQLITE_BUSY` khi cần nhận diện lỗi bận và thử lại cả giao dịch theo chính sách riêng |
| Đọc tồn và log bằng hai lần đọc độc lập rồi thấy tổng không bằng 10 | Hai lần đọc có thể kẹp một commit, tạo báo động giả từ dữ liệu khác thời điểm | Dùng giao dịch đọc như `snapshot`, rồi kiểm tra đồng thời tồn, tổng accepted và số log |
| Với `autocommit=True`, thay SQL `COMMIT` bằng `conn.commit()` | Phương thức không kết thúc giao dịch do mã chủ động mở theo cấu hình này; đóng kết nối có thể bỏ thay đổi | Giữ SQL `COMMIT` / `ROLLBACK` nhất quán với SQL `BEGIN`; không trộn lẫn hai mô hình quản lý giao dịch |
| Ghi log sau một commit riêng hoặc trả thành công trước commit | Có thể có kho bị trừ nhưng không có quyết định, hoặc người gọi nhận thành công cho dữ liệu bị rollback | Ghi cả kho và log trong một giao dịch; chỉ trả quyết định sau SQL `COMMIT`, kiểm tra lỗi chèn tại `before_log` |

## Bài thực hành

Mỗi bài dùng fixture cục bộ mới, không cộng dồn trạng thái; tồn ban đầu của `p1` là 10 và log rỗng trừ khi đề nói rõ. Các bài đầu luyện kết quả cơ bản, sau đó xử lý biên, rollback, kiểm tra chất lượng phép đo và thiết kế bất biến rộng hơn.

1. **Hai yêu cầu hợp lệ:** Cho hai yêu cầu khác khóa `A`, `B`, mỗi yêu cầu giữ 5 đơn vị. Viết một ca dùng `run_pair` và `assert_state`, nêu hai quyết định, tồn cuối, tổng accepted và số dòng log cần khẳng định.
2. **Biên đúng bằng tồn và yêu cầu lặp:** Cho hai lời gọi đồng thời cùng khóa `same-key`, cùng giữ 10 đơn vị. Viết ca kiểm tra hai kết quả trả về và ảnh chụp cuối, chỉ rõ có bao nhiêu đơn vị thực sự bị trừ và bao nhiêu dòng log.
3. **Quyết định từ chối bền vững theo khóa:** Gọi giữ 11 đơn vị với khóa `R` hai lần tuần tự. Viết các khẳng định cho từng lần gọi và ảnh chụp cuối; phân biệt số lần gọi với số quyết định được lưu.
4. **Lỗi giữa hai thay đổi:** Dùng callback `before_log` ném `InjectedFailure` cho yêu cầu `A` giữ 6. Viết ca xác nhận exception, đọc lại bằng `snapshot` rồi gửi lại cùng khóa không có callback. Nêu hai ảnh chụp cần đạt và giải thích vì sao chỉ kiểm tra exception là chưa đủ.
5. **Rà soát phép kiểm tra bị tách dữ liệu:** Một bản chỉnh sửa truyền tệp `one.sqlite3` cho `A` và `two.sqlite3` cho `B`; mỗi tệp được tạo riêng với 10 đơn vị, mỗi yêu cầu giữ 6. Lập bảng dự đoán quyết định và ảnh chụp từng tệp, kết luận phép đo có kiểm chứng tranh chấp chung không, rồi nêu một sửa đổi để khôi phục mục tiêu đó.
6. **Thiết kế cho nhiều kho:** Trong fixture mới có hai kho, tồn ban đầu `w1=6`, `w2=6`, tổng lượng được giữ chưa hủy trên mọi kho không được vượt hạn mức chung 8. Hai yêu cầu khác khóa cùng muốn giữ 5 từ hai kho khác nhau. Viết bất biến tồn từng kho và hạn mức tổng; lập bảng một kết quả commit hợp lệ, một kết quả phải loại bỏ, rồi mô tả điểm phối hợp và dữ liệu cần đọc trong cùng giao dịch. Chỉ thiết kế trên giấy cho fixture, không thay đổi dịch vụ thật.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Dùng `answers = self.run_pair(("A", 5), ("B", 5))`, kiểm tra `answers == (True, True)` và `self.assert_state(0, 10, 2)`. Cả hai quyết định đều hợp lệ ở bất kỳ thứ tự tuần tự nào vì tổng yêu cầu đúng bằng tồn.
2. Dùng cặp `("same-key", 10)` cho cả hai đầu vào; kiểm tra `(True, True)` và `self.assert_state(0, 10, 1)`. Hai lần gọi nhận cùng một quyết định nhưng chỉ một lần trừ 10, vì lời gọi sau tìm được log có cùng nội dung.
3. Cả hai `reserve(self.db, "R", "p1", 11)` phải trả `False`; `self.assert_state(10, 0, 1)` sau mỗi lần. Lần đầu ghi rejected vì 11 vượt tồn, lần sau đọc quyết định đó nên hai lần gọi chỉ có một log.
4. Sau `assertRaises(InjectedFailure)` phải có `self.assert_state(10, 0, 0)`. Sau `reserve(self.db, "A", "p1", 6)` không callback phải có `True` và `self.assert_state(4, 6, 1)`. Exception chỉ cho biết đường điều khiển bị ngắt; hai ảnh chụp mới cho biết cập nhật đầu đã rollback và khóa chưa bị lưu dở.
5. `one.sqlite3`: A nhận `True`, ảnh chụp `(4, 6, 1)`; `two.sqlite3`: B nhận `True`, ảnh chụp `(4, 6, 1)`. Hai người không còn tranh chấp cùng dữ liệu, nên thành công không chứng minh kho chung được bảo vệ. Truyền cùng một đường dẫn đã khởi tạo cho A và B, nhưng vẫn mở kết nối riêng; khi đó cần một nhận, một từ chối và ảnh chụp chung `(4, 6, 2)`.
6. Đặt `r1`, `r2` là tổng lượng accepted chưa hủy theo kho: `available_w1 + r1 = 6`, `available_w2 + r2 = 6`, từng tồn không âm và `r1 + r2 <= 8`. Một kết quả hợp lệ là nhận 5 ở w1, từ chối ở w2: tồn `(1, 6)`, tổng giữ 5; chiều ngược lại cũng hợp lệ. Nhận cả hai cho tồn `(1, 1)` giữ tổng 10, phải loại bỏ dù từng kho không âm. Cần phối hợp cả quyết định theo hạn mức, không chỉ khóa riêng từng kho: trong cấu hình SQLite của bài, lấy quyền ghi từ đầu rồi đọc tổng hiện hành, cập nhật kho và ghi log cùng giao dịch; trên máy chủ khác có thể dùng một hàng hạn mức chung được khóa và cập nhật nhất quán. Mọi đường ghi và hủy giữ phải theo cùng quy tắc. Chọn cơ chế khóa trước khi xác định tập hàng và bất biến dễ dẫn tới bảo vệ nhầm phạm vi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `BEGIN IMMEDIATE`, WAL và mức cô lập không phải ba tên gọi của cùng một khái niệm?
2. Điều gì xảy ra với phép đối chiếu nếu đọc tồn trước commit nhưng đọc tổng log sau commit?
3. Tại sao từ chối do thiếu hàng có thể được lưu, còn lỗi `SQLITE_BUSY` trong ca kiểm tra lại không được coi là một quyết định rejected?
4. Bất biến tồn không âm có đủ chứng minh phép giữ hàng đúng không? Nêu một trạng thái sai vẫn có tồn không âm.
5. Vì sao hai lần trả về `True` có thể là đúng đối với cùng khóa nhưng sai với hai khóa khác nhau cùng giữ 6 đơn vị từ tồn 10?
6. Sáu ca kiểm tra đều đạt trên SQLite có chứng minh dịch vụ sẽ giữ đúng bất biến khi chuyển sang PostgreSQL hoặc đổi lược đồ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. `BEGIN IMMEDIATE` chọn thời điểm xin quyền ghi; WAL là cơ chế nhật ký cho phép đọc đồng thời với người ghi trong cấu hình này; mức cô lập nói về cách các giao dịch quan sát và tác động lẫn nhau. Thay một yếu tố không tự biến nó thành yếu tố kia.
2. Bộ số liệu có thể không thuộc một trạng thái đã commit nào nên công thức bảo toàn có thể bị báo sai giả. Giao dịch đọc trong `snapshot` giữ các lần đọc thuộc cùng ảnh chụp.
3. Thiếu hàng là kết luận từ trạng thái được đọc trong giao dịch và đã ghi log, commit. `SQLITE_BUSY` ở đầu giao dịch chỉ cho biết chưa lấy được quyền ghi nên chưa có quyết định nghiệp vụ; cần truyền lỗi hoặc thử lại có giới hạn theo hợp đồng.
4. Không. Tồn 4 nhưng log rỗng sau khi giữ 6 không âm nhưng vi phạm bảo toàn và tính nguyên tử giữa kho với log. Cần kiểm tra đồng thời nhiều bất biến, không chỉ một cột.
5. Cùng khóa, cùng nội dung đại diện một yêu cầu và có thể trả lại cùng log accepted; tổng trừ chỉ 6. Hai khóa khác nhau là hai quyết định độc lập, không thể cùng giữ tổng 12 khi chỉ có 10 trong phạm vi không nhập hàng của bài.
6. Không. Kết quả chỉ bao phủ fixture, lịch và cấu hình đã nêu. Cơ chế đọc/khóa, mã lỗi, ràng buộc hoặc đường ghi mới có thể thay đổi lập luận; phải chốt cấu hình đích rồi kiểm chứng lại bất biến và chính sách retry.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ phiên bản Python từ 3.12, cấu hình cache riêng, `read_uncommitted=OFF`, WAL và SQL `BEGIN IMMEDIATE` của fixture.
- [ ] Mọi ca chỉ dùng tệp tạm cục bộ mới, không dùng dữ liệu thật hoặc cơ sở dữ liệu đang phục vụ người dùng.
- [ ] Hai người thực hiện mở kết nối riêng tới cùng một tệp trong ca tranh chấp.
- [ ] `reserve` cập nhật kho và ghi log trong cùng giao dịch, chỉ trả quyết định sau commit.
- [ ] Ca hai khóa giữ 6 từ tồn 10 có đúng một nhận, một từ chối và ảnh chụp `(4, 6, 2)`.
- [ ] Ca cùng khóa, cùng nội dung chỉ có một log và một lần trừ kho; khác nội dung báo xung đột khóa.
- [ ] Ca lỗi tại `before_log` để lại tồn 10, tổng accepted 0, log rỗng và cho phép gửi lại hợp lệ.
- [ ] Ca chờ có timeout và luôn mở event trong `finally`; không đặt barrier của hai người ghi sau khi một người đã lấy quyền ghi.
- [ ] Lỗi khóa bận được phân biệt với rejected; không retry mọi lỗi và không che lỗi thiết lập thành kết quả nghiệp vụ.
- [ ] Mọi phép đối chiếu tồn với log đọc cùng ảnh chụp, kiểm tra cả bảo toàn, tồn không âm và số quyết định.
- [ ] Ghi nhận đủ kết quả sáu ca, không bỏ qua ca lỗi; chưa chạy thì không tuyên bố đã xác nhận thực nghiệm.
- [ ] Khi đổi hệ quản trị, migration hoặc thêm đường ghi, đã liệt kê phạm vi cần kiểm chứng lại trước khi áp dụng kết luận.

## Kết luận

Kiểm chứng tính nhất quán không bắt đầu từ việc tạo thật nhiều luồng. Nó bắt đầu từ một bất biến có thể tính được, một ranh giới giao dịch rõ ràng và một lựa chọn cô lập được mô tả chính xác.

Trong fixture này, quyền ghi được lấy từ đầu giao dịch, câu cập nhật có điều kiện ngăn trừ vượt tồn, log quyết định nằm cùng commit, và khóa yêu cầu bảo vệ việc gửi lại. Các phép kiểm tra chủ động tạo tranh chấp, đọc trong lúc chưa commit và gây lỗi ở ranh giới thay đổi dữ liệu. Khi chuyển hệ quản trị, thay lược đồ hoặc thêm một đường ghi mới, cần kiểm chứng lại cùng các bất biến, không chỉ chạy lại một kiểm tra tuần tự rồi tin rằng transaction đã giải quyết mọi vấn đề.

## Tài liệu tham khảo

- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu `autocommit`, điều khiển giao dịch bằng SQL, kết nối và thông tin mã lỗi SQLite do driver cung cấp.
- [SQLite — Isolation In SQLite](https://www.sqlite.org/isolation.html): Tra cứu cách cô lập kết nối, giới hạn một người ghi và ảnh chụp đọc trong chế độ WAL.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): Đối chiếu `BEGIN DEFERRED`, `BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK` và các trường hợp `SQLITE_BUSY`.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): Tra cứu cơ chế WAL, khả năng đọc đồng thời với người ghi và các giới hạn triển khai cần xét khi tạo fixture.
