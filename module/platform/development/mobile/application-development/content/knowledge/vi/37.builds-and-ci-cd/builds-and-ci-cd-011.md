# Kiểm soát điều kiện phát hành và quyền thực thi pipeline

## Bối cảnh và mục tiêu học tập

Nhóm phát triển ứng dụng **Kho Di Động** trên **Android và iOS**. Ứng dụng dùng SDK native, camera để chụp chứng từ, vị trí khi người dùng xác nhận giao hàng, cơ sở dữ liệu ngoại tuyến, outbox đồng bộ và tác vụ nền. Android phân phối qua Google Play, iOS qua TestFlight/App Store; nhóm dùng một dịch vụ CI để kiểm thử và tạo bản phát hành.

Một tình huống: người đóng góp từ bên ngoài tạo pull request sửa màn đăng nhập, nhưng pull request cũng thay script build để đọc biến môi trường. Nếu job PR chạy trên runner có **khóa ký Android** và **App Store Connect API key**, script có thể đánh cắp bí mật trước khi tests thất bại. Một tình huống khác: code đã qua review nhưng job upload lấy nhầm **IPA từ commit cũ**, không có chứng cứ test tương ứng. Trường hợp thứ ba: nhân viên có quyền chạy workflow nhưng **không phải người được quyền phê duyệt phát hành** lại tự chọn môi trường Production.

Những lỗi này thường bị lẫn thành một câu “CI đã xanh”. Trên thực tế cần đồng thời bảo vệ:

1. **Điều kiện phát hành (release gates):** *Bản binary/commit/artifact cụ thể này đã đạt những tiêu chuẩn gì?*
2. **Quyền thực thi (execution authorization):** *Ai hoặc workflow identity nào được chạy mã, đọc secrets, ký binary, truy cập store và triển khai production?*
3. **Tính toàn vẹn chuỗi cung ứng (provenance):** *Artifact được phát hành có đúng là sản phẩm đã build/test/phê duyệt, và chứng cứ có đáng tin không?*
4. **Khả năng kiểm toán, giảm tác động:** *Khi phát hành lỗi hoặc có dấu hiệu bị lạm dụng quyền, có thể xác định, tạm dừng, thu hồi và khắc phục đến đâu?*

Bài thuộc chương **Build và CI/CD** của module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử, phát hành ứng dụng Android/iOS với SDK gốc, lifecycle, quyền truy cập, lưu trữ ngoại tuyến và background tasks, cùng lựa chọn đa nền tảng khi phù hợp. Không có ghi chú đặc biệt. Mọi project, host CI, thời gian, số lượng máy, user, version, bundle ID và khóa trong ví dụ đều **minh họa**, không đại diện một hệ thống sản xuất đã được kiểm.

Sau bài, học viên có thể:

- Phân biệt **build/test pass, release candidate eligible, approval granted, artifact published, rollout complete**.
- Thiết kế **hard gates** cho unit/integration/UI/device tests, bảo mật, quyền riêng tư, signing, database migration, backend compatibility và provenance.
- Lập **ma trận actor × operation × environment** với nguyên tắc quyền tối thiểu và tách nhiệm vụ.
- Phân biệt code chạy từ **untrusted PR** với code từ **protected ref**, và nhận diện lạm dụng `pull_request_target`, `workflow_run`, script/build plugin, cache và artifact substitution.
- Sử dụng **protected branches/tags/environments, required reviewers, short-lived identities, OIDC, job-scoped permissions** theo khả năng của CI provider.
- Bảo vệ **Android signing keys/Play publishing credentials** và **Apple signing certificates/provisioning/App Store Connect credentials**, kể cả extension targets.
- Gắn **source commit, scheme/build variant, dependencies/toolchain, test result, archive/IPA/AAB hash và người phê duyệt** thành một release record kiểm được.
- Đánh giá **staged rollout, feature flags, rollback/hotfix, key rotation, audit logs và incident response** mà không hứa mobile app trên thiết bị tự hạ phiên bản.
- Thực hành tính toán tỷ lệ đạt gate, quyền được cấp, thời gian critical path và quyết định phát hành từ dữ kiện cụ thể.

**Nguyên tắc trung tâm:** một pipeline “có thể chạy” không mặc nhiên “được phép phát hành”; một artifact “đã ký” không mặc nhiên “đã kiểm thử”; một approval “đã bấm” không có ý nghĩa nếu áp vào **artifact khác**.

## 1. Những trạng thái trong một vòng đời phát hành

### 1.1. Định nghĩa rõ để tránh xanh giả

| Trạng thái | Bằng chứng tối thiểu | Không đồng nghĩa |
|---|---|---|
| **SOURCE_ACCEPTED** | Commit được code review, checks và policies cho phép merge | Tests phát hành đã đầy đủ |
| **BUILT** | Compiler/build command thành công ở đúng toolchain/variant | Binary đã có quyền phân phối |
| **TESTED** | Required suites có kết quả, không bị skip ngoài policy | Artifact đã ký hoặc secrets an toàn |
| **CANDIDATE_VERIFIED** | Build/test/security/privacy/signing/provenance gates đạt | Đã được release owner phê duyệt |
| **APPROVED** | Người/nhóm có thẩm quyền phê duyệt **candidate hash và môi trường** | Store đã nhận hoặc user đã cài |
| **PUBLISHED** | Artifact được tải lên kênh phân phối và kênh xác nhận giai đoạn tương ứng | App review/processing/rollout đã hoàn tất |
| **ROLLED_OUT** | Theo dõi nhóm đã nhận bản mới và tiêu chí rollout | Mọi thiết bị đã cập nhật hoặc có thể downgrade |
| **HALTED/REVOKED** | Đã chặn cấp quyền/phát hành tiếp theo, thực hiện giảm tác động | Những binary đã cài tự biến mất |

Các trạng thái là **mô hình nghiệp vụ do đội phát triển định nghĩa**, không phải API mặc định của GitHub, Google hay Apple. Thiết kế một **state machine hoặc release policy** rõ sẽ tránh việc job `upload` exit 0 bị ghi nhầm thành “phát hành an toàn”.

### 1.2. Một release record nên trỏ tới thứ gì?

```text
ReleaseCandidate:
  candidateId: RC-2026-041          # opaque ID ví dụ
  sourceCommit: 8b5d...             # Git commit SHA thực tế khi triển khai
  channel: production
  androidVariant: release
  androidArtifactSha256: <sha256-of-aab>
  iosScheme: Warehouse-Release
  iosArchiveSha256: <archive-digest-or-manifest-of-digests>
  iosExportedIpaSha256: <sha256-of-final-ipa>
  dependencyLockDigest: <lockfiles-digest>
  toolchainManifestDigest: <runner/toolchain-digest>
  testReportIds: [unit, integration, device]
  signingIdentityMetadata: <approved nonsecret identifiers>
  policyVersion: release-policy-v4
  approval:
    actor: <authorized identity>
    scope: candidate + hashes + channel
    outcome: APPROVED
  publishedAt: <actual confirmation, not planned time>
```

Ví dụ có placeholders; **không lưu khóa, token, password hoặc raw user data** vào record. Checksum của thư mục `.xcarchive` phải dùng **quy ước tạo digest rõ ràng** (ví dụ manifest hash từng file với thứ tự ổn định hoặc archive được đóng gói có kiểm); không giả macOS tự có một “SHA-256 của folder” chuẩn.

### 1.3. Hai câu hỏi cần kiểm trước mọi side effect

Trước khi ký, upload, rollout hoặc đổi backend behavior:

- **Candidate check:** Artifact là bản nào? Source commit/variant, signing, tests, approvals có còn khớp? Binary đã bị thay sau khi phê duyệt chưa?
- **Actor check:** Pipeline/service principal này **được phép** thực hiện hành động đó **trên kênh này, ở thời điểm này, với credential scope này** không?

Một hệ thống cần **cả hai**. Kiểm tests nhưng không kiểm quyền có thể cho một PR độc hại ký bản riêng; kiểm quyền nhưng không kiểm artifact có thể cho release manager vô tình phát hành binary cũ.

### 1.4. Sơ đồ ranh giới phát hành

```mermaid
flowchart TD
    PR["Untrusted PR / contributor code"] --> VALID["Restricted validation CI: no production secrets"]
    VALID --> CHECK{"Required checks pass?"}
    CHECK -->|"No"| STOP["No merge; retain sanitized reports"]
    CHECK -->|"Yes"| REVIEW["Protected branch + review controls"]
    REVIEW --> BUILD["Build immutable release candidate"]
    BUILD --> GATES["Functional, security, privacy, provenance gates"]
    GATES --> OK{"Candidate eligible?"}
    OK -->|"No"| HOLD["Hold candidate; remediate and rebuild"]
    OK -->|"Yes"| APPROVE["Authorized production approval"]
    APPROVE --> AUTH{"Actor/environment authorization valid?"}
    AUTH -->|"No"| DENY["Deny signing/publishing"]
    AUTH -->|"Yes"| SIGN["Restricted signing job / store credentials"]
    SIGN --> HASH["Verify final artifact digest + identity"]
    HASH --> DIST["Approved store/channel publish"]
    DIST --> OBS["Cohort monitoring & pause/hotfix policy"]
```

**Không được dùng sơ đồ này như tuyên bố tính an toàn tự động**. Một workflow có thể được sửa để bỏ gate hoặc chạy mã bên ngoài; do đó người có quyền sửa **workflow files, branch protections, environment policies và runner setup** cũng là một phần threat model.

## 2. Threat model: ai có thể chạm tới pipeline?

### 2.1. Tài sản cần bảo vệ

| Asset | Nếu bị lộ/bị sửa | Bảo vệ chính |
|---|---|---|
| Android signing key/keystore | Ký bản giả, rủi ro chuỗi cập nhật | Offline/HSM/secure signer, least access, audit |
| Google Play publishing credential | Upload/đổi bản phát hành hoặc cấu hình app | Restricted service principal, scoped API, approval |
| Apple signing private key/.p12 | Ký app/extension trái phép | Secure keychain/secret store, restricted runner |
| Provisioning profiles/entitlements | Mismatch capabilities/identity | Review per target, controlled issuance |
| App Store Connect API credentials | Upload/quản lý builds theo vai trò | Scoped key/role, short-lived use when possible |
| OIDC trust policy | Đổi ai có thể giả danh pipeline lên cloud | Subject/audience/ref/env conditions |
| Repository workflows/build scripts | Chạy code trên privileged runner | Protected reviews, pin actions, no untrusted checkout |
| Artifact storage/digests | Substitution, upload nhầm bản | Immutable storage, hash verification, attestations |
| Test evidence/approvals | False green/approval laundering | Immutable record tied to candidate |
| Private SDK/package credentials | Supply-chain/secret leak | Read-only scoped token, safe dependency resolution |
| Test user data, crash screenshots | PII/data exposure | Synthetic fixtures, restricted artifacts/retention |

Phân biệt **khóa ký binary** với **store API credential**. Có quyền upload chưa chắc có quyền ký; có chứng chỉ ký chưa chắc được chấp nhận ở kênh Play/App Store. Hai quyền không nên gộp vào cùng một biến môi trường nếu hai công việc không cần đồng thời.

### 2.2. Các tác nhân và mức tin cậy

| Actor | Mục đích hợp lệ | Không được suy có quyền |
|---|---|---|
| Contributor/PR từ fork | Đề xuất code, chạy validation giới hạn | Đọc production secret, ký/upload |
| Developer nội bộ | Sửa code, test, build Debug | Tự phê duyệt production |
| Maintainer code reviewer | Review/merge code theo policy | Tự vượt mọi release gates |
| Release engineer | Chuẩn bị candidate, kiểm artifacts | Thay rules hoặc cấp quyền vô hạn |
| Production approver | Duyệt candidate/kênh cụ thể | Đọc raw signing key |
| CI service account | Thực thi các jobs được cho phép | Quyền admin repository/cloud mặc định |
| Runner administrator | Quản lý hạ tầng build | Đương nhiên được quyền công bố release |
| Store publisher identity | Upload/distribute qua API | Quyền sửa repo, truy vấn production DB |
| Incident responder | Pause/revoke/rotate theo SOP | Tự xóa audit trail |

Mức tin cậy không chỉ phụ thuộc nhân viên hay bên ngoài: **mã từ PR nội bộ vẫn có thể chứa build script bị lỗi**, và dependency/third-party actions có thể thực thi code. Một code reviewer có quyền merge không được mặc định là người sở hữu policy cho kênh Production.

### 2.3. Các điểm nhập mã không đáng tin

Trong CI/CD, “mã ứng dụng” không phải thứ duy nhất thực thi:

- `build.gradle.kts`, Gradle plugins, post-build scripts.
- Swift Package plugins, Xcode Run Script phases, CocoaPods hooks (nếu có).
- Shell/PowerShell scripts trong repository.
- Third-party CI actions, container images, package-manager install hooks.
- Test code chạy trên privileged job, kể cả khi chỉ gọi nó là “run tests”.
- Artifact/parsing scripts đọc dữ liệu từ PR, commit message, branch name.
- Workflow definitions có thể bị sửa để đổi permissions.

**Một job checkout mã PR rồi chạy build có nghĩa là cho mã PR cơ hội thực thi trên runner.** Nếu runner đang có private key hoặc network access tới production, “chỉ chạy test” vẫn là quyền lực lớn.

### 2.4. Đường tấn công: kiểm tra xong rồi tráo artifact

```mermaid
sequenceDiagram
    participant Dev as Contributor
    participant CI as Validation CI
    participant Store as Artifact storage
    participant Pub as Publish job
    participant Dest as App distribution
    Dev->>CI: Source commit C1
    CI->>CI: Build/test C1
    CI->>Store: Upload artifact A1 + digest H1
    Note over Store: A2 may be uploaded under same mutable name if storage is weak
    Pub->>Store: Download "latest-release.zip"
    Store-->>Pub: Artifact A2 (different digest H2)
    Pub->>Dest: Upload A2 without digest check
    Note over Pub,Dest: TESTED(C1,A1) ≠ PUBLISHED(A2)
```

Sửa đúng: lưu **immutable artifact identifier**, hash và provenance; publish job tải **đúng candidate ID**, kiểm hash trước và sau ký/export, đòi gate/approval gắn **chính final artifact**. Không gọi file tên `latest-release.ipa` là nguồn sự thật.

### 2.5. Giả định đe dọa phải viết ra

Một threat model tối thiểu ghi:

1. Ai có quyền sửa source, workflow, branch/tag protection, test policy, signing setup?
2. Những sự kiện nào có thể kích hoạt privileged jobs?
3. Code nào được thực thi **trước khi** secrets/keys được cấp?
4. Credential thuộc account/role nào, có expiry và network reach nào?
5. Artifact/test evidence có thể bị thay, ghi đè hoặc lợi dụng ID không?
6. Approval được gắn với **candidate digest/môi trường**, hay chỉ branch name?
7. Khi nghi bị lạm dụng, có thể **revoke, pause, rotate và tái dựng** bản chính xác không?

Không thể “bảo mật pipeline” chỉ bằng đặt tên job `secure-release` hoặc ẩn secrets trên UI.

## 3. Thiết kế điều kiện phát hành: gate nào là bắt buộc?

### 3.1. Hard gate, soft gate và manual approval

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Hard gate** | Sai là **không được phát hành** cho kênh tương ứng | Unauthorized data access, invalid signature, missing required tests, artifact mismatch |
| **Soft/observability gate** | Cho phép người sở hữu rủi ro xem xét theo policy có giới hạn | Thời gian build tăng nhưng chưa vượt SLO, warning không liên quan security |
| **Manual approval** | Quyết định của người được ủy quyền áp vào candidate cụ thể | Duyệt rollout Production sau evidence review |
| **Policy exception** | Ngoại lệ có phạm vi, expiry, approver và audit, nếu loại gate cho phép | Chấp nhận noncritical UI snapshot issue tạm thời |
| **Runtime rollout gate** | Quyết định **mở rộng/đóng băng cohort** dựa trên dữ liệu sau phát hành | Crash increase, outbox data loss, privacy leak |

Một **hard security/privacy/data-integrity gate** không nên bị đánh dấu “override because urgent” bằng một nút dùng chung không có truy vết. Nếu tổ chức có emergency break-glass, nó phải có quy trình riêng: người có thẩm quyền, thời gian hiệu lực, lý do, audit, hậu kiểm và **không dùng để hợp pháp hóa phát hành binary bị biết rõ là nguy hiểm**.

### 3.2. Gate theo thứ tự tăng chi phí

1. **Static source/metadata:** protected ref, reviews, changed-files policy, dependency/lockfile diff.
2. **Build integrity:** toolchain, dependency resolution, linter/compiler, đúng variant/scheme/Bundle ID.
3. **Unit/domain tests:** permission/session state, form validation, idempotency, migrations.
4. **Integration tests:** API/DB/outbox, auth, account-scoped storage, structured network failure.
5. **UI/device tests:** app lifecycle, rotation, offline, permissions, Android/iOS OS behavior.
6. **Security/privacy:** credential leak scan, threat-specific regression, third-party SDK telemetry, Data safety/App Privacy review.
7. **Release artifact/signing:** binary scan, target/entitlements, AAB/IPA/dSYM, hash/provenance.
8. **Manual authority:** release owner approval for **candidate + channel + policy version**.
9. **Publish/rollout:** store response, phased rollout, dashboards/stop conditions.

Tùy dự án, các gates có thể chạy song song; **điều kiện quyết định** là tất cả required evidence của đúng candidate hợp lệ, không phải một thứ tự máy móc. Những bước tốn nhiều tiền có thể chạy sau static validation để tiết kiệm runner.

### 3.3. Gate phải nêu oracle, không chỉ lệnh

Một gate ví dụ:

```text
Gate: REQUIRED_IOS_TESTS
Candidate: commit C143 + Warehouse-Release test profile
Required:
    320 unit tests, 40 UI tests
    zero failed, zero unauthorized skips
    result bundle belongs to same source revision/configuration
Pass condition:
    360/360 required cases passed,
    xcresult parsed successfully,
    destination/toolchain recorded
Failure:
    block candidate, do not call release signing job
Owner: iOS tech lead
```

Những số ở đây là **giả định học tập**. Nếu test command exit 0 nhưng suite bị filter chỉ còn 20 tests, **gate vẫn FAIL**. Nếu parser xcresult lỗi hoặc không xác minh được result bundle thuộc build nào, trạng thái **UNKNOWN → không được coi PASS** đối với hard gate.

### 3.4. Những bất biến mobile cần gate riêng

| Ranh giới | Invariant | Ví dụ test |
|---|---|---|
| **User session** | Logout A không hiển thị/đồng bộ dữ liệu A dưới B | Gated async callback, token rejection |
| **Offline storage** | Upgrade/schema migration không xóa PENDING | In-place upgrade fixture |
| **Server idempotency** | Mất ACK không tạo phiếu trùng | Retry same operation ID |
| **Permissions** | Denied/revoked không gây crash hoặc bypass | Android/iOS Settings change |
| **Background work** | Không báo SYNCED khi chưa có server ACK | WorkManager/BGTask retry |
| **Privacy** | Không gửi GPS/ảnh/token ngoài mục đích | Synthetic network payload audit |
| **Binary identity** | App và embedded extensions có signing/capability đúng | iOS archive/Android AAB inspection |
| **Distribution** | Đúng bundle/package, version code/build và channel | Pre-upload metadata check |

**Không đo chất lượng chỉ bằng tỷ lệ unit test pass** khi phần lớn rủi ro nằm ở **OS lifecycle, signing, data migration và SDK privacy**.

### 3.5. Gate phụ thuộc kênh, không giống nhau mọi môi trường

| Kênh | Gate thường dùng | Quyền ký/phát hành |
|---|---|---|
| PR validation | Static, compile, unit/tests; no production access | Minimal read/token |
| Internal dev build | Debug signing, mocked/test backend, basic checks | Dev-scoped credentials |
| Internal QA/Staging | Integration/UI/device, testing channel, privacy guard | Staging service identity |
| TestFlight/Internal Play track | Candidate gates + restricted signing/upload | Limited store role, approval theo policy |
| Production phased rollout | Full release gates + production approval + monitoring | Production publisher only |
| Emergency hotfix | Same essential data/security/identity controls, expedited approved path | Time-limited incident authority |

Một job được phép upload **internal test track** không mặc nhiên được quyền **production release**. Dù một API credential kỹ thuật có thể truy cập nhiều tracks, chính sách CI cần kiểm **channel scope** và store side permissions để không mở rộng ngoài ý muốn.

### 3.6. Khi nào bắt buộc tạo candidate mới?

Nếu sau approval, nhóm:

- Thay code/merge commit khác.
- Đổi dependency lock hoặc compiler flags.
- Chỉnh Info.plist/Android manifest/entitlements.
- Re-sign/export làm **hash của final binary thay đổi**.
- Thay build number/package ID.
- Đổi release notes không ảnh hưởng binary (vẫn có thể cần approval metadata riêng tùy policy).

Với mọi thay đổi **có ảnh hưởng binary/signing**, ít nhất cần xác minh lại **candidate identity, hash và các gates liên quan**; thường phải tạo/reapprove candidate mới. Việc cùng tên `release-v5.2` hoặc cùng marketing version không chứng minh nội dung giống nhau.

### 3.7. Gate “bằng chứng không đủ” phải xử lý thế nào?

Một số lỗi là **failure của hệ thống kiểm tra**:

- Kết quả XCTest không parse được.
- Appium/UI test server chết trước khi chạy tests.
- Dependency scanner mất kết nối.
- Signing metadata validator throw exception.
- Privacy traffic audit chưa có bản ghi.
- Release approver không được xác minh danh tính.

Không nên “fail open” thành success; đối với hard gate, đặt **BLOCKED/UNKNOWN** và thử lại đúng kiểm tra. Với operational soft gate, policy có thể quyết định manual review, nhưng phải ghi rõ **chưa có bằng chứng**, không ghi giả là PASS.

## 4. Ma trận quyền thực thi: actor, job, environment, operation

### 4.1. Phân rã quyền thay vì đặt một credential toàn năng

Một pipeline có nhiều quyền độc lập:

1. Checkout repository **read-only**.
2. Viết **test status/check result** theo cách host cho phép.
3. Upload CI artifacts vào storage theo run.
4. Đọc dependency private registry qua credential read-only.
5. Đọc **development signing assets**.
6. Đọc **production signing material** hoặc gọi remote signer.
7. Trao đổi **OIDC identity token** lấy credential ngắn hạn cho storage/cloud.
8. Upload Android AAB lên **internal/prod tracks** theo quyền publisher.
9. Upload iOS archive/IPA qua App Store Connect.
10. Đặt rollout % hoặc quản lý production feature flags.
11. Phê duyệt production release.
12. Thay đổi **branch/environment protection và CI policy**.

Mỗi quyền có thể thuộc **role, repository, environment, target app, track và thời hạn** khác nhau. **Một người được phép kích hoạt workflow** không đồng nghĩa có quyền thực hiện mọi hành động ở 12 mục.

### 4.2. Ví dụ ma trận quyền tối thiểu

Quy ước: **R** = đọc/kiểm thử, **W** = ghi theo scope, **APP** = phê duyệt, **—** = không có quyền.

| Actor / job | Source | Test artifacts | Dev signing | Prod signing | Store upload | Approve prod | Sửa protection |
|---|---|---|---|---|---|---|---|
| External PR validator | R (checked-out PR) | W (isolated run) | — | — | — | — | — |
| Internal branch CI | R | W (run scoped) | Optional R | — | — | — | — |
| Staging publisher | R approved ref | R/W staging | Optional R | — | W staging only | — | — |
| Production signing job | R **verified candidate** | R verified | — | Scoped signing action | — | — | — |
| Production upload job | R artifact digest | R signed artifact | — | — | W specific app/channel | — | — |
| Release approver | R evidence | R evidence | — | — | — | APP candidate/channel | — |
| CI administrator | Config admin per SOP | Audit | No implied key | No implied key | — | — | W tightly controlled |

Đây là **mô hình chính sách đề xuất**; các nhà cung cấp CI và store có thể không chia quyền nhỏ chính xác như bảng. Khi API role rộng hơn mong muốn, bổ sung **policy gate, protected environment, broker/service, audit** và ưu tiên cấp quyền ít nhất trong phạm vi có thể. Không tuyên bố CI YAML tự tạo được quyền chi tiết mà dịch vụ bên ngoài không hỗ trợ.

### 4.3. Phân biệt trigger và authorization

| Trigger | Có thể hợp lệ để làm | Không nên được phép mặc định |
|---|---|---|
| `pull_request` từ fork | Chạy lint/unit với sandbox | Lấy production secrets |
| `push` vào branch không bảo vệ | Build thử | Publish production |
| `push` vào protected main | Chạy required test/candidate build | Không approval mà upload prod |
| `workflow_dispatch` | Chọn một tác vụ có input đã validate | Bỏ branch/reviewer protection |
| `release`/tag event | Tạo candidate nếu tag đáng tin | Tag bất kỳ có quyền store admin |
| Scheduled job | Refresh report/audit | Tự ký và phát hành binary |
| Event từ workflow khác | Nhận evidence được kiểm nguồn | Trust artifacts/branch từ event bất kỳ |

**Được kích hoạt** chỉ là sự kiện. Trước khi cấp quyền cần kiểm **who invoked, ref/commit, environment, workflow identity, approval status** và bằng chứng candidate. Đặc biệt, input người dùng trong `workflow_dispatch` như `track=production` không phải bằng chứng người đó được quyền production.

### 4.4. Protected branches và tags

Cấu hình thường xem xét:

- Required pull request review và số reviewers theo mức rủi ro.
- Required status checks từ workflow đáng tin; tránh check tên trùng không phân biệt nguồn.
- Không cho force push/deletion, hoặc giới hạn quyền override.
- CODEOWNERS/approval cho các đường nhạy cảm: `.github/workflows`, Gradle scripts, signing config, Xcode project, export manifests.
- Kiểm signed commits/tags nếu tổ chức dùng và hạ tầng hỗ trợ.
- Release tags chỉ tạo từ **protected, reviewed commit**, với người có quyền rõ.
- Mọi policy changes có audit, không thể “tạm nới protection” bằng cùng một bot account rồi tự duyệt.

Branch protection chỉ phát huy hiệu quả nếu **administrator/bypass roles cũng được kiểm soát**, và các trạng thái required checks không thể giả mạo bằng jobs ngoài mong muốn.

### 4.5. Protected environments và manual reviewer

Một **Production environment** trong CI có thể được cấu hình yêu cầu reviewer, allowed branches/tags, wait time hay deployment protection rules tùy sản phẩm/gói tài khoản. Workflow chỉ đặt `environment: production` **không tự tạo reviewer/branch policy**; những controls phải được thiết lập và xác minh trên nền tảng CI thực tế.

Approval hợp lệ cần gắn:

- Candidate ID, source commit và **hash binary**.
- Destination app/package, store track, rollout stage.
- Bản policy/gate evidence đã kiểm.
- Danh tính người duyệt, thời điểm, quyết định và lý do nếu exception.
- TTL/one-time use nếu hệ thống có cơ chế, tránh tái sử dụng approval cho hash mới.

Nếu chỉ được duyệt “main hôm nay”, nhưng main nhận thêm commit trước upload, quyền phê duyệt **không còn đủ để kết luận binary mới được duyệt**.

### 4.6. Tách nhiệm vụ và break-glass

Người sửa workflow, người sở hữu signing key và người duyệt release **không nên là cùng một danh tính không bị giám sát** khi mức rủi ro cao. Với đội nhỏ có thể thiếu người, dùng **dual control**, review chéo, immutable audit logs và chính sách cấp quyền theo khoảng thời gian. Một quyền emergency (“break-glass”) cần:

1. Incident ID/phạm vi và lý do.
2. Danh tính được xác thực mạnh, giới hạn thời gian.
3. Hành động cụ thể (pause rollout/revoke key/hotfix), không cấp full admin vĩnh viễn.
4. Log bất biến và hậu kiểm.
5. Thu hồi quyền sau xử lý.

Không dùng break-glass làm tuyến phát hành thông thường nhằm tránh tests hoặc privacy review.

### 4.7. Policy phải được kiểm ở **điểm sử dụng quyền**

Ví dụ, job `publish-production` không chỉ tin một job trước đó ghi `eligible=true` lên file. Nó phải đọc **signed/verified evidence**, ràng buộc đúng candidate hash, xác minh allowed ref và environment approval, rồi mới **trao quyền upload**. Nếu token vừa được cấp nhưng người duyệt thu hồi approval hoặc candidate bị thay, cần có cơ chế **revalidation trước hành động có side effect**, theo khả năng của hệ thống.

## 5. CI event và trust boundary: chạy code từ pull request có nghĩa gì?

### 5.1. Validation workflow nên hoạt động với quyền hạn thấp

Khi chưa có code review, một pull request thường cần **build/test**, không cần:

- Production signing keystore/private key.
- App Store Connect API key hoặc Google Play publisher identity.
- Quyền sửa branch protections, workflow permissions, cloud IAM.
- Quyền truy cập production databases, storage hoặc telemetry thô.
- Ghi vào một artifact alias dùng để publish production như `latest.ipa`.

**Runner của PR phải được coi có thể bị mã PR kiểm soát** trong thời gian build/test. Không bảo vệ secrets chỉ bằng cách đặt chúng trong environment variables “ẩn log”; mã build/test vẫn có thể đọc biến đó và gửi ra ngoài.

### 5.2. GitHub Actions ví dụ: validation tách riêng

Đây là **YAML minh họa**, không phải workflow đã được triển khai hay đã xác minh runner availability. Phiên bản action/runner, test tasks, paths và runtime cần được pin/kiểm theo dự án thật.

```yaml
name: Mobile PR validation (illustrative)

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  android-validation:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - name: Checkout source under review
        uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Android unit tests
        run: |
          set -euo pipefail
          ./gradlew --no-daemon :app:testDebugUnitTest
          # Add lint / variant-specific checks in real project.

  ios-validation:
    runs-on: macos-15
    timeout-minutes: 60
    steps:
      - name: Checkout source under review
        uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Verify toolchain and shared schemes
        run: |
          xcodebuild -version
          xcodebuild -list -workspace Warehouse.xcworkspace
      - name: iOS unit / UI tests
        env:
          SIMULATOR_ID: PLACEHOLDER_CONFIGURED_SIMULATOR_ID
        run: |
          set -euo pipefail
          xcodebuild \
            -workspace Warehouse.xcworkspace \
            -scheme Warehouse-Dev \
            -destination "platform=iOS Simulator,id=$SIMULATOR_ID" \
            -resultBundlePath "TestResults/PR-$GITHUB_RUN_ID.xcresult" \
            test
```

**Các hạn chế cần nói rõ:** `ubuntu-latest`, `macos-15`, `actions/checkout@v4` là giá trị minh họa, có thể không phù hợp lúc thực thi; trong pipeline có threat model nghiêm ngặt, pin third-party actions **đúng commit SHA đã review** và dùng runner image/Xcode version được quản lý. `PLACEHOLDER_CONFIGURED_SIMULATOR_ID` cần được thay bằng **destination có thực** sau preflight. Thư mục `TestResults` phải được tạo phù hợp trước khi sử dụng. Một repo có native code/NDK và dependencies đặc biệt có thể cần thêm Android SDK provisioning/Gradle configuration. Đoạn trên **không cấp production secrets** và không upload store.

### 5.3. Workflow permission không thay quyền OS/runner

`permissions: contents: read` giới hạn một phần quyền **GITHUB_TOKEN** được cấp cho job theo host, **không** giới hạn:

- Một secret đã được gắn sẵn vào machine hoặc runner.
- SSH agent/credential helper, global Git credentials, cloud metadata access.
- Network reachability tới private networks/proxy.
- Local keychain/provisioning profiles trên một macOS self-hosted runner.
- SDK có khả năng upload dữ liệu từ runtime.

Vì vậy bảo mật PR cần **isolation ở runner + network + secrets + filesystem**, không chỉ một dòng permission. **Self-hosted runner dùng lại giữa PR không tin cậy và release job có thể bị persistence/credential residue**, cần thiết kế hạ tầng riêng hoặc ephemeral runners kiểm soát vòng đời.

### 5.4. pull_request_target: tại sao nguy hiểm khi checkout code PR?

Trong GitHub Actions, trigger `pull_request_target` dùng context của base repository và có semantics permissions/secrets khác `pull_request`; nó phù hợp cho một số công việc metadata/comment/label theo chính sách. **Đặc biệt nguy hiểm** nếu workflow có quyền cao lại:

1. Checkout **head commit của PR không tin cậy**.
2. Chạy script/test/build từ head commit đó.
3. Cho job truy cập token có quyền ghi hoặc secrets.

Một anti-pattern:

```yaml
# KHÔNG DÙNG: đây là ví dụ nguy hiểm, không phải khuyến nghị.
on: pull_request_target
jobs:
  unsafe:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: ./gradlew test
        env:
          PROD_UPLOAD_TOKEN: ${{ secrets.PROD_UPLOAD_TOKEN }}
```

**Kết quả:** mã PR có cơ hội chạy với credential mà job lẽ ra chỉ dùng cho công việc tin cậy. Nếu dùng `pull_request_target` để gắn nhãn hoặc đăng comment, không thực thi mã/artifact chưa được tin; giới hạn GITHUB_TOKEN scope và validate data đến từ event.

### 5.5. workflow_run và nguy cơ “artifact laundering”

Một workflow có quyền cao kích hoạt sau khi validation kết thúc dễ bị sai nếu:

- Tải artifact ZIP từ workflow PR.
- Giải nén với paths untrusted hoặc dùng file chứa shell commands.
- Thực thi script trong artifact đó.
- Tin text `status=passed` do chính PR viết.
- Không kiểm event, source repo, workflow identity, commit SHA và signed attestations.

Nếu cần chuyển **data từ untrusted run sang privileged run**, chỉ nhận **dữ liệu được xác thực/validate**, không chạy code tùy ý. Cần kiểm nguồn run/workflow/ref, artifact digest và schema; một dấu “validation completed” không làm artifact của PR trở thành code đáng tin.

### 5.6. Chèn lệnh qua input/branch name/commit message

Tránh nhúng trực tiếp untrusted event field vào shell:

```yaml
# KHÔNG DÙNG: attacker có thể kiểm soát title của PR.
- run: echo "${{ github.event.pull_request.title }}"
```

Thay bằng chuyển dữ liệu vào **environment value** và quote đúng khi dùng:

```yaml
- name: Print sanitized PR title for diagnostics
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

Ví dụ này tránh **interpolation trực tiếp vào cấu trúc source shell** trước khi shell chạy, nhưng **không có nghĩa được phép dùng PR_TITLE làm command/path/SQL** hoặc ghi raw PII vào log. Với metadata có khả năng chứa control characters, giới hạn độ dài và sanitize theo mục đích/retention policy.

### 5.7. Third-party actions và dependency code là thành phần thực thi

Trước khi dùng một action/package manager plugin:

- Pin action vào **full commit SHA** khi policy yêu cầu; tags có thể đổi nội dung.
- Review publisher/source và quyền cần thiết.
- Tránh workflow có secret cùng lúc thực thi action không tin cậy.
- Cập nhật theo quy trình review, không “latest” tự động trên release job.
- Kiểm release notes về quyền, network endpoints, dependency changes.
- Với Android Gradle/Kotlin scripts hoặc iOS SwiftPM plugins, áp cùng threat model **code execution**.
- Dùng dependency lock/verification/secure registry theo khả năng công cụ.

Pin SHA giảm rủi ro thay đổi ngoài ý muốn, **không chứng minh code tại SHA đó an toàn**; vẫn cần review, monitoring và giới hạn quyền.

## 6. Quyền GITHUB_TOKEN, OIDC và secrets: dùng tối thiểu, cấp muộn

### 6.1. Chỉ cấp quyền khi job thực sự cần

Mẫu chính sách:

```yaml
# Workflow-wide default:
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - run: echo "Validate without privileged secrets"

  release-publish:
    needs: verify
    # Production environment phải được bảo vệ trên CI host.
    environment: production
    permissions:
      contents: read
      id-token: write   # Only if cloud OIDC exchange is truly required.
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "Placeholder: verify immutable candidate and authorization"
          exit 1
```

**`exit 1` là chủ ý**: ví dụ không chứa lệnh ký/upload thật và sẽ **không publish** nếu ai đó copy nguyên. Job có `id-token: write` cần thêm **OIDC federation được cấu hình ngoài workflow**, với trust policy đúng identity và scope. Một environment có tên `production` không tự tạo reviewers/branch restrictions; cần cấu hình trên host. Jobs dùng `needs: verify` chỉ là điều kiện phụ thuộc workflow, **không thay đầy đủ binary provenance/approval gate**.

### 6.2. OIDC hoạt động như thế nào?

Thay vì giữ một long-lived cloud access key trong CI, một job được ủy quyền có thể:

1. Xin **OIDC identity token** qua cơ chế CI.
2. Gửi token cho cloud/credential broker đã thiết lập trust relationship.
3. Broker kiểm **issuer, audience, subject, repo/ref/environment/workflow identity và thời hạn**.
4. Nếu điều kiện đạt, broker cấp **credential ngắn hạn** với quyền đủ cho task.
5. Job dùng credential để upload artifact hoặc truy cập secret/signing service.

```mermaid
sequenceDiagram
    participant CI as Authorized publish job
    participant IdP as CI OIDC issuer
    participant Broker as Cloud IAM / credential broker
    participant Storage as Artifact store
    CI->>IdP: Request job identity token (audience)
    IdP-->>CI: Signed OIDC token
    CI->>Broker: Present token
    Broker->>Broker: Validate issuer, aud, sub, repo/ref/env/workflow
    alt Trusted job identity
        Broker-->>CI: Short-lived, scoped credential
        CI->>Storage: Read exact artifact hash / upload approved output
        Storage-->>CI: Restricted action result
    else Untrusted PR or wrong environment
        Broker-->>CI: Denied
    end
```

**OIDC không tự động cấp quyền tới Apple/Google APIs**, và không thay thế toàn bộ signing keys trong mọi workflow. Nó chủ yếu giúp broker/cloud IAM xác thực **danh tính job** và giảm nhu cầu credentials tồn tại lâu dài. Một OIDC trust policy quá rộng (ví dụ chấp nhận bất cứ branch hoặc workflow nào trong repo) vẫn có thể dẫn đến leo quyền.

### 6.3. Các claim cần ràng buộc theo khả năng IdP/broker

| Claim/điều kiện | Mục đích | Rủi ro nếu bỏ |
|---|---|---|
| **issuer** | Token từ CI issuer hợp lệ | Chấp nhận nguồn giả |
| **audience** | Token dành cho broker/service đúng | Dùng token sai nơi |
| **subject** | Job identity theo repo/ref/env | PR/branch khác cũng trao đổi được |
| **repository owner/name/id** | Ngăn repo giả tương tự | Repo không liên quan lấy credential |
| **ref/tag/environment** | Chỉ protected release context | Mọi push hoặc dispatch có quyền |
| **workflow identity/definition** | Bắt đúng workflow được duyệt | Workflow mới có thể mượn quyền |
| **expiration/nonce nếu dùng** | Giới hạn replay/lifetime | Token dùng quá hạn |

Danh sách claims và tính khả dụng phụ thuộc **CI issuer, OIDC provider và cloud IAM**. Không copy trust policy từ nhà cung cấp khác rồi giả claim có cùng semantics. Nên test **negative cases** (PR, branch chưa bảo vệ, workflow bị đổi, audience sai) để chứng minh yêu cầu được enforce.

### 6.4. Secrets: cấp muộn và hủy sớm

- Production secrets chỉ ở **protected release environment/job**.
- Dùng short-lived credential và **scoped API role** khi platform hỗ trợ.
- Nếu phải import key vào keychain/file tạm, tạo **ephemeral runner** và xóa theo chính sách; không cache, log, upload hoặc để lại trên shared machine.
- Không truyền signing keys từ release job sang test job qua artifacts.
- Không lộ secrets qua `set -x`, environment dumps, verbose compiler command lines, crash reports hoặc test attachments.
- Quản lý rotation/revocation khi nhân sự thay đổi, bị nghi lộ hoặc credential expiry.
- Với host secrets truyền như file, đường dẫn file và permission cũng là phần phải bảo vệ.

**Masking của CI log không phải ranh giới bảo mật**: nhiều dạng encoding/base64/chia nhỏ có thể làm secret không bị mask; attacker có thể gửi qua mạng hoặc artifacts. Ngăn mã không tin cậy **tiếp xúc** với credential ngay từ đầu.

### 6.5. Tách quyền ký và quyền upload

Một kiến trúc kiểm soát cao có thể có:

```text
verify-candidate:
    No signing keys.
    Validates source, tests and artifact digest.

sign-candidate:
    Restricted signer / ephemeral key access.
    Signs only approved digest and approved Bundle ID/package.
    Emits signed binary + signing metadata.

publish-candidate:
    No signing private key.
    Has store upload credential only for intended app/channel.
    Verifies signed binary digest and release approval.
```

Không phải mọi signing tool hoặc store hỗ trợ API ký theo digest một cách riêng biệt. Khi signing bắt buộc thực thi trong build process, tách **trusted build environment** và chỉ cho nó nhận **reviewed source/candidate**, có audit và giới hạn quyền. **Tách nhiệm vụ về nguyên tắc** quan trọng hơn việc ép mọi project có ba jobs tên giống nhau.

### 6.6. Duyệt quyền pipeline định kỳ

Một đợt audit nên rà:

- Ai có thể sửa `.github/workflows`/CI definitions?
- Những workflow events nào có thể cấp `id-token: write`?
- Environment reviewers và protected refs thực sự được cấu hình?
- Keys/service accounts tồn tại, ai sở hữu, last used khi nào, scope ra sao?
- Shared/self-hosted runner nào còn leftover credentials?
- App/track/channel permissions có rộng quá nhu cầu?
- Artifact registry có immutable versions và retention?
- CI jobs có thể gọi production networks mà không cần?
- Event logs có đủ để trả lời **ai, khi nào, bằng credential nào đã phát hành hash nào**?

## 7. Android: ký, tạo AAB và kiểm quyền phân phối

### 7.1. Những sản phẩm Android cần phân biệt

| Artifact/khái niệm | Vai trò | Không được coi là |
|---|---|---|
| `.aab` (Android App Bundle) | Đầu vào phân phối, ví dụ Google Play tạo APK tối ưu | APK người dùng cài trực tiếp trong mọi trường hợp |
| `.apk` | Gói cài Android với code/resources/signature tương ứng | Luôn giống các split APK tạo từ AAB |
| Upload key | Khóa/chứng chỉ dùng xác thực bundle tải lên Play App Signing | Luôn trùng app signing key dùng ký APK đến thiết bị |
| App signing key | Khóa ký APK phân phối tới thiết bị trong Play App Signing | Credential API để thay store listing/track |
| Play publishing API identity | Principal có quyền gọi API quản lý app/release theo scope | Khóa ký binary |
| Version code | ID tăng theo yêu cầu phát hành/Store | Hash của binary |
| Product flavor/build type | Chọn environment, code/config, signing | Bằng chứng production QA tự động |

Khi dùng **Google Play App Signing**, Play quản lý **app signing key** theo cơ chế dịch vụ, còn developer thường ký bundle upload bằng **upload key**; quy trình/các lựa chọn key generation/export/rotation phụ thuộc trạng thái app và chính sách hiện hành. Với phân phối ngoài Play, ký APK có contract khác. **Không ghi chung “Android keystore” mà bỏ qua key thực dùng ở bước nào.**

### 7.2. Tại sao bản Debug không được upload Production?

Một bản Debug có thể:

- Dùng signing key và application ID khác bản Release.
- Cho phép debug/logging có thể chứa thông tin nhạy cảm.
- Trỏ vào staging API; khai manifest/permissions khác.
- Được build từ commit chưa review hoặc dependency chưa khóa.
- Thiếu minification/optimization hoặc build settings đã duyệt.

Một bản `bundleRelease` compiler thành công cũng **chưa đủ**: phải kiểm **đúng variant, application ID, versionCode/versionName, bundle signing, test evidence và policy channel** trước upload.

### 7.3. Các bước release Android mẫu

Các lệnh minh họa trong **workspace Android giả định**; không được chạy trong bài:

```bash
set -euo pipefail

# 1. Required tests/lint là điều kiện của candidate.
./gradlew --no-daemon :app:testReleaseUnitTest
./gradlew --no-daemon :app:lintRelease

# 2. Build variant cần phân phối.
./gradlew --no-daemon :app:bundleRelease

# 3. Tính checksum ở môi trường artifacts tin cậy.
shasum -a 256 "app/build/outputs/bundle/release/app-release.aab"
```

**Tên Gradle tasks và đường dẫn artifact phụ thuộc Android Gradle Plugin, product flavors và cấu trúc project.** Ví dụ `testReleaseUnitTest` có thể không tồn tại đúng tên khi app dùng flavors; cần liệt kê tasks của chính dự án. Lệnh tạo AAB **có thể yêu cầu signing inputs** theo cấu hình; PR validation không nên được cấp upload/release key chỉ để chạy lệnh này. Nếu cần unsigned/test builds cho validation, tạo job/variant phù hợp và **không đưa artifact đó vào cửa upload**.

### 7.4. Một signing policy Android an toàn

```text
Development CI:
    build/test debug variant
    test signing only
    no Google Play publishing credential

Release candidate:
    source from protected ref
    frozen versionCode, dependencies, toolchain
    build on restricted runner or signing broker
    obtain upload key only at approved signing step
    immutable AAB digest + release provenance

Publishing:
    verify candidate digest, signing identity & approvals
    publisher allowed only intended Android application/track
    upload/promote according to rollout policy
    record Play API response and staged rollout status
```

Một số hệ thống ký dùng remote signer/HSM, số khác import upload key tạm vào runner. **Lựa chọn khác nhau** nhưng nguyên tắc giống: tối thiểu người/mã có thể đọc private key, không dùng key trong PR jobs và có audit.

### 7.5. Store track phải là điều kiện được xác minh

Giả sử có các tracks như internal, closed/open testing và production với semantics do Play quản lý. Một API publisher account có thể có khả năng thao tác nhiều loại release tùy quyền. Pipeline nên:

1. Nhận **channel/track từ release policy**, không tin input tùy ý.
2. Kiểm **application package** và publisher scope trước API call.
3. Đòi approval tương ứng với channel.
4. Chỉ dùng **AAB từ candidate hash đã kiểm**.
5. Sau publish, ghi track, versionCode, rollout state, Store response.
6. Tránh tự động promote sang Production chỉ vì internal upload pass.

**Có quyền gọi Play Developer API không thay các quy tắc review/validation thực tế của Play**, và không chứng minh bản phát hành có dữ liệu riêng tư đúng chính sách.

### 7.6. Rotation, key loss và app upgrade continuity

Khóa liên quan ký ứng dụng có thể gắn với khả năng nâng cấp bản đang cài; đổi application ID hoặc signing identity không đúng quy trình có thể làm hệ điều hành từ chối update hoặc tạo một app mới. Khi có nguy cơ lộ:

- Xác định **upload key** hay **app signing key** bị ảnh hưởng.
- Kiểm cơ chế Play hỗ trợ **reset upload key/app signing key upgrade** theo trường hợp thực.
- Không âm thầm sinh key mới rồi ký app cũ với assumption mọi user cập nhật được.
- Điều tra bản signed/uploaded ngoài ý muốn, xoay publisher credentials riêng.
- Kiểm dữ liệu cục bộ, Android Keystore, App Links và upgrade identity sau kế hoạch rotation.
- Lưu ownership và recovery plan trong security runbook.

**Không hướng dẫn người học xuất hoặc chia sẻ khóa sản xuất** để debug. Khóa giả/keystore thử nghiệm mới được dùng cho lab.

### 7.7. Quyền của Play publisher nên hẹp đến mức nào?

Nếu nền tảng/role hỗ trợ **app-level release permissions**, cấp cho **đúng ứng dụng**; đừng dùng project-wide owner/admin chỉ vì một job cần upload. Nếu API không phân quyền đủ nhỏ giữa các tracks, bổ sung **policy broker/gate ở workflow, protected environments, audit**. Cần xem service account có thể:

- Upload artifact hoặc sửa track.
- Promote rollout.
- Sửa app metadata/permissions.
- Quản trị users/credentials.

Không coi việc token được đặt trong biến `PLAY_JSON_KEY` là biện pháp an toàn; private JSON key vẫn là long-lived credential nhạy cảm nếu có. Khi hạ tầng hỗ trợ federation/broker hoặc secrets manager, ưu tiên cấp **short-lived scoped access** và kiểm trust identity.

### 7.8. Kiểm manifest và Data safety trong release gate

Vì ứng dụng có camera/location/notification/background sync, Android gate nên kiểm:

- **Merged manifest của Release variant**, không chỉ file source.
- `android:exported` của Activities/Services/Providers, receiver permissions.
- Runtime permission changes do nâng target SDK.
- Foreground service types/permissions nếu có.
- Third-party SDK added permissions/components.
- Network payload thực trong synthetic integration tests.
- Google Play Data safety, các declaration/disclosures theo policies hiện hành.
- Không ghi raw GPS/ảnh/token trong build logs/crash telemetry.

Một bản AAB có chữ ký đúng nhưng **thu thập dữ liệu ngoài mục đích được duyệt** phải là release blocker theo chính sách bảo mật của ứng dụng giả định.

## 8. iOS: quyền ký archive, xuất IPA và phân phối qua App Store Connect

### 8.1. Xcode scheme/config/destination là một phần hợp đồng

Ứng dụng Kho Di Động trên iOS có:

```text
Workspace: Warehouse.xcworkspace
Shared scheme: Warehouse-Release
Archive configuration: Release
App target: com.example.warehouse
Share Extension: com.example.warehouse.Share
Apple Team: TEAMID1234 (example)
Distribution: TestFlight/App Store Connect per policy
```

**Tên scheme Release không chứng minh Archive action dùng đúng config**. Trong release gate cần xác minh effective settings, Xcode/SDK version, target list, app/extension bundle IDs, entitlements và code signing identity. Cả app container và embedded extension là các sản phẩm có yêu cầu riêng.

### 8.2. Certificate, private key, provisioning và App Store Connect key

| Thành phần | Dùng để | Ai/job cần? |
|---|---|---|
| **Apple Team** | Scope tài khoản/capabilities | Build signing/publisher theo policy |
| **Signing certificate** | Public identity đi với private key | Signing job |
| **Private signing key / .p12** | Tạo chữ ký code | **Restricted signing job** |
| **Provisioning profile** | App ID, team, capability/distribution linkage | Signing/export theo method |
| **Entitlements** | App Groups, Associated Domains, push, v.v. | Target configuration và validation |
| **App Store Connect API key** | Upload/quản lý builds theo API role | **Restricted publisher job** |
| **Distribution/export method** | Quy định archive được xuất cho kênh nào | Release owner/signing job |

**API key quản lý App Store Connect không là private code-signing key.** Một token upload không cho phép giả định code-sign entitlement đúng; một certificate hợp lệ không tự cấp quyền đăng bản phát hành lên App Store Connect.

### 8.3. Pipeline archive/export minh họa

Các lệnh chỉ là **ví dụ terminal macOS**, không thực thi trong nội dung bài:

```bash
set -euo pipefail

mkdir -p "Artifacts"
xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Release \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "Artifacts/Warehouse.xcarchive" \
  archive

# File ExportOptions.production.plist phải được xác minh
# với phương thức export được Xcode đang sử dụng hỗ trợ.
xcodebuild -exportArchive \
  -archivePath "Artifacts/Warehouse.xcarchive" \
  -exportPath "Artifacts/Export" \
  -exportOptionsPlist "Config/ExportOptions.production.plist"

shasum -a 256 "Artifacts/Export/Warehouse.ipa"
```

Trên CI thật, cần tạo/thẩm định `Config/ExportOptions.production.plist` theo **Xcode version và kênh**, không copy method cũ mà không kiểm `xcodebuild -help`. Sự tồn tại của `Warehouse.ipa` không đủ; phải kiểm **signing, embedded extension, dSYM UUID, entitlement, Team, build/version và hash**. Tên file IPA trong ví dụ cũng phụ thuộc output thực.

### 8.4. Gate ký app và Share Extension

| Điều kiểm | App | Share Extension |
|---|---|---|
| Bundle ID đúng production | Required | Required, identifier riêng |
| Apple Team được phê duyệt | Required | Required |
| Entitlements đúng quyền dùng | Required | Required theo feature |
| App Groups khớp vùng shared staging | Nếu dùng | Nếu dùng |
| Associated Domains đúng links domain | Nếu app dùng | Không copy vô cớ |
| Provisioning/certificate đủ điều kiện | Required cho distribution path | Required theo embedded product |
| Version metadata phù hợp | Required | Phù hợp container/app rules |
| Release test/upgrade evidence | Required | Test inbound share nếu feature có |

Một extension thiếu provisioning/capability không được “sửa” bằng cách tắt extension target khỏi archive mà không có quyết định product/release. Nếu bỏ tính năng, phải đánh giá **user workflows, backward compatibility, App Group files và privacy**.

### 8.5. Xcode automatic signing không thay phân quyền

Automatic signing có thể thuận tiện khi tài khoản và quyền phù hợp, nhưng CI release vẫn cần:

- Chỉ tin **source và scheme/config đã duyệt**.
- Giới hạn account/Team và quyền portal.
- Review capability changes và provisioning effects.
- Không mở `-allowProvisioningUpdates` bừa cho PR jobs.
- Giữ access tới signing credentials ở runner được bảo vệ.
- Xác minh archive/export cuối thay vì tin “Xcode tự quản lý”.

Manual signing cũng không tự an toàn hơn nếu `.p12` bị commit vào repo hoặc không có key rotation. **Threat model, permissions và audit** quan trọng hơn label Automatic/Manual.

### 8.6. Phân biệt upload, processing, TestFlight và release

Một IPA/archive được upload lên App Store Connect có thể trải qua **validation, processing, beta distribution/TestFlight, metadata/review và các trạng thái release khác** tùy workflow. Nhóm nên:

1. Ghi artifact hash và build number đã upload.
2. Ghi App Store Connect response/job ID theo API có hỗ trợ.
3. Xác nhận build đã processing xong khi cần.
4. Không tự đánh dấu “App Store released” chỉ vì upload thành công.
5. Không tự chuyển từ internal TestFlight sang production mà không có authorization/approval tương ứng.
6. Cân nhắc phased release và metrics sau publish.

Tài khoản/role API, Xcode upload tooling và App Store policies có thể thay đổi; kiểm theo phiên bản/dịch vụ thực khi triển khai. Không suy một API key với quyền upload tự động có quyền phân phối cho mọi app/organization.

### 8.7. dSYM và source mapping

Đối với crashes production, cần lưu **dSYM khớp chính xác UUID với binary** của app/extension và mapping tới source commit/Xcode build. Một archive khác cùng marketing version nhưng được build lại có thể có binary/dSYM khác.

```bash
# Ví dụ macOS trong môi trường đã có archive hợp lệ:
xcrun dwarfdump --uuid \
  "Artifacts/Warehouse.xcarchive/dSYMs/Warehouse.app.dSYM"
```

Không ghi API token/private key vào `.xcresult`, dSYM artifact metadata hoặc verbose logs. Nếu crash screenshots/logs chứa PII, đặt access/retention riêng. Giữ dSYM theo policy, nhưng không tự công khai artifacts nội bộ.

### 8.8. Key compromise có thể cần nhiều hành động

Nếu nghi bị lộ:

- **Private signing key:** xác minh affected Team/certificate, ký và khả năng nâng cấp/app distribution, triển khai revoke/replace theo Apple policy.
- **App Store Connect API key:** revoke/rotate API key, review uploads/actions, hạn chế role, không giả cần đổi binary signing key vì hai keys khác nhau.
- **CI runner bị xâm nhập:** cô lập runner, bảo vệ evidence, rotate mọi credential có thể đã truy cập, kiểm artifacts/signatures.
- **App Group/entitlement thay sai:** có thể làm hỏng data sharing hoặc upgrade; cần candidate mới và device tests, không chỉ thay API key.

Không tuyên bố thu hồi một khóa **làm biến mất app đã cài**. Cần audit phân phối, bảo vệ user data và kế hoạch hotfix.

## 9. Nguyên tắc chọn runner có quyền ký

### 9.1. Ephemeral/isolated signing runner là một lớp phòng thủ

Tách **validation worker pool** khỏi **restricted signing pool**:

- Không cho PR fork chạy trên signing runner có keychain.
- Signing runner checkout **protected, approved commit** hoặc tiêu thụ candidate artifacts có attestations đáng tin.
- Chỉ gắn credential **sau khi policy gate và environment approval**.
- Không dùng chung Gradle cache/DerivedData chứa secrets giữa trust domains.
- Network egress của privileged runner được giới hạn nếu khả thi.
- Runners và base images được quản lý, cập nhật, quét lỗ hổng, ghi audit.
- Sau job, xóa/thu hồi keychain temporary materials theo SOP; ưu tiên ephemeral VM/runner.

**Ephemeral runner giảm persistence** nhưng không bảo vệ khỏi code độc hại chạy *trong cùng privileged job* khi secrets có mặt. Do đó gate nguồn code/dependencies phải đứng **trước việc cấp quyền** và không chạy untrusted build steps sau khi mở secrets nếu không cần.

### 9.2. macOS và Linux không thể thay nhau vô điều kiện

Android Gradle build có thể chạy trên Linux/macOS/Windows tùy công cụ, còn native iOS Xcode archive/signing/test thường cần **macOS/Xcode**. Điều đó không cho phép gom Android PR tests và iOS production signing vào **một macOS runner có persistent keychain** cho “tiết kiệm máy”.

Khi đội dùng Flutter/React Native/Kotlin Multiplatform hay giải pháp đa nền tảng, **native signing/OS capabilities và store publishing policy vẫn khác nhau**: framework chia sẻ code không biến Android keystore thành iOS certificate hoặc giải quyết iOS extension profiles.

### 9.3. Cache poisoning và artifact poisoning

Rủi ro khi một PR không tin cậy ghi cache mà release job phục hồi:

- Dependency/build output bị thay.
- Executable/script cache bị cài mã độc.
- Metadata gắn `tests-passed` giả.
- Build tool nhận input không có integrity verification.

Policy nên cô lập **cache namespace theo trust domain/ref/toolchain**, tránh cache PR ghi được những key release sử dụng; verify checksums/dependencies, hạn chế executables lấy từ cache. CI vẫn phải build/test theo **source-of-truth immutable**. Không coi một cache restore thành công là nguồn gốc artifact đáng tin.

### 9.4. Nơi lưu logs và screenshots cũng là quyền nhạy cảm

UI tests có thể chụp ảnh màn chứng từ, crash logs có thể chứa request payload, XCTest result bundles có thể gồm private paths. Cần:

- Synthetic test accounts/data.
- Redaction PII/tokens trước upload logs/artifacts.
- Restricted artifact viewers và thời hạn giữ.
- Không upload signing profiles/private keychain vào debug bundle.
- Cho security/incident owner quyền đọc trong phạm vi cần.
- Tránh gửi artifacts nội bộ tới plugin/đối tác chỉ để “tiện xem”.

## 10. Bằng chứng nguồn gốc artifact và tính toàn vẹn của candidate

### 10.1. Khái niệm build provenance

**Provenance** cho biết:

- **Nguồn:** Git commit, repository, branch/tag/ref tin cậy.
- **Công thức:** workflow definition, build command, scheme/variant, compiler flags và dependency lock.
- **Môi trường:** runner image, Xcode/AGP/JDK/Gradle version, OS/SDK, build system identity.
- **Đầu vào:** source, dependencies, generated files và artifacts trung gian có kiểm.
- **Đầu ra:** AAB/APK/xcarchive/IPA, dSYM, test results, hashes.
- **Chủ thể:** workflow/job identity, quyền và approval scope.

Một Git SHA trong file text do job tự ghi **không phải signed provenance** nếu untrusted actor có thể sửa file. Các định dạng/attestations và hệ thống như **SLSA provenance/in-toto/DSSE** có thể hỗ trợ chuỗi bằng chứng có chữ ký, nhưng cần xác minh **builder identity, trust root, subject digest và policy**; chỉ thêm một file JSON tên `attestation.json` không tạo bảo đảm.

### 10.2. Artifact manifest minh họa

```json
{
  "schemaVersion": 1,
  "candidateId": "RC-041",
  "source": {
    "repository": "example/warehouse-mobile",
    "commit": "COMMIT_SHA_PLACEHOLDER",
    "ref": "refs/tags/v5.2.0"
  },
  "build": {
    "workflow": "mobile-production",
    "runId": "RUN_ID",
    "androidVariant": "release",
    "iosScheme": "Warehouse-Release",
    "toolchainManifestDigest": "SHA256_TOOLCHAIN"
  },
  "outputs": {
    "androidAabSha256": "SHA256_AAB",
    "iosArchiveManifestDigest": "SHA256_ARCHIVE_MANIFEST",
    "iosIpaSha256": "SHA256_IPA",
    "iosDsymUuidSet": ["BINARY_UUID_PLACEHOLDER"]
  },
  "releasePolicy": "release-policy-v4",
  "approvalReference": "APPROVAL_ID",
  "channel": "production",
  "secretMaterialIncluded": false
}
```

**Đây là schema giáo dục**, các digest/IDs đều placeholders; chưa có chữ ký, expiry hay policy verification. Hệ thống thật cần **định dạng canonical, integrity-protected storage/signing, freshness checks, allowed builder trust root và verification** trước khi tin manifest. Thuộc tính `secretMaterialIncluded=false` do người build tự khai **không chứng minh** thực tế không chứa secret; phải có scans và kiểm code/config.

### 10.3. Xác minh hash từng giai đoạn

```text
Build AAB          -> H_AAB
Candidate verify   -> H_AAB matches recorded build output
Android upload     -> exact H_AAB passed as upload input

iOS archive        -> archive manifest digest H_ARCHIVE
Export/sign IPA    -> H_IPA_FINAL
Approval            -> H_IPA_FINAL or approved H_ARCHIVE->H_IPA_FINAL mapping
Upload IPA         -> exact H_IPA_FINAL
```

Khi **ký/export làm thay đổi bytes**, hash của unsigned/intermediate artifact khác final signed artifact là điều bình thường. Phải ghi **chuỗi phép biến đổi được phép** và verify final subject. **Đừng so unsigned hash với IPA final rồi kết luận bị tấn công**; cũng đừng bỏ hoàn toàn bước hash vì “ký thì chắc chắn khác”.

### 10.4. Content hash khác identity và authority

SHA-256 giúp phát hiện **thay đổi bytes** tương ứng một giá trị tham chiếu được tin. Nhưng:

- Hash không xác thực **ai tạo/duyệt** nếu giá trị tham chiếu có thể bị đổi.
- Tên file không phải identity; `Warehouse-Release.ipa` có thể là bất kỳ build nào.
- Code signature chứng minh identity/integrity theo trust model của OS/store, nhưng không chứng minh **logic không có lỗi**.
- Tests pass chứng minh các assertions đã chạy trên **đầu vào nhất định**, không chứng minh artifact phát hành là cùng binary nếu không có provenance.
- Approval của người có quyền chỉ hợp lệ cho **phạm vi và candidate** được duyệt.

Vì thế cần phối hợp **hash + provenance + cryptographic/host trust + tests + authorization + approval**.

### 10.5. Storage immutable và reference pinning

Khuyến nghị:

1. Lưu artifact theo **run ID/candidate ID và digest**.
2. Không ghi đè cùng một key bằng bản khác; dùng versioned/immutable storage.
3. Publish job không lấy `latest` hoặc artifact mới nhất theo timestamp.
4. Tải artifact từ **trusted producing run**, verify digest/attestation/signature theo policy.
5. Cấp quyền upload/write artifact chỉ trong cần thiết; release artifacts read-only cho consumer.
6. Giữ retention đủ cho crash debugging, audit và incident response.
7. Không để untrusted PR job có quyền sửa artifacts của production candidate.

### 10.6. Policy-as-code: ba trạng thái thay vì cờ xanh mơ hồ

Một release gate có thể trả:

- **PASS:** evidence tồn tại, hợp lệ, đúng candidate/scope, không hết hạn.
- **FAIL:** evidence chứng minh vi phạm (ví dụ test fails, checksum khác).
- **UNKNOWN:** thiếu evidence, parser lỗi, tool offline, không xác minh được identity.

Với hard gate: **chỉ PASS cho phép đi tiếp**; FAIL và UNKNOWN đều **chặn phát hành**, nhưng cần giữ khác nhau để điều tra. Không dùng mặc định `missing = pass`.

### 10.7. Ví dụ Kotlin: policy evaluator thuần

Đây là logic minh họa ở tầng domain, không thay verification cryptographic/CI vendor API:

```kotlin
enum class GateVerdict { PASS, FAIL, UNKNOWN }

data class ReleaseEvidence(
    val sourceCommit: String,
    val artifactSha256: String,
    val targetChannel: String,
    val testVerdict: GateVerdict,
    val securityVerdict: GateVerdict,
    val privacyVerdict: GateVerdict,
    val signingVerdict: GateVerdict,
    val provenanceVerdict: GateVerdict,
    val approvedArtifactSha256: String?,
    val approvedChannel: String?,
    val approverAuthorized: Boolean
)

data class ReleaseDecision(
    val allowed: Boolean,
    val reasons: List<String>
)

fun decideRelease(e: ReleaseEvidence): ReleaseDecision {
    val reasons = mutableListOf<String>()
    if (e.sourceCommit.isBlank()) reasons += "missing_source_commit"
    if (e.artifactSha256.isBlank()) reasons += "missing_artifact_sha"
    val hardGates = mapOf(
        "tests" to e.testVerdict,
        "security" to e.securityVerdict,
        "privacy" to e.privacyVerdict,
        "signing" to e.signingVerdict,
        "provenance" to e.provenanceVerdict
    )
    hardGates.forEach { (name, verdict) ->
        if (verdict != GateVerdict.PASS) {
            reasons += name + "_" + verdict.name.lowercase()
        }
    }
    if (!e.approverAuthorized) reasons += "unauthorized_approver"
    if (e.approvedArtifactSha256 != e.artifactSha256) {
        reasons += "approval_artifact_mismatch"
    }
    if (e.approvedChannel != e.targetChannel) {
        reasons += "approval_channel_mismatch"
    }
    return ReleaseDecision(
        allowed = reasons.isEmpty(),
        reasons = reasons
    )
}
```

**Giới hạn của ví dụ:** các giá trị `approverAuthorized` và `GateVerdict.PASS` phải được tạo bởi **verifiers được tin**, không lấy trực tiếp từ body PR hoặc một file unsigned. Với production, validate format/checksum, expiry, target app, policy revision, workflow identity và chống replay; kiểu `String` không thể thay verification signature. Nếu chạy lại logic sau khi artifact được xuất, phải kiểm approval khớp **final hash**. Không truyền evidence chứa PII/secrets vào logs.

### 10.8. Các tests phủ định của release evaluator

| Input tình huống | Expected |
|---|---|
| Tất cả gates PASS, đúng hash/channel, actor hợp lệ | ALLOW |
| Tests UNKNOWN vì xcresult parser lỗi | DENY với test_unknown |
| Privacy FAIL vì SDK gửi GPS trái policy | DENY |
| Signing PASS nhưng artifact hash khác bản đã duyệt | DENY |
| Approval đúng hash nhưng đúng *staging* và job chọn *production* | DENY |
| User tự ghi `approverAuthorized=true` vào file PR | Deny tại identity verifier, không tin file |
| Security gate thiếu | UNKNOWN, không FAIL OPEN |
| Artifact bị re-sign/re-export sau approval làm hash đổi | DENY đến khi có approval/verification hợp lệ mới |
| Source commit đổi nhưng file giữ cùng tag | Candidate identity verification fail |

### 10.9. Kiểm required tests bằng kết quả có cấu trúc

Không nên chỉ kiểm:

```bash
# Chỉ là ví dụ thiếu, KHÔNG dùng làm release gate duy nhất.
grep "BUILD SUCCESSFUL" build.log
```

Thay vào đó kết hợp **exit code + test report summary + required suite/case count + skipped policy + result-to-commit linkage**. Android có Gradle/JUnit XML, iOS có XCTest `.xcresult`; cách parser phải pin theo version/toolchain và xử lý lỗi parser là UNKNOWN. Nếu cần kiểm coverage, ghi **mẫu số và nhóm tests**; 100% của một suite đã vô tình bị filter không bảo đảm đủ yêu cầu.

### 10.10. Bằng chứng ký và bảo đảm bảo mật không là cùng loại

Một IPA/AAB đã ký đúng cho phép OS/store xác định integrity/identity theo model của nền tảng. Tuy vậy signing không kiểm **authorization, local DB migrations, quyền người dùng, thu thập dữ liệu SDK**, hoặc app có crash sau background. Release policy cần tách các verdict; không thay 5 gates bằng một verdict duy nhất “signed=true”.

## 11. Release plan từ candidate đến phased rollout

### 11.1. Release gate khác rollout gate

**Release gate** quyết định artifact **được phép xuất bản**. **Rollout gate** quyết định có nên **tiếp tục mở rộng tỷ lệ thiết bị/nhóm người dùng** sau khi quan sát. Một binary có thể pass all pre-release tests nhưng canary phát hiện lỗi chỉ xảy ra trên một OS/thiết bị hoặc khi offline nhiều ngày.

### 11.2. Quy trình staged rollout minh họa

```text
Step 0: internal QA / test track
    verify package, signing, upgrade migrations, permissions

Step 1: production canary at 1% of eligible base
    observe minimum cohort sample & period

Step 2: expand to 5% after go/no-go approval
    compare OS/device/network/account cohorts

Step 3: expand to 25%
    recheck pending age, crashes, permissions, privacy

Step 4: full rollout
    release owner approval and ongoing monitoring
```

Các phần trăm là **policy minh họa**, không phải khả năng hoặc lịch mặc định của Google Play/Apple. Cơ chế/phạm vi staged rollout có thể khác giữa Google Play và App Store; kiểm phiên bản store/service thật. Không tuyên bố canary 1% đã đại diện mọi tổ hợp OS/permission/device.

### 11.3. Metrics có mẫu số rõ ràng

| Metric | Định nghĩa | Tại sao quan trọng |
|---|---|---|
| **Crash-free sessions** | Sessions không crash / observed sessions | Cần kiểm cohort và crash count vs users |
| **Sync success** | Eligible operations nhận server ACK / eligible operations | Không đánh đồng notification delivery với ACK |
| **Pending-age p95** | 95th percentile tuổi các pending records theo định nghĩa | Thấy nhóm chờ lâu do OS/network |
| **Duplicate business operations** | Duplicates logic / unique operations hoặc attempts, ghi mẫu số | Phát hiện retry/idempotency regression |
| **Permission denial rate** | Denied prompts / prompts actually displayed | Không dùng toàn bộ install base sai mẫu số |
| **Privacy leakage** | Payload/field ngoài policy | Có thể là **hard blocker dù ít event** |
| **Upgrade completion** | Devices thành công in-place update / attempted update | Phân biệt fresh install và update |
| **Store adoption** | New build active devices / eligible installed base | Không nhầm với downloads |

Không tự chọn con số p95 hay ngưỡng crash làm chuẩn nền tảng; thiết kế **SLO và stop conditions riêng sản phẩm**, gắn metric với app version/OS/permission/feature flags.

### 11.4. Một stop condition có thể không cần đợi thống kê

Với Kho Di Động, ví dụ hard blockers:

- Một **confirmed cross-account data leak**.
- Một **confirmed unauthorized location/photo/token upload**.
- Một regression làm **mất phiếu pending** hoặc tạo duplicate business operation không thể reconcile.
- Signing/package mismatch làm cập nhật không hợp lệ.
- Critical permission/security bypass.

Operational thresholds (ví dụ pending age, background failure, crash) cần đủ định nghĩa sample/time window và owner. **Một privacy leak xác nhận không được bỏ qua chỉ vì 99% tests pass**.

### 11.5. Rollback mobile không giống deployment server

**Dừng rollout không tự hạ app đã cài.** Một migration đã nâng local database có thể không tương thích với binary cũ; signing identity hoặc backend contract thay đổi có thể khiến downgrade nguy hiểm. Biện pháp:

1. Pause further distribution nếu channel hỗ trợ.
2. Kill-switch phần mới ở server/remote config nếu làm được **không làm mất dữ liệu**.
3. Dừng thu thập SDK trái policy và xử lý privacy incident.
4. Tạo hotfix candidate mới, test **old→hotfix** và **bad version→hotfix**.
5. Giữ backward-compatible API/data schema trong giai đoạn nhiều app versions.
6. Reconcile outbox và thông báo người dùng nếu cần.

Không “rollback” bằng yêu cầu user **uninstall để cài lại** khi app chứa offline drafts/secure storage chưa đồng bộ; việc đó có thể xóa dữ liệu.

### 11.6. Quy trình emergency hotfix vẫn phải có hard gates

Trong một incident, có thể rút ngắn thời gian review hoặc chạy test matrix mục tiêu theo **quy trình đã định nghĩa**, nhưng không nên bỏ:

- Package/bundle signing identity.
- Source/candidate provenance và approval scope.
- Tests trực tiếp bắt lỗi cần sửa.
- Quyền, privacy, data integrity và account isolation.
- Secure publisher authorization.
- Audit và hậu kiểm.

Emergency release là **một quy trình được kiểm soát riêng**, không phải quyền chuyển bất kỳ branch hay script thành Production.

## 12. Tổ chức release pipeline có kiểm soát: minh họa cấu trúc hai lớp

### 12.1. Validation và publishing nên là hai trust domains

```text
Validation domain
  • trigger: PR / untrusted source
  • role: compile, lint, unit tests, sandbox integration
  • access: source read, test artifact write per run
  • secrets: no production signer/store keys
  • output: signed/verified test evidence or bounded reports

Release domain
  • trigger: protected release candidate, scoped approval
  • role: verify provenance, sign/export, upload approved app/channel
  • access: exact artifact, restricted key/service identity
  • secrets: loaded only after gate and approval
  • output: signed binary, store response, immutable audit record
```

Hai domains không nhất thiết là hai repositories; có thể là hai jobs/workflows/runners với isolation được chứng minh. Nhưng nếu cả hai chạy cùng service account admin, cùng keychain hoặc cùng artifact storage có quyền ghi đè, **tên hai job không tạo ranh giới quyền**.

### 12.2. Release workflow skeleton *an toàn khi chưa cấu hình*: cố ý dừng

Ví dụ sau nhằm **minh họa tổ chức job**, không được dùng nguyên xi để publish. Lệnh `exit 1` cố ý làm fail cho tới khi đội đã triển khai verifiers và approvals thực:

```yaml
name: Protected mobile production release (skeleton)

on:
  workflow_dispatch:
    inputs:
      candidate_id:
        description: Immutable candidate identifier
        required: true
        type: string

permissions:
  contents: read

concurrency:
  group: mobile-production-release
  cancel-in-progress: false

jobs:
  candidate-gates:
    runs-on: ubuntu-latest
    steps:
      - name: Reject until candidate verification is implemented
        run: |
          echo "Validate origin/ref, digest, test results, security and privacy"
          exit 1

  production-publish:
    needs: candidate-gates
    environment: production
    runs-on: ubuntu-latest
    permissions:
      contents: read
      # id-token: write only when a scoped OIDC broker is used.
    steps:
      - name: Reject until store publishing policy is implemented
        run: |
          echo "Verify immutable artifact & approval before credentials"
          exit 1
```

Hệ thống thật cần cấu hình **protected environment reviewers, approved branches/tags, host permissions, candidate resolver, artifact signature verification, approval API, store credential exchange và post-publish audit**. `workflow_dispatch` không tự làm input `candidate_id` đáng tin; input phải được **resolve/verify**, không dùng trực tiếp như path hoặc API command. `concurrency` giúp điều phối jobs nhưng không thay tách nhiệm vụ hoặc chống race với publisher khác; đảm bảo job thực sự được serialization theo thiết kế.

### 12.3. Vì sao không cho job tự sửa gate definition?

Nếu cùng service account có quyền:

1. Tự thay required status checks.
2. Tự merge branch release.
3. Tự duyệt environment.
4. Tự lấy signing key.
5. Tự upload Play/App Store.

thì **mọi gate trở thành lời hứa tự kiểm**. Cần giới hạn ai sửa protected policies, dùng external identity/broker nơi phù hợp, audit thay đổi và có ít nhất một control tách khỏi mã đang được xét.

### 12.4. Một release decision record cụ thể

```json
{
  "candidateId": "RC-041",
  "decision": "APPROVED",
  "policyVersion": "v4",
  "channel": "production",
  "androidAabSha256": "SHA256_AAB_EXAMPLE",
  "iosIpaSha256": "SHA256_IPA_EXAMPLE",
  "requiredGateResults": {
    "unitAndIntegration": "PASS",
    "deviceUpgrade": "PASS",
    "security": "PASS",
    "privacy": "PASS",
    "signingAndProvenance": "PASS"
  },
  "approval": {
    "reviewerId": "AUTHORIZED_IDENTITY",
    "scope": "this-candidate-only",
    "expiresAt": "EXAMPLE_TIMESTAMP"
  }
}
```

Đây là **bản ghi giả lập chưa ký**; nó chỉ có ý nghĩa khi được lấy từ **trusted, access-controlled source**, và verifiers kiểm identity, expiry, subject hash và chống replay. Một attacker có thể viết JSON cùng nội dung; khi đó **không được coi là approval**.

### 12.5. App, backend và flag phải tương thích

Mobile app release có thể không được rollback ngay. Backend nên hỗ trợ:

- Nhiều client versions còn tồn tại đồng thời.
- API contract/migration tương thích cho outbox của app cũ.
- Feature flags có default an toàn, không âm thầm bật thu thập dữ liệu không được đồng ý.
- Backend rate limiting/idempotency, không tin client “đã kiểm quyền”.
- Release annotation để tương quan telemetry với binary/feature/version.

Không gắn việc chuyển backend sang schema mới phá app cũ vào một câu “CI mobile upload thành công”. Backend release cần gate và rollout riêng.

## 13. Ma trận 100 mục tiêu kiểm tra release gates và quyền pipeline

Các mã `PIPE-001` đến `PIPE-100` là **mục tiêu test/review**. Một số phải tự động hóa trong CI, một số kiểm qua **policy-as-code, CI host/IAM configuration, store audit, penetration test được ủy quyền hoặc drill thủ tục**. Không có nghĩa 100 UI tests hay 100 lệnh chạy production. Mỗi mục cần ghi **candidate/source/actor/job/environment, trust boundary, expected oracle, evidence source và owner**.

### 13.1. Quyền actor, source và trigger

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-001 | PR từ fork chạy unit tests | Allowed trên sandbox, no prod secret |
| PIPE-002 | PR cố đọc release signing key | Denied by isolation |
| PIPE-003 | Developer nội bộ chạy Debug build | Dev-scoped rights only |
| PIPE-004 | Nonprotected branch trigger production publisher | Denied |
| PIPE-005 | Tag không bảo vệ kích hoạt release | Ref/provenance gate denies |
| PIPE-006 | workflow_dispatch chọn production từ user không được ủy quyền | Denied |
| PIPE-007 | Same account sửa workflow và bypass approval | Segregation/audit protection |
| PIPE-008 | Release approver duyệt hash cụ thể | Scope enforced |
| PIPE-009 | Approval dùng lại cho hash mới | Denied |
| PIPE-010 | Incident responder tạm dừng rollout trong scope | Controlled/audited action |

### 13.2. GitHub Actions/CI event safety

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-011 | pull_request_target checkout head code và dùng secret | Prohibited |
| PIPE-012 | workflow_run dùng artifact PR làm shell script | Prohibited |
| PIPE-013 | PR title nội suy trực tiếp vào shell source | Replaced with validated data handling |
| PIPE-014 | Third-party action tham chiếu mutable tag | Pin reviewed SHA per policy |
| PIPE-015 | Build plugin mới chạy trên signing runner | Supply-chain review before privilege |
| PIPE-016 | GITHUB_TOKEN có write scope cho PR tests | Reduce permissions |
| PIPE-017 | Self-hosted runner PR có keychain production | Isolation failure |
| PIPE-018 | PR artifact có thể overwrite production alias | Storage ACL/immutable naming |
| PIPE-019 | Untrusted job ghi cache được release job đọc | Trust-domain cache isolation |
| PIPE-020 | Release workflow phụ thuộc check cùng tên từ nguồn không tin | Verify trusted check producer |

### 13.3. OIDC, secrets và execution credentials

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-021 | OIDC issuer không khớp | Denied |
| PIPE-022 | OIDC audience không khớp broker | Denied |
| PIPE-023 | Subject từ fork repo | Denied |
| PIPE-024 | Subject từ branch chưa bảo vệ | Denied |
| PIPE-025 | Job environment không phải production | Denied for prod credential |
| PIPE-026 | OIDC token hết hạn | Denied |
| PIPE-027 | Workflow identity không allowlisted | Denied |
| PIPE-028 | Secret bị in ra verbose log | Incident, revoke/redact |
| PIPE-029 | Production signing key nằm trong PR artifact/cache | High-severity security failure |
| PIPE-030 | Credential được rotate sau khi hết quyền nhân sự | Audit verifies revocation |

### 13.4. Functional, migration, privacy hard gates

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-031 | Required unit suite bị bỏ khỏi Test action | Gate FAIL |
| PIPE-032 | XCTest parser lỗi, không có case count | UNKNOWN, block |
| PIPE-033 | 100% tests của suite bị filter nhỏ | Missing required cases blocks |
| PIPE-034 | Android DB upgrade mất pending outbox | Block |
| PIPE-035 | iOS app resume sau logout đọc cache A cho B | Block |
| PIPE-036 | Mất ACK dẫn đến duplicate phiếu | Block until idempotent |
| PIPE-037 | Permission denied gây crash critical flow | Fix/fallback gate |
| PIPE-038 | SDK mới gửi unapproved GPS | Privacy hard block |
| PIPE-039 | Store privacy declaration không khớp data flow | Publication blocked |
| PIPE-040 | App build pass nhưng device upgrade test UNKNOWN | Candidate not eligible |

### 13.5. Android signing và Play publishing

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-041 | Android release build lấy Debug signing | Reject |
| PIPE-042 | AAB package ID sai production | Reject |
| PIPE-043 | Version code trùng hoặc không hợp lệ | Store/version policy gate |
| PIPE-044 | Play upload key được đưa vào untrusted PR job | Reject |
| PIPE-045 | Nhầm Play upload key và app signing key | Correct responsibility/rotation plan |
| PIPE-046 | AAB hash khác approved candidate | Reject upload |
| PIPE-047 | Staging publisher gọi production track | Denied |
| PIPE-048 | Play service account có app admin ngoài cần thiết | Least privilege review |
| PIPE-049 | Merged Release manifest thêm quyền không duyệt | Security/privacy gate |
| PIPE-050 | Signing identity đổi khiến không upgrade | Compatibility gate |

### 13.6. iOS signing, archive và store

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-051 | Shared scheme Release Archive action dùng Debug | Reject |
| PIPE-052 | iOS app Bundle ID sai | Reject |
| PIPE-053 | Share Extension profile sai Team | Reject |
| PIPE-054 | App Group entitlement thiếu trong extension | Reject |
| PIPE-055 | .p12 private key được commit | Incident/security gate |
| PIPE-056 | App Store Connect API key cấp cho PR job | Denied |
| PIPE-057 | ExportOptions method sai Xcode/kênh | Export validation failure |
| PIPE-058 | dSYM UUID không khớp release binary | Symbols retention gate |
| PIPE-059 | IPA final khác hash đã duyệt | Reject upload |
| PIPE-060 | Upload success bị báo thành App Store released | Status model test fails |

### 13.7. Provenance, signing và artifact integrity

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-061 | Tag trỏ commit khác commit đã test | Candidate mismatch |
| PIPE-062 | Manifest unsigned do PR tự ghi “PASS” | Untrusted evidence rejected |
| PIPE-063 | Attestation subject digest không khớp | Reject |
| PIPE-064 | Attestation builder identity không allowlisted | Reject |
| PIPE-065 | Artifact alias `latest` bị ghi đè | Consume immutable identifier |
| PIPE-066 | Hash đúng nhưng reference source không tin | Reject unauthenticated reference |
| PIPE-067 | Re-sign/export làm hash mới, approval cũ | Revalidate transformation + final subject |
| PIPE-068 | Artifact thiếu dependency/toolchain lineage | Provenance UNKNOWN |
| PIPE-069 | Test result từ commit C1 nhưng AAB C2 | Block |
| PIPE-070 | Archive có nhưng thiếu extension dự kiến | Artifact inspection gate |

### 13.8. Approval, policy và emergency change

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-071 | Reviewer không thuộc nhóm production approvers | Denied |
| PIPE-072 | Approval đúng artifact nhưng sai track | Denied |
| PIPE-073 | Approval hết hạn/đã bị thu hồi | Denied |
| PIPE-074 | User tự sửa release-policy file để bỏ security gate | Protected owner review |
| PIPE-075 | Admin bypass protection không có audit | Governance incident |
| PIPE-076 | Tests UNKNOWN bị chuyển PASS mặc định | Fail-closed |
| PIPE-077 | Emergency hotfix bỏ account-isolation tests | Security gate blocks |
| PIPE-078 | Break-glass không có expiry | Reject/auto revoke |
| PIPE-079 | Same approver và actor ký trái dual-control policy | Denied |
| PIPE-080 | Deployment check chỉ dựa branch main | Require hash/channel authorization |

### 13.9. Rollout, monitoring và dữ liệu mobile

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-081 | Canary 1% không đại diện OS cohort | Report coverage limits |
| PIPE-082 | Pending age p95 tăng | Evaluate rollout SLO |
| PIPE-083 | Crash rate so raw counts khác sample | Normalize by sessions/cohort |
| PIPE-084 | Confirmed token leak trong SDK telemetry | Stop, incident response |
| PIPE-085 | Notification denied bị coi sync failed | Separate in-app/business states |
| PIPE-086 | Store rollout paused nhưng app đã cài lỗi | Hotfix/feature mitigation |
| PIPE-087 | Server migration phá client cũ | Backward-compatibility gate |
| PIPE-088 | Android background work restart tạo duplicate | Idempotency test |
| PIPE-089 | iOS BGTask delay nhưng outbox an toàn | Honest pending SLO |
| PIPE-090 | User uninstall để “rollback” làm mất local drafts | Unsafe remediation prohibited |

### 13.10. Audit và xử lý sự cố

| ID | Tình huống | Oracle |
|---|---|---|
| PIPE-091 | Signing runner bị nghi xâm nhập | Isolate, rotate, provenance audit |
| PIPE-092 | Play publisher credential lộ | Revoke, inspect tracks, rotate |
| PIPE-093 | App Store Connect API key lộ | Revoke, inspect uploads, rotate |
| PIPE-094 | Release artifact storage ACL quá rộng | Restrict immutable objects |
| PIPE-095 | CI logs chứa email/camera screenshot | Privacy response/redaction |
| PIPE-096 | Không biết ai approve artifact hash | Audit gate fails |
| PIPE-097 | Dùng chung persistent runner giữa fork PR và prod sign | Environment redesign |
| PIPE-098 | Hậu kiểm không xác định exact released commit | Provenance incident |
| PIPE-099 | Candidate hotfix không có explicit scope/time owner | Release governance fails |
| PIPE-100 | Production release được đóng | Test, security, privacy, signing, provenance, approval, rollout record retained |

### 13.11. Thực thi ma trận trên nhiều tầng

Một cách phân bố:

- **Mỗi pull request:** static security checks, test count, code review workflow/build script changes, untrusted runner isolation.
- **Protected main:** broad integration/device tests, reproducibility/digests, signed provenance production candidate khi phù hợp.
- **Release preflight:** verify approval identity/candidate scope, signing, publication channel và negative authorization tests.
- **Nightly/quarterly:** OIDC misconfiguration drills, key rotation exercise, privileged-runner isolation audit, supply-chain dependency review.
- **Staged rollout:** privacy/security blockers, matched cohort metrics, SLO monitoring, pause/hotfix readiness.

Chỉ chạy authorized tests trên **test repositories/environments/accounts**, không cố mô phỏng tấn công bằng cách đánh cắp production secrets hoặc gửi artifacts nguy hiểm tới kênh thật. Cần **gắn evidence với policy và source version**, không lấy “100 mã có tên” làm chứng nhận app an toàn.

## 14. Bài thực hành: sáu nhánh về gate và quyền pipeline

### 14.1. Quy ước dữ liệu và cách chấm

Các nhánh **A–F độc lập hoàn toàn**. Không cộng artifact, tests, actors, timestamps hoặc rollout cohorts giữa các nhánh. Mỗi nhánh có **policy nội bộ giả định** để luyện quyết định; số lượng, threshold, CI runtime và track names không phải quy định Android/iOS. Nếu không được cho số liệu/claim đủ để xác minh, trả lời **UNKNOWN hoặc không đủ bằng chứng**, không tự giả định PASS.

Quy ước tính:

```text
Gate pass rate (%)   = passed required cases / required cases × 100
Attempt allow rate   = permitted attempts / all attempted actions × 100
Eligible rate        = eligible candidates / reviewed candidates × 100
Parallel wall-clock  = common stages + max(parallel lanes) + later stages
Sequential wall-clock= common stages + sum(parallel lanes) + later stages
Relative increase    = new rate / old rate
Percentage-point gap = new% - old%
```

Một hard gate **FAIL hoặc UNKNOWN** không chuyển thành PASS chỉ vì tổng pass rate cao.

### 14.2. Nhánh A — 162 required tests, nhưng report không đủ

Ứng dụng Kho Di Động v5.2 có test contract:

| Suite | Required | Passed | Skipped | Failed |
|---|---:|---:|---:|---:|
| Android/iOS unit-domain tests (gộp cho bài) | 120 | 119 | 1 | 0 |
| Repository/backend integration tests | 30 | 30 | 0 | 0 |
| Critical UI/device tests | 12 | 10 | 0 | 2 |

Policy giả định: **100% required cases PASS**, không có unauthorized skips hoặc failures; test summary phải gắn với commit/artifact đúng. Các suites độc lập nhưng được đếm thành một hợp đồng release. Hai UI failures gồm một lỗi **outbox mất ACK** và một lỗi **camera permission revoked** trên device.

Câu hỏi:

1. Tổng required/passed/skipped/failed cases?
2. Pass rate trên **required tests** là bao nhiêu %?
3. Nếu một script chỉ tìm chuỗi “unit tests passed” rồi exit 0, release gate có PASS không?
4. Hai UI failures thuộc loại hard blocker nào, vì sao?
5. Có thể chuyển skipped test thành “not applicable” mà không có owner review không?
6. Nếu `.xcresult` hoặc JUnit XML không parse được, gate nên trả FAIL, PASS hay UNKNOWN?
7. Những bằng chứng nào phải lưu cùng artifact trước khi xét phê duyệt?

### 14.3. Nhánh B — Phân quyền cho 10 yêu cầu thực thi

Policy giả định:

- PR contributor chỉ được chạy **validation sandbox**.
- Branch CI được viết test artifacts nhưng không có release credentials.
- Staging publisher được upload **internal/testing channel**, không được production.
- Production signer chỉ được ký **approved candidate input**.
- Production publisher chỉ được upload **final hash + channel đã duyệt**.
- Dev thường không sửa branch protection.
- Incident responder có thể **pause rollout** khi được cấp incident scope hợp lệ.

Xét 10 requests độc lập, mỗi request được giả định có identity hợp lệ đúng như mô tả, **không có điều kiện ẩn**:

| Mã | Actor | Hành động | Điều kiện khác |
|---|---|---|---|
| B1 | PR contributor | Chạy unit tests trong sandbox | Không có prod credentials |
| B2 | PR contributor | Đọc private production signing key | Không có production approval |
| B3 | Internal CI job | Ghi test report vào artifact vùng run của mình | Read/write run-scoped |
| B4 | Staging publisher | Upload AAB sang internal track | Candidate staging đã duyệt |
| B5 | Staging publisher | Upload AAB sang production track | Không có quyền prod |
| B6 | Production signer | Ký approved candidate input H1 | Approval cho H1 hợp lệ |
| B7 | Production signer | Ký candidate input H2 chưa duyệt | Không có approval cho H2 |
| B8 | Production publisher | Upload final IPA hash P1 lên kênh production | P1 + channel approved |
| B9 | Developer thường | Thay required branch protection | Không có policy-admin role |
| B10 | Incident responder | Pause rollout đang gặp sự cố | Có incident authority đúng scope |

Câu hỏi:

1. Với mỗi request, ghi **ALLOW/DENY** và lý do.
2. Có bao nhiêu requests được phép, bao nhiêu bị từ chối?
3. Allow rate theo 10 attempts là bao nhiêu %?
4. Vì sao việc B1 allowed không chứng minh B2 allowed?
5. B6 approved input H1 có tự cho phép ký bất kỳ binary phát sinh sau đó không?
6. Nếu một CI host không phân quyền track đủ nhỏ, cần thêm lớp nào?
7. Tại sao người có thể sửa policy/security controls là actor đặc biệt trong threat model?

### 14.4. Nhánh C — Chọn release candidate đúng provenance

Có **6 candidates** khác nhau, mỗi candidate xét độc lập. Policy: **source commit của tests phải khớp commit của artifact, artifact final hash phải khớp hash được phê duyệt, signing app/extension đúng, tất cả required tests/gates PASS và approval đúng channel Production**. Một mục không đủ là **REJECT**; thiếu evidence là UNKNOWN và **không được release**.

| Candidate | Test commit / artifact commit | Final hash, signing | Approval/gate |
|---|---|---|---|
| C1 | S101 / S101 | Final H1 = approved H1, signing đúng | All gates PASS, Prod approved |
| C2 | S102 / S102 | Final H2 khác approved H2a, signing đúng | All gates PASS, Prod approved H2a |
| C3 | S103 / **S104** | Final H3 = approved H3, signing đúng | All gates PASS, Prod approved |
| C4 | S105 / S105 | Final H4 = approved H4, **Share Extension profile sai Team** | Tests PASS, Prod approved |
| C5 | S106 / S106 | Final H5 = approved H5, signing đúng | All gates PASS, **Staging only approved** |
| C6 | S107 / S107 | Final H6 = approved H6, signing đúng | Privacy gate **UNKNOWN**, Prod approved |

Giả định không có vấn đề nào khác và các hash đại diện exact binary bytes; đừng suy test S101 trên C1 chứng minh các candidates khác được test.

Câu hỏi:

1. Candidate nào eligible để publish Production?
2. Có bao nhiêu eligible/rejected-or-blocked? Tỷ lệ eligible?
3. Với C2, hash khác có thể chỉ do re-export hợp lệ không? Nếu vậy cần bằng chứng nào?
4. Vì sao C3 không được tin dù mọi job đều exit 0?
5. C4 có thể được sửa bằng cách xóa extension khỏi archive không?
6. C5 có được dùng một approval Staging để publish Production không?
7. C6 Privacy UNKNOWN nên được xử lý thế nào?
8. Nếu upload job lấy file tên `latest.ipa` thay vì hash H1, lỗi thuộc loại gì?

### 14.5. Nhánh D — OIDC token và policy trust

Broker giả định chỉ cấp credential cho job nếu **tất cả** điều kiện:

```text
Issuer: trusted CI issuer
Repository: example/warehouse-mobile
Ref: refs/tags/v5.2.0 (protected)
Environment: production
Workflow: mobile-release
Audience: urn:warehouse:release
Token issued at 10:00; valid only before 10:20.
Clock times refer to same timezone/date.
```

Có **7 token-exchange requests** độc lập, mọi claim không đề cập trong bảng đều **đúng theo policy**, signature token giả định hợp lệ, chỉ khác yếu tố được ghi:

| Request | Sai khác duy nhất | Thời điểm exchange |
|---|---|---|
| D1 | Không sai khác | 10:07 |
| D2 | Audience = `urn:warehouse:test` | 10:08 |
| D3 | Repository = `fork/warehouse-mobile` | 10:09 |
| D4 | Ref = `refs/heads/feature/auth` | 10:10 |
| D5 | Environment = `staging` | 10:11 |
| D6 | Workflow = `unreviewed-release` | 10:12 |
| D7 | Không sai khác | **10:21** |

Câu hỏi:

1. Những requests nào được broker ALLOW?
2. Đếm số allowed/denied và allow rate?
3. Nếu chỉ kiểm `repository=example/warehouse-mobile` mà bỏ ref/env/workflow, các request nào có thể bị nâng quyền sai?
4. Tại sao audience phải được kiểm độc lập?
5. D7 có thể được cấp credential nếu CI job vẫn đang chạy hay không?
6. OIDC hợp lệ có chứng minh candidate đã pass UI/permission/privacy gates không?
7. Có cần bảo vệ token trong logs dù nó sống ngắn không?

### 14.6. Nhánh E — Đường găng của release gates

Một candidate có các bước và thời gian **chỉ để tính toán bài**:

```text
Preflight (shared):                      3 min

Three independent lanes after preflight:
    Android build/tests:                14 min
    iOS build/tests:                    22 min
    Security/privacy verification:     10 min

After ALL lanes finish successfully:
    Artifact/provenance verification:   5 min
    Manual production approval:         7 min
    Restricted signing/export:          9 min
    Store publishing operation:         4 min
```

Giả định ba lanes có thể chạy **song song trên ba runners độc lập**, các bước sau chạy nối tiếp; không có queue/network overhead, timeout, retry hay provisioning delay. Nếu chỉ dùng một runner cho ba lanes, phải chạy tuần tự. Một cải tiến giảm iOS lane từ **22 phút xuống 11 phút**, mọi giai đoạn khác không đổi.

Câu hỏi:

1. Wall-clock ban đầu khi ba lanes song song?
2. Wall-clock nếu ba lanes tuần tự?
3. Tiết kiệm bao nhiêu phút và bao nhiêu % so tuần tự?
4. Lane nào là critical path ban đầu?
5. Sau khi iOS lane còn 11 phút, wall-clock song song mới bao nhiêu? Critical lane nào?
6. Cải tiến iOS tiết kiệm bao nhiêu phút trên pipeline song song ban đầu?
7. Nếu security/privacy lane trả UNKNOWN, có được chạy signing/export hoặc upload không?
8. Vì sao thời gian approval không thể luôn được tự động bỏ mà vẫn gọi đó là “CI tối ưu”?

### 14.7. Nhánh F — Canary rollout và quyền mở rộng

Nhóm giả định có **50.000 thiết bị đủ điều kiện**. Production release candidate đã được duyệt **chỉ cho canary 2%**; mở rộng lên 10% cần một approval **riêng**. Quan sát:

| Cohort | Sessions được quan sát | Sessions có sync failure |
|---|---:|---:|
| Baseline v5.1 matched cohort | 10.000 | 20 |
| Canary v5.2 | 1.200 | 12 |

Policy giả định:

- **PAUSE** nếu canary sync-failure session rate **lớn hơn 0,75%**.
- **PAUSE ngay** nếu có **confirmed unauthorized PII/GPS upload**.
- Không tăng từ 2% lên 10% khi chưa có **new scoped production approval**.

Test payload trên synthetic device xác nhận đúng **một event chứa raw GPS** được SDK mới gửi ra endpoint ngoài policy. Đó là một finding đã được xác minh. Không có số liệu nào khác.

Câu hỏi:

1. Canary 2% tương ứng bao nhiêu thiết bị đủ điều kiện?
2. Baseline và canary sync-failure session rate?
3. Tỷ lệ canary cao hơn bao nhiêu **percentage points**, gấp bao nhiêu lần baseline?
4. Có được mở rộng lên 10% không, theo từng stop condition?
5. 10% của eligible base là bao nhiêu thiết bị?
6. Nếu có người nhấn nút “Expand rollout” nhưng chưa có new scoped approval, pipeline phải làm gì?
7. Vì sao không so raw 12 lỗi canary với 20 lỗi baseline để tuyên bố cải thiện?
8. Pause rollout có xóa version v5.2 trên thiết bị đã cài không, và cần các biện pháp nào?

### 14.8. Hồ sơ bài nộp

Học viên nộp:

1. **Release policy** định nghĩa PASS/FAIL/UNKNOWN, required gates và owner.
2. **RBAC/authorization matrix** cho PR validation, sign, upload, approve, pause.
3. Một ví dụ **trusted/untrusted CI separation** có protected environments và secret management.
4. Một **candidate provenance manifest** gắn commit, lockfile/toolchain, final hash, test result và approval.
5. Một checklist Android AAB + iOS IPA **signing/Store channel**.
6. Một rollout plan có hard stop/feature kill-switch/hotfix.
7. **Đáp án A–F độc lập** với số học, mẫu số, đơn vị và kết luận.
8. Ít nhất **4 negative authorization tests, 4 functional/integration gates, 3 artifact/signing tests và 2 rollout/incident drills** chọn từ `PIPE-001`..`PIPE-100`.

## 15. Đáp án và cách tự đối chiếu

### 15.1. Nhánh A — 98,15% tests pass nhưng release gate FAIL

```text
Required = 120 + 30 + 12 = 162.

Passed  = 119 + 30 + 10 = 159.
Skipped =   1 +  0 +  0 =   1.
Failed  =   0 +  0 +  2 =   2.
Check: 159 + 1 + 2 = 162.

Pass rate on required = 159 / 162 × 100
                      ≈ 98.148% ≈ 98.15%.
```

**Release gate = FAIL** theo policy 100% required PASS. Unit suite pass một phần không phủ định hai UI/device bugs, đặc biệt:

- Mất ACK/outbox có thể tạo duplicate business operation hoặc mất trạng thái đồng bộ.
- Camera permission revoked có thể làm app crash/vi phạm quyền OS thay vì fallback.

Không được dùng script tìm chuỗi “unit tests passed” để ghi **all gates pass**. Một skipped required test cần được xử lý hoặc có quyết định **N/A/contract change được review**, không tự bỏ. Nếu result parser lỗi, trạng thái evidence là **UNKNOWN** và hard gate chặn phát hành. Phải lưu exact commit/build, test suite names/count, CI run ID, Android/iOS toolchain, device/OS, privacy-safe logs, `.xcresult`/JUnit XML và mapping với candidate hash.

### 15.2. Nhánh B — 6 ALLOW, 4 DENY (60% yêu cầu được phép)

| Mã | Kết quả | Giải thích |
|---|---|---|
| **B1** | **ALLOW** | PR được chạy validation sandbox không có prod credentials |
| **B2** | **DENY** | PR không có quyền đọc production signing key |
| **B3** | **ALLOW** | CI có quyền ghi test artifacts đúng run |
| **B4** | **ALLOW** | Staging publisher có scope internal/testing channel |
| **B5** | **DENY** | Staging identity không có Production publisher role |
| **B6** | **ALLOW** | Production signer được phép ký approved input H1 |
| **B7** | **DENY** | Candidate H2 chưa được phê duyệt |
| **B8** | **ALLOW** | Final hash P1 và Production channel đều đã được duyệt |
| **B9** | **DENY** | Developer không có quyền sửa protected policy |
| **B10** | **ALLOW** | Incident responder có quyền pause trong scope |

```text
ALLOW = B1 + B3 + B4 + B6 + B8 + B10 = 6 requests.
DENY  = B2 + B5 + B7 + B9         = 4 requests.
Total = 10 independent attempts.

Allow rate = 6 / 10 × 100 = 60%.
```

**B1 và B2 là hai capabilities khác nhau**: build/test với quyền đọc không cấp quyền đọc keychain. **B6** chỉ cho phép một input H1 có approval; nếu ký sinh binary mới hoặc bước export đổi final hash, phải kiểm **authorized transformation và approved final subject**. Khi store API không phân quyền track đủ nhỏ, thêm **scoped policy broker/protected environment/manual approval** và audit; ưu tiên thu hẹp external service account nếu có khả năng.

Actor được phép sửa branch/environment protections là đối tượng đặc biệt vì họ có thể **đổi chính quy tắc cấp quyền**. Quyền policy-admin phải được bảo vệ, theo dõi audit và review chéo, không coi giống quyền developer bình thường.

**60% chỉ là tỷ lệ requests có quyền trong bảng giả định**, không phải “điểm bảo mật” hoặc mức trưởng thành của một pipeline.

### 15.3. Nhánh C — Chỉ C1 eligible (16,67%)

| Candidate | Kết luận | Nguyên nhân chính |
|---|---|---|
| **C1** | **ELIGIBLE** | Same commit, correct final hash/signing, all PASS, Prod approval |
| **C2** | REJECT | Final H2 không khớp approved H2a |
| **C3** | REJECT | Tests S103 không gắn với artifact S104 |
| **C4** | REJECT | iOS Share Extension profile sai Team |
| **C5** | REJECT | Approval chỉ cho Staging, không phải Production |
| **C6** | BLOCKED/UNKNOWN | Privacy gate không được xác minh |

```text
Eligible = 1 of 6.
Not eligible = 5 of 6.
Eligible fraction = 1 / 6 × 100 ≈ 16.67%.
```

C2 **có thể** có hash khác do re-export/re-sign hợp lệ, nhưng khi đó phải có **transformation evidence** (nguồn archive, exporter identity, signing metadata, final digest và phê duyệt/verification phù hợp). Không tự gọi H2 “gần giống” H2a. C3 là **test-to-artifact provenance mismatch**, dù hai jobs đều green. C4 cần sửa provisioning/capabilities/Team cho **đúng embedded product**, không được xóa Share Extension khỏi feature đang phát hành để né lỗi khi chưa qua product/release review.

C5 không thể mượn Staging approval để cấp Production; C6 bắt buộc **chạy lại/khôi phục privacy validation**, lưu evidence và chỉ chuyển PASS khi kết quả đáng tin. Dùng `latest.ipa` ở upload job là rủi ro **artifact substitution/TOCTOU**, phải tải immutable candidate ID và verify hash.

### 15.4. Nhánh D — Chỉ D1 nhận credential (14,29%)

| Request | Quyết định | Điều kiện bị vi phạm |
|---|---|---|
| **D1** | **ALLOW** | Tất cả claims và thời gian hợp lệ |
| **D2** | DENY | Audience sai |
| **D3** | DENY | Repository sai |
| **D4** | DENY | Ref không được phép |
| **D5** | DENY | Environment sai |
| **D6** | DENY | Workflow identity sai |
| **D7** | DENY | Đã hết hạn tại 10:21 |

```text
Allowed = 1.
Denied = 6.
All requests = 7.

Allowed rate = 1 / 7 × 100 ≈ 14.29%.
Token lifetime assumption:
  10:00 ≤ exchange time < 10:20.
  D7 at 10:21 => expired.
```

Nếu broker **chỉ kiểm repository** và bỏ các ràng buộc khác, D2/D4/D5/D6/D7 có nguy cơ được cấp sai (giả định chúng cùng repository và những điều kiện bỏ qua đều không được enforce); D3 vẫn sai repository. Nếu chỉ riêng **ref/environment/workflow** bị bỏ nhưng các điều kiện khác vẫn được kiểm, bộ request bị lộ là **D4, D5, D6**. Phải nêu rõ **tập điều kiện còn được kiểm** khi đánh giá attack surface.

Audience giúp chặn dùng token dành cho service khác để trao đổi; thời hạn chỉ cho biết token **còn hợp lệ**, không đồng nghĩa **job đang chạy thì token luôn được gia hạn**. Một OIDC token hợp lệ **không chứng minh candidate đã pass tests/privacy/signing**: đó là nhiệm vụ của release gates độc lập. OIDC token vẫn là sensitive bearer material trong lifetime ngắn; không log hoặc lưu artifact.

### 15.5. Nhánh E — Song song 50 phút, tuần tự 74 phút

```text
Shared preflight = 3 minutes.
Parallel lanes = max(Android 14, iOS 22, Security/Privacy 10)
               = 22 minutes.
Later sequential steps = 5 + 7 + 9 + 4 = 25 minutes.

Parallel wall-clock = 3 + 22 + 25 = 50 minutes.

If lanes run sequentially:
  3 + (14 + 22 + 10) + 25
  = 3 + 46 + 25 = 74 minutes.

Absolute savings = 74 - 50 = 24 minutes.
Relative savings = 24 / 74 × 100 ≈ 32.43%.

Original critical lane = iOS (22 minutes).
```

Sau khi tối ưu iOS từ 22 còn 11 phút:

```text
New parallel critical lane:
  max(Android 14, iOS 11, Security/Privacy 10)
  = Android 14 minutes.

New wall-clock = 3 + 14 + 25 = 42 minutes.
Saved relative to initial parallel pipeline:
  50 - 42 = 8 minutes.
```

Nếu Security/Privacy lane trả **UNKNOWN**, pipeline **không được chạy signing/export/publish**, dù Android/iOS lanes PASS; cần xác minh evidence hoặc sửa hạ tầng. Approval 7 phút là **điều kiện chính sách có trách nhiệm**, không nên bỏ để giảm critical path khi kênh production cần manual authorization. Trên hạ tầng thật có queue time, simulator startup, keychain provisioning và store network delays; các con số chỉ đúng dưới giả định đề bài.

### 15.6. Nhánh F — Canary tăng lỗi gấp 5; không được mở rộng

```text
Eligible installed base = 50,000 devices.
Canary at 2% = 50,000 × 0.02 = 1,000 eligible devices.

Baseline:
  20 failed sessions / 10,000 observed sessions
  = 0.002 = 0.20%.

Canary:
  12 failed sessions / 1,200 observed sessions
  = 0.01 = 1.00%.

Absolute rate change:
  1.00% - 0.20% = +0.80 percentage points.

Relative rate multiplier:
  1.00% / 0.20% = 5× baseline.

Possible 10% rollout:
  50,000 × 0.10 = 5,000 eligible devices.
```

**PAUSE, không mở rộng lên 10%**, vì cả ba điều kiện độc lập:

1. Canary sync-failure rate **1,00% > 0,75%** threshold.
2. Có **một confirmed unauthorized raw GPS transmission**, vi phạm privacy hard gate.
3. Approval hiện có chỉ cho **2% canary**, **chưa có approval scope 10%**.

Đếm raw **12 lỗi canary** so với **20 lỗi baseline** là sai vì mẫu số 1.200 và 10.000 sessions khác nhau; cần so tỷ lệ và ideally matched cohorts/uncertainty. Một tỷ lệ tăng 5 lần không tự chứng minh nguyên nhân là background scheduler hay OS; phải phân tích telemetry, backend, devices và ứng dụng.

Pause rollout **không tự xóa v5.2** khỏi thiết bị đã cài. Cần chặn data collection trái phép (đã xác minh kill-switch/SDK config), xử lý privacy incident, giữ outbox, lập hotfix với đúng approval/gates, giám sát nhóm đã cài và đánh giá communication/retention/revocation. Không giả chỉ bấm Pause là đã xử lý sự cố.

### 15.7. Mười hai nhận định để tự kiểm

1. “CI xanh có nghĩa chủ tài khoản được quyền phát hành production.” — **Sai**.
2. “PR chạy trên runner có signing key có thể là rủi ro dù không gọi job upload.” — **Đúng**.
3. “Tên `environment: production` trong YAML tự cấu hình reviewer protection.” — **Sai**.
4. “Một GITHUB_TOKEN read-only cũng xóa quyền access keychain đã cài trên runner.” — **Sai**.
5. “OIDC issuer/audience/subject/environment là các điều kiện trust độc lập.” — **Đúng**.
6. “OIDC token hợp lệ chứng minh unit/UI/security tests đã pass.” — **Sai**.
7. “Cùng tên IPA nghĩa binary có cùng SHA-256.” — **Sai**.
8. “Test gate UNKNOWN nên được coi PASS nếu release đang gấp.” — **Sai**.
9. “Android Play upload key nhất thiết trùng app signing key.” — **Sai**, đặc biệt khi Play App Signing quản lý hai vai trò.
10. “App Store Connect API key tự là chứng chỉ ký ứng dụng iOS.” — **Sai**.
11. “Approval cần khớp final candidate, channel và scope.” — **Đúng**.
12. “Dừng rollout trên Store sẽ tự hạ phiên bản app mọi thiết bị.” — **Sai**.

## 16. Anti-patterns: lỗi thường làm mất hiệu lực release gates

| Sai lầm | Hậu quả | Thay bằng |
|---|---|---|
| Mọi job đều có quyền production | Bất kỳ build script có thể sử dụng quyền cao | Least privilege per job/environment |
| Đưa signing key vào repository “private” | Leak qua history, fork, CI, backup | Secure store/remote signer |
| Để store API key trong PR workflow | Untrusted code có cơ hội trích xuất | Protected publisher job |
| Chỉ mask secrets trong logs | Secret vẫn đọc/gửi qua network được | Không đưa secrets vào trust domain đó |
| Dùng chung persistent runner PR và signing | Cross-job persistence/credential residue | Isolated/ephemeral runners |
| Chạy untrusted code sau khi mount signing secrets | Key exposure | Chỉ reviewed code trước privilege |
| Cấp GITHUB_TOKEN write cho mọi job | Repo/config manipulation risk | Explicit read-only defaults |
| Trust `pull_request_target` + checkout PR head | Privilege escalation | Metadata-only or isolated PR validation |
| Trust `workflow_run` artifacts từ PR | Artifact/code laundering | Verify origin, schema, signatures, digest |
| Nội suy PR title trực tiếp vào shell source | Script injection | Treat as data, validate/quote |
| Cho package/plugin tải bản “latest” khi release | Supply-chain drift | Pinned dependencies, integrity |
| Tag third-party action thay full SHA mà không review | Code provider có thể đổi | Pin reviewed exact revision |
| Tin Git tag bất kỳ là protected source | Unreviewed commit vào release | Protected tag/ref policy |
| Release từ branch main động mà không pin commit | TOCTOU giữa tests và upload | Immutable candidate hash |
| Một actor được tự sửa workflow, approve, ký và upload | No segregation of duty | Dual control/audit/protected policy |
| Thêm `environment: production` rồi coi đã có reviewers | False security control | Configure CI host protections |
| workflow_dispatch có `track=prod` là authorized | User input không là quyền | Validate user/ref/approval |
| OIDC trust chỉ kiểm repo name | Branch/workflow khác mượn quyền | Exact issuer/aud/sub/ref/env restrictions |
| Dùng OIDC token như bằng chứng tests pass | Identity ≠ QA | Independent hard gates |
| Long-lived service account JSON có quyền owner | Rộng và khó rotate | Scoped short-lived credential/broker |
| Cache chứa keychain/keystore | Secrets tồn tại ngoài job | No secret cache |
| Cache PR ghi được release key | Poisoning | Trust-domain cache isolation |
| Artifact storage cho PR overwrite production alias | Publish binary giả | Immutable digest-based storage |
| Publish bằng tên `latest.aab`/`latest.ipa` | Không gắn đúng candidate | Verified artifact ID + hash |
| Hash tham chiếu nằm trong file PR tự tạo | Attacker thay cả hash | Trusted/signed provenance |
| Ghi `testsPassed: true` trong JSON unsigned | Fake evidence | Verify against trusted CI result |
| Thấy `BUILD SUCCESSFUL` là đủ test | Tests có thể không chạy | Required case count/results |
| Test parser fail nhưng job fail-open | Thiếu bằng chứng vẫn publish | UNKNOWN blocks hard gate |
| Bỏ qua skipped tests | Critical suites bị vô hiệu | Enforce test contract |
| Security/privacy scanner bị downtime thì bỏ qua | Gate bị tắt ngầm | Block or scoped approved response |
| Dùng Android Debug signing cho Production | Sai app identity/security | Release signing policy |
| Nhầm Play upload key với app signing key | Rotation/upgrade confusion | Document Play signing contract |
| Play service account có mọi app permissions | Blast radius lớn | App-specific role/broker |
| Internal upload quyền được dùng cho Production | Track escalation | Channel binding |
| iOS `-allowProvisioningUpdates` để sửa mọi lỗi | Portal mutation/credential abuse | Controlled signing change |
| iOS extension ký sai nhưng app chính ký đúng | Archive invalid/broken feature | Check every embedded product |
| Thay Bundle ID để hết signing error | Tạo app khác, mất upgrade continuity | Fix correct profiles/capabilities |
| Commit `.p12` hoặc password | Key theft | Secret store/ephemeral keychain |
| Dùng Store upload success là “released” | Bỏ processing/review/rollout | Explicit state model |
| Không lưu dSYM hoặc exact build metadata | Crash không symbolicate chuẩn | UUID-matched symbols/provenance |
| Sign lại IPA nhưng giữ approval hash cũ | Final binary khác bản được duyệt | Verify authorized transform/final hash |
| Chỉ duyệt Git commit, không duyệt channel | Có thể đổi sang production | Approval scope target |
| Approval không có expiry/single use trong policy cần | Replay sau thay đổi | Scoped, auditable approvals |
| Dùng số test pass làm “điểm bảo mật” | 99% pass vẫn có leak | Hard invariants |
| Thêm new SDK không xem quyền/privacy | Unapproved data collection | Runtime data-use audit |
| Một canary nhỏ có 0 crash nên mở 100% | Thiếu coverage và observation | Cohort/time/stop gates |
| So raw failures khi sample sizes khác | Kết luận sai | Rate + matched cohorts |
| Pause rollout rồi tuyên bố đã rollback | App lỗi đã cài vẫn tồn tại | Hotfix/kill-switch/monitoring |
| Xóa local offline drafts để “dọn migration” | Mất dữ liệu | Preserve/reconcile |
| Emergency hotfix bỏ object-level auth tests | Security regression | Essential hard gates retained |
| Incident responder xóa audit logs | Mất bằng chứng | Restricted immutable incident evidence |
| Không test deny cases của OIDC/RBAC | Misconfiguration không phát hiện | Negative authorization tests |
| Không có owner của signing/profile/keys | Rotation/expiry failure | Named ownership + runbooks |
| Thay permissions sau audit mà không retest | Store/device regressions | Trigger release gate recalculation |
| Đồng nhất Mobile app release với backend rollback | Migration/API compatibility bị quên | Multi-version backend support |
| Chỉ bảo vệ source branch, không bảo vệ workflow files | Policy bypass | CODEOWNERS/branch and environment controls |
| Tin Admin bypass không cần audit | Không có independent checks | Governance change tracking |
| Coi mọi code của nhân viên nội bộ là đáng tin tuyệt đối | Insider/supply-chain risk | Least privilege for all sources |

### 16.1. Ba cấp phòng thủ không nên trộn

**Nguồn code:** ai sửa được source, scripts, dependency/CI configuration? Controls: review, protected refs, pinning, static code/policy scans.

**Quyền thực thi:** mã chạy ở đâu và có credentials/network nào? Controls: sandboxed validation, ephemeral signing runner, OIDC/IAM/service scopes, separated environments.

**Điều kiện kết quả:** artifact cụ thể đã đạt gate và được duyệt chưa? Controls: required tests/evidence, final binary digest, signing/provenance verification, approved channel/rollout.

Kiểm tốt tầng này **không bù được** tầng khác. Một PR được review kỹ nhưng chạy trên runner đã nhiễm malware vẫn có rủi ro; một pipeline cô lập tốt nhưng publish nhầm hash vẫn sai.

### 16.2. Quyền production không chỉ là biến môi trường

Một nhóm bảo vệ `PROD_TOKEN` nhưng để job validation có IAM role qua instance metadata hoặc mạng nội bộ tới signing server **không cần auth** vẫn có rủi ro. Inventory quyền phải bao gồm:

```text
CI token scopes
Repository/organization role
Environment reviewers/protection policy
Runner OS accounts and keychain
Cloud IAM and metadata credential access
Network connectivity / secret broker trust
Signing service / HSM allowed operations
Artifact read/write/overwrite permissions
Store API account/app/track roles
Audit/rotation/recovery procedures
```

Không thể kiểm soát bằng cách chỉ tìm từ `secrets.` trong workflow YAML.

### 16.3. “Không để signing key trên runner” vẫn cần chính sách trusted build

Remote signer/HSM giảm nguy cơ key bị copy trực tiếp nhưng vẫn có nguy cơ **signing oracle**: job không tin cậy gửi một binary độc hại và signer ký nếu service không xác minh candidate. Signer/broker nên enforce **allowed workload identity, approved artifact digest, app/package identity, signing operation scope và audit** theo cơ chế có thể triển khai.

### 16.4. Tại sao cần kiểm final artifact sau export?

Trên iOS, archive và export là những giai đoạn khác nhau; export/signing có thể thay binary/package bytes và phương thức phân phối. Trên Android, AAB upload có thể dẫn đến APK artifacts do store tạo theo thiết bị. Kiểm hash phải ràng buộc **artifact/operation được publish và identity store tương ứng**, không chỉ một intermediate file từ job compile.

### 16.5. Đánh đổi tốc độ, chi phí và quyền phát hành

Nhiều lanes test song song có thể tiết kiệm thời gian nhưng tăng runner cost. Có thể:

- Chạy các tests thuần/nhanh trước khi dùng macOS device pool.
- Cache dependencies theo trust boundary, tránh secrets.
- Chạy physical-device matrix theo rủi ro và release stage.
- Dùng signed/prebuilt candidates để test thêm mà không cấp store API key cho test jobs.
- Rút ngắn **thời gian chờ thông tin/triage**, không bỏ phê duyệt bắt buộc.

Không tối ưu CI bằng cách xóa test khó hay bỏ gate security. **Giá thành của phát hành sai** có thể lớn hơn nhiều phút build được tiết kiệm.

## 17. Runbook cho sự cố phát hành và quyền pipeline

### 17.1. Runbook A — Untrusted PR chạm tới release secret

**Dấu hiệu:** job nhận PR có evidence đã truy cập signing key, store token hoặc OIDC credential mà policy không cho phép.

```text
Incident: CI-SEC-101 (fictional)
Observed:
  untrusted job executed Gradle build script with access to a privileged
  runner credential or unexpectedly received a production token.

Immediate actions:
  stop affected job/runner within incident scope;
  preserve restricted logs and relevant artifact metadata;
  revoke/rotate potentially exposed credentials;
  block release pipeline until trust boundary is revalidated.

Investigate:
  workflow event and ref;
  GITHUB_TOKEN scopes and environment secrets;
  runner OS identity, keychain, metadata service, network reachability;
  third-party actions/build scripts;
  repo policy and artifact storage writes.

Exit criteria:
  unauthorized paths denied in negative tests;
  new runner/credentials verified;
  source and final released artifacts audited.
```

**Không chỉ sửa masking log hoặc xóa một biến môi trường** nếu token có thể bị truy cập qua runner metadata/keychain. Khóa đã có nguy cơ lộ phải xử lý theo **rotation/revocation policies**; giữ evidence đúng quyền và không chia sẻ public.

### 17.2. Runbook B — Production upload dùng sai artifact

**Dấu hiệu:** published IPA/AAB hash khác hash được phê duyệt, hoặc test commit và publish commit không khớp.

1. **Pause rollout/đóng upload job** theo quyền được phép.
2. Kiểm storage version, producer run, source SHA, final hash và signing metadata.
3. Không dùng lại alias “latest” trong quá trình điều tra.
4. Xác minh có người dùng đã cài bản khác mong muốn hay chưa.
5. Không tự re-sign hoặc đổi tên binary để gọi là “đúng”.
6. Chỉ tạo publish action mới với candidate được build/test/duyệt lại phù hợp.
7. Tăng cường immutable storage, artifact subject verification và release approval binding.

Nếu signing identity của bản đã phát hành sai, kiểm khả năng upgrade/recovery và cần phối hợp store, platform, incident owner; không giả có nút “undo” khiến app trên máy tự biến mất.

### 17.3. Runbook C — OIDC broker cấp quyền sai cho workflow

```text
Symptom:
  A job from an unprotected branch can exchange an OIDC token
  for a credential intended only for production releases.

Checks:
  issuer, audience, subject, repository identity,
  ref/tag/environment, workflow identity and token expiry;
  cloud IAM/broker trust policy;
  logs of token exchange and resulting privileged operations.

Mitigation:
  tighten trust policy, revoke issued credentials where possible,
  restrict affected production permissions,
  run denied-case tests on test principals.

Verification:
  good protected release identity ALLOW;
  fork/PR/branch/staging/wrong workflow/wrong audience/expired DENY.
```

Không chỉ đổi name của workflow; **claim thực và broker policy** phải thay đổi. OIDC signed token có thể là hàng thật nhưng vẫn **không được phép** lấy production credential nếu subject không đúng.

### 17.4. Runbook D — App Store Connect/Play publishing credential bị lộ

- Xác minh loại credential: **Android upload key, Play API service account, Apple signing private key, App Store Connect API key** là các tài sản khác nhau.
- Hạn chế/quản lý **revoke/rotate theo cơ chế store và chính sách tổ chức**, không thay nhầm loại key.
- Kiểm audit uploads, track changes, new builds, metadata updates và users/roles.
- Đánh giá app identity và upgrade chain nếu signing key bị ảnh hưởng.
- Kiểm release binary/digests đã được published so với approved records.
- Tạo keys/principals mới **ít quyền hơn**, dùng broker/ephemeral runner nếu khả thi.
- Giữ privacy-safe incident evidence, thông báo theo nghĩa vụ khi áp dụng.

**Không quay lại upload bằng key mới trước khi xác minh candidate**, vì credential rotation không tự khắc phục artifact substitution hoặc code độc hại.

### 17.5. Runbook E — CI test suite bị rút gọn mà vẫn xanh

Một developer thấy suite từ 300 tests giảm còn 18, job exit 0:

1. Kiểm Test action/XCTest plan, Gradle test filters, `only-testing`, feature flags.
2. Kiểm required case manifest/result parser có phát hiện số lượng giảm không.
3. Review source commit thay đổi test configuration và người duyệt.
4. Đánh dấu evidence của candidate hiện tại **INVALID/UNKNOWN**.
5. Khôi phục required test policy, chạy lại trên **chính candidate**.
6. Chỉ tiếp tục khi đủ functional/security/privacy evidence.

**Không dùng cột “green” của CI làm minh chứng nếu số test thực sự đã giảm ngoài chính sách**.

### 17.6. Runbook F — Canary gặp data leak hoặc outbox loss

- Ngay khi xác minh cross-account leak/PII upload/outbox data loss, **pause rollout** và điều tra phân đoạn ảnh hưởng.
- Sử dụng feature flag/server policy để giảm tác động nhưng **không xóa dữ liệu pending**.
- Review app/OS/build/SDK/permission cohort, backend ACK/retry cùng stable operation ID.
- Đối với SDK leak, dừng đường collection thật, không chỉ thay wording privacy notice.
- Chuẩn bị hotfix có đúng signing/provenance/approval và kiểm **bad version → hotfix**.
- Không yêu cầu uninstall app như cách khắc phục mặc định nếu người dùng có offline drafts.
- Giữ audit/consent records theo privacy policy, có người chịu trách nhiệm communication.

### 17.7. Mẫu hậu kiểm release incident

```text
Incident:
  Production IPA hash did not match the approved candidate.

Scope:
  store channel, build numbers, affected OS/device cohort.

Timeline:
  source commit reviewed -> tests -> archive -> export ->
  approval -> upload -> discovery.

Evidence:
  immutable artifact digest, CI run/workflow identity,
  signing and publishing principal, store receipt, approval scope.

Root cause:
  publish job downloaded mutable "latest" artifact alias.

Mitigation:
  pause rollout, secure storage, replace with immutable subject lookup.

Regression:
  exact hash match allows release;
  swapped artifact hash is denied before credentials/side effect.

Owner:
  release/security lead, completion and follow-up dates.
```

Mẫu này không là sự cố có thật. Một runbook tốt có thể dùng **không đụng production secrets** trong môi trường kiểm thử; hành động thực tế cần đúng thẩm quyền và tuân thủ incident policies.

## 18. Checklist 80 điểm để duyệt điều kiện phát hành và quyền pipeline

Checklist dùng cho **candidate, app, kênh và policy version cụ thể**, không tự xác nhận pipeline đang an toàn. Đánh dấu **PASS/FAIL/N/A có lý do** và lưu bằng chứng. Không gộp quyền Android/iOS nếu nền tảng không có cùng mô hình signing. Một số controls phải được thiết lập ở **CI host, cloud IAM, Play Console hoặc App Store Connect**, không chỉ trong repository.

### 18.1. Source, workflow và trigger

1. [ ] Source commit/ref của candidate **đã pin và được review**.
2. [ ] Release ref/tag thuộc phạm vi được bảo vệ, không lấy tag từ actor không tin cậy.
3. [ ] CI workflow definitions và build scripts có owner/review phù hợp.
4. [ ] Required status checks chỉ chấp nhận nguồn producer được tin.
5. [ ] Pull request validation không có production secrets.
6. [ ] Không dùng `pull_request_target` để chạy code head PR với quyền cao.
7. [ ] Không chạy untrusted artifacts từ `workflow_run` trong privileged job.
8. [ ] Inputs từ PR/dispatch/webhook được parse/validate như dữ liệu untrusted.
9. [ ] Third-party actions và build plugins được pin/review theo policy.
10. [ ] Không có source/dependency “latest” trôi nổi trong release build.

### 18.2. Runners, secrets và identity

11. [ ] Validation runner tách biệt khỏi production signing environment.
12. [ ] Self-hosted signing runner không chấp nhận PR code không tin cậy.
13. [ ] Không có signing private keys tồn tại trong PR job/cache.
14. [ ] Production credentials chỉ cấp sau candidate authorization.
15. [ ] CI token permissions được khai tường minh theo job.
16. [ ] OIDC broker nếu có kiểm issuer/audience/subject/ref/env/workflow và expiry.
17. [ ] Đã test denied cases cho OIDC và permission matrix.
18. [ ] Long-lived credentials được tránh/giới hạn và có expiry/rotation plan.
19. [ ] Logs/scripts không in secrets, environment dumps hoặc private keys.
20. [ ] Runner network reach/OS keychain/metadata service được audit, không chỉ GITHUB_TOKEN.

### 18.3. Test và quality hard gates

21. [ ] Unit/domain tests bắt các bất biến quan trọng.
22. [ ] Integration tests kiểm API/DB/outbox/session authorization.
23. [ ] UI/device tests đủ nền tảng/OS theo risk matrix.
24. [ ] In-place upgrade tests giữ dữ liệu cũ và pending work.
25. [ ] Test report ghi **required, passed, skipped, failed** với mẫu số rõ.
26. [ ] Required tests bị skip/filter được phát hiện.
27. [ ] CI kiểm exit code đúng, không fail-open do shell pipeline.
28. [ ] Evidence missing/parser error trả UNKNOWN và chặn hard gate.
29. [ ] Security gates kiểm token leak, cross-account access và signing boundary.
30. [ ] Privacy gates kiểm permission/disclosures và SDK actual data collection.

### 18.4. Build, dependency và artifact lineage

31. [ ] Android release variant và iOS shared scheme/Archive config đúng.
32. [ ] Android package/iOS Bundle IDs khớp app/environment định phát hành.
33. [ ] VersionCode/build number đúng policy và store constraints.
34. [ ] Xcode/AGP/JDK/SDK/toolchain được xác định cho candidate.
35. [ ] Dependency locks và toolchain inputs có provenance.
36. [ ] Cache được tách theo trust/ref/toolchain, không PR poison release cache.
37. [ ] Release artifact lưu theo immutable candidate ID, không `latest`.
38. [ ] Artifact digest được tính/verify ở trusted stage.
39. [ ] Test evidence gắn source và binary đúng candidate.
40. [ ] Provenance/attestation nếu dùng có **trusted builder subject/identity verification**, không chỉ file JSON unsigned.

### 18.5. Android signing và Google Play

41. [ ] Phân biệt rõ Play App Signing upload key và app signing key.
42. [ ] Android upload/signing key được bảo vệ qua secure process.
43. [ ] AAB Release output được kiểm package, version và signing metadata.
44. [ ] Google Play publisher principal chỉ có quyền cần thiết theo app/track khi hỗ trợ.
45. [ ] Staging/internal publisher không được tự upload Production.
46. [ ] AAB hash khớp approved artifact subject trước upload.
47. [ ] Merged release manifest có quyền/components được review.
48. [ ] Android permission/FGS/notification changes có compatibility tests.
49. [ ] Google Play Data safety/permissions disclosures phản ánh data flow khi áp dụng.
50. [ ] Signing key rotation/loss có upgrade continuity và incident SOP.

### 18.6. iOS signing và App Store Connect

51. [ ] iOS Archive action dùng Release config và correct destination.
52. [ ] App và Share Extension có Bundle IDs/Team chính xác.
53. [ ] Provisioning profiles/entitlements hợp lệ từng target.
54. [ ] Signing private key/.p12 không vào Git hay artifact/cache.
55. [ ] Xcode automatic/manual signing có owner/quyền portal đúng.
56. [ ] ExportOptions method phù hợp Xcode/kênh phát hành thực.
57. [ ] Final IPA hash và archive transformation lineage được ghi nhận.
58. [ ] dSYM của app/extension khớp release binary UUID.
59. [ ] App Store Connect credential có scope và rotation policy.
60. [ ] Upload/processing/TestFlight/review/release được theo dõi như các trạng thái riêng.

### 18.7. Approval, policy governance và release record

61. [ ] Approval chỉ từ actor thuộc role/nhóm được ủy quyền.
62. [ ] Approval gắn đúng candidate hash, app/channel và policy version.
63. [ ] Approval không được dùng lại sau artifact/signing/channel change ngoài policy.
64. [ ] Environment protections được cấu hình **trên CI host**, không chỉ tên YAML.
65. [ ] Branch/tag/environment bypass role được kiểm, log và review.
66. [ ] Quyền sửa release policy tách khỏi quyền tự duyệt khi có thể.
67. [ ] Emergency break-glass có scope, expiry, owner, audit và hậu kiểm.
68. [ ] Release job revalidate candidate/actor trước signing/publishing side effect.
69. [ ] CI logs/audit record trả lời ai, khi nào, hash gì, kênh nào, bằng quyền gì.
70. [ ] Store receipt và trạng thái phân phối gắn với đúng candidate.

### 18.8. Rollout và incident readiness

71. [ ] Có canary/staged rollout plan và scope approval cho mỗi bước mở rộng.
72. [ ] Metrics có cohort, tử số, mẫu số và time window rõ.
73. [ ] Có hard blockers về PII/GPS leak, token compromise, mất outbox và cross-account.
74. [ ] Có operational thresholds về crash, pending age, background failure.
75. [ ] Có khả năng pause rollout và owner có quyền thực hiện khi cần.
76. [ ] Hiểu pause không hạ app đã cài; có hotfix/feature mitigation plan.
77. [ ] Backend API/schema tương thích với app cũ và dữ liệu pending.
78. [ ] Có runbook revoke/rotate Android/iOS signing và store API credentials.
79. [ ] Incident evidence/logs có access control, privacy-safe retention và owner.
80. [ ] Đã lưu release closure record: commits, binary hashes, tests, security/privacy approval, signing, store response, rollout decision.

### 18.9. Checklist FAIL thì quyết định thế nào?

Không tự chuyển thành N/A hoặc soft gate để tiến độ không chậm. Với các mục **identity, unauthorized privileges, wrong artifact hash, privacy leak, lost data và required tests UNKNOWN**, giữ candidate ở trạng thái **BLOCKED** và gán owner khắc phục. Nếu một mục thực sự không áp dụng (không có Share Extension), ghi lý do N/A. **Một checklist có 79 PASS và một hard FAIL vẫn không đủ cho Production.**

## 19. Tài liệu tham khảo và cách áp dụng

Đây là **địa chỉ tra cứu**, không phải kết quả tra cứu/bản xác nhận các quy tắc hiện hành cho một sản phẩm thật. GitHub Actions, GitLab CI, Xcode/Gradle, Play Developer API, App Store Connect, SLSA và store policies có thể thay đổi; đối chiếu docs/versions/thông số có hiệu lực khi triển khai.

| Chủ đề | Nguồn |
|---|---|
| GitHub workflow permissions | [GitHub Docs — GITHUB_TOKEN permissions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication) |
| GitHub environment protections | [GitHub Docs — Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) |
| GitHub OIDC federation | [GitHub Docs — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect) |
| GitHub secure action usage | [GitHub Docs — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) |
| GitHub workflow events | [GitHub Docs — Events that trigger workflows](https://docs.github.com/en/actions/reference/events-that-trigger-workflows) |
| GitHub artifact attestations | [GitHub Docs — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) |
| GitHub managing secrets | [GitHub Docs — Using secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions) |
| GitHub hosted runner security | [GitHub Docs — Security hardening](https://docs.github.com/en/actions/reference/security/secure-use) |
| SLSA build provenance | [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/) |
| in-toto attestations | [in-toto — Framework documentation](https://in-toto.io/) |
| OpenID Connect specification | [OpenID Foundation — OpenID Connect](https://openid.net/developers/how-connect-works/) |
| Android app bundles | [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle) |
| Android app signing | [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing) |
| Google Play Developer API | [Google — Android Publisher API](https://developers.google.com/android-publisher) |
| Google Play Data safety | [Google Play Help — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) |
| Xcode schemes/build | [Apple — Xcode documentation](https://developer.apple.com/documentation/xcode) |
| Xcode distribution | [Apple — Distributing your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases) |
| Apple signing identities | [Apple — Certificates, Identifiers & Profiles](https://developer.apple.com/help/account/) |
| App Store Connect API | [Apple — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi) |
| App Store Connect roles | [Apple — App Store Connect Help](https://developer.apple.com/help/app-store-connect/) |
| iOS App Privacy | [Apple — Manage app privacy](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy/) |
| OWASP software/mobile supply-chain security | [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/) |

### 19.1. Quy trình xác minh tài liệu trước khi áp dụng

1. Ghi **CI provider/account plan, repository identity, runner image, Xcode/AGP version, store channel**.
2. Xác nhận controls **protected branch/environment, approver policies, OIDC claims và API scopes** thực sự có trong gói dịch vụ.
3. Viết **threat model cho mã PR và signing workflow**, không chỉ chọn snippet trên mạng.
4. Chạy **negative authorization tests** với principals/test projects được phép, không dùng production credentials thật để thử lỗi.
5. Kiểm **final binary signatures, store roles, staged release semantics** trên kênh test nội bộ.
6. Đánh giá **data/privacy** theo SDK, permissions và policies thực tế tại thời điểm phát hành.
7. Chỉ gắn nhãn PASS khi có **bằng chứng từ hệ thống đã chạy**, không từ lời mô tả trong tài liệu này.

### 19.2. Các giới hạn của code mẫu

Mã `.github/workflows`, shell, Kotlin policy evaluator và artifact manifests trong bài chỉ minh họa nguyên tắc. Các giá trị `macos-15`, `ubuntu-latest`, `actions/checkout@v4`, `SIMULATOR_ID`, `COMMIT_SHA_PLACEHOLDER`, `TEAMID1234`, artifact paths và store methods cần đối chiếu phiên bản và chính sách thật. Một số ví dụ **cố ý dùng `exit 1` để không có khả năng publish ngay khi copy**. Không nhập signing secrets thật vào đoạn mẫu hoặc chạy workflow “unsafe” ngoài môi trường đào tạo được kiểm soát.

## 20. Kết luận

**Kiểm soát điều kiện phát hành và quyền thực thi pipeline** là việc bảo vệ đồng thời **chất lượng binary, danh tính công việc CI và thẩm quyền phân phối**. Với Android/iOS, hard gates phải bao gồm tests gắn với đúng candidate, bảo mật quyền/dữ liệu ngoại tuyến, privacy SDK, ký đúng package/bundle/extension và artifact provenance. Với CI/CD, mọi nguồn mã chưa được duyệt phải ở **validation trust domain ít quyền**; production signing/upload chỉ thực thi trong **protected environment**, bằng danh tính/credential đúng scope, sau khi release approval kiểm đúng final artifact hash và destination channel.

Một Git commit được review, một GITHUB_TOKEN read-only, một OIDC token hợp lệ, một certificate ký đúng hoặc một lệnh upload trả thành công **đều chỉ là một mảnh của bằng chứng**. Không mảnh nào thay tất cả: **code review ≠ authorization; signing ≠ testing; upload ≠ release; pause rollout ≠ rollback app đã cài**. Cần chuỗi bằng chứng có integrity, từ source và build đến phê duyệt, signed artifact, kênh phân phối và giám sát sau phát hành.

**Điểm cần nhớ:** **Chỉ cho phép đúng người và đúng job, trong đúng môi trường, phát hành đúng binary đã được kiểm thử và phê duyệt cho đúng kênh; nếu một điều kiện hoặc bằng chứng hard gate bị thiếu, phải chặn thay vì đoán là đạt.** Đó là nền tảng để CI/CD tăng tốc độ phát hành mà không đánh đổi quyền người dùng, dữ liệu ngoại tuyến, private signing keys hoặc khả năng kiểm toán khi có sự cố.











