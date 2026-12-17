# Tích hợp SDK lưu trữ đối tượng trong bucket và luồng tải lên, tải xuống được cấp quyền với thông tin truy cập theo môi trường

> **Trọng tâm bài học:** Liên kết SDK lưu trữ đối tượng với bản ghi tài liệu để kiểm soát đầy đủ việc tải lên, xác minh và tải xuống trong từng môi trường. **Nguyên tắc cốt lõi:** Kiểm tra quyền ứng dụng trước khi cấp quyền tạm thời, rồi chỉ cho tải đúng phiên bản đã xác minh bằng danh tính dịch vụ có quyền tối thiểu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyền gọi SDK của tiến trình Python với quyền thao tác tài liệu của người dùng ứng dụng.
- Tách bucket, vùng triển khai và danh tính dịch vụ theo môi trường, không đóng gói khóa bí mật trong mã nguồn.
- Thiết kế tải lên qua backend hoặc qua biểu mẫu được ký có thời hạn, sau đó xác minh tệp trước khi cho tải xuống.
- Đóng gói lời gọi SDK trong một lớp riêng để web API, CLI và worker dùng chung, đồng thời kiểm thử hoàn toàn bằng dữ liệu giả.
- Kiểm chứng việc chốt phiên bản đối tượng, giới hạn retry và xử lý tác vụ lặp mà không công bố dữ liệu chưa duyệt.

Ứng dụng Python thường có hai loại dữ liệu cần lưu khác nhau: bản ghi nghiệp vụ trong cơ sở dữ liệu và nội dung tệp trong hệ thống lưu trữ đối tượng. Ví dụ, cơ sở dữ liệu lưu người sở hữu tài liệu, trạng thái xử lý và quyền xem; bucket lưu các byte của tài liệu. Khi phát hành API, công cụ dòng lệnh hoặc tác vụ nền, cả ba thành phần phải dùng cùng một quy tắc cấp quyền và cùng cấu hình môi trường.

Bài này sử dụng giao diện S3 của Boto3 để minh họa. Các bucket, định danh và URL trong ví dụ đều là dữ liệu giả. Phần kiểm thử chỉ tiêm đối tượng mock, không tạo bucket, không kết nối dịch vụ thật và không cần thông tin truy cập. Một dịch vụ tương thích S3 cần được kiểm tra riêng về chữ ký, versioning, mã hóa và các điều kiện POST; không mặc định mọi nhà cung cấp có hành vi giống nhau.

Kiến thức nền cần có là biến môi trường, ngoại lệ Python, HTTP, cơ sở dữ liệu và xác thực người dùng. Các đoạn mã dùng cú pháp Python 3.10 trở lên. Dự án thực tế cần khai báo `boto3` trong hệ thống quản lý phụ thuộc, khóa bộ phiên bản đã kiểm chứng cùng `botocore` theo cơ chế giải quyết phụ thuộc của dự án.

## 1. Mô hình dữ liệu: bucket, key và bản ghi ứng dụng

Một đối tượng được nhận diện bởi bucket và key; khi bật versioning còn có version ID. Dấu `/` trong key giúp tổ chức tiền tố, không tạo thư mục hệ điều hành và không tự cấp quyền cho người sở hữu tiền tố.

| Thành phần | Trách nhiệm | Ví dụ giả |
| --- | --- | --- |
| Bucket | Không gian chứa, chính sách hạ tầng, mã hóa, vòng đời | `training-documents-test` |
| Key | Định danh đối tượng do ứng dụng tạo | `test/documents/<owner-id>/<document-id>.txt` |
| Version ID | Xác định đúng một phiên bản nội dung | `fixture-version-1` |
| Metadata đối tượng | Thông tin mô tả phục vụ xử lý | Loại nội dung, kích thước |
| Bản ghi tài liệu | Quyền nghiệp vụ và trạng thái xử lý | Chủ sở hữu, trạng thái `READY`, phiên bản đã duyệt |

Không dùng tên tệp do người dùng nhập làm key. Hai người có thể cùng tải `ghi-chu.txt`; một người cũng có thể tải nhiều lần cùng tên. Hãy tạo định danh mới ở phía server và chỉ giữ tên gốc như dữ liệu hiển thị đã được chuẩn hóa. Trong bài này, tên tải xuống cố định là `document.txt`, không phản chiếu trực tiếp chuỗi từ request vào HTTP header.

Cơ sở dữ liệu lưu `document_id`, `owner_id`, `key`, kích thước dự kiến, trạng thái, version ID đã xác minh và mã băm nếu cần. Không lưu URL đã ký làm địa chỉ lâu dài. URL đó hết hạn và bản thân nó là thông tin cấp quyền.

### Hai lớp quyền độc lập

1. **Quyền hạ tầng:** danh tính chạy Python được phép gọi thao tác nào trên bucket/prefix nào.
2. **Quyền ứng dụng:** người đang đăng nhập được phép tải lên hoặc xem bản ghi tài liệu nào.

SDK không biết tài khoản ứng dụng đang thuộc nhóm nào. Bucket riêng tư cũng không thay thế kiểm tra chủ sở hữu trong API. Ngược lại, API cho phép người dùng xem tài liệu không có nghĩa tiến trình đã có quyền đọc đối tượng ở tầng lưu trữ.

## 2. Chọn đường đi của dữ liệu

### Tải qua backend

```text
CLI hoặc trình duyệt
  → API xác thực và kiểm tra quyền
  → kiểm tra dung lượng, nội dung
  → SDK bằng danh tính dịch vụ
  → bucket riêng tư
```

Đường này dễ kiểm soát, phù hợp tệp nhỏ hoặc khi backend phải biến đổi nội dung ngay. Đổi lại, tệp đi qua bộ nhớ, băng thông và thời gian xử lý của ứng dụng. Giới hạn kích thước phải được áp dụng khi tiếp nhận dữ liệu, không đợi đọc toàn bộ tệp vào RAM mới kiểm tra.

### Tải trực tiếp bằng quyền tạm thời

```mermaid
flowchart TD
    C["Client đăng ký lượt tải lên"] --> A["API xác thực và kiểm tra quyền"]
    A --> D["DB giữ hạn mức và lưu PENDING"]
    D --> F["SDK cấp biểu mẫu POST có thời hạn"]
    F --> B["Client gửi tệp vào bucket riêng tư"]
    B --> N["API nhận báo hoàn tất và chuyển VERIFYING"]
    N --> W["Worker đọc và xác minh một version cụ thể"]
    W -->|Hợp lệ| R["DB lưu READY cùng version đã duyệt"]
    W -->|Nội dung không hợp lệ| X["DB lưu REJECTED"]
    R --> Q["API kiểm tra quyền tải xuống"]
    Q --> G["SDK ký GET cho version đã duyệt"]
```

Backend xử lý phần điều khiển, bucket nhận phần dữ liệu. Không chuyển access key hoặc secret key cho trình duyệt. Với S3, presigned URL dùng quyền của danh tính ký, có thời hạn và có thể được sử dụng lại trong thời gian còn hiệu lực. Nó không phải vé dùng một lần. Thời hạn thực tế còn bị giới hạn bởi thời hạn của credentials dùng để ký. [Tài liệu AWS về quyền và thời hạn presigned URL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

Trong bài này, tải trực tiếp dùng **presigned POST** để gắn điều kiện dung lượng vào policy. Một URL PUT được ký là lựa chọn khác, nhưng không thể bê nguyên điều kiện `content-length-range` của POST sang PUT rồi coi như đã được áp dụng.

## 3. Cấu hình và thông tin truy cập theo môi trường

Tách **cấu hình không bí mật** khỏi **thông tin định danh bí mật**:

| Nhóm | Nội dung | Cách quản lý |
| --- | --- | --- |
| Cấu hình ứng dụng | Môi trường, bucket, region, thời hạn cấp quyền | Cấu hình triển khai, kiểm tra khi khởi động |
| Credentials | Khóa hoặc thông tin phiên xác thực của dịch vụ | Workload identity/role hoặc kho bí mật được quản lý |
| Dữ liệu nghiệp vụ | Chủ sở hữu, key, trạng thái tài liệu | Cơ sở dữ liệu với kiểm soát truy cập |
| Quyền tạm thời cho client | URL GET hoặc biểu mẫu POST được ký | Trả sau khi cấp quyền, không ghi vào log |

Boto3 có chuỗi nguồn credentials, trong đó có biến môi trường, profile và danh tính gắn với môi trường chạy. Với hạ tầng hỗ trợ, ưu tiên role/workload identity có credentials ngắn hạn và được SDK làm mới. Khi dùng credentials phiên qua biến môi trường, ngoài `AWS_ACCESS_KEY_ID` và `AWS_SECRET_ACCESS_KEY` còn cần `AWS_SESSION_TOKEN`. Không truyền khóa trực tiếp vào từng lời gọi nghiệp vụ. [Tài liệu Boto3 về credentials](https://docs.aws.amazon.com/boto3/latest/guide/credentials.html).

Một khóa cũ còn trong biến môi trường có thể khiến tiến trình dùng danh tính khác dự kiến. Pipeline cần loại bỏ biến thừa, xác nhận danh tính ở môi trường được phép và không in giá trị bí mật. Tệp `.env` cục bộ không phải kho bí mật sản xuất; không đưa nó vào Git, image hay gói phát hành. Đổi môi trường không chỉ là đổi tên bucket: staging và production cần danh tính, chính sách và dữ liệu tách biệt.

### Cấu hình SDK tại điểm khởi động

Đây là mã tích hợp tham khảo, không phải lệnh kết nối dịch vụ. Các tên bucket dưới đây là tên giả và cần được thay bằng cấu hình đã được chủ hệ thống phê duyệt khi triển khai. Unit test không gọi `make_s3_client`; chúng tiêm mock ở phần sau.

```python
# Phần cấu hình của storage_example.py
import os
from dataclasses import dataclass

import boto3
from botocore.config import Config


@dataclass(frozen=True)
class StorageSettings:
    environment: str
    bucket: str
    region: str

    @classmethod
    def from_env(cls):
        expected_buckets = {
            "test": "training-documents-test",
            "staging": "training-documents-staging",
            "production": "training-documents-production",
        }
        environment = os.environ["APP_ENV"]
        bucket = os.environ["OBJECT_STORAGE_BUCKET"]
        region = os.environ["OBJECT_STORAGE_REGION"]
        if environment not in expected_buckets:
            raise ValueError("Môi trường lưu trữ không hợp lệ")
        if bucket != expected_buckets[environment] or not region.strip():
            raise ValueError("Cấu hình bucket/region không khớp môi trường")
        return cls(environment, bucket, region)


def make_s3_client(settings: StorageSettings):
    if settings.environment == "test":
        raise RuntimeError("Unit test phải tiêm mock, không tạo client thật")
    return boto3.session.Session(region_name=settings.region).client(
        "s3",
        config=Config(
            signature_version="s3v4",
            connect_timeout=3,
            read_timeout=15,
            retries={"mode": "standard", "total_max_attempts": 3},
        ),
    )
```

Không có tham số khóa bí mật trong constructor. Danh tính được lấy từ môi trường chạy theo cấu hình đã cấp. Client được tạo tại điểm khởi động của mỗi tiến trình phục vụ/worker, không tạo tùy ý từ request người dùng. Nếu dùng máy chủ có mô hình fork, hãy khởi tạo client trong tiến trình con thay vì chia sẻ kết nối đã mở từ tiến trình cha.

Timeout và retry là cấu hình riêng của SDK; chúng không thay thế deadline tổng của request. Dự án còn phải dự trù thời gian xác thực, cơ sở dữ liệu, mạng và phản hồi. Cấu hình `Config` cho phép đặt timeout, chữ ký và chế độ retry. [Hướng dẫn cấu hình Boto3](https://docs.aws.amazon.com/boto3/latest/guide/configuration.html).

Nếu nhà cung cấp yêu cầu endpoint riêng, endpoint phải đến từ cấu hình triển khai tin cậy, có kiểm soát danh sách đích và xác minh TLS. Không lấy endpoint, bucket hoặc profile từ query/body của người dùng; không tắt xác minh chứng chỉ để giải quyết lỗi cấu hình.

## 4. Lớp dịch vụ dùng chung cho API, CLI và worker

Ví dụ chỉ chấp nhận tệp văn bản UTF-8 không rỗng, tối đa 1 MiB, trong bucket đã bật versioning. Đây là quy tắc của ứng dụng mẫu, không phải giới hạn của object storage. Định danh người dùng được middleware xác thực cung cấp; client không tự khai `owner_id` để trở thành chủ sở hữu.

Để các ví dụ có thể ghép lại, phần này và hàm kiểm tra ở mục 6 được xem là nội dung tiếp theo của `storage_example.py`. Các thao tác cơ sở dữ liệu và HTTP được mô tả bằng hợp đồng riêng, không giả định đã có một hệ thống đăng nhập hoàn chỉnh trong vài dòng mã.

```python
from typing import Literal
from uuid import UUID, uuid4

MAX_BYTES = 1024 * 1024
UPLOAD_TTL_SECONDS = 120
DOWNLOAD_TTL_SECONDS = 60
CONTENT_TYPE = "text/plain"


class DocumentUnavailable(Exception):
    """Không có tài liệu mà người gọi được phép sử dụng."""


class InvalidDocumentState(Exception):
    pass


class StorageContractError(Exception):
    pass


@dataclass(frozen=True)
class Actor:
    subject_id: UUID


@dataclass(frozen=True)
class Document:
    document_id: UUID
    owner_id: UUID
    key: str
    expected_size: int
    status: Literal["PENDING", "VERIFYING", "READY", "REJECTED", "EXPIRED"]
    version_id: str | None = None


def new_pending(actor: Actor, expected_size: int, environment: str):
    if environment not in {"test", "staging", "production"}:
        raise ValueError("Môi trường không hợp lệ")
    if not 1 <= expected_size <= MAX_BYTES:
        raise ValueError("Dung lượng phải nằm trong giới hạn cho phép")
    document_id = uuid4()
    key = f"{environment}/documents/{actor.subject_id}/{document_id}.txt"
    return Document(
        document_id=document_id,
        owner_id=actor.subject_id,
        key=key,
        expected_size=expected_size,
        status="PENDING",
    )


def require_owner(actor: Actor, document: Document):
    if actor.subject_id != document.owner_id:
        raise DocumentUnavailable()


def require_version(version_id: str | None):
    # Version ID 'null' không đáp ứng hợp đồng bucket bật versioning.
    if not version_id or version_id == "null":
        raise StorageContractError("Thiếu phiên bản đối tượng ổn định")
    return version_id


class PrivateObjectStore:
    def __init__(self, s3_client, settings: StorageSettings):
        self.s3 = s3_client
        self.settings = settings

    def _authorize(self, actor: Actor, document: Document):
        require_owner(actor, document)
        expected_key = (
            f"{self.settings.environment}/documents/"
            f"{document.owner_id}/{document.document_id}.txt"
        )
        if document.key != expected_key:
            raise StorageContractError("Key không thuộc cấu hình hiện hành")
        if not 1 <= document.expected_size <= MAX_BYTES:
            raise StorageContractError("Dung lượng dự kiến không hợp lệ")

    def upload_form(self, actor: Actor, document: Document):
        self._authorize(actor, document)
        if document.status != "PENDING":
            raise InvalidDocumentState()
        return self.s3.generate_presigned_post(
            Bucket=self.settings.bucket,
            Key=document.key,
            Fields={"Content-Type": CONTENT_TYPE},
            Conditions=[
                {"Content-Type": CONTENT_TYPE},
                [
                    "content-length-range",
                    document.expected_size,
                    document.expected_size,
                ],
            ],
            ExpiresIn=UPLOAD_TTL_SECONDS,
        )

    def upload_small_bytes(
        self, actor: Actor, document: Document, data: bytes
    ):
        self._authorize(actor, document)
        if document.status != "PENDING":
            raise InvalidDocumentState()
        if len(data) != document.expected_size:
            raise ValueError("Dung lượng không khớp đăng ký")
        data.decode("utf-8")
        if b"\x00" in data:
            raise ValueError("Không chấp nhận ký tự NUL trong văn bản")
        result = self.s3.put_object(
            Bucket=self.settings.bucket,
            Key=document.key,
            Body=data,
            ContentLength=len(data),
            ContentType=CONTENT_TYPE,
        )
        return require_version(result.get("VersionId"))

    def download_url(self, actor: Actor, document: Document):
        self._authorize(actor, document)
        if document.status != "READY":
            raise InvalidDocumentState()
        version_id = require_version(document.version_id)
        return self.s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": self.settings.bucket,
                "Key": document.key,
                "VersionId": version_id,
                "ResponseContentType": "application/octet-stream",
                "ResponseContentDisposition": 'attachment; filename="document.txt"',
            },
            ExpiresIn=DOWNLOAD_TTL_SECONDS,
            HttpMethod="GET",
        )
```

Các phương thức nhận `Document` đã được lấy từ cơ sở dữ liệu của ứng dụng, không nhận đối tượng do client tự dựng. API nên truy vấn theo cả ID và phạm vi được phép xem, rồi tiếp tục kiểm tra quyền tại lớp nghiệp vụ. `require_owner` là chính sách đơn giản cho bài mẫu; hệ thống có tổ chức, nhóm chia sẻ hoặc vai trò quản trị cần một hàm quyết định quyền tương ứng, không được bỏ qua kiểm tra khi thêm vai trò mới.

`upload_small_bytes` chỉ áp dụng sau khi lớp tiếp nhận đã giới hạn tối đa 1 MiB. Nó không tự bảo vệ ứng dụng khỏi việc handler đã đọc một tệp quá lớn trước đó. Luồng sản xuất cần đồng thời giới hạn tại reverse proxy, bộ phân tích multipart và bộ đọc có đếm byte. Giới hạn `Content-Length` khai báo là tín hiệu ban đầu; tổng byte thực tế mới là điều phải kiểm soát.

Cùng một bản ghi chỉ chọn một cách tải lên. Không đồng thời phát biểu mẫu và cho nhiều worker ghi backend vào cùng lượt tải. Hệ thống thực tế cần giữ khóa/chuyển trạng thái có điều kiện trong cơ sở dữ liệu để hai request cạnh tranh không cùng nhận quyền xử lý.

## 5. Luồng tải trực tiếp có giới hạn rõ ràng

### Cấp biểu mẫu

API nhận kích thước dự kiến, không nhận key đích. Sau khi xác thực:

1. Kiểm tra tài khoản có được thêm tài liệu và còn hạn mức hay không.
2. Tạo `Document` bằng `new_pending`, lưu bản ghi và giữ hạn mức trong cùng giao dịch cơ sở dữ liệu.
3. Gọi `upload_form` rồi trả `document_id`, `url`, `fields` và thời hạn hiệu lực cho client.
4. Nếu ký thất bại, để lượt đăng ký hết hạn hoặc hủy theo quy tắc bù trừ. Không phát lại vô hạn các lượt mới không tính hạn mức.

Boto3 thêm điều kiện bucket/key cho presigned POST. Khi tự thêm điều kiện cho một trường như `Content-Type`, cần cung cấp giá trị trường tương ứng trong `Fields`; chỉ đặt `Fields` không đồng nghĩa đã tạo điều kiện kiểm soát tương ứng. [Tham chiếu `generate_presigned_post`](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/generate_presigned_post.html).

Đoạn gọi SDK trên cố định dung lượng bằng cách đặt cận dưới và cận trên bằng kích thước đã đăng ký. Đây là kích thước nội dung tệp theo policy POST, không phải tổng kích thước HTTP multipart gồm mọi phần biểu mẫu. Nếu ứng dụng cho phép khoảng kích thước, phải lưu rõ chính sách đó và dùng cùng quy tắc khi xác minh.

### Gửi biểu mẫu

Phản hồi giả để hình dung cấu trúc, không phải chữ ký có hiệu lực:

```json
{
  "document_id": "00000000-0000-4000-8000-000000000002",
  "url": "https://object-storage.invalid/upload",
  "fields": {
    "key": "test/documents/fixture-owner/fixture-document.txt",
    "Content-Type": "text/plain",
    "policy": "INERT_FIXTURE",
    "x-amz-signature": "INERT_FIXTURE"
  },
  "expires_in": 120
}
```

Client gửi các trường SDK trả về nguyên vẹn trong `multipart/form-data`, thêm phần `file` sau các trường đó. Không tự xây lại chữ ký, không đổi hostname và không đặt thủ công header multipart với boundary tự đoán. Giá trị `Content-Type` của tệp trong policy khác với header `Content-Type: multipart/form-data` kèm boundary do thư viện sinh cho toàn request.

Trong trình duyệt, cấu hình CORS chỉ cho phép origin ứng dụng đã được phê duyệt và các phương thức/header cần thiết. CORS là quy tắc để trình duyệt đọc/gửi dữ liệu trong ngữ cảnh cross-origin, không phải cơ chế xác thực hay quyền sở hữu tệp. Một phản hồi upload thành công chỉ xác nhận bucket nhận đối tượng; nó chưa cấp trạng thái `READY` ở ứng dụng.

## 6. Xác minh và chốt đúng phiên bản trước khi công bố

Dữ liệu như MIME, metadata và callback “đã tải xong” từ client không chứng minh nội dung hợp lệ. Với PDF/ảnh/tệp nén, cần trình phân tích thích hợp chạy trong worker bị giới hạn tài nguyên, quét theo chính sách của tổ chức và kiểm soát rủi ro giải nén. Bài mẫu chỉ có văn bản thuần và sử dụng fixture vô hại.

### Tránh thay đổi nội dung giữa xác minh và tải xuống

Nếu URL upload còn hiệu lực, client có thể gửi lại tệp cho cùng key. Chỉ kiểm tra key rồi cho tải “phiên bản hiện tại” có thể khiến nội dung tải xuống khác nội dung worker đã xét duyệt. Thiết kế ở đây yêu cầu bucket bật versioning:

- Backend upload nhận `VersionId` từ kết quả ghi.
- Với direct upload, worker lấy version từ sự kiện lưu trữ được xác thực hoặc lấy `VersionId` từ `head_object` cho key cố định đã lưu trong DB.
- Mọi lần đọc để xác minh đều chỉ định version vừa lấy. Khi thành công, DB lưu đúng version đó.
- URL tải xuống luôn chỉ định version đã duyệt. Bản ghi `READY` không tự chuyển sang một version khác khi có lần ghi mới.

Nếu nhà cung cấp không hỗ trợ versioning phù hợp, phải thiết kế một cơ chế chốt nội dung bất biến khác trước khi đưa vào sử dụng; không lặng lẽ bỏ `VersionId` khỏi code. Versioning cũng không thay thế chính sách sao lưu và khôi phục.

Mã kiểm tra dưới đây chỉ đọc tối đa giới hạn cộng một byte, đóng body cả khi lỗi và trả về kết quả thuần dữ liệu. Với tệp mẫu 1 MiB, việc giữ dữ liệu trong bộ nhớ là có chủ đích. Đây không phải mẫu xử lý tệp nhiều GB.

```python
from contextlib import closing
from hashlib import sha256


@dataclass(frozen=True)
class Inspection:
    version_id: str
    size: int
    sha256_hex: str


def inspect_uploaded_version(
    s3_client,
    settings: StorageSettings,
    document: Document,
    version_id: str,
):
    version_id = require_version(version_id)
    response = s3_client.get_object(
        Bucket=settings.bucket,
        Key=document.key,
        VersionId=version_id,
    )
    with closing(response["Body"]) as body:
        data = body.read(MAX_BYTES + 1)

    if response.get("VersionId") != version_id:
        raise StorageContractError("Phản hồi không khớp phiên bản yêu cầu")
    if not 1 <= len(data) <= MAX_BYTES:
        raise ValueError("Dung lượng thực tế không hợp lệ")
    if response.get("ContentLength") != len(data):
        raise ValueError("Nội dung đọc được không đủ hoặc không khớp")
    if len(data) != document.expected_size:
        raise ValueError("Dung lượng khác lượt đăng ký")
    if response.get("ContentType") != CONTENT_TYPE:
        raise ValueError("Loại nội dung không được chấp nhận")
    data.decode("utf-8")
    if b"\x00" in data:
        raise ValueError("Không chấp nhận ký tự NUL trong văn bản")
    return Inspection(version_id, len(data), sha256(data).hexdigest())
```

Worker chỉ được gọi hàm này với bản ghi và version đã được liên kết theo quy trình tin cậy. Hàm không có actor vì worker dùng danh tính xử lý nội bộ, không phải một API công khai nhận bucket/key tùy ý. `get_object` hỗ trợ chỉ định `VersionId` và trả body dạng luồng; vì vậy cần quản lý việc đọc và đóng body. [Tham chiếu `get_object`](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/get_object.html).

Mã băm ở đây dùng để ghi nhận nội dung đã xét duyệt. Nếu không có giá trị kỳ vọng từ nguồn tin cậy thì nó không tự chứng minh nguồn gốc tệp. Không mặc định `ETag` là SHA-256 hoặc luôn là MD5 của toàn tệp, đặc biệt với multipart và các chế độ mã hóa.

### Trạng thái và giao dịch

```text
PENDING → VERIFYING → READY
    │          └──→ REJECTED
    └─────────────→ EXPIRED
```

Khi nhận yêu cầu hoàn tất, API kiểm tra chủ sở hữu rồi dùng cập nhật có điều kiện để giành xử lý `PENDING → VERIFYING`. Nếu đã `READY`, trả kết quả đã lưu; nếu đang xử lý, không tạo thêm công việc giống hệt. Ghi việc cần xử lý vào outbox trong cùng giao dịch với thay đổi trạng thái, sau đó dispatcher đưa vào hàng đợi.

Worker lấy version, kiểm tra nội dung và chỉ cập nhật `READY` cùng `version_id`, kích thước và mã băm nếu bản ghi vẫn thuộc lượt xử lý của nó. Lỗi nội dung dẫn tới `REJECTED`; lỗi mạng tạm thời giữ khả năng thử lại, không kết luận tệp sai. `VERIFYING` cần thời hạn thuê xử lý để tác vụ khác tiếp quản khi worker chết. Sự kiện và hàng đợi có thể giao lặp, nên định danh công việc và cập nhật trạng thái phải idempotent.

Cơ sở dữ liệu và bucket không chung một giao dịch ACID. Sau khi ghi đối tượng, tiến trình có thể chết trước khi lưu DB; sau khi tạo bản ghi, client cũng có thể không tải gì. Cần tác vụ đối soát bản ghi quá hạn, đối tượng không còn tham chiếu và hạn mức đã giữ. Mọi thao tác dọn dẹp phải giới hạn đúng bucket/prefix của môi trường và tuân thủ thời hạn lưu giữ đã được phê duyệt.

## 7. Cấp quyền tải xuống và phục vụ dữ liệu

API tải xuống nhận `document_id`, không nhận URL hoặc key. Nó lấy bản ghi được phép xem, kiểm tra trạng thái rồi mới gọi `download_url`. Trong bài mẫu, cùng chủ sở hữu và trạng thái `READY` là hai điều kiện bắt buộc. URL được ký cho một version cụ thể và yêu cầu phản hồi dạng tệp đính kèm.

Các tham số của `generate_presigned_url` gồm thao tác cần ký, tham số của thao tác và thời hạn. Chữ ký không làm phát sinh quyền mà danh tính ký chưa được cấp. [Tham chiếu `generate_presigned_url`](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/generate_presigned_url.html).

Không ghi URL đầy đủ vào log, analytics, lỗi gửi về hệ thống theo dõi hoặc dữ liệu HTML công khai. Phản hồi cấp link nên dùng `Cache-Control: no-store`. Khi điều hướng đến link, cân nhắc `Referrer-Policy: no-referrer` và tránh nhúng link vào trang có bên thứ ba không cần thiết.

Thu hồi quyền người dùng trong DB chặn lần xin link tiếp theo, nhưng không tự vô hiệu hóa ngay link đã phát. Nếu yêu cầu nghiệp vụ bắt buộc kiểm tra quyền ở từng lần đọc hoặc thu hồi tức thời, hãy chọn tải qua backend/proxy được kiểm soát thay cho link trực tiếp, đồng thời thiết kế chính sách cache phù hợp.

Với tải qua backend, có thể dùng `get_object` cho version đã duyệt và chuyển từng khối byte tới phản hồi HTTP. Phải đóng body khi hoàn tất hoặc client ngắt kết nối. Không đọc cả tệp lớn vào một biến `bytes`. Nếu bắt đầu gửi HTTP response rồi mới gặp lỗi đọc, không thể đổi lại mã trạng thái đã gửi; cần xử lý ngắt truyền, giám sát và cho client thử lại an toàn.

Boto3 là SDK đồng bộ. Trong ứng dụng ASGI, không đặt lời gọi I/O đồng bộ kéo dài trực tiếp trên event loop. Dùng cơ chế chạy đồng bộ trong thread pool có giới hạn của framework hoặc chuyển việc nặng sang worker. Với CLI, lỗi quyền cần mã thoát rõ ràng; không để chế độ debug in toàn bộ link và credentials ra terminal.

## 8. Quyền tối thiểu và cấu hình bucket

Một phương án tách nhiệm vụ là:

| Thành phần | Quyền cần xét | Không nên có mặc định |
| --- | --- | --- |
| Dịch vụ cấp upload | Ghi đối tượng trong vùng tải lên được chỉ định | Quản trị bucket, đọc mọi môi trường |
| Worker xác minh | Đọc metadata và version trong vùng xử lý | Công bố bucket công khai |
| Dịch vụ cấp download | Đọc version được ứng dụng cho phép | Xóa đối tượng, đổi policy |
| Tác vụ dọn dẹp | Xóa phần dữ liệu hết hạn theo phạm vi riêng | Quyền quản trị tài khoản |

Trong IAM của S3, thao tác ghi đối tượng tương ứng `s3:PutObject`; đọc phiên bản cụ thể cần xét `s3:GetObjectVersion`. Nếu quy trình lấy metadata của phiên bản hiện tại trước khi chốt version, cần xét `s3:GetObject` cho thao tác đó. Không có lý do cấp `s3:ListAllMyBuckets` chỉ để ứng dụng đọc một key đã biết. Danh sách đối tượng nên phục vụ đối soát bằng danh tính riêng; API danh sách tài liệu người dùng thường truy vấn DB.

Đây là bản thiết kế quyền, không phải policy triển khai hoàn chỉnh. Chính sách thực tế còn phụ thuộc tài khoản, tiền tố, mã hóa KMS, ràng buộc tổ chức và nhà cung cấp. Nếu dùng KMS, cần xác nhận cả quyền sử dụng khóa lẫn quyền object storage; một lớp cho phép không tự vượt qua lớp còn lại.

Các bất biến hạ tầng cần kiểm tra trước phát hành:

- Bucket riêng tư, chặn truy cập công khai theo cơ chế của nhà cung cấp; ví dụ không dùng ACL `public-read`.
- Chỉ truyền bằng TLS; mã hóa phía máy chủ và quản lý khóa được cấu hình thống nhất với policy.
- Versioning đang hoạt động theo hợp đồng của ứng dụng; lifecycle không xóa các version còn được bản ghi `READY` tham chiếu.
- CORS chỉ mở đúng origin/phương thức/header cần cho ứng dụng trình duyệt.
- Môi trường production không dùng credentials hoặc bucket của test/staging và ngược lại.
- Không đặt dữ liệu nhạy cảm vào key, tên file trong URL hoặc metadata nếu không cần thiết.

Presigned POST còn hạn có thể được gửi lại, sinh thêm phiên bản và chi phí. TTL ngắn, hạn mức cấp lượt tải, giới hạn tần suất, đối soát và vòng đời noncurrent versions cùng giải quyết phần này. Chỉ pin version tải xuống chưa giải quyết hoàn toàn chi phí lưu trữ.

## 9. Timeout, retry và chuyển tệp lớn

| Hiện tượng | Hành vi của ứng dụng | Điều cần tránh |
| --- | --- | --- |
| Chưa đăng nhập hoặc không có quyền | Từ chối trước khi gọi SDK | Ký link rồi mới kiểm tra chủ sở hữu |
| Lượt tải hết hạn | Cấp lại sau khi kiểm tra quyền, trạng thái, hạn mức | Để TTL rất dài để khỏi phải cấp lại |
| Mạng chậm, throttling, lỗi dịch vụ tạm thời | Retry hữu hạn trong ngân sách thời gian | Vòng lặp retry không giới hạn |
| Sai region, bucket hoặc credentials | Báo lỗi vận hành và sửa cấu hình | Mở rộng quyền hoặc tắt TLS để thử |
| Tệp thiếu/sai loại/sai dung lượng | Không chuyển sang `READY` | Tin callback của client |
| SDK trả 403/404 | Phân loại nội bộ theo mã lỗi và policy | Khẳng định mọi 403 đều là tệp không tồn tại |

Bắt ngoại lệ cụ thể như `botocore.exceptions.ClientError`, lỗi kết nối và timeout tại ranh giới tích hợp. Phân loại theo mã lỗi/phản hồi có cấu trúc thay vì so khớp câu thông báo. Trả thông báo ổn định cho người dùng; ghi request ID dịch vụ, thao tác, thời lượng và mã lỗi nội bộ nhưng không ghi token, chữ ký hay nội dung tệp.

Sau timeout ghi, đối tượng có thể đã được lưu dù ứng dụng chưa nhận phản hồi. Thử lại cùng key trong bucket có versioning có thể tạo thêm version. Dùng định danh lượt tải ổn định, pin version đã xác minh và đối soát; không coi retry tự động là bảo đảm “đúng một lần”.

Với tệp lớn, Boto3 có các hàm truyền quản lý như `upload_fileobj` và `download_fileobj`; `TransferConfig` điều chỉnh ngưỡng multipart và độ song song. `upload_fileobj` nhận đối tượng tệp ở chế độ nhị phân, không nhận chuỗi văn bản đã giải mã. [Tài liệu truyền tệp Boto3](https://docs.aws.amazon.com/boto3/latest/guide/s3.html), [tham chiếu `upload_fileobj`](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/upload_fileobj.html).

Khi mở rộng từ mẫu tệp nhỏ sang multipart, phải bổ sung cách thu nhận đúng version hoàn tất, hủy phiên upload bị bỏ dở, dọn multipart chưa hoàn tất và giới hạn tài nguyên. Không chỉ đổi giới hạn `MAX_BYTES` lên nhiều GB mà giữ nguyên cách đọc vào RAM. Độ song song của mỗi lượt truyền nhân với số request/worker có thể làm cạn socket và băng thông.

## 10. Kiểm thử bằng mock và fixture vô hại

Mục tiêu là kiểm chứng quyết định cấp quyền và tham số gửi SDK mà không có kết nối mạng. Mock chỉ chứng minh code gọi đúng theo hợp đồng đã mô tả; nó không chứng minh policy thật, chữ ký hay CORS hoạt động. Các kiểm thử tích hợp riêng cần chạy trên hạ tầng thử nghiệm được ủy quyền với dữ liệu giả, không nhắm vào hệ thống thật của người khác.

Đoạn sau minh họa kiểm thử cho các định nghĩa ở trên. Tên `storage_example` là tên module ví dụ khi người học đưa các phần mã vào dự án của mình. Không cần tạo client Boto3 hoặc đặt credentials để thực hiện các ca mock này.

```python
import io
import unittest
from dataclasses import replace
from unittest.mock import Mock
from uuid import UUID

from storage_example import (
    Actor, CONTENT_TYPE, DocumentUnavailable, InvalidDocumentState,
    PrivateObjectStore, StorageContractError, StorageSettings,
    inspect_uploaded_version, new_pending,
)


class StorageFlowTests(unittest.TestCase):
    def setUp(self):
        self.settings = StorageSettings(
            "test", "training-documents-test", "fixture-region"
        )
        self.s3 = Mock()
        self.store = PrivateObjectStore(self.s3, self.settings)
        self.owner = Actor(UUID("00000000-0000-4000-8000-000000000001"))
        self.other = Actor(UUID("00000000-0000-4000-8000-000000000003"))
        self.data = b"tai lieu mau\n"
        self.document = new_pending(self.owner, len(self.data), "test")

    def test_upload_form_has_exact_constraints(self):
        self.s3.generate_presigned_post.return_value = {
            "url": "https://object-storage.invalid/upload",
            "fields": {"policy": "INERT_FIXTURE"},
        }
        self.store.upload_form(self.owner, self.document)
        self.s3.generate_presigned_post.assert_called_once_with(
            Bucket=self.settings.bucket,
            Key=self.document.key,
            Fields={"Content-Type": CONTENT_TYPE},
            Conditions=[
                {"Content-Type": CONTENT_TYPE},
                ["content-length-range", len(self.data), len(self.data)],
            ],
            ExpiresIn=120,
        )

    def test_other_owner_is_rejected_without_sdk_call(self):
        with self.assertRaises(DocumentUnavailable):
            self.store.upload_form(self.other, self.document)
        self.assertEqual(self.s3.mock_calls, [])

    def test_pending_document_cannot_be_downloaded(self):
        with self.assertRaises(InvalidDocumentState):
            self.store.download_url(self.owner, self.document)
        self.assertEqual(self.s3.mock_calls, [])

    def test_ready_download_pins_the_approved_version(self):
        ready = replace(
            self.document, status="READY", version_id="fixture-version-1"
        )
        self.store.download_url(self.owner, ready)
        params = self.s3.generate_presigned_url.call_args.kwargs
        self.assertEqual(params["Params"]["Key"], ready.key)
        self.assertEqual(params["Params"]["VersionId"], "fixture-version-1")
        self.assertEqual(params["ExpiresIn"], 60)
        self.assertEqual(params["HttpMethod"], "GET")

    def test_inspection_closes_the_body(self):
        body = io.BytesIO(self.data)
        self.s3.get_object.return_value = {
            "Body": body,
            "VersionId": "fixture-version-1",
            "ContentLength": len(self.data),
            "ContentType": CONTENT_TYPE,
        }
        result = inspect_uploaded_version(
            self.s3, self.settings, self.document, "fixture-version-1"
        )
        self.assertEqual(result.size, len(self.data))
        self.assertEqual(len(result.sha256_hex), 64)
        self.assertTrue(body.closed)

    def test_missing_version_is_rejected_before_sdk_call(self):
        ready = replace(self.document, status="READY", version_id=None)
        with self.assertRaises(StorageContractError):
            self.store.download_url(self.owner, ready)
        self.assertEqual(self.s3.mock_calls, [])
```

Nên bổ sung các ca sau khi đưa lớp tích hợp vào ứng dụng:

- Tệp đúng biên 1 MiB được xét duyệt; tệp lớn hơn bị từ chối ngay ở lớp tiếp nhận.
- Tệp rỗng, sai số byte đăng ký, dữ liệu không giải mã UTF-8 và văn bản chứa NUL không thành `READY`.
- Body vẫn đóng khi kiểm tra metadata hoặc nội dung thất bại.
- Chủ sở hữu không được tải tài liệu `REJECTED`, `EXPIRED` hoặc `VERIFYING`.
- Key lệch môi trường bị từ chối trước khi ký; request không thể chọn bucket/region/endpoint.
- Hai yêu cầu hoàn tất cùng lúc chỉ tạo một lần chuyển trạng thái; thông báo worker giao lặp không đổi version đã duyệt.
- Timeout tạm thời không biến thành kết luận tệp sai; tác vụ có thể được tiếp quản sau khi hết lease.
- Phản hồi cấp link có `no-store`; log và sự kiện đo lường không chứa URL/chữ ký đầy đủ.

## Sản phẩm mẫu

**Kịch bản đầu-cuối:** Dịch vụ ghi chú nhận `b"tai lieu mau\n"` gồm 13 byte từ chủ sở hữu giả `00000000-0000-4000-8000-000000000001`. Chọn đường tải qua backend để nối các phần mã đã có thành một luồng nhỏ: đăng ký `PENDING`, ghi nội dung, kiểm tra đúng version, chốt `READY`, rồi cấp quyền tải xuống. Cấu hình là môi trường `test`, bucket giả `training-documents-test`, version giả `fixture-version-1`; mọi lời gọi SDK đều là mock.

**Sản phẩm đầu ra:** Đoạn `demo_storage_flow.py` dưới đây dùng `storage_example.py` đã ghép từ mục 3, 4 và 6. Khi chạy trong dự án đã cài phụ thuộc, nó chỉ thao tác bộ nhớ, không gọi `make_s3_client`, không gửi HTTP và không cần credentials. Các lần `replace` minh họa chuyển trạng thái trong bộ nhớ, không thay thế giao dịch DB, lease hay outbox ở mục 6.

```python
import io
from dataclasses import replace
from unittest.mock import Mock
from uuid import UUID

from storage_example import (
    Actor, CONTENT_TYPE, PrivateObjectStore, StorageSettings,
    inspect_uploaded_version, new_pending,
)


def main():
    settings = StorageSettings(
        "test", "training-documents-test", "fixture-region"
    )
    actor = Actor(UUID("00000000-0000-4000-8000-000000000001"))
    data = b"tai lieu mau\n"
    body = io.BytesIO(data)
    s3 = Mock(spec=["put_object", "get_object", "generate_presigned_url"])
    s3.put_object.return_value = {"VersionId": "fixture-version-1"}
    s3.get_object.return_value = {
        "Body": body,
        "VersionId": "fixture-version-1",
        "ContentLength": len(data),
        "ContentType": CONTENT_TYPE,
    }
    s3.generate_presigned_url.return_value = (
        "https://object-storage.invalid/download"
    )
    store = PrivateObjectStore(s3, settings)

    pending = new_pending(actor, len(data), settings.environment)
    written_version = store.upload_small_bytes(actor, pending, data)
    assert pending.status == "PENDING"
    verifying = replace(pending, status="VERIFYING")
    inspected = inspect_uploaded_version(
        s3, settings, verifying, written_version
    )
    ready = replace(
        verifying, status="READY", version_id=inspected.version_id
    )
    url = store.download_url(actor, ready)
    assert url == "https://object-storage.invalid/download"
    params = s3.generate_presigned_url.call_args.kwargs["Params"]
    assert params["VersionId"] == inspected.version_id
    assert body.closed
    print(
        f"{ready.status} | {inspected.size} byte | "
        f"{ready.version_id} | body_closed={body.closed}"
    )

    calls_before = list(s3.mock_calls)
    try:
        new_pending(actor, 0, settings.environment)
    except ValueError:
        assert s3.mock_calls == calls_before
        print("EMPTY_REJECTED | no new SDK call")
    else:
        raise AssertionError("Đăng ký tệp rỗng phải bị từ chối")


if __name__ == "__main__":
    main()
```

Đầu ra mong đợi, không chứa URL hay chữ ký:

```text
READY | 13 byte | fixture-version-1 | body_closed=True
EMPTY_REJECTED | no new SDK call
```

Phân tích các lựa chọn thiết kế:

1. **Tách ghi thành công khỏi được phép đọc:** `upload_small_bytes` trả version nhưng không tự đổi `PENDING` thành `READY`. Nội dung chỉ được công bố sau bước kiểm tra dung lượng, UTF-8, loại nội dung và phiên bản.
2. **Chốt danh tính nội dung:** Version lấy từ kết quả ghi đi vào hàm kiểm tra, bản ghi đã duyệt và tham số ký GET. Vì vậy lần ghi mới cho cùng key không tự đổi nội dung mà bản ghi `READY` tham chiếu.
3. **Tách môi trường khỏi request:** `StorageSettings` do điểm khởi động cung cấp; key được server tạo từ môi trường, actor và document ID. Client không chọn bucket hoặc danh tính ký.
4. **Giới hạn tài nguyên và quan sát:** Hàm kiểm tra chỉ đọc tối đa giới hạn cộng một byte và đóng body; đầu ra chỉ ghi trạng thái, số byte và version giả, không ghi quyền tải xuống.

**Nhánh biên:** Đăng ký tệp rỗng bị `new_pending` từ chối trước mọi lời gọi SDK. Nếu kiểm tra nội dung thất bại sau khi ghi, luồng thực tế lưu `REJECTED`, không phát URL tải xuống và để việc dọn version theo chính sách; lỗi mạng tạm thời được phân loại để thử lại, không bị quy thành lỗi nội dung.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Đổi bucket nhưng vẫn giữ khóa môi trường cũ | Biến credentials cũ có thể được SDK chọn; tiến trình gọi sai danh tính hoặc bị từ chối quyền | Tách cấu hình triển khai và role theo môi trường, loại biến thừa tại khởi động; kiểm tra danh tính mà không in bí mật |
| Cho rằng bucket riêng tư hoặc tiền tố theo chủ sở hữu là đủ | SDK chỉ xét quyền của dịch vụ, không biết ai đang đăng nhập; API có thể cấp quyền sai bản ghi | Lấy actor từ xác thực, truy vấn bản ghi trong phạm vi được xem và gọi kiểm tra quyền trước khi ký; ca mock không đủ quyền phải có 0 lời gọi SDK |
| Chỉ đặt `Content-Type` trong `Fields` của POST | Giá trị điền sẵn không tự tạo điều kiện policy tương ứng; hợp đồng cấp tải lên không được ràng buộc như dự kiến | Đặt giá trị tương ứng trong cả `Fields` và `Conditions`; thêm `content-length-range` đúng kích thước đăng ký và kiểm tra lại nội dung sau upload |
| Chuyển `READY` ngay khi client báo hoàn tất | Callback không chứng minh dung lượng hoặc nội dung hợp lệ; tài liệu chưa được duyệt có thể bị công bố | Chuyển có điều kiện sang `VERIFYING`, đọc version xác định, kiểm tra rồi mới lưu `READY` cùng version đã xét duyệt |
| Ký GET chỉ có key dù đã kiểm tra một version | Key có thể có nhiều version; lần đọc hiện tại không bảo đảm là nội dung đã duyệt | Lưu `version_id` trong DB và luôn truyền `VersionId` khi kiểm tra lẫn ký GET; thiếu version ổn định thì dừng thay vì tự lấy bản mới nhất |
| Thử lại vô hạn hoặc coi timeout ghi là chưa lưu | Request có thể treo quá deadline, tạo thêm version và chi phí khi ghi đã thành công nhưng phản hồi thất lạc | Đặt timeout và retry hữu hạn, giữ định danh lượt tải ổn định, xử lý công việc idempotent và đối soát các version không còn được tham chiếu |

## Bài thực hành

Mỗi bài là một tình huống độc lập. Chỉ dùng mock, UUID giả và fixture văn bản; không cấu hình tài khoản hoặc bucket thật. Khi không nêu khác, dùng `StorageSettings("test", "training-documents-test", "fixture-region")`, một actor giả hợp lệ và `b"tai lieu mau\n"` gồm 13 byte.

1. **Ghi backend và phân biệt trạng thái:** Tạo bản ghi mới với kích thước 13; mock `put_object` trả `{"VersionId": "fixture-version-1"}`. Viết kiểm thử khẳng định hàm ghi trả version này, gửi đúng bucket/key/body và bản ghi vẫn `PENDING`, chưa đủ điều kiện cấp tải xuống. Đầu ra là một ca kiểm thử với các assertion trên.
2. **Version mới sau khi duyệt:** Cho bản ghi trong DB là `READY` với `fixture-version-1`; riêng thông tin metadata giả cho biết version hiện tại đã là `fixture-version-2`. Viết kiểm thử ký tải xuống từ bản ghi DB, kiểm tra `Params["VersionId"]`, TTL và việc không tự tra lại version mới nhất. Đầu ra phải chứng minh vẫn chọn version 1.
3. **Hợp đồng ba endpoint:** Dịch vụ chỉ nhận văn bản UTF-8 không rỗng, tối đa 1 MiB, mỗi người chỉ xem tài liệu của mình. Với hai actor giả A và B, lập bảng cho đăng ký tải lên, báo hoàn tất và xin tải xuống: dữ liệu client được gửi, dữ liệu server phải lấy, điều kiện thành công và phản hồi khi B xin tài liệu của A. Đầu ra gồm ba hàng và quy tắc không gọi SDK khi không đủ quyền.
4. **Hạn mức và cạnh tranh:** Tài khoản giả có hạn mức 26 byte, đã dùng 13 byte, chưa có phần giữ chỗ; hai request cùng đăng ký thêm 13 byte. Sau đó hai request cùng báo hoàn tất cho lượt được nhận. Thiết kế giao dịch giữ hạn mức, điều kiện `PENDING → VERIFYING`, outbox và xử lý giao lặp. Đầu ra nêu số lượt được nhận, số byte giữ chỗ, số công việc logic và cách tiếp quản khi worker chết.
5. **Thu hồi quyền trong thiết kế tổng hợp:** Bản ghi giả đã `READY`, API vừa phát một URL GET TTL 60 giây; sau đó người dùng mất quyền và yêu cầu nghiệp vụ là chặn các lần đọc mới ngay. Lập quyết định kiến trúc phân biệt chặn cấp link mới với quyền của link đã phát, đề xuất đường tải đáp ứng yêu cầu và chính sách cache/log đi kèm. Không tạo link thật; đầu ra là quyết định có giới hạn bảo đảm rõ ràng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tạo `pending = new_pending(actor, 13, "test")`, tiêm mock rồi gọi `upload_small_bytes`. Assertion cốt lõi như sau; ghi thành công chỉ xác nhận một version tồn tại, chưa thay thế bước xét duyệt nên trạng thái không đổi:

   ```python
   s3.put_object.return_value = {"VersionId": "fixture-version-1"}
   result = store.upload_small_bytes(actor, pending, b"tai lieu mau\n")
   assert result == "fixture-version-1"
   assert pending.status == "PENDING"
   s3.put_object.assert_called_once_with(
       Bucket=settings.bucket,
       Key=pending.key,
       Body=b"tai lieu mau\n",
       ContentLength=13,
       ContentType="text/plain",
   )
   ```

   Gọi `download_url(actor, pending)` phải phát `InvalidDocumentState` và không gọi `generate_presigned_url`, vì chưa có `READY` cùng version đã duyệt.

2. Gán `s3.head_object.return_value = {"VersionId": "fixture-version-2"}` rồi gọi `download_url` với bản ghi `READY` chứa version 1. Kiểm tra `call_args.kwargs["Params"]["VersionId"] == "fixture-version-1"`, `ExpiresIn == 60`, `HttpMethod == "GET"` và `s3.head_object.assert_not_called()`. Bản ghi đã duyệt là nguồn quyết định nội dung, không phải metadata của version hiện tại.

3. Hợp đồng tối thiểu có thể là:

   | Endpoint | Client gửi | Server lấy hoặc tạo | Điều kiện và kết quả |
   | --- | --- | --- | --- |
   | Đăng ký | Kích thước dự kiến và tên hiển thị nếu có | Actor từ xác thực, ID/key từ server, bucket từ cấu hình, hạn mức từ DB | Còn quyền thêm và đủ hạn mức thì lưu `PENDING`, trả ID và biểu mẫu có hạn |
   | Hoàn tất | ID tài liệu | Bản ghi thuộc phạm vi được xem, version qua quy trình nội bộ tin cậy | Cùng chủ và đúng trạng thái thì giành `VERIFYING`, trả trạng thái xử lý; callback không làm tài liệu thành `READY` |
   | Tải xuống | ID tài liệu | Bản ghi, quyền hiện tại và version đã duyệt từ DB | Cùng chủ, `READY`, có version ổn định thì ký GET; phản hồi cấp link có `no-store` |

   Khi B yêu cầu bản ghi của A, trả lỗi nhất quán theo chính sách không tiết lộ tài liệu trước khi ký hay đọc object. Dữ liệu `owner_id`, key hoặc bucket do client tự gửi không quyết định quyền, vì chúng không phải kết quả xác thực hay tra cứu được tin cậy.

4. Giao dịch khóa/cập nhật có điều kiện bản ghi hạn mức theo bất biến `đã dùng + giữ chỗ + lượt mới <= hạn mức`; đồng thời ghi tài liệu `PENDING`. Chỉ **1 lượt** được nhận, giữ **13 byte**, tổng cam kết là **26 byte**; request còn lại nhận lỗi hết hạn mức. Với lượt đã nhận, chỉ cập nhật thắng điều kiện trạng thái mới ghi outbox có định danh công việc duy nhất. Hai báo hoàn tất tạo **1 công việc logic**, dù dispatcher/hàng đợi có thể giao nhiều lần. Worker dùng lease và token lượt xử lý để tác vụ cũ không ghi đè tác vụ đã tiếp quản; lease hết hạn mới cho tiếp quản. Khi duyệt thành công chuyển 13 byte từ giữ chỗ sang đã dùng trong một giao dịch, tránh cộng hai lần; nếu hết hạn/từ chối thì giải phóng đúng một lần sau xử lý bù trừ. DB và bucket không chung giao dịch nên vẫn cần đối soát đối tượng mồ côi.

5. Thu hồi trong DB chặn lần xin link tiếp theo, không bảo đảm hủy ngay URL trực tiếp đã phát. Chọn backend/proxy kiểm tra quyền hiện tại cho từng yêu cầu đọc mới, bucket vẫn riêng tư và không phát URL trực tiếp cho client. Đặt chính sách không lưu cache cho nội dung cần kiểm tra lại quyền; không ghi URL/chữ ký/nội dung vào log. Chỉ thay kiến trúc không tự hủy link cũ đang tồn tại: kế hoạch chuyển đổi phải xử lý quyền tạm thời còn hiệu lực theo khả năng của nhà cung cấp hoặc chờ hết hiệu lực trước khi tuyên bố đáp ứng. Không thể thu hồi byte người dùng đã tải; xử lý luồng đang truyền là quyết định nghiệp vụ riêng, không được hứa thu hồi tuyệt đối.

</details>

## Câu hỏi tự kiểm tra

1. Dấu `/` trong key có tự tạo thư mục và quyền sở hữu như hệ điều hành không?
2. Vì sao tiến trình có quyền `s3:GetObjectVersion` chưa đủ để kết luận người gọi API được xem tài liệu?
3. `Fields` và `Conditions` của presigned POST khác trách nhiệm như thế nào?
4. Vì sao không dùng `ETag` làm bằng chứng mặc định rằng nội dung là SHA-256 của toàn tệp?
5. Nếu đã đặt `read_timeout` cho SDK, vì sao API vẫn cần deadline tổng và giới hạn retry?
6. Các unit test tiêm mock có chứng minh policy bucket, chữ ký và CORS thật hoạt động không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. `/` là ký tự trong key dùng tổ chức tiền tố; quyền hạ tầng và quyền ứng dụng được cấu hình/kiểm tra riêng, không phát sinh từ cách đặt tên.
2. IAM xét danh tính tiến trình, còn quyền xem tài liệu phụ thuộc actor và bản ghi nghiệp vụ. API phải kiểm tra người gọi trước khi dùng khả năng đọc của dịch vụ để cấp tải xuống.
3. `Fields` cung cấp giá trị client gửi trong biểu mẫu; `Conditions` đặt ràng buộc của policy. Một trường tùy chỉnh chỉ được điền sẵn chưa có nghĩa đã được ràng buộc, nên cần cấu hình hai phần tương ứng và xác minh sau upload.
4. Ý nghĩa `ETag` phụ thuộc cơ chế lưu/multipart/mã hóa, không phải cam kết SHA-256 của toàn nội dung. Nếu cần nhận diện nội dung đã duyệt, tính mã băm rõ thuật toán trên đúng version; nếu cần kiểm chứng nguồn gốc còn phải có giá trị kỳ vọng tin cậy.
5. Timeout của một lần I/O không bao gồm toàn bộ xác thực, DB, các lần retry và phản hồi của API. Deadline tổng cùng retry hữu hạn giữ độ trễ và tài nguyên trong ngân sách thay vì kéo dài qua nhiều lần thử.
6. Không. Mock chỉ xác nhận quyết định nghiệp vụ và tham số gọi theo hợp đồng giả; policy, chữ ký, versioning và CORS cần quy trình nghiệm thu riêng trên môi trường thử nghiệm được ủy quyền, không suy ra từ việc mock trả thành công.

</details>

## Checklist trước khi xuất bản

- [ ] Cấu hình khởi động từ chối môi trường/bucket không khớp; request không chọn endpoint, region, bucket hoặc profile.
- [ ] Danh tính theo môi trường dùng quyền tối thiểu, không có khóa bí mật trong mã nguồn, image hoặc log; credentials phiên có đủ thành phần cần thiết.
- [ ] Mỗi đường cấp tải lên/tải xuống lấy actor từ xác thực, kiểm tra quyền và trạng thái trước khi gọi SDK; mock không đủ quyền có 0 lời gọi SDK.
- [ ] Biểu mẫu POST có TTL hữu hạn, key do server tạo và điều kiện dung lượng/loại nội dung tương ứng với `Fields` cùng bản ghi đăng ký.
- [ ] Lớp tiếp nhận giới hạn byte trước khi đọc toàn bộ; hàm kiểm tra giới hạn bộ nhớ và đóng body cả khi nội dung không hợp lệ.
- [ ] Tệp rỗng, sai dung lượng, sai UTF-8 hoặc chứa NUL không thành `READY`; lỗi mạng tạm thời không bị kết luận là tệp sai.
- [ ] Bucket đáp ứng hợp đồng versioning; DB lưu version đã duyệt, mọi lần đọc xét duyệt và ký tải xuống chỉ định đúng version đó.
- [ ] Bucket riêng tư, TLS được xác minh, mã hóa và CORS đúng cấu hình; lifecycle không xóa version còn được tài liệu hợp lệ tham chiếu.
- [ ] Phản hồi cấp link có `no-store`, TTL phù hợp yêu cầu thu hồi; log/analytics không chứa URL đã ký, credentials hoặc nội dung tệp.
- [ ] Retry hữu hạn trong deadline; giữ hạn mức, outbox, xử lý lặp và lease có tiêu chí nghiệm thu; đối soát giải phóng dữ liệu/hạn mức không còn tham chiếu đúng một lần.

## Tổng kết

Tích hợp object storage không kết thúc ở việc SDK ghi được một tệp. Một luồng hoàn chỉnh phải liên kết bản ghi nghiệp vụ với đối tượng riêng tư, kiểm tra quyền trước khi cấp khả năng truy cập, xác minh nội dung và chốt đúng phiên bản trước khi cho tải xuống. Cấu hình theo môi trường, danh tính có quyền tối thiểu, retry hữu hạn và kiểm thử bằng mock giúp cùng một thiết kế dùng được cho CLI, API và worker khi ứng dụng Python được đóng gói và phát hành.

## Tài liệu tham khảo

- [Boto3 — Credentials](https://docs.aws.amazon.com/boto3/latest/guide/credentials.html): Tra chuỗi nguồn credentials, role và credentials phiên khi tách danh tính theo môi trường.
- [Boto3 — Configuration](https://docs.aws.amazon.com/boto3/latest/guide/configuration.html): Tra cấu hình client, region, timeout, chữ ký và chế độ retry tại điểm khởi động.
- [Amazon S3 — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html): Tra quyền của danh tính ký, thời hạn và tính chất quyền truy cập tạm thời của URL.
- [Boto3 S3 Client — generate_presigned_post](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/generate_presigned_post.html): Tra `Fields`, `Conditions` và thời hạn khi cấp biểu mẫu tải lên có điều kiện.
- [Boto3 S3 Client — get_object](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/get_object.html): Tra `VersionId`, metadata phản hồi và body dạng luồng khi xác minh/tải đúng phiên bản.
