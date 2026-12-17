# Lưu hồ sơ artifact, commit, build và thông tin ký của từng release

Một ứng dụng đã qua kiểm thử, được ký và xuất hiện trên cửa hàng vẫn có thể trở thành bài toán khó khi phát sinh sự cố: “Người dùng đang chạy gói nào?”, “Gói đó có đúng được tạo từ commit đã review không?”, “CI run nào đã build?”, “Hash của file được kiểm có trùng file upload?”, “Certificate nào đã ký?”, “Mapping file giải mã crash nằm ở đâu?”, hoặc “Ai phê duyệt rollout và căn cứ vào bằng chứng nào?”. Nếu chỉ giữ tên tệp **app-release.aab**, nhãn **v2.5.0** và một dòng chat “đã đẩy lên store”, đội không thể trả lời chắc chắn.

Bài **“Lưu hồ sơ artifact, commit, build và thông tin ký của từng release”** thuộc chương **Ký và phân phối**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ offline và công việc nền; đánh giá lựa chọn đa nền tảng khi phù hợp. Phạm vi bài là **release traceability, integrity, signing metadata, evidence custody và audit** trên cả Android lẫn iOS, không chỉ hướng dẫn bấm nút xuất bản. Android dùng Gradle/Android Gradle Plugin, Android App Bundle và Google Play App Signing; iOS dùng Xcode archive/export, Apple code signing, App Store Connect/TestFlight và công cụ riêng. Không trộn hai pipeline thành một khi danh tính artifact khác nhau.

Tình huống giả định xuyên suốt là **FieldNotes**, ứng dụng kỹ thuật viên lưu phiếu offline, chụp ảnh, tạo outbox, đồng bộ sau khi có mạng và cho phép nhiều tổ chức/tài khoản. Trong sự cố, team phải xác định một phiên bản có làm mất dữ liệu, lộ ảnh giữa tài khoản hay gửi mutation trùng không; muốn rollback hoặc sửa nóng thì phải biết **chính xác bản build và mã nguồn**. Các ID, số liệu, hash ký hiệu, chứng chỉ và phiên bản trong bài tập đều là **fixtures**, không thuộc dự án thật. Không có lệnh build, ký, upload hoặc kiểm thử nào được thực thi khi viết bài.

**Bất biến:** mỗi release có một identity duy nhất, các artifact được đánh dấu bằng hash thực, commit/build/test/signing/provenance được liên kết **không thể tự thay thế âm thầm**, và hồ sơ phân biệt rõ dữ liệu **observed/verified** với dữ liệu **expected/pending/unknown**. Hồ sơ tốt **không lưu private signing keys hay passwords**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **commit, Git tag, build run, artifact, signing event, upload submission, store processing, rollout và installed application**.
2. Định nghĩa **Release ID**, **Build ID** và **Artifact ID** sao cho không nhập nhằng cùng versionName/versionCode hoặc Marketing Version/build number.
3. Mô hình hóa chuỗi **source → builder → build inputs → candidate → tests → signing → uploaded artifact → store receipt → distribution**.
4. Ghi **full commit SHA**, source repository identity, branch/tag tham chiếu, dirty-tree state và material dependencies.
5. Ghi Gradle/AGP/Kotlin/JDK/Android SDK/NDK và Xcode/Swift/Apple SDK, runner image, build configuration, flags và signing mode liên quan.
6. Tính **SHA-256 của đúng bytes artifact**, phân biệt hash của unsigned/signed AAB, APK, IPA và store-generated packages.
7. Lưu inventory cho **Android AAB/APK, R8 mapping, native symbols, ProGuard metadata, SBOM** với quyền truy cập thích hợp.
8. Lưu inventory cho **iOS .xcarchive, exported .ipa, dSYM, symbol maps khi có**, ExportOptions và entitlement/provisioning metadata.
9. Phân biệt **Android upload key, Google Play app signing key, certificate fingerprints**, cùng phạm vi APK/AAB signing.
10. Phân biệt **Apple Team ID, distribution certificate, provisioning profile UUID/expiry, App ID, entitlements, code signing identity và export method**.
11. Không coi fingerprint certificate là private key và không coi xác minh certificate đơn lẻ là xác minh toàn bộ release.
12. Liên kết test reports với **đúng commit/build/variant**, không tái sử dụng bằng chứng của commit khác.
13. Phân biệt **reproducible builds, attested provenance, SBOM, signature verification và approval**.
14. Thiết kế manifest có trường **expected, observed, verified, source_of_truth và verification timestamp**.
15. Thiết kế CI protected release pipeline có **gates, quyền ký tối thiểu, release ledger append-only và artifact promotion không rebuild ngầm**.
16. Hiểu các **store transformations**: AAB được Play xử lý thành APKs, App Store/TestFlight có phân phối và re-signing/processing riêng.
17. Gắn **Play Console/App Store Connect identifiers, track/phased rollout state, upload receipt, processing status** mà không suy uploaded nghĩa đã published.
18. Lập **approval matrix, role separation, retention, immutable registry, access logs và incident timeline**.
19. Lưu **UTC timestamps, actor identity, reason, evidence links**; phân biệt system time với domain event time.
20. Kiểm **mapping/dSYM đúng build UUID** để phân tích crash sau phát hành, kể cả khi bundle cùng versionName.
21. Xác minh sự khác biệt **tested artifact → signed artifact → uploaded artifact** và quyết định GO/NO-GO.
22. Phát hiện **artifact substitution, signing-key mix-up, stale test result, mutable Git tag, compromised CI/cache, hash mismatch**.
23. Thiết kế quy trình **rollback/stop rollout/hotfix** gắn bằng chứng, không giả rằng cửa hàng cho phép downgrade vô điều kiện.
24. Tạo checklist và ma trận 60 kiểm thử để kiểm completeness/integrity/confidentiality của release records.
25. Giải ba bài FieldNotes độc lập về Android evidence, iOS upload và incident reconstruction, đối chiếu đầy đủ số liệu.

## 2. Những thực thể không được đánh đồng

| Thực thể | Mô tả | Identity quan trọng | Điều **không** thể suy |
|---|---|---|---|
| **Source commit** | Snapshot repository có thể kiểm tra | Repository + full commit SHA | Tag/branch luôn bất biến |
| **Release request** | Ý định phát hành được phê duyệt | Release ID, approver, policy | Binary đã build |
| **CI build run** | Một execution cụ thể | Run ID, attempt, runner, commit, toolchain | Binary được ký đúng |
| **Build artifact** | File bytes tạo bởi builder | Artifact ID, SHA-256, size, type | File đã upload đến store |
| **Signing event** | Dùng signing identity trên bytes | Signing event ID, cert fingerprint, input/output hash | Secret key an toàn/nguồn hợp lệ |
| **Upload submission** | Gửi artifact đến store | Submission ID, uploaded hash, app/bundle/package | Store đã approved/rolled out |
| **Store processing** | Store tiếp nhận, xử lý và phân phối | Store app ID, build/version identifiers, track | Hash installed APK/IPA = upload hash |
| **Deployment/rollout** | Bật phân phối cho đối tượng | Track, region/cohort, percent, timestamps | Mọi user đã cập nhật |
| **Crash symbol files** | R8 mapping, dSYM hoặc native symbols | Related build UUID/hash và artifact lineage | Symbol file đúng nếu tên giống |
| **Approval record** | Chữ ký quyết định vận hành | Actor, role, time, policy evidence | Đã vượt qua test nếu evidence thiếu |

### 2.1. Release không phải chỉ một file

Một release Android có thể có **AAB + mapping + native symbols + privacy/security reports + Play upload receipt**. iOS có thể có **xcarchive + exported IPA + dSYM + export options + App Store Connect build number**. Một release hỗ trợ cả hai nền tảng có **release group** cấp nghiệp vụ và **per-platform releases** khác nhau; Android versionCode không phải iOS CFBundleVersion.

### 2.2. Tên phiên bản chỉ là nhãn

**versionName = 2.5.0** trên Android hay **CFBundleShortVersionString = 2.5.0** trên iOS giúp người dùng nhận diện. Chúng không chứng minh build commit, files hashes hoặc signing identity. Build number/versionCode cần phù hợp quy tắc store nhưng cũng không thay Release ID. Dùng full commit SHA hoặc trusted build provenance để phân biệt bản đã thực sự build.

### 2.3. Hai loại danh tính release

- **Logical release:** tập tính năng và kế hoạch phát hành được quản lý, ví dụ FieldNotes 2.5.
- **Physical release artifact:** một chuỗi bytes cụ thể, ví dụ Android production AAB hash H-A và iOS production IPA hash H-I.

Một logical release có thể gồm nhiều physical builds, hotfix/repackaging hoặc upload attempts. **Không sửa record cũ để giả các attempt là một file duy nhất**.

### 2.4. Thứ gì được ghi mà không tiết lộ secrets?

Được ghi có kiểm soát: **certificate public fingerprint, signing alias định danh, Team ID, profile UUID/expiry, CI signer identity, KMS key version ID**, nếu policy cho phép. Không ghi **private key, keystore blob, password, API token, Apple App Store Connect API private key** hoặc URL ký có credentials trong manifest/report.

## 3. Chuỗi truy xuất và ranh giới tin cậy

~~~mermaid
flowchart TD
    SRC["Git commit + clean source"] --> CI["Trusted builder + exact inputs"]
    CI --> CAND["Candidate artifact / SHA-256"]
    CAND --> TEST["Tests tied to commit and artifact"]
    TEST --> APPROVE["Approval record"]
    APPROVE --> SIGN["Protected signing event"]
    SIGN --> HASH["Final uploaded artifact / SHA-256"]
    HASH --> UPLOAD["Play / App Store Connect submission"]
    UPLOAD --> STORE["Store processing and track assignment"]
    STORE --> USER["Installed distribution (different bytes may exist)"]
    CI --> PROV["Build provenance + SBOM"]
    HASH --> LEDGER["Immutable release ledger"]
    TEST --> LEDGER
    PROV --> LEDGER
    STORE --> LEDGER
    APPROVE --> LEDGER
~~~

### 3.1. Một liên kết không xác minh được làm yếu cả chuỗi

Nếu test kết thúc trên **commit C-81** nhưng signing job build lại từ **C-82**, báo PASS của C-81 không chứng minh C-82. Nếu checksum file ký khác hash file được approve, phải xác minh bước ký/cấu hình thay đổi đúng dự kiến; không tự cập nhật hash mà vẫn giữ approvals cũ. Nếu portal báo upload thành công nhưng không ghi returned build ID, rất khó phân biệt ba upload attempts cùng marketing version.

### 3.2. Dấu mốc hồ sơ ở từng ranh giới

1. **Source input:** repository, full commit, tag/ref, clean tree, dependency locks/checksum policy.
2. **Build:** CI run/attempt/runner identity, toolchain, flags, variant, output paths, exit status.
3. **Quality gate:** exact tested source/artifact, tests executed, reports, risks, approval.
4. **Signing:** intended public signing identity, signing input hash, signed output hash, verification.
5. **Distribution:** uploaded hash, store app/build IDs, track, processing/review state, rollout.
6. **Post-release:** crash symbols identity, monitoring window, regressions, pause/rollback.

### 3.3. Công cụ tính hash không là nơi lưu hồ sơ

Lệnh sha256sum/Get-FileHash tạo digest của file tại thời điểm chạy; **file có thể bị thay sau khi hash**. Registry cần có immutability/content-addressed storage, đồng thời uploader kiểm lại file ngay trước gửi. Hash được nhập thủ công từ chat không đủ tin.

### 3.4. Không có bằng chứng không có nghĩa điều ngược lại đã xảy ra

Missing upload receipt không chứng minh upload thất bại; missing test report không chứng minh tests chưa chạy, nhưng **không có bằng chứng đủ để gọi PASS**. Release ledger dùng trạng thái **UNKNOWN/NOT_VERIFIED**, rồi điều tra từ CI/store authoritative sources thay vì tự đặt TRUE.

## 4. Release ledger: cấu trúc tối thiểu và tính bất biến

Một ledger lưu các entities **Release, Build, Artifact, SigningEvent, TestEvidence, Approval, StoreSubmission, RolloutEvent và Incident**. Có thể triển khai trong artifact registry + signed manifest + issue/approval system, không bắt buộc một database. Quan trọng là **khóa định danh và liên kết**, không phải công cụ chọn.

### 4.1. Mô hình khóa liên kết

~~~text
ReleaseGroup
  id: FIELDNOTES-2.5.0
  business-scope: Android + iOS

PlatformRelease
  id: FN-AND-2.5.0-R1
  platform: Android
  source: repo-id + full-commit-sha
  build: CI-run-unique
  artifact: SHA256(AAB bytes)
  signing: upload-cert-fingerprint
  submission: Play edit/version/track receipt

PlatformRelease
  id: FN-IOS-2.5.0-R1
  platform: iOS
  source: repo-id + full-commit-sha
  build: CI-run-unique
  artifact: SHA256(IPA bytes)
  signing: Apple team + certificate + profile
  submission: AppStoreConnect build-ID
~~~

Đây là **schema ví dụ**, không phải file của FieldNotes thật. Các ID mẫu không chứa secrets. Một ReleaseGroup có thể có các commits khác nhau trên Android/iOS khi hai app không phát hành cùng giờ; mỗi PlatformRelease phải giữ identity riêng.

### 4.2. Những trường bắt buộc

| Nhóm | Trường cần có | Kiểm |
|---|---|---|
| Identity | releaseId, platform, environment, appId/bundleId | Unique và theo format |
| Source | repository ID, full commit SHA, clean state, tag/ref | SCM verification |
| Builder | CI system, run/attempt, runner image, build command | CI provenance |
| Inputs | Gradle/AGP/JDK/SDK hoặc Xcode/Swift/SDK; locks/tool versions | Toolchain report |
| Artifact | artifactId, type, byte count, SHA-256, immutable URI | Hash independent readback |
| Signing | method, public cert fingerprint, signer identity, verification result | Signature tooling |
| Tests | report IDs, tested commit/build/artifact, PASS/FAIL/NOT_RUN | Evidence binding |
| Approval | approver identity, role, policy version, time, decision | Access control |
| Distribution | store submission ID, uploaded artifact hash, track, processing state | Store receipt |
| Operations | release events, monitoring, rollback, dSYM/mapping refs | Readable incident timeline |

### 4.3. Trạng thái field bắt buộc có nguồn

Nên lưu:
- **expected:** một policy/plan nói trước kết quả kỳ vọng.
- **observed:** giá trị do tool/provider trả từ lần chạy thực.
- **verified:** checked independently bằng rule/cryptographic validation.
- **unknown:** chưa thể xác minh, chưa có dữ liệu.
- **not-applicable:** có lý do và scope cụ thể.

Không đặt verified=true chỉ vì expected=productionRelease. Với cert fingerprint, thực hiện verify sau signing, không nhập giá trị kỳ vọng rồi xem là observed.

### 4.4. Append-only, correction events và không overwrite lịch sử

Nếu record sai, thêm sự kiện **CORRECTION** với previousValue/newValue, reason, actor, timestamp và evidence. Một manifest có thể có phiên bản v1, v2, nhưng manifest v1 và artifact bytes không được âm thầm sửa. CI job attempt #2 phải có identity riêng, không thay attempt #1 trong audit trail.

### 4.5. UTC time và nguồn tin cậy

Tất cả event timestamps nên dùng **ISO 8601 UTC** với timezone rõ ràng; lưu CI provider/store event IDs. Clock runner có thể lệch, nên khi dựng timeline phải phân biệt **event source time** và **ledger ingestion time**. Không coi hai events cách nhau 1 giây là ordering tuyệt đối nếu nguồn clock khác nhau và không có causal link.

## 5. Commit, repository và tag: xác thực nguồn đã build

Git commit SHA là định danh của object commit, nhưng phải gắn với **repository identity và trust context**. Nếu dự án dùng submodules, Git LFS, generated files hoặc external dependencies, chỉ giữ commit SHA có thể chưa bao quát mọi input bytes.

### 5.1. Ghi nguồn bằng schema có thể kiểm

~~~yaml
source:
  repositoryId: "company-mobile/fieldnotes-android"
  repositoryUrl: "https://git.example.invalid/company-mobile/fieldnotes-android"
  fullCommitSha: "EXACT_COMMIT_SHA_FROM_CI"
  checkoutRef: "refs/tags/fieldnotes-android-v2.5.0"
  worktreeClean: true
  submodules: "PINNED_IF_USED"
  gitLfsObjects: "VERIFIED_IF_USED"
  branchAtBuild: "release/2.5"
  sourceArchiveSha256: "OPTIONAL_VERIFIED_SOURCE_SNAPSHOT"
  sourceVerification: "REQUIRES_CI_EVIDENCE"
~~~

Giá trị in hoa là placeholders, không phải hashes thật. Nếu repository dùng signed commits/tags, lưu **trạng thái xác minh bằng trust roots được duyệt**, không chỉ chuỗi chữ ký tồn tại. Không dùng submodules/LFS thì ghi N/A với lý do.

### 5.2. Branch và tag có thể di chuyển

Branch HEAD có thể đổi khi merge, annotated tag cũng có thể force-update nếu repository permissions lỏng. Hồ sơ phải gắn **full commit SHA**, và nếu dùng tag thì có thể ghi **tag object ID/signature verification**, protected refs và trạng thái tại release. Nhãn latest/main không phải build identity.

### 5.3. Dirty tree và untracked inputs

Build trên laptop có uncommitted changes hoặc local config có thể tạo artifact không tương ứng commit nào. Release policy thường yêu cầu clean source, fail nếu local modifications/untracked inputs thay output. Secrets có thể được inject ngoài Git hợp lệ, nhưng ghi **input type/identity**, không đưa secret value vào record.

### 5.4. PR merge commit, head commit và release tag

PR validation có thể chạy trên synthetic merge commit, release build trên protected tag hoặc merge commit đã accepted. Không dùng PR head SHA làm bằng chứng cho binary được build từ một merge commit khác. Ghi **actual checkout SHA** của runner và relation tới reviewed PR/tag.

### 5.5. Source archive và partial checkout

Shallow clone/source tarball có thể thiếu Git metadata, submodule hoặc LFS objects. Với source snapshot, ghi verified source archive hash hoặc builder materials; không tự suy hash ZIP/tar bằng Git commit SHA. Provenance phải nêu công thức checkout thật.

### 5.6. Release intent vs observed source

Tạo release intent record trước build, ghi expected commit/version; sau preflight CI bổ sung observed checkout commit. Chỉ đánh SOURCE_VERIFIED khi hai thứ khớp theo policy, không gán verified vì branch có tên release.

## 6. Build identity: từ CI run đến toolchain và variant

Cùng commit có thể build nhiều lần và cho binary khác khi AGP/Xcode, variants, flags, dependency graph hoặc ký khác. Release ledger cần **một invocation cụ thể** chứ không chỉ một nhãn CI xanh.

### 6.1. Build run và attempt ID

~~~text
releaseId:       FN-AND-2.5.0-R1
ciSystem:        APPROVED_CI
pipelineId:      MOBILE-RELEASE
runId:           000817
runAttempt:      1
jobId:           android-production-aab
runnerIdentity:  image-digest-or-ephemeral-builder-id
sourceCommit:    EXACT_FULL_SHA
requestedTask:   :app:bundleProductionRelease
buildVariant:    productionRelease
artifactType:    AAB
buildOutcome:    OBSERVED_STATUS_FROM_CI
~~~

CI retry attempt #2 có record riêng, không ghi đè attempt #1. Task-level retries có thể ảnh hưởng evidence; khi cần, ghi outcome cho từng required task và report ID.

### 6.2. Android toolchain manifest

| Thành phần | Thông tin lưu |
|---|---|
| Gradle Wrapper | Distribution version/SHA-256, wrapper JAR integrity |
| Android Gradle Plugin | Exact approved version |
| Kotlin/Compose compiler | Plugins/compiler versions và options |
| JDK/Java | Daemon JDK vendor/build, toolchain/target |
| Android SDK | compileSdk/targetSdk/minSdk, installed platform/build tools |
| NDK/CMake/ABI | Exact versions/ABIs nếu dùng native |
| Dependencies | Lockfile hashes, dependency verification metadata và graph evidence |
| Build config | Task, flavor/buildType, applicationId, versionCode/versionName |
| CI environment | Image digest, OS/arch, locale/timezone nếu ảnh hưởng output |

Không đoán version mới nhất. Chọn bộ versions theo compatibility matrix của dự án và ghi thực tế trong CI. Khi claim bit-for-bit, phải kiểm clock, paths, compiler flags, signing và các inputs ngầm.

### 6.3. iOS toolchain manifest

| Thành phần | Thông tin lưu |
|---|---|
| Xcode | Version và build number |
| Swift | Compiler version/build và settings |
| Apple SDK | iOS SDK và deployment target |
| Build target | Scheme/configuration, workspace, archive destination |
| Swift Package Manager | Package.resolved/revisions |
| Other dependencies | CocoaPods/other lockfiles nếu dùng |
| Signing/export | Team ID, method, ExportOptions policy |
| CI | macOS version/runner, keychain/signing service |
| App IDs | Bundle ID, marketing version, build number |

Không giả iOS build bằng Gradle khi Android dùng Gradle. Kotlin Multiplatform có thể tạo shared input, nhưng Xcode archive, Apple SDK và signing vẫn thuộc pipeline iOS.

### 6.4. Input parameters phải có nguồn

CI build number/versionCode cần ghi giá trị thực, rule, approvals. Timestamp nếu đi vào binary phải là explicit repeatable input; API endpoint/feature flags lấy từ mutable config cũng phải có digest/version. Không ghi mỗi environment=production như đủ để rebuild.

### 6.5. Gắn tests với đúng build

Test evidence ghi build ID/source SHA, Build record có report references. Nếu tests chạy pre-signing candidate rồi binary được ký, ghi verified relation **candidate input SHA → signed output SHA**. Test trên signed artifact thì ghi final signed SHA đúng variant; không join bằng filename trùng.

### 6.6. Failed build attempts

Giữ FAILED/ABORTED attempts với inputs và redacted logs để forensic. Nhưng khi build fail không có final verified artifact, không được điền fake hash hoặc báo release COMPLETE vì upload reports job xanh.

## 7. Artifact inventory: không chỉ AAB hoặc IPA

Một release cần inventory cho **mọi file có thể truy xuất theo role**. Crash triage đòi mapping/dSYM/native symbols gắn đúng build, còn audit đòi reports và manifest.

### 7.1. Inventory Android

| Artifact | Mục đích | Identity phải ghi |
|---|---|---|
| **AAB** | Upload Google Play | SHA-256, bytes, applicationId, versionCode, upload cert evidence |
| **APK** | QA/sideload/kênh ngoài khi phù hợp | Hash riêng, signing scheme, variant |
| **R8 mapping.txt** | Deobfuscate Java/Kotlin stacktrace | Hash và exact binary/build reference |
| **Native debug symbols** | Symbolicate native crashes | ABI/build IDs, symbols package hash |
| **Manifest snapshot** | Permission/exported/security review | Hash/report cho binary liên quan |
| **SBOM** | Dependency/component inventory | Hash, generator/version, coverage scope |
| **Test/lint reports** | Release gate evidence | Source/build IDs, executed outcomes |
| **Play receipts** | Distribution status | Store IDs, track, upload event/time |

R8 mapping từ build khác dù cùng versionName có thể **giải mã stacktrace sai**. Giữ mapping thuộc đúng minified output, không nối bằng tên thư mục giống nhau.

### 7.2. Inventory iOS

| Artifact | Mục đích | Identity |
|---|---|---|
| **xcarchive** | Xcode archive contents | Archive provenance, build UUIDs, storage identity |
| **Exported IPA** | File upload | SHA-256, byte count, Bundle ID, marketing/build numbers |
| **dSYM bundles** | Symbolicate Apple crash | Mach-O UUIDs, architectures, package hash |
| **ExportOptions.plist** | Export method/options | Hash/config version, signing policy |
| **Certificate/profile metadata** | Signing capability | Team ID, UUID, expiry, public fingerprint |
| **Entitlements snapshot** | Quyền đã ký | Verified actual entitlements |
| **Test xcresult** | Test evidence | Build/source/test plan IDs, report integrity |
| **App Store Connect receipt** | Upload/processing | Provider build ID và state |

Không giả xcarchive chứa mọi dSYM của distributed binary. Khi App Store tạo symbol artifacts, cần kiểm **UUID tương ứng**, không chỉ file name.

### 7.3. Nhiều artifact cùng loại

Android có universal/split APKs, AAB, APK sets; iOS có exports theo App Store, Ad Hoc hoặc methods hợp lệ. Mỗi file có **hash/type/role riêng** và lineage; không gán một generic release hash cho mọi file rồi so bằng nhau.

### 7.4. Artifact record tối thiểu

~~~yaml
artifact:
  id: "ART-FN-AND-R1-AAB"
  parentBuildId: "CI-RUN-817-ATTEMPT-1"
  platform: "android"
  role: "play-upload-aab"
  filename: "fieldnotes-production-release.aab"
  mediaType: "application/octet-stream"
  exactBytes: "MEASURED_INTEGER"
  sha256: "ACTUAL_64_HEX_DIGEST"
  immutableLocation: "ARTIFACT_REGISTRY_OBJECT_ID"
  createdByStep: "protected-package-job"
  verifiedBy: "independent-readback-step"
  verificationStatus: "PENDING_UNTIL_MEASURED"
~~~

Giá trị in hoa là placeholders. Kiểm nonzero bytes, parser/format đúng role, byte count và actual hash trước khi gắn VERIFIED; filename là nhãn, digest thuộc bytes.

### 7.5. Quyền theo loại evidence

AAB/IPA có thể reverse engineer, mapping/dSYM tiết lộ symbols/debug names, xcresult/logcat/screenshots có thể chứa dữ liệu khách, SBOM tiết lộ thư viện. Dùng **RBAC, restricted links và retention** riêng, không public mọi file cùng release.

### 7.6. Kiểm sau sao chép

File upload tới registry có thể incomplete/corrupt. Sau transfer, kiểm destination hash/bytes hoặc content-addressed object verification, rồi mới đánh STORED_VERIFIED. Không trỏ một mutable URL dễ bị ghi đè bởi release sau.

## 8. Hash file và chuỗi hash: đo đúng bytes, đúng thời điểm

### 8.1. Lệnh tham khảo Linux/macOS/Windows

~~~bash
# Run only against actual approved artifact paths.
sha256sum app-production-release.aab
shasum -a 256 FieldNotes-AppStore.ipa

# File byte counts:
wc -c < app-production-release.aab
wc -c < FieldNotes-AppStore.ipa
~~~

~~~powershell
# Windows PowerShell; confirm exact artifact path.
Get-FileHash -LiteralPath ".\app-production-release.aab" -Algorithm SHA256
(Get-Item -LiteralPath ".\app-production-release.aab").Length
~~~

Đây là ví dụ cách đo; bài **không tạo hashes thật**. Lệnh phải chạy sau khi file được tạo xong, lưu tool/runner identity và verified result.

### 8.2. Các thời điểm hash

1. Unsigned/pre-signing candidate khi workflow có.
2. Final signed artifact sau signing/post-processing hợp lệ.
3. Registry object sau copy/download readback.
4. Bytes uploader thực gửi store, so final signed hash.
5. Store-generated distribution packages nếu thu được: hash **mới**.

Signing có thể thay bytes nên hash trước/sau **không nhất thiết giống**. Cần chứng minh signing input/output lineage, intended signer và method.

### 8.3. Hash equality không chứng minh provenance

Hai files cùng SHA-256 chứng minh bytes đồng nhất theo phép đo, **không chứng minh được build từ commit đã duyệt**. Cần source verification, builder identity, tests, signing/key custody và approval.

### 8.4. Mutable registry URL

Một link tên latest-release.aab có thể bị ghi đè. Dùng immutable object versions hoặc content-addressed storage và deny overwrite/delete trong retention. Manifest cũng cần integrity protection, tránh attacker đổi cả artifact và hash rồi xóa dấu vết.

### 8.5. Khi hash mismatch

- Dừng upload/promotion, không sửa manifest cho bằng file mới.
- Kiểm artifact ID, path, type, byte count, CI run/attempt, signing mode.
- Kiểm transfer, object version, compression/encryption wrapper.
- Đối chiếu signing/provenance; giữ cả bản cũ/nghi lỗi để forensic.
- Chọn verified artifact đúng hoặc rebuild/test/reapprove khi cần.
- Ghi incident/correction event, không xóa history.

### 8.6. Không dùng MD5/SHA-1 làm security guarantee mới

MD5/SHA-1 có collision weaknesses. Một số hệ sinh thái còn dùng **SHA-1 certificate fingerprint** để nhận diện tương thích, nhưng integrity checks mới nên ưu tiên SHA-256/SHA-512 kèm signature verification phù hợp. Fingerprint của certificate không phải hash của binary.

## 9. Android signing evidence: upload key khác app signing key

Trong Google Play App Signing, **upload key** do developer dùng để xác thực artifact tải lên; **app signing key** do Google Play quản lý để ký APK phân phối. Hai certificate có thể khác. Với APK ngoài Google Play, developer dùng chính sách ký/phân phối riêng; không gộp mọi channel thành một signing identity.

### 9.1. Metadata theo hai vai trò

~~~yaml
androidSigning:
  packageName: "com.example.fieldnotes"
  versionCode: 20500
  uploadArtifactType: "AAB"
  uploadCertificateSha256: "ACTUAL_PUBLIC_CERT_FINGERPRINT"
  uploadSigningMethod: "APPROVED_AAB_SIGNING_METHOD"
  uploadKeyReference: "KMS_OR_SECURE_SIGNING_KEY_ID_ONLY"
  uploadSignatureVerified: "PENDING_UNTIL_CHECKED"
  googlePlayAppSigning:
    enabled: true
    appSigningCertificateSha256: "ACTUAL_PUBLIC_CERT_FINGERPRINT"
    certificateSource: "PLAY_CONSOLE_VERIFIED_RECORD"
  artifactSha256: "HASH_OF_FINAL_SIGNED_AAB_BYTES"
  signedByJob: "PROTECTED_CI_SIGNING_JOB_ID"
~~~

Các hashes/IDs in hoa là placeholders. **uploadKeyReference không phải private keystore bytes**. Certificate fingerprint là thuộc tính public của certificate, phải giữ nguồn evidence đáng tin và chữ ký được kiểm thực.

### 9.2. Ký AAB và APK khác nhau

- AAB là Android App Bundle thường ký theo cách tương thích **JAR signing** để upload Google Play.
- APK có Android signing schemes (v1/v2/v3/v4 khi áp dụng), sử dụng **apksigner** và tool phù hợp.
- Chọn tool verifier **đúng artifact type**; không gọi một lệnh APK verify là kiểm AAB thành công.
- Supported signing behaviors phụ thuộc Android SDK, kênh phân phối và build tools; xác nhận qua Android official docs tại thời điểm build.

### 9.3. Verification commands, không chứa secrets

~~~bash
# APK signature verification:
apksigner verify --verbose --print-certs fieldnotes-release.apk

# AAB/JAR public signing certificate:
keytool -printcert -jarfile fieldnotes-production-release.aab
jarsigner -verify -verbose -certs fieldnotes-production-release.aab
~~~

Chạy trên đúng files/tools thực, lưu exit code, observed certificate fingerprint và tool version. Nếu artifact unsigned, ghi UNSIGNED, không coi absence of certificate là ký đúng. **Không** đưa keystore passwords vào command-line arguments/logs.

### 9.4. Expected vs observed fingerprint

Ghi expected public cert fingerprint trong release policy; sau ký, chạy verification và ghi **observed fingerprint**. Certificate fingerprint có mặt không tự chứng minh chữ ký binary hợp lệ; phải kiểm signature verification result và trust source. Nếu mismatch, **NO-GO** cho đến khi điều tra signer/key selection.

### 9.5. Upload key rotation

Google Play có quy trình **upload key reset/rotation** theo account eligibility. Nó không đồng nghĩa rotate app signing key. Record old/new fingerprints, approved rotation request, effective build/time, Play acknowledgment, KMS key reference và verification evidence; không log secret. Không tự khẳng định thay upload cert khiến mọi người dùng phải cài lại app.

### 9.6. Distribution APK có thể khác AAB upload

Google Play xử lý AAB thành APKs/splits theo thiết bị rồi ký bằng app signing key. **AAB upload SHA không bằng APK distribution SHA**; đây không tự là tampering. Nếu điều tra APK từ thiết bị, thu file/source provider evidence, APK cert, package/version, split selection và ghi hash **riêng**.

## 10. Google Play receipts: uploaded chưa có nghĩa published

Upload thành công có thể nghĩa cửa hàng **đã nhận request/binary**, sau đó còn xử lý, review, track assignment, rollout và availability. Release record phải giữ **provider IDs và observed states**, không tự gán Published khi upload command exit 0.

### 10.1. Các mốc

| Mốc | Chứng minh | Chưa chứng minh |
|---|---|---|
| Upload response accepted | Store nhận request/bytes | Xử lý/review xong |
| Processing complete | Bundle đã xử lý | Có production rollout |
| Release assigned to track | Bản có track theo store | Mọi user được nhận |
| Rollout status observed | Cohort/region/percent hiện hành | Mọi thiết bị đã update |

### 10.2. Play submission record mẫu

~~~yaml
googlePlaySubmission:
  packageName: "com.example.fieldnotes"
  developerAccountRef: "APPROVED_ACCOUNT_ID"
  uploadArtifactId: "ART-FN-AND-R1-AAB"
  uploadedSha256: "VERIFIED_UPLOAD_BYTES_HASH"
  uploadAttemptId: "PLAY-UPLOAD-ATTEMPT-1"
  editOrTransactionId: "PROVIDER_ID_WHEN_APPLICABLE"
  versionCode: 20500
  releaseTrack: "internal"
  processingStatus: "OBSERVED_FROM_STORE"
  rolloutPercent: "UNKNOWN_UNTIL_STORE_REPORTS"
  submissionEvidence: "RESTRICTED_RECEIPT_REFERENCE"
  lastCheckedUtc: "2026-12-15T07:00:00Z"
~~~

Timestamp và IDs là fixtures. Không tự điền provider IDs chưa được API/Console xác minh. API response asynchronous cần event IDs và follow-up state checks.

### 10.3. Intent/actual track tách nhau

Một release dự kiến internal nhưng upload nhầm production track là sự cố dù bytes đúng. Record **expectedTrack** từ approval và **observedTrack** từ provider; khác nhau phải chặn. Với staged rollout, lưu từng event thay đổi phần trăm cùng actor/time.

### 10.4. VersionCode và rollback

Google Play có policies về version codes, target SDK và rollout thay đổi theo thời điểm. Khi rollback không tự được upload versionCode thấp hơn để downgrade đã cài; có thể pause rollout/hotfix bằng build mới theo policy. Record actual action và store outcome, không giả rollback thành công chỉ vì team nhấn nút.

### 10.5. Biên nhận chứng nhận release

Store API/receipt có app/version/build/track/time IDs là evidence quan trọng; screenshot là phụ. Nếu API timeout, ghi SUBMISSION_UNKNOWN và điều tra, vì upload có thể đã được nhận; không tự upload lần 2 với same versionCode mà bỏ audit.

### 10.6. Nhiều tracks và test cohort

Internal/closed/open/production tracks có luồng riêng. Ghi track, versionCode, test group, rollout history và distribution eligibility. Không dùng PASS test internal của artifact khác để tự chấp thuận production build.

## 11. iOS signing chain: Team, certificate, provisioning profile và entitlements

iOS signing không chỉ có một Apple certificate. Binary được ký theo **Apple Developer team, distribution certificate/private key, Bundle ID/App ID, provisioning profile khi áp dụng, entitlements và export method**. Automatic signing có thể tạo/chọn profile; hồ sơ vẫn phải ghi **observed actual values** khi có thể.

### 11.1. Các identity không thể tráo

| Trường | Ý nghĩa | Không thay |
|---|---|---|
| **Team ID** | Apple Developer team identifier | Certificate fingerprint |
| **Bundle ID** | App identity | App Store Connect build ID |
| **Distribution certificate** | Public cert và private signing key relationship | Provisioning profile |
| **Provisioning profile** | Policy/capability/devices/method khi applicable | Actual signed entitlements |
| **Entitlements** | Capabilities declared by signed code | Backend authorization |
| **Export method** | App Store/Ad Hoc/Enterprise/Development khi hợp lệ | Same binary/signing context |
| **CFBundleVersion** | Build number | Commit SHA |
| **CFBundleShortVersionString** | Marketing version | SHA-256 IPA |

### 11.2. Metadata ký mẫu

~~~yaml
iosSigning:
  bundleId: "com.example.fieldnotes"
  appStoreConnectAppId: "PROVIDER_APP_ID"
  marketingVersion: "2.5.0"
  buildNumber: "205"
  appleTeamId: "APPROVED_TEAM_ID"
  distributionCertificate:
    commonName: "OBSERVED_PUBLIC_CERT_NAME"
    sha256Fingerprint: "ACTUAL_PUBLIC_FINGERPRINT"
    notAfterUtc: "OBSERVED_CERT_EXPIRY"
  provisioningProfile:
    uuid: "ACTUAL_PROFILE_UUID_IF_APPLICABLE"
    profileType: "OBSERVED_EXPORT_TYPE"
    expirationUtc: "OBSERVED_EXPIRATION"
  exportMethod: "APPROVED_METHOD"
  entitlementSnapshotSha256: "ACTUAL_HASH"
  signerVerification: "PENDING_UNTIL_CHECKED"
  signedIpaSha256: "ACTUAL_SIGNED_IPA_HASH"
~~~

Không chứa private key, p12 password, Keychain unlock password hay App Store Connect API private key. Các workflows App Store/automatic signing có khác biệt theo Xcode/account; khi trường không applicable dùng N/A cùng lý do, không tự bịa UUID.

### 11.3. Archive và exported IPA không đồng nhất

Xcode archive chứa app, symbols và metadata; export có thể **đổi signing/provisioning/packaging** theo options. Record archive ID/toolchain/source trước export, ExportOptions policy, actual export job/attempt và **verify IPA sau export**. Đừng assume archive signature/entitlements giống final IPA khi chưa kiểm.

### 11.4. Kiểm signature/entitlements

~~~bash
# macOS examples on a verified extracted app bundle:
codesign --verify --deep --strict --verbose=2 FieldNotes.app
codesign -dv --verbose=4 FieldNotes.app
codesign -d --entitlements :- FieldNotes.app

# Inspect Mach-O and dSYM UUID identity:
dwarfdump --uuid FieldNotes.app/FieldNotes
dwarfdump --uuid FieldNotes.app.dSYM
~~~

Tool commands cần paths thực, macOS/Xcode version và app bundle đúng. Option --deep không thay **nested-code verification và entitlement/cert trust policy** khi có rủi ro; không đưa raw signing credentials ra logs. Khi giải IPA để xem bundle, giải nén an toàn vào bản sao, không mutate signed IPA đã phê duyệt.

### 11.5. Expiry và revocation không có một tác động chung

Certificate/profile hết hạn hoặc bị revoke có thể ảnh hưởng signing/upload/installation theo distribution model. Không tự khẳng định App Store binary đã phân phối lập tức ngừng chạy nếu **upload/distribution certificate** hết hạn; kiểm chính sách chứng chỉ cụ thể. Ghi validity tại thời điểm ký, rotation/revocation events và quyết định security/app distribution.

### 11.6. Entitlement drift ảnh hưởng runtime

Push notifications, App Groups, iCloud, Keychain Access Groups, Associated Domains và Background Modes cần đúng. Một IPA được ký lại với entitlements khác có thể build/upload nhưng fail runtime. Ghi **actual entitlements snapshot** và so expected/observed; profile name đúng chưa đủ.

## 12. App Store Connect/TestFlight: receipt, processing và availability

App Store Connect có app record, Bundle ID, marketing/build numbers, build processing, TestFlight groups và App Store version/review states. Những trạng thái này do Apple quản lý, không được suy từ CI exit code.

### 12.1. Record upload iOS

~~~yaml
appStoreSubmission:
  appStoreConnectAppId: "PROVIDER_APP_ID"
  bundleId: "com.example.fieldnotes"
  marketingVersion: "2.5.0"
  buildNumber: "205"
  uploadedArtifactId: "ART-FN-IOS-R1-IPA"
  uploadedIpaSha256: "VERIFIED_UPLOADED_BYTES_HASH"
  uploadAttemptId: "CI-IOS-UPLOAD-ATTEMPT-1"
  providerBuildId: "APPLE_RETURNED_BUILD_ID"
  processingStatus: "OBSERVED_FROM_APP_STORE_CONNECT"
  testFlightGroups: "RESTRICTED_GROUP_REFERENCE_IF_APPLICABLE"
  appStoreReviewStatus: "OBSERVED_IF_APPLICABLE"
  lastCheckedUtc: "2026-12-15T07:15:00Z"
~~~

Mọi ID in hoa là placeholders; không có receipt thực. **providerBuildId không đồng nhất buildNumber**. Nếu upload CLI thành công mà processing còn chờ, ghi PENDING, không tự approved.

### 12.2. Upload accepted chưa có nghĩa available

TestFlight có processing, compliance/beta review và assignment đến tester groups khi áp dụng. App Store release có review/scheduling/phased rollout. Ghi các events **upload accepted, processed, TestFlight available, App Store approved, released** riêng, với time và source evidence. User chưa nhận update không tự nghĩa upload failed.

### 12.3. Store-side transformations

Apple có thể xử lý/re-sign/thin/slice các gói phân phối theo quy trình cửa hàng. File IPA được cài trên thiết bị không nhất thiết byte-identical với IPA CI upload. Record **upload IPA SHA + provider build ID**; để điều tra thiết bị, thu evidence qua đường hỗ trợ và so cùng artifact type/role.

### 12.4. Symbols và dSYM

Xcode archives/App Store processing có thể tạo/giữ symbol artifacts khác nhau theo toolchain/features. Không mặc định cứ App Store là phải download dSYM hay dSYM trong archive luôn đầy đủ. Kiểm **Mach-O UUIDs** của crash binary với dSYM, ghi symbol package SHA, UUIDs, arch và restricted object ID.

### 12.5. Re-upload attempts và build numbers

Khi IPA upload bị reject, processing fail hoặc team đổi binary, tạo **attempt mới**. Giữ hashes/receipt cũ cho forensic, đừng sửa IPA-1 thành IPA-2 vì cả hai hiển thị version 2.5.0. Kiểm Apple policy hiện hành về reuse/uniqueness của build numbers theo version/channel.

### 12.6. Phased release/rollback

App Store có khả năng pause phased release, phát hotfix theo policy nhưng không cho downgrade tất cả thiết bị tự động. Record store version/build, action, time, actor, affected cohort và monitoring. Xóa một TestFlight build không đồng nghĩa rollback App Store production.

## 13. Key custody và bảo vệ thông tin ký

Release ledger cần **danh tính public và provenance của thao tác ký**, không cần private key. Private key/password thuộc secret manager, KMS/HSM hoặc trusted signing service, **không** thuộc YAML manifest, artifact registry public hay issue ticket.

### 13.1. Những gì có thể lưu

| Nhóm | Ví dụ | Ledger? |
|---|---|---|
| Public certificate identity | SHA-256 cert fingerprint, Apple Team ID | Có, theo policy |
| Opaque signer reference | KMS key ID/version, trusted service identity | Có, restricted |
| Secret material | Private key, p12, Android keystore bytes | **Không** |
| Secret credentials | Keychain password, upload API token | **Không** |
| Execution result | Sign job, verify status, signed digest | Có |
| Capability policy | Allowed app IDs, roles/tracks, expiry | Có, versioned |

Dù certificate public không phải secret, người xem ledger vẫn cần phân quyền. Không publish certificate kèm private key backup hoặc token-bearing URL.

### 13.2. Tách quyền CI

- PR/test jobs: code/test, không có release keys.
- Protected sign jobs: chỉ đọc approved artifact, ký trong allowed context.
- Uploader: token giới hạn app ID/track/action.
- Ledger writer: append events, không thể xóa/sửa lịch sử cũ.
- Auditor: read-only evidence, không thể sign/publish.

Một tài khoản có quyền build, ký, upload và xóa evidence cùng lúc làm tăng blast radius.

### 13.3. Untrusted build scripts và secrets

Gradle plugin, shell scripts, Xcode Run Scripts hay CI workflow đều có thể thực thi code. Không chạy untrusted PR code trong release signing environment. Dùng protected refs, trusted workflows, ephemeral runners, least privilege, approvals và log redaction.

### 13.4. Key rotation không cần key bytes

Ghi old/new public fingerprints, approved ticket/actor, effective build/track/time, provider acknowledgment và signer KMS references. Không lưu keystore trong ticket. Android upload key rotation khác Play app signing key rotation; Apple signing/profile rotation tùy distribution channel.

### 13.5. KMS không tự đảm bảo source được duyệt

Một job compromised vẫn có thể yêu cầu KMS ký malicious artifact nếu permission không có hash/approval constraints. Dùng artifact digest allowlist, approval gates, signer request auditing và trust boundary của CI; verified signature chỉ trả lời **who signed**, không đủ **should it be released?**.

### 13.6. Backup và compromise response

Key recovery rules khác giữa Play upload key, Google Play app signing, Apple certificate/profile. Có runbook, owners, emergency revoke/rotate, recovery provider contacts; ledger giữ event metadata, **không** chứa bản sao private key.

## 14. Reproducibility, provenance, signature và approval là bốn câu hỏi

**Reproducibility:** cùng inputs có sinh cùng bytes? **Provenance:** ai build từ source/materials nào? **Signature:** signer identity nào ký file? **Approval:** người có thẩm quyền đã cho phát bản nào? Không được dùng một điều làm bằng chứng cho tất cả.

### 14.1. Phân biệt

| Evidence | Trả lời | Không chứng minh |
|---|---|---|
| Hash equality | Bytes giống trong phép đo | Source hợp lệ/không malware |
| Signature verification | Signature phù hợp identity được kiểm | Release approval |
| Provenance attestation | Builder tuyên bố source/materials/invocation | Builder không compromised nếu trust root sai |
| Independent rebuild | Reproducible trong scope/conditions đã test | App functional correctness |
| Approval record | Quyết định người có role | Tests PASS nếu reports giả |
| Store receipt | Provider nhận/xử lý trong trạng thái báo | Device package có upload SHA |

### 14.2. Một CI run không chứng minh bitwise reproducibility

Muốn tuyên bố bit-for-bit, chạy **ít nhất hai builds độc lập same inputs**, cùng signing mode nếu so signed bytes, rồi đối chiếu SHA. Gradle build cache HIT hoặc Xcode archive success không đủ. Nếu clock/path/ZIP/signature tạo drift, ghi reason và actual scope.

### 14.3. Tested, signed và uploaded linkage

~~~mermaid
flowchart LR
    SRC["Commit C + materials M"] --> B["Trusted builder R"]
    B --> H1["Candidate digest H1"]
    H1 --> T["Tests bound to H1 / C"]
    T --> A["Approve H1 + signing plan"]
    A --> K["Signer K: H1 to H2"]
    K --> H2["Signed digest H2"]
    H2 --> V["Verify signer and lineage"]
    V --> UP["Uploader sends H2"]
    UP --> REC["Store receipt for H2"]
~~~

Hash H1 có thể khác H2 vì signing. Điều cần chứng minh là **signed H2 được tạo từ approved H1 qua approved signer/method**, và uploader thực gửi H2, không file H3 từ mutable path.

### 14.4. Provenance phải verify

Một YAML từ untrusted job có thể ghi sai commit. Cần trust root, builder identity, protected workflow, attestation verification khi có và policy for source/subject digest. Record provenanceVerifierId, verificationResult, policyVersion, timestamp.

### 14.5. Không giả reproducibility khi chưa đo

Nếu signed artifact khác vì Xcode packaging hoặc APK signing inputs, ghi **REPRODUCIBILITY_NOT_ESTABLISHED** và scope; team có thể dùng provenance/approval để kiểm soát phát hành, nhưng không nên đổi định nghĩa bitwise sau hash mismatch.

### 14.6. Cross-platform release group

Một business release có thể gồm Android và iOS từ commits khác nhau; giữ hai records với artifact/signing/store evidence riêng. Không so SHA AAB và IPA hoặc dùng Android release report làm evidence cho Xcode/iOS.

## 15. SLSA, attestations và SBOM trong release record

**SLSA/in-toto provenance** và **SBOM SPDX/CycloneDX** tăng khả năng audit supply-chain. Chúng không thay tests hoặc việc kiểm chữ ký và phê duyệt.

### 15.1. Provenance fields

- Output subject **artifact digest**.
- Trusted builder identity, run/attempt, workflow source.
- Source repository/commit/materials.
- Build invocation/task/toolchain/dependency inputs.
- Timing và trusted attestations.
- Verification roots/policy/results.

### 15.2. Attestation verification

Verifier phải kiểm **signer/trust root, subject digest, builder identity, source repo/ref và allowed workflow**. Chỉ parse JSON là chưa verify; một attestation có subject SHA khác final AAB/IPA không chứng minh file phát hành.

### 15.3. SBOM inventory và scope

~~~yaml
sbomRecord:
  format: "SPDX_OR_CYCLONEDX"
  generator: "APPROVED_TOOL_VERSION"
  subjectArtifactId: "ART-FN-AND-R1-AAB"
  subjectArtifactSha256: "ACTUAL_DIGEST"
  sbomSha256: "ACTUAL_SBOM_DIGEST"
  dependencyCoverage: "DEFINED_SCOPE"
  licensePolicyResult: "OBSERVED_RESULT"
  vulnerabilityScanId: "SCANNER_REFERENCE"
  verificationStatus: "PENDING_UNTIL_CHECKED"
~~~

SBOM có thể thiếu Gradle plugins, native libs, Swift packages hoặc generated dependencies; phải ghi coverage scope. SBOM không chứng minh zero vulnerabilities hoặc bitwise reproducibility.

### 15.4. Incident dùng inventory

Khi có CVE/compromised library, tra artifact→SBOM→dependency version→release cohorts, đưa ra update/pause actions. Không sửa SBOM của binary đã ship cho giống dependency version mới; phải giữ snapshot gốc.

### 15.5. Không rò secrets qua provenance

Không đưa signing passwords, API tokens, raw customer data hoặc private URLs chứa credentials. Dùng opaque references và allowlisted fields; provenance có thể được chia sẻ rộng hơn logs.

### 15.6. Attestation service lỗi

Nếu policy yêu cầu attestation, service unavailable phải ghi **BLOCKED_ATTESTATION** và dừng publish. Không tạo JSON với verified=true mà chưa có verifier. Exception phải có actor, reason, compensating controls và expiry.

## 16. Protected CI: tạo, kiểm, ký, tải lên và ghi event

Pipeline nên append evidence **ngay sau mỗi bước** và kiểm source/build/artifact identity trước khi chuyển tiếp.

### 16.1. DAG

~~~mermaid
flowchart TD
    S0["Verify source + toolchain"] --> S1["Build candidate digest H1"]
    S1 --> S2["Tests/scan tied to H1"]
    S2 --> G{"Mandatory gates PASS?"}
    G -- "No" --> BLOCK["Block + record failure"]
    G -- "Yes" --> APR["Approved H1 + signing plan"]
    APR --> SG["Protected signing H1 to H2"]
    SG --> VERIFY["Verify signature + final H2"]
    VERIFY --> UP["Upload exact H2"]
    UP --> STORE["Read provider receipt and processing"]
    STORE --> ROLLOUT["Track/cohort rollout and monitoring"]
    APR --> LEDGER["Append-only release ledger"]
    VERIFY --> LEDGER
    STORE --> LEDGER
    ROLLOUT --> LEDGER
~~~

### 16.2. Gates từng stage

| Stage | Input | Output evidence | Block khi |
|---|---|---|---|
| Preflight | Protected SHA/toolchain | Verified checkout/run | Wrong/dirty source |
| Build | Approved inputs | Candidate SHA H1 | Wrong variant/build fail |
| Test | H1/C | Executed reports, risk findings | P0/missing mandatory suites |
| Approval | Verified test reports | Signed approval identity | Unauthorized/stale evidence |
| Signing | H1 + restricted signer | Signed H2 + cert verification | Wrong key/entitlement |
| Upload | Verified H2 + allowed track | Store provider receipt | Wrong app/track/hash |
| Rollout | Approved processed build | Cohort/percent events | Error threshold exceeded |

### 16.3. Upload đúng artifact

Uploader đọc **immutable object ID/digest**, kiểm lại SHA ngay trước gửi. Không chọn file bằng glob broad hoặc rebuild ngầm sau approval. Nếu upload API timeout sau provider nhận file, dùng uploadAttemptId/provider operation query để biết state; không tự retry làm duplicate submission.

### 16.4. Mỗi event có điều kiện hoàn tất

SIGNED chỉ append sau signature verify+hash; SUBMITTED chỉ khi có provider evidence hoặc PENDING khi kết quả ambiguous; RELEASED chỉ khi store state/track báo đúng. CI retry dùng idempotency key, không ghi đè event attempt trước.

### 16.5. Protected secrets

Untrusted PR/tests không có production signing/upload tokens. Jobs ký/upload chạy trên trusted runner/workflow, least privilege, short-lived tokens khi có, audited access. CI reports không chứa private key/password hoặc raw confidential inputs.

### 16.6. Two-person approval

Với high-risk production, approver release khác người tạo signing request khi policy yêu cầu; một approval message trong chat không đủ nếu chưa xác thực actor/role/time/artifact SHA. Ghi policyVersion và immutable approval artifact.

## 17. Artifact registry, immutability, retention và khôi phục

Artifact registry là nơi giữ **bytes thật được build/ký**, còn ledger liên kết bytes với metadata. Hai thành phần phải có integrity protection độc lập; nếu cùng một actor có quyền đổi cả hai, hash ghi trong ledger không đủ để chống artifact substitution.

### 17.1. Content-addressed storage

Một cách đặt identity: dùng **SHA-256** làm phần của object key, đồng thời lưu byte count và artifact role. Ví dụ registry có các object IDs:
- android/aab/sha256/H-ANDROID-UPLOAD;
- ios/ipa/sha256/H-IOS-UPLOAD;
- android/mapping/sha256/H-MAPPING;
- ios/dsym/sha256/H-DSYM.

Các H-* là ký hiệu, không phải hash có thể kiểm. Đừng dùng đường dẫn chỉ có latest.aab hoặc production.ipa dễ ghi đè làm nguồn chân lý.

### 17.2. Bảo vệ trước sửa/xóa

- Bucket immutability/object versioning/WORM theo policy.
- Deny overwrite trong retention window.
- Restrict delete quyền độc lập với upload.
- Verify destination object digest sau transfer.
- Append-only audit log với actor và time.
- Encryption at rest/in transit và quản lý access tokens.
- Periodic integrity readback và disaster recovery drills.

Immutability có thể do object lock, retention legal hold hoặc registry controls; chọn dựa trên cloud/provider và yêu cầu pháp lý, không giả mọi platform có cùng APIs.

### 17.3. Phân loại retention

| Evidence | Vì sao giữ | Lưu ý |
|---|---|---|
| Final signed AAB/IPA | Verify lại upload và build lineage | Restricted immutable |
| Mapping/dSYM/native symbols | Crash decoding sau vài tháng/năm | Exact binary UUID/variant |
| CI logs/test reports | Audit release gates/diagnostics | Redact PII/tokens, TTL |
| Provenance/SBOM/approvals | Supply-chain và incident response | Retention theo business/legal policy |
| Store receipts/rollout events | Reconstruct distribution | API state và timestamps |
| Failed upload/build attempts | Điều tra compromise/retry anomalies | Có thể giới hạn retention theo sensitivity |

Không ấn định retention 90 ngày/7 năm cho mọi tổ chức. Policy cần cân đối quyền riêng tư, audit, retention pháp lý, support window và khả năng revoke/delete; dữ liệu người dùng trong screenshot phải được giảm từ nguồn thay vì chỉ mã hóa lâu dài.

### 17.4. Khi artifact mất

Nếu AAB/IPA cuối không còn và chỉ còn SHA, không thể khôi phục nguyên bytes từ hash. Có thể rebuild **nếu source/materials/toolchain còn** và verify equivalence, nhưng không tự coi artifact rebuild là bản đã upload. Record LOST_ARTIFACT và incident, thử backup restore theo policy, không tạo object giả gắn SHA cũ.

### 17.5. Chống stale links

CI job artifacts thường có TTL ngắn. Ledger nên tham chiếu **immutable archive object** được copy vào release registry, kèm provider object version, checksum và expected access. Định kỳ test link/readback nhưng không public signed artifacts vì tiện.

### 17.6. Access logging

Đọc/tải dSYM, R8 mapping hoặc release approval evidence có thể cần audit; actor tải artifact bất thường sau giờ làm là tín hiệu điều tra. Đừng lưu raw user IP/device identifiers lâu hơn policy cho phép, và đừng lẫn access log với provenance build.

## 18. Release state machine và approval policy

Cần trạng thái đủ biểu đạt chờ kiểm, lỗi kỹ thuật, yêu cầu ký, store processing và rollback. Một enum duy nhất SUCCESS/FAIL che nhiều vấn đề; có thể dùng **event log + derived current status**.

### 18.1. Trạng thái tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> BUILDING: source approved
    BUILDING --> CANDIDATE: artifact stored/verified
    BUILDING --> BLOCKED: build failed
    CANDIDATE --> TESTED: required gates pass
    CANDIDATE --> BLOCKED: test failure
    TESTED --> APPROVED: authorized decision
    APPROVED --> SIGNED: signer verify
    SIGNED --> SUBMITTED: provider accepts
    SUBMITTED --> PROCESSING: store processing
    PROCESSING --> READY: store ready
    PROCESSING --> BLOCKED: rejected
    READY --> ROLLING_OUT: authorized activation
    ROLLING_OUT --> RELEASED: rollout declared
    ROLLING_OUT --> PAUSED: incident/owner action
    RELEASED --> PAUSED: incident/owner action
    PAUSED --> SUPERSEDED: replacement released
    BLOCKED --> SUPERSEDED: replacement run
~~~

Đây là **state diagram minh họa**, không là chính sách cụ thể của Play/App Store. ROLLED_OUT/RELEASED là **định nghĩa nội bộ**, cần gắn observed provider state/cohort; không tự suy mọi user đã cài khi state RELEASED.

### 18.2. Immutable transitions

Mỗi transition cần:
- Event ID, release/platform ID và previous/current derived state;
- actor identity, role, timestamp UTC;
- expected artifactId/source/build/signing context;
- policy version và explicit reason;
- provider/execution evidence reference;
- result and idempotency key.

Nếu một transition bị từ chối, ghi DENIED event kèm lý do; không update current state rồi giấu attempt.

### 18.3. Ai có thể duyệt gì?

| Vai trò | Quyền bình thường | Không nên đồng thời có |
|---|---|---|
| Developer | Author PR, request build | Publish production unreviewed |
| Build CI | Build/test/store candidate | Privileged signer secret access |
| QA/security | Verify tests/security/lineage | Xóa evidence sau review |
| Release manager | Approve track/rollout | Sửa signed bytes |
| Signing service | Ký approved hash | Tự đổi approved commit |
| Store uploader | Gửi artifact approved | Thay track/binary ngoài policy |
| Auditor | Read records, attest evidence | Override production gates |

Separation of duties tùy kích thước team, nhưng các quyền phá hủy/đè audit phải luôn hạn chế. Ký bằng key hợp lệ chưa có nghĩa actor được phép phát hành bản đó.

### 18.4. Approval phải khóa đúng artifact

Approval cho **releaseId + platform + source SHA + candidate artifact SHA + signing identity + target store/track + policy version**. Nếu một mục thay, approval có thể cần invalidation hoặc explicit reapproval theo policy. Không phê duyệt versionName 2.5.0 một lần rồi tự coi mọi rebuilt binary cùng tên được duyệt.

### 18.5. Exceptions có thời hạn

Khi service kiểm dSYM/SBOM bị lỗi, exception có thể được xem xét với owner, risk, compensating evidence, expiry và policy sign-off. **P0 cross-tenant leak, key compromise, wrong artifact source hoặc signature mismatch** thường là NO-GO, không thể giải bằng một comment trong CI log.

### 18.6. Provider status có thể asynchronous

Release state machine cần tách **pending/observed** khỏi final. Store API timeout không biến mọi thứ thành FAILED; query bằng submission/provider ID, tránh duplicate uploads. Nếu provider ngoài tầm kiểm soát, ghi UNKNOWN và không tự đẩy trạng thái RELEASED.

## 19. Rollout, cohort, track và rollback event log

Release records không kết thúc khi upload. Một người dùng có thể thuộc internal tester, closed beta, TestFlight, country-specific rollout, production fraction hoặc chưa cập nhật. Store state và telemetry phải được gắn **platform + artifact/provider build ID + cohort/time**.

### 19.1. Sample rollout journal

~~~text
T0  Release FN-AND-2.5.0-R1 approved: track=production, max=5%.
T1  Play processing ready; provider build ID recorded.
T2  Rollout started 1%; actor ReleaseMgr-1, policy P-42.
T3  Crash/ANR/offline-outbox metrics reviewed.
T4  Rollout raised to 5% after explicit approval.
T5  Regression observed; PAUSE event with evidence.
T6  Hotfix build FN-AND-2.5.1-R1 approved separately.
T7  Hotfix released; old release marked SUPERSEDED.
~~~

Các mốc T0–T7 chỉ minh họa, **không có thời gian thật hoặc API actions đã chạy**. Một số store workflows hỗ trợ phased/staged rollout ở những mức khác nhau; không cứng hóa các phần trăm khi policy/provider thay đổi.

### 19.2. Release và installed base khác nhau

Một track được publish không có nghĩa 100% người dùng đã cập nhật. User có thể offline, thiết bị không tương thích hoặc Play/App Store phân phối chậm. Telemetry cần versionCode/CFBundleVersion, appId, platform và build identity được phép; tránh gửi device/user identifiers vượt privacy policy.

### 19.3. Monitoring signals

FieldNotes theo dõi:
- Crash/ANR và app startup failures theo build;
- Room migration failures/data loss alarms;
- Outbox retry/backlog và double mutation;
- Login errors, 401/403 spikes, cross-tenant incident;
- Upload/attachment import failures;
- Store processing/review status và rollout distribution.

Không log nội dung phiếu, ảnh hoặc access token vào analytics chỉ để xác định release. Build identifiers là enough cho phần lớn release attribution.

### 19.4. Rollback không phải git revert

Git revert tạo source commit mới, nhưng binary đã phát hành vẫn trên thiết bị. Rollback thực tế có thể là **pause rollout, disable feature flag server-side, hotfix với build number tăng, store-level withdrawal** theo kênh và policy. Ghi **operation thực đã thực hiện và provider outcome**, không gọi một ticket “Rollback done” khi chỉ tạo PR revert.

### 19.5. Phân biệt track changes và binary changes

Chuyển cùng artifact từ internal sang production có thể là promotion event mà **không rebuild**. Nếu CI build lại từ same commit và tạo SHA khác, đó là **artifact mới**, cần record/linkage và tests/signing policy tương ứng. Không dùng cùng artifactId cho bytes khác.

### 19.6. Incident sau release

Khi phát hiện P0, tạo incident ID gắn release, impacted cohorts, time first seen, actions/owners và link tới artifact/test/signing evidence. Record thông tin đã xác minh, phân biệt suspicion và confirmed root cause. Không xóa các event rollout trước để lịch sử “trông sạch”.

## 20. Crash symbolication: dSYM/R8 mapping là bằng chứng build

Crash reports rất khó điều tra nếu mapping hoặc dSYM không đúng binary. Không chỉ archive “một file mapping” mà phải giữ **identity của symbols theo build** và kiểm khả năng decode.

### 20.1. Android R8 mapping và native symbols

Nếu production build có minification, R8 mapping giúp chuyển obfuscated stack traces về symbols. Mapping file thuộc **đúng AGP/R8 rules/output build**; một build mới cùng versionName có thể tạo mapping khác. Native .so symbols phải khớp ABI/build ID; không gắn chỉ bằng filename .so.

### 20.2. iOS dSYM UUID matching

Mach-O binary chứa UUID(s) theo architecture; dSYM tương ứng phải match. Dùng dwarfdump --uuid cho binary và dSYM trên macOS, so **UUIDs actual** và crash image UUID. File dSYM cùng tên không là bằng chứng match.

### 20.3. Symbol evidence record

~~~yaml
symbols:
  platform: "ios"
  parentRelease: "FN-IOS-2.5.0-R1"
  parentArtifactId: "ART-FN-IOS-R1-IPA"
  objectId: "RESTRICTED_DSYM_PACKAGE_ID"
  archiveSha256: "ACTUAL_SHA256"
  binaryUuids: "OBSERVED_MACHO_UUID_SET"
  dsymUuids: "OBSERVED_DSYM_UUID_SET"
  matchVerified: "PENDING_UNTIL_COMPARED"
  retentionPolicy: "COMPANY_DEBUG_SYMBOL_POLICY"
~~~

Với Android record fields tương tự, thay Mach-O UUID bằng mapping/dex/native identifiers đúng ecosystem. Không đưa source map hoặc R8 mapping đến public issue nếu có internal names/sensitive information.

### 20.4. Diagnostic drill

Ít nhất định kỳ lấy một **synthetic test crash** theo bản internal/QA, symbolicate bằng archived mapping/dSYM và xác nhận stacktrace có ý nghĩa. Đây là test khả năng hồi cứu, không phải mời chạy crash trên người dùng thật. Nếu mapping không khớp, đó là incident quản trị evidence cần sửa trước khi không còn artifacts.

### 20.5. Dữ liệu crash vẫn có yếu tố riêng tư

Crash logs có thể chứa URLs, account identifiers, file paths, stack local values. Hãy áp redaction, role-based access, retention và consent theo policy; release ledger chỉ giữ **reference/status**, không sao chép toàn bộ crash payload vào manifest public.

### 20.6. Khi release bị thay bởi hotfix

Hotfix có build number/hash mới, nên cần mapping/dSYM **mới**. Không reuse symbol files từ release trước chỉ vì patch chạm ít dòng code. Một release group có thể chứa multiple build-specific symbol sets nhưng không gộp identity.

## 21. Audit, RBAC, retention và quyền riêng tư

Release ledger là **hệ thống bằng chứng**, cần integrity, availability và confidentiality. Không chỉ là bảng tính có thể sửa rồi không ai nhận ra.

### 21.1. Bảo vệ theo lớp

- **Authentication:** actor/CI workload identity được duyệt.
- **Authorization:** quyền đọc metadata khác quyền tải AAB/IPA/mapping/dSYM/logs.
- **Immutability:** không overwrite artifact/event trong retention.
- **Auditability:** mọi write/approval/delete/permission change có actor/time/reason.
- **Availability:** backup/restore, không phụ thuộc link CI ephemeral.
- **Confidentiality:** encryption, restricted URLs, secrets scanning.
- **Completeness:** evidence required có status, không bỏ qua khi unavailable.

### 21.2. Phân quyền

| Actor | Metadata | Artifact | Signing | Ledger |
|---|---|---|---|---|
| Developer | Read team scope | Test build only | Không | Request |
| Build CI | Write build evidence | Write candidate | Không production key | Append build |
| Protected signer | Read approved hash | Read candidate/write signed | Approved only | Append sign |
| Release manager | Approve | Read verified | Không lấy private key | Approve/rollout |
| Security/auditor | Restricted read | Restricted read | Review public identity | Append findings |
| Untrusted PR | Minimal | Isolated ephemeral | **Không** | **Không** |

Không trao đồng thời cho một actor quyền **đổi binary + sửa hash + phê duyệt + xóa audit**. Nếu team nhỏ, dùng protected workflows và independent reviewer.

### 21.3. Retention và data minimization

Hồ sơ release có thể cần lưu nhiều năm theo support/legal policy, nhưng screenshots/HTTP logs chứa PII có TTL khác. Lưu IDs/hashes/references thay raw note/ảnh. Khi phải redact dữ liệu theo policy, dùng correction/retention event có audit, không âm thầm phá integrity chain.

### 21.4. Access logs và URL nhạy cảm

Không ghi token vào artifact URL, không public signed download links dài hạn. Audit access có thể chứa IP/user metadata, nên cần quyền xem/retention phù hợp.

### 21.5. Disaster recovery drill

Thử restore **manifest + final bytes + mapping/dSYM + approvals + store receipts** rồi tính lại SHA. Nếu directory đã được restore nhưng digest khác, vẫn là integrity incident. Backup chỉ có release YAML mà không có artifact không thể chứng minh bytes cũ.

### 21.6. Schema evolution

Manifest schema có version và backward-compatible parser. Trường newly required như observed signer fingerprint không được tự điền từ expected field cho historical release. Giữ raw snapshots và correction history.

## 22. Dựng lại incident timeline từ release evidence

Giả sử FieldNotes có sự cố **duplicate outbox mutations** sau cập nhật. Team cần tìm user đang chạy Android versionCode/iOS build nào, release store ID, commit, WorkManager/URLSession logic, tests retry và signing identity.

### 22.1. Forensic query

~~~text
INC-FN-021
1. Identify affected platform, version/build and cohort.
2. Resolve store build/track -> releaseId -> uploaded artifactId.
3. Verify uploaded SHA and public signing identity.
4. Resolve artifact -> CI run/attempt -> exact source SHA.
5. Read toolchain/dependency provenance and SBOM.
6. Read exact tests and mandatory case IDs for the build.
7. Inspect outbox idempotency and offline persistence evidence.
8. Correlate rollout events and backend metrics.
9. Find first known bad and last verified good artifact.
10. Pause/stage hotfix per policy, log actions and provider result.
11. Preserve evidence, investigate root cause.
12. Publish corrected artifact with NEW identity; retain old record.
~~~

### 22.2. Nguồn từng event

| Event | Key | Source of truth |
|---|---|---|
| Source merge | Commit/PR ID | Protected SCM |
| CI build | Run ID + attempt | CI provider |
| Tests | Report/suite/subject digest | Test runner |
| Approval | Actor + policy + digest | Approval system |
| Signing | Sign request/output/cert | Signing service |
| Upload | Store provider build ID | Play/App Store Connect |
| Rollout | Track/cohort/percent/time | Provider events |
| Incident | Incident ID + mitigation | Incident system |

### 22.3. Screenshot và tag không đủ

Một screenshot Production 20% là state ở một thời điểm; không có upload hash hay signer ID. Git tag được tạo sau phát hành cũng không chứng minh binary build từ tag. Cần provider receipt, CI evidence và immutable artifact readback.

### 22.4. Last known good có identity thật

Chọn build có source/artifact/signer/test evidence phù hợp và biết user cohorts. Đừng chọn chỉ theo marketing version, vì có thể có hai binary cùng versionName. Khi không thể downgrade qua store, dùng pause/feature flag/hotfix và ghi actual effect.

### 22.5. Phân biệt report/hypothesis/confirmed

- **Reported:** khách nhìn thấy hai phiếu.
- **Observed:** backend có hai mutations.
- **Verified:** audit ghi two operation IDs và impacted app build.
- **Hypothesis:** retry tạo ID mới.
- **Confirmed root cause:** tests/reproduction/code path chứng minh.

Ledger không tự nâng hypothesis thành confirmed; gắn confidence/source.

### 22.6. Missing provenance

Nếu upload SHA bị thiếu và registry không còn binary, ghi **MISSING_ARTIFACT_PROVENANCE**, điều tra provider/backup và có thể pause rollout. Không lấy file cùng tên từ laptop để điền SHA giả.

## 23. Kiểm hồ sơ tự động trong CI, không chỉ checklist

Validator chạy trước ký, trước upload và trước rollout, so expected với observed/verified từ trusted sources.

### 23.1. Điều kiện cần kiểm

1. Release ID/platform/app ID đúng allowlist.
2. Builder checkout SHA đúng approved source, clean tree.
3. Build task/scheme/variant được duyệt.
4. Artifact type/size hợp lệ, actual SHA-256 match immutable object.
5. Test reports trỏ đúng commit/build/subject digest.
6. Mandatory tests PASS, P0 absent.
7. Signing method/cert/profile/entitlements match approved configuration.
8. Pre/post-signing hashes và linkage được lưu riêng.
9. Uploader gửi đúng final signed digest.
10. Store provider receipt có app/build/track expected.
11. Approvals có actor/role/policy/time hợp lệ.
12. Attestation/SBOM subject digests đúng artifacts.
13. Không chứa private keys/secrets/raw user data.
14. Event append-only, retries có IDs riêng.
15. Symbols/mapping links gắn build đúng.

### 23.2. Pseudocode

~~~text
function verifyRelease(release, files, tests, receipts):
    assert schemaApproved(release.schemaVersion)
    assert release.source.approvedSha == release.source.observedSha
    assert release.source.worktreeClean
    assert trustedBuilder(release.build.builderId)
    for artifact in release.requiredArtifacts:
        bytes = readExactObject(artifact.immutableId)
        assert size(bytes) == artifact.exactBytes
        assert sha256(bytes) == artifact.sha256
    assert allMandatoryTestsExecutedAndPassed(tests, release.build)
    assert tests.sourceCommit == release.source.observedSha
    assert verifiedSigner(release.signedArtifact) in approvedSignerSet
    assert release.signedArtifact.sha256 == receipts.uploadedSha256
    assert receipts.appId == release.approvedAppId
    assert receipts.track == release.approvedTrack
    assert trustedApproval(release.approval, release.signedSubject)
    assert noSecretMaterialInManifest(release)
    return VERIFIED_WITH_EVIDENCE
~~~

Đây là algorithm minh họa, chưa là code chạy được. Production cần typed errors, cryptographic verification, trusted provider API, file streaming/timeout và privacy redaction. Không truy xuất được evidence thì trả UNKNOWN/BLOCKED, không tự VERIFIED.

### 23.3. Hai điểm kiểm khác nhau

Pre-signing gate xác nhận **candidate/tests/approval**. Pre-upload gate xác nhận **final signed bytes/cert/entitlements/track**. Nếu signing thay bytes mà chỉ dùng pre-signing hash, có khoảng trống kiểm soát.

### 23.4. Chặn copy expected sang observed

Không set observedSha=expectedSha mà chưa đo file; không set observedTeamId từ config mà chưa đọc signature. VERIFIED cần actual observed value từ trusted verifier và policy comparison.

### 23.5. Failure event không bị xóa

Checksum mismatch, stale test, signer mismatch và wrong track tạo failure record với actor/issue/evidence. Không thay manifest/approval âm thầm để pipeline xanh.

### 23.6. Test validator bằng fixtures

Tạo manifest hợp lệ, sau đó mutate từng trường: SHA, source commit, signing identity, rollout track, mandatory tests, store receipt, approval. Validator phải fail đúng; không dùng production keystore trong public test runner.

## 24. Threat model: những cách hồ sơ release có thể bị làm giả

| Đe dọa | Đường tấn công | Bảo vệ chính |
|---|---|---|
| **Artifact substitution** | Ghi đè AAB/IPA trước upload | Immutable registry + digest recheck |
| **Compromised CI runner** | Forged manifest/leaked signing credentials | Trusted signing boundary/attestation |
| **Mutable Git tag** | Retag source sau release | Full SHA, protected ref verification |
| **Dependency drift** | Same package coordinate, khác bytes | Dependency locking + verification |
| **Signing key theft** | Keystore/p12/token compromised | KMS/HSM, least privilege, rotate |
| **Wrong signer/team** | CI environment chọn sai key | Verify actual cert/profile/Team |
| **Wrong store/track** | Upload vào prod thay internal | Expected/observed receipt match |
| **Stale test results** | Reports từ commit/build khác | Test subject digest binding |
| **Audit tampering** | Xóa failed build/approval event | Append-only, WORM, independent roles |
| **Privacy leak** | Raw logs/screenshots/dSYM shared | Synthetic fixtures, redaction, RBAC |
| **Missing symbols** | Không lưu mapping/dSYM đúng | Inventory + binary UUID/build links |
| **Impersonated approval** | Forged chat/email comment | Trusted workflow identity/signature |

### 24.1. Signed không nhất thiết approved

Nếu attacker có quyền yêu cầu KMS ký artifact độc hại, chữ ký có thể hợp lệ nhưng **source và approval không hợp lệ**. Giới hạn signer bằng approved digest/role/workflow, không chỉ kiểm certificate.

### 24.2. Manifest đúng schema vẫn có thể giả

JSON/YAML shape chỉ là kiểm syntactic. Một actor có quyền sửa manifest có thể tự ghi verified=true. Cần attestation/trust root, CI identity, hash verification độc lập và provider receipt.

### 24.3. Reproducibility không thay security review

Hai copies của malware có SHA giống nhau; independent rebuild chỉ kiểm tính nhất quán theo inputs. Supply-chain assurance cần source review, dependency checks, builder isolation, signing custody và quality gates.

### 24.4. Khi nghi key bị lộ

Dừng privileged signing/upload, ghi incident/affected cert fingerprints/releases, triage CI logs/access, làm revoke/rotate theo provider policy và đưa mitigation vào event log. Không đăng private key trong ticket để “chứng minh”.

### 24.5. Privacy của release evidence

Crash/test logs có thể chứa path, device IDs, tokens, note content. Manifest chỉ lưu restricted object references/redaction state; không embed raw logs. Evidence upload dùng synthetic fixtures và permission boundary.

### 24.6. Threat model cập nhật theo toolchain

Đổi CI provider, package signing service, build plugins, Play/App Store APIs hoặc registry permission có thể mở trust boundary mới. Mỗi thay đổi cần kiểm lại ai có quyền overwrite, approve, sign, upload và delete audit.

## 25. Cách xử lý mismatch phổ biến

| Triệu chứng | Phải kiểm | Hành động |
|---|---|---|
| Same versionName, two AAB hashes | Commit/toolchain/signing | Separate artifact IDs, review approved |
| Upload SHA khác registry SHA | Wrong file/transfer/tampering | Stop, independent readback |
| Signing fingerprint lệch expected | Wrong key/team/profile | Security block, inspect job |
| AAB hash khác Play APK | Artifact types khác | Log store lineage, not same-hash demand |
| IPA hash khác xcarchive | Export/signing format khác | Separate digests + verify export |
| dSYM UUID không match | Symbols from another build | Find correct symbols, no rename trick |
| Test report source SHA cũ | Stale cache/report | Rerun on actual candidate |
| Store upload timeout | Provider may have accepted | Query receipt before retry |
| Missing approval | Policy incomplete | Block, no invented approver |
| Certificate expired | Signing/distribution rules differ | Verify channel/rotation |
| Final artifact SHA absent | Not measured/lost | Block and investigate |
| Wrong production track | Uploader misconfiguration | Pause/correct with provider evidence |
| Registry file deleted | Retention/access failure | Restore backup and re-hash |
| TestFlight processing pending | Store not ready | Keep pending |
| Can't identify affected client build | Telemetry/version gap | Improve version attribution without PII |

### 25.1. Diagnostic tree

~~~mermaid
flowchart TD
    S["Evidence mismatch"] --> FILE{"Verified bytes available?"}
    FILE -- "No" --> M["Mark UNKNOWN/BLOCKED; investigate backups"]
    FILE -- "Yes" --> H{"SHA matches manifest?"}
    H -- "No" --> SUB["Block substitution; preserve both copies"]
    H -- "Yes" --> K{"Signature + signer match policy?"}
    K -- "No" --> KEY["Block; inspect key/certificate"]
    K -- "Yes" --> T{"Tests/source/approval match?"}
    T -- "No" --> STALE["Block stale/unapproved evidence"]
    T -- "Yes" --> R{"Store receipt/track verified?"}
    R -- "No" --> P["Keep pending; query provider"]
    R -- "Yes" --> OK["Eligible for authorized rollout"]
~~~

### 25.2. Không “sửa SHA cho bằng nhau”

Hash là kết quả đo bytes, không phải giá trị chỉnh thủ công cho CI xanh. Nếu candidate thực sự thay, tạo artifact/attempt mới và re-test/reapprove theo policy. Correction chỉ dành cho lỗi ghi chép có chứng cứ, không hợp thức hóa tampered file.

### 25.3. Missing != Not Applicable

Phân biệt NOT_APPLICABLE, NOT_FOUND, PENDING_PROVIDER, VERIFICATION_FAILED và UNKNOWN. Hash final uploaded AAB/IPA là mandatory; hash thiết bị nhận từ store có thể không được thu và ghi N/A có lý do theo scope upload ledger.

### 25.4. Technical blocker và policy pending

Provider API 503 là BLOCKED_INFRA, wrong signer là SECURITY_BLOCKER, reviewer chưa duyệt là APPROVAL_PENDING. Không ghi chung BUILD_FAILED làm mất nguyên nhân.

### 25.5. Policy GO là phép AND

Có SHA/signature đúng nhưng P0 security đang mở → NO-GO. Test PASS nhưng uploader chọn sai track → NO-GO. Mục tiêu ledger là làm rõ căn cứ quyết định, không tự phê duyệt thay người.

## 26. Ma trận 60 ca kiểm thử release evidence

Đây là **test plan**; chưa có lệnh CI/Android/iOS được chạy. Mỗi test cần **test ID, expected/observed, source/build/artifact identity, environment, result PASS/FAIL/BLOCKED/NOT_RUN, evidence reference và owner**. Test IDs là ổn định; nếu script không thực thi hoặc source bị đổi, không gán PASS. Các thử nghiệm thay đổi chữ ký/manifest chỉ thực hiện trên **synthetic fixtures/trusted test credentials**, không chạm production key.

### 26.1. Android artifact/signing/Play — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **A01** | AAB final không tồn tại | Release gate BLOCK, không hash placeholder |
| **A02** | AAB có size 0 B | Reject binary invalid |
| **A03** | AAB file type sai vì glob nhặt APK | Reject expected artifact role |
| **A04** | AAB SHA differs from approved manifest | Block, preserve evidence |
| **A05** | Registry copy SHA differs from build output | No promotion until readback |
| **A06** | Tested commit differs build commit | Stale test evidence block |
| **A07** | Build task demoRelease, expected productionRelease | Variant gate fails |
| **A08** | Wrong applicationId/packageName | Reject Play upload |
| **A09** | Wrong versionCode vs approved release | Reject candidate |
| **A10** | Upload signer public fingerprint mismatch | Security NO-GO |
| **A11** | Upload certificate expected nhưng signature invalid | Verification fails |
| **A12** | Play app signing cert khác upload cert | Record separate valid identities |
| **A13** | So AAB SHA với Play-generated APK SHA | Validator rejects cross-type equality rule |
| **A14** | Release mapping.txt thuộc build khác | Mapping lineage fails |
| **A15** | Native symbols wrong ABI/build ID | Symbols not verified |
| **A16** | Play upload API timeout nhưng provider đã nhận | Query by attempt/provider ID before retry |
| **A17** | Upload expected internal nhưng actual production | Block unexpected track |
| **A18** | Track rollout 5% không có approval | No authorized promotion |
| **A19** | Key rotation reset upload key | Preserve old/new fingerprints and approvals |
| **A20** | Same AAB across internal→production track | Preserve immutable artifact ID, append promotion events |

### 26.2. iOS artifact/signing/App Store — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **I01** | xcarchive thiếu source/build identity | Block provenance completeness |
| **I02** | IPA size 0 hoặc corrupt | Reject export |
| **I03** | IPA final SHA khác registry copy | Block upload |
| **I04** | IPA signing Team ID sai | Security NO-GO |
| **I05** | Public distribution certificate fingerprint sai | Reject signer |
| **I06** | Provisioning profile incompatible/expired khi required | Block per signing policy |
| **I07** | Actual entitlements khác expected | Capability validation fails |
| **I08** | Archive hash khác exported IPA hash vì export | Record both, verify export lineage |
| **I09** | IPA đã đổi bytes sau test/approval | Invalidate stale approval/test binding |
| **I10** | TestFlight provider build ID missing | PENDING, không giả uploaded→processed |
| **I11** | Same CFBundleShortVersionString, different build numbers | Separate build records |
| **I12** | Same buildNumber but different IPA hashes across attempts | Separate attempts, provider policy review |
| **I13** | XCResult từ commit khác | Release gate rejects stale tests |
| **I14** | dSYM UUID không match Mach-O binary | Symbols verification FAIL |
| **I15** | App Store processing still PENDING | Don't mark RELEASED |
| **I16** | Upload success nhưng TestFlight group chưa được assign | Not available to testers |
| **I17** | App Store review rejected | Record provider rejection, no publish |
| **I18** | Distribution IPA downloaded from store khác uploaded IPA | Separate roles/hashes, verify store lineage |
| **I19** | Apple signing certificate rotated | New public identity/attempt/event |
| **I20** | Phased release paused | Append action/provider result, no silent overwrite |

### 26.3. Governance, provenance và incidents — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **G01** | Git release tag bị move, full SHA unchanged | Detect ref drift, preserve actual commit |
| **G02** | Dirty working tree ở protected builder | Block release source |
| **G03** | Missing Gradle/AGP/JDK or Xcode SDK identity | Manifest incomplete |
| **G04** | Dependency lock or materials hash mismatch | Supply-chain gate fails |
| **G05** | Two independent rebuild hashes differ under bitwise policy | Reproducibility failure recorded |
| **G06** | Attestation subject digest khác final artifact | Reject provenance |
| **G07** | SBOM version scope không phủ actual binary | Coverage gap marked |
| **G08** | Private signing key pasted into manifest | Secret scanner blocks/quarantines |
| **G09** | Untrusted PR runner requests release signing | Access control denies |
| **G10** | Signing service gets unapproved digest | Deny signature request |
| **G11** | Approver lacks release manager role | Approval invalid |
| **G12** | Approval for source C1 reused for C2 build | Reject stale approval |
| **G13** | Failed build attempt overwritten by retry | Audit immutability test fails |
| **G14** | Artifact registry object mutable/overwritten | Block integrity/retention policy |
| **G15** | Restore backup produces different artifact SHA | Recovery FAIL |
| **G16** | Old release symbols missing in incident drill | Diagnostic readiness FAIL |
| **G17** | Store receipt URL expired | Mark unresolved; query authoritative provider |
| **G18** | Incident timeline clock skew between systems | Preserve source+ingestion UTC, causal IDs |
| **G19** | P0 data loss/tenant leak open despite artifact hashes valid | Release NO-GO |
| **G20** | All required verifications and approvals on exact artifact | Eligible GO pending provider state |

**Tổng cộng 60 ca:** A01–A20, I01–I20 và G01–G20. Không xem danh sách 60 test scenarios là 60 executed PASS. Không dùng 59 PASS để bù **signer mismatch, key compromise, artifact substitution hoặc P0 data loss**.

### 26.4. Execution record có thể kiểm toán

~~~text
TEST_ID                 : A04
RELEASE_ID              : FN-AND-2.5.0-R1
SOURCE_SHA              : [full verified commit]
BUILD_RUN_ATTEMPT       : [CI IDs]
ARTIFACT_ID             : [immutable object ID]
EXPECTED_DIGEST         : [approved 64-char SHA-256]
OBSERVED_DIGEST         : [independently measured SHA-256]
EXPECTED_SIGNER         : [approved public fingerprint]
OBSERVED_SIGNER         : [verified public fingerprint]
EXPECTED_OUTCOME        : BLOCK_ON_MISMATCH
OBSERVED_OUTCOME        : [only after execution]
TEST_STATUS             : NOT_RUN
EVIDENCE                : [restricted report/validator record]
OWNER                   : [release/security team]
~~~

### 26.5. Phân biệt status test và status release

Một verification test PASS nghĩa **quy tắc kiểm đã thực thi đạt**; release có thể vẫn PENDING_APPROVAL, PROCESSING hoặc ROLLING_OUT. Không copy test status PASS vào trường published. Ngược lại, store accepted không chứng minh tests đã PASS.

### 26.6. Evidence phải là actual

Không điền sha256=000... để “có field”, không nhập provider build ID giả để qua schema và không coi comment “đã ký” là signature verification. Trường không có dữ liệu phải PENDING/UNKNOWN và gate xử lý theo policy.

### 26.7. Rủi ro P0

Một artifact đã ký đúng nhưng USER-B thấy ảnh của USER-A vẫn là P0 product security; final artifact không được publish nếu policy yêu cầu privacy gate. Signer mismatch/unknown provenance có thể là P0 supply-chain. Phân loại severity theo impact, không tỷ lệ check PASS.

### 26.8. Test isolation

Thử lỗi chữ ký/upload nên dùng fake provider/internal test account hoặc isolated test binary, không làm đổi Play production track hay revoke certificate thật để thử. CI logs/fixtures dùng synthetic IDs; không tải private keys lên public artifacts.

## 27. Bài tập FieldNotes: kiểm hồ sơ Android, iOS và audit ledger

Ba ca **A, B, C hoàn toàn độc lập**; không cộng checks, artifacts, commits, provider IDs hoặc approvals giữa chúng. Dữ kiện chỉ là fixtures có số liệu được công bố đầy đủ, không phải dữ liệu từ Play/App Store. Không tự suy một missing field là PASS hay một signer mismatch là lỗi nhỏ. Mọi phép tính coverage ở đây đều theo **số mandatory evidence obligations VERIFIED / tổng mandatory evidence obligations**, không theo tổng số times CI attempt hoặc số bytes.

### 27.1. Quy tắc bài tập

1. VERIFIED phải có **actual trusted evidence** và đúng subject digest/build ID.
2. PRESENT_UNVERIFIED không tính VERIFIED, dù field có giá trị.
3. MISSING, MISMATCH, STALE, BLOCKED và UNKNOWN đều chưa verified.
4. Hễ **final artifact hash mismatch, wrong signer, missing approval hoặc P0 data/privacy security** thì NO-GO theo policy giả định.
5. Fix đúng nghĩa là có evidence/trust verification mới, không sửa expected field cho bằng observed value vô căn cứ.
6. Khi thay final signed artifact bytes, phải tạo **new artifact/attempt identity** và rebind tests/approval liên quan.
7. Các correction phải append audit event, không overwrite bản ghi lỗi.
8. Play internal upload receipt không đồng nghĩa production released.
9. TestFlight upload/processing không đồng nghĩa production App Store available.
10. Số liệu chênh lệch sau mỗi bước chỉ thay đúng các nhóm đề bài nói, không đoán thêm.

### 27.2. Ca A — Android: 12 mandatory evidence obligations và SHA lệch

Release **FN-AND-2.5.0-R1**, internal testing track, có **12 evidence obligations** không trùng. Binary **được phê duyệt để thử nghiệm nội bộ** là AAB SHA ký hiệu **H-A1**, source commit **C-A17**, upload certificate public fingerprint **FP-A**. Ký hiệu H-A1, H-A2, FP-A là **symbolic identifiers**, không phải chuỗi SHA-256/cert có thể kiểm thật.

| Nhóm | Số obligations | Trạng thái ban đầu | Chi tiết |
|---|---:|---|---|
| **A-V** | **8** | VERIFIED | Full commit C-A17, toolchain, variant/versionCode, AAB format, measured file size, test report binding, upload signer FP-A, internal release approval |
| **A-P** | **2** | PRESENT_UNVERIFIED | SLSA provenance attestation chưa chạy verifier; Play internal receipt cho **H-A1** đã có provider ID nhưng chưa query authoritative state |
| **A-M** | **1** | MISSING | R8 mapping artifact/hash cho minified build chưa có |
| **A-X** | **1** | MISMATCH | Registry immutable-object lookup đang trỏ file H-A2, khác approved final AAB H-A1 |

Các groups tổng **8+2+1+1=12**. Giả sử Play internal receipt liên quan **đúng H-A1** vì uploader trước đó đã dùng file H-A1; lỗi H-A2 xảy ra sau trong **registry lookup/archival object**, không phải giả thiết Play đã nhận H-A2. Không có production rollout nào được thực hiện.

**Lần A1:** SLSA attestation được verify hợp lệ và Play internal provider receipt được query/verified đúng H-A1, **A-P chuyển 2 thành VERIFIED**; A-M và A-X giữ nguyên.

**Lần A2:** security/release team khôi phục đúng bytes H-A1 vào **object immutable mới**, tính lại SHA/size, xác minh source+signer/candidate linkage và sửa **reference bằng correction event**; H-A2 được giữ làm evidence lỗi. Nghĩa vụ A-X được giải quyết và VERIFIED, A-M vẫn MISSING. Không “đổi expected SHA sang H-A2”.

**Lần A3:** thu lại exact R8 mapping của build C-A17, kiểm tương ứng minified output, lưu hash/immutable object và đánh A-M VERIFIED. Không có thêm lỗi nào phát sinh trong fixture.

**Câu hỏi Ca A:**
1. Có bao nhiêu required obligations?
2. Baseline VERIFIED và chưa verified?
3. Strict verified coverage baseline?
4. Ban đầu có thể promote từ internal sang production không? Vì sao?
5. Sau A1 VERIFIED count và coverage?
6. Sau A2 VERIFIED count và coverage?
7. Sau A3 VERIFIED count và coverage?
8. Vì sao H-A1 khác H-A2 phải điều tra, không thể sửa manifest cho bằng H-A2?
9. File Play-generated APK có bắt buộc SHA bằng AAB H-A1 không?
10. 12/12 là đủ tự tuyên bố người dùng production đã nhận app chưa? Cần gì nữa?

### 27.3. Ca B — iOS: 10 evidence obligations và IPA được upload khác IPA đã test

Release **FN-IOS-2.5.0-R1** có **10 mandatory evidence obligations**. Đội đã kiểm và approve **exported IPA hash H-I21** từ Xcode build **C-I28**, nhưng signing/upload job thực tế gửi một IPA có hash **H-I22**. H-I21/H-I22 là ký hiệu **khác bytes**, không phải hash thực. Không có giả định xấu về Apple processing; đây là **mismatch giữa chính hai file IPA client-side trước khi store nhận**.

| Nhóm | Số obligations | Trạng thái | Chi tiết |
|---|---:|---|---|
| **B-V** | **7** | VERIFIED | Source commit, Xcode/SDK, Bundle ID/build number, archive→export lineage, Team ID/cert verified, entitlements, approval cho H-I21 |
| **B-D** | **1** | MISMATCH | dSYM UUID lấy được không match binary H-I22 |
| **B-R** | **1** | MISSING | App Store Connect provider build ID chưa được truy hồi (upload operation có log) |
| **B-X** | **1** | MISMATCH | Actual uploaded IPA H-I22 khác tested/approved IPA H-I21 |

Tổng **7+1+1+1=10**. Không tự suy provider accepted rồi mới được review; record state UNKNOWN cho tới khi query.

**Lần B1:** tìm đúng dSYM matched UUIDs cho H-I22 và xác minh store provider build ID/processing state; B-D, B-R thành VERIFIED. B-X vẫn MISMATCH; approval H-I21 chưa chuyển sang H-I22.

**Lần B2:** đội xác minh H-I22 là binary hợp lệ từ đúng C-I28/toolchain/signing identity, **chạy lại mandatory tests trên H-I22**, approval owner ký lại subject H-I22, kiểm registry/upload digest và ghi **new candidate approval/artifact lineage**. B-X thành VERIFIED. Không thay H-I21/H-I22 trong lịch sử; không có giả định App Store production đã phát.

**Câu hỏi Ca B:**
1. Baseline có mấy verified/unverified?
2. Coverage baseline?
3. Baseline có được release production không? Vì sao?
4. Sau B1 verified count và coverage?
5. Vì sao sửa dSYM/receipt chưa đủ giải quyết B-X?
6. Sau B2 verified count và coverage?
7. B2 có thể lấy approval cho H-I21 dùng nguyên với H-I22 không?
8. Nếu App Store delivered IPA có hash khác H-I22, luôn là tampering hay chưa?
9. Team ID/cert/profile metadata có thay private key trong ledger được không?
10. TestFlight processing PASS có đồng nghĩa App Store production released không?

### 27.4. Ca C — 24 audit obligations và signing identity sai

Ca C độc lập A/B. Chuẩn bị promotion một artifact **FN-AND-2.5.1-R1** từ beta sang production. Ledger policy có **24 mandatory evidence obligations**, không nhất thiết tương ứng 24 events; nhiều events có thể được ghi cho một obligation để xử lý lỗi. Trước rollout:

| Nhóm | Số obligations | Trạng thái | Chi tiết |
|---|---:|---|---|
| **C-V** | **18** | VERIFIED | Source, binary, build/test/registry/source checks và một số approvals/rollout metadata đúng |
| **C-A** | **3** | MISSING_APPROVAL | Ba policy approval scopes chưa có authorized actor |
| **C-T** | **2** | STALE_TEST_REPORT | Hai reports liên quan commit cũ, không phải final candidate |
| **C-K** | **1** | SIGNER_MISMATCH | Public signing cert actual FP-WRONG, expected FP-OK |

Tổng **18+3+2+1=24**. Không có secret/private signing key exposed trong fixture, nhưng signed artifact sử dụng identity không được phép.

**Lần C1:** ba approvals được authorized actors ký hợp lệ cho current candidate và hai mandatory tests được rerun trên correct commit/artifact rồi PASS; C-A và C-T trở thành VERIFIED. C-K vẫn SIGNER_MISMATCH.

**Lần C2:** security team làm signing correction đúng, sinh **artifact signed hash mới H-CNEW**, tạo release attempt mới, kiểm cert FP-OK, **rebind/rerun tests và approvals affected bởi artifact thay đổi**, verify final bytes, giữ nguyên failure event FP-WRONG trong ledger. Đánh giá lại **24 nghĩa vụ** cho new candidate đều VERIFIED; không làm biến mất attempt sai.

**Câu hỏi Ca C:**
1. Baseline có bao nhiêu obligations và VERIFIED?
2. Coverage ban đầu?
3. Có bao nhiêu unresolved và thuộc nhóm nào?
4. Baseline có được promote không?
5. Sau C1 verified count/coverage?
6. Sau C1 có thể ignore signer mismatch vì chỉ 1/24 không?
7. Sau C2 verified count/coverage trên candidate mới?
8. Có được sửa failure event FP-WRONG thành FP-OK không?
9. Vì sao thay signing key thường làm đổi signed artifact identity?
10. Khi 24/24 verified, còn cần loại bằng chứng gì trước khi kết luận users đã nhận production release?

### 27.5. Bài nộp thực hành

Ngoài 30 câu trả lời, người học nộp:
1. Entity schema Release/Build/Artifact/Signing/Submission.
2. DAG source→builder→tests→sign→upload→rollout.
3. Android AAB/Play upload/app-signing certificate inventory.
4. iOS xcarchive/IPA/dSYM/Team ID/profile inventory.
5. SHA/byte-size verification script có safe error handling.
6. CI source SHA/toolchain manifest của một release giả định.
7. Test evidence binding đúng source/subject digest.
8. Approval record gắn artifact hash và target track.
9. Store receipt parsing/unknown pending states plan.
10. R8 mapping và dSYM UUID validation plan.
11. Key custody/rotation/no-secret metadata policy.
12. SLSA provenance verification scope.
13. SBOM coverage và vulnerability incident lookup.
14. Immutable registry/retention/restore drill.
15. Cross-platform release group với separate app identities.
16. Android internal→production promotion journal.
17. iOS TestFlight→App Store phase journal.
18. Incident timeline dựa release IDs và telemetry.
19. Ít nhất 12 cases mục 26 có Expected/Observed thực khi chạy sandbox.
20. GO/NO-GO note với blockers và authority.

### 27.6. Không cộng dữ liệu các ca

**Ca A** kiểm 12 Android evidence obligations (H-A1/H-A2), **Ca B** kiểm 10 iOS obligations (H-I21/H-I22) và **Ca C** kiểm 24 governance obligations (FP-WRONG/FP-OK). Không tính 12+10+24 làm một pass rate hay lấy Play receipt của A thay App Store build ID của B. Kết quả ở một case không thay thế bằng chứng của case khác.

## 28. Đáp án tham khảo và giải thích phép tính

### 28.1. Ca A — Android: 8/12 rồi 10/12, 11/12, 12/12

Ban đầu có **12 nghĩa vụ**: 8 VERIFIED, 2 PRESENT_UNVERIFIED, 1 MISSING và 1 MISMATCH. **Chưa verified = 2+1+1=4**.

\[
\text{Baseline verified coverage} =
\frac{8}{12}\times100\% \approx 66{,}67\%.
\]

**NO-GO** cho promote production vì registry lookup trả H-A2 trong khi approved/uploaded AAB H-A1 và còn thiếu mapping/verification. Dù Play internal receipt tồn tại, nó không chứng minh bản đó đã sẵn sàng production rollout.

**Sau A1:** hai obligations A-P được verify thực, nên **10/12 = 83,33%**. Không được sửa A-X bằng cách chuyển expected SHA sang H-A2 mà không có new artifact approval.

**Sau A2:** tìm đúng bytes H-A1, lưu ở immutable object mới, verified SHA và correction reference; thêm 1 nghĩa vụ pass, nên **11/12 = 91,67%**. H-A2 vẫn là evidence lỗi, không xóa.

**Sau A3:** matching R8 mapping được lưu và hash verified, nên **12/12 = 100%** mandatory evidence trong **scope internal release readiness**.

| Mốc | VERIFIED | Unverified | Coverage | Kết luận |
|---|---:|---:|---:|---|
| Baseline | **8** | **4** | **66,67%** | NO-GO |
| Sau A1 | **10** | **2** | **83,33%** | NO-GO |
| Sau A2 | **11** | **1** | **91,67%** | Chưa đủ mapping |
| Sau A3 | **12** | **0** | **100%** | Eligible for separate production approval |

**AAB upload SHA H-A1 không cần bằng hash Play-generated APK.** AAB và APK do cửa hàng xử lý là files khác, thường ký bởi identities khác. 100% **không đồng nghĩa đã published**; còn cần production track approval, provider processing/readiness, rollout event và monitoring/rollback gates.

### 28.2. Ca B — iOS: 7/10 rồi 9/10, 10/10

Có **10 mandatory obligations**, **7 VERIFIED**, 1 dSYM mismatch, 1 missing provider build ID, 1 critical IPA mismatch. Unverified = **3**.

\[
\frac{7}{10}\times100\%=70\%.
\]

**NO-GO** vì uploaded IPA H-I22 khác tested/approved H-I21, và symbol/receipt không đầy đủ. Sai IPA lineage không tự là Apple re-signing: **H-I21 và H-I22 đều là IPA client-side trước store processing** theo đề.

**B1:** đúng dSYM UUID của H-I22 và store provider build ID được xác minh → **9 VERIFIED /10 =90%**. Nhưng tested approval H-I21 không áp cho H-I22, nên **vẫn NO-GO**.

**B2:** xác minh H-I22 đúng source/build/signing, chạy tests trên H-I22, reapprove digest H-I22 và kiểm upload hash; **10 VERIFIED /10 =100%** theo fixture. Cần kiểm store processing/target audience/release approval tương ứng mới được available TestFlight hoặc production.

| Mốc | VERIFIED | Unverified | Coverage | Release eligibility |
|---|---:|---:|---:|---|
| Baseline | **7** | **3** | **70%** | NO-GO |
| Sau B1 | **9** | **1** | **90%** | NO-GO |
| Sau B2 | **10** | **0** | **100%** | Có thể chuyển tiếp sau store/policy gates |

Không lấy 7 verified cũ làm cớ bỏ re-test/reapproval khi target IPA thay. App Store-delivered IPA khác hash uploaded IPA **chưa tự chứng minh tampering** do store processing, nhưng hai IPA client-side trong đề khác trước upload thì phải điều tra.

### 28.3. Ca C — governance: 18/24 rồi 23/24, 24/24

Có **24 obligations**: 18 verified, 3 missing approvals, 2 stale test reports, 1 signer mismatch. **Unresolved = 3+2+1=6**.

\[
\frac{18}{24}\times100\%=75\%.
\]

Baseline **NO-GO** vì thiếu approvals, stale tests và đặc biệt sai public signer certificate; mức độ rủi ro không tính bằng 1/24.

**C1:** ba approvals và hai test reports được khắc phục đúng subject → thêm **5**, thành:

\[
\frac{23}{24}\times100\% \approx 95{,}83\%.
\]

**Vẫn NO-GO** vì remaining signer mismatch có thể làm binary không cài/update hoặc bị ký bởi wrong key, và là supply-chain/identity violation.

**C2:** sửa bằng **new signing attempt/new artifact hash H-CNEW**, actual signer FP-OK; rebind tests/approvals và validate mọi obligation trên candidate mới. **24/24=100%**, eligible for provider action và final rollout approval. Failure event cũ FP-WRONG phải **giữ trong ledger** để giải thích tại sao có attempt khác.

| Mốc | Verified | Unverified | Coverage | Trạng thái |
|---|---:|---:|---:|---|
| Baseline | **18** | **6** | **75%** | NO-GO |
| Sau C1 | **23** | **1** | **95,83%** | NO-GO — wrong signer |
| Sau C2 | **24** | **0** | **100%** | Eligible for separate store release gates |

Ký lại bằng identity khác thường đổi signed bytes/hashes; không tự cho phép dùng approval vốn gắn artifact SHA cũ. Vì C2 tạo candidate mới, **toàn bộ obligation coverage được kiểm lại trên candidate mới**, chứ không phải sửa số từ 23 sang 24 bằng một note.

### 28.4. Ba ca không dùng chung mẫu số

~~~text
CA A — Android release readiness:
  12 obligations
  Baseline 8/12 = 66.67% (4 unresolved)
  A1 10/12 = 83.33%
  A2 11/12 = 91.67%
  A3 12/12 = 100% in internal evidence scope

CA B — iOS IPA/test/upload binding:
  10 obligations
  Baseline 7/10 = 70% (3 unresolved)
  B1 9/10 = 90%
  B2 10/10 = 100% on verified H-I22

CA C — Signing governance/audit:
  24 obligations
  Baseline 18/24 = 75% (6 unresolved)
  C1 23/24 = 95.83% (wrong signer remains)
  C2 24/24 = 100% on new signed candidate
  Old wrong-signer event stays immutable.
~~~

### 28.5. Đánh giá người học

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ca A: hash/registry/mapping và 12 obligations | **25%** | Đúng các mức 8,10,11,12/12 và NO-GO có lý do |
| Ca B: exact IPA lineage và dSYM/receipt | **25%** | Đúng 7,9,10/10 và reapprove H-I22 |
| Ca C: signer/approval/audit | **25%** | Đúng 18,23,24/24, giữ wrong-signer event |
| Android/iOS signing/store distinctions | **10%** | Không trộn upload cert/Play signing và Apple Team/profile |
| Security/CI provenance/retention | **10%** | Không lộ secrets, records immutable và verified |
| Trung thực về bằng chứng | **5%** | Không gọi fixtures là observed tests hoặc upload thật |

**Tổng 100%.** Không đạt nếu nói 95,83% của Ca C đủ bỏ wrong signer, nếu lấy receipt nội bộ để báo production published, hoặc nếu dùng tested IPA H-I21 phê duyệt uploaded H-I22 chỉ vì hai file cùng marketing version.

## 29. 50 anti-patterns khi lưu hồ sơ release

1. **Ghi mỗi versionName và gọi đó là release identity**, không phân biệt rebuilt artifacts.
2. **Dùng tên file app-release.aab làm khóa duy nhất**, file dễ bị ghi đè.
3. **Không lưu full source commit SHA**, chỉ ghi branch latest.
4. **Cho Git tag có thể di chuyển mà không lưu tag object/verification**, source lineage mơ hồ.
5. **Không kiểm dirty worktree**, build từ uncommitted changes.
6. **Không lưu CI run attempt**, dùng report retry #2 đè failure #1.
7. **Bỏ thông tin JDK/AGP/SDK/Xcode**, không thể tái hiện build.
8. **Coi Android versionCode bằng iOS build number**, nhầm hai ecosystem.
9. **Không ghim variant/scheme/config**, upload nhầm demo thành production.
10. **Ghi final hash bằng tay từ chat**, không đo file bytes.
11. **Ghi expected SHA vào observed SHA khi chưa verify**, evidence giả.
12. **Tính hash trước ký rồi dùng nó làm signed artifact hash**, đối tượng khác.
13. **Tính hash của local file nhưng upload file khác**, mở chỗ substitution.
14. **Chọn artifact qua glob bất kỳ trong build directory**, dễ nhặt stale output.
15. **Dùng mutable URL latest-release để lưu lâu dài**, mất binary identity.
16. **Không verify hash sau copy tới registry**, partial/corrupt upload không phát hiện.
17. **Cho cùng actor sửa artifact và manifest hash mà không audit**, phá integrity.
18. **Giữ mỗi SHA mà xóa file artifact**, không thể khôi phục bytes từ hash.
19. **Không lưu mapping.txt của R8**, crash obfuscated khó điều tra.
20. **Dùng R8 mapping cùng versionName nhưng khác build**, symbolicate sai.
21. **Không kiểm dSYM UUID match Mach-O binary**, chọn symbols theo tên file.
22. **Upload dSYM/mapping public không cần thiết**, lộ nội bộ code/symbols.
23. **Lưu Android keystore/private signing key trong release YAML**, rủi ro key theft.
24. **Lưu p12/password/App Store API key trong CI artifact**, credentials exposure.
25. **Coi public cert fingerprint là secret cần tránh ghi**, mất signing traceability.
26. **Coi fingerprint có mặt là signature verify PASS**, không kiểm chữ ký thật.
27. **Nhầm Google Play upload key với Play app signing key**, điều tra/cert sai.
28. **So SHA của upload AAB với Play-generated APK**, so khác artifact types.
29. **Dùng lệnh apksigner cho AAB và coi đã verified**, sai tool role.
30. **Coi IPA xcarchive và exported IPA byte-identical**, bỏ export/signing phase.
31. **Chỉ ghi Apple Team ID mà bỏ certificate/profile/entitlements**, thiếu signing context.
32. **Không lưu actual signed entitlements**, iCloud/Push/App Groups có thể lệch.
33. **Coi App Store delivered IPA bắt buộc cùng SHA uploaded IPA**, không xét processing.
34. **Coi upload CLI exit 0 là app đã xuất hiện cho user**, bỏ store states.
35. **Không lưu provider build ID/receipt**, khó xác định upload attempt.
36. **Upload API timeout thì retry vô hạn không hỏi provider**, duplicate/conflicts.
37. **Nhầm internal/TestFlight acceptance với production approval**, sai track.
38. **Gọi Git revert là rollback đã đến thiết bị**, chưa thay installed base.
39. **Không lưu rollout cohort/percent/actor**, không biết ai đã nhận bad release.
40. **Không gắn tests với candidate source/build digest**, reuse stale evidence.
41. **Coi SBOM chứng minh artifact sạch và reproducible**, nhầm scope inventory.
42. **Coi attestation JSON có field verified=true là cryptographically trusted**, thiếu verifier/trust root.
43. **Cho untrusted PR chạy protected signing job**, supply-chain risk.
44. **Một service account có quyền build/ký/upload/xóa audit**, blast radius lớn.
45. **Sửa approval record sau binary changed**, làm mất audit.
46. **Xóa failure attempts sau khi signing đúng ở lần 2**, forensic gap.
47. **Không có object retention/backup restore drill**, có thể mất evidence.
48. **Ghi raw customer notes/tokens vào release manifest/screenshots**, vi phạm privacy.
49. **Bỏ P0 security vì 23/24 evidence checks đã đủ**, threshold giả.
50. **Đánh COMPLETED cho bài học/test plan như thể release thật đã ship**, báo cáo không trung thực.

### 29.1. Phân loại theo hậu quả

Không phải anti-pattern nào cũng P0. Một thiếu trường NDK trên app không dùng native code có thể là N/A; **wrong signing key, artifact substitution, leaked private key hoặc cross-tenant P0** có thể buộc NO-GO. Severity dựa trên **impact, detectability, exploitability, legal/privacy policy và khả năng khôi phục**, không theo số check đã PASS.

### 29.2. Sửa ở đúng boundary

- Git tag drift → ghi full source SHA/trust state, đừng đổi binary hash.
- AAB/IPA SHA drift → verify actual bytes và build/signing lineage, không sửa manifest cho khớp.
- Signing cert mismatch → security triage/key selection, không disable verification.
- dSYM wrong UUID → tìm symbol của exact binary, không rename file giả.
- Upload provider status PENDING → query store, không tự published.
- Wrong track → pause/correct provider action theo policy, không sửa release intent ngược lại.
- Stale test result → re-run trên actual candidate, không copy source SHA.
- Missing report → NOT_VERIFIED, không gán PASS cho đủ denominator.

### 29.3. Chống “một trang YAML là đủ”

Có thể dùng manifest làm entry point, nhưng evidence nằm ở **CI provider, registry, signing service, test runner và store**. Nếu mọi link dẫn đến mutable objects hoặc files đã expired, manifest chỉ là bảng điều hướng trống. Cần immutable snapshots, verify statuses và retention.

### 29.4. Thực hành giả lập thay vì dùng production keys

Kiểm wrong signer, corrupted artifact hoặc bad receipt bằng test certificates, fake provider/sandbox, và fixtures SHA ký hiệu. Không revoke certificate thật, upload file lỗi vào production hoặc chia sẻ credential để thực hành.

## 30. Checklist lưu hồ sơ artifact, commit, build và signing cho từng release

Các dấu kiểm cần **execution evidence** để được coi là thực sự hoàn thành. Đây là checklist thiết kế, không phải báo cáo FieldNotes đã PASS. Nên tạo các **required fields và validation gates** trong CI/registry để chúng không phụ thuộc trí nhớ của người vận hành.

### 30.1. Release identity và phạm vi

- [ ] Có ReleaseGroup ID riêng với PlatformRelease IDs Android/iOS.
- [ ] Có appId/packageName/Bundle ID đúng từng nền tảng.
- [ ] Có release environment, track/cohort và mục tiêu dự kiến.
- [ ] Có marketing version/versionName và versionCode/buildNumber thực.
- [ ] Có owner, creation event, approval policy version.
- [ ] Có status DRAFT/APPROVED/SIGNED/SUBMITTED/RELEASED riêng.
- [ ] Không dùng tag/filename làm artifact ID duy nhất.
- [ ] Khi rebuild/signing lại, có new attempt/artifact ID.
- [ ] Mọi correction là append event, không overwrite lịch sử.
- [ ] Release ID được dùng nhất quán trong CI, registry và store records.

### 30.2. Git/source provenance

- [ ] Repository identity/remote được duyệt.
- [ ] Full observed commit SHA đã được checkout và verified.
- [ ] Approved source SHA khớp observed CI commit.
- [ ] Worktree clean; untracked build inputs có audit.
- [ ] Tag/ref nếu có ghi tag object/signature/verification.
- [ ] Submodules/LFS/source archives được pin và hash khi dùng.
- [ ] PR review/merge commit relation được ghi rõ.
- [ ] Build không dựa latest/main mutable ref như sole identity.
- [ ] CI/source trust root và authorizations có record.
- [ ] Không sử dụng test report của commit khác.

### 30.3. Build inputs và CI identity

- [ ] CI provider, pipeline ID, run ID, attempt ID, job ID có thật.
- [ ] Runner image/OS/architecture identity được ghi.
- [ ] Build command/variant/scheme/configuration được lưu.
- [ ] Android Gradle Wrapper distribution/checksum/JAR integrity verified.
- [ ] AGP/Kotlin/JDK/SDK/NDK versions được ghi theo app.
- [ ] Dependencies locks/verification metadata hashes được giữ.
- [ ] Android applicationId/versionCode và manifest checks verified.
- [ ] iOS Xcode/Swift/SDK/macOS versions được ghi.
- [ ] Swift Package Manager/CocoaPods locks được record khi dùng.
- [ ] iOS Bundle ID/marketing/build numbers và export method đúng.
- [ ] Build flags/environment config content hashes phù hợp.
- [ ] Failed/aborted attempts vẫn có log audit redacted.
- [ ] Reproducibility claim (nếu có) có independent rebuild results.
- [ ] Không coi build cache HIT là bằng chứng binary SHA đúng.

### 30.4. Artifact inventory và SHA

- [ ] Final AAB/IPA bytes có immutable artifact object ID.
- [ ] Role/type/format/variant của từng artifact đúng.
- [ ] Byte count đo từ final actual file và phải hợp lệ.
- [ ] SHA-256 đo trên file, không phải giá trị copy từ expected.
- [ ] Pre-signing candidate hash (khi applicable) ghi riêng.
- [ ] Post-signing artifact hash ghi riêng.
- [ ] Registry readback digest khớp final signed digest.
- [ ] Upload job đo/verify actual bytes trước gửi.
- [ ] Hash mismatch làm gate fail, không tự sửa manifest.
- [ ] Không dùng mutable latest.aab/production.ipa làm sole source.
- [ ] Mapping.txt/R8 output có hash và exact Android build linkage.
- [ ] Native symbols có ABI/build IDs tương ứng.
- [ ] xcarchive, exported IPA và dSYM có identities riêng.
- [ ] dSYM UUIDs khớp Mach-O binary/archs.
- [ ] Crash symbolication drill đã được xác minh khi policy yêu cầu.
- [ ] Test, lint, SBOM, provenance reports có SHA/immutable references.
- [ ] Missing artifacts ghi MISSING, không làm giả hash.
- [ ] Backup/restore artifact bytes được test theo retention policy.

### 30.5. Android signing và Google Play

- [ ] Upload key public fingerprint đúng approved identity.
- [ ] AAB signature verification được chạy bằng tool phù hợp.
- [ ] APK signing schemes/certs được kiểm riêng nếu xuất APK.
- [ ] Google Play app signing certificate fingerprint ghi riêng upload cert.
- [ ] Upload key reset/rotation events có old/new identities và approvals.
- [ ] Không lưu private keystore/password trong release record.
- [ ] Signed AAB final SHA gắn signing event.
- [ ] Play Console packageName và versionCode khớp approval.
- [ ] Play upload receipt có provider/edit IDs khi applicable.
- [ ] Uploaded SHA được đối chiếu với final signed SHA.
- [ ] Store processing status được query, không giả published.
- [ ] Expected track khớp observed track.
- [ ] Rollout percent/cohort/action approvals được ghi khi applicable.
- [ ] Không so AAB hash và Play-generated APK hash như cùng file.
- [ ] Internal testing receipt không được dùng làm production approval.

### 30.6. iOS signing và App Store Connect

- [ ] Apple Team ID chính xác, không nhầm với Bundle ID.
- [ ] Actual distribution certificate public fingerprint verified.
- [ ] Certificate validity/rotation status phù hợp distribution workflow.
- [ ] Provisioning profile UUID/type/expiry recorded nếu applicable.
- [ ] Actual signed entitlements khớp approved capabilities.
- [ ] Signing/export method, ExportOptions identity recorded.
- [ ] Xcode archive và exported IPA có separate object IDs/hashes.
- [ ] IPA signature checked sau export.
- [ ] Release ledger không chứa p12/Keychain password/API private key.
- [ ] App Store Connect App ID/Bundle ID/buildNumber khớp policy.
- [ ] Upload attempt/provider build ID và processing status đã ghi.
- [ ] TestFlight group assignment khác trạng thái processed.
- [ ] App Store review/phased release state có provider evidence.
- [ ] dSYM UUIDs và crash symbols được verify/cất giữ.
- [ ] Store-delivered package được xem như artifact role khác nếu thu được.
- [ ] Hotfix/re-upload là attempt mới, không sửa IPA record cũ.

### 30.7. Quality gates và approval

- [ ] Unit/integration/UI/device tests required có reports executed PASS.
- [ ] Test evidence gắn exact source/build/candidate digest.
- [ ] Không có P0 data loss/tenant leak/signing mismatch unresolved.
- [ ] Signing request chỉ chấp nhận approved candidate digest.
- [ ] Approver có role/identity/policy version đã xác thực.
- [ ] Approval subject ghi source SHA, artifact SHA, platform, track.
- [ ] Nếu binary changed, re-test/reapprove theo rule.
- [ ] Review/approval events ghi timestamp UTC và actor.
- [ ] CI untrusted PR không dùng protected production secrets.
- [ ] Signed output H2 được verify trước upload.
- [ ] Uploaded bytes đúng H2, không glob nhầm file cũ.
- [ ] Key custody/audit logs đủ để điều tra signer.
- [ ] Store receipt khác upload CLI exit status được phân biệt.
- [ ] Risk exceptions có reason, owner, TTL, controls và approval riêng.
- [ ] Không dùng tỷ lệ evidence 95% để bỏ qua blocker identity P0.

### 30.8. Ledger, provenance, SBOM và bảo mật

- [ ] Manifest schemaVersion và typed status values rõ.
- [ ] Expected/observed/verified có sources riêng.
- [ ] SLSA/in-toto attestation subject digest verified khi dùng.
- [ ] Provenance builder identity và trust root phù hợp.
- [ ] SBOM có subject artifact hash và coverage scope.
- [ ] Vulnerability/license scan evidence gắn đúng build.
- [ ] Không in secrets trong YAML/logs/report/screenshots.
- [ ] Access quyền download AAB/IPA/mapping/dSYM giới hạn.
- [ ] Event journal append-only có idempotency keys và correction events.
- [ ] Immutability/retention/object versioning được enforcement.
- [ ] Periodic registry integrity readback có report.
- [ ] Backup/restore ledger+artifact+receipts đã được thử.
- [ ] Incident lookup từ store build ID đến source SHA hoạt động.
- [ ] CI ephemeral artifact links không phải nơi lưu duy nhất.
- [ ] Privacy/PII policy áp cho logs và access audit.

### 30.9. Rollout và incident response

- [ ] Store processing READY/APPROVED quan sát được, không giả định.
- [ ] Track/cohort/region/rollout percent theo approved plan.
- [ ] Provider receipt và rollout status có event IDs/time.
- [ ] Post-release telemetry có platform + version/build identifiers.
- [ ] Crash/ANR/outbox/DB migration/authorization health được theo dõi.
- [ ] Pause/rollback/hotfix runbook phân biệt platform constraints.
- [ ] Rollback action có actor/time/receipt/outcome.
- [ ] Rebuilt hotfix nhận new source/artifact/signing/approval identity.
- [ ] Không gọi git revert là rollout rollback đã xong.
- [ ] Incident evidence được giữ append-only, không xóa thất bại cũ.

### 30.10. Mẫu hồ sơ phát hành ngắn gọn

~~~yaml
schemaVersion: "1"
releaseId: "FN-AND-2.5.0-R1"
platform: "android"
appId: "com.example.fieldnotes"
expectedStoreTrack: "internal"
source:
  approvedCommit: "APPROVED_FULL_SHA"
  observedCommit: "VERIFIED_CHECKOUT_FULL_SHA"
  sourceVerified: "PENDING"
build:
  ciRunId: "CI-817"
  attempt: 1
  runnerId: "BUILDER_ID"
  toolchainManifestHash: "VERIFIED_INPUTS_HASH"
  requestedTask: ":app:bundleProductionRelease"
  outcome: "OBSERVED_CI_RESULT"
candidate:
  artifactId: "ART-FN-R1-PRESIGN"
  sha256: "ACTUAL_CANDIDATE_DIGEST"
tests:
  subjectArtifactId: "ART-FN-R1-PRESIGN"
  reportRefs: ["RESTRICTED_TEST_REPORT"]
  mandatoryGate: "PENDING"
signing:
  signerPublicFingerprint: "ACTUAL_UPLOAD_CERT_FINGERPRINT"
  signerVerification: "PENDING"
  finalArtifactId: "ART-FN-R1-AAB"
  finalSha256: "ACTUAL_SIGNED_AAB_DIGEST"
distribution:
  uploadedSha256: "ACTUAL_UPLOAD_DIGEST"
  providerBuildId: "ACTUAL_PROVIDER_ID"
  observedTrack: "PENDING_PROVIDER_RESPONSE"
  processingStatus: "PENDING_PROVIDER_RESPONSE"
approval:
  approverId: "TRUSTED_APPROVER_ID"
  subjectDigest: "APPROVED_SUBJECT_HASH"
  policyVersion: "RELEASE_POLICY_ID"
ledger:
  immutableRecordId: "ARTIFACT_REGISTRY_MANIFEST_OBJECT"
  verificationStatus: "NOT_VERIFIED_UNTIL_CHECKED"
~~~

**Toàn bộ giá trị in hoa là placeholders**, mẫu này **không phải release manifest đã verified**. Đối với iOS, thay requestedTask/Gradle bằng Xcode scheme/archive/export, Bundle ID/buildNumber, Team ID/cert/profile/entitlements và App Store Connect receipt. Không dùng chung một manifest mơ hồ cho cả hai binary khác nhau.

### 30.11. Mẫu quyết định GO/NO-GO

~~~text
Release ID          : [platform release ID]
Source commit       : [verified full SHA]
Candidate digest    : [verified hash]
Signed artifact     : [verified immutable ID + hash]
Signer identity     : [verified public certificate fingerprint]
Tests/approval      : [exact build/subject evidence]
Store receipt       : [provider ID/track/current status]
Symbols             : [mapping/dSYM matches]
P0 issues           : [open/closed with evidence]
Decision            : GO / NO-GO / PENDING
Authorized actor    : [trusted identity]
Decision UTC        : [observed time]
Reason              : [clear criterion]
Evidence snapshot   : [immutable record]
~~~

Không ghi GO chỉ vì file manifest trông hoàn chỉnh; GO cần **actual verified evidence và người có thẩm quyền**. Sau GO, các trạng thái store processing/rollout có thể vẫn PENDING và cần theo dõi.

## 31. Tài liệu chính thức và cách cập nhật release evidence

Các tài liệu sau là điểm kiểm **API, signing constraints, store processing, export methods và provenance standards**. Chính sách Google Play, App Store Connect, versions Xcode/AGP, signing schemes và yêu cầu target API có thể thay đổi; hãy đối chiếu phiên bản/chính sách **tại thời điểm triển khai**, không coi ví dụ YAML trong bài là cấu hình hợp lệ cho mọi account.

### 31.1. Android signing và App Bundles

- [Sign your app — Android Developers](https://developer.android.com/studio/publish/app-signing)
- [About Android App Bundles](https://developer.android.com/guide/app-bundle)
- [Build Android App Bundles from the command line](https://developer.android.com/build/building-cmdline)
- [apksigner reference](https://developer.android.com/tools/apksigner)
- [APK Signature Scheme v2](https://source.android.com/docs/security/features/apksigning/v2)
- [APK Signature Scheme v3](https://source.android.com/docs/security/features/apksigning/v3)
- [Configure build variants](https://developer.android.com/build/build-variants)
- [Android app versioning](https://developer.android.com/studio/publish/versioning)
- [R8 obfuscation and stack-trace deobfuscation](https://developer.android.com/build/shrink-code)

**Điểm cần rà:** AAB upload signature/verification và APK signing schemes khác nhau; chứng chỉ upload và chứng chỉ ký APK từ Play khác vai trò. File mapping phải tương ứng đúng minified artifact, và versionCode/store policy phải được kiểm ở account thật.

### 31.2. Google Play Console, Play App Signing và Publishing API

- [Play App Signing — Google Play Console Help](https://support.google.com/googleplay/android-developer/answer/9842756)
- [Google Play Developer Publishing API](https://developers.google.com/android-publisher)
- [Edits REST API resource](https://developers.google.com/android-publisher/api-ref/rest/v3/edits)
- [Edits: bundles upload](https://developers.google.com/android-publisher/api-ref/rest/v3/edits.bundles/upload)
- [Track releases and staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149)
- [Google Play target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878)

**Điểm cần rà:** API upload accepted/edits/track/publishing statuses có thể cần nhiều steps và permissions. Receipt phải có provider identifiers khi API trả và không được suy production released từ upload success. Play App Signing và upload key rotation/recovery có quy trình riêng.

### 31.3. Apple code signing, archive, export và TestFlight

- [Apple code signing overview](https://developer.apple.com/support/code-signing/)
- [Adding capabilities to your app — Xcode](https://developer.apple.com/documentation/xcode/adding-capabilities-to-your-app)
- [Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases)
- [Apple App Store Connect Help](https://developer.apple.com/help/app-store-connect/)
- [Upload builds — App Store Connect](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds/)
- [TestFlight](https://developer.apple.com/testflight/)
- [App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi)
- [Provisioning profiles — Apple Developer Account](https://developer.apple.com/help/account/provisioning-profiles/)
- [View and manage signing certificates](https://developer.apple.com/help/account/certificates/)
- [Symbolicate a crash report with dSYM](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report)

**Điểm cần rà:** Team ID, Bundle ID, distribution certificate, provisioning profile, entitlements và export method là các khái niệm riêng. Apple có thể xử lý/thay đổi bản phân phối; không dùng hash downloaded app để phủ định trực tiếp upload IPA hash khi khác artifact role. Đối với dSYM, kiểm UUID của Mach-O; không nối chỉ bằng version string.

### 31.4. CI build provenance, SBOM và integrity

- [SLSA framework](https://slsa.dev/)
- [SLSA Provenance v1.1](https://slsa.dev/spec/v1.1/provenance)
- [in-toto supply-chain attestations](https://in-toto.io/)
- [Sigstore documentation](https://docs.sigstore.dev/)
- [SPDX Specifications](https://spdx.dev/specifications/)
- [CycloneDX SBOM](https://cyclonedx.org/)
- [NIST Secure Software Development Framework](https://csrc.nist.gov/Projects/ssdf)
- [OWASP MASVS](https://mas.owasp.org/MASVS/)
- [Gradle Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)

**Điểm cần rà:** SBOM inventory và attestations có scope/trust limitations; một report tồn tại không phải cryptographic verification. Khi thay CI provider, signing service hoặc registry, rà lại builder identity, trust roots, artifact subject digests và ai được quyền push/approve/sign.

### 31.5. Kiểm lại tài liệu sau mỗi thay đổi hệ thống

1. Khi đổi Android signing/AGP versions, test AAB/PK signature tooling và versionCode policies.
2. Khi đổi Play API client/credentials, test receipt IDs, track, timeouts và idempotent retry.
3. Khi đổi upload key/Play app signing certificate, lưu old/new public fingerprints và approvals.
4. Khi đổi Xcode/Swift/Apple SDK, kiểm export options, bundle metadata, code signing/entitlements.
5. Khi đổi App Store Connect API, rà provider build IDs và processing/release state mapping.
6. Khi đổi registry, kiểm immutable objects, retention, access logs và hash readback.
7. Khi đổi CI, kiểm protected signing boundary, OIDC/key custody, artifact subject and provenance.
8. Khi đổi SBOM exporter, kiểm actual coverage cả native/Swift/Gradle dependencies khi applicable.
9. Khi đổi backend/feature flags ảnh hưởng app, cập nhật release risk register và monitoring.
10. Khi phát hành, đối chiếu real artifacts/providers/current policy rồi lưu observed evidence; **bài học này không tự chạy những thao tác đó**.

## 32. Kết luận: release traceability là khả năng chứng minh, không phải điền form

Một hồ sơ phát hành tốt cho phép người chưa tham gia quá trình build vẫn trả lời **chính xác**: từ commit nào tạo binary, ai build và ký nó, binary đã qua tests nào, hash thực là gì, store nhận file nào, ai duyệt rollout, nhóm user nào bị ảnh hưởng, và muốn giải mã crash phải lấy symbols ở đâu.

### 32.1. Năm nguyên tắc cốt lõi

1. **Source và build khác nhau:** Git commit không phải CI run; mỗi run/attempt có toolchain, inputs, variant và evidence riêng.
2. **Artifact và signature khác nhau:** pre-signing hash, final signed hash, certificate fingerprint, App Store/Google Play distribution packages không được tráo.
3. **Upload và phân phối khác nhau:** provider accepted chưa phải approved/ready/released; store-side processing có thể tạo artifacts khác bytes.
4. **Bằng chứng và ý định khác nhau:** expected config không thay observed/verified results; missing evidence là unresolved, không phải PASS.
5. **Release là chuỗi sự kiện bất biến:** failures, corrections, rotations, uploads, approvals, rollout/rollback đều có immutable events; thay artifact phải tạo identity mới.

### 32.2. Truy vấn incident phải đi từ thiết bị về mã nguồn

~~~text
Given a store version/build or a crash build ID:
  -> Identify platform release and provider submission
  -> Find final uploaded artifact SHA-256 and immutable object
  -> Verify signing public certificate/team/profile context
  -> Resolve build run/attempt and exact source commit
  -> Find toolchain/materials attestation and SBOM
  -> Find executed test reports and approved release decision
  -> Match mapping/dSYM/native symbols to affected binary
  -> Reconstruct rollout cohort, incident and mitigation timeline
  -> Preserve failed attempts and historical approval changes
If any required link is missing, report UNKNOWN/BLOCKED with reason.
~~~

### 32.3. Kết luận nghiệp vụ FieldNotes

Với FieldNotes, release evidence quyết định tốc độ điều tra **mất dữ liệu offline, nhân đôi outbox mutations, permission regression hoặc USER-B nhìn thấy ảnh của USER-A**. Để biết khách đang gặp bản lỗi nào, chỉ nói “v2.5.0 đã upload” chưa đủ: cần **versionCode/buildNumber, store build identity, artifact hash, signer, commit, CI/tests và rollout history**. Hotfix phải có chứng cứ mới; không xóa thất bại của release cũ để lịch sử trông sạch hơn.

**Mục tiêu của “Lưu hồ sơ artifact, commit, build và thông tin ký của từng release” là biến hoạt động phát hành thành chuỗi chứng cứ có thể kiểm chứng, bảo vệ và tái dựng**, từ mã nguồn tới thiết bị người dùng, trong khi **không làm lộ signing keys, tôn trọng dữ liệu riêng tư và thừa nhận rõ khi evidence chưa được xác minh**. Chỉ ghi GO khi đúng người đã duyệt **đúng artifact** với đầy đủ quality/security/store gates; một tệp manifest đầy đủ hoặc dòng CI xanh không tự đồng nghĩa phát hành an toàn.
