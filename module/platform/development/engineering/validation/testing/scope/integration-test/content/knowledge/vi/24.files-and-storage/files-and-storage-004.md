# Tích hợp object storage với bucket hoặc vùng dữ liệu riêng

## 1. Mục tiêu và bối cảnh

Trong chương **Tệp và lưu trữ**, thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu phải giúp tạo bộ test ổn định trong CI.

Một hệ thống quản lý tài liệu cho phép khách hàng tải lên hợp đồng PDF, hình ảnh và báo cáo. Metadata có thể nằm trong PostgreSQL, còn bytes tệp nằm trên Amazon S3 hoặc dịch vụ **S3-compatible object storage**. Các câu hỏi cần kiểm tra không chỉ là “method upload đã được gọi chưa?”, mà là:

- Bytes thực sự được gửi tới **bucket nào**, **object key nào** và có đọc lại nguyên vẹn không?
- Metadata như `Content-Type`, kích thước, user metadata hoặc checksum có được ghi/đọc đúng?
- Hai tenant, hai bộ test hoặc hai môi trường có vô tình dùng chung vùng dữ liệu không?
- Liệt kê theo prefix có làm lộ object của tenant khác hoặc lẫn dữ liệu từ lần chạy trước?
- Khi object không tồn tại, thiếu quyền hoặc endpoint lỗi, adapter trả về phản hồi nghiệp vụ thế nào?
- Khi lưu object thành công nhưng ghi DB thất bại (hoặc ngược lại), ai dọn object mồ côi?
- Test dùng credentials quản trị MinIO có thực sự chứng minh IAM policy production không?

**Mục tiêu của bài:** tổ chức bucket/prefix riêng cho integration tests; dựng object store cục bộ bằng Testcontainers; giữ AWS SDK S3 client và adapter thực; kiểm tra `put/get/head/list/delete` bằng JUnit; tích hợp Spring TestContext; thiết kế negative cases, isolation, transaction và bảo mật trong CI.

> **Nguyên tắc:** mock `StorageGateway` chỉ chứng minh service gọi interface. Muốn xác minh object storage thực sự lưu bytes và metadata, hãy giữ **adapter + SDK + giao thức S3 thật**, chỉ thay cloud provider bên ngoài bằng một object storage instance kiểm soát được.

## 2. Object storage không phải thư mục trên ổ đĩa

Một object trong S3-style storage được định danh chủ yếu bằng **bucket** và **key**. Object chứa bytes cùng hệ metadata; một số hệ thống còn có version ID khi bật versioning.

```text
Endpoint: http://localhost:<dynamic-port>
Bucket:   it-documents-9d35...
Key:      runs/run-42/tenants/T-17/files/F-99
Body:     <bytes của PDF>
Type:     application/pdf
Metadata: uploaded-by=test-service
```

Trong key `runs/run-42/tenants/T-17/files/F-99`, dấu `/` thường chỉ là **ký tự trong tên key**. Với S3, “folder” hiển thị trong console chủ yếu là kết quả của **prefix/delimiter**, không phải thư mục POSIX bảo đảm `mkdir`, rename nguyên tử hoặc khóa thư mục.

### 2.1. Các khái niệm

| Thành phần | Vai trò | Cạm bẫy integration test |
| --- | --- | --- |
| Endpoint | Địa chỉ SDK gửi request S3 | Test trỏ nhầm AWS thật thay vì localhost. |
| Region | Cấu hình region dùng để signing/request | Region không khớp endpoint/bucket policy. |
| Credentials | Xác thực API calls | Dùng credential production trong CI hoặc giả định root key đại diện IAM. |
| Bucket | Namespace tài nguyên mức cao; policy/lifecycle/versioning thường cấu hình tại bucket | Test tạo/xóa nhầm bucket dùng chung. |
| Object key | Tên định danh object trong bucket, có thể chứa `/` | Nối raw user input gây prefix confusion hoặc truy cập cross-tenant. |
| Prefix | Chuỗi mở đầu của key để tổ chức/liệt kê | Prefix không tự là ranh giới bảo mật. |
| User metadata | Cặp key/value gắn với object | Không phải DB metadata có thể transaction cùng PostgreSQL. |
| ETag/checksum | Thông tin integrity theo storage/provider | ETag **không luôn là MD5**, nhất là multipart/SSE. |
| Version ID | Định danh version khi bật versioning | Delete marker/versioning có thể thay đổi kết quả GET/LIST. |
| Presigned URL | Capability URL có chữ ký/hạn dùng cho operation cụ thể | URL là thông tin nhạy cảm, không log hoặc gửi cho tenant khác. |

### 2.2. Những điều có thể và không thể suy từ `putObject` thành công

Sau khi `S3Client.putObject` trả thành công, adapter có bằng chứng provider/storage server đã **chấp nhận thao tác theo giao thức và chính sách của nó**. Điều đó không tự chứng minh:

- Metadata PostgreSQL đã commit.
- CDN/cache đã nhìn thấy nội dung mới.
- Antivirus/scan/thumbnail pipeline đã xử lý xong.
- Object được phép truy cập từ tenant khác.
- Lifecycle/replication/backup/mã hóa production đã đúng.
- Object có thể đọc mãi mãi bất chấp retention/cleanup/quota.

AWS S3 hiện có các bảo đảm nhất quán mạnh cho PUT/GET/LIST ở nhiều operation thông thường, nhưng **không được suy rằng mọi S3-compatible implementation hoặc mọi thành phần CDN/cache/replication đều có cùng hành vi**. Một bài test nên xác định service và lớp consistency đang thử, không tự áp dụng `Thread.sleep` vô điều kiện sau mỗi PUT.

## 3. Hai mô hình cô lập: bucket riêng và vùng dữ liệu riêng bằng prefix

```mermaid
flowchart TB
    T["Test suite / Application"] --> C["S3Client thật"]
    C --> B1[("Bucket riêng: it-suite-A")]
    C --> B2[("Bucket riêng: it-suite-B")]
    C --> B3[("Bucket dùng chung: it-shared")]
    B3 --> P1["prefix runs/run-A/..."]
    B3 --> P2["prefix runs/run-B/..."]
    P1 --> TA["tenant-1 objects"]
    P1 --> TB["tenant-2 objects"]
```

### 3.1. Bucket riêng cho suite/test class

Ví dụ:

```text
it-documents-ci-a8d9a
it-documents-ci-b712c
```

Ưu điểm: phạm vi tài nguyên rõ, dễ gán policy/retention riêng, có thể xóa toàn bộ bucket khi teardown an toàn. Nhược điểm: tạo nhiều buckets có overhead/quota; trên AWS tên bucket cần tuân quy tắc đặt tên và có tính duy nhất trong phạm vi namespace tương ứng; bucket không phải tài nguyên sinh ra vô hạn cho mỗi test method.

Thường hợp lý: **một bucket cho mỗi suite/class/CI run**, bên dưới dùng prefix riêng theo test case. Với MinIO Testcontainers ephemeral, một bucket riêng của class cũng đủ để tránh đụng dữ liệu của project khác.

### 3.2. Cùng bucket, prefix riêng theo run hoặc tenant

Ví dụ:

```text
Bucket: it-documents

runs/run-a1/tenants/tenant-a/files/<UUID>
runs/run-a1/tenants/tenant-b/files/<UUID>
runs/run-b7/tenants/tenant-a/files/<UUID>
```

Ưu điểm: giảm việc tạo bucket, dễ chạy tests độc lập bằng key unique, đơn giản khi ứng dụng production vốn dùng một bucket. Nhược điểm: mọi object vẫn nằm trong **cùng bucket**; permissions/lifecycle/quota thường đòi cấu hình cẩn thận hơn; một lệnh list/delete không giới hạn có thể làm ảnh hưởng vùng khác.

**Prefix phải có dấu phân cách đúng.** Lọc bằng `tenants/a` có thể match `tenants/abc`; prefix `tenants/a/` tránh một phần collision này. Tốt hơn nữa, xây key từ UUID hoặc định danh đã được validate, không lấy nguyên tên file/tenant ID từ request.

### 3.3. Khác biệt bảo mật: prefix không tự chặn quyền

`getObject(bucket, key)` với quyền root trên MinIO có thể đọc **mọi key** trong bucket, bất kể prefix. Do đó:

- Key naming bảo đảm **phân tách logic** và tránh vô tình lẫn object.
- IAM/bucket policy hoặc application authorization mới bảo vệ **quyền truy cập**.
- Với Amazon S3, policy cho `s3:GetObject`/`PutObject` phải ràng buộc object-resource ARN theo prefix; điều kiện `s3:prefix` chủ yếu áp dụng cho các thao tác như `ListBucket`, không thể dùng một điều kiện list để suy `GetObject` bị chặn.
- Nếu server-side bucket policy chưa được đưa vào local test, bài test dùng root credentials **không thể kết luận IAM production an toàn**.

| Mục tiêu | Mức kiểm thử phù hợp |
| --- | --- |
| Đảm bảo adapter dùng đúng bucket/prefix | Integration test S3-compatible server. |
| Đảm bảo tenant A không đọc được key tenant B **qua ứng dụng** | API/service authorization + storage adapter thật. |
| Đảm bảo IAM role tenant A không đọc được object tenant B | Test với credentials bị giới hạn và bucket/IAM policy hoặc AWS test account. |
| Đảm bảo bucket policy, SSE-KMS, Object Lock của AWS | Cloud-specific integration/policy-as-code checks; MinIO không thể chứng minh mọi hành vi AWS. |

## 4. Chọn ranh giới kiểm thử phù hợp

| Lớp | Giữ thật | Thay thế | Có thể khẳng định |
| --- | --- | --- | --- |
| Unit service | Service logic | `ObjectStorageGateway` bằng Mockito | Use case gọi storage theo ý định; không có object bytes thực. |
| Client component test | Key builder/SDK adapter | HTTP mock protocol hoặc custom S3 client mock | Request construction; không cần object server. |
| Object storage integration test | Storage adapter + AWS SDK v2 + HTTP S3 | AWS thật bằng MinIO/Testcontainers | PUT/GET/HEAD/LIST/DELETE, bytes, key, metadata ở endpoint S3-compatible cục bộ. |
| Full API/storage test | Controller, auth, service, DB/S3 adapter | Storage cloud bằng MinIO | HTTP upload/download, auth, DB metadata và object storage tương tác thật. |
| Cloud integration/contract | IAM, bucket config, AWS S3, KMS/region | Chỉ tài nguyên sản xuất bằng môi trường thử | AWS-specific policies/behavior của account test. |

**MinIO là một S3-compatible implementation**, không phải một bản sao AWS tuyệt đối. Các đặc tính như SSE-KMS, bucket-owner enforced ACLs, cross-region replication, versioned delete semantics, advanced IAM condition keys hoặc presigned URL qua proxy cần bài test riêng nếu hệ thống phụ thuộc vào chúng.

Một bộ test nên nhiều trường hợp nhanh trên MinIO, ít trường hợp contract/cloud-specific hơn trên môi trường sandbox có kiểm soát. Không nên gọi AWS production chỉ để xác minh JSON metadata đơn giản.

## 5. Hợp đồng nghiệp vụ minh họa

Một dịch vụ tệp cho phép:

```text
upload(tenantId, fileId, bytes, contentType)
    -> lưu object tại <namespace>/tenants/<tenantId>/files/<fileId>

download(tenantId, fileId)
    -> trả lại đúng bytes đã upload hoặc lỗi không tìm thấy

head(tenantId, fileId)
    -> xác minh Content-Type, kích thước, user metadata

listKeys(tenantId)
    -> chỉ các keys thuộc prefix của tenant trong namespace

delete(tenantId, fileId)
    -> xóa object thuộc đúng tenant/prefix
```

Các ID là `UUID` do ứng dụng cấp/validate. Không dùng raw `originalFilename` để tạo tên key. Tên file gốc có thể chứa `../`, Unicode bất thường, ký tự `/`, whitespace và dữ liệu nhạy cảm; nên chỉ lưu filename đã kiểm soát trong **metadata nghiệp vụ**, không tự biến nó thành đường dẫn truy cập storage.

### 5.1. Quy ước key và nguyên tắc an toàn

Ví dụ:

```text
namespace = it/run-df41/
tenantId  = 35b03b39-1f23-4db1-a641-7cfc14fb950c
fileId    = 3eaed2e4-ae17-4c81-a806-cf3a5397331e

key = it/run-df41/tenants/35b03b39-1f23-4db1-a641-7cfc14fb950c/
      files/3eaed2e4-ae17-4c81-a806-cf3a5397331e
```

Thực tế key là **một chuỗi liền**; ví dụ xuống dòng cho dễ đọc. Bucket/key names nên tuân quy tắc của chính object storage. Mẫu:

- Namespace cố định từ cấu hình đáng tin của ứng dụng/test harness.
- Tenant ID là UUID, không lấy tùy ý từ HTTP query.
- File ID là UUID duy nhất, giúp chống collision giữa các test.
- Không suy loại file chỉ từ extension; `Content-Type` có thể do người dùng khai sai và cần validation/file scanning theo policy.
- Không cho user kiểm soát bucket, root prefix hoặc endpoint bằng input chưa được ủy quyền.

## 6. Cấu hình AWS SDK for Java v2 cho object storage

Ví dụ dùng `software.amazon.awssdk:s3` (AWS SDK for Java v2) với `S3Client` synchronous. Adapter tạo request thật qua endpoint S3 tương thích.

### 6.1. Cấu hình Spring bean tách biệt endpoint/bucket/credentials

```java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;

@Configuration(proxyBeanMethods = false)
public class ObjectStorageConfiguration {

    @Bean(destroyMethod = "close")
    S3Client s3Client(Environment env) {
        return S3Client.builder()
                .endpointOverride(URI.create(env.getRequiredProperty(
                        "storage.endpoint")))
                .region(Region.of(env.getRequiredProperty(
                        "storage.region")))
                .credentialsProvider(
                        StaticCredentialsProvider.create(
                                AwsBasicCredentials.create(
                                        env.getRequiredProperty(
                                                "storage.access-key"),
                                        env.getRequiredProperty(
                                                "storage.secret-key"))))
                .forcePathStyle(true)
                .build();
    }

    @Bean
    ObjectStorageGateway objectStorageGateway(
            S3Client s3,
            Environment env) {
        return new ObjectStorageGateway(
                s3,
                env.getRequiredProperty("storage.bucket"),
                env.getRequiredProperty("storage.namespace"));
    }
}
```

**Vì sao `forcePathStyle(true)`?** Với bucket-style hostname, SDK có thể xây URL theo dạng `bucket.example.test`. Trong MinIO Testcontainers tại `http://localhost:<port>`, dùng path-style `/bucket/key` giúp SDK gọi đúng endpoint không cần wildcard DNS hoặc TLS certificate cho bucket subdomain. Trên AWS thật, lựa chọn addressing style phụ thuộc region, endpoint và policy; không nên dùng cấu hình test để suy rằng mọi endpoint production cần `forcePathStyle`.

`StaticCredentialsProvider` ở đây phục vụ **fixture test**. Trong production AWS, ưu tiên IAM role/workload identity/default credential chain được cấp quyền tối thiểu, tránh hardcode permanent access key trong source. Bài test nên chứng minh endpoint test và key giả thực sự được inject, không vô tình kế thừa profile AWS trên máy phát triển.

### 6.2. Storage gateway xây key từ identifiers đáng tin

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

import software.amazon.awssdk.core.ResponseBytes;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Request;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Response;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

public final class ObjectStorageGateway {

    private final S3Client s3;
    private final String bucket;
    private final String root;

    public ObjectStorageGateway(
            S3Client s3, String bucket, String namespace) {
        this.s3 = Objects.requireNonNull(s3);
        if (bucket == null || bucket.isBlank()) {
            throw new IllegalArgumentException("bucket required");
        }
        if (namespace == null || namespace.isBlank()
                || namespace.startsWith("/")
                || namespace.contains("..")
                || namespace.contains("//")) {
            throw new IllegalArgumentException(
                    "unsafe namespace");
        }
        this.bucket = bucket;
        this.root = namespace.endsWith("/")
                ? namespace : namespace + "/";
    }

    private String tenantPrefix(UUID tenantId) {
        Objects.requireNonNull(tenantId);
        return root + "tenants/" + tenantId + "/";
    }

    public String key(UUID tenantId, UUID fileId) {
        Objects.requireNonNull(fileId);
        return tenantPrefix(tenantId) + "files/" + fileId;
    }

    public void upload(
            UUID tenantId, UUID fileId,
            byte[] bytes, String contentType) {
        Objects.requireNonNull(bytes);
        if (bytes.length == 0 || bytes.length > 2_000_000) {
            throw new IllegalArgumentException(
                    "file size outside demo limit");
        }
        if (contentType == null || contentType.isBlank()) {
            throw new IllegalArgumentException(
                    "content type required");
        }

        String objectKey = key(tenantId, fileId);
        PutObjectRequest put = PutObjectRequest.builder()
                .bucket(bucket)
                .key(objectKey)
                .contentType(contentType)
                .metadata(Map.of(
                        "tenant-id", tenantId.toString()))
                .build();

        s3.putObject(put, RequestBody.fromBytes(bytes));
    }

    public byte[] download(UUID tenantId, UUID fileId) {
        ResponseBytes<GetObjectResponse> response =
                s3.getObjectAsBytes(
                        GetObjectRequest.builder()
                                .bucket(bucket)
                                .key(key(tenantId, fileId))
                                .build());
        return response.asByteArray();
    }

    public void delete(UUID tenantId, UUID fileId) {
        s3.deleteObject(DeleteObjectRequest.builder()
                .bucket(bucket)
                .key(key(tenantId, fileId))
                .build());
    }

    public List<String> listKeys(UUID tenantId) {
        List<String> result = new ArrayList<>();
        String continuation = null;
        do {
            var request = ListObjectsV2Request.builder()
                    .bucket(bucket)
                    .prefix(tenantPrefix(tenantId));
            if (continuation != null) {
                request.continuationToken(continuation);
            }
            ListObjectsV2Response page =
                    s3.listObjectsV2(request.build());
            page.contents().forEach(object ->
                    result.add(object.key()));
            continuation = page.nextContinuationToken();
        } while (continuation != null);
        return result;
    }
}
```

Đây là **adapter minh họa có giới hạn size đơn giản**, không phải hệ upload production hoàn chỉnh. File lớn cần streaming/multipart và giới hạn upload ở API, checksum/virus scan, content sniffing, retry policy, timeout và memory control. `getObjectAsBytes` tải toàn bộ object vào RAM; không dùng cho video/file gigabyte.

Điểm chính của adapter là:

1. **Bucket** được inject từ cấu hình, không lấy trực tiếp từ request.
2. **Key** được dựng từ namespace, tenant ID và file ID đáng tin (UUID).
3. `upload` gửi bytes thật qua AWS SDK, kèm `Content-Type` và user metadata.
4. `download` lấy bytes thật từ storage, không trả stub value do mock.
5. `listKeys` dùng **prefix có slash cuối** và continuation token để không bỏ sót trang sau.
6. `delete` chỉ dựng key trong chính namespace của tenant mà caller đã được phép thao tác.

**Ranh giới phân quyền:** `ObjectStorageGateway` ở đây là tầng persistence adapter, không tự xác định caller có thuộc tenant ID được truyền hay không. API/service phải lấy tenant ID từ authenticated principal hoặc xác minh quyền trước khi gọi. Nếu user được tự cung cấp tenant ID vào method không kiểm tra, key naming **không chặn** truy cập cross-tenant.

### 6.3. Thông tin cần kiểm tra bằng HEAD

`HEAD` không tải body mà trả metadata của object. AWS SDK:

```java
var head = s3.headObject(HeadObjectRequest.builder()
        .bucket(bucket)
        .key(gateway.key(tenantId, fileId))
        .build());

assertThat(head.contentType())
        .isEqualTo("application/pdf");
assertThat(head.contentLength())
        .isEqualTo(pdfBytes.length);
assertThat(head.metadata())
        .containsEntry("tenant-id", tenantId.toString());
```

Đoạn này giả định `s3` và `gateway` là client/bean thực trong test và `pdfBytes` là fixture. **Không coi HEAD thành công là chứng minh bytes đúng:** để kiểm tra nội dung nguyên vẹn, cần download rồi so byte array/checksum theo hợp đồng.

Đừng mặc định `eTag` bằng MD5 của file. Với multipart upload, SSE và một số implementation, ETag có thể không có ý nghĩa MD5; nếu cần checksum mạnh, dùng trường checksum tương ứng hoặc tính SHA-256 trên bytes **được đọc lại**, rồi so giá trị mong đợi theo contract.

## 7. Dựng MinIO với Testcontainers và Spring TestContext

Mục tiêu setup: mỗi test suite sở hữu một instance object storage cục bộ, một bucket riêng và một namespace có UUID; Spring tạo `S3Client` thật với endpoint/credentials của container **trước khi** adapter được khởi tạo.

### 7.1. Phụ thuộc cần thiết

Ví dụ bên dưới cần các thư viện tương thích version của dự án:

| Thành phần | Dependency/capability | Vai trò |
| --- | --- | --- |
| AWS SDK for Java v2 | `software.amazon.awssdk:s3` | HTTP S3 client, request/response, signing. |
| Spring Framework Test/JUnit 5 | `spring-test`, `spring-junit-jupiter` và JUnit Jupiter | Spring TestContext/`@DynamicPropertySource`. |
| Testcontainers | Core và JUnit Jupiter integration | Khởi động MinIO trong Docker. |
| AssertJ | `assertj-core` hoặc qua starter test | Assertion bytes/metadata/error. |
| MinIO image | `minio/minio` tag đã khóa/được CI chấp nhận | S3-compatible test server. |

Nếu dự án Spring Boot đã quản lý versions, dùng BOM/starter phù hợp; không kết hợp phiên bản Testcontainers, AWS SDK, Docker image ngẫu nhiên rồi xem lỗi khởi động là lỗi storage adapter.

**Lưu ý:** MinIO có thể thay đổi cách phân phối image/tag và health endpoint theo release; ví dụ dùng một tag minh họa đã được nhóm **xác nhận tồn tại trong image registry/mirror của CI**. Khi triển khai thực tế, pin digest/tag đã kiểm tra thay vì dùng `latest` để test không bị thay đổi môi trường đột ngột.

### 7.2. Test harness: container, bucket và dynamic properties

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.CreateBucketRequest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@SpringJUnitConfig(classes = ObjectStorageConfiguration.class)
class ObjectStorageIntegrationTest {

    private static final String ACCESS = "local-minio-user";
    private static final String SECRET = "local-minio-password-123";

    private static final String BUCKET =
            "it-documents-" + UUID.randomUUID();

    private static final String NAMESPACE =
            "runs/" + UUID.randomUUID() + "/";

    @Container
    static final GenericContainer<?> minio =
            new GenericContainer<>(
                    DockerImageName.parse(
                        "minio/minio:RELEASE.2024-06-13T22-53-53Z"))
                    .withEnv("MINIO_ROOT_USER", ACCESS)
                    .withEnv("MINIO_ROOT_PASSWORD", SECRET)
                    .withCommand("server", "/data")
                    .withExposedPorts(9000)
                    .waitingFor(Wait.forHttp(
                            "/minio/health/ready").forPort(9000));

    static String endpoint() {
        return "http://" + minio.getHost() + ":"
                + minio.getMappedPort(9000);
    }

    static S3Client bootstrapClient() {
        return S3Client.builder()
                .endpointOverride(URI.create(endpoint()))
                .region(Region.US_EAST_1)
                .credentialsProvider(
                        StaticCredentialsProvider.create(
                                AwsBasicCredentials.create(
                                        ACCESS, SECRET)))
                .forcePathStyle(true)
                .build();
    }

    @DynamicPropertySource
    static void storageProperties(DynamicPropertyRegistry registry) {
        registry.add("storage.endpoint",
                ObjectStorageIntegrationTest::endpoint);
        registry.add("storage.region", () -> "us-east-1");
        registry.add("storage.access-key", () -> ACCESS);
        registry.add("storage.secret-key", () -> SECRET);
        registry.add("storage.bucket", () -> BUCKET);
        registry.add("storage.namespace", () -> NAMESPACE);
    }

    @BeforeAll
    static void createBucket() {
        // @Container static được Testcontainers extension start
        // trước khi JUnit @BeforeAll tạo bucket.
        try (S3Client setup = bootstrapClient()) {
            setup.createBucket(CreateBucketRequest.builder()
                    .bucket(BUCKET)
                    .build());
        }
    }

    @Autowired S3Client s3;
    @Autowired ObjectStorageGateway storage;

    // Các @Test từ mục 8 đến 10 đặt tại đây.
}
```

**Vì sao không hardcode cổng?** `getMappedPort(9000)` lấy port host được Docker/Testcontainers cấp động, giúp các jobs CI không tranh `localhost:9000`. `minio.getHost()` không mặc định luôn là `localhost` khi Docker chạy từ môi trường đặc biệt; nên dùng phương thức Testcontainers cung cấp.

**Vì sao bucket random?** Tên bucket hợp lệ có chữ thường/chữ số/dấu gạch ngang và UUID, giảm va chạm với suite khác. Với AWS thật, bucket naming/ownership còn có quy tắc global/account-specific; đây chỉ là test trên instance MinIO riêng.

**Vì sao namespace random nếu bucket cũng random?** Vì bài học còn kiểm chứng **vùng dữ liệu riêng** như cách production có thể dùng chung bucket. Đối với test isolation, bucket + namespace + tenant UUID/file UUID tạo các lớp phân tách rõ.

**Lưu ý Testcontainers và Spring lifecycle:** `@Container` static thuộc lifecycle Testcontainers JUnit extension; `@DynamicPropertySource` đăng ký supplier lấy endpoint khi context tạo client bean; `@BeforeAll` tạo bucket trước khi test method gọi adapter. Khi tùy biến lifecycle hoặc tái sử dụng cached Spring context giữa class, phải bảo đảm endpoint không trỏ tới container đã dừng. Dùng context riêng/`@DirtiesContext` có chủ đích nếu cần.

`@SpringJUnitConfig` ở đây chỉ tải cấu hình storage Spring, **không tải toàn bộ Spring Boot application**. Nó kiểm chứng client wiring và real S3 IO với ít phụ thuộc. Nếu muốn test HTTP controller/security/DB metadata, hãy dùng `@SpringBootTest` tại bài test tích hợp rộng hơn.

### 7.3. Test server thật, client thật, không có mock adapter

Trong harness:

- `S3Client` là AWS SDK implementation thật.
- `ObjectStorageGateway` là bean thực chứa logic key/bucket/metadata.
- MinIO là service object storage chạy trong container với giao thức S3.
- `@DynamicPropertySource` bảo đảm các calls được gửi vào đúng endpoint cục bộ.
- Object bytes/metadata được giữ trong storage instance độc lập của suite.

Không dùng `@MockitoBean S3Client` hoặc `@MockBean ObjectStorageGateway` rồi tuyên bố đã kiểm tra upload/download object; hai cách đó loại bỏ ranh giới thực sự muốn thử.

## 8. Test upload → download: byte-level integrity và metadata

Test đầu tiên không nên chỉ assert `storage.upload(...)` không ném exception. Cần **đọc lại từ object store** và so bytes.

### 8.1. Fixture binary có cả byte không phải UTF-8

```java
@Test
void uploadsBinaryObjectAndReadsBackExactly() {
    UUID tenantId = UUID.randomUUID();
    UUID fileId = UUID.randomUUID();

    // Các bytes nhị phân; test không giả định file là text.
    byte[] content = new byte[]{
            0x25, 0x50, 0x44, 0x46, 0x00,
            (byte) 0xFF, (byte) 0x80, 0x01, 0x7F
    };

    storage.upload(
            tenantId, fileId,
            content, "application/pdf");

    byte[] downloaded =
            storage.download(tenantId, fileId);
    assertThat(downloaded).containsExactly(content);

    String expectedKey = NAMESPACE
            + "tenants/" + tenantId
            + "/files/" + fileId;

    assertThat(storage.key(tenantId, fileId))
            .isEqualTo(expectedKey);

    var head = s3.headObject(builder -> builder
            .bucket(BUCKET)
            .key(expectedKey));

    assertThat(head.contentLength())
            .isEqualTo(content.length);
    assertThat(head.contentType())
            .isEqualTo("application/pdf");
    assertThat(head.metadata())
            .containsEntry("tenant-id", tenantId.toString());
}
```

Kết luận có thể rút ra:

1. Java adapter tạo bucket/key đúng theo namespace.
2. AWS SDK gửi dữ liệu tới MinIO thật qua HTTP S3.
3. Object có thể đọc lại và **đúng từng byte**, kể cả `0xFF`/`0x80`.
4. `Content-Type`, `Content-Length` và user metadata đã được object server nhận và trả về.

Đoạn `0x25 0x50 0x44 0x46` gợi nhớ prefix của PDF nhưng **không phải một tệp PDF hợp lệ**. Fixture chỉ nhằm kiểm tra byte integrity; nếu hệ thống có chức năng parse/scan PDF, cần fixture PDF hợp lệ ở test tương ứng.

**Lưu ý:** nếu adapter compress/encrypt dữ liệu trước khi lưu, muốn kiểm tra wire bytes phải dùng direct SDK `getObject`/`getObjectAsBytes` so bytes được lưu; `storage.download` có thể đã giải nén/giải mã nên chỉ chứng minh round-trip nghiệp vụ. Trong adapter minh họa không có bước chuyển đổi, so input/download tương đương kiểm tra bytes object.

### 8.2. Kiểm tra checksum độc lập với ETag

Với binary integrity quan trọng, có thể tính SHA-256 của bản gốc và bản đọc lại:

```java
import java.security.MessageDigest;

byte[] before = MessageDigest
        .getInstance("SHA-256")
        .digest(content);
byte[] after = MessageDigest
        .getInstance("SHA-256")
        .digest(storage.download(tenantId, fileId));

assertThat(after).containsExactly(before);
```

Snippet cần method test khai báo `throws Exception` hoặc xử lý `NoSuchAlgorithmException`. So bytes nguyên văn vẫn là assertion trực tiếp mạnh nhất cho file nhỏ trong test. SHA-256 hữu ích khi kiểm tra luồng streaming/file lớn bằng digest thay vì giữ hai bản sao trong RAM.

Đừng chỉ so `ETag` với MD5; AWS S3 có thể dùng multipart upload và/hoặc encryption khiến ETag không phải MD5. Nếu có checksum API như `ChecksumSHA256`, cần hiểu checksum header và SDK behavior cụ thể của provider/phiên bản trước khi assert.

### 8.3. Tính toàn vẹn còn bao gồm kích thước

Test nên bắt các lỗi:

- Body bị truncate vì đọc InputStream chưa đủ.
- Chuyển bytes thành String rồi encode lại làm hỏng file.
- Sai `Content-Length` khiến server đọc thiếu.
- Dùng `getObjectAsBytes` với file lớn gây tiêu thụ RAM quá mức.
- Tệp bị ghi đè do file ID/key collision.

Với file lớn, dùng streaming InputStream/FileChannel, `RequestBody.fromInputStream` có content length chính xác hoặc S3 multipart/transfer manager phù hợp; phải đóng streams trong `try-with-resources` và test trường hợp failure/cleanup. Đừng mang phương pháp `byte[]` cho fixture 1 KB áp nguyên vào tải video nhiều GB.

## 9. Test LIST theo prefix: không lẫn tenant và không bỏ sót key

### 9.1. Hai tenant trong cùng bucket

```java
@Test
void listingOneTenantNeverIncludesOtherTenantKeys() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();

    UUID a1 = UUID.randomUUID();
    UUID a2 = UUID.randomUUID();
    UUID b1 = UUID.randomUUID();

    byte[] file = "fixture".getBytes(
            StandardCharsets.UTF_8);
    storage.upload(tenantA, a1, file, "text/plain");
    storage.upload(tenantA, a2, file, "text/plain");
    storage.upload(tenantB, b1, file, "text/plain");

    assertThat(storage.listKeys(tenantA))
            .containsExactlyInAnyOrder(
                    storage.key(tenantA, a1),
                    storage.key(tenantA, a2));

    assertThat(storage.listKeys(tenantB))
            .containsExactly(storage.key(tenantB, b1));
}
```

Vì `tenantA`/`tenantB` là UUID mới cho mỗi method, bài test không thể pass nhờ object cũ của suite khác. Bucket và namespace có thể được chia sẻ trong **class**, nhưng condition đã giới hạn đúng tenant prefix.

**Điều chưa được chứng minh:** quyền IAM thực chặn tenant A gọi direct S3 `GetObject` với key của B. Trong test root credentials vẫn có quyền; assertion này chứng minh code `listKeys` đã dùng đúng prefix, không phải chính sách access control của storage.

### 9.2. Không nhầm `ListObjectsV2` với listing đầy đủ chỉ một trang

Object storage thường phân trang kết quả LIST. Một lời gọi `listObjectsV2` không đảm bảo trả hết object trong bucket/prefix. Adapter ở mục 6 dùng `nextContinuationToken` cho tới khi hết trang.

Để chủ động kiểm tra pagination, cần tạo **nhiều objects hơn một trang do provider trả** hoặc có API/harness cấu hình `maxKeys` nhỏ và assert adapter nhận đủ. Ví dụ thử nghiệm nên làm một phiên bản adapter có tùy chọn page size = 2:

```text
Given: prefix chứa 5 objects
List page 1: 2 keys, continuation token A
List page 2: 2 keys, continuation token B
List page 3: 1 key, no continuation
Then: returned keys = 5 unique keys; không bỏ sót/nhân đôi
```

Mặc định nếu chỉ tạo ba object, MinIO/AWS S3 có thể trả cả ba trong một page, nên test đó **không bảo vệ pagination**. Đừng hardcode giả định “một list response = toàn bộ objects” trong production code.

### 9.3. Prefix collision và delimiter

Một filter:

```text
prefix = tenants/team-1
```

có thể match:

```text
tenants/team-1/files/abc
tenants/team-10/files/xyz
```

Nếu convention yêu cầu namespace tenant theo segment, hãy dùng:

```text
prefix = tenants/team-1/
```

Trong adapter minh họa, tenant ID là UUID và `tenantPrefix(...)` luôn kết thúc bằng `/`. Điều này giảm nguy cơ key collision nhưng **không thay thế** xác thực/ủy quyền tenant ở service.

### 9.4. Namespace riêng theo CI run

Thậm chí khi dùng chung bucket:

```text
runs/ci-109/classes/StorageIT/...
runs/ci-110/classes/StorageIT/...
```

test vẫn có thể liệt kê theo prefix được dành riêng cho run. Tuy nhiên cần cleanup lifecycle rõ ràng, nhất là trên cloud sandbox: một `LIST` theo prefix `runs/` không nên được dùng làm căn cứ xóa toàn bộ dữ liệu của nhiều pipelines đang chạy.

## 10. Test DELETE, NOT FOUND và tính lặp lại

### 10.1. Xóa đúng object trong namespace

```java
@Test
void deletingOneFileDoesNotDeleteAnotherTenantFile() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    UUID a = UUID.randomUUID();
    UUID b = UUID.randomUUID();
    byte[] content = "binary-data".getBytes(
            StandardCharsets.UTF_8);

    storage.upload(tenantA, a, content, "application/octet-stream");
    storage.upload(tenantB, b, content, "application/octet-stream");

    storage.delete(tenantA, a);

    assertThat(storage.listKeys(tenantA)).isEmpty();
    assertThat(storage.download(tenantB, b))
            .containsExactly(content);
}
```

Điều cần bảo vệ: delete một file của tenant A không được xóa cả bucket, cả prefix chung hoặc object của B. `DeleteObject` theo key trong S3 thông thường là operation idempotent về mục tiêu cuối (xóa object hiện hành); khi bật **versioning**, delete có thể tạo delete marker, phiên bản cũ vẫn tồn tại, nên test retention/versioning phải khác.

### 10.2. Object không tồn tại

```java
import software.amazon.awssdk.services.s3.model.S3Exception;

@Test
void downloadingMissingFileIsNotSilentlySuccessful() {
    UUID tenant = UUID.randomUUID();
    UUID unknownFile = UUID.randomUUID();

    assertThatThrownBy(() ->
            storage.download(tenant, unknownFile))
            .isInstanceOf(S3Exception.class)
            .satisfies(error -> {
                S3Exception s3Error = (S3Exception) error;
                assertThat(s3Error.statusCode()).isEqualTo(404);
            });
}
```

Ở adapter thấp nhất, SDK có thể ném `NoSuchKeyException` (subtype của `S3Exception`) hoặc một `S3Exception` 404 theo operation/provider. Tầng API/service cần map lỗi theo contract, thường `404 Not Found` đối với file không tồn tại. **Không đánh đồng mọi 403 của object storage thành 404 mà không có chính sách an toàn và điều kiện rõ**, vì 403 có thể do IAM hoặc bucket policy sai.

### 10.3. Xóa lại và kiểm tra trạng thái cuối

```java
storage.delete(tenantId, fileId);
storage.delete(tenantId, fileId);

assertThat(storage.listKeys(tenantId))
        .doesNotContain(storage.key(tenantId, fileId));
```

Test này áp dụng cho bucket không bật versioning theo cấu hình fixture. Với versioned bucket, kiểm chứng delete markers, `versionId`, delete một version cụ thể và retention/object lock bằng test riêng. Một request xóa không nhất thiết có nghĩa mọi bytes của mọi version đều bị hủy.

### 10.4. HEAD 404 không phải lúc nào cũng nói được nguyên nhân

Một `HEAD` có thể trả lỗi không kèm response body chi tiết. Tùy permission, một object thiếu có thể biểu hiện 403 thay vì 404 (chẳng hạn principal không có quyền list phù hợp trên AWS). Trong test root MinIO, bạn thường thấy 404 khi object thiếu; **không suy hành vi 403/404 AWS IAM chỉ từ root MinIO**. Test negative permission nên chạy với principal bị hạn chế quyền.

## 11. Phân tách tenant: kiểm tra hành vi API và chính sách storage riêng biệt

Một lỗi bảo mật phổ biến là dùng một bucket chung và key chứa tenant ID rồi kết luận đã bảo vệ dữ liệu. Thực tế có **hai ranh giới**:

```mermaid
flowchart LR
    USER["Caller đã xác thực"] --> AUTH["API: xác minh tenant / quyền file"]
    AUTH --> STORE["StorageGateway: tạo key trong namespace"]
    STORE --> SDK["AWS SDK S3Client"]
    SDK --> MINIO[("MinIO / S3 bucket")]
    IAM["Bucket/IAM policy"] -.-> SDK
```

1. **Application authorization:** caller có quyền yêu cầu file của tenant đó không? Thường kiểm tra authenticated subject, tenant membership, document ownership và state (ví dụ file chưa scan xong chưa được download).
2. **Storage authorization:** credential của ứng dụng được phép làm gì trên bucket/key? Nên tuân least privilege, chặn cross-tenant accesses nếu mô hình identity của storage hỗ trợ.

### 11.1. Không tin tenant ID từ request

Ví dụ service xử lý download:

```java
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;

public byte[] downloadForUser(
        Authentication caller,
        UUID requestedTenantId,
        UUID fileId) {

    if (!tenantAccessPolicy.canRead(
            caller, requestedTenantId, fileId)) {
        throw new AccessDeniedException(
                "Not allowed to read this file");
    }

    return storage.download(requestedTenantId, fileId);
}
```

Đoạn này giả định `tenantAccessPolicy` và `storage` là dependencies thực, đã được inject vào service và policy query dữ liệu tenant/ownership phù hợp. Nó là snippet **minh họa authorization boundary**, không phải class đầy đủ có sẵn. Không được dùng `requestedTenantId` trực tiếp làm dữ liệu đáng tin nếu chưa kiểm chứng caller có quyền.

Nếu hệ thống thiết kế token chứa tenant đã xác minh, service có thể suy tenant từ security context thay vì tin một header hoặc path tùy ý. Cần test cả trường hợp token hợp lệ nhưng người dùng cố đọc `fileId` thuộc tenant khác.

### 11.2. Ma trận phân quyền tầng application

| Caller | File | Kết quả API mong muốn | Điều cần kiểm tra |
| --- | --- | --- | --- |
| User A, tenant A, có quyền đọc | File A | HTTP 200 + bytes | Đúng content và owner/tenant. |
| User A, tenant A, không có quyền đọc | File A | 403 hoặc 404 theo hợp đồng | Không lộ bytes hoặc metadata nhạy cảm. |
| User A, tenant A | File B thuộc tenant B | 403 hoặc 404 theo hợp đồng | Không gọi nhầm key tenant B. |
| User chưa xác thực | File A | 401 với Bearer API | Không tạo presigned URL/không download. |
| User có quyền upload nhưng không delete | File A | 403 khi DELETE | File vẫn tồn tại sau request. |
| User A yêu cầu list | Bucket có file A và B | Chỉ thấy file A | Phân quyền được áp trước listing. |

Khi test **API-level authorization**, giữ Spring Security filter/service/persistence đúng phạm vi. Nếu dùng `@WithMockUser`, bạn đang giả lập identity; muốn xác minh JWT signature thật, cần gửi signed Bearer token qua security filter và decoder thật. Kết quả test upload/download không được nâng thành bằng chứng toàn bộ authentication flow nếu chính security context đã được giả lập.

**Ngăn leak qua thông báo lỗi:** một API có thể trả 404 thay vì 403 cho tài nguyên không thuộc quyền nhằm tránh tiết lộ tồn tại. Quy tắc cần nhất quán và được test, nhưng không được làm mất lỗi IAM nội bộ thật trong logs đã bảo mật.

### 11.3. Test IAM/policy không thể chỉ dùng MinIO root credentials

Test trong mục 9 chạy bằng `MINIO_ROOT_USER`, nên có quyền toàn bộ MinIO instance. Điều đó chứng minh **logic chọn key/prefix** chứ không bảo đảm tenant A không thể đọc trực tiếp prefix B.

Khi cần xác minh policy ở storage layer:

- Tạo **principal/credential bị giới hạn quyền** ở local MinIO (nếu policy engine và feature cần dùng phù hợp) hoặc AWS sandbox account.
- Cấp `ListBucket` đúng prefix qua policy và `GetObject`/`PutObject`/`DeleteObject` đúng object-resource prefix.
- Assert principal A có thể đọc object A nhưng không thể `GetObject` object B; kiểm tra raw SDK call, không chỉ gọi service đã chặn trước.
- Test phản hồi 403/denied phù hợp provider, không đánh đồng denial với object missing.
- Với AWS, kiểm tra IAM role, bucket policy, KMS key policy, SCP và ACL/object ownership nếu kiến trúc có dùng; một policy hợp lệ về cú pháp vẫn có thể bị deny bởi policy khác.

**Kết luận đúng:** “Integration test ứng dụng không liệt kê key tenant B” khác “IAM role A bị storage backend cấm đọc key tenant B”. Cả hai đều có giá trị nhưng không thay thế nhau.

## 12. Lưu object và PostgreSQL metadata: không có transaction nguyên tử mặc định

Nhiều hệ thống lưu metadata ở bảng `documents`:

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    bucket_name VARCHAR(255) NOT NULL,
    object_key TEXT NOT NULL,
    content_type VARCHAR(200) NOT NULL,
    size_bytes BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (bucket_name, object_key)
);
```

Object bytes nằm trong S3/MinIO; PostgreSQL chứa thông tin liên kết object với nghiệp vụ. Hai hệ không cùng một transaction manager mặc định.

### 12.1. Vì sao `@Transactional` không bao trùm S3?

```mermaid
sequenceDiagram
    participant API as Upload service
    participant PG as PostgreSQL
    participant S3 as Object storage
    API->>PG: BEGIN
    API->>S3: PUT object
    S3-->>API: 200/accepted
    API->>PG: INSERT documents
    Note over API,PG: DB insert thất bại/rollback
    PG-->>API: ROLLBACK
    Note over S3: Object đã lưu, không tự rollback
```

`@Transactional` trên Spring service quản lý transaction JDBC/JPA được cấu hình; **không khiến S3 object PUT trở thành participant của PostgreSQL transaction**. Nếu S3 PUT thành công rồi DB insert thất bại, object có thể bị bỏ mồ côi. Nếu DB metadata commit trước rồi S3 PUT thất bại, document row có thể trỏ tới object không tồn tại.

Vì vậy test phải ghi rõ **trạng thái trung gian và compensation/recovery policy**, không chỉ kiểm tra happy path có row và object.

### 12.2. Mô hình trạng thái PENDING → AVAILABLE / FAILED

Một chiến lược là:

```text
1. Trong DB transaction riêng: INSERT document status=PENDING.
2. PUT object vào S3 theo key đã định.
3. Trong DB transaction riêng: mark AVAILABLE, lưu size/contentType/checksum.
4. Nếu PUT thất bại: mark FAILED / cho phép retry.
5. Nếu PUT thành công nhưng cập nhật DB thất bại:
   retry mark AVAILABLE hoặc đặt job reconcile/compensation.
6. Chỉ trả download link/file khi document status=AVAILABLE.
```

```mermaid
stateDiagram-v2
    [*] --> PENDING: metadata committed
    PENDING --> AVAILABLE: PUT thành công + metadata verified
    PENDING --> FAILED: PUT thất bại không thể phục hồi
    PENDING --> RETRYING: storage transient error
    RETRYING --> AVAILABLE: retry thành công
    RETRYING --> FAILED: vượt chính sách retry
    AVAILABLE --> DELETING: request delete
    DELETING --> DELETED: object delete + metadata finalized
    DELETING --> RETRYING_DELETE: delete tạm lỗi
    RETRYING_DELETE --> DELETED: retry thành công
```

**Lưu ý:** `PENDING`/`RETRYING` là trạng thái có thể hợp lệ trong một khoảng thời gian; nếu người dùng cần ngay lập tức, API có thể trả 202/job ID thay vì hứa file đã sẵn sàng. Một mô hình khác là upload object trước, sau đó metadata commit và chạy orphan cleanup; lựa chọn nào phù hợp phụ thuộc nghiệp vụ và thứ tự rủi ro.

### 12.3. Integration tests cần có các failure paths

| Failure injection | Sau thao tác có thể thấy | Assertion cần có |
| --- | --- | --- |
| S3 PUT lỗi trước khi có object | DB row PENDING/FAILED theo policy | Không có AVAILABLE sai; retry/timeout rõ ràng. |
| S3 PUT thành công, DB update/commit lỗi | Object đã có, DB chưa AVAILABLE | Compensation/reconciliation xử lý; không trả link cho object chưa có metadata hợp lệ. |
| DB metadata đã commit, S3 DELETE lỗi | Row có thể DELETING, object còn tồn tại | Retry cleanup có giới hạn, không xóa object tenant khác. |
| S3 DELETE xong, DB update lỗi | Object không còn, row vẫn DELETING | Retry idempotent hoặc reconcile cuối cùng đến DELETED. |
| Request upload trùng cùng file ID | Có thể overwrite/version tạo thêm | Idempotency key, conditional create hoặc duplicate-rejection theo contract. |
| Antivirus scan thất bại | Object có thể có bytes nhưng không phát link | PENDING/QUARANTINED/REJECTED theo policy, không serve file chưa an toàn. |

Nếu chỉ dùng Mockito `when(storage.upload(...))` để tạo failure, bạn có thể kiểm tra choreography của service nhưng **chưa kiểm tra object/metadata thực**. Bài tích hợp sâu hơn dùng PostgreSQL Testcontainers và MinIO, inject DB constraint failure hoặc S3 failure theo cách test kiểm soát, rồi đối chiếu cả hai nguồn.

### 12.4. Test trạng thái cuối với điều kiện chờ hữu hạn

Khi reconcile/cleanup chạy async, không dùng:

```java
Thread.sleep(5000);
assertThat(documentRepository.findById(id).get().status())
        .isEqualTo("AVAILABLE");
```

Dùng Awaitility với **predicate cụ thể**:

```java
await("document " + fileId + " available")
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            DocumentRow row =
                    documentRepository.findById(fileId)
                            .orElseThrow();
            assertThat(row.status())
                    .isEqualTo("AVAILABLE");
            assertThat(row.tenantId())
                    .isEqualTo(tenantId);
            assertThat(storage.download(tenantId, fileId))
                    .containsExactly(expectedBytes);
        });
```

Đoạn này giả định `DocumentRow`/`documentRepository` đã có trong use case thực, Awaitility và Await assertions được import. **Không gọi upload trong polling**, vì một callback Awaitility có thể chạy nhiều lần. Các lỗi DB/schema/IAM chắc chắn sai không nên bị retry vô tội vạ; phân biệt “state chưa hội tụ” với setup failure để fail-fast và chẩn đoán.

Đối với một operation PUT/GET đồng bộ trên MinIO với bucket chưa bật replication/cache, **không cần await tùy tiện sau mỗi PUT**: nếu API storage bảo đảm đọc lại, hãy assert ngay. Await có ý nghĩa khi **có bước async thật**, ví dụ job scan, thumbnail, DB reconciliation hoặc CDN/cache propagation.

### 12.5. Tránh test transaction che lỗi commit

Nếu JUnit method có `@Transactional`, PostgreSQL test transaction có thể rollback cuối method, nhưng object PUT đã thành công **không rollback theo**. Test dễ để lại object ngoài mà DB đã rollback, khiến bài sau nhiễm dữ liệu.

Khi test workflow commit + object store, nên:

- Không bọc toàn test bằng một outer transaction nếu cần quan sát committed metadata.
- Gọi các service beans qua Spring proxy để method `@Transactional` hiệu lực.
- Dùng file/tenant/run IDs riêng.
- Cleanup/tracking những objects đã tạo dù assertion fail.
- Kiểm tra trạng thái từ DB connection/transaction độc lập, không chỉ thấy row chưa commit.

## 13. Overwrite, versioning và cạnh tranh cùng object key

Object storage thường cho phép `PUT` vào một key đã tồn tại. Nếu ứng dụng tạo key từ `originalFilename` hoặc từ business ID không đảm bảo uniqueness, hai yêu cầu có thể vô tình **ghi đè bytes**.

### 13.1. Key uniqueness và idempotency

Một số lựa chọn:

- File ID sinh UUID riêng, mỗi lần upload tạo một object mới.
- Business idempotency key xác định một lần upload logic; retry cùng key phải có checksum/content policy để không ghi lại nội dung khác.
- Conditional create bằng request header như `If-None-Match: *` khi provider/SDK hỗ trợ đúng thao tác, từ chối overwrite nếu key đã tồn tại.
- Bucket versioning để giữ lịch sử, kết hợp logic chọn current version và retention.

Không giả định chỉ dùng UUID sẽ giải quyết mọi trường hợp: nếu client retry một lần upload với **UUID mới**, có thể tạo hai objects cho cùng business operation. Lớp nghiệp vụ cần idempotency record hoặc quy tắc ánh xạ request → fileId ổn định.

### 13.2. Test overwrite theo đúng contract

```text
Given: object key K chứa bytes A.
When:  Upload bytes B vào cùng K.
Then:
  Nếu contract cho overwrite: GET current K trả B; metadata phù hợp B.
  Nếu contract cấm overwrite: request thứ hai bị từ chối,
                               GET K vẫn trả A.
  Nếu bật versioning: kiểm tra versionId, current version và khả năng
                      truy cập/rollback các versions theo policy.
```

Chỉ nhìn response PUT thứ hai không đủ: cần GET/HEAD sau thao tác và, với versioning, xem danh sách versions/delete markers khi contract đòi hỏi. Các hành vi điều kiện HTTP/policy có thể khác trên MinIO/AWS, nên test cloud-specific khi dựa vào một semantics đặc thù.

### 13.3. Không dùng ETag làm business version không có định nghĩa

ETag có thể thay đổi theo cách upload, multipart và encryption. Với optimistic concurrency, hãy định nghĩa rõ version/checksum/conditional headers ở lớp phù hợp và test chúng. Một cột `version` trong PostgreSQL cũng không tự đồng bộ nguyên tử với S3 version ID; cần ghi, đối chiếu và xử lý failure giữa hai hệ.

## 14. Presigned URL: một ranh giới quyền và thời gian khác

Với tệp lớn, ứng dụng có thể trả presigned URL để browser tải trực tiếp vào object storage, tránh proxy toàn bộ bytes qua API:

```mermaid
sequenceDiagram
    participant U as Browser / Caller
    participant API as File API
    participant AUTH as Authorization service
    participant S3 as S3 / MinIO
    U->>API: POST request-upload(file metadata)
    API->>AUTH: Verify tenant/file permission
    AUTH-->>API: Allowed + scoped object key
    API-->>U: Presigned PUT URL (short-lived)
    U->>S3: PUT bytes using URL
    S3-->>U: Response
    U->>API: Complete upload(fileId)
    API->>S3: HEAD/Get checksum/validate
    API-->>U: AVAILABLE or PENDING_SCAN
```

**Presigned URL là capability**: ai cầm URL còn hạn có thể dùng nó theo method/key/headers được ký. Không log URL, không gửi cho tenant khác, không coi “URL không cần Authorization header” là public access không có kiểm soát. Quyền cấp URL phải được kiểm tra **trước khi ký**.

### 14.1. Những gì cần test

| Test case | Cần chứng minh |
| --- | --- |
| Authorized caller yêu cầu presigned GET | URL dùng đúng bucket/key, method GET, TTL trong giới hạn và có chữ ký; tải đúng bytes. |
| Unauthorized caller | API từ chối trước khi tạo URL; không rò key/URL của tenant khác. |
| Presigned PUT | Client upload trực tiếp qua URL bằng content headers đã ký, object có đúng bytes/type sau PUT. |
| Thay đổi key/method/headers đã ký | Storage từ chối signature hoặc request không hợp lệ theo provider; kiểm tra S3-compatible behavior. |
| URL hết hạn | Provider từ chối sau expiry theo clock policy; không dùng sleep dài cho mọi PR. |
| Complete-upload callback | API xác minh object thực tồn tại/size/checksum/owner trước khi mark AVAILABLE. |
| Tải file chưa scan | Download link bị từ chối/hoãn theo policy. |

### 14.2. Ví dụ dùng `S3Presigner`

```java
import java.net.URI;
import java.time.Duration;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;

try (S3Presigner presigner = S3Presigner.builder()
        .endpointOverride(URI.create(endpoint()))
        .region(Region.US_EAST_1)
        .credentialsProvider(
                StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                                ACCESS, SECRET)))
        .serviceConfiguration(S3Configuration.builder()
                .pathStyleAccessEnabled(true)
                .build())
        .build()) {

    var presigned = presigner.presignGetObject(request ->
            request.signatureDuration(Duration.ofMinutes(5))
                    .getObjectRequest(get -> get
                            .bucket(BUCKET)
                            .key(storage.key(tenantId, fileId))));

    URI uri = presigned.url().toURI();
    // Dùng HTTP client không gắn AWS credentials để GET URI.
    // Assert status 200 và bytes như fixture.
}
```

Ví dụ giả định chạy trong test class có `endpoint()`/`ACCESS`/`SECRET`/`BUCKET`/`storage` và sử dụng AWS SDK v2. Khi thử trên Docker remote, URL chứa host/port mà **browser/HTTP test client** có thể truy cập; URL có chữ ký gắn với host/headers canonical, không thay hostname thủ công sau khi ký.

Để thực sự kiểm tra presigned URL, nên gửi HTTP GET/PUT **không dùng S3Client có credentials** đến URL đó, ví dụ bằng Java `HttpClient`, rồi so status/body. Nếu chỉ khẳng định `presigner.presignGetObject(...)` trả về URL không null, ta chưa chứng minh provider chấp nhận chữ ký.

Hết hạn/sửa signature là đặc tính có thể yêu cầu test chuyên biệt với clock và provider thật. Đừng dựng mọi PR test bằng `Thread.sleep(5 phút)` chờ URL hết hạn; có thể có một test TTL ngắn đã ổn định hoặc sandbox contract check theo cadence.

### 14.3. Presigned URL không phải bước cuối của upload

Sau presigned PUT, ứng dụng **không nên tin ngay** callback “upload đã xong” do browser gửi. Cần kiểm tra object thực (HEAD/checksum/size/content type), liên kết nó với upload session đã được ủy quyền, bảo vệ chống replay, kiểm tra scan và chỉ sau đó mark AVAILABLE. Integration test nên cố ý gửi callback mà **không có object** và assert hệ thống không báo thành công giả.

## 15. Upload lớn: streaming, multipart, checksum và resource cleanup

Adapter `RequestBody.fromBytes`/`getObjectAsBytes` chỉ phù hợp fixture nhỏ. Ở hệ thống lưu video, báo cáo hàng trăm MB hoặc backup, HTTP body có thể cần streaming hoặc multipart upload.

### 15.1. Multipart upload là một workflow có trạng thái

Một workflow multipart S3 điển hình:

```mermaid
flowchart TD
    S["CreateMultipartUpload(bucket, key)"] --> U["UploadPart #1..#N"]
    U --> C{"Tất cả parts thành công?"}
    C -->|Có| M["CompleteMultipartUpload"]
    C -->|Không hoặc hủy| A["AbortMultipartUpload"]
    M --> V["HEAD/GET verify object + checksum/length"]
    A --> X["Cleanup unfinished parts / diagnose"]
```

Khác với một PUT nhỏ, multipart có các khái niệm `uploadId`, part number, part ETag/checksum và finalize. Với S3, multipart parts thường có ràng buộc **kích thước tối thiểu 5 MiB cho mỗi part không phải part cuối** và các giới hạn số parts/object size theo dịch vụ. Phải kiểm tra theo provider/SDK đang dùng; các thư viện transfer manager có thể tự quản lý nhiều bước.

### 15.2. Bộ test multipart nên có gì?

| Case | Điều cần kiểm chứng |
| --- | --- |
| Multipart thành công | Upload đủ parts, complete, GET object đúng total bytes, metadata/checksum. |
| Một part lỗi | Retry theo policy hoặc abort; không để file AVAILABLE khi chưa complete. |
| Complete lỗi | Object chưa được coi thành công; job có thể reconcile/abort theo chính sách. |
| User cancel | Abort gọi đúng uploadId/bucket/key và không xóa object khác. |
| Timeout khi complete | Outcome có thể không chắc chắn; HEAD/list parts/reconcile trước khi retry sai. |
| Tệp lớn hơn giới hạn | API/adapter từ chối trước khi đọc hết vào RAM, không làm cạn memory CI. |
| Duplicate/retry upload | Không tạo file nghiệp vụ trùng hoặc ghi đè ngoài ý muốn. |

Với Testcontainers, có thể chạy một multipart integration test ít tệp nhưng đủ vượt ngưỡng multipart. Không cần tải tệp vài GB trong mọi PR để kiểm tra hợp đồng đơn giản; các test khối lượng lớn nên có profile/performance pipeline riêng.

### 15.3. Streaming phải đóng resource

Đọc object như stream:

```java
import java.io.InputStream;
import java.security.MessageDigest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;

try (InputStream in = s3.getObject(GetObjectRequest.builder()
        .bucket(BUCKET)
        .key(objectKey)
        .build())) {

    MessageDigest sha256 =
            MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    int count;
    while ((count = in.read(buffer)) != -1) {
        sha256.update(buffer, 0, count);
    }

    assertThat(sha256.digest())
            .containsExactly(expectedDigest);
}
```

Snippet giả định `expectedDigest` tính từ fixture bằng SHA-256, test method khai báo `throws Exception` và `objectKey` đã được xây an toàn. `try-with-resources` đóng response stream để giải phóng connection/HTTP response resources ngay cả khi assertion fail.

**Lưu ý:** đọc stream từng chunk giúp không giữ toàn bộ file trong RAM; nhưng test phải kiểm tra **kích thước** và xử lý lỗi khi stream bị cắt, không tự cho rằng digest trùng trên một phần dữ liệu rỗng là hợp lệ. Nếu server dùng content encoding/encryption, hãy xác định digest thuộc raw stored bytes hay application bytes.

## 16. Object metadata, tagging, content type và bảo vệ dữ liệu

### 16.1. User metadata không phải nguồn phân quyền

Trong adapter, ta ghi:

```text
x-amz-meta-tenant-id: <tenant-UUID>
```

Metadata này hữu ích để chẩn đoán và đối chiếu dữ liệu, **không** tự chứng minh caller được phép đọc object. Metadata có thể do client upload gắn vào, hoặc bị thay đổi khi copy/rewrite object. Quyết định quyền nên dựa trên authenticated identity, metadata DB đã kiểm soát và policy, không đơn thuần tin một user metadata field.

### 16.2. Content-Type do user gửi có thể sai

Một request có tên `invoice.pdf` và `Content-Type: application/pdf` vẫn có thể chứa executable hoặc dữ liệu không phải PDF. Nếu ứng dụng cung cấp download:

- Kiểm tra size, extension theo whitelist và **file signature/magic bytes** khi phù hợp.
- Quét malware và chuyển từ PENDING_SCAN sang AVAILABLE sau khi scan.
- Thiết lập `Content-Disposition` an toàn cho tên file tải xuống, xử lý Unicode và CRLF injection.
- Dùng `X-Content-Type-Options: nosniff`/response headers phù hợp nếu phục vụ nội dung qua web, tránh trình duyệt render nội dung không mong muốn.
- Không xuất bản object công khai chỉ vì client tự khai MIME type an toàn.

Test nên có case: bytes thực không khớp file type, file bị scan reject, filename chứa ký tự đặc biệt, và tài liệu chưa scan không được cấp presigned GET URL.

### 16.3. Object tags và user metadata khác nhau

Một số hệ thống dùng **object tagging** để đánh dấu retention/classification/billing; nó là API khác với user metadata của `PutObjectRequest.metadata(...)`. Nếu nghiệp vụ phụ thuộc tags, test phải gọi `PutObjectTagging`/`GetObjectTagging` hoặc dùng tagging trong PUT theo contract, không chỉ assert `headObject.metadata()`.

Tương tự, không mặc định metadata được “update in place” như SQL; trên S3 nhiều trường metadata được thay khi copy object/rewrite. Test cần mô phỏng đúng API thay đổi metadata production sử dụng.

### 16.4. Encryption và public access policy

Các cấu hình có thể bao gồm:

- Server-side encryption S3-managed (SSE-S3) hoặc KMS-managed (SSE-KMS).
- Bucket default encryption.
- Bucket Public Access Block/ownership/policy.
- TLS enforced cho endpoint cloud.
- Object Lock/retention/legal hold.
- Versioning, replication và lifecycle expiration.

MinIO localhost có thể hỗ trợ một số tính năng nhưng **không mô phỏng hoàn toàn AWS IAM, KMS và account policy**. Nếu yêu cầu compliance “mọi object phải SSE-KMS bằng key X và không public”, cần IaC/policy validation cùng test cloud sandbox hoặc AWS-specific integration phù hợp; một test `putObject` qua HTTP localhost không thể là bằng chứng tuân thủ production.

## 17. Lỗi storage, retry và fault injection

Object storage là một dịch vụ mạng; lỗi có thể đến từ application input, credentials, policy, bucket state hoặc tình huống mạng.

### 17.1. Ma trận lỗi và cách đọc

| Triệu chứng/status | Nguyên nhân cần xem | Test/handling mong muốn |
| --- | --- | --- |
| `NoSuchBucket` / 404 | Bucket chưa tạo, sai tên, config sai | Fail rõ setup; không tạo bucket production vô điều kiện. |
| `NoSuchKey` / 404 | Object thực không tồn tại | Map thành domain not-found; không nuốt thành file rỗng. |
| `AccessDenied` / 403 | IAM/policy/KMS/ACL hoặc visibility | Không tự retry mãi; giữ failure context đã redaction. |
| `InvalidAccessKeyId`/signature error | Credential/region/endpoint/clock/signing sai | Kiểm tra config và key source; không log secret. |
| `PreconditionFailed` / 412 | Conditional write/concurrency policy | Giữ object hiện tại, phản ánh conflict theo contract. |
| `SlowDown` / 503 | Rate limiting/load/throttling | Retry có backoff/jitter và giới hạn; đo request counts. |
| `5xx` tạm thời | Storage unavailable/overloaded | Retry idempotent operation theo policy, không gửi vô hạn. |
| Connect/read timeout | Network/transport, outcome PUT có thể chưa chắc chắn | HEAD/checksum hoặc idempotent retry/reconcile. |
| Kích thước vượt giới hạn | Validation/application request | Từ chối sớm; không buffer file quá lớn. |
| Multipart bị bỏ dở | Crash/hủy upload/complete lỗi | Abort/lifecycle cleanup, không đánh dấu AVAILABLE. |

Trong Java AWS SDK v2, nhiều HTTP failures được biểu diễn bằng `S3Exception` hoặc subtype; client/transport failures có thể là `SdkClientException`. Đừng bắt tất cả `Exception` rồi trả HTTP 404; nó che lỗi config, permission và network. Thiết kế domain exception và status mapping rõ.

### 17.2. Timeout trong S3 client khác deadline của JUnit

Một test `@Timeout(20)` chỉ giới hạn tổng thời gian của JUnit; nó không tự định nghĩa connection timeout/attempt timeout/retry của AWS SDK S3 client. Để bảo vệ production:

- Cấu hình timeout theo từng HTTP client/SDK attempt và toàn bộ API call.
- Đặt retry policy có giới hạn, backoff/jitter, loại lỗi có thể retry.
- Quản lý thread/connection pool/stream khi request bị hủy.
- Theo dõi số attempt; cùng một business upload không được tạo nhiều document metadata IDs vô ý.

Khi test retry bằng MinIO, có thể đặt **fault-injection proxy** trước endpoint hoặc dùng một S3 protocol stub cho failure scenarios. Tránh phải kill container ngẫu nhiên, vì lỗi có thể xảy ra ở nhiều thời điểm và khiến test khó tái hiện. Khi mục tiêu là retry controller trong SDK, test tại tầng HTTP proxy/stub có thể chính xác hơn so với test PUT/GET happy path.

### 17.3. PUT timeout không chứng minh object chưa được ghi

```mermaid
sequenceDiagram
    participant A as Application
    participant S as S3-compatible server
    A->>S: PUT bucket/key body bytes
    S->>S: Store object thành công
    Note over S,A: Response bị mất
    A-->>A: Read timeout / unknown outcome
    A->>S: HEAD key / GET checksum theo policy
    S-->>A: Object exists + metadata
    A-->>A: Reconcile / retry an toàn
```

Nếu request timeout **sau** khi provider lưu object, retry tạo một key **mới** có thể làm phát sinh object duplicate. Nếu retry cùng key nhưng content thay đổi, có thể overwrite không mong muốn. Bởi vậy upload phải có ổn định identity/key và checksum, cùng chính sách reconcile trước khi tạo file business mới.

### 17.4. Đừng nhầm object state với file workflow state

Một PUT thành công không có nghĩa file đã được phê duyệt, scan hoặc indexed. Nếu scan chạy bất đồng bộ và người dùng chỉ được download khi state AVAILABLE, integration test nên:

1. PUT object thật tới bucket test.
2. Kiểm tra metadata DB ở PENDING_SCAN.
3. Cho scanner/test worker xử lý theo luồng thật (provider scanning có thể stub).
4. Await trạng thái AVAILABLE với deadline hữu hạn.
5. Xác minh download hoạt động sau khi đã được phép.
6. Với file nguy hiểm, scanner reject và không phát URL/bytes.

Đặt condition theo **business state**, không chỉ `headObject` trả 200. Nếu scanner bị lỗi không phục hồi, test nên fail-fast hoặc báo bằng chứng failure thay vì tăng sleep.

## 18. Cô lập dữ liệu và cleanup an toàn trong CI

### 18.1. Một test class, một container, một bucket, nhiều ID ngẫu nhiên

Mẫu harness ở mục 7 sử dụng:

```text
MinIO container: one per class
Bucket:          it-documents-<random-UUID>
Namespace:       runs/<random-UUID>/
Tenant ID:       random UUID for every test case
File ID:         random UUID for every uploaded object
```

Với container ephemeral độc lập, teardown Testcontainers dừng và xóa tài nguyên container theo cấu hình môi trường. Các objects không được kỳ vọng tồn tại qua suite. Dù vậy, cần tránh log secrets và kiểm tra storage không được vô tình trỏ tới AWS cloud khi config dynamic chưa được áp dụng.

### 18.2. Khi dùng cloud sandbox chung

Cloud bucket sandbox là **tài nguyên persistent**. Không thể giả định chạy hết test thì mọi object tự biến mất. Chọn prefix duy nhất cho pipeline/run, ví dụ:

```text
it/runs/build-5824-87df/tenant-<UUID>/file-<UUID>
```

và định nghĩa cleanup policy:

- Chỉ xóa object trong **prefix do run sở hữu**.
- Có allowlist endpoint/bucket và cờ nhận dạng môi trường test trước khi cleanup.
- Không dùng `DeleteBucket` đối với shared bucket.
- Với pagination, đọc đầy đủ keys hoặc xử lý repeated small batches cẩn thận; không xóa đồng thời các trang khi continuation tokens dựa trên tập đang thay đổi mà chưa hiểu provider semantics.
- Nếu bật versioning, xóa current object chỉ có thể tạo **delete marker**; cần lifecycle/cleanup versions theo policy.
- Bổ sung lifecycle TTL cho prefix/bucket test để dọn artifacts khi job bị kill trước teardown.
- Giữ audit logs và bucket policy test đảm bảo CI principal **không có quyền** xóa production prefixes.

### 18.3. Ví dụ cleanup một tenant prefix do test sở hữu

```java
// Chỉ dùng cho tenantId mới được tạo trong đúng test run.
// listKeys() của adapter đã đi qua mọi trang.
for (String objectKey : storage.listKeys(tenantId)) {
    s3.deleteObject(builder -> builder
            .bucket(BUCKET)
            .key(objectKey));
}

assertThat(storage.listKeys(tenantId)).isEmpty();
```

Đoạn này minh họa **bucket không versioning** trong MinIO test. Với AWS sandbox versioned bucket, cleanup cần hiểu version IDs/delete markers, retention và object lock. Không chạy cleanup từ ứng dụng production với credentials không giới hạn và prefix truyền trực tiếp từ user.

### 18.4. Teardown khi assertion fail

Nếu test tạo tài nguyên cloud persistent, dùng `try/finally` hoặc JUnit `@AfterEach`/extension cleanup để dọn những key đã ghi nhận, ngay cả khi assertion fail. Tuy nhiên:

- Nếu cleanup thất bại, phải log/đánh dấu failure để điều tra, không `catch(Exception ignored)`.
- Không xóa object mà consumer async vẫn cần đọc; dừng hoặc await workflow kết thúc trước cleanup.
- Không dùng `TRUNCATE` bảng metadata shared trong khi test khác còn chạy.
- Nếu có side-effect external như webhook/file scanning, cleanup phải tôn trọng job completion.

### 18.5. Spring context caching và endpoint container cũ

Nếu class A tạo container MinIO và dừng nó, class B lại dùng Spring context cache có `S3Client` bean từ A, có thể nhận connection refused tới port stale. Đặt lifecycle/context key hợp lý, một container dùng chung đủ lâu hoặc `@DirtiesContext(AFTER_CLASS)` khi thực sự cần ngăn cache reuse. Không lạm dụng `@DirtiesContext` cho từng test method, vì tạo lại Spring context tăng chi phí suite.

### 18.6. CI song song và filesystem giả tạo

Một integration test dùng `Files.write` ra local temp directory có ích để kiểm tra local adapter, nhưng **không** chứng minh giao thức S3 hoặc bucket isolation. Đừng thay mọi test MinIO bằng temp folder rồi gọi kết quả là object storage integration. Ngược lại, không cần Docker để test một utility normalize file name thuần Java; đặt kiểm thử ở mức phù hợp.

## 19. Bằng chứng khi test storage thất bại

Một test tốt phải trả lời **bucket/key nào, operation nào, status nào và đã đọc được bytes gì** mà không làm lộ secrets.

```text
Test:           ObjectStorageIntegrationTest.uploadsBinaryObjectAndReadsBackExactly
Operation:      PutObject + GetObject + HeadObject
S3 endpoint:    localhost:<dynamic-port> (MinIO Testcontainers)
Bucket:         it-documents-<run-id>
Namespace:      runs/<run-id>/
Object key:     runs/<run-id>/tenants/<tenant-id>/files/<file-id>
Expected size:  9 bytes
Actual size:    <value from HEAD/GET>
Expected type:  application/pdf
Actual type:    <value from HEAD>
SDK error:      <status/category/request-id if present>
CI context:     <build-id, Java/AWS SDK/Testcontainers/MinIO versions>
```

Đây là mẫu chẩn đoán **không phải kết quả CI đã chạy**. Đối với production data, key/file ID/tenant ID đôi khi cũng nhạy cảm: có thể hash/mask tùy logging policy. Không in:

- Access key/secret key, AWS session token.
- Presigned URL chứa query signature.
- Raw request chứa `Authorization`.
- Body file khách hàng hoặc tài liệu nội bộ.
- SSE-C encryption keys, KMS key material.

### 19.1. Ma trận triệu chứng → điều tra

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng |
| --- | --- | --- |
| Test gọi AWS thật | Dynamic endpoint/config/profile chưa áp dụng | Đọc config hiệu lực đã che secret; kiểm tra port MinIO. |
| Không connect MinIO | Container chưa ready, host/mapped port sai | Container startup/health logs, endpoint host/port. |
| Signature mismatch | Region/credentials/host/path-style/clock không khớp | SDK request metadata an toàn, signer configuration. |
| PUT thành công nhưng GET 404 | Sai bucket/key, namespace, cleanup/overwrite, version/delete marker | In key đã mask, HEAD/LIST đúng bucket/prefix. |
| HEAD Content-Type khác | Converter/default type sai | PutObjectRequest contentType và HEAD. |
| Download bytes khác | Encode/decode body sai, truncation/transform | Raw bytes/digest/length từ object. |
| LIST thiếu key | Prefix sai, pagination không xử lý, permissions/consistency | Page tokens, keys theo prefix, request count. |
| LIST lẫn tenant khác | Prefix thiếu delimiter, key builder sai | Prefix của request, tenant IDs, generated keys. |
| DELETE mất object tenant B | Xây key/bucket sai hoặc cleanup quá rộng | Raw delete target, bucket/prefix, fixture B. |
| 403 nhưng object tồn tại | Policy/IAM/KMS/ACL hoặc auth | Permission tests với restricted principal, không dùng root. |
| Test cloud chậm/flaky | Shared bucket, rate limit, versioning, cleanup hoặc network | SDK retry attempts/status, resource ownership, quota. |
| DB rollback nhưng S3 còn object | Không có transaction chung | Failure injection, object orphan cleanup/reconcile. |
| Presigned URL lỗi | Endpoint host/port/path-style hoặc signed headers khác | Method/host/canonical headers, expired time, SDK signer. |
| Test chỉ fail cả suite | Context cache stale endpoint, trùng IDs, cleanup race | Context lifecycle, parallelism, object prefix per run. |

**Không sửa một lỗi kết nối bằng cách tắt TLS certificate validation trên production client.** Với MinIO localhost có thể dùng HTTP theo ranh giới test đã biết; với AWS live endpoint phải giữ chính sách HTTPS/TLS đúng. Phân biệt network config và application storage logic trước khi thay retry policy.

## 20. Anti-pattern tạo test xanh giả hoặc gây rủi ro dữ liệu

1. **Mock `ObjectStorageGateway` rồi tuyên bố PUT/GET S3 đã đúng.** Không có object bytes hay metadata thật.
2. **Dùng local temp folder thay MinIO rồi gọi đó là S3 integration test.** Không kiểm chứng signing, bucket/key, HEAD, LIST hay S3 error semantics.
3. **Hardcode AWS production endpoint/bucket trong test.** Có thể ghi dữ liệu giả vào production.
4. **Không khóa namespace theo run/tenant.** LIST/DELETE có thể lẫn dữ liệu nhiều tests.
5. **Coi prefix là ranh giới IAM.** Root credentials vẫn có thể đọc cross-prefix.
6. **Lấy bucket hoặc key trực tiếp từ HTTP request chưa kiểm soát.** Có thể truy cập sai vùng dữ liệu.
7. **Ghép original filename thành object key.** Dễ collision, Unicode/path confusion và lộ tên file nhạy cảm.
8. **Chỉ assert PUT không ném lỗi.** Chưa biết GET bytes có nguyên vẹn hay metadata đúng.
9. **Dùng ETag làm MD5 mọi trường hợp.** Multipart upload/encryption có thể làm ETag không phải checksum MD5.
10. **LIST một trang rồi suy có toàn bộ keys.** Bỏ sót object khi prefix lớn.
11. **Dùng `ListBucket` condition để suy `GetObject` đã bị giới hạn.** IAM operations/resources khác nhau.
12. **Coi `@Transactional` là rollback được S3 PUT.** PostgreSQL và S3 không có distributed transaction mặc định.
13. **Cho download tài liệu trước khi scan/metadata READY.** Đã lưu bytes chưa có nghĩa tệp an toàn hoặc được phép công bố.
14. **Retry upload với file ID mới sau timeout.** Có thể tạo object duplicate khi PUT đầu đã thành công.
15. **Dùng `Thread.sleep` thay vì quan sát workflow async.** Test flaky và không phân biệt lỗi.
16. **Dùng `getObjectAsBytes` cho file khổng lồ.** Có nguy cơ cạn RAM và bão hòa connection pool.
17. **Không abort multipart upload thất bại.** Tạo multipart parts dở dang/lãng phí lưu trữ.
18. **Log toàn bộ presigned URL/secret/body.** Có thể lộ quyền truy cập object.
19. **Dùng MinIO root test để kết luận SSE-KMS/AWS policy production đúng.** Provider và credential model không tương đương hoàn toàn.
20. **Teardown xóa bucket shared hoặc prefix do user đưa.** Nguy cơ phá dữ liệu của pipeline khác.
21. **Bỏ qua object versioning/delete markers.** DELETE success không nhất thiết làm mọi version biến mất.
22. **Bỏ qua số test thực thi của CI.** Build xanh với 0 storage integration tests không có bằng chứng.

## 21. Bài tập thực hành theo tình huống

### Tình huống A — Hai test dùng chung bucket và tên `report.pdf`

Test A upload bytes A dưới key `reports/report.pdf`; test B upload bytes B cùng key. Khi chạy song song, một test tải về nội dung của bài khác.

**Định hướng:** file ID và namespace riêng; dùng `runs/<run-id>/tenants/<tenant-id>/files/<file-id>` thay vì original filename. Assert key chính xác và byte integrity. Nếu nghiệp vụ yêu cầu tên file không đổi, metadata DB giữ tên, còn object key vẫn phải được cấp/kiểm soát riêng.

### Tình huống B — Prefix `tenant-1` làm lộ file `tenant-10`

Adapter gọi `ListObjectsV2` với prefix `tenants/tenant-1`. Một số key `tenants/tenant-10/files/...` cũng xuất hiện.

**Định hướng:** dùng segment separator `tenants/tenant-1/`, ID đã validate và test có tenant collision cố ý. Đồng thời kiểm tra authorization tầng API, vì sửa prefix vẫn chưa tạo IAM isolation.

### Tình huống C — Upload trả success nhưng bytes bị lỗi

Service chuyển `byte[]` sang `String` UTF-8 rồi encode lại trước PUT. File chứa `0xFF` bị thay đổi nhưng mock storage test xanh.

**Định hướng:** dùng MinIO thật, upload fixture binary không phải text, GET lại và `containsExactly` với byte array gốc. Tránh String conversion; với file lớn dùng streaming digest/length assertions.

### Tình huống D — List thiếu object thứ 1.001

SDK trả một trang đầu, adapter không dùng continuation token. Test chỉ có 3 files nên xanh.

**Định hướng:** tạo fixture nhiều hơn page size hoặc cho API phân trang với `maxKeys` rất nhỏ trong test; assert tất cả keys được thu và không có duplicate. Không sửa bằng cách set `maxKeys` thành một giá trị cực lớn rồi ngầm giả định không có giới hạn.

### Tình huống E — Tenant A biết fileId của tenant B

Tầng API nhận `tenantId` từ query và gọi `storage.download(tenantId, fileId)`; MinIO root client có quyền đọc mọi key, nên A nhận được bytes của B.

**Định hướng:** service phải validate authenticated tenant/ownership trước khi gọi gateway. Test token/principal A đọc B qua API bị 403/404, file B không rò. Thêm IAM policy tests riêng với restricted principal nếu storage boundary cần tự bảo vệ.

### Tình huống F — PostgreSQL rollback nhưng S3 còn object

Service gọi PUT trước, sau đó INSERT metadata gặp unique constraint. Spring transaction rollback; storage không rollback.

**Định hướng:** xác định trạng thái PENDING/FAILED hoặc cleanup job, kiểm tra object mồ côi và khả năng reconcile; test phải quan sát cả DB và MinIO. Không chỉ assert DB row bị rollback rồi coi mọi side effect biến mất.

### Tình huống G — Upload presigned xong nhưng callback nói dối

Browser gọi `completeUpload(fileId)` mà chưa PUT bytes. Ứng dụng mark AVAILABLE rồi phát download URL.

**Định hướng:** complete handler phải HEAD/kiểm tra size/checksum/ownership trên object store; nếu object thiếu, vẫn PENDING/FAILED theo policy. Tạo test gọi callback không có object và assert không trả AVAILABLE.

### Tình huống H — Presigned GET URL hoạt động ở server nhưng browser lỗi

Backend tạo URL trên host nội bộ `minio:9000`, browser bên ngoài không resolve được; hoặc proxy đổi host làm chữ ký không khớp.

**Định hướng:** signer phải biết endpoint hostname/port mà client thực sẽ gọi; test thực sự dùng HTTP client không có AWS credentials để GET presigned URL. Không thay hostname trên URL **sau khi ký** nếu host tham gia canonical signature.

### Tình huống I — 403 bị map thành 404 và không ai thấy permission lỗi

SDK nhận 403 do IAM misconfiguration, service bắt mọi `S3Exception` và trả “file not found”.

**Định hướng:** phân biệt 404 do object missing và 403 do access denied tại storage; nếu API chủ động trả 404 để tránh resource enumeration, internal logs/metrics vẫn phải ghi đúng security error category (đã che secrets). Không retry lỗi permission vô thời hạn.

### Tình huống J — DELETE success nhưng object vẫn có phiên bản cũ

Cloud bucket bật versioning; ứng dụng gọi `DeleteObject` không cung cấp `versionId` và sau đó thấy current GET 404, tưởng dữ liệu đã bị xóa vĩnh viễn.

**Định hướng:** hiểu delete marker/version history/retention. Nếu nghiệp vụ yêu cầu xóa dữ liệu hoàn toàn, có workflow quản lý versions/retention/KMS/legal hold phù hợp. Test MinIO bucket không bật versioning không đủ bằng chứng cho cloud versioned bucket.

### Tình huống K — Retry PUT làm lộ secrets trên CI

SDK gặp 503, nhóm bật logging toàn bộ HTTP request, bao gồm presigned URL hoặc credentials.

**Định hướng:** cấu hình retry/backoff có giới hạn, dùng request IDs/status/attempt metadata trong logs đã redaction. Không in raw Authorization/presigned URL. Test 503/SlowDown bằng fault proxy có kiểm soát, không spam cloud bucket production.

### Tình huống L — Cleanup của test A xóa cả dữ liệu test B

Teardown chạy `DeleteBucket` hoặc LIST prefix `runs/` quá rộng trong sandbox shared, trong khi test B còn chạy.

**Định hướng:** mỗi run sở hữu prefix bất biến, cleanup chỉ đúng keys đã tạo, kiểm tra allowlist endpoint/bucket trước khi xóa. Có TTL/lifecycle cho stale run objects. Teardown không phải lý do để dùng admin credentials không giới hạn.

### Bài thực hành tổng hợp: xây một bộ kiểm thử storage có bằng chứng

Thiết kế một suite cho dịch vụ tài liệu:

1. **Environment:** MinIO Testcontainers ở port động, Spring TestContext inject endpoint/credentials giả, bucket và namespace riêng.
2. **Upload/download:** ghi binary fixture vào S3 SDK thật, GET lại đúng bytes, kiểm tra Content-Type/Content-Length/user metadata.
3. **Prefix isolation:** tạo hai tenant, mỗi bên có file riêng; LIST chỉ trả đúng các keys trong prefix, không lẫn tenant khác.
4. **Pagination:** cấu hình/tạo nhiều objects để LIST phải đi qua ít nhất hai trang; khẳng định không bỏ sót/nhân đôi keys.
5. **Delete:** xóa file A không ảnh hưởng file B; missing key được map đúng; thử repeated delete theo contract.
6. **Key validation:** original filename chứa ký tự `../`, slash và Unicode không thể điều khiển bucket/prefix của adapter.
7. **Security:** caller tenant A đọc B qua API bị từ chối, ngay cả khi A biết fileId; phân biệt authorization API và IAM restricted principal.
8. **Transactional workflow:** lưu metadata PostgreSQL và object MinIO; kiểm tra happy path và failure sau PUT nhưng trước DB commit; xác minh compensation/reconciliation.
9. **Presigned URL:** API chỉ cấp URL sau khi kiểm tra quyền, HTTP client không có AWS credentials tải/PUT thành công qua URL; callback không có object bị từ chối.
10. **Large files:** chạy multipart/streaming ở test suite phù hợp; kiểm tra abort, partial failure, checksum và không rò connection.
11. **Provider-specific:** thêm một AWS sandbox test với limited IAM + encryption/policy khi kiến trúc dựa vào các feature này.
12. **CI:** độc lập dữ liệu, cleanup có quyền sở hữu, redaction logs và ghi rõ phạm vi mỗi phép thử.

Với mỗi case, viết **Given – When – Then** cùng bucket, namespace, object key, fixture bytes, dependencies thật/giả, expected status, ranh giới transaction, cách cleanup và **điều chưa được chứng minh**. Không suy một testcase PUT/GET trên MinIO đã bao phủ mọi bucket policy và mọi failure mode cloud.

## 22. Checklist trước khi đưa object storage integration test vào CI

- [ ] Đã xác định rõ phạm vi kiểm tra: adapter + SDK + MinIO, API/service/DB, hay cloud-specific IAM/bucket policies.
- [ ] Bucket/namespace thuộc **test run riêng**; không dùng production bucket/credential.
- [ ] S3 endpoint dùng mapped host/port từ Testcontainers, không hardcode `localhost:9000`.
- [ ] Spring TestContext cấp endpoint/bucket/credentials **trước** khi tạo `S3Client` bean.
- [ ] Client adapter là thật; không mock chính S3Client khi mục tiêu là I/O qua giao thức S3.
- [ ] Object key được xây từ ID đã kiểm soát, không cho raw user filename điều khiển bucket/prefix.
- [ ] Mọi LIST/DELETE được giới hạn bởi prefix chính xác có delimiter và quyền sở hữu resource.
- [ ] Test upload kiểm tra **bytes đọc lại**, Content-Type, Content-Length và metadata, không chỉ absence of exception.
- [ ] Đã có fixture binary với bytes không phải text/UTF-8, so từng byte/digest.
- [ ] Không dùng ETag như MD5 mặc định; checksum scheme được định nghĩa rõ.
- [ ] LIST xử lý pagination/continuation token, test có nhiều trang nếu code cần.
- [ ] Test hai tenant chứng minh prefix isolation, nhưng không gọi đó là IAM verification.
- [ ] API/service kiểm tra tenant ownership trước khi GET/LIST/DELETE hoặc cấp presigned URL.
- [ ] Nếu cần policy test, dùng restricted principals và kiểm tra thật `GetObject`/`ListBucket`/`PutObject` permissions.
- [ ] Negative cases gồm missing object/bucket, access denied, invalid content type/size và storage timeouts theo rủi ro.
- [ ] DELETE không làm mất object tenant khác; biết sự khác nhau của bucket versioned và unversioned.
- [ ] Tệp lớn có streaming/multipart/abort logic, resource streams được đóng đúng.
- [ ] Tệp do người dùng tải lên được validation/scan trước khi cho public/download nếu policy yêu cầu.
- [ ] Nếu có presigned URL, test xác minh caller được ủy quyền, signed method/key/headers/TTL và request HTTP thật.
- [ ] Presigned URLs, API keys, session tokens và document bytes nhạy cảm không xuất hiện trong CI logs.
- [ ] Ranh giới transaction PostgreSQL và S3 được mô tả rõ, không xem `@Transactional` là distributed rollback.
- [ ] Có failure/compensation/reconciliation tests cho object mồ côi hoặc metadata trỏ object thiếu.
- [ ] Không dùng `Thread.sleep` vô lý cho workflow async; await trạng thái cuối đúng với deadline hữu hạn.
- [ ] Container/bucket/prefix/file IDs được cô lập, test không phụ thuộc thứ tự hoặc dữ liệu suite khác.
- [ ] Teardown chỉ xóa objects do run sở hữu; shared cloud sandbox có TTL/lifecycle guard.
- [ ] Context caching không giữ endpoint container đã dừng hoặc credentials của class khác.
- [ ] IAM, SSE-KMS, Object Lock, retention, replication hay versioning đặc thù được test trên provider hỗ trợ tính năng đó.
- [ ] CI thông báo đúng số storage integration tests đã chạy; lỗi có operation/bucket-key đã mask, status/request ID và nguyên nhân có thể tái hiện.
- [ ] Kết luận test nêu rõ **có chứng minh gì và chưa chứng minh gì**, không đồng nhất MinIO local với AWS production.

## Kết luận

Tích hợp object storage đáng tin cậy không chỉ là gọi `putObject` rồi nhận response thành công. Cần kiểm chứng **bucket/key chính xác**, phân tách dữ liệu bằng namespace/prefix, khả năng **đọc lại bytes nguyên vẹn**, metadata, listing/pagination, xóa đúng object và các failure paths. Với **AWS SDK for Java v2 + MinIO Testcontainers + JUnit 5 + Spring TestContext**, chúng ta giữ adapter và giao thức S3 thật, đồng thời dùng bucket hoặc vùng dữ liệu riêng để kiểm thử lặp lại ổn định trong CI.

Tuy nhiên, **prefix không tự tạo quyền truy cập**: authorization của ứng dụng và IAM/bucket policy là hai ranh giới riêng cần kiểm tra. PostgreSQL transaction không rollback S3 PUT, nên upload/download workflow có thể cần trạng thái PENDING/AVAILABLE, idempotency, compensation và reconcile. Với presigned URL, multipart, mã hóa, versioning, retention hoặc IAM/cloud-specific features, phải bổ sung đúng loại test ở provider phù hợp. Một bộ kiểm thử tốt không chỉ xanh; nó phải xác định **object nào, thuộc ai, được lưu ở đâu, có thể đọc/xóa trong điều kiện nào, và bằng chứng nào đã xác nhận điều đó**.
