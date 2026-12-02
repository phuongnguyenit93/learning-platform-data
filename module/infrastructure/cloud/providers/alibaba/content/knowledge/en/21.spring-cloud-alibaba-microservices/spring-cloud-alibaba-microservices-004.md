# Nacos cho service discovery và đăng ký instance trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tại sao kiến trúc **microservices** cần **service registration** và **service discovery** thay vì ghi cứng IP/port của các ứng dụng Spring Boot.
2. Phân biệt **Nacos server**, **Nacos client**, **registry**, **provider**, **consumer**, **Spring Cloud LoadBalancer** và **API gateway** trong đường đi một yêu cầu.
3. Mô tả đúng mô hình **namespace → group → service → cluster → instance**, cùng các thuộc tính IP, port, ephemeral, healthy, enabled, weight và metadata.
4. Hiểu vòng đời instance: **register → duy trì kết nối/heartbeat → nhận thay đổi → deregister/expire**, và hệ quả đối với downtime hoặc quá trình scale trên ECS/ACK.
5. Tạo và dùng **Microservices Engine (MSE) Nacos** trên Alibaba Cloud hoặc Nacos tự quản lý trong lab, kiểm tra **Region, VPC, vSwitch, endpoint 8848 và gRPC 9848** theo phiên bản.
6. Cấu hình cặp **Spring Boot provider/consumer** bằng **Spring Cloud Alibaba Nacos Discovery** và gọi nhau bằng **logical service name** với Spring Cloud LoadBalancer.
7. Phân biệt **registry health** với application readiness, chọn chiến lược graceful shutdown, timeout/retry, metadata/cluster routing và phòng ngừa sử dụng stale endpoints.
8. Thiết kế **namespace/Group cách ly môi trường**, RAM và Nacos authentication, bảo vệ secrets/TLS và đánh giá chi phí/HA của MSE.
9. Chẩn đoán **service không đăng ký được, instance không được phát hiện, sai IP, 503 No instances available, gRPC lỗi hoặc service có trạng thái Unhealthy**.
10. Thực hành rollout nhiều instances, failure injection an toàn trên môi trường lab, đo propagation/deregistration và quan sát trên **MSE console, CloudMonitor, SLS/ARMS**.

## 1. Bối cảnh: Nacos giải quyết vấn đề nào?

Trong phạm vi module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Spring Boot trên hạ tầng Alibaba Cloud: ECS, Container Service for Kubernetes (**ACK**), VPC, RDS, OSS, cache, message queues, monitoring, bảo mật và tối ưu chi phí. Khi ứng dụng được tách thành nhiều microservices, số lượng instance không còn cố định.

Ví dụ hệ thống thương mại điện tử:

- **order-service** nhận đơn hàng và gọi **inventory-service** để kiểm tra tồn kho.
- **inventory-service** có thể chạy **3 pods trên ACK** hoặc **3 tiến trình trên ECS**.
- Khi nâng cấp hoặc autoscaling, các Pod IP và port có thể thay đổi.
- **payment-service** và **shipping-service** cũng có nhiều instances, chịu lỗi hoặc triển khai riêng.
- **Spring Cloud Gateway hoặc MSE Cloud-native Gateway** có thể làm điểm truy cập chung, nhưng không thay cơ chế discovery bên trong mọi trường hợp.

Nếu order-service ghi cứng **http://10.0.1.12:8081**, khi instance đó chết hoặc Pod bị tạo lại với IP khác, lời gọi lỗi dù còn các instances khỏe.

**Nacos** giữ danh sách **service names → các instances hiện có** và gửi thay đổi tới clients đang subscribe. Consumer sử dụng một load balancer/client library để chọn địa chỉ instance còn khả dụng khi cần gọi nghiệp vụ.

~~~mermaid
flowchart LR
  U["Client HTTP"] --> G["ALB / API Gateway"]
  G --> O["order-service Pod A"]
  G --> O2["order-service Pod B"]
  subgraph MSE["MSE Nacos Registry"]
    R["inventory-service: 3 instances"]
  end
  subgraph ACK["ACK / ECS VPC"]
    I1["inventory Pod 1: 10.0.1.21:8081"]
    I2["inventory Pod 2: 10.0.2.22:8081"]
    I3["inventory Pod 3: 10.0.3.23:8081"]
  end
  I1 -. "Register / health" .-> R
  I2 -. "Register / health" .-> R
  I3 -. "Register / health" .-> R
  R -. "Discovery / updates" .-> O
  R -. "Discovery / updates" .-> O2
  O -->|"Selected IP:port, business HTTP"| I2
~~~

**Quan trọng:** Trong mô hình Nacos client-side discovery, **business traffic không đi qua Nacos server**. Registry là control plane để đăng ký và lấy endpoint; cuộc gọi HTTP/gRPC thực tế đi trực tiếp từ consumer tới provider (hoặc qua gateway/proxy nếu kiến trúc lựa chọn). Do đó registry khỏe không đồng nghĩa business network thông.

### 1.1. Định nghĩa cốt lõi

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Service** | Tên logic của một chức năng | inventory-service |
| **Provider** | Instance công bố dịch vụ | Spring Boot inventory Pod |
| **Consumer** | Ứng dụng gọi dịch vụ theo service name | order-service |
| **Registry** | Nơi quản lý tên dịch vụ và instances | MSE Nacos |
| **Service registration** | Provider gửi identity/IP/port/metadata tới registry | 10.0.1.21:8081 đăng ký |
| **Service discovery** | Consumer lấy/cập nhật danh sách providers | Query inventory-service |
| **Load balancer** | Thành phần chọn instance từ danh sách | Spring Cloud LoadBalancer |
| **API gateway** | Xác thực, route, policy ở entry point | Spring Cloud Gateway/MSE Gateway |
| **Health state** | Trạng thái instance đủ điều kiện khám phá | healthy/unhealthy |
| **Instance cache** | Danh sách providers lưu tại client | Nacos client/service supplier |

### 1.2. Vì sao không chỉ dùng DNS?

DNS trả hostname → địa chỉ; với microservices tự động mở rộng, DNS caching và TTL có thể không đủ linh hoạt để nhận metadata, cluster/weight, health và các thay đổi liên tục. Registry hỗ trợ **subscription/push changes** và service-level discovery.

Tuy nhiên, trên Kubernetes, **Kubernetes Service + CoreDNS** cũng cung cấp discovery/load balancing dựa trên cluster networking. Nacos không phải thành phần bắt buộc cho mọi ứng dụng ACK. Chọn Nacos khi cần **Spring Cloud Alibaba ecosystem, registry dùng chung ECS/ACK/SAE, namespace/group governance, metadata, MSE microservice governance**; không dựng hai registry chỉ vì thấy hướng dẫn của hai nền tảng.

### 1.3. Nacos làm hai việc khác nhau

| Chức năng Nacos | Dùng cho | Tài nguyên/chức năng tách biệt |
| --- | --- | --- |
| **Naming/Service Discovery** | Provider registration, service subscriptions, instances | Nacos Discovery starter / naming |
| **Configuration Center** | Quản lý cấu hình ứng dụng, dataId/group/namespace | Nacos Config starter / spring.config.import |

Một Nacos instance có thể phục vụ cả hai chức năng tùy edition/thiết kế, nhưng **đăng ký service không tự đồng nghĩa lấy cấu hình từ Nacos**. Bài này tập trung **service discovery và đăng ký instance**; Config Center chỉ được nhắc tới để tránh nhầm.

## 2. Nacos trong kiến trúc Spring Cloud Alibaba và Alibaba Cloud

### 2.1. Các thành phần trong luồng gọi service

~~~mermaid
sequenceDiagram
  participant P as Inventory Provider
  participant N as Nacos Server / MSE
  participant C as Order Consumer
  participant L as Spring Cloud LoadBalancer
  P->>N: Register inventory-service, IP:port, group, metadata
  C->>N: Subscribe / discover inventory-service
  N-->>C: Instances A, B, C and updates
  C->>L: Resolve http://inventory-service/api/stock
  L-->>C: Select healthy/reachable candidate B
  C->>P: HTTP to selected provider address
  P-->>C: Response
  Note over C,N: Nacos does not proxy business HTTP traffic
~~~

Thành phần đăng ký/xác minh:

1. **Spring Cloud Alibaba Nacos Discovery starter** kích hoạt Nacos discovery integration trong Spring Boot.
2. **spring.application.name** định danh service, ví dụ inventory-service.
3. **spring.cloud.nacos.discovery.server-addr** trỏ tới registry.
4. **Nacos client** dùng network connection/heartbeat để duy trì ephemeral registration và subscribe changes.
5. **DiscoveryClient/ServiceInstanceListSupplier** cung cấp các instances cho ứng dụng.
6. **Spring Cloud LoadBalancer** chọn một instance để gọi bằng logical host.
7. HTTP client, circuit breaker, retry và timeout xử lý đường truyền/đáp ứng nghiệp vụ.

**Service registration không cung cấp resilience toàn bộ.** Nếu RDS bị nghẽn, inventory-service dù healthy vẫn có thể trả HTTP 500. Cần Actuator readiness, timeouts, bulkhead, circuit breaker và giám sát riêng.

### 2.2. Ba lựa chọn đặt Nacos

| Lựa chọn | Ưu điểm | Vận hành cần chịu trách nhiệm |
| --- | --- | --- |
| **MSE Nacos managed** | Alibaba Cloud quản lý registry nodes, nâng cấp, console và giám sát theo edition | Chọn Region/VPC/edition, quyền/endpoint, quota, billing, rollout SDK |
| **Nacos tự triển khai ECS/ACK** | Chủ động cấu hình, lab/offline dễ thử | Nâng cấp cluster, database persistence, multi-node HA, backup và security |
| **Không dùng Nacos, Kubernetes Service/DNS** | Ít thành phần hơn cho pure ACK | Route/service networking, endpoints health, observability theo K8s |

**MSE** là lựa chọn Alibaba Cloud khi muốn managed Nacos. Không được hiểu việc dùng Nacos open source local trên laptop đồng nghĩa tài khoản đã có MSE instance hoặc được hưởng SLA production.

### 2.3. MSE các edition và HA

Theo tài liệu Microservices Engine 2026:

- **Developer Edition** thường là **single node**, hướng đến phát triển/thử nghiệm, **không dành cho production**.
- **Professional Edition** sử dụng **từ ba nodes** để đáp ứng HA cho hệ thống production; chọn cấu hình và benchmark theo số connections/QPS/TPS.
- Tài liệu mới còn mô tả **Enterprise Edition**, bao gồm các khả năng phù hợp Nacos 3.x và mức hỗ trợ riêng. **Edition khả dụng thay đổi theo Region/engine version và trang mua hàng**.
- Không tự giả định SLA/HA của một edition áp dụng cho instance khác; kiểm tra SKU và điều khoản hiện hành.

**Đơn vị capacity của registry không phải request business/s.** MSE Nacos QPS là truy vấn discovery/config protocol; actual HTTP order throughput đi qua ALB/Gateway/ECS/ACK/RDS.

### 2.4. Điểm khác với MSE Cloud-native Gateway

- **MSE Nacos registry** lưu/đẩy **service instances**.
- **MSE Cloud-native Gateway** có thể **import các services từ Nacos, ACK hoặc nguồn khác** để thực hiện routing ngoài/giữa ứng dụng theo thiết kế.
- **Spring Cloud LoadBalancer** có thể thực hiện client-side selection bên trong service-to-service call.
- **ALB/SLB** xử lý cân bằng tải từ client vào gateway/services.

Một request có thể đi **ALB → Gateway → order-service → LoadBalancer → inventory-service**. Nacos không thay thế ALB, gateway, authentication, WAF hay DNS công khai.

### 2.5. Service discovery và configuration management không trộn client settings

Ví dụ thuộc **discovery**:

~~~yaml
spring:
  application:
    name: inventory-service
  cloud:
    nacos:
      discovery:
        server-addr: 10.10.0.15:8848
~~~

Nếu muốn dùng **Nacos Config**, cần thêm starter và khai báo **spring.config.import** theo phiên bản Spring Cloud Alibaba, chứ không thể kỳ vọng file configuration trong Nacos tự được tải chỉ vì có discovery starter.

Đặc biệt **Spring Cloud Alibaba 2025.1.x đã bỏ cơ chế Spring Cloud Bootstrap cho Nacos**, và từ **2023.0.1.3** tài liệu đề xuất cơ chế **spring.config.import** thay cho nhiều cách cấu hình cũ. Không copy bootstrap.yml từ tutorial Spring Boot 2.x vào nhánh mới mà chưa kiểm tra compatibility.

## 3. Mô hình namespace → group → service → cluster → instance

### 3.1. Service identity là bộ ba, không chỉ là tên

Trong Nacos, các phạm vi định danh:

~~~text
Namespace = shop-prod (ID riêng)
  └── Group = ORDER_PLATFORM
       └── Service = inventory-service
            ├── Cluster = az-a
            │   ├── Instance 10.0.1.21:8081
            │   └── Instance 10.0.1.22:8081
            └── Cluster = az-b
                └── Instance 10.0.2.31:8081
~~~

**Namespace, group và service name** xác định đơn vị discovery; **cluster** phân nhóm instances bên trong service (ví dụ AZ, datacenter hoặc topology). **Instance** là một endpoint cụ thể.

| Thuộc tính | Mục đích | Lưu ý |
| --- | --- | --- |
| **namespaceId** | Cách ly logically các môi trường/tenants | Dùng **ID** chứ không nhầm display name |
| **groupName** | Phân chia services cùng namespace | Default là **DEFAULT_GROUP** |
| **serviceName** | Logical name mà consumer tìm | Thường lấy **spring.application.name** |
| **clusterName** | Nhóm providers theo AZ/đơn vị triển khai | Default **DEFAULT** |
| **ip** | Địa chỉ provider được publish | Phải reachable từ consumer |
| **port** | Port business service lắng nghe | Không phải port Nacos 8848 |
| **metadata** | Nhãn version/zone/protocol/owner | Không chứa token/PII |
| **weight** | Trọng số instance | Chỉ hiệu quả nếu load-balancing policy dùng nó |
| **enabled** | Instance cho phép nhận traffic/discovery | Kiểm tra theo SDK/console |
| **healthy** | Health state của registry | Không chứng minh mọi endpoint HTTP thành công |
| **ephemeral** | Instance tạm thời theo client lifecycle | Phổ biến cho app runtime |

Theo Nacos docs, namespace mặc định là **public**, group mặc định **DEFAULT_GROUP**, cluster mặc định **DEFAULT**. Với **Spring Cloud Alibaba 2025.0.x** khi dùng namespace public/empty namespace ID, tài liệu yêu cầu kiểm tra Nacos Server **3.x**; không dựa trên thói quen 2.x cũ.

### 3.2. Namespace ID khác tên hiển thị

Trong MSE console:

~~~text
Namespace Display Name: shop-production
Namespace ID:           9e7f...-lab-example
~~~

Client phải cấu hình **namespace ID thực** (và chỉ dùng placeholder trên giấy). Không điền namespace display name nếu API yêu cầu ID. Nếu provider đăng ký vào namespace production nhưng consumer trỏ **public**, consumer có thể thấy **0 instance** dù hai bên kết nối thành công cùng registry.

### 3.3. Group ngăn nhầm service, không tự thay IAM

Hai teams có thể cùng đặt **inventory-service**:

~~~text
shop-prod / ORDER_PLATFORM / inventory-service
shop-prod / LEGACY_PLATFORM / inventory-service
~~~

Consumer phải chọn đúng group, nếu không sẽ tìm nhầm service hoặc trả 503. Tuy nhiên **logical separation bằng namespace/group không mặc nhiên là bảo đảm mạng hay quyền truy cập**. Cần MSE auth/RAM, VPC, database grants và app security.

### 3.4. Cluster là topology label, không phải một MSE registry node

Các instances thuộc cùng service có thể phân cluster **az-a** và **az-b**:

- Ưu tiên local AZ giúp giảm cross-zone traffic/latency khi routing policy hỗ trợ.
- Có thể failover sang cluster khác nếu local providers không còn khả dụng theo business tolerance.
- Không có nghĩa Nacos tự ép tất cả consumer HTTP calls ở AZ A tới cluster az-a; cần discovery/load-balancer/traffic governance policy hỗ trợ.
- **Cluster của service** không phải **node cluster của Nacos server**. Hai khái niệm hoàn toàn khác.

### 3.5. Weight, metadata và routing thực tế

Trong MSE console, instance weight là một thuộc tính được lưu cùng provider, giúp thiết kế canary/traffic steering. Nhưng:

**Không suy rằng sửa weight trong Nacos console làm Spring Cloud LoadBalancer mặc định lập tức chia HTTP requests theo đúng tỷ lệ.** Tùy bản Spring Cloud Alibaba và load-balancing implementation, default có thể là round-robin hoặc một strategy khác **không đọc weight**. Muốn weighted routing phải xác nhận **Nacos-aware rule/weighted supplier/MSE governance** thực sự có hiệu lực rồi đo lưu lượng.

Metadata hữu ích:

~~~yaml
version: "v2"
zone: "az-a"
protocol: "http"
owner: "inventory-team"
environment: "prod"
~~~

Không lưu DB credentials, API tokens, thông tin khách hàng hoặc dynamic data lớn trong metadata; MSE có quota về tổng độ dài metadata.

## 4. Vòng đời registration, health và deregistration

### 4.1. Ephemeral instance: trường hợp phổ biến với Spring Boot

Khi một provider Spring Boot được khởi động:

1. Khởi tạo Spring application context và web server theo lifecycle của phiên bản framework.
2. Nacos discovery client kết nối registry và đăng ký **service identity + IP + port + metadata**.
3. Nacos đưa instance vào danh sách providers khi đáp ứng quy tắc đăng ký và trạng thái hiện hành.
4. Consumers subscribe tới service nhận danh sách hoặc cập nhật mới qua cơ chế client/server.
5. Khi provider scale-down/stop, SDK chủ động **deregister** nếu shutdown bình thường; nếu đứt kết nối hoặc process chết, Nacos tự xử lý sự mất hiện diện theo cơ chế client/timeout.

~~~mermaid
stateDiagram-v2
  [*] --> Starting
  Starting --> Registered: Client registers
  Registered --> Discoverable: Active / healthy per registry rules
  Discoverable --> Draining: Graceful shutdown begins
  Draining --> Deregistered: Unregister and drain
  Deregistered --> [*]
  Discoverable --> Disconnected: Pod crash / network loss
  Disconnected --> Discoverable: Reconnect + re-register
  Disconnected --> Expired: Lifecycle expiration / cleanup
  Expired --> [*]
~~~

**Không có một thời gian cố định áp dụng cho mọi Nacos deployment** để loại instance chết. Nacos phiên bản 1.x/2.x/3.x, ephemeral/persistent, gRPC connection, server-side settings và MSE managed behavior khác nhau.

### 4.2. Nacos 1.x và Nacos 2.x/3.x có khác biệt quan trọng

| Kiểu client/instance | Cách duy trì sự hiện diện | Hậu quả |
| --- | --- | --- |
| **Nacos client 1.x/HTTP legacy** | Heartbeat/renewal định kỳ với registry cho ephemeral instance | Timeout sau nhiều missed heartbeats theo chính sách server |
| **Nacos client 2.x/3.x với gRPC** | Kết nối dài với server; ephemeral instances gắn với connection lifecycle | Kết nối ngắt, reconnect và re-register/redo theo SDK |
| **Persistent instance** | State được server/management API duy trì | Không tự biến mất chỉ vì một app process chết |

Theo **Nacos Instance Lifecycle**, gRPC client khi reconnect sẽ khôi phục service subscriptions/registrations từ redo data của SDK. Với persistent instances, server sử dụng persistence path/snapshot; không dùng persistent instances như “ephemeral nhưng tắt health check”.

**Một service không nên trộn ephemeral và persistent instances cùng identity** khi engine version đặt loại service ở cấp service. Nếu cần đổi loại, phải thiết kế migration/định danh riêng, không sửa bừa tham số ephemeral trên một vài Pods.

### 4.3. Healthy, enabled và readiness là ba ý khác

| Trạng thái | Quyết định ở đâu | Có ý nghĩa gì? |
| --- | --- | --- |
| **healthy** | Registry health/connection/heartbeat hoặc cơ chế được cấu hình | Nacos đánh giá provider còn hiện diện/đủ điều kiện |
| **enabled/online** | Nacos console/management | Instance có được cho phép cung cấp service theo policy |
| **readiness** | Spring Boot Actuator/Kubernetes probe/MSE governance | Ứng dụng đã sẵn sàng xử lý request nghiệp vụ |
| **liveness** | App/Kubernetes process health | Có cần restart tiến trình không |
| **business correctness** | API/RDS/đối soát nghiệp vụ | Request xử lý đúng hay chưa |

Một Pod có thể **Nacos healthy** vì gRPC kết nối vẫn sống, nhưng readiness=false vì đang warm cache hoặc RDS migration. Ngược lại Pod đã mất network với Nacos có thể vẫn xử lý HTTP trực tiếp, nhưng consumer mới không còn thấy nó.

**Không dùng Nacos healthy làm thay thế tất cả health checks của Spring Boot và ACK.**

### 4.4. MSE Nacos timeout bị quản lý bởi server

Trong tài liệu **MSE Manage services (2026)**, **service heartbeat timeout và offline criteria** được MSE Nacos quyết định bằng server-side parameters cố định; người dùng không thể tùy chỉnh mọi ngưỡng timeout từ console như Nacos tự quản lý.

Để giảm traffic loss do stale providers:

- Có thể chủ động **đưa instance Offline/giảm weight** bằng chức năng quản lý nếu phù hợp phiên bản, đồng thời yêu cầu load-balancer nhận thay đổi.
- Thiết kế **graceful shutdown**: loại khỏi routing trước khi đóng socket, drain requests đang chạy.
- Dùng **Spring Boot readiness** và MSE Microservices Governance nếu đã tích hợp và tương thích.
- Đảm bảo request timeout/circuit breaker không giữ gọi endpoint chết vô hạn.
- Xem **Push track** để xác định thay đổi có tới consumers không.

MSE có chức năng **Graceful Start/Shutdown** nâng cao khi kích hoạt Microservices Governance cho apps đủ điều kiện (ví dụ Spring MVC/WebFlux trên ACK); tính năng này **không tự được kích hoạt chỉ vì dùng MSE Nacos registry**.

### 4.5. Graceful shutdown ngăn stale routing

Một quy trình lý tưởng khi scale-in hoặc deploy version mới:

~~~mermaid
sequenceDiagram
  participant K as ACK/Operator
  participant P as Provider
  participant N as Nacos
  participant C as Consumer
  K->>P: SIGTERM / preStop
  P->>P: Stop accepting new requests
  P->>N: Deregister / mark offline via supported integration
  N-->>C: Instance list update
  P->>P: Drain in-flight transactions
  P-->>K: Exit after grace period
~~~

Trên Kubernetes, **preStop** và **terminationGracePeriodSeconds** hỗ trợ lập kế hoạch drain, nhưng không cam kết tất cả Nacos clients nhận update ngay. Thực tế cần tính **registry push propagation + client cache + network requests đang chạy**. Không thiết lập preStop sleep 1 giây rồi khẳng định không có 503.

Với Spring Boot:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**Đây là cấu hình Spring Boot lifecycle/probes**, không phải lệnh tự động deregister Nacos trong mọi SDK. Cần kiểm tra starter integration và quá trình shutdown thực tế; MSE Microservices Governance có chức năng graceful riêng nếu đã enable.

### 4.6. Empty push protection: tăng availability nhưng có mặt trái

Trong tình huống registry tạm thời đẩy danh sách providers **rỗng**, consumer có thể không gọi được bất kỳ instance nào. MSE Nacos có **empty-list protection**:

- Client Nacos version hỗ trợ có thể bật thuộc tính **namingPushEmptyProtection**.
- MSE Nacos server hỗ trợ parameter **forcePushEmptyProtectionForAllService** trên phiên bản tương ứng.
- Khi danh sách đột ngột rỗng, hệ thống có thể **giữ danh sách trước đó** để tránh outage hàng loạt.

Tuy nhiên **cache giữ danh sách cũ có thể chứa endpoints đã chết**. Empty push protection là một trade-off giữa **availability và tính chính xác của membership**, không phải giải pháp chữa tất cả lỗi 503. Cần giám sát stale targets, timeout/retry budget và push track. Không bật mù nếu yêu cầu security là phải loại một compromised instance khỏi routing ngay lập tức.

Ví dụ cấu hình **tùy chọn, phải kiểm tra compatibility Nacos client**:

~~~properties
# Chỉ bật khi đã hiểu tác động và kiểm tra bản client/MSE:
spring.cloud.nacos.discovery.namingPushEmptyProtection=true
~~~

### 4.7. Một câu hỏi quan trọng: registry chết thì business calls có chết ngay không?

Không nhất thiết. Một số consumers giữ **local cached list** và tiếp tục gọi providers đã biết trong khi tạm mất kết nối với registry. Tuy nhiên:

- **New instances** chưa được biết sẽ không được phát hiện.
- **Dead instances** có thể còn trong cache.
- Restart consumer lúc registry không truy cập được có thể không có đủ instance metadata.
- Client behavior **fail-fast, caching, empty protection** phụ thuộc version/config.

Do đó cần thiết kế **MSE production HA, client caching, retry/timeouts có giới hạn** và runbook registry outage; không xem local cache là phương án DR thay thế registry.

## 5. Phiên bản Spring Boot, Spring Cloud Alibaba và Nacos phải khớp

### 5.1. Tại sao không dùng ví dụ Maven cũ nguyên trạng?

Tài liệu MSE có một số ví dụ kết nối service registry dùng **Spring Boot 2.1.4.RELEASE + Spring Cloud Greenwich.SR1 + Spring Cloud Alibaba 2.1.1.RELEASE**. Đó là **ví dụ lịch sử**, không phải gợi ý chọn stack mới cho production năm 2026.

Spring Cloud Alibaba công bố **release train/BOM** tương ứng Spring Boot và Spring Cloud. Nếu chọn sai:

- ClassNotFoundException/NoSuchMethodError khi startup.
- Spring Context không khởi tạo được Nacos discovery.
- Bean/auto-configuration không tương thích.
- Nacos client/server gRPC protocol/authentication không khớp.
- Spring Cloud LoadBalancer không hoạt động do thiếu starter.

### 5.2. Ma trận tham chiếu được công bố

Theo **Spring Cloud Alibaba Release Notes – nhánh 2025.x**:

| Spring Cloud Alibaba | Spring Cloud | Spring Boot | Nacos component version trong BOM |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0/3.5.x** | **3.0.3** |
| **2025.1.0.0** | **2025.1.0** | **4.0.0/4.0.x** | **3.1.1** |

**Bảng lấy từ release notes, không phải cam kết rằng bất kỳ MSE server engine nào đều tương thích 100%.** Phải kiểm tra Nacos **server engine version** trong MSE, client protocol, Java runtime và driver; xác nhận các bản patch/stable mới nhất phù hợp trước triển khai.

Trong bài lab dưới đây, cố định **Spring Boot 3.5.0 / Spring Cloud 2025.0.0 / Spring Cloud Alibaba 2025.0.0.0** để đồng bộ ví dụ, thay vì trộn mã Boot 4 và Nacos 2.x.

### 5.3. Breaking changes cần nhớ

- Spring Cloud Alibaba **2025.1.x** chính thức **bỏ hỗ trợ Spring Cloud Bootstrap** trong Nacos module: không cấu hình qua bootstrap.yml như tài liệu cũ.
- **2023.0.1.3 trở lên** dùng **spring.config.import** cho Nacos Config thay vì shared-configs/extension-configs cũ.
- Với **2025.0.x**, khi dùng namespace **public** hoặc ID rỗng, tài liệu khuyến nghị/yêu cầu **Nacos server 3.x**.
- Từ **2025.0.x**, các **Nacos Config/Discovery HealthIndicator** mặc định được **tắt**. Nếu cần kiểm tra trạng thái kết nối registry trong Actuator, bật có chủ đích **spring.cloud.nacos.discovery.health-indicator.enabled=true**.
- **Không đưa Nacos connection status vào Kubernetes liveness probe**: nếu registry/network chập chờn, /actuator/health tổng hợp có thể chuyển DOWN và làm ACK restart hàng loạt các Pods dù process/logic vẫn khỏe. Dùng các endpoint liveness/readiness riêng và cân nhắc tách registry health thành metric/alert.
- Nacos Discovery client và Nacos Config client có thể là **hai connection paths**: nếu có cả hai, tính capacity MSE phù hợp.

### 5.4. Maven BOM cho một Spring Boot 3.5 service

~~~xml
<!-- pom.xml: cấu trúc Maven module LAB với versions ghép đúng release train.
     Thay java/version theo ma trận được phê duyệt khi triển khai thật. -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.shop</groupId>
  <artifactId>inventory-service</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <properties>
    <java.version>21</java.version>
    <spring-cloud.version>2025.0.0</spring-cloud.version>
    <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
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
  </dependencies>
</project>
~~~

Với **order-service consumer**, giữ nguyên BOM và thêm:

~~~xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-loadbalancer</artifactId>
</dependency>
~~~

**Không tự gắn version riêng vào Nacos starter** khi đã import BOM, trừ khi đã kiểm tra dependency management và compatibility. Với Java 21 cần xác nhận build/runtime image phù hợp. Một bản JAR đã biên dịch cho Java 21 sẽ không chạy trên JVM 17.

### 5.5. Kiểm tra dependency resolution

Khi chạy thực tế trong lab, thực hiện:

~~~bash
# Tại Maven project của ứng dụng (không phải trong bước authoring này)
mvn -q dependency:tree
mvn -q -DskipTests package
java -version
~~~

Quan sát có **một phiên bản nacos-client** phù hợp, một Spring Cloud release train, và Spring Boot runtime nhất quán. Nếu BOM thay đổi, không nâng riêng Nacos client mà chưa test server protocol/auth, gRPC và startup.

## 6. MSE Nacos: tạo instance, chọn mạng và cấu hình bảo mật

### 6.1. Quy trình tạo MSE Nacos Registry

Trên **Alibaba Cloud MSE console** (chỉ thao tác với account/lab được phép):

1. Xác định **Region** nơi ECS/ACK/SAE apps hoạt động và yêu cầu DR.
2. Chuẩn bị **VPC và vSwitch**, đảm bảo IP capacity và network reachability.
3. Mở **Microservices Engine → Microservices Registry → Instances → Create Instance**.
4. Chọn **Nacos engine**, phiên bản được hỗ trợ cho SCA client đã chọn.
5. Chọn **Developer Edition** cho lab, **Professional/Enterprise** theo nhu cầu production và SKU khả dụng.
6. Chọn số nodes/spec theo expected Nacos connections, QPS, TPS, provider count.
7. Ưu tiên **VPC private access**. Public endpoint chỉ khi thực sự cần và đã có whitelist/auth/TLS.
8. Gắn **owner, environment, project, cost center**, thiết lập budget và access policies.
9. Khi instance sẵn sàng, lấy **Nacos private endpoint** và xác minh namespace.
10. Trong **Service Management → Services**, sau khi chạy apps mới thấy services/instances được đăng ký.

**Không đặt ứng dụng và MSE khác Region/VPC rồi mặc định chúng kết nối được.** Nếu dùng VPC peering/CEN/PrivateLink hoặc cross-network path phải kiểm tra routing, CIDR overlap và giới hạn sản phẩm.

### 6.2. Private endpoint vs public endpoint

| Thành phần | Khuyến nghị | Vì sao |
| --- | --- | --- |
| ECS/ACK apps cùng VPC | **MSE Nacos private endpoint** | Network isolation, latency và phí phù hợp |
| Laptop local development | Nacos lab local hoặc public endpoint được bảo vệ | Không cần mở production registry ra internet |
| Internet access | Chỉ bật public bandwidth + whitelist khi cần | Tăng attack surface và chi phí |
| Registry console | MSE enterprise console + RAM policies | Không công khai open-source console không auth |
| Credentials | Approved credential providers/secrets | Không dùng AccessKey gắn trong source |

Theo tài liệu MSE, public endpoint có thể chỉ được tạo khi cấu hình **public bandwidth > 0**; nếu sử dụng public endpoint, cần đưa các IP của app vào **whitelist**. Với private endpoint không dùng IP public của Pod làm địa chỉ service business.

### 6.3. 8848 và gRPC 9848 là hai đường kết nối khác nhau

Nacos 2.x/3.x client thường thiết lập gRPC connection tới server. Theo tài liệu MSE upgrade/troubleshooting:

- **8848**: endpoint Nacos dùng để cấu hình **server-addr** và các HTTP-style APIs.
- **9848**: gRPC client communication port thường được tính từ port 8848 theo Nacos client protocol.
- **9849**: thường liên quan tới giao tiếp nội bộ/server-side; không mặc định mở cho mọi app client.

**Đừng thay spring.cloud.nacos.discovery.server-addr sang :9848 để chữa lỗi.** Giữ configured server port **8848**; SDK tự tính gRPC port khi sử dụng protocol tương ứng. Kiểm tra endpoint/port thực theo MSE instance version/edition và network design; nếu port 9848 bị SG/firewall/Docker CIDR chặn, app có thể thấy “Client not connected, current status STARTING” dù 8848 thông.

### 6.4. Test network trên ECS/ACK Pod

Ví dụ kiểm tra trong **lab** (không gửi credentials qua URL công khai):

~~~bash
# Placeholder, thay bằng endpoint MSE thật được cấp phép
getent hosts mse-nacos-private.example.invalid

# Kiểm tra TCP từ chính Pod hoặc ECS consumer/provider
nc -vz mse-nacos-private.example.invalid 8848
nc -vz mse-nacos-private.example.invalid 9848
~~~

**nc** có thể chưa cài trong container; dùng công cụ mạng được duyệt cho debug, không cài tools lên production Pods bừa bãi. Một lần TCP connect thành công chưa chứng minh auth/namespace hoặc service publish thành công.

### 6.5. Docker bridge/CIDR overlap

Tài liệu MSE xử lý lỗi Nacos kết nối nêu trường hợp Docker bridge subnet **172.17.0.0/16** trùng với VPC subnet. Khi đó route có thể gửi traffic gRPC theo interface sai:

- So routing table trong Pod/node với private IP ranges của MSE endpoint.
- Kiểm tra Kubernetes CNI/Pod CIDR/service CIDR và VPC/vSwitch không overlap.
- Xác nhận SG/NACL và DNS resolver.
- Với ECS Docker bridge network, sửa **Docker bridge subnet** cần change approval vì có thể làm gián đoạn các containers khác.

Không tự sửa daemon.json và restart Docker trên node production theo một ví dụ troubleshooting; đánh giá toàn bộ workloads trước.

### 6.6. Sizing MSE registry theo connections, không theo orders/giây

Theo **MSE Estimate the capabilities of common instances (06/2026)**, ví dụ **Professional 3-node**:

| Instance specification | Security threshold connections (tham khảo) | Security threshold QPS (tham khảo) | Security threshold TPS (tham khảo) |
| --- | --- | --- | --- |
| **1 vCPU / 2 GiB** | 600 | 600 | 300 |
| **2 vCPU / 4 GiB** | 1.200 | 1.200 | 600 |
| **4 vCPU / 8 GiB** | 2.400 | 2.400 | 1.200 |

**Đây là số liệu tham chiếu cho MSE phiên bản/edition cụ thể, không nhân ba khi đã là benchmark cho 3 nodes.** Tài liệu nêu một Pod thường tạo **một registry connection**, nếu cùng dùng Config Center có thể cần **hai connections**. Khi vừa dùng registry vừa dùng config trên cùng MSE instance, cần xem rule giảm capacity hoặc tách registry/config instances.

Ví dụ 400 Pods dùng cả Naming và Config:

~~~text
Expected connections ≈ 400 Pods × 2 = 800 connections
Add headroom for rolling updates, probes, failover
Choose MSE specification by connection/QPS/TPS thresholds,
not by the application's HTTP orders per second.
~~~

Nên test churn khi ACK autoscale; số connection peak lúc rolling deployment có thể vượt số Pods steady-state.

## 7. Thực hành A: provider đăng ký vào Nacos

### 7.1. Điều kiện đầu vào

Cần một trong hai môi trường:

- **MSE Nacos lab trên Alibaba Cloud:** Region, VPC, namespace ID, endpoint đã tạo và app host có network permission.
- **Nacos server self-managed trong môi trường riêng:** địa chỉ tương thích Nacos 3.x, authentication được bảo vệ. Không dùng public/demo server ngẫu nhiên trên Internet cho dữ liệu thật.

Tạo một **namespace lab** có ID được ghi nhận và group **ORDER_PLATFORM**. Nếu chọn nhánh Spring Cloud Alibaba **2025.0.0.0**, ưu tiên Nacos 3.x tương thích theo release notes. Không tạo tài nguyên cloud có phí nếu chưa có budget và quyền.

Ví dụ các biến môi trường do người vận hành cấp:

~~~text
NACOS_SERVER_ADDR=mse-nacos-private.example.invalid:8848
NACOS_NAMESPACE_ID=namespace-id-created-in-console
~~~

**Đây là placeholder**, không phải MSE endpoint có thật. Với Nacos local, địa chỉ thường là 127.0.0.1:8848; phải bảo đảm consumer và provider thực sự truy cập được địa chỉ đó **từ nơi chúng chạy**. Trong Pod, 127.0.0.1 là chính Pod, không phải laptop hoặc MSE server.

### 7.2. Provider inventory-service

Tạo ứng dụng Maven có **pom.xml** ở mục 5.4, dùng Java 21 và Spring Boot 3.5.0/BOM 2025.0.0. Đặt mã nguồn:

~~~java
package com.example.shop.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
~~~

Một REST endpoint thử nghiệm, không cần kết nối RDS:

~~~java
package com.example.shop.inventory;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryController {
    @Value("${server.port}")
    private int port;

    @GetMapping("/api/stock/{sku}")
    public Map<String, Object> getStock(@PathVariable String sku) {
        // Dữ liệu giả để quan sát load distribution, không phải tồn kho thật.
        return Map.of(
            "sku", sku,
            "available", true,
            "quantity", 15,
            "providerPort", port
        );
    }
}
~~~

### 7.3. application.yml cho provider

~~~yaml
server:
  port: 18081
spring:
  application:
    name: inventory-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: ORDER_PLATFORM
        cluster-name: az-a
        metadata:
          owner: inventory-team
          environment: lab
          version: v1
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
~~~

Các key **server-addr, namespace, group, cluster-name** thuộc Spring Cloud Alibaba Nacos Discovery. Các biến **NACOS_SERVER_ADDR/NACOS_NAMESPACE_ID** phải có giá trị hợp lệ khi start, không commit secrets vào file.

**Đăng ký IP/port:** Mặc định Nacos Discovery chọn địa chỉ network interface và web server port theo môi trường. Trên ECS có nhiều NIC, container NAT, ACK Pod hoặc reverse proxy, địa chỉ mặc định đôi khi **không reachable từ consumer**. Chỉ đặt **spring.cloud.nacos.discovery.ip/port** bằng một địa chỉ **thực sự routable** khi đã xác minh network, không hardcode 127.0.0.1 hoặc node IP để chữa nhanh.

### 7.4. Khởi động hai instances cùng service name

Từ project Maven trên Linux/macOS hoặc shell tương đương, sau khi đặt các env vars:

~~~bash
mvn -DskipTests package

# Terminal A
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18081

# Terminal B
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18082
~~~

Trên một máy dev có hai instances, port khác nhau; Nacos đăng ký hai endpoints. Nếu có **một instance** dùng hostname/IP trùng nhưng port cũng trùng, server thứ hai không thể bind và sẽ không tạo instance mới đúng nghĩa.

**Không chạy hai tiến trình cùng thư mục với file lock riêng/chia sẻ session mà chưa kiểm tra**, và không giả định ports 18081/18082 tự mở qua Security Group. Với ECS/ACK, cần cấu hình inbound network chính xác để consumer gọi được.

### 7.5. Xem thông tin provider trong MSE console

Theo **MSE → Microservices Registry → Instances → Instance Details → Service Management → Services**:

1. Chọn **namespace đúng ID** đã cấu hình.
2. Tìm service name **inventory-service** với group **ORDER_PLATFORM**.
3. Chọn Service Details → **Provider**.
4. Kiểm tra **2 endpoints**, IP và port 18081/18082 (trên cùng dev host), cluster **az-a**, weight, enabled/healthy và metadata.
5. Nếu console hiển thị **1 instance** hoặc địa chỉ **127.0.0.1** không mong đợi, kiểm tra log Nacos client và network interface.
6. Nếu service đã tồn tại nhưng **0 providers**, kiểm tra cả trạng thái **Hide Empty Services** trên console và application startup logs.

**Nacos Console không tạo TCP listener thay cho ứng dụng.** Một instance được hiển thị vẫn cần Spring Boot thực sự listen trên published IP:port, firewall cho phép và endpoint trả response.

### 7.6. Kiểm tra provider trực tiếp

~~~bash
curl -sS http://localhost:18081/api/stock/SKU-001
curl -sS http://localhost:18082/api/stock/SKU-001
~~~

Kết quả minh họa:

~~~json
{
  "sku": "SKU-001",
  "available": true,
  "quantity": 15,
  "providerPort": 18081
}
~~~

**Direct HTTP pass** chỉ chứng minh provider sẵn sàng trên host local. Để kiểm thử discovery end-to-end, phải gọi qua consumer ở mục tiếp theo.

## 8. Thực hành B: consumer tìm provider qua service name

### 8.1. Tạo order-service với BOM đồng bộ

Tạo project Maven mới **order-service** với cùng parent/BOM:

- Spring Boot **3.5.0**, Java **21**.
- Spring Cloud **2025.0.0**.
- Spring Cloud Alibaba **2025.0.0.0**.
- Dependencies: **spring-boot-starter-web**, **spring-boot-starter-actuator**, **spring-cloud-starter-alibaba-nacos-discovery**, **spring-cloud-starter-loadbalancer**.

Không trộn một consumer Spring Boot 4 + Cloud 2025.1 với provider Boot 3.5 mà chưa kiểm tra API/schema; Nacos discovery có thể vẫn được, nhưng đây là hai compatibility surfaces khác nhau.

### 8.2. application.yml cho order-service

~~~yaml
server:
  port: 18090
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: ORDER_PLATFORM
        cluster-name: az-a
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

**Cả provider và consumer cần trùng MSE instance endpoint, namespace ID và group** nếu consumer muốn tìm inventory-service trong cùng phạm vi mặc định. Nacos cluster-name có thể khác giữa caller/provider tùy traffic rule, nhưng **sai namespace hoặc group** thường khiến service list rỗng.

### 8.3. Spring Boot main class

~~~java
package com.example.shop.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Thông thường Nacos Discovery starter tự đăng ký khi application context khởi động với auto-configuration. Tài liệu MSE lịch sử đôi khi viết **@EnableDiscoveryClient** rõ ràng; trong Spring Cloud mới annotation này thường không bắt buộc để autoconfiguration hoạt động. Nếu service không xuất hiện, không tự suy nguyên nhân là thiếu annotation: kiểm tra dependency, config, namespace và kết nối trước.

### 8.4. Khai báo LoadBalanced RestClient.Builder

~~~java
package com.example.shop.order;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class ClientConfiguration {
    @Bean
    @LoadBalanced
    RestClient.Builder loadBalancedRestClientBuilder() {
        return RestClient.builder();
    }
}
~~~

Theo **Spring Cloud Commons – RestClient as a LoadBalancer Client**, Bean **@LoadBalanced RestClient.Builder** dùng Spring Cloud LoadBalancer để thay logical host bằng instance endpoint thực. Nếu không thêm starter LoadBalancer, client có thể cố resolve hostname **inventory-service** bằng DNS thông thường và báo **UnknownHostException**, dù Nacos đã có services.

### 8.5. Consumer HTTP endpoint gọi inventory-service

~~~java
package com.example.shop.order;

import java.util.Map;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
public class OrderController {
    private final RestClient client;

    public OrderController(@LoadBalanced RestClient.Builder builder) {
        this.client = builder.build();
    }

    @GetMapping("/api/order-check/{sku}")
    public Map<?, ?> check(@PathVariable String sku) {
        return client.get()
            .uri("http://inventory-service/api/stock/{sku}", sku)
            .retrieve()
            .body(Map.class);
    }
}
~~~

**Lưu ý:** Với ứng dụng có cả **RestClient.Builder load-balanced** và **builder mặc định**, hãy sử dụng **@LoadBalanced qualifier** khi inject để tránh chọn nhầm builder không có load balancing.

Endpoint **http://inventory-service/...** là **logical service URI**, không phải public DNS domain. LoadBalancer chọn một instance rồi thay đổi host/port. **Không có request HTTP nào được chuyển tiếp qua Nacos registry**, dù Nacos cung cấp danh sách.

### 8.6. Gọi thử nhiều lần

~~~bash
mvn -DskipTests package
java -jar target/order-service-0.0.1-SNAPSHOT.jar

# Tại terminal khác, khi đã có inventory providers:
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/api/order-check/SKU-001
~~~

Quan sát **providerPort** có thể là **18081** hoặc **18082** nếu hai providers được discovery và load balancing đúng. **Không đòi kết quả xen kẽ đúng 1-2-1**: strategy, cache và request distribution cần đo thực tế.

### 8.7. Dùng DiscoveryClient để debug

Consumer có thể tiêm interface Spring Cloud **DiscoveryClient** để xem danh sách endpoints được client nhìn thấy:

~~~java
package com.example.shop.order;

import java.util.List;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DiscoveryDebugController {
    private final DiscoveryClient discoveryClient;

    public DiscoveryDebugController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/debug/inventory-instances")
    public List<String> instances() {
        List<ServiceInstance> instances =
            discoveryClient.getInstances("inventory-service");
        return instances.stream()
            .map(instance ->
                instance.getHost() + ":" + instance.getPort())
            .toList();
    }
}
~~~

**Chỉ bật debug endpoint trong môi trường lab hoặc bảo vệ chặt bằng Spring Security/network ACL.** Danh sách IP/port/metadata là thông tin hạ tầng nhạy cảm; không expose trực tiếp ra Internet.

Nếu endpoint debug thấy **hai instances** nhưng gọi qua LoadBalancer vẫn 503:

- Instance có IP không reachable không?
- Provider app có listen đúng port không?
- Cluster/service selection policy có lọc hết providers không?
- Spring Cloud LoadBalancer bean/starter có đúng không?
- Có client-side cache stale/health filters không?

### 8.8. Một lỗi thường gặp: dùng service name như public hostname

**http://inventory-service** chỉ hoạt động trong client đã được cấu hình **service discovery + LoadBalancer** hoặc trong Kubernetes DNS tương ứng. Gõ URL đó trên laptop không có Nacos client hoặc DNS entry sẽ không tìm được host. Nacos **không tự cài DNS record** cho mọi app hay máy người dùng.

## 9. Deployment ECS/ACK: IP đăng ký phải đi được từ consumer

### 9.1. ECS: nhiều NIC, private IP và firewall

Giả sử inventory-service chạy trên ECS trong VPC:

~~~text
ECS private IP: 10.0.1.21
App HTTP port: 8081
Nacos MSE endpoint: mse-nacos.private.example.invalid:8848
~~~

Kiểm tra:

1. Spring Boot **server.address** lắng nghe interface phù hợp (thường all interfaces, tùy app config).
2. Nacos published IP phải là **10.0.1.21** hoặc địa chỉ VPC mà consumer reach được.
3. Security Group của ECS cho phép ingress port **8081** từ các consumer security group/CIDR cần thiết.
4. App ECS outbound tới **MSE Nacos 8848/9848** và DNS resolution thông.
5. MSE auth/namespace group đúng.

Nếu provider đăng ký **127.0.0.1:8081**, consumer trên ECS khác sẽ cố gọi localhost **của chính consumer** và lỗi. Nếu provider đăng ký public IP dù intra-VPC đi được private IP, phải kiểm tra NAT/egress/security.

### 9.2. ACK: Pod IP, Kubernetes Service và Nacos

Trên ACK, mỗi Pod có thể có **Pod IP**, nhưng Pod IP chỉ reachable khi **CNI/VPC networking** cho phép. Những câu hỏi trước khi dùng Nacos:

- Provider có tự đăng ký **Pod IP hay Node IP**?
- Consumer đang chạy ở **cùng ACK cluster, VPC khác, ECS hay SAE**?
- Network Policy và SG có cho phép consumer gọi tới Pod IP:containerPort không?
- Pod IP có thay đổi khi scale/restart và instance cũ có deregister đúng không?
- K8s readiness có trùng thời điểm Nacos đăng ký service không?
- Có dùng **MSE Microservices Governance** hay chỉ dùng Nacos Discovery client?

**Không đăng ký Node IP + containerPort mặc định cho tất cả Pods**: Node IP không tự forward vào đúng Pod port nếu không có NodePort/hostNetwork/proxy được cấu hình. Nếu nhiều Pods đăng ký cùng NodeIP:8080 mà node không có cơ chế route, consumers sẽ gọi sai.

### 9.3. Mẫu ACK Deployment minh họa

~~~yaml
# Fragment lab: bổ sung image thực, namespaces, serviceAccount,
# imagePullSecrets, secretProvider và network policy trước khi deploy.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-service
  namespace: shop-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory-service
  template:
    metadata:
      labels:
        app: inventory-service
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: inventory-service
          image: registry.example.invalid/shop/inventory-service:lab-v1
          ports:
            - containerPort: 8081
          env:
            - name: NACOS_SERVER_ADDR
              value: mse-nacos-private.example.invalid:8848
            - name: NACOS_NAMESPACE_ID
              value: replace-with-namespace-id
            - name: SERVER_PORT
              value: "8081"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8081
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8081
            initialDelaySeconds: 15
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

**Đây là bản triển khai minh họa chưa hoàn chỉnh và không được apply nguyên trạng**: registry endpoint và namespace là placeholder; cần xác nhận security, TLS/credentials và cấu hình endpoint cổng app trùng với server.port. **ReadinessProbe của Kubernetes không tự thay đổi Nacos healthy** nếu không có integration/gating rõ ràng.

### 9.4. Mở rộng Pod có thể làm quá tải registry

Khi autoscaler tăng 50 → 500 Pods:

- Nacos có thêm providers, connections và subscription updates.
- MSE instance có giới hạn QPS/TPS/connection.
- Restart đồng loạt sinh **registration storm**; nên stagger rollout/scale.
- Consumer service lists có thể nhận rất nhiều updates trong thời gian ngắn, làm tăng CPU/GC ở clients.
- Không dùng Nacos registry để publish per-request telemetry hoặc user sessions.

**Autoscaling ACK không tự kiểm tra quota MSE registry**. Capacity planning phải tính cả client count và rolling overlap, không chỉ RDS/CPU.

### 9.5. Khi nào chọn Kubernetes Service thay cho Nacos?

| Điều kiện | Phương án thường phù hợp |
| --- | --- |
| Tất cả apps nằm trong một ACK cluster, chỉ HTTP thông thường | Kubernetes Service/DNS có thể đủ |
| Spring Cloud Alibaba services chạy hỗn hợp ECS + ACK + SAE | MSE Nacos giúp thống nhất registry |
| Cần governance theo metadata/gray routing | Nacos + MSE governance khi phù hợp |
| Cần expose API Internet và TLS/WAF | ALB/API Gateway, không expose Nacos |
| Cần K8s-native routing/mesh | Kubernetes Service/mesh/Ingress; có thể không cần Nacos |

Không tạo **two competing sources of truth** (Kubernetes Endpoints và Nacos IPs) cho cùng đường traffic khi không có quy ước rõ consumer dùng discovery source nào.

## 10. Nacos authentication, RAM, TLS và cấu hình an toàn

### 10.1. Bốn lớp quyền không được nhầm

| Phạm vi | Hệ thống quản lý | Câu hỏi phải trả lời |
| --- | --- | --- |
| **Cloud resource management** | Alibaba Cloud RAM/ActionTrail | Ai được tạo, release, sửa MSE instance hoặc namespace? |
| **Nacos naming access** | MSE Nacos access authentication/permissions | Client nào được register, discover hay quản lý service? |
| **Network reachability** | VPC, vSwitch, SG, ACL, whitelist, TLS | ECS/ACK Pod nào kết nối được registry và provider? |
| **Business authorization** | Spring Security/API gateway/RDS grants | Ai được gọi inventory endpoint và sửa tồn kho? |

**Một app đăng ký Nacos thành công không có nghĩa người gọi có quyền nghiệp vụ.** Tên service và metadata không bảo đảm authentication/authorization cho REST endpoints. Bảo vệ API bằng Spring Security, service-to-service identity/mTLS hoặc phương án security tương đương theo threat model.

### 10.2. Bật MSE Nacos naming authentication đúng cách

Tài liệu **Enable Nacos access authentication** và **Secure Nacos with Console & Client Authentication (2026)** mô tả:

- Chức năng xác thực **registry/naming** và **configuration center** có thể bật/điều chỉnh **tách biệt**.
- Các server parameters như **NamingAuthEnabled** và **ConfigAuthEnabled** quản lý phạm vi chức năng theo phiên bản.
- **MSE Nacos engine mới có thể mặc định chưa bật access authentication**. Không coi VPC restriction là xác thực đầy đủ.
- MSE có phương án dùng **Alibaba Cloud credential provider**, Secrets Manager và cơ chế nhận credentials động.
- Với Spring Cloud Alibaba cần đúng mức phiên bản và có thể cần **nacos-client-mse-extension** để dùng một số phương thức xác thực/credential retrieval.
- Việc bật authentication ở instance đang có các clients cũ phải được **lập kế hoạch triển khai từng nhóm**, tránh đồng loạt client mất khả năng register.

**Không dùng một tài khoản Nacos admin chung cho mọi microservice production.** Một consumer chỉ cần discover có thể có quyền hẹp hơn một provider cần publish instance, nếu engine/version/policy hỗ trợ.

### 10.3. Ví dụ khái niệm cho credentials không hardcode

Các phương pháp truy cập credentials có thể khác nhau giữa **Nacos 2.x/3.x**, MSE engine và nacos-client-mse-extension. Tài liệu MSE nêu các thuộc tính/env tương ứng như:

~~~properties
# Ví dụ tên property từ hướng dẫn xác thực MSE;
# chỉ có hiệu lực nếu extension/version/credential provider hỗ trợ.
spring.cloud.nacos.discovery.alibabaCloudCredentialsUri=__APPROVED_CREDENTIAL_PROVIDER_URI__
~~~

Một số triển khai dùng **ALIBABA_CLOUD_CREDENTIALS_URI**, **ALIBABA_CLOUD_SECRET_NAME** hoặc STS/RAM role theo hướng dẫn cụ thể. Không đưa ví dụ AccessKey/SecretKey tĩnh vào file bài để khỏi khuyến khích lưu khóa lâu dài.

Nếu project không dùng extension hoặc MSE authentication mode khác, property trên có thể **không được hiểu**; phải đối chiếu tài liệu chính xác và test credential rotation trong lab. Không suy rằng chỉ thêm tên property là Nacos server đã bật auth.

### 10.4. Nacos open-source console có thể không được bảo vệ như bạn nghĩ

Theo **MSE Nacos open source console (07/2026)**:

- Với các MSE Nacos **1.x/2.x** trong những phiên bản được nêu, open source console có thể **không hỗ trợ authentication**, dù chức năng được bật; các bản mới mặc định tắt console và yêu cầu bật thủ công.
- Với Nacos **3.x**, có phương án bật console và thiết lập password.
- Alibaba Cloud khuyến nghị quản trị qua **MSE enterprise console**; nếu buộc dùng open-source console, hạn chế IP/whitelist và kiểm toán truy cập.

**Không xuất bản port 8848/console Nacos ra Internet không có whitelist/auth**. MSE VPC endpoint không nên được đưa vào DNS public chỉ để tiện debug.

### 10.5. TLS cho registry và transport phía business

Hai kết nối cần đánh giá riêng:

~~~text
Spring Nacos client   -- TLS/auth --> MSE Nacos endpoint
Spring order-service  -- TLS/mTLS? --> inventory-service business endpoint
~~~

MSE Nacos hỗ trợ TLS theo edition/engine version nhưng cách cấu hình client certificates/trust stores có thể khác. **Bật TLS registry không tự mã hóa mọi REST call giữa microservices**. Nếu xử lý thông tin nhạy cảm, cân nhắc mTLS/mesh hoặc TLS tại service boundary; sử dụng private VPC vẫn không thay thế authentication.

### 10.6. Quản lý Nacos metadata có giới hạn

MSE có hạn mức kích thước metadata. Tài liệu **Manage services (08/2026)** mô tả trường hợp mặc định **4.096 bytes** và đường xin tăng quota tối đa có giới hạn. Nếu app gửi quá nhiều metadata, có thể gặp **publish nacos metadata failed**.

Metadata nên ngắn, ổn định:

~~~yaml
version: "1.2"
zone: "az-b"
owner: "inventory-team"
protocol: "http"
~~~

**Không đặt dynamic request headers, JWT, secret, customer IDs hoặc danh sách hàng nghìn routes trong metadata service**. Những dữ liệu này có thể lộ cho consumers/subscribers và tăng QPS/update churn.

## 11. Observability: nhìn đúng đường đi của registration và discovery

### 11.1. Bốn dấu hiệu phải kiểm tra cùng nhau

Một service call thành công cần:

1. **Registration:** Provider xuất hiện trong registry đúng namespace/group/service, IP:port.
2. **Discovery:** Consumer thực sự có danh sách instances phù hợp.
3. **Reachability:** Consumer gọi được selected instance IP:port qua network.
4. **Business readiness:** Provider trả kết quả hợp lệ trong timeout và error budget.

~~~mermaid
flowchart TD
    A["HTTP call inventory-service lỗi"] --> B{"Provider có trong MSE Nacos?"}
    B -- "Không" --> C["Check starter, startup log, endpoint 8848/9848, auth"]
    B -- "Có" --> D{"Consumer thấy instances?"}
    D -- "Không" --> E["Check namespace/group, subscriber push, cache, LB"]
    D -- "Có" --> F{"Direct IP:port reachable?"}
    F -- "Không" --> G["Pod/ECS IP, SG, VPC, CNI, port, TLS"]
    F -- "Có" --> H{"Business endpoint healthy?"}
    H -- "Không" --> I["Actuator readiness, RDS, timeout, circuit breaker"]
    H -- "Có" --> J["Check client LB selection/filter/retries"]
~~~

### 11.2. MSE console để xem instance details và Push track

Tài liệu **MSE Manage services (2026)** mô tả:

| Mục console | Dữ liệu quan sát | Dùng khi |
| --- | --- | --- |
| **Services list** | Service name, group, số providers/clusters | Registry có dữ liệu không? |
| **Service Details → Provider** | IP, port, cluster, weight, healthy/enabled, metadata | Provider đăng ký đúng địa chỉ? |
| **Service Details → Subscriber** | Client IP, SDK version, app name | Consumer có subscribe? |
| **Push track** | Timestamps, đích push, service/group, instance counts | Thay đổi service list có tới consumer? |
| **Instance Basic Information** | Node/engine status, version, endpoints | MSE cluster đang khỏe? |
| **Metrics/CloudMonitor** | Connections/QPS/TPS/CPU/alert theo edition | Registry đạt capacity và HA? |

**Push track có thể xác minh server đã phát/push thay đổi**, nhưng chưa chứng minh client đã gọi HTTP tới endpoint đúng; phải đo cả ứng dụng và network.

### 11.3. Metrics ở Nacos layer và application layer

| Tầng | Metric | Mục đích |
| --- | --- | --- |
| MSE Nacos | Node availability/health | Registry cluster còn sẵn sàng? |
| MSE Nacos | Connected clients/connections | Có connection storm khi rollout? |
| MSE Nacos | QPS/TPS, protocol errors | Load registration/discovery có tăng? |
| MSE Nacos | Registered services/provider count | Providers có đột ngột giảm? |
| MSE Nacos | Registry event push delay/errors | Membership propagation có vấn đề? |
| Spring app | Nacos client connected/reconnect errors | App có kết nối registry thành công? |
| Consumer | ServiceInstance count per service | Có thấy 0 instances hay list stale? |
| Business HTTP | 2xx/4xx/5xx, p95/p99, request timeouts | Các calls thực tế có thành công? |
| ACK/ECS | Pod restarts/readiness/CPU/network | Provider process có vấn đề? |
| RDS/OSS | Database/API errors và timeouts | Provider healthy nhưng dependency lỗi? |

**Tên metrics và bảng điều khiển khác theo MSE edition/engine version và tích hợp ARMS/CloudMonitor/SLS**; không hứa mọi metric luôn hiện trên một màn hình duy nhất.

### 11.4. Cần log registration lifecycle

Ở provider/consumer, log hoặc xuất metrics cho:

- Application name, namespace/group/service/cluster (không in secrets).
- Registry endpoint (che phần nhạy cảm nếu có).
- Published instance IP/port.
- Nacos client version và connection/reconnect status.
- Thời điểm register/deregister, selected instance count/host.
- Spring Boot readiness/health và HTTP error codes.
- Request trace/correlation ID cho các cuộc gọi business.

Tuy nhiên không bật DEBUG vô hạn cho toàn Nacos SDK production nếu tạo log chứa endpoint metadata/credentials; dùng sampling và giữ log theo retention policy.

### 11.5. Một SLO cần đo từ end user

Ví dụ cho order-service gọi inventory-service:

~~~text
Service-level SLO (lab):
  99.9% inventory calls succeed within 500 ms over 7 days
  No request routed to a deregistered instance beyond approved grace window
  Registry connection errors alert within 5 minutes
  Unexpected zero providers for critical service triggers incident
  Single-AZ provider failure should not result in sustained outage
~~~

Các số là **mục tiêu minh họa**, không phải SLA Nacos/MSE. Có thể dùng MSE managed HA và local cache để giảm tác động registry outage, nhưng phải có test business call thực tế.

### 11.6. Cảnh báo có hành động cụ thể

| Trigger | Severity tham khảo | Người nhận | Bước đầu |
| --- | --- | --- | --- |
| Service provider count từ 3 về 0 | P1 | App owner + MSE operator | Check Pod restarts, registry connection/namespace |
| Nacos connected clients tụt hàng loạt | P1 | Platform | Kiểm tra registry node, VPC/DNS/gRPC |
| Consumer discovery list rỗng nhưng Providers vẫn 3 | P1 | App | Check group/namespace/subscriptions/cache |
| Registry gRPC connect errors tăng | P1/P2 | Network/platform | Port 9848/CIDR/TLS/SDK |
| HTTP 503 nhưng service list vẫn 3 | P1 | App + networking | LB/selected IP:port/readiness |
| Rollout làm 5xx spike | P1 | SRE/app | Halt rollout, graceful drain |
| Provider metadata publish errors | P2 | App/platform | Metadata size/version quota |
| MSE QPS/TPS/connections gần security threshold | P2 | Platform/cost | Capacity plan/scale MSE |

Không cảnh báo provider count=0 cho service lab được stop có chủ đích; dùng environment labels, expected replicas, maintenance windows và calendar để giảm alert noise.

## 12. Troubleshooting Nacos và Spring Cloud Alibaba

### 12.1. Bảng lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân phổ biến | Kiểm tra/sửa |
| --- | --- | --- |
| Provider chạy nhưng service không hiện | Thiếu starter, disable registration, config server-addr sai | Dependency tree, app logs, effective config |
| Service hiện ở namespace Public thay vì lab | Sai **namespace ID** | So console namespace ID và property |
| Service name khác mong đợi | spring.application.name sai hoặc override theo profile | Read effective property, app startup |
| Chỉ một instance xuất hiện | Hai apps cùng IP:port hoặc một app không start | Provider list IP:port, server bind logs |
| Nacos connected nhưng không có providers | Group/namespace khác hoặc service chưa register | Check full service identity |
| 503 No instances available | Consumer list trống/filtered, client cache hoặc LB | DiscoveryClient debug, subscription/push |
| UnknownHostException inventory-service | HTTP client không load-balanced | Starter LoadBalancer, @LoadBalanced bean |
| Connect timeout tới IP provider | Pod/Node IP sai, SG/CNI/routing | Direct curl/nc từ consumer |
| Connection refused | Provider port chưa listen hoặc app crash | Process/listen port/readiness |
| Nacos gRPC connection STARTING | Port 9848 bị chặn, phiên bản không tương thích | Private DNS/SG, gRPC connectivity |
| Heartbeat unhealthy | Client disconnect, app GC/network hoặc server health rules | MSE health, SDK errors, CPU/GC |
| Nacos healthy nhưng API trả 500 | Dependency RDS/OSS hoặc business bug | Actuator readiness, traces |
| Instance biến mất sau vài chục giây | Ephemeral renewal/connection bị gián đoạn | Client SDK/gRPC/heartbeat logs |
| Instance không biến mất khi app chết | Persistent service/instance hoặc cache | Service type, metadata, consumer cache |
| Weight chỉnh nhưng traffic không thay đổi | Default Spring Cloud LB không dùng Nacos weight | LB strategy/MSE governance |
| Canaries bị gọi sai version | Metadata/cluster filters không được áp | Routing rules, consumer cache và traffic sampling |
| API registry unauthorized | MSE Nacos naming auth chưa cấp đúng | Credential provider/RAM/auth logs |
| Auth bật xong mọi app fail register | Client old SDK/credentials thiếu | Compatibility matrix, phased rollout |
| Service list stale sau scale-in | Nacos push delay/cache, shutdown không graceful | Push track, Spring lifecycle, drain policy |
| MSE metrics cao sau ACK scale | Connection churn/registry QPS | MSE sizing, stagger rollout |
| Metadata publish failed | Kích thước metadata vượt quota | Giảm fields, quota request nếu phù hợp |
| Client 2025.x không load Config Center | Legacy bootstrap/shared-configs | spring.config.import và đúng starter |
| Namespace public fail với SCA 2025.0.x | Nacos server chưa phù hợp public namespace behavior | Nacos 3.x và version review |

### 12.2. Kịch bản 1 — Kết nối 8848 được nhưng 9848 lỗi

Quan sát:

~~~text
Spring Boot startup:
  Nacos client not connected, current status STARTING
TCP 8848: OK
TCP 9848: FAIL
~~~

Cách xử lý:

1. Xác nhận **MSE Nacos engine/client versions**.
2. Từ chính Pod/ECS provider, phân giải registry DNS đúng private endpoint.
3. Test TCP tới **8848 và 9848**, không chỉ từ laptop khác VPC.
4. Xem Security Groups/NACL/route; kiểm tra Docker bridge/CNI subnet overlap.
5. Kiểm tra credential/TLS riêng nếu connection thông nhưng authentication fail.
6. **Giữ server-addr ở :8848**, để Nacos client tự tính gRPC port.
7. Restart app lab sau khi network/auth fix và quan sát registry list.

**Không đổi 8848 thành 9848** hoặc mở firewall 0.0.0.0/0 chỉ để che lỗi.

### 12.3. Kịch bản 2 — Consumer báo 503 dù Nacos có providers

Điều tra theo thứ tự:

1. Cùng **MSE instance, namespace ID và group** chưa?
2. Tại consumer, DiscoveryClient có thấy inventory-service instances?
3. Những instances đó healthy/enabled và thuộc cluster nào?
4. Có **Spring Cloud LoadBalancer starter** và đúng @LoadBalanced RestClient.Builder?
5. Selected IP:port có reachable từ VPC consumer?
6. Spring Boot web server có bind đúng port và app readiness true?
7. Có cache/empty protection giữ lại endpoints stale?
8. API gateway/ALB hoặc Spring Retry/circuit breaker có làm 503 trước khi request vào provider?

Nếu **DiscoveryClient thấy 0** nhưng MSE console có providers, ưu tiên kiểm tra discovery configuration và subscriptions. Nếu **DiscoveryClient thấy 3** nhưng TCP connect thất bại, ưu tiên sửa provider IP/port/network thay vì tăng MSE instance spec.

### 12.4. Kịch bản 3 — Một AZ lỗi, consumer vẫn gửi traffic tới Pod chết

Đây là bài toán membership propagation và graceful routing:

- Pod mất điện/network, không có cơ hội deregister chủ động.
- Nacos phải phát hiện client disconnect/health failure theo quy tắc server.
- MSE có thể phải push membership update và consumer cần áp vào cache.
- Những HTTP requests đang mở có thể vẫn thất bại cho dù danh sách mới đã đúng.

Mitigation:

1. Dùng multi-AZ providers và MSE production HA.
2. Có short connect timeout, bounded retry với **idempotent operations**, circuit breaker.
3. Xác nhận consumer có instance ở AZ còn khỏe.
4. Dùng MSE Microservices Governance **graceful start/shutdown** nếu rollout/stop có chủ đích và integration được bật.
5. Theo dõi errors/latency và quan sát Push track.

**Không retry POST thanh toán/inventory mutation mù** qua provider khác nếu response timeout nhưng transaction có thể đã COMMIT. Gắn idempotency key và kiểm tra outcome.

### 12.5. Kịch bản 4 — Đổi Nacos weight nhưng canary không nhận tỷ lệ mong đợi

Giả sử:

~~~text
inventory-service v1: weight 90
inventory-service v2: weight 10
Expected by operator: 90% / 10%
Actual with default round-robin LB: may be close to 50% / 50%
~~~

**Weight là metadata/cấu hình của Nacos**, không là contract tự động của mọi load-balancer. Kiểm tra Spring Cloud LoadBalancer implementation, Nacos-specific rule hoặc MSE traffic-governance policy đang dùng, và có sampling đủ lớn hay không. Nếu muốn canary version-aware, dùng service metadata/version routing theo chính sách thống nhất chứ không chỉ sửa weight.

### 12.6. Kịch bản 5 — Nacos server unavailable tạm thời

Khi MSE instance/route gặp lỗi:

- **Provider registration/renewal** có thể lỗi.
- **Consumer subscriptions** chưa nhận instance updates.
- Một số clients có thể tiếp tục dùng cached list trong một khoảng, nhưng không nên coi luôn đúng.
- Nếu app mới khởi động trong outage, có thể thiếu initial instances và fail requests.
- Nếu cả Nacos và RDS cùng bị outage, tăng MSE spec không sửa business DB failures.

Runbook:

1. Quan sát MSE node status, CloudMonitor connections/QPS, recent upgrade.
2. Kiểm tra private endpoint DNS, network, TLS/auth, port 8848/9848.
3. Không release/recreate MSE production instance làm “restart nhanh”.
4. Xác minh consumers có usable cached endpoints và provider business health.
5. Dùng MSE support/incident workflow khi registry cluster không khỏe.
6. Sau recovery, kiểm tra re-register, subscriber count, push track và end-to-end calls.

### 12.7. Kịch bản 6 — Service đăng ký với IP sai trên ACK

Nacos hiển thị:

~~~text
inventory-service 127.0.0.1:8081
Consumer Pod order-service: 10.0.3.11
~~~

Lời gọi tới 127.0.0.1 ở **consumer** không thể tới provider ở Pod khác. Cần:

1. Xem podIP, hostIP, container port thực và CNI networking.
2. Kiểm tra network reachability từ consumer Pod tới **provider Pod IP:port**.
3. Rà soát Spring Cloud Alibaba published host selection, multi-NIC/NAT.
4. Nếu dùng proxy/ServiceIP thì phải chứng minh proxy listener tồn tại và route được.
5. Không hardcode podIP vào ConfigMap vì Pod mới có IP khác sau restart.

**IP đăng ký là một phần của data plane correctness**. Không thể chỉ dùng Nacos server connection success để xác minh.

### 12.8. Mẫu runbook ngắn trong incident 503

~~~text
Incident: order-service → inventory-service 503

0) Ghi UTC time, request ID, caller/callee, Nacos namespace/group
1) Provider count trong MSE console?
2) Provider healthy/online và IP:port?
3) Subscriber/Push track có consumer?
4) Consumer DiscoveryClient thấy instances?
5) LoadBalancer bean/starter đã được dùng?
6) Direct TCP/HTTP từ consumer đến selected IP:port?
7) Provider readiness, dependencies, traces?
8) Recent rollout/scaling/network/auth changes?
9) Mitigate: stop rollout/restore config/healthy providers
10) Verify end-to-end p95/error budget, không chỉ registry state
~~~

Khi có **authorization/network changes**, cần kiểm tra ActionTrail/MSE audit và Security Group rules. Không reset toàn Nacos namespace hoặc xóa services production chỉ để “thử lại”.

## 13. Kiến trúc sẵn sàng cao, nâng cấp Nacos và di chuyển registry

### 13.1. HA có ít nhất hai tầng

Hệ thống availability cao cần:

1. **Nacos registry HA**: MSE instance edition/nodes, multi-zone network và connection capacity được thiết kế theo SLA hiện hành.
2. **Business providers HA**: inventory-service có nhiều instances ở các AZ, đủ compute và dependencies RDS/OSS/Tair/queues sẵn sàng.
3. **Consumers**: retry có giới hạn, circuit breaker, graceful shutdown và stale cache policy.
4. **Network**: VPC endpoints/DNS, Security Groups và route không phụ thuộc một instance duy nhất.
5. **Data**: RDS HA/backup và các cơ chế chống mất giao dịch.

**Registry HA không tự làm một service đơn instance trở thành HA.** Ngược lại có 10 inventory Pods vẫn có thể lỗi đồng loạt nếu tất cả truy cập cùng DB đang unavailable.

### 13.2. Chạy MSE Nacos trong Region và AZ

Một layout production:

~~~mermaid
flowchart TB
    subgraph VPC["Alibaba Cloud VPC / Region A"]
      subgraph AZA["AZ A"]
        INV1["inventory Pod A"]
        ORD1["order Pod A"]
      end
      subgraph AZB["AZ B"]
        INV2["inventory Pod B"]
        ORD2["order Pod B"]
      end
      MSE["MSE Nacos Professional / HA nodes"]
    end
    INV1 -. "register" .-> MSE
    INV2 -. "register" .-> MSE
    ORD1 -. "discover" .-> MSE
    ORD2 -. "discover" .-> MSE
    ORD1 --> INV1
    ORD1 --> INV2
    ORD2 --> INV1
    ORD2 --> INV2
~~~

Trong sơ đồ, MSE là **managed registry cluster**, không phải một instance business duy nhất. Chọn node count/edition theo sản phẩm, không tự vẽ ba nodes rồi nghĩ MSE Developer single-node có cùng đặc tính.

### 13.3. Rolling upgrade và graceful-start

Theo **MSE Graceful start (08/2026)**, có các khả năng:

- **Delayed registration**: chờ ứng dụng hoàn tất khởi tạo trước khi đưa vào danh sách nhận traffic.
- **Low-traffic warm-up**: giảm mức traffic ban đầu khi app vừa lên.
- **Service readiness probe**: xác minh provider thực sự ready.

Để dùng các tính năng trên với ứng dụng ACK/ECS, cần kiểm tra đã **enable MSE Microservices Governance** cho workload và rule tương thích. Nacos registry độc lập **không tự cung cấp đầy đủ** các tính năng đó chỉ qua starter.

Quy trình rollout:

1. Kiểm tra baseline Nacos provider count, consumer error/p95 và resource usage.
2. Chọn **maxUnavailable** và số replicas đủ để chịu rollout.
3. Khởi chạy Pod v2 nhưng chưa mở full traffic khi readiness chưa đạt.
4. Khi MSE/Nacos đã có endpoint v2 và consumer nhận update, mở traffic theo rule tương thích.
5. Tăng dần traffic và quan sát HTTP errors, p95, RDS/SLS.
6. Đưa Pod v1 offline/deregister, drain in-flight, sau đó stop.
7. Nếu rollback, restore v1 trong cùng namespace/group và xác minh metadata/traffic policy.

**Không đánh đồng rollback ứng dụng với rollback Nacos engine version.** Engine upgrade có các ràng buộc và có thể không hỗ trợ downgrade; ứng dụng phải có kế hoạch client compatibility riêng.

### 13.4. Upgrade Nacos engine phải xem client compatibility

Theo **MSE Upgrade Nacos engine version (10/2026)**:

- Kiểm tra source/target engine versions và Nacos client SDK.
- Các client Nacos **2.x** cần gRPC connectivity và có thể phát sinh **Connection is unregistered / STARTING** nếu port 9848 bị chặn.
- Khi chuyển phiên bản/edition, MSE có thể thực hiện các bước synchronization nội bộ, clients không nên tự spin/retry với tần suất quá mức.
- Theo docs, **Developer ↔ Professional** không phải luôn có đường chuyển đổi tùy ý theo SKU; cần xem limits và báo giá khi thay edition.
- Chạy **staging compatibility test** với Spring Cloud Alibaba BOM và cả Naming/Config nếu dùng.

Không nâng riêng Nacos SDK 1.x → 3.x cùng lúc với Spring Boot 2.x → 4.x, thay VPC và bật auth trong **một lần** production deploy; không thể biết lỗi phát sinh ở layer nào.

### 13.5. Di chuyển self-managed registry sang MSE Nacos

MSE cung cấp hướng dẫn **Registry migration (2026)**, bao gồm **MSE Sync** cho một số nguồn registry được hỗ trợ (self-managed Nacos, Eureka/Consul/SAE/EDAS theo trường hợp).

Quy trình concept:

~~~mermaid
flowchart LR
    OLD["Self-managed Nacos"] -->|"MSE Sync (supported cases)"| NEW["MSE Nacos"]
    OLD -. "Old client registrations" .-> APPS["Spring Cloud Apps"]
    NEW -. "New client registrations" .-> APPS
    APPS --> BIZ["HTTP service-to-service calls"]
~~~

Các bước:

1. Lập inventory **namespaces, groups, services, provider/consumer counts**, metadata, health, weights và config center dependencies.
2. Xác nhận engine compatibility của source registry và MSE target; MSE Sync có scope/limitations.
3. Thiết lập connectivity/credentials và đồng bộ dịch vụ theo hướng dẫn.
4. Đối soát provider list/instance identity/metadata ở target, tránh duplicate registrations sai.
5. Chuyển **consumer discovery endpoint** theo đợt nhỏ, theo dõi lookup/HTTP errors.
6. Chuyển providers qua registry mới với chính sách dual registration/sync được phê duyệt, tránh hai nguồn định danh mâu thuẫn.
7. Theo dõi Push track, client cache, unregistered/expired instances và business SLO.
8. Giữ rollback window và đường quay về endpoint cũ nếu còn supported; sau đó terminate Sync và retire old registry theo ownership.

**Không chỉ đổi server-addr của hàng trăm Pods rồi lập tức xóa self-managed Nacos.** MSE Sync không mặc định di chuyển mọi config, secret, service policy hoặc application client state; cần kế hoạch migration khác nhau cho Naming và Config Center.

### 13.6. Cross-Region disaster recovery

Nếu Region A mất toàn bộ VPC/MSE:

- MSE Nacos ở Region A không thể coi là DR dù có nhiều nodes trong Region đó.
- Ứng dụng ở Region B cần **registry Region B** hoặc discovery alternative theo kiến trúc và dữ liệu service đủ để phục hồi.
- Database, OSS, queues, certificates, RAM/KMS và DNS/traffic cutover cũng phải có DR; Nacos không replicate chúng thay người vận hành.
- Service IP/port của Region A không dùng được tại Region B; consumer discovery lists phải được xây lại/đồng bộ đúng networking.
- Test **failover/failback** gồm stale endpoints và writer ownership cho RDS, không chỉ thử ping registry.

**Không xây self-managed cluster Nacos kéo dài qua hai Region** mà chưa hiểu CP/AP consistency paths, latency và network partitions. Thường cần kiến trúc DR tách biệt, kiểm thử và quy trình cutover.

## 14. Kiểm soát chi phí MSE và capacity planning

### 14.1. MSE managed instance bị tính phí như thế nào?

Theo **MSE Common instance billing (2026)**, các yếu tố:

| Nhóm phí | Ý nghĩa |
| --- | --- |
| **Engine specification** | CPU/memory của MSE Nacos instance |
| **Node count** | Developer single node / Professional multi-node |
| **Billing model** | Pay-as-you-go hoặc subscription tùy SKU |
| **Public bandwidth/network** | Khi bật public access hoặc transfer cần tính |
| **Microservices Governance** | Có thể có phí/định mức riêng tùy chức năng |
| **ARMS/CloudMonitor/SLS** | Monitoring/logging, retention/queries |
| **ACK/ECS/RDS/OSS** | Compute và dependencies của business apps, không nằm trong phí registry |

**Không gán một giá USD cố định** vì giá thay đổi theo Region, SKU, edition, thời điểm và chương trình giảm giá. Dùng MSE buy page/pricing calculator cho dự toán thực.

### 14.2. Ví dụ tính connections

Giả định:

~~~text
inventory-service:       100 Pods
order-service:           200 Pods
payment-service:          50 Pods
shipping-service:         50 Pods
Total:                   400 Pods

Only naming:
  ≈ 400 registry connections

Naming + config:
  ≈ 800 connections, subject to SDK/version behavior

During 25% rolling overlap:
  potential connections may increase further
~~~

Khi sizing MSE, tính **connection limits, QPS, TPS, provider count, update churn và headroom**, không chọn spec chỉ từ số Pods trung bình. Theo tài liệu MSE, nếu một instance phục vụ đồng thời Naming và Config, có thể cần phân bổ capacity/tách instances; không dùng trực tiếp benchmark Naming-only cho cả hai mà không điều chỉnh.

### 14.3. Một registry nhỏ nhưng metadata quá nhiều có thể vẫn quá tải

Không chỉ số Pod quyết định load. QPS/TPS tăng khi:

- ACK autoscaler tạo/xóa Pods liên tục.
- Consumer code tự polling service list quá thường xuyên thay vì dùng SDK subscribe/cache.
- Nhiều services đăng ký lại do network unstable.
- Configuration Center liên tục refresh file.
- Metadata được publish lại quá thường xuyên.
- Phần lớn clients khởi động cùng lúc sau maintenance.

Hành động:

- Tối ưu app registration/subscription lifecycle.
- Tránh startup storm và stagger rollout.
- Bật monitoring per-node/connection/churn.
- Dùng MSE HA/spec phù hợp.
- Giảm metadata và polling không cần thiết.

### 14.4. Cost guardrails

1. Tách **MSE lab/staging/prod** hoặc ít nhất namespace và quyền theo chính sách; **namespace không giảm phí của instance đang chạy**.
2. Gắn tags/owners/budgets cho MSE và ứng dụng ACK/ECS.
3. Giới hạn maxPods/HPA churn, tính cả registry connections khi scale.
4. Không bật public bandwidth/console Nacos khi không cần.
5. Không bật toàn bộ SDK DEBUG log liên tục vào SLS.
6. Dùng Developer Edition **chỉ lab**, release khi hết nhu cầu với owner approval; production dùng HA edition phù hợp.
7. Khi cleanup, không release MSE instance dùng chung cho service khác.
8. Kiểm tra billing sau khi dừng lab services: **MSE instance vẫn có thể tính phí dù không có provider nào đăng ký**.

### 14.5. Chọn hệ quản trị tối giản khi phù hợp

Nếu chỉ có 2 services trên một ACK cluster nội bộ, Kubernetes Service có thể giảm một managed registry. Nếu doanh nghiệp có hàng chục services trên ECS/ACK/SAE và cần thống nhất client discovery/governance, MSE Nacos có thể giảm chi phí vận hành tự xây registry.

**Chi phí phải so toàn bộ TCO:** managed instance charges + VPC + clients + operations + outage risk, không chỉ CPU RAM của Nacos server.

## 15. Bài thực hành tổng hợp: service discovery cho order-service và inventory-service

### 15.1. Phạm vi, tài nguyên và quy tắc an toàn

Mục tiêu là **đăng ký hai inventory instances, khám phá bằng order-service, scale in/out và chẩn đoán lỗi có kiểm soát**.

Độ khó:

| Cấp độ | Môi trường | Điều cần chứng minh |
| --- | --- | --- |
| **A – Local Nacos 3.x** | Một máy/lab Docker đã được cấp phép | Hiểu registration, discovery và load balancing |
| **B – MSE Developer Edition lab** | MSE + ECS/ACK trong VPC | MSE private endpoint, namespace, auth, quotas |
| **C – MSE Professional + ACK** | Lab enterprise HA theo budget | Graceful rollout, scale, multi-AZ, metrics/push track |

**Không bắt buộc mua cloud resources** để hoàn thành lý thuyết. Nếu chưa có quyền, nộp **thiết kế/screenshot giả lập được ghi rõ** hoặc log từ local lab; không khởi tạo MSE/RDS/ACK có phí ngoài approval.

Các thông số được dùng trong bài:

~~~text
MSE Region:                  do team lựa chọn
VPC:                         VPC lab
Nacos private endpoint:      lấy từ MSE console, không sử dụng placeholder
Namespace:                   shop-lab (ID cần copy)
Group:                       ORDER_PLATFORM
Service provider:            inventory-service
Service consumer:            order-service
Provider ports:              18081, 18082
Consumer port:               18090
Client version:              SCA 2025.0.0.0 / Boot 3.5.0
Registry server:             Nacos 3.x tương thích
~~~

### 15.2. Nhiệm vụ A — Vẽ sơ đồ và xác định ownership

Vẽ:

~~~mermaid
flowchart LR
    U["curl / order client"] --> O["order-service:18090"]
    O -. "Find inventory-service" .-> N["MSE Nacos VPC endpoint"]
    I1["inventory-service:18081"] -. "Register" .-> N
    I2["inventory-service:18082"] -. "Register" .-> N
    O -->|"HTTP selected instance"| I1
    O -->|"HTTP selected instance"| I2
~~~

Viết rõ:

- Source of service membership: **Nacos**.
- Data plane HTTP: **order-service → selected inventory-service IP:port**.
- Network security: provider ports chỉ mở cho consumer lab.
- Namespace/group: hai ứng dụng phải khớp.
- Instance weight/metadata: metadata phục vụ discovery, routing phụ thuộc load balancer.
- Recovery: có ít nhất một provider khác khi một provider bị stop.

### 15.3. Nhiệm vụ B — Tạo MSE Nacos instance/namespace lab

Nếu được cấp account:

1. Tạo MSE registry instance **Nacos**, chọn Developer Edition chỉ cho lab.
2. Chọn đúng Region/VPC/vSwitch; không bật public endpoint nếu không cần.
3. Tạo Namespace **shop-lab**, ghi **Namespace ID**.
4. Ghi engine version, private endpoint và instance specification.
5. Kiểm tra VPC/ECS/ACK connectivity tới 8848/9848.
6. Chọn auth/credential provider theo chính sách; không commit AccessKey.
7. Ghi budget, owner và ngày dự kiến cleanup.

**Dừng lại nếu client/version không tương thích hoặc Pod không route được tới endpoint.** Không bypass bằng cách cho phép 0.0.0.0/0.

### 15.4. Nhiệm vụ C — Chạy inventory-service hai lần

Dùng Maven provider ở mục 7, kiểm tra Java và application config.

~~~bash
# Lệnh trên một môi trường lab có Maven/Java, không chạy vào production.
mvn -DskipTests package
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18081
# Terminal khác:
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18082
~~~

Kiểm tra trong MSE console:

| Kết quả | Mong đợi |
| --- | --- |
| Service name | inventory-service |
| Namespace ID | ID của shop-lab |
| Group | ORDER_PLATFORM |
| Provider count | 2 |
| IP/port | Hai endpoints khác port |
| Cluster | az-a |
| Healthy/enabled | Theo trạng thái provider |
| Metadata | owner, version, environment |

Nếu provider count=0, chẩn đoán connection/auth/starter trước khi làm bước D.

### 15.5. Nhiệm vụ D — Chạy order-service và gọi bằng logical service name

Dùng consumer ở mục 8:

~~~bash
mvn -DskipTests package
java -jar target/order-service-0.0.1-SNAPSHOT.jar
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/internal/debug/inventory-instances
~~~

Đầu ra kỳ vọng là response chứa **providerPort 18081 hoặc 18082**; debug endpoint liệt kê hai instances.

**Acceptance:** Không cần hardcode địa chỉ provider trong OrderController; URL logic **http://inventory-service** được Spring Cloud LoadBalancer resolve. Nếu chỉ direct curl provider thành công nhưng call qua consumer lỗi, lab chưa đạt discovery end-to-end.

### 15.6. Nhiệm vụ E — Scale-out và scale-in provider

1. Khởi động instance thứ ba trên **port 18083** trong lab.
2. Theo dõi MSE **Provider count** tăng 2→3 và client discovery debug phản ánh thay đổi.
3. Gửi 20–50 lần request, ghi số response theo **providerPort**; không coi sample nhỏ là phân bố chuẩn.
4. Dừng gracefully instance port **18082**.
5. Ghi thời gian từ stop đến registry provider count giảm và consumer không còn chọn endpoint cũ.
6. Xem Subscriber/Push track nếu MSE edition hỗ trợ.
7. Kiểm tra trong thời gian chuyển đổi có HTTP 5xx/connection refused không.

Ghi thời gian theo **clock UTC đồng bộ**. Không hứa số giây cố định; propagation phụ thuộc SDK/cache/network/graceful features.

### 15.7. Nhiệm vụ F — Namespace/group mismatch

**Chỉ ở lab**:

1. Đổi **group của consumer** thành **WRONG_GROUP** và restart.
2. Giữ providers vẫn đăng ký ở **ORDER_PLATFORM**.
3. Gọi /api/order-check/SKU-001, quan sát lỗi/DiscoveryClient list.
4. Trong MSE console, xác nhận inventory-service vẫn có hai providers ở ORDER_PLATFORM.
5. Khôi phục group consumer, start lại và chứng minh discovery hoạt động.
6. Lặp với namespace ID khác trong lab nếu có namespace test riêng.

**Bài học:** “Service tồn tại” không đủ; cần cùng namespace/group và client subscription identity.

### 15.8. Nhiệm vụ G — Wrong IP/port và network reachability

**Chỉ cấu hình lỗi trong lab**:

1. Cho một provider cố ý publish IP không reachable từ consumer (hoặc một test service/port không listen).
2. MSE console vẫn có thể hiển thị instance trong một thời gian.
3. Consumer discovery debug thấy endpoint nhưng HTTP call có thể timeout/refused.
4. Từ chính consumer host, test TCP tới published IP:port.
5. Khôi phục published IP/port đúng, kiểm tra client cache update.

**Không dùng production Nacos namespace** để tạo sai IP của service dùng chung, vì có thể làm fail users thật.

### 15.9. Nhiệm vụ H — MSE gRPC port

1. Ghi registry endpoint configured **:8848**.
2. Dùng công cụ network được phép kiểm tra port **8848** và **9848**.
3. Khi cả hai thông, app phải đăng ký theo phiên bản tương thích.
4. Lập bảng giả lập nếu 8848 thông nhưng 9848 bị chặn; ghi error và corrective action.
5. **Không cố tình chặn traffic MSE dùng chung** để thử lỗi. Có thể thực hiện trong isolated lab VPC/SG riêng.

**Kết luận cần nêu:** Giữ Nacos client **server-addr ở :8848**, mở đúng gRPC path theo tài liệu; không sửa sang :9848.

### 15.10. Nhiệm vụ I — Kiểm tra weight và routing

1. Đặt metadata/weight cho provider v1/v2 trong MSE lab.
2. Gửi đủ sample requests, ghi phân bố.
3. Xác định **Spring Cloud LoadBalancer strategy** đang dùng.
4. Thử policy weighted routing được hỗ trợ nếu lab đã tích hợp.
5. So hai kết quả, giải thích tại sao sửa weight không nhất thiết đổi tỷ lệ HTTP.
6. Khôi phục weights và metadata mặc định trước cleanup.

**Không sử dụng thống kê 10 requests để kết luận tỷ lệ 90/10**; thống kê cần sample đủ lớn, kiểm tra cache, concurrency và runtime policies.

### 15.11. Nhiệm vụ J — ACK rollout và graceful shutdown

Nếu có ACK lab:

1. Triển khai **3 provider Pods** và một consumer.
2. Kiểm tra Pod IP/port published vào registry, không là 127.0.0.1.
3. Xác minh readinessProbe ở /actuator/health/readiness.
4. Thực hiện rolling update nhỏ, quan sát provider count, Push track và 5xx.
5. Xem terminationGracePeriodSeconds và application graceful shutdown có phù hợp không.
6. Nếu đã enable MSE Microservices Governance, thử graceful start/shutdown theo tính năng hỗ trợ.
7. Ghi latency và số requests lỗi trước/sau thiết lập.

Nếu Pod chỉ chạy 1 replica, không gọi đó là rolling update **zero-downtime**. HA cần số healthy instances đủ khi một Pod offline.

### 15.12. Nhiệm vụ K — Simulation Nacos unavailable

Chỉ **mô phỏng hoặc dùng Nacos isolated lab**, không phá MSE instance dùng chung:

- Lập giả định consumer đã cache được hai providers.
- Chặn/giả lập lỗi registry connection từ một test client.
- Hỏi có còn gọi được providers cũ không, và vì sao không thể khám phá instance mới.
- So kết quả theo SDK version và empty-list protection config nếu có.
- Khôi phục, quan sát reconnect/re-register và push updates.

Kết quả phải phân biệt **observed client behavior** với **assumption**, không tuyên bố lúc MSE registry lỗi mọi HTTP phải dừng hoặc mọi call chắc chắn tiếp tục.

### 15.13. Nhiệm vụ L — Security và cost review

Kiểm tra:

| Hạng mục | Tiêu chí |
| --- | --- |
| Endpoint | Private VPC; không bật public không cần |
| Authentication | MSE NamingAuth/credential policy nếu yêu cầu |
| Secrets | Không AccessKey/DB password trong source/log |
| Namespace/group | Tách môi trường và đúng ID |
| MSE edition | Developer chỉ lab, production HA spec |
| Connection count | Tính providers+consumers và rolling overlap |
| Registry QPS/TPS | Có baseline, không gần ngưỡng an toàn |
| LoadBalancer | Strategy xác minh, không suy từ weight |
| Network | ECS/ACK Pod IP routable và SG hợp lệ |
| Audit | Có owner và quyền xem/sửa MSE |
| Billing | Có dự toán MSE/ECS/ACK/monitoring |
| Cleanup | Không xóa shared registry hoặc namespace khác |

### 15.14. Nhiệm vụ M — Cleanup

Sau lab, chỉ với **resources thuộc quyền của mình**:

1. Dừng **order-service** và **inventory-service** lab, xác minh clients deregister.
2. Đảm bảo consumer debug endpoint không còn public/không expose prod.
3. Gỡ Security Group temporary rules dành cho lab nếu không còn dùng.
4. Nếu MSE Nacos lab là instance riêng, chờ xác nhận ownership rồi release theo chính sách.
5. Gỡ secrets/credential roles tạm, xóa namespace lab không còn service/owner khác.
6. Kiểm tra billing sau cleanup: **stop apps không tự dừng phí MSE instance**.
7. Giữ lại sơ đồ, version matrix, output tests, logs đã redact và cost report.

### 15.15. Kết quả cần nộp

| Deliverable | Tiêu chí đạt |
| --- | --- |
| **Architecture** | MSE/Nacos, provider, consumer, direct HTTP path |
| **Version matrix** | Boot 3.5/Spring Cloud 2025.0/SCA 2025.0/Nacos tương thích |
| **Provider registration** | 2+ instances, namespace/group, IP/port/metadata đúng |
| **Consumer discovery** | Logical URI qua @LoadBalanced RestClient |
| **Scale experiment** | Thêm/xóa provider, đo propagation và 5xx |
| **Negative test** | Namespace/group mismatch và lỗi IP/port |
| **Security** | Private endpoint, auth/RAM, credentials và least privilege |
| **Ops** | MSE Provider/Subscriber/Push track, client log và app p95 |
| **HA** | Graceful drain/readiness và ít nhất hai providers cho lab HA |
| **Cost/cleanup** | MSE billing, ownership, retention và release plan |

**Không gọi bài lab thành công chỉ vì provider xuất hiện trên Nacos console**. Cần chứng minh consumer có thể gọi đúng service qua logical name, và sự thay đổi danh sách instances không phá business requests vượt mức cho phép.

## 16. Sai lầm thường gặp khi dùng Nacos

| Sai lầm | Hậu quả | Phòng tránh |
| --- | --- | --- |
| Ghi cứng provider IP/port trong consumer | Scale-in/restart làm HTTP fail | Gọi logical service name qua LB |
| Coi Nacos là HTTP reverse proxy | Chẩn đoán data plane sai | Phân biệt registry/control plane với business calls |
| Dùng sai **namespace display name** thay vì ID | Provider và consumer không gặp nhau | Copy namespace ID từ console |
| Provider group ORDER_PLATFORM, consumer DEFAULT_GROUP | Service list trống/503 | Cấu hình group thống nhất |
| Coi cluster của service là node cluster của Nacos | Thiết kế HA/routing sai | Tách logical cluster label và registry nodes |
| Coi weight Nacos tự ép phân phối HTTP traffic | Canary không đạt 90/10 | Xác minh load-balancing policy |
| Coi Nacos healthy là Actuator readiness | Traffic vào app chưa ready | Readiness + graceful start/governance |
| Đăng ký 127.0.0.1 trong ACK Pod | Consumer gọi localhost của chính nó | Dùng routable Pod IP/Service proxy đúng |
| Đăng ký Node IP:containerPort không có proxy | Request không tới Pod | Hiểu K8s Service/NodePort/CNI |
| Test 8848 thành công rồi bỏ qua 9848 | Nacos 2.x/3.x gRPC không kết nối | Test client gRPC path |
| Đổi server-addr thành 9848 | Nacos client protocol không đúng | Giữ configured server port 8848 |
| Coi Nacos 1.x heartbeat giống gRPC 3.x | Giải thích offline delay sai | Đọc instance lifecycle theo client version |
| Chuyển ephemeral→persistent trong cùng service tùy tiện | Service type conflict/stale registrations | Thiết kế migration riêng |
| Tắt/bật authentication không test clients | Toàn bộ apps không register | Phased rollout, credential provider |
| Lưu AccessKey lâu dài trong application.yml | Rủi ro lộ secrets | RAM role/STS/Secrets Manager |
| Mở Nacos open source console 2.x public | Admin exposure | MSE console, whitelist, hạn chế mạng |
| Copy tutorial Spring Boot 2.1 sang Boot 3.5 | Dependency/ClassNotFound failures | Dùng release train/BOM tương thích |
| Dùng bootstrap.yml với SCA 2025.1.x | Config loading thất bại | Dùng application.yml/config import |
| Không thêm spring-cloud-starter-loadbalancer | UnknownHostException logical host | Cấu hình @LoadBalanced client |
| Dùng RestClient.Builder bình thường | Gọi inventory-service như DNS | Inject @LoadBalanced Bean |
| Để metadata chứa JWT/PII | Lộ thông tin qua discovery | Giới hạn metadata, redact |
| Lạm dụng Nacos như per-request KV store | QPS/latency/quota tăng | Dùng cache/DB/config đúng chức năng |
| Coi empty push protection chữa mọi 503 | Route stale/dead providers | Test trade-off/timeout/circuit breaker |
| Scale 500 Pods không tính MSE connections | Registry resource exhausted | Capacity + rolling headroom |
| Dùng MSE Developer single node cho production | Single point of failure | Chọn production HA edition |
| Đổi Nacos engine, SCA version và auth cùng lúc | Khó xác định root cause | Staged compatibility rollout |
| Kill Pod không graceful trong rollout | Consumer cache stale, 5xx | Deregister/drain/ready gates |
| Không đo business HTTP SLO | Registry xanh nhưng API lỗi | CloudMonitor + ARMS + traces |
| Dùng cached instances làm DR toàn Region | Không thấy new endpoints, stale Region | DR registry/network/app/data |
| Dừng apps lab nghĩ MSE hết phí | Instance vẫn chạy/tính tiền | Billing/owner cleanup |

## 17. Câu hỏi tự kiểm tra

**1. Nacos giải quyết vấn đề gì trong microservices?**

Nó lưu/đẩy danh sách các **service instances** để provider đăng ký và consumer khám phá endpoint động theo logical service name; giảm phụ thuộc IP/port cố định khi scale hoặc deploy.

**2. Có phải HTTP order-service → inventory-service đi qua Nacos server?**

Không trong client-side discovery thông thường. Consumer nhận danh sách endpoint từ Nacos rồi gọi provider trực tiếp (hoặc qua proxy/gateway được kiến trúc chọn).

**3. Service registration khác service discovery thế nào?**

Registration là **provider publish IP/port/metadata**; discovery là **consumer đọc/subscribe service instances**.

**4. Namespace, group, service, cluster và instance khác nhau ra sao?**

Namespace tách logic môi trường; group nhóm services; service là tên nghiệp vụ; cluster chia instances theo topology; instance là endpoint IP:port thật.

**5. Nếu hai services có cùng serviceName nhưng khác namespace, chúng có tự tìm thấy nhau không?**

Không. Consumer phải dùng đúng namespace ID, group và service name; không chỉ khớp tên.

**6. Vì sao phải dùng namespace ID thay vì display name trong client?**

Nacos/MSE discovery property cần **namespace ID thực**; display name là nhãn hiển thị và có thể không được server hiểu là ID.

**7. spring.application.name dùng để làm gì?**

Định danh Spring Cloud application/service, thường là **service name** được Nacos Discovery đăng ký.

**8. spring.cloud.nacos.discovery.server-addr có chứa địa chỉ provider business không?**

Không. Nó là **endpoint Nacos registry**; provider business IP:port là thông tin mà client đăng ký vào registry.

**9. Tại sao Nacos client server-addr là 8848 nhưng cần port 9848?**

Nacos 2.x/3.x SDK thường dùng gRPC qua port tính từ server port. App vẫn cấu hình **8848**, SDK tự kết nối gRPC **9848** theo protocol.

**10. Nếu chỉ ping 8848 thành công, kết luận đã register được Nacos chưa?**

Chưa. Cần xem gRPC, authentication, namespace/group, client logs và provider list.

**11. Ephemeral instance khác persistent instance ở điểm nào?**

Ephemeral gắn với runtime client/connection hoặc heartbeat lifecycle, thường tự bị loại khi process mất hiện diện. Persistent thuộc management/server persistence, không tự bị xóa như runtime instance.

**12. Có thể trộn ephemeral và persistent trong cùng một Nacos Service không?**

Theo Nacos lifecycle/version mới, service type ràng buộc instance type; không được trộn tùy tiện, cần migration nếu muốn đổi.

**13. Registry healthy có nghĩa provider đáp ứng API nghiệp vụ đúng không?**

Không. Nacos healthy chủ yếu phản ánh state/liveness theo registry; Spring Boot readiness, RDS và business logic có thể vẫn lỗi.

**14. MSE Nacos heartbeat timeout có tùy chỉnh thoải mái trong console không?**

Không. Theo tài liệu quản lý MSE Nacos, tiêu chí timeout/offline được server quản lý bằng những tham số cố định trong dịch vụ.

**15. Vì sao graceful shutdown quan trọng khi Pod dừng?**

Consumer có thể giữ cached endpoint và gửi request tới provider đã đóng. Graceful deregistration/drain giúp giảm traffic loss khi rollout.

**16. Empty-list protection có lợi và rủi ro gì?**

Giữ danh sách providers trước đó khi registry tạm trả empty, giảm outage; nhưng danh sách cũ có thể chứa instance chết hoặc đã bị thu hồi nên có rủi ro stale routing.

**17. Khi registry unavailable, client có nhất thiết không gọi được bất kỳ service nào nữa không?**

Không nhất thiết. Client có thể dùng cached endpoints, nhưng sẽ không thấy providers mới/loại providers chết kịp; behavior tùy SDK và cache.

**18. Spring Cloud Alibaba 2025.0.0.0 ghép với Spring Boot và Cloud nào?**

Theo release notes: **Boot 3.5.x, Spring Cloud 2025.0.x**, với Nacos component **3.0.3** theo BOM.

**19. Spring Cloud Alibaba 2025.1.0.0 ghép với Spring Boot nào?**

**Spring Boot 4.0.x, Spring Cloud 2025.1.x**, Nacos component **3.1.1** theo BOM được công bố.

**20. Vì sao không copy code Nacos Discovery từ bài hướng dẫn Spring Boot 2.1.4 vào Boot 3.5?**

Các starter, auto-configuration, Spring Cloud release train và Nacos client APIs khác phiên bản; có thể gây build/startup/runtime errors.

**21. Có cần @EnableDiscoveryClient trong mọi ứng dụng Spring Cloud mới không?**

Không luôn. Nacos Discovery starter thường kích hoạt auto-configuration. Nếu thiếu instance, ưu tiên kiểm tra dependencies/config/network, không mặc định do thiếu annotation.

**22. Vì sao cần spring-cloud-starter-loadbalancer?**

Để @LoadBalanced HTTP client giải quyết **logical service URI** thành endpoint thực từ discovery; thiếu có thể làm logical host bị gửi vào DNS.

**23. Có thể dùng RestClient.Builder bình thường để gọi http://inventory-service không?**

Không theo Nacos discovery mặc định. Cần **@LoadBalanced RestClient.Builder** hoặc một discovery-aware client khác; RestClient thường sẽ resolve hostname theo network DNS.

**24. Có hai providers 18081 và 18082. Nếu gọi 20 lần nhưng chỉ thấy một port thì sai Nacos chắc chắn không?**

Chưa chắc. Kiểm tra LB strategy, cached list, selected instances, reachability và sampling. Provider count=2 không tự bảo đảm distribution 50/50.

**25. Đổi Nacos weight 90/10 có mặc định tạo phân phối HTTP 90/10 không?**

Không. Phải có load-balancer/routing policy có đọc weight; default Spring Cloud LoadBalancer có thể round-robin.

**26. Vì sao Provider có thể đăng ký 127.0.0.1 nhưng consumer không gọi được?**

Localhost ở consumer là máy/Pod consumer, không phải provider. Cần published IP:port routable giữa hai workload.

**27. Nacos có thay thế Kubernetes Service trong mọi ACK app không?**

Không. K8s Service/DNS có thể đủ khi các services đều ở một cluster. Nacos phù hợp hơn cho nhiều ứng dụng Spring Cloud Alibaba/ECS/ACK/SAE hoặc governance riêng.

**28. MSE Developer Edition có phù hợp production không?**

Không. Tài liệu sizing MSE hướng Developer Edition cho trial/testing, single node; production cần chọn HA edition/spec phù hợp.

**29. Nếu 400 Pods dùng Naming và Config Center thì cần quan tâm connection count thế nào?**

Có thể khoảng **800 connections** nếu mỗi Pod mở hai client paths như tài liệu MSE mô tả; cần thêm headroom cho rolling deployments và phiên bản thực.

**30. MSE registry QPS có bằng số order HTTP/s qua ALB không?**

Không. Registry QPS là protocol calls/discovery/config; HTTP business requests thường không đi qua Nacos registry.

**31. Push track ở MSE dùng để làm gì?**

Quan sát thay đổi service registration/instance list đã được đẩy tới clients nào/khi nào; không thay kiểm thử HTTP data plane.

**32. Có thể bật Nacos auth mà không cấu hình lại clients đang dùng không?**

Không an toàn. Clients cần credentials/extension/version thích hợp, phải staged rollout và kiểm chứng naming access.

**33. Một Nacos user có quyền register có đương nhiên quyền DELETE inventory trong RDS không?**

Không. Nacos Naming access khác Spring Security/API authorization và database grants.

**34. Tại sao không nên expose open-source Nacos 2.x console public?**

Một số bản MSE Nacos 2.x open-source console không có authentication; cần MSE enterprise console, whitelist và network restriction.

**35. Vì sao registry healthy nhưng order-service trả 503?**

Có thể consumer không load-balance, discovery cache rỗng, group sai, published IP/port không reachable, provider không ready hoặc timeout/circuit breaker.

**36. Nếu metadata publish failed, có nên tăng Nacos QPS trước tiên không?**

Không. Kiểm tra tổng metadata length/quota trước, giảm metadata nhạy cảm/không cần, xin quota khi hợp lệ.

**37. MSE Graceful Start/Shutdown có tự bật chỉ vì Nacos starter không?**

Không. Các khả năng governance nâng cao cần MSE Microservices Governance và cấu hình/ứng dụng đủ điều kiện.

**38. Khi chuyển self-managed Nacos sang MSE, chỉ đổi server-addr rồi xóa old registry đã đủ chưa?**

Không. Cần MSE Sync/registry migration plan, đối soát namespace/group/instances, chuyển clients có giai đoạn quan sát và rollback window.

**39. Tại sao cùng MSE Nacos instance có cả Naming và Config cần sizing lại?**

Có thêm connection/QPS/load từ Config Center; benchmark Naming-only không tự áp dụng nguyên trạng cho cả hai.

**40. Một lần lab Nacos được coi là thành công khi nào?**

Provider đăng ký đúng namespace/group/IP:port; consumer dùng logical service name và LoadBalancer gọi thành công; khi scale/dừng instance, discovery cập nhật, HTTP errors trong ngưỡng và bảo mật/cleanup đầy đủ.

## 18. Thuật ngữ

| Thuật ngữ | Giải thích |
| --- | --- |
| **Microservice** | Dịch vụ triển khai độc lập trong kiến trúc phân tán |
| **Service Registry** | Kho lưu tên service và danh sách instances |
| **Service Registration** | Provider publish instance vào registry |
| **Service Discovery** | Consumer tìm instance bằng tên logic |
| **Provider / Consumer** | Dịch vụ cung cấp / sử dụng chức năng |
| **Nacos** | Registry và configuration center trong hệ sinh thái Alibaba |
| **MSE** | Alibaba Cloud Microservices Engine |
| **Naming Service** | Phần Nacos quản lý service registration/discovery |
| **Config Center** | Phần Nacos lưu/phân phối cấu hình |
| **Namespace ID** | Định danh vùng cách ly logic |
| **Group** | Phạm vi nhóm services bên trong namespace |
| **Service Name** | Tên logic, thường là spring.application.name |
| **Cluster Name** | Nhóm providers theo topology/region/AZ |
| **Service Instance** | Endpoint IP:port được đăng ký |
| **Ephemeral Instance** | Instance tạm theo client lifecycle/heartbeat |
| **Persistent Instance** | Instance thuộc persistence/management path |
| **Healthy / Enabled** | Trạng thái registry và khả năng đưa vào routing |
| **Heartbeat** | Tín hiệu duy trì phiên của client kiểu cũ/HTTP |
| **gRPC Connection** | Kết nối dài dùng trong Nacos client 2.x/3.x |
| **Client Subscription** | Consumer đăng ký nhận updates của service |
| **Push Track** | Dữ liệu theo dõi registry push tới clients |
| **Local Instance Cache** | Danh sách endpoints giữ tại consumer |
| **Empty Push Protection** | Ngăn đẩy danh sách rỗng trong một số tình huống |
| **Protection Threshold** | Cơ chế bảo vệ membership/routing theo registry version |
| **Spring Cloud Alibaba** | Integration starters cho Nacos và các thành phần Alibaba |
| **Spring Cloud LoadBalancer** | Client-side selection của service instance |
| **RestClient / RestTemplate** | HTTP clients trong Spring framework |
| **@LoadBalanced** | Chỉ định client builder/bean dùng service load balancer |
| **DiscoveryClient** | Spring abstraction cho đọc danh sách services/instances |
| **BOM / Release Train** | Bộ phiên bản tương thích được quản lý qua dependencyManagement |
| **MSE Nacos Developer Edition** | Phiên bản managed registry phù hợp lab/trial |
| **MSE Nacos Professional Edition** | Managed registry cluster production HA theo SKU |
| **VPC / vSwitch** | Mạng riêng ảo và subnet trong Alibaba Cloud |
| **Security Group** | Firewall rules cho ECS/ACK network |
| **ACK** | Container Service for Kubernetes |
| **ECS** | Elastic Compute Service |
| **SAE** | Serverless App Engine |
| **ALB** | Application Load Balancer |
| **MSE Cloud-native Gateway** | Gateway tích hợp nhiều nguồn services |
| **Readiness / Liveness** | App sẵn sàng phục vụ / process cần restart không |
| **Graceful Start** | Delay registration/warm-up/readiness trước nhận traffic |
| **Graceful Shutdown** | Deregister/drain requests trước khi dừng |
| **Stale Instance** | Endpoint trong cache đã không còn phục vụ |
| **Canary / Gray Release** | Rollout traffic có giới hạn tới bản mới |
| **MSE Sync** | Công cụ đồng bộ dữ liệu registry khi migration |
| **RAM** | Resource Access Management |
| **TLS / mTLS** | Mã hóa và xác thực kết nối theo certificate |
| **STS** | Temporary security token để truy cập theo role |
| **ARMS / SLS** | Tracing/monitoring và logging services |
| **CloudMonitor** | Metrics/alerting trên Alibaba Cloud |
| **ActionTrail** | Cloud control-plane action audit |
| **QPS / TPS** | Nacos protocol query/update throughput |
| **SLO / p95 / p99** | Mục tiêu chất lượng và latency percentiles |
| **DR / RTO / RPO** | Disaster recovery, thời gian/mức dữ liệu mất cho phép |

## Tài liệu tham khảo chính thức

Tài liệu dùng để xây dựng bài, ưu tiên các hướng dẫn cập nhật trong **năm 2026**. Đặc tính của Nacos 1.x/2.x/3.x, **Spring Cloud Alibaba 2025.0.x/2025.1.x**, MSE Developer/Professional/Enterprise và SDK/server availability thay đổi theo Region, version, edition. Các ví dụ Java/YAML trong bài là **template lab**; cần kiểm tra bản release/SDK cụ thể, chính sách bảo mật và chi phí trước khi triển khai production.

### A. Spring Cloud Alibaba và Spring Cloud

1. [Spring Cloud Alibaba – 2025.x release notes và BOM compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).
2. [Spring Cloud Alibaba – Nacos Quick Start, Nacos Config và Discovery](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/). Xem thêm [Nacos Advanced Guide: HealthIndicator và Actuator](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/).
3. [Spring Cloud Commons – @LoadBalanced RestClient, RestTemplate và WebClient](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html).
4. [Spring Cloud LoadBalancer – ServiceInstanceListSupplier và policies](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

### B. Alibaba Cloud MSE Nacos

5. [MSE – Connect Spring Cloud applications to MSE Nacos](https://www.alibabacloud.com/help/en/mse/use-cases/create-a-service-registry-on-mse-for-spring-cloud-applications).
6. [MSE – Create a managed Nacos/ZooKeeper registry instance](https://www.alibabacloud.com/help/en/mse/user-guide/create-an-instance).
7. [MSE – Manage Nacos services and provider/subscriber instances](https://www.alibabacloud.com/help/en/mse/user-guide/manage-a-service).
8. [MSE – Nacos service management and Push Track](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-service-management/).
9. [MSE – Nacos engine management and security](https://www.alibabacloud.com/help/en/mse/user-guide/nacos/).
10. [MSE – Upgrade Nacos engine and client compatibility](https://www.alibabacloud.com/help/en/mse/user-guide/update-a-nacos-version).
11. [MSE – Manage registry instance lifecycle](https://www.alibabacloud.com/help/en/mse/user-guide/manage-instances).
12. [MSE – Empty list protection and stale-cache trade-off](https://www.alibabacloud.com/help/en/mse/user-guide/empty-list-protection).
13. [MSE – Graceful start, delayed registration and warm-up](https://www.alibabacloud.com/help/en/mse/user-guide/graceful-start).
14. [MSE – Graceful shutdown](https://www.alibabacloud.com/help/en/mse/user-guide/graceful-shutdown).
15. [MSE – Configure graceful start/shutdown in YAML](https://www.alibabacloud.com/help/en/mse/user-guide/use-yaml-to-configure-graceful-start-and-shutdown).
16. [MSE – Nacos client access authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos).
17. [MSE – Nacos authentication controls](https://www.alibabacloud.com/help/en/mse/user-guide/mse-nacos-authentication-authentication).
18. [MSE – Nacos open source console security](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-open-source-console).
19. [MSE – Troubleshoot apps failing to connect to Nacos](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-an-application-fails-to-connect-to-an-mse-nacos-instance).
20. [MSE – Select an instance edition](https://www.alibabacloud.com/help/en/mse/product-overview/select-an-edition).
21. [MSE – Estimate registry connections, QPS/TPS and capacity](https://www.alibabacloud.com/help/en/mse/product-overview/estimate-instance-capabilities).
22. [MSE – Managed Nacos common instance billing overview](https://www.alibabacloud.com/help/en/mse/product-overview/billing-overview-1/).
23. [MSE – Registry migration](https://www.alibabacloud.com/help/en/mse/use-cases/registry-migration/).
24. [MSE – Application migration and MSE Sync](https://www.alibabacloud.com/help/en/mse/use-cases/application-migration/).

### C. Nacos open-source documentation

25. [Nacos – Service discovery naming model](https://nacos.io/en/docs/latest/manual/user/naming/overview/).
26. [Nacos – Instance registration and lifecycle (ephemeral/persistent)](https://www.nacos.io/en/docs/next/manual/user/naming/instance-lifecycle/).

**Ghi nhớ:** Một service discovery triển khai đúng có **hai điều kiện tách biệt**: **Nacos đăng ký/đẩy danh sách instance chính xác**, và **consumer kết nối được tới provider đã chọn và xử lý nghiệp vụ đúng**. Hãy quản lý rõ **namespace/group/service/cluster**, chọn bộ phiên bản **Spring Cloud Alibaba + Spring Cloud + Spring Boot + Nacos** tương thích, dùng **MSE private endpoint và xác thực phù hợp**, kiểm tra **8848/9848**, cấu hình **@LoadBalanced client**, theo dõi **Push track/health/HTTP SLO**, và dùng **graceful start/shutdown** khi rollout. MSE HA và cache giúp giảm rủi ro, nhưng không thay **business health, network security, idempotency và DR plan**.
