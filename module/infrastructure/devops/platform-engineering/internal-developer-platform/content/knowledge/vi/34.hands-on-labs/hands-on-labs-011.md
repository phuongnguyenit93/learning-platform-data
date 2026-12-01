# Ngừng dịch vụ rồi xác minh quyền, dữ liệu và tài nguyên đã được xử lý đúng

## Mục tiêu thực hành

Sau lab, bạn có thể:

1. Lập kế hoạch decommission một service có owner, approval, phạm vi và tiêu chí hoàn tất rõ ràng.
2. Kiểm kê service, workload, dependency, identity, secret, data store, network, backup và chi phí trước khi ngừng.
3. Phân biệt disable traffic, stop workload, revoke access, archive data, delete data và release infrastructure resource.
4. Thực hiện decommission theo thứ tự có kiểm soát, có checkpoint, có evidence và có rollback boundary.
5. Xác minh user, service account, workload identity, CI/CD token và provider role không còn quyền truy cập ngoài phạm vi được phép.
6. Xử lý dữ liệu theo retention, legal hold, backup lifecycle, export và deletion policy.
7. Phát hiện resource mồ côi, dependency còn tham chiếu, secret chưa revoke, DNS/certificate còn hiệu lực và chi phí còn phát sinh.
8. Cập nhật service catalog, ownership, lifecycle, quota, cost allocation và audit record.
9. Dùng negative tests để chứng minh quyền đã bị thu hồi và resource đã ngừng phục vụ.
10. Tạo decommission evidence package đủ để reviewer xác nhận service đã được xử lý đúng.

## 1. Tổng quan lab

Lab mô phỏng việc ngừng một service tên **catalog-demo** trong môi trường sandbox của Internal Developer Platform. Service được tạo từ golden path, có deployment, database, object storage, queue, workload identity, secret binding, DNS route, certificate, dashboard và catalog entry.

Team sở hữu quyết định ngừng service. Platform team cung cấp workflow, policy, inventory và resource cleanup automation. Data owner xác nhận retention/export/deletion. Security owner xác nhận access revocation. FinOps xác nhận chi phí và tài nguyên đã được release.

Mục tiêu của lab là hoàn thành decommission và chứng minh bốn kết quả:

- **Traffic:** không còn request mới tới service; consumer/job đã dừng theo kế hoạch.
- **Access:** user, workload, pipeline và integration không còn quyền truy cập service/resource đã ngừng.
- **Data:** dữ liệu được export/retain/delete theo policy; không xóa nhầm dữ liệu cần giữ.
- **Resources:** tài nguyên được release hoặc chuyển sang owner/lifecycle khác; không còn orphan hoặc cost ngoài dự kiến.

Lab tập trung vào quy trình và bằng chứng. Tên lệnh, endpoint và ID trong bài là ví dụ cho một lab harness giả lập. Chúng không phải CLI của một vendor cụ thể và không được chạy trên production.

> **Quy tắc an toàn:** chỉ dùng tenant/project sandbox được cấp riêng cho lab, với resource có tag LAB-ONLY và owner xác định. Không chạy lệnh xóa trên tài khoản production, shared staging hoặc resource không chứng minh được ownership.

## 2. Kịch bản và phạm vi

### 2.1. Service cần ngừng

| Thuộc tính | Giá trị giả định |
|---|---|
| Service | catalog-demo |
| Team owner | team-platform-labs |
| Environment | lab |
| Decommission request | DCM-1042 |
| Change window | 14:00–15:00 UTC |
| Data classification | Internal |
| Criticality | Non-production |
| Database | catalog-demo-db |
| Object storage | catalog-demo-assets |
| Queue | catalog-demo-events |
| Workload identity | wi-catalog-demo |
| Secret bindings | catalog-demo-db-credentials, catalog-demo-api-key |
| Route | catalog-demo.lab.example.invalid |
| Certificate | cert-catalog-demo-lab |
| Cost center | CC-PLATFORM-LABS |
| Resource tag | lab-run=DCM-1042 |

Các giá trị này là dữ liệu giả lập để thực hành. Trong hệ thống thật, lấy thông tin từ catalog, inventory, provider và approval record.

### 2.2. Những gì nằm trong scope

- Deployment và compute workload của catalog-demo.
- Service endpoint, ingress, DNS và certificate riêng của service.
- Database và object storage do service sở hữu.
- Queue/topic và consumer subscription riêng.
- Workload identity, service account, role binding và secret binding riêng.
- CI/CD deployment credential và automation schedule riêng.
- Monitoring alert/dashboard riêng của service.
- Backup/snapshot có ownership rõ ràng.
- Catalog entry, cost tag, quota reservation và audit evidence.

### 2.3. Những gì ngoài scope

Không xóa shared cluster, shared database server, shared queue broker, shared DNS zone, shared certificate authority, shared telemetry pipeline hoặc identity provider. Chỉ xóa resource riêng của service hoặc resource đã được xác nhận chuyển giao. Nếu resource dùng chung, phải gỡ binding của service và giữ resource dùng chung hoạt động.

### 2.4. Vai trò trong lab

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Khởi tạo request, xác nhận dependency, chấp nhận decommission |
| Platform operator | Chạy workflow và kiểm tra platform-owned resources |
| Data owner | Quyết định export, retention, legal hold và deletion |
| Security owner | Xác nhận identity, credential và access revocation |
| FinOps/resource owner | Xác nhận cost, quota và provider inventory |
| Reviewer | Kiểm tra evidence và xác nhận completion |

Một người có thể kiêm nhiều vai trò trong sandbox, nhưng các quyết định có rủi ro cao cần được review theo policy. Không tự phê duyệt một exception nếu policy yêu cầu approver độc lập.

## 3. Chuẩn bị môi trường thực hành

### 3.1. Prerequisites

- Quyền truy cập lab tenant/project riêng.
- Service catalog và decommission workflow sandbox.
- Resource inventory hoặc provider sandbox inventory.
- Identity/access audit viewer.
- Data export/retention test fixture.
- Cost/usage view.
- Một nơi lưu evidence có quyền truy cập giới hạn.
- Lab harness CLI hoặc mock API do người hướng dẫn cung cấp.

### 3.2. Kiểm tra context trước khi thao tác

Xác minh:
- Tenant/project đúng là sandbox.
- Environment label là lab.
- Decommission request ID là DCM-1042.
- Service owner là team-platform-labs.
- Mọi resource trong scope có tag lab-run=DCM-1042.
- Change window đang hiệu lực.
- Không có production endpoint hoặc production credential trong context.

Nếu bất kỳ điều kiện nào không đúng, dừng lab và yêu cầu người hướng dẫn sửa fixture. Không cố tiếp tục bằng cách đổi tag hoặc bỏ qua ownership check.

### 3.3. Khởi tạo lab session

Các lệnh dưới đây minh họa cú pháp của harness giả lập:

~~~bash
idpctl lab context show
idpctl lab request show DCM-1042
idpctl lab service show catalog-demo
idpctl lab safety verify --request DCM-1042
~~~

Kết quả mong đợi:
- Context trỏ tới sandbox.
- Request ở trạng thái APPROVED_FOR_LAB.
- Service owner khớp team-platform-labs.
- Safety verification trả PASS.
- Không có resource ngoài tag scope.

Nếu harness chưa được cài, dùng portal/API giả lập do instructor cung cấp và ghi lại request ID, timestamp cùng kết quả kiểm tra tương đương. Không thay bằng lệnh cloud provider thật.

### 3.4. Khai báo biến lab

~~~bash
export LAB_REQUEST_ID="DCM-1042"
export LAB_SERVICE="catalog-demo"
export LAB_ENV="lab"
export LAB_OWNER="team-platform-labs"
export LAB_TAG="lab-run=DCM-1042"
~~~

Các biến chỉ phục vụ ví dụ trong sandbox shell. Xác nhận giá trị trước mỗi thao tác có side effect.

## 4. Hiểu lifecycle decommission

Một service không nên chuyển thẳng từ RUNNING sang DELETED. Lifecycle cần những trạng thái có thể quan sát và kiểm tra:

| State | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| ACTIVE | Service đang hoạt động | Có request decommission hợp lệ |
| DECOMMISSION_REQUESTED | Request được ghi nhận | Owner và scope được xác minh |
| APPROVED | Approval và change window hợp lệ | Dependency/data review hoàn tất |
| FROZEN | Không nhận thay đổi mới | Deployment/config mutation bị khóa |
| DRAINING | Ngừng traffic và background work | In-flight work được xử lý |
| DATA_PROTECTED | Export/retention/hold đã xác nhận | Data owner ký xác nhận |
| ACCESS_REVOKED | Identity/secret/role đã thu hồi | Negative access tests PASS |
| RESOURCES_RELEASED | Resource trong scope đã cleanup | Provider inventory được đối chiếu |
| VERIFIED | Các assertion cuối cùng đều PASS | Evidence package đầy đủ |
| ARCHIVED | Catalog và audit được lưu theo policy | Reviewer chấp thuận |
| FAILED_REQUIRES_REVIEW | Có bước lỗi hoặc kết quả không rõ | Owner xử lý exception |

Trạng thái có thể khác theo platform, nhưng cần phân biệt các bước irreversible. Chỉ chuyển VERIFIED khi traffic, access, data, resource và audit assertions đã được chứng minh.

~~~mermaid
flowchart TD
    A["ACTIVE"] --> B["REQUESTED"]
    B --> C["APPROVED"]
    C --> D["FROZEN"]
    D --> E["DRAINING"]
    E --> F["DATA_PROTECTED"]
    F --> G["ACCESS_REVOKED"]
    G --> H["RESOURCES_RELEASED"]
    H --> I["VERIFIED"]
    I --> J["ARCHIVED"]
    E --> X["FAILED_REQUIRES_REVIEW"]
    F --> X
    G --> X
    H --> X
~~~

## 5. Bước 1 — Tạo request và xác minh ownership

### 5.1. Xem catalog entry

Đọc service record và kiểm tra:
- Owner team.
- Technical contact.
- Business/service purpose.
- Criticality và data classification.
- Repository và deployment pipeline.
- Environments.
- Dependencies.
- Runtime/provider resource references.
- SLO, dashboard và runbook.
- Cost center/budget.
- Lifecycle state.

~~~bash
idpctl catalog service get catalog-demo --environment lab
~~~

### 5.2. Tạo decommission request

~~~bash
idpctl decommission request create \
  --service catalog-demo \
  --environment lab \
  --request-id DCM-1042 \
  --reason "Lab exercise: verify safe service retirement"
~~~

Nếu request đã tồn tại, đọc lại request thay vì tạo request khác. Request ID là logical operation identity; gửi lặp không được tạo nhiều workflow cleanup.

### 5.3. Xác minh requester có quyền

Kiểm tra requester có thể yêu cầu decommission service theo policy:
- Là member/authorized delegate của owning team.
- Có quyền trên service và environment.
- Không dùng quyền read-only để khởi chạy destructive workflow.
- Không có owner transfer đang chờ.
- Service không bị legal hold hoặc incident freeze.

~~~bash
idpctl decommission request authorize DCM-1042 --explain
~~~

Kết quả cần ghi: principal, team, policy decision ID, decision time và allowed scope. Nếu deny, không bypass; sửa ownership/authorization qua workflow chính thức.

### 5.4. Xác minh approver và change window

Request cần:
- Lý do và ngày ngừng.
- Owner xác nhận không còn consumer cần service.
- Data owner xác nhận data disposition.
- Security xác nhận access revocation plan.
- Approval theo criticality.
- Change window và rollback contact.

Trong lab, instructor hoặc reviewer xác nhận APPROVED_FOR_LAB. Không giả định approval chỉ vì người thực hành có quyền operator.

**Checkpoint 1:** request tồn tại, owner đúng, scope rõ và approval hợp lệ.

## 6. Bước 2 — Lập inventory và dependency graph

### 6.1. Thu thập resource inventory

~~~bash
idpctl decommission inventory DCM-1042 --include-dependencies
~~~

Phân loại từng resource:
- Dedicated: chỉ service này sử dụng.
- Shared: nhiều service cùng sử dụng.
- Transferred: chuyển owner sang service/team khác.
- Retained: giữ theo retention/legal/audit policy.
- Unknown: chưa xác định được owner hoặc usage.

Không xóa resource UNKNOWN. Chuyển sang manual review và tìm owner.

### 6.2. Inventory cần có

| Nhóm | Ví dụ | Kiểm tra |
|---|---|---|
| Compute | Deployment, pod, VM, job | Owner tag, replicas, active workloads |
| Network | Ingress, route, load balancer, IP | Consumer và shared binding |
| DNS/TLS | Record, certificate, private key reference | Scope, expiry, reuse |
| Data | Database, schema, object bucket, volume | Owner, retention, export, hold |
| Messaging | Queue, topic, subscription, DLQ | Producer/consumer và backlog |
| Identity | Service account, workload identity, roles | Principal, scope, last use |
| Secrets | Secret version, binding, token | Consumer, rotation, revocation |
| CI/CD | Pipeline, deploy key, webhook, runner config | Repo, environment, automation |
| Observability | Alert, dashboard, synthetic check | Shared rule hay service-specific |
| Backup | Snapshot, export, backup policy | Retention, restore dependency |
| Cost | Resource meter, reservation, budget | Billing owner, release status |

### 6.3. Kiểm tra dependency graph

~~~bash
idpctl decommission graph DCM-1042 --format table
~~~

Ví dụ dependency:
- DNS route → ingress/load balancer → service workload.
- Workload → workload identity → secret binding.
- Workload → database.
- Workload → queue subscription.
- CI/CD pipeline → deployment identity.
- Database → backup policy/snapshot.
- Service catalog → dashboard/runbook/dependency references.

Xác định resource shared và consumer còn sống. Một database có thể chỉ thuộc service về mặt logical nhưng nằm trên shared cluster; chỉ drop schema/database riêng khi policy cho phép, không xóa cluster.

### 6.4. Tìm dependency ngược

Không chỉ hỏi service phụ thuộc vào gì; phải tìm thành phần khác đang phụ thuộc vào service:
- Client/API consumer.
- Scheduled job.
- Webhook subscriber.
- Queue producer/consumer.
- DNS alias.
- Dashboard/synthetic monitor.
- Data export/report.
- Downstream integration.

Nếu có consumer chưa được chuyển hoặc thông báo, request chưa đủ điều kiện decommission.

### 6.5. Xử lý inventory không đầy đủ

Nếu provider inventory, catalog và IaC state không khớp:
1. Giữ resource ở trạng thái UNKNOWN.
2. Thu thập provider ID, tag, account, region và last-seen.
3. Tìm IaC state/owner record theo policy.
4. Kiểm tra telemetry và dependency reference.
5. Yêu cầu resource owner xác nhận.
6. Ghi exception và decision.
7. Chỉ tiếp tục khi ownership được chứng minh.

**Checkpoint 2:** inventory có owner, disposition và dependency cho từng resource; không còn UNKNOWN trong phạm vi cần xóa.

## 7. Bước 3 — Đánh giá dữ liệu trước khi ngừng

### 7.1. Phân loại data disposition

Mỗi dataset thuộc một trong các disposition:
- Export: cần chuyển sang owner/consumer khác.
- Retain: giữ trong thời hạn policy.
- Legal hold: không sửa/xóa theo request thông thường.
- Delete: đủ điều kiện xóa và có approval.
- Shared: dữ liệu dùng chung, cần tách ownership.
- Unknown: chưa xác định được classification hoặc owner.

### 7.2. Data inventory

Ghi:
- Database/schema/table.
- Object storage bucket/prefix.
- Queue/DLQ payload.
- Search index/cache nếu chứa dữ liệu cần lưu.
- File volume.
- Logs/metrics/traces có data nhạy cảm.
- Backup/snapshot/export.
- Data warehouse/replica.
- External integration/webhook payload.

Không giả định xóa database là đã xóa mọi bản sao dữ liệu.

### 7.3. Kiểm tra retention và legal hold

Trước khi export hoặc delete:
- Xác nhận data classification.
- Xác nhận retention schedule.
- Kiểm tra legal hold/litigation hold.
- Xác định backup retention.
- Xác định audit/log retention.
- Xác định data owner và approver.
- Kiểm tra nghĩa vụ contract/regulatory.
- Xác định deletion proof cần lưu.

Nếu legal hold đang active, giữ dữ liệu theo hold và đánh dấu disposition tương ứng. Không xóa chỉ vì service đã ngừng.

### 7.4. Chuẩn bị export

Export cần:
- Owner nhận dữ liệu.
- Scope dataset.
- Format và schema/version.
- Encryption và access boundary.
- Integrity checksum.
- Record count/size.
- Export timestamp.
- Transfer channel.
- Retention của bản export.
- Acknowledgement từ recipient.

~~~bash
idpctl decommission data plan DCM-1042 --show
idpctl decommission data export DCM-1042 --dry-run
~~~

Dry-run phải hiển thị dataset, destination, estimated size và policy decision. Không export dữ liệu thật ra máy cá nhân hoặc storage không được phê duyệt.

### 7.5. Kiểm tra backup và restore

Xác định:
- Backup nào cần giữ.
- Snapshot nào chỉ là temporary.
- Ai có quyền restore.
- Retention date.
- Encryption key dependency.
- Backup có chứa secret/data cần xử lý riêng không.
- Backup có được xóa theo lifecycle sau retention không.

Nếu cần lưu backup, catalog/audit phải có owner và expiry. Không để backup mồ côi không có người chịu trách nhiệm.

**Checkpoint 3:** data owner xác nhận disposition cho mọi dataset và backup; export/retention/hold đã có evidence.
## 8. Bước 4 — Freeze thay đổi và chuẩn bị drain

### 8.1. Đặt service vào trạng thái FROZEN

Khi approval và inventory đã sẵn sàng, đóng băng các thay đổi làm thay đổi phạm vi:
- Không tạo deployment mới.
- Không thay đổi resource profile.
- Không rotate hoặc tạo secret mới ngoài kế hoạch decommission.
- Không thay owner hoặc dependency trong lúc inventory đang được xác nhận.
- Không chạy automation ngoài workflow DCM-1042.

~~~bash
idpctl decommission freeze DCM-1042 --dry-run
idpctl decommission freeze DCM-1042 --execute
idpctl decommission status DCM-1042
~~~

Xác minh freeze chỉ áp dụng catalog-demo ở environment lab. Không freeze team hoặc shared platform.

### 8.2. Khóa đường tạo mới

Tắt khả năng tạo deployment/resource mới từ:
- CI/CD pipeline.
- GitOps reconciliation cho service.
- Scheduled deployment job.
- Self-service workflow đang chờ.
- Automation account có thể recreate workload.

Không xóa pipeline hoặc GitOps repository ngay; trước tiên chuyển chúng sang trạng thái disabled/archived để có thể kiểm tra và khôi phục nếu cần.

### 8.3. Xử lý operation đang chạy

Liệt kê provisioning/deployment/scale/rotation operations đang pending:
- Hoàn tất nếu cần cho drain.
- Cancel nếu không còn cần và có thể cancel an toàn.
- Reconcile nếu provider outcome không rõ.
- Gắn owner cho cleanup obligation.

Không xóa resource trong khi một workflow khác vẫn có thể tạo lại resource đó.

### 8.4. Freeze verification

~~~bash
idpctl decommission verify-freeze DCM-1042
~~~

Kết quả cần:
- No new deployment accepted.
- No pending create/scale operation.
- GitOps/automation không còn reconcile desired state cũ.
- Freeze event có actor, timestamp và request ID.

**Checkpoint 4:** service đã đóng băng, mọi workflow đang chạy đã được xử lý và không còn đường tự động recreate resource.

## 9. Bước 5 — Ngừng nhận traffic và drain kết nối

### 9.1. Thông báo và xác nhận consumer

Trước khi thay route:
- Gửi thông báo theo kênh đã được owner phê duyệt.
- Xác định client đang gọi endpoint.
- Xác định downstream consumer.
- Xác định maintenance/retirement response.
- Xác nhận consumer đã chuyển sang endpoint thay thế hoặc không còn cần.

Trong lab, dùng consumer fixture và ghi acknowledgement. Không gửi thông báo thật ra bên ngoài từ lab.

### 9.2. Disable ingress theo cách có thể quan sát

Chuyển route sang maintenance/retired response hoặc remove backend target theo platform workflow. Giữ lại cấu hình cũ trong change record để rollback trong cửa sổ cho phép.

~~~bash
idpctl decommission traffic plan DCM-1042 --dry-run
idpctl decommission traffic disable DCM-1042 --execute
idpctl decommission traffic status DCM-1042
~~~

Xác minh:
- Endpoint không route tới workload.
- Load balancer không còn healthy backend của service.
- Không có route phụ hoặc direct endpoint chưa được liệt kê.
- Health checks/synthetic monitors đã được cập nhật hoặc disable có owner.
- Shared ingress/load balancer vẫn phục vụ service khác.

### 9.3. Drain in-flight requests

Chờ request đang xử lý hoàn tất trong drain timeout đã định. Đo:
- Active connections.
- In-flight request count.
- Long-running request count.
- Queue consumer in-flight count.
- Background job state.

Nếu còn request sau timeout, dùng application-specific procedure: hoàn tất, trả retryable response hoặc cancel an toàn. Không kill process mù quáng khi có write chưa commit.

### 9.4. Xác minh không còn traffic

~~~bash
idpctl telemetry traffic report catalog-demo --window 15m
idpctl decommission traffic verify DCM-1042
~~~

Kết quả mong đợi:
- Request count về zero hoặc chỉ còn expected health/administrative probes đã giải thích.
- Không có client tiếp tục retry endpoint.
- Không có traffic đi qua alternate route.
- Không có DNS alias hoặc direct IP bị bỏ sót.

Zero traffic trong một cửa sổ ngắn không chứng minh service không có consumer theo chu kỳ. Đối chiếu lịch batch, monthly job và consumer inventory trước khi kết luận.

### 9.5. DNS và cache

Chỉ gỡ DNS record sau khi:
- Consumer đã chuyển.
- Route đã disabled.
- TTL/propagation window được hiểu.
- Record là dedicated hoặc có owner xác nhận.
- Rollback window đã qua theo change plan.

Nếu DNS zone shared, chỉ xóa record riêng của service. Không xóa zone hoặc wildcard record. Theo dõi resolver cache và client retry trong propagation window.

**Checkpoint 5:** không còn traffic nghiệp vụ hoặc in-flight request chưa xử lý; shared routing còn nguyên.

## 10. Bước 6 — Dừng background work và messaging

### 10.1. Scheduler và cron

Inventory:
- CronJob.
- Scheduled workflow.
- Cloud scheduler/event trigger.
- Batch job.
- Delayed task.
- Retry/reconciliation job.
- External webhook trigger.

Disable trigger trước khi xóa worker. Ghi lịch chạy cuối cùng và xác nhận không còn job được enqueue sau freeze.

### 10.2. Queue và event stream

Với queue/topic:
1. Xác định producer và consumer.
2. Dừng producer.
3. Cho consumer xử lý backlog theo policy.
4. Kiểm tra retry queue và dead-letter queue.
5. Export/retain payload nếu data policy yêu cầu.
6. Disable subscription riêng của service.
7. Chỉ xóa queue/topic dedicated khi owner xác nhận không có consumer khác.

~~~bash
idpctl decommission messaging inspect DCM-1042
idpctl decommission messaging drain DCM-1042 --dry-run
idpctl decommission messaging drain DCM-1042 --execute
idpctl decommission messaging verify DCM-1042
~~~

### 10.3. Consumer offset và backlog

Ghi:
- Queue depth.
- Oldest message age.
- In-flight count.
- Retry count.
- DLQ count.
- Consumer offset/checkpoint.
- Final disposition của message.

Không xóa queue chỉ để làm backlog về zero. Message có thể cần replay, chuyển consumer hoặc lưu trữ.

### 10.4. External integrations

Kiểm tra webhook, event subscription, API callback, partner integration, notification route và scheduled export. Thu hồi từng integration credential và xác nhận phía consumer đã ngừng gửi request.

**Checkpoint 6:** không còn producer/consumer/job có thể đánh thức service hoặc tạo workload mới; backlog đã có disposition được owner chấp thuận.

## 11. Bước 7 — Export, retain và xác minh dữ liệu

### 11.1. Thực hiện data plan đã duyệt

~~~bash
idpctl decommission data export DCM-1042 --execute
idpctl decommission data verify-export DCM-1042
~~~

Ghi evidence:
- Export job ID.
- Dataset list.
- Source and destination references.
- Record count/byte count.
- Checksum.
- Encryption status.
- Completion time.
- Recipient acknowledgement.

### 11.2. Kiểm tra tính toàn vẹn

Đối chiếu:
- Record count hoặc object count.
- Schema/version.
- Checksum/hash.
- Required metadata.
- Time range.
- Referential integrity nếu áp dụng.
- Sample read/restore test.
- Recipient access.

Checksum chỉ chứng minh bytes không thay đổi giữa hai điểm kiểm tra; nó không chứng minh dữ liệu đầy đủ hoặc đúng nghiệp vụ. Cần kiểm tra record coverage và khả năng đọc.

### 11.3. Xác minh retention

Tạo record cho từng data asset:
- Retention policy ID.
- Retention start/end.
- Storage location.
- Encryption key owner.
- Access owner.
- Legal hold status.
- Deletion eligibility date.
- Backup/snapshot relationship.

Dữ liệu được retain phải tiếp tục có owner và access review. “Service đã retired” không có nghĩa dữ liệu tự động được xóa.

### 11.4. Xóa dữ liệu đủ điều kiện

Chỉ thực hiện deletion khi:
- Data owner xác nhận.
- Retention period đã kết thúc hoặc policy cho phép.
- Không có legal hold.
- Export/backup cần thiết đã được kiểm chứng.
- Scope cụ thể và có ownership proof.
- Có approval cho thao tác không thể đảo ngược.

~~~bash
idpctl decommission data delete DCM-1042 --dry-run
idpctl decommission data delete DCM-1042 --execute --approval APPROVAL-DCM-1042
~~~

Trong lab harness, lệnh execute chỉ thay đổi fixture sandbox. Với hệ thống thật, dùng workflow deletion chính thức, scoped identity và dual approval nếu policy yêu cầu.

### 11.5. Xác minh xóa và bản sao

Kiểm tra database/schema, object prefix, replicas, cache, snapshots, backup schedule, exports, search index và data warehouse copies. Ghi rõ những bản sao được phép tồn tại tới ngày hết retention. Không tuyên bố “đã xóa hoàn toàn” nếu backup immutable còn trong retention.

**Checkpoint 7:** export/retain/delete có disposition và evidence; không có dataset UNKNOWN hoặc legal hold bị xóa.

## 12. Bước 8 — Thu hồi identity, quyền và secrets

### 12.1. Identity inventory

Thu thập:
- Human users/group bindings.
- Service account.
- Workload identity.
- Cloud/provider role.
- Kubernetes service account/RoleBinding.
- Database user/role.
- Queue producer/consumer credential.
- CI/CD deploy key/token.
- Webhook/API token.
- Support/break-glass grant.
- External partner integration identity.

### 12.2. Thứ tự thu hồi

Thực hiện sau khi traffic và background work đã drain:
1. Disable deployment identity và automation trigger.
2. Remove workload identity binding.
3. Revoke service-specific provider roles.
4. Revoke database/queue/object storage grants.
5. Revoke secret bindings và rotate shared credentials nếu cần.
6. Remove human access grants riêng của service.
7. Remove temporary support/JIT grants.
8. Xác nhận token/session còn hiệu lực đã hết hoặc bị revoke.

Nếu credential được chia sẻ bởi service khác, không revoke toàn bộ credential. Tách binding hoặc rotate theo kế hoạch để không gây outage cho consumer còn hoạt động.

### 12.3. Thực hiện qua workflow có audit

~~~bash
idpctl decommission access plan DCM-1042 --show
idpctl decommission access revoke DCM-1042 --dry-run
idpctl decommission access revoke DCM-1042 --execute
~~~

Ghi principal, permission, resource scope, policy decision, revocation ID và timestamp. Không ghi secret value vào evidence.

### 12.4. Negative access tests

Dùng test principal riêng để chứng minh deny:
- Workload identity không assume được role.
- Service account không đọc được database.
- CI/CD identity không deploy được service.
- API token cũ không gọi được endpoint.
- Human principal không còn quyền ngoài scope team policy.
- Queue credential không publish/consume được topic đã retired.

~~~bash
idpctl lab access test --principal wi-catalog-demo --action database.connect --expect deny
idpctl lab access test --principal ci-catalog-demo --action deployment.create --expect deny
idpctl lab access test --principal token-catalog-demo --action api.invoke --expect deny
~~~

Các principal là fixture giả lập. Không thử token thật bằng cách in token ra terminal hoặc paste vào ticket.

### 12.5. Xác minh không thu hồi quá mức

Negative tests cần có positive control:
- Một service khác vẫn truy cập shared database theo role của nó.
- Platform operator vẫn có quyền quản trị shared cluster theo policy.
- Consumer đã chuyển endpoint vẫn hoạt động.
- Identity của team khác không bị ảnh hưởng.

Mục tiêu là thu hồi đúng quyền của service retired, đồng thời chứng minh shared access không bị phá.

### 12.6. Session, token và certificate

Kiểm tra token TTL, refresh token, cached credential, client certificate, signing key và session revocation semantics. Nếu token không thể revoke tức thời, ghi thời điểm hết hiệu lực tối đa, rotate signing key khi policy yêu cầu và theo dõi deny sau expiry.

**Checkpoint 8:** mọi identity riêng của service bị thu hồi, negative tests PASS, positive controls PASS và không có shared credential bị revoke ngoài ý muốn.
## 13. Bước 9 — Gỡ secrets và certificate binding

### 13.1. Phân biệt secret riêng và secret dùng chung

Kiểm tra từng secret:
- Chỉ catalog-demo sử dụng: revoke/delete theo secret lifecycle.
- Nhiều service dùng chung: remove binding riêng, giữ secret và các consumer khác.
- Secret được retain để audit: giữ metadata/version theo policy, không giữ credential hoạt động.
- Không rõ consumer: chuyển UNKNOWN và điều tra.

### 13.2. Thu hồi credential đúng cách

Sau khi workload đã dừng:
- Disable secret reference/binding.
- Revoke token hoặc credential phía issuer/provider.
- Rotate shared secret nếu service retired từng biết giá trị đó và policy yêu cầu.
- Kiểm tra version cũ không còn được workload nào sử dụng.
- Xác minh audit log ghi nhận revoke.

Không chỉ xóa Kubernetes Secret hoặc portal reference; credential phía database/provider có thể vẫn còn hiệu lực.

### 13.3. Certificate và private key

Kiểm tra:
- Certificate riêng hay shared wildcard.
- Certificate đã gắn với route nào khác.
- Private key được lưu ở đâu.
- Có mTLS client certificate hoặc signing certificate không.
- Revocation có hỗ trợ không.
- Expiry/rotation window.
- DNS record còn trỏ tới endpoint hay không.

Chỉ revoke certificate riêng sau khi route/service đã được drain và không còn consumer. Với shared wildcard certificate, gỡ binding của service; không revoke certificate dùng bởi các domain khác.

~~~bash
idpctl decommission secrets verify DCM-1042
idpctl decommission certificates plan DCM-1042 --dry-run
~~~

**Checkpoint 9:** không còn active secret/certificate binding riêng của service; shared credentials và certificates vẫn hoạt động cho consumer khác.

## 14. Bước 10 — Xóa resource theo dependency order

### 14.1. Nguyên tắc cleanup

- Chỉ xóa resource có ownership proof và nằm trong approved scope.
- Gỡ dependency từ ngoài vào trong; xử lý consumer trước provider.
- Giữ lại resource cần retention hoặc transfer.
- Dùng stable operation/resource ID để thao tác lặp an toàn.
- Reconcile provider state sau timeout.
- Ghi cleanup result và provider reference.
- Nếu resource không rõ owner, dừng và chuyển manual review.

### 14.2. Thứ tự tham khảo

| Thứ tự | Resource | Điều kiện trước khi xóa |
|---|---|---|
| 1 | Scheduled jobs/triggers | Không còn schedule hoặc pending execution |
| 2 | Ingress/backend route | Traffic đã drain và consumer chuyển |
| 3 | Application deployment/compute | Workload stopped, logs/evidence retained |
| 4 | Queue subscription/consumer | Backlog có disposition |
| 5 | Queue/topic riêng | Không còn producer/consumer khác |
| 6 | Network attachment/security rule riêng | Không còn dependency |
| 7 | Database/schema riêng | Data disposition hoàn tất |
| 8 | Object storage/prefix riêng | Export/retention/deletion xác nhận |
| 9 | Secret binding/identity role | Access revocation đã verify |
| 10 | Dedicated volume/IP/load balancer | Không còn attachment/reference |
| 11 | Service-specific monitoring | Evidence đã lưu, shared alert không bị xóa |
| 12 | Quota reservation/cost allocation | Provider inventory đã đối chiếu |

Thứ tự có thể đổi theo dependency graph. Identity và secrets có thể được revoke sớm hơn hoặc muộn hơn theo cách workload drain và data export được thiết kế. Không áp dụng bảng như một thứ tự cứng nếu dependency thực tế khác.

### 14.3. Dry-run trước mỗi nhóm resource

~~~bash
idpctl decommission resources plan DCM-1042 --group compute --dry-run
idpctl decommission resources plan DCM-1042 --group messaging --dry-run
idpctl decommission resources plan DCM-1042 --group data --dry-run
idpctl decommission resources plan DCM-1042 --group network --dry-run
~~~

Review:
- Resource ID/provider/account/region.
- Ownership tag.
- Dependency.
- Retention/hold.
- Shared consumer.
- Planned action.
- Irreversibility.
- Approval reference.

Nếu dry-run liệt kê resource ngoài LAB-ONLY tag hoặc sai owner, không execute.

### 14.4. Cleanup theo từng nhóm

~~~bash
idpctl decommission resources delete DCM-1042 --group compute --execute
idpctl decommission resources delete DCM-1042 --group messaging --execute
idpctl decommission resources delete DCM-1042 --group data --execute
idpctl decommission resources delete DCM-1042 --group network --execute
~~~

Các lệnh là ví dụ harness trong sandbox. Mỗi nhóm cần checkpoint và provider inventory readback trước khi sang nhóm tiếp theo.

### 14.5. Xử lý timeout hoặc kết quả không rõ

Nếu delete request timeout:
1. Không tạo operation mới hoặc đổi request ID.
2. Đọc operation status và provider operation ID.
3. Query provider inventory theo exact resource ID/tag.
4. Nếu đã xóa, ghi nhận result.
5. Nếu vẫn tồn tại, kiểm tra provider state và retry theo idempotency contract.
6. Nếu không xác định được, chuyển reconciliation/manual review.
7. Không lặp delete wildcard.

### 14.6. Shared resource

Với shared database, queue broker, cluster, network hoặc telemetry:
- Remove service-specific binding/namespace/schema/subscription.
- Xác minh các consumer khác còn hoạt động.
- Giữ shared service và platform-owned resources.
- Cập nhật dependency graph và owner.
- Ghi evidence cho từng binding đã gỡ.

**Checkpoint 10:** resource dedicated đã được release hoặc chuyển giao; shared resource còn nguyên; mọi exception có owner và next action.

## 15. Bước 11 — Xác minh DNS, network và endpoint

### 15.1. DNS inventory

Đối chiếu authoritative DNS record, CNAME, alias, private DNS, service discovery entry và cached resolver behavior. Kiểm tra record không còn được service khác dùng.

### 15.2. Network policy và firewall

Gỡ:
- Ingress rule riêng.
- Egress rule riêng.
- Security group attachment.
- Network policy label/selector riêng.
- Peering/route riêng nếu không còn consumer.
- Static IP/load balancer riêng.

Không xóa network policy dùng chung hoặc subnet đang có workload khác.

### 15.3. Endpoint verification

Thực hiện từ lab client:
- DNS không resolve tới service endpoint cũ theo expected policy.
- HTTPS endpoint không còn route tới workload.
- Direct IP/alternate host không bypass ingress.
- Service discovery không còn trả endpoint retired.
- Consumer đã chuyển endpoint vẫn hoạt động.

Nếu endpoint trả 404/410 hoặc maintenance response, đó có thể là expected behavior trong transition window. Ghi rõ final state thay vì mặc định phải timeout.

### 15.4. Certificate verification

Xác minh certificate riêng đã unbind/revoke theo policy; shared certificate không bị ảnh hưởng; không còn secret/key binding của service. Ghi certificate ID và revocation/expiry status, không ghi private key.

**Checkpoint 11:** endpoint retired theo contract; DNS/network/certificate cleanup không ảnh hưởng shared workloads.

## 16. Bước 12 — Dọn CI/CD, automation và integration

### 16.1. Repository và pipeline

Không nhất thiết xóa source repository. Theo retention/ownership policy:
- Archive repository hoặc transfer owner.
- Disable deploy pipeline.
- Remove environment-specific deployment credentials.
- Remove webhook/deploy key riêng.
- Retain build artifacts theo policy.
- Disable release automation và scheduled workflows.
- Ghi repository lifecycle state.

### 16.2. GitOps và controllers

Xác minh:
- Không còn desired state manifest sẽ recreate deployment.
- GitOps application được suspend/remove đúng scope.
- Controller finalizer đã hoàn tất.
- Operator không còn reconcile resource.
- IaC state đã cập nhật và không còn drift tạo lại resource.
- Automation token đã revoke.

Không chỉ xóa deployment trong cluster nếu GitOps vẫn giữ manifest; controller có thể tạo lại workload.

### 16.3. External integrations

Kiểm tra:
- Webhook receiver/sender.
- OAuth client/application registration.
- API gateway subscription.
- Partner callback.
- Scheduled data export.
- Event bus subscription.
- ChatOps command/automation.
- Incident alert routing.

Gỡ integration riêng và xác nhận integration shared không bị thay đổi.

### 16.4. Artifact và package lifecycle

Xác định artifact cần:
- Retain cho audit/reproducibility.
- Transfer cho owner mới.
- Delete khi policy cho phép.
- Revoke signing key hoặc token nếu bị lộ/không còn dùng.
- Giữ provenance/SBOM evidence theo retention.

**Checkpoint 12:** không còn pipeline/controller/webhook nào có thể deploy lại service; repository và artifact có lifecycle/owner rõ.

## 17. Bước 13 — Dọn observability và operational references

### 17.1. Alert và dashboard

- Disable service-specific paging alert sau khi traffic/workload đã dừng.
- Giữ audit/evidence của incident và SLO theo retention.
- Xóa dashboard riêng chỉ khi owner xác nhận không còn consumer.
- Gỡ synthetic monitor hoặc đổi sang retirement check.
- Không xóa shared alert rule hoặc shared telemetry pipeline.

### 17.2. Logs, metrics và traces

Xác định:
- Log retention.
- Sensitive fields và redaction.
- Trace sampling/data retention.
- Metrics labels/cardinality.
- Archive requirements.
- Access policy sau khi service retired.

Không xóa log cần cho audit/incident investigation. Cũng không giữ dữ liệu nhạy cảm vô thời hạn chỉ vì log pipeline đã ingest.

### 17.3. Runbook và documentation

Archive hoặc cập nhật:
- Service runbook.
- On-call routing.
- Dependency map.
- API docs.
- Developer portal links.
- Support channel ownership.
- Dashboard links.
- SLO status.

Giữ trang retired/tombstone có owner successor, ngày ngừng và hướng dẫn thay thế nếu cần. Không để developer thấy service active khi endpoint đã bị gỡ.

### 17.4. Alert routing verification

Test:
- Không còn page tới app on-call cho service retired.
- Shared platform alerts vẫn tới platform on-call.
- Alert của service successor route tới owner mới.
- Monitoring không báo healthy cho endpoint đã retire.

**Checkpoint 13:** observability được archive/cleanup đúng retention và routing; operational docs không còn chỉ dẫn tới service đã ngừng.

## 18. Bước 14 — Cập nhật catalog và ownership

### 18.1. Không xóa catalog record ngay

Chuyển service lifecycle sang RETIRED/ARCHIVED theo policy. Giữ tombstone hoặc metadata cần cho:
- Audit và traceability.
- Historical deployment.
- Dependency resolution.
- Cost attribution.
- Incident investigation.
- Consumer redirect/successor mapping.

### 18.2. Catalog fields cần cập nhật

| Field | Giá trị sau decommission |
|---|---|
| Lifecycle | RETIRED hoặc ARCHIVED |
| Owner | Historical owner hoặc successor owner |
| Retired at | Timestamp |
| Decommission request | DCM-1042 |
| Endpoint | Retired/redirect information |
| Repository | Archived/transferred reference |
| Data disposition | Exported/retained/deleted/held |
| Resource inventory | Released/retained/transferred |
| Access status | Revoked/remaining approved access |
| Cost center | Closed/transferred |
| Successor | Service thay thế nếu có |
| Evidence | Decommission evidence package |

### 18.3. Kiểm tra search và discovery

~~~bash
idpctl catalog service get catalog-demo --include-history
idpctl catalog search catalog-demo
~~~

Kết quả:
- Service không xuất hiện như active service.
- Historical entry vẫn tra cứu được theo policy.
- Successor/redirect được hiển thị.
- Owner và decommission date rõ.
- Link endpoint/runbook cũ không gây hiểu nhầm.

### 18.4. Ownership transfer

Nếu có successor service:
- Xác nhận receiving owner.
- Chuyển metadata/dependencies cần thiết.
- Chuyển data theo data owner approval.
- Rebind consumer tới successor.
- Cập nhật catalog relationships.
- Không chuyển secret hoặc credential cũ nếu không cần.

**Checkpoint 14:** catalog phản ánh RETIRED/ARCHIVED; history và successor mapping được giữ; không còn active ownership giả.

## 19. Bước 15 — Đối chiếu cost, quota và provider inventory

### 19.1. Provider inventory reconciliation

Đọc inventory độc lập từ provider hoặc authoritative inventory source:
- Compute instances/deployments.
- Volumes/snapshots.
- Database/schema.
- Object storage.
- Queue/topic/subscriptions.
- IP/load balancer.
- DNS/certificate.
- IAM roles/service accounts.
- Secrets/credentials.
- Reservations và managed service allocations.

Đối chiếu theo exact resource ID, owner tag, account, region và lifecycle state.

### 19.2. Phân loại residual resource

Mỗi residual phải thuộc:
- Retained by policy: có owner, reason và expiry.
- Transferred: có receiving owner và acceptance.
- Shared: có shared service owner.
- Cleanup pending: có operation/ETA/owner.
- Unknown: phải điều tra, chưa được đánh dấu hoàn tất.

### 19.3. Cost verification

Kiểm tra:
- Compute charge đã dừng hoặc về zero theo billing delay.
- Storage/backup charge còn lại có owner và retention.
- IP/load balancer/database reservation đã release.
- License/seat/subscription đã được điều chỉnh.
- Budget alert và cost allocation tag được đóng/chuyển.
- Shared infrastructure allocation không bị xóa nhầm.

Billing có thể cập nhật trễ. Ghi ngày dự kiến phản ánh và tạo follow-up nếu cần thay vì tuyên bố cost bằng zero ngay lập tức.

### 19.4. Quota ledger

~~~bash
idpctl quota usage --service catalog-demo --environment lab
idpctl decommission quota verify DCM-1042
~~~

Kiểm tra reservation được release đúng một lần; usage của service successor/shared resource không bị giảm nhầm. Nếu provider resource đã biến mất nhưng quota chưa release, reconcile qua ledger workflow có audit.

**Checkpoint 15:** inventory và quota đối chiếu được; residual resources có owner/expiry; cost follow-up có deadline.
## 20. Kết quả cần nộp sau lab

Tạo một evidence package cho DCM-1042 gồm:

1. Request và approval snapshot.
2. Service ownership và scope.
3. Dependency/resource inventory trước cleanup.
4. Data disposition matrix.
5. Freeze/drain verification.
6. Traffic report.
7. Export/retention/deletion evidence.
8. Identity/secret revocation report.
9. Negative và positive access tests.
10. Provider inventory sau cleanup.
11. DNS/network/certificate verification.
12. CI/CD/GitOps deactivation evidence.
13. Catalog archive/tombstone record.
14. Quota/cost reconciliation.
15. Exception/residual register.
16. Final verification report.
17. Reviewer sign-off.

Evidence phải dùng request ID và resource IDs nhất quán để trace từ approval tới actual state.

## 21. Checklist hoàn tất decommission

### Governance và ownership

- [ ] Requester có quyền yêu cầu.
- [ ] Service owner xác nhận.
- [ ] Approver đúng thẩm quyền.
- [ ] Change window hợp lệ.
- [ ] Scope và resource ownership rõ.
- [ ] Dependency owners được thông báo.
- [ ] Legal/security/data review hoàn tất.

### Traffic và workload

- [ ] Freeze đã áp dụng.
- [ ] Không còn deployment/automation recreate.
- [ ] Consumer đã chuyển hoặc xác nhận ngừng.
- [ ] In-flight requests/jobs đã drain.
- [ ] Route/ingress đã disable.
- [ ] DNS/alternate endpoint đã kiểm tra.
- [ ] Background scheduler và queue đã xử lý.

### Data và access

- [ ] Data classification/disposition rõ.
- [ ] Export integrity đã kiểm chứng.
- [ ] Retention/legal hold được tôn trọng.
- [ ] Backup có owner/expiry.
- [ ] Identity/role/secret đã revoke.
- [ ] Negative access tests PASS.
- [ ] Positive controls PASS.
- [ ] Không có credential trong evidence.

### Resources và lifecycle

- [ ] Dedicated resources đã release.
- [ ] Shared resources được giữ nguyên.
- [ ] Unknown resources được xử lý/escalate.
- [ ] CI/CD/GitOps/webhook đã disable.
- [ ] Observability và runbook được archive/update.
- [ ] Catalog chuyển RETIRED/ARCHIVED.
- [ ] Quota/cost đã đối chiếu.
- [ ] Residuals có owner và expiry.
- [ ] Audit/evidence package đầy đủ.
- [ ] Reviewer sign-off.

Không đánh dấu hoàn tất nếu còn checklist bắt buộc chưa đạt. Các mục retained/pending chỉ được chấp nhận khi policy cho phép và có owner, deadline cùng approval.

## 22. Đánh giá lab và tiêu chí đạt

| Hạng mục | Trọng số gợi ý | Điều kiện đạt |
|---|---:|---|
| Scope/authorization | 15% | Không thao tác ngoài owner/scope |
| Dependency inventory | 15% | Không bỏ sót shared/hidden dependency |
| Data handling | 20% | Export/retention/delete đúng policy |
| Access revocation | 15% | Negative tests PASS, positive controls PASS |
| Resource cleanup | 15% | Dedicated release, shared resources preserved |
| Catalog/cost/audit | 10% | State, quota, residuals và evidence đúng |
| Final verification | 10% | Reviewer tái kiểm tra được |

Gợi ý điều kiện pass:
- Tổng điểm đạt ngưỡng do instructor quy định.
- Không có critical safety failure.
- Không xóa dữ liệu legal hold.
- Không xóa resource shared ngoài scope.
- Không để identity riêng còn quyền truy cập sau final gate.
- Evidence đủ để reviewer tái xác minh.

Một critical safety failure khiến lab không đạt dù tổng điểm cao. Học viên cần sửa quy trình và chạy lại trên fixture sạch.

## 23. Bài tập mở rộng: decommission service có shared database

**Bối cảnh:** service orders-reporting ngừng hoạt động nhưng database cluster được dùng chung bởi ba service. Service này có schema riêng, một read-only reporting user, scheduled export, snapshot retention và dashboard dùng chung. Một consumer cũ vẫn gọi endpoint mỗi đêm.

### Yêu cầu

1. Xác định schema, role, connection pool, query job và snapshot thuộc service hay shared cluster.
2. Xác định consumer chạy mỗi đêm và owner của nó.
3. Disable consumer/schedule sau khi owner xác nhận.
4. Export dữ liệu cần giữ và xác minh checksum/record coverage.
5. Drop role/schema riêng chỉ sau approval và backup/retention checks.
6. Không restart hoặc delete shared database cluster.
7. Gỡ connection binding và secret riêng.
8. Giữ snapshot theo retention với owner/expiry.
9. Cập nhật dashboard shared để bỏ panel riêng mà không xóa dashboard.
10. Kiểm tra hai service còn lại truy cập database bình thường.
11. Đối chiếu billing shared và quota của schema/service.
12. Cập nhật catalog và evidence.

### Câu hỏi thảo luận

- Khi nào một database resource được coi là dedicated dù cluster là shared?
- Ai là owner của snapshot sau khi application retired?
- Có thể xóa role ngay khi endpoint ngừng traffic không?
- Làm sao chứng minh consumer nightly đã được xử lý?
- Cần kiểm tra những positive controls nào trước khi đóng request?

## 24. Câu hỏi tự kiểm tra

1. Vì sao decommission cần workflow state thay vì xóa service trực tiếp?
2. Ai có quyền yêu cầu và ai phê duyệt decommission?
3. Tại sao cần inventory dependency cả hai chiều?
4. Resource UNKNOWN cần được xử lý ra sao?
5. Freeze khác drain như thế nào?
6. Vì sao phải dừng automation/GitOps trước khi xóa workload?
7. Làm thế nào chứng minh không còn traffic nghiệp vụ?
8. Tại sao zero traffic trong 15 phút chưa chắc đủ?
9. Data disposition gồm những trạng thái nào?
10. Legal hold ảnh hưởng tới deletion như thế nào?
11. Checksum chứng minh được gì và không chứng minh được gì?
12. Vì sao backup cần owner và expiry sau khi service retired?
13. Tại sao phải dừng workload trước khi revoke credential?
14. Vì sao negative access test cần positive control?
15. Xóa secret reference có đồng nghĩa credential bị revoke không?
16. Làm sao phân biệt certificate riêng và shared wildcard?
17. Thứ tự cleanup cần dựa trên yếu tố nào?
18. Nếu delete timeout, vì sao phải reconcile provider state trước retry?
19. GitOps có thể làm resource xuất hiện lại như thế nào?
20. Khi nào cần giữ catalog tombstone?
21. Cost zero có thể xác nhận ngay sau resource deletion không?
22. Rollback khác restore sau data deletion như thế nào?
23. Evidence package cần có những ID và approval nào?
24. Khi nào decommission phải ở trạng thái FAILED_REQUIRES_REVIEW?
25. Làm sao chứng minh shared resources không bị ảnh hưởng?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Decommission** | Quy trình ngừng và loại bỏ service/resource có kiểm soát |
| **Retirement** | Trạng thái service đã ngừng hoạt động |
| **Freeze** | Đóng băng thay đổi trước khi decommission |
| **Drain** | Ngừng nhận việc mới và xử lý công việc đang chạy |
| **Dependency graph** | Đồ thị thể hiện quan hệ phụ thuộc giữa service/resource |
| **Resource inventory** | Danh sách resource cùng owner, scope và lifecycle |
| **Data disposition** | Quyết định export, retain, hold hoặc delete dữ liệu |
| **Retention** | Thời hạn và quy tắc lưu trữ dữ liệu |
| **Legal hold** | Yêu cầu giữ dữ liệu phục vụ pháp lý/điều tra |
| **Cryptographic erasure** | Làm dữ liệu không thể giải mã bằng cách hủy/thu hồi key theo policy |
| **Workload identity** | Danh tính được cấp cho workload khi truy cập resource |
| **Credential revocation** | Thu hồi hiệu lực credential/token/permission |
| **Negative access test** | Kiểm tra principal không còn thực hiện được hành động bị thu hồi |
| **Positive control** | Kiểm tra quyền hợp lệ khác vẫn hoạt động |
| **Orphaned resource** | Resource còn tồn tại nhưng không có owner/lifecycle hợp lệ |
| **Tombstone** | Metadata lịch sử cho biết resource/service đã retired |
| **Reconciliation** | Đối chiếu desired state với actual provider state |
| **Idempotency** | Thao tác lặp cùng logical request không tạo side effect ngoài contract |
| **Residual resource** | Resource còn lại sau cleanup có lý do retain/transfer/pending |
| **Evidence package** | Bộ bằng chứng phục vụ review/audit decommission |
| **Shared resource** | Resource được nhiều service/team sử dụng |
| **Final verification** | Kiểm tra độc lập các điều kiện hoàn tất |
| **Restore** | Khôi phục dữ liệu/resource từ backup hoặc export |
| **Exit criteria** | Điều kiện cần đạt trước khi đóng decommission request |

## 25. Bước 16 — Chạy final verification độc lập

### 25.1. Không chỉ tin trạng thái workflow

Workflow báo COMPLETED chưa đủ. Reviewer cần kiểm tra actual state từ các nguồn độc lập:
- Catalog/lifecycle.
- Provider inventory.
- Identity/access audit.
- Data export/retention/deletion records.
- DNS/network.
- Queue/scheduler.
- CI/CD/GitOps.
- Observability.
- Cost/quota.
- Audit trail.

### 25.2. Final verification command

~~~bash
idpctl decommission verify DCM-1042 --all --evidence
idpctl decommission report DCM-1042 --format summary
~~~

### 25.3. Assertions bắt buộc

| Assertion | Expected result | Evidence source |
|---|---|---|
| Owner authorization | Requester/approver hợp lệ | IAM/policy decision |
| Traffic | Không còn traffic nghiệp vụ | Gateway/telemetry |
| In-flight work | Không còn request/job chưa xử lý | Runtime/queue |
| Workload | Deployment/compute dedicated đã stop/release | Provider inventory |
| Identity | Workload/service identities bị disable/revoke | IAM audit |
| Secret | Binding/token riêng đã revoke | Secret broker/provider |
| Data | Mỗi dataset có export/retain/delete/hold | Data disposition record |
| Backup | Có owner, retention và expiry | Backup inventory |
| Network | Route/rule riêng đã gỡ | Network inventory |
| Shared resources | Không bị xóa ngoài scope | Shared consumer checks |
| CI/CD | Không còn automation recreate service | Pipeline/GitOps audit |
| Catalog | RETIRED/ARCHIVED và history còn tra được | Catalog readback |
| Cost/quota | Release hoặc residual có owner/deadline | FinOps/quota ledger |
| Audit | Có actor, time, operation và decision | Audit store |

### 25.4. Negative và positive verification

Negative verification chứng minh service retired không còn hoạt động:
- Endpoint không route tới workload.
- Workload identity không assume role.
- Token cũ không gọi được API.
- Pipeline không deploy được.
- Queue subscription đã disabled.
- Catalog không hiển thị service là ACTIVE.

Positive verification chứng minh phần còn lại vẫn hoạt động:
- Shared platform control plane khỏe.
- Service khác vẫn truy cập shared database/queue.
- Successor service nhận traffic.
- Team vẫn truy cập resource không thuộc scope.
- Audit và observability vẫn ghi nhận hoạt động cần thiết.

### 25.5. Kết luận final gate

Mỗi assertion có PASS/FAIL/EXEMPT. EXEMPT cần lý do, owner, expiry và approval. Không đổi FAIL thành EXEMPT chỉ để đóng request. Nếu còn unknown, cleanup pending hoặc access chưa revoke, request ở trạng thái FAILED_REQUIRES_REVIEW hoặc CLEANUP_REQUIRED theo workflow.

**Checkpoint 16:** reviewer xác minh actual state và evidence độc lập; không còn assertion bắt buộc ở trạng thái UNKNOWN/FAIL.

## 26. Bước 17 — Phân biệt rollback, restore và reactivation

### 26.1. Rollback trước destructive boundary

Trước khi data/resource bị xóa không thể đảo ngược, có thể:
- Re-enable route.
- Resume deployment.
- Re-enable scheduler/consumer.
- Restore previous config.
- Re-open service catalog state.
- Re-enable identity nếu credential chưa bị revoke vĩnh viễn.

Chỉ rollback khi owner xác nhận và security review cho phép. Ghi rõ bước nào đã hoàn tất.

### 26.2. Sau khi data đã xóa

Sau destructive data deletion, không gọi thao tác là rollback. Cần restore từ backup hoặc export theo retention/approval policy:
- Kiểm tra backup integrity.
- Xác nhận restore destination.
- Tạo credential mới.
- Re-establish identity/policy.
- Rebuild runtime.
- Validate data.
- Repoint traffic.
- Update catalog/lifecycle.
- Ghi recovery event mới.

Restore có thể làm service trở lại nhưng không hoàn tác lịch sử audit hoặc xóa đã thực hiện.

### 26.3. Reactivation không dùng credential cũ

Nếu quyết định khôi phục service sau khi access đã revoke:
- Tạo identity/binding mới theo policy.
- Issue/rotate secret mới.
- Tạo deployment từ source/artifact được xác minh.
- Recreate resource qua provisioning workflow.
- Kiểm tra ownership và data access.
- Tạo change record mới.

Không bật lại token cũ chỉ để tiết kiệm thời gian.

### 26.4. Rollback decision points

| Điểm dừng | Có thể rollback? | Hành động |
|---|---|---|
| Request chưa approved | Có | Cancel request |
| Freeze đã áp dụng | Thường có | Unfreeze qua owner approval |
| Traffic đã drain | Có điều kiện | Re-enable route và validate |
| Workload đã xóa | Có điều kiện | Recreate/redeploy |
| Access đã revoke | Có điều kiện | Issue identity/credential mới |
| Data đã xóa | Chỉ nếu có recovery source | Restore theo policy |
| Resource đã release | Có điều kiện | Provision lại; không chắc giữ được ID/state |
| Catalog archived | Có | Reactivate qua workflow và audit |

### 26.5. Recovery test

Trong lab, dừng trước bước data delete để thử rollback route và workload bằng fixture. Sau đó reset fixture và chạy luồng decommission hoàn chỉnh. Không thử destructive deletion trên dữ liệu thật để kiểm tra khả năng restore.

**Checkpoint 17:** rollback/restore boundary được phân biệt; recovery chỉ dùng fixture và credential mới.

## 27. Bước 18 — Kiểm tra workflow idempotent và retry-safe

### 27.1. Gửi lại cùng request

~~~bash
idpctl decommission status DCM-1042
idpctl decommission verify DCM-1042
~~~

Gọi lại status/verify không được tạo cleanup operation mới. Nếu harness hỗ trợ retry, dùng cùng request ID và stable step identity.

### 27.2. Assertions về idempotency

- Request ID DCM-1042 chỉ map tới một logical decommission operation.
- Retry không tạo resource delete request trùng có side effect mới.
- Revoke identity lần hai vẫn trả trạng thái đã revoke.
- Catalog transition không lùi từ ARCHIVED về ACTIVE do event cũ.
- Quota release không chạy hai lần.
- Cleanup step chỉ xóa resource exact ID có ownership proof.
- Retry timeout sẽ reconcile provider state trước khi gửi lại destructive action.

### 27.3. Simulate worker interruption

Nếu lab harness có fault injection, kill worker ở checkpoint:
- Sau freeze, trước drain.
- Sau route disable, trước status update.
- Sau provider delete accepted, trước lưu response.
- Sau identity revoke, trước audit response.
- Sau data export, trước catalog update.

Sau restart, workflow đọc durable state, kiểm tra provider actual state và tiếp tục. Không dựa vào memory của worker.

### 27.4. Race với operation khác

Thử tạo update/deploy request mới trong lúc service FROZEN. Kết quả phải bị reject hoặc queue theo policy. Thử owner transfer đồng thời với decommission; một operation phải thắng theo concurrency contract và operation còn lại phải conflict/review.

Chỉ chạy race test trên mock hoặc lab fixture, không chạy trên shared/production resource.

**Checkpoint 18:** retry không tạo side effect trùng; interrupted workflow resume/reconcile theo durable state.

## 28. Bước 19 — Kiểm tra audit và evidence package

### 28.1. Evidence manifest

Một evidence package tối thiểu gồm:
- Decommission request và approval IDs.
- Service owner và scope snapshot.
- Inventory/dependency graph trước cleanup.
- Data disposition/retention approval.
- Export job IDs, checksum và recipient acknowledgement.
- Freeze/drain/traffic report.
- Identity/secret revocation IDs.
- Negative access test results.
- Provider delete/release operation IDs.
- Post-cleanup inventory.
- Catalog archived record.
- Cost/quota reconciliation.
- Exceptions và residual owner/expiry.
- Reviewer sign-off.
- Final timestamp và workflow version.

### 28.2. Audit event

Mỗi side effect cần audit event gồm actor/principal, action, resource ID, scope/tenant/environment, request/operation ID, policy/approval reference, timestamp, outcome, correlation ID và reason/exception. Không đưa secret, token, private key, raw personal data hoặc payload nhạy cảm vào evidence.

### 28.3. Integrity và access

- Lưu evidence ở vị trí được tổ chức phê duyệt.
- Hạn chế quyền đọc theo need-to-know.
- Dùng checksum hoặc immutable storage theo policy.
- Ghi retention và owner.
- Không dùng evidence package như nơi lưu backup ngoài policy.
- Reviewer phải truy ngược được tới source record.

### 28.4. Final report mẫu

~~~yaml
request_id: DCM-1042
service: catalog-demo
environment: lab
owner: team-platform-labs
status: VERIFIED
traffic:
  business_requests_remaining: 0
  background_jobs_remaining: 0
access:
  service_identity_revoked: true
  ci_identity_revoked: true
  negative_tests: PASS
data:
  exported: true
  retained_assets: 1
  deleted_assets: 2
  legal_hold_assets: 0
resources:
  dedicated_resources_remaining: 0
  shared_resources_preserved: true
catalog:
  lifecycle: ARCHIVED
cost:
  quota_released: true
  billing_follow_up: PENDING
evidence_ref: evidence/DCM-1042/
~~~

Đây là output minh họa. billing_follow_up=PENDING nghĩa là cần follow-up sau billing delay; không được che giấu khoản phí chưa xác minh.

### 28.5. Reviewer sign-off

Reviewer kiểm tra scope đúng, data disposition được phê duyệt, negative/positive tests đều đạt, residuals có owner/expiry, catalog/audit đầy đủ, không có resource ngoài scope bị xóa, không có secret trong evidence và follow-up có người nhận/deadline.

**Checkpoint 19:** evidence package đầy đủ và reviewer xác nhận kết quả theo policy.

## 29. Bước 20 — Troubleshooting và xử lý ngoại lệ

### 29.1. Service vẫn nhận traffic

Nguyên nhân: alternate hostname/direct IP, DNS cache chưa hết TTL, client retry hoặc scheduled caller, shared ingress còn backend, environment khác chưa đưa vào scope, hoặc synthetic monitor bị hiểu nhầm là business traffic.

Cách xử lý:
1. Xác định source/client identity/request path.
2. Đối chiếu access log và DNS.
3. Xác định owner của consumer.
4. Chuyển consumer hoặc xác nhận retirement.
5. Cập nhật inventory/route plan.
6. Chạy lại traffic verification window.

### 29.2. Identity vẫn truy cập được

Nguyên nhân: token chưa hết TTL, role binding ở account/region khác, group membership cấp quyền gián tiếp, cached session/refresh token, credential phía provider chưa revoke hoặc CI runner giữ credential cũ.

Cách xử lý:
1. Tra principal và authorization path.
2. Revoke đúng grant/session/token.
3. Rotate credential nếu cần.
4. Kiểm tra policy propagation.
5. Chạy negative access test lại.
6. Kiểm tra positive controls để tránh ảnh hưởng shared users.

### 29.3. Data deletion bị từ chối

Nguyên nhân: retention chưa hết, legal hold active, data owner chưa approve, backup dependency còn tồn tại, dataset thuộc shared owner hoặc deletion scope quá rộng.

Cách xử lý:
- Giữ data và gán retention owner.
- Tách dataset shared.
- Hoàn tất export/restore test.
- Xin approval đúng thẩm quyền.
- Tạo follow-up theo ngày eligible.
- Không override bằng quyền operator.

### 29.4. Resource vẫn tồn tại

Nguyên nhân: delete operation pending/timeout, resource không có tag, provider eventual consistency, IaC/GitOps recreate resource, dependency còn attach hoặc resource shared/transferred.

Cách xử lý:
1. Query exact provider ID.
2. Kiểm tra operation state.
3. Kiểm tra ownership và dependency.
4. Kiểm tra desired state controllers.
5. Reconcile rồi retry đúng step nếu an toàn.
6. Nếu ownership không rõ, giữ lại và escalate.

### 29.5. Chi phí vẫn xuất hiện

Nguyên nhân: billing ingestion delay, snapshot/backup retained, static IP/load balancer còn tồn tại, license seat chưa giảm, shared cost allocation hoặc resource ở account/region khác.

Cách xử lý: đối chiếu provider inventory và billing line item; phân biệt usage hiện tại với delayed charge; gán owner/expiry cho retained asset; tạo FinOps follow-up; không tuyên bố zero cost khi chưa có billing evidence.

## Kết luận

Lab **Ngừng dịch vụ rồi xác minh quyền, dữ liệu và tài nguyên đã được xử lý đúng** thực hành một decommission workflow có owner, approval, dependency inventory, freeze, drain, data disposition, access revocation, resource cleanup và final verification. Việc ngừng một endpoint hoặc xóa deployment chỉ là một phần của quá trình; service chỉ được xem là retired khi quyền truy cập đã được thu hồi đúng phạm vi, dữ liệu được xử lý theo retention/legal policy, resource dedicated được release, shared resource được bảo toàn và catalog/audit phản ánh trạng thái thực.

Bằng chứng quan trọng nhất là sự đối chiếu độc lập giữa desired state và actual state: traffic không còn, negative access tests bị deny, positive controls vẫn hoạt động, data có disposition rõ, provider inventory không còn resource dedicated ngoài kế hoạch và mọi residual đều có owner/expiry. Với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, lab này giúp platform team và application owners biến decommission thành một workflow có thể lặp lại, audit được và hạn chế orphaned resources, credential tồn dư cùng chi phí sau khi service kết thúc vòng đời.








