# Upload dở dang, lỗi mạng và hành vi dọn dữ liệu

> **Chương:** Tệp và lưu trữ  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi học tập:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đường đi của **HTTP multipart upload**, server-side streaming và direct-to-object-storage upload; phân biệt request hoàn tất, object tồn tại và metadata đã được xác nhận.
2. Thiết kế trạng thái upload như **RECEIVING → READY**, **FAILED**, **CLEANING → ABORTED** và hiểu ý nghĩa của timeout, cancellation, retry và idempotency key.
3. Phân tích những failure windows giữa **PostgreSQL transaction**, **S3-compatible object store** và HTTP response; giải thích tại sao **@Transactional không rollback một PUT/DELETE object**.
4. Hiểu hành vi **single PUT**, **multipart upload của object storage**, presigned URL, upload part, CompleteMultipartUpload và AbortMultipartUpload; không coi **S3 multipart upload** là **HTTP multipart/form-data**.
5. Xây **cleanup có điều kiện**, lease/claim và reconciliation để xử lý object mồ côi mà không xóa nhầm object READY; hiểu rõ giới hạn của lease khi writer cũ vẫn có thể hoàn tất PUT sau một lần DELETE.
6. Viết **JUnit, Spring TestContext, MockMvc, PostgreSQL Testcontainers và MinIO/S3-compatible Testcontainers** để kiểm tra file bytes, SHA-256, metadata, retry, rollback, lỗi mạng và cleanup thật.
7. Bảo vệ filename/key, content type, giới hạn dung lượng, credentials, tenant isolation, download policy và dữ liệu test trong CI.

## 1. Vì sao một upload thành công không chỉ là HTTP 200?

Giả sử ứng dụng nhận tài liệu hợp đồng:

~~~http
POST /v1/uploads?uploadId=6fbd8537-cafe-4c42-9c4d-ff19842f6f01
Authorization: Bearer <token>
Content-Type: multipart/form-data; boundary=...

--...
Content-Disposition: form-data; name="file"; filename="contract.pdf"
Content-Type: application/pdf

<nội dung tệp>
--...--
~~~

Backend có thể cần:

1. Xác thực người gọi và quyền upload theo tenant.
2. Đọc request multipart, giới hạn size và kiểm tra định dạng.
3. Tạo metadata cho một upload trong PostgreSQL.
4. Chuyển bytes vào S3/MinIO hoặc file storage khác.
5. Kiểm tra kích thước/checksum.
6. Đánh dấu upload có thể sử dụng được.
7. Trả receipt cho client.

Một test chỉ kiểm tra **HTTP 201** có thể bỏ sót tệp thực tế không tồn tại, tệp bị cắt, metadata ghi dở hoặc object đã lưu nhưng không được ai tham chiếu. Ngược lại, HTTP client gặp timeout không có nghĩa object **chắc chắn chưa được lưu**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant DB as PostgreSQL
    participant S as S3-compatible storage
    C->>A: POST multipart bytes + uploadId
    A->>DB: INSERT upload_sessions RECEIVING
    DB-->>A: COMMIT
    A->>S: PutObject bytes
    S-->>A: PUT acknowledged
    A->>DB: UPDATE status=READY, sha256, size
    DB-->>A: COMMIT
    A-->>C: HTTP 201 + upload receipt
~~~

**Đường đi thành công** phải được đối chiếu ở ba lớp: **response API**, **row metadata trong database** và **object bytes thật trong storage**. Nếu bài toán có antivirus, thumbnail, video transcode hoặc Kafka event, mỗi bước còn có trạng thái và bằng chứng riêng.

### 1.1. Hai loại multipart dễ bị nhầm

| Khái niệm | Mục đích | Điểm bắt đầu/kết thúc |
|---|---|---|
| **HTTP multipart/form-data** | Gửi form fields và một hoặc nhiều file từ client lên HTTP API | Request HTTP với boundary/parts |
| **S3 multipart upload** | Chia một object lớn thành nhiều parts ở object store, có uploadId riêng của S3 | CreateMultipartUpload → UploadPart → Complete/Abort |
| **Resumable upload protocol** | Cho client gửi tiếp các chunks sau mất kết nối | Hợp đồng API như tus hoặc protocol ứng dụng |
| **Single PutObject** | Gửi một object bằng một storage request | PUT object với key và payload |

Một request HTTP multipart có thể được lưu bằng **một** S3 PutObject. Ngược lại, client có thể dùng presigned URLs upload từng S3 part mà không gửi file qua Spring MVC. **Tên giống nhau không đồng nghĩa cùng retry/cleanup semantics.**

### 1.2. Định nghĩa các kết quả phải phân biệt

- **Client đã gửi đủ bytes:** HTTP client/library có thể nghĩ request đã viết xong lên socket, nhưng server chưa chắc đã xử lý/commit.
- **Storage nhận PUT:** object store đã chấp nhận object theo response hoặc kiểm tra lại qua HEAD/GET.
- **Metadata READY:** DB đã commit trạng thái đủ điều kiện để API cho phép đọc file.
- **File đã được xử lý nghiệp vụ:** antivirus/transcode/indexing hoàn tất nếu contract yêu cầu.
- **Client biết thành công:** HTTP response tới client; có thể mất sau khi server đã commit.

Không gộp chúng thành một biến boolean **uploaded** mà không nói rõ nghĩa.

## 2. Những failure windows của upload

### 2.1. Thất bại trước khi PostgreSQL tạo session

~~~text
HTTP validation/authentication fail
  → chưa có upload_sessions row
  → không gọi PutObject
  → trả 400/401/403/413 theo contract
~~~

Test phải kiểm tra **không có object ngoài dự kiến** và **không ghi metadata**. Một file quá lớn nên bị chặn càng sớm càng tốt, nhưng vẫn cần bảo vệ reverse proxy, HTTP parser và tầng storage để tránh tiêu tốn tài nguyên trước khi validation chạy.

### 2.2. DB đã tạo RECEIVING, đường truyền tới object storage bị ngắt

~~~text
HTTP multipart đã được servlet resolver xử lý
Controller → INSERT RECEIVING → COMMIT
Backend đang gửi stream qua S3 PutObject
Kết nối tới object storage bị ngắt hoặc timeout
Upload row vẫn RECEIVING / có thể được chuyển FAILED
~~~

Với **Spring MVC MultipartFile** của ví dụ, servlet multipart resolver thường nhận/phân tích hoặc spool HTTP body **trước khi controller được gọi**. Nếu client mất kết nối **ngay trong lúc gửi HTTP body tới servlet**, controller có thể chưa chạy và không có session DB. Tình huống trong sơ đồ này xảy ra **sau khi begin() đã commit, trong khi backend chuyển dữ liệu tới object storage**.

Trên storage **single PUT**, khi backend nhận lỗi I/O, không được suy ra PUT chắc chắn không tạo object. Một kết nối có thể lỗi **sau khi storage đã chấp nhận bytes**, trước lúc caller nhận được ACK. Cần cơ chế xác minh hoặc cleanup idempotent. Với một reactive/custom streaming endpoint bắt đầu session trước khi body được nhận đủ, timeline có thể khác, phải test đúng implementation.

### 2.3. Object đã lưu, metadata chưa READY

~~~mermaid
sequenceDiagram
    participant A as Upload API
    participant DB as PostgreSQL
    participant S as Object store
    A->>DB: CREATE RECEIVING
    DB-->>A: COMMIT
    A->>S: PutObject
    S-->>A: 200 OK
    A->>DB: UPDATE READY
    DB--xA: Connection failure / rollback
    Note over DB,S: Object tồn tại nhưng DB chưa tham chiếu READY
~~~

Đây là **orphan candidate**: một object có thể tồn tại nhưng DB không công nhận là file sẵn sàng. **PostgreSQL transaction không tự xóa object** khi UPDATE READY thất bại.

### 2.4. READY đã commit, response tới client bị mất

~~~text
Storage PUT thành công
DB status=READY COMMIT
Server cố gửi 201, TCP connection bị cắt
Client thấy timeout
~~~

Nếu client tạo một uploadId mới và gửi lại, có thể sinh bản sao object/metadata. Nếu client **retry cùng uploadId**, server có thể trả lại receipt của session READY mà không PUT lần hai. Đây là lý do upload **idempotency key** hoặc status lookup quan trọng.

### 2.5. Lỗi trong cleanup

~~~text
Upload hết hạn → cleanup claim
DeleteObject gửi sang S3
S3 đã xóa nhưng response bị mất
Worker retry DELETE
~~~

Một **DELETE idempotent** với cùng object key có thể được gọi lại an toàn về mặt xóa key hiện tại, **nếu không có writer khác được phép tạo lại object ở key đó**. Nếu writer cũ vẫn chạy và PUT muộn, một lần DELETE trước đó không bảo vệ được object key mãi mãi.

## 3. Ma trận trạng thái và bất biến nghiệp vụ

### 3.1. State machine tối thiểu

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVING: INSERT session, commit
    RECEIVING --> READY: PUT acknowledged + DB finalize
    RECEIVING --> FAILED: Stream/storage lỗi được ghi nhận
    RECEIVING --> CLEANING: Hết hạn và được claim
    FAILED --> CLEANING: Hết hạn và được claim
    CLEANING --> ABORTED: Delete/cleanup hoàn tất và DB mark
    CLEANING --> CLEANING: Lease hết, worker khác reclaim
    READY --> [*]: Dùng được theo access policy
    ABORTED --> [*]: Retention/archival policy
~~~

Đây là mô hình **server-mediated upload**: client gửi file qua Spring MVC, application server đưa object sang storage. Nếu upload qua presigned URL trực tiếp, nên có trạng thái riêng **INITIATED/UPLOADED/VERIFYING** hoặc tương đương, vì server không nhận một HTTP multipart request duy nhất.

| Trạng thái | Có thể có object? | API download được phép? | Cleanup tự động? |
|---|---|---|---|
| **RECEIVING** | Có thể không, có thể PUT đang chạy/đã hoàn thành | Không | Chỉ sau timeout/grace/claim phù hợp |
| **FAILED** | Có thể không hoặc có object vì outcome không rõ | Không | Có, sau policy an toàn |
| **READY** | Kỳ vọng có object đã xác minh | Có, nếu user/tenant được cấp quyền | Không như stale-upload cleanup |
| **CLEANING** | Object có thể vẫn có hoặc đang bị xóa | Không | Worker đang xử lý/reclaim được |
| **ABORTED** | Kỳ vọng không còn, nhưng cần reconciliation cho late PUT | Không | Có thể kiểm tra orphan sau đó |

### 3.2. Những bất biến cần test

1. **READY ⇒ metadata đầy đủ:** tenant, objectKey, size, checksum và các policy fields cần thiết được commit.
2. **Không có READY ⇒ download endpoint không cấp quyền đọc object.** Một key đoán được không phải capability hợp lệ.
3. **Không upload trùng với cùng uploadId** khi một request trước đã READY; retry trả cùng receipt.
4. **Hai clients cùng uploadId:** đúng một request sở hữu phiên upload ban đầu; client khác không overwrite object trong lúc RECEIVING.
5. **Cleanup không xóa object READY** theo trạng thái DB hiện hành.
6. **Claim CLEANING và finalize READY không được cùng thắng** trên một phiên khi có concurrent workers.
7. **Khi S3 DELETE/DB mark lỗi**, cleanup vẫn có đường retry/reconciliation, không coi một exception là đã dọn xong.
8. **Orphaned object cuối cùng được phát hiện** theo chính sách list/inventory/lifecycle, kể cả trường hợp stale PUT đến muộn.

### 3.3. Những bảo đảm không tự xuất hiện

- **@Transactional** ở service không đồng nghĩa atomic PostgreSQL + S3.
- **Lease hết** không đồng nghĩa worker/writer cũ đã dừng network request.
- **Object HEAD = 404** không chứng minh object không thể được tạo sau đó.
- **S3 DELETE thành công** không chứng minh không có in-flight PutObject tại cùng key.
- **TTL/cron** không bảo đảm cleanup hoàn thành đúng thời điểm dưới outage.
- **ETag** không luôn là MD5 nội dung, đặc biệt với multipart/SSE/implementation khác.

## 4. Thiết kế object key, idempotency và metadata

### 4.1. Key do server tạo, không lấy nguyên filename

Không nên:

~~~text
bucket key = tenantId + "/" + multipartFile.getOriginalFilename()
~~~

Original filename là dữ liệu client có thể điều khiển; tên file có thể chứa slash, backslash, Unicode control characters, ký tự đặc biệt, trùng tên hoặc thông tin nhạy cảm. Nếu cùng tên được tái sử dụng, một upload có thể ghi đè object khác.

Ở ví dụ này, **client chọn một UUID uploadId**, còn server xây key theo mẫu:

~~~text
private-uploads/6fbd8537-cafe-4c42-9c4d-ff19842f6f01
~~~

Server dùng **UUID đã parse**, không chèn raw filename hoặc tenant header vào key. Tenant được lưu/kiểm tra ở metadata, do identity đã xác minh cung cấp.

**Một UUID không phải authorization.** Biết hoặc đoán uploadId không cho phép người dùng khác xem metadata/object; mọi status/download/cancel route phải lọc theo tenant/owner và kiểm tra quyền.

### 4.2. Idempotency key phải có phạm vi

Một thiết kế có thể dùng **uploadId** chính là idempotency key và lưu row với **PRIMARY KEY(upload_id)**. Khi request có cùng UUID:

- **READY + cùng tenant:** trả receipt đã có, không ghi object lần nữa.
- **RECEIVING + cùng tenant:** trả **409 UPLOAD_IN_PROGRESS** hoặc trạng thái retryable theo contract, không đồng thời PUT lại ở key đó.
- **FAILED/CLEANING/ABORTED:** không tự mở lại cùng UUID nếu cleanup có thể đang xử lý; yêu cầu phiên mới theo policy.
- **UploadId thuộc tenant khác:** không trả metadata; có thể trả **404** để tránh dò tài nguyên.

Nếu policy cho phép retry upload từng chunk, cần thêm **attempt/generation**, offsets, part numbers, checksum và fencing; không chỉ bỏ chặn duplicate rồi ghi chồng cùng key.

### 4.3. Kiểm tra checksum đúng mục tiêu

Một server-side upload có thể tính **SHA-256** trên stream bytes thực gửi. Đặt checksum vào database sau PUT thành công và dùng nó để đối chiếu download/verification khi cần.

| Giá trị | Ý nghĩa | Có đủ để xác minh bytes? |
|---|---|---|
| **Content-Length** | Số bytes kỳ vọng | Không phát hiện thay đổi cùng kích thước |
| **Original filename** | Tên gợi ý từ client | Không |
| **Content-Type** | Metadata do client khai báo hoặc server quyết định | Không, không chứng minh file type |
| **ETag** | Storage entity tag theo cơ chế nhà cung cấp | Không nên mặc định là MD5 |
| **SHA-256 tính từ bytes** | Nội dung byte-level đã băm | Có thể đối chiếu đúng file theo thuật toán |
| **S3 checksum headers** | Checksum do storage xác nhận nếu API/config hỗ trợ | Cần hiểu algorithm và checksum scope |

Không cần đưa checksum dạng bí mật vào URL public. Nếu object có phiên bản (S3 versioning), metadata có thể cần **versionId** để không bị đọc nhầm phiên bản sau overwrite/delete.

### 4.4. Database và object storage có vòng đời riêng

Trong ví dụ dùng PostgreSQL, migration quản lý bảng **upload_sessions**; object store chứa blob và không tham gia DB transaction. Application giữ **metadata authoritative** về trạng thái READY, nhưng **bytes authoritative** vẫn ở storage.

Nếu một object READY biến mất ngoài ý muốn vì operator/lifecycle, DB không tự biết điều đó. Cần **integrity/reconciliation job** hoặc alert khi GET/HEAD thất bại; không tự trả 200 với bytes rỗng rồi coi như file vẫn hợp lệ.

## 5. PostgreSQL schema cho phiên upload và cleanup

### 5.1. Migration ví dụ

~~~sql
CREATE TABLE upload_sessions (
    upload_id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    object_key VARCHAR(240) NOT NULL UNIQUE,
    status VARCHAR(24) NOT NULL
        CHECK (status IN (
            'RECEIVING', 'READY', 'FAILED', 'CLEANING', 'ABORTED'
        )),
    expected_size BIGINT NOT NULL
        CHECK (expected_size > 0),
    expected_sha256 CHAR(64) NOT NULL,
    actual_sha256 CHAR(64),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    ready_at TIMESTAMPTZ,
    cleanup_owner VARCHAR(120),
    cleanup_lease_until TIMESTAMPTZ,
    cleanup_generation BIGINT NOT NULL DEFAULT 0,
    last_error_code VARCHAR(80),
    CONSTRAINT ck_ready_has_checksum CHECK (
        status <> 'READY'
        OR (actual_sha256 IS NOT NULL AND ready_at IS NOT NULL)
    )
);

CREATE INDEX idx_upload_cleanup_waiting
    ON upload_sessions(expires_at, created_at, upload_id)
    WHERE status IN ('RECEIVING', 'FAILED');

CREATE INDEX idx_upload_cleanup_leased
    ON upload_sessions(cleanup_lease_until, upload_id)
    WHERE status = 'CLEANING';

CREATE INDEX idx_upload_tenant_ready
    ON upload_sessions(tenant_id, created_at DESC)
    WHERE status = 'READY';
~~~

Đây là schema **dành cho mô hình server-mediated upload trong bài**. Các cột trong production có thể bổ sung ownerId, checksum algorithm, storageVersionId, detectedMediaType, scan status, retentionUntil, content classification và audit fields.

**Không đánh dấu READY chỉ vì row đã được INSERT.** Cột **actual_sha256/ready_at** chỉ có khi storage PUT hoàn thành và application đã kiểm tra checksum. Database constraint giữ một phần bất biến ngay cả khi code bị sửa sai.

### 5.2. Vì sao cần thời gian từ database?

Các SQL chuyển state dùng **clock_timestamp()** từ PostgreSQL để giảm ảnh hưởng đồng hồ của nhiều application pods. **expires_at** là deadline xử lý upload, còn **cleanup_lease_until** là thời hạn sở hữu một đợt cleanup:

- Upload hết hạn khi **expires_at <= now** không có nghĩa mọi network request đã dừng.
- Cleaner có lease còn hạn có thể đang thực hiện DeleteObject.
- Cleaner crash có thể để trạng thái CLEANING đến khi một worker khác reclaim sau lease.

Không xóa row READY chỉ vì **created_at** quá cũ; đó là chuyện **retention của tài liệu đã hoàn tất**, có chính sách xóa riêng.

### 5.3. Dữ liệu định danh

**upload_id** là UUID do client cung cấp cho idempotency, nhưng **object_key** luôn được backend xây từ UUID đã parse:

~~~java
static String objectKey(UUID uploadId) {
    return "private-uploads/" + uploadId;
}
~~~

Khi retry cùng UUID, cả phiên upload và key giữ nguyên; database không có hai rows cho cùng operation. Nhưng **uploadId không phải một Bearer capability**: user khác có ID đó vẫn không được xem READY receipt hoặc file bytes nếu không vượt qua authorization.

### 5.4. SQL không thể rollback S3

Đoạn sau là một anti-pattern khi tưởng có transaction xuyên dịch vụ:

~~~java
@Transactional
void upload(MultipartFile file) {
    storage.put(file);          // S3 transaction không tham gia JDBC.
    repository.save(metadata);  // JDBC transaction.
}
~~~

Nếu PostgreSQL commit thất bại **sau storage PUT**, object vẫn có thể tồn tại. Nếu storage PUT thất bại **sau DB INSERT**, rollback DB có thể xóa row và khiến cleanup khó tìm object chưa rõ kết quả. Cần **durable session/intent trước khi PUT** hoặc một cơ chế reconciliation dựa trên object inventory được thiết kế rõ.

## 6. Spring Boot + AWS SDK v2: adapter S3-compatible

### 6.1. Các dependency liên quan

Với Spring Boot 3.x, Java 17+ và AWS SDK for Java v2, ví dụ cần:

- **spring-boot-starter-web** cho HTTP multipart controller.
- **spring-boot-starter-jdbc** và PostgreSQL JDBC driver.
- **spring-boot-starter-security**, **spring-security-test** nếu test endpoint có authentication/authorization.
- **software.amazon.awssdk:s3** để dùng S3Client/PutObject/GetObject/HeadObject/DeleteObject.
- **spring-boot-starter-test**, JUnit Jupiter và **Testcontainers PostgreSQL/GenericContainer**.
- Flyway/Liquibase nếu ứng dụng dùng migration.

Chọn versions theo BOM/JDK/framework của project. **Không cần cài AWS CLI hoặc kết nối AWS production** để chạy integration test với MinIO Testcontainers.

### 6.2. Bean S3Client

Ví dụ cấu hình cho endpoint và credentials từ properties được cung cấp ở từng môi trường:

~~~java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;

@Configuration
class StorageConfiguration {

    @Bean(destroyMethod = "close")
    S3Client s3Client(
            @Value("#{environment.getRequiredProperty('app.storage.endpoint')}")
            String endpoint,
            @Value("#{environment.getRequiredProperty('app.storage.access-key')}")
            String accessKey,
            @Value("#{environment.getRequiredProperty('app.storage.secret-key')}")
            String secretKey) {

        return S3Client.builder()
            .endpointOverride(URI.create(endpoint))
            .region(Region.US_EAST_1)
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(
                        accessKey, secretKey
                    )
                )
            )
            .serviceConfiguration(
                S3Configuration.builder()
                    .pathStyleAccessEnabled(true)
                    .build()
            )
            .build();
    }
}
~~~

**Cấu hình credential này phù hợp cho test MinIO**. Trong production với AWS nên ưu tiên IAM role/workload identity/default credentials chain phù hợp thay vì giữ static access key trong environment lâu dài. Không hardcode khóa thực trong source, log hoặc response.

**endpointOverride** và **pathStyleAccessEnabled(true)** giúp kết nối MinIO local. Với AWS S3 hoặc một S3-compatible provider khác, endpoint, region, TLS và path/virtual-host addressing phải theo môi trường thật.

### 6.3. Adapter đưa bytes và tính checksum

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

@Component
class ObjectStorageGateway {
    private final S3Client s3;
    private final String bucket;

    ObjectStorageGateway(
            S3Client s3,
            @Value("#{environment.getRequiredProperty('app.storage.bucket')}")
            String bucket) {
        this.s3 = s3;
        this.bucket = bucket;
    }

    String putAndSha256(String objectKey, MultipartFile file)
            throws IOException {
        MessageDigest sha256;
        try {
            sha256 = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossible
            );
        }

        try (InputStream source = file.getInputStream();
             DigestInputStream digestInput =
                 new DigestInputStream(source, sha256)) {

            s3.putObject(
                PutObjectRequest.builder()
                    .bucket(bucket)
                    .key(objectKey)
                    .contentLength(file.getSize())
                    .contentType("application/octet-stream")
                    .build(),
                RequestBody.fromInputStream(
                    digestInput, file.getSize()
                )
            );
        }
        return HexFormat.of().formatHex(sha256.digest());
    }

    void deleteObject(String objectKey) {
        s3.deleteObject(
            DeleteObjectRequest.builder()
                .bucket(bucket)
                .key(objectKey)
                .build()
        );
    }

    long headSize(String objectKey) {
        return s3.headObject(
            HeadObjectRequest.builder()
                .bucket(bucket)
                .key(objectKey)
                .build()
        ).contentLength();
    }
}
~~~

**Điểm chính:** Ví dụ dùng **single PutObject** và đọc stream đầu vào. MessageDigest nhận những bytes SDK thực sự đọc qua DigestInputStream. Sau khi PUT được xác nhận, checksum mới được so với checksum kỳ vọng đã nhận từ client. Nếu kết nối bị ngắt và **putObject** ném exception, kết quả tồn tại object có thể **không chắc chắn**.

**Không mặc định** content length trong một hệ streaming là luôn biết trước. **MultipartFile.getSize()** có thể được cung cấp vì servlet multipart resolver đã nhận/spool file; với reactive streaming upload có độ dài không biết trước, cần SDK streaming strategy/part upload phù hợp thay vì tự truyền size giả.

### 6.4. Hạn chế adapter trong ứng dụng production

Adapter minh họa chưa có:

- Antivirus/content scanning, MIME sniffing và định dạng file allowlist.
- Server-side encryption, Object Lock/versioning, lifecycle/retention hoặc legal hold.
- Retry/backoff policy với kết quả PUT không chắc chắn.
- Object metadata, AWS checksum headers, kiểm tra file đọc lại từ storage.
- Tách bucket/quyền truy cập cho staging và file READY.
- Giới hạn request timeout, connection pool, backpressure và disk spool quota.

Bài test cơ bản kiểm tra bytes, size, SHA-256 và state; **không được coi như kiểm thử malware scanning hoặc S3 durability đa vùng** khi chưa có thành phần tương ứng.

## 7. JDBC repository: tạo session, hoàn tất và ghi nhận lỗi

### 7.1. DTO, receipt và exceptions

~~~java
import java.util.UUID;

record UploadReceipt(
    UUID uploadId,
    String status,
    long size,
    String sha256
) {}

record BeginUploadResult(
    boolean created,
    UploadReceipt alreadyReady
) {}

record ExistingUpload(
    String tenantId,
    String status,
    long expectedSize,
    String expectedSha256,
    String actualSha256
) {}

class UploadInProgressException extends RuntimeException {}
class UploadIdConflictException extends RuntimeException {}
class UploadNotFinalizedException extends RuntimeException {}
class ChecksumMismatchException extends RuntimeException {}
class UploadTooLargeException extends RuntimeException {}
class UploadStorageUnavailableException extends RuntimeException {
    UploadStorageUnavailableException(Throwable cause) {
        super("Storage request was not confirmed", cause);
    }
}
class UploadNotFoundException extends RuntimeException {}
~~~

Các exception có thể giữ nguyên nhân kỹ thuật nội bộ, nhưng **HTTP error handler phải dùng message an toàn**, không trả nguyên **cause.toString()** cho client.

### 7.2. Begin dùng INSERT ON CONFLICT và idempotency

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class UploadSessionStore {
    private final JdbcTemplate jdbc;

    UploadSessionStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    static String keyFor(UUID uploadId) {
        return "private-uploads/" + uploadId;
    }

    @Transactional
    public BeginUploadResult begin(
            UUID uploadId,
            String tenantId,
            long expectedSize,
            String expectedSha256) {

        int inserted = jdbc.update(
            """
            INSERT INTO upload_sessions(
                upload_id, tenant_id, object_key, status,
                expected_size, expected_sha256, expires_at
            )
            VALUES (?, ?, ?, 'RECEIVING', ?, ?,
                    clock_timestamp() + INTERVAL '2 hours')
            ON CONFLICT (upload_id) DO NOTHING
            """,
            uploadId, tenantId, keyFor(uploadId),
            expectedSize, expectedSha256
        );

        if (inserted == 1) {
            return new BeginUploadResult(true, null);
        }

        List<ExistingUpload> rows = jdbc.query(
            """
            SELECT tenant_id, status, expected_size,
                   expected_sha256, actual_sha256
            FROM upload_sessions
            WHERE upload_id = ?
            """,
            (rs, row) -> new ExistingUpload(
                rs.getString("tenant_id"),
                rs.getString("status"),
                rs.getLong("expected_size"),
                rs.getString("expected_sha256"),
                rs.getString("actual_sha256")
            ),
            uploadId
        );
        if (rows.isEmpty() ||
                !rows.get(0).tenantId().equals(tenantId)) {
            // Không xác nhận một ID thuộc tenant khác có tồn tại.
            throw new UploadNotFoundException();
        }

        ExistingUpload previous = rows.get(0);
        if (previous.expectedSize() != expectedSize
                || !previous.expectedSha256()
                    .equalsIgnoreCase(expectedSha256)) {
            throw new UploadIdConflictException();
        }

        if ("READY".equals(previous.status())) {
            return new BeginUploadResult(
                false,
                new UploadReceipt(
                    uploadId, "READY",
                    previous.expectedSize(),
                    previous.actualSha256()
                )
            );
        }
        // Cùng ID nhưng RECEIVING/FAILED/CLEANING/ABORTED:
        // không cho request khác PUT đè lên phiên cũ.
        throw new UploadInProgressException();
    }

    @Transactional
    public int markReady(
            UUID uploadId, String tenantId, String actualSha256) {
        return jdbc.update(
            """
            UPDATE upload_sessions
            SET status = 'READY',
                actual_sha256 = ?,
                ready_at = clock_timestamp(),
                updated_at = clock_timestamp()
            WHERE upload_id = ?
              AND tenant_id = ?
              AND status = 'RECEIVING'
              AND expires_at > clock_timestamp()
            """,
            actualSha256, uploadId, tenantId
        );
    }

    @Transactional
    public int markFailed(
            UUID uploadId, String tenantId, String safeCode) {
        return jdbc.update(
            """
            UPDATE upload_sessions
            SET status = 'FAILED',
                last_error_code = ?,
                updated_at = clock_timestamp()
            WHERE upload_id = ? AND tenant_id = ?
              AND status = 'RECEIVING'
            """,
            safeCode, uploadId, tenantId
        );
    }
}
~~~

**Tại sao begin và markReady là hai transaction riêng?** Nếu giữ một DB transaction mở suốt thời gian S3 PUT, một upload hàng trăm MB có thể chiếm connection và lock quá lâu. Tách ra giúp DB không bị giữ khóa vì network I/O, nhưng tạo ra **RECEIVING/orphan window** cần cleanup.

**Lưu ý thực thi:** **UploadSessionStore** là một Spring bean khác **FileUploadService**; gọi method qua Spring proxy để **@Transactional** có hiệu lực. **begin()** commit trước khi service bắt đầu PutObject. Trong một transaction khác, PostgreSQL xử lý unique constraint khi hai clients đồng thời dùng cùng uploadId.

### 7.3. Idempotency contract tránh dữ liệu bị ghi chồng

Nếu client retry UUID đã READY với **cùng size và expected SHA-256**, **begin()** trả receipt cũ và không gọi S3. Nếu cùng UUID nhưng checksum/size khác, trả conflict. Trường **expected_sha256** được chuẩn hóa từ client để hỗ trợ so sánh payload, nhưng bản thân client **không đáng tin về nội dung tệp**; server phải tính và đối chiếu checksum thực.

Nếu row còn FAILED, RECEIVING hoặc CLEANING, application **không** tự PUT lại cùng key. Cách chọn này làm retry trở nên rõ: client có thể hỏi trạng thái hiện tại, đợi cleanup và tạo **uploadId mới**. Để hỗ trợ resumable upload thực sự, cần một protocol khác có part numbers/offset/version và fencing.

## 8. Application service và controller: ba commit boundaries

### 8.1. Service không mở một transaction bao trùm S3

~~~java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.core.exception.SdkException;

@Service
class FileUploadService {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private static final Pattern SHA256 =
        Pattern.compile("[0-9a-fA-F]{64}");

    private final UploadSessionStore sessions;
    private final ObjectStorageGateway objects;

    FileUploadService(
            UploadSessionStore sessions,
            ObjectStorageGateway objects) {
        this.sessions = sessions;
        this.objects = objects;
    }

    public UploadReceipt upload(
            UUID uploadId,
            String authenticatedTenant,
            MultipartFile file,
            String expectedSha256) {

        if (file.isEmpty()) {
            throw new IllegalArgumentException(
                "Upload must not be empty"
            );
        }
        if (file.getSize() > MAX_BYTES) {
            throw new UploadTooLargeException();
        }
        if (expectedSha256 == null ||
                !SHA256.matcher(expectedSha256).matches()) {
            throw new IllegalArgumentException(
                "Invalid SHA-256 format"
            );
        }

        BeginUploadResult began = sessions.begin(
            uploadId, authenticatedTenant, file.getSize(),
            expectedSha256.toLowerCase(java.util.Locale.ROOT)
        );
        if (!began.created()) {
            return began.alreadyReady();
        }

        String key = UploadSessionStore.keyFor(uploadId);
        String actualSha256;
        try {
            actualSha256 = objects.putAndSha256(key, file);
        } catch (IOException | SdkException transportFailure) {
            // PUT outcome có thể đã được storage commit,
            // dù caller chỉ thấy timeout/connection reset.
            bestEffortMarkFailed(
                uploadId, authenticatedTenant, "STORAGE_UNCONFIRMED"
            );
            throw new UploadStorageUnavailableException(
                transportFailure
            );
        }

        if (!actualSha256.equalsIgnoreCase(expectedSha256)) {
            bestEffortMarkFailed(
                uploadId, authenticatedTenant, "CHECKSUM_MISMATCH"
            );
            // Object có thể tồn tại, cleaner sẽ xử lý sau.
            throw new ChecksumMismatchException();
        }

        int changed = sessions.markReady(
            uploadId, authenticatedTenant, actualSha256
        );
        if (changed != 1) {
            // Cleaner có thể đã claim, deadline có thể đã hết.
            // Không được trả READY nếu DB không ghi nhận.
            throw new UploadNotFinalizedException();
        }
        return new UploadReceipt(
            uploadId, "READY", file.getSize(), actualSha256
        );
    }

    private void bestEffortMarkFailed(
            UUID id, String tenant, String safeCode) {
        try {
            sessions.markFailed(id, tenant, safeCode);
        } catch (RuntimeException databaseUnavailable) {
            // Production: metric/structured log đã redacted.
            // Row có thể còn RECEIVING, cleanup dùng timeout/retry.
        }
    }
}
~~~

**Ba ranh giới tách biệt:** **(1)** INSERT RECEIVING commit, **(2)** storage PutObject hoàn thành hoặc outcome không rõ, **(3)** UPDATE READY commit. Chúng không cùng một ACID transaction.

Nếu **markReady()** ném exception vì PostgreSQL unavailable, object có thể đã tồn tại và row vẫn RECEIVING. Client nhận lỗi server/timeout, nhưng **cleanup hoặc reconciliation** phải dọn trạng thái sau khi DB phục hồi.

### 8.2. Controller có authentication và tenant scoping

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/v1/uploads")
class UploadController {
    private final FileUploadService uploads;

    UploadController(FileUploadService uploads) {
        this.uploads = uploads;
    }

    @PreAuthorize("hasAuthority('SCOPE_files.write')")
    @PostMapping(consumes = "multipart/form-data")
    ResponseEntity<UploadReceipt> upload(
            @RequestParam("uploadId") UUID uploadId,
            @RequestParam("sha256") String sha256,
            @RequestPart("file") MultipartFile file,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant identity required"
            );
        }

        UploadReceipt receipt = uploads.upload(
            uploadId, tenant, file, sha256
        );
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(receipt);
    }
}
~~~

Đây là contract HTTP cho ví dụ học tập. Mỗi request mang **uploadId client-generated UUID** và **SHA-256 client dự kiến**; server tự băm bytes, không tin client tuyệt đối. **tenant_id** được lấy từ **Jwt principal đã qua Spring Security**, không phải từ multipart field hoặc header do client tùy ý đặt.

**@PreAuthorize** chỉ hoạt động khi method security được bật và đi qua Spring proxy phù hợp. Spring Security phải cấu hình resource server/filter chain, handler 401/403 và authentication. Trong test chính, có thể dựng principal giả bằng **spring-security-test jwt()** để tập trung kiểm tra storage/DB; nó **không** kiểm tra chữ ký JWT thật, cần test xác thực riêng khi scope yêu cầu.

### 8.3. Không phản chiếu storage exception cho client

Một error mapping gợi ý:

| Trường hợp | HTTP status | code | Nội dung công khai |
|---|---:|---|---|
| Thiếu/invalid JWT | **401** | AUTHENTICATION_REQUIRED | Authentication required |
| JWT hợp lệ thiếu scope/tenant claim | **403** | ACCESS_DENIED | Access denied |
| Missing file/hash sai định dạng | **400** | INVALID_UPLOAD_REQUEST | Upload request invalid |
| File vượt max size | **413** | UPLOAD_TOO_LARGE | Upload exceeds permitted size |
| Cùng UUID đang upload | **409** | UPLOAD_IN_PROGRESS | Upload not finalized |
| Cùng UUID khác checksum/size | **409** | UPLOAD_ID_CONFLICT | Upload ID already used |
| Checksum không trùng | **422** | CHECKSUM_MISMATCH | Content checksum mismatch |
| Storage timeout hoặc availability lỗi | **503** | STORAGE_UNAVAILABLE | Storage temporarily unavailable |
| READY transition thất bại | **409/503** theo phân loại | UPLOAD_NOT_FINALIZED | Upload not finalized |
| Tìm receipt khác tenant | **404** | UPLOAD_NOT_FOUND | Resource not found |

**Không đưa** S3 endpoint, bucket private, access key, object key, JWT, SQL stack trace hoặc raw original filename vào public error body. Khi REST endpoint cần Problem Details có thể sử dụng **application/problem+json** theo RFC 9457. Status 409/503 cho READY transition cần được phân loại cụ thể: 0 updated rows do state conflict khác với JDBC exception do DB unavailable.

### 8.4. Giới hạn upload ở HTTP ingress

Đối với Spring MVC servlet multipart:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 22MB
~~~

Những giá trị chỉ minh họa. Nên có **giới hạn tại reverse proxy/gateway**, servlet parser, application service và storage policy; nếu file quá lớn bị chặn **trước khi controller chạy**, exception có thể thuộc servlet/MVC exception resolver khác với **UploadTooLargeException** của service.

Khi file có thể rất lớn, stream/read traffic vẫn tiêu tốn CPU, socket, disk spool và network. Chỉ kiểm tra **file.getSize()** sau khi multipart parser đã lưu file tạm không ngăn hoàn toàn DoS trong tầng ingress.

### 8.5. Tiến trình không phải antivirus/content scanning

Một file PDF/ảnh có thể vượt validation sơ khai nhưng chứa payload nguy hiểm. Nếu sản phẩm yêu cầu antivirus, hãy bổ sung trạng thái **STORED_UNSCANNED / SCANNING / READY / QUARANTINED**. Download chỉ được cấp khi scan pass, và test phải kiểm tra virus test fixture an toàn cùng scan worker/queue. Ví dụ này **READY ngay sau PUT + hash** là hợp đồng minh họa cho môi trường không có yêu cầu scan.

## 9. Cleanup worker: claim, delete, mark và retry

### 9.1. Vì sao không chạy DELETE cho mọi row cũ?

Một cron đơn giản thường trông như:

~~~java
for (UploadSession row : findOlderThanOneHour()) {
    s3.deleteObject(row.objectKey());
    database.delete(row.uploadId());
}
~~~

Nếu query không lọc trạng thái, nó có thể xóa **READY**. Nếu hai workers chạy song song, cả hai có thể xử lý cùng một session. Nếu object store trả timeout sau khi đã xóa, xóa row DB ngay sẽ làm mất khả năng truy vết. Nếu request vẫn đang PUT dù **expires_at** đã qua, object có thể xuất hiện trở lại sau DELETE.

**Chiến lược tốt hơn:** Claim một phiên qua **UPDATE có điều kiện trong PostgreSQL**, thực hiện storage DELETE ngoài transaction, sau ACK mới đánh dấu **ABORTED**. Có lease để worker khác reclaim khi cleaner crash; có reconciliation cho late writes.

### 9.2. Claim bằng FOR UPDATE SKIP LOCKED

~~~sql
WITH eligible AS (
    SELECT upload_id
    FROM upload_sessions
    WHERE (
        status IN ('RECEIVING', 'FAILED')
        AND expires_at <= clock_timestamp()
    ) OR (
        status = 'CLEANING'
        AND cleanup_lease_until < clock_timestamp()
    )
    ORDER BY expires_at, upload_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE upload_sessions AS u
SET status = 'CLEANING',
    cleanup_owner = :worker_id,
    cleanup_lease_until =
        clock_timestamp() + (:lease_seconds * INTERVAL '1 second'),
    cleanup_generation = cleanup_generation + 1,
    updated_at = clock_timestamp()
FROM eligible
WHERE u.upload_id = eligible.upload_id
RETURNING
    u.upload_id,
    u.object_key,
    u.cleanup_generation;
~~~

Đây là SQL PostgreSQL với named parameters; cần bind bằng **NamedParameterJdbcTemplate**. Statement này phải được gọi trong transaction ngắn, commit trước khi S3 DELETE.

### 9.3. Cleaner repository thật

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

record CleanupClaim(
    UUID uploadId,
    String objectKey,
    long generation
) {}

@Repository
class UploadCleanupStore {
    private final NamedParameterJdbcTemplate jdbc;

    UploadCleanupStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public List<CleanupClaim> claim(
            String workerId, int batchSize, int leaseSeconds) {
        if (batchSize < 1 || batchSize > 100 ||
                leaseSeconds < 1) {
            throw new IllegalArgumentException(
                "Invalid cleanup parameters"
            );
        }
        return jdbc.query(
            """
            WITH eligible AS (
                SELECT upload_id
                FROM upload_sessions
                WHERE
                    (status IN ('RECEIVING','FAILED')
                     AND expires_at <= clock_timestamp())
                    OR
                    (status = 'CLEANING'
                     AND cleanup_lease_until < clock_timestamp())
                ORDER BY expires_at, upload_id
                FOR UPDATE SKIP LOCKED
                LIMIT :batchSize
            )
            UPDATE upload_sessions AS u
            SET status = 'CLEANING',
                cleanup_owner = :workerId,
                cleanup_lease_until = clock_timestamp()
                    + (:leaseSeconds * INTERVAL '1 second'),
                cleanup_generation = cleanup_generation + 1,
                updated_at = clock_timestamp()
            FROM eligible
            WHERE u.upload_id = eligible.upload_id
            RETURNING u.upload_id, u.object_key,
                      u.cleanup_generation
            """,
            Map.of(
                "workerId", workerId,
                "batchSize", batchSize,
                "leaseSeconds", leaseSeconds
            ),
            (rs, index) -> new CleanupClaim(
                rs.getObject("upload_id", UUID.class),
                rs.getString("object_key"),
                rs.getLong("cleanup_generation")
            )
        );
    }

    @Transactional
    public int markAborted(
            String workerId, CleanupClaim claim) {
        return jdbc.update(
            """
            UPDATE upload_sessions
            SET status = 'ABORTED',
                cleanup_owner = NULL,
                cleanup_lease_until = NULL,
                updated_at = clock_timestamp()
            WHERE upload_id = :uploadId
              AND status = 'CLEANING'
              AND cleanup_owner = :workerId
              AND cleanup_generation = :generation
            """,
            Map.of(
                "uploadId", claim.uploadId(),
                "workerId", workerId,
                "generation", claim.generation()
            )
        );
    }
}
~~~

Trong ví dụ, **cleanup_generation** là fencing token ở **PostgreSQL status update**. Worker cũ không được ghi đè trạng thái từ claim mới. Nó **không** thể đảo ngược một lệnh S3 DELETE đã gửi ra ngoài.

### 9.4. Worker thực hiện DELETE ngoài JDBC transaction

~~~java
import java.util.UUID;

import org.springframework.stereotype.Component;
import software.amazon.awssdk.core.exception.SdkException;

@Component
class StaleUploadCleaner {
    private final UploadCleanupStore claims;
    private final ObjectStorageGateway storage;
    private final String workerId =
        "cleanup-" + UUID.randomUUID();

    StaleUploadCleaner(
            UploadCleanupStore claims,
            ObjectStorageGateway storage) {
        this.claims = claims;
        this.storage = storage;
    }

    public int runOneBatch() {
        int markedAborted = 0;
        for (CleanupClaim claim :
                claims.claim(workerId, 10, 90)) {
            try {
                // S3 I/O sau khi transaction claim đã commit.
                storage.deleteObject(claim.objectKey());
                markedAborted +=
                    claims.markAborted(workerId, claim);
            } catch (SdkException storageProblem) {
                // DELETE chưa được xác nhận; lease hết
                // cho phép reclaim/retry.
                // Production: metric/log mã lỗi đã redacted.
            } catch (RuntimeException databaseProblem) {
                // DELETE có thể đã thành công nhưng DB mark lỗi.
                // Retry DELETE vẫn cần an toàn/idempotent.
                // Production: alert, không nuốt lỗi vô hạn.
            }
        }
        return markedAborted;
    }
}
~~~

Nếu **markAborted** trả 0 nghĩa là lease/owner/generation đã thay đổi; không được báo một thành công đã được DB ghi nhận. Worker có thể tính metric riêng về **DeleteObject ACK** và **markAborted committed**, không trộn hai bước.

Trong ví dụ, batch 10 và lease 90 giây chỉ có tính minh họa. Đối với storage timeout lớn, batch được xử lý tuần tự có thể làm các claims cuối **hết lease trước lúc được DELETE**. Cần cấu hình timeout, batch size, concurrency/backpressure hoặc lease renewal có điều kiện theo workload thật.

### 9.5. Scheduler có thể bật/tắt theo môi trường

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.upload.cleanup-enabled",
    havingValue = "true"
)
class UploadCleanupSchedule {
    private final StaleUploadCleaner cleaner;

    UploadCleanupSchedule(StaleUploadCleaner cleaner) {
        this.cleaner = cleaner;
    }

    @Scheduled(fixedDelay = 60_000)
    void tick() {
        cleaner.runOneBatch();
    }
}
~~~

Ứng dụng phải bật **@EnableScheduling** ở cấu hình phù hợp khi muốn job chạy. Trong integration test, đặt **app.upload.cleanup-enabled=false** để có thể chủ động gọi **runOneBatch()**, không để cron bất ngờ dọn fixture trong lúc test đang assert.

### 9.6. Cleanup DELETE là idempotent đến mức nào?

Đối với unversioned object bucket, DeleteObject một key đã không có thường được coi là thành công/no-op theo S3 semantics. Nhưng:

- Bucket có **versioning** có thể tạo **delete marker** thay vì xóa mọi versions.
- Object Lock/legal hold có thể ngăn xóa version thật.
- IAM/storage permissions có thể từ chối DELETE.
- Writer cũ có thể tạo lại object sau khi cleaner đã xóa.
- Repeated DELETE không giúp giải quyết dữ liệu ngoài prefix/bucket đang quản lý.

Do đó, test trên MinIO unversioned bucket **không tự chứng minh** lifecycle, versioning hoặc compliance semantics của AWS S3 production.

## 10. Race giữa upload hoàn tất và cleanup

### 10.1. Hai transaction cạnh tranh hợp lệ

Tại một thời điểm phiên RECEIVING đã quá hạn. Có hai workers:

~~~text
Uploader:
  đã PutObject thành công
  UPDATE status=READY WHERE status=RECEIVING

Cleaner:
  UPDATE status=CLEANING
  WHERE status=RECEIVING AND expires_at<=now
~~~

Do cả hai UPDATE trên cùng row PostgreSQL, chỉ một đường chuyển trạng thái được commit trước; các điều kiện **WHERE status=...** ngăn việc cả READY và CLEANING cùng thắng:

- Uploader markReady trước khi hết hạn và trước cleaner claim → READY; cleaner không claim.
- Cleaner claim trước → CLEANING; uploader markReady trả 0 và không được trả receipt READY.
- Nếu session đã hết hạn, **markReady** trong ví dụ từ chối ngay cả khi cleaner chưa chạy; cleanup vẫn có thể xử lý sau.

**Không** viết logic **SELECT status; if status != READY then delete** tách rời không khóa/condition, vì status có thể đổi giữa SELECT và DELETE.

### 10.2. Nhưng object key còn có một race ngoài PostgreSQL

~~~mermaid
sequenceDiagram
    participant U as Upload worker A
    participant C as Cleaner B
    participant DB as PostgreSQL
    participant S as Object store
    U->>DB: Session RECEIVING, hết hạn
    U->>S: PutObject bắt đầu (mạng rất chậm)
    C->>DB: Claim CLEANING COMMIT
    C->>S: DeleteObject key
    S-->>C: DELETE ACK (key không có)
    C->>DB: Mark ABORTED COMMIT
    S-->>U: PutObject ACK muộn, tạo object
    U->>DB: markReady WHERE status=RECEIVING
    DB-->>U: 0 rows
    Note over S,DB: ABORTED trong DB nhưng object vẫn tồn tại
~~~

Đây là **late PUT orphan**. Lease/conditional DB UPDATE đã ngăn database đánh dấu READY sai, nhưng **không ngăn một in-flight S3 request hoàn tất sau DeleteObject**. Vì object storage không cùng DB transaction, muốn dọn triệt để cần thêm **reconciliation và lifecycle policy**.

### 10.3. Những cách giảm rủi ro late PUT

1. **Đặt expiry dài hơn deadline network hợp lý** và sử dụng heartbeat/progress nếu upload có thể rất dài. Không để cleaner claim chỉ vì một đồng hồ tùy ý.
2. **Không cho retry ghi chồng cùng key** khi session đã FAILED/CLEANING/ABORTED.
3. **Dùng key riêng theo attempt** nếu protocol hỗ trợ retry/resume; không tái sử dụng object key của phiên đã bị hủy.
4. **Quản lý presigned URL expiry**: cleaner nên bắt đầu sau khi URL hết hạn cộng grace; nhưng upload đã được chấp nhận trước expiry vẫn có thể đang chạy.
5. **Reconciliation sau grace**: list/inventory các objects có key thuộc upload namespace, đối chiếu DB, xóa những object có session ABORTED/FAILED quá hạn và không được bảo vệ bởi policy khác.
6. **S3 lifecycle/AbortIncompleteMultipartUpload** như một lớp thu gom cuối cùng, không thay cho state machine hoặc quyền truy cập.

**Không tuyên bố một lần DELETE ACK nghĩa là object sẽ không thể xuất hiện sau đó.** Đó là một bảo đảm không thể suy ra chỉ từ lease và SQL conditional update.

### 10.4. Orphan reconciliation khác stale-session cleanup

**Stale-session cleanup** khởi đi từ row DB chưa READY và muốn dọn object key được ghi trong row. **Orphan reconciliation** có thể khởi đi từ danh sách object storage rồi hỏi database:

~~~text
For each object under private-uploads/:
  parse UUID từ key do server quản lý
  DB row READY?          → Giữ, alert nếu bytes/checksum sai
  DB row RECEIVING?      → Chỉ xử lý khi đã quá hạn/grace và không có lease hợp lệ
  DB row CLEANING?       → Không can thiệp vào cleanup còn lease, có thể retry sau
  DB row FAILED/ABORTED? → Candidate; age/grace + policy quyết định DELETE
  DB row không tồn tại?  → Orphan candidate, audit rồi dọn sau grace
~~~

Reconciler phải **paginate ListObjectsV2/object inventory**, giới hạn rate, phân quyền bucket/prefix và hiểu key versioning. Cần đọc lại DB/verify state sát lúc delete; nếu object key được tái sử dụng cho upload mới thì “row không tồn tại” từ một lần query cũ **không đủ** để xóa an toàn. Mẫu của bài dùng key UUID bất biến, không tái sử dụng sau ABORTED.

### 10.5. Ngăn xóa nhầm READY bằng điều kiện database

Từ SQL cleanup mục 9, chỉ các row **RECEIVING/FAILED hết hạn** hoặc **CLEANING lease đã hết** mới có thể được claim. Row READY **không** hợp điều kiện, kể cả **expires_at** cũ.

Trong test, ta có thể cố tình đặt **expires_at** của một row READY về quá khứ rồi gọi cleaner. **Đối tượng READY vẫn phải tồn tại cả trong DB và MinIO**. Đó là bằng chứng mạnh hơn việc chỉ assert số row đã claim bằng 0 trong một mock repository.

## 11. Khác biệt giữa HTTP timeout, storage timeout và kết quả không chắc chắn

### 11.1. Client mất kết nối không đồng nghĩa server đã dừng

Một request có thể:

~~~text
Client gửi đủ bytes
Proxy timeout sau 30 giây và trả 504
Upload API vẫn đang PutObject hoặc đang finalize
S3 ACK và DB READY sau khi proxy đã đóng kết nối
~~~

Client phải **không** suy diễn 504 là upload chưa có. Hợp đồng nên cung cấp **GET status theo uploadId**, hoặc lặp lại operation với idempotency key **giữ nguyên**. Nếu request trước đã READY, retry có thể trả cùng receipt; nếu còn RECEIVING, client backoff rồi kiểm tra lại.

### 11.2. Storage PutObject timeout là ambiguous outcome

Một TCP timeout trong lúc chờ S3 response có thể có hai lịch:

~~~text
Lịch A:
  PUT không được object store ghi hoàn chỉnh
  SDK ném exception, object không tồn tại

Lịch B:
  Object store đã nhận/commit bytes
  ACK bị mất hoặc quá muộn
  SDK ném exception, object vẫn tồn tại
~~~

Test cần xử lý **cả hai kết quả có thể**, không bắt cứng rằng timeout đồng nghĩa HEAD 404. App ghi FAILED/RECEIVING với error code an toàn, sau timeout/grace có cleanup/reconciliation. Nếu phù hợp có thể HEAD với checksum để quyết định recovery, nhưng **HEAD ở một thời điểm** không khóa được PUT đang chạy và không thay state fencing.

### 11.3. Database timeout sau storage ACK

Khi **markReady** không thành công vì DB unavailable:

~~~text
S3 object: có thể đã tồn tại đầy đủ
DB upload_sessions: RECEIVING
HTTP response: 5xx/timeout
~~~

Một callback try/catch không thể biến thao tác PUT đã thành công thành “chưa từng xảy ra”. Có thể sử dụng **compensating DeleteObject** nếu chính sách phù hợp, nhưng DELETE cũng có thể timeout/được ACK muộn. Do đó durable cleanup + audit/retry vẫn quan trọng.

### 11.4. Không gọi retry S3 vô hạn

Nếu một sync upload service retry PutObject nhiều lần trên cùng key, object có thể bị overwrite; dưới bucket versioning, các versions cũ có thể vẫn tồn tại và chiếm dung lượng. Retry cần deadline, backoff, checksum, request ID và khả năng xác minh nếu outcome mơ hồ.

Với thiết kế của bài, **client retry sau khi READY** không gọi PutObject nữa; **client retry khi RECEIVING** nhận 409, đợi kết thúc hoặc dùng phiên mới theo policy. Đó là một quyết định đơn giản, tránh cho hai uploader đồng thời ghi vào một key.

### 11.5. Các mã HTTP không nói hết trạng thái upload

| Quan sát client | Có thể thực tế là | Cách xác minh |
|---|---|---|
| HTTP 201 và receipt READY | DB commit READY, storage PUT đã ACK | Readback DB + HEAD/GET bytes |
| HTTP 409 IN_PROGRESS | Có request trước chưa chốt | GET status có auth, retry/backoff |
| HTTP 422 CHECKSUM_MISMATCH | S3 đã nhận bytes sai checksum | DB FAILED và cleanup phải xử lý |
| HTTP 503 STORAGE_UNAVAILABLE | S3 chưa nhận hoặc ACK mất | Không suy ra object vắng; cleanup/reconcile |
| HTTP 504 từ proxy | App có thể vẫn hoàn thành | Status lookup theo uploadId |
| HTTP 200 từ HEAD S3 | Object hiện tồn tại ở key/version đang đọc | Chưa chứng minh metadata READY/authorized |
| S3 HEAD 404 | Object hiện không tìm thấy theo request | Chưa chứng minh PUT muộn không xuất hiện |

**Chỉ public API status có authentication/tenant scope** mới là nguồn trả lời trạng thái hợp lệ cho client. Không cấp bucket ListObjects cho client để tự dò key hoặc đoán tenant khác.

## 12. S3 multipart upload: parts không phải object hoàn chỉnh

### 12.1. Giao thức S3 multipart

Với object lớn, S3-compatible storage có thể cung cấp luồng:

~~~text
CreateMultipartUpload(bucket, key)
  → storageUploadId = UPLOAD-S3-XYZ
UploadPart(partNumber=1, uploadId=UPLOAD-S3-XYZ, bytes...)
UploadPart(partNumber=2, uploadId=UPLOAD-S3-XYZ, bytes...)
...
CompleteMultipartUpload(uploadId, completedParts)
  → object được hoàn tất tại key
~~~

Hoặc nếu người dùng hủy:

~~~text
AbortMultipartUpload(uploadId=UPLOAD-S3-XYZ)
  → thu hồi những parts chưa complete theo semantics provider
~~~

**S3 storage uploadId** do object storage cấp khác với **uploadId/idempotency UUID** của business API. Nên lưu mapping trong metadata và kiểm tra ownership; không lấy một S3 uploadId bất kỳ do client gửi để abort phiên của tenant khác.

### 12.2. Vì sao chỉ DeleteObject là không đủ?

Những parts đã upload nhưng chưa **CompleteMultipartUpload** thường chưa xuất hiện dưới key như một object hoàn chỉnh. Một lệnh **DeleteObject(bucket,key)** không thay thế **AbortMultipartUpload(bucket,key,uploadId)** để dọn parts dở dang.

| Trạng thái storage | GET/HEAD object? | Cleanup cần |
|---|---|---|
| Chưa CreateMultipartUpload | Không có | Không cần abort |
| Đã create, upload part 1/2 | Chưa có object hoàn chỉnh | **AbortMultipartUpload** |
| Đã upload đủ parts, chưa complete | Chưa có object hoàn chỉnh | Complete hoặc abort theo policy |
| Complete acknowledged | Object tồn tại | Nếu rollback business, DeleteObject/version-aware cleanup |
| Complete timeout | Outcome không chắc chắn | HEAD/metadata/version + multipart state, retry/reconcile |
| Abort timeout | Parts có thể đang được upload | Retry abort, kiểm tra/list multipart uploads sau grace |

### 12.3. AWS SDK v2: abort một multipart upload

~~~java
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.AbortMultipartUploadRequest;

void abortMultipart(
        S3Client s3,
        String bucket,
        String key,
        String s3UploadId) {
    s3.abortMultipartUpload(
        AbortMultipartUploadRequest.builder()
            .bucket(bucket)
            .key(key)
            .uploadId(s3UploadId)
            .build()
    );
}
~~~

Trong AWS S3, **parts đang upload đồng thời với Abort** có thể vẫn hoàn tất; cần bảo đảm tất cả in-flight UploadPart đã kết thúc và có thể phải gọi abort lại để dọn hết parts. Đừng xem một Abort ACK là bảo đảm không còn byte rác nếu client vẫn giữ quyền PUT parts.

### 12.4. Multipart ETag và checksum

Một object được CompleteMultipartUpload có ETag có thể không tương đương MD5 của file nguyên vẹn. ETag chịu ảnh hưởng của multipart, encryption, implementation và cách checksum được tính. Khi test đúng nội dung, nên đọc lại bytes hoặc dùng checksum API phù hợp với provider, đối chiếu **SHA-256 của toàn bộ nội dung** theo contract.

Một test chỉ assert **ETag != null** chưa chứng minh các part được sắp đúng thứ tự hoặc không bị cắt.

### 12.5. Hành vi xóa file đã complete

Nếu bucket có versioning, DeleteObject không có versionId có thể tạo **delete marker** nhưng các object versions cũ vẫn tồn tại và vẫn tính phí. Nếu có legal hold/Object Lock, có thể không được xóa dữ liệu trong thời hạn.

Do đó, khi yêu cầu GDPR/data retention, phải phân biệt **ẩn object qua delete marker** với **xóa các versions vĩnh viễn** theo quyền, chính sách và nghĩa vụ pháp lý. Test unversioned MinIO chỉ kiểm chứng một subset của semantics đó.

### 12.6. Lifecycle rules cho parts chưa complete

S3-compatible object storage có thể hỗ trợ lifecycle policy kiểu **AbortIncompleteMultipartUpload** sau số ngày nhất định. Đây là một safety net nếu ứng dụng/worker chết lâu. Không thay cho:

- DB state về phiên upload.
- Quyền truy cập của người dùng.
- Abort sau khi user hủy theo SLA.
- Metrics về incomplete multipart và chi phí storage.
- Reconciliation cho object đã complete nhưng metadata không READY.

## 13. Direct-to-storage và presigned URL

### 13.1. Hai mô hình upload

<table>
<tr><th>Đường đi</th><th>Ưu điểm</th><th>Rủi ro/kiểm thử</th></tr>
<tr><td>Client → Spring MVC → S3</td><td>Server quản lý xác thực, checksum, bytes và workflow</td><td>App chịu băng thông, spool disk và timeout; cần test end-to-end qua API</td></tr>
<tr><td>Client → S3 bằng presigned URL, rồi gọi API complete</td><td>Giảm băng thông qua app, hỗ trợ upload lớn/chunks</td><td>URL hết hạn, scope/method/key, upload dở, client không finalize, late PUT, cleanup orphan</td></tr>
</table>

Với presigned URL, service thường:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as PostgreSQL
    participant S as Object store
    C->>A: POST /uploads/init
    A->>DB: INSERT INITIATED + object key
    DB-->>A: COMMIT
    A-->>C: Presigned PUT URL + uploadId + expiry
    C->>S: PUT bytes qua URL được ký
    S-->>C: Storage ACK (có thể mất)
    C->>A: POST /uploads/{id}/complete
    A->>S: HEAD/checksum/size
    S-->>A: Object metadata
    A->>DB: UPDATE READY nếu state/lease hợp lệ
    DB-->>A: COMMIT
    A-->>C: READY receipt
~~~

### 13.2. URL được ký không phải quyền không giới hạn

Presigned URL là một **capability bearer URL**: ai có URL có thể thực hiện request trong phạm vi chữ ký cho đến khi hết hiệu lực hoặc policy khác ngăn. Cần:

- TTL ngắn và phù hợp kích thước upload.
- Chỉ cho phép **method, bucket, key** dự định.
- Ràng buộc Content-Type/checksum/size bằng những cơ chế provider thực sự hỗ trợ; đừng tin rằng URL tự giới hạn size nếu chưa cấu hình điều kiện tương ứng.
- Không log URL có query signature trong frontend analytics, server logs hoặc traces.
- Không phát URL download cho object chưa READY/đã quarantine hoặc tenant không có quyền.
- Xác định cách revoke/cancel URL; một URL đã ký **có thể vẫn dùng được** đến lúc expiry nếu không có policy/key invalidation phù hợp.

### 13.3. Upload đã hết URL hạn vẫn có thể đang chạy

Một PUT được object store chấp nhận trước thời điểm hết hạn URL có thể tiếp tục thực hiện khi URL hết hạn trong lúc truyền. Đây là một lý do phải có **grace + reconciliation**; không tự dọn ngay khi đồng hồ qua mốc expiry mà nghĩ mọi PUT đã dừng.

Đối với presigned multipart, các UploadPart URLs có thời hạn và S3 multipart uploadId tồn tại độc lập; backend cần quản lý cả hai.

### 13.4. Complete endpoint phải xác minh trạng thái thật

Không chỉ tin client gửi:

~~~json
{"uploadId":"...","completed":true}
~~~

Backend phải kiểm tra:

1. Session thuộc tenant/owner đã xác thực và còn ở state có thể finalize.
2. Object key đúng theo metadata server-generated.
3. Storage HEAD/GET/checksum/part completion phù hợp.
4. Size, expected content hash và content policy thỏa hợp đồng.
5. DB **UPDATE READY** có condition để cleanup không thể đồng thời chuyển CLEANING.

Nếu HEAD xác nhận object nhưng service crash trước DB commit, state vẫn không READY và cleanup/reconciliation xử lý sau. Không đưa URL GET cho file chỉ dựa trên tín hiệu **client báo uploaded=true**.

### 13.5. Quyết định retry resumable rõ ràng

Một ứng dụng cho phép resume phải lưu:

- Upload session ID và **generation/attempt ID**.
- Những part numbers/offsets đã được storage ACK, checksum/ETag của từng part.
- S3 uploadId và key do backend quản lý.
- Tình trạng complete/abort đang chạy; không cho hai finalizers cùng thắng.
- TTL, quota và quyền tenant khi client reconnect.

Nếu dùng protocol **tus**, test cần theo đúng **HEAD offset**, **PATCH offset**, **Upload-Offset**, **Upload-Length** và concurrency semantics của implementation. Không chỉ thêm endpoint PATCH rồi gọi là resumable khi chưa kiểm tra offset mismatch, replay chunks và finish race.

## 14. Error handler và SecurityFilterChain cho HTTP integration test

### 14.1. Problem Details không lộ exception kỹ thuật

Một **@RestControllerAdvice** minh họa:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class UploadErrorAdvice {

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ProblemDetail> invalid(
            IllegalArgumentException ex) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "Invalid upload request", "INVALID_UPLOAD_REQUEST"
        );
    }

    @ExceptionHandler(UploadTooLargeException.class)
    ResponseEntity<ProblemDetail> tooLarge(UploadTooLargeException ex) {
        return problem(
            HttpStatus.PAYLOAD_TOO_LARGE,
            "Upload exceeds permitted size", "UPLOAD_TOO_LARGE"
        );
    }

    @ExceptionHandler(ChecksumMismatchException.class)
    ResponseEntity<ProblemDetail> checksum(ChecksumMismatchException ex) {
        return problem(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "Content checksum mismatch", "CHECKSUM_MISMATCH"
        );
    }

    @ExceptionHandler(UploadInProgressException.class)
    ResponseEntity<ProblemDetail> inProgress(
            UploadInProgressException ex) {
        return problem(
            HttpStatus.CONFLICT,
            "Upload not finalized", "UPLOAD_IN_PROGRESS"
        );
    }

    @ExceptionHandler(UploadIdConflictException.class)
    ResponseEntity<ProblemDetail> idConflict(
            UploadIdConflictException ex) {
        return problem(
            HttpStatus.CONFLICT,
            "Upload ID already used", "UPLOAD_ID_CONFLICT"
        );
    }

    @ExceptionHandler(UploadNotFinalizedException.class)
    ResponseEntity<ProblemDetail> stateConflict(
            UploadNotFinalizedException ex) {
        return problem(
            HttpStatus.CONFLICT,
            "Upload not finalized", "UPLOAD_NOT_FINALIZED"
        );
    }

    @ExceptionHandler(UploadNotFoundException.class)
    ResponseEntity<ProblemDetail> hidden(UploadNotFoundException ex) {
        return problem(
            HttpStatus.NOT_FOUND,
            "Resource not found", "UPLOAD_NOT_FOUND"
        );
    }

    @ExceptionHandler(UploadStorageUnavailableException.class)
    ResponseEntity<ProblemDetail> unavailable(
            UploadStorageUnavailableException ex) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Storage temporarily unavailable", "STORAGE_UNAVAILABLE"
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status,
            String safeDetail,
            String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, safeDetail);
        body.setProperty("code", code);
        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Lỗi thiếu multipart part, vượt giới hạn của servlet parser hoặc không đọc được request body có thể phát sinh **trước khi FileUploadService chạy**. Nếu hợp đồng yêu cầu cùng Problem Details, cần thêm handler cho những framework exceptions phù hợp phiên bản Spring sử dụng (ví dụ multipart size limit, missing part), **không** chỉ handler một exception do service tự ném.

**Không dùng exception.getMessage() làm public detail** với storage/SQL errors. Message của SdkException có thể chứa endpoint, HTTP request metadata hoặc identifiers. Nội dung chẩn đoán kỹ thuật nằm ở logs/traces đã redacted.

### 14.2. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class UploadApiSecurity {
    @Bean
    SecurityFilterChain uploadsSecurity(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/uploads", "/v1/uploads/**")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

**csrf.disable()** trong ví dụ chỉ phù hợp với API dùng **Authorization: Bearer** và không dùng cookie/session tự động kèm request để xác thực. Không sao chép cấu hình này cho web application dùng cookie session; những hệ đó cần CSRF protection.

### 14.3. Test cấp độ bảo mật nào?

Sử dụng **spring-security-test jwt()** trong MockMvc giúp tạo principal và scopes để tập trung kiểm tra **upload logic + SQL + S3**. Nó **không chứng minh** resource server xác minh signature, exp, iss, aud của JWT thật. Muốn kiểm tra những điều đó, dùng **JWT được ký bằng khóa test và JwtDecoder thật** ở bộ test authentication riêng.

Một request bị từ chối tại filter/method security phải **không tạo session DB** và **không gửi bytes lên S3**, ngay cả khi client đã chuẩn bị payload multipart.

## 15. Testcontainers: PostgreSQL + MinIO thật cho một upload

### 15.1. Vì sao không chỉ mock S3Client?

Mock S3Client có thể kiểm tra rằng application **đã gọi** PutObject, nhưng không kiểm tra:

- Bytes lưu trong object có đúng với file gốc không.
- Object key/bucket/path-style addressing có hoạt động thật không.
- HEAD/GET/Delete semantics của S3-compatible storage.
- Database status có đồng nhất với object thực sau commit/cleanup không.
- SDK serializer, endpoint, credentials/region có tương thích không.

Vì vậy ta dùng **PostgreSQL Testcontainers** cho metadata và **MinIO GenericContainer** cho S3 APIs. Kết quả vẫn là **test trên MinIO**, không có nghĩa mọi semantics AWS S3 production (versioning, IAM, KMS, cross-region, lifecycle) đều đã được kiểm chứng.

### 15.2. Container khởi động và properties động

Ví dụ class integration test sử dụng MinIO image release được pin; xác nhận image/tag, SDK và Testcontainers version có sẵn trong registry được phép trước khi chạy CI:

~~~java
import java.net.URI;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.UUID;

import org.junit.jupiter.api.BeforeAll;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Primary;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.CreateBucketRequest;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.NoSuchKeyException;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@TestConfiguration(proxyBeanMethods = false)
class TestOnlyJwtDecoder {
    @Bean
    @Primary
    JwtDecoder testJwtDecoder() {
        return token -> {
            throw new JwtException(
                "Use test principal postprocessor in this suite"
            );
        };
    }
}

@Testcontainers
@SpringBootTest(properties = {
    "app.upload.cleanup-enabled=false"
})
@AutoConfigureMockMvc
@Import(TestOnlyJwtDecoder.class)
class FileUploadIntegrationIT {

    private static final String BUCKET = "uploads-it";
    private static final String ACCESS = "test-access-key";
    private static final String SECRET = "test-secret-key";

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> minio =
        new GenericContainer<>(
            DockerImageName.parse(
                "minio/minio:RELEASE.2024-04-06T05-26-02Z"
            )
        )
        .withEnv("MINIO_ROOT_USER", ACCESS)
        .withEnv("MINIO_ROOT_PASSWORD", SECRET)
        .withCommand("server", "/data")
        .withExposedPorts(9000)
        .waitingFor(
            Wait.forHttp("/minio/health/ready").forPort(9000)
        );

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "app.storage.endpoint", () ->
                "http://" + minio.getHost() + ":" +
                    minio.getMappedPort(9000)
        );
        registry.add("app.storage.access-key", () -> ACCESS);
        registry.add("app.storage.secret-key", () -> SECRET);
        registry.add("app.storage.bucket", () -> BUCKET);
    }

    @BeforeAll
    static void createTestBucket() {
        try (S3Client client = S3Client.builder()
                .endpointOverride(URI.create(
                    "http://" + minio.getHost() + ":" +
                        minio.getMappedPort(9000)
                ))
                .region(Region.US_EAST_1)
                .credentialsProvider(
                    StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                            ACCESS, SECRET
                        )
                    )
                )
                .serviceConfiguration(
                    S3Configuration.builder()
                        .pathStyleAccessEnabled(true)
                        .build()
                )
                .build()) {
            client.createBucket(
                CreateBucketRequest.builder()
                    .bucket(BUCKET)
                    .build()
            );
        }
    }

    @Autowired MockMvc mvc;
    @Autowired S3Client s3;
    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;
    @Autowired UploadSessionStore sessions;
    @Autowired UploadCleanupStore cleanupStore;
    @Autowired StaleUploadCleaner cleaner;
    @Autowired ObjectStorageGateway storage;

    private final UUID uploadId = UUID.randomUUID();
    private final String tenant =
        "TENANT-IT-" + UUID.randomUUID();

    private String sha256(byte[] data) throws Exception {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data)
        );
    }

    private MockMultipartFile file(byte[] data) {
        return new MockMultipartFile(
            "file", "safe-name.txt", "text/plain", data
        );
    }

    private MvcResult upload(
            MockMultipartFile part,
            String expectedSha256) throws Exception {
        return mvc.perform(
            multipart("/v1/uploads")
                .file(part)
                .param("uploadId", uploadId.toString())
                .param("sha256", expectedSha256)
                .with(jwt()
                    .jwt(claims ->
                        claims.claim("tenant_id", tenant)
                    )
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_files.write"
                    )))
        ).andReturn();
    }

    private String statusInDb() {
        return jdbc.queryForObject(
            """
            SELECT status FROM upload_sessions
            WHERE tenant_id = ? AND upload_id = ?
            """,
            String.class, tenant, uploadId
        );
    }

    private boolean objectExists() {
        try {
            s3.headObject(
                HeadObjectRequest.builder()
                    .bucket(BUCKET)
                    .key(UploadSessionStore.keyFor(uploadId))
                    .build()
            );
            return true;
        } catch (NoSuchKeyException missing) {
            return false;
        } catch (
            software.amazon.awssdk.services.s3.model.S3Exception error
        ) {
            if (error.statusCode() == 404) return false;
            throw error;
        }
    }

    @org.junit.jupiter.api.AfterEach
    void cleanupFixture() {
        // Chỉ key và row của method này. Không dùng FLUSH/TRUNCATE.
        s3.deleteObject(
            DeleteObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        );
        jdbc.update(
            "DELETE FROM upload_sessions WHERE tenant_id = ?",
            tenant
        );
    }
}
~~~

Class trên là **khung setup**; các test methods ở mục 16–17 được đặt bên trong cùng class trước dấu ngoặc đóng cuối. Trong bài viết, chúng được tách thành các code blocks cho dễ theo dõi. Khi đưa vào project, kết hợp imports/fields/methods thành một class hợp lệ, không tạo nhiều class cùng tên.

### 15.3. Những điều cần chuẩn bị ngoài test class

- Spring Boot application, SecurityFilterChain, controller/service/store/gateway/advice của mục 6–14.
- Flyway/Liquibase migration tạo **upload_sessions**; test không tự dựng schema ngoài migration.
- Testcontainers JUnit Jupiter/PostgreSQL cùng MinIO image có thể tải từ registry của CI.
- Dependencies JUnit, Spring Security Test, MockMvc, AWS SDK v2 S3 và PostgreSQL driver.
- **Docker runtime** được phép; môi trường không có Docker cần runner phù hợp, không chuyển sang mock rồi báo full integration đã đạt.

**TestOnlyJwtDecoder** chỉ là cách cho Spring resource-server filter chain có JwtDecoder bean trong suite dùng security postprocessor. JWT gửi qua HTTP trong suite này **không được xác minh chữ ký**; test API/authz và storage, không phải test cryptographic JWT verification.

## 16. JUnit tests: bytes thật, SHA-256 và idempotency

Các methods sau bổ sung vào **FileUploadIntegrationIT** ở mục 15, với import JUnit Test và Jackson ObjectMapper khi cần:

~~~java
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;

@Autowired ObjectMapper json;

@Test
void successPersistsReadyMetadataAndExactObjectBytes()
        throws Exception {
    byte[] body = new byte[] {
        0x00, 0x01, 0x02, 0x7f, 0x20,
        (byte) 0xc3, (byte) 0xa9, 0x0a
    };
    String expected = sha256(body);

    MvcResult response = upload(file(body), expected);
    assertEquals(201, response.getResponse().getStatus());

    var payload = json.readTree(
        response.getResponse().getContentAsString()
    );
    assertEquals(
        uploadId.toString(), payload.path("uploadId").asText()
    );
    assertEquals("READY", payload.path("status").asText());
    assertEquals(body.length, payload.path("size").asLong());
    assertEquals(expected, payload.path("sha256").asText());

    assertEquals("READY", statusInDb());
    String persistedSha = jdbc.queryForObject(
        """
        SELECT actual_sha256 FROM upload_sessions
        WHERE upload_id = ? AND tenant_id = ?
        """,
        String.class, uploadId, tenant
    );
    assertEquals(expected, persistedSha);

    assertEquals(body.length, s3.headObject(
        HeadObjectRequest.builder()
            .bucket(BUCKET)
            .key(UploadSessionStore.keyFor(uploadId))
            .build()
    ).contentLength());

    byte[] stored = s3.getObjectAsBytes(
        GetObjectRequest.builder()
            .bucket(BUCKET)
            .key(UploadSessionStore.keyFor(uploadId))
            .build()
    ).asByteArray();

    assertArrayEquals(body, stored);
    assertEquals(expected, sha256(stored));
}

@Test
void sameUploadIdAndSameChecksumReturnsExistingReceipt()
        throws Exception {
    byte[] body = "a file with stable contents".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String digest = sha256(body);

    MvcResult first = upload(file(body), digest);
    MvcResult replay = upload(file(body), digest);

    assertEquals(201, first.getResponse().getStatus());
    assertEquals(201, replay.getResponse().getStatus());
    assertEquals(
        json.readTree(first.getResponse().getContentAsString()),
        json.readTree(replay.getResponse().getContentAsString())
    );

    Integer rows = jdbc.queryForObject(
        """
        SELECT count(*) FROM upload_sessions
        WHERE tenant_id = ? AND upload_id = ?
        """,
        Integer.class, tenant, uploadId
    );
    assertEquals(1, rows);
    assertEquals("READY", statusInDb());
    assertArrayEquals(
        body,
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        ).asByteArray()
    );
}

@Test
void sameUploadIdWithDifferentPayloadIsConflict()
        throws Exception {
    byte[] first = "original".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    byte[] second = "modified".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );

    assertEquals(
        201, upload(file(first), sha256(first))
            .getResponse().getStatus()
    );
    MvcResult rejected = upload(file(second), sha256(second));

    assertEquals(409, rejected.getResponse().getStatus());
    assertEquals(
        "UPLOAD_ID_CONFLICT",
        json.readTree(
            rejected.getResponse().getContentAsString()
        ).path("code").asText()
    );
    assertEquals("READY", statusInDb());
    assertArrayEquals(
        first,
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        ).asByteArray()
    );
}

@Test
void checksumMismatchDoesNotBecomeReady()
        throws Exception {
    byte[] body = "REAL_BYTES".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    byte[] claimed = "OTHER_BYTES".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );

    MvcResult rejected = upload(file(body), sha256(claimed));

    assertEquals(422, rejected.getResponse().getStatus());
    assertEquals(
        "CHECKSUM_MISMATCH",
        json.readTree(
            rejected.getResponse().getContentAsString()
        ).path("code").asText()
    );
    assertEquals("FAILED", statusInDb());
    assertTrue(objectExists()); // PUT đã có thể thành công.

    // Không sleep hai giờ; tạo điều kiện hết hạn có kiểm soát.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ? AND tenant_id = ?
        """,
        uploadId, tenant
    );

    cleaner.runOneBatch();
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}

@Test
void invalidChecksumFormatCreatesNeitherRowNorObject()
        throws Exception {
    byte[] bytes = "anything".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );

    MvcResult rejected = upload(file(bytes), "not-a-sha256");
    assertEquals(400, rejected.getResponse().getStatus());
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT count(*) FROM upload_sessions WHERE upload_id = ?",
            Integer.class, uploadId
        )
    );
    assertFalse(objectExists());
}
~~~

### 16.1. Tại sao dùng dữ liệu binary thay vì một chuỗi đơn giản?

Test đầu tiên chứa byte **0x00**, byte cao và ký tự multi-byte. Nó phát hiện việc code tự ý chuyển file bytes thành String theo charset không phù hợp, cắt ở NUL hoặc thay đổi dòng. **Content hash + byte-for-byte GET** mạnh hơn chỉ kiểm tra tên file và HTTP status.

### 16.2. Retry chứng minh được điều gì?

Test retry kiểm tra **một row** và **receipt như cũ**, còn code service cho thấy nhánh READY trả sớm trước PutObject. Nếu cần **đo được số lần gọi storage PUT** dưới concurrency, nên bổ sung instrumentation/test hook ở adapter hoặc bucket versioning có kiểm soát; chỉ nhìn bytes giống nhau không chứng minh một PutObject thứ hai chưa từng được gửi.

### 16.3. Checksum mismatch không thể giả vờ storage đã rollback

Với mã service ở mục 8, **checksum được tính khi stream đã đi qua PutObject**. Khi so sánh thất bại, object có thể tồn tại dù DB FAILED. Test cố ý assert object tồn tại trước cleanup, rồi ép expiry bằng SQL để kiểm tra worker DELETE và mark ABORTED.

Trong một triển khai production có kiểm tra SHA-256 từ client và storage ở mức request trước khi lưu, behavior có thể khác; test phải phản ánh đúng adapter thực. Nhưng **không được quên dọn bytes đã lưu** khi business validation phát hiện lỗi sau PUT.

## 17. JUnit tests: authorization, cleanup và race

### 17.1. Thiếu scope hoặc chưa xác thực không được tạo object

~~~java
@Test
void anonymousUploadIsDeniedBeforePersistence()
        throws Exception {
    byte[] content = "secret".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    MvcResult response = mvc.perform(
        multipart("/v1/uploads")
            .file(file(content))
            .param("uploadId", uploadId.toString())
            .param("sha256", sha256(content))
    ).andReturn();

    assertEquals(401, response.getResponse().getStatus());
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT count(*) FROM upload_sessions WHERE upload_id = ?",
            Integer.class, uploadId
        )
    );
    assertFalse(objectExists());
}

@Test
void readOnlyPrincipalCannotUpload() throws Exception {
    byte[] content = "secret".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    MvcResult response = mvc.perform(
        multipart("/v1/uploads")
            .file(file(content))
            .param("uploadId", uploadId.toString())
            .param("sha256", sha256(content))
            .with(jwt()
                .jwt(claims -> claims.claim("tenant_id", tenant))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_files.read"
                )))
    ).andReturn();

    assertEquals(403, response.getResponse().getStatus());
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT count(*) FROM upload_sessions WHERE upload_id = ?",
            Integer.class, uploadId
        )
    );
    assertFalse(objectExists());
}
~~~

Một test HTTP 401/403 đơn thuần không chứng minh side effects không chạy. Đọc lại **PostgreSQL** và **MinIO** giúp phát hiện application vô tình PUT rồi mới kiểm tra quyền trong controller/service. **MockMvc jwt() không xác minh signature thật**, nhưng phù hợp để kiểm tra method authorization và các thành phần business/storage.

### 17.2. Session READY không bị stale-upload cleanup xóa

~~~java
@Test
void expiredTimestampCannotMakeCleanerDeleteReadyObject()
        throws Exception {
    byte[] data = "keep READY content".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    assertEquals(
        201, upload(file(data), sha256(data))
            .getResponse().getStatus()
    );

    // Cố ý set expiry ở quá khứ để bắt cleanup query sai.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 day'
        WHERE upload_id = ?
        """,
        uploadId
    );

    cleaner.runOneBatch();

    assertEquals("READY", statusInDb());
    assertTrue(objectExists());
    assertArrayEquals(
        data,
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        ).asByteArray()
    );
}
~~~

### 17.3. Cleaner claim trước, uploader không thể finalize

~~~java
@Test
void cleanupClaimFencesLateReadyTransition()
        throws Exception {
    byte[] bytes = "race-fixture".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String digest = sha256(bytes);
    sessions.begin(uploadId, tenant, bytes.length, digest);

    // Object thật đã được PUT, nhưng READY chưa commit.
    assertEquals(
        digest,
        storage.putAndSha256(
            UploadSessionStore.keyFor(uploadId), file(bytes)
        )
    );

    // Ép session hết hạn đúng trước khi cleaner claim.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim claim = cleanupStore
        .claim("cleaner-test-A", 1, 60).get(0);
    assertEquals(uploadId, claim.uploadId());
    assertEquals("CLEANING", statusInDb());

    // Simulate uploader tiếp tục sau khi cleaner đã claim.
    assertEquals(
        0, sessions.markReady(uploadId, tenant, digest)
    );

    storage.deleteObject(claim.objectKey());
    assertEquals(
        1, cleanupStore.markAborted("cleaner-test-A", claim)
    );
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

Đây là **interleaving deterministic giữa hai state transitions**, không dựa vào Thread.sleep. Nó không cần hai threads: việc sắp thứ tự bằng test cho phép kiểm tra **condition của SQL** và state thật của object. Để kiểm tra race ở socket/SDK mức thấp, cần test hook hoặc fault proxy riêng.

### 17.4. Lease expiry và stale cleanup owner không thể mark ABORTED

~~~java
@Test
void expiredCleanerLeaseCanBeReclaimedButOldOwnerCannotMark()
        throws Exception {
    byte[] bytes = "abandoned".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    sessions.begin(uploadId, tenant, bytes.length, sha256(bytes));

    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim a = cleanupStore.claim("worker-A", 1, 90).get(0);
    assertEquals(1L, a.generation());
    assertTrue(
        cleanupStore.claim("worker-B", 1, 90).isEmpty()
    );

    jdbc.update(
        """
        UPDATE upload_sessions
        SET cleanup_lease_until =
            clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim b = cleanupStore.claim("worker-B", 1, 90).get(0);
    assertEquals(uploadId, b.uploadId());
    assertEquals(2L, b.generation());
    assertEquals(0, cleanupStore.markAborted("worker-A", a));

    storage.deleteObject(b.objectKey());
    assertEquals(1, cleanupStore.markAborted("worker-B", b));
    assertEquals("ABORTED", statusInDb());
}
~~~

**Owner/generation fencing chỉ bảo vệ database mark**; nó không thể ngăn A đã gửi DeleteObject trước khi lease hết. Trong mô hình không cho READY sau CLEANING, điều đó không xóa nhầm READY, nhưng nếu client có PUT dở thì **late orphan** vẫn phải được reconciliation xử lý.

### 17.5. Tách test concurrency đúng mức bằng chứng

Một phép test chạy hai threads **markReady** và **claim()** gần đồng thời có thể hữu ích, nhưng xác suất overlap không bảo đảm nếu chỉ submit tasks rồi chờ. Muốn thử lịch cụ thể, có thể dùng **CountDownLatch**, **Phaser** hoặc hook trước SQL, gắn timeout hữu hạn và finally giải phóng workers.

Kết luận đúng cho test ở mục 17.3 là: **khi cleanup đã claim, điều kiện SQL từ chối READY và delete đúng key**. Nó chưa chứng minh mọi network/lease/interleaving đều an toàn; đặc biệt vẫn có kịch bản late PutObject sau DELETE ở mục 10.

## 18. Fault injection: PUT đã lưu bytes nhưng caller nhận lỗi

### 18.1. Đừng chỉ giả S3 trả lỗi trước khi lưu

Một mock kiểu:

~~~java
when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
    .thenThrow(new RuntimeException("timeout"));
~~~

giúp test nhánh exception của service, nhưng **không chứng minh đường dữ liệu khi object thực tế đã tồn tại**. Nếu service cho rằng storage thất bại thì chắc chắn không có object, mock đó sẽ không phát hiện orphan.

Một fault adapter có thể **gọi PUT thật tới MinIO, nhận ACK, sau đó ném lỗi có kiểm soát**, nhằm tái hiện kết quả từ góc nhìn caller: storage đã thành công nhưng application nhận failure.

### 18.2. Test-only adapter tiêm lỗi sau storage ACK

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.s3.S3Client;

class FaultAfterPutGateway extends ObjectStorageGateway {
    private final AtomicBoolean throwAfterAck =
        new AtomicBoolean(false);

    FaultAfterPutGateway(S3Client s3, String bucket) {
        super(s3, bucket);
    }

    void failAfterNextSuccessfulPut() {
        throwAfterAck.set(true);
    }

    @Override
    String putAndSha256(String key, MultipartFile file)
            throws IOException {
        String digest = super.putAndSha256(key, file);
        if (throwAfterAck.getAndSet(false)) {
            throw SdkClientException.builder()
                .message("INJECTED_AFTER_STORAGE_ACK")
                .build();
        }
        return digest;
    }
}

@TestConfiguration(proxyBeanMethods = false)
class FaultAfterPutConfiguration {
    @Bean
    @Primary
    FaultAfterPutGateway faultGateway(
            S3Client s3,
            @Value("#{environment.getRequiredProperty('app.storage.bucket')}")
            String bucket) {
        return new FaultAfterPutGateway(s3, bucket);
    }
}
~~~

Để dùng ở suite ví dụ, cập nhật class **FileUploadIntegrationIT**:

~~~java
@Import({
    TestOnlyJwtDecoder.class,
    FaultAfterPutConfiguration.class
})
// ...các annotations khác và class FileUploadIntegrationIT

@Autowired FaultAfterPutGateway faultGateway;
~~~

**Đây là bổ sung có chủ đích cho test configuration**, không phải production bean. Vì FaultAfterPutGateway là **@Primary** và kế thừa ObjectStorageGateway, service dùng gateway này trong integration test; khi flag chưa bật, nó gọi MinIO thật giống adapter gốc.

### 18.3. Test khi ACK đã có nhưng service xử lý như lỗi

~~~java
@Test
void objectCanExistEvenWhenUploadReturnsStorageError()
        throws Exception {
    byte[] content = "object already committed".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String expectedSha = sha256(content);
    faultGateway.failAfterNextSuccessfulPut();

    MvcResult response = upload(file(content), expectedSha);

    assertEquals(503, response.getResponse().getStatus());
    String body = response.getResponse().getContentAsString();
    assertEquals(
        "STORAGE_UNAVAILABLE",
        json.readTree(body).path("code").asText()
    );
    assertFalse(body.contains("INJECTED_AFTER_STORAGE_ACK"));

    // Không đoán rằng 503 đồng nghĩa object không tồn tại.
    assertTrue(objectExists());
    assertEquals("FAILED", statusInDb());

    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );
    cleaner.runOneBatch();

    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

**Phạm vi:** Test dùng MinIO thật và lỗi được tiêm sau PutObject ACK. Nó chứng minh rằng **caller nhận lỗi nhưng bytes đã tồn tại**, và state/cleanup vẫn đúng. Nó **không** thử TCP packet loss, packet duplication hoặc behavior SDK khi broker/storage process crash giữa những protocol steps; những test đó cần fault proxy, network toxics hoặc topology riêng.

### 18.4. S3 DELETE thành công nhưng DB mark ABORTED lỗi

Một interleaving có thể được dựng deterministic mà không tắt PostgreSQL:

~~~java
@Test
void deleteAckWithoutDbMarkIsRetryableAfterLease()
        throws Exception {
    byte[] bytes = "temporary-blob".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    sessions.begin(uploadId, tenant, bytes.length, sha256(bytes));
    storage.putAndSha256(
        UploadSessionStore.keyFor(uploadId), file(bytes)
    );
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim first = cleanupStore
        .claim("lost-mark-worker", 1, 60).get(0);
    storage.deleteObject(first.objectKey());
    assertFalse(objectExists());

    // Cố ý bỏ qua markAborted để mô phỏng process crash.
    assertEquals("CLEANING", statusInDb());
    jdbc.update(
        """
        UPDATE upload_sessions
        SET cleanup_lease_until =
            clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    cleaner.runOneBatch(); // DELETE lặp lại, rồi mark ABORTED.
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

Đây là test **idempotent DELETE + DB state recovery**, không cần đoán DeleteObject đã xóa được bao nhiêu bytes. Trong bucket có versioning/legal hold hoặc provider có cơ chế khác, cần kiểm chứng riêng semantics xóa các versions.

## 19. Reconciliation khi PUT đến muộn sau lần cleanup đầu

### 19.1. Vì sao cần một lượt dọn lại?

Xét thứ tự:

~~~text
T1: Upload request nhận id=U, bắt đầu S3 PutObject rất chậm.
T2: DB row U hết hạn, cleaner claim CLEANING.
T3: Cleaner DELETE U → ACK (object chưa có), mark ABORTED.
T4: S3 PUT của request cũ hoàn tất, object key U xuất hiện.
T5: Uploader markReady WHERE status=RECEIVING → 0.
~~~

DB đã ABORTED, nhưng object U vẫn chiếm dung lượng. Nếu cleaner chỉ quét PENDING/FAILED/CLEANING, **nó sẽ không bao giờ quay lại ABORTED row này**. Cần reconciliation độc lập.

### 19.2. Một lớp reconciliation tối giản cho ABORTED rows

Trong mô hình bài học, **ABORTED là terminal**, object key của uploadId đó **không bao giờ được tái sử dụng**. Khi đó có thể quét định kỳ những ABORTED rows đã quá một grace period và DELETE lại:

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.core.exception.SdkException;

@Component
class AbortedObjectReconciler {
    private final JdbcTemplate jdbc;
    private final ObjectStorageGateway storage;

    AbortedObjectReconciler(
            JdbcTemplate jdbc,
            ObjectStorageGateway storage) {
        this.jdbc = jdbc;
        this.storage = storage;
    }

    int reconcileBatch() {
        List<String> keys = jdbc.query(
            """
            SELECT object_key
            FROM upload_sessions
            WHERE status = 'ABORTED'
              AND updated_at <
                  clock_timestamp() - INTERVAL '15 minutes'
            ORDER BY updated_at, upload_id
            LIMIT 100
            """,
            (rs, index) -> rs.getString("object_key")
        );

        int deleteAcks = 0;
        for (String key : keys) {
            try {
                // Safe cho ABORTED terminal với key không bao giờ reuse.
                storage.deleteObject(key);
                deleteAcks++;
            } catch (SdkException ex) {
                // Production: metrics/alert/backoff và mã lỗi an toàn.
            }
        }
        return deleteAcks;
    }
}
~~~

Đây là mẫu **DB-driven reconciliation**. Nó có chi phí gọi DELETE lặp lại trên cùng ABORTED keys nếu không có marker/retention, nên production cần batch pacing, audit, last-reconciled timestamp, retention hoặc kết hợp object inventory. Với nhiều object **không còn row DB** do data corruption/purge, phải list/inventory storage và đối chiếu để tìm orphan khác.

### 19.3. JUnit tái hiện late PUT và reconciliation

Thêm **@Autowired AbortedObjectReconciler reconciler** vào FileUploadIntegrationIT:

~~~java
@Test
void latePutAfterCleanupIsReconciledNotMarkedReady()
        throws Exception {
    byte[] bytes = "late-after-delete".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String hash = sha256(bytes);
    sessions.begin(uploadId, tenant, bytes.length, hash);

    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    cleaner.runOneBatch();
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());

    // Mô phỏng phần cuối của một PUT đã được bắt đầu
    // trước khi cleaner DELETE, nhưng ACK đến muộn.
    storage.putAndSha256(
        UploadSessionStore.keyFor(uploadId), file(bytes)
    );
    assertTrue(objectExists());
    assertEquals(0, sessions.markReady(uploadId, tenant, hash));

    // Test chỉ thay timestamp cho trigger deterministic.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET updated_at = clock_timestamp() - INTERVAL '16 minutes'
        WHERE upload_id = ? AND status = 'ABORTED'
        """,
        uploadId
    );

    reconciler.reconcileBatch();
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

**Giới hạn cần nói rõ:** Test này trực tiếp PUT **sau DELETE** để tạo trạng thái cuối tương đương late-write race. Nó chưa tiêm packet-level concurrency vào một HTTP upload đang chạy thật. Nhưng nó kiểm tra được bất biến quan trọng: **ABORTED không được trở thành READY**, và một object bị tạo muộn có đường dọn lại.

### 19.4. Tại sao reconciliation không thể chỉ chạy một lần?

Nếu một PUT rất chậm hoàn tất sau khi reconciler vừa quét, object lại xuất hiện. Vì vậy cần:

- Giới hạn thời gian PUT/part upload ở protocol/gateway.
- Duy trì ABORTED metadata đủ lâu.
- Chạy reconciliation lặp theo grace và retention policy.
- Dùng object inventory/lifecycle như safety net, có metrics orphan count/age.
- Không tái sử dụng object key đã ABORTED cho một upload mới.

Chỉ khi hệ thống có mô hình chặn late writer ở storage (ví dụ unique immutable key + conditional operations/version policy và quyền revoke được kiểm chứng) mới có thể nâng mức bảo đảm. **Fencing tại DB không tự động fencing một S3 PutObject đang bay trên mạng.**

## 20. JUnit kiểm thử S3 multipart upload dở dang

### 20.1. Test được gì bằng MinIO?

MinIO cung cấp nhiều S3-compatible APIs để test:

- **CreateMultipartUpload** trả một S3 uploadId.
- **UploadPart** giữ bytes của từng part.
- **HEAD object trước Complete** không nhìn thấy object hoàn chỉnh.
- **AbortMultipartUpload** có thể dọn multipart session và parts.
- **CompleteMultipartUpload** ghép các parts theo danh sách partNumber/ETag.
- **GET sau Complete** có thể đối chiếu bytes thật.

Test cần tránh gọi một part nhỏ hơn **5 MiB** ở vị trí không phải part cuối đối với hợp đồng S3 phổ biến. Đây là quy tắc khác với HTTP MultipartFile.

### 20.2. Test abort một multipart upload chưa Complete

Các methods sau bổ sung vào **FileUploadIntegrationIT** và cần các imports AWS SDK v2 liên quan:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;

import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.model.CreateMultipartUploadRequest;
import software.amazon.awssdk.services.s3.model.UploadPartRequest;
import software.amazon.awssdk.services.s3.model.AbortMultipartUploadRequest;
import software.amazon.awssdk.services.s3.model.ListMultipartUploadsRequest;

@Test
void unfinishedMultipartPartsCanBeAborted()
        throws Exception {
    String key = UploadSessionStore.keyFor(uploadId);
    String storageUploadId = s3.createMultipartUpload(
        CreateMultipartUploadRequest.builder()
            .bucket(BUCKET)
            .key(key)
            .build()
    ).uploadId();

    boolean aborted = false;
    try {
        byte[] firstPart = new byte[5 * 1024 * 1024];
        Arrays.fill(firstPart, (byte) 0x42);

        s3.uploadPart(
            UploadPartRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .partNumber(1)
                .contentLength((long) firstPart.length)
                .build(),
            RequestBody.fromBytes(firstPart)
        );

        // Parts chưa Complete không phải object đọc được.
        assertFalse(objectExists());

        s3.abortMultipartUpload(
            AbortMultipartUploadRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .build()
        );
        aborted = true;

        // Kiểm tra multipart session không còn được list,
        // dùng deadline thay vì sleep cố định.
        boolean stillListed;
        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        do {
            stillListed = s3.listMultipartUploads(
                ListMultipartUploadsRequest.builder()
                    .bucket(BUCKET)
                    .prefix(key)
                    .build()
            ).uploads().stream().anyMatch(
                item -> storageUploadId.equals(item.uploadId())
            );
            if (!stillListed) break;
        } while (System.nanoTime() < deadline);

        assertFalse(stillListed);
        assertFalse(objectExists());
    } finally {
        if (!aborted) {
            // Best effort cleanup test fixture nếu assertion fail.
            try {
                s3.abortMultipartUpload(
                    AbortMultipartUploadRequest.builder()
                        .bucket(BUCKET)
                        .key(key)
                        .uploadId(storageUploadId)
                        .build()
                );
            } catch (RuntimeException ignored) {
                // Nếu cleanup thất bại, CI nên giữ diagnostics.
            }
        }
    }
}
~~~

**Phạm vi:** Test này thực sự gọi Multipart APIs của MinIO, không chỉ fake SDK response. Nó chưa tạo một HTTP client đang gửi parts đồng thời với Abort; tình huống in-flight part có thể hoàn tất sau Abort cần fault injection hoặc thiết kế transport test riêng.

### 20.3. Test Complete ghép đủ bytes

~~~java
import software.amazon.awssdk.services.s3.model.CompletedPart;
import software.amazon.awssdk.services.s3.model.CompletedMultipartUpload;
import software.amazon.awssdk.services.s3.model.CompleteMultipartUploadRequest;

@Test
void completedMultipartObjectContainsExactOrderedBytes()
        throws Exception {
    String key = UploadSessionStore.keyFor(uploadId);
    String storageUploadId = s3.createMultipartUpload(
        CreateMultipartUploadRequest.builder()
            .bucket(BUCKET)
            .key(key)
            .build()
    ).uploadId();

    boolean completed = false;
    try {
        byte[] firstPart = new byte[5 * 1024 * 1024];
        Arrays.fill(firstPart, (byte) 0x31);
        byte[] lastPart = "LAST_PART".getBytes(
            java.nio.charset.StandardCharsets.UTF_8
        );

        String etagOne = s3.uploadPart(
            UploadPartRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .partNumber(1)
                .contentLength((long) firstPart.length)
                .build(),
            RequestBody.fromBytes(firstPart)
        ).eTag();
        String etagTwo = s3.uploadPart(
            UploadPartRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .partNumber(2)
                .contentLength((long) lastPart.length)
                .build(),
            RequestBody.fromBytes(lastPart)
        ).eTag();

        s3.completeMultipartUpload(
            CompleteMultipartUploadRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .multipartUpload(
                    CompletedMultipartUpload.builder()
                        .parts(
                            CompletedPart.builder()
                                .partNumber(1)
                                .eTag(etagOne).build(),
                            CompletedPart.builder()
                                .partNumber(2)
                                .eTag(etagTwo).build()
                        ).build()
                )
                .build()
        );
        completed = true;

        byte[] actual = s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET).key(key).build()
        ).asByteArray();

        byte[] expected = new byte[
            firstPart.length + lastPart.length
        ];
        System.arraycopy(
            firstPart, 0, expected, 0, firstPart.length
        );
        System.arraycopy(
            lastPart, 0, expected,
            firstPart.length, lastPart.length
        );

        assertArrayEquals(expected, actual);
        assertEquals(sha256(expected), sha256(actual));
    } finally {
        if (!completed) {
            s3.abortMultipartUpload(
                AbortMultipartUploadRequest.builder()
                    .bucket(BUCKET).key(key)
                    .uploadId(storageUploadId).build()
            );
        }
        // @AfterEach cũng xóa object hoàn chỉnh nếu completed.
    }
}
~~~

Test này cần khoảng hơn 5 MiB bộ nhớ cho bytes của part đầu; nó thuộc **integration suite**, không nên nhân số lượng test cases lớn đến mức làm cạn bộ nhớ CI. Một bài load/performance test upload multi-GB là phạm vi khác.

### 20.4. Vì sao test Abort còn chưa đủ cho production?

Trong production:

- Một client có thể tiếp tục **UploadPart** trong khi backend đang **AbortMultipartUpload**.
- Một CompleteMultipartUpload timeout có thể có **kết quả không chắc chắn**.
- Object store có versioning, lifecycle và policy khác MinIO standalone.
- Upload parts có thể tồn tại trong các in-flight requests hay replication processes.
- Bucket có IAM/object lock, nên abort/delete có thể thất bại theo permissions.

Do đó, ngoài S3-compatible API test còn cần **quy tắc ngừng phát presigned URLs, chờ in-flight uploads, retry abort có kiểm soát và inventory/lifecycle reconciliation**.

## 21. Bảo mật và cô lập dữ liệu trong upload/cleanup

### 21.1. Filename và object key không phải dữ liệu được tin cậy

Một client có thể gửi filename:

~~~text
../../private/tenant-B-report.pdf
...%2f...%2fsecret.txt
file-with-control-characters
invoice.pdf.exe
~~~

Không ghép raw filename thành đường dẫn filesystem hoặc object key. Với filesystem local, phải canonicalize đường dẫn và bắt nó nằm trong storage root sau khi resolve; với object store S3, các dấu slash chỉ là phần của key nhưng **vẫn có thể tạo nhầm namespace/quyền truy cập**.

Object key do server tạo bằng UUID, metadata fileName nếu cần hiển thị phải được normalize/sanitize và giới hạn độ dài. Không dùng original filename để quyết định authorization.

### 21.2. Content-Type không chứng minh nội dung an toàn

~~~text
filename = photo.png
Content-Type = image/png
body = HTML/script hoặc dữ liệu khác
~~~

Client có thể khai báo MIME sai. Khi cho phép download:

- Cân nhắc sniff/type detection theo định dạng được hỗ trợ.
- Gán **Content-Disposition: attachment** khi không muốn browser render trực tiếp.
- Dùng **X-Content-Type-Options: nosniff** và CSP khi phục vụ file qua web phù hợp.
- Tách domain/bucket cho untrusted user content khỏi app origin nếu cần.
- Quét malware với policy trước READY nếu nghiệp vụ bắt buộc.
- Giới hạn decompression bombs, archive nesting và media processing timeout.

Test cần kiểm tra **đường phân phối file và content headers**, không chỉ PutObject.

### 21.3. Authentication/authorization ở mọi API

Không chỉ POST upload, các operations sau cũng cần tenant scope:

- GET upload status (không cho dò UUID tenant khác).
- GET file/download URL (chỉ READY, sau scan nếu có).
- POST complete (không finalize session tenant khác).
- DELETE/cancel session (không abort một storage uploadId của người khác).
- LIST file metadata (lọc tenant/owner và cursor).
- Worker cleanup/admin replay (quyền hệ thống và audit).

Nếu một presigned URL được cấp sau authorization, URL đó là bearer capability: ai có URL có thể dùng trong phạm vi chữ ký. Cần giữ URL khỏi logs, Referer, analytics và clipboard không tin cậy; giới hạn TTL/scope.

### 21.4. Không lộ dữ liệu khi status/error khác nhau

Giả sử tenant-A có uploadId U, tenant-B đoán U:

- Tenant-B GET U: trả 404 generic theo policy che giấu sự tồn tại.
- Tenant-B POST U: không được trả private filename/size/hash/owner.
- Nếu cùng U đã READY, response cho tenant-B không được chứa receipt của A.
- Backend **không gọi S3** dựa trên raw key do tenant-B tự chỉ định.
- Logs audit có thể lưu IDs an toàn nhưng public body không lộ bucket và keys.

Một test chỉ assert **403/404** chưa đủ nếu response body chứa ownerTenant hoặc objectKey. Kiểm tra body/headers và state MinIO không đổi sau request bị từ chối.

### 21.5. Quota và abuse

Một user có thể mở hàng triệu sessions RECEIVING nhưng không upload một byte, khiến outbox/metadata và storage parts tăng. Cần:

- **Max concurrent uploads** và tổng storage quota theo tenant.
- Max file size, rate limiting, bytes/minute, TTL của sessions.
- Max incomplete multipart uploads/parts per tenant khi provider cho phép.
- Hạn chế retries/backpressure để không cạn JDBC pool, HTTP worker threads, object store connections.
- Phân biệt cleanup đuổi kịp và số sessions mới phát sinh.

**Cleanup không thay thế quota.** Dọn file sau hai giờ vẫn để attacker chiếm tài nguyên trong hai giờ nếu không có admission control.

### 21.6. Object metadata và retention

Metadata có thể chứa:

~~~text
content hash
mime type
original filename
tenant/owner identifiers
virus scan result
retention/legal-hold flags
created/ready timestamps
~~~

Không công khai toàn bộ metadata qua API. Nếu đối tượng đã chịu retention/legal hold, cleaner **không được tự bỏ qua** policy chỉ vì session quá hạn, và việc delete các object versions cần được audit. Trong production phải phân biệt **cleanup kỹ thuật của upload dở dang** với **xóa dữ liệu người dùng theo yêu cầu**, vì thời hạn và quyền khác nhau.

## 22. Observability: upload bị kẹt, bytes mồ côi và chi phí storage

### 22.1. Metrics nên thu thập

| Metric | Câu hỏi cần giải đáp | Ghi chú |
|---|---|---|
| **upload_sessions_by_status** | Có bao nhiêu RECEIVING/FAILED/CLEANING/READY/ABORTED? | Phân biệt phiên active và terminal |
| **upload_oldest_receiving_age_seconds** | Phiên chưa finalize lâu nhất là bao lâu? | Cảnh báo stuck requests |
| **upload_failed_total{cause}** | Storage timeout, bad checksum, client disconnect? | Chỉ dùng error code an toàn |
| **upload_bytes_received_total** | HTTP ingress nhận bao nhiêu dữ liệu? | Phân biệt với bytes S3 thực ghi |
| **storage_put_success/failure_total** | S3 PUT có ACK hay timeout? | Outcome timeout vẫn có thể unknown |
| **storage_put_duration_seconds** | Storage đang chậm tới mức nào? | P95/P99 theo môi trường |
| **cleanup_claimed_total** | Worker đã claim bao nhiêu sessions? | Không đồng nghĩa DELETE thành công |
| **cleanup_delete_ack_total** | Storage đã ACK bao nhiêu lần DELETE? | Không đồng nghĩa DB mark ABORTED |
| **cleanup_mark_aborted_total** | DB đã commit trạng thái ABORTED? | Có thể thấp hơn số DELETE ACK khi retry |
| **cleanup_expired_lease_count** | Có workers chết/stuck? | Có thể timeout hoặc batch quá lớn |
| **reconcile_orphan_found_total** | Có late PUT và/orphan nào được phát hiện? | Đo từ inventory + DB đối chiếu |
| **incomplete_multipart_upload_count/age** | Có parts tồn đọng tiêu tốn storage? | Theo provider/inventory |
| **storage_bytes_unreferenced_estimate** | Dung lượng chưa có READY metadata? | Estimate, không nhất thiết chính xác tức thời |
| **ready_missing_object_total** | DB READY nhưng HEAD/GET object lỗi? | Incident về dữ liệu/correctness |

Một upload backend có thể trả **201** ở 99% requests nhưng vẫn tích lũy orphan 1% lên nhiều TB nếu cleanup không hoạt động. Chỉ đo success/error rate của HTTP API **không thể phát hiện vấn đề chi phí và consistency**.

### 22.2. SQL tìm sessions chờ lâu

~~~sql
SELECT status, count(*) AS total
FROM upload_sessions
GROUP BY status
ORDER BY status;
~~~

~~~sql
SELECT
    count(*) AS stale_receiving,
    MIN(created_at) AS oldest_created_at
FROM upload_sessions
WHERE status = 'RECEIVING'
  AND expires_at <= clock_timestamp();
~~~

~~~sql
SELECT
    count(*) AS expired_cleanup_leases
FROM upload_sessions
WHERE status = 'CLEANING'
  AND cleanup_lease_until < clock_timestamp();
~~~

Không dùng **count(status=FAILED)** làm đại diện duy nhất cho orphan; một object có thể đã được PUT thành công rồi DB vẫn RECEIVING vì DB outage, hoặc ngược lại FAILED nhưng storage không có bytes.

### 22.3. Truy vết ba identifiers

Một request có thể được trace:

~~~text
HTTP requestId / traceId
  → authenticated tenant + uploadId
  → database upload_sessions row
  → objectKey (internal)
  → S3 requestId / part uploadId
  → cleanup workerId + generation
  → reconciliation actions
~~~

Đối chiếu bằng **uploadId** là hữu ích, nhưng objectKey, presigned URL và storage credentials không được đưa đầy đủ vào public error response. Nếu log object key nội bộ, áp dụng ACL/retention/redaction theo classification của dữ liệu.

### 22.4. Một runbook cho orphan tăng

**Triệu chứng:** Số phiên **upload_sessions READY** ít thay đổi, nhưng bucket storage usage tăng nhanh và nhiều object không có row READY.

Quy trình:

1. Tách usage của **completed objects**, **incomplete multipart parts**, versions cũ và objects orphan; công cụ thống kê có thể đếm khác nhau.
2. Kiểm tra số row RECEIVING/FAILED/CLEANING quá hạn.
3. Kiểm tra cleanup scheduler có thực sự chạy, worker có claim rows hay không.
4. Xem DELETE ACK, mark ABORTED, lease expiries và error code an toàn.
5. Với multipart parts, kiểm tra **ListMultipartUploads/ListParts** hoặc inventory/lifecycle phù hợp.
6. Với object ABORTED nhưng còn key, kiểm tra late PUT và reconciliation gap.
7. Với READY object bị mất, kiểm tra xem cleanup query có vô tình claim READY hay không, cũng như IAM/lifecycle/object versioning.
8. Nếu cần bulk delete, giới hạn prefix, tạo dry-run report và phê duyệt; không chạy lệnh xóa toàn bucket.
9. Sau khi khắc phục, thêm integration test tái hiện interleaving gây lỗi và giám sát tránh tái phát.

### 22.5. Backpressure và connection pools

Server-mediated upload thường tiêu thụ:

- HTTP request threads/connections hoặc reactive event-loop resources.
- Multipart memory/disk spool.
- S3 client connection pool và network bandwidth.
- CPU tính checksum/scanning.
- PostgreSQL connection ngắn cho begin/finalize.

Nếu giữ JDBC transaction mở trong lúc stream file lớn, một đợt tải upload có thể chiếm DB connections hàng phút. Chính việc tách state transitions và network PUT trong bài giảm vấn đề này, đổi lại **cần dọn các session dở dang**.

Không để cleanup quét toàn bucket mỗi phút hoặc DELETE hàng trăm nghìn objects đồng thời khiến object storage bị rate-limit, rồi lại kéo dài timeout upload của người dùng.

## 23. Chiến lược kiểm thử và CI ổn định

### 23.1. Các suite khác nhau cần thành phần thật khác nhau

| Suite | Công cụ | Bằng chứng có được | Chưa chứng minh |
|---|---|---|---|
| **Unit validation** | JUnit + test doubles | Size/hash format, filename policy, error mapping | Bytes trong object store thật |
| **Spring MVC slice** | @WebMvcTest + MockMvc | Multipart binding, validation, security mapping | S3/PostgreSQL transaction |
| **DB integration** | Spring TestContext + PostgreSQL Testcontainers | Session states, idempotency/conditional update | Storage bytes |
| **Object store integration** | AWS SDK v2 + MinIO Testcontainers | PUT/GET/HEAD/DELETE, multipart completion/abort | Spring controller + DB |
| **Full upload integration** | @SpringBootTest + MockMvc + PostgreSQL + MinIO | HTTP response + metadata + bytes + cleanup | Public gateway/TLS/AWS-specific IAM |
| **Fault-injection integration** | Fault adapter hoặc network proxy + real storage/DB | Ambiguous outcome, retry, stale-write cleanup | Mọi loại network partition production |
| **Presigned/direct upload E2E** | HTTP client + S3-compatible store + backend | URL signature/scope, complete/abort workflow | Mọi provider-specific storage policy |
| **Resilience/performance** | Multi-instance/gateway/load tools | Backpressure, timeouts, throughput/lag | Kết quả cho mọi production workload |

**Không nhất thiết dựng MinIO cho mỗi unit test**, nhưng không thể chứng minh DeleteObject/AbortMultipartUpload hoạt động bằng một repository mock.

### 23.2. JUnit/Spring TestContext lifecycle

Trong ví dụ, **@Container static** MinIO/PostgreSQL được quản lý theo test class. Spring TestContext có thể **cache ApplicationContext** giữa classes với cấu hình giống nhau. Nếu context được tái sử dụng sau khi container class trước đã dừng, DataSource/S3Client có thể vẫn trỏ tới endpoint cũ.

Phải đồng bộ:

- Container lifecycle và Spring context cache.
- Test property **app.storage.endpoint** theo container thực.
- Bucket tạo **sau khi container sẵn sàng** và trước test đầu.
- Cleanup objects/rows theo UUID riêng.
- Không dùng **@DirtiesContext** để thay việc dọn database/bucket.

Nếu suite chạy nhiều test classes song song trên một shared bucket, không được **delete bucket toàn bộ hoặc list+delete prefix chung** trong AfterEach. Dùng key/test namespace độc lập và worker ownership.

### 23.3. @Transactional trên JUnit method có thể làm test sai

Nếu JUnit method gắn **@Transactional** và tạo session trong transaction test chưa commit, một background cleaner hoặc HTTP server ở thread khác có thể không nhìn thấy session. Khi test rollback, S3 PUT đã hoàn thành vẫn **không rollback**, và object trở thành orphan mà test tưởng đã được dọn.

Trong full integration:

1. Seed DB rồi commit trước khi gọi worker/background process.
2. Không giả rằng rollback của test-managed transaction xóa objects.
3. Tự đọc lại DB sau method và kiểm tra MinIO.
4. Chỉ cleanup sau khi worker/async task đã hoàn tất hoặc bị hủy có kiểm soát.

### 23.4. Không hardcode port hoặc credentials thật

Các Testcontainers dùng mapped ports động. MinIO credentials trong bài là **giá trị giả dành cho test container**, không phải production secrets. Test dùng S3Client endpointOverride từ DynamicPropertySource; không phụ thuộc **localhost:9000** cố định.

Trong CI:

- Có Docker/container runtime tương thích.
- Pin image tags sau khi xác nhận đã tồn tại trong registry và tương thích với SDK.
- Không in Authorization Bearer, presigned URLs hoặc object-store secret key trong logs.
- Không dùng production S3 bucket, AWS IAM credentials hoặc database endpoint làm test target.
- Giới hạn tài nguyên khi chạy MinIO, PostgreSQL và các test multipart 5 MiB song song.

### 23.5. Gradle/JUnit task cần được cấu hình đúng

Một cấu trúc gợi ý:

~~~text
src/test/java/
  UploadValidationTest.java
  UploadControllerWebSliceTest.java

src/integrationTest/java/
  FileUploadIntegrationIT.java
  S3MultipartLifecycleIT.java
  UploadCleanupRaceIT.java

src/main/resources/db/migration/
  V1__upload_sessions.sql
~~~

Thư mục **src/integrationTest/java** chỉ được Gradle chạy khi đã cấu hình JVM Test Suite hoặc source set/task riêng. Một lệnh CI tham khảo:

~~~bash
./gradlew test integrationTest
~~~

Lệnh này **không khẳng định** mọi project có task integrationTest. Nếu project chỉ có task **test**, cần tổ chức lại hoặc cấu hình task theo build hiện hành. Không bật **ignoreFailures** cho test cốt lõi về dữ liệu và security.

### 23.6. Test mạng không được dựa vào sleep ngẫu nhiên

Đối với các failure windows:

- Dùng **test hook** sau PutObject ACK trước DB finalize để kiểm tra orphan.
- Dùng **latch/barrier** để đặt cleanup claim giữa hai thao tác có chủ đích.
- Dùng **Toxiproxy/traffic shaping** khi thật sự muốn thử socket timeout, packet loss hoặc network partition, với môi trường test độc quyền.
- Dùng polling có deadline và **trạng thái thật** để đợi async tasks.
- Chỉnh expiry/lease bằng SQL trong DB test thay vì ngủ hàng giờ.
- Có finally/teardown để release workers, abort S3 multipart sessions và dọn test resources.

**Không đặt Thread.sleep(100) trong production code** chỉ để làm race dễ xảy ra hơn. Việc đó thay đổi thời gian hệ thống nhưng không tạo bằng chứng đúng trên mọi CPU/network.

### 23.7. Phân biệt correctness test và performance test

Một JUnit assertion kiểu “upload 20 MiB phải dưới 200 ms” có thể flaky vì Docker startup, CI CPU contention, disk spool, TCP handshake và garbage collection. Test correctness nên có timeout đủ để phát hiện hang, còn performance nên là suite riêng với:

- Dải file sizes và concurrency đại diện.
- Tỷ lệ retry/client disconnect thực tế.
- Băng thông proxy ↔ application ↔ object store.
- Disk spool usage, heap, S3 connection pool, PostgreSQL pool.
- P50/P95/P99, throughput, error rate, orphan accumulation rate.
- Cleanup throughput/backlog và age-to-delete.

Không suy luận một object PUT thành công trong MinIO standalone là S3 production sẽ có cùng latency/durability.

## 24. Ma trận failure injection và chẩn đoán theo từng ranh giới

### 24.1. Given–When–Then cho các sự cố quan trọng

| Failure window | Given | When | Then cần chứng minh | Tầng test |
|---|---|---|---|---|
| Thiếu authentication | DB/bucket trống | POST không Bearer | 401, không row và không object | MockMvc + PostgreSQL/MinIO |
| Thiếu permission | Token chỉ có files.read | POST bytes | 403, không side effect | Spring Security + stores thật |
| Invalid checksum format | File hợp lệ, hash malformed | POST | 400, không tạo session/object | MVC + DB/MinIO |
| File quá giới hạn | Max-size policy | Gửi large multipart | 413/contract phù hợp, không lưu file | Gateway/MVC integration |
| Client disconnect trong lúc gửi HTTP body tới MVC parser | Controller chưa chắc chạy | Cắt HTTP socket trước khi parse xong | Có thể không có session/object; không ghi READY | RANDOM_PORT + fault proxy |
| Đường truyền backend → S3 ngắt sau DB begin | Session RECEIVING | Cắt S3 socket | Không READY; object outcome có thể mơ hồ, eventually cleanup | S3 fault proxy + DB |
| S3 PUT lỗi trước commit | Session RECEIVING | Fault storage | FAILED/RECEIVING retryable, không READY | Fault adapter + MinIO |
| S3 PUT ACK rồi caller error | S3 có bytes | Ném lỗi sau PutObject | 503, object orphan candidate; cleanup | Section 18 test |
| Checksum sai sau PUT | Bytes đã lưu | So sánh expected/actual | 422, FAILED, sau cleanup ABORTED | Section 16 test |
| DB finalize lỗi sau PUT | S3 có object | markReady throw/commit fail | Không READY, eventual cleanup | DB fault hook + MinIO |
| HTTP response mất sau READY | DB READY, S3 có object | Cắt response | Client retry ID cũ ra receipt cũ | RANDOM_PORT + proxy |
| Retry cùng ID khác content | ID READY | POST size/hash khác | 409, object cũ không bị ghi đè | Section 16 test |
| Cleanup claim trước finalize | RECEIVING hết hạn | Cleaner claim rồi uploader mark | 0 updated rows, không READY | Section 17 test |
| Cleaner DELETE rồi process crash | Session CLEANING | Bỏ DB mark, lease hết | Reclaim; repeated DELETE; ABORTED | Section 18 test |
| PUT đến muộn sau DELETE | DB ABORTED | S3 PUT kết thúc muộn | Orphan được reconciliation dọn | Section 19 test |
| READY row quá hạn timestamp | READY có object | Chạy stale cleaner | Không bị xóa nhầm | Section 17 test |
| S3 multipart chưa complete | Có nhiều parts | AbortMultipartUpload | Không có object READY, parts được dọn | Section 20 test |
| S3 Complete timeout | Parts đầy đủ | Cắt ACK Complete | Outcome mơ hồ, kiểm tra object/parts/version | Fault proxy + S3 API |
| Object READY bị xóa bên ngoài | DB READY | Storage lifecycle/operator delete | Download fail an toàn, alert integrity | Resilience integration |
| Versioned delete | Bucket versioning bật | DeleteObject | Xác định marker vs versions theo policy | Provider-specific suite |
| Tenant khác đoán UUID | Object/row của A | B gọi status/download | Không lộ receipt/object của A | Authz + DB/MinIO |

**Không biến tất cả hàng thành một JUnit test duy nhất.** Mỗi case có ranh giới và thiết bị test khác nhau. Test checksum/SQL claim trên MinIO local có thể chạy thường xuyên; fault proxy, real browser connection drop và AWS versioning phù hợp suite chuyên sâu hơn.

### 24.2. Triệu chứng → nguyên nhân → cách kiểm tra

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
|---|---|---|
| HTTP 201 nhưng S3 HEAD 404 | PUT key/bucket sai, object bị xóa | So sánh key internal, S3 requestId, DB READY |
| S3 có object nhưng DB không có READY | markReady lỗi, client checksum mismatch, cleanup race | Đọc upload_sessions, last_error_code, expiry |
| Session RECEIVING nhiều giờ | Client rớt kết nối, worker crash, DB mark fail | Age/lease, request logs, storage inventory |
| Session FAILED nhưng bucket usage tăng | PUT đã commit trước timeout, cleanup chưa chạy | HEAD/list keys, failed count, cleaner |
| Cleanup báo success nhưng object lại có | Late PutObject, presigned URL còn dùng | Object LastModified, upload request timeline |
| READY bị DELETE | Cleanup query lọc sai, lifecycle rule sai | State transitions, storage audit logs, versioning |
| CLEANING không thành ABORTED | DeleteObject timeout, DB mark error, expired lease | Worker logs, cleanup_generation, metrics |
| Một uploadId tạo nhiều versions | Concurrent retry/overwrite cùng key | Idempotency guard, bucket versioning |
| Multipart parts tăng không thấy object | Chưa complete, abort thiếu/lỗi | ListMultipartUploads/parts, lifecycle |
| Download trả file sai tenant | Tenant-scoped SQL/key policy sai | Security principal, DB query, key ownership |
| Test suite riêng xanh nhưng cùng chạy thì MinIO connection refused | TestContext giữ endpoint container đã stop | Lifecycle/context reuse, dynamic property |
| Test @Transactional không thấy cleanup | Fixture chưa commit, background thread khác transaction | Commit boundary và transaction visibility |
| CI disk đầy do upload tests | Multipart spool/multipart parts không dọn | Temp dirs, container volumes, abort finally |
| ETag khác hash file | Multipart upload/SSE/provider-specific ETag | Tính SHA-256 trên bytes thực |

### 24.3. Một tình huống thực tế

**Triệu chứng:** Hệ thống có 500 phiên RECEIVING hết hạn, MinIO chứa 400 objects dưới prefix private-uploads. Người dùng báo một số request 503, một số request 201 nhưng không tải file được.

Quy trình điều tra:

1. Phân nhóm phiên theo trạng thái/createdAt/expiresAt/error code, không xóa hết ngay.
2. Với nhóm 503, tìm object key theo uploadId và xác định storage PUT có thể đã commit không.
3. Với nhóm 201 nhưng không download được, xác minh metadata READY, tenant scope, HEAD/GET, checksum, bucket/versions.
4. Kiểm tra **cleanup worker**, claim generation, expired leases, DeleteObject ACK vs mark ABORTED.
5. Kiểm tra **late PUT** trong access logs: object LastModified sau thời điểm ABORTED.
6. Nếu dùng presigned URLs, xem TTL, thời điểm PUT bắt đầu, in-flight parts và complete/abort.
7. Chạy reconciliation trong dry-run/scope nhỏ; không bulk-delete theo một prefix không được xác minh.
8. Thêm tests cho failure window đã tìm thấy và alert orphan age/storage growth.

Kết luận không nên chỉ là “tăng HTTP timeout” hoặc “chạy DELETE thường xuyên hơn”. Timeout dài hơn có thể giảm triệu chứng nhưng không tạo transaction atomic giữa DB và object store; cleanup quyết liệt hơn có thể xóa file vẫn đang được upload nếu thiếu state guard.

## 25. Bài tập thực hành

### Bài tập A — Tạo state machine upload

Hệ thống cần upload PDF qua Spring MVC vào MinIO, metadata nằm ở PostgreSQL. Khi request thành công, file phải tải được; nếu upload lỗi cần dọn bytes.

Hãy:

1. Vẽ trạng thái **RECEIVING, READY, FAILED, CLEANING, ABORTED**.
2. Xác định điều kiện duy nhất cho phép chuyển sang READY.
3. Đặt transaction boundaries khi INSERT session, PUT S3 và UPDATE READY.
4. Giải thích vì sao một phương thức Java có @Transactional không đủ bảo vệ ba bước.
5. Viết integration test trên PostgreSQL/MinIO kiểm tra status, file bytes và checksum sau success.
6. Viết negative test khi checksum sai và chứng minh cleanup dọn object thực sự.

### Bài tập B — DB commit lỗi sau PutObject

Cho lịch:

~~~text
PostgreSQL INSERT RECEIVING → COMMIT
MinIO PutObject → ACK
PostgreSQL UPDATE READY → connection refused
Client nhận 503
~~~

Thiết kế:

- State còn trong database, object có thể tồn tại thế nào?
- HTTP error body nào an toàn và có mã máy đọc được?
- Client retry cùng uploadId sẽ gặp response gì theo contract?
- Reaper nên đợi bao lâu trước khi cleanup?
- Làm sao bảo đảm không trả READY khi UPDATE DB không commit?
- Vì sao **DeleteObject ngay trong catch** vẫn không tạo atomic transaction?

Thêm một test fault injection dùng MinIO thật và DB lỗi được chèn đúng điểm; không chỉ mock cả hai hệ thống.

### Bài tập C — Không xóa nhầm object READY

Given:

~~~text
Upload U1: READY, expires_at ở quá khứ.
Upload U2: FAILED, expires_at ở quá khứ.
Upload U3: RECEIVING, expires_at ở tương lai.
~~~

When cleanup worker chạy:

1. U1 **không** được claim/delete.
2. U2 có thể claim và delete.
3. U3 chưa đủ điều kiện cleanup.

Viết SQL **FOR UPDATE SKIP LOCKED + conditional UPDATE** và JUnit test đọc lại PostgreSQL/MinIO. Giải thích vì sao SELECT trước rồi DELETE không bảo vệ được khi U1 đổi trạng thái giữa hai lệnh.

### Bài tập D — Late PUT sau ABORTED

Cho:

~~~text
T1 Uploader bắt đầu S3 PUT.
T2 Cleaner thấy session expired, chuyển CLEANING.
T3 Cleaner DELETE key, ACK và mark ABORTED.
T4 PUT cũ hoàn tất, object xuất hiện.
~~~

Hãy:

1. Giải thích vì sao **lease/fencing ở PostgreSQL** không ngăn được T4.
2. Chứng minh uploader không thể chuyển ABORTED thành READY.
3. Viết test mô phỏng storage PUT đến muộn, assert trạng thái orphan.
4. Thiết kế reconciliation worker chạy lại sau grace, đối chiếu DB và DELETE đúng key.
5. Nêu rủi ro nếu uploadId/key cũ được tái sử dụng và cách loại bỏ rủi ro.
6. Nêu cơ chế lifecycle cuối cùng cho orphan không còn row DB.

### Bài tập E — HTTP timeout không chứng minh thất bại

Client gửi uploadId=U và thấy 504 từ reverse proxy. Server đã PUT S3 và commit READY nhưng response bị mất.

Hãy:

- Đề xuất **GET status(U)** với tenant authentication.
- Xác định behavior khi retry U cùng size/SHA.
- Xác định behavior khi retry U khác bytes.
- Nêu trường hợp server vẫn RECEIVING và cách backoff.
- Thiết kế integration test với HTTP server RANDOM_PORT và fault proxy để cắt response sau commit.
- Giải thích vì sao MockMvc không phải bằng chứng thực về TCP disconnect.

### Bài tập F — Multipart parts chưa được complete

Một 200 MiB video được chia thành 20 parts, client rớt mạng sau part thứ 7.

Thiết kế:

1. Metadata cần lưu S3 uploadId, object key, part numbers/ETags và owner.
2. Khi nào dùng UploadPart retry, khi nào AbortMultipartUpload?
3. Vì sao DeleteObject không thay được AbortMultipartUpload?
4. Vì sao ETag của multipart object không được coi là MD5 toàn file?
5. Viết JUnit test với MinIO: create, upload part, abort, verify không còn phiên chưa complete.
6. Nêu rủi ro UploadPart vẫn in-flight khi Abort đã ACK.
7. Thiết kế lifecycle rule dọn incomplete multipart sau khi backend không còn khả năng xử lý.

### Bài tập G — Presigned URL và quyền tenant

Một frontend muốn upload trực tiếp lên object storage.

Hãy đề xuất contract:

~~~text
POST /uploads/init → uploadId + presigned URL + expiresAt
PUT bytes tới storage
POST /uploads/{uploadId}/complete
GET /uploads/{uploadId}/status
~~~

Trả lời:

- URL được ký cho method/key/bucket/headers nào?
- Tenant ID đến từ đâu?
- Vì sao không cho client quyết định objectKey tự do?
- Complete endpoint kiểm tra HEAD, size, checksum và DB state ra sao?
- Khi URL hết hạn, một PUT đã được chấp nhận có thể còn chạy không?
- Nếu client không gọi complete, ai cleanup và sau bao lâu?
- Làm sao tránh đưa presigned URL chứa signature vào logs/analytics?

### Bài tập H — Reconciliation trên bucket versioned

Một file READY từng có hai object versions. Sau khi người dùng yêu cầu xóa, server gửi **DeleteObject không kèm versionId** và nhận ACK.

Hãy:

1. Phân biệt delete marker và xóa object versions thật.
2. Kiểm tra Object Lock/legal hold/retention policies.
3. Đề xuất metadata cần lưu nếu muốn gắn một receipt với đúng versionId.
4. Mô tả test provider-specific thay cho MinIO unversioned test.
5. Xác định khi nào compliance/retention không cho phép xóa hoàn toàn.

### Bài tập I — Upload thành công nhưng file nguy hiểm

Một người dùng upload file có đuôi **.jpg** nhưng nội dung là HTML.

Hãy:

- Chọn giới hạn size, MIME allowlist, content sniffing và virus scanning.
- Thêm trạng thái **STORED_UNSCANNED/SCANNING/QUARANTINED** trước READY.
- Thiết kế download chỉ cho file READY và user được quyền.
- Kiểm tra **Content-Disposition**, **nosniff** và tách domain tải untrusted content.
- Viết test file giả an toàn để chứng minh MIME header không được tin tuyệt đối.

### Bài tập J — Khi cleanup lỗi trong CI

Trên CI, các test upload riêng lẻ xanh nhưng chạy song song thì có lúc object bị xóa nhầm hoặc S3 connection refused.

Hãy điều tra:

1. Hai tests có trùng object key/bucket prefix không?
2. Test nào đang chạy ListObjects rồi DELETE toàn bucket?
3. Spring TestContext có giữ endpoint của MinIO container đã stop không?
4. Worker cleanup scheduler có vô tình bật giữa tests không?
5. Fixture đã commit trước khi background worker bắt đầu chưa?
6. Có DELETE/Abort trong finally khi test fail giữa chừng không?
7. JUnit reports có lưu secret, presigned URL hay file contents không?

**Tiêu chí đạt:** Không giải quyết bằng cách thêm Thread.sleep ngẫu nhiên hoặc tắt tất cả assertions về cleanup.

## 26. Checklist review upload dở dang, lỗi mạng và cleanup

### 26.1. Giao thức upload và dữ liệu

- [ ] Phân biệt **HTTP multipart/form-data**, **S3 multipart upload**, resumable protocol và single PutObject.
- [ ] Có trạng thái rõ: RECEIVING/READY/FAILED/CLEANING/ABORTED hoặc workflow tương đương.
- [ ] READY chỉ được commit sau khi bytes/checksum/validation đạt contract.
- [ ] DB metadata là nguồn quyết định **file có được download hay không**, không chỉ dựa vào object tồn tại.
- [ ] Có uploadId/idempotency key rõ; retry cùng payload sau READY không PUT lại.
- [ ] Retry cùng uploadId nhưng size/hash khác bị từ chối, không overwrite object cũ.
- [ ] Object key do server tạo từ định danh an toàn, không dùng raw filename.
- [ ] Size và SHA-256 được kiểm tra trên bytes thực, không tin client Content-Length/MIME tuyệt đối.
- [ ] Không coi ETag là MD5 toàn file trong mọi chế độ storage/multipart/SSE.
- [ ] Có giới hạn ở proxy/servlet/service và backpressure cho large uploads.
- [ ] Có access control và trạng thái scan nếu cần kiểm tra file nguy hiểm.

### 26.2. Transaction, timeout và failure windows

- [ ] Đã xác định rõ **PostgreSQL không cùng ACID transaction với S3**.
- [ ] INSERT session commit trước khi thực hiện network PUT dài; không giữ DB lock/connection quá lâu.
- [ ] Mark READY chỉ cập nhật row còn đúng state, tenant và deadline.
- [ ] S3 PUT success + DB finalize error không trả READY.
- [ ] Storage/client timeout được coi là **unknown outcome** khi phù hợp, không tự suy ra object vắng.
- [ ] Client mất HTTP response sau READY có thể hỏi trạng thái hoặc retry cùng uploadId.
- [ ] Checksum mismatch sau PUT tạo state cần cleanup, không bỏ mặc object.
- [ ] Không dùng retry vô hạn/ghi đè key thiếu guard khi storage timeout.
- [ ] Không lưu original filename, JWT, credentials, internal host/SQL trong public errors.

### 26.3. Cleanup, lease và reconciliation

- [ ] Cleanup query **không chọn READY**, kể cả khi createdAt/expiresAt đã cũ.
- [ ] Claim dùng PostgreSQL conditional update + FOR UPDATE SKIP LOCKED khi có nhiều workers.
- [ ] Lease owner/deadline/generation có semantics và timeout hữu hạn.
- [ ] Worker DELETE object ngoài DB transaction claim, mark ABORTED sau storage ACK.
- [ ] Conditional mark ABORTED bảo vệ khỏi stale cleanup owner.
- [ ] Cleaner crash sau DELETE trước DB mark có thể retry DELETE idempotent.
- [ ] Cleaner crash sau claim có thể reclaim khi lease hết.
- [ ] Có test **cleanup claim trước READY**, uploader không thể finalize.
- [ ] Có test **READY object** không bị stale-upload cleaner xóa.
- [ ] Không coi lease hết là S3 PUT hoặc DELETE của worker cũ đã ngừng.
- [ ] Có xử lý **late PUT sau DELETE**, object có thể xuất hiện khi row đã ABORTED.
- [ ] Có reconciliation lặp hoặc object inventory/lifecycle cho orphan từ late writes.
- [ ] ABORTED keys không được tái sử dụng trong mô hình reconciliation của bài.
- [ ] Có retention/audit/backoff và quota cho cleanup; không xóa toàn bucket tùy tiện.
- [ ] Với bucket versioned, hiểu delete marker/versionId/Object Lock.
- [ ] Có metrics expired leases, orphan age, failed deletions và ready-but-missing-object.

### 26.4. Multipart và presigned URLs

- [ ] S3 multipart lưu được storage uploadId/parts/ETags theo đúng tenant.
- [ ] AbortIncompleteMultipartUpload/lifecycle được cấu hình nếu dùng multipart parts dài.
- [ ] AbortMultipartUpload được dùng cho incomplete parts, không chỉ DeleteObject.
- [ ] CompleteMultipartUpload có test bytes đúng thứ tự và checksum toàn file.
- [ ] Có policy cho in-flight UploadPart sau khi Abort được ACK.
- [ ] Direct upload presigned URL có scope/method/key/TTL và quota phù hợp.
- [ ] Complete endpoint không tin client tự khai uploaded=true, phải verify storage/DB state.
- [ ] URL đã ký không được log/lộ qua query/traces, và hết hạn không đồng nghĩa PUT đang chạy đã dừng.
- [ ] Download status và presigned GET chỉ cấp cho user/tenant được phép và object READY.

### 26.5. JUnit, Testcontainers và CI

- [ ] Có integration test **MockMvc → Spring service → PostgreSQL và MinIO thật**.
- [ ] Test successful upload đọc lại DB READY, S3 HEAD/GET và so byte-for-byte + SHA-256.
- [ ] Test idempotent retry và conflict khi cùng uploadId khác hash/size.
- [ ] Test invalid checksum/multipart validation không ghi object/metadata.
- [ ] Test 401/403 chứng minh cả HTTP status lẫn **không có side effects**.
- [ ] Test checksum mismatch nhận FAILED, sau cleanup thành ABORTED và object bị xóa.
- [ ] Có fault injection sau PutObject ACK nhưng trước result/finalize để thấy orphan candidate.
- [ ] Có test cleanup DELETE ACK nhưng DB chưa mark và reclaim sau lease.
- [ ] Có test late PUT sau ABORTED rồi reconciliation dọn object.
- [ ] Có test S3 multipart abort/complete trên MinIO thật; Abort test không để lại parts khi fail.
- [ ] Có test presigned URL/real socket khi hợp đồng yêu cầu; không coi MockMvc là network disconnect test.
- [ ] Spring TestContext cache cùng lifecycle MinIO/PostgreSQL container, không trỏ vào endpoint đã stop.
- [ ] Fixture có UUID/prefix riêng; AfterEach chỉ xóa đúng file/row thuộc test.
- [ ] Không dựa vào rollback của JUnit để xóa S3 side effects.
- [ ] Async/fault tests dùng hook, barrier, timeout và polling có state signal, không chỉ Thread.sleep.
- [ ] CI dùng runtime cho Testcontainers, pinned images, dynamic ports, Gradle/JUnit tasks phù hợp.
- [ ] Không chạy test trên bucket/database production; secrets/presigned URLs được redacted khỏi logs/reports.
- [ ] Báo cáo ghi rõ ranh giới đã kiểm tra: DB state, MinIO behavior, HTTP auth, S3 multipart, fault injection hay provider-specific behavior.

**Ghi nhớ:** Upload là một **workflow trải qua HTTP, database và object storage**, không phải một lệnh ghi tệp atomic. Một response lỗi hoặc timeout **không chứng minh bytes chưa tồn tại**, còn một object được PUT thành công **không chứng minh metadata READY đã commit**. Cần **uploadId idempotent, checksum trên bytes, state transition có điều kiện, cleanup với lease/owner fencing và reconciliation cho late writes**, đồng thời phân biệt **single PUT, S3 multipart và presigned upload**. Hãy dùng **JUnit, Spring TestContext, MockMvc, PostgreSQL và MinIO Testcontainers** để kiểm tra cả metadata lẫn object thật, giữ fixture độc lập và nêu đúng giới hạn bằng chứng trong CI.
