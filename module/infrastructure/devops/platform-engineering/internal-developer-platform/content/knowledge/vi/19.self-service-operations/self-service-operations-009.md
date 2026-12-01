# Ngừng dịch vụ, thu hồi quyền và dọn tài nguyên theo quy trình

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) là một **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog, template, self-service API, policy và automation hỗ trợ cả vòng đời tạo mới, vận hành, thay đổi ownership và ngừng hoạt động. Một nền tảng trưởng thành phải quản lý được cả lúc service bắt đầu lẫn lúc service kết thúc.

Ngừng một dịch vụ không chỉ là xóa Deployment hoặc tắt một pipeline. Service có thể còn consumers, traffic, scheduled jobs, queues, database records, backups, DNS records, certificates, cloud resources, service accounts, tokens, vendor integrations, budget commitments và nghĩa vụ lưu trữ dữ liệu. Xóa quá sớm có thể gây mất dữ liệu hoặc outage cho service khác; giữ lại quá lâu tạo chi phí, attack surface, quyền mồ côi và tài nguyên không có owner.

Chủ đề **“Ngừng dịch vụ, thu hồi quyền và dọn tài nguyên theo quy trình”** thuộc chương **Vận hành tự phục vụ**. Bài học tập trung vào quy trình decommission có thể kiểm soát, kiểm chứng và kiểm toán: xác định lý do/người chịu trách nhiệm, tìm dependency, chuyển consumers, xử lý dữ liệu theo retention/legal hold, thu hồi quyền, xóa tài nguyên theo dependency order và đóng service catalog với evidence.

Sau bài học, bạn có thể:

1. Phân biệt deprecation, retirement, disable, shutdown và decommission.
2. Xác định business owner, service owner, data owner, security owner và người có thẩm quyền phê duyệt việc ngừng service.
3. Lập inventory service, consumers, dependencies, jobs, identities, data stores và cloud resources.
4. Xây migration/communication plan, drain traffic và xác minh consumers đã chuyển.
5. Phân loại dữ liệu cần giữ, archive, export hoặc xóa theo retention và legal hold.
6. Thu hồi human access, workload identities, credentials, secrets, certificates và vendor access.
7. Dọn hạ tầng theo dependency graph, IaC state và provider lifecycle.
8. Giữ audit evidence và chứng minh không còn traffic, quyền hoặc tài nguyên mồ côi.
9. Thiết kế state machine/API với approvals, idempotency, retries, compensation và manual gates.
10. Kiểm thử destructive paths, data deletion, orphan detection và đo hiệu quả decommission.

**Tình huống xuyên suốt:** service **legacy-catalog-api** đã được thay thế bởi **catalog-platform-api**. Team cần chuyển consumers, dừng traffic dần, xử lý database và backup, thu hồi deploy/runtime identities, xóa hạ tầng cũ, đóng DNS/certificate và kết thúc chargeback. Một consumer batch chưa được cập nhật và một backup còn trong retention period sẽ minh họa vì sao không thể xóa tất cả cùng lúc.

Tên service, action, resource, thời gian và API trong bài là **ví dụ thiết kế**, cần điều chỉnh theo policy, provider và quy trình thực tế.

## 1. Phân biệt các trạng thái cuối vòng đời

### 1.1. Deprecation không phải decommission

| Trạng thái | Ý nghĩa | Điều đã xảy ra | Điều chưa được giả định |
|---|---|---|---|
| **Active** | Service đang được hỗ trợ bình thường | Có owner, runtime và operational coverage | Không có nghĩa mọi consumer đang hoạt động |
| **Deprecated** | Công bố service sẽ bị thay thế/ngừng trong tương lai | Có migration path và sunset date | Service vẫn có thể phục vụ traffic |
| **Retiring** | Đang thực hiện migration và giảm phạm vi sử dụng | Consumers chuyển dần, features có thể bị đóng | Chưa được xóa runtime/data |
| **Disabled** | Chặn một số khả năng hoặc traffic mới | Một entry point/action bị tắt | Background jobs, credentials, storage có thể còn |
| **Shutdown** | Workload đã dừng hoặc không còn phục vụ | Runtime process/replicas đã dừng | Resources, data, identities vẫn có thể tồn tại |
| **Decommissioned** | Service đã qua các gate, quyền và tài nguyên trong scope được xử lý | Catalog/lifecycle đóng với evidence | Retained backups/records có thể vẫn tồn tại theo policy |
| **Archived** | Metadata/artifacts/evidence được giữ ở trạng thái chỉ đọc | Có thể tra cứu lịch sử | Không đồng nghĩa runtime vẫn chạy |

Không dùng từ “deleted” để mô tả một service chỉ vừa scale xuống zero. Cần ghi chính xác **lớp nào đã dừng, lớp nào còn tồn tại và nghĩa vụ nào vẫn tiếp tục**.

### 1.2. Decommission có nhiều phạm vi

- **Application retirement:** dừng API, worker, frontend hoặc batch.
- **Environment retirement:** xóa một environment như staging/test.
- **Resource retirement:** dọn database, queue, storage, IP, load balancer hoặc VM.
- **Identity retirement:** thu hồi user/group grants, service accounts, tokens và certificates.
- **Product retirement:** đóng toàn bộ capability, consumer contract, support và budget.
- **Vendor exit:** kết thúc access, integration, contract và data processing.
- **Data retirement:** archive, anonymize hoặc delete dữ liệu theo policy.

Một service có thể đã shutdown nhưng database còn trong retention; một product có thể retired nhưng shared platform resource vẫn được service khác dùng. Scope cần ghi cụ thể.

### 1.3. Không coi resource count bằng zero là Definition of Done

Một decommission đúng có thể giữ:
- Backup bất biến trong thời hạn bắt buộc.
- Audit evidence và ownership history.
- Data archive có quyền truy cập hạn chế.
- Shared DNS zone/certificate authority.
- Shared database cluster hoặc storage bucket.
- Minimal tombstone metadata trong service catalog.

Mục tiêu là không còn **active service capability, unauthorized access, unowned operational resource hoặc chi phí không có chủ**, trong khi retained data/evidence vẫn tuân thủ nghĩa vụ.

## 2. Trigger, ownership và quyền quyết định

### 2.1. Lý do ngừng service

- Service được thay thế hoặc hợp nhất.
- Product/feature không còn nhu cầu.
- Migration sang platform hoặc kiến trúc mới hoàn tất.
- Hợp đồng/vendor kết thúc.
- Service không còn owner hoặc không còn được hỗ trợ.
- Rủi ro bảo mật/compliance khiến phải ngừng.
- Chi phí vận hành vượt giá trị.
- Môi trường thử nghiệm hoặc resource tạm đã hết hạn.
- Data retention/deletion policy yêu cầu kết thúc một hệ thống cũ.

### 2.2. Những vai trò phải được xác định

| Vai trò | Trách nhiệm trong decommission |
|---|---|
| **Business owner** | Quyết định service/product có thể ngừng và chấp nhận business impact |
| **Service owner** | Chịu trách nhiệm inventory, migration, runtime shutdown và closeout |
| **Receiving service owner** | Nhận consumers, API contracts, data flows hoặc replacement capability |
| **Data owner** | Duyệt archive, retention, anonymization, deletion và legal hold |
| **Security/IAM owner** | Duyệt access revocation, credential rotation và security closure |
| **Platform/resource owner** | Xác minh cloud, cluster, network, storage và shared resource dependencies |
| **Finance/cost owner** | Kết thúc budget, reservations, licenses và chargeback |
| **Compliance/legal** | Xác nhận nghĩa vụ lưu trữ, litigation hold và regulatory requirements |
| **Incident/change manager** | Điều phối nếu decommission trùng incident/change hoặc outage window |

Không một người duy nhất được tự quyết mọi phần chỉ vì họ có quyền delete resource. Data owner, security owner hoặc legal có thể giữ quyền quyết định riêng.

### 2.3. Decommission request phải có scope và rationale

Một request nên chứa:
- Service ID, display name, environment và resource scope.
- Lý do ngừng và replacement service nếu có.
- Current owner và receiving owner.
- Proposed retirement date, sunset date và deadline.
- Business impact, consumers và dependency scope.
- Data classification, retention và legal hold status.
- Open incidents, changes, contracts và known risks.
- Approval requirements và rollback/hold criteria.
- Người điều phối, owner cho từng workstream.

Nếu service không có owner, tạo **orphan service escalation** và chỉ định interim accountable owner có mandate trước khi chạy destructive workflow.

### 2.4. Không decommission khi còn blocker chưa được quyết định

| Blocker | Điều kiện xử lý |
|---|---|
| Consumer production chưa migrate | BLOCK traffic shutdown hoặc có business-approved exception |
| Data owner chưa xác nhận | BLOCK archive/delete data |
| Legal hold chưa rõ | BLOCK deletion, preserve evidence |
| Shared resource chưa có owner | BLOCK resource deletion |
| Credential compromise đang xử lý | Security-led revoke/containment có thể ưu tiên ngay |
| Open incident nghiêm trọng | Incident commander quyết định hold hoặc emergency retirement |
| Backup/restore chưa kiểm chứng | Không xóa source data nếu recovery requirement chưa đáp ứng |
| Vendor contract chưa kết thúc | Xác nhận support/data processing obligations |
| Chi phí commitment chưa rõ | Giao finance owner xử lý, không giả định delete resource sẽ kết thúc billing |

Có thể tách workflow theo workstream nếu một blocker không ảnh hưởng phần khác. Ví dụ có thể dừng traffic nhưng giữ database read-only để chờ legal retention decision.

## 3. Inventory và dependency graph trước khi hành động

### 3.1. Service catalog là điểm bắt đầu

Lấy danh sách:
- API endpoints, domains, routes, ingress/gateway mappings.
- Deployments, StatefulSets, Jobs, CronJobs, functions và containers.
- Cloud accounts/projects, clusters, namespaces, resource IDs.
- Databases, schemas, tables, queues, topics, caches và object stores.
- Secrets, certificates, service accounts, workload identities và API tokens.
- Repositories, pipelines, runners, registries và artifacts.
- Dashboards, alerts, SLOs, on-call schedules và incident tooling.
- DNS records, IPs, load balancers, WAF/firewall rules và network policies.
- Vendor accounts, webhooks, SaaS integrations và licenses.
- Backups, snapshots, replicas, exports và archive locations.

Catalog có thể không đầy đủ. Phải đối chiếu với cloud inventory, runtime labels, billing, IAM, DNS, network, provider audit và telemetry.

### 3.2. Phân loại dependency

| Loại | Ví dụ | Câu hỏi |
|---|---|---|
| **Inbound consumer** | Frontend, mobile app, partner, scheduled client | Ai còn gọi service? |
| **Outbound dependency** | Database, queue, identity provider, vendor API | Service phụ thuộc gì khi shutdown? |
| **Shared resource** | Cluster, database, bucket, DNS zone | Resource có consumer khác không? |
| **Operational dependency** | Monitoring, paging, secrets manager | Có automation nào vẫn tác động? |
| **Data dependency** | ETL, analytics, reporting, backup | Data được đọc/restore ở đâu? |
| **Identity dependency** | CI runner, service principal, federated role | Principal còn được workload khác dùng không? |

### 3.3. Graph giúp phát hiện thứ tự và blast radius

~~~mermaid
flowchart TD
    ConsumerA["web-store"] --> Legacy["legacy-catalog-api"]
    ConsumerB["batch-reconcile"] --> Legacy
    Legacy --> DB["inventory-db schema"]
    Legacy --> Queue["catalog-events topic"]
    Legacy --> Vendor["vendor-search API"]
    Legacy --> Secret["legacy-api credential"]
    Legacy --> DNS["catalog.internal DNS"]
    NewAPI["catalog-platform-api"] --> DB2["catalog-db"]
    ConsumerA -. "migrate" .-> NewAPI
    ConsumerB -. "pending migration" .-> Legacy
~~~

Graph cần biểu diễn owner, criticality, data classification và whether shared cho mỗi node/edge. Consumer graph không phải lúc nào cũng đầy đủ vì có hardcoded URLs, scheduled scripts, dormant clients hoặc vendor callbacks.

### 3.4. Tìm consumer ẩn

Không chỉ tìm code references. Kiểm tra:
- API gateway access logs và service mesh telemetry.
- DNS query logs và network flow logs.
- Queue producer/consumer inventory.
- Database connection history.
- Scheduled jobs và automation repositories.
- Partner allowlists/webhooks.
- Mobile apps hoặc client versions có vòng đời release dài.
- Offline batch/DR/failover workflows.
- Credential usage/last-used telemetry.

Một consumer không có traffic trong vài ngày chưa chắc không còn hợp lệ. Có thể là monthly report, quarterly job, seasonal workload hoặc DR path. Xác định **business cadence và owner xác nhận** trước khi coi consumer là dormant.

### 3.5. Phân loại resource theo hành động

Mỗi resource cần một disposition:
- **Migrate:** chuyển sang service/resource mới.
- **Retain:** giữ trong thời hạn/contract.
- **Archive:** chuyển sang storage read-only.
- **Delete:** xóa có phê duyệt.
- **Shared:** giữ và chuyển ownership riêng.
- **Unknown:** chưa rõ owner/use; không xóa cho đến khi điều tra.

Một inventory có cột resource ID, provider, owner, consumers, classification, disposition, dependency order, approver, deletion eligibility và evidence reference giúp tránh bỏ sót.

## 4. Kế hoạch deprecation và consumer migration

### 4.1. Deprecation phải có thông báo rõ

Thông báo cho consumers:
- Service/API nào sẽ ngừng.
- Replacement endpoint/capability và migration guide.
- Sunset date, shutdown window và support contact.
- Breaking changes và compatibility.
- Cách test migration.
- Thời hạn exception cho consumers không thể migrate.
- Cách liên hệ khi thấy traffic còn lại.

Thông báo qua catalog/API documentation, changelog, owner contacts và channels đã thỏa thuận. Không dựa vào một email duy nhất nếu service có external consumers hoặc clients khó cập nhật.

### 4.2. Versioning và migration path

Nếu API có version:
- Publish deprecation/sunset metadata.
- Giữ contract test và compatibility window.
- Cung cấp adapter/redirect nếu phù hợp.
- Hướng dẫn migrate auth scopes, schemas, error handling và rate limits.
- Đo traffic theo client/consumer identity.
- Có cutover plan và rollback path.
- Không duy trì compatibility vô thời hạn nếu có security risk.

### 4.3. Dual-run và cutover

Một migration có thể:
1. Deploy replacement service.
2. Đồng bộ/copy data theo approved strategy.
3. Chạy contract/integration tests.
4. Chuyển một nhóm consumers/canary traffic.
5. So sánh responses, latency, errors và data correctness.
6. Tăng dần traffic tới replacement.
7. Giữ old service ở read-only/drain mode trong thời gian ngắn nếu policy cho phép.
8. Xác nhận không còn consumer hợp lệ trên old endpoint.
9. Dừng old service theo change window.

Không chạy dual-write nếu không có conflict resolution/idempotency và reconciliation rõ. Với dữ liệu nhạy cảm, data owner cần duyệt phương án copy và deletion.

### 4.4. Traffic drain và graceful shutdown

Trước khi scale down:
- Stop accepting new work ở gateway/ingress hoặc application.
- Trả status/deprecation header phù hợp nếu còn phục vụ.
- Drain active requests và connections.
- Stop scheduling new jobs.
- Cho worker hoàn tất hoặc safely requeue in-flight messages.
- Theo dõi retries, DLQ, unacked messages và queue lag.
- Xác minh session/database connection pool đã đóng.
- Dừng consumers theo thứ tự producer/consumer phù hợp.

Không kill worker đang xử lý message có thể gây duplicate hoặc mất message. Cần biết delivery semantics, ack/lease timeout và idempotency của consumer.

### 4.5. Traffic zero là tín hiệu, không phải bằng chứng tuyệt đối

Đặt observation window phù hợp với:
- Traffic seasonality.
- Job cadence.
- Client release cycle.
- Retry/backoff windows.
- DR/failover test schedule.
- Partner webhook cadence.
- Business reporting cycles.

Kết hợp telemetry với owner attestation. Nếu traffic bất ngờ xuất hiện, giữ endpoint hoặc trả migration error có kiểm soát theo plan; không tự xóa ngay resource vừa thấy một khoảng thời gian idle.

## 5. Dữ liệu: retention, archive, anonymization và deletion

### 5.1. Data disposition phải được duyệt riêng

Service owner không tự quyết mọi dữ liệu. Data owner và legal/compliance xác định:
- Data category/classification.
- Business purpose còn tồn tại.
- Retention period và legal/regulatory obligations.
- Legal hold/litigation/investigation.
- Data subject rights hoặc deletion requests.
- Data residency/region constraints.
- Backup/snapshot/replica/export copies.
- Encryption keys và key retention.
- Archive retrieval requirements.
- Evidence chứng minh deletion hoặc archive.

### 5.2. Bốn cách xử lý dữ liệu

| Disposition | Khi dùng | Điều cần xác minh |
|---|---|---|
| **Migrate** | Replacement service cần dữ liệu tiếp tục hoạt động | Completeness, consistency, access và reconciliation |
| **Retain in place** | Chờ hết retention hoặc legal hold | Owner, access controls, cost và deletion date |
| **Archive** | Không cần online nhưng phải giữ để tra cứu | Integrity, encryption, restore/retrieval và retention |
| **Delete/anonymize** | Hết purpose và được phép xóa | Scope, replicas/backups, verification và evidence |

Anonymization phải đạt mức không thể tái nhận diện theo mục tiêu và threat model; thay tên bằng ID có thể chỉ là pseudonymization. Không gọi dữ liệu là anonymous nếu còn bảng mapping hoặc key có thể khôi phục danh tính.

### 5.3. Backup không tự biến mất khi database bị xóa

Kiểm tra:
- Automated backups và point-in-time recovery.
- Manual snapshots và golden images.
- Cross-region replicas.
- Export files trong object storage.
- Analytics/warehouse copies.
- Developer/test dumps.
- Local caches và CI artifacts.
- Vendor-held copies.
- Backup catalog và retention schedules.

Nếu backup phải giữ, cần khóa quyền truy cập, mã hóa, owner và expiry/deletion date. Nếu backup không được phép giữ, phải xử lý theo provider retention/delete contract và ghi rõ giới hạn kỹ thuật.

### 5.4. Legal hold và retention conflict

Khi có legal hold:
- Dừng deletion cho đúng data scope.
- Preserve originals, metadata, logs và chain of custody cần thiết.
- Hạn chế access theo legal/security instructions.
- Ghi hold ID, owner, scope, start/end condition.
- Không xóa data chỉ vì service runtime đã decommission.
- Khi hold release, chạy deletion review lại.

Không mở rộng legal hold sang toàn bộ resource không liên quan; cũng không tự giải phóng hold vì service owner muốn giảm chi phí.

### 5.5. Data deletion có thể là workflow riêng

Một deletion request nên ghi:
- Dataset/table/object scope và resource IDs.
- Purpose/authority và approver.
- Retention/legal hold check.
- Primary, replica, backup, cache và derived data scope.
- Deletion method/provider operation ID.
- Verification method và known limitations.
- Tombstone/audit evidence và completion timestamp.

Không lưu raw deleted payload vào audit evidence. Lưu reference, counts, hashes/checksums hoặc provider receipts theo policy.

### 5.6. Không xóa database trước khi xác minh consumers và restore obligations

Trước khi xóa:
- Kiểm tra application traffic và connection history.
- Kiểm tra ETL, reporting, reconciliation, DR và backup jobs.
- Xác nhận migration/replacement data đã được reconcile.
- Chạy restore test nếu cần giữ archive.
- Xác nhận retention/legal hold.
- Xác minh data owner approval.
- Chọn deletion window và rollback/restore plan.

## 6. Thu hồi quyền và identity theo từng lớp

### 6.1. Human access

Kiểm kê quyền gắn với người và nhóm:
- Service catalog owner/maintainer.
- Source repository, CODEOWNERS và branch permissions.
- CI/CD environments, deployment approvals và runners.
- Cloud project/account roles.
- Kubernetes RBAC, namespace/cluster bindings.
- Database users, schemas và privileged roles.
- Observability dashboards, log stores và incident tooling.
- VPN, bastion, SSH certificates và support portals.
- Break-glass memberships, JIT grants và active sessions.

Khi service ngừng, gỡ service-specific access theo owner và policy. Không xóa identity nhân viên nếu họ còn làm việc trên service khác. Xác minh inherited/nested group membership và role ở parent account.

### 6.2. Workload identities

Một service có thể dùng:
- Kubernetes service accounts.
- Cloud workload identity/federated roles.
- CI/CD service principals.
- Database users và connection identities.
- Queue producer/consumer principals.
- API client registrations.
- Webhook signing identities.
- Scheduled job identities.

Mỗi principal cần owner, audience, target scope, last-used telemetry, dependent workloads và revoke procedure. Không revoke một shared principal chỉ vì tên có service cũ; xác định consumers còn dùng nó trước.

### 6.3. Credentials và secrets

Xử lý:
- API keys, OAuth clients/secrets, PATs và deploy keys.
- SSH keys/certificates, mTLS certificates và trust bundles.
- Database passwords, queue credentials và signing keys.
- Webhook secrets và vendor tokens.
- Cached credentials trong runners, agents, sidecars và local automation.

Quy trình an toàn:
1. Xác định secret manager authoritative và references.
2. Tìm tất cả consumers và last-used signals.
3. Nếu credential dùng chung, tạo replacement hoặc tách principal trước.
4. Revoke/rotate theo dependency order và maintenance plan.
5. Kiểm tra active sessions, connection pools, caches và token expiry.
6. Xác minh provider từ chối credential cũ.
7. Xóa secret versions khi retention/security policy cho phép.
8. Ghi fingerprint/version/reference, không ghi plaintext.

Nếu có compromise, security incident có thể yêu cầu revoke ngay; khi đó cần chấp nhận availability impact và dùng emergency containment procedure.

### 6.4. Không nhầm delete identity với revoke permission

Một user/service principal có thể cần tồn tại để audit hoặc được dùng bởi workload khác. Tách:
- Disable authentication.
- Remove service-specific grants.
- Revoke tokens/certificates.
- Disable client registration.
- Delete principal object.
- Preserve immutable audit identity mapping.

Chỉ xóa principal khi owner/provider xác nhận không còn dependencies và retention requirements. Giữ subject reference/tombstone cần thiết để giải thích audit lịch sử.

### 6.5. Xác minh quyền đã mất hiệu lực

Bằng chứng nên gồm:
- IAM/group membership change ID.
- Provider policy/role binding reference.
- Token/certificate revoke or expiry result.
- Active session termination status.
- Last-used/denied attempt evidence nếu phù hợp.
- Reconciliation result cho inherited permissions.
- Owner và timestamp xác nhận.

Event nội bộ “revoke requested” chưa chứng minh provider đã gỡ quyền. Nếu provider timeout, state là **REVOCATION_PENDING** và có reconciler/owner.

## 7. Dọn runtime và infrastructure theo dependency order

### 7.1. Shutdown order phải theo kiến trúc

Một thứ tự tham khảo:

1. Stop new consumer onboarding và phát thông báo sunset.
2. Chuyển traffic/clients và xác nhận replacement.
3. Stop scheduled producers, cron jobs và external triggers.
4. Drain workers/queues và active requests.
5. Chuyển service sang read-only/maintenance nếu cần.
6. Stop application workloads.
7. Giữ data/backup/archive theo retention.
8. Revoke identities và external access khi không còn consumer.
9. Xóa service-specific runtime/network resources.
10. Xử lý shared resources sau khi chứng minh không còn consumers.
11. Đóng contracts, DNS, certificates, budgets và catalog lifecycle theo đúng thứ tự.
12. Verify residual resources/permissions và close.

Thứ tự có thể khác nếu security containment cần revoke sớm hoặc service có dependency đặc thù. Mỗi bước phải có preconditions và evidence.

### 7.2. Kubernetes resources

Inventory:
- Deployment, StatefulSet, DaemonSet, ReplicaSet.
- Jobs, CronJobs, HPA, KEDA ScaledObjects.
- Services, Ingresses, Gateway API routes.
- ConfigMaps, Secrets, PVCs, PVs và StorageClasses.
- ServiceAccounts, Roles, RoleBindings.
- NetworkPolicies, PodDisruptionBudgets.
- Custom Resources, operators và finalizers.
- Service mesh policies, VirtualServices/DestinationRules.
- Namespaces, quotas và resource quotas.

Không xóa namespace trước khi kiểm tra PVC/PV reclaim policy, external load balancers, finalizers, operators và shared resources. Một namespace delete có thể xóa nhiều tài nguyên ngoài service scope.

### 7.3. Cloud resources và resource graph

Kiểm tra:
- Compute instances, node pools, functions và containers.
- Load balancers, target groups, gateways và NAT.
- Databases, caches, queues, buckets và disks.
- Firewall/security groups, routes, private endpoints.
- IP addresses, DNS zones, certificates, KMS keys.
- Autoscaling groups, scheduled actions và reservations.
- Monitoring, log sinks, backups và snapshots.
- IAM roles, policies, trust relationships và service principals.

Dùng provider resource IDs và dependency graph, không chỉ tên resource hoặc tag. Tag có thể thiếu/stale; tên có thể được tái sử dụng.

### 7.4. IaC source và state

Trước khi delete:
- Resolve authoritative Terraform/OpenTofu workspace/module hoặc platform source.
- Xác định state backend, lock, resource addresses và imports.
- Xem plan để biết resource nào bị destroy và dependency nào bị ảnh hưởng.
- Review replacement/retention behavior và provider deletion semantics.
- Thực hiện destroy qua pipeline được phê duyệt.
- Xác minh provider resource thực đã absent hoặc retained theo plan.
- Giữ state/history theo policy và ghi apply identity/plan reference.

Không xóa state file hoặc xóa resource address bằng tay để làm sạch. Không bỏ resource khỏi configuration mà không hiểu lifecycle: tùy workflow/provider, điều đó có thể destroy resource hoặc orphan nó.

### 7.5. Shared resource cần transfer hoặc retain

Nếu database cluster, bucket, namespace, DNS zone hoặc log sink có consumers khác:
- Chuyển ownership/resource billing sang owner chung.
- Tách service-specific schema/role/prefix/queue nếu an toàn.
- Xóa riêng service-specific data/permission.
- Giữ shared resource và cập nhật catalog/dependency graph.
- Ghi owner mới, cost allocation và operational support.

Không xóa một shared bucket chỉ vì service cũ là resource creator. **Creator không nhất thiết là owner duy nhất**.

## 8. DNS, network, certificates và external integrations

### 8.1. DNS và endpoint

Trước khi xóa DNS:
- Xác nhận clients đã migrate và traffic tới endpoint cũ đã hết trong observation window.
- Kiểm tra TTL/cache behavior và resolver propagation.
- Kiểm tra CNAME/A/AAAA/SRV records, private zones và service discovery.
- Kiểm tra certificate SANs và consumers dùng hostname.
- Kiểm tra webhook callbacks, allowlists và partner integrations.
- Giữ tombstone hoặc redirect nếu migration contract yêu cầu.

DNS record có thể được quản lý bởi IaC hoặc platform automation. Xóa trực tiếp có thể bị controller tạo lại.

### 8.2. Load balancer, firewall và network

Dọn:
- Listener/rules, target groups, backend pools.
- Security groups/firewall rules và network policies.
- Private endpoints, peering routes và NAT dependencies.
- WAF policies, rate limits và allowlists.
- Static IPs, reserved addresses và public endpoints.

Kiểm tra rule dùng chung và network path của services khác. Một firewall rule được tạo cho service cũ có thể được service khác tái sử dụng; xác minh flow logs và owner trước delete.

### 8.3. Certificates và trust

- Inventory certificate, issuer, SAN, expiry và consumers.
- Remove service-specific certificate binding sau traffic cutover.
- Revoke certificate nếu private key compromise hoặc policy yêu cầu.
- Cập nhật trust stores và mTLS peer configurations.
- Giữ certificate metadata/fingerprint cho audit, không giữ private key.
- Kiểm tra auto-renewal job và certificate controller để tránh issue lại certificate đã retire.

Xóa certificate binding không tự thu hồi certificate đã được copy. Với credential/cert compromise, cần revoke tại CA/provider và verify consumers.

### 8.4. Vendor và SaaS integrations

Kiểm tra:
- Vendor accounts, API clients và delegated OAuth grants.
- Webhooks, callback URLs và signing secrets.
- SFTP accounts, VPN access, support tunnels.
- SaaS seats/licenses và scheduled exports.
- Data processing agreements, retention/deletion attestations.
- Support tickets, escalation contacts và contract end dates.

Disable login không đủ nếu API token hoặc automation identity còn hoạt động. Yêu cầu vendor xác nhận xóa/return data theo hợp đồng khi cần và giữ evidence của xác nhận.

## 9. Chi phí, quota và tài sản vận hành còn sót

### 9.1. Billing không dừng ngay khi application shutdown

Có thể còn chi phí từ:
- Database storage, backups và snapshots.
- Reserved capacity/committed use.
- Load balancer, NAT, IP addresses và egress.
- Log ingestion, retention và metrics cardinality.
- Object storage, archive retrieval và replication.
- Registry images, artifacts và build caches.
- SaaS seats, licenses và vendor minimum commitments.
- Support plans, certificates hoặc managed service fees.

Finance owner cần phân biệt **resource deleted**, **billing stopped**, **commitment released** và **cost allocation moved**.

### 9.2. Cost closeout

- Xác định cost center/budget owner.
- Dự báo chi phí archive/retention còn tiếp tục.
- Hủy reservations/commitments nếu được phép và có lợi.
- Xóa idle resources đã được duyệt.
- Chuyển shared resource cost sang owner còn dùng.
- Đối chiếu billing sau một chu kỳ invoice.
- Ghi residual recurring costs và người chịu trách nhiệm.

Không hủy commitment dùng chung chỉ vì một service dừng.

### 9.3. Quota và capacity được giải phóng có kiểm chứng

Khi resource đã xóa, cập nhật:
- Cloud quotas/limits.
- Cluster capacity allocations.
- Database connection/storage quotas.
- Queue/topic limits.
- IP/address allocations.
- License seats.
- Platform catalog capacity reservations.

Quota có thể được dùng bởi service khác sau khi release. Ghi resource/limit đã giải phóng để tránh cấp trùng hoặc báo capacity sai.

### 9.4. Artifacts và image registry

Xác định:
- Image/tag nào thuộc service và có thể xóa.
- Artifact có dùng chung base image/library không.
- Có release evidence hoặc SBOM cần giữ không.
- Rollback window còn hiệu lực không.
- Registry retention policy và immutable tags.
- Có consumer nào pull image trực tiếp không.

Giữ artifacts cần cho audit/rollback trong retention window. Không xóa image theo prefix nếu có service khác dùng chung.

## 10. Thứ tự dọn dẹp và safety gates

### 10.1. Dependency-aware cleanup plan

Mỗi resource có:
- Resource ID/provider.
- Service owner và actual owner.
- Upstream/downstream dependencies.
- Consumer count/last-used evidence.
- Data classification/retention.
- Disposition: migrate/retain/archive/delete/shared/unknown.
- Destructive action, approver và preconditions.
- Expected deletion behavior/provider operation.
- Verification method và rollback/restore path.

### 10.2. Ví dụ cleanup order

| Thứ tự | Hành động | Gate trước khi tiếp tục |
|---:|---|---|
| 1 | Freeze new consumers/changes | Owner và sunset notice đã xác nhận |
| 2 | Migrate consumers/traffic | Contract, SLI và data checks đạt |
| 3 | Stop schedules/producers | Không còn scheduled dependency |
| 4 | Drain workers/queues | In-flight work được xử lý |
| 5 | Shutdown application runtime | Traffic/health gate xác nhận |
| 6 | Archive/retain/delete data | Data owner/legal approval |
| 7 | Revoke workload/human access | Consumers không còn dùng principal |
| 8 | Delete service-specific infra | Dependency graph không có shared users |
| 9 | Remove DNS/certs/integrations | Client/cache/trust checks đạt |
| 10 | Close cost/quota/catalog | Billing, residual resources và evidence xác minh |

Một số bước có thể đảo thứ tự theo security response. Ví dụ khi credential compromise, revoke/rotate ngay có thể diễn ra trước consumer migration.

### 10.3. Destructive gates

Trước thao tác không thể đảo:
- Xác minh actor/approver và target identity.
- Kiểm tra legal hold/retention.
- Snapshot/export nếu được yêu cầu và được phép.
- Xác nhận replacement/migration completeness.
- Kiểm tra shared dependency và consumer inventory.
- Review provider plan/diff.
- Kiểm tra backup/restore và deletion contract.
- Yêu cầu confirmation độc lập cho high-risk deletion.
- Ghi operation ID và audit event trước/sau.

Không dùng một confirm dialog duy nhất thay cho preflight. Với bulk delete, cần summary số resource/data objects, scope và exceptions rõ ràng.

## 11. Service lifecycle API và state machine

### 11.1. Decommission request

~~~json
{
  "decommissionId": "DEC-901",
  "serviceId": "legacy-catalog-api",
  "ownerTeam": "team-catalog",
  "reason": "replaced-by-catalog-platform-api",
  "replacementServiceId": "catalog-platform-api",
  "targetDate": "2027-03-01T00:00:00Z",
  "scope": {
    "environments": ["staging", "production"],
    "regions": ["region-a"],
    "resourceGroups": [
      "legacy-catalog-runtime",
      "legacy-catalog-data",
      "legacy-catalog-identities"
    ]
  },
  "dataDisposition": "REVIEW_REQUIRED",
  "legalHoldCheck": "PENDING",
  "consumerMigration": "PENDING"
}
~~~

Đây là JSON minh họa. Backend cần resolve service/resource inventory từ catalog và provider sources; client không thể tự thêm resource ngoài quyền hoặc bỏ qua data/legal gates.

### 11.2. State machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DEPRECATION_REQUESTED: owner requests retirement
    DEPRECATION_REQUESTED --> ASSESSING: authority and scope confirmed
    ASSESSING --> BLOCKED: consumer/data/legal/resource blocker
    BLOCKED --> ASSESSING: blocker resolved
    ASSESSING --> DEPRECATED: approvals and notice
    DEPRECATED --> MIGRATING: consumers move
    MIGRATING --> MIGRATION_VERIFIED: traffic and data checks pass
    MIGRATION_VERIFIED --> DRAINING: stop new work and drain
    DRAINING --> SHUTDOWN: runtime stopped
    SHUTDOWN --> DATA_FINALIZATION: archive/retain/delete approved
    DATA_FINALIZATION --> ACCESS_REVOCATION: data disposition verified
    ACCESS_REVOCATION --> RESOURCE_CLEANUP: identities revoked
    RESOURCE_CLEANUP --> VERIFYING: provider resources reconciled
    VERIFYING --> DECOMMISSIONED: evidence and residual checks pass
    VERIFYING --> BLOCKED: residual dependency/resource found
    DEPRECATED --> CANCELLED: retirement withdrawn
    MIGRATING --> ROLLBACK_REQUIRED: migration failed
    ROLLBACK_REQUIRED --> ACTIVE: restore service path
    DECOMMISSIONED --> [*]
    CANCELLED --> [*]
~~~

State **SHUTDOWN** không có nghĩa data đã xóa; **DATA_FINALIZATION** không có nghĩa credentials đã revoke; **RESOURCE_CLEANUP** không có nghĩa mọi provider resource đã absent. Mỗi transition phải có gate và evidence riêng.

### 11.3. API lifecycle

~~~http
POST /platform/v1/services/legacy-catalog-api/decommission
Content-Type: application/json

{
  "reason": "replaced-by-catalog-platform-api",
  "targetDate": "2027-03-01T00:00:00Z",
  "replacementServiceId": "catalog-platform-api"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/decommissions/DEC-901
~~~

Theo dõi workflow:

~~~http
GET /platform/v1/decommissions/DEC-901
~~~

Response nên có lifecycle state, blockers, consumers, data disposition, legal hold, identity/resource inventory, provider operations, approvers, deadlines và residual cost. API không nên trả plaintext secret, raw customer data hoặc permission details vượt scope.

### 11.4. Durable orchestration và idempotency

Decommission kéo dài qua nhiều provider và có thể bị gián đoạn. Orchestrator cần:
- Durable workflow state và per-step operation IDs.
- Idempotent adapters cho drain/disable/revoke/delete/verify.
- Retry với backoff và rate limits.
- Reconcile actual provider state trước retry.
- Dependency-aware ordering.
- Human approval gates cho data/destructive actions.
- Compensation/restore cho bước có thể đảo.
- Manual intervention cho bước không thể tự khôi phục.
- Deadline, owner và escalation cho mỗi blocker.

Nếu API delete timeout, không gửi delete lặp vô hạn; query provider để xác minh resource đã xóa, đang deleting hay còn active.

### 11.5. Tombstone và service catalog history

Sau decommission, giữ record tối thiểu:
- Service ID, previous owners và lifecycle timestamps.
- Replacement service và migration references.
- Decommission ID/reason/approvals.
- Retained data/archive references và deletion dates.
- Provider resources deleted/shared/retained.
- Identity revocation evidence.
- Residual costs hoặc legal hold.
- Audit/evidence references.

Tombstone ngăn service ID cũ bị tái sử dụng nhầm và giúp truy vết lịch sử. Nó không được chứa secret hoặc data không cần thiết.

## 12. Audit evidence và chứng minh decommission hoàn tất

### 12.1. Event taxonomy

| Event | Ý nghĩa |
|---|---|
| service.deprecation.requested | Ai đề xuất và lý do |
| service.decommission.approved | Business/owner approvals |
| service.inventory.snapshot | Inventory/resource graph snapshot |
| consumer.migration.started/completed | Consumer migration state |
| traffic.drain.started/completed | Drain và observed traffic |
| workload.shutdown | Runtime shutdown result |
| data.archive.created | Archive reference/integrity |
| data.deletion.requested/completed | Scope và provider deletion evidence |
| access.revocation.requested/completed | Principal và provider result |
| resource.deletion.requested/completed | Resource/provider operation |
| dns.record.removed | DNS change evidence |
| certificate.revoked | CA/provider verification |
| vendor.access.terminated | Vendor grants/contracts |
| cost.allocation.closed | Finance closeout |
| service.decommission.verified | Residual checks |
| service.decommission.completed | Final lifecycle close |

### 12.2. Evidence record

Mỗi event nên có:
- Event ID/type/schema version.
- OccurredAt, observedAt, ingestedAt.
- Actor, approver, executing principal.
- Service ID, resource UID/provider ID và owner.
- Decommission ID, incident/change/legal hold references.
- Disposition, policy version và approval reference.
- Provider operation ID/result.
- Evidence reference/hash và verification method.
- Retention classification và redaction metadata.

### 12.3. Nhiều nguồn độc lập

Kết hợp:
- IDP workflow/catalog state.
- Cloud provider inventory/audit.
- Kubernetes API/runtime observations.
- IAM effective permission queries.
- DNS/network flow and gateway logs.
- Database/queue/backup inventory.
- Billing/cost reports.
- Vendor confirmation/contract closeout.
- Data deletion/archive receipts.

Một event nội bộ ghi resource.deleted không đủ nếu provider vẫn còn resource. Một dashboard traffic zero không chứng minh không còn monthly job. Bằng chứng cần nêu **nguồn quan sát và giới hạn**.

### 12.4. Completeness và integrity

- Append-only audit events cho transitions.
- Correlation ID giữa service, decommission, resource và provider operations.
- Deduplicate/reconcile event retries.
- Gap detection cho inventory/telemetry.
- Immutable evidence khi policy yêu cầu.
- Access audit cho archive và deletion evidence.
- Ownership history/tombstone theo retention.
- Ghi explicit UNKNOWN nếu provider không thể xác minh.

Không đánh dấu COMPLETED khi một resource quan trọng vẫn UNKNOWN. Chuyển sang BLOCKED hoặc RESIDUAL_REVIEW với owner và deadline.

### 12.5. Chứng minh không còn access và resources

Một closeout report nên tách:
- Runtime workloads: absent/stopped/retained.
- Traffic/consumers: zero or migrated, observation window.
- Human access: service-specific grants removed.
- Workload identity: disabled/revoked or shared owner confirmed.
- Credentials/certs: revoked/expired and verified.
- Data: deleted/archived/retained with owner and expiry.
- Infrastructure: deleted/shared/retained by resource ID.
- DNS/network/vendor: removed/retained with reason.
- Cost: stopped/transferred/commitment remaining.
- Audit/catalog: tombstone and evidence retained.

Không dùng một trạng thái “all clean” nếu có retained resources hợp lệ; phải thể hiện disposition của chúng.

## 13. Rollback, cancellation và recovery boundaries

### 13.1. Trước shutdown

Nếu deprecation/migration chưa hoàn tất:
- Hủy retirement request theo approval.
- Giữ source/runtime/permissions hiện tại.
- Thông báo consumers và owner.
- Đóng migration tasks hoặc giữ chúng nếu vẫn cần.
- Ghi cancellation reason/evidence.

### 13.2. Sau shutdown nhưng trước deletion

Có thể khôi phục bằng:
- Restart/redeploy workload từ artifact được giữ.
- Restore configuration/traffic routes.
- Re-enable credentials/permissions nếu chưa revoked và còn hợp lệ.
- Repoint DNS/gateway.
- Verify data consistency và replay safety.

Không tự động re-enable credential cũ nếu đã revoke vì security reason. Có thể phải tạo credential mới và update consumers.

### 13.3. Sau data deletion hoặc key destruction

Một số bước không thể đảo:
- Hard delete database/objects sau retention.
- Crypto-shredding khi key bị hủy.
- Xóa backup hết retention.
- Vendor data deletion.
- Release IP/hostname có thể được cấp cho bên khác.
- Certificate revocation.

Khi đó rollback có thể cần restore từ backup/replica, reconstruct từ source systems hoặc chấp nhận data loss theo business decision. **Không hứa rollback nếu dữ liệu hoặc key không còn**.

### 13.4. Cancellation phải dừng các bước destructive chưa chạy

Nếu decommission bị cancel:
- Stop future destructive actions.
- Query trạng thái provider operation đang chạy.
- Không giả định delete đã dừng chỉ vì workflow canceled.
- Restore routing/ownership nếu cần.
- Giữ legal/retention state.
- Ghi resource nào đã xóa và resource nào còn.
- Tạo recovery plan cho partial deletion.
- Thông báo các owners/consumers bị ảnh hưởng.

## 14. Case study — Ngừng legacy-catalog-api

### 14.1. Bối cảnh

catalog-platform-api đã thay thế legacy-catalog-api. Hai consumer đã migrate; một batch job monthly vẫn gọi endpoint cũ. Database schema cũ chứa records cần giữ thêm theo retention. Legacy API còn một service account, DNS record, certificate và cloud load balancer.

### 14.2. Inventory và migration

1. Business owner phê duyệt sunset date; service owner mở decommission DEC-901.
2. Catalog resolver tìm API, runtime, database schema, queue, secrets, pipeline và network resources.
3. Access logs xác định web-store đã migrate; batch-reconcile vẫn gọi hàng tháng.
4. Team batch nhận migration task và test contract với catalog-platform-api.
5. Chạy dual-read/compare theo data policy, xác minh records và error handling.
6. Chuyển batch job, chờ một chu kỳ monthly chạy thành công.
7. Theo dõi traffic, DNS và database connection trong observation window.

Không coi zero traffic trong tuần đầu là đủ vì monthly batch chưa chạy.

### 14.3. Shutdown và data disposition

1. Stop schedule tạo work mới sau khi batch migration được xác minh.
2. Drain queue và chờ in-flight messages hoàn tất.
3. Đặt legacy API ở maintenance/read-only trong window đã thông báo.
4. Stop workload và xác minh gateway không còn route.
5. Data owner xác nhận schema cần archive theo retention; legal hold không tồn tại cho scope này.
6. Tạo archive encrypted, verify checksum và thử retrieval.
7. Giữ backup theo expiry đã phê duyệt; không xóa trước retention date.
8. Đặt deletion task có ngày thực hiện sau retention.

### 14.4. Identity và resource cleanup

1. Revoke service account/API token chỉ dùng bởi legacy API.
2. Kiểm tra batch-reconcile không còn dùng credential cũ.
3. Remove deployment/pipeline permissions theo service scope.
4. Xóa load balancer/target group sau khi gateway migration hoàn tất.
5. Remove DNS record sau TTL/consumer validation.
6. Revoke certificate nếu không còn dùng và CA evidence đã ghi.
7. Xóa cloud resources qua IaC pipeline sau plan review.
8. Giữ shared database cluster, archive và audit records với owner mới.

### 14.5. Definition of Done

- Không còn consumer hợp lệ gọi endpoint legacy.
- Monthly batch đã migrate và chạy thành công.
- Runtime đã shutdown và không có active traffic/worker.
- Data archive/retention được duyệt và có owner/expiry.
- Service-specific human/workload access đã revoke và verify.
- Service-specific infrastructure/DNS/cert/vendor access được xử lý.
- Shared resources được chuyển owner thay vì xóa nhầm.
- IaC/catalog/billing phản ánh trạng thái cuối.
- Tombstone, evidence và residual deletion tasks được lưu.

## 15. Failure modes và cách phục hồi

### 15.1. Bảng tình huống

| Failure | Hậu quả | Phản ứng |
|---|---|---|
| Consumer chưa migrate | Outage sau shutdown | Hold, notify owner, migrate/exception |
| Dormant monthly job bị bỏ sót | Incident theo chu kỳ | Mở rộng observation window theo cadence |
| Queue còn in-flight messages | Duplicate/lost work | Drain/requeue và verify delivery semantics |
| Data owner/legal hold chưa rõ | Xóa trái nghĩa vụ | Block data deletion, preserve scope |
| Backup bị xóa quá sớm | Không thể restore | Stop deletion, restore nếu còn, incident escalation |
| Shared resource bị xóa nhầm | Nhiều services outage | Stop/restore, dependency incident |
| IAM revoke timeout | Access còn có thể tồn tại | REVOCATION_PENDING, provider query/reconcile |
| Workload identity shared | Service khác bị gián đoạn | Tách principal hoặc chuyển ownership |
| External secret sync lại | Credential cũ quay lại | Update authoritative secret source và verify |
| IaC destroy plan stale | Xóa resource ngoài scope | Replan/review, cancel nếu chưa apply |
| Kubernetes namespace delete cascade | Xóa PVC/CR/shared objects | Preflight dependency/finalizers/reclaim policy |
| DNS cache chưa hết | Client vẫn gọi endpoint cũ | Keep safe response/compatibility window |
| Certificate bị revoke sớm | mTLS consumers outage | Inventory SAN/consumers, staged trust migration |
| Vendor token còn hiệu lực | Access ngoài ý muốn | Revoke API grants/tokens/session và verify |
| Billing còn sau shutdown | Chi phí tiếp tục | Inventory residual resources/commitments |
| Audit pipeline mất event | Không chứng minh closeout | Outbox/reconcile provider logs/gap record |
| Workflow canceled khi delete chạy | Partial deletion | Query provider state và recovery plan |
| Resource name được tái sử dụng | Audit/tombstone nhầm | Dùng immutable resource IDs và tombstone |

### 15.2. Partial state phải được hiển thị

Các trạng thái có thể gồm:
- **MIGRATION_PENDING:** consumers chưa hoàn tất.
- **SHUTDOWN_VERIFIED:** runtime dừng, data/access chưa xử lý xong.
- **DATA_RETAINED:** data còn theo retention/legal hold.
- **ACCESS_REVOCATION_PENDING:** provider chưa xác minh revoke.
- **RESOURCE_DELETE_PENDING:** provider đang deleting hoặc timeout.
- **RESIDUAL_REVIEW:** còn shared/unknown resources.
- **COST_CLOSE_PENDING:** billing/commitments chưa đóng.
- **DECOMMISSION_BLOCKED:** có blocker cần owner quyết định.

Không hiển thị COMPLETED chỉ vì deployment đã scale to zero hoặc API delete trả 202.

### 15.3. Khi nào phải giữ service ở trạng thái read-only?

Có thể cần read-only/drain period khi:
- Consumers còn cần tra cứu dữ liệu cũ.
- Migration chưa hoàn tất nhưng không nên nhận writes mới.
- Data reconciliation cần so sánh.
- Legal/compliance yêu cầu giữ accessible records.
- Replacement service chưa xử lý đủ compatibility.

Read-only mode phải có access scope, expiry, owner và audit. Nó vẫn là một operational service, có thể còn costs và security obligations.

## 16. Kiểm thử decommission và destructive workflow

### 16.1. Ma trận kiểm thử

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Approval | Owner/business/data/security approvals đúng | Unauthorized requester |
| Inventory | Resource graph đầy đủ | Stale catalog/missing provider resource |
| Consumer migration | Contract and traffic checks pass | Dormant monthly consumer |
| Traffic drain | Active requests/jobs drain | Kill in-flight work |
| Queue | Messages ack/requeue đúng | Lost/duplicate message |
| Data | Archive/delete theo policy | Legal hold hoặc retention chưa hết |
| Backup | Restore/retrieval verified | Snapshot bị xóa/không đọc được |
| Identity | Scoped access revoke verified | Nested/shared workload identity |
| Credentials | Old token/cert rejected | Cached credential/session còn sống |
| Infrastructure | IaC plan đúng scope | Shared resource in destroy plan |
| DNS/network | Endpoint/rules removed đúng | Cache/partner callback còn |
| Vendor | Delegated grants ended | Token/VPN còn active |
| Cost | Billing stopped/transferred | Reservation/backup còn tính phí |
| Audit | Events/provider receipts linked | Missing evidence/gap |
| Cancellation | Destructive steps stop/compensate | Provider delete vẫn chạy |
| Catalog | Tombstone and retained resources listed | Service ID reused prematurely |

### 16.2. Negative tests quan trọng

1. Owner yêu cầu decommission nhưng business approval thiếu → không vào destructive phase.
2. Service có monthly consumer chưa qua observation window → migration gate không pass.
3. Data legal hold status UNKNOWN → block delete/archive mutation.
4. Shared database cluster nằm trong destroy plan → policy yêu cầu platform/data owner review.
5. Service account được dùng bởi workload khác → không revoke/delete principal.
6. Human user bị remove khỏi service group nhưng nested group còn quyền → revoke chưa complete.
7. Credential revoke API timeout → state pending và reconcile.
8. Queue còn unacked messages → không shutdown worker cưỡng bức.
9. Backup archive checksum không khớp → không xóa source data.
10. Archive không restore/retrieve được → giữ blocker.
11. DNS query vẫn xuất hiện trong monthly job window → không xóa record.
12. Certificate SAN được service khác sử dụng → không revoke toàn certificate.
13. Terraform plan chứa resource ngoài service scope → cancel/review.
14. Namespace delete có PVC reclaim Retain/Delete chưa rõ → block.
15. Vendor login disabled nhưng API token còn → access closure fail.
16. Cost dashboard vẫn có charge sau resource deletion → mở residual cost task.
17. Workflow canceled nhưng provider delete đang chạy → reconcile operation state.
18. Event data.deleted bị duplicate → idempotency không xóa nhầm object khác.
19. Service ID được request tạo mới trước tombstone retention → reject hoặc require explicit successor.
20. Audit source không gửi event → closeout không giả định action thành công.

### 16.3. End-to-end rehearsal

~~~text
1. Tạo decommission request trong sandbox service.
2. Resolve owner, resource inventory và consumer graph.
3. Chạy readiness/legal/data/security approvals.
4. Migrate consumer test và verify contract/traffic.
5. Stop schedule, drain requests/queues và shutdown workload.
6. Archive synthetic data và verify retrieval/checksum.
7. Revoke test human/workload identities and credentials.
8. Delete service-specific infrastructure qua IaC test plan.
9. Kiểm tra DNS/network/vendor/cost disposition.
10. Mô phỏng provider timeout, shared resource và cancellation.
11. Reconcile actual provider state và residual inventory.
12. Lưu tombstone, evidence và closeout report.
~~~

Dùng synthetic data, sandbox identities và resources có thể xóa. Không dùng production data hoặc resource thật để thử destructive workflow.

## 17. Đo lường hiệu quả decommission

### 17.1. KPI

| Metric | Ý nghĩa |
|---|---|
| **Decommission lead time** | Từ request được chấp nhận tới verified close |
| **Consumer migration coverage** | Tỷ lệ consumers đã migrate hoặc exception được duyệt |
| **Residual traffic rate** | Traffic còn tới endpoint sau shutdown target |
| **Access revocation completion** | Tỷ lệ grants/credentials được provider xác minh revoke |
| **Orphan identity count** | Principal/credential không còn owner hoặc consumer |
| **Residual resource count** | Resource active/unknown sau closeout |
| **Residual cost** | Chi phí còn phát sinh sau shutdown |
| **Data disposition completeness** | Data scope có migrate/retain/archive/delete decision |
| **Backup retention compliance** | Backup giữ/xóa đúng retention/legal hold |
| **Evidence completeness** | Workflow có approvals, provider receipts và verification |
| **Shared resource misclassification** | Resource bị đánh dấu riêng nhưng có consumers khác |
| **Post-shutdown incident rate** | Incident do consumer/dependency bị bỏ sót |

### 17.2. Định nghĩa metric

~~~text
access_revocation_completion =
  service_grants_and_credentials_provider_verified_revoked
  / service_grants_and_credentials_requiring_revocation

consumer_migration_coverage =
  consumers_migrated_or_approved_exception
  / identified_consumers_in_scope

residual_resource_rate =
  active_or_unknown_service_resources_after_closeout
  / inventoried_service_resources

residual_cost =
  billed_cost_for_retired_service_scope
  after_shutdown_effective_date

data_disposition_completeness =
  data_objects_with_approved_final_disposition
  / identified_data_objects
~~~

Mẫu số cần rõ scope. Không tính backup được giữ hợp lệ theo retention là resource cleanup failure; nhưng phải theo dõi cost và expiry của nó.

### 17.3. Ví dụ scorecard giả định

Một tháng có 12 decommission requests:
- 7 verified COMPLETED.
- 2 BLOCKED do consumer chưa migrate.
- 1 DATA_RETAINED chờ hết retention.
- 1 ACCESS_REVOCATION_PENDING vì workload identity dùng chung.
- 1 RESIDUAL_REVIEW do DNS traffic còn xuất hiện.

Không gọi 7/12 là tỷ lệ thành công nếu các trạng thái khác chưa được phân tích. Hai blocker consumer có thể là migration issue; retained data là nghĩa vụ hợp lệ; shared identity và residual DNS cần owner xử lý. Dashboard nên phân biệt **blocked for safety, pending retention, pending revoke, residual traffic và verified complete**.

### 17.4. Đo giảm rủi ro và trải nghiệm developer

Theo dõi:
- Thời gian tìm owner/resource/dependency.
- Số lần cần platform team can thiệp thủ công.
- Tỷ lệ decommission có resource inventory tự động.
- Số orphan identities/permissions được phát hiện.
- Số shared resources được phân loại đúng.
- Chi phí tiết kiệm sau một hoặc nhiều billing cycles.
- Tỷ lệ transfer/migration có acceptance evidence.
- Thời gian truy xuất evidence khi audit.

Không tối ưu bằng cách xóa nhanh hơn nhưng bỏ qua retention, consumer cadence hoặc provider verification.

## 18. Anti-pattern và nguyên tắc thiết kế

| Anti-pattern | Rủi ro | Cách tốt hơn |
|---|---|---|
| Chỉ scale workload về zero | Data, IAM, DNS, cost còn | Full lifecycle inventory |
| Delete theo tên/tag | Xóa nhầm shared resource | Immutable provider IDs và dependency graph |
| Dựa traffic zero ngắn hạn | Bỏ sót monthly/seasonal jobs | Observation window theo business cadence |
| Xóa database trước data approval | Mất dữ liệu/vi phạm retention | Data disposition và legal hold gate |
| Coi backup là tự hết hạn | Bản sao tồn tại ngoài kiểm soát | Backup inventory, owner, expiry |
| Revoke shared service account | Workload khác outage | Consumer mapping và identity split |
| Disable login nhưng giữ API token | Access vẫn còn | Credential/token/session inventory |
| Xóa namespace không kiểm tra PVC | Mất storage/shared objects | Inspect reclaim/finalizer/operator |
| Destroy shared cloud resource | Nhiều service bị ảnh hưởng | Shared owner review và resource graph |
| Xóa IaC state bằng tay | Resource orphan hoặc destroy sai | Provider-aware plan/destroy workflow |
| Xóa DNS ngay | Cache/client còn gọi | Drain, TTL, observation and fallback |
| Revoke certificate dùng chung | mTLS consumers outage | SAN/consumer inventory and rotation |
| Chỉ disable vendor account | API token/VPN còn | Full delegated access revocation |
| Không tính residual billing | Chi phí tiếp tục | Cost closeout and billing verification |
| Không giữ tombstone | Service ID/owner history mất | Retained lifecycle metadata |
| Báo COMPLETED khi revoke pending | Quyền còn tồn tại | Provider-confirmed revoke gate |
| Retry delete mù khi timeout | Side effects khó đoán | Query/reconcile actual provider state |
| Auto-delete khi expiry | Có thể xóa data đang legal hold | Human gate và explicit disposition |
| Không có cancel/partial state | Workflow khó phục hồi | Durable state machine/compensation |
| Không đo orphan resources | Rủi ro và chi phí tích lũy | Residual inventory and alerts |

Nguyên tắc trung tâm: **ngừng một service chỉ hoàn tất khi consumers, data, identities, resources, costs và ownership đều có disposition rõ ràng và được xác minh**.

## 19. Lộ trình triển khai trong IDP

### Giai đoạn 1 — Inventory và lifecycle model

1. Chuẩn hóa service lifecycle states và decommission triggers.
2. Xác định business/service/data/security/platform owners.
3. Kết nối catalog với cloud/runtime/IAM/DNS/billing inventory.
4. Xây dependency graph và consumer discovery.
5. Phân loại resource dispositions.
6. Chọn service pilot có boundary rõ.

**Đầu ra:** inventory có owner, consumer, disposition và evidence references.

### Giai đoạn 2 — Policy và approvals

1. Định nghĩa sunset/notice requirements.
2. Định nghĩa data retention/legal hold/deletion policy.
3. Định nghĩa access/identity revocation policy.
4. Thiết kế destructive gates và separation of duties.
5. Định nghĩa observation window theo service cadence.
6. Xác định shared resource, vendor và cost owner approval.

**Đầu ra:** policy decommission có thể áp theo service criticality và data classification.

### Giai đoạn 3 — Workflow và provider adapters

1. Xây request/API/state machine có durable state.
2. Adapter cho traffic drain, shutdown, archive, revoke và delete.
3. Tích hợp IaC plan/destroy và provider resource verification.
4. Tích hợp IAM effective permissions, token/cert revoke.
5. Tích hợp DNS/network/vendor/cost closeout.
6. Xây idempotency, retry, reconciliation và compensation.
7. Lưu audit evidence/tombstone.

**Đầu ra:** một decommission workflow có thể thực thi end-to-end trên sandbox.

### Giai đoạn 4 — Pilot và kiểm thử

1. Pilot một service đã có replacement và owner rõ.
2. Diễn tập consumer migration, queue drain và rollback.
3. Test legal hold, backup retention và archive retrieval.
4. Test shared resources, nested groups và workload identity.
5. Mô phỏng provider timeout/cancellation/partial delete.
6. Đo residual traffic, access, resource và cost.

**Đầu ra:** support matrix, runbook và evidence cho từng gate.

### Giai đoạn 5 — Vận hành liên tục

1. Áp dụng workflow vào deprecation, vendor exit và environment cleanup.
2. Rà orphan service/identity/resource định kỳ.
3. Theo dõi pending revoke/delete/retention/cost.
4. Review tombstone và evidence retention.
5. Cập nhật consumer/dependency graph khi service thay đổi.
6. Đưa decommission readiness vào template/service onboarding.
7. Postmortem các sự cố do cleanup nhầm hoặc bỏ sót.

**Đầu ra:** decommission là một năng lực IDP được quản lý như phần còn lại của service lifecycle.

### 19.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Approve retirement và chấp nhận impact |
| Service owner | Điều phối inventory, migration, shutdown và closeout |
| Receiving service owner | Nhận consumers/data/capability |
| Data owner | Retention, legal hold, archive và deletion |
| Security/IAM | Revoke access, credentials và certificates |
| Platform/resource owner | Runtime/cloud/network cleanup và shared resource |
| Finance/cost owner | Budget, billing, reservation và quota |
| Legal/compliance | Hold, records và regulatory obligations |
| Vendor manager | Contract, vendor access và data return/deletion |
| IDP product owner | Workflow, APIs, adapters, evidence và metrics |

## 20. Checklist và bài tập thực hành

### 20.1. Checklist trước decommission

**Decision và ownership**
- [ ] Business owner và service owner phê duyệt retirement.
- [ ] Receiving owner/replacement service xác nhận capability.
- [ ] Data, security, platform, finance và legal owners đã xác định.
- [ ] Scope, target date, sunset date và reason được ghi.
- [ ] Open incidents/changes/contracts có owner và quyết định.

**Inventory và consumers**
- [ ] Service catalog đối chiếu runtime/cloud/IAM/DNS/billing inventory.
- [ ] API, scheduled jobs, batch, partners và dormant consumers được tìm.
- [ ] Dependency graph có owner và shared resource labels.
- [ ] Resource có disposition migrate/retain/archive/delete/shared/unknown.
- [ ] Observation window phù hợp monthly/seasonal/DR cadence.

**Migration và shutdown**
- [ ] Replacement service và contract tests đạt.
- [ ] Data migration/reconciliation được data owner duyệt.
- [ ] Consumer traffic đã chuyển và được xác minh.
- [ ] Schedules/producers được dừng đúng thứ tự.
- [ ] Requests, queues và active sessions được drain.
- [ ] Runtime shutdown được xác minh.

**Data và security**
- [ ] Retention/legal hold được kiểm tra.
- [ ] Backup/snapshot/replica/export/archive inventory đầy đủ.
- [ ] Archive retrieval/checksum được test nếu cần.
- [ ] Data deletion scope/approval/evidence rõ.
- [ ] Human/workload identities và shared principals được phân loại.
- [ ] Secrets/tokens/certificates/vendor access được revoke/rotate.
- [ ] Provider-side permission/revoke state được xác minh.

**Infrastructure và closeout**
- [ ] IaC plan/destroy được review theo resource IDs.
- [ ] Kubernetes finalizers/PVC/PV/shared resources được kiểm tra.
- [ ] DNS/network/load balancer/certificate dependencies được xác minh.
- [ ] Registry artifacts/logs/backups có disposition.
- [ ] Billing/reservations/licenses/quotas được đóng hoặc chuyển.
- [ ] Residual resources/costs có owner và expiry.
- [ ] Tombstone, audit evidence và closeout report được lưu.
- [ ] Decommission không COMPLETED khi còn UNKNOWN critical state.

### 20.2. Bài tập A — Ngừng service thay thế

legacy-catalog-api đã được thay bởi catalog-platform-api. Web-store đã migrate, batch-reconcile chạy hàng tháng vẫn gọi endpoint cũ. Database còn dữ liệu cần giữ theo retention.

Hãy:
1. Xác định consumer discovery và observation window.
2. Thiết kế batch migration và contract test.
3. Quyết định thời điểm traffic drain/shutdown.
4. Xác định data disposition và backup expiry.
5. Xác định identities, DNS, certificates và resources cần revoke/delete.
6. Viết Definition of Done và residual tasks.

**Tiêu chí đạt:** không shutdown khi monthly consumer chưa được xác minh và không xóa data trước retention gate.

### 20.3. Bài tập B — Shared workload identity

Một service account của legacy-catalog-api cũng được dùng bởi reporting-job và một CI runner cũ.

Hãy:
- Inventory actual consumers và effective permissions.
- Thiết kế principal mới cho từng workload.
- Migrate workload/runner.
- Revoke principal cũ khi không còn dependency.
- Xác minh provider từ chối token cũ.
- Giữ audit subject mapping mà không lưu secret.

### 20.4. Bài tập C — Legal hold và backup

Database chính có thể xóa sau migration, nhưng một snapshot đang nằm trong legal hold và các automated backups còn retention 30 ngày.

Hãy:
1. Tách primary database, snapshot và backup disposition.
2. Xác định ai có quyền release legal hold.
3. Thiết kế encrypted archive/access policy.
4. Lập deletion task sau retention.
5. Chọn evidence chứng minh archive integrity và deletion.
6. Xác định cost owner trong thời gian giữ backup.

### 20.5. Bài tập D — Partial delete và provider timeout

IaC destroy trả timeout sau khi xóa load balancer; database vẫn active, IAM revoke chưa rõ và workflow bị cancel.

Hãy:
- Query provider actual state cho từng resource.
- Xác định operation IDs và dependency order còn lại.
- Chọn rollback/restore hay tiếp tục decommission.
- Không retry delete mù.
- Giao owner cho REVOCATION_PENDING và RESOURCE_DELETE_PENDING.
- Cập nhật catalog state và audit timeline.

### 20.6. Bài tập E — Đánh giá scorecard

Một tháng có 12 requests: 7 completed, 2 blocked do consumer, 1 retained data, 1 access revocation pending vì shared identity, 1 residual DNS traffic.

Hãy:
1. Phân nhóm state và quyết định cái nào là blocker an toàn.
2. Tính các metric với mẫu số rõ.
3. Đề xuất alert cho orphan identity và residual traffic.
4. Nêu một cải tiến catalog/dependency discovery.
5. Giải thích vì sao retained data không phải cleanup failure nhưng vẫn có cost/owner.

### Câu hỏi tự kiểm tra

1. Deprecation khác shutdown và decommission thế nào?
2. Vì sao scale workload về zero chưa hoàn tất retirement?
3. Những owner nào cần tham gia quyết định ngừng service?
4. Tìm consumer ẩn ngoài source code bằng cách nào?
5. Khi nào traffic zero chưa đủ để xóa endpoint?
6. Vì sao data disposition cần tách khỏi service shutdown?
7. Legal hold ảnh hưởng deletion ra sao?
8. Backup/snapshot có thể tồn tại ở những đâu?
9. Vì sao delete identity khác revoke permission?
10. Làm sao xử lý workload identity dùng chung?
11. Vì sao phải drain queue trước khi stop worker?
12. Kubernetes namespace delete có thể gây cascade nào?
13. Terraform state/configuration và destroy plan cần phối hợp thế nào?
14. DNS cache và certificate trust ảnh hưởng cutover ra sao?
15. Billing có thể tiếp tục sau application shutdown vì lý do gì?
16. Tombstone có mục đích gì?
17. Khi provider delete timeout, vì sao không retry mù?
18. Điều kiện nào cho phép đánh dấu COMPLETED?
19. Làm sao phân biệt retained resource hợp lệ với orphan resource?
20. KPI nào phản ánh decommission an toàn và tiết kiệm thực tế?

**Tiêu chí hoàn thành:** nối được chuỗi **retirement decision → owner/consumer inventory → migration and traffic drain → data disposition → identity revocation → dependency-aware resource cleanup → cost/catalog closeout → provider verification → tombstone and audit**.

## Kết luận

**Ngừng dịch vụ, thu hồi quyền và dọn tài nguyên theo quy trình** là một phần thiết yếu của quản lý vòng đời IDP. Một service có thể ngừng nhận traffic nhưng vẫn còn scheduled jobs, data, backups, identities, certificates, DNS, shared infrastructure và billing. Vì vậy decommission phải bắt đầu bằng inventory và dependency graph, có owner/approvals cho từng disposition, chuyển consumers và drain work trước khi shutdown, rồi xử lý dữ liệu theo retention/legal hold.

Quyền cần được thu hồi theo từng lớp human/workload identity, credentials, sessions và provider grants; hạ tầng cần được dọn qua dependency-aware plan, có review IaC và xác minh provider state. Shared resources và retained archives phải được chuyển owner hoặc ghi expiry rõ. Nếu provider timeout, legal hold chưa rõ hoặc resource còn consumer, workflow phải thể hiện BLOCKED/PENDING và giao owner thay vì giả định đã hoàn tất.

Một decommission hoàn chỉnh không có nghĩa mọi thứ đều bị xóa. Nó có nghĩa **mọi service capability đã kết thúc đúng kế hoạch, consumers được chuyển, quyền không còn cần đã bị thu hồi có kiểm chứng, tài nguyên còn lại có owner/retention rõ và toàn bộ quá trình có thể kiểm toán**.


