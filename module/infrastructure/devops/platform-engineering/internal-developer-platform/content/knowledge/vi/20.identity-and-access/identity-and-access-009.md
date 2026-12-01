# Quản lý danh tính workload và thông tin xác thực ngắn hạn khi phù hợp

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API và golden paths. Platform chứa nhiều workload như controller, adapter, runner, GitOps agent, service runtime và automation. Mỗi workload cần danh tính có thể xác minh, quyền theo đúng trách nhiệm và thông tin xác thực có vòng đời ngắn, được cấp đúng lúc.

## 1. Bài toán: workload cần gọi API nhưng không nên mang theo khóa quản trị dài hạn

Một database provisioner chạy trong Kubernetes cần gọi cloud API để tạo managed database. Cách làm cũ lưu access key dài hạn trong Kubernetes Secret, mount vào container và dùng chung cho nhiều namespace. Một GitOps runner khác cũng cần deploy workload nên team platform sao chép key đó sang runner.

Sau một thời gian, không ai chắc:
- Workload nào đang dùng key.
- Key có quyền trên account/project nào.
- Key đã được sao chép vào image, log hoặc máy local chưa.
- Ai chịu trách nhiệm rotate và thu hồi.
- Khi runner bị compromise, attacker có thể làm gì.
- Làm sao phân biệt API call của database adapter với GitOps runner.

**Workload identity** cung cấp danh tính cho một process, service hoặc workload instance để hệ thống khác có thể xác minh nó. **Short-lived credential** là credential có thời hạn ngắn, được cấp theo trust và scope cụ thể, giúp giảm thời gian khai thác nếu credential bị lộ.

Hai khái niệm này liên quan nhưng không giống nhau: identity trả lời “đây là workload nào”; authorization trả lời “workload được làm gì”; credential là bằng chứng hoặc vật mang quyền để gọi một hệ thống. Một workload identity hợp lệ không tự có quyền admin.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt human identity, workload identity, service account và provider principal.
2. Thiết kế trust domain và federation thay cho long-lived static credentials.
3. Sử dụng OIDC federation, STS, Kubernetes projected service account tokens và SPIFFE/SPIRE khi phù hợp.
4. Ràng buộc token theo issuer, subject, audience, tenant, workload attributes và thời hạn.
5. Cấp credential ngắn hạn theo adapter, capability, operation và resource scope.
6. Thiết kế credential broker, rotation, revocation và fallback cho hệ thống legacy.
7. Bảo vệ workload identity khỏi spoofing, token theft, confused deputy và privilege escalation.
8. Kiểm thử effective permissions, token audience, expiry và khả năng thu hồi.
9. Đo credential lifetime, federation success, identity drift và developer experience.

## 2. Workload identity là gì?

Workload identity là danh tính được gán cho một workload đang chạy hoặc một execution context cụ thể. Workload có thể là:

- Service runtime như invoice-api.
- Kubernetes controller hoặc operator.
- Terraform/OpenTofu runner.
- CI/CD job hoặc GitOps controller.
- Database/network/secret adapter.
- Scheduled job, migration task hoặc recovery worker.
- Internal API hoặc automation agent.

Một workload identity nên xác định được **workload nào, thuộc trust domain nào, do ai quản lý, chạy ở đâu và được chứng minh bằng cơ chế nào**.

Ví dụ định danh logic:

~~~text
spiffe://platform.example/ns/billing/sa/invoice-api
spiffe://platform.example/ns/platform/sa/db-provisioner
https://ci.example/issuer/repository/billing/invoice-api/ref/refs/heads/main
cloud://org/project/billing-staging/workload/db-provisioner
~~~

Các chuỗi trên chỉ là ví dụ về định danh. Cú pháp và semantics phụ thuộc hệ thống identity. Không nên tự tạo một chuỗi giống URI rồi mặc định nó đã được trust provider xác thực.

### Identity cần ổn định ở cấp workload, không nhất thiết ở cấp pod

Pod có thể bị recreate, IP đổi hoặc node thay đổi. Nếu policy gắn quyền với IP hoặc tên pod ngẫu nhiên, workload sẽ mất identity khi reschedule hoặc dễ bị spoof. Thường nên dùng service account, namespace, deployment identity, workload pool hoặc attested attributes làm cơ sở.

Với job ngắn hạn, identity có thể gắn với pipeline/job execution cụ thể. Với service lâu dài, identity có thể ổn định ở cấp service nhưng mỗi credential/session vẫn ngắn hạn.

## 3. Phân biệt identity, authentication, authorization và credential

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Identity** | Workload nào đang được nói tới? | db-provisioner trong namespace platform |
| **Authentication** | Bằng chứng nào xác minh workload đó? | OIDC token, mTLS certificate, node/pod attestation |
| **Authorization** | Workload được làm hành động nào? | Tạo DB staging cho operation đã duyệt |
| **Credential** | Vật liệu nào được dùng để chứng minh hoặc gọi API? | Short-lived JWT, X.509 SVID, cloud STS session |
| **Trust policy** | Ai được phép chứng minh identity này? | Issuer, subject và claims được allowlist |
| **Execution profile** | Quyền backend nào được cấp cho operation? | db-staging-provisioner |
| **Attestation** | Bằng chứng workload chạy trong môi trường được tin? | Namespace, service account, image digest, runner pool |

Một token hợp lệ có thể xác thực workload nhưng vẫn không được phép gọi API. Ngược lại, một IAM role policy có vẻ hẹp nhưng trust policy quá rộng có thể cho attacker assume role đó.

**Authentication không thay authorization; workload identity không thay permission policy.**

## 4. Các loại principal trong Internal Developer Platform

IDP cần phân biệt principal của con người, workload và provider. Việc gộp chúng vào một service account chung làm audit và thu hồi khó khăn.

| Principal | Ví dụ | Trách nhiệm |
|---|---|---|
| Human principal | Developer, service owner, approver | Yêu cầu, duyệt, quản trị theo quyền người dùng |
| Platform API identity | Portal backend | Xác thực service-to-service và điều phối request |
| Adapter identity | db-provisioner, network-provisioner | Thực hiện capability được giao |
| Runtime identity | invoice-api workload | Truy cập dependency lúc ứng dụng chạy |
| CI identity | GitHub/GitLab/CI job workload | Build, publish hoặc deploy theo pipeline |
| GitOps identity | Reconciler/controller | Đồng bộ desired state vào cluster |
| Recovery identity | Incident recovery worker | Khôi phục trong incident scope |
| Provider principal | Cloud role/session hoặc Kubernetes subject | Identity mà backend resource server nhìn thấy |

### Không dùng identity cá nhân làm identity automation

Một pipeline chạy dưới PAT của developer phụ thuộc vào vòng đời cá nhân, khó attribution và có thể dừng khi người đó nghỉ việc. Dùng workload identity có owner là team/service, scope rõ và audit riêng.

### Không dùng một identity cho nhiều trách nhiệm khác nhau

Database provisioner và runtime invoice-api có trust, quyền và blast radius khác nhau. Tách identity giúp runtime app không thể dùng quyền tạo database và provisioner không mặc nhiên đọc dữ liệu ứng dụng.

## 5. Trust domain và federation

Trust domain là ranh giới nơi một hệ thống xác định danh tính, phát assertion/certificate và quản lý trust. Federation cho phép một hệ thống tin bằng chứng identity từ trust domain khác theo điều kiện đã cấu hình.

Ví dụ:
- Kubernetes cluster phát projected service account token.
- CI provider phát OIDC token cho job.
- SPIRE cấp X.509/JWT SVID cho workload đã attested.
- Cloud STS nhận assertion và phát credential cloud tạm thời.

### Federation flow

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity issuer
    participant B as Credential broker / STS
    participant R as Resource API
    W->>I: Request workload assertion
    I-->>W: Signed identity token or SVID
    W->>B: Present assertion + operation context
    B->>B: Validate issuer, subject, audience, claims, policy
    B-->>W: Short-lived downstream credential
    W->>R: Call API with scoped credential
    R-->>W: Authorized result or deny
~~~

Federation giảm nhu cầu lưu static secret, nhưng không xóa trust problem. Nếu issuer trust policy cho phép mọi repository, mọi namespace hoặc mọi service account, attacker có thể lấy credential bằng workload của họ.

### Chỉ tin issuer đã cấu hình

- Pin issuer URL và trust anchor.
- Validate chữ ký, algorithm và key rotation theo issuer metadata.
- Kiểm tra issuer/audience/subject và expiration.
- Ràng tenant, repository, namespace, service account hoặc environment.
- Không nhận issuer URL do caller gửi rồi tự fetch keys.
- Xử lý issuer key rotation và outage theo policy; không tắt signature validation để khắc phục tạm thời.

## 6. OIDC token cho workload: issuer, subject và audience

OIDC ID token hoặc JWT assertion có thể mang claims mô tả workload. Khi dùng federation, relying party phải xác minh token theo protocol và trust configuration.

### Các claim quan trọng

| Claim | Ý nghĩa | Kiểm tra |
|---|---|---|
| `iss` | Issuer phát token | Phải đúng issuer được tin |
| `sub` | Subject của workload | Match chính xác workload identity/subject pattern |
| `aud` | Audience/resource nhận token | Phải đúng broker hoặc STS được chỉ định |
| `exp` | Expiration | Token chưa hết hạn |
| `iat` / `nbf` | Issued-at / not-before | Hợp lệ, có clock skew policy |
| `jti` | Token identifier nếu có | Có thể hỗ trợ replay detection |
| `azp` / client identity | Authorized party/client theo profile | Kiểm tra theo semantics issuer |
| Custom claims | Repo, ref, namespace, environment | Chỉ tin khi issuer xác thực claim đó |

Không phải issuer nào cũng phát đủ mọi claim. Không giả định custom claim tồn tại hoặc có cùng semantics giữa các CI/IdP.

### Audience là ranh giới quan trọng

Token dành cho credential broker không nên được dùng trực tiếp ở application API khác. Relying party phải kiểm tra audience; token có chữ ký hợp lệ nhưng sai audience phải bị từ chối.

### Subject không nên quá rộng

Subject kiểu `system:serviceaccount:*:*` hoặc `repo:*/*` có thể tin quá nhiều workload. Dùng allowlist/pattern hẹp và các condition claims bổ sung. Tránh chỉ match một repository nhưng bỏ branch/ref/environment khi production deploy cần kiểm soát.

## 7. Kubernetes workload identity và projected service account token

Trong Kubernetes, Pod thường dùng ServiceAccount làm identity. ServiceAccount token hiện đại có thể được cấp qua TokenRequest/projected volume với audience và expiration cụ thể.

### Luồng cơ bản

1. Pod khai báo ServiceAccount.
2. Kubelet yêu cầu token projected cho audience đã cấu hình.
3. Token được mount vào Pod với expiration/rotation do nền tảng quản lý.
4. Workload gửi token tới API server hoặc federation endpoint được phép.
5. Relying party kiểm tra issuer, audience, subject và trạng thái phù hợp.
6. Workload nhận credential downstream ngắn hạn nếu policy cho phép.

### Ví dụ projected token volume

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: db-provisioner
  namespace: platform
spec:
  serviceAccountName: db-provisioner
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example/platform/db-provisioner:v3
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: credential-broker
              expirationSeconds: 600
~~~

Ví dụ cần kiểm tra Kubernetes version, issuer configuration và audience mà broker thực sự chấp nhận. Tắt auto-mount giúp tránh mọi container nhận token mặc định; chỉ mount token cho container cần.

### ServiceAccount không tự tạo quyền cloud

Kubernetes RBAC và cloud IAM là hai lớp khác nhau. Pod có ServiceAccount chỉ chứng minh Kubernetes principal; cloud provider cần federation trust mapping riêng để đổi token thành cloud role/session. Không gán ClusterRole admin chỉ để workload gọi cloud STS.

### Tránh token dài hạn trong Secret

Không tạo legacy ServiceAccount token Secret dài hạn cho workload mới nếu projected short-lived token đáp ứng. Nếu hệ thống cũ buộc phải dùng, ghi owner, scope, rotation plan, storage protection và migration deadline.

## 8. Cloud STS và assume role ngắn hạn

Security Token Service (STS) hoặc cơ chế tương đương cho phép workload đổi assertion/trust evidence lấy credential tạm thời của provider. Credential thường gồm access token/key material, secret/session token hoặc certificate tùy provider.

### Mẫu luồng

- Workload lấy OIDC assertion từ runtime/CI issuer.
- Workload gửi assertion tới STS/federation endpoint.
- STS kiểm tra trust policy, issuer, subject, audience và điều kiện.
- STS phát session credential có TTL và role permissions đã cấu hình.
- Workload dùng credential tới API trong thời hạn.
- Credential hết hạn; lần tiếp theo phải thực hiện federation lại.

### Trust policy và permission policy là hai việc khác nhau

- **Trust policy:** principal/issuer nào được assume role.
- **Permission policy:** role session được gọi action/resource nào.
- **Session policy/conditions:** có thể thu hẹp thêm quyền nếu provider hỗ trợ.
- **Organization guardrails:** giới hạn bổ sung ở account/project/organization.

Role có permission hẹp nhưng trust policy nhận mọi workload từ issuer có thể bị assume bởi workload không đáng tin. Trust đúng nhưng permission policy wildcard vẫn quá rộng.

### Session tags và role attributes

Một số provider cho phép truyền session tags/attributes. Chỉ dùng thuộc tính mà provider xác minh và policy engine thực sự enforce. Không coi tag do workload tự khai như bằng chứng tenant hoặc resource ownership nếu trust path không ràng buộc claim đó.

## 9. CI/CD workload identity: ràng buộc repo, ref và environment

CI job thường cần quyền đọc source, build artifact, push image hoặc deploy. Không nên lưu cloud keys lâu dài trong CI variables nếu provider hỗ trợ OIDC federation.

### Điều kiện trust nên kiểm tra

- Issuer đúng CI provider/tenant.
- Repository/project ID đúng, tránh chỉ match tên dễ trùng.
- Ref/branch/tag phù hợp workflow.
- Protected environment hoặc deployment context cho production.
- Workflow identity/file hoặc reusable workflow được tin.
- Actor/event type phù hợp; fork/PR từ bên ngoài không được lấy production credential.
- Audience dành cho STS/broker cụ thể.
- TTL đủ cho job nhưng không kéo dài không cần thiết.

### Ví dụ phân tách quyền

| Pipeline | Quyền phù hợp |
|---|---|
| Pull request từ fork | Build/test không có production secrets |
| Main branch CI | Build và publish artifact theo repo |
| Staging deploy | Assume staging deploy role |
| Production deploy | Protected environment, approval và production role hẹp |
| Release automation | Publish signed release theo artifact/repository scope |

### Không nhầm người kích hoạt với workload principal

CI token xác minh workflow/job. Người bấm nút deploy hoặc author commit có thể được ghi vào provenance, nhưng không tự động là principal mà cloud provider đã xác thực. Audit nên lưu cả actor human (nếu có) và workload subject.

## 10. SPIFFE/SPIRE: định danh workload bằng SVID

SPIFFE định nghĩa chuẩn để workload có identity thống nhất qua SPIFFE ID; SVID (SPIFFE Verifiable Identity Document) là bằng chứng identity, thường là X.509 SVID hoặc JWT-SVID. SPIRE là một implementation cung cấp workload attestation và cấp SVID.

### Các thành phần

- **Trust domain:** namespace authority cho SPIFFE IDs.
- **SPIFFE ID:** định danh workload, ví dụ `spiffe://platform.example/ns/billing/sa/invoice-api`.
- **Workload API:** interface để workload lấy SVID và trust bundle.
- **Node attestor:** xác minh node/host.
- **Workload attestor:** xác minh process/workload attributes.
- **Registration entry:** policy gắn workload selectors với SPIFFE ID và TTL.
- **Trust bundle:** public trust material để xác minh SVID.

### Khi nào hữu ích?

- Nhiều service cần mTLS service-to-service.
- Workload chạy qua nhiều cluster/environment.
- Muốn tránh certificate/key dài hạn tự quản lý.
- Cần identity nhất quán giữa Kubernetes, VM và workload khác.
- Muốn cấp X.509 certificate ngắn hạn cho mesh hoặc internal APIs.

### Attestation không tự cấp authorization

SPIRE có thể xác minh workload đang chạy với selectors phù hợp và cấp SVID. Resource server vẫn phải quyết định SPIFFE ID nào được gọi endpoint/action nào. Một SVID hợp lệ không đồng nghĩa quyền truy cập mọi service trong trust domain.

## 11. Credential broker: điểm đổi workload proof thành quyền backend

Credential broker là thành phần xác thực workload identity, đối chiếu operation/grant và yêu cầu STS hoặc provider phát credential. Nó giúp workload không cần biết hoặc giữ static provider keys.

### Trách nhiệm

1. Xác thực caller workload bằng federation assertion hoặc mTLS/SVID.
2. Kiểm tra issuer, subject, audience, expiration và workload attestation.
3. Đọc operation từ trusted store; không tin target/role từ request body.
4. Xác minh adapter/capability/tenant và quyền claim operation.
5. Kiểm tra delegation grant, approval, plan digest và state.
6. Resolve execution profile từ server-side mapping.
7. Cấp credential đúng audience/resource, scope và TTL.
8. Ghi issuance audit, session reference và expiry.
9. Hỗ trợ revoke/deny new issuance khi workload hoặc grant bị disable.
10. Không ghi raw assertion, secret hoặc credential vào log.

### Pseudocode

~~~text
issueCredential(assertion, operationRef):
    workload = federation.validate(assertion,
        issuer = trustedIssuer,
        audience = "credential-broker")

    op = operationStore.loadTrusted(operationRef)
    require(workload.subject == op.allowedWorkerSubject)
    require(workload.tenant in op.allowedTenantScope)
    require(op.state in ["Eligible", "Claimed"])
    require(grantStore.validFor(op, workload))
    require(policy.revalidate(op))

    profile = serverMapping.resolve(
        op.capability, op.environment, op.tenant)

    require(profile.allowedActions.covers(op.plan.actions))
    return sts.issue(profile.role, profile.scope, profile.ttl)
~~~

Pseudocode minh họa. Broker phải validate token theo thư viện/protocol chuẩn, không tự viết JWT verification. Nếu provider không hỗ trợ session policy đủ hẹp, dùng role/account/project isolation và enforcement bổ sung.

## 12. Credential ngắn hạn: thời hạn, scope và binding

Credential ngắn hạn giảm cửa sổ khai thác khi bị lộ. Tuy nhiên, TTL ngắn không cứu được role quá rộng hoặc token bị phát cho sai workload.

### Các thuộc tính cần ràng buộc

| Thuộc tính | Mục tiêu |
|---|---|
| Subject/actor | Credential được cấp cho workload đã xác thực |
| Audience | Chỉ dùng ở downstream resource dự kiến |
| Scope/actions | Chỉ những API actions cần thiết |
| Resource/tenant | Target và tenant đã resolve từ operation |
| Expiration | Hết hạn trong khoảng phù hợp với job |
| Not-before/issued-at | Hợp lệ theo thời gian |
| Operation binding | Credential gắn operation hoặc execution context nếu provider hỗ trợ |
| Session name/reference | Có thể nối provider audit về operation |
| Replay control | Giới hạn tái sử dụng khi protocol hỗ trợ |
| Revocation reference | Có thể chặn cấp mới và xử lý credential bị lộ |

### TTL phải phù hợp loại công việc

- Token gọi service nội bộ: vài phút tới thời gian cần thiết theo risk và renewal model.
- Cloud STS session cho operation ngắn: TTL ngắn nhất mà workflow thực tế hỗ trợ.
- X.509 SVID: lifetime ngắn và tự refresh qua Workload API.
- CI job: credential hết hạn gần thời điểm job kết thúc, không lưu cho pipeline lần sau.
- Break-glass: rất ngắn, có incident/approval và giám sát.

Các con số cụ thể phụ thuộc provider maximum/minimum TTL, thời gian job, clock skew, retry và khả năng renew. Không áp một TTL duy nhất cho mọi workload.

### Renewal không phải kéo dài quyền vô hạn

Mỗi lần renew cần xác minh workload vẫn active, operation vẫn hợp lệ, grant chưa revoke và scope không thay đổi. Nếu job kéo dài vượt TTL ban đầu, broker có thể phát session mới trong cùng operation sau revalidation; không tái sử dụng token cũ hoặc tự mở rộng scope.

## 13. Service-to-service authentication bằng mTLS

Một workload gọi internal API cần chứng minh identity của chính nó. mTLS cho phép client và server xác minh certificate của nhau trong quá trình TLS handshake.

### Luồng mTLS

1. Workload lấy certificate ngắn hạn từ workload identity system.
2. Client kết nối internal API và gửi certificate chain.
3. Server xác minh certificate chain tới trust bundle đã cấu hình.
4. Server kiểm tra validity, identity/SPIFFE ID và trạng thái trust.
5. Authorization layer kiểm tra identity được phép gọi endpoint/action nào.
6. Client cũng xác minh server certificate và expected service identity.

### mTLS không thay authorization

mTLS chứng minh peer đang kết nối có private key tương ứng với certificate hợp lệ. Nó không tự chứng minh peer được phép gọi mọi endpoint. Ví dụ, db-provisioner có thể gọi credential broker nhưng không được gọi secret-value export API.

### Trust bundle và certificate rotation

- Trust bundle phải được phân phối và cập nhật có kiểm soát.
- Certificate mới cần overlap với certificate cũ trong thời gian chuyển đổi hợp lý.
- Workload tự refresh SVID/certificate trước khi hết hạn.
- Server chấp nhận trust roots theo rotation policy, không pin một leaf certificate vĩnh viễn.
- Certificate bị compromise cần revoke/deny identity hoặc rotate trust material theo incident plan.
- Log ghi SPIFFE ID/subject và certificate serial/fingerprint phù hợp; không ghi private key.

## 14. Runtime workload identity: quyền ứng dụng khác quyền provisioner

Một ứng dụng sau khi được IDP tạo cần gọi database, message broker, object storage hoặc internal APIs. Quyền runtime nên gắn với service workload và access binding đã được duyệt.

### Runtime access flow

~~~mermaid
flowchart TD
    C["Catalog service owner + capability"] --> B["Approved workload access binding"]
    B --> W["Runtime workload identity"]
    W --> F["Federation / secret broker"]
    F --> T["Short-lived token or credential"]
    T --> R["Database / storage / internal API"]
    R --> A["Resource-side authorization"]
~~~

### Tách provisioning khỏi runtime

| Thành phần | Quyền |
|---|---|
| Database provisioner | Tạo instance, cấu hình backup và private network theo operation |
| Runtime invoice-api | Đọc/ghi schema cần thiết trên database được bind |
| Observer | Đọc trạng thái, encryption và connectivity |
| Secret binder | Tạo access binding/reference |
| Recovery worker | Restore/reconcile theo incident grant |

Runtime app không cần quyền tạo hoặc xóa database. Provisioner không cần đọc application rows. Observer không cần quyền mutate. Đây là ranh giới quan trọng để một lỗ hổng trong ứng dụng không trở thành quyền quản trị hạ tầng.

### Access binding có thể kiểm chứng

Một binding nên chứa workload identity, resource reference, allowed actions, environment, owner, policy version và lifecycle. Khi service chuyển owner hoặc workload identity thay đổi, binding được review/reconcile theo policy.

## 15. Secretless access và khi nào vẫn cần secret

Secretless không có nghĩa hệ thống không dùng credential; nghĩa là workload không phải lưu static secret dài hạn trong source code, image hoặc CI variables. Nó lấy bằng chứng identity từ môi trường chạy rồi đổi thành credential ngắn hạn.

### Mẫu ưu tiên

- Kubernetes workload dùng projected service account token để federation.
- CI job dùng OIDC token để assume cloud role.
- Service-to-service dùng mTLS/SVID ngắn hạn.
- Runtime app lấy database access token hoặc dynamic credential từ broker.
- Human operator dùng SSO/step-up thay vì chia sẻ service password.
- Adapter lấy provider session credential đúng operation, không giữ root key.

### Khi secret vẫn cần thiết

Một số hệ thống legacy chỉ hỗ trợ username/password hoặc API key. Khi đó:
- Lưu trong secret manager, không commit vào repository/image.
- Cấp secret theo workload identity và exact path.
- Giới hạn consumer, environment và purpose.
- Dùng TTL/rotation và audit access.
- Không trả secret qua portal hoặc queue.
- Có migration plan sang federation/dynamic credentials.
- Rotate nếu secret đã được expose hoặc principal owner rời tổ chức.

### Dynamic database credentials

Một secret broker có thể tạo database user tạm thời với TTL, grants trên schema cụ thể và tự revoke khi hết hạn. Nếu database không hỗ trợ credential TTL, broker có thể rotate password và cập nhật consumer theo workflow, nhưng phải tính đến connection pool, rollout và failure recovery.

## 16. Phân phối credential tới workload an toàn

Credential ngắn hạn vẫn có thể bị đánh cắp nếu mount sai, log sai hoặc chia sẻ giữa container.

### Các cách phân phối

| Cách | Khi phù hợp | Kiểm soát |
|---|---|---|
| In-memory retrieval | Service cần token ngắn hạn | Tránh dump memory/core; hạn chế process access |
| Projected file | Kubernetes token/SVID file | Read-only mount, audience riêng, refresh an toàn |
| Local agent/sidecar | mTLS hoặc credential renewal | Unix socket ACL, pod isolation, API auth |
| Environment variable | Chỉ khi SDK buộc phải dùng | Không in env, hạn chế child process, không persist |
| Secret volume | Legacy secret hoặc dynamic secret | Narrow ACL, rotation, audit, no image bake |
| Node metadata endpoint | Provider-specific workload identity | Metadata endpoint isolation, SSRF protection |

### Tránh credential leakage

- Không truyền token trong command-line arguments nếu process list có thể lộ.
- Không ghi Authorization header hoặc token vào tracing span.
- Không lưu credential trong Terraform plan output, crash dump hoặc debug bundle.
- Không share writable token volume giữa workload khác trust tier.
- Hạn chế quyền đọc filesystem/process namespace.
- Xóa file credential tạm sau khi job kết thúc; lưu ý filesystem snapshot/cache có thể giữ bản sao.
- Dùng redaction tại SDK/logger và test bằng canary secrets.

### Sidecar không tự động tạo isolation

Nếu sidecar và application cùng chia sẻ pod/network/filesystem hoặc service account, compromise một container có thể lấy token của container kia. Dùng distinct workload identity, socket ACL và security context; nếu không thể chứng minh isolation, tách thành workload riêng.

## 17. Rotation: thay credential mà không làm gián đoạn workload

Short-lived credential giảm nhu cầu rotation thủ công, nhưng signing keys, trust anchors, client certificates, bootstrap secrets và legacy credentials vẫn cần lifecycle.

### Rotation strategy

1. Tạo key/certificate/secret version mới.
2. Cập nhật trust bundle hoặc provider trust configuration.
3. Cho phép overlap có giới hạn giữa version cũ và mới.
4. Cấp credential mới cho workload.
5. Xác minh downstream calls bằng credential mới.
6. Dừng cấp credential từ version cũ.
7. Revoke version cũ sau khi consumer migration đạt.
8. Audit rotation và dọn secret copies/cache theo policy.

### Signing key rotation

Với JWT/OIDC, verifier thường dùng JWKS/key ID để chọn public key. Issuer cần publish key mới trước khi ký token bằng key mới; verifier cần cache/refresh JWKS an toàn. Giữ public key cũ đủ thời gian cho token còn hiệu lực, sau đó retire theo rotation policy.

Không tắt signature verification hoặc chấp nhận mọi key khi JWKS endpoint tạm lỗi. Cache policy, stale-key behavior và emergency rotation cần được thiết kế trước.

### Certificate rotation

SVID/certificate có thể được refresh tự động qua Workload API/agent. Client/server cần reload certificate và trust bundle đúng cách; nếu chỉ update file mà process không reload, workload vẫn dùng certificate cũ. Theo dõi serial, expiry và refresh failure.

## 18. Revocation: credential đã phát và workload bị compromise

Disable workload identity ngăn cấp mới không nhất thiết thu hồi ngay credential đã phát. Một STS session hoặc JWT có thể tiếp tục hợp lệ đến khi hết hạn nếu provider/resource server không hỗ trợ revocation.

### Các tình huống cần xử lý

- Pod/runner bị compromise.
- Service account bị dùng bởi workload ngoài dự kiến.
- CI issuer hoặc repository trust bị compromise.
- Signing key/SVID private key bị lộ.
- Credential broker phát sai role/scope.
- Adapter/capability bị deprecated hoặc chuyển owner.
- Operation/grant bị cancel hoặc revoke.
- Workload identity không còn được phép chạy.

### Revoke propagation

1. Mark workload identity hoặc trust entry disabled/revoked.
2. Chặn issuance/renewal mới tại issuer/broker.
3. Revoke active sessions nếu provider hỗ trợ.
4. Remove IAM/RBAC/resource bindings không còn hợp lệ.
5. Rotate secret/key nếu material có thể đã bị lộ.
6. Stop/quarantine workload instance hoặc runner pool nếu cần.
7. Reconcile provider state và tìm session/credential còn hiệu lực.
8. Ghi residual TTL, owner và mitigation cho credential không revoke tức thì.
9. Reissue identity/credential sau khi trust root và workload được xác minh sạch.

### Không nhầm revoke identity với xóa workload resource

Một workload có thể cần được giữ lại để điều tra hoặc phục hồi. Disable credential issuance, network quarantine và preserve forensic evidence là những thao tác khác với xóa Pod, database hoặc storage.

## 19. Chọn TTL và renewal theo risk

TTL quá dài tăng cửa sổ khai thác; TTL quá ngắn có thể gây outage nếu STS, IdP hoặc broker gặp sự cố. Thiết kế TTL phải xét risk và operational behavior.

| Yếu tố | TTL/renewal cần cân nhắc |
|---|---|
| Mức đặc quyền | Production/admin-adjacent session cần ngắn và revalidate chặt |
| Job duration | Credential đủ cho operation nhưng có thể renew có điều kiện |
| Provider maximum/minimum | Tuân giới hạn provider |
| Revocation support | TTL ngắn hơn khi revoke tức thì không có |
| Retry/queue delay | Không cấp credential trước khi worker claim |
| Network/IdP availability | Có retry/backoff, không cache vô hạn |
| Clock skew | Leeway nhỏ và đồng bộ thời gian |
| Human approval | Revalidate khi approval/operation có thể thay đổi |
| Runtime service | Renew tự động trước expiry, có jitter để tránh stampede |

### Renewal phải có policy

Không renew chỉ vì workload hỏi. Kiểm tra workload identity còn active, attestation còn đạt, grant còn hiệu lực, operation chưa bị cancel, target/plan không đổi và scope profile còn được phép.

### Không cấp credential quá sớm

Credential nên được lấy sát thời điểm thực thi sau khi operation đã claim và qua preflight. Queue message không chứa token. Job nằm chờ nhiều giờ không nên giữ provider credential từ lúc được tạo.

## 20. Multi-tenant và environment isolation

Một platform có nhiều team, account và cluster cần ngăn workload ở tenant A lấy credential của tenant B.

### Ràng buộc identity-to-tenant

- Workload subject phải map tới service/adapter/tenant trong registry.
- Tenant claim chỉ được tin khi issuer hoặc trusted attestation xác minh.
- Broker resolve account/project/namespace từ operation store.
- Provider role mapping nằm server-side.
- Audience gắn đúng broker/provider.
- Resource scope được kiểm tra ở API, broker và provider boundary.
- Cross-tenant service-to-service calls cần explicit policy và audit.

### Không dùng namespace như tenant proof duy nhất

Namespace name có thể trùng ở cluster khác hoặc bị tái tạo. Dùng issuer/cluster identity, namespace UID hoặc cluster trust context khi cần. Kiểm tra owner và mapping trong registry; không chỉ tin string do workload tự khai.

### Environment boundary

Staging và production nên có execution profiles, trust conditions, role bindings và credential broker policies riêng. Tránh một token có thể dùng ở cả staging lẫn production chỉ vì subject pattern quá rộng.

## 21. Fallback cho hệ thống chưa hỗ trợ federation

Không phải backend nào cũng hỗ trợ OIDC, STS hoặc workload certificate. Có thể phải giữ static credential trong giai đoạn chuyển đổi, nhưng cần ranh giới và thời hạn.

### Kiểm soát tạm thời

- Mỗi workload có credential riêng, không dùng chung key.
- Credential nằm trong secret manager, có owner, scope và expiry.
- Rotate định kỳ và ngay khi compromise/offboarding.
- Chỉ workload identity được phép đọc secret path.
- Hạn chế network egress và provider permissions.
- Không inject secret vào build logs, artifacts hoặc images.
- Theo dõi access và cảnh báo credential không được dùng.
- Có migration owner, target federation capability và deadline.

### Không tạo fallback im lặng

Nếu federation lỗi, không tự chuyển sang global admin key. Fail closed hoặc chuyển operation sang trạng thái blocked/retry; nếu business continuity yêu cầu break-glass, phải dùng incident grant riêng có scope, TTL, approval và audit.

### Kế hoạch loại bỏ legacy

Inventory credential, tìm consumer, tạo workload identity mới, test song song, chuyển traffic, verify provider audit và revoke credential cũ. Giữ rollback plan có thời hạn, không giữ hai credential lâu dài mà không có owner.

## 22. Threat model: workload identity có thể bị giả mạo hoặc đánh cắp thế nào?

Federation giảm static secrets nhưng vẫn có thể bị tấn công nếu trust policy, runtime isolation hoặc token handling yếu.

| Rủi ro | Kịch bản | Kiểm soát |
|---|---|---|
| **Issuer spoofing** | Broker tin issuer do caller tự khai | Pin issuer/trust anchor, validate signature |
| **Subject wildcard** | Trust policy cho mọi service account/repository | Exact subject/claims allowlist |
| **Audience confusion** | Token dành cho API A được dùng ở API B | Strict audience validation |
| **Token theft** | Token bị đọc từ file/log/process | Short TTL, file ACL, redaction, process isolation |
| **Replay** | Token bị dùng lại ngoài execution context | TTL, jti/nonce nếu hỗ trợ, operation binding |
| **Namespace confusion** | Namespace trùng tên ở cluster khác | Bind cluster/issuer identity và workload selectors |
| **CI fork abuse** | Fork PR lấy production OIDC token | Ref/event/environment conditions |
| **Credential exfiltration** | Workload gửi STS credentials ra ngoài | Egress controls, short TTL, anomaly detection |
| **Privilege escalation** | Workload assume role khác qua pass-role | Restrict assume/pass/attach role |
| **Broker confused deputy** | Requester chọn target/role tùy ý | Trusted operation lookup, server-side mapping |
| **Compromised node** | Attacker lấy token của pod khác trên node | Node isolation, runtime hardening, short-lived identity |
| **Signing key compromise** | Attacker ký token giả | Key rotation, issuer incident procedure |
| **Stale trust entry** | Workload cũ vẫn được federation | Lifecycle cleanup and reconciliation |
| **Legacy key persistence** | Static key vẫn còn sau cutover | Inventory, scan, rotate and revoke |

### Những bất biến cần chứng minh

- Chỉ workload thuộc issuer/subject/attestation được tin mới lấy được credential.
- Token sai audience, expired, not-yet-valid hoặc sai signature bị từ chối.
- Workload không thể chọn arbitrary role/account/tenant/resource.
- Runtime app không thể lấy provisioner credential.
- Broker outage không kích hoạt fallback global admin.
- Credential không được ghi vào queue/log hoặc lưu trong image.
- Disable workload identity ngăn issuance/renewal mới và xử lý session còn hiệu lực.
- Cross-tenant token không thể lấy role của tenant khác.

## 23. Kiểm thử: chứng minh identity và credential đúng scope

Kiểm thử không chỉ kiểm tra token có parse được. Cần xác nhận issuer, subject, audience, workload attributes, operation, policy và provider side effects.

### Ma trận federation/token

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| W01 | Token từ issuer không được tin | Reject |
| W02 | Token signature sai hoặc key không hợp lệ | Reject |
| W03 | Audience không phải broker | Reject |
| W04 | Token expired/not-before chưa tới | Reject |
| W05 | Subject khác workload allowlist | Reject |
| W06 | Subject pattern wildcard quá rộng | Policy test fail |
| W07 | Token từ cluster khác có namespace cùng tên | Reject |
| W08 | CI token từ fork/PR không tin cậy | Không cấp production role |
| W09 | CI token đúng repo nhưng sai ref/environment | Deny production |
| W10 | Token replay ở operation khác | Deny hoặc replay control phát hiện |
| W11 | Workload đã disabled xin renewal | Deny |
| W12 | Broker nhận target/account do caller chọn | Bỏ qua/reject, resolve từ trusted store |

### Ma trận credential/provider

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| C01 | Credential TTL vượt policy | Broker deny |
| C02 | Scope có action ngoài approved plan | Không phát credential |
| C03 | Runtime identity xin database create | Deny |
| C04 | DB provisioner xin secret value của ứng dụng | Deny |
| C05 | STS role trust policy cho subject quá rộng | Effective trust test fail |
| C06 | Broker unavailable | Không fallback admin key |
| C07 | Credential hết hạn giữa job | Revalidate và renew nếu operation còn hợp lệ |
| C08 | Grant revoke sau khi phát session | Ngăn renew, revoke session nếu hỗ trợ |
| C09 | Key rotation khi workload đang chạy | Workload reload credential không gián đoạn |
| C10 | Credential bị ghi vào log/tracing | Redaction test fail |
| C11 | Worker A đọc token file của worker B | Filesystem/process isolation test fail |
| C12 | Cross-tenant resource access | Provider/API deny |
| C13 | Workload image không đạt attestation policy | Không cấp identity/credential |
| C14 | Provider permission drift thêm wildcard | Regression scan fail |

### Kiểm thử side effects thật

Dùng fake provider hoặc sandbox account:
- Ghi lại actions/resources mà credential thực sự gọi được.
- Thử các action ngoài capability để xác nhận provider deny.
- Kiểm tra audit session có correlation/operation reference.
- Xác nhận token sai không tạo operation Eligible hoặc provider call.
- Kiểm tra credential cũ không dùng được sau expiry/revocation theo semantics thực tế.

## 24. Quan sát, audit và vận hành workload identity

Khi một workload gọi cloud API, provider thường thấy role/session của workload. Cần correlation để nối provider event về service, operation và human request nếu có.

### Audit fields

| Trường | Ý nghĩa |
|---|---|
| Workload principal/subject | Workload nào được xác thực |
| Issuer/trust domain | Trust source nào phát bằng chứng |
| Audience | Credential được phát cho resource nào |
| Attestation context | Cluster, namespace, service account, repo/ref hoặc runner pool |
| Operation/capability | Công việc nào đang được thực hiện |
| Human requester/approver | Ai khởi tạo/duyệt nếu có |
| Credential profile | Role/scope profile được chọn |
| Session reference | Provider session/serial/credential ID |
| IssuedAt/ExpiresAt | Vòng đời credential |
| Provider request/resource | API call và resource thực tế |
| Decision/reason | Allow/deny và policy version |
| Revocation/renewal event | Credential được renew/revoke khi nào |

### Không log token

Không lưu raw JWT, private key, X.509 private material, cloud secret key hoặc database password. Có thể ghi token `jti`, issuer, subject, audience, key ID và hash/fingerprint phù hợp để correlation; cân nhắc privacy và retention.

### Alert nên theo dõi

- Workload lấy credential từ issuer/subject mới.
- STS assume role thất bại tăng đột biến.
- Session duration bất thường.
- Workload gọi API ngoài capability hoặc tenant.
- Credential issuance sau khi service/adapter bị disabled.
- Token renewal liên tục hoặc workload tạo nhiều session.
- Long-lived static credential vẫn được dùng sau migration.
- Provider API call không gắn operation/correlation ID.

### Runbook

Runbook cần hướng dẫn disable trust entry, stop renewal, quarantine workload, revoke sessions nếu provider hỗ trợ, rotate signing/legacy keys, reconcile active bindings và preserve forensic evidence. Không xóa workload trước khi xác định có cần giữ bằng chứng điều tra hay không.

## 25. Lifecycle của workload identity

Workload identity cần lifecycle tương tự service: propose, approve, issue, rotate, restrict, retire và revoke. Identity không được tồn tại vô thời hạn sau khi adapter/service bị xóa.

### State model

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Attested: Workload registration verified
    Attested --> Active: Trust and policy approved
    Active --> Rotating: Key/certificate renewal
    Rotating --> Active: New credential verified
    Active --> Restricted: Risk, drift or compromise
    Restricted --> Active: Remediation and re-attestation
    Active --> Retiring: Workload deprecated
    Retiring --> Revoked: Sessions and bindings drained
    Revoked --> [*]
~~~

### Metadata cần quản lý

- Identity owner/team và service/capability mapping.
- Trust domain, issuer, subject pattern và audience.
- Workload attestation selectors và approved image/workflow versions.
- Allowed environments, tenants, provider roles và actions.
- Credential TTL, renewal policy và key rotation owner.
- Last-used timestamp, issue history và policy version.
- Exception, expiry, incident contact và decommission plan.

### Retire an toàn

Dừng nhận operation mới, drain active jobs, transfer service ownership, revoke downstream bindings, stop credential renewal, chờ/revoke active sessions theo provider, verify access absent và remove trust registration. Giữ audit history theo retention policy.
## 26. Lộ trình triển khai workload identity

### Giai đoạn A — Inventory và phân loại

- Liệt kê service runtimes, controllers, adapters, CI jobs, GitOps agents và recovery workers.
- Inventory static keys, Kubernetes Secret tokens, PAT, cloud access keys và certificates.
- Map workload tới owner, capability, tenant/environment và backend.
- Xác định provider federation support, STS TTL/revocation và trust semantics.
- Chọn pilot workload có rủi ro và dependency rõ.

**Đầu ra:** Workload identity inventory và migration priority.

### Giai đoạn B — Trust và federation

- Chọn issuer/trust domain và định nghĩa subject/audience conventions.
- Thiết lập OIDC federation hoặc SPIFFE/SPIRE theo môi trường.
- Tách trust policy khỏi permission policy.
- Ràng cluster, namespace, service account, repo/ref và environment.
- Tạo broker/execution profiles server-side.
- Viết negative tests cho subject wildcard, audience confusion và cross-tenant.

**Đầu ra:** Workload có thể lấy credential ngắn hạn theo trust đã xác minh.

### Giai đoạn C — Cutover từng capability

- Chuyển một adapter/runtime từ static key sang federation.
- Cấp role hẹp và operation-bound credential.
- Chạy song song có kiểm soát trong sandbox/staging, đối chiếu provider audit.
- Test renewal, expiry, broker outage và revoke.
- Chuyển production sau khi rollback/recovery đã được diễn tập.
- Revoke static credential cũ sau khi xác nhận không còn consumer.

**Đầu ra:** Capability được vận hành bằng workload identity.

### Giai đoạn D — Governance và mở rộng

- Mở rộng theo adapter, cluster, tenant và environment.
- Thêm reconciliation identity registration và stale trust.
- Đo credential TTL, issuance latency, denied attempts và static key inventory.
- Review trust/permission policy và workload owners định kỳ.
- Diễn tập compromise, signing-key rotation và IdP outage.
- Cập nhật golden paths/template để workload mới mặc định dùng federation.

**Đầu ra:** Workload identity trở thành baseline trong IDP.

## 27. Developer experience: credential không cần trở thành việc thủ công

Developer không nên phải tạo cloud key, lưu token trong repo hoặc xin người khác chia sẻ secret để service chạy.

### Trải nghiệm mong muốn

- Template tự cấu hình workload identity phù hợp environment.
- Catalog hiển thị owner, trust source và capability access profile.
- Developer chọn high-level access binding, không chọn role ARN hoặc secret path tùy ý.
- Portal giải thích vì sao federation/credential issuance bị từ chối.
- Local development có flow riêng (SSO/dev proxy/local identity) và không tái sử dụng production credential.
- Rotation/renewal tự động, có cảnh báo trước khi trust registration hết hạn.
- Service owner có thể xem identity nào đang được workload sử dụng và quyền tương ứng.

### Local development

Developer workstation không có cùng attestation như production cluster. Có thể dùng user SSO, device trust và short-lived delegated token qua dev proxy hoặc CLI login. Không cấp cho laptop identity production runtime hoặc static key dùng chung. Local identity cần audience/scope riêng, audit theo human actor và expiry ngắn.

### Reason code gợi ý

| Mã | Giải thích |
|---|---|
| WORKLOAD_NOT_REGISTERED | Workload chưa có identity registration |
| TRUST_ISSUER_REJECTED | Issuer không thuộc trust domain được phép |
| SUBJECT_NOT_ALLOWED | Workload subject không khớp policy |
| AUDIENCE_MISMATCH | Token dành cho resource khác |
| ATTESTATION_FAILED | Workload không đạt điều kiện runtime/CI |
| OPERATION_NOT_ELIGIBLE | Operation chưa được phép thực thi |
| CREDENTIAL_PROFILE_UNAVAILABLE | Chưa có execution profile cho capability/environment |
| CREDENTIAL_EXPIRED | Credential đã hết hạn; workload cần lấy credential mới |
| IDENTITY_REVOKED | Workload identity đã bị vô hiệu hóa |
| BROKER_UNAVAILABLE | Broker tạm thời không thể cấp credential |

## 28. Đo chất lượng workload identity

| Chỉ số | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **Federation adoption** | Tỷ lệ workload dùng federation thay static keys | Mở rộng golden paths |
| **Static credential inventory** | Số key dài hạn còn hoạt động | Ưu tiên migration |
| **Credential lifetime p50/p95** | Thời gian credential có hiệu lực | Giảm TTL dư thừa |
| **Issuance latency p95** | Độ trễ broker/STS | Tối ưu federation path |
| **Renewal failure rate** | Tỷ lệ workload không refresh được | Cải thiện retry/agent |
| **Expired credential incidents** | Outage do TTL/clock skew | Sửa lifecycle và time sync |
| **Trust policy width** | Số subject/repo/namespace được phép assume | Thu hẹp wildcard |
| **Cross-tenant deny count** | Request sai tenant bị chặn | Kiểm tra mapping/attack |
| **Credential exposure findings** | Token/key trong log/image/repo | Redaction/secret scanning |
| **Revocation propagation latency** | Từ disable tới ngăn issuance/session | Tối ưu broker/provider revoke |
| **Stale identity registrations** | Workload đã retire nhưng trust còn | Reconcile/decommission |
| **Provider calls without operation ref** | API call không nối được operation | Sửa audit correlation |
| **Overprivileged workload roles** | Effective permissions vượt capability | Role redesign |
| **Developer setup time** | Thời gian để workload gọi dependency | Cải thiện template/docs |

Không tối ưu federation adoption bằng cách tạo trust policy quá rộng. Một workload chỉ được tính là migrated khi static credential đã bị revoke và effective permission/trust đã được kiểm chứng.

## 29. Tình huống thực hành: database provisioner lấy cloud credential ngắn hạn

Một IDP chạy trên Kubernetes có adapter `db-provisioner`. Adapter cần tạo managed database trong billing staging, bật encryption/backup và gắn private endpoint. Trước đây adapter dùng access key dài hạn trong Kubernetes Secret.

### Thiết kế đề xuất

1. Tạo Kubernetes ServiceAccount riêng cho db-provisioner trong namespace platform.
2. Cấu hình projected service account token với audience credential broker và expiration ngắn.
3. Broker trust đúng cluster issuer, namespace, service account subject và token audience.
4. Worker claim operation từ trusted store; target account/project và resource được resolve server-side.
5. Policy kiểm tra requester, capability, approval, plan digest, tenant và operation state.
6. Broker map capability/environment sang execution profile staging; không nhận role từ request.
7. STS cấp credential ngắn hạn chỉ cho actions cần để create/configure database theo provider support.
8. Adapter gọi provider và ghi operation/session correlation.
9. Observer verify encryption, backup, private endpoint và Ready conditions.
10. Runtime invoice-api nhận workload identity riêng và access binding tới database/schema; không dùng provisioner role.
11. Khi job hoàn tất, credential hết hạn; worker không lưu provider key.
12. Khi adapter bị compromise, disable trust/renewal, quarantine workload, revoke session nếu hỗ trợ và rotate legacy key.

### Câu hỏi

1. Token projected chứng minh điều gì và không chứng minh điều gì?
2. Vì sao audience phải là credential broker?
3. Trust policy cần ràng namespace/service account/cluster nào?
4. Permission policy của staging role nên giới hạn actions/resources ra sao?
5. Điều gì ngăn adapter chọn production account hoặc role?
6. Nếu token bị đánh cắp trước khi hết hạn, còn những lớp bảo vệ nào?
7. Nếu STS session không revoke tức thì được, residual risk được quản lý thế nào?
8. Vì sao runtime invoice-api cần identity khác provisioner?
9. Khi operation bị cancel sau credential issuance, broker/worker xử lý ra sao?
10. Audit cần nối human requester, workload subject, operation và provider session thế nào?

### Hướng phân tích

Projected token xác thực Kubernetes workload subject theo issuer và audience; nó không tự cấp cloud permission. Broker kiểm tra token, operation và grant, rồi chọn role mapping từ server-side registry. Trust policy giới hạn workload nào được assume; permission policy giới hạn API actions/resource. TTL ngắn giảm cửa sổ lạm dụng nhưng không thay revocation, isolation hoặc least privilege. Runtime app có identity/data binding riêng. Audit lưu subject/actor, operation ID, role session reference, target và observed outcome, không lưu raw token.

## 30. Checklist nghiệm thu: workload identity và credential ngắn hạn

- [ ] Mỗi workload có stable identity, owner/team, trust domain và capability mapping.
- [ ] Human, platform service, adapter, runtime, CI, GitOps và recovery principals được phân biệt.
- [ ] Authentication, authorization, credential và attestation được tách rõ.
- [ ] Federation issuer/trust anchor được cấu hình server-side và xác minh chữ ký.
- [ ] OIDC issuer, subject, audience, expiry và relevant claims được validate.
- [ ] Subject patterns không wildcard quá rộng; CI trust kiểm tra repo/ref/environment/event.
- [ ] Kubernetes dùng projected short-lived ServiceAccount tokens khi phù hợp; tránh legacy long-lived token Secrets.
- [ ] ServiceAccount, Kubernetes RBAC và cloud IAM được review như các lớp riêng.
- [ ] STS trust policy tách khỏi permission policy và session scope.
- [ ] SPIFFE/SPIRE hoặc mTLS dùng trust bundle, SVID lifecycle và authorization rõ ràng.
- [ ] Credential broker xác thực workload, operation, grant, tenant, target, plan và policy.
- [ ] Execution profile được resolve server-side; caller không chọn arbitrary role/account.
- [ ] Credential có audience, action/resource scope, TTL và operation/session correlation phù hợp.
- [ ] Renewal revalidate workload, operation, grant và policy.
- [ ] Credential được cấp sát thời điểm execute; queue không chứa bearer token.
- [ ] Credential không nằm trong source, image, logs, command-line hoặc artifact.
- [ ] Runtime identity không kế thừa provisioning role; provisioner không mặc nhiên đọc application data.
- [ ] Secretless/dynamic credentials được ưu tiên; legacy secrets có owner, scope, rotation và deadline.
- [ ] Rotation có overlap, reload, verify và retire old key/certificate.
- [ ] Revocation ngăn issuance/renewal mới và xử lý active sessions theo provider support.
- [ ] Token/session không revoke tức thì có residual TTL, owner và mitigation.
- [ ] Multi-tenant/environment mapping được kiểm tra ở broker và provider boundary.
- [ ] Broker/IdP outage không fallback im lặng sang global admin.
- [ ] Break-glass có incident, approval, scope, TTL và audit riêng.
- [ ] Threat model bao gồm token theft, replay, audience confusion, issuer compromise và node compromise.
- [ ] Tests bao gồm invalid issuer/signature/audience/subject, expired token, wrong tenant và role widening.
- [ ] Tests xác minh không có provider side effect khi identity/grant invalid.
- [ ] Audit nối workload, issuer, operation, human requester, credential profile, provider session và outcome.
- [ ] Metrics theo dõi federation adoption, static keys, TTL, issuance/renewal, stale trust và revocation latency.
- [ ] Có runbook compromise, signing-key rotation, broker outage và workload decommission.
- [ ] Template/golden path mặc định tạo workload identity phù hợp và tài liệu local development.

### Kết luận

**Quản lý danh tính workload và thông tin xác thực ngắn hạn khi phù hợp** giúp IDP cấp quyền cho service, adapter, runner và controller mà không phụ thuộc vào khóa quản trị dài hạn được sao chép giữa các môi trường. Workload identity xác minh thành phần đang gọi; federation đổi bằng chứng đó thành credential tạm thời; authorization policy quyết định action và resource thực tế được phép.

Một thiết kế vững chắc kết hợp **stable workload identity, trust domain hẹp, OIDC/SPIFFE attestation, audience và subject validation, credential broker, STS/session ngắn hạn, operation-bound scope, runtime/provisioner separation, rotation/revocation, effective-permission tests và audit correlation**. Khi credential được cấp sát thời điểm thực thi, giới hạn theo capability/tenant và tự hết hạn, nền tảng giảm rủi ro lộ khóa, thu hẹp blast radius và giúp developer sử dụng dịch vụ nội bộ qua golden paths an toàn, dễ vận hành.





