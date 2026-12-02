# Giới hạn xuất bản release cho nguồn và nhánh được tin cậy

> **Chương:** CI/CD  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Thiết kế pipeline để chỉ source repository, branch, tag, workflow và danh tính CI được tin cậy mới có thể publish hoặc promote release vào Sonatype Nexus Repository. Hostname, repository, branch, account và lệnh trong ví dụ là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyền publish artifact với điều kiện source/branch được phép phát hành.
2. Định nghĩa allowlist cho source repository, branch, tag, trigger và CI identity.
3. Ngăn pull request, fork, branch thử nghiệm và workflow không tin cậy tiếp cận release credential.
4. Tách candidate/snapshot repository khỏi hosted repository chứa release.
5. Cấu hình Nexus role để publisher chỉ ghi vào repository cần thiết.
6. Dùng protected branch, protected tag, approval gate và environment protection ở CI.
7. Build một lần, kiểm thử và promote đúng artifact đã được xác minh.
8. Liên kết release với commit, pipeline run, publisher identity, digest, signature và provenance.
9. Kiểm thử positive/negative path để chứng minh nhánh không tin cậy không thể phát hành.
10. Thu hồi credential và điều tra khi release được publish từ nguồn không hợp lệ.

**Nguyên tắc cốt lõi:** Nexus kiểm soát principal được phép ghi vào repository; CI phải chứng minh pipeline đang chạy từ source repository, ref và trigger được phép. Chỉ kiểm tra tên branch trong một script không đủ để bảo vệ release nếu untrusted workflow vẫn lấy được credential publisher.

## 2. Tại sao cần giới hạn nguồn và nhánh?

Một pipeline có thể chạy trên nhiều loại sự kiện:
- Push lên branch phát triển.
- Pull request từ branch nội bộ.
- Pull request từ fork bên ngoài.
- Push lên branch release.
- Tạo hoặc cập nhật tag.
- Chạy thủ công.
- Scheduled build.
- Re-run workflow từ một commit cũ.
- Workflow được gọi bởi repository hoặc workflow khác.

Các sự kiện này có mức tin cậy khác nhau. Một pull request có thể thay đổi build script, dependency, workflow file hoặc lệnh được thực thi. Nếu pipeline cấp cùng một token release cho mọi sự kiện, mã chưa được review có thể lấy secret và publish artifact.

| Rủi ro | Kết quả có thể xảy ra |
|---|---|
| Fork PR nhận release secret | Người ngoài có thể publish hoặc đọc credential |
| Branch feature được quyền push release | Artifact chưa review xuất hiện trong hosted release |
| Tag không được bảo vệ | Người không có quyền tạo tag phát hành version giả |
| Workflow chạy từ repository khác | Credential bị dùng ngoài source project dự kiến |
| Release job checkout nhầm commit | Artifact không tương ứng với commit đã phê duyệt |
| Build lại sau QA | Bytes release khác bytes đã test |
| Dùng chung publisher token | Khó xác định pipeline nào đã ghi artifact |
| CI có quyền delete/admin | Pipeline bị chiếm có thể phá repository hoặc security config |

Nguồn tin cậy phải bao gồm repository identity, ref, trigger, workflow/builder identity và approval. Branch name chỉ là một thuộc tính trong policy.

## 3. Mô hình tin cậy cho release

```mermaid
flowchart TD
  A["Source repository"] --> B{"Trigger và ref có được tin cậy?"}
  B -->|Không| C["Build/test không có release secret"]
  B -->|Có| D["Build từ commit cố định"]
  D --> E["Candidate hoặc staging hosted"]
  E --> F["Test, scan, digest, provenance"]
  F --> G{"Quality gate và approval đạt?"}
  G -->|Không| H["Reject / quarantine"]
  G -->|Có| I["Promote đúng artifact đã xác minh"]
  I --> J["Nexus release hosted"]
  J --> K["Consumer group: read-only"]
  K --> L["Deploy version/digest đã duyệt"]
```

| Giai đoạn | Nguồn/identity | Nơi lưu | Quyền chính |
|---|---|---|---|
| PR validation | PR commit/fork; untrusted | Không publish hoặc candidate cô lập | Không release secret; không release write |
| Branch integration | Branch được phép, chưa phải release | Snapshot/candidate hosted | Add vào repository thử nghiệm |
| Release candidate | Protected source/ref, trusted CI | Candidate hosted | Add candidate, readback |
| Approval/promotion | Release workflow có approval | Release hosted | Promote/publish theo quy trình |
| Consumption | Runtime/developer CI | Group endpoint | Read/browse |

Nexus không tự suy ra Git branch hoặc SCM approval từ HTTP PUT. CI cần enforce source policy trước khi cung cấp credential; Nexus là lớp phân quyền repository độc lập.

## 4. Định nghĩa trusted source policy

Viết policy thành điều kiện có thể kiểm tra, review và audit.

### 4.1. Source repository identity

Allowlist source repository theo định danh ổn định:
- Host/organization/project ID của SCM.
- Repository ID hoặc canonical URL.
- Repository owner/team được phê duyệt.
- Workflow file nằm trong repository đã review.
- Không chỉ so chuỗi repository name có thể trùng giữa fork.

Ví dụ policy minh họa:

```yaml
releasePolicy:
  source:
    scmHost: git.example.internal
    organization: platform
    repositoryId: billing-api
    canonicalRepository: platform/billing-api
  builder:
    workflow: .ci/release.yml
    trustedRunner: release-runner
```

Đây là schema policy minh họa, không phải cấu hình Nexus. Lấy repository identity từ CI provider context đáng tin thay vì nhận giá trị tùy ý từ input của người chạy workflow.

### 4.2. Branch allowlist

Ví dụ:
- `main`: branch tích hợp đã bảo vệ; có thể tạo candidate hoặc release theo gate.
- `release/*`: branch bảo trì release; chỉ maintainer được push/merge.
- `feature/*`: build/test, không có release credential.
- `bugfix/*`: build/test, không publish production release.
- `experimental/*`: chỉ publish vào sandbox nếu có nhu cầu.

Không coi branch prefix là bằng chứng branch được bảo vệ. Kiểm tra branch protection/ruleset trên SCM: required review, required status checks, restriction quyền push, bypass policy và yêu cầu cập nhật branch.

Một branch tên `release/1.4` do người ngoài tạo trong fork không tương đương branch release được bảo vệ trong repository chính.

### 4.3. Tag allowlist

Tag phát hành cần policy riêng:
- Quy ước tên như `vMAJOR.MINOR.PATCH`.
- Protected tag/ruleset chỉ maintainer/release automation được tạo hoặc cập nhật.
- Không cho force-move tag đã phát hành.
- Tag cần trỏ tới commit trong branch/release history được chấp thuận.
- Pipeline xác minh tag name, commit SHA, repository ID và protected status.
- Ghi tag, commit SHA và digest vào release record.

Regex tag chỉ xác minh hình thức tên. Tag `v1.4.2` không tự chứng minh commit hoặc người tạo được tin cậy. Với release quan trọng, kết hợp protected tag, annotated/signed tag theo policy và approval.

### 4.4. Trigger allowlist

Cho phép release job chạy từ các trigger được định nghĩa:
- Push vào protected release branch.
- Tạo protected tag theo naming policy.
- Manual dispatch chỉ từ trusted ref, với approver được chỉ định.
- Reusable workflow chỉ được gọi bởi repository/workflow allowlist.

Từ chối hoặc loại quyền publish với pull request từ fork; pull request chưa qua gate tin cậy; branch ngoài allowlist; workflow từ repository khác; scheduled job lấy code từ untrusted ref; manual run chọn arbitrary commit/ref ngoài policy.

Kiểm tra cả event type và ref. Chỉ kiểm tra `branch == main` có thể bỏ sót workflow chạy theo pull request hoặc fork context.

## 5. Protected branch và protected tag

### 5.1. Branch protection

Cấu hình tại SCM theo policy tổ chức:
- Bắt buộc pull request review.
- Required status checks phải đến từ workflow đáng tin cậy.
- Hạn chế direct push vào branch quan trọng.
- Hạn chế force push và branch deletion.
- Quy định ai có quyền bypass rule.
- Bắt buộc code owner review cho build/release workflow và dependency policy.
- Giữ lịch sử thay đổi workflow có thể audit.

Build file, Dockerfile, package manifest, release script và workflow YAML đều có thể ảnh hưởng artifact. Review workflow changes quan trọng như review application code.

### 5.2. Protected tag

Bảo vệ tag namespace phát hành:
- Chỉ release manager hoặc release automation được tạo tag.
- Không cho sửa tag đã phát hành.
- Audit người tạo tag và commit đích.
- Xác minh tag trỏ tới commit được review.
- Không dùng lại tag/version sau khi publish.

Nếu SCM không hỗ trợ protected tag, dùng release controller riêng hoặc approval gate có quyền kiểm soát tag và ghi evidence.

### 5.3. Kiểm tra commit thực tế

Release job phải ghi và dùng commit SHA cố định:
- Xác nhận checkout không ở trạng thái branch/commit khác dự kiến.
- Xác minh SHA từ event context với SHA được checkout.
- Không build từ tên branch mutable rồi sau đó lấy commit mới nhất.
- Kiểm tra tag target commit.
- Gắn commit SHA vào build metadata/provenance.

Giá trị branch/ref hiển thị trong UI không thay thế commit SHA bất biến.

## 6. Thiết kế quyền Nexus theo giai đoạn

### 6.1. Repository layout đề xuất

```text
maven-snapshots       hosted
maven-candidates      hosted
maven-releases        hosted
maven-public          group

npm-candidates        hosted
npm-releases          hosted
npm-group             group

docker-candidates     hosted
docker-releases       hosted
docker-group          group

raw-candidates        hosted
raw-releases          hosted
raw-public            group
```

Tên repository là ví dụ; Nexus recipe và format thực tế có thể khác. Tách candidate khỏi release giúp client không vô tình resolve artifact chưa duyệt.

### 6.2. Role theo nhiệm vụ

| Identity/role | Candidate | Release | Group | Admin |
|---|---|---|---|---|
| PR validation | Không publish hoặc sandbox riêng | Không | Không cần | Không |
| Branch CI publisher | Add theo scope được duyệt | Không | Read nếu cần | Không |
| Release candidate publisher | Add | Không | Readback nếu cần | Không |
| Release promoter | Read candidate, add/promote release theo workflow | Quyền cần thiết | Read verify | Không |
| Consumer | Không | Không | Read/browse | Không |
| Repository admin | Theo nhiệm vụ | Theo nhiệm vụ | Quản lý member/config | Repository admin |

Một publisher token chỉ nên ghi vào đúng hosted repository và namespace. Không cấp nx-admin, user-management, repository delete hoặc quyền sửa realm cho pipeline phát hành.

### 6.3. Repository privileges

Privilege ID thường có dạng repository-view theo format, repository và action:
- `nx-repository-view-maven2-maven-candidates-add`
- `nx-repository-view-maven2-maven-releases-add`
- `nx-repository-view-docker-docker-candidates-add`
- `nx-repository-view-raw-raw-releases-read`

ID chính xác phụ thuộc Nexus instance và format. Xác minh tại **Security → Privileges** hoặc API Reference. Một số upload UI/API cần privilege bổ sung; không suy luận permission chỉ từ tên action.

Role publisher release không được gán cho principal chạy PR. Nếu promotion là thao tác copy/redeploy qua API, kiểm tra privilege của cả source và destination endpoint.

## 7. Quản lý credential trong pipeline

### 7.1. Credential theo trust level

Tạo credential khác nhau:
- PR validation: không có release credential.
- Branch CI: token candidate hoặc snapshot có scope hẹp.
- Release publisher: token riêng chỉ ghi release repository được duyệt.
- Consumer: read-only token trên group.
- Repository administration: identity riêng, không đưa vào build job.

Nếu Nexus hỗ trợ Service Account Tokens trong version/edition hiện tại, gán role riêng và expiration cho từng automation. Với cơ chế credential khác, vẫn áp dụng một principal cho một nhiệm vụ.

### 7.2. Secret chỉ xuất hiện trong release job

Đặt điều kiện để secret được inject sau khi:
1. Source repository ID khớp allowlist.
2. Event type khớp release policy.
3. Ref là protected branch/tag.
4. Commit đã được xác minh.
5. Required tests/scans đạt.
6. Environment approval hoàn tất nếu policy yêu cầu.

Không chỉ ẩn secret khỏi log; phải ngăn workflow không tin cậy truy cập secret ngay từ đầu.

### 7.3. Fork và pull request

Đối với fork PR:
- Chạy lint/unit tests không cần credential.
- Dùng runner cô lập và không mount secret release.
- Không checkout và thực thi code không tin cậy trong context có release credential.
- Không dùng trigger có quyền của base repository để chạy code fork mà không có isolation/approval phù hợp.
- Đặc biệt review workflow có checkout PR code, reusable workflow và quyền ghi token.

Nếu cần kiểm thử publish trong PR, dùng Nexus sandbox và credential ngắn hạn riêng, không có quyền release.

## 8. Điều kiện release trong CI

### 8.1. Gate theo nhiều thuộc tính

Một release job có thể dùng điều kiện logic:

```text
ALLOW_RELEASE =
  SOURCE_REPOSITORY_ID in TRUSTED_REPOSITORIES
  AND EVENT_TYPE in ALLOWED_RELEASE_EVENTS
  AND REF is protected
  AND REF matches release branch or version tag policy
  AND CHECKED_OUT_COMMIT == EVENT_COMMIT
  AND REQUIRED_CHECKS == PASS
  AND APPROVAL == GRANTED
  AND RELEASE_CREDENTIAL is available
```

Đây là logic minh họa. CI provider context và expression syntax khác nhau; phải dùng field do provider cấp và kiểm tra behavior của từng event.

### 8.2. Pseudocode pipeline

```yaml
jobs:
  validate:
    runs-on: standard-runner
    steps:
      - checkout-source
      - lint
      - unit-tests
      # Không có Nexus release secret.

  candidate:
    needs: validate
    if: trusted_source_and_allowed_branch
    environment: candidate
    steps:
      - checkout-exact-commit
      - build
      - create-digest
      - publish-to-candidate-with-limited-token

  release:
    needs: candidate
    if: protected_release_ref_and_approved
    environment: production-release
    steps:
      - verify-source-commit
      - verify-candidate-digest
      - scan-and-verify-provenance
      - require-release-approval
      - promote-the-same-artifact
      - read-back-and-compare-digest
```

Pseudocode không phải YAML chạy trực tiếp trên một CI vendor. Thay expression, environment approval và checkout action bằng cú pháp chính thức của nền tảng. Không coi if expression là cơ chế bảo vệ duy nhất; permission, protected environment và secret access cũng phải được cấu hình.

### 8.3. Ví dụ điều kiện GitHub Actions mang tính minh họa

Workflow release có thể giới hạn event và ref, đồng thời yêu cầu protected ref:

```yaml
on:
  push:
    branches:
      - main
      - "release/**"
    tags:
      - "v*"

jobs:
  publish:
    if: >-
      github.event_name == 'push' &&
      github.ref_protected == true &&
      (
        github.ref == 'refs/heads/main' ||
        startsWith(github.ref, 'refs/heads/release/') ||
        startsWith(github.ref, 'refs/tags/v')
      )
    environment: nexus-production
    permissions:
      contents: read
    steps:
      - name: Checkout the event commit
        uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
      - name: Publish
        run: ./ci/publish-release.sh
        env:
          NEXUS_URL: ${{ secrets.NEXUS_URL }}
          NEXUS_USER: ${{ secrets.NEXUS_RELEASE_USER }}
          NEXUS_TOKEN: ${{ secrets.NEXUS_RELEASE_TOKEN }}
```

Đây là ví dụ để thảo luận, không phải workflow production hoàn chỉnh. Cần:
- Bảo vệ main, release/** và tag v* bằng repository rulesets/protection.
- Giới hạn ai có thể bypass protection.
- Cấu hình environment nexus-production yêu cầu reviewer nếu policy cần.
- Đặt secret ở environment/job phù hợp; không đặt organization-wide scope nếu không cần.
- Pin action theo full commit SHA theo policy supply-chain của tổ chức thay vì chỉ dùng tag version.
- Kiểm tra checkout SHA trùng event SHA và xác thực repository identity.
- Không dùng cùng release token trong PR/test workflow.
- Giữ workflow file và publisher script được code-owner review.

Field github.ref_protected chỉ phản ánh protection/ruleset của ref theo CI provider context; nó không thay thế allowlist repository ID, approval, tag-to-commit validation hoặc kiểm tra quyền thực tế.

## 9. Publish candidate và promote release

### 9.1. Publish candidate

Branch CI được phép build có thể publish candidate:
- Tag candidate chứa commit/build ID để truy vết.
- Candidate repository không nằm trong consumer group production.
- Candidate publisher không có quyền ghi release.
- Candidate có digest, checksum và pipeline metadata.
- Không tái sử dụng path/version của release production.

Ví dụ path Raw:

```text
/raw-candidates/billing-api/commit-SHORT_SHA/billing-api.tar.gz
```

Ví dụ Docker candidate reference:

```text
registry.example.com/docker-candidates/billing-api:build-1842
```

Tag candidate có thể mutable tùy registry policy; ghi digest ngay sau publish.

### 9.2. Promote đúng artifact đã test

1. Build artifact từ commit được phép.
2. Publish vào candidate hosted.
3. Lấy digest/checksum sau khi Nexus lưu.
4. Chạy test, scan và verify signature/provenance trên đúng digest.
5. Tạo approval record liên kết commit, pipeline run và digest.
6. Promote/copy chính artifact candidate sang release hosted theo API/format phù hợp.
7. Readback từ release endpoint và so digest.
8. Ghi release record và thông báo consumer.

Không build lại sau QA rồi publish file mới mang cùng version. Rebuild có thể tạo bytes khác do timestamp, dependency drift, toolchain hoặc environment.

### 9.3. Không dùng mutable alias làm bằng chứng release

Alias như latest, stable hoặc Docker tag có thể thay đổi. Dùng version bất biến và digest:
- Maven: coordinates version, repository origin và checksum.
- npm: package/version và integrity trong lockfile.
- Docker/OCI: image manifest/index digest.
- Helm: chart version, archive hash hoặc OCI digest.
- Raw: versioned path, manifest và SHA-256.

Nếu alias cần thiết cho consumer, chỉ cập nhật sau khi release đã xác minh và ghi lại target digest.

## 10. Ví dụ lệnh publish an toàn

### 10.1. Raw hosted

Mẫu upload chỉ chạy trong release job đã qua policy gate:

```bash
set -euo pipefail

test -n "$NEXUS_URL"
test -n "$NEXUS_RELEASE_USER"
test -n "$NEXUS_RELEASE_TOKEN"
test -f "dist/billing-api.tar.gz"

sha256sum "dist/billing-api.tar.gz" > "dist/billing-api.tar.gz.sha256"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_RELEASE_USER:$NEXUS_RELEASE_TOKEN" \
  --upload-file "dist/billing-api.tar.gz" \
  "$NEXUS_URL/repository/raw-releases/billing-api/1.4.2/billing-api.tar.gz"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_RELEASE_USER:$NEXUS_RELEASE_TOKEN" \
  --upload-file "dist/billing-api.tar.gz.sha256" \
  "$NEXUS_URL/repository/raw-releases/billing-api/1.4.2/billing-api.tar.gz.sha256"
```

Script cần kiểm tra release gate trước khi được gọi. Nexus credential không tự biết Git branch; nếu script chỉ được gọi thủ công từ branch bất kỳ, điều kiện CI bên ngoài vẫn phải ngăn.

### 10.2. Maven

Maven deploy cần cấu hình distribution repository và credentials riêng:
- settings.xml chứa server ID khớp distributionManagement.
- Release job chỉ chạy trên trusted ref.
- Snapshot và release dùng hosted repositories/policy riêng.
- Không cung cấp settings chứa release server credentials cho PR job.
- Không redeploy version đã phát hành nếu policy yêu cầu immutable.

Ví dụ cấu hình rút gọn:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Credential được inject vào settings.xml của job qua secret store, không commit vào repository. Branch feature chỉ publish snapshot nếu policy cho phép.

### 10.3. Docker/OCI

- Branch CI publish candidate tag có build ID.
- Release job push/promote version tag chỉ sau approval.
- Consumer production pin manifest/index digest.
- Không cho PR pipeline sử dụng Docker push credential của release.
- Tách Docker hosted candidate/release và group consumer nếu cần trust boundary.

Ví dụ kiểm tra digest sau khi push:

```bash
docker build -t "$IMAGE_NAME:$BUILD_ID" .
docker push "$IMAGE_NAME:$BUILD_ID"
docker buildx imagetools inspect "$IMAGE_NAME:$BUILD_ID"
```

Ghi digest trong output/release record. Lệnh cụ thể phụ thuộc Docker/Buildx version và registry layout.

## 11. Kiểm tra source, commit và provenance trước promote

Release gate cần lưu evidence:

| Evidence | Kiểm tra |
|---|---|
| Source repository | ID/owner/canonical URL trong allowlist |
| Event | Trigger được phép, không phải fork PR |
| Ref | Protected branch/tag và naming policy |
| Commit | SHA checkout trùng event/approved commit |
| Workflow | File workflow và publisher script được review |
| CI identity | Runner/workload identity được trust |
| Tests | Required checks đạt trên commit đó |
| Approval | Người/nhóm có quyền đã approve |
| Artifact digest | Digest sau upload trùng digest được scan/test |
| Provenance | Subject digest, source và builder identity hợp lệ |
| Release target | Hosted repository đúng policy |

Provenance không có giá trị nếu subject không khớp artifact release. Approval gắn với version name nhưng không gắn digest có thể approve nhầm bytes sau khi artifact bị thay đổi.

### 11.1. Release manifest mẫu

```yaml
release:
  project: billing-api
  sourceRepository: platform/billing-api
  sourceCommit: FULL_GIT_SHA
  ref: refs/tags/v1.4.2
  refProtected: true
  event: push
  workflow: .ci/release.yml
  pipelineRun: release-1842
  publisher: ci-billing-release

artifact:
  format: raw
  repository: raw-releases
  path: billing-api/1.4.2/billing-api.tar.gz
  sha256: FULL_SHA256

quality:
  requiredChecks: passed
  signature: verified
  provenance: verified
  approval: release-approval-771

promoted:
  targetRepository: raw-releases
  at: "2026-11-30T12:00:00Z"
```

Đây là record minh họa, không phải schema Nexus bắt buộc. Không đưa password/token/private key vào manifest. Ghi digest cụ thể và lưu record tại nơi có retention/audit phù hợp.

## 12. Kiểm thử negative path

Một release policy chỉ đáng tin khi đường đi không hợp lệ bị từ chối.

| Scenario | Kết quả mong đợi |
|---|---|
| Push vào feature branch | Không có release credential; không ghi release hosted |
| Fork pull request | Test cô lập; không có release secret |
| PR workflow sửa publisher script | Không chạy trong release trust context |
| Tag không protected | Release job từ chối |
| Tag đúng tên nhưng commit ngoài release history | Release gate từ chối |
| Source repository ID không allowlist | Không được cấp release credential |
| Manual run từ branch không tin cậy | Job từ chối |
| Trusted branch nhưng required test fail | Không publish/promote |
| Approval bị từ chối/chưa có | Không promote release |
| Candidate digest đổi sau approval | Digest mismatch; stop release |
| Publisher token thử add vào hosted khác | Nexus từ chối |
| Publisher token thử delete artifact | Nexus từ chối nếu role không có delete |
| Consumer token thử publish | Nexus từ chối |
| Tag đã phát hành bị di chuyển | SCM ruleset từ chối; điều tra nếu vẫn xảy ra |

### 12.1. Ma trận test trước production

Tạo repository lab và account lab:
1. Chạy trusted release path, xác nhận candidate và release flow thành công.
2. Chạy feature branch, xác nhận không có credential release.
3. Chạy PR từ fork, xác nhận không có secret.
4. Thử tag không protected, xác nhận release gate fail.
5. Thử source repo khác có cùng tên project, xác nhận allowlist từ chối.
6. Thử publisher token ghi vào repository ngoài scope, xác nhận 403.
7. Thử consumer token upload, xác nhận bị từ chối.
8. Thử thay digest giữa QA và promotion, xác nhận pipeline dừng.
9. Lưu job log đã redaction và release evidence.

Không thử ghi đè/xóa artifact production để kiểm tra negative path.

## 13. Điều tra release xuất phát từ nguồn không tin cậy

1. **Stop:** tạm dừng release job và promotion workflow.
2. **Revoke:** vô hiệu hóa token/service account nghi bị sử dụng sai.
3. **Identify:** ghi repository, path, version, digest, publisher, event, ref, commit và pipeline run.
4. **Preserve:** lưu CI logs, Nexus audit/request logs, workflow revision, approval và provenance.
5. **Scope:** xác định consumer/deployment đã lấy artifact và khoảng thời gian ảnh hưởng.
6. **Quarantine:** chặn phân phối thêm theo incident process; không xóa bằng chứng trước khi lưu.
7. **Compare:** so digest với bản đã ký/backup và release record.
8. **Rebuild:** build từ commit/workflow/runner sạch sau khi xử lý nguyên nhân.
9. **Rotate:** thay credential và signing material nếu có khả năng bị lộ.
10. **Review:** cập nhật source allowlist, branch protection, tag rules, Nexus role và pipeline tests.

Xóa artifact khỏi Nexus không thu hồi các bản đã pull về developer, registry mirror hoặc production runtime. Cần xác định consumer và remediation tại mọi nơi đã phân phối.

## 14. Vận hành và review policy

Định kỳ kiểm tra:
- Danh sách source repository được phép phát hành.
- Branch/tag protection và quyền bypass.
- Workflow/reusable workflow được phép.
- Runner identity và network egress.
- Publisher service account/token, owner, expiration và role.
- Candidate/release repository member và consumer group.
- Release redeploy/write policy.
- Approval reviewer và separation of duties.
- Log, provenance, manifest và retention.
- Negative tests sau khi thay CI provider hoặc Nexus version.

Khi thêm project mới, yêu cầu owner, release branch/tag convention, publisher identity, artifact format, target hosted, consumer endpoint và approval owner trước khi bật release credential.

## 15. Lab: khóa release cho branch và tag được tin cậy

**Bối cảnh:** project billing-api có branch main, feature/* và release/*; release tag theo dạng vX.Y.Z. Nexus có candidate và release hosted repository.

### Phần A — source policy

1. Ghi canonical SCM repository ID.
2. Định nghĩa branch/tag allowlist.
3. Bật required review/status checks cho main và release branches.
4. Tạo protection cho tag version.
5. Giới hạn bypass quyền bảo vệ.
6. Ghi workflow file và runner được phép phát hành.

### Phần B — Nexus identity

1. Tạo candidate publisher chỉ add vào candidate hosted.
2. Tạo release promoter account riêng.
3. Tạo consumer chỉ read qua group.
4. Xác minh publisher không có delete/admin.
5. Giữ release token trong secret store chỉ release job truy cập được.

### Phần C — pipeline

1. PR workflow chạy lint/test không secret.
2. Branch CI publish candidate bằng token candidate nếu branch được allowlist.
3. Release job xác minh repository ID, event, protected ref và commit SHA.
4. Chạy tests, scan, provenance và approval.
5. Promote cùng digest tới release hosted.
6. Readback, so digest và lưu release manifest.

### Phần D — negative test

1. Chạy fork PR và xác nhận không có release token.
2. Chạy feature branch và thử release gate.
3. Tạo tag không được bảo vệ và xác nhận bị từ chối.
4. Thử publisher add vào repository khác.
5. Thay digest trước bước promotion.
6. Lưu log đã redaction cùng kết quả expected/observed.

### Bảng kết quả lab

```text
Nexus version / edition: _________________________________
CI provider / project ID: ________________________________
Trusted repository ID: ___________________________________
Allowed branches: ________________________________________
Allowed tag pattern: _____________________________________
Protected ref test: ______________________________________
Allowed trigger(s): ______________________________________
Publisher identity / role: ________________________________
Candidate repository: ____________________________________
Release repository: ______________________________________
Consumer group: __________________________________________
PR/fork negative test: ___________________________________
Feature branch negative test: ____________________________
Unprotected tag negative test: ____________________________
Wrong repository negative test: __________________________
Digest verification result: ______________________________
Approval evidence: ________________________________________
Release manifest reference: ______________________________
Owner / review date: ______________________________________
```

## 16. Câu hỏi tự kiểm tra

1. Vì sao Nexus không thể tự biết Git branch đã được review hay chưa?
2. Source repository identity khác repository name ở điểm nào?
3. Vì sao phải kiểm tra cả event type và ref?
4. Fork pull request có thể gây rủi ro gì nếu release secret được inject?
5. Protected branch cần rule nào để hỗ trợ release trust?
6. Tag pattern hợp lệ có đủ chứng minh tag đáng tin không?
7. Tại sao phải xác minh tag target commit và checkout SHA?
8. Candidate hosted và release hosted giúp tạo trust boundary ra sao?
9. Vì sao PR validation không cần release credential?
10. Release publisher nên có privilege Nexus nào và không nên có quyền nào?
11. Vì sao consumer group nên tách khỏi candidate repository?
12. Promotion cùng digest khác build lại sau QA như thế nào?
13. Approval phải liên kết với artifact identity nào?
14. Mutable tag/alias tạo rủi ro gì cho production deployment?
15. Negative test nào chứng minh branch không tin cậy không thể publish?
16. Khi publisher token bị lạm dụng, cần preserve evidence nào?
17. Vì sao xóa artifact khỏi Nexus không thu hồi bản đã được consumer tải?
18. Khi thêm project mới, cần review thuộc tính nào trước khi cấp release credential?

## 17. Tài liệu tham khảo

1. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group và endpoint consumer.
2. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — repository view và quyền quản trị.
3. [Sonatype — Roles](https://help.sonatype.com/en/roles.html) — role, privilege và phân quyền service account.
4. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) — token automation theo version/edition hỗ trợ.
5. [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html) — upload component và quyền liên quan.
6. [GitHub — About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) — required reviews, status checks và protection.
7. [GitHub — Managing rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) — branch/tag ruleset và bypass.
8. [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows) — pull request, push, fork và event context.
9. [GitHub Actions — Security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — bảo vệ secrets, permissions và untrusted code.
10. [SLSA — Provenance](https://slsa.dev/spec/) — xác minh source, builder và provenance artifact.

> **Tiêu chí hoàn thành:** release credential chỉ được cấp cho CI identity chạy từ source repository, protected branch/tag, trigger và workflow được allowlist; Nexus publisher chỉ ghi đúng hosted repository; candidate đã qua test/scan/approval được promote cùng digest; negative tests chứng minh PR/fork/branch/tag không tin cậy không thể publish release; mọi release có source, commit, publisher, digest và approval evidence.
