# Giữ nhất quán dữ liệu với sự kiện hoặc tác vụ ngoài khi giao dịch rollback hay công việc chạy lại

> **Trọng tâm bài học:** Giữ dữ liệu nghiệp vụ và ý định tạo tác vụ nhất quán khi rollback, tiến trình dừng hoặc thông điệp được giao lại. **Nguyên tắc cốt lõi:** Commit dữ liệu và outbox trong cùng giao dịch cục bộ; dùng định danh ổn định và chống lặp tại nơi tạo hiệu ứng, thay vì kỳ vọng rollback thu hồi được thao tác ngoài.

## Mục tiêu học tập

- Phân tích ba cửa sổ lỗi của ghi kép: gửi trước commit, dừng sau commit và mất xác nhận sau khi bộ nhận đã xử lý.
- Thiết kế giao dịch ghi đồng thời dữ liệu nghiệp vụ và outbox, không giữ khóa trong lúc gọi bên ngoài.
- Phân biệt phạm vi của `request_key`, `event_id` và `operation_key`; phát hiện cùng khóa nhưng khác nội dung.
- Kiểm chứng rollback và giao lại bằng trạng thái bền vững ở cả bên gửi lẫn bộ nhận giả lập.
- Lập kế hoạch retry, đối soát và migration không làm mất công việc đang chờ hoặc vô hiệu hóa chống lặp.

Một ứng dụng Python có thể ghi đơn hàng vào cơ sở dữ liệu rồi tạo tác vụ gửi thông báo, cập nhật chỉ mục tìm kiếm hoặc đồng bộ sang dịch vụ khác. Giao dịch của cơ sở dữ liệu chỉ bảo vệ những thay đổi nằm trong phạm vi của nó. Khi một bước nằm ngoài phạm vi đó, lệnh `ROLLBACK` không thể thu hồi thông báo đã gửi hay xóa tác vụ đã được hệ thống khác nhận.

Bài học thuộc phần **Giao dịch và migration** của module phát triển ứng dụng Python. Nội dung áp dụng cho công cụ dòng lệnh, dịch vụ web WSGI/ASGI và tiến trình tác vụ nền: đặt ranh giới giao dịch, lưu ý định gửi sự kiện, xử lý chạy lại và giữ khả năng phục hồi qua lần triển khai mới. Toàn bộ ví dụ thực hành chỉ dùng SQLite cục bộ và bộ nhận giả lập, không có kết nối mạng, email thật hoặc hàng đợi thật.

Kiến thức nền cần có là `COMMIT`, `ROLLBACK`, khóa duy nhất và cách quản lý kết nối cơ sở dữ liệu trong Python.

## 1. Xác định điều cần luôn đúng trước khi chọn thư viện

Xét nghiệp vụ tạo đơn hàng và tạo một thông báo cho đơn đó. Các điều kiện mong muốn là:

- Đơn hàng rollback thì không tồn tại ý định thông báo đã commit cho đơn ấy.
- Đơn hàng đã commit thì ý định thông báo không biến mất chỉ vì tiến trình web dừng.
- Một sự kiện bị giao nhiều lần không tạo nhiều thông báo nghiệp vụ giống nhau.
- Công việc chưa hoàn tất vẫn có dấu vết để thử lại hoặc đối soát.

Hai điều kiện đầu liên quan đến **tính nguyên tử của dữ liệu và ý định gửi**. Điều kiện thứ ba liên quan đến **tính lũy đẳng**, còn gọi là idempotency: thực hiện lại cùng một thao tác logic không làm phát sinh thêm hiệu ứng nghiệp vụ. Điều kiện cuối liên quan đến độ bền, khả năng quan sát và vận hành phục hồi.

Không nhất thiết mọi nơi phải thay đổi cùng thời điểm. Trạng thái đơn có thể hiển thị trước thông báo một khoảng ngắn, miễn là hệ thống nói rõ trạng thái đang chờ và có cơ chế hoàn tất. Đây là nhất quán cuối cùng có kiểm soát, không phải bỏ qua lỗi.

### Những gì rollback có thể và không thể hoàn tác

| Thao tác | Có được giao dịch cơ sở dữ liệu hiện tại bảo vệ không? |
|---|---|
| Thêm đơn và thêm dòng outbox trên cùng kết nối, cùng giao dịch | Có, nếu dùng cơ chế lưu trữ hỗ trợ giao dịch |
| Ghi sang cơ sở dữ liệu khác bằng kết nối riêng | Không tự động, dù hai bên đều dùng SQL |
| Đăng tác vụ vào một broker độc lập | Không tự động |
| Gọi API hoặc gửi email | Không |
| Sửa biến Python, ghi file, thay đổi cache bên ngoài | Không tự động |

Trong ORM, hai lời gọi trông giống nhau không đồng nghĩa chúng cùng một giao dịch. Cần xác nhận chúng dùng đúng cơ sở dữ liệu và cùng đơn vị giao dịch. Một callback trong tiến trình cũng không tự trở thành dữ liệu bền vững.

## 2. Bài toán ghi kép và những cửa sổ lỗi

Cách viết sau có lỗi dù được đặt trong một khối giao dịch:

```python
# Mã minh họa lỗi, không phải API cụ thể của một framework.
with database_transaction():
    order = insert_order()
    publish_task(order.id)
    update_inventory()  # Có thể phát sinh lỗi và làm rollback.
```

Nếu hàng đợi đã nhận tác vụ trước khi `update_inventory()` thất bại, worker có thể xử lý một đơn không tồn tại. Worker còn có thể chạy ngay khi giao dịch chưa commit và không đọc được đơn.

Đưa `publish_task()` ra sau giao dịch tránh việc công bố dữ liệu chưa commit, nhưng tạo cửa sổ lỗi khác:

```text
T1: Cơ sở dữ liệu commit đơn thành công.
T2: Tiến trình dừng trước khi đăng tác vụ.
Kết quả: Có đơn nhưng không có tác vụ, nếu không có cơ chế phục hồi khác.
```

Còn một cửa sổ khó thấy hơn:

```text
T1: Bộ nhận đã chấp nhận yêu cầu.
T2: Phản hồi bị mất hoặc tiến trình gửi dừng.
T3: Bên gửi chưa kịp ghi nhận thành công, nên gửi lại.
Kết quả: Cùng một thao tác có thể đến bộ nhận nhiều lần.
```

Timeout chỉ cho biết bên gửi chưa nhận được kết quả đúng hạn. Nó không chứng minh bên nhận chưa làm gì. Không được dựa vào timeout để sinh một khóa thao tác mới rồi coi lần gửi sau là một nghiệp vụ khác.

| Điểm lỗi | Gửi trước commit | Chỉ gửi sau commit | Outbox và bộ nhận chống lặp |
|---|---|---|---|
| Giao dịch nghiệp vụ rollback | Có thể đã gây hiệu ứng sai | Không gửi nếu callback đúng vòng đời | Dòng outbox cũng rollback |
| Tiến trình dừng ngay sau commit | Có thể đã gửi quá sớm | Có thể mất lần gửi | Ý định còn trong outbox |
| Đã gửi nhưng chưa đánh dấu xong | Có thể gửi trùng khi thử lại | Vẫn có thể gửi trùng | Gửi lại cùng khóa, bộ nhận chặn hiệu ứng trùng |

Các bảo đảm ở cột cuối còn phụ thuộc độ bền cơ sở dữ liệu, việc worker tiếp tục chạy và hợp đồng chống lặp của bộ nhận. Chỉ có bảng outbox mà không có tiến trình quét thì chưa bảo đảm công việc cuối cùng sẽ được thực hiện.

## 3. Callback sau commit giải quyết được đến đâu?

Callback sau commit là hàm chỉ chạy khi giao dịch ngoài cùng commit thành công. Cơ chế đúng phải bỏ callback của phần công việc đã rollback, bao gồm trường hợp rollback đến savepoint nếu framework hỗ trợ giao dịch lồng nhau bằng savepoint.

Callback hữu ích để:

- Tránh worker đọc dữ liệu chưa commit.
- Kích hoạt một thao tác phụ có thể mất mà không làm sai nghiệp vụ.
- Đánh thức worker sau khi đã ghi outbox, giúp giảm thời gian chờ lần quét tiếp theo.

Callback không tự giải quyết được:

- Tiến trình chết sau commit nhưng trước khi callback chạy.
- Broker từ chối kết nối hoặc không xác định được kết quả gửi.
- Callback đã gửi thành công nhưng bị chạy lại sau một cơ chế khôi phục khác.

Một mẫu phù hợp là **ghi outbox trong giao dịch, đánh thức worker sau commit, vẫn có vòng quét định kỳ**. Tín hiệu đánh thức có thể mất; dòng outbox mới là nguồn công việc bền vững.

Nếu callback báo lỗi, giao dịch đã commit không thể bị đảo ngược chỉ vì callback ném ngoại lệ. API cần tránh diễn đạt rằng “tạo đơn thất bại hoàn toàn” trong khi đơn đã tồn tại. Khi client gửi lại, một khóa yêu cầu ổn định phải giúp tìm lại kết quả cũ thay vì tạo đơn thứ hai.

Không đăng tác vụ trong `finally`: khối này chạy cả khi rollback. Cũng không coi một hook “sau khi lưu đối tượng” là “sau commit”. Lưu một bản ghi và commit giao dịch ngoài cùng là hai thời điểm khác nhau.

## 4. Transactional outbox: commit cả dữ liệu và ý định gửi

Outbox là bảng lưu sự kiện hoặc lệnh cần chuyển ra ngoài. Ứng dụng ghi dữ liệu nghiệp vụ và dòng outbox trong **cùng một giao dịch cục bộ**:

```mermaid
flowchart TD
    A["Nhận yêu cầu tạo đơn"] --> B["BEGIN: ghi đơn và outbox"]
    B --> C{"Lỗi trước commit?"}
    C -->|Có| D["ROLLBACK: không giữ đơn hoặc ý định mới"]
    C -->|Không| E["COMMIT: lưu bền cả dữ liệu và ý định"]
    E --> F["Dispatcher đọc outbox đã commit"]
    F --> G["Bộ nhận commit inbox và hiệu ứng cùng giao dịch"]
    G --> H["Dispatcher đánh dấu đã chuyển giao"]
    G -->|Dừng trước khi đánh dấu: gửi lại cùng khóa| F
    H --> I["Hoàn tất lần chuyển giao"]
```

Không cần giữ giao dịch tạo đơn mở trong suốt lúc gửi. Việc chờ mạng trong giao dịch kéo dài thời gian giữ khóa mà vẫn không biến lời gọi mạng thành thao tác có thể rollback.

Một dòng outbox thường cần các thông tin sau:

| Trường | Vai trò |
|---|---|
| `event_id` | Định danh ổn định của một sự kiện logic, không đổi qua các lần gửi |
| `event_type`, `schema_version` | Cho biết ý nghĩa và cấu trúc dữ liệu |
| `aggregate_id` | Thực thể nghiệp vụ liên quan, chẳng hạn mã đơn |
| `payload` | Ảnh chụp dữ liệu cần giao, đủ để tái gửi nhất quán |
| `created_at`, `available_at` | Theo dõi tuổi công việc và thời điểm thử tiếp |
| `status`, `attempts`, `last_error` | Phân biệt đang chờ, đang xử lý, cần thử lại, cần xử lý thủ công |
| `lease_until`, `claim_token` | Khi nhiều worker cần phân công và thu hồi công việc bị bỏ dở |

Ví dụ thực hành phía dưới dùng một cờ `delivered` để làm rõ cơ chế tối thiểu. Một hệ thống có vận hành thực tế thường cần các trạng thái và thời hạn đầy đủ hơn.

### Payload không nên thay đổi theo lần gửi

Giả sử lần gửi đầu chứa số lượng 2. Sau đó người dùng sửa đơn thành số lượng 3. Nếu worker đọc lại đơn để dựng payload cho cùng `event_id`, lần gửi lại sẽ có nội dung khác. Bộ nhận không thể biết đó là bản sửa hợp lệ hay lỗi tái sử dụng khóa.

Cần phân biệt:

- **Sự kiện:** mô tả một sự việc đã xảy ra, ví dụ `order.created` phiên bản 1. Nội dung của sự kiện đã tạo phải ổn định.
- **Lệnh:** yêu cầu làm một việc, ví dụ cập nhật chỉ mục tới phiên bản đơn 7. Phải định nghĩa rõ khóa thao tác, phiên bản và cách xử lý lệnh đã lỗi thời.

Không chỉ đưa một ID vào hàng đợi rồi giả định đọc trạng thái hiện tại luôn tương đương với đọc sự kiện lịch sử. Có trường hợp cách đó đúng, nhưng đó phải là lựa chọn có chủ đích của nghiệp vụ.

## 5. Chạy lại an toàn cần chống lặp ở đúng nơi

Outbox thường đưa đến mô hình giao ít nhất một lần: nếu chưa xác nhận hoàn tất thì có thể giao lại. Cơ chế này ưu tiên không làm mất ý định, nhưng chấp nhận thông điệp trùng.

Ba loại khóa thường xuất hiện ở ba ranh giới khác nhau:

| Khóa | Được giữ ổn định khi nào? | Ngăn điều gì? |
|---|---|---|
| `request_key` | Client gửi lại cùng yêu cầu tạo đơn | Tạo nhiều đơn vì retry HTTP hoặc chạy lại CLI |
| `event_id` | Outbox gửi lại một sự kiện đã tạo | Bộ nhận áp dụng lại cùng sự kiện |
| `operation_key` | Một tác vụ gọi lại cùng thao tác tại dịch vụ ngoài | Dịch vụ ngoài thực hiện cùng hiệu ứng nhiều lần |

Một sự kiện có thể tạo nhiều thao tác khác nhau. Khi đó khóa thao tác có thể được dẫn xuất ổn định từ `event_id` và tên thao tác, thay vì dùng một khóa chung khiến hai thao tác hợp lệ triệt tiêu nhau. Phạm vi khóa phải bao gồm đúng bên nhận, tài khoản hoặc tenant theo hợp đồng; không dùng một khóa ngắn trùng nhau giữa các khách hàng.

Không dùng số lần thử, ID tiến trình hay thời gian hiện tại làm phần thay đổi của khóa chống lặp. Những giá trị đó hữu ích cho log từng lần thử, không phải để định danh nghiệp vụ.

### Inbox của consumer phải cùng giao dịch với hiệu ứng cục bộ

Một consumer có thể có bảng inbox với khóa duy nhất `(consumer_name, event_id)`. Thuật toán khái niệm:

```text
nhận thông điệp
BEGIN
  thử ghi khóa inbox và dấu vân tay nội dung
  nếu khóa chưa có:
    thực hiện thay đổi nghiệp vụ trong cùng cơ sở dữ liệu
  nếu khóa đã có:
    kiểm tra nội dung tương thích với lần trước, không làm lại hiệu ứng
COMMIT
xác nhận thông điệp với broker
```

Nếu thay đổi nghiệp vụ thất bại, dòng inbox phải rollback cùng nó. Nếu consumer chết sau commit nhưng trước xác nhận, broker giao lại và inbox ngăn hiệu ứng trùng.

Hai cách tách rời sau đều sai:

- Ghi inbox thành công, commit, rồi mới sửa nghiệp vụ: chết ở giữa sẽ khiến lần chạy lại bỏ qua công việc chưa làm.
- Sửa nghiệp vụ, commit, rồi mới ghi inbox: chết ở giữa sẽ khiến lần chạy lại làm nghiệp vụ lần nữa.

Khóa duy nhất trong cơ sở dữ liệu xử lý cả hai worker nhận đồng thời. Mẫu “kiểm tra chưa có rồi thực hiện” mà không có ràng buộc và giao dịch nguyên tử vẫn có race condition.

### Inbox không bọc được một API bên ngoài

Nếu consumer còn gọi API ngoài thì ranh giới ghi kép lại xuất hiện. Ghi `processed = true` trước lời gọi có nguy cơ mất việc; ghi sau lời gọi có nguy cơ lặp hiệu ứng. Giải pháp phụ thuộc bên nhận:

1. Bên nhận hỗ trợ idempotency key bền vững: gửi lại cùng khóa và cùng nội dung, kiểm tra kết quả theo hợp đồng.
2. Bên nhận cho phép tra cứu trạng thái bằng mã tham chiếu ổn định: đối soát khi kết quả chưa rõ, không vội tạo thao tác mới.
3. Bên nhận không có cả hai: không thể hứa bảo đảm một hiệu ứng duy nhất chỉ bằng một cờ trong cơ sở dữ liệu bên gửi. Cần chấp nhận và xử lý khả năng trùng, thay đổi quy trình hoặc chọn kênh có bảo đảm phù hợp hơn.

Bộ nhận cần từ chối trường hợp cùng khóa nhưng khác nội dung. Thời gian giữ khóa chống lặp phải bao phủ cửa sổ retry, giao lại và replay được cho phép. Xóa khóa quá sớm có thể biến thông điệp cũ thành một thao tác mới.

## 6. Ví dụ hoàn chỉnh: rollback và gửi lại sau khi tiến trình dừng

Ví dụ dùng hai cơ sở dữ liệu SQLite tách biệt trong thư mục tạm:

- `app.sqlite3`: đơn hàng và outbox.
- `receiver.sqlite3`: bộ nhận giả lập, inbox và các thông báo giả.

Hai cơ sở dữ liệu không có giao dịch phân tán. Bộ nhận tự chống lặp bằng inbox và ghi thông báo giả trong cùng giao dịch của nó. Không có thao tác gửi thật. Chương trình chỉ dùng thư viện chuẩn Python, có thể lưu phần code vào một file `.py` để tự chạy trong môi trường học tập.

**Kịch bản đầu-cuối:** Cửa hàng giả lập nhận yêu cầu `req-001` tạo đơn `ord-001` gồm 2 đơn vị hàng, rồi tạo đúng một thông báo giả. Đầu vào bổ sung là yêu cầu `req-rollback` cố ý lỗi trước commit. Chương trình phải chứng minh yêu cầu lỗi không để lại đơn hoặc ý định; yêu cầu hợp lệ gửi lại không tạo đơn thứ hai; bộ nhận đã commit nhưng bên gửi dừng thì lần giao lại vẫn chỉ tạo một hiệu ứng. Sản phẩm là chương trình tự chứa dưới đây, các assertion quan sát dữ liệu và dòng kết quả mong đợi, không phải một lệnh đăng tác vụ thật.

```python
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def connect(path):
    # Tự điều khiển BEGIN/COMMIT, không dựa vào giao dịch ngầm.
    db = sqlite3.connect(path, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def atomic(db):
    # Ví dụ này không hỗ trợ gọi atomic lồng nhau.
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def init_app(db):
    db.executescript("""
        CREATE TABLE orders (
            id TEXT PRIMARY KEY,
            request_key TEXT NOT NULL UNIQUE,
            units INTEGER NOT NULL CHECK (units > 0)
        );
        CREATE TABLE outbox (
            event_id TEXT PRIMARY KEY,
            aggregate_id TEXT NOT NULL REFERENCES orders(id),
            payload TEXT NOT NULL,
            delivered INTEGER NOT NULL DEFAULT 0
                CHECK (delivered IN (0, 1))
        );
    """)


def init_receiver(db):
    db.executescript("""
        CREATE TABLE inbox (
            event_id TEXT PRIMARY KEY,
            payload TEXT NOT NULL
        );
        CREATE TABLE notifications (
            event_id TEXT PRIMARY KEY REFERENCES inbox(event_id),
            order_id TEXT NOT NULL,
            units INTEGER NOT NULL
        );
    """)


def create_order(db, request_key, order_id, units, fail=False):
    with atomic(db):
        old = db.execute(
            "SELECT id, units FROM orders WHERE request_key = ?",
            (request_key,),
        ).fetchone()
        if old is not None:
            if old["id"] != order_id or old["units"] != units:
                raise ValueError("Cung khoa yeu cau nhung khac noi dung")
            return old["id"]

        db.execute(
            "INSERT INTO orders(id, request_key, units) VALUES (?, ?, ?)",
            (order_id, request_key, units),
        )
        event_id = f"order.created:{order_id}:v1"
        event = {
            "event_id": event_id,
            "event_type": "order.created",
            "schema_version": 1,
            "order_id": order_id,
            "units": units,
        }
        payload = json.dumps(event, sort_keys=True, separators=(",", ":"))
        db.execute(
            "INSERT INTO outbox(event_id, aggregate_id, payload) "
            "VALUES (?, ?, ?)",
            (event_id, order_id, payload),
        )
        if fail:
            raise RuntimeError("Loi gia lap truoc commit")
    return order_id


class MockReceiver:
    def __init__(self, db):
        self.db = db

    def accept(self, event_id, payload):
        event = json.loads(payload)
        if (event["event_id"] != event_id
                or event["event_type"] != "order.created"
                or event["schema_version"] != 1):
            raise ValueError("Su kien khong hop le")

        with atomic(self.db):
            old = self.db.execute(
                "SELECT payload FROM inbox WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if old is not None:
                if old["payload"] != payload:
                    raise ValueError("Cung event_id nhung khac payload")
                return False

            self.db.execute(
                "INSERT INTO inbox(event_id, payload) VALUES (?, ?)",
                (event_id, payload),
            )
            self.db.execute(
                "INSERT INTO notifications(event_id, order_id, units) "
                "VALUES (?, ?, ?)",
                (event_id, event["order_id"], event["units"]),
            )
        return True


def deliver_one(db, receiver, crash_after_accept=False):
    # Chỉ một dispatcher trong bài thực hành. Không giữ giao dịch
    # app mở khi gọi bộ nhận, dù ở đây bộ nhận chỉ là một đối tượng giả.
    row = db.execute(
        "SELECT event_id, payload FROM outbox "
        "WHERE delivered = 0 ORDER BY event_id LIMIT 1"
    ).fetchone()
    if row is None:
        return False

    receiver.accept(row["event_id"], row["payload"])
    if crash_after_accept:
        raise RuntimeError("Da nhan nhung chua danh dau outbox")

    with atomic(db):
        db.execute(
            "UPDATE outbox SET delivered = 1 WHERE event_id = ?",
            (row["event_id"],),
        )
    return True


def scalar(db, sql):
    return db.execute(sql).fetchone()[0]


def main():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        with closing(connect(root / "app.sqlite3")) as app_db, \
                closing(connect(root / "receiver.sqlite3")) as receiver_db:
            init_app(app_db)
            init_receiver(receiver_db)
            receiver = MockReceiver(receiver_db)

            # Ca 1: cả đơn và ý định gửi đều bị rollback.
            try:
                create_order(
                    app_db, "req-rollback", "ord-rollback", 2, fail=True
                )
            except RuntimeError:
                pass
            assert scalar(app_db, "SELECT COUNT(*) FROM orders") == 0
            assert scalar(app_db, "SELECT COUNT(*) FROM outbox") == 0
            assert scalar(receiver_db,
                          "SELECT COUNT(*) FROM notifications") == 0

            # Ca 2: client chạy lại cùng yêu cầu không sinh đơn mới.
            create_order(app_db, "req-001", "ord-001", 2)
            create_order(app_db, "req-001", "ord-001", 2)
            assert scalar(app_db, "SELECT COUNT(*) FROM orders") == 1
            assert scalar(app_db, "SELECT COUNT(*) FROM outbox") == 1

            # Ca 3: bộ nhận đã commit, bên gửi chưa ghi nhận kết quả.
            try:
                deliver_one(app_db, receiver, crash_after_accept=True)
            except RuntimeError:
                pass
            assert scalar(app_db,
                          "SELECT COUNT(*) FROM outbox WHERE delivered = 0") == 1
            assert scalar(receiver_db,
                          "SELECT COUNT(*) FROM notifications") == 1

            # Ca 4: gửi lại cùng event_id, không tạo thông báo thứ hai.
            assert deliver_one(app_db, receiver) is True
            assert scalar(app_db,
                          "SELECT COUNT(*) FROM outbox WHERE delivered = 1") == 1
            assert scalar(receiver_db,
                          "SELECT COUNT(*) FROM notifications") == 1
            assert deliver_one(app_db, receiver) is False
            print("PASS: rollback=0, outbox=1, effect=1")


if __name__ == "__main__":
    main()
```

### Đọc kết quả theo từng ranh giới

Kết quả mong đợi khi các assertion đều đúng là:

```text
PASS: rollback=0, outbox=1, effect=1
```

Ở ca rollback, không có đơn nên cũng không có sự kiện để dispatcher nhặt. Ở ca dừng sau khi nhận, thông báo giả đã tồn tại nhưng dòng outbox vẫn chờ. Lần gửi tiếp không đoán rằng lần trước thất bại; nó gửi lại đúng `event_id` và payload cũ. Bộ nhận nhận ra sự kiện đã xử lý và trả về mà không thêm thông báo.

Biến `fail` và `crash_after_accept` là điểm chèn lỗi học tập. Ngoại lệ mô phỏng đúng vị trí gián đoạn cần quan sát; chúng không kiểm thử một lần mất điện thật hay độ bền lưu trữ của hệ điều hành.

`request_key` được so với nội dung yêu cầu cũ trước khi trả kết quả. Trong ví dụ, nội dung cần kiểm tra chỉ là `order_id` và `units`; một API thật còn cần xác định đầy đủ các trường ảnh hưởng nghiệp vụ và phạm vi người gọi. Khóa `event_id` ở đây thích hợp cho đúng một sự kiện tạo đơn mỗi mã đơn. Những sự kiện lặp hợp lệ như nhiều lần cập nhật đơn phải có định danh riêng.

### Ba lựa chọn thiết kế cần giải thích

1. **Giao dịch ngắn và ràng buộc bền vững:** `BEGIN IMMEDIATE` tuần tự hóa lượt ghi trong ví dụ SQLite; `UNIQUE(request_key)` và khóa chính bảo vệ định danh ở tầng dữ liệu. Chọn giao dịch tường minh để nhìn rõ điểm rollback, không vì nó có thể bọc một lời gọi ngoài.
2. **Giữ cả định danh lẫn ảnh chụp nội dung:** Producer lưu chuỗi JSON cố định cùng `event_id` trong outbox. Retry đọc lại đúng chuỗi đó; nếu cùng khóa nhưng nội dung khác, bộ nhận báo xung đột thay vì bỏ qua một thay đổi nghiệp vụ.
3. **Chống lặp tại bên tạo hiệu ứng:** `MockReceiver` commit inbox và thông báo giả cùng giao dịch riêng. Vì bên gửi có thể dừng sau lần commit này, việc đánh dấu outbox muộn được chấp nhận; retry không tạo thêm hiệu ứng nhờ giao dịch của bộ nhận, không nhờ đoán kết quả lần trước.

Nhánh ngoại lệ `fail=True` chứng minh đơn và ý định cùng biến mất; nhánh `crash_after_accept=True` chứng minh hiệu ứng có thể tồn tại trong khi outbox còn chờ. Hai nhánh có kết quả khác nhau và không được xử lý bằng cùng một giả định “có ngoại lệ là chưa làm gì”.

### Phạm vi bảo đảm của ví dụ

- Bộ nhận giả lưu inbox và hiệu ứng trong cùng một cơ sở dữ liệu. Tính chống lặp không dựa vào một `set` trong RAM sẽ mất khi khởi động lại.
- Việc so payload dạng chuỗi là đủ vì chính producer tạo và giữ nguyên chuỗi JSON chuẩn hóa trong outbox. Với nhiều producer hoặc nhiều cách mã hóa, cần định nghĩa chuẩn nội dung và cách tính dấu vân tay thống nhất.
- `delivered = 1` nghĩa là bộ nhận giả đã chấp nhận và commit. Nếu thay bằng broker, xác nhận broker chỉ nói đã chuyển giao theo hợp đồng broker, không có nghĩa consumer đã hoàn tất nghiệp vụ.
- Đây là dispatcher đơn, chưa có lease, lịch backoff, giới hạn tải, dead-letter hay cơ chế xử lý thứ tự. `ORDER BY event_id` chỉ giúp chọn dòng xác định trong bài, không biểu diễn thứ tự nghiệp vụ.
- Thư mục tạm bị xóa khi chương trình kết thúc bình thường. Trong triển khai thật, cả dữ liệu ứng dụng và dữ liệu chống lặp đều cần lưu bền và chính sách sao lưu phù hợp.

## 7. Khi có nhiều worker, retry và thông điệp lỗi

### Claim công việc ngắn, không khóa cơ sở dữ liệu suốt lời gọi ngoài

Khi tăng số worker, có thể dùng giao dịch ngắn để chọn các dòng đủ điều kiện, đánh dấu đang xử lý, đặt thời hạn lease và commit. Sau đó mới gửi ra ngoài. Khi cập nhật kết quả, worker phải kiểm tra token sở hữu hiện tại để tránh một worker cũ ghi đè trạng thái của lần claim mới.

Nếu worker dừng, lease hết hạn cho phép worker khác tiếp quản. Nếu worker cũ vẫn đang thực hiện khi lease hết, hai lần gửi vẫn có thể chồng lên nhau. Lease giúp phân phối tải, không thay thế idempotency ở bộ nhận. Cách claim cụ thể phải phù hợp với hệ quản trị cơ sở dữ liệu; không sao chép cú pháp khóa của một hệ sang SQLite rồi giả định cùng hành vi.

Một dòng bị lỗi không nên chặn vô hạn mọi dòng sau nó, trừ khi chúng bắt buộc phải giữ đúng thứ tự trên cùng thực thể. Giới hạn số dòng mỗi lô, giới hạn đồng thời và giới hạn tốc độ giúp backlog không làm quá tải dịch vụ đích khi hệ thống phục hồi.

### Phân loại kết quả trước khi quyết định thử lại

| Kết quả | Hướng xử lý |
|---|---|
| Bộ nhận xác nhận thành công | Ghi trạng thái chuyển giao thành công |
| Bộ nhận xác nhận đã xử lý cùng khóa và nội dung | Coi là hoàn tất, không phát sinh hiệu ứng mới |
| Mất kết nối hoặc timeout, kết quả chưa rõ | Tra cứu theo khóa nếu có; gửi lại cùng khóa theo hợp đồng |
| Lỗi tạm thời đã được phân loại | Retry với khoảng chờ tăng dần và độ lệch ngẫu nhiên |
| Payload sai hoặc phiên bản chưa hỗ trợ | Giữ lại để sửa hoặc xử lý thủ công; tránh retry nóng |
| Cùng khóa nhưng khác nội dung | Cảnh báo xung đột, không tự đổi khóa để vượt kiểm tra |

Một giới hạn retry ngăn tiêu tốn tài nguyên, nhưng không được biến thành lệnh xóa im lặng một sự kiện chưa xử lý. Sau ngưỡng, chuyển công việc sang trạng thái cần can thiệp hoặc vùng lưu thông điệp lỗi, giữ nguyên định danh và lịch sử. Việc replay phải dùng cùng khóa cho cùng thao tác; nếu chủ đích tạo thao tác nghiệp vụ mới thì cần quy trình và khóa mới rõ ràng.

Ở phía tạo đơn, một lỗi tại thời điểm commit cũng có thể khiến client chưa biết giao dịch đã được lưu hay chưa, đặc biệt khi kết nối đứt. Hãy kết nối lại và tra cứu hoặc chạy lại với cùng `request_key`. Đừng coi mọi ngoại lệ là bằng chứng rằng không có dữ liệu nào được commit.

### Thứ tự và chạy lại không phải một vấn đề

Chặn một sự kiện trùng không ngăn một sự kiện cũ đến sau sự kiện mới. Nếu có `order.updated` phiên bản 7 và phiên bản 8, bộ nhận cần chính sách riêng:

- Với phép chiếu trạng thái hiện tại, chỉ áp dụng phiên bản mới hơn và bỏ qua bản cũ theo quy tắc đã định.
- Với nghiệp vụ cần mọi bước, xử lý tuần tự theo thực thể hoặc tạm giữ sự kiện có khoảng trống phiên bản.
- Với thao tác độc lập, không áp đặt thứ tự toàn cục không cần thiết.

Không dùng thời gian trên đồng hồ của nhiều máy như một bằng chứng tuyệt đối về thứ tự nghiệp vụ. Số thứ tự hoặc phiên bản theo thực thể cần được cấp nhất quán tại nguồn dữ liệu có thẩm quyền.

## 8. Đối soát, bù trừ và ranh giới không thể rollback

Có trường hợp hiệu ứng ngoài đã xảy ra trong khi nghiệp vụ phải đổi hướng: người dùng hủy đơn sau khi đã tạo thông báo hoặc sau một bước ở dịch vụ khác. Đây không còn là rollback giao dịch gốc. Cần một hành động nghiệp vụ mới, chẳng hạn gửi thông báo điều chỉnh hoặc hủy yêu cầu đang chờ.

**Bù trừ** là một thao tác mới nhằm khắc phục hậu quả, không bảo đảm khôi phục từng bit trạng thái cũ. Thông báo đã đọc không thể trở thành chưa từng gửi. Bản thân bước bù trừ cũng có thể thất bại, vì vậy nó cần định danh, trạng thái bền vững và khả năng chạy lại.

Với quy trình nhiều bước, lưu trạng thái tiến trình trong cơ sở dữ liệu: bước nào đã được xác nhận, bước nào chưa rõ, bước nào cần bù. Mỗi bước có thể dùng outbox và khóa thao tác riêng. Không giữ một giao dịch SQL kéo dài xuyên suốt nhiều dịch vụ để tạo cảm giác mọi thứ nguyên tử.

Đối soát bổ sung khả năng phát hiện sai lệch mà đường xử lý chính bỏ sót. Ví dụ, tìm các ý định đã chờ quá lâu, kiểm tra thao tác chưa rõ kết quả bằng mã tham chiếu, hoặc so sánh những trạng thái mà hai bên cam kết có thể đối chiếu. Chỉ tự sửa khi quy tắc đủ chắc chắn; trường hợp không xác định được phải được ghi nhận và đưa đến nơi xử lý, không đoán thành công rồi xóa dấu vết.

## 9. Giữ cơ chế nhất quán sống được qua migration và triển khai

Outbox có thể chứa thông điệp được tạo từ phiên bản ứng dụng trước. Khi triển khai code hoặc thay schema, không được giả định hàng đợi đã rỗng.

Một lộ trình an toàn thường là:

1. Thêm trường hoặc phiên bản mới theo cách tương thích với dữ liệu cũ.
2. Cho consumer đọc được cả hợp đồng cũ và mới trước khi producer chỉ phát hợp đồng mới.
3. Triển khai producer mới, theo dõi backlog và lỗi giải mã.
4. Chỉ loại bỏ hợp đồng cũ sau khi công việc cũ và cửa sổ replay đã được xử lý theo chính sách.

Không nhất thiết nhồi mọi việc vào một migration dài. Migration schema không nên gửi thông báo ngoài theo từng bản ghi: nếu bước SQL rollback hoặc migration được chạy lại, các hiệu ứng ấy không được rollback theo. Khi cần tạo việc nền từ dữ liệu cũ, dùng quá trình chuyển đổi dữ liệu có checkpoint, khóa nghiệp vụ chống lặp và các lô giao dịch phù hợp. Nếu một lô tạo outbox, lưu outbox và checkpoint tương ứng một cách nguyên tử với dữ liệu mà chúng đại diện.

Không xóa dòng outbox, inbox hoặc khóa idempotency chỉ vì lần triển khai đã xong. Trước khi dọn cần xét thời gian giữ sự kiện, nhu cầu kiểm toán, backup có thể phục hồi, thời gian broker giao lại và các lần replay được cho phép. Một consumer mới có thể cần tái dựng phép chiếu; khi đó phải định nghĩa danh tính consumer và phạm vi chống lặp thay vì xóa toàn bộ lịch sử của consumer đang phục vụ.

## 10. Kiểm chứng bằng điểm lỗi thay vì chỉ kiểm tra đường thành công

Bài kiểm thử quan trọng phải quan sát cả dữ liệu nguồn, trạng thái ý định và số hiệu ứng đã được bộ nhận chấp nhận. Đếm số lần gọi một hàm mock là chưa đủ: hai lần gọi có thể chỉ tạo một hiệu ứng nhờ chống lặp, hoặc một lần gọi có thể đã tạo hiệu ứng rồi ném timeout.

| Ca kiểm tra | Điều cần quan sát |
|---|---|
| Lỗi sau khi ghi đơn và outbox, trước commit | Cả hai bảng không có bản ghi mới, bộ nhận không có hiệu ứng |
| Commit xong, dispatcher chưa chạy | Đơn và outbox còn đó; chạy dispatcher sau vẫn hoàn tất |
| Bộ nhận từ chối trước khi tạo hiệu ứng | Outbox còn chờ, không đánh dấu thành công |
| Bộ nhận commit rồi bên gửi dừng trước cập nhật | Lần gửi lại không tăng số hiệu ứng |
| Consumer dừng sau commit, trước xác nhận broker | Giao lại chỉ đi qua nhánh đã xử lý |
| Lỗi giữa ghi inbox và cập nhật nghiệp vụ | Cả hai rollback, lần sau còn cơ hội xử lý |
| Cùng khóa nhưng nội dung khác | Báo xung đột, không âm thầm coi là thành công |
| Hai worker cùng nhận một sự kiện | Chỉ có một hiệu ứng logic, không chỉ một lần gọi |
| Sự kiện cũ đến muộn | Xử lý đúng quy tắc phiên bản hoặc thứ tự đã chọn |
| Khởi động lại rồi replay | Khóa chống lặp vẫn tồn tại trong lưu trữ bền vững |

Ví dụ SQLite minh họa một phần các ca này, không thay thế kiểm thử tích hợp với cơ sở dữ liệu và broker thực sự của sản phẩm. Các bài kiểm thử tích hợp cũng cần dùng môi trường cô lập và bộ nhận thử nghiệm, không gửi tác vụ ra hệ thống thật từ bộ kiểm thử.

Chỉ số vận hành nên có: số công việc đang chờ, tuổi của dòng chưa hoàn tất lâu nhất, số lần thử, tỷ lệ lỗi theo nhóm, số lease hết hạn, số xung đột khóa và số công việc cần can thiệp. Một hàng đợi chỉ có một sự kiện nhưng chờ nhiều giờ vẫn có thể là sự cố. Log dùng `request_key` hoặc mã tương quan phù hợp, `event_id`, mã thực thể và mã lần thử; hạn chế ghi payload chứa dữ liệu cá nhân hay bí mật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đăng tác vụ trong giao dịch hoặc trong `finally` | Broker không thuộc giao dịch SQL; đơn rollback nhưng tác vụ đã được nhận | Ghi outbox cùng đơn; chỉ dispatcher đọc dữ liệu đã commit. Không dùng `finally` làm tín hiệu thành công |
| Chỉ dùng callback sau commit cho thông báo bắt buộc | Callback trong RAM có thể mất khi tiến trình dừng sau commit | Lưu ý định trong outbox; callback chỉ đánh thức worker, kèm vòng quét độc lập |
| Đặt `delivered = 1` trước khi bộ nhận xác nhận | Worker bỏ qua dòng dù bên nhận chưa làm gì, gây mất công việc | Chỉ đánh dấu sau xác nhận hợp lệ; giữ dòng chờ khi chưa biết kết quả |
| Tạo UUID mới hoặc ghép số lần thử vào khóa mỗi lần retry | Bộ nhận coi mỗi lần gửi là một thao tác mới, có thể lặp hiệu ứng | Giữ nguyên khóa nghiệp vụ và payload; dùng mã lần thử riêng trong log |
| Commit inbox rồi mới tạo hiệu ứng cục bộ | Tiến trình dừng giữa hai bước khiến lần sau thấy đã xử lý và bỏ sót hiệu ứng | Ghi inbox và hiệu ứng trên cùng cơ sở dữ liệu, cùng giao dịch; rollback cả hai khi lỗi |
| Chỉ kiểm tra “khóa chưa có” hoặc lưu khóa trong RAM | Hai worker có thể cùng qua kiểm tra; khởi động lại làm mất dấu chống lặp | Dùng khóa duy nhất bền vững và giao dịch; kiểm thử giao lại sau mở lại kết nối |
| Đọc đơn hiện tại để dựng lại payload cho cùng sự kiện | Đơn đã đổi khiến cùng `event_id` mang hai nội dung khác nhau | Lưu ảnh chụp payload khi tạo outbox; một thay đổi nghiệp vụ mới cần sự kiện mới |
| Xóa inbox sau triển khai hoặc retry nóng mọi lỗi | Replay có thể tạo hiệu ứng trùng; payload hỏng chiếm tài nguyên mãi | Giữ khóa theo cửa sổ replay đã thỏa thuận; phân loại lỗi, backoff và giữ công việc cần can thiệp |

## Bài thực hành

Mỗi bài là một ca độc lập, dùng dữ liệu tổng hợp và SQLite cục bộ. Nếu dùng các hàm ở ví dụ, khởi tạo hai cơ sở dữ liệu trống cho từng bài, trừ nơi đề yêu cầu mở lại dữ liệu đã lưu; không nối mạng hoặc thay bộ nhận bằng dịch vụ thật.

### Bài 1. Lập bảng trạng thái sau giao dịch

Ba ca dưới đây bắt đầu từ ba bộ cơ sở dữ liệu trống riêng biệt; không chạy dispatcher:
- A: gọi `create_order(db, "req-A", "ord-A", 2, fail=True)`.
- B: gọi `create_order(db, "req-B", "ord-B", 2)`.
- C: gọi `create_order(db, "req-C", "ord-C", 0)`.

**Đầu ra cần nộp:** Bảng cho từng ca gồm loại ngoại lệ nếu có và bộ ba số dòng `(orders, outbox, notifications)`, kèm giải thích ràng buộc hoặc ranh giới quyết định kết quả.

### Bài 2. Bộ nhận tạm thời chưa sẵn sàng

Tạo đơn `ord-F`, khóa `req-F`, số lượng 5. Viết một bộ bọc quanh `MockReceiver`: lần gọi `accept()` đầu tiên ném `ConnectionError` **trước** khi gọi bộ nhận thật; các lần sau chuyển nguyên khóa và payload cho bộ nhận thật. Gọi `deliver_one()` hai lần, bắt ngoại lệ lần đầu. Đây chỉ là giả lập cục bộ.

**Đầu ra cần nộp:** Code bộ bọc, kết quả hai lần gửi và hai bộ ba `(orders, outbox_chưa_giao, notifications)`. Chỉ ra vì sao không được đánh dấu thành công sau lần đầu và có cần tạo lại sự kiện hay không.

### Bài 3. Kiểm chứng hợp đồng chống lặp qua mở lại kết nối

Chỉ cần cơ sở dữ liệu bộ nhận lưu trong một thư mục thử nghiệm riêng. Tạo payload chuẩn hóa P với `event_id="order.created:ord-T:v1"`, `event_type="order.created"`, `schema_version=1`, `order_id="ord-T"`, `units=2`. P' giữ nguyên mọi trường nhưng đổi `units=9`.

Gọi lần lượt `accept(id, P)`, `accept(id, P)`, `accept(id, P')`; bắt xung đột. Sau đó đóng kết nối, mở lại cùng file **không chạy lại lệnh tạo bảng**, dựng bộ nhận mới và gọi `accept(id, P)`.

**Đầu ra cần nộp:** Giá trị trả về hoặc ngoại lệ của bốn lượt, số dòng inbox/thông báo và số lượng đã lưu cuối cùng. Giải thích tại sao mở lại kết nối khác với xóa dữ liệu chống lặp.

### Bài 4. Backfill outbox có checkpoint

Cơ sở dữ liệu ứng dụng đã commit ba đơn lịch sử, chưa có outbox:

| id | request_key | units |
|---|---|---|
| ord-101 | req-101 | 1 |
| ord-102 | req-102 | 2 |
| ord-103 | req-103 | 4 |

Dữ liệu đầu vào được đóng băng trong bài, chỉ có một tiến trình backfill và không có producer ghi đồng thời. Checkpoint ban đầu là `ord-100`; mỗi lô lấy tối đa 2 đơn theo `id` tăng dần. Định danh sự kiện phải dùng `order.created:{order_id}:v1`, nội dung theo hợp đồng ví dụ. Giả lập lỗi ở lô đầu **sau khi chèn cả hai outbox nhưng trước khi commit checkpoint**; sau đó chạy lại đến hết. Không gửi tác vụ ra bên ngoài.

**Đầu ra cần nộp:** Schema checkpoint tối thiểu, thuật toán một lô với ranh giới giao dịch, bảng trạng thái checkpoint/số outbox sau lỗi và sau mỗi lô thành công. Bổ sung cách kiểm tra replay qua `MockReceiver` mà không tạo thêm thông báo. Nêu cách xử lý nếu một khóa outbox đã tồn tại nhưng payload khác, thay vì ghi đè.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Ca | Ngoại lệ | orders | outbox | notifications |
|---|---|---|---|---|
| A | `RuntimeError` | 0 | 0 | 0 |
| B | Không | 1 | 1 | 0 |
| C | `sqlite3.IntegrityError` | 0 | 0 | 0 |

A rollback cả hai lượt ghi vì lỗi nằm trước commit. B đã lưu bền ý định nhưng chưa có dispatcher, nên thông báo chưa tồn tại. C bị `CHECK (units > 0)` từ chối ngay khi chèn đơn; giao dịch không để lại dòng mới.

**Bài 2.** Bộ bọc có thể viết như sau; trạng thái “đã thất bại một lần” chỉ điều khiển điểm chèn lỗi, không thay inbox bền vững:

```python
class FailOnceReceiver:
    def __init__(self, actual):
        self.actual = actual
        self.first = True

    def accept(self, event_id, payload):
        if self.first:
            self.first = False
            raise ConnectionError("Gia lap chua san sang")
        return self.actual.accept(event_id, payload)
```

Sau khi tạo đơn, truyền cùng đối tượng bọc vào cả hai lần `deliver_one()`. Lần đầu ném `ConnectionError`, trạng thái là `(1, 1, 0)`; lần hai trả `True`, trạng thái là `(1, 0, 1)`. Dòng outbox phải còn chờ vì chưa được chấp nhận. Không tạo sự kiện mới: gửi lại cùng khóa và chuỗi payload đã lưu là đủ.

**Bài 3.** Bốn kết quả lần lượt là `True`, `False`, `ValueError`, `False`. Cuối cùng có 1 inbox, 1 thông báo, `units=2`. Lượt P' có cùng khóa nhưng khác chuỗi JSON nên bị từ chối trước khi thêm hiệu ứng; lượt sau mở lại vẫn thấy inbox trong file. Cần dùng cùng cách chuẩn hóa JSON cho P và P', không phụ thuộc thứ tự thuộc tính tình cờ.

**Bài 4.** Schema tối thiểu cho riêng công việc backfill:

```sql
CREATE TABLE backfill_checkpoint (
    job_name TEXT PRIMARY KEY,
    last_id TEXT NOT NULL
);
INSERT INTO backfill_checkpoint(job_name, last_id)
VALUES ('legacy-created-v1', 'ord-100');
```

Một lô thực hiện theo thuật toán sau, dùng cùng kết nối ứng dụng cho mọi lệnh SQL:

1. `BEGIN IMMEDIATE`; đọc `last_id` của `legacy-created-v1`.
2. Chọn tối đa 2 đơn có `id > last_id` theo `id` tăng dần. Nếu không có dòng, commit giao dịch không đổi dữ liệu và kết thúc công việc.
3. Với từng đơn, tạo event có đủ năm trường của ví dụ, tuần tự hóa bằng `sort_keys=True, separators=(",", ":")`. Chèn outbox với khóa xác định; nếu khóa đã có, so cả `aggregate_id` và payload: giống thì giữ nguyên, khác thì báo xung đột và rollback lô.
4. Điểm chèn lỗi của đề nằm sau bước 3. Nếu có lỗi, rollback toàn bộ lô và không tiến checkpoint.
5. Cập nhật `last_id` thành ID cuối lô, rồi commit. Lặp lại từ bước 1.

| Mốc quan sát | checkpoint | Số outbox |
|---|---|---|
| Sau lỗi lô đầu | ord-100 | 0 |
| Lô thử lại thành công | ord-102 | 2 |
| Lô kế tiếp thành công | ord-103 | 3 |
| Lượt quét rỗng kết thúc | ord-103 | 3 |

Checkpoint và ý định cùng commit nên không có khoảng trống “đã đi qua nhưng chưa tạo việc”. Giới hạn lô giữ giao dịch ngắn; đây không phải bảo đảm cho đầu vào thay đổi đồng thời ngoài giả định bài. Để kiểm tra replay, đưa từng cặp `event_id, payload` từ ba dòng outbox vào `MockReceiver.accept()` hai vòng: vòng đầu trả `True` ba lần, vòng sau trả `False` ba lần; số thông báo vẫn là 3. Không xóa inbox hoặc đổi định danh khi replay.

</details>

## Câu hỏi tự kiểm tra

1. Trong ví dụ, chuyển phần chèn outbox ra sau khối `atomic()` của `create_order()`. Nêu điểm tiến trình có thể dừng khiến đơn tồn tại nhưng không còn cách tự biết phải gửi sự kiện nào.
2. Giữ nguyên producer, nhưng chuyển lệnh `UPDATE outbox SET delivered = 1` lên trước `receiver.accept()`. Nếu bộ nhận không sẵn sàng, điều kiện nghiệp vụ nào bị phá vỡ?
3. Thay bộ nhận giả bằng danh sách trong RAM và chỉ chống lặp bằng `set`. Vì sao kết quả kiểm tra trong một tiến trình có thể đúng nhưng sau khởi động lại lại sai?
4. Sau lần tạo đầu, gọi `create_order(app_db, "req-001", "ord-001", 3)`. Hệ thống nên trả đơn cũ, tạo đơn mới hay báo xung đột? Giải thích theo hợp đồng khóa.
5. Một consumer có inbox bền vững nhưng sau đó gọi dịch vụ ngoài không hỗ trợ khóa chống lặp và không có API tra cứu. Có thể cam kết một hiệu ứng ngoài duy nhất bằng cách đổi vị trí đánh dấu inbox không?
6. Hai phiên bản cập nhật một đơn đến ngược thứ tự. Vì sao inbox với `event_id` duy nhất vẫn chưa đủ để giữ trạng thái mới nhất?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Dừng sau commit đơn nhưng trước khi ghi outbox làm mất tính nguyên tử giữa dữ liệu và ý định. Một bộ quét dữ liệu nghiệp vụ khác có thể là cơ chế bổ sung, nhưng không xuất hiện tự động từ cách đổi vị trí lệnh.
2. Công việc bị ghi đã xong trước khi bộ nhận chấp nhận; lần quét tiếp bỏ qua nó, gây mất hiệu ứng.
3. Bộ nhớ chống lặp mất khi tiến trình dừng. Sau khởi động lại, sự kiện cũ lại trông như chưa được xử lý.
4. Báo xung đột vì cùng khóa yêu cầu nhưng nội dung nghiệp vụ khác. Không đổi số lượng hoặc tạo một đơn khác một cách âm thầm.
5. Không. Ghi trước có cửa sổ mất việc; ghi sau có cửa sổ lặp hiệu ứng. Cần thay đổi hợp đồng hoặc quy trình, đối soát nếu khả thi, và nêu rõ bảo đảm thực tế.
6. Hai sự kiện đều mới theo `event_id`, nên inbox sẽ cho cả hai đi qua. Cần thêm phiên bản thực thể hoặc cơ chế thứ tự phù hợp với ý nghĩa của cập nhật.

</details>

## Checklist nghiệm thu

- [ ] Chèn dữ liệu nghiệp vụ và outbox qua cùng kết nối, cùng giao dịch; kiểm thử lỗi trước commit xác nhận cả hai rollback.
- [ ] Không gọi bộ nhận ngoài trong giao dịch nghiệp vụ, trong `finally` hoặc trong migration schema.
- [ ] Dừng sau commit rồi khởi động lại vẫn tìm được các dòng outbox chưa hoàn tất.
- [ ] Lần retry giữ nguyên định danh và payload; cùng khóa khác nội dung bị báo xung đột.
- [ ] Bộ nhận lưu inbox và hiệu ứng cục bộ nguyên tử, có ràng buộc duy nhất bền vững.
- [ ] Chèn lỗi sau khi bộ nhận commit nhưng trước đánh dấu outbox; lần gửi lại không tăng số hiệu ứng.
- [ ] Xác định rõ trạng thái “đã chuyển giao” đang xác nhận broker tiếp nhận hay consumer hoàn tất.
- [ ] Nếu chạy nhiều worker, kiểm tra token khi hoàn tất và cho phép phục hồi lease hết hạn; không coi lease là chống lặp.
- [ ] Có backoff cho lỗi tạm thời, nơi giữ lỗi vĩnh viễn và đường xử lý kết quả chưa rõ mà không xóa dấu vết.
- [ ] Kiểm tra backlog, tuổi dòng chờ lâu nhất và xung đột khóa; log không lộ payload nhạy cảm.
- [ ] Migration đọc được thông điệp cũ còn chờ; backfill commit checkpoint cùng ý định và phát hiện xung đột nội dung.
- [ ] Chính sách giữ khóa bao phủ cửa sổ giao lại/replay; thử mở lại file dữ liệu mà chống lặp vẫn còn hiệu lực.

## Ghi nhớ

Điểm cốt lõi là đặt từng bảo đảm ở đúng ranh giới: giao dịch bảo vệ dữ liệu và ý định cục bộ; outbox giữ công việc không bị quên; bộ nhận chống lặp bảo vệ hiệu ứng khi gửi lại; còn đối soát và bù trừ xử lý những tình huống không thể thu gọn thành một lệnh rollback.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu điều khiển giao dịch, `isolation_level`, ngoại lệ và vòng đời kết nối khi xây dựng ví dụ SQLite.
- [Django: Database transactions](https://docs.djangoproject.com/en/stable/topics/db/transactions/): Tra cứu `atomic()`, savepoint và vòng đời callback `on_commit()` để phân biệt lưu bản ghi với commit giao dịch ngoài cùng.
- [SQLite: Atomic Commit In SQLite](https://www.sqlite.org/atomiccommit.html): Tra cứu cơ chế commit nguyên tử và các giả định độ bền lưu trữ; không suy rộng giao dịch SQLite thành bảo đảm cho hệ thống bên ngoài.

