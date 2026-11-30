# Lập migration wave theo ràng buộc phụ thuộc

> **Chương:** Di chuyển hệ thống lên Alibaba Cloud  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và sự kiện; luyện thiết kế hạ tầng an toàn, mở rộng, giám sát và kiểm soát chi phí.  
> **Phạm vi:** Khám phá và mô hình hóa phụ thuộc giữa ứng dụng, hạ tầng, dữ liệu và nhóm vận hành; chia công việc thành các **migration wave** có thứ tự, dung lượng và tiêu chí sẵn sàng; liên hệ Server Migration Center (SMC), Data Transmission Service (DTS), Data Online Migration, VPC, VPN/Express Connect, ROS, ECS, OSS, RDS, ACK, giám sát và kế hoạch cutover/rollback. Ví dụ lịch, ID và ngưỡng là giả định học tập, không phải lịch di chuyển hay SLA của Alibaba Cloud.

Di chuyển một máy ảo riêng lẻ tương đối đơn giản; di chuyển **hệ thống đang vận hành** khó hơn vì ứng dụng kết nối đến những hệ thống khác. Máy chủ `orders-api` có thể khởi động trên ECS nhưng không tạo được đơn vì MySQL vẫn ở data center, firewall chưa cho phép kết nối, service `auth-api` nằm ở subnet cũ hoặc dữ liệu hóa đơn chưa được chuyển. Nếu chuyển sai thứ tự, một ứng dụng có thể phải chạy nhiều ngày qua liên kết hybrid không đủ băng thông, làm tăng độ trễ và rủi ro.

**Migration wave** là một tập workload/tài nguyên được chuẩn bị, di chuyển và xác minh trong một cửa sổ thực thi có ranh giới trách nhiệm. Việc chia wave không nên chỉ dựa trên số lượng VM hoặc ngày thuận tiện. Cần nhìn **đồ thị phụ thuộc**, độ nhạy độ trễ, thứ tự dữ liệu, mức rủi ro, khả năng rollback, số người trực và khả năng hạ tầng đích.

## 1. Mục tiêu học tập và tình huống

Sau bài học, người học có thể:

1. Phân biệt **migration program**, **migration phase**, **migration wave**, **workload**, **resource**, **dependency group** và **cutover window**.
2. Thu thập inventory có account, region, owner, version, môi trường, tier, dữ liệu và bản đồ phụ thuộc từ các nguồn có thể kiểm tra.
3. Mô hình hóa quan hệ **DEPENDS_ON**, **CALLS**, **READS_FROM**, **WRITES_TO**, **PUBLISHES_TO**, **RESIDES_IN**, **USES_IDENTITY**, **USES_NETWORK_PATH** và mức phụ thuộc.
4. Nhận biết **hard prerequisite**, **soft dependency**, **co-migration constraint**, **latency constraint**, **data consistency constraint**, **organization/compliance constraint** và **resource-capacity constraint**.
5. Rút gọn chu trình phụ thuộc thành nhóm cần di chuyển cùng nhau hoặc cần thiết kế vùng tương thích; tạo DAG và xếp thứ tự migration waves.
6. Gắn từng wave với đường hybrid network, chuẩn bị landing zone, kế hoạch SMC/DTS/OSS, người chịu trách nhiệm, tiêu chí go/no-go, rollback.
7. Ước lượng thời gian chuyển dữ liệu, số lần cutover đồng thời, chi phí chạy song song và độ rủi ro cross-wave.
8. Thực hành xây wave plan cho hệ thống Java/Spring Boot với ALB, ECS/ACK, RDS, OSS, Redis, message queue và hệ định danh dùng chung.

**Tình huống xuyên suốt:** Một doanh nghiệp bán hàng đang chạy ở data center: reverse proxy, `orders-api` (Java), `catalog-api`, `auth-api`, MySQL đơn hàng, Redis, object/file storage, batch xuất báo cáo và hệ message broker. Họ muốn chuyển sang Alibaba Cloud với VPC, ECS/ACK, ApsaraDB RDS, OSS, dịch vụ cache/message phù hợp và giám sát SLS/ARMS. Bộ phận vận hành chỉ có hai người DB, một người mạng, ba người ứng dụng và tối đa một cửa sổ cắt chuyển production quan trọng mỗi cuối tuần. Đội cần quyết định **di chuyển cái gì trước, cái gì phải đi cùng nhau và khi nào được đóng data center cũ**.

## 2. Từ chương trình di chuyển đến từng wave

### 2.1. Những cấp độ kế hoạch

| Cấp độ | Phạm vi | Đầu ra |
| --- | --- | --- |
| **Migration program** | Toàn bộ danh mục ứng dụng, môi trường, ngân sách và mục tiêu kinh doanh | Strategy, target architecture, governance, lịch nhiều tháng |
| **Phase** | Một giai đoạn triển khai chương trình | Discovery, foundation, pilot, migrations, optimization |
| **Wave** | Một nhóm workload và các điều kiện chung được thực thi gần nhau | Wave charter, dependencies, cutover plan, owners, go/no-go |
| **Move group** | Tập thành phần có ràng buộc cần xử lý cùng hoặc có cầu nối tương thích | App + DB hoặc producer + consumer tương thích |
| **Task** | Thao tác kỹ thuật có thể kiểm tra | Tạo VPC, chạy SMC, cấu hình DTS, smoke test |
| **Cutover event** | Chuyển quyền phục vụ traffic hoặc nguồn ghi chính | DNS/ALB change, DB writer switch, queue producer switch |

**Wave không đồng nghĩa "di chuyển tất cả trong một đêm".** Các hoạt động chuẩn bị như copy dữ liệu hàng TB, tạo ECS replica và kiểm tra bảo mật có thể bắt đầu nhiều ngày trước. **Cutover** là điểm chuyển dịch vụ thực tế; phải có runbook riêng và điều kiện go/no-go.

Ví dụ:

~~~text
Phase 0: Discovery và dependency validation
Phase 1: Landing zone + hybrid connectivity
Wave P : Pilot ứng dụng thử nghiệm và công cụ giám sát
Wave 1: Shared identity/config + API internal phù hợp
Wave 2: Catalog service và dữ liệu đọc nhiều
Wave 3: Orders domain (DB + application + event handoff)
Wave 4: Batch/reporting, tối ưu và giải phóng nguồn
~~~

Đây chỉ là lịch minh họa. Trong mỗi tổ chức, shared identity có thể phải duy trì **hybrid** lâu hơn và dữ liệu orders có thể preload trước mọi wave. Thứ tự thực tế phải đến từ graph, RPO/RTO và thử nghiệm kết nối.

### 2.2. Tại sao chia wave theo số VM là nguy hiểm?

Một quy tắc "mỗi wave 20 VM" bỏ qua rằng:

- Một VM có thể chứa database dùng bởi nhiều ứng dụng.
- 20 VM ít phụ thuộc có thể đi độc lập, nhưng một VM chứa shared auth có blast radius lớn.
- Một hệ thống thấp tải nhưng gọi trực tiếp 200 API/DB objects có dependency phức tạp.
- Một ứng dụng có DB, cache và message broker cần kế hoạch **tính nhất quán dữ liệu**, không chỉ boot.
- Hai hệ thống có thể có phụ thuộc vòng (A gọi B và B gọi A), khiến xếp thứ tự tuyến tính không thể thực hiện nếu không thiết kế cầu nối.
- Băng thông, quyền RAM, network IP/CIDR, kiểm thử nghiệp vụ và lịch trực người có thể giới hạn số workload đi trong một wave.

**Kết luận thiết kế:** Chia theo **business capability** và **dependency boundary**, sau đó kiểm tra **risk, capacity và scheduling**.

## 3. Thu thập inventory và bằng chứng phụ thuộc

### 3.1. Một workload cần metadata gì?

| Nhóm thuộc tính | Trường tối thiểu | Ý nghĩa cho việc chia wave |
| --- | --- | --- |
| Identity | `workload_id`, `application`, môi trường, owner | Nhận diện đúng đối tượng và người chịu trách nhiệm |
| Runtime | OS, JDK, framework, container/non-container, CPU/RAM/IOPS | Đánh giá có thể chạy ECS/ACK/SAE không |
| Network | IP/CIDR, ports, DNS, LB, proxy, ingress/egress, latency | Xác định liên kết hybrid có đáp ứng không |
| Data | DB engine/version, size, change rate, object/file count, retention | Chọn DTS, OSS migration, preload window |
| Dependencies | Caller/callee, DB/file/queue, identity, secrets, external endpoints | Tạo edge và quyết định co-migration |
| Business | Tier, critical path, peak hours, SLO, compliance | Ưu tiên wave và lựa chọn cutover window |
| Recovery | RPO, RTO, backup, rollback mechanism, owner phê duyệt | Điều kiện go/no-go và phục hồi |
| Change constraints | Freeze dates, vendor approval, license, security review | Hard/soft schedule constraints |
| Observability | Metrics/traces/logs, synthetic tests, error budget | Xác nhận migration thành công |
| Cost | Baseline, target TCO, network egress, parallel-run duration | Dự toán ngân sách từng wave |

**Đừng lấy hostname làm khóa duy nhất.** Có thể trùng tên trong dev/prod; một VM có thể chạy nhiều service. Nên dùng canonical workload ID kèm environment, source account/site, source VM/resource ID; sau migration lưu target ECS/ACK/RDS IDs và mapping.

### 3.2. Bốn nguồn để phát hiện quan hệ

1. **Khám phá cấu hình:** CMDB/service catalog, tài liệu DNS, load balancer, firewall, database endpoints, access-control lists, Kubernetes manifests, cấu hình Spring Boot và queue subscriptions.
2. **Runtime telemetry:** ARMS/OpenTelemetry traces, network flows, access logs, message broker metrics; xem các cuộc gọi thật trong **nhiều khung thời gian**.
3. **Cloud resource relationships:** Alibaba Cloud Resource Center/Cloud Config đối với tài nguyên đã ở cloud; bổ sung API VPC/ECS/RDS/ACK/ALB.
4. **Xác nhận từ owner:** Kết nối batch cuối tháng, nhà cung cấp chỉ cho phép IP cũ, license server, legacy authentication hoặc dependency chưa sinh traffic.

**Không có trace ≠ không có dependency.** Một batch cuối quý, job DR hoặc consumer ít được kích hoạt có thể không xuất hiện trong 24 giờ gần nhất. Mỗi edge nên có `source`, `observed_at`, `confidence` và người review.

### 3.3. Inventory mẫu

~~~yaml
# Schema nội bộ dùng trong ví dụ; không phải input của công cụ SMC/DTS.
program: commerce-to-alibaba
source_site: onprem-hcm
target_region: ap-southeast-1
captured_at: "2026-11-29T03:00:00Z"

workloads:
  - id: identity-core
    owner: platform-security
    tier: critical
    runtime: vm-and-directory
    target: hybrid-identity
    data_gb: 60
    rto_minutes: 60

  - id: catalog-api
    owner: commerce-catalog
    tier: standard
    runtime: spring-boot-java21
    target: ack-deployment
    data_gb: 15
    rto_minutes: 120

  - id: catalog-db
    owner: data-platform
    tier: standard
    runtime: mysql
    target: apsaradb-rds
    data_gb: 120
    change_gb_per_day: 2

  - id: orders-api
    owner: commerce-orders
    tier: critical
    runtime: spring-boot-java21
    target: ack-deployment
    data_gb: 25
    rto_minutes: 45

  - id: orders-db
    owner: data-platform
    tier: critical
    runtime: mysql
    target: apsaradb-rds
    data_gb: 800
    change_gb_per_day: 35

  - id: invoices-files
    owner: commerce-orders
    tier: important
    runtime: filesystem
    target: oss-or-nas-per-app-design
    data_gb: 900
    change_gb_per_day: 12

  - id: reporting-job
    owner: finance-data
    tier: standard
    runtime: vm-batch
    target: ecs-or-ack-cronjob
    data_gb: 20
~~~

Số liệu nhằm luyện phương pháp; không phải thông số một hệ thống thật. Ví dụ `target_region` phải được xác nhận về **dịch vụ có sẵn, pháp lý/lưu trú dữ liệu, độ trễ khách hàng, mức phí, quota và khả năng kết nối** trước khi phê duyệt.

### 3.4. Bản đồ phụ thuộc phải có chiều và ngữ nghĩa

Quy ước của bài:

- `A DEPENDS_ON B` nghĩa là **A cần B để thực hiện chức năng đã định**.
- Khi **chuyển A trước B**, phải chứng minh A vẫn truy cập B qua đường hybrid và đạt latency/consistency/SLO; nếu không, đặt constraint chuyển B trước hoặc đồng thời.
- `A CALLS B` chỉ nói có cuộc gọi; cần thêm tần suất và mức độ quan trọng trước khi quyết định xếp wave.
- `A MANAGED_BY C` hoặc `A OWNED_BY Team` là quan hệ quản trị, **không tự động tạo ràng buộc runtime**.

Ví dụ:

~~~mermaid
flowchart LR
    Portal["web-portal"] --> Auth["identity-core"]
    Portal --> Catalog["catalog-api"]
    Portal --> Orders["orders-api"]
    Catalog --> CDB["catalog-db"]
    Catalog --> Cache["redis-cache"]
    Orders --> ODB["orders-db"]
    Orders --> Files["invoices-files"]
    Orders --> MQ["order-events"]
    MQ --> Worker["invoice-worker"]
    Worker --> Files
    Reports["reporting-job"] --> ODB
    Orders --> Auth
    Worker --> Auth
~~~

Để phân tích blast radius khi `orders-db` lỗi, đi **ngược chiều** các `DEPENDS_ON` edges để thấy `orders-api` và các luồng nghiệp vụ bị ảnh hưởng. Để lập wave, phải xét cả **chiều cần chuẩn bị trước** và tính khả thi của hybrid; không thể chỉ sắp tất cả "database trước application" một cách máy móc.

## 4. Phân loại ràng buộc phụ thuộc

### 4.1. Hard, soft, co-migrate và external constraints

| Loại | Ý nghĩa thực tiễn | Ví dụ | Hành động lập wave |
| --- | --- | --- | --- |
| **Hard prerequisite** | Một điều kiện bắt buộc hoàn tất trước cutover | VPC/DNS/RAM/ACL và network path phải sẵn sàng trước app | Đưa việc chuẩn bị vào wave nền tảng |
| **Co-migration** | Hai thành phần cần cutover gần như cùng nhau | App + DB giao tiếp cực nhạy latency, không hỗ trợ split read/write | Đưa vào một move group/cửa sổ |
| **Soft dependency** | Có fallback và chấp nhận thời gian hybrid | Read-only catalog API có cache, SLO chấp nhận | Có thể chia wave sau khi thử nghiệm |
| **Latency constraint** | Độ trễ cross-site làm hỏng performance | 50 DB round trips/request ở 20 ms extra → +1 s | Co-locate app–DB hoặc đổi kiến trúc |
| **Consistency constraint** | Có transaction/event/state liên dịch vụ | Orders DB + invoice metadata + queue events | Preload dữ liệu, quyết định writer, reconcile |
| **Network/security constraint** | Route, firewall, CIDR, TLS, secret, IAM chưa đáp ứng | App cloud không tới LDAP on-prem qua VPN | Xây hybrid path / federated identity trước |
| **Capacity constraint** | Đích hoặc đội triển khai không đủ | 2 DBAs, 1 DB cutover đồng thời | Giới hạn concurrent waves |
| **Calendar/vendor constraint** | Cửa sổ và phê duyệt ngoài hệ thống | Không thay billing trong ngày chốt sổ | Đặt hard blocked dates |
| **Compliance/data location** | Hạn chế pháp lý, data residency, encryption | Chưa được phép rời quốc gia/region | Chặn wave đến khi hợp thức |
| **External dependency** | Hệ thống bên ngoài không do nhóm kiểm soát | API đối tác whitelist IP cũ | Lấy approval và hợp đồng trước cutover |

**Hard dependency không phải lúc nào cũng đồng nghĩa “B được di chuyển trước A”.** Nếu A có thể dùng B cũ qua một đường hybrid ổn định, thì **B chỉ cần sẵn sàng ở một trong hai phía** trong suốt wave. Đây là khác biệt lớn giữa đồ thị runtime và đồ thị **predecessor tasks**.

### 4.2. Định nghĩa edge chuẩn hóa

~~~json
{
  "from": "orders-api",
  "to": "orders-db",
  "relation": "DEPENDS_ON",
  "direction": "caller_to_required_service",
  "criticality": "critical",
  "protocol": "mysql-tls",
  "latency_budget_ms": 15,
  "peak_calls_per_second": 120,
  "cross_site_allowed": false,
  "consistency": "single-writer",
  "evidence": "jdbc-config-plus-trace-review",
  "last_verified_at": "2026-11-29T03:00:00Z",
  "verified_by": "commerce-orders",
  "migration_rule": "same-cutover-group"
}
~~~

Đây là **schema nội bộ minh họa**, không phải cấu hình JSON của Alibaba Cloud. `latency_budget_ms` chỉ là mục tiêu thiết kế ví dụ, phải đo từ trace và yêu cầu SLO thực tế.

### 4.3. Ba loại edge cần xử lý riêng

1. **Runtime dependency:** A gọi B, đọc/ghi DB, dùng cache, queue, auth; có thể ảnh hưởng availability và performance khi qua site khác.
2. **Control-plane dependency:** A cần VPC, subnet, RAM role, ACK namespace, secret, certificate, DNS, observability để triển khai; chuẩn bị trước nhưng không nhất thiết cutover cùng.
3. **Migration-process dependency:** SMC full copy trước incremental, DTS precheck trước full+incremental, application test trước cutover, backup và exit gate trước decommission; đây là **các task trong runbook**, không nhất thiết là node ứng dụng.

Lập lịch wave cần mô hình hóa cả ba lớp nhưng không nhầm chúng trong cùng một quan hệ `DEPENDS_ON` không có nhãn.

## 5. Phát hiện chu trình và tạo move group

### 5.1. Vòng phụ thuộc khiến thứ tự tuyến tính thất bại

Ví dụ:

~~~mermaid
flowchart LR
    A["orders-api"] --> B["pricing-api"]
    B --> C["promotion-api"]
    C --> A
    A --> DB["orders-db"]
    B --> Cache["shared-redis"]
~~~

Nếu yêu cầu "di chuyển mọi dependency trước caller" mà không cho phép hybrid, chu trình `orders-api → pricing-api → promotion-api → orders-api` không thể xếp topological order. Có ba hướng:

1. **Co-migrate:** Gộp các service trong một move group và cutover cùng một cửa sổ, khi rollback/traffic routing có thể kiểm soát.
2. **Thiết kế compatibility layer:** Proxy/gateway, API versioning, forward/backward-compatible clients, route tạm, chấp nhận split across sites trong giai đoạn chuyển.
3. **Refactor/break cycle:** Tách hợp đồng, dùng event contract hoặc loại shared state; cần xem tác động nghiệp vụ và có thể trì hoãn wave.

Đừng mặc định cứ có graph cycle là phải co-migrate: **điều kiện thực** là quan hệ đó có thể chạy ổn qua hybrid và có yêu cầu latency/consistency gì.

### 5.2. Strongly connected components (SCC)

Trong **đồ thị các dependency cứng không thể tách**, một **strongly connected component** là nhóm node mà mỗi node đều có đường phụ thuộc đến node còn lại. Có thể gộp mỗi SCC thành một **super-node**; sau đó đồ thị rút gọn (condensation graph) sẽ là **DAG**. Từ DAG, ta có thể xếp thứ tự wave dựa vào prerequisite.

Các bước tư duy:

1. Lọc ra các cạnh runtime có `cross_site_allowed=false` hoặc đã được owner xác nhận không thể tách.
2. Áp dụng Tarjan hoặc Kosaraju để tìm SCC.
3. Với SCC nhiều node, đánh giá một move group có nằm trong thời gian cutover/ngân sách rủi ro cho phép không.
4. Nếu nhóm quá lớn, đưa ra task refactor/proxy/cache/contract trước wave; không cố nhét vào lịch vì thuật toán gộp được.
5. Gộp nhóm hợp lệ và bổ sung các task prerequisite: network, identity, data staging, monitoring.
6. Xếp topological order trên các **migration readiness requirements**, không chỉ trên đồ thị runtime ban đầu.

**Cảnh báo về chiều:** Nếu edge `A DEPENDS_ON B`, khi một thiết kế bắt buộc **B được chuyển xong trước A**, phải đổi thành precedence edge `B -> A` trong đồ thị lập lịch. Đảo chiều sai khiến toàn bộ wave order bị ngược.

### 5.3. Pseudocode lập nhóm và wave

~~~text
input:
    workloads, typed_dependency_edges, nontechnical_constraints
    capacity_by_window, resource_availability, owner_approvals

hard_edges = filter(dependencies,
                    cross_site_not_allowed
                    AND no_approved_bridge)

move_groups = strongly_connected_components(hard_edges)

for each group:
    assess_cutover_atomicity(group)
    if size_or_risk_exceeds_window:
        mark BLOCKED
        create_refactor_or_bridge_tasks

task_graph = build_prerequisite_graph(move_groups,
                                      landing_zone_requirements,
                                      data_prep_and_validation,
                                      security_and_vendor_gates)

ready = groups with all predecessor tasks satisfied

while ready not empty:
    candidates = ready_groups_under_capacity_and_risk_limits()
    choose low_risk / high_readiness / useful_business_value
    schedule one migration wave with preparation and cutover windows
    verify exit gates before releasing successors
    update ready groups and remaining capacities

output:
    waves, owners, blockers, move_groups, cross_wave_hybrid_edges
~~~

Đây là **pseudocode thiết kế**, không phải lệnh chạy trong SMC/ROS. Trong triển khai thực tế phải giữ quy tắc **không tự đánh dấu một task hoàn tất chỉ vì wave trước đã đến lịch**; chỉ giải phóng successor khi bằng chứng nghiệm thu đã được ghi.

## 6. Lập landing zone và hybrid network trước các wave workload

Mỗi wave workload cần nền tảng đích tối thiểu. Di chuyển server trước khi làm xong network, identity và giám sát sẽ tạo downtime khó xử lý.

### 6.1. Landing zone tối thiểu

| Năng lực | Tài nguyên/cấu hình Alibaba Cloud | Exit gate trước wave |
| --- | --- | --- |
| Account/organization | Resource Directory, RAM, tags, resource groups | Owners, least privilege và audit được kiểm tra |
| Network segmentation | VPC, vSwitch, Security Groups, route tables | CIDR không chồng lấn, đường đi và policy hợp lệ |
| Hybrid connectivity | VPN Gateway/IPsec, Express Connect, CEN khi cần | Kết nối nguồn–đích, TLS và throughput/latency test |
| DNS/certificates | Private/public DNS, TLS certificates, TTL/caching | Resolution hai phía, phương án cutover/revert |
| Compute baseline | ECS/ACK/SAE runtime theo workload | Quota, images, OS/JDK, AMI-equivalent/custom image |
| Data landing | ApsaraDB RDS/PolarDB/OSS/NAS, encryption | Sẵn destination, backups, access permissions |
| Identity and secrets | RAM roles, federated identity/LDAP bridge, KMS/secret management | Ứng dụng lấy secret, role và cert đúng |
| Observability | SLS, ARMS, CloudMonitor, audit trail | Metrics/logs/traces và alert route có thể dùng |
| Infrastructure as Code | ROS/Terraform templates, Git review | Tái tạo được network/dependencies, change record |
| Billing & security | Tags, cost center, budgets, Security Center/WAF theo nhu cầu | Có cost owner, security sign-off và điều kiện rollback |

Các dịch vụ/tính năng phụ thuộc region và nhu cầu. Đối với chuyển network hybrid, tài liệu Alibaba Cloud hỗ trợ **VPN Gateway** qua đường Internet có mã hóa IPsec hoặc **Express Connect** qua đường kết nối chuyên dụng; thiết kế cụ thể cần tính bandwidth, HA và phí. Kiểm tra CIDR **không overlap** trước khi định tuyến VPC–data center.

### 6.2. Kiểm thử hybrid là một gate, không phải lời hứa

Trước khi app cloud gọi DB/identity ở nguồn, đo ít nhất:

- DNS resolution từ cả hai phía, forward/reverse khi cần và TTL thực tế của cache.
- TLS handshake, certificate chain, mutual TLS, truststore Java và hostname verification.
- L4 port reachability; Security Group, firewall, route table, NAT, proxy, allowlists.
- p50/p95/p99 **round-trip latency** trên tuyến có tải đại diện, packet loss, throughput.
- Trường hợp link failover hoặc mất một tunnel/circuit, khả năng tiếp tục phục vụ.
- Kết quả chạy integration tests và timeout/retry/circuit breaker của Spring Boot.
- Thay đổi nguồn IP egress tới đối tác hoặc license service cần whitelist.

**Ví dụ:** Nếu 40 round trips tới DB trên một request và liên kết mới tăng thêm 15 ms/round trip, riêng phần RTT lý thuyết có thể tăng khoảng **600 ms** (nếu các call tuần tự). Đây là ước tính đơn giản, chưa tính batching, pool, parallelism và network overhead; phải xác minh bằng trace. Khi SLO p95 là 300 ms, chia app và DB qua hybrid như thế không phù hợp.

## 7. Chọn chiến lược di chuyển cho từng ứng dụng

### 7.1. Các hướng xử lý workload

| Chiến lược | Khi phù hợp | Ảnh hưởng lên wave |
| --- | --- | --- |
| **Rehost** | Di chuyển VM gần như nguyên trạng sang ECS bằng SMC | Wave theo VM+network/runtime phụ thuộc; có thể thực hiện nhanh |
| **Replatform** | Đổi MySQL tự quản sang RDS hoặc app từ VM sang container ACK/SAE | Cần compatibility tests và data sync/cutover riêng |
| **Refactor/re-architect** | Tách shared state, giảm coupling, tách queue, API versioning | Có thể cần wave tiền đề trước migration |
| **Repurchase/replace** | Chuyển sang dịch vụ tương đương của bên thứ ba | Cần hợp đồng/data export/API compatibility |
| **Retire** | Ứng dụng không còn owner/consumer sau đánh giá | Không di chuyển; đóng theo change/decommission runbook |
| **Retain** | Chưa thể di chuyển do compliance, vendor hoặc rủi ro | Giữ ở nguồn và lập hybrid dependency budget |
| **Relocate** | Dịch chuyển cả môi trường/VM estate theo tính năng hỗ trợ | Cần xem capacity/network và mức độc lập thực tế |

Các thuật ngữ “R” là **khung quyết định kiến trúc**, không phải chế độ lựa chọn thống nhất trong mọi console Alibaba Cloud. Mỗi workload phải được owner ký xác nhận chiến lược và nêu tại sao.

### 7.2. Chọn nền tảng đích phù hợp

- **ECS:** Dành cho ứng dụng VM/OS cần quyền điều khiển hệ điều hành, phù hợp rehost và bước chuyển tạm. **SMC** giúp di chuyển system/data disks được hỗ trợ; các ràng buộc OS, driver, licensing và agent cần kiểm tra.
- **ACK:** Thích hợp workload container hóa, có manifests, probes, autoscaling, image registry ACR, config/secrets và đường rollout/rollback. Chuyển từ VM sang ACK là **replatform**, không chỉ copy disk.
- **SAE:** Lựa chọn PaaS cho một số loại ứng dụng Java/container theo chức năng có sẵn; cần verify networking, runtime, namespace và data source.
- **ApsaraDB RDS/PolarDB:** Quản lý database thay tự quản, cần compatibility, schema, extensions, limits, endpoints, backups và cơ chế chuyển writer. **DTS** thường phụ trách di chuyển dữ liệu giữa những nguồn/đích được hỗ trợ, không thay thế đánh giá schema.
- **OSS:** Object storage cho ảnh/hóa đơn/backup; nếu ứng dụng cũ kỳ vọng POSIX semantics, **không tự xem OSS là NAS**. Có thể giữ NAS/migrate NAS nếu cần filesystem.
- **Managed message/Redis:** Cần tương thích client protocol, message ordering, retries, TTL/evictions, persistence và semantic khác nhau; có thể phải đổi cấu hình ứng dụng.

Đích được chọn quyết định **ràng buộc giữa waves**: app cần sửa JDBC URL, SDK endpoint, cache behavior, authorization, filesystem semantics và sự tương thích của bản phát hành.

## 8. Ví dụ lập lịch migration wave từ dependency graph

### 8.1. Chốt các nhóm và điều kiện

Giả sử discovery đã xác nhận:

| Move group | Thành phần | Điều kiện trước khi cutover | Giới hạn đặc biệt |
| --- | --- | --- | --- |
| `G0 foundation` | Accounts, VPC, VPN, RAM, DNS, logging | Security/network sign-off | Không chuyển traffic production |
| `G1 pilot` | Một app nội bộ không chứa dữ liệu nhạy cảm | G0 + monitoring ready | Dùng để hiệu chỉnh SMC/CI/CD |
| `G2 identity bridge` | Auth proxy + secret/certificate trust | G0; xác minh on-prem auth vẫn khả dụng | Duy trì hybrid cho tới wave cuối |
| `G3 catalog` | catalog-db + catalog-api + cache riêng | G0, G2; DTS seed và integration tests | Hỗ trợ source fallback read-only tạm |
| `G4 orders data` | orders-db + invoice data prep | G0, G2; RDS/OSS đích, DTS/OSS preload, checksums | Không đổi writer khi còn sync lag không chấp nhận |
| `G5 orders runtime` | orders-api + event producer/consumer compatibility | G4 ready, G2, synthetic tests | Cutover phối hợp với G4 writer switch |
| `G6 reporting` | Reporting batch/job, analytics consumers | Orders schema/endpoint tương thích | Freeze kỳ chốt sổ |
| `G7 retire` | Reverse proxy cũ, máy và dịch vụ legacy | Exit gates các wave trước đạt, observation đủ | Giữ dữ liệu/backup theo retention |

**Điểm quan trọng:** `G4 orders data` bắt đầu **preload** từ nhiều ngày trước `G5`, nhưng thao tác **đổi writer DB** có thể phải diễn ra **trong cùng cửa sổ cutover G5**. Không nhầm "data migration task started" với "database đã cutover và an toàn cho app".

### 8.2. Ràng buộc đi trước dạng DAG

~~~mermaid
flowchart LR
    F["G0 Foundation"] --> P["G1 Pilot"]
    F --> ID["G2 Identity bridge"]
    ID --> C["G3 Catalog"]
    ID --> D["G4 Orders data preload"]
    D --> O["G5 Orders cutover"]
    ID --> O
    O --> R["G6 Reporting"]
    C --> X["G7 Legacy retirement"]
    R --> X
    P --> O
~~~

Đồ thị trên là **task readiness graph** chứ không phải toàn bộ runtime dependency graph. Mũi tên `G4 → G5` nghĩa là seed/sync được xác minh trước cutover app, **không** có nghĩa source DB có thể bị tắt ngay khi G4 hoàn tất.

### 8.3. Lịch wave mẫu

| Wave | Khoảng thực thi giả lập | Workload/công việc chính | Gate để đóng wave |
| --- | --- | --- | --- |
| **W0 Foundation** | Tuần 1–2 | Landing zone, hybrid connectivity, RAM/DNS/SLS/ARMS, quota | Network/identity/security tests pass |
| **W1 Pilot** | Tuần 3 | Rehost một app nội bộ sang ECS bằng SMC | Smoke test, billing/ops/rollback drill pass |
| **W2 Shared & catalog** | Tuần 4 | Auth bridge, catalog RDS preload và app cutover | Catalog SLO, JWT/TLS/DB reads, fallback verified |
| **W3 Orders preparation** | Tuần 5 | DTS full+incremental orders-db, object data preload, schema tests, rehearsal | Data parity, lag, backup, app dry-run pass |
| **W4 Orders cutover** | Tuần 6, cửa sổ đêm | Dừng ghi nguồn, catch-up DTS, switch DB writer và orders-api/queue | Order create/read, idempotency, p95/5xx, RPO pass |
| **W5 Reporting** | Tuần 7 | Batch ETL/reporting, consumers, allowlist updates | Báo cáo và kỳ chốt sổ đúng |
| **W6 Optimize/retire** | Tuần 8+ | Tối ưu chi phí, giám sát, decommission nguồn theo phê duyệt | Observation period và decommission gates đạt |

Các mốc chỉ để luyện planning, **không** áp đặt một wave/tuần. W3 và W4 có thể là cùng một wave theo định nghĩa của tổ chức với giai đoạn pre-seed riêng. Điều quyết định là gắn **cùng cutover contract** cho orders data và application.

### 8.4. Danh sách cross-wave dependencies cần chủ động quản lý

| Consumer đã chuyển | Dependency còn ở nguồn | Cầu nối tạm | Điều kiện phải đo |
| --- | --- | --- | --- |
| catalog-api (cloud) | Legacy identity directory | Auth bridge qua VPN/Express Connect | Latency login, TLS, outage failover |
| orders-api (cloud) | Legacy partner payment API | Egress IP ổn định, allowlist, TLS | Timeouts, retry, source IP, audit |
| reporting-job (chưa chuyển) | RDS mới trên cloud | Đường hybrid read-only được phê duyệt | Query latency, bandwidth, quyền dữ liệu |
| invoice-worker (cloud) | NAS cũ chưa preload hết | Chỉ đọc qua hybrid hoặc tạm giữ worker ở nguồn | File integrity, path/ACL, latency |
| Legacy monitoring | Cloud application logs | SLS export/forwarding phù hợp | Alert ownership, retention, time sync |

Không được để những edge này "ẩn" trong kế hoạch. Mỗi edge phải có **bridge owner**, thời hạn tồn tại, cost/latency budget và task đóng bridge khi decommission.

## 9. Gắn từng nhóm di chuyển với công cụ Alibaba Cloud

### 9.1. Server Migration Center (SMC) cho máy chủ

**SMC** phục vụ các nguồn server được hỗ trợ (máy vật lý, VM trong các hypervisor, instance từ cloud khác) và chuyển system/data disks tới Alibaba Cloud ECS. Theo tài liệu SMC cập nhật tháng 10/2026, có thể thực hiện **full migration**, sau đó **incremental migration** theo khoảng đồng bộ cấu hình, giúp giảm lượng dữ liệu phải chuyển vào lúc cutover.

Workflow đề xuất:

1. Khảo sát OS/kernel, boot mode, filesystem, disk IDs, cấu trúc mount, drivers, license, local users, Java runtime và endpoints.
2. Chuẩn bị RAM, snapshot service, target region, VPC/vSwitch/SG, quota và đường mạng từ source tới SMC/dịch vụ đích.
3. Import migration source, cấu hình task và đích ECS image hoặc instance theo loại nguồn và khả năng hỗ trợ.
4. Chạy full migration rồi incremental sync, theo dõi errors, snapshot/disk scope và tốc độ.
5. Tạo môi trường test ở đích; kiểm tra boot, Java service, dữ liệu, DNS, auth, log, certificates và hệ thống file.
6. Trong cutover window, quiesce/drain nguồn ghi và hoàn tất delta theo cơ chế phù hợp, kiểm chứng target rồi chuyển routing.
7. Giữ nguồn để rollback theo thời hạn có kiểm soát; chỉ decommission khi mọi consumer đã chuyển và dữ liệu đã được xác minh.

**Giới hạn:** Việc SMC sao chép server trong lúc source vẫn hoạt động **không có nghĩa chuyển ứng dụng hoàn toàn không gián đoạn**. DNS/cache/DB sessions, downtime khi đổi writer và tương thích OS/app vẫn cần runbook. SMC không thay DTS cho DB transaction consistency.

SMC được tài liệu mô tả là dịch vụ miễn phí, nhưng ECS, disks, snapshots, public/private network hoặc tài nguyên tạo để kiểm thử vẫn có thể phát sinh phí.

### 9.2. Data Transmission Service (DTS) cho database

**DTS** hỗ trợ di chuyển giữa các nguồn/đích database được công bố, theo những loại task:

- **Schema migration:** Chuyển cấu trúc, nhưng phải kiểm tra phiên bản engine, collation/charset, views, triggers, procedures và khả năng tương thích.
- **Full migration:** Chuyển dữ liệu hiện có; nếu vẫn có writes sau đó mà không bắt incremental, đích có thể thiếu thay đổi.
- **Incremental migration:** Bắt thay đổi từ source logs (ví dụ binlog của MySQL), đồng bộ phần phát sinh sau full load để giảm gián đoạn.

Với một cơ sở dữ liệu đang phục vụ write liên tục, hướng dẫn DTS 2026 khuyến nghị chọn **schema + full + incremental trong cùng task phù hợp**. Không tạo full-only rồi bổ sung incremental sau nhiều giờ nếu muốn bảo toàn những thay đổi xen giữa.

| Preflight DTS | Nội dung cần xác nhận |
| --- | --- |
| Compatibility | Source/destination engine, version, table types, PK, DDL, charset, schema |
| Security | RAM/cross-account authorizations, DB accounts, binlog permissions, TLS, whitelist |
| Network | VPN/Express Connect/public connection thực tế, route, firewall và peak throughput |
| Source health | CPU/IOPS/connection/transaction log retention khi copy và đồng bộ |
| Parity | Table row counts, checksum/sample queries, dữ liệu bị skip/conflict |
| Synchronization lag | Latency trong giờ cao điểm, không chỉ khi không có giao dịch |
| Destination writes | Không cho workload khác ghi vào đối tượng đang được DTS migration quản lý |
| Cutover | Freeze writes, drain jobs, wait catch-up, switch writer, disable/terminate task đúng thời điểm |
| Recovery | Backup/PITR, khả năng roll-forward/rollback, reconciliations khi đã có writes tại đích |

**Cảnh báo quan trọng:** DTS task có thể ghi đè hoặc xung đột dữ liệu tại destination nếu ứng dụng khác ghi vào cùng objects. Sau khi chuyển writer, theo hướng dẫn sản phẩm phải dừng/giải phóng task hoặc thu hồi quyền ghi của DTS tại thời điểm phù hợp; không để một task cũ tự chạy lại rồi tác động dữ liệu mới của production.

### 9.3. Di chuyển object/file với OSS, NAS và Data Online Migration

- **OSS** dùng cho object data như ảnh, PDF, logs, archives. Các lựa chọn gồm `ossutil`, Data Online Migration và offline transport cho khối lượng rất lớn/tốc độ mạng thấp.
- **Data Online Migration** hỗ trợ nhiều nguồn object storage bên ngoài và một số nguồn file, chuyển dữ liệu vào Alibaba Cloud OSS. Có thể cấu hình hạn chế tốc độ, theo dõi tiến trình và cần kiểm tra metadata/permission/overwrite policy.
- **Data Transport** offline phù hợp với nguồn hàng chục TB đến PB khi giới hạn Internet; phải tính shipping, compliance, bảo mật và vòng đời dữ liệu.
- **NAS** phù hợp khi ứng dụng kỳ vọng file system semantics, permission, locking/rename. **Không** đổi trực tiếp một mount POSIX thành OSS API khi code chưa được điều chỉnh.

Quy trình object preloading:

1. Inventory bucket/path, object count, bytes, file sizes, metadata, ACL, encryption, versioning và retention/legal hold.
2. Chuẩn bị OSS bucket đích, quyền RAM, encryption, region và network endpoint.
3. Chạy full copy với throttling phù hợp để không làm nghẽn nguồn.
4. Lặp delta copy/reconciliation cho file mới/thay đổi, ghi log transfer errors.
5. Verify object counts, total bytes, checksums hoặc sample reads với metadata source.
6. Chuyển ứng dụng sang đích đúng SDK endpoint, ACL/content type, presigned URLs và path scheme.
7. Chỉ ngừng/xóa nguồn sau khi kiểm chứng ứng dụng, backup và thời gian giữ dữ liệu.

### 9.4. Mapping công cụ theo use case

| Source/workload | Đích đề xuất | Công cụ/chiến thuật | Gate |
| --- | --- | --- | --- |
| VM Java legacy | ECS | SMC full + incremental + test image | Boot, disk, OS/JVM, network và app pass |
| Java container-ready | ACK hoặc SAE theo yêu cầu | CI/CD, ACR, manifests, readiness probes | Rollout, logs, integration và SLO pass |
| MySQL tự quản | RDS MySQL | DTS schema/full/incremental nếu combo được hỗ trợ | Data parity, lag, backup, writer plan |
| Dữ liệu object | OSS | Data Online Migration/ossutil/offline | Object counts, checksums, metadata và permissions |
| Shared identity | Hybrid auth bridge/SSO | VPN/Express Connect, certs, federation | Authentication từ cả hai phía |
| Queue/event | Managed message service phù hợp | Versioned contract, producer/consumer handoff | Không mất/nhân đôi business effects |
| Load balancing | ALB/SLB, DNS | Shadow path, weight/cutover và drain | Health, TLS, failback path |
| Hạ tầng nền tảng | VPC/RAM/RDS/ACK/OSS | ROS/Terraform và security approvals | Tái tạo được config và có audit |

Các công cụ là **định hướng**, không phải cam kết mọi source/engine/version/region đều được hỗ trợ. Verify đúng product docs trước khi mua/tạo migration task.

## 10. Tách giai đoạn preload với cutover

### 10.1. Dữ liệu có thể copy sớm, quyền ghi chỉ chuyển khi đã sẵn sàng

~~~mermaid
sequenceDiagram
    participant Source as Source on-prem
    participant Tool as SMC / DTS / OSS task
    participant Target as Alibaba Cloud target
    participant User as App/users
    participant Lead as Wave commander
    Lead->>Tool: Start precheck + full migration
    Source-->>Tool: Initial dataset
    Tool-->>Target: Full load
    User->>Source: Continue requests and writes
    Source-->>Tool: Incremental changes
    Tool-->>Target: Apply deltas
    Lead->>Target: Test target in isolation
    Lead->>Source: Freeze/drain writes in cutover window
    Tool-->>Target: Final catch-up
    Lead->>Target: Data parity + app readiness check
    Lead->>User: Switch writer / ALB / DNS
    User->>Target: Production operations
    Lead->>Target: Observe SLO and close migration task safely
~~~

Đây là **mẫu điều phối**, không phải API chung cho ba công cụ. Một số đối tượng file không hỗ trợ CDC liên tục; cần delta-scan hoặc khoảng dừng ghi để bảo đảm parity. Source of truth phải được chỉ định cụ thể theo thời điểm.

### 10.2. Bảng chuyển quyền ghi

| Thành phần | Writer trước | Điểm chuyển | Writer sau |
| --- | --- | --- | --- |
| `orders-db` | MySQL on-prem | Freeze/drain → DTS catch-up → xác minh → cấu hình JDBC | ApsaraDB RDS |
| `invoice-files` | NAS/object store cũ | Manifest parity + freeze file writes | OSS/NAS mới |
| `order-events` | Broker cũ | Drain/stop producers, switch routes/consumers | Broker mới |
| `orders-api` | VM Java cũ | ALB/DNS/ingress switch theo approved plan | ECS/ACK/SAE mới |
| `identity-core` | LDAP cũ | Có thể chưa chuyển writer | Hybrid auth bridge |

Đặc biệt với DB, **không bật dual writers** nếu chưa có cơ chế multi-master, conflict resolution và reconciliation được kiểm chứng. Một wave có thể chạy workload ở hai địa điểm, nhưng chỉ một nguồn ghi chính cho một domain dữ liệu nếu business contract yêu cầu.

### 10.3. Connection draining và DNS

- DNS TTL giảm trước cutover chỉ là một trợ giúp; client cache/JVM DNS cache và connection pools có thể giữ endpoint cũ.
- Với ALB/SLB, kiểm tra listener/target group, session affinity, connection draining, long-lived requests và health checks.
- Đóng ghi cần bao gồm background jobs, consumers, cron tasks và third-party integrations, không chỉ request từ web.
- Khi đổi JDBC URL, xác nhận TLS truststore, DB user, connection pool, retry/idempotency và timeout.
- Dịch vụ đối tác whitelist IP cần duyệt egress IP mới **trước cutover** và cả đường failback.

## 11. Wave charter và phân vai vận hành

### 11.1. Wave charter nội bộ mẫu

~~~yaml
# Đây là schema quản lý wave tự thiết kế, không phải YAML SMC/DTS/ROS.
wave_id: W4-orders-cutover
program: commerce-to-alibaba
status: planned
target_region: ap-southeast-1
cutover_window:
  starts_at: "2026-12-12T16:00:00Z"
  ends_at: "2026-12-12T19:00:00Z"
  timezone: "UTC"
change_ticket: CHG-EXAMPLE-104

scope:
  groups: [G4-orders-data, G5-orders-runtime]
  workloads: [orders-api, orders-db, invoice-files, order-events]
  excluded: [reporting-job, legacy-identity-directory]

prerequisites:
  - network-hybrid-validated
  - identity-bridge-validated
  - dts-full-and-incremental-running
  - invoice-data-preload-verified
  - backup-pitr-and-restore-drill-passed

constraints:
  db_writers_max: 1
  maximum_data_loss_seconds: 60
  maximum_business_downtime_minutes: 45
  concurrent_db_cutovers: 1
  cutover_owner: platform-lead

sequence:
  - freeze-orders-writes
  - drain-jobs-and-event-producers
  - wait-dts-catchup
  - verify-data-parity
  - switch-database-writer-and-secrets
  - redirect-application-and-event-contract
  - switch-alb-dns
  - run-business-smoke-tests

exit_gates:
  - no-double-writers
  - db-and-files-parity-accepted
  - orders-create-read-invoice-passed
  - p95-and-5xx-within-slo
  - security-and-operations-approval

owners:
  dba: data-platform
  application: commerce-orders
  networking: platform-network
  security: platform-security
  business: commerce-operations
rollback_plan_ref: INTERNAL_ROLLBACK_RUNBOOK
evidence_ref: INTERNAL_WAVE_REPORT
~~~

Mốc `2026-12-12T16:00:00Z` tương ứng **23:00 ngày 12/12 theo Việt Nam (UTC+7)** hoặc **00:00 ngày 13/12 theo UTC+8**. Cần ghi timezone rõ khi thông báo lịch trực vận hành, tránh nhầm đêm giữa hai ngày.

### 11.2. RACI và sự phụ thuộc vào con người

| Vai trò | Trước wave | Khi cutover | Sau wave |
| --- | --- | --- | --- |
| Wave commander | Chốt phạm vi, họp go/no-go | Điều phối từng bước, pause/rollback decision | Ký biên bản, theo dõi incident |
| Network owner | VPC, VPN, Express Connect, SG, DNS | Route/ALB/DNS cutover/failback | Giám sát hybrid path còn tồn |
| DBA/data owner | DTS, PITR, parity, schema compatibility | Freeze writer, catch-up, switch RDS | Kiểm tra counts/lag/constraints |
| App owner | Java config, release, dependency review | Chuyển runtime/traffic, smoke tests | Theo dõi business/error/latency |
| Security | IAM/RAM, TLS, audit, data location | Kiểm tra changes/exposure | Retention và compliance proof |
| Business approver | Chấp nhận RPO/RTO và window | Quyết định tiếp tục hay no-go | Ký nghiệm thu nghiệp vụ |
| FinOps/operations | Dự toán dual-run | Theo dõi billing/network use | Cleanup, tối ưu chi phí |

Không lên lịch hai production cutovers cùng sử dụng toàn bộ DBA/network team trong cùng cửa sổ. Cần năng lực ứng phó incident ngoài kế hoạch, không sử dụng 100% người trực trên giấy.

## 12. Go/no-go, nghiệm thu và rollback của wave

### 12.1. Entry gates

Trước cutover production cần:

1. Dependency graph và asset inventory được owner xác nhận, gồm những edge chưa quan sát đủ.
2. Network hybrid có DNS/TLS/latency/throughput đạt kiểm thử thực tế, không chỉ ping.
3. Target VPC/SG/RAM/KMS, quota, backup/PITR, monitoring và DR đã sẵn.
4. SMC/DTS/OSS migration tasks đạt trạng thái yêu cầu, data parity và lag trong ngưỡng.
5. Contract, schema, Java runtime, image/library, certificates và secret versions phù hợp.
6. Có kế hoạch **freeze writes, switch writer và tránh split brain**.
7. Smoke/integration tests, business acceptance tests và rehearsal có bằng chứng.
8. Đúng người và giờ trực; business owner, security, vendor approvals đã có.
9. Không xung đột với release freeze, financial closing, campaign hoặc incident nghiêm trọng.
10. RTO/RPO, rollback, point-of-no-simple-return và communication plan được chấp nhận.

### 12.2. Runbook cutover

~~~text
[ ] Xác nhận thời điểm theo UTC và giờ địa phương, đủ nhân sự
[ ] Ghi change ticket, wave ID, target IDs và current health
[ ] Freeze config changes ngoài phạm vi wave
[ ] Drain web requests, jobs, queue producers/consumers phù hợp
[ ] Freeze database/file writes tại nguồn
[ ] Verify DTS lag == 0 hoặc ngưỡng chấp nhận và dữ liệu nhất quán
[ ] Verify OSS/NAS delta copy, checksum/metadata
[ ] Switch primary writer/DB endpoints và ứng dụng
[ ] Update ALB/DNS/ingress route hoặc traffic weights
[ ] Smoke test login, browse, order create/read, invoice, events
[ ] Kiểm tra p95, 5xx, DB pool, queue lag, auth errors, logs
[ ] Ghi quyết định accept / hold / rollback và người phê duyệt
[ ] Duy trì observation window và source retention theo policy
~~~

### 12.3. Exit gates

| Lớp | Bằng chứng nghiệm thu | Nếu không đạt |
| --- | --- | --- |
| Compute/network | ECS/ACK Ready, route/DNS/ALB khỏe, TLS đúng | Hold wave, điều tra/hạ traffic |
| Database/data | RDS schema, counts, checkpoint, backup, no double writer | Không declare complete; data runbook |
| Files/events | OSS/NAS integrity, queue replay/idempotency | Reconcile trước mở full traffic |
| Application | Spring Boot health + order/invoice/payment sandbox | Fail business gate, dừng rollout |
| SLO | 5xx, p95/p99, availability và queue delay trong ngưỡng | Rollback hoặc roll-forward theo quyết định |
| Security | RAM/SG, secrets, KMS, audit/data residency pass | Không ký production acceptance |
| Operations | Monitoring, alert routing, owner/runbook cập nhật | Giữ wave ở observation |
| Budget | Temporary resources, data transfer, dual-run dưới cap | Tạo exception/điều chỉnh được phê duyệt |
| Business | Chủ nghiệp vụ xác nhận giao dịch | Không decommission nguồn |

### 12.4. Điểm không thể rollback đơn giản

Trước khi destination nhận writes, việc trả traffic về nguồn có thể tương đối đơn giản nếu nguồn còn là writer và không có in-flight changes. **Sau khi target nhận giao dịch mới**, đổi DNS về source không đồng bộ sẽ làm mất hoặc chia tách giao dịch.

Bởi vậy nên ghi rõ:

- **Trước writer switch:** abort wave, app tiếp tục dùng source; kiểm tra jobs/requests đang chạy.
- **Sau writer switch nhưng chưa có writes:** Có thể failback khi đã xác nhận nguồn vẫn hợp lệ và không có transaction mới.
- **Sau target writes:** Cần reverse data migration có hỗ trợ, business reconciliation/compensation hoặc **roll forward ở target**. Không tạo hai writers theo phản xạ.
- **Không có rollback dữ liệu khả thi trong RTO:** Đây là hard risk; thay đổi thiết kế hoặc hạn chế cutover cho tới khi có biện pháp.

SMC/DTS không tự biến migration một chiều thành phương án rollback an toàn cho mọi nguồn.

## 13. Ước lượng thời gian, tài nguyên và ngân sách

### 13.1. Critical path và concurrency

~~~text
wave_duration =
    preparation + prerequisite_tasks + migration_execution
  + verification + cutover + observation

critical_path = longest path through precedence-dependent tasks
~~~

Nhiều task preload/test có thể chạy song song, nhưng các **DB cutovers** có thể bị giới hạn bởi 2 DBAs, mỗi cutover cần 2 người. Vì vậy, dù nhiều database đã preload xong, kế hoạch vẫn có thể chỉ cho **1 DB cutover đồng thời**. Đây là ràng buộc năng lực, không phải dependency runtime.

### 13.2. Ước lượng data transfer

Ví dụ 500 GB dữ liệu qua liên kết có **100 Mb/s throughput thực tế**:

~~~text
500 GB * 8 = 4,000 Gb
100 Mb/s = 0.1 Gb/s
4,000 Gb / 0.1 Gb/s = 40,000 seconds ≈ 11.1 hours
~~~

Đây là **giới hạn lý thuyết theo đơn vị thập phân** nếu duy trì đúng 100 Mb/s, không bao gồm source read speed, target write capacity, encryption, packet overhead, throttling, metadata, retry, file count, DB constraints. Data copy có thể chiếm nhiều ngày trong thực tế. Với incremental dữ liệu thay đổi 35 GB/ngày, throughput thực phải vượt tốc độ sinh dữ liệu trong peak để backlog giảm trước cutover.

### 13.3. Chấm điểm candidate nhưng tôn trọng hard constraints

| Tiêu chí (điểm 1–5) | Điểm cao nghĩa là | Trọng số minh họa |
| --- | --- | ---: |
| Business value | Nhiều giá trị khi di chuyển | 20% |
| Technical readiness | IaC, runtime, test, owner đầy đủ | 20% |
| Dependency simplicity | Ít phụ thuộc hoặc bridge được duyệt | 20% |
| Risk/rollback safety | Blast radius nhỏ, failback có kiểm chứng | 20% |
| Data readiness | Full copy/lag/parity đạt | 10% |
| Team/window availability | Đủ nhân sự và cửa sổ | 10% |

~~~text
score = 0.20*value + 0.20*readiness + 0.20*simplicity
      + 0.20*safety + 0.10*data + 0.10*capacity
~~~

**Hãy lọc các hard blockers trước khi xếp score.** Một app được 4,8/5 vẫn không được di chuyển nếu thiếu quyền pháp lý xử lý dữ liệu, RDS không có PITR, hoặc vendor chưa duyệt IP.

### 13.4. TCO của giai đoạn hybrid

~~~text
wave_migration_cost =
    target_compute_storage_and_licenses
  + source_parallel_run_cost
  + transfer_and_migration_task_cost
  + VPN_ExpressConnect_or_CEN_cost
  + backup_restore_test_cost
  + observability_and_security_cost
  + contingency
~~~

Đây là **cost model nội bộ**, không phải bảng giá Alibaba Cloud. Đánh giá khoản phí ECS/RDS/NAS/OSS, transfer data, SMC-created ECS, DTS instance/traffic, VPC connectivity, snapshots và test environment. Gắn owner/cost center/wave tag khi resource hỗ trợ và kiểm tra hóa đơn, không ngắt bridge trước khi mọi consumer đã chuyển.

## 14. Governance, bảo mật và lưu trú dữ liệu

- **Data residency và pháp lý:** Region đích, dữ liệu cá nhân, encryption, quy định đối tác và cross-border transfer phải được phê duyệt trước khi copy.
- **IAM/RAM/STS:** Service roles chỉ có quyền theo task, phân biệt operator, approver, backup, rollback và billing. Không đặt AccessKey vào runbook/Git hoặc logs.
- **KMS/secrets:** Kiểm tra key ở target, TLS cert, Spring Boot config, DB credentials, secret rotation và quyền decrypt trong DR.
- **Network:** CIDR không overlap, least-privilege Security Group, route đúng, private endpoints khi có thể, hạn chế public DB để đẩy nhanh migration.
- **Audit/monitoring:** ActionTrail, SLS/ARMS/CloudMonitor, event logs, migration task IDs, target resource IDs, approval records.
- **Vendor dependencies:** License servers, egress allowlists, partner APIs, SSL/TLS trust, data-processing agreements.
- **Shared services:** Auth, DNS, logging, corporate proxy không được ngắt khi còn legacy consumers; giữ bridge có owner và ngày review.
- **Data protection:** Backup/PITR và restore drill phải sẵn trước writer cutover; không coi full copy là backup đầy đủ.

## 15. Giám sát từng wave qua dữ liệu thực

| Tầng | Các tín hiệu nên theo dõi |
| --- | --- |
| Migration engine | SMC/DTS/OSS task status, full progress, incremental lag, retries, error events |
| Network | VPN/Express Connect RTT, packet loss, bandwidth, route, connection resets |
| Compute | ECS/ACK Ready, CPU, memory, IOPS, container restarts, autoscaling |
| Database | RDS connections, latency, binlog lag, locks, errors, backup/PITR |
| Application | Java/Spring logs, traces, HTTP 5xx, p95/p99, thread/connection pools |
| Business | Tạo đơn, xem giỏ, xuất hóa đơn, payment sandbox, invoice/report parity |
| Identity | Auth failures, SSO sessions, secret/cert validity, permissions |
| Cost | Dual-run, egress, DTS, storage, test infrastructure, cleanup backlog |

**Không dùng mỗi health endpoint để quyết định thành công.** Một `/actuator/health` báo 200 vẫn có thể che lỗi order event, hóa đơn không tải được hoặc một cron job cuối ngày không còn truy cập được database.

Một release/wave marker nên có: `wave_id`, `change_ticket`, `source_target_id_map`, `timestamp`, `writer_switch_time`, `data_cutoff`, `release_id`, `rollback_decision`. Không đưa user ID/request ID tùy ý vào metric labels với cardinality quá lớn.

## 16. Các lỗi thường gặp và runbook

| Hiện tượng | Dependency bị bỏ sót | Phản ứng |
| --- | --- | --- |
| ECS boot nhưng login lỗi | Identity bridge, DNS, trust/cert | Hold, kiểm tra LDAP/SSO/TLS |
| Java app chậm hơn nhiều | DB nằm khác site, quá nhiều round-trips | Trace/RTT, co-locate hoặc bridge tối ưu |
| DTS full done nhưng thiếu orders mới | Không bật incremental trong cùng task | Không chuyển writer; sửa migration plan |
| RDS schema mismatch | Engine/collation/DDL/SQL mode khác | Compatibility tests, migration và restore plan |
| Consumer tiếp tục ghi queue cũ | Producer/consumer handoff thiếu | Pause/reconcile, idempotent replay |
| OSS file đủ số lượng nhưng lỗi đọc | ACL/KMS/metadata/path semantics sai | Kiểm tra checksum, permissions, SDK endpoints |
| Partner 403 sau đổi IP | Egress allowlist chưa duyệt | Tạm giữ path hợp lệ, vendor approval |
| Một số clients vẫn truy cập nguồn | DNS TTL/cache/connection pinning | Logs hai site, drain và compatibility |
| SMC target thiếu disk/không boot | Disk/OS/driver compat thiếu | Kiểm tra snapshot/image và preflight |
| Reporting thất bại sau ngắt VPN | Cross-wave dependency chưa đóng | Khôi phục bridge, cập nhật graph |
| Wave vượt ngân sách | Dual-run, DTS, traffic, NAT/ALB | Cost review, cleanup và exception |
| Failback DNS sau target writes | Không có reverse data plan | Không rollback mù; reconcile hoặc roll-forward |

**Runbook khi go/no-go bị chặn:** Ghi blocker và owner, giữ source serving, tiếp tục incremental nếu an toàn, sửa prerequisite, kiểm tra lại data freshness và hoãn window có thông báo rõ. Không làm green dashboard bằng cách bỏ kiểm tra.

**Runbook khi outage trong cutover:** Tạm dừng thay đổi tiếp, chốt writer hiện tại, kiểm tra đã qua `point-of-no-simple-return` chưa, xử lý tầng network/data/app, quyết định rollback có giữ dữ liệu hoặc roll-forward, dùng business smoke test/SLO để xác nhận, ghi incident/postmortem và cập nhật dependency graph.

## 17. Bài thực hành lập migration wave cho hệ thống Java

### 17.1. Đề bài

Lập kế hoạch di chuyển 10 thành phần giả lập từ data center lên Alibaba Cloud:

| ID | Workload | Dependency | Ràng buộc |
| --- | --- | --- | --- |
| A | `identity-core` | LDAP/directory cũ | Duy trì hybrid cho cả cloud và on-prem |
| B | `web-portal` | A, C, D, J | Downtime tối đa 30 phút |
| C | `catalog-api` | E, A | Cho phép cache/read-only hybrid tạm |
| D | `orders-api` | F, G, H, A | Critical, không cho cross-site DB trong prod |
| E | `catalog-db` | Network/data prerequisites | Có thể preload trước |
| F | `orders-db` | DTS full+incremental, 800 GB | RPO nghiêm, DBA approval |
| G | `invoice-files` | DB metadata và app | 900 GB, verify checksum/ACL |
| H | `order-events` | Producer/consumer | Không tạo duplicate business effects |
| I | `reporting-job` | F, auth | Không chuyển ngày chốt sổ |
| J | `payment-adapter` | External partner whitelist | Cần vendor approval và TLS |

Giả định nhân lực: 2 DBAs, 1 network engineer, 3 app engineers, 1 security reviewer. Một production cutover tối đa 3 giờ. Đã có khả năng tạo VPN hoặc Express Connect nhưng phải kiểm thử latency và throughput trước.

### 17.2. Nhiệm vụ

1. Thiết kế **inventory** có workload ID, owner, target runtime, region, data size, criticality và source/target IDs.
2. Vẽ đồ thị `A DEPENDS_ON B` có chiều; gắn hard/soft/external, evidence và latency/consistency budgets.
3. Tách runtime graph khỏi prerequisite task graph; bảo đảm landing zone/network/identity là hard gate trước app cutovers.
4. Phát hiện SCC hoặc co-migration groups; giải thích tại sao orders-api và writer của orders-db cần cùng cutover window dù database preload sớm.
5. Chọn một pilot, ít nhất ba waves production và một wave retirement, kèm ngày giả lập, owner và giới hạn song song.
6. Chọn SMC/DTS/Data Online Migration/ROS/ACK/ECS theo workload, nêu giới hạn quan trọng của từng công cụ.
7. Viết một wave charter YAML, entry/exit gates, cutover checklist và rollback plan.
8. Ước lượng 500 GB qua 100 Mb/s, giải thích tại sao tính toán lý thuyết khác thực tế.
9. Đánh giá reporting-job ở nguồn sau khi RDS chuyển: cần bridge nào và khi nào được đóng?
10. Thử tình huống vendor chưa approve IP mới; xem nó là hard blocker hay có phương án compatibility hợp lệ.
11. Lập dashboard DTS/SMC/OSS progress, DB lag, p95/5xx, order business tests, hybrid RTT và cost.
12. Mô phỏng việc target đã nhận writes mới và DNS rollback về nguồn; nêu nguy cơ mất giao dịch và hướng sửa.
13. Đặt điều kiện xóa VM/DB/NAS cũ và chấm dứt VPN/CEN bridge, có retention/backup phê duyệt.

### 17.3. Ma trận kiểm thử kế hoạch

| Test | Tình huống | Kết quả phải có |
| --- | --- | --- |
| T01 | C phụ thuộc A nhưng hybrid đạt SLO | Không ép co-migrate khi bridge có bằng chứng |
| T02 | D gọi F nhưng cross-site bị cấm | Writer cutover F và D cùng cửa sổ |
| T03 | DTS lag còn vượt RPO | Hold wave, không flip writer |
| T04 | J thiếu vendor whitelist | Không cutover J/B nếu chưa có đường hợp lệ |
| T05 | SMC VM boot lỗi | Không coi task full completed là workload ready |
| T06 | OSS object count đúng, ACL sai | Không đóng data wave |
| T07 | SCC lớn quá 3 giờ | Refactor/compatibility task trước khi chạy |
| T08 | 2 DB cutovers cần cả 2 DBAs | Chỉ 1 cutover DB đồng thời |
| T09 | I vẫn gọi RDS mới từ on-prem | Giữ hybrid bridge, test query |
| T10 | Target đã có orders mới, rollback DNS | Không làm split-brain; reconciliation/roll-forward |
| T11 | Business checkout lỗi nhưng health xanh | Fail exit gate |
| T12 | Source còn consumer | Không decommission hoặc ngắt link |
| T13 | Region vi phạm data residency | Hard blocked dù score cao |
| T14 | Wave cost vượt cap | Có owner/phê duyệt/giải pháp hợp lý |
| T15 | Đồng hồ cutover ở UTC+7 và UTC+8 | Một timeline chuẩn với offset rõ |

### 17.4. Tiêu chí nghiệm thu

- Inventory/graph có **hướng dependency, confidence và nguồn chứng cứ**, bao gồm dependency chưa quan sát đủ.
- Sau xử lý SCC/bridge, tạo được **DAG prerequisite** và topological wave order đúng chiều.
- Mỗi wave có scope, move group, owner, lịch, hard constraints, hybrid edges, ngân sách và entry/exit gates.
- Có kế hoạch preload/incremental/data parity tách biệt cutover, tránh hai writers.
- Có pilot và rehearsal, smoke tests nghiệp vụ, p95/error budgets và monitoring.
- Có rollback **phân biệt trước/sau đích nhận dữ liệu mới** và người phê duyệt.
- Có capacity leveling cho DBA/network/team, không dồn tất cả production cùng giờ.
- Có bảng cross-wave dependencies và điều kiện tắt bridge/decommission nguồn.
- Có compliance/RAM/TLS/KMS, data residency và giới hạn tool/version được kiểm tra.

## 18. Những sai lầm cần tránh

1. Chia wave theo số VM thay vì phụ thuộc nghiệp vụ.
2. Coi mọi runtime edge là hard migration precedence, không kiểm tra khả năng hybrid.
3. Thấy không có trace rồi kết luận không có dependency.
4. Đảo sai chiều `DEPENDS_ON` khi tạo task graph.
5. Bỏ qua vòng phụ thuộc/SCC rồi ép xếp lịch tuyến tính.
6. Đưa nhóm SCC quá lớn vào cửa sổ không đủ dài.
7. Chuyển Java app trước database mà không đo độ trễ xuyên site.
8. Ngắt shared identity/VPN khi còn consumer ở data center.
9. Dùng SMC thay database-aware backup/DTS cho dữ liệu transaction.
10. Chạy DTS full-only dù nguồn vẫn tiếp tục nhận writes.
11. Cho app viết cùng lúc hai DB mà chưa có conflict design.
12. Coi copy completed đồng nghĩa row/checksum parity.
13. Dùng OSS như NAS mà không sửa filesystem semantics.
14. Quên vendor IP allowlist/TLS/secret rotation.
15. Tính lịch chỉ theo thời gian copy, quên test/approval/cutover.
16. Không có RPO/RTO, backup restore drill và go/no-go gate.
17. Không dự toán dual-run/transfer/cross-region traffic.
18. Ngắt bridge quá sớm để tối ưu chi phí.
19. Rollback DNS khi target đã có data mới nhưng không chuyển dữ liệu ngược.
20. Ký nghiệm thu chỉ bằng health endpoint, không kiểm tra business flow.
21. Không version dependency graph và wave charter.
22. Không xác minh quota, region, data residency và engine compatibility.
23. Xóa nguồn sớm khi thiếu observation/backup/retention approval.
24. Dùng score cao để bỏ qua hard blockers về pháp lý hoặc security.

## 19. Tài liệu Alibaba Cloud tham khảo

Các liên kết dùng để kiểm chứng theo **region, engine version, account, quota và thời điểm** trước khi triển khai:

- [SMC — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines): nguồn server, full/incremental migration và workflow.
- [SMC — Incremental server migration](https://www.alibabacloud.com/help/en/smc/use-cases/migrate-incremental-data-from-a-source-server): migration với delta synchronization.
- [SMC — Quick start](https://www.alibabacloud.com/help/en/smc/user-guide/quick-start): cấu hình source, permissions, ECS/snapshot.
- [DTS — What is DTS](https://www.alibabacloud.com/help/en/dts/product-overview/what-is-dts): data migration, full/incremental và sync.
- [DTS — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios): tương thích engine và migration types.
- [DTS — Configure migration](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task): precheck, schema/full/incremental, destination-write warnings.
- [DTS — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task): switchover và đóng task.
- [DTS — Migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues): destination writes, conflict, lag và troubleshooting.
- [VPC — Connect to a data center or another cloud](https://www.alibabacloud.com/help/en/vpc/connect-vpc-to-local-idc-office-terminal-other-cloud): VPN/Express Connect và hybrid network.
- [VPC — Network planning](https://www.alibabacloud.com/help/en/vpc/vpc-network-planning): CIDR planning, connectivity, VPC/CEN.
- [VPN Gateway — Connect data center to VPC](https://www.alibabacloud.com/help/en/dts/connect-a-data-center-to-a-vpc-using-ipsec-vpn): đường IPsec và DTS path.
- [OSS — Data migration overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-migration-overview): ossutil, online/offline migration.
- [Data Online Migration — Implementation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/migrate-data-to-oss): paths, permissions, overwrite và throttling.
- [Data Transport — Offline migration FAQ](https://www.alibabacloud.com/help/en/data-transport/support/faq-about-data-migration): dữ liệu lớn và giới hạn băng thông.
