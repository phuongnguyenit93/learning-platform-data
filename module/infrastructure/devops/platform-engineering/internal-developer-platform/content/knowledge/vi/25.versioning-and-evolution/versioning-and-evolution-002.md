# Thiết kế thay đổi tương thích với người dùng và công việc đang chạy

## 1. Vì sao một thay đổi đúng về kỹ thuật vẫn có thể làm gián đoạn người dùng?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi nền tảng phát triển, API, schema, project template, runtime profile, policy và provider adapter đều phải thay đổi. Thách thức không chỉ là phát hành phiên bản mới; thách thức là **phiên bản mới phải cùng tồn tại an toàn với client cũ, service cũ, job đang chạy và dữ liệu đã được ghi theo contract trước đó**.

Hãy xét hệ thống Checkout. orders-api được nâng để thêm trường fulfillmentRegion; payment-events-worker tiêu thụ event OrderCreated; một số consumer bên ngoài vẫn chạy image cũ; database đang có hàng triệu bản ghi theo schema trước; scheduled job daily-reconciliation bắt đầu lúc 01:00 và có thể chạy hơn một giờ. Nếu API mới bắt buộc client gửi field mới ngay lập tức, request từ mobile app cũ sẽ thất bại. Nếu producer phát event mới mà worker cũ không đọc được, message bị đưa vào dead-letter queue. Nếu database xóa cột cũ trước khi các pod cũ ngừng chạy, rollout có thể thành công một phần rồi lỗi. Nếu template mới thay workflow, repository hiện hữu không tự nhận cập nhật.

Một change có thể **được build, test và deploy thành công** nhưng vẫn gây gián đoạn do các phiên bản cùng tồn tại trong một khoảng thời gian. Rolling deployment, client cache, queue retention, batch jobs và regional rollout khiến trạng thái hỗn hợp này là điều bình thường.

**Thiết kế thay đổi tương thích là thiết kế cho giai đoạn chuyển tiếp, không chỉ cho trạng thái cuối.** Cần biết ai đang dùng contract cũ, các phiên bản nào có thể chạy đồng thời, dữ liệu nào đã được ghi, lúc nào có thể ngừng hỗ trợ phiên bản cũ và cách phục hồi nếu migration dừng giữa chừng.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân tích tác động thay đổi tới users, API clients, event consumers, workloads và dữ liệu đang tồn tại.
2. Phân biệt backward, forward, behavioral, temporal và operational compatibility.
3. Áp dụng mô hình Expand–Migrate–Contract cho API, event, database và configuration.
4. Triển khai rolling, canary, blue-green và feature flags mà vẫn hỗ trợ các phiên bản cùng tồn tại.
5. Thiết kế graceful shutdown, connection draining, queue handling và job coordination.
6. Xây compatibility tests, consumer inventory, rollout gates và deprecation windows.
7. Chọn rollback hoặc roll-forward dựa trên trạng thái dữ liệu và side effects.
8. Đưa compatibility vào self-service workflows, service catalog và operating model của IDP.

## 2. Compatibility là hợp đồng giữa các phiên bản cùng tồn tại

Một thay đổi tương thích phải được đánh giá theo **consumer, provider, thời điểm và trạng thái dữ liệu**.

| Loại tương thích | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Backward compatibility | Consumer mới có dùng được provider/schema cũ không? | App mới đọc được record chưa có fulfillmentRegion |
| Forward compatibility | Consumer cũ có chịu được provider/schema mới không? | Worker cũ bỏ qua field event optional mới |
| Behavioral compatibility | Kết quả có giữ semantics đã công bố không? | amount vẫn biểu diễn cùng đơn vị và quy tắc làm tròn |
| Source compatibility | Code cũ có compile với interface mới không? | SDK giữ method cũ trong support window |
| Binary/runtime compatibility | Artifact cũ có chạy với runtime mới không? | Workload cũ vẫn chạy sau node image upgrade |
| Temporal compatibility | Các version có thể cùng hoạt động trong rollout window không? | Pod v1 và v2 cùng nhận traffic |
| Operational compatibility | Service cũ có deploy, observe, drain và recover được không? | Runtime profile mới vẫn hỗ trợ health contract cũ |
| Data compatibility | Code cũ/mới có đọc và ghi được dữ liệu hiện hành không? | Hai release cùng hiểu schema DB trong migration |

Không phải mọi thay đổi cần tương thích vĩnh viễn. Mục tiêu là **giữ compatibility trong khoảng thời gian và phạm vi hỗ trợ đã công bố**, sau đó retire phiên bản cũ theo quy trình có bằng chứng.

### Compatibility có nhiều chiều

Một API có thể tương thích về JSON schema nhưng không tương thích về authorization. Một event có thể parse được nhưng consumer cũ xử lý sai semantics. Một image có thể chạy trên Kubernetes version mới nhưng readiness probe không còn phản ánh khả năng nhận traffic. Vì vậy, compatibility review phải bao gồm syntax, semantics, permissions, timing, performance, data và operations.

## 3. Xác định ai có thể bị ảnh hưởng trước khi thiết kế change

Không thể bảo vệ consumer mà mình không biết đang tồn tại. Trước khi thay contract, cần xây **consumer inventory** từ nhiều nguồn.

### Những nơi cần tìm

- Service catalog: service refs, owner, environment, dependencies và runtime profile.
- API gateway: request counts theo endpoint/client/API version.
- Schema registry: producer/consumer subscriptions và schema versions.
- Queue/broker: consumer groups, lag, retention và event age.
- Artifact/runtime inventory: image digest, deployment revision và pod versions.
- Repository metadata: template version, SDK/CLI version, generated config.
- Audit/change records: owner, approval, exceptions và migration status.
- Telemetry: dependency spans, client identifiers đã được chuẩn hóa và phân quyền.

### Consumer inventory mẫu

| Consumer | Owner | Contract hiện tại | Môi trường | Mức quan trọng | Bằng chứng gần nhất |
| --- | --- | --- | --- | --- | --- |
| Mobile checkout | Mobile Team | Orders API v1 | Production | Cao | Gateway usage |
| Web checkout | Web Team | Orders API v2 | Production | Cao | Client telemetry |
| payment-events-worker | Checkout | OrderCreated/v4 | Production | Cao | Broker subscription |
| daily-reconciliation | Finance | DB schema rev 18 | Production | Cao | Job/catalog metadata |
| Partner integration | Partner Ops | Orders API v1 | Production | Cao | API route usage |
| Test harness | Quality Engineering | API v2 | Staging | Trung bình | CI contract tests |

Bảng chỉ là ví dụ. Không ghi thông tin nhạy cảm như token, payload khách hàng hoặc danh tính cá nhân vào inventory phổ biến.

### Không coi một lần grep repository là inventory đầy đủ

Consumer có thể nằm trong mobile app đã phát hành, partner integration, scheduled job, BI/ETL pipeline, webhook hoặc binary không còn source trong tổ chức. Hãy kết hợp declared dependencies với runtime usage và owner confirmation. Nếu không thể quan sát consumer, ghi rõ phần không xác minh được và chọn compatibility window thận trọng.

## 4. Định nghĩa compatibility contract trước khi thay đổi

Một contract tốt trả lời:

- Interface/resource nào đang được hỗ trợ?
- Consumer nào được phép sử dụng?
- Field, default, enum và error semantics là gì?
- Phiên bản cũ và mới có thể cùng chạy trong bao lâu?
- Có yêu cầu migration dữ liệu không?
- Thay đổi có thể gây restart, reconnect, reschedule hoặc replay không?
- Health gates và acceptance criteria nào phải đạt?
- Khi nào phiên bản cũ bị deprecated/end-of-support?
- Ai quyết định rollback, roll-forward hoặc exception?

### Compatibility record minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ChangeCompatibilityPlan
metadata:
  changeId: checkout-orders-region-2026-12
  ownerRef: group:default/team-checkout
spec:
  target:
    serviceRef: component:default/orders-api
    contract: orders-api/v2
  coexistence:
    oldVersion: orders-api/v1
    newVersion: orders-api/v2
    minimumWindow: 30d
  data:
    strategy: expand-migrate-contract
    oldReadersSupported: true
  rollout:
    strategy: canary
    healthGateRef: orders-api-prod-gates
  retirement:
    oldContractEndOfSupport: "2027-03-01"
  evidence:
    consumerInventoryRef: change-records/checkout/consumers
    testPlanRef: change-records/checkout/compatibility-tests
~~~

Đây là schema IDP minh họa, không phải Kubernetes API. Ngày, cửa sổ và strategy phải được quyết định dựa trên consumer inventory, risk và tổ chức thực tế.

## 5. Nguyên tắc Expand–Migrate–Contract

**Expand–Migrate–Contract** là một mẫu thay đổi giúp hệ thống chuyển từ contract cũ sang contract mới trong khi vẫn giữ các consumer đang hoạt động.

~~~mermaid
flowchart LR
    A[Old contract in production] --> B[EXPAND: add compatible capability]
    B --> C[COEXIST: old and new versions work]
    C --> D[MIGRATE: move consumers and data]
    D --> E[VERIFY: prove old usage is gone]
    E --> F[CONTRACT: remove old capability]
    F --> G[New contract only]
~~~

### Ba giai đoạn

1. **Expand:** thêm field, endpoint, column, schema hoặc capability mới theo cách không làm hỏng consumer hiện tại.
2. **Migrate:** chuyển consumer, dữ liệu và workload theo cohort; trong thời gian này old/new versions cùng hoạt động.
3. **Contract:** chỉ xóa phần cũ sau khi đã chứng minh không còn consumer hợp lệ cần nó và recovery window đã được xem xét.

Mẫu này áp dụng cho API, event schema, database, config, template và platform capabilities. Nhưng chi tiết thực hiện khác nhau: database cần backfill/locking; event cần retention/replay; template cần generated-project migration; platform bundle cần controller/CRD upgrade order.

### Vì sao không làm tất cả trong một release?

Một release đồng thời thêm field mới, yêu cầu field đó, ngừng field cũ và xóa cột DB tạo ra một bước chuyển không có thời gian coexistence. Nếu bất kỳ consumer nào chậm nâng cấp, hệ thống bị gián đoạn. Tách thành các giai đoạn làm từng bước có thể kiểm chứng và phục hồi.

## 6. API evolution: thêm trước, chuyển consumer, rồi mới bỏ

Giả sử API hiện tại nhận:

~~~json
{
  "orderId": "ord-123",
  "shippingAddress": {
    "city": "Ho Chi Minh City"
  }
}
~~~

API mới muốn dùng fulfillmentRegion để định tuyến đơn hàng.

### Bước 1 — Expand contract

Thêm field mới dưới dạng optional hoặc có default được định nghĩa. API tiếp tục chấp nhận request cũ.

~~~json
{
  "orderId": "ord-123",
  "shippingAddress": {
    "city": "Ho Chi Minh City"
  },
  "fulfillmentRegion": "south"
}
~~~

Server phải có semantics rõ khi field vắng mặt: suy ra từ địa chỉ, dùng default, hay trả validation error theo client/version. Không để mỗi service instance suy luận khác nhau.

### Bước 2 — Migrate consumers

- Cập nhật web/mobile/partner clients để gửi field mới.
- Đo usage theo API version và client cohort.
- Kiểm tra server xử lý request cũ và mới giống contract đã công bố.
- Cập nhật SDK và examples.
- Giữ API response cũ trong coexistence window.

### Bước 3 — Contract

Khi consumer inventory xác nhận không còn client hợp lệ gửi request cũ, có thể chuyển field thành required hoặc loại bỏ API v1 theo sunset policy. Cần thông báo, usage evidence, exception process và rollback/recovery plan.

### Đừng biến optional thành required ngay lập tức

Một client có thể cache schema hoặc phát hành app theo chu kỳ nhiều tuần. Partner có thể có release process dài hơn. API server phải hỗ trợ cả hai request shapes trong cửa sổ chuyển đổi đã cam kết.

## 7. Response evolution: unknown fields, enum và defaults

Client thường có assumptions ẩn trong parser hoặc exhaustive switch.

| Thay đổi | Rủi ro | Cách thiết kế |
| --- | --- | --- |
| Thêm response field | Parser strict có thể reject | Client bỏ qua unknown fields hoặc schema mode tolerant |
| Thêm enum value | Switch exhaustive có thể crash | Có UNKNOWN/fallback behavior |
| Field nullable mới | Client không xử lý null | Công bố nullability và test |
| Đổi default | Behavior thay dù request không đổi | Explicit opt-in hoặc API major |
| Đổi đơn vị | Sai nghiệp vụ mà parse vẫn pass | Field mới/contract mới, không tái sử dụng tên |
| Đổi thứ tự array | Consumer dựa vào index có thể lỗi | Công bố ordering semantics |
| Thêm pagination | Client chỉ đọc trang đầu | Giữ behavior cũ hoặc versioned contract |

### Enum phải có unknown path

Ví dụ response cũ chỉ có PENDING, CONFIRMED, CANCELLED. API mới thêm REVIEW_REQUIRED. Client cũ cần hiển thị trạng thái fallback và không thực hiện hành động nguy hiểm. Nếu client coi mọi giá trị chưa biết là CONFIRMED, schema vẫn parse nhưng behavior sai.

### Default là một phần của contract

Đổi default timeout từ 2 giây sang 10 giây có thể làm request tồn tại lâu hơn, tăng connection occupancy và thay retry behavior. Đổi default exposure từ internal sang public có thể là thay đổi bảo mật nghiêm trọng. Defaults cần được version hóa, materialize hoặc thay bằng explicit opt-in.

## 8. Event schema: hỗ trợ producer và consumer cũ cùng chạy

Trong hệ thống event-driven, producer và consumer deploy độc lập. Một topic có thể chứa message cũ trong retention window, message mới từ producer mới và retry từ dead-letter queue.

### Kịch bản

- Producer v1 phát OrderCreated/v4.
- Consumer worker v1 đọc schema v4.
- Producer v2 muốn thêm fulfillmentRegion.
- Consumer worker v2 biết schema v5.

Nếu producer v2 phát schema v5 ngay khi consumer v1 vẫn chạy, consumer cũ có thể parse fail hoặc bỏ qua field cần thiết.

### Quy trình an toàn

1. Publish schema v5 với field optional, semantics rõ.
2. Nâng consumer trước để đọc cả v4 và v5.
3. Xác minh consumer v2 hoạt động với message cũ trong queue/replay.
4. Nâng producer để phát v5.
5. Theo dõi parse errors, retries, DLQ và business outcomes.
6. Chờ retention/replay window và consumer inventory.
7. Ngừng v4 sau khi không còn message/consumer cần nó.

### Không chỉ kiểm tra message mới

Queue có thể chứa message cũ hàng ngày hoặc hàng tuần. Replay từ DLQ hoặc archive có thể đưa schema cũ trở lại sau khi producer đã nâng. Consumer nên hỗ trợ các schema trong retention/replay contract hoặc có converter được kiểm soát.

### Idempotency và ordering

Khi migrate consumer, có thể old/new consumers cùng chạy hoặc message bị redeliver. Dùng event ID/idempotency key, transactional outbox/inbox khi phù hợp, và hiểu ordering theo partition/key. Không để dual consumers tạo cùng side effect hai lần.

## 9. Database schema: giữ code cũ và mới tương thích với dữ liệu

Database thường có nhiều app versions truy cập đồng thời trong rolling deployment. Migration phải cho phép code cũ và mới hoạt động trong khoảng coexistence.

### Ví dụ: đổi customer_name thành display_name

**Expand:** thêm cột mới nullable, giữ cột cũ.

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

**Migrate:** app mới đọc display_name nếu có, fallback customer_name; trong giai đoạn chuyển có thể ghi cả hai thông qua một cơ chế được kiểm soát. Backfill dữ liệu cũ theo batch, checkpoint và verify.

**Contract:** sau khi tất cả readers/writers/reporting jobs đã chuyển, dữ liệu được xác minh và rollback window đã qua, ngừng ghi cột cũ rồi mới xóa.

~~~sql
-- Chỉ thực hiện sau khi consumer inventory và validation đạt.
ALTER TABLE customers
DROP COLUMN customer_name;
~~~

Lệnh contract trên chỉ minh họa. Database engine có lock/transaction/DDL behavior khác nhau; cần kiểm tra execution plan, lock duration, replication lag, index build và rollback semantics trước production.

### Tránh dual-write không nhất quán

Nếu app ghi hai cột trong hai thao tác độc lập, một thao tác có thể thành công còn thao tác kia thất bại. Cân nhắc transaction, trigger tạm thời, outbox, một source of truth hoặc write-through logic có reconciliation. Chọn phương án có thể quan sát và loại bỏ sau migration; không giữ dual-write vô thời hạn.

### Backfill cần có giới hạn

- Batch size và rate limit.
- Checkpoint/resume.
- Idempotency.
- Lock/replication lag monitoring.
- Error handling và retry.
- Data validation trước/sau.
- Stop condition và owner.
- Khả năng chạy lại mà không nhân đôi dữ liệu.

## 10. Configuration evolution: không để default mới thay đổi workload cũ

Một runtime profile hoặc config schema có thể thay đổi default CPU, timeout, replica count, health path, endpoint exposure hoặc retry. Những thay đổi này có thể tác động workload đang chạy dù app không deploy.

### Chiến lược

- Pin profile version cho workload production.
- Thêm field mới optional trước khi yêu cầu.
- Giữ default cũ trong version cũ.
- Dùng migration explicit để chuyển workload sang profile mới.
- Hiển thị diff/default changes trong portal.
- Revalidate environment constraints trước apply.
- Ghi desired và observed profile version.

### Ví dụ

Workload dùng http-standard@3.2 có terminationGraceSeconds=30. Profile 4.0 muốn tăng lên 60 giây. Đừng âm thầm thay mọi workload đã pin 3.2. Publish profile 4.0, giải thích tác động đến rollout/drain, cho developer thử trên staging và promote sau khi SLO/termination tests đạt.

## 11. Rolling deployment: thiết kế cho hai phiên bản chạy đồng thời

Rolling deployment thay instance theo từng đợt. Trong một khoảng thời gian, old và new pods cùng nhận traffic hoặc cùng tham gia xử lý queue.

~~~mermaid
flowchart TD
    A[All instances v1] --> B[Start v2 instances]
    B --> C[Wait for v2 readiness]
    C --> D[Route eligible traffic to v2]
    D --> E[Drain v1 instances]
    E --> F[Verify no v1 instances remain]
    F --> G[All instances v2]
~~~

### Điều kiện cần

- v1 và v2 tương thích với cùng database schema trong coexistence window.
- API clients có thể gọi cả hai versions hoặc route theo contract.
- Session/cache format không khiến instance v1 không đọc được dữ liệu v2 ghi.
- Event producer/consumer xử lý schema trong giai đoạn mixed-version.
- Readiness chỉ pass khi instance thực sự nhận được công việc.
- Capacity đủ để chạy surge/overlap.
- Rollback v1 vẫn hoạt động với state đã được v2 tạo ra.

### Rolling update không tự bảo đảm zero downtime

Nếu v2 ghi dữ liệu mà v1 không đọc được, traffic quay lại v1 có thể làm lỗi. Nếu cả hai version cùng chạy background scheduler mà không có leader/lease, job có thể chạy hai lần. Nếu readiness sai, load balancer có thể route vào instance chưa sẵn sàng.

**Compatibility phải được kiểm tra ở trạng thái mixed-version**, không chỉ test từng version riêng.

## 12. Blue-green và canary: chuyển traffic có kiểm soát

| Strategy | Cách triển khai | Điều kiện tương thích |
| --- | --- | --- |
| Rolling | Thay instances dần | Old/new cùng tồn tại và chia sẻ state an toàn |
| Blue-green | Chạy hai fleet rồi chuyển traffic | Data/schema tương thích với cả hai fleet |
| Canary | Chuyển một cohort traffic nhỏ | Có metrics theo revision/cohort |
| Shadow | Copy traffic sang bản mới | Bản shadow không tạo side effects |
| Feature flag | Deploy code nhưng bật behavior theo cohort | Code hỗ trợ cả hai behavior trong thời gian flag tồn tại |

### Canary không chỉ là tỷ lệ traffic

Cần chọn cohort có ý nghĩa: region, tenant, client version, request class hoặc internal users. Đo error rate, latency, business outcomes, dependency load và security events theo cohort. Với traffic nhỏ, kết hợp synthetic/contract tests và không kết luận từ một vài request.

### Blue-green có thể làm lộ data incompatibility

Green có thể chạy tốt khi traffic mới được chuyển, nhưng nếu rollback sang blue thì blue phải đọc được dữ liệu green đã ghi. Vì vậy, trước cutover phải có data compatibility plan và rollback rehearsal.

## 13. Feature flags: tách deploy khỏi release

Feature flag cho phép deploy code hỗ trợ behavior mới trước khi bật cho người dùng. Đây là công cụ hữu ích để kiểm soát rollout, nhưng flag cũng tạo thêm state cần quản lý.

### Một quy trình

1. Deploy code có cả old/new path.
2. Mặc định flag ở trạng thái an toàn.
3. Bật cho internal cohort hoặc tenant nhỏ.
4. Quan sát SLI/business metrics.
5. Mở rộng theo tỷ lệ/cohort.
6. Tắt flag nếu có regression.
7. Sau khi ổn định, xóa old path và flag theo deadline.

### Metadata cho feature flag

- Owner.
- Mục đích và ticket/change record.
- Default state.
- Allowed environments/cohorts.
- Expiry/review date.
- Kill switch behavior.
- Metrics/alerts liên quan.
- Data migration dependency.
- Removal condition.

### Không dùng flag để thay thế authorization

Một security control hoặc quyền truy cập không nên phụ thuộc vào flag mà app developer có thể bật tùy ý. Flag có thể điều khiển rollout feature; authorization vẫn phải được enforce bằng identity/policy ở backend.

### Flag debt

Flag tồn tại lâu làm tăng số combination cần test. Cần owner, expiration và dashboard flag cũ. Không chỉ tạo flag mới mà quên xóa old branch sau khi rollout kết thúc.

## 14. Graceful shutdown: bảo vệ công việc đang xử lý

Một workload cần dừng có kiểm soát khi rollout, node drain, autoscaling hoặc maintenance. Process bị kill đột ngột có thể làm mất request, message hoặc transaction đang xử lý.

### Trình tự shutdown cho HTTP service

1. Nhận tín hiệu termination.
2. Đánh dấu instance không còn nhận request mới (readiness false).
3. Chờ routing/load balancer cập nhật endpoint state.
4. Ngừng accept connection mới theo semantics server.
5. Drain request/connection đang xử lý trong budget cho phép.
6. Flush telemetry/buffer cần thiết.
7. Đóng dependency connections.
8. Thoát trước termination deadline; nếu hết hạn, process có thể bị force kill.

### Kubernetes lifecycle cần được tính tới

Kubernetes có thể chạy preStop hook trước khi gửi SIGTERM; thời gian hook được tính trong termination grace period. Endpoint removal và proxy/load balancer propagation không phải lúc nào cũng tức thời. Hãy thiết kế drain delay dựa trên dataplane thực tế, không chỉ thêm một sleep dài tùy ý.

### Ví dụ workload settings

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/drain"]
~~~

Đây là ví dụ minh họa. Command phải tồn tại trong image, idempotent và không vượt budget. Ứng dụng vẫn phải xử lý SIGTERM đúng; hook không thay thế lifecycle logic trong process.

## 15. Connection draining và long-lived sessions

HTTP keep-alive, WebSocket, gRPC streams và database connections có thể sống lâu hơn một request thông thường.

### Cần định nghĩa

- Thời gian ngừng nhận connection mới.
- Maximum request/stream duration.
- Behavior khi server bắt đầu shutdown.
- Client reconnect/backoff strategy.
- Session affinity và session state location.
- Deadline để hoàn tất hoặc cancel operation.
- Cách báo client về retryable/non-retryable failure.

### Không giữ session state chỉ trong memory nếu cần rollout an toàn

Nếu request tiếp theo phải quay về đúng pod cũ mới tìm được session, rollout hoặc reschedule có thể làm mất trạng thái. Cân nhắc external session store, stateless token hoặc replication phù hợp. Dữ liệu session external cũng cần schema compatibility giữa old/new app versions.

### Retry không phải giải pháp cho mọi disconnect

Client chỉ nên retry operation an toàn/idempotent hoặc có idempotency key. Retry một POST thanh toán sau khi connection mất có thể tạo side effect trùng nếu server đã commit nhưng response chưa tới client.

## 16. Queue worker: dừng nhận việc mới và hoàn tất công việc đang làm

Worker rollout có rủi ro khác HTTP API vì message có thể đang leased, invisible hoặc đã được nhận nhưng chưa ack.

### Shutdown sequence

1. Stop polling/receiving message mới.
2. Giữ lease/visibility timeout cho in-flight message nếu broker yêu cầu.
3. Hoàn tất công việc đang xử lý trong thời hạn cho phép.
4. Commit transaction/side effects theo idempotency contract.
5. Ack message sau khi durable completion.
6. Nếu không thể hoàn tất, release/nack/để visibility timeout hết theo policy.
7. Thoát trước khi runtime force terminate.

### Các invariants

- Không ack trước khi kết quả đã durable.
- Redelivery không được tạo duplicate side effects.
- Old/new worker versions phải đọc event schema trong coexistence window.
- Concurrency/partition ownership phải tránh xử lý trùng ngoài contract.
- Retry/backoff và DLQ phải có giới hạn, alert và replay procedure.

### Rolling worker deployment

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W1 as Worker v1
    participant W2 as Worker v2
    W1->>Q: Receive message M1
    W2->>Q: Start and become ready
    W1->>Q: Stop fetching new messages
    W1->>W1: Finish M1 and persist result
    W1->>Q: Ack M1
    Q->>W2: Deliver next message M2
    W1->>W1: Exit gracefully
~~~

Nếu worker v2 phát message schema mới, producer/consumer compatibility phải được triển khai theo thứ tự đã kiểm chứng. Không nâng producer trước khi consumer có khả năng đọc message mới.

## 17. Scheduled jobs và công việc chạy dài

Một scheduled job có thể bắt đầu trước khi deployment mới diễn ra và hoàn tất sau khi deployment đã đổi. Cần biết job instance đang chạy dùng artifact/config revision nào.

### Những trường nên ghi cho mỗi run

- Run ID và logical period key.
- Artifact digest và config revision.
- Schedule version/timezone.
- Start/end time và deadline.
- Attempt/retry count.
- Lock/lease owner và fencing token nếu có.
- Input snapshot/reference.
- Output validation status.
- Recovery/checkpoint state.

### Chọn behavior khi deploy

- **Allow old run to finish:** phù hợp nếu old/new code có thể cùng đọc/ghi schema và không xung đột.
- **Wait for completion before rollout:** phù hợp job ngắn, có deadline rõ.
- **Cancel and resume:** chỉ an toàn nếu checkpoint và side effects idempotent.
- **Run new version in parallel:** cần partitioning hoặc isolation để không xử lý trùng.

### Ngăn hai scheduler chạy cùng kỳ

Dùng distributed lock/lease hoặc scheduler semantics có uniqueness theo logical period. Một lock cần fencing token/lease expiry phù hợp để process cũ không tiếp tục ghi sau khi mất quyền. Không chỉ dựa vào local mutex trong một pod.

## 18. Stateful workloads và protocol compatibility

Stateful service khó rollout hơn stateless API vì có state trên disk, replication protocol, leader election và write ordering.

### Các câu hỏi

- Binary mới có đọc format data cũ không?
- Binary cũ có đọc format data mới không?
- Có yêu cầu nâng từng node theo thứ tự không?
- Replication protocol giữa old/new versions có tương thích không?
- Có thể downgrade sau khi metadata/data format được nâng không?
- Backup/restore có cùng version compatibility không?
- Quorum và leader election chịu được rolling restart không?

### Upgrade protocol

Thực hiện theo tài liệu của database/broker/operator cụ thể. Một số hệ thống hỗ trợ rolling upgrade theo version-skew policy; một số yêu cầu intermediate version hoặc full stop. **Không suy luận downgrade support từ việc image cũ vẫn tồn tại trong registry.**

### Snapshot và restore

Trước thay đổi format không tương thích, cần backup/snapshot và restore rehearsal. Snapshot thành công không đủ; phải kiểm tra có thể khôi phục bằng version dự kiến và dữ liệu/business state hợp lệ.

## 19. Cache và session compatibility

Cache thường bị bỏ qua trong compatibility planning nhưng có thể khiến version mới và cũ hiểu cùng một key khác nhau.

### Rủi ro

- Serialization format thay đổi.
- Key naming/namespace không versioned.
- Old app đọc object mới thiếu field.
- New app ghi cache mà old app không hiểu.
- Cache invalidation làm tăng tải DB.
- Session/token format đổi trong lúc user session còn sống.

### Chiến lược

- Version cache key hoặc payload schema khi cần.
- Hỗ trợ đọc cả old/new format trong migration window.
- Dùng cache-aside và fallback nguồn dữ liệu có kiểm soát.
- TTL đủ để old entries tự hết hạn nếu semantics phù hợp.
- Không coi cache là nguồn dữ liệu duy nhất nếu không có durability contract.
- Có rate limit/warm-up khi invalidation diện rộng.

Một cách thường dùng là dual-read (new key trước, fallback old key), write-new và backfill/warm, sau đó ngừng old read khi usage về 0. Nhưng dual-read cũng có cost/latency; cần expiry và telemetry.

## 20. Identity, token và certificate compatibility

Một thay đổi về issuer, audience, claim, signing key hoặc TLS trust có thể làm client/workload cũ mất kết nối dù API schema không đổi.

### Thay đổi key/certificate

1. Publish trust cho key/certificate mới trước khi bắt đầu ký bằng nó.
2. Cho verifier chấp nhận old và new trong overlap window.
3. Chuyển issuer/signing workloads theo cohort.
4. Theo dõi auth failures và token age.
5. Chờ token cũ hết hạn hoặc revoke theo policy.
6. Gỡ trust cũ sau khi consumer inventory xác nhận không còn dùng.

### Token claim evolution

Không đổi tên claim bắt buộc hoặc audience đột ngột. Có thể thêm claim optional, cập nhật consumer đọc cả hai và sau đó chuyển issuer. Unknown claims nên được xử lý theo contract; authorization không được suy đoán từ claim thiếu.

### Emergency revocation

Nếu key bị compromise, overlap window có thể không an toàn. Security Incident Commander có thể yêu cầu revoke khẩn cấp, chấp nhận impact và có communication/recovery plan. Compatibility không được dùng làm lý do giữ credential bị xâm phạm.

## 21. Network, DNS và endpoint changes

Đổi hostname, certificate, gateway, egress route hoặc service discovery có thể tác động client cache và connection pool.

### Mẫu chuyển hostname

- Publish hostname mới và cấp certificate/trust trước.
- Cho client resolve và kết nối cả hostname cũ/mới nếu có thể.
- Chuyển producer/server sang endpoint mới.
- Đo traffic hostname cũ.
- Giảm TTL chỉ khi resolver/client behavior được hiểu; TTL thấp không buộc mọi client refresh đúng lúc.
- Giữ endpoint cũ trong deprecation window.
- Gỡ route cũ sau usage verification.

### DNS không phải instant switch

Client có thể cache DNS lâu hơn TTL, dùng connection pool giữ IP cũ hoặc có resolver riêng. Một DNS record đã đổi không chứng minh tất cả connections đã chuyển. Hãy kết hợp DNS, TLS, route, connection drain và client telemetry.

### Egress allowlist

Khi đổi IP hoặc domain dependency, cần update allowlist trước khi chuyển traffic. Không yêu cầu app team tự sửa shared CNI/DNS policy trong một release ứng dụng; use approved network binding/capability.

## 22. Policy và security control changes

Một policy mới có thể làm workload cũ không còn được deploy hoặc bị admission deny. Đây là thay đổi behavior dù application code không đổi.

### Policy rollout theo giai đoạn

1. Inventory workloads và evaluate policy ở audit/report mode.
2. Phân loại findings: true violation, false positive, exception hợp lệ.
3. Công bố policy version, reason codes và deadline.
4. Cung cấp remediation templates và migration guidance.
5. Enforce trên sandbox/canary cohort.
6. Mở rộng production theo risk và severity.
7. Theo dõi denied operations, runtime violations và exceptions.
8. Retire exceptions có thời hạn.

### Không grandfather mọi thứ vô thời hạn

Một policy có thể cần chặn deploy mới nhưng cho workload hiện tại một remediation window. Nếu risk nghiêm trọng, cần enforcement ngay theo incident/security authority. Ghi rõ policy áp dụng cho new create, update, admission of existing pods hay runtime enforcement; các điểm này có semantics khác nhau.

### Developer cần thấy lý do

Portal nên hiển thị rule ID, affected field/resource, scope, evidence và remediation. Không chỉ trả POLICY_DENIED. Nhưng không tiết lộ nội dung policy bí mật hoặc cho phép user suy ra cách bypass.

## 23. Runtime profile và provider capability evolution

IDP có thể hỗ trợ Kubernetes, VM, managed container và serverless. Một profile mới có thể bỏ field hoặc thay default mà một provider adapter chưa hỗ trợ.

### Compatibility review

- API/schema version nào được chấp nhận?
- Provider adapter versions nào implement field?
- Runtime profile nào vẫn được supported?
- Environment/region nào có capability?
- Có behavior difference nào giữa providers?
- Existing workloads có bị mutate không?
- Controller có reconcile lại workload cũ không?
- Rollback profile có giữ được state mới không?

### Fail closed với field không hỗ trợ

Nếu intent yêu cầu node affinity nhưng serverless provider không có khái niệm node, API phải báo UNSUPPORTED_CAPABILITY. Không silently ignore field rồi báo workload ready. Có thể gợi ý profile/provider khác nhưng phải giữ rõ semantics.

### Existing workload không tự nâng profile

Một runtime profile version mới chỉ áp dụng cho workload đã pin/được migrate theo policy. Không thay mọi workload bằng alias stable nếu consumer không có quyền/khả năng kiểm tra tác động.

## 24. Template và generated project compatibility

Template mới có thể sinh project dùng API, SDK, runtime profile hoặc CI workflow mới. Các project đã sinh vẫn có owner và customization riêng.

### Hai lifecycle khác nhau

- **Template release:** quyết định nội dung cho project tạo mới.
- **Generated project migration:** cập nhật repository đang tồn tại.

Khi template 3.0 thay workload-api/v1 bằng v2, project hiện tại vẫn có thể gửi v1. Backend phải tiếp tục hỗ trợ v1 trong support window hoặc migration tool phải nâng repository trước khi sunset.

### Migration PR an toàn

- Xác định template version và generated file ownership.
- Preview diff với repo thực.
- Không ghi đè customizations.
- Chạy codemod có test fixtures.
- Build/test/lint/security scan sau migration.
- Tạo PR cho owner review.
- Ghi source/target version và operation ID.
- Theo dõi environment rollout, không chỉ PR merge.

## 25. Compatibility windows và deprecation policy

Một compatibility window là khoảng thời gian old/new contracts cùng được hỗ trợ. Nó cần dựa trên **consumer release cadence, data retention, replay horizon, job duration và operational recovery window**.

### Cách chọn thời lượng

Xem xét:
- Mobile/client update adoption và app-store release delays.
- Partner onboarding/change windows.
- Event retention và DLQ replay age.
- Long-running job duration.
- Database backfill/migration duration.
- Regional rollout duration.
- Audit/compliance retention.
- Incident rollback window.
- Security urgency và vulnerability exposure.

Không chọn 30 ngày chỉ vì đó là con số mặc định. Với một consumer external release mỗi quý, 30 ngày có thể quá ngắn; với credential compromise, overlap window dài có thể không chấp nhận được.

### Deprecation notice cần có

- Contract/artifact và version bị ảnh hưởng.
- Lý do thay đổi.
- Replacement/target version.
- Announcement, deprecation, end-of-support và removal dates.
- Consumer inventory/usage evidence.
- Migration guide/tooling.
- Support route và exception expiry.
- Consequence khi hết hạn.

## 26. Rollback và roll-forward: biết state đã thay đổi tới đâu

Rollback an toàn khi phiên bản cũ còn tương thích với state hiện tại. Nếu migration đã xóa field, chuyển format hoặc tạo side effect mới, rollback image có thể không đủ.

### Ma trận quyết định

| Trạng thái | Hướng xử lý thường cân nhắc |
| --- | --- |
| Code mới chưa nhận traffic, data chưa đổi | Rollback code/config thường đơn giản |
| Code mới đã ghi field mới nhưng old code bỏ qua được | Có thể rollback sau khi xác minh |
| Schema đã contract/xóa cột cũ | Roll-forward hoặc restore/migration ngược có kiểm chứng |
| Event mới đã publish và nằm trong queue | Giữ consumer hiểu schema hoặc converter/replay plan |
| Side effects bên ngoài đã xảy ra | Compensating action/idempotent correction |
| Policy mới chặn workload cũ | Remediation/exception hoặc controlled rollback policy |
| Key bị compromise | Revoke khẩn cấp; không giữ compatibility trust cũ |
| Shared platform upgrade có state migration | Theo vendor/platform recovery contract |

### Rollback plan phải định nghĩa trước

- Trigger và threshold.
- Decision owner.
- Target revision.
- Data/schema compatibility.
- Traffic/queue handling.
- Side effects/compensation.
- Verification signals.
- Stop condition và roll-forward fallback.

**Git revert không phải rollback tổng thể.** Nó chỉ đổi source revision; provider state, database, messages, cache, external effects và credentials có thể đã thay đổi.

## 27. Consumer-driven contract tests và compatibility suites

Test một version mới riêng lẻ không chứng minh nó tương thích với version cũ.

### Test matrix

| Test | Điều cần chứng minh |
| --- | --- |
| Old consumer × new provider | Backward compatibility |
| New consumer × old provider | Forward compatibility |
| Old app × expanded DB schema | Old code vẫn hoạt động |
| New app × old/new data records | Mixed data compatibility |
| Old/new producer × old/new consumer | Event coexistence |
| Old/new pods during rolling update | Temporal compatibility |
| New runtime profile × old workload | Operational compatibility |
| New policy × existing workload | Enforcement/exception behavior |
| Rollback old app after new writes | Recovery compatibility |
| Long-running job across deploy | Work completion correctness |

### Contract tests ở CI

- Schema compatibility diff.
- Provider contract tests.
- Consumer-driven contracts.
- Golden fixtures của payload cũ.
- Database migration tests trên snapshot/representative data.
- Generated template project build.
- Adapter conformance tests.
- Runtime mixed-version test.
- Security negative tests.

Không cần test mọi tổ hợp vô hạn; chọn matrix theo criticality, version support window và failure mode. Nhưng phải test **các trạng thái coexistence có thể xảy ra thật**, không chỉ latest-to-latest.

## 28. Staging và production-like validation

Staging nên mô phỏng các điều kiện có thể làm compatibility thất bại:
- Phiên bản client/consumer cũ còn được hỗ trợ.
- Dữ liệu có cả old/new records.
- Queue có message cũ và DLQ replay.
- Workload có connection dài và job đang chạy.
- Policy/quota/network khác production.
- Traffic/capacity đủ để kiểm tra surge và drain.
- Provider/runtime versions giống production trong compatibility matrix.

Không phải staging phải chứa bản sao dữ liệu production. Dùng synthetic/masked data với phân bố và edge cases phù hợp. Kiểm tra cả permission và secret bindings của staging; tránh dùng credentials production để làm test giống thật.

### Rehearsal cần có

- Upgrade theo đúng thứ tự production.
- Pause/resume ở giữa từng phase.
- Simulate partial failure.
- Rollback/roll-forward.
- Verify data và business invariants.
- Record duration và resource/cost impact.

## 29. Observability cho mixed-version operation

Trong rollout, dashboard chỉ có service-level aggregate có thể che lỗi ở cohort mới.

### Labels và dimensions hữu ích

- Service/environment/region.
- Artifact digest hoặc release ID (dùng dimension có cardinality được kiểm soát).
- API/schema version.
- Runtime profile/provider adapter version.
- Deployment cohort/revision.
- Client class hoặc consumer group.
- Operation status/reason code.

Không đưa user ID, order ID, token hoặc raw payload vào metric labels. Correlation IDs có thể nằm trong logs/traces được phân quyền.

### Theo dõi những gì?

- Request success/latency theo API version và cohort.
- Error code/unknown enum/validation failure.
- Event parse errors, retries, oldest message age, DLQ.
- Old/new DB reads/writes và backfill progress.
- Job duration/deadline/output validation.
- Readiness/drain duration/forced termination.
- Auth failures và certificate/token version.
- Policy deny rate.
- Consumer usage của old contract.
- Rollback and recovery status.

### Không có telemetry không đồng nghĩa pass

Nếu canary collector mất dữ liệu, rollout gate phải chuyển UNKNOWN/PAUSED hoặc yêu cầu kiểm tra khác. Không dùng số liệu xanh từ trước deployment làm bằng chứng cho revision mới.

## 30. Migration state machine và self-service operations

IDP có thể biểu diễn migration như một operation có thể theo dõi thay vì một script không có trạng thái.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> PLANNED
    PLANNED --> VALIDATED
    VALIDATED --> EXPANDING
    EXPANDING --> MIGRATING
    MIGRATING --> VERIFYING
    VERIFYING --> CONTRACT_READY
    CONTRACT_READY --> CONTRACTING
    CONTRACTING --> COMPLETED
    VALIDATED --> BLOCKED
    MIGRATING --> PAUSED
    VERIFYING --> PAUSED
    PAUSED --> MIGRATING
    PAUSED --> ROLLING_BACK
    ROLLING_BACK --> RECOVERED
    CONTRACTING --> PARTIAL_FAILURE
~~~

### Operation record cần có

- Operation ID, service, owner và environment.
- Source/target contract versions.
- Consumer inventory snapshot.
- Expected revision và compatibility plan.
- Migration steps, preconditions và postconditions.
- Data/schema state và checkpoint.
- Approvals/exceptions.
- Logs, metrics và provider resource IDs.
- Current phase, failure reason và recovery action.

### API minh họa

~~~text
POST /v1/compatibility-plans
POST /v1/migrations/{migrationId}/validate
POST /v1/migrations/{migrationId}/apply
GET  /v1/migrations/{migrationId}
POST /v1/migrations/{migrationId}/pause
POST /v1/migrations/{migrationId}/resume
~~~

Các endpoint chỉ minh họa. Apply cần authorization, idempotency key, expected revision, policy re-evaluation và audit. Một retry không được chạy backfill hoặc side effect lần hai ngoài semantics đã định nghĩa.

## 31. Thay đổi không tương thích khẩn cấp

Có những trường hợp không thể duy trì compatibility window: credential bị compromise, vulnerability đang bị khai thác, data exposure, protocol bị lỗi nghiêm trọng hoặc provider yêu cầu retire ngay.

### Emergency change cần cân bằng

- Xác định risk nếu tiếp tục hỗ trợ old behavior.
- Xác định affected consumers và user impact.
- Chọn phạm vi revoke/block tối thiểu đủ giảm risk.
- Chuẩn bị fallback/migration path nếu có thể.
- Có Incident/Security decision owner.
- Thông báo và escalation nhanh.
- Ghi exception/decision/audit.
- Theo dõi failed requests/workloads và hỗ trợ recovery.
- Sau sự cố, bổ sung compatibility tests hoặc architecture change.

Không dùng compatibility như lý do trì hoãn security revocation. Nhưng cũng không bỏ qua tác động: cần có phương án để consumer được nâng cấp và phục hồi có trật tự.

## 32. Thay đổi platform capability mà không phá workloads

Một runtime platform có thể nâng Kubernetes, CNI, gateway, admission, telemetry collector, CSI hoặc provider adapter. Các thay đổi này thường ảnh hưởng nhiều service cùng lúc.

### Quy trình

1. Inventory clusters, capabilities và consumers.
2. Kiểm tra API deprecations, CRDs, provider/runtime support.
3. Xác định workload versions cần migration.
4. Chạy policy audit và compatibility suite.
5. Nâng sandbox/canary cluster.
6. Test HTTP, worker, scheduled job và stateful workloads.
7. Rollout theo cluster/zone/tenant.
8. Verify SLO, DNS, gateway, storage, identity và telemetry.
9. Cập nhật capability registry và observed versions.
10. Retire old bundle sau khi consumers đã migration.

### Không nâng mọi thành phần trong một change không thể tách

Nếu CNI, gateway, collector và node image cùng đổi, khi có lỗi sẽ khó xác định nguyên nhân. Chia release theo dependency và blast radius; nếu phải bundle chúng, cần integration evidence và rollback/roll-forward plan cho cả tập.

## 33. Case study: thêm vùng fulfillment cho Checkout mà không dừng hệ thống

**Bối cảnh:** orders-api lưu customer_name, payment-events-worker đọc event OrderCreated/v4, daily-reconciliation đọc database theo lịch. Checkout muốn thêm fulfillmentRegion để định tuyến đơn hàng.

### Bước 1 — Inventory và contract

Team xác định mobile/web/partner clients, worker consumers, BI jobs và reconciliation job. API v1 vẫn phải nhận request cũ. DB có nhiều record chưa có region. Event v4 đang nằm trong broker retention window.

### Bước 2 — Expand database và API

DB thêm fulfillment_region nullable. API thêm field optional, có fallback logic được kiểm thử. API response có thể trả field mới nhưng client cũ phải bỏ qua unknown fields. Không xóa customer_name hay yêu cầu mọi client gửi region ngay.

### Bước 3 — Nâng consumers trước producer

Worker v2 được deploy để đọc event v4 và v5; test replay message cũ và idempotency. Reconciliation job được nâng để đọc record thiếu region theo quy tắc fallback và ghi rõ data-quality metrics.

### Bước 4 — Backfill dữ liệu

Chạy backfill theo batch với checkpoint, rate limit và validation. Đối chiếu số lượng record, region mapping và exception records. Không bật routing mới cho record chưa xác định region nếu business rule yêu cầu manual review.

### Bước 5 — Migrate clients và producer

Web/mobile/partner được nâng theo cohort để gửi fulfillmentRegion. API usage telemetry cho biết client nào còn dùng request cũ. Producer phát event v5 khi consumers đã sẵn sàng; worker tiếp tục đọc v4 trong retention/replay window.

### Bước 6 — Canary business behavior

Bật routing mới cho một cohort nhỏ. Theo dõi order success, fulfillment latency, misrouted orders, worker lag, retry/DLQ và database load. Nếu business outcome xấu, tắt feature flag và quay lại fallback path; giữ schema expanded để không mất dữ liệu.

### Bước 7 — Contract

Sau khi mọi client đã chuyển, queue không còn message v4 trong replay window và jobs/reporting đã migration, team mới:
- Đánh dấu API v1/field cũ deprecated.
- Ngừng ghi cột customer_name theo kế hoạch.
- Xóa field/cột cũ ở change riêng sau recovery window.
- Retire event schema v4 sau consumer confirmation.
- Cập nhật catalog, compatibility matrix và runbooks.

### Bằng chứng hoàn tất

- Consumer inventory không còn active old clients hoặc có exception.
- Old/new contract tests pass.
- Backfill/data validation đạt.
- Event parse/DLQ không có lỗi liên quan schema.
- Job đã chạy thành công qua kỳ nghiệp vụ sau migration.
- Desired/observed versions đúng ở production.
- Business owner chấp nhận kết quả.

## 34. Metrics để đo chất lượng compatibility engineering

| Chỉ số | Ý nghĩa |
| --- | --- |
| Change failure rate | Tỷ lệ thay đổi gây incident, rollback hoặc hotfix |
| Consumer migration completion | Tỷ lệ consumers đã chuyển target version |
| Deprecated-version usage | Mức sử dụng contract sắp ngừng hỗ trợ |
| Mixed-version incident count | Sự cố phát sinh trong giai đoạn coexistence |
| Compatibility test escape rate | Breaking changes lọt qua CI tới production |
| Forced termination count | Workload không drain kịp khi rollout |
| Event schema parse/DLQ rate | Consumer có đọc được message cũ/mới |
| Migration duration and retry count | Khả năng hoàn tất migration an toàn |
| Rollback success rate | Phục hồi có đạt sau khi state đã thay đổi |
| Old API request share | Consumer nào còn phụ thuộc API cũ |
| Template migration success | Generated project nâng cấp không conflict |
| Policy deny after release | Thay đổi policy có gây block bất ngờ |
| Time to identify affected consumers | Inventory/telemetry có đủ tốt không |
| User-visible error during change | Tác động thật tới người dùng |

Đừng tối ưu mỗi change lead time. Một thay đổi nhanh nhưng tạo downtime, data inconsistency hoặc consumer breakage không phải cải thiện. Đo đồng thời delivery speed, reliability, migration cost và developer experience.

## 35. Anti-pattern khi thiết kế thay đổi

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Big-bang schema/API change | Consumer cũ lỗi cùng lúc | Expand–Migrate–Contract |
| Chỉ test latest với latest | Bỏ sót mixed-version states | Old/new compatibility matrix |
| Thêm field rồi lập tức required | Client cũ không gửi được | Optional → migrate → required |
| Producer nâng trước consumer | Message không parse được | Consumer-first rollout |
| Xóa cột trước khi old pods dừng | Runtime errors trong rolling deploy | Contract sau inventory/verification |
| Retry mọi request sau disconnect | Duplicate side effects | Idempotency và retry classification |
| Force kill worker khi đang xử lý | Message mất/trùng | Stop intake, drain, ack đúng thời điểm |
| Chạy scheduled job song song không lock | Duplicate period processing | Lease/unique logical period |
| Canary chỉ đo aggregate service | Lỗi revision mới bị che | Metrics theo cohort/version |
| Rollback image mà bỏ qua DB/event state | Old code không hiểu state mới | Recovery compatibility plan |
| Thay default profile cho mọi workload | Workload đổi behavior ngoài ý muốn | Pin profile, migrate explicit |
| Template update overwrite project | Mất customization | Generated-file ownership và migration PR |
| DNS switch rồi xóa endpoint cũ ngay | Client cache/connection cũ lỗi | Overlap window và usage telemetry |
| Policy enforce không audit trước | Workload cũ bị chặn bất ngờ | Report, remediation, canary |
| Không có owner cho old contract | Deprecation không kết thúc | Consumer inventory và accountable owner |

## 36. Checklist thiết kế thay đổi tương thích

### Trước khi thay đổi

- [ ] Xác định contract/artifact/version bị thay đổi.
- [ ] Lập consumer inventory từ catalog, runtime, gateway, broker và repository.
- [ ] Xác định data state, queue retention, long-running jobs và cache/session.
- [ ] Định nghĩa backward/forward/temporal compatibility cần giữ.
- [ ] Có owner, support window, risk và rollback/roll-forward decision.
- [ ] Viết compatibility plan và acceptance criteria.

### Trong khi phát triển

- [ ] Ưu tiên additive changes và explicit defaults.
- [ ] Dùng Expand–Migrate–Contract khi old/new cùng phải chạy.
- [ ] Viết provider/consumer contract tests và old/new fixtures.
- [ ] Kiểm tra unknown fields/enums, auth và semantic behavior.
- [ ] Thiết kế migration/backfill có checkpoint/idempotency.
- [ ] Xác minh runtime/provider/profile compatibility.
- [ ] Có feature flag/kill switch nếu phù hợp và owner/expiry rõ.

### Khi rollout

- [ ] Test mixed-version state, surge capacity và connection draining.
- [ ] Worker ngừng nhận message mới và hoàn tất/nhả in-flight work an toàn.
- [ ] Scheduled jobs có run identity, lock/lease và recovery semantics.
- [ ] Canary theo revision/cohort với business SLI.
- [ ] Theo dõi schema errors, retries, DLQ, data validation và policy denies.
- [ ] Pause nếu health data stale/unknown.
- [ ] Rollback không phá dữ liệu hoặc side effects đã tạo.

### Sau rollout

- [ ] Xác minh observed state và consumer adoption.
- [ ] Chờ queue/replay/job/recovery windows thích hợp.
- [ ] Xác nhận old usage về 0 hoặc có exception được duyệt.
- [ ] Contract/xóa phần cũ trong change riêng.
- [ ] Cập nhật catalog, support matrix, docs và runbooks.
- [ ] Retire flags, shims, compatibility code và exceptions theo deadline.
- [ ] Ghi lessons và metrics để cải thiện quy trình.

### Câu hỏi tự luyện

1. Vì sao một rolling deployment luôn cần xem xét mixed-version compatibility?
2. Khi thêm field request mới, vì sao nên để optional trước khi chuyển thành required?
3. Vì sao consumer thường nên được nâng trước producer trong event schema migration?
4. Một database migration đã thêm cột mới; điều kiện nào phải đạt trước khi xóa cột cũ?
5. Vì sao rollback image không bảo đảm rollback được data/schema state?
6. Worker nên xử lý in-flight messages thế nào khi nhận SIGTERM?
7. Tại sao scheduled job cần logical period key và distributed lease?
8. Canary có thể trông khỏe khi stable revision che lỗi canary bằng cách nào?
9. Vì sao DNS record đổi không đồng nghĩa mọi client đã chuyển endpoint?
10. Trong trường hợp key bị compromise, vì sao security revocation có thể phải phá compatibility window?
11. Những bằng chứng nào cho thấy có thể retire API/schema version cũ?
12. Làm thế nào để phân biệt template update cho project mới với migration cho repository đã sinh?

**Kết luận:** thiết kế thay đổi tương thích với người dùng và công việc đang chạy đòi hỏi nhìn cả giai đoạn chuyển tiếp: consumer cũ, provider mới, pod versions cùng tồn tại, dữ liệu cũ/mới, message đang chờ, job đang chạy và dependencies có cache/connection riêng. IDP nên cung cấp consumer inventory, contract tests, migration plans, rollout gates, graceful lifecycle, observability theo version và deprecation workflow. Với Expand–Migrate–Contract, thay đổi additive, rollout theo cohort và recovery plan có kiểm chứng, platform có thể tiến hóa từng bước mà người dùng và workload đang hoạt động vẫn tiếp tục hoàn thành công việc.
