# Thu hồi thông tin xác thực khi dịch vụ hoặc môi trường bị xóa

## 1. Xóa service phải kết thúc cả danh tính và quyền truy cập của nó

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn (*golden paths*). Service catalog ghi nhận owner và dependency; software template chuẩn hóa cấu hình; self-service API điều phối provision, secret binding, certificate và runtime identity. Khi một service hoặc environment không còn được sử dụng, nền tảng phải kết thúc các quyền truy cập và danh tính đã cấp trong suốt vòng đời đó.

Một service **orders-api** có thể đã nhận database credential, API key của đối tác, workload identity, certificate mTLS, quyền đọc secret, KMS key access, CI deploy token và quyền truy cập cloud resources. Nếu chỉ xóa Deployment hoặc repository, các credential này có thể vẫn hoạt động. Một job cũ, một bản backup hoặc một máy developer có thể tiếp tục dùng credential sau khi service được xem là đã xóa.

**Decommissioning an toàn** là quy trình kết thúc có kiểm soát một service/environment, bao gồm xác định dependency, ngừng traffic, thu hồi danh tính và credential, đóng lease/session, xóa hoặc giữ tài nguyên theo policy, cập nhật inventory/catalog và lưu bằng chứng. Mục tiêu là bảo đảm **không còn principal hoặc consumer nào được quyền truy cập ngoài chủ đích**, đồng thời không phá hủy dữ liệu cần giữ theo yêu cầu vận hành, pháp lý hoặc kiểm toán.

Xóa một service không đồng nghĩa xóa mọi tài nguyên dùng chung. Một database, CA, KMS key, service account hoặc API credential có thể được nhiều service sử dụng. Trước khi revoke hoặc delete, cần xác định **ownership và dependency thực tế** để tránh ảnh hưởng workload còn hoạt động.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt service deletion, environment teardown, deprovisioning, credential revocation và data retention.
2. Lập inventory các identity, secret, certificate, key, lease, token và consumer phụ thuộc.
3. Thiết kế thứ tự teardown để dừng traffic, workload, credential và tài nguyên an toàn.
4. Thu hồi database account, API key, cloud access, workload identity, certificate và KMS permissions.
5. Phân biệt credential riêng với credential dùng chung và tránh revoke nhầm.
6. Xử lý scheduled jobs, CI/CD, backup, DR, external partners và consumer không còn owner.
7. Tự động hóa decommissioning bằng state machine, idempotency, reconciliation và approval.
8. Lưu tombstone/audit evidence, giữ dữ liệu theo retention và xác minh không còn truy cập.

## 2. Phân biệt các khái niệm trong quá trình kết thúc service

Các thao tác thường được gọi chung là delete nhưng có ý nghĩa và tác động khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Disable** | Tạm ngăn một identity hoặc resource hoạt động | Tắt deploy pipeline trong lúc điều tra |
| **Revoke** | Làm credential/token/certificate không còn được chấp nhận | Revoke API token hoặc certificate |
| **Deprovision** | Thu hồi tài nguyên đã cấp | Xóa database instance hoặc cloud resource |
| **Decommission** | Kết thúc service/environment theo quy trình đầu-cuối | Ngừng traffic, revoke identity, deprovision và lưu audit |
| **Delete** | Xóa một object/data theo semantics của hệ thống | Xóa repository hoặc catalog entry |
| **Retire** | Đánh dấu tài sản không còn dùng, giữ metadata hoặc artifact theo policy | Retire certificate version |
| **Archive** | Giữ dữ liệu ở trạng thái ít truy cập theo retention | Archive audit records |
| **Transfer ownership** | Chuyển trách nhiệm và quyền quản lý sang owner mới | Chuyển service cho team khác |

Một service có thể được disable trước, sau đó chuyển owner, archive dữ liệu rồi mới decommission. Nếu chỉ xóa catalog entry, các credential ngoài catalog có thể vẫn hoạt động.

### 2.1. Service deletion và environment teardown khác nhau

- **Xóa service:** service không còn tồn tại ở bất kỳ environment nào, hoặc được thay thế bằng service khác. Cần xử lý toàn bộ identity, credentials, resources, domains và consumers của service.
- **Xóa environment:** chỉ một environment như preview, staging hoặc production bị kết thúc; service có thể tiếp tục tồn tại ở environment khác.
- **Xóa một deployment:** một phiên bản/replica được thay thế, service và identity có thể vẫn tồn tại.
- **Xóa repository:** source control project bị xóa hoặc archive; runtime credentials và cloud resources có thể vẫn tồn tại.
- **Xóa team/owner:** trách nhiệm thay đổi; không tự động có nghĩa service cần xóa.

IDP cần biểu diễn scope rõ để không thu hồi identity production khi chỉ xóa staging.

### 2.2. Decommissioning không phải incident response

Routine decommissioning có thể dừng traffic và chuyển consumer theo lịch. Khi credential bị compromise, phải ưu tiên containment và có thể revoke ngay cả khi chưa tìm hết dependency. Hai luồng có thể dùng chung inventory và automation nhưng khác thứ tự, approval và chấp nhận downtime.

### 2.3. Xóa service không có nghĩa xóa audit

Service có thể không còn hoạt động nhưng vẫn cần giữ:

- Ai đã tạo, thay đổi và xóa service.
- Principal nào từng có quyền truy cập.
- Credential/certificate nào đã được cấp và thu hồi.
- Policy/approval và change reference.
- Thời điểm decommission và bằng chứng xác minh.
- Data retention/legal hold và owner chịu trách nhiệm.

Audit/tombstone cần tránh chứa plaintext secret. Giữ metadata và bằng chứng có thể kiểm tra, không giữ credential để “phòng khi cần”.

## 3. Xác định scope và quyền yêu cầu xóa

Một request decommissioning cần xác định chính xác đối tượng và phạm vi ảnh hưởng trước khi thực hiện thao tác phá hủy hoặc revoke.

### 3.1. Thông tin cần có

- Service ID hoặc environment ID ổn định.
- Owner hiện tại và người yêu cầu.
- Environment/account/cluster/region liên quan.
- Lý do và change/incident reference.
- Thời điểm mong muốn kết thúc.
- Tác động tới consumer, domain, database và partner.
- Yêu cầu archive/retention/legal hold.
- Người phê duyệt theo mức độ quan trọng.
- Cách liên hệ owner và nhóm vận hành trong thời gian chuyển tiếp.

Không dùng display name làm định danh duy nhất. Tên service có thể trùng hoặc đổi; ID ổn định và environment scope giúp tránh xóa nhầm.

### 3.2. Authorization của người yêu cầu

Self-service API phải xác minh:

- Người yêu cầu là owner hoặc principal được ủy quyền.
- Service/environment thuộc phạm vi quản lý của họ.
- Có quyền decommission theo policy và criticality.
- Approval cần thiết đã hoàn tất.
- Request không xung đột với incident, legal hold hoặc change freeze.
- Tài nguyên được xác định đúng tenant/account/region.

Không chấp nhận một request chỉ vì caller biết service ID. Không để caller tự gửi danh sách arbitrary secret IDs rồi yêu cầu revoke.

### 3.3. Approval theo mức rủi ro

| Đối tượng | Approval thường cần cân nhắc |
| --- | --- |
| Preview environment cá nhân | Owner hoặc automation theo TTL |
| Staging service dùng resource riêng | Service owner và platform policy |
| Production service | Service owner, application owner và operations/change approver |
| Shared database/identity/KMS key | Tất cả resource owners liên quan và platform/security |
| CA/trust anchor/signing root | PKI/security authority và dual control |
| Legal hold/data archive | Data owner, compliance/legal theo policy |
| Emergency compromise | Incident commander/security authority theo break-glass |

Đây là ma trận tham khảo; tổ chức phải cấu hình theo risk model. Một service production nhỏ vẫn có thể dùng shared credential có blast radius lớn.

### 3.4. Không xóa trong khi request còn mơ hồ

Nếu owner, dependency, environment hoặc data retention chưa rõ, request phải vào trạng thái **needs_review** hoặc **blocked**. Không tự suy đoán từ tên folder, repository hoặc display name. Gán owner tạm thời để điều tra và đặt thời hạn xử lý.

## 4. Lập inventory trước khi thu hồi

Không thể thu hồi an toàn nếu không biết service đã nhận gì và ai còn sử dụng. Decommissioning cần tạo một **dependency graph** giữa service, identity, credential, resource, consumer và owner.

### 4.1. Các nhóm tài sản phải tìm

| Nhóm | Ví dụ |
| --- | --- |
| Workload identity | Kubernetes ServiceAccount, cloud workload identity, SPIFFE ID |
| User/service accounts | Database login, provider service principal, robot account |
| Static secrets | Password, API key, webhook secret, SSH key |
| Tokens and sessions | Access token, refresh token, session, OAuth grant |
| Certificates and keys | TLS/mTLS certificate, private key, signing/encryption key |
| Dynamic credentials | Database lease, cloud session, short-lived token |
| Secret bindings | Binding tới secret manager, KMS, certificate store |
| IAM permissions | Role binding, policy attachment, trust policy, group membership |
| CI/CD identities | Deploy key, runner token, OIDC trust, environment secret |
| Network identity | DNS, IP allowlist, firewall rule, mTLS peer mapping |
| Data/resource | Database, bucket, queue, topic, volume, snapshot |
| External integration | Partner account, webhook, SaaS app, API consumer |

### 4.2. Nguồn dữ liệu để khám phá

IDP có thể tổng hợp từ:

- Service catalog và resource bindings.
- Secret manager access/audit logs.
- Cloud IAM, KMS/HSM và certificate manager inventory.
- Kubernetes workloads, RBAC, Secrets, ingress và service mesh.
- CI/CD projects, runners, variables và deploy environments.
- Database users, grants, connection audit và scheduled jobs.
- DNS, gateway, load balancer, firewall và network policy.
- Cloud resources, tags, owner labels và billing metadata.
- Partner integration records và contract owner.
- Backup, archive và disaster recovery inventory.

Không nguồn nào đầy đủ một mình. Manifest có thể thiếu job ngoài cluster; audit log không thấy consumer lâu không hoạt động; catalog có thể chưa được cập nhật. Phải đối chiếu nhiều nguồn và ghi mức độ tin cậy.

### 4.3. Consumer inventory

Mỗi credential/binding cần biết:

- Credential/binding reference.
- Principal hoặc provider account.
- Consumer service/job/instance.
- Environment, region và resource scope.
- Owner và criticality.
- Delivery mode và refresh behavior.
- Last seen/last successful use.
- Revocation mechanism.
- Shared/private status.
- Retention/backup dependency.
- Current status và evidence source.

Không đưa secret value vào inventory. Version reference, principal ID, key handle hoặc certificate serial có thể được dùng nếu được phân quyền.

### 4.4. Shared resource phải được tách khỏi resource riêng

Ví dụ một database cluster có thể phục vụ orders-api, billing-api và reporting. Xóa orders-api không được xóa cluster hoặc revoke database admin identity dùng chung. Cần:

1. Xác định principal/binding riêng của orders-api.
2. Kiểm quyền của principal có bị dùng bởi service khác không.
3. Revoke binding riêng và loại grants riêng.
4. Chỉ deprovision shared resource khi mọi owner đã xác nhận.
5. Ghi dependency còn lại và owner tiếp tục chịu trách nhiệm.

Nếu không thể tách credential đang dùng chung, có thể cần tạo credential riêng cho các consumer còn lại trước khi thu hồi.

## 5. Thứ tự decommissioning an toàn

Decommissioning cần sắp xếp theo dependency. Nếu xóa secret store trước khi workload dừng, job cleanup có thể không còn credential để hoàn tất. Nếu revoke identity trước khi ngừng traffic, service có thể mất khả năng trả request. Nếu xóa database trước khi export/archive, dữ liệu cần giữ có thể mất.

### 5.1. Các phase khuyến nghị

~~~mermaid
flowchart TD
    A[Request and authorization] --> B[Discover dependencies and data obligations]
    B --> C[Freeze changes and announce window]
    C --> D[Drain traffic and stop new work]
    D --> E[Stop jobs, workloads and integrations]
    E --> F[Revoke identities, credentials and permissions]
    F --> G[Deprovision dedicated resources]
    G --> H[Archive or dispose data by policy]
    H --> I[Verify access denied and no active consumers]
    I --> J[Write tombstone and close catalog entry]
~~~

Đây là thứ tự routine tham khảo. Có thể thay đổi với loại tài nguyên cụ thể, nhưng phải bảo đảm credential cần cho cleanup còn tồn tại tới khi công việc phụ thuộc hoàn tất. Khi compromise, containment có thể phải đi trước drain traffic.

### 5.2. Phase 1 — request, scope và approval

- Xác thực requester và owner.
- Xác định service/environment/account/region chính xác.
- Kiểm legal hold, retention, backup và data owner.
- Kiểm shared resource và external dependency.
- Chọn maintenance/decommission window.
- Ghi operation ID, change reference và approval.

### 5.3. Phase 2 — freeze và thông báo

- Chặn tạo resource/credential mới cho scope sắp xóa.
- Dừng thay đổi cấu hình ngoài operation decommission.
- Thông báo owner, consumer, partner và on-call liên quan.
- Xác định thời điểm ngừng nhận traffic và job schedule.
- Tạo snapshot/backup nếu policy yêu cầu và đã kiểm tra restore.
- Giữ quyền cleanup tối thiểu cho controller trong thời gian cần thiết.

Freeze không có nghĩa khóa toàn bộ tài khoản owner hoặc xóa mọi quyền quản trị. Cần giữ principal vận hành đủ để hoàn tất teardown và audit.

### 5.4. Phase 3 — drain traffic và dừng công việc mới

- Gỡ service khỏi routing/load balancer/service discovery.
- Ngừng nhận request mới hoặc chuyển traffic tới replacement.
- Drain connection và xử lý request/transaction đang chạy.
- Dừng queue consumers và scheduled triggers.
- Chặn event/webhook mới nếu service không còn xử lý.
- Kiểm tra traffic thực tế và thời gian drain.

Không xóa DNS/route trước khi xác định client cache, TTL và partner behavior. Một số client có thể tiếp tục gọi endpoint cũ sau khi record được xóa.

### 5.5. Phase 4 — dừng workload và automation

- Scale workload về zero hoặc xóa runtime objects theo scope.
- Dừng cron, batch, serverless trigger và worker.
- Tắt CI/CD deployment triggers và scheduled pipelines.
- Thu hồi runner/agent registration.
- Dừng service mesh identity renewal cho workload đã kết thúc.
- Kiểm process/VM/Pod còn hoạt động và autoscaler không tái tạo.

Giữ evidence về instance đã dừng. Một deployment object đã xóa không chứng minh mọi process ngoài cluster đã dừng.

### 5.6. Phase 5 — thu hồi danh tính và credential

Khi consumer đã dừng hoặc đã chuyển, thu hồi credential, token, certificate, lease và IAM grants. Nếu credential dùng chung, chỉ revoke binding/principal riêng của service. Kiểm provider-side status và xác minh old access bị từ chối.

### 5.7. Phase 6 — deprovision, archive và đóng

- Xóa tài nguyên riêng sau khi dependency đã gỡ.
- Giữ hoặc archive dữ liệu theo retention/legal hold.
- Xử lý backup/snapshot theo policy.
- Kiểm không còn quyền truy cập ngoài chủ đích.
- Ghi tombstone và audit evidence.
- Đóng service catalog entry hoặc đánh dấu retired.

## 6. Ngừng traffic và dừng consumer trước khi thu hồi

Credential có thể đang được dùng trong kết nối hoặc transaction hiện hữu. Routine teardown thường cần dừng việc phát sinh work mới và cho consumer hoàn tất công việc trước khi revoke.

### 6.1. Drain theo loại workload

| Consumer | Hành động |
| --- | --- |
| HTTP service | Remove khỏi load balancer, readiness false, drain requests |
| Worker/queue consumer | Pause subscription, stop pulling message mới, hoàn tất hoặc requeue |
| Cron/scheduled job | Disable schedule và kiểm không có execution đang chạy |
| Batch pipeline | Chờ job kết thúc hoặc dừng theo checkpoint |
| Serverless | Disable trigger/event source, kiểm invocation đang chạy |
| Webhook | Gỡ endpoint/disable subscription ở provider |
| Database client | Stop new connections, drain pool và transaction |
| Service mesh workload | Remove endpoint, stop proxy/agent renewal |
| CI/CD runner | Disable project/environment trigger, drain active jobs |

### 6.2. Xử lý queue và message đang tồn tại

Service có thể đã nhận message nhưng chưa xử lý. Cần quyết định:

- Message sẽ được xử lý bởi service replacement hay requeue?
- Có thể replay an toàn/idempotent không?
- Queue/topic thuộc riêng service hay dùng chung?
- Credential nào cần giữ để đọc/ack trong thời gian drain?
- Consumer group/offset có cần archive?
- Khi nào có thể revoke queue access?

Không xóa queue hoặc revoke quyền trước khi xác định message và data retention.

### 6.3. Session, connection và cache

Ngừng traffic mới không nhất thiết đóng mọi session. Kiểm:

- HTTP keep-alive và connection pools.
- Database transactions và idle sessions.
- TLS session resumption.
- OAuth access/refresh tokens.
- WebSocket/stream connections.
- Cache entries và local credential caches.

Nếu cần chặn truy cập ngay, có thể phải revoke token/credential và đóng session theo khả năng provider. Routine drain có thể cho một grace period; compromise incident có thể không cho phép.

### 6.4. Ngăn workload tự tái tạo

Xóa Pod nhưng Deployment, autoscaler, GitOps controller hoặc scheduler còn tồn tại thì workload có thể xuất hiện lại. Cần dừng nguồn desired state:

- GitOps application/repository path.
- Deployment/StatefulSet/DaemonSet.
- HPA/KEDA/autoscaling policy.
- CronJob/EventBridge/Cloud Scheduler.
- Serverless trigger.
- Terraform/infra pipeline hoặc operator custom resource.

Không chỉ xóa runtime object; phải xử lý controller có thể tái tạo nó.

## 7. Thu hồi workload identity và service accounts

Identity là gốc của nhiều quyền truy cập. Khi service/environment kết thúc, phải làm cho workload không còn lấy được token/certificate mới và các identity đã cấp không còn được chấp nhận theo policy.

### 7.1. Kubernetes ServiceAccount

Kiểm tra và xử lý:

- Workload nào tham chiếu ServiceAccount.
- RoleBinding/ClusterRoleBinding nào cấp quyền.
- Token projection và bound service account token.
- Secret token legacy nếu còn tồn tại.
- Admission policy hoặc operator tự tạo workload.
- Pod/Job còn chạy và node cache.

Xóa ServiceAccount không nhất thiết thu hồi mọi token đã phát hành tức thì trong mọi hệ thống. Cần hiểu token validation, expiry, issuer, audience và revocation semantics của cluster.

### 7.2. Cloud workload identity federation

Một cloud role có thể tin OIDC issuer và subject/audience của workload. Khi xóa service/environment:

1. Gỡ trust binding hoặc subject condition riêng.
2. Thu hồi role/policy attachment nếu chỉ service đó dùng.
3. Kiểm token/session đã cấp và thời hạn.
4. Disable access key tĩnh nếu còn tồn tại.
5. Kiểm cloud audit sau cutoff.
6. Xác minh principal không thể lấy credential mới hoặc gọi API được bảo vệ.

Không xóa OIDC provider hoặc trust root dùng chung khi chỉ một service bị xóa.

### 7.3. SPIFFE/SPIRE hoặc workload certificate identity

- Xóa registration entry/selector riêng của workload.
- Ngăn agent cấp SVID mới cho identity đã retired.
- Thu hồi trust/authorization mapping theo policy.
- Kiểm certificate còn hiệu lực và consumer revocation behavior.
- Xác minh peer không còn chấp nhận identity cũ.
- Giữ trust domain/CA nếu các workload khác còn dùng.

Một SVID ngắn hạn có thể tự hết hạn, nhưng không nên chỉ chờ expiry nếu identity bị compromise hoặc cần chặn truy cập ngay.

### 7.4. Service principal và robot account

Với provider service principal:

- Disable principal nếu chỉ service đó dùng.
- Xóa credential, federated identity hoặc client secret gắn với principal.
- Gỡ role assignment và group membership.
- Revoke grant/session theo provider semantics.
- Kiểm app registrations, webhook subscriptions và automation.
- Xác minh principal không còn token/permission hữu hiệu.

Nếu principal dùng chung, tách consumer sang principal riêng trước khi disable.

## 8. Thu hồi static secrets, tokens và dynamic leases

Secret manager có thể xóa binding nhưng provider-side credential vẫn hoạt động. Cần thực hiện revoke tại nơi xác thực credential, không chỉ xóa reference khỏi IDP.

### 8.1. Static password và API key

Đối với password/API key:

- Xác định provider account và credential ID.
- Disable/revoke credential tại provider.
- Xóa hoặc retire secret version theo retention policy.
- Xóa binding/consumer permission khỏi secret manager.
- Kiểm provider audit và test credential cũ bị từ chối.
- Xử lý bản sao ở CI variables, local files, config stores và backup theo policy.

Không log hoặc in credential để chứng minh đã revoke. Dùng provider status, credential ID và test an toàn.

### 8.2. OAuth access token, refresh token và grants

Xóa client secret không nhất thiết vô hiệu hóa access token đã cấp. Cần xác định:

- Client/application registration.
- Access token TTL và resource audience.
- Refresh token/session/grant.
- Introspection/revocation semantics.
- Resource server cache và session state.
- Token có được lưu ở browser/mobile/client ngoài control không.

Disable client hoặc revoke grant/session theo khả năng issuer. Kiểm old token bị từ chối hoặc hết hiệu lực theo policy. Không chỉ xóa secret trong vault rồi cho rằng token đã mất hiệu lực.

### 8.3. Dynamic secrets và leases

- Revoke database lease và disable dynamic user.
- Revoke cloud session/token theo provider.
- Stop lease renewal.
- Xóa consumer registration.
- Đóng connection/session còn dùng lease.
- Xác minh lease cũ không còn tạo quyền truy cập.

Nếu lease hết hạn tự nhiên, vẫn cần kiểm provider-side account cleanup và permission không còn tồn tại.

### 8.4. Secret manager policy và binding

Xóa:

- Binding riêng của service/environment.
- Read permissions và workload access policy.
- Secret sync/controller mapping.
- Rotation/renewal schedules.
- Event subscriptions và automation.

Giữ metadata/audit theo retention. Không xóa secret manager namespace hoặc mount dùng chung nếu còn consumer khác.

## 9. Thu hồi certificate, private key và trust mapping

Certificate có thể vẫn được peer chấp nhận cho tới NotAfter hoặc tới khi revocation được áp dụng. Xóa file khỏi workload không làm certificate mất hiệu lực ở phía verifier.

### 9.1. Certificate lifecycle khi decommission

- Xác định serial/fingerprint, issuer, SAN, profile và consumer.
- Ngừng phân phối certificate mới cho identity đã retired.
- Revoke leaf certificate nếu policy yêu cầu hoặc có nguy cơ compromise.
- Gỡ certificate khỏi ingress/proxy/keystore/runtime.
- Xác minh endpoint không còn trình certificate cũ.
- Kiểm CRL/OCSP/short-lived certificate semantics ở peer.
- Giữ certificate metadata và audit theo retention.

Với routine service retirement, có thể không cần revoke certificate đã hết hạn hoặc không còn được trình bày, tùy policy. Với compromise hoặc cấp sai identity, cần revoke/distrust theo incident process.

### 9.2. Private key và KMS/HSM

- Disable key operation hoặc key version nếu không còn consumer.
- Gỡ IAM permission cho service principal.
- Xóa key file/volume/runtime copy theo policy.
- Xử lý backup/snapshot và artifact có thể chứa key.
- Kiểm HSM/KMS audit để phát hiện operation sau cutoff.
- Chỉ destroy key khi đã đánh giá dependency và retention.

Không destroy encryption key nếu dữ liệu còn cần đọc hoặc đang bị legal hold. Có thể cần archive key có kiểm soát hoặc chuyển data sang key mới trước.

### 9.3. Signing key khác encryption key

Nếu service bị xóa nhưng đã phát hành JWT, artifact hoặc chữ ký:

- Verifier có thể vẫn cần public key để xác minh dữ liệu hợp lệ cũ.
- Private signing key có thể disable ngay sau khi producer dừng.
- Public verification key có thể được giữ tới hết token/artifact retention.
- Nếu private key bị compromise, phải đánh giá token/artifact đã ký và policy reject.

Nếu key dùng để mã hóa dữ liệu còn giữ, không xóa key trước khi hoàn tất re-encryption/rewrap hoặc archive strategy.

### 9.4. CA và trust bundle dùng chung

Không revoke intermediate CA, root CA hoặc xóa trust bundle dùng chung khi chỉ một service bị xóa. Chỉ gỡ:

- Leaf certificate của service.
- Workload registration/identity mapping riêng.
- Binding và permission riêng.
- Trust mapping/authorization policy dành riêng cho peer đó.

Thay đổi CA/trust anchor cần change hoặc incident ở cấp PKI/platform, không phải tác vụ xóa service thông thường.

## 10. Thu hồi quyền database và dữ liệu

Database có nhiều lớp identity: login, role, schema grants, replication, backup access, connection proxy và application credential. Xóa database instance mà không xử lý user/grants có thể để lại quyền trên database khác.

### 10.1. Thu hồi database principal

Với login riêng của service:

1. Xác định login, role membership, grants, ownership và active sessions.
2. Dừng workload/connection pool và scheduled jobs.
3. Chuyển quyền sở hữu object cần giữ sang owner phù hợp.
4. Revoke grants và disable/drop login theo policy.
5. Terminate sessions còn hoạt động nếu cần.
6. Xác minh login cũ không thể kết nối.
7. Kiểm audit và catalog.

Không drop role đang sở hữu object hoặc được service khác dùng mà chưa chuyển ownership/dependency.

### 10.2. Shared database user

Nếu nhiều service dùng chung một database user, không thể thu hồi user đó khi xóa một service. Hãy:

- Xác định mọi consumer.
- Cấp login riêng cho consumer còn hoạt động.
- Chuyển từng consumer và xác minh.
- Revoke grants hoặc login cũ chỉ khi không còn dependency.
- Tách shared admin account khỏi application account.

Một credential dùng chung là nợ kiến trúc vì làm tăng blast radius và khiến decommissioning khó chứng minh.

### 10.3. Data retention và legal hold

Trước khi xóa database/schema/bucket:

- Xác định data owner và classification.
- Kiểm retention period và legal hold.
- Xác định backup, snapshot, replica và export.
- Lập archive/restore requirement.
- Mã hóa archive và giới hạn người truy cập.
- Ghi ngày hết retention và quy trình disposal.
- Xác minh dữ liệu đã được xử lý theo policy.

Decommission service không tự động cho phép xóa dữ liệu khách hàng, audit hoặc dữ liệu chịu quy định lưu trữ.

### 10.4. Backup, snapshot và disaster recovery

Credential có thể còn trong:

- Database snapshots và backup images.
- Volume snapshots.
- Object storage exports.
- DR replicas và warm standby.
- Test restore environments.
- Backup catalogs và recovery automation.

Không nhất thiết xóa backup ngay nếu retention yêu cầu. Cần bảo đảm quyền truy cập backup được kiểm soát, credentials trong backup được revoke hoặc không còn hiệu lực, và dữ liệu được xóa khi retention hết hạn.

## 11. Thu hồi cloud IAM, KMS và resource permissions

Cloud permissions thường tồn tại độc lập với runtime resource. Xóa VM/cluster không tự động xóa IAM role, trust policy, access key, service principal hoặc KMS grant.

### 11.1. IAM cleanup

Kiểm:

- Role/service principal riêng.
- Trust relationship và OIDC federation subject.
- Policy attachments và inline policies.
- Group membership và permission sets.
- Access keys, client secrets và certificates.
- Session tokens và role assumptions.
- Resource policies, bucket policies, queue/topic policies.
- Cross-account grants và partner access.

Thu hồi quyền riêng trước, giữ shared role/provider/trust root nếu còn service khác sử dụng.

### 11.2. KMS grants và key access

- Xóa grant riêng của principal.
- Gỡ key policy statements dành cho service.
- Disable hoặc retire key nếu chỉ service đó dùng và dữ liệu không còn phụ thuộc.
- Giữ key cần để giải mã archive/backup theo retention.
- Kiểm audit sau cutoff để phát hiện crypto operation bất thường.

Không xóa shared KEK hoặc key-encryption key khi còn ciphertext/data key cần đọc. Có thể revoke principal access trong khi vẫn giữ key cho data owner hợp lệ.

### 11.3. Cloud resources và dependency

Trước khi delete resource:

- Kiểm load balancer, target group, IP, DNS và firewall.
- Kiểm storage, snapshots, encryption keys và replication.
- Kiểm queue/topic/event subscriptions.
- Kiểm IAM role/instance profile/workload identity.
- Kiểm managed database users và parameter/secret bindings.
- Kiểm autoscaling, scheduler và deployment automation.

Resource deletion cần theo dependency graph; không xóa shared network, KMS, registry hoặc logging account chỉ vì service cuối cùng trong một folder bị xóa nếu còn owner khác.

### 11.4. Cloud audit sau khi revoke

Định nghĩa cutoff timestamp và kiểm:

- Access key ID/principal không còn request thành công.
- IAM role không còn session/assumption hợp lệ theo semantics.
- KMS key không còn operation từ principal đã retire.
- Resource policy không còn allow entry cho service identity.
- Không có automation tạo lại role hoặc policy.

Audit log có thể trễ hoặc bị aggregate; cần kết hợp provider state và runtime evidence.

## 12. CI/CD, source control và build infrastructure

Repository bị xóa không thu hồi deploy token hoặc runner identity. Pipeline có thể tiếp tục chạy từ scheduled trigger, fork, reusable workflow hoặc một project khác.

### 12.1. Source control

- Archive/delete repository theo retention và legal hold.
- Revoke deploy keys, repository tokens, app installations và webhooks.
- Gỡ branch protection bypass/service accounts nếu không còn dùng.
- Kiểm fork, mirror, package registry và release artifacts.
- Kiểm secrets ở organization/project/environment scope.
- Chuyển owner hoặc lưu source archive theo policy.

### 12.2. CI/CD identities

- Disable pipeline triggers và scheduled workflows.
- Stop runner/agent registration và revoke runner tokens.
- Gỡ OIDC trust conditions và cloud role bindings riêng.
- Revoke deploy tokens, SSH keys và package publishing credentials.
- Xóa environment secrets/variables theo policy.
- Dừng deployment approvals và automation.
- Kiểm active jobs trước khi xóa runner/project.

### 12.3. Build artifacts và image registry

Image/artifact có thể chứa:

- Secret được copy vào image layer.
- Certificate/private key trong build context.
- Config file hoặc debug bundle.
- Metadata/labels chứa endpoint hoặc token.

Kiểm image layers, package artifacts, caches và release bundles. Xóa artifact theo retention, nhưng không giả định xóa tag sẽ xóa blob hoặc mọi mirror. Nếu artifact có credential thật, xử lý như sự cố lộ và revoke credential.

### 12.4. GitOps và infrastructure-as-code

Một GitOps controller hoặc Terraform pipeline có thể tái tạo tài nguyên đã xóa. Cần:

- Remove desired state hoặc archive module đúng cách.
- Dừng pipeline/scheduler.
- Xử lý state backend và lock.
- Giữ state/audit theo retention.
- Gỡ provider credentials và backend access riêng.
- Kiểm không còn operator/custom resource tạo lại workload.

Không xóa state file hoặc workspace trước khi xác định tài nguyên nào đã được quản lý và cần deprovision.

## 13. Network, DNS và external integrations

Service đã ngừng nhưng DNS, firewall allowlist, webhook và partner credential có thể còn tồn tại. Đây là các đường truy cập bị bỏ sót phổ biến.

### 13.1. Network cleanup

- Gỡ ingress/egress rules riêng.
- Thu hồi IP allowlist và security group references.
- Gỡ load balancer/backend endpoints.
- Xóa service discovery registration.
- Xóa private DNS records sau khi kiểm cache/TTL.
- Gỡ mTLS peer mapping và gateway route.
- Kiểm network policy/mesh authorization.

Không xóa shared subnet, NAT, firewall hoặc gateway nếu còn workload khác phụ thuộc.

### 13.2. DNS và domain ownership

Trước khi giải phóng hostname:

- Xác định record, CNAME, wildcard và certificate SAN liên quan.
- Kiểm client cache và TTL.
- Gỡ route/load balancer trước hoặc theo cutover plan.
- Xác nhận hostname không còn trỏ tới endpoint cũ.
- Kiểm nguy cơ domain takeover nếu record trỏ tới resource đã bị xóa.
- Giữ ownership/renewal metadata nếu domain vẫn thuộc tổ chức.

Một DNS record trỏ tới cloud resource đã xóa có thể tạo điều kiện cho bên khác claim resource và nhận traffic.

### 13.3. Partner, SaaS và webhook

- Revoke partner API key/client certificate.
- Disable webhook subscriptions và callback URLs.
- Xóa OAuth grants/app installations.
- Thông báo partner về thời điểm ngừng và credential không còn hợp lệ.
- Kiểm shared integration account và các consumer khác.
- Thu hồi IP allowlist, mTLS trust mapping và service account riêng.
- Lưu contract/audit theo retention.

External partner có thể cần thời gian cập nhật. Ghi rõ owner hai bên, deadline, confirmation và cách xử lý nếu partner vẫn gửi traffic.

## 14. Environment ephemeral và tự động hết hạn

Preview, feature branch và temporary test environments thường được tạo nhanh bằng template. Nếu không có TTL và cleanup controller, chúng có thể để lại database users, API tokens, cloud roles, certificates và resources sau khi branch đã đóng.

### 14.1. Metadata cần gắn khi tạo environment

- Environment ID và service ID.
- Owner/principal tạo.
- Environment class: preview, test, staging hoặc production.
- Created_at và expires_at.
- Resource/secret/certificate bindings.
- Cleanup policy và grace period.
- Data retention và snapshot policy.
- Shared dependencies và owner.
- Last activity và extension approval.

### 14.2. TTL controller

Một TTL controller có thể:

1. Phát hiện environment sắp hết hạn.
2. Thông báo owner và cho phép gia hạn có giới hạn.
3. Chặn tạo credential/resource mới sau cutoff.
4. Ngừng traffic và scheduled work.
5. Revoke identity/credential riêng.
6. Deprovision resource theo dependency.
7. Archive/delete dữ liệu theo policy.
8. Verify và ghi tombstone.

Không chỉ xóa namespace khi TTL hết. Credential bên ngoài cluster và cloud resources có thể không nằm trong namespace.

### 14.3. Grace period và extension

Preview environment có thể tự động hết hạn; staging có thể cần approval; production không nên bị xóa chỉ vì TTL mặc định. Extension phải có owner, lý do, thời hạn mới và audit. Không cho phép gia hạn vô hạn mà không review.

### 14.4. Branch deletion và preview cleanup

Khi branch hoặc pull request bị xóa/merge:

- Kiểm environment có thuộc branch đó không.
- Kiểm có consumer khác dùng resource preview không.
- Gỡ webhook, deploy key và ephemeral identity.
- Revoke database/API credentials riêng.
- Xóa namespace/stack sau khi drain.
- Dọn DNS/preview URL và certificates.
- Giữ build/test artifacts theo policy.

Một branch có thể được xóa nhưng preview environment vẫn đang được người khác kiểm tra; cần ownership và confirmation phù hợp.

## 15. State machine cho decommissioning

Một service teardown có nhiều bước, nhiều provider và có thể chạy hàng giờ/ngày. State machine giúp controller tiếp tục sau timeout, hiển thị trạng thái partial và không đánh dấu hoàn tất quá sớm.

### 15.1. Lifecycle gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> authorized
    authorized --> inventorying
    inventorying --> blocked
    inventorying --> approved
    approved --> frozen
    frozen --> draining
    draining --> workloads_stopped
    workloads_stopped --> credentials_revoking
    credentials_revoking --> access_verifying
    access_verifying --> resources_deprovisioning
    resources_deprovisioning --> data_archiving
    data_archiving --> final_verification
    final_verification --> completed
    final_verification --> partial
    partial --> reconciling
    reconciling --> final_verification
    blocked --> needs_review
    needs_review --> approved
    approved --> cancelled
    completed --> [*]
    cancelled --> [*]
~~~

Đây là mô hình tham khảo. Thực tế có thể cần trạng thái legal_hold, emergency_containment, retention_pending, external_confirmation_pending hoặc manual_cleanup_required.

### 15.2. Điều kiện chuyển trạng thái

| Transition | Điều kiện tối thiểu |
| --- | --- |
| requested → authorized | Caller và target scope được xác thực |
| authorized → inventorying | Request có owner, reason và operation ID |
| inventorying → approved | Dependency/shared resource/data obligations được đánh giá |
| approved → frozen | Approval và thời điểm teardown được ghi nhận |
| frozen → draining | New work/credential creation đã bị chặn |
| draining → workloads_stopped | Traffic, jobs và workload đã dừng theo scope |
| workloads_stopped → credentials_revoking | Consumer inventory và cleanup credentials sẵn sàng |
| credentials_revoking → access_verifying | Provider đã thực hiện revoke/disable |
| access_verifying → resources_deprovisioning | Không còn access cần thiết ngoài retention/exception |
| resources_deprovisioning → data_archiving | Dedicated resources đã xử lý, shared resources còn nguyên |
| data_archiving → final_verification | Data retention/archive/disposal đạt policy |
| final_verification → completed | Không còn identity/credential/resource ngoài scope và audit hoàn chỉnh |

### 15.3. Partial và blocked là trạng thái thật

Nếu database user đã revoke nhưng partner API key chưa được xác nhận, operation là partial. Nếu legal hold ngăn xóa database, operation có thể ở retention_pending nhưng service identity vẫn có thể bị thu hồi. Tách trạng thái từng workstream thay vì một boolean deleted.

Catalog cần hiển thị:

- Phase tổng thể và từng workstream.
- Resource/credential đã xử lý và còn pending.
- Owner/approver cho exception.
- Deadline và lý do blocked.
- Evidence/correlation ID.

## 16. Orchestration, idempotency và reconciliation

Decommissioning thường gọi nhiều provider API. Request có thể timeout sau khi provider đã revoke credential hoặc xóa resource. Retry mù có thể xóa nhầm resource đã được tạo lại hoặc revoke credential của owner mới.

### 16.1. Operation ID và immutable target

Mỗi operation cần:

- Decommission operation ID.
- Service/environment ID và generation/version.
- Snapshot của dependency graph tại thời điểm approval.
- Provider resource references và owner.
- Idempotency key cho từng action.
- Approval/policy version.
- Correlation ID và timestamps.

Target cần có generation hoặc immutable resource ID để tránh thao tác trên một service mới được tạo lại với cùng display name.

### 16.2. Timeout không có nghĩa provider chưa làm

Nếu revoke API timeout:

1. Đánh dấu action unknown/reconciling.
2. Query provider-side state bằng resource/operation ID.
3. Kiểm audit/event hoặc current credential status.
4. Xác định action đã thành công, thất bại hay chưa rõ.
5. Tiếp tục từ state thật; không tạo lại hoặc revoke nhầm.

Nếu provider không hỗ trợ idempotency, cần adapter có reconciliation và điều kiện pre-check rõ.

### 16.3. Pseudocode minh họa

~~~typescript
async function decommission(target, operationId) {
  const state = await loadOperation(operationId);
  if (state.phase === "completed") return state;

  await assertTargetGeneration(target.id, target.generation);
  const inventory = await loadApprovedInventory(operationId);

  for (const item of inventory.privateCredentials) {
    const actual = await inspectProviderCredential(item.providerRef);
    if (actual.state !== "revoked") {
      await revokeCredential({
        providerRef: item.providerRef,
        idempotencyKey: item.actionId
      });
    }
    await recordCredentialState(operationId, item.id, "revoked");
  }

  return await continueDecommission(operationId);
}
~~~

Đây là pseudocode. Adapter thực tế cần kiểm shared ownership, authorization và provider semantics trước mỗi action. Workflow state chỉ lưu reference/status, không lưu secret value.

### 16.4. Concurrency với deploy, transfer hoặc recreation

Trong lúc teardown, một deploy mới hoặc ownership transfer có thể bắt đầu. Cần:

- Freeze creation/deploy cho đúng service/environment generation.
- Distributed lock hoặc state compare-and-swap.
- Chặn operation nếu owner/resource generation đã đổi.
- Xử lý cancel trước irreversible actions.
- Không revoke resource thuộc generation mới.
- Audit action của automation và operator.

Nếu service được tạo lại cùng tên, ID/generation mới phải tách khỏi tombstone cũ.

### 16.5. Compensating actions

Không phải thao tác nào cũng rollback được. Có thể:

- Re-enable route trước khi xóa DNS.
- Khôi phục workload từ artifact nếu còn.
- Tạo credential mới nếu credential cũ đã revoke.
- Restore data từ backup nếu policy cho phép.
- Recreate resource và gắn identity mới.

Không nên phục hồi credential cũ đã revoke hoặc bị nghi compromise chỉ để rollback nhanh. Recovery thường là **tạo resource/credential mới**, không đảo ngược mọi thao tác.

## 17. Xác minh credential và access đã bị thu hồi

Decommissioning chỉ hoàn tất khi có bằng chứng từ nơi thực thi quyền, không chỉ từ catalog hoặc secret manager.

### 17.1. Verification matrix

| Tài sản | Bằng chứng cần có |
| --- | --- |
| Database login | Login disabled/dropped; kết nối bằng credential cũ bị từ chối |
| API key | Provider báo revoked/disabled; request cũ bị từ chối |
| OAuth client/grant | Client disabled, grant/session/token xử lý theo semantics |
| Cloud access key | Key inactive; provider audit không còn request thành công |
| Workload identity | Registration/trust binding bị gỡ; token mới không thể cấp |
| Certificate | Leaf revoked/retired; endpoint không còn trình cert; peer không chấp nhận khi policy yêu cầu |
| KMS permission | Grant/policy removed; principal không còn crypto operation |
| Dynamic lease | Lease revoked/expired và provider account/permission đã cleanup |
| CI/CD token | Runner/project/environment token disabled; scheduled job không còn chạy |
| DNS/network | Route/allowlist/firewall rule đã gỡ và endpoint không còn nhận traffic |

### 17.2. Test access denied phải an toàn

Không cần ghi credential cũ vào terminal, ticket hoặc log để kiểm tra. Có thể dùng:

- Provider status/credential ID.
- Test harness có secret reference được cấp qua secure path.
- Negative authentication test trong environment kiểm soát.
- Audit event cho biết principal/credential bị từ chối.
- IAM policy simulation hoặc authorization test.

Không gửi lại plaintext credential cho người vận hành. Test harness phải tránh echo command, request headers hoặc exception body.

### 17.3. Kiểm tra token/session đã phát hành

Một số token không thể revoke riêng lẻ hoặc resource server cache trạng thái. Cần ghi rõ:

- Token nào đã bị revoke.
- Token nào sẽ hết hạn tự nhiên và thời điểm dự kiến.
- Resource server có introspection/cache không.
- Refresh grant/session đã bị disable chưa.
- Connection/session hiện hữu có cần đóng không.
- Risk acceptance và owner cho phần còn hiệu lực.

Không tuyên bố mọi truy cập đã chấm dứt nếu semantics provider không cho phép xác minh điều đó.

### 17.4. Quan sát sau cutoff

Theo dõi trong cửa sổ phù hợp:

- Authentication attempts từ principal đã retire.
- Request từ old key ID hoặc certificate serial.
- KMS/HSM operations từ service identity cũ.
- Secret manager reads sau cutoff.
- DNS/HTTP traffic tới endpoint cũ.
- Scheduled jobs hoặc runner vẫn chạy.

Một lần kiểm tra không có traffic không chứng minh credential đã bị revoke. Cần provider state và negative test.

## 18. Tombstone, audit và dữ liệu cần giữ

Sau khi service bị xóa, cần một record tối thiểu để biết nó từng tồn tại, đã được xử lý ra sao và ai chịu trách nhiệm nếu có access cũ xuất hiện.

### 18.1. Tombstone metadata

Tombstone có thể giữ:

- Service/environment ID và generation.
- Display name đã retired.
- Owner cuối cùng và người yêu cầu.
- Decommission operation ID.
- Requested/approved/completed timestamps.
- Credential/resource references đã xử lý.
- Retention/archive status.
- Exception và risk acceptance.
- Verification evidence/correlation IDs.
- Ngày tombstone hết retention hoặc được review.

Không giữ secret value, private key, token hoặc raw provider response.

### 18.2. Audit evidence

Audit nên trả lời:

- Ai yêu cầu và ai phê duyệt?
- Scope nào đã được xác minh?
- Action nào đã thực hiện ở provider nào?
- Credential/identity nào đã bị revoke?
- Bằng chứng access denied hoặc no longer active là gì?
- Resource/data nào được giữ và lý do?
- Exception nào còn mở, owner và deadline?

Audit record cần integrity protection và quyền truy cập phù hợp. Không sửa history để làm cho operation trông như đã hoàn tất.

### 18.3. Retention và legal hold

Data owner phải xác định:

- Dữ liệu nghiệp vụ có cần lưu không.
- Audit/security logs cần giữ bao lâu.
- Backup/snapshot có thể xóa lúc nào.
- Legal hold có chặn purge không.
- Ai được truy cập archive.
- Encryption key nào cần giữ để giải mã dữ liệu.
- Khi hết retention, disposal được xác minh ra sao.

Service identity có thể bị revoke ngay cả khi data archive cần giữ nhiều năm. Tách quyền archive/read-only khỏi quyền runtime để service đã xóa không còn truy cập dữ liệu.

## 19. Xử lý exception, legal hold và partial teardown

Không phải service nào cũng có thể xóa toàn bộ trong một lần. Một số tài nguyên phải giữ lại, một số partner chưa xác nhận, một số credential đã revoke nhưng backup vẫn tồn tại theo retention.

### 19.1. Phân loại exception

| Exception | Cách xử lý |
| --- | --- |
| Shared database còn consumer | Giữ database, revoke principal riêng, gán owner còn lại |
| Legal hold | Giữ data/archive, revoke runtime identity không còn cần |
| Partner chưa xác nhận | Disable local access nếu phù hợp, giữ trạng thái external_confirmation_pending |
| Backup chưa hết retention | Giữ archive theo policy, hạn chế quyền và bảo vệ encryption key |
| Token chưa revoke được | Ghi expiry, resource server semantics, risk owner và mitigation |
| Consumer unknown | Điều tra owner/usage, đánh giá criticality và đặt deadline |
| Provider outage | Giữ action unknown/reconciling, retry và đối soát provider state |
| Resource không thể xóa | Disable access, quarantine, gán owner và remediation deadline |

### 19.2. Legal hold không giữ nguyên mọi credential

Legal hold thường áp dụng cho dữ liệu hoặc bằng chứng cụ thể. Nó không tự động yêu cầu giữ service đang chạy, workload identity hoặc credential production. Tách:

- Data preservation.
- Audit preservation.
- Runtime access.
- Administrative access.
- Encryption/decryption capability.

Có thể archive dữ liệu read-only, revoke workload credentials và chỉ giữ key/decryption permission cho data custodian được ủy quyền.

### 19.3. Không để exception thành trạng thái vĩnh viễn

Mỗi exception cần:

- Lý do và phạm vi cụ thể.
- Owner chịu trách nhiệm.
- Risk acceptance/approval.
- Ngày hết hạn hoặc review.
- Điều kiện đóng.
- Alert trước deadline.

Nếu deadline qua mà chưa xử lý, escalation theo policy. Không để credential còn active chỉ vì một ticket chưa được cập nhật.

### 19.4. Tách hoàn tất kỹ thuật và hoàn tất dữ liệu

Có thể kết thúc runtime identity, traffic và secret binding trước khi archive/retention hoàn tất. Catalog nên thể hiện các trạng thái riêng, ví dụ:

- Runtime decommissioned.
- Credentials revoked.
- Resources deprovisioned.
- Data retention pending.
- Final audit pending.

Không gộp tất cả thành deleted nếu còn nghĩa vụ chưa hoàn tất.

## 20. Incident response khi phát hiện credential còn hiệu lực sau khi xóa

Nếu phát hiện service đã decommission nhưng credential vẫn hoạt động, coi đây là một finding bảo mật cần đánh giá, không chỉ là lỗi cleanup nhỏ.

### 20.1. Các bước xử lý

1. Xác định credential/principal và provider thực thi quyền.
2. Xác định service/environment generation và owner cuối cùng.
3. Kiểm tra shared consumers trước khi revoke để tránh ảnh hưởng ngoài scope.
4. Đánh giá hoạt động kể từ thời điểm decommission.
5. Nếu không có dependency hợp lệ, disable/revoke credential theo incident policy.
6. Kiểm tra token/session/lease đã phát hành và các bản sao.
7. Thu hồi policy/binding/identity còn sót.
8. Kiểm provider audit và test access denied.
9. Cập nhật tombstone, incident record và inventory.
10. Sửa decommission automation và thêm regression test.

### 20.2. Khi credential bị nghi compromise

Nếu có dấu hiệu truy cập trái phép:

- Ưu tiên containment; không chờ routine decommission window.
- Revoke token/credential hoặc disable principal theo quyền.
- Thu hồi session/grant và đóng connection nếu provider hỗ trợ.
- Kiểm các resource đã truy cập, KMS operation và data export.
- Thay credential có thể bị lộ ở các consumer còn hoạt động.
- Giữ bằng chứng metadata và audit; không copy plaintext vào incident ticket.
- Thông báo owner/security/partner theo incident policy.

### 20.3. Đánh giá hoạt động sau cutoff

Định nghĩa một thời điểm cutoff rõ ràng và truy vấn:

- Authentication thành công sau cutoff.
- Token issuance hoặc refresh từ client đã retired.
- KMS/HSM operations từ principal cũ.
- Database sessions/connections mới.
- API calls bằng old key ID.
- Certificate serial được trình hoặc chấp nhận.
- CI job/deploy event ngoài dự kiến.

Provider log có thể trễ hoặc thiếu source attribution. Ghi rõ giới hạn bằng chứng và không kết luận không có truy cập chỉ từ một dashboard.

### 20.4. Hậu kiểm

Xác định nguyên nhân:

- Inventory thiếu consumer.
- Shared credential không được phân tách.
- Secret manager deletion bị nhầm với provider revoke.
- Workload identity trust binding còn tồn tại.
- GitOps/automation tái tạo resource.
- Token/session có TTL hoặc revocation semantics chưa rõ.
- Decommission state machine đánh dấu completed quá sớm.
- Owner transfer hoặc service recreation gây race condition.

Thêm kiểm tra tự động vào template, policy, controller và acceptance test.

## 21. Các sai lầm thường gặp khi xóa service/environment

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ xóa Deployment/namespace | Credential ngoài cluster vẫn hoạt động | Dùng dependency inventory toàn hệ thống |
| Xóa catalog entry trước | Mất owner/reference để cleanup | Giữ catalog tombstone tới khi hoàn tất |
| Xóa secret khỏi vault và nghĩ đã revoke | Provider-side credential còn hiệu lực | Revoke tại issuer/provider |
| Revoke shared credential | Service khác bị outage | Tách consumer và credential riêng |
| Xóa shared database/KMS/CA | Mất dữ liệu hoặc trust của service khác | Kiểm ownership và consumer graph |
| Không dừng GitOps/scheduler | Workload tự được tạo lại | Remove desired state và triggers |
| Bỏ sót cron/DR/batch | Credential còn được dùng định kỳ | Inventory theo lịch chạy và region |
| Không xử lý OAuth grants/tokens | Access token cũ vẫn hoạt động | Revoke grant/session và kiểm TTL/cache |
| Xóa ServiceAccount nhưng token còn hiệu lực | Identity có thể còn được chấp nhận | Kiểm token validation/revocation semantics |
| Chỉ xóa file certificate | Peer vẫn tin certificate cũ | Revoke leaf hoặc gỡ trust mapping phù hợp |
| Destroy KMS key khi còn archive | Mất khả năng giải mã dữ liệu cần giữ | Data retention/key dependency review |
| Xóa DNS trước khi kiểm resource ownership | Domain takeover hoặc traffic sai đích | Gỡ route, kiểm TTL và dangling DNS |
| Xóa repository nhưng giữ deploy key | Automation cũ còn quyền | Revoke deploy key/webhook/app install |
| Xóa cloud resource nhưng giữ IAM role | Principal vẫn có quyền | Gỡ trust, role, access key và policy |
| Tin một lần query không có traffic | Job thưa có thể chưa chạy | Dùng provider state, schedule và negative test |
| Retry delete mù sau timeout | Xóa nhầm resource mới | Idempotency và reconciliation |
| Revoke trước khi cleanup xong | Không còn quyền hoàn tất archive/drain | Sắp xếp dependency và giữ cleanup principal tối thiểu |
| Giữ credential để phục hồi | Credential cũ tiếp tục là đường truy cập | Recovery bằng credential mới |
| Xóa audit cùng service | Mất bằng chứng và trách nhiệm | Giữ tombstone/audit theo retention |
| Đánh dấu deleted khi còn exception | Catalog sai trạng thái thực | Dùng partial/blocked/retention_pending |

## 22. Tình huống A: xóa preview environment theo TTL

### 22.1. Bối cảnh

Một developer tạo preview environment cho pull request. Template đã tạo namespace, database schema, workload identity, certificate, DNS record và secret binding. Pull request được merge và preview hết TTL.

### 22.2. Dependency inventory

| Tài sản | Owner/scope | Hành động |
| --- | --- | --- |
| Namespace và workload | Preview environment | Drain và xóa sau khi stop controller |
| Database schema/user | Preview riêng | Revoke login, archive/drop schema theo policy |
| Workload identity | Preview principal | Gỡ registration/trust binding |
| TLS certificate | SAN preview hostname | Retire/revoke theo policy |
| Secret binding | Preview database/API | Revoke access và xóa binding |
| DNS record | Preview hostname | Gỡ sau khi route đã dừng và kiểm dangling record |
| CI preview job | Pull request | Disable trigger và revoke token |
| Test artifacts | Build/test retention | Giữ hoặc xóa theo policy |

### 22.3. Trình tự

1. Kiểm TTL, owner và pull request state.
2. Freeze preview provisioning.
3. Drain route và disable webhook/trigger.
4. Stop workload và autoscaler.
5. Revoke preview identity, database user và API credential.
6. Kiểm provider xác nhận access denied.
7. Deprovision schema/namespace/resource riêng.
8. Gỡ DNS và certificate mapping.
9. Archive/delete artifacts theo retention.
10. Ghi tombstone và cập nhật catalog.

### 22.4. Tiêu chí hoàn tất

Không còn preview workload hoặc trigger; identity không cấp token mới; database/API credential bị từ chối; DNS không còn trỏ tới resource đã xóa; shared database và platform issuer vẫn hoạt động cho service khác.

## 23. Tình huống B: xóa staging environment nhưng giữ production service

### 23.1. Bối cảnh

orders-api có development, staging và production. Staging không còn cần sau khi migration hoàn tất. Các môi trường dùng cùng service catalog entry nhưng có identity, database, API keys và certificate riêng.

### 23.2. Nguyên tắc scope

Operation target phải gắn environment ID/generation staging. Policy phải từ chối mọi action tới production resources. Không dùng một alias secret chung cho cả ba môi trường nếu có thể tách.

### 23.3. Hành động

- Dừng staging deployment, jobs và ingress.
- Revoke staging workload identity và token grants.
- Revoke staging database user và API key.
- Revoke/retire staging certificate.
- Gỡ staging IAM role, KMS grants và secret bindings.
- Xóa staging-only resources.
- Giữ production service, identity, certificate, secret và traffic.
- Cập nhật catalog environment state và audit.

### 23.4. Test guardrail

Tạo test với cùng service ID nhưng environment khác nhau. Request xóa staging phải không thay đổi production credential/resource. So sánh resource IDs trước/sau và audit actions để chứng minh scope.

## 24. Tình huống C: xóa production service có shared database

### 24.1. Bối cảnh

orders-api production sắp ngừng. Database cluster còn phục vụ billing-api và reporting. Ba service đang dùng chung một database login do kiến trúc cũ.

### 24.2. Rủi ro

Nếu drop shared login, billing-api và reporting mất kết nối. Nếu chỉ xóa orders-api deployment, credential vẫn được các bản sao cũ hoặc automation sử dụng. Nếu xóa database cluster, mất dữ liệu của hai service còn lại.

### 24.3. Kế hoạch

1. Xác định mọi consumer và owner của shared login.
2. Tạo login riêng cho billing-api và reporting, cấp quyền tối thiểu.
3. Chuyển hai service còn hoạt động và xác minh connection mới.
4. Tạo login riêng cho orders-api nếu cần cleanup có kiểm soát; sau đó stop workload.
5. Drain connections và revoke login/grants riêng của orders-api.
6. Kiểm database audit và test old orders credential bị từ chối.
7. Giữ cluster/schema/data thuộc billing/reporting.
8. Chuyển ownership database resources còn lại và cập nhật catalog.

### 24.4. Tiêu chí hoàn tất

orders-api không còn identity hoặc database access; billing-api/reporting vẫn kết nối qua principal riêng; shared cluster còn owner; không có credential dùng chung bị revoke nhầm.

## 25. Tình huống D: xóa service có certificate và partner mTLS

### 25.1. Bối cảnh

partner-connector production không còn được sử dụng. Service có client certificate, private key trong keystore, partner trust mapping và API account. Partner vẫn giữ certificate public key và có thể còn gửi traffic.

### 25.2. Phối hợp

- Xác định certificate serial, issuer, SAN, expiry và key reference.
- Kiểm partner còn consumer hoặc allowlist nào không.
- Thông báo thời điểm decommission và xác nhận partner.
- Dừng traffic/client jobs và webhook.
- Revoke client certificate hoặc gỡ mapping theo policy.
- Disable partner API account/token.
- Xóa local private key copies và runtime keystore theo policy.
- Gỡ DNS/route/IP allowlist và service-specific trust policy.
- Kiểm handshake/API requests bị từ chối.
- Giữ audit/contract records theo retention.

### 25.3. Nếu partner chưa phản hồi

Đánh dấu external confirmation pending, gán owner và deadline. Có thể chặn local outbound traffic và revoke credential phía tổ chức nếu không còn cần; partner-side allowlist/record cần được theo dõi cho tới khi xác nhận. Không xóa trust root hoặc CA dùng chung.

## 26. Workshop: thiết kế decommissioning có bằng chứng

### 26.1. Bối cảnh

IDP quản lý ba đối tượng:

**A. preview environment:** được tạo từ pull request, có TTL, database schema, secret binding và certificate.

**B. staging environment:** thuộc một service còn production, có identity và database riêng.

**C. production service:** sắp retire nhưng đang dùng shared database, partner API và signing key có thể được service khác sử dụng.

Hiện tại thao tác delete chỉ xóa workload và catalog entry. Security audit phát hiện một số API key và cloud role vẫn active sau khi service bị xóa.

### 26.2. Nhiệm vụ A — dependency graph

Với mỗi đối tượng, liệt kê:

- Service/environment ID và generation.
- Workload, job, CI/CD, DR và external consumers.
- Identity, secret, certificate, key, lease và IAM grants.
- Resource riêng và resource dùng chung.
- Data owner, retention, archive và legal hold.
- Owner, approver và provider revocation method.

### 26.3. Nhiệm vụ B — teardown plan

Xác định thứ tự:

1. Freeze và thông báo.
2. Drain traffic/queue/session.
3. Stop workloads/schedulers/GitOps.
4. Revoke identity và credential riêng.
5. Verify access denied.
6. Deprovision resources riêng.
7. Archive/dispose data.
8. Verify, tombstone và close catalog.

Nêu các bước phải đổi thứ tự nếu có compromise hoặc legal hold.

### 26.4. Nhiệm vụ C — approval và exception

Thiết kế approval cho:

- Preview tự hết TTL.
- Staging environment.
- Production service.
- Shared database/KMS key.
- Partner mTLS integration.
- Data legal hold.

Mỗi exception cần owner, deadline, risk acceptance và điều kiện đóng.

### 26.5. Nhiệm vụ D — verification tests

Tạo test tối thiểu:

1. Requester không có quyền không thể xóa service.
2. Xóa staging không tác động production.
3. Shared database principal còn hoạt động cho consumer khác.
4. API key cũ bị provider từ chối.
5. Workload identity không cấp token mới sau decommission.
6. Certificate cũ không còn được chấp nhận theo policy.
7. KMS grant riêng bị gỡ nhưng shared key còn dùng được.
8. GitOps/scheduler không tái tạo workload.
9. DNS không còn trỏ tới resource đã xóa.
10. Legal hold giữ dữ liệu nhưng không giữ runtime identity.
11. Retry sau timeout không xóa resource generation mới.
12. Tombstone/audit không chứa secret value.

### 26.6. Mẫu decision record

~~~yaml
# Mẫu workshop, không phải cấu hình production.
decommission:
  operation_id: decomm-orders-staging-2026-11
  target:
    service_id: orders-api
    environment_id: staging
    generation: 7
  requester: orders-team
  approver: platform-operations
  mode: routine
  dependencies:
    shared_resources:
      - shared-observability
    dedicated_resources:
      - orders-staging-db-user
      - orders-staging-workload-identity
      - orders-staging-api-binding
  teardown:
    freeze: approved
    traffic_drain: required
    workloads_stop: required
    credentials_revoke: required
    provider_access_verification: required
    data_retention_review: complete
  evidence:
    tombstone_required: true
    audit_reference: change-4812
status: planned
~~~

### 26.7. Câu hỏi tự kiểm tra

1. Vì sao xóa Deployment không đồng nghĩa thu hồi credential?
2. Service deletion khác environment teardown ở đâu?
3. Làm thế nào phát hiện consumer bị bỏ quên?
4. Vì sao không được revoke shared database login khi chỉ xóa một service?
5. Xóa secret khỏi vault có đủ để revoke API key không?
6. Access token đã phát hành có thể còn hiệu lực sau khi xóa OAuth client không?
7. Vì sao cần dừng GitOps và scheduler trước khi xóa workload?
8. Certificate bị xóa khỏi file có còn được peer tin không?
9. Khi nào cần giữ KMS key sau khi service bị xóa?
10. DNS dangling record có thể gây ra rủi ro gì?
11. Timeout khi gọi revoke API cần được xử lý ra sao?
12. Legal hold ảnh hưởng data retention và runtime identity thế nào?
13. Tombstone cần giữ metadata gì và tuyệt đối không giữ gì?
14. Làm sao xác minh credential cũ không còn được chấp nhận?
15. Điều gì thay đổi trong emergency decommissioning khi credential bị compromise?

## 27. Checklist nghiệm thu decommissioning

### 27.1. Scope, ownership và approval

- [ ] Service/environment ID và generation được xác định chính xác.
- [ ] Requester và owner được xác thực.
- [ ] Approval theo criticality đã hoàn tất.
- [ ] Shared resource/consumer được nhận diện.
- [ ] Data retention, archive, backup và legal hold đã được review.
- [ ] Change/incident reference và operation ID được ghi.
- [ ] Không có deploy/transfer/recreation race chưa xử lý.

### 27.2. Discovery và dependency

- [ ] Có inventory identity, secret, certificate, key, lease và IAM grants.
- [ ] Có consumer graph gồm workload, batch, CI/CD, DR và external partners.
- [ ] Shared/private resource được phân loại.
- [ ] Secret manager, cloud IAM, KMS/HSM, database, Kubernetes và provider records đã được đối chiếu.
- [ ] Consumer unknown có owner và deadline.
- [ ] Backup/snapshot/artifact và archive dependencies được xác định.

### 27.3. Drain và revoke

- [ ] New work và credential issuance đã bị freeze.
- [ ] Traffic, queue, session và connection đã drain theo policy.
- [ ] Workload, autoscaler, scheduler và GitOps source đã dừng.
- [ ] Workload identity/service account/trust binding riêng đã thu hồi.
- [ ] Static secret, API key, OAuth grant/session và dynamic lease đã xử lý tại provider.
- [ ] Certificate/key permission/KMS grants đã xử lý đúng scope.
- [ ] Database users/grants và CI/CD identities đã thu hồi.
- [ ] DNS, firewall, gateway, webhook và partner access đã xử lý.
- [ ] Shared resources còn lại không bị ảnh hưởng.

### 27.4. Data, audit và verification

- [ ] Dedicated resources đã deprovision sau khi dependency được gỡ.
- [ ] Data archive/disposal tuân retention và legal hold.
- [ ] Backup/snapshot có owner, access policy và expiry.
- [ ] Provider-side state xác nhận credential disabled/revoked.
- [ ] Negative test hoặc audit chứng minh old access bị từ chối.
- [ ] Không có workload/job/automation tái tạo resource.
- [ ] Không có traffic/access bất thường sau cutoff.
- [ ] Tombstone và audit đầy đủ nhưng không chứa plaintext secret.

### 27.5. Automation và trạng thái cuối

- [ ] State machine thể hiện từng workstream và partial/blocked state.
- [ ] Idempotency, lock/fencing và reconciliation được áp dụng.
- [ ] Retry không revoke nhầm resource generation mới.
- [ ] Exception có owner, deadline và risk acceptance.
- [ ] Catalog đóng hoặc retire đúng lúc; tombstone vẫn tra cứu được.
- [ ] Decommission chỉ completed khi mọi điều kiện bắt buộc đạt.
- [ ] Có runbook và regression tests cho failure modes đã phát hiện.

## 28. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, xóa một service hoặc environment là kết thúc **toàn bộ quyền truy cập và dependency của nó**, không chỉ xóa workload hoặc catalog entry. IDP cần inventory từ service catalog, secret manager, cloud IAM/KMS, Kubernetes, CI/CD, database, network và partner records; sau đó drain traffic, dừng automation, revoke identity/credential tại provider, deprovision tài nguyên riêng, giữ dữ liệu theo retention và xác minh access đã bị từ chối.

Một quy trình tốt phân biệt tài nguyên riêng với tài nguyên dùng chung, runtime identity với archive access, routine decommissioning với emergency containment. State machine, idempotency, reconciliation, tombstone và verification evidence giúp controller xử lý timeout, partial cleanup, legal hold và service recreation mà không xóa nhầm tài nguyên mới hoặc giữ lại credential cũ.

**Service chỉ thực sự được decommission khi danh tính và credential riêng đã kết thúc, các dependency còn lại có owner, dữ liệu được xử lý đúng policy và audit chứng minh trạng thái cuối.**
