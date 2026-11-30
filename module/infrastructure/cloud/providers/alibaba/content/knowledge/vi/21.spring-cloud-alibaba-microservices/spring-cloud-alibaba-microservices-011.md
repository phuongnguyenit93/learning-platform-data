# Gray release và định tuyến phiên bản microservice

Một nền tảng bán hàng chạy ba microservice **Order Service → Inventory Service → Pricing Service** trên Alibaba Cloud. Nhóm phát triển chuẩn bị phát hành Pricing v2 với cách tính khuyến mại mới. Nếu thay toàn bộ phiên bản ngay lập tức, một lỗi logic có thể ảnh hưởng mọi đơn hàng. Nếu chỉ cập nhật 5% pods nhưng **Service Discovery/LoadBalancer vẫn phân phối ngẫu nhiên** giữa v1 và v2, cùng một người dùng có thể thấy hai mức giá khác nhau. Nếu gateway đưa request vào bản canary của Order Service nhưng lời gọi tiếp theo lại rơi vào Inventory stable, chuỗi xử lý cũng có thể không đúng môi trường cần kiểm thử.

**Gray release (phát hành xám)** là triển khai có kiểm soát để một **tập con traffic hoặc đối tượng người dùng** dùng phiên bản mới, đo kết quả rồi tăng tỷ lệ dần với cơ chế dừng/rollback. **Version routing** là quyết định mỗi HTTP request/RPC đi tới service instances mang **tag/metadata/version** nào. Ở kiến trúc nhiều hops, cần **end-to-end canary (full-link gray)**: cùng một cohort được duy trì qua các dịch vụ có bản gray; dịch vụ chưa có gray có thể fallback về stable theo chính sách.

Bài thuộc chương **Microservices với Spring Cloud Alibaba** của module **CLOUD_PROVIDERS_ALIBABA**. Module dạy xây dựng/vận hành ứng dụng Spring Boot trên Alibaba Cloud từ RAM, VPC, ECS, OSS, RDS tới container, serverless và sự kiện, nhấn mạnh an toàn, mở rộng, giám sát, kiểm soát chi phí. Nội dung tập trung **Spring Cloud Alibaba + Nacos Discovery/Config**, **Microservices Engine (MSE) Microservices Governance**, **MSE cloud-native gateway/MSE Ingress**, **ACK**, **Serverless App Engine (SAE)** và **Enterprise Distributed Application Service (EDAS)**, kèm ảnh hưởng của **RocketMQ**, RDS và observability.

> **Phạm vi tham chiếu 29/11/2026.** Tính năng, UI, framework tương thích, Java agent, edition, gateway, quota và phí khác nhau theo region/thời gian. Không coi **Nacos gray configuration**, **tag routing riêng từng service**, **MSE end-to-end lane**, **Kubernetes rollout** và **SAE/EDAS canary** là một tính năng duy nhất. Ví dụ ở đây dùng **LAB/giả lập**, không triển khai lên production, thay routing, cấp quyền, sửa cơ sở dữ liệu hay chạy lệnh destructive chỉ để học.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt rolling update, blue–green, canary/gray release, A/B testing, feature flags và cấu hình xám.
2. Giải thích **Nacos registration metadata**, **MSE instance tag**, **gateway ingress rule** và **client-side LoadBalancer**.
3. Thiết kế cohort routing theo **header, cookie, query parameter, user/tenant hash** hoặc tỷ lệ.
4. Phân biệt **MSE tag-based routing từng service** với **full-link lane**, biết khi nào fallback baseline.
5. Gắn `alicloud.service.tag` lên ACK Pod template hoặc ECS Java process và đọc trạng thái thực.
6. Xác định compatibility JDK/Spring Boot/Spring Cloud/Gateway/MSE Java agent theo docs 2026.
7. Kiểm chứng hop-by-hop route qua Gateway, Feign, RestTemplate, WebClient và MQ.
8. Bảo vệ tính đúng nghiệp vụ khi v1/v2 chia sẻ RDS, cache, MQ và payment gateway.
9. Thiết kế rollback an toàn bằng **expand–migrate–contract**, versioned events, idempotency.
10. Theo dõi **cohort, QPS, p95/p99, error rate, saturation, conversion, cost và rollout guardrails**.
11. Hoàn thành lab tabletop, read-only inspection, routing truth table và Go/No-Go trước production.

## 2. Chiến lược triển khai và định tuyến khác nhau thế nào?

| Chiến lược | Cách chạy | Phù hợp | Không tự bảo đảm |
|---|---|---|---|
| **Rolling update** | Thay pods v1→v2 từng batch | Deploy thường xuyên | Sticky user/version routing |
| **Blue–green** | Hai môi trường đầy đủ; chuyển traffic | Switch/rollback nhanh | Database rollback an toàn |
| **Gray/canary** | Một subset users/requests sang v2 | Giới hạn blast radius | Full-link route chính xác |
| **A/B testing** | Tập người dùng ổn định xem hai phiên bản | So sánh conversion/UX | Business state isolation |
| **Feature flag** | Bật logic v2 trong cùng binary | Tách deploy/release | Version isolation |
| **Nacos config canary** | Chỉ push config mới tới một nhóm instances | Kiểm thử config | Route RPC tới binary mới |
| **Tag-based routing** | Match traffic tới node theo tag | Một service hoặc RPC hop | Toàn bộ call chain đều có tag |
| **End-to-end lane** | Propagate lane identity qua hỗ trợ RPC | Thử nhiều services phiên bản mới | RDS/MQ tách biệt |
| **Shadow/mirror** | Copy request vào bản test | Kiểm tra read path | An toàn nếu có side effects |

Một canary 5% traffic không có nghĩa 5% unique users, nhất là nếu một nhóm VIP chiếm phần lớn QPS.

### 2.1. Deploy phiên bản ≠ tự chọn version đúng

Đưa v2 vào Kubernetes tạo pods mới, nhưng Nacos/LoadBalancer có thể tiếp tục phân phối random cho cả v1/v2 cùng service name. Đặt `version: v2` trong Deployment labels cũng **không tự khiến Spring Cloud LoadBalancer lọc phiên bản**. Phải biết **control plane nào** thực sự quyết định routing.

### 2.2. Feature flag và traffic isolation

Nếu v2 có khác biệt chỉ ở một nhánh tính năng nhỏ, feature flag có thể giảm chi phí tạo version riêng nhưng cần rollback flag, observability và test. Nếu đổi thư viện mạng, JVM hoặc giao thức RPC, canary lane thích hợp hơn feature flag đơn thuần.

## 3. Kiến trúc Spring Cloud Alibaba trên Alibaba Cloud

~~~mermaid
flowchart LR
  USER["Client"] --> GW["MSE Gateway / Ingress / Spring Gateway"]
  GW --> A["Order v1 + gray"]
  A --> B["Inventory v1 + gray"]
  B --> C["Pricing v1 + gray"]
  A -. "registry" .-> NACOS["MSE Nacos"]
  B -. "registry" .-> NACOS
  C -. "registry" .-> NACOS
  MSE["MSE Governance + Java agent"] --> GW
  MSE --> A
  MSE --> B
  MSE --> C
  A --> DB["RDS"]
  A --> MQ["RocketMQ"]
  A --> OBS["ARMS/SLS/CloudMonitor"]
  GW --> OBS
~~~

| Thành phần | Chức năng chính | Giới hạn |
|---|---|---|
| **Nacos Discovery** | Registry, service instances, namespace/group/metadata | Metadata chưa phải routing policy |
| **Nacos Config** | Config management, gray config | Không tự chọn instance version |
| **Spring Cloud LoadBalancer / OpenFeign** | Client chọn instance/gọi HTTP | Mặc định có thể không biết lane |
| **Spring Cloud Gateway** | L7 ingress, predicates/filters | Không tự lan gray qua mọi downstream |
| **MSE Microservices Governance** | Agent, tag routing, full-link lanes, metrics/protection | Phải onboard và hỗ trợ framework/version |
| **MSE Gateway/Ingress** | Cloud ingress, route, auth | Gateway tag rules có thể xung đột full-link |
| **ACK** | K8s Deployment/Service/readiness | Labels không thay network/agent route |
| **SAE/EDAS** | Managed canary deployment và rollback | Cần xem mode, quotas và control plane |
| **RDS/RocketMQ** | State, messaging | Không tự cô lập theo lane |

**Nacos** giúp tìm instances; **MSE Microservices Governance** điều khiển traffic bằng instrumentation/agent. App đã dùng Nacos không tự có full-link gray. Nếu không bật MSE, phải implement custom LoadBalancer policy hoặc gateway/mesh routing tương thích release train.

### 3.1. Instrumentation có điều kiện

MSE agent truyền lane context qua frameworks/protocols **được support** (Spring Cloud, Dubbo và những HTTP clients được nêu trong matrix). Raw network clients, gRPC, Go/PHP hay async thread pools có thể làm mất context hoặc cần ASM/SDK khác. Không mặc định câu “không sửa business code” đúng cho mọi topology.

## 4. Quyết định định tuyến diễn ra tại bốn tầng

~~~mermaid
flowchart TD
  IN["Client request"] --> AUTH["Authenticate + trusted identity"]
  AUTH --> COHORT{"Cohort rule"}
  COHORT -->|"Matched"| GRAY["lane=gray"]
  COHORT -->|"Unmatched"| BASE["lane=baseline"]
  GRAY --> REG["Registry: discover healthy instances"]
  BASE --> REG
  REG --> LB{"Tag-aware routing?"}
  LB -->|"Gray available"| G["Choose gray provider"]
  LB -->|"No gray provider"| F["Fallback base / fail closed per policy"]
  LB -->|"Base request"| B["Choose untagged provider"]
  G --> PROP["Propagate context next supported RPC"]
  F --> PROP
  B --> PROP
~~~

Bốn bước phải được đo riêng:

1. **Ingress identity:** request thuộc user/tenant nào sau xác thực?
2. **Cohort assignment:** có được chọn vào gray theo rule?
3. **Provider selection:** load balancer có chọn đúng node mang tag?
4. **Propagation/fallback:** qua A→B→C còn giữ context không, khi không có gray thì làm gì?

Một request có thể đi A-gray → B-stable (do B chưa có gray) → C-gray **nếu MSE giữ được lane context qua B**. Nếu B không instrumented hoặc gọi RPC raw client không hỗ trợ, C có thể nhận stable. Fallback sang B stable có thể hợp lệ cho logic tương thích, hoặc **sai nghiêm trọng** nếu schema/side effects v2 đòi B-gray.

## 5. Content-based routing và sticky cohort

Tài liệu MSE 2026 ưu tiên **routing by content** khi nhận diện được traffic source. Nội dung rule có thể là URL path, header, cookie, parameter hoặc HTTP body theo framework/support.

| Rule | Chọn ai | Điều kiện an toàn |
|---|---|---|
| `X-Canary-Cohort=qa` sau gateway xác thực | QA | Gateway strip header của client và tự đặt |
| `hash(userId)%100<5` | 5% users nhất quán | UserId đã xác thực, salt cố định |
| `tenantId=tenant-lab` | Tenant thử nghiệm | TenantId lấy từ verified token |
| Cookie `experiment=b` | A/B | Cookie ký/chống sửa |
| `path=/api/v2/quotes` | API v2 | Bảo đảm v2 API đã authorize |

**Không tin header/cookie do Internet client tự gửi** để mở đường tới endpoint hoặc dữ liệu nhạy cảm. Header routing không là authentication; gateway phải xóa/ghi đè internal routing headers theo policy.

### 5.1. AND, OR và mẫu điều kiện

Giả sử chỉ muốn QA trong tenant test khi gọi `/pricing/quote`. Cần **AND** giữa verified role/tenant/path. Nếu vô tình dùng **OR**, request chỉ trùng path đã có thể vào gray. Trong MSE tag-based routing console, lựa chọn “Meet all/any” ảnh hưởng logic; test cả positive/negative samples.

### 5.2. 10% request không đồng nghĩa 10% sessions

Nếu một phiên có 5 requests và router chọn **random độc lập 10% mỗi request**, xác suất ít nhất một request đi gray là:

\[
1-(1-0.1)^5\approx40.95\%
\]

Vì vậy quy trình nhiều bước nên dùng **deterministic hash theo stable user/tenant ID** hoặc signed cohort cookie khi có thể. Tài liệu MSE nói **ratio-based** có thể đưa requests cùng một source tới lanes khác nhau; không giả định sticky khi chỉ nhập tỷ lệ.

## 6. Ratio-based canary và rollout ladder

| Giai đoạn | Gray | Stable | Gate |
|---|---:|---:|---|
| Internal smoke | 0% production | 100% | Contract/security tests |
| Canary 1 | 1% | 99% | Error rate, p99, payment side effects |
| Canary 2 | 5% | 95% | Load, DB errors, business metrics |
| Canary 3 | 10% | 90% | Saturation, retry, timeout |
| Canary 4 | 25% | 75% | So stable vs gray đủ samples |
| Canary 5 | 50% | 50% | Capacity, retention, backup |
| Promotion | 100% v2 | 0% v1 | Approve, monitor, cleanup |

Đây là tỷ lệ/thứ tự **mẫu**, không là workflow MSE mặc định. Gate duration phụ thuộc traffic thật. Nếu hệ chỉ có 100 requests/giờ, canary 1% có một request/giờ nên “zero errors” không có ý nghĩa thống kê.

### 6.1. Pseudocode sticky percent

~~~text
bucket = stableHash(verifiedUserId + experimentSalt) % 100
isCanary = bucket < 5

Requirements:
  verifiedUserId from authentication, not arbitrary header
  fixed experimentSalt during rollout
  deterministic algorithm across all gateway replicas
  record cohort assignment for debugging
  handle anonymous clients with signed sticky cookie
~~~

Đây là **thiết kế khái niệm**, không phải công thức nội bộ MSE. Một số rule MSE hỗ trợ percentage trên hash của header key; behavior theo từng gateway/agent/mode phải test.

### 6.2. Burst, heavy users và skew

Nếu 5% users gray tạo 35% QPS (VIPs), canary ít pods có thể quá tải. Đo **QPS per version, p50/p95/p99, CPU, memory, GC, connection pools, lock contention, downstream 429**. Không nâng ratio dựa chỉ vào số pods khỏe.

## 7. MSE tag-based routing của một ứng dụng

Theo **Configure tag-based routing (27/08/2026)**:

1. Onboard ứng dụng vào MSE Microservices Governance và gắn tags cho instances.
2. MSE Governance Center → **Application Governance → Traffic Management → Tag-based Routing**.
3. Chọn `Application`/`Tag`/`Framework type`/HTTP path và điều kiện.
4. Nếu rule match, route tới node mang tag tương ứng.
5. Nếu không match, **Traffic Distribution** quyết định tỷ lệ giữa tagged và untagged instances theo cấu hình.
6. Verify qua response chứa actual provider version/pod IP và metrics.

Ví dụ LAB:

~~~text
Application: pricing-service
Canary tag: gray
Traffic Distribution for unmatched requests:
  untagged: 100%
  gray: 0%
Rule: qa-pricing-v2
  framework: Spring Cloud
  path: /pricing/quote
  condition: trusted X-Lab-Cohort == qa
  target tag: gray
Expected:
  QA -> gray Pricing
  normal -> untagged stable Pricing
~~~

Không nhập block này vào Console như file cấu hình thật. Tag routing riêng service **không tự tạo full-link lane**: một hop mất header/context có thể khiến RPC tiếp theo không chọn đúng version.

## 8. MSE end-to-end canary lanes

Theo **MSE cloud-native gateway end-to-end canary (17/07/2026)**:

- **Lane:** nhóm versions có tag riêng, ví dụ `gray`.
- **Lane group:** các lanes chung entry/nhóm ứng dụng trong một namespace.
- **Base environment:** nodes **untagged**, đóng vai stable/fallback.
- **Traffic entry:** MSE cloud-native gateway, MSE Ingress hoặc self-managed Java gateway/Zuul được tích hợp theo docs.
- **Propagation:** agent giữ context qua những lời gọi Spring Cloud/Dubbo được hỗ trợ.
- **Fallback:** khi service mục tiêu thiếu gray instance, traffic có thể được đưa về base.
- **Cảnh báo xung đột:** end-to-end lane dùng tag routing của **MSE Microservices Governance**, khác gateway tag routing; không bật thêm các rule canary/tag thủ công mâu thuẫn cho cùng apps.

~~~mermaid
flowchart LR
  CLIENT["Client cohort=gray"] --> GW["MSE Gateway"]
  GW --> A1["Order gray"]
  A1 --> B1["Inventory gray"]
  B1 --> C1["Pricing gray"]
  GW --> A0["Order base"]
  A0 --> B0["Inventory base"]
  B0 --> C0["Pricing base"]
  A1 -. "B-gray missing" .-> B0
  B0 -. "supported context propagation" .-> C1
~~~

**Quan trọng:** một lane không tách RDS hoặc MQ, không tạo snapshot/transaction riêng và không ngăn canary ghi tác động tới stable. Nếu cập nhật schema không backward compatible, 1% gray có thể phá 99% stable dù routing chính xác.

### 8.1. Content-based vs ratio-based trong lane group

| Mode | Lợi ích | Rủi ro |
|---|---|---|
| Content-based | Stable cohort, trace dễ | Cần trusted identifiers |
| Ratio-based | Legacy clients không có cohort key | Một user có thể sang nhiều lanes |
| QA manual cohort | Kiểm thử cụ thể, dễ đối chiếu | Không đại diện tải production |

Docs 2026 nêu **mode chung trong một lane group cần nhất quán** và lựa chọn ở thời điểm tạo lane đầu tiên. Không coi việc đổi mode giữa rollout như toggle nhỏ.

## 9. MSE Gateway, MSE Ingress và Java Gateway

### 9.1. MSE Cloud-native Gateway

Là gateway L7 tích hợp với ACK/Nacos/service discovery và phương thức xác thực. Khi dùng full-link gray, chọn **ingress type MSE Cloud-native Gateway**, gateway thật, apps trong lane group và rule matching đúng. Tài liệu 2026 nêu **gateway 2.0.6+** để có end-to-end capabilities mới nhất của integration. Không suy rằng gateway 2.0.6 có thể instrument bất kỳ Java framework nào.

### 9.2. MSE Ingress

Với ACK/ACK Serverless, tài liệu **MSE Ingress end-to-end canary (17/07/2026)** yêu cầu MSE Ingress Controller đã cài/cấp quyền và **MSE Microservices Governance Professional Edition**, apps cùng lane group được nhận diện. Không tự bịa một annotation Kubernetes để bật routing; dùng controller và MSE Console trong đúng phiên bản.

### 9.3. Self-managed Spring Cloud Gateway hoặc Zuul

Tài liệu **End-to-end canary with self-managed Spring Cloud Gateway/Zuul (20/06/2026)** cho phép chọn ingress là Java gateway app đã gắn agent. Nếu gateway NGINX/APISIX ngoài MSE, cần forwarding integration phù hợp. Đừng vừa viết một custom filter thay gray header vừa bật MSE rule khác quyết định cùng cohort mà không làm rõ precedence.

## 10. Gắn MSE tag lên ACK Pod template

Theo docs MSE tag routing 2026, agent/pilot integration có thể dùng:

- `msePilotAutoEnable: "on"`
- `msePilotCreateAppName: pricing-service`
- `alicloud.service.tag: gray`

~~~yaml
# ACK LAB ONLY. Không apply trên production.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pricing-canary
  namespace: commerce-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: pricing-service
      release: gray
  template:
    metadata:
      labels:
        app: pricing-service
        release: gray
        msePilotAutoEnable: "on"
        msePilotCreateAppName: pricing-service
        alicloud.service.tag: gray
    spec:
      containers:
        - name: pricing
          image: registry.example.invalid/commerce/pricing:v2-lab
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

`spec.template.metadata.labels` là cấp Pod template: đặt `alicloud.service.tag` chỉ trong Deployment `metadata.labels` không bảo đảm pods có tag. `readinessProbe` đòi app thật có Actuator readiness endpoint. `registry.example.invalid` là domain giả, nên manifest không chạy nếu chưa thay image/permissions.

### 10.1. Base phải untagged

Trong MSE full-link, **base environment** được định nghĩa từ instances **không mang lane tag**. Đừng tùy ý gắn `alicloud.service.tag=stable` cho tất cả base rồi tin fallback vẫn chọn được; behavior của tag-based routing standalone khác full-link baseline. Phải xem instances MSE Console nhận diện thật.

### 10.2. Kubernetes Service bypass

Kubernetes Service có selector `app=pricing-service` có thể chọn **cả v1/v2** nếu request đi trực tiếp tới ClusterIP. Nếu ứng dụng gọi `http://pricing-service` qua DNS bằng client không MSE-aware, kết quả có thể random. Kiểm tra **actual call path** và instrumentation/mesh, không chỉ xem tags trên Pod.

### 10.3. ECS Java service tag

Theo MSE docs có thể gắn tag tại Java startup:

~~~text
-Dalicloud.service.tag=gray
~~~

Chỉ có ý nghĩa khi agent/governance được tích hợp đúng, startup config và service identity tương ứng. Đặt biến môi trường tên khác không tự tương đương Java system property.

## 11. Nacos Discovery metadata khác MSE service tag

Spring Cloud Alibaba Nacos Discovery hỗ trợ metadata qua `spring.cloud.nacos.discovery.metadata`, namespace, group và cluster-name (EDAS Nacos Discovery docs 2026).

~~~yaml
# Spring Cloud Alibaba LAB application.yml
spring:
  application:
    name: pricing-service
  cloud:
    nacos:
      discovery:
        server-addr: "nacos-lab.internal:8848"
        namespace: "lab-namespace-id"
        group: "DEFAULT_GROUP"
        metadata:
          release: "gray"
          buildVersion: "v2-lab"
~~~

**`metadata.release=gray` không thay thế `alicloud.service.tag=gray`**. Nacos registry giúp client discover metadata, không tự chạy MSE lane routing. Nếu muốn tự xử lý, phải có custom Spring Cloud LoadBalancer instance selector được test với đúng release train.

| Trường | Vai trò | Không thay |
|---|---|---|
| Nacos namespace | Tách environments/teams ở registry | RAM/VPC isolation |
| Nacos group | Tổ chức registry/config scope | Ingress cohort rules |
| Nacos cluster-name | Locality/cluster | Version tag |
| Nacos metadata | Tuỳ biến key-value trên instance | Tự động gray selection |
| MSE `alicloud.service.tag` | Chọn tagged instance trong governance | DB isolation |
| MSE lane/group | Full-link traffic identity | Business transaction |

### 11.1. Tránh copy BOM đời cũ

Tutorial Spring Cloud Alibaba cũ dùng Ribbon hoặc starter version cho Boot 2 có thể không tương thích project Boot 3/JDK21. Chọn **Spring Cloud Alibaba / Spring Cloud / Spring Boot release train** có compatibility công bố, test Nacos register/discovery, Gateway/Feign/LoadBalancer trong CI. Đừng hardcode một BOM ngẫu nhiên rồi coi việc app start là chứng minh routing đúng.

## 12. Khi tự viết version-aware LoadBalancer

Nếu không dùng MSE Governance, ứng dụng có thể tự triển khai `ServiceInstanceListSupplier` hoặc bộ chọn instance dựa Nacos metadata, nhưng phải đảm bảo:

1. Metadata update/cache invalidation và healthy instances.
2. Trusted context từ gateway không bị client spoof.
3. Sticky cohort qua mọi Feign/WebClient/Reactor hops.
4. Fallback rõ ràng khi không còn gray provider.
5. Retry không vô tình đổi version khi gói side effect.
6. Không dồn tất cả users vào một instance gray.
7. Zone routing/circuit breaking/rate limiting vẫn hoạt động.
8. Metric/trace cho actual provider version.
9. K8s readiness/unregister và graceful shutdown.
10. Cross-version API/schema compatibility.

~~~text
incomingRequest = authenticate(client)
cohort = assignCohort(verifiedUserId, policy)
routingContext = trustedContext(cohort, tenantId, traceId)

for every serviceCall:
  instances = registry.discover(serviceName)
  healthy = filterHealthy(instances)
  target = selectByVersionMetadataAndPolicy(healthy, routingContext)
  if no target: apply documented fallback or fail closed
  call target with supported context propagation
  log actual target version, lane and business outcome
~~~

Đây là **pseudocode**, không phải drop-in implementation. Đặt header `X-Gray=true` rồi dùng Spring Gateway `lb://pricing-service` **không tự khiến mọi downstream có version-aware routing**.

## 13. Compatibility matrix MSE: kiểm tra theo feature

Theo **Java frameworks supported by MSE Governance (11/03/2026)**:

| Hạng mục | Được công bố cho end-to-end canary trong matrix |
|---|---|
| **JDK 8** | Khuyến nghị >=8u212 trên Kubernetes |
| **JDK 11/17** | MSE agent 2.9.x trở lên theo matrix |
| **JDK 21** | MSE agent 3.2.x theo matrix |
| **Spring Boot** | 2.x.x đến **3.2.3** |
| **Spring Cloud** | E/F/G/H, 2020.x, 2021.x, 2022.x, 2023.x |
| **Spring Cloud Gateway** | **2.1.x–4.1.0** |
| **Spring Cloud LoadBalancer / Ribbon** | Theo associated Spring Cloud versions |
| **Nacos / Eureka / ZooKeeper** | Registry integrations được liệt kê |
| **Dubbo** | 2.7.x, 3.0.x, 3.1.x, 3.2.x |
| **HTTP clients trên K8s Service** | Public preview, agent **4.2.5-proxyless** cho scenario tương ứng |

**Không mặc định Boot 3.4/4.x tương thích** chỉ vì version cao hơn, cũng không khẳng định không thể chạy nếu chưa thử: matrix là phạm vi Alibaba Cloud công bố tại thời điểm cập nhật. Kiểm tra lại mới nhất và POC với combination đang dùng.

### 13.1. Gateway/agent/pilot versions là constraints riêng

- Gateway **2.0.6+** cho các tính năng full-link mới nhất ở gateway integration.
- Agent **3.2.3+** cho percentage-based mode trong một số MSE docs.
- `ack-onepilot 3.0.18+` trong hướng dẫn tỷ lệ cho Cloud-native Gateway cụ thể.
- `4.2.5-proxyless` cho HTTP-client proxyless public-preview use case.

Không update một package rồi suy mọi feature sẽ chạy. POC cần JDK + Spring Boot/Cloud/SCA + gateway + LoadBalancer/client + Nacos + MSE agent/edition + ACK/SAE topology.

### 13.2. Checklist compatibility

~~~text
JDK vendor/version/patch:
Spring Boot:
Spring Cloud release train:
Spring Cloud Alibaba / Nacos Client:
Nacos Server edition:
Gateway type/version:
RPC/HTTP clients:
MSE edition & agent:
ack-onepilot version:
App platform ACK / SAE / ECS:
Entry mode content / ratio:
Feature support by matrix: yes/no:
POC actual route trace:
Rollback owner/ticket:
~~~

## 14. Nacos gray configuration khác gray traffic routing

Nacos có thể phát hành **config mới tới một nhóm clients** trước khi push rộng. Tài liệu **Configure a canary release for a Nacos instance (20/06/2026)** mô tả cơ chế này; khuyến nghị dùng **Nacos Client 2.x+** trong phạm vi ví dụ.

| Mục tiêu | Nacos Config canary | MSE traffic lane |
|---|---|---|
| Thay một feature flag/config value | **Có** | Không phải chức năng chính |
| Chỉ một số instances nhận cấu hình mới | **Có** | Tag version là khái niệm khác |
| Đưa request của user A vào binary v2 | Không tự làm | **Có**, khi route supported |
| Propagate lane identity qua A→B→C | Không | **Có**, qua supported agent/framework |
| Rollback thay đổi config | Restore previous config + refresh | Disable lane/traffic rule, rollback pods |
| Tách database | Không | Không |

Ví dụ thay `pricing.discount.max-rate` từ `0.10` lên `0.15` chỉ cho một nhóm instances **không tự khiến user cohort qa chỉ đi tới nhóm đó**; LoadBalancer vẫn có thể chọn cả instances đã/ chưa nhận config. Muốn thử đúng user cohort cần **kết hợp** config canary với instance routing hoặc feature flag evaluated per trusted principal.

### 14.1. Rủi ro dynamic config giữa các phiên bản

Một client v1 không hiểu một property mới có thể bỏ qua, nhưng nếu đổi tên một property cũ hoặc type từ string sang number, v1 có thể boot lỗi trong lần restart kế tiếp. Khi rollout binary v2 và config v2, đánh dấu version/matrix tương thích:

| Binary | Config v1 | Config v2 |
|---|---|---|
| v1 | OK | Phải chứng minh, có thể FAIL |
| v2 | Phải OK trong canary/fallback | OK |
| Job worker cũ | Phải test | Phải test |

**Không sửa global config production để “test” rồi kỳ vọng chỉ v2 đọc nó**. Dùng namespace/data ID/group/tag policy đúng docs, lưu previous snapshot và review impact với người vận hành.

## 15. SAE: canary release theo batch và governance rule

**Serverless App Engine (SAE)** có **canary release ứng dụng** và **MSE microservice governance canary rules**, nhưng chúng có lifecycle khác nhau.

Theo **SAE Canary release for an application (17/07/2026)**:

- Ứng dụng cần **hơn một instance** để phát hành canary.
- **Canary batch tối đa 50% số instances** trong quá trình rollout được mô tả.
- Có thể chọn traffic split theo tỷ lệ hoặc phiên bản/instance batch tùy mode.
- Sau canary batch, operator quyết định tiếp tục promote hoặc rollback theo runbook.
- Không tự coi canary trên một app SAE là full-link lane cho các apps khác.

Theo **SAE Manage canary release rules (17/07/2026)**:

- Tính năng Microservice Traffic/Layer-7 canary rules gắn với **MSE Governance Professional Edition** (billed separately).
- Áp cho loại microservice apps tạo **từ 08/11/2023** theo giới hạn được công bố.
- Rules có thể match content-based traffic, ALB Ingress hoặc microservice traffic theo mode.
- **Xóa một rule không đồng nghĩa dừng phí MSE agent**: Microservices Governance vẫn bật.
- **Disable Microservices Governance** có thể restart apps và dừng các tính năng governance khác; phải có change approval.

### 15.1. Triển khai SAE không được nhập nhằng

Giả sử `pricing-service` SAE có 4 instances, muốn gray v2:

1. Xác minh application/region/namespace và current v1 healthy.
2. Chuẩn bị signed v2 image/artifact + release notes.
3. Dùng SAE canary release một batch phù hợp quota, ví dụ **1 instance**.
4. Tạo/kiểm tra rule route **trusted QA/cohort** tới canary nếu cần.
5. Kiểm tra actual instance version qua trace, p95, business totals.
6. Nếu v2 lỗi, rollback batch; không vội promote.
7. Nếu v2 tốt, promote theo batch và theo dõi downstream.
8. Chỉ sau khi không còn cần lane, tháo rule/tag và kiểm soát governance billing.

Tất cả là **runbook minh họa**, không phải lệnh thay production. Vùng/ứng dụng hiện có có thể dùng tính năng SAE khác; phải đọc đúng UI/version.

## 16. EDAS: canary release có manual approval/promotion

Theo **EDAS Implement canary releases for Kubernetes applications (10/03/2026)**, EDAS:

1. Deploy nhóm canary instances v2 bên cạnh baseline v1.
2. Route traffic theo **content**, **ratio** hoặc **lane** khi feature được hỗ trợ.
3. Xem monitor và xác minh canary.
4. Operator **approve/promote** v2 cho các batches còn lại.
5. Nếu lỗi, rollback canary group về bản cũ.

**EDAS không tự promote toàn bộ sau khi canary không thấy lỗi**, cần phê duyệt thủ công theo docs.

### 16.1. Giới hạn EDAS cần biết

- **HSF** không được hỗ trợ trong flow canary mô tả; Spring Cloud/Dubbo được hỗ trợ theo matrix.
- Với Spring Cloud apps phụ thuộc `Deployment.Metadata.Name` hoặc `Deployment.Metadata.Uid` cho logic nội bộ, canary EDAS có thể gây behavior bất thường.
- **Ingress trực tiếp qua SLB tới app** không nhất thiết tuân canary policy EDAS; cần ứng dụng client/server trung gian đúng kiến trúc hoặc gateway phù hợp.
- Canary rule có thể có conditions theo cookie/header/parameter và percentage.

Đừng trộn hướng dẫn EDAS Kubernetes canary với MSE Cloud-native Gateway lane hoặc native Kubernetes rollout chỉ vì cùng từ “canary”.

### 16.2. EDAS/SAE vs ACK/MSE: chọn gì?

| Hệ đang chạy | Lựa chọn ban đầu | Chi phí trade-off |
|---|---|---|
| ACK native với Spring Cloud/Nacos | MSE Governance end-to-end lane + ACK Deployments | Agent fees, gateway/controller ops |
| SAE đã dùng quản lý app | SAE canary + MSE rules khi cần | Sao chép canary instances, MSE separate billing |
| EDAS managed K8s apps | EDAS canary workflow | EDAS edition/features, manual promotion |
| ECS Java Spring Cloud | MSE agent tags + Gateway hoặc custom LoadBalancer | ECS/agent scaling, startup config |
| Multi-language ACK | MSE Java agent + ASM/service mesh (khi supported) | Proxy/mesh overhead, license/network |
| Chỉ một API stateless | Gateway percent split/blue–green có thể đủ | Không cần full-link agent nếu không có downstream |

## 17. Cross-language full-link: Java agent và ASM

Một hệ có **Order Java/Spring Boot**, **Fraud Go** và **Inventory PHP**. Nếu chỉ Java services được MSE agent instrument, request qua Go/PHP có thể mất tag. Tài liệu **Implement end-to-end canary release for polyglot applications (27/08/2026)** mô tả phối hợp **MSE Java agent + Alibaba Cloud Service Mesh (ASM) proxies**, trong **MSE Governance Enterprise Edition** và môi trường ACK được hỗ trợ.

~~~mermaid
flowchart LR
  G["Gateway assigns gray context"] --> JAVA["Order Java + MSE Agent"]
  JAVA --> GO["Fraud Go + ASM proxy"]
  GO --> PHP["Inventory PHP + ASM proxy"]
  JAVA --> J2["Pricing Java + MSE Agent"]
  GO --> REG["Service routing config + telemetry"]
~~~

**Không đảm bảo mọi protocol tự động propagate context** khi có ASM: service mesh/sidecar phải biết header/tag, trust boundary và routing policies; thử đường HTTP/gRPC/RPC thực tế. Thêm sidecar có CPU/memory, latency, failure modes và phí vận hành; không bật trên production chỉ vì muốn “hỗ trợ đa ngôn ngữ”.

## 18. Header, cookie, RPC metadata và context propagation

### 18.1. Request context đi xuyên A→B→C thế nào?

Trong Spring Cloud:

~~~mermaid
sequenceDiagram
  participant U as User
  participant GW as Ingress
  participant A as Order v2
  participant B as Inventory v2
  participant C as Pricing v2
  U->>GW: HTTPS request + auth
  GW->>GW: Resolve trusted cohort=gray
  GW->>A: Forward with managed lane context
  A->>B: Supported Feign/LoadBalancer RPC
  B->>C: Supported RPC with context
  C-->>B: Price
  B-->>A: Stock response
  A-->>GW: Order result
  GW-->>U: HTTPS response
~~~

**Một HTTP header tự thêm** ở gateway chỉ có tác dụng nếu framework/backend proxy **nhận, truyền tiếp và dùng** nó đúng. MSE full-link agent có thể tự xử lý trong supported Spring Cloud/Dubbo calls; không nên “đụng” internal MSE headers ngoài tài liệu chỉ để ép tuyến.

### 18.2. Feign/RestTemplate/WebClient

| Client/hop | Rủi ro |
|---|---|
| **OpenFeign** qua service discovery | Version không đúng nếu client/agent không support hoặc context mất |
| **RestTemplate + LoadBalancer** | Chọn provider base khi context không được instrumented |
| **WebClient/Reactor** | ThreadLocal context mất qua async scheduler |
| **Raw URL/IP client** | Bypass service discovery/tag routing |
| **gRPC/custom client** | Có thể cần proxy/ASM routing hỗ trợ |
| **MQ consumer → RPC** | Async message có thể không mang gray context |
| **Scheduled task → RPC** | Không có ingress request/cookie; phải gắn trusted job context riêng |

Không tin **MDC/ThreadLocal** luôn đúng trên Reactor WebFlux/virtual threads/asynchronous tasks. Khi tự viết propagation, dùng cơ chế context phù hợp framework/SDK, clear sau request để tránh rò rỉ cohort/tenant giữa các requests trong thread pool.

### 18.3. Log được tag nhưng route sai

Một middleware có thể log `lane=gray` trong A, nhưng B vẫn gọi qua K8s ClusterIP và nhận stable. Logging **intended lane** không thay bằng chứng **actual target version**. Traces cần hiển thị **caller, callee, service instance address, build SHA, tag, route reason, fallback reason**.

## 19. Fallback policy: availability hay isolation?

Trong **MSE end-to-end** docs, nếu service không có gray provider, traffic thường **fallback về untagged base**. Điều đó giúp trải nghiệm không bị lỗi chỉ vì chưa deploy phiên bản ở mọi hop, nhưng không phải lúc nào đúng nghiệp vụ.

### 19.1. Một tình huống fallback hợp lý

Order v2 thêm trường tùy chọn `couponCode`, Inventory stable vẫn hiểu đầy đủ các trường cũ và bỏ qua coupon. Routing A-gray→Inventory-base có thể hợp lý nếu **API contract backward compatible** và kết quả đã được test.

### 19.2. Một tình huống fallback nguy hiểm

Pricing v2 gửi field `taxMode=NEW` mà Inventory v1 không hiểu, dẫn tới tổng tiền sai. Nếu Pricing gray fallback vào v1 downstream, hệ có thể trả kết quả sai nhưng HTTP 200. Trong trường hợp này cần **strict isolation/fail closed** ở application/mesh hoặc không release Pricing v2 cho tới khi Inventory tương thích.

### 19.3. Isolation matrix

| Tình huống | Fallback allowed? | Bằng chứng |
|---|---|---|
| Canary handler thêm optional response field | Có thể | Consumer compatibility |
| Database migration additive | Có thể | Schema read/write tests |
| Destructive schema change | Không | Expand–contract chưa hoàn tất |
| Payment/refund algorithm mới | Chỉ sau business review | Idempotency và ledger reconciliation |
| Shadow-read endpoint | Có thể | Không có writes/side effects |
| Canary-only test tenant data | Không được fallback vào production tenant | Data isolation controls |
| New MQ event schema | Phụ thuộc consumer backward compatibility | Mixed-version replay tests |

**MSE fallback là routing behavior**, không phải quyết định business risk. Nếu nghiêm ngặt, app phải validate feature/version expectations và có hành vi fail-safe.

## 20. Database schema và contract khi v1/v2 chạy song song

Gray release yêu cầu một giai đoạn **cả v1 và v2 cùng tồn tại**. Điều này tạo ra ràng buộc khác rolling deploy toàn bộ ở downtime.

### 20.1. Expand–migrate–contract

Ví dụ đổi dữ liệu đơn hàng:

~~~mermaid
flowchart LR
  EXP["Expand: add nullable column/new table"] --> DUAL["v1 + v2 coexist"]
  DUAL --> MIG["Backfill data + verify"]
  MIG --> FLIP["Cut traffic to v2, verify stable"]
  FLIP --> CONTRACT["Contract: remove legacy only after no v1 consumers"]
~~~

1. **Expand:** thêm cột nullable với default phù hợp, tạo bảng/index mới nếu cần; v1 vẫn chạy được.
2. **Dual read/write logic:** v2 hiểu cả schema cũ/mới, versioned API; nếu cần dual-write thì có reconciliation và không double writes.
3. **Migrate/backfill:** dữ liệu cũ được chuyển theo batch/transaction, đo locks/replication lag.
4. **Switch:** tăng traffic gray theo gates, monitor business outcomes.
5. **Contract:** chỉ xóa cột/field cũ khi không còn pods/jobs/consumers v1 và backup/PITR được chứng minh.
6. **Rollback:** phải quay về v1 **mà không phá dữ liệu đã được v2 ghi**.

**Không chạy `DROP COLUMN` trước gray rollout** rồi mong rollback container image giải quyết được schema. Rollback code **không đồng nghĩa rollback DB state**.

### 20.2. API compatibility matrix

| Client | Order v1 | Order v2 |
|---|---|---|
| Mobile client cũ | Must work | Must work trong canary nếu nhận |
| Spring Gateway v1 | Must work | Must work |
| Inventory v1 | Must work | Must work khi fallback được phép |
| Pricing v1 | Must work | Chỉ nếu contract support |
| Background worker v1 | Must work | Must work với event schema v2 hoặc buffer |

Một microservice version có thể không được deploy gray nhưng vẫn **gián tiếp nhận data format mới** qua DB/MQ/cache, vì vậy contract tests không chỉ trên HTTP.

### 20.3. Shared DB và transactions

Cả A-stable và A-gray dùng chung RDS có thể:

- Ghi cùng bảng `orders`.
- Dùng khác nhau column default/enum values.
- Cùng update optimistic locking `version`.
- Race trên inventory reservation.
- Tạo duplicate outbox event nếu payment callback retry.

Cần **unique constraints, idempotency key, conditional update, transaction isolation, lock handling**. Traffic isolation **không bảo đảm transaction isolation** giữa versions.

## 21. Cache, Redis/Tair và stateful session

Nếu stable và gray cùng Redis/Tair cache:

- v2 ghi một JSON object schema mới; v1 deserialize lỗi.
- v2 đổi cache key namespace; v1 miss/hit sai.
- v2 đưa enum mới vào session; v1 không hiểu.
- User được route qua lanes khác nhau sẽ thấy carts/config inconsistent.

**Các lựa chọn:** versioned cache keys (`price:v2:{id}`), backward-compatible serializers, TTL/dual-read, explicit invalidation và stable sticky cohort. Đừng đơn giản flush toàn Redis production khi v2 có lỗi vì có thể phá v1. Ràng buộc session state cần kiểm chứng trên web/mobile clients.

### 21.1. Sticky session không phải sticky server

- **Sticky cohort:** user luôn được chọn cùng lane qua các requests.
- **Sticky pod:** user luôn tới cùng Pod instance (nếu LB supports).
- **Sticky transaction:** các bước nghiệp vụ chỉ thực thi một lần dựa DB state.

Một hệ nên ưu tiên **stateless services + sticky cohort + transactional DB**, không phụ thuộc cùng một Pod có memory session mãi.

## 22. MQ gray routing: RocketMQ có trường hợp dễ nhân đôi

HTTP lane propagation **không tự đảm bảo** asynchronous message processing cũng thuộc lane gray. Theo **MSE Configure message canary release (10/03/2026)**:

- Tính năng này hiện áp dụng **RocketMQ** trong MSE messaging gray, không mặc định RabbitMQ/SMQ/Kafka.
- Producer/consumer cần **đều được onboard và bật messaging gray** theo docs.
- Agent gắn environment context vào message properties, filter consumption theo tag.
- Có client/server version constraints: Alibaba Cloud RocketMQ 5.x hỗ trợ server-side filtering; 4.x Platinum cho server-side SQL-92; client-side filtering có chi phí/rủi ro.
- **MSE Agent không hỗ trợ transactional messages** trong tính năng được mô tả.
- Consumer group canary được đổi tên dạng `group1_gray`; với ApsaraMQ commercial cần tạo group đó trước.
- Bật/tắt tính năng có thể cần restart nodes; một số thay đổi consumption rules có thể dynamic theo docs.

### 22.1. Lưu ý đặc biệt: mặc định canary message có thể được hai nhóm consume

Docs 2026 ghi nhận trong một configuration mặc định:

- **Baseline messages** → chỉ baseline consumers.
- **Canary messages** → **cả baseline và canary consumers**, mỗi nhóm consume độc lập.
- Muốn canary messages chỉ tới gray, **bỏ chọn Baseline Consumer** cho tag tương ứng trong cấu hình.

**Đây là rủi ro với payment/email/stock:** nếu hai nhóm cùng nhận `OrderPaid` và cả hai thực hiện side effect, có thể **tạo hai hóa đơn** hoặc gửi email hai lần. Đừng bật messaging gray rồi coi version isolation tự động hoàn hảo. Bảo đảm idempotency ở consumer và kiểm tra routing policy.

### 22.2. Message gray data flow

~~~mermaid
flowchart LR
  PROD["Gray producer or base handling gray request"] --> MQ["RocketMQ tagged message"]
  MQ --> CAN["Canary group: group1_gray"]
  MQ -. "Baseline consumer enabled?" .-> BASE["Base group: group1"]
  CAN --> IDEM["Idempotent effect ledger"]
  BASE --> IDEM
  IDEM --> DB["RDS business commit once"]
~~~

Trong một số rollout chỉ muốn **canary consumers shadow/read-only**, việc cả hai nhóm nhận có thể chủ đích. Nhưng nếu có writes, cần policy rõ: baseline off đối với gray message hoặc sử dụng effect dedupe.

### 22.3. Không tắt canary consumer quá sớm

Với dynamic canary consumers, docs hướng dẫn so **offsets của baseline và canary consumer groups**, đảm bảo không mất gray messages khi chuyển lại baseline. Có thể có **duplicate consumption** khi chuyển, vì vậy business handler phải idempotent. MSE docs còn lưu ý xóa unused canary consumer group đúng quy trình; nếu để đó, nhóm có thể backlog và sau này replay unexpected old messages.

**Không dùng thao tác delete consumer group/offset reset trên production để test.** Cần owner, recovery plan, DLQ/backlog metrics, row count và approval.

### 22.4. Transactional outbox vẫn quan trọng

Payment v2 ghi DB rồi publish MQ; nếu process crash trước publish thì mất event, dù lane routing đúng. Dùng **RDS transactional outbox + dispatcher + idempotent consumer**, không xem MSE agent là transaction coordinator.

## 23. Reliability: circuit breaking, retries và graceful shutdown

MSE traffic governance còn có **traffic protection, circuit breakers, overload protection và graceful start/shutdown** theo tài liệu 2026. Gray deployment không thể đánh giá chỉ theo HTTP 200.

| Failure | Hậu quả | Kiểm soát |
|---|---|---|
| Canary pod chưa Ready | Traffic fail/5xx hoặc fallback sai | Readiness, slow start/warmup |
| Gray pod bị lỗi hàng loạt | Spike 5xx, DB connection exhaustion | Circuit breaking + automatic/approved stop |
| Consumer retries cross-version | Thao tác lặp ở stable/gray | Idempotency, per-lane message policy |
| RPC timeout rồi retry sang stable | Một business request xử lý hai lần | Idempotency, retry budget, route trace |
| App dừng khi in-flight requests | Incomplete order/payment | Graceful termination, preStop, drain |
| Gateway ingress không đồng nhất | Một phần requests đi rule cũ | Controlled rollout, config convergence |
| Registry stale | Client chọn pod đã chết | Health checks, discovery TTL/refresh |
| Backend DB lock tăng | Order throughput giảm cả stable | Resource protection, rollback gating |

### 23.1. Retry không được thay đổi semantics

Một request `POST /payments` tới gray, timeout, rồi retry vào stable có thể tạo **hai payment attempts** nếu API không có idempotency key. Với write operations, fallback/retry phải giữ business key, đọc provider state và không tái thực thi mù quáng; strict route isolation có thể an toàn hơn “cứ có lỗi thì gọi stable”.

### 23.2. Circuit breaking có thể che lỗi version

Nếu canary lỗi và MSE/Sentinel tự chuyển nhiều traffic về base, aggregate success rate có thể đẹp, nhưng canary **thực sự không đạt**. Tách metrics:

- Intended gray traffic.
- Actual gray-provider requests.
- Fallback-to-base count/reason.
- Canary error/breaker-open rate.
- Final business success and duplicated side effects.

Cần alert khi canary **không còn nhận traffic** dù rule vẫn Enabled; đó không phải bằng chứng canary tốt.

## 24. Security: tag không phải identity/authorization

### 24.1. Các lớp

| Lớp | Yêu cầu |
|---|---|
| **Ingress/Gateway** | TLS, auth, trusted cohort extraction, strip client-supplied internal headers |
| **RAM/STS** | Quyền quản trị lane/rule/agent và Nacos registry tối thiểu |
| **Nacos/MSE** | Namespace isolation, service/instance authorization, change audit |
| **VPC/SG/NetworkPolicy** | Chỉ các clients/services được phép kết nối RPC/RDS |
| **Application** | Tenant authorization ở API/DB, không theo gray tag |
| **Secrets/KMS** | Không chia sẻ production payment secrets sang gray sandbox |
| **CI/CD** | Signed image, SBOM/SCA, approval, immutable artifact digest |
| **Observability** | Trace IDs + tags nhưng mask PII, quyền xem logs theo team |
| **MQ** | Topic/group least privilege, no cross-tenant consumption |
| **Database** | Native grants, row ownership/tenant scope, audit và backup/PITR |

**Một client không được truy cập sản phẩm mới chỉ bằng cách tự gửi `X-Canary-Cohort=qa`**. Tính năng mới vẫn cần authorization/entitlement ở backend; gray chỉ chọn nơi request được xử lý.

### 24.2. Lane bleed và tenant data leak

Nếu tester tenant A vào gray và request được fallback đến stable B đọc tenant B vì mất authorized context, đó là security incident chứ không phải “route hơi sai”. Tenant ID, role, scope phải được xác minh ở từng service; gray lane context chỉ bổ sung và **không bao giờ thay tenant authorization**.

### 24.3. QA header và logging

Một cách thử route là header `X-Lab-Cohort: qa` được gateway cấp cho IAM-authenticated QA, chỉ trên LAB. Không log cookie session, JWT hoặc PII trong debug header. Đừng copy config production auth tokens vào thử canary.

## 25. Observability: lấy bằng chứng từng hop

### 25.1. MSE và ARMS cung cấp gì?

Tài liệu **MSE Application Governance (18/06/2026)** nêu application overview hiển thị **QPS/top interfaces**, API details có **response time/abnormal requests/concurrency**, node details có traffic và OS metrics. Kết hợp **Application Real-Time Monitoring Service (ARMS)**, **Simple Log Service (SLS)** và **CloudMonitor** để xem distributed traces, logs và alerts, tùy tích hợp hiện có.

**Không giả định có sẵn một metric hoàn hảo tên `lane_fallback_total` ở mọi edition**. Nhiều metrics như business conversion, fallback reason hay per-user cohort consistency là **custom instrumentation**.

### 25.2. Cột log gợi ý

~~~json
{
  "timestampUtc": "2026-11-29T03:20:00Z",
  "traceId": "trace-demo-777",
  "requestId": "req-demo-001",
  "service": "pricing-service",
  "instanceVersion": "v2-lab",
  "actualLane": "gray",
  "intendedLane": "gray",
  "routeDecision": "MATCHED_TAG",
  "caller": "inventory-service",
  "tenantScope": "tenant-demo",
  "httpStatus": 200,
  "durationMs": 38,
  "businessOutcome": "QUOTE_CREATED"
}
~~~

Đây là **schema logging tự thiết kế**, không phải MSE log format chính thức. Không log personal user ID/raw tokens/secret. `tenantScope` nên masked/pseudonymized nếu là dữ liệu nhạy cảm.

### 25.3. SLO và guardrails

| SLO/Metric | Stable | Gray | Cách ra quyết định |
|---|---|---|---|
| Availability success | Baseline | Theo traffic thực nhận | Stop nếu regression theo error budget |
| HTTP 5xx/4xx | Theo endpoint | So cùng cohort mix | Đừng tính business 4xx thành server error |
| p50/p95/p99 latency | Baseline | Chênh lệch và confidence | Stop nếu p99 vượt ngưỡng |
| DB commit error/deadlock | Baseline | So per-version caller | Stop nếu shared DB ảnh hưởng stable |
| Payment/refund invariants | Đúng tuyệt đối | Đúng tuyệt đối | **Critical: No-Go** khi duplicate |
| Conversion/revenue | Baseline | Cohort-normalized | Chú ý traffic selection bias |
| CPU/Memory/GC | Normal | Under same load | Cân đối resources/HPA |
| MQ retry/DLQ | Normal | Per consumer group | Stop nếu messages leak/double effects |
| Route correctness | Stable→base | Gray→expected tags | No-Go khi routing nhầm data |
| Fallback count | Baseline | Theo policy | Đột tăng báo thiếu canary/sự cố |
| Cost per request | Baseline | Canary | Không chỉ giá agent |

### 25.4. End-to-end trace

~~~mermaid
sequenceDiagram
  participant GW as Ingress
  participant O as Order gray
  participant I as Inventory base (fallback)
  participant P as Pricing gray
  GW->>O: cohort=gray, trace=777
  O->>I: lane still gray? fallback reason=NO_PROVIDER
  I->>P: context must survive supported hop
  P-->>I: quote v2
  I-->>O: response
  O-->>GW: business result
~~~

Sau trace, người học phải trả lời: tại sao Inventory base được chọn? Có nằm trong compatibility matrix không? Có side effect? Đã ghi record được schema v1/v2 đọc chung chưa?

### 25.5. Số liệu cần snapshot trước/sau

~~~text
Release ID / image digest / build SHA:
MSE namespace / gateway / agent versions:
Tag routing rule / lane group:
Expected cohort and actual QPS distribution:
Per-service actual provider version:
Full call chain trace IDs:
p50/p95/p99 response time by route:
HTTP 5xx / exception / circuit-open:
RDS errors/deadlocks/row totals:
MQ producer/consumer groups and DLQ:
Fallback-to-baseline counts and causes:
Business idempotency/revenue invariants:
Cost delta and headroom:
Decision: PROCEED / HOLD / ROLLBACK
Approver, evidence links, timestamp:
~~~

## 26. Release pipeline và manual gates

Một pipeline canary cần tách **deploy artifact**, **enable routing**, **promote traffic** và **clean up**.

~~~mermaid
flowchart TD
  BUILD["Build signed v2 + unit/contract/security tests"] --> STAGE["Staging integration tests"]
  STAGE --> DEPLOY["Deploy gray pods; 0% production"]
  DEPLOY --> SMOKE["Smoke via authenticated QA cohort"]
  SMOKE --> G1{"Routing + business checks pass?"}
  G1 -->|"No"| STOP["Disable gray route, investigate/rollback"]
  G1 -->|"Yes"| R1["1% traffic"]
  R1 --> G2{"SLO, p99, side effects OK?"}
  G2 -->|"No"| STOP
  G2 -->|"Yes"| R2["5% → 10% → 25% → 50%"]
  R2 --> G3{"All required metrics OK?"}
  G3 -->|"No"| STOP
  G3 -->|"Yes"| PROM["Promote stable version to v2"]
  PROM --> CHECK["Monitor + remove old resources safely"]
~~~

### 26.1. Mỗi gate cần bằng chứng

- **Build gate:** SBOM/dependency scan, unit tests và API contract tests.
- **Staging gate:** Nacos, Gateway/Feign, RDS/MQ integration tests.
- **Gray smoke:** actual tag route trace, user-level consistency.
- **Business gate:** payment/invoice/stock invariants, PII/tenant boundaries.
- **Performance gate:** matched traffic volume, latency/confidence, resource saturation.
- **Rollback gate:** cách disable lane/rule, restore image, không xóa DB data mới.
- **Approval:** đúng owner, SRE/DBA/Security tùy impact.

### 26.2. Promotion không có nghĩa xóa mọi dấu vết

Sau khi v2 nhận 100% traffic: giữ v1 artifact/image digest và deployment rollback window theo policy; xác nhận không còn v1 pods/consumers/cron jobs rồi mới contract schema; cập nhật Nacos metadata/version tags và monitor. Không xóa metrics/traces vừa dùng đánh giá hoặc DB backup để tiết kiệm vài đồng.

## 27. Rollback theo từng tầng

### 27.1. Điều gì xảy ra khi “turn off gray lane”?

Thông thường thao tác disable/close lane làm traffic quay về baseline; nhưng:

- Requests **in-flight** có thể tiếp tục xử lý trên gray.
- Jobs/consumer messages đã phát vẫn có thể đến sau.
- DB writes từ gray **không tự hoàn tác**.
- Cache keys/data đã được gray ghi vẫn tồn tại.
- Mobile clients có thể cache response/flag mới.

### 27.2. Playbook rollback

1. **Freeze promotion** và ghi release/incident ID.
2. Nếu lỗi security/financial critical: **tắt rule lane hoặc route gray về stable** theo cơ chế được phê duyệt.
3. Verify new incoming requests thật sự về stable, kiểm tra gateway/registry convergence và fallback.
4. Đánh giá in-flight requests, downstream retries và MQ consumer groups.
5. Roll back image/deployment nếu cần; đừng chỉ disable label mà để gray pods tiếp tục nhận traffic từ path khác.
6. Kiểm tra DB schemas/data/migration có backward compatible không; nếu không, xử lý **forward-fix**/reconcile dưới DBA.
7. Reconcile payment/inventory/invoice effects, không phát lại bừa toàn bộ messages.
8. Theo dõi error budget/p99 và khôi phục stable SLO.
9. Lưu audit, root cause, owner và patch plan.
10. Chỉ clean canary resources sau khi chứng minh không còn requests/jobs/consumers cần dùng.

### 27.3. Rollback decision table

| Lỗi | Hành động đầu |
|---|---|
| v2 5xx tăng nhưng data chưa bị ghi sai | Disable gray route, rollback pods |
| v2 ghi enum v1 không đọc được | Stop gray, chạy compatibility fix, không rollback DB mù |
| Payment duplicate | P0 freeze writes/reconcile provider, effect ledger |
| Traffic bị route sai tenant | Security incident, fail closed, revoke risky rule |
| MQ canary group backlog | Giữ durable messages, theo offsets/runbook, không xóa group ngay |
| MSE tag mất trên một pod | Remove unhealthy pod khỏi route, sửa agent onboarding |
| Canary không nhận traffic do fallback | Verify available gray providers, alerts; không coi “0 errors” là PASS |
| Gateway rule conflict | Chọn một control plane, rollback conflicting configuration |
| Config canary mới gây crash | Restore Nacos config target, không áp rộng |

**Một lệnh rollback Kubernetes** không phải “Undo” toàn bộ business state. Rollback an toàn là phục hồi tuyến traffic **và** bảo toàn dữ liệu/transactions.

## 28. FinOps và chi phí song song hai phiên bản

### 28.1. Các lớp chi phí

| Thành phần | Driver chính | Ghi chú khi gray release |
|---|---|---|
| **MSE Governance agent** | Số agents × giờ hoạt động × edition price | Mỗi pod/JVM có thể tương ứng một agent |
| **MSE Gateway/Ingress** | Gateway instance/throughput và tier | Không thay bằng chi phí Java agent |
| **MSE Nacos** | Registry/config engine instance edition/quota | Giá khác MSE Governance |
| **ACK** | Nodes, pods CPU/RAM, load balancers, network | Gray pods tăng reserved capacity |
| **SAE/EDAS** | Instances/resources và product management | Có billing riêng, không gộp agent rate |
| **RDS/PolarDB** | Connection count, read/write I/O, indexes, backup | v1+v2 cùng tăng tải |
| **RocketMQ** | Topics/groups, message traffic/storage | Canary group có thể consume thêm một lần |
| **ARMS/SLS/CloudMonitor** | Traces, logs, retention, alerts | Tagging theo lane tăng cardinality |
| **CDN/ALB/API Gateway** | Requests, bandwidth, rule/bandwidth tiers | Shadow/duplicate requests tăng traffic |
| **CI/CD/ACR** | Builds, images, scanning, release orchestration | Giữ hai image versions và artifacts |
| **Operations** | Monitor/rollback/on-call và test workload | Cost để giảm outage và false positives |

### 28.2. Đơn giá agent tham khảo trong docs 03/2026

Tài liệu **MSE Governance Billing Overview (02/03/2026)**:

| Edition | Giá tham khảo |
|---|---:|
| **Professional** | **USD 0,008 / agent / giờ** |
| **Enterprise** | **USD 0,025 / agent / giờ** |

MSE Governance tính pay-as-you-go theo **số application agents đang chạy × duration**, làm tròn phần giờ theo chính sách công bố. Một agent đại diện một ứng dụng process/pod instance được governance. **Đây là snapshot tài liệu, không phải báo giá hiện tại của account/region, chưa thuế/discount.**

Giả sử Professional Edition có 10 stable instances, gray tăng thêm 5 instances, cả 15 chạy 24 giờ:

\[
C_{15}=15\times24\times0.008=2.88\ \mathrm{USD/day}
\]

Baseline chỉ có 10 agents:

\[
C_{10}=10\times24\times0.008=1.92\ \mathrm{USD/day}
\]

Phần tăng do **5 gray agents**:

\[
\Delta C=0.96\ \mathrm{USD/day}
\]

Đây **chỉ là phần MSE agent**, không bao gồm 5 pods CPU/RAM, RDS, MSE Gateway, Nacos, MQ và observability.

### 28.3. TCO đầy đủ

\[
TCO_{\mathrm{gray}}=
C_{\mathrm{MSE}}+
C_{\mathrm{extra\ compute}}+
C_{\mathrm{gateway}}+
C_{\mathrm{database}}+
C_{\mathrm{messaging}}+
C_{\mathrm{observability}}+
C_{\mathrm{operations}}
\]

Canary không nhất thiết có TCO âm so với deploy toàn bộ ngay, vì nó tốn capacity song song. Giá trị nhận được là **giảm blast radius và phát hiện lỗi sớm**. Cần so **chi phí + rủi ro với cùng SLO/security requirements**, không chỉ so tiền agent.

### 28.4. MSE governance phí vẫn chạy nếu rule đã xóa

Theo docs SAE, **xóa canary rule không dừng billing MSE Governance** nếu agents vẫn bật. Không disable governance tùy tiện để tiết kiệm: có thể **restart application và tắt graceful shutdown/traffic protection**. Dùng product billing console, labels `owner`/`environment`/`cost-center`, budget alerts, rightsizing và lịch cleanup sau release đã phê duyệt.

## 29. Lab 1 — Thiết kế policy gray release cho Order→Inventory→Pricing

**Mục tiêu:** chỉ làm trên giấy; không tạo/đổi MSE rule.

### 29.1. Bài toán

- Order v1 và Pricing v1 đang chạy trên ACK; Inventory v1 dùng Nacos.
- Order v2 và Pricing v2 có canary pods, Inventory chưa có v2.
- User QA đã xác thực với `userId=qa-001`.
- Ngân sách thử trên production tối đa **5% requests**, không được tác động các orders của những người chưa chọn vào gray.
- Pricing v2 thêm trường tùy chọn `couponCode`, stable Inventory không dùng trường mới.
- RDS và RocketMQ chia sẻ giữa versions.
- Release chỉ thành công khi đúng lane, không duplicate invoices, p99 không tăng vượt ngưỡng đã duyệt.

### 29.2. Thiết kế lane

~~~mermaid
flowchart LR
  U1["QA user"] --> GW["MSE Gateway: trusted cohort=gray"]
  U2["Normal user"] --> GW
  GW --> O2["Order gray v2"]
  GW --> O1["Order base v1"]
  O2 --> I1["Inventory base (no gray)"]
  I1 --> P2["Pricing gray v2"]
  O1 --> I0["Inventory base v1"]
  I0 --> P1["Pricing base v1"]
~~~

Nhiệm vụ học viên:

1. Xác định **lane group** gồm những apps nào.
2. Chọn mode content-based cho QA vì muốn sticky.
3. Giải thích tại sao Inventory **fallback base**; chứng minh nó tương thích `couponCode`.
4. Mô tả header/cookie trusted từ gateway và cách chống spoof.
5. Viết invariant: **mọi order PAID chỉ có một invoice và một inventory reservation**.
6. Với 5% production traffic, nêu cách chọn stable cohort khi hash trên userId.
7. Đề xuất tags trên pods và kiểm tra MSE agent.
8. Định nghĩa test bắt lỗi **Pricing v2 ghi data mà Inventory v1 không đọc được**.
9. Đề xuất rollback khi p99 Pricing gray tăng 2×.
10. Nêu tối thiểu sáu metrics phải ghi.

### 29.3. Gợi ý đáp án

- **Content-based lane** với userId verified, không raw `X-Gray`.
- Order/Pricing gray pods gắn `alicloud.service.tag=gray`, Inventory để untagged.
- End-to-end MSE agent truyền context qua supported hops.
- Fallback Inventory v1 **chỉ được phép** nếu có contract tests.
- Default traffic base; QA cohort nhận gray, trial 5% user cohort dùng hash ổn định nếu load cho phép.
- Không tính “Pricing v2 HTTP 200” là thành công nếu business order totals sai.

## 30. Lab 2 — Đọc kiến trúc từ YAML/Nacos metadata

**Mục tiêu:** phân biệt Kubernetes label, Nacos metadata và MSE routing; không áp manifest.

### 30.1. Hai cấu hình

**A — Nacos metadata:**

~~~yaml
spring:
  cloud:
    nacos:
      discovery:
        metadata:
          release: gray
~~~

**B — ACK Pod template:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service-gray
spec:
  template:
    metadata:
      labels:
        msePilotAutoEnable: "on"
        msePilotCreateAppName: order-service
        alicloud.service.tag: gray
~~~

Manifest B là **đoạn YAML minh họa**, chưa đủ fields Kubernetes để triển khai. Câu hỏi:

1. A có tự bật MSE end-to-end routing không? **Không**.
2. B có đủ để chứng minh traffic vào gray không? **Không**, còn agent/registry/lane/rules.
3. Base nên gắn `alicloud.service.tag=stable` hay untagged? **Untagged** theo MSE full-link definition.
4. Một request đi thẳng Kubernetes ClusterIP có tuân MSE routing không? **Không mặc định**.
5. Feign nhận 200 từ `pricing-service` có chứng minh đúng v2 không? **Không**, phải trace actual provider.
6. Có thể dùng Helm/CI/CD viết labels vào chart? Có, nhưng chỉ với template/version/ownership phù hợp và change control.

### 30.2. Read-only commands nếu có quyền trên LAB

~~~bash
# Chỉ chạy với kube-context chỉ đọc, namespace LAB được phép.
kubectl config current-context
kubectl get deployments -n commerce-lab
kubectl get pods -n commerce-lab -l app=pricing-service --show-labels
kubectl get pods -n commerce-lab -l app=pricing-service -L alicloud.service.tag

# Chỉ kiểm tra metadata; không apply, edit, delete, rollout restart.
~~~

Nếu không có cluster LAB/kubeconfig, chỉ đọc YAML ở trên và đánh dấu bài tập **tabletop**. Không xin quyền production để hoàn thành bài.

### 30.3. Tiêu chí đạt

- Gọi đúng điều kiện kích hoạt MSE agent và supported framework.
- Phân biệt **metadata release=gray** với **service tag=gray**.
- Không giả định K8s labels tự xử lý header propagation.
- Chỉ đề xuất rollout khi baseline resources, fallback và IAM đều đã kiểm tra.
- Ghi được ít nhất một trace mong đợi A-gray→B-base→C-gray và một negative trace.

## 31. Lab 3 — Truth table content/ratio routing

### 31.1. Policy mẫu

Policy của gateway (chỉ mô tả logic, không là MSE DSL):

~~~yaml
# Pseudopolicy: dùng cho review chứ không import vào Console.
cohort:
  type: content
  allow:
    - authenticatedUserRole: QA
      tenant: tenant-test
      pathPrefix: /checkout
  stableHash:
    field: verifiedUserId
    rolloutPercent: 5
route:
  grayLane: gray
  baseLane: untagged
onGrayProviderMissing:
  strategy: fallback-if-contract-compatible
security:
  stripUntrustedInternalHeaders: true
~~~

### 31.2. Bảng test

| Request | QA role? | Tenant | Path | Hash cohort | Kỳ vọng |
|---|---|---|---|---|---|
| T1 | Có | tenant-test | /checkout/100 | bất kỳ | gray |
| T2 | Không | tenant-test | /checkout/100 | base | stable |
| T3 | Không | tenant-test | /checkout/100 | gray 5% | gray nếu policy bật hash branch |
| T4 | Có | tenant-prod | /checkout/100 | base | stable |
| T5 | Có | tenant-test | /public | base | stable |
| T6 | Không | tenant-prod | /checkout/100 | base | stable |
| T7 | Không | tenant-test | /checkout/100 + forged gray header | base | stable |
| T8 | Có | tenant-test | /checkout/100 | gray nhưng Pricing gray down | fallback hoặc fail closed theo gate |

**Lưu ý:** hai nhánh QA/5% hash trong bảng có thể được cấu hình **OR** ở cấp policy cao hơn, nhưng **điều kiện QA role AND tenant AND path** phải giữ đúng. Thay đổi thứ tự đánh giá có thể làm T3/T8 khác; học viên phải viết một predicate rõ, không chỉ điền tên tag.

### 31.3. Truy vết routes

Học viên điền:

~~~text
requestId:
authenticated principal:
cohort assignment:
ingress rule matched:
Order actual version:
Inventory actual version:
Pricing actual version:
any fallback? reason:
DB effect / message effect:
HTTP outcome:
time p99 measurement:
Go/No-Go:
~~~

## 32. Lab 4 — MQ canary và tác dụng phụ lặp

**Mục tiêu:** nắm được điểm khác với full-link HTTP.

Một event `OrderPaid{id=order-007}` được phát từ gray producer. MSE messaging gray trên RocketMQ được bật cho producer + consumers, tag `gray`. Config mặc định vẫn **chọn baseline consumer** xử lý canary messages.

### 32.1. Tình huống

- Group `invoice-workers` stable nhận event.
- Group `invoice-workers_gray` gray nhận event.
- Cả hai nhóm đều tạo invoice trên cùng RDS.
- Stable và gray dùng cùng business key `invoice:order-007:payment-v1`.

**Hỏi:** có khả năng cả hai consumers cùng nhận không? **Có theo default behavior được docs mô tả**. Có thể tránh tạo hai invoices bằng gì? **Unique business effect ledger và transaction**; ngoài ra cấu hình không cho baseline consumer nhận gray message khi yêu cầu strict isolation.

### 32.2. Một bảng trước/sau

| Lựa chọn | Baseline consumer nhận gray message? | Rủi ro |
|---|---|---|
| Default nếu chưa bỏ chọn Baseline Consumer | Có | Double side effects nếu không idempotent |
| Bỏ chọn Baseline Consumer cho tag gray | Không theo policy | Backlog khi canary consumers offline |
| Tắt toàn bộ gray consumers mà chưa restore baseline | Có thể backlog/mất coverage | Cần offsets/runbook |
| Re-enable baseline rồi remove gray group theo docs | Chuyển xử lý có kiểm soát | Có thể duplicate, cần ledger |

Không chạm **production RocketMQ consumer groups** để kiểm thử bảng này. Chỉ mô phỏng consumer behavior và dùng metrics giả, hoặc triển khai trên MQ LAB cô lập có quota đủ.

### 32.3. Lập release/revoke checklist

- Agent/client/server compatibility.
- Group `group1_gray` đã được tạo khi dùng ApsaraMQ.
- SQL-92 server-side filtering nếu hỗ trợ, không client-side burden vô hạn.
- Producer/consumer đều enable và restart khi cần.
- Consumption matrix của canary/baseline được hiểu và phê duyệt.
- Offset comparison trước khi thu hồi dynamic canary.
- Dedupe ledger đủ bền vững và downstream provider idempotency.
- DLQ/backlog age và capacity alarms.
- Không dùng MSE messaging gray như một transaction coordinator.

## 33. Lab 5 — Canary release game day và rollback tabletop

Một release `pricing-v2` đang ở 10% traffic. Sau 8 phút:

- Gray QPS 800/s, stable 7.200/s.
- Gray p99 1.2s, stable p99 0.35s.
- Gray HTTP 5xx 1.2%, stable 0.1%.
- Fallback-to-base tăng từ 0 lên 20% gray requests.
- DB deadlocks tăng 4× khi cả versions chạy.
- QA báo một số orders tính sai tổng tiền.

### 33.1. Quyết định

**No-Go/rollback ngay.** Không tăng 10→25% chỉ vì QPS ổn. Lý do: business totals sai là điều kiện dừng nghiêm trọng; lỗi HTTP/latency và DB contention cũng vượt ngưỡng hợp lý của một release an toàn.

### 33.2. Runbook nhóm học viên viết

1. Ghi release ID/image digest, MSE lane rule, owners và timestamp.
2. Dừng tăng traffic, disable gray route theo change/incident procedure.
3. Xác minh incoming requests quay về untagged stable thực sự, qua traces.
4. Kiểm tra in-flight writes/feign retries/async MQ groups.
5. Freeze risky side effects nếu cần, reconcile đơn tính sai.
6. So DB schema/data, tránh rollback code phá dữ liệu đã ghi bởi v2.
7. Điều tra fallback spike: thiếu gray nodes, agent, registry hay circuit breaker.
8. Thu thập p99/error/DB telemetry và root cause.
9. Chuẩn bị fix + contract tests + review; **không tự retry lại mọi order**.
10. Đóng incident sau recovery và ghi postmortem.

### 33.3. Bằng chứng

Mỗi nhóm nộp **trace A/B/C**, screenshot hoặc bảng dữ liệu mock, timeline rollback, business invariants, ước lượng TCO và Go/No-Go criteria; không cần cluster production.

## 34. Troubleshooting: request không vào đúng version

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| MSE Console không thấy app | Chưa onboard agent/namespace sai | ack-onepilot, app name, region |
| Pod có tag nhưng không route gray | Label sai cấp hoặc rule disabled | Pod template, MSE instance details |
| Nacos metadata release=gray nhưng traffic random | Không có MSE/custom tag-aware policy | LoadBalancer, actual provider |
| Gray 0 QPS dù rule Enabled | Conditions không match, traffic split=0, provider thiếu | Rule/trace/cohort samples |
| Normal users rơi vào gray | Unmatched distribution >0 gray | Traffic Distribution, priorities |
| QA có header gray nhưng đi base | Header bị strip, auth không match | Gateway trusted context |
| User nhận v1/v2 xen kẽ | Ratio random và không sticky | Cohort hash/cookie |
| A-gray gọi B-stable | B không có gray, fallback policy | Provider inventory, lanes |
| A-gray→B-base→C-base dù C-gray có | B không propagate context | Framework/agent/client path |
| Direct K8s Service truy cập cả v1/v2 | ClusterIP selector chọn chung pods | Call path, service endpoints |
| Spring Cloud Gateway rule không có hiệu lực | Gateway self-managed chưa onboard MSE | Ingress type/agent |
| MSE Gateway config đè routing | Rule chồng conflict với full-link | Gateway vs governance config |
| MSE Ingress không xuất hiện | Controller/permissions chưa cài | ACK add-on, region |
| Nacos service không discover | Namespace/group/network/RAM mismatch | Registration, registry health |
| Feign vào bản sai khi retry | LB có thể chọn instance khác | Retry policy, idempotency |
| WebClient mất gray context | Reactor/HTTP client chưa supported | MSE agent matrix, propagation |
| Go/PHP hop mất tag | Không có ASM/proxy/headers | Mesh policies |
| Canary config khác v1 nhưng cùng binary | Đang dùng Nacos gray config | Config vs traffic lane |
| SAE canary batch không hoạt động | App một instance hoặc rule chưa bật | SAE limits/MSE edition |
| SAE vẫn bị bill dù xóa rule | Governance agent còn bật | Billing/agent count |
| EDAS rollout dừng sau batch đầu | Chưa manual approve | EDAS release workflow |
| EDAS ingress traffic không theo rule | SLB trực tiếp app ingress | EDAS documented ingress limits |
| Gray RocketMQ gửi hai invoices | Baseline cũng consume gray | MSE message gray policy + dedupe |
| Canary group backlog | Offlined consumers không chuyển policy | Offsets, consumption matrix |
| SQL-92 filter không hoạt động | Client/broker version/feature không hỗ trợ | RocketMQ compatibility |
| Payment trả 2 lần sau rollback | Retry cross-version thiếu effect key | Ledger/provider reconciliation |
| DB enum v2 làm v1 crash | Schema không backward compatible | Expand–contract plan |
| Stable p99 xấu khi chỉ 5% gray | Shared DB/Redis/CPU bị tác động | RDS/Cache metrics |
| Cache deserialize lỗi | v2 ghi format không đọc được bởi v1 | Cache key/version |
| Canary routing đúng nhưng PII leak | Tag thay authorization/secret isolation | Tenant/role checks |
| Canary p99 tốt nhưng không có business effects | Chỉ đo delivery/HTTP 200 | Business state + audit |
| Fallback cao nhưng 5xx thấp | Circuit breaker đưa về base | Intent-vs-actual routing metrics |
| CPU tăng sau MSE onboarding | Agent overhead/telemetry/network | Compare same load, agent version |
| Bill tăng sau canary cleanup | Agents/gateway/gray pods còn chạy | Resource inventory, chargeback |
| Rollback không phục hồi được v1 | Schema/data migration destructive | Backup/PITR, forward-fix |

### 34.1. Quy trình điều tra theo thứ tự

~~~mermaid
flowchart TD
  S["Client request reached wrong version"] --> A{"Authenticated cohort correct?"}
  A -->|"No"| AUTH["Fix trusted header/cookie/hash"]
  A -->|"Yes"| B{"Gateway entry rule matches?"}
  B -->|"No"| GW["Check ingress/rule precedence"]
  B -->|"Yes"| C{"Gray instance registered & healthy?"}
  C -->|"No"| REG["Check Nacos/MSE tag/pod readiness"]
  C -->|"Yes"| D{"Supported client and agent propagation?"}
  D -->|"No"| INSTR["Fix client/agent/ASM path"]
  D -->|"Yes"| E{"Fallback/Retry policy selected base?"}
  E -->|"Yes"| FALL["Review compatibility/strict isolation"]
  E -->|"No"| F["Capture trace with actual node version"]
  AUTH --> TEST["Run positive + negative routing tests"]
  GW --> TEST
  REG --> TEST
  INSTR --> TEST
  FALL --> TEST
  F --> TEST
~~~

**Không xử lý bằng cách tăng ratio lên 100% để “xem có hết không”**. Cách đó có thể đưa toàn bộ customers vào version lỗi khi chưa biết nguyên nhân.

## 35. Ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “Deploy v2 vào 5% pods nghĩa 5% users đi v2.” | Phải có routing; pod ratio không tự là user cohort. |
| “Nacos metadata release=gray tự bật MSE lane.” | Nacos metadata khác MSE service tag. |
| “K8s Deployment label luôn áp lên pods.” | Cần label ở Pod template. |
| “Gắn service tag là đủ cho full-link.” | Cần MSE onboarding, lane/ingress và supported calls. |
| “Spring Gateway có header gray thì Feign sẽ tự hiểu.” | Propagation cần framework/agent hoặc custom implementation. |
| “MSE full-link không bao giờ fallback stable.” | Docs nêu fallback untagged nếu missing gray. |
| “Fallback stable luôn an toàn.” | Contract có thể không tương thích. |
| “Gray lane cô lập database.” | Shared RDS vẫn chịu mọi writes/locks. |
| “Canary 5% request là 5% user.” | Sticky cohort/ratio và traffic skew khác nhau. |
| “Content-based header cũng là authentication.” | Header spoofing cần gateway strip/verified identity. |
| “Chỉ cần Nacos namespace để tách tenant data.” | Cần IAM/app/native DB authorization. |
| “Agent tự instrument mọi HTTP client.” | Xem framework matrix; một số preview. |
| “Spring Boot đời mới chắc luôn tương thích agent.” | Không suy ra ngoài matrix/version test. |
| “MSE Gateway tag routing và full-link rule áp chồng tốt.” | Docs cảnh báo conflict. |
| “Nacos gray config là phát hành binary gray.” | Chỉ chọn nhóm nhận config. |
| “SAE canary bản chất là MSE end-to-end.” | App batch và lane là hai lớp khác. |
| “EDAS canary tự promote nếu không lỗi.” | Docs yêu cầu manual approval. |
| “Canary không ảnh hưởng stable vì chỉ 1% traffic.” | Shared DB/cache/MQ có thể ảnh hưởng 100%. |
| “Rollback image xong DB trở về trạng thái cũ.” | Schema/data writes không tự undo. |
| “Circuit breaker đưa gray traffic về base nghĩa gray tốt.” | Có thể che lỗi và làm sai kết quả. |
| “MSE RocketMQ gray messages chỉ gray consumers đọc.” | Default có thể cả base và gray; phải cấu hình. |
| “Có message ID thì không double effect.” | Business idempotency cần unique ledger/provider token. |
| “Tắt canary consumer có thể bỏ nhóm ngay.” | Offset/backlog/re-drive plan cần kiểm soát. |
| “Kubernetes Service DNS luôn tôn trọng MSE tag.” | Có thể bypass instrumentation. |
| “Gray no 5xx trong 1 phút đủ promote.” | Thiếu sample, business metrics và p99. |
| “MSE agent phí dừng khi xóa canary rule.” | Billing theo agents còn chạy. |
| “Full-link lane đảm bảo mọi ngôn ngữ.” | Polyglot cần MSE/ASM support và test. |
| “Version header có thể do khách tự nhập.” | Không thay auth; trusted gateway chỉ định. |
| “Khi p99 xấu, tăng worker count là đủ.” | Phải kiểm tra DB locks, retries, downstream quotas. |
| “Rollback không cần kiểm tra MQ.” | Async events cũ có thể còn in-flight. |

## 36. Câu hỏi tự đánh giá

1. Gray release khác rolling update, blue–green và A/B thế nào?
2. Vì sao 5% pods không đồng nghĩa 5% users?
3. Nacos metadata, Nacos Config gray và MSE service tag khác nhau ở đâu?
4. Khi dùng Spring Cloud LoadBalancer mặc định, metadata tự định tuyến được không?
5. Full-link canary lane và tag routing của một service khác nhau thế nào?
6. MSE lane group và base environment gồm những gì?
7. Vì sao MSE untagged instance thường là base?
8. Nếu một service thiếu gray node, fallback theo docs thế nào?
9. Khi nào fallback base là rủi ro không chấp nhận được?
10. Tại sao ratio-based có thể làm cùng user đi nhiều lanes?
11. Cách tạo stable cohort bằng hash verified userId?
12. Vì sao header `X-Gray=true` không phải authorization?
13. Vì sao không bật chồng gateway tag rule và MSE full-link rule?
14. `alicloud.service.tag` phải đặt ở đâu trên ACK Deployment?
15. MSE agent có cần tương thích Spring Boot/Cloud/Gateway không?
16. Vì sao Java agent hỗ trợ JDK21 không đồng nghĩa mọi Boot version chạy?
17. Khi nào cần MSE Ingress thay self-managed Java Gateway?
18. SAE canary batch có trần bao nhiêu theo docs 2026?
19. EDAS promote sau canary có tự động không?
20. Các lưu ý ingress/SLB trong EDAS là gì?
21. Khi nào cần ASM cho Go/PHP trong full-link?
22. Vì sao Feign và WebClient có thể mất route context khác nhau?
23. Một request A-gray→B-base→C-gray có thể xảy ra không?
24. Shared RDS phá isolation phiên bản như thế nào?
25. Vì sao schema migration cần expand–migrate–contract?
26. Cache keys và serializers nên version như thế nào?
27. Sticky cohort khác sticky pod?
28. MSE RocketMQ message canary mặc định được baseline consume không?
29. Cần thực hiện gì để chỉ gray consumers xử lý gray messages?
30. Vì sao `group1_gray` phải được tạo trước trong một số RocketMQ setups?
31. Vì sao MSE Agent không hỗ trợ transactional message gray theo docs?
32. Khi tắt gray consumer, offset/backlog có nguy cơ gì?
33. Tại sao unique payment/invoice effect key quan trọng dù routing đúng?
34. Những metrics nào chứng minh actual provider version của mỗi hop?
35. Tại sao chỉ xem HTTP 200 không đủ xác nhận business outcome?
36. Cần so stable/gray p95/p99, error, fallback và DB locks như thế nào?
37. Một canary ở 1% requests cần mẫu quan sát bao lâu?
38. Khi rollout từ 5→25%, gate tối thiểu gồm những gì?
39. Khi rollback lane, dữ liệu nào không tự undo?
40. Chi phí MSE Governance tính trên đơn vị gì?
41. Nếu có 15 agents Professional chạy 24 giờ ở giá mẫu, phần agent cost?
42. Vì sao xóa SAE canary rule không dừng phí agent?
43. Những điều kiện No-Go thuộc security và financial invariants?
44. Một cluster chỉ có Pod label đúng nhưng vẫn route sai, điều tra theo lớp nào?
45. Làm sao test route A→B→C cả khi B không có canary?
46. Vì sao một custom RPC bypass Nacos/LoadBalancer có thể leak traffic?
47. Canary “không có QPS và không có lỗi” có phải thành công không?
48. Khi nào nên dùng strict isolation/fail closed thay fallback?
49. Nếu gray outage làm shared RDS tăng deadlocks, phải rollback theo bước nào?
50. Nêu đầy đủ evidence package trước khi promote v2 lên stable.

## 37. Tài liệu Alibaba Cloud chính thức

Các nguồn dưới đây được đối chiếu tới **29/11/2026**. Tính năng có thể khác theo **region, MSE edition, agent/controller version, framework support, SAE/EDAS deployment type**, nên phải xác minh trước khi kích hoạt production. Đây là nguồn để làm bài học và review kiến trúc, không phải giấy phép chạy thao tác thay đổi.

1. [MSE — Configure tag-based routing](https://www.alibabacloud.com/help/en/mse/user-guide/configure-tag-based-routing): tags, traffic distributions, HTTP path/header/cookie/param/body rules, 27/08/2026.
2. [MSE — End-to-end canary with MSE Cloud-native Gateway](https://www.alibabacloud.com/help/en/mse/user-guide/implement-an-end-to-end-canary-release-by-using-mse-cloud-native-gateways): lanes, tag labels, by-content/by-ratio, fallback, gateway 2.0.6+, 17/07/2026.
3. [MSE — End-to-end canary with self-managed Spring Cloud Gateway/Zuul](https://www.alibabacloud.com/help/en/mse/user-guide/implement-an-end-to-end-canary-release-by-using-self-managed-spring-cloud-or-zuul-gateways): Java ingress, propagation, agent limits, 20/06/2026.
4. [MSE — End-to-end canary via MSE Ingress](https://www.alibabacloud.com/help/en/mse/user-guide/configure-an-end-to-end-canary-release-based-on-mse-ingress-gateways): ACK ingress + Professional, controller/labels, 17/07/2026.
5. [MSE — Supported Java frameworks and JDK versions](https://www.alibabacloud.com/help/en/mse/product-overview/frameworks-supported-by-microservices-governance): Boot/Cloud/Feign/Gateway/HTTP clients/JDK/agent matrix, 11/03/2026.
6. [MSE — Traffic governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/): traffic protection, graceful start/shutdown, tag routing và message gray, 18/06/2026.
7. [MSE — Traffic protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/): rate limiting/circuit breaking/system load guardrails, 16/06/2026.
8. [MSE — Application governance](https://www.alibabacloud.com/help/en/mse/user-guide/application-governance/): QPS, interfaces, nodes và metrics, 18/06/2026.
9. [MSE — Nacos configuration canary](https://www.alibabacloud.com/help/en/mse/user-guide/configure-canary-release): gray config khác traffic routing, 20/06/2026.
10. [MSE — Configure message canary release](https://www.alibabacloud.com/help/en/mse/user-guide/configure-a-canary-release-for-messaging-for-traffic-protection): RocketMQ producer/consumer, baseline defaults/gray groups, 10/03/2026.
11. [MSE — End-to-end canary with RocketMQ](https://www.alibabacloud.com/help/en/mse/use-cases/implement-an-end-to-end-canary-release-based-on-message-queue-for-apache-rocketmq): async gray, SQL-92, restart, consumer group settings, 21/08/2026.
12. [MSE — Polyglot full-link canary with ASM](https://www.alibabacloud.com/help/en/mse/implementation-of-multi-language-full-link-gray-scale-based-on-mse-and): Java/Go/PHP, ASM proxy và MSE Enterprise, 27/08/2026.
13. [MSE — CI/CD end-to-end canary with Jenkins](https://www.alibabacloud.com/help/en/mse/use-cases/implement-an-end-to-end-canary-release-by-using-ci-or-cd-pipelines-in-jenkins): lane automation và release gates.
14. [MSE — Gateway service versions](https://www.alibabacloud.com/help/en/mse/user-guide/manage-service-versions-1): gateway-tag version registration/management, khác full-link lane.
15. [MSE — Governance billing](https://www.alibabacloud.com/help/en/mse/product-overview/billing-overview): per-agent/hour Professional/Enterprise, 02/03/2026.
16. [MSE — Feature release history](https://www.alibabacloud.com/help/en/mse/product-overview/historical-feature-release-record): agent/pilot, governance enhancements, 2026.
17. [SAE — Canary release for an application](https://www.alibabacloud.com/help/en/sae/perform-a-canary-release-for-an-application): max canary batch 50% và lifecycle, 17/07/2026.
18. [SAE — Manage canary release rules](https://www.alibabacloud.com/help/en/sae/manage-canary-release-rules): Microservice Traffic vs ALB ingress, edition/billing, 17/07/2026.
19. [SAE — Full-link gray with MSE Gateway](https://www.alibabacloud.com/help/en/sae/full-link-gray-scale-based-on-mse-cloud-native-gateway): SAE Nacos/governance apps và lane group, 20/06/2026.
20. [SAE — Full-link gray with Java service gateway](https://www.alibabacloud.com/help/en/sae/implementation-of-full-link-gray-based-on-java-service-gateway): tagged g1/g2 và fallback, 20/06/2026.
21. [SAE — Full-link gray via cloud-native API Gateway](https://www.alibabacloud.com/help/en/sae/implement-an-end-to-end-canary-release-based-on-cloud-native-api-gateway): new gateway integration và caveats, 20/06/2026.
22. [EDAS — Spring Cloud canary in Kubernetes](https://www.alibabacloud.com/help/en/edas/user-guide/use-the-edas-console-to-implement-canary-releases-of-applications-in-kubernetes-clusters): content/ratio/lane, manual promote và ingress limitations, 10/03/2026.
23. [EDAS — Nacos service registration and discovery](https://www.alibabacloud.com/help/en/edas/developer-reference/implement-service-registration-and-discovery): Spring Cloud Alibaba metadata/namespace/group/cluster properties.
24. [EDAS — Manage Kubernetes clusters](https://www.alibabacloud.com/help/en/edas/user-guide/use-the-edas-console-to-manage-kubernetes-clusters): EDAS canary/rollback/observability architecture.

**Kết luận:** **gray release không chỉ là chạy v1 và v2 đồng thời**. Muốn định tuyến phiên bản microservice đáng tin cậy trên Alibaba Cloud, cần kiểm soát **cohort tại ingress** bằng identity đáng tin, gắn **MSE service tags** và dùng đúng **full-link lane**/framework agent khi chain A→B→C có nhiều hops, định nghĩa **fallback/strict-isolation**, bảo vệ **RDS/cache/RocketMQ** khỏi thay đổi không tương thích và side effects lặp, rồi quan sát **actual provider version, p99, business invariants và chi phí**. Chỉ promote khi có **release gates, negative tests, rollback/forward-fix, audit và Go/No-Go evidence**; một rule route thành công không đồng nghĩa toàn nghiệp vụ an toàn.

