# Phát hiện môi trường tạm quá hạn và tài nguyên không còn sử dụng

Một pull request đã được merge từ hai tuần trước nhưng preview environment vẫn chạy. Namespace của nó đã bị xóa, song database, load balancer, public IP và snapshot vẫn tồn tại. Ở một cluster khác, một staging service có CPU usage gần bằng không trong ba ngày vì đang chờ đợt kiểm thử theo lịch. Một database không có traffic ứng dụng nhưng vẫn được dùng cho báo cáo cuối tháng. Dashboard chi phí cho thấy có nhiều tài nguyên ít hoạt động, nhưng không thể kết luận tất cả đều nên xóa.

Đây là bài toán phát hiện **môi trường tạm quá hạn (expired temporary environments)** và **tài nguyên không còn sử dụng (unused resources)**. Phát hiện đúng giúp giảm chi phí, giải phóng capacity và giảm bề mặt tấn công. Phát hiện sai có thể làm gián đoạn dịch vụ, mất dữ liệu, phá hỏng kiểm thử hoặc xóa bằng chứng cần giữ.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các golden paths. Service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm developer cần phối hợp để biết resource nào còn mục đích, resource nào đã hết lease và ai có trách nhiệm xử lý.

Nguyên tắc cốt lõi:

> **Tín hiệu ít hoạt động chỉ tạo candidate để điều tra; metadata vòng đời, ownership, dependency, retention và policy mới quyết định hành động. Phát hiện, phê duyệt, thu hồi và xác minh phải là các bước có trạng thái và bằng chứng riêng.**

## 1. Vì sao cần phát hiện môi trường và tài nguyên không còn sử dụng?

Tài nguyên cloud và platform có thể tiếp tục tính phí sau khi mục đích ban đầu đã kết thúc:

- Preview environment còn chạy sau khi pull request đóng.
- Namespace bị xóa nhưng external database hoặc load balancer còn tồn tại.
- Persistent volume, snapshot, public IP hoặc DNS record không còn consumer.
- Database được cấp cho thử nghiệm đã hoàn tất nhưng vẫn provisioned.
- Queue/topic còn lại sau khi workload kết thúc.
- CI runner, cache hoặc artifact storage tích lũy theo thời gian.
- Reservation giữ GPU/capacity nhưng cửa sổ sử dụng đã qua.
- Log index hoặc backup tiếp tục giữ dữ liệu của environment đã decommission.

Các vấn đề này gây:

1. **Cost leakage:** chi phí phát sinh mà không tạo thêm giá trị.
2. **Capacity waste:** shared pool bị chiếm bởi resource không còn cần thiết.
3. **Security exposure:** endpoint, credential hoặc identity cũ vẫn tồn tại.
4. **Operational complexity:** inventory chứa nhiều resource không rõ owner.
5. **Noisy-neighbor risk:** workload tạm chiếm quota/capacity của service khác.
6. **Audit uncertainty:** không biết resource nào phải giữ và ai đã quyết định.

Mục tiêu không phải xóa mọi resource ít hoạt động. Mục tiêu là phát hiện đúng đối tượng, xác minh mục đích và đưa nó vào lifecycle phù hợp.

## 2. Phân biệt expired, idle, orphaned và unused

Các thuật ngữ này thường bị dùng thay thế nhau nhưng mô tả các tình huống khác nhau:

| Trạng thái | Ý nghĩa | Ví dụ | Hành động đầu tiên |
| --- | --- | --- | --- |
| **Expired environment** | Lease/TTL đã hết hạn theo lifecycle policy. | Preview hết hạn sau 72 giờ. | Đánh giá gia hạn hoặc decommission. |
| **Idle environment** | Environment vẫn hợp lệ nhưng hoạt động thấp hơn baseline trong một khoảng thời gian. | Dev sandbox không có traffic 5 ngày. | Xác minh lịch sử dụng và owner. |
| **Orphaned resource** | Không tìm được owner, parent environment hoặc binding đáng tin cậy. | Disk còn sau khi namespace bị xóa. | Reconcile inventory và provenance. |
| **Unattached resource** | Resource không còn attachment/consumer ở provider. | Public IP không gắn vào NIC/load balancer. | Kiểm tra ownership và dependency. |
| **Unused candidate** | Có nhiều tín hiệu cho thấy resource có thể không còn mục đích. | DB không có connections và không có scheduled jobs. | Tạo candidate để review. |
| **Retained resource** | Resource được giữ có chủ đích theo retention, incident hoặc business policy. | Snapshot phục vụ kiểm toán. | Giữ theo policy và gắn owner/expiry. |

**Expired không đồng nghĩa unused; idle không đồng nghĩa orphaned; orphaned không tự động có nghĩa được phép xóa.** Một environment hết TTL có thể đang phục vụ incident. Một resource không có owner mapping có thể là shared infrastructure quan trọng.

## 3. Environment, incarnation, resource và binding

Muốn phát hiện chính xác cần phân biệt các đối tượng:

| Đối tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Service | Thành phần nghiệp vụ và owner. | orders-api |
| Environment | Ngữ cảnh sử dụng. | orders-pr-217 |
| Incarnation | Một lần tạo cụ thể của environment. | run-04 |
| Resource | Tài nguyên provider quản lý. | db-628 |
| Binding | Quan hệ giữa environment/service và resource. | preview dùng topic riêng |
| Lease | Quyền sử dụng có thời hạn. | Hết hạn lúc 18:00 UTC |
| Consumer | Workload/job đang dùng resource. | orders-worker-preview |
| Owner | Team/cá nhân chịu trách nhiệm. | team-checkout |

Tên environment có thể được tái sử dụng. Một preview có thể được tạo lại nhiều lần với cùng PR ID nhưng incarnation khác nhau. Detection job phải gắn candidate với environment ID, incarnation ID, generation và provider resource ID để không nhầm tài nguyên cũ với tài nguyên mới.

### Ví dụ metadata vòng đời

~~~yaml
environment:
  environmentId: orders-pr-217
  incarnationId: run-04
  generation: 12
  serviceId: orders-api
  ownerTeamId: team-checkout
  environmentClass: preview
  createdAt: "2026-12-01T09:00:00Z"
  lastRenewedAt: "2026-12-02T09:00:00Z"
  expiresAt: "2026-12-04T09:00:00Z"
  lifecycleState: Active
  purposeRef: pull-request-217
~~~

Schema chỉ mang tính minh họa. Thời gian hết hạn phải được lưu theo timezone/format thống nhất; backend cần xác minh owner và generation từ registry.

## 4. Lease và TTL: cơ sở phát hiện môi trường tạm quá hạn

**Lease** là quyền sử dụng environment/resource trong một khoảng thời gian. **TTL (time to live)** xác định thời gian mặc định trước khi lease hết hạn.

Một temporary environment nên có:

- createdAt.
- expiresAt.
- defaultTTL và maximumLifetime.
- lastRenewedAt.
- ownerTeamId và serviceId.
- purpose/ticket/PR reference.
- renewal policy và approver.
- cleanup policy và retention class.

Ví dụ:

| Environment class | Default TTL minh họa | Gia hạn |
| --- | ---: | --- |
| Preview | 72 giờ | Tự gia hạn khi PR còn mở hoặc owner xác nhận. |
| Development sandbox | 7 ngày | Owner renew theo nhu cầu. |
| Integration test | 24 giờ | Workflow test có thể renew trong run. |
| Performance test | Theo booking window | Approval khi vượt cửa sổ. |
| Staging | Không dùng TTL ngắn mặc định | Theo release/lifecycle policy. |

Các giá trị phải được điều chỉnh theo workload và policy tổ chức. Production và staging dài hạn thường cần lifecycle riêng, không nên bị áp dụng TTL của preview.

## 5. Những nguồn dữ liệu phục vụ detection

Không có một nguồn nào đủ để kết luận resource không còn sử dụng.

| Nguồn | Dữ liệu | Dùng để trả lời |
| --- | --- | --- |
| Environment registry | Lease, owner, purpose, state, generation | Environment đã hết hạn chưa? |
| Service catalog | Service owner, criticality, contact | Ai chịu trách nhiệm? |
| Cloud inventory | Resource IDs, attachments, state, tags | Resource còn tồn tại và được gắn vào đâu? |
| Kubernetes API | Namespace, pods, PVCs, events, finalizers | Workload/objects còn không? |
| IaC/provisioning records | Resource provenance và bindings | Resource được tạo từ request nào? |
| Metrics/telemetry | CPU, memory, requests, connections, bytes | Hoạt động có thấp kéo dài không? |
| Logs/traces | Requests, jobs, errors, scheduled activity | Có workload hiếm hoặc theo lịch không? |
| Billing exports | Spend, usage, SKU, resource ID | Resource có còn phát sinh chi phí? |
| IAM/secret inventory | Principals, grants, last activity | Identity còn được sử dụng không? |
| Data catalog/retention | Classification, holds, expiry | Dữ liệu có phải giữ không? |
| Scheduler/CI systems | Bookings, pipelines, upcoming runs | Resource có lịch sử dụng tương lai không? |

Mỗi source cần freshness timestamp và độ tin cậy. Thiếu telemetry không có nghĩa usage bằng zero; provider inventory không có nghĩa owner đã được xác định.

## 6. Inventory và resource identity

Detection pipeline cần một inventory chuẩn hóa với:

- Provider, account/project, region/zone.
- Provider resource ID và resource type.
- Service/environment/incarnation/binding IDs.
- Owner, operator và cost center.
- CreatedAt, lastObservedAt, lastAttachedAt.
- ManagedBy/provisioning source.
- Resource lifecycle class.
- Data classification/retention reference.
- Current state và dependency references.

Tên resource và tag giúp tìm kiếm nhưng không nên là identity duy nhất. Provider IDs có scope account/region; cùng một chuỗi ID có thể không duy nhất giữa các provider hoặc tenants.

### Provenance

Provenance cho biết resource được tạo từ đâu:

- Self-service request ID.
- Template/profile version.
- IaC workspace/state reference.
- Controller/custom resource UID.
- Provider operation ID.
- Parent environment/incarnation.

Nếu một resource không có provenance, đánh dấu unknown/orphan candidate và điều tra. Không đoán owner bằng prefix tên.

## 7. Dấu hiệu environment đã hết hạn

Các tín hiệu mạnh:

- expiresAt đã qua.
- Lease không được renew trong policy window.
- Pull request/ticket/project reference đã đóng.
- Booking hoặc test run đã hoàn tất.
- Environment registry đã chuyển sang Expired.
- Owner đã yêu cầu kết thúc.

Các tín hiệu hỗ trợ:

- Không có ingress traffic.
- Không có active jobs hoặc sessions.
- Workload replicas bằng zero.
- Không có scheduled run trong tương lai.
- Resource usage thấp trong một cửa sổ đủ dài.

Thời điểm expiresAt là tín hiệu lifecycle có thẩm quyền nếu registry và policy còn hợp lệ. Traffic thấp chỉ hỗ trợ đánh giá; không nên thay thế lease.

## 8. Dấu hiệu resource có thể không còn sử dụng

Tùy resource type, tín hiệu có thể gồm:

- Không có attachment hoặc consumer references.
- Không có traffic/request/connection trong cửa sổ quan sát.
- CPU, memory, I/O hoặc network dưới ngưỡng trong thời gian dài.
- Database không có active sessions, query hoặc scheduled jobs.
- Queue/topic không có producers/consumers và backlog bằng zero.
- Disk/volume không còn mount hoặc attachment.
- Public IP/load balancer không còn target.
- Snapshot/backup không còn retention owner hoặc restore dependency.
- Secret/certificate không có consumer references hoặc recent usage.
- Reservation không có workload trong booking window.

Một tín hiệu riêng lẻ thường không đủ. Ví dụ database không có query trong 24 giờ có thể vẫn là database của báo cáo chạy vào ngày cuối tháng.

## 9. Phân biệt idle với low traffic có chủ đích

Workload có thể ít hoạt động nhưng vẫn hợp lệ:

- Batch job chạy hàng tuần/hàng tháng.
- Disaster recovery standby.
- Warm cache trước giờ cao điểm.
- Seasonal service ngoài mùa.
- Staging chỉ hoạt động trong release window.
- Database phục vụ báo cáo hoặc reconciliation định kỳ.
- Reserved capacity cho failover hoặc peak.
- Security scanners và scheduled maintenance.

Detection cần biết **expected activity pattern**. Một resource chỉ nên bị đánh dấu idle khi cửa sổ quan sát đủ dài so với chu kỳ hoạt động và không có lịch sử dụng hợp lệ sắp tới.

## 10. Cửa sổ quan sát và ngưỡng sử dụng

Ngưỡng phụ thuộc resource class:

| Resource | Tín hiệu | Cửa sổ minh họa |
| --- | --- | --- |
| Preview workload | Không ingress/jobs, TTL hết | Lease expiry + grace period |
| Dev VM | CPU/network/session thấp | 3–7 ngày |
| Database | Connections/query/IO thấp | 7–30 ngày hoặc qua chu kỳ batch |
| Queue/topic | Producer/consumer/backlog thấp | 7–14 ngày và kiểm tra lịch |
| Disk/volume | Không attachment | Provider state + grace |
| Public IP | Không attachment | Provider state + owner check |
| Snapshot | Không restore reference, retention hết | Theo data policy |
| CI runner | Không jobs trong pool | 7–30 ngày theo workload pattern |

Đây là ví dụ để thiết kế policy, không phải default chung. Production database, security systems và disaster recovery cần cửa sổ dài hơn hoặc loại trừ tự động.

### Cần xử lý missing telemetry

Nếu metrics không có, collector lỗi hoặc provider API không trả lời, trạng thái phải là Unknown/InsufficientEvidence. Không gán zero usage và không tạo destructive recommendation từ dữ liệu thiếu.

## 11. Phân loại candidate theo nhiều chiều

Một detection engine có thể phân loại:

| Candidate class | Bằng chứng chính | Mức rủi ro |
| --- | --- | --- |
| Expired temporary environment | Lease hết hạn, purpose hoàn tất | Thấp đến trung bình tùy resource |
| Idle non-production workload | Usage thấp kéo dài, owner xác định | Trung bình |
| Orphaned compute/storage | Parent/binding mất, provider resource còn | Trung bình đến cao |
| Unattached network resource | Provider xác nhận không attachment | Thấp đến trung bình |
| Unused stateful resource | Ít activity, có dữ liệu | Cao |
| Stale reservation | Booking hết hạn, không có consumer | Thấp đến trung bình |
| Retained resource | Hold/retention record còn hiệu lực | Không phải cleanup candidate |
| Unknown owner/usage | Thiếu provenance hoặc telemetry | Cao; cần review |

Detection output nên có reason, evidence, confidence, owner và suggested action. Không chỉ trả một boolean unused.

## 12. Scoring và confidence của candidate

Có thể dùng scoring để xếp thứ tự review, nhưng score không thay thế policy.

Một ví dụ:

\[
\text{Candidate score}
=w_1E+w_2I+w_3O+w_4D-w_5R-w_6U
\]

Trong đó:

- \(E\): mức độ lease/TTL đã hết hạn.
- \(I\): độ mạnh của idle signals.
- \(O\): độ rõ ownership/provenance.
- \(D\): mức độ độc lập, không có consumer/dependency.
- \(R\): rủi ro dữ liệu/criticality/retention.
- \(U\): uncertainty do telemetry hoặc inventory thiếu.
- \(w_i\): trọng số được policy owner xác định.

Ví dụ, environment preview hết TTL, PR đã đóng, không có consumers và owner rõ có thể được ưu tiên cleanup. Một database production không có traffic 3 ngày nhưng có monthly batch schedule phải bị loại hoặc chuyển review.

**Không dùng một score cao để tự động xóa resource stateful.** Hard policy gates như legal hold, production criticality, shared ownership và unknown provider state luôn có quyền chặn.

## 13. False positives: vì sao detector có thể kết luận sai?

Những nguyên nhân thường gặp:

- Metrics bị mất do agent/collector lỗi.
- Workload chạy theo lịch hiếm.
- Traffic đi qua private endpoint không được đo.
- Database chỉ nhận traffic qua batch hoặc CDC.
- Failover standby không có traffic bình thường.
- Resource đang được giữ cho release hoặc incident.
- Service chuyển owner nhưng catalog chưa cập nhật.
- Resource shared có consumer ở account/namespace khác.
- Provider inventory cập nhật chậm.
- Resource đang migrate hoặc restore.

Detector nên có exclusion/suppression records với owner, reason, scope, start/end và review date. Suppression không được vô thời hạn hoặc không có người chịu trách nhiệm.

## 14. False negatives: resource thừa nhưng detector không phát hiện

Một số resource khó phát hiện vì:

- Có health checks/monitoring traffic giả tạo activity.
- Một IP/volume được gắn vào resource nhưng không còn workload thực.
- Database có connection pool luôn mở dù không xử lý request.
- Logs liên tục ghi heartbeat nhưng không tạo business value.
- Tag/owner vẫn còn dù environment đã kết thúc.
- Snapshot và backup không có telemetry runtime.
- Shared resource chứa tenant cũ nhưng không có binding metadata.

Vì vậy detection cần kết hợp lifecycle metadata, provider state, dependency graph, activity và billing. Không dùng một metric như CPU hoặc last activity làm chuẩn duy nhất.

## 15. Detection pipeline: ingest, correlate, classify, notify

~~~mermaid
flowchart LR
    REG["Environment registry / catalog"]
    INV["Cloud and Kubernetes inventory"]
    OBS["Metrics, logs, traces, jobs"]
    BILL["Billing and usage"]
    DATA["Retention / holds / schedules"]
    NORM["Normalize identities and timestamps"]
    CORR["Correlate owner, bindings, consumers"]
    DET["Evaluate TTL and idle rules"]
    SCORE["Confidence and risk gates"]
    CAND["Candidate registry"]
    REVIEW["Owner review / notification"]
    REG --> NORM
    INV --> NORM
    OBS --> NORM
    BILL --> NORM
    DATA --> NORM
    NORM --> CORR --> DET --> SCORE --> CAND --> REVIEW
~~~

### Các bước

1. Ingest dữ liệu từ registry, inventory, telemetry, billing và retention systems.
2. Normalize resource IDs, timestamps, account/region và units.
3. Correlate resource với environment/incarnation, service, owner và consumer.
4. Evaluate lease expiry và resource-specific idle rules.
5. Apply policy exclusions, holds và risk gates.
6. Tạo/update candidate với evidence và confidence.
7. Notify owner/operator và mở review window.
8. Chuyển candidate đủ điều kiện sang decommission planning workflow.

Detection engine chỉ tạo candidate. Cleanup controller phải thực hiện workflow riêng với authorization và provider verification.

## 16. Event-driven và scheduled detection

Hai cách bổ trợ nhau:

### Event-driven

- PR closed/merged.
- Environment lease renewed/expired.
- Deployment deleted.
- Kubernetes namespace removed.
- Provider resource detached.
- Reservation window ended.
- Owner/service lifecycle changed.

Ưu điểm: phản ứng nhanh và có context sự kiện. Hạn chế: event có thể bị mất, đến trễ hoặc xử lý trùng.

### Scheduled scans

- Quét lease expiry mỗi giờ.
- Reconcile cloud inventory mỗi ngày.
- Đánh giá idle signals theo cửa sổ 7/30 ngày.
- Kiểm tra unattached disks/IPs.
- Reconcile reservation và owner mappings.

Ưu điểm: tìm được resource bị bỏ sót khi event không đến. Hạn chế: độ trễ và chi phí scan.

Kết hợp event-driven detection với periodic reconciliation để không phụ thuộc tuyệt đối vào một nguồn.

## 17. Phát hiện expired environments trong Kubernetes

Kubernetes có thể cung cấp:

- Namespace labels/annotations.
- Creation timestamp và owner references.
- Pods, Deployments, StatefulSets, Jobs, CronJobs.
- PVCs/PVs và VolumeAttachments.
- Services, Ingress/Gateway, LoadBalancer status.
- Events, finalizers và custom resources.

### Quy trình

1. Lấy environment ID/incarnation/generation từ namespace metadata.
2. Đối chiếu environment registry và expiresAt.
3. Kiểm tra active pods, jobs, scheduled jobs và recent deployments.
4. Kiểm tra PVC/PV, snapshots và external resource references.
5. Kiểm tra owner, hold, exception và renewal.
6. Tạo candidate, thông báo owner và chờ grace period.

Namespace không còn pods chưa chắc không còn resource. PVC có reclaim policy giữ PV; operator có thể đã tạo database ngoài cluster; load balancer có thể tồn tại sau khi Service bị xóa.

## 18. Phát hiện tài nguyên cloud không còn sử dụng

Cloud inventory nên phát hiện:

- VM/instance stopped lâu nhưng disk vẫn tính phí.
- Disk/volume không attachment.
- Public IP không association.
- Load balancer không có healthy targets hoặc traffic.
- Snapshot/backup quá retention hoặc không còn owner.
- NAT/gateway/network endpoint không có flow.
- Database không có consumer/activity trong chu kỳ đủ dài.
- Object storage prefix không còn owner hoặc producer.
- Reservation/commitment không còn workload liên quan.

### Provider state phải có thẩm quyền

Một dashboard không có traffic không chứng minh load balancer không có target. Cần truy vấn provider API và kiểm tra account/region chính xác. Với resource không thể đọc state do permission/API outage, kết quả là Unknown.

## 19. Database, queue và object storage

Stateful resources cần các tín hiệu chuyên biệt:

### Database

- Active sessions/connections.
- Query/transaction volume.
- Read/write IOPS và storage growth.
- Replication/CDC/backup jobs.
- Scheduled reporting/batch consumers.
- Data classification và retention.

### Queue/broker

- Producer/consumer activity.
- Backlog, offsets, DLQ và replay requirement.
- Scheduled consumers.
- Retention window và message classification.

### Object storage

- Object access/request patterns.
- Versioning, replication và lifecycle rules.
- Legal/incident holds.
- Consumers, exports và artifact references.
- Restore dependencies và retention expiry.

Ít activity có thể là đặc điểm bình thường của các resource này. Không tự động xóa database, queue hoặc object data chỉ dựa vào CPU thấp hay request count bằng zero.

## 20. Phát hiện reservation và capacity không còn cần

Reservation có thể giữ capacity ngay cả khi chưa tạo workload:

- GPU booking cho load test đã kết thúc.
- Reserved node pool cho migration đã hủy.
- Temporary capacity burst chưa được release.
- CI runner reservation cho project đã đóng.

Detection cần đối chiếu:

- Reservation owner và request ID.
- Start/end window.
- Workload/job status.
- Actual utilization trong booking window.
- Renewal/exception records.
- Parent quota/capacity pool.

Reservation hết thời hạn cần được release theo contract. Nếu workload vẫn chạy, không release mù quáng; đưa vào review và kiểm tra actual provider allocation.

## 21. Cost signals hỗ trợ ưu tiên candidate

Billing có thể giúp xếp ưu tiên:

- Chi phí hàng ngày/hàng tháng của resource.
- Chi phí tăng sau khi environment hết hạn.
- Chi phí idle estimate.
- Cost of retained snapshots/disks/IPs.
- Shared pool capacity opportunity cost.

Một candidate 1 USD/tháng có thể không cần xử lý khẩn cấp; một GPU reservation 1.000 USD/ngày có thể cần ưu tiên cao. Nhưng cost cao không tự động cấp quyền xóa. Rủi ro dữ liệu, criticality và ownership vẫn là gates bắt buộc.

### Potential savings

\[
\text{Potential avoidable cost}
=\text{Estimated ongoing cost}
\times\text{Expected remaining period}
\]

Đây là ước lượng cơ hội tiết kiệm, không phải actual savings. Chỉ xác nhận tiết kiệm sau khi resource đã được thu hồi và billing/provider state được đối soát.

## 22. Candidate registry và evidence record

Mỗi candidate nên có:

- Candidate ID và rule/version.
- Resource provider ID và scope.
- Environment/incarnation/generation nếu có.
- Owner/service/team.
- Candidate type: expired, idle, orphaned, unattached, stale reservation.
- Evidence list và source timestamps.
- Observation window và thresholds.
- Confidence/risk level.
- Exclusions/holds/suppression.
- Suggested action và review deadline.
- State, reviewer và audit history.

Candidate registry tránh tạo alert trùng mỗi lần scan. Candidate được cập nhật khi evidence thay đổi và lưu lịch sử quyết định.

## 23. State machine cho detection và review

~~~mermaid
stateDiagram-v2
    [*] --> Observed
    Observed --> Candidate: rule matched
    Candidate --> Suppressed: valid exemption or hold
    Candidate --> Notified: owner identified
    Candidate --> NeedsReview: owner or evidence unclear
    Notified --> Renewed: lease extended
    Notified --> GracePeriod: no renewal / review accepted
    NeedsReview --> Notified: owner and evidence resolved
    NeedsReview --> Suppressed: approved retention
    GracePeriod --> Revalidated: grace expired
    Revalidated --> Renewed: new activity or lease
    Revalidated --> DecommissionReady: policy checks pass
    Revalidated --> NeedsReview: conflict or unknown
    DecommissionReady --> Decommissioning
    Decommissioning --> VerifiedClosed
    Decommissioning --> CleanupFailed
    CleanupFailed --> Decommissioning: retry/recovery
    Suppressed --> Candidate: suppression expires
    Renewed --> [*]
    VerifiedClosed --> [*]
~~~

Detection candidate và decommission state nên được lưu riêng nếu một environment chứa nhiều resources có lifecycle khác nhau. Một database retained có thể còn tồn tại sau khi compute đã được thu hồi.

## 24. Grace period và thông báo owner

Không nên xóa ngay khi detector lần đầu phát hiện expiry/idle, trừ những loại ephemeral có policy và evidence rất rõ.

Grace period có thể:

- Thông báo owner trước expiry.
- Gửi reminder khi còn 24 giờ.
- Đánh dấu Expired nhưng giữ workload trong grace window.
- Cho owner renew, export hoặc request retention.
- Escalate khi owner không phản hồi.
- Sau grace period, revalidate và tạo decommission plan.

Thời gian tùy environment class và blast radius. Preview có thể có grace ngắn; staging hoặc stateful test data cần dài hơn. Notification phải đi qua service catalog/team directory và có fallback nếu owner không còn hoạt động.

## 25. Suppression, exemptions và retention holds

Một resource có thể không được cleanup vì:

- Legal hold.
- Security incident.
- Release certification.
- Disaster recovery exercise.
- Scheduled batch/report.
- Business owner extension.
- Data retention requirement.
- Migration/restore in progress.

Suppression record cần:

- Resource/environment scope.
- Reason và evidence.
- Owner/approver.
- Start/end/review date.
- Data access policy nếu retained.
- Exit criteria.

Không cho phép suppression vô thời hạn nếu không có review. Khi suppression hết hạn, candidate được đánh giá lại bằng dữ liệu mới; không tự động xóa ngay.

## 26. Phân biệt resource orphan với resource shared

Resource không có binding trong registry có thể là:

- Orphan thực sự do cleanup thất bại.
- Shared resource được quản lý ở một catalog khác.
- Resource external do team/provider khác sở hữu.
- Resource được retain theo policy.
- Inventory mapping bị thiếu hoặc stale.

Trước khi đánh dấu orphan:

1. Query provider identity trong account/region.
2. Kiểm tra tags và provisioning provenance.
3. Kiểm tra IAM/network/storage attachments.
4. Tìm consumers trong dependency graph.
5. Hỏi resource owner hoặc platform owner theo escalation.
6. Ghi nhận unresolved state nếu không đủ bằng chứng.

**Không xóa resource shared parent để dọn một binding thiếu.** Gỡ consumer-specific child hoặc chuyển sang owner workflow.

## 27. Detection và decommission là hai quyền riêng

Detection engine có thể có quyền đọc inventory, metrics và billing. Cleanup controller có quyền detach/revoke/delete theo resource-specific authorization. Tách hai quyền giúp giảm blast radius:

- Detector chỉ đọc và tạo candidate.
- Reviewer xác nhận owner, purpose và exceptions.
- Policy engine quyết định action có được phép không.
- Cleanup controller thực thi theo plan đã được duyệt.
- Verifier đối chiếu provider state và audit evidence.

Không để một query "CPU dưới 1% trong 7 ngày" gọi trực tiếp provider delete API.

## 28. Safe action: notify, renew, stop, detach hay delete?

Candidate có thể dẫn tới nhiều hành động:

| Action | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Notify | Evidence chưa đủ hoặc chỉ mới chạm threshold. | Idle dev sandbox. |
| Renew | Có purpose hợp lệ và owner xác nhận. | Staging release window kéo dài. |
| Sleep/scale-to-zero | Có thể dừng compute nhưng giữ state. | Dev environment ngoài giờ. |
| Stop | Workload có thể dừng an toàn, chưa cần xóa data. | Temporary VM sau test. |
| Detach/revoke | Binding/credential riêng cần thu hồi. | Gỡ preview DNS hoặc identity grant. |
| Delete | Dedicated resource hết mục đích, owner/policy cho phép. | Ephemeral namespace và database synthetic riêng. |
| Retain/archive | Dữ liệu phải giữ theo policy. | Snapshot có incident hold. |
| Transfer ownership | Resource vẫn cần nhưng owner thay đổi. | Database chuyển sang team mới. |

Action nên được chọn theo resource type, state, dependency và policy. Một environment có thể stop compute, giữ snapshot, revoke credential và gỡ DNS theo các bước khác nhau.

## 29. Dry-run và decommission plan

Trước destructive actions, tạo plan liệt kê:

- Resource IDs cụ thể và provider scope.
- Candidate evidence và rule version.
- Owner, deletion authority và approvals.
- Consumers/bindings còn hoạt động.
- Retention/hold status.
- Actions: notify, stop, detach, revoke, delete, retain.
- Dependency order và preconditions.
- Expected provider state sau mỗi action.
- Rollback/recovery hoặc residual handling.

Dry-run phải hiển thị những gì sẽ giữ lại và lý do. Plan hết hạn khi generation, consumer graph, owner hoặc provider state thay đổi.

## 30. Race conditions và stale candidates

Giả sử detector tìm thấy orders-pr-217/run-04 hết hạn. Owner tạo run-05 trong khi candidate cũ chờ grace period. Nếu cleanup worker chỉ dùng environment name, nó có thể xóa run-05.

Bảo vệ bằng:

- Incarnation ID và generation.
- Provider resource IDs thay vì name-only lookup.
- Candidate/plan revision và expiry.
- Compare-and-swap/fencing token.
- Revalidation trước mỗi destructive action.
- Idempotency keys cho retry.
- Reservation/lease lock khi decommission.

Nếu generation thay đổi, candidate cũ phải chuyển Stale/NeedsReview. Không được áp dụng plan cũ cho incarnation mới.

## 31. Xử lý partial failure và orphan recovery

Cleanup có thể dừng giữa chừng:

- Namespace đã xóa nhưng database còn.
- Workload đã stop nhưng disk còn attachment.
- DNS đã gỡ nhưng load balancer chưa delete.
- IAM revoke timeout.
- Provider API timeout không rõ delete đã thành công chưa.

Trạng thái nên phân biệt:

- Candidate.
- NeedsReview.
- Decommissioning.
- PartiallyDecommissioned.
- CleanupFailed.
- Retained.
- VerifiedClosed.
- Unknown.

Không đánh dấu VerifiedClosed khi resource bắt buộc vẫn có trạng thái unknown. Retry theo từng resource action, kiểm tra provider state trước khi lặp và ghi residual resources có owner.

## 32. Self-service API cho detection và cleanup review

IDP có thể cung cấp:

- GET /environments/{id}/lifecycle: lease/state/expiry.
- GET /resources/candidates: candidates trong scope được phép xem.
- GET /candidates/{id}: evidence, confidence và suggested actions.
- POST /candidates/{id}/renew: gia hạn lease.
- POST /candidates/{id}/suppressions: request retention/exemption.
- POST /candidates/{id}/decommission-plans: tạo dry-run plan.
- POST /decommission-plans/{id}/confirm: xác nhận plan revision.

### Ví dụ candidate response

~~~json
{
  "candidateId": "cand-217",
  "candidateType": "expired-environment",
  "environmentId": "orders-pr-217",
  "incarnationId": "run-04",
  "generation": 12,
  "ownerTeamId": "team-checkout",
  "detectedAt": "2026-12-04T10:00:00Z",
  "evidence": [
    {"type": "lease-expired", "source": "environment-registry"},
    {"type": "pull-request-closed", "source": "source-control"},
    {"type": "no-active-consumers", "source": "dependency-inventory"}
  ],
  "confidence": "high",
  "state": "notified",
  "gracePeriodEndsAt": "2026-12-05T10:00:00Z"
}
~~~

Schema minh họa. Actor, owner, evidence và confidence phải do backend xác định; client không thể tự nâng confidence hoặc xác nhận deletion authority.

## 33. Dashboard cho developer và platform operators

### Developer/team view

- Temporary environments sắp hết hạn.
- Environments đã expired và grace deadline.
- Owner, purpose và last renewed time.
- Resource breakdown và estimated ongoing cost.
- Candidates cần renew, retain hoặc decommission.
- Exceptions/holds và ngày review.

### Platform/operator view

- Idle/orphan/unattached candidates theo resource type.
- Potential avoidable spend và capacity impact.
- Unknown owner/telemetry/inventory conflicts.
- Candidate age và review SLA.
- Cleanup success/partial failure.
- Shared resources bị exclude và lý do.
- Top noisy rules/false positives.

Dashboard cần phân biệt candidate count, confirmed unused và verified deleted. Không trình bày toàn bộ candidate value như savings đã đạt được.

## 34. Metrics đánh giá detection quality

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| **Expired environment coverage** | Tỷ lệ environments có lease/expiry metadata hợp lệ. | Độ phủ lifecycle metadata. |
| **Candidate precision** | Tỷ lệ candidates được xác nhận thực sự không còn cần. | False-positive rate. |
| **Candidate recall** | Tỷ lệ unused resources đã biết được detector tìm ra. | Khả năng phát hiện. |
| **Owner resolution rate** | Tỷ lệ candidates có owner xác minh. | Chất lượng ownership. |
| **Evidence completeness** | Tỷ lệ candidates có đủ source/time/dependency evidence. | Khả năng review. |
| **Time to detect** | Từ expiry/idle condition tới candidate. | Độ trễ detection. |
| **Time to resolve** | Từ candidate tới renew/retain/verified close. | Hiệu quả lifecycle. |
| **False deletion count** | Resource bị xóa nhầm. | An toàn; mục tiêu bằng 0. |
| **Residual resource count** | Resource còn sau decommission. | Cleanup effectiveness. |
| **Potential vs realized savings** | Estimate và actual savings đã xác minh. | Tránh báo cáo savings giả. |
| **Capacity recovered** | Capacity được giải phóng và provider xác nhận. | Tác động kỹ thuật. |
| **Suppression expiry backlog** | Exemptions quá hạn chưa review. | Governance health. |

Precision và recall cần được đo bằng review outcomes và audit, không chỉ bằng rule match count. Một detector tạo rất nhiều candidates nhưng không có owner hoặc evidence có thể làm tăng toil thay vì tạo giá trị.

## 35. Tình huống thực tế: preview hết hạn nhưng resource vẫn còn

Một công ty có IDP tự động tạo preview cho pull requests. Một scan phát hiện:

- Environment orders-pr-217 đã quá TTL 48 giờ và PR đã merge.
- Namespace preview không còn pods nhưng một PVC/PV vẫn tồn tại.
- Database db-628 không có query trong 5 ngày; QA chạy batch vào ngày thứ Sáu.
- Topic orders-test-217 không có consumer trong 3 ngày nhưng còn backlog 42 messages.
- Public IP ip-217 không còn attachment.
- Snapshot snap-217 có incident hold.
- Shared broker broker-01 còn ba services khác sử dụng.
- Environment ID orders-pr-217 đã được tạo lại thành run-05.
- Service catalog vẫn ghi owner team-checkout cũ.
- Metrics collector mất dữ liệu 12 giờ trong thời gian quan sát.

### Nhiệm vụ

1. Phân loại expired environment, idle, orphaned, unattached, retained và shared resources.
2. Xác định evidence nào có độ tin cậy cao/thấp và nguồn nào bị stale.
3. Xác minh owner mới và incarnation/generation.
4. Quyết định có thể xóa PVC/PV hay phải kiểm tra reclaim policy/attachments.
5. Xử lý database có scheduled QA batch.
6. Xử lý topic backlog và shared broker.
7. Gỡ public IP đúng scope sau owner check.
8. Giữ snapshot theo incident hold.
9. Ngăn candidate run-04 tác động run-05.
10. Tạo dry-run plan, grace period, notifications và provider verification.
11. Xử lý missing telemetry mà không kết luận usage bằng zero.
12. Đo potential savings và realized savings sau cleanup.

### Một hướng giải quyết tham khảo

Đánh dấu run-04 là expired candidate dựa trên lease và PR state, nhưng khóa candidate vào incarnation/generation cũ. Owner mapping cần được xác minh lại trước khi notify/commit. PVC/PV cần kiểm tra attachment, reclaim policy, snapshot và data retention; không xóa chỉ vì namespace đã hết pods. Database được loại khỏi auto-delete candidate hoặc chuyển NeedsReview vì có batch QA định kỳ. Topic cần xử lý backlog theo semantics; gỡ binding của preview nhưng giữ broker-01 và không xóa topic cho tới khi owner xác nhận backlog policy. Public IP có thể trở thành candidate sau khi provider xác nhận unattached và owner/dependency check hoàn tất. Snapshot được Suppressed/Retained theo incident hold với review date. Metrics gap 12 giờ làm giảm confidence; detector phải kéo dài observation hoặc chờ telemetry phục hồi. Candidate cũ không được áp dụng lên run-05. Sau khi cleanup, đối soát provider inventory, billing và audit để xác nhận savings thực tế.

## 36. Lộ trình triển khai detection capability

### Giai đoạn 1 — Metadata và lifecycle contracts

- Stable service/environment/incarnation/resource/binding IDs.
- Owner, purpose, TTL, expiry và renewal policy.
- Resource provenance và retention metadata.
- Profile-specific lifecycle rules.

### Giai đoạn 2 — Inventory và evidence sources

- Cloud/Kubernetes inventory.
- IaC/provisioning records.
- Metrics, logs, jobs và scheduler.
- Billing, IAM và data retention.
- Freshness và confidence metadata.

### Giai đoạn 3 — Candidate detection

- Expiry rules và resource-specific idle windows.
- Orphan/unattached detection.
- Dependency and consumer correlation.
- Suppression, holds và risk gates.
- Candidate registry và deduplication.

### Giai đoạn 4 — Review và safe lifecycle

- Owner notifications và grace periods.
- Renew/retain/sleep/detach/delete actions.
- Dry-run decommission plan.
- Generation fencing và idempotent cleanup.
- Provider verification và partial failure recovery.

### Giai đoạn 5 — FinOps và continuous improvement

- Potential vs realized savings.
- Capacity recovered.
- Precision/recall và false-positive review.
- Policy tuning và developer feedback.
- Cleanup runbooks và operational SLOs.

~~~mermaid
flowchart LR
    META["Lease + owner + provenance"]
    SOURCES["Inventory + telemetry + billing + retention"]
    DETECT["Expiry / idle / orphan detection"]
    REVIEW["Evidence + risk + owner review"]
    PLAN["Dry-run + grace + approval"]
    CLEAN["Scoped cleanup and provider verification"]
    LEARN["Metrics + savings + rule tuning"]
    META --> SOURCES --> DETECT --> REVIEW --> PLAN --> CLEAN --> LEARN
    LEARN -. "improve metadata and rules" .-> META
~~~

## 37. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **CPU thấp = unused.** | Xóa nhầm batch, standby hoặc scheduled workloads. | Multi-signal detection và lịch sử dụng. |
| **TTL hết = xóa ngay.** | Bỏ qua incident, renewal và grace period. | Candidate, notify, revalidate và decommission workflow. |
| **Không có owner metadata.** | Candidate không ai xử lý. | Bắt buộc owner/provenance từ provisioning path. |
| **Dùng tên resource làm identity.** | Candidate cũ có thể tác động incarnation mới. | Provider IDs, incarnation và generation. |
| **Namespace trống = không còn resource.** | Bỏ sót PV, IP, DB và external resources. | Inventory toàn dependency graph. |
| **Không có telemetry = zero usage.** | False positives khi collector lỗi. | Unknown/insufficient evidence. |
| **Không kiểm tra scheduled jobs.** | Xóa resource dùng theo chu kỳ. | Workload calendar và observation window phù hợp. |
| **Orphan = được phép delete.** | Xóa shared/external/retained resources. | Owner resolution và deletion authority. |
| **Candidate score tự quyết định delete.** | Bỏ qua holds và high-impact risks. | Hard policy gates và approval. |
| **Không có grace period.** | Owner không có cơ hội renew/export. | Notification và review window. |
| **Không kiểm tra shared consumers.** | Gián đoạn services khác. | Dependency graph và scoped actions. |
| **Đo savings bằng candidate cost.** | Báo cáo tiết kiệm chưa xảy ra. | Đo actual billing sau verified cleanup. |

## 38. Checklist vận hành

### Metadata và detection

- [ ] Environment có stable ID, incarnation, generation, owner, purpose và expiresAt.
- [ ] Resource có provider ID, provenance, service/environment binding và lifecycle class.
- [ ] Detection kết hợp registry, inventory, telemetry, billing, scheduler và retention.
- [ ] Idle windows phù hợp với resource type và workload schedule.
- [ ] Missing/stale telemetry được đánh dấu Unknown.
- [ ] Candidate có evidence, source timestamps, confidence và rule version.

### Review và policy

- [ ] Owner/resource owner được xác minh.
- [ ] Shared consumers, dependencies và data retention được kiểm tra.
- [ ] Suppression/hold có reason, approver, expiry và review date.
- [ ] Grace period và notification route phù hợp environment class.
- [ ] Candidate stale được revalidate theo generation/provider state.
- [ ] Detector không trực tiếp gọi destructive provider actions.

### Cleanup và kết quả

- [ ] Dry-run liệt kê delete/detach/revoke/retain actions.
- [ ] Cleanup dùng provider resource IDs và idempotency/fencing.
- [ ] Partial failure và residual resources có owner.
- [ ] Provider inventory xác nhận trạng thái cuối.
- [ ] Billing xác nhận realized savings sau thời gian trễ phù hợp.
- [ ] Metrics theo dõi precision, false deletion, detection latency và capacity recovered.

## 39. Ghi nhớ

- **Expired, idle, orphaned, unattached và unused là các trạng thái khác nhau.** Không dùng chúng như từ đồng nghĩa.
- **Lease/TTL là tín hiệu lifecycle mạnh cho temporary environments.** Usage thấp là tín hiệu cần quan sát theo resource-specific window.
- **Environment, incarnation, resource và binding có identity riêng.** Dùng provider IDs và generation để tránh nhầm tài nguyên cũ/mới.
- **Detection cần nhiều nguồn:** registry, service catalog, cloud/Kubernetes inventory, IaC, telemetry, billing, scheduler, IAM và retention.
- **Thiếu telemetry hoặc inventory là Unknown, không phải zero.** Không xóa dựa trên dữ liệu không đầy đủ.
- **Scheduled jobs, standby, seasonal workloads và incident holds** cần được tính trong false-positive protection.
- **Orphan không tự động được phép xóa.** Phải xác định owner, shared consumers, provenance và deletion authority.
- **Detector tạo candidate; reviewer/policy quyết định; cleanup controller thực thi; verifier xác nhận.**
- **Grace periods, renewals, suppressions và retention records** giúp owner xử lý mục đích còn hợp lệ.
- **Dry-run, generation fencing, idempotency và provider verification** bảo vệ khỏi stale candidates và partial failures.
- **Potential savings khác realized savings.** Chỉ ghi nhận savings sau khi cleanup được xác minh và billing được đối soát.
- **IDP là sản phẩm nội bộ:** phát hiện resource hết hạn và idle phải gắn với service catalog, lifecycle API, guardrails, runbooks và developer experience.

**Câu hỏi tự ôn tập:** Một preview environment đã hết TTL nhưng namespace trống vẫn còn PV, database có batch job định kỳ, queue còn backlog, public IP không attachment, snapshot có incident hold và environment đã được recreate với incarnation mới. Hãy thiết kế **detection evidence, resource classification, owner/dependency resolution, observation windows, confidence/risk gates, notifications/grace period, dry-run plan, generation fencing, cleanup verification và FinOps metrics**. Những tín hiệu nào đủ để tạo candidate, và bằng chứng nào bắt buộc phải có trước destructive action?
