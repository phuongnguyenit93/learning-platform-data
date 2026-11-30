# Vai trò của Spring Cloud Alibaba trong hệ sinh thái Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách triển khai ứng dụng trên Alibaba Cloud, từ VPC, ECS, ACK, OSS, cơ sở dữ liệu đến hệ thống nhắn tin, bảo mật, quan sát và kiểm soát chi phí. Khi ứng dụng Spring Boot phát triển từ một khối đơn nhất thành nhiều dịch vụ như **order-service**, **payment-service**, **inventory-service** và **notification-service**, nhóm phát triển cần giải quyết một loạt vấn đề của hệ thống phân tán:

- Dịch vụ thay đổi IP/port khi tăng hoặc giảm instance; gọi nhau bằng cách nào?
- Làm sao cập nhật cấu hình nhiều môi trường mà không hard-code vào source?
- Làm sao tránh cascade failure khi payment-service chậm hoặc ngừng hoạt động?
- Làm sao phát sự kiện bất đồng bộ thay vì gọi HTTP đồng bộ cho mọi việc?
- Làm sao phối hợp tính nhất quán khi nhiều database/service tham gia cùng quy trình?
- Làm sao đưa dịch vụ lên ECS/ACK/SAE, theo dõi, bảo vệ và phát hành canary?

**Spring Cloud Alibaba (SCA)** là bộ tích hợp **mã nguồn mở** xây trên mô hình lập trình Spring Boot/Spring Cloud để kết nối ứng dụng Java với những giải pháp phân tán như **Nacos, Sentinel, RocketMQ, Seata** và các thành phần khác. Trong Alibaba Cloud, những thành phần này có thể chạy self-hosted hoặc kết nối với các sản phẩm **managed** như **Microservices Engine (MSE)** và **ApsaraMQ for RocketMQ**, tùy tính tương thích.

### 1.1. Kết quả mong đợi

Sau bài này, người học có thể:
1. Giải thích SCA là **thư viện và tích hợp ứng dụng**, không phải một máy chủ/một dịch vụ cloud độc lập.
2. Phân biệt **Spring Boot, Spring Cloud, Spring Cloud Alibaba, Nacos, MSE, SAE, ACK** theo lớp trách nhiệm.
3. Ánh xạ **Nacos Discovery/Config, Sentinel, RocketMQ, Seata, SchedulerX** vào yêu cầu microservices.
4. Chọn mô hình Nacos self-hosted hoặc **MSE managed Nacos**, biết giới hạn về mạng, bảo mật và chi phí.
5. Tạo mô hình Spring Boot provider/consumer bằng Nacos Discovery và **Spring Cloud OpenFeign**.
6. Biết nguyên tắc cấu hình Nacos **spring.config.import** trên nhánh mới thay vì sao chép bootstrap.yml từ tutorial cũ.
7. Giải thích service governance: rate limiting, circuit breaker, timeout, canary, graceful shutdown và tracing.
8. Chọn asynchronous messaging với RocketMQ và xử lý message trùng/idempotency.
9. Phân biệt **Seata distributed transaction** với saga/outbox và hiểu chi phí vận hành.
10. Thiết kế việc triển khai SCA trên **ECS, ACK, SAE** và tích hợp RDS/PolarDB, Tair/Redis, OSS, ARMS/SLS.
11. Đọc bảng **phiên bản tương thích** trước khi thêm BOM/starter.
12. Phân tích khi nào SCA phù hợp, khi nào chỉ cần Spring Boot hoặc Kubernetes-native stack.

**Phạm vi thời gian:** Các hướng dẫn và đường dẫn tài liệu được đối chiếu vào **29/11/2026**. Tính năng và starter/API có thể khác theo nhánh Spring Cloud Alibaba, cloud region, instance edition và SDK. Ví dụ ứng dụng trong bài là **sandbox/giải thích kiến trúc**, không thay thế kiểm thử tương thích trước khi triển khai.

## 2. Định nghĩa đúng: Spring Cloud Alibaba là gì, và không phải là gì?

### 2.1. Bốn lớp phải phân biệt

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Spring Boot** | Tạo ứng dụng Java, web APIs, dependency injection, config, Actuator | REST controller, JdbcTemplate, DataSource |
| **Spring Cloud** | Các mô hình/abstractions cho distributed systems: discovery, config, load balancing, HTTP client, gateway | DiscoveryClient, Spring Cloud LoadBalancer, OpenFeign |
| **Spring Cloud Alibaba (SCA)** | Tích hợp các thành phần thuộc hệ Alibaba vào mô hình Spring Cloud | Nacos Discovery/Config starters, Sentinel, RocketMQ binder, Seata |
| **Alibaba Cloud services** | Cung cấp tài nguyên chạy thật và khả năng quản lý hạ tầng | MSE Nacos, MSE Governance, ApsaraMQ, ACK, SAE, RDS, ARMS |

**Không đúng:** “Cài spring-cloud-alibaba thì tự có cluster Nacos, database, broker và API gateway.” Maven dependencies chỉ đưa client/integration vào ứng dụng; server/managed service cần được triển khai/cấp phát và cấu hình riêng.

**Cũng không đúng:** “Spring Cloud Alibaba chỉ chạy được trên Alibaba Cloud.” Nacos, Sentinel, RocketMQ và Seata là các dự án có thể vận hành ngoài Alibaba Cloud với điều kiện phù hợp. Alibaba Cloud cung cấp **môi trường managed/tích hợp** giúp giảm công vận hành ở một số phạm vi.

### 2.2. Spring Cloud Alibaba không phải bản thay thế toàn bộ Spring Cloud

SCA **bổ sung và cung cấp implementations** cho một số chức năng của Spring Cloud, không thay:
- Spring Framework/Boot.
- Security, MVC/WebFlux, Spring Data.
- Tất cả client HTTP, cache, database drivers.
- Kubernetes, container runtime và ingress.
- Quy trình CI/CD, IAM, secrets, testing hay monitoring.

Một hệ thống có thể dùng **OpenFeign + Nacos Discovery**; hoặc Spring Cloud Gateway + Sentinel; hoặc Spring Boot + RocketMQ mà không dùng toàn bộ SCA features.

### 2.3. MSE không đồng nghĩa SCA

**MSE (Microservices Engine)** là sản phẩm Alibaba Cloud cung cấp:
- **Registry và configuration center managed:** Nacos, ZooKeeper, Eureka theo engine.
- **Microservices Governance:** traffic routing, rate limiting, canary, lossless startup/shutdown theo phạm vi hỗ trợ.
- **Cloud-native Gateway:** Ingress/gateway/security gateway.
- **Distributed Task Scheduling:** SchedulerX và các cơ chế tương thích.

SCA là các **starter/adapter trong ứng dụng**; MSE cung cấp **hệ thống vận hành và quản trị được quản lý**. Có thể dùng SCA client để kết nối MSE Nacos, nhưng việc cài một starter không tự đăng ký vào mọi chức năng MSE Governance. Một số chức năng MSE governance có thể được tích hợp theo phương thức **không chỉnh code** và cơ chế kết nối theo ACK/ACS/ECS/SAE.

## 3. Vì sao kiến trúc microservices cần một lớp tích hợp?

Một ứng dụng đơn khối thường:
- Gọi module nội bộ bằng method.
- Dùng một cấu hình/deployment.
- Dùng một database transaction.
- Log trong một process.
- Scale cả ứng dụng.

Khi tách thành nhiều services:
- Mỗi service có deployment, replica và network address khác.
- Remote call có timeout, partial failure và retries.
- Một request có thể đi qua gateway, order, payment, inventory và notification.
- Mỗi service có schema/database và release cadence riêng.
- Cấu hình, secrets, rate limits và observability phải được quản trị ở nhiều nơi.

### 3.1. Một luồng gọi đồng bộ có nhiều điểm lỗi

~~~mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant O as Order Service
    participant P as Payment Service
    participant I as Inventory Service
    U->>G: POST /orders
    G->>O: create order
    O->>P: authorize payment
    P-->>O: authorized
    O->>I: reserve items
    I--xO: timeout
    O-->>G: failed or pending, needs recovery
    G-->>U: response
~~~

Dù mỗi service chạy trên ACK với nhiều Pods, retry sai có thể:
- Gọi payment hai lần.
- Làm tăng số kết nối/threads trong downstream đang quá tải.
- Gây mất nhất quán khi inventory timeout nhưng payment thành công.
- Khiến người dùng chờ lâu.

SCA giúp **kết nối công cụ**, nhưng **thiết kế idempotency, business workflow, data ownership, timeouts và security** vẫn là trách nhiệm của kiến trúc sư/lập trình viên.

### 3.2. Chỉ tách service khi có lý do

Microservices có overhead về networking, CI/CD, vận hành, tracing và consistency. Với sản phẩm nhỏ, **modular monolith Spring Boot** có thể ít rủi ro và chi phí hơn. Tách service khi có:
- Bounded contexts và ownership rõ.
- Yêu cầu scale/deploy độc lập thực tế.
- Nhu cầu isolation failure.
- Team có năng lực monitoring/SRE và xử lý data consistency.
- Lợi ích vận hành vượt chi phí complexity.

SCA giải quyết **công cụ của microservices**, không phải bằng chứng rằng microservices luôn là kiến trúc tốt nhất.

## 4. Bản đồ chức năng SCA và dịch vụ Alibaba Cloud tương ứng

| Bài toán | Thành phần/bộ tích hợp | Dịch vụ/triển khai thường dùng | Điều SCA làm | Điều SCA không tự làm |
| --- | --- | --- | --- | --- |
| Service registration/discovery | **Nacos Discovery** | Nacos self-hosted hoặc **MSE Nacos** | Đăng ký và tra service instances | Không tạo VPC, không quản lý Pods |
| Dynamic configuration | **Nacos Config** | Nacos/MSE Config | Tải Data ID/Group/Namespace, refresh theo hỗ trợ | Không thay secret manager và approval |
| Rate limiting/circuit breaker | **Sentinel** | Sentinel open-source; có thể bổ sung **MSE Governance** | Bảo vệ resource ở application path | Không đảm bảo downstream luôn khỏe |
| Async messaging | **RocketMQ / Spring Cloud Stream binder** | ApsaraMQ for RocketMQ hoặc RocketMQ tự chạy, kiểm tra protocol/SDK | Producer/consumer abstractions | Không loại bỏ duplicates hoặc DLQ thay app |
| Distributed transaction | **Seata integration** | Seata Server và transactional data sources | Kết nối global transaction semantics theo mode | Không tự atomic giữa mọi PSP/OSS/message |
| Scheduling | **SchedulerX integration/guide** | Managed SchedulerX hoặc scheduling library | Kết nối điều phối jobs | Không bảo đảm job business exactly-once |
| HTTP service invocation | **Spring Cloud OpenFeign/LoadBalancer** + discovery | Internal service endpoints từ Nacos/MSE | Resolve service name, call API | Không tự thêm timeout/retry/idempotency đúng |
| Gateway/traffic control | **Spring Cloud Gateway/Sentinel** hoặc MSE Gateway | MSE Cloud-native Gateway/ALB/ACK Ingress | Lắp ghép traffic policy ở các lớp | Không thay toàn bộ ingress/firewall/WAF |
| Distributed observability | Spring Boot Actuator/Micrometer/OpenTelemetry | ARMS, Managed OTel, SLS, CloudMonitor | Cung cấp instrumentation/library hooks | Không tự bật và cấu hình mọi tracing backend |
| Business data | Spring Data/JDBC/SDK riêng | RDS/PolarDB, Tair, OSS, MaxCompute | Không phải trọng tâm riêng của SCA | Không tự cung cấp storage resources |

**Chú ý:** **Apache Dubbo** là hệ sinh thái RPC **riêng** có thể dùng Nacos và MSE; không đồng nhất Dubbo với “một starter bắt buộc” của SCA. **ARMS, ACK, RDS, OSS** là sản phẩm liên quan trong kiến trúc cloud, không phải tất cả đều là SCA modules.

## 5. Kiến trúc tham chiếu trên Alibaba Cloud

~~~mermaid
flowchart TD
    USER["Client Web/Mobile"] --> ENTRY["ALB/WAF hoặc MSE Cloud-native Gateway"]
    ENTRY --> ORDER["order-service / Spring Boot + SCA"]
    ENTRY --> CATALOG["catalog-service / Spring Boot + SCA"]
    ORDER --> PAYMENT["payment-service / Spring Boot + SCA"]
    ORDER --> INVENTORY["inventory-service / Spring Boot + SCA"]
    ORDER --> DB["RDS/PolarDB: order database"]
    PAYMENT --> PDB["RDS: payment database"]
    CATALOG --> CACHE["Tair/Redis cache"]
    ORDER --> MQ["ApsaraMQ for RocketMQ"]
    MQ --> NOTIFY["notification-service"]
    ORDER -. "Discovery & Config" .-> NACOS["MSE managed Nacos"]
    PAYMENT -. "Discovery & Config" .-> NACOS
    INVENTORY -. "Discovery & Config" .-> NACOS
    CATALOG -. "Discovery & Config" .-> NACOS
    GOVERN["MSE Governance / Sentinel"] -. "Traffic rules" .-> ORDER
    GOVERN -. "Traffic rules" .-> PAYMENT
    OBS["ARMS + SLS + CloudMonitor"] -. "Metrics / traces / logs" .-> ORDER
    OBS -. "Metrics / traces / logs" .-> PAYMENT
~~~

Đây là **kiến trúc minh họa**, không có một “nút” để triển khai toàn bộ. Các đường đứt thể hiện **control plane** (discovery, config, governance, observability), không phải HTTP request nghiệp vụ đi qua Nacos ở mỗi lần gọi.

### 5.1. Phân tách data plane và control plane

- **Data plane:** request giữa services, SQL đến RDS, messages đến RocketMQ, object đến OSS.
- **Control plane:** Nacos service metadata/config, MSE governance rules, deployment/operations.
- **Observability plane:** traces, logs, metrics, alerts.

Ví dụ: khi order-service gọi payment-service, Nacos cung cấp danh sách instance/endpoints để Spring Cloud LoadBalancer/HTTP client chọn; **Nacos không proxy mọi HTTP request**. Sự cố Nacos mới có thể ảnh hưởng đăng ký/khám phá/refresh, tùy client cache và failover config.

### 5.2. Cấu trúc dịch vụ mẫu

~~~text
Alibaba Cloud Account + Region
  VPC / vSwitch / security groups
    ACK cluster or SAE applications
      gateway
      order-service (Spring Boot + Nacos + Feign + Sentinel)
      payment-service (Spring Boot + Nacos + RDS)
      inventory-service (Spring Boot + Nacos + RDS/Tair)
      notification-service (RocketMQ consumer)
    MSE managed Nacos (configuration + registry)
    ApsaraMQ for RocketMQ
    RDS/PolarDB and OSS
    ARMS / Managed OpenTelemetry / SLS
~~~

Nên phân biệt môi trường **dev/test/staging/prod** bằng account/namespace/cluster/config, IAM và network policy; **chỉ tách Nacos namespace là chưa đủ bảo mật** nếu các services vẫn dùng chung production credentials hoặc đường mạng.

## 6. Nacos Service Discovery: không hard-code IP instance

### 6.1. Vấn đề service instance thay đổi

Khi payment-service có ba replicas:
- payment-service Pod A: IP1
- payment-service Pod B: IP2
- payment-service Pod C: IP3

Sau rolling deployment, IP1 bị thay; nếu order-service giữ URL của Pod A, request lỗi. Nacos Registry lưu **service name → danh sách instances + metadata/health** và cập nhật đăng ký/loại bỏ theo cơ chế client/server.

### 6.2. Luồng discovery

~~~mermaid
sequenceDiagram
    participant P as payment-service instance
    participant N as MSE Nacos registry
    participant O as order-service
    participant LB as Spring Cloud LoadBalancer
    P->>N: Register payment-service + instance metadata
    O->>N: Subscribe/lookup payment-service
    N-->>O: Available instances
    O->>LB: Invoke service name payment-service
    LB->>P: HTTP request to selected instance
    P-->>O: HTTP response
~~~

Registry **không thay thế**:
- Kiểm soát quyền gọi giữa services.
- mTLS/JWT hoặc xác thực nội bộ.
- HTTP timeouts, retries, connection pooling.
- Business idempotency.
- Routing liên vùng, VPC peering/VPN/Transit Router nếu cross-network.

### 6.3. Service name, namespace, group, cluster

| Khái niệm | Dùng để làm gì? | Sai lầm thường gặp |
| --- | --- | --- |
| **Service name** | Tên logic như payment-service | Dùng tên khác nhau ở producer/consumer |
| **Namespace ID** | Tách config/services giữa môi trường/tenant theo Nacos | Nhập label thay vì namespace ID thực |
| **Group** | Nhóm service/config theo logic | Cho rằng Group tự tạo network security |
| **Cluster name** | Nhóm instance theo zone/cluster metadata | Nghĩ nó tương đương Kubernetes cluster |
| **Instance metadata** | Tên vùng, version, labels, weight | Dùng metadata chưa được kiểm soát để bypass auth |

Nacos namespace là **logic isolation**, không phải DB security boundary hoặc một Alibaba Cloud RAM policy tự động. Nếu các môi trường dùng chung Nacos instance, vẫn cần network/role và config permissions.

### 6.4. Health và graceful shutdown

- Khi instance mới khởi động, chỉ đăng ký **ready** khi phụ thuộc cần thiết sẵn sàng.
- Khi Pod chuẩn bị dừng, loại khỏi luồng nhận yêu cầu trước khi đóng connections nếu cơ chế runtime/gateway hỗ trợ.
- Spring Boot Actuator Kubernetes liveness/readiness cần cấu hình theo trạng thái **process** và khả năng **phục vụ requests**, không gắn liveness trực tiếp với mọi registry/network transient.
- Nacos client có health indicators; tài liệu SCA 2025.x cảnh báo **không bật kiểm tra kết nối Nacos làm Kubernetes liveness probe** vì một registry network glitch có thể gây restart hàng loạt Pods.

## 7. Nacos Config: đưa cấu hình ra khỏi source

Thay vì commit các giá trị riêng của từng môi trường vào JAR:
- Các feature flags.
- Threshold cho payment retry hoặc inventory reservation.
- URL của service dependencies.
- Pool sizes (khi phần mềm hỗ trợ refresh).
- Log levels và business switches.
- Giới hạn về batch jobs và SLA.

Nacos cho phép quản lý theo **Data ID + Group + Namespace**. Một ví dụ config:
- Namespace: **sandbox-namespace-id** (ID thật lấy từ MSE Console).
- Group: **ORDER_SERVICE**.
- Data ID: **order-service.yaml**.
- Nội dung: timeout/feature flags không nhạy cảm.

### 7.1. Data ID và Group

~~~yaml
# Nacos server: Data ID=order-service.yaml, Group=ORDER_SERVICE.
# Đây là NỘI DUNG của config entry, không phải application.yml trong JAR.
app:
  checkout:
    allow-coupons: true
    max-items: 20
    payment-timeout-ms: 2500
~~~

Nếu cần thay đổi behavior thời gian chạy, class sử dụng config phải được thiết kế cho refresh; không suy rằng mọi bean và connection pool được reload tự động khi Nacos publish config mới.

### 7.2. Cần có change management

Một lần thay config có thể ảnh hưởng đồng loạt 200 Pods. Vì vậy:
1. Kiểm tra schema/valid ranges của config.
2. Phân môi trường/namespace.
3. Duyệt người thay đổi và ghi audit.
4. Rollout canary/gray theo khả năng.
5. Theo dõi error rate/latency.
6. Có cách rollback version config trước.
7. Không để các secrets vào config plaintext khi KMS/Secret Manager thích hợp hơn.

### 7.3. Điểm quan trọng của nhánh 2025.x

Theo tài liệu chính thức SCA:
- Từ nhánh **2025.0.x**, nên cấu hình Nacos bằng **spring.config.import**.
- Nhánh **2025.1.x** **không còn hỗ trợ cơ chế bootstrap.yml/bootstrap.properties cũ** để kết nối Nacos Config.
- Khi có starter Nacos Config nhưng không có nacos entry trong spring.config.import, ứng dụng có thể báo **The spring.config.import property is missing a nacos: entry**.
- Dùng **optional:nacos:** cho cấu hình không bắt buộc; dùng **nacos:** nếu muốn startup fail nhanh khi config quan trọng không tải được.

**Không sao chép tutorial Spring Cloud Greenwich/Hoxton + bootstrap.yml vào Spring Boot 4/SCA 2025.1.0.0 rồi mong nó chạy đúng.**

## 8. MSE managed Nacos: giảm gánh nặng vận hành

Alibaba Cloud **MSE Registry & Configuration Center** cung cấp Nacos dưới dạng dịch vụ managed. Ứng dụng Spring Cloud Alibaba sử dụng endpoint do MSE Console cấp, thay vì tự vận hành Nacos cluster.

### 8.1. Self-hosted và managed

| Tiêu chí | Self-hosted Nacos | MSE managed Nacos |
| --- | --- | --- |
| Triển khai server | Nhóm tự cấp ECS/ACK, Nacos và storage | Alibaba Cloud quản lý dịch vụ |
| Upgrade/patch | Do nhóm vận hành | Managed operation theo edition/maintenance |
| Monitoring/backup | Tự tích hợp | Có công cụ managed theo khả năng gói |
| Network/VPC | Tự dựng routing/SG/Ingress | Endpoint/VPC region do instance cung cấp |
| HA | Tự thiết kế cluster/failover | SLA/HA phụ thuộc edition/SKU |
| Client API | Nacos SDK / SCA starters | Nacos SDK / SCA, kiểm tra engine version |
| Chi phí | ECS/ACK + storage + công vận hành | Instance/service bill + network và các phí liên quan |
| Quản lý thay đổi | Tự xây console/quy trình | MSE console + RAM policies/feature flags |

**MSE không miễn phí mặc định** và “managed” không có nghĩa ứng dụng không cần fallback/health/error handling.

### 8.2. Quy trình kết nối

1. Chọn region và VPC của các apps ECS/ACK/SAE.
2. Tạo MSE Nacos instance phù hợp yêu cầu capacity/HA.
3. Tạo namespace/Group và service config.
4. Bật client authentication thích hợp **trước khi cấp quyền app**.
5. Lấy **VPC endpoint** từ Console, không tự đoán hostname.
6. Cấp RAM policies / roles tối thiểu và secrets/STS mechanism được hỗ trợ.
7. Cấu hình SCA Nacos Discovery và Nacos Config ở application.yml.
8. Deploy provider, xác minh registration trong MSE service list.
9. Deploy consumer, kiểm tra service discovery và traffic.
10. Kiểm tra stop/restart, link jitter, expired credentials, failover, audit.
11. Bật alerts cho instance health, client errors, config drift.
12. Ghi version và behavior khi upgrade Nacos 2.x→3.x.

### 8.3. Cảnh báo về ví dụ trên tài liệu cũ

Một trang hướng dẫn **MSE Nacos service registry** được cập nhật năm 2026 vẫn dùng ví dụ **Spring Boot 2.1.4 + Spring Cloud Greenwich + SCA 2.1.1.RELEASE** để minh họa kết nối. Ví dụ đó **không phải stack đề xuất cho dự án mới năm 2026**. Hãy lấy **endpoint/network flow** từ MSE docs và lấy **Maven compatibility matrix** từ trang phát hành SCA 2025.x.

### 8.4. Bảo mật Nacos theo tài liệu MSE 08/2026

MSE Nacos authentication gồm hai đường:
- **Console authorization:** RAM user quản trị MSE instance.
- **Client authentication:** Nacos SDK/SCA truy cập registry/config bằng credentials/role và các switches như **ConfigAuthEnabled/NamingAuthEnabled** tùy gói.

Tài liệu cảnh báo với một số Nacos engines **authentication mặc định tắt**; **đừng coi VPC riêng là đủ**. Khi bật authentication, cấp identity cho ứng dụng trước để không gây outage. Hỗ trợ RAM role/AKSK/credential URI và KMS-encrypted configuration có điều kiện về engine version, edition và client extension; kiểm tra matrix thực tế.

## 9. Sentinel: giới hạn lưu lượng và chống lỗi dây chuyền

**Sentinel** tích hợp trong SCA để quản trị resource ở tầng ứng dụng:
- Flow control / rate limiting.
- Circuit breaking / fallback / degradation.
- System/adaptive protection theo signals được hỗ trợ.
- Một số cơ chế kiểm soát truy cập và resource rules theo module.

### 9.1. Phân biệt rate limit, timeout, circuit breaker

| Cơ chế | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Rate limit** | Giới hạn requests/tài nguyên vào một service | Chỉ 500 QPS cho endpoint |
| **Timeout** | Không để caller chờ vô thời hạn | Payment HTTP timeout 2 giây |
| **Circuit breaker** | Tạm dừng/giảm calls tới dependency đang lỗi | Payment lỗi liên tục, chặn calls tạm thời |
| **Bulkhead** | Không để một dependency chiếm hết threads/connections | Tách pools cho payment vs catalog |
| **Retry** | Thử lại lỗi tạm thời | Retry một GET an toàn có giới hạn |
| **Fallback** | Trả response suy giảm có kiểm soát | Catalog gợi ý tạm thời, không fake payment success |

Sentinel có thể tham gia rate limit/circuit breaker, nhưng timeouts, connection pooling, HTTP retries và retry idempotency còn cần **Spring Cloud/OpenFeign/client, Spring Boot và business design**.

### 9.2. Ví dụ ngắn

~~~java
// Minh họa annotation của Sentinel; chưa có cấu hình rule.
// Cần spring-cloud-starter-alibaba-sentinel và đúng SDK/nhánh.
@RestController
public class CatalogController {
    @GetMapping("/catalog/featured")
    @com.alibaba.csp.sentinel.annotation.SentinelResource("featuredCatalog")
    public List<String> featured() {
        return List.of("BOOK-TEST", "COURSE-TEST");
    }
}
~~~

Đặt annotation chưa tự tạo một rate limit rule; cần định nghĩa rules và kiểm chứng nguồn rules (dashboard/Nacos datasource hoặc MSE policy theo sản phẩm). Nếu blockHandler/fallback được dùng, kiểm tra signature và exception mapping tương ứng.

### 9.3. Thiết kế fallback đúng nghiệp vụ

- Catalog tạm không có recommendation → có thể trả cached/default list, ghi trạng thái degraded.
- Order status read-only → có thể trả trạng thái gần nhất với timestamp.
- Payment/settlement → **không** nên trả “đã thanh toán” khi dependency lỗi, nếu chưa có authoritative confirmation.
- Inventory reservation → không giả mạo thành công; trả pending/retry/circuit open theo contract.

Một fallback làm người dùng tưởng payment thành công có thể nguy hiểm hơn trả lỗi có kiểm soát.

## 10. MSE Microservices Governance và Canary release

**MSE Microservices Governance** tăng khả năng quản trị traffic cho Spring Cloud/Dubbo apps; tài liệu 2026 mô tả kết nối ứng dụng từ **ACK/ACS** cùng region qua governance center, các kiểu traffic protection/canary/graceful startup-shutdown. Đây là **tính năng dịch vụ managed**, không phải mọi SCA starter tự bật.

### 10.1. Một rollout canary

~~~mermaid
flowchart LR
    CLIENT["User requests"] --> GW["Gateway"]
    GW --> ROUTE["MSE governance routing / tags"]
    ROUTE --> STABLE["order-service v1 stable"]
    ROUTE --> CANARY["order-service v2 canary"]
    STABLE --> OBS["ARMS traces and error rate"]
    CANARY --> OBS
    OBS --> DEC{"SLO đạt?"}
    DEC -->|Có| RAMP["Tăng dần v2 traffic"]
    DEC -->|Không| ROLLBACK["Rollback rules / deployment"]
~~~

Canary có thể phân luồng theo headers, labels, callers hoặc cấu hình của tính năng được hỗ trợ. Tuy nhiên:
- Một request có thể đi qua nhiều services; cần **end-to-end route consistency** nếu test canary xuyên chuỗi.
- Không dùng HTTP header do client tùy ý gửi để vượt kiểm soát truy cập.
- Database schema phải tương thích khi v1/v2 chạy cùng lúc.
- Có circuit breaker/rollback nếu error rate, p99 hoặc business invariant xấu.
- MSE traffic rule không tự chạy migration hoặc rollback database.

### 10.2. Kết nối ACK với MSE Governance

Theo tài liệu Alibaba Cloud 06/2026:
1. Có ACK/ACS cluster trong region hỗ trợ, MSE governance đã kích hoạt.
2. Kết nối application workloads theo phương thức được mô tả trong MSE Console.
3. Kiểm tra agent/sidecar/injection/instrumentation hoặc cơ chế kết nối theo version.
4. Bảo đảm chính sách với OSS Sentinel không bị xung đột.
5. Kiểm tra service list, traces, routing và bảo vệ traffic.
6. Chạy canary trên sandbox trước.

**Cảnh báo cụ thể:** Tài liệu MSE ACK/ACS integration nêu trường hợp dùng OSS Sentinel cùng **SentinelFeignAutoConfiguration** có thể gây lỗi kết nối governance center. Không bật chồng hai cơ chế governance rồi đoán rằng chúng tương thích; xác minh theo supported feature/version matrix.

### 10.3. Khi nào tự quản Sentinel, khi nào dùng MSE Governance?

- Chọn **Sentinel tích hợp trong code** khi muốn open-source rules, tự host, kiểm soát behavior tại application.
- Chọn **MSE Governance** khi cần managed control plane, canary toàn chuỗi, dashboard/traffic routing và ít công quản trị hơn theo edition.
- Có thể kết hợp nhưng cần xác minh tránh double rate limiting, conflict instrumentation và routing khó gỡ lỗi.

## 11. RocketMQ: giao tiếp bất đồng bộ giữa các microservices

Một lỗi thiết kế phổ biến là mọi service gọi đồng bộ:
- Order gọi Payment, Inventory, Loyalty, Email và Analytics.
- Chỉ cần Notification ngừng hoạt động là request đặt hàng timeout dù order đã được tạo.
- Các services nối nhau tạo latency và coupling cao.

**RocketMQ** cho phép phát sự kiện theo publish/subscribe:
1. Order business transaction commit.
2. Outbox/producer publish **OrderCreated** với business event ID ổn định.
3. Inventory, Notification, Analytics nhận sự kiện theo nhóm consumer riêng.
4. Consumer xử lý và ACK/retry/DLQ theo giới hạn broker.

### 11.1. SCA RocketMQ integration là gì?

Tài liệu SCA 2025.x cung cấp module **spring-cloud-starter-stream-rocketmq**, liên kết **Spring Cloud Stream Binder** với RocketMQ. Spring Cloud Stream dùng:
- **Binder:** adapter cho middleware.
- **Binding:** kết nối một function/channel của app với destination/topic.
- **Consumer group:** scope chia việc/nhận message theo broker semantics.
- **Destination:** tên topic/kênh theo cấu hình.

Ví dụ kiến trúc:

~~~mermaid
flowchart LR
    O["Order service"] --> OUT["Order outbox / producer"]
    OUT --> R["ApsaraMQ for RocketMQ"]
    R --> I["Inventory group"]
    R --> N["Notification group"]
    R --> A["Analytics group"]
    I --> RDS["Inventory database"]
    N --> M["Email/SMS provider adapter"]
    A --> W["Analytics sink"]
~~~

### 11.2. SCA binder khác RocketMQ broker/SDK trực tiếp

| Phương án | Ưu điểm | Điểm cần kiểm tra |
| --- | --- | --- |
| **Spring Cloud Stream RocketMQ binder** | Function/binding abstraction trong hệ Spring | Hỗ trợ version/mode của ApsaraMQ RocketMQ, headers, retries, ordered messages |
| **RocketMQ Java SDK** | Chủ động kiểm soát semantics/API broker | Thêm boilerplate, phải xử lý ACK/retry trực tiếp |
| **RocketMQ Spring Boot starter** | Gần cách lập trình Spring hơn SDK thấp | Release train/version riêng, không nhầm với SCA starter |
| **EventBridge** | Routing nhiều sources/targets, SaaS/cloud events | Không mặc định cùng delivery semantics với RocketMQ |

**ApsaraMQ for RocketMQ 4.x/5.x** có khác biệt về endpoints, access credentials, push/simple consumer SDK và message types. Không assume starter mã nguồn mở kết nối được mọi instance/message type theo cùng config; đọc matrix từ **ApsaraMQ** và SCA release được chọn.

### 11.3. Idempotent consumers vẫn bắt buộc

RocketMQ giao lại messages trong các tình huống ACK loss, retries và process crash. Một OrderCreated event phát hai lần không được:
- Trừ tồn kho hai lần.
- Tạo hai mã giảm giá.
- Gửi hai request charge.
- Ghi duplicated ledger entries.

Một thiết kế thường:
- Message có **eventId + aggregateId** ổn định.
- Consumer giữ processed_events/inbox với unique constraint trong **cùng RDS transaction** với business effect.
- **ACK chỉ sau COMMIT**.
- Khi retries hết, DLQ có owner và redrive có kiểm soát.
- Producer có transactional outbox hoặc producer transaction mechanism theo version.

**Spring Cloud Stream không tự thêm transaction của RDS vào broker ACK**, và cũng không tự đảm bảo HTTP bên ngoài idempotent.

### 11.4. Khi nào chọn đồng bộ/không đồng bộ?

| Nghiệp vụ | Gợi ý |
| --- | --- |
| User cần phản hồi ngay giá hiện tại | HTTP/gRPC đồng bộ tới catalog/pricing, có timeout/cache |
| Email xác nhận đơn | Event async, notification worker |
| Tính điểm thưởng sau thanh toán | Event async với business unique key |
| Authorize payment trước trả kết quả | Thường cần orchestration đồng bộ hoặc trạng thái pending rõ |
| Cập nhật search index | Event async + version/idempotency |
| Gửi báo cáo/analytics | Async pipeline với backpressure và DLQ |

Cần chọn theo **consistency, latency và business contract**, không chỉ vì RocketMQ có sẵn.

## 12. Seata: bài toán transaction phân tán

Trong monolith dùng một RDS transaction, có thể rollback nhiều câu SQL cùng lúc. Với microservices có databases riêng, Order, Inventory và Account không thuộc **một JDBC transaction**.

**Seata** là một hệ thống hỗ trợ transaction phân tán. Spring Cloud Alibaba có starter tích hợp Seata theo các nhánh tương thích.

### 12.1. Các khái niệm

- **TM (Transaction Manager):** định nghĩa/phối hợp global transaction.
- **TC (Transaction Coordinator):** theo dõi global/branch transaction, thường là Seata Server.
- **RM (Resource Manager):** resource/database tham gia branch.
- **XID:** định danh global transaction được truyền theo request context.

### 12.2. Những mode cần phân biệt

| Mode | Cơ chế khái quát | Cân nhắc |
| --- | --- | --- |
| **AT** | Seata quản lý branch transaction/undo log, thường dựa trên DB SQL phù hợp | Locking, undo_log, supported datasource/SQL forms |
| **TCC** | Business Try/Confirm/Cancel | Nhiều code, idempotency và timeout compensation |
| **Saga** | Long-running steps + compensating actions | Không có rollback cơ sở dữ liệu tức thời trên mọi bước |
| **XA** | Dựa trên two-phase commit hỗ trợ bởi resources | Giới hạn engine, lock, availability và latency |

Không nên suy “có @GlobalTransactional là tự rollback payment provider, OSS file, RocketMQ message và mọi SQL”. Giới hạn của transaction nằm ở **datasource/connector/branch integration** và mode thực tế.

### 12.3. Ví dụ mức kiến trúc

~~~mermaid
flowchart LR
    API["Checkout"] --> ORDER["Order service"]
    ORDER --> SEATA["Seata TC"]
    ORDER --> ODB["RDS orders"]
    ORDER --> INV["Inventory service"]
    INV --> IDB["RDS inventory"]
    SEATA -. "Global TX / branch coordination" .-> ODB
    SEATA -. "Global TX / branch coordination" .-> IDB
~~~

Nếu dùng AT:
- Cần Seata Server/control plane được vận hành.
- Cần database/schema/undo_log và supported SQL/transaction patterns.
- Có thể tạo lock contention và recovery complexity.
- Có rủi ro khi network partition/branch rollback fail.
- Cần metrics cho global transaction duration và pending branches.

### 12.4. Seata, saga và outbox không phải một lựa chọn áp cho mọi thứ

- **Seata** phù hợp những data source/operations được hỗ trợ và transaction cần được phối hợp.
- **Saga** phù hợp workflows dài như booking/payment/shipping, có bước bù nghiệp vụ.
- **Outbox + event consumers** phù hợp eventual consistency và hoạt động async.
- **Một DB/shared transaction** đôi khi đơn giản và an toàn hơn việc vội tách services.

Việc chọn mode phải dựa vào latency SLO, domain invariants, cơ chế compensation, operation count và khả năng vận hành.

## 13. SchedulerX và công việc có lịch trên hệ phân tán

Một ứng dụng Spring Boot có thể dùng **@Scheduled** để chạy job. Nếu deploy ba Pods trên ACK và mỗi Pod tự chạy @Scheduled, một job có thể chạy **ba lần** trừ khi có coordination.

### 13.1. Vai trò của SchedulerX

MSE/Alibaba Cloud có **SchedulerX** để quản lý lịch chạy, failover, theo dõi và phân phối jobs. Tài liệu SCA 2025.x có chương scheduling với SchedulerX managed và ví dụ cách thay thế bằng **ShedLock** trên database.

| Phương án | Lợi ích | Giới hạn |
| --- | --- | --- |
| @Scheduled đơn giản | Dễ viết, không cần external coordinator | Chạy mỗi instance, dễ double execution |
| @Scheduled + ShedLock | Coordination qua DB lock trong một số tình huống | Lock expiry, DB outage, cần bảo vệ business idempotency |
| SchedulerX managed | Quản lý jobs phân tán, monitor/retry theo edition | Phí/quota, SDK/runtime support, cần cấu hình quyền |
| Kubernetes CronJob | Hợp cho batch/job containers | Không thay mọi mô hình distributed task orchestration |

### 13.2. Job chạy một lần không đồng nghĩa effect chỉ một lần

Khi scheduler cho worker A lease, A ghi RDS rồi crash trước cập nhật job status; worker B có thể được chạy lại. Nếu tạo invoice/payment, **vẫn cần business idempotency key và atomic state**.

### 13.3. Khi nào sử dụng?

- Batch tính toán có phân tán và cần giám sát.
- Jobs có retry/backoff và owner rõ.
- Lịch chạy theo khu vực và lịch nghỉ.
- Cần chuyển job khỏi vòng đời của HTTP service.
- Muốn tránh @Scheduled trên mọi Pod cùng chạy mà không có coordinator.

## 14. Gateway và đường vào hệ thống

Spring Cloud Alibaba **không bắt buộc dùng một gateway duy nhất**. Lựa chọn phụ thuộc nơi triển khai:

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| Internet/Edge | CDN/WAF/DNS/ALB | TLS termination, WAF/routing ở biên |
| Managed API ingress | **MSE Cloud-native Gateway** | Ingress/API routing, authentication/traffic policies theo tính năng |
| Spring application gateway | **Spring Cloud Gateway** | Custom routing/filters trong Java/Spring |
| Kubernetes ingress | ACK Ingress/Gateway API theo controller | Route từ cluster vào services |
| Service-to-service | Nacos Discovery + LoadBalancer/Feign hoặc service mesh | Resolve/route nội bộ |

### 14.1. Một gateway không thay mọi security layer

- Gateway xác thực user/tenant không tự biến backend database thành an toàn nếu service chấp nhận requests đi vòng gateway.
- Internal calls cần authorization, network controls và input validation.
- MSE Gateway/Spring Gateway route/canary theo phiên bản, nhưng rate limiting và mTLS có phạm vi khác nhau.
- Dùng **ALB/MSE Gateway** có thể chồng chi phí/route; thiết kế entry points rõ, tránh nhiều proxy không cần thiết.
- Không mở direct public port của từng microservice chỉ vì đã có gateway.

### 14.2. Gateway cho phép đổi implementation

SCA phù hợp với mô hình Spring Cloud, nhưng có thể:
- Dùng Spring Cloud Gateway trong code.
- Dùng MSE Gateway để giảm vận hành.
- Dùng ACK Ingress cho endpoints đơn giản.
- Dùng service mesh cho polyglot traffic, song có thêm control/data plane overhead.

“Spring Cloud Alibaba” không ép chọn toàn bộ middleware của Alibaba Cloud.

## 15. Nơi chạy microservices: ECS, ACK, SAE và không phải vấn đề của SCA

| Nền tảng | Mô hình chạy | Khi phù hợp | Chi phí/việc quản lý |
| --- | --- | --- | --- |
| **ECS** | VM, JAR/service hoặc container tự vận hành | Môi trường nhỏ/legacy, cần host control | Quản lý OS, capacity, scaling và deployment |
| **ACK** | Managed Kubernetes control plane và workloads | Có nhiều services, GitOps/Helm, autoscaling, ingress | Quản lý cluster/node/workload, storage/network |
| **ACK Serverless/ACS** | Kubernetes semantics và serverless compute theo sản phẩm | Giảm quản lý worker nodes ở workload phù hợp | Giới hạn tính năng và billing model theo SKU |
| **SAE (Serverless App Engine)** | Managed deployment ứng dụng JAR/WAR/image | Muốn vận hành Spring Cloud ít hạ tầng hơn | Cần hiểu registry/integration/elasticity và limits |
| **Function Compute** | Event-driven functions | Tasks ngắn, async triggers | Cold starts/timeout/state/connection constraints |

**SCA không triển khai Pod hoặc tạo ECS VM cho bạn.** Nó cung cấp các tích hợp ở **application runtime**; deployment do ACK/ECS/SAE và CI/CD quyết định.

### 15.1. ACK và sự tồn tại của Kubernetes Service Discovery

Kubernetes đã có **Service + DNS**. Có nhất thiết thêm Nacos không?

Không phải lúc nào. Cân nhắc:
- Nếu chỉ có vài services trong một Kubernetes cluster, Kubernetes DNS/Service có thể đủ cho discovery.
- Nếu dùng **Nacos Config** và nhiều apps ngoài Kubernetes (ECS/SAE), Nacos Registry có thể tạo lớp naming chung.
- Nếu cần metadata/group/route động theo Nacos, nó có giá trị riêng.
- Nếu đã dùng service mesh, cần xác định đường discovery và routing nào là authority; tránh hai nguồn routing không nhất quán.
- Trong một số kiến trúc, Kubernetes DNS cho in-cluster traffic còn Nacos dùng cho migration/legacy cross-platform, nhưng phải ghi rõ boundary.

### 15.2. SAE hỗ trợ Spring Cloud

Tài liệu **SAE 2026** mô tả hosting Spring Cloud/Dubbo applications, tích hợp service registry với khả năng Nacos Discovery và quản lý ứng dụng. Các hướng dẫn SAE có thể yêu cầu thay đổi registry config hoặc dùng registry do SAE cung cấp.

**Không mặc định SAE tự kết nối vào mọi MSE Nacos instance** hay yêu cầu tự dựng Nacos mới; chọn mode được hỗ trợ, kiểm tra phạm vi trách nhiệm giữa SAE registry và MSE.

### 15.3. ECS và network

Nếu chạy JAR trên ECS:
- Chọn VPC/vSwitch/SG cùng mạng với MSE Nacos/ApsaraMQ/RDS hoặc có kết nối được phép.
- Đặt app credentials qua RAM role/secret, không trong JAR.
- Dùng systemd/container supervisor, graceful shutdown và readiness.
- Kiểm tra DNS, outbound firewall, route và port đúng.
- Tách public ingress khỏi internal service endpoints.

## 16. Các dịch vụ dữ liệu và cloud services ngoài SCA

SCA không thay thế Spring Data JDBC/JPA hay SDK của Alibaba Cloud. Ví dụ:

| Nhu cầu | Dịch vụ Alibaba Cloud | Cách tích hợp Java |
| --- | --- | --- |
| OLTP | ApsaraDB RDS/PolarDB | JDBC, Spring Data, transaction manager |
| Cache/session | Tair/Redis | Spring Data Redis/Redis client |
| Object storage | OSS | Alibaba Cloud OSS SDK, signed URLs, RAM roles |
| Search/analytics | OpenSearch, Elasticsearch, MaxCompute, Hologres | SDK/JDBC/query connector riêng |
| Async events | RocketMQ/EventBridge/SMQ | SCA binder hoặc SDK theo dịch vụ |
| Secret storage | KMS/Secrets Manager | SDK/agent/env secret injection theo support |
| Identity | RAM/STS | Roles và temporary credentials |
| Container hosting | ACK | Kubernetes manifests/Helm |
| Microservice runtime | SAE | Managed deployment/service management |
| Observability | ARMS/SLS/CloudMonitor | OpenTelemetry/Micrometer/agent/SDK |

### 16.1. Vì sao không nên tìm “SCA starter cho mọi sản phẩm”?

- Có thể không có starter official cho một cloud service.
- Có thể có starter legacy không tương thích Spring Boot 4.
- Dùng cloud SDK được duy trì tốt có thể đơn giản hơn adapter.
- Spring Cloud Alibaba BOM chỉ quản lý **một nhóm dependencies** trong phạm vi dự án, không pin toàn bộ Alibaba Cloud SDKs.

### 16.2. Data consistency giữa các services

Một checkout có thể ghi:
- Order vào RDS.
- Inventory reservation vào RDS khác.
- Payment vào provider external.
- Invoice lên OSS.
- OrderCreated lên RocketMQ.

**Không** có một nút SCA biến cả năm tác động thành một ACID transaction. Thiết kế theo saga/outbox, idempotent operations, compensating actions, reconciliation và retention phù hợp.

## 17. Bảo mật khi kết nối SCA tới Alibaba Cloud

### 17.1. Các lớp bảo mật

| Lớp | Mục tiêu | Công cụ/cấu hình |
| --- | --- | --- |
| VPC/SG/NetworkPolicy | Chỉ cho những workloads cần thiết kết nối | Private endpoints, vSwitch, deny-by-default |
| RAM/STS | Quyền cloud APIs và managed services | Role theo service, short-lived credentials |
| Nacos access control | Ai được đọc/ghi configs và register services | MSE Nacos client auth, namespace/group/dataID grants |
| Config encryption | Bảo vệ secrets/credentials | MSE KMS-integrated encryption hoặc Secrets Manager |
| App authentication | Xác thực caller/tenant | OAuth2/JWT, mTLS theo boundary |
| App authorization | Ai được gọi API/đọc business data | Spring Security, policies, RBAC/ABAC |
| Broker ACL | Ai publish/subscribe topics | ApsaraMQ policy/credentials |
| Database privileges | Giới hạn tables/schema/actions | RDS users/grants và audit |
| Telemetry privacy | Không lộ secrets/PII vào log/trace | Redaction, sampling, retention |

### 17.2. Cảnh báo Nacos mặc định

Tài liệu **MSE Nacos authentication 08/2026** nêu với các engine/edition được mô tả, client authentication có thể **mặc định tắt** và cần bật theo **ConfigAuthEnabled/NamingAuthEnabled**. Vì vậy:
1. Kiểm tra trạng thái auth trên instance thật.
2. Chuẩn bị app credentials/RAM role trước khi bật.
3. Bật và test trên sandbox.
4. Cấp quyền tối thiểu cho namespaces/groups/service/dataIDs.
5. Migrate apps theo thứ tự tránh đồng loạt mất đăng ký.
6. Thu hồi AccessKeys dài hạn dùng cho test.

### 17.3. Không đưa secrets vào Nacos config plaintext

MSE hỗ trợ mã hóa Nacos config qua **KMS** theo edition/version: tài liệu 09/2026 nêu Developer/Professional/Serverless editions và KMS instance được cấu hình phù hợp. Nhưng:
- Mã hóa at rest không có nghĩa người dùng/app có quyền đọc config không thấy plaintext.
- Các chế độ KMS có yêu cầu client extension và key permissions.
- Nên dùng **RAM role + Secret Manager** khi credentials rotation/short lifetime quan trọng.
- Không log full config responses hoặc import values có secrets.
- Không đặt AccessKey trực tiếp vào Git/application.yml.

### 17.4. Quản lý trust boundaries

- Gateway auth không thay service-level authorization.
- Nacos registry không phải security policy engine cho business requests.
- Container Kubernetes namespace không tự ngăn mọi network traffic.
- Cùng Nacos namespace không có nghĩa dữ liệu giữa tenants được cô lập.
- Broker messageId/eventId không thay event signature/authentication.
- Service account có quyền đọc OSS không tự được cấp SELECT RDS.

## 18. Observability: ARMS, SLS, CloudMonitor và OpenTelemetry

Khi request đi qua 4 services, cần thấy **trace xuyên toàn chuỗi** và metrics cho từng dependency.

### 18.1. Ba tín hiệu nền tảng

- **Metrics:** request rate, error rate, p50/p95/p99 latency, CPU/memory, DB pool, broker lag.
- **Traces:** span qua gateway → order → payment → inventory, kèm traceId/correlationId.
- **Logs:** JSON/structured, service, environment, deployment version, event id (không chứa secrets).

### 18.2. Dịch vụ Alibaba Cloud

- **ARMS Application Monitoring:** APM và diagnostics cho Java, với agent/integration.
- **Managed Service for OpenTelemetry:** ingest/trace analysis theo sản phẩm và billing.
- **Simple Log Service (SLS):** log collection/query/alerts.
- **CloudMonitor:** cloud service metrics/alarms.
- **MSE Governance/MSE Gateway monitoring:** traffic policies và service visibility theo edition.

**Spring Cloud Alibaba dependency không tự bật ARMS monitoring cho ứng dụng.** Cần agent/SDK, sampling/exporter config và cloud resource permissions.

### 18.3. Ví dụ SLO

Một dự án đặt mục tiêu minh họa:
- Checkout p95 **dưới 400 ms** với điều kiện payment test provider bình thường.
- API 5xx rate **dưới 0,1%** theo cửa sổ SLO.
- Message backlog age p95 **dưới 30 giây**.
- Zero duplicate payment effects theo business key.
- Config change rollback trong **dưới 10 phút** khi có incident.

Các ngưỡng là **mục tiêu giả định**, không phải SLA được Alibaba Cloud hứa hẹn.

### 18.4. Nacos health check và Kubernetes probes

Tài liệu SCA 2025.x nêu Nacos discovery/config health indicators **disabled by default** và cảnh báo khi bật:
- Nếu Pod **liveness probe** dùng toàn bộ /actuator/health, một gián đoạn Nacos có thể làm nhiều Pods bị restart, tạo cascade failure.
- Liveness nên phản ánh process còn chạy; readiness phản ánh khả năng phục vụ theo business requirements.
- Chỉ đưa registry connectivity vào readiness khi bạn đã đánh giá failover/cache semantics; không mặc định dependent health DOWN = kill process.

### 18.5. Observability phải có SLO từ client

Một service tự đo xử lý 50 ms nhưng caller thấy 2 giây có thể do DNS, connection pool, gateway, retries hoặc client deserialization. Bổ sung **end-to-end tracing** và test multi-hop dưới concurrent load.

## 19. Version compatibility: điều phải xem trước khi code

Spring Cloud Alibaba dùng version train gắn với **Spring Boot và Spring Cloud**. Không chọn SCA starter bằng cách lấy bản mới nhất không xét BOM.

Theo **Spring Cloud Alibaba Release Notes 2025.x**, các dòng được công bố:

| Spring Cloud Alibaba release | Spring Cloud train | Spring Boot base | Java |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0** | 17+ theo repo |
| **2025.1.0.0** | **2025.1.0** | **4.0.0** | 17+ theo repo |
| **2023.x** | **2023.x** | **3.2.x** | 17+ theo repo |
| **2022.x** | **2022.x** | **3.0.x** | 17+ theo repo |
| **2021.x** | **2021.x** | **2.6.x** | 8+ theo repo |

Bảng này ghi **các baseline release trains** để hiểu mapping; **không** khẳng định mọi Boot patch/minor đều được bảo đảm tương thích tự động.

### 19.1. Version components trong SCA 2025.x

| Thành phần | SCA 2025.0.0.0 | SCA 2025.1.0.0 |
| --- | --- | --- |
| Nacos client | 3.0.3 | 3.1.1 |
| Sentinel | 1.8.9 | 1.8.9 |
| RocketMQ | 5.3.1 | 5.3.1 |
| Seata | 2.5.0 | 2.5.0 |
| SchedulerX worker | 1.13.1 | 1.13.3 |

**Quan trọng:** Nacos **client version** trong SCA BOM không đồng nghĩa mọi **MSE Nacos server engine version**; hãy kiểm tra compatibility matrix của Nacos/MSE. ApsaraMQ for RocketMQ managed 4.x/5.x có SDK/protocol khác nhau, nên version RocketMQ library trong BOM không thay thế việc xác minh broker compatibility.

### 19.2. Tại sao không tự trộn dependency versions?

Nếu:
- Spring Boot 4/Jackson 3.
- Spring Cloud 2023.
- SCA 2025.0.
- Nacos client 1.x thêm thủ công.

Hệ thống dễ lỗi AutoConfiguration, NoSuchMethodError, namespace Jakarta/Javax, property binding hoặc startup. Dùng BOM, kiểm tra dependency tree trong môi trường build đã duyệt và test integration theo train.

### 19.3. Migrate từ bootstrap.yml

Trên SCA **2025.1.x**:
- Dùng **application.yml** và **spring.config.import: nacos:...**.
- Không dựa vào bootstrap.yml cũ.
- Kiểm tra Nacos Server 3.x khi dùng default public namespace theo quick start docs.
- Tách discovery/config properties rõ.
- Kiểm tra refreshEnabled và optional/required config.
- Test startup khi Nacos unavailable.

### 19.4. Branch 2025.x không có nghĩa mọi tính năng cloud đều hỗ trợ Boot 4

SCA core đã có Boot 4 integration trong release train 2025.1, nhưng **MSE Governance agents, SAE integration, ApsaraMQ SDK, security/monitoring agents** có matrix riêng. Chỉ nâng Boot sau khi toàn chuỗi đã tương thích, đặc biệt Jakarta/Servlet, Actuator, Feign, Gateway và observability.

## 20. Maven BOM: mẫu Spring Boot 3.5 + SCA 2025.0

Ví dụ sau minh họa **một tập phiên bản tương thích theo release notes**, không có nghĩa project đã được build/test. Hãy dùng trong repo sandbox và cập nhật phiên bản theo advisory/security patch nếu có.

~~~xml
<!-- pom.xml (rút gọn): giả định Spring Boot 3.5.0, JDK 17+ -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.sandbox</groupId>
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
      <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
  </dependencies>
</project>
~~~

### 20.1. Những điều phải xác minh

- Đây là **BOM/dependency mẫu**, không kèm Maven compiler/test/plugins/dependency resolution validation.
- Chỉ thêm starter cần dùng; không đưa mọi starter vào mọi service.
- Với Boot 4, phải chuyển đồng bộ sang Spring Cloud/SCA **2025.1** và kiểm tra thêm client SDKs/agents.
- Starter Seata/RocketMQ/Sentinel có thể thêm ở service phù hợp, không bắt buộc ở tất cả.
- Trong CI, pin phiên bản bằng BOM, chạy dependency convergence/security scans; không copy exclusions không hiểu.
- Nếu dependency manager của tổ chức quản lý Spring Cloud BOM khác, điều phối thứ tự và phạm vi import để không bị override ngoài ý muốn.

## 21. application.yml với MSE Nacos Discovery và Config

Giả sử:
- Đã có MSE Nacos cùng VPC/region phù hợp.
- Namespace ID và Data ID đã tạo.
- App có quyền client authentication.
- File remote **order-service.yaml**, Group **ORDER_SERVICE** tồn tại và được quản lý trong MSE.
- Dùng Spring Cloud Alibaba **2025.0.0.0** để minh họa.

~~~yaml
# application.yml: các giá trị là PLACEHOLDER, KHÔNG chạy nguyên xi.
spring:
  application:
    name: order-service
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_SERVICE"
  cloud:
    nacos:
      discovery:
        server-addr: "REPLACE_WITH_MSE_NACOS_VPC_ENDPOINT:8848"
        namespace: "REPLACE_WITH_REAL_NAMESPACE_ID"
        group: "ORDER_SERVICE"
      config:
        server-addr: "REPLACE_WITH_MSE_NACOS_VPC_ENDPOINT:8848"
        namespace: "REPLACE_WITH_REAL_NAMESPACE_ID"
        group: "ORDER_SERVICE"
server:
  port: 8080
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**Thay placeholder bằng environment/secret injection được phê duyệt, không commit thông tin đăng nhập**. Port **8848** là ví dụ thường gặp của Nacos; lấy **endpoint và port chính xác** từ MSE Console. Việc Nacos client dùng proxy/gRPC/ports khác phụ thuộc version/network, cần kiểm tra Security Group và connectivity.

### 21.1. Required vs optional config

- **nacos:order-service.yaml**: nếu không tải được và cấu hình được yêu cầu, ứng dụng fail startup.
- **optional:nacos:order-service.yaml**: cho phép khởi động thiếu remote config theo semantics của import; phải có defaults an toàn.
- Không dùng optional cho payment thresholds/security policies nếu fallback local có thể khiến nghiệp vụ sai hoặc quá rộng.
- Với secrets, dùng Secret Manager/KMS và credential provider theo hỗ trợ.

### 21.2. Registry-only app

Một provider chỉ cần discovery có thể không cần **spring-cloud-starter-alibaba-nacos-config** và Nacos import. Đừng gắn starter Config lên mọi service rồi tắt import-check chỉ để bỏ qua lỗi thiếu config.

### 21.3. Config refresh không phải database migration

Thay timeout/rate limit thường có thể refresh theo cơ chế được hỗ trợ; thay DB schema, namespace/credentials hay feature critical cần kế hoạch rollout và validation. Không coi refresh event như transaction all-or-nothing cho mọi Pods.

## 22. Ví dụ giao tiếp giữa hai service bằng OpenFeign

Một provider:
~~~java
// catalog-service: Spring Boot 3.x, annotation imports rút gọn.
@RestController
@RequestMapping("/api/catalog")
public class CatalogController {
    @GetMapping("/{sku}")
    public Map<String, Object> get(@PathVariable String sku) {
        return Map.of("sku", sku, "available", true);
    }
}
~~~

Một consumer:

~~~java
// order-service: tạo proxy HTTP từ tên service trong Nacos Registry.
@FeignClient(name = "catalog-service", path = "/api/catalog")
public interface CatalogClient {
    @GetMapping("/{sku}")
    Map<String, Object> get(@PathVariable("sku") String sku);
}

@SpringBootApplication
@EnableFeignClients
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Service name **catalog-service** phải trùng giá trị đăng ký của provider, và hai app phải được phép khám phá trong namespace/group tương ứng.

### 22.1. Luồng runtime

1. catalog-service khởi động và register vào Nacos.
2. order-service khởi động, cấu hình DiscoveryClient.
3. Feign proxy gọi tên catalog-service.
4. Spring Cloud LoadBalancer chọn một instance có thể phục vụ.
5. HTTP request đi trực tiếp đến instance (hoặc qua đường proxy được kiến trúc định nghĩa).
6. Response/exception trả về caller; client áp dụng timeout, retry, fallback nếu đã cấu hình.

### 22.2. Không gọi mặc định là production-ready

Mẫu chưa có:
- Authentication/authorization giữa services.
- HTTP client timeouts, connection pool, retries và circuit breaker.
- DTO validation, service version/API contract.
- Graceful load handling.
- Error mapping/observability.
- Tenant context propagation và trace headers.

**Không dùng retries tự động cho POST tạo đơn/thanh toán nếu thiếu Idempotency-Key.** Với GET, chỉ retry transient errors và có retry budget.

## 23. Nacos Config refresh: thay đổi cấu hình có kiểm soát

Nacos Config cho phép tách tham số khỏi JAR và, ở cấu hình được hỗ trợ, cập nhật giá trị khi ứng dụng đang chạy. Ví dụ một Nacos Data ID **order-service.yaml** chứa:

~~~yaml
app:
  checkout:
    max-items: 20
    feature-promo-enabled: false
    api-timeout-ms: 2500
~~~

Ứng dụng có thể lấy một giá trị từ Spring Environment:

~~~java
// Code minh họa: imports rút gọn, giá trị refresh phụ thuộc
// Nacos Config property-source và runtime configuration.
@RestController
@RequestMapping("/internal/demo")
public class CheckoutConfigController {
    private final Environment environment;

    public CheckoutConfigController(Environment environment) {
        this.environment = environment;
    }

    @GetMapping("/max-items")
    public int maxItems() {
        return environment.getProperty(
            "app.checkout.max-items", Integer.class, 10);
    }
}
~~~

Với bean có trạng thái/copy config vào fields, có thể cần **@RefreshScope** và cơ chế refresh được hỗ trợ. Nhưng refresh không đồng nghĩa tất cả Pods đổi cùng một thời điểm.

### 23.1. Required và optional config

- **nacos:order-service.yaml**: startup cần tải cấu hình này; nếu lỗi có thể fail fast.
- **optional:nacos:order-service.yaml**: có thể khởi động khi remote config không khả dụng theo import semantics; phải có default an toàn.
- Không dùng optional chỉ để che lỗi permission hoặc sai namespace ở production.
- Không refresh database schema hoặc tenant authorization như thể đó là một biến số vô hại.

### 23.2. Bảng cân nhắc refresh

| Cấu hình | Có thể áp dụng động? | Cần lưu ý |
| --- | --- | --- |
| Feature flag không nhạy cảm | Thường phù hợp | Canary, rollback, metrics |
| Rate/timeout threshold | Theo client bean và dynamic rule support | Chống retry storm, kiểm chứng tất cả Pods |
| Log level | Tùy instrumentation | Không bật DEBUG với PII trên production |
| Connection pool | Không tự giả định | Client lifecycle/active connections |
| DB credentials | Dùng secret rotation riêng | Không log secrets; tránh connection failures |
| Nacos namespace/server address | Thường cần migration/restart | Discovery/config client lifecycle |
| Security policy | Phải có approval/audit | Lệch configuration giữa Pods tạo bypass |

### 23.3. Quy trình đổi config production

1. Review rule, schema, default và rollback.
2. Bảo đảm quyền Nacos Data ID/Group/Namespace tối thiểu.
3. Deploy thử vào staging cùng version.
4. Canary service instance nhóm nhỏ theo phương thức được hỗ trợ.
5. Kiểm tra p95/errors/business counters sau update.
6. Mở rộng rollout, ghi change record.
7. Nếu lỗi, revert config version và đối chiếu trạng thái thực trên tất cả instances.

## 24. Sentinel: mẫu đánh dấu resource và giới hạn lưu lượng

~~~xml
<!-- Chỉ thêm ở service cần Sentinel; version dùng từ SCA BOM. -->
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
</dependency>
~~~

~~~java
@RestController
@RequestMapping("/api/catalog")
public class RecommendationController {
    @GetMapping("/recommendations")
    @com.alibaba.csp.sentinel.annotation.SentinelResource(
        value = "catalogRecommendations")
    public List<String> recommendations() {
        return List.of("TEST-SKU-A", "TEST-SKU-B");
    }
}
~~~

**Annotation chưa đủ để áp rate limit.** Cần rule/datasource hoặc dashboard theo sản phẩm/version, và đo p95, error rate. Nếu dùng blockHandler/fallback, kiểm tra method signature và HTTP status mapping; không âm thầm trả 200 cho payment error.

### 24.1. Một phép tính sizing

Nếu một Pod xử lý an toàn 80 requests/s và có 5 Pods thì:

\[
Capacity_{\text{ideal}}=80\times5=400\ \text{requests/s}
\]

Đây là **giới hạn giả định nếu workload phân đều và downstream đủ sức**. Nếu cả 5 Pods ghi vào một hot RDS row, throughput thực có thể thấp hơn nhiều. Rate limit local-per-instance khác global cluster limit; kiểm tra scope của rule.

### 24.2. Fallback đúng nghiệp vụ

- Catalog: cached recommendations có nhãn dữ liệu cũ.
- Order status: stale data có timestamp nếu được phép.
- Payment: không báo thành công khi chưa có authoritative confirmation.
- Inventory: trả pending/retry hoặc từ chối hợp lệ, không giả mạo còn hàng.

## 25. Spring Cloud Stream RocketMQ: ví dụ function consumer

SCA có starter **spring-cloud-starter-stream-rocketmq** cho Spring Cloud Stream Binder, giúp mapping function → topic/consumer group. Điều này không có nghĩa binder hỗ trợ mọi mode của RocketMQ managed 4.x/5.x.

~~~xml
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-stream-rocketmq</artifactId>
</dependency>
~~~

~~~yaml
# PSEUDO CONFIG minh họa Spring Cloud Stream function bindings.
# Không chạy nguyên xi với ApsaraMQ managed 5.x nếu chưa xác minh SDK/protocol.
spring:
  cloud:
    function:
      definition: orderCreatedConsumer
    stream:
      bindings:
        orderCreatedConsumer-in-0:
          destination: "orders-created-test"
          group: "inventory-consumers-test"
      rocketmq:
        binder:
          name-server: "REPLACE_WITH_COMPATIBLE_ROCKETMQ_NAMESERVER"
~~~

~~~java
// Function-style pseudocode, chưa có đầy đủ imports và beans.
@Configuration
public class OrderEventsConfiguration {
    @Bean
    public Consumer<OrderCreatedEvent> orderCreatedConsumer(
            InventoryReservationService service) {
        return event -> service.reserveIdempotently(event);
    }
}
~~~

Consumer vẫn phải:
- Validate event schema/source/tenant.
- Dùng **eventId ổn định và unique inbox** trong cùng DB transaction với business effect.
- ACK/báo success chỉ sau commit.
- Chuyển lỗi transient tới retry và permanent poison events tới DLQ.
- Tránh gửi cùng payment/stock reservation effect hai lần.
- Theo dõi consumer lag và DLQ depth.

### 25.1. Chọn binder hay SDK trực tiếp

Dùng binder khi generic function/binding semantics đủ. Dùng SDK direct khi cần message types, ordering, idempotent producer, transactions, ACK control hoặc auth/protocol do binder/version chưa hỗ trợ. Luôn đối chiếu **SCA RocketMQ binder vs managed ApsaraMQ endpoint/SDK**.

## 26. Seata: ví dụ annotation và giới hạn transaction

Một code base có thể gọi ba dịch vụ khi checkout:

~~~java
// PSEUDOCODE: chỉ mô tả entry point của global transaction,
// chưa có Seata Server, XID propagation, datasource và undo_log.
@Service
public class CheckoutOrchestrator {
    @GlobalTransactional(name = "checkout-demo",
                         rollbackFor = Exception.class)
    public void checkout(String orderId) {
        orderService.createPending(orderId);
        inventoryService.reserve(orderId);
        accountService.debit(orderId);
    }
}
~~~

Đoạn này **không** tự biến những lời gọi thành transaction atomic:
- Mỗi branch/datasource phải tham gia Seata mode tương ứng.
- Server TC và mapping phải chạy đúng.
- AT mode cần undo_log/locks và SQL/data source hỗ trợ.
- Global transaction kéo dài làm tăng coupling và lock contention.
- External PSP, email, OSS object write không tự rollback theo RDS.

### 26.1. Khi nào chọn saga/outbox thay vì Seata?

Với booking/shipping/approval kéo dài hoặc external APIs không hỗ trợ branch transaction, **saga + compensating actions + transactional outbox** thường dễ giải thích hơn giữ global transaction. Với RDS local operations trong một service, có thể chỉ cần @Transactional và không cần Seata.

## 27. CI/CD và triển khai lên ACK/SAE

~~~mermaid
flowchart TD
    COMMIT["Pull request"] --> TEST["Unit + contract + integration tests"]
    TEST --> SEC["BOM/dependency/security scans"]
    SEC --> BUILD["Build reproducible signed image/JAR"]
    BUILD --> DEPLOY["Deploy sandbox ACK/SAE"]
    DEPLOY --> REGISTER["Nacos registration + config check"]
    REGISTER --> LOAD["Smoke/load/fault tests"]
    LOAD --> CANARY["Production canary rollout"]
    CANARY --> OBS["ARMS/SLS p95, errors, business metrics"]
    OBS --> PASS{"SLO pass?"}
    PASS -->|Có| COMPLETE["Progressive rollout"]
    PASS -->|Không| ROLLBACK["Rollback deployment/config"]
~~~

### 27.1. Quy tắc rollout

- Build một immutable artifact; deploy các môi trường bằng config/secret riêng.
- Không sửa tay JAR trong production.
- Gắn version/env/region labels vào logs và metrics.
- Readiness/graceful shutdown phải giúp gateway/Nacos tránh route vào Pod đang dừng.
- Tách canary app version và DB migration.
- Khi config remote thay đổi, audit ai thay và cách rollback.
- Kiểm tra link Nacos, DB, MQ trong sandbox trước khi mở traffic.
- Không để liveness probe phụ thuộc nhất thời vào Nacos connectivity.

### 27.2. Schema migration khi v1/v2 cùng chạy

1. **Expand:** thêm schema tương thích ngược.
2. Deploy version mới vẫn hiểu schema cũ.
3. Backfill theo batch có checkpoint.
4. Chuyển traffic và kiểm tra business invariants.
5. **Contract:** dọn schema cũ sau khi không còn clients cũ.
6. Có data recovery plan; **MSE canary không tự rollback database schema**.

## 28. Lộ trình chuyển từ Spring Boot monolith sang microservices

Không nên hiểu “dùng Spring Cloud Alibaba” là phải tách ngay toàn bộ một ứng dụng đang chạy tốt.

### 28.1. Giai đoạn 1: phân tích domain

1. Vẽ bounded contexts: order, inventory, payment, catalog, customer.
2. Xác định ai sở hữu từng bảng/transaction.
3. Đo traffic, CPU, memory, p95/p99 và failure rates hiện tại.
4. Tìm những phần thực sự cần deploy/scale độc lập.
5. Thống nhất API/event contracts giữa các nhóm.
6. Viết test cho các business invariants trước khi tách dữ liệu.

### 28.2. Giai đoạn 2: modular monolith

Nếu một team nhỏ chưa có automated tests, CI/CD hoặc distributed tracing, ưu tiên **modular monolith**:
- Tách module/package/ports rõ trách nhiệm.
- Cấm truy cập trực tiếp bảng của module khác không qua contract.
- Chuẩn hóa error handling và logging.
- Tạo integration tests dùng dataset giả.
- Chỉ tách service khi thấy lợi ích cụ thể.

### 28.3. Giai đoạn 3: tách service ít rủi ro

Bắt đầu với catalog/notification/search projection:
1. Tạo Spring Boot service độc lập.
2. Dùng Nacos Discovery hoặc Kubernetes Service, không dùng cả hai ngẫu nhiên.
3. Thêm OpenFeign/HTTP client với timeout và metrics.
4. Dùng RabbitMQ/Kafka/RocketMQ hoặc event abstraction được chọn khi cần async.
5. Nếu dùng RocketMQ, có outbox/inbox/DLQ và idempotency.
6. Chuyển traffic từng phần với MSE/Gateway/Ingress theo khả năng.
7. Đo SLO, rollback khi lỗi.

### 28.4. Giai đoạn 4: tăng managed governance khi có nhu cầu

Khi số services/teams lớn hơn:
- Dùng MSE Nacos thay tự host nếu gánh nặng vận hành cao.
- Bổ sung MSE Governance nếu cần canary toàn chuỗi và traffic protection.
- Xem xét SchedulerX cho jobs phân tán.
- Đánh giá dịch vụ gateway khác nhau, tránh proxy chồng lớp.
- Chuẩn hóa observability, SLO và automated dependency/version scans.

### 28.5. Giai đoạn 5: tách payment/database cẩn thận

Payment, settlement và inventory reservation có tính nhất quán nghiêm ngặt:
- Có business idempotency keys và authority records.
- Không cố tạo một distributed transaction bao trùm PSP/OSS bằng Seata.
- Có saga/outbox nếu workflow dài, rõ compensation.
- Có reconciliation trước khi xóa đường code monolith cũ.
- Test race conditions, retries và partial failures.

## 29. Trade-off: mức độ portable và vendor coupling

Spring Cloud Alibaba cung cấp abstractions Spring Cloud cho một phần cơ chế, nhưng không xóa khác biệt semantics của các sản phẩm.

| Thay đổi công nghệ | Có thể tương đối dễ ở lớp nào? | Cần thiết kế lại ở lớp nào? |
| --- | --- | --- |
| Nacos Discovery → Kubernetes Service | Service resolution/HTTP client ở mức tên | Namespace/group/metadata/health routing |
| Nacos Config → ConfigMap/Config Server | App properties, feature flags | Refresh semantics, access control, source precedence |
| RocketMQ → Kafka | Consumer/producer interface qua abstraction | Partition order, retries, DLQ, transactions, headers |
| Sentinel → Resilience4j | Circuit breaker/rate limiting ở boundary | Rule model, metrics, dashboard và fallback signatures |
| Self-hosted Nacos → MSE managed Nacos | Nacos client API khi tương thích | VPC, DNS, auth, billing, config migration |
| ECS → ACK/SAE | JAR/container business code | Probes, rollout, resource limits, identity, discovery |
| Spring Gateway → MSE Gateway | Path/route patterns thông thường | Filters/plugins/auth/WAF/canary semantics |

**Không hứa “chỉ đổi cấu hình, không đổi code” trong mọi migration.** Tính di động giảm khi app dùng nhiều tính năng vendor-specific: RocketMQ MessageGroup, Nacos routing metadata, MSE gray-release rules hoặc Seata XID propagation.

### 29.1. Chọn abstraction có chủ đích

- Dùng Spring Cloud interfaces ở những chỗ đủ chức năng.
- Giữ broker-specific code trong adapter.
- Không cho domain service gọi API quản trị MSE trực tiếp.
- Không đưa Nacos Namespace/Group vào entity nghiệp vụ.
- Chuẩn hóa event schema/IDs độc lập với broker.
- Dùng provider SDK riêng khi cần chức năng đặc thù, nhưng cô lập coupling.

### 29.2. “Ít dependencies” là một chiến lược

Một REST-only service thường không cần đủ Nacos Config, Sentinel, Seata, SchedulerX, RocketMQ, OSS SDK, DB drivers và MSE agents. Phụ thuộc thừa tăng memory, startup, attack surface, CVEs và khó chẩn đoán auto-configuration.

## 30. Bảng khắc phục sự cố theo lớp

| Triệu chứng | Nguyên nhân thường gặp | Việc kiểm tra |
| --- | --- | --- |
| Nacos không có service registration | Sai namespace/Group/endpoint hoặc client auth | MSE service list, app name, VPC/DNS |
| Ứng dụng không khởi động vì Nacos Config | Thiếu Data ID hoặc spring.config.import | Required/optional, Group/Namespace, permissions |
| Config sửa rồi app không đổi | Bean không refresh hoặc rule chưa được publish | Config history, refreshEnabled, @RefreshScope |
| Dev nhìn thấy prod config | Dùng chung namespace/roles | RAM/Namespace/Data ID grants, environment isolation |
| Kubernetes Pods restart hàng loạt khi Nacos chập chờn | Registry health được gắn vào liveness | Tách liveness/readiness/health indicators |
| OpenFeign trả 503 | Không tìm thấy instance hoặc route sai | LoadBalancer, discovery metadata, health |
| OpenFeign timeout kéo dài | HTTP client timeout/retry mặc định không phù hợp | p95 traces, connection pool, retry budget |
| Sentinel annotation không giới hạn traffic | Chưa có rule hoặc resource name sai | Rule datasource/dashboard, resource metrics |
| Hai lớp Sentinel/MSE Governance xung đột | Chồng agents/auto-config/rules | Supported matrix, remove conflicting integration |
| Canary v2 gây 502 | Readiness/draining/endpoint chưa đồng bộ | Gateway, Nacos deregistration, graceful shutdown |
| RocketMQ consumer nhận trùng | At-least-once, ACK loss | Unique inbox và ACK after COMMIT |
| RocketMQ delay/backlog | Downstream DB chậm, retry storm | Consumer lag, DLQ, backpressure |
| Seata không rollback branch | XID/TC/undo_log/SQL mode | Seata logs, branch registrations, datasource support |
| Scheduler job chạy ba lần | @Scheduled trên ba Pods | SchedulerX/ShedLock, business idempotency |
| ARMS không thấy trace | Agent/exporter chưa tích hợp | Agent status, sampling, exporter endpoints |
| Spring Boot nâng cấp bị lỗi linkage | BOM không tương thích | Dependency versions và release notes |
| Chi phí MSE/ApsaraMQ tăng | Thừa instance/SKU, retry hoặc lưu trữ | Billing breakdown, alarms, retention |

### 30.1. Runbook khi Nacos mất kết nối

1. Kiểm tra trạng thái MSE Nacos instance và thay đổi gần nhất.
2. Xem endpoint, DNS, VPC routes, auth policy và namespace.
3. Kiểm tra client cached-instance behavior theo SDK đang dùng.
4. Không tự restart toàn bộ Pods chỉ vì registry health DOWN.
5. Đóng băng config releases và scaling changes nếu control plane đang lỗi.
6. Khôi phục kết nối, kiểm tra stale service registrations.
7. Xác minh request success rate và latency sau hồi phục.
8. Tạo incident review, bổ sung failover tests.

### 30.2. Runbook khi payment-service chậm

1. Trace gateway→order→payment để xác định latency ở client/network/service/DB.
2. Giới hạn retries và concurrency; áp timeout/breaker.
3. Không trả “payment success” giả làm fallback.
4. Chuyển đơn sang trạng thái pending nếu business cho phép.
5. Dùng outbox và reconciliation sau khi provider phục hồi.
6. Kiểm tra duplicate charge/refund idempotency key.
7. Theo dõi downstream recovery và customer-facing status.

## 31. Chi phí và mô hình lựa chọn managed services

**Spring Cloud Alibaba mã nguồn mở** không đồng nghĩa toàn bộ microservice platform trên Alibaba Cloud miễn phí.

### 31.1. Các nhóm chi phí

| Nguồn chi phí | Ví dụ |
| --- | --- |
| Compute hosting | ECS, ACK worker nodes, SAE instances/CPU/memory |
| Registry/config | MSE Nacos instance theo edition/SKU/billing |
| Governance/gateway | MSE Governance, MSE Cloud-native Gateway, ALB/WAF |
| Messaging | RocketMQ instance, storage, message requests/throughput, network |
| Transactions/scheduling | Seata Server tự vận hành hoặc SchedulerX managed |
| Data | RDS/PolarDB, Tair, OSS, snapshot/backup |
| Observability | ARMS, Managed OpenTelemetry, SLS, CloudMonitor |
| Networking | NAT, cross-region, public transfer, private link |
| O&M | On-call, incidents, deployment automation, disaster recovery |

Một công thức hoạch định thô:

\[
C_{\text{monthly}}\approx
C_{\text{compute}}+
C_{\text{registry}}+
C_{\text{gateway}}+
C_{\text{messaging}}+
C_{\text{data}}+
C_{\text{observability}}+
C_{\text{network}}+
C_{\text{operations}}
\]

Công thức là **cấu trúc ước lượng**, không phải billing formula chính thức. Chi phí thật phụ thuộc region, billing unit, edition, discount, retention, traffic và workload.

### 31.2. Self-hosted Nacos không chắc rẻ hơn

Self-hosted có thể không có phí MSE nhưng cần:
- ECS/ACK capacity.
- Storage và backup.
- HA cluster và failover.
- Upgrade/security patch.
- Giám sát và troubleshooting.
- On-call engineering.

MSE managed có phí dịch vụ nhưng giảm gánh nặng vận hành. So sánh **total cost of ownership**, không chỉ một SKU/tháng.

### 31.3. Các cách giảm chi phí

- Không dùng hai registry nếu Kubernetes Service đủ.
- Không dựng gateway chồng lớp khi một lớp đáp ứng yêu cầu.
- Đặt log sampling/retention có chủ đích; tránh trace 100% traffic peak mà không tính phí.
- Tách dev/prod resource policies và dọn namespace/instances thử nghiệm đúng hạn.
- Dùng autoscaling/rightsizing theo CPU, memory, SLO và traffic.
- Tối ưu retries, tránh message storms và repeated downstream calls.
- Chọn shared managed service khi multi-team governance và isolation cho phép.
- Gắn tags/owner/billing alerts vào managed resources.

## 32. Bài thực hành A: Nacos Discovery với provider và consumer

**Điều kiện:** Có Nacos 3.x local lab hoặc MSE Nacos sandbox đang chạy, JDK 17+, Maven phù hợp, Spring Boot/SCA BOM đã chọn. Nếu dùng MSE, phải có VPC/endpoint, client auth và namespace được phê duyệt.

### 32.1. Mục tiêu

- Đăng ký catalog-service.
- Đăng ký order-service.
- order-service gọi catalog-service qua tên service, không IP.
- Tăng hai instances catalog-service và quan sát routing.
- Mô phỏng dừng một instance, xác minh readiness/routing.
- Ghi metrics về latency/error.

### 32.2. Các bước

1. Chọn release train có bảng tương thích, ví dụ SCA 2025.0.0.0 + Spring Boot 3.5.0.
2. Tạo hai ứng dụng Spring Boot Maven, chỉ thêm starters cần thiết.
3. Với provider, dùng Nacos Discovery starter, tạo GET /api/catalog/{sku}.
4. Với consumer, dùng Nacos Discovery + OpenFeign + LoadBalancer.
5. Dùng đúng server-addr/namespace và service name.
6. Khởi động provider, xác minh xuất hiện trong Nacos/MSE Services.
7. Khởi động consumer, gọi Feign và xem response.
8. Chạy provider replica thứ hai với cổng khác trong lab (hoặc Pods).
9. Gửi nhiều requests, quan sát các instances được chọn.
10. Tắt một replica, kiểm tra removal/graceful shutdown và error rate.
11. Xác minh startup failure/timeout khi Nacos không khả dụng theo config.
12. Dừng/dọn sandbox resources sau test.

### 32.3. Kết quả cần ghi

| Tiêu chí | Số đo/quan sát thực | Pass? |
| --- | --- | --- |
| Provider xuất hiện trong registry | ... | ... |
| Consumer resolve đúng service name | ... | ... |
| Có hai providers active | ... | ... |
| Request thành công qua Feign | ... | ... |
| Tắt một replica không gây lỗi kéo dài | ... | ... |
| Security groups/auth đúng | ... | ... |
| No credentials committed/logged | ... | ... |

**Không bịa kết quả** nếu chỉ đọc tài liệu và chưa cấp phát instance thực tế.

## 33. Bài thực hành B: Nacos Config + Sentinel và xử lý lỗi

### 33.1. Mục tiêu

- Tạo remote configuration trong Nacos.
- Thay một giá trị và quan sát refresh.
- Áp một Sentinel flow-control rule trên endpoint test.
- Chứng minh rate limiting không làm fallback sai nghiệp vụ.

### 33.2. Quy trình

1. Tạo Nacos Namespace sandbox và Group ORDER_SERVICE.
2. Tạo Data ID order-service.yaml chứa max-items=20.
3. Cấu hình application.yml với **spring.config.import** và endpoint đúng.
4. Chạy app, đọc max-items qua endpoint test.
5. Release config mới max-items=25.
6. Kiểm tra thời gian cập nhật theo refresh mechanism thực của service.
7. Nếu không đổi, xem bean/config source/refreshEnabled.
8. Thêm Sentinel starter vào catalog-demo app, đánh dấu resource.
9. Thiết lập rule theo supported datasource và resource name.
10. Gửi traffic giả trên sandbox vượt ngưỡng.
11. Quan sát block count/errors và fallback response.
12. Test Nacos connection loss không gây liveness restart loop.
13. Rollback config, ghi change history/audit.

### 33.3. Điều cần trả lời

- spring.config.import khác bootstrap.yml trên SCA 2025.1 như thế nào?
- Tại sao optional:nacos có thể nguy hiểm cho config bảo mật?
- Vì sao @SentinelResource chưa đủ để rate limit?
- Tại sao liveness không nên phụ thuộc Nacos availability?
- Local rate limit trên từng Pod khác global rate limit ra sao?

## 34. Bài thực hành C: RocketMQ, outbox và canary

### 34.1. Mục tiêu

Xây dựng quy trình nhỏ:
- order-service ghi order.
- outbox relay phát OrderCreated vào sandbox RocketMQ.
- inventory-consumer cập nhật reservation idempotent.
- Canary version 2 của consumer xử lý read model khác nhưng **không trừ kho hai lần**.

### 34.2. Các bước

1. Tạo RDS test schema gồm orders, outbox, processed_events, inventory_reservation.
2. Thực hiện local DB transaction insert order+outbox.
3. Tạo broker test topic tương thích SDK/binder bạn chọn.
4. Relay publish một eventId ổn định.
5. Consumer nhận event, ghi inbox+reservation trong cùng transaction.
6. Mô phỏng crash **sau COMMIT trước ACK**.
7. Broker redeliver; consumer detect duplicate, không reservation lần hai.
8. Thử producer retry với broker message ID khác nhưng cùng business eventId.
9. Thử eventId mới cùng orderId, kiểm tra business unique key.
10. Đặt DLQ cho permanent errors và redrive một sample sau khi sửa code.
11. Canary v2 traffic theo MSE/Gateway support và đo business effects.
12. Kiểm tra logs, tracing, consumer lag và chi phí sandbox.

### 34.3. Các assertion

| Điều kiện | Kết quả cần đạt |
| --- | --- |
| Event xử lý một lần | Một reservation |
| Event giao hai lần | Vẫn một reservation |
| Producer retry cùng business intent | Không nhân đôi effect |
| Crash before COMMIT | Retry tạo đúng một effect |
| Crash after COMMIT, before ACK | Retry được ACK là duplicate |
| Canary v1/v2 | Không cùng tạo hai reservations |
| DLQ redrive | Không vượt business invariants |
| Cleanup | Không còn instance/resource test không cần |

## 35. Case study: nền tảng thương mại điện tử trên Alibaba Cloud

### 35.1. Bối cảnh giả định

Một hệ thống:
- 15 microservices Spring Boot.
- Deployment trên ACK nhiều replicas.
- RDS/PolarDB lưu dữ liệu đơn, tồn kho và thanh toán.
- Catalog/cache dùng Tair.
- Ứng dụng có yêu cầu p95 dưới 500 ms cho đọc danh mục.
- Flash sale tạo đột biến traffic gấp 8 lần bình thường.
- Cần canary release không ngắt dịch vụ, và email/analytics async.
- Team chưa muốn tự vận hành Nacos 3 nodes/monitoring backup.

Các con số này là **đầu bài giả định**, không phải benchmark của Alibaba Cloud.

### 35.2. Giải pháp

~~~mermaid
flowchart TD
    USERS["Web/Mobile clients"] --> EDGE["WAF/ALB/MSE Gateway"]
    EDGE --> O["order-service on ACK"]
    EDGE --> C["catalog-service on ACK"]
    O --> P["payment-service on ACK"]
    O --> I["inventory-service on ACK"]
    O --> DB["RDS/PolarDB"]
    C --> TAIR["Tair cache"]
    O --> MQ["ApsaraMQ RocketMQ"]
    MQ --> NOTIF["notification-service"]
    MQ --> ANALYTICS["analytics consumer"]
    O -. "Nacos Discovery/Config" .-> MSE["MSE Nacos managed"]
    P -. "Nacos Discovery/Config" .-> MSE
    I -. "Nacos Discovery/Config" .-> MSE
    GOV["MSE Governance/Sentinel"] -. "Canary/limits" .-> O
    GOV -. "Traffic policies" .-> P
    ARMS["ARMS/SLS/CloudMonitor"] -. "Traces/metrics/logs" .-> O
    ARMS -. "Traces/metrics/logs" .-> P
~~~

### 35.3. Quyết định kỹ thuật

1. Chọn release train SCA/Boot/Cloud tương thích, pin BOM.
2. MSE Nacos cho service discovery/config, namespace tách environments.
3. OpenFeign/LoadBalancer cho catalog and inventory synchronous reads có timeout.
4. Sentinel/MSE Governance giảm traffic vượt capacity với fallback đúng.
5. RocketMQ cho email/analytics, RDS outbox/inbox chống duplicate.
6. Không yêu cầu Seata cho tất cả flows; payment external dùng saga/state machine/reconcile.
7. SchedulerX cho jobs có lịch cần một logical execution với monitoring.
8. ARMS/SLS/CloudMonitor cho quan sát từng hop và dependency.
9. Deploy v1/v2 đồng thời chỉ khi DB schema tương thích.
10. MSE Canary giảm rủi ro phát hành, đi kèm business correctness metrics.
11. Test flash sale, pod failure, Nacos outage, duplicate messages và rollback.
12. Thực hiện cost comparison managed vs self-hosted dựa trên thực đo.

### 35.4. Điều gì xảy ra khi Nacos mất kết nối?

Service đã có instance list cache **có thể** tiếp tục gọi nhau trong một số thời điểm tùy SDK/config, nhưng new instances/config update có thể gặp trục trặc. Không dựa vào điều đó như HA guarantee toàn diện. Runbook nên bảo vệ app liveness, kiểm tra local readiness và khôi phục control plane.

### 35.5. Điều gì xảy ra khi payment-service bị timeout?

- Order chuyển PENDING_PAYMENT hoặc trạng thái được domain định nghĩa.
- Sentinel/circuit breaker giới hạn retry storm.
- Không fallback thành PAID.
- Event outbox đảm bảo recovery actions không mất.
- Provider payment ID/idempotency key giúp tránh charge trùng.
- ARMS traces xác định bottleneck; reconciliation khôi phục trạng thái.

### 35.6. Đánh giá thành công

Hệ thống cần chứng minh:
- Chỉ có một business charge/award cho một intent.
- Canary có rollback khi p95/errors vượt ngưỡng.
- Nacos lỗi không tạo restart storm.
- Config thay có audit và rollback.
- No raw credentials/PII in logs.
- Không có DLQ events bị bỏ quên.
- Chi phí theo request và môi trường được theo dõi.

## 36. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “SCA là dịch vụ managed trên Alibaba Cloud” | SCA là thư viện mã nguồn mở; MSE/SAE/ApsaraMQ là các dịch vụ managed riêng |
| “Thêm starter là đã có Nacos Server” | Starter cần endpoint Nacos đã triển khai/cấp phát |
| “Nacos chuyển tiếp mọi HTTP request” | Registry trả service instances; caller giao tiếp qua network/client |
| “Nacos namespace tự tạo security boundary” | Chỉ là logical isolation; vẫn cần RAM/auth/VPC |
| “Bật Nacos authentication không ảnh hưởng ứng dụng” | Client phải được cấp credentials/roles trước khi bật |
| “bootstrap.yml vẫn là cách chuẩn mọi bản SCA” | 2025.1.x yêu cầu spring.config.import, không còn bootstrap integration cũ |
| “BOM mới nhất dùng được với Boot bất kỳ” | Phải khớp Spring Boot + Spring Cloud + SCA release train |
| “@SentinelResource tự tạo rule” | Cần cấu hình rule và datasource/dashboard |
| “MSE Governance + Sentinel OSS không bao giờ xung đột” | Có compatibility caveats, cần xem docs/agent configs |
| “Service discovery là service authorization” | Discovery không thay identity và quyền nghiệp vụ |
| “RocketMQ bảo đảm exactly-once business effect” | At-least-once có retry/duplicates; cần inbox/outbox/idempotency |
| “Seata tự rollback mọi HTTP call/payment” | Hạn chế resource/branch/mode, external effects cần saga |
| “@Scheduled một lần khi deploy nhiều Pods” | Mỗi Pod có thể chạy; cần coordinator và business idempotency |
| “Kubernetes có DNS nên Nacos luôn vô ích” | Kubernetes DNS có thể đủ; Nacos có thêm config/metadata/cross-runtime tùy nhu cầu |
| “MSE managed thì không cần monitoring” | Vẫn cần ARMS/SLS/app SLIs, incident response |
| “Canary rollback luôn rollback database” | Database migration/recovery là kế hoạch riêng |
| “SCA làm ứng dụng portable 100%” | Vendor-specific APIs/messages/config làm tăng coupling |
| “Dùng mọi starter tăng khả năng hệ thống” | Tăng complexity, memory, CVEs và startup conflicts |
| “Self-hosted Nacos luôn rẻ hơn MSE” | Cần so total cost of ownership |
| “Có nhiều microservices thì tốt hơn monolith” | Lợi ích phụ thuộc bounded contexts và năng lực vận hành |

## 37. Checklist trước khi đưa SCA vào production

- [ ] Đã chứng minh microservices đem lại lợi ích hơn modular monolith.
- [ ] Đã xác định bounded contexts, service ownership và data ownership.
- [ ] Đã chọn Spring Boot/Cloud/SCA BOM tương thích theo release notes.
- [ ] Có dependency lock/security scanning và test trên JDK/SDK/agents thực tế.
- [ ] Chỉ dùng SCA starters cần thiết cho từng service.
- [ ] Đã chọn một authority cho discovery: Nacos/MSE hoặc K8s Service phù hợp.
- [ ] Nacos endpoint/port, region/VPC và namespace/group được cấu hình chính xác.
- [ ] MSE Nacos client authentication và RAM least privilege đã được bật/kiểm tra.
- [ ] Remote config có Data ID, Group, Namespace, owner, audit và rollback version.
- [ ] Với SCA 2025.1, dùng spring.config.import thay bootstrap.yml.
- [ ] Required vs optional Nacos configs có startup policy an toàn.
- [ ] Spring Cloud OpenFeign/LoadBalancer có timeout, retry budget và auth phù hợp.
- [ ] Sentinel flow rules/circuit breakers được test dưới load, fallback đúng nghiệp vụ.
- [ ] MSE Governance canary/agent tương thích OSS Sentinel và runtime version.
- [ ] API Gateway/Ingress, WAF, VPC và internal auth có boundary rõ ràng.
- [ ] RocketMQ consumers xử lý duplicate, retries, DLQ và outbox/inbox.
- [ ] Không dùng external PSP/email mà kỳ vọng @Transactional rollback được.
- [ ] Chỉ dùng Seata với mode, data source và global transaction setup hỗ trợ.
- [ ] Scheduled jobs có coordination, replay/idempotency và observability.
- [ ] ACK/ECS/SAE readiness, graceful shutdown và resource limits đã test.
- [ ] Không gắn Nacos transient failure trực tiếp vào Kubernetes liveness.
- [ ] Có ARMS/OpenTelemetry/SLS/CloudMonitor và metrics p95/p99, error rate, lag.
- [ ] Có load test, fault injection và DR/cutover runbook.
- [ ] Canary v1/v2 tương thích DB schema; rollback không làm mất business correctness.
- [ ] Secrets qua KMS/Secrets Manager/STS theo hỗ trợ, không hard-code.
- [ ] Có security review cho tenants, PII, logs và broker payload.
- [ ] Có billing budget/alarms/tags cho MSE, ACK/SAE, RocketMQ, ARMS, data/network.
- [ ] Có owner, on-call, SLO, runbook và checklist cleanup sandbox.

## 38. Tài liệu tham khảo và tổng kết

### 38.1. Nguồn chính thức đã đối chiếu

Các liên kết dưới đây giúp người học kiểm tra phiên bản mới nhất trước khi triển khai. Tài liệu ví dụ MSE có thể dùng Spring Boot đời cũ để minh họa kết nối, vì thế **cần đối chiếu SCA Release Notes trước khi copy Maven versions**.

1. [Spring Cloud Alibaba — What is SCA?](https://sca.aliyun.com/en/docs/2025.x/overview/what-is-sca/) — định vị mã nguồn mở và phạm vi tích hợp.
2. [Spring Cloud Alibaba — Release Notes 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot/Cloud/SCA compatibility và component versions.
3. [Spring Cloud Alibaba — GitHub project](https://github.com/alibaba/spring-cloud-alibaba) — BOM/release trains và source code.
4. [Nacos — Quick Start 2025.x](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — starters/config/discovery.
5. [Nacos — Advanced Guide 2025.x](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — spring.config.import, namespace, refresh, health checks.
6. [Sentinel — Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/) — starter/@SentinelResource.
7. [Sentinel — Overview](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/overview/) — flow control/circuit breaker.
8. [RocketMQ — SCA Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/rocketmq/quick-start/) — Spring Cloud Stream binder.
9. [RocketMQ — SCA Overview](https://sca.aliyun.com/en/docs/2025.x/user-guide/rocketmq/overview/) — messaging abstractions.
10. [Seata — SCA Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/seata/quick-start/) — distributed transaction integration.
11. [SchedulerX — SCA Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/schedulerx/quick-start/) — managed jobs/ShedLock.
12. [MSE — What is Microservices Engine?](https://www.alibabacloud.com/help/en/mse/product-overview/what-is-mse) — registry, gateway, governance và scheduling modules.
13. [MSE — Register Spring Cloud apps with Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications) — endpoint, provider/consumer discovery.
14. [MSE — Nacos Config Management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — quản lý config theo namespace.
15. [MSE — Nacos client authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) — ConfigAuthEnabled/NamingAuthEnabled, RAM roles.
16. [MSE — Fine-grained Nacos Config authorization](https://www.alibabacloud.com/help/en/mse/user-guide/fine-grained-authorization-in-configuration-centers) — permission theo namespace/group/dataID.
17. [MSE — KMS config encryption](https://www.alibabacloud.com/help/en/mse/user-guide/create-and-use-encrypted-configurations) — version/edition và KMS.
18. [MSE — Microservices Governance](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/) — canary/traffic governance.
19. [MSE — Enable governance for ACK/ACS](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster) — kết nối và caveat OSS Sentinel.
20. [MSE — Framework support](https://www.alibabacloud.com/help/en/mse/product-overview/frameworks-supported-by-microservices-governance) — version/capability matrix.
21. [SAE — Spring Cloud development](https://www.alibabacloud.com/help/en/sae/spring-cloud-development-overview) — hosting và registry integration.
22. [SAE — Application hosting overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — JAR/image deployment.
23. [ARMS — Provided Services and tracing](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/provision-of-services) — service metrics và traces.
24. [ARMS — Monitor MSE Gateway with OpenTelemetry](https://www.alibabacloud.com/help/en/arms/tracing-analysis/monitor-mse-cloud-native-gateways/) — gateway/trace observability.

**Lưu ý:** Danh sách là đường dẫn để xác minh chủ đề và cấu hình theo ngữ cảnh, không khẳng định mọi trang có code tương thích ngay với ứng dụng của bạn. Đối chiếu release train, engine version, region/edition, security features và SDK trước khi copy ví dụ. Bài đã soạn cho **STEP 4**; kiểm thử runtime/Content QA sâu là công đoạn riêng.

### 38.2. Tự kiểm tra kiến thức

1. Vì sao SCA không phải một dịch vụ managed Alibaba Cloud?
2. Khi nào nên dùng Nacos thay Kubernetes Service?
3. Spring Boot/Spring Cloud/SCA version matrix ảnh hưởng thế nào tới startup?
4. Vì sao một tutorial MSE 2026 vẫn có thể dùng Boot 2.1 nhưng dự án mới không nên lấy nguyên BOM?
5. Nacos Config Data ID/Group/Namespace có phạm vi gì?
6. Khác biệt giữa required nacos import và optional:nacos là gì?
7. Vì sao Nacos liveness health có thể gây cascade restart trên ACK?
8. Sentinel có tự áp rate limit khi chỉ thêm annotation không?
9. MSE Governance khác Sentinel mã nguồn mở như thế nào?
10. Vì sao RocketMQ message đã ACK publish vẫn có thể bị consumer nhận lại?
11. Khi nào Seata AT không phù hợp so với saga/outbox?
12. Tại sao @Scheduled có thể chạy nhiều lần khi scale Pods?
13. MSE Gateway, Spring Cloud Gateway và ACK Ingress khác nhau ở lớp nào?
14. Những tín hiệu nào giúp xác định p99 tăng do Nacos, Feign, RDS hay gateway?
15. Những khoản chi phí nào ngoài Maven dependencies cần tính cho nền tảng SCA?

### 38.3. Kết luận

**Spring Cloud Alibaba giữ vai trò cầu nối giữa mô hình lập trình Spring Cloud và các giải pháp phân tán thuộc hệ Alibaba**, chứ không thay thế Spring Boot, Kubernetes hay dịch vụ cloud. **Nacos** giúp discovery và externalized config; **Sentinel/MSE Governance** tăng khả năng bảo vệ và điều phối traffic; **RocketMQ** giảm coupling qua sự kiện; **Seata** hỗ trợ một số transaction flows; **SchedulerX** giải quyết lịch chạy phân tán. Trên Alibaba Cloud, các thành phần được đặt trong kiến trúc có **MSE, ACK/SAE/ECS, RDS/PolarDB, Tair/OSS, ARMS/SLS và các lớp RAM/VPC/KMS**.

Giá trị của SCA đến từ **lựa chọn đúng thành phần cho đúng bài toán**, dùng **BOM tương thích**, tách **application integration** khỏi **managed operations**, và không quên **timeouts, idempotency, data consistency, security, observability và chi phí**. Với ứng dụng nhỏ, một modular monolith có thể tốt hơn; với microservices thực sự cần scale/ownership độc lập, SCA cùng các dịch vụ Alibaba Cloud phù hợp có thể giảm boilerplate và gánh nặng vận hành khi được triển khai, kiểm thử và giám sát đúng cách.
