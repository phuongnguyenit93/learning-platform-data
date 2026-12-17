# Kiểm soát tải lên tệp, đường dẫn và dung lượng yêu cầu

> **Trọng tâm bài học:** Kiểm soát riêng tổng yêu cầu HTTP, dữ liệu tệp thực đọc và vòng đời công bố để chức năng đính kèm có giới hạn kiểm chứng được. **Nguyên tắc cốt lõi:** Máy chủ quyết định chính sách, sinh khóa trong kho riêng và kiểm tra quyền trên bản ghi khi đọc lại; tên hiển thị và khai báo loại từ người gửi không quyết định vị trí lưu hoặc quyền truy cập.

## Mục tiêu học tập

- Phân biệt giới hạn body, giới hạn tệp, ngưỡng RAM của bộ phân tích và quota tài khoản.
- Thiết kế luồng tiếp nhận có giới hạn trước bước phân tích biểu mẫu và trước khi công bố.
- Áp dụng khóa do máy chủ sinh, kho riêng và kiểm tra quyền để tách tên hiển thị khỏi vị trí lưu.
- Kiểm chứng việc đếm byte và giải mã UTF-8 theo khối bằng tệp văn bản cục bộ nhỏ.
- Xác định cách bù trừ khi ghi kho hoặc lưu metadata thất bại, không trả thành công một phần.
- Lập tiêu chí nghiệm thu riêng cho lõi Python, API và cấu hình triển khai WSGI hoặc ASGI.

Một chức năng đính kèm tệp không chỉ là nhận một đối tượng `file` rồi gọi `save()`. Ứng dụng phải quyết định ai được gửi, được gửi loại dữ liệu nào, được gửi bao nhiêu, dữ liệu nằm ở đâu và ai được đọc lại. Các quyết định này cần nhất quán từ máy chủ tiếp nhận yêu cầu đến mã Python, cơ sở dữ liệu và tác vụ nền.

Trong phát triển ứng dụng Python, cùng một lõi tiếp nhận có thể phục vụ công cụ dòng lệnh nhập tài liệu, API web và hàng đợi xử lý tài liệu. Khác biệt nằm ở ranh giới: công cụ dòng lệnh đọc một tệp cục bộ, còn dịch vụ WSGI hoặc ASGI phải kiểm soát cả yêu cầu HTTP trước khi bộ phân tích biểu mẫu tạo đối tượng tệp. Bài này xây dựng một luồng nhỏ, chỉ nhận văn bản UTF-8 thông thường, để làm rõ từng ranh giới mà không cần các định dạng phức tạp.

## 1. Xác định chính sách trước khi viết endpoint

Giả sử ứng dụng quản lý ghi chú cho phép người dùng đã đăng nhập đính kèm **một tệp văn bản** vào ghi chú họ có quyền sửa. Hợp đồng tiếp nhận được chốt như sau:

| Thành phần | Chính sách minh họa |
| --- | --- |
| Quyền gửi | Đã xác thực và có quyền sửa ghi chú đích |
| Số tệp | Chính xác một tệp trong mỗi thao tác |
| Tên hiển thị | Tên đơn giản, tối đa 64 ký tự, đuôi `.txt` viết thường |
| Loại nội dung | `text/plain`; dữ liệu phải giải mã UTF-8 nghiêm ngặt |
| Kích thước tệp | Từ 1 byte đến 64 KiB, tính theo dữ liệu thực đọc |
| Toàn bộ HTTP body | Tối đa 96 KiB, gồm dữ liệu tệp và phần bao biểu mẫu |
| Khối đọc của lõi | Tối đa 16 KiB cho mỗi lần đọc |
| Lưu trữ | Thư mục riêng do máy chủ cấu hình, không phục vụ công khai |
| Định danh | Giá trị ngẫu nhiên do máy chủ sinh; không lấy tên người gửi làm khóa lưu |
| Công bố | Chỉ cho phép tải xuống sau khi kiểm tra và ghi nhận metadata thành công |

Ở đây, 1 KiB bằng 1.024 byte. Các ngưỡng 64 KiB và 96 KiB là cấu hình học tập, không phải khuyến nghị chung cho mọi sản phẩm. Cần chọn ngưỡng thật theo nhu cầu, khả năng xử lý và ngân sách lưu trữ. Một endpoint nhập ảnh hoặc tài liệu nghiệp vụ cần chính sách riêng, không tự động thừa hưởng chính sách văn bản này.

Ba khái niệm phải tách biệt:

- **Tên hiển thị** giúp người dùng nhận biết tệp. Đây vẫn là dữ liệu không đáng tin cậy khi hiển thị hoặc ghi log.
- **Định danh công khai** là mã ứng dụng trả về để tra cứu tài liệu. Biết mã không đồng nghĩa có quyền đọc.
- **Khóa lưu trữ** là giá trị nội bộ để xác định đối tượng trong kho. Có thể khác định danh công khai và không cần lộ cho khách hàng.

Trong ví dụ lõi bên dưới, một mã ngẫu nhiên đóng vai trò khóa lưu trữ. Lớp API có thể tạo thêm định danh bản ghi riêng. Điều quan trọng không phải có bao nhiêu mã, mà là không dùng dữ liệu tên tệp từ yêu cầu để quyết định vị trí ghi.

## 2. Thiết kế luồng tiếp nhận theo nhiều lớp

```mermaid
flowchart TD
    A["Máy khách"] --> B["Proxy: giới hạn body, thời gian và kết nối"]
    B --> C["WSGI hoặc ASGI: đếm byte body thực nhận"]
    C --> D["Bộ phân tích: giới hạn phần, trường, metadata và lưu tạm"]
    D --> E["Endpoint: xác thực, quyền ghi chú và quota"]
    E --> F["Lõi: kiểm tra tên, loại, byte và UTF-8"]
    F --> G["Sinh khóa và hoàn tất ghi kho riêng"]
    G --> H["Lưu metadata"]
    H -->|"Thành công: READY"| I["Tải xuống: tra bản ghi và kiểm tra quyền"]
    F -->|"Bị từ chối"| J["Dọn phần ghi dở, không công bố"]
    G -->|"Ghi kho lỗi"| J
    H -->|"Lưu metadata lỗi"| J
```

### 2.1 Giới hạn tổng yêu cầu khác với giới hạn tệp

Một biểu mẫu `multipart/form-data` chứa dữ liệu tệp, ranh giới giữa các phần và metadata. Vì vậy, body luôn có phần chi phí ngoài nội dung tệp. Chỉ đặt giới hạn body bằng đúng giới hạn tệp sẽ làm một số tệp hợp lệ bị từ chối. Ngược lại, chỉ giới hạn từng tệp không giới hạn được toàn bộ biểu mẫu.

Với hợp đồng ví dụ:

- Lớp nhận HTTP không cho toàn bộ body vượt 96 KiB.
- Bộ phân tích chỉ nhận một phần tệp và số trường thông thường đã định trước.
- Lõi vẫn dừng khi dữ liệu của chính tệp vượt 64 KiB.
- Tên trường, tên tệp và các giá trị metadata cũng có giới hạn độ dài.

Không dùng một số cấu hình để đại diện ngầm cho tất cả giới hạn. Khi nâng giới hạn tệp, phải đánh giá lại giới hạn body, lưu tạm, thời gian xử lý và quota.

### 2.2 Đếm dữ liệu thực, không chỉ đọc khai báo

`Content-Length` có ích cho việc từ chối sớm một yêu cầu được khai báo quá lớn. Nó không thay thế bộ đếm trên luồng dữ liệu thực. Trong một số cách truyền, độ dài có thể chưa được biết trước; ứng dụng vẫn phải có trần dung lượng.

Hợp đồng của lớp chặn body cần rõ ràng:

1. Kiểm tra khai báo độ dài nếu có và hợp lệ.
2. Đếm byte khi chuyển dữ liệu đến lớp kế tiếp.
3. Không chuyển phần dữ liệu làm tổng vượt ngưỡng cho bộ phân tích biểu mẫu.
4. Ngừng xử lý nghiệp vụ, hủy kết quả đang tạo và trả lỗi phù hợp khi vượt ngưỡng.
5. Xử lý việc đóng hoặc kết thúc luồng theo cơ chế của máy chủ, không tiếp tục đọc vô hạn để phục vụ nghiệp vụ.

Nếu hạ tầng biến đổi nội dung trước khi ứng dụng nhận được, cần xác định giới hạn áp dụng trước và sau biến đổi. Với endpoint trong bài, nên giữ hợp đồng đơn giản: không nhận gói nén và không có bước giải nén.

### 2.3 Giới hạn phải có trước bước phân tích biểu mẫu

Khi endpoint đã nhận đối tượng tệp từ framework, bộ phân tích có thể đã giữ một phần dữ liệu trong RAM hoặc ghi vào thư mục tạm. Kiểm tra kích thước ở endpoint khi đó vẫn cần, nhưng không thể bảo vệ ngược cho công việc đã diễn ra.

Cần tìm đúng tùy chọn của bộ phân tích đang dùng: trần tổng biểu mẫu, số trường, số tệp, ngưỡng chuyển từ RAM sang đĩa và thư mục lưu tạm. **Ngưỡng chuyển sang đĩa không phải giới hạn dung lượng được chấp nhận.** Một phần dữ liệu lớn hơn ngưỡng RAM có thể tiếp tục được ghi xuống đĩa nếu không có trần riêng.

WSGI và ASGI khác nhau ở cách nhận dữ liệu, nhưng không khác mục tiêu này:

- Với WSGI, lớp giới hạn phải bao lấy luồng đầu vào trước khi ứng dụng hoặc framework phân tích body. Không giả định mọi lần `read()` đều tự được máy chủ giới hạn theo chính sách nghiệp vụ.
- Với ASGI, lớp giới hạn quan sát các sự kiện nhận body trước khi chuyển chúng cho ứng dụng. Không gom tất cả sự kiện thành một `bytes` lớn rồi mới kiểm tra.
- Nếu có đường truy cập trực tiếp tới máy chủ ứng dụng ngoài proxy, lớp ứng dụng vẫn phải thực thi giới hạn phù hợp. Cấu hình proxy không phải là lý do bỏ kiểm tra trong ứng dụng.

Không có một tên cấu hình duy nhất dùng cho mọi framework, máy chủ hoặc phiên bản. Khi tích hợp, phải đối chiếu đúng thành phần triển khai, thay vì chỉ thấy một tùy chọn có chữ “upload” rồi coi như đã xong.

## 3. Giữ quyền quyết định đường dẫn ở phía máy chủ

### 3.1 Tên gốc không phải đường dẫn lưu

Kho lưu tệp nên được chỉ định bằng cấu hình triển khai, chẳng hạn thư mục riêng `/srv/app-uploads`, với quyền truy cập hạn chế. Tài khoản chạy ứng dụng được ghi ở đây nhưng không được sửa mã ứng dụng hoặc cấu hình triển khai. Kho không nằm trong thư mục phục vụ tài nguyên tĩnh, không phải thư mục mã nguồn và không có vai trò thực thi chương trình.

Ứng dụng chỉ ghép thư mục cố định này với một tên do **chính máy chủ sinh ra**, ví dụ mã UUID dạng hex cùng phần mở rộng cố định. Không cung cấp tham số API để chọn thư mục lưu, không nhận đường dẫn lưu tuyệt đối từ biểu mẫu và không phục dựng vị trí đĩa từ tên hiển thị.

Một hàm “làm sạch tên tệp” có thể hỗ trợ trải nghiệm người dùng, nhưng không nên là ranh giới duy nhất bảo vệ vị trí ghi. Trong thiết kế này, ngay cả sau khi tên hiển thị được kiểm tra, tên đó vẫn không tham gia xây dựng đường dẫn kho.

### 3.2 Kho riêng cũng cần chính sách vận hành

Khóa ngẫu nhiên không thay thế các điều kiện sau:

- Chỉ tiến trình và người vận hành được phép mới sửa được cây thư mục kho.
- Quyền đọc tệp không rộng hơn nhu cầu của dịch vụ; cấu hình quyền mặc định khi triển khai, không tùy thuộc thư mục chạy lệnh.
- Thư mục lưu tạm của bộ phân tích cũng được kiểm soát quyền, dung lượng và thời gian tồn tại.
- Không để một thành phần không tin cậy khác thay đổi đối tượng trong kho trong lúc ứng dụng tiếp nhận tệp.
- Tệp và metadata có chính sách sao lưu, thời hạn lưu và xóa thống nhất.

Đường dẫn kho phải lấy từ cấu hình tin cậy và được kiểm tra khi khởi động. Lõi minh họa bên dưới kiểm tra lại thư mục trước khi ghi. Nếu cấu hình thiếu hoặc thư mục không tồn tại, nên báo lỗi triển khai, không tự chọn một thư mục khác rồi tiếp tục âm thầm.

### 3.3 Tải xuống bằng bản ghi, không bằng đường dẫn khách hàng

Endpoint tải xuống nhận định danh bản ghi, tra metadata, kiểm tra người dùng hiện tại có quyền trên ghi chú liên quan rồi mới đọc khóa lưu trữ. Định danh khó đoán chỉ giảm khả năng tình cờ trùng mã; nó không chứng minh quyền sở hữu.

Khi trả tệp văn bản:

- Dùng `Content-Type: text/plain; charset=utf-8` theo loại đã được máy chủ xác nhận.
- Dùng `Content-Disposition: attachment` nếu sản phẩm không cần hiển thị trực tiếp.
- Thêm `X-Content-Type-Options: nosniff` như một lớp phòng vệ bổ sung trên trình duyệt.
- Tạo giá trị tên tải xuống bằng API hỗ trợ header của framework; không nối chuỗi header từ dữ liệu người dùng.
- Không trả đường dẫn đĩa, thông tin thư mục tạm hoặc thông báo lỗi hệ điều hành ra ngoài.

Nội dung văn bản vẫn là dữ liệu không tin cậy. Nếu giao diện có phần xem trước, phải hiển thị bằng cơ chế văn bản hoặc escape phù hợp, không diễn giải thành HTML hay mã lệnh.

## 4. Lõi tiếp nhận Python có giới hạn rõ ràng

Lõi sau chỉ làm bốn việc: kiểm tra metadata hẹp, đọc có giới hạn, kiểm tra văn bản và lưu vào kho riêng bằng mã mới. Nó không phân tích multipart, không xác thực tài khoản và không tự cập nhật cơ sở dữ liệu. Những trách nhiệm đó thuộc lớp tích hợp.

**Điều kiện đầu vào:**

- `storage_root` là thư mục tuyệt đối, đã được tạo và kiểm soát quyền khi triển khai.
- `source` là luồng nhị phân chặn thông thường, có `read(n)` tôn trọng số byte tối đa được yêu cầu.
- Lớp HTTP và bộ phân tích đã được giới hạn riêng; không truyền một body đã gom không giới hạn vào đây.
- `policy` là cấu hình máy chủ, không lấy từ tham số do người gửi tự đặt.

Lưu đoạn mã thành `upload_policy.py` khi thực hành cục bộ:

```python
from __future__ import annotations

import codecs
import hashlib
import logging
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO


logger = logging.getLogger(__name__)
DISPLAY_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,59}\.txt")


class UploadRejected(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class UploadPolicy:
    max_file_bytes: int = 64 * 1024
    read_chunk_bytes: int = 16 * 1024

    def __post_init__(self) -> None:
        if self.max_file_bytes <= 0 or self.read_chunk_bytes <= 0:
            raise ValueError("Upload limits must be positive")


@dataclass(frozen=True)
class StoredUpload:
    storage_id: str
    display_name: str
    size_bytes: int
    sha256: str
    media_type: str = "text/plain"


def _check_text(text: str) -> None:
    # Chính sách demo cho phép tab và ký tự xuống dòng thông thường.
    if any(ord(char) < 32 and char not in "\t\r\n" for char in text):
        raise UploadRejected("unsupported_text")


def store_text_upload(
    source: BinaryIO,
    *,
    display_name: str,
    declared_media_type: str,
    storage_root: Path,
    policy: UploadPolicy = UploadPolicy(),
) -> StoredUpload:
    if DISPLAY_NAME.fullmatch(display_name) is None:
        raise UploadRejected("unsupported_name")

    media_type = declared_media_type.partition(";")[0].strip().lower()
    if media_type != "text/plain":
        raise UploadRejected("unsupported_media_type")

    if not storage_root.is_absolute():
        raise ValueError("Storage root must be absolute")
    root = storage_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Storage root must be a directory")

    storage_id = uuid.uuid4().hex
    target = root / f"{storage_id}.txt"
    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    digest = hashlib.sha256()
    total = 0
    created = False
    finished = False

    try:
        # Chế độ xb không ghi đè một đối tượng đã tồn tại.
        with target.open("xb") as destination:
            created = True
            while True:
                # Đọc tối đa một byte ngoài trần để nhận biết vượt giới hạn.
                read_size = min(
                    policy.read_chunk_bytes,
                    policy.max_file_bytes - total + 1,
                )
                chunk = source.read(read_size)
                if not isinstance(chunk, bytes):
                    raise TypeError("A blocking binary stream is required")
                if not chunk:
                    break

                total += len(chunk)
                if total > policy.max_file_bytes:
                    raise UploadRejected("file_too_large")

                try:
                    text = decoder.decode(chunk, final=False)
                except UnicodeDecodeError:
                    raise UploadRejected("unsupported_text") from None
                _check_text(text)

                destination.write(chunk)
                digest.update(chunk)

            if total == 0:
                raise UploadRejected("empty_file")
            try:
                tail = decoder.decode(b"", final=True)
            except UnicodeDecodeError:
                raise UploadRejected("unsupported_text") from None
            _check_text(tail)

        # Chỉ thành công sau khi luồng ghi đã đóng không báo lỗi.
        finished = True
    finally:
        if created and not finished:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                # Không ghi tên gốc, nội dung hay đường dẫn đầy đủ vào log.
                logger.error(
                    "upload_cleanup_failed",
                    extra={"storage_id": storage_id},
                )

    return StoredUpload(
        storage_id=storage_id,
        display_name=display_name,
        size_bytes=total,
        sha256=digest.hexdigest(),
    )
```

### 4.1 Những tính chất cần nhìn thấy trong mã

**Giới hạn được tính bằng byte.** Không dùng `len()` của chuỗi Unicode để quyết định dung lượng tệp. Một ký tự tiếng Việt có thể chiếm nhiều byte UTF-8. `size_bytes` là tổng độ dài các khối nhị phân thực đọc.

**Không đọc cả tệp vào RAM.** Mỗi lần lõi yêu cầu không quá `read_chunk_bytes`, và khi gần trần chỉ yêu cầu phần còn lại cộng một byte. Lượng bộ nhớ của lõi không tăng theo tổng kích thước tệp. Điều này không bảo đảm toàn bộ framework cũng dùng bộ nhớ có giới hạn; đó là lý do phải kiểm soát bộ phân tích trước lõi.

**Giải mã theo luồng.** Một ký tự UTF-8 có thể bị chia giữa hai khối đọc. Bộ giải mã tăng dần giữ phần chưa hoàn chỉnh cho khối sau, thay vì coi từng khối là một văn bản độc lập. Lần giải mã `final=True` kiểm tra phần kết thúc của luồng.

**Tên được kiểm tra nhưng không dùng để ghi.** Biểu thức tên trong ví dụ cố ý hẹp: phần tên từ 1 đến 60 ký tự ASCII, bắt đầu bằng chữ hoặc số, tiếp theo là chữ, số, khoảng trắng, dấu gạch dưới hoặc gạch nối; sau đó là `.txt`. Nếu cần tên Unicode, hãy thiết kế chính sách tên hiển thị riêng cùng giới hạn độ dài và cách hiển thị. Không vì nới tên hiển thị mà thay đổi cách sinh khóa kho.

**Khai báo MIME chỉ là một điều kiện.** Khách hàng tự gửi `declared_media_type`; giá trị này không chứng minh nội dung thật. Việc kiểm tra byte UTF-8 và nhóm ký tự điều khiển bổ sung một chính sách nội dung xác định cho ví dụ. Nó không chứng minh văn bản an toàn để chạy, đưa vào truy vấn hoặc diễn giải theo một ngôn ngữ khác.

**Không ghi đè.** Nếu mã sinh ra đã tồn tại, `open("xb")` báo lỗi. Cờ `created` ngăn thao tác dọn dẹp xóa một tệp mà lần tiếp nhận này chưa tạo. Tích hợp có thể thử lại với mã mới trong một số lần hữu hạn; không được đổi sang chế độ ghi đè để xử lý lỗi này.

**Dọn phần ghi dở.** Khi dữ liệu bị từ chối hoặc ghi gặp lỗi, lõi đóng tệp rồi cố xóa phần đã tạo. Nếu việc xóa thất bại, log cho phép hệ thống vận hành phát hiện và dọn lại. Tệp đó vẫn ở kho riêng, không tự trở thành nội dung người dùng có thể tải xuống.

**Hàm băm là metadata toàn vẹn, không phải giấy chứng nhận an toàn.** SHA-256 có thể giúp đối chiếu dữ liệu sau khi chuyển kho hoặc kiểm tra tính nhất quán. Không dùng nó để thay thế kiểm tra loại, quyền truy cập hoặc chính sách nội dung.

### 4.2 Giới hạn chủ động của lõi

Đoạn mã không bao gồm quét tài liệu, kho đối tượng từ xa, giao dịch cơ sở dữ liệu hay bảo đảm ghi bền qua mất điện. Không gọi kết quả là đã công bố chỉ vì hàm trả về. Lõi cũng không có giới hạn thời gian đọc: thời gian chờ, số luồng xử lý và số yêu cầu đồng thời phải được đặt ở lớp gọi và hạ tầng.

Trong ứng dụng ASGI, không chạy vòng đọc/ghi chặn này trực tiếp trên event loop. Có thể dùng nhóm worker chặn có giới hạn hoặc một triển khai bất đồng bộ tương đương. Việc chuyển vào nhóm worker không tự tạo giới hạn dung lượng hay bảo đảm tác vụ dừng ngay khi máy khách ngắt kết nối. Phải chốt rõ ai sở hữu việc đóng luồng, hủy tác vụ và dọn tệp.

## 5. Gắn lõi vào API, cơ sở dữ liệu và tác vụ nền

### 5.1 Trách nhiệm của endpoint

Luồng tích hợp nên được đọc như một giao kèo giữa các thành phần:

1. Xác thực phiên hoặc token trước khi thực hiện công việc tốn kém nếu kiến trúc cho phép. Với xác thực bằng cookie, áp dụng bảo vệ CSRF thích hợp cho thao tác thay đổi dữ liệu.
2. Kiểm tra quyền sửa ghi chú đích và trạng thái nghiệp vụ hiện tại.
3. Áp dụng giới hạn tổng body trước bước phân tích; phân tích biểu mẫu bằng cấu hình có giới hạn.
4. Kiểm tra đúng số tệp và trường mà hợp đồng cho phép. Đóng các luồng và dọn tài nguyên kể cả khi biểu mẫu không hợp lệ.
5. Kiểm tra hoặc giữ chỗ quota cho người dùng trong một thao tác nhất quán.
6. Truyền luồng tệp cùng metadata đã lấy từ API của bộ phân tích vào lõi. Không tự viết bộ phân tích chuỗi header nếu framework đã cung cấp.
7. Ghi bản ghi metadata gồm chủ sở hữu, ghi chú đích, khóa kho, số byte, loại đã chấp nhận và trạng thái.
8. Chỉ chuyển sang `READY` khi đủ điều kiện công bố; trả định danh bản ghi cho máy khách, không trả đường dẫn đĩa.

Thứ tự thực tế phụ thuộc framework: có framework phân tích body trước khi gọi dependency xác thực của endpoint. Vì vậy, không chỉ nhìn thứ tự dòng lệnh trong endpoint để kết luận xác thực hay giới hạn đã chạy sớm. Cần kiểm tra vị trí middleware, máy chủ và bộ phân tích trong toàn luồng.

### 5.2 Giao dịch cơ sở dữ liệu không bao trùm hệ thống tệp

Một câu lệnh `commit` của cơ sở dữ liệu không tự khôi phục tệp trên đĩa khi xảy ra lỗi, và việc ghi tệp thành công không bảo đảm metadata đã lưu. Cần thiết kế phần công việc bù trừ.

Có thể dùng trạng thái:

```text
RECEIVING -> VALIDATED -> READY
     |            |
     v            v
  REJECTED       FAILED
```

Đây là trạng thái vòng đời tệp trong ứng dụng mẫu.

- Trong khi nhận và kiểm tra, không endpoint nào được trả nội dung như một tệp đã sẵn sàng.
- Nếu lõi từ chối, cập nhật hoặc loại bỏ bản ghi đang nhận theo chính sách lưu vết, rồi giải phóng quota đã giữ.
- Nếu tệp hợp lệ nhưng ghi metadata thất bại, xóa tệp vừa tạo hoặc đưa vào hàng dọn dẹp có thể thử lại. Không trả thành công khi chỉ có tệp mà không có bản ghi tra cứu.
- Nếu có xử lý nền bắt buộc, giữ trạng thái chưa công bố cho đến khi worker hoàn tất.
- Worker nền chỉ nhận định danh bản ghi hoặc khóa nội bộ đã tra cứu, không nhận đường dẫn tự do từ yêu cầu ban đầu.

Lịch dọn dẹp cần có mốc thời gian, trạng thái và quyền sở hữu rõ ràng. Chỉ dọn các bản ghi hết hạn không còn hoạt động; tránh coi một lượt tải lên đang diễn ra là dữ liệu bỏ quên. Có thể dùng thời hạn giữ chỗ và cơ chế đánh dấu tiến độ thay vì suy đoán chỉ từ thời gian sửa tệp.

### 5.3 Quota và số lượt đồng thời

Giới hạn mỗi tệp không giới hạn tổng dung lượng của một tài khoản. Cần phân biệt:

- Dung lượng tối đa của một tệp.
- Tổng dung lượng của một body.
- Số lượt tải lên đang hoạt động của một người dùng.
- Tổng dung lượng đã dùng và đang được giữ chỗ.
- Số worker xử lý nền, dung lượng tạm và thời hạn lưu.

Khi nhiều yêu cầu của cùng người dùng có thể chạy đồng thời, phép “đọc dung lượng hiện có rồi so sánh” riêng lẻ không đủ nhất quán. Dùng cơ chế giao dịch, cập nhật có điều kiện hoặc khóa phù hợp của cơ sở dữ liệu để giữ chỗ quota; khi thành công, thay phần giữ chỗ bằng số byte thực; khi thất bại, giải phóng phần giữ chỗ. Đặt thời hạn cho giữ chỗ để có thể khôi phục sau khi tiến trình dừng.

Với kho đối tượng, vẫn giữ cùng nguyên tắc: khóa do máy chủ cấp, vùng lưu riêng, giới hạn loại và dung lượng được xác minh trước khi công bố, metadata quyết định quyền đọc. Việc thay đổi nơi lưu không loại bỏ các ranh giới này.

## 6. Phản hồi lỗi và quan sát vận hành

Một API có thể dùng bảng ánh xạ sau. Cần giữ quy ước nhất quán với phần còn lại của sản phẩm, không nhất thiết mọi lỗi đều có một mã HTTP riêng.

| Tình huống | Phản hồi gợi ý | Hành động nội bộ |
| --- | --- | --- |
| Chưa xác thực | `401` | Không tạo tệp nghiệp vụ |
| Không có quyền trên ghi chú | `403` hoặc `404` theo chính sách tiết lộ | Không trả nội dung hay metadata riêng |
| Sai cấu trúc biểu mẫu hoặc tệp rỗng | `400` | Đóng luồng và dọn phần tạm |
| Loại nội dung hoặc chính sách tên không được hỗ trợ | `415` hoặc `400` theo hợp đồng | Không công bố tệp |
| Vượt dung lượng tệp hoặc body | `413` | Dừng xử lý và dọn phần ghi dở |
| Vượt số lượt đang hoạt động | `429` | Trả chỉ dẫn thử lại nếu hệ thống xác định được |
| Kho hoặc cơ sở dữ liệu không sẵn sàng | `500` hoặc `503` tùy nguyên nhân | Ghi nhận lỗi vận hành, không trả thành công |

Mã `UploadRejected.code` trong lõi là mã nghiệp vụ để adapter phân loại. Không trả nguyên stack trace cho máy khách. Không biến mọi ngoại lệ thành `413`: hết dung lượng đĩa, lỗi quyền ghi và lỗi cơ sở dữ liệu là sự cố vận hành khác với việc người dùng gửi tệp quá giới hạn.

Nên theo dõi số lượt được nhận, bị từ chối theo lý do, số byte được chấp nhận, thời gian tiếp nhận, dung lượng kho tạm và số việc dọn dẹp thất bại. Các chỉ số cần đủ để phát hiện cấu hình lệch giữa proxy và ứng dụng, chẳng hạn body hợp lệ theo giao diện nhưng thường bị chặn trước endpoint.

Log nên có mã yêu cầu, mã bản ghi và mã lỗi ổn định. Không log toàn bộ body, dữ liệu tệp, token phiên hoặc header nhạy cảm. Nếu thật sự cần lưu tên hiển thị trong hệ thống quan sát, phải có giới hạn độ dài và xử lý ký tự phù hợp; mặc định dùng định danh nội bộ ít nhạy cảm hơn.

## 7. Sản phẩm mẫu: đính kèm ghi chú và đọc lại có kiểm tra quyền

**Kịch bản đầu-cuối:** Tài khoản thử nghiệm `user-a` đính kèm `note.txt` chứa `chào` và một ký tự xuống dòng vào ghi chú `note-42`. Tệp có 6 byte UTF-8, giới hạn thử nghiệm là 8 byte, khối đọc là 3 byte. Ứng dụng ghi tệp bằng khóa mới, lưu metadata, trả nội dung cho chủ sở hữu và từ chối `user-b`. Mọi thao tác diễn ra trong thư mục tạm cục bộ, không có máy chủ hoặc tài khoản thật.

Lưu mã sau thành `demo_upload.py`, cạnh `upload_policy.py` ở mục 4. Đây là chương trình hoàn chỉnh ghép với lõi đã cho; tệp JSON chỉ mô phỏng nơi lưu metadata, không thay thế cơ sở dữ liệu có giao dịch của dịch vụ thật.

```python
import json
import tempfile
import uuid
from dataclasses import asdict
from pathlib import Path

from upload_policy import UploadPolicy, store_text_upload


def download(record: dict, *, user_id: str, storage: Path) -> bytes:
    if record["status"] != "READY" or record["owner_id"] != user_id:
        raise PermissionError("Attachment unavailable")
    # Khóa lấy từ metadata nội bộ, không lấy từ tên do người đọc cung cấp.
    return (storage / f"{record['storage_id']}.txt").read_bytes()


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory).resolve()
        inputs = base / "inputs"
        storage = base / "storage"
        inputs.mkdir()
        storage.mkdir()
        fixture = inputs / "note.txt"
        fixture.write_text("chào\n", encoding="utf-8", newline="")

        with fixture.open("rb") as source:
            stored = store_text_upload(
                source,
                display_name="note.txt",
                declared_media_type="text/plain",
                storage_root=storage,
                policy=UploadPolicy(max_file_bytes=8, read_chunk_bytes=3),
            )

        record = {
            "record_id": uuid.uuid4().hex,
            "owner_id": "user-a",
            "note_id": "note-42",
            "status": "READY",
            **asdict(stored),
        }
        metadata = base / "metadata.json"
        try:
            metadata.write_text(json.dumps(record), encoding="utf-8")
        except OSError:
            (storage / f"{stored.storage_id}.txt").unlink(missing_ok=True)
            raise

        # Chỉ cho đọc sau khi nơi lưu metadata đã ghi thành công.
        saved = json.loads(metadata.read_text(encoding="utf-8"))
        owner_content = download(saved, user_id="user-a", storage=storage)
        other_user_denied = False
        try:
            download(saved, user_id="user-b", storage=storage)
        except PermissionError:
            other_user_denied = True

        print(json.dumps({
            "status": saved["status"],
            "size_bytes": saved["size_bytes"],
            "owner_download": owner_content.decode("utf-8"),
            "other_user_denied": other_user_denied,
            "display_name_is_storage_key": (
                stored.display_name == f"{stored.storage_id}.txt"
            ),
        }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
```

Khi người học chạy `python demo_upload.py`, đầu ra mong đợi là một dòng JSON như sau; không cần cố định UUID để so sánh kết quả:

```json
{"display_name_is_storage_key": false, "other_user_denied": true, "owner_download": "chào\n", "size_bytes": 6, "status": "READY"}
```

**Phân tích thiết kế:**

1. Khóa ngẫu nhiên và tên hiển thị tách rời nên hai lượt có cùng tên không cần ghi đè đối tượng kho. `record_id` phục vụ tra cứu nghiệp vụ, `storage_id` chỉ phục vụ kho.
2. Trần 8 byte và khối 3 byte làm rõ việc đếm dung lượng nhị phân và giữ trạng thái giải mã qua các khối; không cần tệp lớn để kiểm chứng.
3. Bản ghi lưu cả chủ sở hữu và trạng thái, nên quyết định đọc dựa trên quyền và vòng đời thay vì chỉ dựa trên việc có biết mã hay không. Ví dụ chỉ có một chủ sở hữu; dịch vụ có chia sẻ phải tra quyền ghi chú hiện tại.
4. Việc ghi metadata nằm trong nhánh có bù trừ; lỗi ghi không được biến thành kết quả thành công. `read_bytes()` ở bước tải xuống chỉ minh họa với tệp tối đa 8 byte đã xác nhận, không phải đề xuất gom mọi lượt tải xuống vào RAM.

**Ngoại lệ và biên:** Với tệp rỗng, lõi báo `empty_file` và không có bản ghi được công bố; với `xin chao` đúng 8 byte, lõi chấp nhận. Nếu ghi metadata lỗi, chương trình cố xóa đối tượng vừa tạo rồi báo lỗi; nếu cả việc xóa cũng lỗi, ngoại lệ vẫn phải được lớp vận hành ghi nhận và lên lịch dọn lại như mục 5.2. JSON trong ví dụ không bảo đảm tính nguyên tử, ghi bền hoặc phục hồi sau tiến trình dừng; những yêu cầu đó cần thiết kế riêng khi thay bằng kho metadata thật.

## 8. Kiểm thử cục bộ bằng tệp văn bản nhỏ

Các kiểm tra dưới đây dùng thư mục tạm và những tệp thông thường. Ngưỡng chỉ 8 byte để quan sát nhánh vượt chính sách bằng một dòng văn bản 9 byte, không cần tạo tệp lớn. Các tên fixture đều do mã kiểm thử cố định, không phải ví dụ xử lý tên do khách hàng gửi thành đường dẫn.

Lưu đoạn sau thành `test_upload_policy.py`, cùng thư mục với `upload_policy.py`:

```python
import tempfile
import unittest
from pathlib import Path

from upload_policy import UploadPolicy, UploadRejected, store_text_upload


class TextUploadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.inputs = self.base / "inputs"
        self.storage = self.base / "storage"
        self.inputs.mkdir()
        self.storage.mkdir()
        self.policy = UploadPolicy(max_file_bytes=8, read_chunk_bytes=3)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def accept(self, name: str, content: str):
        fixture = self.inputs / name
        fixture.write_text(content, encoding="utf-8", newline="")
        with fixture.open("rb") as source:
            return store_text_upload(
                source,
                display_name=name,
                declared_media_type="text/plain; charset=utf-8",
                storage_root=self.storage,
                policy=self.policy,
            )

    def test_small_utf8_text(self) -> None:
        content = "chào\n"
        result = self.accept("note.txt", content)
        self.assertEqual(result.size_bytes, len(content.encode("utf-8")))
        self.assertRegex(result.storage_id, r"^[0-9a-f]{32}$")
        stored = self.storage / f"{result.storage_id}.txt"
        self.assertEqual(stored.read_bytes(), content.encode("utf-8"))
        self.assertEqual(result.display_name, "note.txt")

    def test_wrong_extension_is_rejected(self) -> None:
        with self.assertRaises(UploadRejected) as context:
            self.accept("note.csv", "ten\nLan\n")
        self.assertEqual(context.exception.code, "unsupported_name")
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_one_byte_above_tiny_limit_is_rejected(self) -> None:
        self.assertEqual(len("xin chao\n".encode("utf-8")), 9)
        with self.assertRaises(UploadRejected) as context:
            self.accept("note.txt", "xin chao\n")
        self.assertEqual(context.exception.code, "file_too_large")
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_exact_limit_is_accepted(self) -> None:
        result = self.accept("note.txt", "xin chao")
        self.assertEqual(result.size_bytes, 8)

    def test_same_display_name_has_independent_storage(self) -> None:
        first = self.accept("note.txt", "mot\n")
        second = self.accept("note.txt", "hai\n")
        self.assertNotEqual(first.storage_id, second.storage_id)
        self.assertEqual(len(list(self.storage.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
```

Mã minh họa dùng các API thư viện chuẩn có trong Python 3.10 trở lên. Khi thực hành, chạy bằng môi trường Python của dự án:

```bash
python -m unittest -v test_upload_policy.py
```

Kết quả mong đợi là năm ca kiểm thử thành công. Đây là kỳ vọng của bài tập, không phải một biên bản đã chạy trên mọi hệ thống.

### 8.1 Giải thích các ca kiểm thử

- `chào` cùng ký tự xuống dòng là 6 byte UTF-8. Khối đọc 3 byte làm một ký tự nhiều byte bị chia giữa hai lần đọc; tệp vẫn được nhận nhờ bộ giải mã tăng dần.
- `note.csv` là một tệp văn bản thông thường nhưng không đúng chính sách đuôi `.txt`; kho phải chưa có đối tượng nào.
- `xin chao` là 8 byte; thêm ký tự xuống dòng thành 9 byte. Ca thứ ba bị từ chối và không để lại tệp ghi dở, còn ca thứ tư chứng minh ngưỡng trên được tính bao gồm chính giá trị giới hạn.
- Hai lần tải cùng tên hiển thị tạo hai khóa khác nhau. Tên quen thuộc với người dùng không trở thành lệnh ghi đè trong kho.

Các ca trên kiểm tra lõi, chưa kiểm tra giới hạn HTTP, quyền người dùng hoặc sự phối hợp với cơ sở dữ liệu. Không suy ra endpoint đã an toàn chỉ từ việc bộ kiểm thử đơn vị đạt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ chặn tệp trên 64 KiB sau khi framework đã phân tích xong biểu mẫu | Bộ phân tích đã có thể dùng RAM hoặc kho tạm trước khi endpoint kiểm tra | Giữ trần tệp ở lõi và bổ sung trần body cùng giới hạn bộ phân tích trước endpoint; ghi rõ chủ sở hữu từng cấu hình |
| Đặt ngưỡng chuyển tệp tạm từ RAM xuống đĩa rồi coi đó là giới hạn tệp | Ngưỡng chỉ thay đổi nơi lưu, không xác định dung lượng tối đa được nhận | Cấu hình độc lập trần body, số phần và trần tệp; dùng fixture 8 byte và 9 byte để kiểm tra trần nghiệp vụ nhỏ |
| Dùng tên hiển thị đã kiểm tra làm tên đối tượng kho | Tên do người gửi chọn vẫn chi phối vị trí ghi và có thể trùng tên lần trước | Giữ tên hiển thị trong metadata; ghép kho cố định với UUID do máy chủ sinh và mở bằng `xb` |
| So `len(text)` với trần byte hoặc giải mã riêng từng khối | Số ký tự không bằng số byte; ký tự UTF-8 có thể nằm qua hai khối đọc | Đếm `len(chunk)` trên `bytes`, dùng incremental decoder và gọi `final=True` khi hết luồng |
| Trả tệp cho bất kỳ ai biết định danh hoặc công bố ngay sau khi ghi kho | Khó đoán mã không chứng minh quyền; kho và metadata có thể chưa nhất quán | Tra bản ghi, yêu cầu `READY` và kiểm tra quyền ghi chú hiện tại trước khi đọc khóa nội bộ |
| Bắt mọi ngoại lệ rồi trả `413`, không dọn phần ghi dở | Che khuất lỗi đĩa hoặc cơ sở dữ liệu, đồng thời để lại đối tượng không có bản ghi | Chỉ ánh xạ lỗi vượt trần sang `413`; lỗi vận hành dùng `500` hoặc `503`, kèm bù trừ và theo dõi việc dọn lại |

## Bài thực hành

Làm từng bài trong ứng dụng hoặc bộ kiểm thử cục bộ độc lập, dùng tài khoản giả và thư mục tạm mới cho mỗi bài. Chỉ dùng văn bản thông thường; không dùng hệ thống thật, tệp nén hoặc tệp lớn. Các ngưỡng nhỏ dưới đây là dữ kiện kiểm thử, không phải cấu hình sản xuất.

1. **Endpoint có hai trần riêng.** Đầu vào là một phần tệp `note.txt`, loại `text/plain`, nội dung `ok` và xuống dòng (3 byte). Đặt trần tệp 8 byte và body 1.024 byte; dùng fixture multipart bình thường đã đo tổng body không quá 1.024 byte. Đầu ra yêu cầu: endpoint trả `201`, định danh bản ghi và `size_bytes=3`, không trả đường dẫn; kèm bảng chỉ ra lớp kiểm soát body và lớp kiểm soát tệp.
2. **Metadata và trạng thái.** Đầu vào là người dùng giả `user-a`, ghi chú `note-42` thuộc người đó và `note.txt` chứa `mot` cùng xuống dòng (4 byte). Thiết kế bản ghi cho luồng `RECEIVING → VALIDATED → READY`. Đầu ra yêu cầu: danh sách trường metadata, điều kiện cho từng chuyển trạng thái và ba kiểm tra chứng minh tải xuống chỉ thành công ở `READY` khi đúng chủ sở hữu.
3. **Quyền đọc giữa hai tài khoản.** Có hai bản ghi `READY`: `record-a` gắn ghi chú của `user-a`, `record-b` gắn ghi chú của `user-b`; mỗi kho chứa văn bản `ok` (2 byte). Quyền ghi chú chỉ cấp cho chủ sở hữu tương ứng. Đầu ra yêu cầu: ma trận bốn lượt đọc của hai tài khoản và kiểm tra tự động cho kết quả cho phép hoặc từ chối; cả hai trường hợp từ chối không được trả byte nội dung.
4. **Lỗi ghi kho có kiểm soát.** Dùng tệp `note.txt` chứa `chao` cùng xuống dòng (5 byte), trần 8 byte, khối đọc 3 byte; đối tượng kho giả được cấu hình báo `OSError` ở lần ghi thứ hai. Đầu ra yêu cầu: ca kiểm thử chứng minh API không trả thành công, metadata không chuyển `READY`, luồng được đóng và phần đã tạo được dọn hoặc có công việc dọn lại quan sát được. Không làm đầy đĩa để tạo lỗi thật.
5. **Lỗi lưu metadata sau khi ghi tệp.** Dùng tệp `note.txt` chứa `ok` (2 byte) và đối tượng cơ sở dữ liệu giả luôn báo lỗi commit. Cho phép giữ chỗ quota 8 byte trước khi nhận. Đầu ra yêu cầu: bảng bước bù trừ và ca kiểm thử chứng minh không trả `201`, không có bản ghi `READY`, quota giữ chỗ được giải phóng; nếu xóa tệp giả lập thất bại thì phải ghi nhận việc dọn lại bằng định danh nội bộ.
6. **Nghiệm thu nhiều lớp.** Lập cấu hình thử nghiệm với body 1.024 byte, đúng một phần tệp, trần tệp 8 byte và tối đa hai lượt đang hoạt động của tài khoản giả. Dùng `note.txt` chứa `xin chao` (8 byte) và biến thể thêm xuống dòng (9 byte); cả hai biểu mẫu phải có tổng body dưới 1.024 byte. Đầu ra yêu cầu: ma trận kiểm tra cho proxy, lớp body, bộ phân tích, lõi và quota; nêu kết quả hai tệp, bằng chứng cấu hình mỗi lớp và cách kiểm tra hai giữ chỗ bằng đối tượng giả. Không tạo tải đồng thời thật để thử giới hạn.

**Tự đối chiếu:** trường hợp thành công phải có cả đối tượng kho hợp lệ và metadata có quyền sở hữu; trường hợp thất bại không có tệp được công bố. Nếu kiểm tra HTTP trả `413` trước khi vào lõi, phải vẫn xác định được lớp nào đã từ chối qua log hoặc mã yêu cầu, không cần ghi lại nội dung body.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Endpoint hai trần:** proxy và lớp body chặn tổng 1.024 byte trước bộ phân tích; lõi đếm riêng tối đa 8 byte. Fixture có 3 byte tệp và body nằm trong trần nên được nhận, trả `201` với mã bản ghi và kích thước 3. Phải đóng luồng do bộ phân tích cấp sau khi dùng. Tổng body lớn hơn tệp vì có phần bao biểu mẫu, nên không đặt hai trần bằng nhau một cách máy móc.
2. **Metadata:** tối thiểu có mã bản ghi, `owner_id`, `note_id`, `storage_id`, `display_name`, `size_bytes`, loại đã xác nhận, trạng thái và thời điểm cập nhật; có thể lưu thêm SHA-256. `RECEIVING` chỉ giữ chỗ, `VALIDATED` có kết quả lõi hợp lệ, `READY` chỉ có sau khi metadata lưu thành công và xử lý bắt buộc đã hoàn tất. Ba ca cùng `user-a` lần lượt yêu cầu đọc ở ba trạng thái: hai ca đầu không trả nội dung, ca cuối trả 4 byte. Kiểm tra trạng thái ngăn đọc tệp chưa công bố.
3. **Ma trận quyền:** `user-a/record-a` và `user-b/record-b` trả `200` cùng 2 byte; hai ô chéo trả `403` hoặc `404` nhất quán theo hợp đồng và không có nội dung tệp. Mỗi ca phải thực hiện tra quyền ghi chú, không chỉ so sự tồn tại của mã. Đây là kiểm thử tích hợp quyền, không được thay bằng ca chỉ kiểm tra UUID khác nhau.
4. **Lỗi kho:** đặt điểm thay thế đối tượng ghi tại adapter hoặc dùng mock có phạm vi trong bộ kiểm thử để lần ghi thứ hai báo lỗi. Sau khối đọc thứ nhất, đã có đối tượng được tạo; lỗi tiếp theo phải đóng luồng và kích hoạt dọn dẹp. Spy xác nhận thao tác xóa được gọi; nếu giả lập cả lỗi xóa thì xác nhận bản ghi công việc dọn lại. API trả lỗi vận hành, không trả `413`, vì 5 byte vẫn nằm trong trần.
5. **Lỗi metadata:** thứ tự bù trừ là hủy kết quả công bố, xóa tệp vừa tạo hoặc xếp việc dọn lại, rồi giải phóng giữ chỗ 8 byte; đánh dấu thất bại nếu hệ thống lưu vết. Mock commit chứng minh tệp có thể đã tồn tại nhưng không có bản ghi `READY`. Ca xóa lỗi ghi mã bản ghi hoặc khóa kho và mã lỗi, không ghi nội dung hay đường dẫn đầy đủ. Quota không được tiếp tục tính một giữ chỗ đã thất bại.
6. **Nghiệm thu nhiều lớp:** cả hai body đều hợp lệ theo trần 1.024 byte, một phần tệp đúng hợp đồng; tệp 8 byte được nhận, tệp 9 byte bị lõi từ chối và phần ghi dở được dọn. Bảng nghiệm thu ghi bằng chứng cấu hình body sớm, giới hạn bộ phân tích và kết quả lõi thành các hàng riêng. Với kho quota giả, hai giữ chỗ đang hoạt động được cấp theo chính sách, lượt tiếp theo bị từ chối và sau một lần giải phóng có thể cấp lại. Kiểm tra tuần tự trên đối tượng giả cùng rà soát cập nhật có điều kiện hoặc giao dịch, không suy ra tính nguyên tử chỉ từ phép đếm trong bộ nhớ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng một giới hạn duy nhất cho tổng body và dữ liệu tệp?
2. Ngưỡng chuyển dữ liệu biểu mẫu từ RAM xuống đĩa có phải là giới hạn dung lượng được chấp nhận không?
3. Tại sao `Content-Type: text/plain` và SHA-256 không đủ để kết luận nội dung có thể được sử dụng tùy ý?
4. Điều gì xảy ra nếu một ký tự UTF-8 nằm qua hai khối đọc, và vì sao vẫn cần `final=True` ở cuối?
5. Tại sao sinh UUID không thay thế kiểm tra quyền tải xuống và điều kiện `READY`?
6. Chuyển mã ghi tệp chặn sang nhóm worker của ASGI đã giải quyết những giới hạn nào, và còn thiếu những gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Body bao gồm cả dữ liệu tệp, ranh giới và metadata biểu mẫu, nên cần trần tổng độc lập với trần từng tệp. Trần tổng phải có trước bộ phân tích, còn lõi vẫn đếm byte tệp để thực thi hợp đồng nghiệp vụ.
2. Không. Ngưỡng đó chỉ quyết định nơi giữ dữ liệu; quá ngưỡng RAM có thể tiếp tục ghi đĩa. Vẫn cần giới hạn tổng body, số phần, metadata và tệp cụ thể.
3. `Content-Type` do người gửi khai báo, còn hàm băm chỉ giúp đối chiếu tính nhất quán byte. Kiểm tra nội dung vẫn cần theo loại đã cho phép, và văn bản hợp lệ vẫn phải được xử lý như dữ liệu, không diễn giải thành HTML, mã lệnh hoặc truy vấn.
4. Bộ giải mã tăng dần giữ lại phần ký tự chưa đủ byte cho lần đọc sau, tránh từ chối một văn bản hợp lệ. `final=True` yêu cầu xác nhận không còn phần mã hóa chưa hoàn chỉnh khi hết luồng.
5. UUID phân biệt đối tượng và giảm trùng mã, không chứng minh người đọc được cấp quyền hoặc quá trình công bố đã hoàn tất. Metadata, trạng thái và quyền trên ghi chú hiện tại mới là căn cứ trả nội dung.
6. Nhóm worker phù hợp giúp thao tác chặn không chạy trực tiếp trên event loop. Nó không tự đặt trần byte, thời gian, số tác vụ, dung lượng tạm hoặc cơ chế hủy và dọn dẹp; những điều này vẫn phải được giới hạn và phân công rõ ở lớp gọi cùng hạ tầng.

</details>

## Checklist trước khi xuất bản

Trước khi đưa endpoint vào dịch vụ WSGI hoặc ASGI thực tế, có thể dùng danh sách sau để trao đổi giữa người viết ứng dụng và người vận hành:

- [ ] Hợp đồng xác định chính xác số tệp, loại được nhận, cách tính byte và phản hồi lỗi.
- [ ] Tổng body bị giới hạn trước bước phân tích biểu mẫu; không chỉ kiểm tra `Content-Length`.
- [ ] Bộ phân tích có giới hạn số phần, metadata, RAM và vị trí lưu tạm.
- [ ] Tên hiển thị không quyết định đường dẫn hay khóa lưu; khóa do máy chủ sinh và thao tác ghi không ghi đè.
- [ ] Kho riêng không có vai trò phục vụ tài nguyên công khai hay thực thi mã.
- [ ] Xác thực và quyền trên đối tượng nghiệp vụ được kiểm tra khi gửi lẫn khi tải xuống.
- [ ] Quota tính cả phần đang giữ chỗ và được cập nhật nhất quán khi có yêu cầu đồng thời.
- [ ] Tệp chưa hoàn tất không thể được tải xuống chỉ bằng cách biết định danh.
- [ ] Lỗi ghi kho, lỗi cơ sở dữ liệu và ngắt xử lý có đường dọn dẹp hoặc khôi phục rõ ràng.
- [ ] Tác vụ nền nhận định danh nội bộ, có quyền tối thiểu và không tự mở rộng loại nội dung được phép.
- [ ] Có chỉ số về số byte, lý do từ chối, dung lượng tạm và việc dọn dẹp thất bại, không ghi nội dung nhạy cảm.
- [ ] Kiểm thử đơn vị, kiểm thử tích hợp quyền và kiểm tra cấu hình triển khai được xem là ba lớp bằng chứng khác nhau.

Điểm cốt lõi là giữ quyền quyết định ở phía máy chủ: máy chủ chọn chính sách loại và kích thước, máy chủ sinh định danh lưu trữ, metadata quyết định ai được đọc. Đọc theo khối giải quyết một phần bài toán bộ nhớ; giới hạn sớm bảo vệ khâu tiếp nhận; kho riêng và kiểm tra quyền bảo vệ vòng đời sau khi tệp đã được nhận. Chỉ khi các lớp này phối hợp, chức năng tải lên mới trở thành một phần có thể kiểm soát của ứng dụng Python.

## Tài liệu tham khảo

- [OWASP Cheat Sheet Series — File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): Tra cứu chính sách loại tệp, tên do ứng dụng sinh, vị trí kho riêng, quyền và giới hạn tải lên hoặc tải xuống. Trong bài này chỉ áp dụng nhánh văn bản UTF-8 hẹp, không mở rộng sang định dạng phức tạp.
- [Python — codecs](https://docs.python.org/3/library/codecs.html): Tra cứu `getincrementaldecoder`, trạng thái giải mã qua nhiều khối và ý nghĩa của `decoder.decode(data, final=True)` khi kết thúc luồng.
- [Python — pathlib](https://docs.python.org/3/library/pathlib.html): Tra cứu thao tác `Path.resolve`, `Path.open`, `Path.unlink` và hành vi lỗi khi kho không sẵn sàng; đối chiếu với phiên bản Python của dự án.
