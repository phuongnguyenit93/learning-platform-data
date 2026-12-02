# Microservices Engine và lựa chọn dịch vụ quản lý microservices trên Alibaba Cloud

> **Chương:** Microservices với Spring Cloud Alibaba  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Tìm hiểu cách xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud: tài khoản, RAM, VPC, ECS/ACK/SAE, RDS, Redis/Tair, OSS, dịch vụ messaging và quan sát. Bài này tập trung vào **Alibaba Cloud Microservices Engine (MSE)**, các năng lực **đăng ký/khám phá dịch vụ, cấu hình tập trung, quản trị lưu lượng và cổng API**, và cách **lựa chọn dịch vụ quản lý microservices** theo kiến trúc, đội ngũ, tính sẵn sàng, bảo mật và chi phí.

## 1. Tình huống: microservices đã chạy nhưng vẫn khó quản lý

Một nhóm phát triển có bốn ứng dụng Spring Boot:

- `order-service`: nhận đơn hàng, ghi dữ liệu tại ApsaraDB RDS.
- `inventory-service`: kiểm tra, giữ và giải phóng tồn kho.
- `payment-service`: xử lý trạng thái thanh toán và reconciliation.
- `notification-service`: gửi thông báo sau các sự kiện nghiệp vụ.

Các ứng dụng chạy trên ECS hoặc ACK. Trước đây, `order-service` gọi `inventory-service` bằng URL gắn cứng:

```java
// Anti-pattern: endpoint thủ công, không biết scale/failover.
String url = "http://10.0.1.25:8080/api/inventory/reserve";
```

Khi `inventory-service` scale lên nhiều replicas, đổi IP, nâng phiên bản hoặc triển khai sang Zone khác, caller bắt đầu gặp lỗi. Nhóm đặt một instance Nacos trên ECS để đăng ký dịch vụ, nhưng lại phải tự lo backup, nâng cấp, authentication, cluster quorum, TLS, giám sát và capacity. Khi traffic tăng đột biến, họ cần rate limiting và canary release; tự thêm nhiều thư viện làm tăng gánh nặng vận hành.

**Bài toán không chỉ là “cài Nacos ở đâu”.** Cần quyết định phần nào được quản lý bởi nền tảng cloud, phần nào vẫn thuộc ứng dụng, và khi nào nên dùng MSE, SAE, EDAS, ACK, API Gateway hay service mesh.

### 1.1. Các câu hỏi kiến trúc

1. Service instances đăng ký và được discover ở đâu?
2. Cấu hình môi trường và cờ rollout được quản lý như thế nào?
3. Giao tiếp giữa các dịch vụ có timeout, retry, rate limit và circuit breaker không?
4. Làm sao triển khai canary theo header/tenant/phiên bản mà không fork mọi ứng dụng?
5. Ai quản lý ingress, xác thực và định tuyến API từ Internet?
6. Khi control plane Nacos/MSE lỗi, data plane còn xử lý được không?
7. Spring Cloud Alibaba, Spring Cloud, Dubbo và Kubernetes Service có chồng chéo trách nhiệm không?
8. Nên chọn MSE với ECS, ACK, SAE hay EDAS?
9. Hệ thống dùng Kafka/RocketMQ, RDS và OSS thì MSE nằm ở đâu trong đường xử lý?
10. Có đủ quan sát, quyền tối thiểu, DR và ngân sách cho production không?

## 2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **Alibaba Cloud Microservices Engine (MSE)** với framework **Spring Cloud Alibaba (SCA)**.
2. Nhận biết ba nhóm năng lực quan trọng của MSE: **registry/configuration**, **microservices governance** và **cloud-native gateway**, kiểm tra đúng product/edition/Region.
3. Giải thích Nacos registry/config center, namespace, group, service, instance, Data ID, health và cấu hình động.
4. Thiết kế service-to-service discovery từ Spring Boot và so sánh với Kubernetes-native DNS/Service.
5. Đánh giá cách áp dụng traffic governance: canary, gray routing, rate limiting, retry, timeout, fallback, circuit breaking và outlier handling.
6. Phân tích ranh giới gateway, load balancer, WAF, authentication và internal service governance.
7. So sánh MSE, SAE, EDAS, ACK, ECS tự quản lý, API Gateway và service mesh mà không đánh đồng chúng.
8. Xây tiêu chí chọn mô hình triển khai theo team maturity, workload, SLA, độ linh hoạt, chi phí và lock-in.
9. Đề xuất kiến trúc cho Spring Boot + RDS/OSS/Message Queue có bảo mật RAM/VPC và observability.
10. Thực hiện migration từ Nacos tự quản lý hoặc service discovery cũ sang managed MSE an toàn.
11. Định nghĩa SLO, runbook và failure tests, tránh xem managed service là không cần vận hành.
12. Hoàn thành bài lab discovery, config, gateway, governance, failure và FinOps.

**Phạm vi phiên bản:** MSE, SAE, EDAS và Spring Cloud Alibaba thay đổi theo Region, edition, engine version và vòng đời sản phẩm. Tên chức năng, giao diện Console, khả năng tương thích SDK và đơn giá phải kiểm chứng từ tài liệu chính thức tại thời điểm triển khai. Những YAML, cấu hình Nacos và ma trận trong bài là **mẫu hướng dẫn hoặc ví dụ cần hiệu chỉnh theo phiên bản**, không được xem là “copy vào production sẽ chạy” nếu chưa xác minh.

## 3. MSE và Spring Cloud Alibaba là hai thứ khác nhau

**Spring Cloud Alibaba** là tập hợp các thư viện/tích hợp để ứng dụng Java làm việc với thành phần của hệ sinh thái Alibaba và các middleware liên quan (chẳng hạn Nacos, Sentinel, RocketMQ và các integration cụ thể theo release train).

**Alibaba Cloud MSE** là **dịch vụ quản lý microservices** của Alibaba Cloud, cung cấp các khả năng managed tương ứng với registry/configuration, gateway và service governance trong những phiên bản/edition hỗ trợ.

| Câu hỏi | Spring Cloud Alibaba | Alibaba Cloud MSE |
| --- | --- | --- |
| Bản chất | Thư viện/framework ở ứng dụng | Managed cloud service |
| Vị trí | Dependency trong Spring Boot | Cloud resource/control plane |
| Service discovery | Client Nacos/khả năng tích hợp | Managed registry nếu được tạo |
| Dynamic config | Nacos Config client/integration | Managed config data/endpoint |
| Rate limiting | Sentinel/library hoặc giải pháp khác | Managed governance/gateway theo edition |
| Gateway | Có thể dùng Spring Cloud Gateway | MSE cloud-native gateway là dịch vụ khác |
| Scaling ứng dụng | Không tự triển khai pods/ECS | MSE không thay nền tảng compute |
| Billing | Chi phí compute/framework vận hành | MSE resource/service usage theo giá áp dụng |
| Ownership | Developer/platform engineering | Chia sẻ trách nhiệm cloud provider + team |

**Không có suy luận “cài spring-cloud-starter-alibaba-nacos-discovery nghĩa là đang dùng MSE”.** Client đó có thể trỏ tới Nacos self-hosted hoặc một endpoint MSE managed, tùy cấu hình.

### 3.1. Tại sao phân biệt quan trọng?

Nếu service discovery client trong Spring Boot kết nối tới Nacos self-hosted chạy trên ECS, nhóm vẫn phải vận hành Nacos cluster. Nếu chuyển endpoint sang managed MSE Nacos, phần quản lý server/availability chuyển sang dịch vụ cloud, nhưng ứng dụng vẫn cần xử lý client retry, stale cache, auth, config rollback và SLO.

## 4. Ba nhóm năng lực chính thường được nhắc đến của MSE

```mermaid
flowchart TD
    Application["Spring Boot / Dubbo services\nECS, ACK, SAE, EDAS"]
    Application --> Registry["MSE Registry & Configuration\nNacos; middleware engines when supported"]
    Application --> Governance["MSE Microservices Governance\ntraffic protection / canary / observability"]
    Clients["Internet / private API clients"] --> Gateway["MSE Cloud-native Gateway\nrouting + auth + traffic controls"]
    Gateway --> Application
    Registry -. "Resolve service instances\nand shared configuration" .-> Application
    Governance -. "Policies and governance agent/client" .-> Application
    Ops["RAM + VPC + CloudMonitor + ARMS + SLS"] -. "Security and telemetry" .-> Gateway
    Ops -. "Security and telemetry" .-> Registry
    Ops -. "Security and telemetry" .-> Governance
```

Một tài khoản không nhất thiết sử dụng cả ba nhóm sản phẩm. **MSE registry**, **MSE gateway** và **MSE governance** có thể có năng lực tính phí, hạn mức và integration methods riêng.

### 4.1. Registry và configuration

Năng lực quản lý Nacos registry/configuration có thể giúp:

- Đăng ký instances theo logical service name.
- Tra cứu endpoints/instances có health status.
- Phân tách namespace/environment.
- Lưu configuration theo Data ID và group.
- Theo dõi/đẩy cập nhật cấu hình cho clients theo semantics của Nacos.
- Hạn chế việc tự quản trị Nacos server trên ECS/ACK.

Khi lựa chọn, phải kiểm tra Nacos major/minor version, protocol, namespace, quota, client SDK, permissions và kết nối VPC.

### 4.2. Microservices governance

Các năng lực có thể gồm:

- Traffic protection/rate limiting.
- Service-to-service visibility và topology theo phiên bản.
- Canary/gray release và traffic tagging.
- Circuit breaking/fault isolation/retry/timeout governance.
- Testing hoặc policy configuration qua console/agent khi được hỗ trợ.

**Không mặc định mỗi tính năng đều áp được cho mọi framework.** Một ứng dụng Spring Cloud, Dubbo, Spring Cloud Gateway và ứng dụng chạy với servlet stack/reactive stack có thể có khả năng instrumentation khác nhau.

### 4.3. Cloud-native gateway

Vai trò ở ranh giới request:

- HTTP/API routing và rewrite khi được hỗ trợ.
- Service discovery integration.
- Authentication/authorization plugin hoặc upstream auth, tùy edition.
- Traffic management, observability, TLS/cert management.
- Public/private ingress architecture theo endpoint/product.

Không mặc định MSE gateway thay toàn bộ **API Gateway**, **WAF**, **ALB/SLB**, hoặc authorization logic trong ứng dụng. Chọn theo lớp trách nhiệm và các features cụ thể.

## 5. MSE nằm ở đâu trong kiến trúc triển khai?

```mermaid
flowchart LR
    User["Users / clients"] --> Edge["DNS / WAF / ALB\nas required"]
    Edge --> GW["MSE cloud-native gateway\nif selected"]
    GW --> Order["order-service\nSpring Boot on ACK/SAE/ECS"]
    Order --> Inv["inventory-service"]
    Order --> Pay["payment-service"]
    Order --> DB[("RDS MySQL")]
    Order --> MQ["RocketMQ / EventBridge\nasync events"]
    Inv --> Cache["Tair / Redis"]
    Order -. "service discovery\nconfiguration" .-> Nacos["MSE managed Nacos"]
    Inv -. "service discovery\nconfiguration" .-> Nacos
    Pay -. "service discovery\nconfiguration" .-> Nacos
    Govern["MSE governance\nif enabled"] -. "traffic policies" .-> Order
    Govern -. "traffic policies" .-> Inv
    Obs["ARMS / CloudMonitor / SLS"] -. "metrics + traces" .-> Order
    Obs -. "metrics + traces" .-> GW
```

Các đường nét đứt biểu diễn **control/configuration interactions**; không mặc định mọi request `order → inventory` đi xuyên MSE registry. Thông thường client dùng service discovery để lấy endpoints/cập nhật và **gửi request trực tiếp** theo networking và load balancing phù hợp.

### 5.1. Tách control plane và data plane

- **Control plane:** đăng ký instance, quản lý config, governance policies, gateway routes.
- **Data plane:** HTTP/gRPC/Dubbo calls, RDS reads/writes và broker messages thực tế.

Nếu Nacos tạm unavailable, một client đã cache instances có thể còn thực hiện một số calls; nhưng **không có guarantee ứng dụng mới khởi động, config mới hoặc discovery updates vẫn hoạt động**. Cache behavior và failure policy phải kiểm chứng theo client/version.

### 5.2. Các thay đổi nào phải đồng bộ?

Không có nghĩa tất cả MSE resources phải cùng release ứng dụng. Tuy vậy những thay đổi có tác động chung cần được phối hợp:

1. Rename service name: caller discovery references phải tương thích.
2. Đổi Nacos namespace: service registration, client ACL và configs đồng bộ.
3. Canary routing: gateway rule, service tags và target versions phải nhất quán.
4. Đổi authentication: clients, RAM roles, secrets/certificates và policies.
5. Chuyển vùng Region/VPC: reachability và data residency.
6. Nâng Nacos major version/client: compatibility, config semantics và rollback.

## 6. Nacos: registry và configuration khác nhau

**Service registry** là nơi biết **những service instances đang tồn tại/khỏe**. **Configuration center** là nơi cung cấp **tham số ứng dụng** theo scope và version.

| Thành phần | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Service name | `inventory-service` | Logical address cho callers |
| Instance | `10.0.2.14:8080` | Endpoint của một replica |
| Metadata | `version=green`, `zone=zone-a` | Hỗ trợ policy/routing nếu client hiểu |
| Health/heartbeat | Healthy/unhealthy theo Nacos mechanism | Không đồng nghĩa end-to-end business-ready |
| Namespace | `staging`, `production` logical scope | Không tự thay RAM/VPC isolation |
| Group | `DEFAULT_GROUP`, `COMMERCE_GROUP` | Phân nhóm service/config theo semantics |
| Config Data ID | `order-service.yaml` | Định danh cấu hình |
| Config content | Connection pool, feature flags | Phải có schema/validation/secret policy |
| Config history | Version/diff/rollback theo khả năng sản phẩm | Không tự là đầy đủ audit nghiệp vụ |

**Namespace dùng cho registry và config** có thể có semantics riêng, và group/Data ID phải theo tài liệu Nacos/MSE version. Không lấy một group label như security boundary.

### 6.1. Registry lifecycle

```mermaid
sequenceDiagram
    participant S as Spring Boot service
    participant N as MSE Nacos
    participant C as Spring Boot caller
    S->>N: Register instance + metadata
    S->>N: Health/heartbeat update
    C->>N: Discover service inventory-service
    N-->>C: Current instance list
    C->>S: HTTP request to selected instance
    Note over C,S: Call path may not pass through Nacos
    S->>N: Deregister on graceful shutdown
```

Heartbeat, ephemeral/persistent instance semantics, server push/poll và endpoint selection khác theo Nacos version/SDK. Không suy rằng service được đăng ký = application **readiness** đã đạt.

### 6.2. Spring Boot instance cần khai báo gì?

- `spring.application.name` ổn định.
- Registry endpoint/namespace/group đúng môi trường.
- Client auth/credential theo cách MSE engine hỗ trợ.
- IP/port/metadata nhất quán với network.
- Health readiness và graceful shutdown.
- Service discovery cache/TTL và retry policy.
- Không đăng ký internal admin endpoints vào public discovery.
- ACL không cho app thường sửa config của toàn tổ chức.

## 7. Managed Nacos so với self-hosted Nacos

| Tiêu chí | MSE managed Nacos | Nacos tự host trên ECS/ACK |
| --- | --- | --- |
| Quản trị control plane | Cloud provider quản lý theo gói dịch vụ | Platform team quản lý hoàn toàn |
| Provisioning | Tạo managed instance/engine | Tự triển khai compute, database backend, persistence |
| HA và upgrades | Theo SLA/edition/provider maintenance | Team tự thiết kế cluster/quorum/rolling upgrade |
| Patching | Theo dịch vụ | Team theo dõi CVE và nâng cấp |
| Backup/restore | Khả năng và retention theo product | Tự tạo snapshot/runbook |
| Network integration | VPC/endpoint theo product | Tự thiết kế ingress/SG/DNS/TLS |
| Compatibility | Phải theo engine/SDK được hỗ trợ | Có thể chọn version theo khả năng tự quản |
| Observability | Provider metrics + application metrics | Tự triển khai monitoring |
| Cost | Managed instance/usage + network/observability | ECS/ACK/RDS/disk/ops/on-call |
| Customization | Hạn chế theo product | Linh hoạt hơn nhưng tăng rủi ro |
| Lock-in | Endpoint/controls của cloud | Workload portability cao hơn nếu tiêu chuẩn hóa |

**Managed không đồng nghĩa “không thể lỗi”.** Vẫn có thể gặp outage ở endpoint, credential hết hạn, tenant quota, config sai, network partition hoặc client version không tương thích.

### 7.1. Khi nào managed hợp lý?

- Team không muốn tự vận hành Nacos quorum/backup.
- Có hàng chục/ hàng trăm services cần config/discovery với SLO rõ.
- Có nhiều environments/owners cần governance.
- Nhu cầu cao về managed HA, monitoring và operational support.
- Chi phí kỹ sư/on-call lớn hơn phần chênh lệch phí dịch vụ.

### 7.2. Khi nào self-hosted có lý?

- Yêu cầu version/plugin đặc biệt mà managed edition chưa hỗ trợ.
- On-prem/hybrid constraints và connectivity cần kiến trúc riêng.
- Team có năng lực vận hành Nacos/Kubernetes và backup đã kiểm chứng.
- Yêu cầu dữ liệu/control plane đặc thù, không phù hợp cloud managed.
- Có thể chấp nhận gánh nặng bảo trì và rủi ro SLO.

**Không chọn self-hosted chỉ vì “ECS đã có sẵn nên miễn phí”.** Phải tính ops, storage, database, upgrades, standby, observability và incident response.

## 8. Kubernetes-native discovery so với Nacos discovery

Trên ACK/Kubernetes, một service có thể được gọi theo DNS:

```text
http://inventory-service.commerce.svc.cluster.local:8080
```

Điều này không nhất thiết cần Nacos. Kubernetes Service + EndpointSlices/CoreDNS cung cấp discovery và virtual IP/endpoint routing trong cluster.

Nacos vẫn hữu ích nếu:

- Có cả ECS, ACK và SAE/hybrid workloads cần logical registry chung.
- Spring Cloud/Dubbo consumers cần metadata/routing semantics theo registry.
- Cần config center hoặc governance integration riêng.
- Nhiều clusters/không gian mạng được kết nối và có trust policy phù hợp.

### 8.1. So sánh

| Tiêu chí | Kubernetes Service/DNS | Nacos service registry |
| --- | --- | --- |
| Scope | Cluster/namespace, cross-cluster cần giải pháp riêng | Theo Nacos namespace/endpoint/network |
| Discovery client | DNS/HTTP client cơ bản | Nacos/SCA client hoặc framework integration |
| Health endpoint | Readiness của pod/endpoint | Instance health theo Nacos mechanism |
| Metadata | Labels/annotations/selectors | Instance metadata/groups/tags |
| Client update | DNS cache/Service routing | Registry client cache/subscriptions |
| Multi-runtime | Tốt cho workloads trong K8s | Hữu ích cho Spring services ngoài K8s |
| Config | ConfigMap/Secret, GitOps | Nacos Config với model Data ID/group |
| Operations | ACK cluster/CoreDNS ownership | MSE Nacos hoặc self-hosted Nacos ownership |

**Không bật đồng thời hai discovery mechanisms cho cùng service rồi mặc định routing nhất quán.** Xác định authoritative service identity và đường resolution; tránh target bị double-register hoặc caller chọn endpoint khác nhau ngoài ý muốn.

### 8.2. Chọn theo network boundary

Một ECS ở VPC khác không thể truy cập `*.svc.cluster.local` chỉ vì đã nhận tên DNS. Một instance Nacos cũng không giải quyết network reachability: caller vẫn cần route, firewall/security group, endpoint và TLS phù hợp để gọi IP/port trả về.

## 9. Configuration center: tổ chức Data ID, group, namespace

Ví dụ mô hình quản trị:

```text
Namespace: production-commerce
  Group: COMMERCE_GROUP
    Data ID: order-service.yaml
    Data ID: inventory-service.yaml
    Data ID: payment-service.yaml

Namespace: staging-commerce
  Group: COMMERCE_GROUP
    Data ID: order-service.yaml
    Data ID: inventory-service.yaml
```

Đây là naming convention nội bộ. Nacos namespace thường dùng một **namespace ID** thực trong client config; tên hiển thị không nhất thiết là giá trị tham số `namespace`. Không copy tên hiển thị vào client config nếu MSE yêu cầu ID.

### 9.1. Nguyên tắc phân tách

1. Production/staging/dev tách theo namespace và tốt hơn có thêm identity/network/account isolation khi cần.
2. Nhóm Data ID theo ứng dụng, không đặt mọi secrets trong một file chung.
3. Định nghĩa owner, review, audit và rollback policy.
4. Luôn validate cấu hình trước publish; cấu hình sai có thể ảnh hưởng đồng loạt.
5. Không đưa database passwords, AccessKeys hay signing keys vào file Nacos plain text nếu không có cơ chế secrets phù hợp.
6. Không đổi key config cũ mà chưa kiểm tra clients phiên bản cũ.
7. Dùng management process để ngăn developer dev sửa trực tiếp production values.

### 9.2. Dynamic refresh không tự an toàn

Một số property có thể được refresh khi runtime theo cơ chế SCA/Spring Cloud và annotations/binder được hỗ trợ; một số khác chỉ có hiệu lực khi startup hoặc restart. **Connection pool settings, datasource URL, credentials, thread pool sizes và business flags** không nên được xem là “thay ngay không có rủi ro” nếu chưa test lifecycle/atomicity.

Thiết kế flags theo mô hình:

```text
Config change requested
  → Review diff and compatibility
  → Validate ranges/schema
  → Publish to staging
  → Canary limited instances / tenants
  → Observe business metrics
  → Roll out production
  → Keep rollback value + audit
```

## 10. Ví dụ cấu hình Spring Cloud Alibaba Nacos

**Ràng buộc:** chính xác syntax property, `spring.config.import`, `bootstrap.yml` hay cơ chế bootstrap, cách xác thực và optional import phụ thuộc Spring Boot/Spring Cloud/SCA/Nacos version. Chỉ dùng sau khi pin **compatible release train** và xác minh docs chính thức.

### 10.1. Mẫu cấu hình khái niệm

```yaml
# MẪU THAM KHẢO: cần kiểm tra property keys với SCA release train thực.
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: "${NACOS_ENDPOINT}"
        namespace: "${NACOS_NAMESPACE_ID}"
        group: "COMMERCE_GROUP"
      config:
        server-addr: "${NACOS_ENDPOINT}"
        namespace: "${NACOS_NAMESPACE_ID}"
        group: "COMMERCE_GROUP"
        file-extension: yaml

# Cơ chế import Nacos Config hiện đại có thể cần spring.config.import
# với cú pháp nacos:... hoặc bootstrap, tùy SCA/Spring Boot version.
```

Các giá trị `NACOS_ENDPOINT` và `NACOS_NAMESPACE_ID` là runtime environment variables. Không hardcode endpoint dev vào production artifact. Với credential, sử dụng chính sách credential/Security được product và client hỗ trợ; không invent `username/password` cố định để bypass permissions.

### 10.2. Cấu hình datasource có tính nhạy cảm

Không lưu trong Nacos plain text:

```yaml
# CHỈ MINH HỌA: không chứa credentials thực.
database:
  jdbc-url: "jdbc:mysql://<private-rds-endpoint>:3306/commerce"
  pool-size: 20
security:
  secret-reference: "<secret-manager-reference>"
```

`secret-reference` là một concept cho secrets retrieval; không mặc định Spring Boot/Nacos tự resolve chuỗi trên. App cần integration được kiểm thử với Secret Manager/KMS/RAM role hoặc môi trường runtime quản lý secrets.

### 10.3. Nacos client kết nối thất bại lúc startup

Quyết định theo loại service:

- Service cần config/registry để chạy đúng: fail fast có điều kiện và retry có backoff.
- Service có last-known-safe config cache: có thể khởi động ở chế độ degraded nếu contract cho phép.
- Service không thể có secret mới: không bypass security bằng config mặc định kém an toàn.
- Instance đã chạy: xác định behavior khi control plane mất kết nối, stale cache và refresh chậm.

Không dùng `optional` cho production config import chỉ để che mọi lỗi mà không có policy rõ. Phải test failover/bootstrap outage.

## 11. Spring Cloud Alibaba dependencies và release train

Một sai lầm phổ biến là ghép tùy ý:

```text
Spring Boot version A
Spring Cloud version B
Spring Cloud Alibaba version C
Nacos Client version D
MSE Nacos Server version E
Java runtime version F
```

Nếu không nằm trong ma trận tương thích, có thể gặp classloading error, API mismatch, config import không hoạt động, HTTP client behavior khác hoặc startup fail.

### 11.1. Tổ chức Maven BOM

```xml
<!-- MÔ HÌNH POM: thay placeholders bằng các version tương thích
     đã xác minh từ compatibility matrix chính thức. -->
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>${spring-cloud.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-alibaba-dependencies</artifactId>
      <version>${spring-cloud-alibaba.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Trong Maven POM, `${spring-cloud.version}` là property reference khi project thực sự định nghĩa property. Ví dụ trên cố ý không đoán version số vì hỗ trợ Spring Boot 2.x/3.x, JDK, Nacos 2.x/3.x và integration options thay đổi theo release.

### 11.2. Một số starters phổ biến

```xml
<!-- Tên artifact thường gặp; kiểm tra BOM/compatibility của SCA version. -->
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
</dependency>

<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
</dependency>
```

Các starters có thể có client dependencies transitively; **không ép nâng một thư viện Nacos client hoặc Netty/HTTP stack** để “fix CVE” mà bỏ qua compatibility matrix và tests.

### 11.3. Spring Cloud Alibaba không phải một bản Spring Boot fork

Không cần biến Spring Boot app thành ứng dụng đặc biệt theo cách không thể đổi cloud. Giữ domain/business logic độc lập; đưa discovery, config, traffic SDK và cloud credentials vào adapter/infrastructure layer khi thực tế cho phép.

## 12. Service-to-service gọi theo logical name

Ví dụ Spring Cloud OpenFeign **khi release train hỗ trợ**:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(name = "inventory-service")
public interface InventoryClient {
    @GetMapping("/internal/inventory/{sku}")
    InventorySnapshot getInventory(@PathVariable("sku") String sku);
}
```

Đoạn mã giả định có `InventorySnapshot` DTO và `@EnableFeignClients` hoặc auto-configuration phù hợp với Spring Cloud version. Caller cần Spring Cloud LoadBalancer/registry integration thích hợp; **chỉ có Feign client không đảm bảo resolve được service name** nếu Nacos discovery chưa cấu hình đúng.

### 12.1. Flow request

```mermaid
sequenceDiagram
    participant O as order-service
    participant N as MSE Nacos registry
    participant LB as Discovery + client load balancer
    participant I as inventory-service
    O->>LB: Resolve inventory-service
    LB->>N: Get subscribed/current instances
    N-->>LB: Instance list + metadata
    LB-->>O: Select an instance
    O->>I: GET /internal/inventory/{sku}
    I-->>O: InventorySnapshot
```

Request HTTP **thường đi trực tiếp từ order đến inventory** sau khi resolution; không mặc định Nacos registry là proxy cho data traffic.

### 12.2. Timeout, retry, circuit breaker

Ngay cả khi registry/health tốt:

- Network có thể timeout sau khi call tới instance.
- Instance có thể đang draining hoặc vừa fail.
- DB của inventory có thể quá tải.
- Consumer có thể retry một `POST ReserveInventory` không idempotent.

Thiết kế HTTP client timeout và resilience. **Không retry non-idempotent operations** chỉ vì gặp timeout mà không có business idempotency key.

## 13. Service identity, labels và version routing

Một service name ổn định có thể có nhiều phiên bản:

```text
inventory-service
  instance A: version=stable, zone=zone-a
  instance B: version=stable, zone=zone-b
  instance C: version=canary, zone=zone-a
```

Trong Nacos, instance metadata hoặc governance tags có thể được dùng theo framework/plugin được hỗ trợ. **Không tự tin rằng gắn metadata `version=canary` sẽ khiến mọi caller route đúng**; cần MSE governance, client load balancer hoặc gateway policy tương thích để sử dụng metadata đó.

### 13.1. Canary không làm sai hợp đồng dữ liệu

- Stable và canary phải hiểu chung event/DB schema trong overlap window.
- Không đổi RDS column theo cách cắt đứt stable code.
- Canary traffic theo user/header phải được authorize, tránh client tùy chọn header để vượt rate limit.
- Session affinity/correlation ID cần được thiết kế để một workflow không đổi version bất ngờ khi business state chưa tương thích.
- Metrics phải tách stable/canary theo low-cardinality tags.

## 14. MSE microservices governance: chọn theo yêu cầu chứ không theo tên gọi

Các khả năng thường được thảo luận:

| Nhu cầu | Cơ chế governance | Cần kiểm chứng |
| --- | --- | --- |
| Giảm overload | Rate limiting/traffic protection | Theo app/version/entrypoint nào |
| Tránh cascade | Circuit breaking/degradation | Tích hợp Spring Cloud/Dubbo client |
| Canary | Tag-based routing/gray traffic | Consumer/client compatibility |
| Fault isolation | Bulkhead/concurrency limits | Có được instrument ở entrypoint không |
| Timeout/retry | RPC governance | Bảo vệ idempotency và request deadlines |
| Observability | Topology, QPS, latency, errors | Có agent, metrics và dashboards phù hợp |
| Thử fault | Fault injection/traffic testing nếu supported | Không thực hiện trên production ngoài change plan |
| Nhiều app/runtime | Governance với các workloads được hỗ trợ | Java runtime/framework instrumentation matrix |

**Ranh giới:** MSE governance khác dịch vụ **Sentinel library** tự thêm vào ứng dụng; ngay cả khi có khả năng tương đương, cách triển khai, rule ownership, semantics, limits và charge có thể khác.

### 14.1. Agent-based governance

Một số tích hợp MSE có thể sử dụng agent hoặc cơ chế khác để đưa traffic governance vào ứng dụng. Cần:

1. Kiểm tra hỗ trợ Java/JDK, Spring Boot/Spring Cloud/Dubbo versions.
2. Xác định injector/agent có thay startup flags/container image không.
3. Đánh giá CPU/memory, startup time, bytecode instrumentation overhead.
4. Không cài hai agents cùng intercept một HTTP/RPC path mà không test.
5. Roll out agent ở staging, một subset instance, rồi production.
6. Có rollback agent mà không cần rollback toàn bộ app khi có lỗi.
7. Tách quyền policy operator khỏi runtime identity.

**Không mặc định bật một checkbox MSE là mọi ECS/ACK/SAE service đều được governance**.

## 15. Rate limiting và circuit breaking

Một hệ thống nhận 2.000 requests/s nhưng RDS chỉ chịu ổn định 800 writes/s. Scale thêm pods không giải quyết DB bottleneck.

### 15.1. Rate limiting

```text
Incoming QPS ──> Rate limit check
                   | allowed
                   v
                 Service ──> RDS
                   |
                   + rejected → 429 / controlled fallback
```

Cần phân biệt:

- Per-IP/per-client limits tại gateway.
- Per-service/per-method concurrency/QPS limits.
- Per-tenant fairness/business quotas.
- Backend protection theo DB capacity.
- Burst và steady-state rate, token-bucket/window semantics.

Một quy tắc `800 QPS` có ý nghĩa khác `800 concurrent requests`. Không copy cấu hình từ MSE governance sang MSE gateway nếu metric/semantics khác.

### 15.2. Circuit breaker

Khi một dependency có lỗi/latency cao:

- **Closed:** cho phép requests.
- **Open:** từ chối nhanh trong window.
- **Half-open:** kiểm thử một phần requests để hồi phục.

```mermaid
flowchart LR
    Closed["CLOSED\nnormal calls"] -->|failure threshold| Open["OPEN\nfail fast"]
    Open -->|cooldown| Half["HALF-OPEN\nlimited probes"]
    Half -->|healthy| Closed
    Half -->|unhealthy| Open
```

Trạng thái này là mô hình khái niệm; mỗi thư viện/managed feature có thể có cách tính threshold khác.

### 15.3. Retry storm

Nếu 3 callers đều retry 3 lần qua nhiều layers, một request có thể nhân tải backend đáng kể. Chỉ retry lỗi transient và idempotent; có per-call timeout, total deadline, exponential backoff/jitter, concurrency limits và bounded budget. Từ chối có kiểm soát đôi khi tốt hơn “cố cứu” đến khi cả cluster sập.

## 16. Canary/gray release và traffic tagging

Ví dụ rollout inventory v2:

```mermaid
flowchart TD
    Gateway["MSE Gateway / caller traffic"] --> Tag{"Authorized gray routing policy"}
    Tag -->|90% stable| V1["inventory-service v1"]
    Tag -->|10% canary| V2["inventory-service v2"]
    V1 --> DB[("RDS")]
    V2 --> DB
    Metrics["ARMS / Service Metrics"] -. "Compare p95, 5xx and business KPIs" .-> V1
    Metrics -. "Compare p95, 5xx and business KPIs" .-> V2
```

**Đây là sơ đồ ý tưởng.** Hỗ trợ canary percentages, header/tag rules, tracing và cách ràng buộc client-service phụ thuộc MSE gateway/governance edition và integration. Không khẳng định một route policy tự lan theo toàn bộ call chain nếu tracing/tag propagation chưa được cấu hình.

### 16.1. Quy trình canary an toàn

1. Deploy v2 và health/readiness pass.
2. Kiểm chứng database/event compatibility trong thời gian overlap.
3. Chọn cohort/tags không cho client tự giả mạo quyền.
4. Mở traffic nhỏ, theo dõi p95, 5xx, timeout, CPU/heap, DB errors và business result.
5. So với v1 bằng dữ liệu phù hợp, không chỉ số QPS.
6. Tăng tỷ lệ khi SLO và rollback gates đạt.
7. Khi lỗi, route traffic về v1, giữ bản v2 cho diagnostics nếu an toàn.
8. Dừng v1 khi tất cả consumers/clients tương thích.

### 16.2. Traffic chain có thể lệch phiên bản

Nếu request vào `order v2` nhưng caller metadata tới `inventory v1`, workflow có thể dùng hai assumptions khác. Khi cần full-link gray routing, phải verify propagation của tag qua HTTP/RPC, async events và target instances. **Không suy rằng HTTP header tự xuất hiện sau Kafka/RocketMQ event**.

## 17. MSE Cloud-native Gateway: vai trò ở edge

Cổng API được quản lý có thể phù hợp khi:

- Nhiều Spring/Dubbo services cần entry routing tập trung.
- Cần traffic governance ở ingress, canary, rate limit, authentication hoặc observability theo features thật.
- Muốn giảm việc tự vận hành một số Spring Cloud Gateway/Ingress controllers.
- Có nhu cầu service discovery integration với Nacos/K8s backend.

Tuy nhiên gateway vẫn cần **high availability, TLS cert lifecycle, endpoint routing, security, logging, quota và DR plan**.

### 17.1. Lưu lượng từ Internet

```mermaid
flowchart LR
    Internet["Internet client"] --> DNS["DNS"]
    DNS --> WAF["WAF when required"]
    WAF --> GW["MSE cloud-native gateway"]
    GW --> Order["Spring Boot order-service"]
    Order --> RDS[("RDS private")]
    Order -. "Discovery" .-> Nacos["MSE Nacos"]
```

Cần kiểm tra network path: WAF/ALB/SLB có thể là lớp phía trước gateway tùy thiết kế endpoint và product. Không mặc định mọi sơ đồ `WAF → MSE Gateway` là một cấu hình tích hợp supported trực tiếp.

### 17.2. Gateway policy ≠ application authorization

- Gateway có thể xác thực JWT/API key/signature theo feature.
- Service vẫn phải kiểm tra **tenant/user authorization** cho order, inventory, payment.
- Dữ liệu BOLA/IDOR không được giải quyết chỉ bằng token có chữ ký.
- Internal RPC nên có authentication/authorization riêng theo security model; không mở mọi endpoint vì “đã nằm trong VPC”.
- Rate limiting ở gateway không thay bảo vệ DB hoặc queue worker concurrency.

### 17.3. Gateway có thể trở thành điểm nghẽn

Quan sát TLS termination CPU, connection counts, p95 latency, upstream timeout, HTTP 429/5xx, cert expiry và autoscaling limits. Managed gateway không có nghĩa latency = 0 và cũng không thay multi-Zone DR.

## 18. MSE gateway, API Gateway, ALB và Ingress

| Giải pháp | Điểm mạnh tương đối | Không nên suy |
| --- | --- | --- |
| MSE Cloud-native Gateway | Routing gắn microservices, governance khi supported | Tất cả tính năng product/API management đều giống API Gateway |
| Alibaba Cloud API Gateway | Publish/manage APIs, authentication/quotas theo sản phẩm | Tự hiểu mọi metadata của Nacos registry |
| ALB/SLB | L4/L7 load balancing, network ingress | Tự là nơi quản lý business API contracts |
| ACK Ingress/Gateway API | K8s-native routes và controllers | Không cần vận hành controller/cluster |
| Spring Cloud Gateway self-hosted | Linh hoạt code/plugin trong Spring stack | Không cần capacity/patching/HA |
| WAF | Bảo vệ các lớp web threats | Thay app authorization/zero-trust |
| Service mesh/ASM | Traffic policy/mTLS/telemetry trong service mesh | Luôn rẻ, nhẹ hoặc thay mọi gateway |

**Không chọn theo từ “gateway” chung.** Lập feature matrix cụ thể: auth, rate limit, API management, traffic canary, service discovery, mTLS, north–south vs east–west, operational ownership và bill.

### 18.1. Ví dụ phân tầng phù hợp

```text
Public DNS + WAF
    |
API Gateway / MSE Gateway / ALB (select supported design)
    |
Spring Boot application in ACK/SAE
    |
MSE Nacos discovery + MSE governance
    |
RDS / Tair / Message Queue
```

Đôi khi chỉ cần một lớp gateway; chồng ba gateways không có yêu cầu có thể tăng latency, lỗi config và phí.

## 19. SAE, EDAS, ACK và ECS: câu hỏi về compute/platform

**MSE không phải nơi container/pod Spring Boot tự chạy**. Chọn nền tảng chạy app riêng.

| Lựa chọn | Vai trò | Hợp với | Điều team còn quản lý |
| --- | --- | --- | --- |
| **ECS** | Virtual machines | Workloads đặc biệt, lift-and-shift | OS, patch, process, deployment, scaling |
| **ACK** | Managed Kubernetes | Container platform, GitOps, heterogeneous workloads | Cluster policies, pods, services, node pools hoặc serverless profiles |
| **SAE** | Serverless Application Engine | Spring Boot/microservices cần PaaS giảm vận hành hạ tầng | App releases, config, quotas, integration, SLO |
| **EDAS** | Enterprise Distributed Application Service | App management/microservices deployment với workflow/features được hỗ trợ | App config, governance/observability, dependency integration |
| **MSE** | Managed registry/config, gateway, service governance | Middleware/traffic plane | Application compute và business logic vẫn ở nơi khác |

Đừng nói “dùng SAE thì không cần MSE” hoặc “dùng EDAS thì bắt buộc dùng MSE” nếu chưa đối chiếu tính năng tích hợp, edition và requirement. **SAE/EDAS/MSE có thể bổ trợ hoặc chồng lặp tính năng**, cần xác định rõ một nơi sở hữu registry/config/governance.

### 19.1. Ứng dụng trên ECS

Nếu đang deploy JAR lên ECS bằng systemd:

- Có thể dùng MSE managed Nacos để khỏi host registry.
- Application vẫn phải tự health check, gracefully shutdown, log, HA/auto scaling.
- Service registration endpoint phải là private IP/port reachable từ callers.
- Security groups, RAM roles và config injection do platform quản lý.
- Nếu cần gateway, có thể chọn MSE gateway/ALB/API Gateway tùy ingress policy.

### 19.2. Ứng dụng trên ACK

ACK hỗ trợ Kubernetes DNS/Service và cluster-native tooling. Chỉ thêm Nacos nếu có yêu cầu về cross-runtime discovery, Spring/Dubbo metadata hoặc centralized config. Đánh giá agent injection theo lifecycle pod, Java startup và memory budget. Nếu dùng service mesh, tránh cấu hình chồng chéo traffic retries/mTLS/telemetry.

### 19.3. Ứng dụng trên SAE

SAE có thể giảm công việc deploy/autoscale cho Spring Boot/Java workloads. Khi dùng MSE, cần kiểm tra các tích hợp thực mà SAE edition cho phép (registration, config, governance, gateway). Không mặc định mọi version của SAE đăng ký Nacos tự động hoặc cho phép cùng agent configurations.

### 19.4. Ứng dụng trên EDAS

EDAS là giải pháp quản lý và triển khai ứng dụng distributed, có các tính năng tương tác với Spring Cloud/Dubbo. Trước khi kết hợp EDAS với MSE, xác định:

- Control plane nào sở hữu registry/config?
- Có governance rule hoặc agent trùng nhau không?
- Billing có chồng lặp không?
- Khi rollout app, version/route policy nằm ở EDAS, MSE hay gateway?
- Trace/metrics agent nào là primary?

Không dùng đồng thời hai console để cấu hình một policy mà không có ownership rule rõ ràng.

## 20. Service mesh/ASM so với MSE governance

**Alibaba Cloud Service Mesh (ASM)**, nếu tổ chức lựa chọn, thường theo mô hình service mesh dựa Envoy/Istio với cách triển khai phù hợp. MSE governance có thể cung cấp traffic protection/routing phù hợp ứng dụng Java và cloud managed ecosystem.

| Câu hỏi | MSE governance | Service mesh / ASM |
| --- | --- | --- |
| Tích hợp | Framework/application/agent theo support matrix | Sidecar/ambient/data-plane model tùy mesh |
| Traffic policies | Theo features/version của MSE | Mesh routing, retries, timeouts, policy |
| mTLS | Kiểm tra cơ chế MSE/security integration | Mesh mTLS có thể hỗ trợ khi cấu hình đúng |
| Language diversity | Kiểm tra hỗ trợ runtime/framework | Có thể phù hợp polyglot workloads |
| Runtime overhead | Agent/instrumentation + managed plane | Proxy/data-plane overhead + control plane |
| Operations | MSE rules, client/agent lifecycle | Mesh policies, certificates, proxy versions |
| Lock-in | Alibaba-specific governance plane | Standards/framework có mức portability riêng |

**Không đặt cùng một retry policy** ở MSE agent, mesh sidecar, API Gateway và HTTP client mà không tính retry budget; điều này có thể nhân tải hoặc tạo retry loop.

### 20.1. Khi nào xem xét mesh?

- Có nhiều ngôn ngữ/framework, cần mTLS/policy nhất quán.
- Đội platform có kinh nghiệm Kubernetes/mesh/Envoy.
- Cần policy east–west không muốn sửa client code ở từng ngôn ngữ.
- Chấp nhận overhead và quan sát được proxy/control plane.

Nếu chỉ có 5 Spring Boot apps với Nacos và một gateway, mesh có thể là phức tạp dư thừa.

## 21. Tiêu chí lựa chọn dịch vụ quản lý microservices

Dùng một ma trận có trọng số, không chọn theo quảng cáo “all-in-one”.

| Tiêu chí | Câu hỏi và cách đo |
| --- | --- |
| Functionality | Cần discovery, config, ingress, canary, traffic shaping hay tracing? |
| Compatibility | Spring Boot/Cloud/SCA/Nacos/Dubbo/JDK versions được hỗ trợ? |
| Deployment | ECS, ACK, SAE, EDAS, hybrid/on-prem thế nào? |
| Availability | SLO/RTO/RPO, Zone/Region, SLA managed service và failure behavior? |
| Security | VPC, private endpoint, RAM, client auth, TLS/mTLS, secret handling? |
| Scalability | Max service instances, QPS, config size, gateway RPS/concurrency? |
| Operability | Metrics, logs, change audit, canary config, rollback, on-call? |
| Portability | MSE-specific APIs và policy có thể thay bằng chuẩn? |
| Cost | Managed charges + compute + traffic + logs + on-call time? |
| Team skills | Team có làm K8s/Nacos/Spring/Envoy hay thích PaaS? |
| Blast radius | Một rule/namespace lỗi ảnh hưởng bao nhiêu services? |
| Data residency | Region/tenants/legal restrictions và cross-region traffic? |

### 21.1. Chọn theo nhu cầu tối thiểu

- Chỉ cần 2 Spring Boot apps trong một ACK namespace, K8s Service và ConfigMap/Secret có thể đủ.
- 30 Spring/Dubbo services chạy lẫn ECS và ACK, cần registry/config chung: managed Nacos đáng xem xét.
- Cần external API routing/canary nhưng không cần custom microservices platform: cân nhắc MSE gateway với compute đã có.
- Spring apps cần PaaS deploy/scale cùng governance: so sánh SAE/EDAS và MSE integrations.
- Dự án nhiều ngôn ngữ yêu cầu mTLS east–west: đánh giá ASM/service mesh.
- Chỉ cần event distribution bất đồng bộ: RocketMQ/EventBridge phù hợp mục đích đó, không phải Nacos.

## 22. Quy trình ra quyết định với kiến trúc mẫu

```mermaid
flowchart TD
    Start["Cần quản lý microservices Alibaba Cloud"] --> K{"Chạy trong ACK, chỉ cần DNS?"}
    K -->|Có| Native["Cân nhắc K8s Service/CoreDNS\n+ ConfigMap/Secret"]
    K -->|Không/hybrid| Reg["Đánh giá MSE Nacos Registry/Config"]
    Native --> G{"Cần gateway / advanced traffic governance?"}
    Reg --> G
    G -->|Không| App["Chọn compute: ACK/SAE/EDAS/ECS\nhoàn thiện observability"]
    G -->|Có| Edge{"Ingress hay east-west?"}
    Edge -->|North-south API| GW["Đánh giá MSE Gateway\nvs API Gateway/ALB/Ingress"]
    Edge -->|East-west / canary| Gov["Đánh giá MSE governance\nvs mesh/client libraries"]
    GW --> App
    Gov --> App
    App --> Verify["Kiểm tra compatibility, security,\nSLO, quotas, TCO, migration"]
```

Đây là cây quyết định **định hướng**, không thay benchmark/SLA, security review và product support matrix. Nếu system rất nhỏ, tránh chọn cả MSE gateway, API Gateway, mesh và custom gateway cùng lúc.

## 23. Ba kiến trúc đề xuất điển hình

### 23.1. Kiến trúc A — microservices thuần Kubernetes

```text
WAF/ALB (nếu cần)
     |
ACK Ingress / Gateway API
     |
ACK Services + Pods
     |
Kubernetes DNS, ConfigMap/Secret, HPA
     |
RDS/Tair/OSS/RocketMQ
```

**Dùng khi:** phần lớn services trong một ACK cluster, không cần Nacos metadata/gateway managed đặc thù; platform team quản lý K8s tốt.

**Đánh đổi:** vẫn vận hành cluster policies, ingress controller, HPA, secret integration, logging/tracing, GitOps và upgrade.

### 23.2. Kiến trúc B — Spring Cloud Alibaba + managed MSE

```text
DNS/WAF/ALB (as needed)
        |
MSE Cloud-native Gateway (optional)
        |
Spring Boot on SAE or ACK/ECS
        |
MSE Nacos Registry/Configuration
        |
MSE Governance (if enabled and compatible)
        |
RDS / Tair / RocketMQ / OSS
```

**Dùng khi:** Spring Boot/SCA là chuẩn tổ chức, cần service discovery/config chung, policy canary/traffic protection và giảm vận hành Nacos.

**Đánh đổi:** phải kiểm soát SDK/JDK/agent version, managed resource billing, IAM/region/network và config blast radius.

### 23.3. Kiến trúc C — đa ngôn ngữ, mesh và gateway

```text
External API Gateway / ALB
           |
ACK namespaces
           |
Service Mesh / ASM policy
           |
Java + Go + Node services
           |
Managed databases, queues, OSS
```

**Dùng khi:** yêu cầu nhất quán mTLS/traffic controls cho nhiều runtime; team có năng lực mesh.

**Đánh đổi:** proxy overhead, policy lifecycle và debugging phức tạp. Không đưa MSE governance vào trùng lớp nếu không có requirement rõ.

## 24. MSE registry: sizing và capacity planning

Các yếu tố cần điều tra trước khi chọn edition/instance:

- Số lượng namespaces/groups/Data IDs.
- Số logical services và registered instances.
- Tần suất pod/instance churn khi autoscaling.
- Số client subscriptions và configuration watchers.
- Số update operations/second, heartbeat/health traffic.
- Config payload size và frequency changes.
- Số VPCs/Regions/connection patterns.
- Availability Zone/HA option và provider SLA.
- Nacos protocol/SDK version và cổng mạng cần mở.
- Auth/TLS/API limits theo managed edition.

### 24.1. Ước lượng đơn giản

Một nền tảng giả có 60 services, trung bình 8 instances, peak 20 instances/service:

```text
Average registered instances ≈ 60 × 8  = 480
Peak registered instances    ≈ 60 × 20 = 1,200
```

Đây mới là count thô; 1.200 instances không có nghĩa chọn một MSE SKU cụ thể. Heartbeat/subscription churn, config watchers, expected QPS/operations và quota của product có thể quan trọng hơn count.

### 24.2. Scaling có thể tạo registration storm

Khi ACK tăng 200 pods trong một phút, nhiều clients có thể đồng thời reconnect/subscribe. Cần pod startup jitter, retries/backoff, autoscaling pacing, connection pooling và Nacos/server capacity. Không cấu hình mọi client retry ngay mỗi 50 ms khi control plane gặp sự cố.

## 25. SLO và failure modes của discovery/config

Các SLI nên đo:

- Thời gian bootstrap service từ process start tới READY.
- Tỷ lệ registry registration thành công.
- Độ trễ cập nhật instance discovery tới clients.
- Service resolution errors/empty instance list.
- Cache staleness/age khi registry unreachable.
- Config fetch/refresh failures và config version drift.
- HTTP/RPC p95/5xx giữa các services.
- Số instances unhealthy nhưng vẫn được callers gửi request.
- Số lần canary routing sai cohort hoặc sai version.

**Một endpoint Nacos khỏe không chứng minh tất cả microservice calls khỏe.** Tương tự, app HTTP 200 trên actuator health không chứng minh dependency RDS hoặc payment gateway hoạt động đúng nghiệp vụ.

### 25.1. Bốn failure cases

| Sự cố | Rủi ro | Cách giảm |
| --- | --- | --- |
| MSE Nacos endpoint unavailable | New instances không register/config fetch | Retry bounded, cache policy, traffic drain, HA |
| Wrong namespace/group | App discover 0 instances hoặc đọc config sai | IaC validation, start-time sanity checks |
| Config push sai | Đồng loạt đổi pool/feature flag gây outage | Approval, canary, rollback version |
| Stale registry cache | Caller gửi vào instance đã shutdown | Readiness, drain, timeout, retry idempotent |
| Client version mismatch | Startup/serialization/protocol errors | Version matrix + integration tests |
| Network partition/VPC route | Register thành công từ một subnet, caller không gọi được | Cross-zone connectivity tests |
| Credential/token expired | Discovery/config bị AccessDenied | Rotation + alert + fail-safe behavior |
| Oversized config/updates | Delay/reconnect churn | Data ID modularization, limits |

### 25.2. Missing config không được tự fail-open

Nếu giá trị `payment.fraud.enabled` không tải được, default `false` có thể phá kiểm soát rủi ro. Chọn fail-closed/fail-fast hoặc last-known-good tùy policy; không tự “mặc định tắt bảo mật để app lên được”.

## 26. Reliability khi rollout Spring Boot với Nacos

Trong một release:

1. Publish compatible configuration trong namespace test.
2. Start canary instances với phiên bản SCA/Nacos client được xác minh.
3. Đợi readiness, health checks và registry visibility.
4. Gửi synthetic requests qua caller/gateway/real network.
5. Verify service identity, metadata và backend correctness.
6. Tăng traffic khi error/latency/business SLI đạt.
7. Graceful drain: remove khỏi LB/registry theo lifecycle, đợi in-flight requests.
8. Stop old instances sau khi đủ capacity mới.
9. Giữ rollback code/config trong compatibility window.

### 26.1. Container startup/readiness

Nếu pod đã mở port nhưng Spring config chưa load xong, readiness probe không nên PASS. Nếu registry chưa usable, app có thể báo readiness false hoặc degraded theo contract. Đừng cấu hình liveness probe kill process vô hạn khi Nacos tạm mất, gây restart storm và registration churn.

### 26.2. Kubernetes scaling và registry data

Mỗi pod có IP/port động; sau scale-in, registry client phải deregister/expire đúng policy. Nếu cache giữ stale endpoints quá lâu, callers cần timeout và retry idempotent; không tăng DNS TTL hoặc client refresh interval vô hạn để tiết kiệm chút traffic mà phá failover.

## 27. Cấu hình động: một thay đổi nhỏ có thể gây outage lớn

Ví dụ đổi:

```yaml
# Mẫu config nghiệp vụ, không phải syntax độc quyền của MSE.
inventory:
  reservation:
    timeout-ms: 1500
    max-concurrent-requests: 200
    retry-limit: 1
```

Nếu cùng lúc `timeout-ms` giảm từ 1500 xuống 100, hàng nghìn valid requests có thể timeout; automatic retries sau đó làm tải RDS tăng. Một thay đổi không cần deploy app vẫn phải được xem là **production change**.

### 27.1. An toàn khi publish configuration

- Typed config validation và range checks.
- Giữ previous known-good version.
- Test ứng dụng có nhận refresh hay cần restart.
- Canary theo namespace/group/instances nếu công cụ hỗ trợ an toàn.
- Alert khi refresh failures hoặc config digest drift.
- Không thay rules cùng lúc với nâng client/DB schema.
- Có audit owner, reason, before/after và rollback command/path.

### 27.2. Không trộn secret và feature flag

Feature flags có thể ở config center; secrets nên qua dedicated secrets management với encrypted storage/rotation/access audit. Hãy kiểm tra khả năng Nacos encrypted configs nếu product hỗ trợ, nhưng không ngầm coi mọi config stored encryption at rest là đủ bảo vệ plaintext khi được clients đọc.
## 28. Networking: VPC, endpoints và east–west traffic

MSE managed registry và gateway không tự bỏ qua các quy tắc mạng của Alibaba Cloud. Các workload trên ECS, ACK, SAE hoặc EDAS phải thực sự kết nối được endpoint tương ứng.

### 28.1. Sơ đồ mạng minh họa

```mermaid
flowchart TD
    Client["Internet clients"] --> WAF["WAF / ALB or approved edge"]
    WAF --> PublicGW["Gateway public/private endpoint\nselected product"]
    subgraph VPC["Alibaba Cloud VPC"]
        PublicGW --> ServiceA["order-service\nprivate subnet / VSwitch"]
        ServiceA --> ServiceB["inventory-service\nprivate subnet / VSwitch"]
        ServiceA --> DB[("RDS private endpoint")]
        ServiceA -. "registry/config" .-> MSE["MSE Nacos private endpoint"]
        ServiceB -. "registry/config" .-> MSE
    end
    Audit["CloudMonitor / SLS / ARMS"] -. "Telemetry" .-> ServiceA
    Audit -. "Telemetry" .-> PublicGW
```

Sơ đồ cho thấy các **ranh giới logic**, không phải cam kết MSE endpoint thuộc cùng subnet/VSwitch hay mọi đường WAF/ALB/gateway được nối trực tiếp như hình. Cần xác minh VPC attachment, resource topology, Region, SLB type và khả năng truy cập từ service deployment thực.

### 28.2. Các lỗi mạng điển hình

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| App không connect Nacos | Sai VPC/endpoint/port/security group | DNS, TCP connectivity, route, ACL |
| App register được nhưng caller timeout | Instance IP không reachable | Source/destination SG, pod networking |
| Chỉ một Zone lỗi | VSwitch, route, AZ-specific dependency | Cross-zone reachability |
| Canary chỉ lỗi từ public traffic | Gateway/WAF/header forwarding | Edge routing policy |
| TLS handshake fail | Certificate/SNI/trust store/version | Chain, expiry, hostname |
| Gateway trả 502/503 | Upstream endpoints/health/timeout | Backend readiness và routing |
| Nacos config fetch timeout | Network hoặc auth/quota | Client logs, server metrics, IAM/Nacos ACL |

**Đừng mở toàn bộ public ingress chỉ để test Nacos connection.** Dùng VPC/private routes, bastion/VPN được phê duyệt, security groups tối thiểu và kiểm tra endpoint version/ports.

### 28.3. Dual stack và địa chỉ thực của instance

Trong ACK, IP pod, Service ClusterIP và node IP là các loại địa chỉ khác nhau. Nếu Nacos client register một địa chỉ mà caller ECS không reach được, discovery trả “healthy” nhưng request fail. Cần hiểu CNI/network design, NAT/proxy, sidecar và giá trị address Nacos client thực đăng ký.

## 29. RAM, Nacos authentication và secrets

Không đồng nhất **RAM resource permission** với **Nacos client-level access**. Chúng có thể là hai lớp khác nhau.

| Lớp | Bảo vệ | Câu hỏi |
| --- | --- | --- |
| Alibaba Cloud RAM | Ai quản lý/đọc tài nguyên MSE qua OpenAPI/Console | Role nào tạo/xóa engine/gateway/rules? |
| Nacos authorization/authentication | Client nào đọc/ghi config và registry | Tài khoản/token/ACL client hỗ trợ theo edition? |
| Network/VPC/SG | Endpoint nào có thể được kết nối | IP/port và network segmentation? |
| Gateway auth | Ai gọi API qua ingress | JWT, keys, signature, OIDC theo feature? |
| Application authorization | Ai có quyền thực thi order/inventory/payment | User/tenant/domain policy? |
| Secret management | Credentials được cấp và luân chuyển thế nào | KMS/Secrets Manager/runtime identity? |
| Audit | Ai sửa config/rules và khi nào | Provider control-plane events, data-plane logs? |

### 29.1. Một policy nên có những giới hạn gì?

- Platform team có quyền tạo/quản lý MSE resources theo account và môi trường.
- Developer staging không có quyền sửa production registry/config.
- Config publisher production chỉ được sửa những Data IDs/ngành được phê duyệt theo cơ chế ACL thực.
- App runtime chỉ có quyền register/subscribe/đọc config cần thiết; tránh quyền quản trị config mọi namespace.
- Gateway operator chỉ sửa rules/targets thuộc gateway được giao.
- Secrets được cấp qua role hoặc credential channel bảo mật, không commit vào Git.
- Audit/log có retention đủ cho incident và được chống sửa/xóa trái phép.

**Không tự suy Nacos namespace luôn là boundary chống đọc trái phép**. Namespace chỉ có ý nghĩa bảo mật khi ACL và identity thực sự enforce đúng.

### 29.2. Credential rotation

Một hệ thống live có thể phải refresh credential hoặc certificate:

1. Phát hành credential/identity mới với quyền tương đương và TTL xác định.
2. Test truy cập endpoint Nacos/gateway trên staging.
3. Cập nhật secrets runtime an toàn, không log plaintext.
4. Canary một nhóm app instances.
5. Kiểm tra registry reconnect/config watch và active requests.
6. Chuyển toàn bộ clients rồi revoke credential cũ.
7. Xác nhận audit và không còn fail auth.

Nếu client không hỗ trợ hot reload credential, cần rolling restart và tránh tạo registration storm.

## 30. Security ở Gateway: xác thực không thay thế ủy quyền

Ví dụ HTTP request:

```text
GET /api/orders/9001001
Authorization: Bearer <redacted-token>
X-Tenant-Id: tenant-a
```

Gateway có thể xác thực token và rate-limit nhưng **order-service phải kiểm tra user có quyền đọc order 9001001**. Header `X-Tenant-Id` do client gửi không phải nguồn xác thực đáng tin cậy nếu chưa bind với authenticated identity.

### 30.1. Checklist bảo vệ API

1. TLS terminates ở nơi được thiết kế và kiểm chứng certificate chain.
2. Authentication token validation: issuer/audience/expiry/signature theo gateway/app capabilities.
3. Authorization per-resource/per-tenant trong service.
4. Public vs private routes tách biệt; internal/admin endpoints không expose.
5. Rate limits có semantics rõ, có chống brute-force nếu cần.
6. Request size/path validation, WAF cho threats theo threat model.
7. Avoid log JWT/PII; log request IDs và error class.
8. Upstream credentials không được forward bừa tới mọi service.
9. Retry POST/PATCH chỉ khi idempotency key/business contract cho phép.
10. Rollout gateway configuration qua review/staging/rollback gates.

## 31. Hệ thống quan sát: MSE, ARMS, CloudMonitor và SLS

Không có một dashboard duy nhất tự hiểu toàn bộ trải nghiệm người dùng. Phối hợp nhiều nguồn:

- **MSE metrics/console**: registry/gateway/governance usage và request metrics được product hỗ trợ.
- **ARMS (Application Real-Time Monitoring Service)**: tracing, application metrics và performance diagnostics khi được instrument.
- **CloudMonitor**: cloud resource metrics/alerts theo khả năng.
- **Simple Log Service (SLS)**: structured logs, analysis và retention.
- **RDS/Tair/RocketMQ metrics**: dependencies có thể là bottleneck.
- **Business dashboards**: order success, inventory correctness, payments, revenue và SLO.

### 31.1. Đường đi cần trace

```mermaid
sequenceDiagram
    participant Client as Client
    participant GW as MSE gateway
    participant O as order-service
    participant N as MSE Nacos
    participant I as inventory-service
    participant DB as RDS
    Client->>GW: POST /orders with trace ID
    GW->>O: Route to service
    O->>N: Resolve inventory instances (cache/subscription)
    O->>I: Reserve inventory
    I->>DB: Transaction
    DB-->>I: COMMIT
    I-->>O: Reservation result
    O-->>GW: Order result
    GW-->>Client: HTTP response
```

Ví dụ request path không nhất thiết query Nacos **trên từng request**; discovery cache/lifecycle được client quản lý. Trace instrumentation có thể không ghi registry lookup như một RPC span nếu thư viện không instrument.

### 31.2. Chỉ số bắt buộc ở data plane

| Chỉ số | Vì sao |
| --- | --- |
| Gateway request rate và target errors | Phân biệt edge lỗi và service lỗi |
| HTTP p50/p95/p99 by route/service | Latency tới caller |
| App 5xx/timeout/connection pool pending | Lỗi ứng dụng hoặc dependency |
| Nacos resolution errors/cache age | Service discovery gặp vấn đề |
| Config revision/refresh outcome | Phát hiện config drift |
| Canary cohort vs stable SLI | Xem rollout có an toàn |
| JVM heap/GC/thread pool | Agent overhead hoặc tải đột biến |
| RDS connection/CPU/IOPS/lock waits | Dependency bottleneck |
| MQ backlog và event age | Hệ thống async đang chậm |
| Successful business transactions | SLO thật không bị metrics kỹ thuật che |

### 31.3. Tránh high cardinality

Metrics nên dùng labels như `service`, `environment`, `route_template`, `version`, `result_class`. Không gắn `order_id`, email, full URL path có ID hoặc tenant không giới hạn vào time-series labels vì tăng số series và chi phí. Lưu ID chi tiết trong logs/traces với access control.

## 32. Service governance và resilience: ví dụ cụ thể

Giả sử `order-service` gọi `inventory-service` qua Feign. Nếu inventory đang failover DB, một request có thể mất vài giây và timeout.

Một policy tham chiếu:

```yaml
# POLICY GIẢ ĐỊNH, KHÔNG PHẢI MSE GOVERNANCE API PAYLOAD.
service: order-service
dependency: inventory-service
request_timeout_ms: 800
total_deadline_ms: 1600
max_retries: 1
retry_only:
  - transient_network_errors
  - safe_idempotent_reads
concurrent_calls_limit: 200
circuit_breaker:
  minimum_samples: 50
  failure_rate_threshold: 0.5
  open_state_seconds: 15
fallback: business_approved_unavailable_response
```

**Đây là logic thiết kế**, không có nghĩa MSE hỗ trợ đúng mọi field. Ngưỡng cần rút từ load test, SLO và dependency timeout, không copy nguyên production.

### 32.1. Retry budget phải được tính end-to-end

```text
Gateway retries: 1 extra attempt
Service client retries: 2 extra attempts
Database driver retries: 1 extra attempt
```

Nếu mỗi tầng retry riêng, có thể khuếch đại tải và thời gian xử lý. Nên chọn **một hoặc một số tầng có thẩm quyền retry** theo loại operation. Với `ReserveInventory` cần idempotency/business operation key nếu retry sau timeout.

### 32.2. Circuit breaker sai có thể biến outage nhỏ thành outage dài

Nếu mở breaker vì 5xx tăng do một Zone lỗi, tất cả traffic có thể bị chặn dù còn instances khỏe. Health-aware routing và outlier ejection có thể tốt hơn. Breaker phải có half-open probes/timeout và dashboard, không chỉ “auto failover”.

### 32.3. Fallback không được làm sai nghiệp vụ

Ví dụ tồn kho không xác định không nên được mặc định “còn hàng”. Có thể trả `PENDING_INVENTORY` và xử lý bất đồng bộ, hoặc từ chối đơn có giải thích. Trong thanh toán, fallback “PAID” khi provider timeout là sai nghiêm trọng.

## 33. Migration từ self-hosted Nacos sang MSE managed Nacos

Di chuyển registry/config không chỉ thay `server-addr`. Cần khảo sát toàn bộ dependency, identity và runtime behavior.

### 33.1. Inventory trước migration

- Số namespaces, group, Data IDs và configs.
- Services/instances/client JDK/SCA/Nacos versions.
- Tài khoản client/ACL và token rotation.
- Tích hợp Spring Cloud Gateway, Dubbo, Feign và service metadata.
- Quotas, heartbeat churning và subscription patterns.
- Nguồn config secrets và audit policy.
- Self-hosted cluster topology, persistence/backup.
- EC2/ECS, ACK, SAE, EDAS workload locations và VPC reachability.
- Change freezes, consumer versions và rollback capacity.

### 33.2. Phương án migration 6 bước

```mermaid
flowchart LR
    A["Inventory + compatibility matrix"] --> B["Provision MSE Nacos staging"]
    B --> C["Copy approved configs\nvalidate IDs and hashes"]
    C --> D["Migrate canary clients\nverify registry/discovery"]
    D --> E["Progressive client migration\nobserve SLO"]
    E --> F["Retire old registry\nonly after rollback window"]
```

1. **Provision & security:** tạo managed MSE instance đúng Region/VPC/edition, cấp quyền tối thiểu.
2. **Config migration:** export/copy Data IDs, groups, namespaces có kiểm chứng checksum và secret review.
3. **Client test:** canary Spring Boot clients trỏ MSE staging; test auth, startup, config refresh và discovery.
4. **Dual environment transition:** nếu cần, thiết kế bridge/migration orchestration cho cả old/new registry; không mặc định auto-sync hai clusters.
5. **Gradual cutover:** dịch chuyển từng service group; đảm bảo callers và callees gặp được nhau trong giai đoạn overlap.
6. **Retirement:** khóa writes registry cũ sau khi metrics và config diff pass, giữ rollback runbook và backup, rồi mới shutdown.

### 33.3. Registry split-brain khi chuyển từng phần

Nếu `order-service` đã trỏ MSE Nacos mới nhưng `inventory-service` còn đăng ký ở Nacos cũ, caller có thể nhìn thấy **0 healthy instances**. Việc chuyển service từng phần chỉ an toàn khi đã thiết kế đồng bộ registry/dual-register/bridge hoặc chuyển theo dependency nhóm với capacity phù hợp.

**Dual registration** có thể tăng complexity và fail modes; phải kiểm tra Nacos client support, metadata conflicts và service discovery semantics. Không tự đăng ký đồng thời lên hai Nacos servers bằng cách copy/paste property mà không test.

### 33.4. Config namespace IDs không được suy từ names

MSE có thể sinh namespace IDs khác self-hosted. Nếu chỉ copy tên `prod-commerce` và dùng làm ID, app có thể không tải được config hoặc tải nhầm. Giữ mapping inventory và dùng environment-driven namespace ID.

## 34. Migrate từ Eureka/Consul/Kubernetes DNS sang Nacos

Một ứng dụng từ Eureka/Consul có thể cần:

1. Mapping logical service names/instances/metadata.
2. Thay thư viện discovery client tương thích Spring Cloud version.
3. Đổi config property và enable discovery tương ứng.
4. Xác định health/readiness, heartbeat/instance registration semantics.
5. Kiểm tra client-side load balancing/Ribbon-to-LoadBalancer migration nếu đang dùng thư viện cũ.
6. Kiểm tra API Gateway/Feign routing và certificates.
7. Test callers/callees trong giai đoạn overlap.
8. Rollback bằng startup profile/feature flag **khi không tạo split-brain**.
9. Quy hoạch decommission registry cũ sau evidence.

**Không coi Nacos là drop-in replacement** nếu registry cũ có semantics khác (service IDs, zones, metadata, TTL, routing, auth).

## 35. Canary migration sang MSE Governance

Một số dịch vụ có thể được instrument/managed dần:

```text
Phase 0: Baseline p95/5xx/business SLI
Phase 1: Agent/policy on staging
Phase 2: Enable visibility on canary instances
Phase 3: Apply one low-risk traffic rule
Phase 4: Monitor and validate canary vs stable
Phase 5: Expand coverage
Phase 6: Disable overlapping legacy retry/limits
```

### 35.1. Tại sao không bật hết rules ngay?

Nếu đang có:

- Resilience4j/Sentinel client-side limiter.
- Spring Cloud Gateway rate limiter.
- ALB/WAF edge limiting.
- MSE gateway limiting.
- MSE governance service limiting.

thì một request có thể bị kiểm tra nhiều lần hoặc retry nhiều lần ở các layers khác nhau. Điều này không nhất thiết sai nếu mỗi lớp bảo vệ một mục đích riêng, nhưng cần **một traffic policy map** và fail policy rõ. Bật đồng loạt sẽ khó xác định lớp nào đang trả 429/503.

### 35.2. Tách rollout visibility và enforcement

Trước tiên bật tracing/metrics (nếu feature hỗ trợ) để đo baseline; sau đó triển khai policy không phá hành vi business; cuối cùng mới áp rate limit/circuit breaker ở canary. Khi lỗi, disable policy hoặc agent có kiểm soát thay vì hủy cả release ứng dụng.

## 36. Migrate gateway từ Spring Cloud Gateway tự host

Một đội có custom Spring Cloud Gateway với các filters Java:

```text
AuthenticationFilter
TenantContextFilter
RateLimitFilter
RequestSignatureFilter
BodyTransformFilter
CustomAuditFilter
```

Chuyển sang MSE Cloud-native Gateway không chỉ là copy routes:

- Kiểm tra từng filter có equivalent product feature/plugin không.
- Xác định custom code phải giữ ở Function Compute/adapter/sidecar hay app.
- Test rewrite path, strip prefix, HTTP header propagation, cookies, CORS và WebSocket/gRPC nếu có.
- Test authentication/authorization, JWT issuer, key rotation và bypass paths.
- Test upstream discovery integration Nacos vs K8s services.
- Benchmark p95/p99, payload size, request body handling và long-lived connections.
- Chạy shadow/canary traffic khi an toàn, không nhân đôi non-idempotent POST.
- Có DNS/edge rollback và certificate management strategy.
- Audit/firewall/security group boundaries không bị mở rộng ngoài ý muốn.

### 36.1. Shadow traffic không được tạo side effect

Nếu một request `POST /payment/charge` được gửi song song tới gateway mới dưới dạng shadow, backend có thể charge lần hai. Chỉ shadow **read-only/idempotent** hoặc dùng test stub, không mirror tất cả production writes. Nếu gateway cung cấp traffic mirroring feature, xác minh semantics chính xác trước khi sử dụng.

## 37. CI/CD và Infrastructure as Code cho MSE

Các phần có thể quản lý bằng Terraform/ROS/API/CLI **nếu được product/provider version hỗ trợ**:

- Registry/config managed instance.
- Namespace và group conventions.
- Gateway routes/targets/certificates.
- Governance policies/rules.
- RAM grants, VPC/security group rules.
- Monitoring alarms/dashboards.
- App environment variables với endpoint/namespace IDs.

### 37.1. Mẫu manifest nội bộ

```yaml
# MÔ HÌNH THIẾT KẾ NỘI BỘ, KHÔNG PHẢI TERRAFORM/ROS CODE.
environment: production
region: <approved-region>
platform:
  compute: SAE-or-ACK
  registry:
    provider: MSE-managed-Nacos
    engine_version: <tested-engine-version>
    endpoint: <private-managed-endpoint>
    namespace_id: <managed-namespace-id>
  gateway:
    enabled: true
    product: MSE-cloud-native-gateway
    exposure: private-or-approved-public
  governance:
    enabled: true
    coverage: selected-spring-boot-services
    policies:
      - canary
      - rate-protection
security:
  ram_roles: least-privilege
  secrets: approved-secret-manager
  tls: required-where-supported
  audit: enabled
observability:
  owner: commerce-sre
  slo_reference: commerce-api-slo
  logs_retention: approved-policy
```

Dùng mã provider và resource schemas được tài liệu chính thức công bố, không coi manifest trên là API payload. Có thể một loại route/policy chưa được Terraform provider hỗ trợ, khi đó cần change-managed API call có audit hoặc giữ thao tác console có review.

### 37.2. Tránh cấu hình drift

Nếu engineers sửa gateway rule trên Console nhưng GitOps vẫn có bản cũ, lần apply sau có thể ghi đè canary production. Xác định desired state authority, readback, approval workflow và reconcile drift. Emergency changes cần commit ngược vào nguồn IaC sau incident.

## 38. Chi phí: TCO của managed microservices

**Total cost of ownership (TCO)** không chỉ là phí một MSE instance.

| Nhóm | Thành phần |
| --- | --- |
| MSE managed registry/config | Instance/edition/capacity/usage theo billing model |
| MSE governance | Service coverage/agent/traffic metrics/quota theo model |
| MSE gateway | Instance/spec/QPS/traffic/cert/invocation theo model |
| Compute | ECS, ACK nodes/pods, SAE app resources, EDAS fees |
| Network | ALB/SLB, WAF, cross-AZ/Region transfer, egress |
| Data | RDS/Tair/OSS and transaction/read/write operations |
| Messaging | RocketMQ/SMQ/EventBridge usage |
| Observability | ARMS/SLS/CloudMonitor/log retention/traces |
| Reliability | Backups, test clusters, DR Region, standby capacity |
| People | Upgrades/patching/on-call/incident support |
| Opportunity | Developer time spent on custom discovery/config |

Giá, charge units, free tiers và quotas phụ thuộc Region/edition/thời điểm. **Không đưa một đơn giá Alibaba Cloud cố định** nếu chưa kiểm chứng bảng giá hiện hành.

### 38.1. Sai lầm “managed luôn đắt hơn”

Self-host Nacos trên 3 ECS có thể có bill compute nhỏ nhưng phải tính:

- Distributed configuration database backend.
- Backup/restore tests.
- Upgrades/CVEs và compatibility testing.
- On-call 24/7 và thời gian phục hồi.
- Networking/SLB/TLS/cert rotation.
- Capacity overhead để chịu Zone outage.
- Mức rủi ro outage và chi phí downtime.

Nếu team nhỏ nhưng SLO cao, managed có thể giảm tổng chi phí. Nếu workload có yêu cầu đặc biệt và đội platform chuyên sâu, self-hosted có thể hiệu quả hơn; cần mô hình định lượng.

### 38.2. Sai lầm “bật mọi managed feature sẽ tiết kiệm vận hành”

Một hệ thống có:

```text
ALB + API Gateway + MSE Gateway
MSE Governance + Resilience4j + Service Mesh
ACK + SAE parallel deployments
ARMS + SLS + self-host observability
```

có thể bị **trùng lớp chức năng, tính phí và ownership**. Chỉ giữ các lớp có trách nhiệm rõ, tránh nhiều consoles cùng điều khiển retry/canary/rate limits.

## 39. Ví dụ TCO minh họa

Giả sử hai phương án cho một nhóm 20 Spring Boot services. Giá dưới đây là **đơn vị giả định để thực hành**, không phải bảng giá Alibaba Cloud:

| Khoản | Self-hosted Nacos | Managed MSE |
| --- | ---: | ---: |
| Compute + storage registry / managed registry | 100 units/tháng | 180 units/tháng |
| Networking/backup/logs liên quan | 40 | 25 |
| Engineering/on-call ước tính | 160 | 70 |
| Tổng phân bổ | 300 | 275 |

Dưới giả định này, managed có thể thấp hơn **25 units/tháng** dù phí tài nguyên registry lớn hơn. Nhưng số liệu chưa phản ánh rủi ro outage, lock-in và các chức năng gateway/governance cần cộng riêng. Nếu team có khả năng tự động hóa rất tốt và workload ổn định, mô hình có thể đảo ngược.

### 39.1. Phân bổ chi phí đúng

- MSE shared instance không nên phân bổ toàn bộ tiền cho mọi service riêng rồi cộng thêm một lần.
- Gateway shared cost phân bổ theo request/throughput/owner hoặc policy minh bạch.
- Logging/tracing high-cardinality do một team có thể làm chi phí tăng đáng kể.
- Cost per successful request nên tính cả retries/failed traffic khi phân tích efficiency.
- Control plane outages có tác động đến availability, cần đo cost của incident.

## 40. Production sizing exercise

Một môi trường giả:

```text
Services:                     40
Instances per service:        6 average, 20 peak
Average RPS per service:      120
Peak external gateway RPS:   5,000
Nacos configuration Data IDs: 180
Concurrent config watchers:  500+
Target availability:         business-approved SLO
```

Tính:

```text
Average registered instances = 40 × 6  = 240
Peak registered instances    = 40 × 20 = 800
Aggregate service RPS        = 40 × 120 = 4,800
```

**4.800 aggregate service RPS** không bằng 4.800 gateway RPS vì một external request có thể tạo nhiều internal calls. Đồng thời peak external gateway RPS 5.000 là một dimension khác; không dùng trung bình aggregate RPS để chọn gateway SKU.

### 40.1. Sizing checklist

1. Nacos engine capacity/instance count, watchers và update rates.
2. API ingress p95, RPS, request bytes, concurrent connections.
3. Service-to-service calls fan-out và retry amplification.
4. Gateway/TLS overhead, WAF/ALB layer.
5. JVM heap/GC/agent instrumentation overhead.
6. Autoscale startup registration storm.
7. Quota của MSE edition và VPC/network.
8. Cross-AZ/Region target reachability.
9. Cost headroom, peak campaign/holiday load và DR.
10. Benchmark trên architecture thật với SLO, không chỉ test `/health`.

## 41. Migration checklist trước khi chuyển sang managed MSE

- [ ] Inventory Nacos/Eureka/K8s discovery clients/versions.
- [ ] Confirm product/edition/Region/engine compatibility.
- [ ] Record service names, groups, namespaces, Data IDs.
- [ ] Export và checksum configs, đánh dấu secrets để không copy bừa.
- [ ] Map namespace display names tới namespace IDs mới.
- [ ] Verify VPC routing/private endpoint reachability.
- [ ] Set up least-privilege RAM/Nacos auth/ACL.
- [ ] Test staging service registration/unregistration and discovery.
- [ ] Test canary app startup/config refresh behavior.
- [ ] Test old/new discovery overlap và split-brain prevention.
- [ ] Test cross-service calls qua Feign/Dubbo/Gateway.
- [ ] Test gateway routes/headers/auth và non-idempotent POST safety.
- [ ] Test governance agent/JDK compatibility nếu áp dụng.
- [ ] Measure p95, 5xx, registration latency và cache staleness.
- [ ] Configure CloudMonitor/ARMS/SLS ownership và alerting.
- [ ] Verify backup/restore or provider recovery plan, RPO/RTO assumptions.
- [ ] Canary production rollout, giữ known-good config và client switchback.
- [ ] Retire old registry chỉ sau stabilization, audit và freeze plan.
- [ ] Cleanup không xóa config/service resources còn được dùng.

## 42. Runbook: service không được đăng ký trong Nacos

**Triệu chứng:** `order-service` trả `No instances available for inventory-service`.

### 42.1. Kiểm tra ban đầu

1. Xác nhận `spring.application.name` và service name caller yêu cầu.
2. So registry namespace ID, group, service name và cluster metadata.
3. Kiểm tra Nacos endpoint/Region/VPC/port/TLS/auth.
4. Xem app startup logs và registration exception, không log credential.
5. Kiểm tra instance readiness, heartbeat và trạng thái healthy.
6. Xác minh caller có quyền subscribe/discover.
7. Kiểm tra traffic policy có filter hết instances (canary tag mismatch) không.
8. Xem số instances theo Zone và thời điểm rollout.

### 42.2. Sửa đúng nguyên nhân

- Nếu namespace/group sai: sửa config đã được duyệt, restart/refresh theo cần thiết.
- Nếu app không register: kiểm tra client version, auth, network, startup.
- Nếu registry healthy nhưng instance unreachable: kiểm tra IP/port/security groups/readiness.
- Nếu MSE control plane outage: dùng client cached endpoints theo policy, hạn chế autoscaling/rollout đến khi phục hồi.
- Nếu canary rule quá chặt: disable policy theo change runbook thay vì mở toàn bộ traffic ngoài ý muốn.

### 42.3. Xác nhận phục hồi

Không chỉ đợi Nacos Console hiển thị instance. Gửi request synthetic qua **caller thật**, kiểm tra HTTP response, business result, latency và lỗi. Lưu incident timeline và test regression.

## 43. Runbook: cấu hình tập trung gây lỗi đồng loạt

Ví dụ config `payment.timeout-ms=50` bị publish nhầm production, làm p95/5xx tăng.

1. Xác định Data ID/group/namespace/version và change actor.
2. So bản mới với last-known-good, lấy audit/hash.
3. Xác định services/instances đã nhận update.
4. Nếu có thể, rollback config revision qua cơ chế Nacos/MSE được hỗ trợ.
5. Nếu config chỉ hiệu lực tại startup, rolling restart có kiểm soát; không nghĩ rollback config đủ.
6. Kiểm tra downstream (RDS, payment provider) và retry storm.
7. Pause automation tiếp tục publish config sai.
8. Kiểm tra canary/prod cả old/new code compatibility.
9. Xác nhận p95, 5xx và business success trở về baseline.
10. Ghi postmortem và thêm validation/min/max constraints.

**Bài học:** Config center giúp phát hành nhanh nhưng cũng tăng blast radius của cấu hình sai. Managed service không thể biết giá trị `payment.timeout-ms` nào đúng theo nghiệp vụ.

## 44. Runbook: canary routing hoặc gateway policy gây sự cố

### 44.1. Phân loại

- Gateway trả 404: route/path rewrite không match.
- Gateway trả 401/403: auth policy/credential/token audience mismatch.
- Gateway trả 429: rate limit ngoài dự kiến.
- Gateway trả 502/503: backend instance unreachable/unhealthy.
- Chỉ canary lỗi: version/metadata/DB compatibility.
- Request flow lệch canary: tags/context propagation bị mất.
- Có vòng redirect/rewrite: routes conflict.

### 44.2. Khôi phục

1. Ghi route/rule/policy version, change ID, affected cohort và timestamp.
2. So stable/canary p95/5xx và customer impact.
3. Nếu SLO breach, disable/rollback rule gây lỗi theo approved controls.
4. Kiểm tra gateway config convergence và upstream health.
5. Không mở public bypass path trong lúc sửa lỗi.
6. Kiểm tra tenant authorization còn enforce sau rollback.
7. Kiểm tra requests non-idempotent không bị retry/mirror nhiều lần.
8. Ghi root cause và regression tests cho route/headers/policy.

## 45. Runbook: MSE endpoint hoặc Zone gặp sự cố

### 45.1. Triệu chứng

- Nacos clients reconnect liên tục, registrations biến mất/không cập nhật.
- Config fetch/watch timeouts.
- Gateway upstream service resolution lỗi.
- Nhiều services cùng gặp 5xx nhưng RDS vẫn khỏe.
- Auth/token hoặc DNS failure có thể trông giống outage endpoint.

### 45.2. Phân tích

1. Xem status/metrics sự cố dịch vụ theo Region/endpoint nếu có.
2. Kiểm tra network/DNS/VPC routing/SG và credentials trước khi quy kết provider.
3. Xem client cached instances/config behavior theo SDK.
4. Xác định ứng dụng hiện đang chạy có usable last-known-good state không.
5. Tạm hoãn rollout/scale operations làm tăng registration storm khi hợp lý.
6. Đảm bảo không chuyển toàn bộ traffic vào một Zone hỏng.
7. Escalate theo hỗ trợ của cloud provider và on-call nội bộ.
8. Theo dõi business SLO, không chỉ console health.

### 45.3. Phục hồi và review

Sau khi dịch vụ phục hồi, kiểm tra:

- Registry instance count/health và group/namespace.
- Config revision convergence.
- Applications bootstrap failures và pods cần restart.
- Gateway routes/upstream target health.
- Canary policies còn đúng.
- Traces/metrics, retries và business data consistency.

**Không mặc định “chuyển sang Region khác”** là một click. Phải có MSE resources/configs/credentials/namespaces ở DR Region, kết nối giữa app/DB và quy trình failover/reconciliation.

## 46. DR và multi-Region cho microservices control plane

Các thành phần cần phục hồi độc lập:

| Thành phần | Cần có trong DR plan |
| --- | --- |
| Managed Nacos | Namespace/group/Data ID backups, service registration lifecycle, endpoint |
| Gateway | Routes/targets/auth/certs, private/public addresses |
| Governance | Canary/rate/circuit policies, agent compatibility |
| Applications | Images/JARs, Helm/manifests, runtime configs |
| Database | RDS backup/PITR, replication, data consistency |
| Cache | Tair/Redis failover, cache warming |
| Messaging | RocketMQ/EventBridge retention, replay/reconciliation |
| Secrets/IAM | Roles, trust policies, KMS keys, rotation |
| Network | VPC/VSwitch, SG, DNS/ALB, cross-Region routes |
| Observability | Logs/metrics, alerting/on-call, audit retention |

### 46.1. RPO/RTO không chỉ của registry

Microservices có thể khởi động trong 5 phút nhưng RDS chưa restore, payment state chưa reconcile hoặc MQ mất một khoảng event; toàn dịch vụ vẫn không đáp ứng RTO nghiệp vụ. Đặt RPO/RTO theo **end-to-end business workflow** và diễn tập với data state thật trên môi trường test.

### 46.2. Split-brain hai Region

Nếu cả Region A và B cùng nhận writes nhưng không có distributed data consistency đã thiết kế, hai hệ thống có thể xử lý cùng order/transaction khác nhau. Nacos MSE Region A và B không tự đồng bộ dữ liệu nghiệp vụ RDS. Kiểm soát write ownership, idempotency và logical cutover checkpoint.

### 46.3. Tập DR không làm lộ dữ liệu

Dùng synthetic/masked data, IAM chính xác, mã hóa backup, không export config chứa secrets sang Region khác trái policy. Dọn resources sau drill và tính chi phí DR vào TCO.

## 47. SLO của managed microservices

SLO đề xuất theo business context:

```yaml
# SLO NỘI BỘ MINH HỌA, KHÔNG PHẢI API MSE.
service: commerce-order-api
business_slo:
  order_create_success_ratio: 0.999
  p95_latency_ms: 350
service_discovery_slo:
  resolution_success_ratio: 0.999
  instance_change_propagation_seconds: 30
gateway_slo:
  successful_routed_requests_ratio: 0.999
  target_timeout_budget_ms: 900
configuration_slo:
  unauthorized_change_count: 0
  rollback_recovery_minutes: 10
incident:
  rto_minutes: approved-by-business
  rpo_minutes: approved-by-business
```

Các con số chỉ là **mục tiêu giả lập** cho bài học. Chỉ ghi SLO khi có cách đo, sample window, business calendar, exclusion policy và owner.

### 47.1. SLO theo user experience

Nếu registry healthy 100% mà gateway có 5xx 3%, người dùng vẫn lỗi. Ngược lại registry tạm mất 1 phút nhưng clients dùng cached endpoints và business requests đều thành công, user-facing availability không nhất thiết giảm cùng tỷ lệ. Đo **cả component health và business SLI**, không thay cái này bằng cái kia.

### 47.2. Error budget và change management

Khi business SLO 99,9% và các lần config release gần đây gây nhiều lỗi, ưu tiên giảm change risk, bổ sung rollout gates, test backup/restore và xử lý duplicated policies trước khi tiếp tục thêm features mới. Managed MSE là một công cụ; không thay kỷ luật SRE.

## 48. Anti-patterns thường gặp

| Anti-pattern | Vì sao sai | Hướng thay |
| --- | --- | --- |
| Hardcode service IP | Không theo autoscaling/failover | Logical discovery + proper network |
| Dùng Nacos namespace như auth boundary | Không tự enforce quyền | RAM/Nacos ACL/VPC |
| Lưu secrets plaintext trong Nacos config | Rò thông tin qua logs/console | Secret Manager/KMS + rotation |
| Mỗi request query Nacos | Thêm latency/control-plane load | Client subscription/cache đúng SDK |
| Bật mọi governance agents | Overhead/retry conflict | Layer ownership và compatibility |
| Gateway làm toàn bộ authorization | BOLA/IDOR vẫn tồn tại | App domain authorization |
| Dual discovery không có migration plan | Split-brain/0 instances | Dependency-aware cutover |
| Config refresh mặc định an toàn | Runtime pool/config có lifecycle riêng | Typed config + canary/rollback |
| Canary theo header user tự sửa | Bypass cohort/policy | Trusted header/identity |
| Retry POST ReserveInventory vô hạn | Duplicate effects | Idempotency + retry budget |
| Scaling pods khi RDS bottleneck | Tăng connections/IO overload | Protect backend + sizing |
| MSE trả healthy = business healthy | Registry không đo DB/payment truth | End-to-end SLO |
| Managed means no DR | Provider outage/network/auth vẫn có | DR plans + drills |
| Chọn theo SKU rẻ nhất | Bỏ ops/availability/on-call | TCO + SLA + compatibility |
| Dùng MSE như event broker | Registry/config không phải queue | RocketMQ/EventBridge/SMQ |

## 49. Lab 1 — Managed Nacos registry cho hai Spring Boot services

**Môi trường:** Alibaba Cloud account/Region được cấp phép, MSE Nacos lab/test instance theo edition supported, ECS/ACK/SAE hoặc máy ảo lab có network vào endpoint; **không dùng production instance hoặc credentials thật trong bài**.

### 49.1. Chuẩn bị

1. Chọn một Spring Boot/Spring Cloud/SCA release train tương thích và JDK theo official matrix.
2. Tạo MSE registry/config instance trong môi trường test.
3. Tạo namespace test, client identity/ACL và VPC connectivity.
4. Tạo `inventory-service` có endpoint read-only `/internal/inventory/ping`.
5. Tạo `order-service` có Feign/DiscoveryClient gọi `inventory-service`.
6. Thêm Nacos Discovery starter đúng BOM và cấu hình endpoint/namespace từ env variables.
7. Deploy inventory hai replicas có metadata phân biệt.
8. Verify Nacos Console/service list và caller resolution.
9. Scale inventory xuống một replica, xác nhận traffic drain/update discovery.
10. Test client retry/backoff và startup khi registry tạm không reachable trong test adapter.

### 49.2. Java controller minh họa

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/internal/inventory")
public class InventoryPingController {
    @GetMapping("/ping")
    public Map<String, String> ping() {
        return Map.of("status", "ok", "service", "inventory-service");
    }
}
```

`/ping` chỉ chứng minh web endpoint phản hồi; để đo business readiness, cần kiểm tra domain/DB dependencies theo policy. Không expose endpoint internal ra Internet không có auth.

### 49.3. Kiểm tra kết quả

- `order-service` gọi inventory bằng logical name, không cần hardcode IP.
- Cả hai replicas inventory xuất hiện đúng registry namespace/group.
- Sau scale-in, caller không gọi instance đã không còn phục vụ sau thời gian convergence hợp lý.
- Khi Nacos unavailable, behavior startup/cached discovery được ghi lại và không bypass security.
- RAM/Nacos identity chỉ được quyền theo scope.
- Chi phí/lab resources được dọn sau test.

## 50. Lab 2 — Nacos configuration và rollback có kiểm soát

**Mục tiêu:** hiểu Data ID/group/namespace và dynamic config risk.

### 50.1. Cấu hình giả

```yaml
# DỮ LIỆU CONFIG CỦA ỨNG DỤNG TEST, KHÔNG PHẢI SECRET.
inventory:
  check:
    enabled: true
    timeout-ms: 800
  reservation:
    max-concurrent: 20
```

1. Tạo `inventory-service.yaml` trong namespace staging/group được cho phép.
2. App đọc config theo cơ chế SCA/version đã kiểm tra.
3. Khởi động app và log **config revision/hash**, không in secrets.
4. Thay `timeout-ms` từ 800 sang 500, kiểm tra refresh có thật sự có hiệu lực không.
5. Thử giá trị không hợp lệ (âm) trên staging; validator phải chặn hoặc app fail-safe.
6. Test rollback về version đã phê duyệt.
7. Kiểm tra instance chạy/canary và config drift.
8. Không sửa cùng Data ID của production.
9. Có change record before/after và owner.
10. Cleanup.

### 50.2. Java typed validation (ví dụ)

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Max;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "inventory.check")
public record InventoryCheckProperties(
        @Min(100) @Max(10_000) int timeoutMs,
        boolean enabled) { }
```

Ví dụ giả định Spring Boot generation hỗ trợ constructor binding cho `record` và có Bean Validation provider/`@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties`. **Việc Nacos refresh có bind lại immutable record không phụ thuộc cơ chế config refresh**, không được tự hứa live update. Test runtime theo version trước khi triển khai.

## 51. Lab 3 — So sánh Kubernetes Service và Nacos discovery

**Điều kiện:** ACK lab hoặc cluster Kubernetes được phép, và MSE Nacos lab nếu cần.

1. Deploy `inventory-service` trong ACK namespace `commerce-lab`.
2. Kiểm tra route bằng Kubernetes DNS/Service.
3. Deploy một caller sử dụng Nacos service discovery (theo client/version).
4. So sánh tên service, endpoint list, readiness và load balancing.
5. Tắt một replica, đo convergence và client errors.
6. Kiểm tra caller chạy **ngoài cluster** có thể kết nối tới endpoints Nacos trả không.
7. Mô phỏng Nacos unreachable trong thời gian ngắn, quan sát cache behavior.
8. Không kết luận Nacos nhanh/chậm hơn dựa một request; đo p95 và multiple trials.
9. Lập bảng chi phí/vận hành của hai lựa chọn.
10. Chọn kiến trúc phù hợp bối cảnh hybrid hoặc Kubernetes-only.

### 51.1. Kết quả mong đợi

Người học giải thích được: Kubernetes Service có thể đủ cho K8s-only service discovery, trong khi managed Nacos hữu ích khi cần discovery/config chung và Spring Cloud/Dubbo integration. Quyết định dựa trên **architecture + support + SLO**, không phải “càng nhiều middleware càng tốt”.

## 52. Lab 4 — Gateway routing và canary cho hai phiên bản

**Điều kiện:** MSE gateway lab/edition hỗ trợ tích hợp được chọn; nếu không, mô tả kiến trúc và thực hiện trên gateway lab khác một cách minh bạch.

1. Deploy `order-service` v1 và v2 vào môi trường test.
2. Tạo gateway route tới backend theo source registry được hỗ trợ.
3. Test path/header rewrite và correct target.
4. Chỉ bật canary cho cohort test có trusted identity hoặc signed header phù hợp.
5. Gửi synthetic GET requests, theo dõi tỷ lệ đi tới v1/v2.
6. Gửi requests POST chỉ khi có business idempotency/test stub.
7. Tạo lỗi canary có chủ đích và kiểm tra rollback route.
8. Test 401/403/429/5xx và xác định lớp policy gây lỗi.
9. Bảo đảm v2 và v1 cùng tương thích RDS schema trong overlap window.
10. Cleanup gateway rules/test endpoints và certs không còn dùng.

### 52.1. Ma trận kiểm thử

| Request | Kỳ vọng |
| --- | --- |
| GET /api/orders/test-id stable cohort | Đi v1 theo policy |
| GET /api/orders/test-id canary cohort | Đi v2 theo policy |
| Missing/invalid token | Reject nếu route yêu cầu auth |
| Canary header không đáng tin | Không cho bypass policy |
| v2 unhealthy | Fallback/rollback theo approved route |
| New app schema không tương thích | Phát hiện trước khi tăng traffic |
| API timeout | Đúng error code và không retry write mù |

## 53. Lab 5 — MSE Governance: rate limit, circuit breaker và hiệu quả

**Điều kiện:** governance feature/agent phù hợp Spring Cloud version và environment lab, có quyền tạo rule được phê duyệt.

1. Đo baseline inventory API p95/5xx tại traffic thấp.
2. Bật agent/instrumentation theo tài liệu product nếu có.
3. Kiểm tra Java startup/heap/tracing overhead.
4. Chỉ áp một rule rate limit có giá trị nhỏ trong lab.
5. Gửi synthetic burst, kiểm tra allowed/rejected counts.
6. Kiểm tra rejected requests có HTTP/business semantics rõ.
7. Mô phỏng dependency timeout, thử circuit breaker nếu feature supported.
8. Đảm bảo không retry non-idempotent reserve không có key.
9. Disable rule, chứng minh service trở lại baseline.
10. Ghi lại overhead và sự khác biệt giữa edge limiting vs service-level limiting.

### 53.1. Kết quả

Không đánh giá thành công chỉ vì Console hiển thị policy. Bằng chứng gồm request metrics, effect ở RDS/inventory, latency, error rates và rollback behavior.

## 54. Lab 6 — Migration self-hosted Nacos sang managed MSE

**Không thực hiện trực tiếp production.** Tạo hai Nacos endpoints ở môi trường lab được cấp phép hoặc mô phỏng một endpoint cũ nếu không có quyền.

### 54.1. Tập bài

1. Tạo namespace/group/Data ID giả ở source.
2. Export configs, tính hash và inventory service names.
3. Tạo MSE managed Nacos target với namespace ID riêng.
4. Import configs bằng đường được hỗ trợ, verify values/hashes.
5. Test version compatibility và network/TLS/auth.
6. Migrate `inventory-service` cùng với caller theo dependency-aware order.
7. Mô phỏng sai namespace ID; quan sát no instances/config not found.
8. Nếu thiết kế dual registry, xác minh cả register/discover paths trong overlap; không tự assume auto-sync.
9. Cắt sang target, đo p95/5xx/registration và config convergence.
10. Rollback về source khi failure threshold trigger; giữ config/data consistency.
11. Xác minh không có stale instances, orphan registrations hoặc auth credentials.
12. Viết decommission checklist, chi phí theo ngày và cleanup.

### 54.2. Câu hỏi chính

Nếu `order-service` đã migrate sang MSE nhưng `inventory-service` vẫn chỉ ở Nacos source, làm sao đảm bảo service discovery không bị gián đoạn? Học viên phải đưa ra topology/bridge hoặc kế hoạch chuyển từng nhóm có test, **không** chỉ viết “đổi server-addr”.

## 55. Lab 7 — FinOps và chọn mô hình dịch vụ

Cho ba phương án giả định:

| Phương án | Registry/config | Compute | Gateway/governance | Vận hành |
| --- | --- | --- | --- | --- |
| A | Self-hosted Nacos | ACK | Ingress + self-managed resilience | Platform team sở hữu toàn bộ |
| B | MSE managed Nacos | SAE | MSE gateway/governance chọn lọc | Ít quản lý middleware hơn |
| C | K8s Service/ConfigMap | ACK | ALB/Ingress | Ít managed middleware nếu K8s-only |

**Giả định đề bài:** 20 Spring Boot services, 100 average instances, peak 400, 1.500 RPS external, 10.000+ east–west RPS, SLO 99,9%, có nhiều team và một số ECS workloads. Các số là synthetic và không tương ứng gói giá sản phẩm.

Yêu cầu:

1. Đánh giá khả năng discovery của app ECS với phương án C.
2. So Spring Boot/SCA compatibility cho phương án B.
3. Tính chi phí compute, registry, gateway, log, data services, on-call/ops.
4. Xem quota/HA/DR và data residency.
5. Xác định layer nào chịu auth và tenant authorization.
6. Đo retry amplification và p95 khi gateway/governance thêm.
7. Đặt trọng số cho TCO, complexity, security, SLO và portability.
8. Chọn phương án, viết assumptions và trade-offs.
9. Chỉ ra features trùng nhau cần loại bỏ.
10. Viết kế hoạch migration/canary rollback với chi phí thực nghiệm lab.

## 56. Checklist production tổng hợp

- [ ] Xác định workload architecture: ECS, ACK, SAE, EDAS hoặc hybrid.
- [ ] Đã phân biệt MSE registry/config, microservices governance và gateway.
- [ ] Không nhầm SCA library với MSE managed service.
- [ ] Đã kiểm tra edition, Region, SKU/quota và supported features thật.
- [ ] Chốt version compatibility giữa Boot/Cloud/SCA/Nacos/JDK và clients.
- [ ] Có service inventory, owners, namespace/group/Data ID conventions.
- [ ] Namespace ID đúng managed resource, không nhầm display name.
- [ ] Nacos instance/client auth và RAM grants least privilege.
- [ ] VPC connectivity, endpoint/port/TLS và reachable registered IP verified.
- [ ] Không lưu AccessKeys/DB password plaintext trong Nacos config.
- [ ] Config changes có typed validation, review và rollback.
- [ ] Dynamic refresh semantics được test theo property/framework.
- [ ] Services có readiness/health/graceful drain và startup failure policy.
- [ ] Registry cache/staleness và control-plane outage behavior được test.
- [ ] Không dùng hai registries không có bridge/ownership khi migration.
- [ ] K8s Service discovery được ưu tiên khi đủ yêu cầu, không thêm Nacos vô lý.
- [ ] Nếu dùng MSE governance, agent/runtime/framework support đã kiểm chứng.
- [ ] Retry/rate limit/circuit breaker có một policy map rõ giữa layers.
- [ ] Non-idempotent operations có business idempotency key.
- [ ] Canary routing tags không thể bị client giả mạo để bypass auth.
- [ ] Stable và canary schema/data contracts tương thích trong rollout.
- [ ] MSE gateway/API Gateway/ALB/Ingress chọn đúng chức năng, không lặp thừa.
- [ ] Gateway auth không thay app tenant/resource authorization.
- [ ] Public/internal routes và admin endpoints tách biệt.
- [ ] TLS certificates, secrets và credential rotation có owner/runbook.
- [ ] Service mesh/ASM không được bật chồng agent/rules mà thiếu tests.
- [ ] Traces/metrics có registry, gateway, app, dependency và business SLI.
- [ ] SLO đo user-facing request/transaction success, không chỉ MSE health.
- [ ] Errors 429/502/503 phân biệt source gateway và backend.
- [ ] Logs không lộ PII/secrets, metrics tránh labels high cardinality.
- [ ] Có alert Nacos errors/endpoint loss/config drift/canary regressions.
- [ ] RDS/cache/queue dependencies được monitor cùng service-to-service calls.
- [ ] Có incident runbook khi registry lỗi, gateway routing sai hoặc config push lỗi.
- [ ] Có DR topology, backup/config export và cross-Region reconciliation plan.
- [ ] MSE resources và policies có IaC/change audit, drift detection.
- [ ] Cost model có MSE, compute, network, observability, DB và on-call.
- [ ] Quotas/peak capacity và retry storms được test bằng synthetic load.
- [ ] Có staging tests trước khi nâng Nacos client/agent/JDK.
- [ ] Có decommission plan cho self-hosted registry/gateway nếu migrate.
- [ ] Không còn orphan test resources sau lab/release.

## 57. Câu hỏi ôn tập

1. Alibaba Cloud MSE khác Spring Cloud Alibaba ở điểm nào?
2. Ba nhóm năng lực MSE là gì? Chúng có chung billing/capability không?
3. MSE Nacos Registry khác MSE Gateway thế nào?
4. MSE Governance thay Spring Boot app deployment được không?
5. Registry control plane và HTTP data plane khác nhau thế nào?
6. Nacos service name, instance và metadata có ý nghĩa gì?
7. Nacos namespace/group/Data ID khác nhau ra sao?
8. Vì sao namespace không tự là security boundary?
9. Điều gì xảy ra nếu gọi endpoint được registry trả nhưng IP không reachable?
10. Khi nào Kubernetes Service/DNS đủ thay Nacos?
11. Khi nào nên dùng managed Nacos thay self-hosted?
12. SCA starter kết nối được Nacos self-hosted hay chỉ MSE?
13. Vì sao phải pin Boot/Cloud/SCA/Nacos/JDK compatibility matrix?
14. Dynamic config refresh có bảo đảm mọi property cập nhật live không?
15. MSE Governance và Sentinel library có luôn tương đương không?
16. Canary theo header có thể bị client abuse như thế nào?
17. Full-link gray routing cần điều kiện gì?
18. Rate limiting per-QPS khác concurrency limiting?
19. Circuit breaker giúp gì và có thể gây lỗi gì nếu cấu hình sai?
20. Vì sao retry ở gateway, service client và DB driver có thể gây storm?
21. Tại sao cần business idempotency cho reserve inventory?
22. MSE Gateway khác API Gateway, ALB và ACK Ingress ở mức nào?
23. Service mesh/ASM có thể trùng chức năng với MSE Governance không?
24. SAE, EDAS, ACK và ECS khác nhau về deployment responsibility?
25. Vì sao dùng EDAS + MSE cần xác định policy owner?
26. Managed MSE có nghĩa không cần DR hoặc IAM review không?
27. Vì sao không chọn Registry SKU theo số services duy nhất?
28. Nacos registration storm xảy ra khi nào?
29. Config wrong namespace có thể gây failure chain thế nào?
30. Làm sao kiểm chứng caller thật sau khi registry phục hồi?
31. Khi migrate Nacos từng service, nguyên nhân split-brain là gì?
32. Khi nào có thể decommission registry cũ?
33. Vì sao shadow traffic với POST payment nguy hiểm?
34. MSE resource metrics có thể xanh trong khi business SLO fail không?
35. SLO nào quan trọng với gateway, service discovery và business API?
36. Làm sao thiết kế config rollback sau dynamic refresh?
37. Vì sao không nên dùng wildcard RAM policy để sửa lỗi tạm?
38. MSE cost và TCO self-hosted nên tính những khoản nào?
39. Trong 40 services có 800 peak instances, cần kiểm tra thêm gì ngoài count?
40. Những bằng chứng nào đủ để quyết định production readiness?

## 58. Đồ án tổng hợp: nền tảng Spring Cloud Alibaba với MSE

**Bối cảnh:** một hệ thống thương mại điện tử có 20 Spring Boot apps, 3 ứng dụng chạy ECS legacy và số còn lại chạy ACK. RDS MySQL lưu orders; Tair/Redis lưu cache, RocketMQ/EventBridge xử lý events, OSS lưu invoices. Nhóm muốn bỏ Nacos self-hosted và bớt vận hành Spring Cloud Gateway nhưng vẫn giữ SLO 99,9%.

### 58.1. Yêu cầu

1. Lập danh sách services, namespaces, groups, Data IDs, current SDK/framework versions.
2. So hai kiến trúc: ACK/K8s-native versus managed MSE Nacos.
3. Quyết định cách các ECS services tìm/đăng ký Spring services trong ACK.
4. Vẽ VPC/network path qua gateway, services, Nacos, RDS, OSS và MQ.
5. Thiết kế registry namespace/group/identity và config ownership.
6. Tạo release-train compatibility matrix Boot/Cloud/SCA/Nacos/JDK.
7. Mô tả Spring Boot discovery client và Feign routing.
8. Đưa ra config strategy không chứa DB password plain text.
9. Thiết kế gateway north–south auth/routing và app tenant authorization.
10. So sánh MSE Gateway với self-managed Spring Cloud Gateway/ALB.
11. Chọn traffic governance layer cho canary/rate limiting/circuit breaking.
12. Giải thích retry/idempotency design của `ReserveInventory`.
13. Thiết kế canary v1/v2 có DB/schema compatibility.
14. Lập migration Nacos self-hosted → managed với dual-discovery bridge hoặc dependency grouping.
15. Xây plan tránh split-brain khi chuyển caller/callee.
16. Viết failure tests khi Nacos unavailable và khi config namespace sai.
17. Xây dashboard business SLO, registry errors, gateway p95/5xx và RDS.
18. Viết IAM/credential rotation/TLS và audit checklist.
19. Lập DR plan gồm MSE, ứng dụng, RDS, RocketMQ/EventBridge và OSS (chọn messaging thực sự được sử dụng, không thêm broker không cần thiết).
20. Tính managed cost, gateway traffic, compute, logs và ops TCO.
21. Chọn một kiến trúc cuối và nói rõ vì sao không chọn các lựa chọn còn lại.
22. Đề xuất rollout/review/rollback và decommission self-hosted components.

### 58.2. Bằng chứng nộp

- Sơ đồ kiến trúc và network/security boundaries.
- Bảng quyết định có trọng số về functionality/compatibility/SLO/cost.
- Repository configuration mẫu và version matrix.
- Rule ownership và config change approval.
- Service discovery + canary + failure test logs.
- Business/user-facing SLI, alerts và runbook.
- Migration/checkpoint/rollback và DR test results.
- Dự toán TCO có assumptions, không chép giá sản phẩm chưa kiểm chứng.

### 58.3. Tiêu chí đạt

Một phương án được coi đạt khi:

- Services có thể scale/change instances mà không hardcode IP.
- Registry/config access và app tenants được phân quyền đúng.
- Spring Cloud Alibaba client hoạt động với managed Nacos engine đã chọn.
- Gateway và governance không có policy conflicts gây retry storm.
- Canary không phá API/DB compatibility và có thể rollback.
- Giai đoạn migration không làm mất khả năng discover callers/callees.
- Có SLO end-to-end, alert và runbook cho control-plane failure.
- Chi phí tính cả managed MSE, compute, network, observability và DR.
- Bằng chứng staging/failure tests đủ để review trước production.

## 59. Tài liệu chính thức cần đối chiếu

Trước khi triển khai thật, xác minh theo **Alibaba Cloud Region, MSE product/edition/engine version, Spring Cloud Alibaba release train, SDK/JDK và pricing model**:

- **Alibaba Cloud Microservices Engine (MSE) — Overview/Products:** phân biệt registry/configuration, governance và cloud-native gateway.
- **Alibaba Cloud MSE Nacos/Registry & Configuration:** engine versions, namespaces/groups/Data IDs, service discovery, client protocol, authentication, endpoint/port và capacity quotas.
- **Alibaba Cloud MSE Microservices Governance:** supported Java/Dubbo/Spring Cloud frameworks, agent delivery, traffic protection, canary/gray release, metrics và change/rollback.
- **Alibaba Cloud MSE Cloud-native Gateway:** supported services/protocols, route patterns, auth, TLS, canary, rate limiting, HA, quotas và billing.
- **Alibaba Cloud Serverless Application Engine (SAE):** Spring Boot deployments, autoscaling, managed service integrations, monitoring và pricing.
- **Alibaba Cloud Enterprise Distributed Application Service (EDAS):** application management, Spring/Dubbo integrations, governance và pricing.
- **Alibaba Cloud Container Service for Kubernetes (ACK):** cluster networking, Kubernetes Service/Ingress/Gateway API, readiness, pod lifecycle, HPA và RAM integration.
- **Alibaba Cloud Application Real-Time Monitoring Service (ARMS), CloudMonitor, Simple Log Service (SLS):** application traces, metrics, dashboards, alerts, cost/retention.
- **Alibaba Cloud RAM, VPC, KMS/Secrets Manager, WAF/ALB/API Gateway:** least privilege, private networking, TLS, secure secrets, edge access và routing.
- **Spring Cloud Alibaba official compatibility matrix:** Spring Boot/Spring Cloud/SCA/JDK/Nacos versions, Nacos Config import/bootstrap semantics và starter artifacts.
- **Nacos official documentation:** registration, client subscriptions, namespaces/groups, configuration refresh, ACL/auth/cluster internals.
- **Spring Framework/Spring Cloud:** OpenFeign, Spring Cloud LoadBalancer, Spring Cloud Gateway, configuration lifecycle và Resilience4j/Sentinel integrations.
- **Kubernetes official documentation:** Service/DNS, EndpointSlices, readiness/liveness, rollout/drain, ConfigMaps/Secrets và network policies.
- **SRE practices:** SLO/error budgets, resilience testing, versioned config management, incident response và DR exercises.

**Nguyên tắc cuối cùng:** **MSE là một tập khả năng quản lý microservices, không phải tên thay thế cho Spring Cloud Alibaba hoặc nơi ứng dụng tự chạy.** Chọn managed Nacos khi bài toán discovery/config và gánh nặng vận hành biện minh được; dùng governance/gateway khi có yêu cầu traffic controls rõ; chọn SAE/EDAS/ACK/ECS theo compute và mô hình vận hành. Dù dùng managed service, đội kỹ thuật vẫn phải bảo đảm **ứng dụng tương thích, IAM/VPC đúng, config thay đổi an toàn, circuit/retry không gây lỗi nghiệp vụ, business SLO được đo và có phương án phục hồi có kiểm chứng**.


