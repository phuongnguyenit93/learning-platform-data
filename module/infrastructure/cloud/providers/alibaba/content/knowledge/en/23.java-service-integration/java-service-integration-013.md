# Xây dựng cấu hình mẫu không chứa AccessKey hoặc bí mật

## 1. Bài toán: mẫu cấu hình chạy được nhưng không làm lộ thông tin xác thực

Giả sử một ứng dụng **Java 17/Spring Boot 3** trong hệ thống bán lẻ chạy trên **Alibaba Cloud ACK hoặc ECS**, đọc dữ liệu từ **ApsaraDB RDS MySQL**, tải báo cáo lên **OSS**, gửi sự kiện qua **EventBridge** và lấy cấu hình vận hành từ **MSE Nacos**. Nhóm phát triển muốn mọi môi trường dùng chung một image và một bộ cấu hình mẫu trong Git.

Cách làm nguy hiểm là lưu khóa truy cập cloud, mật khẩu cơ sở dữ liệu, token webhook, chứng thư riêng tư hoặc chuỗi kết nối nhúng credentials ngay trong `application.yml`, Dockerfile hay Kubernetes Deployment. Chỉ cần repository bị lộ, file được đưa vào image, lịch sử CI xuất log hoặc một bản backup không được phân quyền, thông tin xác thực có thể bị sử dụng để đọc dữ liệu hoặc thay đổi tài nguyên.

**Cách làm đúng:** tách rõ **cấu hình không nhạy cảm** (Region, service name, bucket identifier, endpoint, timeout, pool size) với **bí mật runtime** (password, API token, private key) và **workload identity** (RAM role/OIDC). Code và repository chỉ chứa **giá trị an toàn để công khai trong nội bộ hoặc tham chiếu**, còn giá trị bí mật được cấp qua cơ chế đã phê duyệt. Không có credential nào được sao chép vào bài thực hành này.

Trong chương **Tích hợp dịch vụ trong Java** của module **CLOUD_PROVIDERS_ALIBABA**, việc này gắn trực tiếp với quản lý tài khoản, RAM, VPC, ACK/ECS, OSS, RDS, bảo mật, kiểm thử, giám sát và kiểm soát chi phí. Bài tập trung vào **tạo bộ cấu hình tham khảo có thể đưa vào Git mà không chứa AccessKey hoặc giá trị bí mật**, không tự động kích hoạt hay tạo tài nguyên production.

### Mục tiêu học tập

1. Phân loại **public/non-secret configuration**, **secret values**, **identity metadata** và **sensitive operational metadata**.
2. Thiết kế `application.yml`, profile `local/prod`, `@ConfigurationProperties` và các tệp ví dụ chỉ chứa defaults an toàn.
3. Chọn **RAM role/STS**, **ECS instance role** hoặc **ACK RRSA/OIDC** thay vì AccessKey dài hạn trong code.
4. Dùng `credentials-java`/default provider chain và hiểu rủi ro **thứ tự ưu tiên nguồn credentials**.
5. Giải thích **KMS Secrets Manager**, `Secrets Store CSI Driver`, `ack-secret-manager`, KMS Agent và mounted secrets của Spring Boot.
6. Tích hợp RDS, OSS, EventBridge, Nacos qua **references** không nhúng mật khẩu/khóa.
7. Không làm lộ secret qua Spring Actuator, exception, logs, HTTP headers, Docker layers, CI artifacts hoặc Kubernetes manifests.
8. Kiểm tra cấu hình bằng **validation + fail-closed startup**, local fake, secret scanning và negative tests.
9. Thiết kế rotation, revoke, incident response, audit trails và least privilege.
10. Lập lab, ma trận nghiệm thu, runbook triển khai và FinOps theo thực tế Alibaba Cloud.

**Phạm vi phiên bản:** các ví dụ hướng tới Spring Boot 3.x và Alibaba Cloud SDK Java V2.0, dựa trên hướng dẫn chính thức có hiệu lực tới **29/11/2026**. Ký hiệu `example.test`, `retail-*`, `REPLACE_*` và các tên tài nguyên trong bài chỉ là **tham chiếu giả định**, không phải tài khoản, khóa hoặc tài nguyên triển khai thật. Không đưa một giá trị bí mật thực sự vào mẫu cấu hình.

## 2. “Không chứa secret” khác “không cần xác thực”

Ứng dụng phải xác thực với cloud API và database; **secretless source/config** không có nghĩa hệ thống được quyền truy cập ẩn danh.

| Thành phần | Ví dụ | Có nên commit mẫu? | Ghi chú |
| --- | --- | --- | --- |
| Region | `ap-southeast-1` | Có | Không bí mật, nhưng vẫn theo data residency |
| OSS bucket name | `retail-reports-prod` | Tùy nội bộ | Không phải credential, có thể là thông tin hạ tầng cần hạn chế công bố |
| Event bus name | `retail-events` | Thường có | Chỉ là định danh, RAM vẫn kiểm quyền |
| ECS RAM role name | `retail-report-role` | Thường có | Không phải secret; trust/policy cần đúng |
| OIDC role ARN/provider ARN | Tham chiếu role/provider | Có điều kiện | Metadata nhận dạng, không chứa token |
| OIDC token **file path** | `/var/run/secrets/...` | Có | Chỉ path; không chứa token bytes |
| RDS hostname | `db.internal.example.test` | Nội bộ có kiểm soát | Không có username/password trong URL |
| Database username | Tên account đọc/ghi | Cân nhắc | Không nhất thiết là bí mật, nhưng không nên làm lộ thông tin nhạy cảm |
| Database password | Giá trị credential | **Không** | Lấy từ KMS/file mount/runtime |
| AccessKey ID/secret | Cặp credential RAM | **Không** | Không hardcode, kể cả ví dụ có định dạng giống khóa thật |
| STS session token | Credential ngắn hạn | **Không** | Ngắn hạn vẫn là bí mật |
| OAuth/JWT bearer token | Quyền truy cập API | **Không** | Không đưa vào YAML, curl history hoặc logs |
| TLS private key | Thành phần ký | **Không** | Certificate public khác private key |
| KMS secret name/ID | `retail-prod-rds` | Có điều kiện | Tham chiếu an toàn tương đối; IAM quyết định ai đọc |
| Timeout/pool size | `3s`, `12` | Có | Chính sách vận hành không nhạy cảm |

**AccessKey ID không được đối xử như mật khẩu theo mọi sản phẩm**, nhưng một cặp AccessKey và nhất là **secret value** đều không được đặt trong repository. Bài dùng nguyên tắc nghiêm ngặt hơn: **không nhúng bất kỳ giá trị AccessKey nào**, kể cả mẫu giả trông giống khóa thật.

### 2.1. Bốn ranh giới dữ liệu

~~~mermaid
flowchart LR
  GIT["Git: source + safe YAML + KMS references"] --> BUILD["CI builds one immutable image"]
  BUILD --> RUN["ACK/ECS: workload identity"]
  RUN --> STS["RAM/STS temporary credentials"]
  RUN --> KMS["KMS/CSI: runtime secrets"]
  STS --> OSS["OSS / EventBridge APIs"]
  KMS --> DB["RDS DB authentication"]
~~~

*Không có đường truyền “Git → giá trị bí mật thực tế”.* Repository chứa **mẫu cấu hình**, còn hệ thống cấp quyền/dẫn xuất identity tại runtime. Một người có quyền đọc Git không nhờ đó tự động có quyền xem KMS secret.

## 3. Nguyên tắc thiết kế bộ cấu hình an toàn

1. **One artifact, multiple environments:** cùng binary/container image được deploy qua dev/staging/prod, không build riêng với password baked-in.
2. **Separation of configuration and secrets:** thuộc tính vận hành trong YAML/Nacos; secret được cấp khi chạy.
3. **Identity-based access:** RAM role cho workload và STS tự làm mới thay AccessKey tĩnh.
4. **Least privilege:** role chỉ được gọi APIs/tài nguyên cần, KMS policy giới hạn secret name.
5. **Fail closed:** thiếu credential/secret bắt buộc phải fail startup hoặc từ chối tính năng; không âm thầm fallback sang production key khác.
6. **No logging of secrets:** tuyệt đối không log `Environment`, config properties, signed URL, security headers dạng raw.
7. **Explicit precedence:** kiểm thứ tự nguồn cấu hình/credential, không để biến môi trường cũ ghi đè role.
8. **Rotation-ready:** ứng dụng chịu được STS refresh và thay DB credential mà không cần sửa code trong Git.
9. **Contract tests:** local mode dùng fake/H2, prod integration test chạy sandbox có approval.
10. **Auditability:** lưu ai sửa references, role bindings, KMS policy và job deployment, không lưu giá trị mật khẩu.

### 3.1. Những vị trí thường rò rỉ dù `application.yml` sạch

| Bề mặt | Rủi ro |
| --- | --- |
| `.env`, `.env.prod` | Bị commit hoặc gửi trong ticket |
| Git history | Secret đã xóa ở HEAD vẫn còn trong commit cũ |
| Docker `ARG`/`ENV` | Có thể xuất hiện trong image metadata/layers/history |
| CI logs/artifacts | Commands `env`, `printenv`, build reports, debug traces |
| Kubernetes `Secret` manifest có `data` Base64 | **Base64 không phải mã hóa bảo mật** |
| `kubectl describe pod`, process environment | Có thể tiết lộ env vars/command arguments theo quyền |
| Spring `/actuator/env`, `/configprops` | Có thể lộ values nếu cấu hình show-values sai |
| Stack traces/SDK debug | In signed headers, request body, endpoint/path |
| RDS JDBC URL | Có thể chứa username/password nếu dùng cú pháp sai |
| OSS signed URL | Query string chứa bearer capability trong thời gian hiệu lực |
| Test fixtures/snapshots | Ghi vô tình payload hoặc credential thật |
| Nacos plaintext config | Có thể đọc/export bởi người có quyền configuration |

**Đừng đợi secret scanner bắt mọi trường hợp.** Một webhook URL chứa token trong query có thể không giống AccessKey và không trúng regex. Cần review trên cả **dữ liệu lẫn workflow**, không chỉ tên biến.

## 4. Bộ cấu hình đề xuất: chỉ giữ mẫu trong repository

~~~text
retail-report-service/
  src/main/java/
    com/example/retail/
      RetailApplication.java
      config/
        RetailCloudProperties.java
        AlibabaClientConfiguration.java
      adapter/
        OssReportStorageAdapter.java
        EventBridgePublisherAdapter.java
  src/main/resources/
    application.yml               # Safe defaults and references
    application-local.yml         # H2 + fake cloud adapters
    application-prod.yml          # Strict prod import/reference only
  deploy/
    deployment.yaml               # ServiceAccount/CSI references only
    secret-provider-class.yaml    # KMS secret ID reference, no secret value
  .gitignore                      # Local secret files and build artifacts
  README.md                       # Configuration contract, no credentials
~~~

Từ góc nhìn **STEP 4**, đây là **cây cấu trúc minh họa bên trong bài Markdown**, không phải những tệp được tạo trong workspace. Trong CI, repository chứa các template/reference hợp lệ nhưng không chứa giá trị credential.

### 4.1. Không bắt buộc mọi secret có một biến môi trường

Tùy security policy:

- **Cloud API:** dùng default provider chain **chỉ khi đã kiểm soát nguồn** hoặc explicit OIDC/ECS role provider.
- **RDS:** KMS Secrets Manager Client/Secrets JDBC client hoặc CSI-mounted file qua `configtree:`.
- **Nacos Config:** ưu tiên config không nhạy cảm; nếu cần secret phải bật MSE KMS encryption và phân quyền.
- **TLS private key:** KMS/secret volume có permissions và rotation, không đặt trong image.
- **External webhook tokens:** KMS/secret store với expiry/revoke, không gắn ở config cố định.

## 5. `application.yml`: mẫu chung không chứa khóa hoặc mật khẩu

~~~yaml
# src/main/resources/application.yml
spring:
  application:
    name: retail-report-service
  profiles:
    default: local

server:
  shutdown: graceful

retail:
  cloud:
    region: ${RETAIL_CLOUD_REGION:ap-southeast-1}
    oss:
      bucket: ${RETAIL_REPORT_BUCKET:retail-reports-local}
      prefix: reports/
    events:
      bus: ${RETAIL_EVENT_BUS:retail-events-local}
    client:
      connect-timeout: 2s
      read-timeout: 5s
      retry-max-attempts: 2
  reports:
    page-size: 500
    max-csv-bytes: 65536

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
  health:
    probes:
      enabled: true

logging:
  level:
    root: INFO
    com.example.retail: INFO
~~~

**Điểm cần chú ý:**

1. Mọi giá trị đều là **non-secret** hoặc tham chiếu không chứa value; không có AccessKey, password, client secret, `Authorization` header hoặc private key.
2. `spring.profiles.default: local` chỉ hợp lý khi **local profile không gọi production cloud**, không bao giờ được dùng để fallback silently khi production chưa set `SPRING_PROFILES_ACTIVE=prod`.
3. `RETAIL_REPORT_BUCKET` là **resource identifier**, không phải credential; vẫn có thể cần giữ kín trong tài liệu công khai.
4. `include: health,info,prometheus` chỉ là **mẫu**; Prometheus endpoint cần dependency/ingress network control và bảo vệ, không tự public internet.
5. `management.endpoint.env/configprops.show-values: never` giảm rủi ro nếu endpoints bị expose; tốt hơn là **không expose hai endpoint này**.
6. `retry-max-attempts` là **policy ứng dụng**; không mặc định rằng mọi Alibaba SDK đều dùng đúng key này. Adapter phải tự bind.

### 5.1. Vì sao tránh `${PASSWORD:changeme}` hoặc `${TOKEN:demo}`?

Spring property placeholders có thể định nghĩa default bằng dấu hai chấm. Với secret, một default như `changeme` có thể khiến production **khởi động với credential yếu hoặc sai** thay vì fail closed. Dùng **biến không có default** khi secret bắt buộc, hoặc bắt buộc mounted file tồn tại và validate ngay startup. Không chọn một chuỗi `dummy-secret` rồi quên xóa trong release.

### 5.2. Không nhét endpoint cloud vào code nghiệp vụ

Region, bucket, event bus, JDBC hostname và timeout chỉ nên xuất hiện trong **configuration/composition root**, không truyền ngẫu nhiên từ REST client đến `OSSClient` hoặc `EventBridgeClient`. Làm vậy tránh SSRF, truy cập sai Region và vô tình xuất dữ liệu sang nơi không được phép.

## 6. `application-local.yml`: học và kiểm thử không cần credential cloud

~~~yaml
# src/main/resources/application-local.yml
retail:
  adapters:
    cloud-mode: fake
  cloud:
    oss:
      bucket: retail-reports-local
    events:
      bus: retail-events-local

spring:
  datasource:
    url: jdbc:h2:mem:retail_local;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
  sql:
    init:
      mode: never
~~~

**Chỉ dùng H2/fake trong local/test**: database H2 là bộ nhớ tạm, không mô phỏng mọi semantics MySQL/RDS (transaction isolation, locking, SQL dialect). `cloud-mode: fake` là thuộc tính **do ứng dụng tự định nghĩa** để chọn adapter; không phải thuộc tính Spring Boot tự hiểu. Cần dependency H2 phù hợp và `@ConditionalOnProperty` tại configuration.

Một local profile tốt có **không** cả `ALIBABA_CLOUD_ACCESS_KEY_ID`, **không** `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, **không** cần RAM permissions, và các test phải chạy mà không chạm OSS/RDS production. Không dùng tài nguyên thật chỉ để chứng minh parser đọc được YAML.

## 7. `application-prod.yml`: production chỉ chứa reference

~~~yaml
# src/main/resources/application-prod.yml
spring:
  config:
    # Fail startup if required mount is missing.
    import: "configtree:/run/secrets/retail-report/"
  datasource:
    url: ${RETAIL_RDS_JDBC_URL}
    driver-class-name: com.mysql.cj.jdbc.Driver
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3s

retail:
  adapters:
    cloud-mode: alibaba
  cloud:
    region: ${RETAIL_CLOUD_REGION}
    oss:
      bucket: ${RETAIL_REPORT_BUCKET}
    events:
      bus: ${RETAIL_EVENT_BUS}
~~~

`configtree:/run/secrets/retail-report/` là đường dẫn **volume do nền tảng mount**, không chứa giá trị bí mật trong repository. Nếu thiếu directory, Spring Boot sẽ báo lỗi thay vì âm thầm chạy với credentials rỗng. File data được **platform/secret provider** cấp riêng, không viết trong bài hay Git.

### 7.1. Tên file bí mật và binding

~~~text
/run/secrets/retail-report/
  spring.datasource.username
  spring.datasource.password
~~~

Theo Spring Boot **configtree**, tên file trở thành tên property và **nội dung file** thành value runtime. Trong ví dụ trên chỉ mô tả **tên hai files**, hoàn toàn không hiển thị nội dung. Nhà vận hành phải provision nội dung qua KMS/CSI hoặc cơ chế được duyệt. **Tên file không bí mật**, còn giá trị bên trong là bí mật và phải được bảo vệ bởi filesystem permissions/RBAC/role.

### 7.2. Nếu mount không sẵn tại boot

Không nên đổi ngay thành `optional:configtree:` trong production vì có thể che việc cấp secret thất bại. Tùy yêu cầu, cấu hình startup dependency/sidecar readiness để mount sẵn trước Spring Boot start. Với ứng dụng phải duy trì hoạt động dù KMS tạm thời unavailable, thiết kế **cache theo TTL + last-known-good** rõ ràng; không tự bịa fallback từ local default.

### 7.3. Cảnh báo cấu hình profile

`spring.profiles.active` nên được **đặt từ deployment/platform** thay vì nhúng vào chính profile-specific file. Không cho production tự “fall back local” khi biến này bị quên. Admission policy/CI kiểm `SPRING_PROFILES_ACTIVE=prod` và `retail.adapters.cloud-mode=alibaba` trước rollout.

## 8. `@ConfigurationProperties`: ép cấu hình sai phải thất bại sớm

Không dùng hàng chục biểu thức `@Value("${...:default}")` rải rác vì khó phát hiện cấu hình thiếu và khó review. Spring Boot hỗ trợ **type-safe configuration binding** thông qua `@ConfigurationProperties`; kết hợp **Bean Validation** để kiểm Region, bucket, timeout và số retries.

~~~java
// file: config/RetailCloudProperties.java
package com.example.retail.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "retail.cloud")
public record RetailCloudProperties(
        @NotBlank String region,
        @Valid @NotNull Oss oss,
        @Valid @NotNull Events events,
        @Valid @NotNull Client client) {

    public record Oss(@NotBlank String bucket, @NotBlank String prefix) {}
    public record Events(@NotBlank String bus) {}

    public record Client(
            @NotNull Duration connectTimeout,
            @NotNull Duration readTimeout,
            @Min(1) @Max(5) int retryMaxAttempts) {}
}
~~~

~~~java
// file: RetailApplication.java
package com.example.retail;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class RetailApplication {
    public static void main(String[] args) {
        SpringApplication.run(RetailApplication.class, args);
    }
}
~~~

**Cần có dependency** `spring-boot-starter-validation` cho `jakarta.validation` trong Spring Boot 3. Ví dụ không có field AccessKey, token hoặc password trong record; các giá trị thật nhạy cảm vẫn do **separate secret-backed runtime binding** cung cấp. Dù properties hiện chỉ non-secret, không nên log `properties.toString()` của mọi cấu hình theo thói quen; khi team thêm field mới có thể trở thành lỗ hổng.

### 8.1. Validation của Spring không thay policy production

`@NotBlank` ngăn thiếu bucket, nhưng không chứng minh bucket nằm trong tài khoản/Region được duyệt. Kết hợp allowlist môi trường, RAM permissions và **admission/change policy**. Trong production, kiểm `retail.adapters.cloud-mode` phải là `alibaba`, không cho `fake` được sử dụng chỉ vì một developer chọn nhầm.

## 9. Nhận dạng ứng dụng bằng RAM role thay AccessKey tĩnh

Các nguồn xác thực của ứng dụng nên theo môi trường:

| Môi trường | Cách khuyến nghị | Tài nguyên cần cấp trước |
| --- | --- | --- |
| Laptop developer | Login/credential provider tạm thời theo chính sách nội bộ, hoặc toàn bộ fake | Sandbox isolation, không root key |
| ECS | **ECS instance RAM role** | Role trust ECS, access policy, role gắn vào instance |
| ACK | **RRSA / OIDC RAM role theo Kubernetes ServiceAccount** | OIDC provider, role trust đúng subject, add-on/injection |
| FC/SAE | Workload execution role/identity tương ứng | Service-specific role policy |
| CI/CD | Federation/short-lived STS | Pipeline trusted identity/role grants |
| Nhà cung cấp ngoài Alibaba | OIDC federation hoặc controlled STS | Trust policy, expiry, external ID/conditions khi cần |

**RAM role không chứa một AccessKey trong repository.** Tại runtime, workload nhận **STS credentials ngắn hạn** từ identity service và SDK ký cloud API requests. STS token vẫn là secret trong bộ nhớ/runtime; không in ra stdout hoặc chuyển qua HTTP response.

### 9.1. Vì sao STS không thay thế security review?

Một role quá rộng như `oss:*` trên tất cả buckets vẫn là lỗi thiết kế, dù token chỉ tồn tại một giờ. Cần giới hạn **action, resource, network/source conditions** theo product và trust policy. Tách role **read-only report** với role **write-report**, tách dev/prod, không dùng node-wide role cho mọi Pod.

## 10. Default credential provider chain của Alibaba Cloud Java SDK V2

Theo tài liệu **Manage credentials** cập nhật 21/06/2026, `credentials-java` có **default chain** tìm nguồn credential theo thứ tự. Dùng cùng Java code ở local/ECS/ACK được, nhưng phải hiểu **nguồn nào thắng**.

| Thứ tự điển hình | Nguồn được thử | Rủi ro |
| --- | --- | --- |
| 1 | JVM system properties với AccessKey/STS | Khóa cũ gắn trong `JAVA_TOOL_OPTIONS` có thể chiếm ưu tiên |
| 2 | Environment variables chứa AccessKey/STS | Env chung từ node/CI có thể che role |
| 3 | OIDC RAM role (`ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE`) | Sai trust/role ARN làm OIDC fail |
| 4 | Shared profile/configuration file (`~/.aliyun/config.json`) | Profile trên container image/host có thể gây identity nhầm |
| 5 | ECS instance RAM role qua IMDS | Node role rộng, không thích hợp thay RRSA trong multi-tenant ACK |
| 6 | Credentials URI | URI phải tin cậy, không lấy từ client input |

Chi tiết thứ tự có thể khác giữa SDK **V1, V2, asynchronous provider hoặc versions**; kiểm **đúng package và tài liệu version đã pin**. Khi chạy ACK RRSA, ba biến OIDC ở trên là **định danh và đường dẫn token**, không phải token bytes.

### 10.1. Java OpenAPI client khởi tạo không chứa khóa

~~~java
// Java SDK V2/OpenAPI style: core credential resolver, không có access key.
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

public final class AlibabaOpenApiClientConfig {
    public static Config configFor(String endpoint) throws Exception {
        if (endpoint == null || !endpoint.endsWith(".aliyuncs.com")) {
            throw new IllegalArgumentException("Endpoint is not approved");
        }
        Client identity = new Client();  // Default credential provider chain.
        return new Config()
                .setCredential(identity)
                .setEndpoint(endpoint);
    }
}
~~~

Đây là mẫu **generic Alibaba Cloud SDK V2** (ví dụ ECS OpenAPI), không phải Java OSS SDK V2 và cũng không phải code EventBridge data client cụ thể. Thực tế **không nên chỉ dùng `endsWith(".aliyuncs.com")` làm SSRF protection**: host tùy ý thuộc cloud vẫn có thể sai service/Region. Production hãy dùng **allowlist endpoint cố định trong deployment config** và TLS hostname verification.

### 10.2. Vì sao tạo credentials client một lần?

`new com.aliyun.credentials.Client()` có credential caching/refresh behavior theo provider; khuyến nghị **singleton** để tránh tạo nhiều credential requests khiến STS bị throttling và tăng độ trễ. Application không tạo credentials client cho mỗi HTTP request hoặc từng OSS object. Nếu SDK/framework có lifecycle resources, đóng khi ứng dụng dừng theo tài liệu.

### 10.3. Rủi ro override danh tính bởi khóa cũ

Vì default chain thường thử AccessKey ở system properties và environment **trước** OIDC role, một Pod có cả RRSA lẫn environment credentials tĩnh có thể **không sử dụng RRSA**. Một safeguard:

~~~java
// Production startup preflight; KHÔNG in ra các giá trị bị phát hiện.
private static void rejectStaticCloudKeysInProduction() {
    var env = System.getenv();
    boolean hasStaticCloudKey =
            env.containsKey("ALIBABA_CLOUD_ACCESS_KEY_ID")
            || env.containsKey("ALIBABA_CLOUD_ACCESS_KEY_SECRET");
    boolean hasSystemPropertyKey =
            System.getProperties().containsKey("alibabacloud.accessKeyId")
            || System.getProperties().containsKey("alibabacloud.accessKeySecret");
    if (hasStaticCloudKey || hasSystemPropertyKey) {
        throw new IllegalStateException(
                "Static cloud credential source forbidden in production");
    }
}
~~~

Đây là **policy check cho workload dùng RRSA/ECS role**, không phải quy tắc cho mọi khách hàng Alibaba Cloud. Cần chạy **trước khi tạo API clients** và dùng security policy để loại bỏ các nguồn static AK; code không nên cố log/khai thác các giá trị tìm thấy. Khi cần STS qua environment trong một integration đặc biệt, policy phải phân biệt STS tạm thời với AccessKey tĩnh và có kiểm soát thời hạn.

### 10.4. IMDSv2 cho ECS role

Với ECS instance role, Alibaba `credentials-java` hỗ trợ IMDSv2 và biến `ALIBABA_CLOUD_IMDSV1_DISABLED=true` để không fallback sang legacy IMDSv1 khi không cần. Không đặt lệnh đọc IMDS token ở application core; dùng provider đã hỗ trợ. ECS role vẫn yêu cầu bảo vệ metadata endpoint khỏi SSRF và tách quyền giữa workloads.

## 11. ACK RRSA: quyền Cloud API theo từng Pod

**RAM Roles for Service Accounts (RRSA)** cho phép Kubernetes workload dùng **OIDC ServiceAccount token** để assume RAM role thông qua **STS AssumeRoleWithOIDC**, thay vì thừa hưởng ECS node role. Tài liệu ACK cập nhật 13/10/2026 nhấn mạnh rằng Pod-level permission isolation giúp giảm rủi ro các Pod cùng node sử dụng chung quyền.

~~~mermaid
sequenceDiagram
  participant P as Spring Boot Pod
  participant SA as K8s ServiceAccount / OIDC token
  participant STS as Alibaba STS
  participant API as OSS / EventBridge OpenAPI
  P->>SA: Read projected token FILE path
  P->>STS: AssumeRoleWithOIDC(roleArn, token)
  STS-->>P: Temporary credentials
  P->>API: Signed API request
  API-->>P: Response / requestId
~~~

**Các giá trị quan trọng:**

- `ALIBABA_CLOUD_ROLE_ARN`: tham chiếu RAM role đã được trust policy cho phép.
- `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`: tham chiếu identity provider của cluster.
- `ALIBABA_CLOUD_OIDC_TOKEN_FILE`: **đường dẫn** tới token file được mount, không phải token nội dung.
- `serviceAccountName` của Pod: ràng buộc Pod với workload identity.
- IAM resource policies: chỉ cho phép OSS prefixes, EventBridge bus hoặc KMS secrets cần thiết.

Không copy token file vào Git, Docker image hay CI artifacts. Khi role/OIDC trust policy bị sai, **fail with explicit identity error**, không tự fallback sang node role có quyền rộng.

### 11.1. Quy trình platform chuẩn bị RRSA

1. Bật RRSA/OIDC trên cluster ACK theo loại cluster hỗ trợ.
2. Tạo **RAM role** và trust policy giới hạn đúng OIDC issuer, namespace và ServiceAccount subject.
3. Gắn **least-privilege access policy** cho OSS/KMS/EventBridge operations.
4. Tạo Kubernetes ServiceAccount riêng cho `retail-report-service`.
5. Dùng tính năng `ack-pod-identity-webhook` hoặc phương pháp mount/token projection được nền tảng hỗ trợ để inject role references/token **không kèm AccessKey**.
6. Deploy Pod với `serviceAccountName` tương ứng, verify signed request trên sandbox.
7. Ghi nhận ActionTrail/audit event về assume role và API access theo mức service hỗ trợ.

**Không tự viết service-account annotation key từ trí nhớ:** cấu hình injector, Kubernetes/ACK type và version có khác biệt. Hãy sử dụng manifest do platform tạo theo tài liệu ACK đang triển khai rồi **kiểm biến OIDC và token path tồn tại**, không in token ra terminal.

### 11.2. RRSA không cấp quyền MySQL database

RRSA cấp quyền **Alibaba Cloud APIs**, không tự đăng nhập RDS MySQL bằng `jdbc:mysql://...` khi database dùng password authentication. RDS credential vẫn cần **KMS Secrets Manager/Secrets JDBC client/volume mount** hoặc cơ chế DB authentication được hỗ trợ. Phân biệt **cloud control-plane identity** và **database data-plane authentication**.

## 12. ECS instance RAM role và deployment ngoài Kubernetes

Với Java process chạy trực tiếp trên ECS:

1. Tạo RAM role tin cậy ECS, scoped OSS/KMS/EventBridge.
2. Gắn role vào **ECS instance** được phép; xác nhận metadata service được bật an toàn.
3. Không provision AccessKey vào `application-prod.yml` hoặc systemd unit.
4. Java SDK default provider (hoặc explicit ECS role provider) lấy STS từ instance metadata.
5. Bảo vệ process/IMDS khỏi SSRF; nếu nhiều ứng dụng cùng ECS mà cần quyền khác nhau, cân nhắc container/workload isolation thay vì cấp node role quá rộng.
6. Kiểm credential refresh sau thời hạn STS; một test 2 phút chưa chứng minh worker dài hạn chạy an toàn.

Ví dụ **systemd EnvironmentFile** nếu bắt buộc chứa cấu hình non-secret chỉ nên giữ Region/endpoint/feature flags, không có AccessKey hay DB password. Secret cho process nên được lấy từ KMS và cấp thông qua filesystem/agent có quyền tối thiểu, không truyền trong process arguments.

## 13. Phân biệt OSS Java SDK V2 với Alibaba OpenAPI SDK V2

Một ứng dụng Java có thể dùng nhiều SDK mang chữ “V2”:

| Thành phần | Maven/namespace tiêu biểu | Cách lấy credential |
| --- | --- | --- |
| Generic Alibaba Cloud **OpenAPI SDK V2** | `com.aliyun.credentials.Client`, `com.aliyun.teaopenapi.models.Config` | `new Client()` + default chain/role |
| **OSS SDK for Java 2.0** | `com.aliyun:alibabacloud-oss-v2`, `com.aliyun.sdk.service.oss2.OSSClient` | `CredentialsProvider` của OSS SDK V2 |
| OSS SDK for Java 1.x | `com.aliyun.oss.OSS` / `OSSClientBuilder` | API và exception classes khác |
| RDS MySQL access | MySQL JDBC/Hikari/`JdbcTemplate` | Database account, không phải OSS SDK credential |
| MSE Nacos Config | Spring Cloud Alibaba/Nacos client | Nacos permissions; KMS encryption cần client support |

**OSS SDK V2 không dùng trực tiếp `tea-openapi.Config`** làm đối tượng cấu hình. Nếu OSS SDK V2 client cần role-based credentials, xem **CredentialsProviderSupplier + credentials-java bridge** theo đúng version đang pin; không mặc định environment provider tự hỗ trợ RRSA. Không nhúng AccessKey values vào builder dù SDK docs có ví dụ cho local development.

### 13.1. Code composition root cho OpenAPI

~~~java
// Pseudocode bean configuration cho generated service SDK.
@Configuration
class CloudApiConfig {
    @Bean
    com.aliyun.credentials.Client cloudCredentialResolver() throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    com.aliyun.teaopenapi.models.Config ecsApiConfig(
            com.aliyun.credentials.Client identity) {
        return new com.aliyun.teaopenapi.models.Config()
                .setCredential(identity)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
    }
}
~~~

Đây chỉ là **composition-root fragment**, cần Spring imports và dependency versions đã pin. Không tạo một ECS API client trong nghiệp vụ báo cáo nếu không thật sự cần ECS APIs; endpoint chỉ minh họa cho generated **ECS service client**. Production để platform chọn đúng endpoint/Region và kiểm DNS/TLS.

## 14. KMS Secrets Manager: giữ bí mật ngoài repository

**Alibaba Cloud Key Management Service (KMS) Secrets Manager** lưu secret theo Region, version, policies và encryption keys. Dịch vụ có `GetSecretValue`, audit controls và rotation tùy loại secret. Tài liệu 2026 còn giới thiệu **Secrets Manager Client SDK 2.0**, **Secrets JDBC client** cho database, **KMS Agent** và CSI.

~~~mermaid
flowchart TD
  GIT["Git: safe configuration + secret IDs"] --> DEPLOY["Deployment config only"]
  DEPLOY --> CSI["CSI / KMS Agent / Secrets Manager Client"]
  ROLE["ACK RRSA / ECS RAM Role"] --> CSI
  CSI --> KMS["KMS: encrypted secret versions"]
  CSI --> APP["Spring runtime: short-lived sensitive value"]
  APP --> DB["RDS authentication"]
~~~

| Phần cấu hình | Có thể giữ trong Git? | Lý do |
| --- | --- | --- |
| Secret name/ID | Có điều kiện | Tham chiếu, không chứa secret value |
| KMS endpoint/Region | Có | Định tuyến, không phải mật khẩu |
| KMS key ID | Có điều kiện | Không phải key material |
| Secret version reference | Có khi cần | Hỗ trợ deployment/recovery |
| RAM role ARN | Có điều kiện | Identity metadata, trust policy vẫn kiểm |
| Actual password/token/private key | **Không** | KMS/runtime only |

**Tên KMS secret không nên chứa PII**, và repository vẫn cần phân quyền vì metadata kiến trúc có thể nhạy cảm. Workload được grant quyền **GetSecretValue đúng secret IDs**, không dùng `AliyunKMSFullAccess` khi chỉ cần đọc một password.

### 14.1. Secrets Manager Client SDK V2

Tài liệu **Secrets Manager Client** năm 2026 có dependency `com.aliyun:alibabacloud-secretsmanager-client-v2` và hỗ trợ OIDC/ECS RAM role cùng default credential chain. SDK có khả năng cache/retry; pin version theo client release notes. Không giả định SDK V2 hỗ trợ mọi authentication mode của SDK V1 (ví dụ ClientKey); kiểm bảng compatibility.

### 14.2. Không phải app nào cũng cần KMS SDK

Nếu nền tảng mount secret vào **file** được bảo vệ, Java application có thể dùng Spring `configtree` mà không cần gọi KMS. Nếu DB credential rotate trong lúc app chạy, cần **Secrets JDBC client/dynamic refresh strategy** và quản lý connection pool, không chỉ đọc file lúc startup.

## 15. Chọn cách cấp secrets cho ACK Pod

| Cơ chế | Secret có mặt ở đâu | Lợi ích | Giới hạn |
| --- | --- | --- | --- |
| **CSI Secrets Store** mount KMS trực tiếp | File trong Pod | Không commit values, có thể tránh K8s Secret object | File refresh không tự refresh Spring beans |
| `ack-secret-manager` / ExternalSecrets | Kubernetes Secret sync từ KMS | Tương thích ứng dụng dùng K8s Secrets | Bản sao values vẫn ở K8s API/etcd |
| **KMS Agent** sidecar | Local HTTP + memory cache | Không cần SDK KMS trong business code | Cần sidecar/token file/lifecycle |
| **Secrets Manager Client** | Java memory/cache | Rotation-aware API/cache | Có SDK integration và RAM perms |
| K8s Secret manually managed | Kubernetes API/volume | Dễ tương thích | Base64 không mã hóa, rotate thủ công |
| Environment variables từ Secret | Process environment | Dễ dùng | Có thể lộ qua diagnostics, không tự refresh |
| Secret trong `application.yml` | Git/image/logs | Không có ưu điểm an toàn | **Tuyệt đối tránh** |

CSI-mounted files phù hợp **Spring Boot configtree** cho nhiều ứng dụng, nhưng cần quyết định rõ **startup, refresh, rotation và revoke**. Dùng file volume không có nghĩa sẽ có zero risk: process/container đọc được file vẫn có thể bị khai thác.

## 16. `SecretProviderClass`: manifest chỉ chứa KMS references

Tài liệu ACK **csi-secrets-store-provider-alibabacloud** cập nhật 21/09/2026 hỗ trợ `provider: alibabacloud`, `objectType: kms` và `objectAlias`. Dưới đây là **mẫu chỉ tham chiếu hai generic KMS secrets** tạo file khớp Spring `configtree`:

~~~yaml
# deploy/secret-provider-class.yaml — reference only
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: retail-report-kms
  namespace: retail-prod
spec:
  provider: alibabacloud
  parameters:
    objects: |
      - objectName: "retail-prod-rds-user"
        objectType: "kms"
        objectAlias: "spring.datasource.username"
      - objectName: "retail-prod-rds-password"
        objectType: "kms"
        objectAlias: "spring.datasource.password"
~~~

**Mẫu không có bất kỳ secret value nào.** Nó chỉ định tên KMS entries và file alias. Điều kiện để hoạt động:

1. Cài **Secrets Store CSI Driver** và Alibaba Cloud provider tương thích cluster.
2. Provider có RAM role (ưu tiên RRSA) được quyền đọc đúng KMS secret IDs.
3. Hai generic secrets thực sự tồn tại trong KMS đúng Region và mỗi secret chứa đúng một giá trị.
4. File aliases được mount đúng dưới `/run/secrets/retail-report/`; chỉ kiểm **tên file**, không in nội dung ra terminal.
5. Spring đọc được `spring.datasource.username`/`spring.datasource.password` từ file names.
6. Kiểm permissions, rotation sync và sự thay đổi credentials trong connection pool.

### 16.1. KMS-managed RDS secret có thể là JSON

Một **KMS-managed RDS secret** có thể chứa JSON với `AccountName` và `AccountPassword`. **Không** trỏ `objectAlias: spring.datasource.password` vào secret dạng JSON rồi coi file đó chính là raw password. Với RDS managed secrets, dùng **Secrets JDBC client** hoặc parser bảo mật theo schema; không log toàn bộ JSON. Hai generic secrets trên chỉ phù hợp khi values đã là **username/password riêng biệt** và rotation được phối hợp với database.

### 16.2. Base64 không bảo mật Kubernetes Secret

Kubernetes Secret `data` dùng Base64 encoding, **không phải encryption**. Không đưa literal `data` đã encode vào Git dù file có tên `secret.yaml`. Nếu phải sync KMS thành Kubernetes Secret runtime, bật etcd encryption, RBAC, network controls và audit. Nếu dùng CSI trực tiếp và **không sync** sang K8s Secret, có thể tránh bản sao plaintext này trong etcd.

## 17. ACK Deployment YAML chứa references, không chứa values bí mật

~~~yaml
# deploy/deployment.yaml — SAMPLE ONLY, thay image/endpoint trước khi apply.
# Platform phải tạo namespace, ServiceAccount, CSI provider và KMS secrets.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: retail-report-service
  namespace: retail-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: retail-report-service
  template:
    metadata:
      labels:
        app: retail-report-service
    spec:
      serviceAccountName: retail-report-workload
      containers:
        - name: report-service
          image: registry.example.test/retail-report-service:1.0.0
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: RETAIL_CLOUD_REGION
              value: ap-southeast-1
            - name: RETAIL_REPORT_BUCKET
              value: retail-reports-prod
            - name: RETAIL_EVENT_BUS
              value: retail-events
            - name: RETAIL_RDS_JDBC_URL
              value: "jdbc:mysql://db.internal.example.test:3306/retail"
          volumeMounts:
            - name: runtime-secrets
              mountPath: /run/secrets/retail-report
              readOnly: true
            - name: writable-tmp
              mountPath: /tmp
          resources:
            requests:
              cpu: 200m
              memory: 512Mi
            limits:
              memory: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: runtime-secrets
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: retail-report-kms
        - name: writable-tmp
          emptyDir:
            medium: Memory
            sizeLimit: 128Mi
~~~

**Không có AccessKey, password, JWT hoặc token thật** trong manifest. `registry.example.test` và `db.internal.example.test` là **reserved example domains**, không dùng được cho production. CPU/memory và kết nối JDBC chỉ là thông số giả định, cần load test/Region thực tế. Bổ sung `runAsNonRoot`, seccomp, image digest pinning, NetworkPolicy, PodDisruptionBudget và resource quotas theo chính sách nền tảng.

### 17.1. Vì sao `serviceAccountName` không hiển thị OIDC token?

RRSA integration/webhook của ACK và Kubernetes TokenRequest/projection cấp token **khi Pod chạy**. Trong Git chỉ cần tên ServiceAccount/role metadata, không chép OIDC token bytes. Nếu Pod không nhận đúng RRSA binding, **fail production startup** và sửa role/trust/injector, không fallback sang ECS node role rộng.

### 17.2. `readOnly` có đủ để bảo vệ mounted secrets?

`readOnly: true` ngăn ghi từ container, **không bảo vệ secret khỏi process có quyền đọc**. Thiết lập ownership/file mode, tránh mount cùng volume sang container không cần, hạn chế debug/exec permissions, tách ServiceAccounts giữa ứng dụng và tránh chạy Pod dưới root chỉ để đọc files.

### 17.3. Driver cập nhật file không có nghĩa JDBC dùng password mới

CSI có thể làm mới file sau rotation; **Spring Boot configtree thường được bind tại startup**, còn Hikari pool giữ credentials đã khởi tạo. Phải có **rolling restart hoặc dynamic credential refresh** phù hợp, kiểm active/new connections và giới hạn downtime. Khi sync secrets vào K8s Secret rồi inject qua env vars, biến môi trường của process đang chạy **không tự thay đổi**.

### 17.4. Mẫu không tự cài CSI driver hoặc RRSA

Deployment chỉ **tham chiếu** `retail-report-kms`, `retail-report-workload`. Nếu add-on chưa được cài hoặc secret chưa có, Pod có thể ở trạng thái `ContainerCreating`/volume mount failure, hoặc Spring startup fail. Điều đó đúng với nguyên tắc **fail closed**. Không tự mở một `Secret` hardcoded trong manifest chỉ để ép Pod lên Running.

## 18. KMS Agent và Secrets Manager Client cho bí mật cần refresh

### 18.1. KMS Agent sidecar

Theo tài liệu 09/2026, **KMS Agent** là local HTTP proxy/cache lấy secrets từ KMS qua TLS, có thể dùng **RRSA** trên ACK. Agent thường listen loopback và xác thực app bằng **token file runtime**, giúp business code không phải gọi trực tiếp SDK KMS. Nhưng vẫn cần bảo vệ token file, giới hạn sidecar permissions, kiểm lifecycle và tránh ghi secret values trong access log.

### 18.2. Secrets Manager Client SDK

Khi Java application phải đọc secret theo version hoặc refresh không restart, dùng **Secrets Manager Client V2** với RAM role identity, cache TTL, rotation policy và retry; client thuộc infrastructure/configuration root, không đưa `GetSecretValue` vào domain service. Lựa chọn `last-known-good` phải có hạn/approval, vì cache một credential bị revoke quá lâu có thể làm tăng rủi ro.

### 18.3. Không gọi KMS theo mỗi HTTP request

Nếu API xử lý 1.000 requests/s, mỗi request lại gọi KMS `GetSecretValue`, hệ thống có thể gặp quota, phí và latency tăng cao. Caching/automatic refresh và **singleton credential/secret client** là điểm khởi đầu tốt, nhưng phải kiểm mục tiêu revoke nhanh và bảo vệ dữ liệu trong memory. Không cache secret vô hạn.

## 19. RDS MySQL và mật khẩu được xoay vòng

RDS data-plane credentials **khác** RAM credentials dành cho OSS/STS APIs. Một JDBC client dùng password authentication vẫn cần password tại runtime; source/config templates không có secret value nhưng **RDS vẫn bắt buộc xác thực**.

### 19.1. Các mô hình KMS RDS secret rotation

| Mô hình | Hành vi | Tác động |
| --- | --- | --- |
| **Single-account managed** | KMS thay password một DB account | Có thể có khoảng chuyển tiếp khi old credential invalid |
| **Dual-account managed** | Luân phiên hai DB accounts | Tốt hơn cho HA nếu driver/app dùng đúng rotation semantics |
| Generic secret text | KMS giữ password value | Cần runbook đồng bộ đổi password với RDS |

**Không suy KMS generic secret value đổi nghĩa là RDS account password cũng đã đổi.** Tài liệu KMS có **Secrets JDBC client** hỗ trợ database authentication/rotation với schema account/password tương ứng; đánh giá compatibility với JDBC driver và connection pool trước production.

### 19.2. Test rotation ở runtime

1. Kết nối RDS sandbox bằng credential được KMS quản lý.
2. Chạy traffic đọc/ghi giả với connection pool có giới hạn.
3. Rotate secret theo **sandbox runbook**.
4. Quan sát active/new DB connections, lỗi authentication, pool wait và latency.
5. Kiểm credential refresh/rolling restart policy.
6. Không dump DB password hoặc KMS GetSecretValue vào logs để “xác nhận”.
7. Chỉ mở production change sau khi chứng minh RTO/error budget đạt.

### 19.3. Không đặt password trong JDBC URL

JDBC URL nên chỉ chứa hostname, port, database, TLS/driver options đã duyệt. Tránh cú pháp URL chứa `user:password`, command-line argument hoặc query parameters chứa secret; chúng có thể bị log bởi process inspector và exception handlers. Tách credential vào DataSource runtime secret binding.

## 20. MSE Nacos Config: tránh lưu mật khẩu plaintext

MSE Nacos quản lý **configuration data**, release history, namespaces, groups, canary và sync giữa môi trường. Nhưng tài liệu **MSE Configuration encryption** cập nhật 01/09/2026 nói rõ config Nacos **mặc định được lưu plaintext** nếu không bật encryption. Vì vậy không đưa database password, AccessKey, webhook token vào Nacos YAML thông thường.

### 20.1. Nacos configuration chỉ có non-secret values

~~~yaml
# Nacos Data ID: retail-report-common.yaml
# Group: RETAIL_SERVICE; Namespace: project-dev
retail:
  reports:
    page-size: 500
    export-enabled: true
    expected-completion-hour: 7
  cloud:
    client:
      retry-max-attempts: 2
      connect-timeout: 2s
~~~

Đây là những tham số vận hành, không có password/token/private key. **Nacos namespace/group/Data ID chỉ là metadata**, không chứng minh quyền; cần Nacos authentication/TLS/least privilege.

### 20.2. Spring Cloud Alibaba Nacos import

~~~yaml
# Alternative fragment cho application-prod.yml khi có Nacos Config starter.
spring:
  config:
    import:
      - "configtree:/run/secrets/retail-report/"
      - "nacos:retail-report-common.yaml?group=RETAIL_SERVICE&refreshEnabled=true"
  cloud:
    nacos:
      config:
        server-addr: ${MSE_NACOS_SERVER}
        namespace: ${MSE_NACOS_NAMESPACE}
~~~

**Không ghép trùng `spring.config.import` của mục 7**: đây là một alternative để thêm Nacos. Chỉ dùng khi **Spring Boot/Spring Cloud Alibaba/Nacos Config starter versions** tương thích. `refreshEnabled=true` không có nghĩa Hikari credentials, SDK clients và mọi `@ConfigurationProperties` tự động refresh theo cùng một chính sách.

### 20.3. Khi cần encrypted Nacos configuration

MSE có **KMS-backed encryption**, cần đúng MSE Nacos edition/client/plugin version và KMS instance/key:

1. Tạo KMS key/policy, gắn vào MSE Nacos instance theo hướng dẫn.
2. Bật **Data Encryption** khi tạo config, dùng `cipher-` Data ID như docs.
3. Sử dụng đúng client extension version để giải mã bằng runtime role được phép.
4. Bật TLS, namespaces, audit và review change history.
5. Test cache/refresh/revoke và hiểu **plaintext có thể vẫn tồn tại trong JVM memory**.

**Nacos encrypted config không tự động tương đương RDS secret rotation**. Với DB password có lifecycle riêng, ưu tiên KMS managed secret/Secrets JDBC client; Nacos giữ feature flags, endpoints, timeouts hoặc secret references.

### 20.4. Config sync giữa môi trường có rủi ro

MSE cho phép sync configs giữa namespaces/Regions. Sync dev config sang prod có thể chuyển sai **bucket, endpoint, retention rule hoặc permissions**. Áp diff/change approval, canary, environment guard và quyền hạn chế cho Nacos operators.

## 21. OSS, EventBridge, FC: chỉ cấu hình endpoint và identity reference

| Dịch vụ | Có thể commit (nội bộ) | Runtime identity | Không được commit |
| --- | --- | --- | --- |
| OSS | Region, bucket, prefix, timeouts | RRSA/ECS role → STS | AccessKey, signed URL |
| EventBridge | Region, event bus name, schema version | RAM role/STS | Event publisher long-lived token |
| Function Compute | Region, function/alias, invoke timeout | Workload invoke role | Invocation secret/token |
| RDS | JDBC hostname, database, pool size | KMS DB secret/Secrets JDBC client | Password |
| MSE Nacos | Address, namespace/group/Data ID | Nacos identity/KMS support | Plaintext password |
| SLS | Project/Logstore, retention | RAM role/agent identity | Sensitive ingestion token |

### 21.1. Adapter config khác credential material

Adapter lấy Region/bucket/timeout từ `RetailCloudProperties` và lấy **credential resolver/client** từ Spring bean. Domain/use case không bao giờ nhận AccessKey dưới dạng method parameter hoặc giữ credential trong DTO.

### 21.2. Generic OpenAPI Java V2 client

~~~java
com.aliyun.credentials.Client identity =
        new com.aliyun.credentials.Client();
com.aliyun.teaopenapi.models.Config clientConfig =
        new com.aliyun.teaopenapi.models.Config()
                .setCredential(identity)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
~~~

Không có AccessKey value. `ecs.ap-southeast-1.aliyuncs.com` **chỉ là endpoint ECS minh họa**, không gán endpoint ECS cho EventBridge/OSS. Service-specific clients cần dependency/version đúng; OSS Java V2 có `CredentialsProvider` riêng.

### 21.3. Không truyền token trong URL

Tránh callback URL chứa token trong query: URL có thể lọt vào proxy logs, browser history hoặc traces. Nếu bên ngoài yêu cầu token, lấy từ secret store và dùng **Authorization header/HMAC** theo API contract, áp redaction và rotation.

## 22. Property precedence của Spring Boot có thể ghi đè config sạch

Spring Boot nhận properties từ YAML đóng gói, profile-specific YAML, external config, environment variables, JVM system properties và command-line args theo **property source order**. Nguồn ưu tiên cao có thể ghi đè safe default trong Git.

### 22.1. Mối nguy override

`retail.cloud.oss.bucket` dự kiến trỏ bucket production, nhưng `RETAIL_REPORT_BUCKET` sai trong Deployment làm app ghi sang bucket khác. Một `-Dspring.datasource.password=...` trong JVM arguments còn có thể override secret mount và lộ qua process list. Không chỉ kiểm YAML; rà **CI/CD variables, Pod env, Java options, Nacos config và launch scripts**.

### 22.2. Production preflight, fail closed

~~~text
assert active profile includes prod, excludes local/test
assert cloud adapter mode == alibaba
assert Region, bucket, eventBus match deployment allowlist
assert required configtree mount exists and has restricted permissions
assert RRSA variables/token path exist if ACK, or ECS role policy if ECS
assert unexpected static AccessKey sources are absent
assert unsafe Actuator show-values/debug is not enabled
then initialize SDK clients and mark application ready
~~~

**Pseudocode**, phải implement bằng configuration validation, bean initialization và platform admission checks. Không ép OIDC preflight lên ECS instance role. Nếu secret cần thiết thiếu, phải **fail startup** hoặc disable feature đúng policy.

### 22.3. `optional:` là quyết định có rủi ro

`optional:configtree:` che lỗi thiếu secret mount và có thể khiến API chạy nửa vời. Với RDS bắt buộc, **mandatory import** an toàn hơn. Với optional feature, dùng `optional:` **kèm health/readiness, feature flag và tests**; không đưa API chưa có quyền ra production.

## 23. Bảo vệ Spring Actuator và runtime diagnostics

Theo Spring Boot Actuator docs, `/actuator/env` và `/actuator/configprops` có thể chứa thông tin nhạy cảm. Các thuộc tính `show-values` có giá trị `never`, `when-authorized`, `always`; **không dùng `always` trong production**.

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
  health:
    show-details: when-authorized
~~~

Ngoài không expose `/env` và `/configprops`, còn cần:

- Giới hạn management interface/port bằng VPC, NetworkPolicy, ingress và Spring Security.
- Không public `/heapdump`, `/threaddump`, `/logfile`, `/httpexchanges` hay JMX không auth; dumps có thể chứa secret trong memory.
- Không in `System.getenv()`, toàn bộ Spring `Environment`, SDK configuration hoặc raw HTTP headers.
- Mask `Authorization`, `Cookie`, signed URLs, STS token và database connection properties.
- Hạn chế ai được `kubectl exec`, debug pod, tải crash dumps hoặc truy vấn SLS logs.

### 23.1. Actuator sanitization không che mọi bề mặt

Actuator masking không tự xóa values khỏi **heap, custom application logs, core dump, exception traces, CI artifacts hoặc process environment**. Một lỗi debug log `clientConfig.toString()` có thể tiết lộ nhiều hơn trang `/actuator/env` mặc định.

## 24. `.gitignore` và secret scanning

`.gitignore` chỉ hạn chế **untracked files**; không xóa secret đã commit ở Git history, image layers, PR descriptions hay build logs. Cần pre-commit, CI scanning và branch protection.

~~~gitignore
# .gitignore example; intentionally no secrets inside.
.env
.env.*
!.env.example
*.p12
*.pfx
*.pem
*.key
*.jks
*.keystore
local-secrets/
secrets/
target/
build/
*.hprof
heapdump*
~~~

Danh sách được cố tình đặt nghiêm ngặt: một số public PEM certificate hoặc testing fixtures hợp lệ có thể cần exception **đã review**, không cho exception chung cho mọi `*.pem`. File `.env.example` nếu được phép commit chỉ được chứa **tên biến và hướng dẫn**, không điền value thật hay value trông giống AccessKey.

### 24.1. Nhiều lớp kiểm tra

| Lớp | Cần kiểm | Giới hạn |
| --- | --- | --- |
| IDE/pre-commit | Secret patterns, private keys, entropy | Có false positive |
| CI repository scan | Changes và Git history phạm vi cần thiết | Không thấy secret trong runtime |
| Docker image scan | Image layers, Docker ENV/ARG/history | Không bảo vệ SLS logs |
| Kubernetes/Helm/IaC policy | Secret `data/stringData`, env literals, open endpoint | References có thể trỏ sai |
| Runtime verification | Actuator, logs, headers, mounts, STS role | Chỉ quan sát môi trường đã triển khai |
| Credential inventory | Orphan RAM AccessKeys, KMS secret owner, rotation | Cần account-level audit |

Gitleaks/TruffleHog là ví dụ công cụ; pin version, cấu hình false-positive allowlist có review và **không in full matched secret values vào CI logs**. Kết quả có thể chỉ ghi file/line, detector, masked fingerprint và owner.

### 24.2. Khi secret đã lộ trong Git

1. **Revoke/rotate credential ngay** tại provider; không chờ PR được merge.
2. Xác định blast radius, audit CloudTrail/ActionTrail/SLS theo dữ liệu sẵn có.
3. Scan các fork/PR artifacts/cache/images và hệ thống dùng cùng credential.
4. Cập nhật role/secret references, deploy credential mới an toàn.
5. Rewrite Git history nếu cần theo quy trình tổ chức, nhưng **không coi rewrite là thay thế rotation**.
6. Ghi incident report/owner, guardrails để tránh lặp lại.

## 25. CI/CD: build image không có secrets

~~~mermaid
flowchart LR
  PR["PR: code + safe YAML"] --> SCAN["Secret/dependency/IaC scans"]
  SCAN --> TEST["Unit tests + config validation"]
  TEST --> BUILD["Build image with no credentials"]
  BUILD --> SBOM["SBOM / image signing / provenance"]
  SBOM --> DEPLOY["Deploy with OIDC/STS + KMS references"]
  DEPLOY --> SMOKE["Sandbox security smoke tests"]
  SMOKE --> APPROVE["Production approval"]
~~~

### 25.1. CI security checklist

1. Pipeline dùng **identity federation/temporary credentials** theo khả năng provider, không nhúng long-lived AccessKey vào Git/CI variables.
2. Không đưa DB password hoặc cloud AccessKey qua Docker `ARG`, Dockerfile `ENV`, image build context hay Helm values.
3. Không bật `set -x` hoặc in `env`, `printenv`, debug client config và response headers khi có credentials.
4. Giới hạn quyền CI artifacts/cache/registry, retention và access logs.
5. Build **một immutable image**, promote theo digest từ staging tới production.
6. Deployment chỉ giữ ServiceAccount, KMS references và non-secret settings.
7. Policy chặn prod chạy profile local hoặc trỏ unapproved bucket/Region.
8. Negative test xác nhận role không được gọi resources ngoài scope; không sửa test bằng root credentials.

### 25.2. Terraform, Helm và pipeline state

`sensitive=true` trong Terraform chỉ che giá trị ở một số output, **không bảo đảm secret không được ghi trong state**. Helm `--set` với password có thể xuất hiện trong shell history và release metadata. IaC nên khai báo **KMS secret IDs, role policy, SecretProviderClass**, còn giá trị bí mật do secret administration workflow cung cấp.

## 26. Rotation, revoke và ứng phó khi credential nghi bị lộ

**Rotation** đổi credential; **revoke** làm credential cũ mất hiệu lực; **rollout/refresh** khiến ứng dụng sử dụng credential mới. Ba việc **khác nhau**:

~~~mermaid
flowchart LR
  NEW["Generate / activate new secret version"] --> TEST["Canary retrieval & authentication"]
  TEST --> ROLL["Refresh app / rolling update"]
  ROLL --> VERIFY["Verify all new connections"]
  VERIFY --> REVOKE["Revoke old credential"]
  REVOKE --> AUDIT["Audit / cleanup history"]
~~~

### 26.1. Runbook xoay vòng RDS password

1. Inventory các ứng dụng/Pods/replicas và pools dùng DB account.
2. Xác định KMS managed secret **single-account hay dual-account** và downtime budget.
3. Với dual-account, kiểm luồng luân phiên accounts/roles theo SDK được hỗ trợ.
4. Kích hoạt rotation theo procedure đã phê duyệt; không copy password vào terminal/log.
5. Xác minh KMS secret version mới, driver/CSI refresh và pool connections mới.
6. Canary trước, rollback/roll forward theo error budget.
7. Revoke credential cũ theo policy, kiểm không còn connection/login attempts cũ.
8. Ghi thời điểm, role, RDS host, KMS secret ID và audit references **không lưu giá trị bí mật**.

### 26.2. STS tự refresh nhưng có thể fail

STS token có expiry; provider cần tự refresh trước khi hết hạn. Nếu STS service/role trust/OIDC token không còn hợp lệ, SDK có thể báo authentication failure. Không cấu hình client cố dùng session token cũ vô thời hạn, không tự chuyển sang AccessKey tĩnh đã nhúng trong image. Có thể **circuit/retry bounded**, tạm dừng jobs không an toàn và cảnh báo owner.

### 26.3. Khi một AccessKey lộ

Đây là incident, không phải config change thông thường:

- Disable/revoke AccessKey và tạo identity thay thế có least privilege.
- Xem ActionTrail/cloud API request records, RAM role trust và tài nguyên đã truy cập.
- Kiểm KMS secret/data có bị đọc và cần rotate thêm hay không.
- Thay image/config nếu có credential baked-in, xóa artifacts/cache theo policy.
- Tìm secret lộ trong Git history, PR, CI logs, Helm/Terraform state.
- Rà các môi trường dùng credential chung để ngăn tái diễn.

Không paste credential bị lộ vào chat, ticket hay security report; chỉ ghi **fingerprint đã mask** và audit metadata.

## 27. Observability không lưu secrets

Ứng dụng cần chứng minh identity/secret integration hoạt động mà không hiển thị value:

| Metric/log field an toàn tương đối | Mục tiêu |
| --- | --- |
| `service`, `environment`, `region` | Xác định nơi lỗi |
| `credentialSource=oidc` hoặc `ecs-role` | Kiểm dùng đúng loại identity |
| `credentialRefreshSuccess/Failure` | Alert trước STS expiry |
| `secretMountReady` boolean | Cảnh báo thiếu CSI mount |
| `kmsGetSecretSuccess/Failure` | KMS availability (không log content) |
| `dbAuthFailureCount` | Phát hiện rotation không đồng bộ |
| `cloudRequestId` | Join SDK/service logs |
| `stsAssumeRoleLatency` | Hiệu năng nhận token |
| `outboundApiStatus`/`retryCount` | Quota/timeouts |
| `configReleaseId`/`imageDigest` | Audit config drift |

### 27.1. Ví dụ log an toàn

~~~json
{
  "service": "retail-report-service",
  "environment": "prod",
  "region": "ap-southeast-1",
  "operation": "cloud-client-initialization",
  "credentialSource": "oidc-role",
  "status": "READY",
  "correlationId": "req-example-42",
  "durationMs": 184
}
~~~

Đây là **JSON minh họa**, không có credential. Không ghi token expiry timestamp nếu kết hợp với thông tin khác có thể làm lộ identity/session, trừ khi monitoring policy cho phép. Cần giảm **metric label cardinality**: không dùng token, request ID, raw ServiceAccount token file path, secret value hoặc Signed URL làm label.

### 27.2. SLS, ARMS, CloudMonitor, ActionTrail

- **SLS:** logs cấu trúc đã redact; retention, Logstore access policies và alert.
- **ARMS:** metrics/traces của Java services; tránh thu headers/body chứa credentials.
- **CloudMonitor:** KMS/OSS/RDS/API request error/latency metrics theo dịch vụ hỗ trợ.
- **ActionTrail:** audit nhiều cloud control-plane operations, ví dụ thay RAM role/KMS policy; không mặc định nó lưu mọi data-plane GET/PUT nếu chưa bật coverage.
- **KMS audit/logs:** ghi secret ID/role, request status, version/rotation event; không ghi secret value.

### 27.3. “Không log secret” cần test

Không chỉ cấu hình regex mask chung; chạy test với **synthetic marker** không phải credential thật, gọi logging/error paths và scan resulting logs/artifacts. Kiểm:

1. HTTP request header `Authorization` được redact.
2. KMS GetSecretValue body không xuất hiện.
3. Spring `Environment`/Actuator không hiển thị value.
4. JDBC driver/connection pool không in password trong exception.
5. Signed OSS URL query bị mask.
6. Heap/core dumps không nằm trong public artifact storage.

## 28. FinOps: secretless không có nghĩa miễn phí

Thay AccessKey bằng role/STS giảm rủi ro vận hành và cải thiện rotation nhưng vẫn có quota/chi phí ở các lớp:

~~~text
Runtime operating cost =
  ACK/ECS compute + network
  + KMS instance/gateway/secret reads/cache/rotation service
  + SLS/ARMS logging/tracing
  + OSS/RDS/EventBridge API/data charges
  + retry or incident overhead
  + cross-Region transfers if enabled
~~~

### 28.1. Caching KMS có thể quyết định chi phí

Giả sử 10 Pods, mỗi Pod có 100 requests/s. Nếu **mỗi HTTP request** đọc KMS một lần:

\[
10 \times 100 = 1{,}000\ \text{KMS secret reads/s}.
\]

Nếu chỉ refresh mỗi Pod **một lần mỗi 5 phút** trong trường hợp phù hợp:

\[
10 / 300 \approx 0.033\ \text{reads/s ở steady state}.
\]

Đây chỉ là **ước lượng số requests**, không phải một khuyến cáo TTL cố định. Cần tính concurrency/restart bursts, cache TTL, revoke requirements, KMS quotas/price và version checks. Nếu KMS Agent/Secrets Manager Client có cache riêng, không thêm polling lặp lại trong application.

### 28.2. Không cắt giảm an toàn để giảm bill

- Không tắt log audit có nghĩa vụ chỉ để giảm SLS phí.
- Không rút ngắn retention của KMS key/DB backups trái policy.
- Không chuyển sang AccessKey tĩnh để “giảm STS calls”.
- Không tắt encryption/etcd encryption để giảm complexity.
- Không dùng một RAM role chung cho 50 Pods chỉ để dễ quản lý.
- Không tắt rotation vì ứng dụng chưa xử lý được; sửa integration và test.

### 28.3. Gắn billing owner

Thẻ cost allocation cho KMS/ACK/RDS/OSS/SLS và environment. Mục tiêu là **cost per secured business transaction** hoặc cost per successful report, không chỉ tổng GetSecretValue requests. Report failed do credential expiry có thể tạo retry storm ở các cloud APIs và chi phí cao hơn tiết kiệm caching.

## 29. Case study: chuyển một ứng dụng ba môi trường sang secretless configuration

**Bối cảnh giả định:** `retail-report-service` chạy trên ACK, 2 Pods dev, 3 Pods staging và 6 Pods production. Tổ chức từng có `application-prod.yml` chứa static cloud credentials và DB password (bài này **không hiển thị** bản đó). Mục tiêu là chuẩn hóa config mà **không thay business use cases**.

### 29.1. Kiến trúc sau chuyển đổi

~~~mermaid
flowchart TB
  GIT["Git: application YAML + KMS secret IDs only"] --> IMG["One Java 17/Spring Boot 3 image"]
  IMG --> ACK["ACK Pods per environment"]
  ACK --> RRSA["ServiceAccount-specific RAM role via OIDC/STS"]
  ACK --> CSI["CSI mounts DB secret files from KMS"]
  RRSA --> OSS["OSS private reports bucket"]
  RRSA --> EB["EventBridge event bus"]
  CSI --> RDS["RDS MySQL database"]
  ACK --> NACOS["MSE Nacos non-secret config"]
  ACK -. "redacted metrics/logs" .-> SLS["SLS/ARMS"]
~~~

### 29.2. So sánh trước và sau

| Tiêu chí | Trước (anti-pattern) | Sau |
| --- | --- | --- |
| Cloud identity | Static credentials trong config | RRSA RAM role/STS |
| RDS password | Nằm trong image/repository | KMS/CSI/Secrets JDBC runtime |
| Configuration change | Build image mới có secrets | Non-secret Nacos/ConfigMap + KMS version |
| Local development | Phải có cloud access | H2/fake adapters |
| Secret rotation | Sửa YAML, commit, redeploy | KMS rotation + refresh/restart có kiểm |
| Pod isolation | Dùng quyền chung trên node | Role theo ServiceAccount |
| Audit | Khó biết ai thay credential | KMS/RAM/CI change records |
| Incident blast radius | Có thể toàn tài khoản | Theo per-role/resource policy |

### 29.3. Thứ tự migration

1. Kiểm kê mọi nơi có secrets: Git, Dockerfile, Helm values, Nacos, CI, configs, logs.
2. Thiết lập role per environment với access policy tối thiểu và kiểm denied cases.
3. Provision KMS secrets theo security workflow, cấu hình CSI/Secrets JDBC.
4. Tạo `application.yml` chung và `application-prod.yml` chỉ chứa references.
5. Test local fake hoàn toàn offline; không còn credential literals trong unit tests.
6. Cài RRSA và Secrets Store CSI vào ACK sandbox/staging với approval.
7. Canary một Pod, verify OSS/RDS/EventBridge, STS refresh/DB rotation.
8. Promote image digest với reviewed Deployment+SecretProviderClass.
9. Revoke static keys đã cũ, scan artifacts và history; không giữ chúng để “rollback nhanh”.
10. Rollback bằng image/config/role references đã duyệt, không khôi phục AccessKey bị revoke.

### 29.4. Trạng thái cuối cùng cần chứng minh

**Không có secret value trong Git/image/Deployment/Nacos plaintext**; app production vẫn thực hiện đúng operations bằng role/KMS; test thiếu KMS/STS phải fail an toàn; logs/Actuator đã được kiểm; rotation không tạo downtime ngoài SLO và phí có owner.

## 30. Lab 1: tạo bộ cấu hình mẫu sạch cho Spring Boot

**Mục tiêu:** thiết kế các file cấu hình mẫu trong Git mà một reviewer có thể đọc toàn bộ **không gặp AccessKey hoặc secret value**.

**Điều kiện:** không cần tài khoản Alibaba Cloud; dùng IDE, Spring Boot starter hoặc kiểm thiết kế bằng giấy.

### 30.1. Yêu cầu

1. Thiết kế `application.yml` chứa Region, OSS bucket placeholder/resource reference, service name, timeout, retry policy.
2. Thiết kế `application-local.yml` dùng H2 và fake OSS/EventBridge adapter.
3. Thiết kế `application-prod.yml` dùng **mandatory configtree mount**, RDS JDBC endpoint biến môi trường, profile alibaba.
4. Không đưa secret value, credential giả trông giống AccessKey, database password hoặc auth header vào ba files.
5. Viết `.gitignore` chặn `.env`, private key/keystore, local secret files và heap dumps.
6. Viết `RetailCloudProperties` binding có validation.
7. Giải thích một `@ConfigurationProperties` field thiếu phải tạo startup failure khi production cần.
8. Nêu test ngăn `SPRING_PROFILES_ACTIVE=local` vào production.

### 30.2. Mẫu bảng kiểm

| Kiểm tra | Kỳ vọng |
| --- | --- |
| Có `spring.application.name` | Có |
| Có Region/bucket/event bus tham chiếu | Có |
| Có retry/timeout budget | Có |
| Có AccessKey ID/secret values | **Không** |
| Có DB password literal | **Không** |
| Có private key PEM content | **Không** |
| Prod configtree directory mandatory | Có |
| Local fake/H2 không gọi cloud | Có |
| Actuator `show-values: never` | Có |

### 30.3. Bài tập review

Nếu một đồng nghiệp thêm `spring.datasource.password` với **default value** trong `application.yml`, tại sao đó là rủi ro ngay cả khi value chỉ dùng cho staging? Trả lời phải nêu **property precedence, profile inheritance, copy/paste và Git history**.

## 31. Lab 2: Spring Boot local mode không có cloud credentials

**Mục tiêu:** chứng minh application core và unit tests không bị phụ thuộc vào quyền cloud.

### 31.1. Thực hiện

1. Tạo `ReportStorage` và `EventPublisher` ports theo nghiệp vụ.
2. Tạo `InMemoryReportStorage` và `InMemoryEventPublisher` fakes trong local profile.
3. Tạo H2 in-memory datasource hoặc một fake repository.
4. Chạy các tests với environment **không có bất kỳ source cloud credential nào**.
5. Tạo report ngày T-1 bằng fake, lưu CSV/string trong memory và kiểm event outbox giả.
6. Assert `cloud-mode=fake` không tạo `OSSClient`/EventBridge cloud client beans.
7. Inject cấu hình sai (Region rỗng, timeout âm, bucket rỗng), assert **startup validation fail**.
8. Lặp với `prod` profile nhưng thiếu mandatory secret mount trong isolated test: khởi động phải fail thay vì fallback local.

### 31.2. Test-driven pseudo code

~~~java
// JUnit-style pseudocode; cần imports/test dependencies tương ứng.
@Test
void localUseCaseDoesNotNeedCloudIdentity() {
    ReportStorage store = new InMemoryReportStorage();
    ReportId id = ReportId.random();
    StoredReport ref = store.saveCsv(id, "id,total\nr-1,100\n");
    assertEquals("id,total\nr-1,100\n", store.readCsv(ref));
}

@Test
void invalidRegionOrBucketFailsConfiguration() {
    // Start Spring context with invalid non-secret test properties,
    // assert configuration binding/validation failure.
}
~~~

Các class `ReportId`, `StoredReport`, `ReportStorage` và fake là **domain/test types minh họa**, cần định nghĩa/import theo project. Không tạo cloud credentials để “pass” local test.

## 32. Lab 3: RRSA Pod trên ACK với quyền tối thiểu

**Điều kiện:** ACK sandbox đã bật RRSA, có tài khoản được phê duyệt và role/workload identity do platform/security quản lý. **Không** tạo AccessKey hoặc root user credential.

### 32.1. Setup trên giấy trước

| Resource | Ví dụ lab |
| --- | --- |
| Cluster namespace | `retail-lab` |
| ServiceAccount | `retail-report-lab` |
| RAM role | `retail-report-lab-role` |
| OIDC trust subject | Đúng ServiceAccount/namespace lab |
| OSS bucket | Sandbox private bucket đã cấp |
| Allowed operation | Read một object demo trong prefix lab |
| Denied operation | Delete object hoặc đọc bucket khác |
| Worker credentials | OIDC token projection → STS |

### 32.2. Các bước

1. Platform bật RRSA/OIDC, tạo role trust policy và identity mapping **chỉ cho lab namespace/ServiceAccount**.
2. Bật SDK `credentials-java` version có OIDC support; dùng default chain **không có static AK trong environment** hoặc explicit OIDC provider đã duyệt.
3. Deploy Pod `serviceAccountName=retail-report-lab`; không mount AccessKey Secret.
4. Quan sát **tồn tại token file path** và role ARN metadata; không `cat` token.
5. Dùng sandbox adapter thực hiện một operation read được phép.
6. Thử operation denied có kiểm soát; mong `AccessDenied`, **không sửa bằng FullAccess**.
7. Scale Pod 1→2 và kiểm mỗi Pod có đúng role, logs không có credential material.
8. Chạy job qua expiry window của STS trong sandbox nếu được phép; xác nhận refresh.
9. Thu evidence gồm serviceAccount/role/Region/result code/requestId đã mask.

### 32.3. Tiêu chí đạt

- Không có AccessKey trong Kubernetes Deployment, image hoặc application code.
- Role không đọc được resource ngoài scope.
- Credentials không bị in khi startup/debug.
- Token file path được cấp đúng, runtime STS refresh hoạt động.
- Khi role trust sai, ứng dụng **fail đúng nguyên nhân**, không fallback node role.

## 33. Lab 4: CSI/KMS secret mount và Spring configtree

**Mục tiêu:** deploy Pod chỉ có KMS references, không có database password trong manifest.

**Điều kiện:** KMS, Secrets Store CSI Driver/Alibaba provider và RRSA đã được platform/security triển khai trên sandbox; người học **không phải tạo secret value** trong câu trả lời hoặc Git.

### 33.1. Bài tập

1. Review `SecretProviderClass` ở mục 16: hai KMS `objectName` và file aliases.
2. Review `Deployment` mục 17: `serviceAccountName`, CSI volume, `readOnly` mount, `SPRING_PROFILES_ACTIVE`.
3. Kiểm namespace/RAM role của **provider** có KMS GetSecretValue permission đúng resource.
4. Confirm Pod có các **tên file** `spring.datasource.username` và `spring.datasource.password` trong mount.
5. Không dùng lệnh `cat`/`xxd`/`base64` để hiển thị nội dung file.
6. Spring Boot `configtree` bind vào datasource; test connection với RDS sandbox.
7. Gỡ CSI SecretProviderClass reference trên một Pod thử nghiệm: Pod không được silent fallback.
8. Giả lập KMS unavailable: xác định mount/refresh failure, health state và alert.
9. Test mounted file rotation, quan sát **driver refresh** và **JDBC credential refresh** riêng.
10. Lưu evidence chỉ chứa resource names/IDs được phép, timestamps và kết quả OK/FAIL.

### 33.2. Những câu hỏi phải trả lời

- Nếu KMS secret là JSON `AccountName`/`AccountPassword`, có thể mount thẳng vào `spring.datasource.password` không? **Không**.
- Nếu driver refresh mounted file, Spring Boot đang chạy đã tự đổi Hikari password chưa? **Không mặc định**.
- Nếu dùng `secretObjects` sync thành K8s Secret, values có còn xuất hiện trong etcd không? **Có**, cần etcd encryption/RBAC.
- Nếu SecretProviderClass sai tên KMS secret, có nên thêm password literal vào Deployment không? **Không**, sửa reference/quyền.

## 34. Lab 5: CI và secret scanning, không dùng credentials thật

**Mục tiêu:** phát hiện cấu hình nguy hiểm bằng synthetic fixtures mà không làm rò credential.

### 34.1. Fixture và nguyên tắc

Thay vì chèn một AccessKey giả giống định dạng thật, dùng **nhãn kiểm thử không phải credential**:

~~~text
SCAN_TEST_MARKER_ONLY_DO_NOT_USE
NOT_A_PASSWORD_VALUE
NO_REAL_TOKEN_IN_THIS_LAB
~~~

Các nhãn này chỉ phục vụ **unit tests cho redaction/validation**, không phải dữ liệu production. Secret scanner thật có thể không match các chuỗi này; với scanner phải dùng **vendor-provided test patterns hoặc detection fixtures được phê duyệt**, không commit credential thật hay intentionally valid token.

### 34.2. Nghiệm thu pipeline

1. Bật scanner cho source files, Git diff/history cần thiết và container image.
2. Tạo một test case giả định vi phạm: property `spring.datasource.password` có **literal non-empty value** trong file sample, policy checker phải reject **key/value class** dù value là synthetic.
3. Đảm bảo CI output chỉ hiển thị file/line/detector, không in entire matched line khi đó là secret thật.
4. Test Dockerfile chứa `ARG`/`ENV` có key name nhạy cảm bị policy reject.
5. Test Kubernetes Secret manifest chứa `data`/`stringData` value trong Git bị policy reject, dù Base64.
6. Test tệp `.env` untracked bị `.gitignore` loại trừ; đồng thời chỉ ra `.gitignore` **không sửa Git history**.
7. Test production Deployment tham chiếu KMS secret ID/role ARN **được cho phép**.
8. Kiểm artifact/image không chứa `.env`, keystore, Java heapdump hay private key.
9. Mô phỏng PR review có ngoại lệ; bắt buộc security approval có expiry và rationale.
10. Không ghi secret values vào evidence/CI logs.

### 34.3. Điều gì không thể chứng minh chỉ bằng scanner?

Scanner không thể chứng minh **RAM role có ít quyền**, **KMS policy đúng**, **Hikari auto refresh**, **Actuator thực tế bị chặn**, hoặc **process không log signed URLs**. Do đó phải kết hợp runtime sandbox negative tests và security review.

## 35. Lab 6: diễn tập rotation và sự cố KMS/STS

**Mục tiêu:** chứng minh ứng dụng chịu được thay credential/runtime outage theo SLO mà không đưa secret vào source.

### 35.1. Kịch bản

Hệ thống giả có 3 ACK Pods, RRSA role riêng, KMS-managed RDS credential và Hikari pool. Có API tạo report qua RDS+OSS.

| Trạng thái | Điều mong đợi |
| --- | --- |
| Startup bình thường | Pod có role đúng, KMS mounted secret, DB connected |
| Xóa role trust trong sandbox | STS assume role fail, alert, không fallback static AK |
| KMS GetSecretValue timeout | Bounded retry/health failure, không log secret |
| Rotate single-account DB password | Có thể có cửa sổ 5xx, phải đo/giới hạn |
| Rotate dual-account DB secret | App/driver chuyển account theo policy, giảm gián đoạn |
| CSI refresh file nhưng Hikari chưa reload | New connection có thể fail, test phơi bày |
| Giới hạn quyền OSS GetObject | Client nhận AccessDenied với request ID, không leo quyền |
| Dùng lại credential bị revoke | Phải từ chối, không tự lấy bản backup plaintext |
| Pod restart sau rotation | Lấy secret version hiện hành, không đọc giá trị cũ trong image |
| Revert application code | Không hồi sinh AccessKey đã revoke |

### 35.2. Các bước diễn tập

1. Chốt baseline SLO, RDS connection pool metrics, cloud request success rate.
2. Kiểm secret cache TTL và credential provider refresh; không in values.
3. Rotate theo chính sách ở RDS/KMS **sandbox**, theo dõi 3 Pods.
4. Quan sát DB authentication errors và Hikari new connection attempts.
5. Xác nhận mỗi Pod dùng credential mới theo **trạng thái xác thực**, không bằng cách đọc password.
6. Kiểm rollback/roll-forward và error budget.
7. Mô phỏng STS/KMS failure ngắn với **chaos policy được phê duyệt**, không tắt KMS dùng chung.
8. Kiểm alerts/owner/runbook và việc không fallback sang static keys.
9. Rà SLS/ARMS logs/Actuator output không có secret values.
10. Ghi incident report/cost/quota impact và remediation.

### 35.3. Kết quả cần nộp

| Artifact | Nội dung |
| --- | --- |
| Timeline | Rotation start/end, restart/refresh window, UTC times |
| Metrics | 401/403/5xx, DB pool wait, STS/KMS retry rate |
| IAM | Role/trust/secret ID scoped và denied tests |
| Security | Không có credential values trong Git/logs |
| Operations | RTO, rollback/runbook, owner |
| Cost | KMS reads, SLS ingest, restart/rollout overhead |

## 36. Ma trận nghiệm thu mẫu cấu hình không chứa secret

| ID | Kiểm thử | Kết quả bắt buộc |
| --- | --- | --- |
| CFG01 | `application.yml` commit vào Git | Không có AccessKey, password, token value |
| CFG02 | `application-local.yml` | Chạy H2/fake không cần cloud credential |
| CFG03 | `application-prod.yml` | Chỉ có references, mandatory configtree |
| CFG04 | `spring.profiles.default=local` trong production | Admission/preflight phát hiện và chặn nếu active profile sai |
| CFG05 | Prod thiếu `RETAIL_CLOUD_REGION` | Fail config validation |
| CFG06 | Prod thiếu mounted secret directory | Fail startup, không fallback |
| CFG07 | `spring.datasource.password` có literal trong Git | Secret/IaC policy reject |
| CFG08 | JWT/private key nằm trong `.env.example` | Scan/review reject |
| CFG09 | Git history có secret đã xóa ở HEAD | Incident response/rotate, không chỉ `.gitignore` |
| CFG10 | Dockerfile có credential trong ARG/ENV | Image policy reject |
| CFG11 | Helm `--set` với password | Không chấp nhận vì release/history exposure |
| CFG12 | K8s Secret `data` chứa Base64 trong Git | Policy reject, Base64 không mã hóa |
| CFG13 | `SecretProviderClass` chứa secret name only | Được chấp nhận sau review |
| CFG14 | CSI driver/provider chưa cài | Pod fails mount có cảnh báo |
| CFG15 | KMS secret name sai | Fail closed, không hardcode fallback |
| CFG16 | CSI alias là `spring.datasource.password` | Spring configtree bind đúng khi KMS value raw password |
| CFG17 | RDS managed secret là JSON | Không truyền nguyên JSON làm DB password |
| CFG18 | CSI volume readOnly | Container không sửa được file |
| CFG19 | File permissions cho non-root user | Chỉ app user cần thiết có quyền đọc |
| CFG20 | Mount file rotated, Spring process chưa refresh | Test phát hiện JDBC pool dùng value cũ |
| CFG21 | K8s Secret env var rotated | Không giả định process tự đổi env |
| CFG22 | Pod dùng `serviceAccountName` đúng | RRSA/OIDC identity được inject |
| CFG23 | Pod nhận OIDC token file | Không log/`cat` token bytes |
| CFG24 | Role trust chỉ cho đúng ServiceAccount/namespace | Các Pod khác assume role bị deny |
| CFG25 | Default chain gặp static AccessKey trước OIDC | Preflight chặn nguồn static không mong đợi |
| CFG26 | Không có static keys nhưng role OIDC hợp lệ | OpenAPI client authenticates |
| CFG27 | ECS app có instance role | Không cần static AccessKey trong systemd config |
| CFG28 | IMDSv1 fallback bị cấm theo policy | Enforce IMDSv2 khi được hỗ trợ |
| CFG29 | App RRSA lỗi, node có role rộng | Không fallback sang node role |
| CFG30 | OSS SDK V2 nhận OpenAPI Tea Config | Test bắt sai SDK family |
| CFG31 | Default credentials provider bị tạo mỗi HTTP request | Code review/caching test reject |
| CFG32 | RAM role chỉ có `oss:GetObject` prefix lab | Attempt `oss:DeleteObject` bị deny |
| CFG33 | Role đọc KMS secret ngoài scope | Deny và audit event |
| CFG34 | RDS user readonly cố ghi bảng | Permission denied |
| CFG35 | EventBridge bus name sai Region | Adapter rõ lỗi, không gửi sang bus khác |
| CFG36 | Nacos plaintext chứa DB password | Config policy reject |
| CFG37 | MSE encrypted config thiếu correct plugin version | Integration test fail và remediation |
| CFG38 | Config sync dev→prod trỏ bucket dev | Approval/preflight reject |
| CFG39 | Spring Actuator `/env` | Không expose hoặc luôn redact values |
| CFG40 | `/actuator/heapdump` public | Security test reject |
| CFG41 | Application logs contain synthetic secret marker | Redaction test fail |
| CFG42 | SDK exception chứa signed URL | Logging sanitizer mask query/token |
| CFG43 | CI scanner tìm secret | Report masked location/fingerprint, không raw line |
| CFG44 | Rotating STS token sau expiry | Provider refresh không sửa source |
| CFG45 | KMS GetSecretValue timeout | Bounded retry và alert, không fallback static key |
| CFG46 | Single-account RDS rotation | Đo connection errors/downtime |
| CFG47 | Dual-account RDS rotation | Không giả định JDBC support khi chưa test |
| CFG48 | KMS Agent sidecar token file bị thiếu | App fail auth local, không bypass |
| CFG49 | 10 Pods cùng refresh KMS | Cache/quota/burst metrics có kiểm soát |
| CFG50 | Production deploy cùng image digest staging | Cấu hình chỉ thay runtime references |
| CFG51 | Staging app vô tình dùng prod role | Environment isolation chặn |
| CFG52 | Config properties `toString()` ghi logs | Code review/test cảnh báo |
| CFG53 | RDS JDBC URL có password parameter | Policy reject |
| CFG54 | Secrets trong Terraform state | Không coi `sensitive=true` là bảo vệ hoàn toàn |
| CFG55 | KMS secret rotation thành công nhưng client vẫn lỗi auth | Phải xử lý refresh/connection pool |
| CFG56 | Credential leak được phát hiện trong Git | Revoke/rotate + audit, không chỉ rewrite |
| CFG57 | Cost KMS reads tăng đột biến | Alert/caching review, không tắt IAM |
| CFG58 | Resource IDs có PII | Metadata/data-classification review |
| CFG59 | `retail.adapters.cloud-mode=fake` trong prod | Startup/admission fail |
| CFG60 | Thiếu owner, retention, rollback plan | Không cho production approval |

**Bằng chứng nghiệm thu:** Git diff và history scan report đã mask, configuration binding tests, KMS/CSI role/resource identifiers, Pod startup/identity evidence, allowed/denied cloud API outcomes, JDBC rotation test, metrics/alerts, IAM policy diff, SLS redaction, image digest và change ticket. **Không thu thập actual token/password làm “bằng chứng”.**

## 37. Runbook khi cấu hình không hoạt động

### 37.1. Spring báo missing property/`ConfigDataLocationNotFoundException`

1. Kiểm active profile thực: `prod` hay `local`/`test`.
2. Kiểm `application-prod.yml` được package load đúng; `spring.config.import` có `configtree:` và đường dẫn đầy đủ.
3. Kiểm CSI volume mount **tên files**, không in contents.
4. Kiểm permissions, user chạy container, KMS SecretProviderClass/namespace.
5. Kiểm property source precedence: environment, system properties, external files.
6. Không thêm default password/`optional:` tùy tiện chỉ để startup xanh.

### 37.2. `unable to get credentials from any of the providers in the chain`

1. Xác định **SDK family/version** (generic Java SDK V2, OSS V2 hoặc KMS Secrets Client).
2. Kiểm Pod ECS/ACK đã gắn **đúng role/ServiceAccount**.
3. Với RRSA, xác nhận OIDC provider ARN/role ARN/token **path** tồn tại; không mở token.
4. Kiểm STS endpoint/VPC/DNS/NetworkPolicy, clock/time skew, role trust conditions.
5. Kiểm provider chain có nguồn static không mong đợi, nhưng **không log values**.
6. Với ECS role, kiểm IMDSv2/metadata access và instance role attachment.
7. Sửa IAM/trust/network, không hardcode AccessKey.

### 37.3. `AccessDenied` với OSS/KMS/EventBridge

1. Thu operation/resource ID **được mask**, Region, request ID, error code và role ARN.
2. So RAM role policy, KMS secret policy/key policy, OSS bucket policy.
3. Kiểm resource ARN/prefix/bus/namespace có đúng theo deployment.
4. Phân biệt thiếu permission với network timeout và sai credential source.
5. Test **một operation denied có chủ đích** để chứng minh least privilege.
6. Không cấp `AdministratorAccess`/`AliyunKMSFullAccess` cho workload chỉ cần read.

### 37.4. CSI `FailedMount` hoặc `ContainerCreating`

1. Kiểm `SecretProviderClass` name/namespace tương ứng Pod.
2. Kiểm CSI driver/provider add-ons/versions, provider Pod status và permissions.
3. Kiểm KMS endpoint/Region/secret existence, role/OIDC trust.
4. Kiểm file alias đúng và driver mount syntax.
5. Kiểm node filesystem/mount permissions, non-root UID.
6. Không tạo một Kubernetes Secret có literal password trong Git làm workaround.

### 37.5. Sau rotation, RDS authentication failures tăng

1. Xác định KMS secret type: generic string hay RDS managed JSON.
2. Kiểm single-account vs dual-account rotation/transition windows.
3. Kiểm file CSI đã refresh nhưng JDBC pool chưa refresh.
4. Kiểm active connections, new connection failures, Hikari logs đã redact.
5. Theo approved runbook, refresh pool/rolling restart/Secrets JDBC client integration.
6. Xác minh recovery và alert; không revert về hardcoded password cũ.

### 37.6. Lộ secret qua logs, CI hoặc container image

1. **Coi là security incident**, hạn chế truy cập nguồn log/artifacts.
2. Revoke/rotate affected credential ngay, không chờ xóa log.
3. Audit potential unauthorized activity theo RAM/KMS/SLS/ActionTrail.
4. Xử lý cleanup logs/image/history theo retention/legal process.
5. Bổ sung scanner/redaction/admission policy ngăn tái diễn.
6. Ghi masked fingerprint và owner, không copy raw secret vào ticket.

### 37.7. Nacos config encrypted nhưng application không đọc được

1. Kiểm engine edition/Nacos client/plugin KMS version compatibility.
2. Kiểm Data ID `cipher-`/Group/namespace và key binding.
3. Kiểm network TLS/KMS endpoint, RAM role và key permissions.
4. Test encrypted config trong sandbox với **synthetic non-sensitive fixture**.
5. Không tắt encryption rồi publish password plaintext để “debug”.

## 38. Checklist trước khi phát hành production

### 38.1. Source code và repository

- [ ] `application.yml` và profile files chỉ chứa **non-secret settings/references**.
- [ ] Không có AccessKey ID/secret, STS token, DB password, private key, signed URL trong code/tài liệu/test fixtures.
- [ ] `.env`/keystore/heapdump bị bỏ khỏi Git, scanner kiểm cả history/các nguồn quan trọng.
- [ ] Java client init qua **role-based provider**, không builder gắn static keys.
- [ ] `@ConfigurationProperties` validation chặn Region/bucket/timeout sai.
- [ ] `spring.profiles.active=prod` được enforce ở deployment.
- [ ] Không có fallback password trong placeholders hay profile local.
- [ ] Không gọi raw `System.getenv()`/`Environment.toString()` trong logs.

### 38.2. Alibaba IAM, KMS và network

- [ ] ECS dùng instance RAM role hoặc ACK dùng RRSA theo ServiceAccount riêng.
- [ ] Trust policy giới hạn đúng principal/namespace/subject/role ARN.
- [ ] RAM access policies chỉ cho các OSS prefixes/KMS secret IDs/EventBridge buses cần.
- [ ] Default credential chain **không ưu tiên static AccessKey** ngoài ý muốn.
- [ ] STS refresh và OIDC projected token hoạt động, không print bytes.
- [ ] KMS secret name/type/version/rotation owner được ghi nhận.
- [ ] CSI/KMS Agent/Secrets Manager Client có cache/refresh, permissions và audit.
- [ ] KMS-managed RDS JSON không được nhầm raw password file.
- [ ] Region/VPC/endpoints/DNS/TLS/kết nối RDS/OSS/KMS đúng, không mở public ngoài policy.

### 38.3. Kubernetes và ứng dụng

- [ ] Deployment chỉ chứa references, không có Secret `data`/`stringData` literals trong Git.
- [ ] Pod `serviceAccountName` đúng, RRSA injection đã xác minh.
- [ ] `SecretProviderClass` reference tồn tại và provider có least privilege.
- [ ] CSI mount readonly, user permissions hạn chế, không mount cho sidecar không cần.
- [ ] File aliases match Spring `configtree:` keys.
- [ ] Thiếu mount/role phải fail closed và phát alert.
- [ ] Env var secrets không được coi tự refresh; rolling restart khi cần.
- [ ] Hikari/DB password rotation đã có integration test.
- [ ] Actuator `/env`, `/configprops`, `/heapdump`, `/logfile` không public.
- [ ] Logs, traces, errors và metric labels không chứa credentials/PII.

### 38.4. Vận hành và kiểm thử

- [ ] Local H2/fake tests chạy không cần Alibaba account.
- [ ] Sandbox contract tests với allowed/denied IAM operations.
- [ ] Test STS expiry, KMS unavailable, CSI FailedMount, wrong Region, DB rotation.
- [ ] CI secret/IaC/image scanning có masked findings.
- [ ] KMS/STS/RDS/OSS metrics và alerts có owner.
- [ ] Incidents leak đã có revoke/rotate/audit procedure.
- [ ] Cost allocation cho KMS reads/ACK/OSS/RDS/SLS/ARMS, có budget.
- [ ] Có change approval và rollback không khôi phục credential đã revoke.

## 39. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Không hardcode secret, nhưng YAML có AccessKey giả giống thật” | Copy sang prod, scanner false sense | Không chứa cả giá trị giả dạng credential |
| “Đặt password vào `${PASSWORD:changeme}` là an toàn” | Default yếu, fallback silent | Mandatory runtime secret, fail closed |
| “`.env` trong `.gitignore` thì history đã sạch” | Secret có thể còn ở commits | Rotate/revoke và kiểm history |
| “Base64 của Kubernetes Secret là encryption” | Dễ decode khi lộ manifest | KMS/etcd encryption và Git references |
| “KMS `secretName` chính là password” | Nhầm identifier với value | Lấy value qua authorized runtime |
| “KMS-managed RDS secret JSON dùng thẳng làm JDBC password” | DB auth lỗi | Secrets JDBC client hoặc parser đúng schema |
| “CSI file đã refresh nên Hikari password đã đổi” | Rotation outage | Dynamic refresh/restart |
| “Env var đã đổi trong Pod nên process nhận ngay” | Process vẫn dùng value cũ | Restart/refresh theo policy |
| “Có RRSA và static env AccessKey, SDK chắc chọn RRSA” | Chain có thể ưu tiên env key | Reject unwanted key sources |
| “RRSA role ARN/token file path là secret” | Nhầm metadata với credential | Bảo vệ token **bytes**, quản lý metadata |
| “ServiceAccountName tự tạo trust policy” | AssumeRoleWithOIDC bị deny | Platform tạo OIDC trust/role binding |
| “Pod không có role thì dùng ECS node role cho nhanh” | Pod có quyền rộng | Fail closed, sửa RRSA |
| “RAM role cấp OSS cũng đăng nhập được RDS MySQL” | DB auth vẫn fail | KMS DB credential riêng |
| “Có `AliyunKMSFullAccess` là an toàn vì token tạm” | Blast radius lớn | Secret-level least privilege |
| “Nacos Config mặc định mã hóa password” | Plaintext leakage | Non-secret Nacos hoặc KMS encryption |
| “Bật Nacos encryption là tự rotate DB password” | Lỗi quyền/rotation | Tách secret lifecycle |
| “SDK OpenAPI V2 config cũng là OSS SDK V2” | API/client types sai | Chọn đúng SDK family |
| “Tạo credentials client mới mỗi request” | STS quota/latency tăng | Reuse singleton/caching |
| “Expose `/actuator/env` vì đã có sanitization” | Role/config drift có thể lộ | Không expose, `show-values: never` |
| “Kết quả scanner chỉ cần in line đầy đủ để debug” | Scanner tự rò secret vào CI | Mask và hạn chế log |
| “Docker ARG không vào image” | Build layers/history có thể giữ data | Build no-secret, identity at runtime |
| “Terraform `sensitive=true` bảo đảm state không chứa password” | State leak | Only KMS references in IaC |
| “Tăng GetSecretValue polling luôn tăng bảo mật” | Quota/cost/retry storm | Cache TTL + revoke policy |
| “Secret rotation là xong khi KMS version mới có mặt” | Clients vẫn dùng credential cũ | Refresh, verify, revoke |
| “Rollback nhanh nhất là bật lại AccessKey đã lộ” | Tái sử dụng credential compromise | Rollback code/config với role mới |
| “Không có log secret nghĩa không có exposure” | Heap/sidecar/network vẫn có nguy cơ | Defense in depth + runtime checks |
| “Cấu hình sandbox trỏ prod bucket không sao nếu read-only” | Data residency/access risk | Env isolation + deny rules |
| “Sao chép KMS secret sang mọi namespace cho tiện” | Mở rộng quyền đọc | Per-service secret access |
| “App có quyền `GetSecretValue` thì mọi user trong Pod đều cần đọc được file” | Sidecar/process exposure | File permissions & Pod isolation |
| “Chỉ pass unit test YAML đã đủ production” | Runtime role/mount/network có thể sai | Sandbox negative/rotation tests |

## 40. Câu hỏi tự kiểm tra

**1. “Không chứa AccessKey” có đồng nghĩa ứng dụng không cần xác thực?** Không; Cloud APIs vẫn xác thực bằng RAM role/STS hoặc credential provider phù hợp.

**2. Loại cấu hình nào có thể vào Git?** Region, timeout, service name, resource references được duyệt và feature flags không nhạy cảm.

**3. Có được commit database password dù đã mã hóa bằng Base64 không?** Không, Base64 là encoding, không phải bảo mật.

**4. Vì sao không hardcode một AccessKey “giả” trông giống thật?** Dễ bị sao chép/nhầm dùng, tăng rủi ro và làm secret scanner mất ý nghĩa.

**5. Spring Boot lấy values từ ngoài package bằng cơ chế nào?** Externalized configuration gồm environment, system properties, YAML, files/configtree và nguồn khác theo precedence.

**6. `configtree:` dùng để làm gì?** Biến tên files trong mounted directory thành property keys và file contents thành runtime values.

**7. Vì sao không dùng `optional:configtree:` cho RDS bắt buộc?** Có thể giấu lỗi không mount secrets và để ứng dụng chạy thiếu khả năng chính.

**8. Giá trị `${PASSWORD:changeme}` có an toàn cho production?** Không; có thể vô tình khởi động với password mặc định yếu.

**9. `spring.profiles.default=local` có nên thay `SPRING_PROFILES_ACTIVE=prod` lúc deploy?** Không; production phải enforce active profile rõ và cấm local/fake.

**10. `@ConfigurationProperties` ưu điểm gì?** Typed binding, validation và tập trung config contract, dễ test.

**11. File có tên `spring.datasource.password` trong CSI mount có nghĩa gì?** Tên property cho Spring configtree; nội dung file mới là value bí mật.

**12. RRSA là gì?** RAM Roles for Service Accounts, ánh xạ Kubernetes ServiceAccount/OIDC sang RAM role nhận STS tạm thời.

**13. OIDC token file path có chứa token bytes trong manifest không?** Không; đó là path, token thực được mount runtime.

**14. Có RRSA là không cần trust policy?** Sai, STS AssumeRoleWithOIDC cần trust đúng OIDC issuer/subject.

**15. ECS instance role khác RRSA thế nào?** ECS role gắn ở VM/instance, RRSA giúp phân quyền theo Pod/ServiceAccount.

**16. Vì sao không để Pod fallback ECS node role khi RRSA lỗi?** Node role có thể có quyền rộng, phá isolation.

**17. Default credential chain có nguy cơ gì khi có cả OIDC và static AK?** Static system/env credentials có thể được ưu tiên trước role.

**18. Có nên log credential provider result để debug?** Không log secret values; chỉ log source type/status.

**19. Java OpenAPI V2 dùng class credential nào?** `com.aliyun.credentials.Client`, kết hợp `com.aliyun.teaopenapi.models.Config` theo docs.

**20. OSS Java SDK V2 có dùng nguyên `tea-openapi.Config` không?** Không; OSS V2 có `CredentialsProvider` riêng.

**21. RAM role tự cho quyền RDS MySQL login chưa?** Không; RDS data plane có credential/auth mechanism riêng.

**22. KMS Secrets Manager chứa gì?** Secret values/versions được mã hóa và kiểm quyền theo secret/key policy; application chỉ giữ references.

**23. `SecretProviderClass` có được commit không?** Có thể, nếu chỉ chứa KMS resource IDs/aliases và không chứa values, sau security review.

**24. CSI mount trực tiếp khác sync K8s Secret ra sao?** Direct mount có thể tránh bản sao secret trong etcd; sync tạo native Kubernetes Secret.

**25. Bản thân K8s Secret có tự an toàn tuyệt đối không?** Không; cần RBAC, etcd encryption, runtime permissions và audit.

**26. CSI rotation đã làm Hikari lấy password mới chưa?** Không mặc định; Spring/configtree binding thường ở startup.

**27. RDS managed secret JSON dùng thẳng làm password file được không?** Không; cần parse/Secrets JDBC client theo schema.

**28. Single-account và dual-account rotation khác gì?** Single-account đổi password một account có thể gián đoạn; dual-account luân phiên hai accounts.

**29. Secrets Manager Client V2 có dùng OIDC role không?** Có theo tài liệu 2026; phải kiểm client/version/Region.

**30. KMS Agent sidecar giảm SDK integration nhưng cần bảo vệ gì?** Local authentication token file, role, loopback network và cache.

**31. MSE Nacos config mặc định có được mã hóa không?** Không; plaintext theo docs nếu không bật KMS encryption.

**32. Bật MSE Nacos KMS encryption có đồng nghĩa password tự rotate không?** Không; encryption và secret lifecycle khác nhau.

**33. Vì sao Nacos config sync giữa dev/prod cần review?** Có thể ghi đè bucket, endpoint, permissions và chính sách dữ liệu sai môi trường.

**34. `management.endpoint.env.show-values=always` có nên dùng production?** Không; nên không expose `/env`/`configprops` và để `never`.

**35. Actuator sanitization có che secret trong heapdump không?** Không; phải chặn heapdump/diagnostics và bảo vệ process memory.

**36. `.gitignore` có xóa secret khỏi Git history không?** Không, phải rotate/revoke và xử lý lịch sử theo incident procedure.

**37. Secret scanner có nên in nguyên dòng match vào CI log?** Không, chỉ masked location/fingerprint/detector.

**38. Docker build ARG chứa password có thể gây rủi ro không?** Có, build layers/history/artifacts có thể giữ giá trị.

**39. Terraform `sensitive=true` có ngăn secret nằm trong state không?** Không đảm bảo; dùng KMS references thay values.

**40. Vì sao không gọi KMS mỗi API request?** Tăng latency, API quota, phí và điểm nghẽn.

**41. Khi KMS secret rotate, bước tiếp theo là gì?** Refresh/rollout client credentials, verify rồi revoke old credential.

**42. Khi static AccessKey lộ phải làm gì đầu tiên?** Revoke/rotate và đánh giá phạm vi ảnh hưởng, không chỉ xóa file.

**43. Tại sao không dùng root AccessKey để sửa lỗi 403?** Tăng rủi ro quyền toàn tài khoản, che lỗi least-privilege policy.

**44. Có thể log full signed OSS URL không?** Không, URL là bearer capability có thời hạn và có thể bị truy cập lại.

**45. Tại sao IAM/pod role phải tách dev và prod?** Ngăn sandbox dùng production resources và giới hạn blast radius.

**46. Secret file `readOnly` đã ngăn mọi process trong Pod đọc được chưa?** Chưa, cần permission và container isolation.

**47. Có cần triển khai thử khi không có credential thật?** Có, local fake/H2 tests có thể chạy offline.

**48. Sandbox contract tests kiểm điều gì mà unit tests không thể?** IAM/STS/OIDC, KMS mount, JDBC rotation, network/SDK signing và permissions.

**49. Chi phí KMS/STS nên theo dõi gì?** Number of reads/refresh, latency, quota, cache behavior và tác động tới business transactions.

**50. Tiêu chí cấu hình production hoàn thành?** Không có giá trị bí mật trong Git/image/manifest/logs; role/KMS least privilege, refresh/revoke được kiểm, fail closed, vận hành có evidence và budget.

## 41. Tài liệu tham khảo chính thức

Các nguồn sau được dùng để định hướng nội dung, ưu tiên tài liệu **Alibaba Cloud/Spring Boot** được cập nhật trong năm **2026**. Hành vi SDK, Region, KMS/ACK plugin version, quota và chính sách có thể thay đổi. Khi triển khai hãy đối chiếu **phiên bản đang chạy thực tế**, không copy một đoạn code từ phiên bản khác.

1. [Alibaba Cloud SDK V2 — Manage credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default credential provider chain, OIDC roles, ECS instance role, IMDSv2, refresh/caching; cập nhật 21/06/2026.
2. [Alibaba Cloud SDK Java V1 — Manage access credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/credentials) — đối chiếu chain/SDK V1; cập nhật 09/09/2026.
3. [Alibaba Cloud Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — lỗi credentials chain, SDK dependency/timeout; cập nhật 22/10/2026.
4. [Alibaba Cloud SDK V2 Java — Generic SDK integration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — generated clients/OpenAPI configuration và version.
5. [ACK — Use RRSA for pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services) — Pod ServiceAccount/OIDC→STS role, least privilege; cập nhật 13/10/2026.
6. [ACK — ack-pod-identity-webhook](https://www.alibabacloud.com/help/en/ack/product-overview/ack-pod-identity-webhook) — inject OIDC token mounts/environment variables, RRSA automation.
7. [ACK — Import KMS secrets by CSI](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-csi-secrets-store-provider-alibabacloud-to-import-alibaba-cloud-kms-service-credentials) — SecretProviderClass, KMS objectAlias, Secret sync và rotation; cập nhật 21/09/2026.
8. [ACK — Data encryption and secret management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/data-encryption-and-secret-management) — K8s Secrets Base64/etcd, CSI/KMS, RBAC và encryption.
9. [ACK GitOps — Secret management](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/secret-management) — reference KMS vs encrypted secrets in Git, ExternalSecrets/CSI.
10. [ACK — Import KMS secrets for applications](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/security-and-compliance/guidelines-for-importing-alibaba-cloud-kms-credentials-for-applications/) — ack-secret-manager, CSI, KMS Agent integration.
11. [KMS — Secrets Manager Client](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client) — Java SDK V2, ECS/OIDC, caching/secret APIs, rotation-aware retrieval.
12. [KMS — Credentials SDK integration](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-sdk/) — Secrets JDBC client và RDS credential integration.
13. [KMS — Manage ApsaraDB RDS secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-apsaradb-rds-secrets) — single-account vs dual-account managed rotation, availability.
14. [KMS — Getting started with Secrets Manager](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/getting-started-with-secrets-manager) — secret names/versions, access policies.
15. [KMS — KMS Agent overview](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/kms-agent-overview) — cache, local SSRF/token control, TLS/loopback và runtime secret access.
16. [KMS — Deploy KMS Agent in ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/deploy-kms-agent-in-ack-container-environment-to-obtain-credentials) — sidecar with RRSA; cập nhật 18/09/2026.
17. [KMS — Create and use RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets) — quản lý RAM secrets và rotation.
18. [MSE Nacos — Configuration encryption](https://www.alibabacloud.com/help/en/mse/user-guide/create-and-use-encrypted-configurations) — Nacos plaintext mặc định, KMS encryption và client plugin versions; cập nhật 01/09/2026.
19. [MSE Nacos — Configuration management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — Data ID/Group/Namespace, version history/canary/sync.
20. [MSE Nacos — Create a configuration](https://www.alibabacloud.com/help/en/mse/user-guide/create-a-configuration) — non-secret configs, encryption setting, config file sizes.
21. [MSE Nacos — Enable TLS](https://www.alibabacloud.com/help/en/mse/user-guide/enable-tls-for-mse-nacos-instances) — client→server transport encryption.
22. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — property sources, profiles, configtree, environment variables/precedence.
23. [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — sanitization, `show-values`, security requirements.
24. [OSS SDK for Java 2.0](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — credentials providers khác generic OpenAPI SDK V2; kiểm SDK release.
25. [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role) — STS, trust policy và temporary permissions.

### Tổng kết

**Cấu hình mẫu không chứa AccessKey hoặc bí mật** không chỉ là việc thay password thật bằng một placeholder trong YAML. Đó là cách thiết kế toàn bộ **quy trình xây dựng, phát hành và vận hành**: Git chứa safe defaults và references; ACK/ECS có workload identity theo RAM role/STS; KMS/CSI/Secrets Manager Client đưa bí mật vào runtime đúng scope; Spring Boot validate và fail closed; mọi bề mặt log/Actuator/CI/Docker/IaC được kiểm soát.

Với ứng dụng Java tích hợp Alibaba Cloud, lựa chọn **RRSA/ECS instance role**, tránh static credential precedence, hiểu **RDS password rotation và JDBC pool refresh**, tách **Nacos non-secret config khỏi KMS secrets** và kiểm thử không dùng cloud credentials thật là những bước thiết yếu. Hệ thống chỉ được coi là sẵn sàng khi **không có bí mật trong source/image/manifests/logs**, role và secret access được giới hạn, rotate/revoke được chứng minh, và mọi lỗi thiếu quyền hoặc mất secret đều được xử lý an toàn thay vì âm thầm dùng khóa dự phòng.
