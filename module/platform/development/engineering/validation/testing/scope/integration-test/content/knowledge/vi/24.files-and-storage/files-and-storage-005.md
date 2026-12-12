# Metadata, content type và tính toàn vẹn dữ liệu tải lên

Một API nhận tệp có thể trả HTTP `201 Created` nhưng tệp lưu trong object storage bị cắt mất vài byte; cơ sở dữ liệu ghi `image/png` trong khi dữ liệu thực là một PDF; tên tệp gốc chứa chuỗi đường dẫn hoặc ký tự điều khiển; hoặc metadata do người dùng cung cấp bị phát ra nguyên vẹn ở `Content-Disposition` khi tải xuống. Những lỗi này thường không xuất hiện trong unit test chỉ mock `MultipartFile` hay `StorageClient`, vì rủi ro nằm ở **ranh giới HTTP → parser → validation → storage → database → download**.

**Metadata, content type và tính toàn vẹn dữ liệu tải lên** là cách thiết kế và kiểm thử hợp đồng cho byte content cùng metadata đi kèm: loại nội dung được khai báo khác loại nhận diện từ bytes ra sao, checksum được tính lúc nào, dữ liệu và metadata được commit qua hai hệ thống thế nào, và client có thể tải lại đúng **nội dung lẫn quyền truy cập** hay không. Một bộ integration test vững phải kiểm được dữ liệu thực đi qua API, storage và database; không chỉ khẳng định method Java được gọi.

Bài thuộc chương **Tệp và lưu trữ** trong học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần hướng tới kiểm thử tích hợp API, service, database, messaging và các phụ thuộc bên ngoài với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu để chạy ổn định trên CI. Ví dụ sử dụng Java/Spring Boot, PostgreSQL và object storage tương thích giao thức S3; chi tiết adapter/SDK, validation và status codes phải theo hợp đồng ứng dụng.

**Sau bài học, người học có thể:**

- Phân biệt metadata client khai báo, metadata do server tính và thông tin object store trả về.
- Kiểm tra multipart boundary, part headers, filename, `Content-Type`, byte length, extension và magic bytes.
- Xây chính sách allowlist file types, giới hạn dung lượng, chống path traversal/HTML execution và xử lý upload không tin cậy.
- Tính và xác minh checksum SHA-256 trên bytes thực, hiểu hạn chế của ETag và các dạng checksum do storage cung cấp.
- Kiểm upload qua HTTP đến object storage thật/stub, rồi tải xuống và đối chiếu nội dung, metadata, digest, access control.
- Thiết kế transaction/outbox/trạng thái upload khi PostgreSQL và object storage không thể commit nguyên tử như một database.
- Tạo JUnit/Spring TestContext/Testcontainers fixtures cho upload, lỗi streaming, retry, partial failure, concurrency và CI.
- Phân biệt kiểm toàn vẹn dữ liệu với virus scanning, authorization, encryption và kiểm chứng khả dụng của external storage.

## 1. Luồng upload có nhiều hợp đồng, không chỉ một POST

Một quy trình phổ biến cho backend giữ quyền điều phối upload:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Spring MVC API
    participant V as Upload Validator
    participant S as Storage Adapter
    participant O as S3-compatible Store
    participant DB as PostgreSQL
    C->>A: POST multipart/form-data
    A->>V: filename, declared MIME, bytes
    V-->>A: MIME allowlist, length, SHA-256
    A->>S: Put object (opaque storage key)
    S->>O: Upload actual bytes + safe metadata
    O-->>S: PutObject response
    A->>DB: Save file record + digest + status
    DB-->>A: Commit
    A-->>C: 201 Created + fileId + status
    C->>A: GET /files/{fileId}
    A->>DB: Check tenant and status
    A->>O: Read object by stored key
    O-->>A: Bytes
    A-->>C: Headers + bytes
```

Không phải dự án nào cũng upload qua backend: có mô hình client nhận **presigned URL** rồi upload trực tiếp tới object storage. Khi đó API không nhìn thấy bytes ngay lúc cấp URL và phải xác minh object sau upload bằng một bước finalize riêng. Hai mô hình cần bộ integration test khác nhau.

### 1.1. Các lớp thông tin không được đánh đồng

| Lớp | Giá trị ví dụ | Ai kiểm soát chính? | Mức độ tin cậy ban đầu |
|---|---|---|---|
| HTTP request `Content-Type` | `multipart/form-data; boundary=...` | Client | Không tin |
| Multipart part `Content-Type` | `image/png` | Client | Không tin |
| Multipart filename | `invoice.png` | Client | Không tin |
| Multipart form metadata | `description`, `category` | Client | Không tin |
| Payload bytes | PNG signature/actual content | Client | Không tin, cần inspect |
| Detected media type | `image/png` từ detector | Server detector | Có giới hạn; chỉ là phân loại |
| Computed size | Số bytes đã đọc | Server | Đáng tin hơn khai báo |
| Computed digest | SHA-256 trên bytes đã đọc | Server | Có giá trị nếu xác minh đúng điểm |
| Storage object key | `tenant/uuid/opaque-id` | Server | Không dùng raw filename |
| Storage ETag/version ID | ETag, VersionId | Storage | Không mặc định là checksum SHA-256 |
| DB file status | `PENDING`/`AVAILABLE`/`FAILED` | Application | Phải gắn đúng lifecycle |
| Response MIME/filename | `Content-Type`, `Content-Disposition` | Server | Phải escape và kiểm chính sách |

Nguyên tắc: **client mô tả điều nó muốn gửi; server phải kiểm điều thực sự nhận, điều thực sự lưu và điều thực sự cho phép tải xuống.**

## 2. Metadata là một phần của contract nhưng có độ tin cậy khác bytes

Một file record thường chứa:

```json
{
  "fileId": "b0a470fb-e449-4e27-9a86-09c62476ff03",
  "tenantId": "06449918-eb6a-47a4-a154-43d45ef89eca",
  "originalFilename": "Báo cáo tháng 12.pdf",
  "displayFilename": "Bao-cao-thang-12.pdf",
  "declaredContentType": "application/pdf",
  "detectedContentType": "application/pdf",
  "sizeBytes": 18423,
  "sha256Hex": "a17b0d4a5a3e4b8f1fddc421ec9c6bb4afabddfcbbd4f3f49f9a09b59be66ca0",
  "storageKey": "uploads/tenant-06449918/file-b0a470fb",
  "storageVersionId": null,
  "status": "AVAILABLE",
  "uploadedAt": "2026-12-12T03:00:00Z"
}
```

Giá trị digest/size/storage key ở đây chỉ là **minh họa định dạng**, không phải checksum thật của một tệp được cung cấp. Trong test thực, checksum phải được tính từ fixture bytes và đối chiếu đầu-cuối.

### 2.1. Tách nguồn gốc của field

Một schema tốt giúp biết trường nào được lấy từ đâu:

- `originalFilename`: client cung cấp; có thể lưu phục vụ hiển thị sau khi giới hạn độ dài và normalize, nhưng **không dùng làm filesystem path hoặc object key trực tiếp**.
- `declaredContentType`: client cung cấp; dùng audit hoặc kiểm chính sách *đối chiếu*, không coi là bằng chứng nội dung.
- `detectedContentType`: server xác định từ bytes bằng detector tin cậy theo mức cần thiết.
- `sizeBytes`: server đếm bytes thực.
- `sha256Hex`: server tính từ **đúng bytes được lưu** hoặc tải lại, không nhận mù từ header client.
- `storageKey`: server tạo bằng ID không đoán được hoặc cấu trúc có ownership; không để client tự truy cập object của tenant khác.
- `status`: phản ánh upload đã hoàn tất và qua những bước validation/security processing nào.
- `storageVersionId`: nếu bucket có versioning và adapter dùng nó, lưu để đọc đúng object version theo contract.

### 2.2. Không tiết lộ metadata nội bộ trong public API

Một API response có thể chỉ trả `fileId`, tên hiển thị, size, media type, digest nếu được phép và trạng thái xử lý. Không nhất thiết tiết lộ bucket name, raw object key, storage credentials, internal endpoint, malware scan logs hoặc thông tin tenant nội bộ. Response cần gắn authorization; có `fileId` không đồng nghĩa caller có quyền tải bytes.

## 3. HTTP `Content-Type`: request envelope khác part content type

Ví dụ HTTP multipart ở mức hình thức:

```http
POST /api/v1/files HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

<binary file bytes>
--example-boundary
Content-Disposition: form-data; name="description"

Ảnh đại diện
--example-boundary--
```

Đây là sơ đồ dễ đọc, không phải chuỗi HTTP bytes chính xác để dùng làm binary fixture. Với client thật, thư viện HTTP/multipart encoder cần viết boundaries và CRLF đúng.

Phân biệt:

1. **Request `Content-Type: multipart/form-data`** cho biết encoding của toàn request.
2. **Part `Content-Type: image/png`** là tuyên bố về riêng file part.
3. **Tên file trong `Content-Disposition`** là metadata của part.
4. **Bytes thực** có thể là PNG, JPEG, PDF, plain text, HTML, ZIP, dữ liệu hỏng hoặc polyglot.

### 3.1. Hành vi khi thiếu/sai HTTP Content-Type

Một số ca cần test qua HTTP layer:

| Request | Kỳ vọng thường gặp, phải chốt theo API |
|---|---|
| Multipart hợp lệ, file part đúng tên | Tiếp tục kiểm nội dung |
| `Content-Type: application/json` vào endpoint chỉ nhận multipart | 415 Unsupported Media Type hoặc lỗi binding theo cấu hình |
| Multipart có boundary lỗi | 400 hoặc lỗi parser quy định, không gọi storage |
| Không có required file part | 400 theo validation/binding |
| File part rỗng | 400/422 nếu contract cấm empty |
| Hai file parts khi chỉ cho một | Reject/định nghĩa rõ, không chọn ngẫu nhiên |
| Có metadata form fields ngoài allowlist | Ignore/reject theo contract, không tự cấp quyền |
| Part MIME bị khai man | Không lưu như media type hợp lệ |

Status thực tế phụ thuộc Spring MVC, exception handlers và web server; không viết test bằng cách đoán framework **luôn** chọn 415/400/422 trong mọi version. Xác định contract trước, rồi assertion chính xác.

## 4. Filename là dữ liệu nguy hiểm, không phải đường dẫn

Multipart `getOriginalFilename()` có thể mang đường dẫn, Unicode, ký tự điều khiển hoặc chuỗi dễ khai thác khi gửi lại trong HTTP response. Một số ví dụ cần kiểm:

```text
report.pdf
../report.pdf
../../etc/passwd
..\..\Windows\system.ini
C:\fakepath\photo.png
..%2Fsecret.txt
a%0D%0ASet-Cookie:%20dangerous
"onerror=alert(1).png
nghiệm-thu-12-2026.pdf
.hidden
very-very-long-name....png
```

Không phải mọi chuỗi trên đều nguy hiểm trong mọi nơi lưu: mối nguy thay đổi theo cách parser, URL decoder, filesystem, browser và logging xử lý. Nhưng **không bao giờ nối trực tiếp raw filename vào đường dẫn storage**:

```java
// Không an toàn:
Path target = uploadRoot.resolve(
    multipartFile.getOriginalFilename()
);
multipartFile.transferTo(target);
```

Client có thể kiểm soát tên file. Cần tạo key opaque độc lập:

```java
String fileId = UUID.randomUUID().toString();
String storageKey = "uploads/" + tenantId
    + "/" + fileId;
```

Nếu phải lưu bản gốc trên local filesystem, resolve/normalize, kiểm target vẫn nằm trong root, ngăn symlink escape theo threat model, dùng permissions hạn chế và filesystem temp directory riêng. Đối với object storage, tránh coi `/` trong key như filesystem sandbox bảo mật; phải kiểm authorization theo **metadata/application principal**, không chỉ prefix.

### 4.1. Tên hiển thị cần normalize và escape ở đúng nơi

Một tên Unicode tiếng Việt có thể được giữ làm display name nhưng cần:

- Giới hạn ký tự và độ dài bytes sau encoding.
- Loại hoặc escape CR/LF/control chars, NUL và path separators nếu policy không cho.
- Quy định Unicode normalization khi so sánh, logging và uniqueness.
- Escape phù hợp với HTML output để không gây XSS khi hiển thị.
- Dùng helper xây `Content-Disposition` đúng chuẩn, không nối string raw với dấu ngoặc kép.
- Không dựa vào extension để quyết định nội dung an toàn.

Test nên tải lại file có tên tiếng Việt và tên chứa dấu ngoặc kép rồi xác minh header không bị injection/truncation.

## 5. MIME type: khai báo, nhận diện và policy cho phép

**MIME/media type** như `image/png` hay `application/pdf` mô tả định dạng dự kiến. Có ba nguồn:

- **Declared**: client gửi `Content-Type` của part.
- **Detected**: service đọc header/magic bytes hoặc dùng thư viện detector.
- **Validated**: policy của ứng dụng kết luận nội dung có được chấp nhận trong ngữ cảnh đó hay không.

Ví dụ một PDF thường bắt đầu bằng dấu hiệu `%PDF-`; PNG có signature bytes chuẩn; JPEG có các marker đầu file. Magic bytes hữu ích nhưng **không chứng minh tệp không độc hại** hoặc toàn bộ file đúng cấu trúc.

### 5.1. Ba sự kiện hay bị đánh đồng

| Câu khẳng định | Đủ chứng minh bằng... | Chưa đủ để kết luận |
|---|---|---|
| “Client khai PNG” | Part `Content-Type: image/png` | Payload là PNG |
| “Signature giống PNG” | Magic bytes đầu file | File parse được đầy đủ, an toàn |
| “PNG parse được” | Decoder/cấu trúc định dạng | Không có exploit, metadata nhạy cảm hoặc resource bomb |
| “Tệp không đổi trong pipeline” | Digest đầu-cuối có so sánh | Tệp không nhiễm mã độc |
| “User có quyền upload PNG” | Authorization/tenant policy | Tệp an toàn cho người khác tải |
| “Storage trả `ETag`” | PutObject response | SHA-256 end-to-end đã được xác minh |

### 5.2. Content-type policy theo use case

| Use case | Policy nên cân nhắc |
|---|---|
| Avatar | Chỉ cho một số image formats, decode và re-encode nếu cần |
| Hợp đồng PDF | MIME + cấu trúc PDF, quét malware, hạn chế active content theo policy |
| CSV import | Text encoding, row/column limits, parser validation và chống formula injection khi xuất |
| ZIP attachment | Kiểm archive entry paths, zip bomb, nested depth/expanded size |
| Media upload | Dung lượng, stream constraints, metadata extraction trong sandbox, transcoding |
| Executable attachments | Thường không cho tải công khai hoặc buộc download/scan, security policy riêng |
| Markdown/HTML | Tránh render inline dưới origin tin cậy nếu chưa sanitize/sandbox |
| Generic document store | Có thể nhận `application/octet-stream` nhưng phát download an toàn |

“Chấp nhận PDF” không có nghĩa “được hiển thị inline trên trình duyệt trong origin ứng dụng”. Nếu tệp do người dùng kiểm soát, chính sách serve nên tránh active content/sniffing không mong muốn.

## 6. Magic bytes và content sniffing có giới hạn

Có thể dùng Apache Tika hoặc thư viện phát hiện MIME phù hợp để nhận diện content. Một hàm minh họa:

```java
import org.apache.tika.Tika;

public final class FileTypeDetector {
    private final Tika tika = new Tika();

    public String detect(byte[] content) {
        return tika.detect(content);
    }
}
```

API và mức độ kiểm tra còn tùy Tika version/configuration. Dùng bytes đầu file hoặc Tika detector không có nghĩa đã thực hiện **full parsing**; một số formats cần đọc sâu. Nếu tệp rất lớn, không nên mặc định tải toàn file vào RAM chỉ để phát hiện type.

### 6.1. Negative test cần gửi bytes giả mạo

```text
Declared image/png + actual PDF bytes
Declared application/pdf + HTML bytes
Filename photo.png + actual JavaScript/HTML
Filename doc.pdf + truncated PDF
Declared image/jpeg + zero-length bytes
Declared application/octet-stream + valid PNG bytes
```

Ứng dụng cần quyết định một trong các chính sách nhất quán:

1. **Strict match**: declared media type phải khớp detected type (có whitelist aliases/normalization).
2. **Server authoritative**: bỏ qua declared MIME, lưu detected type.
3. **Unrecognized generic**: nhận như binary nhưng luôn tải dạng attachment ở endpoint giới hạn.
4. **Reject unsafe types**: trả validation error trước khi tạo object công khai.

Tránh cho phép một tệp HTML active chỉ vì client khai `image/png`. Những alias như `image/jpg` so với `image/jpeg` cần được normalize theo contract, không xem khác chuỗi thô là sai nếu chính sách hỗ trợ.

### 6.2. Polyglot files và parser differences

Một file có thể được nhiều parser hiểu theo nhiều cách (polyglot) hoặc chứa metadata/embedded scripts. Magic bytes không đủ để quyết định liệu trình duyệt sẽ thực thi active content. Phải xét **cách nội dung được trả về** (inline/attachment, `X-Content-Type-Options: nosniff`, content security policy, separate download origin) và khả năng xử lý an toàn của downstream parsers.

## 7. Chấp nhận upload nên dựa trên một validation pipeline

Thứ tự kiểm tra gợi ý:

```mermaid
flowchart TD
    A["Authenticated upload request"] --> B{"User/tenant allowed?"}
    B -- No --> E403["403 Forbidden"]
    B -- Yes --> C{"Request/multipart valid?"}
    C -- No --> E400["400 / 415 by contract"]
    C -- Yes --> D{"Size within limits?"}
    D -- No --> E413["413 Payload Too Large"]
    D -- Yes --> E["Parse allowed metadata + safe filename"]
    E --> F["Stream bytes, count size, SHA-256"]
    F --> G{"MIME/format policy passes?"}
    G -- No --> E422["Reject + cleanup staging"]
    G -- Yes --> H["Store object (private staging)"]
    H --> I["Persist metadata + status"]
    I --> J["Scan / finalize when required"]
    J --> K["AVAILABLE or QUARANTINED"]
```

Không phải API nào cũng trả các status giống nhau; `400`/`415`/`413`/`422` là các lựa chọn cần được định nghĩa. Một số systems scan async và trả `202 Accepted`/`PENDING` trước khi object được công bố.

### 7.1. Kiểm sớm nhưng không đánh mất kiểm cuối

- AuthN/AuthZ và request type nên được kiểm trước khi làm I/O lớn nếu có thể.
- Giới hạn streaming bytes phải được thực thi ngay khi đọc, không chỉ tin `Content-Length` client.
- Magic bytes có thể kiểm khi đọc một đoạn đầu, nhưng file structure/decompression/malware scan cần bước riêng.
- Digest phải tính trên **bytes thực được lưu**; không thay bằng declared checksum vô điều kiện.
- Nếu upload streaming bị lỗi, cleanup staging/key/DB status theo contract.
- Nếu storage thành công nhưng database commit fail, cần orphan cleanup/reconciliation.

## 8. Dung lượng và streaming: size thật khác declared size

HTTP `Content-Length` có thể vắng mặt (chunked transfer) hoặc không phản ánh kích thước file part sau multipart envelope. `MultipartFile.getSize()` là kích thước framework parser ghi nhận, nhưng nếu ứng dụng chuyển tiếp một `InputStream` tới storage, nó vẫn cần kiểm bytes read và giới hạn trên đúng đường streaming.

### 8.1. Giới hạn hai tầng

1. **Container/framework limit**: ví dụ Spring multipart max-file-size và max-request-size.
2. **Business/storage limit**: một tenant được gửi file tối đa 15 MiB, tối đa 10 files trong request hoặc tổng quota theo policy.

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 15MB
      max-request-size: 18MB
```

Giới hạn này chỉ là ví dụ cho Spring MVC Servlet; Spring WebFlux có cơ chế khác. Server/proxy có thể áp dụng giới hạn trước khi request vào Spring; khi test từ MockMvc không nhất thiết tái hiện tất cả multipart size limits của servlet container/proxy.

### 8.2. Đếm bytes trong stream có giới hạn

```java
public static long copyWithLimitAndDigest(
        InputStream in,
        OutputStream out,
        long maxBytes,
        MessageDigest digest) throws IOException {

    byte[] buf = new byte[8192];
    long count = 0;

    int read;
    while ((read = in.read(buf)) != -1) {
        if (read == 0) {
            continue;
        }
        if (count > maxBytes - read) {
            throw new FileTooLargeException(maxBytes);
        }

        out.write(buf, 0, read);
        digest.update(buf, 0, read);
        count += read;
    }

    return count;
}
```

Giả định `maxBytes` không âm, `FileTooLargeException` là exception do ứng dụng định nghĩa, `MessageDigest` được tạo cho SHA-256 trước khi gọi. Dùng `count > maxBytes - read` giúp tránh một số phép cộng vượt giới hạn số nguyên. Bản production cần timeout, quota, cancellation, backpressure, xử lý read returning zero phù hợp nguồn dữ liệu và đóng streams đúng ownership.

**Quan trọng:** hàm này chỉ bảo đảm bytes được ghi ra `OutputStream` và digest phản ánh bytes đã đọc tại stream boundary ấy; nó **chưa** bảo đảm object store đã persist chính xác bytes đó nếu không kiểm response/checksum/readback tại ranh giới storage.

### 8.3. Không load toàn bộ file vào memory nếu không cần

`getBytes()` trên `MultipartFile` có thể phù hợp fixture nhỏ hoặc file-size limit rất nhỏ, nhưng file 500 MiB x hàng chục concurrent uploads có thể vượt heap. Với file lớn:

- Stream qua bounded buffers.
- Dùng temporary file/private staging với quota.
- Tính digest trong lúc copy.
- Định nghĩa cleanup khi client cancel hoặc network write fail.
- Phân bổ upload timeout và connection pool.
- Test ở size boundaries và nhiều uploads đồng thời.

## 9. SHA-256 checksum: kiểm cái gì, tính ở đâu?

Một checksum cryptographic như SHA-256 giúp kiểm **tính toàn vẹn byte content** tại các ranh giới. Nó không tự chứng minh virus scan, người upload có quyền, nội dung có ý nghĩa đúng hoặc dữ liệu không bị cố ý thay đổi bởi nguồn đáng tin.

Ví dụ Java:

```java
MessageDigest sha = MessageDigest.getInstance("SHA-256");
byte[] bytes = "xin chào".getBytes(StandardCharsets.UTF_8);
byte[] digest = sha.digest(bytes);
String hex = HexFormat.of().formatHex(digest);
```

`HexFormat` yêu cầu Java version hỗ trợ; project cũ có thể dùng thư viện hex khác. Trong integration test, luôn tính SHA-256 từ fixture bytes và đối chiếu với digest được lưu, không dùng một giá trị hex đặt sẵn không khớp.

### 9.1. Ba digests thường bị nhầm

| Digest | Do ai cung cấp? | Có ý nghĩa |
|---|---|---|
| `clientProvidedSha256` | Client | Khai báo cần đối chiếu, không tự đáng tin |
| `serverComputedSha256` | Server upload path | SHA-256 của bytes server thực đọc |
| `storedObjectSha256` | Object store checksum API hoặc server readback | Bằng chứng ở storage boundary nếu semantics tương thích |

Nếu client cung cấp SHA-256, server nên **so với digest tự tính**, không chỉ ghi lại. Nếu object store hỗ trợ checksum request/trailer, cần kiểm thuật toán, encoding (hex/base64), vùng dữ liệu được tính và SDK operation có sử dụng giá trị đó thật hay không.

### 9.2. ETag không phải SHA-256 hay MD5 mặc định

Với object storage giao thức S3, **ETag** là opaque identifier/version-related field; trong một số trường hợp upload đơn giản trên hệ thống cụ thể nó có thể tương ứng MD5, nhưng với multipart uploads, encryption, copy và provider-specific behavior thì không thể giả định. **Không viết**:

```java
assertThat(putResponse.eTag()).isEqualTo(sha256Hex);
```

Thay vào đó, dùng checksum feature có contract rõ hoặc tải bytes từ object store về và tính SHA-256 độc lập khi cần chứng minh end-to-end integrity. S3 `VersionId` (nếu bucket bật versioning) cũng không thay SHA-256.

### 9.3. Không tự động dùng checksum làm object key trên dữ liệu nhiều tenant

Content-addressable key theo SHA-256 giúp deduplicate nhưng có privacy/cross-tenant risks: nếu người dùng đoán được digest của một tài liệu nhạy cảm, key hoặc existence API có thể tiết lộ sự tồn tại của tài liệu. Khi dùng global content dedup, cần thiết kế authorization, reference counting, encryption, tenant isolation và deletion semantics; test cross-tenant không được suy digest giống nhau → quyền truy cập chung.

## 10. Tính toàn vẹn phải kiểm cả vòng tải xuống

Một upload endpoint chỉ trả `201` sau `PutObject` không đủ. Test end-to-end cần:

1. Tạo fixture bytes được biết chính xác.
2. Gửi multipart request hoặc presigned upload theo đường thật.
3. Nhận `fileId` và trạng thái hợp đồng.
4. Đọc DB metadata: size, type, digest, object key, tenant, status.
5. Đọc object store qua adapter/SDK hoặc `GET /files/{fileId}`.
6. So byte arrays **toàn bộ**, không chỉ length.
7. Tính SHA-256 từ downloaded bytes và đối chiếu stored digest.
8. Kiểm response `Content-Type`, `Content-Disposition`, `Content-Length` khi có.
9. Kiểm authorization: user khác tenant không tải được object.
10. Cleanup theo fileId/storage key do test sở hữu.

### 10.1. Bảng assertion ở các lớp

| Lớp | Assertion chính | Phòng lỗi |
|---|---|---|
| API upload | Status, validation errors, response ID | Binding/contract |
| Storage adapter | Bucket/key và bytes thật | Lưu nhầm object/đứt dữ liệu |
| Database | Metadata đã commit | Bản ghi và object không khớp |
| API download | Headers/body bytes | Trả sai MIME, filename hoặc dữ liệu |
| Security | Tenant/object ownership | IDOR/ACL leakage |
| Retry/concurrency | Một logical object hoặc version hợp lệ | Double write, duplicate DB rows |
| Failure recovery | Orphan/FAILED/PENDING xử lý được | Storage/DB inconsistent |
| Event processor | Scan thumbnail/indexing theo đúng file ID/version | Eventual consistency/side effects |

## 11. Thiết kế API contract cho upload và download

Một REST API cho tệp có thể công bố:

| Endpoint | Request | Kết quả |
|---|---|---|
| `POST /api/v1/files` | `multipart/form-data` có `file` và metadata | `201 Created` khi AVAILABLE; `202 Accepted` nếu scan async |
| `GET /api/v1/files/{id}` | Credentials + file ID | Bytes + safe download headers |
| `GET /api/v1/files/{id}/metadata` | Credentials | Sanitized metadata theo quyền |
| `DELETE /api/v1/files/{id}` | Credentials + precondition/version nếu cần | Soft delete/deletion job |
| `POST /api/v1/uploads/initiate` | Ý định upload, type/size/quota | Upload session/presigned URL |
| `POST /api/v1/uploads/{id}/complete` | Session, checksum và parts | Server verify object rồi finalize |

Nếu scan chưa xong nhưng API trả `201` và `AVAILABLE` để tải public ngay, có thể lộ tệp chưa được kiểm bảo mật. Khi scan bất đồng bộ, `202 Accepted` cùng trạng thái `PENDING_SCAN` thường mô tả trung thực hơn; hợp đồng phải chỉ rõ khi nào file có thể tải.

### 11.1. Metadata response

```json
{
  "id": "7d5fd65a-aefb-4e9a-a3ab-a72ae2d2aab3",
  "filename": "Chung-tu-giao-hang.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 43210,
  "sha256": "<computed-64-hex-characters>",
  "status": "AVAILABLE"
}
```

`sha256` ở ví dụ là ký hiệu vị trí giá trị do server tính, **không phải** digest thật; bài test phải tự tính từ fixture và kiểm đúng 64 ký tự hex hoặc dạng encoding khác nếu contract đã công bố.

### 11.2. Khi trả nội dung, headers cũng là contract

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
X-Content-Type-Options: nosniff
Content-Length: 12345

<exact stored PDF bytes>
```

Length chỉ là ví dụ; response streaming/chunked có thể không có `Content-Length`. Khi nội dung người dùng kiểm soát có khả năng thực thi trong browser, `attachment`, `nosniff`, CSP/origin tách biệt là các lớp hạn chế rủi ro; không thay thế scanning hoặc sandbox.

### 11.3. Unicode và Content-Disposition

```java
ContentDisposition cd = ContentDisposition
    .attachment()
    .filename(safeDisplayName, StandardCharsets.UTF_8)
    .build();

headers.setContentDisposition(cd);
headers.setContentType(
    MediaType.parseMediaType(verifiedContentType)
);
headers.add("X-Content-Type-Options", "nosniff");
```

Dùng helper của Spring/HTTP library đúng phiên bản để escape/encode, đừng nối raw original filename vào header. Test tên tiếng Việt, dấu ngoặc kép, CR/LF, tên cực dài và xác minh response không thêm header lạ. Nếu dùng browser inline rendering, kiểm quyền và active-content risk của từng media type.

## 12. PostgreSQL schema ràng buộc metadata với object

```sql
CREATE TABLE stored_files (
    file_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    original_filename TEXT NOT NULL,
    safe_filename TEXT NOT NULL,
    declared_content_type TEXT,
    detected_content_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    sha256_hex CHAR(64) NOT NULL,
    storage_bucket TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    storage_version_id TEXT,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ready_at TIMESTAMPTZ,
    deleted_at TIMESTAMPTZ,
    UNIQUE (storage_bucket, storage_key),
    CONSTRAINT ck_stored_files_status CHECK (
        status IN (
            'PENDING_UPLOAD',
            'PENDING_SCAN',
            'AVAILABLE',
            'QUARANTINED',
            'FAILED',
            'DELETING',
            'DELETED'
        )
    )
);

CREATE INDEX idx_stored_files_tenant_status
    ON stored_files (tenant_id, status);
```

Schema chỉ là ví dụ; ứng dụng có thể có nhiều versions, legal holds, audit rows và upload sessions. Không set `AVAILABLE` vì DB row đã insert mà object chưa được verify hoặc chưa qua scan bắt buộc.

### 12.1. File lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING_UPLOAD
    PENDING_UPLOAD --> PENDING_SCAN: Verified object bytes
    PENDING_UPLOAD --> FAILED: Upload/validation error
    PENDING_SCAN --> AVAILABLE: Safe scan result
    PENDING_SCAN --> QUARANTINED: Unsafe content
    PENDING_SCAN --> FAILED: Scan service error
    AVAILABLE --> DELETING: Authorized deletion
    QUARANTINED --> DELETING: Cleanup policy
    FAILED --> DELETING: Cleanup policy
    DELETING --> DELETED: Object delete confirmed
```

Nếu không scan, hệ thống có thể cho `PENDING_UPLOAD → AVAILABLE` sau khi verify đủ điều kiện. Test phải cấm public `GET` khi `PENDING_SCAN` hoặc `QUARANTINED` nếu policy yêu cầu.

### 12.2. Object overwrite làm metadata cũ sai

Một row có `sha256Hex` của version V1 nhưng key bị ghi đè V2 là lỗi integrity dù DB còn đúng. Giải pháp:

- Immutable opaque key mới cho mỗi upload/version.
- Object versioning với `versionId` được lưu và dùng khi đọc.
- Atomic conditional writes nếu storage/API hỗ trợ.
- Idempotency key của upload request để retry không tạo/ghi đè object sai.
- Không để client chỉ định key hoặc copy object trái quyền.

`HEAD` rồi `PUT` tách rời không bảo vệ race giữa hai writers. Muốn bảo đảm không overwrite, dùng storage preconditions/immutability thật và test concurrency.

## 13. PostgreSQL transaction không bao trùm object storage

Có hai failure windows cơ bản:

```text
PutObject thành công; DB COMMIT thất bại
=> Orphan object không có row/fileId.

DB row AVAILABLE commit; PutObject thất bại
=> File báo sẵn sàng nhưng bytes không tồn tại.
```

`@Transactional` của Spring không tự rollback `PutObject` khi DB transaction rollback. Object store và PostgreSQL là hai resource managers khác nhau; cần state machine/compensation/reconciliation.

### 13.1. Hai mẫu quản lý vòng đời

**Mẫu A — Upload rồi DB finalize:**

1. Validate authorization/request.
2. Stream vào private staging object, compute digest.
3. Verify object/checksum, tiếp tục scan nếu cần.
4. Commit metadata `AVAILABLE` hoặc `PENDING_SCAN`.
5. Nếu DB commit fail, delete staging object có kiểm soát hoặc tạo orphan cleanup task.
6. Background reconciliation chỉ xóa objects quá hạn và thuộc ownership.

**Mẫu B — DB intent rồi upload:**

1. Commit `PENDING_UPLOAD` row cùng fileId/idempotency key.
2. Upload object key riêng.
3. Verify bytes và metadata.
4. Chuyển trạng thái bằng optimistic update/CAS sang `PENDING_SCAN` hoặc `AVAILABLE`.
5. Khi storage lỗi, đánh dấu `FAILED`/retryable theo contract.
6. Reconciler dọn upload intents bị bỏ dở.

Chọn mẫu theo direct upload, scan cost, latency, quota và nhu cầu audit. Test phải fault-inject ở cả hai phía, không chỉ kiểm success.

### 13.2. Orphan cleanup cần quyền sở hữu

Một job xóa toàn `staging/*` trong shared bucket có thể xóa upload còn chạy của người khác. Lưu owner, creation time/lease, object key/version và chính sách an toàn; chỉ cleanup file do test/job sở hữu và đã quá hạn. Khi bucket bật versioning/legal hold, xóa key và xóa một object version có semantics khác; phải kiểm đúng policy.

### 13.3. Async scan phải gắn với object version

```text
File F, object version V1 -> PENDING_SCAN
Scanner xử lý V1 (chậm)
Client cập nhật F -> object version V2
Scanner trả kết quả V1 = SAFE

Không được set V2 = AVAILABLE dựa trên scan của V1.
```

Scanner/thumbnail worker nhận `fileId` và immutable object version/content digest; khi callback về, update DB status bằng CAS yêu cầu version hiện tại khớp. Message retry phải idempotent, không tạo thumbnails/emails trùng. Nếu worker gửi `FileScanned`, outbox/inbox phải thuộc cùng logical file version.

## 14. Quyền truy cập và malware scanning là các ranh giới riêng

Ngay cả khi checksum khớp, user A không được đọc file của tenant B. API cần kiểm ownership/tenant ACL **trước khi** trả bytes/presigned URL.

```text
Authenticated subject=user-A, tenant=tenant-A
GET /api/v1/files/{fileIdOfTenantB}
Expected: 403 hoặc 404 theo privacy contract.
No object bytes, storage key hay metadata của tenant B leaked.
```

Không xem `fileId` dạng UUID không đoán được là authorization. Một presigned URL thường là bearer capability: ai có URL có thể truy cập cho đến khi hết hạn và trong quyền đã ký; cần TTL ngắn, object key/version/scope cụ thể, URL không nằm trong logs hoặc analytics công khai.

### 14.1. MIME scan không phải malware scan

Một PDF đúng cấu trúc vẫn có thể chứa active content hoặc exploit parser; một PNG có signature đúng vẫn có thể chứa metadata nhạy cảm. Pipeline có thể cần antivirus, sandbox parsing, media transcoding, archive nesting/expanded size limits, EXIF stripping, DLP, quarantine và download origin cô lập.

Không chạy malware thật trên shared CI. Dùng scanner stub hoặc mẫu thử an toàn theo policy được cho phép, và bảo đảm bài test **chỉ khẳng định mức scanning đã chạy**. Với ZIP/decompression bomb, tạo fixture nhỏ có giới hạn hoặc fake decoder có kiểm soát thay vì làm cạn kiệt bộ nhớ.

### 14.2. Nguy cơ archive path traversal và decompression

Khi server unpack ZIP, nội dung `../outside.txt` của archive entry không được thoát extraction root. Một zip có compressed size nhỏ có thể expand rất lớn; giới hạn **số entry, độ sâu, expanded bytes, nesting và execution time**, không chỉ upload size. Test cần kiểm reject/truncate an toàn và cleanup temporary files. Đối với image, thêm giới hạn width×height/frame count để chống decode-bomb.

## 15. Kiểm multipart ở tầng Spring MVC bằng MockMvc

Giả sử endpoint:

```java
@RestController
@RequestMapping("/api/v1/files")
final class FileController {

    private final FileUploadService uploads;

    FileController(FileUploadService uploads) {
        this.uploads = uploads;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileResponse> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam(
                name = "description", required = false
            ) String description,
            Authentication authentication) {

        String tenantId = tenantFromVerifiedPrincipal(
            authentication
        );

        FileResponse result = uploads.upload(
            tenantId, file, description
        );

        return ResponseEntity
            .created(URI.create("/api/v1/files/" + result.id()))
            .body(result);
    }
}
```

`FileUploadService`, `FileResponse` và `tenantFromVerifiedPrincipal` là domain collaborators cần triển khai; không lấy tenant ID từ form field mà bỏ qua authenticated principal.

### 15.1. Upload PNG fixture có bytes thật

```java
@Test
void acceptsValidPngWithCorrectMetadata() throws Exception {
    byte[] png = readFixture("fixtures/valid-tiny-image.png");

    MockMultipartFile part = new MockMultipartFile(
        "file", "Ảnh hồ sơ.png", "image/png", png
    );

    mvc.perform(multipart("/api/v1/files")
            .file(part)
            .param("description", "Ảnh thử nghiệm")
            .with(jwt().jwt(token -> token
                .subject("user-A")
                .claim("tenant_id", "tenant-A")
            ))
        )
        .andExpect(status().isCreated())
        .andExpect(
            jsonPath("$.contentType").value("image/png")
        )
        .andExpect(
            jsonPath("$.sizeBytes").value(png.length)
        );
}
```

`readFixture` là helper trả ảnh PNG hợp lệ thực, không phải `"PNG".getBytes()`. `jwt()` tạo principal test phục vụ authorization, không kiểm ký JWT.

### 15.2. MIME mismatch

```java
@Test
void refusesHtmlDisguisedAsPng() throws Exception {
    byte[] html = (
        "<html><script>alert(1)</script></html>"
    ).getBytes(StandardCharsets.UTF_8);

    MockMultipartFile fakePng = new MockMultipartFile(
        "file", "photo.png", "image/png", html
    );

    mvc.perform(multipart("/api/v1/files")
            .file(fakePng)
            .with(jwt())
        )
        .andExpect(status().isUnprocessableEntity());

    verifyNoInteractions(storageWriter);
}
```

`422` là ví dụ **nếu** API dùng unprocessable content cho MIME mismatch; nhiều APIs chọn 400 hoặc 415. `storageWriter` là mock phù hợp **slice test**, không phải bằng chứng storage thật chưa nhận dữ liệu nếu app khác đường. Kiểm cả declared MIME sai, missing part, zero-length, filename đặc biệt, duplicate file parts và part size boundary.

### 15.3. MockMvc không phải network multipart parser

`MockMultipartFile` bỏ qua nhiều chi tiết raw multipart HTTP, reverse proxy và servlet request limits. Muốn kiểm malformed boundaries, chunked upload, request cancellation, `413 Payload Too Large` từ container hoặc TCP streaming, dùng Spring Boot `RANDOM_PORT` + real HTTP client. Không suy rằng một MockMvc test 16 MiB chứng minh nginx/Tomcat production luôn chặn đúng.

## 16. Tính SHA-256 trên bytes thực và kiểm streaming

Một helper copy stream và đếm bytes với giới hạn:

```java
static long copyAndDigest(
        InputStream input,
        OutputStream output,
        long maxBytes,
        MessageDigest digest) throws IOException {

    byte[] buffer = new byte[8192];
    long count = 0L;

    int n;
    while ((n = input.read(buffer)) != -1) {
        if (n == 0) {
            continue;
        }
        if (count > maxBytes - n) {
            throw new UploadTooLargeException(maxBytes);
        }

        output.write(buffer, 0, n);
        digest.update(buffer, 0, n);
        count += n;
    }
    return count;
}
```

Giả định `maxBytes >= 0` và digest là SHA-256, `UploadTooLargeException` do app định nghĩa. Digest ở đây phản ánh bytes **đã đi qua output boundary này**, chưa chứng minh object store đã persist đúng.

### 16.1. Test digest độc lập

```java
@Test
void copiedBytesMatchOriginalAndDigest() throws Exception {
    byte[] original = {
        0, 1, 2, 3, (byte) 255, 10, 13
    };

    MessageDigest digest =
        MessageDigest.getInstance("SHA-256");

    ByteArrayOutputStream out =
        new ByteArrayOutputStream();

    long size = copyAndDigest(
        new ByteArrayInputStream(original),
        out, 1024, digest
    );

    String calculated =
        HexFormat.of().formatHex(digest.digest());

    String expected = HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256")
            .digest(original)
    );

    assertThat(size).isEqualTo(original.length);
    assertThat(out.toByteArray()).isEqualTo(original);
    assertThat(calculated).isEqualTo(expected);
}
```

Đây là unit-level stream test. Test integration phải so digest lưu trong PostgreSQL với **tệp GET từ object storage**, không chỉ hash của buffer trước khi PUT.

### 16.2. Stream lỗi sau N bytes

Một test `InputStream` có thể ném `IOException` sau N bytes và assert: upload thất bại theo contract; row chưa `AVAILABLE`; object partial được cleanup/quarantine; không lưu digest/size của phần cắt như completed file; stream/temp file đóng; retry không append sai key. Với storage multipart upload, còn phải abort multipart session/parts khi policy yêu cầu; `PUT` trả lỗi không có nghĩa mọi temporary resources đã tự biến mất.

## 17. Test storage tương thích S3 qua Testcontainers

Chọn backend theo ranh giới:

| Backend | Kiểm được | Không đủ chứng minh |
|---|---|---|
| Mockito `StorageClient` | Method call/validation path | Real SDK/network/object bytes |
| Fake in-memory | Business flow nhanh | Provider metadata/status |
| LocalStack | Nhiều S3 operations/SDK wiring | Toàn bộ AWS IAM, lifecycle, encryption |
| MinIO | S3-compatible object operations | AWS-specific provider features |
| AWS sandbox | Credentials/region/policy thật | Production deployment route |
| Deployment smoke | DNS/TLS/role/proxy | Không thích hợp fault injection phá dữ liệu |

### 17.1. AWS SDK v2 với LocalStack container

Ví dụ theo convention Testcontainers Java 1.x:

```java
@Container
static final LocalStackContainer store =
    new LocalStackContainer(
        DockerImageName.parse("localstack/localstack:3.8")
    ).withServices(LocalStackContainer.Service.S3);

static S3Client createTestClient() {
    return S3Client.builder()
        .endpointOverride(
            store.getEndpointOverride(
                LocalStackContainer.Service.S3
            )
        )
        .region(Region.of(store.getRegion()))
        .credentialsProvider(
            StaticCredentialsProvider.create(
                AwsBasicCredentials.create(
                    store.getAccessKey(),
                    store.getSecretKey()
                )
            )
        )
        .forcePathStyle(true)
        .build();
}
```

Package/class/API có thể khác giữa major versions của Testcontainers/AWS SDK. Cần pin dependencies và chuẩn bị container runtime; đây là skeleton chưa có imports/lifecycle để biên dịch độc lập.

### 17.2. PUT/HEAD/GET: metadata không thay thế bytes

```java
String bucket = "files-it-" + UUID.randomUUID();
String key = "tenant-A/" + UUID.randomUUID();
byte[] content = "nội dung thử".getBytes(
    StandardCharsets.UTF_8
);

s3.createBucket(
    CreateBucketRequest.builder()
        .bucket(bucket)
        .build()
);

s3.putObject(
    PutObjectRequest.builder()
        .bucket(bucket)
        .key(key)
        .contentType("text/plain; charset=UTF-8")
        .metadata(Map.of("test-owner", "integration"))
        .build(),
    RequestBody.fromBytes(content)
);

HeadObjectResponse head = s3.headObject(
    HeadObjectRequest.builder()
        .bucket(bucket)
        .key(key)
        .build()
);

assertThat(head.contentLength())
    .isEqualTo((long) content.length);

byte[] downloaded = s3.getObjectAsBytes(
    GetObjectRequest.builder()
        .bucket(bucket)
        .key(key)
        .build()
).asByteArray();

assertThat(downloaded).isEqualTo(content);
assertThat(sha256Hex(downloaded))
    .isEqualTo(sha256Hex(content));
```

`sha256Hex` là helper của test. Object `Content-Type` và custom user metadata được **đặt qua PUT**, storage không tự xác minh magic bytes. `HEAD` kiểm size/metadata nhưng không kiểm toàn bộ bytes; `GET`/hash mới kiểm content. Đừng so `ETag` với `sha256Hex`: ETag không bảo đảm là SHA-256, đặc biệt với multipart upload/encryption.

## 18. Spring TestContext + PostgreSQL + LocalStack integration

Một bài integration test sâu cần multipart API thực, Spring service/storage adapter, PostgreSQL đã chạy migrations và S3-compatible store test-owned.

### 18.1. Khung Spring Boot/Testcontainers

```java
@Testcontainers
@SpringBootTest(
    classes = FilesApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class FileUploadStorageIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("files_it");

    @Container
    static final LocalStackContainer store =
        new LocalStackContainer(
            DockerImageName.parse("localstack/localstack:3.8")
        ).withServices(LocalStackContainer.Service.S3);

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "app.storage.endpoint",
            () -> store.getEndpointOverride(
                LocalStackContainer.Service.S3
            ).toString()
        );
        registry.add("app.storage.region", store::getRegion);
        registry.add(
            "app.storage.access-key", store::getAccessKey
        );
        registry.add(
            "app.storage.secret-key", store::getSecretKey
        );
        registry.add("app.storage.bucket", () -> "files-it");
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired S3Client s3;
    @Autowired ObjectMapper mapper;

    // Setup tạo bucket trước khi upload.
}
```

Các `app.storage.*` properties do app tự định nghĩa, chỉ có tác dụng nếu S3Client/storage bean thực sự đọc chúng. `FilesApplication`, domain migrations và bucket creation là prerequisites; Testcontainers major version và LocalStack image phải tương thích. Cached Spring context không được trỏ tới containers đã dừng.

### 18.2. Kiểm HTTP request, DB record và object bytes

```java
@Test
void uploadPersistsIdenticalContentAndDigest()
        throws Exception {

    byte[] png = readFixture(
        "fixtures/valid-tiny-image.png"
    );

    MockMultipartFile part = new MockMultipartFile(
        "file", "ảnh thí nghiệm.png", "image/png", png
    );

    MvcResult result = mvc.perform(
            multipart("/api/v1/files")
                .file(part)
                .with(jwt().jwt(token -> token
                    .subject("it-user")
                    .claim("tenant_id", "it-tenant")
                ))
        )
        .andExpect(status().isCreated())
        .andReturn();

    FileResponse uploaded = mapper.readValue(
        result.getResponse().getContentAsByteArray(),
        FileResponse.class
    );

    Map<String, Object> metadata = jdbc.queryForMap(
        """
        SELECT storage_bucket, storage_key, sha256_hex,
               size_bytes, detected_content_type, status
          FROM stored_files
         WHERE file_id = ?
        """,
        uploaded.id()
    );

    assertThat(metadata.get("status"))
        .isEqualTo("AVAILABLE");
    assertThat(metadata.get("detected_content_type"))
        .isEqualTo("image/png");
    assertThat(((Number) metadata.get("size_bytes")).longValue())
        .isEqualTo((long) png.length);
    assertThat(metadata.get("sha256_hex"))
        .isEqualTo(sha256Hex(png));

    byte[] fromStore = s3.getObjectAsBytes(
        GetObjectRequest.builder()
            .bucket((String) metadata.get("storage_bucket"))
            .key((String) metadata.get("storage_key"))
            .build()
    ).asByteArray();

    assertThat(fromStore).isEqualTo(png);
    assertThat(sha256Hex(fromStore))
        .isEqualTo(metadata.get("sha256_hex"));
}
```

Đây là skeleton dùng app models/migrations/bucket/Spring Security test fixture thật. Nếu scan async, test cần đợi `AVAILABLE` với bounded polling, không kiểm ngay. Với endpoint download có thể thêm `GET /files/{id}` và `content().bytes(png)`, kiểm `Content-Type`, safe filename, `nosniff` và tenant A không đọc file B.

**Bằng chứng đã có:** MockMvc → Spring service → committed PostgreSQL row → object bytes S3-compatible. **Chưa có:** raw HTTP socket, AWS IAM/TLS, multipart parsing ở gateway, malware scanner production.

## 19. Direct upload bằng presigned URL: API không nhìn thấy bytes ngay

Với tệp lớn, backend có thể tạo presigned PUT URL, client gửi bytes trực tiếp lên S3-compatible storage, sau đó báo hoàn tất.

```mermaid
sequenceDiagram
    participant C as Browser/Mobile
    participant API as Upload API
    participant DB as PostgreSQL
    participant O as Object Storage
    C->>API: POST /uploads/initiate (metadata, declared digest)
    API->>DB: Create PENDING_UPLOAD + opaque key
    API-->>C: uploadId + presigned URL + conditions
    C->>O: PUT bytes using presigned URL
    O-->>C: 2xx storage result
    C->>API: POST /uploads/{uploadId}/complete
    API->>O: HEAD / checksum or GET verify
    O-->>API: Actual size/metadata/version/checksum
    API->>DB: Transition to PENDING_SCAN/AVAILABLE
    API-->>C: File ID + status
```

**Trust boundary:** `complete` request do client gửi không phải bằng chứng object đã được upload đầy đủ. API phải xác minh đúng object key, owner, size, content type policy và checksum trước khi finalize. Nếu storage chỉ hỗ trợ HEAD length và ETag không tương ứng digest, muốn chứng minh **exact bytes** cần trusted storage checksum semantics hoặc GET/stream digest, tùy policy và chi phí.

### 19.1. Presigned URL là capability có thời hạn

Test phải xác minh:

- URL chỉ ký đúng bucket/key, phương thức, headers/conditions và thời hạn.
- Client không được tự chỉ định key của tenant khác.
- Chữ ký sai hoặc URL expired bị từ chối theo storage provider/protocol.
- Caller không thể upload vào object của upload session đã finalized hoặc của user khác.
- Nếu có `Content-Type` hay checksum header được ký, client phải gửi đúng giá trị được yêu cầu; storage có thể kiểm **header đã ký** mà không kiểm định dạng bytes.
- URL không bị log, phát ra trong analytics hoặc chia sẻ sang domain không tin cậy.
- CORS/proxy/network policy phù hợp client thật, nhưng test LocalStack có thể không mô phỏng đầy đủ AWS policy.

### 19.2. Kiểm finalize khi object chưa tồn tại

```text
Given:
  DB uploadId=U, status=PENDING_UPLOAD.
  Object key K chưa có trong bucket.

When:
  Client gọi POST /uploads/U/complete.

Then:
  Không chuyển status AVAILABLE.
  Response là lỗi hoặc PENDING theo contract.
  Không phát FileReady event.
  Không tạo download URL public.
```

Cũng phải test: object sai size, wrong checksum, upload session hết hạn, user khác gọi finalize và object bị overwrite giữa HEAD và DB finalize. Dùng version ID/immutable key hoặc upload session state CAS để tránh TOCTOU race.

## 20. Multipart upload lên object storage khác HTTP multipart form

Hai thuật ngữ **multipart** khác nhau:

- HTTP `multipart/form-data`: một request chứa các form parts do client mã hóa.
- S3 multipart upload: một object được truyền thành nhiều parts riêng qua `CreateMultipartUpload`, `UploadPart`, `CompleteMultipartUpload`.

Một HTTP multipart/form-data request nhỏ có thể được server gửi tới S3 bằng **một PUT**. Một file lớn đi qua presigned URLs có thể dùng S3 multipart upload mà **không** dùng HTTP form multipart tại endpoint storage. Test không nên đánh đồng hai tầng.

### 20.1. S3 multipart ETag càng không phải MD5

ETag của completed multipart object không mặc định là MD5 của toàn file; với nhiều provider/encryption/multipart checksums, không nên suy ra cryptographic digest từ ETag. Khi dùng S3 checksum feature, cần kiểm checksum algorithm, composite/full-object semantics, encoding và version SDK/provider. Một số API checksums được trình bày base64 chứ không phải hex.

### 20.2. Complete multipart chỉ khi mọi parts hợp lệ

Scenarios:

| Case | Assertion |
|---|---|
| Đủ parts đúng thứ tự/ETags | Complete tạo object có bytes ghép chính xác |
| Thiếu part | Complete thất bại theo storage API, không finalize DB |
| Duplicated part number | Contract chọn last uploaded part hoặc reject theo flow |
| Part content bị sửa | Checksum mismatch hoặc readback không đúng |
| Complete bị timeout nhưng storage có object | Reconcile theo upload session, không tạo object thứ hai |
| Abort multipart sau thất bại | Temporary uploaded parts không bị giữ vô hạn |
| Client cố complete uploadId của tenant khác | Authorization từ app, không tiết lộ key |
| Upload part bị retry | Stable upload session/part number, kiểm object cuối |
| Một part quá nhỏ so với provider constraints | Lỗi storage phù hợp, không lộ lỗi nội bộ |
| Concurrent complete requests | Chỉ một logical file ready, state CAS |

Đừng dùng `Thread.sleep` để hy vọng multipart complete đã xong. Khi API trả thành công, kiểm `HEAD/GET` theo guarantee của provider và lifecycle được thiết kế; với AWS S3 hiện đại, strong consistency cho object PUT/GET/HEAD/list là một khả năng cần phân biệt với **S3-compatible emulator và hệ thống replication/CDN bên ngoài**, không mặc định mọi storage có cùng timing.

## 21. File download, range request và partial integrity

Tệp lớn thường được tải với HTTP range requests. Một `GET` hoàn chỉnh trả đúng bytes chưa chắc endpoint `Range: bytes=100-199` phục vụ đúng đoạn.

### 21.1. Hợp đồng range

| Request | Trả về thông thường |
|---|---|
| Không có Range | `200 OK` + full body |
| `Range: bytes=0-99`, file đủ dài | `206 Partial Content` + `Content-Range` + đúng 100 bytes |
| `Range: bytes=100-` | Từ offset 100 đến cuối |
| `Range: bytes=-100` | 100 bytes cuối |
| Range vượt file size | `416 Range Not Satisfiable` theo HTTP semantics |
| `If-Range` không khớp validator | Thường trả toàn object 200 theo semantics |
| `HEAD` | Metadata/headers, không có body |

Không phải mọi API cần hỗ trợ range; nếu không, hãy document behavior thay vì tự tuyên bố có. Với range responses, digest SHA-256 của **toàn object** không thể so trực tiếp với SHA-256 của đoạn download; cần xác minh segment bytes so với expected subset hoặc range checksum policy.

### 21.2. Kiểm encoding/compression

HTTP transparent compression có thể thay đổi **wire bytes** so với bytes đã lưu; ETag, `Content-Length` và digest assertions phải định nghĩa chúng áp dụng cho representation nào. Với file already-compressed như PNG/JPEG/ZIP thường không cần thêm HTTP compression; nếu gateway tự nén, test body đã decode hay raw wire bytes cần nhất quán.

### 21.3. Content sniffing khi tải xuống

Nếu HTML được lưu như `application/octet-stream` và bị browser sniff thành HTML khi hiển thị inline trong origin tin cậy, nguy cơ XSS tăng. Bài test nên kiểm download headers cho loại untrusted: `attachment`, `nosniff`, restricted origin/CSP theo policy, không render active content như một trang của ứng dụng. Không lấy file extension làm bảo đảm browser sẽ cư xử an toàn.

## 22. Idempotency của upload request và phiên bản tệp

Client có thể gửi lại `POST /files` vì timeout ngay sau khi object và DB commit. Nếu server mỗi lần tạo fileId/key mới, một logical upload thành hai objects dù bytes giống hệt.

Một contract có thể nhận `Idempotency-Key`:

```http
POST /api/v1/files
Idempotency-Key: up-unique-request-123
Content-Type: multipart/form-data; boundary=...

...
```

Trong database, key phải được scope theo caller/tenant/operation và có unique constraint phù hợp:

```sql
CREATE TABLE upload_requests (
    tenant_id UUID NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    file_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

**Request fingerprint** phải có canonicalization contract, thường là hash của payload bytes và metadata ảnh hưởng kết quả; không chỉ hash client-provided filename. Nếu cùng idempotency key nhưng bytes/metadata thay đổi, trả conflict theo policy, không âm thầm dùng kết quả cũ.

### 22.1. Hai retries có một logical result

```text
Given:
  User A, tenant A, request key K.
  Payload bytes B, normalized metadata M.

When:
  POST(B,M,K) lần 1 lưu file F và commit.
  Client bị timeout trước khi thấy response.
  POST(B,M,K) lần 2.

Then:
  API trả F hoặc trạng thái của cùng logical upload.
  Không có file F2 hoặc thêm storage object trái contract.
  DB có đúng một upload request row cho tenant+K.
  Object content/hash vẫn B.
```

Nếu không cấp idempotency key, duplicate uploads có thể được phép tạo hai files; điều đó không mặc định là bug. Phải định nghĩa hợp đồng trước khi test.

### 22.2. Overwrite file cũ là operation riêng

“Upload thêm một version của file F” không giống “upload một file mới có tên F”. Nếu hỗ trợ versioning, API có thể yêu cầu `If-Match`/expected version hoặc CAS. Hai concurrent updates phải có một winner hoặc semantic conflict rõ; không cho metadata của version mới chỉ một tệp trong khi storage bytes thuộc version khác.

## 23. Failure injection giữa object storage và PostgreSQL

Tạo failure test ở đúng thứ tự, không chỉ mock trả exception trước khi code có side effect.

| Điểm lỗi | State có thể đã có | Kỳ vọng |
|---|---|---|
| Request validation | Chưa có object/row | 4xx, không lưu bytes |
| Client disconnect giữa stream | Partial/staging data | Không AVAILABLE; cleanup/quarantine |
| S3 PUT thất bại trước persist | Có thể không có object | DB FAILED/PENDING theo design |
| S3 PUT timeout sau persist | Outcome không chắc | HEAD/GET reconcile, không retry mù |
| DB insert fail sau S3 PUT thành công | Orphan object | Delete/track reconciliation task |
| DB COMMIT fail sau upload | Object tồn tại, row không ready | Orphan detection, API không trả 201 sai |
| DB row ready nhưng object bị xóa ngoài luồng | Missing stored object | Download trả lỗi an toàn, incident/repair |
| Scanner fail/timeout | PENDING_SCAN | Không public, retry/QUARANTINE theo policy |
| Scanner trả kết quả version cũ | Version mới có thể tồn tại | CAS không áp dụng kết quả scan cũ |
| Delete object thành công nhưng DB commit fail | Tombstone/DB không đồng bộ | Retry/reconcile |
| Delete DB row trước khi xóa object | Orphan có thể còn | Policy retention/garbage collection |
| Retry sau response timeout | Result có thể đã commit | Idempotency guard |
| AWS/SDK credentials hết hạn | Upload không được thực hiện | Fail closed, không lộ secret |

### 23.1. Không giả định exception = không có side effect

Nếu `PutObject` ném timeout, có thể bytes đã được storage nhận. Test “throw exception → storage không có object” chỉ đúng với fake cố ý fail **trước** persist. Cần bài khác: test storage adapter fake lưu object rồi throw timeout, hoặc network fault injection có kiểm soát sau write. API phải reconcile outcome theo upload ID/object key và không tạo overwrite/dedup sai.

### 23.2. Test DB commit fail sau S3 PUT

Kịch bản:

1. Dùng test-owned S3 bucket/opaque key.
2. Cho PutObject thành công và xác minh object có bytes.
3. Inject lỗi vào metadata repository/transaction tại điểm DB insert/commit.
4. Assert request không công bố file AVAILABLE.
5. Kiểm object được xóa hoặc có cleanup intent bền vững.
6. Gọi reconciliation worker và đợi terminal state với timeout.
7. Xác minh không xóa object khác hoặc của worker khác.

Nếu mock DB repository làm lỗi **trước** khi S3 PUT chạy, test không bao phủ cửa sổ này. Nên có test hook/transaction failpoint ở boundary sau storage write.

### 23.3. Lưu checksum không tự chứng minh object hiện thời còn đúng

Object bytes có thể bị overwrite/corrupt sau DB commit, hoặc network/API trả representation khác. Nếu integrity là yêu cầu cứng, định nghĩa policy periodic audit, immutable versioning, checksum verification khi download hoặc trước consumer xử lý, và repair/quarantine khi mismatch. Không đọc S3 HEAD ETag rồi coi đã chứng minh SHA-256.

## 24. Metadata do object store trả về: đáng tin đến đâu?

Một `HEAD Object` có thể trả `Content-Length`, `Content-Type`, `ETag`, `VersionId`, custom user metadata và checksum fields nếu provider hỗ trợ. Phải biết thông tin nào do ai thiết lập.

| Field | Nguồn | Điểm cần cảnh giác |
|---|---|---|
| `Content-Length` | Object store | Không phản ánh file format |
| `Content-Type` | PUT metadata | Có thể do uploader đặt sai |
| `ETag` | Provider | Opaque, không mặc định MD5/SHA256 |
| `VersionId` | Versioned bucket | Cần request đúng version |
| `x-amz-meta-*` | Custom metadata do caller/SDK đặt | Không mặc định trusted |
| `ChecksumSHA256` hoặc tương đương | Provider checksum feature | Encoding/algorithm/full-object vs composite |
| `Last-Modified` | Store | Không xác định business version |
| Encryption headers | Provider config | Không chứng minh consumer được ủy quyền |

### 24.1. Test metadata overwrite/immutability

- PUT object V1 với `Content-Type: image/png`; HEAD ra PNG.
- PUT V2 cùng key nhưng bytes PDF và MIME PDF nếu phép ghi đè được cho phép.
- Kiểm row DB đang giữ V1 digest **không** được trả về như V2.
- Nếu immutable key/versioning, request V1 vẫn đọc đúng V1 hoặc overwrite bị chặn.
- Kiểm concurrent upload có conditional/precondition đúng policy.
- Test object metadata thay đổi không đồng nghĩa bytes thay đổi; integrity và provenance phải tách.

### 24.2. Không coi metadata user-provided là authorization

Nếu client được cấp presigned PUT URL cho phép custom `x-amz-meta-tenant-id`, object có tenant_id header không chứng minh uploader thuộc tenant đó. Domain owner phải xác định từ authenticated upload session/DB, không từ một object metadata có thể được client tự gửi.

## 25. Ma trận kiểm thử upload: metadata, type và byte integrity

Một test matrix giúp phân tầng và tránh tuyên bố quá phạm vi:

| ID | Scenario | Boundary | Assertion trọng tâm |
|---|---|---|---|
| F01 | PNG hợp lệ, declared PNG | MockMvc + real store | 201/202, bytes, digest, metadata |
| F02 | Part khai PNG nhưng bytes HTML | Controller/service | Reject theo MIME policy |
| F03 | File name `photo.png` nhưng PDF bytes | MIME detection | Không tin extension |
| F04 | Declared `application/octet-stream` với PNG | Policy | Detect/reject/allow theo contract |
| F05 | Không có file part | Multipart binding | 400, không ghi object |
| F06 | Hai file parts cùng tên | Multipart binding | Behavior rõ, không chọn ngẫu nhiên |
| F07 | File 0 bytes | Validation | Reject hoặc allow đúng policy |
| F08 | File chính xác size max | HTTP/service | Boundary inclusive/exclusive đúng |
| F09 | File vượt max 1 byte | Streaming/container | Reject, không AVAILABLE |
| F10 | Chunked upload thiếu `Content-Length` | Real HTTP server | Byte count thật, quota đúng |
| F11 | Multipart boundary hỏng | Real HTTP server | Parser error, no side effect |
| F12 | MIME type chữ hoa/alias | Normalization | Policy nhất quán |
| F13 | Tên Unicode tiếng Việt | Metadata/download | Không lỗi encoding |
| F14 | Filename `../../secret` | Key generation | Không path traversal |
| F15 | Filename CR/LF | Response headers | Không response splitting |
| F16 | Filename HTML/JS marker | UI/download | Escape, no active execution |
| F17 | Valid bytes, client SHA sai | Checksum contract | Reject, digest không tin client |
| F18 | SHA đúng, bytes sai MIME | Format policy | Checksum không override validation |
| F19 | SDK PUT đúng metadata nhưng bytes bị sửa | Object readback | Digest mismatch phát hiện |
| F20 | Object HEAD length đúng, bytes khác | Storage integrity | Exact byte compare phát hiện |
| F21 | Object ETag không trùng MD5/SHA-256 | SDK/storage | Không fail vì suy ETag là hash |
| F22 | PostgreSQL commit lỗi sau PutObject | Storage + DB | Orphan cleanup/reconciliation |
| F23 | Storage timeout sau persist | Failure injection | Reconcile, không duplicate |
| F24 | Stream IOException sau N bytes | Streaming | Không READY, cleanup partial |
| F25 | Scanner phát hiện unsafe content | Scan lifecycle | QUARANTINED, download từ chối |
| F26 | Scanner timeout | Async job | PENDING/FAILED theo policy |
| F27 | V1 scan kết quả tới sau V2 upload | Version/CAS | Không xác nhận V2 nhầm |
| F28 | Tenant A tải file B | AuthZ + DB/store | 403/404, không lộ bytes |
| F29 | Same idempotency key, same bytes | Retry semantics | Một logical file |
| F30 | Same key, changed bytes | Upload dedupe | Conflict, không overwrite |
| F31 | Two parallel uploads cùng logical key | DB/store constraints | Một winner/behavior rõ |
| F32 | Presigned URL expired | S3-compatible/provider | Request bị từ chối |
| F33 | Finalize chưa có object | API + storage | Không AVAILABLE |
| F34 | Finalize object sai size/checksum | API + storage | Reject/quarantine |
| F35 | S3 multipart thiếu part | Storage API | Không finalize DB |
| F36 | Multipart complete timeout after success | Storage + DB | Reconcile đúng uploadId |
| F37 | GET full file | HTTP download | Body/headers đúng |
| F38 | GET byte range | HTTP range | 206/416 theo contract |
| F39 | Object bị xóa ngoài luồng | Download/reconcile | Không trả 200 giả |
| F40 | Delete retry | Storage + metadata | Idempotent/tombstone đúng |
| F41 | ZIP entry `../` | Archive parser | Không ghi ngoài extraction root |
| F42 | Compressed nhỏ, expanded quá lớn | Format parser | Resource limits hoạt động |
| F43 | File quét malware qua job hai lần | Messaging/idempotency | Một terminal transition |
| F44 | 4 CI workers upload cùng filename | Isolation | Opaque keys/tenant riêng, không xung đột |
| F45 | Context cached sau container stop | Spring TestContext | Không trỏ endpoint chết |
| F46 | Proxy body size limit | Deployment/network | 413/policy đúng |
| F47 | Browser direct upload CORS | Gateway/S3 config | Origins/methods/headers phù hợp |
| F48 | Presigned URL từ tenant B được dùng sai quyền | Session auth/security | Không phát capability trái quyền |

**Không cần chạy 48 ca trên deployment sandbox.** F01–F20 kiểm validation/integrity chính; F21–F36 kiểm storage failures/transactions; F37–F43 bao phủ downloads và scanning; F44–F48 tập trung vào khả năng vận hành CI/deployment. Những ca chỉ yêu cầu một validation rule nên nằm ở test slice, còn test cross-boundary dùng PostgreSQL + object store container.

## 26. Test data fixtures: định dạng hợp lệ và nội dung đối nghịch

Fixture nên mang tính **đại diện**, **có thể kiểm byte-for-byte** và **không chứa dữ liệu nhạy cảm**.

### 26.1. Các nhóm fixtures đề nghị

| Nhóm | Fixture | Mục đích |
|---|---|---|
| Tiny valid PNG | File ảnh nhỏ được decoder xác minh | Happy path, binary checksum |
| Tiny valid JPEG | Ảnh với EXIF tối thiểu | Format detection/metadata |
| Valid PDF | PDF nhỏ có thể parse | PDF accept/download |
| UTF-8 text | Chứa tiếng Việt và ký tự Unicode | Encoding/checksum |
| Arbitrary bytes | NUL/0xFF/CRLF | Không coi binary là text |
| Truncated PNG/PDF | Header đúng, body thiếu | Full parse/size integrity |
| HTML disguised PNG | Part MIME PNG, bytes HTML | MIME sniffing/allowlist |
| ZIP with traversal entry | Entry `../out.txt` | Path sandbox |
| Limited compression expansion | Test-controlled zip small→moderate | Expanded size bound |
| Exact max-size bytes | Byte count tại boundary | Quota/413 handling |
| Empty file | Zero bytes | Zero-length policy |
| File with unusual name | Unicode/quote/control chars | Metadata/header sanitization |
| Duplicate upload bytes | Same bytes/key | Idempotency |
| Two bytes strings same length | Bản A/B khác nội dung | Digest detects equal-length corruption |

### 26.2. Hash fixture ngay trong test

```java
static String sha256Hex(byte[] bytes) {
    try {
        MessageDigest digest =
            MessageDigest.getInstance("SHA-256");
        return HexFormat.of()
            .formatHex(digest.digest(bytes));
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
            "SHA-256 unavailable", e
        );
    }
}
```

Không chỉ lưu expected digest copy từ documentation nếu nội dung fixture có thể thay đổi. Với regression muốn **phát hiện việc fixture bị thay đổi ngoài ý muốn**, có thể có một golden checksum độc lập, được tính trước và review; nhưng bài integration vẫn phải hash bytes **vừa tải từ storage**, không tự so fixture với chính fixture hai lần rồi tuyên bố đã kiểm pipeline.

### 26.3. Không dùng dữ liệu độc hại thật không kiểm soát

Để test scanner contract có thể dùng scanner stub trả `UNSAFE` hoặc signature test được engine hỗ trợ theo quy định. Không sinh payload malware có khả năng hoạt động, không đưa tài liệu khách hàng thật vào test repo/bucket và không tạo resource bombs làm cạn kiệt shared CI. Đối với archive parser, test traversal bằng entry names vô hại, assert không có file nào xuất hiện ngoài temp root.

## 27. Đồng thời, version và race conditions

Hai clients có thể thao tác cùng logical file hoặc upload session:

```mermaid
sequenceDiagram
    participant C1 as Client A
    participant C2 as Client B
    participant API as Files API
    participant DB as PostgreSQL
    participant STORE as Object Store
    C1->>API: Upload(file F, expectedVersion=4)
    C2->>API: Upload(file F, expectedVersion=4)
    API->>DB: Compare-and-swap version 4
    DB-->>API: One writer wins
    API->>STORE: Write immutable object V5
    Note over API,STORE: Winner's content bound to V5
    API-->>C1: Success or conflict per winner
    API-->>C2: Conflict or success per winner
```

Sơ đồ là conceptual: một thiết kế thực tế có thể upload object **trước** DB CAS, khi đó loser cần orphan cleanup. Không phải một DB CAS tự động chặn writer đã upload bytes lên cùng mutable storage key. Giải pháp an toàn thường dùng **immutable key cho từng attempt** và commit pointer đến key của winner.

### 27.1. Test hai writers cùng expected version

1. Seed file metadata version 4 và object V4.
2. Hai threads/calls bắt đầu với cùng expected version.
3. Mỗi writer dùng bytes khác nhau nhưng opaque storage key riêng.
4. Chờ cả hai hoàn tất với timeout.
5. Theo policy, một thành công và một 409 Conflict (hoặc hai versions nếu append-only contract).
6. Query DB pointer/version cuối; GET đúng object đó và kiểm SHA.
7. Loser upload staging object được cleanup theo policy.
8. Không xóa object V4 trước khi read/cross-version retention policy cho phép.

Dùng `CountDownLatch`/barriers hoặc test failpoints để tăng cơ hội race; không dùng fixed sleep và đoán winner. Nếu service đã có retry logic, test assertion nên dựa vào invariant (không mismatch bytes/metadata), không ép timing cụ thể.

### 27.2. Idempotency và concurrency không cùng một chuyện

Idempotency key K giúp hai requests **cùng logical upload** có cùng result; version CAS giúp hai **intent khác nhau** không ghi đè lẫn nhau. Cần test cả hai.

Với nhiều clients upload cùng **filename**, không nhất thiết là conflict vì tên hiển thị không phải storage identity. Một hệ thống cho phép nhiều attachments cùng `invoice.pdf` cần unique keys và file IDs; không đặt unique filename làm business key khi product không yêu cầu.

## 28. Kiểm filesystem storage khác object storage ở đâu?

Nếu ứng dụng lưu file trên local filesystem/NFS, cần thêm những ranh giới khác:

- Atomic rename của temporary file vào final location trên cùng filesystem khi supported.
- `fsync`/durability và crash consistency theo filesystem/deployment requirements.
- File permissions, owner, symlink traversal và directory traversal.
- Xung đột tên file, case sensitivity trên Windows/Linux, Unicode normalization.
- Volume mount, container ephemeral storage và storage quotas.
- Shared filesystem/NFS consistency semantics khi nhiều app instances.
- Cleanup temporary files khi JVM crash.
- Virus scanner/thumbnail worker quyền đọc/ghi file.

Ví dụ không an toàn:

```java
Path path = root.resolve(originalFilename);
Files.write(path, bytes);
```

Ví dụ an toàn hơn ở mức key generation:

```java
Path target = root.resolve(
    UUID.randomUUID().toString() + ".bin"
).normalize();

if (!target.startsWith(root.normalize())) {
    throw new SecurityException("Path escapes root");
}
```

**Cảnh báo:** riêng phép `normalize()/startsWith()` không chặn hoàn toàn symlink/TOCTOU khi thư mục bị attacker sửa. Trong môi trường threat model cao, dùng secure directory streams/open flags, quyền filesystem chặt, temp root riêng và atomic operations; không giả định path prefix check đủ mọi platform. Test trên filesystem/container thực của deployment nếu đây là rủi ro quan trọng.

## 29. Quan sát upload/download integrity trong vận hành

### 29.1. Metrics cần có

| Metric | Ý nghĩa |
|---|---|
| `uploads_started_total` | Bắt đầu bao nhiêu requests |
| `uploads_completed_total` | Bao nhiêu file cuối cùng AVAILABLE |
| `uploads_rejected_total` | Bị reject theo validation/security reason |
| `uploads_failed_total` | Lỗi network/storage/DB |
| `checksum_mismatch_total` | Byte integrity lỗi |
| `content_type_mismatch_total` | Declared/detected type khác policy |
| `files_pending_scan_count` | Files chưa được cấp quyền download |
| `oldest_pending_upload_age` | Upload sessions treo |
| `orphan_objects_detected_total` | Object không có DB record hợp lệ |
| `orphan_cleanup_failed_total` | Reconciliation không sạch |
| `storage_put_latency_seconds` | Latency storage write |
| `storage_get_latency_seconds` | Latency read |
| `upload_bytes_total` | Volume và quota |
| `storage_5xx_total` | Provider/network failures |
| `download_forbidden_total` | Authorization denials |
| `idempotency_conflict_total` | Cùng key nhưng payload khác |
| `scan_quarantined_total` | Unsafe files theo scanner |

Không đưa raw fileId, originalFilename, user email hay object key vào metric labels với cardinality cao. Có thể dùng trace ID/correlation ID trong structured logs có retention/redaction; không log raw Bearer tokens, presigned URLs, storage credentials hoặc file bytes nhạy cảm.

### 29.2. Khi lỗi, log ranh giới đã đi qua

Ví dụ diagnostic record nên chứa `uploadId/fileId` theo policy, tenant ID đã xử lý an toàn, request content-type, detected type, computed size, storage operation, DB state, lifecycle status, checksum mismatch flag và error category. Tránh log toàn original filename nếu chứa PII, không dump multipart binary vào logs.

Phân loại:

- `VALIDATION_REJECTED`: request bị từ chối trước persistence.
- `STORAGE_FAILED_BEFORE_PERSIST`: lỗi trước write.
- `STORAGE_OUTCOME_UNKNOWN`: timeout cần reconcile.
- `DB_COMMIT_FAILED_AFTER_PUT`: orphan candidate.
- `SCAN_PENDING/QUARANTINED`: chưa được download.
- `CHECKSUM_MISMATCH`: cần quarantine/repair và điều tra.
- `DOWNLOAD_FORBIDDEN`: thiếu quyền, không lộ object content.

## 30. CI song song: ownership của bucket, object và database

Khi chạy nhiều workers, mọi tài nguyên cần scope:

| Tài nguyên | Ownership đề xuất | Tránh |
|---|---|---|
| fileId/uploadId | UUID theo invocation | Dùng file ID cố định |
| Tenant/user fixture | Tenant riêng mỗi scenario | Tái sử dụng production identity |
| Storage bucket | Container/test class riêng hoặc bucket riêng | Xóa shared bucket |
| Object key | Prefix run/worker/invocation + UUID | Dùng raw original filename |
| PostgreSQL file rows | fileId/tenant theo invocation | `DELETE FROM stored_files` toàn bảng |
| Scan request/event | fileId + object version/digest | Scan result áp dụng nhầm version |
| Idempotency key | Giữ trong same logical retry, khác giữa tests | Một key dùng cho mọi workers |
| Local temp directory | Thư mục riêng invocation | Dùng path chung và cleanup đè nhau |
| Presigned upload session | Short TTL + owner | URL/capability dùng chung |
| Storage emulator port | Mapped port động | Hardcode 4566 cho nhiều workers |
| Spring TestContext | Sống cùng backend container | Cached client trỏ port đã đóng |
| Reconciler/thumbnail worker | Test-owned và có stop signal | Ghi lại object sau cleanup |

### 30.1. Cleanup sau khi asynchronous writers đã dừng

Một test có thể xóa DB row/object ngay sau API call nhưng worker scan/thumbnail còn đang chạy, rồi worker tạo lại metadata hoặc tệp derivative sau cleanup. Thứ tự an toàn:

1. Đợi state cuối cần kiểm hoặc ghi nhận failure.
2. Stop/await test-owned async workers, outbox relay, scanner pollers và downloads.
3. Xóa rows, objects và temp files theo owner.
4. Khi bucket có versioning, xử lý versions đúng policy.
5. Reset fault hooks, test registries và job queues.
6. Không xóa data của worker khác.

Nếu dùng container riêng cho một suite, teardown container có thể đơn giản hơn cleanup shared bucket. Nhưng cần bảo đảm không có cached Spring clients tiếp tục sử dụng container đã dừng.

### 30.2. Test context cache và container lifetime

`@Container static` do JUnit extension quản lý thường có scope class; Spring TestContext có thể cache `ApplicationContext` lâu hơn. Nếu class B reuse context A mà PostgreSQL/LocalStack của A đã stop, `Connection refused` xuất hiện khi chạy suite. Cần quản lý lifecycle container/context đồng nhất, không chỉ chèn `@DirtiesContext` và giả định mọi background resource đã dọn.

### 30.3. Không yêu cầu mọi test phải dùng cloud thật

Fast tests cho validation/header normalization không cần LocalStack. Integration test full stack có thể dùng PostgreSQL + LocalStack/MinIO. Chỉ một nhóm nhỏ deployment smoke cần AWS/S3 sandbox, TLS/IAM/presigned URL/CORS thực, với test-owned bucket và cleanup được cấp quyền. Không chạy fault injection/destructive delete trên production hoặc shared bucket không có ownership.

## 31. Bảng chẩn đoán lỗi upload/download theo ranh giới

| Triệu chứng | Nguyên nhân có thể | Cách kiểm |
|---|---|---|
| MockMvc pass, HTTP client thực 413 | Gateway/Servlet request limit | Test RANDOM_PORT + proxy |
| Client khai PNG, HTML được lưu | Tin part `Content-Type` | Kiểm detected MIME và bytes |
| PNG signature đúng nhưng parse fail | Truncated/polyglot payload | Full parser/safe decoder |
| Filename tiếng Việt bị lỗi | Unicode/header encoding | Multipart → DB → download |
| `../../name` tạo key sai | Raw filename làm key/path | Opaque key generation |
| SHA DB đúng, object bytes khác | Stream truncation/overwrite | S3 GET + SHA-256 + version |
| S3 ETag khác MD5 | Multipart/encryption/provider | Không suy ETag là checksum |
| DB ghi AVAILABLE nhưng object 404 | Dual-write failure | State machine/reconcile |
| Có object không có DB row | S3 PUT thành công, DB commit fail | Orphan detection |
| PENDING_SCAN vẫn download được | Thiếu state gate | Download authorization |
| V2 được scan SAFE bằng kết quả V1 | Thiếu object version guard | CAS fileId/version/digest |
| 403 nhưng storage vẫn nhận file | AuthZ sau side effect | Authorization ordering |
| User khác tenant tải được file | Query không scope tenant | IDOR regression test |
| Presigned complete khi chưa PUT | Tin client complete request | Server HEAD/GET verification |
| Upload timeout tạo hai file IDs | Thiếu idempotency contract | DB unique/request fingerprint |
| Same upload key nhưng bytes khác được chấp nhận | Fingerprint không kiểm | Conflict branch |
| Hai uploads ghi trộn metadata | Mutable storage key | Immutable key + CAS |
| Delete xong vẫn download được | Tombstone/CDN/storage version | State/version/cache |
| CI chạy riêng xanh, suite Connection refused | Spring context reuse container đã stop | Context/container lifecycle |
| File tái xuất hiện sau cleanup | Async scanner/thumbnail còn chạy | Stop workers trước dọn |
| ZIP nhỏ gây heap exhaustion | Không giới hạn expanded bytes | Parser sandbox/quota |
| Browser render HTML không mong muốn | Missing attachment/nosniff | Response policy |

### 31.1. Quy trình điều tra thực tế

1. Xác định đường upload: HTTP multipart qua backend, direct presigned PUT hay S3 multipart.
2. Ghi request ID, fileId/uploadId, tenant đã xác thực, declared MIME và actual body size.
3. Kiểm parsing, filename normalization, MIME detector, full-format validation và size policy.
4. Theo dõi số bytes được stream, computed SHA-256, cancellation và stream close.
5. Kiểm object storage `HEAD`/`GET`, bucket/key/version và checksum từ downloaded bytes.
6. Query committed PostgreSQL metadata và lifecycle status.
7. Kiểm scan result, outbox, thumbnail jobs và object version chúng đã xử lý.
8. Nếu chỉ fail CI, kiểm bucket ownership, container mappings, cached context và async cleanup.
9. Thêm regression test ở tầng hẹp nhất; thêm full integration nếu lỗi phụ thuộc hai systems.

Không sửa lỗi “201 nhưng object sai bytes” bằng cách chỉ nới HTTP assertion hoặc tăng timeout.

## 32. Bài thực hành: API đính kèm hóa đơn

**Bối cảnh:** Checkout cho user upload PDF/PNG/JPEG tối đa 10 MiB. API xác thực tenant, lưu private object vào S3-compatible store, metadata trong PostgreSQL, phát `FileUploaded` vào outbox. Scanner làm việc async; chỉ sau khi scanner trả SAFE cho **đúng object version**, download API mới cho phép user cùng tenant tải.

### 32.1. Given–When–Then

```text
Given:
  PostgreSQL Testcontainers và LocalStack đã khởi động.
  Migrations tạo stored_files + outbox.
  Tenant T và principal P có quyền upload.
  Fixture PNG B có actual size N, SHA-256 H.
  File/upload IDs riêng cho invocation.
  Scanner fake sẽ trả SAFE cho object version V.

When:
  P POST multipart(file=B, declared=image/png,
                   filename="Ảnh hóa đơn.png").
  API lưu object B, DB metadata và PENDING_SCAN.
  Scanner xử lý chính fileId/version V.
  API chuyển status sang AVAILABLE.
  P GET /files/{fileId}.

Then:
  DB size=N, sha256=H, content type=image/png.
  S3 GET trả đúng B byte-for-byte.
  HTTP download trả đúng B + safe headers.
  Một logical file, một FileUploaded event.
  User thuộc tenant khác không đọc được.
```

### 32.2. Nâng cấp bài thực hành

**Bài 1:** Declared PNG nhưng bytes HTML: reject trước public storage; assert không AVAILABLE.

**Bài 2:** Filename `../../x.pdf` và CR/LF: server dùng key opaque, response header không bị injection.

**Bài 3:** Bytes bị cắt giữa stream: không ghi checksum/size partial như completed file, cleanup staging.

**Bài 4:** PutObject thành công nhưng DB COMMIT fail: orphan cleanup/reconciliation không xóa object khác.

**Bài 5:** Scan V1 về sau khi object V2 đã thay thế: không đánh AVAILABLE nhầm V2.

**Bài 6:** Upload request retry cùng idempotency key và bytes: một file ID; cùng key nhưng bytes khác phải conflict.

**Bài 7:** Direct presigned upload complete khi object không tồn tại/sai checksum: không finalize.

**Bài 8:** Hai concurrent writers cùng expected version: một winner hoặc kết quả hợp lệ theo versioning contract; DB digest luôn khớp object pointer.

**Bài 9:** Upload hợp lệ nhưng user tenant B GET file tenant A: 403/404, không lộ bytes/metadata.

**Bài 10:** ZIP entry path traversal và bounded expanded size: không ghi bên ngoài root, không exhaustion.

### 32.3. Câu hỏi tự đánh giá

1. Vì sao `Content-Type: image/png` chưa chứng minh payload là PNG?
2. Khi nào `getOriginalFilename()` có thể dẫn tới path traversal hoặc header injection?
3. Phân biệt declared MIME, detected MIME và validated file type.
4. Magic bytes có đủ chứng minh file an toàn trước malware không?
5. SHA-256 kiểm điều gì và **không** kiểm điều gì?
6. Vì sao digest trên bytes trước PUT khác với bằng chứng bytes đã persist?
7. Vì sao S3 ETag không mặc định là SHA-256/MD5 của toàn file?
8. `HEAD Object` trả Content-Type có nghĩa S3 đã parse file format không?
9. `Content-Length` client có đủ để chặn một stream chunked vượt quota không?
10. HTTP multipart form và S3 multipart upload khác nhau như thế nào?
11. Khi presigned upload direct, vì sao API cần finalize và verify object?
12. Presigned URL có thể bị user khác sử dụng trong thời hạn còn hiệu lực không?
13. `@Transactional` của Spring có rollback được PutObject không?
14. Nếu scanner trả kết quả V1 sau khi V2 được upload, phải kiểm gì?
15. Một tệp PENDING_SCAN có được tải công khai ngay không?
16. Vì sao cùng `Idempotency-Key` nhưng bytes khác không thể tùy tiện trả result cũ?
17. Filename giống nhau ở hai tenants có nên tạo storage key giống nhau không?
18. Làm thế nào kiểm byte-for-byte integrity từ request đến download?
19. MockMvc có đủ kiểm body-size limits của proxy/nginx không?
20. Vì sao cleanup cần đợi async scanner/thumbnail workers dừng?
21. Object versioning có thể làm DELETE semantics khác khi không bật versioning thế nào?
22. Range GET bytes 100–199 có thể so SHA-256 với toàn object không?
23. Nếu một test lưu object vào LocalStack thành công, đã kiểm được AWS IAM policy production chưa?
24. Khi DB metadata sai nhưng object bytes đúng, có thể coi upload đã nhất quán không?

## 33. Checklist trước khi bật integration tests trong CI

- [ ] Client filename, MIME, size và checksum đều được coi là untrusted inputs.
- [ ] HTTP multipart request Content-Type được phân biệt với file-part Content-Type.
- [ ] File storage key opaque, không nối raw filename làm path.
- [ ] Filename normalize/sanitize/escape cho database, response và logs.
- [ ] Detected MIME/format validation kiểm bytes thật, không chỉ extension/magic bytes.
- [ ] Size limits áp dụng cho actual bytes và expanded archive/image resources.
- [ ] Có tests empty, truncated, spoofed, Unicode, path traversal và exact-size boundary.
- [ ] SHA-256 được tính đúng bytes và kiểm lại từ object GET.
- [ ] Không dùng ETag hay VersionId như checksum SHA-256 khi chưa có contract.
- [ ] Có tests object HEAD metadata lẫn GET content bytes.
- [ ] PostgreSQL record có owner/tenant, key/version, content type, size, digest, lifecycle status.
- [ ] Status AVAILABLE chỉ sau validation/scan cần thiết.
- [ ] Download kiểm tenant/ACL và trạng thái trước khi đọc bytes.
- [ ] Download trả Content-Type, Content-Disposition và nosniff an toàn.
- [ ] Range download có tests riêng nếu supported.
- [ ] Presigned URLs có scope/key/TTL/signed headers phù hợp; không log capability.
- [ ] Direct upload finalize xác minh storage object, không tin callback của client.
- [ ] S3 multipart incomplete/failed sessions được abort/reconcile.
- [ ] Upload retry có idempotency và payload fingerprint theo business contract.
- [ ] Concurrent upload/update có immutable key/version/CAS hoặc conflict policy.
- [ ] DB/S3 dual-write failure có orphan cleanup và state reconciliation.
- [ ] Stream failure không tạo file AVAILABLE với bytes partial.
- [ ] Scanner/thumbnail job idempotent và kiểm đúng file object version.
- [ ] Không tạo lại external effects khi retry event đã xử lý.
- [ ] Một số tests dùng PostgreSQL và S3-compatible Testcontainers thật.
- [ ] Network/gateway/parser limits được kiểm bằng HTTP test riêng khi thuộc phạm vi.
- [ ] Không dùng `@Transactional` trên JUnit test để giả bằng chứng DB commit.
- [ ] Context cache và container lifecycle tương thích khi chạy toàn suite.
- [ ] Fixtures bytes/digest/metadata deterministic, không dùng user files thật.
- [ ] Test-owned bucket/object key/DB row/temp directory/tenant có namespace rõ.
- [ ] Không xóa shared bucket hay truncate DB của CI worker khác.
- [ ] Stop background writers/relays/scanner trước cleanup.
- [ ] Không log raw file bytes, tokens, presigned URLs, secrets hoặc PII.
- [ ] Async waits có deadline; không phụ thuộc fixed `Thread.sleep`.
- [ ] Báo cáo giới hạn chính xác: MockMvc, HTTP network, PostgreSQL, object store, scanner hoặc AWS sandbox.
- [ ] Suite chạy độc lập, lặp lại và song song mà không phụ thuộc thứ tự.

## Kết luận

**Metadata, content type và checksum chỉ có giá trị khi được gắn với đúng bytes, đúng object version và đúng chủ thể được quyền truy cập.** Part `Content-Type` và filename là những tuyên bố từ client; magic bytes giúp phân loại nhưng không thay thế format validation hay quét nội dung độc hại; ETag không mặc định là SHA-256; và một response HTTP thành công chưa chứng minh database cùng object store đã nhất quán.

Một chiến lược upload bền vững cần storage key opaque, giới hạn actual bytes, tính digest tại boundary đáng tin, lưu metadata với lifecycle rõ, verify object sau upload và kiểm lại lúc download theo contract. Vì PostgreSQL và object storage không chia sẻ transaction, phải có idempotency, object versioning, failure handling và orphan reconciliation; scan/thumbnail jobs cũng cần gắn với đúng file version.

Trong **integration test**, hãy dùng **JUnit, Spring TestContext, PostgreSQL Testcontainers và S3-compatible LocalStack/MinIO** để gửi binary fixtures thật, kiểm declared/detected MIME, tính SHA-256, GET lại đúng bytes và kiểm committed metadata. Khi API, storage, database và scanner được kiểm theo đúng ranh giới cùng các fixture có ownership riêng trong CI, bộ test sẽ phát hiện lỗi hỏng nội dung, sai metadata và rò rỉ quyền truy cập mà không phá dữ liệu của các worker chạy song song.




