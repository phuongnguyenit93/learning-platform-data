# Kiểm chứng tính nhất quán giữa commit dữ liệu, phát công việc và trạng thái nghiệp vụ

> **Trọng tâm bài học:** kiểm chứng riêng ba mốc commit dữ liệu, phát công việc và hoàn tất nghiệp vụ bằng bất biến cùng các điểm ngắt xác định. **Nguyên tắc cốt lõi:** lưu ý định phát cùng giao dịch nghiệp vụ, chấp nhận khả năng giao trùng và chỉ xác nhận sau khi kết quả hoặc quyết định bỏ qua đã commit.

## Mục tiêu học tập

- Phân biệt trạng thái nghiệp vụ, ghi nhận phát outbox và biên nhận xử lý.
- Xác định cửa sổ mất việc hoặc phát trùng khi sắp xếp commit, publish và ACK.
- Thiết kế bất biến cho yêu cầu, outbox, kết quả và biên nhận trong cùng cơ sở dữ liệu.
- Đối chiếu trạng thái trước lỗi và sau phục hồi bằng fixture Python ngoại tuyến.
- Giải thích giới hạn của kiểm thử tuần tự, SQLite trong bộ nhớ và hiệu ứng bên ngoài giao dịch.

## Bài toán cần kiểm chứng

Một ứng dụng Python có thể nhận yêu cầu qua CLI hoặc API, lưu dữ liệu bằng ORM rồi giao việc cho tiến trình nền. Request trả về thành công không có nghĩa là công việc đã chạy xong. Một dòng trạng thái `QUEUED` cũng không tự chứng minh rằng broker đã nhận thông điệp.

Bài học dùng tình huống tổng hợp: người dùng yêu cầu tạo một báo cáo giả lập. Ứng dụng ghi yêu cầu vào cơ sở dữ liệu; relay phát thông điệp; worker tạo một bản kết quả trong chính cơ sở dữ liệu đó. Không gửi email, không gọi API, không mở kết nối broker và không tạo tệp báo cáo thật. Dữ liệu kiểm thử chỉ nằm trong SQLite `:memory:` và một hàng đợi Python hữu hạn.

Mục tiêu là kiểm chứng được những câu hỏi sau:

- Khi giao dịch rollback, có công việc nào vẫn lọt ra ngoài không?
- Khi giao dịch đã commit nhưng tiến trình chết trước khi phát, dấu vết nào giúp phát lại?
- Khi broker nhận thông điệp nhưng phía phát chưa kịp ghi nhận, phát lại có làm nhân đôi kết quả không?
- Khi worker commit kết quả nhưng chưa xác nhận nhận việc, lần giao lại có an toàn không?
- Trạng thái nghiệp vụ có còn đúng khi yêu cầu bị hủy hoặc thông điệp đã lỗi thời không?

Đây là bài toán về ranh giới giao dịch, định danh và thứ tự sự kiện, không chỉ về việc hàm tác vụ có được gọi hay không.

### Phạm vi bảo đảm

Ví dụ chọn **transactional outbox**: bản ghi nghiệp vụ và ý định phát công việc cùng được commit trong một cơ sở dữ liệu có giao dịch. Relay đọc outbox để phát sau. Worker có thể nhận cùng sự kiện nhiều lần nhưng chỉ áp dụng hiệu ứng nghiệp vụ một lần trong phạm vi giao dịch của cơ sở dữ liệu này.

Các bảo đảm phải được nói kèm điều kiện:

- Outbox bảo toàn ý định đã commit. Nó không tự bảo đảm relay luôn hoạt động.
- Phát lại có thể gây trùng thông điệp. Không suy ra có cơ chế “exactly once” xuyên suốt hệ thống.
- Hiệu ứng chỉ được áp dụng một lần nhờ định danh ổn định, ràng buộc duy nhất và giao dịch phía nhận.
- Việc cuối cùng có được hoàn thành còn phụ thuộc relay, broker, worker và chính sách xử lý lỗi có tiếp tục hoạt động hay không.
- Giao dịch cơ sở dữ liệu không bao phủ một hiệu ứng bên ngoài như gửi email hoặc thanh toán. Những hiệu ứng đó cần hợp đồng idempotency riêng và không được mô phỏng thành một bảo đảm nguyên tử giả.

## Đặt tên đúng cho trạng thái và bất biến

### Ba tiến trình trạng thái độc lập

| Thành phần | Trạng thái trong ví dụ | Ý nghĩa |
|---|---|---|
| Báo cáo | `QUEUED` | Đã ghi nhận yêu cầu và ý định xử lý bền vững |
| Báo cáo | `DONE` | Kết quả nghiệp vụ đã commit |
| Báo cáo | `CANCELLED` | Yêu cầu không còn được phép tạo kết quả |
| Outbox | `published = 0` | Chưa ghi nhận phát thành công; có thể broker chưa nhận hoặc đã nhận nhưng phản hồi bị mất |
| Outbox | `published = 1` | Relay đã ghi nhận broker giả lập nhận thông điệp, không phải worker đã hoàn thành |
| Biên nhận xử lý | `APPLIED` | Worker đã áp dụng thay đổi trong giao dịch |
| Biên nhận xử lý | `IGNORED` | Worker đã quyết định không áp dụng vì trạng thái hoặc phiên bản không còn phù hợp |

Không gộp `published`, trạng thái task của thư viện và `DONE` thành một cột. Chúng trả lời những câu hỏi khác nhau. API có thể trả về mã yêu cầu và trạng thái `QUEUED`, nhưng không nên mô tả là “đã tạo báo cáo”.

### Những bất biến có thể kiểm tra

1. **Không có ý định mồ côi:** mỗi outbox tham chiếu đến một yêu cầu tồn tại.
2. **Không mất ý định sau commit:** mỗi yêu cầu mới được chấp nhận có đúng một outbox tương ứng trong mô hình một lần tạo báo cáo này.
3. **Không có hiệu ứng trước commit:** rollback việc tạo yêu cầu phải để lại cả số yêu cầu, outbox và thông điệp bằng không.
4. **Kết quả và trạng thái đi cùng nhau:** `DONE` khi và chỉ khi có bản kết quả; bản kết quả và biên nhận `APPLIED` cùng được commit.
5. **Giao lại không nhân đôi kết quả:** cùng `event_id` có thể được xử lý nhiều lần nhưng chỉ có một bản kết quả và một biên nhận.
6. **Thông điệp cũ không ghi đè quyết định mới:** chỉ được áp dụng nếu trạng thái còn `QUEUED` và `expected_version` còn khớp.
7. **Chỉ xác nhận sau quyết định bền vững:** nếu worker chết trước commit, lần giao sau vẫn có thể thực hiện; nếu chết sau commit, lần giao sau nhận ra bản xử lý cũ.

Bất biến 2 được giữ bởi giao dịch tạo yêu cầu; khóa ngoại một mình không giữ được chiều “mỗi yêu cầu phải có outbox”. Bất biến 4 cần cả logic giao dịch và truy vấn đối chiếu, không chỉ enum trạng thái.

### Ba loại khóa không thay thế cho nhau

- `request_key`: chống việc người dùng gửi lại cùng yêu cầu do mất phản hồi API hoặc CLI bị ngắt.
- `event_id`: định danh một ý định nghiệp vụ. Phát lại phải dùng đúng ID cũ, không sinh ID mới mỗi lần relay thử lại.
- `report_id`: định danh đối tượng nghiệp vụ. Ràng buộc kết quả theo khóa này ngăn tạo hai kết quả cho cùng một báo cáo trong mô hình đã chọn.

Cùng một `request_key` nhưng khác nội dung không phải là một lần thử lại hợp lệ. Ví dụ chỉ có tham số `report_id`; ứng dụng thật phải so sánh các tham số chuẩn hóa hoặc dấu vân tay nội dung thích hợp. `expected_version` là phiên bản nghiệp vụ, còn `payload_version` là phiên bản định dạng thông điệp. Không dùng lẫn hai khái niệm.

## Tìm các cửa sổ lỗi trước khi viết test

### Vì sao hai lệnh gọi liên tiếp chưa đủ?

```text
Cách A: publish(job) -> commit(database)
        Worker có thể nhận việc trước khi dữ liệu tồn tại; commit có thể thất bại.

Cách B: commit(database) -> publish(job)
        Tiến trình có thể chết ở giữa; dữ liệu đã có nhưng công việc chưa được phát.

Cách C: trong một transaction: insert business + insert outbox -> commit
        Sau đó relay phát outbox và ghi nhận phát thành công.
        Không mất ý định đã commit, nhưng vẫn có cửa sổ phát trùng.
```

Một callback “sau commit” giúp tránh phát từ giao dịch bị rollback. Nếu callback chỉ tồn tại trong bộ nhớ tiến trình, nó không lấp được khoảng trống khi tiến trình chết sau commit nhưng trước callback. Outbox giữ dấu vết để tiến trình khác có thể tiếp tục.

```mermaid
flowchart TD
    A["Nhận request_key và report_id"] --> B["Giao dịch: ghi yêu cầu và outbox"]
    B -->|Rollback| C["Không có ý định để relay phát"]
    B -->|Commit| D["Relay đọc outbox chưa ghi nhận phát"]
    D --> E["Broker giả lập nhận thông điệp"]
    E -->|Ghi nhận được| F["Outbox published bằng 1"]
    E -->|Mất phản hồi| D
    E --> G["Worker kiểm tra hợp đồng và biên nhận"]
    G -->|Đã có biên nhận| H["Không áp dụng lại hiệu ứng"]
    G -->|Chưa có biên nhận| I["Commit kết quả hoặc quyết định bỏ qua"]
    I --> J["ACK sau commit"]
    H --> J
```

Hai nhánh từ broker độc lập: relay ghi nhận phát không phải điều kiện chứng minh worker đã hoàn tất. Khi mất phản hồi, relay có thể phát lại trong khi worker đã nhận bản đầu; biên nhận phía nhận mới ngăn áp dụng hiệu ứng lần nữa.

### Ma trận lỗi tối thiểu

| Điểm ngắt giả lập | Điều phải quan sát ngay | Điều phải đúng sau phục hồi |
|---|---|---|
| Trước commit yêu cầu | Không có báo cáo, outbox hay thông điệp | Có thể gửi lại cùng yêu cầu |
| Sau commit yêu cầu, trước relay | Báo cáo `QUEUED`, outbox chưa phát | Relay tìm lại được ý định |
| Relay lỗi trước broker nhận | Outbox chưa phát, hàng đợi rỗng | Thử lại phát được một bản |
| Broker nhận, relay chưa đánh dấu | Hàng đợi có bản, outbox vẫn chưa phát | Thử lại có thể tạo bản trùng; chỉ một kết quả |
| Worker ghi kết quả, chưa commit | Giao dịch rollback, thông điệp chưa được bỏ khỏi hàng đợi | Giao lại tạo đúng một kết quả |
| Worker commit, chưa xác nhận | `DONE` và kết quả đã có, thông điệp còn đó | Giao lại không áp dụng lần nữa |
| Hủy sau khi đã phát | Thông điệp còn hợp lệ về cấu trúc nhưng đã cũ về nghiệp vụ | Worker bỏ qua, không đổi `CANCELLED` thành `DONE` |
| Payload không được hỗ trợ | Không có thay đổi nghiệp vụ | Không coi thông điệp lỗi là đã xử lý thành công |

Một ngoại lệ ở phía phát không chứng minh broker chưa nhận. Một timeout phía worker cũng không chứng minh hiệu ứng chưa commit. Các test phải mô phỏng được cả lỗi **trước** và **sau** điểm chấp nhận.

## Sản phẩm mẫu: fixture Python ngoại tuyến với giao dịch thật

Các khối mã ở mục này và mục kế tiếp tạo thành một ví dụ kiểm thử dùng thư viện chuẩn. Chúng được trình bày để đọc và tự đối chiếu; bài học không yêu cầu khởi động dịch vụ, tải phụ thuộc hay phát công việc thật.

Fixture dùng một kết nối SQLite trong bộ nhớ, một relay tuần tự và một worker tuần tự. Không dùng `sleep`, thời gian thực, mạng hoặc worker nền. Tên `SimulatedCrash` chỉ một ngoại lệ được tiêm có chủ đích; nó không mô phỏng mọi đặc tính của việc hệ điều hành giết tiến trình hoặc mất điện.

### Lược đồ và giao dịch tạo yêu cầu

```python
import sqlite3
import unittest
from contextlib import contextmanager
from dataclasses import dataclass, field


class SimulatedCrash(RuntimeError):
    pass


class ContractError(ValueError):
    pass


@contextmanager
def transaction(db):
    db.execute("BEGIN")
    try:
        yield
    except BaseException:
        db.rollback()
        raise
    else:
        db.commit()


def new_database():
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE reports (
            report_id TEXT PRIMARY KEY,
            request_key TEXT NOT NULL UNIQUE,
            state TEXT NOT NULL
                CHECK (state IN ('QUEUED', 'DONE', 'CANCELLED')),
            version INTEGER NOT NULL CHECK (version >= 1)
        );
        CREATE TABLE outbox (
            event_id TEXT PRIMARY KEY,
            report_id TEXT NOT NULL UNIQUE REFERENCES reports(report_id),
            kind TEXT NOT NULL,
            payload_version INTEGER NOT NULL,
            expected_version INTEGER NOT NULL,
            published INTEGER NOT NULL DEFAULT 0
                CHECK (published IN (0, 1))
        );
        CREATE TABLE artifacts (
            report_id TEXT PRIMARY KEY REFERENCES reports(report_id),
            event_id TEXT NOT NULL UNIQUE REFERENCES outbox(event_id),
            body TEXT NOT NULL
        );
        CREATE TABLE receipts (
            event_id TEXT PRIMARY KEY REFERENCES outbox(event_id),
            outcome TEXT NOT NULL CHECK (outcome IN ('APPLIED', 'IGNORED'))
        );
    """)
    return db


def request_report(db, request_key, report_id, crash=None):
    with transaction(db):
        previous = db.execute(
            "SELECT report_id FROM reports WHERE request_key = ?",
            (request_key,),
        ).fetchone()
        if previous is not None:
            if previous["report_id"] != report_id:
                raise ContractError("request_key reused with different input")
            event_id = db.execute(
                "SELECT event_id FROM outbox WHERE report_id = ?",
                (report_id,),
            ).fetchone()["event_id"]
        else:
            event_id = f"report.requested:{report_id}:v1"
            db.execute(
                "INSERT INTO reports VALUES (?, ?, 'QUEUED', 1)",
                (report_id, request_key),
            )
            db.execute(
                "INSERT INTO outbox VALUES (?, ?, ?, 1, 1, 0)",
                (event_id, report_id, "report.requested"),
            )
        if crash == "before_commit":
            raise SimulatedCrash("request before commit")
    if crash == "after_commit":
        raise SimulatedCrash("request after commit, response lost")
    return event_id


def event_from_row(row):
    return {
        "event_id": row["event_id"],
        "report_id": row["report_id"],
        "kind": row["kind"],
        "payload_version": row["payload_version"],
        "expected_version": row["expected_version"],
    }
```

`isolation_level=None` cho phép ví dụ điều khiển `BEGIN`, commit và rollback rõ ràng. Không gọi lồng các hàm mở giao dịch trong một giao dịch đang mở. Mỗi test tạo cơ sở dữ liệu mới và đóng kết nối sau khi xong.

Bản ghi `outbox` là ý định bất biến sau khi tạo, ngoại trừ cờ ghi nhận phát. Không xóa bản ghi ngay sau phát trong fixture vì còn cần nó để đối chiếu. Cách lưu giữ và dọn dẹp trong sản phẩm phải tính cả thời hạn retry và phát lại.

### Relay và broker giả lập

```python
@dataclass
class FakeBroker:
    messages: list = field(default_factory=list)

    def publish(self, event, crash=None):
        if crash == "before_accept":
            raise SimulatedCrash("broker has not accepted")
        self.messages.append(dict(event))
        if crash == "after_accept":
            raise SimulatedCrash("broker accepted, response lost")


def relay_once(db, broker, crash=None):
    row = db.execute(
        "SELECT * FROM outbox WHERE published = 0 ORDER BY event_id LIMIT 1"
    ).fetchone()
    if row is None:
        return False

    # Không đánh dấu trước khi publish trả về thành công.
    broker.publish(event_from_row(row), crash=crash)
    with transaction(db):
        db.execute(
            "UPDATE outbox SET published = 1 WHERE event_id = ?",
            (row["event_id"],),
        )
    return True


def cancel_report(db, report_id):
    with transaction(db):
        changed = db.execute(
            """UPDATE reports SET state = 'CANCELLED', version = version + 1
               WHERE report_id = ? AND state = 'QUEUED'""",
            (report_id,),
        )
        return changed.rowcount == 1
```

Relay có thể chết sau khi `publish` được chấp nhận nhưng trước `UPDATE outbox`. Vì thế cờ `published = 0` được hiểu là “chưa biết chắc đã ghi nhận phát”, không phải “chưa bao giờ phát”. Đánh dấu trước khi phát sẽ đổi lỗi phát trùng thành lỗi mất việc.

`ORDER BY event_id` chỉ làm fixture có thứ tự ổn định, không phải bảo đảm thứ tự thời gian hay thứ tự nhân quả. Ví dụ không có nhiều relay cạnh tranh; phần triển khai thực tế cần cơ chế claim/lease hoặc khóa phù hợp với cơ sở dữ liệu đã chọn.

### Worker: kết quả, trạng thái và biên nhận cùng một commit

```python
def consume(db, event, crash=None):
    if (event.get("kind") != "report.requested"
            or event.get("payload_version") != 1):
        raise ContractError("unsupported event contract")

    with transaction(db):
        saved = db.execute(
            "SELECT * FROM outbox WHERE event_id = ?",
            (event.get("event_id"),),
        ).fetchone()
        if saved is None or event != event_from_row(saved):
            raise ContractError("unknown event or changed event content")

        receipt = db.execute(
            "SELECT outcome FROM receipts WHERE event_id = ?",
            (event["event_id"],),
        ).fetchone()
        if receipt is not None:
            return "DUPLICATE"

        report = db.execute(
            "SELECT state, version FROM reports WHERE report_id = ?",
            (event["report_id"],),
        ).fetchone()
        if (report["state"] != "QUEUED"
                or report["version"] != event["expected_version"]):
            db.execute(
                "INSERT INTO receipts VALUES (?, 'IGNORED')",
                (event["event_id"],),
            )
            return "IGNORED"

        body = f"synthetic-report:{event['report_id']}:v{report['version']}"
        db.execute(
            "INSERT INTO artifacts VALUES (?, ?, ?)",
            (event["report_id"], event["event_id"], body),
        )
        changed = db.execute(
            """UPDATE reports SET state = 'DONE', version = version + 1
               WHERE report_id = ? AND state = 'QUEUED' AND version = ?""",
            (event["report_id"], event["expected_version"]),
        )
        if changed.rowcount != 1:
            raise RuntimeError("business state changed; roll back result")
        db.execute(
            "INSERT INTO receipts VALUES (?, 'APPLIED')",
            (event["event_id"],),
        )
        if crash == "before_commit":
            raise SimulatedCrash("worker before commit")

    if crash == "after_commit":
        raise SimulatedCrash("worker after commit, before acknowledgement")
    return "APPLIED"


def process_head(db, broker, crash=None):
    if not broker.messages:
        return None
    outcome = consume(db, broker.messages[0], crash=crash)
    # Bỏ đầu hàng đợi tượng trưng cho ACK, chỉ làm khi consume trả về.
    broker.messages.pop(0)
    return outcome
```

Một lần nhận trùng trả về `DUPLICATE`, nhưng không tạo biên nhận thứ hai. `IGNORED` vẫn là một quyết định bền vững: đã biết vì sao sự kiện không được áp dụng. Nếu gặp phiên bản payload không hiểu, worker báo lỗi hợp đồng thay vì âm thầm bỏ thông điệp rồi trả thành công.

Fixture cho worker đọc cùng outbox để giữ ví dụ ngắn và phát hiện việc đổi nội dung dưới một `event_id`. Với worker ở cơ sở dữ liệu khác, không dựa vào truy vấn xuyên cơ sở dữ liệu như một giao dịch nguyên tử. Hãy xác thực hợp đồng thông điệp độc lập, lưu inbox/biên nhận tại cơ sở dữ liệu phía nhận, kèm thông tin giúp phát hiện tái sử dụng ID sai nội dung. Khóa chống trùng thường cần bao gồm định danh consumer nếu nhiều consumer độc lập cùng xử lý một sự kiện.

Trong fixture, một `return` nằm trong khối `with transaction(db)` vẫn đi qua phần thoát context manager và commit. Mã chỉ tiêm lỗi worker trước/sau commit ở nhánh `APPLIED`; nhánh trùng hoặc bỏ qua không tạo hiệu ứng báo cáo mới.

### Kịch bản đầu-cuối và sản phẩm đầu ra

Đầu vào là một cơ sở dữ liệu mới, `FakeBroker()` rỗng và yêu cầu `request_key="req-01"`, `report_id="report-01"`. Dùng các hàm hoàn chỉnh ở trên theo lịch dưới đây; ngoại lệ được bắt tại bước 2 để tiếp tục phục hồi. Test `test_publish_after_accept_can_duplicate_without_duplicate_effect` ở mục tiếp theo mã hóa đúng lịch này, không cần dịch vụ ngoài.

| Bước và thao tác | Trạng thái/phiên bản báo cáo | Cờ published | Số thông điệp | Số kết quả/biên nhận |
|---|---|---|---|---|
| 1. `request_report(db, "req-01", "report-01")` | `QUEUED` / 1 | 0 | 0 | 0 / 0 |
| 2. `relay_once(db, broker, "after_accept")` gây `SimulatedCrash` | `QUEUED` / 1 | 0 | 1 | 0 / 0 |
| 3. `relay_once(db, broker)` trả `True` | `QUEUED` / 1 | 1 | 2 | 0 / 0 |
| 4. `process_head(db, broker)` trả `APPLIED` | `DONE` / 2 | 1 | 1 | 1 / 1 |
| 5. `process_head(db, broker)` trả `DUPLICATE` | `DONE` / 2 | 1 | 0 | 1 / 1 |

Sản phẩm cuối là một báo cáo `DONE`, một outbox mang ID `report.requested:report-01:v1`, một artifact có `body="synthetic-report:report-01:v1"` và một receipt `APPLIED`. Phiên bản trong body là phiên bản đầu vào đã xử lý, không phải phiên bản 2 sau chuyển trạng thái. Đây là đầu ra mong đợi để đối chiếu, không phải kết quả đã chạy.

Ba lựa chọn thiết kế giữ kịch bản nhất quán:

1. Ghi yêu cầu và outbox cùng transaction để rollback không để lại ý định phát và commit không bỏ quên ý định.
2. Giữ nguyên `event_id` khi relay thử lại để hai thông điệp ở bước 3 vẫn được nhận diện là cùng một ý định, không phải hai việc mới.
3. Commit artifact, trạng thái và receipt cùng nhau; chỉ bỏ thông điệp sau đó để mất ACK dẫn đến giao lại an toàn thay vì mất kết quả.

Nhánh biên: nếu `cancel_report(db, "report-01")` thành công sau bước 3 nhưng trước bước 4, lần nhận đầu trả `IGNORED`, lần sau trả `DUPLICATE`; đầu ra là `CANCELLED` phiên bản 2, không có artifact và chỉ một receipt `IGNORED`. Việc đã phát không cho phép worker bỏ qua quyết định hủy đã commit.

## Kiểm thử theo điểm ngắt, không chỉ theo đường đi thành công

Khối test sau dùng đúng các hàm đã định nghĩa. Mọi vòng xử lý đều hữu hạn; không có vòng polling, tiến trình con hay broker thật.

```python
class ConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.db = new_database()
        self.broker = FakeBroker()

    def tearDown(self):
        self.db.close()

    def scalar(self, sql):
        return self.db.execute(sql).fetchone()[0]

    def assert_business_invariants(self):
        # DONE <=> có artifact, bao gồm cả chiều ngược lại.
        self.assertEqual(self.scalar("""
            SELECT COUNT(*) FROM reports r
            LEFT JOIN artifacts a ON a.report_id = r.report_id
            WHERE (r.state = 'DONE' AND a.report_id IS NULL)
               OR (r.state <> 'DONE' AND a.report_id IS NOT NULL)
        """), 0)
        self.assertEqual(self.scalar("""
            SELECT COUNT(*) FROM reports r
            LEFT JOIN outbox o ON o.report_id = r.report_id
            WHERE o.event_id IS NULL
        """), 0)
        self.assertEqual(self.scalar("""
            SELECT COUNT(*) FROM artifacts a
            LEFT JOIN receipts p ON p.event_id = a.event_id
            WHERE p.event_id IS NULL OR p.outcome <> 'APPLIED'
        """), 0)
        self.assertEqual(self.scalar("""
            SELECT COUNT(*) FROM receipts p
            LEFT JOIN artifacts a ON a.event_id = p.event_id
            WHERE p.outcome = 'APPLIED' AND a.event_id IS NULL
        """), 0)
        self.assertEqual(self.scalar("""
            SELECT COUNT(*) FROM receipts p
            JOIN artifacts a ON a.event_id = p.event_id
            WHERE p.outcome = 'IGNORED'
        """), 0)

    def seed_and_publish(self):
        request_report(self.db, "req-01", "report-01")
        self.assertTrue(relay_once(self.db, self.broker))

    def test_request_rollback_does_not_publish(self):
        with self.assertRaises(SimulatedCrash):
            request_report(self.db, "req-01", "report-01", "before_commit")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM reports"), 0)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM outbox"), 0)
        self.assertFalse(relay_once(self.db, self.broker))
        self.assertEqual(self.broker.messages, [])
        self.assert_business_invariants()

    def test_committed_request_survives_lost_response(self):
        with self.assertRaises(SimulatedCrash):
            request_report(self.db, "req-01", "report-01", "after_commit")
        self.assertEqual(self.scalar("SELECT state FROM reports"), "QUEUED")
        self.assertEqual(self.scalar("SELECT published FROM outbox"), 0)
        self.assertEqual(self.broker.messages, [])
        # Người dùng gửi lại cùng khóa, không tạo yêu cầu/outbox mới.
        event_id = request_report(self.db, "req-01", "report-01")
        self.assertEqual(event_id, "report.requested:report-01:v1")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM reports"), 1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM outbox"), 1)
        self.assertTrue(relay_once(self.db, self.broker))
        self.assertEqual(process_head(self.db, self.broker), "APPLIED")
        self.assert_business_invariants()

    def test_request_key_cannot_change_meaning(self):
        request_report(self.db, "req-01", "report-01")
        with self.assertRaises(ContractError):
            request_report(self.db, "req-01", "report-02")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM reports"), 1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM outbox"), 1)
        self.assert_business_invariants()

    def test_publish_failure_before_accept_is_retriable(self):
        request_report(self.db, "req-01", "report-01")
        with self.assertRaises(SimulatedCrash):
            relay_once(self.db, self.broker, "before_accept")
        self.assertEqual(self.scalar("SELECT published FROM outbox"), 0)
        self.assertEqual(self.broker.messages, [])
        self.assertTrue(relay_once(self.db, self.broker))
        self.assertEqual(len(self.broker.messages), 1)
        # Được phát không đồng nghĩa đã hoàn thành.
        self.assertEqual(self.scalar("SELECT state FROM reports"), "QUEUED")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM artifacts"), 0)
        self.assert_business_invariants()

    def test_publish_after_accept_can_duplicate_without_duplicate_effect(self):
        request_report(self.db, "req-01", "report-01")
        with self.assertRaises(SimulatedCrash):
            relay_once(self.db, self.broker, "after_accept")
        self.assertEqual(self.scalar("SELECT published FROM outbox"), 0)
        self.assertEqual(len(self.broker.messages), 1)
        self.assertTrue(relay_once(self.db, self.broker))
        self.assertEqual(len(self.broker.messages), 2)
        self.assertEqual(self.broker.messages[0], self.broker.messages[1])
        self.assertEqual(process_head(self.db, self.broker), "APPLIED")
        self.assertEqual(process_head(self.db, self.broker), "DUPLICATE")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM artifacts"), 1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM receipts"), 1)
        self.assertEqual(self.scalar("SELECT version FROM reports"), 2)
        self.assertEqual(self.broker.messages, [])
        self.assert_business_invariants()

    def test_worker_before_commit_rolls_back_every_business_write(self):
        self.seed_and_publish()
        with self.assertRaises(SimulatedCrash):
            process_head(self.db, self.broker, "before_commit")
        self.assertEqual(self.scalar("SELECT state FROM reports"), "QUEUED")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM artifacts"), 0)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM receipts"), 0)
        self.assertEqual(len(self.broker.messages), 1)
        self.assert_business_invariants()
        self.assertEqual(process_head(self.db, self.broker), "APPLIED")
        self.assert_business_invariants()

    def test_worker_after_commit_is_safe_to_redeliver(self):
        self.seed_and_publish()
        with self.assertRaises(SimulatedCrash):
            process_head(self.db, self.broker, "after_commit")
        self.assertEqual(self.scalar("SELECT state FROM reports"), "DONE")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM artifacts"), 1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM receipts"), 1)
        self.assertEqual(len(self.broker.messages), 1)
        self.assert_business_invariants()
        self.assertEqual(process_head(self.db, self.broker), "DUPLICATE")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM artifacts"), 1)
        self.assertEqual(self.scalar("SELECT version FROM reports"), 2)
        self.assert_business_invariants()

    def test_cancelled_request_rejects_old_work(self):
        self.seed_and_publish()
        self.assertTrue(cancel_report(self.db, "report-01"))
        self.assertEqual(process_head(self.db, self.broker), "IGNORED")
        self.assertEqual(self.scalar("SELECT state FROM reports"), "CANCELLED")
        self.assertEqual(self.scalar("SELECT version FROM reports"), 2)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM artifacts"), 0)
        self.assertEqual(self.scalar("SELECT outcome FROM receipts"), "IGNORED")
        self.assert_business_invariants()

    def test_unknown_contract_is_not_acknowledged_as_success(self):
        self.seed_and_publish()
        self.broker.messages[0]["payload_version"] = 99
        with self.assertRaises(ContractError):
            process_head(self.db, self.broker)
        self.assertEqual(len(self.broker.messages), 1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM receipts"), 0)
        self.assertEqual(self.scalar("SELECT state FROM reports"), "QUEUED")
        self.assert_business_invariants()


if __name__ == "__main__":
    unittest.main()
```

### Đọc kết quả mong đợi

Bộ mã định nghĩa chín test. Khi tự chạy nguyên các khối Python theo đúng thứ tự trong cùng một tệp, tiêu chí mong đợi là cả chín test đạt; đây là tiêu chí kiểm chứng, không phải báo cáo đã thực thi. Quan trọng hơn nhãn test xanh là các quan sát ở hai thời điểm: ngay sau lỗi và sau phục hồi.

Ví dụ, test broker nhận rồi mất phản hồi **phải** có hai thông điệp sau lần thử thứ hai. Nếu người viết test giả lập broker sao cho lỗi luôn xảy ra trước khi nhận, test có thể xanh nhưng bỏ sót đúng cửa sổ gây trùng cần kiểm tra. Tương tự, test worker sau commit phải cho thấy bản kết quả đã có trong khi thông điệp chưa được xác nhận.

Các truy vấn bất biến không thay thế các assert cụ thể. Khi không có dữ liệu nào, nhiều bất biến vẫn đúng một cách rỗng; cần thêm số lượng, trạng thái và kết quả sau phục hồi để chứng minh hệ thống thực sự tiến triển.

## Chuyển cách kiểm chứng sang ứng dụng Python thực tế

### Ranh giới của ORM và vòng đời request

Đặt bản ghi nghiệp vụ và outbox trong cùng transaction, cùng cơ sở dữ liệu. Một session đã `flush` chưa có nghĩa là dữ liệu đã commit hoặc kết nối khác đã nhìn thấy. Tránh để worker dùng đối tượng ORM đang gắn với request; truyền ID, phiên bản và dữ liệu tối thiểu cần thiết theo hợp đồng thông điệp.

Với CLI, áp dụng cùng nguyên tắc khi người dùng dừng chương trình rồi chạy lại: khóa yêu cầu phải có cách tái sử dụng nếu muốn chống trùng. Với ứng dụng WSGI hoặc ASGI, đừng coi công việc nằm trong bộ nhớ tiến trình web là hàng đợi bền vững. Khởi động lại, triển khai phiên bản mới hoặc mất tiến trình đều có thể làm mất phần việc chưa có dấu vết trong cơ sở dữ liệu.

Callback sau commit có thể đánh thức relay để giảm độ trễ, nhưng relay vẫn phải quét lại những ý định chưa được ghi nhận phát. Khi callback không chạy, outbox mới là nguồn phục hồi.

### Đồng thời và thứ tự

Fixture tuần tự không chứng minh an toàn cho hai worker chạy song song. Trong cơ sở dữ liệu đích, cần kiểm tra thêm:

- Hai relay cùng claim một dòng; lease hết hạn khi relay cũ vẫn đang phát.
- Hai worker cùng `SELECT` thấy chưa có biên nhận. `SELECT` trước `INSERT` không phải khóa chống trùng; ràng buộc duy nhất và xử lý xung đột trong giao dịch mới là hàng rào.
- Một worker hoàn thành trong khi thao tác hủy đang commit. Cần quy định rõ quyết định nào thắng theo thứ tự commit/khóa, không hứa rằng yêu cầu hủy đến sau sẽ thu hồi một kết quả đã hoàn thành.
- Thông điệp phiên bản mới đến trước phiên bản cũ. Với miền có nhiều thay đổi, phải định nghĩa bỏ qua, chờ thiếu phiên bản hay đọc lại trạng thái mới nhất. Không coi mọi sự kiện lệch phiên bản là vô hại trong mọi nghiệp vụ.

Câu `UPDATE` chỉ chuyển trạng thái khi đồng thời khớp `report_id`, `state = 'QUEUED'` và `version = expected_version`. Với cơ sở dữ liệu có snapshot/khóa khác nhau, lỗi xung đột hoặc lỗi serialization có thể yêu cầu rollback rồi thử lại cả giao dịch. Không nuốt ngoại lệ vi phạm unique và tiếp tục dùng một giao dịch đã bị đánh dấu lỗi.

### Mức kiểm thử và giới hạn bằng chứng

| Mức | Cần chứng minh | Không được kết luận quá mức |
|---|---|---|
| Fixture ngoại tuyến | Logic rollback, phát trùng, chống trùng và trạng thái theo lịch xác định | Broker thật có cùng ngữ nghĩa với danh sách Python |
| Tích hợp cơ sở dữ liệu đích | Isolation, unique, khóa, hành vi ORM và kết nối độc lập | Mạng hoặc ACK của broker đã đúng |
| Tích hợp transport trong môi trường thử nghiệm riêng | Xác nhận phát, giao lại, ACK sau commit, lỗi kết nối | Không còn mọi lỗi vận hành |
| Phục hồi có kiểm soát | Tiến trình mới nối lại được ý định và biên nhận đã lưu | SQLite trong bộ nhớ chứng minh độ bền qua tắt máy |

Các mức sau là kế hoạch kiểm chứng cho sản phẩm, không phải thao tác cần thực hiện trong bài tập ngoại tuyến này. Khi chuyển fixture sang dự án, chốt phiên bản thư viện và kiểm tra cấu hình thực tế của broker, framework và cơ sở dữ liệu trước khi gắn tên bảo đảm. Chế độ chạy tác vụ ngay trong tiến trình test thường bỏ qua serialization, kết nối và ranh giới giao dịch giữa hai tiến trình; một test như vậy không đủ thay thế kiểm thử tích hợp.

### Retry, cách ly và đối soát

Phân biệt lỗi tạm thời với lỗi không thể sửa bằng thử lại:

- Mất kết nối trước/sau phát: giữ cùng `event_id`, thử lại có giới hạn và có độ trễ phù hợp.
- Xung đột giao dịch tạm thời: rollback, nạp lại trạng thái và thử lại toàn bộ đơn vị giao dịch.
- Payload không hiểu hoặc sai cấu trúc: cách ly để xem xét, giữ lý do và thông tin truy vết; không thử lại vô hạn như lỗi mạng.
- Việc quá hạn retry: chuyển sang trạng thái lỗi vận hành/nghiệp vụ đã định nghĩa, hoặc chờ can thiệp có kiểm soát. Không tự đổi thành `DONE` để làm sạch hàng đợi.

Nếu cách ly được coi là xử lý xong một lần giao, phải lưu quyết định cách ly bền vững trước khi ACK. Fixture cố ý để thông điệp lỗi ở đầu danh sách để thấy nó chưa được xác nhận; đây không phải thiết kế hàng đợi sản phẩm hoàn chỉnh.

Một tác vụ đối soát nên phát hiện ít nhất:

- Yêu cầu đã được chấp nhận nhưng không có outbox.
- Outbox chưa phát quá ngưỡng thời gian vận hành.
- Outbox đã ghi nhận phát nhưng nghiệp vụ chưa đạt trạng thái cuối quá thời hạn dự kiến.
- `DONE` thiếu kết quả, kết quả thiếu biên nhận hoặc `CANCELLED` lại có kết quả.

Đối soát không được sửa bằng cách luôn sinh sự kiện mới. Trước hết xác định ý định gốc, trạng thái hiện tại và khả năng phát lại cùng ID. Trong hệ thống thật, các bản ghi thời gian, số lần thử và lý do lỗi giúp điều tra; chúng không nên làm thay đổi ý nghĩa bất biến của ID sự kiện.

### Dấu vết quan sát cần có

Gắn `request_key`, `report_id`, `event_id`, phiên bản và số lần thử vào log có cấu trúc. Phân biệt log `request_committed`, `publish_confirmed`, `business_committed` và `acknowledged`; một log “task sent” không chứng minh kết quả đã có. Không ghi dữ liệu nhạy cảm trong payload vào log chỉ để dễ debug.

Theo dõi độ tuổi bản outbox chưa phát, độ trễ từ commit đến hoàn thành, số lần giao trùng, số quyết định bỏ qua và số lỗi hợp đồng. Tỷ lệ task thành công cao vẫn có thể che giấu các yêu cầu bị mất trước khi tạo task; cần đối chiếu từ phía yêu cầu đã commit.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi publish ngay sau `flush` hoặc trước commit | Worker có thể nhận dữ liệu chưa nhìn thấy; rollback để lại việc không có yêu cầu hợp lệ | Ghi yêu cầu và outbox trong cùng transaction; relay chỉ đọc ý định đã commit |
| Chỉ dùng callback sau commit làm nguồn phát | Callback nằm trong tiến trình có thể mất sau commit, khiến yêu cầu ở `QUEUED` mãi | Dùng callback để đánh thức; giữ outbox để relay tìm lại khi callback không chạy |
| Commit `published = 1` trước publish | Tiến trình dừng giữa hai bước khiến relay bỏ qua công việc chưa phát | Chỉ ghi nhận sau khi publish trả thành công; giữ khả năng phát lại cùng ID khi kết quả chưa rõ |
| Sinh `event_id` mới mỗi lần thử lại | Bản sao trông như ý định mới, nên biên nhận theo ID cũ không chặn được hiệu ứng lặp | Tạo ID khi ghi outbox; relay lấy lại ID đó cho mọi lần phát cùng ý định |
| ACK rồi mới commit kết quả | Commit lỗi hoặc tiến trình dừng sẽ làm mất thông điệp mà chưa có kết quả | Commit kết quả, trạng thái và receipt trước; ACK sau khi quyết định đã bền vững |
| Chỉ kiểm tra receipt mà không kiểm tra trạng thái/phiên bản | Một sự kiện chưa xử lý vẫn có thể đã lỗi thời sau thao tác hủy | Kiểm tra `QUEUED` và `expected_version`; commit receipt `IGNORED` nếu không còn phù hợp |

## Bài thực hành

Dùng đúng fixture tổng hợp, mỗi bài bắt đầu với cơ sở dữ liệu và broker mới. Chỉ viết test hữu hạn hoặc phân tích trên giấy, không thêm broker, HTTP request hay API bên ngoài.

1. **Giao trùng:** tạo và phát yêu cầu `req-01` / `report-01`, lưu bản sao thông điệp trước khi nhận. Sau một lần `APPLIED`, thêm bản sao ấy vào `FakeBroker.messages` và nhận lại. Đầu ra cần có: giá trị trả về, số artifact, số receipt và phiên bản báo cáo sau mỗi lần nhận.
2. **Gửi lại yêu cầu:** tạo, phát và xử lý `req-01` / `report-01` đến `DONE`, rồi gọi lại `request_report` với đúng hai giá trị đó. Viết assert cho ID trả về, số yêu cầu, outbox, artifact, receipt và phiên bản; chỉ rõ có cần phát công việc mới không.
3. **Hủy lặp:** tạo và phát `req-01` / `report-01`, gọi `cancel_report` hai lần rồi mới nhận thông điệp. Viết assert cho hai giá trị trả về khi hủy, phiên bản, kết quả nhận, trạng thái cuối, số artifact và outcome của receipt.
4. **Lịch gây mất việc:** trên giấy, relay commit cờ phát trước rồi mới publish cho một outbox chưa phát. Chọn một điểm ngắt và lập bảng số thông điệp, cờ phát, trạng thái báo cáo ngay sau lỗi và sau một lần relay phục hồi. Nêu vì sao truy vấn đối soát vẫn cần thiết. Không sửa fixture theo thứ tự sai này.
5. **Ranh giới hiệu ứng xa:** giả định bước tạo artifact được thay bằng một lời gọi HTTP ghi dữ liệu ở dịch vụ khác. Chỉ phân tích, không gọi mạng. Viết hai tiêu chí Given–When–Then cho trường hợp phía xa đã thành công nhưng mất phản hồi, và trường hợp phía xa thành công nhưng transaction cục bộ rollback; nêu bất biến không còn được transaction hiện tại bảo vệ cùng yêu cầu phục hồi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Lần đầu `APPLIED`, lần sau `DUPLICATE`; cả hai thời điểm đều có một artifact, một receipt `APPLIED` và phiên bản 2. Bản sao giữ cùng ID nên receipt đã commit ngăn tạo thêm hiệu ứng.
2. ID vẫn là `report.requested:report-01:v1`; vẫn có một yêu cầu, một outbox, một artifact và một receipt `APPLIED`, phiên bản 2. Outbox vẫn `published = 1`, không cần phát việc mới vì gửi lại cùng khóa không phải lệnh tái tạo báo cáo.
3. Hủy lần đầu trả `True`, lần sau `False`; phiên bản giữ ở 2. Lần nhận trả `IGNORED`, trạng thái cuối `CANCELLED`, không có artifact, một receipt `IGNORED`. Điều kiện `WHERE state = 'QUEUED'` ngăn lần hủy sau tăng phiên bản; worker không áp dụng sự kiện đã cũ.
4. Điểm ngắt là sau commit cờ phát nhưng trước publish. Ngay sau lỗi và sau một lần `relay_once`, hàng đợi đều rỗng, cờ phát đều 1, báo cáo vẫn `QUEUED`; relay phục hồi trả `False` nếu không có outbox nào khác. Bất biến tiến triển bị phá dù yêu cầu và outbox còn tồn tại, nên đối soát phải tìm cả ý định đã ghi nhận phát nhưng nghiệp vụ chưa kết thúc, không chỉ outbox chưa phát.
5. Tiêu chí A: **Given** phía xa đã ghi hiệu ứng dưới khóa ổn định, **When** mất phản hồi và gửi lại cùng khóa, **Then** phía xa trả lại kết quả cũ, không ghi hiệu ứng lần hai. Tiêu chí B: **Given** phía xa đã thành công, **When** transaction cục bộ rollback, **Then** hiệu ứng xa vẫn tồn tại và đối soát phải tìm lại kết quả theo khóa để phục hồi quyết định cục bộ. Đây là yêu cầu thiết kế cần phía xa hỗ trợ, không phải bảo đảm fixture đã cung cấp. Bất biến nguyên tử giữa hiệu ứng, trạng thái và receipt không còn được transaction cục bộ bảo vệ; cần hợp đồng idempotency, dấu vết kết quả và quy trình phục hồi thay vì coi rollback là thu hồi HTTP.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `published = 0` không chứng minh broker chưa từng nhận thông điệp?
2. `flush` của ORM và commit khác nhau ở điểm nào khi worker dùng kết nối khác?
3. Vì sao không dùng một khóa duy nhất thay cho cả `request_key` và `event_id` trong mọi trường hợp?
4. Điều gì xảy ra nếu ACK trước commit, so với commit trước ACK?
5. Chín test tuần tự với SQLite `:memory:` chứng minh được gì và chưa chứng minh được gì về phục hồi và đồng thời?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Broker có thể đã nhận nhưng phản hồi bị mất trước khi relay cập nhật cờ. Vì vậy phải coi kết quả phát là chưa rõ và cho phép phát lại cùng ID, thay vì kết luận chắc chắn chưa phát.
2. `flush` đẩy câu lệnh xuống cơ sở dữ liệu trong transaction còn mở; transaction vẫn có thể rollback và kết nối khác chưa chắc nhìn thấy dữ liệu. Commit mới kết thúc thành công đơn vị giao dịch, nên phát sau `flush` vẫn có thể tạo việc không có dữ liệu hợp lệ.
3. `request_key` nhận diện lần gửi lại từ phía gọi, còn `event_id` nhận diện ý định được phát và giao lại. Một yêu cầu trong mô hình khác có thể sinh nhiều sự kiện; ghép hai vai trò làm chính sách chống trùng sai ở một trong hai ranh giới.
4. ACK trước commit có cửa sổ mất việc khi commit thất bại mà thông điệp đã bị bỏ. Commit trước ACK có cửa sổ giao trùng khi ACK bị mất, nhưng receipt cùng giao dịch giúp nhận ra hiệu ứng đã áp dụng.
5. Chúng kiểm chứng các bất biến và lịch rollback/giao lại được định nghĩa trong fixture. Chúng không chứng minh độ bền qua tắt máy của dữ liệu trong bộ nhớ, tranh chấp nhiều worker hay ngữ nghĩa broker thật, vì không tạo ra những điều kiện đó.

</details>

## Checklist trước khi xuất bản

- [ ] Yêu cầu và outbox cùng commit; test rollback xác nhận cả hai bảng và hàng đợi đều rỗng.
- [ ] Retry cùng `request_key` giữ nguyên ý nghĩa đầu vào; thay đầu vào dưới cùng khóa bị từ chối.
- [ ] Relay không ghi nhận phát trước publish; cả lỗi trước nhận và sau nhận đều có quan sát riêng.
- [ ] Phát lại giữ nguyên `event_id`; hai thông điệp cùng ý định chỉ tạo một artifact và một receipt.
- [ ] Kết quả, trạng thái và receipt cùng transaction; worker chỉ ACK sau commit hoặc sau khi nhận ra quyết định đã commit.
- [ ] Hủy hoặc lệch phiên bản không bị đổi thành `DONE`; test kiểm tra receipt `IGNORED` và không có artifact.
- [ ] Payload không hỗ trợ không bị ACK như thành công; kế hoạch sản phẩm có cách ly bền vững và retry hữu hạn.
- [ ] Kết luận nêu rõ giới hạn ngoại tuyến/tuần tự; fixture không dùng mạng, dịch vụ thật hoặc vòng xử lý vô hạn, và đối soát kiểm tra cả `DONE` thiếu kết quả lẫn việc đã phát chưa kết thúc.

## Kết luận

Kiểm chứng tích hợp tác vụ nền bắt đầu từ bất biến nghiệp vụ và những điểm hệ thống có thể ngừng giữa chừng. Commit yêu cầu phải đi cùng ý định phát; phát có thể lặp; xử lý phải nhận ra sự kiện cũ; kết quả, trạng thái và biên nhận phải cùng được commit trước khi xác nhận.

Một bộ test có giá trị không chỉ chứng minh “công việc chạy được”. Nó cho thấy dữ liệu còn gì sau từng lỗi, cơ chế nào tiếp tục công việc, và vì sao lần giao lại không phá trạng thái nghiệp vụ đã được quyết định.

## Tài liệu tham khảo

- [Python: sqlite3 và điều khiển giao dịch](https://docs.python.org/3/library/sqlite3.html): tra cứu `isolation_level`, `BEGIN`, commit/rollback và cơ sở dữ liệu `:memory:` dùng trong fixture; đối chiếu chế độ giao dịch của phiên bản Python triển khai.
- [SQLite: Atomic Commit](https://sqlite.org/atomiccommit.html): tra cứu tính nguyên tử và giả định phục hồi khi dùng rollback journal; phân biệt giải thích độ bền trên đĩa với phạm vi fixture trong bộ nhớ.
- [Django: Database transactions](https://docs.djangoproject.com/en/stable/topics/db/transactions/): tra cứu `atomic()`, `on_commit()` và xử lý lỗi giao dịch khi chuyển nguyên tắc outbox sang ứng dụng web Python.
