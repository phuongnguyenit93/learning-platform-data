# Xây dựng chính sách theo loại thay đổi và mức ảnh hưởng

Một thay đổi trong pipeline không tạo ra cùng một mức rủi ro. Sửa chính tả trong tài liệu, cập nhật một thư viện ứng dụng, thay đổi workflow có quyền ghi registry và sửa trust policy của hệ thống ký đều cần được review, nhưng mức kiểm chứng và phê duyệt phải khác nhau. Nếu áp dụng một bộ security gate giống nhau cho mọi thay đổi, nhóm phát triển có thể bị chậm bởi kiểm tra không liên quan, trong khi những thay đổi có thể mở rộng quyền hoặc vượt qua ranh giới tin cậy lại không được kiểm soát đủ sâu.

Trong phần **Cổng kiểm soát** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **xây dựng chính sách theo loại thay đổi và mức ảnh hưởng**. Mục tiêu là phân loại chính xác nội dung thay đổi, đánh giá phạm vi ảnh hưởng và áp dụng các gate tương ứng. Quyết định phải dựa trên bằng chứng của đúng commit và đúng artifact, có ngưỡng chặn rõ ràng, có owner chịu trách nhiệm và có quy trình ngoại lệ được kiểm toán.

## 1. Vì sao security gate cần nhận biết loại thay đổi?

Một pull request có thể chạm vào nhiều vùng của hệ thống:

- Mã ứng dụng có thể tạo lỗ hổng trong sản phẩm.
- File workflow có thể thay đổi quyền token, secret, runner, trigger hoặc điều kiện publish.
- Dependency và lockfile có thể đưa mã bên thứ ba vào build.
- Dockerfile và build script có thể thay đổi toolchain, image nền hoặc lệnh được thực thi.
- Runner configuration có thể mở rộng network access, quyền host hoặc khả năng tái sử dụng workspace.
- Secret, OIDC trust và signing policy có thể thay đổi danh tính được phép truy cập tài nguyên.
- Artifact/registry policy có thể cho phép ghi đè, xóa hoặc tải package.
- IaC và deployment manifest có thể thay đổi hạ tầng, quyền cloud hoặc môi trường production.

Các thay đổi này tác động tới tài sản và ranh giới tin cậy khác nhau. Ví dụ, cập nhật thư viện xử lý ảnh có thể cần SCA, test và đánh giá reachability. Thay đổi workflow cấp `id-token: write` có thể cho phép job nhận OIDC token, nên cần review security owner, xác minh trust policy và kiểm tra nơi token được sử dụng. Thay đổi policy ký cần xác minh cả key administrator lẫn signer identity; test ứng dụng thông thường không đủ.

Một gate hiệu quả phải trả lời ba câu hỏi:

1. **Thay đổi thuộc loại nào?** Xác định từ diff, dependency graph, workflow metadata và tài nguyên bị tác động.
2. **Nếu bị khai thác hoặc cấu hình sai, ảnh hưởng đến đâu?** Đánh giá đặc quyền, phạm vi truy cập, dữ liệu, môi trường và khả năng lan rộng.
3. **Bằng chứng nào đủ để chấp nhận?** Chọn review, test, scan, policy check, provenance, approval hoặc kiểm tra runtime tương ứng.

## 2. Phân loại thay đổi theo vùng kiểm soát

Nên duy trì taxonomy dùng chung cho repository và nền tảng CI/CD. Một thay đổi có thể thuộc nhiều nhóm; áp dụng tập gate hợp nhất và lấy mức rủi ro cao nhất.

| Loại thay đổi | Ví dụ | Rủi ro chính | Bằng chứng/gate phù hợp |
|---|---|---|---|
| Tài liệu và metadata | README, hướng dẫn, comment không ảnh hưởng build | Thấp nếu không được workflow tiêu thụ | Lint, link check, review thông thường |
| Mã ứng dụng | Source, test, API, business logic | Lỗ hổng ứng dụng, dữ liệu sai | SAST, unit/integration test, secret scan, SCA, DAST tùy hệ thống |
| Dependency | Manifest, lockfile, package source | Dependency bị chiếm, CVE, license, dependency confusion | SCA, lockfile/integrity, provenance package, license policy |
| Workflow/automation | Workflow YAML, reusable workflow, action reference, trigger | Token/secret exposure, workflow injection, quyền ghi ngoài ý muốn | Workflow lint, permission diff, action pinning, CODEOWNERS và review security |
| Build system/toolchain | Dockerfile, compiler, script, build args | Build bị thao túng, đầu vào mutable, artifact sai nguồn | Pin/digest, build isolation, SBOM, provenance và reproducibility checks |
| Runner/platform | Runner image, runner group, network, cache | Lateral movement, credential persistence, host compromise | Image/config scan, runner access review, isolation và lifecycle check |
| Identity/secrets/signing | OIDC trust, IAM role, secret mapping, KMS policy | Mở rộng danh tính, lộ secret, ký trái phép | IAM policy analysis, dual review, trust test, audit và rotation plan |
| Artifact/registry | Publish workflow, retention, immutable tag, ACL | Ghi đè artifact, lộ package, supply-chain compromise | Digest/provenance verify, registry policy, permission test |
| Infrastructure/deploy | IaC, Kubernetes, production environment | Privilege escalation, exposure, downtime, data loss | IaC scan, policy-as-code, plan review, approval và deployment verification |

Taxonomy cần được quản lý như policy code. Định nghĩa đường dẫn chỉ là tín hiệu đầu tiên: file mới, file được đổi tên, generated file, reusable workflow hoặc dependency được tham chiếu gián tiếp có thể không khớp một glob đơn giản. Nếu classifier không xác định được loại thay đổi, chuyển sang review có mức bảo vệ cao hơn cho đến khi có phân loại đáng tin.

## 3. Đánh giá mức ảnh hưởng thay vì chỉ đếm số file

Số file thay đổi không phản ánh mức rủi ro. Một dòng sửa trong trust policy có thể mở quyền ký cho hàng trăm repository; một thay đổi lớn trong tài liệu có thể không ảnh hưởng hệ thống chạy.

Đánh giá mỗi thay đổi theo các chiều sau:

- **Tài sản bị tác động:** source, dữ liệu, signing key, registry, cloud account, runner hoặc production service.
- **Đặc quyền:** thay đổi có thêm quyền đọc/ghi, quyền impersonate, OIDC, admin, deploy hoặc truy cập secret không?
- **Ranh giới tin cậy:** có cho mã từ fork, dependency, action hoặc artifact bên ngoài đi vào job có quyền cao không?
- **Phạm vi ảnh hưởng:** một package, một repository, một organization, nhiều tenant hay toàn bộ production?
- **Khả năng tiếp cận:** endpoint công khai, trigger tự động, người dùng nội bộ hay chỉ operator được kiểm soát?
- **Mức nhạy cảm dữ liệu:** dữ liệu công khai, nội bộ, PII, credential hay dữ liệu production?
- **Khả năng khai thác và mức độ phơi nhiễm:** có advisory đã biết, exploit đang được sử dụng, đường gọi có thể tiếp cận hoặc cấu hình mặc định nguy hiểm không?
- **Khả năng phục hồi:** có thể rollback nhanh, thu hồi credential, khôi phục artifact hoặc cần thao tác thủ công khó đảo ngược?
- **Chất lượng bằng chứng:** test và scan có chạy trên đúng commit/artifact không, có provenance và log đầy đủ không?

Có thể dùng thang điểm để hỗ trợ phân loại, nhưng không để phép cộng điểm che khuất điều kiện nghiêm trọng. Ví dụ, thay đổi mở rộng quyền signing hoặc cho phép fork workflow truy cập secret phải tự động nâng mức gate dù tổng điểm thấp.

Một ma trận tham khảo:

| Mức | Đặc điểm | Cách xử lý |
|---|---|---|
| L0 – Thấp | Không thay đổi executable path, quyền, dependency hoặc dữ liệu nhạy cảm | Kiểm tra định dạng và review thường lệ |
| L1 – Thông thường | Thay đổi ứng dụng trong phạm vi đã biết, không mở rộng quyền pipeline | Test và scan tiêu chuẩn; review owner của mã |
| L2 – Tăng cường | Thay đổi dependency, workflow, build input, runner hoặc IaC có tác động đáng kể | Thêm gate chuyên biệt, owner security/platform và bằng chứng provenance |
| L3 – Đặc quyền cao | Thay đổi secret, OIDC trust, signing key/policy, publish permission, runner admin hoặc production access | Review độc lập/dual approval, policy test, môi trường bảo vệ và audit bắt buộc |

Tên mức chỉ là quy ước. Tổ chức cần định nghĩa rõ tiêu chí, người có thẩm quyền và gate bắt buộc cho từng mức. Nếu một thay đổi thuộc nhiều mức, chọn mức cao nhất.

## 4. Ánh xạ loại thay đổi sang security gate

Ma trận gate giúp reviewer biết cần chạy và xem xét gì. Ví dụ:

| Loại thay đổi | Gate bắt buộc | Gate tăng cường khi ảnh hưởng cao |
|---|---|---|
| Mã ứng dụng | Unit/integration test, SAST, secret scan, SCA | DAST, fuzzing, threat review, kiểm thử authorization |
| Dependency | Lockfile check, SCA, license scan, integrity verification | Xác minh publisher/provenance, reachability, SBOM diff và approval |
| Workflow/action | YAML/schema lint, quyền token, pin action SHA, trigger review | CODEOWNERS security, workflow simulation, OIDC/secret flow review |
| Build/image/toolchain | Pin tool/image digest, scan image, SBOM, provenance | Reproducible build, isolated builder, independent attestation verification |
| Runner/platform | Baseline hardening, image scan, access/network review | Ephemeral runner test, admin approval, isolation validation |
| Identity/signing | IAM/trust policy validation, secret scan, audit config | Dual control, key policy review, negative tests và rotation/revocation plan |
| Artifact/registry | Digest check, provenance verify, ACL/immutability check | Publish dry-run, consumer verification, approval theo digest |
| IaC/deploy | IaC policy scan, plan review, config validation | Change advisory/owner approval, staging verification, rollback test |

Không phải mọi gate đều cần chạy trong mỗi pull request. Một số scan có thể chạy sớm để cung cấp feedback; một số kiểm tra chỉ có đủ dữ liệu sau build; gate phát hành cần xác minh đúng artifact sau khi đóng gói. Điều quan trọng là policy chỉ cho phép tiến tới bước tiếp theo khi các bằng chứng bắt buộc đã tồn tại và hợp lệ.

## 5. Xác định ngưỡng chặn có ý nghĩa

Một policy phải mô tả rõ điều kiện pass/fail. “Không có lỗ hổng nghiêm trọng” là chưa đủ nếu không định nghĩa nguồn severity, exploitability, scope và exception.

Các tín hiệu thường cần kết hợp:

- **Severity:** mức độ của finding theo chuẩn scanner hoặc taxonomy nội bộ.
- **Exploitability:** có exploit công khai/đang được sử dụng, cấu hình dễ khai thác hoặc đường gọi thực tế không?
- **Reachability:** dependency vulnerable có nằm trên code path được triển khai hay chỉ là thành phần không được gọi?
- **Exposure:** thành phần có thể truy cập từ Internet, tenant khác hoặc chỉ trong network hạn chế?
- **Privilege:** finding có thể dẫn đến đọc secret, ghi artifact, impersonate workload hoặc truy cập production không?
- **Data impact:** dữ liệu có thể bị đọc/sửa/xóa và mức nhạy cảm là gì?
- **Fix availability:** có bản vá, mitigation hoặc phiên bản thay thế được xác minh không?
- **Evidence confidence:** scanner có đủ context, có false positive đã được xác nhận hay kết quả không xác định?

Ví dụ quy tắc tham khảo:

- Chặn ngay nếu secret thật được phát hiện trong source/artifact hoặc token bị đưa vào log.
- Chặn nếu workflow cấp quyền ghi/publish/deploy cho job không được phê duyệt.
- Chặn nếu action/reusable workflow không đáp ứng pinning policy hoặc nguồn không nằm trong allowlist.
- Chặn release nếu provenance, signature hoặc digest không xác minh được.
- Chặn production nếu artifact đang triển khai khác digest đã được phê duyệt.
- Chặn hoặc yêu cầu xử lý khẩn cấp với vulnerability có exploit đang được sử dụng và đường ảnh hưởng tới thành phần exposed.
- Với finding severity cao nhưng không reachable, yêu cầu bằng chứng và quyết định có thời hạn thay vì tự động bỏ qua.

Không dùng một con số CVSS duy nhất làm quyết định cuối. CVSS mô tả một phần mức độ kỹ thuật; môi trường, exploitability, exposure, quyền và dữ liệu mới quyết định rủi ro vận hành.

## 6. Áp dụng gate theo giai đoạn của pipeline

Policy nên chia kiểm tra theo thời điểm để phản hồi sớm và tránh dùng kết quả cũ.

### Khi mở hoặc cập nhật pull request

Chạy kiểm tra nhanh: format/lint, secret scan, SAST cơ bản, SCA diff, workflow lint và phân loại thay đổi. Hiển thị finding gắn với file/commit để tác giả sửa sớm. Các gate bắt buộc phải có trạng thái rõ; không để check bị bỏ qua mà vẫn được coi là pass.

### Trước khi merge

Chạy test đầy đủ theo vùng ảnh hưởng, review owner, policy-as-code và các gate tăng cường. Với workflow, IAM, signing hoặc publish policy, yêu cầu reviewer có chuyên môn tương ứng. Kiểm tra lại diff cuối cùng sau mọi update/merge vì base branch có thể thay đổi.

### Sau build, trước publish

Xác minh source commit, builder identity, dependency/toolchain, SBOM, scan kết quả và provenance. Tính digest artifact sau cùng; mọi finding và approval phải gắn với digest này. Không dùng kết quả scan của source commit để tự động chấp nhận một artifact khác.

### Trước deploy

Xác minh chữ ký/provenance, digest, environment, approval và policy runtime. Với production, cần xác định ai được phê duyệt, điều kiện rollback, health check và cách chứng minh workload đang chạy đúng digest.

Một kết quả pass ở giai đoạn trước không thay thế gate sau nếu artifact, quyền hoặc môi trường đã thay đổi.

## 7. Xây dựng policy-as-code và version hóa quy tắc

Policy-as-code giúp quyết định được lặp lại, review và kiểm toán. Một policy nên có:

- Phiên bản schema và policy.
- Taxonomy loại thay đổi.
- Quy tắc phân loại và điều kiện nâng mức.
- Gate bắt buộc theo mức/loại.
- Ngưỡng pass/fail và nguồn dữ liệu.
- Cách xử lý kết quả missing, stale hoặc scanner error.
- Quy tắc ngoại lệ, owner và expiration.
- Audit metadata và lý do quyết định.

Ví dụ policy minh họa:

```yaml
policyVersion: "1"
defaultRisk: L2
unknownChangeRisk: L3

changeTypes:
  application:
    paths:
      - "src/**"
      - "tests/**"
    risk: L1
    requiredGates:
      - unit-tests
      - sast
      - secret-scan
      - dependency-scan

  dependency:
    paths:
      - "package.json"
      - "package-lock.json"
      - "requirements*.txt"
      - "go.mod"
      - "go.sum"
    risk: L2
    requiredGates:
      - lockfile-integrity
      - sca
      - license-policy
      - sbom-diff

  workflow:
    paths:
      - ".github/workflows/**"
      - ".github/actions/**"
    risk: L2
    requiredGates:
      - workflow-lint
      - token-permission-review
      - action-sha-pin
      - security-owner-review

  identity:
    paths:
      - "infra/iam/**"
      - "security/oidc/**"
      - "security/signing/**"
    risk: L3
    requiredGates:
      - iam-policy-test
      - trust-policy-review
      - dual-approval
      - audit-config-check

blockingConditions:
  - secret-detected
  - provenance-invalid
  - artifact-digest-mismatch
  - unapproved-publish-permission
  - required-review-missing
```

Đây là ví dụ cấu trúc để minh họa cách biểu diễn policy. Engine thực tế phải hỗ trợ glob, file rename, generated files, nhiều loại manifest và thay đổi xuyên repository. Không dùng danh sách paths này làm classifier duy nhất. Phải kết hợp nội dung diff, quyền workflow, dependency graph và metadata tài nguyên. Nếu file vừa thuộc workflow vừa thuộc identity, áp dụng tất cả gate và mức L3.

Mọi thay đổi policy cần review như code bảo mật: CODEOWNERS, test rule, version control và audit. Không cho pull request thay đổi policy để tự hạ mức rủi ro hoặc xóa gate đang áp dụng cho chính pull request đó. Policy engine và trust bundle nên được lấy từ revision đã bảo vệ.

## 8. Ví dụ GitHub Actions: bắt buộc check và review theo loại thay đổi

Ví dụ sau cho thấy cách tổ chức check bắt buộc và giới hạn quyền. Action SHA là placeholder cần thay bằng commit đã xác minh. `ORG/policy-evaluate` là công cụ nội bộ minh họa, phải được pin và review riêng.

```yaml
name: change-security-gates

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read

jobs:
  classify-and-scan:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false
          fetch-depth: 0

      - name: Classify change and evaluate policy
        uses: ORG/policy-evaluate@<40_HEX_COMMIT_SHA>
        with:
          base-ref: ${{ github.event.pull_request.base.sha }}
          head-ref: ${{ github.event.pull_request.head.sha }}
          policy-ref: protected-policy-revision

      - name: Run required checks
        run: ./ci/run-required-gates.sh
```

Điểm cần hoàn thiện trước khi dùng:

1. Thay action placeholder bằng SHA đầy đủ đã review; `ORG/policy-evaluate` phải là tool được bảo vệ và không lấy policy từ nội dung PR.
2. Ví dụ này chỉ minh họa gate của pull request. Nếu thêm `merge_group`, classifier phải đọc đúng base/head từ payload merge queue; nếu thêm trigger publish, cần workflow/job riêng với artifact binding và release policy.
3. Không cho PR workflow nhận `packages: write`, secret publish hoặc `id-token: write`. Publish job riêng phải kiểm tra repository/ref/event, digest/provenance và approval trước khi sử dụng credential.
4. Required status checks phải được cấu hình trong branch protection/ruleset. Chỉ định danh check theo workflow/job ổn định và tránh để check tùy chọn bị bỏ qua.
5. Nếu tổ chức thêm `merge_group`, classifier cần lấy đúng base/head của merge queue; không giả định payload giống `pull_request`.
6. Nếu thay đổi policy hoặc workflow, yêu cầu CODEOWNERS/reviewer độc lập và đảm bảo policy revision được bảo vệ.
7. Gate trước publish phải kiểm tra artifact digest/provenance cụ thể; check pass của PR không tự chứng minh package được publish là cùng artifact.

Ví dụ cho thấy khung tổ chức, không thay thế cấu hình branch protection, environment protection, artifact verification và policy engine thực tế.

## 9. Xử lý file thay đổi khó phân loại và phụ thuộc gián tiếp

Phân loại theo path có thể bỏ sót rủi ro. Các trường hợp cần xử lý riêng:

- File đổi tên hoặc di chuyển có thể rời khỏi glob bảo vệ dù nội dung vẫn có quyền cao.
- Workflow gọi reusable workflow từ repository khác; diff local không hiển thị thay đổi ở nguồn được gọi.
- Action tham chiếu tag mutable có thể thay đổi nội dung dù file workflow không đổi.
- Lockfile thay đổi gián tiếp do manifest hoặc package registry được cập nhật.
- Dockerfile dùng image tag mutable hoặc script tải từ URL không pin.
- IaC module trỏ tới remote source có thể đổi revision.
- File generated được tạo bởi tool và có thể chứa cấu hình bảo mật.
- Thay đổi schema/policy dùng chung ảnh hưởng nhiều repository dù chỉ sửa một file.

Nên phân tích dependency graph và nguồn tham chiếu ngoài. Ghim action, module, image và tool bằng revision/digest. Khi một thành phần ngoài thay đổi, đưa thay đổi đó vào review như một đầu vào mới. Nếu classifier không thể resolve dependency hoặc không xác định được quyền tác động, nâng risk level và yêu cầu owner kiểm tra.

## 10. Quản lý ngoại lệ mà không làm mất hiệu lực gate

Không phải mọi finding đều có thể sửa ngay. Ngoại lệ cần có quy trình có giới hạn:

- Ghi finding ID, rule, artifact/source commit và môi trường bị ảnh hưởng.
- Chỉ rõ owner chịu trách nhiệm, lý do và tác động nếu chấp nhận.
- Đưa ra biện pháp bù trừ, ví dụ giới hạn exposure, tắt tính năng, network policy hoặc giảm quyền.
- Đặt ngày hết hạn và điều kiện xem xét lại.
- Yêu cầu approval của người có thẩm quyền theo risk tier.
- Tự động chặn khi ngoại lệ hết hạn hoặc scope không còn khớp.
- Lưu audit record và liên kết với ticket/remediation plan.

Không dùng wildcard kiểu “bỏ qua mọi finding của package X” nếu chỉ một version hoặc một đường gọi được đánh giá. Exception phải gắn với fingerprint/version/path/digest cụ thể. Không cho tác giả PR tự phê duyệt ngoại lệ cho thay đổi do chính họ tạo ra khi mức rủi ro yêu cầu reviewer độc lập.

Các điều kiện không nên được miễn trừ tùy tiện gồm secret thật bị lộ, digest mismatch, signer identity không tin cậy, artifact không có provenance bắt buộc hoặc quyền publish/deploy vượt policy. Nếu cần xử lý khẩn cấp, dùng break-glass có người phê duyệt, thời hạn ngắn và audit đầy đủ.

## 11. Đo lường chất lượng policy và giảm cảnh báo sai

Policy tốt phải vừa chặn được rủi ro vừa cung cấp feedback có thể hành động. Theo dõi:

- Tỷ lệ thay đổi được phân loại đúng và số trường hợp rơi vào `unknown`.
- Số gate fail theo loại thay đổi và nguyên nhân.
- Thời gian từ phát hiện đến remediation.
- Tỷ lệ false positive và exception theo rule.
- Số exception quá hạn hoặc lặp lại.
- Số lần gate bị skip, không chạy hoặc thiếu evidence.
- Tỷ lệ artifact có provenance, SBOM và digest được xác minh.
- Số thay đổi đặc quyền cao có dual review.
- Số sự cố phát hành do policy không phát hiện hoặc cấu hình sai.

Không tối ưu bằng cách tăng số lần pass hoặc giảm severity hàng loạt. Nếu gate tạo quá nhiều false positive, cải thiện rule, context, suppression có fingerprint và chất lượng scanner. Mọi thay đổi ngưỡng cần được review và ghi lý do.

## 12. Tình huống áp dụng

**Tình huống A – cập nhật thư viện ứng dụng:** thay version trong lockfile. Classifier gán dependency L2; chạy integrity, SCA, license và SBOM diff. Nếu dependency có CVE nghiêm trọng nhưng không reachable, yêu cầu bằng chứng reachability và owner quyết định có thời hạn. Nếu có exploit đang được sử dụng và code path exposed, chặn hoặc yêu cầu remediation khẩn cấp.

**Tình huống B – thay đổi workflow publish:** thêm `packages: write` vào job test. Đây là thay đổi workflow/permission có ảnh hưởng đặc quyền cao. Chặn merge cho đến khi security/platform owner xác nhận job thực sự cần quyền, quyền chỉ tồn tại ở job publish, artifact được xác minh và branch/environment protection hoạt động.

**Tình huống C – sửa trust policy ký:** mở OIDC subject cho mọi branch. Phân loại L3; yêu cầu dual approval, test policy dương/âm, giới hạn repository/workflow/ref/environment và kiểm tra audit. Không chấp nhận wildcard chỉ vì workflow hiện tại chạy thành công.

**Tình huống D – sửa tài liệu:** thay đổi README không được build hoặc workflow tiêu thụ. Chạy lint/link check và review thường lệ. Nếu file tài liệu được dùng làm input cho generator hoặc pipeline, phân loại lại theo tác động thực tế.

Các ví dụ cho thấy loại file là tín hiệu; quyền và đường đi thực tế mới quyết định mức ảnh hưởng.

## 13. Checklist xây dựng chính sách theo thay đổi

- **Taxonomy:** Đã phân loại application, dependency, workflow, build, runner, identity, artifact và deploy?
- **Diff coverage:** Có phát hiện rename, generated file, transitive dependency và remote reference?
- **Impact:** Đã xem tài sản, privilege, trust boundary, exposure, data sensitivity và blast radius?
- **Risk tier:** Có tiêu chí L0–L3 rõ ràng và quy tắc nâng mức tự động cho thay đổi đặc quyền cao?
- **Gate mapping:** Mỗi loại thay đổi có gate bắt buộc và bằng chứng pass cụ thể?
- **Threshold:** Có kết hợp severity, exploitability, reachability và môi trường thay vì chỉ một điểm số?
- **Evidence:** Gate chạy trên đúng commit, build, artifact digest và provenance?
- **Required checks:** Branch protection/ruleset yêu cầu đúng check; lỗi hoặc thiếu evidence không bị coi là pass?
- **Policy integrity:** Policy engine và rule revision được bảo vệ khỏi thay đổi tự hạ gate?
- **Review:** CODEOWNERS và dual approval áp dụng cho IAM, signing, secret, runner và publish policy?
- **Exceptions:** Có owner, scope, compensating control, expiry và audit?
- **Metrics:** Có theo dõi false positive, skipped gate, exception và remediation time?

Security gate nên từ chối thay đổi nếu không xác định được mức ảnh hưởng, gate bắt buộc không chạy, evidence stale/không khớp commit, policy bị sửa ngoài quyền hoặc ngoại lệ đã hết hạn. Với thay đổi đặc quyền cao, thiếu reviewer độc lập hoặc audit trail cũng là điều kiện fail.

## Kết luận

Chính sách security gate cần phản ánh loại thay đổi và phạm vi ảnh hưởng của nó. Hãy xây taxonomy bao phủ source, dependency, workflow, build, runner, identity, artifact và deploy; đánh giá privilege, trust boundary, exposure và blast radius; rồi ánh xạ mỗi mức rủi ro tới gate, reviewer và bằng chứng phù hợp. Version hóa policy-as-code, xử lý unknown conservatively, giới hạn ngoại lệ và kiểm tra lại đúng artifact trước publish/deploy. Cách tiếp cận này giúp phản hồi nhanh với thay đổi thông thường và dành kiểm chứng sâu cho những thay đổi có thể mở rộng quyền hoặc ảnh hưởng toàn bộ chuỗi phát hành.
