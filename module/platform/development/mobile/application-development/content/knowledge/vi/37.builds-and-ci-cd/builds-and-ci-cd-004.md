# Quản lý dependency lock, cache và phiên bản môi trường runner

Hai kỹ sư cùng lấy commit `c204` của ứng dụng FieldNotes nhưng Android build ra kết quả khác, còn pipeline iOS thất bại dù máy người phát triển vẫn chạy. Một người dùng Java/Gradle/Android SDK khác, người kia để Swift Package Manager tự resolve phiên bản mới; CI lại lấy cache từ branch cũ. “Đã chạy trên máy tôi” không chứng minh rằng **cùng nguồn mã sẽ resolve đúng dependencies, dùng cùng toolchain và tạo ra artifact tương đương trên runner sạch**.

Bài **Quản lý dependency lock, cache và phiên bản môi trường runner** thuộc chương **Build và CI/CD** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu lifecycle, permissions, dữ liệu offline, background work và đánh giá giải pháp đa nền tảng. Chủ đề tập trung vào **tính tái lập build, chuỗi cung ứng dependency, runner provenance và cache correctness/security**, không chuyển thành hướng dẫn phát hành ký sản phẩm đầy đủ. `SPECIAL_NOTE` được cung cấp rỗng, không có ràng buộc bổ sung.

Dùng case giả định **FieldNotes**, ứng dụng khảo sát hiện trường lưu ghi chú và ảnh ngoại tuyến rồi đồng bộ khi có mạng. Các mã `FN-CI-204`, `android-arm64-vi`, `ios-iphone-a`, commit `c204` và số đo thời gian đều là **dữ liệu học tập tự đặt**; không phải build hay log thật đã kiểm tra. Các nhánh lỗi được reset độc lập, không cộng dồn trừ khi đề bài nói rõ.

> **Nguyên tắc trung tâm:** **Lockfile xác định phiên bản được resolve; verification xác định byte hoặc nguồn được tin; runner manifest xác định công cụ; cache chỉ tăng tốc.** Cache hit không phải bằng chứng build đúng, và một lockfile không tự khóa OS, JDK, Xcode, SDK, chữ ký hay thời gian sinh artifact.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt *reproducible*, *repeatable*, *hermetic*, *deterministic* và *byte-for-byte identical* trong quy trình build.
2. Nhận diện toàn bộ đầu vào build Android/iOS: mã nguồn, dependency graph, plugins, toolchain, SDK, environment, signing, script, network và thời gian.
3. Phân biệt **khai báo phiên bản** (`libs.versions.toml`/`Package.swift`/`Podfile`), **lockfile** và **artifact hash/signature verification**.
4. Kích hoạt Gradle dependency locking đúng configurations, tạo `gradle.lockfile`, quản lý direct và transitive dependencies.
5. Dùng Gradle dependency verification (`verification-metadata.xml`), Wrapper distribution checksum và hiểu giới hạn khi tự tạo trust baseline.
6. Phân biệt Gradle dependency cache, build cache, configuration cache, CI dependency cache và release artifacts.
7. Thiết kế cache keys, scope, quyền, TTL và read-only cho pull request không tin cậy.
8. Tránh cache poisoning, lộ credentials, cache sai OS/JDK/SDK hoặc xung đột writers.
9. Chọn và ghi JDK, Gradle, AGP, Kotlin, compileSdk/build-tools, Android SDK/NDK/CMake.
10. Quản lý `Package.resolved`, `Podfile.lock`, `Gemfile.lock`, Xcode/Swift/SDK, runner macOS và signing boundaries.
11. Cấu hình ví dụ CI cho PR, trusted main và release với mức quyền khác nhau.
12. Tái hiện trên runner sạch, test locked vs automatic resolution và cache off/on.
13. Phân loại dependency mismatch, checksum failure, cache corruption, toolchain drift, signing failure và test flake.
14. Nâng dependency/runner qua PR, security review, canary và rollback.
15. Tính đúng cold/warm build time, speedup và cache-hit sample rates.
16. Hoàn thành case study FieldNotes, test matrix, bài tập A–Z có đáp án và checklist release.

## 2. “Build lại được” có nhiều cấp độ

| Cấp độ | Câu hỏi | Ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| **Buildable** | Một môi trường có build thành công không? | CI xanh hôm nay | Build ngày mai giống |
| **Repeatable** | Lặp trên cùng máy và inputs có ổn định không? | Build lại runner X | Runner Y cùng outputs |
| **Reproducible behavior** | Runner sạch khác dùng inputs có kiểm soát ra app tương đương? | Android AVD và iPhone test chạy fixture | Hash APK/IPA giống 100% |
| **Dependency-reproducible** | Resolved graph có giữ đúng revision không? | Gradle/SwiftPM lock state không đổi | Compiler/SDK same |
| **Hermetic-ish** | Build không cần network/ngẫu nhiên/host state ngoài inputs? | Pinned image, mirror, network deny | Không có hidden timestamps/signatures |
| **Byte-identical** | Hash đầu ra trùng không? | SHA-256 unsigned payload trùng | Store-processed artifact trùng |

Một Android AAB hoặc IPA đã ký có thể khác bytes bởi timestamps, code signing, provisioning và metadata dù source/deps giống. **Chỉ đòi hash bằng nhau khi tất cả input gây không quyết định đã được kiểm soát và đúng loại artifact được so**. Nếu chưa đạt, đối chiếu manifests, ABI/version metadata, tests và binary diff có giải thích.

### 2.1. Build input closure

~~~mermaid
flowchart TD
    SRC["Source commit, generated code & assets"] --> BUILD["Android/iOS build"]
    LOCK["Dependency locks + artifact verification"] --> BUILD
    TOOLS["Gradle/AGP/Kotlin/JDK or Xcode/Swift/Ruby"] --> BUILD
    SDK["Android SDK/NDK or iOS SDK + deployment target"] --> BUILD
    ENV["OS runner image, locale/timezone, env vars"] --> BUILD
    POLICY["Signing, entitlements, feature flags"] --> BUILD
    CACHE["Cache: acceleration, not trust"] -.-> BUILD
    BUILD --> OUT["APK/AAB/IPA, tests, symbols"]
    OUT --> PROV["Artifact hash + environment provenance"]
~~~

Cùng một Git SHA chỉ khóa **source**, không khóa toàn bộ input. Repo dùng `implementation("some-lib:1.+")` hoặc Swift package range nhưng thiếu `Package.resolved` có thể resolve khác giữa hai ngày.

### 2.2. “Lock” có ba nghĩa riêng

- **Version lock:** chọn exact version/revision của toàn bộ graph, kể cả transitive dependencies.
- **Integrity lock:** giữ hash/signature mong đợi của artifact để phát hiện byte đổi.
- **Environment lock:** pin tên phiên bản toolchain/SDK/runner hoặc image digest ở nơi hỗ trợ.

Một file `gradle.lockfile` không lưu toàn bộ bytes JAR; một cache chứa JAR không đảm bảo đúng nếu thiếu verification; một Docker digest không làm Xcode chạy được trên Linux.

## 3. Dependency declaration, lockfile và checksum

~~~mermaid
flowchart LR
    DECL["Declared ranges/versions"] --> RES["Resolver + repositories"]
    LOCK["Committed lock state"] --> RES
    RES --> ART["Resolved artifacts"]
    ART --> VERIFY{"Hash/signature trusted?"}
    VERIFY -->|"No"| STOP["Fail and investigate"]
    VERIFY -->|"Yes"| COMPILE["Compile on pinned toolchain"]
    CACHE["Dependency cache"] -.-> ART
    COMPILE --> REPORT["Build + tests + provenance"]
~~~

| Câu hỏi | Android Gradle | iOS |
| --- | --- | --- |
| Version mong muốn khai báo? | `build.gradle.kts`, catalogs, plugin DSL | `Package.swift`/Xcode package requirements, `Podfile` |
| Exact resolved graph? | `gradle.lockfile` theo project/configuration | `Package.resolved`, `Podfile.lock` |
| Artifact hash? | `gradle/verification-metadata.xml`, Wrapper SHA-256 | SwiftPM binary checksum/identity, CocoaPods checksums và repo trust |
| Toolchain? | Gradle Wrapper, JDK, AGP, Kotlin plugin | Xcode selection, Swift, Ruby/CocoaPods/Bundler |
| Cache? | `~/.gradle`, build/configuration cache | SwiftPM checkouts, DerivedData/ModuleCache, Pods/Ruby caches |
| Runner? | Linux/macOS/Windows tùy tasks | macOS runner cần cho app archive/sign iOS |

Lock chỉ giữ version selection; verification kiểm artifact; toolchain pin compiler. Hai cơ chế đó bổ sung chứ không thay thế nhau.

## 4. “Làm mới cache” không đồng nghĩa “nâng cấp phiên bản”

| Thao tác | Đúng mục đích | Không đồng nghĩa |
| --- | --- | --- |
| Build bình thường với lock | Dùng graph chấp thuận | Kiểm được artifact publisher |
| `--write-locks` Gradle | Cập nhật lock state của configurations được resolve | Chỉ xóa cache |
| `--refresh-dependencies` Gradle | Kiểm/tải lại metadata và artifacts nếu cần | Tự ý nâng locked versions |
| `--offline` Gradle | Chỉ dùng dependencies đã cache | Chứng minh hermetic/reproducible |
| `pod install` | Cài theo Podfile/Podfile.lock | Cố ý nâng mọi Pod |
| `pod update MyPod` | Nâng Pod chỉ định theo constraints | Chỉ “install lại” |
| Xcode package resolve | Đảm bảo required packages có revision phù hợp | Release CI phải tự re-resolve luôn |
| `-disableAutomaticPackageResolution` | Buộc CI tôn trọng package resolution hiện có | Thay thế security verification |
| Đổi cache key | Tạo phạm vi cache mới | Sửa lỗi do code/SDK |
| Đổi runner image | Cập nhật OS/preinstalled tools | Vẫn dùng compiler cũ |

Workflow bền vững: **nâng dependency theo PR riêng**, review diff lock + security, chạy clean tests, canary và release. CI của mọi PR bình thường nên **tiêu thụ lock**, không chạy lệnh cập nhật rồi tự commit lock mới.

## 5. Build matrix FieldNotes: có nhiều “đúng môi trường”

| Profile | Android | iOS | Điều phải ghi |
| --- | --- | --- | --- |
| PR unit | Linux + pinned JDK/Gradle/SDK + JVM tests | Swift package unit on compatible host hoặc macOS Xcode | Không phải app runtime integration |
| Integration | Emulator API/ABI/density | iOS Simulator runtime + Xcode | Hardware/simulator differences |
| Release | Signed AAB/APK + device QA | Archived IPA + signing + physical smoke | Signing/entitlements |
| Legacy | Lowest supported Android API | Lowest supported iOS deployment | Runtime API availability |
| Security | Gradle locks/verifications/SBOM | SPM/Pods locks + vetted binaries | Supply chain, permissions |

**Không giả iOS application archive chạy trên Linux runner.** iOS build/distribution với Xcode cần macOS. Cross-platform stacks như Flutter, React Native hoặc KMP còn thêm Node/Dart/Kotlin/Gradle/SwiftPM/Pods locks và plugin toolchain; mỗi layer phải được quản lý riêng.

### 5.1. Một bộ provenance tối thiểu

~~~yaml
# Fixture minh họa; không phải dữ liệu từ build thật.
scenario: FN-CI-204
source_revision: "c204-example"
android:
  variant: "stagingRelease"
  gradle_wrapper: "version-selected-by-project"
  agp_kotlin: "reviewed-compatible-matrix"
  jdk: "selected-supported-JDK"
  sdk: "pinned-compileSdk-buildTools-NDK-if-used"
  locks: "tracked gradle.lockfile for resolved modules"
  verification: "gradle/verification-metadata.xml"
  profile: "android-arm64-vi"
ios:
  scheme: "FieldNotes-Staging"
  xcode: "selected-supported-Xcode"
  swiftpm_lock: "Package.resolved"
  pods_lock: "Podfile.lock when CocoaPods used"
  ruby_lock: "Gemfile.lock when Bundler used"
  profile: "ios-iphone-a"
ci:
  pull_request: "untrusted; no signing secrets"
  default_branch: "trusted; controlled cache writes"
  release: "isolated signing + verified artifacts"
sample_duration_minutes:
  cold: [18, 20, 17, 19, 16]
  warm: [7, 8, 6, 7, 7]
~~~

Các số phút là **dữ liệu tổng hợp của bài**, không phải kết quả build thực. Mỗi nhánh case study sẽ nói rõ cache mode, network và runner image; không ghép run có cấu hình khác thành trung bình rồi gọi đó là hiệu năng CI.

### 5.2. Cần kiểm hash được tính từ artifact thật

~~~yaml
# Shape of a provenance record, not a real attestation.
schema: "mobile-build-provenance/v1"
source:
  git_sha: "<real-full-commit-sha>"
  dirty_worktree: false
  lock_digest: "sha256:<computed>"
environment:
  os_image: "<observed-runner-image-version>"
  arch: "<observed-architecture>"
  java: "<java-version-output>"
  gradle: "<wrapper-version-output>"
  android_sdk: "<sdk-manager-and-compileSdk-list>"
outputs:
  aab_sha256: "sha256:<computed-from-built-file>"
  test_status: "NOT_RUN_IN_ILLUSTRATION"
~~~

Một `sha256:<computed>` chỉ là placeholder. Provenance đáng tin được tạo sau build và nối đến **cùng artifact được ký/đưa vào store**. Không xuất `env` nguyên gốc: nó chứa secrets, tokens, signing variables hoặc private URLs.

## 6. Gradle version catalog không phải dependency lock

`gradle/libs.versions.toml` tập trung tên và version constraints của plugins/libraries; nó không tự khóa mọi phiên bản cuối cùng của graph transitive.

~~~toml
# Illustrative version catalog.
[versions]
kotlin = "REPLACE_WITH_APPROVED_VERSION"
coroutines = "REPLACE_WITH_APPROVED_VERSION"

[libraries]
kotlinx-coroutines-core = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-core", version.ref = "coroutines" }
~~~

Đây chỉ là **sơ đồ**, không dùng thẳng để build vì versions là placeholders. Version catalog không thay dependency locking: `implementation(libs.kotlinx.coroutines.core)` chỉ chọn direct coordinates/constraints, không xác nhận toàn bộ transitive graph.

- **Direct constraint:** `some-lib:2.4` hoặc rich range.
- **Transitive graph:** libraries mà direct libs cần, chịu metadata/conflict rules.
- **Resolution result:** exact versions sau resolution của từng configuration.
- **Lock state:** exact resolved graph được lưu khi bật locking.

Nguồn: [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html), [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 7. Gradle dependency locking: bật đúng scope

Trong Android module dùng Gradle Kotlin DSL:

~~~kotlin
// app/build.gradle.kts — illustrative block.
dependencyLocking {
    lockAllConfigurations()
}
~~~

Gradle docs: `lockAllConfigurations()` bật locking cho **các configurations của project có thể resolve**; không tự khóa `buildscript` classpath nếu project dùng legacy buildscript plugins. Khi cần, cấu hình locking riêng cho `buildscript.configurations.classpath`, và review included builds/buildSrc/plugin management.

~~~kotlin
// Only when a legacy buildscript classpath is in use.
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
~~~

### 7.1. Tạo lock state có kiểm soát

~~~bash
# Only for an authorized Android project.
# Resolve the configurations actually required.
./gradlew :app:dependencies \
  --configuration releaseRuntimeClasspath \
  --write-locks

# Resolve extra test/debug/release configurations
# when their dependency graphs differ:
./gradlew :app:assembleRelease \
  :app:testDebugUnitTest \
  --write-locks
~~~

**Không chạy các lệnh trong bài và không sửa project thực.** `--write-locks` chỉ ghi cho configurations được resolve trong invocation; `dependencies` của một variant không bao phủ mọi annotation processors, buildscript plugins, debug/test/AndroidTest và included builds. Phải có **ma trận configurations cần resolve** và kiểm generated locks cho từng module.

### 7.2. Tại sao commit `gradle.lockfile`?

- Máy A và CI B dùng cùng resolution graph khi declarations tương thích với lock.
- PR nâng dependency lộ diff direct **và** transitive.
- CI fail nếu graph drift không được chấp thuận.
- Git history giữ lịch sử quyết định dependency/rollback.

Lockfile mặc định nằm ở **root từng Gradle project/subproject** (hoặc nơi được custom cấu hình). Không copy lock của app sang một included build có graph khác, không đổi file thủ công chỉ để build xanh.

### 7.3. Trích đoạn lock state

~~~text
# Synthetic Gradle lock; versions illustrate format only.
org.jetbrains.kotlinx:kotlinx-coroutines-core-jvm:1.9.0=releaseRuntimeClasspath
com.squareup.okio:okio-jvm:3.9.0=releaseRuntimeClasspath
empty=testFixturesRuntimeClasspath
~~~

Các versions là minh họa cú pháp, **không** được xác nhận tương thích với một AGP/Kotlin/Android API cụ thể. Cần để Gradle resolver sinh file thực rồi review. `lockAllConfigurations` không buộc mọi configurations đã được resolve lúc ghi.

### 7.4. Kiểm đúng khóa trong CI

Trên runner sạch, build `assembleRelease` **không có `--write-locks`**. Nếu declared version và locked constraints xung đột, lỗi là **lock/declaration drift**, không phải lý do tự xóa cache. Khi thêm configuration mới hoặc nâng plugin, cập nhật lock qua PR riêng có review.

Nguồn: [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 8. Version locking không đủ chống dependency compromise

Giả sử `com.vendor:offline-sync:2.5.0` vẫn là cùng tọa độ nhưng upstream JAR đã bị thay hoặc repository giả trả artifact khác. `gradle.lockfile` chỉ giữ `2.5.0`, không tự chứng minh **bytes** đúng.

| Kiểm soát | Giảm rủi ro | Không giải quyết hoàn toàn |
| --- | --- | --- |
| Exact versions / locks | Version drift | Same-coordinate byte tampering |
| SHA-256 verification | Byte mismatch với hash chấp thuận | Publisher trust nếu baseline sai |
| Signature/known key | Không đúng signer/key | Key đã bị chiếm |
| TLS repositories | Network MITM thông thường | Maintainer artifact độc hại |
| Private immutable mirror | Availability và policy | Mirror nhập artifact sai |
| SBOM & vulnerability scan | Dependency inventory/CVE đã biết | 0-day hoặc artifact nguồn giả |
| Protected branch/PR review | Chống thay đổi trái quyền | Insider hoặc compromised maintainer |

**Hash của artifact tải về rồi tự chép làm expected hash** không chứng minh artifact ban đầu đáng tin. Cần provenance của nguồn độc lập, kiểm publisher, repo và dependency diffs, không chỉ “checksum có 64 ký tự”.

## 9. Gradle dependency verification: SHA-256 và chữ ký

Gradle dùng `gradle/verification-metadata.xml` ghi checksums, signature/trusted keys cho artifacts/metadata/plugins.

~~~bash
# Bootstrap on a trusted machine, review diffs afterward:
./gradlew --write-verification-metadata sha256 help

# Or use PGP signatures where available:
./gradlew --write-verification-metadata sha256,pgp help
~~~

Gradle docs: bootstrap **tin bất cứ artifact đang được resolve lúc đó**. Nếu upstream bị nhiễm trước khi tạo baseline, công cụ vẫn ghi được checksum “đúng” của file độc hại. **Phải review** metadata mới trước merge và verify độc lập các dependencies quan trọng.

### 9.1. Ví dụ XML minh họa không có hash giả

~~~xml
<!-- Illustration only, not a complete XML config. -->
<component group="com.example" name="offline-sync" version="2.5.0">
  <artifact name="offline-sync-2.5.0.jar">
    <sha256 value="REPLACE_WITH_VERIFIED_SHA256"/>
  </artifact>
</component>
~~~

Đây không phải `verification-metadata.xml` dùng được ngay: cần root namespace/schema đúng, đủ dependencies/metadata và checksum thực. CI thật phải **fail khi checksum mismatch**; không auto rewrite expected values rồi rerun. Có thể kiểm signature PGP nếu repo xuất bản và key trust chain đã được xác nhận; PGP signing key không thay code review/monitoring.

### 9.2. Nhận dạng lỗi theo lớp

~~~text
Resolution:
  com.vendor:offline-sync:2.5.0
  lockfile constrains its version.

Verification:
  expected artifact SHA-256 / trusted signer.

Toolchain:
  Java + Gradle + AGP + Kotlin + Android SDK.

Cache:
  optional reused bytes, not a trust anchor.
~~~

Nếu version drift → lock conflict. Nếu version giống mà bytes khác → verification failure. Nếu cả hai đúng nhưng Java/AGP changed → runner/toolchain issue. **Xóa toàn bộ cache** ngay khi CI đỏ có thể che dấu security discrepancy.

Nguồn: [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html), [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).

## 10. Gradle Wrapper là khóa của build tool, không phải khóa toàn bộ môi trường

Trong Android CI nên dùng `./gradlew` đã commit thay vì lệnh `gradle` lấy phiên bản tình cờ cài trên máy. Wrapper bao gồm scripts, `gradle/wrapper/gradle-wrapper.jar` và `gradle/wrapper/gradle-wrapper.properties`; cần review các file đó khi update vì bản thân wrapper chạy code.

~~~properties
# gradle/wrapper/gradle-wrapper.properties — illustrative.
distributionUrl=https\://services.gradle.org/distributions/gradle-REVIEWED-bin.zip
distributionSha256Sum=REPLACE_WITH_OFFICIAL_SHA256
~~~

**Không copy literal placeholder này vào project.** Lấy version tương thích AGP/JDK đã được review; lấy SHA-256 **từ nguồn công bố độc lập** như [Gradle release checksums](https://gradle.org/release-checksums/), không tự tính hash từ file tải rồi coi đó là anchor trust.

### 10.1. Vì sao chỉ pin `distributionUrl` chưa đủ?

Một URL có thể trỏ sai hoặc bytes bị thay khi tải. `distributionSha256Sum` khiến Wrapper từ chối Gradle distribution khác hash mong đợi khi tải lần đầu; các lần chạy sau cache distribution có semantics riêng. Wrapper JAR/scripts cũng phải được xác minh/review theo Gradle wrapper validation/security policy. **Checksum chỉ cho Gradle distribution không tự verify AGP plugins hay third-party dependencies**.

### 10.2. Toolchain Android nên pin những gì?

| Tầng | Ví dụ đầu vào phải ghi | Vì sao |
| --- | --- | --- |
| Runner OS | Ubuntu image version/architecture | Native tools, filesystem |
| JDK runtime | Major/vendor, exact `java -version` | Gradle/AGP compatibility |
| JDK toolchain | Java/Kotlin compile target/toolchains | Generated bytecode |
| Gradle | Wrapper version/checksum | Dependency resolution/tasks |
| AGP | Plugin version, release notes | Android packaging/R8 |
| Kotlin | Kotlin Gradle plugin/compiler version | Compiler output |
| compileSdk | API level/platform installed | Android APIs/resource compilation |
| Build Tools | Exact version nếu project yêu cầu | AAPT2/D8/ZIP/signing tools |
| NDK/CMake | Exact versions nếu native code | ELF, ABI, reproducibility |
| Android SDK cmdline | sdkmanager/tool provenance | SDK installation |
| Emulator | system image API/ABI/device config | Integration test behavior |
| Signing | Keystore identity, secure policy/attestation | Artifact release identity |

**Toolchain matrix là phụ thuộc phiên bản có thật**, không chọn JDK mới nhất tùy tiện. Một AGP version có thể yêu cầu JDK tối thiểu/cấu hình đặc thù; pin phiên bản đã được Google/Gradle hỗ trợ rồi kiểm qua `./gradlew --version`/build logs.

Nguồn: [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html), [Gradle securing the build tool](https://docs.gradle.org/current/userguide/securing_build_tool.html), [Android Gradle Plugin compatibility](https://developer.android.com/build/releases/gradle-plugin).

## 11. Android CI: từ runner image đến artifact nhận diện được

### 11.1. Quy trình xác nhận môi trường, không in secrets

~~~bash
# Examples only; execute in your project's authorized CI.
uname -a
java -version
./gradlew --version
echo "JAVA_HOME configured: $(test -n "$JAVA_HOME" && echo yes || echo no)"
echo "ANDROID_HOME configured: $(test -n "$ANDROID_HOME" && echo yes || echo no)"
# Inspect SDK platforms/build-tools via sdkmanager if installed.
sdkmanager --list_installed
~~~

`JAVA_HOME`/`ANDROID_HOME` có thể chứa đường dẫn người dùng/runner; khi báo ra công khai cần sanitize. **Không dùng `printenv` để đổ mọi biến** vì có thể chứa tokens, signing credentials, HTTP proxy secrets.

### 11.2. Tính năng nào cần test trên emulator khác unit?

Lockfile + JVM test xanh không chứng minh Android app mở được trên API tối thiểu, locale tiếng Việt, lifecycle/process death hay 16 KiB native page size nếu có `.so`. Cần một matrix tách:

- **PR:** compile/unit/lint/tests nhanh, không secrets.
- **Nightly:** Android Emulator versions/ABI/system WebView, integration.
- **Release candidate:** signed release-like artifact, native symbol/mapping retention, device smoke (permissions/offline/background).

Khi build trên self-hosted runner có SDK đã cài sẵn, **không mặc định** `sdkmanager --list_installed` hôm nay giống tuần trước. Quản lý image/SDK provisioning như cấu hình versioned, ghi actual package revisions vào provenance.

### 11.3. Run "clean" không đòi xóa mọi thứ

`./gradlew clean` thường xóa task outputs của projects theo Gradle logic, **không** đảm bảo xóa `~/.gradle/caches`, wrapper distributions, downloaded SDK hay mọi cache bên ngoài. Để test cold CI đúng, dùng ephemeral runner hoặc isolated `GRADLE_USER_HOME`/cache controls; ghi điều kiện được xóa/restored. Đừng xóa `~/.gradle` trên shared runner của người khác khi chưa có quyền.

## 12. Sáu thứ gọi là cache nhưng có tác dụng khác

| Lớp | Dữ liệu điển hình | Hit giúp tránh | Khi nào không nên reuse |
| --- | --- | --- | --- |
| **Dependency cache** | Downloaded JAR/AAR/POM/Gradle metadata | Tải artifacts lại | Hash fail/tainted source |
| **Gradle build cache** | Task outputs, artifact transforms | Chạy task lại | Task inputs/outputs thiếu khai báo, policy sai |
| **Gradle configuration cache** | Serialized task graph/configuration | Evaluate build scripts lại | Plugins/build logic không hỗ trợ hoặc state sensitive |
| **CI workflow cache** | Archive Gradle/SwiftPM/Pods cache giữa runs | Warm runner file downloads | Trust boundary khác, sai cache key, secrets |
| **Xcode DerivedData** | Compilation/module/build intermediates | Compile/parse lại | Xcode/Swift SDK/schema/arch changed |
| **Build artifacts** | AAB/IPA/dSYM/test results | Transfer giữa jobs/release trace | **Không xem là cache tùy ý có thể ghi đè** |

### 12.1. Cache và artifact có mục đích khác nhau

- **Cache:** có thể miss/evict mà job vẫn phải tái tạo đầu ra đúng. Không phải nguồn chân lý.
- **Artifact:** đầu ra cụ thể của một build/test run, có identity/hash, retention và quyền download/promotion.
- **Lockfile:** input đã review trong source control; không phải directory cache.
- **Secret store:** nguồn credentials theo policy; không nằm trong cache/artifact công khai.

Một release pipeline nên promote **cùng AAB/IPA đã test** theo digest, không chạy lại build ở bước release rồi mặc định output tương đương. Artifact immutability/provenance là điều kiện riêng với cache performance.

### 12.2. Gradle build cache và configuration cache khác nhau

~~~text
Gradle phases
  initialization
  configuration    ← configuration cache có thể reuse
  execution        ← build cache có thể reuse task outputs

Dependency downloads  ← dependency cache hoặc remote repository
CI workflow cache      ← cơ chế lưu/restore giữa runner jobs
Release artifact       ← output theo commit, không là cache
~~~

`--build-cache` bật Gradle build cache khi có tasks cacheable; `--configuration-cache` kích hoạt caching kết quả configuration nếu build logic tương thích. Hai flags không thay thế nhau, và *cache hit* không bảo đảm bản build đúng khi custom tasks không khai báo đầu vào.

Nguồn: [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html), [Gradle Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html), [Gradle Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 13. Input correctness quyết định cache correctness

Một task thực sự sử dụng `locale=vi-VN`, `gitRevision` hoặc generated API schema nhưng không khai báo chúng là input có thể được xem là "up-to-date" hoặc `FROM-CACHE` trong khi output đáng ra phải khác.

~~~kotlin
// build.gradle.kts — educational custom Gradle task.
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class GenerateBuildLabel : DefaultTask() {
    @get:Input
    abstract val edition: Property<String>

    @get:OutputFile
    abstract val output: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = output.get().asFile
        file.parentFile.mkdirs()
        file.writeText(
            "edition=" + edition.get() + "\n"
        )
    }
}

tasks.register<GenerateBuildLabel>("generateBuildLabel") {
    edition.set(
        providers.gradleProperty("buildEdition")
            .orElse("staging")
    )
    output.set(
        layout.buildDirectory.file(
            "generated/build-label.txt"
        )
    )
}
~~~

**Giới hạn:** ví dụ minh họa `@Input`/`@OutputFile` và Provider API; không phải code đã chạy, và `GenerateBuildLabel` không tự đánh dấu task là cacheable chỉ bằng annotation inputs/outputs. Để lưu output vào Gradle build cache cần `@CacheableTask` (và đáp ứng requirements) hoặc task type hỗ trợ sẵn; ví dụ trên vẫn có **up-to-date checks**. Nếu output còn phụ thuộc env/time/file khác, phải khai báo input tương ứng hoặc loại tính cacheable.

### 13.1. Một custom task sai có thể tạo cache poisoning hợp lệ về kỹ thuật

Nếu script build copy `secrets.properties` vào generated class mà không khai báo file đó là input, cache có thể lưu output chứa secret hoặc data từ lần build khác. Không đưa secrets vào cacheable task outputs; tách signing/upload secret-dependent steps khỏi reusable compilation cache và review task code.

### 13.2. Kết quả “UP-TO-DATE” khác “FROM-CACHE”

- `UP-TO-DATE`: Gradle xác định outputs hiện có của task phù hợp recorded inputs/state.
- `FROM-CACHE`: Output được phục hồi từ cache (có thể từ run khác) với cùng cache key.
- `EXECUTED`: Task thật được thực thi.
- `SKIPPED/NO-SOURCE`: Task không chạy do điều kiện/sources.
- `FAILED`: Không có output đáng tin chỉ vì job đã cố build.

Khi đo hiệu quả CI, phân biệt các trạng thái này, tránh đếm `UP-TO-DATE` là remote cache hit.

## 14. Configuration Cache là snapshot cấu hình, không phải lockfile

Configuration Cache giúp Gradle bỏ qua cấu hình dự án khi inputs/configurations không đổi; nó có thể lưu task graph và các giá trị environment được đọc ở config time. Đây là một nguồn tăng tốc nhưng cũng có rủi ro **serialization of sensitive state** hoặc plugin không tương thích.

~~~properties
# gradle.properties — opt-in only after validation.
org.gradle.caching=true
org.gradle.configuration-cache=true
~~~

~~~bash
# Example controlled trials:
./gradlew :app:assembleRelease --build-cache --configuration-cache
./gradlew :app:assembleRelease --no-build-cache --no-configuration-cache
~~~

Các lệnh minh họa chỉ dành cho project đã cấu hình build thực. **Không nên bật configuration cache rồi bỏ qua warnings/errors** chỉ để có số đẹp; fix issues của plugin/task, dùng provider APIs và khai báo inputs đúng. Theo docs Gradle hiện tại, configuration cache có chính sách đặc biệt khi lưu trên CI và có thể chứa trạng thái nhạy cảm, nên **không upload toàn bộ `.gradle/configuration-cache` công khai**.

### 14.1. Không phải mọi cache đều nên đưa lên shared CI

Với `gradle/actions/setup-gradle`, configuration cache entries chỉ được lưu/khôi phục khi có encryption key được cung cấp theo docs. Không coi encrypted cache là thích hợp cho untrusted PR khi có đường read/poison khác; quản lý key bằng secret store, giới hạn branch/job và chỉ use trusted flows. Nếu không bảo đảm cách bảo vệ, có thể **tắt cross-run configuration-cache restore**, vẫn dùng local cache trên từng job.

Nguồn: [Gradle configuration cache adoption](https://docs.gradle.org/current/userguide/configuration_cache_adoption.html), [Gradle GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html).

## 15. Cache keys: cần đủ phân biệt mà không hủy hết hit rate

Một key tốt thường gắn **trust scope, OS/architecture, toolchain major/exact version, dependency lock digest và build configuration**. Nhưng cơ chế key nội bộ của Gradle đã dựa task inputs, nên cache outer-layer không phải lúc nào cũng cần hash toàn bộ source. Phải phân biệt **dependency archive cache key** và **build output cache key**.

| Thành phần key | Vì sao có thể cần | Bẫy |
| --- | --- | --- |
| OS image/arch | Native binaries/path/format khác | Dùng cache Linux cho macOS |
| JDK/Gradle/AGP | Compiler/task/cache layout khác | Wrapper đã đổi mà key không |
| Kotlin/Swift/Xcode | Compiler output + module cache khác | ModuleCache từ Xcode cũ |
| Lockfile hash | Graph thay thì dependency cache thay | Hash chỉ `build.gradle`, quên transitive lock |
| SDK/NDK revision | Toolchain outputs/ABI khác | Build Tools drift trong cùng runner label |
| Variant/scheme | Debug vs Release outputs khác | Cache generated BuildConfig nhầm |
| Trust level | Fork PR khác default branch | PR ghi poisoned cache cho trusted release |
| Project/module name | Tránh cache overlap giữa apps | Hai repos ghi chung cache key |

### 15.1. Khi nào cần restore prefix?

Một số CI caches cho phép fallback keys. Ví dụ precise key `linux-jdk17-gradleX-lockSHA` miss có thể thử restore `linux-jdk17-gradleX-` để không tải lại mọi artifact. **Đừng fallback từ trusted release sang cache có writer không tin cậy**, và đừng fallback across OS/architecture khi entries chứa native outputs. Nếu cache backend có validation/namespacing riêng, dùng provider's documented behavior.

### 15.2. Không cache secrets hoặc ký build

Không lưu trong shared cache: Android keystore/private signing key, Apple certificate/private key, provisioning credentials, App Store Connect/API tokens, package registry credentials, authenticated proxy settings, `.env`, keychain database, unredacted fastlane logs hay Xcode derived output chứa secret. Biên giới cache và artifact cần có audit riêng để tránh accidental data exfiltration.

## 16. GitHub Actions: cache security theo trust boundary

GitHub docs nhấn mạnh: **cache không phải kho bí mật**, và workflow từ fork PR có thể restore cache trong scope có thể đọc. Một poisoned cache nếu được job có quyền cao restore có thể dẫn đến thực thi code bất ngờ. Scope/read-write behavior thay đổi theo provider/version, nên review current docs thay vì suy PR luôn bị chặn ở mọi trường hợp.

| Job | Đầu vào | Quyền | Cache policy |
| --- | --- | --- | --- |
| PR fork | Untrusted code | Read-only `contents`, không signing secrets | Không push trusted caches |
| PR nội bộ | Code đang review | Không release privileges | Read-only hoặc writer scope riêng |
| Default branch | Protected source | Controlled write credentials | Cache write theo policy |
| Nightly | Trusted code + broad tests | Minimal required permissions | Cache write/cleanup nếu đã review |
| Release | Tag/commit verified | Secrets qua environment approvals | Restore only trusted caches, separate artifacts |
| Manual maintenance | Approved owner | Narrow CI administrative rights | Rotate/invalidate keys có audit |

### 16.1. “Cache untrusted” không phải chỉ do cache key

Một malicious build script trên untrusted PR có thể đọc cache đã restore, **kể cả nếu PR không được write cache**. Vì vậy không lưu anything sensitive trong cache và không đưa release secrets vào PR jobs. Cache key và access restrictions chỉ giảm rủi ro, không thay threat model.

### 16.2. Action source cũng là dependency

`uses: some-org/action@main` là dynamic source, có thể thay code giữa hai runs. Theo GitHub secure use docs, ưu tiên workflow dependency lockfiles nơi hỗ trợ hoặc pin action tới full commit SHA đã review; tags như `@v6` thuận tiện cho ví dụ nhưng **không phải mức pin mạnh nhất**. Với external actions, xét vendor trust, scopes, build artifacts và transitive dependencies.

Nguồn: [GitHub dependency caching security](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching), [GitHub secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).

## 17. GitHub Actions Android workflow minh họa

Ví dụ sử dụng một runner label cụ thể thay vì `ubuntu-latest` và để `gradle/actions/setup-gradle` tự quản Gradle User Home. **Đây là mẫu minh họa để thảo luận**, không phải workflow đã chạy; action tags trong mẫu cần được pin commit SHAs và version compatibility được kiểm theo tổ chức.

~~~yaml
# .github/workflows/android-pr.yml — illustrative only.
name: Android PR checks
on:
  pull_request:

permissions:
  contents: read

jobs:
  android-test:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - uses: gradle/actions/setup-gradle@v6
        with:
          cache-read-only: true
      - name: Environment fingerprint
        run: |
          java -version
          ./gradlew --version
      - name: Assemble and unit tests
        run: |
          ./gradlew :app:assembleDebug :app:testDebugUnitTest
~~~

### 17.1. Những chỗ bắt buộc sửa theo dự án thật

- JDK 17 trong ví dụ chỉ phù hợp nếu AGP/Gradle/Kotlin matrix của dự án hỗ trợ. Chọn đúng JDK đã review; không suy JDK mới nhất.
- `ubuntu-24.04` khóa major OS image family **không khóa image revision và preinstalled tools**; log exact runner image và actual Java/SDK versions.
- ``setup-gradle@v6` là tên action theo tài liệu Gradle hiện hành, nhưng **production pin action to approved full SHA/workflow dependency lock**.
- Android SDK setup phải được provisioning/pinned theo project; `setup-gradle` không tự cài đúng compileSdk/NDK của bạn.
- `cache-read-only: true` bảo thủ cho mọi PR. Policy của GitHub/Gradle action có thể mặc định đã chỉ ghi default branch nhưng explicit permission làm ý định rõ.
- Không bật đồng thời `actions/setup-java cache: gradle` và `gradle/actions/setup-gradle` đang cache cùng `~/.gradle`, vì Gradle docs cảnh báo interference/duplication.
- `permissions: contents: read` là default quyền tối thiểu ví dụ; nếu có artifact upload/status cần thêm quyền theo documented needs, không bật write tất cả.
- Không đưa signing keystore/secrets vào PR job. Có thể chạy debug signed default key của SDK cho testing (không dùng release signing).

### 17.2. Cần thiết kế trusted default-branch job riêng

Job trên protected main (trusted) có thể dùng `setup-gradle` mặc định write caches sau khi đã qua policy. Đừng copy job release có credentials rồi chạy bằng `pull_request_target` khi checkout untrusted PR code: sự kết hợp privileged context + untrusted scripts là đường supply-chain rất nguy hiểm.

### 17.3. Runner label có phiên bản nhưng image vẫn thay

GitHub runner images được cập nhật thường xuyên, preinstalled software có thể đổi ngay cả khi label không đổi. Trong logs `Set up job → Runner Image` có thông tin image version/Included Software. Với build quan trọng, chọn image/digest do team quản lý hoặc Xcode version cụ thể khi supported, rồi **ghi thực tế**, không chỉ YAML label.

Nguồn: [Gradle on GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html), [Gradle setup action cache guidance](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md), [GitHub-hosted runners](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners).

## 18. Cache performance: phải đo cold và warm đúng cách

Giả sử FieldNotes có 5 runs độc lập, tất cả trên cùng runner class/toolchain và source:

| Lượt | Cold (min) | Warm (min) | Ghi chú |
| --- | ---: | ---: | --- |
| 1 | 18 | 7 | Synthetic fixture |
| 2 | 20 | 8 | Synthetic fixture |
| 3 | 17 | 6 | Synthetic fixture |
| 4 | 19 | 7 | Synthetic fixture |
| 5 | 16 | 7 | Synthetic fixture |
| **Tổng** | **90** | **35** | |
| **Trung bình** | **18,0** | **7,0** | |

- Tiết kiệm trung bình: `18 - 7 = 11 phút`.
- Tỷ lệ thời gian giảm: `(18 - 7) / 18 × 100 ≈ 61,11%`.
- Speedup theo tỷ lệ thời gian: `18 / 7 ≈ 2,57 lần`.
- Giả sử 5 cache restores có kết quả `HIT,HIT,MISS,HIT,HIT` thì **hit rate = 4/5 = 80%**; đây **không** phải tự suy từ 7 phút.
- Nếu test cold tắt network hoặc thiếu repository, lỗi đó **không** phải số đo build speed; báo INFRA_FAILURE.
- Nếu cold build thiếu cache nhưng compile source khác warm, không so trực tiếp.

### 18.1. Phân biệt metrics

| Metric | Định nghĩa | Dùng để |
| --- | --- | --- |
| Cache hit rate | hits/(hits+misses) theo cache backend được chỉ định | Hiệu quả reuse |
| Build duration | thời gian từ build start đến complete trong cùng scope | User wait/cost |
| Configuration time | configure graph duration | Configuration cache |
| Gradle task `FROM-CACHE` count | Outputs được restore | Build-cache benefit |
| Dependency download bytes | Network transfers tránh được | Dependency cache |
| Cache upload/download duration | Overhead bản thân cache | Có đáng bật cache? |
| Cold correctness | Build thành công trên runner không có restored cache | Reproducibility |
| Warm correctness | Build với cache đúng same input/outputs invariants | Cache correctness |

Một cache có hit rate 100% nhưng restore/upload mất 12 phút cho build vốn chỉ cần 8 phút là **không hiệu quả**. Một cache có duration rất nhanh nhưng trả output sai là **không chấp nhận được**.

### 18.2. P50/P95 và cơ chế đo

Trên CI thật, dùng nhiều runs, ghi runner image/time-of-day/network/repository availability, chọn P50/P95 theo thống kê với sample đủ lớn. Năm số giả ở đây chỉ đủ minh họa arithmetic; không suy P95 production. Khi đo “cold”, xác định precisely scopes bị làm rỗng: Gradle User Home, project build outputs, SwiftPM checkouts, Xcode DerivedData, CI restore caches, repo mirrors.

## 19. iOS: Xcode là công cụ không tự khóa bởi `Package.resolved`

iOS build còn phụ thuộc Xcode version/build, Swift compiler, iOS SDK, deployment target, selected simulator runtime, macOS architecture/OS, project build settings, signing và package manager tools. Một `Package.resolved` ổn định không bảo đảm Xcode mới compile giống Xcode cũ.

| Input | Kiểm ở đâu | Cần khóa/ghi |
| --- | --- | --- |
| Xcode | `xcodebuild -version` | Version và build |
| Selected developer directory | `xcode-select -p`/`DEVELOPER_DIR` | Đường dẫn Xcode đã được duyệt |
| Swift compiler | `xcrun swift --version` | Swift version và toolchain |
| iOS SDK | `xcrun --sdk iphoneos --show-sdk-version` | SDK tương ứng Xcode |
| Simulator runtimes | `xcrun simctl list devices available` | Device, OS runtime, arch |
| SPM packages | `Package.resolved` | Exact revisions/versions và source identity |
| CocoaPods | `Podfile.lock` | Pods/transitive versions/checksums |
| Ruby tools | `Gemfile.lock`/`bundle exec` | Bundler/CocoaPods/Fastlane tool versions |
| App targets | `project.pbxproj`, xcconfigs | Scheme, build configuration, Swift settings |
| Binary frameworks | XCFramework slice/checksum | Architecture/platform/code signing |
| Signing | Cert/profile/team/entitlements | Release identity, không log private key |

### 19.1. Pin Xcode trên runner được phép dùng

Trên macOS runner có đúng Xcode bản được dự án chọn, dùng `DEVELOPER_DIR` hoặc `xcode-select` qua provisioning image. Không tự sửa system-wide developer dir trên shared runner của team khác. Đặt Xcode selection **trước** SwiftPM/Pods/build commands; ghi `xcodebuild -version` ở mỗi run.

~~~bash
# macOS example: read-only environment inventory.
xcode-select -p
xcodebuild -version
xcrun swift --version
xcrun --sdk iphoneos --show-sdk-version
xcrun simctl list devices available
uname -m
sw_vers
~~~

Đây là các lệnh người học dùng trên **máy macOS có Xcode**, không chạy trong nhiệm vụ viết tài liệu. Output cần sanitize hostnames/device identifiers và không dump keychain/config secrets.

### 19.2. `macos-15` khác pinned image build

Một CI label theo OS major như `macos-15` làm môi trường ổn định hơn `macos-latest` về *dòng OS*, nhưng hosted images vẫn cập nhật preinstalled software. Chọn đúng version Xcode trong matrix, lưu runner image version tại lúc chạy. Nếu tổ chức yêu cầu khớp gần tuyệt đối, dùng managed image/self-hosted pool với image lifecycle và immutable provenance (khi có hỗ trợ). Không nên giả “fixed OS label” đã khóa mọi tool.

Nguồn: [Apple — Building Swift packages in CI](https://developer.apple.com/documentation/xcode/building-swift-packages-or-apps-that-use-them-in-continuous-integration-workflows), [GitHub-hosted runners](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners).

## 20. Swift Package Manager: `Package.swift` và `Package.resolved`

`Package.swift` khai báo package dependencies và version requirements; `Package.resolved` ghi **các versions/revisions được resolve**. Apple hướng dẫn commit `Package.resolved` để CI không bất ngờ dùng versions khác khi upstream có release mới.

### 20.1. Vì sao dải semver chưa đủ?

~~~swift
// Package.swift excerpt; illustrative.
dependencies: [
    .package(
        url: "https://github.com/example/FieldNotesSDK.git",
        from: "2.1.0"
    )
]
~~~

`from: "2.1.0"` không khóa exact revision nếu dependency có release tương thích mới. `Package.resolved` được Xcode/SwiftPM tạo ghi exact state. URL github.com trên là **hư cấu**, không phải repository thật, không dùng để chạy `swift package resolve` ngoài môi trường bài tập được cấp.

### 20.2. Vị trí lockfile tùy loại project

- Với Xcode project app, tài liệu Apple nêu đường thường gặp trong `*.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved` (một số workflow sử dụng workspace shared data và khác cách tổ chức).
- Với Swift package thuần, `Package.resolved` nằm ở vị trí do SwiftPM/toolchain quản lý trong package workspace.
- **Không tự tạo một lockfile giả** bằng cách chỉnh JSON thủ công để qua CI. Dùng Xcode/SwiftPM resolver tương ứng và commit thay đổi.
- Kiểm `.gitignore` không loại `Package.resolved` hoặc `xcshareddata` cần thiết khỏi source control.

### 20.3. Fail khi package được re-resolve ngoài ý muốn

Apple khuyến nghị `xcodebuild` với `-disableAutomaticPackageResolution` trong CI. Điều này khiến job dựa trên resolutions đã commit thay vì tự cập nhật theo `Package.swift` khi gặp thiếu/mismatch.

~~~bash
# Illustrative only: requires real Xcode project/scheme.
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -configuration Debug \
  -destination 'generic/platform=iOS Simulator' \
  -disableAutomaticPackageResolution \
  CODE_SIGNING_ALLOWED=NO \
  build
~~~

Lệnh trên **không có nghĩa mọi binary dependencies đã được verify** hay project sẽ compile trên Xcode bất kỳ. Signing disabled phù hợp một số compile-only simulator checks; release IPA/archive cần signing/profiles đúng thay vì dùng flag này mù quáng.

### 20.4. Xcode Cloud

Tài liệu Apple về Xcode Cloud yêu cầu `Package.resolved` tồn tại, được commit và có đường dẫn project/workspace đúng; cloud workflows không nên ép auto resolution bằng script tự phát. Nếu private package cần credentials, cấp quyền phù hợp theo Xcode Cloud integration, không nhúng Personal Access Token vào URL `Package.swift` hoặc build logs.

Nguồn: [Apple — Adding package dependencies](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app), [Building Swift packages in CI](https://developer.apple.com/documentation/xcode/building-swift-packages-or-apps-that-use-them-in-continuous-integration-workflows), [Making dependencies available to Xcode Cloud](https://developer.apple.com/documentation/xcode/making-dependencies-available-to-xcode-cloud).

## 21. SwiftPM pin không đảm bảo upstream repository vẫn còn

Một package lock giữ Git revision nhưng nếu host xóa repository, credential expired hoặc binary artifact không còn tải được, clean CI vẫn thất bại. Đây là vấn đề **availability/supply-chain**, không giải được bằng cache vô thời hạn.

### 21.1. Ba cấp giải pháp

1. **Nguồn tin cậy:** kiểm source identity, release provenance, tags, checksums/binary targets và review owner khi thêm package.
2. **Availability:** có mirror/registry nội bộ hoặc vendor process được phê duyệt cho dependencies quan trọng, có retention và legal obligations.
3. **Build policy:** CI từ clean environment lấy được exact artifacts hoặc fail rõ; cache không được biến thành nguồn truth duy nhất.

### 21.2. Binary package cần kiểm riêng

SwiftPM binary targets có checksum validation khi tham gia distribution phù hợp, nhưng **nguồn checksum đầu tiên phải được review**; không tin URL mới và checksum mới chỉ vì cả hai do cùng PR thiếu review cung cấp. Binary XCFrameworks còn yêu cầu đúng architecture slices/iOS deployment/Swift ABI compatibility.

## 22. CocoaPods: `Podfile.lock` và quy trình install vs update

Nếu FieldNotes dùng CocoaPods (thường với SDK native hoặc plugin đa nền tảng), `Podfile` khai báo requirements, `Podfile.lock` ghi exact resolved versions, checksums và dependency tree. CocoaPods hướng dẫn **commit cả Podfile và Podfile.lock** trong app repo.

| Lệnh | Ý nghĩa | Dùng ở đâu? |
| --- | --- | --- |
| `pod install` | Cài theo locked versions nếu tương thích; resolve pods mới | Developer/CI |
| `pod update MyPod` | Chủ động cập nhật MyPod theo constraints | Approved dependency PR |
| `pod update` | Có thể cập nhật mọi Pods theo constraints | Không chạy mặc định trong CI |
| `pod outdated` | Xem phiên bản mới | Dependency maintenance |
| `bundle exec pod install` | Dùng CocoaPods tool version trong Gemfile.lock | CI ổn định |
| `pod install --deployment` | Chế độ deployment nếu bản CocoaPods hỗ trợ | CI muốn từ chối thay lock/project state |

### 22.1. Ví dụ Podfile và lock concept

~~~ruby
# Podfile fragment, illustrative only.
platform :ios, "16.0"
target "FieldNotes" do
  pod "ExampleOfflineKit", "~> 2.4"
end
~~~

`ExampleOfflineKit` là tên giả; không có nghĩa Pod tồn tại trên CocoaPods Specs. Dải `~> 2.4` có thể match nhiều versions; chỉ `Podfile.lock` giữ graph exact.

### 22.2. Bảo đảm CI không sửa lockfile ngầm

~~~bash
# macOS CI example. Do not run if project does not use Pods.
bundle exec pod install

# An extra safeguard: detect unintended generated changes.
git diff --exit-code -- Podfile.lock
~~~

`git diff` chỉ kiểm file tracked thay đổi so với index/working tree; khi tạo file mới chưa tracked cần thêm check riêng (`git status --porcelain` hoặc CI policy). Không chạy `pod update` để “sửa repo” mỗi lần có lỗi; nếu Pods mismatch với Podfile, làm PR cập nhật lock có review.

### 22.3. Pods directory và lock khác vai trò

Team có thể commit `Pods/` vì cần offline availability, hoặc không commit và fetch trên CI. **Dù chính sách nào, Podfile.lock vẫn được commit**; khi không vendor Pods, clean build phụ thuộc nguồn remote/mirror còn tồn tại. Khi có private Pods, không đưa access tokens/SSH private keys trong repo, cache hay PR logs.

Nguồn: [CocoaPods — pod install vs pod update](https://guides.cocoapods.org/using/pod-install-vs-update.html), [CocoaPods usage](https://guides.cocoapods.org/using/using-cocoapods.html).

## 23. Ruby Bundler và Fastlane: cũng là dependencies của pipeline

iOS CI thường gọi CocoaPods/Fastlane bằng Ruby. `gem install cocoapods` không pin version rõ có thể lấy bản mới và thay behavior dù `Podfile.lock` không đổi. Sử dụng `Gemfile`/`Gemfile.lock` và `bundle exec` để chạy tool versions đã chọn.

~~~ruby
# Gemfile example with versions reviewed by the project.
source "https://rubygems.org"

gem "cocoapods", ">= 1.15", "< 2.0"
gem "fastlane", ">= 2.0", "< 3.0"
~~~

### 23.1. Workflow làm đúng

~~~bash
# On a macOS runner with a reviewed Ruby/Bundler setup:
ruby --version
bundle --version
bundle config set --local path vendor/bundle
bundle install
bundle exec pod --version
bundle exec pod install
bundle exec fastlane --version
~~~

Các ranges trong Gemfile là ví dụ để đọc, **không chứng minh phiên bản được resolve mới nhất là phù hợp**; `Gemfile.lock` phải được tạo bởi Bundler thực và commit. `bundle install` trong môi trường deployment nên chạy ở chế độ **frozen**/policy để không cập nhật lock bất ngờ; lệnh/tùy chọn chính xác phụ thuộc version Bundler đã pin.

### 23.2. Không cache Ruby gems với quyền signing

`vendor/bundle` chứa executable code; cache phải được scope theo Ruby version/architecture và `Gemfile.lock`, restore từ trusted sources và không chứa `fastlane` API keys hay `match` credentials. Thực thi native extensions từ gems không rõ provenance trên runner release có thể ảnh hưởng keychain/secrets.

Nguồn: [Bundler manual](https://bundler.io/man/bundle-install.1.html), [CocoaPods guides](https://guides.cocoapods.org/using/using-cocoapods.html).

## 24. Carthage và các dependency managers khác

Nếu app dùng Carthage, `Cartfile.resolved` khóa exact dependency revisions/versions; kết quả XCFramework build vẫn phụ thuộc Xcode/Swift/toolchain và việc dùng prebuilt binaries. Không tự giả việc có `Cartfile.resolved` giải quyết Pods/SPM. Với Flutter/React Native, có thể còn:

| Tool | Input/version lock | Chú ý |
| --- | --- | --- |
| Dart/Flutter | `pubspec.lock` + Flutter SDK pin | App Flutter nên giữ lock theo project policy |
| npm | `package-lock.json` + `npm ci` | Node/Metro/build scripts/native plugins |
| Yarn | `yarn.lock`, immutable install mode tương ứng version | Node/Yarn/Corepack version |
| pnpm | `pnpm-lock.yaml`, frozen lockfile | Link/store caching và platform |
| Kotlin Multiplatform | Gradle locks/catalogs + Kotlin plugin | iOS compiler/Xcode on macOS |
| SwiftPM | `Package.resolved` | Lock by exact source revisions |
| CocoaPods | `Podfile.lock` | Ruby/Bundler version |

Có thể một mobile app có **3–5 lockfiles** hợp lệ đồng thời. Khi sửa dependency, update đúng cả dependency graphs chịu ảnh hưởng; không tự xóa `Podfile.lock` chỉ vì dự án chuyển một package sang SwiftPM nếu plugins khác còn dùng Pods.

## 25. Cache của Xcode/SwiftPM/CocoaPods: lợi ích và bẫy

| Cache path/cơ chế | Nội dung | Có thể reuse khi | Rủi ro |
| --- | --- | --- | --- |
| SwiftPM checkouts/`SourcePackages` | Repositories/artifacts đã resolve | Same package graph và trusted source | Private source leak, stale revision |
| SwiftPM build artifacts | Compiler outputs cho package | Same Swift/Xcode/arch/config | ABI/toolchain drift |
| Xcode DerivedData | Build intermediates, index/module state | Cùng workspace/Xcode/SDK/build settings | Absolute paths, corrupted state |
| Clang/Swift ModuleCache | Precompiled module info | Toolchain/SDK/arch tương thích | “Module compiled with Swift X” |
| CocoaPods cache | Downloaded source/archive | Same Podfile.lock/tool version | Pods graph/cache poisoning |
| Bundler/vendor bundle | Ruby gems + native extensions | Same Ruby/gem lock/OS/arch | Executable code from cache |
| Simulator runtime | OS images/device states | CI pool đã quản lý versions | Simulator tests không cô lập |
| `.xcarchive`/`.ipa`/`dSYM` | Final outputs | **Lưu như artifacts, không dependency cache** | Mất provenance nếu overwrite |

### 25.1. Vì sao không nên upload nguyên DerivedData lên shared cache?

DerivedData có thể lớn, chứa paths/metadata/symbols và outputs gắn Xcode/SDK/build settings. Cache key sai khiến compiler đọc module cũ, gây lỗi không ổn định hoặc false cache hit. Với một số CI, **không cache toàn bộ DerivedData** mà chỉ cache SwiftPM downloaded artifacts theo lock digest là lựa chọn ít rủi ro hơn. Nếu team dùng Xcode cache service chuyên biệt, phải kiểm toolchain/scoping/signed outputs.

### 25.2. Một gói source package có thể là dữ liệu bí mật

Private dependency cloned từ Git server có thể được lưu trong `SourcePackages/checkouts`; restore cache cho fork PR có thể lộ source dù PR không có token truy repo. Không cache private packages vào scope mà untrusted workflows đọc được. Read-only cache vẫn là **read access**.

### 25.3. Cache miss không phải lỗi phần mềm

Nếu package lock đúng nhưng cache rỗng, CI phải có thể fetch exact revision từ trusted remote/mirror. Nếu remote không còn, đó là **availability failure**. Không tự “tạo lock mới” để chọn phiên bản khác nhằm chữa mạng; điều đó làm thay đổi artifact và có thể che incident supply chain.

## 26. Mẫu workflow macOS để fingerprint environment

Ví dụ GitHub Actions cho một macOS runner family có Xcode và project FieldNotes giả định. Như ví dụ Android, action references trong production nên được pin theo workflow dependency lock/full verified commit SHA, không giữ floating tag nếu policy yêu cầu supply-chain control.

~~~yaml
# .github/workflows/ios-pr.yml — illustrative only.
name: iOS PR checks
on:
  pull_request:

permissions:
  contents: read

jobs:
  ios-compile:
    runs-on: macos-15
    steps:
      - uses: actions/checkout@v4
      - name: Observed Xcode and Swift environment
        run: |
          xcode-select -p
          xcodebuild -version
          xcrun swift --version
          xcrun --sdk iphoneos --show-sdk-version
      - name: Compile using committed package resolution
        run: |
          xcodebuild \
            -project FieldNotes.xcodeproj \
            -scheme FieldNotes \
            -configuration Debug \
            -destination 'generic/platform=iOS Simulator' \
            -disableAutomaticPackageResolution \
            CODE_SIGNING_ALLOWED=NO \
            build
~~~

### 26.1. Đọc ví dụ đúng ý nghĩa

- `macos-15` là **OS image family**, không nhất thiết fixed Xcode executable version; chọn đúng Xcode bằng provisioning/action/`DEVELOPER_DIR` của tổ chức.
- `xcodebuild -version` thực tế quan trọng hơn nhãn image; log runner image revision cũng cần.
- Xcode app build trên macOS; Linux chỉ đủ cho các package/unit tooling tương thích, không thay iOS archive.
- Bản Debug Simulator build không xác nhận iOS Release signing, entitlements, devices, TestFlight/App Store behavior.
- PR không nhận signing certificate/private key/App Store Connect credentials.
- Khi Xcode cloud hoặc GitHub runner có private packages, dùng cơ chế authentication ngắn hạn có quyền giới hạn, không đưa token vào Package.swift, `.netrc` được cache hay logs.
- Nếu project dùng Pods, chạy `bundle install`/`bundle exec pod install` theo `Gemfile.lock`/`Podfile.lock` trước xcodebuild.
- Giữ scheme là shared và target build settings có trong source control; không dựa vào local-only Xcode UserData.

### 26.2. Vì sao không đặt Xcode version “26.x” một cách tùy tiện?

Hệ sinh thái Xcode thường thay phiên bản rất nhanh. Bài không áp một “bản Xcode mới nhất” cho mọi dự án; khi làm thật, xác nhận **Apple deployment support, Swift/compiler compatibility, SDK requirements và image inventory** rồi ghi exact version/build. Việc ghi một version không được xác minh vào YAML chỉ tạo reproducibility giả.

Nguồn: [Apple CI with Swift packages](https://developer.apple.com/documentation/xcode/building-swift-packages-or-apps-that-use-them-in-continuous-integration-workflows), [GitHub runner images](https://github.com/actions/runner-images).

## 27. Self-hosted macOS runner: thường nhanh hơn nhưng phải cô lập

Một máy macOS chạy nhiều build jobs có thể tích tụ `DerivedData`, SwiftPM checkouts, simulator states, keychain signing keys, downloaded provisioning profiles, logs và process background. “Máy CI riêng” chưa chắc đã đáng tin khi nhiều dự án/PR chia chung một user account.

### 27.1. Baseline cho một runner tự quản

1. Có image/provisioning được quản lý phiên bản và inventory actual Xcode.
2. Dùng **ephemeral VM/runner** hoặc workspace/user isolation theo trust level nếu có thể.
3. Tách PR untrusted và release signing jobs về network/OS-level permissions.
4. Tạo keychain tạm thời trong job release theo mechanism được security review; cleanup sau job và không cache.
5. Không chạy untrusted build script với privileges của signing identity.
6. Có giới hạn disk, quotas cho DerivedData/Simulators và cleanup theo lịch có audit.
7. Kiểm môi trường đầu job: Xcode, Ruby/Bundler, Pod, Swift, iOS SDK và Git identity config.
8. Lưu provenance/outputs ở artifact store; runner được coi disposable.
9. Test sự cố disk full, simulator busy, Xcode license và code signing separately.
10. Không đặt secrets vào process environment logs/tool stdout.

### 27.2. Một lỗi tưởng dependency nhưng do runner state

Xcode A đóng một Simulator còn đang chạy, job B chọn device name trùng nhưng runtime version khác, test UI fail. Hoặc background `xcodebuild`/`simctl` còn khóa database. Các lỗi này phải được phân loại **INFRA_STATE**, không “fix” bằng nâng Swift package. Tách simulator selection và teardown có logs rõ, đồng thời giữ cả root cause của state leakage.

## 28. PR CI và Release CI không được chung trust level

~~~mermaid
flowchart TD
    PR["Untrusted pull request"] --> PRJOB["Compile/test without secrets"]
    PRJOB --> READ["Allowed read-only cache, treat input untrusted"]
    PRJOB --> REPORT["Unprivileged test report"]
    MAIN["Protected main / approved tag"] --> RELEASE["Release job with approvals"]
    RELEASE --> TRCACHE["Only trusted cache scope"]
    RELEASE --> SIGN["Scoped signing secrets"]
    TRCACHE --> CHECK["Lock/verification/provenance checks"]
    SIGN --> ART["Signed artifact"]
    CHECK --> ART
    ART --> STORE["Immutable artifact store / promotion"]
~~~

**Không chạy untrusted source trên runner có release signing secrets** bằng cách chỉ kiểm branch name. Nếu workflow chạy `pull_request_target` có token ghi và checkout PR head rồi chạy script, nó đưa mã chưa review vào privileged context. Dùng trust split và least privilege theo CI provider.

### 28.1. Một test pipeline “xanh” có thể vẫn không an toàn

Nếu PR fork restore cache có malicious executable, job có thể chạy được dù lockfile đúng; cache artifacts không được tin như nguồn. Với trusted release job, không restore từ writer thiếu quyền. Nếu build scripts có code execution, nguồn code đó chính là một dependency quan trọng và phải nằm trong review/protection policy.

### 28.2. Logs có thể biến thành kênh tiết lộ

Trong debug CI, đừng chạy `env`, `printenv`, `set -x` cho scripts dùng secrets, hoặc in full HTTP headers/artifact credentials. Masking có giới hạn (base64/URL encoded tokens có thể lộ). Dùng safe explicit logging của versions, hashes và build identifiers, không lưu auth token vào provenance/caches.

## 29. Tách dependency update khỏi runner image upgrade

Khi CI fail sau khi chuyển từ một Xcode image sang bản mới và đồng thời chạy `pod update`/`swift package update`, không thể biết failure do compiler hay dependencies. Để quy trách nhiệm:

| Nhánh thử | Dependency lock | Runner toolchain | Câu hỏi |
| --- | --- | --- | --- |
| A | Baseline | Baseline | Control còn xanh không? |
| B | **New lock** | Baseline | Package update tự gây fail? |
| C | Baseline | **New runner** | Xcode/JDK/SDK upgrade tự gây fail? |
| D | New lock | New runner | Tổ hợp có tương thích? |

Nếu A xanh, B xanh, C xanh nhưng D đỏ, lỗi có thể là **interaction effect** chứ không phải một yếu tố độc lập. Điều kiện đánh giá phải dùng cùng source/tests/simulators và có kết quả actual, không bịa numbers.

### 29.1. Cho phép rolling upgrades nhưng phải có cửa rollback

- Tạo **runner canary pool** (một phần nhỏ) để test candidate image.
- Pin dependency graph trong cùng PR image upgrade; nếu cần nâng dependency để tương thích, tách changes/controls rõ.
- Ghi exact old/new versions, build failures và artifact diffs.
- Bảo lưu khả năng chạy runner cũ hoặc image revert trong khung thời gian phù hợp.
- Đặt cut-off nếu vendor security update bắt buộc; cân bằng rủi ro hỗ trợ OS/SDK với khả năng rollback.

### 29.2. Pin mãi mãi cũng là rủi ro

Exact versions giúp tái lập nhưng có thể giữ dependency CVE đã biết hoặc compiler lỗi bảo mật. Cần **lịch nâng định kỳ**, đánh giá security advisories, license compliance và migration; không dùng reproducibility như lý do không update.

## 30. Kiểm toàn vẹn artifacts giữa build, test và distribute

Một pipeline mobile tốt không xem "release" là lần rebuild không liên quan. Quy trình:

1. Build ở trusted runner với locked deps/toolchain và bảo vệ signing.
2. Đo/log source SHA, lock digests, environment versions, flags và artifact hash.
3. Test cùng artifact/binary profile (hoặc nếu test artifact khác, ghi rõ điểm khác).
4. Lưu signed AAB/IPA, dSYM/R8 mapping, test results và provenance.
5. Promote chính artifact đã chấp thuận theo digest, không tự chạy `assembleRelease` mới mà không reverify.
6. Theo dõi Play/App Store processing có thể thay final delivered package; không đòi final store APK bytes bằng local AAB hash.
7. Retain artifacts theo retention policy; release signing credentials không có trong uploaded logs/artifacts.
8. Nếu hash không đúng, dừng promotion dù build job ban đầu xanh.

### 30.1. Hai loại hash không được nhầm

- **Lock digest:** hash file lock(s) được chấp thuận; phản ánh input decision, không phải final binary.
- **Artifact digest:** hash exact AAB/IPA/mapping file tạo ra; dùng để đối chiếu/trace.
- **Runner image digest/ID:** metadata về image/tooling; một label không nhất thiết là immutable digest.
- **SBOM digest:** hash inventory/version report, không thay artifact digest.

Một attacker có thể tạo artifact độc hại từ dependencies được lock nếu build script xấu hoặc signing credential bị lộ. Vì vậy cần phân tầng protection thay vì một trường SHA-256 “trông có vẻ bảo mật”.

## 31. FieldNotes: sáu nhánh lỗi CI độc lập

Mỗi nhánh bắt đầu từ **runner và cache fixture mới**, các mã và output dưới đây là mô hình học tập, không phải CI logs đã được thu.

### 31.1. Nhánh A — Android dependency version drift

~~~text
Setup:
  Source c204, same Gradle wrapper and AGP.
  Project declares a compatible version range.
  No committed lock for releaseRuntimeClasspath.
Day 1:
  Resolve offline-sync 2.4.0.
Day 14:
  New compatible 2.5.0 becomes available.
Actual:
  Clean CI resolves 2.5.0; developer cache uses 2.4.0.
Expected:
  Reproducible locked graph, reviewed updates only.
Minimal test:
  Lock required configurations.
  Compare resolution on two clean runners.
~~~

**Hypothesis:** thiếu lock coverage, không tự động là “bad cache”. Nếu runners cùng lock nhưng bytes khác nhau thì chuyển sang artifact verification.

### 31.2. Nhánh B — SHA-256 mismatch cùng tọa độ

~~~text
Setup:
  Lock says com.vendor:offline-sync:2.5.0.
  Verification metadata expects SHA-256 H1.
Observed:
  Mirror returns artifact hash H2.
  H1 != H2.
Expected:
  Build FAIL; investigate artifact origin.
Unsafe:
  Auto-regenerate verification-metadata from H2.
Safe:
  Compare signatures/publisher/repository with trusted data.
~~~

Đây là **verification/supply chain incident**. Đừng xóa cache hoặc cập nhật checksum tùy tiện trước khi bảo toàn chứng cứ/source info.

### 31.3. Nhánh C — Cache hit nhưng output sai variant

~~~text
Setup:
  Custom task embeds buildEdition.
  Its output is cached.
Missing input:
  buildEdition is NOT declared as task input.
Run A:
  buildEdition=staging, output says STAGING.
Run B:
  buildEdition=release; FROM-CACHE returns STAGING.
Expected:
  Release output says RELEASE.
Fix:
  Declare buildEdition as @Input or safe Provider.
  Do not cache secret-dependent signing output.
~~~

Đây là **mô hình lỗi custom task**; `@Input` đúng giúp Gradle phân biệt outputs, nhưng vẫn cần end-to-end assert rằng artifact thực chứa configuration đúng.

### 31.4. Nhánh D — Xcode runner drift

~~~text
Setup:
  Package.resolved unchanged.
  Runner label stayed the same.
Monday:
  Observed Xcode version X.
Friday:
  Observed Xcode version Y.
Actual:
  Swift compiler reports a different diagnostic.
Expected:
  Reviewed exact Xcode/Swift/SDK toolchain.
Experiment:
  Same source and Package.resolved under X and Y.
~~~

Đừng kết luận package version đã đổi nếu lock không đổi; phải xác nhận Git SHA, Xcode build và actual package graph.

### 31.5. Nhánh E — Podfile.lock bị update trong CI

~~~text
Setup:
  Podfile.lock pins Pod A 1.4, Pod B 2.1.
Build script:
  "pod update" each CI run.
Actual:
  A and transitive B change to newer matching versions.
  Working tree Podfile.lock changes.
Expected:
  "bundle exec pod install" obeys locked graph.
  Unreviewed lock diff fails CI.
~~~

Một lock mismatch là lý do để làm PR cập nhật dependency, không phải xóa `Podfile.lock`.

### 31.6. Nhánh F — Fork PR đọc được private cache

~~~text
Setup:
  Shared cache contains private SwiftPM checkout.
  Untrusted PR can restore the cache.
Risk:
  PR code can read restored private source.
Expected:
  Private code/credentials never enter readable cache.
  No signing secrets for PR; isolated trust scopes.
Safe test:
  Use synthetic marker and inspect provider ACLs.
~~~

Đây là kịch bản **đe dọa giả định**, không phải một sự cố thật đã xảy ra. Không cố tình bỏ private credentials vào cache để chứng minh; kiểm policy/ACL bằng synthetic markers.

### 31.7. Mỗi nhánh cần chứng cứ khác

| Nhánh | Chứng cứ | Kết luận hợp lệ |
| --- | --- | --- |
| A | Resolved graph/lock diff | LOCK_DRIFT |
| B | Expected vs actual hash, source | VERIFICATION_FAILED |
| C | Task input/output warm vs fresh | CACHE_CORRECTNESS_FAIL |
| D | Actual Xcode/runner image logs | TOOLCHAIN_DRIFT |
| E | Podfile.lock pre/post CI diff | UNAPPROVED_UPDATE |
| F | Cache ACL/safe canary scope | CACHE_EXPOSURE_RISK |

## 32. Chẩn đoán theo triệu chứng, không theo phản xạ xóa cache

| Triệu chứng | Trước hết kiểm | Không làm ngay |
| --- | --- | --- |
| `Could not resolve X:Y` | Lock, repo/auth/network/metadata | `--write-locks` vô điều kiện |
| Dependency version khác | Missing lock coverage, dynamic range | Xóa mọi cache, đóng ticket |
| SHA mismatch | Checksum/repo/signer, cache evidence | Accept hash mới tự động |
| Gradle distribution hash fail | Wrapper URL/hash/trusted source | Bỏ `distributionSha256Sum` |
| `FROM-CACHE` output sai | Task inputs, variant and cache scope | Tắt toàn bộ cache mãi mãi |
| Configuration cache fails | Task/plugin config state | Ignore problems vĩnh viễn |
| Kotlin compiler error khác | Gradle/AGP/Kotlin/JDK actual | Nâng dependencies ngẫu nhiên |
| Swift module compiled with different toolchain | Xcode/Swift/DerivedData | Sửa đúng Package.resolved vô cớ |
| iOS SDK không có | Selected Xcode/runtime | `pod update` |
| Signing/provisioning failure | Cert/profile/entitlements/access | Cache private signing key |
| Disk full | Quotas/DerivedData/cleanup | Xóa symbols/release artifacts |
| Fork PR thiếu private package | CI trust policy | Cấp release secret cho PR |
| UI test intermittent timeout | Device contention/network | Nâng lock cho “ổn định” |
| Runner image đổi | Image version/Included Software | Báo lỗi upstream thiếu chứng cứ |
| CI xanh nhưng app gọi staging | Missing task input/build variant | Chỉ xóa test cache |

### 32.1. Khi nào mới xóa cache?

Khi có dấu hiệu cache **corrupted, stale, mis-scoped, tainted**, hoặc thí nghiệm A/B cần cold baseline, invalidate **scope nhỏ nhất** và ghi cache key/image trước. Việc xóa cache là phép thử có chủ đích, không phải bản sửa missing lock, plugin bug hoặc compromised repository.

### 32.2. Quy trình debug có đối chứng

1. Pin source/lock/toolchain và ca failure.
2. Ghi image version/cache key/first failing task.
3. Chạy cold với same inputs, trusted repository.
4. Chạy warm cùng inputs, so output + correctness.
5. Nếu cold pass/warm fail, nghi cache/undeclared input; nếu cả hai fail, nghi dependency/toolchain/source.
6. Với hash failure, điều tra nguồn trước khi xóa chứng cứ.
7. Fix đúng layer, thêm regression tests.
8. Đóng ticket sau khi build artifact và runtime tests pass.

## 33. Kiểm “clean-room” hai chiều: runners và caches

“Clean-room” ở đây chỉ nghĩa là **môi trường kiểm soát được inputs**, không phải được chứng nhận hermetic hay security sandbox.

| | Không restore cache | Restore trusted cache |
| --- | --- | --- |
| **Pinned runner A** | A1: baseline correctness | A2: warm correctness |
| **Pinned runner B** | B1: cross-runner reproducibility | B2: portability/scope correctness |

- A1/B1 phải resolve cùng locked graph, build/test success.
- A2/B2 có thể nhanh hơn nhưng output/config semantics phải không đổi.
- A1 fail vì remote repository outage, B1 có cache cũ pass **không chứng minh** project tự khôi phục được khi remote mất.
- Release signatures, timestamps, provisioning metadata có thể làm artifact bytes khác. Nếu đòi byte-identical, phải định nghĩa loại artifact và làm rõ inputs nondeterministic.

### 33.1. Không dùng “clean” như từ chung cho mọi test

`./gradlew clean` khác empty `GRADLE_USER_HOME`, khác disable remote build cache, khác no GitHub cache restore. Xcode DerivedData clean cũng không tự xóa SPM package checkout hay Pod cache. Báo cáo phải ghi **chính xác** những lớp cache bị reset.

## 34. Kotlin: tạo cache namespace từ các inputs không nhạy cảm

Một CI policy service có thể nhận **metadata đã thu từ build** và tạo namespace để tránh cache overlap. Hàm Kotlin dưới đây là pure function, không đọc máy/secret và **không tự cấp quyền** với cache backend.

~~~kotlin
data class RunnerFingerprint(
    val os: String,
    val arch: String,
    val jdk: String,
    val gradle: String,
    val sdk: String,
    val lockSha256: String,
    val trustTier: String
)

fun cacheNamespace(x: RunnerFingerprint): String {
    val fields = listOf(
        x.os, x.arch, x.jdk, x.gradle,
        x.sdk, x.lockSha256, x.trustTier
    )
    require(fields.all { it.isNotBlank() })
    require(x.lockSha256.length == 64)
    require(x.lockSha256.all {
        it in '0'..'9' || it in 'a'..'f'
    })
    require(
        x.trustTier == "trusted" ||
            x.trustTier == "untrusted"
    )

    // Real CI cache keys also need safe encoding,
    // provider-specific limits and ACL/namespace policy.
    return fields.joinToString("-")
}
~~~

### 34.1. JUnit xác minh thay toolchain/trust làm key thay

~~~kotlin
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CacheNamespaceTest {
    private val sha = "a".repeat(64)

    @Test
    fun changesInToolchainAndTrustChangeKey() {
        val baseline = RunnerFingerprint(
            os = "linux",
            arch = "x86_64",
            jdk = "jdk17",
            gradle = "gradle-reviewed",
            sdk = "api35",
            lockSha256 = sha,
            trustTier = "trusted"
        )
        val key = cacheNamespace(baseline)

        assertNotEquals(
            key, cacheNamespace(
                baseline.copy(jdk = "jdk21")
            )
        )
        assertNotEquals(
            key, cacheNamespace(
                baseline.copy(trustTier = "untrusted")
            )
        )
        assertTrue(key.contains(sha))
    }
}
~~~

**Lưu ý:** `jdk17` và `jdk21` ở đây chỉ là strings trong fixture, **không** khẳng định project tương thích hai JDK. Namespace key không thể ngăn attacker cố tạo cùng chuỗi ở một cache provider cho phép ghi không kiểm soát; **quyền writer/readers phải do backend và workflow policy thực thi**.

### 34.2. Không hash secret vào cache key rồi coi là an toàn

Hash hoặc base64 của secret không nhất thiết làm secret được phép xuất bản. Cache keys/logs có thể bị đọc, dictionary attacks với secret yếu có thể làm lộ; signing keystore/keychain hay token không nên tham gia cache key/archived metadata. Dùng feature flags **không nhạy cảm** và build flavor là inputs; secret-dependent steps cần isolation thích hợp.

## 35. Swift: đọc `Package.resolved` để kiểm tra revision có hiện diện

Một script/CI tool có thể parse JSON `Package.resolved` để kiểm package identities và pinned revisions. Đây là **bộ đọc minh họa**, không tự resolve, không verify source signatures và không thay Xcode/SwiftPM build.

~~~swift
import Foundation

struct PackagePin: Decodable {
    let identity: String
    let location: String?
    let state: State

    struct State: Decodable {
        let revision: String?
        let version: String?
        let branch: String?
    }
}

struct ResolvedPackages: Decodable {
    let pins: [PackagePin]
}

func inspectResolvedPackages(
    data: Data
) throws -> [String] {
    let resolved = try JSONDecoder().decode(
        ResolvedPackages.self,
        from: data
    )

    return resolved.pins.map { pin in
        let revision = pin.state.revision ??
            pin.state.version ?? "UNSPECIFIED"
        return pin.identity + "@" + revision
    }.sorted()
}
~~~

### 35.1. Vì sao parser không tự là security gate?

- `Package.resolved` schema/version có thể thay theo SwiftPM/Xcode; binary artifacts, registry/local packages và source checkout pins có cấu trúc khác nhau.
- Mẫu cố ý chỉ parse những trường common và không kiểm `checksum` hoặc Git URL host reputation.
- `UNSPECIFIED` không phải một lock hợp lệ: trong CI thật phải fail khi gặp case không support, thay vì nhận nó như version.
- Private package locations có thể chứa host/tên dự án không công khai; đừng log full `location` trên public jobs.
- `Package.resolved` chỉ là dữ liệu; đã parse thành công vẫn cần clean Xcode build với `-disableAutomaticPackageResolution` và toolchain đúng.

### 35.2. XCTest kiểm parser bằng JSON fixture hoàn toàn synthetic

~~~swift
import XCTest

final class PackageResolvedInspectionTests:
    XCTestCase {

    func testPinnedRevisionsParsedAndSorted()
        throws {

        let example = """
        {
          "version": 2,
          "pins": [
            {
              "identity": "zeta",
              "location": "https://example.invalid/zeta",
              "state": {
                "revision": "abc123",
                "version": "1.0.0"
              }
            },
            {
              "identity": "alpha",
              "location": "https://example.invalid/alpha",
              "state": {
                "revision": "def456",
                "version": "2.0.0"
              }
            }
          ]
        }
        """
        let actual = try inspectResolvedPackages(
            data: Data(example.utf8)
        )
        XCTAssertEqual(
            actual,
            ["alpha@def456", "zeta@abc123"]
        )
    }
}
~~~

Các revisions 6 ký tự là **fixture parser**, không phải full Git SHA/thực tế package của FieldNotes. Không chạy tool/build nào trong công việc viết bài STEP 4.

## 36. Ma trận hồi quy 60 ca cho lock, cache và runner

Quy ước: **R** = resolution/lock checks, **V** = artifact verification/provenance, **C** = cache behavior, **E** = environment/toolchain, **S** = security/release trust, **I** = runtime integration. Một test có thể có nhiều tầng. Bảng là **thiết kế**, chưa phải 60 tests đã chạy.

| ID | Tình huống | Tầng | Expected và evidence |
| --- | --- | --- | --- |
| TC01 | Gradle Wrapper version khác developer | E | CI dùng reviewed Wrapper |
| TC02 | Wrapper `distributionSha256Sum` mismatch | V+S | Fail, không bỏ checksum |
| TC03 | Gradle Wrapper JAR bị thay | V+S | Detect/deny unreviewed tool |
| TC04 | `libs.versions.toml` thay direct range | R | Lock review bắt drift |
| TC05 | Dynamic version nhưng không lock | R | Missing lock gate fail |
| TC06 | Direct dependency changed, transitive unchanged | R | Exact graph diff rõ |
| TC07 | Transitive dependency changed không review | R | Locked resolution fail |
| TC08 | releaseRuntimeClasspath đã lock | R | Stable locked runtime |
| TC09 | debug runtime khác release và chưa lock | R | Report coverage missing |
| TC10 | test/annotation processor config thiếu lock | R | Add configuration coverage |
| TC11 | Legacy buildscript classpath không lock | R | Review riêng plugin deps |
| TC12 | Gradle lock ghi cho module A nhưng không B | R | Separate project locks |
| TC13 | `--write-locks` chạy trong CI PR | R+S | Fail unreviewed mutation |
| TC14 | `--refresh-dependencies` nhưng lock không đổi | R | No unintended version update |
| TC15 | `--offline` với cache thiếu một artifact | R+C | Fail availability, không giả pass |
| TC16 | Artifact same coordinate khác bytes | V | SHA mismatch and investigate |
| TC17 | Trust baseline generated từ compromised source | V+S | Manual provenance review |
| TC18 | PGP signature missing/untrusted key | V | Enforce verification policy |
| TC19 | Plugin artifact checksum changed | V+S | Verify plugin graph too |
| TC20 | Java major đổi, AGP incompatible | E | Explicit JDK/AGP compatibility failure |
| TC21 | AGP/Kotlin plugin changed without lock review | E+R | Toolchain change gated |
| TC22 | compileSdk/build-tools revision missing | E | Detect missing SDK |
| TC23 | Native NDK version drift | E+I | Exact NDK/ABI outputs verified |
| TC24 | Android emulator API profile drift | E+I | Emulator test provenance |
| TC25 | Build succeeds but installed app fails min API | I | Device smoke gate |
| TC26 | Swift Package.resolved missing in repo | R | Block/review package resolution |
| TC27 | Xcode automatic package resolution modifies lock | R | Disabled in CI and detected |
| TC28 | SwiftPM source revision changed under same range | R | Lock controls exact revision |
| TC29 | SPM binary artifact checksum mismatch | V | Fail distribution verification |
| TC30 | Private Swift package auth unavailable | R+S | Scoped access, fail safely |
| TC31 | Podfile.lock missing | R | Commit and lock graph |
| TC32 | CI runs `pod update` | R | Detect unexpected lock diff |
| TC33 | CocoaPods tool version changes | E | Gemfile.lock/Bundler pin |
| TC34 | Gemfile.lock missing | R+E | Ruby tools not reproducible |
| TC35 | Xcode version changed on same runner label | E | Observed version/image drift |
| TC36 | Swift compiler version differs | E | Pin/matrix or failure |
| TC37 | iOS Simulator runtime missing | E+I | Infra failure, not package bump |
| TC38 | iOS signed archive differs only metadata | V+S | Explain non-byte identical |
| TC39 | Gradle dependency cache miss | C | Fetch exact locked artifacts |
| TC40 | Gradle task `UP-TO-DATE` vs `FROM-CACHE` | C | Counts classified correctly |
| TC41 | Task omitted `@Input` environment variable | C+I | Warm output must match cold semantics |
| TC42 | Configuration cache stores unsupported task state | C | CI reports problem, not ignore |
| TC43 | Configuration cache shared without isolation | C+S | Block sensitive restore |
| TC44 | Android OS/arch cache scope mismatch | C+E | Key prevents cross-profile reuse |
| TC45 | iOS DerivedData from different Xcode | C+E | Rebuild/invalidate scoped cache |
| TC46 | SwiftPM private checkout in public cache | C+S | Block exposure, audit ACL |
| TC47 | Ruby gems compiled for different architecture | C+E | Arch-specific cache key |
| TC48 | Two jobs write same cache key unexpectedly | C | Writer isolation/policy |
| TC49 | Restore fallback crosses trust tier | C+S | Deny lower-trust source |
| TC50 | Fork PR reads default cache secrets | C+S | Secrets absent; readable scope considered |
| TC51 | Fork PR pushes into trusted cache | C+S | Backend denies untrusted writes |
| TC52 | `pull_request_target` executes untrusted code with token | S | Privileged workflow blocked |
| TC53 | CI logs dump credentials/environment | S | Redact, least privilege |
| TC54 | Release signing key stored in build cache | S | Forbidden, incident response |
| TC55 | Runner self-hosted retains keychain from prior job | E+S | Ephemeral isolated signing |
| TC56 | Release rebuild silently changes artifact | V+S | Promote same verified digest |
| TC57 | Missing dSYM/R8 mapping after cache cleanup | V+I | Preserve symbols as artifacts |
| TC58 | Warm passes, cold fails because remote disappeared | R+C | Not reproducible from clean source |
| TC59 | 59/60 pass, verification mismatch remains | V+S | Block release despite pass rate |
| TC60 | 60 test definitions exist but 20 NOT_RUN | R+C+E | Report coverage, no fake 60/60 |

### 36.1. Tầng test và ý nghĩa pass

- **R:** resolver/lock commands xác nhận graph cho đúng Gradle module/variant và SwiftPM/Pod targets.
- **V:** SHA/signature/provenance áp lên bytes/hashes thật, không lấy placeholder từ tài liệu.
- **C:** cold vs warm outputs, cache keys/ACL/hit rates, không chỉ build duration.
- **E:** actual runner/Xcode/JDK/SDK versions, không chỉ branch config file.
- **S:** cache/secret/trust boundaries, signed artifact promotion và release permissions.
- **I:** app có thể cài, khởi chạy, permissions/offline workflows không bị phá.

### 36.2. Ma trận theo thời điểm

| Thời điểm | Ưu tiên | Vì sao |
| --- | --- | --- |
| Mỗi PR | Lock consistency, pure tests, checksum gates, nonprivileged builds | Nhận drift sớm |
| Nightly | Clean/warm runner matrix, emulator/simulator integration | Catches toolchain/cache flake |
| Update dependencies | Lock diff, verification review, CVE/license scan, release regression | Supply chain |
| Update runner image | A/B old/new toolchain, platform compatibility | Isolate environmental change |
| Release candidate | Protected branch, signed artifact digest, device QA, rollback evidence | Release correctness |
| Incident | Preserve original hashes/cache keys/source, security triage | Không che dấu bằng clear cache |

### 36.3. “Pass rate” không thắng được hard blockers

Nếu `59/60` cases pass và `TC59` phát hiện artifact checksum không đúng, tỷ lệ `98,33%` không cho phép phát hành: đây là integrity failure. Ngược lại `TC60` không chạy 20 ca thì không được kết luận `60/60 PASS` chỉ vì workflow YAML đã liệt kê 60 tests.

## 37. Anti-patterns: lỗi thường gặp khi cố làm CI nhanh

| Sai lầm | Vì sao nguy hiểm/sai | Thực hành đúng |
| --- | --- | --- |
| Dùng Gradle có sẵn trên runner thay Wrapper | Version drift | Committed, checked Wrapper |
| Không review `gradle-wrapper.jar` | Tool execution supply chain | Validate trusted Wrapper |
| Pin Gradle URL nhưng không có SHA | Distribution byte tampering | `distributionSha256Sum` từ official source |
| Nghĩ `libs.versions.toml` đã lock transitive | Graph vẫn đổi | Gradle dependency locking |
| Chỉ lock release, quên debug/test/processors | Hidden dependency drift | Configuration coverage matrix |
| Tự chạy `--write-locks` trong mọi CI run | Lock thay mà không review | Dedicated dependency PR |
| Xóa lock để build qua | Không reproducible | Investigate resolution |
| Dùng `+`/SNAPSHOT trong production không kiểm soát | Same coordinate có thể thay | Approved immutable versions/lock policy |
| Coi lockfile là checksum | Cùng version bytes có thể khác | Verification metadata |
| Tự chấp nhận checksum mới khi mismatch | Hợp thức hóa compromise | Security triage |
| Tin checksum từ artifact vừa tải về | Không có trust anchor độc lập | Verify provenance |
| Thay repo mirror mà không review | Artifacts/metadata khác | Repository trust policy |
| Xóa toàn bộ cache mỗi khi build fail | Che root cause/tốn network | Targeted diagnostics |
| Gọi `./gradlew clean` là cold build | User Home cache vẫn còn | Explicit cache/reset protocol |
| Gọi `--offline` là hermetic | Chỉ dùng dependency cache | Declare all inputs/network policy |
| Đếm UP-TO-DATE là FROM-CACHE | Sai hit metrics | Parse task outcomes riêng |
| Dùng one cache key cho all OS/arch | Native output mismatch | Include relevant dimensions |
| Hash mỗi commit vào dependency cache key | Hit rate giảm không cần thiết | Keys based on deps/toolchain |
| Restore prefix không xét trust | Poisoned fallback | Scope and ACL |
| GitHub cache chứa signing keystore/token | Secrets exposed | Secret store, no cache |
| Dùng `pull_request_target` cho untrusted build với write token | Privilege escalation | Separate unprivileged PR jobs |
| Dùng floating `@main` cho third-party action | Code changes across runs | Lock/pin reviewed action |
| Dùng `setup-java cache:gradle` cùng `setup-gradle` cache | Interference/duplication | Choose one mechanism |
| Không khóa runner OS/image class | Preinstalled tools drift | Versioned selection + image provenance |
| Tin `macos-15` nghĩa exact Xcode | Image updated | Log/pin selected Xcode |
| Không lưu `xcodebuild -version` | Không thể debug compiler drift | Environment fingerprint |
| Để `Package.resolved` bị `.gitignore` | CI auto resolve | Commit correct lock path |
| Chạy `swift package update` trong release CI | Changes package graph | Lock-maintenance PR |
| Gọi SwiftPM lock là bảo đảm binary provenance | Source may be compromised | Artifact/source verification |
| Chạy `pod update` mỗi CI build | Pods đổi transitive | `pod install` + lock diff check |
| Commit Podfile nhưng quên Podfile.lock | Graph không cố định | Commit both |
| Cài CocoaPods/Fastlane mới nhất mỗi run | Tool version drift | Gemfile.lock + bundle exec |
| Cache toàn bộ DerivedData qua Xcode versions | Module/compiler mismatch | Scope tightly or avoid |
| Cache private SwiftPM source cho fork PR | Source leak | Separate trust scopes |
| Self-hosted runner dùng cùng user cho PR và release | Keychain/credentials may leak | Isolated/ephemeral runner |
| Không dọn Simulator state ở test farm | Flaky tests | Per-job device management |
| Cho cache output chứa secrets | Secret propagation | Noncacheable sensitive steps |
| Task thiếu `@Input`/`@OutputFile` | Wrong cache reuse | Correct task modeling |
| Bật configuration cache rồi bỏ hết warnings | Config state mismatch | Fix tasks/plugins |
| Chỉ đo warm build và tuyên luôn nhanh hơn | Sample bias | Cold/warm controlled trials |
| Đo 5 runs rồi gọi P95 sản phẩm | Sample quá ít | Larger cohort data |
| Tính speedup bằng % tiết kiệm | Hai phép đo khác | Speedup = cold/warm |
| CI xanh nhưng không chạy test offline | Mobile requirements unverified | Device/integration QA |
| Rebuild lại ở release job mà không so digest | Unreviewed artifact | Promote same tested artifact |
| Xóa dSYM/mapping để tiết kiệm cache | Crash diagnostics mất | Store symbols as artifacts |
| Thấy 59/60 xanh nên bỏ integrity fail | Supply chain risk | Hard release gate |

### 37.1. Chọn đúng mục tiêu tối ưu

Nếu jobs tiêu 18 phút cold và 7 phút warm, hiệu quả cache là đáng đo nhưng **build đúng/tin cậy là điều kiện bắt buộc trước hiệu năng**. Một cache trả output sai trong 2 phút không phải tối ưu thành công; một clean build chậm nhưng đúng là baseline cần để phát hiện lỗi cache.

### 37.2. Không tạo “reproducibility giả”

Một file YAML với các trường `jdk: 17`, `xcode: stable`, `sdk: installed` không bảo đảm runner thực chạy đúng. Phải có **actual version outputs + locked dependency graph + checksum/source verification + build result + runtime tests**; những metadata này cần gắn artifact release.

## 38. Bài tập thực hành A–Z

**Quy ước:** Dữ kiện dùng chung là FieldNotes `FN-CI-204` ở mục 5; trừ khi nói khác, mỗi bài **độc lập**, không cộng dồn kết quả. Lệnh/yaml trong bài là ví dụ giáo dục, không có job thực nào được kích hoạt. Người học cần nêu **nguyên nhân, chính sách sửa, phép kiểm có thể quan sát và ranh giới an toàn**.

### Bài A — Version catalog vs lockfile

Trong `libs.versions.toml`, thư viện A khai báo version 2.4; thư viện A phụ thuộc transitively vào B với range 1.x. Sau một tuần, B đổi từ 1.5 sang 1.6 trên clean CI. Vì sao version catalog chưa đủ và file nào của Gradle cần được commit?

### Bài B — Scope Gradle locking

App đã bật `lockAllConfigurations()` và ghi `releaseRuntimeClasspath` nhưng unit tests resolve một annotation processor mới. Test CI nên kiểm những configurations nào trước khi gọi “đã lock toàn bộ”?

### Bài C — Gradle Wrapper

`gradle-wrapper.properties` có đúng `distributionUrl` nhưng thiếu `distributionSha256Sum`. Rủi ro là gì? Lấy expected checksum từ đâu và có cần review wrapper JAR không?

### Bài D — Dependency checksum mismatch

Lock giữ `offline-sync:2.5.0`, verification metadata giữ SHA H1, runner download H2. CI nên làm gì? Có được tự generate lại expected hash rồi thông báo PASS không?

### Bài E — Dynamic version và offline cache

Repo khai báo một dynamic version, developer build offline từ cache cũ thành công, CI sạch online resolve bản khác. Một lượt `--offline` pass chứng minh điều gì và không chứng minh điều gì?

### Bài F — Gradle `--write-locks`

Một PR chỉ sửa UI, pipeline lại chạy `--write-locks` và commit lock mới nếu có. Có nên cho phép không? Nên tổ chức workflow nào cho dependency upgrades?

### Bài G — `--refresh-dependencies`

Một dependency đang locked `2.4.0`, developer chạy `--refresh-dependencies`. Có tự thành `2.5.0` không? Cần phân biệt những gì ở resolution và artifact download?

### Bài H — Task thiếu @Input

Custom task sinh `edition=staging` hoặc `edition=release` nhưng biến edition không khai báo `@Input`. Warm release CI khôi phục output staging. Viết nguyên nhân và tối thiểu hai test/biện pháp sửa.

### Bài I — UP-TO-DATE vs FROM-CACHE

Log có 10 tasks `UP-TO-DATE` và 6 tasks `FROM-CACHE`. Có thể báo “16 remote cache hits” không? Tại sao?

### Bài J — Configuration cache vs build cache

Một pipeline bật `--configuration-cache`, job thứ hai không chạy lại configuration phase nhưng compile vẫn chạy. Có phải caching sai? Phân biệt hai loại cache và giới hạn plugin support.

### Bài K — Runner image trôi

CI dùng `ubuntu-24.04` cố định, 2 tuần sau preinstalled Android SDK build tools thay revision. Có thể nói runner đã pin hoàn toàn không? Cần log và pin thêm gì?

### Bài L — Cross-OS cache

Android build cache outer layer dùng cùng key cho Linux x86_64 và macOS arm64. Nếu task output chứa native binary, có thể reuse không? Nêu key/trust scope đúng.

### Bài M — Cold vs warm

Dữ liệu FieldNotes: cold runs `18,20,17,19,16` phút; warm runs `7,8,6,7,7` phút. Tính trung bình, thời gian tiết kiệm, phần trăm tiết kiệm và speedup.

### Bài N — Hit rate

Trong 5 cache restores có `HIT,HIT,MISS,HIT,HIT`. Hit rate bao nhiêu? Nó có tự suy ra từ warm duration 7 phút không?

### Bài O — Cache đọc được từ fork PR

Trusted cache có private SwiftPM checkout nhưng PR fork chỉ có quyền **read-only** cache. Vẫn có nguy cơ gì? Nêu phương án đúng mà không cần cấp signing secrets cho PR.

### Bài P — `pull_request_target`

Một workflow `pull_request_target` checkout code của fork rồi chạy Gradle script với token ghi repository và signing credentials. Phân tích trust-boundary failure và thiết kế thay thế.

### Bài Q — SwiftPM resolved file

Project Xcode khai báo `from: "2.1.0"` cho một package, nhưng không commit `Package.resolved`. Tháng sau Xcode chọn revision mới. Cách khắc phục trên dev và CI?

### Bài R — iOS lockfile và compiler

`Package.resolved` không đổi nhưng Xcode được nâng qua runner image, Swift compile error mới xuất hiện. Có thể suy package có bug mới không? Mô tả thí nghiệm A/B.

### Bài S — Pod install vs pod update

`Podfile.lock` có Pod A 1.4. Dev chạy `pod update` trong mỗi CI job. Có thể đổi gì? Lệnh phù hợp CI và cách khóa CocoaPods tool version là gì?

### Bài T — Bundler

Hai runner có cùng `Podfile.lock` nhưng CocoaPods/Fastlane version khác. Có thể có khác biệt build không? Cần những file/lệnh nào để pin tools?

### Bài U — DerivedData sai Xcode

Một cache DerivedData được restore từ Xcode X lên Xcode Y làm báo lỗi “module compiled with a different version”. Quy trình fix có chủ đích là gì? Có nên xóa mọi cache trên tổ chức mãi mãi?

### Bài V — Self-hosted signing runner

Runner macOS dùng chung user cho fork PR và release build, keychain có certificate release. Kể ba rủi ro và thiết kế isolation an toàn.

### Bài W — Cùng source, hai ký số khác nhau

Hai IPA đều qua tests nhưng SHA-256 khác nhau dù `Package.resolved` giống. Có đủ để kết luận compiler nondeterministic không? Những inputs nào cần kiểm?

### Bài X — Cache hit 100% nhưng chậm

Một job build không cache mất 8 phút. Khi restore cache có 100% hits nhưng mất 12 phút vì tải và giải nén cache quá lớn. Có nên giữ cách cache này không? Đo những phần nào?

### Bài Y — Tỷ lệ pass và release

Ma trận có 60 ca, 59 PASS, TC59 phát hiện checksum của một artifact không khớp expected hash. Tính pass rate và quyết định release; vì sao không được dùng điểm trung bình?

### Bài Z — Thiết kế pipeline bền vững

Hãy thiết kế ít nhất tám bước cho FieldNotes khi nâng đồng thời Kotlin/AGP/Gradle và Xcode/SwiftPM nhưng chỉ một biến được review mỗi thí nghiệm. Bao gồm provenance, locks, checksums, cache scopes, runner versions, cold/warm controls, Android/iOS tests, signing và rollout.

## 39. Đáp án tự đối chiếu A–Z

<details>
<summary>Mở lời giải và các tiêu chí kiểm chứng</summary>

- **A:** Version catalog giữ declaration của A nhưng không tự khóa exact B transitive. Gradle project cần bật dependency locking và commit `gradle.lockfile` đúng configurations; CI verify graph không đổi.
- **B:** Không chỉ `releaseRuntimeClasspath`; phải xét `debugRuntimeClasspath`, `compileClasspath`, `testDebugUnitTest`, annotation processors/KSP/KAPT, AndroidTest/release variants, included builds/buildSrc và plugin/buildscript dependencies theo build architecture. `lockAllConfigurations` chỉ áp lên configs được resolve; phải thực sự exercise chúng.
- **C:** Không có SHA-256 của distribution thì thiếu integrity check khi tải Wrapper. Lấy `distributionSha256Sum` từ Gradle release checksums nguồn chính thức độc lập; review/validate Wrapper JAR/scripts và version/compatibility.
- **D:** **FAIL/QUARANTINE**. Giữ expected H1, lưu actual H2 và repository/mirror metadata, kiểm official signer/provenance; không tự update verification để “cho pass”. Có thể là tampering hoặc cache/repository corruption.
- **E:** `--offline` pass nghĩa các dependencies cần cho invocation có sẵn trong cache. Nó **không** khóa dynamic version, không chứng minh runner khác/cold sẽ resolve same version, không chứng minh origin trust.
- **F:** Không. PR chỉ UI không được tự sửa lock. Dùng dependency update PR riêng, chạy `--write-locks` có kiểm soát, review lock + verification diffs, clean builds, tests rồi merge.
- **G:** Không tự nâng locked version nếu lock vẫn pin 2.4.0 và constraints hợp. `--refresh-dependencies` làm resolver kiểm/tải lại metadata/artifacts theo chính sách; muốn nâng, đổi declared requirement/resolution + lock qua reviewed update.
- **H:** Task dùng biến edition mà không khai báo input khiến cache key thiếu. Khai báo `@Input`/Provider, output artifact path/variant; test cold/warm staging→release với output assertion; tách secret-dependent steps khỏi cache.
- **I:** Không. `UP-TO-DATE` nghĩa task outputs tại chỗ phù hợp inputs; `FROM-CACHE` nghĩa restore output từ cache. 6 `FROM-CACHE` chưa chắc đều từ remote (có thể local), không báo “16 remote hits”.
- **J:** Không sai. Configuration cache tránh tính lại task graph; build cache phục hồi task outputs nếu cacheable và key match. Compile vẫn chạy nếu output không có/khác inputs; kiểm plugin compatibility và không bỏ qua errors.
- **K:** `ubuntu-24.04` pin OS image family, **không** exact image revision/preinstalled SDK. Ghi actual image ID, JDK/AGP/Gradle/SDK/NDK/build-tools; provisioning packages/versioning rõ hoặc dùng managed image.
- **L:** Không reuse native outputs across OS/arch tùy tiện. Scope key theo OS/arch/toolchain/SDK/lock và trust tier, kiểm output/task inputs; security ACL của cache backend quan trọng hơn key string.
- **M:** Cold tổng `90` nên average `18,0 phút`; warm tổng `35` nên average `7,0 phút`. Tiết kiệm `11 phút`, giảm `11/18×100 ≈ 61,11%`, speedup `18/7 ≈ 2,57×`.
- **N:** Hit rate `4/5 = 80%` của năm restores. Không tự suy từ thời gian 7 phút: duration còn gồm compile, tests, network, queue, cache restore/upload, runner load.
- **O:** Fork PR vẫn **đọc được** private source khi cache được restore; read-only chỉ chặn writes. Cần không đặt private deps/secrets trong cache readable scope, tách runner/cache trust, policy least privilege, audit/rotate nếu đã exposed.
- **P:** `pull_request_target` privileged context kết hợp checkout fork code → untrusted Gradle scripts có thể dùng token/signing credentials. Tách unprivileged `pull_request` tests không secrets, protected trusted release workflow với approvals và artifact promotion.
- **Q:** Commit `Package.resolved` được Xcode/SwiftPM tạo, review package revisions; trong CI dùng `xcodebuild -disableAutomaticPackageResolution`, không tự update. Kiểm ignore rules và packages reachable.
- **R:** Không. Có thể do compiler/SDK/runner image drift. A/B cùng source + Package.resolved: chạy Xcode X và Y, ghi `xcodebuild -version`/Swift/SDK, so diagnostics; giữ package graph cố định.
- **S:** `pod update` có thể nâng Pod A và transitives theo constraints, sửa lock. CI dùng `bundle exec pod install`/deployment policy, kiểm lock không thay; `Gemfile.lock` + Bundler pin CocoaPods tool version.
- **T:** Có thể. Version Ruby/Pods/Fastlane khác tạo project/build scripts/packaging khác. Commit `Gemfile`/`Gemfile.lock`, dùng `bundle install` ở chế độ frozen theo policy và `bundle exec pod/fastlane`, ghi actual versions.
- **U:** Invalidate chỉ DerivedData/module caches không tương thích, kiểm selected Xcode và full runner image; test cold/warm, fix cache key scopes. Không xóa mọi tổ chức cache vô hạn hoặc đổi `Package.resolved` khi lỗi do compiler version.
- **V:** Rủi ro untrusted code đọc keychain/cert/private repos, ghi poisoned outputs/caches, kéo dài process/state sang release. Dùng separate trust pools/ephemeral macOS runners, temporary keychain, approvals, no fork signing secrets, cleanup/monitoring.
- **W:** Không. Signing timestamp, provisioning profile, Xcode/archive metadata, compiler flags, asset ordering và toolchain có thể khác. So provenance/unsigned content, signing identities, Build/SDK versions và input closure trước khi kết luận nondeterministic compiler.
- **X:** Không hiệu quả theo số liệu. Đo cache restore/download 12 phút, upload, unpack, task savings, network latency và baseline clean 8 phút; điều chỉnh cache contents/size/scope hoặc tắt loại cache đó, **không** bỏ integrity controls.
- **Y:** `59/60×100 ≈ 98,33%` nhưng **BLOCK RELEASE** vì checksum mismatch là integrity/supply chain failure. Tỉ lệ pass không thể bù cho hard security gate; cần xác minh upstream/artifact rồi rerun.
- **Z:** Một kế hoạch gồm: (1) lưu source/locks/toolchain baseline và metrics; (2) phân loại riêng Gradle/AGP/Kotlin và Xcode/SwiftPM deltas; (3) test A/B one-variable/2×2 matrix; (4) cập nhật Gradle lock + verification / `Package.resolved` qua PR; (5) chọn actual runner images/Xcode/JDK/SDK versions; (6) thiết kế cache trust scope/keys, PR read-only không secrets; (7) chạy cold/warm tests và compare outputs; (8) Android emulator/physical + iOS Simulator/physical offline/lifecycle tests; (9) release signing job isolated, artifacts hashed/promoted, retain dSYM/mapping; (10) canary rollout và rollback/monitoring. Không claim release PASS nếu verification/signing/integration còn NOT_RUN.

</details>

### 39.1. Rubric chấm bài

Một đáp án tốt phải xác định **đúng lớp gây biến động** (version resolution, artifact byte verification, toolchain, cache, CI trust, release signing), chỉ ra **một test có oracle**, có **trường provenance** cần quan sát và có **biện pháp fail closed** khi thiếu chứng cứ. Phép tính phải ghi đơn vị/phạm vi (minutes per run, hit count), không suy sản phẩm production từ 5 số giả định.

Các cách trả lời **“cứ xóa cache”**, **“lockfile là đủ để bảo mật”**, **“cache read-only không thể lộ gì”** hay **“CI xanh dù checksum sai vẫn phát hành được”** đều không đạt.

## 40. Checklist CI: lock, cache, runner và tính tái lập

**Nguồn và graph dependency**

- [ ] Có Git commit nguồn chính xác và working tree được kiểm soát.
- [ ] Gradle Wrapper được commit gồm scripts, JAR và properties.
- [ ] Wrapper distribution version phù hợp AGP/JDK và có SHA-256 từ Gradle source chính thức.
- [ ] Version catalogs được dùng cho declaration, không bị coi là lockfile.
- [ ] Dependency locking được bật ở đúng Gradle projects/configurations có thể resolve.
- [ ] Release, Debug, tests, processors, buildscript/included builds được đánh giá lock scope.
- [ ] `gradle.lockfile` hoặc vị trí custom đúng của mỗi project được commit, không bị CI tự sửa.
- [ ] Không có dynamic/SNAPSHOT unreviewed trong production dependencies; nếu có exception phải được quản lý.
- [ ] Dependencies graph/lockfile diff được xem trong PR tăng version.
- [ ] Các plugins, buildSrc, included builds và repository definitions thuộc scope review.
- [ ] Verification metadata SHA-256/trusted signatures được tạo và review từ trusted baseline.
- [ ] Checksum mismatch gây fail, không auto update expected values.
- [ ] Có repository/mirror availability và trust policy, không coi cache là nguồn truth.
- [ ] Có SBOM/vulnerability/license review trong dependency maintenance.
- [ ] Không bỏ qua Gradle verification warnings/errors để giữ CI xanh.

**Android toolchain và build correctness**

- [ ] Ghi actual `java -version` và `./gradlew --version` từ runner.
- [ ] JDK/Gradle/AGP/Kotlin versions phù hợp compatibility matrix.
- [ ] Ghi compileSdk, Android SDK platform/Build Tools installed revisions.
- [ ] NDK/CMake/ABI và 16 KiB page-size compatibility được kiểm nếu app có native code.
- [ ] Ghi runner OS/image revision và CPU architecture.
- [ ] Không dùng `ubuntu-latest` như bằng chứng exact immutable runner.
- [ ] Có unit, integration/emulator và physical release-like tests theo mức rủi ro.
- [ ] Debug/Release variants có environment/feature flags đúng và không reuse output sai.
- [ ] Custom Gradle tasks khai báo inputs/outputs và provider values đúng.
- [ ] Các tasks có secret-dependent outputs không bị đưa vào shared build cache.
- [ ] R8 mapping/native debug symbols được lưu dưới dạng artifacts riêng cho từng release.

**iOS toolchain và dependency managers**

- [ ] Xcode version/build, Swift compiler, iOS SDK và macOS image được ghi.
- [ ] Xcode selection/`DEVELOPER_DIR` được thiết lập trước các tools dùng Xcode.
- [ ] `Package.resolved` của Xcode/SwiftPM được commit đúng đường dẫn shared data.
- [ ] `Package.resolved` không bị `.gitignore` loại nhầm.
- [ ] CI dùng `-disableAutomaticPackageResolution` khi dự án có policy locked packages.
- [ ] SwiftPM source revision/registry/binary artifacts được review/trust.
- [ ] `Podfile` và `Podfile.lock` được commit nếu CocoaPods được dùng.
- [ ] `pod install` thay vì `pod update` trong normal CI; lock diff được kiểm.
- [ ] `Gemfile`/`Gemfile.lock` được quản lý nếu CocoaPods/Fastlane chạy qua Bundler.
- [ ] Ruby version/architecture và CocoaPods/Fastlane versions được ghi.
- [ ] `Cartfile.resolved`/Flutter/pub/Node lockfiles cũng có policy nếu stack dùng.
- [ ] Private packages không bị copy sang cache mà untrusted PR có thể đọc.
- [ ] DerivedData/ModuleCache không reuse tùy tiện qua Xcode/SDK/arch khác.
- [ ] Simulator runtime/device state được quản lý, không lấy Simulator pass làm physical pass.
- [ ] dSYM/IPA/archive hash/provisioning identities được giữ và gắn đúng release.

**Cache đúng và bảo mật**

- [ ] Phân biệt dependency cache, build cache, configuration cache, workflow cache và artifacts.
- [ ] Cache keys chứa những inputs phù hợp: OS/arch/toolchain/lock/variant/trust tier.
- [ ] Cache backend enforcement không dựa chỉ vào tên key string.
- [ ] Restore fallback keys không vượt qua trust boundary.
- [ ] Cache writers từ fork PR không thể poison scope của trusted release jobs.
- [ ] Read-only fork PR vẫn không thể đọc private dependencies/secrets.
- [ ] Không đưa keystore, keychain, certificates, credentials, tokens vào caches.
- [ ] Có quyền read/write khác nhau cho PR, protected main, nightly và release.
- [ ] Không cache Gradle User Home bằng hai actions khác nhau trùng chức năng.
- [ ] Configuration cache được bật chỉ khi plugin/tasks tương thích và state security cho phép.
- [ ] Cache encryption key (nếu dùng) được giữ trong secret store và có policy riêng.
- [ ] Cache TTL/quota/cleanup được kiểm; cache miss không làm build sai.
- [ ] Có cold run từ runner sạch và warm run cùng inputs để kiểm correctness.
- [ ] `FROM-CACHE`/`UP-TO-DATE`/executed tasks được đếm riêng.
- [ ] Cache hit rate và restore/upload overhead được đo, không chỉ wall time.
- [ ] Không tự xóa mọi cache khi lỗi resolution, verification hay security.

**Runner trust và release**

- [ ] PR jobs chạy không signing secrets và token quyền tối thiểu.
- [ ] Không chạy untrusted fork code trong privileged `pull_request_target` checkout.
- [ ] Third-party actions được lock/pin theo security policy (full SHAs nếu không dùng workflow lock).
- [ ] Hosted image version và Included Software được ghi ở mỗi job.
- [ ] Self-hosted runners có isolation/workspace cleanup/keychain secret handling.
- [ ] Secrets không xuất hiện trong environment dumps, cache archives hoặc build logs.
- [ ] Release runner chỉ restore trusted cache scopes.
- [ ] Có approval/protected environment cho signing/publishing.
- [ ] Build artifacts được lưu/transfer theo immutable ID và SHA-256.
- [ ] Artifact được promote là artifact đã test/phê duyệt, không rebuild không kiểm.
- [ ] Signing/cert/profile/entitlement khác nhau được ghi, không đòi signed bytes identical mù quáng.
- [ ] Audit trail lưu lock digest, build env, tests, symbols và release artifact hash.
- [ ] Cache-poisoning, checksum mismatch, credential exposure đều block release.
- [ ] Những cases NOT_RUN/INFRA_FAILURE không bị tính là PASS.

**Vận hành, upgrade và phục hồi**

- [ ] Nâng dependencies và runner image có PR/owner/phạm vi riêng.
- [ ] Dependency vulnerability/security advisories được rà định kỳ, không pin vô thời hạn.
- [ ] Canary runner/image được dùng trước khi thay toàn bộ CI.
- [ ] Có đối chứng một biến để tách toolchain drift khỏi dependency update.
- [ ] Có rollback image/version/lock PR khi migration fail.
- [ ] Có test mất remote repository, credential expired, disk full và cache miss.
- [ ] Có health/metrics báo durations, hit rate, cache size, top flake/infra causes.
- [ ] Không công bố performance gain dựa trên 1 run không cùng inputs.
- [ ] Các incident được phân loại LOCK_DRIFT, VERIFY_FAIL, TOOLCHAIN, CACHE, INFRA, APP đúng.
- [ ] Sau fix, chạy clean + warm + runtime tests và lưu chứng cứ.
- [ ] Không kết luận STEP 6 QA hay production release đã pass chỉ vì bài học đã viết.

## 41. Runbook thực tế theo triệu chứng CI

### 41.1. Android build đỏ vì dependency graph không còn khớp

1. Ghi source SHA, Gradle Wrapper/JDK/AGP/Kotlin versions, variant và configuration fail.
2. Kiểm dependency declarations, `gradle.lockfile`, buildscript/plugins, included builds và repository priority.
3. Đối chiếu resolved dependency graph với lock; phân biệt một version drift với mirror artifact unavailability.
4. **Không** chạy `--write-locks` tự động trong CI PR hoặc xóa lock.
5. Nếu nâng version là có chủ đích, làm PR riêng, ghi lock/verification deltas và security review.
6. Chạy build/test từ cold trusted environment trước và sau cập nhật.
7. Với checksum mismatch, giữ expected/actual hashes và kiểm nguồn/signer trước khi thay.
8. Khóa kết quả vào artifact provenance và regressions.

### 41.2. Android build pass cold nhưng fail warm

1. Xác định task đầu tiên có output sai/`FROM-CACHE`.
2. So cold/warm same source, variant, Java/AGP/SDK, environment inputs.
3. Kiểm custom tasks có tham chiếu Git SHA, feature flag, locale, generated code, credentials nhưng thiếu `@Input` không.
4. Tắt scoped build/configuration cache để cô lập, không xóa toàn bộ dependency cache ngay.
5. Nếu remote cache entry bị taint, chặn trusted reuse và rotate namespace/cache ACL theo policy.
6. Sửa task modeling, output directories, cacheability và unsafe build scripts.
7. Test opposite flavors/branches và hai runner classes.
8. Mở lại cache sau khi output correctness đã chứng minh.

### 41.3. iOS thất bại sau hosted runner update

1. Từ job logs tìm runner image revision/Included Software, `xcodebuild -version` và Swift/iOS SDK.
2. So với last good run, giữ `Package.resolved`/`Podfile.lock`/`Gemfile.lock` constant.
3. Test candidate Xcode với exact source/lock on isolated macOS.
4. Kiểm compiler/module cache differences; nếu phù hợp, invalidate scoped DerivedData.
5. Kiểm Simulator runtime availability/deployment target, signing/entitlements separately.
6. Nếu package cần update để hợp Xcode mới, làm PR có lock/security review, không auto resolve trong release CI.
7. Pin Xcode version/canary image theo policy; giữ rollback path khi được phép.
8. Ghi toolchain root cause và regression tests trước khi đóng.

### 41.4. Phát hiện private package trong fork-readable cache

1. Ngừng chia sẻ cache scope, kiểm ACL/branch/fork restore policies.
2. Không dán private repo contents, token hoặc full cache archive vào issue công khai.
3. Đánh giá phạm vi có thể bị đọc; theo incident process, rotate/revoke credentials khi cần.
4. Di chuyển cache sensitive/private packages sang scope trusted-only hoặc tắt caching của chúng.
5. Cô lập signing jobs, trusted runners và protected environments khỏi PR code.
6. Dùng synthetic canary để xác minh fork PR không còn đọc được nội dung nhạy cảm.
7. Review cache keys/restore prefixes và action pinning/CI permissions.
8. Lưu bài học vào policy, không coi `cache-read-only` là đủ.

### 41.5. Build nhanh nhưng release artifact không đúng bản đã test

1. Ghi exact source SHA, lock digest, runner/toolchain manifest của build/test/release.
2. So artifact digest theo từng job; nếu release rebuild, giải thích khác biệt compiler/signing/inputs.
3. Xác nhận checksum artifacts, symbols, signing identity và expected upload package.
4. Không promote artifact có SHA không trùng expected hoặc thiếu provenance.
5. Chuyển sang pipeline tạo một immutable release artifact, test và promote cùng identity khi phù hợp.
6. Khi cần resign/repackage do store/backend, ghi chain-of-custody/identity tương ứng.
7. Rerun smoke/physical tests đúng binary sau thay đổi packaging lớn.
8. Báo release result PASS/FAIL/INCONCLUSIVE theo chứng cứ, không theo màu job xanh.

## 42. Tổng kết

- **Khóa phiên bản là quyết định build có review:** Gradle locking giữ resolved versions theo configuration; `Package.resolved` và `Podfile.lock` giữ exact packages. Version catalogs, `Package.swift` ranges và `Podfile` chỉ là declarations.
- **Khóa bytes là việc riêng:** Gradle verification metadata, Wrapper checksum, vetted SwiftPM/CocoaPods sources và artifact signatures/hashes giúp phát hiện bytes khác mong đợi. Tự generate expected hash từ nguồn chưa kiểm không đủ.
- **Runner là đầu vào:** JDK, Gradle, AGP, Kotlin, Android SDK/NDK, Xcode/Swift/iOS SDK, OS image, architecture, locale, signing và flags có thể đổi kết quả dù source SHA/lock không đổi.
- **Pin label chưa đủ:** hosted images được cập nhật; ghi actual version/build, image revision và tool compatibility. Dùng canary + rollback khi nâng runner.
- **Cache tăng tốc chứ không cấp quyền tin:** dependency cache, Gradle build/configuration cache, CI workflow cache, SwiftPM checkouts và Xcode DerivedData có scope/keys/validity khác nhau.
- **Cache hit không thay correctness:** custom tasks cần khai báo inputs/outputs; kiểm cold/warm cùng inputs, phân biệt `UP-TO-DATE` và `FROM-CACHE`.
- **PR code là untrusted:** read-only cache vẫn có thể bị đọc; không chứa private packages/credentials trong fork-readable cache, không cho untrusted scripts chạy với signing privileges.
- **Android và iOS có locks riêng:** CocoaPods/Bundler có thể cùng tồn tại với SwiftPM; Flutter/KMP/React Native thêm các locks/SDK cần pin.
- **Phân loại lỗi theo lớp:** lock drift, checksum mismatch, cache corruption, toolchain drift, runner state, signing, test flake và app regression cần chiến lược khác nhau.
- **Đo performance đúng nghĩa:** với fixture `18 phút cold → 7 phút warm`, giảm `11 phút`, tương ứng `61,11%` thời gian và speedup `2,57×`; số này không tự chứng minh cache hit rate hay hiệu quả production.
- **Artifact có identity riêng:** lưu hash/metadata của file thật, symbols, provenance và test results; promote artifact đã test theo digest thay vì âm thầm rebuild.
- **Reproducibility không phải freeze vĩnh viễn:** dependencies/runner vẫn phải nâng vá security, nhưng theo PR, version review, controlled tests, canary và rollback.
- **Safety là hard gate:** checksum mismatch, cache poisoning, signing secret exposure, output sai môi trường hoặc thiếu verification không thể bù bởi tỉ lệ PASS cao.
- **Dữ kiện bài học là mô phỏng:** sample hashes, commit, FieldNotes durations và CI YAML không phải output build thực.

Một quy trình CI tốt giúp hai người ở hai runner khác nhau trả lời được: **“Tôi build source nào, với exact dependency bytes nào, công cụ nào, cache được phép restore từ đâu, test nào chứng minh output đúng và artifact phát hành có phải artifact đã kiểm không?”** Khi trả lời bằng evidence có provenance, CI có thể nhanh hơn mà không đánh đổi tính tái lập và an toàn.

## Tài liệu tham khảo chính thức

- Gradle — [Locking Versions (Dependency Locking)](https://docs.gradle.org/current/userguide/dependency_locking.html).
- Gradle — [Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html).
- Gradle — [Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html).
- Gradle — [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).
- Gradle — [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html).
- Gradle — [Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html).
- Gradle — [Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).
- Gradle — [Build Cache](https://docs.gradle.org/current/userguide/build_cache.html).
- Gradle — [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html).
- Gradle — [Adopting the Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_adoption.html).
- Gradle — [Enabling and Configuring Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_enabling.html).
- Gradle — [Gradle on GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html).
- Gradle — [Improving Gradle Build Performance](https://docs.gradle.org/current/userguide/performance.html).
- Gradle — [Build Environment Configuration](https://docs.gradle.org/current/userguide/project_properties.html).
- Gradle — [Gradle Command Line](https://docs.gradle.org/current/userguide/command_line_interface.html).
- Gradle — [Build Cache Best Practices](https://docs.gradle.org/current/userguide/best_practices_performance.html).
- Gradle — [Release Checksums](https://gradle.org/release-checksums/).
- Android Developers — [Android Gradle Plugin Release Notes and Compatibility](https://developer.android.com/build/releases/gradle-plugin).
- Android Developers — [Java Versions in Android Builds](https://developer.android.com/build/jdks).
- Android Developers — [Configure Your Build](https://developer.android.com/build).
- Android Developers — [Manage Build Variants](https://developer.android.com/build/build-variants).
- Android Developers — [Command-line Tools and SDK Manager](https://developer.android.com/tools/sdkmanager).
- Android Developers — [Testing Android Applications](https://developer.android.com/training/testing/fundamentals).
- Android Developers — [App Bundle](https://developer.android.com/guide/app-bundle).
- Android Developers — [Android Security Best Practices](https://developer.android.com/privacy-and-security).
- Android Developers — [Support 16 KB Page Sizes](https://developer.android.com/guide/practices/page-sizes).
- Apple Developer — [Building Swift Packages or Apps in CI](https://developer.apple.com/documentation/xcode/building-swift-packages-or-apps-that-use-them-in-continuous-integration-workflows).
- Apple Developer — [Adding Package Dependencies to Your App](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app).
- Apple Developer — [Making Dependencies Available to Xcode Cloud](https://developer.apple.com/documentation/xcode/making-dependencies-available-to-xcode-cloud).
- Apple Developer — [Resolving Common Configuration and Build Issues](https://developer.apple.com/documentation/xcode/resolving-common-configuration-and-build-issues).
- Apple Developer — [Xcode Cloud](https://developer.apple.com/xcode-cloud/).
- Apple Developer — [Code Signing](https://developer.apple.com/documentation/xcode/code-signing).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Swift Packages](https://developer.apple.com/documentation/packagedescription).
- Swift — [Swift Package Manager](https://www.swift.org/documentation/package-manager/).
- CocoaPods — [pod install vs pod update](https://guides.cocoapods.org/using/pod-install-vs-update.html).
- CocoaPods — [Using CocoaPods](https://guides.cocoapods.org/using/using-cocoapods.html).
- Bundler — [bundle install Manual](https://bundler.io/man/bundle-install.1.html).
- Bundler — [Bundler Documentation](https://bundler.io/docs.html).
- GitHub Docs — [Dependency Caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching).
- GitHub Docs — [GitHub-hosted Runners](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners).
- GitHub Docs — [Secure Use Reference](https://docs.github.com/en/actions/reference/security/secure-use).
- GitHub Docs — [Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).
- GitHub — [Runner Images and Included Software](https://github.com/actions/runner-images).
- Gradle Actions — [Setup Gradle Cache Guide](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md).
- Gradle Actions — [Setup Gradle Action Definition](https://github.com/gradle/actions/blob/main/setup-gradle/action.yml).
- GitHub Docs — [Store and Share Workflow Artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
- SPDX — [Software Package Data Exchange Specification](https://spdx.dev/specifications/).
- OpenSSF — [Scorecard](https://scorecard.dev/).
