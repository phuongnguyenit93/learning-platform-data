# Lập báo cáo bằng chứng, quyền còn dư và kế hoạch cải tiến

Trong module **DEVSECOPS_PIPELINE_SECURITY**, bảo vệ pipeline CI/CD cần được chứng minh bằng dữ liệu có thể kiểm tra. Một workflow được cấu hình read-only, một runner được đánh dấu ephemeral hoặc một role được mô tả là least privilege chưa đủ để kết luận hệ thống an toàn. Cần xác minh quyền hiệu lực ở control plane và hệ thống đích, kiểm tra token/session còn tồn tại, xác định artifact nào được tạo từ source nào, rồi liên kết các quyết định đó với log và approval.

Bài thực hành này hướng dẫn tổng hợp bằng chứng sau một đợt đánh giá pipeline, phát hiện quyền còn dư (residual permissions/access), đánh giá rủi ro và lập kế hoạch cải tiến có owner, thời hạn cùng tiêu chí xác minh. Sản phẩm cuối là một báo cáo có thể dùng trong security review, audit, release readiness hoặc buổi cải tiến sau incident.

Phạm vi bao gồm source repository, workflow definition, runner/executor, dependency/toolchain, secret và workload identity, cache, artifact/provenance, security gate, registry và deployment. Báo cáo phải cho biết bằng chứng nào đã thu thập, bằng chứng nào còn thiếu, quyền nào vẫn hoạt động và hành động nào cần hoàn tất trước khi release tiếp theo.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

1. Xác định phạm vi đánh giá và các trust boundary của pipeline.
2. Thu thập evidence từ CI control plane, runner, IAM, secret manager, registry và deployment target.
3. Liên kết source commit, workflow revision, run ID, runner identity, artifact digest và deployment event.
4. Phân biệt cấu hình khai báo với quyền hiệu lực và quyền tồn dư.
5. Phát hiện credential, token, session, role, app installation, runner registration và integration không còn cần thiết.
6. Đánh giá mức rủi ro theo exposure, privilege, blast radius và khả năng khai thác.
7. Viết finding có evidence, impact, nguyên nhân và remediation rõ ràng.
8. Xây dựng kế hoạch cải tiến theo ưu tiên, owner, deadline, dependency và tiêu chí đóng.
9. Xác minh lại remediation bằng positive/negative test và evidence mới.
10. Trình bày kết quả mà không làm lộ secret, private key hoặc dữ liệu nhạy cảm.

## 2. Kịch bản thực hành

Một tổ chức chuẩn bị đánh giá quy trình build và release của service thanh toán thử nghiệm. Pipeline đã có các control như branch protection, SCA scan, runner riêng và OIDC. Tuy nhiên, nhóm chưa biết các quyền cũ đã được thu hồi hết chưa, cache có trust boundary đúng không, ai có thể thay đổi workflow và artifact đã deploy có provenance đầy đủ hay không.

Một số dấu hiệu được đưa ra để điều tra:

- Một service account từng dùng trong release cũ vẫn tồn tại trong cloud IAM.
- Một runner pool đã chuyển mục đích nhưng registration token và network rule chưa được rà soát.
- Một repository app có quyền write trên nhiều repository hơn nhu cầu hiện tại.
- Một credential cũ có thể vẫn còn hiệu lực trong session hoặc job chưa kết thúc.
- Cache namespace được dùng bởi nhiều workflow có mức tin cậy khác nhau.
- Một deployment record chỉ ghi tag image, không lưu digest và source commit.
- Một số approval nằm trong ticket nhưng không liên kết với artifact được phát hành.

Đây là tình huống mô phỏng. Người học cần thu thập evidence từ môi trường lab hoặc bộ dữ liệu giả lập, không được tự điền kết quả chưa xác minh thành PASS.

### Mô hình evidence cần xây dựng

~~~mermaid
flowchart TD
    A["Source commit and review"] --> B["Workflow revision and run"]
    B --> C["Runner and workload identity"]
    C --> D["Build inputs and dependencies"]
    D --> E["Artifact digest and provenance"]
    E --> F["Security gate and approval"]
    F --> G["Registry publication"]
    G --> H["Deployment event and target"]
    I["IAM, secrets, tokens, sessions"] --> C
    I --> G
    I --> H
    J["Audit logs and policy decisions"] --> K["Evidence register"]
    A --> K
    B --> K
    C --> K
    D --> K
    E --> K
    F --> K
    G --> K
    H --> K
    K --> L["Residual access analysis"]
    L --> M["Risk-ranked improvement plan"]
~~~

Sơ đồ mô tả chuỗi bằng chứng từ source tới deployment. IAM, secret và session có thể tác động nhiều bước nên phải được đối chiếu xuyên suốt. Evidence register là nơi liên kết các bản ghi bằng ID, digest và timestamp; báo cáo không chỉ là tập hợp ảnh chụp màn hình rời rạc.

## 3. Chuẩn bị và xác định phạm vi

Chọn một service/repository lab và xác định ranh giới đánh giá trước khi thu thập dữ liệu.

Ghi lại:

- Service, repository ID, project ID và owner.
- CI platform, organization/group, runner pool và registry.
- Protected branch/tag và environment cần đánh giá.
- Workflow/job có quyền build, scan, sign, publish hoặc deploy.
- Cloud account/project/subscription và Kubernetes cluster/namespace liên quan.
- Secret manager, OIDC provider, KMS/signing service và identity authority.
- Kho audit log, retention policy và người được phép truy cập evidence.
- Thời gian đánh giá, time zone và khoảng dữ liệu cần truy vấn.

### Phạm vi không được bỏ sót

Không chỉ kiểm tra pipeline chạy thường xuyên. Hãy tìm scheduled workflow, manual dispatch, reusable workflow, child/downstream pipeline, emergency job, release tag, deployment hook và integration do bot/app thực hiện. Quyền tồn dư thường nằm trong đường chạy ít được dùng.

Nếu không có quyền truy cập một hệ thống, ghi rõ nguồn bị thiếu và ảnh hưởng tới kết luận. Không suy ra “không có quyền” từ việc không nhìn thấy cấu hình.

## 4. W1 — Lập danh mục control và câu hỏi kiểm chứng

Trước khi lấy evidence, lập danh mục control cần kiểm tra. Mỗi control phải có câu hỏi, nguồn authoritative, expected result và cách xác minh.

| Miền | Câu hỏi kiểm chứng | Nguồn evidence chính |
|---|---|---|
| Source/review | Ai có thể sửa source, workflow, branch rule hoặc bypass review? | Source control audit, branch rules, CODEOWNERS |
| Workflow | Trigger, permission và reusable workflow nào đang hoạt động? | Workflow definition, run metadata, platform API |
| Runner | Runner nào nhận job, có ephemeral không, quyền host là gì? | Runner inventory, image digest, host/IAM config |
| Dependency | Build dùng package/version/digest nào? | Lockfile, SBOM, scanner, registry metadata |
| Secret | Job nào có thể đọc secret và secret nào còn tồn tại? | Secret manager ACL/audit, CI variables, access logs |
| Identity | OIDC trust, service account, role và session còn hiệu lực nào? | IAM, identity provider, token/session audit |
| Cache | Ai có thể ghi/đọc cache và cache có qua trust domain không? | Cache config, writer/reader logs, key metadata |
| Artifact | Artifact digest có gắn với source và builder không? | Registry, provenance, signature, SBOM |
| Gate | Gate có fail-closed và approval gắn với đối tượng cụ thể không? | Policy decision, scan result, approval event |
| Deployment | Ai deploy artifact nào tới target nào? | Deployment audit, release record, cluster/cloud logs |

Đặt trạng thái cho từng control:

- **PASS:** evidence đầy đủ và xác minh đáp ứng yêu cầu.
- **FAIL:** evidence chứng minh control không đáp ứng.
- **PARTIAL:** có một phần kiểm soát nhưng còn phạm vi hoặc điều kiện chưa được bao phủ.
- **UNKNOWN:** thiếu evidence hoặc không truy cập được nguồn authoritative.
- **NOT_APPLICABLE:** control không áp dụng và có lý do/approval được ghi nhận.

Không dùng UNKNOWN thay cho PASS. Không dùng NOT_APPLICABLE chỉ vì control khó triển khai.

## 5. W2 — Thu thập evidence có thể kiểm tra lại

Mỗi evidence item cần có metadata để người khác có thể tìm lại và đánh giá độc lập.

Thông tin tối thiểu:

- Evidence ID duy nhất.
- Control/finding liên quan.
- Tên nguồn và hệ thống phát hành dữ liệu.
- Resource/project/repository/identity được quan sát.
- Thời điểm thu thập và time zone.
- Người hoặc service identity thực hiện truy vấn.
- Query/API endpoint/report type và bộ lọc đã dùng.
- Version/snapshot hoặc run ID của dữ liệu.
- Digest/checksum của file evidence nếu phù hợp.
- Classification, nơi lưu và retention.
- Giới hạn, giả định hoặc dữ liệu bị che.

Ví dụ evidence register:

| Evidence ID | Nguồn | Đối tượng | Thời điểm | Nội dung | Integrity/reference |
|---|---|---|---|---|---|
| EV-001 | Source control audit | repo-184 | UTC timestamp | Branch rule và approval event | Audit event ID |
| EV-002 | CI platform | release workflow | UTC timestamp | Workflow revision/run ID/permissions | Run URL + workflow SHA |
| EV-003 | Runner inventory | trusted-build pool | UTC timestamp | Runner image, labels, lifecycle | Image digest |
| EV-004 | Cloud IAM | release identity | UTC timestamp | Role trust và effective actions | Policy version/digest |
| EV-005 | Registry | service image | UTC timestamp | Artifact digest và signature | OCI digest |
| EV-006 | Deployment platform | production target | UTC timestamp | Deployed digest và actor | Deployment event ID |

Các giá trị trong bảng là ví dụ cấu trúc, không phải kết quả thực tế.

### Ưu tiên nguồn authoritative

- Lấy permission từ IAM/control plane, không chỉ đọc workflow YAML.
- Lấy token/session status từ identity provider hoặc resource server.
- Lấy artifact digest từ registry, không chỉ dựa vào tên file.
- Lấy runner registration và image metadata từ runner manager/host inventory.
- Lấy approval event từ hệ thống approval, không chỉ từ comment hoặc ticket.
- Lấy deployment digest từ target/runtime, không chỉ từ release note.

Ảnh chụp màn hình có thể hỗ trợ giải thích nhưng nên đi kèm export/API response có ID, timestamp và context. Tránh lưu ảnh có thể lộ secret hoặc dữ liệu cá nhân.

## 6. W3 — Nối chuỗi source, workflow, build và deployment

Mục tiêu là trả lời được câu hỏi: “Artifact đang chạy ở môi trường đích được tạo từ source và workflow nào, bởi identity nào, qua những gate nào?”

Thu thập các định danh:

- Repository/project ID.
- Source commit SHA và protected ref.
- Pull request/merge request ID, reviewer và merge event.
- Workflow ID, workflow revision/digest và run ID.
- Job ID, runner ID/pool và runner image digest.
- Builder identity, OIDC subject/audience và session/request ID.
- Dependency lock digest và SBOM reference.
- Artifact name cùng immutable digest.
- Provenance/attestation subject và signer identity.
- Scan/gate result, policy version và approval event ID.
- Registry repository/tag và push event.
- Deployment ID, target environment, workload revision và runtime digest.

Không nối chuỗi chỉ bằng tên service hoặc tag mutable. Dùng ID ổn định, commit SHA, digest và event reference. Nếu một mắt xích thiếu, ghi chính xác đoạn đứt.

### Ma trận truy vết

| Bước | ID cần có | Evidence mong đợi | Kết quả |
|---|---|---|---|
| Source | repo ID, commit SHA, PR/MR ID | Review, merge, protected ref |  |
| Workflow | workflow revision, run ID | Trigger, permission, job graph |  |
| Runner | runner ID, image digest | Isolation, cleanup, host role |  |
| Build inputs | lock digest, toolchain version | SBOM, dependency scan |  |
| Artifact | digest, provenance subject | Signature, builder/source claims |  |
| Gate | policy version, decision ID | Scan result, exception/approval |  |
| Publish | registry event, identity | Target namespace, push digest |  |
| Deploy | deployment ID, target, digest | Approval, runtime state, actor |  |

Nếu deployed digest khác published digest hoặc digest trong provenance, tạo finding có mức ưu tiên cao và điều tra trước khi tiếp tục release.

## 7. W4 — Phân biệt quyền khai báo, quyền hiệu lực và quyền còn dư

Ba khái niệm cần được tách rõ:

- **Declared permission:** quyền được mô tả trong workflow, manifest, role definition hoặc cấu hình.
- **Effective permission:** quyền mà identity thực sự có thể dùng sau khi tính inheritance, group membership, trust policy, resource policy, token scope và quyền ở hệ thống đích.
- **Residual access:** quyền, credential, session, trust relationship hoặc đường truy cập vẫn còn sau khi nhu cầu đã kết thúc hoặc thành phần đã thay đổi/gỡ bỏ.

Ví dụ: workflow YAML đã bỏ quyền packages:write, nhưng cloud role cũ vẫn cho phép push registry; token được cấp trước đó chưa hết hạn; một bot app vẫn có quyền write; runner host còn service account credential. Đây là quyền tồn dư dù cấu hình workflow hiện tại trông đã thu hẹp.

### Phân loại residual access

| Loại | Ví dụ | Cần xác minh |
|---|---|---|
| Identity/role | Service account cũ, cloud role, IAM binding | Principal, trust, actions, resource scope |
| Credential | PAT, deploy key, API key, certificate | Expiry, rotation, revoke status, last used |
| Session/token | OIDC token, STS session, CI job token | Issuer, audience, subject, expiry, revocation |
| App integration | GitHub App, GitLab integration, Jenkins credential | Installation scope, permission, webhook |
| Runner access | Registration token, host role, SSH key, socket | Runner state, host credential, network |
| Registry access | Robot account, push token, delete permission | Namespace, write/delete/admin, last used |
| Deployment access | Kubeconfig, service account, cloud deploy role | Cluster, namespace, resource/action |
| Network path | Firewall, egress rule, private endpoint | Source, destination, protocol, owner |
| Cache/artifact | Shared cache writer, artifact overwrite/delete | Trust domain, immutability, retention |
| Governance bypass | Admin bypass, protected branch exception | Actor, approval, scope, expiry |

### Đánh giá effective permission

Với mỗi principal, xác định:

1. Principal identity và nguồn tạo.
2. Role/group/policy được gán trực tiếp.
3. Quyền kế thừa từ organization, project, folder hoặc group.
4. Resource policy bổ sung quyền hoặc deny.
5. Token/credential nào cho phép sử dụng quyền.
6. Session đang hoạt động và thời hạn.
7. Những job/workflow có thể lấy identity đó.
8. Lần sử dụng gần nhất và owner nghiệp vụ.
9. Resource/action thực tế mà principal có thể truy cập.
10. Lý do quyền còn cần thiết hoặc bằng chứng nó đã lỗi thời.

Không chỉ dùng last-used để quyết định xóa. Một role ít dùng có thể là break-glass hợp lệ; cần owner, approval, alert và điều kiện kích hoạt rõ ràng. Ngược lại, role không có lần dùng gần đây nhưng vẫn có thể bị chiếm dụng vẫn là rủi ro.

## 8. W5 — Kiểm kê quyền còn dư theo từng miền

### Source control và CI platform

Kiểm tra:

- User, bot, app installation, deploy key và personal access token.
- Repository/group/org permission và quyền kế thừa.
- Branch protection bypass, admin override và CODEOWNERS.
- Quyền sửa workflow, reusable workflow, runner group và secret.
- Webhook, app callback, trigger token và downstream pipeline.
- Manual dispatch, scheduled workflow và job cũ không còn owner.
- Jenkins controller admin, Replay, Configure, Script Approval và credential manager.

### Runner và build environment

Kiểm tra:

- Runner registration token, runner identity và service account.
- Host role, instance profile, metadata access và mounted credential.
- SSH key, container socket, privileged mode, hostPath và shared volume.
- Runner pool/label được repository hoặc workflow nào sử dụng.
- Runner persistent còn workspace, process, cache hoặc credential không.
- Network route/egress rule còn mở sau khi runner pool đổi mục đích.
- Image cũ/deprecated còn được phép khởi tạo không.

### Secret, identity và cloud

Kiểm tra:

- Secret ACL, CI variable, environment secret và secret replication.
- PAT/API key/deploy key/certificate còn hiệu lực.
- OIDC trust policy, issuer, audience, subject và branch/environment condition.
- IAM role, service account, group membership và resource policy.
- STS/cloud session, workload token và session duration.
- KMS/signing key grant, signer identity, certificate và trust store.
- Rotation schedule, revoke event và audit log.

### Registry, cache và deployment

Kiểm tra:

- Robot account, package token và quyền pull/push/overwrite/delete.
- Tag mutable, artifact retention, quarantine và immutable release policy.
- Cache writer/reader, namespace, key prefix và cross-project restore.
- Deployment service account, kubeconfig, namespace role và cluster-admin binding.
- Environment approval, deployment freeze và break-glass.
- Webhook/deploy connector, GitOps bot và controller credential.
- Artifact đang chạy, digest thực tế và provenance reference.

## 9. W6 — Thực hiện truy vấn và kiểm tra an toàn

Dùng API/export hoặc giao diện quản trị read-only để lập inventory. Không thử truy cập resource ngoài phạm vi hoặc dùng credential của người khác.

Một quy trình thu thập:

1. Export danh sách principal, role và permission từ CI platform.
2. Export app installations, deploy keys, tokens và runner registrations.
3. Export IAM role/trust policy, service account và active session metadata.
4. Export secret metadata/ACL/last-used; không export secret value.
5. Export registry robot account, repository permission và artifact digest.
6. Export runner inventory, image digest, labels, state và host identity.
7. Export deployment identity, target binding và recent deployment events.
8. So sánh với component inventory, owner map và release architecture.
9. Đánh dấu principal không có owner, scope rộng hoặc không có lý do hiện hành.
10. Xác nhận các nghi vấn bằng nguồn authoritative thứ hai trước khi tạo finding.

Nếu chỉ có quyền đọc một phần dữ liệu, ghi lại limitation và owner cần hỗ trợ. Không dùng lệnh revoke/delete trong giai đoạn thu thập evidence.

### Ví dụ truy vấn giả lập

~~~text
QUERY: list-principals --scope service-payment
FILTER: enabled=true
FIELDS: principal_id, type, owner, role_ids, created_at, last_used_at

QUERY: list-active-sessions --principal release-bot
FIELDS: session_id, issuer, audience, subject, issued_at, expires_at

QUERY: list-registry-grants --repository service-payment
FIELDS: principal_id, actions, resource_scope, policy_version

QUERY: list-runners --group trusted-build
FIELDS: runner_id, state, image_digest, labels, service_identity
~~~

Đây là cú pháp minh họa, không phải lệnh của một vendor. Dùng API/CLI chính thức của nền tảng và chỉ truy vấn scope được phê duyệt.

## 10. W7 — Phân tích quyền còn dư và mức độ rủi ro

Một residual permission trở thành finding khi có bằng chứng cho thấy quyền còn tồn tại, không còn được yêu cầu hoặc vượt quá nhu cầu đã duyệt, và có tác động bảo mật đáng kể.

Đánh giá theo các chiều:

- **Privilege:** read, write, delete, admin, signing, deploy hoặc policy bypass.
- **Exposure:** public trigger, contributor không tin cậy, runner dùng chung, network reachable.
- **Blast radius:** số repository, service, environment, tenant và artifact bị ảnh hưởng.
- **Credential lifetime:** token dài hạn, session tồn tại, rotation/revocation khó.
- **Exploitability:** khả năng lấy identity, điều kiện khai thác và guardrail hiện tại.
- **Data sensitivity:** source private, secret, dữ liệu khách hàng, signing material.
- **Detectability:** audit, alert, log integrity và khả năng truy vết.
- **Persistence:** quyền có thể tồn tại sau job, sau retirement hoặc qua integration khác.

Dùng ma trận risk method đã được tổ chức phê duyệt. Nếu chưa có, ghi rõ thang đánh giá tạm thời và giả định; không trình bày điểm số tự đặt như một chuẩn ngành.

| Mức ưu tiên | Dấu hiệu tham khảo | Hành động |
|---|---|---|
| Critical | Đường truy cập không được phép tới production/signing/policy control hoặc credential có dấu hiệu bị lạm dụng | Cô lập/thu hồi theo incident process, xác minh ảnh hưởng ngay |
| High | Quyền write/admin rộng, token dài hạn, trust policy mở hoặc runner untrusted có thể lấy identity đặc quyền | Lập remediation khẩn, đặt release guard nếu cần |
| Medium | Quyền thừa có scope hạn chế, owner hoặc review chưa rõ, audit coverage thiếu một phần | Khắc phục theo sprint có deadline và retest |
| Low | Metadata/owner/retention chưa đầy đủ, chưa thấy đường truy cập thực tế | Cải tiến inventory và governance theo kế hoạch |

Mức cuối cùng phụ thuộc bối cảnh. Ví dụ, quyền read-only trên repository public khác quyền read trên private source có secret/config; role có thể deploy staging khác role có thể deploy production.

## 11. W8 — Viết finding có thể hành động

Một finding tốt cần trả lời:

- **Title:** vấn đề cụ thể và phạm vi.
- **Condition:** điều gì đang xảy ra, principal/resource nào liên quan.
- **Evidence:** nguồn, timestamp, ID, digest và đoạn dữ liệu hỗ trợ.
- **Expected state:** control/baseline yêu cầu điều gì.
- **Impact:** nếu bị khai thác hoặc tiếp tục tồn tại sẽ gây ra điều gì.
- **Cause:** nguyên nhân gốc, ví dụ migration thiếu revoke step hoặc owner change không cập nhật IAM.
- **Recommendation:** thay đổi kỹ thuật/quy trình cần thực hiện.
- **Owner:** nhóm/cá nhân chịu trách nhiệm.
- **Due date:** thời hạn theo risk priority.
- **Verification:** test/evidence nào chứng minh đã sửa.
- **Residual risk:** rủi ro còn lại sau remediation.

### Ví dụ finding: quyền registry còn dư

~~~text
Finding ID: PIPE-RES-004
Title: Release identity retains write access to unrelated repositories
Status: OPEN
Severity: HIGH
Affected principal: workload:legacy-release
Affected resources: registry/* (organization scope)
Observed condition:
  IAM export shows packages:write across all repositories.
Expected condition:
  Identity can write only to registry/service-payment.
Evidence:
  EV-021: IAM policy export, version 18, collected 2026-12-14T09:20Z
  EV-022: release workflow inventory, run references
Impact:
  A compromised workflow could publish or overwrite packages outside its service.
Root cause:
  Role was copied from a shared release template and not narrowed after migration.
Recommendation:
  Create a service-scoped role, update OIDC trust and revoke the broad role.
Owner: team-platform-identity
Due date: 2026-12-21
Verification:
  Allowed push to service-payment succeeds; push to another namespace is denied.
  Old role and active sessions are absent from IAM inventory.
~~~

Đây là finding mẫu. Evidence ID, timestamp và principal là dữ liệu giả lập. Trong báo cáo thật, dùng ID lấy từ nguồn đã truy vấn và không đưa token/secret value vào nội dung.

## 12. W9 — Lập kế hoạch cải tiến theo ưu tiên

Kế hoạch cải tiến phải biến finding thành công việc có thể theo dõi. Một action item nên có:

- Finding ID và control liên quan.
- Kết quả cần đạt và phạm vi resource.
- Owner chịu trách nhiệm.
- Người review/approver nếu thay đổi có rủi ro.
- Due date và mức ưu tiên.
- Dependency hoặc change window.
- Rollback/contingency.
- Evidence cần tạo sau thay đổi.
- Positive test và negative test.
- Điều kiện đóng và người xác nhận.

### Mẫu action plan

| ID | Finding | Hành động | Owner | Ưu tiên | Hạn | Tiêu chí đóng |
|---|---|---|---|---|---|---|
| ACT-01 | PIPE-RES-004 | Thu hẹp registry role theo service | Platform/IAM | High |  | Allow đúng namespace, deny namespace khác |
| ACT-02 | Runner access | Revoke runner registration cũ và xóa host role | CI Platform | High |  | Runner cũ không nhận job/không có session |
| ACT-03 | Secret lifecycle | Rotate/revoke credential không còn owner | Secret Ops | High |  | Metadata cho thấy revoked, consumer mới pass |
| ACT-04 | Cache boundary | Tách cache namespace theo trust domain | Build Engineering | Medium |  | Negative test không restore cache PR |
| ACT-05 | Deployment evidence | Gắn digest/provenance vào deployment record | Release Engineering | Medium |  | Có thể truy vết source tới runtime digest |
| ACT-06 | Audit gap | Bổ sung log identity issuance và approval | Security Operations | Medium |  | Event có correlation ID và retention đạt |

Điền deadline theo risk policy và năng lực thực tế. Không gán owner chung chung như “DevOps” nếu không có team chịu trách nhiệm rõ.

## 13. Thứ tự remediation khi có quyền tồn dư

Thứ tự cụ thể phụ thuộc incident/change plan, nhưng thường cần:

1. Xác định principal, resource, token/session và consumer bị ảnh hưởng.
2. Nếu có dấu hiệu compromise, kích hoạt incident response và cô lập đường truy cập.
3. Tạo role/identity mới có scope đúng nếu service vẫn cần hoạt động.
4. Chuyển consumer sang identity mới và kiểm tra positive path.
5. Thu hồi quyền cũ ở nguồn authority.
6. Revoke token/key/certificate và xử lý active session nếu nền tảng hỗ trợ.
7. Xóa app installation, webhook, runner registration hoặc network rule không còn cần.
8. Kiểm tra cache/artifact/secret copy và log theo retention policy.
9. Chạy negative test để chứng minh principal cũ hoặc scope ngoài bị từ chối.
10. Lưu evidence sau thay đổi và cập nhật inventory.

Không thu hồi một identity đang phục vụ production nếu chưa xác định dependency và phương án an toàn, trừ khi incident policy yêu cầu cô lập khẩn cấp. Trong trường hợp cần chuyển đổi, chuẩn bị role thay thế và change window; không để quyền rộng cũ và mới cùng tồn tại vô thời hạn.

## 14. Xác minh remediation bằng negative test

Một ticket không được đóng chỉ vì cấu hình đã được sửa. Cần chứng minh quyền thực tế thay đổi.

| Remediation | Positive test | Negative test |
|---|---|---|
| Thu hẹp registry role | Publish vào repository được phép | Publish vào repository khác bị deny |
| Thu hồi PAT/API key | Consumer dùng identity mới hoạt động | Credential cũ bị từ chối |
| Thu hồi OIDC trust | Workflow protected hợp lệ lấy đúng role | PR/fork/ref sai không lấy được token |
| Gỡ runner cũ | Runner mới nhận job đúng pool | Runner cũ không đăng ký/nhận job |
| Tách cache | Trusted build đọc cache trusted | Cache do PR ghi không được restore |
| Bảo vệ workflow | Change đã review được merge | Change thiếu approval bị chặn |
| Gắn provenance | Artifact đúng digest được verify | Digest/source/workflow sai bị reject |
| Thu hẹp deploy role | Deploy tới namespace được phép | Deploy namespace khác bị deny |

Ghi lại principal, resource, timestamp, request ID, policy version và kết quả. Nếu negative test không thể chạy an toàn trên production, dùng sandbox có policy tương đương và xác nhận cấu hình production đã được đối chiếu.

## 15. W10 — Tổng hợp báo cáo bằng chứng

Báo cáo cần giúp người đọc hiểu phạm vi, kết luận, evidence, rủi ro và quyết định tiếp theo. Một cấu trúc gợi ý:

1. Executive summary.
2. Mục tiêu, phạm vi, thời gian và giới hạn.
3. Kiến trúc/trust boundary đã đánh giá.
4. Phương pháp và nguồn evidence.
5. Control status theo miền.
6. Chuỗi truy vết source-to-deploy.
7. Residual permission/access inventory.
8. Findings và risk rating.
9. Kế hoạch remediation.
10. Kết quả retest và evidence sau sửa.
11. Residual risk, exception và quyết định chấp nhận.
12. Phụ lục evidence register và thuật ngữ.

### Mẫu executive summary

~~~text
Service:
Assessment window:
Repositories/projects:
Environments:
Assessment owner:
Overall status: PASS / PASS WITH ACTIONS / NOT READY / UNKNOWN

Controls assessed:
  PASS:
  FAIL:
  PARTIAL:
  UNKNOWN:
  NOT_APPLICABLE:

Top risks:
  1.
  2.
  3.

Residual access requiring action:
  - Principal/resource:
  - Effective permission:
  - Owner:
  - Target date:

Release recommendation:
  - Decision:
  - Conditions:
  - Approver:
  - Review date:
~~~

Không đưa kết luận overall PASS nếu còn UNKNOWN ở control trọng yếu như publish identity, artifact provenance hoặc production deployment. Nếu tổ chức chấp nhận một rủi ro còn lại, ghi rõ người có thẩm quyền, phạm vi, expiry và evidence của quyết định.

## 16. Mẫu evidence register có schema

Một evidence register có thể được quản lý dưới dạng YAML/JSON để hỗ trợ kiểm tra tự động.

~~~yaml
apiVersion: security.example.internal/v1
kind: PipelineAssessment
metadata:
  assessmentId: ASMT-2026-0018
  service: service-payment
  collectedAt: "2026-12-14T09:20:00Z"
spec:
  scope:
    repositoryId: repo-184
    environments:
      - staging
      - production
  evidence:
    - id: EV-021
      control: IAM-LEAST-PRIVILEGE
      source: cloud-iam-export
      resource: workload:legacy-release
      collectedAt: "2026-12-14T09:20:00Z"
      reference: evidence/EV-021.json
      sha256: "<EVIDENCE_FILE_DIGEST>"
      classification: INTERNAL
    - id: EV-022
      control: CI-WORKFLOW-TRUST
      source: ci-platform-audit
      resource: trusted-release
      collectedAt: "2026-12-14T09:25:00Z"
      reference: evidence/EV-022.json
      sha256: "<EVIDENCE_FILE_DIGEST>"
      classification: INTERNAL
  findings:
    - id: PIPE-RES-004
      status: OPEN
      severity: HIGH
      evidence:
        - EV-021
        - EV-022
      owner: team-platform-identity
      dueDate: "2026-12-21"
~~~

Đây là schema minh họa, cần được điều chỉnh theo hệ thống quản trị thực tế. File evidence phải được bảo vệ integrity, reference phải trỏ tới nơi lưu có kiểm soát và digest phải được tính từ nội dung thực tế. Không nhúng credential, token, private key hoặc secret value.

## 17. Bảo vệ evidence và xử lý dữ liệu nhạy cảm

Evidence có thể chứa repository URL private, username, IP, resource ID, source fragment, vulnerability detail hoặc metadata về identity. Phân loại trước khi chia sẻ.

Nguyên tắc:

- Không thu thập secret value nếu chỉ cần metadata, ACL hoặc access event.
- Redact token, authorization header, private key, password và cookie trước khi lưu.
- Hạn chế evidence chứa source code hoặc dữ liệu khách hàng.
- Dùng kho lưu trữ có access control, encryption và audit.
- Tạo digest cho evidence file và lưu metadata riêng.
- Bảo toàn bản gốc khi cần điều tra; tạo bản redact để chia sẻ.
- Giới hạn quyền sửa/xóa evidence sau khi phát hành báo cáo.
- Tuân thủ retention và legal hold của tổ chức.
- Không gửi evidence nhạy cảm qua ticket/chat công khai.

Nếu phát hiện secret đã xuất hiện trong log, coi đó là incident/credential exposure: hạn chế truy cập log, xác định secret owner, revoke/rotate và lưu evidence an toàn. Chỉ redact bản sao không thay thế thu hồi credential.

## 18. GitHub Actions: evidence và residual access

Trong GitHub Actions, các nguồn cần kiểm tra gồm:

- Workflow run metadata, event/actor/ref, commit SHA và workflow revision.
- Job permission, GITHUB_TOKEN scope và environment protection.
- Repository/org secrets metadata, app installation và deploy keys.
- Runner groups, labels, registration, host identity và network.
- OIDC token claims/trust policy ở cloud hoặc registry.
- Artifact run ID/digest, retention và download permission.
- Branch rules/rulesets, required checks, CODEOWNERS và bypass audit.

Khi kiểm tra app/token, không chỉ nhìn danh sách secret trong Settings. Xem app installation scope, token grants, deploy key, runner credential và cloud role độc lập. Một app có quyền write rộng vẫn có thể truy cập sau khi workflow không còn gọi nó.

Khi ghi report, lưu repository ID, run ID, workflow SHA, runner ID, artifact digest và approval event. Không ghi token thực tế.

## 19. GitLab CI: evidence và residual access

Với GitLab CI, kiểm tra:

- Project/group membership và inherited role.
- CI/CD variables, protected/masked status và environment scope.
- CI_JOB_TOKEN allowlist, trigger token, deploy token và access token.
- Runner registration, protected runner, tag và executor configuration.
- Protected branch/tag, merge approval và CODEOWNERS.
- OIDC ID token claims và cloud trust policy.
- Pipeline/job/artifact ID, commit SHA, environment và deployment event.
- Downstream/child pipeline và shared template/component.

Quyền group có thể được kế thừa xuống project. Vì vậy, việc xóa member khỏi project không chứng minh người đó đã mất quyền nếu vẫn là group member hoặc owner ở cấp cao hơn. Xác minh effective access ở đúng cấp authority.

## 20. Jenkins: evidence và residual access

Với Jenkins, kiểm tra:

- Controller security realm, authorization strategy và user/group membership.
- Folder/job permissions, Configure, Build, Replay và Script Approval.
- Plugin inventory, publisher, version và update center source.
- Credentials store, credential ID, scope, binding và last-used metadata nếu có.
- Agent/node identity, label, host role, workspace cleanup và cloud provisioner.
- Shared library source/revision và trusted/untrusted library configuration.
- Webhook, job token, downstream trigger và remote API credential.
- Build number, job revision, agent identity, artifact digest và deployment record.

Jenkins credential ID không cho biết credential còn được dùng ở nơi nào. Tìm reference trong job/folder/shared library và xác minh access log trước khi retire. Với credential không có metadata last-used đáng tin, owner phải xác nhận dependency trước khi thu hồi.

## 21. W11 — Xây dựng roadmap cải tiến

Chia roadmap thành các nhóm:

- **Immediate containment:** revoke/cô lập đường truy cập có dấu hiệu bị lạm dụng hoặc có blast radius nghiêm trọng.
- **Before next release:** khắc phục control ảnh hưởng trực tiếp tới source trust, publish identity, artifact provenance, gate và deployment approval.
- **Near-term hardening:** thu hẹp role, tách runner/cache, chuẩn hóa audit và owner.
- **Structural improvement:** policy-as-code, central inventory, automated drift detection, evidence pipeline và periodic access review.

Mỗi action item cần xác định:

1. Finding/control được xử lý.
2. Trạng thái hiện tại và trạng thái mục tiêu.
3. Owner và approver.
4. Deadline và dependency.
5. Thay đổi kỹ thuật cụ thể.
6. Rollback/contingency.
7. Positive/negative test.
8. Evidence cần lưu.
9. Người xác nhận closure.
10. Ngày review lại.

Không để roadmap chỉ có mục tiêu chung như “cải thiện bảo mật CI”. Viết hành động có thể quan sát, ví dụ “thay role registry wildcard bằng role chỉ ghi namespace service-payment và xác minh push ngoài namespace bị deny”.

## 22. Theo dõi tiến độ và quản lý ngoại lệ

Action item trễ hạn phải có trạng thái và quyết định:

- **OPEN:** chưa bắt đầu.
- **IN_PROGRESS:** đang thực hiện, có owner và cập nhật.
- **BLOCKED:** có dependency hoặc vấn đề cụ thể.
- **READY_FOR_RETEST:** đã sửa, chờ xác minh.
- **CLOSED:** retest đạt và evidence được lưu.
- **RISK_ACCEPTED:** có quyết định chấp nhận rủi ro hợp lệ, scope và expiry.

Không đóng finding khi chỉ có ticket complete hoặc PR merged. Nếu control chưa khôi phục, finding vẫn mở hoặc chuyển sang risk accepted với approval, expiry và compensating controls. Gia hạn phải được đánh giá lại; không tự động gia hạn.

## 23. Metrics đo hiệu quả cải tiến

Theo dõi:

- Tỷ lệ control có evidence authoritative và còn trong thời hạn.
- Tỷ lệ chuỗi source-to-deploy truy vết được đầy đủ.
- Số principal không có owner hoặc có permission rộng hơn baseline.
- Số credential/token/session tồn dư sau migration/retirement.
- Tỷ lệ role có scope theo service/environment.
- Tỷ lệ runner ephemeral có teardown evidence.
- Tỷ lệ artifact release có digest, SBOM và provenance hợp lệ.
- Tỷ lệ deployment gắn với digest và approval event.
- Số finding Critical/High còn mở và tuổi finding.
- Tỷ lệ remediation pass negative test lần đầu.
- Số exception hết hạn nhưng vẫn được tham chiếu.
- Thời gian từ phát hiện residual access tới revoke/verify.

Không tối ưu bằng cách giảm số finding ghi nhận hoặc đổi severity xuống thấp. Metrics cần phản ánh rủi ro thực tế và chất lượng evidence.

## 24. Các lỗi thường gặp khi lập báo cáo

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đính kèm ảnh chụp màn hình | Không tái hiện được query, thời điểm hoặc nguồn | Ghi event ID, API/export, timestamp và digest |
| Chỉ đọc workflow YAML | Bỏ sót quyền IAM, app, token và session | Kiểm tra effective permission tại authority |
| Dựa vào last-used để xóa role | Có thể làm hỏng break-glass hoặc job hiếm | Xác minh owner, dependency và policy |
| Dùng tag thay digest | Không biết chính xác artifact đang chạy | Ghi immutable digest và provenance |
| Không nối approval với artifact | Approval có thể áp dụng nhầm release | Gắn approval với digest, environment và run |
| Ghi PASS khi thiếu log | Che giấu vùng không thể xác minh | Đánh dấu UNKNOWN và ghi limitation |
| Finding không có owner/deadline | Không có trách nhiệm khắc phục | Owner và due date bắt buộc |
| Đóng finding khi PR đã merge | Chưa chứng minh quyền thực tế đã đổi | Retest positive/negative và lưu evidence |
| Thu hồi credential nhưng quên session | Access cũ có thể còn hiệu lực | Kiểm tra active session và revocation |
| Gửi secret trong evidence | Tạo thêm nơi rò rỉ | Redact, revoke/rotate và lưu bản gốc có kiểm soát |
| Roadmap chỉ ghi “hardening” | Không thể đo kết quả | Viết action, scope, test và closure criteria |

## 25. Tiêu chí hoàn thành bài thực hành

Bài thực hành đạt khi:

- Phạm vi, owner, thời gian và giới hạn đánh giá được ghi rõ.
- Evidence register có ID, nguồn authoritative, timestamp và reference.
- Có ma trận control status, bao gồm UNKNOWN/NOT_APPLICABLE khi phù hợp.
- Có chuỗi truy vết từ source commit tới deployed artifact digest.
- Residual access inventory bao phủ CI, runner, IAM, secret, registry, cache và deployment.
- Mỗi residual permission có principal, resource, action, owner và lý do.
- Finding có evidence, impact, cause, recommendation, priority và due date.
- Roadmap có owner, dependency, rollback và tiêu chí đóng.
- Remediation được xác minh bằng positive/negative test.
- Evidence được bảo vệ và không chứa secret value.
- Release recommendation phản ánh đúng finding còn mở và residual risk.

Nếu thiếu quyền đọc một hệ thống quan trọng, ghi rõ điều đó và không kết luận overall PASS. Nếu còn quyền production/signing không rõ owner hoặc không có cơ sở, escalate theo quy trình governance/incident của tổ chức.

## 26. Mẫu báo cáo cuối cùng

Dùng mẫu dưới đây làm cấu trúc bàn giao. Thay mọi placeholder bằng evidence thực tế; bỏ phần không áp dụng kèm lý do.

~~~markdown
# Pipeline Security Assessment Report

## 1. Executive summary
- Service:
- Repository/project:
- Assessment window:
- Overall status:
- Release recommendation:
- Approver:

## 2. Scope and limitations
- CI platform:
- Runner pools:
- Environments:
- Cloud/IAM scope:
- Registry/deployment targets:
- Systems not accessible:

## 3. Evidence methodology
- Sources queried:
- Collection identity:
- Timestamp/time zone:
- Evidence storage:
- Integrity method:
- Redaction/retention:

## 4. Control status
| Control | Status | Evidence IDs | Limitation |
|---|---|---|---|

## 5. Source-to-deployment trace
- Repository and source commit:
- Review/merge event:
- Workflow revision and run ID:
- Runner identity/image digest:
- Dependency lock/SBOM:
- Artifact digest/provenance:
- Gate and approval event:
- Registry push:
- Deployment ID/runtime digest:

## 6. Residual access
| Principal | Resource | Effective actions | Owner | Reason | Finding |
|---|---|---|---|---|---|

## 7. Findings
### Finding ID:
- Severity:
- Condition:
- Evidence:
- Expected state:
- Impact:
- Root cause:
- Recommendation:
- Owner:
- Due date:
- Verification:
- Residual risk:

## 8. Improvement plan
| Action ID | Finding | Action | Owner | Due date | Dependency | Closure evidence |
|---|---|---|---|---|---|---|

## 9. Retest results
| Test | Expected | Actual | Evidence ID | Result |
|---|---|---|---|---|

## 10. Exceptions and accepted risks
- Exception ID:
- Scope:
- Approver:
- Compensating controls:
- Expiry:
- Review date:

## 11. Decision and sign-off
- Release decision:
- Conditions:
- Decision owner:
- Next review date:
~~~

## 27. Câu hỏi tự đánh giá

1. Evidence nào chứng minh workflow đang chạy đúng revision đã được review?
2. Làm sao nối deployed digest với source commit, builder và approval?
3. Quyền khai báo khác quyền hiệu lực ở điểm nào?
4. Những loại residual access nào có thể tồn tại sau khi xóa secret khỏi workflow?
5. Vì sao token/session cần được kiểm tra riêng với role definition?
6. Làm sao tìm consumer gián tiếp của runner, app, deploy key hoặc shared library?
7. Finding cần có những trường nào để owner có thể xử lý mà không hỏi lại?
8. Khi nào một control nên được đánh dấu UNKNOWN thay vì PASS?
9. Negative test nào chứng minh remediation thực sự thu hẹp quyền?
10. Điều kiện nào khiến báo cáo không thể khuyến nghị release?
11. Làm sao chia sẻ evidence cho auditor mà không làm lộ secret hoặc source nhạy cảm?
12. Ai có thẩm quyền chấp nhận residual risk và khi nào quyết định đó hết hiệu lực?

## 28. Checklist bàn giao

- [ ] Assessment scope, owner, thời gian và limitation được ghi.
- [ ] Evidence register có nguồn authoritative, timestamp, ID và integrity reference.
- [ ] Source, workflow, runner, dependency, identity, artifact và deployment được liên kết.
- [ ] Control status phân biệt PASS, FAIL, PARTIAL, UNKNOWN và NOT_APPLICABLE.
- [ ] Effective permission được kiểm tra ở CI platform và hệ thống đích.
- [ ] Residual access inventory bao gồm role, credential, session, app, runner, network, cache và deploy integration.
- [ ] Principal/resource/action/owner được ghi cho từng residual permission.
- [ ] Finding có impact, cause, recommendation, priority và deadline.
- [ ] Roadmap có owner, dependency, rollback và closure criteria.
- [ ] Retest có positive/negative result và evidence mới.
- [ ] Approval/exception gắn với scope, digest, approver và expiry.
- [ ] Evidence được redact, phân loại, bảo vệ integrity và retention.
- [ ] Release recommendation phản ánh trung thực các control chưa xác minh và rủi ro còn lại.
- [ ] Ngày review tiếp theo và người nhận action được xác định.

Lập báo cáo bằng chứng, quyền còn dư và kế hoạch cải tiến biến đánh giá pipeline thành một chu trình có thể kiểm toán. Báo cáo có giá trị khi người đọc truy lại được dữ liệu gốc, hiểu rõ quyền nào còn hiệu lực, biết ai chịu trách nhiệm và có thể kiểm tra remediation đã thực sự thay đổi quyền cùng hành vi của pipeline hay chưa.
