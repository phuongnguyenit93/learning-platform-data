# Microservice mất đăng ký, cấu hình lỗi hoặc circuit breaker mở

> **Chương:** Khắc phục sự cố  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Phạm vi:** Ứng dụng Spring Boot/Spring Cloud Alibaba trên ECS và ACK, dùng Alibaba Cloud Microservices Engine (MSE) Nacos làm registry/configuration center, có thể dùng MSE Microservices Governance, Sentinel hoặc Resilience4j. Bài học kết hợp VPC/RAM, RDS, Tair, mạng, giám sát và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **provider không đăng ký**, **instance unhealthy/offline**, **consumer không thấy provider**, **cấu hình phát hành sai/không áp dụng** và **circuit breaker Open**.
2. Vẽ đường `order-service → discovery/load balancer → inventory-service`, cùng các chặng ACK, MSE Nacos, RDS, network, gateway và tracing.
3. Điều tra log `No instances available`, `Client not connected,current status:STARTING`, `UnknownHostException`, `403`, `503`, `CallNotPermittedException` và `PUSH-FAIL Timeout`.
4. Kiểm tra endpoint Nacos, VPC, cổng **8848/9848**, namespace **ID**, group, service name, ephemeral/persistent, health/heartbeat và client/engine compatibility.
5. Kiểm chứng cấu hình **Data ID + Group + Namespace**, revision, listener, property precedence, mã hóa KMS và runtime refresh.
6. Giải thích trạng thái circuit **Closed → Open → Half-open**, threshold, minimum calls, slow/error ratio, cooldown và fallback.
7. Dùng MSE Console, ARMS, SLS, CloudMonitor, ACK/kubectl và các lệnh kiểm tra read-only để tìm lỗi gốc mà không lộ secrets.
8. Khôi phục an toàn và xác minh nghiệp vụ sau xử lý, không tắt bảo mật, tắt breaker hoặc restart hàng loạt theo phản xạ.
9. Thực hiện diễn tập lab với ba nhóm lỗi độc lập và ghi evidence/runbook/biện pháp phòng ngừa.

**Tình huống xuyên suốt:** Một cửa hàng trực tuyến có `api-gateway`, `order-service`, `inventory-service` và `payment-adapter`. Hai service Java trên ACK đăng ký vào MSE Nacos; một worker trên ECS dùng Nacos config. Sau khi deploy image và chỉnh một Data ID, khách hàng báo checkout 503. Operator thấy một thời điểm **không có inventory instance**, một thời điểm **provider đã Healthy nhưng vẫn lỗi**, và cuối cùng **circuit breaker Open** dù dependency có vẻ đã phục hồi. Mục tiêu là xác định thứ tự nhân quả và mức ảnh hưởng, không chỉ làm thông báo lỗi biến mất.

## 2. Ba loại lỗi dễ bị gộp nhầm

| Mặt phẳng | Chức năng | Triệu chứng đặc trưng | Cần hỏi |
| --- | --- | --- | --- |
| **Registry / discovery** | Provider đăng ký instance, consumer tìm và chọn IP/port | No instances available, service offline, stale address | Đúng MSE instance/namespace/group/name, provider Healthy và reachable chưa? |
| **Configuration center** | Client lấy Data ID/Group/Namespace và áp dụng tham số | Config missing, 403, bind fail, secret decrypt, giá trị cũ | Published → delivered → applied → effective ở bước nào bị lỗi? |
| **Circuit breaking / governance** | Chặn call tới downstream có nhiều lỗi hoặc chậm | Fail-fast, fallback, `CallNotPermittedException`, block event | Rule/state nào mở, lỗi downstream nào làm nó mở? |

**Một sự cố có thể đi qua cả ba:**

~~~text
Data ID bị sửa sai địa chỉ database
 → inventory-service startup fail hoặc query lỗi
 → đăng ký không hoàn tất / healthy bị mất
 → order-service không có usable provider hoặc timeout
 → failure-rate tăng
 → circuit breaker mở và chặn thêm call
~~~

Đưa breaker về Closed khi lỗi database vẫn tồn tại có thể chỉ làm **tăng traffic lỗi** và kích hoạt lại Open. Tạo provider thủ công vào Nacos khi process đã crash chỉ làm consumer gọi tới địa chỉ chết. **Xử lý nguyên nhân đầu tiên có bằng chứng**, sau đó kiểm tra các trạng thái kéo theo.

## 3. Mô hình đường gọi microservice trên Alibaba Cloud

~~~mermaid
flowchart LR
    C["Client"] --> GW["ALB / MSE Gateway"]
    GW --> O["order-service trên ACK"]
    O --> DISC["Nacos discovery client"]
    DISC <--> N["MSE Nacos registry"]
    O --> CB["MSE Governance / Resilience4j"]
    CB --> I["inventory-service trên ACK/ECS"]
    I --> DB["RDS / Tair"]
    O --> CONF["Nacos config client"]
    CONF <--> N
    O --> OBS["ARMS / SLS / CloudMonitor"]
    I --> OBS
~~~

Đường một request:

~~~text
Client → Gateway → order-service
  → service discovery lấy danh sách provider
  → chọn instance theo group/cluster/routing
  → circuit breaker có cho gọi không?
  → TCP/TLS/HTTP đến instance
  → inventory-service truy cập database
  → response, timeout, exception hoặc fallback
~~~

Nếu circuit đã **Open**, request có thể bị chặn ngay trong consumer và **không có inbound span ở inventory-service**. Nếu consumer thấy `No instances available`, có thể chưa có call TCP nào đến inventory; đó không phải chứng cứ inventory tự trả HTTP 503.

### 3.1. ACK có registry riêng không?

ACK dùng **Kubernetes Service/EndpointSlice/CoreDNS**; Nacos là cơ chế service discovery khác. Một Pod có thể Ready và có trong EndpointSlice nhưng **không đăng ký vào Nacos**, hoặc ngược lại một IP vẫn nằm trong Nacos dù Pod đã bị xóa.

| Đường gọi | Nguồn khám phá | Kiểm tra |
| --- | --- | --- |
| `http://inventory-service.shop.svc.cluster.local` | Kubernetes DNS / Service | CoreDNS, Service selector, EndpointSlice |
| Gọi tên logic qua Spring Cloud LoadBalancer + Nacos | MSE registry và Nacos consumer | Nacos service/group/namespace/instance |
| Gọi qua MSE Cloud-native Gateway | Gateway registry/routing & policies | Gateway discovery/rules/upstream logs |
| HTTP trực tiếp IP:port | Không có discovery hoặc cache ứng dụng | Endpoint/process/firewall/network |

**Trước tiên phải xác định hệ thống thực sự đang dùng đường nào.** Không sửa Kubernetes EndpointSlice nếu call được route qua Nacos mà không liên hệ; cũng không xóa Nacos service nếu ứng dụng thuần Kubernetes DNS.

## 4. Triage: xác minh triệu chứng ở lớp đúng

| Triệu chứng | Nghi phạm trước tiên | Phép kiểm mở đầu |
| --- | --- | --- |
| `No instances available for inventory-service` | Sai name/group/namespace, provider không healthy | MSE Services → Providers + config consumer |
| `Client not connected,current status:STARTING` | Nacos 2.x gRPC, DNS, VPC, edition/client | Client logs, 8848 và 9848 |
| `Connection refused /127.0.0.1:9848` | Endpoint bị đặt localhost hoặc override | Resolved MSE server address |
| `UnknownHostException` | Pod/CoreDNS/VPC Private Zone | DNS lookup từ chính Pod |
| `403` khi truy cập Nacos | Credential/RAM/authorization | Nacos client config log, IAM scope |
| `publishConfig returns false` | Whitelist, 403, timeout, format, plugin | MSE config log và console |
| Config được publish nhưng app vẫn sai | Data ID/group, refresh, bind, override | Listener/push tracking, effective config |
| Provider Pod crashloop | Startup exception, config, DB/KMS | ACK events và app startup logs |
| Nacos provider Unhealthy dù API 200 | Ephemeral/persistent health model, heartbeat | Instance metadata, client flag |
| Gateway 503 | Không có backend, rule chặn, gateway failure | Gateway access/upstream logs |
| `CallNotPermittedException` | Resilience4j breaker Open | State, block metrics và pre-Open errors |
| MSE `Governance:CircleBreakerTrafficBlock` | MSE governance circuit rule | Event center và rule |
| `PUSH-FAIL Timeout` | Client push channel/network | Client-side gRPC/connection timeline |

Đừng kết luận “MSE outage” chỉ vì nhiều client trả 503. Lỗi DB, misconfigured namespace, application thread pool hoặc breaker đều có thể tạo cùng HTTP status.

### 4.1. Evidence ngay khi nhận incident

Ghi một record có: **UTC timestamp**, service caller/callee, environment/region, ACK namespace/VPC, request/trace ID, HTTP status, exception, release image digest, config revision, rule revision, các Pod bị ảnh hưởng và thời điểm thay đổi gần nhất.

Phân biệt rõ:

- **Quan sát:** “Nacos Provider list có 0 Healthy instances lúc 10:05”.
- **Giả thuyết:** “Provider không kết nối được Nacos vì lỗi 9848”.
- **Bằng chứng xác nhận:** log STARTING + TCP 9848 timeout **từ chính Pod** + endpoint đúng.
- **Mitigation:** PR/role change có owner, kiểm tra lại sau đó.

Không đưa AccessKey, KMS secret, DB password, customer PII, Authorization header hoặc raw request body vào ticket/log chia sẻ rộng.

## 5. Nacos service identity: instance, namespace, group, service

Một provider đăng ký Nacos thường có:

| Trường | Ví dụ minh họa | Vì sao quan trọng? |
| --- | --- | --- |
| MSE instance/endpoint | `<MSE_PRIVATE_HOST>:8848` | Nhầm MSE instance prod/dev là registry khác hoàn toàn |
| Nacos namespace | `<NACOS_NAMESPACE_ID>` | Spring Cloud Alibaba thường yêu cầu **ID**, không phải display name |
| Service group | `SHOP_GROUP` | Provider và consumer phải dùng group tương thích |
| Service name | `inventory-service` | Khớp tên logic consumer đang tìm |
| Cluster | `zone-a` | Có thể ảnh hưởng routing/zone affinity |
| Provider IP:port | `10.30.2.15:8080` | Consumer phải có mạng tới địa chỉ/port này |
| Healthy/Enabled | `true/false` | Có record không đồng nghĩa eligible để nhận traffic |
| Ephemeral | `true` mặc định | Điều khiển health model |
| Client version | Spring Cloud Alibaba/Nacos Client | Cần tương thích engine/edition |

**Kubernetes namespace `shop-prod` không tự bằng Nacos namespace ID.** Có thể đặt naming convention nhất quán nhưng phải cấu hình rõ.

### 5.1. Xác minh trong MSE Console

Đường tham khảo: **MSE → Microservices Registry → Instances → chọn đúng instance/region → Service Management → Services → service → Providers**.

1. Chọn đúng region, instance ID và **namespace ID**.
2. Kiểm tra `inventory-service`, group và danh sách provider IP/port.
3. Kiểm tra Healthy, Enabled/Online, metadata, cluster.
4. Đối chiếu số provider với số Pod Ready/ECS process; khác nhau không nhất thiết là lỗi nếu deployment dùng routing có chủ ý.
5. Nếu có provider nhưng consumer không cập nhật, dùng **Push Tracking** và client connection logs.
6. Kiểm tra MSE instance health/TPS/connection count, không chỉ một service list snapshot.

Theo tài liệu **MSE Nacos Service Management**, Push Tracking hỗ trợ theo dõi thông báo registry/config để tìm đoạn “server có dữ liệu mới nhưng client chưa thấy”.

### 5.2. Config Spring Cloud Alibaba discovery (minh họa)

~~~yaml
spring:
  application:
    name: inventory-service
  cloud:
    nacos:
      discovery:
        server-addr: "<MSE_PRIVATE_HOST>:8848"
        namespace: "<NACOS_NAMESPACE_ID>"
        group: SHOP_GROUP
        ephemeral: true
server:
  port: 8080
~~~

Đây là **mẫu property của Spring Cloud Alibaba**; cần dùng BOM tương thích Spring Boot/Cloud/Nacos Client và cơ chế auth thực tế. Không copy secret vào file cấu hình. Provider có thể register bằng port, service name hoặc IP khác nếu có override trong deployment; kiểm tra **giá trị runtime**.

## 6. Provider biến mất: cây nguyên nhân

~~~mermaid
flowchart TD
    S["Provider không có trong đúng Nacos service"] --> A{"Ứng dụng có đang chạy và Ready?"}
    A -->|"Không"| CRASH["Startup failure: config/DB/Secret/Probe"]
    A -->|"Có"| B{"Nacos client có Connected/registered?"}
    B -->|"Không"| NET["Endpoint/8848/9848/VPC/Auth/SDK"]
    B -->|"Có"| C{"Console đúng namespace/group/name?"}
    C -->|"Không"| ID["Sai registry identity hoặc xem nhầm môi trường"]
    C -->|"Có"| D{"Healthy/Enabled?"}
    D -->|"Không"| HB["Heartbeat/ephemeral/persistent"]
    D -->|"Có"| E["Consumer view, push tracking, gateway hoặc breaker"]
~~~

**Những nguyên nhân thực thường gặp:**

- Application crash khi bind properties, khởi tạo pool RDS/Tair, giải mã KMS hoặc load certificate.
- Nacos discovery dependency bị loại khỏi build, cờ `register-enabled`/auto-registration bị đổi.
- Provider gửi tới MSE instance dev khi operator kiểm tra prod.
- Sai `spring.application.name`, Nacos group, Namespace ID.
- App đăng ký Pod IP/port không reachable hoặc service port không khớp.
- Client 2.x mất gRPC channel/không tương thích server/edition.
- Memory pressure, CPU saturation, long GC, network jitter khiến heartbeat/reconnect bất thường.
- Nacos instance bị giới hạn TPS hoặc concurrent connections.
- Rolling update/scale-down và startup/shutdown không đồng bộ readiness với registration.

**Lệnh sửa không phải điểm bắt đầu.** Trước khi restart, lấy first exception trong startup log và so lịch sử config/deploy.

## 7. MSE Nacos connectivity: cổng 8848, 9848 và VPC

Nacos 2.x thường dùng **8848** làm server address chính và **9848** cho gRPC connection. Tài liệu MSE kết nối/upgrade nêu các lỗi sau update khi 8848 thông nhưng 9848 không đến được. Tùy engine/edition/proxy, client version cần đúng ma trận hỗ trợ.

### 7.1. Lệnh chỉ kiểm tra (tại Pod/ECS bị lỗi)

~~~bash
# Thay <MSE_PRIVATE_HOST> bằng endpoint thực, đã được phép kiểm tra.
getent hosts <MSE_PRIVATE_HOST>
nc -vz -w 5 <MSE_PRIVATE_HOST> 8848
nc -vz -w 5 <MSE_PRIVATE_HOST> 9848

# Chỉ xem route/DNS; lọc IP riêng khi chia sẻ kết quả.
ip route
cat /etc/resolv.conf
~~~

Nếu image không có `getent` hoặc `nc`, dùng debug Pod/host test có quyền; **đừng cài tool trực tiếp vào Pod production** chỉ để xem. Ping có thể bị chặn ICMP; ping fail không chứng minh TCP Nacos fail.

### 7.2. Bảng kết quả

| Quan sát | Cách hiểu | Việc tiếp theo |
| --- | --- | --- |
| DNS không resolve endpoint | CoreDNS/Private Zone/hostname sai | Test DNS từ Pod và VPC |
| 8848/9848 đều timeout | Network, SG/NACL/whitelist, VPC route | Xác minh MSE endpoint/private path |
| 8848 OK, 9848 timeout | gRPC path chặn, client version | Kiểm tra ACL/NAT/version |
| `127.0.0.1:9848` trong exception | Client dùng địa chỉ sai | Kiểm tra config và overrides |
| Chỉ một Pod lỗi | Node, network policy, sidecar, resource | So Pod khác cùng deployment |
| Sau Nacos 2.x upgrade mới lỗi | SDK/edition/gRPC | So MSE engine version và BOM |
| `PUSH-FAIL Timeout` | Push channel tới client có vấn đề | Client logs/network/timeouts |
| TPS/long links vượt quota | Capacity overload | MSE Monitoring Center; sizing theo bằng chứng |

**Không thay `server-addr` từ 8848 sang 9848** theo phản xạ: Nacos client tự tính cổng gRPC theo protocol. Chỉ cấu hình lại khi tài liệu đúng client/version yêu cầu.

### 7.3. Những lỗi riêng của topology

- **Docker bridge CIDR trùng VPC subnet:** đường đi tới MSE có thể bị route sai, nhất là 9848.
- **Nacos public endpoint:** có thể cần public bandwidth và allowlist client IP, phụ thuộc edition; không mở whitelist `0.0.0.0/0`.
- **Private MSE endpoint:** kiểm tra đúng VPC/vSwitch/scope và kết nối hybrid được hỗ trợ.
- **ACK CoreDNS/NodeLocal DNSCache:** DNS response của Pod khác laptop; kiểm tra CoreDNS logs/health nếu ảnh hưởng rộng.
- **ECI/virtual nodes:** resource contention có thể làm kết nối gRPC bất ổn, cần xem môi trường thực.
- **Basic/Developer/Professional:** khả năng Nacos client và SLA có khác biệt; đối chiếu tài liệu phiên bản hiện tại.

Không nâng MSE instance size chỉ vì một Pod không resolve DNS hoặc VPC subnet overlap.

## 8. Ephemeral versus persistent: health check đặc thù MSE

| Kiểu | Flag | Ai kiểm tra sức khỏe? | Hệ quả trên MSE |
| --- | --- | --- | --- |
| **Ephemeral** | `ephemeral=true`, mặc định | Client → server heartbeat | Phù hợp managed Nacos |
| **Persistent** | `ephemeral=false` | Server → provider probe HTTP/TCP | Có thể bị báo unhealthy liên tục |

Theo tài liệu MSE ngày 11/03/2026, Nacos managed chạy ở môi trường mạng cô lập và **không thể chủ động probe tới app instance theo mô hình persistent**. Vì vậy instance đăng ký `ephemeral=false` có thể **unhealthy dù process/endpoint chạy tốt**.

**Trình tự xử lý:**

1. Xem metadata provider trong Nacos, kiểm tra `ephemeral`.
2. Test business health từ client/service cùng đường mạng, kiểm tra Pod/ECS có Ready.
3. Xem config discovery đang override `ephemeral=false` ở đâu.
4. Nếu không có lý do đặc biệt, đề xuất đổi về **true** theo tài liệu MSE, thử tại staging.
5. Rolling deploy có điều phối và giám sát heartbeat, registry count, 503, request thành công.

**Không sửa Security Group rộng ra Internet để MSE server probe**, cũng không xóa service registration thủ công khi chưa hiểu cơ chế.

## 9. Stale provider và graceful shutdown

Trường hợp khác: **provider đã tắt nhưng MSE vẫn hiện IP cũ**. Tài liệu MSE chỉ ra tiến trình còn sống, process trùng vẫn heartbeat hoặc consumer cache chưa nhận thay đổi.

### 9.1. Kiểm tra

- MSE provider IP/port và timestamp.
- ACK `get pods -o wide`, Pod UID, Pod terminating, rollout history.
- ECS process/port listener, sidecar hoặc process thứ hai.
- Nacos heartbeat/connection và Push Tracking.
- Consumer routing logs: nó gọi instance đã ngừng hay đang lỗi trong app?
- Cơ chế shutdown hook, readiness và termination grace period.

~~~mermaid
sequenceDiagram
    participant K as ACK
    participant P as Provider
    participant N as MSE Nacos
    participant C as Consumer
    K->>P: Start Pod
    P->>P: Load critical config and dependencies
    P->>N: Register when supported by lifecycle
    N-->>C: Push provider list
    C->>P: Business call
    K->>P: Begin termination
    P->>P: Stop new work and drain
    P->>N: Deregister / unhealthy (SDK dependent)
    N-->>C: Push updated list
    P-->>K: Complete in-flight and exit
~~~

Sơ đồ mô tả **mục tiêu vận hành**; không phải mọi SDK tự đăng ký chỉ sau khi `readiness` pass. MSE Governance có chức năng graceful start/shutdown trong các môi trường hỗ trợ. Thời gian drain phải đo theo request duration, propagation delay và `terminationGracePeriodSeconds`, không hardcode `sleep 30` cho mọi hệ thống.

**Chuyển một instance Offline** trong MSE console là hành động ghi/chặn traffic; phải có incident/change owner. Đừng offline toàn bộ provider chỉ để xóa IP cũ.

## 10. Kubernetes readiness và Nacos health không đồng nhất

### 10.1. Lệnh ACK read-only

~~~bash
# Dùng namespace/label đã được ủy quyền.
kubectl -n shop-dev get deploy inventory-service
kubectl -n shop-dev get pods -l app=inventory-service -o wide
kubectl -n shop-dev get svc inventory-service
kubectl -n shop-dev get endpointslices -l kubernetes.io/service-name=inventory-service
kubectl -n shop-dev get events --sort-by=.lastTimestamp
kubectl -n shop-dev describe pod <inventory-pod>
~~~

Nếu Service được chọn bằng selector khác, EndpointSlice có thể trống dù Pod đang Running. Nếu consumer dùng Nacos, Kubernetes Service vẫn có thể không liên quan đến lời gọi đó.

| ACK | MSE Nacos | Chẩn đoán tiếp |
| --- | --- | --- |
| Pod CrashLoopBackOff | Không có provider | Sửa startup/config/app trước |
| Pod Ready | Không có provider | Discovery dependency, endpoint, RAM, name/group |
| Pod Ready | Có Healthy | Consumer visibility, TCP/provider logic/breaker |
| Pod Terminating | IP vẫn Healthy | Graceful deregistration, heartbeat/process trùng |
| Service không có endpoints | Nacos có provider | Đường Kubernetes DNS/Service bị lỗi độc lập |
| Chỉ một Pod đăng ký | Deployment có nhiều Pod | So client logs và Pod env/network |

### 10.2. Tránh restart storm do health probe

- **Startup probe:** tránh liveness kill khi boot chậm.
- **Readiness probe:** kiểm tra đủ điều kiện nhận traffic, có thể liên quan dependency thiết yếu.
- **Liveness probe:** phát hiện process bị kẹt cần restart, không nên phụ thuộc mọi API ngoài.

Nếu đưa `Nacos connection OK` vào liveness của toàn bộ service, một outage Nacos ngắn có thể khiến **cả cụm Pod restart cùng lúc**, làm độ sẵn sàng giảm sâu hơn. Dùng graceful degradation và readiness phù hợp với SLA thay vì liveness quá gắt.

## 11. Nacos configuration: khóa định danh và thứ tự nạp

Một configuration item Nacos được định danh theo:

~~~text
MSE instance
  └─ Namespace ID
       └─ Group
            └─ Data ID
                 └─ Content + format + revision
~~~

**Thường sai ở đâu?** Provider tìm `inventory-service.yaml`/`SHOP_GROUP` trong namespace staging nhưng operator publish file tên `inventory.yaml`/`DEFAULT_GROUP` ở namespace dev. “Console có config” không có nghĩa ứng dụng đọc đúng.

| Thành phần | Kiểm tra |
| --- | --- |
| MSE instance | App trỏ đúng cluster/region/endpoint? |
| Namespace ID | ID, không phải tên hiển thị? |
| Group | Match giữa config item và config import? |
| Data ID | Đúng tên, đuôi YAML/properties, case, profile? |
| Format/content | YAML parse hợp lệ, key/type đúng? |
| Listener | Client đã subscribe và nhận event? |
| Revision | App đang dùng bản trước hay bản vừa phát hành? |
| Encryption | KMS/extension/role hợp lệ? |
| Runtime refresh | Bean có thực sự cập nhật không? |
| Override | Env/JVM args/ConfigMap có ưu tiên cao hơn? |

### 11.1. Spring Config Data API minh họa

~~~yaml
# Chỉ minh họa cho Spring Boot 2.4+/Spring Cloud Alibaba
# có hỗ trợ Nacos Config Data; cần xác minh BOM.
spring:
  application:
    name: inventory-service
  cloud:
    nacos:
      discovery:
        server-addr: "<MSE_PRIVATE_HOST>:8848"
        namespace: "<NACOS_NAMESPACE_ID>"
        group: SHOP_GROUP
      config:
        server-addr: "<MSE_PRIVATE_HOST>:8848"
        namespace: "<NACOS_NAMESPACE_ID>"
  config:
    import: "nacos:inventory-service.yaml?group=SHOP_GROUP&refreshEnabled=true"
~~~

Một số release cũ dùng **bootstrap configuration** thay Config Data API. Không trộn cú pháp và dependency mà chưa kiểm tra phiên bản. Nếu config cần thiết để app hoạt động đúng, không thêm `optional:` chỉ để bootstrap xanh nhưng dùng giá trị mặc định nguy hiểm.

### 11.2. Publish, receive, apply, effective

~~~mermaid
flowchart LR
    A["Nacos: published revision"] --> B["Listener/push delivered"]
    B --> C["Client received configuration"]
    C --> D["Spring bind/refresh"]
    D --> E["Business call uses new effective value"]
    A --> H["History"]
    B --> P["Push tracking"]
    C --> L["Client logs"]
    E --> M["Behavior + metrics"]
~~~

Một config publish PASS vẫn có thể:

- Không tới đúng consumer namespace/listener.
- Có YAML syntax/type mismatch.
- Bị env var/JVM property override.
- Nằm trong bean chỉ đọc lúc startup, không tự refresh.
- Cần recreate datasource/connection pool thay vì cập nhật một string.
- Đổi DB endpoint làm dữ liệu ghi vào môi trường nhầm: cần đối soát, không chỉ rollback URL.

MSE hỗ trợ **version history, compare, listener queries, canary/phased release** theo tính năng hiện hành. Khi debug, lưu **config revision ID** và **effective behavior**, không dựa vào “đã bấm Publish”.

## 12. Phân tích client config errors

Tài liệu MSE mô tả Nacos client log thường nằm dưới:

~~~text
<USER_HOME>/logs/nacos/config.log
~~~

`<USER_HOME>` là home của user chạy JVM. Với một số phiên bản Spring Cloud, log Nacos có thể được routing vào application logs.

| Log/error | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| `403` | Authentication/authorization không hợp lệ | RAM role/policy/token, resource scope |
| `connected timeout` hoặc `read time out` | Không đạt endpoint trong thời hạn | MSE network/VPC/whitelist/availability |
| `UnknownHostException` | DNS/CoreDNS resolver | DNS từ Pod/ECS |
| `publishConfig false` | Có thể whitelist, VPC, KMS plugin, format | So config log và MSE console |
| `config not found` | Sai Data ID/Group/Namespace | Verify exact key |
| `IllegalArgumentException`/binding fail | Property thiếu, type/format sai | Kiểm tra schema và startup exception |
| `decrypt exception` | KMS/key/plugin/permission | KMS activation, client extension |
| Config “đã push” nhưng app vẫn cũ | Override/refresh/bean lifecycle | Effective precedence và app instrumentation |

**Không in nguyên file config/log nếu chứa token, host nhạy cảm hoặc mật khẩu**. Nếu cần kiểm tra `/actuator/env` hay `/actuator/configprops`, chỉ truy cập qua mạng/role được kiểm soát với cơ chế masking; không công khai Actuator endpoints.

### 12.1. 403 và mã hóa không phải lỗi “thiếu internet”

MSE có xác thực tích hợp RAM và quyền chi tiết với Nacos configuration center. Khi 403:

1. Xác định principal thực (RAM role/STS/ECS role/ACK RRSA hoặc user).
2. Xác minh quyền **đọc data ID/group/namespace**; khác quyền publish và console.
3. Kiểm tra private/public endpoint, allowlist nếu dùng public.
4. Đối chiếu plugin/extension/SDK version và cred expiry.
5. Ghi audit request đã bị chặn, không tăng quyền sang `AdministratorAccess` chỉ để thử.

Nếu cấu hình được mã hóa qua **KMS**, kiểm tra KMS service/key, role decrypt và plugin. **Không chuyển bí mật về plaintext** như giải pháp khẩn cấp.

## 13. Config rollback và canary đúng cách

### 13.1. Runbook rollback

1. Xác định **Data ID + Group + Namespace + current revision** gây lỗi.
2. So sánh last-known-good revision sau khi **che secret**.
3. Kiểm tra tương thích với image và DB schema hiện tại.
4. Được owner phê duyệt, rollback đúng revision hoặc tạo revision sửa có kiểm soát.
5. Xem client listener/push events và runtime binding.
6. Nếu bean không dynamic refresh, thực hiện **rolling redeploy** theo readiness/availability; không restart toàn bộ Pod.
7. Chạy smoke test/order dry-run và kiểm tra DB target, latency, error rate.
8. Ghi change ticket, evidence và follow-up.

**Rollback config không tự hoàn tác dữ liệu đã ghi khi cấu hình sai.** Nếu app kết nối nhầm RDS instance, phối hợp DBA/data owner đánh giá mất/nhầm dữ liệu và reconciliation.

### 13.2. Cấu hình canary

~~~text
Draft config
 → kiểm tra syntax/schema/secret references
 → canary tới ít instance hoặc staging
 → đo readiness + DB connections + business checks
 → approve full rollout
 → đối chiếu listener/apply/effective
 → giữ last-known-good revision
~~~

MSE có chức năng phased/canary configuration release theo chính sách; cần kiểm tra SDK/edition/console thực. Không suy ra mọi property của Spring tự cập nhật khi Nacos đẩy revision.

## 14. Circuit breaker: Closed, Open, Half-open

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Slow/error ratio vượt threshold, đủ minimum calls
    Open --> HalfOpen: Hết cooldown và đủ điều kiện probe
    HalfOpen --> Closed: Probe đạt chính sách
    HalfOpen --> Open: Probe thất bại
~~~

| Trạng thái | Hành vi | Điều cần quan sát |
| --- | --- | --- |
| **Closed** | Request đi qua, ghi nhận success/failure/slow calls | Error ratio, slow ratio, timeout |
| **Open** | Request bị short-circuit, thường không tới provider | Blocked calls, fallback, event |
| **Half-open** | Chỉ một số request thử đi qua | Probe count, success, state transition |

**Open không chứng minh provider vẫn lỗi ở thời điểm hiện tại.** Breaker có thể đợi hết cooldown hoặc chưa có probe. Ngược lại, Closed có thể chỉ là chưa đủ request để vượt threshold.

### 14.1. Ví dụ threshold trong lab

Giả sử một rule tự đặt:

- `slidingWindowSize=20` calls.
- `minimumNumberOfCalls=10`.
- `failureRateThreshold=50%`.
- `waitDurationInOpenState=15s`.

Nếu 8 request đầu tiên đều lỗi thì **chưa đủ minimum sample**, không thể khẳng định rule phải Open. Nếu 20 calls có 11 failure, tỷ lệ là **55%**, có thể Open khi các điều kiện khác phù hợp. Sau cooldown, số lượng request cho phép khi Half-open tùy implementation.

**Con số chỉ để dạy**, không phải default của MSE hay Resilience4j. Chọn threshold dựa SLO, QPS, loại lỗi được record và mức độ critical của dependency.

## 15. MSE Governance breaker khác Resilience4j/Sentinel

| Cơ chế | Nơi có rule | Triệu chứng | Cần đối chiếu |
| --- | --- | --- | --- |
| **MSE Microservices Governance** | MSE console Application Governance | Governance circuit block event/rule | MSE edition và governance enabled |
| **Resilience4j** | Application config/code | `CallNotPermittedException`, breaker metrics | CircuitBreaker instance name/state trong Pod |
| **Sentinel/Spring Cloud Alibaba** | Rule source/Sentinel runtime | Degrade/block exceptions | Flow vs Degrade rule, origin |
| **MSE Cloud-native Gateway** | Gateway policies | Gateway trả 503/blocked | Gateway routing/rules/access log |
| **Client retry/timeout** | HTTP/Feign/RestClient code | Timeout nhiều lần, không hẳn breaker | Attempts, backoff, idempotency |

Theo tài liệu MSE 08/2026, MSE Governance Circuit Breaking cần **MSE Enterprise Edition** và ứng dụng đã bật **Microservices Governance**. Chỉ sử dụng MSE Nacos registry **không tự có governance rule**.

### 15.1. MSE rule fields

- Ứng dụng, interface và downstream target.
- Statistical window duration.
- Minimum requests/samples.
- Error ratio hoặc slow-call ratio cùng ngưỡng.
- Cooldown/break duration.
- Recovery strategy/progressive recovery.
- Rule modification time, người thay và phạm vi app/instance.
- Những rule **throttling/isolation** khác cũng có thể chặn request.

Trên MSE có thể vào **Microservices Governance → Application Governance → API Details / Traffic Management → Circuit Breaking/Fuse Rules** theo giao diện hiện hành.

MSE Event Center ghi `Governance:CircleBreakerTrafficBlock` khi rule circuit blocking được kích hoạt; khác `Governance:FlowTrafficBlock` do throttling. Đừng xóa nhầm rule rate limit khi nguyên nhân là circuit.

### 15.2. State của application-local breaker

Resilience4j breaker thường tồn tại trong **memory của process**. Vì vậy 2/4 Pod consumer có thể Open trong khi 2 Pod khác Closed do lưu lượng và lỗi khác nhau. **Restart Pod làm reset một phần state nhưng không giải quyết dependency**. Cần so metrics theo Pod/service instance, không chỉ chart trung bình.

## 16. Ví dụ Resilience4j trong Spring Boot

Ví dụ cho **lab**, không phải cấu hình MSE Governance:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryQuery:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 80
        slowCallDurationThreshold: 2s
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 5
        automaticTransitionFromOpenToHalfOpenEnabled: true
~~~

Các trường thuộc Resilience4j và phụ thuộc starter/version. Chỉ thêm YAML mà không có **Spring starter/AOP/đường gọi được instrument** thì circuit không hoạt động.

~~~java
// Pseudocode để minh họa fallback: class và imports do dự án định nghĩa.
@CircuitBreaker(name = "inventoryQuery", fallbackMethod = "inventoryUnavailable")
public InventoryView readInventory(String sku) {
    return inventoryClient.getInventory(sku);
}

private InventoryView inventoryUnavailable(String sku, Throwable cause) {
    // Không tự nhận còn hàng nếu chưa đọc được authoritative inventory.
    return InventoryView.unknown(sku);
}
~~~

- **Catalogue:** có thể trả dữ liệu stale có nhãn và timestamp khi nghiệp vụ chấp nhận.
- **Checkout:** không trả `ORDER_CONFIRMED` nếu chưa trừ tồn hoặc commit đơn.
- **Payment:** timeout có thể nghĩa là giao dịch đã được thực thi nhưng response mất; cần idempotency và reconciliation.
- **Authorization:** thường phải fail-closed nếu không xác thực được.
- **Notification:** có thể đưa vào durable queue/outbox để retry nếu business contract cho phép.

**Fallback phải phản ánh trạng thái thật**, không che mất sự cố trong dashboard.

## 17. Tại sao breaker Open và phải điều tra gì trước?

Một timeline điển hình:

~~~text
10:00  RDS connection pool bắt đầu timeout
10:01  inventory-service trả 5xx/chậm
10:02  order-service circuit thấy failure ratio vượt threshold
10:02  Circuit chuyển Open, request fail-fast trong 2–5 ms
10:03  RDS phục hồi, inventory-service Ready
10:03  order-service vẫn Open vì cooldown/không có probe
10:04  Probe Half-open thành công → Closed
~~~

Các mốc là **giả định**, không phải SLA.

**Tập trung dữ liệu trước lúc Open**, vì sau khi Open bạn sẽ thấy rất nhiều lỗi short-circuit chứ không còn downstream spans để tìm nguyên nhân gốc.

### 17.1. Checklist khi circuit Open

1. Xác định **layer**: MSE Governance, Resilience4j, Sentinel hay gateway.
2. Lấy **rule ID/revision**, target interface, state và timestamp transition.
3. Xem **minimum call count, failure/slow ratio, sampling window**.
4. Tìm trace/log **trước** khi Open: DB timeout, stale discovery, TLS, 5xx, GC.
5. Kiểm tra provider hiện healthy **và business endpoint trả đúng**, không chỉ health 200.
6. Nếu dependency đã ổn, quan sát **Half-open probes/cooldown** và recovery.
7. Nếu rule sai, chỉnh có canary/approval, không tắt breaker đại trà.
8. Đo blocked-call ratio, p95/p99, throughput, error rate sau khắc phục.

**Không tắt circuit breaker để làm 503 biến mất** khi downstream vẫn lỗi: có thể gây cascading failure và saturation thread/connection pools.

## 18. Timeout, retry, rate limit, bulkhead và circuit breaker

| Cơ chế | Giải quyết | Khi cấu hình sai |
| --- | --- | --- |
| **Timeout** | Giới hạn thời gian chờ | Quá ngắn gây false failure, quá dài giữ tài nguyên |
| **Retry** | Vượt qua lỗi thoáng qua | Retry storm, duplicate business effect |
| **Circuit breaker** | Ngừng gọi dependency đang lỗi | Mở quá dễ, phục hồi chậm |
| **Rate limit** | Kiểm soát request rate | Chặn traffic hợp lệ (429/block) |
| **Bulkhead** | Tách tài nguyên theo dependency | Quota/concurrency sai |
| **Fallback** | Duy trì trải nghiệm degrade có phép | Trả dữ liệu sai, che lỗi |
| **Outbox/queue** | Chuyển việc không cần đồng bộ | Lag, redelivery, cần idempotency |

Ví dụ timeout budget minh họa:

~~~text
Client timeout 5 s
  Gateway timeout 4 s
    order-service downstream timeout 2 s
      inventory-service DB query timeout 1 s
~~~

Không cộng các percentile bằng phép cộng đơn giản để xác định p99 end-to-end. Nếu gateway, HTTP client và SDK đều retry 3 lần thì số cuộc gọi có thể tăng nhiều, nhất là khi lỗi trên diện rộng. **Retry chỉ khi call an toàn hoặc có idempotency key**.

## 19. Runbook chẩn đoán end-to-end

~~~mermaid
flowchart TD
    S["Có request lỗi với trace ID"] --> R{"Provider có trong đúng Nacos service?"}
    R -->|"Không"| A["Provider startup, name/group/namespace, VPC, 8848/9848"]
    R -->|"Có"| H{"Healthy, Enabled và Pod Ready?"}
    H -->|"Không"| B["Health model, heartbeat, readiness, process"]
    H -->|"Có"| V{"Consumer thấy provider và route đúng?"}
    V -->|"Không"| C["Client namespace, stale push, gateway routing"]
    V -->|"Có"| O{"Breaker Open / rule block?"}
    O -->|"Có"| D["Xem failure trước Open, khôi phục dependency"]
    O -->|"Không"| E["TCP/TLS/HTTP, RDS, app logs, timeouts"]
    A --> F["Mitigate có phê duyệt"]
    B --> F
    C --> F
    D --> F
    E --> F
    F --> G["Verify provider + consumer + business transaction + SLO"]
~~~

### 19.1. Trình tự thực tế

1. **Triage:** exact error và trace ID, timestamp, caller/callee, ảnh hưởng bao nhiêu request.
2. **Registry:** service name, namespace ID, group, provider list, healthy/online.
3. **Runtime:** ACK Pod/EndpointSlice/ECS process và startup log.
4. **Connect:** DNS, VPC, Nacos 8848/9848, SDK/engine, IAM/whitelist.
5. **Config:** Data ID/Group/Namespace, history, listener/push, effective app value.
6. **Circuit:** layer, rule/state, blocked calls, downstream failures trước Open.
7. **Dependency:** TCP/TLS, RDS/Tair, timeout, thread/connection pools.
8. **Mitigate:** sửa đúng lớp đã chứng minh, kiểm soát tác động và rollback.
9. **Verify:** end-to-end checkout test, success rate, p95/p99, instance count, config revision và breaker recovery.
10. **Postmortem:** nguyên nhân, contributing factors, bằng chứng và preventive controls.

## 20. Quan sát MSE, ARMS, SLS và CloudMonitor

| Nguồn | Tín hiệu | Câu trả lời |
| --- | --- | --- |
| **MSE registry** | Providers, healthy/online, IP/port | Có instance để gọi không? |
| **MSE Push Tracking** | Registry/config push events | Client đã nhận update chưa? |
| **MSE Monitoring Center** | Engine TPS, long connections, instance health | Registry có bottleneck/network disruption không? |
| **MSE Governance** | Circuit rule, Open/Half-open, blockedCalls | Call bị chặn ở đâu? |
| **MSE Event Center** | `Governance:CircleBreakerTrafficBlock` | Khi nào breaker bắt đầu chặn? |
| **ACK** | Pod restarts, Ready, EndpointSlices, events | Container có phục vụ không? |
| **ARMS** | Service topology, traces, slow SQL, exceptions | Downstream nào khởi phát lỗi? |
| **SLS** | Nacos client logs, Java stacktrace, config change marker | First error/revision là gì? |
| **CloudMonitor** | ECS/RDS/ALB metrics | Capacity/IO/network ra sao? |
| **CI/GitOps** | Image digest, deployment revision, config/rule changes | Sự cố trùng thay đổi gì? |

ARMS `No Data` không có nghĩa Healthy: có thể agent/network lỗi, app không có traffic hoặc ứng dụng đã dừng. Một circuit Open có thể khiến **không có span downstream**; cần ghi metrics ở caller.

### 20.1. Alert nên có

- Không có Healthy provider cho service critical.
- Nacos client reconnect/STARTING bất thường theo cluster.
- Config revision mismatch hoặc listener push thất bại.
- Breaker Open và blocked-call ratio cao tại checkout.
- Dependency slow-call ratio/p99 tăng **trước** Open.
- Provider crash/OOM/rollback liên tục.
- RDS connection errors hoặc queue backlog cao.
- Synthetic checkout fail và business invariant violation.

Ngưỡng phải gắn **SLO, QPS và minimum sample**; với service ít traffic, 2 lỗi liên tục không nên tự kích hoạt alarm giống service có hàng nghìn QPS.

## 21. Năm case study chẩn đoán

### Case A — Provider mất đăng ký sau config deploy

**Hiện tượng:** `inventory-service` CrashLoopBackOff, MSE không có Healthy provider, consumer 503.

**Evidence:** Startup log báo `SPRING_DATASOURCE_URL` không hợp lệ ngay sau config revision; client chưa kịp đăng ký.

**Nguyên nhân:** Config sai khiến app crash; Nacos chỉ ghi nhận hệ quả.

**Mitigation:** rollback đúng Data ID/Group/Namespace revision được duyệt, restart/rollout nếu cần; test DB connectivity, readiness, provider list và business GET.

### Case B — 8848 thông, 9848 timeout sau upgrade

**Hiện tượng:** `Client not connected,current status:STARTING`; DNS và TCP 8848 bình thường, gRPC port lỗi.

**Evidence:** Test 9848 từ chính Pod thất bại; vừa nâng Nacos Client 2.x; có thể NetworkPolicy/SG hoặc MSE edition/engine compatibility.

**Mitigation:** khắc phục đường gRPC bằng quyền tối thiểu, kiểm tra BOM/MSE version; giữ `server-addr` ở port theo docs. Không mở network toàn Internet.

### Case C — Provider trực tiếp Healthy, MSE báo unhealthy

**Hiện tượng:** Health API trả 200; MSE console instance persistent bị đỏ.

**Evidence:** `spring.cloud.nacos.discovery.ephemeral=false`; MSE managed không chủ động probe tới provider.

**Mitigation:** chuyển ephemeral theo tài liệu và change approval; quan sát heartbeat, consumer traffic. Không mở firewall rộng.

### Case D — Config publish rồi nhưng app dùng giá trị cũ

**Hiện tượng:** MSE Config history cập nhật, nhưng app vẫn kết nối database trước đây.

**Evidence:** Env var Kubernetes override Nacos, hoặc bean datasource không refresh; listener đã nhận bản mới.

**Mitigation:** kiểm tra effective precedence/bean lifecycle; rolling redeploy hoặc sửa env/config được duyệt; xác minh nguồn DB bằng kiểm tra an toàn, không in secret.

### Case E — Dependency hồi phục, consumer vẫn fail-fast

**Hiện tượng:** Provider Ready/Nacos Healthy, gọi thử từ một nguồn khỏe PASS; order-service trả fallback trong vài mili giây.

**Evidence:** Resilience4j `CallNotPermittedException` hoặc MSE circuit block event; breaker còn Open và đang cooldown.

**Mitigation:** chứng minh downstream đã khỏe, quan sát Half-open, test traffic thấp và điều kiện Close. Không tắt breaker/khởi động lại toàn cụm. Nếu rule quá nhạy, sửa theo canary.

## 22. Bài thực hành lab có kiểm soát

**Điều kiện:** chỉ dùng namespace/instance test hoặc dữ liệu giả. Không thay Nacos production, không tắt security policy, không chủ động tạo downtime.

### Phần A — Registry

1. Xây dựng sơ đồ `order-service` gọi `inventory-service` qua Nacos.
2. Ghi service name, MSE endpoint, group, namespace ID, provider IP/port.
3. Từ console test, xác minh Providers và trạng thái healthy/online.
4. Mô phỏng consumer sai group/namespace trong **test config**.
5. Thu evidence consumer không thấy provider dù provider tồn tại.
6. Khôi phục config đúng, xác nhận request end-to-end.

### Phần B — Configuration center

1. Chuẩn bị Data ID giả `inventory-service.yaml` và group `SHOP_GROUP`.
2. Phát hành bản test có property timeout kiểu không hợp lệ (chỉ trong lab).
3. Ghi revision, listener delivery và Spring binding error.
4. Phân biệt published, received, applied và effective.
5. Rollback revision lab, xác minh app readiness và DB mock/test.
6. Nếu dùng KMS, chỉ dùng secret giả; không xuất key/credential.

### Phần C — Circuit breaker

1. Đặt Resilience4j rule minh họa min 10 calls, window 20, failure threshold 50%, cooldown 15s.
2. Dùng downstream stub có kiểm soát để tạo error/slow responses.
3. Gửi đủ mẫu, ghi failure ratio và số blocked calls.
4. Xác nhận khi Open, một số call không đến provider.
5. Khôi phục stub, theo dõi Half-open → Closed.
6. Thiết kế fallback `inventory unknown`, không trả `ORDER_CONFIRMED` giả cho checkout.
7. Cleanup đúng tài nguyên test và ghi lessons learned.

### Phần D — Bảng chứng cứ

| Case | Triệu chứng | Root-cause evidence | Fix test | Kết quả |
| --- | --- | --- | --- | --- |
| Registry | No provider | Config group mismatch | Sửa group | Provider chọn được |
| Config | App crash/giá trị cũ | MSE revision + bind/override | Rollback | App effective config đúng |
| Circuit | Fail-fast | State Open + pre-Open errors | Downstream recover/probe | Half-open→Closed |

**Tiêu chí đạt:** đưa được bằng chứng riêng cho registry, config và breaker; giải thích nguyên nhân nối tiếp; xác minh giao dịch nghiệp vụ sau khắc phục mà không giảm bảo mật.

## 23. Bảo mật và FinOps trong troubleshooting

- Dùng **RAM least privilege/STS**, tách quyền read registry/config và quyền publish/modify rules.
- Ưu tiên MSE **private endpoint** được hỗ trợ; không mở public whitelist rộng chỉ để test.
- Secrets trong **KMS/Secrets Manager** theo cơ chế tổ chức; không đưa vào config.log, Git hoặc ticket.
- Không xóa/re-register instance thủ công khi provider đang được framework quản lý lifecycle.
- Không gọi API thanh toán thật khi kiểm thử fallback/idempotency.
- MSE instance upgrade/scale có thể tăng phí, nhưng **sai endpoint hoặc namespace không chữa bằng nâng cấp cấu hình máy**.
- Bật trace/log sampling theo mục tiêu; không để full debug/`/actuator/env` mở public gây phí và lộ dữ liệu.
- Thử canary config/circuit rule trước thay đổi production, giữ rollback.
- Không tăng retry vô hạn: nguy cơ tạo tải lớn hơn, tăng timeout, mạng và chi phí.
- Khi dùng multiple AZ, kiểm tra distribution của Pod và network/registration behavior thay vì mặc định mọi AZ giống nhau.

## 24. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Gọi mọi 503 là Nacos outage | Sửa nhầm service | Trace gateway → discovery → circuit → provider |
| Pod Running nghĩa là đăng ký tốt | Discovery/startup có thể lỗi | So MSE Providers và client log |
| Lấy Kubernetes namespace làm Nacos ID | Consumer không thấy instance | Dùng đúng Namespace ID |
| Kiểm tra mỗi 8848 | Bỏ lỗi gRPC 9848 | Kiểm tra cả hai |
| Đổi `server-addr` sang 9848 | Client tính port sai | Theo cấu hình docs |
| Dùng persistent health check trên MSE tùy tiện | Instance luôn unhealthy | Hiểu `ephemeral=true` |
| Restart toàn bộ Pod khi config sai | Đọc lại revision lỗi | Rollback config và xác minh bind |
| Chỉ nhìn config published | Runtime chưa effective | Listener/refresh/override |
| Mở `/actuator/env` ra internet | Rò secrets | Restrict/mask/role |
| Cấp `AdministratorAccess` khi 403 | Leo thang quyền | Sửa RAM scope cụ thể |
| Tắt KMS encryption khi decrypt lỗi | Lộ bí mật | Sửa role/key/plugin |
| Coi breaker Open là nguyên nhân gốc | Bỏ lỗi downstream | Xem traces trước Open |
| Tắt breaker khi backend đang chậm | Cascading failure | Fix downstream, half-open |
| Fallback “còn hàng” khi DB mất | Oversell | Trả unknown/fail-safe |
| Retry payment request vô hạn | Charge trùng | Idempotency/reconciliation |
| Đưa Nacos vào liveness mọi Pod | Restart storm | Probe đúng trách nhiệm |
| Dùng ARMS No Data làm tín hiệu ổn | Bỏ app/agent outage | Kiểm tra telemetry |
| Test từ laptop thay vì Pod lỗi | Không thấy VPC/CoreDNS/role | Test đúng vantage point |
| Không lưu config/rule revision | Không giải thích được incident | Change record và markers |

## 25. Câu hỏi tự kiểm tra

1. Provider không có trong MSE khác consumer không nhìn thấy provider ở đâu?
2. Vì sao `No instances available` không chứng minh engine Nacos bị outage?
3. Namespace ID khác tên namespace hiển thị thế nào?
4. Khi 8848 reachable nhưng 9848 timeout cần kiểm tra gì?
5. Vì sao không đổi `server-addr` sang 9848?
6. `ephemeral=true` và `ephemeral=false` khác nhau về health?
7. Khi provider IP cũ vẫn tồn tại trong MSE, đâu là hai giả thuyết?
8. Kubernetes EndpointSlice và Nacos registry có bắt buộc đồng nhất không?
9. Vì sao liveness phụ thuộc Nacos có thể gây restart storm?
10. Cấu hình Nacos được định danh bằng bộ ba nào?
11. Config publish thành công đã chắc app dùng giá trị mới chưa?
12. `403` trong Nacos config log thường cần kiểm tra gì?
13. Vì sao ứng dụng có thể không decrypt được encrypted configuration?
14. Tại sao rollback image không giải quyết mọi config deployment lỗi?
15. Circuit breaker có ba trạng thái và phép thử khi Half-open là gì?
16. Breaker vẫn Open dù provider hồi phục có thể do đâu?
17. Khi có `CallNotPermittedException`, vì sao downstream không có span?
18. Event circuit block khác throttling ở đâu?
19. MSE Nacos registry có tự kích hoạt MSE Governance không?
20. Vì sao minimum 10 calls không nhất thiết Open sau 8/8 lỗi?
21. Khi nào fallback trả cache stale được phép, khi nào không?
22. Tại sao tăng retry có thể làm 503 tăng thay vì giảm?
23. Dữ liệu trước thời điểm circuit Open giúp tìm root cause thế nào?
24. Cần những metrics nào để chứng minh sự cố đã được xử lý?
25. Những evidence nào cần lưu vào postmortem sau khi phục hồi?

**Gợi ý:** (1) Registry state so với consumer view. (2) Có thể sai name/group, Pod hoặc breaker. (3) Dùng ID. (4) gRPC, VPC, network policy, engine/SDK. (5) Client tự tính port. (6) Heartbeat client→server vs server probe. (7) Process chưa thoát hoặc process trùng heartbeat. (8) Không. (9) Mọi Pod restart khi dependency gián đoạn. (10) Data ID/Group/Namespace. (11) Không. (12) RAM/auth và scope. (13) KMS key/role/plugin. (14) Config revision độc lập. (15) Closed/Open/Half-open. (16) Cooldown/probe. (17) Consumer block trước khi gọi. (18) Degrade vs rate limit. (19) Không. (20) Chưa đủ mẫu. (21) Catalogue có thể, checkout không. (22) Retry storm. (23) Tìm lỗi đầu tiên. (24) Healthy providers, success rate, p99, blockedCalls, effective config, business test. (25) Timeline, revision, logs/traces đã che secret, action và verification.

## 26. Tài liệu tham khảo chính thức

Những nguồn sau là tài liệu **Alibaba Cloud Documentation Center** và tài liệu Kubernetes/Resilience4j, đối chiếu theo phiên bản hiện hành năm 2026. Khi thao tác thật phải xem **MSE edition/region/Nacos client version/SDK/BOM** và quy trình change của tổ chức.

1. [MSE — Troubleshoot provider registration failures](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-the-registration-of-a-service-provider-fails) — endpoint, network, group/name.
2. [MSE — Troubleshoot Nacos connection failures](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-an-application-fails-to-connect-to-an-mse-nacos-instance) — 8848/9848, STARTING/UNHEALTHY.
3. [MSE — Persistent provider health checks](https://www.alibabacloud.com/help/en/mse/support/how-do-i-troubleshoot-http-or-tcp-health-check-failures-of-a-persistent-application-instance) — ephemeral/persistent.
4. [MSE — Stale provider IP](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-the-ip-address-of-an-unavailable-service-provider-can-still-be-viewed-in-the-mse-console) — heartbeat/process trùng.
5. [MSE — Service management and Push Tracking](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-service-management/) — discovery push.
6. [MSE — Manage a service](https://www.alibabacloud.com/help/en/mse/user-guide/manage-a-service) — provider health/online.
7. [MSE — Configuration management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — version history/compare/listener/canary.
8. [MSE — Create Nacos configuration](https://www.alibabacloud.com/help/en/mse/user-guide/create-a-configuration) — Data ID/Group/Namespace.
9. [MSE — Config publishing troubleshooting](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-configurations-fail-to-be-released-by-using-the-nacos-client) — 403, timeout, DNS, format.
10. [MSE — Encrypted config troubleshooting](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-encrypted-configurations-cannot-be-used) — KMS/plugin.
11. [MSE — Fine-grained Nacos config auth](https://www.alibabacloud.com/help/en/mse/user-guide/fine-grained-authorization-in-configuration-centers) — RAM permissions.
12. [MSE — Register Spring Cloud with Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications) — discovery config.
13. [MSE — Upgrade Nacos engine](https://www.alibabacloud.com/help/en/mse/user-guide/update-a-nacos-version) — gRPC/compatibility.
14. [MSE — Configure circuit breaking rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1) — states/threshold/prerequisites.
15. [MSE — Traffic protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/) — throttling, isolation, breaker.
16. [MSE — Traffic governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/) — graceful lifecycle.
17. [MSE — Event Center event reference](https://www.alibabacloud.com/help/en/mse/user-guide/event-center-event-summary) — `Governance:CircleBreakerTrafficBlock`.
18. [ACK — DNS troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/dns-troubleshooting) — CoreDNS/VPC.
19. [ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/application-monitoring-cms-2-0/) — traces, No Data.
20. [ARMS — Trace and log analysis](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/identify-business-exceptions-by-analyzing-traces-and-logs) — root-cause observability.
21. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — service DNS.
22. [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — readiness/termination.
23. [Kubernetes — Liveness, readiness, startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — probes.
24. [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — application breaker states.
25. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — config precedence.

---

**Ghi nhớ:** **Service mất đăng ký** liên quan registry/lifecycle, **cấu hình lỗi** liên quan publish/receive/apply/runtime, còn **circuit breaker Open** thường là phản ứng bảo vệ trước lỗi downstream. Ba hiện tượng có thể nối tiếp. Muốn khôi phục bền vững, phải nối bằng chứng từ **MSE Nacos provider list, app/ACK health, config history/push, circuit events, ARMS traces và nghiệp vụ thực tế** rồi sửa đúng nguyên nhân; không làm ẩn lỗi bằng cách tắt bảo vệ.
