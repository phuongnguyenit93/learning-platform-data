# Xây dịch vụ quản lý tệp bằng OSS và URL có thời hạn trên Alibaba Cloud

## 1. Bài toán capstone và sản phẩm cần xây

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách thiết kế và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container, serverless, giám sát, bảo mật và chi phí. Bài thuộc chương **Dự án thực hành tổng hợp** này kết hợp các kiến thức đó để xây dựng **dịch vụ quản lý tệp bằng Object Storage Service (OSS) và URL có thời hạn**.

Một ứng dụng thương mại điện tử cần cho khách hàng, nhân viên upload ảnh, hóa đơn và hợp đồng; xem danh sách tệp, tải về và xóa tệp thuộc quyền sở hữu của họ. Các tệp phải private, không cấp AccessKey dài hạn cho trình duyệt, không đẩy mọi byte qua API Spring Boot, có quy trình kiểm tra dữ liệu trước khi công bố.

**Yêu cầu chức năng:**

1. Người dùng đăng nhập và chỉ thao tác với tệp thuộc tenant/owner hoặc ACL được cấp.
2. Frontend xin một **presigned PUT URL** ngắn hạn từ backend Spring Boot.
3. Frontend dùng HTTP PUT gửi file bytes trực tiếp tới **OSS staging**.
4. Backend kiểm tra object tồn tại, kích thước, định dạng và trạng thái quét nội dung.
5. Tệp hợp lệ được chuyển sang vùng **OSS final private**, metadata chuyển READY.
6. Frontend xin **presigned GET URL** ngắn hạn để tải file có quyền truy cập.
7. Hỗ trợ xem danh sách, trạng thái xử lý, xóa logic và cleanup vật lý theo retention.
8. Có logging, metrics, cảnh báo, dự toán chi phí và test cho lỗi/khai thác thường gặp.

**Phạm vi:** sử dụng Java/Spring Boot, một metadata database (RDS MySQL/PostgreSQL), OSS trong một region và những file nhỏ, ví dụ tối đa **20 MiB do ứng dụng quy định**. Không dùng dữ liệu thật nhạy cảm trong lab. Tệp lớn cần multipart/STS như phần mở rộng.

### 1.1. Bộ sản phẩm bàn giao

| Hạng mục | Kết quả |
| --- | --- |
| File API | Upload intent, complete, list, detail, download URL, delete |
| OSS | Bucket private, Signature V4, staging/final |
| Database | Metadata, owner, tenant, state machine và lifecycle |
| Auth | Xác thực và kiểm tra quyền trước mỗi URL |
| Validator | HEAD size, content validation, malware scan/quarantine |
| Operations | Audit, metrics, alerts, cleanup, runbook |
| Tests | Unit, integration, expiry, replay, cross-tenant, failure cases |
| Delivery | IaC, CI/CD, hướng dẫn vận hành, cost estimate và rubric |

## 2. Vì sao dùng URL có thời hạn?

### 2.1. Hai cách upload

~~~text
Cách 1: Browser --file bytes--> Spring Boot --file bytes--> OSS
Cách 2: Browser --xin PUT URL--> Spring Boot
        Browser <--URL ngắn hạn-- Spring Boot
        Browser ------raw bytes------> OSS
        Browser --complete/verify--> Spring Boot --HEAD--> OSS
~~~

Cách 1 khiến JVM chịu streaming, bộ nhớ, temporary storage, request body size và băng thông. Cách 2 để backend chỉ quyết định **quyền, key, trạng thái**; file bytes trực tiếp tới OSS. Với download cũng tương tự: backend cấp URL GET, dữ liệu không cần chạy qua app server.

### 2.2. Presigned URL là một capability tạm thời

Một presigned URL chứa chữ ký gắn với HTTP method, bucket, object key, thời hạn và các thành phần request được ký. Người giữ URL có thể thực hiện thao tác tương ứng trước khi hết hạn mà không biết AccessKey Secret.

Điều quan trọng:

- **PUT và GET khác nhau**; ký PUT không mặc định cho phép GET.
- URL **không mặc định dùng một lần**. Presigned PUT có thể được dùng lại và ghi đè staging object trong cửa sổ hợp lệ.
- URL là **bearer capability**: ai có URL có thể sử dụng, nên không ghi nguyên URL vào logs, analytics hoặc chat.
- Đổi metadata READY thành DELETED không tự khiến mọi URL GET đã cấp lập tức vô hiệu; cần TTL ngắn và chính sách thu hồi theo object/key/credential.
- Nếu ký bằng **STS credentials**, hiệu lực thực tế không vượt thời hạn phiên STS, dù trường expiry của URL dài hơn.
- Tính chữ ký URL có thể thực hiện cục bộ; khi request PUT/GET thật, OSS kiểm tra quyền RAM của principal dùng ký.

Tài liệu OSS năm 2026 mô tả **Signature V4**, URL do OSS SDK ký tối đa **7 ngày**. Trong lab dùng **PUT 5 phút**, **GET 60 giây** như chính sách minh họa. TTL ngắn giảm thiểu rủi ro rò rỉ nhưng không thay thế authorization.

### 2.3. Chọn phương thức ủy quyền upload

| Phương thức | Client làm gì? | Phù hợp |
| --- | --- | --- |
| **Presigned PUT** | HTTP PUT với raw bytes | Tệp đơn giản, nhỏ |
| **POST Policy/Form** | HTTP POST form theo policy ký | Muốn ràng buộc điều kiện như độ dài ngay tại OSS |
| **STS temporary credentials** | Client OSS SDK ký request | Multipart/resumable upload, file lớn |
| Upload qua backend | Multipart tới Spring Boot | Cần xử lý nội dung hoàn toàn trên server |

**Presigned PUT không dùng FormData.** Với upload trình duyệt, phải gửi raw File/Blob trong body PUT. Presigned PUT không bảo đảm chặn mọi byte vượt quota tại bước ký; cần kiểm tra actual size sau upload và cô lập staging. Nếu bắt buộc ràng buộc **content-length-range** trước khi nhận file, cân nhắc POST Policy.

## 3. Kiến trúc tổng thể

### 3.1. Các thành phần và luồng

- **Frontend**: authenticated web/mobile client, gọi File API, upload/download trực tiếp OSS.
- **Spring Boot File API**: kiểm tra user, tenant, ACL, quota; cấp presigned URLs; quản lý metadata.
- **RDS database**: lưu file record, owner, object key, status, timestamps và audit reference.
- **OSS staging**: vùng private chỉ nhận file chờ duyệt.
- **Validation worker**: xác minh HEAD, loại tệp, malware, checksum nếu yêu cầu; chuyển sang final.
- **OSS final**: vùng private chứa object đã kiểm duyệt, cấp GET theo quyền.
- **RAM/STS/KMS**: quyền OSS, danh tính ngắn hạn, mã hóa.
- **CloudMonitor/SLS/ARMS** hoặc công cụ tương đương: giám sát và xử lý sự cố.

~~~mermaid
flowchart TB
    U["Browser / Mobile"] -->|"Auth token"| API["Spring Boot File API"]
    API -->|"Metadata"| DB["RDS"]
    API -->|"Sign PUT / GET"| Sign["OSS V4 signer"]
    API -->|"PUT URL"| U
    U -->|"PUT raw bytes"| ST["Private staging OSS"]
    U -->|"POST complete"| API
    API -->|"Validation job"| W["Worker"]
    W -->|"HEAD + scan"| ST
    W -->|"Copy verified object"| F["Private final OSS"]
    W -->|"READY / QUARANTINED"| DB
    API -->|"GET URL for READY"| U
    U -->|"GET file bytes"| F
    API -.-> OBS["Metrics / logs / audit"]
    W -.-> OBS
~~~

### 3.2. Ranh giới tin cậy

| Dữ liệu | Có tin trực tiếp? | Quy tắc |
| --- | --- | --- |
| Filename client gửi | Không | Chỉ lưu để hiển thị sau sanitize |
| Declared MIME, size | Không | Chặn sớm, nhưng vẫn xác minh actual |
| Object key do backend tạo | Có trong phạm vi ứng dụng | Không dùng key do client chọn |
| Signed URL | Bí mật tạm thời | Không log/cache/share |
| HEAD metadata OSS | Có cho sự tồn tại/size/headers | Không chứng minh nội dung sạch |
| ETag | Không phải SHA-256 phổ quát | Không dựa vào ETag để xác nhận mọi kiểu upload |
| User tenant/owner từ token | Theo kết quả xác thực server | Luôn áp dụng authz trong DB query |
| Malware scan result | Theo scanner đã cấu hình | READY chỉ sau khi chính sách đạt |

OSS lưu nội dung, còn **metadata database là nguồn sự thật** về quyền truy cập và trạng thái xử lý. Không sử dụng object listing làm ACL. Browser chỉ được nhận **fileId và URL**, không có quyền chọn bucket/final object key tùy ý.

### 3.3. Một bucket hay hai bucket?

Trong lab có thể dùng hai bucket private cùng region:

~~~text
shop-staging-private/
    staging/<tenant-uuid>/<upload-session-uuid>

shop-final-private/
    objects/<tenant-uuid>/<file-uuid>/<revision-uuid>
~~~

Hai bucket giúp dễ tách IAM, cleanup và mã hóa; một bucket với hai prefix cũng có thể phù hợp lab nếu policy được cấu hình cẩn thận. **Không đưa filename, email, số điện thoại hoặc thông tin cá nhân vào object key**. Region của bucket đích phải tương thích với thao tác copy được dùng.

## 4. Cấu hình OSS và RAM trước khi viết code

### 4.1. Cấu hình bucket

1. Chọn region phù hợp latency, data residency, các dịch vụ phụ trợ và chi phí.
2. Tạo bucket với **private ACL** và chặn public access theo khả năng hiện hành.
3. Bật HTTPS; chọn server-side encryption hoặc KMS theo yêu cầu bảo mật.
4. Cấu hình CORS đúng origin, HTTP methods và headers thực tế của browser.
5. Cấu hình lifecycle cho staging dở, incomplete multipart và deleted records theo retention.
6. Xem tác động của versioning, noncurrent objects, delete markers và chi phí.
7. Bật metrics/access logs/audit theo quyền và chính sách được phê duyệt.
8. Không bật public-read để giải quyết lỗi CORS hoặc AccessDenied.

### 4.2. RAM least privilege

Phân vai rõ:

| Vai trò | Phạm vi tối thiểu |
| --- | --- |
| API signer upload | oss:PutObject trên staging keys |
| Validation worker | Đọc/HEAD staging, copy/ghi final, dọn staging theo workflow |
| API signer download | oss:GetObject chỉ trên final keys |
| Auditor | Quyền đọc cấu hình/log, không có quyền xóa |
| Lifecycle operator | Xóa theo retention và scope được duyệt |

Ví dụ policy **cấu trúc minh họa** cho signer upload; phải kiểm tra cú pháp ARN và action theo tài liệu OSS/RAM trước khi cấp quyền:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": ["acs:oss:*:*:shop-staging-private/staging/*"]
    }
  ]
}
~~~

Không cấp **oss:* trên mọi bucket**. Trên ECS ưu tiên RAM role của instance; trên ACK dùng workload identity/RAM role OIDC khi được hỗ trợ. Với tệp nhạy cảm, API/worker có thể cần identity riêng. Không hardcode root AccessKey hoặc đặt credentials trong frontend.

### 4.3. CORS cho browser

| Trường | Ví dụ |
| --- | --- |
| Origin | https://app.example.com |
| Allowed Methods | PUT, GET, HEAD khi thực sự cần |
| Allowed Headers | Content-Type và các x-oss-* hoặc Content-MD5 nếu sử dụng |
| Expose Headers | ETag, x-oss-request-id |
| Max-age | 600 giây |

Browser thường gửi preflight **OPTIONS** khi PUT cross-origin. OSS phải có CORS rule phù hợp. **CORS không phải authentication**: script ngoài browser vẫn sử dụng được URL ký sẵn nếu nó còn hiệu lực.

### 4.4. Region và endpoint

Backend trên ECS/ACK trong cùng region có thể dùng endpoint private để thao tác OSS theo thiết kế. **URL ký sẵn trả cho browser** phải chứa endpoint mà browser thực sự truy cập được. Nếu ký URL theo private endpoint chỉ reachable trong VPC rồi gửi cho người dùng Internet, request có thể timeout. Signature V4 phải dùng đúng **region ID của bucket**; không đoán hostname bằng cách ghép chuỗi tùy tiện.

## 5. Thiết kế metadata và state machine

### 5.1. FileRecord

| Field | Mục đích |
| --- | --- |
| id | UUID public, không phải OSS key |
| tenant_id, owner_id | Ranh giới quyền |
| original_filename | Tên hiển thị được chuẩn hóa |
| declared_content_type | MIME do client báo |
| detected_content_type | MIME xác minh khi scan |
| expected_size_bytes | Declared size và quota reservation |
| actual_size_bytes | Kích thước từ OSS HEAD |
| staging_key, final_key | Key do backend sinh và quản lý |
| upload_session_id | Xác định một phiên upload |
| intent_expires_at | Hạn URL cấp cho client |
| checksum_sha256 | Hash được xác thực nếu yêu cầu |
| status | UPLOADING, PROCESSING, READY, QUARANTINED, FAILED, DELETED |
| version | Optimistic locking/concurrency |
| created_at, updated_at, deleted_at | Audit/lifecycle |

### 5.2. SQL schema minh họa (PostgreSQL)

~~~sql
CREATE TABLE file_records (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    upload_session_id UUID NOT NULL UNIQUE,
    original_filename VARCHAR(255) NOT NULL,
    declared_content_type VARCHAR(128),
    detected_content_type VARCHAR(128),
    expected_size_bytes BIGINT NOT NULL,
    actual_size_bytes BIGINT,
    staging_key VARCHAR(800) NOT NULL UNIQUE,
    final_key VARCHAR(800) UNIQUE,
    checksum_sha256 CHAR(64),
    status VARCHAR(24) NOT NULL,
    intent_expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT size_allowed CHECK (
      expected_size_bytes > 0 AND expected_size_bytes <= 20971520
    ),
    CONSTRAINT file_status_allowed CHECK (
      status IN ('UPLOADING', 'PROCESSING', 'READY',
                 'QUARANTINED', 'FAILED', 'DELETED')
    )
);
CREATE INDEX idx_file_owner
  ON file_records(tenant_id, owner_id, created_at DESC);
CREATE INDEX idx_file_cleanup
  ON file_records(status, intent_expires_at);
~~~

SQL cần migration, kiểu dữ liệu và constraints phù hợp database thực tế. Với RDS MySQL cần đổi cú pháp UUID/TIMESTAMPTZ. Mọi query phải có tenant/owner predicate hoặc ACL được phê duyệt, không chỉ dựa trên UUID khó đoán.

### 5.3. Vòng đời file

~~~mermaid
stateDiagram-v2
    [*] --> UPLOADING: create intent
    UPLOADING --> PROCESSING: complete + HEAD exists
    UPLOADING --> FAILED: expire / reject
    PROCESSING --> READY: scan and promote verified object
    PROCESSING --> QUARANTINED: unsafe content
    PROCESSING --> FAILED: unrecoverable error
    READY --> DELETED: soft delete
    FAILED --> [*]: retention cleanup
    QUARANTINED --> [*]: controlled cleanup
    DELETED --> [*]: retention cleanup
~~~

Không phát URL GET cho UPLOADING, PROCESSING, QUARANTINED hoặc DELETED. Với lỗi worker tạm thời, giữ trạng thái PROCESSING có retry hữu hạn và audit; không đánh dấu FAILED khi chưa phân loại.

### 5.4. Các race conditions cần giải quyết

- Complete hai lần: chỉ một worker được claim bằng version/CAS.
- Retry create-intent: dùng idempotency key để không sinh nhiều object vô ích.
- PUT URL được dùng lại trước expiry: chỉ ảnh hưởng staging, không làm thay final.
- DELETE trong lúc PROCESSING: worker kiểm tra state trước khi chuyển READY.
- OSS copy thành công nhưng DB commit thất bại: reconciliation nhận diện orphan.
- UPLOADING không bao giờ complete: cleanup sau expiry + grace period.
- Cấp GET đồng thời với DELETE: phải hiểu URL đã cấp có thể còn hiệu lực.

**OSS và RDS không cùng một ACID transaction**, nên cần state machine, idempotency, outbox/job, cleanup và kiểm thử recovery.

## 6. REST API contract

### 6.1. Endpoints

| Method | Endpoint | Chức năng |
| --- | --- | --- |
| POST | /api/v1/files/upload-intents | Kiểm tra auth/quota, cấp PUT URL |
| POST | /api/v1/files/{id}/complete | Xác nhận object, bắt đầu scan |
| GET | /api/v1/files | Danh sách metadata theo tenant/owner |
| GET | /api/v1/files/{id} | Trạng thái và metadata |
| POST | /api/v1/files/{id}/download-url | Cấp GET URL sau authz |
| DELETE | /api/v1/files/{id} | Soft-delete và lịch cleanup |
| GET | /api/v1/files/{id}/status | Poll khi validate async |

### 6.2. Khởi tạo upload intent

~~~http
POST /api/v1/files/upload-intents HTTP/1.1
Authorization: Bearer <user-token>
Content-Type: application/json
Idempotency-Key: <logical-upload-id>

{
  "filename": "invoice-2026.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 1048576
}
~~~

Server xác thực user, lấy tenant/owner **từ principal đã xác thực**, kiểm tra size/type/quota, sinh fileId + sessionId + staging key, lưu trạng thái UPLOADING, rồi ký URL.

~~~json
{
  "fileId": "f5c77e04-76de-4338-8e7f-59465b6c2e36",
  "status": "UPLOADING",
  "upload": {
    "method": "PUT",
    "url": "<PRESIGNED_PUT_URL>",
    "expiresAt": "2026-11-29T08:05:00Z",
    "headers": {}
  }
}
~~~

URL phải được coi là bí mật tạm thời và response có **Cache-Control: no-store**. Nếu có signed headers như Content-Type/Content-MD5, API phải trả rõ chúng và client dùng đúng giá trị, không tự thay.

### 6.3. Frontend upload raw bytes

~~~javascript
async function uploadRaw(file, uploadInfo) {
  const response = await fetch(uploadInfo.url, {
    method: "PUT",
    headers: uploadInfo.headers,
    body: file
  });
  if (!response.ok) {
    throw new Error("OSS upload failed: " + response.status);
  }
}
~~~

Không dùng FormData. Browser có thể tự gửi một số headers tùy kiểu File/Blob; cấu hình CORS và signed headers phải nhất quán. PUT thành công mới là bước lưu staging; chưa được xem là file READY.

### 6.4. Complete và status

~~~http
POST /api/v1/files/f5c77e04-76de-4338-8e7f-59465b6c2e36/complete
Authorization: Bearer <user-token>
Content-Type: application/json

{ "uploadSessionId": "<session-uuid>" }
~~~

Backend kiểm tra quyền, session, status và HEAD staging object. Nếu hợp lệ trả **202 Accepted**:

~~~json
{
  "fileId": "f5c77e04-76de-4338-8e7f-59465b6c2e36",
  "status": "PROCESSING",
  "statusUrl": "/api/v1/files/f5c77e04-76de-4338-8e7f-59465b6c2e36/status"
}
~~~

Client poll GET status với khoảng chờ vừa phải, không gọi liên tục mỗi vài mili giây. Complete lặp với cùng session nên trả trạng thái hiện có theo idempotency, không phát nhiều worker jobs.

### 6.5. Cấp GET URL

~~~http
POST /api/v1/files/f5c77e04-76de-4338-8e7f-59465b6c2e36/download-url
Authorization: Bearer <user-token>
~~~

~~~json
{
  "method": "GET",
  "url": "<PRESIGNED_GET_URL>",
  "expiresAt": "2026-11-29T08:01:00Z"
}
~~~

Backend chỉ cấp URL cho READY và có quyền. Với file có nguy cơ XSS, sử dụng **Content-Disposition: attachment** khi phù hợp; cách override response headers phải được **ký cùng request** theo SDK/OSS, không tự ghép query sau khi ký. Filename phải sanitize để tránh header injection.

### 6.6. Error responses

| Tình huống | Mã HTTP File API gợi ý | Hành động |
| --- | --- | --- |
| Không có authentication | 401 | Không cấp URL |
| Không có quyền | 403/404 theo chính sách | Không tiết lộ file tenant khác |
| Declared size vượt policy | 413/422 | Từ chối trước khi ký |
| MIME/extension không cho phép | 422 | Kiểm tra actual content sau upload |
| Intent created | 201 | Trả URL và expiry |
| Complete accepted | 202 | Trả PROCESSING |
| State conflict | 409 | Ví dụ DELETED hoặc session sai |
| Rate limit API | 429 | Retry theo chính sách |
| OSS/DB temporary error | 503/500 | Correlation ID, không lộ signed URL |

Các mã là **thiết kế API của bài**, không phải mã OSS cố định cho mọi operation.

## 7. Java OSS SDK: ký PUT/GET URL bằng Signature V4

### 7.1. Chọn đúng họ SDK

Bài thực hành dùng **OSS SDK for Java V1** có namespace **com.aliyun.oss**, theo ví dụ presigned V4 chính thức. Nó khác **Alibaba Cloud OpenAPI Java SDK V2** dùng Tea/Darabonba cho ECS/RDS. Không trộn hai API và giả định các class có cùng tên.

Theo tài liệu OSS, Java SDK V1 phiên bản **3.15.0 trở lên** hỗ trợ Signature V4; dùng phiên bản đã kiểm thử với JDK và dependencies của dự án. Mẫu Maven sau yêu cầu thay placeholder bằng phiên bản thật, không dùng LATEST trong production:

~~~xml
<dependency>
  <groupId>com.aliyun.oss</groupId>
  <artifactId>aliyun-sdk-oss</artifactId>
  <version>PIN_A_TESTED_VERSION_HERE</version>
</dependency>
~~~

### 7.2. Khởi tạo client với V4 và region

~~~java
import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;

public final class OssClientFactory {
    private OssClientFactory() {}

    public static OSS createForLab(
            String endpoint, String region) {
        ClientBuilderConfiguration options =
                new ClientBuilderConfiguration();
        options.setSignatureVersion(SignVersion.V4);

        return OSSClientBuilder.create()
                .endpoint(endpoint)
                .region(region)
                .clientConfiguration(options)
                .credentialsProvider(
                    CredentialsProviderFactory
                        .newEnvironmentVariableCredentialsProvider())
                .build();
    }
}
~~~

Đoạn này minh họa **EnvironmentVariableCredentialsProvider** cho lab được bảo vệ. Với production, sử dụng provider dựa trên ECS/ACK RAM role/STS có **refresh credentials** đúng, không nhúng AccessKey vào source, Docker image hay frontend. Dùng OSS client như singleton có vòng đời rõ và gọi **shutdown()** khi ứng dụng đóng để giải phóng tài nguyên HTTP.

Ví dụ endpoint/region chỉ dùng minh họa:

~~~text
endpoint = https://oss-cn-hangzhou.aliyuncs.com
region   = cn-hangzhou
bucket   = <your-private-bucket>
~~~

Đối với Signature V4, region phải khớp bucket thật. Nếu ký URL dùng endpoint nội VPC mà client là browser ở Internet, browser có thể không thể kết nối; phải dùng hostname phù hợp đường mạng của nơi **sử dụng** signed URL.

### 7.3. Dịch vụ ký URL

~~~java
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import com.aliyun.oss.model.ObjectMetadata;
import java.net.URL;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;

public final class OssUrlService {
    private final OSS oss;
    private final String stagingBucket;
    private final String finalBucket;

    public OssUrlService(
            OSS oss, String stagingBucket, String finalBucket) {
        this.oss = Objects.requireNonNull(oss);
        this.stagingBucket = Objects.requireNonNull(stagingBucket);
        this.finalBucket = Objects.requireNonNull(finalBucket);
    }

    public URL presignPut(String serverOwnedStagingKey) {
        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                    stagingBucket, serverOwnedStagingKey, HttpMethod.PUT);
        request.setExpiration(Date.from(
                Instant.now().plus(Duration.ofMinutes(5))));
        return oss.generatePresignedUrl(request);
    }

    public URL presignGet(String serverOwnedFinalKey) {
        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                    finalBucket, serverOwnedFinalKey, HttpMethod.GET);
        request.setExpiration(Date.from(
                Instant.now().plus(Duration.ofSeconds(60))));
        return oss.generatePresignedUrl(request);
    }

    public ObjectMetadata headStaging(String key) {
        return oss.getObjectMetadata(stagingBucket, key);
    }
}
~~~

**Quan trọng:** key phải được lấy từ metadata do backend sinh sau kiểm tra authorization, không từ request client. Code là lõi ký URL; trong hệ thống hoàn chỉnh cần bổ sung xử lý exception, retry chính sách, logs đã redact và quyền RAM phù hợp. Ký URL không cần object đã tồn tại và không tự xác nhận người ký có quyền thật; request khi dùng URL vẫn do OSS kiểm tra.

### 7.4. Sinh object key mới

~~~java
import java.util.UUID;

public final class FileKeys {
    private FileKeys() {}

    public static String staging(UUID tenantId, UUID sessionId) {
        return "staging/" + tenantId + "/" + sessionId;
    }

    public static String finalKey(UUID tenantId, UUID fileId) {
        return "objects/" + tenantId + "/" + fileId
                + "/" + UUID.randomUUID();
    }
}
~~~

UUID không thay authentication/authorization. Nó chỉ giảm nguy cơ đoán và collision. Object key không chứa tên tài liệu gốc hay thông tin cá nhân.

### 7.5. Khi cần ký headers

Nếu muốn ràng buộc Content-Type, Content-MD5 hoặc các x-oss-meta headers theo cách SDK hỗ trợ:

1. Thêm các headers đó vào yêu cầu được ký.
2. Trả chính xác key/value trong upload-intent response.
3. Browser gửi **đúng** headers, method PUT và URL nguyên vẹn.
4. OSS CORS cho phép các headers này.
5. Backend vẫn kiểm tra nội dung tệp và checksum bằng nguồn đáng tin.

Trong code mẫu đơn giản chưa ký headers bổ sung. **Không ghép query tùy ý hoặc sửa hostname** trên URL đã ký vì có thể tạo SignatureDoesNotMatch. Content-Type được ký chỉ chứng minh header khớp chữ ký, không chứng minh MIME nội dung là an toàn.

## 8. Xác minh object và vùng promotion an toàn

### 8.1. HEAD sau upload

Backend nhận POST complete không có nghĩa object đã đến OSS. Phải kiểm tra:

~~~java
import com.aliyun.oss.model.ObjectMetadata;

public void validateSize(
        OssUrlService ossUrls, String serverOwnedKey,
        long expectedSizeBytes) {
    ObjectMetadata metadata = ossUrls.headStaging(serverOwnedKey);
    long actual = metadata.getContentLength();
    long max = 20L * 1024 * 1024;
    if (actual <= 0 || actual > max
            || actual != expectedSizeBytes) {
        throw new IllegalStateException(
                "Uploaded object size violates policy");
    }
}
~~~

HEAD chứng minh object hiện hữu và cho phép đọc metadata tại thời điểm kiểm tra; **không chứng minh bytes sạch**. Filename và MIME do người dùng gửi có thể giả. Thực hiện content sniffing/magic bytes, kiểm tra tập định dạng cho phép, malware scanning trong worker cô lập, giới hạn CPU, memory và timeout. Không lấy **ETag** làm SHA-256 nội dung trong mọi trường hợp multipart hoặc encryption; nếu cần integrity hash, tính/xác minh từ nội dung đáng tin.

### 8.2. Tại sao staging và final phải khác nhau?

Một presigned PUT URL có thể được dùng lại trước expiry; nếu backend scan staging rồi cấp GET cùng staging key, attacker có thể ghi đè nội dung sau scan bằng URL cũ.

Luồng tốt hơn:

1. URL PUT chỉ dùng **staging key**.
2. Khi complete, backend chuyển record sang PROCESSING bằng optimistic lock.
3. Worker lấy một **phiên bản object ổn định**, kiểm tra size, định dạng và malware.
4. Chuyển đúng bytes/version đã duyệt sang **final key mới**; client không có quyền PUT final.
5. HEAD final, xác minh nội dung/hash theo yêu cầu, rồi commit trạng thái READY.
6. Chỉ file READY được phép có URL GET tới final key.
7. Cleanup staging theo grace period/retention.

**Race condition quan trọng:** staging vẫn có thể bị ghi đè giữa lúc scan và copy. Cần cơ chế **version ID, conditional copy/read hoặc khóa phiên upload** theo API/SDK OSS thực tế để bảo đảm copy đúng dữ liệu đã scan. Một phương án lab đơn giản có thể chờ URL PUT hết hạn trước khi promotion, nhưng vẫn phải xác minh bytes/version; việc đợi hết hạn không thay thế bảo mật ứng dụng và xử lý thao tác đang truyền dở.

### 8.3. Worker pseudocode

~~~text
claim(fileId, expected=PROCESSING, versionCheck=true)
validateOwnerAndSessionMetadata()
source = HEAD(stagingBucket, stagingKey)
assertSizePolicy(source)
sourceVersion = identifyStableVersionIfSupported()

scanExactVersion(sourceVersion)
if scanRejected:
    setStatus(QUARANTINED)
    neverIssueGetUrl()
    return

finalKey = newUniqueFinalKey()
copyVerifiedObjectToFinal(sourceVersion, finalKey)
HEAD(finalBucket, finalKey)
verifyFinalMetadataAndContentIntegrity()

transaction:
    ensureStillPROCESSING()
    save(finalKey, actualSize, detectedMime)
    changeStatus(READY)

scheduleStagingCleanup()
~~~

**CopyObject** thông thường có giới hạn đối tượng và hỗ trợ copy trong cùng region; với tệp lớn hoặc khác region cần API multipart/copy/replication phù hợp. OSS và RDS không cùng một ACID transaction; nếu copy thành công nhưng DB commit thất bại, phải có reconciliation.

### 8.4. Bảng lỗi một phần

| Sự cố | Rủi ro | Biện pháp |
| --- | --- | --- |
| PUT thành công, client không gọi complete | Staging mồ côi | Lifecycle cleanup |
| Complete gọi hai lần | Double worker | CAS và idempotency |
| Worker chết sau scan | PROCESSING kẹt | Resume/retry cùng phiên bản |
| Copy final xong, DB update lỗi | Final orphan | Reconciliation, không xóa mù |
| READY nhưng final object thiếu | Download 404 | Alert, khóa GET, phục hồi |
| DELETE cùng lúc processing | Worker đưa file lên READY lại | State/version check |
| PUT URL dùng lại | Staging bị thay | Không cho thay final; kiểm tra version |

## 9. Spring Boot service layer và phân quyền

### 9.1. Phân chia trách nhiệm

~~~text
controller/    FileController
service/       FileService, OssUrlService
worker/        FileValidationWorker
repository/    FileRecordRepository
domain/        FileRecord, FileStatus, UploadSession
security/      CurrentUser, TenantAuthorizer
jobs/          StagingCleanup, MetadataReconciler
config/        OssConfiguration
~~~

Controller parse DTO/auth và gọi service; không tự ký URL từ object key do client gửi. DTO/domain và persistence cần do người học hiện thực theo contract:

~~~java
public interface FileService {
    UploadIntentResponse createUploadIntent(
            AuthenticatedUser user,
            UploadIntentRequest request,
            String idempotencyKey);

    FileStatusResponse completeUpload(
            AuthenticatedUser user,
            java.util.UUID fileId,
            java.util.UUID sessionId);

    DownloadUrlResponse issueDownloadUrl(
            AuthenticatedUser user,
            java.util.UUID fileId);

    void deleteFile(
            AuthenticatedUser user, java.util.UUID fileId);
}
~~~

Các kiểu DTO trong interface là **hợp đồng minh họa**, không phải library đã tồn tại; cần tạo classes và triển khai. Nên tách DTO, domain, repository, application service và OSS integration adapter.

### 9.2. Tạo upload intent

1. Lấy authenticated tenantId và ownerId **từ token/session đã được server xác thực**.
2. Kiểm tra loại tệp, size, số upload đang chờ, quota bytes/user/tenant và rate limit.
3. Sinh fileId, sessionId, staging key mới; không cho client chọn bucket/key.
4. Lưu UPLOADING, expiresAt và reserved bytes trong database transaction.
5. Ký PUT URL, trả expiresAt, signedHeaders, response no-store.
6. Nếu ký lỗi hoặc client bỏ dở, retry idempotent và cleanup sau expiry.

### 9.3. Complete, download, delete

**Complete:** query theo fileId+tenant/owner, kiểm tra session, state, HEAD staging size, chuyển PROCESSING bằng CAS rồi queue validation. Trả HTTP 202 khi xử lý bất đồng bộ; complete lặp chỉ trả state hiện có.

**Download:** query theo tenant/owner/ACL, chỉ cho READY, ký GET final key tối đa 60 giây theo chính sách bài. Response no-store, audit DOWNLOAD_URL_ISSUED; không cấp quyền cho file chưa scan hoặc DELETED.

**Delete:** soft delete trong DB và schedule xóa object theo retention. Signed GET URL đã cấp vẫn có thể hoạt động cho đến hết hạn; nếu cần thu hồi ngay, cân nhắc thay object/key/policy/credential theo rủi ro. Xóa DB không đồng nghĩa xóa noncurrent OSS versions hoặc backups.

### 9.4. Chống IDOR

~~~sql
SELECT id, final_key, status
FROM file_records
WHERE id = :file_id
  AND tenant_id = :current_tenant
  AND owner_id = :current_owner
  AND status = 'READY'
  AND deleted_at IS NULL;
~~~

Nếu có chia sẻ file trong tenant, thiết kế ACL và business rule được audit. **UUID khó đoán không thay việc kiểm tra quyền**. Không chỉ tra record theo fileId.

## 10. Bảo mật nội dung và signed URL

### 10.1. Nguy cơ

- MIME giả, file HTML/JS hoặc PDF/ZIP độc hại, zip bombs.
- Filename có CRLF, ký tự điều khiển, path traversal.
- Staging bị thay nội dung sau khi scan bằng PUT URL còn hạn.
- Tenant B đoán/thay fileId để truy cập tenant A.
- Signed URL lọt vào access logs, monitoring, referrer hoặc ticket.
- Tạo upload intents số lượng lớn làm tăng phí/đầy staging.
- Client tự khai kích thước/hash nhỏ hơn thực tế.

### 10.2. Biện pháp

- Bucket private, HTTPS, mã hóa và RAM least privilege.
- Object key UUID do server sinh; không chứa PII hoặc filename.
- Authz mỗi request, cấp GET chỉ cho READY.
- Kiểm tra actual size và format, malware scan trong worker cách ly.
- Tách staging/final, chỉ copy phiên bản đã được quét.
- TTL ngắn, redaction signed URL, Cache-Control: no-store.
- Với tệp không hoàn toàn đáng tin, cân nhắc **Content-Disposition: attachment** và domain tải tách biệt.
- Rate limit, quota, cleanup/retention, audit và giám sát cost.

### 10.3. Khi URL đã cấp bị lộ

Signed URL là bearer capability, không mặc định có API revoke một chữ ký riêng. Nếu phát hiện rò:

1. Xác định method, scope và expiry.
2. Kiểm tra OSS access logs/audit và tác động.
3. Thu hồi quyền qua object/key/policy/credential khi phù hợp, tính cả URL khác đang dùng.
4. Xem xét đổi final object key để làm mất hiệu lực đường truy cập cũ, nhưng vẫn phải tuân thủ retention.
5. Sửa nguồn lộ trong log, referrer, dashboard và ticket.

Không in đầy đủ signed query string trong exception hoặc HTTP debug trace của môi trường production.

## 11. Troubleshooting CORS và chữ ký

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| CORS preflight bị chặn | Origin/method/headers không khớp | Sửa bucket CORS, không public bucket |
| SignatureDoesNotMatch | HTTP method, headers, host hoặc URL query thay đổi | So request ký và request thật |
| AccessDenied | RAM principal thiếu oss:PutObject/GetObject | Kiểm tra IAM và bucket policy |
| URL expired | Hết thời hạn V4 hoặc STS | Kiểm tra expiresAt/UTC/session |
| NoSuchKey | PUT chưa hoàn thành, key sai hoặc bị dọn | HEAD staging/final |
| Browser gửi FormData | Không phù hợp raw presigned PUT | body = File/Blob |
| Browser không tới VPC endpoint | Endpoint chỉ reachable từ private network | Dùng endpoint cho client phù hợp |
| HEAD size mismatch | Client khai sai hoặc staging bị ghi đè | Từ chối, scan lại đúng phiên bản |
| GET 404 dù metadata READY | Final object thiếu | Incident + reconciliation |
| Complete trả 409 | Upload session hoặc state không đúng | Kiểm tra idempotency/version |

**CORS không phải quyền truy cập:** cho phép JavaScript ở origin hợp lệ đọc response, nhưng không cấp oss:GetObject/PutObject. Đừng “sửa” lỗi CORS bằng public-read. Nếu HTTP method hoặc signed header không khớp, tăng URL expiry cũng không giải quyết.

### 11.1. Response filename và preview

Nếu muốn browser tải file thay vì preview nội dung có thể chạy script, cấu hình **Content-Disposition: attachment** theo chức năng OSS và ký các response overrides phù hợp. Không append query thủ công sau khi ký. Chuẩn hóa tên filename để không chứa CRLF hoặc ký tự gây header injection.

## 12. Tệp lớn, multipart và STS

### 12.1. Lab đặt giới hạn 20 MiB

Giới hạn này giúp đơn giản hóa quét nội dung và test. Nó **không phải giới hạn của OSS**: tài liệu OSS cho biết PutObject đơn lẻ có giới hạn khoảng **5 GiB**, còn multipart/resumable xử lý object lớn hơn trong phạm vi sản phẩm hỗ trợ.

### 12.2. Nếu yêu cầu multipart

1. InitiateMultipartUpload nhận uploadId.
2. Dùng STS credentials giới hạn action/prefix/expiry hoặc presigned từng part theo API được hỗ trợ.
3. Upload parts song song với retries/concurrency/bandwidth giới hạn.
4. Lưu part numbers/ETags, hoàn tất upload, HEAD lại object và kiểm tra hash.
5. Abort incomplete multipart uploads, cleanup sau thời hạn.
6. Chỉ chuyển READY sau cùng một quy trình content validation/scanning/promotion.

ETag của multipart không là checksum SHA-256 phổ quát. Không dùng một PUT URL đơn giản rồi giả định browser có chức năng resumable. Với nhu cầu ràng buộc size **trước upload**, cân nhắc POST Policy có content-length-range; sau đó vẫn xác minh nội dung.

## 13. Quan sát, cảnh báo và vận hành

### 13.1. Metric đề xuất

| Metric nội bộ | Vai trò |
| --- | --- |
| file_upload_intents_total | Số PUT URLs đã cấp |
| file_upload_completed_total | Số complete hợp lệ |
| file_validation_failed_total | Số lần kiểm tra/scan thất bại |
| file_ready_total | Số tệp đạt READY |
| file_processing_duration_seconds | Từ complete tới READY |
| file_signed_urls_issued_total | Số GET/PUT capabilities đã phát |
| file_staging_age_seconds | Tuổi object/upload sessions chờ dọn |
| oss_head_errors_total | Lỗi kiểm tra metadata |
| oss_signature_errors_total | Lỗi chữ ký/endpoint/headers |
| stored_bytes_by_tenant | Dung lượng sử dụng theo tenant |
| orphan_objects_total | Object không có record hợp lệ |

Tên ở trên là **metric nội bộ do ứng dụng tạo**, không mặc định xuất hiện trong OSS/CloudMonitor. Khi dùng Prometheus tránh đặt signed URL, object key, fileId hoặc requestId làm label gây high cardinality và lộ dữ liệu.

### 13.2. Audit log

Ví dụ log đã lược bớt dữ liệu:

~~~json
{
  "event": "DOWNLOAD_URL_ISSUED",
  "fileId": "<redacted-file-id>",
  "tenantRef": "<redacted>",
  "actorRef": "<internal-reference>",
  "timestampUtc": "2026-11-29T08:00:00Z",
  "result": "allowed",
  "requestId": "<correlation-id>"
}
~~~

Không log URL có query signature, AccessKey, security token, filename nhạy cảm hoặc nội dung file. **OSS access logging, ActionTrail, audit app, SLS và ARMS** có chức năng và phạm vi khác nhau; cấu hình theo quyền, retention và chính sách của môi trường.

### 13.3. Cảnh báo có hành động

| Tín hiệu | Mức độ tùy SLO | Điều tra |
| --- | --- | --- |
| PROCESSING backlog tăng | Warning/critical | Worker, scanner, queue |
| Staging quá hạn không dọn được | Warning | Cleanup job/lifecycle |
| SignatureDoesNotMatch tăng | Warning | Signed headers, host, region |
| AccessDenied đồng loạt | Critical | RAM role/STS refresh |
| OSS egress/request cost tăng mạnh | FinOps alert | Lượt tải, truy cập bất thường |
| READY nhưng final object thiếu | Data incident | Tạm khóa GET, reconcile |
| QUARANTINED tăng bất thường | Security alert | Nguồn upload, scanner |
| DB pending sessions tăng | Capacity warning | API/DB bottleneck, rate limits |

Ngưỡng phải căn cứ SLO, mức tải, retention và budget, không chọn cố định cho mọi dự án. Dùng CloudMonitor/SLS/ARMS/OSS metrics khi đã tích hợp, kiểm tra tính sẵn có theo region và gói.

### 13.4. Cleanup và reconciliation

Một job chạy theo lịch:

1. Tìm UPLOADING quá hạn và đã qua khoảng grace hợp lý.
2. HEAD staging để phân biệt chưa upload, upload thành công nhưng quên complete, hay key đã biến mất.
3. Dọn staging không còn tác vụ đang chạy, không xóa object đang được scan/copy.
4. Tìm PROCESSING quá lâu và retry từ checkpoint, có lock và giới hạn attempts.
5. Tìm READY mà final object mất; phát alert và chặn URL mới.
6. Tìm final object mồ côi; giữ audit rồi dọn sau khi review.
7. Xử lý DELETED/QUARANTINED theo retention, legal hold, object versioning.
8. Đối chiếu bytes và tenant quotas trong DB với usage/bill OSS.

Không xóa hàng loạt chỉ dựa trên kết quả một lần list bucket. Có thể tồn tại race, noncurrent versions, replica, backup và yêu cầu pháp lý.

## 14. Chi phí và giới hạn hiệu năng

### 14.1. Các loại chi phí

- **Storage** của staging, final, versioning và các bản sao.
- **PUT/GET/HEAD requests**, tác vụ copy/scan và multipart operations.
- **Public egress/download bytes** hoặc cross-region traffic.
- **RDS metadata database**, connections, backups.
- **ECS/ACK/Function Compute** cho API và validation worker.
- **KMS/logging/monitoring** theo tính năng được dùng.
- **Incomplete multipart** hoặc object tạm chưa dọn.

Presigned URL giảm băng thông và tài nguyên qua Spring Boot nhưng không làm OSS bandwidth/requests miễn phí. Một GET URL bị chia sẻ rộng có thể tạo nhiều lượt tải trong khi vẫn còn hạn.

### 14.2. Sizing minh họa

Giả sử:

~~~text
Active users                 = 2,000
Uploads/user/month           = 3
Average file size            = 4 MiB
Downloads/new file/month     = 5
Retention                    = 6 months
~~~

Tính sơ bộ:

~~~text
New files/month       = 2,000 * 3 = 6,000
New bytes/month       = 6,000 * 4 MiB = 24,000 MiB
                      ≈ 23.44 GiB
Steady-state storage  ≈ 6 * 23.44 = 140.64 GiB
Downloads/month       = 6,000 * 5 = 30,000
Download bytes/month  ≈ 30,000 * 4 MiB = 117.19 GiB
~~~

Đây là **số usage giả định, không phải giá OSS**. Phải đối chiếu bảng giá theo region, storage class, PUT/GET requests, outbound traffic, encryption và kỳ thanh toán. Mô hình trên giả sử chỉ các file mới được tải 5 lần mỗi tháng; nếu file cũ cũng được tải lặp lại, traffic có thể cao hơn nhiều.

### 14.3. Tối ưu mà không làm mất an toàn

1. Cấu hình lifecycle để xóa staging dở sau khoảng retention phù hợp.
2. Dùng size limit, rate limit và user quotas để tránh abuse.
3. Giảm HEAD/list trùng lặp không cần thiết nhưng giữ kiểm tra an toàn tại bước complete.
4. Dùng batch worker và concurrency limit để không vượt QPS.
5. Xem xét storage class và lifecycle theo tần suất truy cập/RTO.
6. CDN phù hợp cho **nội dung được phép công khai**; file private cần cơ chế signed access riêng, không cache public tùy tiện.
7. Theo dõi cost per uploaded GiB, cost per ready file, tỷ lệ upload abandoned và egress.

## 15. Kiểm thử chức năng, lỗi và bảo mật

### 15.1. Unit tests

| Test | Kết quả mong đợi |
| --- | --- |
| User hợp lệ tạo intent | UPLOADING, PUT URL ngắn hạn |
| Declared size 0/quá giới hạn | Reject, không ký |
| Filename có ký tự điều khiển | Sanitize/reject |
| User khác tenant yêu cầu download | Không cấp URL |
| Complete cùng session hai lần | Không tạo duplicate promotion |
| Download khi PROCESSING | Từ chối |
| Download khi READY và đúng ACL | Cấp GET URL |
| DELETE rồi download | Không cấp URL mới |
| Worker fail rồi retry | Có state recovery |
| Dùng sai uploadSessionId | 409/403 theo contract |

### 15.2. Integration tests với OSS staging

Trong account test đã phê duyệt, không dùng dữ liệu production:

1. Tạo intent, upload raw bytes bằng presigned PUT.
2. HEAD staging, gọi complete, chờ READY.
3. Tải bằng GET URL, đối chiếu hash từ dữ liệu test.
4. Thử URL PUT hết hạn và method GET sai với chữ ký PUT.
5. Sửa hostname, query hoặc signed header và xác nhận bị từ chối.
6. Tắt CORS trong môi trường test để thấy lỗi preflight, bật lại đúng origin.
7. Dùng token Tenant B xin download Tenant A, xác nhận backend từ chối.
8. Upload tệp có MIME sai và fixtures kiểm thử an toàn, xác nhận QUARANTINED.
9. Worker crash sau OSS copy nhưng trước DB commit; đảm bảo reconcile.
10. Dùng lại PUT URL staging trước expiry, xác nhận không làm thay object final.

Không tự upload malware thật hoặc cố tạo traffic lớn nhằm làm nghẽn OSS. Khi cần kiểm thử scanner, dùng test fixtures được chính sách an ninh của tổ chức cho phép.

### 15.3. Hiệu năng

- Mô phỏng một số lượng người dùng concurrent phù hợp quota/budget lab.
- Đo p95 API cấp URL, p95 thời gian PROCESSING → READY, 4xx/5xx.
- Xác minh file bytes đi trực tiếp browser → OSS, không tạo memory spike ở JVM.
- Theo dõi worker backlog, DB pool và OSS HEAD/Copy latency.
- Mô phỏng throttling với mock thay vì spam API OSS thật.
- Kiểm tra cleanup và storage tăng trưởng dưới workload thử.

### 15.4. Security review bắt buộc

- Không có API cấp URL khi chưa authentication.
- Không sửa được tenantId/ownerId qua request body.
- Bucket không public-read/public-write.
- Client không thể đổi object key/bucket qua URL đã ký.
- Signed GET không cấp cho file chưa READY.
- PUT staging cũ không thay final object.
- URL không bị log, TTL hết hạn đúng.
- File format giả bị phát hiện và quarantine.
- RAM signer không có quyền rộng ngoài phạm vi.
- Dữ liệu đã xóa được xử lý theo retention, versioning, backup.

## 16. IaC, CI/CD và triển khai môi trường

### 16.1. Pipeline tham khảo

~~~mermaid
flowchart LR
    G["Git push"] --> T["Unit/security tests"]
    T --> B["Build API/worker image"]
    B --> P["IaC plan: OSS/RAM/RDS"]
    P --> A["Review + approval"]
    A --> D["Deploy ECS/ACK"]
    D --> E["Integration smoke test"]
    E --> M["Monitoring + cost alerts"]
~~~

Terraform Alibaba Cloud provider có thể tạo các resource như buckets, CORS, lifecycle, RAM roles và VPC trong phạm vi hỗ trợ; cú pháp chính xác phụ thuộc provider/version. Phải đọc **plan** và review security trước apply. Không dùng một IAM policy chưa kiểm chứng để cập nhật tài khoản production.

### 16.2. Môi trường và ranh giới dữ liệu

| Môi trường | Bucket/database | Quyền |
| --- | --- | --- |
| local | OSS mock hoặc bucket lab | Credential thử, không dữ liệu thật |
| staging | Bucket/RDS riêng | RAM role riêng để test |
| production | Bucket/RDS production private | RAM role tối thiểu, approval |

Không dùng chung AccessKey production cho CI, không chia sẻ bucket staging và production ngoài chủ đích. Tách encryption keys và policy phù hợp khi xử lý dữ liệu nhạy cảm.

### 16.3. Phát hành an toàn

1. Apply migrations DB với backward compatibility.
2. Deploy API và worker bằng image digest/artefact đã xác minh.
3. Kiểm tra OSS endpoint/region, RAM role, CORS và bucket private.
4. Smoke test bằng file giả, không có credentials production ở frontend.
5. Xác minh metrics/alerts và cleanup.
6. Mở traffic dần, theo dõi SLO và cost.
7. Có rollback ứng dụng và bảo toàn metadata/object states, không xóa bucket để rollback.

## 17. Lộ trình thực hành theo mốc bàn giao

### Mốc 1 — Hạ tầng và dữ liệu

Tạo bucket private staging/final, metadata schema, RAM roles, Java OSS V4 client và Spring Boot health checks. Cung cấp sơ đồ và evidence cấu hình private; không triển khai nội dung chưa xác minh ra production.

### Mốc 2 — Upload trực tiếp

Xây POST upload-intents với authz/quota, sinh object key ngẫu nhiên, ký PUT URL 5 phút, cấu hình CORS đúng, frontend gửi raw File bytes. Chứng minh URL hết hạn và PUT không truy cập key khác.

### Mốc 3 — Validate và promotion

Xây POST complete, HEAD size, worker scan, staging → final copy, update READY, retry/cleanup. Chứng minh một PUT URL cũ không làm thay nội dung file final đã được duyệt.

### Mốc 4 — Download, list, delete

Xây API danh sách có pagination, metadata/status, GET URL 60 giây theo quyền, soft delete/retention và audit. Test hai tenants, file bị xóa hoặc chưa READY không có GET URL.

### Mốc 5 — Vận hành và bàn giao

Thiết lập logs đã redact, metrics, cleanup, alerts, runbook CORS/403/URL expired/worker backlog và dự toán chi phí. Chạy unit/integration/security tests và tổng kết trong báo cáo capstone.

## 18. Rubric chấm điểm dự án

| Nhóm | Điểm | Tiêu chí |
| --- | ---: | --- |
| Kiến trúc và metadata | 15 | State machine, staging/final, owner/tenant |
| Presigned PUT + CORS | 15 | V4, TTL ngắn, raw PUT, không lộ key |
| Validate + promotion | 15 | HEAD, scan, chỉ READY sau dữ liệu hợp lệ |
| Authentication/authorization | 15 | Cross-tenant isolation, RAM least privilege |
| GET và DELETE | 10 | GET có hạn, chỉ READY, retention rõ |
| Idempotency và recovery | 10 | Complete lặp an toàn, staging PUT không thay final |
| Testing | 10 | Unit, integration, negative/security |
| Operations và cost | 10 | Metrics, audit, cleanup, budget |
| **Tổng** | **100** | Có bằng chứng thực hành |

**Điều kiện không được thiếu dù điểm tổng cao:** bucket phải private, không lộ credential, không cấp file tenant khác, không cho GET tệp chưa kiểm duyệt và không để PUT URL cũ sửa final đã READY.

## 19. Sai lầm phổ biến

1. **Bật public-read để sửa CORS.** CORS không thay IAM.
2. **Cho client tự chọn object key.** Dễ ghi đè hoặc lộ tệp khác.
3. **Coi presigned PUT là one-time token.** Có thể dùng nhiều lần trong TTL.
4. **Dùng filename thật làm key.** Rò PII và collision.
5. **Chỉ tin upload báo 200.** Backend cần HEAD và validate.
6. **Chỉ tin declared Content-Type.** Malware vẫn có thể dùng MIME giả.
7. **Ghi READY trước khi scan.** Người dùng tải được nội dung chưa duyệt.
8. **Phục vụ trực tiếp staging đã scan.** URL PUT cũ có thể ghi đè.
9. **Không xử lý race scan/copy.** Có thể copy bytes khác bản đã duyệt.
10. **Dùng ETag như SHA-256 chung.** Không đúng mọi kiểu upload.
11. **Gửi FormData với PUT đã ký.** Sai hợp đồng HTTP.
12. **Thay signed headers/hostname.** Gặp SignatureDoesNotMatch.
13. **Trả URL private VPC cho browser Internet.** Client không kết nối.
14. **In URL vào log.** Rò capability còn hiệu lực.
15. **Không filter tenant/owner.** Dễ IDOR.
16. **Không cleanup staging/multipart.** Chi phí tăng.
17. **Không kiểm soát download egress.** Chi phí có thể vượt budget.
18. **Dùng AccessKey root trên frontend.** Vi phạm least privilege.
19. **Xóa metadata và coi như dữ liệu mất hẳn.** OSS versions/backup vẫn có thể còn.
20. **Không thử worker crash/DB failure.** PROCESSING bị kẹt, object mồ côi.

## 20. Checklist trước khi đưa vào production

- [ ] Quy định loại tệp, dung lượng, retention và dữ liệu nhạy cảm.
- [ ] Bucket private, chặn public access, bật HTTPS/encryption phù hợp.
- [ ] Staging/final tách biệt, key do backend sinh, không chứa PII.
- [ ] RAM role ít quyền và credential ngắn hạn có refresh.
- [ ] Presigned URLs dùng V4 và TTL ngắn; URL không được log.
- [ ] Browser dùng raw PUT, không FormData; headers được ký khớp.
- [ ] CORS giới hạn origin/method/header, không public bucket.
- [ ] Authz tenant/owner trên mọi endpoint, client không chọn bucket/key.
- [ ] Metadata state machine có optimistic lock/idempotency/cleanup.
- [ ] Complete xác minh HEAD/size, không tin MIME/hash client.
- [ ] Có content validation, malware scan và quarantine theo policy.
- [ ] Final object được kiểm tra là phiên bản đã scan, không bị PUT cũ ghi đè.
- [ ] GET chỉ READY, có expiry và Cache-Control: no-store.
- [ ] Delete tuân thủ retention, versioning, backup và legal hold.
- [ ] Có rate limit và quota trên upload-intents/download-url.
- [ ] Metrics/audit đã redact signed URL, secrets và dữ liệu nhạy cảm.
- [ ] Có alert cho worker backlog, IAM/CORS, orphan objects, chi phí.
- [ ] Tests gồm expiry, replay, cross-tenant, worker crash và cleanup.
- [ ] IaC/CI/CD được review; staging tách production.
- [ ] Có backup/restore metadata và chiến lược khôi phục object theo RPO/RTO.
- [ ] Đã dự toán storage, requests, egress, budget và lifecycle.

**Kết luận:** Dịch vụ quản lý tệp bằng OSS và URL có thời hạn giúp người học thực hành tích hợp **Spring Boot, RAM, OSS, RDS, bảo mật, vận hành và chi phí** trên Alibaba Cloud. Thành công không chỉ là tạo được một PUT/GET URL: hệ thống phải **xác minh owner, giới hạn năng lực URL, kiểm tra dữ liệu thực, ngăn phát lại PUT thay object đã duyệt và quản lý vòng đời lưu trữ**. Mô hình **private OSS + authenticated API + short-lived presigned URLs + metadata state machine + staging/validation/final promotion** là nền tảng để mở rộng sang multipart, STS và multi-tenant production.

## 21. Tài liệu tham khảo

- [Alibaba Cloud OSS — Use a presigned URL to upload objects](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — PUT URL, quyền, expiry, FormData.
- [Alibaba Cloud OSS — Java SDK V1: Presigned PUT](https://www.alibabacloud.com/help/en/oss/developer-reference/upload-an-object-using-a-signed-url-generated-with-oss-sdk-for-java) — Java GeneratePresignedUrlRequest, V4.
- [Alibaba Cloud OSS — Java SDK V1: Presigned GET](https://www.alibabacloud.com/help/en/oss/developer-reference/download-using-a-presigned-url) — GET URL, expiry.
- [Alibaba Cloud OSS — Java SDK initialization](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/) — V4, endpoint, region, credential providers.
- [Alibaba Cloud OSS — V4 signatures](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — Signature V4.
- [Alibaba Cloud OSS — Browser authorization methods](https://www.alibabacloud.com/help/en/oss/developer-reference/authorize-access-6) — STS, PostPolicy, presigned PUT.
- [Alibaba Cloud OSS — CORS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing) — Origins, headers, methods.
- [Alibaba Cloud OSS — Basic object operations](https://www.alibabacloud.com/help/en/oss/developer-reference/basic-operations-1/) — HeadObject, CopyObject, DeleteObject.
- [Alibaba Cloud OSS — Upload methods](https://www.alibabacloud.com/help/en/oss/user-guide/upload-objects-to-oss/) — PutObject, multipart và resumable.
- [Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/) — IAM/RAM roles và quyền OSS.
- [Alibaba Cloud Expenses and Costs](https://www.alibabacloud.com/help/en/user-center/) — Cost analysis, budgets và alerts.

**Mốc đối chiếu:** các khái niệm presigned URL, Signature V4, SDK Java V1, CORS và các phương thức upload được đối chiếu với tài liệu Alibaba Cloud hiện có đến **tháng 11/2026**. Trước triển khai thật, phải kiểm tra OSS SDK version, region, IAM policy, endpoint, giá và giới hạn dịch vụ tại thời điểm vận hành. Mọi ví dụ code, tên bucket và số liệu trong bài phục vụ học tập; cần bổ sung triển khai DTO, error handling, authentication, scanner và kiểm thử bảo mật trước khi dùng trong production.
