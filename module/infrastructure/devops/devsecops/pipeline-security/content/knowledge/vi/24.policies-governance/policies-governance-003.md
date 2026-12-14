# Quản lý chính sách dưới dạng mã và quyền thay đổi chính sách

Trong module `DEVSECOPS_PIPELINE_SECURITY`, chính sách quyết định pipeline nào được chạy, job nào được cấp identity, artifact nào được phát hành và release nào được phép thay đổi môi trường. Nếu policy nằm rải rác trong workflow, biến CI, giao diện quản trị và script thủ công, tổ chức khó biết quy tắc nào đang có hiệu lực, ai có thể sửa chúng và vì sao một lần deploy được cho phép.

Quản lý chính sách dưới dạng mã (policy as code) đưa quy tắc vào quy trình có version, review, test, phát hành và rollback. Cách làm này tạo lịch sử thay đổi có thể kiểm tra, cho phép đánh giá policy trước khi áp dụng và giúp các repository dùng cùng một baseline. Tuy nhiên, policy repository và policy engine trở thành một phần của trust root. Người có thể sửa policy, phê duyệt thay đổi và phát hành bundle có thể thay đổi điều kiện bảo vệ của nhiều pipeline cùng lúc.

Vì vậy, quản trị policy cần đồng thời bảo vệ **nội dung chính sách, dữ liệu cấu hình, quyền sửa đổi, quy trình phê duyệt, artifact policy đã phát hành và điểm thực thi**. Mỗi policy version phải có nguồn gốc, chữ ký hoặc integrity metadata, test evidence và phạm vi hiệu lực. Quyền thay đổi policy phải được tách khỏi quyền sử dụng policy trong pipeline và quyền phê duyệt release.

## 1. Policy as code giải quyết vấn đề gì?

Policy as code biểu diễn các yêu cầu bảo mật và quản trị bằng định dạng máy có thể đọc, kiểm tra và thực thi. Policy có thể mô tả quyền tối thiểu, nguồn workflow được phép, runner pool, yêu cầu provenance, security gate, điều kiện approval, target deploy và thời hạn exception.

Khi policy được quản lý như code, tổ chức có thể:

- Review thay đổi bằng pull request và yêu cầu người có chuyên môn phê duyệt.
- Chạy unit test, schema validation, static analysis và negative test trước khi merge.
- So sánh policy version giữa môi trường và xác định quy tắc nào đã được áp dụng.
- Tạo artifact/bundle bất biến, gắn digest và chữ ký.
- Phát hành có kiểm soát tới CI admission, release controller, IAM hoặc deployment platform.
- Rollback về version đã biết khi policy mới gây lỗi hoặc làm giảm bảo vệ.
- Audit ai đề xuất, review, approve, phát hành và thay đổi quyền policy.

Policy as code không tự động bảo đảm policy đúng. Một rule sai nhưng được test bằng ví dụ không đủ sẽ thực thi sai một cách nhất quán. Cần threat model, owner, test case đại diện và review độc lập.

## 2. Phân biệt policy code, policy data và policy decision

Ba thành phần cần được quản trị riêng:

| Thành phần | Nội dung | Ví dụ | Kiểm soát chính |
|---|---|---|---|
| Policy code | Logic quyết định | Rego rule chặn deploy khi provenance không hợp lệ | Review, test, version và signer |
| Policy data | Dữ liệu mà rule sử dụng | Danh sách workflow được phép, severity threshold, environment mapping | Owner, schema, source và access control |
| Policy decision | Kết quả đánh giá một request cụ thể | Allow/deny, lý do, policy version và input reference | Decision log, correlation và evidence |

Thay đổi dữ liệu policy cũng có thể làm giảm bảo vệ dù không sửa code. Ví dụ, thêm một workflow vào allowlist, nâng ngưỡng severity được phép hoặc kéo dài exception đều là thay đổi policy cần review tương ứng.

Không cho pipeline ứng dụng tự ghi policy data dùng để đánh giá chính pipeline đó. Allowlist workflow, runner, signer và deploy target cần nằm trong nguồn quản trị có trust boundary độc lập.

## 3. Xác định phạm vi và loại policy

Trước khi tạo policy repository, xác định những quyết định nào cần được chuẩn hóa và hệ thống nào thực thi chúng.

Các nhóm policy thường gặp:

- **Source/workflow policy:** repository, protected branch/tag, workflow revision, reusable workflow, action/plugin và trigger được phép.
- **Identity/permission policy:** token scope, OIDC issuer/audience/subject, service account, IAM role và quyền resource.
- **Runner policy:** pool, image digest, executor, isolation, network, labels và lifecycle.
- **Build policy:** dependency integrity, toolchain, reproducibility, build isolation và provenance.
- **Artifact/release policy:** digest, signature, SBOM, vulnerability evidence, license và registry immutability.
- **Deployment policy:** target allowlist, environment approval, rollout, migration, rollback và deployment identity.
- **Exception policy:** scope, owner, approver, expiry, compensating control và điều kiện thu hồi.
- **Audit policy:** event bắt buộc, retention, integrity, access và telemetry health.

Một policy nên có một mục đích rõ và có thể được thực thi ở điểm phù hợp. Không gom mọi logic vào một file khổng lồ khiến thay đổi nhỏ phải cấp quyền sửa toàn bộ control plane.

## 4. Thiết kế policy repository và trust boundary

Policy repository chứa logic hoặc dữ liệu có thể quyết định quyền của pipeline. Bảo vệ repository này tương đương bảo vệ một thành phần điều khiển bảo mật.

Yêu cầu tối thiểu:

- Repository riêng hoặc thư mục được bảo vệ với ownership rõ ràng.
- Chỉ nhóm policy maintainer được đề xuất thay đổi policy code và policy data.
- Bật protected branch/ruleset, required review và status check do hệ thống tin cậy quản lý.
- Dùng CODEOWNERS hoặc cơ chế tương đương cho policy, schema, allowlist và exception directory.
- Không cho bot triển khai tự động có quyền tự approve thay đổi do chính nó tạo.
- Không cho pipeline ứng dụng ghi trực tiếp vào policy repository.
- Bảo vệ tag/release ref và ngăn ghi đè policy version đã phát hành.
- Ghi audit mọi thay đổi membership, permission, branch protection và deploy key.
- Tách quyền quản trị repository khỏi quyền ký/phát hành policy bundle khi có thể.

Nếu policy repository nằm trong cùng tổ chức, vẫn cần kiểm tra actor và trust condition. Một repository nội bộ không mặc nhiên đáng tin nếu contributor bên ngoài hoặc workflow không tin cậy có thể ghi vào đó.

### Tách policy authoring và policy consumption

Pipeline ứng dụng chỉ nên đọc policy bundle đã phát hành. Nó không cần quyền sửa policy source, thay allowlist hoặc tạo exception. Policy engine có thể cache bundle đã xác minh, nhưng cần kiểm tra version/freshness và không tự động fallback sang policy cũ khi không có quyết định được phê duyệt.

## 5. Quyền thay đổi policy và separation of duties

Không nên để một người hoặc một service principal có thể tự sửa, tự approve và tự phát hành policy production. Tách vai trò theo mức ảnh hưởng.

| Vai trò | Quyền phù hợp | Không nên mặc định có |
|---|---|---|
| Policy author | Tạo branch/PR và đề xuất policy change | Tự approve hoặc phát hành production policy |
| Policy reviewer | Review logic, test, threat impact và data changes | Sửa trực tiếp protected branch |
| Security approver | Chấp thuận thay đổi ảnh hưởng security baseline | Tự triển khai ngoài quy trình audit |
| Policy release operator | Phát hành bundle đã được approve và ký | Thay đổi source hoặc bỏ qua test |
| Policy engine identity | Đọc bundle đã phát hành và evaluate | Ghi policy source hoặc cấp quyền admin |
| Platform administrator | Vận hành policy infrastructure theo change control | Tự miễn trừ kiểm soát mà không có audit |
| Auditor | Đọc history, evidence và decision logs | Sửa policy hoặc xóa bằng chứng |

Đối với thay đổi có thể nới quyền, thêm signer, giảm scan requirement hoặc mở rộng production target, yêu cầu review độc lập của security owner. Thay đổi policy engine, trust root hoặc signing key cần quy trình đặc biệt và có thể yêu cầu hai người phê duyệt.

### Quyền phải được kiểm tra ở control plane

CODEOWNERS hoặc reviewer list trong repository chỉ có tác dụng nếu nền tảng thực thi. Kiểm tra quyền bypass admin, quyền sửa ruleset, quyền thay required check, quyền quản lý app/token và quyền xóa audit. Nếu administrator có thể bypass, phải ghi nhận và cảnh báo mỗi lần sử dụng.

## 6. Quy trình thay đổi policy

Một thay đổi policy nên đi qua quy trình chuẩn từ đề xuất tới phát hành:

1. Tạo change request mô tả mục tiêu, lý do, phạm vi và threat/control liên quan.
2. Mở pull request với diff rõ ràng cho policy code và policy data.
3. Validate schema, format, dependency và policy bundle structure.
4. Chạy unit test, regression test, negative test và test compatibility.
5. Đánh giá tác động lên các nhóm pipeline, release và environment đang dùng policy.
6. Review bởi policy owner và security approver phù hợp.
7. Merge vào protected branch sau khi required checks đạt.
8. Build policy bundle bất biến, tạo digest và provenance.
9. Ký bundle bằng signing identity được quản lý riêng.
10. Promote qua staging/canary rồi production theo release policy.
11. Ghi nhận policy version/digest ở từng enforcement point.
12. Theo dõi decision, false positive, deny spike và drift; rollback nếu cần.

Không phát hành trực tiếp từ branch của người đề xuất. Bundle production phải được build từ revision đã merge và xác minh nguồn gốc.

## 7. Schema và cấu trúc policy

Schema định nghĩa cấu trúc dữ liệu hợp lệ, kiểu, field bắt buộc, enum và version. Schema giúp phát hiện cấu hình sai trước khi policy được dùng.

Ví dụ cấu trúc policy:

```yaml
apiVersion: security.example.internal/v1
kind: PipelinePolicy
metadata:
  name: production-release
  version: 4
  owner: platform-security
  effectiveFrom: "<UTC_TIMESTAMP>"
spec:
  source:
    repositories:
      - "scm.example.internal/platform/payments-api"
    protectedRefs:
      - "refs/heads/main"
    allowedWorkflowDigests:
      - "sha256:<WORKFLOW_DIGEST>"
  artifact:
    requireDigest: true
    requireVerifiedProvenance: true
    requireSbom: true
    requireCurrentSecurityEvidence: true
  deployment:
    environments:
      - staging
      - production
    productionApprovalCount: 2
    requireDigestBoundApproval: true
  exceptions:
    requireOwner: true
    requireExpiry: true
```

Đây là ví dụ minh họa, không phải schema tiêu chuẩn. Cần định nghĩa chính xác kiểu dữ liệu, semantics của từng field, nguồn xác minh và default behavior. Placeholder digest không phải giá trị hợp lệ để triển khai. Field không biết hoặc version không hỗ trợ nên bị từ chối trong policy strict, thay vì bị bỏ qua âm thầm.

### Default phải an toàn

Không để field thiếu tự động có nghĩa `allow`. Ví dụ, nếu `requireVerifiedProvenance` không có, policy engine không nên suy ra rằng provenance không cần thiết. Dùng schema bắt buộc, default deny cho hành động đặc quyền và trạng thái `UNKNOWN` khi không đủ dữ liệu.

## 8. Viết policy theo hướng deny by default

Policy nên mô tả điều kiện cho phép rõ ràng và từ chối khi dữ liệu quan trọng thiếu hoặc không thể xác minh.

Các nguyên tắc:

- Allowlist resource/identity cụ thể thay vì wildcard rộng.
- Từ chối workflow, runner, signer hoặc target không nhận diện được.
- Tách `allow`, `deny` và `unknown`; không gộp lỗi đánh giá thành allow.
- Không tin boolean hoặc claim do caller tự gửi nếu chưa xác minh nguồn.
- Kiểm tra effective permission ở hệ thống đích, không chỉ đọc YAML.
- Policy decision phải có reason code để người vận hành hiểu vì sao bị từ chối.
- Với lỗi policy engine hoặc thiếu bundle, hành động đặc quyền fail closed.
- Có quy trình break-glass riêng thay vì thêm ngoại lệ tổng quát vào rule chính.

Fail closed cần được thiết kế để không gây gián đoạn ngoài ý muốn cho mọi thao tác. Có thể cho phép tác vụ read-only/report-only tiếp tục trong một số trường hợp, nhưng không cấp publish, signing hoặc production deployment khi policy không thể được xác minh.

## 9. Ví dụ OPA/Rego cho quyết định triển khai

OPA/Rego là một cách triển khai policy as code. Ví dụ sau minh họa các điều kiện tối thiểu để cho phép deploy production:

```rego
package pipeline.production

default allow := false

allow if {
    input.request.environment == "production"
    input.source.repository_id == data.trusted.repositories[_]
    input.source.ref in data.trusted.production_refs
    input.workflow.digest in data.trusted.workflow_digests
    input.runner.pool in data.trusted.production_runner_pools
    input.artifact.digest == input.provenance.subject_digest
    input.provenance.verified == true
    input.security_gate.result == "pass"
    input.security_gate.policy_version == data.policy.security_gate_version
    input.approval.verified == true
    input.approval.artifact_digest == input.artifact.digest
    input.approval.environment == "production"
}

deny contains "artifact_digest_mismatch" if {
    input.artifact.digest != input.provenance.subject_digest
}

deny contains "approval_not_bound_to_artifact" if {
    input.approval.artifact_digest != input.artifact.digest
}
```

Đây là ví dụ khái niệm. Trong triển khai thực tế, `verified` không được chấp nhận chỉ vì caller đặt thành `true`; verifier phải xác minh chữ ký/attestation và tạo input đáng tin. Data allowlist cần được quản trị độc lập. Cần test trường hợp input thiếu field, type sai, duplicate claim, expired approval và policy data không có chữ ký.

### Tách policy evaluation khỏi evidence verification

OPA có thể đánh giá dữ liệu đã được xác minh, nhưng không tự động xác minh mọi chữ ký hoặc chứng minh nguồn của artifact. Xây bước verifier đáng tin để kiểm tra attestation, signer, issuer, source, workflow và digest; sau đó đưa kết quả có nguồn gốc vào policy input. Ghi reference tới raw evidence để audit.

## 10. Kiểm thử policy

Policy test phải xác minh cả trường hợp được phép lẫn trường hợp cần từ chối. Một bộ test chỉ có positive case có thể bỏ sót rule bị nới quá rộng.

Các loại test:

- Schema validation: thiếu field, field lạ, sai type, sai version và dữ liệu vượt giới hạn.
- Unit test: mỗi rule allow/deny có input tối thiểu và kết quả mong đợi.
- Negative test: source/ref, runner, signer, digest, environment hoặc approval không hợp lệ.
- Regression test: bảo đảm hành vi cũ không thay đổi ngoài dự kiến.
- Boundary test: timestamp hết hạn, severity threshold, scope wildcard và danh sách rỗng.
- Mutation test: cố bỏ điều kiện, đảo phép so sánh hoặc đổi default; test phải phát hiện.
- Integration test: policy engine, identity provider, artifact verifier và deployment controller phối hợp đúng.
- Compatibility test: policy version mới xử lý input từ client/version đang được hỗ trợ.
- Performance test: đánh giá latency, cache và tải khi policy được gọi ở admission path.

### Ví dụ test table

| Trường hợp | Kết quả mong đợi |
|---|---|
| Workflow digest nằm trong allowlist, artifact/provenance khớp, approval hợp lệ | Allow |
| Workflow digest không được nhận diện | Deny |
| Artifact digest khác provenance subject | Deny |
| Approval thuộc digest khác | Deny |
| Approval hết hạn hoặc sai environment | Deny |
| Security gate report thiếu policy version | Unknown/Deny theo action |
| Runner thuộc pool P0 yêu cầu production deploy | Deny |
| Policy bundle không có chữ ký hợp lệ | Không nạp bundle |
| Policy engine timeout khi deploy | Fail closed |
| Policy input chứa field lạ hoặc type sai | Reject/Unknown |
| Exception hết hạn | Deny hoặc quay về baseline |

## 11. Static analysis và lint policy

Ngoài test hành vi, kiểm tra policy source để phát hiện cấu trúc nguy hiểm:

- Rule allow quá rộng hoặc wildcard trên repository, subject, environment hay resource.
- `default allow` cho hành động đặc quyền.
- Điều kiện quan trọng bị bỏ qua khi input thiếu field.
- Exception không có expiry hoặc scope.
- Policy data chứa token/secret hoặc dữ liệu cá nhân không cần thiết.
- Dependency của policy engine/plugin không được pin.
- Rule không có test hoặc test không bao phủ deny path.
- Debug logging có thể ghi toàn bộ input chứa dữ liệu nhạy cảm.
- Policy bundle include file từ nguồn mutable hoặc không được xác minh.

Lint rule nên có owner và version. Không để chính policy author tự sửa lint requirement để làm thay đổi của mình pass. Required check nên được quản lý ở repository/platform có trust độc lập.

## 12. Quản lý dependency và toolchain của policy

Policy engine, plugin, schema validator, test framework và build tool đều là dependency của trust root. Nếu chúng bị thay đổi, kết quả policy có thể thay đổi dù source policy không đổi.

- Pin dependency theo version và checksum/digest.
- Ghi engine version, plugin version, schema version và build environment.
- Scan dependency và license theo policy nền tảng.
- Tách quyền tải dependency khỏi quyền publish policy bundle.
- Không tải plugin tùy ý trong thời gian policy evaluation production.
- Dùng runner/toolchain riêng cho policy release.
- Tạo SBOM/provenance cho policy bundle nếu bundle điều khiển hành động đặc quyền.
- Kiểm tra tương thích khi nâng engine; chạy toàn bộ regression/mutation tests.

Nếu engine version thay đổi, cùng một policy source có thể tạo kết quả khác. Ghi engine version trong decision record để tái hiện quyết định.

## 13. Build, ký và phát hành policy bundle

Policy source được merge chưa phải policy production. Cần một quy trình build và release riêng để tạo bundle có integrity.

Một luồng chuẩn:

1. Checkout policy source từ protected commit SHA.
2. Validate schema và dependency lock.
3. Chạy unit, negative, regression, mutation và compatibility tests.
4. Build bundle theo format/version được hỗ trợ.
5. Tạo digest và provenance gắn source commit, workflow revision, engine/schema version.
6. Ký bundle bằng signing service/KMS hoặc workload identity được quản lý riêng.
7. Upload vào policy registry có immutability và access control.
8. Ghi release record, approver, policy version và digest.
9. Promote bundle đã ký qua staging/canary tới production.
10. Xác minh digest/chữ ký tại mỗi enforcement point trước khi nạp.

Không dùng private signing key lưu trong repository variable dài hạn. Không cho job chạy trên pull request ký policy bundle production. Signing identity chỉ được cấp cho release job từ workflow/ref được bảo vệ và sau approval.

### Policy bundle bất biến

Một version đã phát hành phải được tham chiếu bằng digest hoặc immutable version ID. Không ghi đè bundle cũ dưới cùng version. Nếu cần sửa, phát hành version mới và ghi quan hệ thay thế. Consumer phải biết chính xác bundle nào đang được nạp.

## 14. Promotion giữa môi trường

Policy cần được kiểm tra trong môi trường staging trước khi áp dụng rộng. Promotion nên dùng cùng một bundle digest, không build lại policy ở mỗi môi trường.

| Môi trường | Mục tiêu | Kiểm soát |
|---|---|---|
| Development | Phát triển và thử nghiệm rule | Dữ liệu giả lập, không có quyền quyết định production |
| Policy test | Chạy test fixtures và integration | Engine/version cố định, test evidence được lưu |
| Staging/canary | Quan sát decision trên workload đại diện | Shadow/report mode có giới hạn, không nới control hiện hữu |
| Production | Enforcement thật | Bundle đã ký, approval, rollout và rollback plan |

Canary có thể chạy policy mới ở chế độ shadow để so sánh quyết định với version hiện tại. Nếu policy mới định từ chối một số request hợp lệ hoặc cho phép request vốn bị chặn, cần triage trước khi promote. Shadow mode không được dùng để cấp quyền thật.

## 15. Rollback policy an toàn

Rollback policy là thao tác đặc quyền vì có thể đưa hệ thống về rule cũ. Một version cũ có thể chứa lỗ hổng hoặc allowlist đã lỗi thời.

Quy trình rollback:

- Xác định sự cố và policy version/digest gây ảnh hưởng.
- Chọn version trước đó còn được security owner phê duyệt và chưa bị thu hồi.
- Kiểm tra version đó có còn phù hợp threat, signer, trust root và resource inventory hiện tại không.
- Phê duyệt rollback theo separation of duties.
- Promote bundle cũ theo quy trình ký/xác minh bình thường.
- Ghi lý do, actor, target, digest trước/sau và thời điểm.
- Theo dõi decision và kiểm tra lại pipeline/release bị ảnh hưởng.
- Tạo bản sửa mới và phát hành thay thế; không để rollback tạm thời kéo dài vô hạn.

Không rollback bằng cách tắt policy engine hoặc đặt default allow. Nếu bundle hiện tại không tải được, enforcement point phải dùng last-known-good bundle đã được phê duyệt theo freshness policy hoặc từ chối hành động đặc quyền.

## 16. Quyền thay đổi policy data và allowlist

Policy data có thể nguy hiểm ngang policy code. Ví dụ thêm repository vào danh sách trusted, cho phép signer mới, thêm runner pool production hoặc tăng severity threshold.

Đối với mỗi loại dữ liệu, xác định:

- Nguồn authority và owner.
- Ai được tạo, sửa, xóa và approve.
- Schema và constraint hợp lệ.
- Có cần review security/platform không.
- Cách chứng minh thay đổi có lý do và phạm vi đúng.
- Cách version hóa và khôi phục dữ liệu trước.
- Hệ thống nào được phép đọc và cache.

Không cho repository tự khai mình là trusted bằng file metadata trong chính repository đó. Không cho workflow PR thêm signer hoặc runner vào allowlist. Nếu cần onboarding repository, dùng quy trình đăng ký có owner, review và evidence riêng.

## 17. Quản lý exception bằng policy as code

Exception nên là record có schema và lifecycle, không phải comment trong workflow hoặc điều kiện tạm thời được hardcode.

Một exception record cần:

- ID duy nhất và control được miễn trừ.
- Pipeline/project/job/environment/resource cụ thể.
- Owner, approver và change/risk reference.
- Lý do, impact và compensating control.
- Ngày bắt đầu, expiry và lịch review.
- Điều kiện thu hồi sớm.
- Policy version áp dụng và audit history.

Policy engine phải kiểm tra expiry, scope và approver từ nguồn dữ liệu được bảo vệ. Không chấp nhận `exception=true` do caller gửi. Không cho exception làm mất các yêu cầu không thể miễn trừ như integrity của artifact hoặc xác minh identity, trừ khi có quy trình incident/break-glass được phê duyệt riêng.

### Không mở rộng exception ngoài phạm vi

Một exception cho staging không áp dụng production. Một exception cho một workflow revision không áp dụng mọi workflow trong repository. Nếu source, artifact digest, runner pool hoặc risk context thay đổi, cần đánh giá lại exception.

## 18. Quản trị quyền sửa policy trong GitHub

Với GitHub, có thể dùng protected branch/ruleset, required reviews, CODEOWNERS và required status checks để kiểm soát policy repository.

Ví dụ CODEOWNERS:

```text
# Policy code and policy data require platform-security review.
/policies/                 @org/platform-security
/data/trust-allowlists/    @org/platform-security @org/iam-owners
/schemas/                  @org/platform-security
/exceptions/               @org/security-risk-approvers
/.github/workflows/        @org/platform-security
```

Tên team là placeholder cần thay bằng team thực tế. Cấu hình ruleset để yêu cầu review từ code owner và ít nhất một reviewer độc lập; áp dụng required checks do hệ thống quản lý. Giới hạn quyền bypass ruleset, xóa branch/tag và thay CODEOWNERS. Audit mọi thay đổi team membership và ruleset.

### Không tin workflow kiểm tra do chính PR định nghĩa

Nếu PR có thể sửa workflow để bỏ policy test, required check phải được cấu hình ở control plane và chạy từ workflow/reusable workflow được bảo vệ. Với thay đổi policy workflow, review bởi owner của pipeline security. Không cho bot có quyền write tự merge PR do chính nó tạo nếu chưa có approval độc lập.

## 19. Quản trị policy trong GitLab và Jenkins

GitLab:

- Bảo vệ branch/tag chứa policy và cấu hình approval rule cho policy path.
- Giới hạn Maintainer/Owner và quyền quản trị group/project variables.
- Bảo vệ runner, environment, CI/CD variable và job token allowlist.
- Theo dõi include template và component reference; pin version/revision.
- Không cho pipeline merge request thay đổi policy rồi tự cập nhật baseline trusted.
- Dùng audit events để theo dõi membership, protected branch, runner và variable changes.

Jenkins:

- Lưu shared library/policy source trong repository được bảo vệ và pin revision.
- Giới hạn quyền Configure, Script Approval, Manage Credentials và plugin management.
- Tách folder/job policy release khỏi job validation của contributor.
- Quản lý plugin/engine version và agent image qua change control.
- Ghi lại người approve input/release, thay đổi job configuration và credential access.
- Không để Jenkinsfile từ PR chạy với quyền sửa policy hoặc ký bundle.

Chi tiết feature phụ thuộc phiên bản và cấu hình nền tảng. Cần xác minh effective permission và audit behavior trong instance thực tế, không chỉ dựa vào tên role hoặc UI setting.

## 20. Bảo vệ policy engine và enforcement point

Policy source có thể an toàn nhưng policy engine bị thay đổi hoặc enforcement point nạp bundle sai thì quyết định vẫn không đáng tin.

Kiểm soát engine:

- Engine binary/container image có digest, provenance và patch process.
- Config engine và plugin được quản lý bằng code và review.
- Chỉ nạp bundle từ registry/source được allowlist.
- Xác minh chữ ký/digest trước khi nạp và ghi version đang chạy.
- Giới hạn quyền đọc bundle; engine không có quyền sửa policy source.
- Ghi decision log có policy version, input reference và reason code.
- Không log secret hoặc toàn bộ input nhạy cảm.
- Health check và telemetry phát hiện engine/bundle stale hoặc không hoạt động.
- Fail closed cho publish/sign/deploy khi policy không thể xác minh.

### Quyết định policy cần có thể tái hiện

Lưu policy bundle digest, engine version, schema version, input/evidence references, decision và timestamp. Nếu cần giữ input đầy đủ, redact secret và dữ liệu nhạy cảm. Một decision record chỉ ghi `allow=true` mà không ghi policy version hoặc reason không đủ cho audit.

## 21. Policy cache và freshness

Cache policy bundle có thể giảm latency, nhưng policy cũ có thể tiếp tục cho phép một hành động đã bị cấm.

- Cache theo immutable digest/version, không theo tag mutable.
- Ghi thời điểm fetch, thời điểm xác minh và version đang hoạt động.
- Có TTL/freshness requirement theo mức rủi ro.
- Khi policy bị revoke, có cơ chế invalidation hoặc denylist version.
- Không tự động dùng bundle mới nhất nếu chữ ký hoặc provenance không hợp lệ.
- Nếu registry không truy cập được, chỉ dùng last-known-good trong khoảng thời gian được policy phê duyệt.
- Sau TTL, hành động đặc quyền phải dừng nếu không thể xác minh policy mới.
- Theo dõi enforcement point nào đang dùng version cũ.

Không dùng cache stale vô thời hạn để tăng availability. Với thao tác read-only, có thể có fallback được đánh giá; với production deploy hoặc quyền admin, freshness cần nghiêm ngặt hơn.

## 22. Audit thay đổi và quyết định policy

Audit cần nối thay đổi source với bundle được phát hành và quyết định đã áp dụng.

Ghi nhận:

- Change request, PR/MR ID, author, reviewer, approver và thời điểm.
- Repository ID, source commit SHA, policy file/path và diff digest.
- Schema version, policy engine version, dependency/toolchain version.
- Test suite/version, kết quả test và coverage quan trọng.
- Bundle digest, provenance, signer identity và registry reference.
- Approval/release record, rollout stage và environment.
- Enforcement point, policy version/digest đang chạy và decision result.
- Exception được thêm/sửa/xóa và người phê duyệt.
- Rollback/revoke event, lý do, actor và version thay thế.

Audit store cần nằm ngoài quyền xóa/sửa của policy author và policy release job. Ghi raw event, normalized event và correlation ID. Không ghi secret, private key hoặc token trong diff/log.

## 23. Theo dõi drift và policy không được áp dụng

Policy as code không đảm bảo mọi hệ thống đều đang dùng policy mới nhất. Một enforcement point có thể mất kết nối, cache quá hạn, nạp sai bundle hoặc bị thay đổi config ngoài source control.

Continuous assessment nên kiểm tra:

- Bundle digest đang chạy có nằm trong release inventory không.
- Engine version và config có đúng baseline không.
- Enforcement point có verify signature và freshness không.
- Có pipeline nào bypass policy hoặc gọi trực tiếp hệ thống đích không.
- Policy decision log có đủ và gửi tới audit store không.
- Allowlist/exception data có thay đổi ngoài quy trình không.
- Bundle version bị revoke còn được sử dụng không.
- Có enforcement point chưa nhận policy update hoặc đang chạy version cũ không.

Khi phát hiện drift, xác định impact và capability bị ảnh hưởng. Có thể quarantine enforcement point, chặn hành động đặc quyền hoặc khôi phục config qua release đã review. Không tự động ghi trạng thái hiện tại thành baseline mới.

## 24. Thay đổi khẩn cấp và break-glass policy

Một sự cố có thể yêu cầu sửa policy nhanh, ví dụ revoke signer bị lộ hoặc chặn một workflow đang bị khai thác. Quy trình khẩn cấp phải nhanh nhưng vẫn giữ audit và kiểm soát quyền.

- Chỉ định incident commander hoặc security authority có quyền kích hoạt.
- Xác định policy/resource/action bị tác động và thời hạn khẩn cấp.
- Dùng thay đổi tối thiểu, scope hẹp và có người thứ hai review khi khả thi.
- Tạo record riêng, ghi lý do, actor, approver và evidence.
- Ký và phát hành policy hotfix bằng identity khẩn cấp được quản lý.
- Xác minh bundle và rollout tới enforcement point cần thiết.
- Thu hồi credential/quyền break-glass ngay khi hoàn tất.
- Hậu kiểm, chuyển thay đổi thành PR chính thức và chạy regression test.
- Đánh giá các decision/deployment đã xảy ra trong thời gian khẩn cấp.

Không dùng break-glass để bỏ mọi policy hoặc đặt `default allow`. Nếu cần chặn khẩn cấp, có thể phát hành deny rule hẹp và có expiry/review; mọi bypass phải được audit.

## 25. Kiểm thử end-to-end quy trình policy

Kiểm thử toàn bộ lifecycle, không chỉ hàm evaluate:

1. Author không có quyền tự approve thay đổi policy của chính mình.
2. PR thiếu code owner review không thể merge.
3. Policy test thất bại khiến required check fail.
4. Thay đổi allowlist hoặc exception đi qua reviewer phù hợp.
5. Release job chỉ chạy từ protected revision và không nhận source từ PR.
6. Bundle được ký; thay một byte làm digest/signature verification fail.
7. Enforcement point từ chối bundle unsigned, revoked hoặc stale quá TTL.
8. Policy engine timeout không cho phép publish/deploy.
9. Rollback chỉ dùng version đã được phê duyệt và không bị revoke.
10. Audit record nối được PR, commit, bundle digest, signer, rollout và decision.

Thêm test cho quyền admin bypass, thay đổi membership reviewer, đổi CODEOWNERS, sửa required check và thay workflow release. Các test này xác minh trust boundary của quy trình quản trị, không chỉ logic policy.

## 26. Metrics quản trị policy

Theo dõi chất lượng và độ bao phủ:

- Tỷ lệ policy có owner, approver, version và lịch review.
- Tỷ lệ policy code/data được test và có negative/mutation coverage.
- Tỷ lệ policy bundle có provenance, signature và immutable digest.
- Số enforcement point đang chạy bundle stale hoặc không xác minh được.
- Thời gian từ merge tới promotion production.
- Tỷ lệ policy change có review security khi cần.
- Số lần dùng admin bypass hoặc break-glass.
- Số exception còn hiệu lực, sắp hết hạn và quá hạn.
- Số decision `UNKNOWN`, `DENY` và lỗi engine theo policy version.
- Thời gian phát hiện và khắc phục policy drift.
- Số lần rollback/hotfix và nguyên nhân.
- Tỷ lệ deployment có thể truy vết tới policy digest đã áp dụng.

Không tối ưu tốc độ phát hành bằng cách bỏ review hoặc rút ngắn test bảo mật. Nếu promotion quá chậm, cải thiện test, ownership và automation mà vẫn giữ approval cần thiết.

## 27. Các lỗi quản trị thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Policy nằm rải rác trong workflow | Khó xác định rule có hiệu lực | Quản lý source và version tập trung |
| Policy author tự approve và release | Một người có thể nới control toàn hệ thống | Separation of duties và approval độc lập |
| Chỉ bảo vệ policy code, không bảo vệ policy data | Allowlist/threshold bị sửa mà không review | Quản trị data như code và audit |
| Required check do PR tự định nghĩa | PR có thể bỏ kiểm tra của chính nó | Enforcement ở control plane độc lập |
| Policy bundle dùng tag mutable | Consumer có thể nạp nội dung khác | Immutable digest và signature verification |
| Không test deny/unknown path | Thiếu dữ liệu có thể bị hiểu là allow | Default deny và negative test |
| Tin boolean do caller gửi | Evidence giả có thể qua gate | Verifier độc lập và input có nguồn |
| Engine/plugin không pin | Kết quả policy thay đổi ngoài dự kiến | Pin dependency, record version và scan |
| Cache policy vô thời hạn | Rule bị thu hồi vẫn có hiệu lực | TTL, revocation và freshness check |
| Rollback về policy đã lỗi thời | Mở lại lỗ hổng cũ | Kiểm tra version, threat và approval trước rollback |
| Exception không có expiry | Bypass trở thành vĩnh viễn | Schema bắt buộc expiry và auto re-evaluation |
| Không audit policy decision | Không giải thích được vì sao deploy được phép | Decision record và correlation ID |

## 28. Checklist quản lý policy as code

- [ ] Policy repository có owner và trust boundary độc lập với pipeline ứng dụng.
- [ ] Policy code, data, schema, allowlist và exception đều được bảo vệ.
- [ ] Quyền author, reviewer, approver, release operator và auditor được tách.
- [ ] Branch protection, CODEOWNERS và required checks được enforcement ở control plane.
- [ ] Policy change có change request, threat impact và review phù hợp.
- [ ] Schema strict, versioned và từ chối field/type không hỗ trợ.
- [ ] Default deny cho hành động đặc quyền; `UNKNOWN` không được coi là allow.
- [ ] Unit, negative, regression, mutation, integration và compatibility tests được chạy.
- [ ] Policy engine, plugin, schema và toolchain được pin và inventory.
- [ ] Bundle được build từ protected commit, có digest, provenance và chữ ký.
- [ ] Bundle version bất biến và promotion dùng cùng digest.
- [ ] Enforcement point xác minh signer, digest, version và freshness.
- [ ] Decision log có policy version, reason code và evidence reference.
- [ ] Exception có scope, owner, approver, compensating control và expiry.
- [ ] Rollback dùng version còn được phê duyệt; break-glass có hậu kiểm.
- [ ] Continuous assessment phát hiện stale bundle, bypass và policy drift.
- [ ] Audit store nằm ngoài quyền sửa/xóa của policy author và release job.

## 29. Câu hỏi tự đánh giá

1. Policy code và policy data đang nằm ở đâu, ai có quyền sửa và ai có quyền phát hành?
2. Một người có thể tự tạo PR, approve và deploy policy production không?
3. Allowlist repository, workflow, runner, signer và target có được review như policy code không?
4. Nếu policy input thiếu evidence hoặc chứa field không biết, engine trả về gì?
5. Làm sao chứng minh policy bundle đang chạy đúng là bundle đã được review và ký?
6. Enforcement point có thể dùng policy cache stale vô thời hạn không?
7. Policy engine có thể bị workflow ứng dụng sửa config hoặc thay bundle source không?
8. Exception có được kiểm tra scope và expiry từ nguồn authority không?
9. Khi rollback, ai xác nhận version cũ vẫn an toàn và phù hợp threat hiện tại?
10. Audit có nối được policy change, test evidence, approval, bundle digest, signer, rollout và deployment decision không?

Quản lý chính sách dưới dạng mã giúp các quy tắc bảo vệ pipeline trở nên có version, có thể review, test và phát hành nhất quán. Khi quyền thay đổi policy được tách biệt, bundle có nguồn gốc và chữ ký, enforcement point xác minh version/freshness, còn exception và rollback được kiểm toán, policy trở thành một control plane đáng tin cậy cho toàn bộ CI/CD.
