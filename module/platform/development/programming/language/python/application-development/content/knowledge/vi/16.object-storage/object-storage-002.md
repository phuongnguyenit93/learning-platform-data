# Ánh xạ khóa đối tượng với bản ghi ứng dụng và kiểm tra metadata, quyền sở hữu, dung lượng, loại tệp cùng checksum

> **Trọng tâm bài học:** Ánh xạ bản ghi ứng dụng tới đúng khóa và phiên bản object, rồi kiểm chứng quyền, metadata, dung lượng, loại tệp cùng checksum trước khi công bố. **Nguyên tắc cốt lõi:** Quyền đến từ chính sách ứng dụng, còn kết quả kiểm chứng chỉ có giá trị với đúng phiên bản byte đã đọc; không thuộc tính đơn lẻ nào thay thế toàn bộ chuỗi kiểm tra.

## Mục tiêu học tập

- Phân biệt `attachment_id`, `object_key`, tên tệp hiển thị và định danh phiên bản trong hợp đồng API.
- Thiết kế bản ghi và chuyển trạng thái chỉ cho phép phục vụ phiên bản đã được kiểm chứng.
- Kiểm tra độc lập quyền sở hữu, metadata, dung lượng, loại nội dung và SHA-256 bằng fixture vô hại.
- Tính toán và đặt chỗ quota nguyên tử, đồng thời xử lý retry mà không cộng hoặc giải phóng dung lượng hai lần.
- Xác định kết quả mong đợi cho các trường hợp sai metadata, stream thiếu byte và lỗi lưu kết quả.

Một ứng dụng Python thường lưu thông tin nghiệp vụ trong cơ sở dữ liệu nhưng lưu nội dung tệp trong object storage. Ví dụ, dịch vụ web nhận báo cáo đính kèm, ghi người sở hữu và trạng thái vào PostgreSQL, còn nội dung báo cáo nằm trong một bucket riêng tư. Hai hệ thống này không tự bảo đảm rằng bản ghi đang trỏ tới đúng tệp, tệp thuộc đúng người hay nội dung đã được kiểm tra.

Bài này xây dựng một thiết kế phòng vệ cho luồng đó. Mục tiêu không chỉ là tải lên thành công mà là xác định được: **ai được dùng tệp nào, phiên bản byte nào đã được kiểm tra, bằng chính sách nào và khi nào tệp được phép phục vụ**. Ví dụ Python dùng kho giả lập và dữ liệu văn bản vô hại; các thao tác cơ sở dữ liệu, ký URL và gọi dịch vụ lưu trữ được mô tả như các hợp đồng cần triển khai bằng adapter riêng.

## 1. Tách định danh nghiệp vụ khỏi địa chỉ lưu trữ

### Bản ghi là nguồn quyết định quyền truy cập

Nên phân biệt ba loại định danh:

| Giá trị | Vai trò | Nơi sinh và mức độ tin cậy |
| --- | --- | --- |
| `attachment_id` | Định danh tệp trong API và quan hệ nghiệp vụ | Máy chủ sinh; vẫn phải kiểm tra quyền khi sử dụng |
| `object_key` | Khóa để adapter tìm nội dung trong storage | Máy chủ sinh và lưu; không nhận làm địa chỉ đích tùy ý từ client |
| `original_filename` | Tên để hiển thị hoặc gợi ý tên tải về | Client cung cấp; chỉ là dữ liệu trình bày |

API nhận `attachment_id`, tìm bản ghi có quyền truy cập, rồi dùng khóa trong bản ghi để gọi storage. Không thiết kế API tải về chỉ nhận một `object_key` rồi coi việc biết khóa là đủ quyền. Khóa ngẫu nhiên làm giảm khả năng va chạm và lộ thông tin, nhưng không thay thế xác thực, phân quyền hay bucket riêng tư.

Một địa chỉ lưu trữ đầy đủ có thể gồm:

```text
(storage_backend, bucket, object_key, object_version)
```

`object_version` là định danh phiên bản hoặc generation do nhà cung cấp trả về, không phải số phiên bản tùy ý do client gửi. Các dịch vụ có cơ chế phiên bản khác nhau; adapter phải nói rõ có thể đọc, thống kê và xóa chính xác một phiên bản hay không.

Với backend không có versioning, cần chính sách ghi một lần vào khóa duy nhất, ngăn ghi đè bởi mọi đường ghi trong ứng dụng và cấu hình storage tương ứng. Nếu không bảo đảm được tính bất biến, không được tuyên bố rằng một lần kiểm tra trước đây còn áp dụng cho nội dung tải về sau này.

Ví dụ sinh khóa mới:

```python
from uuid import uuid4

attachment_id = uuid4()
object_key = f"attachments/{attachment_id.hex}/{uuid4().hex}"
```

Không ghép đường dẫn từ tên tệp gốc, email hay tiêu đề tài liệu. Dấu `/` chỉ là một phần của khóa theo quy ước ứng dụng, không tạo ra quyền sở hữu hay một thư mục được phân quyền tự động. Lưu và dùng lại chính xác khóa đã sinh; không tự đổi chữ hoa, giải mã URL hoặc chuẩn hóa khóa ở các lớp khác nhau.

### Quan hệ với bản ghi nghiệp vụ

Nếu một tệp đính kèm vào báo cáo, quyền đọc báo cáo và quyền đọc tệp phải nhất quán. Trước khi tạo liên kết `report_id → attachment_id`, kiểm tra cả hai đối tượng thuộc đúng tenant và người dùng có quyền thực hiện thao tác. Một tệp không tự trở thành hợp lệ chỉ vì client đưa ID của nó vào biểu mẫu.

Trong ví dụ dưới đây, tệp là riêng tư cho một người trong một tenant. Ứng dụng chia sẻ theo nhóm cần thay hàm chính sách bằng kiểm tra thành viên, vai trò và quyền trên bản ghi cha; không được bỏ kiểm tra tenant.

## 2. Mô hình dữ liệu và các bất biến cần giữ

Một lược đồ quan hệ tối giản có thể gồm:

```sql
CREATE TABLE attachment (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    storage_backend TEXT NOT NULL,
    bucket TEXT NOT NULL,
    object_key TEXT NOT NULL,
    object_version TEXT,
    original_filename TEXT NOT NULL,
    declared_content_type TEXT NOT NULL,
    declared_size BIGINT NOT NULL CHECK (declared_size > 0),
    expected_sha256 CHAR(64) NOT NULL,
    measured_size BIGINT,
    verified_content_type TEXT,
    verified_sha256 CHAR(64),
    state TEXT NOT NULL CHECK (
        state IN ('PENDING', 'VERIFYING', 'READY', 'REJECTED',
                  'DELETING', 'DELETED')
    ),
    policy_version TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_at TIMESTAMPTZ,
    UNIQUE (storage_backend, bucket, object_key),
    CHECK (measured_size IS NULL OR measured_size > 0),
    CHECK (
        state <> 'READY' OR (
            object_version IS NOT NULL
            AND measured_size IS NOT NULL
            AND verified_content_type IS NOT NULL
            AND verified_sha256 IS NOT NULL
            AND verified_at IS NOT NULL
        )
    )
);
```

Lược đồ trên chọn backend có định danh phiên bản bất biến; vì vậy `READY` bắt buộc có `object_version`. Nếu dùng backend ghi một lần không có versioning, phải thiết kế biểu diễn định danh bất biến tương ứng và sửa ràng buộc cho đúng, không điền một chuỗi phiên bản giả.

Các ràng buộc liên quan tenant và chủ sở hữu còn cần khóa ngoại phù hợp với mô hình tài khoản. Với hệ thống nhiều tenant, khóa ngoại ghép có thể bảo đảm liên kết bản ghi cha và tệp không vượt tenant. Cột `CHAR(64)` cũng không tự kiểm chứng một SHA-256 hợp lệ; lớp ứng dụng phải kiểm tra đúng 64 ký tự thập lục phân và chuẩn hóa theo một quy ước duy nhất.

Giữ riêng dữ liệu khai báo và dữ liệu đã xác minh:

- `declared_size` là số byte client dự kiến tải lên; `measured_size` là số byte được kiểm chứng.
- `declared_content_type` là yêu cầu ban đầu; `verified_content_type` là loại mà chính sách nội dung đã chấp nhận.
- `expected_sha256` mô tả nội dung client dự định gửi; `verified_sha256` là giá trị tính từ đúng phiên bản đã đọc.
- `owner_id`, `tenant_id`, `bucket`, `object_key` và giới hạn chính sách do máy chủ quyết định, không sao chép trực tiếp từ metadata trên object.

Các bất biến quan trọng:

1. Một bản ghi ánh xạ tới một khóa do máy chủ quản lý; chỉ phiên bản được ghi nhận mới được phục vụ.
2. Mọi thao tác tạo, hoàn tất, tải về, liên kết và xóa đều áp dụng phân quyền nghiệp vụ.
3. Chỉ `READY` mới được tải về thông qua API nghiệp vụ.
4. Chuyển sang `READY` chỉ xảy ra sau khi kiểm tra hoàn tất và kết quả được lưu bền vững.
5. Dung lượng thực tế và dung lượng đang đặt chỗ không vượt hạn mức khi nhiều yêu cầu chạy đồng thời.

## 3. Luồng tải lên và hoàn tất có kiểm soát

```mermaid
flowchart TD
    A["Xác thực và kiểm tra quyền nghiệp vụ"] --> B["Đặt chỗ quota và tạo PENDING"]
    B --> C["Nhận tín hiệu hoàn tất"]
    C --> D["Ghim phiên bản và nhận lease VERIFYING"]
    D --> E["Kiểm tra metadata, size, nội dung và checksum"]
    B -->|Hết hạn| R["REJECTED và hoàn trả đặt chỗ đúng một lần"]
    E -->|Không đạt chính sách| R
    E -->|Lỗi tạm thời| T["Giữ chưa công bố và retry có giới hạn"]
    T --> D
    E -->|Đạt| F["Giao dịch lưu kết quả, chốt quota và READY"]
    F --> G["Kiểm tra quyền trước khi cấp tải về đúng phiên bản"]
    F -->|Yêu cầu xóa hợp lệ| H["DELETING"]
    H -->|Xác nhận xóa| I["DELETED và cập nhật quota theo chính sách"]
```

Lỗi tạm thời như timeout storage không đồng nghĩa với nội dung không hợp lệ. Tác vụ đang `VERIFYING` có thể được thử lại bằng lease có hạn dùng, mã tác vụ và số lần thử. Chỉ một tác vụ có quyền chốt kết quả tại một thời điểm. Khi lease hết hạn, tác vụ khác có thể tiếp quản theo quy tắc rõ ràng; không để tác vụ cũ ghi đè kết quả của lượt mới.

### Bước A: tạo bản ghi và giữ chỗ

Client gửi tên hiển thị, dung lượng, loại dự kiến và checksum của nội dung. Máy chủ:

1. Xác thực phiên đăng nhập, xác định tenant và chủ sở hữu từ ngữ cảnh đã kiểm chứng.
2. Kiểm tra quyền đối với bản ghi nghiệp vụ đích, nếu có.
3. Kiểm tra định dạng đầu vào, danh sách loại cho phép và giới hạn kích thước.
4. Trong một giao dịch, giữ chỗ quota và tạo bản ghi `PENDING` với khóa mới.
5. Trả `attachment_id` cùng cách tải lên phù hợp.

Với tải lên qua Python API, đọc stream theo từng khối và dừng khi vượt giới hạn; không chỉ dựa vào `Content-Length`. Với tải trực tiếp lên storage, quyền hoặc URL tạm thời phải giới hạn vào đúng thao tác, đúng khóa và thời hạn ngắn. Áp dụng điều kiện dung lượng, header và checksum nếu giao thức cụ thể hỗ trợ. Không mặc định rằng mọi kiểu URL ký sẵn đều cưỡng chế được một khoảng dung lượng tùy ý.

Chữ ký có thời hạn không luôn có nghĩa là chỉ dùng một lần. Nếu lượt tải lên có thể tạo thêm phiên bản tại cùng khóa trong thời gian còn hiệu lực, ứng dụng chỉ được chấp nhận phiên bản đã chốt; đồng thời phải có cơ chế giới hạn và dọn các phiên bản không được dùng. Không chuyển một khóa có thể bị ghi đè thành nguồn tải về ổn định chỉ bằng cách hết hạn URL.

### Bước B: nhận tín hiệu hoàn tất

Lời gọi “tải xong” từ client hoặc một sự kiện storage chỉ là tín hiệu để kiểm tra. Nó không tự chứng minh quyền sở hữu hay trạng thái hợp lệ. Máy chủ tìm bản ghi bằng `attachment_id`, kiểm tra quyền, trạng thái và hạn dùng. Khóa đích luôn lấy từ bản ghi. Nếu tín hiệu có version hoặc key, phải đối chiếu với đích đã cấp; không dùng nó để chuyển bản ghi sang một object khác.

Sau đó lấy thông tin từ storage bằng danh tính dịch vụ, xác định và ghim một phiên bản cụ thể. Các lần kiểm tra sau đều đọc phiên bản đó. Nếu có nhiều phiên bản từ cùng lượt tải, chính sách cần xác định phiên bản nào được chấp nhận và từ chối thay đổi sau khi chốt; không liên tục chọn “bản mới nhất”.

### Bước C: kiểm tra rồi công bố

Tác vụ kiểm tra ghim phiên bản, kiểm tra độ dài, metadata, nội dung và checksum. Nếu ứng dụng cần quét nội dung hoặc phân tích tài liệu, chạy trong môi trường giới hạn tài nguyên và giữ tệp chưa công bố cho tới khi hoàn tất. Kết quả được ghi bằng cập nhật có điều kiện, ví dụ `WHERE state = 'VERIFYING' AND verification_job_id = :job_id AND object_version = :version AND lease_expires_at > CURRENT_TIMESTAMP` trong mô hình triển khai có thêm cột mã tác vụ và hạn lease.

Trong giao dịch chốt kết quả, chuyển phần dung lượng đặt chỗ sang dung lượng sử dụng và đặt `READY`. Chỉ trả trạng thái hoàn tất cho client khi giao dịch thành công. Tải lên thành công trong storage nhưng chưa kiểm tra xong nên trả trạng thái đang xử lý, không trả một liên kết tải về công khai.

## 4. Kiểm tra từng thuộc tính đúng với nguồn tin cậy

### Metadata và quyền sở hữu

Metadata tùy biến như `attachment-id` giúp đối soát sai lệch vận hành nhưng thường do bên tải lên cung cấp được. Ngay cả khi giá trị khớp, nó cũng không chứng minh người gọi được đọc object.

| Câu hỏi | Nguồn dùng để quyết định |
| --- | --- |
| Người gọi là ai? | Cơ chế xác thực của ứng dụng |
| Người gọi được làm gì với tệp? | Chính sách quyền và quan hệ trong cơ sở dữ liệu |
| Tệp dự kiến nằm ở đâu? | Backend, bucket, key do máy chủ đã lưu |
| Storage đang trả về bao nhiêu byte? | Thông tin và stream của đúng phiên bản |
| Metadata có đúng quy ước của lượt tải không? | So sánh metadata nhận được với giá trị máy chủ đã cấp |
| Nội dung có đạt loại cho phép không? | Bộ kiểm tra nội dung theo chính sách của ứng dụng |

Không dùng một metadata tên `owner-id` làm nguồn cập nhật `owner_id`. Metadata khác kỳ vọng nên dẫn đến trạng thái chờ điều tra hoặc từ chối theo chính sách, không âm thầm “sửa” chủ sở hữu để cho khớp. Tên header metadata có thể được SDK chuẩn hóa; xử lý quy ước đó trong adapter, không biến đổi các định danh nghiệp vụ một cách mơ hồ.

### Dung lượng: một tệp và tổng hạn mức

Phải có ít nhất hai giới hạn độc lập:

- **Giới hạn mỗi tệp:** ví dụ 5 MiB, tức `5 × 1024 × 1024 = 5.242.880` byte.
- **Quota tài khoản hoặc tenant:** tổng byte đang sử dụng cộng byte đang giữ chỗ.

Giả sử quota là 20 MiB, đã dùng 12 MiB và đang giữ chỗ 4 MiB. Yêu cầu mới 5 MiB không được nhận vì tổng sẽ là 21 MiB. Kiểm tra quota ở ngoài giao dịch rồi mới cộng sẽ không an toàn trước các yêu cầu hợp lệ chạy song song. Có thể dùng khóa hàng hoặc cập nhật nguyên tử có điều kiện:

```sql
UPDATE storage_quota
SET reserved_bytes = reserved_bytes + :requested_bytes
WHERE tenant_id = :tenant_id
  AND used_bytes + reserved_bytes + :requested_bytes <= limit_bytes;
```

Chỉ tạo lượt tải khi cập nhật tác động đúng một hàng. Tạo bản ghi đính kèm và đặt chỗ phải nằm trong cùng giao dịch. Khi hoàn tất, từ chối hoặc hết hạn, điều chỉnh quota đúng một lần dựa vào chuyển trạng thái có điều kiện. Không để một retry giải phóng cùng khoản đặt chỗ hai lần.

Nếu chính sách yêu cầu dung lượng thực tế bằng khai báo, bất kỳ sai lệch nào đều bị từ chối. Nếu chính sách cho phép khác biệt, phải tính lại phần chênh lệch và kiểm tra quota một cách nguyên tử trước khi đặt `READY`. Khi xóa, chỉ giải phóng dung lượng sử dụng tại mốc đã được định nghĩa rõ, thường sau xác nhận xóa theo chính sách lưu giữ. Storage có phiên bản hoặc bản sao giữ lại có thể vẫn phát sinh chi phí dù tệp không còn hiển thị trong ứng dụng.

### Loại tệp: khai báo không phải xác minh

Phần mở rộng và `Content-Type` hữu ích cho trải nghiệm người dùng nhưng không đủ để kết luận nội dung. Nên có danh sách loại được phép, giới hạn riêng cho từng loại và bộ kiểm tra tương ứng:

- Văn bản: giải mã theo encoding được cho phép, giới hạn độ dài, kiểm tra cấu trúc theo mục đích sử dụng.
- Ảnh: dùng thư viện phù hợp để giải mã, giới hạn kích thước ảnh và tài nguyên xử lý; có thể tạo bản dẫn xuất do máy chủ kiểm soát.
- Tài liệu: dùng bộ phân tích phù hợp với giới hạn CPU, bộ nhớ, thời gian và chính sách nội dung chủ động.
- Tệp nén: nếu thực sự cần hỗ trợ, áp dụng giới hạn cả kích thước sau giải nén, số mục và tài nguyên phân tích; giới hạn byte nén đơn thuần chưa đủ.

Dấu hiệu nhận dạng đầu tệp chỉ là một bước sàng lọc, không thay thế việc kiểm tra định dạng phù hợp. MIME đã xác minh cũng không đồng nghĩa tệp an toàn trong mọi ngữ cảnh hiển thị. Khi tải về, tạo header từ dữ liệu đã kiểm tra, dùng tên hiển thị được xử lý đúng cho header và chọn tải xuống dạng đính kèm nếu ứng dụng không cần hiển thị trực tiếp. Không đưa tên tệp thô vào header.

### Checksum: biết đang so sánh điều gì

SHA-256 trên **byte gốc của object** giúp phát hiện khác biệt giữa nội dung dự định gửi và nội dung được nhận. Chuẩn hóa biểu diễn thành 64 ký tự hex chữ thường hoặc dùng dạng byte thống nhất. Nếu API storage trả checksum base64, adapter phải giải mã và chuyển đổi rõ ràng trước khi so sánh.

Checksum khớp không xác nhận danh tính người tải lên, quyền sở hữu, loại tệp hay sự an toàn của nội dung. Người gửi có thể tự tính checksum cho chính tệp họ gửi. Vì vậy, checksum chỉ bổ sung cho các kiểm tra khác.

Không mặc định `ETag` là MD5 của cả tệp. Cách tạo ETag có thể phụ thuộc nhà cung cấp, mã hóa và tải nhiều phần. Nếu dựa vào checksum do storage cung cấp, phải biết thuật toán, phạm vi là toàn object hay các phần, và dịch vụ đã kiểm chứng nó trong lượt tải hay chưa. Nếu chưa có bảo đảm phù hợp, đọc đúng phiên bản và tự tính hash theo stream. Ghi lại quy ước kiểm chứng để tránh so sánh hai giá trị mang ý nghĩa khác nhau.

## 5. Ví dụ hoàn chỉnh: kiểm chứng một phiên bản trong kho giả lập

**Kịch bản và đầu vào:** `user-demo` trong `tenant-demo` có một báo cáo riêng tư đang ở `VERIFYING`. Máy chủ đã sinh ID, khóa và ghim `fixture-version-1`; nội dung là chuỗi UTF-8 `Báo cáo thử nghiệm` có ký tự xuống dòng cuối. Bản ghi khai báo đúng số byte, loại `text/plain` và SHA-256 của nội dung đó; metadata chứa ID đã cấp.

**Sản phẩm:** chương trình Python độc lập dưới đây tạo bản ghi và kho giả lập, thực hiện kiểm tra đầu-cuối của bộ kiểm chứng rồi trả `Verified` gồm version, size, loại đã chấp nhận và checksum. Đây là ranh giới sản phẩm mẫu: không giả lập rằng đã commit cơ sở dữ liệu hay đã cấp quyền tải về. Chỉ giao dịch nghiệp vụ ở mục 3 mới được dùng kết quả này để đặt `READY`.

Đoạn mã chỉ làm việc với các fixture văn bản trong bộ nhớ; không truy cập mạng, dùng thông tin xác thực, tải lên thật hoặc ký URL.

```python
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from typing import Iterable
from uuid import uuid4
import re

MAX_BYTES = 5 * 1024 * 1024
SHA256_HEX = re.compile(r"[0-9a-f]{64}")


class NotAvailable(Exception):
    pass


class InvalidUpload(Exception):
    pass


@dataclass(frozen=True)
class Actor:
    tenant_id: str
    user_id: str


@dataclass(frozen=True)
class Attachment:
    id: str
    tenant_id: str
    owner_id: str
    bucket: str
    key: str
    version: str
    state: str
    declared_size: int
    declared_type: str
    expected_sha256: str


@dataclass(frozen=True)
class ObjectInfo:
    version: str
    size: int
    content_type: str
    metadata: dict[str, str]


@dataclass(frozen=True)
class Verified:
    version: str
    size: int
    content_type: str
    sha256_hex: str


class InertStore:
    """Kho bất biến trong ví dụ; không truy cập mạng hay hệ thống tệp."""

    def __init__(self, objects):
        # Mỗi mục chứa một ObjectInfo và một bytes fixture.
        self._objects = dict(objects)

    def head(self, bucket: str, key: str, version: str) -> ObjectInfo:
        info, _ = self._objects[(bucket, key, version)]
        return info

    def chunks(
        self, bucket: str, key: str, version: str
    ) -> Iterable[bytes]:
        _, body = self._objects[(bucket, key, version)]
        for offset in range(0, len(body), 8):
            yield body[offset:offset + 8]


def require_owner(actor: Actor, row: Attachment) -> None:
    if (actor.tenant_id, actor.user_id) != (row.tenant_id, row.owner_id):
        # Lớp HTTP ánh xạ lỗi theo chính sách không tiết lộ tệp riêng tư.
        raise NotAvailable("Attachment is not available")


def verify(
    actor: Actor, row: Attachment, store: InertStore
) -> Verified:
    # Actor do lớp xác thực tạo, không dựng trực tiếp từ JSON của client.
    require_owner(actor, row)
    if row.state != "VERIFYING":
        raise InvalidUpload("Unexpected state")
    if not row.version:
        raise InvalidUpload("Missing pinned version")
    if not 0 < row.declared_size <= MAX_BYTES:
        raise InvalidUpload("Invalid declared size")
    if row.declared_type != "text/plain":
        raise InvalidUpload("Type is not allowed")
    if SHA256_HEX.fullmatch(row.expected_sha256) is None:
        raise InvalidUpload("Invalid SHA-256 representation")

    info = store.head(row.bucket, row.key, row.version)
    if info.version != row.version:
        raise InvalidUpload("Version mismatch")
    if info.metadata.get("attachment-id") != row.id:
        raise InvalidUpload("Metadata mismatch")
    if info.size != row.declared_size or not 0 < info.size <= MAX_BYTES:
        raise InvalidUpload("Stored size mismatch")
    if info.content_type != row.declared_type:
        raise InvalidUpload("Declared type mismatch")

    digest = sha256()
    total = 0
    # Chỉ để kiểm tra text fixture nhỏ. Không tích lũy tệp lớn như thế này.
    body = bytearray()
    for chunk in store.chunks(row.bucket, row.key, row.version):
        total += len(chunk)
        if total > MAX_BYTES or total > row.declared_size:
            raise InvalidUpload("Stream exceeds allowed size")
        digest.update(chunk)
        body.extend(chunk)

    if total != info.size or total != row.declared_size:
        raise InvalidUpload("Incomplete or inconsistent stream")
    measured_hash = digest.hexdigest()
    if not compare_digest(measured_hash, row.expected_sha256):
        raise InvalidUpload("Checksum mismatch")

    try:
        text = body.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InvalidUpload("Expected UTF-8 text") from exc
    # Chính sách text của ứng dụng ví dụ: cho phép chữ và khoảng trắng cơ bản.
    if any(not (char.isprintable() or char in "\n\r\t") for char in text):
        raise InvalidUpload("Text policy rejected content")

    return Verified(
        version=row.version,
        size=total,
        content_type="text/plain",
        sha256_hex=measured_hash,
    )


payload = "Báo cáo thử nghiệm\n".encode("utf-8")
attachment_id = uuid4().hex
key = f"attachments/{attachment_id}/{uuid4().hex}"
row = Attachment(
    id=attachment_id,
    tenant_id="tenant-demo",
    owner_id="user-demo",
    bucket="private-fixtures",
    key=key,
    version="fixture-version-1",
    state="VERIFYING",
    declared_size=len(payload),
    declared_type="text/plain",
    expected_sha256=sha256(payload).hexdigest(),
)
info = ObjectInfo(
    version=row.version,
    size=len(payload),
    content_type="text/plain",
    metadata={"attachment-id": attachment_id},
)
store = InertStore({(row.bucket, row.key, row.version): (info, payload)})
result = verify(Actor("tenant-demo", "user-demo"), row, store)
assert result.size == len(payload)
assert result.sha256_hex == row.expected_sha256
print(result.version, result.content_type, result.sha256_hex == row.expected_sha256)
```

Kết quả hiển thị xác định, không phụ thuộc ID và khóa ngẫu nhiên:

```text
fixture-version-1 text/plain True
```

**Nhánh ngoại lệ với fixture thường:** giữ nguyên nội dung nhưng khai báo nhiều hơn một byte. Đặt đoạn sau sau chương trình trên; bộ kiểm chứng phải dừng ở kiểm tra dung lượng, không trả `Verified` và không có bước công bố nào được gọi.

```python
from dataclasses import replace

inconsistent_row = replace(row, declared_size=len(payload) + 1)
try:
    verify(Actor("tenant-demo", "user-demo"), inconsistent_row, store)
except InvalidUpload as exc:
    assert str(exc) == "Stored size mismatch"
else:
    raise AssertionError("Expected a size validation failure")
```

**Phân tích lựa chọn thiết kế:**

- Quyền được kiểm tra trước khi gọi storage. Metadata đúng không cho phép bỏ qua bước này.
- `head` và `chunks` cùng nhận một `version`; không có lượt đọc “mới nhất” nằm xen giữa.
- Độ dài được kiểm tra cả ở thông tin object lẫn lúc đọc stream. Stream thiếu byte cũng không được chấp nhận.
- Hash tính trên `bytes`, trước khi giải mã văn bản; thao tác chuẩn hóa dấu xuống dòng hoặc encoding có thể thay đổi checksum.
- Hàm trả dữ liệu kiểm chứng, không tự đặt `READY`. Việc lưu kết quả, kiểm tra lease và chuyển quota vẫn thuộc giao dịch nghiệp vụ.

Bộ kiểm tra UTF-8 ở đây chỉ phục vụ chính sách văn bản của ví dụ. Nó không phải bộ nhận dạng MIME tổng quát hay công cụ quét nội dung. Kho thật phải giới hạn kích thước mỗi chunk, timeout, số kết nối và tài nguyên; lỗi thiếu object, lỗi SDK hoặc hết thời gian phải được xử lý theo chính sách retry, không biến thành kết quả kiểm tra thành công.

Dù ví dụ giới hạn 5 MiB, việc giữ toàn bộ `body` không phù hợp cho mọi loại tệp. Khi mở rộng, hash và bộ giải mã tăng dần có thể xử lý theo stream; bộ phân tích cần tệp tạm thì dùng vùng lưu tạm giới hạn dung lượng và vòng đời. Phần tính hash không cần giữ toàn bộ nội dung trong bộ nhớ.

## 6. Nhất quán, retry và phát hành trong ứng dụng Python

### Không có một giao dịch chung mặc định

Giao dịch cơ sở dữ liệu không tự rollback một lượt tải lên storage. Cần xử lý các tình huống lệch trạng thái:

| Tình huống | Cách xử lý có kiểm soát |
| --- | --- |
| Đã tạo `PENDING`, client không tải lên | Hết hạn lượt tải, giải phóng đặt chỗ đúng một lần, dọn object muộn nếu có |
| Object tồn tại nhưng tác vụ chưa chạy | Hàng đợi bền vững và tác vụ đối soát có giới hạn phạm vi |
| Kiểm tra xong nhưng lưu DB thất bại | Thử lại trên cùng phiên bản; chưa cấp quyền tải về |
| Sự kiện hoàn tất đến lặp hoặc sai thứ tự | Chuyển trạng thái có điều kiện và khóa idempotency |
| Worker dừng giữa chừng | Lease hết hạn cho phép nhận lại; tác vụ cũ không được chốt kết quả |
| Storage không truy cập được | Giữ trạng thái chưa công bố, retry có giới hạn và báo vận hành |
| Xóa storage thành công nhưng cập nhật DB thất bại | Lặp lại xóa theo hợp đồng idempotent của adapter rồi chốt `DELETED` |

Mẫu transactional outbox giúp ghi đồng thời bản ghi nghiệp vụ và yêu cầu xử lý trong một giao dịch DB. Tiến trình gửi outbox có thể giao thông điệp lặp, vì thế consumer vẫn phải idempotent. Không dùng hàng đợi trong bộ nhớ của một process WSGI/ASGI làm nơi duy nhất giữ công việc cần hoàn tất sau khi ứng dụng khởi động lại.

API hoàn tất có thể trả lại trạng thái hiện tại khi được gọi lại cho cùng lượt tải hợp lệ. Nếu đã `READY`, không nhận một phiên bản mới làm thay đổi nội dung của bản ghi đó. Thay tệp nên tạo lượt tải và khóa mới rồi đổi liên kết nghiệp vụ bằng giao dịch, sau đó dọn nội dung cũ theo chính sách lưu giữ.

### Tải về và URL tạm thời

Trước mỗi lần cấp URL tải xuống hoặc truyền nội dung qua API:

1. Tìm bản ghi trong phạm vi tenant và chính sách người gọi.
2. Kiểm tra `state = READY` và quyền trên bản ghi nghiệp vụ liên quan.
3. Dùng đúng backend, bucket, key và phiên bản đã được kiểm chứng.
4. Cấp quyền trong thời gian phù hợp, không ghi URL ký đầy đủ vào log.

URL đã cấp có thể tiếp tục có hiệu lực tới khi hết hạn dù quyền trong DB đã thay đổi. Nếu yêu cầu thu hồi ngay, cân nhắc proxy tải về có kiểm tra quyền từng lần hoặc cơ chế thu hồi mà backend thực sự hỗ trợ. Không hứa thu hồi tức thời chỉ bằng cách đặt trạng thái DB sang `DELETING`.

Nếu tạo bản dẫn xuất như thumbnail hoặc báo cáo chuyển đổi, bản dẫn xuất cũng cần khóa, phiên bản, loại, kích thước và checksum riêng. Liên kết nó với phiên bản nguồn đã dùng để tạo, không đánh đồng checksum của nguồn với nội dung đã biến đổi.

### Vận hành và cấu hình

Tách adapter storage khỏi lớp nghiệp vụ để kiểm thử bằng fixture. Nạp bucket, giới hạn byte, loại cho phép và thông tin xác thực từ cấu hình môi trường phù hợp; không hard-code bí mật. Danh tính worker kiểm tra chỉ nên có quyền cần thiết, còn bucket mặc định riêng tư.

Ghi log theo `attachment_id`, mã tác vụ, trạng thái, mã lý do và thời gian xử lý. Tránh log nội dung tệp, token, URL ký hoặc metadata có dữ liệu cá nhân. Có thể theo dõi số lượt từ chối theo lý do, thời gian ở `VERIFYING`, số lượt tải hết hạn, chênh lệch quota và số object chưa có liên kết. Việc đối soát cần hiểu độ trễ nghiệp vụ và trạng thái đang xử lý; không xóa một object chỉ vì chưa thấy `READY` trong một lần quét.

## 7. Kiểm thử phòng vệ bằng dữ liệu vô hại

Dùng kho giả lập để kiểm thử các quy tắc trước khi chạy kiểm thử tích hợp với một bucket thử nghiệm riêng. Không cần tái hiện khai thác hay sử dụng tệp có hại.

| Ca kiểm thử | Fixture hoặc điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Luồng hợp lệ | Văn bản UTF-8 nhỏ, cùng version, size, metadata và hash | Trả kết quả kiểm chứng; giao dịch sau đó mới đặt `READY` |
| Khác người sở hữu | Actor giả lập khác `owner_id` | Từ chối trước khi gọi kho giả lập |
| Khác tenant | Actor giả lập khác `tenant_id` | Không cấp quyền dù các thuộc tính khác khớp |
| Chưa đúng trạng thái | Bản ghi còn `PENDING` | Không chốt kiểm chứng |
| Metadata không khớp | Một ID fixture khác | Từ chối, không sửa owner trong DB |
| Sai dung lượng | Đổi độ dài khai báo của văn bản mẫu | Từ chối và không công bố |
| Stream không đầy đủ | Adapter giả trả ít byte hơn thông tin đã báo | Không coi là hoàn tất |
| Khác checksum | Dùng hai câu văn mẫu khác nhau | Phát hiện không khớp và giữ tệp không công bố |
| Khác phiên bản | Thông tin kho giả trả version khác | Không lưu kết quả `READY` |
| Sai loại cho phép | Khai báo một MIME ngoài danh sách | Từ chối theo chính sách |
| Quota đồng thời | Hai giao dịch đặt chỗ tổng cộng vượt quota | Chỉ những giao dịch còn đủ quota được chấp nhận |
| Sự kiện lặp | Gửi lại tín hiệu cùng lượt tải | Không cộng dung lượng sử dụng hai lần |
| Retry sau lỗi DB | Kết quả kiểm chứng chưa lưu được | Đọc lại cùng phiên bản; chưa có liên kết công khai |
| Hết hạn và xóa lặp | Chạy tác vụ dọn hai lần | Không giải phóng quota hai lần |

Các ca đơn vị cho `verify` không chứng minh được tính đúng của khóa hàng, quyền bucket, URL ký hay hàng đợi. Những phần đó cần kiểm thử tích hợp riêng trong môi trường được phép, với tệp nhỏ vô hại và kiểm tra điều kiện đầu ra. Đặc biệt, cần xác nhận adapter thực sự ghim phiên bản và cấu hình không cho phục vụ object chưa được công bố.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| API nhận khóa từ client rồi tải trực tiếp | Nhầm địa chỉ lưu trữ với quyền truy cập; nội dung có thể không thuộc bản ghi được phép | Sai: dùng `request.object_key` → Đúng: tìm `attachment_id` trong phạm vi tenant/quyền, lấy khóa đã lưu và chỉ phục vụ `READY` |
| Chép metadata `owner-id` vào bản ghi | Metadata tải lên không phải danh tính đã xác thực; làm sai chủ sở hữu nghiệp vụ | Lấy owner từ ngữ cảnh xác thực hoặc quy trình chuyển quyền được phép; metadata lệch thì từ chối/đối soát, không sửa owner cho khớp |
| `head` một phiên bản nhưng đọc stream “mới nhất” | Kết quả kiểm tra và byte phục vụ không còn cùng đối tượng | Ghim version một lần, truyền cùng version vào `head`, đọc stream và cấp tải về; thay tệp bằng lượt tải mới |
| Chỉ so `Content-Length` hoặc `head.size` | Bỏ sót stream thiếu hoặc dài hơn dự kiến; có thể chấp nhận kết quả chưa hoàn chỉnh | Đếm từng chunk, dừng khi vượt giới hạn; cuối stream so tổng với size khai báo và thông tin phiên bản |
| Coi đuôi tệp hoặc MIME là loại đã xác minh | Đây là dữ liệu khai báo; chưa chứng minh nội dung phù hợp chính sách | Kiểm tra allowlist rồi dùng bộ giải mã/phân tích tương ứng với giới hạn tài nguyên; lưu riêng `verified_content_type` |
| So `ETag` với SHA-256 hoặc hash văn bản sau chuẩn hóa | Khác thuật toán, biểu diễn hoặc byte nguồn nên kết quả không có cùng ý nghĩa | Tính SHA-256 trên byte gốc của phiên bản; chuẩn hóa hex/base64 qua adapter, không dùng ETag như checksum tổng quát |
| Kiểm tra quota ngoài giao dịch hoặc trừ đặt chỗ ở mọi retry | Hai yêu cầu có thể cùng thấy còn chỗ; sự kiện lặp làm sai kế toán | Cập nhật quota có điều kiện và tạo/chốt bản ghi trong cùng giao dịch; mỗi chuyển trạng thái chỉ điều chỉnh một lần |

## Bài thực hành

Các dữ liệu dưới đây đều là fixture nghiệp vụ, không phải tài khoản hay đích lưu trữ thật. Mỗi bài có thể làm độc lập, dùng bảng quyết định hoặc mã giả nếu không triển khai ứng dụng.

### Bài 1. Ánh xạ và phân quyền cơ bản

**Đầu vào:** có bản ghi `a-17`, tenant `t-a`, owner `u-1`, bucket `fixture-private`, key `attachments/a-17/k-1`, version `v-1`, trạng thái `READY`. Tên hiển thị là `bao-cao.txt`. Actor X là `(t-a, u-1)`, actor Y là `(t-a, u-2)`. Chính sách chỉ cho chủ sở hữu đọc.

**Yêu cầu đầu ra:** lập bảng cho X và Y gồm được phép hay không, có gọi storage hay không và bộ tham số storage khi được phép. Nêu trường nào làm định danh công khai của API và trường nào chỉ để hiển thị. Không tạo URL hoặc kết nối dịch vụ.

### Bài 2. Quota và kết quả kiểm chứng

**Đầu vào:** một dịch vụ Python cho phép người dùng tải báo cáo văn bản UTF-8 riêng tư. Giới hạn mỗi tệp là 5 MiB; quota tenant là 20 MiB. Tenant hiện dùng 12 MiB và đã giữ chỗ 4 MiB. Người dùng yêu cầu thêm một lượt tải 5 MiB. Một lượt tải khác đã có bản ghi `VERIFYING`, khóa do máy chủ sinh và phiên bản `fixture-v2`. Metadata có đúng `attachment-id`, nhưng số byte stream đọc được khác số byte khai báo. Chưa có liên kết tải về nào được cấp.

**Yêu cầu đầu ra:** trả lời đủ năm quyết định và lý do:

1. Lượt tải mới có được đặt chỗ không? Vì sao?
2. Metadata khớp có đủ để chốt lượt đang `VERIFYING` không?
3. Những giá trị nào phải được lưu để chứng minh nội dung nào đã được kiểm tra?
4. Khi worker xử lý lại một sự kiện hoàn tất, làm thế nào để không cộng quota hai lần?
5. Nếu cần thay báo cáo đã `READY`, nên thay byte tại cùng khóa hay tạo một lượt mới?

### Bài 3. Đối chiếu các trường hợp biên

**Đầu vào:** dùng mô hình `verify` ở mục 5, với bản ghi/fixture cơ sở có quyền hợp lệ, trạng thái `VERIFYING`, version `v-3`, loại `text/plain`, size 4 byte, body `b"note"` và checksum tính từ chính body này. Từng dòng dưới đây là một ca độc lập, mọi trường không nêu giữ nguyên như cơ sở:

| Ca | Thay đổi duy nhất hoặc nhóm dữ kiện được nêu |
| --- | --- |
| A | Không thay đổi |
| B | Metadata `attachment-id` khác ID bản ghi |
| C | `head.size = 4`, nhưng adapter chỉ trả `b"not"` |
| D | `head.size = 4`, stream là `b"memo"`, còn checksum kỳ vọng vẫn của `b"note"` |
| E | `head.content_type = "application/octet-stream"`, còn loại khai báo là `text/plain` |

**Yêu cầu đầu ra:** lập bảng năm kết quả gồm đạt/từ chối, kiểm tra quyết định đầu tiên và có được dùng kết quả để chốt `READY` hay không. Chỉ dùng các chuỗi văn bản vô hại trên; không cần thực thi hay tạo tệp khác.

### Bài 4. Thiết kế retry và chốt trạng thái

**Đầu vào:** lượt `a-40` có `VERIFYING`, version `v-4`, job `j-4` giữ lease còn hiệu lực; quota đã giữ chỗ 1 MiB, dùng 6 MiB. Kết quả kiểm chứng hợp lệ có size 1 MiB nhưng lần commit DB đầu thất bại và được rollback. Sau đó retry cùng job commit thành công; một sự kiện hoàn tất trùng lặp lại đến sau khi bản ghi đã `READY`. Giả sử không có yêu cầu quota nào khác.

**Yêu cầu đầu ra:** mô tả ba mốc trên bằng bảng gồm trạng thái bền vững, used/reserved và có cấp tải về hay không. Viết điều kiện cập nhật bảo đảm đúng job/lease/version; nêu xử lý nếu job cũ gửi kết quả sau khi lease đã được job khác tiếp quản. Không giả định có giao dịch chung giữa DB và storage.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** X được phép; sau khi kiểm tra quyền và `READY`, adapter nhận `(fixture-private, attachments/a-17/k-1, v-1)`. Y bị từ chối trước khi gọi storage vì không phải chủ sở hữu, dù cùng tenant. API dùng `a-17`; `bao-cao.txt` chỉ phục vụ hiển thị hoặc tạo tên tải xuống đã xử lý, không tham gia quyết định quyền hay chọn khóa.

**Bài 2.**

1. Không. `12 + 4 + 5 = 21 MiB`, vượt quota 20 MiB. Quyết định phải nằm trong thao tác đặt chỗ nguyên tử, không chỉ là phép tính trước giao dịch.
2. Không. Metadata chỉ hỗ trợ đối soát. Sai số byte khiến kết quả không hợp lệ; chưa được chuyển `READY` hay cấp URL tải về.
3. Ít nhất cần định danh storage, bucket, khóa, phiên bản bất biến, dung lượng thực tế, loại đã chấp nhận, thuật toán và checksum đã xác minh, thời điểm cùng phiên bản chính sách. Quyền sở hữu vẫn nằm ở bản ghi ứng dụng.
4. Dùng khóa idempotency và chuyển trạng thái có điều kiện trong cùng giao dịch điều chỉnh quota. Sự kiện lặp trả lại kết quả đã có hoặc không tạo thay đổi kế toán mới.
5. Tạo lượt tải và khóa mới, kiểm tra độc lập rồi đổi liên kết nghiệp vụ một cách có kiểm soát. Giữ hoặc dọn phiên bản cũ theo chính sách, không làm mất ý nghĩa của kết quả kiểm chứng trước đó.

**Bài 3.**

| Ca | Kết quả và kiểm tra quyết định | Có thể chốt `READY`? |
| --- | --- | --- |
| A | Trả `Verified`: size, metadata, byte UTF-8 và checksum đều khớp | Có, nhưng chỉ qua giao dịch nghiệp vụ hợp lệ, không tự động từ `verify` |
| B | `Metadata mismatch`, vì ID không thuộc lượt đã cấp | Không |
| C | `Incomplete or inconsistent stream`, vì tổng chỉ 3 byte dù thông tin và khai báo là 4 | Không |
| D | `Checksum mismatch`, vì hai chuỗi khác byte dù cùng độ dài | Không |
| E | `Declared type mismatch`, vì loại trong thông tin storage không khớp khai báo | Không |

Các kiểm tra này độc lập: loại khớp ở A vẫn cần kiểm tra nội dung, còn checksum đúng cũng không thay thế quyền hoặc metadata.

**Bài 4.** Sau rollback: vẫn `VERIFYING`, used 6 MiB, reserved 1 MiB, chưa cấp tải về. Sau retry commit: `READY`, used 7 MiB, reserved 0, có thể cấp tải về sau một lần kiểm tra quyền mới. Sau sự kiện lặp: các giá trị giữ nguyên vì không còn chuyển trạng thái cần tính quota. Điều kiện chốt phải đối chiếu `state = VERIFYING`, `verification_job_id = j-4`, lease hiện hành còn hiệu lực và version `v-4`; chỉ cập nhật bản ghi và quota trong một giao dịch nếu điều kiện còn đúng. Kết quả từ job cũ sau tiếp quản không được chốt vì mã job/lease không còn khớp, tránh kết quả đến muộn ghi đè lượt mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa ngẫu nhiên không thay thế được kiểm tra quyền trên bản ghi ứng dụng?
2. `declared_content_type` khác `verified_content_type` ở nguồn tạo và ý nghĩa như thế nào?
3. Checksum toàn object và ETag có thể khác nhau về điều gì, kể cả khi cùng mô tả một lượt tải?
4. Điều gì xảy ra với giá trị của lần kiểm chứng nếu thao tác tải về không ghim phiên bản?
5. Vì sao timeout storage không nên tự động được xử lý như một kết quả từ chối nội dung?
6. Khi thu hồi quyền trong DB, vì sao không thể mặc định URL tải xuống đã cấp mất hiệu lực ngay?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khóa là địa chỉ, không phải chính sách quyền. Người gọi vẫn cần được xác thực và được phép truy cập bản ghi trong đúng tenant; việc không đoán được khóa không chứng minh quyền khi khóa bị chia sẻ hoặc xuất hiện trong log.
2. `declared_content_type` là tuyên bố ban đầu dùng để chọn chính sách; `verified_content_type` là kết quả chính sách đã chấp nhận sau kiểm tra nội dung. Tách hai trường cho phép đối soát thay vì biến dữ liệu khai báo thành sự thật đã xác minh.
3. Checksum có thuật toán và phạm vi cụ thể, chẳng hạn SHA-256 trên toàn byte object. ETag có quy tắc riêng theo backend, kiểu tải lên và mã hóa; không thể coi nó luôn là MD5 hoặc SHA-256 toàn tệp chỉ vì có hình thức giống hash.
4. Nội dung được đọc sau có thể khác phiên bản đã kiểm tra, khiến bằng chứng size/hash/loại không còn áp dụng. Cần đọc đúng version bất biến hoặc có cơ chế ghi một lần được bảo đảm tương đương.
5. Timeout là tình trạng chưa lấy được bằng chứng, không phải bằng chứng nội dung sai chính sách. Giữ tệp chưa công bố và retry có giới hạn giúp phân biệt lỗi hạ tầng với kết quả kiểm chứng xác định.
6. URL tạm thời là quyền truy cập đã được backend cấp và có thể còn hợp lệ tới hết hạn. Muốn thu hồi ngay phải chọn cơ chế backend thực sự hỗ trợ hoặc proxy kiểm tra quyền từng lần; đổi trạng thái DB đơn thuần không bảo đảm điều đó.

</details>

## Checklist trước khi xuất bản

- [ ] API công khai nhận `attachment_id`; backend, bucket, key và version lấy từ bản ghi đã được phân quyền.
- [ ] Kiểm tra tenant, người sở hữu hoặc quyền trên bản ghi cha trước mọi thao tác liên kết, hoàn tất và tải về.
- [ ] Tên tệp gốc chỉ để hiển thị và được xử lý trước khi dùng trong header; không dùng nó để sinh khóa đích.
- [ ] Dữ liệu khai báo và dữ liệu đã xác minh được lưu riêng; metadata lệch không làm thay đổi owner nghiệp vụ.
- [ ] `head`, stream kiểm tra và tải về cùng trỏ tới một phiên bản bất biến đã ghim.
- [ ] Giới hạn mỗi tệp được áp dụng khi nhận dữ liệu và đếm stream; stream thiếu hoặc vượt byte không được công bố.
- [ ] Loại được phép có bộ kiểm tra nội dung tương ứng và giới hạn tài nguyên; không chỉ kiểm tra MIME hay phần mở rộng.
- [ ] SHA-256 được tính trên byte gốc; thuật toán, phạm vi và biểu diễn của checksum storage được đối chiếu rõ ràng.
- [ ] Đặt chỗ/chốt/hoàn trả quota nằm trong giao dịch có điều kiện và sự kiện lặp không điều chỉnh hai lần.
- [ ] Chỉ `READY` được phục vụ; timeout hoặc commit thất bại vẫn giữ chưa công bố và có cơ chế retry/đối soát.
- [ ] Fixture hợp lệ, sai metadata, stream thiếu, sai checksum và retry sau rollback có kết quả kỳ vọng cụ thể.
- [ ] Bucket riêng tư; log không chứa nội dung, bí mật hoặc URL ký đầy đủ; xóa và hết hạn có chính sách giải phóng quota rõ ràng.

## Tổng kết

Một luồng object storage đáng tin cậy không lấy khóa bí mật, metadata khớp hay checksum đúng làm bằng chứng duy nhất. Nó kết hợp quyền từ ứng dụng, địa chỉ lưu trữ do máy chủ quản lý, nội dung được kiểm chứng trên một phiên bản bất biến và các chuyển trạng thái có thể thử lại mà không làm sai quota hay công bố tệp quá sớm.

## Tài liệu tham khảo

- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): tra API `sha256`, cập nhật hash theo khối và biểu diễn `hexdigest` dùng trong bộ kiểm chứng.
- [Amazon S3 — Working with object metadata](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingMetadata.html?icmpid=docs_amazons3_console): tra metadata hệ thống, metadata do người dùng định nghĩa và các thuộc tính phiên bản của object.
- [Amazon S3 — Checking object integrity for data uploads](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html): tra thuật toán checksum, phạm vi kiểm chứng khi tải lên và lý do không đồng nhất ETag với checksum toàn object.
- [Amazon S3 — Retrieving object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/RetrievingObjectVersions.html): tra cách chỉ định version khi đọc object thay vì mặc định lấy bản mới nhất. Đây là tài liệu cho một backend cụ thể; adapter của dịch vụ khác phải đối chiếu hợp đồng tương ứng.
