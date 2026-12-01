# Công việc thất bại giữa chừng để lại tài nguyên mồ côi

## 1. Vì sao workflow thất bại có thể để lại tài nguyên mồ côi?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một yêu cầu tạo service có thể tạo repository, database, queue, identity binding, DNS record, secret reference, namespace và deployment trên nhiều hệ thống khác nhau. Mỗi hệ thống commit độc lập; workflow orchestration chỉ điều phối các bước chứ không thể mở một transaction chung với mọi provider.

Ví dụ, developer yêu cầu tạo một API service. Platform tạo repository, database và workload identity thành công. Bước deploy thất bại vì image không qua admission policy. Workflow dừng ở trạng thái FAILED nhưng database, repository và identity vẫn tồn tại. Nếu không có ownership record, lifecycle state và recovery path, các tài nguyên này trở thành tài nguyên mồ côi: vẫn tiêu tốn chi phí, mở rộng bề mặt tấn công, gây nhầm lẫn cho người vận hành hoặc bị xóa nhầm khi một quy trình cleanup khác chạy.

**Một operation thất bại không tự động làm cho các side effect trước đó biến mất.** IDP phải biết tài nguyên nào đã được tạo, bởi operation nào, ai sở hữu, có consumer hay dữ liệu không, và hành động an toàn tiếp theo là gì. Cleanup chỉ là một trong nhiều kết quả có thể có; có trường hợp cần giữ lại, adopt, reconcile hoặc chuyển manual review.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt orphan resource, abandoned resource, unmanaged resource và dangling reference.
2. Giải thích các failure window tạo resource mồ côi trong workflow phân tán.
3. Thiết kế ownership/provenance metadata và inventory đa provider.
4. Phát hiện resource không còn được quản lý mà không dựa vào tên đơn lẻ.
5. Phân loại resource theo data, consumer, owner và lifecycle trước khi xử lý.
6. Thiết kế quarantine, adoption, reconciliation và cleanup có precondition.
7. Dùng idempotency, lease, finalizer và state transition để tránh cleanup trùng.
8. Xây guardrails, audit, metrics, test và incident runbook cho orphan resources.

## 2. Orphan resource là gì?

Orphan resource là tài nguyên vẫn tồn tại trong provider hoặc runtime nhưng không còn một quan hệ quản lý hợp lệ, có thể xác minh với resource intent, owner hoặc lifecycle operation tương ứng.

Ví dụ:
- Database tồn tại nhưng component record đã bị xóa.
- PersistentVolumeClaim bị xóa nhưng cloud disk vẫn còn.
- DNS record trỏ tới load balancer không còn được catalog quản lý.
- Cloud IAM role được tạo trong provisioning nhưng binding step thất bại.
- Repository được scaffold nhưng workflow không ghi lại repository URL.
- Queue còn tồn tại sau khi service owner retire service.
- Secret/certificate binding còn hiệu lực dù workload đã bị xóa.
- Load balancer hoặc IP được cấp nhưng deploy step chưa hoàn thành.

Orphan không đồng nghĩa với resource không hoạt động. Một database có traffic và chứa dữ liệu có thể bị mất mapping quản lý nhưng vẫn phục vụ production. Ngược lại, một resource không có traffic trong vài ngày có thể là môi trường preview hợp lệ đang chờ người dùng.

## 3. Phân biệt orphan, abandoned, unmanaged và dangling reference

Phân loại đúng giúp chọn hành động phù hợp.

| Khái niệm | Ý nghĩa | Ví dụ | Hành động ban đầu |
| --- | --- | --- | --- |
| Orphan resource | Resource không còn owner/management relation hợp lệ | Database không có catalog binding | Investigate và xác minh ownership |
| Abandoned resource | Owner vẫn biết resource nhưng không còn nhu cầu sử dụng | Preview environment hết hạn | Xác nhận retention rồi retire |
| Unmanaged resource | Resource tồn tại ngoài lifecycle của IDP | Database tạo thủ công trên cloud | Discover, classify và cân nhắc import |
| Dangling reference | Metadata trỏ tới resource không còn tồn tại | Catalog lưu volume ID đã bị xóa | Reconcile reference |
| Temporarily unobserved | Controller chưa đọc được resource do outage/stale read | Provider API trả timeout | Giữ nguyên, retry readback |
| Shared resource | Nhiều consumer cùng sử dụng | Shared DNS zone hoặc queue cluster | Quản theo owner chung, không cleanup theo một service |

Không gắn nhãn orphan chỉ vì một lần query không thấy resource hoặc catalog record thiếu field. Cần evidence từ nhiều nguồn và thời gian quan sát phù hợp.

## 4. Những failure window tạo ra orphan resources

Resource mồ côi thường xuất hiện ở ranh giới giữa side effect bên ngoài và việc ghi nhận kết quả vào control plane.

### Failure windows

1. Workflow ghi step intent nhưng worker crash trước provider call.
2. Provider nhận request, tạo resource nhưng response bị mất.
3. Provider trả success nhưng worker crash trước khi lưu resource ID.
4. Resource được tạo và lưu ID, nhưng event tiếp theo không được publish.
5. Bước sau thất bại và compensation chưa được chạy.
6. Compensation chạy nhưng provider timeout, kết quả không rõ.
7. Operation bị cancel trong khi provider operation vẫn đang chạy.
8. Catalog/service record bị xóa trước khi provider resources được retire.
9. Owner/team bị đổi nhưng ownership mapping không được cập nhật.
10. Controller hoặc adapter bị rollback, không còn nhận diện resource schema mới.

### Failure path minh họa

~~~mermaid
flowchart TD
    A[Create service request] --> B[Create repository]
    B --> C[Provision database]
    C --> D[Persist provider resource ID]
    D --> E[Create identity binding]
    E --> F[Deploy workload]
    F --> G{Health check}
    G -->|Pass| H[Mark service READY]
    G -->|Fail| I[Start recovery]
    I --> J{Compensation safe?}
    J -->|Yes| K[Retire eligible resources]
    J -->|No or unknown| L[Quarantine and owner review]
~~~

Mỗi boundary cần một operation record đủ bền để recovery biết bước nào đã commit và resource nào cần được kiểm tra.

## 5. Tài nguyên mồ côi gây ra những rủi ro gì?

### Chi phí và capacity

- Database, disk, IP, load balancer và node pool tiếp tục tính phí.
- Quota bị chiếm khiến request hợp lệ khác thất bại.
- Queue, bucket và log volume tăng dung lượng.
- Preview environments không được retire làm tăng chi phí nền tảng.

### Security

- IAM role hoặc service account còn quyền truy cập.
- Secret/certificate còn hiệu lực sau khi workload biến mất.
- DNS record trỏ tới endpoint không còn owner.
- Bucket hoặc database không còn được theo dõi policy.
- Firewall rule cũ mở đường truy cập không cần thiết.

### Reliability và vận hành

- Catalog hiển thị sai dependency hoặc owner.
- Provider inventory và IaC state lệch nhau.
- Tên resource bị tái sử dụng gây nhầm lẫn.
- Cleanup nhầm resource đang có consumer.
- Incident response không biết ai chịu trách nhiệm.

### Data governance

- Database hoặc object storage còn dữ liệu nhưng không có retention owner.
- Backup không được theo dõi.
- Dữ liệu bị xóa khi cleanup tự động.
- Legal hold hoặc retention policy bị bỏ qua.

## 6. Thiết kế ownership và provenance ngay từ lúc tạo resource

Mỗi resource được provision qua IDP nên có metadata để trả lời: ai yêu cầu, operation nào tạo, capability nào sở hữu và resource thuộc lifecycle nào.

### Metadata tối thiểu

- Stable resource ID từ provider.
- Logical resource reference trong catalog.
- Operation ID và step ID.
- Service/component owner.
- Tenant, environment, account/project, region.
- Resource kind và capability owner.
- Created timestamp và last verified timestamp.
- Config/profile version hoặc provider adapter version.
- Lifecycle state và retention class.
- Cleanup policy/reference.
- Adoption state nếu resource được handoff.

### Tagging minh họa

~~~yaml
metadata:
  tags:
    idp.managed: "true"
    idp.module: "database-provisioning"
    idp.serviceRef: "component:default/orders-api"
    idp.ownerRef: "group:default/team-checkout"
    idp.operationId: "op-01JQ9K8D"
    idp.environment: "production"
    idp.lifecycle: "active"
    idp.createdAt: "2026-12-01T10:00:00Z"
~~~

Tag chỉ là evidence, không phải authority tuyệt đối. User hoặc automation khác có thể sửa/xóa tag. Control plane cần giữ ownership record riêng và đối chiếu provider metadata.

## 7. Resource identity phải ổn định

Không dùng display name làm identity duy nhất.

Một database tên orders có thể tồn tại ở nhiều account, project, region hoặc environment. Một repository có thể được rename. Một DNS record có thể đổi target. Identity nên gồm:
- Provider type.
- Account/project/subscription.
- Region/zone nếu có.
- Resource kind.
- Immutable provider ID.
- Logical ID trong IDP.
- Tenant/service ownership context.

Nếu provider không có immutable ID ổn định, cần composite key được tài liệu hóa và có quy tắc xử lý rename/recreate. Không tự động match resource chỉ bằng tên gần giống.

## 8. Resource lifecycle phải có trạng thái rõ

Lifecycle state giúp phân biệt resource đang provision, đang dùng, chờ retire hay đang recovery.

| State | Ý nghĩa |
| --- | --- |
| REQUESTED | Intent đã được chấp nhận |
| PROVISIONING | Provider operation đang chạy |
| ACTIVE | Resource đã được xác minh và có owner |
| DEGRADED | Resource tồn tại nhưng health/management có vấn đề |
| ORPHAN_SUSPECTED | Có dấu hiệu mất liên kết quản lý |
| QUARANTINED | Đã hạn chế thay đổi tự động trong lúc điều tra |
| ADOPTION_PENDING | Có owner đề nghị nhận quản lý |
| RETIRING | Đã được duyệt retire và đang xử lý |
| DELETED | Provider xác nhận resource đã xóa |
| RECOVERY_REQUIRED | Cần operator xử lý |
| UNKNOWN | Chưa đủ evidence để kết luận |

Không chuyển thẳng từ timeout sang DELETED hoặc từ catalog record missing sang RETIRING. Mỗi transition cần actor/controller, reason, expected revision và evidence.

## 9. Xây inventory đa nguồn

Phát hiện orphan cần kết hợp nhiều nguồn vì không nguồn nào phản ánh đầy đủ actual state.

### Nguồn dữ liệu

- Service catalog: component, owner, dependency và lifecycle.
- Provisioning operation store: request, step, attempts, provider IDs.
- IaC state backend: logical address và provider resource mapping.
- Provider APIs: actual resources, tags, status và creation metadata.
- Kubernetes API: objects, owner references, labels, finalizers và PVC/PV.
- Cloud asset inventory: account, project, region, resource kind.
- Secrets/identity manager: bindings, credential versions và last-used data.
- DNS/network inventory: records, routes, load balancer targets.
- Billing/cost data: resource spend và charge owner.
- Audit log: actor, operation, resource mutation và deletion history.

Inventory record cần ghi nguồn, thời điểm đọc, revision và mức tin cậy. Dữ liệu cũ không được trình bày như actual state hiện tại.

## 10. Discovery phải chịu được eventual consistency

Provider inventory và control plane có thể cập nhật chậm. Một resource vừa được tạo có thể chưa xuất hiện trong asset inventory; một resource vừa xóa có thể còn trong cache.

### Discovery safeguards

- Ghi last successful scan và provider watermark.
- Dùng direct readback cho resource nghi vấn quan trọng.
- Phân biệt NOT_FOUND authoritative với stale/partial response.
- Retry read-only với backoff.
- Đối chiếu provider request ID và operation ID.
- Không chạy destructive cleanup từ một lần scan thất bại.
- Đưa inventory source stale vào trạng thái UNKNOWN.
- Có grace period sau provisioning/deletion.

Nếu provider API unavailable, discovery job phải báo coverage degraded thay vì kết luận tất cả resource không có owner đều là orphan.

## 11. Orphan detection bằng reconciliation

Reconciliation so sánh các nguồn authority để phát hiện mismatch.

### Các dạng mismatch

- Provider resource có ID nhưng không có control-plane mapping.
- Catalog binding trỏ tới provider ID không còn tồn tại.
- Operation terminal FAILED nhưng resource vẫn ACTIVE.
- IaC state không có resource mà provider inventory có.
- Provider tag owner khác catalog owner.
- Resource đã quá TTL nhưng vẫn có consumer.
- Secret binding tồn tại sau khi workload đã retire.
- PVC/PV hoặc cloud disk còn sau khi namespace bị xóa.

### Detection rule minh họa

~~~yaml
rule:
  name: provider-resource-without-owner
  resourceKinds:
    - database
    - object-storage
    - load-balancer
  conditions:
    providerResourceExists: true
    controlPlaneOwnerMissing: true
    lastObservedAgeHours:
      greaterThan: 24
  action:
    type: ORPHAN_SUSPECTED
    requireDirectReadback: true
    autoDelete: false
~~~

Rule chỉ tạo suspicion và yêu cầu xác minh. Không dùng detection rule làm lệnh xóa.

## 12. Phân loại theo mức độ rủi ro trước khi hành động

Không phải mọi orphan resource đều có cùng mức nguy hiểm.

| Risk class | Đặc điểm | Hướng xử lý |
| --- | --- | --- |
| Low | Sandbox rỗng, không consumer, TTL hết | Có thể vào quarantine rồi cleanup tự động theo policy |
| Medium | Resource dev/staging, owner biết nhưng mapping thiếu | Xác minh owner, adopt hoặc retire |
| High | Production resource, có traffic hoặc dependency | Giữ nguyên, incident/owner review |
| Critical | Có data nhạy cảm, identity hoặc security exposure | Escalate Security/Data Owner, kiểm soát truy cập ngay |
| Unknown | Evidence thiếu, provider stale hoặc owner ambiguous | Không destructive action; tiếp tục discovery/manual review |

Risk phải xét data classification, internet exposure, identity privileges, consumer count, criticality và reversibility; không chỉ xét giá trị hóa đơn.

## 13. Quarantine trước khi cleanup

Quarantine là giai đoạn hạn chế thay đổi để điều tra và bảo toàn resource.

### Quarantine có thể gồm

- Gắn trạng thái ORPHAN_SUSPECTED/QUARANTINED trong control plane.
- Chặn workflow khác adopt hoặc delete tự động.
- Tạm dừng controller action có khả năng destructive.
- Giữ resource và data nguyên trạng.
- Thu thập provider readback, tags, usage và audit.
- Thông báo owner theo contact route đã xác minh.
- Đặt thời hạn review và escalation.

Quarantine không nhất thiết là disable traffic hoặc revoke mọi quyền. Với production database đang phục vụ traffic, hành động đó có thể gây outage. Chọn biện pháp containment theo threat model và owner.

## 14. Quy trình xác minh owner

Tìm owner qua nhiều bằng chứng:
1. Operation creator và service owner tại thời điểm tạo.
2. Provider tags và resource ID.
3. Catalog history/audit events.
4. IaC repository/state mapping.
5. Billing account/cost center.
6. Network/DNS consumer references.
7. Secret/identity bindings.
8. Service team và dependency graph.

Nếu hai nguồn mâu thuẫn, không chọn nguồn mới nhất một cách máy móc. Xác định source of truth cho loại metadata đó và ghi provenance. Resource có nhiều consumer cần owner chung hoặc dependency owner được xác nhận.

## 15. Adoption: nhận lại resource mồ côi vào quản lý

Một resource có thể bị orphan do control-plane record bị mất, migration lỗi hoặc service owner thay đổi. Nếu resource vẫn hợp lệ, adoption thường an toàn hơn delete.

### Adoption workflow

1. Discover provider resource và immutable ID.
2. Xác minh account/project, region và resource kind.
3. Xác định owner/tenant và data classification.
4. Kiểm tra có consumer, traffic hoặc data không.
5. Kiểm tra policy, encryption, backup và network exposure.
6. Tạo logical resource record trong IDP.
7. Import/rebind vào IaC/state backend theo contract.
8. Ghi provenance: discovered/imported, không giả vờ resource mới được tạo.
9. Chạy read-only plan/reconciliation.
10. Chỉ cho controller mutate sau khi owner sign-off và invariants pass.

### Adoption record minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ResourceAdoption
metadata:
  adoptionId: adopt-2026-014
spec:
  providerResourceId: db-882
  resourceKind: database
  account: prod-account-a
  region: region-a
  ownerRef: group:default/team-checkout
  source: orphan-recovery
  evidence:
    - provider-readback-882
    - audit-operation-1192
status:
  phase: VERIFIED
~~~

Không tự động import resource có owner/data ambiguous. Adoption thay đổi control-plane ownership, cần audit và authorization.

## 16. Cleanup phải có preconditions

Cleanup là destructive operation. Trước khi xóa, phải chứng minh resource thuộc scope và không còn nghĩa vụ giữ lại.

### Preconditions

- Provider resource ID khớp inventory snapshot.
- Ownership/provenance được xác minh.
- Không có active consumer hoặc dependency.
- Không có traffic/connection quan trọng.
- Data retention/legal hold cho phép xóa.
- Backup/restore requirement đã được đáp ứng.
- Resource không shared.
- Resource không được adopt hoặc thay đổi sau khi review.
- Cleanup approval/policy hợp lệ.
- Expected generation/revision vẫn khớp ngay trước delete.

Nếu bất kỳ precondition nào unknown, dừng cleanup và chuyển manual review.

## 17. Hai pha cleanup: mark rồi delete

Tránh xóa ngay khi detection job phát hiện orphan.

### Phase 1 — Mark/Quarantine

- Đánh dấu ORPHAN_SUSPECTED.
- Ghi reason và evidence.
- Gửi owner notification.
- Chờ grace period.
- Chạy consumer/usage checks.
- Cho owner claim/adopt hoặc yêu cầu giữ.

### Phase 2 — Delete có kiểm soát

- Revalidate mọi precondition.
- Tạo cleanup operation riêng.
- Dùng idempotency key.
- Gọi provider delete.
- Poll tới trạng thái terminal.
- Readback xác nhận resource không còn.
- Cập nhật control-plane và audit.
- Nếu provider timeout, chuyển UNKNOWN và reconcile trước retry.

Không coi HTTP 202 hoặc delete request accepted là resource đã bị xóa.

## 18. Không xóa resource chỉ vì không có traffic

Một resource có thể không có request trong thời gian dài nhưng vẫn cần thiết:
- Database phục vụ batch theo lịch.
- Bucket giữ backup hoặc evidence.
- DNS record phục vụ failover.
- Queue chờ event theo mùa.
- Certificate dùng cho integration ít hoạt động.
- Disaster recovery replica.
- Warm standby hoặc reserved capacity.

Sử dụng telemetry theo chu kỳ nghiệp vụ, scheduled workload, retention class và owner confirmation. “No traffic” là một tín hiệu, không phải bằng chứng đủ để delete.

## 19. Xử lý resource chứa dữ liệu

Database, object storage, volume, queue và backup cần chính sách riêng.

### Data safety checks

- Data classification và retention owner.
- Backup/snapshot hiện có và restore test.
- Legal hold hoặc retention lock.
- Replication/backup dependency.
- Consumer và writer inventory.
- Last successful access/write theo thời gian phù hợp.
- Encryption key lifecycle.
- Export/archive requirement.
- Data deletion approval và evidence.

Nếu không xác định được data owner, không tự xóa. Giữ resource trong quarantine với quyền truy cập được kiểm soát và escalte tới Data Governance/owner authority.

## 20. Identity, secrets và security resources

Một số orphan resource có thể tạo rủi ro bảo mật lớn dù chi phí thấp.

### Identity bindings

- Xác định workload nào còn dùng binding.
- Kiểm tra last-used/credential activity trong giới hạn dữ liệu.
- Revoke binding dư thừa theo change có kiểm soát.
- Xác minh không có workload hợp lệ bị mất quyền.
- Kiểm tra role/policy attachment còn lại.

### Secrets và certificates

- Phân biệt secret object với secret reference.
- Kiểm tra consumer và rotation state.
- Revoke credential đã compromise.
- Không restore secret cũ chỉ để rollback.
- Không ghi secret value vào orphan inventory.
- Xác minh certificate trust và expiry.

### Network/DNS

- Xác định target và traffic.
- Kiểm tra shared route/load balancer.
- Drain/cutover trước khi remove record đang nhận traffic.
- Giữ management path và break-glass access.
- Không dùng allow-all làm cleanup/recovery shortcut.

## 21. Kubernetes orphan resources

Kubernetes có nhiều loại object với ownership và deletion semantics khác nhau.

### Ví dụ

- Pod/ReplicaSet không còn owner reference.
- PVC còn tồn tại sau khi workload/namespace bị xóa.
- PersistentVolume có reclaim policy Retain.
- LoadBalancer Service bị xóa nhưng provider LB chưa cleanup.
- Namespace finalizer bị kẹt.
- Secret/configmap không còn consumer.
- CRD object không còn controller tương thích.

### Cách điều tra

- Kiểm tra ownerReferences, labels, annotations và finalizers.
- Đối chiếu namespace/service catalog owner.
- Kiểm tra PVC/PV binding và reclaim policy.
- Query cloud provider cho disk/LB thực tế.
- Xem controller events và deletion timestamps.
- Xác định shared resources trước khi cleanup.

Không xóa PV hoặc volume chỉ vì PVC đã biến mất. Reclaim policy và data retention quyết định hành động.

## 22. Git repository và CI resources

Repository scaffold có thể bị bỏ lại khi provisioning thất bại.

### Kiểm tra

- Repo có commit ngoài template không?
- Có collaborator, branch protection hoặc open PR không?
- Webhook/CI runner còn hoạt động không?
- Repo có release/artifact reference không?
- Có audit/retention requirement không?
- Team owner đã nhận repo chưa?

Repo trống do workflow tạo có thể được archive sau grace period. Repo có developer commit phải được owner review; không xóa tự động chỉ vì catalog record thiếu.

## 23. DNS, load balancer và network artifacts

Network artifacts có thể còn nhận traffic dù service record đã biến mất.

### Detection

- DNS record trỏ tới target không có owner.
- Load balancer không còn service binding.
- IP allocation không có reference.
- Firewall rule không có change owner.
- Route/gateway còn target cũ.
- Certificate binding không còn consumer.

### Safe cleanup

1. Kiểm tra traffic và DNS TTL.
2. Xác định shared target.
3. Xác minh owner/operation provenance.
4. Drain hoặc cutover nếu còn traffic.
5. Remove theo dependency order.
6. Verify propagation và health.
7. Giữ rollback window nếu có thể.

Một DNS record đã bị xóa ở provider authoritative vẫn có thể còn trong cache. Verification phải xét propagation semantics.

## 24. TTL và lease không thay thế ownership

TTL hữu ích cho ephemeral resources nhưng không đủ để quyết định cleanup.

- **TTL:** thời điểm resource được xem xét hết hạn.
- **Lease:** quyền sử dụng/claim có thời hạn và renewal semantics.
- **Ownership:** ai chịu trách nhiệm và có quyền quyết định.
- **Retention:** thời gian dữ liệu phải được giữ.
- **Lifecycle:** trạng thái và transition được phép.

Một database có TTL preview vẫn cần kiểm tra owner adoption, active connection, data và legal hold trước delete. Lease hết hạn không chứng minh resource vô chủ.

### Ephemeral resource metadata

~~~yaml
lifecycle:
  class: preview
  expiresAt: "2026-12-03T10:00:00Z"
  ownerRef: group:default/team-checkout
  renewable: true
  cleanupPolicy: preview-environment-v2
  gracePeriodHours: 24
~~~

Expiry chỉ mở đầu quy trình retire; cleanup controller cần revalidate preconditions.

## 25. Finalizer và cleanup workflow

Finalizer cho phép controller thực hiện cleanup external resource trước khi object bị xóa hoàn toàn.

### Nguyên tắc

- Finalizer owner và contract phải rõ.
- Cleanup operation có thể retry và idempotent.
- Provider timeout dẫn tới UNKNOWN, không xóa finalizer ngay.
- Finalizer không bị remove thủ công để che resource leak.
- Controller version mới/cũ phải hiểu finalizer hiện hữu.
- Có alert cho finalizer backlog và age.
- Có manual override được audit.

Finalizer có thể giữ object ở terminating trong thời gian dài. Điều này tốt hơn việc xóa metadata rồi mất dấu external resource, nhưng cần runbook và owner để xử lý stuck finalizer.

## 26. Compensation khi provisioning thất bại

Workflow orchestration nên xác định compensation cho từng side effect trước khi triển khai.

| Step đã hoàn tất | Failure ở bước sau | Hành động bù có thể có |
| --- | --- | --- |
| Catalog record | Repository create fail | Giữ record FAILED để audit hoặc mark retryable |
| Repository | Database provision fail | Archive nếu repo trống; giữ nếu có commit |
| Database | Identity binding fail | Giữ/quarantine hoặc delete nếu chưa có data và policy cho phép |
| Identity binding | Deploy fail | Revoke nếu chưa được workload dùng |
| DNS record | Health check fail | Remove sau khi xác minh không có traffic |
| Load balancer | Catalog update fail | Rebind/import thay vì tạo LB mới |
| Secret reference | Workload setup fail | Revoke/retire version theo rotation policy |

Không dùng một hàm cleanup chung cho mọi resource kind. Compensation cần resource-specific preconditions, retention semantics và owner approval.

## 27. Idempotency và concurrency trong orphan cleanup

Cleanup job có thể chạy nhiều lần, chạy song song hoặc bị retry sau timeout.

### Idempotency requirements

- Cleanup operation có stable ID.
- Cùng resource ID và cleanup generation chỉ có một logical delete.
- Repeated delete trả về trạng thái đã xóa hoặc đang xóa.
- Resource mới cùng tên không bị nhầm với resource cũ.
- Expected revision ngăn stale cleanup.
- Lease/fencing ngăn worker cũ commit.
- Cleanup không chạy nếu resource đã được adopted hoặc owner claim.
- Provider timeout dẫn tới readback/reconciliation trước retry.

### Conditional delete

~~~text
DELETE resource
  WHERE providerResourceId = expected_id
    AND ownerOperationId = expected_operation
    AND lifecycleGeneration = expected_generation
    AND adoptionState != ADOPTED
~~~

Đây là pseudocode mô tả precondition, không phải câu lệnh SQL dùng trực tiếp. Provider API có thể cần adapter-side checks và control-plane compare-and-set.

## 28. Cost attribution và ưu tiên xử lý

Không phải orphan resource nào cũng cần xử lý theo thứ tự chi phí cao nhất.

### Cost dimensions

- Monthly spend estimate.
- Resource class/size.
- Idle capacity.
- Storage growth.
- Egress/network charges.
- Reserved commitment.
- Quota consumption.
- Cost owner/team.
- Data/security criticality.

Ưu tiên xử lý theo risk tổng hợp: security exposure, data retention, production dependency, cost và operational impact. Một IAM role dư quyền có thể cần xử lý trước một disk rẻ nhưng không chứa dữ liệu nhạy cảm.

### Metrics

- Orphan suspected count/age.
- Verified orphan count.
- Quarantined/adopted/cleaned count.
- Estimated monthly waste.
- Orphan resources by kind/account/region.
- Unowned production resources.
- Cleanup failure/unknown rate.
- Mean time to assign owner.
- Mean time to safe resolution.
- Resource recreation/duplicate rate after cleanup.

Không coi “số resource đã xóa” là KPI chính; chỉ số đó có thể khuyến khích cleanup quá mức.

## 29. Security model cho discovery và cleanup automation

Discovery cần quyền read rộng vừa đủ; cleanup cần quyền write/delete hẹp và có kiểm soát.

### Separation of duties

- Discovery service: read-only provider inventory.
- Classifier: đọc metadata cần thiết, tạo ORPHAN_SUSPECTED.
- Owner: claim/adopt hoặc xác nhận retire theo quyền.
- Cleanup executor: chỉ delete loại resource đã được policy cho phép.
- Security/Data Owner: duyệt resource critical/sensitive.
- Auditor: xem evidence và action history.

### Controls

- Least-privilege provider role.
- Account/region allowlist.
- Resource kind allowlist.
- Deny-by-default cho production/data-bearing resources.
- Approval cho destructive action.
- Dry-run mode mặc định.
- Rate limit và max resources per batch.
- Immutable audit record.
- Break-glass có expiry và incident reference.

Không để discovery worker dùng credential có quyền xóa toàn bộ cloud account.

## 30. Runbook xử lý orphan suspected

### Phase A — Confirm

1. Mở recovery case và gán owner điều phối.
2. Xác nhận inventory source còn fresh.
3. Query provider bằng immutable resource ID.
4. Đối chiếu operation, catalog, IaC state và audit.
5. Kiểm tra consumer, traffic, data và retention.

### Phase B — Contain

1. Đánh dấu ORPHAN_SUSPECTED/QUARANTINED.
2. Chặn destructive automation liên quan.
3. Giữ nguyên data và resource.
4. Hạn chế quyền dư thừa nếu có security exposure và có phương án an toàn.
5. Thông báo owner/capability team.

### Phase C — Decide

Chọn một trong các hướng:
- Rebind/reconcile nếu mapping bị mất.
- Adopt nếu resource hợp lệ và owner nhận quản lý.
- Retain nếu có data/consumer/retention obligation.
- Retire nếu owner xác nhận không còn nhu cầu.
- Delete nếu mọi precondition và approval đạt.
- Manual review nếu evidence chưa đủ.

### Phase D — Execute and verify

1. Tạo operation riêng với idempotency key.
2. Revalidate expected revision và ownership.
3. Thực hiện action theo resource-specific policy.
4. Poll/readback provider.
5. Cập nhật catalog/IaC state/operation history.
6. Kiểm tra không có dangling references hoặc duplicate resources.
7. Đóng recovery case với evidence.

## 31. Automation maturity: từ report-only tới cleanup

Không bật auto-delete ngay khi phát hiện orphan.

| Maturity | Behavior | Điều kiện tiến cấp |
| --- | --- | --- |
| 0. Inventory | Chỉ liệt kê resource và evidence | Coverage/identity đủ tin cậy |
| 1. Report-only | Tạo suspected orphan report | False positive được đo |
| 2. Owner notification | Gửi claim/adopt/retire request | Ownership route đúng |
| 3. Quarantine | Hạn chế thay đổi tự động | Quarantine semantics được test |
| 4. Approved cleanup | Executor chạy sau approval | Preconditions và audit đạt |
| 5. Narrow auto-cleanup | Tự xóa cohort low-risk đã allowlist | Rehearsal, rollback/restore và stop control hoạt động |

Mỗi cấp cần có kill switch, rate limit, audit và metric false-positive. Tự động hóa chỉ nên mở rộng khi evidence chứng minh an toàn.

## 32. Kiểm thử orphan detection và cleanup

### Unit tests

- Resource không có owner.
- Operation FAILED nhưng provider resource tồn tại.
- Provider ID mismatch.
- TTL hết nhưng owner đã renew.
- Resource có adoption record.
- Shared resource có nhiều consumers.
- Legal hold ngăn delete.
- Expected generation thay đổi trước cleanup.

### Integration/fault tests

- Provider create commit nhưng response timeout.
- Control-plane DB mất record sau provider create.
- Provider inventory stale hoặc partial.
- Cleanup request timeout sau delete commit.
- Duplicate cleanup event.
- Worker crash giữa delete và state update.
- Owner claim trong lúc cleanup đang chờ.
- Finalizer handler lỗi.
- Provider API rate limit.
- Resource bị thay đổi ngoài IDP.

### Assertions

- Không có duplicate create.
- Không delete khi owner/data/consumer chưa rõ.
- Adoption giữ nguyên provider resource ID.
- Cleanup chỉ xóa đúng resource generation.
- Unknown outcome được reconcile.
- Catalog và provider state cuối cùng nhất quán.
- Mọi destructive action có audit evidence.

## 33. Case study: database và identity bị bỏ lại sau deployment failure

**Bối cảnh:** Developer tạo orders-api qua IDP. Repository được tạo, database provision thành công, workload identity binding được cấp. Deployment bị admission policy từ chối vì image chưa có signature hợp lệ. Workflow đánh dấu FAILED nhưng hai resource cloud vẫn tồn tại.

### Bước 1 — Detection

Orphan scanner thấy operation FAILED đã quá grace period, database và identity binding vẫn có provider IDs nhưng catalog service chưa ở ACTIVE. Scanner tạo hai ORPHAN_SUSPECTED records; không xóa.

### Bước 2 — Verify

Platform Operations query provider:
- Database tồn tại, chưa có application connection hoặc data.
- Identity binding chưa được workload sử dụng.
- Repository có commit template nhưng chưa có developer commit.
- DNS record chưa được publish.
- Không có owner adoption event.

### Bước 3 — Owner decision

Service Owner xác nhận muốn sửa image và resume provisioning. Database được giữ lại trong thời gian ngắn để tránh tạo lại resource. Identity binding được kiểm tra policy và có thể giữ nếu chưa hết hạn. Catalog record chuyển sang RECOVERY_REQUIRED với next action rõ.

### Bước 4 — Resume

Developer publish image đã ký. Workflow mới liên kết operation cũ, reuse database theo resource ID, xác minh identity binding và tiếp tục deploy. Platform không tạo database thứ hai.

### Bước 5 — Verify

- Một logical database và một provider ID.
- Workload identity đúng owner/scope.
- Deployment health pass.
- Catalog dependency graph khớp actual resources.
- Operation cũ và mới có lineage rõ.
- Không còn orphan suspected records chưa giải quyết.

### Bước 6 — Learn

Platform bổ sung compensation policy cho database/identity, hiển thị reason code admission trong operation view và thêm test cho failure sau provision. Orphan scanner được giữ ở report-only cho đến khi false-positive rate và ownership evidence đạt ngưỡng.

## 34. Anti-pattern khi xử lý resource mồ côi

| Anti-pattern | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Xóa ngay sau khi operation FAILED | Xóa nhầm data hoặc resource đã adopt | Quarantine, verify và owner review |
| Match bằng tên resource | Nhầm account/region hoặc resource mới | Immutable provider ID và provenance |
| Coi timeout là create thất bại | Tạo resource trùng | UNKNOWN và provider readback |
| Chỉ dựa vào catalog | Bỏ sót resource provider thực tế | Multi-source inventory |
| Chỉ dựa vào provider tag | Tag bị mất/sửa | Đối chiếu operation, state và audit |
| Xóa resource không có traffic | Mất backup/batch/DR resource | Kiểm tra lifecycle và consumer |
| Dùng TTL làm quyền delete | Xóa resource owner đã gia hạn | Revalidate owner, lease và data |
| Cleanup bằng quyền admin toàn account | Blast radius lớn | Least privilege và allowlist |
| Bỏ finalizer để hết stuck | External resource bị orphan | Finalizer-aware recovery |
| Xóa catalog record trước resource | Mất ownership/provenance | Retire theo dependency order |
| Chỉ đo số resource đã xóa | Khuyến khích cleanup quá mức | Đo safe resolution và false positive |
| Không giữ audit | Không truy được ai đã xóa | Immutable operation evidence |

## 35. Checklist ngăn và xử lý orphan resources

### Phòng ngừa

- [ ] Mọi resource có stable provider ID và logical ID.
- [ ] Lưu operation ID, owner, tenant, environment và provenance.
- [ ] Mỗi step có idempotency key và recovery behavior.
- [ ] Workflow giữ durable state qua crash/timeout.
- [ ] Resource lifecycle và cleanup policy được định nghĩa.
- [ ] Shared resource có owner chung và consumer inventory.
- [ ] TTL/lease không thay thế ownership và retention.

### Phát hiện và phân loại

- [ ] Inventory kết hợp catalog, operation store, IaC và provider.
- [ ] Ghi freshness/watermark của từng nguồn.
- [ ] Có direct readback cho resource nghi vấn.
- [ ] Phân biệt orphan với abandoned/unmanaged/dangling reference.
- [ ] Kiểm tra consumer, traffic, data và security exposure.
- [ ] Có risk class và owner route.
- [ ] Không destructive action khi evidence unknown.

### Adoption và cleanup

- [ ] Adoption xác minh immutable ID, owner và data.
- [ ] Cleanup có preconditions và expected revision.
- [ ] Quarantine/grace period áp dụng theo risk.
- [ ] Data retention/legal hold được kiểm tra.
- [ ] Delete operation idempotent và có rate limit.
- [ ] Timeout sau delete được reconcile.
- [ ] Finalizer và provider state được verify.
- [ ] Catalog/IaC/provider state hội tụ sau action.

### Vận hành và cải tiến

- [ ] Dashboard có count, age, cost, risk và resolution state.
- [ ] Alert cho unowned production resources và security exposure.
- [ ] Recovery queue có owner/SLA.
- [ ] Discovery và cleanup dùng quyền tách biệt.
- [ ] Automation có dry-run, kill switch và audit.
- [ ] Test commit-then-timeout, duplicate, race và stale inventory.
- [ ] Post-incident review cập nhật failure matrix và policy.

### Câu hỏi tự luyện

1. Vì sao operation FAILED không chứng minh mọi resource đã được xóa?
2. Phân biệt orphan, abandoned, unmanaged và dangling reference.
3. Những failure window nào có thể làm mất resource mapping?
4. Vì sao provider tag không phải source of truth duy nhất?
5. Khi nào nên adopt thay vì delete?
6. Quarantine khác cleanup như thế nào?
7. Vì sao no traffic không đủ để kết luận resource không cần thiết?
8. TTL, lease, ownership và retention khác nhau ra sao?
9. Làm thế nào tránh cleanup nhầm resource mới cùng tên?
10. Vì sao finalizer không nên bị remove chỉ để giải phóng object?
11. Những preconditions nào cần có trước destructive cleanup?
12. Khi nào orphan automation cần chuyển manual review?

**Kết luận:** tài nguyên mồ côi là hệ quả có thể dự đoán của workflow phân tán, nơi provider side effect và control-plane state không commit trong cùng transaction. IDP cần ghi provenance từ lúc tạo, duy trì inventory đa nguồn, phân biệt orphan với resource tạm thời không quan sát được và xác minh actual provider state trước hành động. Hãy ưu tiên quarantine, adoption hoặc reconciliation khi ownership/data chưa rõ; chỉ cleanup sau khi preconditions, retention, consumer và approval đã được xác nhận. Automation cần idempotency, expected revision, least privilege, audit và kill switch. Thành công không phải là xóa được nhiều resource, mà là khôi phục ownership và lifecycle chính xác, giảm chi phí/rủi ro mà không làm mất dữ liệu hoặc gián đoạn workload hợp lệ.
