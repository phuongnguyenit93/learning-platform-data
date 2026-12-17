# Tải lên, tải xuống và truyền dữ liệu lớn qua API

> **Trọng tâm bài học:** Thiết kế đường truyền có bộ đệm hữu hạn, từ nhận byte đến công bố tệp và tải xuống đúng phiên bản. **Nguyên tắc cốt lõi:** Mọi bước phải có giới hạn tài nguyên, chủ sở hữu chịu trách nhiệm dọn dẹp và điều kiện chuyển sang `READY` kiểm chứng được; streaming không thay thế phân quyền hay kiểm tra toàn vẹn.

## Mục tiêu học tập

- Phân biệt chunk trong Python, khung truyền HTTP và multipart upload của kho đối tượng.
- Tính ngân sách bộ đệm và xác định giới hạn byte, thời gian, đồng thời ở từng tầng triển khai.
- Thiết kế vòng đời staging, kiểm tra, công bố và dọn dữ liệu lỗi mà không tạo tệp `READY` giả.
- Áp dụng lõi sao chép hữu hạn và checksum vào một ví dụ Python với fixture vài byte.
- Kiểm chứng hợp đồng tải xuống, tiếp tục truyền, phân quyền và đóng tài nguyên khi bị ngắt.

Một API nhận tài liệu hoặc xuất báo cáo cần làm nhiều hơn việc gọi `read()` rồi trả về `bytes`. Khi dữ liệu tăng lên, vấn đề chuyển từ định dạng phản hồi sang quản lý tài nguyên: bộ nhớ, ổ đĩa tạm, kết nối, thời gian chờ và trạng thái xử lý. Một lần truyền bị ngắt cũng không được làm xuất hiện tệp hoàn chỉnh giả hoặc bản ghi cơ sở dữ liệu trỏ đến dữ liệu chưa sẵn sàng.

Trong ứng dụng Python, thiết kế này liên quan cả công cụ dòng lệnh phía khách, API web, cơ sở dữ liệu lưu metadata, kho tệp, tác vụ nền và máy chủ WSGI hoặc ASGI. Bài học tập trung vào ranh giới giữa các thành phần đó. Các đoạn Python minh họa dùng thư viện chuẩn, dữ liệu mẫu rất nhỏ và không phải một máy chủ HTTP hoàn chỉnh.

Sau bài học, bạn cần giải thích được dữ liệu được giữ ở đâu trong từng bước; chọn được cách truyền phù hợp; đặt giới hạn có thể cưỡng chế; và thiết kế được đường đi từ tệp đang truyền đến tệp có thể tải xuống một cách an toàn.

## 1. “Dữ liệu lớn” là một bài toán ngân sách

Một tệp không cần lớn hơn RAM của máy mới gây vấn đề. Tệp 20 MiB được đọc toàn bộ vào bộ nhớ trong 100 yêu cầu đồng thời đã có thể chiếm gần 2 GiB, chưa kể các bản sao khi phân tích cú pháp hoặc tạo phản hồi.

Có thể bắt đầu bằng hai mô hình đơn giản:

```text
Đọc toàn bộ:
    RAM tăng theo số yêu cầu đồng thời × kích thước mỗi nội dung

Truyền có bộ đệm hữu hạn:
    RAM tăng theo số luồng hoạt động × tổng bộ đệm trên mỗi luồng
```

Ví dụ, 40 luồng, mỗi luồng có **một** bộ đệm 64 KiB, dùng tổng cộng 2,5 MiB cho đúng các bộ đệm đó. Đây không phải tổng RAM của tiến trình. Máy chủ, TLS, bộ phân tích multipart, thư viện lưu trữ và hàng đợi đều có thể có bộ đệm riêng.

Cần xác định ít nhất các ngân sách sau:

| Tài nguyên | Giới hạn cần quyết định | Cách theo dõi |
| --- | --- | --- |
| Một tệp | Số byte tối đa được chấp nhận | Đếm byte khi đọc |
| Một yêu cầu multipart | Tổng byte, số phần, số tệp, độ dài trường | Giới hạn ở parser và tầng ứng dụng |
| RAM | Kích thước chunk, số chunk chờ, số luồng | Bộ nhớ tiến trình, độ sâu hàng đợi |
| Ổ đĩa | Vùng tạm, vùng cách ly, vùng chính thức | Dung lượng còn lại, hạn mức theo chủ sở hữu |
| Thời gian | Chờ kết nối, chờ dữ liệu, tổng thời gian | Timeout và thời lượng thực tế |
| Đồng thời | Số lượt truyền theo người dùng và toàn hệ thống | Bộ đếm kết nối hoặc suất truyền |
| Dữ liệu xử lý | Số bản ghi, kích thước mỗi bản ghi, đầu ra sau giải nén | Đếm trong quá trình xử lý |

`Content-Length` có ích để từ chối sớm một yêu cầu khai báo vượt giới hạn, nhưng không thay thế bộ đếm thực tế. Một yêu cầu có thể không có trường này; với multipart, độ dài toàn thân còn bao gồm các phần mô tả và ranh giới phân tách. Không được dùng kích thước do phía khách khai báo để ghi nhận dung lượng đã sử dụng.

Nếu cho phép nén đầu vào hoặc nhận định dạng chứa nhiều tệp, phải giới hạn cả dữ liệu đầu vào lẫn dữ liệu sau giải mã, số mục và chi phí xử lý. Nếu không có nhu cầu, từ chối kiểu đóng gói đó sẽ dễ vận hành hơn. Không cần tạo dữ liệu bất thường để kiểm thử các giới hạn: các fixture vài byte và các bộ đếm giả lập là đủ cho kiểm thử logic.

## 2. Chọn đường truyền trước khi viết endpoint

### 2.1. Ba phương án phổ biến

| Phương án | Phù hợp khi | Điểm cần quản lý |
| --- | --- | --- |
| `multipart/form-data` qua API | Gửi tệp cùng vài trường metadata, biểu mẫu trình duyệt | Parser, số phần, tổng dung lượng và vùng spool |
| Thân nhị phân trực tiếp | Một nội dung có metadata được tạo riêng hoặc truyền qua header phù hợp | Đóng khung yêu cầu, đếm byte, chính sách loại nội dung |
| Truyền trực tiếp đến object storage | Tệp lớn, nhiều lượt truyền, cần tách băng thông khỏi web worker | Quyền tạm thời, phiên tải lên, xác minh kết quả và dọn phần bỏ dở |

Không nên nhúng tệp nhị phân lớn trong JSON bằng Base64 nếu không có lý do giao thức cụ thể. Mã hóa này thường cần `4 × ceil(n / 3)` ký tự cho `n` byte gốc, chưa tính JSON; việc giải mã và tạo chuỗi còn có thể tạo thêm bản sao trong RAM.

Với tệp vừa và ít lượt truyền, đi qua API có thể là lựa chọn đơn giản nhất. Khi chi phí băng thông hoặc số kết nối bắt đầu chi phối ứng dụng, tách đường truyền dữ liệu khỏi đường điều khiển thường hợp lý hơn.

```text
Đường điều khiển:
    Khách → API Python → metadata, quyền, trạng thái, tác vụ

Đường dữ liệu trực tiếp:
    Khách ↔ kho đối tượng riêng tư
```

Đi trực tiếp đến kho đối tượng không có nghĩa là bỏ qua API. API vẫn quyết định ai được tải lên, hạn mức nào áp dụng, đối tượng thuộc ai và khi nào đối tượng được công bố.

### 2.2. Đừng nhầm ba nghĩa của “chia phần”

- **Chunk trong mã Python** là một khối byte mà vòng lặp đang xử lý. Kích thước này do mã hoặc thư viện lựa chọn.
- **Khung truyền của HTTP** thuộc tầng giao thức. Máy chủ xử lý khung mạng trước khi đưa thân yêu cầu cho ứng dụng. Ứng dụng không được giả định một lần đọc tương ứng với một gói mạng.
- **Multipart upload của kho đối tượng** chia một đối tượng thành các phần có định danh để tải độc lập rồi hoàn tất. Nó khác biểu mẫu `multipart/form-data`.

Một endpoint đọc theo chunk vẫn có thể không hỗ trợ tiếp tục tải lên. Khả năng tiếp tục cần trạng thái phiên và quy tắc xác minh riêng.

## 3. Thiết kế vòng đời tải lên

### 3.1. Tách “đã nhận” khỏi “được phép sử dụng”

Một vòng đời có thể là:

```mermaid
flowchart LR
    C["CREATED: giữ phiên và hạn mức"] --> R["RECEIVING: nhận và đếm byte"]
    R --> S["STAGED: đóng tệp và lưu checksum"]
    S --> P["PROCESSING: kiểm tra nội dung"]
    P --> D["READY: cho phép tải có phân quyền"]
    R --> F["FAILED: ghi nhận lỗi và dọn tạm"]
    P --> X["REJECTED: không công bố và dọn dữ liệu"]
    C --> E["EXPIRED: thu hồi phiên hết hạn"]
    R --> E
```

- `RECEIVING`: còn đang nhận byte; không có đường tải xuống công khai.
- `STAGED`: đã nhận đủ, đã lưu kích thước và checksum, nhưng chưa đủ điều kiện sử dụng.
- `PROCESSING`: tác vụ nền kiểm tra hoặc chuyển đổi nội dung.
- `READY`: dữ liệu và metadata nhất quán, chủ thể có quyền mới được tải xuống.
- Trạng thái kết thúc khác phải có chính sách thu hồi hạn mức và xóa dữ liệu tạm.

Thanh tiến độ đạt 100% ở phía khách chỉ cho biết phần truyền mà phía khách đo đã xong. Nó không chứng minh kiểm tra nội dung hoặc giao dịch metadata đã hoàn thành.

Một hợp đồng đơn giản cho tải lên qua ứng dụng có thể quy định:

```text
POST /files                 Nhận một tệp; trả metadata hoặc trạng thái xử lý
GET  /files/{file_id}        Đọc metadata và trạng thái
GET  /files/{file_id}/content Chỉ tải nội dung khi trạng thái READY và có quyền
```

Nếu cần xử lý nền, phản hồi ban đầu nên có `file_id`, `state` và đường dẫn kiểm tra trạng thái. Đừng bắt khách giữ kết nối chỉ để chờ chuyển đổi tài liệu mất nhiều phút.

### 3.2. Thứ tự xử lý một yêu cầu

1. Xác thực người gửi, kiểm tra quyền và hạn mức trước khi nhận nhiều dữ liệu nếu tầng triển khai cho phép.
2. Kiểm tra loại yêu cầu và thông tin khai báo. Từ chối sớm nội dung vượt chính sách đã biết.
3. Giữ một suất truyền và dự trữ dung lượng phù hợp, tránh nhiều yêu cầu cùng thấy một hạn mức còn trống.
4. Đọc từng khối hữu hạn, đếm byte thực tế, ghi vào vùng tạm riêng tư và cập nhật checksum.
5. Khi kết thúc hợp lệ, đóng tệp, lưu số byte thực nhận và kết quả toàn vẹn.
6. Kiểm tra nội dung theo nghiệp vụ, hoặc đưa công việc vào hàng đợi có giới hạn.
7. Chuyển sang `READY` khi cả dữ liệu và metadata đã sẵn sàng.
8. Trong mọi nhánh lỗi, giải phóng suất truyền, dọn phần tạm và cập nhật trạng thái.

Một bộ đếm trong RAM của từng worker không đủ để cưỡng chế hạn mức toàn hệ thống khi có nhiều tiến trình hoặc nhiều máy. Cần một cơ chế dùng chung, chẳng hạn giao dịch cơ sở dữ liệu hoặc bộ điều phối suất truyền. Hạn mức theo người dùng cũng cần được áp dụng trên tổng các phiên đang hoạt động.

### 3.3. Tên tệp và loại nội dung là metadata chưa đáng tin

Không ghép `filename` do khách gửi với thư mục lưu trữ. Dùng khóa nội bộ do máy chủ sinh, còn tên hiển thị được lưu riêng sau khi kiểm tra độ dài và ký tự cho phép. Tương tự, không dùng `file_id` trong URL như một đường dẫn trực tiếp trên ổ đĩa; tra bản ghi rồi kiểm tra quyền sở hữu.

`Content-Type`, phần mở rộng và tên tệp chỉ là dấu hiệu. Loại nội dung cần được xác minh theo danh sách được phép và bộ phân tích phù hợp với nghiệp vụ. Một tệp được lưu thành công chưa chắc đã hợp lệ để đưa cho bộ chuyển đổi hoặc để trình duyệt hiển thị trực tiếp.

Vùng tạm và vùng cách ly không nên nằm dưới thư mục web phục vụ tĩnh. Tác vụ phân tích cần hạn chế thời gian, bộ nhớ, quyền hệ thống và quyền truy cập mạng theo nhu cầu thực tế. Nếu dùng cookie để xác thực yêu cầu thay đổi dữ liệu, áp dụng bảo vệ CSRF phù hợp; cấu hình CORS không thay thế xác thực hoặc phân quyền.

## 4. Ví dụ hoàn chỉnh: nhận, kiểm tra và tải lại tệp sáu byte

**Bối cảnh và đầu vào:** Một công cụ Python nội bộ nhận thông điệp văn bản của chủ sở hữu `user-a`, lưu staging riêng tư rồi cho chính người đó tải lại. Ca mẫu chỉ chấp nhận nội dung `b"hello\n"` dài 6 byte, giới hạn tệp là 6 byte; `b"abcdefg"` dài 7 byte là fixture trơ kiểm tra nhánh vượt giới hạn. Không có yêu cầu mạng, dữ liệu nén hoặc tệp lớn.

**Sản phẩm đầu ra:** Chương trình dòng lệnh xác nhận staging đã đóng, kiểm tra nội dung trước `READY`, tải lại đúng 6 byte với checksum khớp, từ chối người không sở hữu và không để lại tệp staging sau khi hoàn tất. Ba khối Python ở mục 4, 4.1 và 4.3 hợp thành một tệp chạy độc lập; mục 4.2 giải thích cách tích hợp vào dịch vụ web thực tế.

Tách logic truyền byte khỏi framework giúp kiểm thử mà không cần khởi động máy chủ hay tạo tệp lớn. Hàm dưới đây có hợp đồng hẹp:

- `source` là luồng nhị phân chặn, hỗ trợ `read(n)` và trả tối đa `n` byte.
- `destination` là đích nhị phân chặn, hỗ trợ ghi một phần hoặc ghi đầy đủ.
- `max_bytes` là giới hạn nội dung tệp, không phải giới hạn toàn multipart.
- Hàm không đóng hai luồng và không triển khai timeout mạng. Bên gọi chịu trách nhiệm sở hữu tài nguyên.

```python
from dataclasses import dataclass
import hashlib
from typing import BinaryIO


class UploadTooLarge(ValueError):
    pass


@dataclass(frozen=True)
class TransferSummary:
    size_bytes: int
    sha256_hex: str


def write_all(destination: BinaryIO, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = destination.write(view)
        if written is None or written <= 0 or written > len(view):
            raise OSError("destination did not make valid progress")
        view = view[written:]


def copy_limited(
    source: BinaryIO,
    destination: BinaryIO,
    *,
    max_bytes: int,
    chunk_size: int = 64 * 1024,
) -> TransferSummary:
    if max_bytes < 0:
        raise ValueError("max_bytes must be non-negative")
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    total = 0
    digest = hashlib.sha256()

    while True:
        # Đọc thêm nhiều nhất một byte ngoài ngân sách để nhận ra vượt ngưỡng.
        read_size = min(chunk_size, max_bytes - total + 1)
        chunk = source.read(read_size)
        if chunk == b"":
            break
        if len(chunk) > max_bytes - total:
            raise UploadTooLarge("file exceeds configured limit")

        write_all(destination, chunk)
        digest.update(chunk)
        total += len(chunk)

    return TransferSummary(total, digest.hexdigest())
```

Bộ nhớ của vòng lặp không tăng theo toàn bộ kích thước tệp. Nó vẫn phụ thuộc vào việc nguồn thực sự tôn trọng `read(n)` và vào bộ đệm của nguồn, đích, máy chủ. Đây không phải cách giới hạn một đối tượng `bytes` lớn đã được framework nạp sẵn.

Nếu lỗi xảy ra sau một số lần ghi, đích có thể chứa một tiền tố của nội dung. Bên gọi phải bỏ phần tạm đó, không công bố nó. Checksum chỉ được trả về sau khi đọc hết nội dung hợp lệ; nó không biến một thao tác ghi dở thành giao dịch nguyên tử.

### 4.1. Lưu vào vùng tạm có sở hữu rõ ràng

```python
from dataclasses import dataclass
from pathlib import Path
import tempfile
from typing import BinaryIO


@dataclass(frozen=True)
class StagedUpload:
    path: Path
    summary: TransferSummary


def stage_upload(
    source: BinaryIO,
    staging_directory: Path,
    *,
    max_bytes: int,
) -> StagedUpload:
    # Thư mục đã tồn tại, là cấu hình tin cậy, chỉ dịch vụ được ghi.
    staged_path = None
    completed = False
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=staging_directory,
            prefix="incoming-",
            suffix=".part",
            delete=False,
        ) as destination:
            staged_path = Path(destination.name)
            summary = copy_limited(
                source,
                destination,
                max_bytes=max_bytes,
            )
            destination.flush()

        completed = True
        return StagedUpload(staged_path, summary)
    finally:
        if not completed and staged_path is not None:
            staged_path.unlink(missing_ok=True)
```

Đoạn này dùng chung các định nghĩa ở ví dụ trước. Thành công chỉ tạo **tệp staging đã đóng**, không tự tạo bản ghi `READY`. Bên gọi nhận quyền sở hữu `path` và phải chuyển tiếp hoặc xóa nó. Không trả đường dẫn nội bộ này cho khách.

Các điểm cần hoàn thiện khi tích hợp:

- `flush()` và đóng tệp không đồng nghĩa với cam kết bền vững qua mất điện. Nếu nghiệp vụ yêu cầu độ bền mức đó, phải thiết kế việc đồng bộ dữ liệu và thư mục theo hệ thống lưu trữ, thay vì coi ví dụ này là đủ.
- Dọn trong `finally` không chạy được sau mọi kiểu dừng tiến trình. Cần công việc định kỳ đối chiếu tệp tạm quá hạn với các phiên còn sống. Dùng lease hoặc heartbeat để không xóa nhầm phiên đang truyền.
- Xóa thất bại cần được ghi nhận và đưa vào cơ chế thử lại; không được âm thầm tính rằng dung lượng đã được thu hồi.
- Không di chuyển tệp staging sang nơi công khai chỉ vì vòng sao chép đã kết thúc. Bước kiểm tra và công bố vẫn phải thực hiện.

Nếu dùng `SpooledTemporaryFile`, `max_size` là ngưỡng chuyển từ bộ nhớ sang ổ đĩa, **không phải giới hạn tải lên**. Việc gọi `fileno()` cũng có thể khiến dữ liệu được chuyển ra đĩa. Do đó vẫn cần đếm byte và quản lý dung lượng vùng tạm riêng. [Tài liệu `tempfile` của Python](https://docs.python.org/3.12/library/tempfile.html).

### 4.2. Kết nối lõi này với WSGI hoặc ASGI

| Môi trường | Cách tích hợp | Điều phải tránh |
| --- | --- | --- |
| WSGI đồng bộ | Đọc luồng thân yêu cầu do framework/server cung cấp theo giới hạn đã cấu hình | Đọc tùy ý từ socket hoặc cho rằng đọc đến EOF luôn an toàn với mọi `wsgi.input` |
| ASGI | Nhận dữ liệu tăng dần, chờ đích ghi xong rồi nhận tiếp | Gọi hàm sao chép chặn ngay trong event loop |
| Parser multipart | Lấy từng tệp hoặc luồng phần theo API của parser | Cho rằng handler chạy trước khi parser nhận hoặc spool hết thân |
| Kho đối tượng | Dùng API/SDK có cơ chế truyền và giới hạn đồng thời rõ ràng | Để SDK tự gom toàn bộ dữ liệu hoặc tạo số tác vụ không giới hạn |

Đối với ASGI, thân yêu cầu đến qua các sự kiện `http.request`, với `more_body` cho biết còn dữ liệu hay không; ngắt kết nối có thể được báo bằng `http.disconnect`. Kích thước mỗi sự kiện không do vòng lặp ứng dụng tự quyết định. Vì vậy, giới hạn tại gateway/server vẫn cần thiết ngay cả khi ứng dụng đếm byte. [Đặc tả HTTP của ASGI](https://asgi.readthedocs.io/en/stable/specs/www.html).

Không truyền trực tiếp một nguồn bất đồng bộ vào `copy_limited`. Cần bộ sao chép bất đồng bộ tương ứng, hoặc chuyển toàn bộ công việc đồng bộ phù hợp sang nhóm thread có giới hạn. Phải kiểm tra quy tắc của thư viện khi hủy tác vụ: hủy coroutine chờ một thread không đảm bảo thread đó đã dừng. Chỉ xóa tệp sau khi bên ghi không còn sử dụng nó.

Khi từ chối giữa chừng, ứng dụng cần tuân thủ cơ chế kết thúc hoặc tiêu thụ phần thân còn lại của server/framework. Không tự viết xử lý khung HTTP để giữ lại kết nối; cấu hình và kiểm thử hành vi đóng kết nối ở tầng triển khai.

### 4.3. Ghép thành chương trình và kiểm tra đầu ra

Lưu ba khối mã Python của mục 4, 4.1 và khối dưới đây **theo đúng thứ tự** vào `transfer_demo.py`, rồi chạy `python transfer_demo.py` trong môi trường Python 3.12. Không cần cài thư viện ngoài. Đây là mô hình một tiến trình: metadata trong RAM và bước kiểm tra chạy đồng bộ để thấy rõ vòng đời, không thay thế cơ sở dữ liệu, xác thực hoặc hàng đợi của dịch vụ thật.

```python
import io


def download_demo(record, staged, requester, destination):
    # requester là danh tính đã được xác thực bởi tầng gọi trong ứng dụng thật.
    if requester != record["owner_id"]:
        raise PermissionError("not the file owner")
    if record["state"] != "READY":
        raise ValueError("file is not ready")
    with staged.path.open("rb") as source:
        summary = copy_limited(
            source, destination,
            max_bytes=record["size_bytes"], chunk_size=2,
        )
    if (summary.size_bytes != record["size_bytes"]
            or summary.sha256_hex != record["sha256_hex"]):
        raise ValueError("download integrity check failed")


def main():
    with tempfile.TemporaryDirectory(prefix="transfer-demo-") as root:
        directory = Path(root)
        staged = stage_upload(io.BytesIO(b"hello\n"), directory, max_bytes=6)
        record = {
            "file_id": "demo-v1",
            "owner_id": "user-a",
            "state": "STAGED",
            "size_bytes": staged.summary.size_bytes,
            "sha256_hex": staged.summary.sha256_hex,
        }
        try:
            print(record["state"], record["size_bytes"])
            record["state"] = "PROCESSING"
            with staged.path.open("rb") as source:
                # Quy tắc nghiệp vụ riêng cho thông điệp mẫu sáu byte.
                accepted = source.read(7) == b"hello\n"
            if not accepted:
                record["state"] = "REJECTED"
                raise ValueError("unexpected demo message")
            record["state"] = "READY"
            destination = io.BytesIO()  # Chỉ chứa fixture tối đa sáu byte.
            download_demo(record, staged, "user-a", destination)
            assert destination.getvalue() == b"hello\n"
            print(record["state"], repr(destination.getvalue()))
            try:
                download_demo(record, staged, "user-b", io.BytesIO())
            except PermissionError:
                print("OTHER_OWNER_DENIED")
        finally:
            staged.path.unlink(missing_ok=True)

        try:
            stage_upload(io.BytesIO(b"abcdefg"), directory, max_bytes=6)
        except UploadTooLarge:
            print("TOO_LARGE_REJECTED")
        assert not any(directory.iterdir())
        print("STAGING_EMPTY")


if __name__ == "__main__":
    main()
```

Kết quả dự kiến:

```text
STAGED 6
READY b'hello\n'
OTHER_OWNER_DENIED
TOO_LARGE_REJECTED
STAGING_EMPTY
```

Ba quyết định thiết kế đáng chú ý:

1. **Tách byte khỏi trạng thái công bố:** `stage_upload` chỉ trả tệp đã đóng; chỉ bước kiểm tra thành công mới đặt `READY`. Nội dung không đúng thông điệp mẫu đi sang `REJECTED` và vẫn được dọn trong `finally`.
2. **Ràng buộc quyền với metadata tin cậy:** khóa lưu trữ do dịch vụ giữ riêng, không lấy từ tên do người dùng đưa vào; kiểm tra chủ sở hữu trước khi mở tệp. Trong dịch vụ thật, `requester` phải lấy từ phiên xác thực, không từ một trường tùy ý trong request.
3. **Giữ quyền sở hữu tài nguyên rõ ràng:** hàm tải đóng nguồn; bên gọi giữ đích và chỉ dùng kết quả sau khi kiểm tra toàn vẹn. Bộ đệm tải 2 byte và fixture 6–7 byte đủ diễn đạt nhánh biên, không cần dữ liệu bất thường hoặc phép thử tải lớn.

Ở nhánh vượt 6 byte, `stage_upload` xóa phần ghi dở và không tạo metadata `READY`. Nếu nguồn lỗi hoặc đĩa lỗi, ngoại lệ được truyền lên, phần tạm được dọn theo cùng nguyên tắc. Với HTTP đang truyền thật, không thể thu hồi các byte đã gửi khi checksum cuối sai; phía nhận phải giữ tệp chưa hoàn tất ở vùng tạm và chỉ công nhận sau kiểm tra. Bản mẫu cố ý giữ đầu ra nhỏ trong `BytesIO` để thể hiện điều kiện này mà không phải triển khai máy chủ.

## 5. Backpressure phải đi hết chuỗi

Backpressure là việc bên chậm làm giảm tốc độ bên phía trước, thay vì để dữ liệu chờ tích lũy vô hạn.

```text
Nguồn → đọc một khối → chờ ghi xong → đọc khối kế tiếp
```

Một vòng lặp tuần tự như trên thường dễ kiểm soát hơn cách tạo một tác vụ cho từng chunk. Nếu cần tách bước đọc và ghi để tăng thông lượng, dùng hàng đợi có sức chứa cố định; đồng thời giới hạn cả kích thước mỗi mục lẫn số mục. `queue_size = 8` không giới hạn RAM nếu mỗi mục có kích thước tùy ý.

Cần kiểm tra tất cả các lớp:

```text
Khách ↔ proxy/gateway ↔ web server ↔ ứng dụng ↔ kho lưu trữ
```

- Proxy có thể nhận hết yêu cầu xuống đĩa trước khi chuyển cho ứng dụng.
- Bộ phân tích biểu mẫu có thể spool tệp trước khi endpoint được gọi.
- Middleware ghi log có thể đọc toàn thân để ghi lại, vô hiệu hóa thiết kế streaming.
- Thư viện khách có thể tải toàn phản hồi trước khi trả quyền điều khiển cho mã gọi.
- Hàng đợi giữa các bước có thể giữ nhiều chunk dù mỗi bước riêng lẻ chỉ đọc ít byte.

Do đó, cần đo bộ nhớ và thời gian tới byte đầu tiên qua đúng chuỗi triển khai. Không kết luận hệ thống truyền tăng dần chỉ vì một hàm trả về generator.

### Timeout cần tách theo mục đích

- **Timeout kết nối**: thời gian thiết lập kết nối tới dịch vụ kế tiếp.
- **Timeout chờ tiến triển**: không có dữ liệu đọc/ghi hữu ích trong một khoảng thời gian.
- **Hạn tổng**: giới hạn vòng đời một yêu cầu hoặc một phiên.
- **Thời hạn phiên**: thời gian cho phép khách hoàn thành một upload nhiều lần kết nối.

Ví dụ, truyền 200 MiB ở tốc độ thực 5 MiB/s đã cần ít nhất 40 giây, chưa tính xử lý và độ trễ. Timeout 10 giây cho toàn yêu cầu không phù hợp với giả định đó. Tuy nhiên, bỏ toàn bộ timeout cũng không phù hợp: kết nối bỏ dở vẫn chiếm worker, dung lượng và suất truyền.

ASGI hỗ trợ mô hình bất đồng bộ, nhưng I/O đĩa chặn hoặc xử lý CPU nặng vẫn có thể làm nghẽn event loop. Với WSGI đồng bộ, một lượt truyền kéo dài thường chiếm một suất phục vụ trong thời gian đó. Cần chọn số worker, số thread, số kết nối và hạn mức dựa trên đo đạc thay vì chỉ đổi framework.

## 6. Tải xuống: quyền truy cập, tài nguyên và tính toàn vẹn

### 6.1. Lập kế hoạch phản hồi trước khi gửi byte đầu tiên

Một yêu cầu tải xuống cần đi qua:

1. Xác thực và phân quyền đối với đúng `file_id` và phiên bản.
2. Kiểm tra trạng thái `READY`, tìm khóa lưu trữ từ metadata đáng tin cậy.
3. Mở đúng nội dung hoặc nhận phản hồi từ kho lưu trữ.
4. Xác định metadata phục vụ: loại nội dung, độ dài nếu biết, tên tải xuống và chính sách cache.
5. Bắt đầu phản hồi rồi truyền từng phần.
6. Đóng tệp/kết nối nguồn khi thành công, lỗi hoặc khách ngắt kết nối.

Nếu framework đã có phản hồi tệp được hỗ trợ chính thức, nên ưu tiên nó cho tệp có sẵn. Kiểm tra tài liệu đúng phiên bản đang dùng về việc đóng tài nguyên, hỗ trợ range và tối ưu gửi tệp. Đừng tự giả định mọi generator đều có các khả năng đó.

Tên tải xuống là dữ liệu cho header `Content-Disposition`, không phải đường dẫn trên máy chủ. Dùng tiện ích của framework để mã hóa tên, đặt tên thay thế an toàn cho ký tự không được hỗ trợ và loại bỏ ký tự điều khiển. Với nội dung không cần hiển thị trực tiếp, chọn hành vi tải về thay vì hiển thị inline.

Chỉ gửi `Content-Length` khi biết chính xác số byte của biểu diễn sẽ truyền. Một tệp đã nén sẵn, hoặc nội dung được biến đổi trong đường đi, có thể có độ dài khác tệp nguồn. Với dữ liệu riêng tư, cần quyết định rõ có cho cache lưu hay không; không để cache dùng chung vô tình tái sử dụng phản hồi của người khác.

### 6.2. Phân biệt cạn luồng và cạn tài nguyên

Một vòng đọc khối có thể rất nhỏ:

```python
from typing import BinaryIO, Iterator


def iter_binary_chunks(
    source: BinaryIO,
    *,
    chunk_size: int = 64 * 1024,
) -> Iterator[bytes]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    while True:
        chunk = source.read(chunk_size)
        if chunk == b"":
            return
        yield chunk
```

Hàm này **không sở hữu** `source`. Khi gắn vào một streaming response, bên tích hợp phải thiết lập cơ chế đóng nguồn dù phản hồi bị bỏ trước khi lặp hoặc bị ngắt giữa chừng. Không mở tệp trong một khối `with`, trả generator ra ngoài khối đó rồi mong nó còn đọc được: tệp đã bị đóng trước khi framework sử dụng generator.

Sau khi header và một phần thân đã được gửi, lỗi ở nguồn không thể được biến thành một phản hồi JSON lỗi mới có mã HTTP khác. Cần dừng truyền theo cơ chế của server, ghi nhận thất bại và để khách phát hiện nội dung thiếu. Một phản hồi bắt đầu với mã thành công không chứng minh toàn bộ tệp đã được nhận.

Để kiểm tra toàn vẹn, lưu kích thước và checksum của đúng phiên bản. Checksum từ một nguồn đáng tin cậy cho phép khách so sánh dữ liệu nhận được; một checksum do chính người gửi tùy ý khai báo không chứng minh nội dung an toàn hoặc nguồn gốc xác thực. TLS, phân quyền và kiểm tra định dạng vẫn là các lớp riêng.

## 7. Tiếp tục tải xuống và tải lên là hai giao thức khác nhau

### 7.1. Byte range cho tải xuống

Với đối tượng cố định dài 12 byte, một yêu cầu và phản hồi minh họa là:

```http
GET /files/demo/content HTTP/1.1
Range: bytes=4-7
If-Range: "demo-v1"
```

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 4-7/12
Content-Length: 4
ETag: "demo-v1"
Accept-Ranges: bytes

```

Chỉ số cuối có tính bao gồm. Nếu phạm vi không thể thỏa mãn, phản hồi có thể là `416` kèm `Content-Range: bytes */12`. Khi `If-Range` không còn khớp, khách phải sẵn sàng nhận lại toàn bộ biểu diễn với `200`, không nối bừa vào tệp cũ. Máy chủ cũng có thể bỏ qua range. [HTTP Semantics, byte ranges](https://www.rfc-editor.org/rfc/rfc9110.html#section-14).

Trong ví dụ trên, `"demo-v1"` đại diện cho bộ xác nhận phiên bản mạnh do dịch vụ quản lý, không phải quy tắc rằng mọi ETag đều là mã băm. Đối tượng không nên bị ghi đè tại chỗ trong khi khách đang nối các phần. Tách phiên bản bất biến giúp việc tiếp tục tải nhất quán hơn.

Nếu không có nhu cầu hỗ trợ nhiều range trong một yêu cầu, công bố chính sách giới hạn rõ ràng và dùng thành phần đã kiểm chứng để thực thi. Đừng đọc toàn tệp vào RAM chỉ để cắt lấy một khoảng nhỏ. Với dữ liệu nén động, byte offset áp dụng cho biểu diễn được phục vụ; việc tiếp tục cần cùng phiên bản và cùng cách biểu diễn.

### 7.2. Tải lên có khả năng tiếp tục

Không xem byte range tải xuống là một đặc tả hoàn chỉnh cho upload. Một phiên tải lên có thể cần:

```text
session_id, owner_id, trạng thái, thời hạn,
độ dài dự kiến, số byte đã chấp nhận,
khóa đối tượng tạm, checksum/phần, phiên bản khóa cập nhật
```

Hợp đồng cần trả lời được:

- Khách gửi tuần tự theo offset hay gửi các phần có số thứ tự?
- Cách máy chủ xác minh offset hoặc số phần đã lưu là gì?
- Hai yêu cầu cùng cập nhật một phiên được tuần tự hóa hoặc từ chối ra sao?
- Gửi lại cùng phần có tạo tác dụng phụ mới không?
- Khi khách mất phản hồi, có thể truy vấn trạng thái trước khi thử lại không?
- Ai có quyền hoàn tất hoặc hủy phiên, và khi nào dữ liệu bỏ dở được xóa?

Không ghép mọi nội dung mới vào cuối tệp mà không xác minh offset. Khi phản hồi bị mất, lần gửi lại có thể là nội dung đã được ghi. Dùng thao tác hoàn tất có tính lặp an toàn và chỉ công bố sau khi kiểm tra đủ phần, tổng độ dài và checksum cần thiết.

Với nhu cầu này, ưu tiên giao thức upload tiếp tục được hỗ trợ hoặc khả năng multipart/resumable của nhà cung cấp kho lưu trữ. Lựa chọn cụ thể còn phụ thuộc quy tắc kích thước phần, tổng số phần, checksum và vòng đời của dịch vụ đó; không sao chép một cấu hình sang mọi nhà cung cấp.

## 8. Tải trực tiếp đến kho đối tượng

Một luồng thường gặp:

```text
1. Khách → API: đề nghị phiên tải lên và metadata
2. API: xác thực, kiểm tra hạn mức, tạo phiên và khóa riêng
3. API → khách: thông tin truyền có thời hạn và phạm vi hẹp
4. Khách → kho đối tượng: truyền nội dung
5. Khách → API: đề nghị hoàn tất phiên
6. API: tự kiểm tra kết quả ở kho, không tin lời báo của khách
7. Worker nền: kiểm tra nội dung; cập nhật READY hoặc REJECTED
```

Thông tin ký sẵn có thể trao quyền cho bất kỳ ai giữ nó trong phạm vi hiệu lực. Cần giới hạn khóa đích, thao tác, thời hạn và những điều kiện mà nhà cung cấp thực sự cưỡng chế được. Không ghi toàn URL chứa chữ ký vào log, hệ thống phân tích hoặc thông báo lỗi.

Không mặc định một URL ký sẵn bất kỳ đã giới hạn kích thước. Nếu phương thức tải lên không hỗ trợ ràng buộc kích thước như mong muốn, cần đổi cơ chế hoặc có phương án ngăn công bố, phát hiện và thu hồi dữ liệu không đạt chính sách. Đừng trình bày bước kiểm tra sau upload như một cách ngăn băng thông đã tiêu thụ.

Khi hoàn tất, dịch vụ cần kiểm tra bằng nguồn đáng tin cậy: đối tượng có tồn tại ở đúng khóa không, thuộc đúng phiên không, phiên bản nào, dài bao nhiêu byte, checksum có ý nghĩa gì theo kho lưu trữ. ETag của object storage không phải lúc nào cũng là MD5 của nội dung; dùng chức năng checksum được tài liệu hóa nếu cần đối chiếu.

Kho chứa vẫn riêng tư cho đến khi đủ điều kiện công bố. Phiên hết hạn và các phần multipart bỏ dở phải có cơ chế dọn dẹp. Việc cấp quyền tải xuống cũng cần kiểm tra lại người nhận, không chỉ dựa vào việc họ biết khóa đối tượng.

### Nhất quán giữa cơ sở dữ liệu và kho tệp

Một giao dịch cơ sở dữ liệu thông thường không bao trùm luôn thao tác ghi tệp hoặc hoàn tất đối tượng từ xa. Có thể xảy ra:

| Sự cố | Kết quả tạm thời | Cách phục hồi |
| --- | --- | --- |
| Lưu tệp thành công, lưu metadata thất bại | Đối tượng mồ côi | Tác vụ đối chiếu, xóa sau khoảng an toàn |
| Metadata có trước, nội dung chưa xong | Bản ghi chưa dùng được | Giữ trạng thái trung gian, không phục vụ |
| Đã công bố nhưng chưa đưa tác vụ vào hàng đợi | Công việc bị bỏ sót | Outbox giao dịch hoặc bộ quét trạng thái cần xử lý |
| Worker xử lý lại sau khi mất phản hồi | Nguy cơ tạo kết quả trùng | Bước xử lý lặp an toàn theo file và phiên bản |

Không cố che tất cả trường hợp bằng một `try/except` lớn. Cần trạng thái bền vững và quy tắc đối chiếu có thể chạy lại.

## 9. Truyền tập dữ liệu lớn và xuất báo cáo

### 9.1. Không gom kết quả truy vấn thành một danh sách lớn

Một endpoint trả `list(query_results)` rồi mã hóa JSON vẫn đọc toàn bộ dữ liệu dù bên ngoài dùng streaming response. Nguồn dữ liệu cũng phải được truy xuất tăng dần, với giới hạn phù hợp của driver và ORM.

Nếu dữ liệu không quá lớn và khách cần thao tác tương tác, phân trang thường dễ dùng hơn một luồng kéo dài. Nếu cần xuất hàng trăm nghìn dòng, cân nhắc tác vụ nền tạo artifact rồi cho tải tệp kết quả.

Với truy xuất nhiều lô, thứ tự phải ổn định. Có thể dùng cursor dựa trên khóa sắp xếp duy nhất thay vì offset tăng mãi. Tuy nhiên, cursor và một mốc ID cao nhất không tự tạo ảnh chụp nhất quán nếu dữ liệu cũ vẫn bị cập nhật hoặc xóa. Báo cáo yêu cầu nhất quán cần xác định snapshot, phiên bản dữ liệu hoặc thời điểm chốt nghiệp vụ.

### 9.2. NDJSON cho bản ghi tăng dần

NDJSON có một đối tượng JSON hoàn chỉnh trên mỗi dòng. Khách có thể xử lý từng dòng thay vì chờ cả một mảng JSON. Ví dụ dữ liệu thuần minh họa:

```json
{"id": 1, "label": "ghi chú A"}
{"id": 2, "label": "ghi chú B"}
```

Mỗi dòng là JSON riêng; toàn khối không phải một tài liệu JSON đơn. Phải công bố loại nội dung và quy ước dòng cho khách. Một lần đọc mạng có thể chứa nửa dòng hoặc nhiều dòng; phía nhận phải giữ phần dòng chưa hoàn tất với giới hạn độ dài.

```python
import json
from typing import Iterable, Iterator


def encode_ndjson(
    records: Iterable[dict],
    *,
    max_record_bytes: int,
) -> Iterator[bytes]:
    if max_record_bytes <= 0:
        raise ValueError("max_record_bytes must be positive")
    for record in records:
        line = json.dumps(
            record,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8") + b"\n"
        if len(line) > max_record_bytes:
            raise ValueError("encoded record exceeds limit")
        yield line
```

Hàm này không gom nhiều bản ghi, nhưng vẫn tạo trọn một dòng trước khi kiểm tra số byte. Vì vậy, kích thước các trường đầu vào và từng bản ghi cũng phải được giới hạn trước; tham số trên không phải hàng rào bộ nhớ cho một đối tượng Python tùy ý lớn. `records` phải là nguồn đọc tăng dần, không phải danh sách toàn bộ kết quả đã có sẵn.

Nếu stream đứt giữa các dòng hợp lệ, khách chưa chắc biết báo cáo đã kết thúc hay chưa. Khi cần bằng chứng hoàn tất ở tầng ứng dụng, có thể thiết kế các loại bản ghi `data` và `end`, trong đó `end` ghi số lượng; khách chỉ chấp nhận thành công khi nhận bản ghi kết thúc hợp lệ. Đó là một hợp đồng riêng cần công bố, không tự thêm dòng lỗi vào một luồng dữ liệu có schema khác.

### 9.3. Tác vụ nền cho artifact lớn

```text
POST /exports → nhận job_id và đường kiểm tra trạng thái
Worker → đọc dữ liệu theo lô → ghi artifact tạm → kiểm tra → công bố
GET /exports/{job_id} → trạng thái và thông tin kết quả khi sẵn sàng
GET /files/{file_id}/content → tải artifact
```

Cách này tách thời gian tạo báo cáo khỏi thời gian tải xuống. Có thể tính trước kích thước/checksum, thử lại bước xử lý lỗi, và cho khách tiếp tục tải artifact bất biến. Đổi lại, cần lưu artifact, quản lý thời hạn, tiến độ, quyền truy cập và hủy công việc.

Không giữ một giao dịch cơ sở dữ liệu và một kết nối đọc mở trong suốt lúc một khách tải chậm nếu có thể tạo artifact trước. Đối với báo cáo có yêu cầu snapshot, lựa chọn cơ chế nhất quán phải đi cùng đánh giá tác động lên cơ sở dữ liệu.

## 10. Hợp đồng lỗi và thử lại

Định nghĩa lỗi ở cả hai giai đoạn: trước khi bắt đầu thân phản hồi và sau khi đã truyền một phần.

| Tình huống | Hành vi hợp đồng nên có |
| --- | --- |
| Không đủ quyền | Từ chối trước khi nhận hoặc gửi nhiều dữ liệu; không lộ khóa nội bộ |
| Nội dung quá lớn | Dừng theo giới hạn; phản hồi `413` khi còn có thể gửi lỗi HTTP |
| Loại nội dung không được hỗ trợ | Phản hồi `415`, không tự đoán rồi xử lý mọi định dạng |
| Phiên hoặc offset xung đột | Lỗi nghiệp vụ có mã ổn định, hướng dẫn đọc lại trạng thái |
| Hết suất theo người dùng | Có chính sách thử lại; không để khách tạo kết nối chờ vô hạn |
| Lỗi kho lưu trữ hoặc đầy đĩa | Không tạo `READY`; giữ thông tin đủ để dọn và thử lại |
| Khách ngắt tải xuống | Đóng nguồn và ghi nhận lượt truyền không hoàn tất |
| Tác vụ kiểm tra từ chối tệp | Trạng thái `REJECTED`, lý do phù hợp với người dùng, dọn theo chính sách |

Với endpoint tạo mới, mất phản hồi khiến khách không biết yêu cầu trước đã thành công chưa. Có thể dùng khóa idempotency được ràng buộc với người dùng, thao tác và mô tả nội dung. Lưu trạng thái xử lý bền vững trong khoảng thời gian đã công bố. Cùng khóa nhưng nội dung khác phải bị từ chối, không trả nhầm kết quả cũ.

Không thể kiểm tra tính giống nhau bằng cách so sánh toàn bộ tệp trong RAM. Có thể dựa vào metadata đã ràng buộc và checksum được xác minh trong quá trình nhận, hoặc yêu cầu khách truy vấn phiên hiện tại. Kiểu thiết kế cụ thể phải xử lý được cả trường hợp yêu cầu thứ nhất còn đang chạy.

Checksum sai hoặc lỗi quyền không nên được thử lại vô hạn. Lỗi tạm thời có thể thử lại với số lần và tổng thời gian hữu hạn, có khoảng chờ tăng dần. Với một phần đã được máy chủ xác nhận, trước tiên kiểm tra trạng thái để tránh tải lại không cần thiết.

## 11. Kiểm thử nhỏ, quan sát đúng chỗ

### 11.1. Kiểm thử lõi bằng dữ liệu trơ vài byte

Các ví dụ sau dùng các hàm ở mục 4, không mở cổng mạng và không tạo tải lớn:

```python
import hashlib
import io
import unittest


class CopyLimitedTests(unittest.TestCase):
    def test_exact_limit(self):
        payload = b"hello\n"
        destination = io.BytesIO()
        summary = copy_limited(
            io.BytesIO(payload), destination,
            max_bytes=6, chunk_size=2,
        )
        self.assertEqual(destination.getvalue(), payload)
        self.assertEqual(summary.size_bytes, 6)
        self.assertEqual(
            summary.sha256_hex,
            hashlib.sha256(payload).hexdigest(),
        )

    def test_rejects_one_byte_over_policy(self):
        destination = io.BytesIO()
        with self.assertRaises(UploadTooLarge):
            copy_limited(
                io.BytesIO(b"abcdefg"), destination,
                max_bytes=6, chunk_size=2,
            )
        self.assertLessEqual(len(destination.getvalue()), 6)

    def test_empty_content_when_limit_is_zero(self):
        destination = io.BytesIO()
        summary = copy_limited(
            io.BytesIO(b""), destination,
            max_bytes=0,
        )
        self.assertEqual(summary.size_bytes, 0)
        self.assertEqual(destination.getvalue(), b"")

    def test_short_writes(self):
        class ShortWriter(io.BytesIO):
            def write(self, data):
                return super().write(data[:2])

        destination = ShortWriter()
        copy_limited(
            io.BytesIO(b"hello\n"), destination,
            max_bytes=6,
        )
        self.assertEqual(destination.getvalue(), b"hello\n")
```

Kiểm thử giới hạn bằng 6 và 7 byte xác minh cùng nhánh logic như giới hạn lớn hơn, không cần tạo tệp khổng lồ. Các kiểm thử khác có thể dùng nguồn/đích giả trả lỗi sau một số byte nhỏ để xác minh đóng tài nguyên và dọn staging.

### 11.2. Kiểm thử tích hợp phải kiểm tra cả vòng đời

- Gửi tệp văn bản nhỏ qua multipart và qua thân nhị phân theo hợp đồng được chọn.
- Kiểm tra giới hạn toàn yêu cầu khác giới hạn một tệp; thử thiếu trường hoặc metadata sai bằng fixture nhỏ.
- Mô phỏng nguồn bị hủy và lỗi đích trong môi trường kiểm thử; xác nhận không có bản ghi `READY` và không giữ suất truyền.
- Dùng hai tài khoản kiểm thử để xác nhận người không sở hữu không đọc được metadata hoặc nội dung.
- Kiểm tra khách nhận lại nội dung đúng, checksum đúng và nguồn được đóng sau khi dừng đọc.
- Nếu hỗ trợ range, dùng tệp cố định vài byte để kiểm tra đầu/cuối, phiên bản thay đổi và trường hợp phạm vi không thỏa mãn.
- Kiểm tra tác vụ nền chạy lại không tạo bản công bố trùng; phiên hết hạn được dọn nhưng phiên còn hoạt động không bị xóa.
- Qua đúng proxy/server dùng để triển khai, kiểm tra thời gian đến byte đầu và bộ nhớ với quy mô thử nhỏ có giới hạn. Đặt tiêu chí và ngân sách trước mọi thử nghiệm hiệu năng lớn hơn.

### 11.3. Chỉ số giúp chẩn đoán

Ghi nhận `request_id`, `session_id` hoặc `file_id`, trạng thái kết thúc, số byte thực truyền và thời lượng. Theo dõi riêng:

- Lượt truyền đang hoạt động và thời gian chờ suất.
- Số lần từ chối do hạn mức hoặc loại nội dung.
- RAM, dung lượng vùng tạm và tuổi của tệp mồ côi.
- Thời gian nhận byte, thời gian xử lý nền và thời gian tới `READY`.
- Lượt tải xuống hoàn tất so với bị ngắt, thay vì chỉ đếm mã trạng thái ban đầu.
- Lỗi nguồn, lỗi đích, checksum không khớp và số lần thử lại.

Không ghi toàn thân tệp, token, URL có chữ ký hoặc tên nhạy cảm vào log. Với hệ thống metrics, không dùng `file_id` hoặc tên tệp làm nhãn tạo số lượng chuỗi không giới hạn; giữ các định danh chi tiết trong log được kiểm soát quyền truy cập.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi `request.body()` hoặc `read()` toàn bộ rồi mới chia chunk | Nội dung đã ở RAM; generator trả ra sau đó không làm giảm đỉnh bộ nhớ đầu vào | Dùng API đọc tăng dần của server/parser; đo cả proxy và middleware, giới hạn byte ngay khi nhận |
| Đặt `SpooledTemporaryFile(max_size=6)` rồi cho rằng đã chặn dung lượng ở 6 byte | Đây là ngưỡng chuyển sang đĩa; vùng tạm vẫn có thể đầy | Đếm byte thực trong lõi sao chép, giới hạn toàn multipart và áp dụng hạn mức ổ đĩa riêng |
| Đặt `READY` ngay sau khi nhận EOF | Nhận đủ byte chưa chứng minh nội dung hợp lệ hoặc metadata đã nhất quán | Giữ `STAGED`/`PROCESSING`, chỉ chuyển `READY` sau kiểm tra và ghi nhận công bố thành công; lỗi phải dọn hoặc được đối chiếu |
| Tạo tác vụ mới cho từng chunk mà không chờ đích | Bên đọc nhanh hơn bên ghi làm số tác vụ và dữ liệu chờ tăng không giới hạn | Đọc rồi chờ ghi xong; nếu dùng queue, giới hạn cả số mục, byte mỗi mục và số worker |
| Mở tệp trong `with`, trả generator, sau đó mới gửi phản hồi | Nguồn đã đóng trước khi framework bắt đầu lặp; hoặc bị bỏ dở mà không có bên chịu trách nhiệm đóng | Gắn quyền sở hữu nguồn với vòng đời response theo API framework và kiểm tra nhánh hủy, lỗi, không bắt đầu lặp |
| Tin tên tệp hoặc `Content-Type` để quyết định nơi lưu và công bố | Metadata phía khách không xác nhận vị trí lưu, nội dung hay quyền sở hữu | Sinh khóa nội bộ, giữ staging riêng tư, xác minh loại theo chính sách và tra quyền theo bản ghi trước mỗi lượt tải |

## Bài thực hành

Các bài độc lập dưới đây tăng dần từ tính ngân sách đến thiết kế tổng hợp. Chỉ dùng fixture nhỏ hoặc mô hình giấy; không tạo tải mạng lớn hay dữ liệu đóng gói bất thường.

### Bài 1. Ngân sách bộ đệm

Một dịch vụ cho phép 8 lượt truyền đồng thời, mỗi lượt giữ đúng một chunk đang xử lý dài tối đa 32 KiB. Phương án mới thêm hàng đợi riêng cho mỗi lượt, sức chứa tối đa 2 chunk cùng kích thước, ngoài chunk đang xử lý. Tính tổng dung lượng chunk của hai phương án khi dùng hết sức chứa; nêu ít nhất hai khoản RAM chưa nằm trong kết quả. Đầu ra là hai phép tính có đơn vị và nhận xét về giới hạn bộ nhớ.

### Bài 2. Staging khi vượt chính sách

Cho `stage_upload`, thư mục staging kiểm thử ban đầu rỗng và fixture `b"abcdefg"`, đặt `max_bytes=6`. Viết mô tả kiểm thử gồm ngoại lệ kỳ vọng, trạng thái thư mục sau lỗi và điều kiện đối với metadata. Thêm một ca độc lập với nguồn rỗng, `max_bytes=0`: cho biết kết quả của lõi sao chép và ai quyết định tệp rỗng có được công bố hay không.

### Bài 3. Hợp đồng tải một khoảng byte

Đối tượng bất biến `demo-v1` có nội dung `b"abcdefghijkl"`, dài 12 byte. Máy chủ hỗ trợ một range và nhận `Range: bytes=4-7` với `If-Range: "demo-v1"` khớp bộ xác nhận mạnh. Hãy ghi mã trạng thái, `Content-Range`, `Content-Length` và nội dung trả về. Với yêu cầu riêng `Range: bytes=20-23` trên cùng phiên bản, ghi phản hồi phạm vi không thỏa mãn và giải thích vì sao không trả một tệp thành công rỗng.

### Bài 4. Thiết kế tổng hợp nhận CSV và xuất báo cáo

Một dịch vụ nội bộ nhận CSV, tối đa 20 MiB cho mỗi tệp. Có tối đa 12 phiên nhận đồng thời trên toàn dịch vụ. Parser biểu mẫu được phép dùng bộ đệm riêng, nhưng lõi sao chép dùng 64 KiB cho mỗi phiên. Tệp phải được kiểm tra bởi tác vụ nền trước khi tải xuống. Một báo cáo xuất cần được người dùng tải lại nhiều lần trong 24 giờ.

Hãy thiết kế:

1. Đường truyền cho tải lên ban đầu và lý do lựa chọn.
2. Trạng thái tệp và phản hồi khi vừa nhận đủ byte nhưng chưa kiểm tra xong.
3. Nơi đặt các giới hạn và cơ chế dọn phần tạm.
4. Thông tin cần lưu để kiểm tra toàn vẹn và phân quyền tải xuống.
5. Cách xuất báo cáo mà không giữ kết nối khách trong suốt thời gian truy vấn.
6. Một tập kiểm thử dùng dữ liệu nhỏ, không tạo tải mạng lớn.

Đầu ra gồm sơ đồ trạng thái, bảng giới hạn có tầng cưỡng chế, mẫu metadata, hợp đồng API cho khách và danh sách ca kiểm thử. Các phép tính dung lượng chỉ phục vụ thiết kế, không yêu cầu tạo tệp 20 MiB.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- Phương án đầu: `8 × 32 KiB = 256 KiB` cho các chunk đang xử lý.
- Có thêm queue: `8 × (1 + 2) × 32 KiB = 768 KiB`. Queue có giới hạn số mục chỉ có ý nghĩa vì kích thước từng chunk cũng đã bị giới hạn.
- Chưa tính đối tượng Python, parser, TLS, web server, bộ đệm SDK hoặc middleware. Vì vậy đây không phải số RAM tối đa của tiến trình; vẫn cần đo cả chuỗi triển khai.

### Bài 2

- Ca 7 byte phải phát sinh `UploadTooLarge`. Sau khi hàm thoát lỗi, thư mục vẫn rỗng và không có bản ghi `READY`, vì tệp có thể đã chứa một tiền tố nhưng chưa hoàn tất hợp lệ. Với triển khai có sẵn bản ghi phiên, giữ trạng thái lỗi tương ứng chứ không công bố tệp.
- Với nguồn rỗng và giới hạn 0, lõi trả `size_bytes=0` cùng SHA-256 của nội dung rỗng. Hàm staging có thể tạo tệp rỗng đã đóng; bên gọi vẫn sở hữu và phải dọn nó. Chính sách nghiệp vụ quyết định chấp nhận tệp rỗng hay từ chối, không để việc sao chép thành công tự quyết định `READY`.

### Bài 3

- Trường hợp khớp: `206 Partial Content`, `Content-Range: bytes 4-7/12`, `Content-Length: 4`, thân `b"efgh"`. Chỉ số tính từ 0 và bao gồm cả byte cuối nên có đúng 4 byte.
- Phạm vi ngoài đối tượng: `416 Range Not Satisfiable`, `Content-Range: bytes */12`. Không có byte nào thỏa mãn khoảng yêu cầu; trả thành công rỗng sẽ che mất lỗi và khiến khách nối sai kết quả. Nội dung thông báo lỗi nếu có phải được mô tả riêng với header độ dài phù hợp.

### Bài 4

- Nhận qua API là một lựa chọn hợp lý cho phạm vi này nếu đã đo tài nguyên; truyền trực tiếp đến kho đối tượng cũng có thể hợp lý nếu hạ tầng đã hỗ trợ. Phải nêu đánh đổi, không chọn chỉ vì “streaming luôn tốt hơn”.
- Sau nhận đủ byte có thể là `STAGED` hoặc `PROCESSING`, chưa phải `READY`. Khách có định danh và cách đọc trạng thái, không có đường tải công khai sớm.
- Có giới hạn tệp 20 MiB, giới hạn tổng multipart riêng, giới hạn số phần và giới hạn 12 phiên dùng chung giữa các worker. Vòng lặp vẫn đếm byte thực tế.
- Riêng 12 bộ đệm 64 KiB dùng 768 KiB. Nếu mỗi phiên có thể giữ toàn bộ tệp trong staging, cần dự trù tới 240 MiB cho 12 tệp đồng thời, cộng dữ liệu chờ kiểm tra, artifact và khoảng dự phòng. Giới hạn đồng thời không tự giới hạn hàng đợi tệp đã nhận.
- Metadata gồm chủ sở hữu, khóa lưu trữ nội bộ, phiên bản, kích thước, checksum, trạng thái và thời hạn phù hợp. Tên hiển thị không quyết định đường dẫn. Mỗi lượt tải xuống vẫn kiểm tra quyền.
- Báo cáo được tạo ở tác vụ nền, lưu thành artifact bất biến, có thời hạn truy cập 24 giờ theo chính sách. Quy tắc hết hạn và dọn tệp phải rõ ràng, kể cả khi vẫn còn một lượt tải đang diễn ra.
- Các ca vài byte kiểm tra giới hạn, ngắt giữa chừng, ghi lỗi, quyền truy cập và xử lý lại công việc. Kiểm tra bộ nhớ xuyên suốt chuỗi triển khai là bước riêng có ngân sách hữu hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chia dữ liệu thành chunk trong Python không tự tạo khả năng tiếp tục upload?
2. Vì sao vẫn phải đếm byte thực khi đã kiểm tra `Content-Length`?
3. Một checksum khớp có chứng minh nội dung an toàn và người gửi được phép tải lên không?
4. Một URL ký sẵn bất kỳ có mặc nhiên giới hạn dung lượng và chỉ dùng được một lần không?
5. Điều gì cần làm nếu nguồn đọc lỗi sau khi phản hồi tải xuống đã gửi header thành công?
6. Vì sao chuyển sang ASGI không tự loại bỏ nghẽn khi xử lý tệp và ghi đĩa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chunk chỉ là đơn vị xử lý của vòng đọc. Tiếp tục upload cần phiên bền vững, offset hoặc số phần, kiểm tra trùng và thao tác hoàn tất; nếu thiếu trạng thái đó, gửi lại có thể ghi lặp dữ liệu.
2. Trường khai báo có thể vắng mặt và giới hạn toàn multipart không đồng nhất với giới hạn nội dung từng tệp. Bộ đếm thực mới xác nhận số byte được chấp nhận và hạn mức đã tiêu thụ.
3. Không. Checksum đối chiếu với giá trị đáng tin giúp phát hiện sai khác byte, nhưng xác thực, phân quyền và kiểm tra định dạng/nội dung là những điều kiện riêng.
4. Không. Ràng buộc phụ thuộc thao tác và nhà cung cấp; phải kiểm tra cơ chế thực sự hỗ trợ, thời hạn và chính sách của phiên. Không tự coi URL là quyền một lần hoặc hàng rào kích thước nếu dịch vụ không cưỡng chế điều đó.
5. Dừng truyền theo cơ chế của server, đóng nguồn và ghi nhận lượt tải thất bại; không chèn JSON lỗi vào thân tệp hoặc cố đổi mã HTTP đã gửi. Khách phải phát hiện thiếu dữ liệu và giữ kết quả ở trạng thái chưa hoàn tất.
6. I/O đĩa chặn và tác vụ CPU vẫn có thể chiếm event loop. Cần API bất đồng bộ phù hợp hoặc worker/thread pool có giới hạn, cùng quy tắc hủy và đóng tài nguyên rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng nêu đường truyền được chọn và phân biệt giới hạn một tệp với toàn yêu cầu multipart.
- [ ] Mỗi tầng nhận dữ liệu có giới hạn byte, số phần và bộ đệm; ứng dụng đếm byte thực thay vì chỉ tin khai báo.
- [ ] Hạn mức đồng thời và dung lượng được giữ bằng cơ chế dùng chung giữa các worker, kể cả phiên đang hoạt động.
- [ ] Staging riêng tư, khóa lưu trữ do dịch vụ sinh và không ghép tên khách gửi thành đường dẫn.
- [ ] Chỉ cho tải khi đúng chủ thể có quyền, đúng phiên bản và trạng thái `READY` sau các bước kiểm tra bắt buộc.
- [ ] Nhánh vượt giới hạn, mất kết nối hoặc đích ghi lỗi giải phóng suất truyền; tệp tạm còn sót được đối chiếu và dọn an toàn.
- [ ] Nguồn tải xuống được đóng cả khi thành công, lỗi, hủy hoặc phản hồi chưa bắt đầu lặp; không cố thay mã HTTP sau khi gửi thân.
- [ ] Có timeout tiến triển, hạn tổng và thời hạn phiên phù hợp; mọi queue và worker pool đều hữu hạn.
- [ ] Nếu hỗ trợ range/tiếp tục, fixture vài byte xác minh khoảng đầu-cuối, phiên bản, gửi lại và phản hồi không thỏa mãn mà không cần tạo tải lớn.
- [ ] Log không chứa thân tệp hay URL ký sẵn; có số byte thực truyền, trạng thái cuối và tín hiệu staging quá hạn để vận hành.

## Tổng kết

Điểm cốt lõi: API truyền dữ liệu lớn cần giữ bộ đệm hữu hạn, trạng thái công bố rõ ràng và quyền sở hữu tài nguyên xuyên suốt vòng đời. Streaming chỉ giải quyết một phần của bài toán; giới hạn, backpressure, toàn vẹn, phân quyền và khả năng phục hồi mới làm cho giải pháp vận hành được.

## Tài liệu tham khảo

- [Python 3.12: `tempfile`](https://docs.python.org/3.12/library/tempfile.html)
  Tra cách tạo và dọn tệp tạm, ý nghĩa `delete=False`, ngưỡng spool và hành vi khi mở lại tệp.
- [ASGI: HTTP & WebSocket Message Format](https://asgi.readthedocs.io/en/stable/specs/www.html)
  Tra sự kiện thân yêu cầu/phản hồi, `more_body`, ngắt kết nối và trách nhiệm xử lý khung truyền của server.
- [IETF RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-14)
  Tra byte range, bộ xác nhận phiên bản, `If-Range`, `206` và `416` để thiết kế hợp đồng tải xuống.
