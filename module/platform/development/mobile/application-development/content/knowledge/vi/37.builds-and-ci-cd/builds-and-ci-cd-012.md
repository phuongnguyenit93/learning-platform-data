# Chẩn đoán khác biệt giữa build cục bộ với build trên CI

> **Chương:** Build và CI/CD  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.  
> **Trọng tâm:** Có thể tái hiện, khoanh vùng và sửa **khác biệt giữa máy phát triển và runner CI** mà không che lỗi bằng cách xóa cache hàng loạt, bỏ test, làm lộ khóa ký hoặc nới quy tắc bảo mật. Các giá trị số và tên dự án trong bài tập là **fixture giả định**, không phải log/build thật đã chạy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nêu ý nghĩa **cùng source commit** nhưng **khác đầu vào build**, và phân biệt build success, test success, artifact equivalence, byte-for-byte reproducibility.
2. Nhận diện những đầu vào không nằm trực tiếp trong Git: JDK, Xcode, SDK, PATH, environment variables, chứng chỉ ký, cache, dependency registry, runner image và thời gian.
3. Chẩn đoán sự cố theo **giai đoạn đầu tiên thất bại**: checkout, dependency, configure, compile, test, archive/sign, upload/publish.
4. Thu thập dấu vết có thể chia sẻ mà không tiết lộ secrets, tokens, private URLs hoặc dữ liệu người dùng.
5. Tạo **environment fingerprint** có build/run ID, commit SHA, toolchain versions, OS/architecture, SDK, selected scheme/flavor, cache key và dependency lock state.
6. Dùng **Gradle Wrapper**, Android Gradle Plugin, Gradle JDK, SDK, Kotlin/Java toolchains và `compileSdk` một cách nhất quán.
7. Phân biệt **dependency cache, build cache, configuration cache và remote CI cache**; biết khi nào thử clean/cache-disabled mà không xóa chứng cứ gốc.
8. Hiểu Gradle **dependency locking**, verification metadata, dynamic/changing versions và tình huống “máy tôi vẫn build do cache cũ”.
9. Dùng đúng đường build Android `assembleDebug`, `test...UnitTest`, `assembleRelease`, `bundleRelease`, signing và R8 minification.
10. Xác định Xcode đang được chọn bằng `xcode-select`, SDK/Swift compiler, workspace/scheme/configuration/destination của `xcodebuild`.
11. Hiểu sự khác nhau giữa **iOS simulator build/test** và **archive/export/signing cho thiết bị hoặc App Store**.
12. Phân biệt `Package.resolved`, SwiftPM resolution, CocoaPods lock state, private dependencies và quyền truy cập CI.
13. Xác định trường hợp CI thiếu certificate/private key/provisioning profile/entitlements mà máy phát triển có sẵn trong Keychain.
14. Phân biệt lỗi cấu hình thật với **chính sách bảo mật cố ý không cấp secrets cho fork pull request**.
15. Kiểm tra chênh lệch do OS/case-sensitive path, line endings, timezone, locale, native architecture và thiếu tài nguyên.
16. Phát hiện flaky tests/timeout/race từ concurrency và hạ tầng thay vì thay đổi code tùy tiện.
17. Lập **ma trận thí nghiệm một biến mỗi lần**, giữ nguyên SHA, task, runner image và đầu vào khác; đọc log đầu tiên hữu ích.
18. Thiết kế CI có quyền tối thiểu, artifact provenance, khóa dependency và đường quay lại khi runner image/toolchain cập nhật.
19. Phân tích tình huống điều tra có **hai nền tảng, nhiều lần build**, tính số lỗi, thời gian và kết luận RCA theo bằng chứng.
20. Viết checklist/tài liệu sự cố và xác định `FIXED`, `BLOCKED`, `EXPECTED_SKIP`, `INSUFFICIENT_EVIDENCE` mà không tuyên bản phát hành thành công khi chỉ mới compile.

## 1. Tình huống mở đầu: “máy em build được” chưa đủ

Ứng dụng giả định **Phiếu hiện trường** cần phát hành Android `.aab` và iOS `.xcarchive`/`.ipa`. Một thay đổi UI tưởng đơn giản được merge vào commit `c6a8e2f`. Trên máy cá nhân:

- Android Studio báo **BUILD SUCCESSFUL**.
- Xcode chạy được trên simulator.
- Không thấy lỗi khi dùng dependency đã tải trước và certificate có sẵn trong Keychain.

Trong CI:
- Android dừng **trước compile** vì JDK runner khác phiên bản.
- Khi sửa JDK, job tiến đến compile rồi fail do dependency có phiên bản khác local.
- Một nhánh build release không thấy signing secret, mặc dù debug build chạy.
- iOS runner chọn Xcode cũ, thiếu một symbol của SDK target.
- Sau khi chọn Xcode phù hợp, fetch một private Swift package báo lỗi xác thực.
- Simulator job xanh nhưng archive trên runner không có provisioning profile/certificate hợp lệ.

Các lỗi này **không phải một lỗi duy nhất**, cũng không giải quyết bằng “tắt CI” hoặc xóa cache vô hạn. Mỗi lỗi nằm tại **một giai đoạn**, cần bằng chứng tương ứng.

## 2. Định nghĩa bốn khái niệm dễ bị trộn

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Build parity** | Với cùng đầu vào và mục tiêu build, local/CI có cùng trạng thái/behavior không? | Cùng release variant compile thành công |
| **Test parity** | Cùng tập test và môi trường tương đương có cùng verdict không? | Unit + instrumented tests, simulator tests |
| **Artifact provenance** | Có chứng minh artifact được tạo từ commit, runner, toolchain, dependency và signing nào? | Build ID, SHA, checksum, metadata |
| **Bit-for-bit reproducibility** | Cùng đầu vào có tạo **byte giống hệt** không? | Hash `.jar`/binary giống nhau khi pipeline deterministic |

**Build thành công** không đồng nghĩa **test đã chạy**, **archive đã ký** hay **app có thể phát hành**. Hai `.apk` chạy giống nhau chưa chắc có SHA-256 giống nhau nếu signing, timestamps, archive entry order, metadata khác nhau.

## 3. Khái niệm “cùng source” cần được kiểm

`git rev-parse HEAD` cho cùng commit chỉ là điều kiện cần. Khác biệt vẫn có thể đến từ:

- Local có file **untracked/modified** không được Git commit; CI checkout sạch.
- Git submodules checkout ở revision khác hoặc chưa fetch.
- Git LFS pointer chưa được materialize nên CI compile tài nguyên giả.
- Generated files đã tạo từ lần build trước chỉ có trên local.
- Bản copy `local.properties`, `.env`, `.xcconfig`, `google-services.json`, plist được inject bằng cơ chế khác.
- Build uses `VERSION_NAME`, timestamp, Git describe/tag, branch name, PR number khác.
- Một script tải dữ liệu từ URL không pinned theo checksum.
- Android Studio dùng Gradle JDK trong IDE, terminal dùng `JAVA_HOME` khác.
- Xcode GUI chọn toolchain khác `xcodebuild` của runner.

Để so sánh đúng, phải so **source tree + declared inputs + execution context + task/target**, không chỉ so `git status clean`.

## 4. Chuỗi build và vị trí lỗi đầu tiên

~~~mermaid
flowchart TD
    A["Trigger/checkout đúng SHA"] --> B["Bootstrap runner/toolchain"]
    B --> C["Dependency resolution"]
    C --> D["Configure build graph"]
    D --> E["Compile/merge resources"]
    E --> F["Unit/UI tests"]
    F --> G["Package/archive"]
    G --> H["Code signing/export"]
    H --> I["Artifact upload/verification"]
    I --> J["Phát hành theo approval"]
    A -.-> X["Evidence: SHA/submodules/LFS"]
    B -.-> Y["Evidence: OS/JDK/Xcode/SDK"]
    C -.-> Z["Evidence: lockfile/repository/cache"]
    E -.-> W["Evidence: first compiler error"]
    H -.-> V["Evidence: signing identity/profile/entitlements"]
~~~

**Tại thời điểm đang lỗi ở B, không được kết luận G/H đã được kiểm tra.** Cần sửa từng chướng ngại và tiếp tục đến stage sau, ghi rõ thứ tự fail và các stage chưa chạy.

## 5. Triệu chứng → giả thuyết đầu tiên → kiểm chứng

| Triệu chứng | Giả thuyết ưu tiên | Evidence trước khi sửa |
|---|---|---|
| Fail trước Gradle tasks | JDK/AGP/Gradle/plugin incompatibility | `./gradlew --version`, first exception |
| `Could not resolve` | Repository, DNS, credentials, lock/metadata | HTTP status redacted, lock state |
| Compile only CI | SDK/compiler/dependency/source/generated files | Actual compiler, SDK and package versions |
| Test only CI | Order, timezone, locale, concurrency, emulator | Repro seed, test report, OS |
| R8 release only fail | Minification/keep rules/resource shrinking | Exact release variant stack trace/mapping |
| iOS `SDK not found` | `DEVELOPER_DIR`/Xcode selection | `xcode-select -p`, `xcodebuild -version` |
| iOS package auth failure | Private repo read permission | Identity scope, `Package.resolved`, status |
| `No signing certificate` | Keychain private key import/access | `CODE_SIGN_*` settings and protected CI context |
| `Provisioning profile doesn't match` | Bundle ID/team/entitlements/profile mismatch | Redacted signed entitlements/profile metadata |
| Local quick, CI timeout | CPU/RAM/IO throttling, test concurrency | Runner size, test count/durations |
| Same source hash, artifact hash differs | Signing/timestamps/non-deterministic inputs | Compare unsigned intermediate and metadata |
| Fork PR release job skipped | Security policy intentional | Event type/trust level/secret eligibility |

Đừng đoán “cache bị lỗi” chỉ vì câu báo thất bại xuất hiện ở CI. Hãy lấy **first actionable error**, không đọc chỉ hàng cuối `"BUILD FAILED"`.

## 6. Thông tin tối thiểu của một build run

Mỗi lần báo cáo nên có các trường:

~~~yaml
run_id: "ci-android-014"
commit: "c6a8e2f"
source_dirty: false
platform: "android"
runner_os: "ubuntu"
runner_arch: "x86_64"
runner_image_id: "image-2026-12-sample"
task: ":app:assembleRelease"
build_type: "release"
toolchain:
  gradle_wrapper: "8.7"
  gradle_jdk: "17.0.12"
  android_gradle_plugin: "8.6.1"
  compile_sdk: 35
dependencies:
  lock_state: "reviewed"
  verification_state: "enabled"
cache:
  mode: "warm"
  key_id: "redacted-nonsecret-key-label"
result:
  first_failed_stage: "signing"
  error_class: "missing_signing_material"
  status: "FAIL"
~~~

**Đây là một record minh họa**, không phải YAML phải tạo thành file trong workspace. Không lưu raw environment dump hay signing private keys/tokens. `cache.key_id` chỉ là nhãn, không chứa secret. `source_dirty=false` phải được đo từ trạng thái nguồn có kiểm soát, không tự khai.

## 7. Environment fingerprint: thứ cần so giữa hai nơi

| Nhóm | Android | iOS | Lưu ý |
|---|---|---|---|
| Source | SHA, clean status, submodules, LFS | Tương tự | Untracked files có thể ảnh hưởng |
| OS/CPU | Linux/macOS/Windows, x64/arm64 | macOS/arm64 hoặc x64 | Native libs and tools |
| Build engine | Gradle Wrapper, AGP, Kotlin plugin | Xcode/xcodebuild, Swift compiler, package tools | Versions phải có thực |
| Toolchain | Gradle daemon JDK, Java/Kotlin target | Xcode-select, SDK, Swift mode | Không trộn runtime và target |
| SDK | Android Platform/Build Tools/NDK | iOS SDK/sim runtime/toolchain | Cùng source không kéo SDK giống nhau |
| Target | flavor, variant, `assemble` vs `bundle` | workspace, scheme, configuration, destination | Debug/simulator khác release/archive |
| Dependencies | Lock/verification, repo, Gradle cache | Package.resolved/Podfile.lock, private repos | Cache có thể che drift |
| Environment | Vars, path, timezone, locale | `DEVELOPER_DIR`, PATH, keychain | Redact values |
| Signing | Keystore/alias/cert, secret eligibility | Identity/private key/profile/team/entitlements | Protected vs untrusted events |
| Resource | CPU/RAM/disk, simulator/emulator | RAM/disk, devices | Flaky/timeout |

**Dữ liệu có độ nhạy:** chỉ lưu tên biến có/không, fingerprint *không bí mật* hoặc ID tài nguyên đã giảm định danh; không in chứng chỉ P12, profile đầy đủ, API token, `gradle.properties` chứa passwords hay `security` dumps bừa bãi vào public logs.

## 8. So sánh phải có hợp đồng thí nghiệm

Mọi thí nghiệm local vs CI cần giữ:

1. **Cùng commit và submodule/LFS revisions.**
2. **Cùng target/variant/scheme/destination** hoặc ghi rõ vì sao không cùng.
3. **Cùng lock state và thứ tự repositories**.
4. **Cùng JDK/Xcode/SDK** trong giới hạn được support.
5. **Cùng logic injected config**, không yêu cầu secrets hiện nguyên.
6. **Cùng trạng thái cache** khi kiểm nguyên nhân caching; thử cold/warm riêng.
7. **Cùng test seed, locale/timezone** cho test nhạy thời gian, không ép timezone hệ thống nếu app xử lý timezone thực.
8. **Cùng nguồn artifact validation**, không coi local GUI screenshot là CI build log.

Nếu hai thứ thay đổi cùng lúc (ví dụ JDK và dependency), không thể kết luận riêng tác động của mỗi biến từ một lần chạy.

## 9. Nguyên tắc điều tra: fail-fast theo stage, thay một biến

~~~mermaid
flowchart TD
    A["Nhận run FAIL"] --> B["Xác nhận commit/target/trust event"]
    B --> C["Tìm first actionable error + stage"]
    C --> D["Thu fingerprint và redacted logs"]
    D --> E["So local vs CI"]
    E --> F{"Có một biến khác rõ ràng?"}
    F -->|"Có"| G["Chạy đối chứng chỉ thay biến đó"]
    F -->|"Không"| H["Instrument/test lại với scope hẹp"]
    G --> I{"Stage cũ PASS?"}
    I -->|"Không"| H
    I -->|"Có"| J["Ghi causal hypothesis + evidence"]
    J --> K["Tiếp tục stage kế, không tuyên full release PASS"]
    H --> D
~~~

**Một lần sửa xong compile không đảm bảo signing**: build pipeline có thể đang ẩn nhiều lỗi tuần tự. Giữ `run_id`, `firstFailedStage`, changed variable, metrics và trạng thái các stage chưa đến.

## 10. Xác lập local CLI baseline, không dùng IDE làm bằng chứng duy nhất

Android Studio/Xcode GUI hữu ích để phát triển nhưng không luôn dùng cùng environment với CI. Baseline nên là **lệnh CLI được ghi lại**.

Ví dụ Android shell POSIX:

~~~bash
git rev-parse HEAD
git status --short
./gradlew --version
java -version
./gradlew :app:assembleDebug --stacktrace
~~~

Ví dụ macOS khi có Xcode:

~~~bash
git rev-parse HEAD
git status --short
xcode-select -p
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version
xcodebuild -list -workspace FieldApp.xcworkspace
~~~

**Lệnh là ví dụ tham khảo, chưa chạy trên project được giao.** Thay tên app, scheme, workflow theo repository thực. Nếu shell và IDE dùng JDK khác, so `./gradlew --version`/Gradle daemon environment thay vì chỉ `java -version`.

## 11. Giới hạn của khái niệm “clean build”

`clean` xoá task outputs trong một build tree; nó không nhất thiết:
- Xóa Gradle user-home dependency cache.
- Xóa build cache của CI/cache action.
- Reset Xcode DerivedData **ở path khác**.
- Làm mới một Git submodule hoặc LFS object.
- Đổi phiên bản registry package đã resolve.
- Sửa JDK, Xcode, certificate hoặc license agreement.

**Không mở đầu điều tra bằng xóa tất cả `.gradle`, DerivedData, keychain hoặc workspace.** Làm vậy có thể phá nguồn chứng cứ và khiến một failure tạm thời không tái hiện. Thu fingerprint/log trước; sau đó mới chạy thí nghiệm clean/cold trong **workspace dùng cho thí nghiệm**, bảo vệ cache gốc.

## 12. Lập hồ sơ lỗi bằng chứng, không bằng suy đoán

Một incident report thực dụng nên phân biệt:

| Trường | Ví dụ |
|---|---|
| Symptom | `ci-a0` fail ở Gradle configure trước compilation |
| Expected | `:app:assembleRelease` thành công trên protected branch |
| Actual | AGP báo JDK thấp hơn minimum |
| First actionable log | Mã lỗi/class + stage và phiên bản không có secrets |
| Local/CI delta | Local Gradle JDK17, CI daemon JDK11 |
| Controlled experiment | Giữ SHA/deps/cache/task, chỉ đổi JDK CI sang 17 |
| Observation | Configure PASS, compile bắt đầu; dependency error xuất hiện |
| Inference | JDK là **một** blocker đã sửa, chưa thể kết luận full build PASS |
| Owner/next | Android build owner, chuyển sang dependency resolution triage |
| Gate | `IN_PROGRESS`, signing chưa được kiểm |

Đó là **tư duy RCA theo từng tầng**. “CI hỏng vì máy yếu” không là RCA khi first error đã nêu chính xác JDK incompatibility.

## 13. Android: Gradle Wrapper là điểm khởi đầu

Gradle Wrapper gồm script `gradlew`/`gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar` và file `gradle-wrapper.properties`. Wrapper gắn **phiên bản Gradle phân phối** cho dự án, thay vì dùng lệnh `gradle` ngẫu nhiên cài trên máy.

Ví dụ **không phải cấu hình của repository được giao**:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.7-bin.zip
# Điền SHA-256 chính thức của archive đúng phiên bản.
# distributionSha256Sum=<verified official 64-hex checksum>
~~~

Dòng checksum phải lấy từ nguồn tin cậy và được kiểm tra trước khi commit; **không tự bịa giá trị**. Kiểm cả tính toàn vẹn của `gradle-wrapper.jar` và thay đổi wrapper trong code review.

**Anti-pattern:** CI gọi Gradle cài hệ thống còn local gọi `./gradlew`. Dù cùng AGP, Gradle version khác có thể khiến configuration/plugin behavior khác.

## 14. Tương thích AGP, Gradle và JDK: bộ ba bắt buộc

Android Gradle Plugin (AGP) có **minimum Gradle version** và **minimum JDK chạy build**. Trong fixture bài tập về sau:

| Thành phần | Ví dụ được dùng | Ý nghĩa |
|---|---|---|
| AGP | `8.6.1` | Android plugin cho build |
| Gradle Wrapper | `8.7` | Phiên bản Gradle dự án gọi |
| JDK chạy Gradle | `17` | Java runtime của Gradle daemon/AGP |
| `compileSdk` | `35` | Android platform API để compile |
| Local Android | Wrapper8.7 / JDK17 | Hợp lệ theo bộ ví dụ |
| CI Android lỗi đầu | Wrapper8.7 / JDK11 | AGP8.6 yêu cầu JDK17 |

Theo tài liệu Android, **AGP 8.6 yêu cầu tối thiểu Gradle 8.7**, còn **AGP 8.x yêu cầu JDK17**. Đây là ví dụ **có phiên bản cố định**, không áp cứng cho mọi AGP mới hơn. [Android AGP compatibility](https://developer.android.com/build/releases/about-agp) và [Java versions in Android builds](https://developer.android.com/build/jdks).

**Không chọn “JDK mới nhất” theo cảm tính**: nó phải được AGP, Gradle/Kotlin plugin và CI runner hỗ trợ. Việc nâng AGP hoặc JDK cần PR riêng, compatibility matrix và test.

## 15. Android Studio JDK khác CLI JDK

Có ít nhất ba khái niệm:

1. **JDK khởi chạy Gradle**: Gradle daemon/AGP thực thi bằng Java runtime nào?
2. **Java/Kotlin toolchain dùng để compile**: compiler/target API/bytecode của source nào?
3. **JDK `java` trên shell PATH**: `java -version` đang trỏ tới binary nào?

Ba giá trị này **không tự động giống nhau**. Android Studio có Gradle JDK setting (có thể dùng JBR), trong khi terminal/CI chịu `JAVA_HOME`, `GRADLE_JAVA_HOME`/project Gradle config tùy toolchain. Android docs mô tả `GRADLE_LOCAL_JAVA_HOME` và compatibility. Vì vậy phải kiểm **Gradle thực sự dùng JDK nào**, không chỉ chụp ảnh Android Studio.

### Lệnh điều tra an toàn

~~~bash
echo "JAVA_HOME is configured: ${JAVA_HOME:+yes}"
java -version
./gradlew --version
./gradlew :app:help --stacktrace
~~~

Tránh in nguyên `JAVA_HOME` nếu đường dẫn chứa username hoặc thông tin máy mà log công khai không cần. `./gradlew --version` cho thông tin JVM của tiến trình Gradle được gọi; nếu daemon/toolchain hoạt động khác trong build, kiểm build logs/toolchain metadata và Gradle daemon settings có kiểm soát.

## 16. `compileSdk`, `minSdk`, `targetSdk`, Build Tools và NDK

Các trường có ý nghĩa khác nhau:

| Trường | Vai trò | Sai lầm khi so local/CI |
|---|---|---|
| `compileSdk` | SDK platform dùng compiler/resource processor | Local có Platform35, CI chỉ 34 |
| `minSdk` | API tối thiểu app hỗ trợ | Không phải SDK phiên bản đang compile |
| `targetSdk` | Hành vi/compatibility platform app hướng đến | Không tự cài SDK cho runner |
| Build Tools | Công cụ đóng gói/aapt/d8... theo AGP | Runner có version khác/không được chọn đúng |
| NDK/CMake | Native C/C++ toolchain | Build ABI fail do thiếu exact NDK |
| Emulator/system image | Chạy instrumented/UI tests | Compile PASS không đảm bảo test có thiết bị |

Ví dụ Gradle Kotlin DSL:

~~~kotlin
android {
    namespace = "com.example.field"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.field"
        minSdk = 26
        targetSdk = 35
    }
}
~~~

Đây là **đoạn cấu hình minh họa**, thiếu plugin/build files cụ thể. Không suy dự án thật có package hoặc target như vậy. Với AGP hiện đại, Build Tools default có thể được AGP chọn phù hợp; chỉ pin `buildToolsVersion` khi có nhu cầu đã được tài liệu hóa.

## 17. Dependencies: vì sao cùng SHA vẫn resolve mã khác?

Gradle có thể thấy:

~~~kotlin
dependencies {
    // PHẢN VÍ DỤ trong release reproducibility:
    implementation("com.example:photo-core:1.+")

    // Để tái lập, dùng exact validated version:
    // implementation("com.example:photo-core:1.8.4")
}
~~~

Trong fixture, **thư viện `photo-core` là giả định**: local cache giữ `1.8.4`, còn CI resolve `1.9.0`, phiên bản mới không có hàm cũ `resizeLegacy()`. Build local pass nhưng CI compile fail; không phải JDK gây lỗi compile này sau khi JDK đã sửa.

Các nguồn drift khác:
- `latest.release`, version ranges, BOM/platform không pin.
- `-SNAPSHOT`/changing modules nội dung thay dưới cùng coordinate.
- Repository order, repo proxy/mirror, artifact rewrite.
- Dependency substitution/composite builds khác nhau.
- SwiftPM hoặc CocoaPods lockfile chưa commit/được ignore.
- Gradle plugin version khai ở `settings.gradle.kts`, version catalog, buildSrc khác hiệu lực local.

**Pin trực tiếp không đủ nếu transitive dependencies vẫn trôi**. Cần lock/constraints phù hợp và review cập nhật, đồng thời verification metadata để phát hiện artifact bytes khác kỳ vọng.

## 18. Gradle dependency locking

Gradle hỗ trợ dependency locking để ghi **resolved versions** trong các configuration và kiểm lần sau. Ví dụ build Gradle Kotlin DSL:

~~~kotlin
// Trong build configuration phù hợp project:
dependencyLocking {
    lockAllConfigurations()
}
~~~

Tạo/review lock state trong quy trình kiểm soát:

~~~bash
# Chạy các tasks/configurations thực sự cần resolve;
# lệnh dưới đây chỉ là ví dụ, không tự tạo hết mọi lock entry.
./gradlew :app:dependencies --write-locks
~~~

**Phải commit lockfiles sau code review**; khi nâng thư viện, cập nhật lock theo quy trình explicit. Dependency locking giúp giữ **module versions**, nhưng **không thay dependency verification**. Với changing/SNAPSHOT artifacts có nội dung biến động ở cùng coordinate, lock versions không đủ để chống drift; nên tránh chúng trong release-critical dependencies.

Xem [Gradle Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 19. Gradle dependency verification: “đúng version” chưa bảo đảm đúng bytes

Hai repository/mirror có thể cung cấp **khác artifact** dưới cùng tọa độ. Dependency verification dùng checksums/signatures metadata được xét duyệt.

Một quy trình phù hợp:
1. Bật verification theo Gradle hiện hành.
2. Sinh **candidate metadata** trong môi trường có nguồn tin cậy.
3. Review/chấp thuận provenance và checksums, không tự chấp nhận mọi artifact CI tải được.
4. Commit verification metadata cùng lockfiles.
5. Thực hiện build lại với cùng repositories và kiểm mismatch.

**Không nhầm checksum file tải từ nguồn không tin cậy với “đã xác minh supply chain”.** Nếu attacker kiểm cả artifact và checksum, kiểm đúng hai thứ vẫn không làm nguồn đáng tin.

Xem [Gradle Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html). Hệ thống thật còn cần kiểm Gradle plugin artifacts, signing keys, runner/actions provenance và kho chứa nội bộ.

## 20. Bốn loại cache gây nhầm lẫn

| Cache | Chứa | Cách ảnh hưởng chẩn đoán |
|---|---|---|
| **Dependency cache** | Artifact modules/metadata đã resolve | Local có module cũ mà CI mới tải |
| **Task output build cache** | Outputs tái sử dụng theo task input hashes | Có thể reuse kết quả khi inputs không khai đủ |
| **Configuration cache** | Gradle configuration state | Script/plugin không tương thích hoặc đọc env không khai đúng |
| **CI runner/action cache** | File/folder cache giữa runs | Cache key/restore keys sai scope hoặc stale |

**Xcode cũng có caches riêng:** DerivedData, module caches, SwiftPM checkouts/artifacts, toolchain caches. CocoaPods có pod cache; CI runner image có preinstalled SDK/tools. Chúng không là “Gradle cache”.

Phân biệt “dependency cache warm” và “task output cache hit”: một cái giữ dependencies, một cái giữ compile outputs. **Xóa `build/` không làm dependencies được resolve lại từ đầu nếu user-home vẫn warm.**

## 21. Thử nghiệm cache phải có kiểm soát

Khi nghi cache:

~~~bash
# A: baseline giữ cache hiện có, lưu log.
./gradlew :app:assembleDebug --info

# B: một run riêng, ngăn reuse task output cache.
./gradlew :app:assembleDebug --no-build-cache --info

# C: run kiểm cập nhật remote dependency metadata.
# Chỉ dùng khi cần, có network access và preserve logs.
./gradlew :app:dependencies --refresh-dependencies
~~~

`--no-build-cache` **không** xóa dependency cache; `--refresh-dependencies` có thể khiến dependency resolution chọn/đọc lại metadata, nên **không dùng để che vấn đề pin versions**. Thử trên checkout/sandbox khác nếu cần giữ đối chứng.

Khi nghi configuration cache, chọn `--no-configuration-cache` nếu Gradle phiên bản dùng có tùy chọn; ghi rõ cờ khác nhau trong run metadata. Không xóa cả user home và kết luận nguyên nhân bằng một biến chưa kiểm.

Xem [Gradle build cache debugging](https://docs.gradle.org/current/userguide/build_cache_debugging.html).

## 22. R8, resources và biến thể build: local debug không so trực tiếp CI release

Android `debug` thường khác `release` về:
- `isDebuggable`, minify/shrink/resource optimization.
- `BuildConfig` fields, app ID suffix, manifest placeholders.
- Flavor-specific API endpoints, Firebase config, file resources.
- Signing config và certificate.
- Code generation, protobuf/Room schema tasks, native ABIs.
- Instrumentation and build optimization flags.

Ví dụ minh họa:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }
    }
}
~~~

**Nếu local `assembleDebug` PASS còn CI `bundleRelease` FAIL, chưa có build parity.** Trước khi điều tra root cause, chạy cùng target CLI trên local (khi secrets hợp lệ) hoặc dựng protected CI comparison job. Nếu compile release-only fail, ưu tiên kiểm R8/consumer rules/variant source sets.

## 23. Android signing: secret availability khác lỗi compiler

Để ký artifact release, pipeline có thể cần Android keystore, alias, store/key passwords và đúng signing config. Các giá trị này là **secrets được bảo vệ**:

- Không commit `.jks`/`.keystore`, private signing keys, passwords, base64 keystore vào Git.
- Không in biến môi trường, base64, `cat` keyfile hoặc artifact private ra CI logs.
- Dùng protected environment/job, least privilege, short-lived credentials khi có hỗ trợ.
- Với untrusted PR từ fork, **không cấp signing secrets** chỉ để build không fail; tách nhiệm vụ unsigned/debug/test khỏi protected release signing.
- Android App Bundle/AAB upload certificate/Play App Signing có model riêng; cần hiểu upload key khác app-signing key khi dùng dịch vụ Play.
- Keystore tạo tạm trên runner phải được quản lý quyền file và cleanup phù hợp; không để trong cache/artifact.

### Triệu chứng điển hình

| Error | Kiểm trước |
|---|---|
| `Keystore file not found` | Path mapping, env scope, protected job |
| `Cannot recover key` | Alias, key password/store password mismatch |
| `No signing config` | Variant/build config, intentional unsigned? |
| `certificate expired` | Credential lifecycle/renewal |
| Signed `.apk` nhưng `.aab` upload fail | App signing/upload key/Play config |
| PR job không thấy secret | Có thể là chính sách **đúng**, không lỗi infra |

**Không sửa signing bằng cách in passwords ra log để debug**. Log chỉ tên biến có tồn tại hay không và lỗi đã được redact, dùng secret manager audit để xác minh quyền.

## 24. Android command map: task đúng mục tiêu

~~~bash
# Đối chiếu Gradle/daemon/JDK:
./gradlew --version

# Kiểm configure:
./gradlew :app:help --stacktrace

# Compile/package debug (không thay release):
./gradlew :app:assembleDebug --stacktrace

# Local JVM tests nếu module/variant hỗ trợ:
./gradlew :app:testDebugUnitTest --stacktrace

# Release APK / Android App Bundle, cần signing
# khi project signingConfig yêu cầu:
./gradlew :app:assembleRelease --stacktrace
./gradlew :app:bundleRelease --stacktrace
~~~

Tên task thay theo **flavor, module và plugin thực tế**; ví dụ `testDemoDebugUnitTest`, `assembleProdRelease`. Không chạy lệnh giả định trực tiếp trong tài liệu này. Instrumented tests cần emulator/device; compile tasks không chứng minh app chạy trên Android 14/15, permission flow hoặc WorkManager đúng.

## 25. Đừng quên generated inputs, native ABI và resource case

Một case build chỉ fail CI Linux có thể là:

~~~text
Local Windows/macOS case-insensitive:
src/main/assets/Icons/Pin.png
code refers to "icons/pin.png"
=> tình cờ chạy được trong môi trường khác

CI Linux case-sensitive:
"icons/pin.png" != "Icons/Pin.png"
=> resource/file not found
~~~

Còn có:
- CRLF vs LF ảnh hưởng shell scripts, generated code hoặc hash inputs.
- Git executable bit của `gradlew` trên POSIX CI.
- `node_modules`, CocoaPods, Ruby/Python scripts hoặc frontend bundle generated từ tool version khác.
- C/C++ NDK version/ABI (`x86_64`, `arm64-v8a`) và native linker.
- Paths có khoảng trắng/dấu tiếng Việt, working directory khác.
- Path length trên Windows, symlinks/permissions trên Linux/macOS.
- App package metadata/manifest merge khác theo flavor.
- Environment-only code generation lấy timestamp/randomness.

**Không đổi toàn bộ file thành lowercase hoặc sửa path trước khi có reproducer.** Ghi đúng file name, filesystem semantics, Git index và compiler/resource error trước rồi mới chuẩn hóa case theo contract.

## 26. iOS: chọn Xcode phải là bước có thể kiểm chứng

Trên macOS cài nhiều Xcode, runner có thể chọn Xcode cũ hoặc chỉ Command Line Tools. Xác định **active developer directory** thay vì đọc tên file Xcode.app trong Finder.

~~~bash
xcode-select -p
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version
xcrun --find swift
swift --version
~~~

`DEVELOPER_DIR` **có thể ghi đè** Xcode được chọn cho session/job mà không đổi default toàn hệ thống; điều này thường an toàn hơn `sudo xcode-select --switch` trên runner dùng chung.

Ví dụ gắn môi trường cho **một lệnh**:

~~~bash
DEVELOPER_DIR="/Applications/Xcode_16.2.app/Contents/Developer" \
  xcodebuild -version
~~~

Đường dẫn chỉ là **ví dụ minh họa**; trên runner thật phải dùng path hiện có, pin runner image/version và kiểm version thực. Xcode Command Line Tools package **không chứa tất cả lệnh** như `xcodebuild`: cần full Xcode cho build iOS app. Xem [Apple — Configuring command-line tools settings](https://developer.apple.com/documentation/xcode/configuring-command-line-tools-settings).

## 27. Xcode project/workspace, scheme và configuration phải trùng

| Cấu hình | Local | CI | Cách kiểm |
|---|---|---|---|
| `.xcodeproj` vs `.xcworkspace` | Xcode GUI có thể mở workspace | CLI chỉ vào project khác | `xcodebuild -list` |
| Scheme | Scheme cá nhân/không shared | Runner không thấy | Commit `.xcscheme` shared |
| Configuration | Debug | Release | `-configuration Release` |
| Destination | iOS Simulator | Generic iOS Device | So SDK, architecture và signing |
| Build settings | User `.xcconfig` local | Env/CI injected config khác | `-showBuildSettings` (redact) |
| Build phase | GUI chạy script có PATH khác | CI script fail | Log script + shell version |
| Deployment target | Local SDK mới | Runner SDK cũ | Xcode/iOS SDK compatibility |

Lệnh liệt kê với tên giả định:

~~~bash
xcodebuild -list -workspace FieldApp.xcworkspace

# Dùng cho diagnostic, không đăng raw full build settings
# nếu chứa tokens/paths/private values.
xcodebuild -showBuildSettings \
  -workspace FieldApp.xcworkspace \
  -scheme FieldApp \
  -configuration Release
~~~

Scheme cần **shared** để CI nhìn thấy; scheme local chưa được commit có thể giải thích “works in Xcode GUI” nhưng runner báo `The workspace ... does not contain a scheme named ...`.

## 28. Swift Package Manager và `Package.resolved`

SwiftPM có manifest/version constraints, nhưng với app Xcode **`Package.resolved` giữ selected dependency revisions**. Apple khuyến nghị commit file đó và với `xcodebuild` CI có thể dùng `-disableAutomaticPackageResolution` để bảo đảm không tự update.

~~~bash
xcodebuild \
  -resolvePackageDependencies \
  -workspace FieldApp.xcworkspace \
  -scheme FieldApp \
  -disableAutomaticPackageResolution
~~~

**Lưu ý version/toolchain:** Xcode/iOS SDK phải có đủ khả năng hỗ trợ flags và package revisions đang dùng. Đường dẫn `Package.resolved` phụ thuộc project/workspace; kiểm file đã được Git track, không nằm trong `.gitignore`, không tự tạo file giả khi chỉ có local cache.

Các lỗi thường gặp:

| Error | Root hypothesis | Kiểm |
|---|---|---|
| SPM resolve version khác | `Package.resolved` không commit/đổi | Commit hash/selected revision |
| Private package auth fail | CI thiếu read permission | SSH/Git provider credentials |
| Binary target checksum mismatch | Artifact bị đổi hoặc tải không đúng | Lock/checksum/provenance |
| Package requires newer Swift | Compiler version drift | Xcode/Swift toolchain |
| Resolve chỉ fail trên CI | Network/proxy/host verification | Redacted logs + repo ACL |
| Apple local package override | Local path có code chưa commit | Không để local override trên release |

Nguồn: [Apple — Building Swift packages or apps in CI](https://developer.apple.com/documentation/xcode/building-swift-packages-or-apps-that-use-them-in-continuous-integration-workflows).

## 29. Private Swift packages: phải phân biệt 401/403 với SDK error

Một CI runner thường **không có SSH key/cached login của developer**. Muốn fetch private package:

- Dùng **read-only deploy key** hoặc provider-scoped access token có hạn dùng phù hợp, quản lý bằng secret manager.
- Thiết lập SSH `known_hosts` từ host keys đáng tin được kiểm chứng; **không tắt host verification** để build xanh.
- Không in private key/token hay toàn bộ `~/.ssh/config` vào logs.
- Chỉ cấp credentials cho trusted jobs; fork PR có thể không được đọc private repo theo policy.
- Xcode có thể dùng Git tooling bundle hoặc Git hệ thống; tùy tình huống cân nhắc `-scmProvider system` theo docs.
- Nếu thư viện thật sự public mà bị 403, kiểm repo URL và organization policies trước khi đổi code.

**Một 401 khi tải package là authentication/authorization của dependency registry, không phải lỗi quyền người dùng trong ứng dụng.** Đừng “sửa” bằng loại authorization của backend mobile.

## 30. CocoaPods, Ruby, Bundler: đường phụ thuộc song song

Dự án iOS có thể dùng **SwiftPM**, **CocoaPods**, **Carthage** hoặc kết hợp. Tùy công cụ:

| Công cụ | Pin/repro evidence | Drift hay gặp |
|---|---|---|
| SwiftPM | `Package.resolved` đã commit | Selected revision khác |
| CocoaPods | `Podfile.lock`, `Podfile`, version CocoaPods/Ruby/Bundler | CI chạy `pod update` thay `pod install` |
| Bundler | `Gemfile.lock` và `bundle exec` | Global gem CLI khác |
| Carthage | Resolved file và artifact checksums/policy | Binary frameworks khác |
| Binary framework thủ công | Checksum/source + `XCFramework` architecture | Local có file không trong CI |

Ví dụ:

~~~bash
bundle exec pod --version
bundle exec pod install
~~~

Chỉ áp dụng nếu **project có Gemfile/Bundler**; không bịa `Gemfile` trong project khác. `pod install` thường tôn trọng `Podfile.lock` khi lock còn phù hợp; `pod update` chủ động cập nhật dependencies, không nên tự gọi như “sửa CI”. Tài liệu: [CocoaPods — Using CocoaPods](https://guides.cocoapods.org/using/using-cocoapods.html), [Bundler](https://bundler.io/).

## 31. Simulator build ≠ iOS archive/signing

Ba mục tiêu cần tách:

1. **Simulator build/test:** dùng `iphonesimulator` SDK và simulator architecture; thường không cần distribution signing để chạy unit/UI tests.
2. **Generic iOS device archive:** dùng `iphoneos` SDK, code signing/entitlements/profile theo target/cấu hình.
3. **Export/distribute:** có thể cần lựa chọn distribution method, profiles và quyền upload App Store Connect.

Do đó câu “Xcode chạy simulator trên máy tôi” **không** là phản chứng cho “CI không thể archive”.

Ví dụ archiving cho **trusted macOS job đã cấu hình signing**:

~~~bash
xcodebuild \
  -workspace FieldApp.xcworkspace \
  -scheme FieldApp \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "$PWD/artifacts/FieldApp.xcarchive" \
  -disableAutomaticPackageResolution \
  archive
~~~

Để export, quy trình dùng `xcodebuild -exportArchive` với `-exportOptionsPlist` phù hợp distribution policy. **Đừng copy một `ExportOptions.plist` của dự án khác hoặc ghi password/certificate vào file đó**.

## 32. iOS signing: certificate + private key + profile + entitlements

Một archive hợp lệ có thể cần:
- Signing certificate **cùng private key** được import vào Keychain runner và có quyền sử dụng.
- Provisioning profile đúng **App ID/bundle identifier/team** và capabilities/entitlements.
- `CODE_SIGN_STYLE` Automatic/Manual phù hợp CI, `DEVELOPMENT_TEAM`, selected identity.
- Entitlements cho push, app groups, associated domains, keychain groups v.v., đúng profile.
- Distribution method/publishing role, quyền truy cập portal/service phù hợp.
- Apple developer agreement/certificate/profile expiry đã được xử lý trước.

**Một chứng chỉ public không chứa private key**; CI nhìn thấy certificate name chưa đủ ký. `No signing certificate found` có thể do import keychain sai, certificate không có private key, keychain locked hoặc thiếu quyền noninteractive tool access.

### Diagnostic an toàn

~~~bash
# Chỉ trong trusted job/log có quyền.
# Thông tin identity hash/name là metadata nội bộ,
# có thể không phù hợp công bố ra public PR logs.
security find-identity -v -p codesigning
xcodebuild -version
~~~

Không gọi `security dump-keychain` vào public log, không xuất P12/private key, không thay `CODE_SIGNING_ALLOWED=NO` trên release archive rồi báo đã ký. Flag tắt signing có thể hữu ích **chỉ** ở một bước compile-only tách biệt, không thể chứng minh archive sẵn sàng phân phối.

## 33. Xcode SDK và Swift compiler khác nhau

`xcodebuild -version` nói Xcode được chọn; `xcrun --sdk iphoneos --show-sdk-version` nói iOS SDK; `swift --version` nói compiler được resolve. Đây là **ba lớp khác nhau**.

Trong bài thực hành, local Xcode16.2 chứa iOS18.2 SDK còn CI ban đầu Xcode16.0 có SDK cũ hơn. Một API **giả định** `FieldKit.PhotoPickerFeature18_2` được project fixture khai báo là cần iOS18.2 SDK; runner cũ không compile được symbol đó. Đây là **ký hiệu giả định, không phải API Apple thật**.

Với API thật, cần kiểm **SDK presence** và runtime availability; `@available`/`if #available` kiểm deployment/runtime nhưng **không tạo declaration vắng mặt trong SDK cũ**. Không “sửa” bằng cách hạ `IPHONEOS_DEPLOYMENT_TARGET` hoặc xoá availability guard bừa bãi.

### Simulator architecture

- Intel simulator và Apple Silicon arm64 simulator có native libraries/xcframework slices khác.
- Binary frameworks cũ có thể thiếu `arm64-simulator`.
- `EXCLUDED_ARCHS` workaround có thể giải một target nhưng phá CI/production khi đặt sai.
- Simulator test availability và OS runtime khác iOS device; mã chỉ chạy trên device có thể compile nhưng cần separate test.

Ghi `host arch`, `SDK`, `destination` và framework `XCFramework` supported slices trước khi chỉnh build settings.

## 34. Scripts/build phases: PATH, permissions, shell và thời gian

Build phases thường chạy:
- SwiftLint/formatter/generated code.
- `node`, Ruby, Python, Bash, `plutil`, `rsync`, codegen tools.
- Resource transforms, localization bundling, symbol upload.
- Tools tải qua Homebrew/Mise/asdf/nvm có version riêng.

Máy cá nhân có PATH từ shell profile; CI non-interactive không nhất thiết nạp `.zshrc`/`.bashrc`. Chẩn đoán:

~~~bash
# Không in toàn bộ PATH nếu chứa nội bộ nhạy cảm.
command -v ruby
ruby --version
command -v node
node --version
command -v swift
swift --version
~~~

**Script có side effects** không nên chạy ở phase `Run Script` mà không mô tả inputs/outputs và tránh đặt secrets vào environment accessible by untrusted scripts. Với PR từ forks, chú ý script của attacker có thể được checkout trong cùng workspace: **không chạy code của PR trong job chứa signing keys hoặc publishing tokens**.

## 35. GitHub Actions/Xcode Cloud/runner image không cố định vô hình

CI runners có OS images, preinstalled software, toolchains và policy cập nhật. `runs-on: macos-latest` hay `ubuntu-latest` là **nhãn di động**, không bảo đảm một Xcode/SDK/JDK mãi.

Ví dụ thời điểm gần đây, GitHub đã công bố runner image chuyên Xcode27 vào **15/10/2026** với nhãn `xcode-27` và Apple Silicon; đó là **ví dụ về sự thay đổi của nền tảng runner**, không phải yêu cầu dùng Xcode27 cho project cũ. Xem [GitHub — Xcode 27 runner image GA](https://github.blog/changelog/2026-10-15-xcode-27-runner-image-generally-available/).

Thiết kế build nên:
- Pin OS runner image/toolchain theo khả năng provider, kiểm version trong mỗi run.
- Log runner image release + `xcodebuild -version`/`./gradlew --version`, không chỉ job label.
- Có quy trình nâng toolchain có chủ đích + canary pipeline.
- Kiểm dependency caches theo OS/toolchain/lockfile hash, tránh restore cache không tương thích.
- Xcode Cloud/third-party CI có cơ chế cấp secrets/chứng chỉ khác; không giả mọi provider giống nhau.

## 36. CI events và mức tin cậy: fork PR khác protected release

| Event/nguồn | Thường nên cho | Không nên cho |
|---|---|---|
| PR nội bộ chưa review | Checkout, lint, compile/test với quyền tối thiểu | Publish/store signing secrets theo mặc định |
| Fork PR | Untrusted-code build/test nếu policy cho | Secrets repo/org hoặc privileged credential |
| Protected main/release branch | Build, tests, artifact signing theo approvals | Skip security/tests để tiết kiệm thời gian |
| Tag/release approval | Controlled artifact promotion/publish | Bất kỳ code có thể sửa workflow secrets trực tiếp |
| Scheduled dependency updates | Lockfile audit/verification | Auto-approve artifact chưa kiểm nguồn |

**Không cố ép signing job chạy cho fork**. Ở một số CI provider, secrets không được cung cấp cho fork PR là **chủ đích an toàn**. Một job có thể `SKIPPED_BY_POLICY`, trong khi job compile/test vẫn `PASS`. Dùng hai statuses đó, không ghi “release fail” nếu release **không được phép** tại event này.

Ngược lại, nếu *protected branch* đáng lẽ có quyền signing nhưng vẫn thiếu, đó là lỗi cần điều tra secret scope, environment approvals, certificate state và runner access.

## 37. Security/least privilege trong build pipeline

Các yêu cầu tối thiểu:
- Pin third-party CI actions/dependencies theo **immutable commit SHA** khi provider hỗ trợ, review updates.
- Không chạy untrusted checkout code trong privileged job có signing/publishing secrets.
- Ưu tiên OIDC/short-lived cloud credentials so với long-lived tokens nếu phù hợp.
- Chỉ cho signing identity access trong đúng job/stage đã approvals.
- Mask/redact logs, tránh `set -x`, debug env dumps hoặc upload secrets thành artifacts.
- Kiểm provenance/checksums trước artifact promotion.
- Lưu dependency verification state, app binary checksum và build metadata cho audit.
- Tách quyền đọc private dependency repo khỏi quyền publish artifacts.
- Hạn chế cache poisoning giữa protected và untrusted branches.

**Cache là dữ liệu không đáng tin nếu bị ghi bởi job không tin cậy.** Không restore arbitrary executable/toolchain outputs hoặc script cache từ untrusted PR sang release signing job mà không integrity verification.

## 38. Mạng, registry, proxy và rate limits

CI có thể chạy qua network khác local:
- DNS/proxy/CA cert trust khác.
- Maven Central/Google Maven/GitHub Packages/S3/private artifact registries chặn theo địa chỉ/role.
- Một package đã có trong cache local nhưng registry CI bị timeout.
- HTTP 429, 403, 404 có ý nghĩa khác: 404 có thể sai coordinate, 403 quyền, 429 quota.
- Maven repository thứ tự khác có thể dẫn tới artifact bytes khác.
- TLS certificate lỗi có thể do proxy cài CA khác; không tắt TLS verification để “fix”.
- SPM Git SSH host verification có thể fail nếu `known_hosts` chưa cấu hình hợp lệ.

**Ghi error class/status đã redact + endpoint category**, không in credentials/URLs có token. Retry có backoff/bounded nếu là lỗi transient; một dependency bị xóa hay quyền 403 không chữa bằng retry vô hạn.

## 39. Flaky tests: build pass ≠ test pass

Các nguyên nhân riêng:
- Parallel tests chạy đụng shared temp file/SQLite port/simulator.
- Tests phụ thuộc `Locale.current`, `TimeZone.current`, ngày của hệ thống.
- Race do coroutine/Swift concurrency và scheduler timing.
- Android emulator chưa boot/unlocked hoặc thiếu Play services.
- iOS simulator runtime không cài, device pool bận, test process crash.
- CPU/RAM thấp, network jitter, dependency rate limits.
- Test order khác nhau, singleton/global state không được reset.
- CI artifacts/DB fixtures dùng chung giữa jobs.

**Không “fix” bằng tăng timeout mọi nơi hoặc retry tới khi pass.** Giữ initial failure evidence, seed, logs, reproduction attempt, count failure rate theo OS/build. Thí nghiệm disable parallelism có mục đích để xác định race, sau đó sửa test/system đúng.

## 40. Artifact diff và RCA: nhìn rộng hơn SHA-256

So `sha256sum` của `.apk`/`.aab`/`.ipa` là hữu ích nhưng cần hiểu:
- Signing certificates/timestamps/zip ordering có thể khiến bytes khác dù behavior tương đương.
- Byte-identical artifact có ý nghĩa mạnh nếu mọi input deterministic, nhưng không tự chứng minh tests/security.
- Khi khác hash, so manifest, dependency graph, class/resource contents, build IDs, signing metadata và embedded config **trên bản sao an toàn**.
- iOS `.xcarchive` có dSYM, provisioning/signing data, built products; simulator `.app` không tương đương export `.ipa`.
- Android AAB không giống APK; app split delivery có cơ chế riêng.
- Không upload unsigned/private artifacts ra public diff service hoặc log secrets trong `Info.plist`/resource configs.
- Mỗi build có provenance: commit, toolchain, lockfile hash, input digest, task, runner, signer, artifact digest và approvals.

**RCA tốt dùng counterfactual:** giữ mọi biến tương đương, đổi **một biến nghi ngờ**, quan sát stage cũ chuyển PASS. Nếu nhiều blockers xuất hiện tuần tự, lưu cả chuỗi, không gộp thành “vấn đề CI”.

### Thứ tự sửa tối thiểu

~~~text
1. Pin/so source + target.
2. Xác định first failure stage.
3. Thu fingerprint, logs redacted và provenance.
4. Xác nhận một delta (toolchain/deps/secrets/OS).
5. Chạy một thử nghiệm có đối chứng.
6. Nếu stage cũ PASS, đi tiếp sang stage sau.
7. Lặp lại tới đúng artifact mục tiêu + tests/sign.
8. Đóng RCA, bổ sung regression gate và runbook.
~~~

## 41. Ma trận 80 ca kiểm thử khác biệt local ↔ CI

**CI-01 đến CI-80** là **kế hoạch kiểm chứng**, **chưa được chạy** trong workspace. Mặc định mỗi ca là `NOT RUN`. Để chuyển sang `PASS`, cần `runId`, commit SHA, target/task, OS/runner image, evidence, expected/actual, reviewer và trạng thái các bước chưa chạy. Không lấy kết quả giả lập của mục 42–45 làm CI evidence thật.

| ID | Tình huống kiểm thử | Oracle/hành động |
|---|---|---|
| CI-01 | Local và CI checkout khác SHA | INVALID COMPARISON, pin SHA |
| CI-02 | Local có dirty/untracked generated source | Clean checkout reproducer |
| CI-03 | Submodule revision không đồng nhất | Pin/review submodule SHA |
| CI-04 | LFS pointer chưa materialize trên CI | Kiểm fetch/scope, không dùng pointer thay ảnh |
| CI-05 | Git tags/version script khác | Log version inputs, pin release |
| CI-06 | Local chạy debug, CI release | Không gọi cùng target |
| CI-07 | CI project root/workdir sai | Resolve root và task |
| CI-08 | Bash executable bit/CRLF của `gradlew` sai | Checkout metadata/line endings |
| CI-09 | Path filename sai chữ hoa/thường | Repro case-sensitive filesystem |
| CI-10 | Branch/env flag khác SHA | Log inputs và event type |
| CI-11 | Gradle wrapper version lệch | Dùng wrapper committed |
| CI-12 | Wrapper distribution checksum thiếu/sai | Verify trusted checksum |
| CI-13 | Wrapper JAR bị thay không duyệt | Supply-chain BLOCK |
| CI-14 | AGP8.6 chạy Gradle quá cũ | Version matrix BLOCK |
| CI-15 | AGP8.x chạy JDK11 | Configure FAIL, chọn JDK17+ phù hợp |
| CI-16 | Android Studio Gradle JDK khác CLI | So daemon JVM |
| CI-17 | `JAVA_HOME` nói17 nhưng daemon dùng11 | Probe actual Gradle JVM |
| CI-18 | Java/Kotlin target khác Gradle runtime | Phân biệt hai toolchains |
| CI-19 | CI thiếu Android Platform compileSdk35 | Bootstrap SDK/validate license |
| CI-20 | Build Tools/NDK/CMake không hợp | Pin native tool versions |
| CI-21 | ABI x86_64/arm64 khác | Compile supported ABI matrix |
| CI-22 | Gradle native linker chỉ fail Linux | Log compiler arch/linker |
| CI-23 | Dynamic dependency `1.+` | Pin/lock, kiểm resolved version |
| CI-24 | Local dependency warm 1.8.4, CI 1.9.0 | Controlled resolve comparison |
| CI-25 | Locked state không được commit | Lockfile review + commit |
| CI-26 | Dependency verification checksum mismatch | BLOCK, investigate provenance |
| CI-27 | SNAPSHOT republished same version | Do not trust version pin alone |
| CI-28 | Repository order/mirror khác | Compare metadata/artifact hash |
| CI-29 | 403 private Maven artifact | Correct credential scope, no logging |
| CI-30 | 429 registry rate limit | Bounded retry/backoff |
| CI-31 | TLS CA/proxy mismatch | Fix trust chain, no insecure bypass |
| CI-32 | Gradle task cache hit che missing input | Reproduce without task cache |
| CI-33 | Dependency cache warm vs cold | Distinguish cache layer |
| CI-34 | Configuration cache incompatibility | Isolated no-config-cache comparison |
| CI-35 | `--refresh-dependencies` đổi resolved version | Preserve logs, pin resolution |
| CI-36 | Cache restore từ untrusted PR sang release | Security BLOCK/segregate |
| CI-37 | Android `assembleDebug` pass, `bundleRelease` fail | Variant-specific triage |
| CI-38 | R8-only release crash | Keep rules/mapping/test release |
| CI-39 | Flavor manifest placeholder sai | Compare variant and source sets |
| CI-40 | Room/KSP/generated source local-only | Declare codegen inputs |
| CI-41 | Resource case mismatch on Linux | Fix source casing contract |
| CI-42 | Native library missing release ABI | Check packaged libraries |
| CI-43 | CI keystore path không có | Protected job secret availability |
| CI-44 | Keystore alias/key password mismatch | Secure check without print |
| CI-45 | Android signing cert hết hạn | Rotate with release process |
| CI-46 | Android AAB upload key sai | Correct app signing/upload policy |
| CI-47 | Signing secret không vào fork PR | `EXPECTED_SKIP`, not security bypass |
| CI-48 | Protected job không được cấp secret | Investigate environment permissions |
| CI-49 | `xcode-select -p` chỉ tới CLT, không full Xcode | Select proper app/toolchain |
| CI-50 | Xcode local16.2 vs CI16.0 | SDK/compiler fingerprint mismatch |
| CI-51 | CI iOS SDK thấp hơn yêu cầu | Stop in preflight |
| CI-52 | `DEVELOPER_DIR` ghi đè default | Check active path |
| CI-53 | Scheme chưa marked shared | Commit shared scheme |
| CI-54 | Local workspace, CI `.xcodeproj` | Compare `-workspace` target |
| CI-55 | Debug simulator vs Release archive | Not equivalent build targets |
| CI-56 | SwiftPM `Package.resolved` missing | Pin/commit resolved revisions |
| CI-57 | SwiftPM auto resolution đổi package | `-disableAutomaticPackageResolution` per docs |
| CI-58 | Private Swift package auth 403 | Read-only repo credentials/host verification |
| CI-59 | SPM binary checksum mismatch | Verify artifact source |
| CI-60 | CocoaPods `Podfile.lock` ignored | Commit/review lock |
| CI-61 | CI gọi `pod update` vs local install | Stop uncontrolled upgrades |
| CI-62 | Ruby/Bundler versions khác | Pin `Gemfile.lock`/toolchain |
| CI-63 | Xcode CLI build phase PATH thiếu Node | Tool version/command -v |
| CI-64 | iOS Swift version/compiler mode mismatch | Compare Xcode/Swift settings |
| CI-65 | Apple Silicon simulator thiếu XCFramework slice | Check arm64-simulator support |
| CI-66 | Xcode simulator test pass, archive fail | Signing/profile/entitlement stage |
| CI-67 | Keychain có certificate nhưng thiếu private key | Proper secure import |
| CI-68 | Provisioning profile bundle/team không khớp | Match app ID/entitlements |
| CI-69 | Push/App Groups entitlement sai profile | Signing BLOCK |
| CI-70 | CI import P12 vào public PR job | Security BLOCK |
| CI-71 | Auto-signing yêu cầu portal permission | Protected account/approval |
| CI-72 | Archive success nhưng export IPA fail | Inspect export options/method |
| CI-73 | Xcode runner image cập nhật không báo | Pin/log/review toolchain update |
| CI-74 | macOS simulator runtime không được cài | Device availability gate |
| CI-75 | Android emulator chưa boot/test flaky | Read boot state, bounded retry |
| CI-76 | Test fail theo timezone/locale | Repro seed/clock/timezone |
| CI-77 | CI RAM/disk/CPU thấp làm timeout | Measure resource pressure, no blind timeout |
| CI-78 | CI artifact SHA khác local | Compare signing/metadata/inputs |
| CI-79 | `BUILD SUCCESSFUL` nhưng tests/sign chưa chạy | Honest stage status |
| CI-80 | Không có run ID/evidence, chỉ screenshot | `INSUFFICIENT_EVIDENCE` |

### Chọn ca có tính ưu tiên

- **Input và toolchain:** CI-01–22, CI-49–55, CI-63–65.
- **Dependency/caches:** CI-23–36, CI-56–62.
- **Variant/signing/security:** CI-37–48, CI-66–72.
- **Runtime/release evidence:** CI-73–80.
- Một `NOT APPLICABLE` cần nêu lý do (ví dụ iOS-only signing không áp Android job), không tính như PASS.
- Không gọi 80 cases là “đã có coverage” nếu không có test report: **đây là danh mục điều cần kiểm**.

## 42. Fixture: hai nhánh Android/iOS điều tra một đợt RC-07

### 42.1. Mục tiêu và phạm vi số liệu

Đây là **tình huống liên tục giả định**, ngày **15/12/2026, múi giờ UTC+7**, không phải log thực tế. Ứng dụng **Phiếu hiện trường** chuẩn bị phát hành `7.0.0-rc07`. CI chạy GitHub-hosted runner mô phỏng; không có công việc thực thi ngoài các dữ kiện trong bảng.

**Android:** `AGP 8.6.1`, Gradle Wrapper `8.7`, `compileSdk 35`, `:app:testReleaseUnitTest` 48 cases, `:app:bundleRelease` có signing config cho protected branch. Local đã có JDK17 và keystore hợp lệ.

**iOS:** local Xcode `16.2`, iOS SDK `18.2`, workspace `FieldApp.xcworkspace`, shared scheme `FieldApp`, `Package.resolved` khóa private `FieldUICore` tại revision/tag giả định `1.4.2`, simulator tests 36 cases, protected Release archive/export. CI ban đầu chọn Xcode16.0, iOS SDK18.0, trong khi preflight của dự án yêu cầu iOS SDK≥18.2. Đây là **yêu cầu fixture**, không phải quy định mặc định của Apple.

**Hai trạng thái source Git khác nhau, không được trộn:**

| Source ID | Commit SHA (rút gọn, giả định) | Ý nghĩa |
|---|---|---|
| **S0** | `c6a8e2f` | Bản đầu: Android dependency `com.example:photo-core:1.+`; iOS dependency đã có `Package.resolved` |
| **S1** | `d8b42a9` | Một PR review chuyển Android `photo-core` sang `1.8.4` + resolved lock/verification metadata; **không đổi source code nghiệp vụ iOS/Android khác** |

Các dòng A0/A1 so ở S0; A2/A3 so ở S1. Mọi I0–I3 và iOS local baseline chạy S1. **Không gọi khác SHA là “cùng code”**; để chứng minh nguyên nhân, fixture cho biết diff S0→S1 chỉ chứa phần dependency/reproducibility đã review.

### 42.2. Điểm dừng pipeline

Mỗi protected CI platform có bốn cổng chính:

| Gate | Android | iOS | Điều kiện |
|---|---|---|---|
| `ENV` | JDK/Gradle/AGP/SDK preflight | Xcode/iOS SDK preflight | Supported versions |
| `DEPS` | Resolve pinned modules + verification | Resolve exact `Package.resolved` | Trusted source/auth |
| `COMPILE_TEST` | `:app:testReleaseUnitTest` **48/48** và release compilation | Simulator tests **36/36** + compilation | No compile/test regression |
| `SIGN_EXPORT` | Signed `.aab` created/verified | Distribution `.xcarchive` + exported `.ipa` verified | Protected job only |

**Quan trọng:** `testReleaseUnitTest` và `bundleRelease` là **hai lệnh/stages riêng theo thứ tự** trong fixture; `bundleRelease` không tự chứng minh unit tests đã chạy. iOS simulator tests cũng tách khỏi archive/export. Một gate không đến được phải ghi `NOT_REACHED`, không PASS.

### 42.3. Lịch sử Android runs

| Run | Source | Thời lượng job | Toolchain/cache/deps | Điểm dừng và bằng chứng | Test | Artifact |
|---|---|---:|---|---|---|---|
| **A-L** local | S0 | 6m20s | Gradle8.7, AGP8.6.1, JDK17, warm `photo-core 1.8.4` | Tất cả stages local PASS | **48/48 PASS** | Signed `.aab` local, chưa publish |
| **A0** CI protected | S0 | 1m05s | Wrapper8.7, AGP8.6.1, **JDK11** | `ENV/Gradle configure FAIL`: AGP requires JDK17; **chưa resolve deps** | NOT_REACHED | None |
| **A1** CI protected | S0 | 2m40s | JDK17 corrected, fresh repo resolve **photo-core 1.9.0** do `1.+` | `ENV PASS`, `DEPS resolve`, **COMPILE FAIL**: removed `resizeLegacy()` API | NOT_REACHED | None |
| **A2** CI protected | S1 | 5m10s | JDK17, locked/verified **1.8.4** | ENV/DEPS/COMPILE_TEST PASS; `SIGN_EXPORT FAIL`: protected keystore secret **not provisioned** | **48/48 PASS** | No signed AAB |
| **A3** CI protected | S1 | 5m55s | Same as A2; approved environment admin supplies protected keystore | **ENV/DEPS/COMPILE_TEST/SIGN_EXPORT PASS** | **48/48 PASS** | Signed `.aab` + digest recorded |
| **F0** untrusted fork PR | S1 | 4m10s | JDK17 + pinned deps, **no signing secrets by design** | Debug/unit test job PASS; release signing job **SKIPPED_BY_POLICY** | **48/48 PASS (debug variant)** | Debug artifact only, **no signed release AAB** |

**Giới hạn thử nghiệm:** Local A-L là `S0` warm cache. Nó chỉ chứng minh local S0 đã sử dụng resolved `1.8.4`, **không** chứng minh S0 có reproducible dependency graph. A1 mới cho thấy drift sang 1.9.0. A2 S1 chuyển sang exact version/lock; vì diff chỉ có dependency-related changes, failure biến mất ở compile là bằng chứng phù hợp với root cause. A3 **không phải** một mã nguồn khác A2: việc thêm protected secret là thay đổi cấu hình môi trường bên ngoài Git, cần audit.

### 42.4. Lịch sử iOS runs

| Run | Source | Thời lượng job | Xcode/SPM/signing | Điểm dừng và bằng chứng | Tests | Artifact |
|---|---|---:|---|---|---|---|
| **I-L** local | S1 | 8m05s | Xcode16.2/iOS SDK18.2, SPM private 1.4.2 cached, Keychain/profile local | Local simulator test + archive/export PASS | **36/36 PASS** | Local signed archive+IPA, chưa publish |
| **I0** CI protected | S1 | 0m45s | **Xcode16.0/iOS SDK18.0** selected | `ENV FAIL`: project preflight SDK≥18.2; **chưa gọi SwiftPM** | NOT_REACHED | None |
| **I1** CI protected | S1 | 1m50s | Xcode16.2 selected, clean SPM fetch, private repo **403** | `ENV PASS`, `DEPS FAIL` | NOT_REACHED | None |
| **I2** CI protected | S1 | 6m25s | Xcode16.2, approved **read-only deploy key**, package 1.4.2 | ENV/DEPS/COMPILE_TEST PASS; `SIGN_EXPORT FAIL`: provisioning profile không có trong CI | **36/36 PASS** | No distribution IPA |
| **I3** CI protected | S1 | 8m20s | Same as I2; approved profile/certificate/private key securely installed | **ENV/DEPS/COMPILE_TEST/SIGN_EXPORT PASS** | **36/36 PASS** | Signed `.xcarchive` + exported `.ipa` digest |

`FieldUICore` và mọi URL/tên SDK symbol trong fixture là **giả định**. `I0` là **SDK preflight failure**, không được mô tả thành một lỗi compiler đã chứng minh. `I1` 403 là **private package access failure**, không phải lỗi Apple signing hoặc app login. `I2` compile/test PASS nhưng **chưa thể phân phối** vì thiếu profile. `I3` mới tạo artifact export hợp lệ theo fixture.

### 42.5. Quyền secrets theo sự kiện

| Event | Nguồn tin cậy | Android keystore | iOS distribution profile/private key | Hành động |
|---|---|---|---|---|
| A0–A3, I0–I3 | Protected main CI (với approvals) | A0–A2 chưa provisioned, A3 có | I0–I2 chưa đủ, I3 có | Cho signing chỉ khi có phê duyệt |
| F0 | Fork PR untrusted | **Không cấp** | **Không cấp** | Chạy compile/test scope an toàn; **skip release signing** |
| A-L/I-L | Developer local | Local keychain/keystore | Local keychain/profile | Không dùng làm chứng cứ CI secret scope |

**Không giải pháp nào yêu cầu đưa keystore/P12 vào PR hoặc ghi base64 ra log.** F0 là chính sách bảo vệ thành công, không phải lỗi cần “sửa”.

### 42.6. Các phép tính trong fixture

Đổi tất cả thời lượng sang **giây** để tính; **tổng runtimes không đồng nghĩa elapsed incident time**, vì khoảng điều tra, phê duyệt và các job có thể chạy khác thời điểm.

- Android protected A0–A3: `65 + 160 + 310 + 355 = 890s = 14m50s`.
- iOS protected I0–I3: `45 + 110 + 385 + 500 = 1.040s = 17m20s`.
- Cộng runtime của **8 protected CI runs** hai nền tảng: `1.930s = 32m10s`.
- F0 fork PR `250s = 4m10s`, **không thuộc 8 protected runs**; nếu cộng cả F0 thì `2.180s = 36m20s`.
- A3 so A-L: `355s` so `380s`, nhanh hơn `25s` hoặc `25/380 ≈ 6,58%`; **không khẳng định tối ưu tốc độ causal**, vì khác SHA, runner/cache/signing path.
- I3 so I-L: `500s` so `485s`, chậm hơn `15s` hoặc `15/485 ≈ 3,09%`; **không suy Xcode CI chậm vì môi trường** nếu không chuẩn hóa workload/cache.
- Tỷ lệ protected CI **full pipeline PASS**: A3 và I3 = `2/8 = 25%` số *runs* được liệt kê. Đây không phải reliability production vì các runs là **các vòng điều tra có chủ đích**.
- **Unit test assertions completed trên protected CI runs:** Android A2/A3 mỗi run 48 PASS = 96 reported cases, iOS I2/I3 mỗi run 36 PASS = 72 reported cases; tổng **168 test executions** trên bốn run đủ tới test. **Không phải 168 test cases độc lập**.
- A0/A1/I0/I1: tests `NOT_REACHED`, không được đếm là “0/48 FAILED” hay “0/36 FAILED”.
- F0 fork có 48/48 debug tests PASS nhưng **không góp vào release-signed artifact count**.
- Có **2 signed release artifact sets từ CI**: A3 `.aab`, I3 `.xcarchive`+`.ipa`; **không có store upload** trong fixture.

### 42.7. Phân tách kết luận

| Kết luận có thể đưa ra từ dữ kiện | Kết luận **không** được đưa ra |
|---|---|
| S0 CI JDK11 gây configure failure | “AGP hỏng trên Linux” |
| Dynamic dependency S0 làm local/CI resolve khác | “Chỉ cần xóa cache là được” |
| S1 fixed dependency+lock cho Android compile parity | “Tất cả artifacts byte-identical” |
| A2/I2 tests pass nhưng signing fail | “Bản release đã ký và xuất bản” |
| A3/I3 có signed artifacts trong fixture | “Đã publish lên store / user đã nhận update” |
| Fork F0 thiếu signing secret có chủ đích | “Phải cho fork xem keystore để CI xanh” |

**Kết luận RC-07 fixture:** protected Android/iOS pipelines đạt các stages cần cho **signed artifact ready for release review**, chưa có bằng chứng một bản Google Play/App Store Connect thực sự được upload, thông qua store review hay phát hành cho người dùng.

## 43. Timeline T0–T23: diễn tiến điều tra từ local đến protected CI

Mọi mốc là **checkpoint giả định trong ngày 15/12/2026, UTC+7**; thời lượng jobs ở mục 42.3–42.4 là các số tổng hợp, **không cộng từ khoảng cách giữa các checkpoint**, vì mỗi mốc còn có review, sửa môi trường và thời gian chuyển bước.

| Mốc | Giờ | Dữ kiện, hành động, kết quả |
|---|---|---|
| T0 | 08:00 | Nhóm báo “Android/iOS local build được, CI không”, mở incident `MOB-CI-071`, chưa biết một root cause duy nhất. |
| T1 | 08:05 | Freeze source `S0=c6a8e2f`, ghi build targets, Android Gradle8.7/AGP8.6.1/compileSdk35 và chính sách protected release signing. |
| T2 | 08:15 | Android local `A-L` trên S0: JDK17, cached photo-core 1.8.4, 48/48 tests, signed AAB; không dùng kết quả này làm bằng chứng S0 pinned dependencies. |
| T3 | 08:25 | Android CI `A0` trên S0 fail sau **65s** ở `ENV`: JDK11 không thỏa AGP8.6, test/packaging NOT_REACHED. |
| T4 | 08:30 | Chỉ sửa JDK runner thành 17 (không đổi S0/target), thu `./gradlew --version` và rerun. |
| T5 | 08:40 | Android CI `A1` trên S0 vượt `ENV`, resolve photo-core **1.9.0** và compile fail vì API `resizeLegacy` bị xóa; JDK là một blocker đã qua, **không phải** nguyên nhân compile drift. |
| T6 | 08:50 | So resolved graph: A-L warm **1.8.4**, A1 fresh **1.9.0**, nguồn là `1.+`; nhóm chấp thuận bỏ dynamic version để tái lập. |
| T7 | 09:00 | Review/commit source **S1=d8b42a9** chỉ đổi Android dependency pin1.8.4/lock/verification metadata; iOS code không đổi. |
| T8 | 09:15 | Android CI `A2` trên S1 JDK17: ENV/DEPS/COMPILE_TEST PASS, **48/48 tests**, nhưng signing fail vì protected keystore chưa provision. |
| T9 | 09:25 | Admin kiểm đúng protected environment scope, import/provision keystore qua secret manager; không in key/base64 vào log. |
| T10 | 09:40 | Android CI `A3` **cùng S1**: 48/48 tests, signed `.aab` và digest, 355s. Không đổi code sau A2. |
| T11 | 09:50 | Fork PR job `F0` cùng S1: debug/unit tests **48/48 PASS**, release signing **SKIPPED_BY_POLICY** (không cấp secrets cho untrusted code). |
| T12 | 10:00 | iOS local `I-L` trên S1: Xcode16.2/SDK18.2, SwiftPM 1.4.2, 36/36 simulator tests và signed archive/IPA local. |
| T13 | 10:15 | iOS CI `I0` cùng S1: Xcode16.0/SDK18.0 bị **SDK preflight** chặn; chưa thực hiện fetch SwiftPM, tests hoặc archive. |
| T14 | 10:25 | Runner cập nhật `DEVELOPER_DIR` tới Xcode16.2, kiểm `xcodebuild -version` và iOS SDK18.2; giữ source/lock S1. |
| T15 | 10:40 | iOS CI `I1`: ENV PASS, private SwiftPM package fetch **403**; lỗi authorization repo, **không** là compiler/signing failure. |
| T16 | 10:50 | Chủ private repo cấp **read-only deploy key** đúng protected job, verify SSH host; không chia sẻ key với fork PR. |
| T17 | 11:10 | iOS CI `I2`: fetch SPM 1.4.2, compile và **36/36 simulator tests PASS**, archive/export fail vì CI thiếu **distribution provisioning profile**. |
| T18 | 11:20 | Signing owner xác minh certificate+private key, bundle/team/entitlements và profile, provision qua protected secret tooling; không tắt code signing. |
| T19 | 11:45 | iOS CI `I3` trên S1: ENV/DEPS/COMPILE_TEST/SIGN_EXPORT PASS, signed `.xcarchive` và `.ipa` digests recorded, 500s. |
| T20 | 12:00 | QA kiểm job statuses: protected full PASS chỉ A3/I3 = **2/8 runs**; các stage chưa tới ở A0/A1/I0/I1 vẫn `NOT_REACHED`. |
| T21 | 12:10 | Audit time: 4 protected Android runs **890s**, 4 protected iOS runs **1.040s**, tổng **1.930s**. F0 250s không thuộc tổng đó. |
| T22 | 12:20 | Incident RCA tách 5 blockers: Android JDK, dynamic dep, Android signing secret; iOS SDK, private package auth, iOS profile (**6 nguyên nhân/giai đoạn**, không phải một lỗi). |
| T23 | 12:30 | S1 signed AAB/IPA sẵn sàng **release review** theo fixture. Chưa có upload Play/App Store Connect, store approval hay production rollout. |

### Điều chỉnh phép đếm RCA

T22 liệt kê **sáu** vấn đề nguyên nhân theo 2 platform: **ba Android** (JDK11, dynamic dependency, keystore chưa provision) và **ba iOS** (Xcode/SDK, private repo credential, provisioning profile). Không gộp “private package auth” vào iOS signing. `A0` và `I0` đều là environment blockers nhưng **khác công cụ và nguyên nhân**.

### Sự thật theo stage và sự thật theo sự kiện

- `A2` và `I2` là **compile/test PASS, release signing FAIL**.
- `A3` và `I3` là **protected signed artifact PASS**, chưa phải store published.
- `F0` là **compile/test PASS, signing deliberately not attempted**; không cho signing secrets tới untrusted PR để “làm đẹp dashboard”.
- `A0/A1/I0/I1` **tests NOT_REACHED**, không phải test assertions failed.
- S1 là source revision khác S0; không dùng A-L/S0 làm exact-source performance baseline cho A3/S1.

## 44. Bài thực hành 40 câu: chẩn đoán theo chứng cứ

**Chỉ sử dụng fixture mục 42 và timeline mục 43** cho các phép tính và kết luận về RC-07. Không tự thêm run, giả định CI store publish hoặc invent protected secrets. Các câu yêu cầu kiến thức có thể sử dụng mục 1–40, nhưng không được bịa dữ kiện fixture.

### A. Cơ sở chẩn đoán (câu 1–10)

1. Phân biệt *build parity*, *test parity*, *artifact provenance* và *bit-for-bit reproducibility*.
2. Vì sao cùng `git rev-parse HEAD` chưa đủ đảm bảo input build giống nhau? Nêu ít nhất năm nguồn drift.
3. Tại sao nên điều tra **first actionable error** thay vì dòng cuối `BUILD FAILED`?
4. Gradle Wrapper giải quyết gì và không giải quyết gì về JDK, SDK, dependency?
5. AGP8.6.1/Gradle8.7 chạy JDK11 là lỗi loại nào? Vì sao đổi `targetSdk` không sửa được?
6. `java -version` khác `./gradlew --version` ở điểm nào? Vì sao IDE có thể khác terminal?
7. Phân biệt dependency cache, task output build cache, configuration cache và CI cache action.
8. Khi `--no-build-cache` làm một lỗi vẫn tồn tại, có thể kết luận dependency cache đã được reset không?
9. `Package.resolved` trên iOS tương tự và khác gì Gradle dependency locking/verifying?
10. Vì sao một simulator build PASS không chứng minh distribution archive/signing PASS?

### B. Dựa vào từng run và gate

11. A-L và A0 có cùng S0, nhưng khác những đầu vào đã biết nào, dẫn tới first failure ở đâu?
12. Trong A0, `ENV/DEPS/COMPILE_TEST/SIGN_EXPORT` lần lượt có trạng thái gì?
13. A1 sửa được chướng ngại nào của A0? Chướng ngại mới xuất hiện là gì?
14. Vì sao A-L dùng 1.8.4 còn A1 dùng 1.9.0 dù cùng S0? Có thể chỉ xóa cache để giải quyết lâu dài không?
15. S0→S1 thay đổi gì? Vì sao không được gọi A1 vs A2 là cùng commit?
16. A2 đã có bao nhiêu test PASS, đã có signed AAB chưa, blocker nằm ở đâu?
17. A3 có thay mã ứng dụng so A2 không? Điều gì được thêm trong môi trường runner?
18. F0 không có keystore vì lỗi cấu hình hay vì chính sách? Trạng thái signing nên viết là gì?
19. I0 fail ở SDK preflight hay Swift compiler? Có bao nhiêu iOS tests chạy ở I0?
20. I1 fail 403 ở đâu? Nó có chứng minh iOS code sai không?
21. I2 test 36/36 PASS; vì sao vẫn không thể nói “IPA phát hành sẵn sàng”?
22. I3 đã tạo những artifacts nào? Đã có store upload trong fixture chưa?

### C. Tính số liệu và phân biệt bằng chứng

23. Đổi thời lượng A0/A1/A2/A3 sang giây và tính tổng protected Android runtime.
24. Đổi I0/I1/I2/I3 sang giây và tính tổng protected iOS runtime.
25. Tổng 8 protected CI runs là bao nhiêu giây/phút giây?
26. Nếu tính thêm F0, tổng runtime của 9 CI runs trong fixture là bao nhiêu?
27. A3 (CI S1) nhanh hơn A-L (local S0) bao nhiêu giây và %? Có được coi là cải thiện nhân quả của CI không?
28. I3 so I-L có thời gian chênh bao nhiêu giây/%? Hai run có cùng target/cache và measurement environment chưa?
29. Có mấy protected runs đạt **full 4 gates PASS**? Tỷ lệ trên 8 protected runs là bao nhiêu? Có phải production reliability metric không?
30. Có bao nhiêu **test executions được xác nhận PASS** trên protected runs A2/A3/I2/I3? Vì sao không gọi đó là số test cases độc lập?
31. A0/A1/I0/I1 là `0 failed tests` hay `NOT_REACHED`? Hãy nêu cách báo cáo trung thực.
32. Có bao nhiêu signed release artifact *sets từ CI*? F0 có đóng góp vào con số đó không?
33. T22 có bao nhiêu root blockers theo platform? Vì sao một job sau sửa toolchain vẫn có thể fail ở stage tiếp?

### D. Thiết kế cải tiến và báo cáo

34. Chọn ít nhất **16 ca CI-xx** bao phủ SHA, AGP/JDK, lock/cache, SwiftPM, signing, event security, test instability và artifact provenance.
35. Viết environment fingerprint tối thiểu cho Android và iOS mà không in secrets; các trường `source`/`target` nào bắt buộc?
36. Đề xuất thí nghiệm xác nhận nguyên nhân dynamic dependency ở S0 nhưng không sửa nhiều biến đồng thời.
37. Viết cách sửa Android signing trên protected main **không** cấp keystore cho fork PR.
38. Viết cách sửa iOS `I1` và `I2` an toàn: private repo access vs certificate/profile/entitlements.
39. Soạn RCA 6–10 dòng với từng root blocker, change S0→S1, stage gating, incident ownership và preventive controls.
40. Kết luận tại T23: chính xác Android/iOS CI đang ở trạng thái nào, đã publish store chưa và cần gì trước release thật?

### Yêu cầu bài nộp

- Bảng toàn bộ **A-L/A0–A3/F0/I-L/I0–I3** gồm source SHA, runner/toolchain, first failed stage, stage states và signing status.
- Phép tính runtime **890s + 1.040s = 1.930s**, tách F0 và local khỏi protected totals.
- Ghi **S0 khác S1** rõ ràng; không dùng `same commit` để mô tả bản đã cập nhật lockfile.
- Ma trận `ENV/DEPS/COMPILE_TEST/SIGN_EXPORT` có `PASS/FAIL/NOT_REACHED/SKIPPED_BY_POLICY`.
- Chọn tối thiểu 16 ca CI-xx và ghi `NOT RUN` nếu chưa thực thi ngoài fixture.
- Một incident report/RCA và regression prevention plan có owner, security approval, artifact provenance và điều kiện release.

## 45. Đáp án tự đối chiếu: từ log đầu tiên tới release evidence

<details>
<summary>Mở đáp án 40 câu sau khi tự xử lý stage failures và phép tính</summary>

### 45.1. Những khái niệm phải tách (câu 1–10)

**1.** Build parity: cùng source/target/inputs có cùng khả năng build; test parity: tập tests và fixture tương đương cho verdict tương đương; artifact provenance: biết **artifact nào được tạo bởi source, toolchain, runner, dependencies và signer nào**; reproducible build dạng mạnh: outputs **byte-identical** với cùng inputs. Build success không chứng minh tests/sign/publish.

**2.** Cùng `HEAD` chưa bao gồm untracked/dirty files, submodules/LFS, dependency versions được resolve, SDK/JDK/Xcode, signing secrets, runner image, clock/timezone, generated code, cache, feature flags hay command target.

**3.** `BUILD FAILED` chỉ nói kết quả tổng quát; **first actionable error** cho biết stage đầu tiên có thể xử lý. Lỗi ký bị che khi configure còn fail; sửa configure rồi mới phát hiện signing.

**4.** Gradle Wrapper pin Gradle distribution/scripts, nhưng **không tự pin JDK, AGP, Android Platform SDK, NDK, dependency contents hay keystore**. Các đầu vào phải kiểm riêng.

**5.** Đây là toolchain/configure incompatibility: AGP8.x cần JDK17, không liên quan `targetSdk` runtime behavior. CI sửa runner JDK cho phù hợp trước khi thử compile.

**6.** `java -version` lấy Java trên shell PATH; Gradle daemon/Android Studio có thể dùng JDK khác qua IDE Gradle JDK hoặc Gradle properties. Kiểm `./gradlew --version` cùng daemon/build configuration.

**7.** Dependency cache giữ downloaded artifacts/resolution metadata; task build cache giữ outputs; configuration cache giữ graph/configuration state; provider cache action restore files giữa CI jobs. Chúng có key, phạm vi và failure modes khác nhau.

**8.** Không. `--no-build-cache` chỉ ngăn task output build cache, **không xóa dependency cache**, nên một dynamic version đã cached vẫn có thể được dùng.

**9.** `Package.resolved` giữ exact SwiftPM selected revisions và binary checksums theo Apple; Gradle dependency locking giữ resolved module versions trong các configurations, còn verification kiểm hash/signature artifact nguồn. Không có một file nào thay tất cả kiểm chứng supply chain/runner.

**10.** Simulator dùng SDK/ABI và signing requirements khác generic device archive/export. Certificate/private key, profile/team/entitlements và distribution permissions chỉ bị thử ở đúng protected release job.

### 45.2. Bảng trạng thái bốn gate và câu 11–22

Ký hiệu: `P`=PASS, `F`=FAIL, `NR`=NOT_REACHED, `SP`=SKIPPED_BY_POLICY. **Local** là observation ngoài protected CI, không nhập vào mẫu số 8 runs.

| Run | Source | ENV | DEPS | COMPILE_TEST | SIGN_EXPORT | Kết luận |
|---|---|---|---|---|---|---|
| **A-L** local | S0 | P | P (warm 1.8.4) | P 48/48 | P (local) | Local baseline, không chứng minh CI |
| **A0** CI | S0 | **F** JDK11 | NR | NR | NR | Configure blocker |
| **A1** CI | S0 | P | P (resolve 1.9.0) | **F** compile, tests NR | NR | Dynamic dependency drift |
| **A2** CI | S1 | P | P (locked 1.8.4) | P 48/48 | **F** | Keystore not provisioned |
| **A3** CI | S1 | P | P | P 48/48 | **P** | Signed AAB ready for review |
| **F0** fork | S1 | P | P | P 48/48 **debug** | **SP** | Correct least-privilege policy |
| **I-L** local | S1 | P | P (cached 1.4.2) | P 36/36 | P (local) | Local baseline |
| **I0** CI | S1 | **F** SDK18.0 | NR | NR | NR | SDK preflight blocker |
| **I1** CI | S1 | P | **F** 403 | NR | NR | Private SPM access |
| **I2** CI | S1 | P | P (1.4.2) | P 36/36 | **F** | Distribution profile absent |
| **I3** CI | S1 | P | P | P 36/36 | **P** | Signed archive+IPA ready for review |

**11.** A-L và A0 cùng S0 nhưng JDK khác (**17 vs 11**), local có warm cache1.8.4, CI chưa resolve; khác runner/credentials. **First failure A0 tại ENV**, không ở dependency cache.

**12.** A0: `ENV FAIL`; `DEPS`, `COMPILE_TEST`, `SIGN_EXPORT` đều **NOT_REACHED**.

**13.** A1 sửa JDK17 nên `ENV PASS`. Mới phát hiện dynamic dependency `photo-core 1.9.0`, compile fail ở `resizeLegacy()`. Không gọi JDK fix là full build fix.

**14.** Trong S0, `1.+` cho phép local giữ 1.8.4 và CI chọn 1.9.0 theo metadata/cache. Xóa cache chỉ thay thời điểm resolve, **không pin phiên bản**. Sửa bằng exact version/lock/verification review.

**15.** S1 là **commit d8b42a9** được review thay dependency S0 sang exact1.8.4 + lock/verification. A1 S0 vs A2 S1 **khác SHA**, dù fixture nêu diff chỉ liên quan dependency. Ghi rõ thay đổi để giữ causal reasoning.

**16.** A2 **48/48 tests PASS**, `SIGN_EXPORT FAIL` do protected keystore secret chưa provision. **Chưa có signed release AAB**.

**17.** A3 cùng S1 với A2; admin thêm protected secret qua environment management, giữ code/dependency constant; signed AAB được tạo. Không cần mở secret cho untrusted jobs.

**18.** F0 là fork PR không có keystore **theo chính sách đúng**, ghi signing `SKIPPED_BY_POLICY`. Debug tests pass không đồng nghĩa release signing fail hoặc pass.

**19.** I0 fail ngay SDK **preflight**, vì CI Xcode16.0/SDK18.0 nhưng yêu cầu fixture SDK18.2. **0 iOS tests executed, status NOT_REACHED**, không phải “0/36 FAILED”.

**20.** I1 fail 403 lúc fetch private SwiftPM `FieldUICore 1.4.2`; là dependency repository credential/scope error, **không** chứng minh Swift compiler/app code sai.

**21.** I2 có 36/36 simulator tests PASS nhưng distribution provisioning profile chưa được provision nên archive/export chưa đạt. Simulator testing và signed IPA là **hai gates riêng**.

**22.** I3 có **signed `.xcarchive` và exported `.ipa`** với digest theo fixture. **Chưa có App Store Connect upload/store review**.

### 45.3. Phép tính thời lượng và test executions (câu 23–33)

**23. Android protected:**

\[
A0=65,\quad A1=2(60)+40=160,\quad A2=5(60)+10=310,\quad A3=5(60)+55=355.
\]

\[
65+160+310+355=\mathbf{890\ seconds}=\mathbf{14m50s}.
\]

**24. iOS protected:**

\[
I0=45,\quad I1=60+50=110,\quad I2=6(60)+25=385,\quad I3=8(60)+20=500.
\]

\[
45+110+385+500=\mathbf{1040\ seconds}=\mathbf{17m20s}.
\]

**25.** Tám protected runs: `890+1040=1930s` = **32m10s**.

**26.** F0 4m10s=`250s`. Nếu cộng thêm F0, `1930+250=2180s` = **36m20s**. **Không đưa A-L hoặc I-L vào** tổng runtime CI.

**27.** A-L6m20s=`380s`; A3 5m55s=`355s` → nhanh hơn **25s**, tương đối `25/380×100 ≈ 6,58%`. Không kết luận “CI hiệu năng tốt hơn” vì A-L chạy S0 warm cache, A3 chạy S1 và điều kiện runner/sign khác.

**28.** I-L8m05s=`485s`; I3 8m20s=`500s` → CI chậm hơn **15s**, `15/485×100 ≈ 3,09%`. Dù cùng S1, cache/runner/signing path và môi trường không được chuẩn hóa thành một benchmark so tốc độ causal.

**29.** Chỉ **A3 và I3** có tất cả bốn protected gates PASS → `2/8=25%` trong **tám vòng điều tra**. Đây **không** phải tỷ lệ thành công production CI (các lần fail được tạo/giữ có chủ đích để điều tra).

**30.** Protected CI tests đã chạy và PASS: A2(48)+A3(48)+I2(36)+I3(36) = **168 test executions**. Một test case có thể được chạy hai lần ở hai runs; **không** gọi 168 là số unique test cases.

**31.** A0/A1/I0/I1 tests chưa đến, trạng thái **NOT_REACHED**. Báo cáo “0 failed tests” riêng lẻ có thể khiến người đọc tưởng test suite đã chạy và tất cả pass; phải ghi `executed=0; not_reached=true`.

**32.** CI có **2 signed release artifact sets**: A3 một `.aab`, I3 một `.xcarchive` + `.ipa` (một release set iOS). F0 có debug artifact, không được tính như signed release.

**33.** Sáu root blockers theo nền tảng: Android JDK11, dynamic version, thiếu keystore; iOS Xcode/SDK18.0, private package403, thiếu profile. Pipeline có thể fail tiếp sau một fix vì trước đó **chưa đến stage sau**.

### 45.4. Kế hoạch kiểm chứng và RCA (câu 34–40)

**34.** Ví dụ 22 ca cần thực sự chạy: `CI-01, CI-03, CI-06, CI-11, CI-14, CI-15, CI-17, CI-23, CI-24, CI-25, CI-26, CI-32, CI-36, CI-43, CI-47, CI-50, CI-56, CI-58, CI-66, CI-68, CI-76, CI-78`. Ghi status `NOT RUN` nếu chưa có actual test run; danh sách này là chọn lọc coverage **chứ không chứng minh chúng đã PASS**.

**35.** Fingerprint tối thiểu gồm: run ID, source SHA, clean/submodule/LFS state, event/trust level, platform/OS/arch/image, target/variant/scheme/destination, Gradle/AGP/JDK/compileSdk hoặc Xcode/Swift/SDK, lock hash + resolved graph identity, cache mode/key nonsecret, signing availability as Boolean/classified, first failed stage, tests counts, artifact hash. Không in secrets.

**36.** Giữ S0/JDK17/target/runner cố định, so `dependencyInsight`/resolved graph ở local warm và CI fresh. Nếu có phép thử an toàn với một repository mirror/controlled cache chỉ thay resolved `photo-core` 1.8.4 vs 1.9.0, ghi first compiler error; sau đó PR S1 pin/lock exact1.8.4, so diff chỉ dependency và chạy lại. Không gọi xóa cache một lần là root fix.

**37.** Giữ signing job chỉ cho protected main/tag có approvals; admin provision keystore/alias/password qua protected environment/secret manager, check existence/scope **không dump giá trị**; fork F0 chỉ chạy debug/test, signing **SKIPPED_BY_POLICY**.

**38.** I1: cấp read-only access cho private SwiftPM repo, pin `Package.resolved`, verify SSH host và toolchain, không tắt TLS/SSH verification. I2: trong protected job, import certificate có private key + đúng distribution profile/team/bundle/entitlements vào Keychain; giữ signing enabled. Hai lỗi có owners/access scopes khác nhau.

**39.** RCA mẫu:

> Incident `MOB-CI-071`: Android S0 CI A0 fail ENV do JDK11 chạy AGP8.6.1; đổi JDK17 khắc phục stage ENV.  
> A1 fail compile vì dynamic `photo-core:1.+` chọn 1.9.0, khác local warm1.8.4.  
> Review S1=d8b42a9 pin1.8.4 + lock/verification; A2 compile/test 48/48 PASS, signing fail vì thiếu protected keystore.  
> Admin cấp keystore trong protected environment; A3 signed AAB PASS; fork F0 không nhận secret theo policy.  
> iOS I0 fail SDK preflight Xcode16.0/SDK18.0; chọn Xcode16.2/SDK18.2.  
> I1 fail private SwiftPM403; cấp read-only deploy key, I2 compile/test36/36 PASS nhưng profile thiếu.  
> Signing owner provision đúng profile/private key; I3 archive/export signed IPA PASS.  
> Phòng ngừa: runner/toolchain preflight, lock/verification, protected signing gates, dependency auth owner, redacted build provenance và SDK upgrade canary.

**40.** T23: Android protected `A3` và iOS protected `I3` đều **signed artifact ready for release review** trong fixture. Không có store upload/publish, không có thiết bị người dùng nhận bản mới. Release thật cần code review, artifact integrity, QA device/testing, compliance, security approvals, store credentials/phát hành theo quy trình riêng và monitoring.

### 45.5. Nguyên tắc trả lời đúng

- **Sửa hết một lỗi không bằng full pipeline PASS**: A1/A2, I1/I2 chứng minh.
- **Cùng SHA chưa bằng cùng inputs**: S0 local warm1.8.4, CI fresh1.9.0.
- **Khác SHA phải ghi rõ**: S1 đã pin version/lock.
- **Không được tính tests `NOT_REACHED` như pass hay fail**.
- **Fork secret restriction không là bug cần bypass**.
- **Signed artifact ≠ store published**.
- **Tổng runtimes không là thời gian sự cố kéo dài**.

</details>

## 46. Mẫu thu fingerprint Android bằng shell, không ghi secrets

Đoạn Bash dưới đây là **mẫu diagnostic** để chạy trong workspace clone được cấp quyền, **không được thực thi trong bước soạn bài**. Nó chỉ in metadata công cụ và một số thông tin source **không chứa giá trị bí mật**. Trước khi chia sẻ log ra bên ngoài, team vẫn phải review output để đảm bảo không có tên repository nội bộ hoặc đường dẫn nhạy cảm.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

printf '%s\n' "=== non-secret android build fingerprint ==="
printf 'commit=%s\n' "$(git rev-parse --short=12 HEAD)"
printf 'dirty_path_count=%s\n' \
  "$(git status --porcelain=v1 | wc -l | tr -d ' ')"
printf 'host_os=%s\n' "$(uname -s)"
printf 'host_arch=%s\n' "$(uname -m)"
printf 'java_home_set=%s\n' \
  "$([ -n "${JAVA_HOME:-}" ] && echo true || echo false)"
printf 'gradle_wrapper_present=%s\n' \
  "$([ -f ./gradlew ] && echo true || echo false)"

# Gradle có thể tải wrapper distribution nếu chưa có.
java -version 2>&1
./gradlew --version

# Không gọi env/printenv/set -x để tránh lộ secret.
# Không chạy assembleRelease nếu current event không
# đủ quyền sử dụng signing materials.
~~~

**Giới hạn:**
- `git status --porcelain` chỉ được dùng ở đây để **đếm** dirty paths, không in tên file; nhưng scripts trong repo thực có thể cần kiểm submodules/LFS chi tiết theo quyền hạn.
- `java -version` và `./gradlew --version` chưa đo Android SDK/AGP thực tế; cần bổ sung AGP từ build metadata, `compileSdk` và build graph bằng công cụ đã kiểm.
- `uname` là shell POSIX; PowerShell trên Windows cần các lệnh khác và `gradlew.bat`, không copy nguyên cú pháp Bash.
- Một build scan/upload log có thể bao gồm details nhạy cảm; dùng ACL/redaction trước khi chia sẻ.

### Đối chiếu build target

~~~bash
# Chỉ chạy trong checkout và CI event được cho phép.
./gradlew :app:help --stacktrace
./gradlew :app:dependencies \
  --configuration releaseCompileClasspath

# Tập trung artifact dependency giả định:
./gradlew :app:dependencyInsight \
  --configuration releaseCompileClasspath \
  --dependency photo-core
~~~

Tên configuration `releaseCompileClasspath` áp cho app/AGP flavorless trong ví dụ, phải kiểm theo Android variant thực. Đây là **lệnh phân tích**, không nên tự động gửi output chứa thông tin private repositories cho public PR logs.

## 47. Mẫu diagnostic iOS: đúng Xcode/SDK/scheme, không dump Keychain

Sử dụng terminal macOS hoặc trusted job:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

printf '%s\n' "=== non-secret iOS build fingerprint ==="
printf 'commit=%s\n' "$(git rev-parse --short=12 HEAD)"
printf 'dirty_path_count=%s\n' \
  "$(git status --porcelain=v1 | wc -l | tr -d ' ')"
printf 'host_arch=%s\n' "$(uname -m)"
printf 'developer_dir_overridden=%s\n' \
  "$([ -n "${DEVELOPER_DIR:-}" ] && echo true || echo false)"

xcode-select -p
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version
xcrun --find swift
swift --version

# Đây là workspace/scheme giả định:
xcodebuild -list -workspace FieldApp.xcworkspace

# KHÔNG in keychain, P12 hoặc full environment.
~~~

### Tách compile/test với archive

~~~bash
# Ví dụ test trên simulator cụ thể đã cài runtime.
# Thay destination theo `xcrun simctl list devices available`,
# không dùng một tên máy không tồn tại.
xcodebuild \
  -workspace FieldApp.xcworkspace \
  -scheme FieldApp \
  -configuration Debug \
  -destination "platform=iOS Simulator,name=iPhone 16" \
  -disableAutomaticPackageResolution \
  test

# Ví dụ archive chỉ ở protected runner có signing.
xcodebuild \
  -workspace FieldApp.xcworkspace \
  -scheme FieldApp \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "$PWD/artifacts/FieldApp.xcarchive" \
  -disableAutomaticPackageResolution \
  archive
~~~

**Cảnh báo:** Các lệnh có thể thất bại nếu không có device đúng tên, packages/lock, signing/entitlements, Xcode license hoặc shared scheme; bài này **không chạy** chúng. Simulator runtime name mang tính ví dụ. Nên giữ log dạng `.xcresult`/test reports trong kho artifacts **bảo vệ truy cập** nếu chứa paths, ảnh UI, crash logs, screenshots hay nội dung người dùng.

## 48. Mô hình báo trạng thái từng cổng trong CI

Đây là pure Kotlin code minh họa **báo cáo kết quả**, không cần ứng dụng Android chạy để hiểu logic:

~~~kotlin
enum class StageState {
    PASS, FAIL, NOT_REACHED, SKIPPED_BY_POLICY
}

data class PipelineStageEvidence(
    val environment: StageState,
    val dependencies: StageState,
    val compileAndTest: StageState,
    val signingAndExport: StageState,
    val trustedReleaseEvent: Boolean
)

enum class ReleaseVerdict {
    SIGNED_ARTIFACT_READY_FOR_REVIEW,
    EXPECTED_NO_SIGNING_FOR_UNTRUSTED_EVENT,
    INCOMPLETE_OR_FAILED
}

fun classifyRelease(
    evidence: PipelineStageEvidence
): ReleaseVerdict {
    val stages = listOf(
        evidence.environment,
        evidence.dependencies,
        evidence.compileAndTest,
        evidence.signingAndExport
    )

    if (!evidence.trustedReleaseEvent) {
        return if (
            evidence.environment == StageState.PASS &&
            evidence.dependencies == StageState.PASS &&
            evidence.compileAndTest == StageState.PASS &&
            evidence.signingAndExport ==
                StageState.SKIPPED_BY_POLICY
        ) {
            ReleaseVerdict.EXPECTED_NO_SIGNING_FOR_UNTRUSTED_EVENT
        } else {
            ReleaseVerdict.INCOMPLETE_OR_FAILED
        }
    }

    return if (stages.all { it == StageState.PASS }) {
        ReleaseVerdict.SIGNED_ARTIFACT_READY_FOR_REVIEW
    } else {
        ReleaseVerdict.INCOMPLETE_OR_FAILED
    }
}
~~~

**Không coi `StageState.PASS` từ một JSON do client gửi là audit evidence.** Trên CI thật, stage state phải được sinh từ job exit codes/artifact checks, được liên kết với runner/SHA/approval. Hàm không verify signature, certificate, artifact checksum hay tests raw results; nó **chỉ phân loại dữ liệu đã được xác nhận**.

### Các expected checks của mô hình

| Input | Expected |
|---|---|
| A3/I3: trusted + bốn PASS | `SIGNED_ARTIFACT_READY_FOR_REVIEW` |
| A2/I2: trusted + signing FAIL | `INCOMPLETE_OR_FAILED` |
| A0/I0: trusted + ENV FAIL, others NR | `INCOMPLETE_OR_FAILED` |
| F0: untrusted, ENV/DEPS/COMPILE_TEST PASS, signing SP | `EXPECTED_NO_SIGNING_FOR_UNTRUSTED_EVENT` |
| Untrusted event nhưng signing PASS | `INCOMPLETE_OR_FAILED`, security investigation |

**Sẵn sàng review artifact ≠ store published.** Việc xác nhận uploader, App Store Connect/Play Console upload, store processing và rollout thuộc pipeline phát hành riêng có bằng chứng.

## 49. CI workflow mẫu theo ranh giới tin cậy

Một workflow thực phải tùy biến theo CI provider, project files, toolchain version và secret store. Mẫu dưới đây là **pseudo-GitHub Actions YAML**, **không thể copy chạy nguyên xi** vì các action `@<reviewed-full-commit-sha>` là placeholder chủ động; trước khi dùng phải thay bằng commit SHA thật đã review và pin scripts/action permissions.

~~~yaml
name: Mobile verify (illustrative)
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  android_verify:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@<reviewed-full-commit-sha>
      - uses: actions/setup-java@<reviewed-full-commit-sha>
        with:
          distribution: temurin
          java-version: "17"
      - name: Check Gradle/JDK
        run: ./gradlew --version
      - name: Unit tests (unsigned path)
        run: ./gradlew :app:testDebugUnitTest
      - name: Compile debug
        run: ./gradlew :app:assembleDebug

  android_release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    environment: mobile-release
    steps:
      - uses: actions/checkout@<reviewed-full-commit-sha>
      - uses: actions/setup-java@<reviewed-full-commit-sha>
        with:
          distribution: temurin
          java-version: "17"
      - name: Verify release-like tests
        run: ./gradlew :app:testReleaseUnitTest
      - name: Sign release with protected credentials
        # Placeholder: in production resolve keystore only
        # through approved protected environment and do not
        # echo or cache signing material.
        run: echo "Replace with approved protected signing step"
~~~

**Vì sao placeholder còn đó?** Nếu đưa một workflow “đầy đủ” nhưng chưa có artifact verification/secret wiring, người học có thể triển khai nhầm và lộ khóa. Ở mẫu này, release signing step **chưa được cài**, vì vậy workflow mẫu **không tạo signed artifact** và không được gọi PASS phát hành.

### iOS cần job riêng trên macOS có Xcode

~~~yaml
# Chỉ là fragment, không phải workflow đầy đủ.
ios_verify:
  runs-on: <macos-runner-image-with-approved-xcode>
  steps:
    - uses: actions/checkout@<reviewed-full-commit-sha>
    - name: Check Xcode/SDK
      run: |
        xcodebuild -version
        xcrun --sdk iphoneos --show-sdk-version
    - name: Resolve pinned Swift packages
      run: |
        xcodebuild -resolvePackageDependencies \
          -workspace FieldApp.xcworkspace \
          -scheme FieldApp \
          -disableAutomaticPackageResolution
    # Add protected private package read credentials only
    # to jobs with approved access; signing in separate stage.
~~~

**Không trộn fork PR test code với privileged signing/upload scripts**. Nếu build scripts, Gradle plugins hoặc Swift package hooks từ untrusted source được thực thi trong cùng job có release secrets, một thao tác `if` đơn thuần không đủ làm ranh giới. Sử dụng protected branches, code review, approvals, isolated jobs và artifacts được verified trước khi promotion.

### Nếu cần byte-for-byte artifact comparison

Tạo **hai builds độc lập** với cùng commit, lock, toolchain/OS, signing policy và deterministic inputs; lưu SHA-256 và metadata. Khi khác hash, tách signature/timestamp/zip ordering khỏi compiled code. Không tuyên compromised chỉ từ hai hashes khác nếu signing inputs khác nhau; cũng không tuyên secure chỉ vì hash trùng.


## 50. Checklist Android: khi local build được nhưng CI fail

### Source, task, toolchain

- [ ] Đã ghi `runId`, commit SHA, clean/dirty status và submodules/LFS nếu có.
- [ ] Local/CI so **cùng task/flavor/build type**, không so `assembleDebug` với `bundleRelease`.
- [ ] CI gọi **Gradle Wrapper trong repo**, kiểm distribution SHA/Wrapper JAR.
- [ ] AGP/Gradle minimum compatibility theo **phiên bản đang dùng**, không “latest” chung chung.
- [ ] Gradle daemon JDK và Android Studio/terminal JDK có metadata so sánh.
- [ ] Android Platform `compileSdk`, Build Tools, Kotlin plugin, NDK/CMake khi có đều được xác định.
- [ ] `JAVA_HOME`/PATH/Gradle property scope được xét trong CI job.
- [ ] Source sets, flavor config, manifest placeholders, generated code đã được kiểm.
- [ ] File names/relative paths/line endings/executable bit hoạt động trên CI OS.
- [ ] Runner CPU/RAM/available disk được theo dõi khi nghi timeout/OOM.

### Dependency, cache và kiểm tính toàn vẹn

- [ ] Không còn dynamic dependency `+` hoặc changing `SNAPSHOT` trong release-critical graph mà chưa có chính sách.
- [ ] Resolved direct/transitive versions có lockfiles/constraints được review.
- [ ] Verification metadata/checksums được xem xét nguồn tin cậy, không auto-approve artifacts lạ.
- [ ] Repository URLs/auth/proxy/CA được kiểm **không in credentials**.
- [ ] Distinguish dependency cache vs task cache vs config cache vs provider cache.
- [ ] Cache key có OS/toolchain/lock state context; untrusted PR không poison release cache.
- [ ] Nếu nghi cache, giữ baseline log rồi mới chạy test no-build-cache/refresh trên sandbox.
- [ ] Không xóa cache user-home/CI history trước khi lấy evidence.
- [ ] Artifact dependency mismatch được đối chiếu với hashes/coordinates, không chỉ `BUILD FAILED`.

### Test, signing, artifact

- [ ] Unit tests được gọi **explicit**; `assemble`/`bundle` alone không chứng minh tests.
- [ ] Release R8/resource shrinking/ProGuard rules được kiểm riêng debug.
- [ ] Signing keystore/alias/password chỉ được cấp cho approved protected job.
- [ ] `ANDROID_KEYSTORE_B64` hoặc biến tương tự **không** được in ra log/cache/artifact.
- [ ] Fork PR không có secrets là policy đúng; signing được `SKIPPED_BY_POLICY`.
- [ ] Không disable signing để báo release complete.
- [ ] Signed AAB digest/build provenance và signing identity metadata được lưu đúng ACL.
- [ ] Release signing PASS không đồng nghĩa Google Play upload/rollout PASS.
- [ ] Các ca CI-xx Android có evidence thực hoặc status `NOT RUN`.

## 51. Checklist iOS: khi Xcode trên máy chạy còn macOS runner fail

### Toolchain, source và project

- [ ] `xcode-select -p`/`DEVELOPER_DIR`/`xcodebuild -version` xác định **active Xcode**.
- [ ] `xcrun --sdk iphoneos --show-sdk-version` và Swift compiler được ghi.
- [ ] Mac host architecture, iOS Simulator runtime, target SDK và deployment target được phân biệt.
- [ ] Workspace/project, shared scheme, configuration, destination **trùng mục tiêu**.
- [ ] `Package.resolved` commit, khóa revision; không auto resolve trên CI ngoài policy.
- [ ] Private Swift package có **read-only approved credential** và SSH host verification.
- [ ] `Podfile.lock`/Gemfile.lock/Tool version được giữ khi dùng CocoaPods/Bundler.
- [ ] Không chạy `pod update` thay `pod install` chỉ vì thiếu package.
- [ ] CI build phases có PATH/shell/tool versions phù hợp, không phụ thuộc dotfiles cá nhân.
- [ ] Native framework/xcframework slices cho arm64-simulator/device được kiểm.
- [ ] Local `.xcconfig` hoặc generated plist có đường inject chính thức, không dựa file không commit.

### Compile/test, archive và signing

- [ ] Simulator test success được đánh riêng archive/export success.
- [ ] Ứng dụng iOS đã test trên destination tồn tại, runtime version được ghi.
- [ ] Archive dùng `generic/platform=iOS`/build configuration đúng và reviewed settings.
- [ ] Certificate có **private key**, Keychain access được cấu hình đúng noninteractive job.
- [ ] Provisioning profile khớp team/bundle ID/entitlements và distribution method.
- [ ] Keychain/P12/profile chỉ tồn tại trong protected job, không upload ra public artifacts.
- [ ] Thiếu profile là signing blocker, không được “fix” bằng `CODE_SIGNING_ALLOWED=NO` ở release.
- [ ] Kết quả `xcodebuild -exportArchive` và exported `.ipa` được kiểm khi pipeline yêu cầu.
- [ ] Signing/upload account quyền tối thiểu, cert renewal/expiry có owner.
- [ ] Symbol files/dSYM, build numbers và artifact digests được lưu đúng revision.
- [ ] Test results `.xcresult` được bảo vệ nếu có screenshot/PII.
- [ ] iOS signed IPA chưa đồng nghĩa App Store Connect đã xử lý hoặc store đã publish.
- [ ] Các ca CI-xx iOS có test run ID/evidence thật hoặc `NOT RUN`.

## 52. Checklist điều tra CI đa nền tảng theo bằng chứng

- [ ] Incident có mô tả expected/actual, run ID và **first actionable error**.
- [ ] Gắn `sourceSha`, OS, runner image digest, toolchain, target/scheme và event trust level.
- [ ] Kiểm checkout sạch/untracked/generated/submodule/LFS trước khi so artifacts.
- [ ] Phân giai đoạn `ENV → DEPS → COMPILE_TEST → SIGN_EXPORT`.
- [ ] Ghi `NOT_REACHED` cho các gates chưa chạy, không gộp vào PASS/FAIL.
- [ ] Khi mã nguồn đổi do fix, ghi **SHA mới** và diff scope; không gọi “cùng commit”.
- [ ] Một thử nghiệm chỉ thay một biến nghi ngờ hoặc mô tả rõ confounders.
- [ ] Dependency lock và verification metadata có owner + review process.
- [ ] Cache experiments tách loại cache và giữ logs gốc.
- [ ] Fork PR không thể nhận release secrets, không tạo đường vòng ưu tiên dashboard xanh.
- [ ] Android signed AAB, iOS signed archive/IPA có provenance/checksum.
- [ ] Có evidence từ job thật, không chỉ screenshot IDE/local Build Succeeded.
- [ ] Test flakiness có seed, first failure, OS/timing/runner metrics; không retry mù.
- [ ] Thông tin bảo mật/PII trong logs, build scans và artifacts đã được redacted.
- [ ] Nếu còn missing data/run, ghi `INSUFFICIENT_EVIDENCE`; nếu fail critical gate, ghi `BLOCKED`.
- [ ] `SKIPPED_BY_POLICY` được tách khỏi lỗi thiếu cấu hình cho trusted release.
- [ ] Có chính sách nâng runner image/AGP/Xcode/JDK với canary pipeline.
- [ ] RCA ghi root causes **theo platform/stage**, không gom thành một khẩu hiệu “CI không ổn”.
- [ ] Một full CI PASS sau fixes không mặc nhiên bao tất cả OS/device/instrumented test coverage.
- [ ] Store upload/review/rollout là workflow riêng và cần bằng chứng riêng.

### Bảng kết luận từng giai đoạn

| Status | Điều kiện | Hành động tiếp |
|---|---|---|
| `OPEN` | Chưa biết failed stage | Thu logs/fingerprint |
| `HYPOTHESIS` | Có một delta nghi ngờ | Controlled experiment |
| `IN_PROGRESS` | Sửa blocker đầu, chưa đi hết pipeline | Tiếp tục stage sau |
| `NOT_REACHED` | Stage chưa chạy do lỗi trước | Không tính test FAIL/PASS |
| `EXPECTED_SKIP` | Signing không được phép theo event | Giữ policy, không bypass |
| `BLOCKED` | Configure/deps/test/sign thất bại | Sửa cụ thể, test lại |
| `INSUFFICIENT_EVIDENCE` | Thiếu logs/SHA/provenance/test | Bổ sung evidence |
| `ARTIFACT_READY_FOR_REVIEW` | Tests+sign/export PASS, digest có | Approval/publish workflow |
| `PUBLISHED` | Store/provider ghi nhận publish với bằng chứng | Monitor rollout; không tự suy |
| `SUPERSEDED` | RCA/hypothesis thay thế sau evidence | Giữ history và liên kết |

## 53. Phản mẫu và hậu quả khi “máy em build được”

| Phản mẫu | Tại sao nguy hiểm | Thay thế |
|---|---|---|
| “Máy tôi Build Succeeded” là bằng chứng release | Local debug/simulator khác CI release | Chạy cùng CLI target/variant |
| Cùng SHA nghĩa mọi inputs giống | Cache/SDK/signing khác | Full fingerprint và provenance |
| CI fail thì xoá mọi caches trước | Mất chứng cứ, không giải quyết versions | Thu log rồi thí nghiệm từng cache |
| Bật `--refresh-dependencies` vĩnh viễn | Cho drift động xuất hiện thường xuyên | Lock/pin/review dependency |
| Giữ `photo-core:1.+` cho tiện | Local/CI resolve lệch | Pin exact validated version |
| Chỉ pin direct versions | Transitive còn trôi | Lock full resolved graph |
| Không kiểm artifact checksum | Supply-chain drift khó phát hiện | Verification metadata/repo provenance |
| AGP8.6 + JDK11 nhưng sửa `targetSdk` | Sai lớp lỗi | Chọn compatible Gradle JDK |
| Cài Gradle system thay wrapper | Toolchain drift | Use wrapper committed |
| Pin Xcode GUI mà không pin CLI | `xcodebuild` chọn Xcode khác | `DEVELOPER_DIR` + active version log |
| Chỉ dùng `macos-latest` mà không log | Runner image thay ngầm | Approved image/version/probe |
| `Package.resolved` bị ignore | SwiftPM đổi revision | Commit lock, disable automatic resolution |
| `pod update` để fix CI | Có thể đổi toàn bộ deps | `pod install` + lock review |
| Disable SSH known-host checking | MITM/supply-chain risk | Verify trusted host keys |
| Copy private package key vào PR | Untrusted code lấy secret | Protected credential with read-only ACL |
| Log `printenv`/`set -x` khi sign | Lộ tokens/keystores | Metadata-only diagnostics |
| Cho fork PR release keystore để pass | Secret exfiltration | Signing SKIPPED_BY_POLICY |
| Coi missing secret ở fork là infrastructure bug | Sai trust model | Branch/event gates |
| Tắt iOS signing để hết lỗi release | Artifact không phân phối được | Secure import cert/private key/profile |
| Simulator pass là archive pass | Target/sign khác | Separate archive/export gate |
| Certificate có tên đúng thì chắc ký được | Có thể thiếu private key | Verify protected identity |
| Signing pass là store publish | Chưa upload/review/rollout | Store evidence separate |
| Build cache hit chứng minh inputs đầy đủ | Undeclared task inputs có thể sai | No-cache comparison + declare inputs |
| Retrying tests đến khi xanh | Che race/flakiness | Preserve first attempt/root cause |
| Tăng mọi timeout khi compile error | Không chữa version incompat | Fix first actionable error |
| A1 compile fail → JDK17 không sửa gì | ENV đã được sửa, lỗi mới ở deps | Stage-by-stage RCA |
| A2 test PASS → release hoàn tất | Signing còn FAIL | Per-stage verdict |
| I0 SDK fail mà báo Swift compiler bug | Preflight chặn trước compile | Do not invent unrun stage |
| Gộp 8 runs thành “25% CI reliability” | Deliberate failure runs không đại diện | Cohort/time-window metric thật |
| Dùng 168 executions như 168 unique tests | Re-runs được tính hai lần | Count unique cases vs executions |
| Cộng runtimes thành outage elapsed time | Investigation/reviews ngoài job durations | Separate elapsed incident timeline |
| So local S0 với CI S1 như same code | Commit khác do pin deps | Record SHA change |
| Chỉ xem output hash, không kiểm signing | Hash khác có thể do metadata | Compare unsigned & signed contexts |
| CI job xanh nhưng artifacts không lưu digest | Không có provenance | Artifact metadata + attestation |
| Không có owner nâng toolchain | Lỗi tái diễn khi runner update | Upgrade cadence + canary CI |

**Nguyên tắc chống phản mẫu:** một giải pháp chẩn đoán đúng phải giải thích **vì sao local và CI khác nhau**, tạo cách lặp lại được, tránh tạo lỗ hổng mới và chứng minh gate lỗi cũ đã qua. “Xoá cache rồi pass một lần” không đủ làm root cause closure.

## 54. Nguồn chính thức và cách tra cứu

Các nguồn dưới đây dùng để tra cứu **theo version project thực tế**, vì Gradle/AGP/JDK/Xcode/runner images liên tục thay đổi. Snippets và fixture trong bài là **ví dụ đào tạo**; không có Gradle/Xcode build thực tế nào được chạy trong lượt viết tài liệu này.

### Android và Gradle

- [Android Developers — Java versions in Android builds](https://developer.android.com/build/jdks): Gradle JDK, Android Studio/CLI khác nhau và yêu cầu AGP.
- [Android Developers — Android Gradle plugin compatibility](https://developer.android.com/build/releases/about-agp): AGP ↔ Gradle ↔ Android Studio theo phiên bản.
- [Android Developers — Build your app from command line](https://developer.android.com/build/building-cmdline): Gradle tasks và Android build variants.
- [Android Developers — Configure your build](https://developer.android.com/build): Android SDK/build configuration.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): `.aab` và Play delivery.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Android app signing, upload keys.
- [Gradle User Manual — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): pin resolved dependency versions.
- [Gradle User Manual — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verify artifact integrity.
- [Gradle User Manual — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache metadata/artifacts và offline.
- [Gradle User Manual — Debugging Build Cache](https://docs.gradle.org/current/userguide/build_cache_debugging.html): task cache misses và controlled experiments.
- [Gradle User Manual — Troubleshooting](https://docs.gradle.org/current/userguide/troubleshooting.html): `--stacktrace`, build scans và phân tích lỗi.
- [Gradle User Manual — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): reproducibility/verification.
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): distribution và wrapper verification.

### Apple: Xcode, SwiftPM và ký phát hành

- [Apple Developer — Configuring command-line tools settings](https://developer.apple.com/documentation/xcode/configuring-command-line-tools-settings): `xcode-select`, `DEVELOPER_DIR`, multiple Xcodes.
- [Apple Developer — Xcode command-line tool reference](https://developer.apple.com/documentation/xcode/xcode-command-line-tool-reference): `xcodebuild`, `xcrun`, `xcresulttool`.
- [Apple Developer — Building Swift packages/apps in CI](https://developer.apple.com/documentation/xcode/building-swift-packages-or-apps-that-use-them-in-continuous-integration-workflows): `Package.resolved`, `-disableAutomaticPackageResolution`, private repo access.
- [Apple Developer — Making dependencies available to Xcode Cloud](https://developer.apple.com/documentation/xcode/making-dependencies-available-to-xcode-cloud): private packages and trust.
- [Apple Developer — Adding package dependencies to your app](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app): selected revisions/Package.resolved.
- [Apple Developer — Xcode build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference): `CODE_SIGN_STYLE`, identities và entitlements.
- [Apple Developer — Distributing apps to development devices](https://developer.apple.com/documentation/xcode/distributing-apps-to-your-development-devices): archive/export/distribution.
- [Apple Developer — Xcode](https://developer.apple.com/xcode/): SDK/toolchain releases.
- [Apple Developer — Test your app](https://developer.apple.com/documentation/xctest): XCTest và CI test evidence.
- [CocoaPods — Using CocoaPods](https://guides.cocoapods.org/using/using-cocoapods.html): Podfile/Podfile.lock.
- [Bundler](https://bundler.io/): Ruby dependencies và Gemfile.lock.

### CI runner và supply chain

- [GitHub Docs — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): secrets, least privilege, untrusted PR.
- [GitHub Docs — Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows): `pull_request`, trust contexts.
- [GitHub Docs — Using GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners): runner images và capabilities.
- [GitHub — Xcode 27 runner image GA, 2026-10-15](https://github.blog/changelog/2026-10-15-xcode-27-runner-image-generally-available/): một ví dụ thực tế image/toolchain updates.
- [GitHub Docs — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations): artifact provenance nếu provider hỗ trợ.
- [SLSA](https://slsa.dev/): supply-chain levels và provenance models.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): lưu trữ/ủy quyền/crypto cho mobile apps.

### Những câu cần trả lời trước khi đóng incident

1. Hai đầu **thật sự cùng SHA, submodules, lockfiles, tasks, OS/arch và toolchain** chưa?
2. Chỉ ra **first failed stage**, không suy diễn stage chưa chạy được chứ?
3. Có bằng chứng đối chứng một biến cho root cause không?
4. Có biết artifact release được ký bằng **đúng key/profile/team** mà không ghi secret vào log không?
5. `NOT_REACHED`/`SKIPPED_BY_POLICY` đã được ghi đúng và không bị tính vào tỷ lệ test pass chưa?
6. Có test/cảnh báo để lỗi JDK/Xcode/dependency/signing không tái diễn khi runner update không?
7. Signed artifact đã có **digest và provenance**, còn publish/rollout có evidence riêng không?
8. Có owner chịu trách nhiệm nâng toolchain và đóng RCA sau canary không?

## 55. Kết luận

**Chẩn đoán khác biệt giữa build cục bộ và build CI là đối chiếu *đầu vào, môi trường và giai đoạn chạy* bằng chứng — không phải thử xoá cache hoặc thay phiên bản cho tới khi pipeline xanh.**

Mười nguyên tắc cuối cùng:

1. **Cùng SHA chưa đủ:** xác định dirty files, dependencies, SDK, JDK, Xcode, signing và task.
2. **So cùng mục tiêu:** Android debug khác release; iOS simulator khác archive/export.
3. **Bắt đầu ở lỗi đầu tiên có hành động được:** sửa chướng ngại sớm rồi kiểm tiếp những stage chưa tới.
4. **Pin toolchain và dependency graph:** Gradle Wrapper, AGP/JDK, `Package.resolved`, dependency locking/verification.
5. **Đọc đúng loại cache:** dependency cache khác build/config cache; không xoá chứng cứ ngay.
6. **Tôn trọng ranh giới secrets:** untrusted PR không được dùng signing/publishing credentials.
7. **Chứng minh bằng đối chứng:** thay một biến; ghi SHA mới khi sửa repo files.
8. **Ghi trạng thái trung thực:** `NOT_REACHED` và `SKIPPED_BY_POLICY` không phải FAIL/PASS của bước chưa chạy.
9. **Signed artifact chưa phải published release:** cần provenance, approvals, store pipeline và monitoring.
10. **Ngăn tái diễn:** preflight versions, lockfiles, secure signing, image upgrade canary và runbook owner.

Trong fixture RC-07, Android lần lượt lộ ba blockers **JDK11, dynamic dependency và keystore chưa provision**; iOS lộ ba blockers **Xcode/SDK cũ, private SwiftPM 403 và thiếu provisioning profile**. Sau khi xử lý theo từng tầng, A3 tạo signed AAB và I3 tạo signed archive/IPA, còn fork F0 vẫn **không nhận signing secret** đúng chính sách. Đây là **kết luận trong bộ dữ liệu giảng dạy**, không phải bằng chứng một app thật đã được upload hoặc phát hành.

**Một pipeline mobile đáng tin là pipeline có thể giải thích vì sao nó chạy được, vì sao nó thất bại, nó đã kiểm những gì, chưa kiểm những gì và artifact cuối được tạo an toàn từ những đầu vào nào.**

