# Load balancing phía client và cập nhật danh sách instance với Spring Cloud Alibaba

> **Chương:** Microservices với Spring Cloud Alibaba
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
> **Bối cảnh:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu đến ACK, serverless và tích hợp sự kiện; đồng thời thực hành mở rộng an toàn, giám sát và kiểm soát chi phí.

Một nền tảng học tập có `enrollment-service`, `course-service` và `progress-service` chạy Spring Boot trên Alibaba Cloud ACK/ECS. `enrollment-service` cần gọi `course-service` để xác minh khóa học trước khi ghi RDS. Có thể có ba bản chạy `course-service` ở các Pod IP/port khác nhau:

```text
course-service
  10.20.1.11:8080  (instance A)
  10.20.2.12:8080  (instance B)
  10.20.3.13:8080  (instance C)
```

Nếu hardcode `http://10.20.1.11:8080`, việc Pod A bị thay thế khi rolling deployment sẽ gây timeout. Nếu mỗi request hỏi registry rồi chọn địa chỉ ngẫu nhiên, latency và tải lên registry có thể tăng. Nếu client cache instance list quá lâu, Pod đã stop có thể vẫn bị gọi dù Nacos đã biết nó không còn tồn tại. Nếu chọn theo weight nhưng bộ cân bằng tải chỉ hiểu round-robin, một instance cấu hình weight 10 vẫn không nhận nhiều traffic hơn instance weight 1.

**Câu hỏi chính:** Làm sao client tự chọn một instance khỏe, đồng thời cập nhật đúng danh sách khi có scale-out, scale-in, rolling deployment, health change, metadata/weight change hoặc registry tạm mất kết nối?

Bài này giải thích toàn bộ chuỗi **Nacos registration → subscription/push → Nacos SDK local view → Spring DiscoveryClient/ServiceInstanceListSupplier → Spring Cloud LoadBalancer → RestClient/RestTemplate/WebClient/OpenFeign → HTTP connection pool → downstream**. Tài liệu cũng phân biệt client-side load balancing với ALB/Ingress, chiến lược weight/cluster, cache freshness, retry và giới hạn tính nhất quán trên môi trường phân tán.

**Thời điểm đối chiếu: 29/11/2026.** Spring Cloud Alibaba (SCA) 2025.x có hai dòng chính: `2025.0.x` cho Spring Boot 3.5/Spring Cloud 2025.0 và `2025.1.x` cho Spring Boot 4/Spring Cloud 2025.1. Nacos 3.x, Microservices Engine (MSE) managed Nacos và Spring Cloud LoadBalancer có chi tiết phụ thuộc client/server/SDK version. Những IP, ngưỡng, thời gian và giá trị cấu hình trong lab là **ví dụ**, không phải SLA của Alibaba Cloud.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **client-side load balancing**, **server-side load balancing**, service discovery và gateway routing.
2. Mô tả các thành phần `ServiceRegistry`, `DiscoveryClient`, `ServiceInstanceListSupplier`, `ReactorLoadBalancer` và client HTTP.
3. Nêu các trường Nacos service identity `namespace/group/service/cluster` và instance `ip/port/healthy/enabled/weight/ephemeral/metadata`.
4. Giải thích lifecycle đăng ký, health, hủy đăng ký, timeout và subscription **push + local cache + resync**.
5. Phân biệt Nacos SDK local view với **Spring Cloud LoadBalancer cache** và hệ quả **double caching**.
6. Chọn round-robin, random, weighted, zone-preference và hint/rule theo business requirements.
7. Xây service provider/consumer Spring Boot với Nacos Discovery và `@LoadBalanced` client.
8. Dùng tên dịch vụ logic `http://course-service` thay vì hardcode instance IP/port.
9. Xác minh traffic redistribution khi tăng/giảm replica, thay weight/metadata hoặc disable instance.
10. Thiết kế readiness, graceful shutdown và drain trước khi stop Pod để tránh gọi instance không còn khả dụng.
11. Xử lý zero healthy instances, stale registry view, retry, 503, timeout, non-idempotent POST và registry outage.
12. Thiết kế placement multi-AZ/cluster, VPC connectivity và discovery isolation bằng namespace/group.
13. Thiết kế telemetry cho instance-count divergence, load distribution, 5xx, p95, retry và cache age.
14. Đánh giá khi nào nên dùng ACK Service/ALB thay vì tự động đăng ký từng Pod lên Nacos.
15. Thực hành lab với update instance list, weight, scale-in/scale-out, cache và failover, có ma trận kiểm thử và cleanup.

## 2. Client-side load balancing khác server-side load balancing

### 2.1. Hai mô hình

| Tiêu chí | Client-side | Server-side |
|---|---|---|
| Ai chọn backend? | Mỗi service consumer tự chọn một instance | ALB/Ingress/Proxy chọn backend |
| Client gọi gì? | `http://course-service` được resolve thành `ip:port` bằng Discovery + LoadBalancer | Gọi một VIP/DNS/proxy endpoint ổn định |
| Danh sách endpoint nằm ở đâu? | Trong SDK/DiscoveryClient/caching của consumer | Ở load balancer/controller/proxy |
| Cập nhật thành viên | Nacos subscription/push/poll/cache | EndpointSlice/target group/health checks của proxy |
| Tài nguyên data path | Consumer → provider trực tiếp khi network cho phép | Consumer → proxy → provider |
| Lợi thế | Ít proxy hops, chọn theo metadata/zone, topology-aware | Quản lý tập trung, không cần SDK đặc thù ở caller |
| Rủi ro | Mỗi client giữ stale cache, khác biệt SDK, retry storm | Proxy hop/chi phí và điểm cần vận hành |
| Ví dụ Alibaba Cloud | SCA Nacos Discovery + Spring Cloud LoadBalancer | ALB, ACK Ingress/Service, Cloud-native API Gateway |

```mermaid
flowchart TB
    subgraph ClientLB["Client-side load balancing"]
      C["Enrollment client"] --> REG["Discovery view / Spring Cloud LoadBalancer"]
      REG --> P1["course-service A"]
      REG --> P2["course-service B"]
      REG --> P3["course-service C"]
    end
    subgraph ServerLB["Server-side load balancing"]
      C2["Enrollment client"] --> VIP["ALB / Ingress / K8s Service VIP"]
      VIP --> S1["course-service A"]
      VIP --> S2["course-service B"]
      VIP --> S3["course-service C"]
    end
```

**Cả hai đều có thể tồn tại đồng thời**, nhưng phải hiểu có bao nhiêu tầng đang chọn instance. Ví dụ: caller dùng Spring Cloud LoadBalancer chọn một Nacos service **đăng ký IP của ALB**, sau đó ALB lại chọn Pod; cách này có thêm một hop/độ trễ và không còn tương đương chọn Pod trực tiếp. Không tự thiết kế “cân bằng tải hai lần” nếu không có mục tiêu rõ.

### 2.2. Tại sao cần service discovery?

Trong hệ có autoscaling, địa chỉ của Pod/ECS thay đổi. Registry cung cấp ánh xạ:

```text
logicalServiceId = course-service
namespace = prod-ns
group = LMS_GROUP
cluster = az-a
instances = [
  {ip: 10.20.1.11, port: 8080, healthy: true, enabled: true, weight: 1},
  {ip: 10.20.2.12, port: 8080, healthy: true, enabled: true, weight: 2}
]
```

Consumer chỉ cần service ID. Nacos không thực thi HTTP proxy giữa hai ứng dụng: consumer tự chọn instance qua framework, sau đó **HTTP client trực tiếp mở kết nối** đến địa chỉ được chọn. Vì vậy VPC/SG/network policy vẫn phải cho phép **consumer Pod/ECS → provider IP:port**; registry truy cập được chưa đủ.

### 2.3. Khi nào chọn mô hình nào?

- **Microservices Spring Cloud Alibaba trên ECS/ACK, muốn routing theo zone/metadata/instance weight:** cân nhắc Nacos + client LB.
- **Ứng dụng đa ngôn ngữ không tích hợp Nacos SDK, muốn endpoint ổn định:** dùng ALB/Ingress hoặc Kubernetes Service.
- **Public ingress internet:** ưu tiên ALB/Cloud-native API Gateway + WAF/TLS/Auth; không publish Nacos runtime instance IP public cho client bên ngoài.
- **Service-to-service trong ACK đã có Kubernetes Service DNS và EndpointSlice:** có thể dùng `http://course-service.namespace.svc.cluster.local` và K8s Service LB, không nhất thiết dùng Nacos.
- **Môi trường hỗn hợp ECS và ACK:** Nacos có thể làm registry chung nếu các IP/port công bố đều routable và bảo mật đúng.
- **Cross-region:** không giả định một Nacos namespace hoặc weight giải quyết routing cross-region/DR; cần network, latency, traffic steering, data consistency và failover policy cụ thể.

## 3. Tập trung đúng trách nhiệm của từng thành phần

| Thành phần | Vai trò | Không tự làm gì? |
|---|---|---|
| **Nacos Server / MSE Nacos** | Lưu registry view, nhận registration/heartbeat, push thay đổi | Không proxy từng HTTP request tới provider |
| **Nacos client SDK** | Subscribe/query service, duy trì local service view/cache, reconnect | Không tự bảo đảm mọi HTTP request idempotent |
| **SCA Nacos Discovery** | Kết nối Nacos với Spring `ServiceRegistry/DiscoveryClient` | Không thay mọi thuật toán LoadBalancer |
| **Spring Cloud LoadBalancer** | Lấy instance list, lọc/chọn instance theo supplier/strategy | Không thay business retries/transactions |
| **RestTemplate/RestClient/WebClient** | Thực hiện HTTP tới URI đã chọn | Không tự làm service discovery nếu thiếu @LoadBalanced integration |
| **OpenFeign** | Declarative HTTP client theo service ID, có thể dùng Spring Cloud LoadBalancer | Không tự có đủ LB nếu thiếu starter/dependency |
| **CloudMonitor/SLS/Actuator** | Quan sát list/latency/errors | Không thay readiness hoặc health policies |
| **Sentinel/circuit breaker** | Giới hạn, cô lập, degrade khi upstream lỗi | Không đảm bảo đăng ký/hủy đăng ký instance chính xác |

### 3.1. Chuỗi chọn instance

```mermaid
sequenceDiagram
    participant P as course-service instance
    participant N as MSE Nacos
    participant NC as Nacos client SDK
    participant DC as DiscoveryClient
    participant LB as Spring LoadBalancer
    participant E as enrollment-service
    P->>N: Register(service, ip, port, metadata)
    N-->>NC: Push updated ServiceInfo to subscriber
    NC->>NC: Refresh local view/listeners
    E->>LB: GET http://course-service/v1/courses/42
    LB->>DC: Get instances (via supplier/cache)
    DC->>NC: Query SDK local discovery view
    NC-->>DC: [A, B, C] eligible instance data
    DC-->>LB: ServiceInstances
    LB->>LB: Filter/choose one instance
    LB-->>E: Resolved host:port
    E->>P: HTTP request to selected instance
    P-->>E: Response
```

**Giản lược có chủ đích:** khi Spring LB cache còn hạn, `ServiceInstanceListSupplier` có thể dùng cached list thay vì gọi `DiscoveryClient` mỗi request. Khi Nacos client cache đã cập nhật từ push, LB cache **có thể vẫn chứa snapshot cũ**; độ trễ update nhìn từ ứng dụng không chỉ bằng Nacos push latency.

## 4. Phiên bản SCA/Spring Boot/Spring Cloud và cách chọn baseline

### 4.1. Ma trận tương thích được công bố

| Dòng SCA | Spring Boot | Spring Cloud | Client Nacos theo release notes |
|---|---|---|---|
| `2025.0.x` | `3.5.x` | `2025.0.x` | Nacos 3.0.x theo BOM/release |
| `2025.1.x` | `4.0.x` | `2025.1.x` | Nacos 3.1.x theo BOM/release |
| `2023.0.x` (cũ) | `3.2–3.3` tùy patch | `2023.0.x` | Xem release notes của patch cụ thể |

Theo [SCA release notes 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/), `2025.0.0.0` ghép Spring Cloud `2025.0.0`/Boot `3.5.0`; `2025.1.0.0` ghép Cloud `2025.1.0`/Boot `4.0.0`. **Không chọn Spring Boot 3.5 và SCA 2025.1 chỉ vì cùng “2025”.** Trong production lấy **BOM theo release train** và kiểm support matrix, CVE, Jakarta/Jackson/client API.

### 4.2. Breaking changes có thể làm sai service discovery

- Từ **SCA 2025.1.x**, Nacos module bỏ hỗ trợ **Spring Cloud Bootstrap**: không dùng `bootstrap.yml/bootstrap.properties` để cấu hình Nacos; dùng `application.yml` và `spring.config.import` cho Nacos Config nếu cần.
- Từ **SCA 2025.0.x**, khi dùng `public` namespace/empty namespace ID, nên chạy **Nacos Server 3.x** theo yêu cầu compatibility của SCA docs.
- Từ **SCA 2025.0.x**, Nacos Config/Discovery **HealthIndicator mặc định disabled**; nếu bật phải hiểu tác động với Kubernetes liveness.
- Thuộc tính `spring.cloud.loadbalancer.ribbon.enabled=false` vẫn có trong một số ví dụ legacy, nhưng **không cần lấy Netflix Ribbon làm nền tảng cho ứng dụng mới**; dùng Spring Cloud LoadBalancer.
- Những trang MSE Nacos có ví dụ Spring Boot `2.1.4.RELEASE`/Spring Cloud Greenwich chỉ phản ánh **hướng dẫn cũ**; không copy nguyên Maven dependencies cho hệ mới 2026.

### 4.3. Maven dependencies minh họa: dòng Boot 3.5/SCA 2025.0

Ví dụ Maven `pom.xml` **rút gọn** — sử dụng BOM, không ghim version riêng cho Nacos starter:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.lms</groupId>
  <artifactId>enrollment-consumer</artifactId>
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
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Mục đích:** minh họa version alignment và hai dependencies cần thiết. Khi chạy thật, kiểm artifact/BOM có trong repository, patch security được phép, dependencies của provider/consumer và môi trường Nacos. Ví dụ không yêu cầu tạo project ngoài hai file được giao.

## 5. Nacos naming model: namespace, group, service, cluster, instance

### 5.1. Service identity không chỉ là một chuỗi name

Một Nacos service thường được xác định bởi:

```text
namespaceId + groupName + serviceName
  -> instance list
      clusterName + IP + port + healthy + enabled + weight + metadata + ephemeral
```

| Trường | Ý nghĩa | Ví dụ lab |
|---|---|---|
| `namespace` | Cô lập môi trường/tenant registry | `prod-namespace-id` |
| `group` | Nhóm service thuộc cùng namespace | `LMS_GROUP` |
| `serviceName` | Tên logic để consumer truy cập | `course-service` |
| `clusterName` | Nhóm instance theo vùng/AZ/đơn vị triển khai | `az-a` |
| `ip/port` | Endpoint kết nối thực tế | `10.20.1.11:8080` |
| `healthy` | Registry coi instance còn khỏe theo logic health | `true` |
| `enabled` | Cho phép được discover/chọn | `true` |
| `weight` | Gợi ý phân phối tải tương đối | `3.0` |
| `metadata` | Version, zone, environment, capabilities | `version=v2` |
| `ephemeral` | Instance tạm gắn với client/heartbeat | `true` |

**Namespace/group không tự tạo VPN/network isolation hoặc security permission:** nếu applications có network/credentials sai, registry vẫn có thể bị truy cập chéo. Cần Nacos authentication/authorization, MSE VPC access, RAM/secret controls.

### 5.2. Cluster trong Nacos không tự là Availability Zone của Alibaba Cloud

`clusterName=az-a` là **nhãn logic**. Nacos không kiểm instance thực tế có nằm ở Alibaba Cloud AZ-A không. Nếu khai báo sai hoặc Pods được scheduler chuyển AZ, locality decisions có thể sai. Phải nhất quán metadata/ACK node labels/VPC/instance placement và test real traffic.

### 5.3. Ephemeral vs persistent

Theo [Nacos service registry overview](https://nacos.io/en/docs/latest/manual/user/naming/overview/):

- **Ephemeral:** phù hợp bản chạy ứng dụng động (ECS process, Pod). Trạng thái dựa vào client runtime/gRPC connection hoặc heartbeat; disconnect/timeout có thể làm instance bị xóa, rồi re-register khi kết nối trở lại.
- **Persistent:** phù hợp cấu hình quản trị/health checks theo CP/persistent path, khác lifecycle của Pod ephemeral.
- **Không trộn ephemeral/persistent dưới cùng một service identity** trên Nacos 3.x theo ràng buộc service type; cần thiết kế registry/service trước.
- Khi restart/scale, ứng dụng phải có thông tin IP/port chính xác; sửa “mất instance” bằng cách đăng ký permanent thủ công thường chỉ che nguyên nhân network/SDK.

### 5.4. Healthy, enabled và weight không đồng nghĩa

- `healthy=false`: Nacos đánh giá không khỏe; phần lớn runtime discovery/selection sẽ bỏ qua, **trừ các cơ chế protection đặc biệt**.
- `enabled=false`: bị loại khỏi danh sách khả dụng cho consumers theo semantics Nacos; dùng để drain.
- `weight=0`: trong các client selection hỗ trợ, thường không route traffic; **phải xác minh thuật toán ở client**.
- `weight=10` vs `weight=1`: Nacos **lưu/đẩy metadata**, nhưng không ép HTTP traffic phân phối 10:1 nếu client đang dùng round-robin.
- `metadata.version=v2`: chỉ gợi ý; nếu không có filter/hint/gray policy, request của v1 consumer có thể vẫn rơi vào v2 provider.

**Cảnh báo Protection Threshold:** khi healthy ratio thấp dưới ngưỡng protection, Nacos có thể trả một danh sách rộng hơn và đánh dấu unhealthy như healthy trong protected view để tránh service-list rỗng. Cơ chế ưu tiên availability này **không làm instance bị lỗi thực sự khỏe lại**. Phải quan sát origin of health state khi lỗi lan rộng.

Nguồn: [Nacos Health, Weight, and Metadata](https://nacos.io/en/docs/latest/manual/user/naming/health-and-metadata/).

## 6. Vòng đời đăng ký/hủy đăng ký và cập nhật địa chỉ

### 6.1. Khi provider start

1. Spring Boot web server bind port và sẵn sàng chạy startup lifecycle.
2. Nacos SCA auto-registration dùng `ServiceRegistry/Registration`; tài liệu SCA mô tả event `WebServerInitializedEvent` để thực hiện registration.
3. SDK gửi service identity/IP/port/cluster/weight/metadata/ephemeral tới Nacos.
4. Nacos lưu runtime instance state và phát sự kiện service changed tới subscribers.
5. Consumer nhận push, cập nhật local view, sau đó Spring LoadBalancer có thể thấy danh sách mới tùy cache.
6. Request mới được chọn instance theo rule và mở TCP/HTTP connection tới provider.

**Registration không chắc bằng readiness:** web port mở nhưng database connection/migration/cache warm-up chưa sẵn sàng thì provider có thể nhận request lỗi. Hãy điều khiển registration/readiness/lifecycle cho phù hợp, không chỉ dựa vào “process started”.

### 6.2. Khi provider stop

1. Stop nhận **new requests** và chuyển trạng thái drain/disable/`weight=0` (theo policy và SCA integration).
2. Đợi Nacos push và client caches có thời gian chuyển sang instance còn sống; không giả định mọi subscriber đổi tức thì.
3. Đợi in-flight requests hoàn tất trong deadline; không chấp nhận mới vô hạn.
4. Deregister Nacos/đóng SDK, stop container gracefully.
5. Nếu process crash, Nacos ephemeral cleanup dựa connection/heartbeat timeout; stale callers có thể tiếp tục lỗi trong một cửa sổ.
6. Kiểm rolling deployment không làm số healthy endpoints giảm về 0.

### 6.3. Chuỗi thời gian một thay đổi

```mermaid
sequenceDiagram
    participant P as Provider B
    participant N as Nacos server
    participant SDK as Consumer SDK cache
    participant LB as Spring LB cache
    participant C as Consumer HTTP client
    P->>N: register B / change enabled=false
    N-->>SDK: service change PUSH
    SDK->>SDK: replace local ServiceInfo view
    Note over SDK,LB: LB cache có thể còn snapshot cũ đến TTL
    C->>LB: next service call
    LB-->>C: select from current LB view
    C->>P: call selected host:port (may be stale)
    Note over C,P: Timeouts/retry/graceful drain vẫn cần thiết
```

**Một lần Nacos push không hủy connection đang thực thi**, không buộc HTTP pool đóng mọi keep-alive socket và không hoàn tác side effect đã gửi tới provider cũ. Instance-list freshness chỉ giải quyết việc **chọn endpoint cho request tiếp theo** theo khả năng của client framework.

## 7. Subscription push, local cache và hồi phục khi bỏ lỡ thay đổi

### 7.1. Query khác subscribe

- **Query:** hỏi registry snapshot ở thời điểm gọi; không tự nhận thay đổi trong tương lai.
- **Subscribe:** đăng ký quan tâm một service; Nacos gửi service view hiện tại và tiếp tục **push** khi instance online/offline/health/weight/metadata thay đổi.
- SDK duy trì view ở memory/cache; listener được thông báo theo diff.
- Push là **best-effort trong vòng đời connection**; nếu disconnect, reconnect cần redo subscriptions và re-query để phục hồi state.
- HTTP OpenAPI query không tương đương long-lived SDK subscription; muốn cập nhật chủ động hãy dùng SDK hỗ trợ.

Nguồn: [Nacos Subscription, Push, and Operations](https://nacos.io/en/docs/latest/manual/user/naming/subscription-and-ops/) và [Nacos SDK Runtime Guide](https://www.nacos.io/en/docs/next/manual/user/sdk/runtime-guide/).

### 7.2. Local cache không là nguồn chân lý

Khi Nacos tạm unavailable:
- SDK có thể dùng **last known view** hoặc failover cache để tăng availability tùy cấu hình/version.
- Nếu view đã cũ, Pod chết có thể vẫn được chọn; phải có timeouts/ bounded retries/ circuit breakers.
- Nếu view trống thật, phải **fail fast** có kiểm soát; giữ mãi snapshot cũ có thể che hết downtime và gọi vô tận tới endpoints hỏng.
- Một tính năng Nacos **push-empty protection** có thể tránh thay list có ích bằng thông điệp rỗng bất thường; nhưng cần phân biệt registry outage với service thực sự scale-to-zero.
- Sau reconnect, Nacos SDK phải khôi phục đăng ký và subscriptions; quan sát resubscribe/re-query thay vì restart mọi services ngay.

### 7.3. Nacos Watch property không phải cùng nghĩa với Nacos native push

SCA documentation liệt kê `spring.cloud.nacos.discovery.watch.enabled=false` làm mặc định cho **Spring-side watch**; Nacos SDK có subscription/reconnect mechanism riêng. Không khẳng định “bật watch mới có push” hoặc “tắt watch nghĩa là danh sách không bao giờ đổi” mà không kiểm implementation/version. Trong lab phải quan sát **SDK ServiceInfo change**, `DiscoveryClient.getInstances()` và LB behavior, không suy duy nhất từ tên property.

### 7.4. Failure-tolerance configuration

SCA 2025.x có thuộc tính `spring.cloud.nacos.discovery.failure-tolerance-enabled` trong advanced configuration guide. Khi bật, discovery failure có thể trả **last available list**, giảm full outage khi Nacos jitter. Đây là **trade-off consistency vs availability**, không mặc định nên bật mọi production workload. Kiểm docs đúng patch/version, stale endpoints rate, circuit breaker và maximum acceptable staleness.

## 8. Spring Cloud LoadBalancer: các lớp dữ liệu và chính sách chọn

### 8.1. Đường đi trong Spring Cloud Commons

```mermaid
flowchart TD
    R["RestTemplate / RestClient / WebClient / Feign\nserviceId=course-service"] --> CL["LoadBalancerClient /\nReactorLoadBalancer"]
    CL --> S["ServiceInstanceListSupplier chain"]
    S --> E["Optional request context filters:\nzone / hint / sticky / same-instance"]
    S --> CACHE["Optional Caffeine or Default LB Cache"]
    CACHE --> DISC["DiscoveryClientServiceInstanceListSupplier"]
    DISC --> NACOS["NacosDiscoveryClient → SDK local ServiceInfo"]
    NACOS --> SERVER["MSE Nacos service registry\nsubscription, push, resync"]
    E --> SEL["RoundRobin / Random / Weighted selection"]
    SEL --> HOST["HTTP client to selected ip:port"]
```

**Thứ tự các supplier wrappers rất quan trọng.** Spring Cloud docs khuyên đặt `CachingServiceInstanceListSupplier` hoặc `HealthCheckServiceInstanceListSupplier` **ngay sau supplier lấy instances từ registry**, trước request-specific filters; nếu bọc thứ tự ngược, cached list có thể lưu kết quả đã filter theo request A rồi áp sai cho request B.

### 8.2. Round-robin mặc định

Spring Cloud LoadBalancer dùng `RoundRobinLoadBalancer` làm thuật toán mặc định cho các framework integrations thích hợp:

```text
List = [A, B, C]
Calls 1..9: A, B, C, A, B, C, A, B, C
```

Điều này chỉ là **mô phỏng danh sách không đổi và một client duy nhất**. Trong production:
- Nhiều consumer Pods có round-robin counters **độc lập**, không tạo global round robin.
- Nếu A chậm hơn B, mỗi instance có thể nhận cùng request count nhưng load CPU khác nhau.
- Request lifetime/cache changes/retries làm thống kê không đều trong cửa sổ ngắn.
- Nacos service cluster labels/zone filters có thể thay tập ứng viên.

### 8.3. Random và weighted

- **Random:** chọn ngẫu nhiên trong danh sách eligible; đơn giản, đủ cho nhiều use cases, distribution ổn định hơn khi số requests lớn.
- **Weighted:** xác suất tương đối của instance `i` gần `weight_i / Σweights` nếu thuật toán hỗ trợ và view không đổi.
- **Zone preference:** ưu tiên local AZ/cluster metadata, nhưng có failover policy rõ khi local thiếu instance.
- **Hint/metadata:** chọn version/capabilities/tenant partition; phải có fallback/deny nếu không tìm thấy eligible instance.

Ví dụ instance A weight 3 và B weight 1; trong 10.000 requests độc lập, kỳ vọng xấp xỉ 75% A/25% B, **không phải chính xác mỗi 4 requests là 3:1**. Nếu client vẫn dùng default round-robin, có thể thấy 50:50 dù Nacos hiển thị weight 3 và 1.

## 9. Weighted Nacos load balancing: vì sao chỉnh weight chưa có hiệu lực?

### 9.1. Hai chỗ cần kiểm

Alibaba Cloud MSE có hướng dẫn **11/03/2026** về weight chỉnh trên Nacos nhưng traffic vẫn đều:

1. **Nacos lưu/đẩy weight** là metadata registry.
2. **Client-side framework quyết định có đọc và áp weight hay không.**
3. Trong SCA default setup, nonzero weights có thể vẫn được xử lý như equal traffic; weight 0 thường loại instance.
4. Để dùng Nacos-aware weighted load balancer, bật `spring.cloud.loadbalancer.nacos.enabled=true` theo hướng dẫn MSE.
5. Nếu dùng Spring Cloud LoadBalancer thuần, có `spring.cloud.loadbalancer.configurations=weighted` hoặc supplier `withWeighted()`; phải bảo đảm weight xuất hiện đúng **metadata key** được framework dùng.
6. Kiểm có custom `@LoadBalancerClient` bean/rule khác ghi đè hay không.

Nguồn: [MSE — Instance weight changes not taking effect (2026)](https://www.alibabacloud.com/help/en/mse/support/what-do-i-do-if-the-modified-weight-of-an-application-instance-does-not-take-effect-on-an-mse-nacos-instance), [Spring Cloud LoadBalancer — Weighted selection](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

### 9.2. Cấu hình Nacos-aware (lab)

```yaml
spring:
  cloud:
    loadbalancer:
      nacos:
        enabled: true
```

Đừng bật đồng thời nhiều custom strategies mà không xác định **thứ tự ưu tiên của autoconfiguration**. Nếu nhà cung cấp ứng dụng đã có `@LoadBalancerClient` custom, property trên có thể không được áp dụng như mong đợi.

### 9.3. Weighted ServiceInstanceListSupplier (Spring Cloud thuần)

```java
// Mẫu Spring Cloud LoadBalancer docs; KHÔNG đặt config class trong
// component-scan của @SpringBootApplication trừ khi hiểu child context.
public class WeightedInstanceSupplierConfig {
    @Bean
    ServiceInstanceListSupplier supplier(ConfigurableApplicationContext context) {
        return ServiceInstanceListSupplier.builder()
            .withDiscoveryClient()
            .withCaching()
            .withWeighted()
            .build(context);
    }
}

// Cấu hình áp vào riêng client course-service:
// @LoadBalancerClient(name = "course-service",
//                     configuration = WeightedInstanceSupplierConfig.class)
```

Vì LB uses child contexts per service ID, custom class nên ở package không bị scan toàn cục hoặc không gắn `@Configuration` tùy cách khai báo. Nếu dùng cả SCA Nacos-aware rule và supplier weighted riêng, cần test để chắc chỉ **một lựa chọn chiến lược** chi phối một client.

### 9.4. Canary bằng weight

Thử:
1. A=9, B=1 để ước lượng 90/10 nếu weighted enabled.
2. Quan sát số request đủ lớn, cùng latency/health/zone, phân biệt HTTP requests và kết nối keep-alive.
3. Nếu B error p95 tăng, hạ B weight về 0 hoặc disable theo runbook; đồng thời monitor list propagation.
4. Tránh canary 100% production traffic khi chưa xác minh Nacos watch/cache behavior và fault response.
5. Weight không bảo đảm request có điều kiện theo user/version; nếu cần sticky cohort 10% users, dùng consistent hashing/hint/routing policy có cohort ID và audit, không chỉ random weight.

## 10. Bộ lọc instance và routing theo locality

### 10.1. Zone preference

Một hệ deploy ở hai Availability Zones:

```text
Nacos course-service:
  A1, A2 -> az-a
  B1, B2 -> az-b

Consumer enrollment-service ở az-a:
  ưu tiên A1/A2 để giảm cross-AZ latency
  failover sang B1/B2 nếu az-a không có instance khỏe
```

Ưu tiên local chỉ an toàn khi:
- Đủ capacity local AZ.
- Có failover sang AZ khác nếu service policy cho phép.
- Nacos cluster/metadata đáng tin từ scheduler/infra thay vì label viết tay sai.
- Thực đo chi phí cross-AZ, p95, error rates và RPO/RTO liên vùng.
- Không giả định traffic sẽ chuyển **tức thì** ngay khi mất toàn AZ: registry/SDK/cache/network timeout đều có thời gian.

### 10.2. Hints và version-aware routing

```text
Request: x-release-cohort=pilot-v2 (trusted/app-assigned)
Eligible:
  metadata.version=v2 AND healthy=true AND enabled=true
Fallback:
  route to v1 only if API/schema compatibility approved,
  otherwise controlled failure (do not silently mix incompatible versions).
```

Spring Cloud LoadBalancer có `HintBasedServiceInstanceListSupplier` và các custom metadata filters; cách lấy hint từ headers phải có trust boundary. Không dùng header `X-Release=production-admin` do internet client tự gửi để vượt tenant isolation.

### 10.3. Lựa chọn cùng instance (sticky) có giới hạn

Spring Cloud có request-based sticky session supplier ở một số clients, dựa cookie instanceId. Nhưng:
- Pod bị delete, sticky ID cũ không còn hợp lệ; phải chọn instance mới.
- Session state nên nằm trong Redis/Tair/RDS hoặc stateless JWT, không phụ thuộc một Pod.
- Sticky không bảo đảm instance cũ còn reachable trong rolling updates.
- Nếu hệ cần sticky cho WebSocket/gRPC streams, phải thiết kế connection draining và reconnection, không dùng policy HTTP GET một cách máy móc.

## 11. Hai lớp cache: Nacos SDK và Spring Cloud LoadBalancer

### 11.1. Timeline cập nhật không atomic

Nacos SDK nhận push và thay local `ServiceInfo`. Spring LoadBalancer có thể cache `ServiceInstanceListSupplier` riêng qua Caffeine/default cache. Vì vậy "SDK đã nhận push" **không có nghĩa** LB chọn list mới ngay.

```mermaid
flowchart LR
    N["Nacos changed at t0"] --> PUSH["Push/requery at t1"]
    PUSH --> SDK["Nacos SDK local ServiceInfo"]
    SDK --> DC["DiscoveryClient"]
    DC --> LBC["Optional Spring LB cache until t2"]
    LBC --> SEL["Instance selection at t3"]
    SEL --> HTTP["Request to ip:port"]
```

Giả sử A rời registry ở `t=0`, SDK biết ở `t=0.1s`, nhưng LB còn giữ A/B/C đến `t=30s`. A vẫn **có thể** được chọn trong cửa sổ cache cũ. Đây chỉ là ví dụ để hiểu stale list, **không phải SLA** Nacos.

Theo [Spring Cloud Commons LoadBalancer docs](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html), cache mặc định có **TTL 35 giây** và initial capacity **256** ở phiên bản tài liệu tham chiếu; `spring.cloud.loadbalancer.cache.enabled=false` cho phép tắt lớp LB cache.

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        ttl: 10s
        capacity: 256
```

### 11.2. Tắt LB cache không đồng nghĩa query Nacos Server mỗi request

Nacos SDK đã có local subscribed view. Trong một POC, thử `cache.enabled=false` để giảm double caching; nhưng vẫn phải đo CPU, memory, number of requests, list update latency và ảnh hưởng đến supplier chain. Không giảm TTL quá thấp ở production mà không benchmark.

### 11.3. Supplier ordering quan trọng

Khi có filter theo zone/hint/tenant, tránh cache **danh sách đã lọc theo request A** rồi trả cho B. Spring khuyên đặt `CachingServiceInstanceListSupplier` hoặc `HealthCheckServiceInstanceListSupplier` ngay sau discovery supplier và trước request-based filters.

```java
// Custom supplier chỉ áp cho client cụ thể.
@Bean
ServiceInstanceListSupplier supplier(ConfigurableApplicationContext context) {
    return ServiceInstanceListSupplier.builder()
        .withDiscoveryClient()
        .withCaching()
        .withZonePreference()
        .build(context);
}
```

`HealthCheckServiceInstanceListSupplier` có replay cache của riêng nó; không cộng nhiều caches/health wrappers tùy tiện.

| Lựa chọn | Lợi thế | Rủi ro |
|---|---|---|
| LB cache TTL 35s | Ít churn, chi phí thấp | Stale endpoints có thể tồn tại lâu |
| TTL 5–10s | Hội tụ nhanh hơn | Tăng overhead |
| Tắt LB cache, dùng SDK view | Có thể quan sát Nacos push nhanh hơn | Cần thử performance/filter semantics |
| HealthCheck supplier | Chủ động loại endpoint lỗi | Extra probes/cache và false positives |
| Last-known-view fallback | Service tiếp tục được gọi khi registry down | Gọi dead IP và che scale-to-zero |

## 12. Cấu hình Nacos Discovery cho provider/consumer

### 12.1. Provider `course-service`

```yaml
server:
  port: ${SERVER_PORT:18081}

spring:
  application:
    name: course-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
        namespace: ${NACOS_NAMESPACE:}
        group: ${NACOS_GROUP:LMS_GROUP}
        cluster-name: ${NACOS_CLUSTER:az-a}
        weight: 1
        ephemeral: true
        register-enabled: true

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

- `spring.application.name` là tên logic, `namespace` là **namespace ID**, `group` phải khớp consumer.
- `cluster-name=az-a` chỉ là nhãn, **không được tự kiểm chứng** là AZ-A thật.
- Public/empty namespace ở SCA 2025.0.x cần Nacos Server 3.x theo hướng dẫn compatibility.
- Localhost `127.0.0.1:8848` chỉ dành lab; production dùng private MSE endpoint và credentials an toàn.
- `register-enabled=false` chỉ dùng với ứng dụng không cần tự đăng ký làm provider; đừng bật trên `course-service`.

### 12.2. Consumer `enrollment-service`

```yaml
server:
  port: ${SERVER_PORT:18090}

spring:
  application:
    name: enrollment-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
        namespace: ${NACOS_NAMESPACE:}
        group: ${NACOS_GROUP:LMS_GROUP}
        cluster-name: ${NACOS_CLUSTER:az-a}
    loadbalancer:
      nacos:
        enabled: true
      cache:
        ttl: 10s
      stats:
        micrometer:
          enabled: true
```

`spring.cloud.loadbalancer.nacos.enabled=true` kích hoạt Nacos-aware load balancing theo docs Alibaba MSE, hữu ích cho weight. Nếu có custom `@LoadBalancerClient`, cần kiểm auto configuration precedence; không mặc định mọi property đều tác dụng. Với SCA 2025.1.x, `bootstrap.yml` không còn được dùng cho Nacos; `application.yml`/`spring.config.import` phù hợp hơn. **Service discovery** và **Nacos Config data import** là hai chức năng khác nhau.

## 13. Provider Spring Boot: endpoint thể hiện instanceId

```java
// Demo Boot 3.x; lược bỏ package/imports.
@SpringBootApplication
public class CourseServiceApplication {
    public static void main(String[] args) {
        SpringApplication.run(CourseServiceApplication.class, args);
    }
}

@RestController
@RequestMapping("/v1/courses")
class CourseController {
    @Value("${INSTANCE_ID:course-unknown}")
    private String instanceId;

    @GetMapping("/{id}")
    Map<String, Object> get(@PathVariable long id) {
        return Map.of(
            "courseId", id,
            "title", "Nacos Discovery Lab",
            "servedBy", instanceId);
    }
}
```

Chạy ba instances có cùng `spring.application.name=course-service`, nhưng khác `SERVER_PORT` và `INSTANCE_ID` (ví dụ A:18081, B:18082, C:18083). `servedBy` chỉ để **quan sát lab**, không xuất topology nội bộ cho internet client production. Đây là ví dụ class cấu trúc, cần imports/build wrapper đúng.

## 14. Consumer @LoadBalanced RestTemplate

### 14.1. Bean có interceptor load balancing

```java
@Configuration
class ClientConfig {
    @Bean
    @LoadBalanced
    RestTemplate loadBalancedRestTemplate(RestTemplateBuilder builder) {
        return builder
            .setConnectTimeout(Duration.ofSeconds(1))
            .setReadTimeout(Duration.ofSeconds(2))
            .build();
    }
}
```

### 14.2. Gọi bằng tên service

```java
@RestController
@RequestMapping("/lab")
class EnrollmentLabController {
    private final RestTemplate http;

    EnrollmentLabController(
            @Qualifier("loadBalancedRestTemplate") RestTemplate http) {
        this.http = http;
    }

    @GetMapping("/course/{id}")
    ResponseEntity<String> course(@PathVariable long id) {
        return http.getForEntity(
            "http://course-service/v1/courses/{id}",
            String.class, id);
    }
}
```

`course-service` trong URL được LoadBalancer resolve thành instance IP/port trước khi HTTP đi ra. `new RestTemplate()` không kèm `@LoadBalanced` thường xử lý host này như DNS bình thường và không tìm Nacos. Khi có nhiều RestTemplate beans, dùng `@Qualifier` để tránh nhầm. Ví dụ này chỉ minh họa **GET idempotent**, không biến POST thanh toán thành retryable.

**Khi eligible list rỗng:** tùy HTTP integration có thể trả 503 hoặc exception; ứng dụng nên map thành response có kiểm soát, ghi service ID và reason. Trước khi retry, kiểm tên service, namespace/group, enabled/healthy, Nacos SDK và network.

## 15. RestClient, WebClient và OpenFeign

### 15.1. Spring RestClient (blocking)

```java
@Configuration
class ModernClientConfig {
    @Bean
    @LoadBalanced
    RestClient.Builder lbRestClientBuilder() {
        return RestClient.builder();
    }
}

@Service
class CourseRestClient {
    private final RestClient rest;

    CourseRestClient(
            @Qualifier("lbRestClientBuilder") RestClient.Builder builder) {
        this.rest = builder.build();
    }

    String get(long id) {
        return rest.get()
            .uri("http://course-service/v1/courses/{id}", id)
            .retrieve()
            .body(String.class);
    }
}
```

Cần Spring Cloud version có RestClient integration, đảm bảo bean/builder được apply LoadBalancer interceptor và cấu hình timeouts/TLS/connection pool theo release.

### 15.2. WebClient (reactive)

```java
@Configuration
class ReactiveConfig {
    @Bean
    @LoadBalanced
    WebClient.Builder lbWebClientBuilder() {
        return WebClient.builder();
    }
}

@Service
class ReactiveCourseClient {
    private final WebClient client;

    ReactiveCourseClient(
            @Qualifier("lbWebClientBuilder") WebClient.Builder builder) {
        this.client = builder.build();
    }

    Mono<String> get(long id) {
        return client.get()
            .uri("http://course-service/v1/courses/{id}", id)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

Cần Spring WebFlux và Reactor; không `block()` trên event loop. Reactive retry/circuit/backpressure phải có deadline và kiểm idempotency.

### 15.3. OpenFeign

```java
@FeignClient(name = "course-service")
interface CourseFeignClient {
    @GetMapping("/v1/courses/{id}")
    String byId(@PathVariable("id") long id);
}
```

Cần `spring-cloud-starter-openfeign` và `@EnableFeignClients`; **Spring Cloud LoadBalancer dependency là optional**, phải thêm `spring-cloud-starter-loadbalancer` nếu thiếu. OpenFeign dùng `FeignBlockingLoadBalancerClient` khi integrated. Nếu gắn `url=https://static-host`, client có thể bỏ qua discovery. Feign `Retryer` không đồng nghĩa policy retry của Spring Cloud LoadBalancer/resilience layer; đừng bật retry lặp trên nhiều lớp.

Nguồn: [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html), [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html).

## 16. Health: Nacos health khác readiness, liveness và client health checks

| Loại | Ai đo | Hạn chế |
|---|---|---|
| Nacos `healthy` | Heartbeat/gRPC/registry checker | Không xác nhận mọi business SQL thành công |
| Nacos `enabled` | Operator/management policy | Không tự đổi K8s readiness |
| ACK/K8s readiness | kubelet / EndpointSlice | Không tự bảo đảm Nacos đã loại Pod |
| ACK/K8s liveness | kubelet | Registry outage **không nhất thiết** là lý do restart |
| LB HealthCheck supplier | Consumer probe HTTP | Tạo extra probes, cache riêng và false positives |
| Business p95/5xx | App tracing/SLO | Có thể xấu dù health endpoint 200 |

### 16.1. SCA Nacos HealthIndicator

SCA từ 2025.0.x **disable Nacos Config/Discovery HealthIndicator mặc định**. Có thể bật để quan sát riêng:

```yaml
spring:
  cloud:
    nacos:
      discovery:
        health-indicator:
          enabled: true
```

**Cảnh báo chính thức:** không dùng `/actuator/health` gộp Nacos health thành **Kubernetes liveness probe**. Network jitter đến Nacos có thể làm hàng loạt Pods restart dù app còn phục vụ từ cache, gây cascading failure. Liveness nên là `/actuator/health/liveness`, readiness `/actuator/health/readiness`; giám sát connectivity tới Nacos riêng.

### 16.2. HealthCheckServiceInstanceListSupplier

Spring LoadBalancer có health-check supplier, mặc định probe `/actuator/health` khi không cấu hình path. Hữu ích với static discovery; với Nacos đã cung cấp healthy state, thường **không bắt buộc** và có thể làm tăng network/load. `spring.cloud.loadbalancer.health-check.refetch-instances` có thể kích hoạt delegate refetch nếu list không tự cập nhật; phải kiểm version và số probes. Health supplier có replay cache, tránh đặt thêm caching sai thứ tự.

### 16.3. Vì sao registry healthy nhưng HTTP 5xx?

- Provider đăng ký trước khi DB migration/readiness hoàn thành.
- Pod đang terminate/GC pause nhưng heartbeat chưa timeout.
- Nacos protection threshold trả cả instances thực chất đang lỗi.
- LB cache/HTTP keep-alive còn chọn endpoint cũ.
- RDS connection pool cạn trong nghiệp vụ, nhưng health URL vẫn 200.

**Cách phòng ngừa:** readiness + drain/deregister + cache phù hợp + timeout/circuit breaker + business telemetry. Đừng suy “healthy=true” đồng nghĩa không có 5xx.

## 17. Rolling deployment trên ACK: ngừng nhận traffic trước khi Pod biến mất

### 17.1. Trình tự hợp lý

```mermaid
sequenceDiagram
    participant K as ACK / Kubernetes
    participant P as Old course-service Pod
    participant N as MSE Nacos
    participant C as Enrollment consumers
    K->>P: SIGTERM / termination starts
    P->>P: Transition to draining / readiness false
    P->>N: Disable or deregister when supported
    N-->>C: Change push / resubscription
    Note over C: SDK updates; Spring LB cache may lag
    C->>P: One stale request can still arrive
    P->>P: Finish bounded in-flight requests
    P-->>C: Complete response or controlled reject
    K->>P: Terminate within grace period
```

Đây là **mô hình mục tiêu**, không phải thứ tự atomic được Kubernetes/Nacos đảm bảo. `preStop`, SIGTERM, EndpointSlice update, SDK deregister và cache convergence có thể interleave. **Không stop process trước khi clients có cơ hội bỏ endpoint** nếu muốn giảm connection reset; cũng không giữ Pod vô hạn.

### 17.2. Spring Boot graceful shutdown

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Khi nhận SIGTERM, Boot cố hoàn thành in-flight HTTP requests và dừng nhận mới theo embedded server. Đảm bảo thời hạn `terminationGracePeriodSeconds` đủ cho preStop/drain, response deadlines, cleanup và shutdown. Ngay cả graceful shutdown cũng **không bảo đảm mọi SDK consumer đã refetch** và không giải quyết side effects của request vừa COMMIT nhưng response bị mất.

### 17.3. Deployment ACK lab phác thảo

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: course-service-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: course-service-lab
  template:
    metadata:
      labels:
        app: course-service-lab
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: course-service
          image: registry.example.invalid/lms/course-service:lab-v1
          ports:
            - containerPort: 8080
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: NACOS_SERVER_ADDR
              valueFrom:
                configMapKeyRef:
                  name: nacos-lab-settings
                  key: serverAddr
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 3
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 10
```

**Chỉ là manifest minh họa**: image/ConfigMap/RAM/Secrets/SG/namespace/ports chưa được tạo. Nếu app quản lý health trên port riêng hoặc dùng mTLS/sidecar, sửa probes cho đúng. Một Deployment có readiness probe **không tự đặt Nacos `enabled=false`**, phải kiểm SCA lifecycle, graceful deregistration và cache latency.

### 17.4. Drain dựa vào bằng chứng

Trước khi stop old Pod, đo:
- Thời điểm K8s readiness false.
- Thời điểm Nacos service list không còn old Pod.
- Thời điểm từng consumer SDK nhận service changed.
- Thời điểm Spring LB view cuối cùng không còn old Pod.
- Số calls tới old Pod sau cutoff.
- P99 request duration và thời gian drain.
- Retry/duplicate effects trong rolling update.

Một `preStop: sleep 15` có thể là biện pháp hỗ trợ **trong đúng cấu hình đã đo**, không là guarantee. Nếu cần strict drain, dùng endpoint/drain state, kiểm LB cache TTL và connection-level graceful handling, tránh cho sleep che lỗi logic.

### 17.5. Scale-to-zero

Nếu service scale về 0, Nacos có thể trở thành empty; consumers phải có policy rõ (HTTP 503, fallback/circuit) thay vì giữ stale list mãi. Nacos push-empty protection hoặc discovery fail-tolerance có thể khiến last-known endpoints vẫn tồn tại: **scale-to-zero là tình huống phải kiểm riêng**, không mặc định hoạt động như K8s Service không còn endpoints.

## 18. Registry outage, cache stale và sự đánh đổi availability–consistency

### 18.1. Ma trận failure

| Sự cố | Tình huống consumer nhìn thấy | Cần xử lý |
|---|---|---|
| Nacos unavailable, provider vẫn chạy | Last known view có thể còn dùng được | Serve có quan sát staleness, timeout bounded |
| Nacos unavailable rồi Pod A chết | Cache có A dù A unreachable | Circuit, retry an toàn, fail fast |
| Consumer mới boot khi registry down | Không có valid list | Init/retry có budget; không hardcode IP prod |
| Nacos push bị miss | SDK list stale | Reconnect/requery/resubscribe/SDK logs |
| Nacos split hoặc partial synchronization | Các clients nhìn list khác nhau | Eventual consistency, divergence monitoring |
| Registry trả empty bất thường | Một số clients vẫn giữ last view | Phân biệt protection/fallback với no-service thật |
| Registry trả empty do scale-to-zero | No eligible instances là đúng | 503/circuit, không gọi dead IP vô hạn |
| Wrong namespace/group | Service có trên console nhưng consumer không thấy | Kiểm full identity và auth |
| Weight đổi, traffic vẫn đều | Client rule không áp weight hoặc cache chưa refresh | Bật Nacos-aware rule, verify requests |
| Health protection threshold active | View có unhealthy endpoints | Alert health ratio, don't assume truly healthy |

### 18.2. Last-known-view fallback có hợp lý?

Cho **GET course catalogue** (read-only, có cache) tiếp tục gọi endpoint cũ trong registry outage có thể giúp availability. Cho **payment state transition** đòi correctness/ordering cao, gọi Pod đang đổi schema hoặc đã chết có thể tệ hơn trả 503.

Quyết định theo:
1. Maximum tolerated stale age và cách đo.
2. Backward-compatible deployment contract.
3. Client timeout/circuit breaker/retry budget.
4. Operation idempotency, transaction invariants.
5. Nacos SDK reconnect/resubscribe policy.
6. RPO/RTO/business SLO từng route.
7. Cách nhận biết registry outage vs intentional service deletion.

### 18.3. Không tạo cascading restart

Khi registry down nhưng app còn phục vụ từ cached list, **Kubernetes liveness không nên fail chỉ vì Nacos connectivity**. Nếu toàn bộ ACK Pods đồng loạt restart do health indicator DOWN, hệ thống sẽ mất local cache/in-flight transactions và tăng startup load lên Nacos đang lỗi. Đây là lý do docs SCA 2025.x cảnh báo rõ khi bật Nacos HealthIndicator.

## 19. Retry, timeout, circuit breaker và idempotency

### 19.1. Retry một GET khác retry một POST

```text
GET /v1/courses/42 qua A
A mất kết nối trước response
Retry trên B có thể an toàn nếu GET không có side effect

POST /v1/enrollments qua A
A COMMIT enrollment rồi response timeout
Retry trên B có thể tạo enrollment lần hai nếu thiếu idempotency key
```

Load balancing chỉ chọn endpoint; nó **không chứng minh request trước chưa được xử lý**. Khi outcome unknown, phải dùng business request ID/idempotency table hoặc query source of truth.

### 19.2. Cấu hình Spring LB retry có chủ đích

```yaml
spring:
  cloud:
    loadbalancer:
      retry:
        enabled: false
        # Sau khi có bằng chứng operation an toàn và bounded:
        # max-retries-on-next-service-instance: 1
        # max-retries-on-same-service-instance: 0
        # retry-on-all-operations: false
        # backoff:
        #   enabled: true
```

Ở đây **cố tình disable** retry trong lab để thấy lỗi gốc; không khẳng định Spring Cloud mọi version có default false. Khi bật, kiểm framework HTTP/Feign/WebClient integration, retryable exceptions/status codes, TTL discovery và policy ứng dụng.

### 19.3. End-to-end deadline

```text
HTTP request budget = 1,500 ms (ví dụ)
connect timeout     =   200 ms
read timeout        =   700 ms
backoff/jitter      = bounded
retry on next       = at most 1 for verified idempotent operations
total attempt time  <= original request budget
```

Nếu mỗi tầng gateway + Feign + LB + resilience đều retry 2 lần, một request có thể sinh nhiều downstream attempts và phá p95/cost. Dùng một retry budget tổng, circuit breaker, bulkhead, và giới hạn connection pool.

### 19.4. Circuit breaker không xoá instance trong registry

Sentinel/Resilience4j có thể mở circuit khi một dependency lỗi, nhưng Nacos vẫn có thể hiển thị `healthy=true`. Tương tự, Nacos list mới không có nghĩa circuit tự đóng tức thì. Theo dõi riêng:
- Registry eligibility.
- LB selected instance.
- HTTP connection/circuit result.
- Business response/transaction status.
- Retry count và retry-to-other-instance rate.

### 19.5. Idempotency khi failover

Một consumer gửi POST có thể nhảy sang instance mới sau timeout; phía provider cần unique business key + requestId, xử lý transactionally, không chỉ cache memory dedupe theo instance. Instance A và B phải chia sẻ RDS ledger hoặc backend authoritative khác để cùng nhận ra duplicate.

## 20. Nacos 3.x gRPC và network trên Alibaba Cloud

### 20.1. Nacos client cần nhiều hơn một TCP port

```mermaid
flowchart LR
    C["enrollment-service ECS/ACK"] -->|"HTTP API/login: thường 8848"| H["Nacos HTTP"]
    C -->|"Client gRPC: thường 9848"| G["Nacos gRPC"]
    C -->|"Provider HTTP: ví dụ 8080"| P["course-service Pod/ECS"]
    H --- G
```

Theo [Nacos 3.x deployment docs](https://nacos.io/en/docs/latest/manual/admin/deployment/deployment-overview/) khi dùng default main port 8848:

| Port | Vai trò | Ai nên được truy cập |
|---|---|---|
| `8848` | Nacos HTTP OpenAPI/admin/selected auth flows | Internal clients/tools |
| `9848` | **Client gRPC** (+1000 từ main port) | Nacos SDK clients |
| `9849` | Server-to-server gRPC | Registry servers only |
| `7848` | JRaft/server consensus | Registry servers only |
| `8080` | Nacos 3.x Console | Management network only |

**MSE managed endpoint có thể khác port/topology mặc định**; đọc console/SG requirements. Nếu đặt Nginx/VIP phía trước Nacos, client gRPC port cần **TCP forwarding**, không HTTP reverse proxy thông thường. Đừng mở Nacos ports ra public internet vì một ví dụ localhost hoạt động.

### 20.2. “curl 8848 trả 200” vẫn chưa đủ

HTTP API có thể hoạt động trong khi gRPC port bị block, khiến SDK không subscribe/push/reconnect được. Cần kiểm kết nối cả registry HTTP và **client gRPC**, xác thực/ACL, VPC/SG/network policies, rồi kiểm **consumer→provider IP/port**. Nacos list có 10.20.1.11:8080 không giúp nếu source ECS không có route đến Pod IP đó.

### 20.3. MSE Nacos managed vs self-hosted

| Tiêu chí | MSE managed | Nacos tự vận hành |
|---|---|---|
| Provision/upgrade/quorum | Theo Edition/SLA của Alibaba Cloud | Đội SRE tự quản lý |
| Nacos SDK semantics | Vẫn là Nacos client/registry | Như managed nếu cùng version/config |
| IAM/network | RAM cho cloud resources + registry auth/VPC | Tự triển khai auth/TLS/SG/console |
| Cost | MSE SKU/instance/traffic/ops | ECS/ACK/storage/registry DB/operations |
| Failure handling | Caller vẫn cần cache/timeout/CB | Caller vẫn cần |
| Phù hợp | Production muốn giảm vận hành Nacos | Lab hoặc đặc thù self-managed |

Các trang MSE Spring Cloud example cũ đôi khi vẫn minh họa Spring Boot 2.x/Greenwich; **không dùng versions đó cho app mới 2026**. Lấy SCA BOM tương thích dòng Boot hiện tại.

## 21. ACK Kubernetes Service, MSE Nacos và hybrid ECS/ACK

### 21.1. Hai service discovery sources

| Tình huống | Discovery phù hợp |
|---|---|
| Chỉ có ACK, mọi caller cùng cluster | Kubernetes Service DNS/EndpointSlice có thể đủ |
| Spring Cloud Alibaba microservices trải ECS + ACK | Nacos là registry đa runtime thuận tiện |
| Public client từ internet | Cloud-native API Gateway/ALB, không Nacos SDK |
| Multi-language services có K8s SDK khác nhau | Service DNS/proxy hoặc mesh thay vì ép tất cả dùng Nacos |
| App cần version/weight/metadata routing ở client | Nacos + Spring LB theo policy rõ |
| Service mesh sidecar đã làm LB | Tránh hai thuật toán LB độc lập không kiểm soát |

### 21.2. IP registration trong ACK

Nacos thường đăng ký Pod IP/port; phải bảo đảm:
- Consumer ECS/ACK có network route tới IP này (CNI/VPC overlay khác có thể không routable).
- Không đăng ký `127.0.0.1` hoặc NodeIP sai từ container.
- Nếu Pod có dual-stack IPv4/IPv6, kiểm thuật toán lựa chọn IP. SCA 2025 Nacos docs có `spring.cloud.nacos.discovery.ip-type` cho IPv4-only/IPv6-only.
- Nếu dùng Kubernetes Service VIP làm Nacos instance address, client LB không còn chọn Pod riêng từng địa chỉ; phải xem thiết kế có thật sự cần hai LB layers.
- NetworkPolicy/SG cho phép port HTTP thực, khác với port Nacos registration.

### 21.3. Tránh double discovery và double health checks

Ví dụ một request:

```text
Spring LB chọn Nacos instance B
  ↓
B là Kubernetes Service ClusterIP
  ↓
kube-proxy/Service chọn Pod C
```

Trong cấu hình này, weight của "Nacos instance B" không tương đương weight tới Pod C; dashboard theo `servedBy` phải đo instance thực. Nếu muốn phân phối trực tiếp theo Nacos Pod metadata, phải register endpoints Pod thật và đảm bảo routability.

### 21.4. Multi-AZ và network cost

Ưu tiên same-zone có thể giảm latency/cross-AZ traffic, nhưng **không cô lập availability**. Cần:
- Anti-affinity/topology spread để có replicas ở nhiều AZ thực tế.
- Đặt Nacos `clusterName`/metadata khớp vị trí.
- Fall back zone khác có policy và budget.
- Load tests trong lúc tắt một zone.
- Tính network cross-zone, extra replicas, MSE/ACK/ALB/OSS/RDS traffic và SLO.

## 22. Thiết kế metadata, weight và gray release an toàn

### 22.1. Metadata contract

Một instance có thể đăng ký:

```json
{
  "serviceName": "course-service",
  "clusterName": "az-a",
  "healthy": true,
  "enabled": true,
  "weight": 3,
  "metadata": {
    "version": "v2",
    "releaseTrack": "canary",
    "protocol": "http",
    "zone": "cn-zone-a"
  }
}
```

**Đây là bản ghi ví dụ**, không phải toàn bộ response của Nacos API. Khi thay weight hoặc metadata qua console/Admin API, Nacos operational metadata có thể **ưu tiên hơn** metadata đăng ký từ SDK và có retention theo policy; không suy rằng pod restart sẽ tự xóa override đã đặt trước đó.

### 22.2. Version-aware routing không chỉ weight

Nếu v2 thay response schema không tương thích v1, route 10% request ngẫu nhiên vào v2 có thể làm một số caller fail. Thay vào đó:
- Pin cohort/headers tin cậy theo version compatibility.
- Tách serviceName hoặc route theo contract nếu cần.
- Kiểm schema backward/forward compatibility.
- Kiểm fallback khi không còn instance v2.
- Một consumer mới phải được xác định có được gọi provider cũ không.
- Không dùng user-supplied `X-Version: admin` làm trusted routing hint.

### 22.3. Đổi weight nhưng traffic không đổi

Checklist:
1. Kiểm Nacos console instance đúng namespace/group/service/cluster.
2. Kiểm weight mới trong SDK discovery view.
3. Kiểm Nacos-aware LB `spring.cloud.loadbalancer.nacos.enabled=true` và custom LB override.
4. Kiểm Spring LB cache TTL hoặc supplier dùng metadata đúng.
5. Kiểm tất cả eligible instances có `enabled=true` và `healthy=true`.
6. Kiểm zone preference/sticky/hints đang làm tập candidates khác.
7. Đếm **requests được phục vụ** theo instance trong nhiều giây/phút, không nhìn một vài mẫu.
8. Quan sát p95/error/CPU: "weight=10" không phải 10 lần throughput nếu downstream nghẽn.

Nguồn: [Alibaba MSE — Instance weight changes not taking effect](https://www.alibabacloud.com/help/en/mse/support/what-do-i-do-if-the-modified-weight-of-an-application-instance-does-not-take-effect-on-an-mse-nacos-instance).

## 23. Observability: nhìn cả registry view và traffic thực tế

### 23.1. Metrics cốt lõi

| Metric (tên ví dụ) | Ý nghĩa | Alert |
|---|---|---|
| `nacos_connected_clients` | Số SDK clients connected | Bất thường giảm |
| `nacos_service_instance_count` | Tổng registered instances | Đột ngột zero |
| `nacos_service_healthy_count` | Instances registry cho là healthy | Healthy ratio thấp |
| `nacos_push_latency_ms` | Từ thay đổi đến SDK nhận | High P95 |
| `sdk_instance_count` | Consumer-local view size | Divergence với Nacos |
| `lb_instance_count` | Số eligible trong LB supplier | Cache stale |
| `lb_selected_total` | Request count theo instance/AZ | Skew/weight mismatch |
| `lb_no_server_available_total` | Không có eligible endpoint | Discovery outage |
| `downstream_http_p95` | Latency tới provider | Tail latency tăng |
| `downstream_5xx/reset_timeout` | Provider/network errors | Crash/stale/list errors |
| `retry_attempts_total` | Retry multiplier | Retry storm |
| `circuit_breaker_open` | Dependency health | Availability issues |
| `registry_reconnect_total` | Nacos SDK reconnect events | Connection instability |
| `http_pool_pending` | Pool saturation | Too many concurrent calls |
| `termination_stale_calls_total` | Calls tới terminating instance | Drain/cache problem |
| `mse_registry_cost` | MSE running costs | Budget trends |

**Đây là tên metrics gợi ý**, không phải tất cả đều là CloudMonitor built-in counters. Có metric do Spring Micrometer/OTel SDK cung cấp, metric do app tự export hoặc Nacos/MSE cung cấp. Cần mapping thực trong stack.

### 23.2. Spring LoadBalancer Micrometer

Spring Cloud LoadBalancer có `spring.cloud.loadbalancer.stats.micrometer.enabled`; để dùng cần Micrometer dependencies và metrics registry, kiểm version/auto-config. Hạn chế tag theo full URL path chứa user IDs (high-cardinality, PII); dùng route templates/service ID/zone.

```yaml
spring:
  cloud:
    loadbalancer:
      stats:
        micrometer:
          enabled: true
```

### 23.3. Tính freshness của instance list

```text
RegistryChangeAt = time when Nacos observes new list
SdkObservedAt    = time when consumer SDK listener sees it
LbObservedAt     = first time LB supplier no longer returns old list
LastOldCallAt    = last request to removed instance

SDK propagation lag = SdkObservedAt - RegistryChangeAt
LB cache convergence = LbObservedAt - SdkObservedAt
Stale-call window = LastOldCallAt - RegistryChangeAt
```

Dùng synchronized clocks/log correlation; không giả định latency âm do đồng hồ các Pods lệch là cải thiện thật. Với Nacos SDK push phải đo cache/status changes từ nơi có thể instrument, không chỉ đếm HTTP 200.

### 23.4. Logging/tracing an toàn

- Dùng trace IDs nối enrollment consumer đến selected course-service instance.
- Log service ID, instance ID/zone dưới quyền, duration/error reason và retry attempt.
- Không log Nacos username/password/AccessKey/SecretKey/JWT RDS credentials.
- Tránh Prometheus label mọi request ID hoặc Pod IP raw trong hệ hàng triệu requests.
- SLS/Managed Service for OpenTelemetry có phí theo usage/retention; chặn log toàn bộ payload chứa dữ liệu học viên.

## 24. SLO về service discovery và failure budget

Ví dụ cho course service (đều là **giả định lab**):

```text
Success rate of GET /v1/courses/{id}:          >= 99.9%
Downstream GET p95:                            < 200 ms
Registry view convergence p95 after register: < 5 s
LB view convergence p95 after removal:         < 15 s
Stale calls to removed Pod after 30s:          < 0.1%
Service no-instance error ratio:               < 0.01%
Circuit-breaker open duration:                 observable
Provider rolling update:                      no prolonged 5xx spike
```

**Không có số nào là Nacos/MSE SLA.** Phải đo từng lớp, bao gồm cache TTL, client network, traffic volume, sample size, autoscaling và backpressure. Một workload cần strict no-stale-call 0 ms có thể không phù hợp với **eventual service discovery**; hãy dùng proxy/drain contracts/stronger orchestration phù hợp thay vì mong Nacos push giải quyết atomicity.

## 25. Capacity và chi phí khi client-side load balancing

### 25.1. TCO model

```text
Monthly total cost =
    MSE Nacos instance edition / capacity / backup / network
  + ACK worker nodes / ECS instances
  + cross-zone/cross-region network traffic
  + RDS/OSS downstream throughput cost
  + retries and duplicate requests
  + logging, metrics, tracing, SLS retention
  + ops/incident/debugging of stale registry views
  + extra capacity for rolling updates and failover
```

### 25.2. Cache TTL ảnh hưởng chi phí gián tiếp

Một cache TTL thấp có thể làm client CPU/filter/supplier activity tăng; TTL quá dài có thể làm stale calls/timeouts/retries tăng. Nếu Nacos SDK local cache đã đủ, tắt LB cache có thể tối ưu convergence, nhưng phải benchmark và đo resource usage. **Không tối ưu chỉ bằng số Nacos server requests/s**, vì user-facing 5xx/p99 và lỗi during drain là chi phí nghiệp vụ quan trọng.

### 25.3. Ví dụ sizing giả định

Giả sử có 20 consumer Pods, mỗi Pod gọi 100 requests/s tới `course-service` (tổng 2.000 rps). Có 5 provider Pods, giả sử phân bố đều:

```text
Average per provider = 2,000 / 5 = 400 rps.

Nếu 2 providers trong một AZ bị loại:
Remaining providers = 3
Average per remaining provider = 2,000 / 3 ≈ 667 rps.

Nếu mỗi provider đã gần giới hạn 500 rps:
Failover gây overload, dù LoadBalancer chọn đúng eligible list.
```

**Con số minh họa, không phải benchmark.** Để chịu AZ failure, cần overprovisioning/elastic scaling, circuit/backpressure và có thể limit load. Đúng instance list không có nghĩa đủ capacity.

### 25.4. Bảng quyết định MSE vs K8s-only vs ALB

| Phương án | Ưu | Nhược |
|---|---|---|
| Kubernetes Service native | Đơn giản cho ACK-only, DNS/EndpointSlice managed | Không tự có Nacos metadata/weighted routing của Spring |
| MSE Nacos + Spring client LB | Dynamic discovery qua ECS/ACK, weight/metadata/SDK | Client cache/SDK operations, MSE billing và network |
| ALB/Cloud-native Gateway | Proxy L7 tập trung, access policy/metrics | Proxy hop, target management/cost |
| Service mesh | Centralized policy/service routing/observability | Sidecar/control-plane complexity, cần tránh double LB |
| Self-host Nacos | Full control/version, lab dễ thử | SRE patch/quorum/HA/security/TCO |

Chọn theo số runtimes, yêu cầu routing, SLA, team vận hành và TCO. Một dự án ACK chỉ có vài services có thể dùng Kubernetes Service thay vì thêm MSE Nacos nếu không cần Spring-specific discovery.

## 26. Lab A — Service discovery và round-robin với ba providers

**Mục tiêu:** xác nhận logical hostname được resolve bằng Nacos và một consumer có thể gọi nhiều provider instances mà không biết IP/port từng instance.

### 26.1. Điều kiện

- Nacos 3.x lab hoặc MSE Nacos managed instance **được phê duyệt**; đúng Region/VPC/permissions, ngân sách và kế hoạch cleanup.
- Java 21, Maven, code demo provider/consumer trong mục 13–15 được đặt trong **project lab riêng** (không phải tự sinh thêm file của module hiện tại).
- Ba provider processes cùng `spring.application.name=course-service` nhưng port khác nhau; một consumer `enrollment-service`.
- Với Windows PowerShell, mỗi command startup chạy **trong terminal riêng**; với Linux/macOS dùng cách đặt env của shell tương ứng.
- Namespace/group/credentials được cấp đúng; không mở Nacos console/SDK ra internet.
- VPC/SG cho consumer connect được Nacos HTTP+gRPC và provider HTTP endpoint.

### 26.2. Quy trình

1. Tạo/đăng nhập Nacos 3.x lab, xác định namespace ID, group `LMS_GROUP`, các client endpoints.
2. Chuẩn bị dependencies theo `pom.xml` mục 4: Nacos Discovery + Spring Cloud LoadBalancer + Web/Actuator.
3. Chạy provider instance A: `SERVER_PORT=18081`, `INSTANCE_ID=course-A`.
4. Chạy provider B: `SERVER_PORT=18082`, `INSTANCE_ID=course-B`.
5. Chạy provider C: `SERVER_PORT=18083`, `INSTANCE_ID=course-C`.
6. Kiểm trong Nacos UI có ba instances với `enabled=true`, `healthy=true` và đúng group/cluster, đúng IP/port.
7. Chạy consumer `SERVER_PORT=18090` với tên `enrollment-service`.
8. Gọi `GET http://localhost:18090/lab/course/42` nhiều lần và ghi trường `servedBy`.
9. Nếu đang dùng Nacos-aware weighted selector và cả ba weights bằng 1, traffic nên **xấp xỉ đều** sau đủ mẫu; không yêu cầu 3 requests đầu đúng A/B/C, vì mỗi process có state và caches.
10. Ghi instance IDs, số requests, errors, p95, Nacos SDK connection state và LB cache config để làm baseline.

**PowerShell minh họa** (chạy trong các terminal khác nhau, khi đã có hai ứng dụng lab):

```powershell
# Terminal A: provider
$env:NACOS_SERVER_ADDR = "127.0.0.1:8848"
$env:NACOS_GROUP = "LMS_GROUP"
$env:INSTANCE_ID = "course-A"
$env:SERVER_PORT = "18081"
mvn spring-boot:run

# Terminal B: thay INSTANCE_ID=course-B, SERVER_PORT=18082 rồi run.
# Terminal C: thay INSTANCE_ID=course-C, SERVER_PORT=18083 rồi run.
# Terminal D: consumer, SERVER_PORT=18090 rồi run ở project consumer.
```

```powershell
# Chỉ gọi consumer lab đã xác minh.
1..30 | ForEach-Object {
  curl.exe -s http://127.0.0.1:18090/lab/course/42
}
```

Lưu ý: nếu dùng MSE private endpoint, bản local máy cá nhân có thể **không truy cập VPC** được. Hãy dùng ECS/ACK lab có network đúng, không mở public Nacos vì tiện.

### 26.3. Kết quả kỳ vọng

- Các provider xuất hiện trong Nacos với đúng service identity.
- Consumer không hardcode các port 18081/18082/18083 trong URL.
- Response có `servedBy` thuộc tập {course-A, course-B, course-C}, và một số requests được phân phối sang nhiều instances.
- Khi xóa một provider khỏi lab, sau thời gian hội tụ, response không còn instance đã xóa.
- Nếu Spring Cloud LoadBalancer dependency thiếu, logical URL có thể lỗi DNS/no loadbalancer; bổ sung dependency rồi test lại.

## 27. Lab B — Scale-out, scale-in và thời gian cập nhật instance list

**Mục tiêu:** chứng minh registry list, SDK local view và LB selected candidates thay đổi **không cùng thời điểm**; lượng stale traffic phải đo.

### 27.1. Setup

Bắt đầu với A/B running, C chưa chạy. Giữ 10–20 requests/s **chỉ trên localhost/lab** để ghi `servedBy`, timestamp và HTTP status. Không stress MSE shared instance hay API production.

### 27.2. Scale-out

1. Ghi t0 và số instances trước khi chạy C: expected 2.
2. Khởi động C, chờ Nacos đăng ký và nhận healthy.
3. Ghi t1 khi **Nacos UI** thấy instance C.
4. Ghi t2 khi SDK subscription/listener có C (nếu instrument được).
5. Ghi t3 khi LB chọn C lần đầu trong sample requests.
6. Tính `t2-t1` và `t3-t1` theo synchronized clocks; nếu chưa instrument SDK, đánh dấu “chưa đo”, không bịa độ trễ.
7. Kiểm C có kết nối đúng VPC/port nếu Nacos thấy C nhưng HTTP tới C timeout.
8. Kiểm `weight`, `enabled`, zone/hints nếu C không nhận traffic.
9. Ghi kết quả và lặp tối thiểu vài lần trong lab.

### 27.3. Scale-in

1. Đặt C thành `enabled=false` qua Nacos console (nếu quyền/edition cho phép), hoặc dừng C gracefully.
2. Ghi t4 khi registry list loại C khỏi eligible view.
3. Theo dõi request tiếp tục được chọn C sau t4.
4. Ghi t5 là thời điểm không còn stale calls tới C (với traffic đủ mẫu); lưu LB cache TTL.
5. Chạy lại với `spring.cloud.loadbalancer.cache.enabled=false` hoặc TTL 5–10 giây (chỉ một biến mỗi lần).
6. So sánh stale-call window, p95 HTTP, CPU/calls to discovery; không mặc định TTL ngắn hơn luôn tốt hơn.
7. Nếu một Pod crash không deregister ngay, đo độ trễ Nacos ephemeral cleanup và service view update riêng.
8. Khôi phục baseline A/B/C, kiểm không còn overrides vận hành.

**Phân biệt:** Nacos UI còn instance nhưng `enabled=false` có thể không được trả trong eligible runtime view; UI instance count không nhất thiết bằng **số endpoints được LB chọn**.

## 28. Lab C — Weight, cluster và chiến lược chọn instance

**Mục tiêu:** đổi weight có tác dụng đúng khi client có Nacos-aware weighted routing, đồng thời không nhầm weight với CPU/availability.

### 28.1. A/B weight 3:1

1. Hai instances `course-service` A/B cùng cluster, cùng health/enable, trọng số A=3, B=1.
2. Bật `spring.cloud.loadbalancer.nacos.enabled=true` tại consumer; tạm tắt sticky/zone filters đặc biệt.
3. Gửi một tập requests GET giả đủ lớn (ví dụ 2.000+ requests trong giới hạn lab/owner cho phép).
4. Tính tỷ lệ từ `servedBy`; mục tiêu xác nhận **xu hướng 75/25**, không yêu cầu chính xác 75.00%.
5. Tắt Nacos-aware rule/đổi về round-robin default, lặp lại; có thể gần 50/50 dù Nacos vẫn có weight.
6. Khôi phục weight A=B=1; kiểm không còn override sau lab.

### 28.2. Weight 0

1. Cho B `weight=0` trong lab; kiểm caller không chọn B nếu selector loại zero weight.
2. Đọc Nacos SDK list có còn B nhưng weight=0 hay không.
3. Quan sát LB selected count và errors, không chỉ UI.
4. Nếu B vẫn nhận traffic, kiểm custom LoadBalancer strategy, Caffeine cache TTL, other consumers/clients, direct URLs và Kubernetes Service layer.
5. Chỉ dùng console/Admin API của service lab; không chỉnh trọng số production ngoài change window.

### 28.3. Cluster locality

1. A1/A2 đăng ký `clusterName=az-a`, B1/B2 `clusterName=az-b`.
2. Consumer gắn cluster `az-a` và Nacos-aware LB, đo tỷ lệ chọn local cluster.
3. Tắt A1/A2 bằng lab controls, kiểm B1/B2 có được chọn theo fallback policy không.
4. Nếu có zone filter hard-only làm empty list, trả 503 có chủ đích; không giả định mọi thuật toán tự fallback.
5. Kiểm network AZ thật; clusterName sai/được gán thủ công có thể khiến caller đi cross-AZ trái ý định.

**Canary release v2:** nếu có v2 không backward-compatible, trọng số ngẫu nhiên không đủ; thiết kế version/gray routing theo contract và cohort đáng tin.

## 29. Lab D — Nacos lỗi, gRPC bị chặn và stale-cache behavior

**Mục tiêu:** hiểu cách SDK local cache và Spring LB cache phản ứng khi registry mất kết nối **mà providers vẫn khỏe**, và khi stale endpoints xuất hiện.

### 29.1. Điều kiện an toàn

Chỉ làm trên **Nacos lab độc lập** hoặc instance được owner phê duyệt cho chaos tests; không dừng shared MSE registry production. Nếu không được phép, thiết kế test plan/simulation mà không thay đổi cloud resources.

### 29.2. Các bước

1. Khi registry hoạt động, consumer/three providers chạy và đã subscribe service.
2. Kiểm GET success, SDK list đủ ba instances.
3. Giả lập registry connection loss **trên client lab** (network policy/isolated proxy), giữ providers vẫn running.
4. Quan sát client còn gọi được A/B/C bao lâu, source của cached view và error rates.
5. Restart một provider trong lúc registry unreachable; đo xem client có tiếp tục chọn **stale IP** không.
6. Kiểm bounded timeout/circuit breaker, không retry không giới hạn.
7. Khôi phục registry client connectivity, đo resubscribe/re-registration và list convergence.
8. Thử tình huống chỉ HTTP port 8848 accessible còn gRPC client 9848 blocked trong network lab, ghi kết quả SDK (không chỉ `curl`).
9. So enabled vs disabled `failure-tolerance-enabled` **chỉ nếu property có trong patch version** và policy cho phép.
10. Kiểm logs không chứa Nacos credentials, và liveness của app không bị nối với registry DOWN.
11. Khôi phục connectivity, cleanup network rules; xác minh mọi client lại thấy đúng danh sách.
12. Lưu timeline/causes/evidence cho báo cáo lab.

### 29.3. Bài học

- **Nacos SDK local view** có thể cho phép graceful degraded service khi registry lỗi.
- **Spring LB cache** có thể làm tăng stale period ngay cả sau SDK đã reconnect.
- **Heartbeat/connection cleanup** của Nacos có eventual delay, không là strong consensus cho business transactions.
- Registry available không đủ: consumer có thể thiếu route tới provider IP.
- Registry outage không hợp lý để restart hàng loạt Pods bằng K8s liveness probe.

## 30. Lab E — ACK rolling deployment và graceful drain

**Mục tiêu:** không chỉ “3 Pods Ready” mà còn đo số requests gửi tới Pod đang terminate.

### 30.1. Chuẩn bị

- ACK namespace **lab riêng**, Deployment manifest mục 17 được sửa image/ConfigMap/credentials đúng; MSE Nacos sandbox.
- Service Pod log `instanceId`, request ID, startedAt, response status.
- Consumer workload liên tục gọi GET vô hại với traffic rate nhỏ được duyệt.
- `terminationGracePeriodSeconds` và Spring graceful shutdown configured.
- Monitoring biết tách liveness, readiness và Nacos connectivity.

### 30.2. Bài thực hành

1. Triển khai 3 replicas course-service v1, xác minh Nacos registration và readiness UP.
2. Ghi baseline Nacos list/consumer LB view/latency/retries.
3. Triển khai v2 với rolling strategy `maxUnavailable:0` và `maxSurge:1` (lab).
4. Ghi thời điểm v2 Pod Ready, Nacos mới register, traffic chuyển sang v2.
5. Ghi thời điểm v1 Pod nhận SIGTERM, readiness false, deregister.
6. Đếm mọi request rơi vào v1 đã terminate hoặc trả connection reset.
7. Nếu có stale calls, kiểm SDK push, LB TTL, HTTP pool keepalive và drain grace.
8. Lặp lại khi `spring.cloud.loadbalancer.cache.enabled=false` trong lab (đổi một biến).
9. Test v2 fail readiness, verify rollout không xóa tất cả v1 healthy instances.
10. Khôi phục v1 hoặc rollout tiếp sau khi p95/5xx và business correctness pass; xóa workload/namespace lab theo owner.

### 30.3. Tiêu chí đạt

- Không có request nào làm rò rỉ dữ liệu hoặc tạo side effects lặp vì retry.
- Thời gian update list được ghi bằng số đo có timestamp rõ.
- HTTP 5xx/timeout được giải thích/giới hạn trong policy đã phê duyệt.
- Probe không gây Pod restart cascade khi registry connection jitter.
- Có rollback path và capacity/headroom khi cùng tồn tại v1/v2.

## 31. Lab F — Spring client timeout/retry và zero-instance

**Mục tiêu:** giải thích lỗi caller mà không tăng retry vô kiểm soát.

1. Khởi chạy A/B healthy, consumer retry **disabled**.
2. Dừng A đột ngột (chỉ trên lab), kiểm behavior của các requests còn chọn A từ cache.
3. Bật retry **chỉ cho GET idempotent** và giới hạn một lần trên next instance; đo error vs total downstream attempts.
4. Nếu Spring HTTP client đã retry ở layer khác, tắt một layer để không nhân retry attempts.
5. Tạo endpoint demo `POST /lab/idempotent-operation` có request ID/durable dedupe giả và intentionally timeout after commit.
6. Xác minh retry POST không tạo hai business side effects; nếu không có dedupe, **không bật retry**.
7. Tắt/deregister toàn bộ A/B → no eligible instance, response có kiểm soát `503` hoặc client exception mapping.
8. Không fallback vào IP của deleted Pod từ file cấu hình hardcoded.
9. Khởi động lại A, đo discovery/health/first successful call latency.
10. Kiểm metrics/alerts, cleanup client-side retry config về baseline lab.

## 32. Troubleshooting: xác định lớp gây lỗi

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| `No instances available` nhưng Nacos UI có service | Sai namespace/group/serviceName | So exact service identity |
| Provider không đăng ký | `register-enabled=false`, wrong endpoint, auth | Startup registration logs, connection |
| Provider đăng ký sai port | `server.port`/`discovery.port` override | Nacos instance ip/port và app bind |
| Provider đăng ký `127.0.0.1` | Container NIC/IP detection sai | CNI PodIP vs NodeIP, discovery.ip |
| Provider visible nhưng consumer HTTP timeout | Không route được Pod IP/SG/NetworkPolicy | Test consumer→provider address:port |
| Consumer chỉ curl 8848 được, Nacos SDK không update | gRPC 9848 blocked/misproxied | Test gRPC connection and Nacos client logs |
| Nacos push có đến nhưng LB vẫn chọn Pod cũ | LB cache TTL stale | Compare SDK view vs LB supplier |
| Nacos registry trả list mới nhưng consumer không thấy | SDK reconnect/subscription missing | Trace subscribe/requery/redo |
| `watch.enabled=false` bị hiểu là Nacos push disabled | Nhầm Spring watch và Nacos SDK subscription | Test actual SDK listener/List |
| `healthy=true` nhưng requests 5xx | Readiness/DB outage/protection threshold | App business health, K8s probes |
| `enabled=false` nhưng traffic còn tới instance | LB cache/keep-alive/concurrent inflight | LastOldCallAt, cache TTL, drain |
| Weight 9:1 nhưng traffic 50:50 | Nacos-aware weighted rule chưa bật | `nacos.enabled`, custom LB |
| Weight=0 mà vẫn thấy requests | Stale LB cache/other route/ALB layer | Per-client instance selection traces |
| Nacos cluster=az-a mà request đi az-b | Label sai, fallback hoặc mixed zones | Cluster metadata and AZ placement |
| Nacos protectThreshold active | Trả cả unhealthy in protected view | Health ratio and configured policy |
| LB all consumers chọn cùng A | Hot key/sticky/list order/custom strategy | Selected instance distribution |
| Feign báo UnknownHost course-service | Thiếu Spring Cloud LoadBalancer hoặc static URL | Dependency and client type |
| RestTemplate `new RestTemplate()` không discover | Không có `@LoadBalanced` bean | Use registered bean/qualifier |
| Spring Boot 4 + SCA 2025.0 | Version train không khớp | BOM version matrix |
| SCA 2025.1 không load `bootstrap.yml` | Bootstrap removed | Use application.yml/config.import |
| SCA 2025.0 public namespace, Nacos 2.x | Compatibility requirement | Nacos Server 3.x |
| Nacos HealthIndicator DOWN khiến Pods restart | Gắn composite health vào liveness | Split probes and dependency metrics |
| Too many health probes | Extra LB HealthCheckSupplier/short interval | Disable duplicate health checks |
| LB caching disabled làm CPU tăng | Supplier/filter overhead | Profile query count, memory, CPU |
| Không có 5xx nhưng p95 tăng | Cross-AZ hop/slow Pod/retries | Per-instance p95 and network |
| POST enrollment được tạo hai lần | Retry after commit without dedupe | Idempotency DB ledger |
| Registry outage làm mọi calls fail | No local view / failover policy | Startup cache and SDK state |
| Scale-to-zero nhưng client gọi stale IP | Last-known-view/protection/caches | Explicit empty-list and cache policy |
| ACK rollout gây connection resets | No drain/cache not converged | SIGTERM readiness, TTL, grace |
| MSE Nacos console hiện sai metadata sau restart | Operational metadata override | Admin/SDK metadata priority |
| Nacos auth AccessDenied | RAM vs Nacos registry credentials | Correct identities/ACL |
| Cross-account VPC không connect | No CEN/peering/SG route | Network plan before SDK config |
| Metrics mất hoặc dữ liệu chứa PII | Actuator/SLS config | Monitoring auth + redaction |

### 32.1. Runbook điều tra 12 bước

1. Ghi request ID, caller, downstream service ID, error/p95 và thời điểm.
2. Xác nhận runtime SCA/Spring Cloud/Boot/Nacos client/server/SDK versions.
3. Kiểm Nacos namespace ID/group/serviceName/clusterName đúng ở cả hai phía.
4. So Nacos UI **eligible instance view** với `DiscoveryClient.getInstances()` của consumer.
5. So SDK view với Spring LB supplier output (có cache hoặc không).
6. Kiểm `enabled/healthy/weight/metadata`, protection threshold và operational overrides.
7. Kiểm network client→Nacos HTTP/gRPC và client→provider IP/port.
8. Kiểm chọn thuật toán: round-robin, weighted, zone filter, hints, sticky.
9. Kiểm cache TTL/double caching, subscription push/reconnect/last-known.
10. Kiểm pod readiness/liveness/SIGTERM/graceful termination timeline.
11. Kiểm retries/timeouts/circuit breaker và business side effects.
12. Thử sửa trong lab/canary một biến mỗi lần, lưu before/after metrics và rollback.

**Không sửa nhanh bằng cách hardcode dead IP, disable auth hoặc restart tất cả Pods** khi chưa biết lỗi ở registry, SDK, LB cache, network hay backend.

## 33. Ma trận 56 ca kiểm thử

| Test | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | Một provider và một consumer | Consumer gọi được bằng logical service ID |
| T2 | Hai providers cùng service name | Consumer chọn nhiều instances |
| T3 | Dùng `new RestTemplate()` không `@LoadBalanced` | Không tự resolve Nacos service name |
| T4 | Dùng `@LoadBalanced RestTemplate` | Được chọn instance theo LB |
| T5 | RestClient.Builder được annotate đúng | Gọi service ID qua LB |
| T6 | WebClient.Builder được annotate đúng | Reactive client chọn instance |
| T7 | OpenFeign thiếu LB starter | Không giả định discovery/LB tự có |
| T8 | Feign có static `url` | Có thể bypass discovery |
| T9 | Wrong `spring.application.name` | Consumer không tìm đúng service |
| T10 | Wrong Nacos namespace ID | Missing eligible instances |
| T11 | Wrong groupName | Service list khác/rỗng |
| T12 | Wrong cluster label | Sai routing locality/fallback |
| T13 | Nacos `enabled=false` | Instance không nên được chọn sau convergence |
| T14 | Nacos `healthy=false` | Loại khỏi eligible view trừ protection special |
| T15 | Nacos protectThreshold active | Có thể trả wider unhealthy view |
| T16 | Weight A=3 B=1, round-robin default | Gần equal traffic, không tự 75/25 |
| T17 | Weight A=3 B=1, Nacos-aware weighted | Xu hướng 75/25 sau đủ mẫu |
| T18 | Weight B=0 | Không chọn B khi selector hỗ trợ và cache hội tụ |
| T19 | Weight thay qua MSE console | Có push metadata, LB behavior tùy strategy |
| T20 | Operational metadata override tồn tại | Runtime registration metadata có thể bị override |
| T21 | Scale từ 2 lên 3 providers | Nacos, SDK, LB view lần lượt cập nhật |
| T22 | Scale từ 3 xuống 2 providers | Không chọn instance đã xóa sau bounded convergence |
| T23 | Provider crash không deregister cleanly | Eventual cleanup, có stale window |
| T24 | Nacos gRPC port 9848 blocked | SDK push/reconnect không hoạt động dù HTTP 8848 reachable |
| T25 | Nacos HTTP API port blocked | Auth/selected OpenAPI requests fail |
| T26 | Consumer → PodIP blocked | Registry list đúng nhưng business HTTP timeout |
| T27 | Nacos SDK reconnect | Re-register/subscribe redo theo SDK behavior |
| T28 | Nacos lost push | Re-query/resync/failure-tolerance cần test |
| T29 | LB cache TTL 35s | Stale endpoints tồn tại tới cache convergence |
| T30 | LB cache TTL 5–10s | So freshness và overhead trước/sau |
| T31 | LB cache disabled, Nacos local cache on | Có thể update nhanh hơn, không cần registry request mỗi call |
| T32 | Cache after request-specific filter | Fail design: cross-request wrong candidates |
| T33 | HealthCheck supplier + cache wrappers sai | Duplicate health/cache confusion |
| T34 | Nacos `watch.enabled=false` | Không suy SDK native push bị tắt |
| T35 | Discovery HealthIndicator mặc định disabled SCA 2025 | Không tự DOWN liveness khi Nacos jitter |
| T36 | Nacos health indicator bật + liveness composite | Có thể restart cascade; fail design |
| T37 | K8s readiness false nhưng Nacos còn enabled | Discovery layer cần drain riêng |
| T38 | SIGTERM + graceful shutdown | In-flight bounded, giảm resets |
| T39 | PodIP đổi sau rollout | Registry/SDK/LB hội tụ sang IP mới |
| T40 | Scale-to-zero | Controlled no-server result, không stale forever |
| T41 | Nacos down nhưng providers healthy | Local cache có thể tiếp tục serving |
| T42 | Nacos down rồi provider crash | Timeout/circuit, không retry vô hạn |
| T43 | Consumer mới startup khi registry down | Có startup/fail-fast policy |
| T44 | Two regions/AZ groups | Local preference + cross-zone fallback |
| T45 | Bad cluster metadata | Cần đối chiếu actual placement |
| T46 | Request hint do client tự gửi không trusted | Không dùng hint để vượt privilege |
| T47 | Sticky session tới Pod deleted | Chọn replacement/fail, không giữ dead IP |
| T48 | GET idempotent retry to next instance | Có bounded retry, observability |
| T49 | POST commit rồi timeout/retry | Dedupe business request ID |
| T50 | Gateway/Feign/LB cùng retry | Tránh retry multiplier |
| T51 | High-QPS traffic với hot instance | Per-instance p95/skew/CPU alert |
| T52 | Multi-AZ provider failure | Remaining instances đủ headroom/circuit |
| T53 | MSE registry credentials leaked in logs | Fail security, rotate/redact |
| T54 | Nacos group wrong but auth passes | Service discovery vẫn không thấy |
| T55 | ACK-only app dùng K8s Service thay Nacos | Có thể phù hợp, giảm duplicate layers |
| T56 | Eventual discovery cần strict zero-stale guarantee | Không đáp ứng mặc định; thiết kế drain/proxy khác |

**Các ca làm crash Nacos, disable instance, chaos network, scale-to-zero hoặc tạo tải lớn chỉ chạy ở môi trường lab được ủy quyền và có rollback.** Không thao tác lên registry/ACK production chỉ để trình diễn.

## 34. Case study: hệ thống học trực tuyến đa AZ trên Alibaba Cloud

**Bối cảnh giả định:** `enrollment-service` có 12 pods ở ACK; `course-service` có 9 pods tại 3 AZ; `progress-service` có 6 pods. MSE Nacos managed làm registry chung cho ACK và một số ECS. Ngày thường có 1.500 course queries/s, peak 7.000/s, p95 yêu cầu dưới 200 ms. Một AZ có thể mất đột ngột; rolling deploy mỗi ngày; version v2 ra mắt cho 5% người dùng.

### 34.1. Phương án kiến trúc

```mermaid
flowchart TB
    WEB["Web/Mobile"] --> INGRESS["ALB / Cloud-native API Gateway"]
    INGRESS --> EN["Enrollment services on ACK"]
    EN --> LB["Spring Cloud LoadBalancer"]
    LB --> NC["MSE Nacos SDK client view"]
    NC --> N[("MSE Nacos managed\nregistration + push")]
    LB --> A["course-service AZ-A"]
    LB --> B["course-service AZ-B"]
    LB --> C["course-service AZ-C"]
    A --> RDS[("RDS/OSS dependencies")]
    B --> RDS
    C --> RDS
    EN --> OBS["SLS/CloudMonitor/OTel"]
```

### 34.2. Ba lựa chọn

| Lựa chọn | Điểm mạnh | Điểm phải thử |
|---|---|---|
| Nacos + Spring LB round-robin | Đơn giản, ít custom strategies | AZ locality, hot instances, stale cache |
| Nacos + zone preference/weight | Tối ưu locality và canary | Metadata correctness, weight strategy, fallback |
| ACK Kubernetes Service + mesh/ALB | Tập trung routing, không SDK per app | Extra proxy hop, integration với ECS, TCO |

**Không có một phương án thắng tuyệt đối.** Với ACK-only, K8s Service có thể đủ; với ECS+ACK và cần Nacos metadata/weighted route, client LB có giá trị. Nếu service mesh đã chọn endpoints, phải tránh client LB “chọn trước” một virtual endpoint khiến weight/zone policy không còn như mong muốn.

### 34.3. Yêu cầu nộp

1. Vẽ request path và phân biệt ALB ingress với Spring client-side LB.
2. Chọn SCA/Boot/Cloud version train tương thích.
3. Mô tả Nacos namespace/group/service/cluster và instance metadata contract.
4. Thiết kế registration/readiness/drain với ACK rolling updates.
5. Chọn TTL/caching policy và đặt SLO instance-list convergence.
6. Mô tả subscription push/reconnect trong registry outage.
7. Thử weight 3:1 và đánh giá expected distribution vs actual metrics.
8. Thiết kế locality/failover giữa ba AZ, kiểm capacity khi mất một AZ.
9. Chọn idempotency/retry policy riêng GET và POST.
10. Thiết kế VPC network port path tới MSE Nacos + PodIP.
11. So sánh chi phí MSE Nacos, ACK Service/ALB, mesh và cross-AZ traffic.
12. Lập test suite T1–T56 theo ít nhất ba failure modes.
13. Xác định dashboard/alert: registry list, SDK list, LB selected, HTTP p95, 5xx, retry.
14. Lập rollback khi v2 release không tương thích.
15. Giải thích vì sao health indicator của registry không nên là liveness của Pod.

### 34.4. Mẫu Architecture Decision Record

```text
Decision ID / Review date:
Spring Boot/Cloud/SCA versions:
Nacos server/MSE edition/Region:
Registry identity (namespace/group/service):
Instance metadata/weight/cluster contract:
Discovery model (Nacos SDK / K8s Service / mesh):
LoadBalancer selection algorithm per downstream:
Spring LB cache enabled/TTL:
Nacos SDK watch/failover/reconnect behavior:
Staleness tolerance and evidence:
Readiness/liveness/graceful SIGTERM:
Rolling deploy drain budget:
Retry/idempotency/deadline:
Same-AZ preference and failover:
Observability: Nacos, SDK, LB, HTTP client:
Security: VPC, ports, IAM and app auth:
Capacity for one AZ outage:
TCO: MSE/ACK/ECS/RDS/OSS/logging:
POC metrics and negative tests:
Runbook/rollback/owner/next review:
```

## 35. Câu hỏi tự kiểm tra

1. **Client-side LB là gì?** Consumer tự chọn provider instance từ discovered list.
2. **Server-side LB là gì?** Proxy/ALB/Ingress chọn target.
3. **Nacos tự proxy HTTP request giữa microservices?** Không.
4. **Spring Cloud Alibaba Discovery làm gì?** Tích hợp Nacos với Spring `DiscoveryClient/ServiceRegistry`.
5. **Spring LB lấy candidates bằng gì?** `ServiceInstanceListSupplier`.
6. **Mặc định Spring LB thường chọn bằng gì?** RoundRobinLoadBalancer.
7. **Nacos namespace và group giống Pod namespace?** Không nhất thiết; phải map và cấu hình rõ.
8. **ClusterName trong Nacos tự là Alibaba AZ?** Không, là nhãn logical.
9. **Ephemeral phù hợp Pod động?** Thường có.
10. **Ephemeral có thể tồn tại mãi sau khi gRPC client disconnect?** Không, sẽ cleanup/re-register theo lifecycle.
11. **healthy=true bảo đảm HTTP business request 200?** Không.
12. **enabled=false có làm readiness false?** Không tự động.
13. **weight=3 và weight=1 bảo đảm 75/25 trong 4 requests?** Không, xác suất thống kê và algorithm.
14. **Đổi weight trong Nacos có tự đổi traffic mọi client không?** Không.
15. **Cấu hình Nacos-aware LB trọng số?** `spring.cloud.loadbalancer.nacos.enabled=true` theo MSE guide.
16. **Nacos SDK push có thể miss khi disconnect?** Có, cần resubscribe/resync.
17. **Query OpenAPI một lần tương đương subscribe dài hạn?** Không.
18. **LB cache TTL mặc định Spring docs là bao nhiêu?** 35 giây theo docs tham chiếu.
19. **Nacos SDK đã cập nhật thì LB cache chắc lập tức đổi?** Không.
20. **Tắt LB cache có bắt buộc query Nacos server mỗi call không?** Không, SDK có local view.
21. **Nacos Watch disabled đồng nghĩa SDK không push?** Không thể suy như vậy.
22. **Protection threshold bảo đảm mọi instance returned thật khỏe?** Không.
23. **SCA 2025.1 hỗ trợ bootstrap.yml cho Nacos không?** Không.
24. **SCA 2025.0.x thường đi với Boot nào?** 3.5.x.
25. **SCA 2025.1.x thường đi với Boot nào?** 4.0.x.
26. **Nacos 3.x main port 8848 và gRPC client port nào?** Mặc định 9848.
27. **curl 8848 được có bảo đảm gRPC subscription chạy?** Không.
28. **MSE managed registry có thay client timeout/retry?** Không.
29. **ACK readiness tự deregister Nacos đúng tức thì?** Không mặc định.
30. **Vì sao không gắn Nacos connectivity vào liveness?** Registry jitter gây Pod restart cascade.
31. **Graceful shutdown có bảo đảm không stale call?** Không, cache/connection vẫn có window.
32. **Một request POST COMMIT rồi timeout có an toàn retry?** Chỉ khi idempotency bảo vệ.
33. **Spring OpenFeign có luôn kèm LoadBalancer dependency?** Không, thường là optional.
34. **Nacos thấy PodIP nhưng consumer không route được, lỗi ở đâu?** VPC/CNI/SG/network policy.
35. **Đặt metadata version=v2 có tự route tất cả v2 consumers đúng v2?** Không, cần filter/strategy.
36. **Nếu all instances=0 thì sao?** Controlled 503/fallback, không gọi dead IP vô hạn.
37. **Một client cache local có thể phân phối khác client khác?** Có, eventual consistency.
38. **Nếu service mesh đã load balance, có cần Nacos client LB?** Tùy thiết kế; tránh double selection không kiểm soát.
39. **SLO service discovery phải đo gì?** Registry change → SDK → LB → last stale call.
40. **Có thể khẳng định Nacos push luôn dưới 1ms từ ví dụ?** Không, phải đo.

## 36. Tài liệu chính thức và nguồn đối chiếu (29/11/2026)

Các nguồn sau được dùng để kiểm tra **version alignment, registration lifecycle, local service view, LoadBalancer cache/selection, Alibaba MSE và network requirements**. Khi triển khai, chọn tài liệu đúng **Spring Cloud train / SCA patch / Nacos client+server / MSE Edition / Region** đang dùng.

1. [Spring Cloud Alibaba 2025.x Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/): Boot 3.5/Cloud 2025.0 vs Boot 4/Cloud 2025.1.
2. [SCA 2025.x Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/): Nacos Discovery starter, client-side LB dependency, configuration.
3. [SCA 2025.x Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/): registration, cluster, weight, namespace, watch, health indicator.
4. [SCA GitHub Releases](https://github.com/alibaba/spring-cloud-alibaba/releases): release train/compatibility changes, Nacos SDK updates.
5. [Nacos Service Discovery Overview](https://nacos.io/en/docs/latest/manual/user/naming/overview/): naming model and ephemeral vs persistent service types.
6. [Nacos Instance Lifecycle](https://www.nacos.io/en/docs/next/manual/user/naming/instance-lifecycle/): registration, deregistration, heartbeat/gRPC cleanup.
7. [Nacos Health, Weight, Metadata](https://nacos.io/en/docs/latest/manual/user/naming/health-and-metadata/): enabled/healthy/weight/protection threshold, operational override.
8. [Nacos Subscription, Push, and Operations](https://nacos.io/en/docs/latest/manual/user/naming/subscription-and-ops/): query vs subscribe, push/best-effort/retry.
9. [Nacos SDK Runtime Guide](https://www.nacos.io/en/docs/next/manual/user/sdk/runtime-guide/): local ServiceInfo view, reconnect/resubscribe, failover.
10. [Nacos Deployment Overview](https://nacos.io/en/docs/latest/manual/admin/deployment/deployment-overview/): default ports 8848/9848/9849, gRPC TCP forwarding.
11. [Nacos Deployment Best Practices](https://nacos.io/en/docs/v3.2/manual/admin/deployment/deployment-best-practices/): private network and safe registry administration.
12. [Spring Cloud Commons LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html): supplier chain, caching TTL, round-robin/random/weighted, health checks, metrics.
13. [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): FeignBlockingLoadBalancerClient, optional LB dependency, retry behavior.
14. [Spring Cloud OpenFeign Config Properties](https://docs.spring.io/spring-cloud-openfeign/reference/configprops.html): retry properties, hint, Micrometer.
15. [MSE Nacos registry managed](https://www.alibabacloud.com/help/en/mse/user-guide/create-an-instance): Nacos vs ZooKeeper, editions, region setup.
16. [MSE connect Spring Cloud applications to Nacos (06/2026)](https://www.alibabacloud.com/help/en/mse/use-cases/create-a-service-registry-on-mse-for-spring-cloud-applications): network and sample service registration.
17. [MSE Instance Weight Not Taking Effect (03/2026)](https://www.alibabacloud.com/help/en/mse/support/what-do-i-do-if-the-modified-weight-of-an-application-instance-does-not-take-effect-on-an-mse-nacos-instance): Nacos-aware weighted selector property.
18. [MSE Manage Nacos Service Instances](https://www.alibabacloud.com/help/en/mse/user-guide/manage-a-service): instance weights, online/offline, UI management.
19. [Kubernetes Probes — Liveness, Readiness and Startup](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): readiness/liveness semantics.
20. [Kubernetes Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod termination/graceful shutdown.
21. [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): embedded web server shutdown and phase timeout.
22. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): MSE/ACK/ECS/SLS/traffic costs by Region and SKU.

**Kết luận:** Load balancing phía client chỉ hoạt động tin cậy khi **service registration chính xác**, **Nacos push/SDK resync**, **ServiceInstanceListSupplier/LB cache** và **thuật toán chọn instance** nhất quán với nhu cầu. Spring Cloud Alibaba + MSE Nacos giúp discovery động cho microservices trên ECS/ACK, nhưng **weight trong Nacos không tự điều khiển traffic**, **healthy không đồng nghĩa readiness**, **SDK push không xóa HTTP requests đã in-flight**, và **stale cache vẫn có thể gây lỗi khi rolling deploy**. Thiết kế production phải kết hợp **graceful drain, bounded retries/idempotency, private network, telemetry theo từng lớp và dự toán capacity/TCO** — không chỉ thêm annotation `@LoadBalanced`.
