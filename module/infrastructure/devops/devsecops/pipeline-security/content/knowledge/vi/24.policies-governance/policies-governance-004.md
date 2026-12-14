# Tách nhiệm vụ khi đề xuất, duyệt và áp dụng cấu hình nhạy cảm

Cấu hình pipeline CI/CD có thể quyết định ai được chạy mã, job nào nhận token, runner nào được truy cập mạng nội bộ, artifact nào được phát hành và workload nào được triển khai vào production. Một thay đổi nhỏ trong workflow permission, trust policy, registry ACL, security gate hoặc deployment role có thể mở rộng quyền trên toàn chuỗi phát hành. Vì vậy, người đề xuất thay đổi không nên mặc nhiên có quyền tự phê duyệt và áp dụng thay đổi đó.

**Separation of duties (SoD)** là cách phân chia các bước và quyền quan trọng giữa những principal hoặc vai trò độc lập. Với cấu hình nhạy cảm, quy trình cần phân biệt người đề xuất, người review, người phê duyệt, principal thực thi và người xác minh. Mục tiêu là ngăn một principal đơn lẻ có thể tự tạo thay đổi, tự xác nhận thay đổi an toàn rồi tự áp dụng thay đổi để mở rộng quyền hoặc làm suy yếu kiểm soát.

SoD chỉ có hiệu lực khi được enforce trong hệ thống. Một biểu mẫu yêu cầu hai chữ ký không đủ nếu người đề xuất vẫn có quyền sửa policy sau khi duyệt, runner vẫn giữ token admin hoặc deployment API không kiểm tra approval. Quy trình phải khóa nội dung được duyệt, xác minh identity và authority, giới hạn credential thực thi, kiểm tra trạng thái sau áp dụng và lưu audit độc lập.

Bài học này trình bày cách tách nhiệm vụ khi đề xuất, duyệt và áp dụng cấu hình nhạy cảm trong pipeline CI/CD. Nội dung bao gồm nhận diện cấu hình cần kiểm soát, thiết kế vai trò và quyền quyết định, xác định xung đột nhiệm vụ, approval gắn với digest và scope, enforcement ở control plane, xử lý thay đổi khẩn cấp, audit, kiểm thử và quản trị ngoại lệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích SoD và phân biệt nó với least privilege, dual control và independent review.
- Nhận diện cấu hình nhạy cảm trong source, workflow, runner, identity, secret, registry, gate và deployment.
- Phân chia vai trò proposer, reviewer, approver, executor và verifier.
- Xác định các tổ hợp quyền xung đột cần cấm hoặc kiểm soát tăng cường.
- Gắn approval với payload, revision, digest, môi trường, phạm vi và thời hạn cụ thể.
- Enforce SoD bằng branch protection, policy engine, credential broker và deployment control plane.
- Quản lý tài khoản dịch vụ, quyền break-glass và ngoại lệ có thời hạn.
- Lưu bằng chứng cho từng quyết định và hành động cấu hình.
- Kiểm thử các đường bypass, self-approval, replay và thay đổi sau approval.
- Đánh giá hiệu quả SoD bằng access review, audit và chỉ số quản trị.

## 1. Khái niệm và mục tiêu của separation of duties

### Tách nhiệm vụ là gì?

SoD phân chia một quy trình nhạy cảm thành các bước mà một principal không thể tự hoàn tất toàn bộ. Ví dụ, người tạo thay đổi policy có thể gửi pull request nhưng cần reviewer độc lập đánh giá; approver xác nhận payload cụ thể; một deployment service khác thực thi bằng credential giới hạn; control monitor hoặc auditor xác minh kết quả.

SoD giảm nguy cơ:

- Lạm dụng quyền có chủ đích.
- Sai sót vô tình không được phát hiện.
- Thay đổi policy để né kiểm soát.
- Che giấu hành động trong audit.
- Một credential bị compromise có thể hoàn tất cả chuỗi đặc quyền.
- Approval được tái sử dụng cho nội dung khác.

SoD không loại bỏ hoàn toàn rủi ro thông đồng giữa nhiều người hoặc compromise của control plane. Nó tạo nhiều điểm kiểm tra độc lập và giảm khả năng một principal đơn lẻ vượt qua mọi lớp kiểm soát.

### Phân biệt các khái niệm liên quan

| Khái niệm | Mục tiêu | Ví dụ |
|---|---|---|
| Least privilege | Mỗi principal chỉ có quyền cần thiết | Reviewer chỉ đọc diff và evidence |
| Separation of duties | Chia các bước nhạy cảm giữa các principal | Proposer không tự approve production policy |
| Dual control | Cần ít nhất hai người/identity cùng cho phép hành động | Hai approver xác nhận thay đổi trust root |
| Independent review | Người khác kiểm tra nội dung và bằng chứng | Security reviewer xem policy diff |
| Maker-checker | Người tạo và người kiểm tra là hai vai trò khác nhau | Platform engineer đề xuất runner baseline, platform owner duyệt |
| Four-eyes principle | Một hành động quan trọng được ít nhất hai cặp mắt kiểm tra | Review và approval trước khi thay IAM role |
| Just-in-time access | Quyền đặc quyền chỉ được cấp trong thời gian ngắn | Deployment token tồn tại trong một rollout |

Các cơ chế này bổ trợ nhau. Có hai approver nhưng cùng dùng một tài khoản hoặc cùng một principal có thể sửa payload vẫn không tạo ra SoD thực chất.

### SoD phải gắn với rủi ro của hành động

Không phải mọi thay đổi cấu hình đều cần hai approver. Sửa mô tả dashboard có thể chỉ cần review thông thường; thay đổi OIDC trust policy, runner network access, signing authority hoặc production IAM role cần kiểm soát chặt hơn.

Phân loại theo:

- Tác động đến confidentiality, integrity và availability.
- Khả năng mở rộng quyền hoặc thay đổi trust boundary.
- Phạm vi ảnh hưởng: một repository, một service hay toàn tổ chức.
- Môi trường: development, staging hay production.
- Khả năng rollback và mức độ không thể đảo ngược.
- Độ nhạy của dữ liệu và credential liên quan.
- Khả năng thay đổi ảnh hưởng đến nhiều pipeline hoặc tenant.

## 2. Nhận diện cấu hình nhạy cảm trong CI/CD

### Source control và workflow

Các thay đổi sau có thể ảnh hưởng đến quyền thực thi:

- Branch protection, required review và merge rule.
- Workflow trigger, reusable workflow và external action.
- Job permission, token scope và permission inheritance.
- Runner group, label và self-hosted runner selection.
- Điều kiện phát hành, release tag và protected environment.
- Script tải hoặc thực thi mã bên ngoài.
- Cấu hình cho phép workflow từ fork hoặc pull request truy cập resource.

Proposer có thể là maintainer hoặc developer, nhưng thay đổi làm giảm review requirement hoặc mở token permission cần reviewer độc lập và policy enforcement bên ngoài workflow đó.

### Runner và môi trường thực thi

Cấu hình runner nhạy cảm gồm:

- Runner image, agent version và bootstrap script.
- Privileged mode, host mount và container runtime access.
- Network egress, internal endpoint và firewall rule.
- Runner group, tenancy và trust tier.
- Workspace cleanup, ephemeral lifecycle và cache sharing.
- Quyền truy cập cloud metadata hoặc secret broker.
- Cơ chế cập nhật và xác minh runner image.

Người quản lý runner không nên tự phê duyệt thay đổi mở rộng quyền truy cập của runner vào production network hoặc signing service.

### Identity, secret và signing

Các thay đổi có ảnh hưởng lớn:

- OIDC issuer, audience, subject claim và trust condition.
- Role mapping, service account và federation relationship.
- Secret path, secret version, access policy và rotation.
- Token TTL, refresh permission và credential broker.
- Signing key, trust root, signer allowlist và keyless identity.
- Quyền tạo provenance, attestation hoặc release signature.

Cần tách người yêu cầu quyền, người sở hữu trust policy, người phê duyệt và service thực thi. Private key không nên được đưa vào runner chỉ để đơn giản hóa quy trình approval.

### Dependency, cache và artifact registry

Cấu hình nhạy cảm có thể gồm:

- Registry ACL và quyền push/pull/delete.
- Immutable tag/version policy.
- Namespace ownership và replication.
- Dependency proxy allowlist.
- Cache namespace, cache key và cross-trust reuse.
- Package signing và provenance requirements.
- Quarantine, revoke và retention policy.

Một người có quyền thay registry ACL đồng thời có quyền publish artifact có thể tự mở đường phát hành. Cần tách quản trị registry policy khỏi hoạt động publish thường ngày.

### Security gate và deployment

Các thay đổi cần kiểm soát:

- Severity threshold và required scanner.
- Fail-open/fail-closed behavior.
- Waiver/exception policy.
- Required approval và environment protection.
- Production deployment role và resource scope.
- Admission policy, GitOps sync rule và deployment controller.
- Rollback authority và break-glass role.
- Audit retention và quyền xóa log.

Nếu policy được lưu trong cùng repository với workflow có thể thay đổi policy, cần enforcement và review độc lập tại control plane.

## 3. Các vai trò trong quy trình thay đổi

### Proposer — người đề xuất

Proposer xác định nhu cầu và tạo thay đổi:

- Nêu lý do, mục tiêu và phạm vi.
- Chuẩn bị diff, plan hoặc rendered configuration.
- Chỉ rõ tài nguyên, quyền và environment bị ảnh hưởng.
- Đính kèm test, scan và bằng chứng liên quan.
- Khai báo rollback plan và rủi ro còn lại.
- Không tự gán cho mình approval hoặc tự mở rộng scope sau khi gửi duyệt.

Proposer cần có quyền tạo đề xuất trong phạm vi của mình, không cần quyền trực tiếp áp dụng cấu hình production.

### Reviewer — người đánh giá độc lập

Reviewer kiểm tra nội dung và tác động:

- Xác minh yêu cầu nghiệp vụ và technical correctness.
- Đọc diff và xác định thay đổi quyền.
- Kiểm tra policy, threat model và trust boundary.
- Xem evidence, test và rollback.
- Phát hiện scope rộng, field thiếu hoặc dependency bị bỏ sót.
- Ghi nhận câu hỏi, điều kiện hoặc yêu cầu sửa.

Reviewer cần đủ chuyên môn và độc lập với thay đổi được review. Với thay đổi identity hoặc signing, có thể cần security/IAM reviewer; với runner network, cần platform/network reviewer.

### Approver — người phê duyệt

Approver đưa ra quyết định trong authority được giao:

- Xác minh proposer và reviewer.
- Xác minh payload và scope.
- Kiểm tra required evidence và policy version.
- Xác định risk acceptance có thuộc thẩm quyền không.
- Approve, reject hoặc yêu cầu sửa.
- Approval gắn với digest và thời hạn.

Approver không mặc nhiên có quyền thực thi thay đổi. Với production hoặc trust root, nên tách approver khỏi executor.

### Executor — principal thực thi

Executor áp dụng đúng payload đã được duyệt:

- Xác minh approval còn hiệu lực.
- Kiểm tra digest, revision, target và scope.
- Nhận credential ngắn hạn qua broker.
- Chỉ thực hiện action được cho phép.
- Dừng nếu plan khác payload hoặc target nằm ngoài scope.
- Ghi execution ID và kết quả.

Executor thường là service identity hoặc deployment controller, không nhất thiết là con người đã phê duyệt.

### Verifier/Auditor — người xác minh

Verifier xác nhận trạng thái sau thực thi:

- So sánh actual configuration với approved payload.
- Xác minh permission và trust policy đã áp dụng.
- Kiểm tra log, actor, target và timestamp.
- Xác nhận credential đã hết hạn/thu hồi.
- Kiểm tra không có side effect ngoài scope.
- Mở finding nếu có drift hoặc thiếu bằng chứng.

Verifier có thể là automated control hoặc reviewer độc lập. Với thay đổi critical, không để executor tự là người duy nhất xác nhận hoàn tất.

## 4. Ma trận xung đột nhiệm vụ

### Các tổ hợp quyền cần kiểm soát

| Tổ hợp quyền | Rủi ro | Kiểm soát |
|---|---|---|
| Proposer = approver | Tự duyệt thay đổi của mình | Cấm self-approval |
| Proposer = executor với quyền production rộng | Tự đề xuất và áp dụng không có kiểm tra độc lập | Executor service riêng, JIT credential |
| Policy author = policy approver | Tự hạ rule hoặc mở bypass | Reviewer/approver độc lập |
| Registry admin = release publisher | Có thể sửa ACL rồi publish | Tách admin và publisher identity |
| Runner admin = job executor | Có thể thay runner và chạy mã trên runner đó | Control plane review, immutable image, audit |
| Secret policy admin = secret consumer | Có thể tự cấp và dùng secret | Tách secret owner, broker admin và workload |
| Signing admin = build job | Có thể tạo hoặc dùng signing authority tùy ý | Signing service và trust policy độc lập |
| Approver = auditor duy nhất | Tự xác nhận quyết định của mình | Independent verification |
| Break-glass requester = sole approver | Khẩn cấp trở thành bypass cá nhân | Dual control hoặc hậu kiểm độc lập bắt buộc |

Một số tổ chức nhỏ không thể tách hoàn toàn nhân sự. Khi đó cần compensating controls như approval của role bên ngoài team, credential JIT, immutable audit, automated policy check và review hậu kiểm độc lập.

### Phân biệt xung đột cấm và xung đột có điều kiện

- **Cấm:** self-approval cho thay đổi do chính principal tạo ra khi policy yêu cầu độc lập; executor tự sửa approval payload; job chưa tin cậy tự cấp quyền production.
- **Có điều kiện:** proposer đồng thời là executor cho thay đổi development không nhạy cảm, nếu policy cho phép và có kiểm soát khác.
- **Cần dual control:** trust root, signing authority, production IAM, policy bypass toàn tổ chức hoặc hành động khó rollback.
- **Cần hậu kiểm:** break-glass khi không thể chờ approver thứ hai nhưng có incident authority và audit đầy đủ.

Định nghĩa rõ từng trường hợp trong policy; không để người vận hành tự suy luận khi gặp tình huống thực tế.

## 5. Phân loại mức độ nhạy cảm và yêu cầu phê duyệt

### Mô hình risk tier

| Tier | Ví dụ | Kiểm soát tối thiểu |
|---|---|---|
| T0 — Thông thường | Label, mô tả, dashboard không ảnh hưởng quyền | Một reviewer theo quy trình team |
| T1 — Có tác động pipeline | Build variable, test threshold không dùng cho release | Reviewer độc lập, test tự động |
| T2 — Nhạy cảm | Runner group, registry ACL, secret binding, required scan | Reviewer domain và approver khác proposer |
| T3 — Đặc quyền cao | OIDC trust, production IAM, signing policy, gate bypass | Security/platform approver độc lập, dual control theo policy |
| T4 — Trust root/emergency | Root key, organization-wide trust policy, break-glass control | Hai approver độc lập hoặc emergency authority và hậu kiểm |

Tier cần được hiệu chỉnh theo risk appetite và yêu cầu tổ chức. Một thay đổi ở T1 trong repository có quyền production có thể cần nâng lên T2/T3 vì context.

### Quy tắc nâng tier

Nâng mức kiểm soát nếu thay đổi:

- Mở rộng audience, subject hoặc issuer trust.
- Cấp quyền write/delete/admin.
- Tác động nhiều repository, team hoặc environment.
- Tắt hoặc làm advisory một gate bắt buộc.
- Cho phép runner truy cập production network hoặc metadata.
- Thay đổi signing identity hoặc trust root.
- Cho phép overwrite artifact release.
- Thay đổi approval requirement hoặc break-glass.
- Tác động dữ liệu nhạy cảm hoặc hành động khó rollback.

Nếu không xác định được mức độ, áp dụng tier cao hơn cho đến khi risk owner phân loại.

## 6. Quy trình thay đổi cấu hình nhạy cảm

### Bước 1: Tạo yêu cầu và xác định owner

Yêu cầu cần có:

- Change ID.
- Service/repository và owner.
- Mục tiêu nghiệp vụ/kỹ thuật.
- Hệ thống và environment bị ảnh hưởng.
- Cấu hình hiện tại và trạng thái mong muốn.
- Risk tier và lý do.
- Proposer và người chịu trách nhiệm.
- Dependencies, maintenance window và rollback.

Không bắt đầu thay đổi production bằng thao tác thủ công không có request hoặc incident record.

### Bước 2: Tạo payload bất biến

Payload phải mô tả đúng nội dung sẽ được áp dụng:

- Repository và commit/config revision.
- Canonical diff hoặc plan digest.
- Resource, environment và action.
- Identity/permission thay đổi.
- Artifact digest nếu liên quan.
- Policy version và required evidence.
- Expiry, nonce và execution intent.

Với Terraform, lưu plan artifact và digest; với Kubernetes, lưu rendered manifest digest; với workflow, lưu commit và diff của workflow/permission; với IAM, lưu policy document canonicalized.

### Bước 3: Review độc lập

Reviewer kiểm tra:

- Mục đích có hợp lệ và scope có tối thiểu không?
- Có cách đạt mục tiêu với quyền thấp hơn không?
- Có ảnh hưởng trust boundary hoặc dữ liệu nhạy cảm không?
- Test có bao phủ negative case không?
- Có thể rollback không?
- Evidence có gắn với đúng revision/digest không?
- Có conflict of interest giữa proposer, reviewer và approver không?

Review phải được ghi nhận trên chính payload. Nếu proposer sửa payload sau review, yêu cầu review lại.

### Bước 4: Approval theo authority

Approval service xác minh:

- Identity và MFA/authentication assurance.
- Role và scope của approver.
- Separation-of-duties rule.
- Số lượng approver theo tier.
- Policy version và expiry.
- Payload digest và change ID.
- Required evidence và review status.

Không nhận trạng thái approved=true do workflow tự truyền nếu chưa xác minh nguồn quyết định.

### Bước 5: Thực thi bằng quyền giới hạn

Executor nhận JIT credential:

- Audience và resource scope cụ thể.
- Action được phép.
- Thời hạn ngắn.
- Liên kết với change ID/payload digest.
- Không có quyền sửa policy hoặc approval record.
- Thu hồi sau execution hoặc khi hết hạn.

Executor phải áp dụng đúng plan đã duyệt. Nếu phải render hoặc tính lại plan, so sánh digest trước khi apply.

### Bước 6: Xác minh sau thực thi

Verifier kiểm tra:

- Actual config có khớp approved payload không?
- Permission có bị mở rộng ngoài dự kiến không?
- Target/environment có đúng không?
- Credential đã hết hạn hoặc bị thu hồi chưa?
- Audit có đủ principal, action, resource và result không?
- Có drift hoặc side effect ngoài scope không?

Nếu actual state khác approved state, mở incident/finding và dừng các hành động phụ thuộc.

## 7. Khóa nội dung approval bằng revision và digest

### Approval phải gắn với cấu hình cụ thể

Approval chỉ hợp lệ cho một subject:

- Source/config commit.
- Canonical diff hoặc plan digest.
- Environment và target resource.
- Action được phép.
- Policy version.
- Evidence reference.
- Approver identity và thời hạn.

Không chỉ phê duyệt tên change, branch hoặc ticket. Những giá trị này có thể được tái sử dụng hoặc thay đổi.

### Canonicalization và payload digest

Trước khi tính digest, chuẩn hóa payload theo schema có version:

- Sắp xếp key và resource theo quy tắc ổn định.
- Chuẩn hóa encoding và timestamp.
- Loại bỏ field trình bày không ảnh hưởng thực thi theo policy.
- Giữ lại mọi field có ý nghĩa về quyền hoặc scope.
- Không đưa secret value vào payload.
- Tính digest trên nội dung canonicalized.
- Lưu schema/canonicalization version.

Nếu một field có thể thay đổi tác động bảo mật, không được loại khỏi digest chỉ để tránh approval mới.

### Vô hiệu hóa khi thay đổi

Approval phải chuyển sang invalidated/revoked nếu:

- Commit hoặc plan digest đổi.
- Resource/action/environment đổi.
- Permission hoặc trust condition đổi.
- Policy version bị thu hồi hoặc yêu cầu reapproval.
- Evidence hết hạn hoặc artifact bị quarantine.
- Approver mất authority hoặc approval bị revoke.
- Change window hết hạn.

Không cập nhật digest trong approval record để đồng bộ với payload mới. Tạo yêu cầu mới và xin review/approval lại.

## 8. Enforce SoD trong source control và workflow

### Protected branch và required review

Với workflow hoặc policy nhạy cảm:

- Yêu cầu pull request thay vì sửa trực tiếp.
- Bắt buộc reviewer độc lập.
- CODEOWNERS hoặc reviewer group cho file nhạy cảm.
- Cấm self-approval khi policy yêu cầu.
- Reset approval khi commit mới được push.
- Required checks đến từ identity/service đáng tin cậy.
- Giới hạn bypass branch protection và audit mọi bypass.

Không cho repository administrator tự tắt rule mà không có control plane approval độc lập.

### Bảo vệ workflow permission

- Mặc định token chỉ có quyền read.
- Chỉ job cần thiết mới được write/publish.
- Job từ fork không nhận release secret.
- Reusable workflow được pin theo revision.
- External action được pin theo immutable reference theo policy.
- Deployment job tách khỏi build/test job.
- Permission nâng cao được cấp sau gate và approval.
- Workflow không tự tạo hoặc thay đổi approval record.

### Workflow file không tự bảo vệ chính nó

Một pull request có thể sửa điều kiện, required job hoặc bước gọi verifier. Do đó, enforcement quan trọng cần nằm ở branch protection, CI control plane, environment protection, credential broker, registry hoặc deployment API.

Nếu policy check chạy bằng workflow definition do chính pull request sửa, phải có một nguồn policy/check độc lập và đáng tin cậy.

## 9. Enforce SoD trong runner, identity và secret

### Runner administration

- Tách quyền quản trị runner pool khỏi quyền chạy job.
- Runner image được build/review bởi pipeline tin cậy.
- Thay runner baseline cần approval theo risk tier.
- Runner release không chia sẻ workspace với job chưa tin cậy.
- Thay đổi network route hoặc host mount cần platform/security review.
- Ghi runner image digest và config revision trong audit.

### Identity federation

Thay đổi trust policy cần tách:

- Người đề xuất issuer/subject/audience.
- IAM/security reviewer.
- Identity policy approver.
- Control plane thực thi policy.
- Auditor xác minh effective trust.

Không để một principal vừa sửa OIDC trust condition vừa tự phát hành token để kiểm tra bằng quyền production. Test identity nên dùng môi trường sandbox và claims giả lập.

### Secret management

- Secret owner xác định consumer và mục đích.
- Secret platform vận hành broker, ACL và audit.
- Approver phê duyệt quyền truy cập hoặc rotation nhạy cảm.
- Workload nhận secret qua identity ngắn hạn.
- Người tạo workflow không tự cấp secret production.
- Secret value không xuất hiện trong diff, approval hoặc log.

Tách quyền quản trị secret metadata khỏi quyền đọc secret value nếu nền tảng hỗ trợ.

## 10. Enforce SoD trong registry, signing và security gate

### Registry ACL và artifact promotion

Tách các principal:

- Registry administrator: quản lý policy/service.
- Build publisher: ghi candidate trong namespace giới hạn.
- Promotion service: copy artifact đã xác minh sang release.
- Consumer/deployer: chỉ đọc artifact được phép.

Registry admin không nên dùng credential publish hằng ngày. Publisher không được sửa ACL, xóa audit hoặc overwrite release đã khóa.

### Signing authority

- Builder tạo artifact và provenance.
- Signing service xác minh builder claims và policy.
- Key administrator quản lý trust root/rotation.
- Release approver xác nhận candidate.
- Verifier kiểm tra signature và subject digest.

Thay trust root hoặc signer allowlist cần dual control. Không để job build truy cập trực tiếp private key có quyền ký mọi artifact.

### Security gate policy

- Policy owner đề xuất rule/threshold.
- Security reviewer đánh giá semantics và risk.
- Platform owner triển khai enforcement.
- Service owner xác nhận ảnh hưởng vận hành.
- Risk authority phê duyệt ngoại lệ.
- Independent test xác minh gate hoạt động.

Người đề xuất hạ threshold không tự approve và không tự thay đổi policy ở production. Required gate phải fail closed nếu policy engine không thể xác minh decision.

## 11. Enforce SoD trong production deployment

### Tách approval và execution

Approval chấp thuận payload; executor áp dụng payload. Hai vai trò không nên dùng chung identity. Quy trình:

1. Tạo deployment plan/rendered manifest.
2. Gắn artifact digest, config digest và resource scope.
3. Review change diff.
4. Approve bởi principal có authority.
5. Policy engine kiểm tra approval.
6. Credential broker cấp JIT token cho deployment service.
7. Deployment API/admission controller kiểm tra scope và digest.
8. Executor áp dụng đúng plan.
9. Verifier so sánh actual state.
10. Audit lưu approver, executor và kết quả.

### Kiểm soát nhiều môi trường

Approval staging không tự áp dụng cho production. Mỗi environment có:

- Target identity.
- Scope/resource.
- Policy version.
- Required approver.
- Change window.
- Credential role.
- Rollout/rollback rule.

Có thể dùng một approval bundle cho nhiều environment chỉ khi payload liệt kê rõ tất cả target và policy cho phép. Không suy rộng approval từ environment ít rủi ro sang environment nhạy cảm hơn.

### GitOps và đường deploy phụ

GitOps controller, CLI, API, scheduled job và break-glass đều cần cùng enforcement. Không để một service account phụ có quyền apply trực tiếp vì pipeline chính đang bị chặn.

Admission controller nên xác minh artifact digest, signer/provenance và policy; deployment API kiểm tra approval payload và principal scope. SoD chỉ có ý nghĩa khi mọi đường vào tài nguyên đều được bảo vệ.

## 12. Tài khoản dịch vụ và automation

### Non-human identity cũng cần SoD

Service account và workload identity không phải ngoại lệ. Mỗi identity cần:

- Owner team và business purpose.
- Issuer, subject và audience.
- Allowed resource/action.
- Token TTL và revocation.
- Allowed workflow/repository/environment.
- Rotation hoặc re-attestation policy.
- Audit và review date.

Không dùng một shared service account có quyền build, sign, publish và deploy cho mọi repository.

### Phân chia automation role

| Identity | Quyền | Không được làm |
|---|---|---|
| Build identity | Đọc source/materials, ghi candidate | Không approve, không deploy production |
| Scan identity | Đọc artifact, ghi scan evidence | Không sửa artifact hoặc registry ACL |
| Signing service identity | Ký sau khi policy pass | Không tự thay trust policy |
| Promotion identity | Copy digest đã được duyệt | Không overwrite candidate/release tùy ý |
| Approval service identity | Xác minh và lưu approval | Không thực thi deployment |
| Deployment identity | Apply payload đã duyệt | Không sửa approval/policy |
| Audit collector | Đọc event và ghi evidence store | Không sửa resource được audit |

### Kiểm soát thay đổi service account

Tạo, đổi scope, rotate hoặc xóa identity cần change request. Với identity có quyền production/signing, cần review độc lập và kiểm tra consumer đang sử dụng trước khi thu hồi.

## 13. Thay đổi khẩn cấp và break-glass

### Break-glass không xóa bỏ SoD

Trong incident, có thể không đủ thời gian để thực hiện quy trình bình thường. Break-glass phải có quy tắc trước:

- Incident ID và lý do.
- Principal được xác thực mạnh.
- Resource/action/environment cụ thể.
- Approver thứ hai hoặc incident authority.
- Credential ngắn hạn, scope tối thiểu.
- Logging độc lập và alert tức thời.
- Thời hạn tự hết hiệu lực.
- Hậu kiểm và thu hồi.

Nếu buộc phải cho một principal thực hiện cả proposer và executor, cần một control độc lập khác phê duyệt trước hoặc hậu kiểm trong thời hạn quy định. Ghi rõ đây là ngoại lệ và không biến thành cách vận hành thường ngày.

### Những kiểm soát không nên bỏ qua

Ngay cả trong emergency, giữ các điều kiện cốt lõi phù hợp với hành động:

- Xác minh principal.
- Xác định target và action.
- Ghi change/incident ID.
- Giới hạn thời gian và scope.
- Ghi audit trước hoặc đồng thời với action.
- Xác minh trạng thái sau thực thi.
- Thu hồi credential.

Nếu không thể xác minh target hoặc identity, dừng hành động đặc quyền và escalation theo incident command policy.

### Review sau break-glass

Sau incident:

1. Thu hồi credential tạm thời.
2. Xác định toàn bộ action và resource bị tác động.
3. Đối chiếu với approval/incident scope.
4. Xác minh actual state.
5. Review độc lập và ghi risk acceptance nếu cần.
6. Mở action item nếu quy trình thường không đủ khả năng phản ứng.
7. Kiểm tra break-glass role đã trở về trạng thái khóa.

## 14. Audit và bằng chứng SoD

### Ghi lại từng giai đoạn

Một change record nên liên kết:

- Change ID và service/repository.
- Proposer identity và thời điểm.
- Reviewer identity, kết quả và comment reference.
- Approver identity, authority và decision.
- Payload digest, revision và schema version.
- Risk tier và policy version.
- Executor identity, credential grant ID và execution ID.
- Environment, resource, action và actual result.
- Verifier identity/test result.
- Exception, expiry và revocation.
- Timestamp và correlation ID.

Không chỉ ghi một trường approved_by; cần chứng minh ai đề xuất, ai duyệt, ai thực thi và ai xác minh.

### Bảo vệ audit record

- Lưu ngoài runner và workflow workspace.
- Quyền ghi/xóa tách khỏi executor.
- Append-only hoặc tamper-evident storage nếu phù hợp.
- Có retention và backup.
- Có alert khi audit bị tắt hoặc thiếu event.
- Không chứa secret value, token hoặc private key.
- Liên kết event từ source control, CI, identity, registry và deployment.

### Evidence cho access review

Định kỳ thu thập:

- Danh sách principal có quyền sửa policy.
- Danh sách approver theo risk tier.
- Danh sách executor và scope production.
- Service account có quyền signing/publish/deploy.
- Break-glass role và lịch sử sử dụng.
- Conflict-of-interest rule và kết quả kiểm tra.
- Permission grant/revocation và owner.

Access review cần xác minh quyền hiệu lực trong hệ thống, không chỉ danh sách role trong tài liệu.

## 15. Ngoại lệ và compensating controls

### Khi không thể tách hoàn toàn nhân sự

Team nhỏ hoặc vận hành 24/7 có thể không có đủ người cho mọi bước. Không bỏ SoD; áp dụng compensating control:

- Reviewer từ team/platform/security khác.
- Dual approval từ role độc lập.
- Automated policy check ngoài workflow do proposer kiểm soát.
- JIT credential và resource scope hẹp.
- Immutable audit và alert thời gian thực.
- Independent post-execution verification.
- Mandatory retrospective review trong thời hạn.
- Risk acceptance của authority phù hợp.

Ghi rõ control thay thế và lý do tại sao nó đủ giảm rủi ro.

### Quản lý waiver

Waiver cần:

- Control/SoD rule được miễn.
- Change ID và payload digest.
- Proposer, executor và approver liên quan.
- Lý do và impact.
- Compensating controls.
- Risk owner.
- Expiry và review date.
- Điều kiện revoke.
- Hậu kiểm và evidence.

Không dùng waiver chung cho mọi change của một team. Waiver hết hạn phải tự mất hiệu lực và gate từ chối hành động tiếp theo.

### Theo dõi ngoại lệ lặp lại

Nếu cùng một team liên tục cần self-approval hoặc break-glass, đó có thể là dấu hiệu thiếu staffing, workflow không phù hợp hoặc platform thiếu tính năng. Governance cần xử lý nguyên nhân hệ thống thay vì gia hạn ngoại lệ vô thời hạn.

## 16. Ví dụ: thay đổi OIDC trust policy cho release workflow

Một team cần mở OIDC trust condition để release workflow có thể nhận token từ repository. Đây là thay đổi T3 vì nó quyết định workload nào được cấp identity có quyền publish.

Quy trình phù hợp:

1. Proposer tạo change request, ghi issuer, audience, subject claim và repository/ref được phép.
2. Payload lưu policy document canonicalized và digest, cùng role/resource scope.
3. IAM reviewer kiểm tra subject condition có quá rộng không, ví dụ wildcard branch hoặc repository pattern.
4. Security reviewer đánh giá threat model, trust boundary và negative test.
5. Approver độc lập xác nhận đúng risk tier và authority.
6. Identity policy service áp dụng đúng payload đã duyệt bằng change execution identity.
7. Test positive xác nhận workflow hợp lệ nhận token đúng scope.
8. Test negative xác nhận fork, repository khác, branch không được phép và audience sai bị từ chối.
9. Verifier đọc effective trust policy và đối chiếu digest/claims với approval.
10. Audit lưu proposer, reviewer, approver, executor, policy digest và test result.
11. Nếu cần mở rộng subject hoặc audience sau đó, tạo change và approval mới.

Người đề xuất không được tự sửa trust policy trực tiếp ở production console rồi gửi ảnh chụp làm bằng chứng. Thực thi cần đi qua change path có kiểm soát.

## 17. Mẫu change request và approval record

### Mẫu change request

~~~yaml
change_request:
  id: "CHG-0000"
  service: "DEVSECOPS_PIPELINE_SECURITY"
  configuration_domain: "oidc-trust-policy"
  risk_tier: "T3"
  proposer:
    principal: "user-or-workload-id"
    team: "platform-team"
  subject:
    repository: "org/repository"
    revision: "git-sha"
    payload_digest: "sha256:..."
    schema_version: "1"
  scope:
    environment: "production"
    resources:
      - "identity-provider/trust-policy"
    actions:
      - "update"
  rationale: "Business and technical reason"
  evidence_refs:
    - "threat-review"
    - "positive-negative-test-plan"
  rollback_plan: "Restore previous approved policy revision"
~~~

Mẫu này là dữ liệu minh họa. Không ghi token, client secret hoặc private key vào change request.

### Mẫu approval record

~~~yaml
approval:
  request_id: "APR-0000"
  change_id: "CHG-0000"
  payload_digest: "sha256:..."
  policy_version: "3"
  risk_tier: "T3"
  proposer: "principal-a"
  reviewers:
    - principal: "principal-b"
      domain: "iam"
      decision: "approved"
  approvers:
    - principal: "principal-c"
      authority: "production-identity-change"
      decision: "approved"
  validity:
    not_before: "2026-12-14T10:00:00Z"
    expires_at: "2026-12-14T12:00:00Z"
    nonce: "unique-request-nonce"
  executor_identity: "change-executor"
  execution_id: "EXEC-0000"
  verification_ref: "effective-policy-check"
~~~

Approval service phải xác minh principal, authority, payload digest, thời hạn và nonce. Một YAML record đơn lẻ không tự tạo ra enforcement.

## 18. Kiểm thử separation of duties

Kiểm thử trên sandbox/staging với identity và cấu hình thử nghiệm. Xác minh cả decision service lẫn quyền thực tế ở control plane.

| Tình huống | Kết quả mong đợi |
|---|---|
| Proposer cố tự approve | Approval service từ chối |
| Proposer sửa payload sau review | Review/approval bị invalidated |
| Approver không có authority theo risk tier | Từ chối |
| Một approver duyệt thay đổi yêu cầu dual control | Không đủ điều kiện thực thi |
| Executor cố đổi target ngoài scope | Deployment/control plane từ chối |
| Executor sửa policy trong cùng execution | IAM/policy boundary từ chối |
| Workflow pull request yêu cầu production token | Credential broker từ chối |
| Runner admin cố publish release bằng quyền admin | Registry policy từ chối nếu không có publisher role |
| Publisher cố sửa registry ACL | Từ chối |
| Build identity cố ký bằng signing key production | Signing service từ chối |
| Policy author cố hạ required gate mà tự approve | SoD rule từ chối |
| Approval hết hạn | Không cấp credential |
| Approval bị revoke sau khi duyệt | Execution bị từ chối |
| Payload digest khác digest đã duyệt | Approval invalidated |
| Break-glass không có incident ID | Từ chối hoặc yêu cầu incident authority |
| Break-glass credential hết hạn | Quyền không còn hiệu lực |
| Audit collector không nhận event | Gate critical pause/block theo policy |
| Actual config khác approved payload | Finding/incident được mở |
| Verifier là chính executor trong thay đổi T3 | Yêu cầu xác minh độc lập |
| User rời team nhưng còn approver role | Access review phát hiện và thu hồi |

### Tiêu chí chấp nhận

- Các thay đổi nhạy cảm được phân loại theo risk tier.
- Proposer, reviewer, approver, executor và verifier được phân biệt.
- Self-approval bị chặn khi policy yêu cầu độc lập.
- Approval gắn với payload digest, scope, policy version và expiry.
- Payload thay đổi làm approval hết hiệu lực.
- Executor nhận JIT credential với scope/action/time giới hạn.
- Policy và trust root có dual control phù hợp.
- Mọi đường cấu hình và deploy đều qua enforcement point.
- Service identity có owner, purpose và permission rõ ràng.
- Break-glass có incident context, expiry, audit và hậu kiểm.
- Audit liên kết đầy đủ proposer, reviewer, approver, executor và verifier.
- Negative test chứng minh các tổ hợp quyền xung đột bị từ chối.

## 19. Governance và review định kỳ

### Duy trì ma trận SoD

Ma trận cần được lưu versioned và có owner. Review khi:

- Thêm repository, runner pool hoặc deployment path.
- Thay đổi team, vendor hoặc service owner.
- Thay đổi role/permission của approver.
- Mở trust relationship mới.
- Thay đổi signing, registry hoặc production access.
- Có incident liên quan self-approval hoặc privilege misuse.
- Bổ sung break-glass hoặc ngoại lệ mới.

### Access review

Theo chu kỳ, kiểm tra:

- Người có quyền sửa policy và trust root.
- Người có quyền approve theo risk tier.
- Người có quyền cấp/thu hồi credential.
- Service account có quyền publish/sign/deploy.
- Tổ hợp quyền proposer/approver/executor/verifier.
- Principal không còn nhu cầu nhưng vẫn giữ quyền.
- Break-glass membership và lịch sử sử dụng.

Thu hồi quyền thừa và ghi bằng chứng. Không chỉ dựa vào manager attestation nếu quyền thực tế trong IAM chưa được kiểm tra.

### Chỉ số quản trị

Theo dõi:

- Tỷ lệ change nhạy cảm có proposer/approver khác nhau.
- Tỷ lệ change T3/T4 có dual control.
- Số lần self-approval bị chặn.
- Số bypass/waiver và tuổi waiver.
- Tỷ lệ approval invalidated khi payload đổi.
- Tỷ lệ JIT credential được thu hồi/hết hạn đúng hạn.
- Số executor có quyền rộng hơn scope thực tế.
- Tỷ lệ post-change verification hoàn tất.
- Số conflict-of-interest phát hiện trong access review.
- Số incident do thiếu separation of duties.

Không tối ưu chỉ theo số lượng approver. Chất lượng review, enforcement và evidence mới cho thấy SoD có hiệu quả.

## 20. Checklist review tách nhiệm vụ

- [ ] Đã xác định cấu hình nhạy cảm và risk tier.
- [ ] Proposer có quyền tạo change nhưng không tự áp dụng production.
- [ ] Reviewer độc lập với proposer và có chuyên môn phù hợp.
- [ ] Approver có authority theo environment/risk tier.
- [ ] Executor là identity riêng và chỉ thực hiện payload đã duyệt.
- [ ] Verifier độc lập hoặc có automated evidence đáng tin.
- [ ] Xung đột quyền proposer/approver/executor/admin được phát hiện.
- [ ] Approval gắn revision, digest, scope, action, policy và expiry.
- [ ] Payload thay đổi sau review/approval làm invalidation.
- [ ] Branch protection và control plane enforce required review.
- [ ] Runner, identity, secret, registry, signing và gate có owner/role riêng.
- [ ] Production credential được cấp JIT và không chia sẻ với approver.
- [ ] Break-glass có incident ID, authority, scope, expiry và hậu kiểm.
- [ ] Waiver có risk owner, compensating control và expiry.
- [ ] Audit ghi đủ proposer, reviewer, approver, executor và verifier.
- [ ] Actual configuration được đối chiếu với approved payload.
- [ ] Access review phát hiện quyền dư và conflict of interest.
- [ ] Đã chạy negative test cho self-approval, replay, scope expansion và bypass.
- [ ] RACI/SoD matrix có owner, version và review trigger.

Tách nhiệm vụ khi đề xuất, duyệt và áp dụng cấu hình nhạy cảm giúp ngăn một principal đơn lẻ tự mở rộng quyền hoặc thay đổi trust boundary mà không có kiểm tra độc lập. Proposer xác định nhu cầu và tạo payload; reviewer đánh giá tác động; approver chấp thuận đúng nội dung và phạm vi; executor nhận credential giới hạn để áp dụng; verifier đối chiếu trạng thái thực tế với điều đã duyệt. Khi các vai trò được enforce bằng control plane, approval được khóa bằng digest và audit lưu đầy đủ bằng chứng, SoD trở thành một kiểm soát thực thi được trong toàn bộ vòng đời CI/CD.
