# Kiểm tra phụ thuộc trước khi xóa để tránh làm gián đoạn dịch vụ khác

> **Chương:** Dịch vụ phụ trợ  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn; tích hợp service catalog, software template, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Phát hiện và đánh giá những phụ thuộc trực tiếp, gián tiếp, đồng bộ, bất đồng bộ và tiềm ẩn trước khi thu hồi database, cache, queue/event stream, object storage, network, identity hoặc dịch vụ phụ trợ; thực hiện decommission có phê duyệt và kiểm chứng.  
> **Quy ước:** Tên resource, API, trạng thái, thời hạn và số liệu trong bài là ví dụ giả định phục vụ học tập, không phải quy trình bắt buộc hay cam kết của một provider cụ thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao xóa một resource có thể làm gián đoạn nhiều ứng dụng dù resource đó không có traffic trực tiếp.
2. Phân biệt dependency trực tiếp/gián tiếp, runtime/deployment, synchronous/asynchronous, active/latent và hard/soft dependency.
3. Xây resource dependency graph và xác định chiều phụ thuộc, owner, criticality, failure domain và blast radius.
4. Thu thập bằng chứng từ service catalog, bindings, IAM, network, DNS, telemetry, logs, deployment manifests, scheduled jobs và owner confirmation.
5. Phát hiện consumer ít hoạt động như cron jobs, batch, DR workflows, replay consumers, analytics và external integrations.
6. Phân tích tác động xóa theo data, API, identity, network, secrets, certificates, DNS, backup, retention và cost.
7. Phân biệt resource retirement, decommission, detach, revoke, delete, purge và data erasure.
8. Thiết kế pre-delete dry-run/plan, policy gates, approval, change record và expiry.
9. Thực hiện drain, cutover, revoke và deletion theo trình tự có kiểm soát.
10. Quản lý shared resources, multi-tenant boundaries và dependencies chưa xác định owner.
11. Thiết kế self-service API/state machine có idempotency, reconciliation, audit và partial-failure handling.
12. Xác minh sau xóa bằng positive/negative tests, telemetry, owner sign-off và cleanup.
13. Chuẩn bị rollback/recovery path, retention review và trách nhiệm thông báo.
14. Đo chất lượng dependency inventory, decommission safety, disruption, residual resources và trải nghiệm developer.
15. Xây checklist để developer tự thu hồi resource mà không vô tình làm hỏng dịch vụ khác.

## 1. Vì sao xóa một resource có thể gây sự cố ngoài dự kiến?

Một team thấy database dev không có kết nối trong vài ngày và nhấn Delete. Nhưng database đó vẫn được dùng bởi:
- Một batch job chạy cuối tuần.
- Một dashboard nội bộ truy vấn vào đầu tháng.
- Một service khác dùng read-only view.
- Một workflow DR định kỳ restore hoặc verify backup.
- Một pipeline export dữ liệu sang object storage.
- Một ứng dụng có connection string cũ trong secret.
- Một consumer chỉ kết nối khi có incident.
- Một script vận hành chạy từ máy/runner bên ngoài catalog.

Tương tự, xóa queue có thể làm mất message đang chờ; xóa bucket có thể làm hỏng URL đã phát; xóa DNS record có thể ngắt endpoint của nhiều service; thu hồi certificate hoặc IAM role có thể làm workload khác mất quyền truy cập.

**Không thấy traffic không có nghĩa không còn dependency.** Việc xóa an toàn cần kết hợp inventory, telemetry, ownership và xác nhận theo đúng phạm vi.

### 1.1. Một thao tác delete có nhiều hậu quả

| Hành động | Hậu quả trực tiếp | Hậu quả gián tiếp có thể xảy ra |
| --- | --- | --- |
| Xóa database | App mất kết nối | Batch/reporting fail, data export dừng, restore path mất |
| Xóa cache | Cache miss tăng | Source DB quá tải, login/session lỗi nếu cache giữ state |
| Xóa queue | Producer/consumer lỗi | Job mất, retry storm, downstream không nhận event |
| Xóa event stream | Consumer không đọc được | Analytics/replay/audit pipeline thiếu dữ liệu |
| Xóa object bucket | File không còn truy cập | Hóa đơn, ảnh, presigned URLs và batch exports lỗi |
| Xóa IAM role | Credential không còn quyền | Workload không đọc secret, DB hoặc object |
| Xóa secret | Consumer không lấy được config | Deployment mới/restart fail |
| Xóa certificate | TLS handshake thất bại | Nhiều service/API mất kết nối |
| Xóa DNS record | Tên không resolve | Client, proxy, webhook hoặc job lỗi |
| Xóa shared network endpoint | Kết nối bị cắt | Nhiều tenant/resource mất route |
| Xóa service account | Workload identity mất | Automation/controller và runtime đều lỗi |

### 1.2. Deletion safety là một năng lực IDP

Một IDP trưởng thành không chỉ cung cấp Create/Bind/Scale. Nó cần hỗ trợ:
- Discover dependencies.
- Explain impact.
- Identify owners.
- Check policy/retention.
- Preview deletion plan.
- Obtain required approvals.
- Drain and detach.
- Execute deletion in safe order.
- Verify no unintended impact.
- Reconcile partial failure.
- Preserve audit and recovery evidence.

Developer cần biết **đang xóa cái gì, ai còn phụ thuộc, điều gì sẽ ngừng hoạt động và ai đã phê duyệt** trước khi hành động có hiệu lực.

## 2. Phân biệt resource lifecycle và dependency lifecycle

| Khái niệm | Ý nghĩa |
| --- | --- |
| Provision | Tạo resource |
| Bind/attach | Cấp reference, identity hoặc kết nối cho consumer |
| Use | Consumer thực sự sử dụng resource |
| Detach/unbind | Gỡ kết nối hoặc binding của một consumer |
| Retire | Đánh dấu không còn dùng mới và bắt đầu quy trình ngừng |
| Decommission | Ngừng phục vụ, thu hồi vận hành và xử lý dependencies |
| Delete | Xóa resource khỏi provider/control plane |
| Purge/erase | Xóa dữ liệu theo semantics và policy |
| Archive | Chuyển dữ liệu sang nơi giữ dài hạn |
| Transfer ownership | Chuyển trách nhiệm và quyền quản trị |
| Orphan | Resource không còn owner/dependency rõ nhưng vẫn tồn tại |

### 2.1. Không đồng nhất delete service với delete database

Một application có thể dùng:
- Database riêng.
- Shared database instance nhưng schema riêng.
- Queue riêng trên shared broker.
- Bucket riêng trong shared account.
- IAM role dùng chung cho nhiều workload.
- Secret do platform quản lý và cấp qua binding.

Khi retire application, chỉ những resources được xác nhận thuộc phạm vi của app mới đủ điều kiện xóa. Một thao tác xóa database instance chung vì một service ngừng hoạt động có thể gây outage diện rộng.

### 2.2. Dependency lifecycle có thể độc lập

Ví dụ service `invoice-api` bị retire:
- App deployment có thể xóa ngay sau cutover.
- Database cần giữ read-only trong thời gian đối soát.
- Bucket phải giữ hóa đơn theo retention.
- Queue cần drain/DLQ review.
- IAM role có thể thu hồi sau khi batch export kết thúc.
- DNS record có thể giữ trong giai đoạn compatibility.
- Audit evidence có retention riêng.

Một decommission plan cần theo dõi các mốc khác nhau thay vì một nút Delete tổng.

## 3. Mô hình dependency graph

### 3.1. Node và edge

**Node** có thể là:
- Application/service.
- Deployment, job, cron hoặc workflow.
- Resource: DB, cache, queue, stream, bucket.
- Identity: workload identity, role, service account.
- Network object: endpoint, subnet, DNS, certificate.
- Secret/configuration.
- Provider account/project/region.
- Backup, snapshot, archive hoặc external integration.
- Team, owner, support group.

**Edge** mô tả quan hệ:
- Reads from / writes to.
- Publishes to / consumes from.
- Authenticates with / assumes role.
- Resolves / routes to.
- Mounts / references.
- Exports to / imports from.
- Depends on / managed by.
- Backed up by / restored from.
- Owned by / supported by.

Một edge tốt có source, target, type, direction, environment, owner, evidence, last observed time và confidence.

### 3.2. Chiều phụ thuộc phải được đọc đúng

Nếu order-api **depends on** PostgreSQL thì PostgreSQL có inbound dependency từ order-api. Khi chuẩn bị xóa PostgreSQL, cần truy vấn tất cả consumers phụ thuộc vào nó.

Graph có thể được hiển thị theo hai hướng:
- **Upstream dependencies:** thứ mà resource hiện tại cần để hoạt động.
- **Downstream dependents:** các consumer sẽ bị ảnh hưởng nếu resource hiện tại mất.

Pre-delete chủ yếu cần tìm **downstream dependents**, nhưng vẫn cần upstream graph để đánh giá liệu resource có thể decommission an toàn hay đang phụ thuộc vào một hệ thống khác.

### 3.3. Sơ đồ ví dụ

~~~mermaid
flowchart TD
    API["order-api"] -->|SQL read/write| DB["orders database"]
    WORKER["billing-worker"] -->|read view| DB
    JOB["nightly-report job"] -->|scheduled query| DB
    DB -->|export| BUCKET["invoice export bucket"]
    API -->|publish| QUEUE["order-events queue"]
    WORKER -->|consume| QUEUE
    QUEUE -->|trigger| NOTIFY["notification service"]
    API -->|workload identity| ROLE["orders-runtime role"]
    ROLE -->|read secret| SECRET["db-credentials reference"]
    API -->|resolve| DNS["orders-db.private DNS"]
    DNS --> DB
~~~

Nếu xóa DB, tác động không chỉ dừng ở order-api. Billing, reporting, export và DNS/binding có thể cần xử lý. Nếu xóa queue, notification pipeline có thể dừng hoặc mất message.

### 3.4. Dependency graph không phải lúc nào cũng đầy đủ

Graph có thể thiếu:
- External consumer không đăng ký.
- Manual scripts.
- Credential được copy ra ngoài IDP.
- Job chạy rất hiếm.
- Failover/DR path không hoạt động thường xuyên.
- Consumer chỉ xuất hiện khi sự cố.
- Dynamic service discovery không được instrument.
- Human workflow hoặc downstream vendor integration.

Do đó graph phải đi cùng uncertainty/confidence và owner confirmation. **Không coi “không có edge” là bằng chứng không có dependency** nếu nguồn inventory chưa bao phủ.

## 4. Các loại dependency cần phát hiện

### 4.1. Theo thời điểm sử dụng

| Loại | Ví dụ | Vì sao dễ bỏ sót |
| --- | --- | --- |
| Runtime active | API mở connection liên tục | Dễ thấy trong metrics |
| Intermittent | App kết nối theo request thưa | Có thể im lặng nhiều ngày |
| Scheduled | Cron/batch chạy hằng đêm/tuần/tháng | Không có traffic giữa các lần chạy |
| Event-driven | Consumer chỉ chạy khi có message | Có thể idle lâu |
| Recovery-only | Backup restore/DR/failover workflow | Chỉ chạy khi test hoặc incident |
| Administrative | DBA, support script, operator | Không phải app runtime |
| External | Partner, webhook, vendor hoặc client ngoài | Có thể không nằm trong catalog |
| Human/manual | Báo cáo tải thủ công, runbook | Không có telemetry tự động |
| Latent | Secret, URL hoặc config cũ chưa dùng gần đây | Có thể được kích hoạt khi release/incident |

### 4.2. Theo kiểu tương tác

- **Synchronous:** request cần phản hồi ngay; xóa dependency có thể làm request fail.
- **Asynchronous:** message/event được xử lý sau; xóa resource có thể làm mất backlog hoặc replay path.
- **Batch:** đọc/ghi theo lịch; phải xem lịch chạy và cửa sổ nghiệp vụ.
- **Control-plane:** operator/controller/automation cần resource để reconcile.
- **Data-plane:** workload truy cập resource để phục vụ người dùng.
- **Recovery dependency:** backup, replica, restore, DR và audit.
- **Security dependency:** IAM, KMS, secret, certificate, trust relationship.
- **Network dependency:** DNS, endpoint, route, firewall, private link.

### 4.3. Theo mức độ bắt buộc

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Hard dependency | Không thể hoạt động nếu mất resource | API cần DB để xử lý giao dịch |
| Soft dependency | Có thể degrade hoặc fallback | Cache có thể rebuild từ DB |
| Optional | Feature cụ thể bị ảnh hưởng | Analytics export |
| Replaceable | Có phương án thay thế được kiểm chứng | Endpoint chuyển sang resource mới |
| Unknown | Chưa đủ evidence | External integration không có owner |

Một cache được khai là soft dependency nhưng thực tế giữ session/token hoặc distributed lock có thể là hard dependency. Phải dựa vào behavior thực, không chỉ tên resource.

## 5. Nguồn dữ liệu để discovery dependency

Không có một nguồn duy nhất đủ cho mọi loại phụ thuộc.

### 5.1. Service catalog và resource metadata

Thu thập:
- Service owner/team.
- Resource owner.
- Environment/criticality/data class.
- Offering và resource ID.
- Bindings và consumers đã đăng ký.
- Dependencies được khai báo.
- SLO/support tier.
- Backup/retention policy.
- Lifecycle/TTL/decommission state.

Catalog là nguồn khai báo có giá trị nhưng có thể stale; cần đối chiếu bằng runtime evidence.

### 5.2. Deployment và configuration

Kiểm tra:
- Kubernetes Deployments/StatefulSets/CronJobs.
- Container environment variables và mounted references.
- Helm values/Kustomize/IaC state.
- CI/CD workflows và release manifests.
- Job scheduler definitions.
- Service mesh routes và network policies.
- Application config/connection references.
- Secret references, certificate mounts và DNS names.

Không in secret value hoặc copy credentials vào báo cáo. Chỉ ghi reference/identity metadata cần thiết.

### 5.3. Runtime telemetry

Có thể sử dụng:
- Database connection/client metrics.
- Query audit và access logs.
- Broker producer/consumer metrics.
- Queue depth, lag và DLQ.
- Object storage access logs/inventory.
- Cache command/client metrics.
- DNS query logs.
- Network flow logs.
- IAM assume-role/audit events.
- Service mesh traces.
- API gateway logs.
- Scheduler execution history.

Telemetry có retention và sampling limits. Một khoảng thời gian không có traffic chỉ là bằng chứng trong cửa sổ quan sát, không phải chứng minh tuyệt đối.

### 5.4. Owner confirmation

Gửi danh sách consumer và yêu cầu owner xác nhận:
- Còn sử dụng không?
- Dùng trong runtime hay batch/DR?
- Có replacement không?
- Khi nào có thể detach?
- Ai xác minh sau khi tắt?
- Có external contract nào không?
- Có dữ liệu phải giữ không?

Owner confirmation cần gắn vào resource và thời hạn; xác nhận từ người không có quyền quyết định không thay thế approval của data/resource owner.

### 5.5. Discovery confidence

| Confidence | Bằng chứng |
| --- | --- |
| High | Binding hiện tại + telemetry gần đây + owner xác nhận |
| Medium | Config/deployment reference hoặc telemetry trong một phần cửa sổ |
| Low | Chỉ có lịch sử, tài liệu cũ hoặc owner chưa xác nhận |
| Unknown | Không có nguồn đáng tin hoặc scope ngoài inventory |

Một resource critical không nên được xóa khi downstream dependency ở mức Unknown/Low mà chưa có cách xử lý rủi ro được phê duyệt.

## 6. Cửa sổ quan sát phải phù hợp chu kỳ workload

Nếu chỉ xem metrics 24 giờ, có thể bỏ qua:
- Job chạy hàng tuần.
- Payroll/month-end jobs.
- Quarterly reports.
- DR drills theo quý.
- Certificate renewal.
- Annual data export.
- Disaster failover hoặc incident-only scripts.

### 6.1. Chọn observation window

Observation window nên dựa trên:
- Tần suất chạy cao nhất đã biết.
- Business cycle và batch calendar.
- Message retention/replay window.
- DR/restore test schedule.
- Contract với external consumers.
- Release/maintenance cadence.
- Thời gian telemetry còn lưu.

Ví dụ, nếu job chạy mỗi tháng, quan sát 7 ngày không đủ. Có thể cần owner attestation, scheduler inventory và một lần chạy có kiểm soát thay vì chờ một tháng không làm gì.

### 6.2. Negative evidence có giới hạn

“Không thấy kết nối” có thể do:
- Metrics collection tắt.
- Client dùng endpoint khác.
- NAT/proxy làm mất attribution.
- Sampling loại bỏ traffic.
- Credential còn trong secret nhưng chưa dùng.
- Job chưa tới lịch.
- Consumer chỉ chạy khi có incident.
- Telemetry retention đã hết.

Ghi rõ **cái gì đã quan sát, trong khoảng thời gian nào, từ nguồn nào và còn blind spots gì**.

## 7. Ownership và accountability cho dependencies

Một resource có thể có:
- Infrastructure owner vận hành backend.
- Application owner sử dụng.
- Data owner quyết định dữ liệu.
- Platform owner cung cấp offering.
- Security owner kiểm soát quyền/key.
- Cost owner chịu chi phí.
- External partner consumer.

### 7.1. Ma trận ownership mẫu

| Đối tượng | Owner cần xác định | Câu hỏi trước khi xóa |
| --- | --- | --- |
| Database/schema | Data owner + app owner | Ai cần dữ liệu, view, backup, restore? |
| Cache | Service owner | Có state/session/lock không? |
| Queue/topic | Producer và consumer owners | Backlog/DLQ/replay còn cần không? |
| Bucket/prefix | Data owner | Có object/versions/retention/URLs? |
| IAM role | Workload/security owner | Có workload nào assume role? |
| Secret | Secret consumer owner | Có reference nào còn active? |
| Certificate | Service/security owner | SAN/chain có phục vụ endpoint khác? |
| DNS record | Endpoint owner | Consumer nào resolve tên này? |
| Network endpoint | Network/platform owner | Những route/tenant nào dùng? |
| Backup/archive | Data governance + platform | Có retention/hold/restore obligation? |

### 7.2. Orphaned resource không đồng nghĩa resource an toàn để xóa

Một resource không có owner rõ có thể đang được nhiều service sử dụng. Đầu tiên cần xác định người chịu trách nhiệm, quarantine hoặc freeze thay đổi theo policy, và điều tra consumer. Không tự xóa chỉ vì không tìm thấy người trả lời.

### 7.3. Ownership phải được kiểm tra từ nguồn đáng tin

Tags như `owner=team-a` có thể cũ hoặc do user tự nhập. Đối chiếu catalog, IAM group, CMDB/resource registry và approval records theo cơ chế của tổ chức.

## 8. Phân tích impact và blast radius

### 8.1. Impact analysis tối thiểu

Với mỗi downstream dependent, đánh giá:
- Service/environment và criticality.
- Loại interaction và tần suất.
- Business function bị ảnh hưởng.
- Data loss/downtime risk.
- Có fallback/replacement không?
- Có thể detach riêng không?
- Thời gian chuyển và validation.
- Owner/support availability.
- Security/compliance implications.
- Shared tenants/regions có liên quan.

### 8.2. Impact matrix

| Mức | Tình huống | Hướng xử lý |
| --- | --- | --- |
| Critical | Giao dịch production hoặc dữ liệu bắt buộc phụ thuộc | Không delete cho tới khi migration/approval/validation hoàn tất |
| High | Nhiều consumer hoặc batch nghiệp vụ | Change plan, owner sign-off và controlled cutover |
| Medium | Một service có fallback nhưng vẫn có degraded mode | Kiểm thử fallback và thông báo |
| Low | Dev/test resource, dữ liệu tái tạo, owner rõ | Self-service deletion sau policy checks |
| Unknown | Chưa biết consumer/owner hoặc data scope | Block/hold để discovery hoặc assisted review |

### 8.3. Blast radius không chỉ là số consumers

Một resource có một consumer duy nhất nhưng consumer đó là payment API có thể critical hơn 50 dashboard dev. Xét:
- Business criticality.
- Data sensitivity.
- Failure domain.
- Recovery capability.
- External contractual impact.
- Time of day/business cycle.
- Consumer fan-out và dependency depth.

### 8.4. Transitive dependencies

Nếu xóa service A, service B có thể mất dữ liệu, từ đó service C không còn xử lý được. Graph traversal cần tìm nhiều hop, nhưng impact ở hop xa phải được giải thích qua đường phụ thuộc cụ thể.

Ví dụ: xóa object bucket -> export job fail -> analytics dataset stale -> executive reporting sai. Đây là tác động gián tiếp, không phải mọi edge đều có cùng severity.

## 9. Phân biệt “unused”, “unbound” và “safe to delete”

| Trạng thái | Ý nghĩa | Kết luận có thể rút ra |
| --- | --- | --- |
| No recent traffic | Không quan sát traffic trong cửa sổ | Cần kiểm tra cửa sổ và telemetry |
| No catalog binding | Không có binding được đăng ký | Có thể còn manual/external consumers |
| No deployment reference | Không thấy trong deployment inventory | Có thể còn batch/DR/secret refs |
| Owner says unused | Owner xác nhận không dùng | Cần kiểm tra authority/scope/other owners |
| Detached from one app | Một consumer đã unbind | Các consumers khác có thể còn |
| Retired | Không nhận workload mới | Vẫn có thể cần giữ dữ liệu/backup |
| Decommission-ready | Gates đạt, dependencies xử lý | Có thể bắt đầu deletion theo plan |
| Deleted | Provider báo resource đã xóa | Chưa chắc data copies/permissions đã cleanup |
| Verified decommissioned | Resource và dependencies xử lý đúng scope | Có evidence và owner sign-off |

**Safe to delete** là kết luận có thời hạn và gắn với một plan/version/evidence, không phải thuộc tính vĩnh viễn của resource.

## 10. Kiểm tra phụ thuộc theo loại resource

### 10.1. Database

Cần tìm:
- Applications, read/write consumers, reporting jobs.
- Schemas, views, functions, triggers, extensions.
- Foreign keys/cross-database links.
- CDC/replication subscribers.
- Backup/restore and DR workflows.
- Migration jobs, schema registry nếu có.
- Connection pools, proxies và private DNS.
- Read replicas và downstream exports.
- Audit/data retention/legal hold.
- Service accounts/roles/grants.

Một DB có thể không còn app writes nhưng vẫn là source cho analytics hoặc regulatory reporting.

### 10.2. Cache

Cần xác định:
- Có thể rebuild hoàn toàn từ source không?
- Có session, lock, token, idempotency keys hoặc job state?
- Có shared keyspace nhiều tenant?
- Có consumer dùng key format trực tiếp?
- Có failover/cluster clients?
- Cache warm-up có gây stampede lên DB?
- TTL/eviction policy có ảnh hưởng business?
- Có persistence/backup được công bố trong offering không?

Không xóa cache nếu nó đang giữ distributed locks hoặc state mà ứng dụng chưa có recovery path.

### 10.3. Queue và event stream

Kiểm tra:
- Producer/consumer và consumer groups.
- Backlog/in-flight messages.
- DLQ/retry queues.
- Retention và replay requirements.
- Offsets/checkpoints.
- Schema registry references.
- Connectors/bridges/stream processors.
- Ordering/partition keys.
- Audit/analytics subscribers.
- Idempotency/dedup stores.
- External webhook/notification consumers.

Không purge queue để “làm sạch” trước delete khi chưa có data owner và message-retention decision.

### 10.4. Object storage

Kiểm tra:
- Current objects và object versions.
- Delete markers, multipart uploads.
- Prefix/bucket consumers.
- Public/private URLs, presigned URLs và CDN caches.
- Lifecycle/retention/legal hold/object lock.
- Cross-region replication.
- Data catalog/analytics jobs.
- Backup/export/archive copies.
- KMS keys và IAM.
- External links được lưu trong DB hoặc phát cho khách hàng.

### 10.5. IAM, secret, certificate và network

Đây thường là dependency gián tiếp:
- Một IAM role có thể được nhiều service assume.
- Secret có thể được mount vào nhiều deployment.
- Certificate có thể chứa nhiều SAN/hostname.
- DNS zone/record có thể phục vụ nhiều clients.
- Security group/firewall rule có thể là đường chung.
- Private endpoint có thể kết nối nhiều tenants.
- KMS key có thể mã hóa nhiều datasets/backups.

Không xóa một security object chỉ dựa trên tên resource hoặc owner tag; kiểm tra references và actual usage theo quyền.

## 11. Dependency qua cấu hình và secrets

### 11.1. Reference không phải lúc nào cũng là binding chính thức

Một connection string có thể nằm trong:
- Secret manager.
- CI/CD variable.
- Container image config.
- Helm values.
- Environment file.
- External scheduler.
- Developer script.
- Partner integration portal.

Catalog binding không bao phủ các reference ngoài luồng nếu không có discovery/integration.

### 11.2. Secret deletion risk

Trước khi xóa secret:
- Tìm tất cả consumer references.
- Kiểm tra mounted secret versions và rotation.
- Xem rollout/restart requirements.
- Kiểm tra scheduled jobs và rollback deployment.
- Phân biệt secret value với secret metadata/version.
- Xác định có cần giữ audit history không.
- Revoke credentials ở upstream khi phù hợp.
- Đảm bảo không có credential copy ngoài secret manager.

Một secret có thể không được đọc trong vài ngày nhưng workload cũ sẽ cần nó khi restart hoặc autoscale.

### 11.3. Certificate deletion risk

Certificate có thể được dùng bởi:
- Ingress/API gateway.
- Service mesh sidecar.
- Mutual TLS clients.
- Webhook endpoints.
- Multiple hostnames/SANs.
- External consumers đã pin certificate chain.

Trước khi revoke/delete, kiểm tra certificate inventory, expiry, trust chain, rotation status và tất cả hostnames/consumers. Xóa private key/certificate không đúng thời điểm có thể khiến cả hệ thống mất khả năng handshake.

### 11.4. DNS và endpoint references

DNS TTL thấp không đồng nghĩa mọi client cập nhật ngay. Cần xem:
- Resolver cache.
- Application DNS cache.
- Connection pool.
- Hard-coded IPs.
- CNAME chains.
- External partner DNS.
- Certificate hostname.
- Endpoint allowlists.

Nếu endpoint cũ được giữ làm compatibility alias, phải có owner, expiry và access policy; không để alias tồn tại vĩnh viễn không kiểm soát.

## 12. Shared resources và multi-tenant deletion

Một IDP có thể cung cấp shared PostgreSQL instance, broker cluster, cache cluster, bucket account hoặc network. Khi một tenant rời, phải xác định chính xác **tenant-scoped resource** nào thuộc về họ.

### 12.1. Các lớp chia sẻ

| Lớp | Ví dụ | Rủi ro khi xóa |
| --- | --- | --- |
| Shared platform/control plane | Provisioning controller | Nhiều offerings ngừng hoạt động |
| Shared cluster/instance | DB server, broker cluster | Nhiều tenant bị gián đoạn |
| Logical tenant resource | Database/schema/queue/topic | Có thể có consumer khác |
| Shared IAM/network | Role, endpoint, security policy | Nhiều app mất quyền/route |
| Shared backup/vault/key | Backup repository/KMS key | Nhiều dữ liệu mất khả năng phục hồi |
| Shared bucket/account | Account-level object service | Quota, policy và data scope chung |

### 12.2. Tenant deletion không phải backend deletion

Ví dụ team-a xóa queue orders-a trên shared broker:
- Xóa/retire đúng queue tenant-scoped nếu owner cho phép.
- Xử lý backlog, DLQ và retention.
- Revoke producer/consumer grants của team-a.
- Giữ broker cluster nếu team-b/team-c còn dùng.
- Không xóa shared IAM role nếu các workload khác dùng.
- Đối soát chargeback và audit.

### 12.3. Negative dependency checks

Trước khi xóa shared resource hoặc tenant scope, cần chứng minh:
- Consumer được phép đã detach hoặc chuyển.
- Consumer ngoài scope vẫn hoạt động.
- Tenant A không có quyền vào tenant B.
- Xóa tenant A không ảnh hưởng resource của B.
- IAM/ACL còn lại đúng.
- Network routes và service bindings không bị thu hồi rộng hơn.

Dùng test resource, policy simulation hoặc dry-run. Không thử negative test bằng cách xóa dữ liệu production thật.

## 13. External dependencies và consumer ngoài tổ chức

Một service có thể được sử dụng bởi:
- Partner/vendor.
- Mobile/web client.
- Customer integration.
- Webhook subscriber.
- Data export recipient.
- External BI tool.
- CI runner hoặc automation account.
- Third-party monitoring/backup service.

### 13.1. Câu hỏi cần hỏi

- Có contract hoặc SLA với consumer bên ngoài không?
- Có endpoint, token, certificate hoặc allowlist nào được cấp?
- Consumer có dùng DNS/IP cố định?
- Có dữ liệu cần export trước khi retire?
- Có thông báo/transition period theo hợp đồng?
- Có owner ở cả hai phía?
- Có audit về việc thu hồi access?
- Có consumer chưa được ghi trong catalog?

Không giả định internal platform có thể tự chấm dứt external contract chỉ vì resource không còn trong catalog.

### 13.2. Deprecation trước deletion

Nếu endpoint/API đang được bên ngoài sử dụng, có thể cần:
- Announce deprecation.
- Usage telemetry và consumer identification.
- Migration guide/target endpoint.
- Sunset date và reminders.
- Compatibility alias/proxy trong thời hạn.
- Support route.
- Final traffic verification.
- Revoke credentials và delete theo approval.

## 14. Risk scoring và quyết định deletion

Một điểm số có thể giúp sắp xếp review, nhưng không được thay thế hard policy gates.

### 14.1. Các yếu tố đánh giá

- Criticality của consumer.
- Data classification và sensitivity.
- Số lượng downstream dependents.
- Dependency depth và shared failure domain.
- Observation coverage/confidence.
- Tần suất workload thấp nhất.
- Có fallback/replacement không?
- RPO/RTO và restore capability.
- External/contractual commitments.
- Ownership completeness.
- Retention/legal hold.
- Reversibility và delete semantics.

### 14.2. Ví dụ scoring phụ trợ

| Tiêu chí | Trọng số ví dụ | Điểm 1–5 |
| --- | ---: | ---: |
| Business criticality | 25% | 1 = thấp, 5 = rất cao |
| Data/security sensitivity | 20% | 1 = thấp, 5 = rất cao |
| Dependency breadth/depth | 20% | 1 = hẹp, 5 = rộng |
| Discovery uncertainty | 15% | 1 = evidence tốt, 5 = rất thiếu |
| Recovery difficulty | 10% | 1 = dễ, 5 = khó |
| External obligation | 10% | 1 = không có, 5 = chặt |

Điểm cao hơn biểu thị cần review sâu hơn. Các weights chỉ minh họa; không phải công thức universal.

### 14.3. Hard gates

Dù scoring thấp, không được tiếp tục delete nếu:
- Thiếu data/resource owner có thẩm quyền.
- Có legal hold/retention chưa được giải quyết.
- Có critical dependent chưa được xử lý.
- Shared resource scope không rõ.
- Backup/recovery obligation chưa được xử lý.
- Destination/replacement chưa được kiểm chứng.
- Approval đã hết hạn hoặc plan scope thay đổi.
- Có incident/change freeze liên quan.
- Delete sẽ thu hồi identity/key/network dùng chung.
- Policy bắt buộc chưa đạt.

### 14.4. Kết quả decision

- **ALLOW_SELF_SERVICE:** phạm vi nhỏ, dependencies rõ, reversible/low risk và policy đạt.
- **REQUIRE_APPROVAL:** tác động vừa/cao, có data hoặc shared dependencies.
- **ASSISTED_DECOMMISSION:** phức tạp, nhiều consumer, migration/cutover.
- **BLOCKED:** vi phạm hard gate, unknown critical dependency hoặc chưa có owner.
- **REVIEW_REQUIRED:** evidence thiếu, cần discovery bổ sung.

Không biến BLOCKED thành “cảnh báo vàng” mà user vẫn có thể click Delete.

~~~mermaid
flowchart TD
    A["Collect dependency evidence"] --> B["Traverse direct and transitive dependents"]
    B --> C["Classify criticality, data and confidence"]
    C --> D{"Any unresolved hard gate?"}
    D -->|Yes| E["BLOCKED / assisted discovery"]
    D -->|No| F["Build versioned deletion plan"]
    F --> G["Owner confirmations and approvals"]
    G --> H{"Evidence still fresh?"}
    H -->|No| A
    H -->|Yes| I["Eligible for staged decommission"]
~~~

## 15. Pre-delete checklist và dry-run plan

### 15.1. Một dry-run nên trả lời

- Resource chính xác nào sẽ bị xóa?
- Provider scope là instance, logical database, bucket, role hay cluster?
- Downstream dependents nào được phát hiện?
- Có scheduled/latent/external consumers nào?
- Có data, messages, objects, versions, backups hay holds?
- Những bindings/IAM/network/secrets/DNS nào sẽ bị tác động?
- Có shared tenants khác?
- Có thể detach từng consumer riêng?
- Thứ tự decommission là gì?
- Approval nào còn thiếu?
- Những phần nào không được hệ thống quan sát?
- Recovery/rollback có thể làm gì?
- Chi phí/residual resource nào còn tồn?
- Ai chịu trách nhiệm mỗi bước?

### 15.2. Ví dụ dry-run output

~~~text
Deletion plan: del-plan-204
Target: db-orders-shared-01 / logical database orders
Scope: tenant database only

Detected dependents:
  - order-api (production)          HIGH / active
  - billing-worker (production)     HIGH / active
  - nightly-report (scheduled)      MEDIUM / owner confirmation pending
  - analytics-export (CDC)           MEDIUM / lag observed
  - backup-policy reference          RETAINED / data owner review

Shared resources preserved:
  - PostgreSQL cluster pg-shared-01
  - Private endpoint db-shared.internal
  - Shared workload identity issuer

Required actions:
  1. Confirm nightly-report owner
  2. Move CDC/export consumer to approved target
  3. Drain application connections
  4. Verify final backup/retention policy
  5. Obtain data-owner and application-owner approval

Decision: BLOCKED
Reason: scheduled consumer owner not confirmed
~~~

Đây là ví dụ minh họa. Một dry-run phải hiển thị rõ nguồn evidence và thời điểm discovery; không khẳng định “all dependencies found” nếu không thể bảo đảm.

### 15.3. Plan có version và expiry

Plan nên có:
- Target resource ID và provider identifier.
- Dependency graph snapshot/version.
- Evidence timestamps và confidence.
- Owner/approvals.
- Deletion scope và action list.
- Expected impact và communication.
- Recovery/retention plan.
- Expiry time.
- Hash/version của plan.

Nếu resource có deployment mới, binding mới, queue backlog thay đổi hoặc policy cập nhật sau dry-run, plan có thể cần re-run. Không dùng kết quả preflight cũ như giấy phép vĩnh viễn.
## 16. Nguyên tắc decommission an toàn

Một resource chỉ nên đi qua deletion sau khi những consumer phụ thuộc đã được xử lý theo đúng scope và owner.

### 16.1. Bốn nguyên tắc

1. **Discover before delete:** tìm dependency bằng nhiều nguồn, ghi nhận blind spots.
2. **Detach before destroy:** tháo binding/consumer theo từng bước trước khi xóa backend.
3. **Preserve recoverability:** giữ backup/data/evidence theo policy và xác định recovery window.
4. **Verify after action:** xác minh cả consumer còn tồn tại lẫn resource đã retire.

### 16.2. Thứ tự khái niệm

~~~mermaid
flowchart TD
    A["Request retirement"] --> B["Discover dependents and owners"]
    B --> C["Impact analysis + dry-run"]
    C --> D{"Hard gates and approvals pass?"}
    D -->|No| X["BLOCKED / assisted review"]
    D -->|Yes| E["Notify owners and prepare replacement"]
    E --> F["Drain / detach consumers"]
    F --> G["Verify no required dependency remains"]
    G --> H["Revoke scoped access and delete target"]
    H --> I["Verify residual data, permissions and cost"]
    I --> J["Close with audit evidence"]
~~~

Đây là trình tự tổng quát. Với một số dịch vụ, cần revoke credentials trước cutover để xử lý incident; với dịch vụ khác, phải chuyển consumer trước. Thứ tự chi tiết cần theo threat model, data semantics và recovery plan.

### 16.3. Không dùng một nút delete mơ hồ

Portal nên mô tả action:
- Detach one application binding.
- Retire one logical database/schema.
- Delete one tenant queue.
- Remove one bucket after retention review.
- Revoke one workload identity.
- Delete one dedicated cluster.
- Retire an entire shared offering.

Scope phải được hiển thị trước khi người dùng xác nhận. Không để “Delete service” ngầm xóa cluster/account/network dùng chung.

## 17. API preflight và deletion plan

### 17.1. Dry-run API

Một request tham chiếu:

~~~http
POST /v1/resources/db-orders-01/deletion-plans
Authorization: Bearer <trusted-user-token>
Idempotency-Key: preflight-db-orders-01-2026-12
Content-Type: application/json

{
  "scope": "logical-database",
  "reason": "Application retirement",
  "requestedByTeam": "team-orders",
  "includeDependents": true,
  "includeDataLifecycle": true
}
~~~

Server cần xác thực requester và resource ownership, truy vấn dependency graph, provider metadata, IAM, retention và telemetry trong phạm vi được phép.

Response có thể trả plan ID và trạng thái bất đồng bộ:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/deletion-plans/del-204
Content-Type: application/json

{
  "planId": "del-204",
  "state": "DISCOVERING",
  "targetResourceId": "db-orders-01",
  "planVersion": 1,
  "statusUrl": "/v1/deletion-plans/del-204"
}
~~~

### 17.2. Deletion plan response

~~~json
{
  "planId": "del-204",
  "planVersion": 1,
  "target": {
    "resourceId": "db-orders-01",
    "providerScope": "logical-database",
    "ownerTeam": "team-orders"
  },
  "dependencies": [
    {
      "consumer": "order-api",
      "type": "database-client",
      "environment": "production",
      "criticality": "high",
      "evidence": ["catalog-binding", "connection-metrics"],
      "ownerConfirmation": "pending"
    },
    {
      "consumer": "nightly-report",
      "type": "scheduled-query",
      "criticality": "medium",
      "evidence": ["scheduler-manifest"],
      "ownerConfirmation": "pending"
    }
  ],
  "dataLifecycle": {
    "backupRetentionReview": "required",
    "legalHold": "unknown"
  },
  "decision": "BLOCKED",
  "blockers": [
    "DEPENDENT_OWNER_CONFIRMATION_PENDING",
    "DATA_HOLD_STATUS_UNKNOWN"
  ]
}
~~~

Không hiển thị secret, raw data hoặc dependency metadata cho requester không có quyền. Các trường ví dụ chỉ minh họa cấu trúc.

### 17.3. Evidence freshness

Một deletion plan nên lưu:
- Snapshot thời điểm discovery.
- Nguồn evidence và cửa sổ quan sát.
- Last observed activity.
- Confidence.
- Owner confirmations.
- Dependency graph version.
- Resource/provider version.
- Policy version.
- Approval expiry.
- Plan hash/version.

Nếu resource có deployment mới, binding mới, queue backlog thay đổi hoặc policy cập nhật sau dry-run, plan có thể cần re-run. Không dùng kết quả preflight cũ như giấy phép vĩnh viễn.

### 17.4. Plan không phải lệnh xóa

Dry-run chỉ phân tích và đề xuất actions. Nó không tự detach, revoke hoặc delete. Chỉ operation được phê duyệt với plan version chính xác mới có thể bắt đầu các bước thay đổi.

## 18. Approval gates và authorization

### 18.1. Các gate bắt buộc

| Gate | Điều kiện |
| --- | --- |
| Resource ownership | Requester có quyền trên resource/scope |
| Dependency resolution | Critical dependents đã detach, migrate hoặc có approval |
| Data governance | Retention/legal hold/data classification được xử lý |
| Shared resource scope | Không xóa nhầm backend/tenant khác |
| Security | IAM, keys, secrets, certificates và network được review |
| Recovery | Backup/restore evidence và recovery window rõ |
| Change management | Change window/incident freeze được kiểm tra |
| Receiving owner | Replacement/target đã được chấp nhận nếu có |
| Cost | Billing/residual owner rõ |
| Final delete | Approver có quyền và plan còn hiệu lực |

### 18.2. Approval theo rủi ro

- Dev resource có dữ liệu giả, owner rõ và không có dependent: có thể self-service.
- Dedicated production resource: cần owner, data/retention review và change approval.
- Shared cluster/account/key/network: cần platform owner và impacted owners.
- Resource có legal hold hoặc external contract: block tới khi có quyết định của thẩm quyền.
- Critical dependency chưa rõ: assisted discovery, không cho user tự xác nhận bỏ qua.

### 18.3. Approval phải gắn đúng plan

Approval record nên ràng buộc:
- Plan ID/version/hash.
- Resource ID và delete scope.
- Dependency snapshot.
- Data/retention decision.
- Actions được phép.
- Approver identity và timestamp.
- Expiry.
- Conditions/compensating controls.

Nếu người dùng đổi scope từ logical DB sang cluster, approval cũ không còn hợp lệ.

### 18.4. Không dùng checkbox làm bằng chứng duy nhất

Một checkbox “I confirm no dependency” không chứng minh developer đã kiểm tra external consumers, scheduled jobs hoặc data retention. Cần kết hợp server-side evidence và owner approval theo policy. User attestation có thể bổ sung, không thay thế nguồn dữ liệu đáng tin.

## 19. Lifecycle state machine cho decommission

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DISCOVERING
    DISCOVERING --> IMPACT_REVIEW
    IMPACT_REVIEW --> BLOCKED
    IMPACT_REVIEW --> WAITING_APPROVAL
    WAITING_APPROVAL --> APPROVED
    WAITING_APPROVAL --> REJECTED
    APPROVED --> RETIRING
    RETIRING --> DRAINING
    DRAINING --> DETACHING
    DETACHING --> VERIFYING_DEPENDENCIES
    VERIFYING_DEPENDENCIES --> BLOCKED
    VERIFYING_DEPENDENCIES --> READY_TO_DELETE
    READY_TO_DELETE --> DELETING
    DELETING --> VERIFYING_DELETION
    VERIFYING_DELETION --> COMPLETED
    VERIFYING_DELETION --> PARTIAL
    BLOCKED --> DISCOVERING
    PARTIAL --> RECONCILING
    RECONCILING --> VERIFYING_DELETION
    COMPLETED --> [*]
    REJECTED --> [*]
~~~

### 19.1. Operation state khác resource state

Theo dõi riêng:
- Decommission operation state.
- Resource provider state.
- Dependency resolution state.
- Approval state.
- Data retention/backup state.
- Access revocation state.
- Cost cleanup state.
- Owner/handover state.

Một operation có thể FAILED nhưng resource vẫn tồn tại và workload còn hoạt động. Không suy ra resource đã bị xóa chỉ từ operation timeout.

### 19.2. Trạng thái nên giải thích được

| State | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| DISCOVERING | Thu thập dependencies | Chờ inventory hoặc xử lý blind spots |
| IMPACT_REVIEW | Đánh giá blast radius | Xác nhận owner/risk |
| BLOCKED | Chưa đạt hard gate | Bổ sung evidence hoặc remediation |
| WAITING_APPROVAL | Chờ người có thẩm quyền | Approve/reject/expire |
| RETIRING | Chặn dùng mới | Chuẩn bị replacement |
| DRAINING | Dừng work mới và xử lý in-flight | Chờ drain condition |
| DETACHING | Gỡ consumer/binding | Verify từng consumer |
| READY_TO_DELETE | Dependencies đã xử lý | Final approval |
| DELETING | Provider operation đang chạy | Theo dõi actual provider state |
| VERIFYING_DELETION | Kiểm tra hậu quả | Kiểm tra resource/consumer/residual |
| PARTIAL | Một số bước xong, một số lỗi | Reconcile, không retry mù |
| COMPLETED | Decommission đã xác minh | Audit và đóng request |

## 20. Thực thi theo giai đoạn: retire, drain, detach, revoke, delete

### 20.1. Retire trước

Khi resource được đánh dấu RETIRING:
- Chặn tạo binding/consumer mới theo policy.
- Không tự động ngừng traffic hiện tại.
- Hiển thị owner và deadline.
- Gửi thông báo tới consumers.
- Cho phép hoàn tất migration/decommission plan.
- Theo dõi những dependency mới xuất hiện sau snapshot.

### 20.2. Drain và detach

Tùy loại resource:
- Stop producers rồi drain consumers.
- Chờ in-flight transactions.
- Chuyển read/write traffic sang replacement.
- Unbind ứng dụng khỏi resource.
- Chuyển scheduled jobs.
- Repoint export/replication.
- Xác minh không còn active sessions hoặc pending work.

### 20.3. Revoke access theo đúng thời điểm

Sau khi consumer đã chuyển:
- Thu hồi role/grant riêng của consumer cũ.
- Rotate hoặc revoke credentials theo plan.
- Xóa binding/secret references cũ.
- Giữ quyền operator cần thiết cho backup/retention nếu policy yêu cầu.
- Không thu hồi shared role/key mà consumers khác vẫn dùng.

### 20.4. Delete và verify

Chỉ delete khi:
- Required dependencies đã xử lý.
- Scope và approvals còn hợp lệ.
- Retention/backup/hold đã được giải quyết.
- Resource không còn active workload.
- Provider delete semantics đã được hiểu.
- Recovery path/evidence được lưu.

Sau delete, kiểm tra actual provider state, residual copies, IAM/network references, billing và dependent health.

## 21. Drain và cutover cho workload đang hoạt động

### 21.1. Database

- Xác định transaction đang chạy và connection pool.
- Chặn writes mới theo change plan.
- Chờ in-flight transactions hoàn tất hoặc xử lý timeout.
- Chụp final backup/checkpoint nếu policy yêu cầu.
- Chuyển application binding sang target.
- Verify reads/writes, schema, business invariants.
- Chuyển source sang read-only nếu cần giữ rollback window.
- Chỉ retire/delete sau approval.

Không kill sessions hoặc drop database khi chưa đánh giá transaction đang commit.

### 21.2. Queue/event stream

- Dừng/redirect producers.
- Theo dõi queue depth và consumer lag.
- Xử lý retry/DLQ theo owner approval.
- Ghi offsets/checkpoints và retention.
- Chuyển consumer groups/topic subscriptions.
- Test event publish/consume và idempotency.
- Xác nhận không còn consumer replay hoặc audit.
- Giữ stream/archive theo data policy.

Không purge backlog để làm cho delete operation nhanh hơn.

### 21.3. Object storage

- Ngừng writers hoặc redirect uploads.
- Copy/verify current và noncurrent versions theo scope.
- Cập nhật database references, CDN và presigned URL issuers.
- Chờ URL/client compatibility window nếu cần.
- Kiểm tra retention, legal hold, object lock và lifecycle.
- Xác minh target access và checksum.
- Retire source sau owner approval.

### 21.4. Cache

- Xác định state nào có thể rebuild.
- Chuyển readers/writers và key namespace.
- Giới hạn warm-up load.
- Xác minh session/lock/idempotency dependencies.
- Theo dõi source DB và cache hit rate.
- Invalidate/delete đúng tenant scope.

## 22. Decommission identity, secrets, certificates và network

### 22.1. IAM role/service account

Trước khi xóa:
- Tìm principals/workloads đang assume role.
- Kiểm tra trust policies và cross-account usage.
- Xem automation/controller và break-glass access.
- Kiểm tra last-used metrics trong cửa sổ đủ dài.
- Chuyển từng consumer sang identity mới.
- Revoke grants cũ theo thời điểm.
- Verify negative access và positive access của workload còn lại.

Một role có tên theo service có thể được tái sử dụng bởi deployment hoặc automation khác; không dựa riêng vào naming convention.

### 22.2. Secret và credential

- Tìm mọi secret reference, mount và CI/CD usage.
- Xác định credential có dùng ở upstream provider hay không.
- Rotate/revoke theo thứ tự tránh lockout.
- Xóa references khỏi runtime manifests và rollback versions.
- Giữ metadata/audit theo retention.
- Không log hoặc export secret value trong deletion report.

### 22.3. Certificate

- Inventory hostnames/SANs, ingress, mTLS clients và trust chain.
- Kiểm tra rotation/certificate replacement.
- Chuyển endpoint trước khi revoke cert cũ.
- Xác nhận external clients không pin cert cũ.
- Xóa private key/certificate theo policy và giữ audit cần thiết.

### 22.4. DNS/network

- Xác định tất cả records/aliases/zone consumers.
- Kiểm tra TTL, resolver/application cache và hard-coded endpoints.
- Chuyển route/private endpoint/firewall rules theo scope.
- Giữ alias có expiry nếu cần compatibility.
- Xác minh không có traffic còn tới endpoint cũ.
- Không xóa subnet/security group/route table dùng chung chỉ vì một app retire.

## 23. Deletion trong shared services và tenant isolation

### 23.1. Tách scope trước khi hành động

Một yêu cầu có thể nhắm tới:
- Logical database/schema.
- Queue/topic.
- Cache namespace/keyspace.
- Bucket/prefix.
- Workload binding.
- Dedicated instance.
- Shared cluster/account/network.
- Platform controller/provider integration.

UI phải cho thấy scope và blast radius. Nếu request từ tenant nhằm vào shared backend, policy phải chặn hoặc chuyển assisted path.

### 23.2. Tenant-scoped deletion

Ví dụ team-a rời shared broker:
1. Xác định queue/topic thuộc tenant-a.
2. Tìm producer/consumer và owner.
3. Drain hoặc xử lý backlog/DLQ.
4. Thu hồi ACL của tenant-a.
5. Xác minh tenant-b/c vẫn publish/consume được.
6. Xóa logical tenant resources.
7. Giữ broker cluster, shared network và shared operator.
8. Cập nhật chargeback và audit.

### 23.3. Shared key và backup vault

Một KMS key hoặc backup vault có thể bảo vệ nhiều tenant. Xóa key/vault có thể làm mất khả năng phục hồi dù primary resource còn chạy.

Cần kiểm tra:
- Key references và encrypted objects/snapshots.
- Rotation/alias dependencies.
- Cross-account grants.
- Backup/restore requirements.
- Retention/hold.
- Consumers dùng shared encryption profile.

## 24. Observability và verification sau decommission

### 24.1. Những gì cần theo dõi

- Dependency discovery coverage và confidence.
- Active connections/requests/consumers.
- Queue depth, lag, DLQ.
- Scheduled job outcomes.
- IAM assume-role and access-denied spikes.
- DNS failures, TLS handshake errors.
- Object 404/403, storage and version counts.
- Database connection/query errors.
- Downstream application SLOs.
- Residual resources, backups, keys and cost.

### 24.2. Positive và negative verification

**Positive verification:** các consumers còn tồn tại vẫn hoạt động sau khi detach/delete.

**Negative verification:** consumer đã retire không còn truy cập resource hoặc credential đã revoke.

Cần kiểm tra cả hai:
- App A đã chuyển sang DB mới và giao dịch thử nghiệm thành công.
- Role cũ của app A bị deny.
- App B vẫn kết nối DB shared.
- Queue tenant A đã xóa nhưng tenant B vẫn consume.
- Bucket source không còn được ghi; target vẫn trả object đúng.
- DNS cũ không còn được consumer hợp lệ sử dụng.

Không chạy destructive test trên production để chứng minh deny. Dùng test identity, policy simulation, staging hoặc probe an toàn.

### 24.3. Quan sát đủ lâu sau delete

Một số tác động chỉ xuất hiện khi:
- Batch chạy tới lịch.
- Token/certificate hết hạn.
- Autoscaling tạo pod mới.
- Consumer replay message.
- Backup/restore drill chạy.
- Partner gửi webhook.
- Report tháng/quý chạy.

Verification window cần theo workload cadence và risk. Một ngày healthy không chứng minh job hàng tháng không bị ảnh hưởng.

## 25. Xử lý lỗi một phần và reconciliation

### 25.1. Các failure mode

- Dependency mới xuất hiện sau khi dry-run.
- Owner từ chối approval sau khi resource đã RETIRING.
- Drain bị treo vì consumer không ack.
- Một binding detach thành công, binding khác thất bại.
- IAM revoke thành công nhưng provider delete timeout.
- Provider trả timeout nhưng resource đã bị xóa.
- Backup/retention review phát hiện legal hold.
- Một shared tenant bị ảnh hưởng ngoài dự kiến.
- DNS/endpoint còn cache ở client.
- Cost cleanup thất bại vì snapshot vẫn tồn tại.

### 25.2. Reconciliation procedure

1. Đọc operation ID, plan version và step checkpoints.
2. Query actual resource/provider state.
3. Query dependency graph và bindings hiện tại.
4. Xác định actions đã commit thật sự.
5. Giữ nguyên những resources/data cần recovery.
6. Retry chỉ step idempotent và đã kiểm tra trạng thái.
7. Re-run impact analysis nếu graph hoặc scope thay đổi.
8. Mở lại approval nếu plan version đã đổi.
9. Kiểm tra positive/negative behavior của consumers.
10. Ghi audit và cập nhật owner về partial state.

### 25.3. Không tự động tiếp tục sau blocker

Nếu một consumer mới xuất hiện hoặc owner báo còn dùng, operation cần pause/block để review. Không nên có logic “approval đã có rồi nên cứ xóa” khi evidence mới làm thay đổi blast radius.

## 26. Communication, RACI và support

### 26.1. Stakeholder communication

Thông báo nên nêu:
- Resource/scope bị retire.
- Lý do và thời gian.
- Consumers/teams bị ảnh hưởng theo quyền.
- Những action owners cần thực hiện.
- Cutover/drain window.
- Expected impact và fallback.
- Approval/support route.
- Deadline/retention/deletion behavior.
- Kết quả sau khi hoàn tất.

Không tiết lộ dependency metadata hoặc data của team khác cho người không có quyền.

### 26.2. RACI tham chiếu

| Hoạt động | Requesting app owner | Dependent app owner | Platform owner | Data/Security owner | SRE/Provider |
| --- | --- | --- | --- | --- | --- |
| Request retirement | R | I | C | C | I |
| Discover dependencies | C | C | A/R | C | R |
| Confirm consumer impact | C | A/R | C | C | I |
| Approve data/retention | C | I | C | A/R | C |
| Approve shared resource deletion | C | C | A/R | C | C |
| Drain/detach consumers | R | A/R | C | I | C |
| Execute provider delete | I | I | A | C | R |
| Verify remaining services | C | A/R | R | C | R |
| Cleanup and audit | C | I | A/R | C | R |

RACI cần được điều chỉnh theo tổ chức; mỗi quyết định cần một accountable owner rõ ràng.

### 26.3. Escalation khi owner không phản hồi

Không tự xóa resource critical vì không nhận được câu trả lời. Có thể:
- Escalate tới team manager/service owner.
- Đặt resource ở RETIRING/DELETE_BLOCKED.
- Tạm dừng tạo binding mới.
- Giới hạn chi phí/capacity theo policy mà không phá workload.
- Đặt review deadline và ghi audit.
- Dùng governance process để xác định owner.

## 27. Recovery và rollback khi deletion gây tác động

### 27.1. Delete có reversible không?

| Resource/action | Khả năng phục hồi |
| --- | --- |
| Unbind app | Thường bind lại được nếu resource còn |
| Disable consumer | Có thể bật lại, nhưng message backlog cần kiểm tra |
| Revoke credential | Có thể tạo/rotate credential mới, không khôi phục secret cũ |
| Remove DNS record | Có thể tạo lại, nhưng caches/TTL gây delay |
| Delete logical DB | Có thể restore nếu backup/retention hợp lệ |
| Delete queue | Messages có thể mất nếu không có archive/replay |
| Delete bucket | Phụ thuộc versioning, retention, backup và provider |
| Delete KMS key | Có thể không phục hồi được dữ liệu đã mã hóa |
| Delete shared cluster | Recovery có thể phức tạp, tốn thời gian và data loss |

### 27.2. Recovery plan phải có trước delete

- Recovery point/backup reference.
- Owner có quyền yêu cầu restore.
- Thời gian/chi phí phục hồi dự kiến.
- IAM/network/keys cần để restore.
- Data validation và app smoke tests.
- Communication và incident command.
- Conditions không thể rollback.
- Retention window và deadline.

Không coi snapshot là đủ nếu chưa xác minh key, restore path và compatibility.

### 27.3. Nếu xóa nhầm

1. Dừng các thao tác cleanup tiếp theo.
2. Mở incident và xác định resource/provider scope.
3. Giữ logs/audit/evidence.
4. Xác minh backup/version/recovery options.
5. Liên hệ owners và support route.
6. Phục hồi vào môi trường an toàn theo approval.
7. Khôi phục identity/network/binding.
8. Kiểm chứng data/application behavior.
9. Đối soát downstream effects.
10. Sau incident, bổ sung guardrails và review deletion plan.

## 28. Retention, residual resources và cost cleanup

### 28.1. Residual inventory

Kiểm tra:
- Snapshots/backups.
- Object versions/delete markers.
- Queue archives/DLQ.
- CDC/replication slots.
- Staging/export files.
- Recovery instances.
- IAM roles, secrets, certificates.
- DNS aliases, endpoints, firewall rules.
- Monitoring agents/dashboards.
- Provider reservations and billing tags.

### 28.2. Retention và legal hold

- Data owner quyết định dữ liệu nào phải giữ.
- Backup retention có thể khác primary resource TTL.
- Legal hold có thể ngăn deletion thường lệ.
- Audit logs có retention riêng.
- Key destruction có thể làm mất khả năng đọc backup.
- Cross-region copies phải theo residency policy.
- Deletion evidence phải ghi những bản sao nào còn tồn và vì sao.

Không xóa backup/objects chỉ để giảm chi phí nếu retention/hold chưa được xử lý bởi người có thẩm quyền.

### 28.3. Cost closure

Một decommission hoàn tất cần:
- Billing/cost center owner được cập nhật.
- Residual backup costs được gán owner.
- Temporary resources có expiry.
- Orphaned resources được inventory.
- Reservations/commitments được xem xét.
- Actual cost saving được đo sau thời gian billing phù hợp.

Không tuyên bố tiết kiệm toàn bộ chi phí ngay khi instance bị xóa nếu snapshot và network charges còn tồn.

## 29. Case study: xóa một shared PostgreSQL instance mà không làm gián đoạn consumer khác

**Bối cảnh giả định:** Công ty Hải Đăng có một IDP cung cấp shared PostgreSQL cho các ứng dụng dev và một số workload cũ. Team-orders muốn xóa database logical `orders-old` sau khi chuyển sang dedicated instance. Shared cluster vẫn phục vụ team-billing và team-reporting.

Inventory ban đầu:
- `order-api` dùng read/write trên `orders-old`.
- `billing-worker` đọc một view để đối soát.
- `monthly-report` chạy ngày đầu tháng.
- `analytics-export` dùng CDC.
- Một DR runbook có bước verify database.
- Shared broker nhận event sau khi order transaction commit.
- Backup policy giữ snapshot ở cấp instance.

### 29.1. Phân tích trước delete

| Dependency | Evidence | Owner | Hành động |
| --- | --- | --- | --- |
| order-api | Active connection + binding | team-orders | Chuyển target và verify |
| billing-worker | Query/audit logs | team-billing | Chuyển read contract hoặc xác nhận retire |
| monthly-report | Scheduler manifest | finance-data | Chờ report cycle/test có kiểm soát |
| analytics-export | CDC subscription | data-platform | Chuyển checkpoint/consumer |
| DR runbook | Recovery procedure | SRE | Cập nhật và diễn tập |
| Shared cluster | Resource graph | platform-data | Giữ nguyên |
| Instance backup | Backup inventory | data owner | Giữ theo retention policy |

### 29.2. Quy trình

1. Tạo deletion plan cho **logical database** `orders-old`, không chọn cluster.
2. Discovery bindings, DB sessions, grants, CDC, jobs, backup và DR.
3. Gửi owner confirmations tới team-orders, team-billing, finance-data, data-platform và SRE.
4. Chuyển order-api sang dedicated target và xác minh giao dịch.
5. Chuyển billing-worker sang approved read view/API hoặc xác nhận không còn cần.
6. Chuyển analytics-export checkpoint; theo dõi CDC lag.
7. Chạy monthly-report trong test window hoặc chờ owner xác nhận cycle.
8. Cập nhật DR runbook và restore references.
9. Đặt database read-only/drain connections theo change window.
10. Verify không còn required consumer; lấy final approval.
11. Drop logical database theo provider/engine semantics.
12. Giữ shared cluster và các tenant khác hoạt động.
13. Giữ snapshot/backup theo policy; không xóa instance-level backup nếu còn chứa dữ liệu tenant khác.
14. Kiểm tra app health, report, billing, CDC, IAM và residual cost.

### 29.3. Một tình huống blocker

Discovery cho thấy monthly-report chưa có owner xác nhận và chỉ chạy mỗi tháng. Dù không thấy query trong 20 ngày, plan vẫn **BLOCKED**. Team platform tìm finance-data owner qua scheduler/catalog, tổ chức chạy thử trên target, rồi cập nhật evidence.

Không dùng “no connections in last 20 days” để vượt blocker.

### 29.4. Kết quả đóng

Decommission chỉ được COMPLETED khi:
- order-api và billing/reporting dependencies có kết quả rõ.
- CDC/DR paths đã chuyển hoặc được retire có phê duyệt.
- Shared cluster và tenants khác vẫn healthy.
- Backup/retention và legal hold được xử lý.
- Database logical đã xóa đúng scope.
- Audit và cost owner cập nhật.
- Không còn credential/binding của consumer cũ.
- Owner sign-off được lưu.

## 30. Metrics và scorecard cho deletion safety

### 30.1. Các chỉ số nên đo

| Metric | Ý nghĩa |
| --- | --- |
| Dependency discovery coverage | Tỷ lệ resource có inventory và owner/evidence đủ |
| Unknown dependency rate | Tỷ lệ dependency chưa rõ owner/usage |
| Dry-run blocker rate | Tỷ lệ plan bị chặn bởi policy/evidence |
| Owner confirmation lead time | Thời gian thu nhận xác nhận |
| Decommission completion rate | Tỷ lệ operation kết thúc verified |
| Deletion-caused incident rate | Incident có nguyên nhân từ delete/decommission |
| Dependent service SLO impact | Số/độ dài ảnh hưởng downstream |
| Rollback/recovery rate | Tỷ lệ cần phục hồi sau delete |
| Residual resource count | Backup/role/staging còn tồn |
| Orphaned resource age | Tuổi resource không có owner |
| Manual toil | Handoff và thao tác thủ công |
| Cost closure time | Thời gian đóng residual billing |
| False-positive blocker rate | Plan bị chặn nhầm do graph stale |
| False-negative dependency rate | Dependency bị bỏ sót |

### 30.2. Phân khúc metric

Theo:
- Resource type.
- Shared vs dedicated.
- Environment/criticality.
- Delete scope: binding/logical resource/instance/cluster/account.
- Dependency type.
- Discovery source/confidence.
- Self-service vs assisted.
- Owner response time.
- Reversible vs irreversible action.
- Provider/account/region.

Một tỷ lệ decommission success cao nhưng incident sau delete tăng là dấu hiệu guardrails chưa đủ.

### 30.3. Không tối ưu nhầm số lần delete

Tăng số resource đã xóa không phải mục tiêu sản phẩm nếu phải đánh đổi safety. Giá trị của IDP là giúp retire đúng resource nhanh hơn với impact được hiểu và bằng chứng đầy đủ.

## 31. Anti-patterns khi kiểm tra dependency trước khi xóa

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Không thấy traffic 24 giờ nên xóa | Bỏ sót batch/DR/external consumer | Observation window theo workload cadence |
| Chỉ dựa catalog bindings | Bỏ sót manual config và external refs | Kết hợp telemetry, config, scheduler và owner |
| Xóa app thì xóa mọi resource cùng tag | Xóa nhầm shared dependencies | Scope theo resource ownership và dependency graph |
| Owner tag do user nhập được coi là authority | Xóa sai người sở hữu | Verify từ catalog/IAM/governance |
| Không truy vấn downstream dependents | Consumer bị gián đoạn | Traverse reverse dependency graph |
| Không tìm transitive dependency | Analytics/reporting downstream hỏng | Multi-hop impact analysis |
| Xóa shared cluster vì một tenant retire | Nhiều app outage | Tenant-scoped deletion |
| Xóa IAM role theo tên | Workload khác mất quyền | Principal/assume-role inventory |
| Xóa secret không kiểm tra restart path | Autoscale/redeploy fail | Reference inventory và staged revoke |
| Xóa certificate trước khi thay | TLS outage | SAN/consumer inventory và rotation |
| Xóa DNS mà bỏ qua cache | Client tiếp tục gọi endpoint cũ | TTL/connection/cache transition |
| Purge queue để nhanh xóa | Mất message | Drain, archive, DLQ owner approval |
| Xóa bucket không xét object versions | Mất data/retention evidence | Version, hold, lifecycle inventory |
| Bỏ qua backup/restore dependencies | Mất khả năng recovery | Backup/vault/key dependency graph |
| Dry-run không có expiry | Approval cũ dùng cho state mới | Versioned plan và freshness check |
| Approval chung cho mọi scope | Scope mở rộng trái phép | Approval gắn plan hash/version |
| Checkbox xác nhận thay discovery | Bypass hard gates | Server-side evidence and owner review |
| Delete timeout thì retry ngay | Có thể chạy duplicate destructive action | Reconcile actual provider state |
| Operation SUCCESS nghĩa resource đã xóa hết | Residual data/cost còn tồn | Verify provider, backups, IAM và billing |
| Không giữ source trong rollback window | Khó phục hồi sau cutover | Recovery-aware retention plan |
| Xóa nguồn trước khi chuyển scheduled job | Batch fail vào chu kỳ tiếp theo | Scheduler inventory và owner sign-off |
| Không thông báo dependent owners | Không ai chuẩn bị fallback | Change communication |
| Xóa key dùng chung | Backup/object không đọc được | KMS key reference inventory |
| Decommission chỉ đổi owner tag | Alert/secret/billing vẫn thuộc team cũ | Handover and access verification |
| Không đo false negatives | Lặp lại sự cố bỏ sót dependency | Post-incident graph correction |

## 32. Bài tập thực hành: đánh giá một deletion plan có shared dependencies

**Bối cảnh giả định:** Một công ty có 20 nhóm ứng dụng. IDP cung cấp shared PostgreSQL, shared broker, cache, object storage, workload identity và private network. Team-media muốn retire một service upload cũ cùng các resources được tạo cách đây hai năm.

Inventory ban đầu:
- Media API hiện không có request trong 10 ngày.
- Một scheduled export chạy vào ngày cuối tháng.
- Billing service đọc bảng `media_asset` để đối soát.
- Một queue có backlog 4.200 messages và DLQ 18 messages.
- Bucket có 1,2 triệu objects, versioning và retention.
- Một IAM role được 3 deployments assume.
- Certificate có SAN cho cả endpoint cũ và webhook khác.
- Một private DNS alias được partner sử dụng.
- Owner của một batch job chưa xác định.
- Có backup snapshot của shared database instance chứa dữ liệu của các team khác.

### 32.1. Nhiệm vụ

1. Vẽ dependency graph có cả direct/transitive dependencies.
2. Phân loại runtime, scheduled, event-driven, external, security và recovery dependencies.
3. Chọn observation window phù hợp với monthly export.
4. Xác định những evidence cần thu từ catalog, deployments, scheduler, IAM, DNS, certificate và telemetry.
5. Xác định resource scope nào có thể xóa và resource nào shared cần giữ.
6. Viết impact matrix theo criticality, confidence và reversibility.
7. Thiết kế deletion plan/dry-run response với blockers cụ thể.
8. Xác định approval cần có từ data owner, billing, partner owner và platform.
9. Đưa ra trình tự retire, drain, detach, revoke và delete.
10. Xử lý 4.200 messages và 18 DLQ messages; nêu owner và retention decision.
11. Chuyển hoặc retire bucket data có kiểm tra object versions, URLs và legal hold.
12. Tách IAM role để không ảnh hưởng hai deployments còn lại.
13. Thay certificate/DNS alias theo compatibility window.
14. Viết state machine và cách xử lý partial failure/provider timeout.
15. Đặt positive/negative tests sau khi delete.
16. Xác định recovery path và residual cost.
17. Đề xuất 8 metrics và 6 guardrails.

### 32.2. Gợi ý hướng giải

- **Không xóa ngay:** 10 ngày không request không bao phủ monthly export.
- **Billing dependency:** cần owner xác nhận chuyển read contract hoặc ngừng dùng.
- **Queue:** backlog/DLQ cần quyết định drain/replay/archive/purge có phê duyệt.
- **Bucket:** object versions/retention/URLs phải được inventory; xóa app không tự xóa nghĩa vụ dữ liệu.
- **IAM:** tách quyền cho 3 deployments, chỉ revoke principal cũ sau verification.
- **Certificate/DNS:** SAN và partner alias khiến scope rộng hơn service upload.
- **Shared DB backup:** không xóa instance-level snapshot nếu chứa dữ liệu tenant khác.
- **Unknown batch owner:** blocker cho tới khi tìm được accountable owner hoặc có quyết định governance.
- **Completion:** phải chứng minh service khác hoạt động, endpoint cũ không còn consumer hợp lệ và residual resources có owner/expiry.

## 33. Checklist trước khi cho phép delete

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Resource ID và provider scope chính xác? | Instance/logical resource/tenant/account |
| Requester có quyền trên scope? | IAM/catalog authorization |
| Resource owner và data owner rõ? | Owner records và authority |
| Downstream dependencies đã discovery? | Graph, bindings, config, telemetry |
| Có transitive dependencies? | Multi-hop impact paths |
| Scheduled/batch/DR jobs đã kiểm tra? | Scheduler, runbook, owner confirmation |
| External consumers/contracts đã kiểm tra? | Partner/API/URL inventory |
| Observation window đủ dài? | Workload cadence và telemetry retention |
| Confidence/blind spots được ghi? | Evidence source, timestamps, uncertainty |
| Shared resource scope đã xác định? | Tenant boundary và backend ownership |
| Database dependencies đã xử lý? | Sessions, views, CDC, replicas, backup |
| Queue/stream backlog/DLQ đã xử lý? | Owner decision, offsets, replay |
| Object versions/retention/URLs đã xử lý? | Inventory, legal hold, lifecycle |
| Cache/session/lock semantics đã kiểm tra? | Rebuild/fallback test |
| IAM role có consumers khác? | Assume-role/principal inventory |
| Secret references và restart paths đã kiểm tra? | Secret refs và deployment history |
| Certificate SAN/clients đã kiểm tra? | Certificate inventory/rotation |
| DNS/network references đã kiểm tra? | Resolver, routes, endpoints, aliases |
| Backup/vault/key dependencies đã kiểm tra? | Restore/retention/KMS references |
| Recovery/rollback plan có thật? | Tested recovery path và owner |
| Hard policy gates đạt? | Data, security, compliance, change |
| Dry-run có version/expiry? | Plan hash, graph snapshot, evidence age |
| Approval gắn đúng plan/scope? | Approver, timestamp, expiry |
| Consumers đã thông báo? | Communication records |
| Drain/detach đã hoàn tất? | Per-consumer status |
| Positive tests của services còn lại đạt? | Smoke/SLO checks |
| Negative tests của access cũ đạt? | Policy simulation/test identity |
| Provider deletion đã verify? | Actual provider state |
| Residual backup/data có owner? | Retention, legal hold, expiry |
| Temporary credentials đã revoke? | IAM/secret audit |
| Cost owner và residual charges rõ? | Billing tags/FinOps report |
| Audit evidence được lưu? | Operation, approvals, outcomes |
| Có post-decommission observation window? | Scheduled job/partner/DR monitoring |
| Owner sign-off đã đủ? | App, data, platform, dependent owners |

## 34. Ghi nhớ

- **Không thấy traffic không có nghĩa không còn dependency.** Scheduled jobs, DR, replay, external consumers và credentials tiềm ẩn có thể chỉ được dùng theo chu kỳ.
- Dependency graph cần mô tả node, edge, direction, owner, evidence, freshness và confidence; tìm downstream dependents và transitive impact trước khi xóa.
- Catalog bindings là một nguồn; cần đối chiếu deployment/configuration, IAM, network, DNS, secrets, certificates, telemetry, scheduler và owner confirmation.
- Phân biệt **unused, unbound, retired, decommission-ready, deleted và verified decommissioned**. Một trạng thái không tự chứng minh trạng thái tiếp theo.
- Xóa phải đúng scope: logical database/queue/bucket prefix/tenant resource khác với shared cluster/account/network/key.
- Data, backup, retention, legal hold và recovery có lifecycle riêng; xóa compute không đồng nghĩa xóa mọi bản sao.
- Pre-delete dry-run phải nêu dependents, impact, blind spots, approvals, action order, recovery và residual cost; plan cần version, expiry và freshness.
- **Retire, drain, detach, revoke, delete và verify** là các bước khác nhau. Chuyển workload trước khi xóa backend, thu hồi quyền đúng scope và kiểm tra consumers còn lại.
- IAM, secrets, certificates, DNS, network, KMS và backup vault có thể là dependency dùng chung; không xóa theo tên/tag đơn thuần.
- Deletion API cần authorization server-side, idempotency, operation states, audit, reconciliation và partial-failure handling.
- Shared resource deletion phải bảo vệ tenants còn lại bằng positive/negative tests và tenant-scoped actions.
- Recovery plan phải có trước hành động irreversible; rollback bằng cách tạo lại resource không tự khôi phục message, key, dữ liệu hay external state.
- Đo discovery coverage, unknown dependencies, deletion-caused incidents, owner response, residual resources, cost closure và downstream SLO impact.
- IDP trưởng thành giúp developer **hiểu impact, xin duyệt đúng người, thu hồi từng dependency và chứng minh không làm gián đoạn dịch vụ khác**.

**Câu hỏi tự kiểm tra:** Một database không có kết nối trong 14 ngày, catalog không có binding, nhưng còn backup, một batch job chạy mỗi tháng và một IAM role được hai workload khác assume. Bạn sẽ giữ trạng thái deletion plan nào, cần thu thập evidence/approval gì và theo thứ tự nào mới được phép decommission?
