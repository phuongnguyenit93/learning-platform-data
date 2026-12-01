# Quản lý tài nguyên dùng chung và ranh giới quyền sở hữu

Một **Internal Developer Platform (IDP)** có thể cho phép developer tạo dịch vụ, cấp tài nguyên và triển khai chỉ qua vài lựa chọn trong portal. Tuy nhiên, những lựa chọn “tạo queue”, “kết nối database” hoặc “sử dụng Redis” không nhất thiết tương ứng với **một hạ tầng vật lý dành riêng cho một dịch vụ**. Một cụm PostgreSQL có thể phục vụ nhiều database logic, một message broker có thể phục vụ nhiều topic, một cluster Kubernetes có thể chạy hàng trăm workload và một API gateway có thể định tuyến yêu cầu cho nhiều team.

Tài nguyên dùng chung giúp tận dụng công suất, giảm chi phí và tập trung vận hành. Nhưng nó cũng làm xuất hiện những câu hỏi khó hơn nhiều so với “resource có owner nào?”:

- Ai chịu trách nhiệm khi **hạ tầng dùng chung** bị lỗi?
- Ai có quyền tạo **resource logic** hoặc **binding** trên hạ tầng đó?
- Một nhóm được đọc dữ liệu hoặc làm ảnh hưởng nhóm khác tới mức nào?
- Ai chịu chi phí của công suất dùng chung và lưu lượng từng consumer?
- Khi một service bị **retired**, nền tảng có được xóa broker hoặc database cluster không?
- Nếu cần nâng version, đổi region hoặc thay nhà cung cấp, ai phê duyệt và phải thông báo cho những consumer nào?

Bài này thuộc chương **Mô hình tài nguyên** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Trong hướng tiếp cận IDP như một **sản phẩm nội bộ**, platform team cung cấp service catalog, template, self-service API, golden path và guardrail để developer tự phục vụ mà không cần biết toàn bộ chi tiết hạ tầng. Việc quản lý shared resource phải trở thành **một phần của mô hình sản phẩm, quan hệ và chính sách**, chứ không phải một bảng tính các nhóm đang dùng chung tài nguyên.

Các tên thực thể, API, YAML và policy sau đây là **thiết kế minh họa** để học cách suy luận; không phải schema được chuẩn hóa cho tất cả các IDP hoặc cấu hình có thể áp dụng nguyên xi lên cloud/Kubernetes.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **shared infrastructure**, **shared platform product**, **logical resource**, **resource instance** và **consumer binding**.
2. Phân công đúng **accountable owner**, **operator**, **data owner**, **consumer owner**, **support team** và **người có quyền thay đổi**.
3. Biểu diễn quan hệ sử dụng nhiều-nhiều trong service catalog mà không đánh đồng owner với người sử dụng.
4. Xác định ranh giới **tenant, environment, identity, network, data và quota** cho tài nguyên dùng chung.
5. Thiết kế API tự phục vụ để xin quyền sử dụng, thay đổi và thu hồi binding theo điều kiện.
6. Áp dụng chính sách ngăn truy cập xuyên tenant, vượt quota, thay đổi gây ảnh hưởng dây chuyền và xóa nhầm tài nguyên dùng chung.
7. Xây dựng quy trình change management, version upgrade, incident response, cost allocation và migration.
8. Kiểm thử tính cô lập, điều kiện sẵn sàng, tác động của thay đổi và chất lượng trải nghiệm developer.

## 2. Tình huống xuyên suốt: nền tảng đặt chỗ và thông báo

Giả sử hệ thống <code>rental-core</code> có ba service:

- <code>booking</code>: tạo, sửa và xác nhận đơn đặt chỗ; owner là <code>team-rentals</code>.
- <code>notification</code>: gửi thông báo qua email/push; owner là <code>team-messaging</code>.
- <code>reporting</code>: phân tích dữ liệu theo lịch; owner là <code>team-analytics</code>.

Cả ba được triển khai ở production. Đội platform vận hành một **message broker managed** dùng chung. <code>booking</code> phát sự kiện <code>BookingConfirmed</code>; <code>notification</code> và <code>reporting</code> nhận sự kiện cho mục đích riêng.

~~~mermaid
flowchart TD
    PLAT["Platform team: operator của broker"] --> BROKER["Shared broker instance: event-prod"]
    BOOK["Service: booking / team-rentals"] --> TOPIC["Logical topic: booking-confirmed"]
    TOPIC --> BROKER
    BOOK --> PUB["Producer binding"]
    PUB --> TOPIC
    TOPIC --> SUB1["Consumer binding: notification"]
    TOPIC --> SUB2["Consumer binding: reporting"]
    SUB1 --> NOTI["Service: notification / team-messaging"]
    SUB2 --> REP["Service: reporting / team-analytics"]
~~~

Đây là một mô hình **chia sẻ hạ tầng nhưng không chia sẻ trách nhiệm nghiệp vụ như nhau**:

- Platform team vận hành broker, đảm bảo capacity, nâng cấp, giám sát và đường hỗ trợ hạ tầng.
- Team rentals chịu trách nhiệm **hợp đồng sự kiện** và những thay đổi đối với topic do họ sở hữu.
- Team messaging và analytics sở hữu consumer của mình, xử lý retry, idempotency, xử lý dữ liệu và giám sát các luồng tiêu thụ.
- Bộ phận quản trị dữ liệu có thể thiết lập quy tắc về classification, retention và những consumer được phép nhận nội dung sự kiện.

Nếu broker lỗi, platform team xử lý hệ thống chung. Nếu payload <code>BookingConfirmed</code> sai semantics, owner của nguồn sự kiện cần tham gia giải quyết. Nếu reporting xử lý sự kiện chậm và đầy backlog, reporting team xử lý consumer của mình, trừ khi nguyên nhân là lỗi hệ thống dùng chung.

## 3. Những kiểu “dùng chung” thường gặp

Không phải mọi tài nguyên được gọi là shared đều có cấu trúc giống nhau.

| Kiểu chia sẻ | Ví dụ | Đơn vị cô lập thông dụng | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| **Shared compute** | Cluster Kubernetes phục vụ nhiều namespace | Namespace, workload identity, network policy, node pool | Noisy neighbor, rò rỉ quyền, thiếu capacity |
| **Shared data platform** | PostgreSQL server hoặc database cluster | Database/schema/role, đôi khi instance riêng | Truy cập chéo, contention, backup/restore không tách |
| **Shared messaging** | Kafka-like broker, managed queue service | Topic/queue, consumer group, ACL | ACL sai, backlog, retention, event contract |
| **Shared cache** | Redis cluster dùng chung | Namespace/key prefix, database logic hoặc instance | Key collision, eviction, memory exhaustion, dữ liệu lẫn |
| **Shared ingress** | API gateway hoặc ingress controller | Route/hostname, cert, policy | Route conflict, giới hạn request, thay đổi TLS |
| **Shared observability** | Logging, tracing, metrics backend | Tenant/project, index, access filter | Thông tin nhạy cảm trong log, retention, query quá tải |
| **Shared identity/secrets** | Identity provider, secrets manager | Principal, path, role, scope | Lộ credential, cấp quyền quá rộng |
| **Shared network/platform** | VPC, DNS, service mesh, NAT | Policy/routing boundary | Ảnh hưởng chéo, chi phí, điểm lỗi chung |

Một broker nhiều tenant vẫn có thể cung cấp **topic logic riêng**. Một database server chia sẻ không có nghĩa hai service được dùng cùng database/schema; điều đó tùy theo yêu cầu dữ liệu và chính sách cô lập. Nên mô tả **mức chia sẻ cụ thể** thay vì chỉ gắn nhãn <code>shared=true</code>.

### 3.1. Bốn tầng thực thể cần tách

1. **Platform product:** năng lực được công bố cho developer, ví dụ <code>Messaging Standard</code>.
2. **Shared provider instance:** hạ tầng broker, cluster hoặc gateway thực tế do platform vận hành.
3. **Logical resource:** topic, queue, database, bucket hoặc route có danh tính và hợp đồng riêng.
4. **Binding/entitlement:** quan hệ có điều kiện giữa một consumer/producer và resource logic, có quyền sử dụng cụ thể.

Nhờ tách bốn tầng, platform có thể chuyển một topic sang broker mới mà không nhất thiết thay service ID hoặc bắt mọi developer biết external broker hostname.

### 3.2. “Một cái chung” không tự động là một đơn vị ownership

Một cluster có thể có một platform owner, nhưng mỗi namespace do một team khác sở hữu. Một topic có thể có một data producer owner, song có nhiều consumer độc lập. Không nên thiết kế bảng <code>resource.owner</code> chứa chuỗi email nối bằng dấu phẩy rồi coi mỗi consumer là owner của broker.

## 4. Các vai trò ownership và trách nhiệm

Tài nguyên dùng chung cần nhiều loại trách nhiệm, nhưng **không được mơ hồ về quyền quyết định cuối cùng**.

| Vai trò | Trách nhiệm chính | Ví dụ với broker |
| --- | --- | --- |
| **Platform product owner** | Định nghĩa service class, giới hạn, roadmap và hỗ trợ của sản phẩm nội bộ | Product owner của Messaging Platform |
| **Accountable infrastructure owner** | Chịu trách nhiệm cuối cùng với shared instance | Team platform messaging |
| **Operator** | Provisioning, patch, backup, capacity, giám sát, incident hạ tầng | SRE/platform operator |
| **Logical resource owner** | Quản lý hợp đồng topic/queue và lifecycle của resource logic | <code>team-rentals</code> |
| **Producer owner** | Bảo đảm chất lượng và tính đúng đắn thông điệp phát ra | Booking team |
| **Consumer owner** | Quản lý ứng dụng nhận, offsets/ack, retry, xử lý dữ liệu | Messaging hoặc Analytics team |
| **Data owner/steward** | Định nghĩa phân loại, quyền chia sẻ, retention và mục đích dùng dữ liệu | Đơn vị chịu trách nhiệm dữ liệu booking |
| **Support/on-call owner** | Tiếp nhận và điều phối sự cố theo phạm vi | Platform on-call và on-call từng service |
| **Security/policy authority** | Định nghĩa guardrail, ngoại lệ và phạm vi quyền | Security/governance team |

Nhiều vai trò có thể do một team kiêm nhiệm, nhưng không nên suy ra:

- Operator broker **được quyền đọc dữ liệu khách hàng** chỉ vì họ quản trị hạ tầng.
- Consumer **được thay schema hoặc retention** của topic chỉ vì đang dùng topic đó.
- Team tạo service **có quyền xóa shared instance** do platform sở hữu.
- Platform team **chịu trách nhiệm đúng đắn nội dung nghiệp vụ** của mọi event qua broker.

### 4.1. Nguyên tắc một đầu mối giải trình cho từng đối tượng

Mỗi đối tượng quan trọng nên có **một accountable owner chính** (thường là Team ID ổn định) và các vai trò bổ sung. Nếu nhiều nhóm cùng “sở hữu” một shared instance nhưng không có người quyết định cuối, patching, cost, incident và change approval sẽ bị đùn đẩy.

Ví dụ:

~~~yaml
# Ban ghi shared instance gia dinh
apiVersion: idp.example/v1
kind: SharedResourceInstance
metadata:
  id: shared-instance-event-prod-01
  tenant: org-rental
  name: event-prod
spec:
  productRef: platform-product:org-rental/messaging-standard
  environmentRef: environment:org-rental/production
  ownership:
    accountableTeamRef: team:org-rental/team-platform-messaging
    operatorTeamRef: team:org-rental/team-platform-messaging
    supportTeamRef: team:org-rental/team-platform-oncall
  isolationProfileRef: isolation-profile:messaging-prod
  lifecycle:
    phase: active
~~~

Đây không phải manifest cloud/Kubernetes thật. Những trường <code>Ref</code> là tham chiếu nội bộ được registry phân giải, có kiểm tra quyền.

### 4.2. Tách owner của dữ liệu khỏi operator

Với database managed chứa thông tin đặt chỗ, team booking hoặc đơn vị nghiệp vụ chịu trách nhiệm **mục đích và phân loại dữ liệu**, kể cả khi platform team giữ quyền quản trị server. Quyền admin hạ tầng phải giới hạn theo nhu cầu công việc; việc đọc dữ liệu ứng dụng cần authorization, logging và kiểm soát riêng.

### 4.3. Owner không đồng nghĩa người trả chi phí

Cost center có thể thuộc một đơn vị kinh doanh khác accountable owner. Ví dụ platform team vận hành gateway chung, nhưng chi phí request được phân bổ cho các service sử dụng. Phải lưu quan hệ **owner** và **cost allocation** riêng, tránh làm sai hai loại báo cáo.

## 5. Mô hình quan hệ và phạm vi danh tính

Service catalog cần biểu diễn được **nhiều service sử dụng một tài nguyên**. Quan hệ cơ bản:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    TEAM ||--o{ SHARED_INSTANCE : operates
    SERVICE ||--o{ LOGICAL_RESOURCE : owns
    PLATFORM_PRODUCT ||--o{ SHARED_INSTANCE : provides
    SHARED_INSTANCE ||--o{ LOGICAL_RESOURCE : hosts
    LOGICAL_RESOURCE ||--o{ RESOURCE_BINDING : grants
    COMPONENT ||--o{ RESOURCE_BINDING : consumes
    ENVIRONMENT ||--o{ SHARED_INSTANCE : scopes
    ENVIRONMENT ||--o{ RESOURCE_BINDING : scopes
~~~

Đây là mô hình khái niệm; có thể có trường hợp một logical resource được chuyển từ shared instance A sang B, hoặc một logical resource phục vụ nhiều environment theo chính sách. Những quan hệ nhiều-nhiều hoặc lịch sử chuyển cần bảng liên kết/phiên bản, không nhét tất cả vào một field string.

### 5.1. Định danh ổn định

- **Service ID:** không đổi khi team đổi tên hoặc repository chuyển nơi khác.
- **Logical resource ID:** đại diện nhu cầu và hợp đồng tài nguyên, tồn tại qua migration nếu semantics giữ nguyên.
- **Shared instance ID:** định danh broker/cluster/provider instance, khác ID logic.
- **Binding ID:** định danh một quan hệ sử dụng và quyền được cấp cụ thể; việc gỡ quyền không xóa tài nguyên logic.
- **Team ID:** phân giải từ directory, không dùng email cá nhân làm khóa.
- **Environment ID:** phân biệt staging/production, kể cả khi hai môi trường nằm trên cùng tài khoản hạ tầng.

Một quy ước ref giả định là <code>kind:tenant/name</code>; hệ thống thực tế có thể dùng UUID và alias. Với đối tượng đa tenant, cần mang **tenant scope** trong khóa và authorization; không tin tenant do người gọi tự gửi.

### 5.2. Cardinality và invariants

Nên đặt ràng buộc:

1. Một logical resource active có accountable owner hợp lệ.
2. Một binding tham chiếu đúng một consumer principal/component và một logical resource ở phiên bản/quyền được xác định.
3. Một shared instance có một operator/accountable owner chính, dù có nhiều consumer.
4. Không tồn tại binding <code>active</code> tới resource đã <code>deleted</code>.
5. Cross-tenant binding mặc định bị từ chối, trừ khi có hợp đồng và approval chuyên biệt.
6. Một resource vật lý chỉ bị xóa sau khi không còn dependency, retention/approval được xử lý và provider xác nhận.
7. Những external ID của provider không thay thế canonical ID logic trong API.

### 5.3. Không coi resource thuộc về mọi consumer

Nếu ba service dùng một topic, chỉ **topic owner** (hoặc workflow được ủy quyền) được đổi schema/retention/chính sách publish. Consumer có thể được phép tạo hoặc xóa **binding của mình** trong phạm vi quyền. Nếu consumer không còn dùng, chỉ thu hồi binding; không được xóa topic/broker chung.

## 6. Ranh giới tenancy và mức cô lập

**Tenant** có thể là công ty, business unit, team hoặc không gian tổ chức được IDP định nghĩa. Không đồng nhất tenant với environment: team A và team B có thể cùng production nhưng phải tách quyền; cùng một team ở staging và production vẫn cần ranh giới dữ liệu khác.

### 6.1. Các tầng cô lập cần đánh giá

| Tầng | Câu hỏi thiết kế | Biện pháp thường gặp |
| --- | --- | --- |
| **Identity** | Workload nào thực sự đang gọi? | Workload identity, service principal, short-lived credentials |
| **Authentication** | Caller đã được xác minh chưa? | OAuth/OIDC, mTLS hoặc phương thức phù hợp |
| **Authorization** | Được làm hành động nào trên resource nào? | Least privilege RBAC/ABAC, scoped policy |
| **Network** | Có đường kết nối nào được cho phép? | Private networking, network policy, firewall |
| **Data** | Có thể đọc/ghi hoặc suy ra dữ liệu tenant khác không? | Database/schema isolation, ACL, row-level policy khi phù hợp |
| **Compute/capacity** | Có thể dùng hết tài nguyên chung không? | CPU/memory quota, rate limit, partitioning |
| **Operations** | Một team có thể restart, xóa hoặc đổi cấu hình shared instance không? | Admin role separation, workflow approval |
| **Observability** | Có thể xem log, metric, trace của team khác không? | Tenant-aware queries, access filter, redaction |
| **Billing** | Ai tạo ra usage, ai chịu chi phí? | Metering theo identity/topic/tenant và allocation policy |

**Cô lập mạng không thay thế cô lập dữ liệu**; kiểm soát API cấp cao không thay thế authz trực tiếp trên broker/database. Ngay cả khi chỉ những workload trong VPC được truy cập, chúng vẫn cần identity và quyền theo resource.

### 6.2. Các cấp độ cô lập của shared resource

Có thể lựa chọn:

- **Physical isolation:** instance/cluster riêng cho tenant hoặc service quan trọng. Tốn chi phí hơn nhưng có ranh giới lỗi/quản trị mạnh hơn.
- **Logical isolation:** cùng instance nhưng database/topic/namespace/role riêng, với quota và ACL. Cần kiểm tra khả năng phòng chống truy cập và noisy neighbor.
- **Application-level isolation:** cùng database/bảng nhưng phân biệt tenant bằng dữ liệu và chính sách ở tầng ứng dụng. Có rủi ro sai truy vấn và cần kiểm thử rất chặt.

Không có một mức cô lập phù hợp mọi tài nguyên. Sản phẩm platform nên công bố **isolation class**, giới hạn và tác động của việc dùng chung trước khi developer chọn.

### 6.3. Không giả định “namespace là hàng rào bảo mật tuyệt đối”

Ví dụ Kubernetes namespace là đơn vị tổ chức và scope cho một số resource/policy, nhưng không tự nó bảo đảm cách ly tuyệt đối compute, network hoặc node. Phải kết hợp RBAC, pod security, workload identity, network policy, quotas, admission controls và cách vận hành cụm.

Tương tự, schema riêng trong một database không chứng minh tuyệt đối rằng ứng dụng này không thể đọc dữ liệu của schema khác nếu credential/role vẫn cấp quyền rộng.

## 7. Thiết kế quyền truy cập theo binding, không theo liên kết tùy ý

Một consumer không được quyền sử dụng resource chỉ vì biết endpoint hoặc Resource ID. Nên biểu diễn quyền qua **binding có danh tính, môi trường, phạm vi và vòng đời**.

### 7.1. Hợp đồng binding minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ResourceBinding
metadata:
  id: binding-booking-notification-01
  tenant: org-rental
  name: notification-consumes-booking-confirmed
spec:
  resourceRef: logical-topic:org-rental/booking-confirmed
  consumerRef: component:org-rental/notification-worker
  environmentRef: environment:org-rental/production
  access:
    actions:
      - consume
    consumerGroup: notification-booking-prod
  requestedByTeamRef: team:org-rental/team-messaging
  purpose: "Gui thong bao don dat cho"
  dataUsage:
    classification: internal
  expiresAt: null
status:
  phase: Ready
  observedGeneration: 1
  conditions:
    - type: AccessPolicyApplied
      status: "True"
      reason: BrokerAclVerified
    - type: ConsumerIdentityResolved
      status: "True"
      reason: WorkloadIdentityVerified
~~~

Ví dụ chỉ dùng để chỉ ra **những thông tin cần có**. Trong hệ thống thực tế, consumer group và event schema phải khớp semantics broker; trạng thái Ready không thể do client tự gửi.

### 7.2. Ai được tạo binding?

Một quy trình hợp lý:

1. Consumer owner gửi yêu cầu dùng logical resource.
2. API xác nhận identity, tenant, environment và quyền của caller trên consumer.
3. Kiểm tra resource tồn tại, lifecycle cho phép cấp quyền, data classification và mục đích dùng.
4. Nếu policy của producer/data owner yêu cầu approval, mở workflow phê duyệt.
5. Platform cấp principal/ACL và binding trong provider theo least privilege.
6. Controller quan sát lại quyền có hiệu lực và, nếu class hứa, kiểm tra khả năng kết nối.
7. Catalog ghi binding, owner, điều kiện Ready và audit.

Có những resource nội bộ không cần approval thủ công nếu policy cho phép; nên tự động hóa để giảm ma sát. Nhưng **self-service** không có nghĩa **self-grant quyền bất kỳ**.

### 7.3. Quyền producer và consumer phải riêng biệt

| Hành động | Producer owner | Consumer owner | Platform operator |
| --- | --- | --- | --- |
| Publish vào topic | Khi được cấp quyền | Không mặc nhiên | Chỉ khi cần vận hành |
| Consume từ topic | Không mặc nhiên | Khi binding được duyệt | Không mặc nhiên |
| Đổi schema/retention | Theo ownership/workflow | Không mặc nhiên | Thực thi khi được ủy quyền |
| Tạo consumer group | Theo quyền trên resource | Theo policy và quota | Có công cụ quản lý |
| Thay cấu hình broker shared | Không mặc nhiên | Không mặc nhiên | Theo change management |
| Xóa broker instance | Không | Không | Chỉ qua lifecycle/approval và dependency checks |

Operator có thể có quyền kỹ thuật ở provider nhưng platform API cần ghi đúng thẩm quyền và audit. Quyền kỹ thuật không đồng nghĩa được phép sử dụng dữ liệu nghiệp vụ ngoài mục đích vận hành.

## 8. Resource catalog và consumer graph

Đối với shared resource, **đồ thị quan hệ** quan trọng không kém danh sách resource. Khi có sự cố hoặc kế hoạch nâng cấp, platform cần tìm:

- Những service/component đang dùng resource.
- Quan hệ producer, consumer, writer, reader, admin khác nhau.
- Environment, tenant, identity và owner liên quan.
- Version/protocol/schema contract của mỗi consumer.
- SLA/support route và criticality tác động.
- Binding còn hiệu lực, hết hạn hoặc có thể thu hồi.
- Cost attribution và capacity usage theo consumer.

### 8.1. Truy vấn tác động (blast radius)

Giả sử broker <code>event-prod</code> chuẩn bị nâng cấp. Cần truy vấn những logical topic được host trên broker, sau đó tất cả producer/consumer bindings và deployment thực sự liên quan.

~~~mermaid
flowchart TD
    PLAN["Planned change: event-prod broker"] --> INST["Shared instance event-prod"]
    INST --> T1["booking-confirmed topic"]
    INST --> T2["inventory-updated topic"]
    T1 --> B1["Producer: booking-api"]
    T1 --> B2["Consumer: notification-worker"]
    T1 --> B3["Consumer: reporting-worker"]
    T2 --> B4["Consumer/producer khác"]
    B1 --> O1["team-rentals"]
    B2 --> O2["team-messaging"]
    B3 --> O3["team-analytics"]
    B4 --> O4["Owner theo catalog"]
~~~

Không nên chỉ gửi thông báo tới owner của broker; **những consumer được tìm từ binding graph** mới là nhóm có thể bị ảnh hưởng. Tuy nhiên cũng không nên đưa toàn bộ nội dung sensitive của resource vào thông báo cho consumer không đủ quyền.

### 8.2. Độ tin cậy của dependency graph

Một số consumer có thể kết nối trực tiếp tới broker mà không tạo binding qua IDP (shadow usage). Platform cần đối soát qua identity logs, inventory, telemetry và provider ACL để phát hiện **unregistered consumers**. Tự động xóa quyền của consumer không đăng ký ngay có thể gây downtime; nên phân loại rủi ro và xử lý theo policy.

Catalog cung cấp **khai báo được quản lý**, còn provider/runtime là nguồn để kiểm tra mức độ đúng của khai báo. Hai loại dữ liệu có thể lệch và cần reason code rõ.

## 9. Mô hình khai báo shared platform product

Developer không nên tự chọn broker host, subnet hoặc admin credential khi xin một topic theo golden path. Thay vào đó, họ chọn **năng lực và môi trường** trong catalog.

~~~yaml
# Product definition minh hoa
apiVersion: idp.example/v1
kind: PlatformProduct
metadata:
  id: platform-product-messaging-standard
  name: messaging-standard
spec:
  capability: publish-subscribe
  supportedEnvironments:
    - staging
    - production
  ownership:
    accountableTeamRef: team:org-rental/team-platform-messaging
    supportTeamRef: team:org-rental/team-platform-oncall
  serviceClasses:
    standard:
      isolationProfileRef: isolation-profile:messaging-standard
      quotaProfileRef: quota-profile:messaging-standard
      retentionPolicyRef: retention-policy:messaging-standard
  support:
    docsRef: docs:messaging-product
    runbookRef: docs:messaging-operations
~~~

Các profile <code>Ref</code> đại diện điều khoản sản phẩm; người dùng cần biết **hành vi công bố** như retention, giới hạn thông điệp, ordering/delivery semantics, rate limits và cơ chế khôi phục. Tên class standard không đủ làm bằng chứng các nhà cung cấp có tính năng tương đương.

### 9.1. Logical resource nằm trong shared instance

~~~yaml
apiVersion: idp.example/v1
kind: LogicalTopic
metadata:
  id: topic-booking-confirmed
  tenant: org-rental
  name: booking-confirmed
spec:
  environmentRef: environment:org-rental/production
  productRef: platform-product:org-rental/messaging-standard
  serviceRef: service:org-rental/booking
  ownerTeamRef: team:org-rental/team-rentals
  eventContractRef: event-contract:booking-confirmed-v1
  class: standard
  dataClassification: internal
  retentionIntent:
    maximumHours: 72
status:
  phase: Ready
  sharedInstanceRef: shared-instance:org-rental/event-prod
  observedGeneration: 1
~~~

Chú ý <code>sharedInstanceRef</code> trong status là **placement đã được xác nhận**, không phải field buộc developer chọn. Điều này cho phép platform đổi backend mà vẫn giữ topic ID logic nếu hợp đồng dữ liệu được bảo đảm.

## 10. Ranh giới giữa dữ liệu dùng chung và hạ tầng dùng chung

Một lỗi quản trị lớn là suy ra “hạ tầng shared” đồng nghĩa “dữ liệu được chia sẻ”. Thực tế có ít nhất ba mô hình:

1. **Shared infrastructure, private data:** nhiều service dùng cùng database server nhưng mỗi service có database/role riêng; không được đọc chéo.
2. **Shared data contract:** dữ liệu hoặc event có chủ sở hữu công bố, consumer được truy cập theo contract và mục đích đã được duyệt.
3. **Shared application state:** nhiều ứng dụng cùng ghi vào một tập bảng hoặc cache keys. Cần ownership, concurrency, schema evolution và consistency rõ; thường phức tạp hơn và dễ tạo coupling.

Với hệ thống đặt chỗ, <code>booking</code> có thể công bố event cho <code>notification</code> sử dụng. Điều này **không cấp quyền** cho notification truy vấn trực tiếp các bảng nhạy cảm trong database booking.

### 10.1. Data contract cho resource dùng chung

Đối với event/topic hoặc dữ liệu công bố, cần:

- Schema và version; trường nào bắt buộc/không bắt buộc.
- Semantics của event và ý nghĩa thời gian/ordering.
- Phân loại dữ liệu, mục đích dùng, retention và phạm vi consumer.
- Chính sách tương thích khi đổi schema.
- Producer owner, consumer owner và hỗ trợ.
- Quy tắc replay, duplicate delivery và idempotent processing.
- Cơ chế xử lý dữ liệu sai, kiểm tra chất lượng, log và incident.

Một topic tồn tại trên broker không chứng minh consumer hiểu đúng payload. **Data contract** là một quan hệ quản trị khác với **resource binding** kỹ thuật.

### 10.2. Tránh shared database schema khi không có ranh giới rõ

Hai service trực tiếp sửa cùng bảng sẽ khó xác định ai sở hữu migration, rollback, locks và thay đổi dữ liệu. Nếu buộc phải dùng shared schema, cần một owner chịu trách nhiệm cuối, change process, backward compatibility và quy tắc ghi/đọc cụ thể. Không coi “cùng namespace database” là lý do để tất cả service được quyền sửa mọi bảng.

## 11. Noisy neighbor, quota và công bằng tài nguyên

Dùng chung hạ tầng tạo nguy cơ một tenant làm giảm chất lượng của tất cả. Ví dụ một consumer replay hàng triệu sự kiện có thể chiếm network, storage I/O hoặc CPU của broker; một truy vấn báo cáo nặng có thể làm chậm transaction booking nếu chia sẻ cơ sở dữ liệu không có giới hạn.

### 11.1. Các hạn mức cần xem xét

| Loại | Điều cần giới hạn | Đơn vị theo dõi |
| --- | --- | --- |
| CPU/memory | Tải và sử dụng tài nguyên | Workload/namespace/tenant |
| Database connections | Số kết nối và truy vấn đồng thời | Service principal / logical DB |
| Message throughput | Publish/consume rate, kích thước thông điệp | Topic, consumer group, tenant |
| Storage | Dung lượng lưu, retention, tăng trưởng | Topic/database/bucket owner |
| API gateway | Requests per second, burst, concurrency | Route, client principal, tenant |
| Cache | Memory, key count, request rate | Namespace/tenant hoặc instance |
| Observability | Log ingestion, trace sampling, query cost | Team/service/environment |
| Network | Egress, connection limit | Service/tenant |

Quota và rate limit phải được **thiết kế theo blast radius**; một shared instance có tổng capacity hữu hạn, nên từng tenant có thể có quota riêng và tổng mức cấp vượt ngưỡng cảnh báo phải được kiểm soát.

### 11.2. Reservation, quota và usage

Cần phân biệt:

- **Reservation:** capacity đã dành cho một tenant/service.
- **Quota:** mức sử dụng tối đa được cho phép.
- **Observed usage:** tài nguyên thực sự tiêu thụ.
- **Limit enforcement:** hành vi khi vượt ngưỡng (throttle, reject, scale, alert).
- **Burst allowance:** khả năng dùng thêm tạm thời nếu được chính sách cho phép.

Không nên gộp thành một trường <code>capacity: 100</code> không nói đơn vị và semantics. Trong self-service API, developer có thể chọn nhu cầu tối thiểu hoặc tier; platform quyết định quota/placement trong chính sách và ghi observed usage.

### 11.3. Tín hiệu cần tách isolation class

Nếu một tenant có traffic đột biến, yêu cầu latency chặt, dữ liệu rất nhạy cảm hoặc cần khả năng phục hồi riêng, dùng chung có thể không còn phù hợp. Platform nên có khả năng cung cấp **dedicated class** hoặc **tier cao hơn** bằng workflow chuyển đổi được kiểm chứng, thay vì cố duy trì mọi nhu cầu trong một shared broker duy nhất.

## 12. Phân bổ chi phí và trách nhiệm sử dụng

Shared resource khó tính chi phí vì nhiều khoản là **fixed cost** và nhiều khoản thay đổi theo usage.

### 12.1. Các cách allocation phổ biến

| Cách | Khi dùng | Điểm hạn chế |
| --- | --- | --- |
| Chia đều theo team | Chi phí chung nhỏ, ít biến động | Không phản ánh mức sử dụng |
| Theo usage đo được | Broker throughput, storage, compute | Cần telemetry đáng tin và tránh double count |
| Theo reservation/quota | Có capacity đặt trước | Có thể không phản ánh usage thực |
| Theo weighted model | Kết hợp fixed + variable cost | Cần công bố trọng số và nguyên tắc |
| Chi phí trung tâm | Dịch vụ nền tảng được tài trợ chung | Cần guardrail để tránh lạm dụng |

Giả sử chi phí broker một tháng gồm 60% capacity cố định và 40% lưu lượng đo được. Có thể phân bổ phần biến đổi theo bytes published/retained và phần cố định theo reservation hoặc quy định. Đây chỉ là **ví dụ phương pháp**, không phải tỷ lệ chuẩn.

### 12.2. Tránh double counting

Nếu booking publish một event và hai consumer cùng đọc, không nên tùy tiện cộng toàn bộ chi phí broker cho cả ba service. Cần xác định đơn vị đo, ai chịu phí publish, retention, egress, consumer processing và chi phí nền tảng. Mô hình allocation là **quyết định quản trị** và cần giải thích được.

### 12.3. Metadata hỗ trợ cost

Mỗi binding/logical resource nên truy được:

- Owner team, service và cost center.
- Shared instance và product class.
- Quota/reservation và usage theo thời gian.
- Công thức allocation có version.
- Thông tin bất thường: tenant vượt mức, orphan resource, idle resource.

Không để người dùng đổi cost center tùy ý để chuyển chi phí sang nhóm khác; cần quyền và audit giống những trường governance khác.

## 13. Self-service API: cấp quyền sử dụng không đồng nghĩa tạo instance

Một luồng chuẩn nên tách:

- **Create logical resource:** tạo topic/queue/database logic theo service class.
- **Create binding:** cấp quyền cho consumer/producer dùng resource.
- **Update logical contract:** đổi retention/schema/capacity trong giới hạn.
- **Revoke binding:** gỡ quyền của một consumer.
- **Retire logical resource:** kết thúc sử dụng sau khi xử lý dependencies.
- **Operate shared instance:** thay đổi backend do platform operator quản lý.

### 13.1. Ví dụ API minh họa

~~~http
POST /api/v1/logical-topics
POST /api/v1/resource-bindings
GET  /api/v1/logical-topics/{logicalTopicId}/consumers
GET  /api/v1/resource-bindings/{bindingId}
POST /api/v1/resource-bindings/{bindingId}:revoke
POST /api/v1/logical-topics/{logicalTopicId}:retire
GET  /api/v1/shared-instances/{sharedInstanceId}/impact
~~~

Đây là đề xuất endpoint; tên path và semantics cần được tổ chức chuẩn hóa. Không dùng <code>DELETE shared-instances</code> như thao tác tự phục vụ mặc định cho developer.

### 13.2. Request xin binding

~~~http
POST /api/v1/resource-bindings HTTP/1.1
Content-Type: application/json
Idempotency-Key: notification-booking-consume-001
Authorization: Bearer <access-token>

{
  "resourceRef": "logical-topic:org-rental/booking-confirmed",
  "consumerRef": "component:org-rental/notification-worker",
  "environmentRef": "environment:org-rental/production",
  "access": {
    "actions": ["consume"],
    "consumerGroup": "notification-booking-prod"
  },
  "purpose": "Thông báo xác nhận đặt chỗ"
}
~~~

Ví dụ payload này không nhận nguyên IAM credentials hoặc broker admin config. Server phân giải các ref, kiểm tra owner và policy, rồi controller cấp quyền phù hợp.

### 13.3. Phản hồi bất đồng bộ

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-binding-008

{
  "operationId": "op-binding-008",
  "bindingId": "binding-booking-notification-01",
  "phase": "Accepted",
  "links": {
    "operation": "/api/v1/operations/op-binding-008",
    "binding": "/api/v1/resource-bindings/binding-booking-notification-01"
  }
}
~~~

**Accepted khác Ready.** Broker ACL có thể cần thời gian áp dụng, identity có thể chưa tồn tại hoặc approval chưa hoàn tất. Controller cập nhật observed conditions; client theo dõi operation/binding.

### 13.4. Lỗi policy cần rõ lý do

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "error": {
    "code": "CROSS_TENANT_BINDING_DENIED",
    "message": "Consumer không được phép sử dụng resource ở phạm vi tenant đã yêu cầu.",
    "retryable": false,
    "fieldErrors": [
      {
        "path": "consumerRef",
        "reason": "SCOPE_NOT_AUTHORIZED"
      }
    ],
    "nextActions": [
      {
        "action": "REQUEST_ACCESS_REVIEW",
        "label": "Yêu cầu đánh giá quyền chia sẻ"
      }
    ],
    "requestId": "req-binding-008"
  }
}
~~~

Mã HTTP phải phù hợp contract thực tế; lỗi authorization có thể chọn 403/404 theo quy tắc chống lộ thông tin. Không liệt kê dữ liệu tenant khác để “giải thích rõ hơn”.

## 14. Guardrail: phân định quyền trên ba cấp

Một phân cấp chính sách hữu ích:

1. **Shared infrastructure policy:** ai được tạo, patch, nâng cấp, xóa cluster/broker; capacity, isolation baseline, admin access.
2. **Logical resource policy:** ai tạo topic/DB/route, chọn class, đổi schema, retention, owner và lifecycle.
3. **Binding policy:** ai publish/consume/read/write; consumer nào, environment nào, với những permission nào.

~~~text
ALLOW createBinding(caller, consumer, resource, requestedActions) khi:
  caller có quyền quản lý consumer;
  consumer và resource tồn tại và lifecycle cho phép;
  tenant/environment scopes hợp lệ;
  data owner/producer policy cho phép mục đích sử dụng;
  requestedActions nằm trong allowed actions;
  quota, security và capability đáp ứng;
  approval có hiệu lực nếu loại binding bắt buộc phê duyệt.
  
DENY nếu:
  chỉ biết endpoint nhưng thiếu identity/binding;
  caller yêu cầu broker admin bằng quyền developer;
  cross-tenant/cross-environment vi phạm chính sách;
  resource đang retiring/deleting;
  dữ liệu hoặc service class không cho chia sẻ loại đó.
~~~

Policy ở portal giúp hướng dẫn, nhưng **API và provider adapter phải thực thi thực sự**. Client có thể gọi thẳng API, và policy có thể thay đổi giữa lúc Accepted và lúc binding được áp dụng.

### 14.1. Không thừa hưởng quyền admin từ ownership

Một service owner có thể được quyền quản lý logical resource của service đó, nhưng không tự động được chỉnh broker instance. Team operator có thể cấu hình hạ tầng nhưng không tự động được xem payload nội bộ theo mục đích tùy ý. Quyền truy cập cần ít nhất là **principal + action + resource + scope + conditions**, không chỉ là role name.

### 14.2. Chính sách theo environment

Staging và production không nên chia sẻ quyền tùy tiện:

| Hành động | Staging | Production |
| --- | --- | --- |
| Tạo topic logic | Có thể tự động qua quota | Qua service class/policy production |
| Tạo consumer binding | Trong phạm vi được phép | Có thể cần data owner approval |
| Thay retention | Trong giới hạn test | Phân tích dữ liệu và consumer impact |
| Tắt encryption | Không nên cho phá baseline | Không cho trái chính sách |
| Thay shared broker instance | Operator | Operator + change management |
| Xóa logical resource | Kiểm tra consumer | Kiểm tra consumer, retention, audit/approval |

Tổ chức có thể thiết lập chính sách khác, nhưng ranh giới theo môi trường phải **được khai báo và kiểm thử**, không chỉ tồn tại trong tài liệu.

## 15. Vòng đời của logical resource, binding và shared instance

Ba đối tượng cần có vòng đời **riêng**.

### 15.1. Logical resource

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Provisioning: Admitted
    Provisioning --> Active: Ready
    Active --> Deprecated: Có thay thế / thông báo
    Deprecated --> Retiring: Không còn consumer cần thiết
    Retiring --> Retired: Xử lý retention và bindings
    Retired --> Archived: Audit/tombstone
    Provisioning --> Blocked: Provider/policy failure
    Blocked --> Provisioning: Retry hoặc sửa yêu cầu
~~~

Một logical topic <code>deprecated</code> có thể vẫn phục vụ consumer cũ trong thời gian di chuyển. Không chuyển thẳng sang <code>retired</code> chỉ vì đội sở hữu đã có phiên bản mới.

### 15.2. Binding

Một binding có thể là <code>Requested → WaitingForApproval → Provisioning → Ready → Revoking → Revoked</code>, kèm <code>Failed/Blocked</code> theo thiết kế.

**Revoke binding** nghĩa là thu hồi **quyền của consumer cụ thể**, không xóa resource logic hoặc shared instance. Khi revoke, phải xét:

- Có message backlog/offset hoặc công việc đang chạy không?
- Có yêu cầu retention và audit đối với dữ liệu đã nhận không?
- Phía consumer có biết quyền bị thu hồi hay chưa?
- Secret/credential liên quan đã hết hiệu lực chưa?
- Provider ACL đã được quan sát xác nhận xóa chưa?

### 15.3. Shared instance

Shared instance do platform quản lý có các bước như <code>Planned → Active → Draining → Retired</code>. Trước khi thu hồi cần tìm **tất cả logical resources, bindings và workload phụ thuộc**, chuyển chúng qua nơi khác hoặc xác nhận dừng hợp lệ.

Một shared broker không được xóa chỉ vì logical topic cuối cùng của một team bị retired; có thể còn logical resource hoặc consumer của team khác.

## 16. Quy trình xóa an toàn và dependency guard

Giả sử <code>notification</code> ngừng tiêu thụ sự kiện booking. Quy trình đúng:

1. Team messaging xin thu hồi **binding của notification-worker**.
2. API kiểm tra quyền và phạm vi.
3. IDP đánh giá backlog, luồng đang xử lý và chính sách lưu trữ.
4. Controller gỡ ACL/credential dành riêng cho binding theo cơ chế đã chọn.
5. Quan sát provider xác nhận quyền đã thu hồi.
6. Catalog ghi <code>Revoked</code> và giữ audit theo quy định.
7. Logical topic <code>booking-confirmed</code> vẫn hoạt động cho reporting.

Khi **owner topic** muốn retire topic, phải kiểm tra mọi consumer, producer, schema contract, dữ liệu, retention và thông báo. Khi **operator broker** muốn retire instance, phải kiểm tra toàn bộ logical resources và binding liên quan, kể cả những consumer chưa đăng ký đã phát hiện qua runtime.

~~~mermaid
flowchart TD
    REQ["Yêu cầu retire shared instance"] --> AUTH["Kiểm tra quyền operator / approval"]
    AUTH --> GRAPH["Truy vấn toàn bộ logical resources và bindings"]
    GRAPH --> LIVE{"Còn active consumer hoặc dữ liệu cần giữ?"}
    LIVE -->|"Có"| PLAN["Lập migration/drain/retention plan"]
    PLAN --> MOVE["Chuyển resource/binding tới backend mới"]
    MOVE --> VERIFY["Kiểm thử consumer và kiểm chứng dữ liệu"]
    LIVE -->|"Không"| VERIFY
    VERIFY --> GATE{"Tất cả điều kiện hoàn tất?"}
    GATE -->|"Không"| STOP["Chặn xóa, báo blockers và owners"]
    GATE -->|"Có"| DELETE["Deprovision provider có kiểm soát"]
    DELETE --> AUDIT["Ghi kết quả, audit và tombstone"]
~~~

### 16.1. Hành vi khi resource có owner mất hiệu lực

Nếu <code>team-rentals</code> giải thể nhưng topic vẫn có consumer, IDP phải phát hiện owner ref không còn hợp lệ, mở workflow chuyển ownership và bảo đảm có support route dự phòng. Không tự động xóa topic hoặc chuyển tài khoản broker cho consumer chỉ vì owner không còn trong directory.

### 16.2. Tombstone và ID tái sử dụng

Khi xóa logical topic, nên cân nhắc giữ tombstone hoặc reservation tên trong thời gian phù hợp để tránh resource mới có cùng tên được các client cũ kết nối nhầm. Canonical ID cũ không nên tái sử dụng; provider resource mới phải có ID mới và audit riêng.

## 17. Thay đổi shared instance: blast radius và phê duyệt

Một thay đổi ở shared broker có thể ảnh hưởng nhiều service cùng lúc. Ví dụ nâng broker version, đổi TLS policy, chuyển region hoặc thay retention mặc định.

### 17.1. Change impact record

~~~yaml
# Minh hoa phieu thay doi hạ tầng dung chung
apiVersion: idp.example/v1
kind: SharedResourceChange
metadata:
  name: event-prod-version-upgrade
spec:
  sharedInstanceRef: shared-instance:org-rental/event-prod
  requestedByTeamRef: team:org-rental/team-platform-messaging
  changeType: version-upgrade
  reason: "Nang cap theo chu ky ho tro"
  targetWindow:
    start: "2027-01-15T02:00:00Z"
    end: "2027-01-15T04:00:00Z"
  impact:
    discoveryMode: dependency-graph-and-runtime-inventory
    notifyConsumerOwners: true
    verifyNoUnregisteredActiveConsumer: true
  rollout:
    strategy: staged
    precheckRef: test-plan:event-prod-upgrade
    rollbackPlanRef: docs:event-prod-rollback
~~~

Không biến change record thành giấy phép vô điều kiện: trước lúc thực hiện phải kiểm tra lại graph, khả năng provider, backup và thời điểm phù hợp.

### 17.2. Trình tự thay đổi có trách nhiệm

1. **Khám phá tác động:** liệt kê resource logic, binding, owner, criticality và consumer thực tế.
2. **Phân loại rủi ro:** availability, data compatibility, backlog, security, cost và blast radius.
3. **Thử nghiệm:** môi trường staging hoặc canary với hợp đồng tương đương.
4. **Thông báo:** tuyến liên hệ từng consumer owner và hỗ trợ sự cố.
5. **Approval:** phù hợp mức quan trọng và chính sách tổ chức.
6. **Thực hiện theo giai đoạn:** cho phép rollback hoặc chuyển hướng khi có thể.
7. **Kiểm chứng:** không chỉ broker “healthy” mà các critical consumers còn publish/consume được.
8. **Kết thúc và audit:** cập nhật catalog, runbook, capability map và post-change review.

### 17.3. Không hứa “không gián đoạn” nếu chưa chứng minh

Các phiên bản broker, database engine hoặc gateway có thể khác semantics, retry behavior, client compatibility, connection handling và protocol support. Nếu không kiểm chứng được zero-downtime, hãy công bố cửa sổ tác động và kế hoạch phục hồi. Một lớp trừu tượng platform không làm biến mất rủi ro của nhà cung cấp.

## 18. Sự cố tài nguyên dùng chung: phân công tuyến ứng cứu

Giả sử broker production tăng độ trễ, khiến booking phát event chậm và notification gửi email trễ.

~~~mermaid
sequenceDiagram
    participant OBS as Observability
    participant ROUTE as Incident Router
    participant CAT as Service Catalog
    participant P as Platform On-call
    participant B as Booking Owner
    participant N as Notification Owner
    OBS->>ROUTE: Alert: broker latency tăng
    ROUTE->>CAT: Tra shared instance và dependency graph
    CAT-->>ROUTE: Owners, consumers, criticality, runbooks
    ROUTE->>P: Kích hoạt platform incident route
    ROUTE->>B: Thông báo producer bị ảnh hưởng
    ROUTE->>N: Thông báo consumer bị ảnh hưởng
    P->>OBS: Điều tra capacity và hạ tầng
    B->>OBS: Đánh giá ảnh hưởng booking
    N->>OBS: Đánh giá backlog/độ trễ notification
    P-->>ROUTE: Khôi phục broker, cập nhật trạng thái
    ROUTE-->>B: Thông báo phục hồi
    ROUTE-->>N: Thông báo phục hồi
~~~

**Accountability không bị xóa vì dùng chung**:

- Platform operator chỉ đạo sửa broker và cung cấp tình trạng hạ tầng.
- Mỗi service owner đánh giá impact của nghiệp vụ mình và thực hiện mitigation riêng: queue buffering, circuit breaker, idempotent retry, giảm tải hoặc bật chế độ suy giảm chức năng.
- Nếu data contract sai, producer/data owner phối hợp để khôi phục semantics.
- Incident commander và thông tin truyền thông phải được xác định theo quy trình sự cố, không suy đoán từ owner field duy nhất.

### 18.1. Tính criticality của shared resource

Không tự động gán tier cao nhất của mọi consumer lên toàn bộ broker mà không phân tích. Cần biết dependency nào nằm trên critical path, có cơ chế buffer/fallback không và mức cô lập đủ tách blast radius không. Tuy nhiên sự cố broker có thể ảnh hưởng nhiều service đồng thời, nên **tổng tác động** phải được đánh giá thay vì nhìn một owner riêng lẻ.

### 18.2. Runbook theo cấp

| Runbook | Người dùng chính | Nội dung |
| --- | --- | --- |
| Shared broker operations | Platform on-call | Capacity, cluster health, network, broker upgrade, restore |
| Topic/event contract | Logical resource owner | Schema, publish semantics, compatibility, retention |
| Consumer remediation | Consumer service owner | Retry, backlog, dead-letter, offset, idempotency |
| Incident coordination | Incident commander/support | Liên hệ, phân loại ảnh hưởng, escalation, truyền thông |

Không đưa credential nhạy cảm hoặc thông tin tenant khác vào runbook phổ thông; phân quyền tài liệu theo vai trò.

## 19. Observability và điều kiện Ready của tài nguyên dùng chung

Một shared instance có thể <code>Ready=True</code> nhưng một consumer binding bị lỗi ACL. Ngược lại, một broker có một partition lỗi có thể chỉ ảnh hưởng một nhóm topic trong khi nhiều consumer vẫn phục vụ.

Cần tách trạng thái:

| Đối tượng | Ví dụ điều kiện cần quan sát |
| --- | --- |
| **Shared instance** | ProviderAvailable, CapacityHealthy, IsolationBaselineApplied, PlatformSupportRouteValid |
| **Logical resource** | TopicExists, ContractVersionSupported, RetentionApplied, ProducerPolicyApplied |
| **Binding** | PrincipalResolved, AccessPolicyApplied, ConnectionCheckPassed, LifecycleValid |
| **Consumer workload** | DeploymentReady, ProcessingHealthy, BacklogWithinObjective |
| **Cost/quota scope** | QuotaWithinLimit, UsageMeteringAvailable |

### 19.1. Ready không lan truyền tự động

Broker Ready không đủ chứng minh notification binding Ready. Một binding Ready không đủ chứng minh ứng dụng xử lý event đúng nghiệp vụ. Catalog nên cho phép drill-down theo quan hệ và hiển thị reason code.

### 19.2. Desired/effective/observed theo từng cấp

Ví dụ consumer yêu cầu quyền consume topic ở production:

~~~yaml
# Minh hoa response sau admission nhung chua ap dung xong ACL
metadata:
  id: binding-booking-notification-01
  generation: 2
spec:
  consumerRef: component:org-rental/notification-worker
  resourceRef: logical-topic:org-rental/booking-confirmed
  access:
    actions: [consume]
effective:
  policyVersion: messaging-binding-policy-v3
  resolvedGeneration: 2
  scope:
    environmentRef: environment:org-rental/production
status:
  phase: Configuring
  observedGeneration: 1
  conditions:
    - type: AccessPolicyApplied
      status: "False"
      reason: AclUpdatePending
~~~

Phản hồi thể hiện binding chưa hội tụ generation mới, dù broker vẫn đang hoạt động. **Status chỉ do controller/provider cập nhật**, không do người dùng tự đặt.

### 19.3. Phát hiện consumer ẩn

Nếu provider log có principal đang dùng broker nhưng catalog không có binding tương ứng, nên phát sinh condition <code>UnregisteredConsumerDetected</code> hoặc cảnh báo vận hành. Hành động khắc phục có thể là đăng ký hợp lệ, chuyển sang identity mới hoặc thu hồi có kiểm soát; không nhất thiết lập tức xóa quyền khi chưa đánh giá downtime.

## 20. Một mô hình quyền và dữ liệu đáng kiểm thử

Các tình huống dưới đây cần được kiểm tra **ở API lẫn backend thực tế**:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Developer của booking yêu cầu tạo topic trong service của mình | Cho phép nếu class/quota/policy phù hợp |
| Developer của reporting yêu cầu xóa shared broker | Từ chối; quyền thuộc operator/change workflow |
| Consumer chỉ có consume permission thử publish | Provider cũng phải từ chối |
| Consumer thuộc staging dùng binding production | Từ chối nếu vi phạm environment policy |
| Principal thuộc tenant khác biết topic ID | Không được đọc/ghi hay xem thông tin vượt quyền |
| Consumer được approve nhưng ACL chưa áp dụng | Binding chưa Ready |
| Shared instance Ready nhưng topic quota hết | Topic/operation có condition về quota, không nói toàn hệ thống Ready |
| Một consumer bắn traffic bất thường | Rate limit/quota bảo vệ tenant khác |
| Topic owner muốn đổi schema phá compatibility | Change workflow và kiểm tra consumer impact |
| Consumer bỏ đi và revoke binding | Không xóa topic hoặc broker |
| Logical topic retired nhưng có consumer active | Chặn hoặc thực hiện migration theo policy |
| Shared instance được retire khi còn nhiều topic | Chặn, nêu dependency rõ |
| Operator thay trực tiếp ACL trong sự cố | Drift/audit, xử lý emergency override hợp lệ |
| Cloud API timeout khi tạo topic | Reconcile external ID trước khi retry |
| Consumer owner bị giải thể | Phát hiện owner invalid, chuyển trách nhiệm, không xóa bừa |
| Quota và usage của tenant A | Tenant B không được thấy dữ liệu nhạy cảm không thuộc quyền |

### 20.1. Kiểm thử “không có quyền” phải đi đến backend

Một API có thể từ chối consume binding nhưng provider vẫn cho workload kết nối bằng credential dùng chung quá rộng. Khi đó guardrail chỉ có tác dụng trên giấy. Cần kiểm thử truy cập thật bằng principal của từng tenant, qua mạng và quyền thực.

### 20.2. Kiểm thử noisy neighbor

Trong môi trường thử nghiệm, mô phỏng consumer A tăng throughput hoặc mở nhiều connection; đo latency/error của consumer B, giới hạn quota và cảnh báo. Kết quả giúp quyết định class shared có đáp ứng cam kết hay cần dedicated isolation.

## 21. Chống các anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Một trường <code>owner</code> áp dụng cho broker, topic và consumer | Không rõ trách nhiệm | Owner riêng theo cấp và role |
| Dùng email cá nhân làm owner duy nhất | Nghỉ việc/chuyển team gây orphan | Stable Team ID và support fallback |
| Consumer được sửa cấu hình cluster chung | Blast radius lớn | Field-level authz và admin workflow |
| Biết endpoint là đủ kết nối | Truy cập vượt quyền | Workload identity + binding + provider ACL |
| Dùng một credential chung cho tất cả consumer | Không thu hồi/trace quyền riêng được | Principal riêng theo workload/scope |
| Dùng chung dữ liệu chỉ vì dùng chung server | Rò rỉ dữ liệu và coupling | Logical/data isolation, contract |
| Chỉ có quota toàn cluster | Một tenant làm nghẽn tất cả | Quota/rate limit theo consumer/tenant |
| Xóa topic khi consumer cuối một team rời đi | Team khác mất dữ liệu | Reverse dependency và lifecycle riêng |
| Resource logic ID bằng broker external ID | Migration làm đứt tham chiếu | ID logic ổn định, instance ID riêng |
| Xóa shared broker dựa trên catalog không đầy đủ | Shadow consumers bị ngắt | Đối soát runtime/inventory trước xóa |
| Không phân bổ chi phí | Không biết ai tiêu thụ capacity | Metering và allocation minh bạch |
| Mọi thay đổi shared instance do operator tự quyết, không thông báo | Consumer hỏng khi upgrade | Impact graph, approval, rollout |
| Gộp broker Ready với consumer Ready | Portal báo sai khả năng sử dụng | Conditions theo cấp/binding |
| Dùng raw provider admin API trong self-service | Hỏng guardrail, lock-in | Platform product + logical API |
| Không có đường xin ngoại lệ | Shadow infrastructure xuất hiện | Escape hatch có scope/owner/audit |

## 22. Bài thực hành: thiết kế nền tảng messaging dùng chung

**Bối cảnh:** tổ chức vận hành một broker production dùng chung cho <code>booking</code>, <code>notification</code> và <code>reporting</code>. Team platform quản trị broker. Booking phát event <code>BookingConfirmed</code>; notification và reporting tiêu thụ. Reporting có thể đôi khi replay lượng lớn event. Platform muốn công bố sản phẩm <code>Messaging Standard</code> trong service catalog để developer tự tạo topic và xin binding.

### 22.1. Nhiệm vụ A — Mô hình đối tượng và ownership

1. Vẽ đồ thị **PlatformProduct → SharedInstance → LogicalTopic → ResourceBinding → Component/Service**.
2. Chỉ rõ accountable owner/operator của broker, owner của topic, owner từng consumer và data owner.
3. Đề xuất ID ổn định cho service, topic, instance và hai binding.
4. Giải thích vì sao notification consumer không có quyền đổi retention/schema topic hoặc xóa broker.
5. Nêu cách phát hiện consumer không đăng ký và xử lý an toàn.

### 22.2. Nhiệm vụ B — Hợp đồng tự phục vụ

1. Viết logical topic manifest gồm owner, environment, contract version, classification và retention intent.
2. Viết binding manifest cho notification với quyền <code>consume</code>, consumer group và mục đích.
3. Đề xuất permission checks và điều kiện approval khi reporting muốn đọc dữ liệu có classification cao hơn.
4. Định nghĩa trạng thái <code>Accepted</code>, <code>Provisioning</code> và <code>Ready</code> cho binding.
5. Thiết kế lỗi khi caller cố xin quyền cross-tenant, nêu error code và next action.

### 22.3. Nhiệm vụ C — Vận hành và thay đổi

1. Đề xuất quota/rate limit để reporting replay không làm gián đoạn booking/notification.
2. Xây dựng công thức phân bổ chi phí fixed và variable, ghi rõ các giả định.
3. Lập impact assessment cho kế hoạch nâng broker version, xác định tất cả nhóm cần thông báo.
4. Mô tả quy trình gỡ binding notification sau khi service ngừng dùng, nhưng giữ topic cho reporting.
5. Thiết kế quy trình retire broker khi còn 30 logical topic hoạt động.
6. Định nghĩa 5 kiểm thử isolation và 3 chỉ số trải nghiệm developer.

### 22.4. Một hướng giải tham khảo

**Ownership:** shared broker có owner/operator là platform messaging; logical topic <code>booking-confirmed</code> thuộc team rentals; notification và reporting có binding/consumer của riêng mình. Data owner quyết định phạm vi nội dung có thể chia sẻ, không đồng nhất với operator.

**Binding:** consumer chỉ xin <code>consume</code> trên topic và environment được phép. API kiểm tra identity, tenant, classification, purpose, quota và có thể cần approval. Controller áp dụng broker ACL và kiểm tra điều kiện truy cập trước Ready.

**Quota:** giới hạn replay throughput và connection theo consumer; phân biệt broker capacity tổng, per-topic throughput và per-consumer group. Nếu không bảo đảm noisy-neighbor isolation, xem xét class khác hoặc instance riêng.

**Cost:** phần fixed có thể phân bổ theo reservation, phần variable theo usage có nguồn đo; không tính trùng một khoản cho cả producer và mọi consumer nếu chưa có quy tắc.

**Change:** upgrade broker cần truy dependency graph, kiểm tra unregistered consumers, thử staging/canary, thông báo owner và có rollback plan. Retire shared instance chỉ sau khi toàn bộ resources và bindings đã được xử lý theo điều kiện.

**Metrics:** time to usable binding, policy rejection clarity và số lần phải yêu cầu platform hỗ trợ trên mỗi 100 requests là ba phép đo mở đầu; bổ sung noisy-neighbor incidents, orphan bindings và quota-related failures nếu cần.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Nhiều service dùng một broker. Có thể gán tất cả các service là primary owner của broker không?  
**Đáp án:** Không nên; cần accountable owner/operator chính cho shared instance, còn các service là consumer/producer owner với quyền riêng.

**Câu 2.** Team platform vận hành database server có tự động sở hữu dữ liệu của các service không?  
**Đáp án:** Không. Phân biệt operator hạ tầng với data owner và mục đích sử dụng dữ liệu.

**Câu 3.** Biết endpoint của topic có đồng nghĩa được quyền consume không?  
**Đáp án:** Không. Phải xác minh identity, policy và binding/ACL ở provider.

**Câu 4.** Consumer notification không còn dùng topic. Có nên xóa topic ngay không?  
**Đáp án:** Không. Chỉ revoke binding của notification; topic có thể vẫn phục vụ reporting và các consumer khác.

**Câu 5.** Broker Ready có chứng minh mọi binding đều Ready?  
**Đáp án:** Không. ACL, identity, network hoặc consumer-specific conditions có thể lỗi.

**Câu 6.** Namespace Kubernetes đã đủ ngăn mọi noisy-neighbor và data leak?  
**Đáp án:** Không. Cần RBAC, network policy, workload identity, quotas và các kiểm soát runtime phù hợp.

**Câu 7.** Vì sao cần logical resource ID riêng với provider instance ID?  
**Đáp án:** Để giữ danh tính/contract ổn định khi hạ tầng chuyển provider hoặc instance thay thế.

**Câu 8.** Một consumer cần thêm quyền <code>publish</code> vào topic chỉ có quyền consume; có nên cấp ngầm?  
**Đáp án:** Không. Yêu cầu quyền mới phải qua policy và approval nếu cần.

**Câu 9.** Có nên lập kế hoạch nâng broker chỉ dựa trên danh sách topic của một team?  
**Đáp án:** Không. Cần toàn bộ dependency graph, các consumer của những team khác và runtime inventory.

**Câu 10.** Shared resource dùng nhiều tenant có cần đo chi phí riêng không?  
**Đáp án:** Nên đo và phân bổ theo quy tắc công bố; không trộn ownership với cost attribution.

**Câu 11.** Một developer gọi API xin binding và nhận HTTP 202. Đã chắc có quyền kết nối chưa?  
**Đáp án:** Chưa. Cần operation và observed binding status xác nhận provider ACL/identity đã áp dụng.

**Câu 12.** Tại sao cross-environment binding cần kiểm soát?  
**Đáp án:** Vì có thể tạo truy cập từ staging vào dữ liệu production, vi phạm cách ly và policy.

**Câu 13.** Nếu broker được đổi từ provider A sang B, có cần đổi service ID và logical topic ID?  
**Đáp án:** Không nếu contract logic giữ nguyên; instance mapping và binding cần được migrate có kiểm soát.

**Câu 14.** Một team mất owner, logical topic vẫn có traffic. Có được tự xóa?  
**Đáp án:** Không. Cần tìm owner mới, duy trì hỗ trợ và xử lý dependency theo workflow.

**Câu 15.** Cùng dùng chung hạ tầng có đồng nghĩa dữ liệu được chia sẻ công khai?  
**Đáp án:** Không. Data access đòi hỏi hợp đồng, phân loại và quyền riêng.

## 24. Tổng kết và hướng áp dụng

**Tài nguyên dùng chung cần được mô hình hóa theo tầng và theo quan hệ**, không chỉ bằng một nhãn <code>shared</code>. Đội platform chịu trách nhiệm sản phẩm và hạ tầng dùng chung; service owner sở hữu nhu cầu logic; producer/data owner quyết định semantics và phạm vi dữ liệu; consumer owner quản lý workload và quyền sử dụng của mình. Mỗi quan hệ binding phải có identity, action, scope, lifecycle, policy và trạng thái quan sát được.

Một mô hình đúng kết hợp **ID ổn định**, **quyền tách biệt theo cấp**, **tenant/environment isolation**, **quota chống noisy neighbor**, **cost allocation**, **dependency graph**, **change impact assessment**, **reconciliation** và **deprovision có bảo vệ**. Nhờ đó, developer có thể tự xin topic, database hoặc kết nối qua golden path mà không được tự ý thay đổi broker/cluster chung; platform có thể nâng cấp, theo dõi và hỗ trợ tài nguyên mà vẫn nhìn rõ consumer nào chịu tác động.

Khi **service catalog** trở thành bản đồ chính xác của quyền sở hữu và tiêu thụ, **template** tạo ra các khai báo đúng scope, **self-service API** cấp binding có kiểm soát và guardrail được thực thi thực sự ở backend, IDP không chỉ tiết kiệm thao tác. Nó trở thành một **sản phẩm nội bộ đáng tin**, có khả năng quản trị thay đổi, bảo vệ dữ liệu, phân bổ chi phí và đo trải nghiệm nhà phát triển trong môi trường nhiều team cùng chia sẻ hạ tầng.
