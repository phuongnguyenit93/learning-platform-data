# Xử lý môi trường không được sử dụng, bị bỏ quên hoặc thiếu chủ sở hữu

Một nhóm backend tạo preview environment cho pull request, một team QA dựng staging để kiểm thử migration, còn platform team cấp một sandbox để thử phiên bản database mới. Vài tuần sau, pull request đã đóng, đợt kiểm thử kết thúc và người phụ trách chuyển sang dự án khác. Các namespace vẫn chạy, database vẫn lưu dữ liệu, load balancer vẫn tính phí, IAM grants và secrets vẫn còn hiệu lực. Service catalog không còn chỉ ra ai chịu trách nhiệm. Không ai chắc tài nguyên nào có thể xóa, tài nguyên nào cần giữ và liệu một workload nào đó vẫn đang sử dụng chúng.

Đây là vấn đề **environment lifecycle và resource ownership**. Môi trường không được sử dụng, bị bỏ quên hoặc thiếu chủ sở hữu có thể gây lãng phí cloud spend, mở rộng bề mặt tấn công, giữ dữ liệu nhạy cảm quá thời hạn, tạo drift và làm khó việc điều tra sự cố. Nếu xóa tự động quá sớm, nền tảng có thể làm mất dữ liệu cần giữ, phá dependency dùng chung hoặc dừng một workload ít traffic nhưng vẫn quan trọng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những golden paths. Service catalog, software templates, self-service API, policy guardrails, vận hành nền tảng và đo trải nghiệm developer phải phối hợp để **mỗi môi trường có owner, purpose, trạng thái, thời hạn và cách kết thúc rõ ràng**.

Nguyên tắc cốt lõi:

> **Không có môi trường nào nên tồn tại vô thời hạn mà không có mục đích, chủ sở hữu và chính sách vòng đời. Nhưng không được xóa chỉ vì một tín hiệu idle: phải xác minh ownership, dependency, dữ liệu, retention, exception và trạng thái thực trước khi thu hồi.**

Bài học trình bày mô hình lifecycle, phân biệt idle/stale/orphaned/ownerless, phát hiện bằng inventory và signals, quy trình claim/notify/expire, đánh giá rủi ro, decommission an toàn, tự động hóa, reconciliation, FinOps, bảo mật và bài tập vận hành.

## 1. Vì sao môi trường bị bỏ quên là vấn đề của nền tảng?

Một environment không hoạt động vẫn có thể tiêu tốn tài nguyên hoặc giữ quyền truy cập. Những tác động thường gặp:

- **Chi phí:** compute, database, disks, snapshots, public IPs, load balancers, NAT gateways, logs, backups và license.
- **Bảo mật:** workload cũ, credentials chưa rotate/revoke, preview endpoint công khai, quyền cloud còn hiệu lực.
- **Dữ liệu:** bản sao production, test fixtures, exports và snapshots tồn tại không rõ retention.
- **Độ tin cậy:** tài nguyên cũ chiếm quota/capacity, tạo noise trong monitoring và gây nhầm khi incident response.
- **Governance:** không rõ owner, data classification, purpose, approvals và ngày hết hạn.
- **Developer experience:** catalog chứa nhiều môi trường không còn hợp lệ, khiến developer chọn nhầm endpoint hoặc version.

Một IDP tốt cần xem **kết thúc môi trường là một capability sản phẩm**, ngang với tạo và deploy. Self-service không hoàn chỉnh nếu tạo tài nguyên dễ nhưng thu hồi phải mở ticket hoặc không ai biết có thể xóa gì.

### Ví dụ chi phí ẩn

Một preview chỉ còn một pod nhỏ có thể vẫn giữ managed database, NAT gateway, load balancer, disk snapshots và log retention. CPU gần 0% không đồng nghĩa chi phí gần 0. Vì vậy phát hiện idle phải nhìn **toàn bộ resource graph**, không chỉ workload metrics.

## 2. Phân biệt idle, stale, orphaned và ownerless

Các từ này mô tả những khía cạnh khác nhau; không nên dùng thay thế lẫn nhau.

| Trạng thái | Ý nghĩa | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| **Idle** | Hoạt động quan sát thấp hơn ngưỡng trong khoảng thời gian xác định. | Preview không nhận request hoặc job trong 48 giờ. | Kiểm tra purpose, schedule và owner trước khi sleep/expire. |
| **Stale** | Metadata, desired state hoặc bằng chứng kiểm tra đã cũ. | Catalog chưa cập nhật deployment 30 ngày. | Reconcile với nguồn có thẩm quyền. |
| **Orphaned** | Resource không còn quan hệ ownership/consumer hợp lệ trong registry. | Database không còn environment binding. | Điều tra provider inventory và dependency graph. |
| **Ownerless** | Không xác định được người/team chịu trách nhiệm hiện tại. | Owner team đã giải thể. | Claim/transfer hoặc escalation; hạn chế quyền và hành động rủi ro. |
| **Expired** | Lease/TTL đã hết theo policy. | Preview vượt 24 giờ mà không gia hạn. | Grace period, thông báo và cleanup theo policy. |
| **Abandoned** | Không còn mục đích hợp lệ và không có owner claim sau quy trình xác định. | Sandbox thử nghiệm đã kết thúc, owner xác nhận bỏ. | Decommission có kiểm chứng. |
| **Retained** | Được giữ lại có chủ đích theo data, legal, incident hoặc business policy. | Snapshot được giữ cho điều tra. | Có owner, lý do, access scope và ngày review/expiry. |

Một environment có thể **idle nhưng không orphaned**, chẳng hạn staging chỉ chạy trước mỗi release. Một resource có thể **active nhưng ownerless**, ví dụ database còn traffic nhưng team registry không còn owner. Hai tình huống cần phản ứng khác nhau.

## 3. Mô hình lifecycle của environment

Nên biểu diễn vòng đời thành trạng thái rõ ràng, có sự kiện chuyển trạng thái và điều kiện cho phép.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Active: verified ready
    Provisioning --> Failed: creation error
    Active --> Idle: inactivity threshold
    Idle --> Active: valid use / owner activity
    Active --> Expiring: lease nearing expiry
    Idle --> Expiring: lease expired
    Expiring --> Active: approved renewal
    Expiring --> GracePeriod: notification sent
    GracePeriod --> Active: owner claims / renewal approved
    GracePeriod --> Decommissioning: no valid claim
    Active --> Decommissioning: owner requests deletion
    Failed --> Decommissioning: cleanup policy
    Decommissioning --> Retained: data/evidence retained
    Decommissioning --> Deleted: cleanup verified
    Decommissioning --> CleanupFailed: residual resources
    CleanupFailed --> Decommissioning: safe retry
    Retained --> Deleted: retention expired + approval
    Deleted --> [*]
~~~

Các trạng thái có thể được triển khai bằng controller, database state hoặc workflow engine. Điều quan trọng là **trạng thái được ghi theo environment incarnation**, không chỉ tên environment. Một preview được tạo lại cần run/incarnation ID mới để cleanup của lần cũ không tác động lần mới.

### Các sự kiện lifecycle

- Create requested / provisioned / ready.
- Owner assigned / transferred / removed.
- Activity observed / idle threshold reached.
- Lease renewed / nearing expiry / expired.
- Retention hold placed / released.
- Decommission requested / approved / started.
- Resource deleted / retained / cleanup failed.
- Reconciliation found orphan / ownership mismatch.

Mỗi event nên có source, actor, timestamp, correlation ID và generation để xử lý retry hoặc event đến muộn.

## 4. Ownership: ai chịu trách nhiệm cho môi trường và tài nguyên?

**Owner** là cá nhân hoặc team chịu trách nhiệm về mục đích, quyền sử dụng, dữ liệu, chi phí và quyết định vòng đời. Owner không nhất thiết là người tạo resource hay tài khoản thực hiện provisioning.

### Những vai trò cần phân biệt

| Vai trò | Trách nhiệm |
| --- | --- |
| **Environment owner** | Xác nhận mục đích, claim/renew, chọn người dùng, quyết định kết thúc trong phạm vi được phép. |
| **Service owner** | Chịu trách nhiệm ứng dụng và các môi trường của service. |
| **Resource owner** | Chịu trách nhiệm tài nguyên cụ thể như database, bucket hoặc queue. |
| **Data owner/steward** | Xác định classification, purpose, retention và quyền dùng dữ liệu. |
| **Platform operator** | Duy trì control plane, lifecycle controller, inventory và cleanup workflows. |
| **Security/compliance approver** | Đánh giá ngoại lệ hoặc hành động với dữ liệu/quyền nhạy cảm theo chính sách. |
| **Cost owner** | Chịu trách nhiệm ngân sách hoặc cost center được charge. |

Một environment có thể có một owner team và nhiều resource owners. **Không suy ra quyền xóa dữ liệu chỉ từ quyền sở hữu namespace hoặc quyền tạo environment.**

### Metadata ownership tối thiểu

- ownerTeamId và contact group.
- serviceId, environmentId, incarnationId.
- createdBy, createdAt, lastOwnerReviewAt.
- purpose và environmentClass.
- costCenter hoặc billing attribution.
- dataClassification và retentionPolicyRef.
- leaseExpiresAt, maxLifetime và renewal policy.
- supportRunbookRef và escalation route.

Tên người dùng hoặc email không nên là cơ chế ownership duy nhất: nhân viên có thể rời công ty, tài khoản bị vô hiệu hóa và nhóm có thể đổi tên. Dùng team identity ổn định, có quy trình transfer.

## 5. Ownership phải lan tới resource graph

Environment thường cấp nhiều tài nguyên bên ngoài cluster:

~~~mermaid
flowchart TB
    ENV["orders-pr-217 / incarnation run-04"]
    OWNER["Owner team-checkout"]
    APP["Namespace / workload"]
    DB["Dedicated test database"]
    BUCKET["Test object bucket"]
    IAM["Workload identity / grants"]
    SECRET["Secret references"]
    DNS["Preview DNS / ingress"]
    LOG["Logs / test reports"]
    BROKER["Shared messaging cluster"]
    TOPIC["Dedicated test topic"]
    ENV --> OWNER
    ENV --> APP
    ENV --> DB
    ENV --> BUCKET
    ENV --> IAM
    ENV --> SECRET
    ENV --> DNS
    ENV --> LOG
    ENV --> TOPIC
    TOPIC --> BROKER
~~~

Một resource inventory hữu ích phải phân biệt:

- **Dedicated:** thuộc riêng một environment/incarnation; có thể được xóa theo lifecycle của nó.
- **Shared:** nhiều consumers sử dụng; khi environment kết thúc chỉ gỡ binding/consumer của environment đó.
- **Externally managed:** do team/provider khác sở hữu; IDP không tự xóa nếu không có authority.
- **Retained:** cần giữ vì retention, incident, legal hoặc business requirement.
- **Unknown/unmanaged:** provider có resource nhưng registry không xác định được owner/consumer.

Resource graph cần chứa **provider ID, account, region, tenant, owner, consumer bindings, lifecycle class và deletion authority**. Chỉ dựa vào tên hoặc tag có thể xóa nhầm tài nguyên cùng tên.

## 6. Phát hiện môi trường không được sử dụng

Không có một tín hiệu idle duy nhất phù hợp mọi workload. Một API có thể không nhận traffic trong cuối tuần nhưng vẫn được dùng để kiểm thử thứ Hai. Một batch environment chỉ chạy mỗi tháng. Một database có ít query nhưng chứa dữ liệu cần giữ.

### Các tín hiệu cần kết hợp

| Tín hiệu | Nguồn | Hạn chế |
| --- | --- | --- |
| HTTP request/ingress traffic | Gateway, service mesh, load balancer | Không phản ánh worker, batch hoặc direct DB usage. |
| CPU/memory/replica activity | Runtime metrics | Resource idle nhưng vẫn tính phí; metric thấp không nói về business purpose. |
| Database connections/queries | DB metrics/audit | Backup, replication và maintenance cũng tạo hoạt động. |
| Queue messages/consumer lag | Broker telemetry | Consumer có thể chỉ hoạt động theo lịch. |
| Job/scheduler history | Workflow scheduler | Job theo tháng/quý có khoảng idle dài. |
| Developer activity | Portal, deployment, access events | Không được thu thập quá mức hoặc xem mọi thao tác xem catalog là business use. |
| Git/PR/release linkage | SCM/CI | PR đóng không chứng minh không còn consumer khác. |
| Lease/TTL | Environment registry | Lease có thể stale nếu renewal event bị mất. |
| Resource cost | Cloud billing/cost APIs | Billing thường trễ và có chi phí shared khó phân bổ. |
| Owner confirmation | Claim/review workflow | Cần xác minh người trả lời có thẩm quyền. |

### Định nghĩa activity theo loại workload

- **HTTP service:** request count, successful traffic, active routes và health.
- **Worker:** message consumption, scheduled jobs và backlog.
- **Database:** active consumers, connection patterns, backup/replication và retention.
- **Batch/ML job:** lịch chạy, owner và ngày dự kiến tiếp theo.
- **Preview:** PR state, last deployment, last human access và TTL.
- **Performance test:** test window đã lên lịch và resource reservation.

Một môi trường chỉ được gắn idle khi **định nghĩa activity của workload đã rõ**, quan sát đủ cửa sổ thời gian và có trạng thái nguồn dữ liệu/freshness.

## 7. Phân biệt idle với thiếu telemetry

Không có metric không đồng nghĩa không có hoạt động. Agent có thể ngừng gửi metrics, exporter bị lỗi hoặc cloud API không truy cập được.

| Quan sát | Cách diễn giải phù hợp |
| --- | --- |
| Metrics mới, traffic bằng 0, job không chạy, owner xác nhận hết mục đích | Có thể đánh dấu idle candidate. |
| Metrics stale hoặc exporter mất kết nối | Unknown; cần điều tra telemetry. |
| API không traffic nhưng scheduler có job tuần tới | Scheduled/active by purpose. |
| DB query thấp nhưng retention hold tồn tại | Retained, không xóa theo idle. |
| Environment owner không còn trong team | Ownerless candidate; cần transfer/escalation. |
| Cloud resource không có registry binding | Orphan candidate; chưa được xóa ngay. |

**Không dùng missing data làm bằng chứng an toàn để xóa.** Với tài nguyên có dữ liệu hoặc quyền mạnh, khi không thể xác minh owner, consumer hoặc retention, cần chuyển sang trạng thái điều tra/hold.

## 8. Policy cho TTL, lease, idle threshold và grace period

Các cơ chế thời hạn giải quyết vấn đề khác nhau:

- **TTL (Time To Live):** thời hạn tồn tại tối đa theo policy.
- **Lease:** quyền sử dụng trong khoảng thời gian; cần gia hạn để tiếp tục.
- **Idle threshold:** khoảng không hoạt động trước khi đề xuất sleep/expire.
- **Grace period:** thời gian sau thông báo trước khi cleanup.
- **Maximum lifetime:** giới hạn tổng thời gian kể cả có gia hạn.
- **Retention period:** thời hạn giữ dữ liệu/evidence, có thể dài hơn environment.

### Ví dụ policy theo profile

| Profile | TTL mặc định | Idle signal | Grace period | Gia hạn |
| --- | ---: | ---: | ---: | --- |
| PR preview | 24 giờ | 12 giờ | 12 giờ | Khi PR còn mở và owner claim |
| Team integration | 7 ngày | 3 ngày | 2 ngày | Owner team xác nhận |
| Migration validation | 72 giờ | Theo test run | 24 giờ | Theo runbook/data owner |
| Shared staging | 30 ngày review cycle | Không dùng idle đơn giản | 7 ngày | Service owner |
| Performance experiment | Theo booking | Theo test window | 1 ngày | Capacity owner |
| Production | Theo business lifecycle | Không tự xóa theo idle | Change process | Owner và governance |

Đây chỉ là ví dụ để thiết kế policy, không phải mặc định áp dụng cho mọi tổ chức. Production hoặc resource có dữ liệu quan trọng cần decommission workflow riêng.

### Gia hạn phải có điều kiện

Một nút Renew không nên cho phép kéo dài vô hạn. Policy có thể yêu cầu:

- Owner/team còn hợp lệ.
- Purpose vẫn còn và có ngày review.
- PR/ticket/experiment vẫn hoạt động nếu profile yêu cầu.
- Data classification và retention phù hợp.
- Quota và budget cho phép.
- Không có security hold hoặc incident lock.
- Không vượt maximum lifetime nếu không có exception được duyệt.

## 9. Claim và transfer ownership

Khi owner rời team hoặc team giải thể, môi trường cần được **claim hoặc transfer** thay vì mặc định giữ nguyên mãi.

### Quy trình claim

1. Registry phát hiện owner không còn hợp lệ hoặc team directory không còn nhóm.
2. Gửi thông báo tới service owner, team lead hoặc cost owner đã đăng ký.
3. Người nhận xác nhận mục đích và nhận trách nhiệm.
4. Policy kiểm tra họ có authority với service/resource/data không.
5. Cập nhật owner metadata và quyền quản lý theo transfer workflow.
6. Ghi audit event và ngày review tiếp theo.

### Không chuyển owner chỉ bằng cách sửa tag

Transfer có thể cần:

- Chuyển billing/cost center.
- Xác nhận data owner và retention.
- Cập nhật IAM groups và approvers.
- Thay đổi on-call/support route.
- Kiểm tra secrets, certificates và integration ownership.
- Chuyển repo/service catalog ownership.

Nếu không ai claim, môi trường chuyển thành **ownerless** và đi qua escalation policy. Ownerless không tự động có nghĩa delete ngay.

## 10. Notification và escalation trước khi cleanup

Một quy trình thu hồi tốt phải thông báo đủ sớm, đúng người và đưa ra hành động rõ.

~~~mermaid
flowchart TD
    IDLE["Idle / expiry candidate"]
    CHECK["Validate telemetry, owner, dependencies, retention"]
    NOTICE["Notify owner + service team"]
    CLAIM{"Claim / renew / transfer?"}
    EXTEND["Renew within policy + set next review"]
    ESC["Escalate to service owner / cost owner"]
    HOLD{"Retention or security hold?"}
    RETAIN["Retain with owner and review date"]
    PLAN["Prepare decommission plan"]
    APPROVE{"Destructive action authorized?"}
    DELETE["Decommission and verify"]
    FAILED["Cleanup failed / residual resources"]
    IDLE --> CHECK --> NOTICE --> CLAIM
    CLAIM -->|"Yes, valid"| EXTEND
    CLAIM -->|"No / timeout"| ESC --> HOLD
    HOLD -->|"Yes"| RETAIN
    HOLD -->|"No"| PLAN --> APPROVE
    APPROVE -->|"Yes"| DELETE
    APPROVE -->|"No / uncertain"| RETAIN
    DELETE --> FAILED
~~~

### Nội dung notification

Thông báo nên có:

- Environment ID, service, owner hiện tại và resource summary.
- Lý do: idle threshold, lease expiry, ownerless hoặc stale inventory.
- Last activity và nguồn/timestamp, tránh đưa dữ liệu nhạy cảm vào thông báo.
- Ngày giờ dự kiến sleep/cleanup và timezone rõ.
- Tác động có thể xảy ra: downtime, data deletion, loss of preview URL.
- Hành động: claim, renew, transfer, request hold hoặc confirm delete.
- Link tới inventory, runbook và support contact.

Không gửi secret values, database records hoặc thông tin nhạy cảm vào email/chat notification. Link phải yêu cầu authentication và authorization đúng scope.

## 11. Decommission không phải một lệnh delete đơn giản

Trước khi xóa environment, phải hiểu resource graph và xác định hành động với từng tài nguyên.

### Phân loại quyết định

| Tài nguyên | Quyết định có thể có | Kiểm tra trước |
| --- | --- | --- |
| Stateless preview pods | Delete | Workload/traffic đã dừng, đúng incarnation. |
| Dedicated test DB | Delete hoặc snapshot/retain | Data owner, retention, backup và consumer. |
| Shared database server | Giữ; chỉ drop schema/database riêng nếu được phép | Shared consumers, resource owner và authority. |
| Object bucket | Delete objects/bucket hoặc retain | Versioning, legal/incident hold, exports. |
| Shared queue broker | Giữ; gỡ consumer/topic riêng theo policy | Consumer graph, backlog, replay requirements. |
| IAM grants/service account | Revoke | Không còn workload/consumer hợp lệ. |
| Secrets/certificates | Revoke/expire/retain metadata | Rotation, dependent workloads và audit. |
| DNS/ingress/load balancer | Remove | Traffic, dependencies, shared routes. |
| Logs/traces/test reports | Expire hoặc retain riêng | Retention, incident evidence, access scope. |
| Backups/snapshots | Delete hoặc retain theo data policy | Recovery window, legal hold, ownership. |

**Deletion authority phải theo resource ownership và policy.** Environment owner có thể yêu cầu kết thúc preview nhưng không nhất thiết được xóa shared DB hoặc incident evidence.

## 12. Thứ tự decommission và dependency graph

Xóa tài nguyên sai thứ tự có thể để lại orphan resources hoặc phá consumer khác.

Một quy trình tham khảo:

1. Đóng nhận request mới, ngừng ingress và đánh dấu environment Decommissioning.
2. Thông báo consumer/owner và dừng scheduled jobs, workers hoặc deployment.
3. Thu hồi user access, workload identities và secret grants không còn cần.
4. Dừng producer trước khi xử lý queue; kiểm tra backlog, DLQ và replay policy.
5. Snapshot/backup dữ liệu chỉ khi retention/recovery yêu cầu.
6. Xóa dedicated data stores, volumes, buckets và compute theo dependency order.
7. Gỡ DNS, ingress, load balancer, routes và bindings.
8. Thu hồi secrets/certificates/test credentials theo chính sách.
9. Đối soát provider inventory, cost/quota và resource graph.
10. Đánh dấu Deleted khi đã xác minh; nếu còn tài nguyên, CleanupFailed hoặc Retained.

### Producer và consumer

Với message systems, cần hiểu producer/consumer relationships. Dừng consumer trước khi drain queue có thể làm backlog không được xử lý; xóa topic khi consumer khác vẫn dùng sẽ gây mất dữ liệu. Quy trình có thể cần **stop producers → drain/retain backlog → stop consumers → remove dedicated topic** tùy semantics của ứng dụng.

Không có một thứ tự chung cho mọi loại resource. Hãy mô tả dependency graph và ownership trước khi tự động hóa.

## 13. Dữ liệu, backup và retention có vòng đời riêng

Environment hết hạn không đồng nghĩa mọi dữ liệu liên quan phải xóa ngay. Ngược lại, giữ cả database snapshot vô thời hạn chỉ vì chưa ai quyết định cũng không phù hợp.

### Phân biệt các lớp dữ liệu

- **Ephemeral test data:** tạo lại được từ fixture; thường xóa cùng preview.
- **Developer-created state:** dữ liệu thử nghiệm có thể cần export hoặc owner xác nhận trước khi xóa.
- **Production-derived data:** phải theo classification, purpose, approval và retention.
- **Logs/telemetry:** có retention riêng; có thể chứa sensitive fields.
- **Backup/snapshot:** có thể chứa toàn bộ dữ liệu gốc và cần bảo vệ tương đương nguồn.
- **Incident evidence:** có thể được giữ theo incident/legal policy, với quyền hạn chế.
- **Shared service state:** không xóa vì một consumer environment kết thúc.

### Retention record nên nêu

| Trường | Mục đích |
| --- | --- |
| Data/resource owner | Ai có thẩm quyền quyết định. |
| Classification | Mức bảo vệ. |
| Purpose/hold reason | Vì sao phải giữ. |
| Retention start/expiry | Mốc bắt đầu và ngày review/xóa. |
| Storage locations/replicas | Bao gồm backups và exports. |
| Access policy | Ai được đọc/restore/export. |
| Deletion method/evidence | Cách xóa và bằng chứng hoàn tất. |

**Tạo snapshot không phải cách trì hoãn quyết định vô thời hạn.** Snapshot cũng có chi phí, rủi ro và retention. Cần xác định ai sở hữu, được restore ở đâu và khi nào phải xóa.

## 14. Sleep, scale-to-zero hay delete?

Không phải environment idle nào cũng nên bị xóa. Có thể giảm chi phí bằng các mức can thiệp khác nhau.

| Hành động | Khi phù hợp | Điều cần chú ý |
| --- | --- | --- |
| **Notify only** | Shared staging, resource chưa rõ purpose. | Không thay đổi runtime. |
| **Scale down** | Stateless workloads có thể khởi động lại. | Minimum replicas, SLO, cold start. |
| **Scale to zero** | Preview/job không cần luôn online. | Event triggers, startup dependencies, persistent resources. |
| **Sleep/suspend** | Sandbox hỗ trợ pause/resume. | DB connections, lease, state consistency và resume time. |
| **Detach** | Gỡ consumer/route khỏi shared service. | Shared resource vẫn còn owner khác. |
| **Snapshot and delete** | Stateful preview có dữ liệu cần giữ ngắn hạn. | Snapshot classification, access, TTL và restore test. |
| **Full decommission** | Mục đích kết thúc, không có retention/hold. | Dependency order và verified cleanup. |

Một policy có thể áp dụng theo **resource class**, không chỉ environment class. Ví dụ scale deployment về zero nhưng giữ DB trong grace period; sau đó xóa DB nếu owner không claim.

## 15. Cloud resource inventory và tag hygiene

Tag giúp tìm resource, nhưng tag không phải nguồn duy nhất của ownership. Người dùng có thể sửa tag, provider có resource không hỗ trợ tag hoặc tags bị mất khi clone.

### Metadata/tag gợi ý

- platform.service-id
- platform.environment-id
- platform.incarnation-id
- platform.owner-team
- platform.purpose
- platform.lifecycle-class
- platform.created-at
- platform.expires-at
- platform.cost-center
- platform.managed-by

Tránh ghi PII, secrets, token, customer data hoặc chi tiết incident nhạy cảm vào tag. Tag values cần có format, giới hạn độ dài và chuẩn hóa.

### Reconcile nhiều nguồn

So sánh:

- Environment registry và resource bindings.
- IaC state và provider inventory.
- Cloud tags/labels.
- Kubernetes objects và controller ownership metadata.
- Billing exports và cost allocation.
- IAM grants, secret references và network resources.

Nếu resource xuất hiện ở provider nhưng không có owner binding, gắn **orphan candidate** để điều tra. Không xóa ngay chỉ vì tag thiếu hoặc không đúng chuẩn.

## 16. Kubernetes: namespace cleanup và tài nguyên ngoài cluster

Kubernetes namespace deletion không đảm bảo mọi resource ngoài cluster được thu hồi.

Những thành phần cần kiểm tra:

- Deployments, StatefulSets, Jobs, CronJobs, Pods và Services.
- PVC/PV và storage snapshots.
- LoadBalancer services, ingress, Gateway API resources.
- ExternalDNS records, certificates và secret references.
- Cloud-managed databases, buckets, queues và IP addresses.
- IAM roles/service accounts/workload identity bindings.
- Operators/controllers có thể tạo external resources.

### Finalizers và deletion lifecycle

Một custom resource có finalizer có thể chờ controller cleanup external resource trước khi bị xóa. Nếu controller chết hoặc provider API lỗi, object có thể ở trạng thái Terminating lâu dài.

Không xóa finalizer thủ công chỉ để namespace biến mất nếu chưa hiểu resource nào đang được bảo vệ. Cần runbook xác định:

1. Controller owner và finalizer semantics.
2. External resource IDs đã tạo.
3. Cleanup action có idempotent không.
4. Resource đã xóa ở provider chưa.
5. Có thể retry hoặc cần escalation.

**Một namespace Terminating không phải bằng chứng tài nguyên đã được xóa**, và việc bỏ finalizer không thay thế cleanup.

## 17. Database, storage và queue: kiểm tra state trước khi xóa

### Database

- Có active connections hoặc scheduled jobs không?
- Có replication, backup, snapshot hay retention hold?
- Database dedicated hay dùng chung server/schema?
- Ai là data owner và ai có deletion authority?
- Có cần export/retain evidence theo policy không?
- Quota/cost chỉ release sau khi provider xác nhận trạng thái?

### Object storage

- Có object versions, lifecycle rules, replication hoặc legal holds?
- Có export/test reports cần retention?
- Có bucket policy cho phép team khác truy cập?
- Xóa object có thực sự xóa mọi version/replica theo semantics provider không?

### Queue/event systems

- Producer nào còn publish?
- Consumer nào còn subscribe?
- Backlog, DLQ, offsets và replay window cần xử lý thế nào?
- Topic dedicated hay shared?
- Message payload có data classification và retention riêng không?

### Cache/search

- Cache có thể rebuild hay chứa session/business state?
- Index có consumer khác hoặc alias trỏ tới không?
- Keys/namespaces có thể xóa riêng an toàn không?

Không dùng một thao tác delete chung cho mọi stateful resources. Mỗi loại cần contract và verification phù hợp.

## 18. IAM, secrets và network resources cũng có thể orphan

Những resource ít được nhìn thấy trên dashboard nhưng tạo rủi ro lâu dài:

- Cloud roles/policies và service principals.
- Access keys, OAuth clients, tokens và certificates.
- DNS records, firewall/security group rules và private endpoints.
- CI credentials, deploy keys và registry permissions.
- Secret manager entries, KMS grants và key aliases.
- Webhook endpoints và external provider accounts.

### Quy trình thu hồi quyền

1. Xác định identity và tất cả workloads/consumers sử dụng.
2. Xác minh environment incarnation và owner.
3. Dừng hoặc chuyển workload hợp lệ.
4. Thu hồi grants, tokens, certificates và sessions.
5. Kiểm tra credential cũ thực sự không còn hiệu lực.
6. Gỡ network rules, endpoints và DNS liên quan.
7. Giữ audit metadata theo policy, không giữ plaintext secret.

Không xóa một role chỉ vì tên chứa environment ID; có thể role được chia sẻ hoặc được resource khác dùng. **Provider identity và trust relationships** mới là căn cứ.

## 19. Ownerless environment: quy trình xử lý theo rủi ro

Khi owner không còn hợp lệ, hệ thống nên chuyển trạng thái thành **OwnerlessCandidate** và khởi động quy trình.

### Các bước

1. Kiểm tra team directory, service catalog và lịch sử ownership.
2. Tìm service owner, repository CODEOWNERS/team, cost center và on-call owner.
3. Kiểm tra traffic, deployment, data classification, resource graph và retention.
4. Thông báo tới những bên có thể nhận ownership.
5. Tạm hạn chế hành động rủi ro cao như mở rộng quyền hoặc cấp dữ liệu mới nếu policy yêu cầu.
6. Cho phép claim/transfer với approval phù hợp.
7. Nếu không ai nhận, escalation tới platform governance/cost/data owner.
8. Quyết định retain, sleep, transfer hoặc decommission theo evidence.

### Không giả định người tạo là owner mãi mãi

Creator có thể đã rời công ty hoặc không còn làm việc với service. Owner nên là **team identity có trách nhiệm**, còn creator là metadata lịch sử. Có thể lưu createdBy và ownerTeamId riêng.

## 20. Orphan detection và confidence scoring

Có thể xếp hạng orphan candidates bằng nhiều tín hiệu, nhưng điểm số chỉ giúp ưu tiên điều tra; không thay thế authorization.

Ví dụ các yếu tố:

- Không có owner trong registry.
- Không có active deployment binding.
- Không có consumer trong dependency graph.
- Resource không xuất hiện trong IaC state hoặc ownership inventory.
- Expiry đã qua và không có valid renewal.
- Telemetry đầy đủ nhưng không có activity trong cửa sổ phù hợp.
- Cost phát sinh nhưng không có cost center.

### Ví dụ phân loại

| Tín hiệu | Confidence về orphan | Hành động |
| --- | --- | --- |
| Owner thiếu, telemetry stale, provider inventory còn resource | Thấp | Điều tra; không xóa. |
| Owner team đã giải thể, resource có traffic | Không thể coi là orphan an toàn | Escalate/transfer gấp. |
| PR đóng, lease hết, resource dedicated, không có consumers, owner xác nhận | Cao | Decommission theo policy. |
| Namespace mất nhưng DB/bucket còn binding tới service khác | Không phải orphan | Giữ resource; gỡ đúng binding. |
| Không tag, không registry entry, nhưng database có dữ liệu | Rủi ro cao | Data owner/provider investigation. |

**Không có owner và không có traffic** vẫn không chứng minh được quyền xóa dữ liệu. Cần classification, retention và deletion authority.

## 21. Automation controller: an toàn, idempotent và có fencing

Lifecycle controller có thể tự động phát hiện, thông báo, gia hạn, sleep và cleanup. Nhưng nó cũng là thành phần có quyền phá hủy nếu thiết kế sai.

### Các invariant nên giữ

1. Mọi hành động gắn với environmentId và incarnationId.
2. Cleanup chỉ tác động resource có ownership binding được xác minh.
3. Shared resource chỉ gỡ consumer/binding theo authority.
4. Mỗi workflow có idempotency key và request generation.
5. Worker cũ không được xóa resource thuộc generation mới.
6. Có dry-run/plan cho thao tác destructive hoặc rủi ro cao.
7. Partial failure có thể retry mà không tạo thêm side effects.
8. Provider state được kiểm tra trước khi báo Deleted hoặc release quota.
9. Retention/legal/incident holds được đánh giá trước delete.
10. Mọi quyết định đều có audit và support path.

### Race condition minh họa

Preview orders-pr-217 hết TTL. Cleanup worker bắt đầu xóa namespace. Cùng lúc developer push commit mới và tạo incarnation run-05. Nếu cleanup chỉ tìm resource theo tên namespace, worker cũ có thể xóa workload mới. Dùng **incarnation IDs, generation/fencing token và resource IDs** để worker cũ chỉ tác động tài nguyên của run cũ.

## 22. Quy trình decommission có dry-run và approval

Với resource rủi ro thấp, policy có thể cho phép cleanup tự động sau grace period. Với database, production-derived data, shared resources hoặc resource ownerless, cần kiểm tra sâu hơn.

### Một plan trước khi xóa

~~~text
Environment: orders-pr-217
Incarnation: run-04
Owner: team-checkout
Reason: PR closed; lease expired

Planned actions:
  delete: namespace/orders-pr-217
  delete: database/orders-pr-217-test
  delete: bucket/orders-pr-217-artifacts
  revoke: identity/orders-pr-217-workload
  revoke: secret-binding/orders-pr-217
  remove: dns/orders-pr-217.preview.example
  detach-only: shared-broker/orders-events-consumer
  retain-until: test-report-217 (retention policy)

Checks:
  owner-claim: none after grace period
  active-consumers: none for dedicated resources
  data-hold: false
  shared-resource-delete: prohibited
~~~

Đây là plan minh họa. Thực tế cần resource IDs từ provider, không dùng tên hiển thị làm định danh cuối cùng. Nếu owner claim, data hold hoặc consumer state không xác minh được, plan phải dừng hoặc chuyển review.

### Approval theo risk tier

| Tier | Ví dụ | Quyết định |
| --- | --- | --- |
| **Low** | Ephemeral stateless preview, synthetic data, dedicated resources. | Auto cleanup sau thông báo/grace theo policy. |
| **Medium** | Team integration với test DB và artifacts. | Owner claim/renew hoặc owner approval trước delete. |
| **High** | Production-derived data, shared resources, long-lived staging. | Data/resource owner review và verified plan. |
| **Critical** | Production hoặc resource có legal/incident hold. | Quy trình change/incident/governance riêng; không áp idle auto-delete. |

## 23. Reconciliation giữa registry, IaC và cloud inventory

Không một nguồn nào nhìn thấy mọi thứ:

- Registry biết owner, purpose, lease và lifecycle.
- IaC state biết resources mà module đang quản lý.
- Cloud provider biết resource thực tế và trạng thái billing.
- Kubernetes biết workloads và objects trong cluster.
- IAM/secret manager biết grants, credentials và identities.
- Monitoring biết activity theo cửa sổ quan sát.
- Billing biết chi phí được ghi nhận với độ trễ nhất định.

Một reconciler cần đối chiếu theo provider IDs và timestamps:

~~~mermaid
flowchart LR
    REG["Environment registry"]
    IAC["IaC state / bindings"]
    CLOUD["Cloud + Kubernetes inventory"]
    IAM["IAM / secret inventory"]
    MET["Activity / monitoring"]
    BILL["Cost / billing"]
    COMP["Correlate IDs, owner, generation, freshness"]
    CLASS{"Classify candidate"}
    CLAIM["Ownerless / orphan / stale queue"]
    HOLD["Hold / unknown / investigate"]
    PLAN["Verified decommission plan"]
    REG --> COMP
    IAC --> COMP
    CLOUD --> COMP
    IAM --> COMP
    MET --> COMP
    BILL --> COMP
    COMP --> CLASS
    CLASS -->|"evidence sufficient"| CLAIM --> PLAN
    CLASS -->|"missing or conflicting evidence"| HOLD
~~~

### Event-driven và periodic reconciliation

Events giúp phản ứng nhanh khi PR đóng, lease hết hoặc owner chuyển team. Periodic scans phát hiện event bị mất, resource không có registry entry và grants còn sót. Cần cả hai.

**Event có thể trùng, đến muộn hoặc sai thứ tự.** Dùng event ID, generation, source timestamps và idempotent updates; không dùng last event received wins cho destructive state.

## 24. Xử lý partial failures và cleanup stuck

Một cleanup có thể thành công một phần:

- Namespace đã xóa nhưng database provider trả timeout.
- IAM grant đã revoke nhưng token/session cũ còn hiệu lực đến expiry.
- DNS đã gỡ nhưng load balancer vẫn tồn tại.
- Bucket objects đã xóa nhưng versioned objects/snapshots còn.
- Resource provider xóa thành công nhưng catalog chưa nhận event.

### Trạng thái cần biểu diễn

| Trạng thái | Ý nghĩa |
| --- | --- |
| Decommissioning | Workflow đang chạy. |
| CleanupPending | Chờ provider/consumer action. |
| CleanupFailed | Có bước lỗi hoặc tài nguyên còn tồn tại. |
| Retained | Có chủ đích giữ resource/data theo policy. |
| Deleted | Đã xác minh mọi hành động bắt buộc hoàn tất. |
| Unknown | Không thể xác minh do nguồn/provider không khả dụng. |

Không đánh dấu Deleted chỉ vì API trả 202 Accepted. Retry phải idempotent, có backoff, giới hạn và escalation. Nếu provider API lỗi kéo dài, tạo ticket/alert cho owner phù hợp thay vì lặp vô hạn.

## 25. FinOps: chi phí phải gắn với owner và purpose

Một môi trường không được sử dụng có thể tạo chi phí trực tiếp và gián tiếp. FinOps cần kết nối **resource inventory → environment → service/team → cost center**.

### Các chỉ số chi phí

- Cost theo environment class và team.
- Cost theo preview/temporary environment.
- Cost của idle candidates.
- Cost của retained snapshots, disks và logs.
- Chi phí shared resources được phân bổ theo usage hoặc allocation model.
- Chi phí không xác định owner/cost center.
- Estimated savings và actual savings sau cleanup.

### Tránh hiểu nhầm billing

Billing data có thể đến trễ; một resource vừa xóa vẫn xuất hiện trong báo cáo kỳ hiện tại. Không dùng chi phí bằng 0 làm bằng chứng resource đã xóa. **Provider inventory và billing là hai nguồn bổ sung**: một nguồn cho biết tồn tại, nguồn kia cho biết chi phí ghi nhận.

### Ví dụ ước lượng chi phí idle

Giả sử một preview giữ database và load balancer với tổng chi phí ước tính 18 USD/ngày. Nếu 20 preview không còn mục đích tồn tại thêm 10 ngày:

\[
\text{Potential avoidable cost}
=20\times18\times10=3{,}600\text{ USD}
\]

Đây là phép tính minh họa, chưa tính shared cost, billing lag, snapshot retention hoặc chi phí cleanup. Chỉ ghi nhận saving thực tế sau khi đối chiếu hóa đơn và xác nhận resource đã được thu hồi.

## 26. Security: idle resources vẫn là bề mặt tấn công

Một môi trường không traffic vẫn có thể:

- Giữ public endpoint hoặc firewall rule cũ.
- Chứa vulnerable image, runtime hoặc database engine.
- Giữ secrets và access keys chưa rotate/revoke.
- Có IAM role có thể bị impersonate.
- Chứa dữ liệu production-derived chưa hết retention.
- Dùng certificate hoặc DNS record đã lỗi thời.
- Bị bỏ qua bởi patching/vulnerability management vì không có owner.

### Xử lý theo mức rủi ro

1. Xác định environment/resource owner và classification.
2. Kiểm tra public exposure, IAM grants, secret references và vulnerability status.
3. Nếu không cần hoạt động, cân nhắc **disable ingress/egress hoặc sleep** theo policy trong khi chờ claim.
4. Revoke credential không còn cần, nhưng xác minh dependencies trước.
5. Không xóa data/backup trước khi retention và owner được đánh giá.
6. Đưa resource ownerless vào queue có SLA và escalation.
7. Ghi evidence và thông báo bên chịu trách nhiệm.

Không phải mọi idle resource đều cần khóa mạng ngay: một staging environment theo lịch có thể cần giữ hoạt động. Hành động phải dựa trên purpose và threat model, không chỉ một threshold chung.

## 27. Retention hold và ngoại lệ

Một môi trường có thể phải giữ lại dù đã idle:

- Incident investigation.
- Legal hold hoặc yêu cầu bảo toàn bằng chứng.
- Release certification/audit.
- Long-running performance experiment.
- Migration validation cần tái hiện kết quả.
- Data owner yêu cầu giữ snapshot trong retention window.

### Exception record cần có

| Trường | Nội dung |
| --- | --- |
| Exception ID | Định danh duy nhất. |
| Owner/approver | Người/team chịu trách nhiệm và người duyệt. |
| Environment/resource scope | Chính xác đối tượng được giữ. |
| Reason/purpose | Lý do và công việc liên quan. |
| Data/security classification | Mức bảo vệ cần áp dụng. |
| Approved until | Ngày review/hết hạn. |
| Cost center/budget | Ai chịu chi phí. |
| Access/retention controls | Ai được truy cập, dữ liệu nào được giữ. |
| Exit criteria | Điều kiện kết thúc hold và decommission. |

Exception không nên trở thành một checkbox never delete. Cần ngày review, owner và điều kiện kết thúc. Khi hết hạn, hệ thống phải đánh giá lại.

## 28. Service catalog và trạng thái lifecycle có thể hành động

Service catalog nên trả lời nhanh:

- Environment này thuộc service/team nào?
- Ai đang chịu trách nhiệm và có thể claim?
- Purpose, class, TTL, last activity và data classification là gì?
- Resource graph gồm những gì; tài nguyên nào shared/dedicated?
- Có hold/exception/incident nào không?
- Vì sao nó được đánh dấu idle/orphan/ownerless?
- Khi nào hành động tiếp theo diễn ra và ai có thể quyết định?

### Ví dụ current view

~~~text
Environment: orders-pr-217
Service: orders-api
Owner: team-checkout
Class: testing / preview
Incarnation: run-04
Purpose: review PR #217
Last verified activity: 2026-12-01 09:00 UTC
Lease expires: 2026-12-02 09:00 UTC
Lifecycle: Expiring / grace period
Data: synthetic / orders-fixtures-v4
Resources:
  dedicated: namespace, test DB, bucket, DNS
  shared: messaging cluster (consumer binding only)
Security: test identity active; no production binding
Cost estimate: provider inventory + billing link
Next action: claim, renew, transfer or decommission
Runbook: environment lifecycle / cleanup
~~~

Đây là ví dụ hiển thị, không phải dữ liệu môi trường thật. UI cần có links tới nguồn có thẩm quyền và freshness timestamps. Không hiển thị secrets hoặc dữ liệu nhạy cảm trong card.

### Reason codes quan trọng

- OWNER_NOT_FOUND
- LEASE_EXPIRED
- IDLE_THRESHOLD_REACHED
- RESOURCE_BINDING_MISSING
- RETENTION_HOLD_ACTIVE
- ACTIVE_CONSUMER_FOUND
- TELEMETRY_STALE
- CLEANUP_PROVIDER_ERROR

Reason code giúp developer hiểu vì sao hệ thống đưa ra quyết định và cách khắc phục.

## 29. API contract cho lifecycle

Self-service API có thể cung cấp các hành động:

| Hành động | Ý nghĩa | Kiểm tra bắt buộc |
| --- | --- | --- |
| claim | Nhận ownership hoặc xác nhận owner hiện tại. | Actor có authority với service/team không? |
| transfer | Chuyển owner team/resource. | New owner accept, data/cost/support transfer. |
| renew | Gia hạn lease. | Purpose, max lifetime, quota, holds. |
| sleep | Tạm dừng/scale down. | Workload type, data consistency, resume contract. |
| decommission | Yêu cầu kết thúc environment. | Owner, dependency graph, retention, approvals. |
| hold | Giữ lại theo incident/legal/business need. | Approver, reason, expiry/review date. |
| reconcile | Đối soát desired/observed inventory. | Source authority và scope. |

### Ví dụ response

~~~json
{
  "requestId": "lifecycle-req-217",
  "environmentId": "orders-pr-217",
  "incarnationId": "run-04",
  "action": "decommission",
  "status": "accepted",
  "conditions": [
    {"type": "OwnerVerified", "status": "True"},
    {"type": "RetentionChecked", "status": "True"},
    {"type": "SharedResourcesProtected", "status": "True"},
    {"type": "ProviderCleanup", "status": "Unknown"}
  ],
  "statusUrl": "https://platform.example.org/lifecycle/lifecycle-req-217"
}
~~~

Response chỉ cho biết request được nhận và một số điều kiện. Chỉ khi provider cleanup được xác minh mới có thể báo Deleted. API cần idempotency key, generation và reason code để xử lý retry.

## 30. Runbook xử lý orphan/ownerless environment

Một runbook vận hành nên có trình tự đủ rõ để người trực không tự suy đoán.

### Khi phát hiện

1. Mở environment/resource record và xác nhận IDs, incarnation, provider scope.
2. Kiểm tra owner/team directory, service registry, repository và cost center.
3. Xem last activity cùng nguồn/timestamp; xác minh telemetry có đầy đủ không.
4. Kiểm tra deployments, consumers, DB connections, jobs và network routes.
5. Xác định data classification, backup, retention và holds.
6. Đánh giá public exposure, IAM grants, secrets và vulnerability status.
7. Chọn claim/transfer, notify, sleep, retain hoặc decommission.
8. Nếu xóa, tạo plan/dry-run và xác nhận deletion authority.
9. Chạy cleanup theo từng resource class, kiểm tra partial failures.
10. Đối soát cloud/IAM/DNS/billing và cập nhật catalog/audit.

### Khi chưa xác định được owner

- Không cấp thêm quyền hoặc mở rộng exposure theo mặc định.
- Không xóa stateful data chỉ dựa trên inactivity.
- Gửi escalation tới service owner, cost owner, data owner hoặc platform governance.
- Nếu có security risk rõ, áp dụng containment có kiểm soát và thông báo incident/security.
- Ghi rõ ai chịu trách nhiệm quyết định tiếp theo và thời hạn.

### Khi cleanup thất bại

Giữ trạng thái CleanupFailed hoặc Unknown, lưu resource IDs và lỗi provider, cảnh báo owner/operator, retry theo backoff và không release quota cho resource chưa được xác minh đã thu hồi.

## 31. Đo hiệu quả lifecycle và developer experience

Một lifecycle capability hiệu quả cần giảm chi phí và rủi ro nhưng không khiến developer mất môi trường đang cần.

| Nhóm | Metric | Cách diễn giải |
| --- | --- | --- |
| **Ownership coverage** | Tỷ lệ environments/resources có owner hợp lệ. | Phân biệt owner team và creator. |
| **Ownerless age** | Thời gian từ khi phát hiện đến khi claim/transfer/decommission. | Theo dõi escalation SLA. |
| **Idle cost** | Chi phí của idle candidates theo thời gian. | Dùng billing + inventory, lưu ý billing lag. |
| **Orphan resource count** | Resource provider không có binding/owner hợp lệ. | Phân nhóm unknown và verified orphan. |
| **Expiry compliance** | Tỷ lệ preview kết thúc trong TTL/grace policy. | Không tính retained exceptions là lỗi nếu hợp lệ. |
| **Cleanup completeness** | Tỷ lệ cleanup xác minh data, IAM, DNS và resources. | Theo provider state. |
| **Cleanup failure rate** | Tỷ lệ workflow gặp partial/provider failures. | Theo resource class và provider. |
| **Unintended deletion** | Số sự kiện xóa nhầm active/shared/retained resources. | Mục tiêu là bằng 0; phân tích near misses. |
| **Access revocation latency** | Thời gian từ expiry tới khi grants thực sự bị revoke. | Kiểm tra provider, session/token behavior. |
| **Cost attribution coverage** | Tỷ lệ spend gắn environment/team/cost center. | Giảm chi phí không xác định owner. |
| **Developer interruption rate** | Số lần môi trường cần thiết bị sleep/delete ngoài dự kiến. | Đo false positive và chất lượng idle model. |
| **Lifecycle task success** | Tỷ lệ claim/renew/transfer/delete tự phục vụ hoàn tất. | Đo số ticket/manual intervention. |

### Đừng chỉ tối ưu số môi trường bị xóa

Xóa nhiều resource không tự chứng minh FinOps tốt. Có thể hệ thống đã xóa nhầm staging, xóa snapshot cần giữ hoặc khiến developer phải tạo lại nhiều lần. Cần kết hợp **actual savings, cleanup correctness, unintended deletion và DX**.

## 32. Lộ trình triển khai capability trong IDP

### Giai đoạn 1 — Inventory và ownership

- Chuẩn hóa service/environment/resource IDs.
- Gắn owner team, purpose, class, cost center và data classification.
- Kết nối registry với cloud/Kubernetes/IAM inventory.
- Phân loại shared, dedicated, externally-managed và retained resources.

### Giai đoạn 2 — Lease và notification

- Đưa TTL/lease vào preview templates.
- Hiển thị last activity và freshness.
- Gửi thông báo trước expiry.
- Xây claim/renew/transfer flow với owner verification.

### Giai đoạn 3 — Safe lifecycle actions

- Thêm sleep/scale-to-zero cho resource class phù hợp.
- Xây decommission plan/dry-run.
- Kiểm tra dependency graph, data retention và deletion authority.
- Có idempotency, generation fencing và partial-failure status.

### Giai đoạn 4 — Reconciliation và orphan detection

- So sánh registry, IaC, provider inventory, IAM và billing.
- Phân loại unknown/orphan candidates bằng confidence và evidence.
- Tạo queue/alerts cho ownerless resources.
- Đo cost attribution và cleanup completeness.

### Giai đoạn 5 — Mở rộng policy và FinOps

- Thêm risk tiers, retention holds và approval workflows.
- Tự động cleanup các preview low-risk đã hết grace.
- Đối soát shared resources, snapshots, secrets, DNS và quota.
- Pilot với developer teams và điều chỉnh idle thresholds.

~~~mermaid
flowchart LR
    INV["Inventory + stable IDs"]
    OWN["Owner, purpose, data and cost metadata"]
    LEASE["TTL / lease / idle signals"]
    CLAIM["Notify + claim / transfer / renew"]
    PLAN["Dependency + retention + risk assessment"]
    CLEAN["Safe decommission + verification"]
    MET["FinOps, security and DX metrics"]
    INV --> OWN --> LEASE --> CLAIM --> PLAN --> CLEAN --> MET
    MET -. "tune policies and thresholds" .-> LEASE
~~~

## 33. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách xử lý |
| --- | --- | --- |
| **Xóa ngay khi CPU thấp.** | Dừng batch/scheduled/staging environments. | Activity model theo workload và grace period. |
| **Không có owner team.** | Không ai chịu trách nhiệm cost, data và lifecycle. | Owner team bắt buộc, transfer workflow. |
| **Creator là owner vĩnh viễn.** | Owner đã rời tổ chức nhưng tài nguyên vẫn tồn tại. | Tách createdBy và ownerTeamId. |
| **Chỉ xóa namespace.** | DB, bucket, IAM, DNS và snapshots còn. | Resource graph và provider verification. |
| **Xóa shared resource theo một environment.** | Phá consumer khác. | Gỡ binding; xóa resource chỉ theo owner authority. |
| **Dùng thiếu telemetry làm tín hiệu idle.** | Xóa môi trường đang hoạt động. | Stale/Unknown state và kiểm tra nguồn. |
| **Gia hạn vô hạn bằng một nút.** | Preview biến thành resource lâu dài. | Maximum lifetime, purpose review và exception. |
| **Không có grace/notification.** | Developer mất môi trường cần thiết. | Notice, claim, escalation và support link. |
| **Giữ snapshot vô hạn để tránh quyết định.** | Chi phí và dữ liệu nhạy cảm tích tụ. | Retention owner, expiry và review. |
| **Xóa IAM role theo tên.** | Có thể làm hỏng workloads khác. | Provider IDs, trust graph và consumer checks. |
| **Cleanup success dựa vào HTTP 202.** | Resource vẫn còn ở provider. | Observed deletion và reconciliation. |
| **Last event received wins.** | Event cũ có thể xóa incarnation mới. | Generation/fencing và idempotency. |
| **Không phân bổ shared costs.** | Team không nhìn thấy cost thật. | Allocation model và cost attribution. |
| **Đo số lượng resource đã xóa.** | Khuyến khích cleanup quá mức. | Actual savings + correctness + DX. |
| **Ownerless nghĩa là delete ngay.** | Mất dữ liệu hoặc phá dịch vụ còn hoạt động. | Escalation, retention và deletion authority. |

## 34. Bài tập tình huống: dọn môi trường checkout bị bỏ quên

Một công ty có tám nhóm backend và IDP cấp môi trường theo template. Team checkout từng tạo orders-staging, orders-pr-217 và một sandbox kiểm thử database. Sáu tuần sau:

- Người tạo preview đã chuyển sang team khác; service catalog vẫn ghi email cá nhân đó làm owner.
- PR #217 đã đóng nhưng namespace, managed PostgreSQL, bucket và public DNS vẫn tồn tại.
- Database có dữ liệu được seed từ production, chỉ đổi tên và email.
- Queue broker được dùng chung với ba services khác; một consumer vẫn hoạt động.
- IAM role của preview có quyền đọc secret trong account production.
- Logs và test reports được giữ vô thời hạn.
- Monitoring không có metrics trong 10 ngày do exporter lỗi.
- Billing cho thấy 240 USD trong tháng nhưng chưa phân bổ cost center.
- Owner team cũ đã giải thể; không có ai nhận trách nhiệm.
- Một cleanup job cũ đang retry và chỉ tìm resource theo tên namespace.

### Nhiệm vụ

1. Phân loại từng environment/resource thành idle, stale, orphan candidate, ownerless, retained hoặc active.
2. Xác định bằng chứng còn thiếu và lý do không thể dùng metrics vắng mặt để kết luận idle.
3. Tìm owner mới qua service registry, repository/team ownership, cost center và resource owners.
4. Thiết kế notification, claim, transfer và escalation workflow.
5. Phân loại database data, logs, reports, snapshots và retention holds.
6. Đánh giá production secret access và containment cần thiết.
7. Lập dependency graph cho queue broker, consumer và preview topic; xác định phần nào chỉ gỡ binding.
8. Tạo decommission plan với resource IDs, generation fencing, dry-run và approval.
9. Xử lý IAM, DNS, DB, bucket, namespace, logs và cost attribution.
10. Sửa cleanup job để không tác động incarnation mới và xử lý partial failures.
11. Định nghĩa trạng thái cuối cùng nếu database còn retention hold hoặc provider API không xác minh được deletion.
12. Chọn metrics để đánh giá actual savings, ownership coverage, cleanup correctness, revocation và developer interruption.

### Một hướng giải quyết tham khảo

Trước tiên đánh dấu environment là **OwnerlessCandidate/UnknownActivity**, vì exporter lỗi nên 10 ngày không metrics không phải bằng chứng idle. Tra service/team registry và resource inventory để tìm owner mới; escalation tới data owner/cost owner nếu team cũ giải thể. Kiểm tra production-secret grant và hạn chế/revoke quyền theo incident/security process. Với database production-derived, đánh giá classification, owner, retention và các bản sao trước khi xóa. Giữ shared broker, chỉ gỡ consumer/topic riêng khi xác nhận không còn consumer. Cleanup dùng provider resource IDs và incarnation ID, không dựa tên namespace; xóa dedicated preview resources theo plan và verify từng bước. Logs/reports được xử lý theo retention có owner/expiry. Catalog cập nhật trạng thái Retained/Deleted/CleanupFailed theo bằng chứng, billing được đối soát sau độ trễ.

**Không được kết luận database có thể xóa chỉ vì PR đã đóng.** Dữ liệu, shared dependencies, quyền và ownership có lifecycle riêng.

## 35. Checklist vận hành

### Ownership và inventory

- [ ] Mỗi environment có owner team, purpose, service ID, environment ID và incarnation ID.
- [ ] Tách creator khỏi owner; có transfer/claim khi team hoặc người thay đổi.
- [ ] Resource inventory chứa provider IDs, account/region/tenant, owner, consumers và lifecycle class.
- [ ] Phân biệt dedicated, shared, externally-managed, retained và unknown resources.
- [ ] Có cost center/billing attribution và support runbook.

### Idle và expiry

- [ ] Idle definition theo workload type và telemetry freshness.
- [ ] TTL, lease, grace period, maximum lifetime và retention tách biệt.
- [ ] Notification có owner, lý do, thời điểm, tác động và hành động.
- [ ] Renewal có purpose, quota, owner verification và maximum lifetime.
- [ ] Ownerless/unknown candidates có escalation SLA.

### Decommission và cleanup

- [ ] Dependency graph và deletion authority được xác minh.
- [ ] Data classification, backups, snapshots, legal/incident holds được kiểm tra.
- [ ] Shared resources chỉ gỡ binding/consumer, không xóa nhầm.
- [ ] IAM, secrets, certificates, DNS, network, DB, storage và logs đều có lifecycle.
- [ ] Có dry-run, idempotency, generation fencing và partial-failure handling.
- [ ] Deleted chỉ được ghi sau provider verification; quota release theo thực tế.

### Đo lường

- [ ] Ownership coverage và ownerless age.
- [ ] Idle cost, orphan candidates và cost attribution.
- [ ] Cleanup completeness/failure và unintended deletion.
- [ ] Access revocation latency và security findings.
- [ ] Developer interruption/task success và lifecycle ticket volume.

## 36. Ghi nhớ

- **Idle, stale, orphaned, ownerless, expired và abandoned là những trạng thái khác nhau.** Cần tín hiệu và hành động riêng.
- **Owner phải là team hoặc identity ổn định**, không chỉ là người tạo environment. Creator, service owner, resource owner, data owner và cost owner có thể khác nhau.
- **Resource ownership phải theo dependency graph và provider IDs.** Namespace không đại diện toàn bộ database, bucket, IAM, DNS, logs và snapshots.
- **Không có telemetry không đồng nghĩa không có activity.** Unknown/stale cần điều tra, không được biến thành idle mặc định.
- **TTL, lease, idle threshold, grace period, maximum lifetime và data retention** giải quyết các mục đích khác nhau.
- **Notification, claim, transfer và escalation** giúp developer giữ môi trường cần thiết và tránh xóa nhầm.
- **Decommission cần kiểm tra consumer, data, backup, secret, IAM, network và deletion authority.** Shared resources chỉ được gỡ binding khi một environment kết thúc.
- **Cleanup phải idempotent, có generation fencing và provider verification.** HTTP Accepted không có nghĩa resource đã xóa.
- **FinOps cần cost attribution và actual savings**, kết hợp với cleanup correctness và developer experience.
- **IDP là sản phẩm nội bộ:** tạo, vận hành và kết thúc môi trường đều cần self-service contract, guardrails, catalog, runbook và số liệu rõ ràng.

**Câu hỏi tự ôn tập:** Một preview đã hết TTL, owner cá nhân đã rời team, telemetry bị gián đoạn, database có dữ liệu production-derived, queue còn consumer khác và IAM role vẫn đọc được production secret. Hãy xây dựng **quy trình phân loại, claim/transfer, containment, retention review, notification, decommission plan, cleanup theo dependency graph và verification**. Bằng chứng nào cho phép đánh dấu Deleted, và trong trường hợp nào phải giữ trạng thái Ownerless, Retained, Unknown hoặc CleanupFailed?
