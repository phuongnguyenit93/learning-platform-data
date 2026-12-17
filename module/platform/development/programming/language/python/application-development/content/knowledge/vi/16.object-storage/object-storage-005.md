# Phối hợp lưu đối tượng với giao dịch cơ sở dữ liệu bằng trạng thái xử lý, thao tác idempotent và dọn đối tượng mồ côi

> **Trọng tâm bài học:** Phối hợp giao dịch DB và kho đối tượng bằng ý định bền vững, trạng thái xử lý và các bước có thể chạy lại sau lỗi. **Nguyên tắc cốt lõi:** Không giả định hai hệ thống có chung rollback; chỉ công bố nội dung đã xác minh và chỉ dọn khi chứng minh được đúng quyền, đúng đối tượng và không còn tham chiếu hợp lệ.

## Mục tiêu học tập

- Thiết kế bất biến và chuyển trạng thái cho vòng đời tạo, công bố, hủy và xóa tệp.
- Phân biệt bảo đảm của transactional outbox với idempotency và xử lý kết quả upload chưa xác định.
- Áp dụng fingerprint, khóa đối tượng bất biến và cập nhật có điều kiện để chống xử lý lặp hoặc kết quả cũ.
- Xây dựng quyết định dọn mồ côi có đối soát, khoảng chờ, kiểm tra quyền và bảo vệ tham chiếu mới.
- Kiểm chứng luồng phục hồi bằng mock tại các điểm dừng trước và sau hiệu ứng ngoài DB.

Một ứng dụng Python cho phép người dùng đính kèm chứng từ vào hóa đơn. Cơ sở dữ liệu lưu quyền sở hữu, hóa đơn liên quan và trạng thái xử lý; kho đối tượng lưu nội dung tệp. Người dùng chỉ nên nhìn thấy tệp sau khi cả hai phía đã sẵn sàng.

Vấn đề nằm ở khoảng cách giữa hai hệ thống: `COMMIT` của cơ sở dữ liệu không bao gồm lệnh tải lên hoặc xóa ở kho đối tượng. Một tiến trình CLI, worker nền hay dịch vụ web chạy qua WSGI/ASGI đều có thể dừng đúng giữa hai thao tác. Bao một lời gọi tải tệp trong `with transaction:` không biến chúng thành một giao dịch phân tán.

Bài này xây dựng một quy trình có thể tiếp tục sau lỗi, thay vì giả định mọi bước luôn thành công. Các ví dụ chỉ dùng dữ liệu giả và mô phỏng trong bộ nhớ, không kết nối cơ sở dữ liệu, tài khoản hay kho lưu trữ thật.

## 1. Đặt bất biến trước khi chọn thứ tự thao tác

Với chứng từ thuộc một tổ chức, có thể chọn các bất biến sau:

1. Chỉ bản ghi `READY` mới được dùng để cấp quyền đọc nội dung. Mọi lần đọc vẫn phải kiểm tra người dùng và tổ chức sở hữu.
2. Mỗi đối tượng có một khóa bất biến cho một lần tạo. Không tái sử dụng khóa đã xóa cho một tệp mới.
3. Một yêu cầu được gửi lại với cùng khóa idempotency và cùng nội dung chỉ tạo một tài nguyên nghiệp vụ.
4. Cùng khóa idempotency nhưng khác nội dung hoặc khác hóa đơn đích là xung đột, không phải yêu cầu cập nhật ngầm.
5. Tác vụ nền được phép chạy lại. Chạy lại không được tạo thêm tài nguyên, công bố tệp đã bị hủy hoặc xóa tệp đang được sử dụng.
6. Mọi trạng thái chưa hoàn thành đều có đường tiếp tục, hết hạn hoặc xử lý thủ công; không có trạng thái “đang làm” vô thời hạn mà không ai theo dõi.

Không thể bảo đảm tuyệt đối rằng `READY` luôn đồng nghĩa tệp sẽ tồn tại mãi. Quản trị viên, chính sách vòng đời hoặc lỗi ngoài quy trình có thể làm mất đối tượng. Vì vậy, ngoài bất biến của luồng ghi, vẫn cần phát hiện bản ghi `READY` bị thiếu nội dung và có quy trình phục hồi.

### Vì sao hai cách làm đơn giản đều có lỗ hổng?

| Thứ tự | Điểm dừng có thể xảy ra | Hệ quả |
|---|---|---|
| Ghi đối tượng, sau đó ghi DB | Đã tải lên nhưng giao dịch DB thất bại | Đối tượng không có bản ghi tham chiếu, tốn dung lượng và có thể giữ dữ liệu quá lâu |
| Ghi DB là hoàn tất, sau đó tải lên | DB đã commit nhưng tải lên chưa xong | Người dùng thấy một tệp không thể tải xuống |
| Tải lên trong giao dịch DB dài | Kho lưu trữ chậm hoặc trả lỗi không rõ kết quả | Giữ khóa DB lâu nhưng vẫn không có rollback chung |
| Ghi DB, rồi gửi thông điệp riêng | Tiến trình dừng sau commit, trước khi gửi | Công việc đã được ghi nhận nhưng không có worker nào biết để thực hiện |

Giải pháp là phân biệt **ý định nghiệp vụ đã được ghi nhận** với **nội dung đã sẵn sàng**, rồi dùng các bước nhỏ có thể lặp lại.

## 2. Mô hình trạng thái và dữ liệu tối thiểu

Một bảng `attachment` có thể chứa:

| Trường | Vai trò |
|---|---|
| `id`, `tenant_id`, `parent_id` | Định danh tệp, tổ chức sở hữu và hóa đơn được phép đính kèm |
| `object_key` | Khóa nội bộ do máy chủ sinh; không lấy trực tiếp từ đường dẫn người dùng gửi |
| `state` | Trạng thái vòng đời |
| `expected_size`, `expected_sha256` | Định danh nội dung dự kiến để đối chiếu |
| `idempotency_key`, `request_fingerprint` | Nhận diện việc gửi lại và phát hiện sử dụng lại khóa với yêu cầu khác |
| `created_at`, `updated_at`, `expires_at` | Theo dõi tuổi và hạn xử lý |
| `version` hoặc `generation` | Kiểm soát cập nhật đồng thời, phân biệt các thế hệ công việc |
| `object_version_id` nếu có | Định danh phiên bản cụ thể của đối tượng đã xác minh |
| `last_error_code`, `attempt_count` | Chẩn đoán và điều phối việc thử lại, không chứa bí mật |

Ràng buộc duy nhất trên `(tenant_id, idempotency_key)` phải do DB thực thi. Kiểm tra trước bằng `SELECT` rồi `INSERT` mà không có ràng buộc duy nhất vẫn có thể tạo hai bản ghi khi hai yêu cầu đến cùng lúc. Khi gặp xung đột duy nhất, đọc lại bản ghi hiện có và so sánh fingerprint.

Nếu các API khác nhau dùng cùng không gian khóa idempotency, thêm loại thao tác vào phạm vi duy nhất hoặc đưa loại thao tác vào fingerprint. Không để khóa của thao tác “tạo chứng từ” vô tình được dùng cho thao tác khác.

### Các chuyển trạng thái chính

```mermaid
stateDiagram-v2
    [*] --> PENDING_UPLOAD: Ghi ý định và outbox
    PENDING_UPLOAD --> READY: Tải lên và xác minh thành công
    PENDING_UPLOAD --> FAILED: Không thể tiếp tục với dữ kiện hiện tại
    READY --> DELETE_PENDING: Chấp nhận yêu cầu xóa
    FAILED --> DELETE_PENDING: Cần dọn nội dung còn sót
    DELETE_PENDING --> DELETED: Xác nhận đã dọn an toàn
    DELETED --> [*]
```

- `PENDING_UPLOAD`: đã có ý định bền vững, chưa được cấp quyền tải xuống.
- `READY`: đã kiểm tra nội dung mong đợi và commit metadata cần thiết.
- `FAILED`: không tự tiếp tục với dữ kiện hiện tại. Không có nghĩa chắc chắn kho lưu trữ chưa nhận tệp.
- `DELETE_PENDING`: đã chặn sử dụng mới, nhưng việc xóa vật lý chưa được xác nhận hoàn tất.
- `DELETED`: hoàn tất quy trình xóa theo chính sách đã định; vẫn giữ dấu vết cần thiết để tránh công bố lại hoặc tái sử dụng khóa.

Lỗi tạm thời không nhất thiết chuyển sang `FAILED`. Có thể giữ `PENDING_UPLOAD`, tăng số lần thử và đặt `next_attempt_at`. Khi đạt giới hạn thử lại, cần trạng thái có thể quan sát được và đường xử lý tiếp, không chỉ bỏ thông điệp vào một nơi không ai theo dõi.

Yêu cầu hủy trong lúc đang tải lên cần quy ước riêng. Chẳng hạn, ghi `cancel_requested`, ngừng cấp quyền ghi mới, để bộ điều phối đưa tài nguyên sang nhánh dọn dẹp. Không chỉ đổi trạng thái rồi cho rằng một lời gọi tải lên đang bay sẽ tự dừng.

## 3. Quy trình tạo tệp có thể phục hồi

### Bước A: tiếp nhận và ghi ý định trong DB

Sau khi kiểm tra người gọi có quyền đính kèm vào hóa đơn:

1. Kiểm tra kích thước, loại nội dung được phép và các giới hạn nghiệp vụ.
2. Tính checksum nội dung và fingerprint của yêu cầu. Fingerprint phải bao gồm các thuộc tính có ý nghĩa như hóa đơn đích, checksum, kích thước và các lựa chọn xử lý ảnh hưởng đến kết quả.
3. Trong một giao dịch DB ngắn, tạo bản ghi `PENDING_UPLOAD` cùng một công việc trong bảng outbox.
4. Commit cả bản ghi và công việc cùng lúc.

Khóa đối tượng có thể được tạo từ một UUID của tài nguyên. Tên tệp gốc chỉ là metadata hiển thị đã được xử lý an toàn, không phải khóa cho phép người gọi ghi đè tùy ý.

Nếu worker sẽ tải lên sau khi yêu cầu HTTP kết thúc, nội dung nguồn cũng phải tồn tại bền vững. Một tệp tạm trên máy web có thể mất khi container khởi động lại. Các lựa chọn gồm lưu tạm trong DB cho tệp nhỏ hoặc dùng một vùng staging bền vững có thời hạn. Vùng staging lại có vòng đời cần theo dõi và dọn riêng. Không đánh dấu công việc “có thể retry” khi nguồn duy nhất đã biến mất.

### Bước B: thực hiện ngoài giao dịch DB

Worker lấy công việc và ghi nội dung vào đúng khóa đã cấp. Sau đó đối chiếu kích thước, checksum hoặc thông tin toàn vẹn được kho lưu trữ bảo đảm.

Nếu lệnh tải lên bị timeout, kết quả là **chưa biết**, không mặc nhiên là thất bại. Đối tượng có thể đã được tạo. Worker kiểm tra đúng khóa hoặc phiên bản dự kiến:

- Đã có đúng nội dung: tiếp tục bước hoàn tất, không tạo khóa mới.
- Chưa có đối tượng: thử lại theo chính sách.
- Có nội dung khác: dừng công bố, ghi nhận xung đột và điều tra; không ghi đè để “chữa” lỗi.
- Không thể kiểm tra vì mất quyền hoặc mất kết nối: giữ trạng thái chưa xác định, không suy ra rằng có thể xóa hay tạo lại tùy ý.

Không dùng `ETag` như một checksum SHA-256 phổ quát. Ý nghĩa của nó phụ thuộc kho lưu trữ và cách tải lên. Cũng không coi một trường metadata tùy ý do client tự khai là bằng chứng nội dung đã được kiểm tra. Luồng nhận dữ liệu hoặc cơ chế checksum của kho phải thực sự xác minh dữ liệu tương ứng.

### Bước C: công bố trong một giao dịch DB khác

Worker chỉ chuyển `PENDING_UPLOAD` sang `READY` khi bản ghi vẫn thuộc đúng thế hệ công việc và chưa bị hủy. Cập nhật có điều kiện, ví dụ theo `id`, `state`, `version`, giúp một kết quả cũ không ghi đè quyết định mới.

Trong cùng giao dịch này:

- Lưu metadata đã xác minh.
- Đổi trạng thái thành `READY`.
- Đánh dấu công việc outbox đã hoàn tất.
- Ghi sự kiện nghiệp vụ tiếp theo nếu cần.

Nếu tiến trình dừng sau tải lên nhưng trước commit này, lần chạy lại xác minh đối tượng đã có và tiếp tục. Đây là tình huống bình thường của quy trình, không phải ngoại lệ cần xóa toàn bộ rồi làm lại.

Với HTTP, có thể trả mã chấp nhận xử lý kèm `attachment_id` và trạng thái, sau đó cho client hỏi tiến độ. Không trả thành công theo nghĩa “tệp đã sẵn sàng” khi mới ghi ý định. Với CLI, hiển thị rõ mã tài nguyên và trạng thái cuối hoặc hướng dẫn kiểm tra tiếp; việc đóng cửa sổ CLI không được làm mất công việc đã cam kết.

## 4. Outbox và idempotency giải quyết hai vấn đề khác nhau

**Transactional outbox** giải quyết khoảng trống giữa commit DB và phát sinh công việc: ghi bản ghi nghiệp vụ và outbox trong cùng giao dịch. Một bộ phát hoặc worker đọc outbox để thực hiện phần việc bên ngoài.

Nếu dùng thêm hàng đợi, bộ phát có thể gửi thành công nhưng dừng trước khi đánh dấu đã gửi. Thông điệp sẽ xuất hiện lại. Nếu worker tải lên thành công nhưng chưa ghi hoàn tất, nó cũng có thể nhận lại công việc. Vì vậy, thiết kế thường dựa vào **giao ít nhất một lần**, không dựa vào lời hứa “chỉ thực hiện một lần” trên toàn bộ DB, hàng đợi và kho đối tượng.

**Idempotency** làm cho việc lặp lại đó có kết quả nghiệp vụ ổn định:

| Phạm vi | Khóa ổn định | Cách xử lý lặp |
|---|---|---|
| Yêu cầu tạo tệp | Tổ chức + khóa idempotency | Trả về cùng tài nguyên nếu fingerprint khớp; báo xung đột nếu không khớp |
| Công việc tải lên | ID công việc + ID/thế hệ tài nguyên | Dùng lại khóa đối tượng; xác minh nội dung; cập nhật trạng thái có điều kiện |
| Công việc xóa | ID công việc + khóa/phiên bản cần xóa | Đối tượng đã vắng mặt vẫn là kết quả đạt yêu cầu nếu đã xác định đúng đích |
| Công việc nghiệp vụ tiếp theo | ID sự kiện | Ghi nhận đã áp dụng trong cùng giao dịch với hiệu ứng DB tương ứng |

Khóa idempotency không phải thông tin xác thực. Biết khóa của người khác không được phép đọc trạng thái hoặc lấy tệp của họ. Thời hạn giữ khóa cũng là một quyết định nghiệp vụ: hết hạn khóa có thể khiến một yêu cầu rất cũ tạo tài nguyên mới. Cần công bố thời hạn hỗ trợ retry và giữ đủ dấu vết cho khoảng thời gian đó.

## 5. Sản phẩm mẫu: phục hồi upload chứng từ bằng Python thuần

**Kịch bản đầu-cuối:** Tổ chức giả `tenant-demo` đính kèm nội dung `b"demo receipt"` vào hóa đơn giả `invoice-demo`, với khóa yêu cầu `request-demo`. API đã xác thực người gọi và quyền trên hóa đơn trước khi đặt chỗ. Worker bị dừng ngay sau khi ghi đối tượng; lần nhận lại phải hoàn tất đúng tài nguyên cũ, còn yêu cầu cùng khóa nhưng khác nội dung phải bị từ chối.

**Sản phẩm đầu ra:** Một chương trình Python 3.10+ chỉ dùng thư viện chuẩn, gồm kho giả, DB giả, hàm tiếp nhận, worker và các assertion đầu-cuối. Khi chạy toàn bộ khối mã, chương trình kết thúc không lỗi, có đúng một bản ghi `READY`, một đối tượng, không còn sự kiện upload và không in dữ liệu nhạy cảm. Đây là kết quả kỳ vọng của mô phỏng, không phải báo cáo kiểm thử kho thật.

Đoạn mã sau mô phỏng riêng đường `PENDING_UPLOAD → READY`. Nguồn tệp được giữ ngay trong bản ghi để minh họa một nguồn có thể đọc lại. Không dùng cách này như mặc định cho tệp lớn.

`MemoryDB` dùng bản sao để mô phỏng rollback và chỉ phục vụ một luồng thực thi. Nó không phải DB bền vững, không mô phỏng khóa hoặc mức cô lập và không dùng được cho nhiều worker thật. Mã không triển khai nhánh xóa đồng thời; các yêu cầu phối hợp nhánh đó được phân tích ở phần sau.

```python
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from uuid import uuid4
import json


@dataclass
class Attachment:
    id: str
    tenant_id: str
    parent_id: str
    object_key: str
    request_fingerprint: str
    expected_sha256: str
    expected_size: int
    staged_body: bytes | None
    state: str = "PENDING_UPLOAD"


@dataclass(frozen=True)
class UploadEvent:
    id: str
    attachment_id: str


class MemoryDB:
    def __init__(self):
        self.attachments: dict[str, Attachment] = {}
        self.requests: dict[tuple[str, str], str] = {}
        self.outbox: dict[str, UploadEvent] = {}

    @contextmanager
    def transaction(self):
        before = deepcopy(
            (self.attachments, self.requests, self.outbox)
        )
        try:
            yield self
        except Exception:
            self.attachments, self.requests, self.outbox = before
            raise


class FakeObjectStore:
    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def put_immutable(self, key: str, body: bytes) -> None:
        if key in self.objects and self.objects[key] != body:
            raise ValueError("object key already has different content")
        self.objects.setdefault(key, body)

    def inspect(self, key: str) -> tuple[int, str]:
        body = self.objects[key]
        return len(body), sha256(body).hexdigest()


def reserve_attachment(
    db: MemoryDB,
    tenant_id: str,
    authorized_parent_id: str,
    idempotency_key: str,
    body: bytes,
) -> str:
    # API đã xác thực tenant và quyền ghi vào parent trước khi gọi.
    # Ví dụ chỉ nhận bytes nhỏ đã kiểm tra, không nhận URL hay đường dẫn.
    if not idempotency_key or not body or len(body) > 1_000_000:
        raise ValueError("invalid request")

    content_hash = sha256(body).hexdigest()
    canonical_request = json.dumps(
        {
            "parent_id": authorized_parent_id,
            "size": len(body),
            "sha256": content_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    fingerprint = sha256(canonical_request).hexdigest()
    scope = (tenant_id, idempotency_key)

    with db.transaction():
        existing_id = db.requests.get(scope)
        if existing_id is not None:
            old = db.attachments[existing_id]
            if old.request_fingerprint != fingerprint:
                raise ValueError("idempotency key conflicts with request")
            return existing_id

        attachment_id = uuid4().hex
        row = Attachment(
            id=attachment_id,
            tenant_id=tenant_id,
            parent_id=authorized_parent_id,
            object_key=f"attachments/{attachment_id}",
            request_fingerprint=fingerprint,
            expected_sha256=content_hash,
            expected_size=len(body),
            staged_body=body,
        )
        event_id = f"upload:{attachment_id}"
        db.attachments[attachment_id] = row
        db.requests[scope] = attachment_id
        db.outbox[event_id] = UploadEvent(event_id, attachment_id)
        return attachment_id


def process_upload(
    db: MemoryDB,
    store: FakeObjectStore,
    event_id: str,
    *,
    stop_after_put: bool = False,
) -> None:
    event = db.outbox.get(event_id)
    if event is None:
        return  # Công việc đã được hoàn tất.

    row = db.attachments[event.attachment_id]
    if row.state == "READY":
        with db.transaction():
            db.outbox.pop(event_id, None)
        return
    if row.state != "PENDING_UPLOAD":
        raise ValueError("upload is no longer permitted")
    if row.staged_body is None:
        raise ValueError("durable source is missing")

    # Hiệu ứng bên ngoài không nằm trong transaction của DB.
    store.put_immutable(row.object_key, row.staged_body)
    if stop_after_put:
        raise RuntimeError("simulated stop after object write")

    actual_size, actual_hash = store.inspect(row.object_key)
    if (actual_size, actual_hash) != (
        row.expected_size,
        row.expected_sha256,
    ):
        raise ValueError("object integrity check failed")

    with db.transaction():
        current = db.attachments[row.id]
        if current.state != "PENDING_UPLOAD":
            raise ValueError("state changed before publication")
        current.state = "READY"
        current.staged_body = None
        db.outbox.pop(event_id, None)


# Tất cả dữ liệu sau là giả và chỉ tồn tại trong bộ nhớ.
db = MemoryDB()
store = FakeObjectStore()
args = ("tenant-demo", "invoice-demo", "request-demo", b"demo receipt")
attachment_id = reserve_attachment(db, *args)
event_id = f"upload:{attachment_id}"

try:
    process_upload(db, store, event_id, stop_after_put=True)
except RuntimeError:
    pass  # Chỉ bắt lỗi giả lập trong kịch bản minh họa.

assert db.attachments[attachment_id].state == "PENDING_UPLOAD"
assert len(store.objects) == 1
assert event_id in db.outbox

process_upload(db, store, event_id)
process_upload(db, store, event_id)  # Nhận lại công việc không tạo tệp mới.
assert db.attachments[attachment_id].state == "READY"
assert reserve_attachment(db, *args) == attachment_id
assert len(store.objects) == 1
assert event_id not in db.outbox

try:
    reserve_attachment(db, *args[:-1], b"different content")
except ValueError:
    pass
else:
    raise AssertionError("conflicting retry must be rejected")
```

Kết quả cần quan sát là đối tượng đã tồn tại sau điểm dừng giả lập nhưng tài nguyên chưa được công bố. Lần xử lý sau không đổi khóa, không nhân đôi bản ghi và hoàn tất cùng một tài nguyên. Nhánh fingerprint khác bị từ chối trước khi ghi thêm đối tượng.

**Phân tích lựa chọn thiết kế:**

1. **Đặt chỗ và outbox cùng transaction:** Nếu đặt chỗ thất bại, cả tài nguyên và công việc cùng rollback trong mô phỏng; nếu đã commit, lần xử lý sau còn đầu mối để tiếp tục. Đây là lý do không gửi thông điệp độc lập sau commit.
2. **Fingerprint và khóa đối tượng ổn định:** Khóa yêu cầu tìm lại tài nguyên, còn fingerprint quyết định yêu cầu có thực sự giống nhau không. Dùng lại `object_key` khiến retry không sinh thêm tệp; xung đột nội dung bị chặn thay vì ghi đè.
3. **Tách ghi ngoài DB khỏi công bố:** Trạng thái chỉ thành `READY` sau khi đối chiếu kích thước và SHA-256, rồi xóa sự kiện trong cùng transaction hoàn tất. Nhờ đó điểm dừng sau upload không khiến người dùng thấy tài nguyên chưa xác minh.
4. **Nguồn có thể đọc lại nhưng có giới hạn:** `staged_body` cho phép thử lại sau lỗi giả lập, sau đó được giải phóng khi hoàn tất; một triển khai bền vững phải lưu nguồn tương đương ngoài bộ nhớ tiến trình.

**Nhánh ngoại lệ đã có trong sản phẩm:** `stop_after_put=True` để lại một đối tượng cùng trạng thái `PENDING_UPLOAD` và outbox còn chờ; chạy lại hoàn tất mà không tạo bản sao. Nhánh cuối cố dùng lại khóa cho nội dung khác và kiểm tra rằng `ValueError` được phát sinh. Hủy đồng thời chưa được mô phỏng trong mã này: không dùng thành công của chương trình để kết luận đã giải quyết được cạnh tranh upload–xóa.

Khi chuyển sang ứng dụng thật, thay các bảo đảm của mô phỏng bằng cơ chế tương ứng: transaction bền vững, unique constraint, nhận việc đồng thời có kiểm soát, cập nhật có điều kiện theo phiên bản, lưu nguồn bền vững và thao tác kho có ngữ nghĩa đã được kiểm chứng. `setdefault` ở đây chỉ minh họa; không thể thay nguyên xi bằng “kiểm tra rồi tải lên” và coi đó là một thao tác nguyên tử ở kho thật.

## 6. Xóa là một quy trình, không phải một lệnh phụ

Một yêu cầu xóa nên ghi ý định trước:

1. Xác thực người gọi, kiểm tra quyền sở hữu và các tham chiếu nghiệp vụ còn hiệu lực.
2. Trong một transaction, chuyển tài nguyên sang `DELETE_PENDING` và tạo công việc xóa trong outbox.
3. Từ thời điểm commit này, không cấp quyền đọc hoặc tạo tham chiếu mới theo quy ước của ứng dụng.
4. Worker xóa đúng đối tượng hoặc phiên bản đã ghi nhận ngoài transaction DB.
5. Khi đã xác nhận điều kiện hoàn tất, worker ghi `DELETED` và hoàn tất outbox trong cùng transaction.

Nếu xóa đối tượng thành công rồi worker dừng trước bước 5, lần chạy lại phải chấp nhận đối tượng đã vắng mặt. Nhưng lỗi mất quyền truy cập không phải bằng chứng đối tượng đã vắng mặt; không nuốt mọi lỗi bằng `except Exception: mark_deleted()`.

Khi một đối tượng được nhiều bản ghi dùng chung, xóa một liên kết không đồng nghĩa xóa đối tượng. Cần xác định tập tham chiếu còn sống trong DB. Bộ đếm tham chiếu chỉ đáng tin nếu mọi lần tăng, giảm và tạo liên kết đều được cập nhật nhất quán; có thể cần đối soát lại với các liên kết thật.

### Cạnh tranh giữa tải lên và xóa

Kiểm tra `state` trước lệnh tải lên chưa đủ. Có thể xảy ra:

```text
Worker A đọc PENDING_UPLOAD và chuẩn bị tải lên.
Bộ điều phối chấp nhận hủy và worker B dọn đối tượng.
Lời gọi cũ của A hoàn tất, tạo lại nội dung sau lần dọn.
```

Cập nhật có điều kiện trong DB ngăn A công bố lại tệp, nhưng không tự ngăn tác dụng phụ đã gửi tới kho. Một lease của worker hết hạn cũng không làm yêu cầu mạng cũ biến mất. Fencing token chỉ ngăn ghi cũ nếu đích ghi thực sự kiểm tra và thực thi token đó.

Thiết kế cần kết hợp các điều kiện phù hợp:

- Khóa đối tượng và thế hệ công việc không được tái sử dụng; giữ dấu vết hủy/xóa đủ lâu.
- Khi hủy, không phát thêm quyền ghi và không cho worker mới bắt đầu tải lên.
- Nếu dùng quyền ghi tạm thời, xác định thời hạn tối đa của quyền và của yêu cầu đang thực hiện. Không cho rằng thời điểm hết hạn cấp quyền tự chứng minh mọi yêu cầu đã được chấp nhận trước đó đều chấm dứt.
- Chỉ xác nhận nhánh dọn đã ổn định khi có căn cứ rằng người ghi cũ không thể tiếp tục; nếu chưa có căn cứ này, giữ `DELETE_PENDING` và đối soát lại.
- Nếu không thể ngăn hoàn toàn ghi muộn, giữ tombstone và chạy dọn lặp lại để loại bỏ phần phát sinh muộn. Đây là hội tụ cuối cùng, không phải cam kết “không bao giờ xuất hiện lại một byte”.

Khóa theo tài nguyên hoặc phân vùng hàng đợi giúp giảm cạnh tranh, nhưng không thay thế phân tích về tiến trình cũ, timeout, lease hết hạn và lời gọi đã gửi đi.

Nếu kho bật lưu nhiều phiên bản, cần định nghĩa “xóa” là ẩn phiên bản hiện hành hay xóa vật lý tất cả phiên bản thuộc phạm vi được phép. Một dấu xóa không nhất thiết thu hồi dung lượng hay xóa bản cũ. Chính sách lưu giữ bắt buộc cũng có thể khiến việc xóa vật lý bị trì hoãn; phải báo đúng trạng thái thay vì tuyên bố đã xóa hoàn toàn.

## 7. Dọn đối tượng mồ côi bằng đối soát có hàng rào an toàn

Đối tượng mồ côi là nội dung không còn tham chiếu hợp lệ theo mô hình nghiệp vụ. Nó có thể xuất hiện do upload trước commit, tải lên bị hủy, kết quả timeout chưa được phục hồi, luồng cũ không dùng outbox hoặc bản DB được khôi phục về thời điểm trước đó.

Cần phân biệt ba loại lệch:

| Loại lệch | Phản ứng phù hợp |
|---|---|
| Có đối tượng và có bản ghi `PENDING_UPLOAD` | Thử phục hồi, xác minh rồi công bố nếu còn hợp lệ; không coi là mồ côi ngay |
| Có đối tượng, không còn tham chiếu hợp lệ | Đánh giá điều kiện dọn, cách ly ứng viên rồi xóa có kiểm soát |
| Có bản ghi `READY`, không có đối tượng | Cảnh báo toàn vẹn, ngăn trả đường dẫn hỏng và phục hồi theo chính sách; không “sửa” bằng xóa metadata hàng loạt |

### Quy trình hai lượt

**Lượt phát hiện:** liệt kê hoặc đọc inventory trong đúng vùng do ứng dụng quản lý; thu thập khóa, phiên bản, thời điểm và kích thước. Ghép với danh mục DB để tạo danh sách ứng viên. Lượt này mặc định chỉ báo cáo, không xóa.

**Lượt xác nhận và dọn:** sau khoảng chờ, đọc lại trạng thái hiện tại từ nguồn DB có thẩm quyền. Kiểm tra tham chiếu, công việc đang chạy, trạng thái hủy và khả năng còn người ghi. Đánh dấu tombstone hoặc ý định dọn trong transaction trước khi phát công việc xóa. Kiểm tra lại đúng đối tượng/phiên bản tại thời điểm thực hiện. Sau xóa, ghi kết quả để lần chạy lại không gây tác dụng phụ khác.

Một ứng viên chỉ đủ điều kiện khi thỏa **tất cả** ràng buộc liên quan:

- Nằm trong bucket/container và prefix được cấp quyền quản lý cho công việc này.
- Đủ cũ theo chính sách; khoảng chờ bao phủ thời gian tải lên, retry, xử lý nền và độ trễ quan sát cho phép, có biên an toàn.
- Không có tham chiếu sống, không còn ý định tải lên hợp lệ và không đang chờ một bước xác minh có thể phục hồi.
- Không còn khả năng hợp lệ để liên kết mới hoặc người ghi cũ làm thay đổi đối tượng trong khoảng dọn, hoặc đã có cơ chế xử lý ghi muộn rõ ràng.
- Không nằm trong thời hạn giữ dữ liệu, điều tra hoặc khả năng phục hồi bản sao lưu cần bảo vệ.
- Có danh tính đủ cụ thể để không xóa nhầm một phiên bản khác xuất hiện sau lượt phát hiện.

Tuổi đối tượng chỉ là bộ lọc, không phải bằng chứng không còn ai dùng. Đọc replica chậm hoặc inventory cũ rồi thấy “không có tham chiếu” cũng chưa đủ để xóa.

### Khi không tìm thấy cả bản ghi danh mục

Với thiết kế ghi danh mục trước upload và không tái sử dụng khóa, phần lớn đối tượng của ứng dụng phải truy được về một ý định. Đối tượng không có bất kỳ dấu vết DB nào là trường hợp cần thận trọng hơn, không phải trường hợp dễ xóa nhất.

Có thể lưu ứng viên vào một danh mục cách ly, giữ một thời hạn và yêu cầu kiểm tra nguồn gốc trước khi xóa. Nếu không chứng minh được khóa đó không thể được một tác vụ hợp lệ sử dụng trong tương lai, chưa được tự động xóa. Đặc biệt sau khôi phục DB, không chạy ngay lệnh “xóa mọi thứ không có trong DB”: những đối tượng đó có thể là dữ liệu cần khôi phục.

Mã giả của quyết định dọn có thể viết như sau:

```text
với mỗi ứng viên thuộc phạm vi được phép:
    nếu DB hiện không thể đọc tin cậy:
        hoãn, không xóa
    đọc lại danh mục và tham chiếu hiện tại
    nếu còn tham chiếu hoặc có thể phục hồi upload:
        bỏ ứng viên khỏi hàng chờ dọn
    nếu tuổi chưa đủ hoặc chưa kết thúc khả năng ghi muộn:
        hoãn đến lượt sau
    nếu không có bằng chứng sở hữu và vòng đời hợp lệ:
        cách ly để kiểm tra, không suy đoán quyền xóa
    trong transaction:
        xác nhận lại điều kiện gắn với thế hệ hiện tại
        chặn liên kết mới, ghi tombstone và công việc dọn
    worker xóa đúng đích được ghi trong công việc
    ghi kết quả; nếu kết quả chưa biết thì đối soát lại
```

Mã giả này đòi hỏi mọi luồng tạo tham chiếu cũng tôn trọng tombstone và ràng buộc giao dịch. Chỉ thêm cờ `deleting` vào bảng mà luồng ghi không kiểm tra sẽ không loại bỏ cạnh tranh “vừa kiểm tra xong đã có người liên kết”.

Các phần tải lên nhiều phần chưa hoàn tất có thể không xuất hiện như đối tượng thông thường. Nếu ứng dụng dùng chúng, cần quy trình hết hạn riêng trong đúng phạm vi được quản lý. Chính sách vòng đời có thể hỗ trợ dọn vùng staging, nhưng không được áp dụng tuổi đơn thuần lên vùng tệp đã công bố mà bỏ qua tham chiếu DB.

## 8. Retry, quan sát và kiểm thử các điểm dừng

### Phân loại lỗi trước khi thử lại

- Timeout, lỗi kết nối hoặc lỗi tạm thời: thử lại có giới hạn, backoff và jitter; kiểm tra kết quả chưa biết trước khi tạo tác dụng phụ mới.
- Thiếu quyền, sai cấu hình hoặc thông tin xác thực không hợp lệ: báo lỗi vận hành; retry dồn dập không sửa được nguyên nhân.
- Nội dung không khớp checksum, fingerprint xung đột hoặc trạng thái không cho phép: không retry mù quáng và không công bố tài nguyên.
- Nguồn staging mất: không thể tải lại chỉ bằng metadata; cần phục hồi nguồn hoặc chuyển sang nhánh thất bại có thể xử lý.

Các bộ xử lý web chỉ điều phối các bước ngắn. Không giữ transaction hoặc kết nối DB trong suốt một upload dài. Với ASGI, tránh chặn vòng lặp sự kiện bằng SDK đồng bộ hoặc băm tệp lớn ngay trên luồng xử lý; chọn cơ chế I/O và worker phù hợp. Dù dùng WSGI hay ASGI, tác vụ trong bộ nhớ tiến trình web không thay thế hàng công việc bền vững.

### Những điểm nên đo

- Số và tuổi lớn nhất của bản ghi `PENDING_UPLOAD`, `DELETE_PENDING`.
- Số công việc chờ, số lần thử và thời gian từ tiếp nhận đến `READY`.
- Số xung đột idempotency, số lỗi toàn vẹn và số bản ghi `READY` thiếu nội dung.
- Số ứng viên dọn, tổng dung lượng dự kiến, số bị giữ lại và số thực sự đã dọn.
- Số lần kết quả kho lưu trữ chưa xác định, số công việc cần xử lý thủ công.

Log nên có ID tài nguyên, ID công việc và thế hệ xử lý. Không log nội dung tệp, token truy cập hoặc URL có quyền tạm thời. Khóa đối tượng có thể chứa dữ liệu nhạy cảm, nên cũng cần cân nhắc che hoặc băm khi ghi log.

### Ma trận kiểm thử lỗi

| Điểm chèn lỗi bằng mock | Điều phải giữ |
|---|---|
| Trước commit đặt chỗ | Không có tài nguyên hay công việc được cam kết một phần |
| Sau commit đặt chỗ, trước tải lên | Có đủ nguồn và công việc để chạy tiếp; chưa được đọc tệp |
| Kho đã nhận tệp nhưng client nhận timeout | Retry xác minh đúng khóa, không tạo bản ghi hoặc khóa mới |
| Sau tải lên, trước commit `READY` | Vẫn phục hồi được bằng chính tài nguyên cũ |
| Sau commit `READY`, trước xác nhận thông điệp | Xử lý lặp không tạo hiệu ứng nghiệp vụ thứ hai |
| Hai yêu cầu cùng khóa idempotency | Unique constraint chọn một tài nguyên; fingerprint khác bị từ chối |
| Upload cũ hoàn tất sau yêu cầu hủy | Không chuyển lại `READY`; phần ghi muộn được ngăn hoặc dọn theo chính sách |
| Xóa thành công nhưng chưa ghi `DELETED` | Lặp lại việc xóa vẫn an toàn trên đúng đích |
| GC gặp DB lỗi hoặc thiếu dữ liệu đối chiếu | Hoãn xóa, không coi thiếu bằng chứng là bằng chứng mồ côi |
| Ứng viên GC có tham chiếu mới trước lượt xác nhận | Hủy dọn, không xóa nội dung đang được dùng |

Unit test với mock giúp kiểm tra quyết định và trạng thái. Nó không chứng minh được mức cô lập DB, ngữ nghĩa ghi có điều kiện hoặc phiên bản của kho thật. Các bảo đảm đó cần được kiểm tra riêng trong một môi trường kiểm thử được cấp quyền, với dữ liệu dùng riêng và cơ chế dọn phù hợp; không thử nghiệm bằng cách gây lỗi trên dữ liệu người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi upload bên trong transaction rồi trông chờ rollback xóa cả tệp | Transaction chỉ bảo vệ DB; vừa giữ khóa lâu vừa có thể để lại đối tượng | Commit ý định và outbox trước; upload ngoài transaction; xác minh rồi commit `READY` trong transaction ngắn khác |
| Mỗi lần retry tạo UUID và `object_key` mới | Mất định danh ổn định, sinh nhiều bản ghi hoặc tệp cho cùng yêu cầu | Unique constraint theo phạm vi idempotency; so fingerprint rồi dùng lại tài nguyên và khóa đã đặt chỗ |
| Coi mọi lỗi đọc/xóa là “không tồn tại” và ghi `DELETED` | Lỗi quyền hoặc kết nối bị che, có thể tuyên bố xóa khi dữ liệu vẫn còn | Chỉ chấp nhận kết quả không tồn tại đã được phân loại đúng trên đích được phép; lỗi chưa rõ giữ `DELETE_PENDING` và đối soát |
| Worker cũ ghi `READY` vô điều kiện sau khi tài nguyên bị hủy | Kết quả cũ ghi đè quyết định mới; có thể công bố lại tệp đã thu hồi | Cập nhật theo trạng thái và thế hệ dự kiến; kết quả không khớp không được công bố, đồng thời xử lý phần ghi muộn bằng nhánh dọn |
| GC xóa mọi khóa cũ không thấy trong inventory hoặc replica | Tuổi và ảnh chụp cũ không chứng minh hết tham chiếu; dễ xóa tệp đang dùng | Phát hiện chỉ tạo ứng viên; trước xóa đọc lại DB có thẩm quyền, chặn tham chiếu mới, kiểm tra người ghi và đúng phiên bản |
| Dùng `ETag` hoặc checksum client tự khai làm bằng chứng toàn vẹn | Không phải mọi ETag là SHA-256; metadata có thể không phản ánh bytes thực | Đối chiếu kích thước và checksum được tính từ dữ liệu thực hoặc được cơ chế kho xác minh; sai thì không chuyển `READY` |

## Bài thực hành

Mọi dữ liệu dưới đây là fixture giả, trong bộ nhớ hoặc bảng quyết định; không truy cập và không xóa đối tượng thật. Mỗi bài độc lập với các bài còn lại.

1. **Đọc trạng thái cơ bản.** Có ba tài nguyên riêng biệt: A đang `PENDING_UPLOAD`, có nguồn staging và outbox nhưng chưa có đối tượng; B đang `PENDING_UPLOAD`, có outbox và đối tượng đúng checksum; C đang `READY`, đối tượng đã xác minh và không còn outbox. Không tài nguyên nào bị hủy; người gọi đã được cấp quyền trên cả ba. Lập bảng cho A/B/C gồm bước xử lý tiếp theo, có được cấp quyền tải xuống ngay không, và trạng thái sau khi bước tiếp theo thành công.
2. **Phạm vi idempotency và xung đột.** Bắt đầu từ DB giả rỗng, chưa chạy worker. Lần lượt gọi đặt chỗ với `(tenant-A, invoice-A, key-1, b"receipt-01")`, gửi lại bộ dữ kiện đó, đổi riêng hóa đơn thành `invoice-B` nhưng giữ tenant/khóa/nội dung, rồi gọi `(tenant-B, invoice-A, key-1, b"receipt-01")`. Giả định quyền tương ứng đã được kiểm tra độc lập cho từng lần gọi. Nêu kết quả từng lần, số tài nguyên và số sự kiện outbox cuối cùng; giải thích vì sao khóa không thay thế kiểm tra quyền.
3. **Timeout kết hợp hủy.** Trong một fixture, sự kiện `upload-7` thuộc thế hệ 2 đã ghi đối tượng nhưng nhận timeout. Trước lần hoàn tất tiếp theo, transaction hủy đã tăng thế hệ lên 3, đưa tài nguyên vào `DELETE_PENDING` và ghi công việc dọn. Lời gọi ghi cũ có thể còn đang thực hiện, chưa có bằng chứng đã chấm dứt. Viết hai tiêu chí Given–When–Then: một tiêu chí chặn công bố bởi worker thế hệ 2 và một tiêu chí quyết định khi nào được ghi `DELETED`. Ghi rõ vì sao chỉ kiểm tra checksum hoặc lease hết hạn chưa đủ.
4. **Thiết kế quyết định GC.** Chính sách giả dùng tuổi tối thiểu 24 giờ và chờ ít nhất 6 giờ giữa phát hiện với xác nhận; đây chỉ là dữ kiện bài tập, không phải cấu hình dùng thật. Các khóa đều thuộc prefix được phép, danh tính phiên bản đã xác định và không bị giữ theo chính sách lưu trữ. Với những hàng không ghi khác, DB hiện tại đọc được, không còn người ghi, không có tham chiếu/ý định upload và đã chờ 8 giờ. Xét bảng dưới, xuất quyết định `dọn`, `giữ`, `hoãn` hoặc `phục hồi` kèm lý do từng hàng; sau đó mô tả transaction cần có trước khi phát lệnh dọn.

| Khóa giả | Tuổi | Dữ kiện tại lượt xác nhận |
|---|---|---|
| K1 | 72 giờ | Đã xác minh nguồn gốc; không có tham chiếu hay tác vụ hợp lệ |
| K2 | 72 giờ | Còn một tham chiếu sống |
| K3 | 2 giờ | Mới phát hiện, chưa hết thời gian chờ; không có tham chiếu hay tác vụ hợp lệ |
| K4 | 72 giờ | Không đọc được DB có thẩm quyền |
| K5 | 72 giờ | Lượt phát hiện không có tham chiếu, nay có một tham chiếu mới |
| K6 | 72 giờ | Có `PENDING_UPLOAD` còn hợp lệ, đủ nguồn để tiếp tục |

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **A:** chưa cho tải xuống; worker ghi nội dung, xác minh rồi commit `READY`. **B:** chưa cho tải xuống; xác minh lại đúng khóa/nội dung và trạng thái cho phép, sau đó commit `READY` cùng việc hoàn tất outbox; không cần khóa mới. **C:** cho tải xuống sau kiểm tra quyền ở lần đọc hiện tại; giữ `READY`, không tạo thêm upload. Có bytes trong kho không tự tạo quyền đọc khi DB vẫn ở trạng thái chờ.
2. Lần đầu tạo tài nguyên R1 và một sự kiện; lần hai trả lại R1; lần ba bị từ chối do fingerprint chứa `parent_id` đã đổi; lần bốn tạo R2 vì tenant khác tạo phạm vi khóa khác. Cuối cùng có **2 tài nguyên, 2 sự kiện outbox**; lần xung đột không thêm gì. Dù đoán được `key-1`, người gọi vẫn phải được xác thực tenant và quyền trên hóa đơn, kể cả khi trả lại tài nguyên cũ.
3. **Tiêu chí công bố:** Given sự kiện thế hệ 2 nhưng DB đã là thế hệ 3/`DELETE_PENDING`, When worker xác minh được nội dung và thử cập nhật, Then cập nhật có điều kiện không khớp, không ghi `READY`, không cấp quyền đọc và vẫn giữ công việc dọn. **Tiêu chí hoàn tất xóa:** Given chưa có bằng chứng người ghi cũ chấm dứt, When một lần xóa trả thành công hoặc đối tượng tạm vắng mặt, Then vẫn chưa ghi `DELETED`; tiếp tục chờ/đối soát theo chính sách. Chỉ hoàn tất khi đúng đích đã vắng mặt và điều kiện kết thúc ghi muộn đã được chứng minh. Checksum chứng minh nội dung chứ không chứng minh quyền công bố; lease hết hạn không hủy một yêu cầu mạng đã được gửi.
4. **K1: dọn** sau hàng rào giao dịch, vì đủ mọi điều kiện giả định. **K2: giữ** vì còn tham chiếu. **K3: hoãn** vì chưa đủ tuổi, dù các điều kiện khác có đạt. **K4: hoãn** vì không thể xác minh hiện trạng an toàn. **K5: giữ** vì tham chiếu hiện tại có thẩm quyền hơn ảnh chụp cũ. **K6: phục hồi** vì upload còn hợp lệ, không phải mồ côi. Với K1, transaction xác nhận lại thế hệ/tham chiếu, khóa hoặc đặt tombstone mà mọi luồng gắn liên kết đều tôn trọng, rồi ghi công việc dọn chứa đúng khóa/phiên bản. Worker chỉ xóa trong phạm vi được phép, ghi nhận kết quả và không suy diễn timeout thành đã xóa.

</details>

## Câu hỏi tự kiểm tra

Giả sử ứng dụng đã ghi một bản ghi `PENDING_UPLOAD`, khóa đối tượng cố định và công việc outbox. Nguồn dữ liệu vẫn còn trong staging bền vững. Kho nhận nội dung thành công nhưng worker dừng trước khi đổi trạng thái. Người dùng gửi lại cùng khóa idempotency, cùng nội dung.

Hãy giải thích:

1. Vì sao không tạo bản ghi hoặc khóa đối tượng mới?
2. Worker tiếp theo phải xác minh gì trước khi chuyển `READY`?
3. Vì sao công việc dọn không được xóa ngay đối tượng này?
4. Nếu cùng khóa idempotency nhưng đổi hóa đơn đích, phản hồi nghiệp vụ nên là gì?
5. Nếu yêu cầu xóa đến trong lúc một lời gọi upload cũ chưa kết thúc, chỉ cập nhật có điều kiện trong DB đã đủ để xóa vật lý ổn định chưa?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Phạm vi idempotency tìm lại đúng bản ghi; fingerprint trùng xác nhận đây là việc gửi lại cùng yêu cầu.
2. Kiểm tra đúng khóa/thế hệ, nội dung và kích thước phù hợp; bản ghi vẫn cho phép công bố; hoàn tất metadata và công việc trong một transaction.
3. Đối tượng vẫn có ý định hợp lệ và có thể phục hồi. Nó chưa phải nội dung vô chủ cần xóa.
4. Từ chối vì fingerprint khác. Người dùng phải gửi một yêu cầu mới với khóa mới nếu thực sự muốn tạo tài nguyên khác và có quyền trên hóa đơn mới.
5. Chưa đủ. Điều kiện DB bảo vệ việc công bố nhưng không hủy tác dụng phụ đã gửi tới kho; cần kiểm soát người ghi, giữ tombstone và đối soát/dọn lại theo điều kiện kết thúc đã định.

</details>

## Checklist trước khi xuất bản

- [ ] DB thực thi phạm vi duy nhất của idempotency; cùng khóa nhưng khác fingerprint bị từ chối mà không tạo thêm tài nguyên.
- [ ] Transaction tiếp nhận commit hoặc rollback cả ý định lẫn outbox; kiểm thử điểm dừng không để lại một nửa trong DB.
- [ ] Nguồn staging đọc lại được trong cửa sổ retry; hết hạn hoặc mất nguồn có nhánh xử lý rõ ràng.
- [ ] Retry dùng đúng khóa/thế hệ đã cấp, phân loại kết quả chưa biết trước khi ghi lại và không ghi đè nội dung khác.
- [ ] Chỉ công bố sau xác minh kích thước/checksum, cập nhật có điều kiện vẫn khớp và hoàn tất outbox cùng transaction.
- [ ] Mọi lần trả trạng thái hoặc cấp quyền đọc đều kiểm tra tenant/quyền hiện tại; chỉ `READY` được cấp quyền đọc mới.
- [ ] Nhận lại công việc upload/xóa không tạo hiệu ứng nghiệp vụ thứ hai; lỗi thiếu quyền không bị coi là không tồn tại.
- [ ] Nhánh hủy giữ dấu vết và xử lý ghi muộn; chỉ ghi `DELETED` theo điều kiện kết thúc đã định, không chỉ vì lease hết hạn.
- [ ] GC chạy báo cáo trước, đọc lại DB có thẩm quyền và chặn tham chiếu mới; tôn trọng quyền quản lý, tuổi, thời hạn lưu giữ và đúng phiên bản.
- [ ] Kiểm thử mock bao phủ timeout sau ghi, dừng trước commit, xung đột khóa, hủy đồng thời và DB không sẵn sàng; theo dõi tuổi công việc mà không log bí mật.

## Ghi nhớ

Điểm cốt lõi là không cố làm cho hai hệ thống giả vờ có cùng một transaction. Hãy ghi ý định bền vững, công bố theo trạng thái đã xác minh, giữ định danh ổn định khi retry và coi dọn dẹp là một quy trình có kiểm tra, có quyền hạn và có khả năng tiếp tục sau lỗi.

## Tài liệu tham khảo

1. [PostgreSQL Documentation](https://www.postgresql.org/docs/) — Tra các mục *Transactions*, *Constraints* và *Transaction Isolation* để kiểm chứng tính nguyên tử của DB, unique constraint và các giới hạn khi cập nhật đồng thời; không suy ra rằng transaction DB bao trùm kho đối tượng.
2. [AWS Documentation](https://docs.aws.amazon.com/) — Trong tài liệu *Amazon S3 User Guide*, tra checksum, conditional requests, versioning và lifecycle; trong *Prescriptive Guidance*, tra mẫu *Transactional outbox*. Dùng để đối chiếu ngữ nghĩa từng thao tác thay vì giả định ETag là checksum hoặc dấu xóa là xóa vật lý mọi phiên bản.
3. [Python Documentation](https://docs.python.org/3/) — Tra `contextlib.contextmanager`, `copy.deepcopy` và `hashlib` để đọc mô phỏng transaction/rollback và tính SHA-256 trong sản phẩm mẫu; các tiện ích này không tạo độ bền hay khóa liên tiến trình cho DB giả.
