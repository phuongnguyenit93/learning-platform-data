# Điều phối failover khu vực với nhóm hạ tầng và dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định khi nào sự cố tại một region cần kích hoạt regional disaster recovery (DR) hoặc failover dựa trên tác động dịch vụ, failure domain, khả năng khôi phục tại chỗ và tiêu chí đã phê duyệt.
- Phân biệt failover hạ tầng, failover dữ liệu, chuyển hướng traffic và chuyển quyền ghi (writer ownership); hiểu vì sao các thao tác này phải được điều phối như một thay đổi thống nhất.
- Đọc và áp dụng RTO, RPO, replication lag, recovery point, capacity headroom và dependency map theo từng dịch vụ.
- Tổ chức Incident Command với các workstream Infrastructure, Network/DNS, Platform, Database/Data, Application, Security/Identity và Communications.
- Đánh giá region nguồn còn hoạt động một phần hay đã mất; phân biệt lỗi data plane, control plane, shared dependency và mất observability.
- Bảo vệ tính toàn vẹn dữ liệu bằng fencing, writer lease, quorum, replication checks, write freeze và quy trình chống split-brain.
- Chọn chiến lược phù hợp: active-active, active-passive, warm standby, pilot light hoặc restore từ backup; hiểu trade-off về consistency, chi phí, thời gian và độ phức tạp.
- Điều phối trình tự khôi phục network, identity, secrets, keys, compute, storage, database, queue, cache, DNS/global traffic management và application.
- Chuyển traffic theo từng bước có canary, guardrail, rollback/forward-recovery và xác nhận end-to-end.
- Thực hiện failback an toàn sau khi region nguồn ổn định, đồng bộ dữ liệu, chuyển writer có fencing và tránh quay lại quá sớm.
- Truyền thông chính xác về impact, RTO/RPO, dữ liệu có thể mất, phạm vi phục hồi và quyết định đang chờ authority.
- Viết runbook, diễn tập tabletop/game day và postmortem không đổ lỗi với action có owner, deadline và bằng chứng retest.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Regional failover là hoạt động phối hợp nhiều lớp: Infrastructure có thể khởi tạo compute/network ở region dự phòng, nhưng chỉ Data owner mới có thể xác nhận điểm khôi phục, quyền ghi và tính nhất quán. Application/Service owner xác nhận hành trình người dùng; IC điều phối quyết định và nguồn lực.

> **Nguyên tắc:** Chuyển traffic sang region dự phòng không đồng nghĩa dữ liệu đã sẵn sàng để ghi. Một database replica có thể đang chạy nhưng còn lag; một DNS record có thể đã đổi nhưng client vẫn cache địa chỉ cũ; một cloud control API có thể báo operation complete trong khi endpoint chưa phục vụ. Failover chỉ an toàn khi **quyền ghi được xác định duy nhất, recovery point được Data owner chấp nhận, dependency đủ dùng và traffic được xác minh bằng giao dịch thực**.

## 1. Regional failover là gì?

Regional failover là quá trình chuyển dịch vụ hoặc một phần workload từ region đang gặp sự cố sang region khác theo kế hoạch DR. Tùy kiến trúc, hoạt động này có thể bao gồm:

- Chuyển traffic public và internal sang endpoint ở region dự phòng.
- Chuyển quyền ghi của database hoặc distributed datastore.
- Kích hoạt compute, Kubernetes cluster, storage, network và dependency đã chuẩn bị.
- Khôi phục queue, object, cache, search index, secrets và identity.
- Thay đổi DNS, global load balancer, anycast/BGP hoặc routing policy.
- Chuyển lịch chạy job, consumer, scheduler và background worker.
- Cập nhật monitoring, alert routing, paging và support ownership.
- Điều phối customer communication và trạng thái dịch vụ.

Failover có thể áp dụng cho toàn bộ hệ thống, một business capability, một shard, một tenant hoặc một workload. Phạm vi phải được xác định theo dependency map và dữ liệu, không mặc định “regional failover” luôn có nghĩa chuyển tất cả dịch vụ.

### 1.1. Failover khác với các thao tác liên quan

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Failover** | Chuyển hoạt động sang thành phần/region dự phòng | Region đích có thể tiếp nhận workload và traffic không? |
| **Traffic shift** | Chuyển một phần hoặc toàn bộ request | Backend đích đã đủ khỏe và đúng dữ liệu chưa? |
| **Database promotion** | Chuyển replica thành writer/primary | Writer cũ đã được fence chưa, recovery point là gì? |
| **Restore** | Khôi phục từ backup/snapshot/log | Dữ liệu phục hồi tới thời điểm nào, có đạt RPO không? |
| **Failback** | Chuyển dịch vụ trở lại region nguồn sau khi sửa | Dữ liệu hai phía đã hội tụ và writer ownership đã rõ chưa? |
| **Disaster declaration** | Authority xác nhận kích hoạt quy trình DR theo policy | Ai có quyền tuyên bố và phạm vi quyết định là gì? |
| **Degraded mode** | Tiếp tục một phần chức năng với giới hạn | Chức năng nào tắt, dữ liệu nào được phép ghi? |

Không dùng các từ này thay thế nhau trong bridge hoặc status update. Ví dụ “đã failover” cần nói rõ đã chuyển traffic, đã promote writer, hay mới khởi tạo workload dự phòng.

### 1.2. Failure domain theo region

Region thường chứa nhiều Availability Zones (AZ), nhưng ranh giới thực tế phụ thuộc nhà cung cấp và kiến trúc. Một sự cố có thể chỉ ảnh hưởng:

- Một AZ hoặc một subnet.
- Một dịch vụ managed trong region.
- Regional control plane trong khi workload/data plane còn chạy.
- Network egress, DNS resolver, identity hoặc KMS.
- Storage/replication path giữa các region.
- Toàn region hoặc một số tenant/account.

Không nâng lên regional disaster chỉ vì một AZ hoặc một API lỗi. Ngược lại, một shared dependency có thể làm nhiều region cùng mất khả năng phục vụ dù compute ở region dự phòng vẫn chạy.

## 2. Điều kiện kích hoạt và quyền quyết định

### 2.1. Không có một ngưỡng chung cho mọi hệ thống

Quyết định failover dựa trên:

- User-facing impact và business criticality.
- Dự báo thời gian khôi phục tại region nguồn.
- RTO/RPO của dịch vụ và dữ liệu.
- Mức độ tin cậy của telemetry/provider status.
- Khả năng phục hồi của region đích và shared dependencies.
- Tình trạng replication, quorum, backup và writer fencing.
- Nguy cơ làm xấu thêm tình hình nếu chuyển region.
- Authority và policy DR đã được tổ chức phê duyệt.

Một lỗi ngắn ở control API chưa chắc cần failover. Một lỗi data plane rộng, thời gian phục hồi không rõ và region đích đã sẵn sàng có thể cần kích hoạt sớm hơn. IC điều phối bằng chứng và escalation; quyền tuyên bố disaster/failover phải theo ma trận authority của tổ chức.

### 2.2. Trigger mẫu

| Trigger | Bằng chứng cần có | Hành động ban đầu |
| --- | --- | --- |
| Public service mất trên diện rộng | Synthetic/client SLI từ nhiều vantage points | Mở incident, xác định failure domain |
| Nhiều AZ trong region không phục vụ | Provider status, LB/compute/network telemetry | Đánh giá regional impact |
| Database primary không thể phục hồi trong RTO | DB health, replication state, provider ETA | Gọi Data authority và DR approver |
| Region control plane lỗi nhưng data plane còn phục vụ | External SLI tốt, API/management lỗi | Đánh giá recovery risk, không tự động chuyển |
| Region nguồn có nguy cơ mất dữ liệu hoặc storage integrity | Data alarms, I/O/replication errors | Bảo vệ dữ liệu, dừng thao tác ghi nguy hiểm |
| Shared dependency ảnh hưởng cả source và target | DNS/IAM/KMS/network/provider evidence | Xác minh target có thực sự độc lập |
| RTO dự kiến sẽ bị vượt | Incident timeline, recovery estimate | Chuẩn bị quyết định failover sớm |

### 2.3. Decision authority

| Vai trò | Quyền/trách nhiệm điển hình |
| --- | --- |
| Incident Commander (IC) | Điều phối, severity, timeline, phân công và nhịp cập nhật |
| DR/Business authority | Tuyên bố disaster hoặc cho phép failover theo policy |
| Infrastructure lead | Xác nhận khả năng region đích và điều phối compute/network/platform |
| Data authority / DBA lead | Chấp nhận recovery point, writer promotion, fencing và data risk |
| Service owner | Xác nhận business impact, degraded mode và service validation |
| Security authority | Quyết định security exception, identity/key exposure và access changes |
| Change approver | Phê duyệt thay đổi khẩn cấp theo quy trình |
| Operator | Thực hiện change đã được duyệt và báo kết quả |
| Communications lead | Phát thông tin theo nội dung đã xác minh |
| Scribe | Ghi quyết định, owner, timestamp, evidence và outcome |

Một người có thể kiêm vai trò khi incident nhỏ, nhưng quyết định dữ liệu phải có Data authority. IC không tự thay thế DBA/Data owner để chấp nhận mất dữ liệu hoặc promote writer.

## 3. RTO, RPO và các mốc khôi phục

### 3.1. RTO

**Recovery Time Objective (RTO)** là mục tiêu thời gian tối đa để khôi phục một dịch vụ hoặc capability sau gián đoạn theo định nghĩa của tổ chức. Cần ghi rõ điểm bắt đầu và điểm kết thúc:

- Bắt đầu từ lúc service impact hay lúc incident được khai báo?
- Kết thúc khi endpoint trả health check, khi business transaction thành công, hay khi service đạt SLO?
- Có tính thời gian xác minh dữ liệu và capacity không?
- RTO áp dụng cho service, từng dependency hay toàn bộ business process?

Không dùng “cluster đã lên” làm mốc RTO nếu người dùng vẫn chưa hoàn tất được giao dịch.

### 3.2. RPO

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa được chấp nhận theo thời gian hoặc chính sách. RPO phải gắn với loại dữ liệu và business capability:

- Transactional database có thể có RPO khác object uploads.
- Event stream/queue có thể có lag và retention riêng.
- Search index có thể tái tạo từ source of truth.
- Cache thường có thể rebuild, nhưng cache chứa session/authorization có thể nhạy cảm.
- Audit/financial records có thể có yêu cầu không mất hoặc reconciliation bắt buộc.

RPO không phải lời hứa rằng replica luôn có dữ liệu mới nhất. Trong asynchronous replication, failover có thể mất các commit chưa được chuyển sang region đích.

### 3.3. Các khái niệm dữ liệu cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Replication lag** | Khoảng trễ hoặc lượng dữ liệu chưa áp dụng tại replica |
| **Recovery point** | Mốc dữ liệu cuối cùng có thể phục hồi và được xác nhận |
| **RPO achieved** | Mức mất dữ liệu ước tính so với policy |
| **Commit acknowledged** | Client nhận xác nhận commit theo semantics của hệ thống |
| **Durability** | Khả năng dữ liệu đã xác nhận vẫn tồn tại theo guarantee |
| **Consistency** | Các lần đọc/ghi tuân theo model/constraint của hệ thống |
| **Quorum** | Số thành viên cần thiết để một quyết định/commit được chấp nhận |
| **Fencing** | Cơ chế ngăn writer/leader cũ tiếp tục ghi |
| **Reconciliation** | Đối chiếu và xử lý khác biệt dữ liệu sau khi các phía hoạt động lại |

### 3.4. RTO/RPO là mục tiêu, không phải bằng chứng

RTO 30 phút không chứng minh hệ thống có thể failover trong 30 phút. RPO 5 phút không chứng minh replica lag hiện tại luôn dưới 5 phút. Phải đo qua drill, metrics và bằng chứng phục hồi. Nếu RPO không thể xác định trong incident, ghi `unknown` và gọi Data authority; không tự tuyên bố đạt.

## 4. Kiến trúc DR và lựa chọn chiến lược

### 4.1. Backup and restore

Region đích không chạy workload liên tục; khi có disaster, đội tạo hạ tầng và restore từ backup/snapshot/log.

- Chi phí standby thấp hơn.
- RTO thường dài do cần provision và restore.
- RPO phụ thuộc backup frequency, log shipping và integrity.
- Cần kiểm tra khả năng truy cập backup, key, catalog và credentials khi source region lỗi.

Phù hợp workload có thể chịu RTO dài hơn hoặc dữ liệu có thể phục hồi theo backup policy.

### 4.2. Pilot light

Một số thành phần nền tảng quan trọng đã tồn tại ở region đích, như network, IAM integration, key access, image/artifact, database replication hoặc automation. Capacity/application được scale lên khi cần.

- Khởi động nhanh hơn backup/restore.
- Phải kiểm tra thành phần tối thiểu có thực sự độc lập.
- Có thể phát hiện quá muộn rằng image, secret hoặc quota không đủ.

### 4.3. Warm standby

Region đích có môi trường chạy ở capacity thấp, dữ liệu được replicate và health được giám sát. Khi failover, scale capacity và chuyển traffic.

- RTO thường thấp hơn pilot light.
- Cần kiểm tra headroom và quota khi tăng tải.
- Cần giữ config/secret/schema tương thích với source.

### 4.4. Hot standby / active-passive

Workload ở region đích đã chạy và thường xuyên được kiểm tra, nhưng một region là writer hoặc primary cho từng dữ liệu quan trọng.

- Có thể chuyển traffic nhanh.
- Rủi ro tập trung ở writer promotion, fencing và consistency.
- Hai region cùng nhận ghi ngoài ý muốn có thể gây split-brain.

### 4.5. Active-active

Nhiều region cùng phục vụ traffic và có thể cùng nhận ghi tùy data model.

- Không phải mọi database đều hỗ trợ multi-region writes an toàn.
- Cần giải quyết conflict, ordering, idempotency và ownership theo shard/tenant.
- Failover có thể là traffic rebalancing thay vì promote một primary.
- Một region mất có thể khiến capacity còn lại quá tải.

### 4.6. Bảng lựa chọn

| Mô hình | RTO tương đối | RPO tương đối | Điểm khó |
| --- | --- | --- | --- |
| Backup/restore | Cao hơn | Phụ thuộc backup/log | Restore time, backup access, data validation |
| Pilot light | Trung bình đến cao | Phụ thuộc replication/backup | Provision và scale đúng thứ tự |
| Warm standby | Trung bình đến thấp | Phụ thuộc replication | Capacity, config drift, writer switch |
| Hot standby | Thấp hơn | Có thể thấp nếu replication phù hợp | Fencing, promotion, split-brain |
| Active-active | Có thể rất thấp cho traffic | Phụ thuộc data design | Conflict resolution, global capacity, consistency |

Không xếp hạng mô hình chỉ theo RTO/RPO lý thuyết. Chi phí, complexity, operational maturity, data semantics và khả năng diễn tập quan trọng không kém.

## 5. Bản đồ phụ thuộc trước khi chuyển region

### 5.1. Các lớp cần kiểm kê

| Lớp | Câu hỏi trước failover |
| --- | --- |
| DNS / global traffic manager | Control API, authoritative/serving path và TTL có độc lập không? |
| Network | VPC/VNet, subnet, route, firewall, NAT, egress, private link đã có chưa? |
| Identity / IAM | Workload và operator có thể xác thực ở region đích không? |
| KMS / secrets | Key và secret có thể truy cập/unwrap ở region đích không? |
| PKI / certificate | Cert, trust chain, renewal và mTLS identities có hợp lệ không? |
| Compute / Kubernetes | Quota, nodes, autoscaler, images, registries và runtime đã sẵn sàng? |
| Storage | Volume/object access, replication và encryption keys có hoạt động? |
| Database | Replica lag, recovery point, writer ownership và connection endpoint? |
| Queue / streaming | Partition ownership, consumer offsets, backlog và duplicate handling? |
| Cache / session | Có thể rebuild? Session affinity/TTL có ảnh hưởng user? |
| Search / analytics | Index có source of truth và khả năng rebuild không? |
| Observability | Metrics/logs/traces, synthetic, alerting và paging có chạy độc lập? |
| Third-party | Provider, payment, email, identity, SaaS allowlists có chấp nhận egress mới? |
| Operations | Runbook, access, approval, break-glass, contacts và support contract? |

### 5.2. Shared dependency có thể phá hỏng DR

Region đích có thể dùng chung:

- Global IAM/control API.
- DNS registrar hoặc global DNS management.
- KMS root/account-level key service.
- Artifact registry hoặc container image registry.
- Secret manager.
- CI/CD control plane.
- Monitoring, paging hoặc chat/incident bridge.
- Network backbone, transit gateway, identity federation.
- Third-party API allowlist chỉ cho source region.

Nếu dependency chung hỏng, “region thứ hai” không đồng nghĩa với “đường khôi phục độc lập”. Phải xác định dependency nào regional, zonal, global/account-level và external.

### 5.3. Independence test

Với mỗi dependency quan trọng, ghi:

- Nơi chạy và failure domain.
- Cách xác thực khi source region mất.
- Endpoint/route được dùng từ region đích.
- Owner và escalation contact.
- Bằng chứng đã thử khi cô lập source region trong môi trường drill.
- Hành vi khi chính control plane của dependency bị lỗi.

## 6. Infrastructure workstream: nhiệm vụ và bằng chứng

### 6.1. Network và traffic

Infrastructure/Network team xác minh:

- Region đích có VPC/VNet, subnet, route table, firewall/security policy đúng.
- NAT/egress, private endpoint, peering/transit và IP allowlist.
- Load balancer/Gateway listeners, target registration và health check.
- DNS zone/record, global LB policy, health probes, TTL và resolver behavior.
- TLS certificates, SNI, trust bundle và mTLS giữa các region.
- Capacity của network, connection tracking, bandwidth và cross-region link.
- Egress tới third-party và return path.

### 6.2. Compute và platform

- Quota/limit cho VM, CPU, IP, LB, storage, GPU hoặc managed services.
- Kubernetes nodes, autoscaler, admission policy, CNI/CSI và ingress.
- Container images, package/artifact, bootstrap scripts và version compatibility.
- Secrets, config, certificates, service account và workload identity.
- Node pool/instance type và capacity headroom khi traffic tăng.
- CronJobs, scheduled tasks, consumers, singleton workers và leader election.
- Observability agents và alert routing.

### 6.3. Infrastructure readiness checklist

| Hạng mục | Bằng chứng |
| --- | --- |
| Network | Route/ACL và synthetic connectivity tới dependency |
| Compute | Nodes/instances Ready, quota và capacity |
| Platform | Cluster/API, CNI/CSI, ingress/gateway health |
| Images | Artifact digest/version có thể pull |
| Identity | Workload token/role và operator access |
| Secrets/keys | Có thể retrieve/decrypt theo policy |
| Certificates | Endpoint trình cert đúng; mTLS handshake thành công |
| LB/DNS | Target health, traffic policy và resolver probe |
| Monitoring | Metrics, logs, traces, paging và synthetic |
| External dependencies | Allowlist, callback URL và credential hoạt động |

Infrastructure không tự kết luận dữ liệu sẵn sàng. Trạng thái “cluster Ready” chỉ là một phần của điều kiện DR.

## 7. Data workstream: nhiệm vụ và bằng chứng

### 7.1. Database

Data/DB team xác minh:

- Primary/writer hiện tại và trạng thái của replica.
- Replication mode: synchronous, asynchronous, quorum-based hoặc log shipping.
- Lag theo thời gian và lượng transaction/LSN/position.
- Last durable/acknowledged commit và recovery point.
- Replication channel có đang apply, paused, errored hoặc diverged không.
- Backup, snapshot, WAL/binlog/transaction log có thể truy cập và restore không.
- Encryption key, KMS grants, credential và endpoint.
- Schema/version migration tương thích với application ở target.
- Fencing token, writer lease, leader/quorum và khả năng ngăn source ghi tiếp.

Không có một chỉ số lag duy nhất phù hợp mọi engine. Data team phải dùng semantics của database/replication engine.

### 7.2. Queue và event stream

Cần xác minh:

- Partition/consumer group ownership.
- Offset/sequence đã commit và replication lag.
- Message retention có đủ cho thời gian outage.
- Duplicate delivery và at-least-once processing.
- Idempotency key và deduplication window.
- Dead-letter queue, retry storm và poison messages.
- Producer endpoint/metadata và consumer scaling.
- Ordering guarantee theo partition/key.

Chuyển consumer sang region đích khi source consumer còn chạy có thể xử lý trùng. Cần fencing hoặc xác nhận consumer ownership và offset.

### 7.3. Object storage, cache và search

- Object versioning/replication, delete markers và consistency semantics.
- Replication backlog và object checksum/integrity.
- Encryption keys và policy ở region đích.
- Cache warm-up, session state và TTL.
- Search index version, watermark và nguồn rebuild.
- Backup catalog và restore access khi source control plane không dùng được.

### 7.4. Data readiness checklist

| Hạng mục | Bằng chứng |
| --- | --- |
| Writer ownership | Một writer hợp lệ; source đã fence hoặc được xác nhận không thể ghi |
| Recovery point | LSN/position/timestamp và Data authority chấp nhận |
| RPO | Ước lượng mất dữ liệu có căn cứ |
| Replication | Lag, apply state, errors và consistency |
| Backup | Restore point, checksum, key access và test evidence |
| Queue | Offsets, consumer ownership, duplicate/retry plan |
| Object data | Replication status, version/checksum và key access |
| Schema | App compatibility, migration state và rollback/forward plan |
| Reconciliation | Quy trình phát hiện và xử lý chênh lệch sau recovery |

## 8. Bảo vệ dữ liệu: fencing, quorum và split-brain

### 8.1. Split-brain là gì?

Split-brain xảy ra khi hai node/region cùng tin rằng mình là primary/writer hoặc cùng nhận lệnh ghi cho một logical dataset. Khi hai phía tiếp tục nhận write, dữ liệu có thể diverge, mất update, tạo duplicate hoặc vi phạm business invariants.

Không được promote replica chỉ vì source region không trả lời. Network partition có thể khiến source không truy cập được từ operator nhưng vẫn nhận write từ client khác.

### 8.2. Fencing

Fencing là cơ chế ngăn writer cũ tiếp tục ghi sau khi quyền ownership đã chuyển. Tùy hệ thống có thể dùng:

- Fencing token/epoch tăng đơn điệu.
- Lease/consensus với quorum.
- Storage-level reservation hoặc generation check.
- Network isolation có xác minh.
- Credential/role revocation có kiểm soát.
- Provider/database-specific force failover có semantics rõ.

Một thao tác tắt VM hoặc block network không luôn đủ để fence nếu có writer khác, route khác hoặc control path chưa xác minh. Data owner cần hiểu fencing thực sự được enforce ở đâu.

### 8.3. Quorum và majority

Một số hệ thống yêu cầu quorum để bầu leader hoặc commit write. Khi mất region, số thành viên còn lại có thể không đạt quorum; ép promote có thể gây mất consistency hoặc split-brain. Không thay đổi quorum/voter membership trong incident nếu chưa hiểu protocol và policy.

### 8.4. Read-only và write freeze

Khi không thể chứng minh writer ownership hoặc recovery point, có thể cân nhắc:

- Tạm ngừng write ở ingress/application.
- Chuyển capability sang read-only nếu dữ liệu đọc còn đáng tin.
- Queue write requests ở nơi có durability và idempotency rõ.
- Tắt một số background workers để tránh side effects.
- Giữ endpoint trả thông báo degraded thay vì nhận giao dịch có nguy cơ mất.

Đây là quyết định business/data owner, cần nêu rõ chức năng bị hạn chế, dữ liệu tạm giữ ở đâu và cách xử lý sau khi phục hồi.

## 9. Quy trình điều phối failover: từ detection tới decision

### 9.1. Giai đoạn 1 — mở incident và dựng tình hình

IC ghi:

- Incident ID, severity, thời điểm bắt đầu và timezone.
- Region/AZ/service/tenant và user journeys bị ảnh hưởng.
- Primary/backup ACK, Incident Commander, technical lead và scribe.
- Nguồn quan sát độc lập và giới hạn của từng nguồn.
- Provider status/ticket, change gần đây và failure domain.
- RTO/RPO mục tiêu của capability quan trọng.
- Trạng thái source và target region.

### 9.2. Giai đoạn 2 — tách workstream

| Workstream | Câu hỏi đầu ra |
| --- | --- |
| Infrastructure/Platform | Region đích có thể chạy workload và nhận traffic không? |
| Network/DNS | Traffic có thể chuyển và quay lại có kiểm soát không? |
| Database/Data | Recovery point, writer ownership và fencing có an toàn không? |
| Application | Config, dependencies, schema và business flows có tương thích không? |
| Security/Identity | Operator/workload identity, key, secret, cert và policy có đúng không? |
| Observability | Có đo được target region và customer outcome không? |
| Communications | Impact, quyết định, RTO/RPO và cập nhật tiếp theo là gì? |

Mỗi workstream có owner, deputy, deliverable và thời điểm báo cáo. IC không cần chờ root cause cuối cùng để chuẩn bị target region, nhưng không được cho phép ghi nếu Data authority chưa xác nhận.

### 9.3. Giai đoạn 3 — quyết định có chuyển hay không

Decision packet tối thiểu:

1. User impact và failure domain.
2. Khả năng khôi phục tại source region, provider ETA và uncertainty.
3. RTO/RPO target và dự báo có vượt không.
4. Target readiness: network, compute, identity, secrets, keys, capacity, observability.
5. Data readiness: replication, recovery point, lag, backup, fencing, schema.
6. Shared dependencies có thể cùng lỗi không.
7. Blast radius và tác động khi failover.
8. Approver/authority, operator và change record.
9. Stop conditions, rollback/forward-recovery và communications.
10. Kế hoạch failback hoặc trạng thái chạy tạm ở target.

### 9.4. Giai đoạn 4 — ghi quyết định rõ ràng

Ví dụ decision log:

| Trường | Giá trị mẫu |
| --- | --- |
| Decision ID | DR-DEC-014 |
| Phạm vi | Checkout API + transactional DB, Region A → Region B |
| Căn cứ | Source data endpoint unavailable; target replica lag 42 giây |
| RPO | Policy 5 phút; Data authority chấp nhận recovery point với 42 giây dữ liệu chưa replicate có nguy cơ mất |
| Writer fencing | Source writer fenced qua cơ chế DB/provider đã kiểm chứng |
| Approval | DR authority + Data authority + Security nếu cần |
| Operator | Một DBA được chỉ định; một Infrastructure operator cho traffic |
| Guardrail | Canary 1%, business transaction, DB error/lag và duplicate monitoring |
| Stop condition | Writer ambiguity, integrity error, target capacity breach hoặc canary SLI giảm |
| Next review | Mốc do IC chỉ định, có timezone |

Đây là ví dụ giả định. Không sao chép RPO/lag/approval như giá trị mặc định.

## 10. Trình tự kỹ thuật của regional failover

Trình tự thực tế tùy kiến trúc. Các bước dưới đây là khung phối hợp; Data và Infrastructure owner phải điều chỉnh theo semantics của hệ thống.

~~~mermaid
flowchart TD
    A["Detect regional impact"] --> B["IC opens incident and assigns workstreams"]
    B --> C["Assess source, target and shared dependencies"]
    C --> D{"Failover approved?"}
    D -- "No" --> E["Mitigate in source / degraded mode / keep assessing"]
    D -- "Yes" --> F["Protect source writes and fence old writer"]
    F --> G["Data owner validates recovery point and promotes target"]
    G --> H["Infrastructure validates network, compute, identity and capacity"]
    H --> I["Application smoke tests and dependency checks"]
    I --> J["Canary traffic shift with guardrails"]
    J --> K{"SLI, data and capacity healthy?"}
    K -- "No" --> L["Stop shift; follow approved rollback or forward recovery"]
    K -- "Yes" --> M["Expand traffic in controlled stages"]
    M --> N["Verify transactions, queues, observability and customer flows"]
    N --> O["Declare mitigated / recovered per policy"]
    O --> P["Operate in target and plan failback separately"]
~~~

### 10.1. Trước khi chuyển traffic

- Xác nhận source writer đã được fence hoặc cơ chế ownership bảo đảm không ghi.
- Data authority ghi recovery point và mức RPO thực tế.
- Target database đã promote hoặc mở đúng read/write mode.
- Network route/firewall, LB target, ingress, certificate và DNS sẵn sàng.
- Workload identity, secrets, KMS và external allowlists hoạt động.
- Application version/config/schema tương thích với target data.
- Queue consumers/background jobs có ownership rõ.
- Synthetic và monitoring target đã được xác minh.
- Customer communication đã được chuẩn bị.

### 10.2. Chuyển traffic theo giai đoạn

Một cách tiếp cận có thể là:

1. Internal synthetic hoặc test tenant.
2. Operator-controlled smoke test với dữ liệu thử idempotent.
3. Canary cohort nhỏ hoặc tỷ lệ traffic nhỏ nếu global traffic manager hỗ trợ.
4. Theo dõi error rate, latency, saturation, DB writes, queue lag và duplicate.
5. Mở rộng từng bước theo policy.
6. Dừng nếu stop condition xuất hiện.
7. Sau khi chuyển toàn bộ, tiếp tục theo dõi trong thời gian ổn định do runbook quy định.

Không có tỷ lệ canary chung. Chọn theo khả năng traffic steering, sample size, business risk và mức độ cô lập tenant.

### 10.3. DNS và cache

DNS change không đồng nghĩa client lập tức chuyển endpoint:

- Resolver cache có thể giữ record tới hết TTL.
- OS/runtime/browser có thể cache lâu hơn theo implementation.
- Existing TCP/HTTP2/WebSocket connections có thể tiếp tục tới region cũ.
- Mobile clients và third-party resolvers có hành vi khác nhau.
- DNSSEC, delegation và authoritative health có thể tạo lỗi riêng.
- Negative caching có thể giữ NXDOMAIN/SERVFAIL sau khi record đã sửa.

Cần kiểm tra authoritative answer, recursive resolver và client vantage points. TTL thấp phải được thiết kế trước sự cố; giảm TTL ngay khi incident bắt đầu không xóa cache đã được lưu với TTL cũ.

### 10.4. Global load balancer, anycast và BGP

Với global traffic manager, CDN, anycast hoặc BGP, chuyển traffic có thể dựa trên health policy, route advertisement hoặc weight. Cần:

- Xác minh health check đủ sâu và không chỉ trả TCP open.
- Kiểm tra route propagation và traffic distribution.
- Đánh giá asymmetric routing, egress IP, firewall allowlists và return path.
- Tránh thay đổi BGP/route rộng khi không có network authority.
- Kiểm tra client cohort thực tế, không chỉ control portal.

## 11. Database promotion và recovery point

### 11.1. Trước promotion

Data authority phải xác nhận:

- Primary/source còn reachable từ đâu và có thể đang nhận write không.
- Replica nào có recovery point tốt nhất và trạng thái apply.
- Replication lag/last received/last applied position.
- Các commit acknowledged gần thời điểm lỗi có thể mất không.
- Replication channel có gap hoặc corruption không.
- Có backup/log đủ để recover nếu replica không dùng được không.
- Fencing mechanism đã enforce và có bằng chứng.
- Quorum/leader/lease semantics của engine.
- Application có thể kết nối endpoint/writer mới không.

### 11.2. Asynchronous replication

Trong asynchronous replication, source có thể xác nhận commit trước khi target nhận/apply. Khi source mất đột ngột:

- Target có thể thiếu các transaction gần nhất.
- Replication lag có thể được đo theo time, bytes hoặc log position.
- Mất dữ liệu thực tế phụ thuộc write rate và trạng thái network/replica.
- Một con số lag ở dashboard có thể stale hoặc không đại diện transaction đã commit cuối cùng.

Không tuyên bố RPO đạt chỉ từ một metric lag. So log position/commit metadata và semantics của engine.

### 11.3. Synchronous replication và quorum

Synchronous replication có thể giảm nguy cơ mất commit nhưng phụ thuộc topology, quorum, acknowledgment semantics và failure handling. Một số cấu hình yêu cầu replica xác nhận durable write; cấu hình khác chỉ xác nhận nhận log hoặc có quorum theo protocol riêng. Đọc guarantee của database thực tế, không suy từ chữ “sync”.

### 11.4. Promotion, fencing và endpoint

Sau khi promote:

- Xác minh target là writer duy nhất.
- Source cũ không thể ghi hoặc được giữ cô lập.
- Endpoint/service discovery trỏ tới writer mới.
- Connection pool/client DNS cache được xử lý theo runbook.
- Schema/DDL/migration state không diverge.
- Replication về phía cũ được quản lý; không tự động reverse replication trước khi kiểm tra.
- Transaction smoke test có idempotency và đối chiếu commit.

### 11.5. Không có recovery point đáng tin

Nếu replica lỗi hoặc recovery point không rõ:

- Không giả vờ đạt RPO.
- Gọi Data authority/Business authority.
- Đánh giá restore từ backup/log và thời gian cần thiết.
- Cân nhắc read-only/degraded mode.
- Thông báo rõ khả năng mất dữ liệu và phạm vi chưa xác minh.
- Ghi decision log và approval trước khi mở write ở target.

## 12. Queue, event và background worker trong failover

### 12.1. Ownership và duplicate processing

Queue/event systems có thể giao message ít nhất một lần. Khi source và target cùng chạy consumer, một message có thể được xử lý hai lần. Cần:

- Fence consumer group hoặc xác nhận source consumer dừng.
- Xác định offset/sequence/partition owner.
- Bảo đảm idempotency key và dedupe store có sẵn tại target.
- Kiểm tra visibility timeout, retry policy và dead-letter.
- Không reset offset chỉ để “làm queue xanh”.
- Giữ ordering theo key/partition nếu business yêu cầu.

### 12.2. Background jobs và singleton tasks

Các tác vụ như billing, settlement, report generation, email, scheduler, leader worker hoặc cleanup cần ownership rõ. Chuyển app traffic mà để scheduler cũ chạy có thể tạo side effects kép.

### 12.3. Replay và reconciliation

Trước khi replay backlog:

- Xác định transaction đã commit nhưng message chưa ACK.
- Dùng idempotency và deduplication.
- Kiểm tra consumer lag, oldest age và DLQ.
- Thử với cohort nhỏ.
- Data owner xác minh số lượng và business invariant.
- Theo dõi downstream rate limit/capacity.

## 13. Capacity và overload tại region đích

Region dự phòng có thể chạy ở capacity thấp. Khi nhận 100% traffic:

- CPU/memory, connection pool và DB IOPS có thể quá tải.
- Egress, NAT ports, bandwidth, load balancer quota và IP capacity có thể cạn.
- Autoscaler có thể không scale vì quota, image pull hoặc control API.
- Shared dependencies như KMS, identity hoặc third-party API có rate limit.
- Cache cold-start tạo spike tới database/origin.
- Retry storm làm tăng tải gấp nhiều lần traffic ban đầu.

### 13.1. Capacity gate

| Thành phần | Kiểm tra |
| --- | --- |
| Compute | N+1/N-1, node count, CPU/memory, quota, autoscaling |
| Database | Connections, IOPS, storage, CPU, replica apply, lock/transaction |
| Network | Bandwidth, NAT/conntrack, egress, firewall and LB limits |
| Queue | Partition count, consumer capacity, retention and backlog |
| Cache | Warm-up, hit rate, eviction, origin load |
| Third-party | Rate limits, IP allowlist, callback endpoints |
| Observability | Ingest capacity, alert routing, log volume |
| Cost guardrail | Burst capacity and DR cost authority |

### 13.2. Load shedding và degraded mode

Nếu target không đủ capacity, Service owner có thể:

- Ưu tiên critical user journeys.
- Tắt non-critical background work.
- Giới hạn expensive reports/search/export.
- Bật queue/backpressure với durability rõ.
- Giới hạn request rate hoặc concurrency.
- Dùng read-only mode khi write safety chưa được bảo đảm.
- Tạm hoãn các job không thiết yếu.

Mọi degraded mode cần thông báo rõ và có owner khôi phục chức năng sau incident.

## 14. Security, identity, secrets và keys

Regional failover có thể thay đổi source IP, workload identity, network path và key locality. Xác minh:

- Operator access và break-glass có hoạt động mà không phụ thuộc source region.
- IAM roles/policies và workload identity được cấu hình ở target.
- KMS key có thể dùng tại region đích và policy cho phép đúng principal.
- Secret manager/replication có đủ secret version và audit.
- TLS certificate, trust bundle, mTLS identities và DNS names phù hợp.
- Third-party allowlists/callback URLs đã cập nhật.
- Security monitoring và audit logs có thể truy cập.
- Không mở rộng quyền hoặc tắt security control chỉ để làm traffic chuyển được.

Nếu key hoặc identity bị compromise, failover không được mang credential bị nghi ngờ sang region mới mà chưa có Security authority đánh giá.

## 15. Khi control plane của region nguồn cũng bị lỗi

Một regional incident có thể làm management API không truy cập được dù workload còn chạy. Cần phân biệt:

- Data plane còn phục vụ nhưng không thể scale/repair.
- Control plane lỗi khiến không thể thay đổi LB/DNS/database settings.
- Regional service status không đại diện tenant-specific resource.
- Cloud global control plane có thể dùng được dù regional endpoint lỗi, hoặc ngược lại.
- API timeout có thể xảy ra sau khi operation đã thành công.

### 15.1. Quy tắc xử lý

- Dùng provider operation IDs và audit/status trước khi retry.
- Không tạo resource trùng do client timeout.
- Kiểm tra target region có control path và quota độc lập không.
- Chuẩn bị break-glass đã được phê duyệt.
- Không thực hiện thao tác thủ công ngoài runbook chỉ vì console không truy cập được.
- Duy trì incident bridge, runbook và status channel ngoài failure domain.

## 16. Vai trò và giao tiếp giữa Infrastructure và Data

### 16.1. Hai nhóm có đầu ra khác nhau

**Infrastructure** chịu trách nhiệm chứng minh target region có thể chạy dịch vụ:

- Network, compute, platform, storage plumbing, IAM integration, keys/secrets access.
- Traffic steering, DNS/LB, certificate và capacity.
- Monitoring/paging và external connectivity.

**Data** chịu trách nhiệm chứng minh target region có thể phục vụ dữ liệu đúng:

- Recovery point, replication lag, consistency và data integrity.
- Writer ownership, fencing, quorum và promotion.
- Queue offsets, duplicate/replay và schema compatibility.
- Backup/restore, reconciliation và data validation.

Hai nhóm cần trao đổi qua một contract rõ: Infrastructure không mở write path trước khi Data xác nhận writer; Data không promote nếu Infrastructure chưa xác minh target có network/identity/storage đủ điều kiện.

### 16.2. Read-back giữa workstreams

Mỗi checkpoint, owner báo:

- Trạng thái: READY / NOT READY / UNKNOWN / BLOCKED.
- Bằng chứng và thời điểm đo.
- Phạm vi: region, AZ, service, tenant, shard.
- Rủi ro và điều kiện còn thiếu.
- Người có quyền chấp thuận.
- Thời gian cập nhật tiếp theo.

Không dùng “xong rồi” nếu chưa có evidence và owner xác nhận.

### 16.3. Decision gate mẫu

| Gate | Infrastructure | Data | IC/Authority |
| --- | --- | --- | --- |
| G1: target reachable | Network/compute/identity path | Replica reachable | IC ghi nhận |
| G2: data safe to promote | Target storage/network ready | Recovery point, fencing, quorum | Data authority approve |
| G3: application ready | LB/ingress/cert/capacity | Writer endpoint, schema, queue | Service owner approve |
| G4: traffic canary | Traffic policy/monitoring | Transaction correctness | IC/change authority approve |
| G5: expand traffic | Capacity and dependency headroom | Lag/backlog/consistency stable | IC tiếp tục hoặc dừng |
| G6: recovery declared | Platform/observability healthy | Data validated | Authority/IC theo policy |

## 17. Runbook thực hiện failover theo checkpoint

### 17.1. Trước failover

1. Mở incident, ACK responder và xác lập IC.
2. Xác định user impact, failure domain và provider status.
3. Ghi RTO/RPO theo từng capability.
4. Gọi Infrastructure, Data, Application, Security và Communications.
5. Kiểm tra source region có còn nhận write/traffic không.
6. Kiểm tra target region, shared dependencies và capacity.
7. Thu thập replication lag/recovery point và xác định Data authority.
8. Chuẩn bị decision packet, approval và change record.
9. Chuẩn bị customer update và degraded mode.
10. Xác định stop conditions và đường rollback/forward recovery.

### 17.2. Khi thực hiện

1. Authority tuyên bố failover theo policy.
2. Source write được freeze/fence theo cơ chế đã kiểm chứng.
3. Data owner xác minh recovery point và chấp thuận promotion.
4. DBA/operator promote target theo runbook của engine.
5. Infrastructure xác minh network, identity, keys, secrets, compute, ingress và LB.
6. Application owner xác minh config/schema/dependency.
7. Queue/scheduler/worker ownership được chuyển có kiểm soát.
8. Internal synthetic và business smoke tests được chạy.
9. Chuyển traffic canary, quan sát guardrails.
10. Mở rộng theo giai đoạn và ghi mốc quyết định.

### 17.3. Sau failover

1. Xác minh public và internal user journeys.
2. Kiểm tra writer duy nhất, replication, commit và data invariants.
3. Kiểm tra queue backlog, retry, DLQ và duplicate.
4. Kiểm tra capacity, latency, error rate và dependency.
5. Kiểm tra monitoring, paging, logs/traces và support ownership.
6. Gửi status update về phạm vi đã phục hồi và RPO thực tế.
7. Ghi các chức năng degraded và owner.
8. Bảo vệ source region khỏi tự động quay lại nhận write.
9. Lập kế hoạch vận hành tạm thời và failback riêng.
10. Handover qua ca với read-back/ACK.

## 18. Failback: quay lại region nguồn

Failback là một incident/change riêng có mức rủi ro tương đương hoặc cao hơn failover. Không tự động quay lại ngay khi provider báo region nguồn healthy.

### 18.1. Điều kiện trước failback

- Root cause tại source region đã được khắc phục hoặc có biện pháp containment.
- Source infrastructure, network, identity, keys, secrets và capacity đã được xác minh.
- Data replication từ target về source đã hoàn tất hoặc đạt điểm được Data authority chấp nhận.
- Schema/version tương thích.
- Queue offsets và background worker ownership có kế hoạch.
- Source không còn writer cũ hoặc trạng thái stale.
- Có maintenance/change window và authority.
- Có rollback/forward recovery nếu failback gặp lỗi.

### 18.2. Trình tự failback

1. Duy trì target làm writer/source of truth.
2. Khôi phục source region ở trạng thái không nhận write.
3. Thiết lập replication từ target về source theo engine-supported procedure.
4. Xác minh lag, consistency và recovery point.
5. Fence writer ở target theo protocol trước khi promote source.
6. Data authority xác nhận source có thể nhận write.
7. Cập nhật endpoint/traffic từng bước.
8. Chạy canary, transaction, queue và capacity validation.
9. Mở rộng traffic, theo dõi cả hai region.
10. Chỉ decommission/cleanup tài nguyên tạm khi có owner và approval.

### 18.3. Khi nào nên chưa failback?

- Source region vẫn chập chờn.
- Data divergence chưa giải quyết.
- Replication reverse chưa ổn định.
- Target đang có traffic/capacity tốt và business không yêu cầu chuyển gấp.
- Rủi ro chuyển lại cao hơn lợi ích.
- Chưa có đủ người/authority để điều phối.

Có thể vận hành tạm tại target region lâu hơn dự kiến nếu security, cost, compliance và capacity được authority chấp thuận. Ghi rõ đây là trạng thái DR operating mode, có owner và ngày review.

## 19. Rollback, stop conditions và forward recovery

### 19.1. Stop conditions

Dừng mở rộng traffic nếu:

- Writer ownership không rõ hoặc source có thể tiếp tục ghi.
- Recovery point vượt RPO và chưa được authority chấp nhận.
- Transaction/data correctness fail.
- mTLS/identity/authorization lỗi.
- Target capacity hoặc dependency headroom không đủ.
- Error rate/latency tăng vượt guardrail.
- Queue duplicate/replay tạo side effect.
- Observability không đủ để đánh giá trạng thái.
- Provider/control operation có trạng thái không xác định.

### 19.2. Rollback có thể không đơn giản

Sau khi target đã nhận write, chuyển traffic về source không phải rollback đơn thuần. Source có thể stale. Việc quay lại có thể cần reverse replication, fencing và promotion mới. Nếu không thể quay lại an toàn, chọn **forward recovery** tại target: sửa lỗi trên region đang làm source of truth.

### 19.3. Change record

Mỗi change phải ghi:

- Giả thuyết, evidence và mục tiêu.
- Scope, service, region, tenant và blast radius.
- Approver, một operator và observer.
- Baseline, canary và stop condition.
- Rollback/forward recovery.
- Kết quả sau change và mốc cập nhật.

## 20. Xác minh recovery end-to-end

### 20.1. Không dừng ở health check

Health check có thể chỉ kiểm tra process/port. Recovery cần kiểm tra:

| Lớp | Bằng chứng |
| --- | --- |
| DNS/traffic | Resolver answers, routing, client cohort và traffic distribution |
| TLS/security | Certificate, SNI, trust, mTLS, IAM, token |
| Application | Login, checkout, API, business transaction |
| Database | Writer, commit, consistency, replication và integrity |
| Queue | Consumer ownership, offsets, backlog, DLQ, duplicate |
| Storage | Read/write, checksum, encryption key, object/version |
| Capacity | CPU/memory, DB connections, IOPS, egress, quotas |
| Observability | Metrics/logs/traces, synthetic, paging, alert ACK |
| Operations | Runbook, access, provider ticket, support owner |
| Business | Critical journey, customer cohort, reconciliation |

### 20.2. Mốc trạng thái

- **Prepared:** target được chuẩn bị, chưa nhận production traffic.
- **Failover in progress:** chuyển ownership/traffic đang diễn ra.
- **Mitigated:** impact đã giảm theo tiêu chí, có thể còn degraded capability hoặc RPO work.
- **Recovered:** critical user journeys, data integrity và operational controls đạt policy.
- **Fully restored:** redundancy, replication, monitoring, capacity và intended architecture đã khôi phục; failback có thể là change riêng.
- **DR operating mode:** target tiếp tục chạy thay source trong thời gian kéo dài, có authority, owner và review date.

Không tuyên bố “fully restored” chỉ vì traffic đã chạy ở target.

## 21. Observability và bằng chứng độc lập trong regional incident

Khi region nguồn lỗi, monitoring đặt trong region đó có thể mất cùng hệ thống. Cần:

- Synthetic từ nhiều region/provider/network.
- Client-side telemetry theo cohort.
- Cloud provider regional/global status.
- LB/global traffic metrics.
- Database replication telemetry ở target.
- Independent DNS probes và authoritative/recursive measurements.
- Node/host telemetry được forward ra failure domain khác.
- Paging/bridge ngoài region nguồn.
- Logs/audit có timestamp UTC và nguồn thời gian đáng tin.

Nếu không có telemetry, ghi `unknown/unobservable`, không ghi healthy. So timestamp và clock skew trước khi kết hợp logs từ nhiều region.

## 22. Case study A: Region nguồn mất data plane, target warm standby

**Bối cảnh giả định:** Một API và transactional database phục vụ từ Region A. Sự cố network/storage khiến phần lớn request ở A thất bại. Region B có warm standby và asynchronous replica. Đây là ví dụ đào tạo, không mô tả một hệ thống thật.

### 22.1. Timeline

| Thời điểm ICT | Bằng chứng | Quyết định/diễn giải |
| --- | --- | --- |
| **09:00** | External synthetic ở A tăng timeout; B health tốt | Xác nhận user impact và target ban đầu |
| **09:04** | LB ở A mất nhiều healthy targets | Data-plane impact rộng |
| **09:08** | Provider báo regional network degradation, ETA chưa rõ | IC mở Infrastructure/Data workstreams |
| **09:12** | DB replica B có lag 70 giây; policy RPO 5 phút | Chưa promotion; Data xác minh position và commit |
| **09:18** | Source A còn một số writer connection | Cần fence, tránh hai writer |
| **09:24** | DR authority phê duyệt failover có điều kiện; Data authority chấp nhận recovery point và ghi nhận exposure | Quyết định có record |
| **09:30** | Source writer fenced; Data xác minh target replica | Promotion được phép |
| **09:36** | Target B promote thành writer duy nhất | Data path nội bộ được thử |
| **09:42** | Ingress/cert/egress/identity ở B đạt smoke test | Infrastructure READY |
| **09:48** | 1% canary traffic chuyển B | Theo dõi SLI và transaction |
| **10:00** | Error rate/latency ổn, queue lag tăng nhẹ nhưng trong guardrail | Mở rộng theo batch |
| **10:15** | Critical journey đạt; Data reconciliation tiếp tục | Mitigated/recovered theo policy, chưa fully restored |

### 22.2. Điều phối

- IC điều phối, DR authority phê duyệt, Data authority chấp nhận recovery point.
- Infrastructure chỉ chuyển traffic sau khi Data xác nhận writer/fencing.
- Application kiểm tra schema/config/dependency.
- Communications thông báo rõ dữ liệu có nguy cơ mất trong replication lag và trạng thái thực tế.
- Scribe ghi từng mốc và operator.

### 22.3. Bài học

- Target health không chứng minh dữ liệu mới nhất đã replicate.
- Source region còn một writer connection là lý do phải fencing.
- Traffic shift sau promotion, không chạy song song với writer ambiguity.
- RPO exposure phải được nói rõ và được authority chấp nhận.
- Queue và data reconciliation có thể còn việc sau khi user journey phục hồi.

## 23. Case study B: Control plane region nguồn lỗi nhưng data plane còn phục vụ

**Bối cảnh giả định:** Management API của Region A không truy cập được. Workload, database và LB hiện hữu vẫn phục vụ; HPA và khả năng repair/scale bị hạn chế. Region B có thể chạy nhưng chưa cần nhận traffic.

### 23.1. Cách đánh giá

- Synthetic/client SLI ở A còn tốt.
- LB/backend metrics và database transactions còn tốt.
- Control API, autoscaler và provisioning lỗi.
- Capacity headroom ở A đang giảm.
- Region B target readiness và data replication được xác minh độc lập.
- Provider chưa có ETA chắc chắn.

### 23.2. Quyết định

Không failover chỉ vì control plane lỗi. IC và authority đánh giá recovery risk, headroom và khả năng một lỗi thứ hai làm sập data plane. Chuẩn bị B, nhưng giữ traffic tại A cho đến khi trigger/policy được đáp ứng hoặc authority quyết định khác. Nếu failover, vẫn phải kiểm tra writer/fencing và recovery point.

### 23.3. Bài học

Một regional control-plane incident có thể cần incident management và DR readiness mà chưa cần traffic failover. Chuyển region khi data plane vẫn ổn có thể thêm rủi ro DNS, replication và capacity không cần thiết.

## 24. Case study C: Failover thành công về traffic nhưng dữ liệu không an toàn

**Bối cảnh giả định:** Traffic được chuyển sang Region B khi A không phản hồi. Source A thực tế vẫn có một số application worker ghi vào database. B được promote nhưng không có fencing xác thực. Sau đó network partition hồi phục, hai phía đều nhận write.

### 24.1. Tín hiệu

- Cùng business key có hai phiên bản cập nhật.
- Audit log cho thấy hai writer/epoch trong cùng khoảng thời gian.
- Replication channel báo conflict hoặc divergence.
- Queue consumer chạy ở cả A và B.
- Customer thấy kết quả không nhất quán.

### 24.2. Ứng phó

1. IC gọi Data/Security authority ngay và dừng mở rộng traffic.
2. Data owner xác định writer, epoch, thời điểm divergence và phạm vi dữ liệu.
3. Fence một phía theo protocol đã xác minh; không tự chọn bản ghi mới hơn chỉ theo timestamp.
4. Giữ evidence, backup/snapshot và transaction logs.
5. Xác định source of truth theo business invariant và commit semantics.
6. Lập reconciliation plan có kiểm thử và approval.
7. Kiểm tra queue/consumer duplicate và idempotency.
8. Chỉ mở write khi có một writer hợp lệ và data authority chấp thuận.
9. Thông báo chính xác phạm vi dữ liệu có thể sai/mất.
10. Postmortem tập trung vào fencing/decision gate và kiểm thử.

### 24.3. Bài học

Traffic availability không thể thay thế data integrity. Fencing phải được xác minh trước promotion; không coi network partition là bằng chứng writer cũ đã dừng.

## 25. Truyền thông và cập nhật stakeholders

### 25.1. Nội dung cập nhật cần có

- Incident ID, thời điểm và timezone.
- Dịch vụ, region, user journey và cohort bị ảnh hưởng.
- Điều đã xác minh, điều chưa biết và độ tin cậy.
- RTO/RPO mục tiêu và recovery point nếu Data authority đã chấp nhận công bố.
- Quyết định failover/failback và authority.
- Tình trạng traffic, data, capacity và degraded features.
- Hành động đang thực hiện, owner và thời điểm cập nhật tiếp theo.

### 25.2. Mẫu cập nhật trước khi failover

> **[INC-EXAMPLE-830 | Regional service disruption | 09:20 ICT]** Một phần giao dịch tại Region A đang thất bại do sự cố network/storage. Region B hiện có hạ tầng dự phòng và đang được kiểm tra cùng nhóm Infrastructure và Data. Database replica tại B có độ trễ cần xác minh; chưa chuyển quyền ghi hoặc traffic production. Incident Commander đang phối hợp DR authority và Data authority để quyết định theo RTO/RPO và tính toàn vẹn dữ liệu. Cập nhật tiếp theo sẽ được gửi theo mốc đã công bố.

### 25.3. Mẫu cập nhật sau failover

> **[INC-EXAMPLE-830 | Regional failover | 10:05 ICT]** Dịch vụ đã chuyển một phần traffic sang Region B sau khi Data team xác nhận writer duy nhất và recovery point được authority chấp thuận. Các giao dịch kiểm thử quan trọng đang thành công; đội tiếp tục theo dõi latency, queue backlog, capacity và đối chiếu dữ liệu. Một số chức năng nền vẫn ở chế độ hạn chế. Chúng tôi chưa tuyên bố fully restored và sẽ cập nhật sau vòng xác minh tiếp theo.

Không đưa số liệu RPO, dữ liệu mất hoặc thời gian phục hồi dự kiến ra ngoài khi chưa được owner/authority xác nhận.

## 26. Handover và quản lý ca trực

Regional failover có thể kéo dài qua nhiều ca. Handover phải bao gồm:

- IC hiện tại, backup, next IC và ACK.
- Region source/target, traffic split và writer owner.
- Recovery point, RPO exposure, replication lag và fencing status.
- Queue ownership, consumer offsets và background jobs.
- Capacity, dependency limits, third-party allowlists.
- Open changes, operation IDs, stop conditions và rollback/forward plan.
- Provider tickets, authority decisions và next update time.
- Monitoring coverage, alerts mới và escalation path.
- Customer communications và điều chưa được công bố.
- Việc còn mở, owner, deadline và read-back.

Người nhận ca phải đọc lại các rủi ro critical, đặc biệt writer ownership, source fencing và recovery point.

## 27. Runbook mẫu: regional failover

~~~markdown
# Regional failover runbook — <service>

## 1. Incident context
- Incident ID / severity / start time (UTC):
- Source region / target region:
- User journeys / tenants / regions affected:
- IC / backup / technical lead / scribe:
- DR authority / Data authority / Security approver:
- RTO / RPO by capability:
- Provider status / support ticket:

## 2. Source region
- Data plane status:
- Control plane status:
- Current writer/leader and source fencing:
- Can source still accept writes?
- Recovery estimate and confidence:
- Observability limitations:

## 3. Target infrastructure
- Network / route / firewall / egress:
- Compute / cluster / quota / capacity:
- LB / ingress / DNS / traffic manager:
- IAM / KMS / secrets / certificates:
- Images / config / schema / external allowlists:
- Monitoring / paging / synthetic:

## 4. Target data
- Database engine / replica / replication mode:
- Last received/applied position:
- Replication lag and last acknowledged commit:
- Recovery point and estimated RPO exposure:
- Quorum / writer lease / fencing evidence:
- Queue offsets / consumer ownership / DLQ:
- Object replication / checksum / backup:
- Data authority approval:

## 5. Decision
- Failover approved? By whom and when:
- Scope (service, tenant, shard, capability):
- Decision ID / change ID:
- Operator and observer:
- Stop conditions:
- Customer update and next checkpoint:

## 6. Execution
- Source writes fenced:
- Target promoted / single writer verified:
- Infrastructure READY:
- Application and dependency smoke tests:
- Internal synthetic:
- Canary traffic stage and result:
- Expansion approval:
- Queue/scheduler ownership transferred:

## 7. Recovery and handover
- Business transactions and data integrity:
- Traffic distribution / latency / errors:
- Capacity / backlog / dependency:
- Mitigated / recovered / fully restored / DR operating mode:
- Remaining data reconciliation:
- Failback owner and prerequisites:
- Open risks / owner / due date:
- Next IC read-back and ACK:

## 8. Postmortem
- Timeline, evidence and decision log:
- RTO/RPO achieved:
- Fencing/replication/traffic lessons:
- Runbook/drill improvements:
- Action owner, due date and retest:
~~~

## 28. Pseudo-policy cho failover

~~~yaml
# PSEUDO-POLICY — minh họa học tập, không phải cấu hình triển khai.
service_id: payments-api-production

disaster_recovery:
  source_region: region-a
  target_region: region-b
  activation:
    require_incident_commander: true
    require_dr_authority: true
    require_data_authority_for_writer_change: true
    evaluate_user_impact_and_recovery_estimate: true
  objectives:
    rto_by_capability_required: true
    rpo_by_data_class_required: true
    actual_recovery_point_must_be_recorded: true

infrastructure_gate:
  network_and_egress_verified: true
  compute_quota_and_headroom_verified: true
  iam_kms_secrets_and_certificates_verified: true
  ingress_lb_dns_and_external_allowlists_verified: true
  observability_and_paging_verified: true

data_gate:
  replication_state_and_lag_verified: true
  recovery_point_accepted_by_data_authority: true
  old_writer_fenced_before_promotion: true
  single_writer_or_valid_multiwriter_protocol_verified: true
  queue_offsets_and_consumer_ownership_verified: true
  backup_and_reconciliation_plan_available: true

traffic:
  internal_smoke_test_required: true
  canary_before_expansion: true
  stop_on_data_integrity_or_writer_ambiguity: true
  verify_business_transactions: true

failback:
  separate_approval_required: true
  source_health_and_data_sync_required: true
  target_writer_fenced_before_source_promotion: true
  staged_traffic_shift_required: true

communications:
  report_confirmed_impact_and_unknowns: true
  disclose_rpo_exposure_only_after_authority_approval: true
  maintain_update_cadence_and_handover: true
~~~

## 29. Ma trận diễn tập regional failover

Thực hiện bằng tabletop, staging, isolated sandbox hoặc production change window được phê duyệt. Không cố ý làm mất region production, tắt replication hoặc tạo split-brain thật để thử. Mỗi scenario phải có scope, blast radius, stop condition, rollback/forward-recovery, người điều phối và bằng chứng.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **RF01** | Mất một AZ, region vẫn phục vụ | Không kích hoạt regional failover quá sớm; đánh giá N+1 |
| **RF02** | Regional data plane outage | IC xác định impact và mở đúng workstreams |
| **RF03** | Regional control plane outage, workload còn phục vụ | Đánh giá recovery risk và giữ data path an toàn |
| **RF04** | Provider ETA vượt RTO | Decision packet và DR authority được kích hoạt |
| **RF05** | Region target thiếu quota compute | Phát hiện trước traffic shift, có capacity plan |
| **RF06** | Target network route/egress chưa đủ | Chặn readiness gate trước khi mở traffic |
| **RF07** | IAM/KMS là shared dependency | Xác minh target độc lập và key access |
| **RF08** | DNS control API lỗi nhưng serving còn tốt | Dùng đường traffic steering dự phòng đã duyệt |
| **RF09** | DNS TTL/cache khiến client chuyển chậm | Đo resolver/client cohorts và existing connections |
| **RF10** | Global LB health check quá nông | Dùng business synthetic trước khi chuyển |
| **RF11** | Target database replica lag vượt RPO | Data authority không promote khi chưa chấp nhận |
| **RF12** | Async replica có commit chưa replicate | Ghi RPO exposure và quyết định rõ |
| **RF13** | Sync replication mất quorum | Không ép promote hoặc thay quorum thiếu hiểu biết |
| **RF14** | Source region vẫn có writer sau network partition | Fencing được xác minh trước target promotion |
| **RF15** | Hai region cùng nhận write | Dừng mở traffic, bảo vệ evidence và xử lý split-brain |
| **RF16** | Source region phục hồi khi target đã nhận write | Không tự động failback; giữ target làm source of truth |
| **RF17** | Queue consumers chạy ở cả hai region | Fencing/offset ownership và idempotency được kiểm tra |
| **RF18** | Retry storm sau failover | Backpressure, dedupe và downstream protection |
| **RF19** | Background scheduler chạy kép | Singleton ownership được chuyển có kiểm soát |
| **RF20** | Object replication lag và delete markers | Data owner đánh giá version/checksum và recovery |
| **RF21** | Search index stale nhưng database đúng | Rebuild/reindex theo source of truth |
| **RF22** | Target certificate/SNI không khớp hostname | TLS/mTLS được xác minh trước public traffic |
| **RF23** | Third-party allowlist chỉ cho source IP cũ | Egress/callback dependencies được kiểm tra |
| **RF24** | Container image registry ở source region mất | Target có artifact/digest và supply chain path |
| **RF25** | Secret manager không truy cập được từ target | Workload identity/secret fallback được kiểm tra |
| **RF26** | Monitoring/paging nằm trong source region | Independent telemetry và bridge hoạt động |
| **RF27** | Clock skew giữa hai region | Token/certificate/log timeline được xác minh |
| **RF28** | Region target warm standby quá tải ở 100% traffic | Load shedding/capacity plan đạt |
| **RF29** | Database promotion thành công nhưng app schema không tương thích | Application/Data gate ngăn mở traffic |
| **RF30** | Backup restore khi replica không dùng được | Restore point, checksum, key và RPO được chứng minh |
| **RF31** | Control API timeout sau operation thành công | Operation ID/resource state được kiểm tra trước retry |
| **RF32** | Operator mất quyền khi source region down | Break-glass access có approval và audit |
| **RF33** | Security compromise cùng lúc với regional outage | Security authority và credential rotation được phối hợp |
| **RF34** | Failback khi source vừa phục hồi nhưng chưa ổn định | Giữ target, không chuyển lại quá sớm |
| **RF35** | Reverse replication có lag/divergence | Data authority xác nhận recovery point trước failback |
| **RF36** | Traffic shift làm tăng latency/5xx | Canary stop condition và forward recovery được thực hiện |
| **RF37** | Client giữ connection tới source sau DNS change | Existing connection behavior được đo và xử lý |
| **RF38** | Nhiều business capability phụ thuộc cùng database | Dependency graph và thứ tự phục hồi rõ |
| **RF39** | Incident kéo dài qua nhiều ca | Handover writer, RPO, traffic split, risks và ACK |
| **RF40** | Một Sev1 khác xảy ra trong lúc failover | Backup/responder nhận alert và IC giữ coverage |
| **RF41** | Data reconciliation phát hiện duplicate/lost event | Owner, evidence và replay/idempotency plan rõ |
| **RF42** | Region target có capacity nhưng downstream rate limit thấp | Third-party/dependency capacity gate đạt |
| **RF43** | RTO đạt nhưng RPO không đạt | Status không che giấu data exposure, authority chấp nhận |
| **RF44** | Traffic đã chuyển nhưng alert route vẫn về source | Paging/observability ownership chuyển đúng |
| **RF45** | Postmortem và retest regional failover | Action có owner, deadline và evidence drill |

### 29.1. Bằng chứng phải lưu

- Scenario ID, service, region, environment và approval.
- Timeline UTC, incident roles, ACK và authority decisions.
- Source/target infrastructure readiness và failure domain.
- RTO/RPO mục tiêu, actual recovery point, replication lag và RPO exposure.
- Fencing evidence, writer epoch/lease/quorum và promotion result.
- DNS/LB/route, traffic percentage, canary metrics và stop condition.
- Transaction correctness, queue offsets, duplicates, backlog và reconciliation.
- Capacity, external dependencies, IAM/KMS/secrets và observability.
- PASS/FAIL/BLOCKED, open risks, owner, due date và retest.

## 30. Chỉ số đánh giá năng lực DR

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **RTO achieved by capability** | Đo thời gian phục hồi theo business journey | Cần định nghĩa start/end |
| **RPO achieved by data class** | Đo mức mất dữ liệu thực tế | Cần recovery point và commit semantics |
| **Failover decision time** | Đo thời gian có decision packet/authority | Không khuyến khích quyết định vội khi thiếu dữ liệu |
| **Target readiness coverage** | Đo dependency/capacity sẵn sàng | Checklist xanh cần evidence thực |
| **Replication lag at decision** | Đo exposure lúc promotion | Một metric có thể stale/không đại diện commit |
| **Writer fencing verification** | Đo khả năng ngăn split-brain | Phải test theo semantics thực |
| **Traffic shift convergence** | Đo thời gian client thực sự chuyển | DNS cache/connection giữ có thể khác |
| **Business transaction success** | Xác minh phục vụ thực | Cần cohort/region đại diện |
| **Queue recovery time** | Đo backlog/consumer trở lại | Không chỉ nhìn queue depth |
| **Target capacity headroom** | Đánh giá chịu tải sau failover | Phải load test theo peak |
| **Failback completion and safety** | Đo khả năng quay lại có kiểm soát | Failback không phải lúc nào cũng cần ngay |
| **Independent observability coverage** | Đo khả năng quan sát khi source region down | Nguồn có thể cùng failure domain |
| **Decision log completeness** | Kiểm tra authority/operator/evidence | Có record không đồng nghĩa decision đúng |
| **Drill retest closure** | Đảm bảo action đã được kiểm chứng | Ticket đóng chưa phải evidence |

### 30.1. Báo cáo riêng service và data recovery

Không gộp tất cả thành một availability number. Báo cáo ít nhất:

- **Service availability:** user journeys có hoạt động ở target không?
- **Data recovery:** recovery point, RPO exposure, integrity và reconciliation ra sao?
- **Operational readiness:** capacity, security, monitoring, support và failback còn gì?
- **DR state:** prepared, failover in progress, mitigated, recovered, fully restored hay DR operating mode?

## 31. Postmortem không đổ lỗi

### 31.1. Câu hỏi điều tra

1. Trigger failover có được phát hiện và phân cấp đúng không?
2. Provider ETA và recovery confidence có đủ để ra quyết định?
3. Region target có shared dependency nào cùng failure domain?
4. RTO/RPO được định nghĩa theo business capability và data class chưa?
5. Replication lag/recovery point có đáng tin và được Data authority chấp nhận?
6. Source writer đã được fence bằng cơ chế nào, evidence ra sao?
7. Queue consumer, scheduler và background jobs có ownership rõ?
8. Traffic shift có kiểm tra DNS cache, existing connection và third-party allowlist?
9. Target capacity có đủ peak load, cache warm-up và downstream limits?
10. Identity, KMS, secrets, certificate và observability có độc lập?
11. Có thao tác nào retry operation chưa rõ hoặc tạo split-brain risk?
12. Failback có bị thực hiện sớm hoặc thiếu reverse replication?
13. Customer communication có nêu đúng RPO exposure và degraded features?
14. Handover có giữ nguyên writer ownership, traffic split và open risks?
15. Action nào có owner, deadline và drill retest?

### 31.2. Action items mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Target quota không đủ | Capacity reservation và quota alert | RF05/28 |
| Replication lag không gắn với RPO | Dashboard recovery point theo data class | RF11/12 |
| Source writer chưa fence | Fencing mechanism và promotion gate | RF14/15 |
| DNS change nhưng client vẫn tới source | Multi-vantage synthetic và connection tracking | RF08/09/37 |
| Queue consumer chạy kép | Ownership/offset runbook và idempotency | RF17/19/41 |
| KMS/IAM phụ thuộc source region | Target independence test | RF07/32 |
| Monitoring cùng region | External synthetic và paging độc lập | RF26/44 |
| Failback làm mất dữ liệu mới | Reverse replication + writer transfer drill | RF16/34/35 |
| RTO đạt nhưng RPO vượt | Data authority decision record và communication template | RF43 |
| Chưa có owner cho DR operating mode | Review date, cost/security owner và exit criteria | RF39 |

Postmortem tập trung vào điều kiện hệ thống, dependency, decision gate và thông tin responder có tại thời điểm quyết định. Không quy lỗi cho cá nhân vì một dependency chưa có trong sơ đồ nếu tổ chức chưa cung cấp inventory hoặc công cụ để nhìn thấy nó.

## 32. Bài thực hành: điều phối failover giữa Infrastructure và Data

### 32.1. Tình huống

Một dịch vụ đặt hàng production chạy ở Region A với database primary, queue và Kubernetes cluster. Region B có warm standby và asynchronous database replica. Lúc **16:20 ICT**, sự cố regional network/storage xảy ra. Dữ liệu giả định:

- External synthetic ở A thất bại từ ba vantage points; B trả health check thành công.
- Provider xác nhận degradation trong A nhưng chưa đưa ETA phục hồi.
- Database primary A không truy cập được từ một số mạng; chưa chứng minh primary đã dừng nhận write hoàn toàn.
- Replica B có lag 95 giây; policy RPO của đơn hàng là 60 giây.
- Target B có đủ compute ở tải trung bình nhưng chưa kiểm tra peak capacity.
- DNS TTL là 300 giây; một số client giữ connection lâu.
- Queue consumer tại A chưa xác nhận đã dừng; B consumer đang standby.
- KMS/key access ở B hoạt động; third-party payment allowlist chưa xác minh IP egress B.
- Primary responder đã ACK; IC, Infrastructure lead, Data authority, App owner và Security SME tham gia.

### 32.2. Câu hỏi

1. Health check của B có đủ để tuyên bố region B sẵn sàng nhận production không?
2. Có thể promote replica B ngay khi lag 95 giây, trong khi RPO là 60 giây không?
3. Vì sao cần xác minh primary A còn nhận write hay không?
4. Ai có quyền chấp nhận RPO exposure nếu phải vượt 60 giây?
5. Infrastructure cần xác minh những gì trước traffic shift?
6. Data cần xác minh writer, recovery point, queue offsets và idempotency ra sao?
7. Có thể chuyển traffic trước khi dừng/fence queue consumer A không?
8. DNS TTL 300 giây và existing connections ảnh hưởng timeline như thế nào?
9. Third-party payment allowlist có thể gây lỗi gì sau chuyển region?
10. Nếu source A bất ngờ phục hồi sau khi B đã nhận write, có nên tự động quay lại không?
11. Nêu stop conditions trước khi mở rộng traffic.
12. Viết status update trước khi quyết định failover.
13. Sau khi user journey phục hồi, cần những bằng chứng nào để tuyên bố recovered?
14. Chọn ít nhất năm scenario RF phù hợp để retest.

### 32.3. Gợi ý trả lời

**1.** Không. Health check chỉ là một tín hiệu. Cần network/egress, identity, KMS, certificate, database writer, queue, app config, capacity, third-party allowlist và business synthetic.

**2.** Không tự động. Lag 95 giây vượt RPO 60 giây. Data authority phải xác minh recovery point, khả năng giảm lag hoặc backup/log restore, rồi DR/business authority chấp nhận rủi ro bằng quyết định có record trước promotion.

**3.** Vì network partition có thể khiến operator không truy cập được nhưng primary vẫn nhận write từ client/worker khác. Nếu B được promote khi A còn writer, split-brain có thể xảy ra.

**4.** Data authority xác nhận data risk; DR/business authority chấp nhận tác động nghiệp vụ theo policy. IC điều phối và ghi quyết định, không tự chấp nhận thay họ.

**5.** Network route/egress/firewall, LB/DNS, compute quota/peak capacity, Kubernetes/CNI/CSI, identity, secrets/KMS, certificates, image registry, monitoring/paging và third-party allowlist.

**6.** Kiểm tra replication position/lag, last acknowledged commit, writer lease/quorum, fencing A, promote B thành writer duy nhất, queue ownership/offset và idempotency trước replay.

**7.** Không nếu A consumer vẫn có thể xử lý message. Phải fence/stop ownership hoặc có protocol đảm bảo không duplicate side effects; kiểm tra consumer group và offsets.

**8.** Resolver cache có thể tiếp tục trỏ A tới hết TTL; connection hiện tại có thể giữ lâu hơn. Cần multi-vantage probes, drain/connection policy và theo dõi traffic distribution; TTL mới không xóa cache cũ.

**9.** Payment provider có thể từ chối egress IP mới hoặc callback về endpoint cũ, khiến checkout thất bại dù nội bộ B khỏe.

**10.** Không. B đã nhận write nên có thể là source of truth. Failback cần reverse replication, fencing, Data authority và change riêng.

**11.** Writer ambiguity, recovery point chưa được chấp nhận, target capacity thiếu, mTLS/identity fail, payment allowlist chưa hoạt động, queue consumer ownership không rõ, data integrity fail hoặc observability thiếu.

**12.** Ví dụ: “Đơn hàng tại Region A đang gặp lỗi kết nối diện rộng. Region B có warm standby và health check ban đầu thành công, nhưng database replica hiện có lag 95 giây so với mục tiêu RPO 60 giây; nhóm Data đang xác minh recovery point và khả năng fence writer nguồn. Infrastructure đang kiểm tra peak capacity, payment egress và traffic routing. Chưa chuyển quyền ghi hoặc production traffic; quyết định sẽ được đưa ra cùng DR/Data authority.”

**13.** Business transactions, data correctness/recovery point, writer duy nhất, queue/backlog/duplicate, latency/error, capacity, payment callbacks, monitoring/paging và degraded feature list.

**14.** Ví dụ RF11, RF14, RF17, RF23, RF28, RF34, RF37 và RF43.

### 32.4. Tiêu chí đạt

Người học đạt khi:

- Không đánh đồng health check với target readiness.
- Nhận biết RPO 60 giây bị vượt và yêu cầu authority chấp nhận trước promotion.
- Xác định writer cũ và fencing trước khi mở writer mới.
- Điều phối Infrastructure/Data bằng readiness gates và evidence.
- Tính đến queue, scheduler, third-party, DNS cache và capacity.
- Có canary, stop conditions, traffic validation và failback plan.
- Status update phân biệt điều đã xác minh, unknown và quyết định đang chờ.

## 33. Checklist trực vận hành regional failover

### Incident và quyết định

- [ ] Incident ID, severity, start time/timezone và primary/backup ACK được ghi.
- [ ] IC, Infrastructure lead, Data authority, Service owner, Security và Communications được phân vai.
- [ ] User impact, failure domain, provider status và observability limitations được xác minh.
- [ ] RTO/RPO theo capability/data class được ghi.
- [ ] Decision packet có evidence, authority, scope, operator và change ID.
- [ ] Stop conditions và rollback/forward-recovery được xác định.

### Infrastructure readiness

- [ ] Network, route, firewall, NAT, egress và private connectivity sẵn sàng.
- [ ] Compute quota, node pool, autoscaler và peak capacity đủ.
- [ ] Kubernetes/platform, CNI/CSI, ingress/gateway và storage path khỏe.
- [ ] Images, artifact, config, secrets, IAM/KMS và certificates có thể truy cập.
- [ ] DNS/global LB/traffic manager và client behavior được kiểm tra.
- [ ] Third-party allowlists, callbacks và rate limits được xác minh.
- [ ] Monitoring, synthetic, alerting, paging và incident bridge độc lập hoạt động.

### Data readiness

- [ ] Current writer/leader và trạng thái source region được xác định.
- [ ] Replication mode, lag, last applied/received position và recovery point được ghi.
- [ ] RPO exposure được Data authority chấp nhận nếu có.
- [ ] Source writer đã được fence trước target promotion.
- [ ] Target là writer duy nhất hoặc multi-writer protocol được xác minh.
- [ ] Backup, log, checksum, encryption key và restore access được kiểm tra.
- [ ] Queue offsets, consumer ownership, duplicate/replay và scheduler được kiểm soát.
- [ ] Schema, data invariant, idempotency và reconciliation plan sẵn sàng.

### Traffic shift và recovery

- [ ] Internal smoke/business synthetic thành công.
- [ ] Canary có guardrail và observer.
- [ ] Traffic được mở rộng theo giai đoạn, có stop condition.
- [ ] DNS cache/existing connections và traffic distribution được quan sát.
- [ ] Transaction, data integrity, queue backlog và duplicate được xác minh.
- [ ] Capacity, latency, errors và downstream dependencies ổn định.
- [ ] Mitigated/recovered/fully restored/DR operating mode được phân biệt.
- [ ] Failback là kế hoạch riêng, có reverse replication, fencing và approval.
- [ ] Handover có read-back/ACK, writer owner, traffic split, RPO exposure và open risks.
- [ ] Postmortem và drill retest có owner, deadline và evidence.

## Tổng kết

Regional failover là một quyết định vận hành và dữ liệu phối hợp, không chỉ là thay DNS hoặc bật cluster ở region khác. Infrastructure phải chứng minh region đích có network, compute, identity, keys, secrets, certificate, capacity và traffic path sẵn sàng. Data phải xác nhận replication, recovery point, RPO exposure, writer ownership, fencing, queue offsets và tính toàn vẹn. IC tổ chức các workstream, còn DR/Data/Security authority phê duyệt các quyết định thuộc quyền của họ.

Trình tự đáng tin cậy là **xác định user impact và failure domain → đánh giá RTO/RPO và recovery estimate → chuẩn bị target cùng shared dependencies → xác minh recovery point và fence writer cũ → promote dữ liệu có authority → xác minh application/infrastructure → chuyển traffic canary → kiểm tra business transaction, data, queue, capacity và observability → mở rộng có guardrail → vận hành tại target và lập failback riêng**. Chỉ tuyên bố recovered khi dịch vụ và dữ liệu đều đạt tiêu chí; không để áp lực khôi phục traffic làm mờ quyền sở hữu dữ liệu hoặc nguy cơ split-brain.
