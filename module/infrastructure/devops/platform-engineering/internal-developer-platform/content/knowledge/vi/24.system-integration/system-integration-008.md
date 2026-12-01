# Giới hạn quyền, bí mật và kết nối mạng của mỗi tích hợp

Internal Developer Platform (IDP) kết nối Git provider, CI/CD, cloud control plane, Kubernetes, identity provider, artifact registry, observability và hệ thống ticket. Mỗi kết nối có thể đọc metadata, tạo tài nguyên, cập nhật trạng thái, phát hành token hoặc kích hoạt workflow. Nếu tất cả tích hợp dùng chung một credential, một network path và một service account có quyền rộng, lỗi ở một adapter có thể trở thành đường truy cập toàn nền tảng.

Bài thuộc chương **Tích hợp hệ thống**, mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun này thiết kế Internal Developer Platform như một sản phẩm nội bộ để developer tự tạo service, cấp tài nguyên và triển khai qua lộ trình chuẩn. Vì vậy, tích hợp phải có ranh giới quyền, bí mật và mạng rõ ràng; platform team cần vận hành được vòng đời cấp quyền, giám sát, thu hồi và điều tra.

**Nguyên tắc thiết kế:** mỗi integration có identity riêng, quyền tối thiểu theo hành động và resource scope, credential ngắn hạn khi có thể, secret được quản lý tập trung, kết nối mạng chỉ tới đích cần thiết, mọi quyết định đều có audit và có đường thu hồi khẩn cấp. Một integration không được tự chọn tenant, credential, endpoint hoặc quyền của integration khác bằng dữ liệu trong payload.

## 1. Vì sao mỗi integration cần một security boundary riêng?

Giả sử adapter Git chỉ cần đọc repository metadata nhưng đang dùng token có quyền quản trị toàn bộ organization. Nếu token bị lộ qua log hoặc adapter bị khai thác, attacker có thể sửa branch protection, thêm deploy key, đọc private repository và thay đổi webhook. Tương tự, một CI callback handler chỉ cần xác minh trạng thái build nhưng lại chạy trong pod có quyền tạo cloud resources.

Mỗi integration là một trust boundary vì nó có:
- Một hệ thống nguồn và một danh tính được xác minh.
- Một tập hành động được phép.
- Một tenant/account/project/resource scope.
- Một bộ credential hoặc trust material.
- Một network path và egress destination.
- Một owner, lifecycle và quy trình thu hồi.
- Một tập dữ liệu được phép đọc, ghi hoặc phát ra.

| Nếu dùng chung | Hậu quả | Ranh giới nên có |
| --- | --- | --- |
| Một token cho mọi Git organization | Lộ một token ảnh hưởng nhiều tenant | Credential riêng theo installation/account |
| Một cloud role cho mọi workflow | Adapter đọc/ghi quá rộng | Role theo workload, environment và action |
| Một Kubernetes service account toàn cluster | Lateral movement giữa namespace | Service account và RBAC theo namespace/resource |
| Egress mở toàn Internet | SSRF và exfiltration | Egress policy, proxy và allowlist |
| Secret trong env/config chung | Khó biết consumer nào đã truy cập | Secret path, identity và audit riêng |
| Một webhook endpoint xử lý mọi provider | Khó xác định trust contract | Integration binding và verifier theo provider |

Không phải lúc nào cũng cần một process, cluster hoặc network riêng cho từng integration. Điều cần tách là identity, authorization, secret access, network policy và audit context; isolation vật lý được quyết định theo mức độ rủi ro và yêu cầu compliance.

## 2. Lập integration security contract trước khi cấp quyền

Mỗi integration nên có một contract được lưu và review như cấu hình sản phẩm:

| Trường | Nội dung |
| --- | --- |
| Integration ID | Định danh bất biến của integration |
| Provider/account | Git org, cloud account, cluster, IdP tenant |
| Owner | Team chịu trách nhiệm vận hành và review |
| Purpose | Use case và lý do cần kết nối |
| Inbound actions | Event types, callback endpoints, request origins |
| Outbound actions | API methods/resources cần gọi |
| Resource scope | Repository, project, namespace, account, region |
| Identity | Workload identity, service principal hoặc credential |
| Secret references | Vault path/key ID, không chứa secret value |
| Network policy | Egress host/port, ingress source, private endpoint |
| Data classification | Loại dữ liệu được đọc/ghi và retention |
| Expiry/review | Ngày hết hạn, owner review, renewal process |
| Incident contact | Người/team có thể revoke và xử lý |

Contract trả lời ba câu hỏi: integration cần làm gì, làm trên tài nguyên nào và gọi qua đường mạng nào. Nếu use case hoặc scope thay đổi, contract phải được review trước khi mở quyền mới. Không cấp quyền chỉ vì SDK yêu cầu một scope rộng hơn mà chưa chứng minh cần thiết.

## 3. Phân biệt authentication, authorization và network reachability

Ba lớp này độc lập:

- **Authentication:** xác định workload, user hoặc provider là ai.
- **Authorization:** identity đó được phép thực hiện action nào trên resource nào.
- **Network reachability:** workload có thể mở kết nối tới endpoint hay không.

Một pod có thể kết nối được cloud API nhưng token không có quyền tạo database. Một service principal có role phù hợp nhưng network policy chặn endpoint. Một webhook có chữ ký hợp lệ vẫn không được phép yêu cầu thay đổi owner.

| Trường hợp | Authentication | Authorization | Network |
| --- | --- | --- | --- |
| Token hợp lệ, role thiếu | PASS | DENY | Có thể PASS |
| Role đúng, token hết hạn | FAIL | Chưa xét | Có thể PASS |
| Identity và role đúng, egress bị chặn | PASS | PASS | DENY |
| Webhook ký đúng nhưng tenant binding sai | Provider được xác thực | Scope DENY | PASS |

Không gộp các lỗi này thành một lỗi “integration unavailable”. Log/metric phải phân biệt authentication failure, policy denial và network failure để xử lý đúng.

## 4. Least privilege: cấp quyền theo action, resource và thời gian

Least privilege không chỉ là chọn role có tên ít quyền. Cần giới hạn đồng thời:
1. **Action:** get/list, create, update, delete, approve, rotate, execute.
2. **Resource:** một repository, project, namespace, account hoặc resource group.
3. **Condition:** environment, tag, owner, branch, network, approval hoặc time window.
4. **Duration:** token/role session có thời hạn phù hợp.
5. **Context:** workload identity, tenant binding và operation ID.

Ví dụ:
- Git catalog sync chỉ cần đọc repository, branch và team metadata.
- CI status adapter chỉ cần đọc pipeline run/artifact metadata.
- Provisioner cần tạo một loại resource trong một account/region và gắn owner tags.
- Deployment controller cần cập nhật workload trong namespace được quản lý.
- Identity sync chỉ cần đọc group membership, không cần reset password hoặc quản lý MFA.

Tách read-only sync khỏi mutation workflow. Nếu một adapter vừa đọc inventory vừa có quyền xóa resource, lỗi parser hoặc logic sync có thể gây destructive action. Các quyền ghi/xóa nên nằm ở workload riêng, có policy decision và audit rõ.

## 5. Thiết kế role theo integration capability

Tránh một role kiểu PlatformAdmin cho mọi integration. Thiết kế capability nhỏ, có thể kết hợp theo use case:

| Capability | Ví dụ quyền | Không bao gồm |
| --- | --- | --- |
| GitCatalogReader | Đọc repo metadata, topics, teams | Push code, sửa branch protection |
| GitWebhookManager | Tạo/đọc/rotate webhook cho repo scope | Quản trị organization |
| CIStatusReader | Đọc workflow/run/artifact metadata | Rerun hoặc cancel pipeline |
| ArtifactReader | Đọc manifest, digest, provenance | Publish/delete artifact |
| CloudProvisioner | Tạo resource class được duyệt trong account/region | IAM admin, billing admin |
| ClusterDeployer | Apply resource trong namespace cho phép | Cluster-admin, đọc secret mọi namespace |
| IdentityGroupReader | Đọc group và membership cần thiết | Reset credential, sửa MFA |
| AuditReader | Đọc audit event theo scope | Xóa hoặc sửa audit |

Role mapping phải phản ánh quyền thật của provider. Nếu provider không hỗ trợ scope nhỏ, dùng broker/adapter trung gian để kiểm tra scope và giới hạn API operations trước khi credential rộng được sử dụng. Ghi nhận đây là residual risk và có biện pháp bù trừ.

## 6. Tách quyền theo environment và tenant

Development, staging và production có blast radius khác nhau. Không tái sử dụng credential production trong dev hoặc staging.

| Dimension | Cách tách |
| --- | --- |
| Environment | Principal/role, secret path, endpoint và policy riêng |
| Tenant | Integration binding và authorization scope theo tenant |
| Provider account | Role/account mapping cụ thể |
| Region/cluster | Resource scope và egress destination riêng |
| Operation | Read, provision, deploy, delete, rotate tách capability |
| Data sensitivity | Access policy, retention và audit riêng |

Tenant ID từ request hoặc webhook chỉ là dữ liệu đầu vào. Server phải resolve tenant từ authenticated principal và integration registry, sau đó kiểm resource binding. Không nối tenant do payload tự khai vào tên secret path hoặc cloud role ARN.

Với shared integration phục vụ nhiều tenant, adapter giữ một provider installation identity nhưng mỗi request vẫn phải được kiểm tra theo tenant-resource mapping. Không để tenant A đoán repository/resource ID của tenant B rồi truy cập qua cùng integration.

## 7. Workload identity: ưu tiên danh tính của workload

Workload identity giúp service chứng minh danh tính với cloud, vault hoặc provider mà không cần nhúng static client secret vào image.

Các cơ chế thường gặp:
- Kubernetes ServiceAccount token có audience và thời hạn ngắn.
- Cloud workload identity federation dựa trên OIDC issuer/subject.
- Cloud instance/task identity gắn với runtime.
- SPIFFE/SPIRE workload identity và X.509 SVID.
- OAuth 2.0 client credentials khi provider yêu cầu confidential client.
- Managed identity/service principal với credential rotation do platform quản lý.

Identity nên gắn với workload cụ thể, namespace, service account, deployment và environment. Không dùng một identity chung cho mọi pod chỉ vì dễ cấu hình.

## 8. Federation và token exchange

Với workload federation, IDP workload lấy token từ identity provider nội bộ, sau đó exchange lấy token cloud/provider với audience và scope giới hạn.

~~~mermaid
sequenceDiagram
    participant W as IDP workload
    participant O as Internal OIDC issuer
    participant STS as Cloud STS / token exchange
    participant API as Provider API

    W->>O: Request short-lived workload token
    O-->>W: Signed token (subject, audience, expiry)
    W->>STS: Exchange token for scoped role session
    STS-->>W: Short-lived provider token
    W->>API: Authorized API call
    API-->>W: Response
~~~

Các claim cần kiểm:
- iss: issuer đã tin cậy.
- sub: subject đúng workload/service account.
- aud: đúng token exchange/provider audience.
- exp, nbf, iat: thời hạn và clock skew.
- azp/client identity nếu protocol sử dụng.
- Namespace, cluster, environment hoặc workload attributes theo trust policy.

Không chấp nhận token chỉ vì chữ ký hợp lệ. Trust policy phải ràng buộc issuer, subject và audience cụ thể. Token có audience cho vault không nên dùng trực tiếp cho cloud API.

## 9. Token audience, TTL và scope

Token ngắn hạn giảm thời gian sử dụng được nếu bị lộ, nhưng TTL quá ngắn có thể gây lỗi khi provider chậm hoặc workflow kéo dài. Chọn TTL theo operation và provider contract.

- Token dành cho API cụ thể có audience của API đó.
- Scope chỉ chứa action cần thiết.
- Access token ngắn hạn; refresh token nếu có phải được bảo vệ chặt và rotate/revoke.
- Không dùng ID token như access token trừ khi protocol định nghĩa.
- Không truyền token qua query string hoặc URL.
- Không lưu token trong database operation record hay event payload.
- Không log Authorization header.
- Không cache token lâu hơn expiry hoặc qua ranh giới tenant/environment.

Nếu workflow kéo dài, worker lấy token mới khi cần thay vì lưu một access token dài hạn trong job queue. Operation record chỉ giữ identity reference và credential reference, không giữ secret value.

## 10. Secret manager: nơi lưu trữ bí mật có kiểm soát

Static credential vẫn tồn tại ở những provider chưa hỗ trợ federation. Lưu secret trong secret manager/KMS-backed vault, không để trong:
- Source code, repository, Docker image hoặc build artifact.
- File YAML/JSON trong repo, ConfigMap hoặc Helm values plaintext.
- CI logs, shell history, crash dump hoặc tracing baggage.
- Ticket, chat, screenshot hoặc sample payload.
- Environment dump hoặc debug endpoint.

Mỗi secret cần metadata:
- Secret ID/path và integration owner.
- Provider/account/environment scope.
- Credential type, key ID/version và createdAt.
- Expiry/rotation deadline.
- Consumers/identity được phép đọc.
- Last accessed/last rotated/revokedAt.
- Incident reference nếu bị revoke khẩn cấp.

Secret path không phải authorization boundary duy nhất; vault policy phải xác thực workload identity và kiểm quyền đọc. Không để mọi integration pod đọc toàn bộ secret tree.

## 11. Dynamic credentials và credential broker

Nếu provider hỗ trợ, cấp credential động theo request:
- Workload xác thực bằng identity ngắn hạn.
- Credential broker kiểm integration binding, tenant, action và resource scope.
- Broker xin token/role session từ provider STS.
- Trả credential ngắn hạn hoặc thực hiện API call thay workload.
- Audit request, policy decision, token metadata và operation ID.
- Credential hết hạn tự nhiên hoặc revoke khi cần.

Broker có thể giữ credential gốc có quyền cao hơn để tạo session scope hẹp. Vì vậy broker là security-critical service: cần isolation, hardening, rate limit, audit, high availability và policy review. Không biến broker thành endpoint ký request tùy ý mà không kiểm resource/action.

## 12. Secret rotation và expiry

Rotation cần được vận hành như một workflow có trạng thái, không chỉ đổi một giá trị trong vault.

~~~text
ACTIVE_OLD
   |
   v
CREATE_NEW -> DISTRIBUTE_NEW -> VERIFY_NEW_USAGE
   |                         |
   |                         v
   +--------------------> REVOKE_OLD
                             |
                             v
                         CONFIRMED
~~~

Quy trình:
1. Tạo credential mới trong provider.
2. Ghi version mới vào secret manager.
3. Cho consumer đọc version mới hoặc hỗ trợ overlap hai version.
4. Kiểm tra API call thành công bằng credential mới.
5. Theo dõi traffic và xác nhận không còn consumer dùng credential cũ.
6. Revoke credential cũ tại provider.
7. Xác minh credential cũ không còn dùng được.
8. Cập nhật rotation timestamp và audit.

Đặt alert trước expiry đủ lâu. Nếu provider không hỗ trợ overlap, lập kế hoạch cutover có rollback. Rollback không được khôi phục một credential đã xác định bị compromise.

## 13. Revocation và xử lý secret bị lộ

Khi credential bị lộ:
1. Xác định secret version, integration, tenant, provider account và consumers.
2. Revoke/disable credential ở provider hoặc identity issuer.
3. Disable workload hoặc policy binding nếu cần ngăn token mới.
4. Xóa secret khỏi cache/runtime theo khả năng; restart workload nếu credential còn trong memory.
5. Kiểm tra audit logs, unusual API calls, resource changes và data access.
6. Rotate credential liên quan và kiểm xem credential đó có được tái sử dụng ở nơi khác.
7. Reconcile provider state để tìm resource/permission đã bị tạo trái phép.
8. Khôi phục integration với quyền tối thiểu và xác minh hoạt động.
9. Lưu incident timeline, scope và lessons learned.

Không chỉ xóa secret khỏi vault rồi coi incident đã kết thúc. Credential có thể vẫn active ở provider, tồn tại trong pod memory, log hoặc cache. Revoke tại authority và xác minh hiệu lực.

## 14. Secret access phải có policy và audit

Vault policy nên ràng buộc:
- Workload identity/subject cụ thể.
- Secret path cụ thể.
- Read/list/renew permissions cần thiết.
- Environment và tenant scope.
- TTL/lease và max renewal.
- Network identity hoặc namespace nếu nền tảng hỗ trợ.

Tránh cấp list permission trên toàn vault nếu workload chỉ cần đọc một secret path. Không cho app ghi secret vào path của integration khác. Audit event cần ghi principal, secret reference/version, action, decision, timestamp và request/correlation ID; không ghi secret value.

## 15. Network segmentation: tách ingress, egress và control plane

Một kiến trúc IDP thường có các nhóm workload:
- Webhook ingress: nhận và xác minh notification, ghi inbox.
- Sync worker: đọc Git/CI/identity APIs.
- Provisioner: gọi cloud APIs tạo tài nguyên.
- Deployer: truy cập Kubernetes API hoặc deployment controller.
- Credential broker: cấp token/role session.
- Portal/API: phục vụ developer request.
- Reconciliation worker: đọc inventory và so sánh projection.

Không cần tất cả workload truy cập tất cả endpoint. Chia network zone hoặc policy theo chức năng; ingress không cần kết nối tới database production hoặc cloud management API nếu nó chỉ ghi inbox. Provisioner không cần truy cập webhook ingress. Portal không nên trực tiếp giữ cloud admin credential.

~~~mermaid
flowchart LR
    EXT["External providers"] --> EDGE["Ingress gateway"]
    EDGE --> WH["Webhook verifier"]
    WH --> INBOX[("Inbox store")]
    SYNC["Sync workers"] -->|approved egress| PROXY["Egress gateway"]
    PROV["Provisioner"] -->|scoped egress| PROXY
    DEP["Deployer"] -->|private API path| KAPI["Kubernetes API"]
    PROXY --> EXT
    INBOX --> WORK["Async workers"]
    WORK --> DB[("IDP data stores")]
    BROKER["Credential broker"] --> VAULT["Secret manager / STS"]
    SYNC --> BROKER
    PROV --> BROKER
~~~

Network diagram phải thể hiện trust boundary, credential path, data path và admin path. Không coi subnet riêng là đủ nếu security group/network policy vẫn mở rộng.

## 16. Egress allowlist và destination control

Outbound connection là rủi ro lớn vì integration thường truy cập API ngoài tổ chức. Egress policy cần kiểm:
- FQDN/hostname hoặc private endpoint được phép.
- Port và protocol (thường HTTPS).
- DNS resolver và cách xử lý DNS change.
- Redirect policy và destination sau redirect.
- Proxy identity và TLS verification.
- Response size, timeout và connection limits.
- Provider API hostnames phụ thuộc region/account.
- Certificate pinning chỉ khi có lifecycle/rotation rõ và provider support.

Allowlist chỉ theo IP có thể khó vận hành với CDN và IP động; allowlist chỉ theo hostname cũng chưa đủ nếu attacker điều khiển DNS/redirect hoặc proxy không kiểm destination thực. Dùng egress gateway/proxy có DNS resolution, destination validation và logging phù hợp.

Không cho integration tự đặt arbitrary base URL trong request. Endpoint phải đến từ integration registry/config đã được admin review.

## 17. Chống SSRF và DNS rebinding

Nếu payload hoặc developer input chứa URL, worker có thể bị dụ gọi:
- Loopback/localhost.
- Link-local hoặc cloud metadata service.
- Private network/internal admin endpoint.
- Kubernetes API hoặc service discovery endpoint.
- Host được DNS resolve sang IP nội bộ.
- Public host redirect tới private IP.

Biện pháp:
1. Ưu tiên provider ID/immutable resource ID thay vì URL do payload gửi.
2. Resolve endpoint từ trusted integration registry.
3. Parse URL bằng thư viện chuẩn; chỉ cho scheme/host/port đã duyệt.
4. Resolve DNS và kiểm mọi A/AAAA result theo policy.
5. Chặn loopback, link-local, multicast, metadata và private ranges trừ khi endpoint private được cấu hình rõ.
6. Kiểm lại destination sau redirect; mặc định tắt redirect hoặc giới hạn same-origin.
7. Không forward Authorization header qua origin khác.
8. Dùng network egress policy làm defense-in-depth.
9. Giới hạn response size, timeout và content type.

DNS rebinding nghĩa hostname hợp lệ có thể resolve sang IP khác theo thời gian. Proxy nên resolve và kết nối theo cùng decision, tránh validate DNS một lần rồi HTTP client tự resolve lại ở bước sau.

## 18. Ingress controls cho webhook và callback

Ingress cần một đường riêng, có giới hạn:
- Public edge chỉ expose endpoint cần thiết.
- TLS termination và certificate lifecycle rõ.
- Request body size, header size, timeout và connection cap.
- Provider signature/mTLS/OAuth validation theo contract.
- Rate limit theo integration/source.
- WAF/API gateway rules phù hợp với webhook payload.
- Không cho ingress truy cập trực tiếp cloud admin API.
- Ghi inbox bền vững trước ACK.
- Tách callback endpoint theo integration hoặc dùng binding ID khó đoán nhưng vẫn xác thực cryptographic.

Không xem IP allowlist là authentication. Provider có thể thay đổi IP hoặc dùng shared infrastructure. IP allowlist là lớp bổ sung, còn identity/signature và tenant binding vẫn phải được kiểm.

## 19. TLS, mTLS và certificate lifecycle

TLS bảo vệ confidentiality/integrity trên đường truyền và xác minh server certificate. mTLS bổ sung client certificate để xác minh peer client. Với integration:
- Bật TLS version/cipher theo security baseline của tổ chức.
- Verify hostname và certificate chain.
- Không tắt certificate validation để xử lý lỗi kết nối.
- Dùng private CA/trust bundle có rotation plan nếu provider yêu cầu.
- Map client certificate identity tới integration ID.
- Theo dõi certificate expiry và renew trước hạn.
- Thu hồi certificate khi compromise hoặc integration decommission.
- Nếu TLS terminate tại proxy, bảo vệ identity header từ proxy tới backend và chỉ tin proxy đã xác thực.

mTLS không thay authorization. Một client certificate hợp lệ chỉ xác định peer; API vẫn phải kiểm scope/action/resource.

## 20. Kubernetes: service account, RBAC và NetworkPolicy

Trong Kubernetes, mỗi integration workload nên có ServiceAccount riêng:
- Tắt automount service account token nếu workload không cần gọi Kubernetes API.
- Nếu cần, dùng projected token có audience và expiry phù hợp.
- Role/RoleBinding giới hạn namespace và verbs/resources.
- Không cấp ClusterRoleBinding cluster-admin cho adapter.
- Không mount Kubernetes Secret không liên quan.
- Dùng NetworkPolicy/CNI policy để giới hạn ingress/egress.
- Chạy non-root, read-only filesystem và drop capabilities theo baseline.
- Tách namespace theo trust tier khi cần isolation mạnh hơn.

Ví dụ Role chỉ cho phép đọc Deployment và Pod trong namespace team-a:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-observer
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Đây là ví dụ read-only. Deployer có thể cần verbs khác, nhưng chỉ thêm resource/action mà workflow yêu cầu. Không cho observer đọc Secret chỉ để lấy environment variables.

## 21. Cloud IAM: role assumption theo workload và scope

Cloud integration nên dùng workload federation/STS để assume role ngắn hạn. Trust policy ràng buộc issuer, subject, audience và environment. Permission policy giới hạn action/resource/condition.

Ví dụ capability:
- Catalog sync: read-only list/describe resource trong account/region.
- Provisioner: create/update một resource family với required tags và approved network profile.
- Deletion worker: chỉ delete resource do IDP quản lý, có ownership tag và approval.
- Audit collector: đọc audit stream, không sửa IAM.
- Runtime deployer: cập nhật workload target, không cấp role IAM mới.

Không dùng wildcard resource/action nếu provider không yêu cầu. Khi API buộc wildcard cho một số action, ghi rõ action nào, vì sao và biện pháp giảm rủi ro (condition, permission boundary, separate account, broker).

## 22. Git và CI integrations: token scope hẹp

Git provider:
- Ưu tiên Git App/installation token hoặc workload federation thay personal access token lâu hạn.
- Tách read metadata, webhook management và write repository capabilities.
- Chỉ cài app vào organization/repository cần quản lý.
- Không yêu cầu contents write nếu chỉ catalog sync.
- Rotate webhook secret/private key theo quy trình.
- Audit installation grants và repository selection.

CI provider:
- Dùng service principal/workload identity riêng cho adapter.
- Read-only status integration không được rerun/cancel pipeline.
- Pipeline deploy production dùng environment approval và scoped deployment identity.
- Không cho job untrusted từ fork/PR đọc production secret.
- Mask secrets trong log nhưng không coi masking thay việc không in secret.
- Pin action/plugin dependency và giới hạn permission mặc định của job token.

## 23. Identity provider và directory integrations

Directory sync thường cần đọc users/groups/membership. Nó không nên có quyền:
- Reset password hoặc MFA.
- Disable user ngoài workflow được duyệt.
- Tạo admin group.
- Sửa federation/trust configuration.
- Đọc thuộc tính nhạy cảm không cần cho catalog.

Chỉ lấy attributes phục vụ mapping team/owner và access policy. Lưu source object ID, last sync time và source authority; tránh dùng email làm immutable identity vì email có thể đổi hoặc tái sử dụng.

Nếu IDP cần tạo group/role, tách command workflow có approval và identity riêng khỏi read-only sync adapter.

## 24. Data minimization và secret/data handling

Không phải mọi metadata đều là secret, nhưng nhiều payload chứa PII, internal hostname, repository URL, artifact location hoặc security findings. Cần:
- Chỉ lưu fields cần cho catalog/workflow.
- Redact token, password, private key, authorization header và secret-like values.
- Mã hóa at rest và TLS in transit.
- Phân quyền đọc raw payload/audit.
- Giới hạn retention và xóa theo policy.
- Không đưa secret vào event, trace baggage, metric label hoặc error message.
- Dùng secure reference tới secret manager thay vì serialize credential.
- Kiểm soát export/download và backup access.

Masking chỉ giúp giảm vô tình hiển thị; không phải biện pháp lưu trữ an toàn. Raw webhook cần retention và access policy riêng.

## 25. Audit, access review và ownership

Mỗi integration cần owner rõ ràng và lịch review quyền:
- Owner team chịu trách nhiệm business purpose và provider relationship.
- Platform security review role, scope và network policy.
- Service owner xác nhận resource mapping/tenant scope.
- Operations theo dõi health, expiry và failure.
- Reviewer định kỳ xác nhận quyền còn cần thiết.

Audit cần ghi ai/identity nào truy cập credential reference, assume role, gọi API action nào, trên resource scope nào, policy decision ra sao và operation/correlation ID. Không ghi credential value.

Review quyền theo thay đổi use case, team ownership, incident và chu kỳ định kỳ. Khi integration không còn dùng, decommission cả provider app installation, OAuth client, role trust, secret, certificate, DNS/endpoint, firewall rule, webhook subscription và stored data theo retention policy.

## 26. Break-glass và elevated access

Một số incident cần quyền cao hơn bình thường, nhưng break-glass không nên biến thành credential thường trực.

Quy trình:
1. Người được ủy quyền mở incident/change có lý do và scope.
2. Approver độc lập xác nhận nếu tình huống cho phép.
3. Cấp role ngắn hạn, MFA/strong auth và session recording nếu có.
4. Scope theo account/resource/action; đặt expiry ngắn.
5. Alert khi session bắt đầu và kết thúc.
6. Thu hồi ngay sau thao tác hoặc khi hết hạn.
7. Review toàn bộ API audit và xác nhận không còn quyền tồn tại.

Nếu emergency buộc một người tự phê duyệt, phải có hậu kiểm độc lập và ghi lý do. Không chia sẻ break-glass password qua chat hoặc lưu trong runbook.

## 27. Network egress proxy và credential broker

Egress proxy và credential broker giải quyết hai câu hỏi khác nhau:
- Proxy quyết định workload được kết nối tới đâu.
- Credential broker quyết định workload được dùng identity/credential nào và với scope nào.

Có thể kết hợp chúng để enforce policy:
1. Workload xác thực với broker.
2. Broker kiểm identity, integration contract và action.
3. Broker cấp token ngắn hạn hoặc ký request giới hạn.
4. Workload gọi egress proxy.
5. Proxy kiểm destination, DNS, TLS và request metadata.
6. Audit liên kết identity, destination, operation và provider response.

Không để proxy tự cấp quyền cloud hoặc broker tự cho phép URL tùy ý. Hai lớp phải có policy boundary và audit riêng.

## 28. Decommission integration an toàn

Khi một integration ngừng sử dụng:
1. Dừng nhận request mới hoặc disable subscription.
2. Drain inbox/queue và quyết định xử lý/cancel pending operations.
3. Revoke provider token, app installation, client secret, role trust và certificate.
4. Xóa vault access policy và secret versions theo retention/incident rules.
5. Xóa egress allowlist, private endpoint, DNS record và firewall rules không còn cần.
6. Xóa service account/RBAC/NetworkPolicy binding riêng.
7. Archive audit và mapping metadata theo retention.
8. Kiểm tra credential cũ không còn dùng được.
9. Đánh dấu integration DECOMMISSIONED và owner xác nhận.

Không xóa dữ liệu trước khi biết còn workflow hoặc resource cần reconcile. Decommission phải xử lý cả quyền và network path, không chỉ tắt một pod.

## 29. Runbook: integration đột nhiên bị 401/403

1. Xác định integration ID, workload identity, provider account và request ID.
2. Phân biệt token expired/invalid (401) với permission/scope denial (403) theo provider contract.
3. Kiểm issuer, subject, audience, expiry, clock skew và federation trust policy.
4. Kiểm role binding, resource scope, environment và tenant mapping.
5. Kiểm secret/certificate rotation hoặc provider grant vừa thay đổi.
6. Không mở rộng role toàn cục để “thử cho chạy”.
7. Nếu cần, cấp một test permission tối thiểu trong scope sandbox và thu hồi sau kiểm tra.
8. Cập nhật integration contract và audit decision.
9. Kiểm các operation pending có cần retry/reconcile không.

## 30. Runbook: nghi ngờ credential hoặc network bị xâm phạm

1. Xác định credential version, principal, workload, provider account và thời gian nghi ngờ.
2. Revoke credential/trust binding tại provider; disable workload nếu cần.
3. Chặn egress tới endpoint bị lạm dụng và cô lập integration scope.
4. Kiểm audit logs, DNS/proxy logs, cloud API calls, resource creation và data access.
5. Tìm token/secret trong logs, traces, artifacts, crash dumps và backups.
6. Rotate related credentials và kiểm reuse.
7. Reconcile resources/policies đã thay đổi; rollback theo change control.
8. Restore integration bằng identity mới và scope tối thiểu.
9. Kiểm thử access denied cho credential cũ và endpoint ngoài allowlist.
10. Ghi incident report và bổ sung detection.

## 31. Threat model: những đường lạm dụng thường gặp

| Threat | Đường tấn công | Kiểm soát |
| --- | --- | --- |
| Credential theft | Log, image, repo, env dump | Vault, workload identity, redaction, short TTL |
| Confused deputy | Payload khiến worker dùng quyền cloud gọi URL/resource tùy ý | Server-side binding, broker, destination allowlist |
| Cross-tenant access | Thay tenant/resource ID trong request | Tenant binding và resource authorization |
| Lateral movement | Pod compromise truy cập service khác | NetworkPolicy, identity riêng, namespace isolation |
| Privilege escalation | Role wildcard hoặc service account dùng chung | Least privilege, scoped roles, access review |
| Secret exfiltration | Egress tới host attacker | Egress proxy, DNS controls, data minimization |
| Token replay | Token bị copy và dùng lại | Short TTL, audience, sender constraints nếu hỗ trợ |
| Supply-chain compromise | Dependency/action độc hại | Pin versions, provenance, restricted job token |
| Admin path abuse | Integration gọi metadata/admin endpoints | Egress segmentation, SSRF controls |
| Persistence | Webhook/app grant hoặc role trust bị thêm | Audit, drift detection, periodic policy review |

Threat model cần gắn với use case và provider capabilities; không phải mọi integration đều cần cùng mức kiểm soát, nhưng mọi ngoại lệ phải có owner và thời hạn.

## 32. Ma trận kiểm thử quyền, secret và network

| Test | Kết quả mong đợi |
| --- | --- |
| Git reader gọi contents write | 403/denied |
| CI status reader rerun pipeline | Denied |
| Tenant A dùng resource ID tenant B | Denied và audit |
| Dev workload assume production role | Federation trust reject |
| Token có audience sai | Reject |
| Token hết hạn | Reject; worker lấy token mới theo flow |
| Workload đọc secret path integration khác | Vault deny |
| Secret rotation, consumer vẫn dùng version cũ | Alert/rotation gate phát hiện |
| Credential cũ sau revoke | Provider reject |
| Egress tới host không allowlist | Network deny |
| URL resolve tới metadata IP | Block |
| Redirect từ public host tới private IP | Block |
| DNS answer đổi sang private address | Block theo egress policy |
| TLS certificate hostname sai | Connection fail |
| mTLS client certificate hết hạn | Handshake fail |
| Pod observer đọc Secret namespace | RBAC deny |
| Webhook ingress gọi cloud admin API | Network deny |
| Provisioner gọi webhook ingress admin route | Network deny |
| 403 trong full reconciliation | Scope UNKNOWN/PARTIAL, không xóa resource |
| Break-glass hết hạn | Role/session bị thu hồi |
| Integration decommissioned | Token, role, secret và network path không còn dùng được |

Test cả positive và negative path. Một integration hoạt động được không chứng minh nó bị giới hạn đúng; phải xác minh những action, resource và destination ngoài scope thực sự bị từ chối.

## 33. Bài tập tình huống

### Bài 1 — Một token dùng cho cả Git catalog và deployment

Catalog sync chỉ cần đọc metadata nhưng token có quyền push code và quản trị webhook. Tách quyền như thế nào?

**Gợi ý:** GitCatalogReader riêng, webhook management riêng; deployment identity nằm ở CI/deployer. Tách app installation, token scope và secret path theo capability.

### Bài 2 — Workload cần gọi cloud API

Một provisioner đang dùng access key tĩnh trong environment variable. Có thể thay bằng gì?

**Gợi ý:** workload identity federation/STS role session ngắn hạn, trust policy theo subject/audience và resource-scoped permission. Nếu chưa hỗ trợ, lưu key trong vault và rotation có kiểm chứng.

### Bài 3 — Webhook chứa callback URL

Payload yêu cầu worker fetch URL để lấy artifact; URL có thể trỏ vào metadata endpoint.

**Gợi ý:** không tin URL payload. Dùng artifact ID/digest và registry endpoint; egress proxy kiểm DNS, IP, redirect, TLS và response limits.

### Bài 4 — Tenant ID bị thay đổi

Caller tenant A gửi request với tenantId B nhưng dùng integration chung.

**Gợi ý:** resolve tenant từ authenticated principal/integration binding; kiểm resource mapping server-side, không lấy tenant từ body.

### Bài 5 — Secret rotation làm gián đoạn workflow

Provider chỉ cho phép một client secret active tại một thời điểm.

**Gợi ý:** lập cutover có coordination, cập nhật vault, kiểm health bằng test operation, theo dõi traffic, revoke old theo provider semantics và chuẩn bị rollback an toàn.

### Bài 6 — Pod bị compromise

Attacker có shell trong webhook ingress pod. Cần giới hạn blast radius?

**Gợi ý:** ingress không có cloud credential, service account tối thiểu, egress chỉ tới inbox/verification dependencies, read-only filesystem, non-root, network policy và audit.

### Bài 7 — mTLS đã bật nhưng API vẫn bị gọi sai scope

Certificate hợp lệ của integration A được dùng để gọi resource integration B.

**Gợi ý:** map certificate identity tới integration A rồi authorize action/resource; mTLS chỉ authentication, không tự cấp quyền.

### Bài 8 — Full scan làm cạn quota

Reconciliation background chiếm quota provider khiến deploy bị 429.

**Gợi ý:** global quota, reserved foreground capacity, tenant fairness, scan budget, adaptive concurrency và backpressure.

### Bài 9 — Decommission một provider app

Integration không còn dùng nhưng app installation, OAuth client và egress rule vẫn tồn tại.

**Gợi ý:** revoke grant/role trust/secret/certificate, disable subscription, drain jobs, remove network policy và verify credential cũ fail.

### Bài 10 — Break-glass kéo dài

Incident role được cấp 24 giờ nhưng thao tác chỉ cần 15 phút.

**Gợi ý:** cấp JIT role TTL ngắn, scope theo resource/action, approval, alert và hậu kiểm; tự thu hồi khi xong.

## 34. Checklist bảo vệ từng integration

1. Có integration ID, owner, purpose và security contract được review.
2. Có identity riêng theo workload/capability/environment khi phù hợp.
3. Dùng workload federation/managed identity thay static secret nếu provider hỗ trợ.
4. Trust policy ràng buộc issuer, subject, audience và environment.
5. Role giới hạn action, resource, condition và duration.
6. Tách read-only sync khỏi provision/deploy/delete mutation.
7. Tenant/account/project/resource scope được resolve server-side.
8. Không tin tenant, endpoint, secret reference hoặc role name do payload tự khai.
9. Token có audience đúng, TTL ngắn và không xuất hiện trong log/queue/URL.
10. Static secret nằm trong vault, access policy riêng và metadata expiry/owner.
11. Có rotation overlap/cutover, verify usage và revoke old credential.
12. Có quy trình emergency revoke và kiểm tra credential cũ đã mất hiệu lực.
13. Ingress, sync, provisioner, deployer và broker có network policy phù hợp.
14. Egress destination/port/protocol được allowlist và kiểm DNS/redirect.
15. Chống SSRF, DNS rebinding, metadata endpoint và credential forwarding.
16. TLS hostname verification; mTLS/certificate lifecycle khi cần.
17. Kubernetes ServiceAccount/RBAC/NetworkPolicy không cấp quyền thừa.
18. Cloud IAM trust và permission policies không dùng wildcard tùy tiện.
19. Git/CI/IdP grants chỉ gồm capability cần thiết.
20. Data minimization, encryption, redaction và retention được định nghĩa.
21. Audit ghi principal, action, resource, decision và operation reference.
22. Có access review, owner renewal và expiry alert.
23. Break-glass JIT có scope, TTL, approval/alert và hậu kiểm.
24. Decommission thu hồi cả credential, trust, subscription, role và network path.
25. Có runbook 401/403, secret compromise và network compromise.
26. Test negative path cho action, tenant, secret path, endpoint và environment ngoài scope.
27. Theo dõi drift của role, secret policy, network rules và provider grants.

## Ghi nhớ

**Mỗi integration là một ranh giới quyền và kết nối riêng.** Identity xác định workload; authorization giới hạn action/resource; secret manager bảo vệ credential; token ngắn hạn và federation giảm rủi ro lộ secret; network segmentation và egress policy giới hạn nơi workload có thể gọi; audit, access review, revocation và decommission giữ các quyền đó trong vòng đời có kiểm soát.

Với Internal Developer Platform, hãy **xác định integration contract → cấp workload identity riêng → giới hạn role theo action/resource/tenant → lấy credential ngắn hạn từ broker/vault → chỉ mở network path cần thiết → ghi audit và đo drift → review/rotate/revoke theo lifecycle**. Nhờ đó Git, CI, cloud, Kubernetes và identity integrations có thể hỗ trợ self-service mà không biến một kết nối đơn lẻ thành quyền truy cập toàn nền tảng.
