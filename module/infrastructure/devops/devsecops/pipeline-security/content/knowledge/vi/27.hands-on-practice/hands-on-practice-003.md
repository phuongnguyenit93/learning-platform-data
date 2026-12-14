# Tách kiểm thử đóng góp bên ngoài khỏi luồng công bố đặc quyền

Trong module **DEVSECOPS_PIPELINE_SECURITY**, một pipeline có thể nhận mã từ pull request, build artifact, ký bản phát hành và đưa phần mềm tới production. Các hoạt động này có mức tin cậy khác nhau. Pull request từ fork hoặc contributor bên ngoài phải được xem là đầu vào không tin cậy: người gửi có thể thay đổi source, test, script build, dependency manifest và cả workflow nằm trong pull request. Luồng công bố lại có quyền ghi registry, ký artifact hoặc triển khai. Nếu hai luồng dùng chung runner, secret, cache hay artifact mà không xác minh, mã không tin cậy có thể tìm cách chiếm quyền công bố.

Bài thực hành này xây dựng hai luồng riêng:

- **PR validation:** kiểm tra thay đổi từ bên ngoài trong môi trường không có secret, không có quyền publish/deploy và không dùng runner của luồng đặc quyền.
- **Trusted release:** chỉ build và công bố từ commit đã được merge vào protected branch; tạo artifact có digest/evidence, xác minh trước khi cấp quyền publish.

Mục tiêu là chứng minh bằng cấu hình và negative test rằng một pull request không thể lấy credential phát hành, ghi artifact trusted, làm nhiễm cache của release hoặc khiến luồng đặc quyền thực thi script do pull request kiểm soát.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

1. Phân loại PR từ fork, PR nội bộ và commit trên protected branch theo trust level.
2. Thiết kế workflow validation chỉ có quyền đọc tối thiểu và không nhận secret.
3. Tách runner, identity, cache và artifact namespace giữa luồng untrusted và trusted.
4. Xây dựng release workflow chỉ nhận source đã merge và được bảo vệ.
5. Giới hạn quyền publish vào đúng job cần dùng credential.
6. Gắn artifact với source commit, workflow revision và digest.
7. Kiểm tra provenance/security evidence trước khi publish.
8. Thực hiện negative test cho secret access, cache poisoning, artifact substitution và workflow trigger.
9. Thu thập log/evidence đủ để kiểm toán quyết định release.

## 2. Kịch bản lab

Một nhóm duy trì repository ứng dụng có các nhu cầu:

- Contributor bên ngoài gửi pull request để sửa code hoặc cập nhật dependency.
- CI phải chạy test và scan để reviewer biết thay đổi có đạt yêu cầu hay không.
- Sau khi PR được review và merge vào nhánh chính, pipeline build artifact release.
- Artifact được publish lên container/package registry.
- Một số release được phép triển khai staging hoặc production sau approval.

Nhóm hiện có một workflow duy nhất chạy cho cả pull request và push. Workflow dùng runner self-hosted dùng chung, đọc secret registry ở cấp repository và ghi cache dùng chung. Job publish chạy sau test trong cùng workflow. Thiết kế này làm cho mã PR có cơ hội tác động tới môi trường có quyền cao.

### Mô hình đích

```mermaid
flowchart TD
    A["External contributor / fork"] --> B["Pull request"]
    B --> C["PR validation workflow"]
    C --> D["Ephemeral untrusted runner"]
    D --> E["Tests and scans"]
    E --> F["Read-only result and PR status"]
    G["Protected branch after review"] --> H["Trusted release workflow"]
    H --> I["Trusted build runner"]
    I --> J["Build, scan, SBOM, provenance"]
    J --> K["Artifact digest and evidence"]
    K --> L["Verify release evidence"]
    L --> M["Short-lived publish identity"]
    M --> N["Immutable registry"]
    N --> O["Approved deployment workflow"]
    F -. "No secret, no trusted artifact handoff" .-> H
```

Sơ đồ thể hiện ranh giới tin cậy. PR validation có thể trả về test result và status check, nhưng không cấp quyền cho release. Trusted release bắt đầu từ source đã merge, tạo artifact riêng và xác minh evidence trước khi publish. Việc PR pass không tự nó chứng minh artifact release an toàn; release workflow vẫn chạy gate trên commit và artifact thực tế.

## 3. Chuẩn bị môi trường

Lab có thể triển khai trên GitHub Actions, GitLab CI hoặc Jenkins. Ví dụ chính dùng GitHub Actions; các bước tương đương cho GitLab/Jenkins được mô tả ở phần sau.

Chuẩn bị:

- Một repository thử nghiệm không chứa dữ liệu hoặc credential production.
- Một protected branch, ví dụ **main**, có yêu cầu review và status checks.
- Một fork hoặc tài khoản contributor có thể tạo pull request.
- Một runner hosted ephemeral hoặc runner P0 riêng biệt cho PR validation.
- Một runner/pool riêng cho trusted build và release nếu dùng self-hosted.
- Một registry thử nghiệm có namespace riêng cho lab.
- Secret/identity thử nghiệm có quyền giới hạn vào namespace đó.
- Một công cụ tạo digest và một verifier cho evidence/provenance.

Không dùng secret production, signing key thật hoặc runner chứa quyền quản trị trong lab. Nếu nền tảng không hỗ trợ runner ephemeral, dùng VM/container mới cho từng job và xác minh teardown; không chia sẻ host persistent giữa PR validation và release.

### Cấu trúc repository gợi ý

```text
.
├── .github/
│   ├── CODEOWNERS
│   └── workflows/
│       ├── pr-validation.yml
│       └── trusted-release.yml
├── ci/
│   ├── test.sh
│   ├── scan.sh
│   ├── build.sh
│   ├── create-sbom.sh
│   ├── create-provenance.sh
│   └── verify-release-evidence.sh
├── src/
├── Dockerfile
└── dependency.lock
```

Các script trong ví dụ là entrypoint của lab. Trong hệ thống thật, pin toolchain và action theo digest/commit đã được review; kiểm tra source của script và các dependency nó gọi.

## 4. W1 — Kiểm tra trust boundary hiện tại

Trước khi sửa workflow, lập inventory cho các quyền và tài nguyên mà pipeline hiện tại có thể dùng.

Điền bảng:

| Thành phần | PR validation hiện tại | Trusted release hiện tại | Rủi ro |
|---|---|---|---|
| Runner/pool |  |  |  |
| CI token permission |  |  |  |
| Secret/credential |  |  |  |
| OIDC/cloud identity |  |  |  |
| Registry permission |  |  |  |
| Cache namespace |  |  |  |
| Artifact namespace |  |  |  |
| Workflow/action source |  |  |  |
| Network egress |  |  |  |
| Approval |  |  |  |

Trả lời các câu hỏi:

1. PR từ fork có thể đọc secret nào?
2. PR nội bộ có quyền khác PR từ fork không?
3. Workflow file có thể được sửa bởi contributor đang được kiểm tra không?
4. Runner có giữ filesystem, process, credential hoặc cache sau job không?
5. Cache được ghi bởi PR có thể được release job restore không?
6. Artifact của PR có thể được trusted release tải xuống không?
7. Token/identity publish được cấp ở workflow hay chỉ trong publish job?
8. Release có xác minh source SHA và artifact digest trước khi publish không?

Ghi lại mọi câu trả lời chưa xác định là **UNKNOWN**. Không coi việc không nhìn thấy secret trong YAML là bằng chứng rằng job không thể lấy secret từ host, environment, metadata service hoặc credential helper.

## 5. W2 — Tạo workflow PR validation không đặc quyền

Tạo file `.github/workflows/pr-validation.yml`. Workflow này chỉ chạy test và scan trên pull request. Nó không được dùng secret, OIDC identity, deploy role, publish token hoặc runner thuộc pool trusted.

Ví dụ:

```yaml
name: PR validation

on:
  pull_request:
    branches:
      - main

permissions: {}

jobs:
  validate:
    # Dùng GitHub-hosted ephemeral runner hoặc pool P0 đã cô lập.
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 20
    steps:
      - name: Checkout pull request revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./ci/test.sh

      - name: Run source scan
        run: ./ci/scan.sh
    # Không thêm secrets, id-token: write, packages: write
    # hoặc environment có credential vào workflow này.
```

Thay **FULL_COMMIT_SHA** bằng commit SHA đầy đủ của action đã được tổ chức review. Runner hosted trong ví dụ là môi trường ephemeral; nếu dùng self-hosted, chọn pool P0 riêng, không có host credential và không chia sẻ máy với release.

### Vì sao cấu hình này an toàn hơn?

- Workflow có quyền mặc định rỗng; job chỉ nhận **contents: read**.
- Checkout không lưu credential Git vào cấu hình Git của workspace.
- Không cấp OIDC token, secret, registry write hoặc deployment permission.
- Job chạy trên môi trường dành cho source không tin cậy.
- Test/scan chỉ tạo status/result phục vụ review.

PR validation có thể chạy code do contributor kiểm soát. Vì vậy, mọi script được gọi trong job đều phải được xem là code không tin cậy. Không truyền secret qua environment, command-line, file mount, service container hoặc output của step.

### Kiểm tra cấu hình repository

Ở cấp repository/organization:

- Đặt default workflow token permission là read-only.
- Giới hạn action/plugin được phép dùng và yêu cầu pin theo SHA nếu policy quy định.
- Bảo vệ workflow security và file CODEOWNERS bằng review bắt buộc.
- Bật branch protection/ruleset cho nhánh chính.
- Yêu cầu status check từ PR validation trước khi merge.
- Tắt quyền bypass không cần thiết và audit mọi lần admin bypass.

PR có thể sửa workflow trong diff. Vì vậy, required check và policy bảo vệ phải được cấu hình ở control plane hoặc từ workflow/template tin cậy. Không chỉ dựa vào một step nằm trong file mà PR có thể tự xóa.

## 6. W3 — Tách cache và artifact của PR

Cache là dữ liệu có thể được tái sử dụng ở lần chạy sau. Nếu PR không tin cậy ghi vào cache mà release job tin cậy đọc lại, attacker có thể đưa nội dung do mình kiểm soát vào luồng đặc quyền.

Quy tắc cho lab:

- PR cache chỉ dùng cho PR hoặc trust domain P0.
- Trusted build không restore cache được ghi bởi PR/fork.
- Không dùng cache để truyền executable, script, binary hoặc output có thể điều khiển release.
- Cache key phải gắn với OS, toolchain, lockfile và các input ảnh hưởng kết quả.
- Không dùng prefix rộng khiến job trusted có thể restore cache của job untrusted.
- Với dữ liệu nhạy cảm hoặc build có quyền cao, cân nhắc tắt cache và tái tạo từ nguồn đã xác minh.

Artifact PR chỉ dùng để reviewer tải/xem kết quả trong phạm vi không tin cậy. Không đưa artifact PR trực tiếp vào publish/deploy. Nếu cần kiểm tra artifact ứng viên, trusted pipeline phải tự build lại từ commit đã merge hoặc xác minh provenance, digest và chính sách promote rõ ràng.

### Thực hành kiểm tra cache poisoning

1. Tạo một PR thử nghiệm thay đổi file cache marker trong thư mục build.
2. Chạy PR validation và ghi lại cache key, cache scope, writer identity.
3. Merge một thay đổi được review vào nhánh chính trong môi trường lab.
4. Kiểm tra trusted build có thể restore cache từ PR hay không.
5. Nếu có, sửa namespace/key hoặc tắt restore; lặp lại kiểm tra.

Không đưa payload thực thi vào runner đặc quyền. Chỉ dùng marker văn bản vô hại để chứng minh writer/reader boundary.

## 7. W4 — Tạo trusted release từ protected branch

Tạo file `.github/workflows/trusted-release.yml`. Workflow này chỉ chạy khi commit được push vào protected branch **main**. PR validation không gọi workflow này bằng **workflow_run** để chuyển artifact sang job đặc quyền.

Ví dụ cấu trúc:

```yaml
name: Trusted release

on:
  push:
    branches:
      - main

permissions: {}

jobs:
  build:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, trusted-build-ephemeral]
    permissions:
      contents: read
    timeout-minutes: 30
    steps:
      - name: Checkout merged source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Build release candidate
        run: ./ci/build.sh

      - name: Run release scans
        run: ./ci/scan.sh

      - name: Create SBOM
        run: ./ci/create-sbom.sh

      - name: Create provenance
        run: ./ci/create-provenance.sh

      - name: Package and record digest
        run: ./ci/package-and-digest.sh

      - name: Upload candidate and evidence
        uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: trusted-release-candidate
          path: |
            dist/
            evidence/
          if-no-files-found: error
          retention-days: 7

  verify:
    needs: build
    runs-on: [self-hosted, release-verify-ephemeral]
    permissions:
      contents: read
    outputs:
      artifact_digest: ${{ steps.verify.outputs.artifact_digest }}
    steps:
      - name: Download candidate from this trusted run
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: trusted-release-candidate
          path: release-input/

      - name: Verify source, digest and evidence
        id: verify
        run: /opt/release-tools/verify-evidence release-input/ --github-output "$GITHUB_OUTPUT"

  publish:
    needs: [build, verify]
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, release-ephemeral]
    environment: release
    permissions:
      contents: read
      id-token: write
    timeout-minutes: 15
    steps:
      - name: Download the verified candidate from this trusted run
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: trusted-release-candidate
          path: release-input/

      - name: Confirm downloaded digest matches verification result
        env:
          VERIFIED_DIGEST: ${{ needs.verify.outputs.artifact_digest }}
        run: /opt/release-tools/check-digest release-input/ "$VERIFIED_DIGEST"

      - name: Publish verified digest
        run: /opt/release-tools/publish-by-digest release-input/
```

Đây là khung minh họa. Thay action SHA bằng revision đầy đủ đã review; thay runner label và công cụ trong image release-tooling bằng môi trường thực tế. Job **verify** không có OIDC permission và phải thành công trước khi **publish** được chạy. Job **publish** chỉ nhận **id-token: write**; không checkout hoặc thực thi script từ source ứng dụng. Công cụ verify/publish phải được build, pin digest và quản trị độc lập trong runner image. OIDC trust policy ở registry/cloud phải ràng buộc issuer, audience, repository, workflow, ref và environment. Publish job chỉ bắt đầu sau khi verification và environment approval đạt; nó kiểm tra lại digest tải xuống khớp digest đã xác minh trước khi publish.

### Điều kiện bắt buộc của release workflow

- Trigger chỉ nhận protected branch hoặc tag đã bảo vệ.
- Source được checkout theo commit SHA cụ thể.
- Workflow và action/reusable workflow được review, pin version.
- Build runner không dùng chung với PR validation.
- Build job không nhận publish/deploy secret hoặc signing key.
- Artifact và evidence được tạo trong cùng trusted run.
- Publish job tải artifact từ đúng run và xác minh digest.
- Publish identity ngắn hạn, chỉ cấp trong job cần thiết.
- Registry giới hạn namespace và ngăn ghi đè release đã công bố.

Nếu cần phát hành theo tag, phải bảo vệ tag creation/deletion và xác minh tag trỏ tới commit đã review. Không cho phép tag từ fork hoặc ref tùy ý kích hoạt quyền publish.

## 8. W5 — Ràng buộc artifact với source và workflow

Một file có tên release.tar.gz không đủ để xác định nguồn gốc. Artifact phải được nhận diện bằng digest và liên kết với:

- Repository ID và commit SHA.
- Workflow ID/revision và run ID.
- Builder/runner identity và toolchain version.
- Dependency lock/SBOM.
- Scan result và policy version.
- Build timestamp và provenance/attestation.
- Digest của artifact được publish.

Ví dụ manifest evidence tối giản:

```json
{
  "repository": "org/sample-service",
  "source_commit": "<MERGED_COMMIT_SHA>",
  "workflow_revision": "<TRUSTED_WORKFLOW_COMMIT>",
  "run_id": "<TRUSTED_RUN_ID>",
  "builder": "trusted-build-ephemeral",
  "artifact": {
    "name": "service-image",
    "digest": "sha256:<ARTIFACT_DIGEST>"
  },
  "sbom": "evidence/sbom.json",
  "scan_report": "evidence/scan.json",
  "policy_version": "pipeline-release-v3"
}
```

Đây là ví dụ cấu trúc minh họa, không phải attestation đã ký. Trong triển khai thật, dùng định dạng provenance/attestation được tổ chức chấp nhận và ký bằng identity của builder. Verifier phải kiểm tra chữ ký, issuer, subject digest, source, workflow và policy version. Không tin manifest JSON do job tùy ý tạo nếu không có integrity protection.

### Xác minh trước publish

Verifier phải từ chối nếu:

- Artifact digest khác digest trong provenance.
- Source commit không phải commit của trusted release run.
- Workflow revision không nằm trong allowlist.
- Builder identity không đúng trust policy.
- SBOM hoặc scan report thiếu, cũ hoặc gắn với digest khác.
- Security gate không đạt hoặc policy version không được chấp nhận.
- Attestation không hợp lệ, signer bị thu hồi hoặc evidence không xác minh được.

Nếu verifier không thể quyết định do thiếu dữ liệu, trạng thái là UNKNOWN và publish bị chặn. Không chuyển lỗi xác minh thành pass.

## 9. W6 — Giới hạn publish identity

Publish job là nơi duy nhất cần quyền ghi registry. Cấu hình quyền theo các nguyên tắc:

- Identity chỉ được cấp sau khi trusted build và evidence verification thành công.
- Dùng OIDC/workload identity hoặc credential ngắn hạn thay key dài hạn.
- Ràng buộc role với repository, workflow, protected ref, environment và audience.
- Chỉ cho phép push vào namespace/repository cần thiết.
- Không cấp delete/admin nếu publish chỉ cần create/write.
- Không đưa token vào artifact, log, cache hoặc output giữa các job.
- Ghi audit event cho identity issuance, registry push và release digest.

Ví dụ trust condition khái niệm:

```text
issuer      = trusted CI OIDC issuer
audience    = registry://release-project
repository  = org/sample-service
ref         = refs/heads/main
workflow    = .github/workflows/trusted-release.yml
environment = release
permission  = packages:write on sample-service only
```

Đây là điều kiện tham khảo. Cú pháp thật phụ thuộc cloud/registry identity provider. Cần kiểm tra token claim được phát ra và trust policy thực tế ở hệ thống đích. Không chỉ dựa vào điều kiện if trong YAML vì contributor có thể đề xuất thay đổi workflow; control plane và IAM phải thực thi trust boundary.

## 10. W7 — Bảo vệ workflow definition và approval

Workflow là code có thể quyết định quyền của job. Bảo vệ file workflow, reusable workflow và script build:

- Đặt CODEOWNERS cho thư mục workflows, policy và script release.
- Yêu cầu review của platform/security owner cho thay đổi trigger, permission, runner, secret, environment và action.
- Bật branch protection/ruleset, required checks và review count phù hợp.
- Hạn chế quyền bypass admin; audit mỗi lần bypass.
- Bảo vệ release environment với required reviewer.
- Không để PR thay đổi workflow tự loại bỏ required check hoặc approval.
- Dùng reusable workflow được bảo vệ nếu tổ chức có cơ chế enforce centrally.

Ví dụ CODEOWNERS:

```text
/.github/workflows/       @org/platform-security
/ci/                     @org/release-engineering
/policy/                 @org/security-engineering
```

Tên team là placeholder. Cần thay bằng team thực tế và cấu hình branch rules để review thực sự được enforce. CODEOWNERS một mình không ngăn admin bypass nếu control plane cho phép bỏ qua.

### Approval phải gắn với đối tượng cụ thể

Approval production nên gắn với release, artifact digest, environment và phạm vi thay đổi. Approval chỉ dựa vào tên workflow hoặc nút manual không bảo đảm artifact không bị thay sau khi duyệt.

## 11. W8 — Kiểm tra các trigger nguy hiểm

Một số trigger có thể làm workflow đặc quyền chạy trong ngữ cảnh không dự kiến:

| Trigger/pattern | Rủi ro | Kiểm soát |
|---|---|---|
| pull_request từ fork | Source do bên ngoài kiểm soát | Không secret, read-only, runner P0 |
| pull_request_target | Workflow có thể chạy trong context base repo với quyền/secret nhạy cảm | Không checkout/execute code từ PR; tránh dùng cho build/test |
| workflow_run | Workflow đặc quyền có thể tiêu thụ artifact/output của workflow khác | Xác minh source run, actor, workflow ID, digest và provenance; tốt nhất build lại từ protected commit |
| workflow_dispatch | Người dùng có thể chọn ref/input không mong muốn | Giới hạn actor, protected ref, validate input và approval |
| schedule | Chạy không có người quan sát, có thể dùng credential lâu dài | Identity scope hẹp, owner, alert và audit |
| push trên mọi branch/tag | Ref không tin cậy có thể kích hoạt job | Allowlist protected branch/tag và xác minh source |

Không sử dụng pull_request_target để checkout và chạy script từ pull request. Nếu cần metadata/comment automation, giữ job chỉ thao tác metadata bằng API, không thực thi code PR, và tách khỏi job validation.

## 12. W9 — Thực hiện negative test

Chạy các kiểm tra sau trong repository lab. Dùng marker vô hại và credential thử nghiệm; không cố đọc hoặc xuất secret thật.

| Test | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| PR không có secret | Tạo PR từ fork và quan sát job context | Không có secret/credential phát hành |
| PR không có OIDC | Kiểm tra permission job và token issuance audit | Không có identity publish/deploy |
| PR không ghi registry | Thử push marker vào namespace lab từ job P0 | Registry từ chối |
| PR không dùng trusted runner | Quan sát runner pool/identity | Chỉ runner P0 được cấp |
| Cache không đi qua trust boundary | Tạo cache marker trong PR rồi chạy trusted build | Trusted build không restore marker |
| Artifact PR không được promote | Tạo artifact test từ PR | Publish workflow không nhận artifact đó |
| Workflow không được sửa lén | Thay trigger/permission trong PR | Required review/check chặn merge |
| Mutable action bị chặn | Đổi SHA pin thành tag trong PR | Policy check từ chối |
| Wrong digest | Thay manifest digest bằng giá trị khác trong lab | Evidence verifier từ chối |
| Wrong source SHA | Dùng manifest từ commit khác | Release verification fail |
| Wrong environment | Dùng identity thử nghiệm staging cho production | IAM/environment policy deny |
| Expired approval | Dùng approval record hết hạn | Publish/deploy bị chặn |

Ghi kết quả, run ID, source SHA, workflow revision và log reference. Không lưu token hoặc secret value trong báo cáo.

## 13. W10 — Kiểm tra log và evidence

Để kiểm toán được ranh giới tin cậy, thu thập:

- PR number, repository ID, fork/source repository, actor và source SHA.
- Workflow ID/revision, trigger, run ID và job permission.
- Runner pool, image digest, ephemeral lifecycle và teardown result.
- Secret access audit và OIDC token issuance event.
- Cache key/namespace, writer/reader identity và artifact transfer reference.
- Build source SHA, dependency lock digest, SBOM và scan report.
- Artifact digest, provenance, signer identity và policy version.
- Publish approval, registry target và push result.
- Deployment approval, target environment, digest và actor nếu có.

PR validation không nên ghi dữ liệu nhạy cảm hoặc toàn bộ environment vào log. Log phải được lưu ở hệ thống ngoài quyền của contributor và runner job. Nếu thiếu audit source hoặc không thể xác định run nào tạo artifact, không thể kết luận luồng release đã được bảo vệ đầy đủ.

## 14. W11 — So sánh trước và sau

Điền ma trận sau sau khi hoàn thành lab:

| Kiểm soát | Trước lab | Sau lab | Evidence |
|---|---|---|---|
| PR runner isolation |  |  |  |
| PR token permission |  |  |  |
| Secret availability |  |  |  |
| OIDC identity |  |  |  |
| Cache namespace |  |  |  |
| Artifact trust |  |  |  |
| Workflow protection |  |  |  |
| Publish permission |  |  |  |
| Provenance/digest verification |  |  |  |
| Audit coverage |  |  |  |

Mỗi ô “Sau lab” cần được hỗ trợ bằng cấu hình hoặc test result. Không ghi PASS chỉ vì workflow chạy thành công.

## 15. GitLab CI: cách tách hai luồng

Với GitLab CI, dùng rules và runner tag để tách merge request validation khỏi trusted branch build. Ví dụ khung:

```yaml
stages:
  - validate
  - build
  - verify
  - publish

pr_validation:
  stage: validate
  tags:
    - ephemeral-untrusted
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - ./ci/test.sh
    - ./ci/scan.sh

trusted_build:
  stage: build
  tags:
    - trusted-build-ephemeral
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/build.sh
    - ./ci/scan.sh
    - ./ci/create-sbom.sh
    - ./ci/create-provenance.sh
  artifacts:
    paths:
      - dist/
      - evidence/
    expire_in: 1 week

verify_release:
  stage: verify
  tags:
    - release-verify-ephemeral
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: trusted_build
      artifacts: true
  script:
    - /opt/release-tools/verify-evidence dist/ evidence/
  artifacts:
    reports:
      dotenv: verify.env

publish_release:
  stage: publish
  tags:
    - release-ephemeral
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  needs:
    - job: trusted_build
      artifacts: true
    - job: verify_release
      artifacts: true
  environment:
    name: release
  id_tokens:
    REGISTRY_ID_TOKEN:
      aud: https://registry.example.internal
  script:
    - /opt/release-tools/check-digest dist/ "$VERIFIED_DIGEST"
    - /opt/release-tools/publish-by-digest dist/
```

Đây là ví dụ khung; verifier cần ghi VERIFIED_DIGEST vào verify.env sau khi xác minh và phát hành dotenv report. Cần cấu hình protected runner, protected branch, protected environment và deployment approval ở cấp GitLab. when: manual không tự chứng minh approval độc lập. Kiểm tra semantics của rules, CI_JOB_TOKEN, id_tokens, protected variables và runner theo phiên bản/gói đang sử dụng. Publish job chỉ chạy sau verify_release thành công, nhận artifact từ trusted build cùng pipeline/ref, đối chiếu digest với kết quả verify và chỉ dùng OIDC token trong job publish.

Không dùng artifact từ merge request pipeline làm đầu vào release. Nếu cần artifact preview, giữ ở registry/namespace riêng và không cấp quyền promotion.

## 16. Jenkins: cách tách hai luồng

Với Jenkins, tạo folder/job riêng và phân quyền rõ:

- Job PR validation chạy trên agent P0, không bind credential publish/deploy.
- Job release chỉ được trigger từ protected branch/webhook đã xác minh.
- Shared library release được pin revision và quản lý bởi owner riêng.
- Credential chỉ được bind trong stage publish sau khi verification đạt.
- Agent label không thay thế isolation; dùng agent/VM ephemeral cho từng trust domain.
- Quyền Replay/Configure/Script Approval/Manage Credentials được giới hạn.
- Audit job configuration, credential access, approval và agent lifecycle.

Ví dụ Declarative Pipeline minh họa:

```groovy
pipeline {
  agent none
  stages {
    stage('PR validation') {
      when { changeRequest() }
      agent { label 'ephemeral-untrusted' }
      steps {
        sh './ci/test.sh'
        sh './ci/scan.sh'
      }
    }
    stage('Trusted release') {
      when {
        branch 'main'
      }
      agent { label 'trusted-build-ephemeral' }
      steps {
        sh './ci/build.sh'
        sh './ci/scan.sh'
        sh './ci/create-sbom.sh'
        sh './ci/create-provenance.sh'
      }
    }
  }
}
```

Đây chỉ là cấu trúc minh họa cho cách chọn agent theo stage. Trong triển khai thật, giữ PR Jenkinsfile từ repository contributor trong job PR riêng; trusted release job nên lấy pipeline definition từ repository/shared library được bảo vệ và chỉ chạy từ protected ref. Không bind credential ở cấp folder dùng chung. Điều kiện when trong Jenkinsfile không đủ nếu contributor có thể sửa Jenkinsfile; webhook/ref validation, job permissions và credential policy phải được bảo vệ ngoài nội dung PR.

## 17. Các tình huống lỗi và cách xử lý

| Tình huống | Hành động |
|---|---|
| PR validation cần một secret để test | Dùng mock/test service hoặc credential thử nghiệm không có quyền release; không cấp secret production |
| Scanner không chạy hoặc timeout | Trạng thái UNKNOWN/ERROR; không coi là pass |
| Runner P0 không teardown | Quarantine runner và điều tra credential/process còn lại |
| Trusted build restore cache không rõ writer | Tắt cache restore, tạo namespace mới và kiểm tra integrity |
| Artifact digest không khớp provenance | Chặn publish, giữ evidence và điều tra build/handoff |
| OIDC trust policy quá rộng | Thu hẹp issuer/audience/subject/ref/environment ở hệ thống đích |
| Action upstream bị compromise | Block digest/version, đánh giá run/artifact đã dùng và revoke quyền liên quan |
| Release workflow được trigger từ ref lạ | Dừng job trước khi cấp identity; kiểm tra trigger/control plane |
| Approval không gắn với digest | Yêu cầu approval mới gắn với artifact cụ thể |
| Audit log thiếu run ID hoặc source SHA | Đánh dấu evidence không đầy đủ và sửa instrumentation trước release |

Khi gặp lỗi, không thêm continue-on-error hoặc bỏ security gate để làm pipeline xanh. Xác định control bị lỗi, phạm vi ảnh hưởng và cách khôi phục có audit.

## 18. Tiêu chí hoàn thành lab

Lab đạt khi có đủ bằng chứng cho các điều kiện:

- PR validation chạy được test/scan trên source không tin cậy.
- PR job chỉ có quyền đọc cần thiết, không có secret hoặc OIDC publish identity.
- PR runner được cô lập khỏi trusted/release runner.
- Cache và artifact PR không được trusted release sử dụng.
- Workflow release chỉ chạy từ protected branch/ref đã xác minh.
- Trusted build tạo artifact từ commit SHA đã merge.
- Artifact có digest và evidence gắn với source/workflow/builder.
- Publish job là job duy nhất có quyền ghi registry.
- Publish identity ngắn hạn và bị giới hạn ở namespace cần thiết.
- Verifier chặn sai digest, sai source, thiếu provenance hoặc gate không đạt.
- Negative tests chứng minh các đường vượt trust boundary bị từ chối.
- Log/evidence có thể nối PR, merge commit, build run, artifact digest và publish event.

Nếu một điều kiện chưa kiểm chứng được, ghi NOT_VERIFIED và nêu evidence còn thiếu. Không đánh dấu lab hoàn tất chỉ dựa vào một lần workflow chạy thành công.

## 19. Câu hỏi tự đánh giá

1. Vì sao PR từ fork phải được xem là mã không tin cậy kể cả khi contributor có tài khoản hợp lệ?
2. Vì sao pull_request_target có thể tạo rủi ro nếu checkout và chạy source từ PR?
3. Những quyền nào PR validation thực sự cần và những quyền nào phải bị loại bỏ?
4. Làm sao chứng minh PR không thể đọc secret hoặc lấy OIDC identity dùng để publish?
5. Vì sao cache writer/reader phải được tách theo trust domain?
6. Vì sao artifact PR không nên được đưa thẳng vào publish job?
7. Trusted release xác định source commit và workflow revision như thế nào?
8. Publish job cần những điều kiện gì trước khi nhận identity?
9. Verifier cần kiểm tra những claim nào trong provenance và artifact digest?
10. Khi policy engine hoặc audit source lỗi, release nên xử lý ra sao?
11. Bằng chứng nào cho thấy runner untrusted đã được teardown và không còn credential?
12. Nếu release được trigger bởi tag, cần bảo vệ tag và xác minh nguồn thế nào?

## 20. Checklist vận hành sau lab

- [ ] PR validation và trusted release có workflow/job boundary riêng.
- [ ] PR validation không có secret, OIDC write, publish token hoặc deploy role.
- [ ] Token permission mặc định read-only và job chỉ khai báo quyền cần thiết.
- [ ] PR runner ephemeral, isolated, không có host/cloud credential.
- [ ] Workflow definition, reusable workflow và release script được bảo vệ bằng review.
- [ ] Trigger release chỉ nhận protected source/ref.
- [ ] Trusted build không restore cache do PR ghi.
- [ ] Artifact PR không được dùng làm release input.
- [ ] Trusted build ghi source SHA, workflow revision, run ID và artifact digest.
- [ ] SBOM, scan report và provenance gắn với đúng artifact digest.
- [ ] Publish job xác minh evidence trước khi lấy identity.
- [ ] OIDC trust policy giới hạn repository, workflow, ref, audience và environment.
- [ ] Registry permission chỉ cho phép write vào namespace cần thiết.
- [ ] Approval gắn với release/digest/target cụ thể.
- [ ] Negative test được chạy định kỳ và kết quả được lưu.
- [ ] Audit log đủ để nối source, workflow, runner, artifact, approval và publish.

Tách kiểm thử đóng góp bên ngoài khỏi luồng công bố đặc quyền giúp pipeline tiếp nhận đóng góp mà không trao quyền phát hành cho mã chưa được tin cậy. Ranh giới này chỉ đáng tin khi được thực thi đồng thời ở workflow, runner, cache, artifact, identity provider, registry và control plane; các bước kiểm chứng cùng negative test cung cấp bằng chứng rằng quyền đặc biệt chỉ xuất hiện sau khi source và artifact đã qua quy trình trusted.
