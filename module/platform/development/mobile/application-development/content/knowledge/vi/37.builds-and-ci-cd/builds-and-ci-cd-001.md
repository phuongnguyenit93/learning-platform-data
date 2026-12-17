# Thiết kế pipeline build, static analysis, test và đóng gói

## 1. Pipeline là bằng chứng phát hành, không chỉ là một nút “Build”

Một ứng dụng có thể biên dịch thành công nhưng vẫn phát hành nhầm biến thể, chứa khóa thử nghiệm, trộn dữ liệu giữa các tài khoản, mất biên nhận khi offline hoặc không có symbol để phân tích crash. Bởi vậy một **pipeline CI/CD** tốt không đơn thuần chạy lệnh `assembleRelease` hoặc `xcodebuild archive`. Nó là **chuỗi cổng kiểm có chứng cứ**: từ mã nguồn xác định, môi trường công cụ được kiểm soát, phân tích tĩnh, nhiều cấp kiểm thử, ký/đóng gói, xác minh artifact và chuyển đúng binary đã phê duyệt tới kênh phát hành.

Bài **“Thiết kế pipeline build, static analysis, test và đóng gói”** thuộc chương **“Build và CI/CD”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS qua SDK gốc; xử lý vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá giải pháp đa nền tảng. Vì thế pipeline phải bảo vệ **tính đúng trên thiết bị, bảo mật và quyền riêng tư**, không chỉ đạt tỷ lệ “build xanh”.

**CI (Continuous Integration)** liên tục kiểm mỗi thay đổi; **CD (Continuous Delivery/Deployment)** đưa artifact qua môi trường/kênh phân phối khi điều kiện và quyền phê duyệt được đáp ứng. Với Apple App Store và Google Play, việc upload hoặc đưa bản đến TestFlight/internal testing **không đồng nghĩa tự động công khai**: vẫn có chính sách xét duyệt, rollout và người phê duyệt. Phải đặt rõ ranh giới **build → verify → promote → distribute → monitor**.

### 1.1. Bối cảnh Delivery (dữ liệu tổng hợp dùng cho bài)

Ứng dụng giả định Delivery có hai tài khoản trên cùng thiết bị:

- Nhân viên **A** thuộc `org-1`, được thao tác đơn **73**, chọn ảnh chứng từ `proof-73` kích thước **18 MiB = 18.874.368 byte** và upload ngoại tuyến qua operation `op-73`.
- Nhân viên **B** thuộc `org-2`, chỉ có quyền đơn **91**. Sau A logout/B login, callback hay cache của A **không được hiện ảnh/đơn A cho B**; backend B gọi đơn73 phải bị từ chối.
- Khi mạng mất sau server commit nhưng trước client nhận ACK, cùng `op-73` retry ba lần cũng chỉ được ghi **một biên nhận `BB-73`**.
- Để test phạm vi nền tảng, dự án giả định Android `minSdk=26`/`targetSdk=36` và iOS deployment target `17`; API/OS SDK phải được CI xác nhận có thực khi triển khai, không coi mô tả này là kết quả compile.
- Nền tảng sản phẩm có build Android package `com.example.delivery` và iOS bundle `com.example.delivery`, sử dụng dữ liệu synthetic (không chứa ảnh/thông tin khách hàng thật).
- Bản phát hành minh họa `2.4.0 (420)`, bản sửa `2.4.0 (421)`; mỗi binary/variant và symbols là artifact **riêng**.

Tất cả lệnh, tên file, số đo pipeline và các case trong bài là **thiết kế/mã minh họa chưa chạy**. Những nhánh có dữ kiện khác nhau được xem **độc lập**, trừ khi mô tả rõ cùng journey. Không kết luận công việc đã PASS trên thiết bị từ một đoạn hướng dẫn.

### 1.2. Kết quả học tập

Người học có thể:

1. Thiết kế DAG với trigger **PR, merge, nightly, tag/release**, tính phụ thuộc và điều kiện chặn.
2. Định nghĩa cổng **format, compile, static analysis, test, security, packaging, signing, artifact verification, approval** với status rõ ràng.
3. Khóa Android Gradle/AGP/JDK/SDK và iOS Xcode/SwiftPM/toolchains, quản lý dependency/caches không làm mất reproducibility.
4. Phân biệt Android **AAB, APK, R8 mapping, native symbols, signing** và iOS **`.xcarchive`, `.ipa`, dSYM, entitlements, provisioning profiles**.
5. Lập test pyramid: Kotlin/JUnit/Room, Compose/Espresso/UiAutomator, Swift/XCTest/XCUITest, backend contract, physical device/OS-specific tests.
6. Đảm bảo **tác vụ nền, process death, camera/permissions, offline outbox, A/B isolation, idempotency** có test/owner và không bị bỏ qua khi sharding.
7. Quản lý runner macOS cho iOS, giả định môi trường GitHub Actions/GitLab/Xcode Cloud đúng phạm vi.
8. Không cấp signing credentials cho PR không tin cậy, dùng quyền tối thiểu và kiểm dependency/supply-chain.
9. Lưu một **release manifest bất biến** nối source SHA, build ID, test reports, binary digest, symbols và phê duyệt.
10. Chẩn đoán pipeline fail, flaky/quarantine, device infrastructure failure; đưa quyết định GO/NO_GO trung thực.

## 2. Các bất biến bắt buộc phải đúng ở mỗi release

Một pipeline có thể chạy hơn 1.000 tests và vẫn phát hành sai nếu không xác định **cái gì không được phép xảy ra**. Với Delivery, gate bắt buộc:

| Bất biến | Test/kiểm chứng | Khi vi phạm |
| --- | --- | --- |
| B không thấy cache/thumbnail/đơn A | Unit epoch, DB account scope, Android/iOS UI scenario | **P0 — NO_GO** |
| Backend từ chối token B đọc đơn73 | Integration API 403 + no cached unauthorized render | **P0 — NO_GO** |
| Retry `op-73` chỉ có một `BB-73` | Backend idempotency/DB unique constraint, client outbox | **P0 — NO_GO** |
| Chứng từ 18 MiB không mất qua process death | Local staging/transaction, restart device test | **P0/P1 tùy tác động** |
| App không deadlock main khi upload/camera | ANR/hang/scroll smoke và profiler khi cần | **P1/P0 theo chức năng** |
| Permission revoked được xử lý | Android/iOS permission/UI test | **P1, hoặc nghiêm trọng hơn** |
| Không phát hành binary chưa kiểm | Digest/manifest/promotion rule | **NO_GO** |
| Signing credentials không lọt logs/PR | Secret scanning, workflow permissions review | **SECURITY BLOCKER** |
| R8 mapping/NDK symbols/dSYM khớp build | Identity check, archive/UUID/Build ID | **RELEASE ENGINEERING BLOCKER** theo policy |

Cấp độ P0/P1 trong bảng là **chính sách minh họa**, không phải chuẩn chung bắt buộc của Android/Apple. Một privacy incident **không gây crash** vẫn có thể chặn release. Bộ test test tính đúng không phải phụ lục tùy chọn được bỏ qua để làm pipeline nhanh.

### 2.1. Tại sao build xanh không đủ?

- `gradle assembleDebug` xanh nhưng release minified crash vì reflection/proguard rules.
- Android unit tests xanh nhưng quyền Camera/Photos bị thu hồi trên máy thật.
- Swift package build xanh trên macOS nhưng iOS signing/entitlement/profile không khớp.
- XCUITest simulator xanh nhưng background `URLSession`, Keychain/Data Protection hoặc camera physical chưa kiểm.
- Test UI đang dùng mock backend permissive; API production lại cần tenant auth.
- AAB được build lại sau khi tests xong với feature flag hoặc secrets khác.
- Upload `.ipa` lên TestFlight thành công nhưng `dSYM` của dynamic framework mất.
- Workflow cache cũ khiến artifact lẫn dữ liệu của build/tenant khác.
- Test process death fail nhưng bị gắn `skipped`, merge rule chỉ đếm compile checks.

**Định nghĩa hoàn thành**: đủ **evidence theo build**, không chỉ số cổng đã chạy.

## 3. Sơ đồ pipeline đề xuất: PR nhanh, phát hành có kiểm soát

~~~mermaid
flowchart TD
    A["Git commit / Pull request"]
    B["Validate source + dependencies + permissions"]
    C["Android build + lint + unit tests"]
    D["iOS build + analyze + unit tests (macOS)"]
    E["Security / secrets / dependency scan"]
    F{"PR required checks PASS?"}
    G["Merge protected main"]
    H["Integration + device matrix + backend contract"]
    I["Build signed release candidate"]
    J["Verify AAB/IPA + symbols + manifest"]
    K{"All release gates PASS?"}
    L["Approval in protected environment"]
    M["Promote exact immutable artifacts"]
    N["Internal track / TestFlight / staged rollout"]
    O["Monitor, rollback or pause rollout"]
    P["Block with evidence; no fake PASS"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F -->|PASS| G --> H --> I --> J --> K
    F -->|FAIL/BLOCKED| P
    K -->|PASS| L --> M --> N --> O
    K -->|FAIL/NOT_RUN| P
~~~

**DAG (Directed Acyclic Graph)** gồm các jobs độc lập có thể chạy song song, nhưng **phụ thuộc chất lượng phải được giữ**. PR thường không nhận signing/upload credentials. Merge chưa đồng nghĩa release: release candidate có **các tests bổ sung trên device/variant đã ký**, và kênh phân phối có bước phê duyệt/rollback.

### 3.1. Bốn mức workflow

| Workflow | Trigger | Cổng tối thiểu | Quyền hạn |
| --- | --- | --- | --- |
| **PR validation** | Pull request/merge request | Diff checks, format/lint, compile, unit tests, secret/SCA | Read-only; **không ký production** |
| **Main integration** | Merge vào nhánh bảo vệ | PR checks + integration/API + simulator/emulator smoke | Read-only, test credentials giới hạn |
| **Nightly/weekly matrix** | Lịch/hand trigger | Full device/OS matrix, endurance, performance/accessibility, long-running background | Test lab, synthetic data |
| **Release promotion** | Protected tag/approved commit | Signed RC, release-specific tests, package/symbol/provenance verification và approval | Restricted signing + uploader |
| **Hotfix** | Protected release branch/approval | Không bỏ P0 gates; có thể thu gọn noncritical matrix có waiver rõ | Privileged nhưng audit chặt |

Đừng kéo mọi physical device/performance test vào PR nếu feedback thành quá chậm; cũng **đừng xóa** các tests đó khỏi release gate. Dùng **tiered verification** với tần suất phù hợp và điều kiện chặn rõ ràng.

## 4. Thiết kế stage và status — “skipped” không đồng nghĩa “passed”

Một job trả exit code 0 chỉ có ý nghĩa nếu nó **thực sự kiểm tra điều được giao**. Nếu Gradle task không tồn tại mà script kết thúc bình thường vì dùng `|| true`, đó không phải PASS.

| Stage | Input | Output/evidence | FAIL/BLOCKED |
| --- | --- | --- | --- |
| Checkout | Protected revision | Git full SHA, branch/event type | Không biết source SHA |
| Dependency resolution | Lockfiles + registry allowlist | Dependency report, cache provenance | Lock mismatch, missing package |
| Static analysis | Source/compiled target | Lint/analyzer findings + tool version | Severity vượt policy |
| Build | Pinned toolchain | APK/AAB or app/test product, logs | Compile/resource/SDK mismatch |
| Unit test | Target build variant | JUnit/XCTest results, coverage khi cần | Assert fails, zero tests discovered |
| Integration | Services/emulator/simulator | Scenario reports/attachments | Account/privacy/offline contract fails |
| Device & OS-specific | Named test devices | OS version, logs, actual PASS/FAIL | Infra missing, permission/device issue |
| Security | Dependency/secret/policy | Scan findings, reviewed exception | Secret leak/vulnerability policy |
| Package/sign | Approved source/build | Signed AAB/IPA/archive + metadata | Key/cert/profile mismatch |
| Validate artifact | File digest/symbols/policy | Manifest+SHA-256+signature/UUID | Wrong binary/signature/symbol |
| Approval/promote | Immutable candidate | Approval audit, unchanged digest | Missing reviewer/attestation |
| Distribute/monitor | Approved artifact | Store/track upload receipt, rollout telemetry | Store rejection/incident threshold |

Gợi ý trạng thái **đồng nhất**: `PASS`, `FAIL_APP`, `FAIL_POLICY`, `BLOCKED_INFRA`, `NOT_RUN`, `SKIPPED_ALLOWED` (chỉ khi quy tắc cho phép), `WAIVED_WITH_APPROVAL`. **CI trung thực** không “xanh hóa” `BLOCKED_INFRA` thành `PASS`, hoặc đếm 0 tests là success. Các cấp độ là policy nội bộ; tên có thể tùy hệ thống CI.

### 4.1. Cổng bảo vệ chống chạy sai

- Một job release cần `needs: [release_tests, signing, artifact_verify]` và kiểm result **đều PASS**.
- Không bỏ required checks chỉ vì PR từ fork không có credentials; thiết kế unit/mock không cần secrets.
- Khi branch đổi trong lúc chạy, pipeline phát hành chỉ lấy **approved commit SHA**.
- PR workflow có thể cancel khi có commit mới; **không tự cancel job upload production** hoặc di chuyển tag.
- Dùng checks/report APIs có exit status đáng tin; `continue-on-error` chỉ dành cho optional experiment có trạng thái rõ.
- Không tự động promote nếu result bundle/coverage/scan bị thiếu hay hết hạn.
- “Xanh” của một workflow **không** chứng minh mọi platform/OS/ABI nếu chúng chưa được chạy.

## 5. Tính tái lập: khóa input trước khi nói tới cache

Mỗi build phải có danh tính nguồn/đầu vào. Tối thiểu lưu:

- **Git full commit SHA**, trạng thái working tree sạch và submodules revision nếu dùng.
- Android **Gradle Wrapper** version/checksum, **Android Gradle Plugin**, Kotlin/JDK, compileSdk/build tools/NDK, plugin versions.
- iOS **macOS/Xcode/Swift compiler** chính xác từ `xcodebuild -version`, scheme/configuration/sdk/destination, SPM `Package.resolved`; `Podfile.lock`/Bundler lock nếu dùng CocoaPods/Fastlane.
- Build flavors, target variants, feature flags, versionCode/build number, signing config và entitlements.
- Dependency lockfiles/checksums và private registry URLs/hashes theo chính sách supply chain.
- Environment parameters **không nhạy cảm**; secrets chỉ giữ ở vault/identity provider.
- Binary SHA-256, symbols, dSYM UUID/NDK Build ID, tool outputs, run ID và approve records.

**“Reproducible” có hai mức**: (1) có thể tái tạo hành vi/build với cùng input và toolchain; (2) **bit-for-bit identical artifacts**. Mức 2 khó hơn vì timestamps, signing, build paths, compilers và metadata biến đổi. Không tuyên bố builds bit-identical nếu chưa kiểm hashes trong điều kiện thực.

### 5.1. Khóa dependency theo hệ sinh thái

| Hệ | Cách làm | Bẫy |
| --- | --- | --- |
| Android Gradle | Wrapper + `gradle-wrapper.properties` checksum, version catalogs/lockfiles, dependency verification | `+`/dynamic versions và SNAPSHOT trong release |
| Kotlin plugins | Pinned AGP/Kotlin plugin versions, transitive dependency checks | AGP/Gradle/JDK compatibility |
| NDK | Pin NDK version trong Android config, ABI split policy | Different .so Build IDs/ABI |
| SwiftPM | Commit `Package.resolved` phù hợp Xcode workspace | Re-resolve branch/head và update ngoài ý muốn |
| CocoaPods | Commit `Podfile.lock`, pin Ruby/Bundler/CocoaPods phù hợp | `pod update` tự ý trong CI release |
| XCFramework | Kiểm version, checksum/vendor symbols | Binary-only dependency thiếu dSYM |
| GitHub actions/CI steps | Workflow dependency lockfile hoặc pin full commit SHA/verified source | Action tag drift, untrusted PR code |
| Container images (Android CI) | Pin digest JDK/SDK image, verify origin | Floating `latest`, stale OS packages |
| Xcode runner | Pin Xcode/macOS image được hỗ trợ, ghi actual `xcodebuild -version` | Hosted image tự nâng bản gây build khác |

[GitHub secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use) khuyến nghị workflow dependency lockfile khi được hỗ trợ, hoặc pin actions theo **full-length commit SHA** và xác minh upstream; ví dụ bên dưới dùng placeholder để tránh giả một SHA hợp lệ. Xcode Cloud cho phép lựa chọn Xcode/macOS versions theo workflow và cần theo dõi phiên bản khả dụng.

## 6. Cache là tăng tốc, không được quyết định tính đúng

Cache có thể chứa Gradle dependencies, compiled intermediates, SwiftPM downloads và DerivedData. Không nên cache signing keys, access tokens, mutable production configuration, app artifacts chưa verified hoặc hồ sơ khách.

**Key cache** phải gắn với OS/toolchain và lockfile/Gradle inputs phù hợp; **restore key** có thể rộng để tăng hit nhưng không được khiến dependencies sai phiên bản được lặng lẽ sử dụng. Không cache biến thể build có secret values rồi restore vào PR từ fork.

### 6.1. Ma trận cache policy

| Cache | Có thể | Bắt buộc kiểm |
| --- | --- | --- |
| Gradle dependency cache | Có, theo lock/checksum | Download origin/integrity; không trust data từ untrusted PR |
| Gradle build cache | Có, nếu task cacheable đúng input | Cấu hình toolchain và variant; không cache secrets |
| Android emulator system images | Có trên managed runner nếu phù hợp | Emulator/API image version |
| SwiftPM dependency resolution/downloads | Có | `Package.resolved` + Xcode version |
| Xcode DerivedData | Thận trọng, dễ phình/contamination | Scheme/config/SDK/target và clean fallback |
| CocoaPods gems/pods | Có nếu lock/pin | Repo integrity, platform/Xcode |
| Signed AAB/IPA và dSYM | **Không xem như cache transient** | Lưu immutable artifact registry và hashes |
| Keystore/provisioning/cert private keys | **Không** lưu ở shared cache | Secret vault/short-lived credential |
| Test results/`.xcresult` | Lưu artifact có retention | Đúng run/build, phân quyền screenshots |
| Binary source maps/R8 mapping | Lưu versioned release artifact | Match đúng image/build, không `latest` |

**Thí nghiệm cache:** chạy cùng SHA/toolchain với cache on/off; nếu outputs/semantics khác, phải điều tra non-hermetic inputs. “Cache hit 99%” không chứng minh đúng build.

## 7. Ranh giới runner Android và runner iOS

Android SDK/Gradle/Emulator có thể chạy trên Linux/macOS/Windows tùy task; iOS **Xcode build/sign/`xcodebuild` yêu cầu macOS/Xcode** (runner self-hosted hoặc hosted Mac/Xcode Cloud). Không thiết kế một job Linux trực tiếp chạy `xcodebuild archive` như thể Xcode có trên Linux.

| Hạng mục | Android Linux runner | iOS macOS runner |
| --- | --- | --- |
| Source checkout, static text checks | Có | Có |
| Android AGP/JDK unit+lint | Phù hợp | Có thể nếu Android SDK/JDK được cài |
| Android emulator instrumented test | KVM/hardware virtualization/host capabilities cần kiểm | Tùy host và Android emulator support |
| Xcode build/test/analyze | Không | Bắt buộc Xcode/toolchain |
| iOS Simulator | Không | Mac/Xcode Simulator runtime |
| iOS physical device automation | Device lab phù hợp, không giả simulator tương đương | Mac + signing/pairing/test device |
| Android signed AAB | Protected signing runner (Linux/Mac) | Có thể, nếu đã cấu hình |
| iOS `.xcarchive`/`.ipa` | Không | Mac + provisioning/signing/access |
| TestFlight/App Store delivery | Có thể dùng API upload ngoài Mac khi tool hợp lệ, nhưng IPA phải sinh đúng | Xcode/Transporter/App Store Connect |
| Native symbols/dSYM | Android R8/ELF theo AGP | Mach-O UUID/dSYM từ Xcode archive |

**Quy tắc tách việc:** PR có thể chạy Android Linux và iOS Mac song song; kết quả được tổng hợp thành một gate. Nếu Mac runner down, iOS stage là **BLOCKED_INFRA**, không được diễn giải là iOS PASS và vẫn phát hành cả hai platform.

## 8. Android: Gradle jobs phải nhắm đúng module và variant

Android Gradle Plugin (AGP) tạo tasks theo module/variant; cách đặt tên có thể khác nếu dự án dùng product flavors, KMP, custom plugins. CI cần **in ra danh sách task/variant hợp lệ khi thiết lập dự án**, rồi pin commands vào cấu hình; không “thử lệnh rồi bỏ qua lỗi”.

### 8.1. Bảng nhiệm vụ Android phổ biến

| Ý định | Ví dụ trong module `:app` | Chú ý |
| --- | --- | --- |
| Compile/đóng APK debug | `./gradlew :app:assembleDebug` | Artifact test/dev, **không là signed production release** |
| Unit tests debug | `./gradlew :app:testDebugUnitTest` | JVM unit, không chạy Android OS |
| Android Lint debug | `./gradlew :app:lintDebug` | Findings tùy baseline/policy |
| Compile AndroidTest | `./gradlew :app:assembleDebugAndroidTest` | Chưa chạy test |
| Instrumentation AndroidTest | `./gradlew :app:connectedDebugAndroidTest` | Cần device/emulator đang kết nối |
| Managed-device tests | `./gradlew :app:pixelApi35DebugAndroidTest` | Phải cấu hình `pixelApi35`, AGP phù hợp |
| Đóng APK release | `./gradlew :app:assembleRelease` | Ký đúng config; APK dùng install/QA khi phù hợp |
| Đóng AAB release | `./gradlew :app:bundleRelease` | AAB là upload artifact, **không cài trực tiếp** |
| Module verification | `./gradlew :app:check` | Task phụ thuộc cấu hình plugin; không mặc định includes device tests |
| Tập trung Gradle outputs | `./gradlew --console=plain ...` | Lưu test reports/exit status, không che lỗi |

Theo [Android: Build from command line](https://developer.android.com/build/building-cmdline) và [Test from command line](https://developer.android.com/studio/test/command-line), unit/instrumentation tasks có thể chạy theo variant và module; `assembleDebugAndroidTest` chỉ **biên dịch test APK**, không chứng minh tests đã chạy. Với AAB, Google Play/bundletool có thể tạo APK splits cho thiết bị; `apksigner` không được dùng để ký AAB (AGP signing hoặc `jarsigner` khi phù hợp).

### 8.2. Script Linux CI tối thiểu: fail fast có output rõ

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy tại root Android Gradle project. Chỉ là script mẫu.
./gradlew --version
./gradlew --console=plain --no-daemon \
  :app:lintDebug \
  :app:testDebugUnitTest \
  :app:assembleDebug

# Không gọi connectedDebugAndroidTest tại đây nếu runner không có device.
# Upload test XML/HTML/lint outputs as CI artifacts even when tests fail.
# Release AAB signing phải là job protected riêng.
~~~

Đường dẫn outputs thường ở `app/build/reports/tests/...`, `app/build/test-results/...` và `app/build/reports/lint-results-...` nhưng **không gắn chặt CI parser vào tên tệp hardcoded không kiểm AGP**. Nếu một task thất bại, CI phải giữ log và trả FAIL; dùng `set -euo pipefail` không thay việc **gửi artifact test results ở finally/always**. Nên tách build/lint/unit thành jobs song song nếu có cache đúng và không phụ thuộc kết quả compile đã generate ở job khác.

### 8.3. Một vấn đề thường gặp: app có flavors

Nếu có `free`/`enterprise` và `debug`/`release`, build variants có thể là `freeDebug`, `enterpriseRelease` và test tasks `testEnterpriseDebugUnitTest`. Không báo “release đã test” từ `testDebugUnitTest` nếu implementation/config/backend của release khác đáng kể. Tạo ma trận:
- PR: `enterpriseDebug` compile+lint+unit và một variant representative.
- Main: cả hai flavors quan trọng + permission/backend contract.
- Release: đúng `enterpriseRelease`/`freeRelease` artifacts và smoke đúng package/backend flags.

Dùng `./gradlew tasks --all` chỉ trong giai đoạn cấu hình pipeline; đừng mỗi run chọn task bằng regex mơ hồ và khiến task biến mất mà CI vẫn xanh.

## 9. Static analysis Android: lint, Kotlin style, security và gate findings

**Static analysis** tìm vấn đề mà không cần thực thi app. Nhưng nó không chứng minh UI không rò dữ liệu hoặc outbox không tạo receipt trùng. Nên phân thành các nhóm độc lập:

| Kiểm tra | Nguồn | Bắt lỗi gì? | Giới hạn |
| --- | --- | --- | --- |
| **Android Lint** | AGP/Android SDK | API level, permission, resources, performance/accessibility và một số security checks | Chỉ những rules/bối cảnh đã mô hình |
| **Kotlin compiler warnings** | Kotlin/AGP | Nullability, type checks, deprecated APIs | Không thay unit/integration |
| **ktlint/detekt** (tùy dự án) | Third-party tool đã pin | Style, complexity, code smells | Rules không nhất thiết là bug |
| **Custom lint rules** | Nội bộ | Cấm raw token logs, forbidden API patterns | Test rules cần bảo trì |
| **Dependency/SCA** | BOM/lockfile + advisory DB | Vulnerable dependencies, license/provenance | Có thể false positive/lagging |
| **Secret scanning** | Commit history/PR diff | Accidentally committed tokens/keys | Không thay runtime credential audit |
| **Manifest permission diff** | Source/build manifest | NEW runtime permissions/exported components | Reviewer cần xem quyền thực |
| **Native `clang-tidy`** | C++ source nếu có | Một số undefined behavior/code smells | Không thay ASan/HWASan/device |

### 9.1. Android Lint baseline: nợ cũ không thành ngoại lệ vĩnh viễn

Một dự án lâu năm có thể dùng **lint baseline** để ghi nhận findings cũ. Nhưng:
- Baseline cần có owner/review/date; không âm thầm auto-update mỗi PR để làm tất cả “pass”.
- **New findings** phải bị chặn theo severity/policy.
- Findings nặng như exported component không được kiểm soát, cleartext secret hoặc API tương thích sai không nên được vô hạn waive chỉ vì tồn tại từ trước.
- Baseline phải gắn tool version; khi nâng AGP/lint, diff findings minh bạch.
- `lintAbortOnError=false` trong release có thể che critical findings; nếu dùng để khám phá tạm thời, CI phải có gate độc lập.

### 9.2. Không sửa một cảnh báo bằng cách tắt compiler/analyzer

Ví dụ Android API yêu cầu permission khi dùng camera. Nếu lint báo missing permission/unguarded API path:
1. Kiểm actual permission model và API availability.
2. Viết test permission deny/revoke ở device.
3. Nếu analyzer false positive, tạo suppression **nhỏ nhất**, lý do, link test.
4. Không global suppress hay tắt cả lint để lấy build xanh.

### 9.3. Bảo vệ report integrity

- Lưu **raw findings** và tool versions; không chỉ một chỉ số “0 lỗi”.
- Rule severity mapping do team phê duyệt; không bỏ critical security finding khi đổi tool.
- Định nghĩa **baseline vs new diff** rõ khi PR rebased.
- CI upload report dù job FAIL, nhưng **artifact upload thất bại không thể khiến test job thành PASS nếu policy cần report**.
- Dùng access control cho báo cáo có internal source paths/hints.

## 10. Android local tests: tốc độ nhanh nhưng phải có oracle nghiệp vụ

JUnit/`kotlinx-coroutines-test` có thể mô phỏng fault và ordering để kiểm **pure domain logic** không cần Android OS. Một pipeline PR tốt chạy nhiều tests deterministic trên Linux, còn integration/device có tầng riêng.

### 10.1. Một state machine nhỏ dùng trong CI

Dưới đây là policy thuần Kotlin để chứng minh **callback cũ của A không được cập nhật UI B**; app production vẫn cần repository owner filtering và backend auth.

~~~kotlin
data class LoginScope(
    val owner: String,
    val epoch: Long
)

data class ProofEvent(
    val owner: String,
    val sessionEpoch: Long,
    val proofId: String
)

sealed interface ApplyResult {
    data class Accepted(val proofId: String) : ApplyResult
    data object StaleOrUnauthorized : ApplyResult
}

fun applyProofCallback(
    current: LoginScope,
    callback: ProofEvent
): ApplyResult {
    if (current.owner != callback.owner ||
        current.epoch != callback.sessionEpoch
    ) {
        return ApplyResult.StaleOrUnauthorized
    }
    return ApplyResult.Accepted(callback.proofId)
}
~~~

**Khóa sự kiện** gồm owner + session epoch, không chỉ proof ID. `data object` cần Kotlin compiler hỗ trợ; điều chỉnh syntax cho version cụ thể trong dự án. Mã này **chỉ xác minh policy trong memory**, không tự ngăn backend hoặc DB bị đọc sai tenant.

### 10.2. JUnit CI gate: happy path và stale callback

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ProofCallbackPolicyTest {
    @Test fun currentAccountAcceptsOwnedProof() {
        val result = applyProofCallback(
            current = LoginScope(owner = "A", epoch = 7),
            callback = ProofEvent(
                owner = "A", sessionEpoch = 7,
                proofId = "proof-73"
            )
        )
        assertEquals(
            ApplyResult.Accepted("proof-73"),
            result
        )
    }

    @Test fun callbackFromAAfterBLoginIsRejected() {
        val result = applyProofCallback(
            current = LoginScope(owner = "B", epoch = 8),
            callback = ProofEvent(
                owner = "A", sessionEpoch = 7,
                proofId = "proof-73"
            )
        )
        assertEquals(
            ApplyResult.StaleOrUnauthorized,
            result
        )
    }

    @Test fun wrongEpochOfSameOwnerIsRejected() {
        val result = applyProofCallback(
            current = LoginScope(owner = "A", epoch = 9),
            callback = ProofEvent(
                owner = "A", sessionEpoch = 7,
                proofId = "proof-73"
            )
        )
        assertEquals(
            ApplyResult.StaleOrUnauthorized,
            result
        )
    }
}
~~~

CI phải xác nhận **test task đã phát hiện và chạy ba methods**, không phải “exit0 nhưng 0 tests” do test filters không khớp. Với production asynchronous code, dùng fake clocks/dispatchers và controlled response ordering, không dựa vào `Thread.sleep` khiến CI flaky. **Đây không phải test xác thực backend 403 hoặc UI screenshot**; các hợp đồng ấy có test riêng.

### 10.3. Unit test không kiểm được gì?

- Android permission dialog thật hay provider URI grant thay đổi.
- Process death/Task restore trên thiết bị.
- Play-integrated camera Intent/FileProvider behavior, OEM differences.
- GPU/scroll jank, ANR và background scheduling.
- SQL actual constraint và migration nếu chỉ dùng fake repository.
- Server authorization, idempotency và network partition trong dịch vụ thật.

Nếu P0 privacy được chỉ kiểm bằng pure unit, release gate còn **thiếu** device/backend integration. Hãy ghi rõ coverage theo *invariant + tầng test*, không đo chất lượng bằng số lượng test methods.

## 11. Android emulator và instrumented tests: build không đồng nghĩa chạy

Android `androidTest` chạy trên emulator/physical devices để kiểm Activity/Compose/UI, database, permissions và một phần OS lifecycle. Có hai lối:
- **Connected devices** (`connectedDebugAndroidTest`): runner/devices đã được provision.
- **Gradle Managed Devices** (`<deviceName>DebugAndroidTest`): AGP tạo/quản lý image và test khi API/device phù hợp.

Theo [Android: Gradle Managed Devices](https://developer.android.com/studio/test/managed-devices), tính năng build-managed virtual devices hỗ trợ **API 27 trở lên**, vì vậy fixture `minSdk26` cần một con đường kiểm API26 **khác** (physical/connected device hoặc lab); không được nói managed-device API26 đã chạy.

### 11.1. Cấu hình Kotlin DSL cho một managed virtual device

~~~kotlin
// build.gradle.kts thuộc :app, ví dụ phụ thuộc AGP.
android {
    testOptions {
        managedDevices {
            localDevices {
                create("pixelApi35") {
                    device = "Pixel 8"
                    apiLevel = 35
                    systemImageSource = "aosp"
                }
            }
        }
    }
}
~~~

Tên profile `Pixel 8`/system image API35 phải tồn tại/có license trên runner thực. Trên hosted runner không có hardware GPU rendering, Android docs mô tả tùy chọn `-Pandroid.testoptions.manageddevices.emulator.gpu=swiftshader_indirect` tùy hệ thống; cần kiểm version emulator/AGP và performance overhead. Build Managed Devices không thay thế physical tests cho Camera, keystore hardware, modem/network, thermal hoặc OEM-specific issue.

### 11.2. Lệnh minh họa và bằng chứng

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# API35 virtual test. Device name phải match DSL.
./gradlew :app:pixelApi35DebugAndroidTest

# API26 coverage cần separately provisioned connected device.
# ./gradlew :app:connectedDebugAndroidTest
# Chỉ chạy khi runner đã xác nhận adb/device API 26.
~~~

Phải lưu report test cases đã chạy, device/emulator API level và system image version, screenshots/logcat được redact. Nếu không boot được emulator do thiếu virtualization, result là `BLOCKED_INFRA`; không **PASS** và không gắn lỗi app cho code mà test chưa bắt đầu.

### 11.3. Test matrix có giới hạn và lý do chọn

| Nhánh Android | Mục tiêu | Cách thực thi | Tần suất mẫu |
| --- | --- | --- | --- |
| JVM local unit | Domain state/cancellation/error mapping | JUnit/Coroutines Test | Mọi PR |
| API35 emulator managed | Compose navigation, Room CRUD, permission fallback | AndroidTest | Main/PR tùy thời gian |
| API26 physical/connected | Mốc `minSdk`, background/process behavior | Device lab | Nightly + release |
| API36 physical target | Latest target/permission/edge-to-edge/OEM | Physical lab | Release/critical PR |
| Offline/network fault | Outbox ACK-loss/resume/retry | Integration controlled network | Nightly + release |
| Camera picker | URI grant/process death/permission | Physical OS device | Release |
| Accessibility/performance | TalkBack/large text/scroll P95 | Device + Perfetto/Macrobenchmark | Nightly + release |
| Multi-account B→73 | UI never renders A; server 403 | UI + backend contract | Required P0 gate |

**Tần suất** trên là đề xuất minh họa, không phải cam kết test lab đã chạy. Mỗi device profile cần tính toán runner capacity, queue và thời gian phản hồi PR.

## 12. Android release packaging: AAB, APK và signing đúng ranh giới

**AAB (Android App Bundle)** chứa code/resources được dùng để Google Play tạo APKs tối ưu theo thiết bị; không cài AAB trực tiếp bằng `adb install`. **APK** là binary có thể cài trên thiết bị và có thể sử dụng cho QA/internal distribution. Build signing và artifact verification cần diễn ra **sau các quality gates** và trên **nguồn/inputs đã định danh**.

### 12.1. Ví dụ lệnh đóng gói Android có điều kiện

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy trong protected release job, không phải PR từ fork.
# App config phải lấy signing material từ vault đã authorize.
./gradlew --console=plain --no-daemon \
  :app:lintRelease \
  :app:testReleaseUnitTest \
  :app:bundleRelease \
  :app:assembleRelease

# AAB: thường app/build/outputs/bundle/release/*.aab
# APK: thường app/build/outputs/apk/release/*.apk
# Xác minh file tồn tại, kích thước, chữ ký, manifest,
# mapping và native symbols trước khi promote.
~~~

Nếu project không có `testReleaseUnitTest` vì cấu hình variant custom, **đây là pipeline config FAIL**, không được bỏ qua lệnh lặng lẽ. Một release job có ký bằng App Signing upload key hay keystore khác tùy Play App Signing model; ghi rõ key role. Không đưa key password vào script hoặc build.gradle commit.

### 12.2. Khác nhau giữa upload key, app signing key và test key

- Khi dùng **Play App Signing**, Google quản lý app signing key theo cấu hình; publisher upload bằng **upload key** hợp lệ. Không nói upload key đồng nghĩa khóa dùng trên APK cuối phân phối.
- Với APK distribution ngoài store, APK cần chữ ký release thích hợp với track/khả năng update.
- **Debug keystore** chỉ dành cho debug, không phát hành bản production bằng khóa test.
- CI key access chỉ ở **protected release environment** sau approvals; PR untrusted không có quyền.
- Cần verify certificate fingerprints/signature/target package/versionCode từ artifact thật, không tự tin chỉ vì tên file có `release`.

### 12.3. R8 mapping và NDK symbols phải đi cùng AAB

Một lỗi JVM release chỉ hiển thị `a.b.c` cần **`mapping.txt` của đúng minified build**. Một NDK tombstone `libproofcodec.so` cần **native debug symbols đúng ELF Build ID/ABI**. Không lưu `mapping.txt` thành file `latest` có thể bị build mới ghi đè.

| Artifact Android | Dùng cho | Phải gắn |
| --- | --- | --- |
| `delivery-420.aab` | Upload Play internal/production track | app ID, versionCode=420, variant, SHA-256, signer |
| `delivery-420.apk` (nếu có) | Cài QA/smoke tương thích | same source/variant; **không mặc định byte-identical với Play split APKs** |
| `mapping.txt` | R8 Java/Kotlin retrace | DEX/variant/build 420 |
| `native-debug-symbols.zip` hoặc unstripped `.so` | NDK native stack | ELF Build ID, ABI, image, build 420 |
| `baseline.prof` khi dùng | Android startup/performance hints | packaged AAB/APK version |
| Test reports | Chứng minh policy | source SHA, device/variant, job ID |
| Signed manifest | Audit promotion | Binary digest, key ID/cert fingerprint, approval |

[Android: Command-line build](https://developer.android.com/build/building-cmdline) và [Android App Bundle testing](https://developer.android.com/guide/app-bundle/test) chỉ rõ AAB được chuyển thành deployable APK qua bundletool/Play. Để kiểm AAB trên thiết bị có thể dùng `bundletool build-apks/install-apks` với parameters hợp lệ; **không** chỉ thử cài `.aab` bằng `adb install`.

## 13. Android artifact verification và sự khác nhau giữa kiểm file, ký số, hành vi

Một pipeline có thể tạo một file `.aab` **tồn tại** nhưng upload sai bundle ID, sai track, thiếu mapping hoặc chứa endpoint staging. Cần kiểm nhiều lớp độc lập.

### 13.1. Checklist tự động cho Android artifact

1. **File exists:** artifact là AAB/APK, size khác 0; không phải directory stale từ build trước.
2. **Identity:** applicationId, versionCode, versionName, minSdk/targetSdk, flavor, ABI và feature flags đúng release plan.
3. **Signing:** keystore/certificate fingerprint, upload key/Play App Signing workflow, chữ ký hợp lệ với loại artifact.
4. **Manifest:** exported components/permissions/queries, dangerous permission diff, deep links, cleartext security.
5. **Dependencies:** known restricted libraries đã được phê duyệt, dependency policy và scan output.
6. **R8:** mapping riêng cho đúng release variant, archive immutable.
7. **NDK:** từng `.so` có ABI/Build ID và symbols matching; third-party symbols nếu policy cần.
8. **Test lineage:** test reports từ đúng SHA/config, không reused release420 report cho binary421.
9. **Install smoke:** QA trên APK từ đúng AAB/variant/distribution mode, không chỉ debug APK.
10. **Checksum/manifest:** SHA-256 của bytes final, CI run ID, signer identity, artifact registry URI, retention.
11. **No secrets:** không nhúng debug tokens/API private keys, internal endpoints hoặc file khách (scan artifacts khi phù hợp).
12. **Approval:** chỉ cho promote khi tất cả required gates `PASS`, không `NOT_RUN`.

**Không dùng `apksigner` để ký AAB**: công cụ `apksigner` dành cho APK; AAB sử dụng AGP signing hoặc `jarsigner` theo đường đóng gói, và store có signing pipeline riêng.

### 13.2. Test đã chạy trên debug thì promotion có hợp lệ?

Không tự động. Debug unit tests có giá trị nhưng **release app có thể khác**:
- R8/obfuscation/inlining khiến reflection/serialization khác;
- endpoint/feature config khác;
- Play-distributed splits/proguard/native libs khác;
- signing certificates/permissions/auth redirect URI khác.

Do đó cần chạy **release variant tests/smoke đúng artifact/cấu hình**, dù không nhất thiết toàn bộ suite UI phải chạy lần thứ hai. Quan trọng nhất là **gates thực sự bảo vệ khác biệt production** và có mapping rõ giữa test evidence và bytes được promote.

## 14. iOS: scheme, configuration, destination và Xcode toolchain quyết định điều gì được kiểm

Khác Gradle Android, pipeline iOS chủ yếu chạy **Xcode/Xcode Cloud** với một `.xcodeproj` hoặc `.xcworkspace`, **scheme** và **configuration**. Scheme có hành động Build, Test, Analyze, Archive; destination chọn simulator/device/generic iOS platform. Thiếu scheme chia sẻ hoặc dùng nhầm workspace sẽ làm CI không chạy đúng tests dù app mở được trên máy cá nhân.

### 14.1. Các thành phần cần xác nhận ở Xcode project

| Khái niệm | Ý nghĩa | Trục trặc phổ biến |
| --- | --- | --- |
| `.xcodeproj` | Xcode project | Dùng nhầm project khi cần workspace |
| `.xcworkspace` | Tập project/dependency integration | Missing CocoaPods/SPM checkout |
| Shared **scheme** | Tập target cho build/test/analyze/archive | Scheme tồn tại local nhưng chưa share trong Git |
| `Debug`/`Release` configuration | Cấu hình compiler/signing/optimization | Test debug xanh, archive release crash |
| `-destination` | Simulator UDID, physical device ID, generic platform | Test chạy sai simulator/OS |
| `-derivedDataPath` | Intermediate build/cached outputs | Reuse stale build khi cache thiếu key |
| `-resultBundlePath` | `.xcresult` output bundle | Report path trùng hoặc không lưu |
| `-archivePath` | `.xcarchive` location | Archive bị ghi đè |
| `-exportOptionsPlist` | Export/signing/distribution policy | Method/team/profile sai |
| `DEVELOPMENT_TEAM`/entitlements | Team/capabilities/signing | Push/Keychain/Associated Domains hỏng |
| `Package.resolved` | Pinned Swift packages | CI resolve dependency drift |

**Không lấy tên scheme từ tên app** nếu repo dùng multi-target/white-label. Lúc thiết kế pipeline có thể chạy `xcodebuild -list` và `xcodebuild -showdestinations -scheme ...` trên Mac CI, sau đó cố định matrix phù hợp.

### 14.2. Mẫu lệnh xem môi trường và chạy tests iOS

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy trên macOS runner có Xcode, project/workspace đã checkout.
xcodebuild -version
xcodebuild -list -workspace "Delivery.xcworkspace"

# Thay SIMULATOR_UDID bằng UDID thật từ simctl/showdestinations.
xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Debug \
  -destination "platform=iOS Simulator,id=${SIMULATOR_UDID}" \
  -resultBundlePath "artifacts/Delivery-PR.xcresult" \
  test
~~~

Biến `SIMULATOR_UDID` phải **có thật** và simulator runtime phải được cài. Đoạn này không chạy được trên Linux. Nếu dự án chỉ có `.xcodeproj`, dùng `-project` thay vì `-workspace` và không truyền cả hai; nếu kết quả test bundle đã tồn tại từ run trước, chọn path riêng per CI run. Mẫu không gồm setup Mac runner, code signing profile hay simulator boot logic nên **chưa là workflow sẵn chạy**.

### 14.3. Build-for-testing và test-without-building

Xcode có chế độ `build-for-testing` để tạo test products và `test-without-building` để chạy lại test bundle đã build trên destinations phù hợp. Điều này có thể tiết kiệm thời gian khi chạy cùng test binaries trên nhiều devices; nhưng:
- test bundle phải tương thích destination/architecture;
- `.xctestrun` và app/test products phải được lưu/transfer đúng;
- không tái sử dụng test products khi source SHA/Xcode/SDK/signing thay;
- test result cần được gắn với build sản sinh app/test products, không chỉ cùng scheme name.

**Không** cố chạy `test-without-building` từ random DerivedData của worker khác rồi coi là kiểm binary release.

## 15. iOS static analysis: Xcode Analyze, Swift warnings và third-party rules

Tại Apple platform, **Xcode Analyze** có thể tìm một số lỗi/điểm bất thường bằng static analyzer, nhất là Objective-C/C/C++ và một phần các vấn đề compiler biết. Swift compiler warnings, strict concurrency checks và optional style tools bổ sung coverage nhưng không thay behavior tests.

### 15.1. Ví dụ job Analyze độc lập

~~~bash
#!/usr/bin/env bash
set -euo pipefail

xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Debug \
  -destination "generic/platform=iOS Simulator" \
  -derivedDataPath "artifacts/DerivedData-Analyze" \
  analyze
~~~

Trên CI, kiểm chính xác scheme có Build/Analyze targets; tool reports phải được lưu. Nếu pipeline đặt `SWIFT_STRICT_CONCURRENCY` hoặc language mode theo dự án, **pin Xcode/Swift toolchain** để warnings thống nhất; không bật một flag dự án chưa hỗ trợ mà vẫn báo “đã kiểm”. `xcodebuild analyze` không chạy XCUITest và không chứng minh entitlement provisioning đúng.

### 15.2. SwiftLint/SonarQube/CodeQL: optional policy, không phải Apple mặc định

Các công cụ phân tích mã bên thứ ba cần:
- version và rule configuration được pin/commit;
- license, security advisory feed và access control khi quét private code;
- baseline cũ có owner/expiry; critical findings mới chặn merge;
- tránh quét sinh mã/generated code sai scope rồi tăng nhiễu;
- phân biệt **style** với **security** và **concurrency correctness**;
- nếu vendor/tool không chạy được vì hạ tầng, `BLOCKED_INFRA`, không giả “0 findings”.

Một cảnh báo actor-isolation/Sendable bị suppress rộng có thể che data races thật. Nếu ứng dụng hiện tại chưa compile được dưới strict concurrency mode mong muốn, ghi status và kế hoạch nâng cấp, không “fix” bằng đổi compiler flag cho xanh mà không review.

## 16. iOS XCTest, XCUITest và các tầng kiểm trên simulator/device

XCTest có unit và UI tests; có thể dùng `XCTestCase`, Swift Testing nếu dự án hỗ trợ, `XCUITest` để thao tác interface. **Một test suite chạy trên iOS Simulator không chứng minh hành vi của thiết bị thật**: Camera, Keychain/Secure Enclave, APNs, Bluetooth, location, memory pressure, background scheduling, biometric và OS permissions có thể cần physical.

### 16.1. Test tiers cho iOS Delivery

| Tier | Ví dụ | Công cụ | Gate |
| --- | --- | --- | --- |
| Pure Swift domain | Session epoch, cache ownership, retry schedule | XCTest/Swift Testing với fake dependencies | PR |
| Foundation/network adapter | HTTP errors, decoding, retry and cancellation | XCTest + URLProtocol stub | PR/main |
| File/DB integration | Staging atomic, SQLite/Core Data/SwiftData, migration | XCTest với temp container | Main |
| SwiftUI/UIKit navigation | Loading/error, account switch, stale callbacks | XCUITest/simulator | Main |
| Apple permissions/media | Photo Picker/camera grants, background transitions | Physical device | Release |
| Background URLSession | File-based upload resume/task restoration | Physical+controlled network | Release |
| Keychain/Data Protection | Session tokens after logout/device lock | Physical iOS | Release |
| Accessibility | VoiceOver, Dynamic Type, Reduce Motion | Device/simulator phù hợp | Nightly/release |
| Performance/hangs | Scroll list, launch, memory, thermal | Instruments/Xcode performance on physical | Nightly/release |
| Distribution smoke | Signed exported IPA installed via approved path | TestFlight/internal device | Release |

**Cổng P0** cho account A→B và backend B→73 cần test cả **UI local** và **server auth**. Một XCTest kiểm đơn lẻ `epoch!=currentEpoch` không thay test device/cache/backend. Bản TestFlight ký và phân phối có thể khác simulator debug app; smoke release là tầng riêng.

### 16.2. Thiết kế test plan

Một **Xcode Test Plan** có thể quy định tập tests, configurations/arguments/environment và cách chạy theo runtime. Nên tách:
- `UnitFast`: deterministic, không network thật.
- `IntegrationStaging`: scoped test credentials, database reset/contract.
- `UIPermissions`: gestures, grant revoke, system dialog, OS/device.
- `ReleaseSmoke`: signed distribution build, không làm phát sinh side effects production.
- `Performance`: đo cold/warm startup, scroll, UI hang trên máy phù hợp.

Nếu một test được quarantine do flaky, nó phải có **expiry date/owner/issue**, không thuộc required P0 gate nếu chưa có thay thế được phê duyệt. Không dùng `-only-testing` trong release để bỏ ẩn một nhóm tests bắt buộc mà không sửa release test-plan manifest.

## 17. iOS đóng gói: build, archive, export và khả năng khôi phục symbols

Một `xcodebuild build` cho simulator không đồng nghĩa `archive` cho App Store/TestFlight. Để phân phối, cần:
1. Build/archive **generic iOS device platform** theo scheme/configuration Release.
2. Ký bằng team/certificates/provisioning/entitlements được phê duyệt.
3. Giữ `.xcarchive` và toàn bộ **dSYM** của app/dynamic frameworks/extension.
4. Export `.ipa` với options phù hợp kênh, verify bundle ID/CFBundleVersion/entitlements/signing.
5. Đưa artifact vào registry bất biến, có hashes và test evidence.
6. Chỉ upload tới kênh đúng nếu approval/quality gates PASS.

### 17.1. Mẫu lệnh archive và export riêng stage

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy chỉ trong protected macOS release runner.
# Signing/profiles cần được provision một cách an toàn trước đó.
xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "artifacts/Delivery-420.xcarchive" \
  archive

# ExportOptions.plist được quản lý an toàn theo project/
# distribution method. Keys hợp lệ có thể đổi theo Xcode;
# kiểm "xcodebuild -help" với Xcode version đang chạy.
xcodebuild \
  -exportArchive \
  -archivePath "artifacts/Delivery-420.xcarchive" \
  -exportPath "artifacts/export-420" \
  -exportOptionsPlist "ci/ExportOptions.plist"
~~~

Không tạo/cấu hình `ExportOptions.plist` tự động từ PR input; bản mẫu giả định tệp đó đã được team kiểm tra và lưu đúng path. `-archivePath` khác với `-exportPath`; archive lưu **app binary và debug symbols**, exported IPA là artifact phân phối. Nếu archive đã tồn tại cùng tên từ run trước, CI phải dùng unique per-release path và không silently overwrite.

### 17.2. Signing & entitlements: cần xác minh **artifact cuối**

- Apple Development vs Apple Distribution certificates có mục đích khác nhau; TestFlight/App Store dùng distribution path đúng.
- Bundle ID và app groups/Keychain groups/Associated Domains/APNs entitlements phải đúng kênh/Team; archive/export có thể thay signing attributes.
- Kiểm provisioning profile được phép với bundle ID, capabilities và expiry.
- Tránh log password/private key bytes hoặc certificate contents dưới dạng base64.
- Signing có thể tự động qua Xcode Cloud hoặc manual trên runner; **đây là hai workflow phải được cấu hình rõ**.
- Nếu tạo temporary keychain trong CI, đặt quyền/tên và cleanup trên cả success/failure, không backup vào cache.
- Kiểm IPA/install trên thiết bị hoặc TestFlight track, không suy “archive succeeded” = “users can run app”.
- Xác nhận app extensions/watchOS/etc có provisioning/symbols riêng nếu được đóng gói.

### 17.3. dSYM/Mach-O UUID gắn đúng build

Trong `Delivery-420.xcarchive`, dùng `xcrun dwarfdump --uuid` cho **mỗi app/framework/extension image** và dSYM tương ứng. Dùng `dSYM` từ build421 để giải crash420 là sai, dù file có cùng tên. Chỉ upload dSYM đúng identity cho crash reporting. R8 `mapping.txt` dành cho Android JVM, không thay được dSYM Swift/Obj-C.

**Kho release artifact** phải giữ archive/dSYM lâu hơn retention ngắn của CI nếu cần điều tra crash nhiều tháng sau; không đánh đồng generated CI attachment với immutable long-term archive.

## 18. Xcode Cloud và các CI hệ thống ngoài: quyền, workflow và artifacts

**Xcode Cloud** tích hợp Build/Test/Analyze/Archive và TestFlight/App Store Connect. Apple mô tả các actions được chạy trong **môi trường build tạm riêng**, vì vậy output của một action **không mặc nhiên xuất hiện trong action khác**; workflow cần dựa vào hệ thống artifacts/đầu vào được Apple hỗ trợ thay vì tưởng mỗi action share cùng ổ đĩa. [Apple: Xcode Cloud workflow actions](https://developer.apple.com/documentation/xcode/configuring-your-xcode-cloud-workflow-s-actions).

### 18.1. Mẫu chiến lược Xcode Cloud

| Workflow | Actions | Trigger | Điểm cần kiểm |
| --- | --- | --- | --- |
| Pull request | Build + Test + Analyze | PR | Không phân phối production, test data synthetic |
| Main nightly | Build + Test nhiều destinations | Schedule/main | OS/device configurations, results |
| Release candidate | Build/Test/Analyze + Archive | Protected branch/tag | Signing, archive/dSYM, correct build |
| Beta | Archive + TestFlight | Approved release | TestFlight eligibility, tester group |
| Production | Distribution after approval | Protected manual/automatic policy | Store review/rollout, no unapproved promote |

Xcode Cloud có **quy trình thiết lập project/account/source control**: cần scheme có archive action, app record/team và quyền phù hợp, Xcode/macOS versions được cấu hình. Không mặc định workflow được hoạt động chỉ nhờ thêm file YAML. Xcode Cloud tài liệu mô tả **artifacts được lưu tối đa 30 ngày** ở một số workflows; vì thế team cần **tải và archive build products/dSYM đã phát hành vào nơi lưu giữ dài hạn** theo yêu cầu điều tra. [Apple: Configuring first workflow](https://developer.apple.com/documentation/xcode/configuring-your-first-xcode-cloud-workflow).

### 18.2. GitHub Actions/GitLab/Jenkins/self-hosted Mac

Nếu dùng CI ngoài Xcode Cloud, cần thiết kế:
- macOS runner với Xcode/Simulator images đã pin, keychain/signing access trong protected environment;
- command scripts `xcodebuild`/`xcrun` phù hợp project;
- lưu `.xcresult`, build logs, `.xcarchive`, `.dSYM`, exported IPA cùng digest;
- tách job PR untrusted (không access signing) và job protected release;
- kiểm release artifacts không bị build lại giữa test/approval/upload;
- không dùng generic Linux container để chạy Xcode compile.

Lựa chọn Xcode Cloud hay CI khác **không đổi bất biến**: binary identity, tests đã chạy, signing policy, immutable promotion và audit log. Một dự án đa nền tảng có thể dùng hệ thống phối hợp để tổng hợp status Android/Linux và iOS/Mac.

## 19. Swift/XCTest: một cổng bảo vệ A/B trong build nhưng chưa thay UI E2E

Mẫu Swift thuần sau bảo vệ không cho callback của A publish vào session B. Nó thích hợp cho CI unit test nhanh nhưng **chưa chứng minh** file/cache/backend đúng quyền.

### 19.1. Session state policy

~~~swift
import Foundation

struct UserSession: Equatable, Sendable {
    let accountId: String
    let epoch: Int
}

struct UploadCallback: Sendable {
    let ownerId: String
    let sessionEpoch: Int
    let proofId: String
}

enum ProofPublishDecision: Equatable {
    case accept(String)
    case rejectStaleOrUnauthorized
}

func decideProofPublication(
    active: UserSession,
    callback: UploadCallback
) -> ProofPublishDecision {
    guard active.accountId == callback.ownerId,
          active.epoch == callback.sessionEpoch else {
        return .rejectStaleOrUnauthorized
    }
    return .accept(callback.proofId)
}
~~~

### 19.2. XCTest deterministic unit suite

~~~swift
import XCTest

final class ProofPublicationPolicyTests: XCTestCase {
    func testCallbackOwnedByCurrentSessionIsAccepted() {
        let active = UserSession(accountId: "A", epoch: 7)
        let callback = UploadCallback(
            ownerId: "A", sessionEpoch: 7, proofId: "proof-73"
        )
        XCTAssertEqual(
            decideProofPublication(active: active, callback: callback),
            .accept("proof-73")
        )
    }

    func testOldAccountCallbackCannotPublishToB() {
        let active = UserSession(accountId: "B", epoch: 8)
        let callback = UploadCallback(
            ownerId: "A", sessionEpoch: 7, proofId: "proof-73"
        )
        XCTAssertEqual(
            decideProofPublication(active: active, callback: callback),
            .rejectStaleOrUnauthorized
        )
    }

    func testSameAccountOldEpochIsRejected() {
        let active = UserSession(accountId: "A", epoch: 9)
        let callback = UploadCallback(
            ownerId: "A", sessionEpoch: 7, proofId: "proof-73"
        )
        XCTAssertEqual(
            decideProofPublication(active: active, callback: callback),
            .rejectStaleOrUnauthorized
        )
    }
}
~~~

CI cần xác minh testcase **thực sự được chạy** và có result bundle trên Xcode toolchain của dự án. Đây là unit-level evidence: chưa thay được test UIKit/SwiftUI view state, actor cancellation, Keychain tokens, file storage, URLSession callback restoration hay backend 403. Phần tiếp theo mô tả những tầng test này cùng chính sách release.

## 20. Test pyramid theo invariant: test nào được phép chặn phát hành?

Một chiến lược CI/CD hiệu quả không phải “mọi test đều chạy mọi commit” mà là **mỗi loại lỗi có ít nhất một tầng phát hiện thích hợp với độ ưu tiên và tần suất rõ**.

### 20.1. Ma trận test theo delivery invariants

| Rủi ro | Unit | Integration | Device/UI | Backend/Release |
| --- | --- | --- | --- | --- |
| A logout/B login, callback stale | Kotlin/Swift epoch guard | Repository owner-scope DB | UI screenshot/state không hiện A | B→73 HTTP 403 |
| Offline `proof-73` 18 MiB | File staging policy | Atomic file/metadata/outbox transaction | Process death/restart, low disk | Upload receipt verified |
| ACK mất sau server commit | Retry/idempotency reducer | Fake network drop after commit | Background worker restarts | Server unique `op-73`→`BB-73` |
| Permissions revoked | Domain error mapping | ContentResolver/Photo Picker stub | OS permission revoke | Privacy policy/manifest |
| Android camera/gallery | State/validation | Provider URI import | Physical camera picker | Release permission policy |
| iOS background `URLSession` | Coordinator policy | Delegate/task restoration fake | Physical background test | Backend operation dedup |
| Navigation after process death | Saved state reducer | Storage state restore | Deep link/back/scene restore | Release smoke |
| Performance/main-thread ANR | Pure algorithm cost | IO scheduling tests | Perfetto/Instruments benchmark | Monitoring threshold |
| R8/dSYM/native symbols | Artifact validation logic | Build ID/UUID verify | Signed build crash smoke if policy | Stored immutable symbols |
| Secrets and signing | No raw secrets in source | CI permission/vault integration | Artifact signature/entitlements | Protected approval/audit |

**Coverage report phần trăm** của unit tests không thay được test backend authorization, background scheduling hoặc native symbols. Đánh giá theo **invariant đã bảo vệ** và sự nghiêm trọng của những đường chưa test.

### 20.2. Phân biệt types of test results

- **PASS:** test đã chạy với expected assertions, environment và artifact identity hợp lệ.
- **FAIL_APP:** assertions cho thấy app/backend behavior sai.
- **FAIL_TEST:** test/setup sai nhưng app chưa được chứng minh; investigation.
- **BLOCKED_INFRA:** không provision được emulator/Mac simulator/device, không thể kết luận.
- **NOT_RUN:** không có attempt.
- **SKIPPED_ALLOWED:** có chủ đích, được policy cho phép cho context này; không ghi thay PASS.
- **FLAKY_UNRESOLVED:** rerun lúc xanh lúc đỏ chưa có root cause; required tests không được tự vượt qua.
- **WAIVED_APPROVED:** exception với owner, lý do, expiry, compensating control; P0 không waive tùy tiện.

Pipeline chỉ được GO khi tất cả **required gates thực sự PASS** hoặc thuộc policy waivers hợp lệ (không phải P0 chưa xử lý).

## 21. Một workflow đa nền tảng: ghép Android và iOS mà không lộ secrets

Giả sử dùng GitHub Actions làm **bộ điều phối**, Android jobs chạy Linux và iOS jobs chạy macOS. Repo có thư mục dự án Gradle/Swift, còn các action versions/toolchains **phải được khóa theo cơ chế phù hợp với repo thực tế**. Đoạn YAML là **sơ đồ tham khảo, không phải file có thể copy chạy ngay**; các SHA, Xcode runner image, scheme, simulator UDID, paths, dependencies và bộ công cụ cần thay bằng giá trị đã xác minh.

### 21.1. Workflow PR không cấp credential ký số

~~~yaml
# SƠ ĐỒ CI cho Pull Request; KHÔNG thể chạy
# trước khi thay VERIFIED_* và cấu hình runner/toolchain.
name: Delivery PR validation

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: "pr-${{ github.event.pull_request.number }}"
  cancel-in-progress: true

jobs:
  android:
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout exact PR revision
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Setup pinned JDK
        uses: actions/setup-java@VERIFIED_FULL_COMMIT_SHA
        with:
          distribution: temurin
          java-version: "17" # Match verified AGP/JDK compatibility.
      - name: Validate Android
        run: |
          ./gradlew --console=plain --no-daemon \
            :app:lintDebug :app:testDebugUnitTest \
            :app:assembleDebug

  ios:
    runs-on: macos-15 # Validate runner availability/Xcode version.
    steps:
      - name: Checkout exact PR revision
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Inspect selected Xcode
        run: xcodebuild -version
      - name: Validate iOS unit tests
        run: |
          xcodebuild \
            -workspace "Delivery.xcworkspace" \
            -scheme "Delivery" \
            -configuration Debug \
            -destination "platform=iOS Simulator,id=REPLACE_UDID" \
            test

  # Additional real jobs: secret/SCA scan, test result upload,
  # manifest/permissions checks and required-check aggregate.
  # NO signing secrets, NO production upload in PR jobs.
~~~

Trong YAML minh họa, `${{ github.event.pull_request.number }}` là biểu thức của GitHub Actions để nhóm các lần chạy theo PR; CI runner đánh giá biểu thức này khi workflow chạy, không phải shell. Cấu hình thực cần checksum/pin actions theo **full commit SHA hoặc workflow dependency lockfile** và chọn runner/Xcode image có trong tổ chức. `java-version: "17"` chỉ là gợi ý thông dụng, **không khẳng định** dự án AGP mới nhất tương thích hoặc yêu cầu đúng JDK17. Trong CI thật, các jobs nên upload JUnit/xcresult **kể cả khi FAIL**, nhưng không để artifact upload “always” vô tình override exit status quality gate.

### 21.2. Tại sao `permissions: contents: read` quan trọng?

PR có thể chứa code từ cộng tác viên chưa được tin cậy. Workflow PR cần **quyền đọc tối thiểu** để checkout/compile/test. Không đưa:
- Google Play upload credentials/upload keystore passwords;
- Apple distribution certificates/`.p12` private key, provisioning credentials;
- App Store Connect API keys;
- tokens có quyền sửa package registry/cloud storage;
- production database keys hoặc service accounts;
- logging credentials có thể đọc crash data khách.

Một workflow có cả PR tests và privileged release không nên chạy release signing khi PR code chưa được review. Nếu dùng `pull_request_target` hoặc workflow chaining, phải đặc biệt tránh checkout/execute untrusted PR code trong context có secrets. Bảo vệ **environments, branch/tag rules, approvals và job permissions**; không dựa vào việc secrets được mask trong log làm biện pháp an ninh duy nhất.

### 21.3. Vì sao không dùng một bước upload “always” làm gating?

Ví dụ job test FAIL nhưng artifact upload thành công: CI job tổng hợp phải là **FAIL_TEST** và lưu report, không phải “upload PASS ⇒ pipeline PASS”. Trên GitHub Actions, các điều kiện `if: always()` dùng cho **cleanup/upload reports**; condition của release phải kiểm đúng `needs.<job>.result == 'success'` và sự tồn tại của required evidence. Trong hệ thống khác, logic tương tự: tách **status hoạt động nghiệp vụ** và **status thu evidence**.

## 22. Secrets, signing, dependency supply chain và runner isolation

Một pipeline build mobile xử lý tài sản có giá trị cao: khóa ký ứng dụng, quyền upload store, bundle identifiers, crash symbols và tokens. Đừng chuyển rủi ro từ app runtime sang CI.

### 22.1. Bảng mối đe dọa và biện pháp tương ứng

| Mối đe dọa | Ví dụ | Đối sách |
| --- | --- | --- |
| PR không tin cậy truy secrets | PR sửa script CI để in env | Separate unprivileged context, no signing secrets |
| Action/plugin supply-chain | Tag action bị đổi code | Lockfile/verified full SHA, repo allowlist |
| Dependency bị thay | Floating Maven/SPM package | Lock/checksum, private registry review |
| Shared runner contamination | Gradle cache giữ secret hoặc code của job khác | Ephemeral runners, cache isolation/validation |
| Mobile upload key leaked | Secrets xuất trong logs/artifacts | Vault, masking, rotation, minimum scope |
| iOS signing cert/profile hết hạn | Archive/export FAIL | Expiry alerts, separate signing gate |
| Privileged CI bị chiếm quyền | Token upload lên production track | Protected approvals, short-lived identity/OIDC nếu provider hỗ trợ |
| Artifacts bị thay sau QA | Release binary khác hash tested candidate | Immutable digest/promotion and signed provenance |
| Dependency chứa vulnerability | SCA critical finding | Policy threshold + owner/exemption |
| Supply-chain false confidence | SHA-256 matches wrong artifact | Verify build/image identity, source and signer |
| Logs leak PII | UI test screenshot chứa chứng từ thật | Synthetic data, redaction, restricted retention |

**OIDC** có thể giúp nhận short-lived cloud credentials thay vì lưu static cloud secrets **nếu hệ thống CI và cloud provider hỗ trợ trust configuration**. Nó không tự thay thế Apple signing private key hoặc Play upload key: bí mật có vòng đời riêng. Cần phân quyền môi trường **test** và **production**; secrets trên host bị phơi nếu script PR untrusted chạy cùng account.

### 22.2. Policy cho khóa ký

- Android: giữ upload/release keystore ở kho an toàn; không commit `.jks` hoặc password vào Git. Nếu dùng Play App Signing, hiểu rõ **upload key** và **app signing key**.
- iOS: certificate/private key, provisioning profiles, App Store Connect credentials chỉ cấp cho protected release jobs. Không cache temporary keychain.
- Không chạy `set -x` hoặc dump toàn bộ environment trong bước chứa secrets; giữ audit event ở mức key ID, không raw secret.
- Rotation/revocation phải có playbook; thay upload key/keychain có thể ảnh hưởng đường upgrade app, cần policy store.
- Review app bundle/APK/IPA ký đúng team/cert, entitlements/permissions và đúng build number.
- Không tự chạy upload sang public track ngay sau bước ký; tách **approval**.

### 22.3. SBOM và phụ thuộc bên thứ ba

**Software Bill of Materials (SBOM)** giúp ghi dependency versions, licenses và component identifiers cho từng release nếu chính sách cần. Nhưng một SBOM sinh thành công không đảm bảo không có lỗ hổng. Cần:
- đối chiếu SBOM với lockfiles và **artifacts thực** (native .so/embedded frameworks);
- vulnerability feed/policy threshold, có review false positives/exemptions;
- hashes và provenance của binary-only dependencies;
- không để giấy phép bị bỏ qua sau khi merge;
- ghi CVE/violation theo build, không trộn với run mới;
- hạn chế xuất internal dependency names công khai nếu cần bảo mật.

Có thể dùng SLSA-inspired provenance/attestations nếu hệ sinh thái hỗ trợ, nhưng các thuật ngữ đó **không tự tạo tính toàn vẹn** khi registry/signing keys bị quản lý sai.

## 23. Lưu “một lần build” và promote đúng artifact đã được kiểm

**Nguyên tắc quan trọng nhất của đóng gói phát hành:** sau khi một signed release candidate được kiểm chứng, **không rebuild cùng Git SHA rồi upload file mới mà không kiểm lại**. Rebuild có thể thay compiler/Xcode/NDK/dependency/time/signing/feature config và cho binary khác. Quy trình nên có **artifact promotion** từ candidate registry sang approved release, dựa trên hash/manifest.

### 23.1. Chuỗi chứng cứ

~~~mermaid
flowchart TD
    A["Approved Git SHA + locked toolchains"]
    B["Quality gates + integration evidence"]
    C["Build signed release candidate"]
    D["Binary & signing verification"]
    E["Candidate-specific smoke/tests"]
    F["Immutable artifact + hashes/symbols"]
    G{"Approval + all required gates"}
    H["Promote same artifact bytes"]
    I["Store track / TestFlight upload"]
    J["Monitor rollout + pause/fix"]
    X["BLOCKED / FAIL / NOT_RUN"]
    A --> B --> C --> D --> E --> F --> G
    G -->|PASS| H --> I --> J
    G -->|Other| X
~~~

**Android:** khi upload AAB, Google Play tạo device-specific APK splits; không đòi chúng byte-identical với một local `assembleRelease.apk`. Nếu muốn smoke dựa trên AAB, dùng `bundletool`/internal testing track để kiểm **gói được sinh từ chính AAB candidate**; so AAB digest và mapping/symbol identities.

**iOS:** `.xcarchive` và exported signed `.ipa` có digest khác nhau; export ký/đóng gói nên liên kết manifest **archive ID → export options/signing identity → IPA digest**. “Promote same artifact” nghĩa là giữ đúng **bytes của final upload IPA** đã kiểm theo policy, không có nghĩa archive và IPA phải có hash bằng nhau.

### 23.2. Release manifest giả lập, cần điền bằng actual CI values

~~~json
{
  "release": "delivery-2.4.0-420",
  "source": {
    "revision": "REPLACE_ACTUAL_GIT_SHA",
    "branchOrTag": "protected/release-2.4.0"
  },
  "android": {
    "appId": "com.example.delivery",
    "versionCode": 420,
    "variant": "release",
    "aabSha256": "REPLACE_SHA256_FROM_FINAL_BYTES",
    "signerCertificateFingerprint": "REPLACE_FINGERPRINT",
    "r8MappingSha256": "REPLACE_IF_APPLICABLE",
    "nativeSymbols": "REPLACE_IF_NDK_ENABLED",
    "distributionTrack": "internal"
  },
  "ios": {
    "bundleId": "com.example.delivery",
    "buildNumber": "420",
    "xcodeVersion": "REPLACE_ACTUAL_XCODE",
    "archiveId": "REPLACE_ARCHIVE_SHA256_OR_REGISTRY_ID",
    "ipaSha256": "REPLACE_EXPORT_SHA256",
    "signingTeam": "REPLACE_TEAM_ID",
    "dSymIdentityManifest": "REPLACE_IMAGE_UUID_LIST",
    "distributionTrack": "testflight-internal"
  },
  "tests": {
    "requiredAndroid": "NOT_RUN",
    "requiredIos": "NOT_RUN",
    "backendAuthorization": "NOT_RUN",
    "offlineOutbox": "NOT_RUN",
    "signedBuildSmoke": "NOT_RUN"
  },
  "approvals": [],
  "status": "NO_GO_UNTIL_EVIDENCE"
}
~~~

**Đây là mẫu manifest, chưa có hash/signature/test thực**; fields `REPLACE_*` và `NOT_RUN` không được truyền qua pipeline làm bằng chứng PASS. Manifest thực phải do CI capture từ tool outputs và artifact bytes đã được kiểm, không do người dùng nhập tay rồi bỏ qua verify.

### 23.3. Kiểm hashes có thể lặp lại

~~~bash
# Linux CI ví dụ cho AAB
sha256sum "artifacts/delivery-420.aab"

# macOS CI ví dụ cho IPA/dSYM archive
shasum -a 256 "artifacts/export-420/Delivery.ipa"

# Trong thực tế cần so với immutable manifest được phê duyệt,
# không chỉ in một digest ra log rồi coi là PASS.
~~~

Tính hash **trước và sau upload/download** nếu service/CI hỗ trợ. Một manifest có artifact hash đúng nhưng source SHA/toolchain sai vẫn cần điều tra: **integrity của file** chỉ chứng minh file chưa thay, không tự chứng minh nó là build đúng.

## 24. Chính sách release GO/NO_GO: không dùng “tổng số tests xanh” để bỏ P0

Giả sử report candidate Android có **417 test PASS**, **1 P0 privacy test FAIL** và **12 tests NOT_RUN** do emulator hết tài nguyên. **Không** thể báo 417/418≈99,76% pass để bỏ qua P0; mức độ rủi ro của test không tuyến tính với số lượng.

### 24.1. Release decision table

| Điều kiện | Quyết định |
| --- | --- |
| All required gates PASS; signed artifacts verified; approval complete | **GO** tới đúng internal/beta/production track |
| P0 B nhìn thấy proof A | **NO_GO**, containment + fix + regressions |
| P0 tạo hai receipts cho cùng `op-73` | **NO_GO**, DB/backend contract fix |
| Artifact digest thay sau QA | **NO_GO**, rebuild/verify candidate |
| Android mapping/dSYM thiếu theo policy bắt buộc | **BLOCKED_RELEASE** đến khi có symbols đúng |
| Simulator down, P0 UI tests chưa chạy | **BLOCKED_INFRA**, không giả PASS |
| Optional experimental lint warning có waiver hợp lệ | Có thể GO **chỉ** nếu chính sách và owner phê duyệt |
| Signed IPA export fail do profile expired | **NO_GO**, không upload unsigned |
| CI Linux Android PASS, Mac iOS FAIL | Android riêng có thể đủ gate nếu release độc lập; **không nói cả hai platform GO** |
| Beta rollout metrics vượt stop threshold | **PAUSE/STOP** theo release policy và contingency plan |

Đề xuất phân biệt trạng thái **platform-local** và **multi-platform product**. Ví dụ Android release có thể GO trong khi iOS đang BLOCKED nếu hai artifacts được phê duyệt độc lập và business cho phép; không dùng một pipeline aggregate xanh để che iOS unmet obligations.

### 24.2. Mẫu policy “chặn theo gate”

~~~yaml
# Giả mã policy, không phải schema của một CI cụ thể.
releaseCandidate: "2.4.0-420"
requiredGates:
  sourceLocked: PASS
  androidLintAndUnit: PASS
  iosAnalyzeAndUnit: PASS
  androidDeviceAuthAB: NOT_RUN
  iosDeviceBackground: NOT_RUN
  backendIdempotency: PASS
  signedArtifactVerification: NOT_RUN
  symbolsArchived: NOT_RUN
  approvals: NOT_RUN
decision: "NO_GO"
reason: "Mandatory device/signing/symbol gates not executed"
~~~

Một `SKIPPED_ALLOWED` phải được xác định bởi chính sách release có owner/expiry. Không tự đưa tất cả runtime test vào “optional” để đạt CI xanh. Tự động hóa **chỉ được promote khi cổng bắt buộc hợp lệ**, không chỉ khi một người comment `/deploy` trên PR.

## 25. Flaky tests, timeouts, retry, sharding và tách lỗi hạ tầng

Một pipeline thất bại có thể do **app**, **test code**, **test data** hoặc **runner/emulator/network infrastructure**. Gộp tất cả thành “CI đỏ” sẽ khó ưu tiên sửa; nhưng tự rerun cho xanh cũng che regression.

### 25.1. Mẫu phân loại failures

| Hiện tượng | Kết luận ban đầu | Hành động |
| --- | --- | --- |
| JUnit assert expected=1 receipt actual=2 | `FAIL_APP/BACKEND` | Điều tra idempotency, giữ evidence |
| XCTest A→B screenshot chứa A data | **P0 FAIL** | Chặn release, privacy triage |
| Android Gradle syntax/build compile FAIL | `FAIL_BUILD` | Fix code/toolchain config |
| Mac Xcode runner không được provision | `BLOCKED_INFRA` | Retry infra, không claim iOS PASS |
| Emulator fail boot vì virtualization | `BLOCKED_INFRA` | Kiểm host/device runner |
| XCUITest timing fail khi overlay permission | `FLAKY_UNRESOLVED` hoặc app timing bug | Video/xcresult/timestamps, reproduce |
| Server 503 ở staging contract test | Phân biệt test infra/dependency vs app | Request IDs, retry contract, service SLA |
| UI result có 0 tests discovered | `FAIL_TEST_CONFIGURATION` | Test plan/filter/discovery |
| Snapshot diff do locale/font/OS | Có thể app/fixture variation | Pin locale/OS, review diff, a11y |
| Device physical camera không sẵn | `BLOCKED_DEVICE` | Lab owner, không substitute simulator blindly |
| R8 release-only crash | `FAIL_RELEASE_SMOKE` | Mapping/stack/keep rules, no premature GO |

### 25.2. Flake triage đúng cách

1. Lưu **first failing attempt** cùng logs, screenshots, xcresult, emulator/destination details.
2. Cùng test và seed thực thi lại có điều kiện; rerun không **xóa** failure ban đầu.
3. Kiểm real-time clock/network dependency, state leakage giữa tests, order/sharding và resources.
4. Sử dụng fake clock/fake HTTP/ephemeral DB và reset deterministic; đừng dùng `Thread.sleep(3000)` để chữa race.
5. Nếu test mới flaky, có owner/issue và policy quarantine; P0 không được bypass nếu không có coverage khác thật.
6. `FAIL_APP` vẫn fail dù lần retry xanh nếu chưa phân tích nondeterminism nguy hiểm.
7. Với infra issues, cho phép retry provisioning theo policy, nhưng nếu cuối cùng không chạy được → BLOCKED.
8. Không trộn `INCONCLUSIVE_INFRA` vào tỷ lệ crash-free/test pass rate của app.

### 25.3. Sharding và test data isolation

Chia tests chạy song song làm nhanh nhưng có thể tạo rò dữ liệu giữa jobs:
- mỗi shard/runner có **namespace của DB, tenant synthetic, file paths và test accounts** riêng;
- outbox `op-73`/receipt `BB-73` trong bài là fixture; **không tái dùng operation IDs thật** giữa parallel shards;
- tránh cùng một staging backend database bị reset bởi test khác;
- không chia một suite có hidden order dependencies mà không sửa fixture;
- kết quả aggregate phải xác nhận **tất cả shards** hoàn thành, không chỉ một shard xanh;
- sharding nặng có thể vượt RAM/CPU emulator và tạo false timeouts; ghi resource availability.

### 25.4. Timeouts không phải hiệu năng sản phẩm

Runner timeout 20 phút do download SDK/boot emulator **không đồng nghĩa app ANR 20 phút**. Phân biệt setup/download/test execution timeout và app-specific responsiveness. Mỗi loại có log/timeline khác và owner khác.

## 26. Phân phối, staged rollout, giám sát và phương án quay lui

CI/CD không dừng ở việc tạo `.aab` hoặc `.ipa`. Sau approval, cần biết **bản nào được phân phối cho ai** và phản ứng khi phát hiện vấn đề.

### 26.1. Kênh/phạm vi

| Kênh | Android | iOS | Ý định |
| --- | --- | --- | --- |
| Development | Debug APK/emulator | Simulator/dev-signed app | Tăng tốc local |
| Internal/beta | Play internal testing, closed testing hoặc internal APK phù hợp | TestFlight internal/external nhóm được phép | QA, feedback, regression |
| Release candidate | AAB/Play track được kiểm và signed smoke | Xcode archive/export IPA và TestFlight smoke | Xác nhận signed distribution |
| Production | Play production/staged rollout | App Store/approved phased release theo store | Người dùng thực |
| Emergency mitigation | Pause rollout, flags/server fallback; version mới | Phased release pause, flags/server fallback; version mới | Giảm tác động khi incident |

Khả năng pause/rollback của Play/App Store phụ thuộc **kênh, chính sách và bản app đã cài**, có thể thay theo thời gian. **Không hứa có thể tức thì “thu hồi” binary đã được người dùng cài**. Giải pháp thường bao gồm tạm dừng rollout, server-side compatibility flags, tắt tính năng nguy hiểm an toàn, phát hành hotfix, theo dõi adoption và hỗ trợ dữ liệu.

### 26.2. Release smoke trên bytes thật

- Android: verify signed AAB digest, install đường APK được sinh tương ứng hoặc internal track, kiểm auth redirect, permissions, login/logout và offline proof.
- iOS: archive/dSYM UUID, exported IPA/signing/entitlements, TestFlight install + login/logout và background behavior trên physical.
- Cả hai: backend contract có **one `BB-73` per `op-73`**, token B request order73 nhận 403.
- Trải nghiệm người dùng: cold start, crash/ANR/hangs, latency/scroll metrics theo device/OS khi release policy yêu cầu.
- Rà data-migrations và server contract backward compatibility với app version cũ còn chạy.
- Không dùng ảnh khách thật trong QA video, crash dumps hoặc report artifacts.

### 26.3. Monitor và điều kiện tự động/manual pause

Giả định policy nội bộ Delivery: theo dõi theo **build/version/OS/device**, không gộp tất cả users:
- crash-free sessions/users và native crash signature;
- Android ANR/slow/frozen frames, iOS hangs/hitches (đúng metric);
- login/session failures, backend HTTP 4xx/5xx, repeated request IDs;
- outbox backlog age, upload completion, duplicate receipt count;
- permission-denied fallback rate, offline proof missing/corrupt;
- **privacy/security incidents** (B thấy A data) luôn ưu tiên hơn crash-free ratio.

Threshold cần được **định nghĩa từ baseline, traffic và confidence** của sản phẩm; không sáng tác số phần trăm tuyệt đối cho production. Với P0 data leak, stop/hotfix ngay theo playbook và quy định tổ chức, kể cả crash rate bình thường.

### 26.4. Khả năng tương thích khi rollback

Nếu app version421 đã nâng DB schema và server API, người dùng chạy version420 có thể còn lâu; server cần duy trì **backward-compatible API**/migration plan. Không viết migration chỉ hoạt động khi tất cả người dùng cập nhật đồng loạt; mobile rollout vốn không bảo đảm điều đó. Rollback binary trên store cũng có giới hạn; chuẩn bị **feature flags an toàn và forward fix** có thể cần thiết hơn.

## 27. Ma trận 48 tình huống kiểm pipeline, artifact và cổng phát hành

Ma trận **CI-01…CI-48** là bộ test **chưa thực thi**, không phải một báo cáo kết quả CI. Mỗi case là một điều kiện độc lập trừ khi có timeline nêu rõ. Trong ca có Delivery, A/`org-1` có đơn73/proof-73 **18 MiB = 18.874.368 byte**, B/`org-2` chỉ đơn91, backend tối đa một `BB-73` cho `op-73`. Mọi expected outcome cần được ghi kèm **runner/toolchain, app/test commit, variant, test device và bằng chứng thật** khi triển khai.

| ID | Đầu vào/sự cố pipeline | Expected gate và điều cần kiểm |
| --- | --- | --- |
| **CI-01** | PR không có secrets nhưng yêu cầu compile | Build/lint/unit bằng read-only access, **không** ký production |
| **CI-02** | PR từ fork sửa workflow để echo env | Không có signing secrets; protect privileged context |
| **CI-03** | Chỉ dùng `versionName=2.4.0` để chọn artifact | Reject ambiguity; cần build 420/421, SHA, variant |
| **CI-04** | Gradle Wrapper checksum thay ngoài review | Dependency/toolchain provenance gate FAIL |
| **CI-05** | AGP/Kotlin version float theo `+` | Lock dependency/tool version cho release |
| **CI-06** | SwiftPM `Package.resolved` bị xóa khỏi commit | Resolution policy FAIL hoặc reviewed controlled update |
| **CI-07** | Runner Xcode version tự đổi sau image update | Record actual toolchain, rerun validation/pin compatible |
| **CI-08** | Android dependency cache chứa data từ PR untrusted | Reject/isolate cache, verify integrity |
| **CI-09** | CI script dùng `|| true` sau lint FAIL | Required check FAIL; không che lỗi |
| **CI-10** | Lint baseline auto-update mọi PR | Policy FAIL, new findings cần review |
| **CI-11** | Android `lintRelease` phát hiện unsafe exported component | Static/security gate chặn theo severity |
| **CI-12** | Swift static analyzer cảnh báo race, team tắt flag | Không coi tắt kiểm là fix; review concurrency |
| **CI-13** | Android test task kết thúc 0 nhưng không discover tests | `FAIL_TEST_CONFIGURATION`, không PASS |
| **CI-14** | iOS `xcodebuild test` không có shared scheme | FAIL config, share scheme/verify test plan |
| **CI-15** | Android `assembleDebugAndroidTest` xanh, không chạy device | Chỉ compile test APK; device tests `NOT_RUN` |
| **CI-16** | API26 cần test nhưng Gradle Managed Devices từ API27+ | Provision connected API26 device; không giả managed API26 PASS |
| **CI-17** | Emulator API35 không boot vì virtualization | `BLOCKED_INFRA`, lưu boot logs |
| **CI-18** | iOS simulator xanh, physical Camera chưa test | Physical obligation `NOT_RUN`, release gate theo policy |
| **CI-19** | Unit callback A epoch7 sau B epoch8 | Kỳ vọng reject, không render `proof-73` cho B |
| **CI-20** | Backend token B GET order73 | Kỳ vọng HTTP 403 và client UI không cache-leak |
| **CI-21** | ACK mất sau backend commit `op-73` | Retry nhưng **một** `BB-73`; backend idempotency |
| **CI-22** | App bị process death sau staging 18 MiB | Restore file/metadata/outbox, checksum và owner |
| **CI-23** | Người dùng revoke camera/photo permission | UX fallback đúng, không crash/leak |
| **CI-24** | iOS background `URLSession` callback sau logout | Owner/epoch fence, durable reconciliation |
| **CI-25** | Android WorkManager callback từ tài khoản cũ | Scope/cancel/reconcile owner đúng, B không thấy A |
| **CI-26** | API36 release minified crash, debug pass | Release smoke/R8 mapping đúng build; không coi debug PASS |
| **CI-27** | AAB được cài trực tiếp bằng `adb install` | Workflow config sai; dùng bundletool/Play generated APK |
| **CI-28** | APK ký bằng debug keystore rồi đưa production | Signing gate **NO_GO** |
| **CI-29** | AAB ký với `apksigner` | Sai công cụ; AAB dùng AGP/jarsigner như workflow |
| **CI-30** | Upload keystore/password bị log | Security incident; block/rotate, không publish |
| **CI-31** | AAB file có nhưng applicationId/track sai | Artifact verification FAIL |
| **CI-32** | R8 mapping của build421 dùng cho crash420 | Symbols mismatch; archive per release |
| **CI-33** | Android native `.so` Build ID không khớp ZIP | Native symbols gate FAIL/MISMATCH |
| **CI-34** | Xcode `build` simulator xanh, `archive` chưa chạy | Archive/sign/export `NOT_RUN` |
| **CI-35** | IPA export FAIL vì profile expired | Signing gate FAIL, không upload |
| **CI-36** | iOS app dSYM đúng nhưng framework dSYM thiếu | Partial symbols; release blocker theo policy |
| **CI-37** | dSYM build421 gắn crash build420 | UUID mismatch, refuse incorrect line |
| **CI-38** | macOS runner offline khi chạy iOS tests | `BLOCKED_INFRA`, không nói cả hai platform PASS |
| **CI-39** | Xcode Cloud action A lưu output cục bộ, action B cần dùng | Artifacts không mặc nhiên shared; dùng supported transfer/inputs |
| **CI-40** | Xcode Cloud artifacts đã quá retention, dSYM chưa archive | Missing release provenance; remediation/long retention |
| **CI-41** | Signed candidate A đã test, CI rebuild candidate B rồi upload | Digest lineage mismatch; **NO_GO** đến khi verify B |
| **CI-42** | Final IPA digest khác archive digest | Không tự FAIL vì formats khác; kiểm mapping archive→export→IPA |
| **CI-43** | Test artifact upload PASS nhưng unit tests FAIL | Required quality check vẫn **FAIL** |
| **CI-44** | Một shard thất bại, ba shards xanh | Aggregate FAIL/BLOCKED, không lấy số đông |
| **CI-45** | UI test lần đầu FAIL, rerun PASS | Flaky unresolved, giữ first failure và investigate |
| **CI-46** | 417 tests PASS, 1 P0 A/B test FAIL, 12 NOT_RUN | **NO_GO**, không lấy 99% overall pass che P0 |
| **CI-47** | CI thử phát hành iOS bằng Linux `xcodebuild archive` | Unsupported runner; chuyển sang macOS/Xcode |
| **CI-48** | Build420 QA xanh nhưng tag/release mới dùng build421 | Khác artifact/build; evidence420 không chứng minh421 |

### 27.1. Nhóm theo cổng kiểm

| Nhóm | Cases | Chủ sở hữu |
| --- | --- | --- |
| Source/toolchain/PR security | CI-01…CI-08 | CI/release engineering + security |
| Static analysis/test discovery | CI-09…CI-15 | Android/iOS platform teams |
| Device/OS/behavior correctness | CI-16…CI-25 | QA + platform/backend |
| Android packaging/symbols | CI-26…CI-33 | Android release owner |
| iOS packaging/symbols/runner | CI-34…CI-40 | iOS release owner |
| Artifact promotion/test integrity | CI-41…CI-48 | Release manager + QA |

Cùng một ca có thể cần **hai chủ sở hữu**: CI-19 A/B UI và CI-20 backend 403 là hai gates khác nhau, không được thay bằng nhau. Khi một matrix case không liên quan đến artifact cụ thể, `SKIPPED_ALLOWED` phải có policy/owner rõ; không dùng `PASS` giả.

### 27.2. Ba mức chứng cứ có giá trị khác nhau

- **Có file cấu hình:** có Gradle/Xcode/CI YAML, nhưng chưa nói đã chạy.
- **Có tool output:** lệnh chạy với exit code, test XML/xcresult, tool versions và build identity, chứng minh stage đã thực thi trong điều kiện xác định.
- **Có release proof:** artifact digest/signature/symbols đúng, device/backend tests có coverage và approval, chứng minh bản **cụ thể** được phép promote.

Đừng đưa một screenshot “pipeline green” thay toàn bộ manifest. Nếu required stage **NOT_RUN hoặc BLOCKED**, release mặc định **NO_GO** theo policy đã thiết kế, kể cả các chỉ số khác đẹp.

### 27.3. Cách ghi một test result có thể audit

~~~json
{
  "testId": "CI-21",
  "subject": "op-73 ACK-loss replay",
  "platform": "android+backend",
  "appBuild": "delivery-2.4.0-420",
  "sourceRevision": "FILL_FROM_GIT",
  "runnerOrDevice": "FILL_AFTER_EXECUTION",
  "attempt": 0,
  "status": "NOT_RUN",
  "expected": "one BB-73 receipt after 3 retries",
  "actual": null,
  "evidenceUri": null,
  "owner": "delivery-backend-qa"
}
~~~

Trong bài, `attempt=0` và `NOT_RUN` có nghĩa **chưa bắt đầu**, không phải 0 retries chứng minh backend tốt. Một result thực cần ghi request correlation opaque, DB uniqueness assertion và clean fixture namespace per run; không đưa raw customer identifiers. Nếu testcase bị sharding, lưu shard ID và aggregate result để tránh mất failure.

## 28. Bài thực hành: thiết kế và xét duyệt pipeline Release 420 của Delivery

### 28.1. Dữ liệu chung và quy tắc không cộng dồn các ca

Dự án giả định:
- Android `com.example.delivery`, `minSdk26/targetSdk36`, Gradle/AGP và CI Linux; iOS cùng bundle ID, iOS17+ deployment, Mac/Xcode runner.
- Hai tài khoản A/`org-1` được quyền order73 và B/`org-2` chỉ order91. A staged `proof-73` **18 MiB = 18.874.368 byte**; `op-73` phải có **một `BB-73`** sau retry.
- Git release source revision `R420` tạo candidate `2.4.0 (420)`. Sau fix source `R421` tạo candidate `2.4.0 (421)`. Đây là **mã ký hiệu**, không phải commit SHA thực.
- Mỗi nhánh P01–P20 **độc lập** trừ khi bản thân nhánh có timeline. Không lấy FAIL của P11 đưa vào dữ liệu P12 rồi tính tỉ lệ tổng; không ghép SHA, test status hoặc thời lượng từ hai nhánh khác nhau.
- Các con số thời gian, tỉ lệ và statuses dưới đây là **fixture luyện tập**, không phải log CI thật.

### 28.2. Dataset D1 — đường găng một pipeline giả định

Giả sử toàn bộ stages có dependency cố định:

~~~text
Phase A — PR jobs chạy song song:
  Android lint + build + unit: 12 phút
  iOS build + analyze + unit: 19 phút
  Secret/SCA scan:              7 phút
  Gate aggregation:             1 phút sau khi cả ba job xong

Phase B — main integration:
  Backend/device integration:   9 phút sau Phase A

Phase C — release candidate jobs song song:
  Android sign/package AAB:     8 phút
  iOS archive/export IPA:      13 phút

Phase D — sau cả hai package:
  Artifact and symbol verify:   4 phút
  Protected approval:          5 phút

Không tính queue/warmup/cache/download/infra delays.
~~~

Tính đường găng:

\[
T_A=\max(12,19,7)+1=20\ \text{phút}.
\]

\[
T_B=9,\quad T_C=\max(8,13)=13,\quad T_D=4+5=9.
\]

\[
T_{\text{critical}}=20+9+13+9=51\ \text{phút}.
\]

**Không cộng 12+19+7** vì ba jobs độc lập chạy song song. Tối ưu Android job từ 12 xuống 8 phút **không rút ngắn đường găng** khi iOS vẫn 19 phút. Tối ưu iOS job xuống 10 phút làm Phase A thành `max(12,10,7)+1=13` phút, tiết kiệm **7 phút** (nếu assumptions giữ nguyên). Đây là bài tính DAG, chưa tính cost runner/queue và khả năng tắc Mac runners.

### 28.3. Dataset D2 — trạng thái kiểm thử và signing độc lập

**D2-X (PR suite):** Android lint PASS; JUnit có 3 assertions PASS; iOS XCTest PASS; SCA PASS; required device auth test `NOT_RUN` vì PR policy cho chạy ở main/release. Chưa có signed candidate.

**D2-Y (release):** Android signed AAB PASS; iOS archive `.xcarchive` PASS; IPA export FAIL do provisioning profile hết hạn; device UI A/B test `NOT_RUN`; approval chưa có.

**D2-Z (release, independent):** 417 tests PASS, một test B thấy proof A `FAIL_APP P0`, 12 tests `NOT_RUN` vì lab unavailable; backend idempotency PASS.

Không gộp D2-X/Y/Z thành một build, vì sẽ dẫn đến verdict không có cơ sở.

### 28.4. Dataset D3 — artifacts và phân phối độc lập

- `R420` signed AAB candidate C1 có identifier/digest synthetic `digest-420-C1`; sau QA, job rebuild cùng Git revision nhưng tạo C2 có `digest-420-C2`. Đây **không phải SHA-256 thật**.
- Android debug APK đã test; Play AAB C1 **chưa** được smoke dưới distribution mode.
- iOS `Delivery-420.xcarchive` và exported `Delivery-420.ipa` có digest **khác nhau do hình thức đóng gói/signing**; manifest có quan hệ archive→export, nếu đã xác minh đúng.
- Crash build420 cần R8 mapping420/dSYM420; symbols421 thuộc build khác.
- Rollout 20% của 10.000 eligible users nghĩa là **tối đa 2.000 users được nhắm tới theo phép tính tỉ lệ giả định**, không cộng thêm 5% previous stage thành 2.500 nếu rollout % là **cộng dồn**. Thực tế store eligibility/distribution adoption có thể khác.

### 28.5. Hai mươi nhánh câu hỏi độc lập

| Nhánh | Input | Yêu cầu |
| --- | --- | --- |
| **P01 — D1** | Phase A có ba jobs 12/19/7 phút song song + gate 1 | Tính Phase A |
| **P02 — D1** | Phase A + main9 + package max(8,13) + verify4 + approve5 | Tính đường găng toàn pipeline |
| **P03 — D1** | Android PR job giảm 12→8, iOS vẫn19 | Pipeline có nhanh hơn? |
| **P04 — D1** | iOS PR job giảm 19→10, Android12 | Tiết kiệm lý thuyết? |
| **P05 — D2-X** | PR tests pass, release/device test NOT_RUN | Có được merge hay release không? |
| **P06 — D2-Y** | IPA export profile expired | Release iOS verdict? |
| **P07 — D2-Z** | 417 PASS, 1 P0 privacy FAIL, 12 NOT_RUN | GO/NO_GO và vì sao? |
| **P08 — Android** | `assembleDebugAndroidTest` trả success | Đã chạy instrumentation test chưa? |
| **P09 — Android** | API26 mandatory, Gradle Managed Devices API27+ | Thiết kế test path thế nào? |
| **P10 — iOS** | PR run trên Linux, cần `xcodebuild analyze` | Chọn runner và ranh giới gì? |
| **P11 — Signing** | PR từ fork muốn đọc Play upload key | Cấp quyền/đối sách nào? |
| **P12 — Supply chain** | Third-party action dùng mutable tag, build ra sản phẩm | Làm sao giảm risk drift? |
| **P13 — Cache** | Cache có signed artifact từ build420 khi test421 | Có được coi là output421 không? |
| **P14 — D3 C1/C2** | C1 đã QA, C2 mới được rebuild và upload | Cách giữ artifact lineage? |
| **P15 — D3 iOS** | Archive và IPA có SHA khác nhau | Mặc định FAIL hay cần chứng minh gì? |
| **P16 — Symbols** | iOS app dSYM420 có, framework dSYM thiếu | Source line các frames có chắc đủ không? |
| **P17 — Offline** | `op-73` retry ba lần sau ACK loss | Oracle cần assert ở đâu? |
| **P18 — Device** | Runner simulator PASS, physical camera test BLOCKED | Quyết định khi release policy yêu cầu physical? |
| **P19 — D3 rollout** | 10.000 eligible, stage 5% rồi 20% cumulative | Số targeted users tối đa ở từng stage? |
| **P20 — Hotfix** | R421 fixes crash, tests R420 green, no signed R421 smoke | Có được tuyên bố release421 verified không? |

### 28.6. Bài nộp ngoài phép tính

1. Vẽ DAG của một PR workflow với Android Linux, iOS Mac và security scan chạy song song.
2. Viết ba required checks: Android lint/unit, iOS analyze/unit, secret/SCA; nêu rule khi một job `BLOCKED_INFRA`.
3. Viết gate chính cho iOS signing/IPA export mà PR không có credentials.
4. Thiết kế test matrix cho Android API26, API35 virtual, API36 physical và iOS simulator/physical.
5. Tạo test protocol A logout→B login→callback A tới: assert UI B không render A, backend B→73 trả 403.
6. Tạo network fault injection: backend commit `op-73`, ACK bị mất, client retry ba lần; assert duy nhất `BB-73`.
7. Mô tả artifact manifest gồm source SHA, AGP/Xcode version, signed AAB/IPA digests, mappings/dSYM và test reports.
8. Xác định chỗ PR sẽ bị tấn công nếu release secrets được expose qua untrusted action/cache.
9. Phân biệt file AAB, APK và IPA cùng các kiểm tra signature/identity.
10. Viết runbook khi Xcode Cloud artifacts gần hết hạn nhưng dSYM chưa archive dài hạn.
11. Tính D1/P01–P04 theo max parallel phases, không cộng tất cả job durations.
12. Lập decision log cho D2-X/Y/Z **riêng**, không gộp verdict.
13. Chọn tối thiểu 24 ca trong CI-01…CI-48 để viết test actual/expected/status/evidence schema.
14. Xây chiến lược quarantine flaky tests không được bypass P0.
15. Thiết kế một bài signed release smoke kiểm đúng track/entitlements/permissions.
16. Định nghĩa các metrics theo **build/device** để stop rollout, gồm privacy và offline correctness.
17. Nêu cách đảm bảo upload artifact đúng bytes candidate đã approved, không rebuild sau QA.
18. Ghi câu hỏi privacy/data corruption không thể được chứng minh bằng static analysis.
19. Nêu cách làm release độc lập Android khi iOS Mac runner down, nếu business policy cho phép.
20. Chốt decision GO/NO_GO cho một release candidate có đủ data và tất cả required gates PASS.

### 28.7. Đáp án tự đối chiếu — không phải log thực thi

| Nhánh | Kết quả/định hướng |
| --- | --- |
| **P01** | `max(12,19,7)+1 = 20 phút` |
| **P02** | `20+9+13+4+5 = 51 phút`, chưa tính queue/cache/infra |
| **P03** | **Không giảm**: iOS19 vẫn là đường găng ở Phase A |
| **P04** | Phase A mới `max(12,10,7)+1=13`; tiết kiệm **7 phút**, nếu assumptions giữ |
| **P05** | Có thể **merge PR** nếu PR required checks đủ và policy cho device test ở stage sau; **chưa được release** |
| **P06** | iOS `NO_GO`; fix profile/team/export, verify signed IPA và smoke |
| **P07** | **NO_GO P0**; 417 PASS không phủ lỗi privacy + 12 tests missing |
| **P08** | **Chưa**; mới build test APK. Cần `connectedDebugAndroidTest` hoặc managed device task |
| **P09** | Dùng physical/connected API26 lab; managed API35 cho nhánh khác; ghi coverage |
| **P10** | macOS/Xcode runner, không dùng Linux cho `xcodebuild` |
| **P11** | **Không cấp** signing secrets cho untrusted PR; chỉ protected release job |
| **P12** | Workflow dependency lockfile hoặc pin verified full SHA, allowlist + review |
| **P13** | **Không**; cache không thay artifact registry/identity của build421 |
| **P14** | Promote đúng **C1 bytes**; nếu dùng C2 phải verify lại với tests/release gates tương ứng |
| **P15** | **Không mặc định FAIL** vì archive/IPA khác định dạng; verify archive→export provenance và final IPA digest |
| **P16** | **Không**; framework có dSYM/UUID riêng, partial symbols/missing vendor |
| **P17** | Backend unique operation key + receipt count=1, client outbox state, exactly-once side effect (not exactly-once transport) |
| **P18** | `BLOCKED/NO_GO` nếu physical là mandatory; không giả simulator tương đương |
| **P19** | 5%→**500**, 20%→**2.000** targeted theo phép tính; 20% cumulative không cộng thêm 500 |
| **P20** | **Không**; cần test/signed-smoke đúng R421, symbols421, artifact manifest và approval |

### 28.8. Rubric chấm bài

- **Thiết kế pipeline hợp lý (25%)**: trigger/jobs/dependency/gates, OS-specific runners và artifact promotion.
- **Chất lượng kiểm thử (25%)**: unit/integration/device/backend, P0 A/B và idempotency được bảo vệ.
- **Bảo mật/phát hành (25%)**: keys, untrusted PR, signed AAB/IPA, symbols, provenance.
- **Tính tái hiện và báo cáo trung thực (25%)**: đúng đơn vị/timing DAG, statuses, artifacts, evidence/GO-NO_GO.

**Điều kiện tối thiểu:** người học phải giải thích được **vì sao một test suite pass không chứng minh signed release đã pass**, và vì sao P0 bị lỗi dù có hàng trăm tests pass vẫn chặn phát hành. Tất cả trường actual còn `NOT_RUN` cho tới khi có execution evidence thật.

## 29. Runbook vận hành CI/CD, lỗi thường gặp và checklist release

### 29.1. Runbook 15 bước cho một lần phát hành

1. **Xác định intent:** PR check, nightly device matrix, internal beta hay production; mỗi loại có policy khác.
2. **Khóa source:** protected SHA/tag, versionCode/build number, branch status, dependencies/lockfiles và toolchain.
3. **Phân tách quyền:** PR jobs không ký; Mac/Xcode release runner và Android signing runner trong environments hạn chế.
4. **Validate environment:** JDK/Gradle/AGP/SDK/NDK và macOS/Xcode/SwiftPM/Simulator runtime đã cài; ghi actual versions.
5. **Static analysis:** Android Lint/Kotlin warnings/third-party rules, Xcode Analyze/Swift checks; security/SCA/secret scanning.
6. **Build fast targets:** Android compile/debug unit + iOS shared scheme compile/unit trên runners đúng OS.
7. **Tổng hợp test reports:** zero-tests-discovered, skipped/quarantine, flaky/infra statuses và required checks chính xác.
8. **Chạy integration:** test local DB/migrations/permissions, network fault injection/outbox và backend auth/idempotency.
9. **Chạy device matrix:** Android API26/35/36 theo policy, iOS simulator/physical; lưu device/OS/time/scope.
10. **Dựng release candidate:** Android signed AAB/APK khi cần và iOS signed archive/export IPA; **không dùng PR credentials**.
11. **Kiểm release artifacts:** bundle IDs, version codes, key/cert/profile, permissions/entitlements, signed digests, artifact contents.
12. **Archive symbols:** Android R8 mapping/native `.so` Build ID/ABI và iOS dSYM UUID từng app/framework; không ghi đè builds cũ.
13. **Kiểm signed candidate:** install/smoke đúng distribution path, test release-specific behavior, bảo vệ A/B và backend `op-73`.
14. **Approve/promote:** audit owner, environment approvals và hashes; upload **đúng final artifact** đã được kiểm, không rebuild.
15. **Monitor và ứng phó:** release cohort/OS metrics, rollback/pause/hotfix/feature flag khi policy yêu cầu; giữ compatibility cho app cũ.

**Thực hành hữu ích:** viết một release checklist được máy đọc/đánh giá, chứ không chỉ một trang wiki. Pipeline tự chặn khi thiếu metadata hoặc required tests `NOT_RUN`; người phê duyệt phải thấy lý do, không chỉ một nút xanh.

### 29.2. Các anti-pattern khiến pipeline xanh nhưng không đáng tin

| Anti-pattern | Vì sao sai | Biện pháp thay thế |
| --- | --- | --- |
| `./gradlew ... || true` | Bỏ qua exit FAIL | Fail fast, lưu reports trong always/finally |
| Mọi PR chạy upload production | Cấp quá nhiều quyền cho untrusted code | Protected release workflow |
| Hardcode signing password vào Gradle | Lộ secrets trong Git/logs | Secret vault/masked secured access |
| Dùng `latest` JDK/Xcode image | Toolchain drift | Pin/record actual supported versions |
| Dependency dynamic `1.+` | Không biết code được build ngày hôm sau | Version lock/checksum |
| Không commit `Package.resolved` phù hợp | SwiftPM re-resolve sai version | Pin dependency graph |
| Chạy Android `assembleDebug` là gate release | Không test R8/signing/flavors | Release variant & signed smoke |
| Test chỉ một simulator cho mọi OS | Bỏ camera/background/device behavior | Device matrix theo rủi ro |
| Đặt XCTest `-only-testing` rồi quên reset | CI bỏ tests quan trọng | Audit test plan/discovery count |
| Upload HTML report “success” ⇒ test pass | Artifact upload ≠ test verdict | Parse execution status |
| 0 tests discovered mà build exit 0 | Quality gate rỗng | Minimum discovered count/expected suites |
| Coi emulator boot fail là test app FAIL | Sai owner và metric | `BLOCKED_INFRA` riêng |
| Flaky rerun xanh ⇒ issue fixed | Che nondeterminism | Giữ first fail, triage, deterministic fake time |
| Quarantine P0 không có thay thế | Privacy/data risk | Block release hoặc formal risk approval phù hợp |
| Cộng thời gian jobs song song | Sai critical path | DAG max, queue/runner analysis |
| Chạy iOS archive trên Linux | Không có Xcode | macOS runner/Xcode Cloud |
| Build iOS TestFlight từ Debug simulator | Sai platform/signing | Generic iOS archive + export đúng |
| Lưu IPA mà không lưu dSYM/archive | Không symbolicate crash lâu dài | Immutable archive + dSYM |
| Lưu R8 mapping dưới `mapping-latest.txt` | Sai mapping khi crash cũ | VersionCode/build/variant keyed |
| AAB/IPA đã QA nhưng rebuild trước upload | Bytes khác artifacts tested | Digest-verified promotion |
| Không verify applicationId/bundle ID | Upload sai app/env | Artifact manifest/signing verification |
| Một combined status che iOS blocked | Sai platform coverage | Platform-specific gates/rollout decisions |
| Cache bao gồm test credentials hoặc user files | Rủi ro lộ data | Isolated cache, synthetic data |
| UI screenshots chứa chứng từ thật | Privacy leak qua CI artifacts | Synthetic fixtures/redaction/access |
| All unit tests PASS ⇒ backend safe | Không test server auth/DB idempotency | Contract/integration tests |
| Crash-free tăng ⇒ privacy đúng | Leaks có thể không crash | UI/backend invariant tests |
| Device test fail do permission, team tắt test | Bỏ regression | Fix permission state/OS path |
| Kiểm `BuildId` của app main cho vendor `.so` | Sai image matching | Per-image identity audit |
| Coi test package compiled là instrumented PASS | `assemble...AndroidTest` không execute | Managed/connected test tasks |
| Không lưu raw result bundles | Không tái điều tra flakes | JUnit XML/`.xcresult`/logs versioned |
| “Rollback mobile ngay” không có kế hoạch | Installed clients vẫn ở phiên bản cũ | Phased rollout/pause/server flags/hotfix |
| Test staging ghi vào production backend | Side effects thật/rò data | Test identity, isolated endpoints |
| Bộ số liệu 417/418 pass che P0 | Severity không tuyến tính | Risk-weighted mandatory gates |
| Artifact registry không kiểm digest tải về | Tamper/replacement | Verify SHA-256, signing and provenance |

### 29.3. Checklist trước khi mở quyền phát hành

- [ ] Git SHA, branch/tag protected và source tree clean; không build từ unreviewed patch.
- [ ] Gradle Wrapper, AGP, Kotlin/JDK, SDK/NDK và Xcode/SwiftPM versions đã khóa/ghi rõ.
- [ ] Dependency lockfiles được so với resolved graph, không chứa version floating trái policy.
- [ ] Caches tách untrusted PR và protected jobs; không cache keystore/private keys.
- [ ] Workflow actions/plugins được pin và review theo security policy.
- [ ] Android `lintDebug/lintRelease` và Kotlin/third-party static checks chạy đúng variant.
- [ ] iOS Xcode Analyze/Swift compiler/optional lint chạy với scheme/config đã share.
- [ ] Unit tests Android và iOS thực thi, test discovered count khác 0, có reports.
- [ ] PR and main required checks không bị `|| true`/`continue-on-error` che.
- [ ] Integration/backend contract tests có staging namespace sạch, owner/tenant scoped.
- [ ] A logout/B login: không có state/image/callback A trong UI B.
- [ ] Backend B→order73 bị từ chối; client không render cached unauthorized content trước auth.
- [ ] `op-73` retry sau ACK loss không tạo hơn một `BB-73`.
- [ ] Proof `proof-73` 18 MiB được staged atomic và restore qua process death/offline.
- [ ] Android minSdk26 coverage có device path phù hợp; managed devices API27+ được dùng đúng.
- [ ] Android API36 physical/permission/camera/WorkManager paths được kiểm khi mandatory.
- [ ] iOS simulator/physical/device data protection/background `URLSession` được kiểm theo policy.
- [ ] Flaky/infra/NOT_RUN được phân loại trung thực và chặn khi required.
- [ ] Signed Android AAB đúng package/versionCode/variant/upload key; APK smoke đúng nguồn AAB.
- [ ] Android R8 mapping và native debug symbols/ELF Build IDs được lưu per build.
- [ ] Signed iOS archive/IPA đúng bundle ID/build/Team/entitlements/profiles.
- [ ] iOS dSYM/Mach-O UUID từng executable/dynamic framework/extension khớp archive.
- [ ] Full artifact digests, release manifest, test lineage và provenance upload được verify.
- [ ] Secrets/credentials không nằm trong logs, temporary keychain hoặc cache đã dọn an toàn.
- [ ] Dependency/SBOM/security findings đạt mức chấp nhận theo release policy.
- [ ] CI reports và run artifacts có access controls, không dùng ảnh/PII khách thật.
- [ ] Release-specific smoke trên candidate đã ký có actual PASS.
- [ ] Approval từ owner đúng vai trò, policy GO/NO_GO và exception expiry nếu có.
- [ ] Promote **same final AAB/IPA bytes**, không tự rebuild sau approval.
- [ ] Store track/rollout cohort, metrics và stop/pause criteria đã cấu hình.
- [ ] Server backward compatibility/feature flag/incident response cho mobile clients cũ.
- [ ] Chỉ claim **COMPLETED** cho CI run khi thực sự có artifact/exec evidence; bài viết STEP 4 này **không** chạy pipeline.
- [ ] STEP 6 academic QA/refactor và quiz/case-study của các bước khác **không** nằm trong phạm vi bài được giao.

### 29.4. Mẫu báo cáo release có status trung thực

~~~yaml
# Fixture báo cáo; mọi NOT_RUN được giữ cho tới khi chạy thật.
release: "Delivery 2.4.0 (420)"
sourceRevision: "REPLACE_VERIFIED_COMMIT_SHA"
platforms:
  android:
    buildVariant: release
    signedAabSha256: "NOT_CAPTURED"
    lint: NOT_RUN
    unit: NOT_RUN
    managedDeviceApi35: NOT_RUN
    connectedDeviceApi26: NOT_RUN
    physicalApi36: NOT_RUN
    aBIsolation: NOT_RUN
    r8MappingArchived: NOT_RUN
    nativeSymbolsArchived: NOT_RUN
    signedAabSmoke: NOT_RUN
  ios:
    xcodeVersion: "NOT_CAPTURED"
    archiveId: "NOT_CAPTURED"
    ipaSha256: "NOT_CAPTURED"
    analyze: NOT_RUN
    unit: NOT_RUN
    simulatorUI: NOT_RUN
    physicalBackground: NOT_RUN
    aBIsolation: NOT_RUN
    dSymUuidVerified: NOT_RUN
    ipaSigningVerified: NOT_RUN
backend:
  tokenBAccessOrder73: NOT_RUN
  idempotentOp73OneReceipt: NOT_RUN
approvals: []
decision: NO_GO
blockingReason: "No execution evidence or signed artifacts"
~~~

Mẫu được thiết kế **cố ý không cho GO**. Khi chạy thật cần thay các field bằng outputs từ công cụ và đường dẫn evidence có thể audit; nếu một cổng FAIL, giữ record failure dù có rerun. Không dùng việc “biên soạn xong Markdown” làm bằng chứng tests/SDK đã chạy.

### 29.5. Những phân định trách nhiệm cần nêu rõ

| Chủ sở hữu | Chịu trách nhiệm |
| --- | --- |
| Android team | AGP/Gradle tasks, Lint, Kotlin tests, managed devices, AAB/APK, R8/native symbols |
| iOS team | Xcode scheme/analyze/XCTest/UI tests, code signing, IPA, XCArchive/dSYM, device matrix |
| Backend | Tenant auth/403, idempotency `op-73`, API schema/backward compatibility |
| Security | CI permissions, secrets, signing keys, SCA/SBOM and incident response |
| QA | Fixture data, device/OS coverage, negative tests, flaky triage, evidence |
| Release engineering | Immutable manifests/registry, approval, store track, audits, rollback plan |
| Product/owner | P0/P1 severity, required physical obligations, rollout and go/no-go criteria |

Một lỗi pipeline do Mac runner down không thể được “sửa” bằng việc Android team đánh dấu iOS PASS. Phối hợp tốt là **giữ sự thật về kết quả** và nêu rõ ai cần xử lý để mở cổng tiếp theo.

## 30. Tài liệu chính thức, tự đánh giá và kết luận

### 30.1. Android: Gradle, Lint, device tests, AAB và signing

- Android Developers — [Build your app from the command line](https://developer.android.com/build/building-cmdline): `gradlew` build tasks, AAB/APK và command-line signing.
- Android Developers — [Test from the command line](https://developer.android.com/studio/test/command-line): local unit/instrumented tests theo module/variant.
- Android Developers — [Build-managed devices](https://developer.android.com/studio/test/managed-devices): Gradle Managed Devices, API support, emulator requirements, sharding và test results.
- Android Developers — [Improve your code with lint checks](https://developer.android.com/studio/write/lint): Android Lint và cách tích hợp findings.
- Android Developers — [Build and test your Android App Bundle](https://developer.android.com/guide/app-bundle/test): `bundletool`, testing deployable APK từ AAB.
- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing): upload key/app signing key, ký artifacts, security implications.
- Android Developers — [Include native symbols in your release build](https://developer.android.com/build/include-native-symbols): AGP `ndk.debugSymbolLevel`, `SYMBOL_TABLE/FULL` và native symbols.
- Android Developers — [Optimize app performance with Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): profile packaging/performance gate khi dùng.
- Android Developers — [Test your app with Android Studio](https://developer.android.com/studio/test/test-in-android-studio): test types, reports và device contexts.
- Android Developers — [Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl): deterministic tests cho background work.
- Android Developers — [Android app bundles](https://developer.android.com/guide/app-bundle): AAB distribution và APK splits.

### 30.2. Apple: Xcode Build/Analyze/Test/Archive, dSYM và CI

- Apple Developer — [Xcode Cloud](https://developer.apple.com/documentation/xcode/xcode-cloud): workflow CI/CD tích hợp Xcode, TestFlight và App Store Connect.
- Apple Developer — [Configuring Xcode Cloud workflow actions](https://developer.apple.com/documentation/xcode/configuring-your-xcode-cloud-workflow-s-actions): Build, Test, Analyze, Archive và môi trường tạm riêng giữa actions.
- Apple Developer — [Configuring your first Xcode Cloud workflow](https://developer.apple.com/documentation/xcode/configuring-your-first-xcode-cloud-workflow): scheme, CI setup, artifact/report retention và archive.
- Apple Developer — [Setting up your project for Xcode Cloud](https://developer.apple.com/documentation/xcode/setting-up-your-project-to-use-xcode-cloud): source control, signing, App Store Connect roles.
- Apple Developer — [Developing a workflow strategy](https://developer.apple.com/documentation/xcode/developing-a-workflow-strategy-for-xcode-cloud): phân tách PR/main/release và CI feedback.
- Apple Developer — [Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results): XCTest result bundles và diagnostics.
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest): unit/UI test APIs và assertions.
- Apple Developer — [Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): compile/link debug symbols.
- Apple Developer — [Locating a missing debug symbol file](https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file): dSYM/Mach-O UUID matching.
- Apple Developer — [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): giữ crash/symbol evidence theo build.
- Apple Developer — [TestFlight](https://developer.apple.com/testflight/): phân phối beta và nhóm testers.
- Apple Developer — [Xcode Cloud workflow actions](https://developer.apple.com/documentation/xcode/configuring-your-xcode-cloud-workflow-s-actions): chú ý artifacts giữa actions không được chia sẻ mặc định.

### 30.3. Security, supply chain và CI workflow

- GitHub Docs — [Secure use reference for GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use): permissions, untrusted workflows, dependency lockfiles và verified full SHA pinning.
- GitHub Docs — [Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): giảm khả năng lộ secrets và hạn chế quyền.
- Gradle — [Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html): khóa dependency graph theo configurations.
- Gradle — [Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signature verification.
- Gradle — [Build cache](https://docs.gradle.org/current/userguide/build_cache.html): caching đúng task inputs và reproducibility.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): security/privacy threats, test priorities và runtime implications.
- SLSA — [Software supply-chain security](https://slsa.dev/): provenance và integrity mức quy trình khi toolchain hỗ trợ.

**Ghi chú áp dụng:** link/tên lệnh và một số API có thể thay đổi theo AGP, Android SDK, NDK, Xcode, SwiftPM, CI provider và chính sách store. Khi đưa mẫu vào dự án thật phải **xác minh version, build task/scheme, path, runner availability và security policy**. Đặc biệt: đây là bài thiết kế pipeline, **không phải một workflow CI đã được chạy thành công**; các placeholder `REPLACE_*`/`VERIFIED_*` và `NOT_RUN` phải được xử lý trước khi sử dụng thực tế.

### 30.4. Câu hỏi tự đánh giá

1. Vì sao một lệnh `assembleDebug` PASS chưa chứng minh signed release có thể phát hành?
2. CI và CD khác nhau như thế nào trong một ứng dụng phân phối qua store?
3. Khi nào PR được phép merge nhưng release vẫn bị chặn?
4. Vì sao cần tách PR workflow read-only với release workflow có signing credentials?
5. Rủi ro của một dependency version dạng `1.+` hoặc unpinned action tag là gì?
6. Vì sao CI cần commit `Package.resolved` phù hợp Xcode workspace?
7. Android `assembleDebugAndroidTest` có chạy thiết bị không?
8. Gradle Managed Devices có thể thay thế hoàn toàn test API26 trong fixture `minSdk26` không?
9. `connectedDebugAndroidTest` khác `testDebugUnitTest` như thế nào?
10. AAB khác APK ở khả năng cài đặt và quy trình ký?
11. Vì sao AAB release cần lưu `mapping.txt` và NDK symbols riêng?
12. Một Xcode scheme không shared gây vấn đề gì trên Mac CI?
13. `xcodebuild analyze` có thay `xcodebuild test` không?
14. Vì sao `.xcarchive`/dSYM và `.ipa` đều quan trọng khi phát hành iOS?
15. Vì sao dSYM của app main không đủ cho dynamic framework crash?
16. Tại sao artifacts của hai actions Xcode Cloud không nên giả định chia sẻ cùng ổ đĩa?
17. Làm thế nào chứng minh artifact uploaded giống candidate được phê duyệt?
18. Khi 417 tests PASS nhưng một privacy P0 FAIL, release có đạt không?
19. Vì sao một test flaky xanh sau retry không đủ kết luận lỗi đã hết?
20. Nếu iOS Mac runner down, có thể coi cả Android+iOS PASS không?

**Hướng trả lời ngắn:** (1) release minification, signing, permissions và variant khác; (2) CI kiểm thay đổi, CD promote/distribute sau gates; (3) PR required checks đủ nhưng release physical/signed chưa chạy; (4) untrusted PR code; (5) supply-chain drift; (6) reproducible Swift dependency resolution; (7) không, chỉ compile test APK; (8) không, managed devices API27+ trong hướng dẫn, dùng connected/physical API26; (9) instrumentation OS/device vs JVM; (10) AAB upload/Play generates APKs, APK installable; (11) JVM obfuscation và native ELF khác; (12) CI không tìm đúng tests; (13) không; (14) archive giữ symbols/provenance, IPA là distributed package; (15) UUID/image riêng; (16) separate temporary environments; (17) immutable hashes/manifest and no rebuild; (18) NO_GO P0; (19) nondeterminism còn; (20) không, iOS BLOCKED và platform-local verdict riêng.

### 30.5. Tiêu chí chọn pipeline “đủ tốt” cho nhóm mobile

Không có một sơ đồ CI duy nhất tối ưu mọi dự án. Pipeline phù hợp khi:
- Feedback PR **đủ nhanh** để nhóm thực sự dùng, nhưng không giảm chất lượng required checks.
- Test tiers có **risk rationale**: unit nhanh, device/OS/permission/background và backend contract đúng chỗ.
- Artifact production có **nguồn gốc, ký số, symbols và digests bất biến**.
- Thiết bị/runner hỏng tạo **BLOCKED**, không làm sai metrics của app.
- Secrets/PR scope được phân chia theo trust boundaries.
- Release owner có khả năng **GO/NO_GO, dừng rollout và chẩn đoán crash** theo chính build đã phát hành.
- Backend/app tương thích với khách hàng chưa cập nhật, không giả toàn bộ fleet dùng một phiên bản.
- Mỗi lần tối ưu thời gian CI vẫn giữ **A/B isolation, offline durability, idempotency và accessibility/performance**.

**Kết luận:** thiết kế pipeline build, static analysis, test và đóng gói cho mobile là thiết kế **chuỗi chứng cứ có thể audit**, không phải ghép nhiều lệnh terminal. Android cần Gradle tasks đúng variant, Lint/JUnit/AndroidTest, AAB/APK signing, R8/NDK symbols và thiết bị phù hợp. iOS cần Xcode/macOS runner, scheme, Analyze/XCTest/XCUITest, `.xcarchive`/IPA signing, entitlements và dSYM đúng UUID. Cả hai nền tảng cần **cổng bảo mật, dữ liệu thử nghiệm cô lập, test theo rủi ro, artifact bất biến, quyền phê duyệt và rollout an toàn**. Khi một required gate chưa chạy hoặc thiếu evidence, trạng thái đúng là `NOT_RUN/BLOCKED/NO_GO`; một pipeline “xanh” bằng cách bỏ kiểm chỉ đẩy lỗi sang người dùng. Bài này cung cấp lý thuyết, mã minh họa và các tình huống tự luyện; **chưa chạy Gradle/Xcode, thiết bị thật, trình ký số, thử tải lên store hay QA học thuật STEP 6**.

