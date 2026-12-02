# Upload tệp lớn lên OSS bằng streaming và multipart

## 1. Bối cảnh: một dịch vụ Java nhận và lưu tệp dung lượng lớn

Một hệ thống đào tạo trực tuyến và thương mại điện tử cần nhận **video bài giảng, bản sao dữ liệu, ảnh chất lượng cao, tệp ZIP/CSV và báo cáo** có thể lên tới hàng gigabyte. Java service chạy trên **ECS** hoặc **ACK**, cần ghi dữ liệu vào **Alibaba Cloud Object Storage Service (OSS)**, đồng thời giữ ứng dụng ổn định khi nhiều người upload qua mạng không ổn định.

Ví dụ tình huống thất bại:

```text
Client -> HTTPS -> Spring Boot endpoint
                   -> file.getBytes()
                   -> byte[] 2 GiB trên JVM
                   -> OSS PutObject
                   -> OutOfMemoryError / 5 GB limit / proxy timeout
```

Đường xử lý này vừa có nguy cơ **đọc toàn bộ file vào heap**, vừa phụ thuộc **một yêu cầu HTTP kéo dài**, không có checkpoint từng phần, và sai hoàn toàn với giới hạn `PutObject` nếu file trên 5 GB.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng ứng dụng trên Alibaba Cloud từ RAM/VPC/ECS/OSS/RDS tới ACK, serverless và tích hợp sự kiện, chú trọng bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Tích hợp dịch vụ trong Java**, chủ đề trực tiếp là **Upload tệp lớn lên OSS bằng streaming và multipart**.

### Sau bài học, người học có thể

1. Phân biệt **simple upload bằng stream**, **multipart protocol**, **resumable upload có checkpoint** và **direct-to-OSS upload**.
2. Nhớ các giới hạn OSS: **5 GB** cho simple upload, **48,8 TB** cho multipart, part **100 KB–5 GB**, tối đa **10.000 parts**; part cuối được phép dưới 100 KB.
3. Thiết kế luồng **InitiateMultipartUpload → UploadPart → CompleteMultipartUpload** và **Abort/ListParts** khi phục hồi.
4. Viết Java uploader đọc **InputStream từng khối**, không tạo `byte[]` chứa toàn bộ tệp; nhận biết rủi ro stream không thể rewind.
5. Dùng đúng APIs của **OSS Java SDK V1** và **OSS Java SDK V2**, không nhầm với Alibaba Cloud OpenAPI generated client.
6. Dùng **RAM role/STS dynamic credential provider**, VPC internal endpoint/TLS và bucket policy/ACL hẹp.
7. Thiết kế Spring Boot ingress streaming, backpressure, bounded memory, cancellation và direct-upload bằng STS/presigned part URLs.
8. Tính **part size/concurrency/heap/network/OSS requests**, xử lý retry/idempotency/unknown Complete outcome.
9. Kiểm integrity bằng **Content-MD5 hoặc CRC64**, hiểu vì sao final multipart ETag **không là MD5 toàn file**.
10. Vận hành **checkpoint, incomplete multipart lifecycle cleanup, CloudMonitor/SLS, cost/quota** và làm lab kiểm thử lỗi.

> **Phạm vi kỹ thuật:** Nội dung bám tài liệu Alibaba Cloud OSS được cập nhật đến **tháng 11/2026**, ưu tiên API `oss:PutObject`, các thao tác multipart, Java SDK V1/V2 và OSS storage/lifecycle. Mọi bucket/key/region trong code là ví dụ; lệnh thực hành chỉ dành cho tài khoản **sandbox được ủy quyền**. Chưa thực hiện vòng kiểm định học thuật STEP 6.

## 2. “Streaming” và “multipart” không đồng nghĩa

| Khái niệm | Định nghĩa | Dùng khi nào | Giới hạn/cảnh báo |
|---|---|---|---|
**Java InputStream streaming** | Đọc tuần tự theo buffer thay vì toàn bộ file | Dữ liệu từ HTTP, file, pipe, network | Stream một chiều, retry có thể cần nguồn có thể đọc lại |
**Simple upload/PutObject** | Gửi toàn bộ object trong một request | File nhỏ/vừa, mạng ổn định | OSS tối đa **5 GB** một object |
**Multipart upload** | Chia dữ liệu thành nhiều `UploadPart`, có `UploadId` và `Complete` | File lớn, parallel, retry từng part | Tối đa **10.000 parts**, **48,8 TB** object |
**Resumable upload** | Ghi checkpoint để tiếp tục những parts còn thiếu sau sự cố | Local file có thể seek, mạng không ổn định | Cần checkpoint và nguồn đầu vào không đổi |
**Append upload** | Ghi thêm vào appendable object | Log/stream liên tục có chiến lược append | Không thay thế multipart cho file lớn thông thường |
**Direct browser-to-OSS** | Client trực tiếp gửi dữ liệu đến OSS | Browser/mobile file lớn, tránh proxy Java | STS/presigned auth và CORS; mỗi part phải được ủy quyền |

**Lưu ý:** Streaming tiết kiệm heap **không tự tạo resume**. Multipart cho phép retry và lắp ghép parts **không tự tạo checkpoint bền vững**. Resumable upload là cách quản lý **upload ID + part state + nguồn có thể đọc lại** để tiếp tục sau khi process/network chết.

### 2.1. Đường dữ liệu khi Java chỉ là backend điều khiển

```mermaid
flowchart LR
    B["Browser/mobile"]
    JAVA["Spring Boot control API<br/>auth / initiate / commit"]
    STS["RAM/STS short-lived scope"]
    OSS["OSS Bucket multipart"]
    DB["RDS upload session metadata"]
    B -->|"initiate, get scoped auth"| JAVA
    JAVA --> STS
    JAVA --> DB
    B -->|"UploadPart over HTTPS directly"| OSS
    B -->|"complete with part ETags"| JAVA
    JAVA -->|"Verify ownership + Complete"| OSS
    JAVA --> DB
```

Với nguồn dữ liệu từ browser/mobile, đây thường là mô hình hiệu quả nhất: **file không đi qua heap/HTTP proxy của Java**. Backend kiểm identity và tạo credential/URLs hẹp, còn OSS nhận bytes trực tiếp.

### 2.2. Khi Java cần nhận stream thực sự

```mermaid
flowchart LR
    EXT["Authorized external system"]
    HTTP["Java HTTP InputStream"]
    BUF["Bounded part buffer<br/>8 MiB example"]
    OSS["OSS MultipartUpload"]
    EXT -->|"HTTPS POST streaming"| HTTP
    HTTP -->|"read up to part size"| BUF
    BUF -->|"UploadPart, reuse buffer"| OSS
```

Mô hình này phù hợp dữ liệu từ webhook, stream giải mã/biến đổi tại server, hoặc người gửi không hỗ trợ direct OSS. Nhưng nó có thêm hop, nhiều kết nối, timeout/băng thông và rủi ro proxy buffering; cần giới hạn số uploads đồng thời.

## 3. Giới hạn và quy tắc multipart OSS (tài liệu 2026)

| Thông số | Giá trị/ràng buộc | Hệ quả với thiết kế |
|---|---|---|
Simple `PutObject` | Tối đa **5 GB** | File lớn hơn phải dùng multipart/resumable |
Multipart max object | Khoảng **48,8 TB** | Kiểm kích thước trước khi nhận |
PartNumber | **1–10.000** | Không thể upload vô hạn số parts |
Part size | **100 KB–5 GB**, ngoại lệ part cuối có thể nhỏ | Tránh buffer quá nhỏ cho stream dài |
Thứ tự upload | Không bắt buộc tuần tự | Parallel parts có thể hoàn thành khác thứ tự |
Thứ tự khi Complete | **PartNumber tăng dần** | Sắp ETags trước khi Complete |
Gaps in PartNumber | Có thể tồn tại nếu list parts tăng dần hợp lệ | Không tự yêu cầu liên tục, nhưng bài lab dùng 1..N |
Trùng PartNumber trong cùng UploadId | **Ghi đè** part cũ | Retry cùng partNumber phải gửi **đúng bytes** |
UploadId | Định danh duy nhất của task | Phải lưu cùng bucket/key/owner/expected size |
ETag từng UploadPart | OSS trả về trong response | Lưu theo `partNumber` để Complete |
Complete | Tạo object sau khi xác minh parts | Không publish file trước Complete thành công |
Abort | Hủy task và loại bỏ parts | Cần cleanup khi hủy upload |
Incomplete parts | Có thể chiếm storage và phát sinh phí | Lifecycle abort incomplete multipart |

OSS docs [Limits](https://www.alibabacloud.com/help/en/oss/user-guide/limits), [Multipart upload](https://www.alibabacloud.com/help/en/oss/user-guide/multipart-upload), [CompleteMultipartUpload](https://www.alibabacloud.com/help/en/oss/developer-reference/completemultipartupload).

### 3.1. Một object 6 GB và một object 60 GB cần chiến lược khác

```text
Example 1: file 6 GiB
  part size = 16 MiB
  number of parts = 6 GiB / 16 MiB = 384

Example 2: file 60 GiB
  part size = 64 MiB
  number of parts = 60 GiB / 64 MiB = 960

Example 3: file 1 TiB
  part size = 128 MiB
  number of parts = 8,192
```

Đây là tính toán với **GiB/MiB/TiB theo lũy thừa 1024**, không nhầm GB/GiB. Ví dụ 1 TiB với 8 MiB cho mỗi part tạo **131.072 parts**, vượt giới hạn 10.000, nên phải tăng part size.

### 3.2. Công thức chọn part size khi biết file length

\[
\text{partCount} = \left\lceil \frac{\text{fileBytes}}{\text{partBytes}} \right\rceil
\]

Quy tắc:

1. `partBytes` tối thiểu 100 KB trừ part cuối, tối đa 5 GB.
2. `partCount` không vượt 10.000.
3. Chọn part size đủ lớn để giảm requests nhưng không lớn đến mức retry một part làm tốn quá nhiều thời gian.
4. Cân nhắc memory/concurrency: `bufferPerWorker × activeWorkers`.
5. Khóa `partSize` vào upload session; đổi part boundaries giữa resume có thể khiến cùng PartNumber mang dữ liệu khác.

Ví dụ chọn **16–64 MiB** cho file hàng GiB rồi đo throughput trong sandbox; đó là **điểm khởi đầu vận hành**, không phải default bắt buộc của OSS Java SDK.

### 3.3. Khi input stream không biết trước kích thước

Không thể ước lượng chắc chắn `partCount` ở đầu request. Có hai chiến lược:

- Yêu cầu producer cung cấp **trusted maximum size/Content-Length** và kiểm lại trong khi đọc.
- Giới hạn tổng bytes server đọc, lựa chọn part size đủ lớn để file tối đa theo policy không vượt **10.000 parts**, và fail nếu tới ngưỡng.

Không cho một HTTP body `Transfer-Encoding: chunked` phát vô hạn vào uploader. `Content-Length` do client gửi có thể thiếu hoặc không đáng tin; phải đo **actual bytes read**.

## 4. Multipart là một giao thức có trạng thái

```mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> UPLOADING: Initiate -> UploadId
    UPLOADING --> UPLOADING: UploadPart/ retry part
    UPLOADING --> VERIFY: all ETags captured
    VERIFY --> COMPLETING: CompleteMultipartUpload
    COMPLETING --> COMPLETED: confirmed object
    UPLOADING --> ABORTED: explicit cancel/TTL
    VERIFY --> ABORTED: explicit cancel/TTL
    COMPLETING --> UNKNOWN: network timeout during Complete
    UNKNOWN --> COMPLETED: HeadObject confirms expected object
    UNKNOWN --> UPLOADING: ListParts confirms still open
    COMPLETED --> [*]
    ABORTED --> [*]
```

### 4.1. Initiate không tạo object hoàn chỉnh

`InitiateMultipartUpload` trả `UploadId`, object hiện có cùng key **không bị ảnh hưởng ngay tại Initiate**. Sau khi các parts được upload nhưng chưa Complete, khách hàng **chưa có object hoàn chỉnh** để tải theo key. Các parts chưa hoàn tất cần cleanup nếu bỏ dở.

### 4.2. Mỗi UploadPart có PartNumber và ETag

`UploadPart` dùng `bucket + key + uploadId + partNumber + body`. Response có part ETag/CRC và request ID. OSS có thể nhận parts không theo thứ tự; khi `Complete`, phía client truyền **list parts đúng ETag và partNumber tăng dần**. **Ghi ETag server trả về, không tự bịa hoặc tái sử dụng ETag của upload khác.**

### 4.3. Complete có thể đang xử lý dù client mất kết nối

Docs `CompleteMultipartUpload` nêu OSS có thể tiếp tục xử lý khi client đã disconnected. Nếu timeout giữa Complete, không mặc định upload thất bại rồi **Abort ngay**; có thể object đã hoàn tất. Cần bước **reconcile HeadObject/size/checksum/version ID và ListParts** theo session. Retry Complete chỉ theo kết quả xác minh/SDK semantics và quota.

### 4.4. Abort là thao tác giải phóng tài nguyên

`AbortMultipartUpload` dùng đúng UploadId; sau khi abort, không thể tiếp tục upload parts của task đó. Abort có thể thất bại tạm thời hoặc task đã Complete, nên cleanup worker cần xử lý kết quả idempotent hợp lý, không xóa nhầm object hoàn chỉnh.

### 4.5. Một key có thể có nhiều UploadIds

Hai người có thể initiate hai multipart uploads cùng key; hoàn thành task nào sau có thể thay đổi object hiện tại theo overwrite/versioning semantics. Thiết kế an toàn dùng **object key do backend phát**, tránh user-supplied key tự do, giữ **owner + uploadId** và policy về overwrite/versioning.

## 5. Chọn kiến trúc truyền tải phù hợp

| Nguồn file | Phương án ưu tiên | Vì sao |
|---|---|---|
File nằm trên ổ đĩa ECS/ACK | OSS Java **resumable upload** có checkpoint | File có thể seek, resume sau crash |
Java nhận raw InputStream từ upstream | Bounded-buffer multipart stream | Không giữ toàn file trên heap |
Browser/mobile upload vài GiB | Direct-to-OSS multipart qua scoped STS | Không làm Java proxy bottleneck |
Browser tải file nhỏ | PutObject/form/presigned URL | Ít round-trip hơn multipart |
ETL stream rất lớn với size unknown | Part buffer + upload state/quota, hoặc spool có kiểm soát | Không tràn heap; cân nhắc resume |
Object data được generate từ Java | Pipeline InputStream/Publisher → multipart | Không cần materialize toàn bộ object |
File > 5 GB, mạng chập chờn | Multipart/resumable | Không retry toàn file |
Yêu cầu AV scan trước publish | Upload private/quarantine rồi scan/commit | Không expose object chưa duyệt |

**Quy tắc ưu tiên:** nếu file bắt nguồn từ browser/mobile và không có yêu cầu kiểm tra raw bytes ở JVM, nên để **Java chỉ quản lý identity/upload session** thay vì relay hàng gigabyte qua API Gateway/Function Compute. Nếu buộc proxy, phải đánh giá timeout, buffering, connection limits và costs của từng hop.

### 5.1. Tách control plane và data plane

```mermaid
flowchart TB
    WEB["Web client"]
    API["Java UploadSession API"]
    DB["RDS session records"]
    IAM["RAM role / STS"]
    OSS["OSS Object Storage"]
    JOB["Async validation/scanning worker"]
    WEB -->|"1 initiate"| API
    API --> DB
    API --> IAM
    API -->|"2 authorize upload parts"| WEB
    WEB -->|"3 upload bytes directly"| OSS
    WEB -->|"4 finalize request"| API
    API -->|"5 Complete/verify"| OSS
    API --> DB
    OSS -. "ObjectCreated event / job" .-> JOB
```

Java quản lý: `owner, bucket, key, uploadId, expectedSize, checksum, status`. OSS quản lý dữ liệu part thực. Worker hậu xử lý có thể làm **virus scan/transcode/metadata extraction** rồi mới công bố object; cần đảm bảo các events có thể lặp và worker idempotent.

## 6. API lifecycle: Initiate, UploadPart, ListParts, Complete, Abort

### 6.1. Bộ API cơ bản

| Operation | Đầu vào quan trọng | Đầu ra | Khi dùng |
|---|---|---|---|
`InitiateMultipartUpload` | Bucket, Key, metadata, encryption/storage class | `UploadId` | Bắt đầu session |
`UploadPart` | Bucket, Key, UploadId, PartNumber, bytes | `ETag`, request ID, CRC nếu có | Gửi hoặc retry một part |
`ListParts` | Bucket, Key, UploadId, pagination | Danh sách part numbers, ETags, sizes | Phục hồi/reconcile |
`CompleteMultipartUpload` | Bucket, Key, UploadId, sorted PartNumber/ETag list | Object metadata/ETag/version | Publish object |
`AbortMultipartUpload` | Bucket, Key, UploadId | Xác nhận hủy | Người dùng hủy hoặc TTL cleanup |
`ListMultipartUploads` | Bucket, prefix, markers | Danh sách incomplete sessions | Inventory/lifecycle audit |
`HeadObject` | Bucket, Key | Size, metadata, CRC/version | Kiểm kết quả sau Complete |

**Lưu ý permission:** Initiate/UploadPart/Complete thường yêu cầu **`oss:PutObject`**. `ListParts`, `ListMultipartUploads`, `AbortMultipartUpload` có thể yêu cầu thêm các permissions liên quan đến multipart/list/abort theo RAM action mapping; cần tra **bảng action–API cụ thể** cho phiên bản OSS/role, không tùy tiện cấp `oss:*`. Nếu thêm tagging, KMS, ACL, cần quyền tương ứng.

### 6.2. Multipart request idempotency không giống toàn bộ job idempotency

Gửi lại **đúng cùng PartNumber, cùng bytes** ghi đè part cũ trong UploadId; vậy retry một part **có thể an toàn** nếu bytes giống hệt. Nhưng nếu nguồn InputStream đã đi qua, retry có thể gửi **bytes khác**, và phần ghi đè sẽ làm hỏng object cuối. Phải giữ dữ liệu có thể replay/seek hoặc cache chính part đang upload cho tới khi success.

### 6.3. Không dùng uploadId làm access-control credential

`UploadId` là ID task, **không** tự chứng minh người gọi có quyền. Backend cần xác minh `authenticated user → upload session owner → permitted bucket/key/uploadId` cho mọi thao tác list/complete/abort. Không cho client tùy ý nhập bucket/key vào API nội bộ, vì có thể hủy hoặc hoàn thiện upload của người khác.

### 6.4. Complete list cần nhất quán với server

Ví dụ:

```json
{
  "uploadId": "synthetic-upload-987",
  "bucket": "commerce-lab",
  "key": "private/users/42/video.bin",
  "parts": [
    {"partNumber": 1, "etag": "\"server-etag-1\""},
    {"partNumber": 2, "etag": "\"server-etag-2\""},
    {"partNumber": 3, "etag": "\"server-etag-3\""}
  ]
}
```

Đây là **JSON dữ liệu minh họa của service**, không phải body OpenAPI hoàn chỉnh. Đừng tự bỏ dấu quote ETag khi SDK/API yêu cầu nguyên bản, đừng tính ETag từ local MD5 rồi thay response.

## 7. Phân biệt OSS Java SDK V1, V2 và OpenAPI-generated Java client

| Hướng thư viện | Maven/artifact | API phong cách | Ghi chú |
|---|---|---|---|
**OSS Java SDK V1** | `com.aliyun.oss:aliyun-sdk-oss` | `OSSClientBuilder`, `OSS.uploadPart(UploadPartRequest)` | Dùng phổ biến, mẫu stream dùng `InputStream + setPartSize` |
**OSS Java SDK V2** | `com.aliyun:alibabacloud-oss-v2` | `OSSClient.newBuilder()`, immutable request builders | `BinaryData.fromStream`, `BoundedInputStream`, `Part` |
**Alibaba Cloud OpenAPI Java V2** | `com.aliyun:<service-date>` + `tea-openapi` | `com.aliyun.<service-date>.Client` | SDK sản phẩm OpenAPI khác, **không đồng nghĩa** OSS SDK V2 |
**ossutil 2.0** | CLI | `ossutil cp`, `ossutil api ...` | Kiểm chứng/operations, không phải Java library |

**Đừng copy `com.aliyun.oss.model.UploadPartRequest` V1 vào `com.aliyun.sdk.service.oss2.OSSClient` V2.** Hai generation có names, credentials providers, signing options và return types khác nhau.

### 7.1. Dependency Maven cho V2

```xml
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-oss-v2</artifactId>
    <version>0.5.1</version>
</dependency>
```

Tài liệu OSS SDK quick start năm 2026 dùng **0.5.1 làm ví dụ**, không có nghĩa đó là bản security patch mới nhất. Trong sản phẩm thật, chọn **release được xác nhận tồn tại**, kiểm changelog/compatibility và pin version trong dependency management. Với V1, artifact là `com.aliyun.oss:aliyun-sdk-oss` theo tài liệu cài đặt V1; không nhầm groupId.

### 7.2. Java runtime, heap và SDK client lifecycle

- Dùng Java 17/21 nếu stack Spring Boot yêu cầu, chạy đúng OS/architecture trên ECS/ACK.
- `OSSClient` V2 triển khai `AutoCloseable`, nên có thể dùng `try-with-resources` cho CLI; trong Spring Boot nên giữ **singleton client** và đóng ở shutdown.
- Cấu hình **connect timeout, read/write timeout, retry policy, HTTP pools, TLS** theo nhu cầu.
- Kiểm endpoint đúng region, bucket, signature v4/host/CNAME và internal endpoint, không tự ghép host tùy tiện.
- Không tạo mới client mỗi `UploadPart` hoặc mỗi controller request.

## 8. RAM role và STS: credential sống lâu hơn một lần upload

### 8.1. Không dùng root AccessKey cho Java upload service

Trên ECS nên gắn **instance RAM role** lấy STS qua **IMDSv2**; trên ACK nên dùng **RRSA/OIDC ServiceAccount role**. OSS SDK Java V2 hỗ trợ adapter **`CredentialsProviderSupplier`** đến `credentials-java`, giúp truy vấn bộ STS hiện hành khi SDK cần ký request.

### 8.2. Dynamic credentials adapter cho OSS SDK V2

```java
import com.aliyun.credentials.Client;
import com.aliyun.sdk.service.oss2.credentials.Credentials;
import com.aliyun.sdk.service.oss2.credentials.CredentialsProvider;
import com.aliyun.sdk.service.oss2.credentials.CredentialsProviderSupplier;

// credentialsClient phải lấy từ ECS role/RRSA/OIDC/default chain đã kiểm.
// Không dùng source root AccessKey.
Client credentialsClient = new Client();

CredentialsProvider provider = new CredentialsProviderSupplier(() -> {
    try {
        var current = credentialsClient.getCredential();
        return new Credentials(
                current.getAccessKeyId(),
                current.getAccessKeySecret(),
                current.getSecurityToken());
    } catch (Exception e) {
        throw new IllegalStateException("Cannot resolve OSS credentials", e);
    }
});
```

Đây là **Java fragment**; đặt trong factory/`@Configuration`, kiểm version `credentials-java` và OSS SDK V2 thực tế. Trên production ưu tiên **explicit ECS/RRSA provider** để tránh default chain nhặt static AK từ env. **Không** log `current`, AccessKeySecret hay SecurityToken.

### 8.3. Khác biệt khi dùng temporary credential trong browser

Java backend có thể phát **STS credentials với role/policy chỉ cho prefix upload** hoặc ký **presigned URL theo từng part**. Browser không nên nhận RAM user AK hoặc role của ECS có quyền toàn bucket. Khi STS browser hết hạn, browser cần được cấp lại bởi backend đã xác thực; không tự có quyền assume bất kỳ role ARN.

### 8.4. RAM permissions của multipart và KMS

Một ví dụ tối thiểu để role **ghi** trong một prefix:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:commerce-lab/private/uploads/*"
      ]
    }
  ]
}
```

Role vận hành cần `ListParts`/`AbortMultipartUpload`/`ListMultipartUploads` thì **thêm đúng actions** theo OSS RAM policy reference, không chỉ dựa vào ví dụ `PutObject`. Khi dùng **SSE-KMS**, còn phải xét quyền **KMS key use** và policy/CMK region tương ứng.

## 9. Chọn OSS endpoint, region và domain đúng

### 9.1. Cùng region nên cân nhắc VPC/internal endpoint

Nếu Java service trên ECS/ACK trong cùng region với OSS bucket, dùng endpoint **internal** khi được hỗ trợ để tránh Internet egress không cần thiết. Nhưng cần kiểm **network/VPC reachability**, chính sách nội bộ, DNS, SDK region và bucket endpoint. Mô tả “internal” trong hostname không tự làm routing hoạt động với một VPC khác.

```text
Region example: cn-hangzhou
Bucket: commerce-lab
Java service: ECS/ACK in same region
Endpoint for SDK: documented region-specific OSS internal hostname
TLS: enabled; certificate hostname must match
Object key: private/uploads/<server-generated-UUID>/video.mp4
```

Không dùng HTTP plaintext cho file nhạy cảm chỉ vì đi trong VPC. Cần kiểm cả **OSS bucket encryption** và **transit TLS**.

### 9.2. Quy định custom domain cho OSS bucket tại Trung Quốc đại lục

Tài liệu OSS **12/10/2026** nhắc một chính sách từ **20/03/2025**: **người dùng OSS mới** truy cập data APIs vào bucket ở **Chinese mainland regions** phải dùng **custom domain (CNAME)** cho các thao tác bị ảnh hưởng; default public endpoints có thể bị hạn chế. Điều này **không áp dụng máy móc cho mọi region/bucket/internal endpoint**. Kiểm thông báo chính thức theo loại account/region/API, TLS certificate binding và OSS domain trước khi dùng code ví dụ `cn-hangzhou`.

### 9.3. Kiểm browser CORS và DNS

Direct browser upload cần **OSS CORS rule** cho origin được phép, HTTP methods `PUT/POST` theo flow, và expose response headers như `ETag`. CORS không thay STS authorization; người dùng ngoài browser vẫn có thể gửi HTTP request nếu policy không đủ hẹp. Với presigned URLs, Host/headers/query được ký phải khớp request thực; proxy rewrite có thể phá signature.

## 10. OSS Java SDK V2: mẫu multipart cho **file có kích thước biết trước**

### 10.1. Cách đọc file mà không tải toàn bộ vào heap

Mẫu SDK V2 từ OSS docs dùng:

- `OSSClient.newBuilder()` kết hợp dynamic credentials provider.
- `InitiateMultipartUploadRequest.newBuilder()` nhận UploadId.
- Với mỗi phần, mở `FileInputStream`, đến offset, bọc `BoundedInputStream` có giới hạn part length.
- `UploadPartRequest.newBuilder().body(BinaryData.fromStream(...))`, lưu server ETag vào `Part`.
- Sắp PartNumber tăng dần, gọi `CompleteMultipartUploadRequest`.

Với Java 17, dùng `skipNBytes(offset)` để tránh lỗi khi `InputStream.skip(offset)` chỉ bỏ một phần bytes. Vì mỗi part mở một file descriptor mới, ví dụ này rõ ràng và đúng chức năng nhưng **không tối ưu I/O nhất**; nếu cần hiệu năng cao, dùng seekable channel/UploadManager và benchmark.

### 10.2. Mẫu Java V2 (dữ liệu từ file có thể seek)

```java
import com.aliyun.sdk.service.oss2.OSSClient;
import com.aliyun.sdk.service.oss2.io.BoundedInputStream;
import com.aliyun.sdk.service.oss2.models.*;
import com.aliyun.sdk.service.oss2.transport.BinaryData;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class FileMultipartUploaderV2 {
    private static final long PART_SIZE = 16L * 1024 * 1024;
    private static final int MAX_PARTS = 10_000;

    // client đã được inject, có CredentialsProvider dynamic.
    public static String upload(OSSClient client, String bucket, String key,
                                Path file) throws Exception {
        long fileSize = Files.size(file);
        if (fileSize <= 0) {
            throw new IllegalArgumentException("Use PutObject for empty file");
        }
        long partCount = (fileSize + PART_SIZE - 1) / PART_SIZE;
        if (partCount > MAX_PARTS) {
            throw new IllegalArgumentException("Increase part size for this file");
        }

        var started = client.initiateMultipartUpload(
            InitiateMultipartUploadRequest.newBuilder()
                .bucket(bucket).key(key).build());
        String uploadId = started.initiateMultipartUpload().uploadId();
        List<Part> parts = new ArrayList<>();

        // Không tự động abort nếu Complete timeout: phải reconcile trạng thái.
        for (int n = 1; n <= partCount; n++) {
            long offset = (n - 1L) * PART_SIZE;
            long length = Math.min(PART_SIZE, fileSize - offset);
            try (InputStream stream = new FileInputStream(file.toFile())) {
                stream.skipNBytes(offset);
                BoundedInputStream partStream = new BoundedInputStream(
                    stream, length);

                var uploaded = client.uploadPart(
                    UploadPartRequest.newBuilder()
                        .bucket(bucket)
                        .key(key)
                        .uploadId(uploadId)
                        .partNumber((long) n)
                        .body(BinaryData.fromStream(partStream))
                        .build());

                parts.add(Part.newBuilder()
                    .partNumber((long) n)
                    .eTag(uploaded.eTag())
                    .build());
            }
        }

        parts.sort(Comparator.comparing(Part::partNumber));
        var request = CompleteMultipartUploadRequest.newBuilder()
            .bucket(bucket).key(key).uploadId(uploadId)
            .completeMultipartUpload(
                CompleteMultipartUpload.newBuilder()
                    .parts(parts).build())
            .build();
        var completed = client.completeMultipartUpload(request);
        return completed.completeMultipartUpload().eTag();
    }
}
```

**Giới hạn của ví dụ:** đây là mã trình bày API V2 đã được tài liệu hỗ trợ; **chưa** có checkpoint bền, retry/backoff, timeouts, checksum/object verification, concurrency, structured logs, metadata, max object size validation hoặc abort cleanup. `PART_SIZE=16 MiB` là lựa chọn lab, giới hạn file tối đa `16 MiB × 10.000 ≈ 156,25 GiB`; với file lớn hơn phải tăng part size. Với multipart thật ở production, dùng uploader cấp cao hoặc state machine đầy đủ.

### 10.3. Tạo client một lần với provider đã xác thực

```java
import com.aliyun.sdk.service.oss2.OSSClient;

// provider được tạo từ Credentials Java ECS role / RRSA (mục 8).
try (OSSClient oss = OSSClient.newBuilder()
        .credentialsProvider(provider)
        .region("cn-hangzhou")
        .endpoint("<APPROVED_OSS_ENDPOINT>")
        .build()) {
    String etag = FileMultipartUploaderV2.upload(
        oss, "commerce-lab", "private/uploads/demo.bin",
        java.nio.file.Path.of("/data/lab/demo.bin"));
}
```

Trong Spring Boot, thay `try-with-resources` per request bằng **singleton bean và lifecycle shutdown**. Chỉ dùng endpoint được vận hành/điều kiện region cho phép; `<APPROVED_OSS_ENDPOINT>` phải được thay bằng host thực theo OSS docs.

### 10.4. Vì sao không lặp lại code Java V1 cho SDK V2?

OSS Java SDK V1 `UploadPartRequest` có `setPartSize` và `setInputStream`; V2 dùng `BinaryData.fromStream`/`BoundedInputStream`. Code chỉ dựa vào **InputStream semantics** có thể áp cho cả hai nhưng constructor/method/builder **không hoán đổi**. Kiểm artifact version 2026 trước khi copy snippet.

## 11. Upload một InputStream không biết trước độ dài

### 11.1. Bài toán của network stream

Spring Boot nhận HTTP `application/octet-stream` theo dạng chunked, không có `Content-Length`. Với file trên 5 GB, không thể dùng `PutObject` một lần. Cách an toàn:

1. Đọc **đủ một part** (ví dụ 8 MiB) vào buffer giới hạn.
2. Gọi `UploadPart` với `partSize=actualBytesRead`.
3. Chỉ sau khi part thành công mới tái sử dụng buffer cho part kế.
4. Lưu ETag và part number, giới hạn **tổng bytes**.
5. Khi EOF, `Complete`; nếu stream rỗng, xử lý riêng bằng `PutObject` hoặc báo input invalid.

**Điểm mấu chốt:** Với stream không seek được, nếu phần đã đọc bị gửi lỗi, ta phải **giữ chính bytes của phần đó để retry**. Nếu buffer bị tái sử dụng/trống, không thể đọc lại các bytes đó từ mạng.

### 11.2. Bộ nhớ được chặn bằng part size

Giả sử part buffer = 8 MiB, 40 requests upload đồng thời:

```text
Application part buffers:
  8 MiB × 40 = 320 MiB

Additional memory:
  HTTP server buffers,
  SDK transport buffers,
  TLS/native/direct buffers,
  thread stacks and application heap,
  DB/queue caches.
```

Không chọn Kubernetes memory limit bằng đúng 320 MiB; cần đo **heap + RSS + direct memory**. Nếu có 100 concurrent streams với part buffer 64 MiB, riêng byte arrays đã cần ~6,25 GiB, rất dễ OOM. Nên có **semaphore/queue** giới hạn số proxy uploads đang hoạt động.

### 11.3. InputStream.read không bảo đảm đầy buffer

Một lời gọi `InputStream.read(buffer)` có thể trả ít bytes hơn số cần, kể cả chưa EOF. Với Java 17, `input.readNBytes(buffer, 0, buffer.length)` cố đọc tới số byte yêu cầu hoặc EOF, nên thích hợp để tạo phần đầy đủ (trừ part cuối). **Không** dùng `available()` làm file size hoặc dự đoán EOF: nó chỉ là số bytes có thể đọc mà không block theo implementation.

### 11.4. Chunked transfer encoding và part boundaries

HTTP chunk sizes **không** cần trùng OSS part sizes. Java reader ghép dữ liệu thành các part 8 MiB, trong khi TCP/HTTP có thể chia thành các chunks nhỏ hơn nhiều. Không dùng số byte trong một TCP packet làm `UploadPartRequest.partSize`.

## 12. OSS Java SDK V1: ví dụ multipart upload từ InputStream

Đây là minh họa **sequential streaming** dựa trên Java SDK V1, đặc biệt với `OSS.uploadPart`, `UploadPartRequest.setPartSize`, `ByteArrayInputStream`. Với nguồn một chiều, ví dụ **không** tự làm retry xuyên process restart; để resume sau crash cần durable source hoặc upload trực tiếp theo part từ client.

### 12.1. Uploader class đầy đủ

```java
package example.commerce.oss;

import com.aliyun.oss.OSS;
import com.aliyun.oss.model.AbortMultipartUploadRequest;
import com.aliyun.oss.model.CompleteMultipartUploadRequest;
import com.aliyun.oss.model.InitiateMultipartUploadRequest;
import com.aliyun.oss.model.PartETag;
import com.aliyun.oss.model.UploadPartRequest;
import com.aliyun.oss.model.UploadPartResult;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class StreamMultipartUploaderV1 {
    private static final int PART_SIZE = 8 * 1024 * 1024;
    private static final int MAX_PARTS = 10_000;
    private final OSS oss;  // Singleton OSS SDK V1 client

    public StreamMultipartUploaderV1(OSS oss) {
        this.oss = oss;
    }

    // maxBytes do backend định theo quota của user/file type.
    public void upload(InputStream source, String bucket, String key,
                       long maxBytes) throws Exception {
        if (maxBytes <= 0) throw new IllegalArgumentException("maxBytes");

        var init = oss.initiateMultipartUpload(
                new InitiateMultipartUploadRequest(bucket, key));
        String uploadId = init.getUploadId();
        List<PartETag> tags = new ArrayList<>();
        byte[] buffer = new byte[PART_SIZE];
        long total = 0;
        boolean completionStarted = false;

        try {
            int len;
            int partNumber = 1;
            while ((len = source.readNBytes(
                    buffer, 0, buffer.length)) > 0) {
                if (partNumber > MAX_PARTS ||
                    total > maxBytes - len) {
                    throw new IOException("Upload exceeds permitted size");
                }

                UploadPartRequest part = new UploadPartRequest();
                part.setBucketName(bucket);
                part.setKey(key);
                part.setUploadId(uploadId);
                part.setPartNumber(partNumber);
                part.setPartSize(len);
                part.setInputStream(
                    new ByteArrayInputStream(buffer, 0, len));

                // Synchronous call; buffer chưa bị tái sử dụng.
                UploadPartResult result = oss.uploadPart(part);
                tags.add(result.getPartETag());
                total += len;
                partNumber++;
            }

            if (tags.isEmpty()) {
                throw new IOException(
                    "Empty input: choose PutObject for zero-length object");
            }

            tags.sort(Comparator.comparingInt(PartETag::getPartNumber));
            completionStarted = true;
            oss.completeMultipartUpload(
                new CompleteMultipartUploadRequest(
                    bucket, key, uploadId, tags));

        } catch (Exception cause) {
            if (!completionStarted) {
                // Chỉ tự abort khi chưa vào trạng thái Complete.
                // Hệ thống có resumable checkpoint phải dùng policy khác.
                try {
                    oss.abortMultipartUpload(
                        new AbortMultipartUploadRequest(
                            bucket, key, uploadId));
                } catch (Exception abortFailure) {
                    cause.addSuppressed(abortFailure);
                }
            }
            // Khi completionStarted, trạng thái có thể UNKNOWN;
            // production cần reconcile bằng HeadObject/ListParts.
            throw cause;
        }
    }
}
```

### 12.2. Những điểm cần đọc kỹ trong ví dụ

- **`byte[8 MiB]`** là bộ nhớ cố định theo **một upload**, không tỷ lệ với tổng file size.
- `readNBytes` dùng Java 11+, ví dụ định hướng Java 17/Spring Boot 3.
- `ByteArrayInputStream` dùng đúng `len`; part cuối có thể nhỏ hơn 100 KB, các part trước thường đầy 8 MiB.
- `setPartSize(len)` bằng **số bytes thực đọc**, không luôn bằng 8 MiB.
- `UploadPart` gọi đồng bộ rồi mới đọc phần tiếp, nên buffer không bị overwrite trong lúc SDK còn upload.
- **Không tự có retry đáng tin**: nếu `UploadPart` thất bại giữa stream, code abort; muốn retry cần giữ buffer và thử lại cùng PartNumber/bytes với bounded retries.
- Nếu `Complete` có thể đã xử lý dù kết nối bị mất, ví dụ **không abort** trong nhánh unknown. Một hệ thống hoàn chỉnh phải persist uploadId+tags, sau đó chạy reconciliation worker.
- Java service cần **cancel/timeout handling, socket/read deadlines, monitoring và concurrency limits** riêng; lớp trên không tự đáp ứng production SLA.
- Nếu muốn hỗ trợ **empty object**, xử lý trước bằng `PutObject` khi có thể biết stream rỗng, không tạo 0-part multipart task.

### 12.3. Retry part phải tái tạo InputStream từ cùng bytes

Một cách đúng về mặt ý tưởng:

```java
// Pseudocode: retry tối đa 3 lần với backoff + jitter, không dùng while(true).
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        // Tạo NEW stream từ buffer gốc cho mỗi attempt.
        part.setInputStream(new ByteArrayInputStream(buffer, 0, len));
        UploadPartResult r = oss.uploadPart(part);
        return r.getPartETag();
    } catch (TransientNetworkException e) {
        if (attempt == 3) throw e;
        sleepWithExponentialBackoffAndJitter(attempt);
    }
}
```

Đây **chỉ là pseudocode** (các tên `TransientNetworkException`/`sleepWithExponentialBackoffAndJitter` không phải APIs OSS SDK). Cần phân loại errors thực tế: **network timeout/throttling** có thể retry, còn **AccessDenied, InvalidArgument, entity too large, invalid signature** phải xử lý nguyên nhân thay vì gửi lặp.

## 13. Spring Boot: nhận raw request body và forward sang OSS

### 13.1. Controller với `HttpServletRequest.getInputStream()`

```java
package example.commerce.oss;

import jakarta.servlet.http.HttpServletRequest;
import java.io.InputStream;
import java.security.Principal;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class UploadStreamController {
    private final StreamMultipartUploaderV1 uploader;
    private final UploadSessionService sessions; // Implement in application

    public UploadStreamController(
            StreamMultipartUploaderV1 uploader,
            UploadSessionService sessions) {
        this.uploader = uploader;
        this.sessions = sessions;
    }

    @PostMapping(value = "/api/uploads/proxy",
                 consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    public ResponseEntity<String> upload(
            HttpServletRequest request,
            Principal principal) throws Exception {

        // Authenticate + authorize user first; server chooses bucket/key.
        var s = sessions.createAuthorizedSession(
                principal, request.getContentLengthLong());
        try (InputStream in = request.getInputStream()) {
            uploader.upload(in, s.bucket(), s.key(), s.maxBytes());
        }
        sessions.markCompletedAfterObjectVerification(s.id());
        return ResponseEntity.ok(s.id());
    }
}
```

Các kiểu `UploadSessionService` và session record ở đây là **application placeholders**, không phải classes của Spring Boot/OSS SDK. Trong ứng dụng thực, phải tự triển khai **authorization, anti-duplicate sessions, quota checks, HeadObject validation, async errors và database transaction/state updates**. Không cho client truyền trực tiếp `bucket/key` vào Java API khi thiếu xác minh sở hữu.

### 13.2. Tại sao không dùng `MultipartFile.getBytes()`?

`MultipartFile.getBytes()` có thể tạo một byte array chứa **toàn bộ file**, làm heap phình theo size. Spring Servlet multipart resolver có thể **spool lên disk**, không mặc định mọi `MultipartFile` đều nằm trong RAM; nhưng gọi `getBytes()` trong code lại có thể cấp phát mảng lớn.

Nếu dùng `MultipartFile.getInputStream()`, hãy nhớ **multipart parser đã có thể đọc/spool request trước khi controller chạy**. Với yêu cầu relay raw stream và zero staging, `HttpServletRequest.getInputStream()` + `application/octet-stream` có thể rõ ràng hơn, nhưng vẫn phụ thuộc ingress proxy/framework buffering.

### 13.3. Những giới hạn upload cần đặt ở nhiều lớp

| Lớp | Ràng buộc |
|---|---|
Edge/API Gateway/WAF | Max request body/timeouts; có thể không phù hợp file nhiều GiB |
Nginx/Ingress/ALB | `client_max_body_size`, request buffering, idle timeouts |
Spring Servlet | Thread concurrency, `max-request-size` cho multipart forms |
Java application | **Max actual bytes**, type/signature validation, quota/account |
OSS SDK | Part size, 10k parts, retries/timeouts |
OSS bucket | Max object size, policy, encryption, lifecycle |

`spring.servlet.multipart.max-file-size` và `max-request-size` chủ yếu áp cho **multipart/form-data**, **không nên coi là toàn bộ giới hạn của raw `application/octet-stream`**. Với raw request stream, phải tự áp max bytes trong uploader và kiểm gateway limits.

### 13.4. Không block vô hạn request threads

Một request kéo dài 20 phút giữ Servlet thread, socket và ingress connection. Với 200 concurrent uploads, backend dễ cạn request threads/connection pools. Dùng **semaphore, bounded queue, per-user quota, cancellation**, hoặc tốt hơn là **direct browser-to-OSS** có upload session API.

### 13.5. Xử lý client disconnect

Nếu client đóng kết nối giữa stream, `readNBytes` có thể throw `IOException`; uploader nên abort nếu chưa Complete hoặc để trạng thái **RETRYABLE** khi có durable checkpoint. Không kết luận “upload đã xong” chỉ vì OSS đã nhận 90% parts.

## 14. Browser/mobile direct multipart với Java control API

### 14.1. Quy trình chuẩn

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Spring Boot Auth API
    participant R as RDS UploadSession
    participant O as OSS
    B->>A: POST /uploads/initiate (name, size, type)
    A->>A: Authenticate, quota/extension, choose key
    A->>O: InitiateMultipartUpload
    O-->>A: UploadId
    A->>R: Save owner, key, UploadId, expectedSize
    A-->>B: Upload session + scoped STS/part URLs
    loop each part
      B->>O: UploadPart over HTTPS
      O-->>B: ETag + request ID
    end
    B->>A: POST /uploads/complete (part receipts)
    A->>A: Verify owner, size/part count, session state
    A->>O: CompleteMultipartUpload
    O-->>A: Complete result
    A->>O: HeadObject and metadata verification
    A->>R: Mark uploaded, transition to scan
    A-->>B: Accepted/Processing or Completed
```

**Không tin hoàn toàn client-reported part list.** Backend nên xác minh ownership/uploadId, trạng thái session, part count/ETags (có thể `ListParts`), expected size, checksum và business policy trước Complete. Nếu CORS không expose `ETag`, browser có thể không đọc được ETag để gửi lại.

### 14.2. STS ngắn hạn so với presigned part URLs

| Tiêu chí | Scoped STS | Presigned UploadPart URL |
|---|---|---|
Client integration | Dùng Browser.js OSS SDK/multipart | Tự điều phối signed `UploadPart` URLs |
Permission | RAM role/prefix + session policy | Chỉ request đã ký/part cụ thể |
Credential trên client | Temporary AK ID/secret/token | URL có signature, cũng là bearer capability |
Expiry | STS role session expiry | Signature TTL |
Resume sau expiry | Xin STS mới | Xin signed URL mới cho missing parts |
Leak scope | Scope theo role/session | Scope theo signed method/key/uploadId/partNumber/headers |
Complexity | CORS, SDK config, auth | Ký mỗi part, request matching, Complete server-side |

**Không dùng một presigned `PutObject` URL cho một file trên 5 GB** và kỳ vọng OSS tự chia part. Nếu dùng presigned URLs cho file lớn, phải ký **các `UploadPart` operations** gắn đúng upload ID/part number; Java backend vẫn quản lý finalize/abort.

### 14.3. CORS không phải authorization

CORS quyết định trình duyệt nào được đọc response. Quyền OSS do **STS session policy, bucket policy, signed URL** và RAM quyết định. Cấm `Allow-Origin: *` + credentials không có lý do bảo mật; whitelist origins, methods, headers và **ExposeHeaders: ETag, x-oss-request-id** theo nhu cầu.

### 14.4. Session state trong RDS

```sql
-- PSEUDOSCHEMA, điều chỉnh kiểu dữ liệu/index theo RDS MySQL.
CREATE TABLE upload_session (
  id VARCHAR(64) PRIMARY KEY,
  user_id VARCHAR(64) NOT NULL,
  bucket VARCHAR(255) NOT NULL,
  object_key VARCHAR(1024) NOT NULL,
  upload_id VARCHAR(255) NOT NULL,
  expected_size BIGINT NOT NULL,
  part_size BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at TIMESTAMP NOT NULL,
  expires_at TIMESTAMP NOT NULL,
  UNIQUE KEY uq_bucket_key_upload_id (bucket, object_key, upload_id)
);
```

Không lưu **STS secret/token** trong bảng upload session. Thêm indexes theo status/expiry/owner và version/optimistic locking để tránh race giữa `complete` và `abort`. Multipart sessions có thể kết thúc ở trạng thái **COMPLETING/UNKNOWN**, nên backend cần reconciliation worker và idempotent state transitions.

### 14.5. Client progress ≠ server completion

100% bytes sent chỉ nghĩa client đã gửi toàn bộ parts. Chưa chắc `Complete` thành công, object được scan, metadata đã ghi DB, hoặc object công khai. UI nên tách:

```text
PREPARING -> UPLOADING -> VERIFYING -> PROCESSING -> READY
                                \-> FAILED / CANCELED
```

Người dùng chỉ thấy file trong danh sách tải xuống sau trạng thái `READY` nếu business yêu cầu scan/phân loại.

## 15. Resumable upload: khi file đã nằm trên disk

### 15.1. Vì sao local file dễ resume hơn network stream?

File trên ổ đĩa có **size, offset, modification time** và có thể mở lại qua `FileInputStream`/`FileChannel`. Khi một part bị lỗi, SDK chỉ cần đọc lại range đó. Với HTTP InputStream không thể quay lại vị trí cũ sau reconnect nếu phía client không hỗ trợ range/session, nên process crash có thể khiến toàn bộ stream bị mất.

Resumable upload cần duy trì ít nhất:

```text
bucket + key + uploadId
source file identity (path/size/mtime/checksum)
partSize + completed PartNumber/ETag list
checkpoint version/integrity + owner
credential source (not embedded token)
upload status and cleanup TTL
```

Checkpoint có thể nằm ở **file local** (SDK hỗ trợ) hoặc **RDS upload session** (thiết kế multi-node), nhưng phải giữ quyền đọc/ghi hẹp và kiểm consistency.

### 15.2. OSS Java SDK V1 `UploadFileRequest` có checkpoint

```java
import com.aliyun.oss.OSS;
import com.aliyun.oss.model.UploadFileRequest;

public final class ResumableFileUploadV1 {
    public static void upload(OSS oss, String bucket, String key,
                              String localPath, String checkpointPath)
                              throws Exception {
        UploadFileRequest r = new UploadFileRequest(bucket, key);
        r.setUploadFile(localPath);
        r.setPartSize(16 * 1024 * 1024L); // 16 MiB
        r.setTaskNum(4);                  // 4 concurrent part workers
        r.setEnableCheckpoint(true);
        r.setCheckpointFile(checkpointPath);
        oss.uploadFile(r);
    }
}
```

**Đây là API đúng nhánh Java SDK V1**, tham khảo tài liệu [Resumable upload Java V1](https://www.alibabacloud.com/help/en/oss/developer-reference/resumable-upload-10). Cần tạo `OSS` client đã có RAM role/STS credential provider, region/signature V4. Ví dụ `checkpointPath` phải nằm trong thư mục persistent có quyền ghi; nếu container bị thay và checkpoint nằm trên ephemeral layer, resume qua Pod restart có thể thất bại.

### 15.3. Checkpoint không phải source of truth tuyệt đối

Tài liệu OSS lưu ý checkpoint chứa checksum của checkpoint data, không được sửa tay; nếu checkpoint hỏng hoặc local file bị sửa, có thể phải upload lại. Trong hệ thống multi-node, cần đối chiếu với `ListParts` của OSS; không coi file checkpoint của một Pod là “toàn bộ lịch sử server”.

### 15.4. Chọn checkpoint storage

| Kiến trúc | Nơi lưu checkpoint | Cảnh báo |
|---|---|---|
Ứng dụng batch trên ECS | Local persistent disk/data volume | Disk có thể bị thay/không mount lại |
ACK StatefulSet/job trên PV | Persistent volume được cấp quyền | Scheduler/availability của PV |
ACK stateless Deployments | RDS metadata + OSS ListParts | Cần application-level resume logic |
Browser direct multipart | Browser IndexedDB/local state + RDS upload session | Browser storage có thể bị clear; server cần ownership |
Đường stream từ upstream | Nguồn upstream hỗ trợ offset/range **hoặc** staging durable | Không thể resume nếu input bytes không tái tạo |

### 15.5. Multi-part upload và “resume” khác nhau về cam kết

Một upload multipart dở có thể còn `UploadId` trên OSS, nhưng Java process không còn nguồn dữ liệu hoặc ETags đã ghi. Muốn phục hồi:

1. Tìm session theo owner và upload ID.
2. Đọc ETags/parts đang có bằng `ListParts`.
3. Xác định nguồn file có **size/checksum/mtime** khớp phiên cũ.
4. Upload missing/failed parts bằng **đúng bytes cho part numbers**.
5. Sắp ETags, `Complete` và verify object.

Nếu nguồn đã thay đổi, **Abort task cũ + Initiate task mới** thường an toàn hơn ghép dữ liệu từ hai phiên bản file.

## 16. Thiết kế checkpoint và resume trong RDS

### 16.1. Dữ liệu tối thiểu để resume

```sql
-- PSEUDOSCHEMA cho Java UploadSession Coordinator.
CREATE TABLE upload_part_receipt (
  session_id VARCHAR(64) NOT NULL,
  part_number INT NOT NULL,
  etag VARCHAR(255) NOT NULL,
  bytes BIGINT NOT NULL,
  verified_at TIMESTAMP NOT NULL,
  PRIMARY KEY (session_id, part_number)
);
```

Đừng lưu **file bytes** vào bảng này; part data ở OSS. Khi retry part number, upsert receipt **chỉ sau khi server trả success** hoặc sau `ListParts` verified. Có unique key theo session/part number để tránh hai workers ghi ETag trái nhau.

### 16.2. State machine tránh hai Complete đồng thời

```text
INITIATED
   -> UPLOADING
   -> READY_TO_COMPLETE
   -> COMPLETING
   -> COMPLETED
   -> SCANNING
   -> READY

Error states:
   INITIATED/UPLOADING -> CANCELED / EXPIRED
   COMPLETING -> UNKNOWN -> COMPLETED or RETRYABLE
```

Áp **optimistic concurrency/row version** hoặc transaction CAS:

```sql
-- Ví dụ chỉ worker nắm quyền mới được chuyển sang COMPLETING.
UPDATE upload_session
SET status = 'COMPLETING'
WHERE id = :id
  AND user_id = :owner
  AND status = 'READY_TO_COMPLETE';
-- Chỉ tiến hành Complete nếu affected_rows = 1.
```

Không cho user A hoàn thiện upload session của user B; đừng tin session ID đoán được thay cho authorization.

### 16.3. Reconcile sau crash/Complete timeout

Worker thực hiện:

1. Đọc các sessions `COMPLETING/UNKNOWN` quá thời gian xử lý bình thường.
2. `HeadObject` theo **bucket/key**; kiểm size, checksum/metadata/version ID nếu có.
3. Nếu object khớp session → đánh dấu `COMPLETED`, phát event exactly-once ở application layer bằng outbox/idempotency.
4. Nếu object chưa có, `ListParts` theo UploadId để xem task còn tồn tại, đồng thời tránh re-complete mù.
5. Nếu đã abort/mất uploadId → `FAILED` và thông báo retry/new session.
6. Nếu kết quả không rõ → giữ `UNKNOWN` với bounded retries/alert, **không xóa object khác cùng key**.

Đừng chỉ dựa vào object key không duy nhất; khi versioning bật, cần kiểm **version ID**, upload metadata và session identity.

## 17. Parallel upload: tăng throughput nhưng phải cân bằng

### 17.1. Parallel chỉ thích hợp khi có nguồn có thể đọc các parts độc lập

```mermaid
flowchart LR
    FILE["Seekable file/RandomAccessFile"]
    P1["Part 1"]
    P2["Part 2"]
    P3["Part 3"]
    P4["Part 4"]
    OSS["OSS UploadId"]
    FILE --> P1 --> OSS
    FILE --> P2 --> OSS
    FILE --> P3 --> OSS
    FILE --> P4 --> OSS
```

File có thể seek cho phép mỗi worker mở độc lập một byte range. Với network InputStream một chiều, muốn gửi song song thường phải **prefetch nhiều parts** rồi cấp buffers cho workers, tăng memory. Nếu CPU/GiB RAM có hạn, **sequential streaming** hoặc direct client-to-OSS có thể ổn định hơn.

### 17.2. Bộ nhớ tăng theo concurrency

```text
Workers per upload:        4
Part buffer size:          32 MiB
Concurrent uploads:        12

Worst-case buffered parts:
  4 × 32 MiB × 12 = 1,536 MiB = 1.5 GiB

Plus JVM heap/HTTP/TLS/native/other workload.
```

Con số trên là **upper-bound đơn giản** cho buffers, không bao gồm allocations từ SDK/HTTP stack. Có thể memory spike nếu scheduler cho upload requests vượt giới hạn; thực tế cần semaphores, bounded executor, queue/part budgets.

### 17.3. Lựa chọn part size và taskNum

| Workload | Part size thử nghiệm | Số workers thử nghiệm | Lưu ý |
|---|---:|---:|---|
100 MiB – 1 GiB | 8–16 MiB | 1–4 | Multipart overhead có thể đáng kể khi file gần ngưỡng nhỏ |
1–50 GiB | 16–64 MiB | 4–8 | Đo băng thông và OSS 5xx/throttling |
50 GiB – 1 TiB | 64–256 MiB | 4–16 | Kiểm part count ≤10k |
Input stream unknown size | 8–32 MiB | 1 nếu không staging | Memory ổn định, không thể seek |

Đây là **giá trị khởi điểm cho benchmark**, không phải limits/defaults chính thức. Không tăng `taskNum=100` chỉ vì muốn nhanh: có thể làm cạn ephemeral ports/HTTP connections, network bandwidth, OSS request quotas và upstream source.

### 17.4. Throughput và backpressure

```text
Upload throughput ≈ min(
  source read bandwidth,
  network uplink bandwidth,
  OSS ingress throughput,
  CPU/TLS throughput,
  client connection concurrency capacity
)
```

Nếu upstream client gửi nhanh hơn OSS, phải **đợi/buffer có giới hạn**, không để unbounded queue giữ toàn bộ upload trong heap. Reactive pipeline với WebFlux có thể giúp quản lý backpressure tốt hơn, nhưng cần chuyển DataBuffer thành **bounded replayable chunks** và release buffers đúng cách; không mặc định WebFlux làm OSS SDK blocking call thành non-blocking.

### 17.5. Java ExecutorService không phải giải pháp toàn bộ

Nếu tự parallelize:

- Dùng một pool **bounded**, không `newCachedThreadPool` vô hạn.
- Mỗi worker giữ stream/file offset độc lập, không chia một `FileInputStream` rồi `skip` cạnh tranh.
- Sau success ghi đúng `partNumber + server ETag`, Complete sort.
- Khi một part fail, cancel/await tasks trước Abort; không Complete thiếu parts.
- Phải propagate cancellation, deadline, retry budgets.

**Với local file, ưu tiên `UploadFileRequest` resumable SDK** nếu không cần custom per-part orchestration; SDK xử lý checkpoint/parallelism để giảm lỗi tự viết.

## 18. Kiểm tính toàn vẹn: ETag, Content-MD5 và CRC64

### 18.1. Không dùng final multipart ETag làm SHA/MD5 toàn file

OSS Data Verification docs nêu:

| Giá trị | Ý nghĩa | Có nên dùng làm whole-file digest? |
|---|---|---|
`UploadPart` response ETag | ETag của một part OSS nhận | Dùng để Complete phần đó |
`CompleteMultipartUpload` final ETag | Object identifier theo thuật toán của multipart | **Không coi là MD5 toàn object** |
`Content-MD5` trên `UploadPart` | Client gửi Base64 MD5 để OSS xác minh bytes part | Dùng kiểm data trong từng part |
`x-oss-hash-crc64ecma` | CRC64-ECMA object/part theo OSS | Có thể so với local CRC64 đúng thuật toán |
Application SHA-256 | Hash nội dung do application tính | Tốt cho integrity/business verification nếu lưu/đối chiếu |

Ngay cả khi ETag giống chuỗi hex 32 ký tự, **không mặc định** nó là MD5 của toàn file multipart. Trong API `CompleteMultipartUpload`, `Content-MD5` (nếu dùng) kiểm body request danh sách parts, **không** kiểm hash toàn file sau khi ghép.

### 18.2. MD5 cho từng part

Với Java SDK V1, tài liệu [MD5 verification Java multipart](https://www.alibabacloud.com/help/en/oss/how-to-implement-md5-verification-during-multipart-upload-in-oss) chỉ ra method `UploadPartRequest.setMd5Digest(...)`. Quy trình:

1. Giữ đúng bytes của part.
2. Tính MD5 rồi Base64 encode theo API.
3. Đặt `setMd5Digest` trên request (hoặc header `Content-MD5` tương ứng).
4. OSS so tính hash và có thể trả `InvalidDigest` nếu lệch.
5. Đừng ghi plaintext/chunk binary vào log khi checksum fail.

MD5 ở đây là **integrity checksum**, không phải mật mã hiện đại chống adversarial collisions. Nếu cần chống chỉnh sửa có chủ đích, dùng **SHA-256/signed manifests** hoặc signature mechanism phù hợp.

### 18.3. CRC64 trên multipart

OSS dùng **CRC-64 ECMA-182** và có thể trả `x-oss-hash-crc64ecma`. Nếu tất cả parts có CRC64, Complete có thể trả CRC64 của object toàn phần. Khi dùng SDK, kiểm option CRC64 enabled và cách SDK báo lỗi; so cùng algorithm với local CRC64. Không tự ghép CRC của parts bằng phép cộng/xor thông thường.

### 18.4. Kiểm kích thước và hash sau Complete

```text
Expected:
  sourceBytes = 6,442,450,944
  application SHA-256 = <verified-lab-digest>

After Complete:
  HeadObject Content-Length = sourceBytes
  OSS CRC64 = matched if available
  Recorded SHA-256 = matched by application-controlled check
```

Với file stream unknown size, có thể tính SHA-256 **incrementally** khi đọc lần đầu. Tuy nhiên muốn xác minh **server-side object bytes** với SHA-256, cần xem OSS object metadata/app checksum contract hoặc đọc lại data từ OSS để tính; **chỉ lưu local SHA-256** chưa tự chứng minh object remote giống hệt nếu không có integrity check hoặc fetch verification.

### 18.5. Ví dụ tính SHA-256 incremental (Java)

```java
import java.security.MessageDigest;

MessageDigest sha256 = MessageDigest.getInstance("SHA-256");

// Trong vòng đọc mỗi part, ngay sau khi đọc thành công len bytes:
sha256.update(buffer, 0, len);

// Sau khi upload/verify hoàn tất (đừng in dữ liệu nhạy cảm):
byte[] digest = sha256.digest();
String digestHex = java.util.HexFormat.of().formatHex(digest);
```

Đây là **fragment** để thêm vào uploader, không phải dự án runnable độc lập. Phải đảm bảo bytes update chỉ một lần **mỗi part nguồn**, không hash lại khi retry cùng part, và không publish digest trước khi Complete xác nhận.

## 19. Metadata, Content-Type, SSE-KMS và phân loại dữ liệu

### 19.1. Metadata nên được khai báo lúc Initiate

Ví dụ Java V1:

```java
import com.aliyun.oss.model.*;

ObjectMetadata metadata = new ObjectMetadata();
metadata.setContentType("video/mp4");
metadata.setCacheControl("private, no-store");
metadata.setContentDisposition("attachment");

InitiateMultipartUploadRequest request =
    new InitiateMultipartUploadRequest(bucket, key);
request.setObjectMetadata(metadata);
var start = oss.initiateMultipartUpload(request);
```

**Không tin hoàn toàn Content-Type từ client**, phải kiểm file magic bytes/type, extension whitelist và mục đích sử dụng. Metadata của object nên phù hợp cách client sẽ tải/hiển thị; nếu file có thể chứa HTML/script không tin cậy, đặt `Content-Disposition: attachment` và domain download phù hợp để hạn chế XSS.

### 19.2. Server-side encryption

| Phương án | Ý nghĩa | Cần kiểm |
|---|---|---|
SSE-OSS / SSE-AES256 | OSS mã hóa server-side | Bucket policy/encryption defaults, headers |
SSE-KMS | Dùng KMS-managed key | RAM KMS permission, key availability, charges |
Client-side encryption | Java mã hóa trước khi gửi | Key custody, chunking, upload/download format |
TLS | Mã hóa trên đường client ↔ OSS | Cert verification, host/SNI |

Khi khai báo encryption headers tại `InitiateMultipartUpload`, OSS dùng chính cấu hình đó cho uploaded parts/object. Không đặt KMS key chỉ trong một `UploadPart` ngẫu nhiên rồi kỳ vọng toàn object được mã hóa đúng. Check documentation/region/edition và phí KMS theo phiên bản.

### 19.3. ACL và bucket policy

Ưu tiên OSS bucket/object **Private** và RAM role hẹp. Với nội dung người dùng, backend upload vào **private/quarantine prefix** trước; sau scanning chuyển quyền truy cập bằng policy/app-level authorization. Không bật `public-read` cho toàn bucket chỉ để kiểm video từ trình duyệt. Các policy bucket-level explicit deny có thể thắng identity allow.

### 19.4. User-defined metadata không phải database schema

OSS metadata có giới hạn kích thước/tên và trả theo HEAD/GET. Không nhét PII, signed tokens, antivirus scan secrets hoặc toàn bộ business record vào `x-oss-meta-*`. Lưu ownership/quota/status trong RDS; chỉ đưa metadata cần thiết để xác minh content/version.

## 20. Overwrite, versioning và key design

### 20.1. Mặc định same-key upload có thể ghi đè

OSS docs nhấn mạnh tạo object với cùng key có thể **overwrite** object hiện có nếu không bật versioning hay guardrail. Với multipart, hai sessions cùng key có thể finish theo thứ tự khác nhau.

### 20.2. Tránh tên do người dùng nhập trực tiếp

Không viết:

```text
bucket = form.bucket
key = "../../other-user/private/data.zip"
```

OSS object key không phải filesystem path của Java, nhưng nếu backend cho người dùng tùy ý chọn key có thể **ghi đè object của tenant khác** hoặc bypass policy. Nên phát key từ server:

```text
private/uploads/{tenant-id}/{server-generated-uuid}/{safe-filename}
```

Giữ owner/key mapping trong RDS; không dựa hoàn toàn vào việc sanitize `../` rồi tin toàn bộ path.

### 20.3. `x-oss-forbid-overwrite` và versioning

- Nếu bucket **không bật versioning**, có thể dùng `x-oss-forbid-overwrite: true` theo API hỗ trợ để từ chối ghi đè; kiểm header trong `Initiate` và đặc biệt `CompleteMultipartUpload`.
- Nếu bucket **versioning enabled/suspended**, tài liệu `CompleteMultipartUpload` nêu header forbid-overwrite **không còn hiệu lực** cho trường hợp đó; một key có thể có version mới.
- Với nhiều writers/tenants, **unique server-generated keys** và kiểm ứng dụng vẫn là cách tránh collisions cơ bản.
- Một số safety headers làm giảm QPS, nhất là khi >1.000 QPS, phải xem OSS docs và tải thử.

### 20.4. Atomic visibility

Trong một upload multipart, object chưa lộ như **một object hoàn chỉnh** cho tới Complete. Tuy nhiên **atomic visibility ở OSS không đồng nghĩa atomic database transaction** với RDS status/event. Cần outbox/consistency state, và phát “file ready” sau khi verification/scanning thành công.

## 21. Kết nối Spring Boot ↔ OSS: network và timeout budgets

### 21.1. Hai trường hợp đặt timeout

```text
Mode A: Java proxy
Browser -> API Gateway/Ingress -> Spring Boot -> OSS
  Four independently configured timeouts.

Mode B: Direct OSS
Browser -> OSS (parts)
Browser -> Spring Boot (short control calls)
  API endpoints không giữ kết nối file vài giờ.
```

Nếu proxy Java bị timeout 60 giây nhưng UploadPart 128 MiB cần 90 giây trong mạng chậm, request upstream có thể chết giữa part. Cần **part size phù hợp deadline**, HTTP read/write timeouts, client retry và end-to-end upload lifetime policies.

### 21.2. Timeouts trong SDK V2

OSS Java SDK V2 hỗ trợ cấu hình builder như `connectTimeout(Duration)` và `readWriteTimeout(Duration)` theo Java SDK V2 docs. Không copy default 5/20 giây áp chung cho mọi SDK/version. Mỗi part upload có timeout riêng; tổng upload có thể kéo dài lâu hơn nhiều, nên **overall deadline** phải do upload session/application policy quản lý.

### 21.3. SDK HTTP retries và non-replayable InputStream

Không giả định SDK có thể tự retry body của `UploadPart` nếu InputStream đã bị đọc hết. Với file path/seekable source, SDK có cơ chế tạo lại stream; với raw network stream, giữ buffer part và tạo lại `ByteArrayInputStream` khi retry. Kiểm SDK release specifics và chỉ retry errors đủ an toàn.

### 21.4. Client disconnect và cancellation

Nếu client hủy lúc 70%:

- Đường proxy không nên upload vô hạn phần tiếp.
- Cần cơ chế cancel và đóng request InputStream.
- Nếu không cần resume, AbortMultipartUpload để thu hồi storage.
- Nếu giữ session để resume, persist trạng thái/quota/TTL và có cleanup worker.
- Không đổi user session thành READY khi thiếu ETags hoặc chưa Complete.

### 21.5. Proxy/Function Compute không phải nơi lý tưởng cho file rất lớn

API Gateway/Function Compute/Ingress có **body size, runtime timeout, connection lifetime** cụ thể, thay đổi theo product/edition. File lớn phải **được tách thành parts** hoặc đi trực tiếp OSS. Không tăng timeout vô hạn và heap không giới hạn rồi coi đó là giải pháp production.

## 22. Retry, idempotency và xác minh kết quả sau timeout

### 22.1. Phân loại lỗi trước khi retry

| Lỗi | Có thể retry part? | Hành động phù hợp |
|---|---|---|
`ConnectTimeout`/`ReadTimeout` tạm thời | **Có thể** | Tạo lại exact byte range, bounded retry |
OSS `5xx` tạm thời | **Có thể** | Exponential backoff + jitter, max attempts |
`SlowDown`/throttling | **Có thể** | Giảm concurrency, rate limit, backoff |
`InvalidDigest` | **Không lặp mù** | Đối chiếu bytes/MD5; sửa stream/corruption |
`InvalidPart`/`InvalidPartOrder` ở Complete | **Không lặp mù** | ListParts, sort, kiểm ETag/PartNumber |
`NoSuchUpload` | **Không** trên UploadId cũ | Reconcile Completed/Aborted/Expired rồi start mới |
`AccessDenied`/`SignatureDoesNotMatch` | **Không** cho tới khi sửa | Credential, role, bucket, endpoint, V4 |
`EntityTooLarge`/`InvalidArgument` | **Không** cho tới khi sửa | Part size/part count/file size |
`FileAlreadyExists` | **Không** ghi đè | Kiểm key/versioning/business conflict |
Client disconnect | Tùy flow | Abort hoặc giữ resumable checkpoint |
Timeout khi `Complete` | **Không vội Abort** | HeadObject/ListParts/metadata/version reconciliation |

### 22.2. Retry budget

Ví dụ chính sách:

```text
Per-part tries: <= 3
Connect timeout: bounded to network baseline
Read/write timeout: calibrated to part size and uplink
Backoff: exponential + jitter, capped
Overall upload session TTL: 24 hours (business policy example)
Max active uploads per user: 2 (business policy example)
```

Đây là **policy minh họa**, không phải defaults OSS. Quan trọng là có **giới hạn**, người dùng nhận thông tin hữu ích thay vì Java controller retry vô hạn. Trường hợp quá tải phải **giảm số concurrent parts**, không chỉ tăng thời gian chờ.

### 22.3. Complete timeout là trạng thái UNKNOWN

```mermaid
flowchart TD
    C["CompleteMultipartUpload sent"]
    R{"Response received?"}
    OK["200 + object confirmed"]
    U["Network error / timeout"]
    HEAD{"HeadObject expected size/metadata?"}
    LP{"UploadId still has parts?"}
    D["Mark COMPLETED"]
    RETRY["Reconcile and retry Complete if safe"]
    ALERT["Keep UNKNOWN, alert and investigate"]
    C --> R
    R -- "Yes" --> OK --> D
    R -- "No" --> U --> HEAD
    HEAD -- "Match" --> D
    HEAD -- "No / inconclusive" --> LP
    LP -- "Yes" --> RETRY
    LP -- "No / ambiguous" --> ALERT
```

Với **same key reused**, HeadObject match size đơn độc chưa đủ nếu file A và file B cùng size. Nên lưu **session marker/custom metadata, version ID và checksum** để xác minh đúng phiên.

### 22.4. Re-upload một PartNumber với bytes khác là nguy hiểm

Nếu uploader đọc chunk 1 rồi đọc tiếp chunk 2, mạng làm request 1 timeout, và code retry part number 1 nhưng lấy bytes hiện đang trong buffer chunk 2, OSS **ghi đè part 1 bằng chunk 2**. Complete có thể thành công kỹ thuật nhưng object bị hỏng. Dùng **immutable part data** trong thời gian retry; một số SDK tự làm nếu nguồn file có thể seek, còn raw InputStream cần tự bảo vệ.

## 23. Incomplete multipart upload: cleanup và storage cost

### 23.1. Vì sao incomplete uploads nguy hiểm?

OSS giữ uploaded parts của những tasks chưa `Complete` hoặc `Abort`; parts này **tiêu thụ dung lượng và có thể bị tính phí**. Người dùng upload 80% rồi thoát, ứng dụng crash và không cleanup có thể tạo lượng incomplete storage rất lớn.

### 23.2. Ba cơ chế quản trị

1. **Abort ngay** nếu người dùng hủy và session không cần resume.
2. **Cleanup worker** quét RDS sessions hết hạn, đánh dấu ownership/cancel và gọi Abort theo UploadId.
3. **OSS Lifecycle rule** với **AbortIncompleteMultipartUpload** sau một số ngày, làm safety net cho tasks bị mất trong DB/worker.

Đặt lifecycle **không ngắn hơn** thời gian hợp lệ mà business hứa với người dùng. Ví dụ cho resume trong 48 giờ, lifecycle abort sau **3–7 ngày** tùy vận hành; đây là đề xuất, không phải mặc định của OSS.

### 23.3. Lifecycle rule cho incomplete uploads (mô tả cấu hình)

```yaml
# Desired state PSEUDO-YAML, không phải API JSON được import trực tiếp.
bucket: commerce-lab
lifecycle:
  ruleId: cleanup-abandoned-parts
  filter:
    prefix: private/uploads/
  abortIncompleteMultipartUpload:
    daysAfterInitiation: 7
  enabled: true
```

Trong OSS Console hoặc SDK, chọn action **AbortIncompleteMultipartUpload** theo cú pháp chính thức, verify prefix/retention và test bằng upload session sandbox. Đừng đặt lifecycle expiration **DeleteObject** rồi giả định nó cũng xóa incomplete parts; hai actions khác nhau.

### 23.4. Quản lý uploadId không rõ owner

`ListMultipartUploads` có thể trả nhiều items và cần pagination theo **keyMarker/uploadIdMarker**. Cleanup phải **lọc prefix, xác minh tuổi task và owner** trước Abort. Không quét rồi abort mọi UploadId trong bucket production, vì có thể có các uploads hợp lệ đang chạy.

### 23.5. Khi lifecycle abort trong lúc client đang upload

Một client giữ UploadId quá lâu có thể thấy `NoSuchUpload` khi lifecycle xóa task. App phải nhận biết **session expired** và hướng dẫn tạo upload mới, không đưa lỗi thành 500 chung rồi retry vĩnh viễn. Policy user-facing về maximum resume window phải nhất quán với lifecycle.

## 24. Observability: phải đo cả client, Java và OSS

### 24.1. Các tín hiệu quan trọng

| Metric/SLI | Tầng | Vì sao |
|---|---|---|
`upload_sessions_started_total` | Java/RDS | Lưu lượng upload requests |
`upload_sessions_completed_total` | Java/OSS | Tỷ lệ hoàn thành |
`upload_sessions_failed_total` | Java | Theo error codes |
`upload_active_count` | Java/OSS | Load/quota |
`upload_bytes_received_total` | Java proxy | Ingress bandwidth |
`upload_bytes_sent_to_oss_total` | SDK | Egress bandwidth |
`upload_part_latency_ms` p50/p95/p99 | OSS SDK | Network/OSS performance |
`upload_part_retry_total` | SDK/app | Unstable network/rate-limit |
`upload_complete_latency_ms` | OSS | Time Complete/unknown result |
`upload_aborted_total` | OSS/worker | Abandoned tasks |
`upload_incomplete_bytes` | OSS inventory | Storage waste |
`upload_memory_rss_bytes` | ECS/ACK | OOM risk from buffers |
`upload_active_stream_count` | Spring app | Saturation |
`upload_checksum_mismatch_total` | App | Data integrity |
`oss_request_403_5xx_count` | SDK | Permission vs transient failures |
`credential_refresh_failure_total` | RAM/STS | Role/STS source problems |

Các metric names trên là **thiết kế custom**, không phải tất cả đã có sẵn trong OSS/CloudMonitor. Dùng CloudMonitor/SLS/ARMS và application instrumentation, metrics có **low-cardinality labels**; không dùng `uploadId`/object key làm metric label vô hạn.

### 24.2. Correlation bằng request ID và upload session ID

```json
{
  "event": "oss.multipart.part_uploaded",
  "timestamp": "2026-11-29T09:00:00Z",
  "service": "java-upload-api",
  "session_id": "synthetic-session-123",
  "upload_id_hash": "masked-hash",
  "part_number": 7,
  "part_bytes": 16777216,
  "oss_request_id": "synthetic-request-id",
  "elapsed_ms": 945,
  "attempt": 1
}
```

Log minh họa; **không log raw HTTP Authorization, STS secret, presigned URL query string, complete raw parts of a private file hoặc PII**. Object key có thể tiết lộ username/tenant info, nên mask/hash trong logs công khai.

### 24.3. Alerts gợi ý

| Alert | Điều kiện ví dụ | Hành động |
|---|---|---|
Complete failure spike | > 2% trong 15 phút | Kiểm ETags, network, key conflicts |
Incomplete storage tăng | Chênh lệch tăng mạnh trong 1 ngày | Cleanup/lifecycle inventory |
Part retries tăng | > 10% parts cần retry | Bandwidth/timeout/OSS throttling |
OSS `403` tăng | Vừa đổi RAM/bucket policy | Credential/role/region |
OOMKill liên tục trên ACK | Active upload memory vượt limit | Giảm concurrency/part size |
Tỷ lệ user cancel cao | User-facing bottleneck | Thử direct OSS/UX resume |
Direct upload 5xx | Network/STS/CORS/TLS | Browser logs + OSS RequestIds |

Các thresholds là **ví dụ đề xuất**, phải calibrate SLO/traffic thực tế. Nếu chỉ log % progress từ client, không phát hiện part upload đang giữ bytes hoặc Complete đang kẹt.

## 25. Chi phí multipart và tác động của việc đi qua Java

### 25.1. Các khoản cần dự toán

| Khoản | Tác động |
|---|---|
OSS storage | Object hoàn chỉnh + incomplete parts chưa cleanup |
OSS API requests | `Initiate`, `UploadPart`, `Complete`, `ListParts`, `Abort` theo pricing model |
Network Internet egress | Đặc biệt khi downloads/cross-region/public endpoint |
Cross-region transfer | Nếu client/Java/bucket khác regions |
ECS/ACK compute | Threads, memory buffers, CPU/TLS khi proxy |
Gateway/ALB/NAT/CDT | Có thể phát sinh phí nếu relay qua public/managed components |
KMS | Encryption/key operations nếu SSE-KMS |
SLS/ARMS | Access logs, tracing, retention/indexing |
Lifecycle/versioning | Existing object versions và retention |

### 25.2. Một phép tính số lượng OSS part requests

Giả sử mỗi ngày có **400 files**, trung bình **4 GiB/file**, part size **16 MiB**:

```text
Parts per file = 4 GiB / 16 MiB = 256
UploadPart per day = 400 × 256 = 102,400
Initiate per day = 400
Complete per day = 400

At least 103,200 relevant operations/day
before retries, ListParts, HeadObject, Abort.
```

**Không tự tính giá tiền** từ phép đếm này; request billing còn phụ thuộc storage class, region, API operation categories, discounts và giá hiện hành. Nhưng part size quá nhỏ sẽ nhân request counts, trong khi part size quá lớn làm retry đắt thời gian/băng thông.

### 25.3. Proxy traffic có thể gấp đôi qua Java

```text
Browser -> Java   4 GiB ingress
Java -> OSS       4 GiB egress from Java network

Java must handle two long-lived network directions.
Direct browser -> OSS removes Java data-plane hop.
```

“Gấp đôi traffic qua Java” là **lượng bytes chảy qua network stack của Java**, không đồng nghĩa một giá tiền Internet egress gấp đôi; Alibaba Cloud billing phụ thuộc topology/region/bandwidth/CDT và direction. Cần xem thực tế **VPC internal endpoint**, CDN/Internet path, NAT, load balancer, request processing và logs.

### 25.4. Chi phí retry

Nếu 10% trong 100.000 UploadPart requests/ngày cần retry một lần, số part requests tăng thêm ~10.000. Ngoài chi phí API requests, mất CPU, connection, bandwidth và kéo dài session lifetime. Đo error causes trước khi đơn giản tăng `maxRetries` lên 20.

### 25.5. Incomplete parts có thể gây hóa đơn bất ngờ

Ví dụ **1.000 abandoned uploads × 3 GiB đã nhận** là khoảng **3 TiB parts chưa complete**; dữ liệu này vẫn chiếm storage tới khi Abort/lifecycle. Đặt alerts về incomplete multipart storage và cleanup ownership.

## 26. Bảo mật upload từ client, Java đến OSS

### 26.1. Một luồng upload có ít nhất bốn biên tin cậy

| Biên | Rủi ro | Phòng vệ |
|---|---|---|
Client → UploadSession API | Fake identity, quota bypass | AuthN/AuthZ, per-user quotas, idempotency |
Client → OSS direct parts | Credential leakage, cross-tenant key | Scoped STS/presigned part URL, TTL, CORS |
Java → OSS | Long-lived AK, SSRF endpoint override | RAM role/STS dynamic provider, fixed endpoint, TLS |
OSS → Business readiness | Malware, invalid type, inconsistent metadata | Private quarantine, scan/verify before READY |

### 26.2. Không cho client tự quyết bucket, key, metadata nhạy cảm

Client chỉ gửi **filename, size, MIME hint**, backend quyết **bucket/key/prefix, max size, encryption, tags, ACL, retention** theo tenant quyền. Kiểm JSON schema, MIME sniffing/magic bytes và extension allowlist; không để những tên như `../../tenant-b/file.zip` tác động resource khác.

### 26.3. Presigned URL là bearer capability

Ai có URL đã ký có thể dùng trong TTL theo method/headers/part number được ký; đừng log hoặc gửi URL qua bên thứ ba. Signature V4 gắn method/path/query/headers, có thể fail nếu frontend thay `Content-Type` hoặc proxy đổi hostname. Không tự nối/biến đổi URL đã ký trong JavaScript khi OSS signature tính trên đường dẫn cụ thể.

### 26.4. Multipart + malware scanning

Sau khi hoàn tất object:

1. Object nằm trong private/quarantine key.
2. Worker được thông báo qua OSS EventBridge/MNS hoặc queue/event pipeline (tùy integration) để scan/validate.
3. Chạy antivirus/media analysis/type/size/hash checks.
4. Nếu pass → mark READY; nếu fail → quarantine/restrict/delete theo policy.
5. Idempotent worker tránh scan/commit hai lần làm sai RDS state.

Không set public-read **trước khi scan** file không tin cậy. Có thể dùng signed download URL sau khi đã authorize owner.

### 26.5. Không expose OSS diagnostic APIs cho tất cả users

Endpoint `listParts`, `abort`, `complete` phải có upload session ownership và state checks. Nếu để user tự gửi upload ID của người khác, họ có thể phá upload đang chạy, hoàn thành trước thời điểm scanner sẵn sàng, hoặc thao tác object key khác tenant.

## 27. Triển khai trên ECS, ACK và môi trường serverless

### 27.1. ECS service

Spring Boot uploader nên dùng **ECS instance RAM role**, OSS internal endpoint cùng region, JVM memory monitoring, disk đủ cho checkpoint nếu dùng local resumable. Nếu một ECS chạy nhiều workloads, tránh chia role quá quyền.

### 27.2. ACK Deployment

- **RRSA ServiceAccount** giới hạn OSS prefix/actions.
- `requests/limits` đủ memory cho `partSize × concurrency` và transport overhead.
- Bounded executor/semaphore; đo `OOMKilled`/GC pause.
- Graceful termination, readiness false trước khi drain in-flight uploads.
- Nếu checkpoint cần tồn tại sau Pod reschedule, dùng PV/RDS state chứ không phụ thuộc writable ephemeral layer.
- Pod service không được public open debug endpoints chứa upload IDs/tokens.

### 27.3. Function Compute hoặc API Gateway

Các managed gateway/serverless functions có **maximum request body/execution timeout** và concurrency constraints tùy edition; dùng chúng để **phát STS/signed URLs và xử lý events**, không mặc định bắt chúng relay hàng chục GiB file trong một invocation. Với nguồn backend bắt buộc stream, tách thành parts nhỏ, hoặc chuyển job sang ECS/ACK có lifecycle rõ.

### 27.4. Tranh chấp tài nguyên khi nhiều uploads

Ví dụ một ACK Pod có heap 2 GiB không nên cho 100 concurrent proxy requests với 32 MiB buffer mỗi request. Có thể thiết kế:

```text
maxConcurrentProxyUploadsPerPod = 8
partBuffer = 16 MiB
bufferBudget ≈ 8 × 16 MiB = 128 MiB
remaining memory for JVM/HTTP/SDK/other work
```

Đây là **budget thử nghiệm**, phải đo peak RSS/GC/direct memory và ingress timeouts. Khi overload, trả **429/503 với retry-after policy** phù hợp thay vì accept mọi kết nối rồi OOMKill.

## 28. Bài thực hành A – Java stream từ Spring Boot lên OSS bằng multipart

### 28.1. Mục tiêu

Trong **môi trường sandbox**:

- Một Java service nhận stream nhị phân và upload bằng **OSS Java SDK V1**.
- Không dùng `MultipartFile.getBytes()` hoặc tạo byte array bằng tổng file size.
- Tổng bytes đầu vào bị giới hạn theo quota.
- Có bằng chứng `UploadPart` và `CompleteMultipartUpload`.
- Upload thành công được xác minh `HeadObject` size và checksum phù hợp.
- Khi upload bị hủy, session không bị bỏ rơi vô thời hạn.

### 28.2. Tài nguyên chuẩn bị

| Tài nguyên | Điều kiện | Guardrail |
|---|---|---|
Alibaba Cloud account sandbox | OSS và RAM được phép | Không dùng root AK |
OSS bucket `commerce-lab` | Private, storage class Standard, region được hỗ trợ | Không gắn public-read |
ECS/ACK test hoặc laptop | Java 17+, Maven/Gradle phù hợp | Không có production credentials |
RAM role | `oss:PutObject` hẹp vào `private/uploads/*` | Các actions list/abort chỉ cho ops cần thiết |
Java uploader | SDK V1 + provider dynamic, `partSize=8 MiB` | Không hardcode AccessKey |
RDS session metadata (tuỳ chọn) | User/UploadId/ETags/state | Không lưu secrets |
Quan sát | Request IDs, part sizes/latencies, JVM RSS | Không log raw file/token |
Cleanup | Abort + lifecycle | Không xóa bucket dùng chung |

### 28.3. Bước 1 – chuẩn bị bucket và role

1. Tạo OSS bucket **Private** tại region test.
2. Tạo RAM role có policy cho `private/uploads/*` và gắn vào ECS hoặc ServiceAccount RRSA.
3. Bật TLS, cấu hình endpoint phù hợp account/region/internal network.
4. Cấu hình lifecycle **AbortIncompleteMultipartUpload** sau khoảng retention phục hồi mà lab chấp nhận.
5. Xác minh không còn `OSS_ACCESS_KEY_SECRET` cố định trong Java source/image.

### 28.4. Bước 2 – thử tệp lớn hơn buffer

Tạo một **file synthetic** trong lab, ví dụ **70 MiB** chứa dữ liệu ngẫu nhiên, không phải PII. Mục tiêu là nhiều hơn 8 MiB để tạo từ 9 parts:

```text
File size = 70 MiB
partSize = 8 MiB
partCount = ceil(70 / 8) = 9
parts 1..8 = 8 MiB each
part 9 = 6 MiB
```

Kiểm:

- Mỗi part có unique part number 1–9.
- Server ETags được lưu đúng.
- Last part là 6 MiB, không bị ghi 8 MiB với byte rác.
- `Complete` được gọi với 9 ETags đã sort.
- `HeadObject` trả đúng size ~70 MiB (73.400.320 bytes).

### 28.5. Bước 3 – kiểm stream bị ngắt

Trong môi trường lab, tạo một InputStream giả lập chỉ trả **3 MiB rồi throw IOException**. Kiểm uploader:

1. Đã init UploadId hay chưa?
2. Có gửi part nhỏ sớm hay `readNBytes` chờ đủ 8 MiB/EOF?
3. Khi IOException, task có được Abort trước Complete không?
4. Nếu Abort thất bại, có cleanup lifecycle/alert không?
5. App có trả lỗi rõ và **không mark READY** không?

Vì nguồn bị lỗi giữa chừng, **không ghép part đầu với dữ liệu lần request sau** nếu chưa có cơ chế xác minh nguồn giống hệt.

### 28.6. Bước 4 – thử vượt size quota

Giả sử business chỉ cho phép upload tối đa **64 MiB**. Thử tệp 70 MiB:

```text
Expected:
  Request rejected by backend with size/quota error
  No object marked READY
  Multipart UploadId aborted or expires under cleanup policy
  No raw request body logged
```

Đừng chỉ tin `Content-Length=64 MiB` nếu client thật đã gửi 70 MiB; giới hạn **số bytes thực đọc** trong uploader.

## 29. Bài thực hành B – Resumable file và direct multipart

### 29.1. Track B1: file đã nằm trên disk

1. Chọn file synthetic 256 MiB, băm SHA-256 trước upload.
2. Sử dụng `UploadFileRequest` SDK V1 với partSize 16 MiB, taskNum 4 và checkpoint file trên persistent path.
3. Tạm ngắt kết nối **ở môi trường lab** sau vài parts (không cố phá production network).
4. Khởi động lại job với **cùng file và checkpoint**.
5. Đo phần dữ liệu được gửi lại: chỉ missing parts, không toàn bộ file khi checkpoint còn hợp lệ.
6. Xác minh object final size/CRC hoặc SHA-256 từ downloaded verification.
7. Kiểm checkpoint được cleanup sau success, và lifecycle không abort một session hợp lệ đang resume.

### 29.2. Track B2: Browser → OSS trực tiếp

1. Spring Boot phát `POST /uploads/initiate` có auth và tạo UploadId.
2. Backend cấp **scoped STS** hoặc presigned `UploadPart` URLs với TTL ngắn.
3. Browser cắt file test thành parts 16 MiB, upload 3–4 parts concurrent.
4. Browser lưu `partNumber + ETag`; khi reload trang, gọi backend `GET /uploads/{id}/status` và server `ListParts` để reconcile.
5. Browser `POST /uploads/{id}/complete`; backend xác minh owner/policy/size, gọi Complete.
6. Verify object rồi chuyển trạng thái `READY`.
7. Kiểm client không bao giờ nhận root AccessKey, còn backend không giữ toàn file.

### 29.3. Trường hợp STS hết hạn giữa chừng

Nếu browser nhận STS với TTL 1 giờ nhưng upload 3 giờ:

- Những parts đã xác nhận vẫn thuộc UploadId và không tự biến mất chỉ vì STS hết hạn.
- Client phải **renew STS từ backend** hoặc xin lại signed URLs cho missing parts.
- Không phải InitMultipartUpload mới nếu task cũ vẫn hợp lệ và auth/session cho phép tiếp tục.
- Backend phải kiểm cùng owner/session, cập nhật audit nhưng không tái sử dụng STS đã expired.

### 29.4. Negative test matrix

| ID | Tình huống | Kỳ vọng |
|---|---|---|
N01 | File bằng 0 bytes qua multipart stream | Xử lý riêng PutObject/validation, không Complete danh sách rỗng |
N02 | File 70 MiB với buffer 8 MiB | 9 parts, last 6 MiB |
N03 | File > 5 GB qua PutObject | Trả lỗi đúng, chuyển multipart |
N04 | PartNumber 0 hoặc 10.001 | Bị từ chối |
N05 | Cùng PartNumber nhưng bytes khác | Phát hiện mismatch/checksum, không Complete sai |
N06 | Part không cuối <100 KB | Complete thất bại theo OSS |
N07 | Trộn ETag của UploadId khác | `InvalidPart` |
N08 | Part list không sort | `InvalidPartOrder` hoặc lỗi tương ứng |
N09 | STS hết hạn giữa upload | Cấp lại auth, giữ đúng UploadId |
N10 | Role thiếu PutObject | `AccessDenied`, không retry vô hạn |
N11 | Browser sai CORS origin | Browser bị chặn, policy vẫn hẹp |
N12 | Source file đổi giữa resume | Checkpoint invalid, không ghép dữ liệu hai phiên |
N13 | Abort trước Complete | Multipart task không còn upload parts |
N14 | Complete response mất nhưng object có | Reconcile, không abort/xóa object đã hoàn tất |
N15 | Người dùng A dùng session ID của B | API deny, không leak/upload/delete |
N16 | Client ngắt giữa HTTP stream | Java đóng tài nguyên/abort hoặc giữ resumable hợp lệ |
N17 | 100 uploads đồng thời nhưng quota 8/pod | Backpressure/429 hoặc bounded queue; không OOM |
N18 | Server-side SSE-KMS thiếu KMS permission | Error có phân loại, không bỏ encryption |
N19 | Trùng object key và forbid overwrite | Từ chối hoặc versioning xử lý đúng |
N20 | Nhiều incomplete tasks cũ | Lifecycle/cleanup worker giải phóng storage |
N21 | HTTP timeout qua API Gateway | Không tự coi OSS upload/Complete đã fail |
N22 | File scan phát hiện nội dung độc hại | Không chuyển READY/public |
N23 | 403 từ OSS do endpoint/role sai | Ghi RequestId, sửa đúng network/IAM |
N24 | Multi-part final ETag khác MD5 toàn file | Dùng CRC64/SHA-256 check thay vì coi là corruption |

### 29.5. Mẫu báo cáo lab

```text
LAB: OSS Java Large File Upload
Date / Owner:
Region / Bucket / StorageClass:
Java runtime:
OSS Java SDK generation (V1 or V2) and pinned artifact:
RAM role / STS provider type (no secrets):
Source (file/inputstream/browser direct):
Expected byte size:
Part size / Expected part count / Actual part count:
Concurrent workers / Peak RSS:
Endpoint type (public/private/CNAME) and TLS:
Initiate RequestId / UploadId masked:
ETags captured and sorted:
UploadPart retries and p95/p99:
Complete result / HeadObject size:
CRC64/SHA-256 verification:
Unknown complete outcome handling:
Abort/resume test:
Lifecycle cleanup configuration:
Security/CORS/object ACL:
Billing/requests estimate:
Cleanup confirmation:
GO / NO-GO:
```

### 29.6. Tiêu chí đánh giá

Bài thực hành được coi là đạt khi học viên chứng minh **không load toàn file vào heap**, dùng đúng multipart limits, không lẫn SDK V1/V2, kiểm **PartNumber + ETag + Complete/HeadObject**, có policy STS/role hẹp, **resume hoặc cleanup** sau lỗi và không để file nguy hiểm được public. Nếu chỉ hiển thị progress 100% từ browser mà chưa Complete/verify, **chưa đạt**.

## 30. Runbook chẩn đoán lỗi OSS multipart trên Java

### 30.1. Bảng lỗi → tầng nguyên nhân

| Triệu chứng | Nguồn nghi ngờ | Cách kiểm |
|---|---|---|
`OutOfMemoryError` | `MultipartFile.getBytes()` hoặc part × concurrency | Heap dump có kiểm soát, RSS, allocations |
`EntityTooLarge` | PutObject > 5 GB, part quá lớn | File size/API type, part config |
`InvalidArgument` | PartNumber, partSize, signature header | Request validation |
`InvalidPart` | ETag không khớp/part không có | `ListParts`, uploadId, exact ETags |
`InvalidPartOrder` | Complete list không theo số tăng | Sort ascending |
`NoSuchUpload` | UploadId đã abort/complete/lifecycle cleanup | HeadObject + ListParts reconciliation |
`InvalidDigest` | Content-MD5 khác bytes thực | Compute hash đúng bytes, replay part |
`AccessDenied` | Role/bucket policy/session/KMS | Effective permissions, request ID |
`SignatureDoesNotMatch` | Region/V4/Host/CNAME/headers/clock | Region, time sync, SDK signing |
`ConnectionTimeout` | OSS network/private endpoint/DNS | VPC routes/SG/TLS |
`ReadTimeout` | Network congestion/part too large/slow upstream | PartSize, p99, timeouts |
`SlowDown`/429 | QPS/rate/parallel overload | Reduce concurrency/backoff |
403 browser only | CORS hoặc STS/presigned expiry | Browser devtools + OSS error |
Complete timeout | OSS có thể tiếp tục | HeadObject, ListParts, session state |
File sai thứ tự sau Complete | Reused mutable buffer/wrong partNumber | Check per-part offsets/checksums |
ETag final không bằng local MD5 | **Bình thường với multipart** | CRC64/SHA-256 thay thế |
Tệp hoàn chỉnh nhưng UI không thấy | RDS state/scan event failed | Reconcile outbox/worker |
Chi phí storage tăng bất thường | Incomplete parts không cleanup | OSS inventory, lifecycle rules |
Pod OOMKilled khi burst | Proxy uploads memory multiplication | Part buffer × concurrent count |
Only files >5 GB fail | Simple upload đang được dùng | Choose multipart |
403 sau KMS enable | KMS key/policy không đúng | SSE-KMS configuration |
Timeout proxy nhưng OSS có object | Gateway request deadline/Complete unknown | Reconcile, không upload lại mù |

### 30.2. Cây điều tra nhanh

```mermaid
flowchart TD
    START["Upload failed"]
    AUTH{"Credential/authorization OK?"}
    NET{"Network, endpoint, TLS OK?"}
    LIMIT{"Size, part count, part bytes valid?"}
    PART{"PartNumber/ETags match ListParts?"}
    COMPLETE{"Complete confirmed?"}
    HEAD{"HeadObject expected object?"}
    DONE["Mark verified/ready after scan"]
    START --> AUTH
    AUTH -- "No" --> A["RAM/STS/bucket/KMS/region"]
    AUTH -- "Yes" --> NET
    NET -- "No" --> B["VPC/DNS/TLS/presigned signature"]
    NET -- "Yes" --> LIMIT
    LIMIT -- "No" --> C["Fix part sizing and quota"]
    LIMIT -- "Yes" --> PART
    PART -- "No" --> D["Retry missing parts from immutable bytes"]
    PART -- "Yes" --> COMPLETE
    COMPLETE -- "No/Unknown" --> HEAD
    COMPLETE -- "Yes" --> DONE
    HEAD -- "Match" --> DONE
    HEAD -- "No/Unknown" --> E["ListParts/reconcile; bounded retry"]
```

### 30.3. Khi file 50 GiB fail tại 10.001 part

Nguyên nhân: `partSize` quá nhỏ. Tính `ceil(50 GiB / 10.000)` ≈ **5,12 MiB**, nên phải chọn một part size lớn hơn (ví dụ 16 MiB) để an toàn. Nếu đã Initiate và gửi dữ liệu với boundaries cũ, không tùy tiện thay part size giữa phiên resume; tạo session mới hoặc có migration plan.

### 30.4. Khi UploadPart 200 nhưng Complete báo InvalidPart

1. Kiểm bucket/key/uploadId đúng cùng task.
2. `ListParts` và so sánh ETag/PartNumber server.
3. Kiểm JSON/XML/SDK builder có ETag nguyên gốc, không strip quotes sai.
4. Sort PartNumber tăng dần, không dùng thứ tự Futures hoàn thành.
5. Kiểm partNumber trùng có bị retry bằng bytes khác không.
6. Không làm tròn/ép int phần size lớn gây sai offset.

### 30.5. Khi Java app chạy trên ACK nhưng lỗi OSS qua internal endpoint

Kiểm bucket region, Pod/ECS VPC routes, DNS, network policy, NAT/OSS endpoint support, TLS CNAME/Signature V4 và OSS RAM/STS. Một Pod không kết nối DNS internal khác với 403 permission; không tăng `oss:*` để chữa network timeout.

### 30.6. Khi một HTTP upload mất kết nối sau 70%

Xác định **source type**:

- Nếu browser direct: hỏi session status, ListParts, re-authorize missing parts.
- Nếu local file resumable: dùng checkpoint + same file identity.
- Nếu proxy raw stream one-shot: không thể resume giữa byte stream trừ khi client có protocol offset; Abort cũ nếu không cần giữ.
- Nếu Complete đang tiến hành: reconcile trước khi reupload.

### 30.7. Khi nhiều người gửi ảnh/video giống key

Không ghép tệp của hai users bằng một UploadId. Backend cấp UUID/key riêng cho mỗi upload; kiểm principal và quota. Nếu business cần “cùng tên file” trong UI, lưu display name trong RDS, không dùng tên đó làm globally unique OSS key.

## 31. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“Streaming nghĩa là file tự chia thành parts.” | Streaming là cách đọc bytes; multipart là giao thức khác. |
“Multipart tự có resume ngay cả khi Java không lưu UploadId.” | Phải giữ task state/chunk source/ETags. |
“Resumable chỉ là gọi UploadPart nhiều lần.” | Cần durable checkpoint và kiểm source identity. |
“PutObject qua InputStream upload được tệp 50 GB.” | Simple upload tối đa 5 GB. |
“Multipart tối đa 5 GB vì mỗi part <=5 GB.” | Mỗi part ≤5 GB, cả object khoảng 48,8 TB. |
“PartNumber có thể tăng vô hạn nếu file lớn.” | Chỉ 1–10.000. |
“Mỗi part có thể 1 KB nếu dùng nhiều parts.” | Part không cuối tối thiểu 100 KB. |
“Parts phải được upload theo thứ tự.” | Có thể parallel/out of order; Complete list phải sort. |
“Part numbers phải luôn liên tiếp.” | Complete chấp nhận gap có quy tắc; app lab nên dùng 1..N. |
“Re-upload cùng PartNumber sẽ tạo bản sao.” | Nó ghi đè part cũ trong UploadId. |
“Mất ETag có thể tự tính từ filename.” | Phải lấy server response/ListParts; không bịa. |
“Final ETag của multipart chính là MD5 toàn file.” | Không. |
“Content-MD5 của Complete xác minh whole object.” | Nó kiểm request body của Complete, không whole object. |
“CRC64 có thể ghép bằng cộng CRC của parts.” | Cần thuật toán combine/SDK chính xác. |
“Java InputStream.available() là độ dài tệp.” | Không đáng tin làm file length. |
“InputStream.read(buffer) luôn fill buffer.” | Có thể trả ít hơn dù chưa EOF. |
“Để buffer 8 MiB luôn dùng đúng 8 MiB ở part cuối.” | Phải `setPartSize(actualBytesRead)`. |
“Đọc lại network stream sau lỗi dễ như FileInputStream.” | Stream không seek; cần giữ part buffer hoặc protocol resume. |
“Dùng byte[] size bằng Content-Length là tiết kiệm.” | Dễ OOM với file lớn/đồng thời. |
“MultipartFile luôn chỉ nằm trong RAM.” | Resolver có thể spool disk; `getBytes()` vẫn nguy hiểm. |
“Đặt spring.servlet.multipart.max-file-size sẽ chặn mọi raw octet-stream.” | Chỉ multipart/form-data; raw stream cần quota riêng. |
“WebFlux auto làm OSS SDK blocking thành non-blocking.” | Cần xử lý blocking/buffers/backpressure đúng. |
“Gọi Java OpenAPI generated SDK tương đương OSS Java SDK V2.” | Artifacts/interfaces khác nhau. |
“OSS Java V1 UploadPartRequest tương thích V2 builder.” | Không hoán đổi. |
“STS token tĩnh trong service tự refresh vì OSS SDK hỗ trợ credential provider.” | Cần dynamic provider/role source thực. |
“Có presigned PutObject URL thì upload file >5 GB tự chia parts.” | Cần UploadPart presigned operations riêng. |
“CORS đủ để bảo vệ OSS khi upload trực tiếp.” | Cần IAM/presigned authorization. |
“API Gateway proxy luôn rẻ và ổn định hơn direct upload.” | Có thêm hops/body/timeout/memory/cost. |
“Upload bytes 100% nghĩa object đã sẵn sàng.” | Còn Complete/verify/scan/DB state. |
“Hoàn thành một UploadId sẽ hủy các UploadIds khác cùng key.” | Sessions độc lập; overwrite/version behavior riêng. |
“Complete timeout nghĩa OSS chưa tạo object.” | OSS có thể tiếp tục xử lý. |
“Timeout Complete thì Abort ngay để cleanup.” | Có thể sai nếu object đã hoàn tất; reconcile trước. |
“Xóa RDS upload session xóa luôn uploaded parts.” | Cần OSS Abort/lifecycle. |
“Lifecycle DeleteObject sẽ dọn incomplete parts.” | Cần AbortIncompleteMultipartUpload action. |
“Storage chỉ tính phí sau Complete.” | Incomplete parts cũng chiếm storage và có thể tính phí. |
“Dùng key do browser nhập là cách tránh trùng file.” | Rủi ro overwrite/cross-tenant; backend phát key. |
“Bật versioning rồi forbid overwrite vẫn chặn tất cả.” | Header không có hiệu lực trong một số trạng thái versioning. |
“Private OSS endpoint mặc định không cần TLS.” | Network isolation không thay mã hóa vận chuyển. |
“SSE-KMS chỉ là một UploadPart header tùy chọn.” | Cấu hình encryption tại Initiate/metadata theo contract. |
“Tăng workers luôn tăng throughput.” | Có thể nghẽn băng thông, QPS và memory. |
“8 MiB buffer cho 1000 uploads dùng 8 MiB heap.” | ~8 GiB riêng buffers nếu concurrent. |
“Có checksum local SHA-256 nghĩa server đã được xác minh.” | Cần đối chiếu remote CRC/content/verified readback. |
“Object nhận về chưa scan có thể public ngay vì OSS lưu an toàn.” | OSS lưu bytes, không tự đảm bảo nội dung vô hại. |
“Retry 403 mãi sẽ hết lỗi.” | IAM/Signature errors cần sửa config/policy. |
“Một UploadId là bằng chứng người dùng có quyền.” | Backend vẫn phải xác minh owner và session state. |
“Bỏ checkpoint làm upload khỏi resume nhưng không ảnh hưởng chi phí.” | Có thể tạo abandoned parts và upload lại toàn file. |

## 32. Câu hỏi ôn tập

1. Vì sao `MultipartFile.getBytes()` nguy hiểm khi nhận file lớn?
2. Phân biệt InputStream streaming, simple upload và multipart upload.
3. Multipart khác resumable upload ở đâu?
4. Những trường hợp nào nên ưu tiên browser upload trực tiếp OSS?
5. PutObject/simple upload tối đa bao nhiêu GB theo tài liệu OSS 2026?
6. Multipart object tối đa khoảng bao nhiêu TB?
7. Một multipart upload có tối đa bao nhiêu part numbers?
8. Part tối thiểu bao nhiêu KB? Part cuối có ngoại lệ nào?
9. Vì sao parts có thể được upload out of order mà Complete vẫn đúng?
10. Tại sao Complete list cần PartNumber tăng dần?
11. Điều gì xảy ra khi upload lại cùng PartNumber trong một UploadId?
12. UploadId là gì, do ai cấp và khi nào không còn hợp lệ?
13. ETag của UploadPart có vai trò gì trong Complete?
14. Có thể dùng final ETag của multipart làm MD5 toàn file không? Vì sao?
15. Content-MD5 trên UploadPart khác Content-MD5 trên Complete ở đâu?
16. CRC64-ECMA giúp xác minh điều gì và khi nào server trả checksum toàn object?
17. Tại sao không nên dùng `InputStream.available()` làm Content-Length?
18. `readNBytes` khác `read` trong việc tạo part đầy đủ thế nào?
19. Vì sao cần dùng `actualBytesRead` cho part cuối?
20. Nếu buffer 8 MiB và file 70 MiB, có bao nhiêu parts? Part cuối bao nhiêu?
21. Nếu file 1 TiB, chọn part size 8 MiB có phù hợp giới hạn 10.000 không?
22. Cho công thức tính part count từ file bytes và part bytes.
23. Vì sao part size quá nhỏ làm tăng requests/chi phí?
24. Vì sao part size quá lớn khiến retries tốn nhiều thời gian?
25. Giải thích quan hệ `concurrent uploads × workers × part buffers` đối với memory.
26. Trong Java V1, những methods nào dùng để Initiate/UploadPart/Complete?
27. Java V2 dùng `BinaryData.fromStream`/`BoundedInputStream` để làm gì?
28. Vì sao không copy `UploadPartRequest` V1 vào `OSSClient` V2?
29. `OSSClient` nên được lifecycle quản lý thế nào trong Spring Boot?
30. Vì sao OpenAPI Java SDK V2 không phải OSS Java SDK V2?
31. Dynamic credential provider từ ECS/RRSA khác một STS token cố định ở điểm nào?
32. RAM policy cho PutObject trong prefix nên giới hạn gì?
33. Tại sao nên cấp RAM role cho ECS/ACK thay vì root AccessKey?
34. Browser nhận presigned URLs cần bảo vệ những tham số và thời hạn nào?
35. Vì sao một presigned PutObject URL không giải quyết multipart >5 GB?
36. Vì sao CORS không thay được bucket policy/STS?
37. Upload session RDS cần lưu những trường nào, và không nên lưu trường bí mật nào?
38. Vì sao callback hoàn tất upload của client chưa đủ để mark READY?
39. Khi nào phải dùng AV scanning/quarantine trước khi cho user tải file?
40. Khi client disconnect giữa stream, khi nào Abort và khi nào giữ checkpoint?
41. Khi CompleteMultipartUpload timeout, vì sao không Abort ngay?
42. HeadObject cần kiểm những thuộc tính nào để xác nhận đúng object?
43. Nếu object key bị reuse, vì sao chỉ so Content-Length có thể sai?
44. Nếu ListParts có ETag khác app database, hướng xử lý là gì?
45. Nếu file source đổi sau khi checkpoint được tạo, có nên resume không?
46. Trong SDK V1, `UploadFileRequest` dùng những setters nào cho checkpoint?
47. Tại sao checkpoint nằm trên Pod ephemeral storage không phù hợp để resume qua reschedule?
48. Làm sao xử lý hai workers cùng gọi Complete trên một UploadId?
49. Những nguyên nhân nào gây `InvalidPart`/`InvalidPartOrder`?
50. Khi OSS trả `NoSuchUpload`, cần phân biệt các trạng thái nào?
51. Nếu một part bị timeout, làm sao retry đúng bytes trên InputStream một chiều?
52. Kể ba trường hợp nên retry và ba trường hợp phải sửa lỗi trước, không retry.
53. Vì sao lifecycle `AbortIncompleteMultipartUpload` cần retention phù hợp với SLA resume?
54. Incomplete parts ảnh hưởng storage billing thế nào?
55. Tại sao dùng OSS internal endpoint không đồng nghĩa không cần HTTPS?
56. Chính sách custom domain OSS với user mới ở Chinese mainland ảnh hưởng endpoint nào?
57. Kể các chỉ số cần monitor để phát hiện OSS throttling, Java OOM và upload abandoned.
58. Vì sao kiến trúc Java proxy có thể tiêu tốn tài nguyên nhiều hơn direct-to-OSS?
59. Hãy thiết kế negative tests kiểm ownership, STS expiry, CORS, checksum và Complete timeout.
60. Viết checklist Go/No-Go cho một hệ thống upload video 20 GiB: chọn kiến trúc, part size, auth, encryption, checksum, resume, cleanup, quota, observability và rollback.

## 33. Tài liệu tham khảo chính thức

Nguồn chủ yếu là **Alibaba Cloud OSS Documentation Center**, đối chiếu **29/11/2026**. Các trang Java V1 và V2 có class names khác nhau; khi nâng version, cần xem artifact release và API docs đúng nhánh.

### OSS multipart/upload limits và REST API

- [Object Storage Service — Multipart upload (12/10/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/multipart-upload)
- [Object Storage Service — Methods for uploading objects (10/10/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/upload-objects-to-oss/)
- [Object Storage Service — Limits and performance metrics (2026)](https://www.alibabacloud.com/help/en/oss/user-guide/limits)
- [OSS REST API — InitiateMultipartUpload](https://www.alibabacloud.com/help/en/oss/developer-reference/initiatemultipartupload)
- [OSS REST API — UploadPart](https://www.alibabacloud.com/help/en/oss/developer-reference/uploadpart)
- [OSS REST API — CompleteMultipartUpload (10/10/2026)](https://www.alibabacloud.com/help/en/oss/developer-reference/completemultipartupload)
- [OSS REST API — AbortMultipartUpload](https://www.alibabacloud.com/help/en/oss/developer-reference/abortmultipartupload)
- [OSS REST API — ListParts](https://www.alibabacloud.com/help/en/oss/developer-reference/listparts)
- [OSS — Troubleshoot InvalidPart](https://www.alibabacloud.com/help/en/oss/oss-reports-an-invalidpart-error-when-using-the-multipart-upload-method-to-upload-files)

### OSS Java SDK V1/V2 và stream

- [OSS Java SDK V1 — Multipart upload (21/09/2026)](https://www.alibabacloud.com/help/en/oss/developer-reference/java-multipart-upload)
- [OSS Java SDK V1 — Stream multipart sample (09/10/2026)](https://www.alibabacloud.com/help/en/oss/sample-code-for-implementing-multipart-upload-for-dataflow-sdk)
- [OSS Java SDK V1 — Resumable upload/checkpoint (21/09/2026)](https://www.alibabacloud.com/help/en/oss/developer-reference/resumable-upload-10)
- [OSS — Resumable upload overview (24/09/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/resumable-upload)
- [OSS Java SDK V1 — Upload method overview](https://www.alibabacloud.com/help/en/oss/developer-reference/overview-13/)
- [OSS Java SDK V1 — Installation and client setup](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/)
- [OSS Java SDK V2 — Installation, authentication, client configuration](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/)
- [OSS SDK Quick Start — Java V2 examples](https://www.alibabacloud.com/help/en/oss/user-guide/oss-sdk-quick-start)
- [OSS Java SDK V1 — MD5 verification for multipart parts](https://www.alibabacloud.com/help/en/oss/how-to-implement-md5-verification-during-multipart-upload-in-oss)
- [OSS Java SDK V1 — Preventing same-key overwrite](https://www.alibabacloud.com/help/en/oss/developer-reference/prevent-objects-from-being-overwritten-by-objects-that-have-the-same-names-3)

### Security, integrity và operation

- [OSS — Data consistency verification: ETag, MD5, CRC64 (02/06/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/)
- [OSS — Verify transmission by CRC-64 (08/06/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64)
- [OSS — Storage fees and incomplete multipart parts](https://www.alibabacloud.com/help/en/oss/storage-fees)
- [OSS — Lifecycle rules](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle)
- [OSS — Access OSS by using endpoints and bucket domains](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-via-bucket-domain-name)
- [OSS — Access with STS temporary credentials](https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss)
- [Alibaba Cloud SDK — Manage credentials for Java](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials)
- [Alibaba Cloud — RAM Policy and least privilege for OSS](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/)
- [Alibaba Cloud — OSS ossutil CLI](https://www.alibabacloud.com/help/en/oss/developer-reference/ossutil-overview)

### Spring Boot, Java streams và ứng dụng bảo mật

- [Spring Boot — Servlet multipart file upload](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Framework — Multipart requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/multipart-forms.html)
- [Java SE 17 — InputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html)
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html)
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP — Unrestricted File Upload](https://owasp.org/www-community/vulnerabilities/Unrestricted_File_Upload)

### Ghi chú khi đọc các ví dụ chính thức

1. Một số ví dụ OSS Java V1/V2 sử dụng **AccessKey lấy từ environment** hoặc **StaticCredentialsProvider** để đơn giản hóa sample. Production ECS/ACK nên dùng **workload RAM role + STS dynamic provider**, không copy permanent AK.
2. Tài liệu SDK V2 có ví dụ part size **100 KB** để minh họa giới hạn; với file nhiều GiB, nên chọn part size phù hợp giới hạn 10k và benchmark thực tế.
3. Một số ví dụ mở FileInputStream cho từng part và gọi `skip(offset)` một lần; Java `skip` có thể skip ít hơn yêu cầu. Với Java 17, `skipNBytes(offset)` hoặc FileChannel seek an toàn hơn.
4. OSS Java SDK V1 `UploadFileRequest.setEnableCheckpoint(true)` thích hợp với **local file**; không tự biến raw network InputStream thành resumable upload.
5. Presigned PutObject và form upload có giới hạn riêng; **không** dùng một URL `PutObject` cho object 20 GiB rồi tin SDK tự động multipart.
6. Trang OSS hướng dẫn custom CNAME cho **người dùng mới ở China mainland** từ 20/03/2025; cần xem tác động theo region/account/data API thay vì áp vào mọi endpoint quốc tế.

**Kết luận:** Upload tệp lớn lên Alibaba Cloud OSS trong Java là bài toán **dòng dữ liệu, giao thức có trạng thái, bộ nhớ, quyền truy cập và khôi phục lỗi**, chứ không chỉ gọi một SDK method. **Streaming** giúp giới hạn lượng dữ liệu trong JVM; **multipart** giúp chia tệp thành parts có thể retry; **resumable upload** đòi checkpoint và nguồn có thể đọc lại. Với ứng dụng Spring Boot trên ECS/ACK, hãy ưu tiên **RAM role/STS**, TLS, bucket Private, `PartNumber/ETag` chính xác, checksum CRC64/SHA-256, kiểm `Complete` và dọn incomplete parts bằng Abort/lifecycle. Với nguồn từ browser/mobile, thường nên để **client upload trực tiếp tới OSS** bằng scoped STS hoặc presigned part URLs, còn Java quản lý session/authorization/finalization. Một file chỉ được công nhận hoàn tất khi **OSS object đúng bytes, business metadata nhất quán, quyền truy cập đúng và toàn bộ failure paths có runbook**.
