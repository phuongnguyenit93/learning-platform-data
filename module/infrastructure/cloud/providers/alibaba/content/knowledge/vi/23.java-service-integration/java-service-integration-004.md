# Cấp URL tải tệp có thời hạn từ backend Java

Một hệ thống quản lý tài liệu thường lưu file trong **Alibaba Cloud Object Storage Service (OSS)**, còn ứng dụng Java chịu trách nhiệm xác thực người dùng, kiểm tra quyền xem tài liệu và ghi nhận hoạt động. Khi người dùng bấm **Tải xuống**, backend không nhất thiết phải đọc toàn bộ file từ OSS rồi chuyển tiếp qua Spring Boot. Thay vào đó, backend có thể cấp một **presigned URL** (URL đã ký, có hạn sử dụng) dành riêng cho thao tác tải tệp.

Bài học thuộc chương **Tích hợp dịch vụ trong Java** của module **CLOUD_PROVIDERS_ALIBABA**. Trên nền tảng Alibaba Cloud, đây là một mẫu tích hợp điển hình giữa Java/Spring Boot, RAM, OSS và trình duyệt/mobile. Cách thiết kế này giúp giảm tải backend, hỗ trợ mở rộng và kiểm soát chi phí truyền dữ liệu; đồng thời đòi hỏi hiểu đúng quyền truy cập, thời gian hiệu lực, an toàn thông tin và khả năng theo dõi lượt tải. Bài đặt ví dụ trên **OSS SDK for Java V1** với **chữ ký OSS V4** và chỉ rõ điểm cần thay đổi khi dùng OSS SDK for Java V2.

## 1. Mục tiêu và kết quả mong đợi

Sau bài học, người học có thể:

1. Giải thích cơ chế **GET presigned URL**, vai trò của backend Java và cách OSS xác minh chữ ký mà không cần browser giữ AccessKey.
2. Thiết kế API `GET /api/files/{id}/download-link` chỉ cấp URL sau khi xác thực, xác minh tenant/quyền sở hữu và trạng thái file.
3. Dùng Alibaba Cloud OSS SDK Java để tạo URL ký cho `GET`, cấu hình **OSS V4**, `RegionId`, endpoint và thời gian hết hạn.
4. Phân biệt quyền cấp URL trong ứng dụng với quyền `oss:GetObject` của danh tính ký; quản lý RAM role/STS an toàn.
5. Kiểm soát TTL, tránh lộ URL, xử lý download qua browser/mobile, CORS, filename, HTTP errors và việc thu hồi quyền.
6. Kiểm thử chức năng và các kịch bản bảo mật: BOLA/IDOR, file chưa sẵn sàng, URL bị chia sẻ, hết hạn, sai signature và đa tenant.

## 2. URL tải tệp có thời hạn hoạt động như thế nào?

### 2.1. Luồng dữ liệu chuẩn

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as Browser / Mobile
    participant BE as Backend Java
    participant DB as Database quyền/file
    participant OSS as Alibaba Cloud OSS

    U->>FE: Chọn Tải tệp
    FE->>BE: GET /api/files/{fileId}/download-link + access token
    BE->>BE: Xác thực token, lấy userId/tenantId
    BE->>DB: Tra metadata + kiểm tra quyền và trạng thái READY
    DB-->>BE: bucket/objectKey theo dữ liệu server
    BE->>BE: Ký GET URL với credential backend, TTL ngắn
    BE-->>FE: JSON {url, expiresAt}, Cache-Control: no-store
    FE->>OSS: GET URL đã ký (không kèm access token của ứng dụng)
    OSS->>OSS: Kiểm tra signature, thời hạn, quyền, object
    OSS-->>FE: 200 + dữ liệu file; hoặc 403/404
    FE-->>U: Tải xuống
~~~

Với mô hình này:

- **Backend Java** chịu trách nhiệm về **quyền nghiệp vụ**: người nào được lấy liên kết của tài liệu nào.
- **OSS** kiểm tra **chữ ký, hạn dùng và quyền cloud** rồi truyền nội dung file trực tiếp cho client.
- **Database** lưu `fileId`, tenant/owner, trạng thái và `objectKey`; không cần lưu signed URL lâu dài.
- **Trình duyệt** không biết AccessKey secret; nó chỉ nhận URL có quyền tải tạm thời. URL đó vẫn là **bearer capability**: ai sở hữu URL hợp lệ có thể dùng URL trong phạm vi và thời hạn của chữ ký.

URL có thể được dùng **nhiều lần trong thời hạn**, nếu các điều kiện truy cập khác vẫn còn thỏa. TTL chỉ giới hạn khoảng thời gian OSS chấp nhận yêu cầu mới; nó **không phải** cơ chế giới hạn URL dùng một lần.

### 2.2. Presigned URL thường chứa gì?

Ví dụ minh họa đã rút gọn, **không phải URL thật**:

~~~text
https://example-private-documents.oss-cn-hangzhou.aliyuncs.com/
  tenants/tenant-a/reports/report-2026.pdf
  ?x-oss-date=20261129T020000Z
  &x-oss-expires=300
  &x-oss-signature-version=OSS4-HMAC-SHA256
  &x-oss-credential=EXAMPLE/.../cn-hangzhou/oss/aliyun_v4_request
  &x-oss-signature=REDACTED
~~~

Các thông số V4 thể hiện thời điểm ký, khoảng hiệu lực, định danh credential và signature. Với credential tạm thời có STS, URL còn mang thông tin security token tương ứng. SDK tính toán và mã hóa các tham số này; **không tự viết thuật toán ký hoặc sửa query string sau khi ký**.

| Thành phần | Nguồn tin cậy | Ý nghĩa |
|---|---|---|
| `fileId` (UUID hoặc ID trong ứng dụng) | Client gửi, backend tra DB | Định danh nghiệp vụ; không phải object key |
| `tenantId`, `userId` | Identity token đã được backend xác minh | Kiểm tra phân quyền nội bộ |
| `bucket` | Cấu hình backend hoặc metadata đã kiểm soát | Không cho client tùy chọn bucket tùy ý |
| `objectKey` | Database/backend | Đường dẫn object trong OSS; tuyệt đối không suy ra trực tiếp từ fileId do client cung cấp |
| `expiresAt` | Backend quyết định | Thời điểm cuối cùng cấp quyền qua URL (cần xét STS/policy) |
| `x-oss-signature` và tham số ký | OSS SDK Java | Bảo vệ tính toàn vẹn của phương thức, resource và thông tin ký |
| `downloadName` | Metadata đã được kiểm tra | Tên hiển thị khi lưu file; phải chuẩn hóa trước khi đưa vào header |

## 3. Chọn kiến trúc tải file

| Phương án | Lưu lượng file đi qua | Khi nào phù hợp | Hạn chế chính |
|---|---|---|---|
| **Backend streaming proxy** | Client ↔ Java ↔ OSS | Phải kiểm tra nội dung từng byte, watermark/biến đổi nội dung tại backend, cần kiểm soát trực tiếp stream | Dùng băng thông/CPU/connection của Java; cần tối ưu backpressure và range |
| **Backend trả JSON chứa presigned URL** | Client ↔ OSS | Download chuẩn, đối tượng lớn, nhiều lượt tải, app frontend/mobile kiểm soát UX | Link là bearer secret và có thể bị chia sẻ trước khi hết hạn |
| **Backend trả HTTP 302/303 redirect đến URL ký** | Client ↔ OSS sau redirect | Muốn một endpoint download đơn giản từ trình duyệt | Cần kiểm soát caching, Referer, cookie/auth behavior, lộ Location trên một số tầng log |
| **CDN + cơ chế ký phù hợp** | Client ↔ CDN ↔ OSS | Lượng tải lớn, phạm vi địa lý rộng, cần tối ưu egress/latency | Chữ ký OSS và CDN là cơ chế khác nhau; cần thiết kế cache và kiểm soát truy cập riêng |

Trong bài, dùng phương án **backend trả JSON chứa URL ký** để dễ thể hiện kiểm tra quyền và thời gian hết hạn. Với download lớn, backend tránh tải file vào RAM; OSS xử lý luồng dữ liệu trực tiếp. Chi phí dữ liệu ra Internet, request và CDN (nếu dùng) vẫn cần được tính trong thiết kế.

## 4. Chuẩn bị trên Alibaba Cloud

### 4.1. Bucket và object

Giả sử có các cấu hình minh họa:

| Cấu hình | Ví dụ | Lưu ý |
|---|---|---|
| OSS Region | `cn-hangzhou` | Region phải đúng với bucket |
| Public endpoint | `https://oss-cn-hangzhou.aliyuncs.com` | URL trả cho thiết bị ngoài Alibaba Cloud cần endpoint truy cập được từ thiết bị đó |
| Bucket | `example-private-documents` | Bucket **private**, tắt public read |
| Object key | `tenants/tenant-a/reports/report-2026.pdf` | Key gồm đầy đủ prefix, **không chứa tên bucket** |
| TTL mặc định | **300 giây (5 phút)** | Quyết định của ứng dụng; giới hạn theo mức nhạy cảm và trải nghiệm |
| Ký URL | **OSS Signature V4** | Cơ chế được Alibaba Cloud khuyến nghị; tối đa **7 ngày** cho presigned URL V4 |

Trong môi trường ECS/ACK/SAE, backend có thể kết nối OSS qua internal endpoint để thực hiện các tác vụ server-side. Nhưng **URL cho người dùng ngoài Internet phải chứa hostname mà người dùng có thể truy cập**. Không vô tình tạo URL dùng `oss-cn-hangzhou-internal.aliyuncs.com` rồi trả cho browser bên ngoài VPC.

Nếu dùng custom domain, cần cấu hình CNAME/OSS client chính xác; chữ ký, hostname và đường truy cập phải nhất quán.

### 4.2. Quyền RAM tối thiểu

Danh tính **ký URL** (RAM role hoặc credential provider của backend) phải có quyền tương ứng **`oss:GetObject`** đối với object mà người dùng sẽ tải. Alibaba Cloud nêu rằng việc tính chữ ký có thể làm tại phía client/SDK mà không gửi request lên OSS; **việc tải thật** mới cần thỏa quyền `GetObject`.

Khuyến nghị:

1. Dùng **RAM role** gắn với workload, hoặc **STS temporary credential**; tránh AccessKey lâu dài và tuyệt đối không đặt AccessKey trong frontend.
2. Chỉ cho phép `oss:GetObject` với bucket/prefix phù hợp; không cấp `oss:*` nếu không cần.
3. Tách quyền upload, delete và list object khỏi danh tính chỉ dùng để ký link tải.
4. Nếu backend dùng chung một RAM role để phục vụ nhiều tenant, **RAM policy không tự hiểu tenant nghiệp vụ**. Kiểm tra tenant/owner ở backend là bắt buộc; cân nhắc credential/policy tách biệt theo tenant khi yêu cầu bảo mật cao.
5. Nếu bucket dùng mã hóa bằng KMS hoặc chính sách bổ sung, xác minh các quyền liên quan đến việc đọc/giải mã theo cấu hình sản phẩm.

**Ví dụ chính sách scope cho một tenant cố định**, cần thay bằng ARN thật và kiểm tra với RAM Policy Editor:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:example-private-documents/tenants/tenant-a/*"
      ]
    }
  ]
}
~~~

Đây **không** phải chính sách dùng nguyên xi cho backend phục vụ mọi tenant: nếu tenant-b có đường dẫn riêng, vai trò hoặc chính sách phải phù hợp với tài nguyên được phép. Cần kiểm tra cả bucket policy, deny policy, resource group/condition và thời hạn STS khi bị từ chối.

### 4.3. Chọn phiên bản OSS SDK Java

Alibaba Cloud có nhiều dòng Java SDK; cần phân biệt:

| Thư viện | Maven coordinates | API tạo URL ký |
|---|---|---|
| **OSS SDK for Java V1** (ví dụ trong bài) | `com.aliyun.oss:aliyun-sdk-oss` | `OSS.generatePresignedUrl(...)`, `GeneratePresignedUrlRequest` |
| **OSS SDK for Java V2** | `com.aliyun:alibabacloud-oss-v2` | API/đối tượng presign của V2, khác với V1; tham khảo mẫu trong repo SDK V2 |
| **Alibaba Cloud OpenAPI SDK V2.0** cho ECS/RDS... | Client được sinh theo từng sản phẩm | Không đồng nhất với OSS Java V1 hay OSS Java V2 |

**Lưu ý:** tên `V2` trong OSS SDK mới **không đồng nghĩa** với tên `SDK V2.0` dùng chung cho các OpenAPI như ECS. Bài chọn API V1 vì tài liệu Alibaba Cloud có ví dụ trực tiếp cho `generatePresignedUrl` và OSS V4. Khi chuyển sang OSS SDK Java V2, giữ nguyên nguyên tắc thiết kế backend nhưng thay lớp client/cơ chế presign theo phiên bản đã cài; không trộn `com.aliyun.oss.*` với `com.aliyun.sdk.service.oss2.*`.

## 5. Thiết kế dữ liệu trước khi viết API

Trong database, một bản ghi file có thể chứa:

| Cột | Ví dụ | Vai trò |
|---|---|---|
| `id` | UUID do ứng dụng tạo | Định danh đưa ra API |
| `tenant_id` | `tenant-a` | Phân vùng dữ liệu |
| `owner_id` | `user-17` | Chủ sở hữu hoặc căn cứ để kiểm tra ACL |
| `object_key` | `tenants/tenant-a/reports/abc.pdf` | Key thật của OSS |
| `original_name` | `quarterly-report.pdf` | Tên file hiển thị (đã kiểm soát) |
| `status` | `READY` | Không cấp link khi file đang `UPLOADING`, `QUARANTINED` hay `DELETED` |
| `object_version_id` (nếu dùng versioning) | VersionId từ OSS | Khóa version cụ thể khi cần tải đúng bản đã được duyệt |
| `checksum`, `size_bytes` | Metadata | Hỗ trợ tính toàn vẹn, quota và UI |

Tránh các mẫu sau:

- `GET /download?key=tenants/other-tenant/private.pdf` rồi ký trực tiếp `key` từ query.
- Chỉ kiểm tra user đã đăng nhập, bỏ qua quyền trên **fileId cụ thể**.
- Dùng object key có thể đoán được làm toàn bộ cơ chế bảo mật.
- Lưu presigned URL vào bảng file như thuộc tính vĩnh viễn; link hết hạn và có thể lộ qua sao lưu/log.
- Ký URL khi file mới upload nhưng chưa quét malware, chưa qua bước xét duyệt hoặc chưa ở trạng thái READY.

Để tránh **Broken Object Level Authorization (BOLA/IDOR)**, backend phải đối chiếu cả quyền người gọi và tài nguyên **sau khi** tra cứu bản ghi. API không nên tiết lộ sự tồn tại của file thuộc tenant khác; có thể trả 404 thống nhất cho hai trường hợp “không tồn tại” và “không có quyền”.

## 6. Tích hợp OSS V4 vào Spring Boot

Ví dụ dưới đây dành cho **Spring Boot 3 / Java 17** với **OSS SDK for Java V1**. Đây là skeleton tích hợp: cần nối `StoredFileRepository` với database thật và cấu hình xác thực của hệ thống.

### 6.1. Dependency Maven

~~~xml
<!-- Đặt trong phần dependencies của pom.xml; chọn phiên bản đã kiểm thử -->
<dependency>
    <groupId>com.aliyun.oss</groupId>
    <artifactId>aliyun-sdk-oss</artifactId>
    <version>3.18.4</version>
</dependency>

<!-- Các dependency Spring Boot thông thường -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

`3.18.4` là phiên bản ví dụ của OSS SDK Java V1, không khẳng định là phiên bản mới nhất. Đồng bộ version Spring Boot bằng BOM của dự án và kiểm tra compatibility/security theo quy trình quản lý dependency.

### 6.2. Cấu hình ứng dụng

~~~yaml
# application.yml (minh họa; thay bằng bucket và endpoint của môi trường)
app:
  oss:
    region: cn-hangzhou
    endpoint: https://oss-cn-hangzhou.aliyuncs.com
    bucket: example-private-documents
~~~

Không đưa `accessKeyId`, `accessKeySecret` hay STS token vào YAML/commit. Trong ví dụ local, SDK lấy credential từ biến môi trường `OSS_ACCESS_KEY_ID` và `OSS_ACCESS_KEY_SECRET`. Khi chạy production trên Alibaba Cloud, hãy sử dụng **credential provider theo RAM role/STS của workload** và xác minh SDK V1 đã được cấu hình provider phù hợp với môi trường, thay vì duy trì khóa tĩnh lâu dài.

**`OssProperties.java`:**

~~~java
package demo.files;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.oss")
public record OssProperties(
        String region,
        String endpoint,
        String bucket
) {}
~~~

**`OssClientConfig.java`:**

~~~java
package demo.files;

import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(OssProperties.class)
public class OssClientConfig {

    @Bean(destroyMethod = "shutdown")
    public OSS ossClient(OssProperties settings) {
        ClientBuilderConfiguration clientConfig =
                new ClientBuilderConfiguration();
        clientConfig.setSignatureVersion(SignVersion.V4);

        // Demo local: lấy khóa từ môi trường, không hardcode.
        // Production: thay bằng CredentialsProvider của RAM role/STS.
        return OSSClientBuilder.create()
                .endpoint(settings.endpoint())
                .region(settings.region())
                .credentialsProvider(
                        CredentialsProviderFactory
                                .newEnvironmentVariableCredentialsProvider())
                .clientConfiguration(clientConfig)
                .build();
    }
}
~~~

`OSS` là bean dùng lại cho nhiều request, được Spring đóng khi shutdown. Không tạo/đóng một client trong mỗi lần cấp URL vì gây lãng phí tài nguyên và phức tạp hóa vòng đời kết nối. Region và endpoint phải được kiểm tra từ cấu hình môi trường.

### 6.3. Abstraction của metadata và quyền truy cập

**`StoredFile.java`:**

~~~java
package demo.files;

import java.util.UUID;

public record StoredFile(
        UUID id,
        String tenantId,
        String ownerId,
        String objectKey,
        String originalName,
        boolean ready
) {}
~~~

**`StoredFileRepository.java`:**

~~~java
package demo.files;

import java.util.Optional;
import java.util.UUID;

// Hợp đồng tại tầng nghiệp vụ: cần một implementation từ JPA/JDBC...
public interface StoredFileRepository {
    Optional<StoredFile> findById(UUID id);
}
~~~

Ứng dụng thật nên có `DocumentAccessPolicy` hoặc authorization service để xử lý **owner, nhóm được chia sẻ, vai trò quản trị, trạng thái thu hồi và điều kiện ngữ cảnh**. Để làm rõ luồng, ví dụ chỉ cho **owner của đúng tenant** tải file. Repository phải được triển khai bởi Spring bean trong dự án thực; snippet trên chưa thể khởi động độc lập nếu thiếu implementation.

### 6.4. Service tạo URL với GET và TTL 5 phút

**`DownloadLink.java`:**

~~~java
package demo.files;

import java.time.Instant;

// Response DTO, không bao gồm objectKey/credential gốc.
public record DownloadLink(String url, Instant expiresAt) {}
~~~

**`DownloadLinkService.java`:**

~~~java
package demo.files;

import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.net.URL;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;
import java.util.UUID;

@Service
public class DownloadLinkService {
    private static final long URL_TTL_SECONDS = 300L;

    private final StoredFileRepository files;
    private final OSS oss;
    private final OssProperties settings;

    public DownloadLinkService(
            StoredFileRepository files,
            OSS oss,
            OssProperties settings) {
        this.files = files;
        this.oss = oss;
        this.settings = settings;
    }

    public DownloadLink issue(
            UUID fileId,
            String callerTenantId,
            String callerUserId) {

        StoredFile file = files.findById(fileId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Không tìm thấy tệp"));

        // Chính sách demo: chỉ owner trong cùng tenant được tải.
        // Với tệp chia sẻ, thay bằng quyền nghiệp vụ thực của hệ thống.
        if (!Objects.equals(file.tenantId(), callerTenantId)
                || !Objects.equals(file.ownerId(), callerUserId)) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Không tìm thấy tệp");
        }

        if (!file.ready()) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Tệp chưa sẵn sàng");
        }

        // Defense-in-depth: key lấy từ DB phải thuộc prefix tenant.
        String prefix = "tenants/" + file.tenantId() + "/";
        String objectKey = file.objectKey();
        if (objectKey == null
                || !objectKey.startsWith(prefix)
                || objectKey.length() <= prefix.length()) {
            throw new IllegalStateException("Object key bất hợp lệ");
        }

        Instant expiresAt = Instant.now().plusSeconds(URL_TTL_SECONDS);

        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                        settings.bucket(), objectKey, HttpMethod.GET);

        request.setExpiration(Date.from(expiresAt));

        // Tùy chọn: để trình duyệt tải thay vì preview.
        // Tên cố định an toàn cho demo; tên thật cần sanitize/encode.
        request.getResponseHeaders()
                .setContentDisposition(
                        "attachment; filename=\"download.bin\"");

        URL signed = oss.generatePresignedUrl(request);
        return new DownloadLink(signed.toExternalForm(), expiresAt);
    }
}
~~~

Điểm cốt lõi là `fileId` từ client chỉ dùng để **tra cứu bản ghi**, còn `bucket` và `objectKey` lấy từ server sau khi xác thực quyền. TTL được chốt tại một thời điểm duy nhất và truyền cho SDK. Cấu hình này tạo link ký cho **HTTP GET**; không vô tình cấp quyền `PUT`, `DELETE` hay truy cập cả prefix.

**Chữ ký được tạo cục bộ** nên việc `generatePresignedUrl(...)` trả thành công **chưa chứng minh** object đang tồn tại hoặc bên nhận chắc chắn có thể tải. Nếu ứng dụng cần bảo đảm tồn tại trước khi cấp URL, có thể gọi `doesObjectExist`/`headObject` qua OSS trước đó, nhưng sẽ tăng latency và request charge; giữa thời điểm HEAD và GET vẫn có thể xảy ra thay đổi trạng thái (race condition). Với file metadata được ghi sau khi upload thành công, cách thường dùng là chỉ phát URL cho record `READY` và xử lý 404 ở bước GET.

## 7. Controller trả URL sau khi xác thực

Giả định backend đã xác thực JWT từ một issuer tin cậy và token chứa claim `tenant_id` do hệ thống quản lý danh tính cấp. Claim tenant không được nhận trực tiếp từ query hay body request.

**`FileDownloadController.java`:**

~~~java
package demo.files;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.UUID;

@RestController
@RequestMapping("/api/files")
public class FileDownloadController {

    private final DownloadLinkService links;

    public FileDownloadController(DownloadLinkService links) {
        this.links = links;
    }

    @GetMapping("/{fileId}/download-link")
    public ResponseEntity<DownloadLink> link(
            @PathVariable UUID fileId,
            @AuthenticationPrincipal Jwt jwt) {

        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Thiếu thông tin tenant");
        }

        DownloadLink result =
                links.issue(fileId, tenantId, jwt.getSubject());

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .header("Referrer-Policy", "no-referrer")
                .body(result);
    }
}
~~~

**`SecurityConfig.java`** — cấu hình minh họa cho ứng dụng sử dụng OAuth 2 Resource Server và xác thực mọi endpoint:

~~~java
package demo.files;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(a -> a.anyRequest().authenticated())
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
                .build();
    }
}
~~~

Production còn cần cấu hình `issuer-uri` hoặc `jwk-set-uri` phù hợp, validation issuer/audience và chính sách CORS/CSRF theo loại frontend. Nếu ứng dụng dùng session/cookie hoặc API Gateway thay vì JWT, đổi lớp xác thực nhưng giữ nguyên kiểm tra **fileId + tenant + quyền nghiệp vụ**. Không tin claim `tenant_id` của token chưa được ký và kiểm chứng.

### 7.1. API contract

~~~http
GET /api/files/35de9075-0c73-47cf-ac17-e0b2e156d956/download-link HTTP/1.1
Authorization: Bearer <access-token-cua-ung-dung>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Referrer-Policy: no-referrer

{
  "url": "https://example-private-documents.oss-cn-hangzhou.aliyuncs.com/tenants/tenant-a/reports/report-2026.pdf?x-oss-date=...&x-oss-expires=300&x-oss-signature=REDACTED",
  "expiresAt": "2026-11-29T02:05:00Z"
}
~~~

Đây là **response do backend tự định nghĩa**, không phải định dạng response mặc định của OSS. Trong ví dụ, `expiresAt` cố định để giải thích dữ liệu và không đại diện thời gian hiện tại. Trong production, thời điểm lấy từ `Instant.now()`.

Bảng trạng thái trả về khuyến nghị:

| HTTP backend | Tình huống | Ý nghĩa |
|---|---|---|
| 200 | Xác thực, có quyền, file READY, ký thành công | Client nhận link |
| 401 | Không có token hoặc token không hợp lệ | Đăng nhập/làm mới session |
| 403 | Identity hợp lệ nhưng thiếu context bắt buộc hoặc policy ứng dụng từ chối | Không cấp link |
| 404 | File không tồn tại **hoặc không thuộc phạm vi người gọi** | Hạn chế suy đoán ID của tenant khác |
| 409 | File chưa READY, đang scan/chờ duyệt | Hiển thị trạng thái, thử lại sau khi sẵn sàng |
| 429 | Vượt rate limit cấp URL | Giảm nhịp yêu cầu |
| 5xx | Cấu hình OSS, provider hoặc backend gặp lỗi | Ghi correlationId, điều tra, không gửi credential cho client |

Không biến mã lỗi của backend thành thông báo chứa objectKey nhạy cảm, AccessKey, token STS, full signed URL hoặc stack trace.

## 8. Frontend/mobile sử dụng URL như thế nào?

Client chỉ cần gọi **backend bằng thông tin xác thực của chính ứng dụng**, nhận URL rồi điều hướng browser sang URL của OSS. Không gửi header `Authorization: Bearer <app-token>` cho OSS.

~~~javascript
async function downloadFile(fileId, appAccessToken) {
  const response = await fetch(
    "/api/files/" + encodeURIComponent(fileId) + "/download-link",
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + appAccessToken,
        "Accept": "application/json"
      },
      cache: "no-store"
    }
  );

  if (!response.ok) {
    throw new Error("Không cấp được liên kết tải: " + response.status);
  }

  const link = await response.json();
  // Điều hướng tới OSS, browser tự xử lý download/Content-Disposition.
  window.location.assign(link.url);
}
~~~

Nếu muốn giữ nguyên màn hình hiện tại, có thể sử dụng một thẻ `<a>` tạo bằng JavaScript, đặt `href` là URL đã ký, rồi click; tên hiển thị/download phụ thuộc header `Content-Disposition` của OSS và hành vi browser. Với SPA, **fetch toàn bộ file thành Blob** có thể tốn bộ nhớ cho file lớn; nên ưu tiên browser download trực tiếp.

**CORS khác nhau theo cách tải:**

- Điều hướng trình duyệt trực tiếp tới URL OSS để tải tệp thường **không cần cấu hình OSS CORS cho JavaScript**.
- Dùng `fetch(url)` rồi đọc body/headers bằng JavaScript từ origin khác **cần** cấu hình CORS phù hợp trên OSS: origin chính xác, method `GET`/`HEAD`, allowed headers và exposed headers nếu muốn đọc `Content-Disposition`, `ETag`...
- CORS **không thay thế** cơ chế xác thực hay RAM permission; nó là quy tắc của trình duyệt. Ứng dụng native, curl và người dùng đã cầm signed URL không bị hạn chế theo cùng cơ chế browser CORS.

Với ứng dụng mobile, có thể sử dụng HTTP client/DownloadManager để tải về storage; lưu ý mã lỗi, resume/range nếu cần và việc URL hết hạn trong quá trình chờ tải. Khi URL sắp hết hạn trước khi bắt đầu request mới, gọi lại endpoint backend để cấp URL khác.

## 9. TTL, hạn sử dụng và đặc tính bảo mật của URL

### 9.1. TTL ngắn đến mức nào?

Đối với file cá nhân, báo cáo nội bộ hoặc chứng từ, **5 phút** thường là điểm khởi đầu dễ vận hành; không phải quy tắc cố định cho mọi hệ thống.

| Loại nội dung | TTL tham khảo | Giải thích |
|---|---:|---|
| Tài liệu nhạy cảm, yêu cầu chỉ tải ngay | 30–120 giây | Giảm cửa sổ lộ link; cần hỗ trợ người dùng kết nối chậm |
| Tài liệu thường, browser download | 3–10 phút | Cân bằng trải nghiệm và thời gian có thể bị sử dụng lại |
| Tệp lớn hoặc khách hàng mobile nhiều lần retry | 5–30 phút, cân nhắc riêng | Có thể cần link mới cho từng lần retry/resume |
| Chia sẻ công khai có kiểm soát | Thiết kế policy riêng | Không mặc định sử dụng link dài ngày cho dữ liệu riêng tư |

OSS Signature V4 quy định hiệu lực tối đa **7 ngày**, nhưng **ứng dụng nên chọn TTL ngắn hơn rất nhiều** theo nhu cầu. Khi dùng STS, khả năng sử dụng link còn bị chi phối bởi thời hạn token, RAM permission và các chính sách liên quan; không giả định một link ký với TTL 1 giờ sẽ hoạt động đủ 1 giờ nếu credential tạm thời hết hạn sớm hơn.

### 9.2. Điều gì xảy ra khi URL hết hạn?

Đối với yêu cầu GET **mới** đến sau thời hạn, OSS sẽ từ chối chữ ký hết hạn. Nếu một phiên tải đã bắt đầu hợp lệ trước hạn, kết quả của kết nối đang mở phụ thuộc hành vi dịch vụ/kết nối; không nên hứa cơ chế “ngắt byte tải đúng giây hết hạn”. Với tải nhiều phần, resume/range sau khi link hết hạn có thể cần URL mới.

Các giới hạn thường bị hiểu sai:

- **Không phải one-time link:** một người khác có thể dùng URL bị lộ trước khi hết hạn.
- **Không tự thu hồi khi user đăng xuất:** OSS xác thực URL độc lập với session ứng dụng.
- **Không tự thu hồi khi chủ file bỏ quyền trong DB:** thay đổi quyền nội bộ ngăn cấp URL **mới**, nhưng URL cũ vẫn có thể còn hiệu lực.
- **Không kiểm tra session của backend khi GET từ OSS:** muốn kiểm tra ở mỗi byte/request cần mô hình khác như proxy hoặc gateway truy cập được kiểm soát.
- **Không bảo đảm giới hạn byte/quota tải:** TTL là hạn thời gian, không phải hạn dung lượng hay số lượt.

### 9.3. Phòng rò rỉ URL

Presigned URL là thông tin truy cập tạm thời, cần được bảo vệ tương tự một secret có hạn.

1. **HTTPS mọi chặng:** backend và OSS URL dùng HTTPS; tránh mixed content.
2. **Không log full signed URL** vào application log, reverse proxy, APM, analytics, crash report, browser error report hoặc helpdesk ticket.
3. Response cấp URL có `Cache-Control: no-store`; cân nhắc `Referrer-Policy: no-referrer` tại trang tải và không nhúng URL vào trang chứa script/analytics không tin cậy.
4. **Không đưa URL vào email/chat** trừ khi đó chính là yêu cầu chia sẻ có kiểm soát; người nhận có thể chuyển tiếp.
5. Hạn chế hiển thị URL trong DOM lâu dài, localStorage hoặc lịch sử xử lý nếu không cần. Khi lỗi, ghi `fileId`/`correlationId` thay vì full query signature.
6. Giới hạn tốc độ endpoint cấp link theo user/tenant/IP; giới hạn số link có thể phát cho một file trong thời gian ngắn nếu có nguy cơ lạm dụng.
7. Không áp dụng cache public cho response chứa URL; proxy/caching layer không được dùng nhầm key dẫn tới user này nhận URL của user khác.

**Lưu ý:** phía OSS/CDN và browser có những cơ chế log/caching riêng. Không thể coi `no-store` trên response **backend** là tự động áp dụng lên mọi bản sao của **dữ liệu object**. Cần cấu hình `Cache-Control` của object/CDN nếu việc lưu cache nội dung là nhạy cảm.

## 10. Header tải tệp: filename, preview và MIME type

Mặc định, browser quyết định tải về hay preview dựa vào `Content-Type`, `Content-Disposition`, domain và chính sách browser. Trong ví dụ, service dùng:

~~~java
request.getResponseHeaders()
        .setContentDisposition("attachment; filename=\"download.bin\"");
~~~

Khi cần tên thật, chuẩn hóa `originalName`. Với tên ASCII, có thể whitelist ký tự chữ/số, dấu chấm, gạch dưới và gạch nối; đặt mặc định khi không hợp lệ. Với Unicode, dùng mã hóa header theo tiêu chuẩn hỗ trợ và kiểm tra với browser, SDK, proxy và OSS. **Không nối thẳng tên file từ người dùng** vào `Content-Disposition` vì ký tự điều khiển hoặc dấu nháy có thể làm sai header.

OSS SDK có cơ chế **response header overrides** cho presigned URL. Phải thiết lập các response override **trên request trước khi ký**, thay vì nối `&response-content-disposition=...` vào URL đã tạo. Nếu muốn preview PDF/ảnh, cân nhắc `inline` hoặc MIME type thích hợp và đánh giá nguy cơ nội dung độc hại, đặc biệt HTML/SVG do người dùng upload.

Giữ metadata `Content-Type` đúng ngay từ bước upload. Với file không tin cậy, chọn `attachment` và hạn chế inline có thể giúp giảm nguy cơ trình duyệt thực thi nội dung trên origin của doanh nghiệp.

## 11. Nâng cao: versioning, object thay đổi và thu hồi

### 11.1. Object có thể bị thay thế

Nếu cùng một `objectKey` bị ghi đè trong thời hạn link, URL GET chỉ định key có thể trả **nội dung mới nhất** theo cách OSS xử lý resource đó. Với chứng từ đã duyệt hoặc dữ liệu pháp lý cần bất biến, dùng **key không tái sử dụng** (ví dụ UUID, content hash) hoặc **object versioning**.

Nếu bật versioning và muốn link trỏ đến **version cụ thể**, đưa `versionId` vào **query parameter của yêu cầu ký** trước khi tạo signature:

~~~java
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import java.net.URL;
import java.util.Date;
import java.util.Map;

GeneratePresignedUrlRequest request =
        new GeneratePresignedUrlRequest(bucketName, objectKey, HttpMethod.GET);
request.setExpiration(new Date(System.currentTimeMillis() + 300_000L));
request.setQueryParameter(Map.of("versionId", trustedVersionId));

URL url = oss.generatePresignedUrl(request);
~~~

Đây là đoạn minh họa bổ sung nằm trong context có sẵn `OSS oss` và biến từ backend. `trustedVersionId` phải lấy từ metadata đã được bảo vệ; quyền truy cập version và cách đọc object cụ thể cần theo chính sách/tài liệu OSS tương ứng.

### 11.2. Muốn vô hiệu hóa URL đã cấp thì làm gì?

Không có nút “revoke URL theo `fileId`” trong ứng dụng có thể tức thì thu hồi một link OSS còn hạn. Các biện pháp phụ thuộc tình huống:

- **Ngăn phát link mới:** đặt record `REVOKED/DELETED` ở DB, thay đổi quyền chia sẻ.
- **Ngăn tải thật từ OSS:** xóa/di chuyển đối tượng, thay đổi policy/credential hoặc key truy cập phù hợp và kiểm tra hiệu lực. Đây là thay đổi ảnh hưởng hệ thống, cần cân nhắc tác động đến link hợp lệ khác.
- **Giảm cửa sổ rủi ro:** dùng TTL ngắn, scope RAM hẹp, tách link theo object/version và quản lý cache.
- **Yêu cầu thu hồi gần như tức thời:** dùng backend proxy hoặc một tầng truy cập có thể **kiểm tra quyền ở mỗi request**; chấp nhận chi phí/độ trễ bổ sung.

Nếu dùng CDN, phải xem xét TTL cache và cơ chế invalidation/URL authentication riêng. Hết hạn của chữ ký OSS **không luôn có nghĩa** mọi bản dữ liệu đã được CDN cache đều tự biến mất ngay lập tức nếu CDN được cấu hình cho phép trả nội dung từ cache.

## 12. Lỗi thường gặp và chẩn đoán

Phân biệt **lỗi cấp link từ backend** với **lỗi GET link tại OSS**.

| Thời điểm | Dấu hiệu | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|---|
| Backend xác thực | HTTP 401/403 | JWT sai issuer/audience, session hết hạn, thiếu tenant claim | Sửa xác thực; không cấp link |
| Backend phân quyền | HTTP 404/403 | User khác tenant/owner, file bị thu hồi | Kiểm tra ACL, chia sẻ, truy vấn DB |
| Backend kiểm tra trạng thái | HTTP 409 | File chưa READY, đang quét/duyệt | Đợi workflow hoàn tất |
| Backend ký | Exception/cấu hình | Credential provider không tìm thấy key, region/endpoint không hợp lệ | Kiểm tra RAM role/provider và config, không log secret |
| OSS GET | 403 `AccessDenied` | Danh tính ký không có `oss:GetObject`, policy deny, STS bị giới hạn | Kiểm tra RAM và bucket policy, object resource |
| OSS GET | 403 `SignatureDoesNotMatch` | URL bị sửa, endpoint/region/chữ ký sai, encoding lỗi | Không nối/sửa query, tạo lại URL bằng SDK với V4 |
| OSS GET | 403 `RequestTimeTooSkewed` hoặc lỗi thời gian | Đồng hồ lệch quá mức, timestamp không hợp lệ | Đồng bộ NTP, kiểm tra thời gian server ký |
| OSS GET | 403 URL hết hạn | Link đã quá TTL, STS hết hạn hoặc policy đổi | Xin link mới sau khi backend kiểm tra quyền |
| OSS GET | 404 `NoSuchKey` | Object bị xóa, sai key/chữ hoa, upload chưa hoàn tất | Đối chiếu metadata và trạng thái OSS |
| OSS GET | Browser CORS error | JavaScript `fetch` khác origin nhưng OSS CORS chưa phù hợp | Cấu hình CORS hoặc chuyển sang điều hướng tải trực tiếp |
| OSS GET | URL private/internal không truy cập | Backend ký bằng endpoint chỉ có trong VPC | Tạo URL bằng public/custom domain truy cập được |
| Client hiển thị file thay vì tải | Browser xử lý inline | MIME type/Content-Disposition chưa phù hợp | Thiết lập response override trước khi ký |

**Không mặc định coi mọi HTTP 403 là “link hết hạn”.** Cần đọc `Code`, `Message` và `RequestId` trong phản hồi OSS. Ghi `RequestId` để tra cứu sự cố, nhưng **không ghi đầy đủ URL** vào log. Lỗi `SignatureDoesNotMatch` đặc biệt dễ xuất hiện nếu ứng dụng tự URL-encode key lần thứ hai, đổi hostname đã ký hoặc tự nối query param sau khi tạo URL.

### 12.1. Ghi log đúng và audit đúng

Khi **cấp link**, nên ghi sự kiện nghiệp vụ:

~~~json
{
  "event": "download_link_issued",
  "fileId": "35de9075-0c73-47cf-ac17-e0b2e156d956",
  "tenantId": "tenant-a",
  "userId": "user-17",
  "ttlSeconds": 300,
  "result": "ALLOWED",
  "correlationId": "trace-example-27"
}
~~~

Đây là log **đã phát link**, **không chứng minh** client đã tải được file. Muốn audit lượt tải thật, cần xem xét OSS access logging, log CDN hoặc cơ chế download proxy có hỗ trợ đối soát. Với file cực kỳ nhạy cảm, nếu bắt buộc xác nhận việc đọc nội dung từ người nhận, một signed GET URL đơn giản có thể không đáp ứng yêu cầu nghiệp vụ.

Tránh gắn `fileId` có cardinality lớn hoặc RequestId vào metric label dùng tổng hợp. Nên đo tổng số link phát, denied, lỗi ký, tỷ lệ GET lỗi, bytes egress, p95 latency và số request theo tenant/product trong phạm vi ngân sách quan sát.

## 13. Giới hạn tốc độ, mở rộng và chi phí

Một Java service ở quy mô lớn có thể phát hàng nghìn signed URL mỗi phút vì việc ký thường được thực hiện ở phía SDK mà không cần tải nội dung. Dù vậy:

- **API cấp link phải rate limit**, vì một account có thể tạo số lượng lớn link để lạm dụng quyền đọc hoặc gây tải dữ liệu.
- **Không lưu cache URL dùng chung giữa người dùng**: điều kiện truy cập có thể khác nhau; cache sai key gây lộ link.
- **Không cần HEAD object trên mọi lần cấp link** nếu metadata đáng tin cậy và quy trình upload ghi trạng thái nhất quán; HEAD làm tăng latency và request count.
- **Dùng connection pooling đúng mức** khi backend có gọi OSS; giữ client bean thay vì tạo mỗi request.
- **Theo dõi egress**: truyền file trực tiếp từ OSS tiết kiệm tài nguyên Java nhưng vẫn có chi phí request, lưu trữ, dữ liệu ra Internet và/hoặc CDN.
- **File lớn/thiết bị mạng yếu**: xem xét hỗ trợ Range, resume và cấp lại link trước các GET mới khi link hết hạn; đừng kéo TTL lên mức quá dài chỉ để giải quyết một số kết nối chậm.
- **Metadata lifecycle**: xóa file trong DB và xóa object nên đi qua workflow có thể retry/đối soát để tránh file mồ côi hay link tới object đã mất.

Nếu dùng CDN, so sánh trực tiếp hai mô hình: presigned OSS URL qua origin và signed URL/signed cookie riêng của CDN. Cần thiết kế bảo vệ origin để CDN hoặc người dùng không vô tình bypass chính sách download.

## 14. Bảo mật theo lớp: checklist thiết kế

Một API chỉ trả 200 khi user đăng nhập vẫn **chưa đủ an toàn**. Tối thiểu cần:

| Lớp | Kiểm tra cần có |
|---|---|
| Identity | JWT/session từ issuer đáng tin; xác minh signature, issuer, audience, expiry |
| Authorization | Kiểm tra `fileId` thuộc tenant, owner/shared ACL, trạng thái thu hồi |
| Data boundary | `bucket` và `objectKey` chỉ từ backend; chống đọc xuyên tenant |
| Credentials | RAM role/STS, quyền `oss:GetObject` tối thiểu, không hardcode secret |
| Signature | OSS V4, GET, endpoint/region đúng, TTL ngắn, không sửa URL sau ký |
| Browser | HTTPS, no-store, Referrer-Policy; hiểu CORS và rủi ro download/preview |
| Storage | Bucket private, ACL/bucket policy phù hợp, mã hóa khi cần, object/version lifecycle |
| Monitoring | Audit phát link, OSS access log, alert denied/throttling/egress bất thường |
| Revocation | Hiểu URL dùng lại đến hạn; chọn cơ chế proxy nếu cần thu hồi tức thì |
| Multi-tenancy | Test cross-tenant, cross-user, admin roles, object key/path bất thường |

Đặc biệt, **không dùng quy tắc “nếu key bắt đầu bằng tenants/ thì được tải” như authorization duy nhất**. Prefix check trong ví dụ chỉ là **defense-in-depth** sau khi đã có kiểm tra quyền dựa trên bản ghi từ DB và identity đáng tin.

## 15. Kịch bản kiểm thử có thể tự triển khai

Không cần tạo nhiều tài khoản production. Có thể mock `StoredFileRepository` và `OSS` để kiểm thử logic, sau đó làm bài integration trên bucket private riêng.

| Test | Input/tình huống | Kết quả kỳ vọng |
|---|---|---|
| A | Không có token hoặc token sai | HTTP 401; không truy cập repository/signer |
| B | FileId không tồn tại | HTTP 404; không ký |
| C | FileId thuộc tenant khác | HTTP 404; không ký, không lộ metadata |
| D | File thuộc tenant đúng nhưng owner khác | HTTP 404; không ký |
| E | File chưa READY/quarantine | HTTP 409; không ký |
| F | Metadata có object key sai prefix | Lỗi dữ liệu nội bộ; không ký key không hợp lệ |
| G | Owner, tenant, file READY hợp lệ | HTTP 200; GET URL có TTL 300 giây |
| H | Thử nối query vào URL sau ký | GET bị OSS từ chối chữ ký nếu thay đổi trường được ký |
| I | URL dùng sau khi hết hạn | OSS từ chối, client xin URL mới sau kiểm tra quyền |
| J | Browser fetch cross-origin | Thành công khi OSS CORS được cấu hình chính xác |
| K | Backend ký bằng STS hết hạn trước TTL | GET có thể bị OSS từ chối sớm; điều chỉnh thời hạn link/provider |
| L | Chia sẻ URL cho người không đăng nhập | Có thể dùng link khi chưa hết hạn nếu các điều kiện OSS vẫn cho phép; xác nhận đây là rủi ro cần kiểm soát |
| M | Tên file chứa CRLF/dấu nháy | Filename được sanitize; không chèn header |
| N | Ghi đè object cùng key | Xác minh thiết kế key bất biến hoặc versionId để tránh nội dung thay đổi |

### 15.1. Test bằng curl và trình duyệt

Gọi backend với tài khoản hợp lệ, lấy `url` rồi chạy:

~~~bash
# Khai báo biến signedUrl trong shell bằng URL đã nhận từ backend.
# Tránh copy full URL vào công cụ log dùng chung.
curl -L --fail --output downloaded.bin "$signedUrl"
~~~

Đây là ví dụ cho shell hỗ trợ biến `$signedUrl`, chẳng hạn Bash. Với PowerShell, truyền chuỗi URL đã lấy từ backend vào biến PowerShell rồi dùng `Invoke-WebRequest -Uri $signedUrl -OutFile downloaded.bin`.

Sau đó thử cùng `fileId` với một tài khoản tenant khác: API phải từ chối ở **backend** trước khi bất kỳ URL nào được cấp. Cũng nên thử lại URL đã hết hạn để phân biệt lỗi cấp link và lỗi tại OSS.

### 15.2. Test unit cho logic cấp link

Có thể dùng JUnit/Mockito để giả lập repository và SDK, xác minh:

1. `verifyNoInteractions(oss)` khi file không tồn tại, sai tenant/owner hoặc chưa READY.
2. Với file hợp lệ, `ArgumentCaptor<GeneratePresignedUrlRequest>` để kiểm tra bucket/key, GET, expiration và response headers được đặt trước khi ký.
3. TTL nằm trong ngưỡng cho phép, không kéo dài ngoài chính sách.
4. Controller đặt `Cache-Control: no-store` và không xuất metadata nhạy cảm.
5. Test integration thật bằng credential chỉ có `oss:GetObject` trên bucket thử nghiệm, không dùng tài khoản quản trị.

Khi dùng Mockito với `OSS.generatePresignedUrl`, method có thể được mock trả `URL` giả; test unit không kiểm chứng chữ ký cryptographic. Kiểm chứng chữ ký phải làm bằng integration test với OSS hoặc test thực tế có kiểm soát.

## 16. Bài thực hành: cổng tải hóa đơn riêng theo tenant

**Bối cảnh:** một ứng dụng Java quản lý hóa đơn cho nhiều cửa hàng; PDF được tạo bởi batch job, upload lên bucket private và ghi metadata `tenantId`/`ownerId` vào database. Chủ cửa hàng chỉ được tải hóa đơn của cửa hàng mình.

Yêu cầu triển khai:

1. Tạo bảng metadata `files` (ID, tenant, owner, object key, tên hiển thị, trạng thái).
2. Xây API `GET /api/files/{id}/download-link` có xác thực JWT; trả 404 khi khác tenant/khác owner, 409 nếu chưa READY.
3. Dùng OSS Java SDK cấu hình Signature V4 và chỉ cấp signed `GET` URL TTL 5 phút.
4. Frontend mở link trực tiếp, không gửi bearer token của ứng dụng cho OSS; browser nhận file với `Content-Disposition: attachment`.
5. Thêm audit sự kiện phát link, rate limit theo người dùng và metrics lỗi 401/403/404/409/5xx.
6. Thử hai tenant, một file bị khóa, một file bị xóa, một URL hết hạn và một link bị chia sẻ.
7. Trình bày lựa chọn giữa signed URL và streaming proxy nếu doanh nghiệp yêu cầu thu hồi link ngay sau khi người dùng mất quyền.

**Tiêu chí hoàn thành:** không có cross-tenant data leak, bucket vẫn private, không hardcode credential, link chỉ có quyền GET và TTL đúng, kiểm soát được log/audit, xử lý rõ ràng lỗi backend và OSS.

## 17. Câu hỏi tự kiểm tra

1. Vì sao URL ký được cấp thành công không chứng minh rằng object tồn tại?
2. Backend cần kiểm tra những điều gì trước khi ký link cho một `fileId` do client gửi?
3. Một URL ký 5 phút có thể được mở bao nhiêu lần trong 5 phút? Vì sao?
4. Khi người dùng bị thu hồi quyền trong DB nhưng đã nhận URL 4 phút trước, URL đó còn hoạt động hay không?
5. Tại sao không được tự nối `response-content-disposition` vào URL sau khi SDK đã ký?
6. Khi nào browser cần OSS CORS, và khi nào chỉ cần điều hướng trực tiếp?
7. STS hết hạn sau 2 phút nhưng URL khai báo `x-oss-expires=600`: có thể giả định URL dùng đủ 10 phút không?
8. Sự khác biệt giữa OSS SDK Java V1, OSS SDK Java V2 và Alibaba Cloud OpenAPI SDK V2.0 là gì?
9. Vì sao một key không thay đổi theo version có thể gây tải nhầm nội dung sau khi file bị ghi đè?
10. Có những tín hiệu nào giúp phân biệt lỗi quyền, signature, timeout và object không tồn tại?

## 18. Nguồn tham khảo chính thức

- [Alibaba Cloud OSS — Download an object using a presigned URL (Java SDK V1)](https://www.alibabacloud.com/help/en/oss/developer-reference/download-using-a-presigned-url) — ví dụ Java tạo URL, cấu hình chữ ký V4, GET, versionId, custom domain, Content-Disposition và lưu ý quyền `oss:GetObject`.
- [Alibaba Cloud OSS — Recommended V4 signatures in presigned URLs](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — nguyên lý signed URL và OSS Signature V4.
- [Alibaba Cloud OSS — Using presigned URLs to download or preview files](https://www.alibabacloud.com/help/en/oss/user-guide/how-to-obtain-the-url-of-a-single-object-or-the-urls-of-multiple-objects) — cơ chế tạo link có thời hạn và tham số V4.
- [Alibaba Cloud OSS — Force download with Content-Disposition](https://www.alibabacloud.com/help/en/oss/how-to-make-sure-that-an-oss-object-is-downloaded-when-it-is-accessed-by-using-a-custom-domain-name) — cách yêu cầu download bằng response override.
- [Alibaba Cloud OSS — Get started with OSS SDK for Java 2.0](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — thư viện OSS Java V2 và mô hình client mới.
- [Alibaba Cloud OSS SDK Java V2 — repository chính thức](https://github.com/aliyun/alibabacloud-oss-java-sdk-v2) — API và ví dụ cho phiên bản mới; tránh trộn import với SDK V1.
- [Alibaba Cloud OSS SDK Java V1 — repository chính thức](https://github.com/aliyun/aliyun-oss-java-sdk) — thư viện `com.aliyun.oss:aliyun-sdk-oss`.

**Điểm cần nhớ:** backend **kiểm tra quyền trên file thật**, OSS SDK **ký GET cho object đã xác định bằng TTL ngắn**, browser **tải trực tiếp từ OSS**, còn hệ thống phải xem URL ký như một quyền truy cập tạm thời có thể bị sao chép và dùng lại trong thời hạn của nó.
