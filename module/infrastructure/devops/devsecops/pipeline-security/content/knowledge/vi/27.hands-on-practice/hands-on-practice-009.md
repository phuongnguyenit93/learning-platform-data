# Ghim thành phần bên thứ ba và kiểm tra thay đổi khi nâng cấp

Bài thực hành này thiết lập quy trình quản lý thành phần bên thứ ba trong pipeline CI/CD. Mục tiêu là cố định phiên bản thực sự được thực thi, xác minh nguồn và nội dung của thành phần, xem xét thay đổi trước khi nâng cấp, chạy kiểm thử tương ứng, rồi lưu bằng chứng cho quyết định chấp nhận. Thành phần bên thứ ba có thể là GitHub Action, reusable workflow, container image, package, plugin, build tool hoặc module IaC. Mỗi loại có cách định danh khác nhau, nhưng đều cần một nguồn được phép, revision bất biến, kiểm tra thay đổi và khả năng quay lại phiên bản đã biết là tốt.

Trong module DEVSECOPS_PIPELINE_SECURITY, bài học thuộc phần **Thực hành tổng hợp** và tập trung vào **ghim thành phần bên thứ ba và kiểm tra thay đổi khi nâng cấp**. Người học sẽ tạo inventory, chuyển tham chiếu mutable sang commit SHA/digest/version có checksum, thiết lập bot tạo pull request nâng cấp, kiểm tra diff và provenance, chạy security/compatibility gate, rồi thực hành rollback. Bài lab dùng ví dụ GitHub Actions, OCI image, package lockfile và Terraform module; hãy thay placeholder bằng giá trị của sandbox đã được phê duyệt.

## 1. Mục tiêu và kết quả cần nộp

Sau khi hoàn thành, người học có thể:

- Phân loại dependency trực tiếp, bắc cầu và công cụ thực thi trong pipeline.
- Nhận diện tag, branch, version range và tên package có thể thay đổi theo thời gian.
- Ghim GitHub Action/reusable workflow bằng full commit SHA.
- Ghim container image bằng digest OCI thay vì chỉ dùng tag.
- Khóa package bằng lockfile và xác minh checksum/integrity.
- Cố định Terraform/IaC module và provider version theo policy.
- Kiểm tra publisher, repository, release notes, diff, signature, provenance và SBOM.
- Tạo quy trình nâng cấp qua pull request có reviewer độc lập và security gate.
- Phát hiện package bị chiếm quyền, maintainer bất thường hoặc artifact không khớp.
- Quay lại phiên bản trước mà vẫn giữ audit và bằng chứng về phiên bản bị loại bỏ.

Kết quả thực hành gồm inventory dependency, bản thay đổi pin, pull request nâng cấp mẫu, kết quả kiểm tra và quyết định accept/reject/hold. Không đánh dấu một nâng cấp là an toàn chỉ vì test thông thường chạy thành công.

## 2. Tình huống lab và phạm vi

Giả sử repository ứng dụng chứa workflow build và deploy. Workflow đang dùng một số tham chiếu mutable:

- GitHub Action tham chiếu theo tag major.
- Reusable workflow tham chiếu branch mặc định.
- Container builder image tham chiếu tag latest.
- Package manifest cho phép version range.
- Terraform module dùng version constraint rộng.
- Bot tự động mở PR khi có bản phát hành mới.

Các tham chiếu này thuận tiện nhưng có thể resolve thành nội dung khác mà không có thay đổi rõ ràng trong repository. Nếu publisher bị xâm nhập hoặc tag bị di chuyển, pipeline có thể chạy mã mới ngoài ý muốn.

Phạm vi lab:

| Thành phần | Tham chiếu ban đầu cần đánh giá | Mục tiêu sau lab |
|---|---|---|
| GitHub Action | Tag như v4 | Full commit SHA đã review |
| Reusable workflow | Branch như main | Full commit SHA |
| Container image | Tag như latest hoặc stable | OCI digest |
| Package | Version range như ^ hoặc ~ | Lockfile với version và integrity |
| Terraform module | Version range rộng | Version cụ thể và source đã xác minh |
| Terraform provider | Constraint rộng | Lockfile/provider checksum được review |

Dùng repository và registry thử nghiệm. Không nâng cấp dependency trực tiếp trên nhánh production trong lúc thực hành. Không tải hoặc thực thi package bị nghi ngờ trên máy làm việc cá nhân; dùng runner/sandbox cách ly.

## 3. Mô hình rủi ro của dependency bên thứ ba

Thành phần bên thứ ba có thể tác động tới pipeline ở nhiều thời điểm:

- **Resolve:** tag/version mutable được ánh xạ sang nội dung mới.
- **Download:** registry, mirror hoặc package proxy trả về artifact bị thay thế.
- **Execute:** Action, plugin, install script hoặc build tool chạy với quyền của job.
- **Build:** dependency được đưa vào binary/container cuối cùng.
- **Publish:** thành phần có thể đọc token, sửa artifact hoặc tạo provenance giả.
- **Deploy:** IaC module hoặc deployment plugin có thể thay đổi target, IAM hoặc network.
- **Update:** bot tạo PR nhưng không đánh giá đầy đủ thay đổi hành vi hoặc maintainer trust.

Các rủi ro chính gồm account maintainer bị chiếm, package typosquatting, dependency confusion, tag bị di chuyển, malicious release, build script bị thay đổi, compromised registry, signing key bị lộ và bản nâng cấp kéo theo dependency bắc cầu mới.

Ghim revision giảm rủi ro nội dung thay đổi ngoài review; nó không chứng minh revision đó an toàn. Một commit SHA bất biến vẫn có thể trỏ tới mã độc. Do đó cần kết hợp pinning với xác minh publisher, source, provenance, signature, diff và test.

## 4. Tạo inventory và phân loại mức độ quan trọng

Trước tiên tìm mọi thành phần bên ngoài được gọi hoặc thực thi trong pipeline. Inventory không chỉ gồm dependency ứng dụng mà còn gồm workflow/action, runner image, container base image, scanner, signer client, deployment tool và module IaC.

Một inventory có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| Component ID | Tên định danh ổn định của thành phần |
| Type | Action, workflow, image, package, tool, IaC module |
| Source/publisher | Repository, registry hoặc namespace |
| Current reference | Tag, branch, version, digest hoặc SHA hiện tại |
| Resolved identity | Commit SHA, digest, package checksum |
| Direct/transitive | Thành phần được khai báo trực tiếp hay được kéo theo |
| Privilege context | Job có secret, write permission, OIDC hoặc deploy access không |
| Owner | Nhóm chịu trách nhiệm |
| Criticality | Mức ảnh hưởng nếu thành phần bị xâm nhập |
| Evidence | Signature, provenance, SBOM, release record |
| Review date | Ngày xác minh gần nhất |

Ưu tiên review trước các thành phần chạy trong job có credential hoặc quyền ghi. Một action nhỏ chạy trong job có OIDC production có thể có rủi ro cao hơn thư viện ứng dụng chỉ được dùng trong unit test.

Phân loại tối thiểu:

- **Critical:** có thể đọc secret, lấy OIDC token, ký, publish hoặc deploy.
- **High:** chạy trong build/release path, có thể sửa artifact hoặc provenance.
- **Medium:** ảnh hưởng artifact nhưng không có credential đặc quyền.
- **Low:** công cụ hoặc thư viện chỉ dùng trong môi trường test cách ly.

Owner phải xác nhận loại, source và quyền thực tế; không suy luận privilege chỉ từ tên component.

## 5. Ghim GitHub Action và reusable workflow bằng commit SHA

GitHub Action có thể được gọi theo tag, branch hoặc commit SHA. Tag như v4 dễ đọc nhưng có thể được di chuyển. Full commit SHA cố định nội dung mà workflow sẽ tải.

Ví dụ tham chiếu mutable:

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: vendor/security-scan@v3
```

Ví dụ sau khi pin:

```yaml
steps:
  - uses: actions/checkout@<40_HEX_COMMIT_SHA>
  - uses: vendor/security-scan@<40_HEX_COMMIT_SHA>
```

Đối với reusable workflow:

```yaml
jobs:
  security:
    uses: acme/platform-workflows/.github/workflows/security.yml@<40_HEX_COMMIT_SHA>
    with:
      scan-mode: release
```

Thực hiện:

1. Xác minh repository publisher và URL chính thức của Action/workflow.
2. Xác định release/tag dự định dùng và commit SHA mà tag đang trỏ tới.
3. Kiểm tra commit nằm trong repository đúng, không phải fork hoặc mirror không được phép.
4. Đọc diff từ revision hiện tại tới revision mới; chú ý script, permission, network, secret handling và artifact upload.
5. Kiểm tra release notes, maintainer activity và security advisory.
6. Xác minh signature/provenance nếu publisher cung cấp và policy yêu cầu.
7. Pin full SHA trong workflow; không dùng short SHA.
8. Ghi version hiển thị trong comment hoặc metadata để con người vẫn nhận biết release.
9. Chạy workflow test với permission tối thiểu trước khi merge.

Full SHA pinning cố định nội dung, nhưng không tự xác minh danh tính publisher. Nếu repository bị chiếm quyền trước khi commit được review, SHA vẫn cố định mã không an toàn. Với Action quan trọng, yêu cầu nguồn đã xác minh, review diff và kiểm tra quyền của action trong job.

## 6. Ghim container image bằng digest

Tag container như latest, stable hoặc 1.8 có thể trỏ tới digest khác sau lần pull tiếp theo. Với image chạy trong CI hoặc được triển khai, dùng digest bất biến:

```yaml
jobs:
  build:
    container:
      image: ghcr.io/acme/build-tools@sha256:<64_HEX_DIGEST>
    steps:
      - run: ./ci/build.sh
```

Hoặc trong cấu hình deploy:

```yaml
image: registry.example.com/acme/payments-api@sha256:<64_HEX_DIGEST>
```

Thực hiện:

1. Xác định registry/repository chính thức và publisher.
2. Resolve tag dự kiến sang manifest digest; ghi lại platform/architecture nếu image đa nền tảng.
3. Xác minh signature, provenance và scan result gắn với digest đó.
4. Kiểm tra image layers/base image và SBOM.
5. Pin digest trong workflow/deployment manifest.
6. Nếu nâng cấp, so sánh digest cũ/mới và kiểm tra thay đổi base OS, package, entrypoint, user, capabilities và startup script.
7. Chạy scan lại trên digest mới; không tái sử dụng kết quả scan của tag hoặc digest khác.
8. Sau deploy, xác minh runtime image ID/digest thực tế trùng digest đã duyệt.

Với OCI index đa kiến trúc, ghi digest index và digest platform manifest tương ứng. Nếu hệ thống deploy tự resolve tag, có thể triển khai nội dung khác với nội dung đã review.

## 7. Khóa package và checksum

Package manager lockfile giúp cố định phiên bản được resolve, bao gồm dependency bắc cầu. Không chỉ giữ version range trong manifest.

Ví dụ Node.js:

```json
{
  "dependencies": {
    "example-library": "^4.2.0"
  }
}
```

Manifest có thể giữ range cho mục đích tương thích, nhưng lockfile phải lưu version chính xác và integrity/checksum. Quy trình:

1. Commit lockfile cùng manifest.
2. Dùng chế độ cài đặt frozen/immutable lockfile trong CI.
3. Không để CI tự cập nhật lockfile ngầm.
4. Xác minh package registry, namespace và publisher.
5. Kiểm tra checksum/integrity do package manager lưu.
6. Đánh giá lifecycle scripts, install hooks, binary download và native extension.
7. Review dependency graph trước/sau nâng cấp.
8. Kiểm tra package mới có đổi owner, repository hoặc namespace không.

Ví dụ:

```bash
npm ci --ignore-scripts
npm audit --audit-level=high
```

Chỉ dùng tùy chọn bỏ qua script nếu ứng dụng và dependency có thể hoạt động đúng với lựa chọn đó; một số package hợp lệ cần build script. Nếu cần chạy script, thực hiện trong sandbox với quyền tối thiểu, network egress giới hạn và không có production secret.

Với Python, Rust, Go hoặc Java, dùng lockfile/checksum tương ứng như requirements lock/hash, Cargo.lock, go.sum hoặc dependency lock của Gradle/Maven. Không giả định package version là định danh nội dung duy nhất.

## 8. Ghim Terraform module và provider

IaC module có thể tạo IAM role, network, secret, runner hoặc deployment resource. Nâng cấp module có thể thay đổi hạ tầng và quyền.

Ví dụ module có version cụ thể:

```hcl
module "payments_service" {
  source  = "terraform-aws-modules/ecs/aws"
  version = "5.12.0"
}
```

Đối với module Git source, pin revision cụ thể thay vì branch:

```hcl
module "network" {
  source = "git::https://example.com/platform/network.git?ref=<FULL_COMMIT_SHA>"
}
```

Thực hiện:

1. Xác minh publisher/source và version đã phát hành.
2. Đọc changelog, source diff và breaking changes.
3. Chạy formatter và validate.
4. Chạy plan trong sandbox với credential read-only hoặc quyền mô phỏng phù hợp.
5. Kiểm tra plan có tạo, sửa hoặc xóa IAM, network, secret và production resource không.
6. Review provider lockfile và checksum.
7. Không apply plan chỉ vì CI báo success; cần approval theo môi trường và change policy.
8. Lưu plan, module revision, provider version và reviewer evidence.

Ví dụ lệnh:

```bash
terraform init -lockfile=readonly
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Nếu cần cập nhật provider lockfile, tạo thay đổi riêng có review. Không chạy init với chế độ tự nâng cấp trong pipeline production mà không có pull request thể hiện rõ version mới.

## 9. Thiết lập quy trình nâng cấp qua pull request

Bot cập nhật dependency có thể tạo PR thường xuyên, nhưng PR vẫn cần quy trình review và gate như thay đổi mã khác.

Một PR nâng cấp cần thể hiện:

- Component và source/publisher.
- Revision/version/digest hiện tại và đề xuất.
- Release notes và changelog.
- Diff trực tiếp và dependency graph trước/sau.
- Dependency bắc cầu mới, bị xóa hoặc đổi version.
- SBOM hoặc component inventory mới.
- Signature/provenance verification result.
- Security advisory/CVE và mức độ ảnh hưởng.
- Kết quả unit/integration/security/compatibility test.
- Quyền mới mà component yêu cầu.
- Kế hoạch rollback và owner.

Không tự động merge nâng cấp critical chỉ vì bot có label auto-merge. Có thể tự động merge patch update rủi ro thấp nếu policy cho phép, nhưng cần giới hạn component, publisher, test, review window và rollback. Thành phần chạy trong privileged job cần reviewer độc lập và approval rõ ràng.

Ví dụ cấu hình Renovate minh họa:

```json
{
  "extends": ["config:recommended"],
  "packageRules": [
    {
      "matchManagers": ["github-actions"],
      "groupName": "github-actions-reviewed-updates",
      "automerge": false
    },
    {
      "matchPackageNames": ["example-library"],
      "matchUpdateTypes": ["patch"],
      "automerge": false
    }
  ],
  "vulnerabilityAlerts": {
    "enabled": true
  }
}
```

Cấu hình thực tế phải được xác minh theo version Renovate đang dùng. Ví dụ chủ ý không bật auto-merge; quyết định tự động hóa cần dựa trên risk policy của tổ chức.

## 10. Review diff khi nâng cấp

Diff cần được đọc theo tác động, không chỉ theo số dòng hoặc version label.

Kiểm tra:

- Thay đổi source code, build script, install script và entrypoint.
- Thay đổi permission/token scope, OIDC request hoặc secret handling.
- Thêm endpoint, domain, telemetry hoặc network egress mới.
- Thay đổi dependency bắc cầu, package maintainer hoặc registry.
- Thêm binary tải lúc runtime hoặc script post-install.
- Thay đổi base image, OS package, user, filesystem permission và capability.
- Thay đổi workflow trigger, runner label, environment hoặc deployment target.
- Thay đổi IaC resource, IAM policy, trust relationship, security group hoặc secret.
- Thay đổi SBOM, license, provenance, signer identity và release process.

Nếu diff quá lớn hoặc không có source tương ứng với binary release, giữ PR ở trạng thái hold. Yêu cầu publisher cung cấp changelog/provenance hoặc chia nhỏ nâng cấp. Không chấp nhận bản phát hành chỉ vì cùng tên package và version gần nhau.

## 11. Xác minh signature, provenance và SBOM

Bằng chứng phải gắn với revision/digest đang được review:

- **Signature:** xác minh key/certificate, signer identity, trust root và nội dung được ký.
- **Provenance:** xác minh builder, source repository/commit, build definition, materials và thời điểm.
- **SBOM:** so sánh component/version/license và dependency graph trước/sau.
- **Scan:** chạy SCA/container/malware/license scan trên đúng digest.
- **Transparency/audit:** tra cứu log ký hoặc registry publish để xác nhận thời điểm và actor.

Một signature hợp lệ không đồng nghĩa publisher được phép cung cấp component. Provenance hợp lệ theo định dạng không đồng nghĩa builder đã được trust policy chấp nhận. SBOM là inventory chứ không phải chứng nhận an toàn. Kết hợp các bằng chứng và áp dụng trust policy cụ thể.

Nếu publisher không cung cấp provenance, đánh dấu bằng chứng thiếu và đánh giá theo policy. Với component chạy trong privileged job, có thể từ chối nâng cấp cho tới khi có bằng chứng nguồn gốc đủ tin cậy.

## 12. Chạy kiểm thử tương ứng với thay đổi

Chọn test dựa trên component và phạm vi tác động:

| Thay đổi | Kiểm thử cần chạy |
|---|---|
| GitHub Action | Workflow integration, permission audit, secret redaction, output validation |
| Reusable workflow | Caller compatibility, event/ref matrix, OIDC/permission boundary |
| Container image | Vulnerability scan, smoke test, runtime user/capability, reproducibility nếu có |
| Package library | Unit/integration, API compatibility, SCA, license, install script review |
| Build toolchain | Reproducible build check, artifact digest comparison, provenance validation |
| Terraform module/provider | Plan diff, policy check, IaC security scan, sandbox apply/destroy |
| Signer/deploy plugin | Signature verification, role scope, target allowlist, audit linkage |

Chạy test trong runner phù hợp trust level. PR đến từ fork không được nhận secret production hoặc truy cập runner đặc quyền. Nếu nâng cấp Action trong job có OIDC, test cả trường hợp token bị từ chối khi subject/ref/environment sai.

Ghi rõ test nào chưa chạy và lý do. Không chuyển trạng thái PR sang approved nếu test bắt buộc còn pending hoặc bị skip.

## 13. Xử lý advisory và nâng cấp khẩn cấp

Khi có CVE, malware report hoặc compromise maintainer, cần quyết định dựa trên mức ảnh hưởng và khả năng khai thác.

1. Xác định component/version/digest bị ảnh hưởng.
2. Tra cứu dependency graph để tìm repository, workflow, image và release sử dụng component.
3. Kiểm tra advisory từ vendor/maintainer và nguồn bảo mật độc lập.
4. Đánh giá component có chạy trong privileged job hay chỉ ở test.
5. Pin hoặc block version/digest bị ảnh hưởng theo policy.
6. Tạo PR nâng cấp/loại bỏ hoặc thay thế component.
7. Chạy security/compatibility tests trên phiên bản mới.
8. Thu thập provenance/signature/SBOM và reviewer approval.
9. Promote sau khi gate pass; theo dõi runtime/deployment để xác nhận phiên bản đã thay đổi.
10. Lưu evidence và liên kết incident/advisory với PR.

Nếu có dấu hiệu package bị chiếm quyền, không chỉ nâng lên version mới nhất. Xác định version cuối cùng được tin cậy, kiểm tra toàn bộ release trong khoảng compromise, quarantine digest bị ảnh hưởng và xem xét rebuild artifact downstream.

## 14. Rollback và phục hồi

Rollback cần có phiên bản trước đã lưu và bằng chứng cho biết phiên bản đó từng được chấp nhận. Giữ lại:

- Full commit SHA của Action/reusable workflow.
- OCI digest của image.
- Lockfile và checksum package.
- Terraform module/provider version và lockfile.
- SBOM, provenance, signature và scan result.
- Pull request/approval, test result và release record.
- Cấu hình policy đã dùng tại thời điểm phê duyệt.

Khi rollback:

1. Xác định revision/digest trước đó từ release record.
2. Xác minh nó chưa bị revoke/quarantine và vẫn đáp ứng policy hiện tại.
3. Revert pin trong PR mới; không sửa trực tiếp trên branch protected.
4. Chạy test tương ứng và kiểm tra compatibility.
5. Phê duyệt theo quy trình change.
6. Deploy/publish lại đúng digest hoặc revision đã xác minh.
7. Ghi liên kết giữa rollback và bản nâng cấp bị đảo ngược.

Không rollback về version có lỗ hổng nghiêm trọng hoặc đã bị compromise chỉ vì nó từng hoạt động. Nếu không còn bản cũ an toàn, chọn phiên bản thay thế đã được xác minh hoặc tạm dừng release.

## 15. Ví dụ checklist review một PR nâng cấp

Giả sử PR thay Action scanner từ SHA A sang SHA B và image builder từ digest X sang digest Y. Reviewer kiểm tra:

- Publisher/repository có đúng nguồn được allowlist?
- SHA B có phải full SHA và thuộc repository chính thức?
- Digest Y có resolve từ registry được tin cậy?
- Changelog/source diff có thay đổi permission, network hoặc script?
- Có dependency bắc cầu mới hoặc binary tải lúc runtime?
- Signature/provenance có xác minh và gắn đúng SHA/digest?
- SBOM/scan result có thuộc revision mới?
- Workflow job có được cấp thêm secret hoặc OIDC permission?
- Test integration và security gate có pass?
- Rollback revision/digest cũ còn trusted?
- Owner và reviewer có độc lập với publisher/author?
- PR có evidence, policy version và decision rõ?

Quyết định:

- **Accept:** nguồn, revision, evidence, diff và test đáp ứng policy.
- **Reject:** publisher không được phép, nội dung bị nghi ngờ hoặc thay đổi vi phạm policy.
- **Hold:** thiếu provenance, diff chưa giải thích, test chưa đủ hoặc advisory cần đánh giá.
- **Emergency accept:** chỉ khi có exception, approver độc lập, compensating control và expiry.

## 16. Mẫu record pinning và nâng cấp

Dùng record có thể truy vết:

```yaml
component:
  id: "github-action:vendor/security-scan"
  type: github-action
  publisher: "vendor"
  repository: "vendor/security-scan"
  current:
    release: "v3.4.1"
    commit: "<CURRENT_FULL_COMMIT_SHA>"
  proposed:
    release: "v3.5.0"
    commit: "<PROPOSED_FULL_COMMIT_SHA>"
  privilege_context:
    job: "security"
    has_oidc: false
    has_production_secret: false
  evidence:
    source_review: pending
    signature: pending
    provenance: pending
    sbom: pending
    scan: pending
  tests:
    integration: pending
    permission_audit: pending
  decision:
    status: hold
    reviewer: null
    policy_version: "third-party-components-v2"
    rollback_ref: "<CURRENT_FULL_COMMIT_SHA>"
```

Không điền credential vào record. Các trạng thái pending phải được cập nhật bằng evidence thật từ hệ thống. Không tự đặt signature/provenance là pass chỉ vì publisher có trang release.

## 17. Checklist hoàn tất lab

- **Inventory:** Đã tìm Action, reusable workflow, image, package, tool và IaC module trực tiếp/bắc cầu?
- **Identity:** Publisher/repository/registry đã được xác minh?
- **Pinning:** Action/workflow dùng full SHA; image dùng digest; package có lockfile/integrity; IaC module/provider có version lock?
- **Review:** Có diff/changelog và đánh giá maintainer, script, permission, network, dependency?
- **Evidence:** Signature, provenance, SBOM và scan gắn đúng revision/digest?
- **PR:** Nâng cấp đi qua pull request có owner và reviewer độc lập?
- **Testing:** Compatibility, security và privilege tests phù hợp đã chạy?
- **Policy:** Thành phần mới có yêu cầu quyền rộng hơn hoặc thay đổi trust boundary?
- **Rollback:** Revision/digest cũ và bằng chứng chấp nhận còn được giữ?
- **Audit:** Có component ID, current/proposed reference, decision, reviewer, policy version và timestamp?
- **Emergency:** Advisory/compromise có quy trình block/quarantine và escalation?
- **Runtime:** Digest/revision thực tế sau deploy khớp giá trị đã duyệt?

## Kết luận

Ghim thành phần bên thứ ba giúp pipeline chạy đúng nội dung đã review, nhưng pinning không thay thế xác minh publisher và đánh giá mã. Hãy dùng full commit SHA cho Action/workflow, digest cho container image, lockfile/checksum cho package và version/revision cố định cho IaC; sau đó review diff, dependency graph, permission, signature, provenance, SBOM và scan trên đúng revision. Mọi nâng cấp cần pull request, test phù hợp, approval và rollback reference có thể xác minh. Khi dependency được quản lý như một phần của chuỗi cung ứng phần mềm, thay đổi bên ngoài sẽ trở thành quyết định có bằng chứng thay vì một lần resolve ngầm trong pipeline.
