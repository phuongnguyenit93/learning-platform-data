# Cấu hình Spring Boot theo môi trường và tài khoản cloud trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Một nền tảng học trực tuyến sử dụng Spring Boot để quản lý khóa học, đơn hàng và tệp media. Developer chạy ứng dụng trên máy cá nhân, QA kiểm thử ở dev/staging, còn production triển khai lên **Elastic Compute Service (ECS)** hoặc **Container Service for Kubernetes (ACK)** trên Alibaba Cloud. Ứng dụng sử dụng **ApsaraDB RDS**, **Object Storage Service (OSS)**, **ApsaraMQ for RocketMQ**, **Microservices Engine (MSE)** và các API quản trị.

Yêu cầu cốt lõi: **một bản JAR/container image chạy trên nhiều môi trường và tài khoản cloud mà không sửa mã nguồn, không lưu khóa truy cập trong repository và không vô tình gọi tài nguyên production từ dev**.

Bài **“Cấu hình Spring Boot theo môi trường và tài khoản cloud”** thuộc chương **Tích hợp dịch vụ trong Java** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung gắn với kiến trúc tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, sự kiện, bảo mật, mở rộng, quan sát và chi phí.

### 1.1. Kết quả học tập

Sau khi học, người học có thể:

1. Phân biệt **Spring profile, tài khoản Alibaba Cloud, region, VPC, runtime identity và resource identity**.
2. Thiết kế **build once, deploy many**: same artifact, environment-specific config.
3. Hiểu thứ tự ưu tiên của **Spring Boot externalized configuration**, profile-specific files, env vars, config import và command-line overrides.
4. Dùng **@ConfigurationProperties** và Bean Validation để kiểm tra cấu hình cloud fail-fast.
5. Sử dụng **ECS instance RAM Role, ACK RRSA/OIDC, STS** và Credentials provider mà không hardcode AccessKey.
6. Cấu hình RDS/JDBC, OSS, RocketMQ và MSE Nacos theo account/region/VPC.
7. Quản **KMS Secrets Manager**, Kubernetes Secret, ConfigMap và config tree với lifecycle/rotation.
8. Triển khai Spring Boot lên ECS/ACK/Function Compute phù hợp, kiểm tra readiness/liveness.
9. Thiết kế cấu hình cho đa tài khoản, cross-account role, disaster recovery và environment promotion.
10. Bảo vệ Actuator, logs, metrics và tránh lộ secrets/PII.
11. Test cả positive/negative cases và chẩn đoán cấu hình sai trước production.
12. Lập budget cho RDS pools, cross-region egress, OSS/MQ, retries và observability.

### 1.2. Phiên bản và phạm vi

- Ví dụ ưu tiên **Spring Boot 3.5.x** trên **Java 17+**. Với Spring Boot 4.x hoặc Spring Cloud Alibaba khác, cần kiểm tra compatibility matrix tại thời điểm triển khai.
- **Spring Cloud Alibaba 2025.1.x** yêu cầu dùng **spring.config.import** khi kết nối Nacos Config; cơ chế **bootstrap.yml** đời cũ không còn được hỗ trợ trong dòng này.
- **Alibaba Cloud Java SDK V2.0 Credentials tool** hỗ trợ ECS instance role và ACK RRSA/OIDC; data-plane OSS/MQ/JDBC có client/permission riêng.
- Không có account, region, ARN, endpoint hoặc secret production nào được mặc định. Ví dụ dùng tên giả và phải thay theo sandbox.
- Một số manifest là khung tham khảo; cần kết nối hạ tầng, image, RAM policies, Secrets và versions hợp lệ mới chạy được.

## 2. Tách môi trường ứng dụng khỏi tài khoản và vùng cloud

| Trục | Ví dụ | Quyết định |
|---|---|---|
| Spring profile | local, dev, staging, prod | Feature flags, logging, timeout, mock/real adapter |
| Alibaba Cloud account | sandbox, nonprod, prod | Billing, quota, RAM/resource boundary |
| Region | cn-hangzhou, ap-southeast-1 | Data residency, availability, endpoint |
| VPC/vSwitch | dev-vpc, prod-vpc | Routing, private RDS/OSS/MQ access |
| Runtime principal | ECS RAM Role, ACK RRSA, STS | Alibaba Cloud OpenAPI permissions |
| Resource identity | RDS instance ID, OSS bucket, MQ topic | Nơi dữ liệu được đọc/ghi |
| Build artifact | JAR checksum/image digest | Version code chạy |
| Config revision | Git SHA, ConfigMap revision, Nacos DataId | Version cấu hình được deploy |

**Spring profile prod không chứng minh app đang dùng tài khoản prod.** Một laptop có thể chạy profile prod nhưng default credentials vẫn thuộc account dev; ngược lại, pod ở staging có thể gắn nhầm RAM role production. Phải kiểm tra **cả config lẫn identity/network** trước khi cho phép side effects.

### 2.1. Kiến trúc build một lần, deploy nhiều môi trường

~~~mermaid
flowchart TD
  SOURCE["Git: code + nonsecret defaults"] --> CI["CI build immutable JAR/image"]
  CI --> D["Dev deployment"]
  CI --> S["Staging deployment"]
  CI --> P["Production deployment"]
  D --> DI["Profile dev + role dev\nVPC/RDS/OSS/MQ dev"]
  S --> SI["Profile staging + role stage\nVPC/RDS/OSS/MQ stage"]
  P --> PI["Profile prod + role prod\nPrivate VPC/RDS/OSS/MQ"]
  PI --> KMS["KMS Secret Manager"]
  PI --> OBS["SLS/ARMS/CloudMonitor"]
~~~

### 2.2. Phân loại thuộc tính

| Nhóm | Ví dụ | Nơi lưu |
|---|---|---|
| Defaults | app name, HTTP port, health policy | application.yml trong Git |
| Environment | service endpoint, region, RDS hostname, OSS bucket | ConfigMap/env/Nacos có access control |
| Runtime identity | RAM Role, OIDC ServiceAccount | ECS/ACK/FC infrastructure/IAM |
| Secrets | RDS password, MQ ACL credentials | KMS/Secrets Manager/controlled secret volume |
| Build versions | JDK, SDK, Boot version | Maven BOM/container image |
| Dynamic toggles | Feature flag, throttling policy | Nacos/ConfigMap với change approval |
| Observability | Metric namespace, log sampling | Config per environment |
| Resource protection | Allowed account/region/bucket/topic | IaC + startup checks + RAM/ACL |

Một hostname RDS nội bộ hoặc VPC ID tuy không phải mật khẩu vẫn là **metadata nhạy cảm**; không phát tán ra public logs, issue trackers hay client HTTP responses.

## 3. Spring Boot externalized configuration

Spring Boot 3.5 cho phép cùng code sử dụng các nguồn: packaged application.yml, profile-specific YAML, external files, operating-system environment, Java system properties, command-line arguments, test properties và **spring.config.import**.

### 3.1. Thứ tự ưu tiên tổng quát

Đối với các property sources phổ biến, ưu tiên tăng dần theo thứ tự:

1. Application default properties do SpringApplication thiết lập.
2. @PropertySource (nạp ở giai đoạn context refresh, có thể quá muộn cho logging/main).
3. **Config Data**: packaged application files, packaged profile files, external application files, external profile files.
4. RandomValuePropertySource.
5. **Operating-system environment variables**.
6. **Java system properties**.
7. JNDI/Servlet sources nếu có.
8. SPRING_APPLICATION_JSON.
9. **Command-line args**.
10. Test-level property sources và devtools settings trong bối cảnh tương ứng.

**Nguồn về sau thường ghi đè nguồn trước**. Còn có chi tiết về **config location groups**, thứ tự profiles/imports và các source bổ sung; phải đọc nguồn và test khi kết hợp nhiều nguồn thay vì tưởng mỗi YAML là một môi trường cô lập.

### 3.2. Quy tắc override

~~~yaml
# application.yml - defaults
spring:
  application:
    name: course-service
server:
  port: 8080
app:
  integration:
    mode: mock
  cloud:
    region: cn-hangzhou
~~~

~~~yaml
# application-prod.yml - environment config
app:
  integration:
    mode: real
  cloud:
    region: ap-southeast-1
~~~

Khi **SPRING_PROFILES_ACTIVE=prod**, profile prod áp dụng các giá trị trên. Nếu deployment truyền **APP_CLOUD_REGION=ap-southeast-5**, env có thể override region. Điều này **không đổi account/permission** của SDK credentials và có thể tạo region mismatch với RDS/OSS.

### 3.3. Relaxed binding cho environment variables

Spring Boot chuẩn hóa property name bằng cách: **thay dấu chấm thành underscore, bỏ dấu gạch ngang và đổi thành uppercase**.

| Canonical property | Environment variable |
|---|---|
| spring.profiles.active | SPRING_PROFILES_ACTIVE |
| server.port | SERVER_PORT |
| spring.datasource.url | SPRING_DATASOURCE_URL |
| app.cloud.region | APP_CLOUD_REGION |
| app.cloud.region-id | APP_CLOUD_REGIONID |
| app.oss.bucket-name | APP_OSS_BUCKETNAME |
| management.server.port | MANAGEMENT_SERVER_PORT |

Đừng mặc định app.cloud.region-id sẽ đọc **APP_CLOUD_REGION_ID**: tên chuẩn là **APP_CLOUD_REGIONID**. Khi có nested maps/lists, relaxed binding có quy tắc khác nữa; hãy kiểm chứng bằng test.

### 3.4. Profile và config import

Spring Boot tự nạp **application-{profile}.yml** khi profile active. Có thể dùng **spring.config.import** để tải file hoặc directory như **configtree:/etc/config/**. Với Nacos 2025.1.x, dùng import theo scheme **nacos:** được starter hỗ trợ.

**Không** dùng profile để mang toàn bộ AccessKey/bucket-secret; hãy để **credentials provider và secret store** hoạt động tại runtime.
## 4. Cấu trúc application.yml và profile-specific files

### 4.1. Cấu trúc nguồn đề xuất

~~~text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
src/test/resources/
  application-test.yml
deployment/
  dev/       # GitOps/ConfigMap, managed separately
  staging/
  prod/
~~~

Đây là **sơ đồ tham khảo**, không phải các tệp được tạo bởi worker. Với tổ chức có security policy chặt, có thể chỉ đóng gói defaults vào JAR, còn mọi endpoint/bucket/topic nằm trong GitOps manifest riêng với quyền truy cập phù hợp.

### 4.2. application.yml chung: không có bí mật

~~~yaml
spring:
  application:
    name: learning-course-service
  profiles:
    default: local

server:
  port: 8080
  shutdown: graceful

management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info

app:
  cloud:
    region: UNCONFIGURED
    account-alias: UNCONFIGURED
  oss:
    enabled: false
    bucket: UNCONFIGURED
  events:
    enabled: false
    topic: UNCONFIGURED
  clients:
    connect-timeout: 3s
    read-timeout: 10s
~~~

**Không bật public Actuator env/configprops**, kể cả show-values đang never; một số metadata như property names/structure vẫn có thể bị lộ. Endpoint prometheus chỉ xuất hiện khi đã thêm registry dependency; không liệt kê nó mặc định nếu chưa cấu hình metrics.

### 4.3. application-local.yml: mock và cô lập

~~~yaml
app:
  cloud:
    region: local
    account-alias: local-only
  oss:
    enabled: false
  events:
    enabled: false

spring:
  datasource:
    url: jdbc:h2:mem:localdb;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password: ""

logging:
  level:
    root: INFO
    com.example.learning: DEBUG
~~~

Ví dụ H2 cần test dependency tương ứng. H2 không có đầy đủ semantics MySQL; với transaction/index/JSON/locking hãy dùng **Testcontainers MySQL** hoặc RDS sandbox, không kết luận production chạy đúng chỉ từ H2.

### 4.4. Dev và staging: real adapters, nonprod identity

~~~yaml
# application-dev.yml
app:
  cloud:
    region: cn-hangzhou
    account-alias: account-dev
  oss:
    enabled: true
    bucket: learning-media-dev-example
  events:
    enabled: true
    topic: learning.dev.course-events
  clients:
    connect-timeout: 2s
    read-timeout: 5s
logging:
  level:
    root: INFO
~~~

~~~yaml
# application-staging.yml
app:
  cloud:
    region: ap-southeast-1
    account-alias: account-staging
  oss:
    enabled: true
    bucket: learning-media-stage-example
  events:
    enabled: true
    topic: learning.stage.course-events
  clients:
    connect-timeout: 3s
    read-timeout: 8s
~~~

Các bucket/topic là **giả định**, không khẳng định có thật. Quyền RAM/ACL/DB của staging tách biệt khỏi production; không dùng chung dữ liệu thật để giảm chi phí.

### 4.5. application-prod.yml: chính sách production

~~~yaml
# application-prod.yml
app:
  cloud:
    region: ap-southeast-1
    account-alias: account-prod
  oss:
    enabled: true
    bucket: learning-media-prod-example
  events:
    enabled: true
    topic: learning.prod.course-events
  clients:
    connect-timeout: 3s
    read-timeout: 10s

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

logging:
  level:
    root: INFO
    org.springframework.security: WARN
~~~

Cần cấm profile local/mock trong production bằng **deployment policy/startup validation**, bởi một default local tiện lợi cho developer không phải control đủ mạnh cho sản xuất.

### 4.6. Cấu hình JDBC qua environment

Không ghi password trong YAML. Spring Boot datasource auto-config có thể nhận các environment vars:

~~~text
SPRING_DATASOURCE_URL=jdbc:mysql://private-rds-host:3306/learning?sslMode=VERIFY_IDENTITY
SPRING_DATASOURCE_USERNAME=<value-from-secret>
SPRING_DATASOURCE_PASSWORD=<value-from-secret>
SPRING_PROFILES_ACTIVE=staging
~~~

Đây là ví dụ **tên biến, không phải lệnh shell**: dấu <value-from-secret> phải do secret injector cung cấp. Chỉ nên dùng TLS VERIFY_IDENTITY khi certificate/hostname hợp lệ; nếu CA private, cấu hình truststore theo hướng dẫn MySQL driver. Việc truyền mật khẩu qua env có thể lộ cho người có quyền đọc process/pod spec; xem mục configtree và KMS để giảm phơi bày.

## 5. @ConfigurationProperties và fail-fast validation

### 5.1. Cấu hình như hợp đồng có kiểu

Sử dụng record với Bean Validation trên Java 17:

~~~java
package com.example.learning.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "app")
public record ApplicationCloudProperties(
    @Valid @NotNull Cloud cloud,
    @Valid @NotNull Oss oss,
    @Valid @NotNull Events events,
    @Valid @NotNull Clients clients) {

    public record Cloud(
        @NotBlank String region,
        @NotBlank String accountAlias) {}

    public record Oss(boolean enabled, String bucket) {}
    public record Events(boolean enabled, String topic) {}

    public record Clients(
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout) {}
}
~~~

Cần dependency **spring-boot-starter-validation** và sử dụng Jakarta Validation đúng dòng Spring Boot 3.x. Record constructor binding được Spring Boot 3.5 hỗ trợ. **@NotBlank** chỉ bảo đảm field không rỗng, không kiểm tra tài nguyên AWS/Alibaba Cloud thực sự tồn tại.

### 5.2. Registration và injection

~~~java
package com.example.learning;

import com.example.learning.config.ApplicationCloudProperties;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(ApplicationCloudProperties.class)
public class LearningApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningApplication.class, args);
    }
}
~~~

~~~java
package com.example.learning.service;

import com.example.learning.config.ApplicationCloudProperties;
import org.springframework.stereotype.Service;

@Service
public class DeploymentInfoService {
    private final ApplicationCloudProperties config;

    public DeploymentInfoService(ApplicationCloudProperties config) {
        this.config = config;
    }

    public String region() {
        return config.cloud().region();
    }
}
~~~

Không serialize toàn config record ra public REST endpoint. Trong production, một số metadata về VPC/endpoint có thể nhạy cảm dù không chứa mật khẩu.

### 5.3. Startup checks liên thuộc tính

Khi cloud integration thật được bật:

1. Region không được là UNCONFIGURED/local.
2. Account alias hợp lệ và khớp deployment inventory; nhưng **alias không chứng minh cloud principal**.
3. OSS enabled → bucket đúng format, nằm trong allowlist môi trường.
4. Event messaging enabled → topic namespace đúng, không publish sang prod từ dev.
5. Datasource bắt buộc → URL VPC/RDS phù hợp, username/password có thật qua secret provider.
6. Timeouts và connection pools có giới hạn SLO.
7. Profile production không dùng mock adapters.
8. Các SDK clients nhận đúng region/endpoints và workload role.

Dùng **custom Bean Validation** hoặc ApplicationRunner validator, chỉ đọc trạng thái và không tạo resource trong preflight. Thực hiện một API Describe kiểm tra identity nếu cần, với timeout và least privilege; không in credentials.

### 5.4. Điều kiện kích hoạt mock/real adapters

~~~java
@Configuration
class MediaIntegrationConfiguration {
    @Bean
    @ConditionalOnProperty(prefix = "app.oss",
        name = "enabled", havingValue = "false", matchIfMissing = true)
    MediaStore mockMediaStore() {
        return new InMemoryMediaStore();
    }

    @Bean
    @ConditionalOnProperty(prefix = "app.oss",
        name = "enabled", havingValue = "true")
    MediaStore cloudMediaStore(OssClientAdapter adapter) {
        return adapter;
    }
}
~~~

Đây chỉ là **trích đoạn**: interfaces/imports/adapter implementation không được khai báo. Production startup guard cần cấm mock mode nếu deployment dự kiến dùng OSS real; tránh trường hợp typo làm “upload thành công” nhưng chỉ tồn tại trong memory của pod.

## 6. Tách cấu hình ứng dụng và cloud identity

~~~mermaid
flowchart LR
  CONFIG["Spring Config\nregion/endpoint/bucket/topic"] --> APP["Spring Boot adapters"]
  ROLE["ECS Role / ACK RRSA\nTemporary STS credentials"] --> SDK["Alibaba OpenAPI SDK V2"]
  APP --> SDK
  SDK --> API["Alibaba Cloud management APIs"]
  APP --> RDS["RDS JDBC\nSQL account/secret"]
  APP --> OSS["OSS product SDK\nBucket policies"]
  APP --> MQ["RocketMQ gRPC\nACL and topic"]
~~~

Cấu hình có hai khả năng sai độc lập:

- **Config đúng, quyền sai:** region/bucket khớp, nhưng RAM role thiếu quyền hoặc MQ ACL bị từ chối.
- **Quyền đúng, config sai:** role có quyền rộng trên account production nhưng profile staging chỉ sai một bucket name, dẫn tới rò dữ liệu cross-environment.

**Không sửa bằng cách cấp FullAccess**, hãy kiểm tra identity, endpoint và resource scope. SDK OpenAPI credentials, SQL database user, RocketMQ client ACL và Kubernetes RBAC là các permission planes khác nhau.
## 7. Alibaba Cloud Credentials Provider và Spring Boot

### 7.1. Chọn identity theo runtime

| Runtime | Nguồn credential | Người chịu trách nhiệm |
|---|---|---|
| Local | Approved STS/profile hoặc mock | Developer/IAM |
| ECS | **Instance RAM Role**, metadata IMDSv2 | Platform/IAM |
| ACK | **RRSA/OIDC** theo ServiceAccount | Cluster platform/IAM |
| Function Compute | Execution role, STS theo runtime | FC/Platform |
| Cross-account | AssumeRole có trust policy, ExternalId nếu cần | Chủ hai accounts |
| CI/CD | Federated identity hoặc short-lived STS | DevOps/Security |
| RocketMQ message client | ACL riêng theo instance/protocol | Messaging owner |
| RDS SQL | Database user, credential manager | DBA |

**Không dùng root AccessKey** trong Spring Boot. Nếu local cần credentials thực, dùng approved profile/STS ngắn hạn; không commit secrets vào application.yml hoặc Docker image.

### 7.2. Default credential chain cho SDK V2

Theo tài liệu Credentials for Java của Alibaba Cloud (2026), provider chain có thể tìm **Java system properties, OS env, OIDC role, shared profile/config, ECS RAM role metadata và CredentialsURI** theo thứ tự của phiên bản đang sử dụng. Nếu môi trường có **ALIBABA_CLOUD_ACCESS_KEY_ID/ALIBABA_CLOUD_ACCESS_KEY_SECRET**, những giá trị ấy có thể được chọn trước role trên ECS/ACK. Vì vậy cần kiểm **nguồn credential** chứ không bao giờ in token.

### 7.3. Java Bean OpenAPI client

~~~java
package com.example.learning.config;

import com.aliyun.teaopenapi.models.Config;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaOpenApiConfiguration {
    @Bean
    com.aliyun.credentials.Client credentialClient() throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    com.aliyun.ecs20140526.Client ecsClient(
            com.aliyun.credentials.Client credentials,
            ApplicationCloudProperties settings) throws Exception {
        Config sdk = new Config()
            .setCredential(credentials)
            .setRegionId(settings.cloud().region());
        return new com.aliyun.ecs20140526.Client(sdk);
    }
}
~~~

Ví dụ cần dependency **com.aliyun:ecs20140526** và **credentials-java/tea-openapi** phiên bản tương thích. Product SDK có thể resolve endpoint từ RegionId khi hỗ trợ; production cần xác nhận endpoint và VPC network, hoặc cung cấp endpoint tường minh qua config có kiểm soát. **Không dùng Bean ECS** để SELECT dữ liệu trong RDS hoặc produce RocketMQ message.

### 7.4. Config không thay cho permission

- RegionId/Endpoint là **địa chỉ và vùng** gọi API.
- Credential provider là **danh tính** ký request.
- RAM policies là **quyền cho action/resource**.
- VPC/SG/network là **khả năng kết nối**.
- OSS bucket/DB user/RocketMQ ACL là **quyền data-plane** riêng.

Client khởi tạo thành công chưa chứng minh role có ecs:DescribeInstances; một lệnh read-only sandbox mới là test hợp lệ.

## 8. Spring Boot trên ECS: RAM Role và systemd

### 8.1. Dòng nhận credentials

~~~mermaid
sequenceDiagram
  participant A as Spring Boot ECS
  participant C as Credentials tool
  participant M as IMDSv2
  participant API as Alibaba OpenAPI
  A->>C: Get credentials
  C->>M: Fetch RAM role session
  M-->>C: Temporary credentials
  C-->>A: Credentials provider
  A->>API: Signed DescribeInstances
  API-->>A: Response or permission denied
~~~

Tránh viết custom IMDS crawler hoặc lưu STS token vào file plaintext nếu SDK đã có provider hỗ trợ refresh. Nên vô hiệu fallback IMDSv1 khi tương thích, bảo vệ metadata khỏi SSRF và untrusted processes.

### 8.2. Runbook cấp cấu hình trên ECS

1. IAM owner tạo ECS RAM Role với trust phù hợp.
2. Cấp chính xác actions cần thiết, ví dụ ecs:DescribeInstances.
3. Gắn role vào ECS instance của account/môi trường phù hợp.
4. Truyền SPRING_PROFILES_ACTIVE, APP_CLOUD_REGION, resource identifiers qua deployment mechanism.
5. Cấu hình VPC/private DNS và HTTPS endpoint được product hỗ trợ.
6. Cấp RDS credentials riêng qua secret manager/mounted files.
7. Khởi chạy JAR không chạy dưới root.
8. Kiểm tra read-only API call, private DB connection và quyền âm tính.
9. Theo dõi STS refresh/expiration và on-call logs; không log credentials.

### 8.3. systemd unit minh họa

~~~ini
[Unit]
Description=Learning Course Spring Boot
After=network-online.target
Wants=network-online.target

[Service]
User=courseapp
WorkingDirectory=/opt/learning
Environment=SPRING_PROFILES_ACTIVE=prod
Environment=APP_CLOUD_REGION=ap-southeast-1
Environment=APP_CLOUD_ACCOUNTALIAS=account-prod
Environment=JAVA_TOOL_OPTIONS=-XX:MaxRAMPercentage=70.0
ExecStart=/usr/bin/java -jar /opt/learning/course-service.jar
Restart=on-failure
RestartSec=10
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

Đây chỉ là **ví dụ cấu hình** không có file/unit thật được tạo. APP_CLOUD_ACCOUNTALIAS là env key theo relaxed binding cho app.cloud.account-alias. systemd unit tuyệt đối không lưu AccessKey, DB password hoặc RocketMQ ACL secret. Service account OS có quyền tối thiểu và filesystem permissions thích hợp.
## 9. Spring Boot trên ACK: ServiceAccount, RRSA và config injection

### 9.1. RRSA/OIDC thay cho AccessKey tĩnh

**RAM Roles for Service Accounts (RRSA)** cho phép pod dùng OIDC token được mount theo Kubernetes ServiceAccount. Alibaba Cloud Credentials tool trao đổi OIDC token qua **STS AssumeRoleWithOIDC** để lấy credentials tạm với RAM role riêng theo workload. Cơ chế này yêu cầu **cluster/ServiceAccount/RAM trust** được thiết lập bởi platform team.

~~~mermaid
flowchart LR
  POD["ACK Pod\ncourse-service"] --> TOKEN["Projected OIDC token"]
  TOKEN --> CRED["Credentials tool\noidc_role_arn"]
  CRED --> STS["STS AssumeRoleWithOIDC"]
  STS --> ROLE["Temporary RAM credentials"]
  ROLE --> ECS["ECS/OpenAPI and compatible product SDKs"]
~~~

Các tên biến thông dụng:

~~~text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
~~~

**Không hardcode hoặc tự tạo token OIDC**. Token được cấp/phân phối bởi Kubernetes và RRSA; trust policy phải giới hạn OIDC issuer, namespace, ServiceAccount, audience/subject claims thích hợp. Đừng dùng chung RAM role full-access cho toàn namespace.

### 9.2. Kubernetes ServiceAccount tối giản

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: course-service
  namespace: learning-prod
~~~

**Đây chưa phải một thiết lập RRSA hoàn chỉnh.** Admin phải bật RRSA cho ACK cluster, khai báo OIDC trust, liên kết RAM Role với ServiceAccount theo cơ chế phiên bản ACK và xác nhận projected token/envs; không copy một annotation tùy đoán. Phần Deployment sẽ tham chiếu ServiceAccount đã được cấu hình đúng.

### 9.3. Kubernetes RBAC khác RAM/SQL/MQ

- Kubernetes RBAC quyết định API calls với Kubernetes resources.
- RAM Role/STS quyết định Alibaba Cloud OpenAPI permissions.
- RDS user quyết định SQL grants.
- OSS bucket policies/STS quyết định object access.
- RocketMQ instance ACL quyết định publish/subscribe.
- KMS secret permission quyết định secret nào được giải mã.

Cấp Kubernetes cluster-admin cho pod **không giải quyết** OSS 403; nó chỉ làm tăng nguy cơ bảo mật.

### 9.4. Cấu hình đa tài khoản trong một Pod

Không đổi process-wide ALIBABA_CLOUD_ROLE_ARN giữa các threads. Nếu ứng dụng thật sự phải gọi hai accounts, dùng **các provider/clients riêng** với explicit cross-account AssumeRole, hoặc tách service gateway. Ghi account target trong operation ledger, giới hạn role trust theo account/workload, không dùng một wildcard policy.

## 10. Function Compute, local dev và CI/CD

### 10.1. Function Compute

Spring Boot có thể chạy trên **Function Compute** khi runtime/container phù hợp, với **function execution role** và env settings. Cần kiểm startup/cold start, timeout, memory, concurrent invocations, VPC ENI/network path, RDS connection pool và secret injection. Dùng STS/role runtime thay vì copy metadata flow của ECS hoặc nhúng root AccessKey.

### 10.2. Local laptop

- Mặc định profile local dùng mock adapters/test DB.
- Nếu cần cloud thật, dùng sandbox account và session STS hoặc approved shared profile.
- Không lưu secret trong application-local.yml hoặc scripts commit.
- Không kết nối RDS production trực tiếp từ máy developer.
- Dùng MySQL Testcontainers cho integration test về transaction và charset, không chỉ H2.
- Vùng/endpoint sandbox phải được xác minh bằng portal/API docs.

### 10.3. CI/CD pipelines

**Build identity** không nhất thiết cần quyền cloud. **Deploy identity** có quyền cập nhật đúng environment resources. **Runtime identity** chỉ có quyền app cần sau khi deploy. Tách ba roles này để một lỗ hổng runtime không tự cho phép thay deployment hoặc IAM.

Nếu CI dùng OIDC federation/AssumeRole, giới hạn repo, branch, environment, role session duration và audit; tránh lưu long-term AK trong pipeline variables. Đưa **image digest, config revision, RAM role ARN, region và approval ID** vào release record, không đưa secret values.

## 11. Đa account và đa region: client configuration strategy

### 11.1. Đừng coi account alias là chứng thực

Ví dụ app có:

~~~yaml
app:
  cloud:
    account-alias: account-prod
    region: ap-southeast-1
~~~

Điều này chỉ là **metadata của ứng dụng**. Nó không thay đổi principal mà Credentials tool đang dùng. Để enforce account boundary, platform thiết lập IAM trust/resource policies, có thể kiểm identity read-only theo API đã cấp quyền hoặc đối chiếu role binding từ deployment metadata.

### 11.2. Tách client theo product, region và principal

~~~mermaid
flowchart TD
  APP["Course Service"] --> ROUTE["Cloud client registry\nproduct + region + principal"]
  ROUTE --> A["ECS reader\naccount A / region A / role A"]
  ROUTE --> B["OSS writer\naccount A / region A / role A"]
  ROUTE --> C["ECS reader\naccount B / region B / role B"]
  A --> AUDIT["SLS/ActionTrail\naccount + operation + requestId"]
  B --> AUDIT
  C --> AUDIT
~~~

Với ứng dụng đa region, một singleton ECS Client cấu hình region A không tự chuyển sang region B khi một method nhận resource ID của B. Tạo client theo key **product/region/credential provider/endpoint** và có bounded cache/lifecycle; không chia sẻ mutable Config/Request giữa threads.

### 11.3. Kịch bản cross-account

**Account A** chứa API ứng dụng, **Account B** chứa bucket OSS được chia sẻ. Cách tiếp cận:

1. Chủ B tạo role chỉ được đọc prefix cần thiết của bucket (hoặc bucket policy phù hợp).
2. Trust policy cho principal/role của A được AssumeRole trong phạm vi được duyệt.
3. A sử dụng **STS AssumeRole** có session duration ngắn, external ID khi business yêu cầu.
4. OSS client dành riêng B sử dụng temporary credentials và endpoint đúng bucket region.
5. Ghi audit role sessions, object operations, errors; không lưu long-term key của B trong A.
6. Cấm fallback sang role production-wide nếu AssumeRole thất bại.
7. Thử deny đối với bucket/prefix không được phép.

Tránh một cross-account role vừa có OSS FullAccess vừa có RAM FullAccess, vì rủi ro lan từ một ứng dụng sang toàn account.

### 11.4. DR/failover phải đổi nhiều thành phần, không chỉ RegionId

Nếu region A mất khả dụng, không đơn giản đặt APP_CLOUD_REGION=region-B. Cần đối chiếu:

- RDS replica promotion và quyền ghi.
- OSS replication/synchronization, object versions, bucket names.
- RocketMQ topic/consumer group progress và duplicate delivery.
- DNS/MSE service discovery, API Gateway/ALB.
- STS role trust/resource permissions, KMS key region.
- Data residency, billing, cross-region egress và failover SLO.
- Trạng thái các Saga/workflows chưa hoàn tất.

Một cấu hình sai có thể ghi traffic mới sang region B trong khi app vẫn query RDS của A, tạo split brain. Failover phải là **runbook có kiểm tra dữ liệu và rollback**, không phải chỉnh profile ngẫu nhiên.

## 12. Region, endpoint, TLS và VPC cho Spring Cloud adapters

### 12.1. Cấu hình product region khác endpoint

| Giá trị | Ví dụ | Chức năng |
|---|---|---|
| Region | ap-southeast-1 | Vị trí logic resource |
| ECS OpenAPI endpoint | Xác minh trên API portal | API management host |
| OSS endpoint | Region/bucket-specific OSS host | Object data operations |
| RDS endpoint | Private MySQL connection string | SQL connection |
| RocketMQ endpoint | gRPC/Remoting theo instance | Broker transport |
| MSE Nacos endpoint | Private namespace/instance endpoint | Discovery/config data |
| KMS endpoint | Theo secret's region | Secret reads |
| VPC/vSwitch | Account+region scoped | Routing and SG |

Không lấy endpoint ECS để gọi OSS data plane hoặc MySQL. Nếu SDK có automatic resolver theo RegionId, chỉ dùng khi product/region hỗ trợ; với private endpoint cần kiểm network mode.

### 12.2. Tại sao kết nối từ ECS được nhưng từ ACK thất bại?

- Pod chạy ở namespace/cluster/network policy không cho egress.
- DNS resolver khác VPC ECS.
- ACK cluster/vSwitch không đủ IP hoặc wrong Security Group.
- RDS whitelist cho ECS SG nhưng chưa cho ACK node/pod path.
- NAT/proxy thiếu route hoặc blocked TLS.
- Credentials trên ECS lấy được qua IMDS nhưng pod RRSA chưa có OIDC trust.
- Endpoint chọn public trong khi app chỉ có private VPC route.

**Không sửa bằng cách mở 0.0.0.0/0, tắt TLS verification hoặc cấp Admin role**. Debug theo tầng DNS → TCP/TLS → authentication → authorization → operation/region.

### 12.3. Connection pool và client lifecycle

Tạo Alibaba OpenAPI Client theo region/identity và reuse. Datasource HikariCP của Spring cần được cấu hình theo **DB max connections và số replicas**, không dựa vào số CPU đơn lẻ. Ví dụ 10 replicas × pool 20 = tối đa **200 DB connections**, chưa tính jobs/other services. ACK HPA scale lên 50 replicas có thể tạo **1.000 connections**, gây quá tải RDS dù code không đổi.

Các SDK OSS, RocketMQ có lifecycle riêng: OSSClient đóng theo contract, RocketMQ producer/consumer phải close khi shutdown; không tạo mới mỗi HTTP request.
## 13. Cấu hình RDS/MySQL theo môi trường

### 13.1. Không nhầm management API và SQL data plane

Alibaba Cloud RDS OpenAPI dùng để quản instance, backup, whitelist, parameters; **Spring JDBC/JPA/MyBatis** dùng **database user/password và JDBC URL** để SELECT/INSERT/UPDATE business tables. RAM role được quyền DescribeDBInstances không cấp quyền SQL SELECT.

### 13.2. Cấu hình connection pool

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 5000
      validation-timeout: 3000
      max-lifetime: 1700000
  jpa:
    open-in-view: false
~~~

**Connection pool values là ví dụ**: phải tính từ max_connections thực của RDS, tổng replicas, số workers và transaction duration. MySQL driver TLS phải xác minh server certificate/hostname theo account truststore; không đặt useSSL=false cho production chỉ vì handshake fail. **RDS password không nằm trong YAML**; cung cấp bằng secret provider hoặc file mount được application binding.

### 13.3. Cấu hình môi trường cho DB

| Environment | Host | User | Policy |
|---|---|---|---|
| Local | Testcontainers hoặc local MySQL | local lab account | No production network |
| Dev | Private RDS dev | DB user read/write trong schema dev | TTL/lab cleanup |
| Staging | Private RDS staging | Separate DB role | Sanitized data |
| Prod | Private RDS production | Least-privileged DB principal | TLS, backup, rotation, audit |

RDS username/password có thể được **KMS Secrets Manager** quản lý. Đối với secrets đổi định kỳ, cần hiểu **Spring Boot có tải lại giá trị hay không**. Mount secret volume được cập nhật không tự bắt Hikari tạo kết nối mới với password mới; phải tích hợp refresh/connection recreation hoặc rolling restart theo runbook. Luôn chuẩn bị overlap window và retry khi chuyển credential.

### 13.4. Database schema và migrations

**Flyway/Liquibase** có thể dùng để quản schema, nhưng **migration identity** nên khác runtime DML user; một app service không cần quyền DROP toàn schema. Khi nhiều replicas khởi động đồng thời, migrate theo release job có khóa/approval; không tăng startup timeout vô hạn để chữa deadlock migration. Dùng staging có schema tương ứng để thử changes trước.

### 13.5. Dấu hiệu lỗi quan trọng

- **Access denied for user**: DB grants/password sai, không phải RAM ECS permission.
- **Communications link failure**: DNS/VPC/SG/port/TLS.
- **Too many connections**: pool × replicas vượt DB limit.
- **Unknown database/table**: schema/migration/connection URL sai.
- **Data truncation/charset**: DB collation/driver mismatch.
- **Rotated password, old connections working**: credential reload chưa được xử lý.

## 14. OSS: bucket, endpoint, policy và SDK config

### 14.1. Những gì profile nên chọn

~~~yaml
app:
  oss:
    enabled: true
    bucket: learning-media-prod-example
    prefix: course-uploads/
    endpoint-type: private
~~~

**Bucket là định danh global trong phạm vi OSS naming rules**, có region cố định và policy riêng; không nên suy bucket region từ Spring profile nếu bucket do team khác sở hữu. OSS data-plane **OSS Java SDK V2** có client/config riêng, không nhận mọi Tea OpenAPI config như ECS.

### 14.2. Cấu hình OSS adapter

Một adapter nên được xây dựng từ:

1. **Bucket/RegionId** trong strongly typed ApplicationCloudProperties.
2. **Credentials provider** được OSS V2 support (workload role/STS khi tương thích), không hardcode AK.
3. **Endpoint mode** (public/intranet/accelerate) được tài liệu OSS cho bucket đó hỗ trợ.
4. **Upload prefix**, content type validation, size limits và encryption policy.
5. **Timeout/retry** phù hợp PutObject/Multipart semantics.
6. **Private ACL** và signed URL TTL/method constraints nếu có download.
7. Object key chứa **business ID hoặc unique upload ID**, chống ghi đè do môi trường khác.
8. ETag/checksum/version ID nếu muốn đối chiếu sau retry.

### 14.3. Cross-account OSS và risk

Không dùng role production FullAccess để “đọc bucket từ account khác”. Chủ bucket cấp resource policy hoặc AssumeRole đúng prefix, có kiểm tra principal/tenant. Không dùng public-read bucket để giải quyết lỗi permission từ ECS/ACK. Nếu sử dụng **signed URL**, URL là một bearer capability có thời hạn; không lưu nguyên URL vào logs/SLS hoặc trả qua endpoint thiếu authorization.

### 14.4. Ví dụ quy ước object key

~~~text
learning-media-dev-example:
  dev/course-991/upload-uuid-123/source.mp4

learning-media-prod-example:
  prod/course-991/upload-uuid-987/source.mp4
~~~

Không nên trông chờ tiền tố dev/prod trong **cùng bucket production** thay thế isolation account/bucket policies. Nếu cần dùng chung account vì lý do tài chính, ít nhất phải tách bucket/prefix, RAM identities và có audit chặt; risk acceptance phải được phê duyệt.

## 15. ApsaraMQ và Spring Boot: data-plane khác control-plane

### 15.1. Chọn client theo giao thức

| Mục tiêu | Client Java | Phân quyền |
|---|---|---|
| RocketMQ 5.x gửi/nhận message | rocketmq-client-java gRPC hoặc Spring starter đúng version | Instance ACL user, topic/group |
| RocketMQ tạo topic/group | Alibaba Cloud OpenAPI SDK đúng product API version | RAM management actions |
| ApsaraMQ Kafka publish/consume | Apache Kafka client | SASL/TLS, Kafka topic/group |
| ApsaraMQ RabbitMQ publish/consume | AMQP Java client | vhost/exchange/queue |
| EventBridge publish event | EventBridge API/SDK | RAM/EventBus rule permissions |

**Spring Cloud Alibaba starter version không đồng nghĩa SDK RocketMQ protocol version.** Chọn dependency/version từ compatibility guide của instance và Spring Boot/Spring Cloud đang dùng; không trộn gRPC client sample với Remoting endpoint.

### 15.2. Cấu hình tách biệt topic và secrets

~~~yaml
app:
  events:
    enabled: true
    topic: learning.prod.course-events
    consumer-group: course-indexer-prod
    publish-timeout: 5s
    max-in-flight: 200
~~~

Topic/group không phải credentials. RocketMQ 5.x có thể có RAM OpenAPI permission cho quản trị instance và **instance-level client ACL** cho app messaging; phải cấp riêng. Secret client ACL thuộc **KMS/secret mount**, không thuộc application-prod.yml.

### 15.3. Vì sao profile sai làm mất hoặc trùng event?

Nếu profile staging vô tình publish vào topic prod:

- Consumer production có thể xử lý event giả như đơn hàng thật.
- Dedupe theo event ID không cứu được event có ID mới hợp lệ nhưng sai tenant.
- Retention/DLQ có thể lưu dữ liệu staging chứa test PII.
- Bill và metrics production sai.

Biện pháp: **account isolation, topic naming allowlist, producer ACL, validation tenant/environment trong envelope và automated negative tests**. Không coi prefix topic là hàng rào bảo mật duy nhất.

### 15.4. Retry, DLQ và graceful shutdown

- Producer ACK không chứng minh mọi downstream consumers đã xử lý.
- Consumer ACK/commit chỉ sau khi business side effect đã **COMMIT**.
- Retry phải bounded/backoff, có idempotency key.
- RocketMQ 5.x DLQ retention phải được cấu hình theo consumer group và đúng protocol.
- Spring Boot shutdown phải close producer/consumer, dừng nhận events mới và drain tasks trong deadline.
- Khi scale ACK, theo dõi consumer group rebalancing, message lag, in-flight và DB pool.
- Tránh “sửa” lag bằng cách reset consumer offset tới latest trong topic thanh toán/đơn hàng.

### 15.5. Config thay đổi có cần restart message client?

Có. Nhiều SDK tạo connection/subscription tại startup. Nếu Nacos cập nhật topic/consumer group trong runtime mà client không được rebuild an toàn, app có thể giữ subscription cũ hoặc tạo consumer trùng. Đối với **topic/group/credentials/endpoint**, ưu tiên **immutable config + rolling restart** theo playbook; chỉ hot refresh khi implementation được test atomic swap và khả năng drain.

## 16. MSE Nacos và Spring Cloud Alibaba Config

### 16.1. Khi nào cần config server?

Khi nhiều services/cụm cần quản cấu hình tập trung (service discovery, namespace/group, nonsecret feature flags, một số settings thay đổi thường xuyên), **MSE Nacos** có thể giúp. Nhưng không bắt buộc mọi ứng dụng Spring Boot phải có Nacos; với số ít services, **GitOps + Kubernetes ConfigMap + KMS** có thể đơn giản hơn.

### 16.2. Lưu ý phiên bản 2025.x

Theo **Spring Cloud Alibaba Nacos Advanced Guide 2025.x**:

- 2025.1.x **không còn hỗ trợ bootstrap.yml/bootstrap.properties** để tích hợp Nacos.
- Dùng **spring.config.import** để nạp Nacos Config.
- Nếu có starter Nacos Config mà thiếu import entry, có thể nhận lỗi **The spring.config.import property is missing a nacos: entry**.
- Với 2025.x, compatibility của Spring Boot/Spring Cloud/Nacos server cần kiểm trong **release train matrix**.
- Public/default namespace và version Nacos Server có ràng buộc; tài liệu 2025.0.x yêu cầu nâng Nacos Server 3.x cho trường hợp namespace public/empty.
- Nacos health indicators có thể disabled mặc định; không tự giả định endpoint health bao gồm Nacos.

### 16.3. Ví dụ import từ Nacos

~~~yaml
spring:
  application:
    name: course-service
  cloud:
    nacos:
      config:
        server-addr: mse-nacos-private.example.invalid:8848
        group: COURSE_SERVICE
  config:
    import:
      - nacos:course-service.yml?group=COURSE_SERVICE
~~~

**example.invalid** là tên giả không thể kết nối. Thay bằng **private MSE Nacos endpoint** được cấp trong region/VPC. Nếu muốn optional ở local, dùng riêng local profile với **optional:nacos:...** hoặc không thêm Nacos starter; không để prod lặng lẽ bỏ qua config server lỗi mà dùng cấu hình thiếu.

### 16.4. Namespace/Group/DataId và account boundary

- **Namespace:** cách phân tách bộ config trong Nacos, không thay IAM account isolation.
- **Group:** phân loại/ownership config, ví dụ COURSE_SERVICE.
- **DataId:** tài liệu cấu hình được import.
- **MSE instance:** dịch vụ/endpoint thật, phải nằm trong network/role policy.
- **RBAC/auth:** giới hạn ai đọc/sửa DataId.
- **Config revision:** lưu trong change/audit record và rollback.

Không dùng namespace prod chung với dev rồi chỉ hy vọng DataId có chữ prod. Config editing permissions phải tách; nếu key thay đổi khi production đang chạy, cần có approval/rollout control.

### 16.5. Dynamic refresh có giới hạn

Có thể dùng Nacos config refresh cho flag và timeout ít rủi ro, nhưng **DB password, RocketMQ endpoint/group, cloud region và RAM role** có lifecycle bên ngoài Spring bean. Không tự giả định thay giá trị trong Nacos làm tất cả clients, pools, producer/consumer và STS provider thay đổi đúng. Với settings nhạy cảm, dùng **rollout/rolling restart** hoặc code hot-swap đã kiểm thử, audit thay đổi và rollback.

### 16.6. Xác thực MSE Nacos

MSE Nacos có các cách auth/encryption theo edition/client extension. Cần chọn client và extension theo docs hiện hành, áp least privilege; không dùng default admin username/password trong repository. Không mở public Nacos endpoint chỉ để local kết nối; ưu tiên VPN/bastion/private routes và temporary credentials.
## 17. KMS Secrets Manager, Kubernetes Secrets và Spring configtree

### 17.1. Đâu là nguồn sự thật cho secret?

**KMS Secrets Manager** quản các secrets như database password, API tokens và client credentials. Trong ACK, plugin **ack-secret-manager** có thể đồng bộ từ KMS thành **Kubernetes Secret**, sau đó pod mount thành tệp hoặc expose biến môi trường. Điều này không đồng nghĩa K8s Secret hoàn toàn vô hình: người có quyền đọc Secret tại cluster vẫn có khả năng lấy plaintext. Cần RBAC, KMS encryption-at-rest, audit và namespace isolation.

~~~mermaid
flowchart TD
    OWNER["DBA / Security\nrotate credential"] --> KMS["KMS Secrets Manager"]
    KMS --> PLUGIN["ack-secret-manager\nExternalSecret sync"]
    PLUGIN --> K8S["Kubernetes Secret\nnamespace learning-prod"]
    K8S --> VOL["Read-only secret volume"]
    VOL --> SPRING["Spring Boot configtree\nloaded during startup"]
    SPRING --> POOL["HikariCP JDBC connections"]
    OWNER --> ROLL["Credential rotation runbook\nrollout/rebuild pool"]
    ROLL --> SPRING
~~~

### 17.2. ConfigTree import trong Spring Boot

Spring Boot 3.5 hỗ trợ **spring.config.import=configtree:/path/**. Mỗi file trong directory trở thành một property với tên bằng filename và giá trị là nội dung file.

Giả sử pod mount:

~~~text
/etc/learning/secrets/
  spring.datasource.username
  spring.datasource.password
~~~

Cấu hình:

~~~yaml
# Ví dụ đặt trong application-prod.yml
spring:
  config:
    import:
      - configtree:/etc/learning/secrets/
~~~

Không dùng **optional:** cho bắt buộc có secrets ở production; thiếu volume phải **fail startup** thay vì vô tình fallback sang local credentials. Nếu app còn dùng Nacos và configtree, cần **khai báo cả hai imports có chủ đích** theo thứ tự/precedence test được, tránh environment SPRING_CONFIG_IMPORT vô tình ghi đè toàn bộ danh sách.

### 17.3. ConfigMap không phải Secret

ConfigMap thường chứa region, bucket, topic, feature flags, timeouts, client endpoint type. Secret chứa DB password, MQ credentials, external API tokens. **Không encode Base64 password trong ConfigMap** và gọi đó là mã hóa; Kubernetes Secret values ở manifest cũng là Base64 representation, không phải bí mật được bảo vệ nếu ai đọc được manifest.

### 17.4. Ví dụ ConfigMap nonsecret

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: course-service-config
  namespace: learning-prod
data:
  SPRING_PROFILES_ACTIVE: prod
  APP_CLOUD_REGION: ap-southeast-1
  APP_CLOUD_ACCOUNTALIAS: account-prod
  APP_OSS_BUCKET: learning-media-prod-example
  APP_EVENTS_TOPIC: learning.prod.course-events
  SPRING_DATASOURCE_URL: jdbc:mysql://rds-private.example.invalid:3306/learning?sslMode=VERIFY_IDENTITY
~~~

**Tên private.example.invalid là placeholder**, không trỏ RDS thật. ConfigMap chứa URL database nhưng không có password. Nếu hostname nội bộ thuộc thông tin hạn chế thì quyền read ConfigMap/Deployment phải phù hợp.

### 17.5. Secret đã có, được KMS sync hoặc admin tạo an toàn

Khi plugin KMS sync thành Secret **course-db-credentials**, các key có thể là:

~~~text
spring.datasource.username
spring.datasource.password
~~~

Kubernetes Secret này cần được provision bởi **ack-secret-manager/ExternalSecret** hoặc quy trình IAM được phê duyệt. Không tạo một YAML chứa secret value thật trong source repository. Plugin có thể đồng bộ theo polling interval, nhưng **Spring Boot configtree đọc khi khởi động không tự tạo lại Hikari pool** nếu file đổi; với password rotation cần rollout/reload policy.

### 17.6. Rotation runbook

1. DBA/Security tạo credential mới hoặc dùng dual-user window nếu DB hỗ trợ.
2. Xác nhận KMS secret version và IAM access, không ghi plaintext vào ticket.
3. Đồng bộ secret xuống namespace đúng, kiểm Secret resource version/age, không dump body.
4. Rolling restart pod hoặc kích hoạt refresh/pool recreation đã kiểm thử.
5. Kiểm thử new JDBC connections có quyền đúng, không gián đoạn giao dịch.
6. Thu hồi secret cũ sau grace period và xác nhận không còn clients cũ.
7. Theo dõi RDS access-denied/errors, Hikari pool reconnect, request error budget.
8. Audit, update runbook và rollback khi cần.

**Không đổi DB password một nhát rồi giả định mọi long-lived connection đã dùng credential mới**; một số connection đang mở vẫn hoạt động cho tới khi reconnect, sau đó có thể lỗi hàng loạt.

## 18. ACK Deployment: inject cấu hình mà không rebuild image

### 18.1. Manifest minh họa

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: course-service
  namespace: learning-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: course-service
  template:
    metadata:
      labels:
        app: course-service
      annotations:
        rollout-config-revision: "example-revision-001"
    spec:
      serviceAccountName: course-service
      terminationGracePeriodSeconds: 45
      containers:
        - name: course-service
          image: registry.example.invalid/learning/course-service@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: course-service-config
          volumeMounts:
            - name: db-secret-volume
              mountPath: /etc/learning/secrets
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 20
            periodSeconds: 20
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 5
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
      volumes:
        - name: db-secret-volume
          secret:
            secretName: course-db-credentials
~~~

**Đây không phải manifest apply-ready:** image digest là placeholder không hợp lệ, role RRSA phải được cấu hình riêng, các resources/ConfigMap/Secret phải tồn tại, actuator dependency và health endpoints phải được bật. Secret file keys phải tương thích **Spring configtree**. VPC/SG/NetworkPolicy/DNS cũng phải sẵn sàng.

### 18.2. Tại sao mount Secret thay vì environment variables?

- Với **Secret volume**, operator có thể cập nhật file trên node sau sync; nhưng **ứng dụng vẫn cần reload/restart** để đọc lại theo lifecycle.
- Với **secretKeyRef env**, giá trị được inject khi process start và không tự thay đổi khi K8s Secret được cập nhật.
- Environment variables có thể bị lộ qua debug process, crash dumps hoặc người có quyền đọc pod metadata/exec.
- Volume permissions, runAsUser, fsGroup, readOnlyRootFilesystem và K8s RBAC giúp hạn chế truy cập.

Không nên quảng bá Secret volume là hoàn toàn an toàn hơn trong mọi điều kiện: pod bị compromise vẫn có thể đọc secrets mà pod được phép dùng.

### 18.3. Rollout khi ConfigMap thay đổi

**ConfigMap envFrom** được đọc khi container start; sửa ConfigMap không làm JVM tự nhận giá trị mới. Dùng GitOps controller/Helm checksum annotation hoặc rollout restart có kiểm soát để tạo Pod mới. Khi chạy 3 replicas, giữ rolling strategy, readiness và maxUnavailable phù hợp để không cắt toàn bộ traffic. **Đừng dùng restart pod hàng loạt** nếu RocketMQ consumers đang có inflight business messages.

### 18.4. Cấu hình port/probes nhất quán

Nếu đặt MANAGEMENT_SERVER_PORT riêng, Kubernetes probes phải trỏ đúng management port. Nếu liveness phụ thuộc trực tiếp RDS, một outage RDS có thể làm **toàn bộ pods restart đồng loạt**, tạo storm; readiness có thể phản ánh khả năng phục vụ traffic, còn liveness chỉ nên phản ánh app process không thể phục hồi. Với Spring Boot Actuator probes, kiểm tra health groups và security exposure.

### 18.5. Server-side policy và resource isolation

- Chỉ những namespace/service accounts được phép mới đọc Secret.
- OIDC role trust giới hạn namespace/SA và policy.
- Container không privileged, root filesystem read-only khi có thể.
- Secret volume mount readOnly, files không được log.
- NetworkPolicy/SG chỉ cho pod kết nối những RDS/MQ/OSS endpoints cần.
- Image pin digest thay vì latest để rollout/rollback tái lập.
- HPA không làm RDS connection pool vượt max_connections.
- Pod graceful shutdown đóng MQ consumer/publisher và DB connections.

## 19. Tự động hóa release: kiểm soát config promotion và rollback

### 19.1. Build once, promote artifact

~~~mermaid
flowchart LR
  GIT["Source Git SHA"] --> BUILD["CI build + SBOM\nimmutable image digest"]
  BUILD --> DEV["Dev deployment\nconfig revision D"]
  DEV --> TEST["Automated tests"]
  TEST --> STAGE["Staging deployment\nconfig revision S"]
  STAGE --> APPROVE["Production approval"]
  APPROVE --> PROD["Production deployment\nconfig revision P"]
  PROD --> OBS["SLO monitoring\nrollback decision"]
~~~

Code và config có version riêng. Báo cáo release nên chứa:

| Thành phần | Ví dụ |
|---|---|
| Source commit | git SHA |
| JAR/image | SHA-256 digest |
| Spring Boot version | Đã pin và test |
| Active profile | prod |
| ConfigMap revision | GitOps commit |
| Nacos DataId/version | Release artifact/digest |
| RAM role binding | ARN hoặc logical role ref, không secret |
| Account/region | Approved inventory mapping |
| KMS secret name/version | Reference only |
| DB migration version | Flyway/Liquibase record |
| Approval ticket | Change ID |
| Rollback plan | Previous image/config/DB compat |

### 19.2. CI gate cần có

1. Maven dependency and vulnerability scanning.
2. Unit tests cho @ConfigurationProperties.
3. YAML/Kubernetes schema validation trong CI pipeline.
4. Không có keys/passwords trong Git/image/logs.
5. Account/region/bucket/topic allowlist check.
6. Cloud role least-privilege policies và RRSA trust check.
7. Dry-run/Kubernetes diff trên đúng cluster.
8. Negative tests bảo đảm dev không dùng prod resources.
9. Deployment strategy, drain, readiness và timeout rollback.
10. Monitoring/rollback conditions bằng business SLO.

### 19.3. Đổi config cũng có thể là deploy nguy hiểm

Thay **APP_OSS_BUCKET**, **APP_EVENTS_TOPIC**, **SPRING_DATASOURCE_URL** hoặc Nacos DataId có thể định tuyến business data sang tài nguyên khác dù không đổi code. Vì vậy config changes nên được review giống code changes, có owner, diff, deployment gate, audit và rollback. Không dùng auto-refresh ở các properties nhạy cảm khi chưa có state migration plan.
## 20. Bảo mật cấu hình đa môi trường

### 20.1. Mười lớp kiểm soát

| Lớp | Cơ chế | Rủi ro khi cấu hình sai |
|---|---|---|
| Alibaba account | RAM/Resource Directory | Dev truy resource prod |
| Network/VPC | SG, routing, DNS/TLS | RDS bị public hoặc sai zone |
| ECS/ACK/FC identity | RAM Role/STS/OIDC | Lộ AK hoặc role escalation |
| Kubernetes access | RBAC/Namespace | Đọc Secret môi trường khác |
| KMS | Secret version, key grants | Rò mật khẩu hoặc không rotate |
| Database | SQL GRANT/connection policy | App sửa dữ liệu ngoài schema |
| OSS | Bucket/prefix policies | Rò object hoặc xóa nhầm |
| ApsaraMQ | Instance ACL/topic/group | Event giả hoặc đọc DLQ |
| Nacos | Namespace/Group/DataId RBAC | Config prod bị sửa trái phép |
| CI/CD/Observability | Approval/Actuator/SLS | Artifact giả, log chứa secret |

### 20.2. Secrets không xuất hiện trong những nơi nào?

- Application YAML và Spring properties trong Git.
- Dockerfile, image layers và Helm values được commit.
- Logs/stack traces/request dumps và cloud SDK lastRequest.
- ConfigMaps, public Kubernetes manifests, CI artifacts.
- Actuator env/configprops/heapdump được mở ngoài phạm vi kiểm soát.
- Nacos config exports, message payloads/DLQ và SLS traces.
- Support tickets hoặc screenshots của Pod environment.

**Không in toàn bộ Spring Environment hoặc OS env để debug.** Những nguồn này có thể chứa database password, STS token, signed URL, PII hoặc private VPC metadata.

### 20.3. Fail-closed ở production

Một production deployment phải từ chối khởi động nếu profile không phải production hợp lệ, account/region chưa khai báo, bucket/topic còn UNCONFIGURED, DB Secret thiếu, TLS verification bị tắt, hoặc mock adapter đang được bật trái chính sách. Đồng thời IAM/NetworkPolicy phải chặn truy tài nguyên ngoài allowlist.

Startup validator **không chứng minh principal thật** chỉ vì account-alias đúng. Kết hợp role binding ở IaC, read-only authorization check và kiểm soát policy. Không chạy hàng trăm remote Describe APIs mỗi lần HPA tạo Pod.

## 21. Actuator, health probes và quan sát cấu hình

### 21.1. Phân biệt readiness và liveness

| Endpoint | Ý nghĩa | Quyền |
|---|---|---|
| /actuator/health/liveness | JVM/app có thể tiếp tục hoạt động | Nội bộ |
| /actuator/health/readiness | Sẵn sàng nhận traffic | Nội bộ |
| /actuator/health | Tổng hợp health | Hạn chế |
| /actuator/info | Metadata không nhạy cảm | Kiểm soát |
| /actuator/prometheus | Metrics scrape | Nội bộ/authorized |
| /actuator/env | Property sources | **Không public** |
| /actuator/configprops | Bound configuration | **Không public** |
| /actuator/heapdump | Heap có thể chứa secrets | **Không public** |
| /actuator/loggers | Có thể thay logging levels | RBAC rất chặt |

Nếu **liveness** kiểm tra RDS và RDS outage, cả cluster có thể restart hàng loạt. Liveness chỉ nên phản ánh trạng thái JVM không thể tự phục hồi; readiness có thể phản ánh khả năng xử lý request, nhưng tránh overly strict dependencies không bắt buộc.

### 21.2. YAML Actuator an toàn

~~~yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Spring Boot 3.5 đã sanitize sensitive values ở env/configprops theo mặc định, nhưng **không nên expose các endpoints đó**. Nếu scrape Prometheus, thêm micrometer-registry-prometheus và private management Service/NetworkPolicy, không bật tất cả endpoints ra Internet.

### 21.3. Logging có thể truy vết thay đổi config

Nên ghi **service, release version/image digest, environment, account alias, region, config revision, operation, provider requestId, traceId, error code, latency và retryAttempts** đã được sanitize. Không log AccessKey, token, password, raw customer data, SQL credentials, OSS signed URLs hoặc full exception request dump.

Một trace cần phân biệt **config failure**, **authentication failure**, **authorization denial**, **network/TLS failure**, **resource not found**, **quota** và **business error**. HTTP 200 từ một SDK call không chứng minh workflow dữ liệu phía sau đã hoàn tất.

### 21.4. Metrics quan trọng

- Startup và **ConfigurationProperties validation failures** theo release/profile.
- Alibaba Cloud SDK 401/403 theo product/operation, không theo secret.
- STS/OIDC refresh/AssumeRole failure.
- RDS Hikari active/idle/pending connections, connection timeouts.
- OSS Put/Get failures, ACL denied và egress.
- RocketMQ lag/retry/DLQ oldest message age.
- Nacos config fetch/refresh error và DataId revision mismatch.
- ACK readiness flaps/restarts, FC cold starts/timeout.
- Cost per account/region/environment, resource owner tags.

Không đưa orderId, userId, instanceId hoặc raw ARN làm metric labels cardinality cao; lưu references trong logs/traces có retention, audit và quyền hạn.
## 22. Ma trận chẩn đoán lỗi cấu hình

| Triệu chứng | Nguyên nhân khả dĩ | Bước xác minh |
|---|---|---|
| App dùng bucket prod ở dev | Env override sai, RAM role quá rộng | Property source, IAM, bucket |
| App không load application-prod.yml | SPRING_PROFILES_ACTIVE thiếu | Startup active profiles |
| APP_CLOUD_REGION_ID override không hiệu lực | Sai relaxed binding | APP_CLOUD_REGIONID hoặc APP_CLOUD_REGION |
| Nacos import check failed | Starter SCA 2025.1.x thiếu import | spring.config.import |
| File configtree thiếu password | Mount path/key không khớp | Secret volume, filenames |
| DB Access denied sau rotate | Secret đã đổi, pool còn password cũ | KMS revision/restart |
| RDS quá nhiều connections | Pool × HPA replicas vượt quota | Hikari + DB metrics |
| OSS AccessDenied | RAM/bucket policy/region sai | Principal/resource prefix |
| SDK không lấy được credentials | STS/OIDC/IMDS env/trust | Role/chain/metadata |
| ACK RRSA AssumeRoleWithOIDC fail | OIDC issuer/audience/SA trust | STS error, trust conditions |
| ECS IMDS fail | Metadata mode/role/network | IMDSv2 và credentials SDK |
| API InvalidRegionId | Resource/endpoint/region mismatch | OpenAPI region |
| TLS handshake fail | CA/SNI/hostname/proxy | Truststore/certificate |
| RocketMQ connection refused | gRPC/Remoting endpoint mismatch | SDK protocol matrix |
| MQ gửi vào topic sai | ConfigMap/Nacos/ACL sai | Topic/event environment |
| Staging chạy, prod fail | Secret/IAM/VPC khác | Release diff/permissions |
| ConfigMap đổi nhưng pod không nhận | EnvFrom chỉ nạp lúc startup | Rollout restart |
| KMS Secret sync nhưng app lỗi | Configtree không tự rebind Hikari | Pool restart plan |
| Actuator env lộ config | Wrong endpoint exposure/show-values | Security policy |
| Pod restart khi RDS outage | Liveness phụ thuộc DB | Health groups |
| ACK DNS sai, ECS đúng | VPC/DNS/NetworkPolicy/NAT | In-pod DNS test |
| Cross-account 403 | AssumeRole/resource trust chưa đủ | IAM source/target |
| Chi phí tăng dù code không đổi | Config HPA/retry/cross-region/egress | Billing per account |
| Boot không bind property | Typo/nested field naming | Validation/Environment debug |

### 22.1. Quy trình điều tra giảm rủi ro

1. Ghi **image digest, active profile, config revision và deployment owner**.
2. Kiểm property sources theo Spring Boot precedence, **chỉ hiển thị giá trị đã mask**.
3. Xác minh RAM/OIDC principal và resource scope.
4. Kiểm DNS → TCP/TLS → authentication → authorization → business action.
5. So account/region/resource theo IaC inventory.
6. Kiểm KMS/Secret revision và trạng thái rollout/restart.
7. Đọc downstream RDS/OSS/MQ/Nacos health metrics.
8. Dùng **read-only sandbox checks**, không gọi Create/Delete để thử.
9. Rollback config/image thay vì cấp thêm Admin.
10. Ghi RCA và thêm negative test cụ thể.

## 23. Chi phí, quotas và capacity theo môi trường

### 23.1. Những giá trị cấu hình làm thay đổi hóa đơn

| Setting | Tác động chi phí |
|---|---|
| APP_CLOUD_REGION | Giá, availability, data residency |
| APP_OSS_BUCKET | Storage/requests/egress, owner account |
| SPRING_DATASOURCE_URL | RDS instance/edition/backup costs |
| Hikari pool | DB connection count và query pressure |
| MQ topic/group | Message traffic, retention, retry/DLQ |
| Request retry/timeout | Extra SDK/FC/DB calls |
| ACK replicas/HPA | ECS/ACS/ECI CPU/RAM |
| SLS/ARMS sampling | Ingest/log/trace storage |
| KMS polling | Secrets APIs/rotation overhead |
| Cross-region RDS/OSS endpoints | Transfer fees, latency |
| FC memory/concurrency | Compute per invocation |

### 23.2. Ước lượng kết nối RDS

Giả sử dev chạy **2 replicas × 8 connections = 16 connections**. Prod chạy **20 replicas × 20 connections = 400**. Nếu RDS hỗ trợ tối đa 300 kết nối hiệu dụng và còn các ứng dụng khác, production có thể lỗi ngay khi rollout dù test dev hoàn toàn tốt.

Một ước lượng:

\[
C_{\mathrm{potential}}=
\sum_{i=1}^{n} \mathrm{replicas}_i \times \mathrm{poolMax}_i
+ C_{\mathrm{batch}} + C_{\mathrm{admin}}
\]

Đặt pool max với headroom và theo dõi active/pending. Khi HPA scale lên 50 pods, poolMax=20 nghĩa là **1.000 connections tiềm năng**. Tăng HPA vô hạn không thay thế tối ưu database.

### 23.3. Nested retries làm tăng tải

Một business operation có thể qua API Gateway Retry, Spring Retry, Java SDK Retry và RocketMQ retry. Nếu mỗi tầng retry độc lập 3 lần, worst-case **3⁴ = 81 attempts** (minh họa). Các mutation có tác động (ECS provisioning/payment/OSS object upload) cần **ClientToken/idempotency key** và reconciliation; với RDS outage, retries vô hạn tạo thundering herd.

### 23.4. Môi trường idle vẫn có thể phát sinh phí

Một RDS/MSE/RocketMQ instance hoặc ECS node vẫn tính phí theo gói dù traffic bằng 0. Với sandbox, ghi **owner, budget, tags, TTL/cleanup policy**. Không auto-delete shared resources hoặc RDS chứa dữ liệu còn cần; cleanup phải được phê duyệt. Cần xem storage/SLS/KMS charges sau khi dừng app.

### 23.5. Lựa chọn network ảnh hưởng phí

Cross-region calls có thêm latency và egress/transfer costs; NAT Gateway/public endpoint có mô hình phí riêng. Nếu private endpoint được service hỗ trợ, ưu tiên VPC route sau khi kiểm TLS/IAM và residency. **Không chuyển vùng chỉ để tiết kiệm một khoản nhỏ** nếu business yêu cầu dữ liệu ở vùng xác định.
## 24. Kiểm thử cấu hình: positive, negative, cross-env và rotation

### 24.1. Ma trận kiểm thử

| Case | Kích hoạt | Kỳ vọng |
|---|---|---|
| Local mock | Profile local | Không tạo cloud SDK side effects |
| Dev đúng | Dev profile + dev role/bucket/topic | API read-only và app health thành công |
| Staging đúng | Staging profile + staging resources | RDS/OSS/MQ sandbox truy cập đúng |
| Prod thiếu region | UNCONFIGURED/empty | Fail startup |
| Prod thiếu Secret | Không có configtree mounted files | Fail startup, không fallback |
| Prod với mock adapter | app.oss.enabled=false trái policy | Fail startup, không upload in-memory |
| Prod role chỉ đọc ECS | Thử DescribeInstances | Success nếu có scope |
| Prod role chỉ đọc ECS | Thử mutation denied trong mock policy test | Bị từ chối, không tạo resource |
| Dev trỏ prod bucket | APP_OSS_BUCKET bị override | Startup/Policy gate fail |
| Role A trỏ account B | Cross-account không có trust | AccessDenied |
| Endpoint sai region | RDS/OSS/ECS endpoint mismatch | Fail rõ, không auto-route sang prod |
| OIDC token hết hạn | RRSA STS refresh | Auto refresh hoặc fail có metric; không leak |
| Secret rotate | KMS sync + rolling restart | New JDBC auth success, no broad outage |
| ConfigMap changed | envFrom không restart pod | App giữ value cũ, rollout cần thiết |
| Nacos unavailable | Required nacos import | Fail-start hoặc controlled policy đã định |
| Nacos dynamic flag | RefreshEnabled đúng với bean | Chỉ flag safe thay đổi |
| Pod DB outage | Readiness fail theo policy | Liveness không restart storm |
| RDS pool capacity | Replicas tăng | Connection budget không vượt |
| RocketMQ duplicate | Redelivery sau DB COMMIT | Inbox/idempotent consumer không double write |
| CI credential exposure | Secret scanning | Build bị block |
| Config rollback | Deploy revision cũ | App trở lại endpoint/flags đúng và không mất dữ liệu |

### 24.2. Unit test ConfigurationProperties bằng ApplicationContextRunner

Đây là excerpt định hướng cho Spring Boot 3.x, tập trung cấu hình, **không cần gọi Alibaba Cloud**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class CloudPropertiesTest {
    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
          .withUserConfiguration(PropsConfig.class)
          .withPropertyValues(
              "app.cloud.region=ap-southeast-1",
              "app.cloud.account-alias=account-test",
              "app.oss.enabled=false",
              "app.events.enabled=false",
              "app.clients.connect-timeout=3s",
              "app.clients.read-timeout=10s"
          );

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(ApplicationCloudProperties.class)
    static class PropsConfig {}

    @Test
    void bindsRegion() {
        runner.run(ctx -> {
            assertThat(ctx).hasNotFailed();
            ApplicationCloudProperties p =
                ctx.getBean(ApplicationCloudProperties.class);
            assertThat(p.cloud().region()).isEqualTo("ap-southeast-1");
        });
    }
}
~~~

**Tiền đề:** ApplicationCloudProperties class như mục 5, Spring Boot test dependencies, AssertJ. Để test validation fail-fast, cần **Bean Validation provider** ở classpath và thử property thiếu/sai; với ApplicationContextRunner, cấu hình thêm ValidationAutoConfiguration nếu môi trường test không tự tạo Validator. Không dùng một test có compile thành công để kết luận IAM/region thật đã hoạt động.

### 24.3. Negative tests cần ưu tiên

- **Missing profile**: xem service khởi động với safe local default hay production phải fail.
- **Wrong binding**: APP_CLOUD_REGIONID so với APP_CLOUD_REGION_ID cho property region-id.
- **Nacos import missing**: starter 2025.1.x cảnh báo, có startup failure đúng.
- **Wrong KMS secret mapping**: file username/password sai tên, Spring configtree không bind.
- **Extra static AK env**: default provider chain chọn sai identity, security test phải phát hiện.
- **Role without OSS PutObject**: upload bị từ chối, không mở ACL.
- **Wrong JDBC URL**: app fail readiness/connection, không thay password vô lý.
- **Public Actuator env**: security scan xác nhận không thể truy từ bên ngoài.
- **HPA scale**: connection budget giới hạn DB và consumer quotas.

### 24.4. Integration tests với Testcontainers và môi trường cloud

MySQL Testcontainers giúp kiểm SQL transaction/inbox/outbox, Flyway migrations, connection pool và charset. Nhưng không kiểm được **ECS IAM role, VPC route, OSS bucket policy hoặc RocketMQ instance ACL** thực. Các kiểm tra đó cần sandbox cloud đã được phê duyệt, với credentials tạm và resource riêng.

**Không chạy provision/deletion API trong unit test**; nếu cần end-to-end infrastructure test, tạo tài nguyên theo IaC test fixture có TTL/cost limit và cleanup thuộc quyền sở hữu.

### 24.5. GitOps/config diff test

Trước promotion staging→prod:

1. So image digest (same artifact) và configuration revision.
2. So account, role ARN trust, VPC, region, bucket, topic, RDS hostname.
3. Verify KMS secret references chứ không hiển thị values.
4. Kiểm replicas, Hikari pool budget và FC/MQ quotas.
5. Diff ConfigMaps/Deployments với expected manifests.
6. Kiểm TLS certificates/CA/hostnames có thể resolve trong target network.
7. Review approved change ticket.
8. Chạy smoke read-only trước traffic migration.
9. Theo dõi canary metrics và rollback threshold.
10. Lưu evidence redacted để audit.

## 25. Lab: một Spring Boot service chạy local, staging và prod giả lập

**Mục tiêu:** người học chứng minh cùng một source/JAR (hoặc image) có thể đổi hành vi theo profile và deployment config, đồng thời cloud identity được quản độc lập. Lab dùng tài nguyên giả/sandbox; **không yêu cầu tạo ECS/RDS/OSS thật**.

### 25.1. Chuẩn bị

| Hạng mục | Yêu cầu |
|---|---|
| Java runtime | Java 17 |
| Spring Boot | Dòng 3.5.x, dependencies đã pin |
| Java project | Web, Actuator, Validation, Test; JDBC tùy chọn |
| Cloud sandbox | Không bắt buộc cho phần cấu hình |
| Credentials | Mặc định không có; optional RAM read-only/STS |
| Kubernetes | Có thể đọc manifests trên giấy nếu không có ACK |
| KMS/MSE | Optional, chỉ khi được cấp account/permissions |
| Secret values | Hoàn toàn giả trong local tests, không cần secret thật |
| Chi phí | Không tạo ECS/RDS/MQ nếu không có budget |
| Quyền | Không chạm tài nguyên production |

### 25.2. Bước A — Thiết kế configuration DTO

1. Tạo Spring Boot project với @EnableConfigurationProperties.
2. Cài record ApplicationCloudProperties ở mục 5.
3. Đưa default application.yml và file profiles từ mục 4 vào resources.
4. Tạo một service chỉ trả **region, profile, mode và boolean featureEnabled**, không trả credentials hoặc bucket nội bộ ra Internet.
5. Thêm **validation** cấm UNCONFIGURED khi mode real.
6. Tạo tests cho local/dev/staging/prod với expected values.
7. Nếu thêm Actuator, chỉ expose health/info trên loopback/internal network.

### 25.3. Bước B — Local safe mode

Cấu hình:

~~~text
SPRING_PROFILES_ACTIVE=local
app.oss.enabled=false
app.events.enabled=false
datasource=H2 or Testcontainers
cloud_calls=disabled
~~~

Kỳ vọng:

- Startup thành công.
- Không gọi STS/OpenAPI khi chưa cần.
- InMemoryMediaStore/mock EventsPublisher được chọn.
- Health liveness/readiness phục vụ trên local.
- Không có AccessKey trong app config hoặc logs.

Nếu app fail vì Credentials tool không tìm được credential dù cloud adapters đã disabled, đó là dấu hiệu **eager Bean creation hoặc condition sai**. Cần cấu hình chỉ tạo Alibaba SDK client khi integration real được bật và test lại.

### 25.4. Bước C — Dev/staging config khác mà JAR giống

Chạy local dry-run với profile dev và staging, dùng **fake cloud adapters** để chỉ ghi logical target đã mask, không tạo resource:

| Test | Dev | Staging |
|---|---|---|
| Profile | dev | staging |
| Region config | cn-hangzhou | ap-southeast-1 |
| Account alias | account-dev | account-staging |
| OSS bucket | learning-media-dev-example | learning-media-stage-example |
| Events topic | learning.dev.course-events | learning.stage.course-events |
| Client timeout | 2s/5s | 3s/8s |
| Active cloud calls | Off in dry-run | Off in dry-run |

Kết quả xác minh qua **in-memory ConfigurationProperties bean**, không in raw full environment. Nếu bật real adapters, phải có sandbox account, private endpoints và IAM đã kiểm thử.

### 25.5. Bước D — Kiểm thứ tự override

1. Default application.yml chọn region UNCONFIGURED.
2. Profile dev chọn cn-hangzhou.
3. Env **APP_CLOUD_REGION=ap-southeast-1** override profile dev.
4. Command-line argument **--app.cloud.region=ap-southeast-5** (nếu không bị process policy chặn) override env theo Spring Boot property order.
5. Startup guard đánh dấu mismatch giữa active profile/target region nếu policy có allowlist.

**Mục tiêu học:** biết property nào thắng, nhưng **không** dùng quyền override bất kỳ để bypass account policy. Negative case phải fail khi một staging deployment vô tình trỏ prod bucket.

### 25.6. Bước E — ConfigTree và Secret giả

Trên môi trường lab có quyền, mount thư mục:

~~~text
/etc/learning/secrets/
  spring.datasource.username -> fakeuser
  spring.datasource.password -> fakepassword
~~~

Thêm configtree import như mục 17; xác minh bean Datasource nhận giá trị mà **không xuất ra log/Actuator**. Tháo/missing file phải fail startup khi source required. Với local laptop, có thể thực hiện bằng temporary directory ngoài repo; **không commit tệp password**.

### 25.7. Bước F — ACK deployment trên giấy hoặc sandbox

1. Review ConfigMap và Deployment ở mục 17–18.
2. Xác minh names/namespace/ServiceAccount khớp.
3. Xác minh RRSA/role trust đã có, không dùng placeholder ServiceAccount làm chứng minh.
4. Xác minh Secret volume keys đúng property names và file mount path.
5. Thay image digest bằng image sandbox được phê duyệt.
6. Kiểm liveness/readiness paths và Actuator dependency.
7. Tính resource requests/limits và RDS pool×replicas.
8. Rolling deployment trên sandbox (nếu có) và xem rollout status.
9. Chỉnh ConfigMap revision; kiểm envFrom **không hot-update JVM** cho tới restart.
10. Thử secret rotation giả: app cần restart/pool refresh, kiểm rollback.

### 25.8. Bước G — Negative IAM/region tests

- Với role chỉ có DescribeInstances, đọc metadata thành công, mutation khác bị deny.
- Gửi request từ role dev tới bucket prod (nếu sandbox policy cho phép kiểm deny) phải bị từ chối.
- Nếu OIDC trust sai, app phải báo auth failure mà không log token.
- Endpoint sai region phải fail/timeout rõ; không tự fallback sang account prod.
- Missing Secret hoặc app.oss.enabled=false khi production guard yêu cầu true phải fail startup.
- Không nâng role lên FullAccess để “hoàn thành lab”.

### 25.9. Bước H — Evidence và cleanup

Nộp bản ghi:

| Tiêu chí | Evidence |
|---|---|
| One artifact, three profiles | Same checksum, env-specific config values |
| Precedence | Default→profile→env→command-line |
| Typed binding | @ConfigurationProperties tests |
| Local safe mode | No cloud calls, mock selected |
| Cloud identity | Role/STS source documented, no AK logs |
| Secrets | ConfigTree mapping, missing-secret fail |
| ACK policy | ServiceAccount/RRSA ready, private VPC |
| Health | Liveness/readiness and endpoint restrictions |
| Wrong environment | Dev→prod resources denied |
| Rotation | Restart/refresh and connection recovery |
| Cost | Resource count, RDS pool budget, cleanup |
| Rollback | Config revision/image digest restored |

Cleanup chỉ các **resources lab sở hữu**: dừng app, xóa temporary fake secrets ngoài repo, thu hồi temporary STS grants/roles theo owner, dọn test OSS objects nếu có approval, release sandbox RDS/MQ theo policy. Không xóa bucket/shared DB/Secret production.

**Tiêu chí đạt:** cùng artifact có config khác đúng profile, startup guard phát hiện sai environment, app không hardcode AccessKey, user giải thích được riêng RAM/SQL/MQ/Kubernetes permissions, và mọi secret/release change có quy trình rollback.
## 26. Tình huống kiến trúc và quyết định cấu hình

### 26.1. Cùng image, hai tài khoản cloud

**Bối cảnh:** container image được build từ cùng một Git SHA; môi trường dev và production sử dụng hai Alibaba Cloud accounts.

- Build artifact giữ nguyên image digest.
- Dev có profile dev, ConfigMap riêng, RRSA role chỉ thuộc dev.
- Prod có profile prod, ConfigMap riêng, role trust production.
- OSS bucket/topic/RDS endpoint tách biệt hoàn toàn.
- CI kiểm tra resource/account allowlist và không dùng cùng AccessKey.
- Audit bằng ActionTrail, GitOps revision và per-environment business metrics.

**Bẫy:** account-alias=prod không có tác dụng đổi principal nếu default credential chain vẫn chọn dev AK. Cần enforce ở RAM/OIDC.

### 26.2. Spring Boot trên ECS chuyển sang ACK

**Bối cảnh:** Course Service đang chạy systemd trên ECS với instance RAM Role; muốn chuyển sang ACK để HPA.

- Chuyển identity từ **ECS instance role** sang **ACK RRSA/OIDC ServiceAccount**.
- Không mount root AK để nhanh chóng thay ECS role.
- Chuyển nonsecret config từ unit Environment sang ConfigMap/envFrom.
- Chuyển DB password từ file server sang KMS→K8s Secret/configtree hoặc service adapter.
- Kiểm probes và graceful shutdown.
- Tính Hikari pool × max pods, giới hạn connection storm.
- Test private RDS/MQ/OSS DNS và VPC endpoints từ **trong pod**.
- Đối chiếu RAM policies/owner/region, không giả định ECS SG bằng ACK network.

### 26.3. MSE Nacos thêm vào ứng dụng Spring Boot mới

**Bối cảnh:** team muốn config tập trung và dynamic refresh.

- Chọn Spring Boot/Spring Cloud/Spring Cloud Alibaba version tương thích, BOM được pin.
- Với SCA 2025.1.x, dùng **spring.config.import: nacos:**, không bootstrap.yml cũ.
- MSE Nacos instance/namespace/group/DataId được cấp riêng cho dev/prod.
- Dùng private endpoint và xác thực phù hợp.
- Dynamic refresh chỉ cho flags và timeout an toàn; DB credentials/role/region cần controlled rollout.
- Xác nhận khi Nacos outage, bắt buộc config fail-start hay optional fallback đúng policy.

### 26.4. Secret rotate khiến prod 403 và JDBC Access denied

**Bối cảnh:** Security đã rotate STS/DB password, KMS sync thành công nhưng app lỗi.

- Với **Alibaba OpenAPI 403**, điều tra credentials provider chain, RAM role/STS refresh và action policy; không trộn với DB password.
- Với **JDBC Access denied**, kiểm DB secret version, mounted file và Hikari connection recreation.
- Tách metrics theo authentication API/SQL, rollback nếu cần.
- Không in secret cũ/mới để so sánh; dùng version reference/hashes trong audit.

### 26.5. Upload media OSS từ staging sang production ngoài ý muốn

**Bối cảnh:** app staging đang ghi object vào bucket production do ConfigMap copy-paste.

- Boundary tốt nhất là **RAM role staging không có PutObject vào bucket prod**.
- Startup guard kiểm bucket allowlist theo environment.
- Namespace/prefix chỉ là lớp hỗ trợ, không thay bucket policy.
- Sau incident, tra OSS request IDs, object ownership/versioning, đối soát data, thu hồi quyền.
- Điều chỉnh GitOps template để không copy nguyên config resource của production.

### 26.6. Region failover do outage

**Bối cảnh:** Region A lỗi, team đổi APP_CLOUD_REGION sang B.

**Không đủ.** Cần RDS replication/cutover, OSS replication, MQ message/consumer progress, KMS key/secret replica, IAM role trust và DNS. Nếu chỉ đổi region, app có thể đọc DB A, ghi OSS B và publish MQ C. Thử DR trước production, giữ **single writer/fencing** và business reconciliation.

### 26.7. Spring Boot trên Function Compute

**Bối cảnh:** chạy API nhẹ bằng FC.

- Chọn runtime/container hỗ trợ Java/Spring Boot.
- Function env vars thay đổi config mà không sửa code.
- Function execution role cấp STS credentials tạm; không hardcode secret.
- **FC environment variables có tổng kích thước giới hạn** (tài liệu 2026 nêu 4 KB); không dùng env làm kho cấu hình quá lớn.
- RDS connections, cold start, concurrency và VPC access cần được tính.
- Nếu có Secret Manager, quản rotation và tránh log env.
- Phân quyền CI deployer và FC runtime role riêng.

### 26.8. Profile staging dùng real API nhưng không có sandbox

**Bối cảnh:** muốn kiểm thử release trước production mà không có đủ cloud resources.

- Tách tests về cấu hình và contract bằng mocks/Testcontainers.
- Chạy read-only smoke tests với resources tối thiểu đã được cấp.
- Nếu không có RocketMQ/RDS/OSS sandbox, mô phỏng side effects, ghi rõ **chưa chứng minh cloud integration**.
- Không chuyển thử nghiệm sang production và gọi Create/Delete để “test nhanh”.
- Xin budget cho sandbox nhỏ hoặc dùng account preprod được quản lý.

## 27. Câu hỏi tự đánh giá

1. Spring profile có phải Alibaba Cloud account không?
2. Tại sao ứng dụng dùng profile prod vẫn có thể gọi account dev?
3. RegionId, endpoint và VPC khác nhau thế nào?
4. Tại sao bucket name phải được kiểm chứng theo region/account?
5. Build once, deploy many có ý nghĩa gì?
6. Vì sao AccessKey không được đóng gói trong JAR/Docker image?
7. Thứ tự ưu tiên giữa application.yml, profile YAML và environment variables là gì?
8. Java system property và command-line argument thường override nguồn nào?
9. spring.config.import dùng để giải quyết vấn đề gì?
10. ConfigTree khác file YAML import như thế nào?
11. Relaxed binding đổi dấu chấm và dấu gạch ngang theo quy tắc gì?
12. APP_CLOUD_REGIONID khác APP_CLOUD_REGION_ID ở property nào?
13. @ConfigurationProperties có lợi gì so với nhiều @Value?
14. Khi nào Bean Validation fail-fast?
15. Vì sao @NotBlank region không chứng minh region tồn tại?
16. Tại sao không trả toàn bộ config record qua REST API?
17. Điều gì xảy ra nếu production vô tình bật mock OSS adapter?
18. Spring profile có tự đổi RAM role của Alibaba Cloud SDK không?
19. Default credential chain có thể chọn sai static AK như thế nào?
20. ECS RAM Role có lợi gì so với AccessKey tĩnh?
21. IMDSv2 bảo vệ điều gì?
22. ACK RRSA/OIDC sử dụng STS AssumeRoleWithOIDC ra sao?
23. ServiceAccount RBAC có tự cấp OSS PutObject không?
24. Alibaba OpenAPI RAM policy và RocketMQ client ACL khác nhau thế nào?
25. RDS database user có tự kế thừa RAM Role của ECS không?
26. Khi chạy cross-account, cần trust/resource policy gì?
27. Vì sao không mutate credentials provider toàn process khi đổi account?
28. FC execution role khác deploy role ra sao?
29. ConfigMap và Secret phân biệt ở đâu?
30. Kubernetes Secret Base64 có phải encryption không?
31. KMS ack-secret-manager giúp gì trong ACK?
32. Spring Boot configtree có tự reload password khi file đổi không?
33. Khi secret rotate, HikariCP có cần restart/pool renewal không?
34. Vì sao envFrom ConfigMap không hot-update JVM?
35. Nacos 2025.1.x còn hỗ trợ bootstrap.yml để import Config không?
36. Nacos namespace có thay account IAM isolation không?
37. Những properties nào có thể dynamic refresh và properties nào nên rolling restart?
38. Liveness phụ thuộc RDS có rủi ro gì?
39. Vì sao không public Actuator env/configprops/heapdump?
40. Metrics nào giúp phát hiện role/STS/DB config lỗi?
41. HPA tăng replicas có thể làm RDS quá tải ra sao?
42. Retry nhiều tầng có thể tạo bao nhiêu attempts khi mỗi tầng 3 lần?
43. Vì sao dùng public endpoint cross-region có thể tăng chi phí?
44. Khi staging upload nhầm OSS prod, lớp kiểm soát nào phải chặn?
45. Đổi RegionId có đủ để disaster recovery không?
46. Vì sao CI role và runtime role phải khác?
47. Một config change có cần change review và rollback như code change không?
48. Lab muốn kiểm tra config mà không có account cloud thì làm sao?
49. Negative tests nào chứng minh dev không truy production?
50. Tiêu chí nghiệm thu một Spring Boot deployment đa môi trường an toàn là gì?

### 27.1. Gợi ý trả lời

| Câu | Ý chính |
|---|---|
| 1–6 | Profile chỉ chọn behavior; account/role/network nằm ở hạ tầng; artifact một bản, config khác |
| 7–12 | Externalized Config precedence; ConfigTree; relaxed binding |
| 13–18 | Typed properties, validation, mock/real guards; profile không thay IAM |
| 19–23 | Default Credentials provider, ECS instance role/IMDSv2, ACK RRSA/OIDC, Kubernetes RBAC khác RAM |
| 24–28 | SQL/MQ/API permissions khác nhau, cross-account AssumeRole, FC roles |
| 29–34 | ConfigMap vs Secret/KMS, configtree không tự hot-reload, rolling restart |
| 35–40 | Nacos import, namespace/RBAC, refresh policy, Actuator và health |
| 41–45 | HPA×pool, retries, egress, policy boundary và DR state |
| 46–50 | CI/runtime separation, config approvals, test mocks + sandbox, negative permissions |
## 28. Tài liệu chính thức và các bước kiểm chứng trước production

Nguồn được đối chiếu khi soạn bài **29/11/2026**. Vì Alibaba Cloud, Spring Boot và Spring Cloud Alibaba tiếp tục phát hành phiên bản mới, **bản SDK/Boot/Nacos/ACK thực tế phải được đối chiếu theo compatibility matrix tại thời điểm triển khai**. Các giá trị bucket/topic/region, secrets và IAM trong ví dụ là placeholders, không phải cấu hình tồn tại của bất kỳ account nào.

### 28.1. Spring Boot config và Actuator

- [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html) — property sources, override precedence, profile-specific files, relaxed binding, config import, configtree.
- [Spring Boot — Externalized Configuration, current reference](https://docs.spring.io/spring-boot/reference/features/external-config.html) — cập nhật chính sách tài liệu cho bản Spring Boot mới, cách mount secrets/config.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html) — health endpoints, quyền truy cập, sanitizer env/configprops, show-values.
- [Spring Boot — Production-ready Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — cấu hình endpoint mới, kiểm tra security exposure.

### 28.2. Alibaba Cloud credentials, ECS và ACK RRSA

- [Alibaba Cloud Java SDK V2 — Manage Credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — Credentials tool, default provider chain, ECS role, OIDC role và STS.
- [Alibaba Cloud — Access credential best practices](https://www.alibabacloud.com/help/en/sdk/developer-reference/best-practices-for-using-access-credentials-to-access-alibaba-cloud-openapi) — RAM role ECS, RRSA ACK, STS local/FC và tránh hardcoded AK.
- [Alibaba ECS — Attach an instance RAM role](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) — ECS trust/role, IMDSv2, temporary credentials.
- [Alibaba ECS — Instance metadata](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/) — region, instance identity và metadata security.
- [Alibaba Cloud CLI — Credential configuration](https://www.alibabacloud.com/help/en/cli/configure-credentials) — STS/OIDC/Role authentication phù hợp CI/dev workflows.

### 28.3. Nacos và Spring Cloud Alibaba

- [Spring Cloud Alibaba 2025.x — Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — Nacos Config/Discovery và breaking changes.
- [Spring Cloud Alibaba 2025.x — Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — spring.config.import, Group/DataId, refreshEnabled, 2025.1.x không hỗ trợ bootstrap.yml.
- [Alibaba MSE — Connect Spring Cloud to Nacos](https://www.alibabacloud.com/help/en/mse/use-cases/create-a-service-registry-on-mse-for-spring-cloud-applications) — network access, service registry, namespace. **Một số snippet trong trang dùng Spring Boot/Spring Cloud đời cũ**; dùng version matrix hiện hành thay vì sao chép BOM cũ.
- [Alibaba MSE — Nacos authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) — MSE Nacos client auth/extensions và credentials.

### 28.4. KMS Secrets và Function Compute

- [Alibaba KMS — Integrate KMS Secrets into ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/integrate-kms-secrets-into-ack) — ack-secret-manager, secret syncing, polling policy.
- [Alibaba ACK — Import KMS Secrets via ack-secret-manager](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/security-and-compliance/use-ack-secret-manager-to-import-alibaba-cloud-kms-service-credentials) — SecretStore/ExternalSecret và Kubernetes Secret synchronization.
- [Alibaba KMS — Secrets Manager Client](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client) — đọc secrets an toàn và client setup.
- [Alibaba Function Compute — Environment variables](https://www.alibabacloud.com/help/en/functioncompute/environment-variables) — function env, bảo vệ AES at rest, giới hạn tổng kích thước env và role-provided runtime credentials.

### 28.5. Bảy nguyên tắc kết luận

1. **Spring profile không phải cloud account hay cloud principal**: tách identity và account boundary tại RAM/IaC.
2. **Một immutable artifact chạy đa môi trường**, chỉ thay cấu hình ngoài binary và workload role.
3. **Không đưa secrets vào Git, image, raw logs hoặc Actuator**, dùng KMS/STS/RRSA và least privilege.
4. **Typed, validated config fail-fast**: thiếu region/secret hoặc sai bucket/topic phải được chặn trước traffic.
5. **ConfigMap, KMS sync và Nacos refresh không bảo đảm Java clients/pools tự cập nhật**; cần lifecycle/rollout có kiểm chứng.
6. **Health, retry, HPA và DB pools phải cùng capacity budget**; tránh restart storms và chi phí phát sinh khi cấu hình sai.
7. **Change config là một thay đổi production thật**: version, approval, smoke tests, metrics, rollback và đối soát dữ liệu.

**Kết luận:** Cấu hình Spring Boot theo môi trường trên Alibaba Cloud là công việc thiết kế **tính đúng đắn, identity, network, lifecycle và observability**, không phải chỉ tạo vài file application-dev.yml/application-prod.yml. Một hệ thống đáng tin cậy phải phân biệt account/role/region với Spring profile, dùng **@ConfigurationProperties và externalized configuration**, triển khai trên ECS/ACK/FC với **temporary credentials**, giữ bí mật bằng KMS, dùng đúng RDS/OSS/MQ/MSE endpoints, có **negative tests**, quản rolling restarts khi secrets đổi và kiểm chi phí ở từng account. Khi có audit và rollback cho cả artifact lẫn configuration revision, nhóm phát triển mới có thể triển khai nhanh mà không vô tình ghi dữ liệu sang môi trường hoặc tài khoản sai.
