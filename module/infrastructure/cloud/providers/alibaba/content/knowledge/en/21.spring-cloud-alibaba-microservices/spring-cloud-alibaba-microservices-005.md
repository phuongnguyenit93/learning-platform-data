# Nacos Config, namespace, group và quản lý thay đổi cấu hình trên Alibaba Cloud

## 1. Bối cảnh, mục tiêu và vị trí của chủ đề

Trong chương **Microservices với Spring Cloud Alibaba** thuộc module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng Spring Boot có thể chạy trên **ECS, ACK hoặc SAE**, sử dụng **RDS/PolarDB**, OSS, ApsaraMQ và nhiều API nội bộ. Khi hệ thống gồm hàng chục dịch vụ, mỗi môi trường dev, staging, production có thể cần các tham số khác nhau:

- URL/timeout của order-service gọi payment-service.
- Giới hạn số items trong giỏ hàng.
- Feature flags, mức rate limiting và retry budget.
- Batching của consumer RocketMQ.
- Endpoint, namespace và credentials cho hạ tầng.
- Quy tắc cache TTL, logging sampling và worker concurrency.

Nếu mọi thay đổi đều sửa **application.yml nằm trong JAR**, build lại và triển khai tất cả Pods, nguy cơ **configuration drift**, downtime và thiếu dấu vết người thay đổi rất cao. Nếu đưa mọi tham số vào một kho chia sẻ không phân quyền, một thay đổi sai có thể làm hỏng toàn bộ cụm dịch vụ.

**Nacos Config** giúp ứng dụng **tải, theo dõi và nhận cập nhật cấu hình tập trung**. Còn **namespace, group, Data ID** là mô hình tổ chức và định danh cấu hình; **MSE Nacos** là dịch vụ Alibaba Cloud managed hỗ trợ phát hành, so sánh phiên bản, canary, rollback, quyền truy cập và giám sát theo phiên bản/gói hỗ trợ.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **Nacos Config** và **Nacos Naming/Discovery**, tự host Nacos và **MSE managed Nacos**.
2. Xác định chính xác một cấu hình bằng bộ **Namespace ID + Group + Data ID**.
3. Thiết kế tên namespace/group/dataId tránh xung đột và phát tán cấu hình giữa dev–test–prod.
4. Hiểu quan hệ giữa **Spring Boot application.yml, Spring ConfigData, Nacos remote config, profile, env và command-line**.
5. Tích hợp **Spring Cloud Alibaba 2025.x** với Nacos bằng **spring.config.import**, bao gồm required/optional, nhóm riêng và refreshEnabled.
6. Phân biệt **cấu hình có thể làm mới động** và **cấu hình cần restart/rollout**.
7. Tổ chức thay đổi theo chu trình **PR/review → thử nghiệm → canary → đối chiếu listeners → full release → theo dõi → rollback**.
8. Phân biệt **Nacos Group** (nhóm logic) với **namespace** (phân vùng logic), **Kubernetes Namespace** và **Alibaba Cloud account/VPC**.
9. Thiết kế **RAM least privilege, ConfigAuthEnabled, KMS/Secrets Manager, VPC/TLS** để bảo vệ cấu hình và bí mật.
10. Lập runbook cho lỗi Data ID/Group/Namespace, startup fail, config drift và thay đổi ảnh hưởng toàn cụm.
11. Thực hành trên Nacos/MSE sandbox mà không tác động production.
12. Đánh giá chi phí, giám sát và rủi ro khi dùng MSE thay self-hosted Nacos.

**Giới hạn:** Nội dung đối chiếu tài liệu tới **29/11/2026**. Mã ví dụ dùng **Spring Cloud Alibaba 2025.0.x + Spring Boot 3.5.x** để giữ một release train nhất quán. Nếu chọn nhánh **2025.1.x**, dùng Spring Boot 4.x và Spring Cloud 2025.1.x theo bảng tương thích, và kiểm tra SDK/agents, engine version, region trước khi chạy. Các tên, IP, dữ liệu và secrets trong ví dụ đều **giả lập**.

## 2. Nacos Config là gì? Không phải là gì?

Nacos có hai nhóm chức năng rất dễ nhầm:

| Nacos Config | Nacos Naming / Discovery |
| --- | --- |
| Quản lý **configuration content** có định danh | Quản lý **service instances**, health, metadata |
| Khóa: **namespaceId, group, dataId** | Khóa logic: namespace, group, service name |
| Client gọi getConfig và subscribe/listen | Client register/discover/subscribe service |
| Ví dụ: timeout-ms = 2500 | Ví dụ: payment-service có 3 IP/ports |
| Thay đổi: publish/update config | Thay đổi: Pod khởi động, mất health, scale |
| Cần phân quyền **Query/Update Config** | Cần phân quyền **Register/Discover service** |

**Nacos không phải:** cơ sở dữ liệu giao dịch, secret vault đầy đủ vòng đời, service mesh bắt buộc, broker nhắn tin, API gateway hay công cụ quản lý tất cả cloud resources. Một remote config có thể chứa endpoint cho RDS, nhưng không tự tạo RDS instance hoặc database user.

### 2.1. Spring Cloud Alibaba đóng vai trò gì?

- Spring Boot đọc cấu hình thông qua **Environment/PropertySources/ConfigData**.
- Spring Cloud Alibaba Nacos Config starter kết nối **Nacos client** và đưa dữ liệu từ Nacos vào hệ cấu hình Spring.
- MSE Nacos là **server/control plane managed** nếu ứng dụng chọn dùng Alibaba Cloud managed registry/configuration.
- Alibaba Cloud RAM, KMS, VPC, ActionTrail và SLS hỗ trợ **quyền, bí mật, network, audit** ngoài chức năng cơ bản của Nacos.

**Thêm starter Maven không tự bật Nacos Server, tạo namespace, Data ID hoặc quyền RAM.** Người học phải cấp phát/chuẩn bị server và tài nguyên cấu hình riêng.

### 2.2. Vì sao config cũng là một phần của production release?

Thay một dòng cấu hình có thể:
- Tăng số retries từ 1 lên 10 gây **retry storm**.
- Giảm timeout từ 2 giây xuống 10 ms khiến API 503 hàng loạt.
- Bật feature promo sai đối tượng khách hàng.
- Cho phép truy cập endpoint chưa được bảo vệ.
- Thay cache TTL, khiến RDS nhận nhiều reads hơn gấp nhiều lần.
- Đổi broker consumer concurrency tạo tải đột biến.

Vì vậy một **configuration change** nên được quản trị tương tự **code release**: có owner, review, phạm vi, canary, SLO và rollback.

## 3. Mô hình dữ liệu Nacos: Namespace + Group + Data ID

Theo mô hình Nacos, một config resource được xác định bởi **ba thành phần**:

\[
ConfigKey = (\text{Namespace ID},\ \text{Group},\ \text{Data ID})
\]

Ba thành phần phải được xét **cùng nhau**, không chỉ Data ID.

### 3.1. Namespace

**Namespace** là vùng logic để phân tách các tập cấu hình và service metadata. Mẫu phổ biến:
- dev.
- test/qa.
- staging.
- prod.
- Cũng có thể phân vùng theo tenant/business domain khi có cơ sở quản trị phù hợp.

Nacos mặc định có namespace **public** khi không chỉ định namespace. **Custom namespace dùng Namespace ID thực tế**, không phải tùy tiện nhập display name. Trên MSE, lấy namespace ID từ Console/API, không đoán theo nhãn hiển thị.

### 3.2. Group

**Group** là lớp nhóm thứ hai trong một namespace, ví dụ:
- ORDER_PLATFORM
- PAYMENT_PLATFORM
- SHARED_BASE
- SEARCH_PLATFORM

Nếu không chỉ định, Nacos thường dùng **DEFAULT_GROUP**. Group giúp phân loại cấu hình theo **sản phẩm, module, team hoặc functional domain**, nhưng không tự tạo network isolation.

### 3.3. Data ID

**Data ID** là tên định danh cấu hình cụ thể, ví dụ:
- order-service.yaml
- payment-service.yaml
- shared-observability.yaml
- checkout-rate-limits.yaml

Nó có thể chứa YAML, Properties, JSON, XML hoặc plain text theo định dạng hỗ trợ. **Phần đuôi .yaml chỉ là convention tên và/hoặc dấu hiệu format cho client; phải đặt Content Format đúng ở Nacos và kiểm tra parser**.

### 3.4. Ví dụ một bộ khóa cụ thể

| Namespace | Group | Data ID | Ý nghĩa |
| --- | --- | --- | --- |
| dev-id | ORDER_PLATFORM | order-service.yaml | Order dev |
| staging-id | ORDER_PLATFORM | order-service.yaml | Order staging |
| prod-id | ORDER_PLATFORM | order-service.yaml | Order production |
| prod-id | PAYMENT_PLATFORM | payment-service.yaml | Payment production |
| prod-id | SHARED_BASE | observability.yaml | Cấu hình chia sẻ được review |
| prod-id | ORDER_PLATFORM | checkout-policy.yaml | Chính sách checkout riêng |

Các namespace **dev-id, staging-id, prod-id** chỉ là tên giả minh họa; ID do Nacos/MSE cấp mới là giá trị cần dùng.

### 3.5. Khác biệt quan trọng

Nếu hai config items có **cùng Data ID nhưng khác Namespace**, đó là **hai tài nguyên logic khác nhau**.

Nếu hai config items có **cùng Namespace + Data ID nhưng Group khác**, chúng cũng là **hai tài nguyên khác nhau**.

Nếu ứng dụng đang subscribe **(prod-id, ORDER_PLATFORM, order-service.yaml)**, một bản ở **(prod-id, DEFAULT_GROUP, order-service.yaml)** không tự thay thế bản đó.

## 4. Namespace khác Group, profile và Kubernetes namespace thế nào?

| Khái niệm | Cấp | Ví dụ | Tác dụng | Không phải |
| --- | --- | --- | --- | --- |
| **Nacos Namespace** | Server config/discovery | prod-id | Logical isolation, lựa chọn miền cấu hình | VPC firewall/K8s namespace |
| **Nacos Group** | Bên trong namespace | ORDER_PLATFORM | Nhóm cấu hình/định danh | Tài khoản RAM |
| **Nacos Data ID** | Item trong namespace+group | order-service.yaml | Tên của một config content | File local tự đồng bộ |
| **Spring profile** | App runtime | prod | Chọn Profile-specific beans/properties | Namespace Nacos |
| **Kubernetes Namespace** | K8s API | commerce-prod | Logical organization/RBAC/resource quotas | Nacos Namespace |
| **Alibaba Cloud account/VPC** | Hạ tầng/security | production account/VPC | Identity/network boundary | Nacos Group |

### 4.1. Anti-pattern: dùng một Group làm biên prod/dev

Nếu chỉ dùng chung public namespace, hai Groups DEV/PROD không tự ngăn developer truy cập production config. Group chỉ tạo khác biệt định danh; **phải bật client authentication và RAM policy cụ thể** hoặc tốt hơn tách instance/account theo yêu cầu.

### 4.2. Anti-pattern: phụ thuộc spring.profiles.active để tự chọn namespace

Có Spring profile **prod** không có nghĩa Nacos tự suy ra **Namespace prod**. Ứng dụng phải được cấu hình **spring.cloud.nacos.config.namespace** và Nacos import cho đúng environment. Một profile có thể tồn tại độc lập với Namespace; nếu sai mapping, client dễ đọc nhầm config.

### 4.3. Namespace của Nacos Config khác Nacos Discovery

Nacos Config và Nacos Discovery có **property namespaces riêng** trong SCA:
- **spring.cloud.nacos.config.namespace**
- **spring.cloud.nacos.discovery.namespace**

Hai namespace có thể được đặt bằng cùng ID theo kiến trúc, nhưng **không tự đồng bộ** nếu đặt một property mà bỏ property còn lại. Cần xác minh cả hai khi ứng dụng dùng chung Nacos cho registry/config.

## 5. Thiết kế naming convention lâu dài

Một convention dễ quản trị:

~~~text
Nacos Instance: commerce-prod-mse-nacos
Namespace ID:   <id-được-MSE-cấp-cho-prod>
Group:          ORDER_PLATFORM
Data ID:        order-service.yaml

Nacos Instance: commerce-staging-mse-nacos
Namespace ID:   <id-được-MSE-cấp-cho-staging>
Group:          ORDER_PLATFORM
Data ID:        order-service.yaml
~~~

Đây là **quy ước nội bộ**, không phải danh sách tên chính thức của Nacos.

### 5.1. Tiêu chí đặt tên

- **Dễ đoán nghĩa nghiệp vụ:** order-service.yaml thay vì config1.
- **Không nhúng secret/user ID vào Data ID**.
- **Ổn định qua môi trường:** giữ Group/Data ID, thay namespace/instance/giá trị bằng quy trình promote.
- **Không bị collision:** tránh hai teams cùng dùng DEFAULT_GROUP với tên config chung.
- **Đủ tách quyền:** team payment không tự release config của order trong prod.
- **Thể hiện owner/criticality** bằng metadata/tags/audit manifest nếu sản phẩm hỗ trợ.
- **Không tạo quá nhiều namespaces** không có owner/cleanup, làm audit khó và tăng khả năng nhầm.

### 5.2. Chọn nhóm shared config có kiểm soát

Các thuộc tính có thể dùng chung:
- Log sampling baseline.
- HTTP client standards.
- Non-secret feature defaults.

Không đặt chung:
- Payment credentials.
- Tenant-specific authorization.
- Endpoint nhạy cảm theo môi trường.
- Business rules có rollout cadence riêng.

**Shared config** có ưu điểm giảm lặp nhưng tăng **blast radius**: một thay đổi có thể ảnh hưởng tất cả apps đang import. Cần versioning, change approval và scoped rollout.

### 5.3. Chọn granularity Data ID

| Cách | Ưu | Nhược |
| --- | --- | --- |
| Một Data ID/service | Đơn giản, dễ tìm | Mỗi thay đổi tác động cả file |
| Nhiều Data IDs/service theo domain | Dễ chia ownership, canary | Khó theo dõi precedence và số subscriptions |
| Một shared Data ID cho tất cả | Ít files | Blast radius lớn, khó phân quyền |
| Data ID per property | Granularity cao | Explosion keys, latency/audit overhead |

**Gợi ý:** Thường bắt đầu **một Data ID chính mỗi service** và một số Data IDs chung nếu thực sự có nhu cầu. Tách nhóm cấu hình theo quyền và vòng đời thay đổi, không nhất thiết theo từng biến.

## 6. Kiến trúc Spring Boot ↔ Nacos Config ↔ MSE

~~~mermaid
flowchart LR
    DEV["Developer/PR"] --> REV["Code review + policy validation"]
    REV --> PIPE["Release pipeline/approver"]
    PIPE --> MSE["MSE Nacos Config: Namespace/Group/Data ID"]
    MSE -. "ConfigData fetch + change listener" .-> O["order-service Pods on ACK"]
    MSE -. "ConfigData fetch + change listener" .-> P["payment-service Pods on ACK"]
    O --> DB["RDS/PolarDB"]
    P --> PSP["Sandbox/production PSP according to environment"]
    AUDIT["RAM/ActionTrail/SLS/ARMS"] -. "Change & runtime signals" .-> MSE
    AUDIT -. "SLO & logs" .-> O
    AUDIT -. "SLO & logs" .-> P
~~~

**Quan trọng:** Nacos config được đọc lúc startup và có thể được cập nhật qua listener/refresh khi được bật. **Không có remote HTTP call đến Nacos cho từng business request** trong mô hình thông thường; app có giá trị trong Spring Environment/runtime.

### 6.1. Control plane và application plane

- **Control plane:** nơi phát hành, lưu/đọc/subscribe config, thay đổi chính sách.
- **Application plane:** dùng timeout, rate limit, feature flag để xử lý HTTP/messages.
- **Operations plane:** audit thay đổi, alerts, lịch sử, rollbacks và incident response.

Một lỗi control plane có thể làm **startup/refresh thất bại**; không nên mặc định kill mọi Pod đang phục vụ khi một kết nối Nacos chập chờn.

### 6.2. Network và credentials

- Spring Boot app trong **ACK/ECS/SAE** kết nối MSE Nacos qua endpoint do Console cấp.
- Network phải thông qua VPC/routing/Security Group tương ứng; không tự ghép public host/port.
- Nếu client auth bật, identity phải có **read config** đúng Namespace/Group/Data ID.
- Pipeline release có quyền **update config** riêng; app thông thường **không cần update**.
- Nacos endpoints, TLS/auth và protocol có khác biệt theo engine/version, nên kiểm tra bảng hỗ trợ.

## 7. MSE managed Nacos và Nacos mã nguồn mở

| Khía cạnh | Self-hosted Nacos | MSE managed Nacos |
| --- | --- | --- |
| Server deployment | Tự quản lý ECS/ACK storage và upgrades | Alibaba Cloud managed engine |
| Console và config | Nacos Console/API | MSE Console + Nacos functionality |
| HA/backup | Tự thiết kế | Theo edition/service level |
| Config history/rollback | Theo Nacos version/config | MSE hỗ trợ trong phạm vi tài liệu |
| Canary release | Theo Nacos version/features | MSE có IP/tag canary với yêu cầu engine/client |
| Authentication/authorization | Cấu hình Nacos server/RBAC | MSE + RAM + client authentication |
| Configuration encryption | Plugin/key integration nếu tự quản | MSE + KMS theo edition/version |
| Monitoring/audit | Tự tích hợp | MSE/ActionTrail/SLS theo tài nguyên |
| Chi phí | Compute/storage/O&M | MSE instance + KMS/SLS/traffic/cost khác |

**Managed không đồng nghĩa miễn phí, mặc định bảo mật hoàn chỉnh hoặc tự động sync các môi trường.** Cần kiểm tra edition, region, VPC và chính sách vận hành.

## 8. Spring Cloud Alibaba: chọn đúng release train

Theo **SCA Release Notes 2025.x**:

| SCA | Spring Cloud | Spring Boot | Nacos client theo BOM |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0** | **3.0.3** |
| **2025.1.0.0** | **2025.1.0** | **4.0.0** | **3.1.1** |

Đây là **baseline published mapping**, không đảm bảo tùy tiện trộn Spring Boot patch/minor bất kỳ. Nacos client version khác **MSE Nacos server engine version**; kiểm tra tương thích server-client, nhất là namespace public, auth và encryption.

### 8.1. Thay đổi quan trọng giữa các nhánh

- **2025.0.x:** có đường tương thích Bootstrap cũ nhưng tài liệu khuyên dùng **spring.config.import**.
- **2025.1.x:** **không còn hỗ trợ bootstrap.yml/bootstrap.properties** cho Nacos Config.
- Với starter Nacos Config, nếu thiếu Nacos entry trong **spring.config.import**, app có thể báo: **The spring.config.import property is missing a nacos: entry**.
- Có thể tắt import check, nhưng điều này dễ che phụ thuộc/thiếu config; không nên là giải pháp mặc định.
- Tài liệu quick start 2025.0.x còn lưu ý nếu dùng **public namespace** hoặc namespace ID rỗng cần kiểm tra server Nacos 3.x theo hướng dẫn.

### 8.2. Tránh hướng dẫn lỗi thời

Một tutorial cũ có thể viết:
- Spring Boot 2.x.
- Spring Cloud Greenwich/Hoxton.
- Nacos configs ở **bootstrap.yml**.
- Trường shared-configs/extension-configs với precedence riêng của 2021.x.

Không áp thẳng vào Spring Boot 3.5/4.0 với SCA 2025.x. Đọc **release notes + SCA Nacos Advanced Guide của đúng nhánh** trước khi migrate.

## 9. Maven BOM cho Spring Boot 3.5 và SCA 2025.0

Ví dụ dùng Spring Boot 3.5.0, Spring Cloud 2025.0.0 và SCA 2025.0.0.0 theo published compatibility table. **Chưa được build/test runtime** trong bài học.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.training</groupId>
  <artifactId>order-service</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>2025.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
      <dependency>
        <groupId>com.alibaba.cloud</groupId>
        <artifactId>spring-cloud-alibaba-dependencies</artifactId>
        <version>2025.0.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
    </dependency>
  </dependencies>
</project>
~~~

### 9.1. Starter cần đúng phạm vi

Nếu chỉ dùng **Nacos Config**, không bắt buộc thêm **Nacos Discovery**. Nếu service cần đăng ký và khám phá, thêm **spring-cloud-starter-alibaba-nacos-discovery**. Ít starters giảm auto-configuration conflicts và security surface.

### 9.2. BOM không thay engine compatibility test

Trước khi đưa production:
- Xác minh SCA release và Nacos server engine version.
- Kiểm tra Spring Boot Actuator, Jackson và Java runtime.
- Kiểm tra MSE client auth/KMS extension tương thích.
- Xem Spring dependency tree, vulnerability advisories.
- Thử startup khi Nacos đang sẵn sàng và khi tạm thời không liên lạc được.

## 10. application.yml: kết nối Nacos Config bằng spring.config.import

Đây là mẫu **không chứa credential thật** cho SCA 2025.0.x:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
  cloud:
    nacos:
      config:
        server-addr: "REPLACE_WITH_MSE_NACOS_VPC_ENDPOINT:8848"
        namespace: "REPLACE_WITH_REAL_NAMESPACE_ID"
        group: "ORDER_PLATFORM"
server:
  port: 8080
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**Chỉ là cấu hình khung.** Địa chỉ/port **8848** thường gặp trong tài liệu Nacos, nhưng MSE có endpoint/port thực và protocol/client restrictions riêng: sao chép từ **MSE Console**. Nếu client auth bật, cấu hình credential provider/RAM role theo bản engine và SCA được hỗ trợ; không viết AK/SK trực tiếp vào Git.

### 10.1. Ý nghĩa từng phần

- **spring.application.name:** tên app Spring, không tự quyết Data ID theo nhánh mới.
- **spring.config.import:** khai báo config remote cụ thể ứng dụng phải tải.
- **nacos:order-service.yaml?group=ORDER_PLATFORM:** Data ID order-service.yaml, Group ORDER_PLATFORM.
- **spring.cloud.nacos.config.namespace:** **ID** namespace mục tiêu.
- **server-addr:** endpoint Nacos/MSE.
- **server.port:** local application HTTP port, **không** phải port Nacos.

### 10.2. Required so với optional

~~~yaml
spring:
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
      - "optional:nacos:noncritical-ui.yaml?group=SHARED_BASE"
~~~

- **nacos:** dành cho cấu hình **bắt buộc**, khi thiếu/không tải được nên fail fast theo ConfigData.
- **optional:nacos:** dành cho nội dung **có thể thiếu**, phải có local defaults hợp lệ.
- Không dùng optional để “sửa” quyền truy cập prod hoặc sai namespace.
- Khi ứng dụng có cả required và optional items, hãy test chính xác behavior của nhánh/SDK khi **Nacos server unavailable vs Data ID not found**.

### 10.3. Lựa chọn Group cho từng import

SCA Advanced Guide 2025.x cho phép **?group=...** để override Group mặc định. Điều này hữu ích khi app đọc một config riêng và một config chung được phê duyệt. Nhưng **tổ hợp keys phải được ghi thành hợp đồng**, tránh team A bất ngờ sửa Group và ảnh hưởng team B.

### 10.4. Tắt refresh trên một import

Ví dụ chính thức mô tả tham số:

~~~yaml
spring:
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
      - "optional:nacos:static-runtime.yaml?group=SHARED_BASE&refreshEnabled=false"
~~~

Dòng thứ hai **không lắng nghe refresh động** theo cấu hình import. Điều này phù hợp với config cần **rollout/restart có kế hoạch** thay vì thay đổi giữa lúc app phục vụ request.

## 11. Tạo cấu hình trên MSE Console

Theo **MSE Create Configuration** cập nhật 03/2026, luồng chính:

1. Đăng nhập MSE Console bằng **RAM identity được cấp quyền**.
2. Chọn đúng **region** (ví dụ region có ACK/ECS app).
3. Vào **Microservices Registry → Instances**.
4. Chọn Nacos engine instance đã tạo.
5. Mở **Configuration Management → Configurations**.
6. Chọn **Namespace** từ danh sách.
7. Chọn **Add Configuration**.
8. Nhập **Data ID = order-service.yaml**, **Group = ORDER_PLATFORM**.
9. Chọn **Configuration Format = YAML**.
10. Nhập nội dung config minh họa, không secrets.
11. Xem **Diff/Review** nếu workflow có hỗ trợ, ghi mô tả owner/ticket.
12. Chọn **Release** để publish, xác minh xuất hiện đúng Namespace/Group.
13. Khởi động sandbox consumer và kiểm tra property được tải.
14. Kiểm tra listeners/metrics và ghi config version.

### 11.1. Nội dung Data ID mẫu

~~~yaml
checkout:
  max-items: 20
  allow-coupons: false
  payment-timeout-ms: 2500
resilience:
  payment-retry:
    max-attempts: 1
  inventory:
    request-timeout-ms: 1200
observability:
  sampling-rate: 0.1
~~~

Dữ liệu không chứa secrets và chỉ có các con số giả lập. Nên có **schema validation** vì publish YAML parse hợp lệ chưa bảo đảm các giá trị business hợp lệ.

### 11.2. Data ID content được quản lý theo một phiên bản

Với một Data ID chứa nhiều properties, **publish là cập nhật nội dung item**, không nên coi như atomic update trên mọi services đang subscribe. Clients có thể áp dụng không cùng thời điểm. Nếu nhiều Data IDs cần đổi đồng bộ, phải thiết kế **versioned rollout** hoặc app-side compatibility logic.

## 12. Mô hình publish, listen và refresh

~~~mermaid
sequenceDiagram
    participant DEV as Publisher/MSE Console
    participant N as Nacos Config
    participant A as Order Pod A
    participant B as Order Pod B
    DEV->>N: Publish new Data ID revision
    N-->>A: Notify/Deliver update to listener
    N-->>B: Notify/Deliver update to listener
    A->>A: Update Spring config / refresh supported beans
    B->>B: Update Spring config / refresh supported beans
    Note over A,B: Hai Pods có thể áp dụng tại thời điểm khác nhau
    A-->>DEV: Metrics/report config revision
    B-->>DEV: Metrics/report config revision
~~~

### 12.1. Publish đã thành công chưa chắc toàn bộ app đã áp dụng

Phân biệt:
1. **Publisher thành công:** Nacos đã lưu revision.
2. **Config listener nhận update:** client nhận được nội dung mới.
3. **Application property được refresh:** Spring Environment/bean chuyển sang giá trị mới.
4. **Business behavior mới hoạt động đúng:** các requests/threads/connection pools phản ánh cấu hình.
5. **SLO và business invariants vẫn đạt:** change được chấp nhận vận hành.

Chỉ nhìn **Release succeeded** trong Console là chưa đủ cho một thay đổi rủi ro cao.

### 12.2. Listener không nhất thiết đồng nghĩa refresh mọi bean

Một bean lấy property qua constructor hoặc cache value lúc startup có thể không thay khi Nacos update. Cần:
- Sử dụng **@RefreshScope** tại bean phù hợp khi Spring Cloud refresh hỗ trợ.
- Hoặc đọc giá trị từ **Environment** trong thời điểm sử dụng (nếu cần), nhưng phải đánh giá performance/consistency.
- Với **@ConfigurationProperties**, kiểm tra cơ chế binding/refresh của phiên bản thực.
- Với HttpClient/DB connection pool, có thể cần **reconfigure/restart** để thay config an toàn.
- Kiểm tra các requests đang chạy lúc refresh; tránh một workflow dùng một nửa config cũ, nửa mới.

### 12.3. Config không phải transaction toàn cụm

Nếu có 100 Pods:
- 90 Pods nhận revision mới trong vài giây.
- 10 Pods bị mất mạng tới Nacos.
- Trong thời gian lệch, hai behavior có thể đồng tồn tại.

Cần thiết kế **backward compatibility**, phased rollout, config revision observability và rollback. Với policy thanh toán, không yêu cầu “mọi Pod thay ngay tức thì” nếu không có cơ chế bảo đảm mạnh hơn ở application/business data layer.

## 13. Thứ tự ưu tiên cấu hình trong Spring Boot và nhiều Data IDs

Ứng dụng Spring Boot thường có nhiều nguồn cấu hình:
- Giá trị mặc định trong code.
- application.yml/application-prod.yml đóng gói cùng JAR.
- Spring profiles và externalized config files.
- Nacos remote Data IDs qua **spring.config.import**.
- Environment variables, system properties và command-line arguments.
- Các PropertySources do thư viện/agent thêm.

### 13.1. Vì sao dễ nhầm precedence?

Giả sử application.yml có:

~~~yaml
checkout:
  max-items: 10
spring:
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
~~~

Còn Nacos order-service.yaml có:

~~~yaml
checkout:
  max-items: 20
~~~

Theo **Spring ConfigData** cơ chế import, config nhập từ Nacos được đưa vào PropertySources/ConfigData theo thứ tự xác định của framework. Trong cấu hình thông thường, property imported có thể override property cùng tên ở tài liệu khai báo import; **nhưng không suy ra một bảng ưu tiên tuyệt đối** cho mọi profile, system property, env và nhiều imports nếu chưa kiểm tra trên phiên bản thực.

### 13.2. Test precedence bằng runtime thay vì đoán

Trong sandbox:
1. Đặt checkout.max-items ở application.yml = 10.
2. Đặt checkout.max-items ở Nacos = 20.
3. Khởi động app và đọc property thực tế.
4. Thêm một **environment variable** được Spring Boot map tới checkout.max-items = 30 theo convention phù hợp.
5. Đọc lại property và ghi nguyên nhân nguồn nào thắng.
6. Thử profile-specific application-prod.yml và nhiều Nacos Data IDs.
7. Xem **Spring Environment**/Actuator env ở sandbox với **sanitization**; không expose secrets.
8. Pin release train/test lại sau nâng Spring Boot/SCA.

### 13.3. Nhiều imports: tránh key collision

~~~yaml
spring:
  config:
    import:
      - "nacos:shared-logging.yaml?group=SHARED_BASE"
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
~~~

Một convention nên quy định:
- Shared logging chỉ chứa **observability.***.
- Order-service chứa **checkout.*** và **resilience.***.
- Không đặt cùng key **checkout.max-items** ở cả hai files rồi phụ thuộc vào thứ tự mơ hồ.
- Nếu cần override, viết integration test chứng minh **thứ tự, profile và precedence** trên version đang chạy.

**Nhiều Data IDs không tạo transaction cross-item**. Nếu sửa Data ID A rồi B, consumer có thể nhìn thấy cấu hình A mới và B cũ trong giai đoạn chuyển tiếp.

### 13.4. Spring profile không quyết định Group trừ khi khai báo

Nếu app bật profile **prod**, Nacos vẫn đọc đúng **Data ID và Group** trong import, chứ không tự động chuyển từ ORDER_PLATFORM sang ORDER_PLATFORM_PROD nếu chưa định nghĩa convention/import tương ứng. Tài liệu SCA 2025.x mới nhấn mạnh explicit ConfigData import; không dựa vào những hành vi auto-load implicit từ nhánh cũ.

## 14. Spring Boot code: đọc và làm mới thuộc tính

Có nhiều cách tiêu thụ Nacos properties trong Spring:

| Cách | Sử dụng | Rủi ro |
| --- | --- | --- |
| **@Value** vào field startup | Ít thuộc tính đơn giản | Giá trị có thể không refresh nếu bean không được tái tạo |
| **@RefreshScope** + @Value | Làm mới bean khi config refresh | Bean lifecycle, scoped proxy và in-flight requests |
| **@ConfigurationProperties** | Nhóm cấu hình typed + validation | Cần xác minh binding/refresh trên Spring version |
| **Environment.getProperty** | Đọc property tại thời điểm cần dùng | Read overhead/không snapshot consistency của nhiều properties |
| **Nacos Java SDK Listener** | Callback trực tiếp khi Nacos config thay đổi | Phải tự parse, validate và bảo vệ thread-safety |
| **Spring Cloud Bus/Actuator refresh** | Refresh nhiều instances qua event/endpoint theo cấu hình | Không thay policy canary/approval; cần secure endpoint |

### 14.1. Ví dụ @ConfigurationProperties

~~~java
// Imports của Spring Boot rút gọn cho mục đích học tập.
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

@Validated
@ConfigurationProperties(prefix = "checkout")
public class CheckoutSettings {
    @Min(1)
    @Max(100)
    private int maxItems = 10;
    private boolean allowCoupons = false;
    @Min(100)
    @Max(30000)
    private int paymentTimeoutMs = 2500;

    public int getMaxItems() { return maxItems; }
    public void setMaxItems(int value) { maxItems = value; }
    public boolean isAllowCoupons() { return allowCoupons; }
    public void setAllowCoupons(boolean value) { allowCoupons = value; }
    public int getPaymentTimeoutMs() { return paymentTimeoutMs; }
    public void setPaymentTimeoutMs(int value) {
        paymentTimeoutMs = value;
    }
}
~~~

Đây là **POJO mẫu**, cần đăng ký **@EnableConfigurationProperties(CheckoutSettings.class)** hoặc quét **@ConfigurationPropertiesScan**, bổ sung Jakarta Validation implementation nếu muốn runtime validation. Nội dung Nacos đang minh họa dùng tiền tố **checkout** để khớp class này.

### 14.2. Endpoint minh họa đọc giá trị

~~~java
// Demo sandbox, không expose thông tin nội bộ nhạy cảm trên public API.
@RestController
@RequestMapping("/internal/demo")
public class CheckoutDebugController {
    private final CheckoutSettings settings;

    public CheckoutDebugController(CheckoutSettings settings) {
        this.settings = settings;
    }

    @GetMapping("/max-items")
    public int maxItems() {
        return settings.getMaxItems();
    }
}
~~~

Nếu property source đổi nhưng bean chưa refresh/rebind theo cơ chế phiên bản, endpoint có thể vẫn trả giá trị cũ. Đây là **một phép thử**, không phải khẳng định cứ publish Nacos là bean tự đổi.

### 14.3. Dùng @RefreshScope khi có cơ sở

~~~java
// Minh họa @RefreshScope, cần spring-cloud-context và refresh event đúng.
@RefreshScope
@Component
public class CheckoutPolicy {
    private final Environment env;

    public CheckoutPolicy(Environment env) {
        this.env = env;
    }

    public boolean allowCoupons() {
        return env.getProperty(
            "checkout.allow-coupons", Boolean.class, false);
    }
}
~~~

Cần xác minh với SCA 2025.x rằng Nacos listener/refreshEnabled tạo đúng refresh event và bean scoped được tái tạo. **Không đặt @RefreshScope tùy tiện lên DataSource, TransactionManager hoặc đối tượng critical state** nếu chưa test. Connection pools/socket clients có lifecycle và in-flight operations, có thể cần rolling restart an toàn.

### 14.4. Mẫu giữ snapshot cấu hình nhất quán cho một request

Nếu nghiệp vụ cần nhiều properties phải thay cùng lúc (ví dụ checkout max amount, discount rate, retry mode):
- Đóng gói thành **một immutable policy object**.
- Parse/validate toàn bộ config mới ở thời điểm nhận.
- Atomically replace reference nếu validate pass.
- Một request đọc **một snapshot** trong thời gian xử lý.
- Trường hợp rollout nhiều services, dùng explicit **policyVersion** trong event/API và backward compatibility.

Nacos chỉ giao **content**; tính atomic của nhiều business fields và requests là phần triển khai ứng dụng.

## 15. Nacos Java SDK: get, listen và publish

Không phải mọi ứng dụng đều dùng SCA. Nacos Java SDK tự có **ConfigService**:
- **getConfig(dataId, group, timeoutMs)**.
- **addListener(dataId, group, listener)**.
- **removeListener(dataId, group, listener)**.
- **publishConfig(dataId, group, content)** theo phân quyền.

Theo tài liệu Nacos SDK, **namespace được chọn lúc khởi tạo ConfigService**, còn get/listen sử dụng **Data ID + Group**.

### 15.1. Ví dụ listener đơn giản

~~~java
// Nacos Java SDK pseudocode; cần import và khởi tạo ConfigService
// bằng endpoint + namespace + credential provider đúng môi trường.
ConfigService configService = createSandboxConfigService();

String dataId = "order-service.yaml";
String group = "ORDER_PLATFORM";

Listener listener = new Listener() {
    @Override
    public Executor getExecutor() {
        return null; // SDK xử lý default executor theo version.
    }

    @Override
    public void receiveConfigInfo(String content) {
        // Không log toàn bộ content vì có thể chứa secret.
        validateSchemaThenUpdateNonSensitiveState(content);
    }
};

String initial = configService.getConfig(dataId, group, 5000);
validateSchemaThenUpdateNonSensitiveState(initial);
configService.addListener(dataId, group, listener);
~~~

**Ví dụ mang tính khái niệm**. Trong ứng dụng production, việc đăng ký listener cần tránh mất event giữa getConfig và addListener; tài liệu Nacos có **getConfigAndSignListener** để thực hiện lấy giá trị hiện tại và đăng ký listener đồng bộ hơn. Quản lý exception/callback thread, validation, memory visibility và tắt listener khi shutdown.

### 15.2. Không publish config từ every application instance

Một service chỉ **đọc cấu hình** nên không có quyền **UpdateNacosConfig**. Đặt quyền publish ở CI/CD role hoặc nhóm operators được ủy quyền. Nếu app Pod bị xâm nhập nhưng chỉ có quyền read Data ID được phép, kẻ tấn công khó sửa rules của cả cụm.

### 15.3. CAS giúp giảm ghi đè cấu hình song song

Nacos SDK mới có publish config dạng **Compare-And-Swap (CAS)** dựa trên version/hash metadata theo API. Nó giúp tránh operator A vô tình ghi đè thay đổi của B khi thực hiện automation.

Với MSE Console, dùng **Diff/History** và approver, nhưng không giả định tất cả đường API hoặc mọi engine version đều cung cấp optimistic locking mạnh. Nếu tự viết publisher, cần kiểm tra API/CAS thực tế trước khi nói rằng update đã được bảo vệ khỏi lost update.

## 16. Quản lý thay đổi cấu hình là một quy trình

Một cấu hình production phải có **người sở hữu, nguồn chân lý và phạm vi**.

~~~mermaid
flowchart TD
    NEED["Business/Incident yêu cầu đổi config"] --> PROPOSE["PR: before/after + reason + risk"]
    PROPOSE --> CHECK["Schema, security, integration validation"]
    CHECK --> APPROVE{"Owner/Reviewer duyệt?"}
    APPROVE -->|Không| REJECT["Không publish"]
    APPROVE -->|Có| STAGING["Publish staging + smoke/load tests"]
    STAGING --> CANARY["Canary config trên nhóm Pods"]
    CANARY --> METRICS["Listener, applied version, SLO, business invariants"]
    METRICS --> PASS{"Pass acceptance gates?"}
    PASS -->|Không| ROLLBACK["Stop canary / Rollback config"]
    PASS -->|Có| RELEASE["Full release hoặc mở dần scope"]
    RELEASE --> AUDIT["Audit event + version + owner"]
    AUDIT --> REVIEW["Post-change review + cleanup"]
~~~

### 16.1. Nội dung Change Request

| Trường | Ví dụ |
| --- | --- |
| Change ID | CFG-2026-TEST-014 |
| Service | order-service |
| Namespace | prod-namespace-ID do MSE cấp |
| Group | ORDER_PLATFORM |
| Data ID | order-service.yaml |
| Chủ sở hữu | Order team |
| Người phê duyệt | Team lead + SRE cho change rủi ro |
| Khác biệt | max-items 20 → 25 |
| Mục tiêu | Cho phép giỏ hàng lớn hơn trong campaign |
| Rủi ro | Tăng checkout DB writes / request size |
| Sandbox tests | YAML/schema/performance smoke |
| Canary scope | 1–2 instances hoặc tag canary |
| Cửa sổ triển khai | Theo lịch release được duyệt |
| Rollback | Quay về revision trước, kiểm tra listeners |
| Bằng chứng | Audit event, metrics, dashboard snapshots |

**Không ghi** secret plaintext hoặc config content nhạy cảm trong ticket/chat/CI logs.

### 16.2. Thay config phải có owner, không chỉ có editor

Một người được cấp quyền Console không có nghĩa họ **có thẩm quyền nghiệp vụ** để sửa payment retry, tax rate hoặc permission switches. Quy trình **separation of duties** nên phân vai:
- Requester.
- Data/config owner.
- Security reviewer khi có auth/secret/data exposure.
- Publisher/operator (CI/CD).
- Observer/auditor.

Các vai trò có thể được kiêm nhiệm ở nhóm nhỏ, nhưng quyền root/full-access không nên là đường publish mặc định.

### 16.3. Tiêu chí “thay đổi không thành công”

Change được coi thất bại nếu:
- Một tỷ lệ Pods không nhận config mới.
- SLO p95/p99 hoặc error rate vượt ngưỡng.
- Bất kỳ business invariant quan trọng bị vi phạm.
- Có lỗi parse/bind của một ứng dụng.
- App chạy version không thống nhất mà không nằm trong giai đoạn canary.
- Quyền client bị từ chối sau khi bật auth.
- Không thể chứng minh đã dọn/rút config thử nghiệm.

Publish thành công chỉ là **một điều kiện kỹ thuật**, không phải **thành công vận hành**.

## 17. Canary release Nacos Config trên MSE

Theo tài liệu **MSE Configure a Canary Release, 20/06/2026**, MSE hỗ trợ đẩy config cho **một phần instances** trước khi full release.

### 17.1. IP-based canary

Thích hợp cho số lượng instances nhỏ và IP ổn định:

1. Mở **Configuration Management → Configurations** ở đúng Nacos instance/Namespace.
2. Chọn Data ID/Group và **Edit**.
3. Chọn **IP-based Canary Release**.
4. Chọn IP của **application nodes đang subscribe**.
5. Xem so sánh cấu hình chính thức và bản canary.
6. Chọn **Canary Release**.
7. Xác nhận đúng listeners và giá trị tại các nodes.
8. Theo dõi SLO và business invariants.
9. Nếu ổn, **Full Release**; nếu lỗi, **Stop Canary Release**.

**Giới hạn:** Với Nacos Client 1.x đi qua SLB, IP client có thể không được nhận diện chính xác. Trong ACK/Kubernetes, Pod IP thay đổi khi reschedule; canary theo IP dễ hết hiệu lực hoặc lệch scope.

### 17.2. Tag-based canary

MSE tài liệu 2026 nêu các ngưỡng hỗ trợ:
- **MSE Nacos engine ≥ 2.2.3.3**.
- **Nacos open-source Client ≥ 2.3.2** để dùng custom application tags.
- **Nacos Client ≥ 2.4.2** khi inject tag qua environment variables theo hướng dẫn.

Tag tích hợp thường dùng: **nacos.config.gray.label**.

Ví dụ một nhãn canary logic:

~~~text
Application: order-service
Namespace:  prod-id
Group:      ORDER_PLATFORM
Data ID:    order-service.yaml
Tag key:    nacos.config.gray.label
Tag value:  checkout-canary
Scope:      tập Pods có nhãn checkout-canary theo Nacos client config
~~~

Các field chỉ là mô tả logical configuration. Tag được đưa vào client bằng **properties/JVM args/env** theo version hỗ trợ; không mặc định một nhãn Kubernetes Pod bất kỳ sẽ tự được truyền tới Nacos SDK. Phải xác minh trong **MSE listener query**.

### 17.3. Lưu ý với Nacos Client 2025.x

SCA 2025.0.0.0 dùng Nacos client 3.0.3 và 2025.1.0.0 dùng 3.1.1 theo release notes, nhưng **điều đó chưa tự xác nhận mọi MSE engine version và tag-injection method có hoạt động giống nhau**. Cần test end-to-end với MSE/Nacos/SCA combination cụ thể, không chỉ so sánh số phiên bản.

### 17.4. Config canary khác traffic canary

- **Config canary:** một số application instances nhận **config revision khác**.
- **Traffic canary:** gateway/governance định tuyến một phần requests tới version/instances.

Hai cơ chế có thể kết hợp nhưng **không phải cùng tính năng**. Nếu chỉ config-canary trên Pod A mà traffic không tới Pod A, bạn có thể không quan sát được tác động. Cần phối hợp labels/routing, đảm bảo business cohorts hợp lệ và có rollback.

### 17.5. Kiểm tra đúng đối tượng canary

- Đếm số listeners phù hợp tag.
- Query listener version và push status.
- Đọc applied config revision qua một endpoint nội bộ **không lộ secret** hoặc metrics label.
- Kiểm tra traffic thật có đi qua instances canary.
- Đảm bảo không có Pod ngoài scope nhận config canary.
- Sau Full Release, không còn stale version kéo dài ngoài ngưỡng cho phép.

## 18. Lịch sử phiên bản, diff và rollback trong MSE

Theo tài liệu **MSE View Historical Versions, cập nhật 13/08/2026**, MSE lưu **lịch sử thay đổi cấu hình trong 30 ngày** cho tính năng được mô tả. Tại Console:

1. Chọn region → MSE Registry instance.
2. Vào **Configuration Management → Versions**.
3. Chọn Namespace.
4. Nhập cả **Data ID và Group**; chúng là trường bắt buộc khi tìm lịch sử.
5. Xem từng revision, timestamp, operator metadata.
6. Chọn bản trước, xem nội dung/diff.
7. Nếu cần **Roll Back** để phục hồi giá trị.
8. Kiểm tra listeners/apply và SLO sau rollback.

### 18.1. 30 ngày không phải audit retention vĩnh viễn

**MSE Console lịch sử 30 ngày không thể tự mở rộng bằng tùy chọn trong tính năng này.** Để giữ chứng cứ lâu hơn:
- GitOps repo giữ approved non-secret desired config.
- ActionTrail events/SLS có retention riêng.
- Artifact manifest phiên bản config được ký/bảo vệ.
- Ticket/change management có approver và rationale.
- Không lưu secret plaintext trong Git/audit log.

Nếu luật/hợp đồng yêu cầu lưu lâu hơn 30 ngày, phải thiết kế audit pipeline độc lập theo policy.

### 18.2. Khôi phục config không tự rollback side effects

Nếu config mới cho phép 100% khách dùng coupon và tạo hàng nghìn đơn, quay về config cũ **không xóa đơn** hoặc hoàn tiền đã phát sinh. Phải có:
- Incident response.
- Reconciliation và business compensation.
- Config rollback.
- Data corrections có approval riêng.
- Kiểm tra event processing tiếp diễn khi configs bị đảo.

**Config rollback ≠ database rollback**.

### 18.3. Khi hai người cùng sửa một Data ID

Tình huống:
- A mở bản v1 lúc 09:00.
- B sửa và publish v2 lúc 09:05.
- A vẫn mở v1 và publish thay đổi lúc 09:10.

Nếu không so version/diff/CAS, A có thể ghi đè B. Cần:
- Trước publish xác nhận revision hiện tại.
- Diff so với base revision đã review.
- CAS/optimistic update nếu API hỗ trợ.
- Quy định một pipeline owner hoặc merge queue cho cùng namespace/group/dataId.
- Audit operator và rollback nhanh nếu lost update.

## 19. Listener query: làm sao biết các Pods đã nhận thay đổi?

MSE có **Configuration Listening Query**, cho phép kiểm tra các ứng dụng đang subscribe Data ID/Group và tình trạng push.

### 19.1. Quy trình xác minh sau publish

1. Chọn đúng MSE Nacos instance và namespace.
2. Tìm Data ID/Group.
3. Mở **Listening Query**.
4. Kiểm tra số listeners và node identity/IP/tags.
5. Với canary, xác minh nodes thuộc scope và revision/push status.
6. Đối chiếu số Pods expected trên ACK với listeners thực.
7. Kiểm tra startup/application logs, parse/bind errors.
8. Dùng metrics nội bộ báo **config_applied_revision** hoặc hash an toàn.
9. Kiểm tra business behavior ở canary và stable nodes.
10. Nếu thiếu listeners/áp dụng lỗi, dừng full release và điều tra.

### 19.2. Listener push success chưa chắc behavior success

Một listener báo “Push succeeded” có thể chỉ biết SDK nhận config, trong khi:
- Bean đã cache giá trị lúc startup.
- Parser reject nội dung.
- Connection pool không resize.
- Business method chỉ đọc config cũ.
- Có exception trong callback.
- App bị routing traffic đến version khác.

Cần **cả listener evidence lẫn app-level metrics/assertions**.

### 19.3. Khi không thấy listener

Kiểm tra theo thứ tự:
- Application thực sự có Nacos Config starter?
- Có spring.config.import tới Data ID đó?
- Namespace **ID**, Group và server-addr trùng không?
- Required import có startup errors?
- Client auth/RAM policy có read permission?
- Network/VPC/DNS/port/protocol mở đúng?
- Listener bị tắt bởi refreshEnabled=false?
- App đang chạy config version nào?
- Có profile/env override khiến app không dùng giá trị?

Không bắt đầu bằng cách cấp **AliyunMSEFullAccess** cho service account để “thử xem được không”.

## 20. Đồng bộ cấu hình giữa các namespaces và regions

MSE Configuration Management có thể **clone cấu hình** giữa namespaces trong cùng region và **export/import** giữa regions/instances theo phạm vi tài liệu.

### 20.1. Clone cùng region

1. Chọn source Namespace và items.
2. Chọn **Clone**.
3. Chọn destination Namespace.
4. Nếu có cùng Data ID+Group, xem **Configuration Conflicts**.
5. Dùng **View Diff** trước khi cho overwrite.
6. Chọn skip/overwrite theo change approval, không nhấn overwrite mặc định.
7. Kiểm tra destination config và listeners sau clone.
8. Chỉ publish/release prod sau staging acceptance.

### 20.2. Export/import khác region

Theo MSE docs 20/06/2026:
- Export items ra tệp ZIP.
- Nhập ZIP ở destination region/namespace.
- Xác định conflict policy: **Stop Import**, **Skip** hoặc **Overwrite**.
- Không chỉnh sửa trực tiếp ZIP export vì có thể gây lỗi import; nhập rồi sửa qua Console/pipeline theo quy định.
- Kiểm tra khả năng tương thích old/new Nacos export/import.
- Review nội dung có secrets trước khi đưa ZIP xuống máy/lưu artifact.

### 20.3. Đồng bộ không nên copy y nguyên secrets/endpoints

Thường có:
- **Cấu hình chung giữa môi trường:** thresholds ban đầu, feature definitions, standard timeouts.
- **Cấu hình riêng môi trường:** RDS/OSS endpoints, credentials, PSP mode, broker topic, tenant policies.

Nếu clone dev→prod toàn bộ mà không lọc:
- Prod có thể dùng mock payment provider.
- Dev có thể nhận prod RDS endpoint.
- Secrets bị xuất sang environment không được phép.
- Feature flags bị bật cho sai nhóm users.

Cần **template + environment overlays + approvals**, thay vì coi clone là publish an toàn.

### 20.4. Cross-region DR

Nacos config giữa hai regions không tự có strong global consistency. Khi disaster recovery:
- Giữ snapshot/desired configs theo quy trình.
- Xác minh namespace IDs khác nhau giữa engines.
- Chạy sync/diff theo RPO/RTO đã đề ra.
- Kiểm tra client auth và KMS region/key permissions.
- Thử startup ở DR region trước.
- Không tự định nghĩa failover chỉ bằng đổi server-addr nếu databases, MQ và OSS endpoints chưa chuyển.

## 21. MSE Nacos authentication và RAM authorization

Tài liệu MSE Nacos **2026** mô tả hai đường quyền:

1. **Console access:** RAM identity có thể quản trị MSE instance/config.
2. **Client authentication:** Nacos SDK/SCA client đọc/ghi qua engine connection với credential provider và instance-level switches.

Một số engine/edition có client auth **mặc định chưa bật**. Nên kiểm tra và bật theo **ConfigAuthEnabled**, **NamingAuthEnabled** khi dùng discovery, rồi phân quyền ít nhất.

### 21.1. Nguyên tắc least privilege

| Identity | Quyền đề xuất | Không cần |
| --- | --- | --- |
| order-service runtime | Query đúng ORDER_PLATFORM/order-service.yaml và shared nonsecret | Update config hoặc đọc payment secrets |
| payment-service runtime | Query payment Data IDs theo namespace prod | Đọc mọi namespaces |
| config publisher CI | Update đúng approved Group/Data IDs | Full-access trên mọi Nacos instances |
| SRE on-call | Read/audit/history, break-glass có hạn | Permanent root AccessKey |
| Security reviewer | Xem policy/change metadata theo scope | Xem secrets plaintext nếu không cần |
| Dev sandbox | Full sandbox scopes có giới hạn | Quyền write production |

### 21.2. Fine-grained RAM actions của MSE

Theo tài liệu **Fine-grained authentication for the configuration center, 08/09/2026**:

- **mse:QueryNacosConfig:** quyền đọc/get/listen config qua SDK.
- **mse:UpdateNacosConfig:** quyền publish/update config.
- Resource ARN có thể đi tới instance, namespace, group và dataId, với mẫu dạng:

~~~text
acs:mse:*:*:instance/<instance-id>/<namespace-id>/<group>/config/<data-id>
~~~

Đây là **định dạng giải thích**, thay placeholders theo đúng tài liệu MSE/RAM. Hãy dùng **RAM JSON Script Editor** khi các MSE custom actions không xuất hiện trong visual policy editor.

### 21.3. Minh họa RAM policy read-only

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "mse:QueryNacosConfig",
      "Resource": "acs:mse:*:*:instance/REPLACE_INSTANCE_ID/REPLACE_NAMESPACE_ID/ORDER_PLATFORM/config/order-service.yaml"
    }
  ]
}
~~~

**Đây là ví dụ policy minh họa**, cần thay instance ID/namespace ID, kiểm tra ARN syntax/region/account/wildcard scope và thử bằng một identity sandbox. Không dùng wildcard toàn account nếu chỉ cần một Data ID.

### 21.4. Bật authentication an toàn

1. Inventory clients đang kết nối tới engine.
2. Cấp read permissions theo Group/Data IDs.
3. Cấu hình client credential providers/roles được hỗ trợ.
4. Thử trên staging engine.
5. Bật **ConfigAuthEnabled** và nếu dùng Naming thì **NamingAuthEnabled** theo supported version.
6. Phát hiện unauthorized clients qua logs/metrics.
7. Migrate tất cả services và verify listener/registration.
8. Thu hồi AccessKeys cũ không còn sử dụng.
9. Theo dõi outage/permission errors sau cutover.

**Không bật auth đột ngột** trên production engine nếu ứng dụng chưa được chuẩn bị credentials: có thể khiến tất cả instances fail đọc/refresh config hoặc fail startup.

## 22. Secrets và KMS: không đặt mọi thứ vào YAML plaintext

Nacos Config rất hữu ích để phân phối **nonsecret runtime parameters**. Nhưng nó không nên trở thành nơi phát tán plaintext:
- Password database.
- AccessKey/SecretKey.
- Payment provider API token.
- OAuth client secret.
- Private signing keys.
- Customer personal data.

### 22.1. MSE configuration encryption

Tài liệu MSE **Configuration Encryption, 01/09/2026**:
- MSE Nacos config thông thường lưu dưới dạng **plaintext** nếu không bật encryption.
- MSE tích hợp **KMS** để encrypt/decrypt configs.
- Tính năng hỗ trợ theo edition, tài liệu đề cập **Developer, Professional và Serverless** editions với KMS requirements.
- Khi bật **Data Encryption** cho config, Data ID có thể được tự thêm tiền tố **cipher-** theo cơ chế UI.
- Client decryption có yêu cầu **version/SDK/KMS endpoint/role** và authorization phù hợp.

**Cẩn thận:** Nếu bạn đã tạo Data ID **cipher-order-service.yaml**, import phải trỏ đúng Data ID thực theo cách hỗ trợ; không tự coi Nacos tự giải mã với tên order-service.yaml ban đầu trong mọi trường hợp.

### 22.2. Encrypt at rest không giải quyết toàn bộ secret lifecycle

Ngay cả khi MSE lưu ciphertext:
- Client có quyền decrypt có thể nhận plaintext.
- Logs, heap dumps, debug endpoints vẫn có thể rò rỉ.
- AccessKey dài hạn vẫn có vòng đời rotation.
- Một config shared nhiều apps có thể mở rộng phạm vi đọc secret.

Với secrets quan trọng nên dùng **KMS/Secrets Manager** hoặc cơ chế credential provider thích hợp, phân quyền theo app/role, rotation và audit. Đừng đưa secret vào public Git repo hoặc in ra logs/Actuator.

### 22.3. Nguyên tắc config và secret riêng biệt

~~~yaml
# Nacos Config (không chứa secrets)
payment:
  provider:
    mode: "sandbox"
    request-timeout-ms: 2500
  retry:
    max-attempts: 1
  idempotency:
    enabled: true
~~~

API credentials của provider lấy từ **Secret Manager/runtime identity** được cấp quyền; không đưa key vào Nacos YAML trên chỉ vì tiện.

### 22.4. Quyền xem config không phải quyền xem mọi hệ thống

Runtime identity được cấp **QueryNacosConfig** không tự có quyền SELECT RDS hoặc OSS GetObject. Ngược lại nếu cả client đọc config có credentials với quyền RDS quá rộng, kẻ tấn công có thể lợi dụng credentials trong config để truy cập tài nguyên khác. Dùng **scoped service roles** và hạn chế secrets được chia sẻ.

## 23. Network, TLS và giảm bề mặt tấn công

- Sử dụng **private VPC endpoint** cho MSE Nacos khi app chạy trên ACK/ECS/SAE trong cùng network hoặc tuyến được phép.
- Kiểm tra Security Groups, ACL, DNS, vSwitch và endpoint/port đúng theo engine.
- Dùng TLS/transport encryption theo supported protocol/client version; không giả định mọi Nacos endpoint tự TLS.
- Không mở Nacos Console/public port cho Internet nếu không cần.
- Tách app runtime credentials (read) và pipeline publish credentials (write).
- Giới hạn management APIs và đăng nhập Console theo RAM/MFA/organization policy.
- Đánh giá cross-region traffic, egress costs và data residency.
- Không expose **/actuator/env, /actuator/configprops** hoặc endpoint debug chứa config ra Internet.
- Audit các máy dev/CI có thể export config ZIP vì ZIP có thể chứa secrets.

### 23.1. Configuration isolation khác network isolation

Chỉ tạo Namespace prod và dev trên cùng Nacos engine **không thay**:
- VPC network segmentation.
- RAM authentication/authorization.
- Database access policy.
- Kubernetes NetworkPolicy.
- Tenant-level auth.
- Secret encryption.

Nếu yêu cầu compliance/criticality cao, cân nhắc **riêng instance, account, region** thay vì dựa hoàn toàn vào Namespace logic.

## 24. Quan sát thay đổi và audit dài hạn

MSE Console cung cấp lịch sử và listener query; để ghi lại sự kiện xuyên services có thể kết hợp **ActionTrail + SLS + alerts**.

### 24.1. ActionTrail cho configuration change

Tài liệu MSE use case **11/03/2026** minh họa:
- MSE config update phát sinh management event, ví dụ **UpdateNacosConfig**.
- ActionTrail thu sự kiện.
- SLS truy vấn theo event.serviceName/eventName/region.
- SLS alert gửi thông báo qua integration như DingTalk webhook.

**Không mặc định đã bật đủ pipeline này** chỉ vì MSE instance tồn tại. Phải tạo trail, delivery/retention, filters và alert rules.

### 24.2. Nên lưu metadata gì?

- Timestamp UTC và region.
- Instance ID, namespaceId, group, dataId.
- Operator principal / CI job ID.
- Old/new revision identifier hoặc hash không tiết lộ nội dung.
- Change request ID, approver và risk classification.
- Canary scope và listener reachability.
- Results của schema validation/SLO gates.
- Rollback event nếu có.

**Không lưu plaintext config hoặc Secrets vào audit thông thường.** Khi cần chứng cứ về nội dung đã thay, dùng encrypted evidence store có quyền truy cập riêng và retention theo policy.

### 24.3. Metrics cho config delivery

| Metric gợi ý | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| expected_listeners | Số instances dự kiến subscribe | Không thấy listener ở 1 Pod |
| active_listeners | Số listeners hiện hành | Giảm bất thường |
| config_publish_total | Số changes theo scope | Release ngoài change window |
| config_delivery_errors | SDK push/pull failures | Tăng sau auth/network change |
| config_parse_errors | YAML/binding validation fail | Bất kỳ ở prod critical config |
| applied_revision | Revision app thực sự dùng | Lệch với planned version |
| change_to_applied_latency | Thời gian từ publish đến applied | Vượt rollout SLO |
| config_rollback_total | Số lần rollback | Tăng sau rollout |
| service_error_rate | 5xx/functional errors | Vượt threshold |
| p95_latency | User-facing latency | Tăng sau config change |

**Tên metrics là quy ước triển khai**, không mặc định mọi tên này đã có trong MSE/ARMS. Nên instrument application, exporter và dashboards tương ứng.

### 24.4. Kiểm tra SLO trước/giữa/sau publish

- Baseline 15–30 phút hoặc cửa sổ phù hợp.
- Canary cohort latency/errors/business metrics.
- So với stable cohort và biến động traffic.
- Nếu vượt ngưỡng, Stop Canary hoặc Rollback.
- Sau full release, kiểm tra drift theo Pod.
- Ghi kết luận/owner; không tuyên bố an toàn chỉ vì listener reported success.

## 25. GitOps và Configuration as Code

MSE Console tiện cho thao tác, nhưng dùng hoàn toàn click-ops dễ tạo **desired-state drift**:
- Config trong Git khác Console.
- Người trực chỉnh mà không review.
- Không biết Data ID nào đang được deploy.
- Rollback vượt 30-day history trở nên khó.

### 25.1. Mô hình quản trị đề xuất

~~~text
config-repository/
  environments/
    dev/
      order-service.yaml
      payment-service.yaml
    staging/
      order-service.yaml
      payment-service.yaml
    production/
      order-service.yaml
      payment-service.yaml
  schemas/
    order-service.schema.json
  metadata/
    owners-and-risk.yaml
  policies/
    allowed-changes.md
~~~

**Đây là cấu trúc minh họa**, không yêu cầu tạo các file này trong module hiện tại. Với credentials/PII, **không lưu plaintext** trong repo; dùng secret references hoặc encrypted secret workflow được phê duyệt.

### 25.2. Pipeline GitOps an toàn

1. Developer tạo PR thay đổi config.
2. Schema lint và semantic constraints chạy trên bản nháp.
3. Security scan chặn AK/SK/API tokens và unsafe endpoints.
4. Review bởi owner + SRE/Security theo mức rủi ro.
5. CI publish vào MSE Nacos staging qua **scoped UpdateNacosConfig**.
6. Integration tests kiểm tra Nacos import/refresh.
7. Canary production qua IP/tag theo supported feature.
8. Monitor listeners, app revision, p95/error/business invariants.
9. Promote full release hoặc stop/rollback.
10. Ghi changed revision/hash, ticket và audit event.
11. Đối chiếu desired Git vs actual MSE config định kỳ.
12. Khi drift xuất hiện, không auto-overwrite tùy tiện; xác minh có hotfix hợp lệ không.

### 25.3. Một policy gate mẫu

~~~yaml
# Policy manifest nội bộ minh họa, KHÔNG phải MSE API chính thức.
change:
  id: "CFG-TEST-014"
  owner: "order-team"
  reviewer_role: "sre"
  risk: "medium"
target:
  environment: "staging"
  group: "ORDER_PLATFORM"
  data_id: "order-service.yaml"
checks:
  yaml_valid: true
  schema_valid: true
  secrets_scanned: true
  canary_required: true
rollout:
  initial_scope: "tag=checkout-canary"
  abort_on_error_rate_percent: 1.0
  max_applied_delay_seconds: 120
rollback:
  restore_previous_revision: true
~~~

Tất cả ngưỡng là **ví dụ nội bộ**, không phải giới hạn mặc định của Alibaba Cloud. Manifest không chứa namespace ID/credential thật khi đưa vào public documentation.

## 26. Kiểm thử nội dung cấu hình trước khi publish

Nacos bảo đảm cơ chế lưu/tra/phân phối cấu hình theo phạm vi tính năng, nhưng **không bảo đảm giá trị YAML hợp lệ về nghiệp vụ**. Một tài liệu parse được vẫn có thể gây outage.

### 26.1. Những giá trị sai dù YAML hợp lệ

~~~yaml
checkout:
  max-items: -100
  payment-timeout-ms: 0
resilience:
  payment-retry:
    max-attempts: 99999
cache:
  ttl-seconds: 0
~~~

Đây là ví dụ **không an toàn**. Trước khi publish cần validation:

| Thuộc tính | Ràng buộc minh họa | Tại sao |
| --- | --- | --- |
| checkout.max-items | 1..100 | Ngăn giá trị âm/quá cao |
| checkout.payment-timeout-ms | 100..30000 | Ngăn timeout gần 0 |
| payment-retry.max-attempts | 0..3 | Chặn retry storm |
| cache.ttl-seconds | 10..86400 | Hạn chế load DB không cần |
| payment.provider.mode | Phù hợp môi trường | Không gọi PSP thật từ staging |
| logging.root-level | Không DEBUG nếu có PII trong prod | Chống lộ dữ liệu/chi phí |
| gateway.allowed-origins | Domain allowlist | Không mở CORS tùy tiện |

Ngưỡng là **mục tiêu giả định của bài thực hành**, không phải hạn mức dịch vụ Alibaba Cloud.

### 26.2. Chuỗi validation

1. Parse YAML/JSON và kiểm định cấu trúc.
2. Chặn duplicate keys/unknown properties theo chính sách.
3. Dùng JSON Schema hoặc Spring Boot typed properties validation.
4. Quét AccessKey/password/token và nhầm lẫn endpoint dev/prod.
5. Kiểm tra constraints liên thuộc nhiều fields.
6. So diff với revision được duyệt.
7. Chạy integration test bằng Spring Boot/SCA đúng release train.
8. Canary trong sandbox hoặc một cohort nhỏ.
9. Kiểm tra applied revision, SLO và business effect.
10. Chỉ full release nếu tất cả gates PASS.

### 26.3. Schema drift giữa hai phiên bản ứng dụng

Một ứng dụng v2 thêm **inventory.reserve-timeout-ms** còn v1 chưa hiểu. Khi v1/v2 tồn tại cùng lúc:
- Property mới có default an toàn không?
- Config mới có được v1 bỏ qua hoặc từ chối không?
- Config cũ có làm v2 fail startup không?
- Có rollback v2 mà không phải rollback Data ID mới không?
- Nên tách Data ID hay dùng **policyVersion** tương thích ngược?
- Có test start/refresh trên cả v1 và v2 không?

**Nacos không tự giải quyết tương thích phiên bản của code và config.**

## 27. Refresh runtime hay rolling restart?

Câu hỏi đúng không phải “Nacos có refresh không?” mà là **component này có hỗ trợ áp thay đổi khi đang chạy không?**

| Nhóm | Hướng chọn | Cần test |
| --- | --- | --- |
| Feature flag đơn giản | Dynamic canary | Logic request đang chạy, cache |
| Text hiển thị, một vài threshold | Dynamic nếu consumer code hỗ trợ | Binding và consistency |
| Client retries/timeouts | Dynamic cẩn trọng | Retry storm, old connections |
| Thread pool/connection pool | Reconfigure/rolling restart | Active work, thread safety |
| JDBC URL/credentials | Secret rotation/rolling restart | Transaction, pooled connections |
| Consumer group/topic | Planned redeploy | Rebalance, offsets, at-least-once |
| Nacos Namespace/endpoint | Planned cutover | Config client lifecycle |
| Tenant auth/security policy | Review cao, often coordinated rollout | Bypass khi mixed versions |
| Schema của RDS | Database migration | Không phải Nacos refresh |

### 27.1. Một policy snapshot cho một request

Khi đổi cùng lúc các giá trị về discount rate, max order amount và payment retry:
- Parse **cả nội dung mới** và validate trước.
- Tạo **immutable policy snapshot** có version.
- Atomically swap reference cho code mới.
- Một request chỉ dùng một snapshot trong toàn workflow.
- Lưu **business policyVersion** ở event/transaction record nếu cần replay.

Nacos publish một document; **không tự bảo đảm sự nhất quán xuyên nhiều requests, Data IDs hoặc services**.

### 27.2. Thay nhiều flags phụ thuộc nhau

Thứ tự an toàn:
1. Deploy code hiểu cả config cũ và mới.
2. Publish các trường mới ở trạng thái disabled.
3. Canary service v2.
4. Bật feature mới cho cohort nhỏ.
5. Đo SLO/business metrics.
6. Mở rộng traffic rồi mới bỏ config cũ.

Không đổi nhiều Data IDs rồi mặc định tất cả Pods sẽ nhận trong cùng một transaction toàn hệ thống.

## 28. Capacity, cache và sự cố kết nối Nacos

Nacos có quota/capacity và cơ chế **server local dump/client snapshots** phụ thuộc version. **Không dùng Nacos Config như database/OSS** để lưu CSV lớn, PII hoặc hàng triệu business records.

### 28.1. Cache không là nguồn chân lý mới

- Source of truth là trạng thái cấu hình chính thức trên Nacos persistence/control plane.
- Server local dumps/cache giúp phục vụ reads/recovery.
- Client có khả năng cache/failover theo SDK/version.
- Cập nhật cache giữa nodes có thể không tức thì.
- Không sửa dump files trực tiếp để “ép config mới” trên Nacos managed.

### 28.2. Lỗi Nacos khi application đang chạy

- Pod đã tải config **có thể** tiếp tục chạy bằng giá trị cache.
- Config update mới có thể không được nhận cho tới khi kết nối phục hồi.
- Pod cold-start với **required nacos:** có thể fail startup.
- Pod dùng **optional:nacos:** có thể khởi động với default nhưng sai business/safety.
- Nacos outage không nên tự kéo theo restart tất cả Pods qua liveness probe.

### 28.3. Kubernetes health probes

SCA docs 2025.x cảnh báo: Nacos HealthIndicator mặc định tắt; nếu bật rồi dùng toàn bộ /actuator/health cho **liveness**, một network glitch tới Nacos có thể khiến hàng loạt Pods restart dù business code vẫn khỏe.

- **Liveness:** process có bị kẹt không?
- **Readiness:** Pod hiện có thể xử lý requests theo contract không?
- **Nacos health:** diagnostic/alert độc lập theo scope.
- Kiểm tra cold/warm startup và fallback thực trên version đang dùng.

## 29. Troubleshooting theo các lớp

| Lỗi | Nguyên nhân điển hình | Kiểm tra |
| --- | --- | --- |
| Missing nacos import error | Có starter nhưng thiếu spring.config.import | application.yml, SCA version |
| Không tải Data ID | Sai namespace/group/Data ID | Tra exact triple |
| Đọc staging khi chạy prod | Namespace ID sai hoặc endpoint sai | Runtime config/env |
| App dùng fallback nguy hiểm | optional import/default không an toàn | Startup policy |
| 403 unauthorized | ConfigAuthEnabled, RAM policy, role/token | QueryNacosConfig scope |
| Console được, SDK không được | Console permission khác client auth | Engine-level credential |
| Nacos connection refused | VPC/DNS/SG/port/protocol | Endpoint MSE Console |
| Publish xong app vẫn cũ | Listener, bean cache/refresh | Listening Query, applied revision |
| Chỉ vài Pods đổi giá trị | Tag canary, network/cached state | Listener status/labels |
| IP canary không ổn định | IP Pods đổi khi reschedule | Tag canary nếu version hỗ trợ |
| Tag canary không match | Inject tag sai hoặc SDK cũ | Engine/client matrix |
| Concurrent overwrite | Hai người cùng sửa Data ID | Revision/diff/CAS |
| KMS Data ID sai | cipher- prefix/SDK decrypt config | Encryption setup |
| New content parse fail | Schema/charset/YAML invalid | Config validator |
| Runtime field không đổi | Env/JVM ưu tiên, bean cache | Spring Environment |
| History quá 30 ngày | MSE retention policy | ActionTrail/SLS archive |
| Clone sai môi trường | Conflict policy overwrite | Diff/source/destination |
| Bật auth gây outage | Chưa chuẩn bị app credentials | Phased auth rollout |
| Nacos lỗi làm Pods restart | Health indicator đưa vào liveness | Probe split |
| Nội dung quá lớn | Quota/maxSize/content overhead | Product limits và instance metrics |

### 29.1. Quy trình kiểm tra khi app không tải cấu hình

1. Xác minh **region/MSE instance** và VPC endpoint.
2. Kiểm tra **Namespace ID** thực, không phải display name.
3. Kiểm tra **Group** và Data ID đúng chữ hoa/thường.
4. Kiểm tra file import trong **application.yml** theo release SCA.
5. Kiểm tra Nacos config item có tồn tại và đúng content format.
6. Kiểm tra RAM principal có **mse:QueryNacosConfig** theo scope.
7. Kiểm tra network/DNS/port/auth handshake.
8. Kiểm tra listener subscription và refreshEnabled.
9. Kiểm tra property precedence (env/CLI/profile).
10. Kiểm tra bean actual value/applied config revision.
11. Đối chiếu Logs/ARMS/SLS và time of last successful update.
12. Nếu lỗi production, áp runbook rollback và escalation.

**Không cấp AliyunMSEFullAccess cho Pod** để thử quyền vì rủi ro có thể sửa toàn bộ cấu hình khi Pod bị xâm nhập.

## 30. Runbook: thay cấu hình sai trên production

### 30.1. Kịch bản

Operator thay **checkout.payment-timeout-ms 2500 → 100** khiến 40% checkout requests timeout. Nacos release báo thành công nhưng một số Pods vẫn đang dùng giá trị cũ.

### 30.2. Trình tự ứng phó

1. **Freeze changes** tới Namespace/Group/Data ID liên quan.
2. Kiểm tra revision/operator/timestamp và diff.
3. Kiểm tra p95/p99, 5xx, retry rate và business metrics.
4. Ngăn retry storm/circuit breaker theo runbook.
5. Nếu đang canary, **Stop Canary Release**.
6. Nếu đã Full Release, vào **MSE Config Versions** chọn bản trước và Roll Back theo approval.
7. Query **Listening information** để xác minh applied revision trên Pods.
8. Nếu đã có payment unknown states, reconcile provider/ledger; không tự đánh dấu thành công.
9. Theo dõi SLO cho đến khi ổn định và đảm bảo không còn drift.
10. Lưu ticket/audit metadata; thêm schema lower bound để ngăn lặp sự cố.

### 30.3. Khi không thể rollback bằng Console

Có thể vì history quá 30 ngày, không có quyền, control plane đang lỗi hoặc batch changes có conflict. Sử dụng Git desired configuration hoặc encrypted backups đã được duyệt thông qua pipeline có scoped permissions. **Không sửa database/local dump của managed Nacos** hoặc cấp quyền root bừa bãi.

**Rollback config chỉ sửa hành vi từ thời điểm áp dụng trở đi**, không đảo ngược các payment, email hoặc DB mutations đã xảy ra.

## 31. Thực hành A: Namespace và Group isolation

**Điều kiện:** Nacos/MSE sandbox và Spring Boot sample đã cấu hình, không dùng production.

### 31.1. Tạo ba config resources

| Namespace | Group | Data ID | checkout.max-items |
| --- | --- | --- | ---: |
| dev-id | ORDER_PLATFORM | order-service.yaml | 10 |
| staging-id | ORDER_PLATFORM | order-service.yaml | 20 |
| staging-id | PAYMENT_PLATFORM | order-service.yaml | 5 |

Các Namespace IDs ở đây chỉ là **ký hiệu**, phải dùng ID do engine cấp.

### 31.2. Các bước

1. Tạo namespaces dev/staging.
2. Tạo Groups/Data IDs đúng bộ triple.
3. Publish ba bản với values như bảng.
4. Chạy order-service với dev Namespace ID/Group ORDER_PLATFORM; kỳ vọng 10.
5. Đổi sang staging Namespace ID, cùng Group; kỳ vọng 20.
6. Đổi sang PAYMENT_PLATFORM cùng staging namespace; kỳ vọng 5.
7. Kiểm tra Config Listening Query theo đúng triple.
8. Cấp RAM read-only principal chỉ được đọc staging/ORDER_PLATFORM.
9. Dùng tài khoản đó thử update Data ID; expected **AccessDenied** khi client auth/policy đúng.
10. Thử đọc config nằm ngoài scope; expected denied, không lộ nội dung.
11. Ghi kết quả, xóa test configs và revoke credentials.

### 31.3. Mẫu phiếu kiểm

| Kiểm tra | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| dev / ORDER_PLATFORM | max-items=10 | ... | ... |
| staging / ORDER_PLATFORM | max-items=20 | ... | ... |
| staging / PAYMENT_PLATFORM | max-items=5 | ... | ... |
| Wrong namespace/group | Không đọc nhầm item | ... | ... |
| Read-only role publish | Denied | ... | ... |
| QA role read prod | Denied | ... | ... |

Không điền số đo thực nghiệm khi chưa chạy dịch vụ.

## 32. Thực hành B: spring.config.import và refresh

### 32.1. Mục tiêu

Đọc cấu hình qua SCA 2025.x, kiểm tra **publish → listener → bean applied**, phân biệt required/optional import.

### 32.2. Quy trình

1. Dùng Maven BOM SCA 2025.0.0.0/Spring Boot 3.5.0 và Nacos Config starter.
2. Tạo sandbox Data ID order-service.yaml với max-items=20.
3. Cấu hình **spring.config.import** theo mục 10; điền endpoint/Namespace ID thật.
4. Chạy ứng dụng, đọc max-items qua endpoint nội bộ.
5. Publish max-items=25.
6. Dùng MSE **Listening Query** xác nhận client nhận version mới.
7. Đọc lại endpoint, ghi giá trị/thời gian áp dụng.
8. Nếu vẫn 20, kiểm tra bean refresh/Environment/config precedence.
9. Thử một non-critical Data ID với **refreshEnabled=false**.
10. Thử missing optional Data ID ở sandbox và quan sát fallback.
11. Thử missing required Data ID, ghi startup behavior.
12. Rollback revision và xác minh applied config.
13. Dọn Data IDs/test app, ghi logs không chứa secrets.

### 32.3. Câu hỏi sau lab

- Vì sao Group/Namespace phải đúng đồng thời?
- Publish success khác listener success và application behavior success ra sao?
- Khi nào cần @RefreshScope, khi nào phải restart?
- Vì sao optional:nacos có thể nguy hiểm cho payment/security policy?
- Vì sao không nên đặt Nacos health vào Kubernetes liveness?

## 33. Thực hành C: Canary MSE theo IP/tag và rollback

**Mục tiêu:** Phát hành thay đổi max-items chỉ tới một nhóm Pods rồi mở rộng hoặc rollback.

### 33.1. Điều kiện

- MSE Nacos sandbox engine và edition hỗ trợ canary.
- Có từ hai ứng dụng/Pods đang subscribe cùng Data ID.
- Nếu dùng tag canary, xác minh **MSE engine ≥ 2.2.3.3**, Nacos client hỗ trợ tag và phương thức inject tags tương ứng.
- Có endpoint nội bộ/metric thể hiện applied revision mà không lộ secrets.
- Có SLO/owner và rollback plan.

### 33.2. Các bước

1. Tạo Data ID order-service.yaml, Group ORDER_PLATFORM, Namespace sandbox.
2. Publish checkout.max-items = 20 làm baseline.
3. Dùng MSE **Edit Configuration** chọn IP-based hoặc Tag-based Canary Release.
4. Nếu là tag, inject **nacos.config.gray.label=checkout-canary** vào Nacos client theo đúng SDK/version.
5. Mở **Listening Query** để kiểm tra tag thực đã xuất hiện trên subscriber.
6. So sánh current official content với canary revision max-items=25.
7. Publish canary, ghi ID/time/reviewer.
8. Query listeners xem **chỉ cohort canary** nhận revision mới.
9. Gửi request kiểm thử tới đúng cohort; quan sát p95/errors và business constraints.
10. Nếu lỗi, **Stop Canary Release**, xác minh app quay về baseline.
11. Nếu pass, chọn **Full Release**, theo dõi tất cả subscribers.
12. Ghi new revision, config diff và quyết định trong change ticket.
13. Dọn sandbox, thu hồi quyền tạm.

### 33.3. Negative tests

- Pod ngoài cohort nhận bản canary → **FAIL**.
- Listener nhận update nhưng bean vẫn giữ giá trị cũ → **FAIL ứng dụng áp dụng**.
- Applied version giống nhau nhưng business error tăng → **FAIL nghiệp vụ**.
- Pod biến mất và được tạo lại với IP khác khiến canary theo IP sai → đánh giá chuyển sang tag-based canary.
- User không có quyền update vẫn publish được → **FAIL bảo mật**.

### 33.4. Mẫu bảng đo

| Giai đoạn | Expected listeners | Applied revision | p95 | Error rate | Kết luận |
| --- | --- | --- | --- | --- | --- |
| Baseline | ... | ... | ... | ... | ... |
| Canary | ... | ... | ... | ... | ... |
| Full release | ... | ... | ... | ... | ... |
| Rollback (nếu có) | ... | ... | ... | ... | ... |

## 34. Case study: cấu hình checkout trên ACK và MSE

### 34.1. Bối cảnh

Một nền tảng bán hàng giả lập có:
- **order-service** Spring Boot/SCA trên 8 ACK Pods.
- **payment-service** trên 4 Pods, gọi PSP bằng idempotency key.
- **MSE Nacos** làm configuration center.
- **RDS/PolarDB** lưu đơn hàng/payment attempts.
- **ApsaraMQ for RocketMQ** gửi order events.
- **ARMS/SLS/ActionTrail** ghi metrics, traces và config change events.
- Trong flash sale, Order team muốn đổi **max-items 20→25** và payment timeout **2500→3500 ms**.

Các thông số là **ví dụ**, không phải giới hạn của Alibaba Cloud.

### 34.2. Kiến trúc

~~~mermaid
flowchart TD
    PR["Pull request thay đổi config"] --> VALID["YAML/schema/secret scan"]
    VALID --> APPROVE["Owner + SRE/Security approve"]
    APPROVE --> MSE["MSE Nacos Namespace/Group/Data ID"]
    MSE -. "Canary config revision" .-> CANARY["ACK order Pods tagged checkout-canary"]
    MSE -. "Stable config" .-> STABLE["ACK order Pods stable"]
    CANARY --> PAY["payment-service"]
    STABLE --> PAY
    PAY --> DB["RDS/PolarDB"]
    OBS["ARMS + SLS metrics/traces"] -. "SLO, errors, applied revisions" .-> CANARY
    OBS -. "SLO, errors, applied revisions" .-> STABLE
    AT["ActionTrail config audit"] -. "Update events" .-> MSE
~~~

### 34.3. Lựa chọn cấu hình và quyền

| Thành phần | Ví dụ | Policy |
| --- | --- | --- |
| Namespace | ID do MSE cấp cho prod | Logical isolation |
| Group | ORDER_PLATFORM | Nhóm owner Order |
| Data ID | order-service.yaml | Một config item có version |
| Canary tag | checkout-canary | Subset nhận revision mới |
| App principal | order-config-reader | mse:QueryNacosConfig scoped |
| CI principal | order-config-publisher | mse:UpdateNacosConfig scoped |
| Secrets | KMS/Secret Manager | Không lưu plaintext vào YAML |
| Audit | ActionTrail/SLS | Có retention theo policy |

### 34.4. Vì sao chia hai thay đổi?

Nếu cùng lúc sửa max-items và payment timeout, checkout latency tăng thì rất khó xác định thay đổi nào gây regression. Chia thành hai change requests có:
- PR/approval riêng.
- Canary scope riêng.
- SLO và rollback rõ.
- Thứ tự triển khai giảm phụ thuộc.
- Bằng chứng rằng từng thay đổi đều được kiểm thử.

### 34.5. Trình tự thực hiện

1. Xác minh file cũ và version hiện hành.
2. Validate max-items=25 theo contract, test API/load ở staging.
3. Canary max-items tới một số Pods; kiểm tra listeners.
4. So p95/errors với stable cohort.
5. Full release max-items nếu đạt SLO.
6. Mở PR payment timeout riêng, có reviewer Payment/SRE.
7. Test payment fallback và idempotency khi timeout tăng.
8. Canary payment config, theo dõi duplicate charge/retry rate.
9. Nếu lỗi, rollback theo Data ID/revision.
10. Reconcile các trạng thái payment **UNKNOWN/PENDING** bị ảnh hưởng.
11. Ghi ActionTrail/change ticket và tổng kết.

### 34.6. Điều kiện nghiệm thu

- Không Pod nào nhận nhầm cấu hình môi trường khác.
- App có applied revision đúng và chứng cứ listeners.
- Không lộ secrets trong Console exports/logs.
- Không có business effects sai như duplicate charges.
- Không vượt SLO error/latency và DB load.
- Có rollback test thành công.
- MSE actual state khớp Git desired state sau release.

## 35. Chi phí và lựa chọn vận hành

Nacos open source không có nghĩa toàn bộ microservice config platform trên Alibaba Cloud miễn phí.

| Chi phí | Ví dụ |
| --- | --- |
| MSE Nacos instance | Edition/SKU/capacity/HA |
| Compute hosting | ECS/ACK/SAE resources |
| Networking | VPC, transfer và kết nối chéo vùng nếu có |
| Audit | ActionTrail trail, SLS ingestion/retention |
| Observability | ARMS/CloudMonitor và metrics storage |
| Encryption | KMS keys/requests, Secrets Manager |
| DR | Region dự phòng, export/import/sync và test |
| Operations | Security patch, release workflow, on-call |

### 35.1. Mô hình ước lượng

\[
C_{\text{TCO}}\approx C_{\text{MSE}}+
C_{\text{compute}}+C_{\text{network}}+
C_{\text{audit}}+C_{\text{KMS}}+
C_{\text{DR}}+C_{\text{operations}}
\]

Đây chỉ là cách phân nhóm chi phí, không phải bảng giá hay công thức billing chính thức. Kiểm tra Pricing/Billing Console theo region/SKU thật.

### 35.2. Cách tiết kiệm

- Không tạo quá nhiều Data IDs nhỏ lẻ hoặc namespaces không có owner.
- Không dùng Nacos làm kho chứa dữ liệu lớn.
- Không triển khai hai configuration centers cùng nhiệm vụ nếu không có lý do.
- Giới hạn logs/traces retention theo compliance.
- Dọn namespaces, canary revisions và sandbox configs hết hạn.
- Chọn managed Nacos nếu tổng chi phí vận hành self-hosted cao hơn.
- Không hạ security/HA để tiết kiệm chi phí mà không đánh giá rủi ro.
- Gắn owner/tag và billing alerts vào instance/compute/KMS/SLS.

## 36. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Nacos Config và Naming giống nhau” | Config phân phối nội dung, Naming lưu service instance info |
| “Data ID là duy nhất” | Phải xét Namespace + Group + Data ID |
| “Group là firewall” | Chỉ là logical grouping; vẫn cần RAM/VPC/auth |
| “Spring profile prod tự chọn Nacos prod” | Namespace ID phải cấu hình rõ |
| “Custom Namespace dùng display name” | Phải dùng **Namespace ID** |
| “MSE auth luôn bật sẵn” | Cần kiểm tra ConfigAuthEnabled theo engine/edition |
| “App Pod cần quyền publish” | Runtime thông thường chỉ cần QueryNacosConfig |
| “Nacos Config tự mã hóa mọi giá trị” | Thông thường plaintext nếu không bật encryption |
| “spring.config.import có ở mọi SCA cũ” | Hành vi khác theo release train; 2025.1 bỏ Bootstrap Nacos |
| “optional:nacos luôn an toàn” | Có thể khiến prod chạy thiếu policy bắt buộc |
| “Publish thành công = app applied” | Cần listener và app-level validation |
| “Refresh cập nhật tất cả beans” | Lifecycle/binding/config consumer có điều kiện |
| “Nhiều Data IDs cập nhật atomic toàn cụm” | Không có bảo đảm như vậy |
| “IP canary luôn đúng trên ACK” | Pod IP có thể đổi, nên cân nhắc tag |
| “Kubernetes Pod label là Nacos tag” | Phải inject tag theo Nacos client |
| “Full release không cần kiểm tra nữa” | Phải xem applied revision và SLO toàn cohort |
| “Config rollback là database rollback” | Side effects đã xảy ra phải reconcile |
| “MSE giữ history mãi mãi” | Tài liệu nêu 30 ngày; cần audit store độc lập |
| “Nacos client local dump là nguồn sự thật” | Là cache/failover, không nên chỉnh tay |
| “Bật HealthIndicator trong liveness là tốt” | Có thể gây cascade restart |
| “Clone staging→prod an toàn” | Có thể copy mock endpoints/secrets/conflicting values |
| “Self-hosted luôn rẻ hơn managed” | Phải so total cost of ownership |

## 37. Checklist vận hành production

- [ ] Có sơ đồ Namespace/Group/Data ID và owner cho từng resource.
- [ ] Mỗi ứng dụng được cấu hình **Namespace ID thực**, không dựa profile auto-mapping.
- [ ] Nacos Config và Discovery namespaces được kiểm tra riêng nếu cùng dùng.
- [ ] SCA/Boot/Cloud release train và Nacos engine/client versions đã xác minh.
- [ ] Với SCA 2025.1 dùng **spring.config.import**, không dựa bootstrap.yml cũ.
- [ ] Phân biệt required và optional imports theo business criticality.
- [ ] ConfigData precedence, profile/env overrides đã được test.
- [ ] Có schema/type/range validation và secret scanning trước publish.
- [ ] Có test với runtime code và bean refresh trên đúng version.
- [ ] Không tự giả định multi-Data-ID hoặc multi-Pod atomic refresh.
- [ ] Config critical có policyVersion và khả năng rollback/reconcile.
- [ ] Client auth bật phù hợp và runtime chỉ có **mse:QueryNacosConfig**.
- [ ] CI publisher có **mse:UpdateNacosConfig** theo scope và approval.
- [ ] Không cấp root/FullAccess cho runtime Pods.
- [ ] MSE Nacos sử dụng private VPC connectivity và TLS theo hỗ trợ.
- [ ] Secrets quản lý qua KMS/Secrets Manager, không đưa vào logs/Git.
- [ ] Đã kiểm tra encryption edition và tên Data ID cipher- nếu sử dụng.
- [ ] Có change request, PR, reviewer, owner, diff và audit.
- [ ] High-risk changes bắt buộc canary và SLO gates.
- [ ] MSE IP/tag canary đã kiểm tra engine/client support.
- [ ] Có listener query và app-level applied revision metrics.
- [ ] Rollback được thử trên sandbox, không nhầm với business compensation.
- [ ] Có lịch sử và audit pipeline vượt retention 30 ngày nếu policy cần.
- [ ] Có cơ chế kiểm Git desired state vs MSE actual state.
- [ ] Có runbook cho Nacos outage, refresh fail, permission errors, bad config.
- [ ] Không đưa Nacos transient failure vào Kubernetes liveness tùy tiện.
- [ ] Có kế hoạch DR/region và cross-region config synchronization.
- [ ] Config storage size/quotas và MSE billing được theo dõi.
- [ ] Sandbox namespaces/revisions/tags được cleanup khi kết thúc.

## 38. Câu hỏi ôn tập

1. Nacos Config khác Nacos Naming như thế nào?
2. Vì sao Data ID không đủ để xác định một cấu hình?
3. Khi nào nên tách MSE instance thay vì dùng chung Namespace?
4. Namespace ID khác display name và Spring profile như thế nào?
5. Nếu Group sai nhưng Data ID đúng, ứng dụng có thể đọc nhầm config không?
6. Vì sao SCA 2025.1 không dùng bootstrap.yml để kết nối Nacos Config?
7. Required import và optional import khác nhau ở failure policy thế nào?
8. Vì sao Listener push success không bảo đảm business config applied?
9. Thay DB URL có nên dùng refresh như một feature flag không?
10. IP canary trên ACK khác tag canary ở điểm gì?
11. Tag canary có yêu cầu engine/client version gì?
12. Tại sao canary configuration khác canary traffic routing?
13. Lịch sử cấu hình 30 ngày có đủ cho audit một năm không?
14. Rollback config có đảo ngược thanh toán đã xảy ra không?
15. Runtime Pod nên có Query hay UpdateNacosConfig?
16. Tại sao encryption at rest không thay thế secret rotation/least privilege?
17. MSE Console publish success và applied revision khác nhau thế nào?
18. Hãy mô tả một quy trình GitOps + canary + rollback cho Data ID prod.
19. Cần kiểm tra điều gì nếu một số Pods giữ config cũ?
20. Tại sao không dùng Nacos HealthIndicator trong liveness mặc định?

## 39. Tài liệu chính thức và kết luận

### 39.1. Spring Cloud Alibaba và Nacos

1. [Spring Cloud Alibaba — Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — Namespace/Group, spring.config.import và health checks.
2. [Spring Cloud Alibaba — Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — Nacos starter và breaking changes.
3. [Spring Cloud Alibaba — Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot/Cloud/SCA compatibility.
4. [Nacos — Configuration Overview](https://nacos.io/en/docs/next/manual/user/config/overview/) — Namespace/Group/Data ID.
5. [Nacos — Publish, Query and Listen](https://nacos.io/en/docs/next/manual/user/config/publish-query-listen/) — lifecycle của config.
6. [Nacos — Java SDK Usage](https://nacos.io/en/docs/next/manual/user/java-sdk/usage/) — get, subscribe, CAS.
7. [Nacos — Operations and Troubleshooting](https://nacos.io/en/docs/next/manual/user/config/ops-and-troubleshooting/) — capacity, cache, history, rollback.

### 39.2. MSE Nacos, security và audit

8. [MSE — Configuration management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — overview, canary, history.
9. [MSE — Create a configuration](https://www.alibabacloud.com/help/en/mse/user-guide/create-a-configuration) — Data ID/Group/Namespace.
10. [MSE — Manage configurations](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations-3) — edit/delete/listening.
11. [MSE — Synchronize configurations](https://www.alibabacloud.com/help/en/mse/user-guide/synchronize-configurations) — clone/export/import.
12. [MSE — Configure a canary release](https://www.alibabacloud.com/help/en/mse/user-guide/configure-canary-release) — IP/tag canary.
13. [MSE — View historical versions](https://www.alibabacloud.com/help/en/mse/user-guide/view-historical-configurations) — history 30 ngày/rollback.
14. [MSE — Compare configuration content](https://www.alibabacloud.com/help/en/mse/user-guide/comparison-of-configuration-contents) — diff/current/historical versions.
15. [MSE — Nacos authentication](https://www.alibabacloud.com/help/en/mse/user-guide/mse-nacos-authentication-authentication) — console và client auth.
16. [MSE — Nacos client authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) — credentials.
17. [MSE — Fine-grained config authorization](https://www.alibabacloud.com/help/en/mse/user-guide/fine-grained-authorization-in-configuration-centers) — Query/Update actions.
18. [MSE — Nacos permission management](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-permission-management/) — auth/encryption support.
19. [MSE — Configuration encryption/KMS](https://www.alibabacloud.com/help/en/mse/user-guide/create-and-use-encrypted-configurations) — KMS, cipher- Data ID, supported editions.
20. [MSE — ActionTrail for config change notifications](https://www.alibabacloud.com/help/en/mse/use-cases/implementation-of-nacos-configuration-change-notification-based-on-actiontrail) — ActionTrail→SLS alerts.
21. [MSE — Feature release record](https://www.alibabacloud.com/help/en/mse/product-overview/feature-release-record) — tính năng theo version.
22. [Nacos — Console Manual](https://nacos.io/en/docs/next/manual/admin/console/) — publish/compare/rollback in Console.

**Lưu ý về phiên bản:** Các giới hạn, SDK và tính năng canary/auth/encryption có thể khác theo MSE region, edition, Nacos engine/client và SCA release train. Không áp ngưỡng từ tài liệu Nacos 3.3 open-source vào mọi MSE managed instance mà không kiểm tra product-specific limits.

### 39.3. Kết luận

**Nacos Config là nơi quản lý và phân phối cấu hình tập trung, không phải cơ chế tự động bảo đảm mọi thay đổi đều an toàn.** Trong Spring Cloud Alibaba, ứng dụng dùng **spring.config.import** để nhận Data IDs được xác định bởi **Namespace ID + Group + Data ID**; các lớp logic đó không thay **RAM/ConfigAuthEnabled, VPC/TLS hoặc KMS/Secrets Manager**. Trên Alibaba Cloud, **MSE managed Nacos** bổ sung Console, listener queries, diff, canary theo IP/tag, lịch sử và rollback.

Một thay đổi production cần được xem như **một bản phát hành**: có owner, review/validation, staging, canary có thể đo, kiểm chứng **applied revision** trên ứng dụng, SLO gates và kế hoạch rollback. Nếu cấu hình sai đã làm phát sinh payments, emails hoặc thay đổi database, chỉ rollback config **không phục hồi side effects**; vẫn cần reconciliation. Khi kết hợp đúng mô hình Namespace–Group–Data ID, refresh có kiểm soát và quản trị vòng đời thay đổi, Spring Boot trên ECS/ACK/SAE mới vận hành an toàn, có khả năng mở rộng, quan sát được và kiểm soát chi phí.
