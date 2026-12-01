# Thu hồi môi trường mà không xóa nhầm tài nguyên hoặc dữ liệu dùng chung

Một team đóng pull request và yêu cầu IDP xóa preview environment. Controller thấy namespace đã hết hạn, xóa workload, rồi tiếp tục xóa database, queue, bucket và các quyền có cùng tiền tố orders-pr-217. Tuy nhiên database đó còn được một job kiểm thử khác sử dụng; queue là broker dùng chung; bucket chứa báo cáo cần giữ cho đợt kiểm toán; còn một workload mới vừa được tạo lại dưới cùng tên environment. Một thao tác cleanup tưởng đơn giản có thể gây mất dữ liệu, gián đoạn service và làm sai lệch bằng chứng vận hành.

**Thu hồi môi trường (environment decommissioning)** là quy trình kết thúc một environment và xử lý từng resource, binding, identity, dữ liệu và bằng chứng liên quan theo quyền sở hữu và chính sách vòng đời. Đây là một capability quan trọng của Internal Developer Platform (IDP): developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden paths, nhưng cũng cần có đường tự phục vụ để kết thúc môi trường một cách an toàn, có thể kiểm chứng và truy vết.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **sản phẩm nội bộ** kết nối service catalog, software templates, self-service API, policy guardrails, vận hành nền tảng và đo trải nghiệm developer. Bài này tập trung vào câu hỏi: **làm sao thu hồi đúng những gì thuộc môi trường cần kết thúc, trong khi bảo toàn shared resources, dữ liệu có retention và các môi trường khác?**

Nguyên tắc cốt lõi:

> **Xóa một environment không đồng nghĩa xóa mọi resource có tên giống nó. Mỗi thao tác phải dựa trên danh tính resource, ownership, consumer graph, deletion authority, data policy và bằng chứng trạng thái thực.**

## 1. Vì sao cleanup có thể gây sự cố nghiêm trọng?

Một environment có thể được tạo từ hàng chục resource ở nhiều control planes:

- Namespace, workload, service account, persistent volume và ingress.
- Managed database, schema, user, snapshot và backup.
- Queue, topic, consumer group, broker, DLQ và message retention.
- Bucket, object versions, CDN, DNS, load balancer và IP address.
- IAM roles, policies, service principals, workload identities và grants.
- Secrets, certificates, encryption keys và KMS grants.
- Logs, traces, test reports, artifacts và incident evidence.

Không phải tất cả đều có cùng owner, cùng vòng đời hoặc cùng quyền xóa. Một database có thể là shared instance với schema riêng của từng service. Một queue broker có thể được nhiều nhóm dùng chung, trong khi topic thuộc riêng một environment. Một snapshot có thể chứa dữ liệu nhạy cảm cần giữ theo retention dù preview đã kết thúc.

Cleanup sai có thể dẫn đến:

1. **Data loss:** xóa database, object versions, queue backlog hoặc snapshot còn cần thiết.
2. **Service outage:** xóa shared DNS, network route, broker hoặc identity mà consumer khác đang dùng.
3. **Security exposure:** chỉ xóa workload nhưng để lại public endpoint, IAM grant hoặc secret.
4. **Cost leakage:** xóa namespace nhưng để lại disks, IPs, database và load balancers.
5. **Audit gaps:** xóa logs hoặc release evidence cần cho incident/legal review.
6. **Race conditions:** cleanup worker cũ xóa tài nguyên của incarnation mới.
7. **Ownership disputes:** một team yêu cầu xóa tài nguyên thuộc team/provider khác.

Vì vậy **cleanup correctness** cần được xem là yêu cầu sản phẩm và vận hành, không phải script phụ chạy sau deploy.

## 2. Phân biệt environment, incarnation, resource và binding

Muốn xóa đúng, phải xác định chính xác đối tượng.

| Thực thể | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Service** | Thành phần logic và owner nghiệp vụ. | orders-api |
| **Environment** | Ngữ cảnh logic cho một mục đích. | orders-pr-217 |
| **Incarnation** | Một lần cấp cụ thể của environment. | orders-pr-217/run-04 |
| **Execution target** | Cluster/account/namespace nơi workload chạy. | cluster-test-a / namespace-217 |
| **Resource** | Tài nguyên do provider quản lý. | db-instance-628 |
| **Binding** | Quan hệ giữa consumer và resource. | orders-api preview dùng topic orders-test-217 |
| **Consumer** | Workload/service/job đang sử dụng resource. | orders-worker-test |
| **Owner** | Team/cá nhân có trách nhiệm theo policy. | team-checkout |
| **Retention record** | Quyết định giữ dữ liệu/evidence. | snapshot giữ tới ngày review |

**Environment ID không phải resource ID.** Tên environment có thể tái sử dụng, resource có thể được đổi tên hoặc chuyển provider, và nhiều environments có thể dùng chung một resource. Mỗi incarnation cần một ID riêng; mỗi resource phải được nhận diện bằng provider/account/region/tenant và ID có thẩm quyền.

### Ví dụ identity

~~~yaml
# Schema minh họa, không phải API/CRD chuẩn có sẵn.
environment:
  environmentId: orders-pr-217
  incarnationId: run-04
  generation: 12
  serviceId: orders-api
  ownerTeamId: team-checkout
resources:
  - provider: cloud-db
    account: sandbox-account-a
    region: region-a
    resourceId: db-628
    ownership: dedicated
    bindingId: bind-orders-preview-db
  - provider: messaging
    account: shared-platform
    region: region-a
    resourceId: broker-01
    ownership: shared
    bindingId: bind-orders-preview-topic
~~~

Tên provider, IDs và schema đều giả định. Điểm quan trọng là **resource ID và binding ID tách nhau**, cho phép gỡ một consumer mà không xóa tài nguyên dùng chung.

## 3. Phân loại tài nguyên trước khi decommission

Một quyết định cleanup cần biết resource thuộc loại nào.

| Loại | Đặc điểm | Hành động điển hình |
| --- | --- | --- |
| **Dedicated** | Được cấp riêng cho một incarnation và có deletion authority rõ. | Có thể xóa sau khi kiểm tra data/retention. |
| **Shared** | Có nhiều consumers hoặc được platform quản lý chung. | Gỡ binding/consumer của environment; giữ resource. |
| **Externally managed** | Do team/provider khác sở hữu hoặc quản lý. | Yêu cầu owner thực hiện hoặc chấp thuận. |
| **Retained** | Được giữ theo retention, incident, legal hoặc business policy. | Giữ trong scope và thời hạn đã duyệt. |
| **Ephemeral** | Tạo lại được, không mang state cần giữ. | Xóa theo TTL và policy. |
| **Stateful** | Chứa dữ liệu, backlog hoặc state vận hành. | Quiesce, backup/retention review và xác minh trước xóa. |
| **Unknown/unmanaged** | Không rõ owner, consumer hoặc nguồn tạo. | Điều tra; không xóa tự động. |

Một resource có thể vừa shared vừa stateful, hoặc dedicated nhưng retained. Vì vậy nên dùng **nhiều thuộc tính độc lập** thay vì một enum duy nhất để mô tả mọi đặc điểm.

### Phân loại không dựa trên tên

Tên orders-pr-217-db không chứng minh database thuộc riêng preview. Nó có thể là alias tới shared cluster, hoặc tên cũ đã được tái sử dụng. Cần kiểm tra provider resource ID, ownership binding, IaC state, consumer graph và metadata nguồn.

## 4. Ownership và deletion authority

**Người yêu cầu xóa environment không mặc nhiên có quyền xóa mọi resource liên quan.**

| Vai trò | Quyền/trách nhiệm |
| --- | --- |
| Environment owner | Yêu cầu kết thúc environment và xác nhận mục đích đã hoàn tất. |
| Service owner | Xác nhận ứng dụng, consumers và dependencies không còn cần. |
| Resource owner | Quyết định thao tác trên resource thuộc phạm vi quản lý. |
| Data owner/steward | Quyết định retention, deletion hoặc xử lý dữ liệu. |
| Platform operator | Chạy controller/workflow trong phạm vi được ủy quyền. |
| Security/incident/legal approver | Đặt hoặc gỡ hold, duyệt ngoại lệ theo policy. |
| Cost owner | Xác nhận attribution và trách nhiệm chi phí. |

Một team có thể được quyền xóa preview namespace và database dedicated được cấp qua template, nhưng không có quyền xóa broker dùng chung hoặc audit logs. Quyền nên được gắn với **resource type, ownership, action và scope**, không chỉ role EnvironmentAdmin.

### Metadata cần có trước khi cấp resource

- ownerTeamId, createdBy, managedBy.
- environmentId, incarnationId, bindingId.
- ownershipClass: dedicated/shared/external/retained.
- dataClassification và retentionPolicyRef nếu có dữ liệu.
- consumers hoặc reference tới dependency graph.
- deletionAuthority và cleanupContract.
- sourceRef: IaC run, provisioning request hoặc provider inventory.

Thiếu metadata là một vấn đề cần khắc phục ở provisioning path. Không thể sửa an toàn bằng cách đoán resource dựa vào tên khi cleanup chạy.

## 5. Dependency graph quyết định thứ tự và phạm vi xóa

Một resource có thể là dependency của nhiều services. Trước khi xóa cần biết **ai sử dụng nó, quan hệ nào sẽ bị gỡ và còn consumer nào sống**.

~~~mermaid
flowchart TB
    ENV["orders-pr-217 / incarnation run-04"]
    APP["orders-api preview"]
    DB["Dedicated test database db-628"]
    TOPIC["Dedicated topic orders-test-217"]
    BROKER["Shared broker broker-01"]
    BUCKET["Dedicated test bucket"]
    DNS["Preview DNS record"]
    ID["Workload identity"]
    OTHER["inventory-worker-test"]
    ENV --> APP
    ENV --> DB
    ENV --> TOPIC
    TOPIC --> BROKER
    ENV --> BUCKET
    ENV --> DNS
    ENV --> ID
    OTHER --> BROKER
~~~

Khi kết thúc orders-pr-217:

- Có thể dừng và xóa orders-api preview.
- Có thể xóa db-628 nếu database thật sự dedicated, data owner cho phép và không có retention.
- Có thể xóa topic riêng sau khi xử lý producer/consumer/backlog.
- Chỉ gỡ binding/topic consumer tương ứng; **không xóa broker-01** vì inventory-worker-test còn dùng.
- Có thể xóa bucket/DNS/identity nếu ownership và provider state xác nhận đúng incarnation.

### Đừng nhầm quan hệ với ownership

Một service uses database không có nghĩa service sở hữu database. Một environment created secret reference không có nghĩa được xóa secret gốc. Dependency graph cần biểu diễn loại cạnh: owns, provisions, consumes, publishes-to, grants-access, routes-to, retained-by.

## 6. Deletion plan: liệt kê hành động trước khi thực thi

Một plan cần thể hiện **resource cụ thể, hành động, căn cứ, dependencies, rủi ro, approver và kết quả mong đợi**.

~~~yaml
# Decommission plan minh họa.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentDecommissionPlan
metadata:
  environmentId: orders-pr-217
  incarnationId: run-04
spec:
  reason: pull-request-closed
  actions:
    - resourceRef: cloud://sandbox-a/region-a/namespace/ns-217
      action: delete
      ownership: dedicated
      verify: provider-not-found
    - resourceRef: cloud-db://sandbox-a/region-a/db-628
      action: delete
      ownership: dedicated
      preconditions:
        - no-active-consumers
        - data-retention-cleared
    - resourceRef: messaging://shared/broker-01/topic/orders-test-217
      action: delete-binding-and-topic
      ownership: shared-parent-dedicated-child
      preconditions:
        - producers-stopped
        - backlog-policy-satisfied
    - resourceRef: messaging://shared/broker-01
      action: retain
      ownership: shared
      reason: other-consumers-exist
  approval:
    resourceOwnerVerified: true
    dataOwnerVerified: true
~~~

Ví dụ dùng URI và schema giả định. Một plan thực cần provider IDs có thể gọi được, policy evaluation và nguồn evidence. Các approval fields không được tin từ YAML do client gửi; backend phải tự xác minh.

### Plan phải có cả những gì không xóa

Ghi rõ shared resource nào được giữ và binding nào được gỡ. Điều này giúp reviewer phát hiện scope xóa quá rộng, đồng thời giải thích vì sao một số chi phí hoặc tài nguyên vẫn còn sau khi environment kết thúc.

## 7. Dry-run và diff trước khi xóa

Dry-run tạo cơ hội phát hiện resource không thuộc environment hoặc còn consumer. Một bản plan có thể hiển thị:

- Resource sẽ xóa, detach, revoke, retain hoặc chuyển owner.
- Provider ID, region/account, resource owner và source.
- Consumers còn hoạt động và binding liên quan.
- Data classification, retention/backup status và holds.
- Shared parent resources sẽ được giữ.
- Tác động downtime, backlog, DNS, credentials và quota.
- Các điều kiện chưa xác minh hoặc provider APIs không sẵn sàng.

### Ví dụ diff

| Resource | Trạng thái hiện tại | Kế hoạch | Kết quả |
| --- | --- | --- | --- |
| ns-217 | Dedicated namespace | Delete | Xóa |
| db-628 | Dedicated DB, no consumers | Delete after data check | Chờ xác minh retention |
| topic-orders-217 | Topic riêng, backlog 42 | Drain/retain then delete | Chờ xử lý backlog |
| broker-01 | Shared, 4 consumers | Retain | Giữ |
| audit-bucket | Shared evidence store | Retain | Giữ |
| role-orders-217 | Dedicated identity role | Revoke/delete | Xác minh trust relationships |

**Dry-run không phải phép thử tuyệt đối.** Consumer có thể xuất hiện sau khi plan được tạo, provider state có thể thay đổi và event có thể đến muộn. Plan cần có thời gian hết hiệu lực, generation/fencing và kiểm tra preconditions ngay trước từng destructive action.

## 8. Hai pha: chuẩn bị và thực thi

Với resource có state hoặc blast radius lớn, nên tách **prepare** và **commit**:

1. **Prepare:** xác định scope, inventory, consumers, owners, retention, approvals và plan.
2. **Freeze/Quiesce:** chặn thay đổi mới hoặc yêu cầu binding mới trong lúc decommission.
3. **Revalidate:** kiểm tra plan vẫn đúng với generation và provider state mới nhất.
4. **Commit:** thực hiện từng action theo dependency order.
5. **Verify:** xác nhận deletion/detach/revoke ở nguồn có thẩm quyền.
6. **Finalize:** cập nhật catalog, audit, quota và trạng thái lifecycle.

~~~mermaid
sequenceDiagram
    actor Owner as Environment owner
    participant API as IDP lifecycle API
    participant PLAN as Planner / policy engine
    participant REG as Registry / dependency graph
    participant OPS as Cleanup controller
    participant CLOUD as Cloud / data / IAM providers
    Owner->>API: Request decommission
    API->>PLAN: Validate actor, scope and reason
    PLAN->>REG: Resolve incarnation, owners, bindings, consumers
    REG-->>PLAN: Resource graph + retention + holds
    PLAN-->>API: Dry-run plan + unresolved conditions
    API-->>Owner: Review and approvals
    Owner->>API: Confirm plan revision
    API->>PLAN: Revalidate generation and preconditions
    PLAN-->>API: Commit allowed / blocked
    API->>OPS: Execute approved actions
    OPS->>CLOUD: Detach / revoke / delete by provider ID
    CLOUD-->>OPS: Observed results
    OPS->>REG: Persist evidence and residual resources
    REG-->>API: Deleted / Retained / CleanupFailed
    API-->>Owner: Final status and audit links
~~~

Đây là mô hình workflow khái niệm. Một số hành động low-risk có thể tự động sau grace period, nhưng destructive actions với stateful/shared/retained resources cần kiểm soát phù hợp.

## 9. Freeze và quiesce trước khi xóa

Nếu resource còn ghi dữ liệu hoặc nhận traffic trong lúc cleanup, trạng thái có thể thay đổi giữa lúc plan và delete.

**Quiesce** có thể bao gồm:

- Chặn request mới hoặc đưa preview vào maintenance state.
- Dừng ingress/route tới workload.
- Ngừng producer trước khi drain queue.
- Tạm ngừng scheduler, CronJobs và background workers.
- Chờ active transactions hoặc jobs kết thúc theo timeout.
- Kiểm tra open connections và active consumers.
- Ngăn tạo binding/resource mới cho incarnation đang decommission.

Không nên force terminate mọi workload ngay lập tức. Với database migration, queue processing hoặc job dài, cần **graceful shutdown và deadline**. Nếu không thể quiesce an toàn, chuyển trạng thái sang blocked/needs-review thay vì giả vờ cleanup hoàn tất.

## 10. Shared resource: gỡ binding thay vì xóa parent

Đây là ranh giới quan trọng nhất trong cleanup:

| Resource pattern | Khi environment kết thúc |
| --- | --- |
| Shared DB server + dedicated database/schema | Gỡ credentials/binding; chỉ drop database/schema riêng sau owner/data checks. |
| Shared broker + dedicated topic | Dừng producer/consumer riêng, xử lý backlog, xóa topic nếu được phép; giữ broker. |
| Shared object bucket + prefix riêng | Xóa objects/versions thuộc prefix nếu ownership/retention xác minh; giữ bucket và policy dùng chung. |
| Shared VPC + dedicated security group | Gỡ rules/attachments riêng; giữ VPC và route dùng chung. |
| Shared Kubernetes cluster + namespace riêng | Xóa namespace objects; giữ cluster, shared controllers và node pools. |
| Shared secret manager + per-environment secret version | Revoke/delete đúng secret binding/version; giữ vault và keys dùng chung. |
| Shared DNS zone + preview record | Xóa record riêng; giữ zone và records của services khác. |

**Shared parent và dedicated child phải được quản lý thành hai resource IDs khác nhau.** Nếu provider chỉ cho thao tác trên parent, cleanup controller phải dùng API hỗ trợ phạm vi child hoặc chuyển sang owner workflow; không xóa parent để dọn một child.

## 11. Database: bảo vệ dữ liệu và schema

Database là loại resource cần thận trọng nhất vì delete có thể không đảo ngược.

### Trước khi xóa

1. Xác minh database ID, instance/cluster, account, region và owner.
2. Phân biệt dedicated database, schema riêng hay shared instance.
3. Kiểm tra active connections, jobs, replication, CDC và consumers.
4. Xác định data classification, source/lineage và purpose.
5. Kiểm tra backup/snapshot, retention, legal/incident holds.
6. Xác minh data owner và deletion authority.
7. Xác định có cần export/retain synthetic fixtures, migration evidence hay audit không.
8. Tạo plan cho users, roles, grants, schema và database.

### Dedicated database

Nếu database được cấp riêng, chứa synthetic data, không còn consumer, không có hold và policy cho phép, có thể xóa sau khi quiesce và xác minh. Backup của database cũng phải có lifecycle; không để snapshot tồn tại vô thời hạn ngoài inventory.

### Shared database server

Nếu environment chỉ có schema/database riêng trên server dùng chung:

- Chỉ thao tác trên schema/database thuộc binding.
- Thu hồi user/role riêng của environment.
- Kiểm tra grants không được chia sẻ với service khác.
- Giữ instance, backups và maintenance configuration do resource owner quản lý.
- Không drop database nếu một service khác còn consumer hoặc owner chưa xác nhận.

### Backup không tự động được giữ hoặc xóa

Backup có thể chứa cùng dữ liệu nhạy cảm như nguồn. Phải áp dụng classification, access, encryption, retention và deletion theo policy. **Snapshot để “phòng khi cần” cần owner, ngày review và lý do**, không phải mặc định giữ mãi.

## 12. Message broker, queue và event backlog

Xóa topic/queue khi còn message có thể làm mất sự kiện chưa xử lý hoặc phá khả năng replay.

### Cần xác định

- Topic/queue là dedicated hay shared.
- Producer và consumer identities nào đang bind.
- Backlog, offsets, retry queue và DLQ hiện có.
- Message retention và replay requirements.
- Payload classification và retention obligations.
- Consumer group có service/environment khác sử dụng không.

### Thứ tự xử lý tham khảo

1. Ngừng producer của incarnation cần xóa.
2. Xác nhận producer không còn gửi message.
3. Theo policy, drain, replay, archive hoặc expire backlog.
4. Dừng consumer riêng và ghi lại offsets/status cần giữ.
5. Gỡ IAM grants và consumer bindings.
6. Xóa topic/queue dedicated khi không còn consumer và retention cho phép.
7. Giữ broker/shared cluster.

Thứ tự cụ thể phụ thuộc semantics của broker và ứng dụng. Với event có thể replay từ nguồn khác, cách xử lý khác với queue chứa command một lần. Không mặc định drain là an toàn; cần hiểu duplicate, ordering và idempotency.

## 13. Object storage, volumes và snapshots

Object storage có thể giữ nhiều versions, delete markers, replicas, lifecycle archives và retention locks. Một lệnh delete object đơn giản chưa chắc xóa hết dữ liệu.

### Checklist

- Xác định bucket/container owner và resource ID.
- Xác định prefix/object set thuộc environment và kiểm tra ownership.
- Kiểm tra versioning, replication, archive tiers và legal holds.
- Kiểm tra logs, reports, exports, screenshots và test artifacts.
- Kiểm tra persistent volumes, snapshots và backup copies.
- Xác định encryption key/KMS grants và dependencies khác.
- Xóa đúng objects/versions theo provider semantics và policy.
- Đối soát bằng inventory/listing và deletion evidence.

Với shared bucket, **prefix naming không phải ranh giới bảo mật tuyệt đối**. IAM policy và object ownership cần đảm bảo team chỉ xóa được objects của mình. Nếu objects không có metadata ownership đáng tin cậy, chuyển review thay vì recursive delete theo prefix.

## 14. Kubernetes và external resources

Namespace là một scope hữu ích nhưng không chứa tất cả tài nguyên được tạo bởi workload.

### Resource cần inventory

- Namespaced objects: Deployment, StatefulSet, Service, Job, CronJob, ConfigMap, Secret, PVC.
- Cluster-scoped objects: CRD, ClusterRole, ClusterRoleBinding, webhook configuration.
- Persistent volumes và storage snapshots.
- Load balancers, ingress, Gateway API resources.
- ExternalDNS records, certificates và secret references.
- Cloud databases, buckets, queues, IP addresses và security groups.
- Operators/controllers có thể tạo external resources.

### Finalizers và controller ownership

Custom resources có thể dùng finalizer để chờ controller cleanup external resource. Nếu controller không hoạt động, object bị kẹt Terminating. **Không xóa finalizer chỉ để namespace biến mất** khi chưa biết external resource nào còn tồn tại.

Runbook cần ghi:

1. Controller/finalizer owner và semantics.
2. External provider resource IDs đã tạo.
3. Cleanup action và retry behavior.
4. Cách xác minh deletion tại provider.
5. Cách xử lý orphan nếu controller không còn.

Cluster-scoped resource hoặc CRD thường được chia sẻ giữa nhiều namespaces. Không xóa chúng chỉ vì một preview namespace kết thúc.

## 15. IAM, secrets, certificates và keys

Thu hồi quyền là một phần của decommission, nhưng phải xác định đúng principal và trust relationships.

### Những gì có thể cần xử lý

- Workload identity và service account riêng.
- Cloud role, policy attachment và trust relationship.
- Database user/role/grants và active sessions.
- Secret references, secret versions và access grants.
- API keys, OAuth clients, certificates và deploy keys.
- KMS grants/key aliases và encryption dependencies.

### Quy trình an toàn

1. Tìm mọi consumer sử dụng identity/credential.
2. Dừng workload hoặc chuyển sang identity mới nếu còn consumer hợp lệ.
3. Revoke quyền/credential đúng scope.
4. Chờ hoặc buộc token/session hết hiệu lực theo provider semantics.
5. Xác minh credential cũ không còn truy cập được.
6. Xóa principal riêng nếu không còn trust relationship.
7. Giữ audit metadata; không giữ plaintext secret.

Không xóa một IAM role chỉ vì tên có orders-pr-217. Role có thể được dùng bởi workload khác hoặc một controller chung. Dựa vào provider ID, trust policy, attachments và observed assume-role activity.

## 16. Network, DNS và ingress

Một environment bị xóa nhưng còn DNS record hoặc firewall rule có thể gây rủi ro bảo mật và định tuyến.

Kiểm tra:

- DNS A/AAAA/CNAME/TXT records và ownership.
- Ingress/Gateway routes, load balancer listeners và target groups.
- Firewall/security group/network policy rules.
- Private endpoints, peering, routes và NAT resources.
- TLS certificates, certificate bindings và renewal automation.
- External webhook callbacks và allowlists.

**Shared DNS zone, VPC hoặc gateway không được xóa cùng preview.** Chỉ gỡ record, route, listener hoặc attachment riêng sau khi xác nhận không còn consumer. Với hostname có thể được tái sử dụng, cần xử lý cache/TTL và nguy cơ dangling DNS.

## 17. Logs, telemetry, artifacts và audit evidence

Không phải dữ liệu nào cũng nên bị xóa cùng environment:

| Dữ liệu | Hướng xử lý |
| --- | --- |
| Ephemeral application logs | Xóa theo log retention của environment nếu không có hold. |
| Test reports | Giữ theo thời hạn cần cho PR/release evidence. |
| Build artifacts | Theo artifact retention và provenance policy. |
| Security/audit logs | Theo retention và access policy độc lập. |
| Incident evidence | Giữ theo incident/legal hold; không cleanup tự động. |
| Metrics/traces | Giữ theo retention/aggregation; kiểm tra sensitive payload. |
| Backup/snapshots | Data owner quyết định theo classification/recovery policy. |

Một environment bị xóa không nên kéo theo việc xóa audit record về chính thao tác xóa đó. Cần lưu event, actor, plan, approvals, resource IDs và observed outcomes theo retention đã định.

## 18. Retention và legal/incident holds

Trước mọi destructive action, phải kiểm tra hold:

- Legal hold hoặc yêu cầu bảo toàn dữ liệu.
- Security incident investigation.
- Release certification hoặc audit evidence.
- Data retention obligations.
- Recovery window hoặc backup policy.
- Business owner request có thời hạn.

Một **retention record** nên chứa owner, resource/data scope, reason, classification, approver, start/end/review date, access policy và exit criteria.

Nếu hold tồn tại, decommission có thể vẫn tiếp tục với compute/network/identity không còn cần, trong khi data snapshot/logs được chuyển sang vùng retained có kiểm soát. **Hold không nhất thiết giữ toàn bộ environment chạy**, nhưng phải bảo toàn chính xác evidence cần thiết.

## 19. Dependency checks và blast radius

Trước khi xóa, phải tính được ảnh hưởng đến các consumers.

### Các câu hỏi

- Có service, job, user hoặc environment nào đang dùng resource?
- Có bindings mới đang được tạo song song không?
- Resource có shared parent hoặc child resources nào?
- Có traffic, connections, queue backlog hoặc scheduled job không?
- Có route/secret/identity nào được dùng bởi service khác?
- Xóa resource có ảnh hưởng tới backup, restore hoặc replication?
- Có resource nào chỉ là metadata alias tới resource khác?

### Blast radius theo cấp

| Phạm vi | Ví dụ | Mức kiểm soát |
| --- | --- | --- |
| Một incarnation | Preview namespace riêng. | Có thể tự động nếu ownership rõ. |
| Một service trong shared platform | Topic/schema riêng trên broker/database chung. | Kiểm tra consumer và resource owner. |
| Một team | Shared staging hoặc test account. | Team/resource owner review. |
| Nhiều teams | Shared cluster, VPC, broker hoặc observability. | Platform owner/change process. |
| Production/data critical | DB, backups, audit hoặc shared identity. | Data/resource owner và quy trình chuyên biệt. |

Blast radius không chỉ là số resource. Một IAM role có thể mở quyền rộng hơn cả một database; một DNS record có thể ảnh hưởng traffic lớn. Đánh giá theo **tác động nghiệp vụ và bảo mật**.

## 20. Race conditions: môi trường được tạo lại trong lúc cleanup

Giả sử orders-pr-217/run-04 hết TTL. Cleanup worker lên lịch xóa namespace. Developer push commit mới và tạo run-05 dưới cùng environment ID. Nếu worker tìm resource theo tên orders-pr-217, nó có thể xóa workload mới.

### Các cơ chế bảo vệ

1. **Incarnation ID:** mỗi lần tạo có ID mới.
2. **Generation/fencing token:** worker phải kiểm tra generation hiện hành.
3. **Provider resource IDs:** thao tác trên ID cụ thể đã ghi trong plan.
4. **Compare-and-swap:** chỉ chuyển trạng thái nếu version/generation chưa đổi.
5. **Deletion lock/lease:** chặn request mới hoặc yêu cầu tạo incarnation mới trong khi cleanup.
6. **Idempotency key:** retry cùng action không tạo side effects khác.
7. **Precondition revalidation:** kiểm tra owner, consumer, retention và provider state ngay trước xóa.

Một cleanup worker cũ phải bị từ chối nếu generation đã thay đổi. Không để một thao tác xóa được ủy quyền trước đó tiếp tục tác động tài nguyên mới chỉ vì tên environment không đổi.

## 21. Idempotency và retry theo resource

Provider API có thể timeout sau khi đã thực hiện delete. Nếu controller retry mà không kiểm tra, có thể xử lý sai trạng thái hoặc tạo side effects.

### Hành vi mong muốn

- Nếu resource đã xóa và provider xác nhận NotFound theo semantics hợp lệ, bước delete có thể được coi là hoàn tất.
- Nếu resource còn tồn tại, retry action idempotent với cùng provider ID.
- Nếu provider trả timeout/Unknown, query observed state trước khi quyết định retry.
- Nếu resource đã chuyển owner hoặc có consumer mới, dừng plan và re-evaluate.
- Nếu resource shared, chỉ retry detach action trong binding scope.

Không coi mọi HTTP 404 là thành công nếu ID có thể sai account/region hoặc permission khiến provider che giấu resource. Cần xác minh đúng scope và API semantics.

## 22. Partial failure: một số tài nguyên xóa được, một số chưa

Cleanup nhiều providers hiếm khi là transaction nguyên tử. Có thể namespace đã xóa, database còn pending, IAM revoke timeout và DNS record chưa gỡ.

### Trạng thái tổng hợp

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Planned** | Đã tạo plan, chưa thực thi. |
| **Blocked** | Thiếu approval, owner, retention hoặc dependency evidence. |
| **Decommissioning** | Đang thực hiện actions. |
| **PartiallyDecommissioned** | Một số actions hoàn tất, còn residual resources. |
| **CleanupFailed** | Có lỗi cần can thiệp hoặc retry. |
| **Retained** | Resource/data được giữ có chủ đích. |
| **Deleted** | Tất cả actions bắt buộc đã được xác minh hoàn tất. |
| **Unknown** | Không thể xác minh do provider/source unavailable. |

Không đánh dấu environment Deleted khi một database hoặc IAM grant vẫn chưa rõ trạng thái. Có thể đánh dấu workload stopped trong khi lifecycle tổng thể là PartiallyDecommissioned.

### Retry strategy

- Backoff có giới hạn và jitter.
- Retry theo từng resource action, không chạy lại toàn bộ plan mù quáng.
- Lưu provider request IDs và lỗi cuối.
- Có dead-letter/manual review queue.
- Cảnh báo owner/operator khi vượt SLA.
- Không release quota/cost attribution cho tới khi provider state được đối soát.

## 23. Reconciliation giữa registry, IaC và provider inventory

Không một nguồn duy nhất mô tả toàn bộ trạng thái:

- Environment registry biết owner, purpose, incarnation và lease.
- IaC state biết resource bindings được quản lý.
- Cloud/provider inventory biết tài nguyên thực.
- Kubernetes API biết objects và finalizers.
- IAM/secret manager biết grants và identities.
- Data catalog biết classification/retention.
- Monitoring biết traffic/consumers theo thời gian.

~~~mermaid
flowchart LR
    REG["Environment registry"]
    IAC["IaC state / bindings"]
    CLOUD["Cloud / Kubernetes inventory"]
    IAM["IAM / secret inventory"]
    DATA["Data catalog / retention"]
    OBS["Activity / consumers"]
    COMP["Correlate IDs, ownership, generation"]
    DEC{"Evidence consistent?"}
    PLAN["Generate decommission plan"]
    HOLD["Unknown / conflict / hold"]
    REG --> COMP
    IAC --> COMP
    CLOUD --> COMP
    IAM --> COMP
    DATA --> COMP
    OBS --> COMP
    COMP --> DEC
    DEC -->|"yes"| PLAN
    DEC -->|"no"| HOLD
~~~

Nếu registry nói resource dedicated nhưng provider inventory cho thấy consumers khác, cần dừng và điều tra. Nếu IaC state mất nhưng provider resource còn, không tự xóa theo tên; tìm owner và provenance. **Mâu thuẫn nguồn là một trạng thái cần giải quyết**, không phải lý do chọn nguồn thuận tiện nhất.

## 24. Kubernetes finalizers và controller cleanup

Khi một custom resource đại diện cloud database hoặc bucket bị xóa, finalizer có thể yêu cầu controller thu hồi external resource trước khi Kubernetes hoàn tất deletion.

### Vì sao finalizer quan trọng?

- Nó tạo cơ hội cho controller thực hiện cleanup.
- Nó có thể khiến object ở Terminating nếu controller/provider lỗi.
- Bỏ finalizer có thể để lại orphan resource hoặc làm mất reference cần để cleanup.

### Quy trình xử lý

1. Xác định custom resource và finalizer owner.
2. Đọc status/conditions và controller events.
3. Lấy provider resource IDs từ status/registry.
4. Kiểm tra provider state và cleanup authority.
5. Khôi phục controller hoặc chạy recovery workflow được phê duyệt.
6. Chỉ gỡ finalizer khi external cleanup đã xác minh hoặc resource được chuyển sang retained/managed state có owner.

Không patch finalizer thành rỗng để “dọn cho sạch” nếu chưa hiểu tác động. Namespace biến mất nhưng external DB còn có thể là sự cố bảo mật/chi phí.

## 25. Data deletion và secure disposal

Xóa logic một resource không luôn đồng nghĩa dữ liệu đã biến mất khỏi mọi bản sao.

Các lớp cần xem:

- Primary data store.
- Replicas và read replicas.
- Backups, snapshots và point-in-time recovery logs.
- Object versions, archives và cross-region copies.
- Caches, search indexes và analytics pipelines.
- Exports, local downloads và CI artifacts.
- Encryption keys, wrapped keys và tokenization mappings.

Phương pháp xóa có thể là delete API, lifecycle expiry, cryptographic erasure hoặc quy trình provider-specific. **Không tuyên bố secure erasure** nếu chỉ gửi một lệnh delete và chưa hiểu semantics provider, replicas, backups và retention.

### Bằng chứng xóa

Tùy resource, evidence có thể gồm:

- Provider resource state/operation ID.
- Inventory query xác nhận không còn object/resource trong scope.
- Deletion marker/version status.
- Access test xác nhận principal không còn quyền.
- KMS/key lifecycle evidence theo policy.
- Backup expiry schedule hoặc deletion confirmation.
- Audit event và approver.

Một số backup không thể xóa ngay vì immutable retention. Khi đó trạng thái phù hợp là **RetainedUntil(date)** với access controls, không phải Deleted.

## 26. Shared account, cluster và network

Một environment có thể chạy trong shared account/cluster. Không được xóa parent chỉ vì child hết hạn.

### Cloud account/project

Account thường chứa nhiều teams, audit configuration, shared roles, networking và billing. Environment cleanup chỉ gỡ resources được bind; không đóng account/project.

### Kubernetes cluster

Giữ cluster, CRDs, operators, admission policies và node pools dùng chung. Xóa namespace-scoped objects và external resources dedicated sau khi xác minh.

### Network

Giữ VPC/VNet, subnets, shared NAT, transit gateways và shared DNS zones. Gỡ route, security group, private endpoint hoặc listener riêng khi không còn consumer.

### Shared observability

Giữ logging/metrics/tracing platform. Xóa hoặc expire environment-specific labels, dashboards, test artifacts và data theo retention. Không xóa index dùng chung nếu còn services khác.

## 27. Shared secrets và encryption keys

Secret store và KMS thường là shared services. Decommission một environment có thể cần:

- Revoke secret access grant của workload.
- Xóa secret version riêng nếu không còn consumer và policy cho phép.
- Revoke certificate/credential riêng.
- Giữ vault, KMS key hoặc key policy dùng chung.
- Kiểm tra token/session đã phát trước đó và thời hạn hiệu lực.
- Giữ audit metadata và rotation evidence.

**Không xóa encryption key dùng chung** chỉ vì một bucket/database bị xóa. Làm vậy có thể khiến dữ liệu của consumers khác không thể giải mã. Key destruction thường là hành động đặc biệt, cần owner và retention checks.

## 28. Shared DNS, certificates và public endpoints

DNS và certificates có thể được dùng bởi nhiều preview/service endpoints.

Trước khi xóa:

1. Xác định zone, record ID và owner.
2. Kiểm tra target/load balancer và các aliases.
3. Xác định certificate có SANs/domains khác hay không.
4. Kiểm tra renewal automation và consumers.
5. Xóa record/attachment riêng, không xóa zone/certificate dùng chung.
6. Xác minh propagation, cache TTL và không còn dangling endpoint.

Một certificate có thể bao phủ nhiều hostnames; xóa certificate gốc có thể làm gián đoạn service khác. Nếu không có certificate ownership mapping, cần resource owner review.

## 29. Self-service API cho decommission

IDP có thể cung cấp API thống nhất để yêu cầu plan, approve, commit và theo dõi cleanup.

### Ví dụ request

~~~json
{
  "environmentId": "orders-pr-217",
  "incarnationId": "run-04",
  "generation": 12,
  "reason": "pull-request-closed",
  "mode": "dry-run",
  "requestedBy": "authenticated-actor-context",
  "idempotencyKey": "close-pr-217-run-04"
}
~~~

Client không được tự quyết định requestedBy, owner, deletion authority hoặc bỏ qua retention bằng cách gửi thêm fields. Backend phải lấy actor từ authenticated context, tính quyền và sinh plan từ nguồn có thẩm quyền.

### Response

~~~json
{
  "requestId": "decommission-req-217",
  "status": "planned",
  "planRevision": 3,
  "summary": {
    "delete": 5,
    "detach": 2,
    "revoke": 3,
    "retain": 2,
    "blocked": 1
  },
  "conditions": [
    {"resource": "db-628", "condition": "RetentionReview", "status": "Pending"},
    {"resource": "broker-01", "condition": "SharedResource", "status": "Retain"}
  ],
  "statusUrl": "https://platform.example.org/lifecycle/decommission-req-217"
}
~~~

Response minh họa. Số lượng actions không thay thế việc review resource-level plan. planned không có nghĩa đã xóa; commit phải tham chiếu đúng plan revision và revalidate conditions.

## 30. Audit trail và bằng chứng decommission

Mỗi action cần có:

- Request ID, plan revision và idempotency key.
- Environment/incarnation/generation.
- Actor yêu cầu, approver và execution identity.
- Resource provider IDs và ownership classification.
- Action: delete, detach, revoke, retain, transfer.
- Reason, policy decision và retention/hold check.
- Preconditions và dependency evidence.
- Provider request IDs, observed result và timestamps.
- Partial failures, retries và manual interventions.

Không ghi plaintext secrets hoặc dữ liệu khách hàng vào audit. Audit cần được bảo vệ khỏi sửa/xóa trái phép và retention theo policy. **Bản ghi decommission là bằng chứng về điều gì đã được quyết định và thực hiện**, nên không bị xóa cùng environment.

## 31. Cost, quota và chargeback sau cleanup

Khi environment kết thúc, platform cần đối soát chi phí và capacity:

- Compute, database, storage, snapshots, IPs, load balancers.
- Shared broker/cluster costs còn tiếp tục.
- Logs/retained data costs.
- Provider billing lag và pending operations.
- Quota reservations và resource counts.
- Cost center/team attribution.

Không release quota ngay khi gửi delete request. Chỉ release khi resource state đáp ứng tiêu chí đã định. Nếu resource retained, cần tiếp tục gắn owner/cost center và tính chi phí tương ứng.

### Phân biệt estimated và actual savings

Plan có thể ước lượng chi phí sẽ giảm, nhưng billing thực tế có thể trễ hoặc shared costs không giảm tuyến tính. Ghi riêng:

- Estimated avoidable cost.
- Confirmed resources removed.
- Billing-period actual cost delta.
- Retained/shared cost còn lại.

Điều này tránh báo cáo tiết kiệm không có căn cứ.

## 32. Metrics đánh giá cleanup correctness

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Cleanup completion rate** | Tỷ lệ decommission requests đạt trạng thái cuối hợp lệ. | Phân biệt Retained với Deleted. |
| **Unintended deletion count** | Số resource/data bị xóa nhầm. | Mục tiêu bằng 0; phân tích near misses. |
| **Shared-resource incident rate** | Sự cố do xóa/gián đoạn shared dependencies. | Phân loại blast radius. |
| **Residual resource count** | Resource còn sau cleanup. | Phân biệt retained hợp lệ và orphan. |
| **Revocation latency** | Thời gian từ decommission đến khi quyền thực sự bị thu hồi. | Kiểm tra provider/session. |
| **Data retention compliance** | Tỷ lệ data/snapshots xử lý đúng policy. | Bao gồm holds và backup expiry. |
| **Plan accuracy** | Tỷ lệ plan phản ánh đúng observed resources và consumers. | Đo false positives/unknowns. |
| **Partial failure rate** | Tỷ lệ workflow gặp provider errors hoặc stuck finalizers. | Theo resource type/provider. |
| **Cleanup duration** | Thời gian từ request đến verified terminal state. | Phân vị và theo tier. |
| **Cost attribution after cleanup** | Tỷ lệ retained/shared spend có owner. | Theo billing lag. |
| **Developer self-service success** | Tỷ lệ cleanup hoàn tất mà không cần ticket thủ công. | Không đánh đổi correctness. |

### Một ví dụ về completion rate

Trong 100 decommission requests:

- 82 hoàn tất và provider xác nhận mọi action bắt buộc.
- 10 được chuyển sang Retained có owner, reason và expiry.
- 5 bị Blocked do thiếu deletion authority.
- 3 ở CleanupFailed do provider API.

Không nên gộp cả 100 vào một con số delete success. Có thể báo:

\[
\text{Verified terminal resolution}
=\frac{82+10}{100}\times100\%=92\%
\]

Trong đó **82 Deleted** và **10 Retained** là hai kết quả khác nhau. 8 requests còn lại cần xử lý; retained không phải delete thành công.

## 33. Runbook khi cleanup không an toàn hoặc có mâu thuẫn

Khi plan phát hiện owner không rõ, shared consumers, data hold hoặc provider state không nhất quán:

1. Đưa environment vào trạng thái DecommissionBlocked hoặc NeedsReview.
2. Dừng destructive actions; không tiếp tục các bước phụ thuộc vào resource chưa rõ.
3. Lưu plan revision, resource IDs và evidence đã thu thập.
4. Xác định owner/service owner/resource owner/data owner.
5. Kiểm tra active consumers, network, IAM, data lineage và retention.
6. Nếu có security exposure, containment theo incident process mà không xóa evidence.
7. Xin approval đúng authority và cập nhật plan revision.
8. Revalidate generation, provider state và consumer graph.
9. Tiếp tục từng action idempotent; xử lý partial failures.
10. Đối soát inventory, audit, catalog, quota và billing.

### Những tình huống phải dừng

- Không thể xác định resource ID hoặc account/region chính xác.
- Owner/deletion authority không rõ.
- Có consumer còn hoạt động hoặc binding mới xuất hiện.
- Data classification/retention chưa được xác nhận.
- Legal/incident hold đang hoạt động.
- Plan đã cũ hoặc generation thay đổi.
- Provider API không cho biết kết quả delete.
- Resource shared parent bị đưa vào danh sách delete.

**Dừng destructive action là kết quả vận hành đúng** khi evidence chưa đủ. Có thể vẫn tiếp tục các hành động độc lập, an toàn như gỡ một preview ingress đã xác minh hoặc revoke credential riêng có nguy cơ, nhưng phải cập nhật plan và đánh giá tác động.

## 34. Bài tập tình huống: thu hồi preview mà không phá shared platform

Một công ty có tám nhóm backend và IDP tự động tạo preview cho pull requests. Team checkout yêu cầu xóa orders-pr-217. Inventory cho thấy:

- Namespace ns-217 chỉ phục vụ incarnation run-04.
- Database db-628 được tạo bởi preview, nhưng một QA job vẫn kết nối bằng role dùng chung.
- Topic orders-test-217 có backlog 42 messages; broker broker-01 được ba services khác sử dụng.
- Bucket checkout-artifacts là shared bucket, prefix orders-pr-217/ chứa test reports và một file export có classification chưa rõ.
- IAM role role-orders-217 có trust relationship với hai service accounts.
- DNS record pr-217.preview.example trỏ tới load balancer dùng chung.
- Một incident hold đang áp dụng cho một test report.
- Developer đã tạo incarnation run-05 dưới cùng environment ID trong lúc cleanup run-04 được lên lịch.
- Cleanup script cũ tìm resource theo tên và có quyền delete cả shared broker.

### Nhiệm vụ

1. Phân biệt environment ID, incarnation ID, generation, resource ID và binding ID.
2. Phân loại resource dedicated/shared/retained/unknown.
3. Xác định deletion authority cho database, queue, bucket, IAM và DNS.
4. Thiết kế dry-run plan và chỉ ra action nào delete, detach, revoke hoặc retain.
5. Xử lý database connection của QA job và role dùng chung.
6. Quyết định cách xử lý 42 messages và topic trước khi xóa.
7. Xóa đúng objects/versions thuộc preview trong shared bucket; giữ incident evidence.
8. Đánh giá IAM trust relationships trước khi revoke role.
9. Gỡ DNS record mà không xóa shared load balancer.
10. Ngăn cleanup run-04 tác động run-05 bằng generation fencing.
11. Xử lý partial failure nếu provider DB timeout sau khi namespace đã xóa.
12. Xác định bằng chứng cần có trước khi báo Deleted và release quota.

### Một hướng giải quyết tham khảo

Khóa cleanup vào run-04 và generation đã duyệt. Xóa namespace theo provider ID sau khi quiesce. Với db-628, dừng QA connection hoặc chuyển job sang role riêng, xác minh data retention và chỉ xóa database nếu data/resource owner chấp thuận. Với topic, ngừng producer, xử lý backlog theo semantics và retention, gỡ consumer/binding riêng rồi xóa topic nếu được phép; giữ broker. Trong bucket shared, xử lý prefix/object versions bằng ownership metadata, giữ report nằm trong incident hold và không xóa bucket. Với IAM role, phân tích trust relationships, chuyển consumer hợp lệ rồi revoke principal riêng; không xóa quyền chung. DNS record có thể được gỡ riêng sau khi xác minh ownership, giữ load balancer shared. Nếu DB API timeout, trạng thái là PartiallyDecommissioned/CleanupPending, retry theo resource ID và chưa release quota. Mọi action ghi audit và provider evidence.

**Không có một lệnh delete an toàn cho toàn bộ resource graph.** Quyết định phải được đưa ra theo từng resource và binding.

## 35. Lộ trình triển khai capability trong IDP

### Giai đoạn 1 — Chuẩn hóa identity và ownership

- Environment/incarnation/generation IDs.
- Resource provider IDs và binding IDs.
- Owner, managedBy, deletion authority và lifecycle class.
- Data classification, retention và consumer references.

### Giai đoạn 2 — Xây inventory và dependency graph

- Thu thập từ registry, IaC, Kubernetes, cloud, IAM, data catalog.
- Phân biệt owns/consumes/depends-on/shared-parent.
- Phát hiện unknown resources và mâu thuẫn nguồn.

### Giai đoạn 3 — Plan và dry-run

- Tạo resource-level action plan.
- Hiển thị delete/detach/revoke/retain/blocked.
- Kiểm tra consumer, retention, owner và blast radius.
- Thêm plan revision và expiry.

### Giai đoạn 4 — Controller và verified cleanup

- Prepare/commit workflow.
- Quiesce, idempotency, generation fencing và retries.
- Provider-specific cleanup và finalizer handling.
- Partial failure/reconciliation, audit và catalog status.

### Giai đoạn 5 — Pilot và mở rộng

- Bắt đầu với ephemeral previews dùng synthetic data.
- Thử shared DB/topic/bucket và retention cases.
- Kiểm tra race conditions và provider timeouts.
- Đo unintended deletion, residual resources, cleanup duration và DX.

~~~mermaid
flowchart LR
    ID["Stable IDs + ownership"]
    GRAPH["Resource and consumer graph"]
    POLICY["Data / retention / authority checks"]
    PLAN["Dry-run plan + approval"]
    QUIESCE["Freeze / quiesce / revalidate"]
    EXEC["Scoped provider actions"]
    VERIFY["Verify delete / detach / revoke"]
    AUDIT["Catalog + audit + quota + metrics"]
    ID --> GRAPH --> POLICY --> PLAN --> QUIESCE --> EXEC --> VERIFY --> AUDIT
    AUDIT -. "reconcile and improve" .-> GRAPH
~~~

## 36. Checklist trước khi commit decommission

### Identity và ownership

- [ ] Environment ID, incarnation ID và generation đã được xác định.
- [ ] Resource IDs đến từ provider/registry có thẩm quyền.
- [ ] Owner, resource owner và deletion authority đã được xác minh.
- [ ] Dedicated/shared/external/retained/unknown được phân loại riêng.
- [ ] Plan không dựa chỉ vào tên, tag hoặc prefix.

### Dependencies và dữ liệu

- [ ] Consumer graph và active connections đã được kiểm tra.
- [ ] Producer/consumer, queue backlog, offsets và DLQ đã được xử lý.
- [ ] Database/schema/objects/backups/snapshots có data owner và retention decision.
- [ ] Shared parent resources được giữ; chỉ gỡ child binding được phép.
- [ ] Incident/legal holds được kiểm tra.
- [ ] Secrets, IAM, keys, certificates, DNS và network dependencies được đánh giá.

### Execution và verification

- [ ] Dry-run plan có revision, expiry, risk và approvals.
- [ ] Quiesce/freeze và precondition revalidation hoàn tất.
- [ ] Generation fencing/idempotency ngăn cleanup cũ tác động incarnation mới.
- [ ] Actions được thực hiện theo resource-specific dependency order.
- [ ] Provider state xác nhận delete/detach/revoke; unknown không được coi là success.
- [ ] Partial failures có retry, escalation và residual inventory.
- [ ] Audit, catalog, quota và billing được cập nhật theo trạng thái thực.

## 37. Ghi nhớ

- **Thu hồi environment là quy trình theo từng resource và binding**, không phải xóa mọi thứ có cùng tên.
- **Environment, incarnation, resource và binding có danh tính riêng.** Dùng provider IDs và generation để tránh tác động nhầm.
- **Shared resources thường chỉ cần gỡ consumer/binding**; giữ parent resource cho các teams khác.
- **Deletion authority phụ thuộc owner, resource type, data policy và blast radius.** Người tạo environment không mặc nhiên có quyền xóa mọi dữ liệu.
- **Dry-run, dependency graph và consumer checks** giúp phát hiện tác động trước khi commit.
- **Quiesce stateful workloads** và xử lý transactions, backlog, offsets, snapshots trước khi xóa.
- **Data, backup, logs và incident evidence có retention riêng.** Environment kết thúc không tự động kết thúc nghĩa vụ giữ dữ liệu.
- **IAM, secrets, DNS, network và certificates** cũng cần được revoke/detach đúng scope; tránh xóa shared identities/keys.
- **Prepare/commit, idempotency, generation fencing và provider verification** bảo vệ khỏi race conditions và partial failures.
- **Deleted chỉ khi mọi action bắt buộc đã được xác minh.** Retained, Blocked, Unknown và CleanupFailed là các trạng thái hợp lệ khi chưa thể xóa an toàn.
- **IDP là sản phẩm nội bộ:** decommission phải có self-service contract, guardrails, catalog, audit, runbook và metrics như capability tạo môi trường.

**Câu hỏi tự ôn tập:** Một preview cần kết thúc nhưng database còn consumer, topic có backlog, bucket là shared, IAM role có nhiều trust relationships, DNS trỏ tới load balancer dùng chung và một report có incident hold. Hãy thiết kế **resource-level decommission plan** chỉ rõ từng action delete/detach/revoke/retain, owner và approval, dependency order, generation fencing, preconditions, provider evidence và trạng thái cuối. Điều gì phải được xác minh trước khi environment được đánh dấu Deleted?
