# Lập kế hoạch nâng phiên bản công cụ, ngôn ngữ và hệ điều hành đích

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK native, quản lý vòng đời, quyền truy cập, lưu offline và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng — ứng dụng không thể đứng yên ở một bộ công cụ và hệ điều hành mãi mãi. Một đợt nâng phiên bản cần được xem là **thay đổi hệ thống có kiểm soát**, không chỉ là thay vài con số trong cấu hình rồi bấm Build.

Sau bài học, người đọc có thể:

1. Phân biệt **phiên bản công cụ, compiler/ngôn ngữ, SDK dùng để biên dịch, mức hệ điều hành tối thiểu, hệ điều hành đích và hệ điều hành trên thiết bị kiểm thử**.
2. Vẽ **đồ thị tương thích** cho Android Gradle Plugin (AGP), Gradle, JDK, Kotlin, Compose, Android SDK/NDK, Xcode, Swift, iOS SDK và deployment target.
3. Kiểm kê **phiên bản đang dùng thực tế**, lockfiles, CI runners, SDK bên thứ ba, mã native và các requirements từ cửa hàng ứng dụng.
4. Chọn **trình tự nâng cấp nhỏ, có mốc xanh** để phân biệt lỗi build, runtime, quyền truy cập, dữ liệu, performance và phân phối.
5. Lập **ma trận build/test** theo bản hệ điều hành, thiết bị, ABI, kích thước màn, phương thức cài mới/nâng từ bản cũ và trạng thái dữ liệu.
6. Đánh giá **Android compileSdk/targetSdk/minSdk**, behavior changes theo target, và **iOS Base SDK/deployment target/linked-on-or-after behavior**.
7. Quản lý migration của **Room/SQLite, SwiftData/Core Data, encrypted credentials, offline outbox**, tránh mất dữ liệu sau khi ứng dụng nâng phiên bản.
8. Xây kế hoạch **CI, signing/provisioning, dependencies, SBOM/security, benchmark và điều kiện cửa hàng ứng dụng**.
9. Thiết kế **staged rollout, feature flags, backward-compatible server contract và rollback strategy** khi dữ liệu/ứng dụng đã được nâng.
10. Viết **hồ sơ quyết định nâng cấp**, tiêu chí Go/No-Go và kế hoạch phục hồi phù hợp Android, iOS hoặc ứng dụng đa nền tảng.

**Giới hạn phạm vi:** Bài tập trung vào kế hoạch và quy trình nâng cấp. Phiên bản chính xác mà cửa hàng ứng dụng yêu cầu, quan hệ tương thích AGP–Gradle–JDK hay Xcode–SDK và thời hạn của từng chính sách thay đổi theo thời gian; **không suy đoán các phiên bản/thời hạn “mới nhất” từ ví dụ**. Khi triển khai thực, đối chiếu tài liệu chính thức tại ngày lập kế hoạch. `SPECIAL_NOTE` của bài được giao là rỗng; dữ liệu tình huống bên dưới là fixture giảng dạy, không phải hồ sơ dự án thật.

## 1. Vì sao việc nâng cấp phải có kế hoạch?

Một bản cập nhật Android Gradle Plugin có thể yêu cầu Gradle/JDK mới; một bản Kotlin mới có thể thay compiler và điều kiện tương thích với Compose compiler; nâng `targetSdk` có thể kích hoạt behavior changes về permissions, foreground services và background execution; nâng Xcode kéo theo Swift compiler/iOS SDK mới; thay Swift language mode có thể phát hiện data races đã tồn tại nhưng trước đó compiler không chặn. Chỉ một nút “Update All” có thể tạo nhiều biến cùng lúc, khiến nhóm không biết sửa lỗi từ đâu.

### 1.1. Mục tiêu thật của đợt nâng cấp

- **Tuân thủ phân phối:** đáp ứng yêu cầu build SDK/target của cửa hàng ứng dụng trong thời gian cho phép.
- **An ninh:** loại dependency có lỗ hổng đã biết, thay API bị loại bỏ, duy trì chứng chỉ/signing.
- **Tính tương thích:** hoạt động đúng trên OS mới, devices mới, form factors mới.
- **Khả năng bảo trì:** compiler/IDE/CI có hỗ trợ; giảm nợ kỹ thuật và rủi ro toolchain không còn được vá.
- **Hiệu năng và chất lượng:** tận dụng APIs mới mà không gây regression cho máy cũ.
- **Khả năng phát triển:** hỗ trợ tính năng mới khi SDK/OS cần capability cụ thể.

Không phải mọi lần nâng đều đem lại tính năng ngay. Có những lần nâng chỉ để giữ app **tiếp tục build, ký và phân phối hợp lệ**.

### 1.2. Các loại thay đổi thường bị gộp

| Nhóm | Ví dụ | Rủi ro nổi bật |
| --- | --- | --- |
| Build tool | AGP, Gradle, Xcode, CocoaPods | Build, code signing, CI |
| Ngôn ngữ/compiler | Kotlin, Swift, Java | Lỗi type/concurrency, binary compatibility |
| Framework | Compose, SwiftUI, Room, SwiftData | Runtime behavior, UI state, migration |
| OS compile SDK | Android compileSdk, iOS SDK | API checks, link behavior, warnings |
| OS target/minimum | targetSdk, minSdk, iOS deployment target | Permissions/behavior, mất hỗ trợ máy cũ |
| Thư viện native | NDK, JNI, C/C++/Rust, XCFramework | ABI, symbols, crashes |
| SDK dịch vụ | Auth, push, maps, camera, ads/analytics | Manifest/entitlements, data collection |
| Backend contract | API v1→v2, auth/token | Client cũ vẫn hoạt động, rollout |
| Phát hành | Play Console, App Store Connect | Policy, signing, review, rollback |

### 1.3. Ba câu hỏi trước khi sửa cấu hình

1. **Bắt buộc nâng vì điều gì?** Deadline/phát hiện bảo mật/tính năng/chi phí.
2. **Tối thiểu cần thay đổi những gì cùng nhau?** Quan hệ phiên bản công cụ và nền tảng.
3. **Chứng minh không làm hỏng người dùng hiện tại thế nào?** Test mới cài và upgrade-in-place, dữ liệu offline, credentials, các OS đang hỗ trợ.

### 1.4. Không đồng nhất “build xanh” với “nâng cấp thành công”

Một binary build được vẫn có thể:

- Crash khi mở app trên thiết bị OS cũ do API không được guard.
- Không còn gửi push notification vì permission mới chưa xử lý.
- Không chạy được background sync do target behavior changes.
- Bị lỗi Keychain/Keystore recovery hoặc dữ liệu Room migration.
- Trượt review cửa hàng do entitlement/privacy manifest/signing.
- Mất bản nháp offline sau khi đổi schema hoặc đảo phiên bản.

Định nghĩa thành công phải bao gồm **build, runtime, dữ liệu, bảo mật, hiệu năng và phát hành**.

## 2. Tình huống thực hành xuyên suốt: Field Inspection

Ứng dụng giả định **Field Inspection** phục vụ kỹ thuật viên lưu biên bản kiểm tra tại hiện trường, chụp ảnh, dùng location và đồng bộ các thay đổi khi có mạng. Bản Android dùng Kotlin/Compose, Room và WorkManager; bản iOS dùng Swift/SwiftUI, SwiftData hoặc Core Data theo thiết kế hiện có, Keychain và background tasks. Một bản đa nền tảng đang được cân nhắc cho một số màn hình nhưng chưa phải yêu cầu triển khai.

### 2.1. Phiên bản minh họa (không phải bộ phiên bản mới nhất)

| Thuộc tính | Baseline giả định A | Candidate giả định B | Ghi chú |
| --- | --- | --- | --- |
| App version | 1.8.0 | 1.9.0 | Cùng API sản phẩm |
| Android targetSdk | 33 | 35 | Phải xem behavior changes thực |
| Android compileSdk | 34 | 35 | Cần toolchain hỗ trợ |
| Android minSdk | 26 | 26 | Giữ phạm vi OS tối thiểu |
| Android AGP/Gradle/JDK | Bộ A đã khóa phiên bản | Bộ B sẽ chọn theo bảng chính thức | **Không tự gán bộ version tương thích** |
| Kotlin/Compose | Baseline theo lock | Candidate theo compatibility docs | Có thể cần đồng bộ compiler plugin |
| iOS deployment target | 15.0 | 15.0 | Không buộc bỏ máy cũ trong ví dụ |
| Xcode/Swift SDK | Bộ A trong CI | Bộ B sau compatibility review | Cùng team signing |
| Local DB schema | 3 | 4 | Có migration giữ dữ liệu |
| Pending offline | 200 commands | Vẫn 200 trước sync | Không được làm mất |
| Auth | Short-lived access + refresh token | Giữ contract, kiểm Keychain/Keystore | Không lưu plaintext |
| Backend | API v1 | API v1 tương thích + endpoint mới tùy chọn | Client cũ vẫn dùng |

**Đây là fixture độc lập để học**, không là thông báo các phiên bản còn được cửa hàng chấp nhận vào một ngày cụ thể. Khi tập lập kế hoạch, luôn kiểm compatibility/version policy ở nguồn chính thức.

### 2.2. Dữ liệu cố định cho kiểm thử

- Account U7, 1.000 phiếu synthetic, 200 phiếu `PENDING_SYNC`.
- Phiếu `INSP-0204` có áp suất 120 kPa, local revision 7, 1 attachment ảnh JPEG thử nghiệm.
- Access/refresh token là marker không có thật; dữ liệu production bị cấm đưa vào fixture.
- Dữ liệu có cả emoji/Unicode, timezone khác nhau, nullable fields, JSON unknown keys.
- Upgrade path chính: app 1.8.0 + schema v3 → 1.9.0 + schema v4 **không uninstall**.
- Ngoài ra test fresh install 1.9.0 và các bản app cũ còn hoạt động song song.

### 2.3. Yêu cầu sản phẩm không đổi

Sau nâng cấp người dùng phải tiếp tục:

1. Mở được bản nháp và truy cập danh sách đã lưu ngoại tuyến.
2. Không mất 200 pending operations.
3. Dùng camera/location/notifications theo quyền đã được cấp hoặc từ chối.
4. Lưu phiếu local bền qua process death.
5. Đồng bộ không lặp khi kết nối được phục hồi.
6. Không nhìn thấy phiếu U7 khi đăng nhập U8.
7. Đăng nhập lại an toàn nếu credential không thể phục hồi.

### 2.4. Bản đồ tác động nâng cấp

~~~mermaid
flowchart TD
    A["Mục tiêu nâng cấp"] --> B["Android toolchain"]
    A --> C["iOS toolchain"]
    B --> D["AGP + Gradle + JDK"]
    B --> E["Kotlin + Compose + Android SDK"]
    C --> F["macOS + Xcode + Swift + iOS SDK"]
    D --> G["Build CI & ký"]
    E --> H["Behavior/permissions"]
    F --> H
    H --> I["Offline DB + token + background"]
    G --> J["Thiết bị / kiểm thử"]
    I --> J
    J --> K{"Gate phát hành?"}
    K -->|Đạt| L["Staged rollout + giám sát"]
    K -->|Không| M["Sửa / dừng / thu hẹp"]
~~~

### 2.5. Định nghĩa hoàn tất cho tình huống

~~~text
DoD:
  Both Android and iOS release-like builds reproducible in CI.
  Supported OS/device matrix has PASS or accepted exceptions.
  Upgrade-in-place v3 -> v4 preserves 1000 rows, 200 outbox.
  No missing camera/location/notification flows.
  No cross-account leakage, no auth credential downgrade.
  Old client keeps working with new backend during rollout.
  Crash/ANR, launch, scroll, memory, sync-backlog guardrails pass.
  Signing, store review and recovery/rollback plans approved.
~~~

## 3. Từ vựng phiên bản: đừng để cùng chữ “target” gây hiểu lầm

### 3.1. Android `minSdk`

Là mức Android API thấp nhất mà **ứng dụng được khai báo hỗ trợ cài/chạy**. Tăng minSdk có thể bỏ người dùng ở OS cũ khỏi các bản cập nhật mới; không nên tăng chỉ để bỏ một warning nếu product chưa đồng ý đánh đổi. Khi code gọi API mới, cần kiểm runtime API level/capability hoặc compatibility library dù compile SDK cao.

### 3.2. Android `compileSdk`

Cho phép compiler biết Android API của SDK dùng lúc build. Tăng compileSdk có thể làm xuất hiện deprecations/lint/API surface mới, nhưng **tự nó không kích toàn bộ behavior changes theo targetSdk**. Nó cũng không nâng minSdk tự động.

### 3.3. Android `targetSdk`

Khai báo mức Android behavior mà app **được thiết kế và kiểm thử tương thích**. Một số thay đổi hệ thống áp dụng theo targetSdk; những thay đổi khác áp dụng cho mọi apps chạy trên phiên OS đó. **Tăng targetSdk cần kiểm runtime behaviors** — permission prompts, background launch, foreground services, broadcast/intent handling, UI edge-to-edge và những thay đổi khác theo từng API.

### 3.4. Android OS trên thiết bị

`Build.VERSION.SDK_INT` cho biết API level của OS runtime; khác targetSdk và compileSdk. Một device API 35 có thể chạy app target 33; behavior là tổ hợp OS runtime/target, không phải chỉ một con số. Có cả differences theo OEM, Google Play services và System WebView.

### 3.5. Android `versionCode` và `versionName`

Đây là **version của app phát hành**, không là API level. `versionCode` giúp hệ thống/cửa hàng nhận diện bản cập nhật; `versionName` hiển thị cho người dùng. Không dùng `targetSdk` làm versionCode; không “rollback” APK với versionCode thấp hơn như thể app store luôn cho phép.

### 3.6. iOS deployment target

`IPHONEOS_DEPLOYMENT_TARGET` hoặc Minimum Deployments trong Xcode quy định phiên bản iOS tối thiểu mà app định hỗ trợ. Nó **không phải** phiên bản iOS SDK đang dùng để build, cũng không tự đồng nghĩa “chỉ chạy trên iPhone có iOS mới nhất”.

### 3.7. iOS Base SDK / Xcode / Swift language version

Xcode bundle chứa SDKs và toolchain; Xcode version ảnh hưởng trình biên dịch, linker, Swift language support và packaging. Swift **compiler version** khác **Swift language mode** được chọn cho target (ví dụ Swift 5 compatibility so với strict Swift 6 mode khi có). Nâng Xcode không nhất thiết buộc chuyển toàn bộ mã sang language mode mới trong cùng commit.

### 3.8. iOS “linked-on-or-after” behavior

Một số behavior iOS phụ thuộc **app được liên kết với SDK phiên bản nào**, ngoài OS runtime và deployment target. Vì vậy app build lại bằng Xcode mới có thể hoạt động khác trên cùng thiết bị, dù deployment target không đổi. Kiểm release notes và behavior changes tương ứng khi nâng Xcode/Base SDK.

### 3.9. Version của dependencies và plugins

AGP/Gradle/Kotlin/Compose compiler, AndroidX, Cocoapods/SPM packages, XCFrameworks, Flutter/Dart, React Native/Node là các phiên bản **có quan hệ** nhưng không thể nâng độc lập mọi lúc. Lockfile giúp build tái lập, còn compatibility notes giúp chọn tập version hợp lệ.

### 3.10. Một ví dụ phải phân biệt

~~~text
Android runtime device: API 35
Android compile SDK:   35
Android target SDK:    33
Android minimum SDK:   26
Application version:   1.8.0 (versionCode 1800)
~~~

Không kết luận “ứng dụng đã target API 35” chỉ vì chạy trên device 35 hoặc compileSdk 35. Tương tự iPhone chạy iOS 18 không nói app đã được link với iOS 18 SDK.

## 4. Kiểm kê đường cơ sở: biết chính xác đang chạy gì

### 4.1. Lập inventory theo ba lớp

**Toolchain:** máy build/CI, OS máy build, JDK, Gradle wrapper, Android Gradle Plugin, Kotlin compiler, Android SDK/Build Tools/NDK, Xcode, Swift, signing/provisioning. **Dependencies:** AndroidX, Compose/SwiftUI, SDK auth/maps/camera, HTTP/DB libraries, framework binary. **Runtime:** Android/iOS thiết bị thật, dữ liệu người dùng, quyền, feature flags, backend version và store-distributed build.

### 4.2. Có “declared” và “resolved” version

| Nguồn | Declared có thể thấy | Resolved/actual cần kiểm |
| --- | --- | --- |
| Gradle | Version catalog hoặc plugin DSL | Dependency resolution graph + wrapper/JDK chạy thật |
| Kotlin | Plugin version | Compiler trong build log/CI |
| Compose | BOM và compiler plugin config | Resolved libraries + compiler compatibility |
| Android SDK | compileSdk/targetSdk | Installed platforms/build tools, manifest/APK cuối |
| Swift | `SWIFT_VERSION` language mode | Xcode/Swift compiler invoked |
| SPM | Package requirement | `Package.resolved` và binary artifacts |
| CocoaPods | Podspec constraints | `Podfile.lock` |
| Xcode | Project settings | `xcodebuild -version` và selected developer directory |
| Store | Source build settings | Signed AAB/IPA actually distributed |

**Version trong README không phải bằng chứng** nếu CI đã dùng toolchain khác; một dependency được khai báo qua BOM có thể resolve khác với version mà người viết nhớ.

### 4.3. Android: nguồn sự thật

Kiểm (bằng công cụ đúng môi trường):

- `gradle/wrapper/gradle-wrapper.properties` cho Gradle distribution đã pin.
- Root/settings/plugin management hoặc version catalog cho AGP/Kotlin/plugins.
- `build.gradle.kts` của app cho `compileSdk`/`minSdk`/`targetSdk`, BuildConfig/feature flags khi cần.
- Toolchain Java/JDK (Gradle JVM khác với `sourceCompatibility`).
- `gradle dependencies`, dependency insight, lockfiles/verification metadata nếu đã dùng.
- Merged manifest và package/AAB cuối cho permissions, exported components và SDK metadata.

Không cần commit thông số máy cá nhân vào code; ghi environment manifest dùng cho reproducible builds.

### 4.4. iOS: nguồn sự thật

Kiểm:

- Selected Xcode/Command Line Tools version trên **CI runner**.
- `project.pbxproj` hoặc project generator settings cho deployment target, Swift language mode, build configurations.
- `Package.resolved`, `Podfile.lock`, XCFramework architectures và minimum OS.
- Signing team, capabilities, entitlements, provisioning profiles và build/export settings.
- App archive thực (bundle metadata, linked libraries) và TestFlight/App Store build number.

Swift compiler version không thể suy đúng chỉ từ deployment target; phải đọc Xcode toolchain thực.

### 4.5. Kiểm thiết bị và OS đang hoạt động trong production

Từ telemetry được phép và chính sách privacy, xem distribution: OS versions, device memory tiers, form factors, ABI, locales, app version adoption. Không tự chốt minSdk hoặc minimum iOS theo “đa số máy mới”; cần biết **mức ảnh hưởng với người dùng quan trọng, tính pháp lý/hỗ trợ và thiết bị công ty đang vận hành**.

### 4.6. Không chỉ kiểm dependency trực tiếp

SDK camera có thể kéo transitive Kotlin/AndroidX, thư viện native hoặc Android manifest entries; CocoaPods/SPM có transitive binaries. Đồ thị thật quan trọng hơn danh sách 10 dependency được import trong source.

### 4.7. Cố định snapshot baseline

~~~yaml
# Example only: upgrade-plan.yml shown for learning.
baseline:
  appVersion: "1.8.0"
  android:
    compileSdk: 34
    targetSdk: 33
    minSdk: 26
    gradleWrapper: "RECORD_ACTUAL"
    agpVersion: "RECORD_ACTUAL"
    kotlinPlugin: "RECORD_ACTUAL"
    jdk: "RECORD_ACTUAL"
  ios:
    deploymentTarget: "15.0"
    xcodeVersion: "RECORD_ACTUAL"
    swiftLanguageMode: "RECORD_ACTUAL"
  backend:
    apiContract: v1
  localDatabase:
    schema: 3
candidate:
  appVersion: "1.9.0"
  androidTargetSdk: 35
  localDatabaseSchema: 4
~~~

Những chuỗi `RECORD_ACTUAL` là placeholder cần điền bằng bằng chứng khi chạy thật, không phải version giả định được đánh là tương thích.

### 4.8. Biên bản “cái gì không đổi”

Để khẳng định tác động của nâng toolchain, ghi rõ backend, fixture, feature flags, dependencies và migration nào **không** đổi. Nếu cần thay chúng, chia mốc/ticket để biết bước nào gây regression.

## 5. Đồ thị tương thích, thứ tự giải quyết và nguồn kiểm chứng

### 5.1. Version không phải những con số tăng độc lập

Một tổ hợp phiên bản hợp lệ phải thỏa nhiều cạnh:

~~~mermaid
flowchart LR
    J["JDK"] --> G["Gradle wrapper"]
    G --> AGP["Android Gradle Plugin"]
    AGP --> ASDK["Android compileSdk/build tools"]
    AGP --> KP["Kotlin plugin"]
    KP --> CP["Compose compiler/plugin"]
    CP --> CL["Compose libraries"]
    X["macOS runner"] --> XC["Xcode"]
    XC --> S["Swift compiler & language mode"]
    XC --> IOS["iOS SDK + deployment target"]
    CL --> QA["Tests / release artifact"]
    IOS --> QA
~~~

Đồ thị là minh họa **những quan hệ cần kiểm**, không khẳng định mọi cặp version có quan hệ bắt buộc một chiều theo mọi bản phát hành. Lấy compatibility requirements **cụ thể** từ official release notes tại thời điểm quyết định.

### 5.2. Android: kiểm thứ tự bắt buộc theo constraints

Ví dụ nhóm muốn dùng Android SDK mới nhưng AGP hiện tại chưa hỗ trợ. Không sửa `compileSdk` rồi bỏ warning để “ép chạy”; xác minh **AGP tối thiểu được khuyến nghị, Gradle required version, JDK required version**, sau đó cập nhật môi trường build và wrappers. Một số trường hợp có thể tạm chạy với warning nhưng không phù hợp release policy nếu không được hỗ trợ/kiểm thử.

### 5.3. Kotlin và Compose phải kiểm compiler mode

Compose UI libraries, Compose BOM và Compose compiler không phải một trường version đồng nhất. Kotlin 2.x đã có Compose Compiler Gradle plugin theo tài liệu phù hợp; với Kotlin trước đó có bảng compiler extension compatibility. Đừng chỉ đổi Kotlin plugin rồi giữ cấu hình Compose compiler cũ vô điều kiện. Khi nâng cần đối chiếu với plugin/application target và kiểm UI semantics/runtime.

### 5.4. iOS: Xcode không chỉ đổi phiên Swift

Xcode có yêu cầu macOS/SDK/signing tools riêng. CI runner macOS quá cũ có thể không cài Xcode candidate. Swift compiler mới có thể thêm diagnostics dù deployment target vẫn 15.0; bật Strict Concurrency/Swift 6 mode là **một thay đổi ngữ nghĩa riêng** cần kế hoạch migration.

### 5.5. Swift Package/CocoaPods và binary frameworks

Một XCFramework có thể thiếu slice cần thiết cho simulator/device hoặc được build với interface không tương thích; một Swift Package nâng version có thể nâng minimum deployment target. Kiểm architectures, module stability, distribution conditions, symbols, licensing và API changes.

### 5.6. Không tự chế matrix từ release notes cũ

Các bảng tương thích như **AGP–Gradle, AGP–JDK, Kotlin–Compose compiler, Xcode–macOS, Xcode–iOS SDK, Gradle–Java** thay đổi. Kế hoạch phải lưu **link, ngày kiểm và version cụ thể**. Không hardcode trong bài một bảng được cho là “mới nhất năm 2026” nếu chưa xác minh.

### 5.7. “Constraint solver” trên giấy

~~~text
Goal: targetSdk increases to required level.
Constraints:
  CI supports JDK required by selected AGP.
  Gradle wrapper version compatible with AGP.
  Kotlin/Compose compiler combination supported.
  All app dependencies compile against selected SDK.
  SDK dependencies support chosen minSdk.
  Reproducible release build works on clean runner.

Choose smallest tested version set satisfying all constraints.
~~~

**Nhỏ nhất đủ điều kiện** thường dễ kiểm soát hơn “mọi thứ lên latest”. Tuy nhiên cần vá lỗ hổng quan trọng và đảm bảo nhà cung cấp vẫn hỗ trợ; không cố bám phiên quá cũ vì sợ thay đổi.

### 5.8. Checkpoint sau mỗi nhóm thay đổi

| Checkpoint | Thay đổi | Điều phải xanh |
| --- | --- | --- |
| C0 | Baseline pinned | Build/test/release reproducible |
| C1 | CI JDK/Gradle/AGP/Xcode image | Clean build, signing smoke |
| C2 | Kotlin/Swift compiler/library | Unit/lint/strict checks |
| C3 | compile SDK/Base SDK | API/manifest/build tests |
| C4 | target SDK/OS behavior | Runtime/device permission tests |
| C5 | DB/auth/SDK migration nếu cần | Upgrade-in-place + offline integrity |
| C6 | Candidate distribution | TestFlight/Play internal, staged rollout |

Đây là **thứ tự logic ví dụ**, không phải mọi dự án bắt buộc cùng thứ tự. Một số bước có phụ thuộc chéo phải nâng cùng nhau; khi đó giữ phạm vi tối thiểu và ghi rõ coupling.

## 6. Phân loại rủi ro, ưu tiên và quyết định phạm vi

### 6.1. Rủi ro là xác suất × hậu quả, không chỉ số file sửa

Một thay đổi một dòng `targetSdk` có thể làm quyền/foreground service khác đi, ảnh hưởng hàng nghìn users; một refactor 100 dòng test helper không thay runtime. Đặt mức độ ưu tiên theo **ảnh hưởng đến sản phẩm, dữ liệu và bảo mật**, không theo diff size.

### 6.2. Risk register mẫu

| ID | Nguy cơ | Xác suất/ảnh hưởng | Giảm thiểu |
| --- | --- | --- | --- |
| UPG-R01 | CI JDK không tương thích AGP | Medium / High | Build matrix trên clean runner |
| UPG-R02 | targetSdk đổi quyền notification | High / Medium | Permission states + UX tests |
| UPG-R03 | Camera SDK native thiếu ABI | Medium / High | ABI/device tests |
| UPG-R04 | Swift concurrency warnings thành errors | High / Medium | Migrate từng module, actor isolation |
| UPG-R05 | Room schema v4 xóa pending drafts | Medium / Critical | Migration fixture + process death tests |
| UPG-R06 | Old clients bị server v2 từ chối | Medium / Critical | Expand/contract API và compatibility contract |
| UPG-R07 | iOS entitlement/signing khác archive | Medium / High | TestFlight signed artifact verification |
| UPG-R08 | Cache/performance regression low-end | Medium / High | Baseline perf/energy guardrails |
| UPG-R09 | Token mất khi restore/Keychain policy đổi | Low / High | Reauth recovery và Keychain/Keystore device tests |
| UPG-R10 | Rollback binary không đảo ngược DB | High / Critical | Forward-compatible schema/migration strategy |

Các rating chỉ là giả định của case study; thực tế phải điều chỉnh từ telemetry, bug history, OS coverage và lịch phát hành.

### 6.3. Nhóm ưu tiên xử lý

1. **Blocking/legal/security:** deadline phân phối, lỗ hổng nghiêm trọng, certificate hết hạn, data loss.
2. **Compatibility:** app không chạy được trên OS/devices mục tiêu, background restrictions, missing permissions.
3. **Maintainability:** toolchain EOL, CI image, SDK vendor version.
4. **Optional improvements:** API ergonomics, performance tuning, code style.

Không trì hoãn security fixes quan trọng để chờ một “nâng cấp tổng thể hoàn hảo”, nhưng cũng đừng trộn unrelated feature redesign vào patch an ninh khẩn.

### 6.4. Technical debt budget

Ghi số lượng warnings deprecation, APIs sẽ bị loại, dependency support horizon và các module chưa đạt compiler mode mới. Dành thời gian xử lý theo **mốc tương lai** thay vì đợi đến khi app store từ chối binary.

### 6.5. Ma trận lợi ích–chi phí

| Hướng đi | Lợi ích | Chi phí | Phù hợp khi |
| --- | --- | --- | --- |
| Chỉ nâng bắt buộc | Phạm vi nhỏ, ship sớm | Nợ kỹ thuật còn lại | Deadline gần |
| Nâng toolchain + targeted SDK | Tập version khỏe mạnh | Test rộng hơn | Có đủ kiểm thử |
| Nâng major compiler mode | Safety/diagnostics mạnh | Refactor concurrency lớn | Có kế hoạch module-by-module |
| Đồng thời rewrite UI/native | Có thể hiện đại hóa mạnh | Khó cô lập regression | Dự án có ngân sách riêng, không ép chung |

### 6.6. Thiết lập cửa sổ nâng cấp

Lên lịch đủ thời gian cho: compatibility research, CI/toolchain provisioning, build failures, QA device labs, signing, store review, staged rollout và **buffer cho việc quay lại xử lý dữ liệu/behavior**. Không lấy riêng thời gian coding để hứa hoàn tất phát hành.

### 6.7. Owner và quyền ra quyết định

- Android owner: AGP/Kotlin/SDK/manifest/WorkManager.
- iOS owner: macOS/Xcode/Swift/deployment/signing.
- Data owner: schema/migrations/backup/offline.
- Backend owner: API/version compat/revocation.
- QA owner: matrix/testing/evidence.
- Release owner: store policy, rollout, stop/rollback.
- Security/privacy: dependency/permission/data-use reviews.

Một thay đổi phải có người **chịu trách nhiệm nghiệm thu**, không chỉ người mở pull request.

### 6.8. Gate không được thương lượng bằng cách xóa dữ liệu

**Critical guardrails:** không mất unsynced drafts, không lộ dữ liệu U7→U8, không gửi token plaintext, không duplicate charge/write, không bỏ toàn bộ permissions checks để “qua test”. Nếu fail, dừng phát hành hoặc đưa ra kế hoạch giảm thiểu được duyệt rõ ràng.

## 7. Android: nâng JDK, Gradle wrapper và Android Gradle Plugin

### 7.1. Mỗi thành phần làm gì?

- **JDK chạy Gradle:** môi trường Java dùng để chạy build daemon và plugins; khác Java source/target compatibility.
- **Gradle wrapper:** pin Gradle distribution cho toàn repo/CI, hạn chế phụ thuộc máy cá nhân.
- **Android Gradle Plugin (AGP):** tích hợp Gradle với Android build, packaging, testing, R8, SDK support.
- **Android SDK Build Tools/platform:** công cụ/Android API cho biên dịch, manifest và packaging.
- **Gradle build cache/configuration cache:** tối ưu build nhưng có thể làm hiện lỗi plugin không tương thích.

### 7.2. Cách chọn bộ phiên bản

**Không chọn version bằng cách đoán.** Quy trình:

1. Xác định `compileSdk` cần dùng từ yêu cầu nền tảng.
2. Xem AGP hỗ trợ SDK đó theo tài liệu Android.
3. Xem AGP yêu cầu **Gradle minimum và JDK runtime** nào.
4. Xem Gradle đó hỗ trợ JDK chạy build nào.
5. Xem Kotlin Gradle plugin/Compose/third-party Gradle plugins tương thích.
6. Khóa một tập phiên bản thử nghiệm; build trên clean CI.

Một warning “AGP has not been tested with compileSdk X” không phải giấy phép bỏ qua mọi regression; hãy dùng bộ toolchain chính thức tương thích khi có thể.

### 7.3. Pin Gradle wrapper và kiểm phân phối

Tệp `gradle/wrapper/gradle-wrapper.properties` chứa `distributionUrl`; Gradle wrapper scripts nên được commit theo chính sách repo. Nếu cập nhật wrapper, xác minh nguồn phân phối, checksums khi áp dụng và kiểm security practices; không tải script build từ URL không kiểm soát.

~~~properties
# Ví dụ cấu trúc; VERSION là giá trị chọn sau compatibility review.
distributionUrl=https\://services.gradle.org/distributions/gradle-VERSION-bin.zip
~~~

**Đoạn trên là minh họa, không phải tệp wrapper hợp lệ để chạy cho đến khi thay VERSION bằng release thật.** Không tự sửa/cấu hình wrapper ở bài học này.

### 7.4. Pin toolchain trong CI

Không chỉ thay `gradle-wrapper.properties` rồi để agent CI dùng JDK bất kỳ. Ghi JDK vendor/version, Gradle/AGP, Android SDK platforms/licenses và cache strategy. Khi CI runner image cập nhật tự động, build có thể thay dù code không đổi.

### 7.5. Build variant debug vs release

Release có R8/minification, signing, ProGuard rules, resource shrinking và native binary packaging khác debug. Vì vậy gate **release-like build** quan trọng. Một SDK reflection lỗi chỉ khi minified sẽ không được phát hiện bởi unit test debug.

### 7.6. Dependency conflict và resolution strategy

Nếu AGP nâng yêu cầu một version ASM/Kotlin/Gradle API mới nhưng plugin vendor cũ phụ thuộc API đã bị loại bỏ, đừng dùng `force` mọi version bừa bãi. Ưu tiên cập nhật plugin vendor, giải quyết dependency constraints minh bạch, ghi lý do nếu cần version pin tạm thời.

### 7.7. Kịch bản kiểm lỗi CI

~~~text
Given: Clean CI image with pinned JDK/SDK.
When: Build app with candidate AGP + Gradle wrapper.
Then:
  Gradle configuration succeeds.
  Debug and release variants assemble.
  Unit tests execute; APK/AAB metadata is correct.
  R8 mapping/native symbols artifacts are generated as expected.
  No credential is printed in CI logs.
~~~

### 7.8. Khi build fail

Phân loại: **Gradle daemon/JDK**, plugin application, dependency resolution, Android manifest merge, Kotlin compilation, R8/proguard, packaging/signing hoặc CI environment. Mỗi loại cần evidence khác. Không giải quyết bằng xóa mọi lint/strictness hoặc vô hiệu hóa signed builds.

## 8. Android: Kotlin, Compose, Java và chất lượng mã

### 8.1. Kotlin plugin khác phiên bản Kotlin language

Kotlin compiler/plugin có thể thay syntax, diagnostics, metadata và binary compatibility. Code sử dụng Kotlin language features mới chỉ được bật khi compiler/project hỗ trợ; không nâng plugin rồi mặc định mọi API runtime tồn tại trên Android minSdk.

### 8.2. Kotlin 2.x và Compose compiler plugin

Với Kotlin 2.x, tài liệu Compose compiler hướng dẫn plugin `org.jetbrains.kotlin.plugin.compose` tương ứng Kotlin plugin; các dự án cũ dùng Compose Compiler extension và bảng compatibility theo phiên Kotlin trước. Khi migrate:

- Xác định current Kotlin/Compose compiler path.
- Chọn tập plugin version đồng bộ theo tài liệu.
- Cập nhật compiler plugin config ở module Compose.
- Tránh khai báo song song cơ chế extension cũ nếu nó xung đột.
- Kiểm build, Compose runtime/UI tests và performance.

Không suy rằng Compose BOM cũng đồng thời khóa compiler plugin version.

### 8.3. BOM và dependencies

Compose BOM giúp đồng bộ **một nhóm Compose libraries**; không thay JDK/AGP/compiler matrix. Nếu dùng libraries outside BOM như Activity Compose, Navigation, Room/WorkManager, phải kiểm dependencies riêng.

### 8.4. Java source, bytecode và desugaring

`sourceCompatibility`/`targetCompatibility` và `jvmTarget` chỉ định yêu cầu compile/output; không đồng nghĩa Android runtime có mọi Java API của JDK đang chạy Gradle. Một số Java APIs cần **core library desugaring** hoặc API level guard. Nâng JDK build không tự biến Android API 26 thành Java runtime mới.

### 8.5. Compiler stricter checks

Một bản Kotlin mới có thể cảnh báo hoặc cấm code trước đây build được, ví dụ nullability, generics, reflection hay incremental compilation behaviors. Sửa tận gốc API usage khi có thể; nếu phải dùng flag migration tạm thời, ghi owner/deadline bỏ flag.

### 8.6. Compose recomposition và state

Nâng Compose có thể thay runtime/compiler optimizations; không quy mọi performance thay đổi cho Kotlin. Test:

- Screen state sau rotate/process recreation.
- Stable list item IDs, state restoration/navigation.
- Text input, IME, accessibility semantics.
- Scroll/jank, image loading.
- Lifecycle collection và cancellation.

Một màn không crash nhưng mất focus/accessibility labels vẫn là regression.

### 8.7. Coroutines và structured concurrency

Nâng kotlinx.coroutines/WorkManager có thể tác động scheduling, cancellation, exception handling hoặc test APIs. Kiểm `CancellationException` không bị nuốt, child jobs không mồ côi và task bền vẫn dùng WorkManager/outbox chứ không dựa vào một coroutine sống qua process death.

### 8.8. Thử nghiệm hai build bằng cùng fixture

Thay compiler có thể làm timing khác; benchmark release-like trên cùng device, cùng data và compilation profile state. Không kết luận Kotlin mới “nhanh hơn” chỉ từ một run debug.

### 8.9. Tránh biến migration thành refactor thiết kế UI

Nếu mục tiêu chỉ nâng compiler, không nên đồng thời chuyển cả XML sang Compose hoặc đổi toàn bộ navigation để “tận dụng cơ hội” khi deadline target SDK gần. Tách PRs/feature flags để giảm rủi ro.

## 9. Android: compileSdk, targetSdk và minSdk có kế hoạch riêng

### 9.1. Một cấu hình Kotlin DSL minh họa

~~~kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.fieldinspection"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.fieldinspection"
        minSdk = 26
        targetSdk = 35
        versionCode = 1900
        versionName = "1.9.0"
    }
}
~~~

Đây là **fragment cấu hình app**, không đủ một project có thể build độc lập. Các plugin versions phải được pin tương thích ở nơi quản lý Gradle; 35 chỉ là **candidate fixture**, không tuyên bố đây là mức đích mà cửa hàng yêu cầu hiện tại.

### 9.2. Chiến lược hai bước

Nếu toolchain cho phép, có thể:

1. **Nâng compile SDK trước**, giữ targetSdk ở mức hiện tại, xử lý lỗi build/deprecations.
2. **Nâng target SDK sau**, kiểm behavior changes/permissions và chính sách phát hành.

Cách này tách phần **API compile** khỏi phần **runtime policy**. Trong một số trường hợp AGP/SDK constraints hoặc deadline buộc nâng cùng lúc, vẫn cần hai checkpoint test trong branch.

### 9.3. Nếu buộc tăng minSdk

Trước khi tăng:

- Xem tỷ lệ người dùng và thiết bị doanh nghiệp dưới mức mới.
- Kiểm SDK mới có hỗ trợ minSdk hiện tại không; có giải pháp library/feature guard hay không.
- Thông báo/support kế hoạch phiên cuối cho OS cũ.
- Đảm bảo backend vẫn hỗ trợ bản app cũ trong khoảng thời gian hợp lý theo policy.
- Xem app store phân phối bản cuối tương thích với device cũ ra sao, không hứa tự động.

Không bắt mọi user nâng OS ngay chỉ vì developer muốn dùng syntax/API mới.

### 9.4. API availability guards

~~~kotlin
import android.os.Build

fun canUseNewerApi(): Boolean {
    return Build.VERSION.SDK_INT >= 33
}
~~~

Đây là **ví dụ minh họa kiểm OS API**, chưa gọi API cụ thể. Khi thêm API mới, phải kiểm **đúng mức giới thiệu API, permission/capability và behavior runtime**, dùng AndroidX compat khi phù hợp. API guard không giải quyết việc ứng dụng bị OS cấm hoạt động do targetSdk.

### 9.5. Device OS mới hơn target

OS mới có thay đổi áp dụng cho mọi apps, bên cạnh target-gated behaviors. Vì vậy chạy app target 33 trên device API 35 **không thay thế** test app target 35 trên cùng device. Ma trận cần cả runtime OS và target SDK.

### 9.6. Behavior changes theo target

Khi target level tăng, đọc **tài liệu behavior changes của từng phiên Android mà bạn đi qua**, không chỉ trang API mới nhất. Với jump 33→35, kiểm thay đổi ở các mức trung gian như 34 và 35; mỗi thay đổi chỉ có hiệu lực theo điều kiện riêng.

### 9.7. Những thay đổi cần chủ động kiểm

Ví dụ nhóm kiểm thử (không khẳng định mọi nhóm đều thay ở mỗi API):

- Notification runtime permission và channel behavior.
- Media/photo access và Photo Picker/partial access.
- Location precise/approximate và foreground/background permission.
- Foreground service types/permission/launch restrictions.
- Background task, alarms, receivers và app standby.
- PendingIntent mutability/implicit intents/exported components.
- Edge-to-edge/system bars, window insets, gesture navigation.
- Full-screen UI, font scale/nonlinear text scaling.
- Back navigation/predictive back behavior.
- WebView/security/network behavior.

### 9.8. Quyền từ chối là trạng thái hợp lệ

Đừng sửa crash sau targetSdk upgrade bằng cách giả permissions luôn granted. App phải hỗ trợ **denied, limited, revoked và one-time grants** nếu platform/API cung cấp. Kiểm camera/media/location flows riêng trên thiết bị OS mục tiêu.

### 9.9. Target API deadline là dữ liệu cần xác minh tại thời điểm lập kế hoạch

Google Play có yêu cầu target API khác nhau theo **app mới, bản cập nhật, app hiện hữu và form factor/policy**; có thời hạn và đôi khi extension. Ghi một dòng trong plan:

~~~text
Google Play policy reference:
  official_url: developer.android.com/google/play/requirements/target-sdk
  checked_on: <date>
  applicable_app_type: <update/new/existing/form_factor>
  required_target_level: <verified_level>
  deadline: <verified_date>
  owner: Release
~~~

Không hardcode một deadline đã cũ vào unit tests. **Có người chịu trách nhiệm xác nhận** trước mỗi release window.

## 10. Android: kiểm thay đổi hệ thống bằng ma trận khả năng

### 10.1. Một ma trận mẫu

| Scenario | Device API 33 | API 34 | API 35 | Điều phải xác nhận |
| --- | --- | --- | --- | --- |
| Notification denied | Test | Test | Test | Worker chạy nhưng UI không giả thông báo |
| Camera capture | Test | Test | Test | Quyền/lifecycle/file URI |
| Photo picker | Test | Test | Test | Chỉ đọc ảnh được chọn, URI lifecycle |
| Foreground sync | Test | Test | Test | Service type/constraints theo API |
| Offline local save | Test | Test | Test | Room + outbox commit |
| App relaunch | Test | Test | Test | Process death, permissions/restore |
| Edge-to-edge screen | Test | Test | Test | Insets, controls không bị che |
| Deep links/login | Test | Test | Test | Redirect, state/nonce, app links |

Đây là matrix **đề xuất**, không phải báo cáo PASS. Chỉ chạy những cells phù hợp minSdk/target và thiết bị có thật, ghi NotRun rõ ràng.

### 10.2. Compatibility framework là công cụ thí nghiệm

Android cung cấp khả năng bật/tắt một số compat changes để tìm behavior gây regression trong môi trường debug/được hỗ trợ. Dùng cho **cô lập nguyên nhân**, không phải chiến lược production để giữ mã sai vĩnh viễn.

### 10.3. Test camera và media trên thiết bị thật

Emulator có thể giúp giả event permission/lifecycle nhưng camera HAL, codec, GPU và vendor behavior không giống mọi máy. Sau target SDK/SDK camera update, test physical device với capture/resume, denied permission, ảnh lớn, EXIF, orientation và memory pressure.

### 10.4. Background schedule không bảo đảm từng giây

WorkManager là lớp tác vụ bền theo constraints, không phải timer bảo đảm chạy chính xác tại T+5 s. Nâng target SDK có thể thay quy định service/alarm; kiểm pending outbox backlog, completion under constraints và battery guardrail thay vì chỉ unit `delay()`.

### 10.5. Manifest cuối cùng mới quyết định packaging

SDK dependencies có thể thêm permissions, providers, services, receivers hoặc target-specific attributes vào merged manifest. Kiểm merged manifest **trên build candidate**, quyền SDK bên thứ ba và Google Play Data Safety declarations khi dữ liệu thu thập thay đổi.

### 10.6. OS rollback khác app rollback

Thường không thể “hạ Android OS máy người dùng” để chữa bug production. Tập trung vào app compatibility/feature flags, thử thiết bị lab đa OS, fallback APIs và backend mitigation.

## 11. Android: native/NDK, ABI và SDK bên thứ ba

### 11.1. Vì sao app thuần Kotlin vẫn có mã native?

Ứng dụng có thể phụ thuộc camera/media/ML, cryptography, database extensions, image codecs hoặc analytics SDK có thư viện `.so`. Nâng Android SDK, AGP hoặc plugin packaging có thể làm lỗi chỉ xuất hiện ở một ABI dù code Kotlin build bình thường.

### 11.2. Kiểm ABI đang đóng gói

| Thành phần | Kiểm tra |
| --- | --- |
| Device | `arm64-v8a`, `armeabi-v7a`, `x86_64` theo thiết bị mục tiêu |
| Native library | Có `.so` đúng ABI, không thiếu dependency |
| NDK/CMake | Version được pin và hỗ trợ toolchain/compile |
| Packaging | ABI splits, app bundles, native symbols |
| App runtime | `UnsatisfiedLinkError`, linkage, JNI correctness |
| Play/native requirements | Yêu cầu ABI/size/target theo chính sách hiện hành |

Không bật/dỡ ABI filter để build xanh nếu thao tác đó khiến một nhóm thiết bị được hỗ trợ không còn chạy ứng dụng.

### 11.3. Native build và symbols

Giữ debug symbols/artifacts theo build ID và ABI khi phát hành; R8 mapping chỉ giải obfuscation Java/Kotlin, **không thay native symbols**. Một native crash sau NDK upgrade cần backtrace có symbols đúng binary, không kết luận lỗi OS chỉ vì stack ở `libc.so`.

### 11.4. Vendor SDK có lịch nâng riêng

Đọc vendor release notes, minimum Android API, target SDK guidance, transitive dependencies và breaking changes. Khi SDK auth/camera/ads không còn hỗ trợ toolchain cũ, đưa thành một constraint có owner, không âm thầm tải bản mới tại build time không lock version.

### 11.5. Android dependency test theo 3 tầng

1. **Compilation/packaging:** build release, manifest merge, R8, ABI.
2. **Adapter integration:** contract, error codes, callbacks, lifecycle.
3. **Physical devices:** camera/GPS/BLE/NFC/codec/permissions/thermal.

Nếu SDK mới compile được nhưng callback đến hai lần sau resume, lớp test 1 không phát hiện; phải test lifecycle/idempotency.

### 11.6. Memory alignment và native platform changes

Một số yêu cầu về **page size/native library alignment** hoặc packaging có thể đổi theo Android versions/store policies. Khi app chứa `.so`, kiểm tài liệu NDK/AGP và yêu cầu phân phối tại ngày phát hành, test thiết bị hỗ trợ page size tương ứng. Không gắn con số cứng cho mọi phiên bản khi chưa xác minh.

### 11.7. Dependency attack surface

Nâng SDK để vá CVE cần xem provenance, checksum/signature, SBOM, license, permissions và dữ liệu mà SDK thu thập. Một version mới không tự ít quyền hơn; vendor có thể thêm Advertising ID, network destinations hoặc background services.

### 11.8. Khi SDK bị bỏ hỗ trợ

Các lựa chọn:

- Thay bằng SDK vendor được hỗ trợ.
- Giữ version đã pin một thời gian ngắn với risk acceptance có hạn.
- Viết adapter/fallback cho các tính năng cốt lõi.
- Bỏ tính năng nếu product chấp thuận.

Không “chữa” bằng cách cấp quyền broad/disable TLS/skip integrity checks.

## 12. iOS: macOS, Xcode, iOS SDK và signing

### 12.1. Bắt đầu từ yêu cầu cửa hàng và thiết bị

Apple có requirements về **Xcode/iOS SDK tối thiểu cho submission**, thay đổi theo từng thời điểm và loại app. Lập kế hoạch phải truy vấn **App Store Connect submission requirements chính thức**, ghi ngày xác minh/đối tượng áp dụng và deadline. Đừng coi iOS deployment target = required submission SDK; đây là hai thông số khác.

### 12.2. Xcode version yêu cầu macOS tương thích

Trước khi nâng Xcode:

1. Kiểm máy Mac/CI image có hỗ trợ macOS yêu cầu.
2. Kiểm Xcode, Command Line Tools, SDKs và simulator runtimes cần thiết.
3. Kiểm Swift compiler, Build Settings, signing/provisioning và Archive flow.
4. Kiểm SPM/CocoaPods/build scripts/codegen tool chạy được.
5. Lưu cách trở về toolchain cũ khi gặp blocker trong giai đoạn nghiên cứu (nếu chính sách/cửa hàng còn cho phép).

Không bỏ qua license agreements, toolchain setup và certificates chỉ vì Xcode mở project không báo lỗi.

### 12.3. Xcode được chọn trên máy build

Một máy Mac có thể cài nhiều Xcode; giá trị `xcode-select`/`DEVELOPER_DIR` quyết định bản nào được gọi trong automation. Lệnh kiểm tra dùng trong môi trường Mac (ví dụ, **không chạy trong lượt Worker này**):

~~~sh
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version
xcrun swift --version
~~~

Ghi output vào build provenance. Đừng ghi “đã dùng Xcode B” chỉ vì người lập kế hoạch đã cài B trong Applications, khi CI vẫn chọn Xcode A.

### 12.4. Archive/IPA là nguồn sự thật phân phối

Một build simulator `x86_64/arm64 simulator` không thay device archive cho iPhone. Cần Archive bằng configuration phù hợp, export IPA hoặc upload TestFlight theo policy; kiểm:

- Bundle ID/version/build number.
- Minimum OS và linked SDK.
- Entitlements đúng trong signed artifact.
- Provisioning/signing certificate.
- Embedded frameworks và architectures.
- App privacy declarations nếu liên quan.

### 12.5. Swift compiler nâng nhưng language mode có thể giữ

Một bản Xcode mới có Swift compiler mới; project có thể tiếp tục dùng Swift 5 language compatibility mode trong một giai đoạn, rồi bật stricter Swift 6 mode theo kế hoạch. **Không đồng nhất “dùng Xcode mới” với “toàn bộ code đã migrate sang Swift 6 concurrency semantics”.**

### 12.6. Phát hiện linked-on-or-after changes

Apple đôi khi thay behavior theo SDK app được link, dù deployment target cũ. Test cùng thiết bị iOS và cùng app data với archive A/B khi nâng Xcode để phát hiện changes về layout, privacy/permissions, UI lifecycle, networking hoặc background behavior.

### 12.7. App Store Connect và TestFlight

Quy trình:

1. Build/archive/signed artifact từ toolchain candidate.
2. Kiểm upload validation và metadata/privacy requirements.
3. Đưa TestFlight cho internal/external testers theo chính sách.
4. Kiểm crash symbolication với dSYM đúng archive/UUID.
5. Đánh giá release gates rồi submit review.

TestFlight PASS không bảo đảm App Review sẽ chấp thuận mọi chính sách; lưu buffer cho việc sửa và resubmit.

### 12.8. Certificate/provisioning và CI secrets

Chứng chỉ ký, provisioning profile, App Store Connect API key, private keys cần quản lý theo secret manager/quyền tối thiểu, không commit vào repository hoặc log. Nâng Xcode/CI images đôi khi làm ký thất bại dù Swift code không đổi; test export/archive sớm thay vì đến đêm phát hành.

### 12.9. Cân nhắc simulator runtime

Khi nâng Xcode, simulator runtimes cũ có thể không còn hoặc bị thay. Đừng loại bỏ kiểm thử minimum iOS chỉ vì simulator không được cài; dùng physical devices/CI device farm phù hợp hoặc ghi NotRun với kế hoạch bổ sung.

## 13. Swift language mode, SwiftUI và concurrency

### 13.1. Nâng compiler không phải thay cú pháp

Swift compiler mới có thể bổ sung diagnostics cho:

- Actor isolation và `@MainActor`.
- `Sendable` và mutable state vượt concurrency boundaries.
- Nonisolated protocol conformance.
- Task cancellation/structured concurrency.
- Data races do completion handlers trước đây không được kiểm đủ.
- SDK annotations/Objective-C bridging.

Không nên tắt toàn bộ warnings để giữ build xanh nếu đó là dấu hiệu access shared mutable state không an toàn.

### 13.2. Chiến lược “compatibility trước, strictness sau”

Nếu có deadline Xcode submission:

1. Nâng Xcode và build với language mode hiện có (nếu SDK cho phép).
2. Chạy unit/integration/physical device tests.
3. Đưa warnings mới vào backlog có owner.
4. Chuyển từng module sang stricter concurrency mode, thêm tests.
5. Bật compiler strictness trên phần còn lại khi đủ coverage.

Nó giúp cô lập lỗi **toolchain** khỏi lỗi **semantic migration**, nhưng không nên để warning nguy hiểm kéo dài vô hạn.

### 13.3. Ví dụ chẩn đoán data race

~~~swift
// Minh họa mã có nguy cơ, không nên copy vào production.
final class SessionCache {
    var activeAccount: String?
}

// Nhiều Task/threads ghi activeAccount không đồng bộ
// có thể gây race dù compiler mode cũ chưa chặn.
~~~

Một hướng tiếp cận:

~~~swift
actor SessionStore {
    private var activeAccount: String?

    func setActiveAccount(_ value: String?) {
        activeAccount = value
    }

    func snapshot() -> String? {
        activeAccount
    }
}
~~~

`actor` bảo vệ state bên trong actor nhưng **không tự giải quyết token đã bị logout/revoke**, callback đến muộn hoặc transaction DB/server. Cần session generation và test concurrency nghiệp vụ.

### 13.4. `@MainActor` cho UI state

Nếu ViewModel/Observable state được update từ background callback, compiler checks có thể phát hiện cross-actor updates. Cần chuyển cập nhật UI sang main actor, không dùng `Task.detached` và `@unchecked Sendable` tùy tiện để “lách” lỗi build.

### 13.5. SwiftUI lifecycle và state

Nâng SwiftUI/iOS SDK có thể thay view update timing hoặc navigation behavior. Test:

- App/scene background/foreground, deep link/callback login.
- State restoration sau process death.
- Navigation back/dismiss với unsaved drafts.
- Dynamic Type, VoiceOver, color scheme, iPad/multiwindow.
- Photo picker/camera/location permission.
- Form validation/locale/time zone.

### 13.6. SwiftData/Core Data library behavior

Nâng compiler/Xcode không bắt buộc tự nâng persistent model schema, nhưng code mới có thể thay model/serializers và trigger migration. Nếu dự án có SwiftData, kiểm availability ở iOS deployment target đã chọn và migration strategy; không sử dụng SwiftData API mới trên OS minimum không hỗ trợ.

### 13.7. Thư viện Objective-C và Swift packages

Khi Swift concurrency strictness tăng, third-party modules có thể thiếu `Sendable` annotations. Không sửa bằng một `@preconcurrency`/unchecked annotation toàn cục nếu chưa hiểu thread guarantees. Ghi SDK owner/version và tìm bản tương thích hoặc bọc boundary có kiểm chứng.

### 13.8. Binary frameworks

XCFramework được build bởi vendor có thể yêu cầu minimum OS/Swift ABI/module stability tương ứng. Test device archive, runtime loading và proper symbols; không gộp framework simulator slice và device slice sai cách để vượt validation.

### 13.9. Xcode analyzer và sanitizer

Thread/Address Sanitizer và Instruments có thể phát hiện rủi ro, nhưng support/overhead khác theo target và thiết bị. Dùng test builds theo khả năng, không kết luận “không còn race” chỉ vì sanitizer không báo trong một run.

### 13.10. Tách OS support khỏi language migration

Một module SwiftUI có thể cần API mới chỉ có trên iOS 17 nhưng app vẫn hỗ trợ iOS 15: dùng availability checks/fallback. Swift language mode mới **không tự tăng** deployment target; ngược lại compiler có thể hạn chế gọi API theo OS annotations.

## 14. iOS deployment target, privacy và linked SDK behavior

### 14.1. Nâng iOS minimum cần quyết định sản phẩm

Nếu candidate nâng `IPHONEOS_DEPLOYMENT_TARGET` từ 15 lên 17, người dùng iOS 15/16 có thể không cài bản mới. Trước quyết định cần:

- Telemetry OS distribution và tỷ trọng người dùng doanh nghiệp.
- Thiết bị không thể upgrade OS.
- Support timeline và security implications.
- Tính năng buộc dùng API mới/khả năng graceful fallback.
- Backend compatibility cho bản cũ vẫn được dùng.

Không nâng minimum chỉ để tránh một nhánh `if #available` nhỏ.

### 14.2. Swift API availability pattern

~~~swift
func showFeature() {
    if #available(iOS 17.0, *) {
        // Gọi API được đánh dấu available trên iOS 17+.
        // Thay bằng API thật sau khi review SDK docs.
    } else {
        // Fallback được kiểm trên minimum OS còn hỗ trợ.
    }
}
~~~

Đây là mẫu branch, **không tự chứng minh** chức năng có fallback; test cả nhánh bằng physical/simulator OS phù hợp.

### 14.3. Entitlements và capability

Một bản Xcode mới/SDK update có thể ảnh hưởng provisioning/capabilities: Push Notifications, Associated Domains, App Groups, Keychain Access Groups, Background Modes, HealthKit hoặc Sign in with Apple khi app dùng. Kiểm **signed binary entitlements** và TestFlight environment chứ không chỉ UI của Xcode project editor.

### 14.4. Privacy manifests và required reason APIs

App hoặc third-party SDK có thể cần **privacy manifest, required-reason API declarations và SDK signatures** theo chính sách Apple hiện hành. Việc nâng SDK vendor có thể thay loại dữ liệu thu/thư viện bắt buộc khai báo. Đối chiếu tài liệu Apple và store validation theo ngày phát hành; không copy manifest mẫu vô điều kiện.

### 14.5. Info.plist usage descriptions

Camera, photo library, microphone, location, Bluetooth hoặc motion cần usage description/capability đúng API. App có thể crash hoặc bị review từ chối nếu thiếu/mô tả sai nhu cầu. Test permission *granted/denied/limited/revoked*, không chỉ happy path.

### 14.6. Background tasks và notifications

Khi nâng SDK hoặc target behavior, kiểm BGTaskScheduler permitted identifiers, Background Modes, push environment và notification authorization. OS có quyền hoãn background work; app offline-first cần durable outbox và xử lý queue age, không hứa đồng bộ đúng một phút bất kể hệ thống.

### 14.7. Keychain/accessibility và reinstall

App build mới vẫn phải đọc được Keychain items theo chính sách hiện có. Nếu đổi service/account/access group, cần migration hoặc reauth flow. Item `ThisDeviceOnly` không tự chuyển sang iPhone mới; reboot trước first unlock có thể chưa đọc được. Không xóa drafts vì Keychain temporarily unavailable.

### 14.8. Linked-on-or-after smoke tests

Với **cùng iPhone/iOS và cùng account data**, so bản A archive với SDK cũ và B archive SDK mới. Nếu khác behavior, xem release notes iOS SDK, signing, API calls và app logic. Không quy toàn bộ khác biệt cho Swift language version khi đồng thời Xcode SDK thay.

### 14.9. Phạm vi thiết bị

iPhone/iPad khác kích thước màn, memory, camera, Pencil/keyboard, multitasking; nâng minimum OS có thể ảnh hưởng ít model nhưng thay nhiều behaviors. Chọn device matrix theo workload và business, không chỉ simulator flagship.

### 14.10. Submission SDK requirement không tự buộc tăng deployment target

Ví dụ một app build với Xcode/SDK mới để đáp ứng store có thể **vẫn giữ iOS minimum cũ** nếu API/framework/dependency cho phép. Quyết định tăng minimum là riêng, phải được phê duyệt bằng dữ liệu người dùng và test.

## 15. Ứng dụng đa nền tảng: thêm một tầng tương thích

### 15.1. Cross-platform không loại bỏ native toolchain

Flutter/React Native/Kotlin Multiplatform hoặc một framework khác có thể chia sẻ code, nhưng ứng dụng vẫn build qua **Android Gradle/SDK** và **Xcode/iOS SDK**. Khi store yêu cầu SDK mới, “framework đa nền tảng chưa hỗ trợ” là một blocker phải lập kế hoạch, không miễn tuân thủ policy.

### 15.2. Flutter và Dart

Kiểm phiên bản Flutter SDK channel/commit, Dart SDK, Android Gradle/AGP/Kotlin plugin support, Xcode/iOS support và pub dependencies. Các plugins như camera/location/notifications/file picker chứa mã native; có thể cần nâng plugin hoặc sửa platform project config.

### 15.3. React Native

Kiểm React Native/React versions, Node/package manager/lockfile, Hermes/new architecture requirements nếu dự án dùng, native modules, Gradle/AGP và Xcode. Nâng major React Native có thể kéo thay đổi native templates/build scripts; không chỉ chạy `npm update` rồi giả iOS/Android projects tự tương thích.

### 15.4. Kotlin Multiplatform

Kiểm Kotlin compiler/plugin, Gradle, Compose Multiplatform nếu có, iOS framework/XCFramework distribution, Swift interop, coroutines/SQLDelight/Ktor và toolchain macOS. Chia sẻ domain logic không làm mất nhu cầu kiểm native lifecycle, Keychain/Keystore và background scheduling.

### 15.5. Đồ thị phiên bản xuyên nền tảng

~~~mermaid
flowchart TD
    F["Cross-platform framework"] --> A["Android native build"]
    F --> I["iOS native build"]
    F --> P["Plugin / native bridge versions"]
    P --> A
    P --> I
    A --> AG["AGP / Kotlin / Android SDK"]
    I --> XC["Xcode / Swift / iOS SDK"]
    AG --> Q["Device tests"]
    XC --> Q
~~~

### 15.6. Plugin native thường là nút thắt

Một camera plugin có thể hỗ trợ Android target mới nhưng chưa cập nhật iOS privacy manifest; một auth plugin build được trên iOS nhưng chưa hỗ trợ Kotlin/AGP mới. Ghi trạng thái **per platform**, không xem “plugin version mới nhất” là chứng minh tương thích tất cả.

### 15.7. Chiến lược adapter và fallback

Giữ các API native sau interface rõ, có tests cho denied/unavailable/background/process death. Nếu framework chưa hỗ trợ một capability nền tảng mới, có thể viết platform adapter tạm có audit hoặc trì hoãn feature; **không bypass quyền OS**.

### 15.8. Khi nào không nên đổi công nghệ trong đợt nâng SDK?

Đổi từ native sang Flutter/React Native trong đúng kỳ phải nâng target SDK/Xcode là **migration kiến trúc** lớn, không phải chi phí tất yếu của việc nâng toolchain. Quyết định cross-platform cần phân tích đội ngũ, chi phí bảo trì, lifecycle, plugin support, perf và release ownership riêng.

## 16. Quản trị dependency, bảo mật và tính tái lập

### 16.1. Version lock là nền tảng của phép kiểm

Một build từ cùng commit nhưng tự resolve dependency theo `+`/latest/dynamic version có thể không giống bản đã test tuần trước. Lock versions và toolchain, ghi checksum/provenance khi phù hợp. Với binary SDKs, kiểm nguồn phân phối và artifact integrity.

### 16.2. Pin và update có chủ đích

| Ecosystem | Ví dụ quản lý | Cần làm |
| --- | --- | --- |
| Gradle | Version catalogs, dependency locking | Ghi plugin/dependency resolved |
| Kotlin/Compose | Plugin/BOM/compatibility notes | Kiểm compiler + libs |
| Swift Package Manager | `Package.resolved` | Diff packages, artifacts, minimum deployment |
| CocoaPods | `Podfile.lock` | Review pods, script phases và binary versions |
| JavaScript | `package-lock.json`/`yarn.lock`/`pnpm-lock.yaml` | Giữ Node/package manager đồng bộ |
| Flutter/Dart | `pubspec.lock`/Flutter SDK pin | Kiểm plugins native |

### 16.3. Dependency update nhỏ trước major nếu phù hợp

Một số library cho phép nâng patch/minor để vá lỗi trước khi xử lý major breaking changes. Nhưng **semantic versioning không bảo đảm mọi vendor tuân thủ**; đọc changelog, removed APIs, behavior changes và test adapters.

### 16.4. Software supply chain

Kiểm advisories/CVEs theo package/version, transitive dependencies, signatures/checksums, license và data collection. Một SDK có CVE không nhất thiết bị khai thác trong code path của app; đánh giá reachability/exposure và severity, nhưng không bỏ qua nếu token/privacy bị ảnh hưởng.

### 16.5. SBOM và truy vết

Lưu Software Bill of Materials khi pipeline hỗ trợ: component, version, source, license, hash và build ID. Mục tiêu là **biết chính xác binary production chứa gì** để phản ứng khi có security advisory; không phải xuất raw secrets/keys vào artifact.

### 16.6. Tránh dùng build script tùy tiện

Nâng Gradle/npm/CocoaPods có thể chạy plugins/scripts với quyền máy build. Kiểm scripts, review changes và permissions trên CI. Không đặt credentials signing trong environment được mọi dependency lifecycle script đọc nếu có thể tránh.

### 16.7. Nhóm dependencies theo mức rủi ro

- Critical: auth/security, payment, storage, database, networking.
- High: camera/location/background push, native binaries.
- Medium: UI/navigation/accessibility.
- Lower: development-only formatting/lint, với điều kiện không chạy code phát hành.

Đây chỉ là ưu tiên kiểm thử; một linter plugin vẫn có thể ảnh hưởng supply chain/CI nếu chạy mã không tin cậy.

### 16.8. License và vendor support

Một version mới có thể thay license, telemetry, server compatibility, mức OS tối thiểu hoặc pricing. Phê duyệt không chỉ bởi nhóm mobile; pháp lý/security/vendor management có thể là owner của gate tương ứng.

### 16.9. Xử lý deprecated API

Đọc replacement semantics chứ không chỉ đổi tên symbol. Ví dụ đổi một secure storage library deprecated sang provider khác có thể làm credentials không giải mã được sau update; cần migration/re-auth và backup rules, không xóa token bừa bãi.

### 16.10. Chặn drift giữa local và CI

Sử dụng wrapper/toolchain pin, build environment logs và clean build định kỳ. Nếu developer local build xanh nhưng CI không, kiểm selected JDK/Xcode/SDK, môi trường proxy, certificates, caches và lockfile trước khi sửa code nghiệp vụ.

## 17. Backend compatibility và hỗ trợ nhiều phiên bản app

### 17.1. App cũ không biến mất khi phát hành bản mới

Sau khi 1.9.0 lên cửa hàng, thiết bị offline hoặc chưa cập nhật vẫn chạy 1.8.0. Backend có thể tiếp tục nhận cả hai trong một thời gian, tùy support policy. Không deploy API v2 xóa field bắt buộc cho client v1 trước khi biết adoption/compatibility.

### 17.2. Expand–migrate–contract

Một chiến lược điển hình:

1. **Expand:** backend chấp nhận request/response cũ, bổ sung field/endpoint mới backward-compatible.
2. **Migrate:** app mới đọc/ghi theo contract mới; old apps vẫn hoạt động.
3. **Observe:** đo adoption, conflict/parse errors và server logs theo app version.
4. **Contract:** chỉ xóa contract cũ sau thời gian hỗ trợ, thông báo và gate rõ.

Không dùng trường `minSupportedAppVersion` để khóa toàn bộ người dùng tức thì nếu data migration chưa có recovery.

### 17.3. API schema/JSON

Nếu server thêm unknown fields, client cũ nên xử lý theo contract thay vì crash. Thay field required/rename/delete có thể phá cả app mới nếu serializer không được cập nhật. Test golden fixtures với missing/null/unknown fields và version negotiation.

### 17.4. Đồng bộ offline và server revisions

App U7 bản 1.8.0 có thể giữ 200 pending operations trong nhiều tuần. Khi nó kết nối sau backend upgrade, server phải xử lý format/idempotency/revision theo supported contract hoặc trả lỗi có recovery. Không coi dữ liệu chưa đồng bộ là “cũ nên bỏ”.

### 17.5. Một ví dụ contract tests

~~~json
{
  "operationId": "op-82",
  "inspectionId": "INSP-0204",
  "accountRef": "opaque-U7",
  "baseRevision": 7,
  "pressureKPa": 120,
  "clientSchemaVersion": 1
}
~~~

Fixture test phải đảm bảo backend mới hiểu request hợp lệ của client cũ hoặc trả error code có remediation, không vô tình ghi đè revision server 8 bằng revision 7.

### 17.6. Auth/session compatibility

Nếu nâng auth SDK hoặc đổi PKCE redirect/session cookie/refresh token rotation, phải có server/client contract version và recovery. **Không gửi refresh token qua logs, URLs, analytics** để debug upgrade. Test callback từ trình duyệt, deep links, offline logout và device reconnect.

### 17.7. Feature flags theo client capability

Server có thể bật features chỉ cho app version/API capabilities phù hợp, thay vì gửi payload mới mà client cũ không hiểu. Không dựa chỉ vào `versionName` string lexicographic để so phiên bản; dùng schema/capability negotiation có định nghĩa và test.

### 17.8. Bản app cũ không nhất thiết nhận bản cập nhật mới

Nếu tăng min OS, người dùng có thể tiếp tục dùng app version cuối tương thích nhưng backend policy và security cần xem xét. Có chính sách ngừng hỗ trợ, cảnh báo nâng OS và khả năng xuất/đồng bộ dữ liệu, không bỏ mặc bản nháp offline.

### 17.9. Điều kiện tắt API cũ

Ví dụ:

~~~text
Contract-v1 deprecation gate:
  Adoption of compatible clients >= agreed threshold.
  Remaining clients have documented fallback/recovery.
  No pending outbox migration blocker.
  Support has communicated end-of-support.
  Backend can detect and reject unsupported requests safely.
  Release owner signs off.
~~~

Không dùng chỉ một ngưỡng % để chứng minh người dùng còn lại không quan trọng; có thể họ là thiết bị hiện trường có critical business data.

## 18. Migration dữ liệu cục bộ: phần có thể không hoàn tác

### 18.1. Mã mới phải mở dữ liệu thật của mã cũ

Một `fresh install` với DB schema v4 sạch **không kiểm được** migration v3→v4, encryption key cũ hoặc pending outbox. Cần upgrade-in-place test có fixture được tạo theo đúng schema/behavior của bản đã phát hành.

### 18.2. Room/SQLite versioned migration

Giả sử schema v3 có bảng phiếu và `sync_status`. Bản v4 thêm `last_local_edit_at` không nullable:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_3_4 = object : Migration(3, 4) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE inspection " +
            "ADD COLUMN last_local_edit_at INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

Đây là ví dụ cho một **schema cụ thể giả định**; cần Room Entity/schema export tương ứng, migration registration và kiểm qua version Room thực. Không tự áp câu SQL nếu column đã có hoặc dùng type khác. `DEFAULT 0` phải có semantics domain được chấp nhận; nếu cần timestamp chính xác, phải backfill/validate thay vì coi 0 là giờ thực.

### 18.3. Test migration phải dùng dữ liệu legacy

~~~text
Given:
  DB schema=3 built with app 1.8.0.
  1000 inspection rows, 200 PENDING_SYNC outbox operations.
When:
  Install app 1.9.0 over 1.8.0, open DB schema=4.
Then:
  1000 rows preserved; 200 pending operations preserved;
  local revisions, account partition and attachments correct;
  new column default/backfill valid;
  app usable offline before server contact.
~~~

Đừng xóa DB để test PASS; đó là **test fresh install**, không phải migration.

### 18.4. Destructive migration nguy hiểm với offline-first

Các tùy chọn như `fallbackToDestructiveMigration` có thể **xóa dữ liệu cũ** nếu thiếu migration. Với Field Inspection có phiếu chưa sync, điều này không chấp nhận được trừ khi có chính sách phục hồi đặc biệt được phê duyệt. Không “fix” crash mở DB bằng cách xóa tất cả.

### 18.5. iOS SwiftData/Core Data

Nếu thay model schema hoặc store configuration, kiểm mapping/migration plan theo framework và OS minimum. SwiftData/Core Data migration có giới hạn/chiến lược khác Room; không giả cùng một SQL script áp cho cả hai. Test:

- App cũ tạo store, app mới mở và migrate.
- Relationships và unique constraints đúng.
- Models có optional/default theo semantics.
- Store không corrupt khi app interrupted.
- Outbox/pending local edits còn sau restart.

### 18.6. Migration không phải rollback

Sau khi bản 1.9.0 đã migrate DB từ v3 sang v4, cài lại binary 1.8.0 có thể **không hiểu schema v4**. Vì vậy “rollback” ứng dụng đơn thuần có thể mất dữ liệu. Thiết kế **forward-compatible schema**, khả năng downgrade được thẩm định hoặc **roll-forward hotfix**; không bao giờ hứa hạ build là đảo ngược mọi migration.

### 18.7. Expand–contract schema ở client

Một hướng giảm rủi ro:

1. Bản N thêm trường/column mới, vẫn đọc dữ liệu cũ.
2. Migrate/backfill có kiểm thử.
3. Bản N+1 chuyển reads/writes sang model mới.
4. Chỉ xóa field cũ khi chắc không còn path phụ thuộc.

Điều này có chi phí bảo trì tạm thời nhưng giảm nguy cơ mất dữ liệu khi rollout dần.

### 18.8. File attachments nằm ngoài DB

Một transaction Room không bao gồm filesystem. Nếu upgrade thay thư mục ảnh, codec hoặc content URI, cần chiến lược file copy/rename/reference update/recovery; test kill sau copy trước metadata commit. Không coi DB migration thành công là toàn bộ ảnh đã an toàn.

### 18.9. Kiểm dữ liệu sau migration

| Bất biến | Expected fixture |
| --- | --- |
| Rows | 1.000 |
| Pending outbox | 200 |
| INSP-0204 pressure | 120 kPa |
| INSP-0204 revision | 7 |
| Account U7 ownership | Không lẫn U8 |
| Attachment checksum | Giữ nguyên |
| Idempotency keys | Không trùng/mất |
| Local save after upgrade | Commit thành công |

### 18.10. Khi migration fail

Không xóa store và cho người dùng “đăng nhập lại” như thể data cloud đã chứa hết drafts. Chặn thao tác làm hỏng dữ liệu, ghi error code không chứa PII, hướng dẫn support/data recovery, dùng hotfix hoặc reversible migration **nếu đã được thiết kế và thử**.

## 19. Thông tin xác thực, permissions và privacy khi nâng phiên bản

### 19.1. Rủi ro ẩn sau việc thay SDK auth

Đổi từ một thư viện lưu token sang thư viện khác có thể thay `Keychain service/account`, Android Keystore alias, encryption envelope, key access policy, cookie jar hoặc redirect URL. App có thể build thành công nhưng sau upgrade người dùng bị logout hàng loạt, thậm chí mất quyền đọc dữ liệu local đã mã hóa. Ghi **mục nào đổi, mục nào giữ, cơ chế migration hoặc re-authentication**.

### 19.2. Android Keystore, iOS Keychain

Giữ secrets trong cơ chế bảo vệ nền tảng; nếu đổi kho lưu, không copy token plaintext vào `SharedPreferences`/`UserDefaults` để chuyển tiếp. Android restore ciphertext có thể không có key cũ; iOS `ThisDeviceOnly` không tự migrate sang máy mới. Test login/restart/logout, background access và account U7→U8.

### 19.3. Refresh token rotation

Nâng auth SDK có thể đổi cách refresh concurrent requests, timeout và retry. Nếu server đã rotate T1→T2 nhưng client crash trước khi lưu T2, cần recovery policy, không retry mù T1 vô hạn. Đảm bảo single-flight, session generation và server contract không bị phá.

### 19.4. Permissions mới từ SDK

SDK upgrade có thể thêm manifest permission hoặc Info.plist usage keys. Kiểm **merged manifest và signed iOS capabilities**, đối chiếu nhu cầu tính năng và nguyên tắc least privilege. Không giữ permission không cần thiết chỉ vì plugin tự khai báo.

### 19.5. Quyền bị từ chối là đầu vào test

Test Denied/Restricted/Revoked/Approximate/Limited theo API/platform hỗ trợ. Nâng targetSdk không cho phép app crash khi user không cấp camera/location hoặc giả luôn có notification permission.

### 19.6. Privacy declarations

Khi thay analytics/ads/maps/auth SDK, data collection và required-reason APIs có thể đổi. Đánh giá Google Play Data Safety, Apple App Privacy/Privacy Manifest và vendor SDK policy theo hiện trạng; **không copy metadata privacy của bản trước** mà không xác minh behavior.

### 19.7. TLS/network security

Nâng SDK HTTP có thể thay TLS versions, certificate handling, pinning, redirect behavior hoặc logging. Test servers/proxies được ủy quyền bằng synthetic accounts. Không tắt certificate verification để “qua CI”.

### 19.8. Key material trong CI

Khi Xcode/Gradle upgrades làm signing fail, đừng in provisioning secrets/certificates/private keys vào logs hoặc commit file ký. Dùng secret manager của CI, permission scoping và audit. Nếu secret bị lộ, rotate/revoke theo quy trình.

### 19.9. Account isolation phải giữ sau migration

Thử U7 logout/U8 login khi refresh response U7 về muộn, bảo đảm response/cached data U7 không được chấp nhận dưới U8. Một patch nhanh làm bỏ guard để fix compiler warning là **security regression**.

## 20. CI/CD: tái lập build và môi trường phân phối

### 20.1. Hai loại nguồn sự thật

**Source of truth cho cấu hình:** repo và lockfiles. **Source of truth cho thứ đã phân phối:** signed AAB/IPA, commit/build number, compiler/SDK metadata, mapping/dSYM/natives symbols, release track và rollout cohort. Nếu build xuất phát từ máy cá nhân khác CI, phải biết chính xác binary nào đã đưa lên store.

### 20.2. Quy trình kiểm bước đầu

~~~text
Provision pinned CI image and dependencies.
Verify tool versions (Gradle, JDK, Xcode, Swift, SDK).
Restore caches with keys tied to toolchain/lockfiles.
Build debug + release-like variants.
Run unit/lint/static/security checks.
Run integration/device tests according to matrix.
Check signing, bundle/manifest/entitlements/privacy data.
Archive artifacts (AAB/IPA, mappings, dSYM, SBOM).
Publish internal distribution / TestFlight.
Review release gates before production rollout.
~~~

### 20.3. Cache đôi khi che lỗi

Incremental compiler cache/Gradle build cache/DerivedData có thể chứa artifacts cũ; build local “xanh” sau upgrade nhưng clean runner fail. Cần ít nhất một **clean build** trong gate trước release; khi có lỗi cache, cô lập nguyên nhân và sửa pin/config, không mặc định xóa cache là root fix.

### 20.4. CI runners phải cùng môi trường quan trọng

Ví dụ matrix:

| Job | Toolchain | Mục đích |
| --- | --- | --- |
| Android C0 baseline | JDK/AGP/Gradle A | Bằng chứng bản hiện tại |
| Android C1 candidate | JDK/AGP/Gradle B | Build/release tests |
| iOS C0 baseline | macOS/Xcode A | So archive/test |
| iOS C1 candidate | macOS/Xcode B | Compiler/SDK/signing |
| Device CI | Physical Android/iPhone | Runtime/lifecycle/permissions |
| Security & dependency | Locked versions | Advisory/SBOM/secrets |

Không nhất thiết giữ toàn bộ toolchain cũ vô hạn; cần thời gian so A/B và artifact evidence hợp lý.

### 20.5. Mapping, dSYM và symbols

Crash reports phải được symbolicate với artifacts **đúng release binary**. Khi đổi AGP/R8/NDK hoặc Xcode/Swift, bản đồ symbol có thể đổi hoàn toàn. Lưu mapping theo `versionCode`/build ID, dSYM theo UUID, native symbols theo ABI/build ID và không commit secrets.

### 20.6. Test máy phân phối không chỉ ký thành công

Android Play internal testing track và iOS TestFlight phải được chạy trên **artifact gần/đúng production**, không chỉ debug app. Kiểm distribution entitlements, push environment, background modes, install/upgrade, app links và privacy disclosures.

### 20.7. Không ép store review bằng feature flags giả

Một bản app bật tính năng khi review xong nhưng che permissions/data collection trong lúc kiểm có thể vi phạm policy. Feature flags là công cụ rollout/mitigation hợp pháp, không được dùng để lách review hoặc che hành vi không khai báo.

### 20.8. Bảo vệ build pipeline

Ký, artifact repository và store credentials cần permission tối thiểu, audit trail và bảo vệ khỏi PR không tin cậy. Một dependency/plugin build script có thể thực thi code trên CI; supply-chain review là một phần của nâng toolchain.

### 20.9. Đọc version metadata từ artifact

Không tin duy nhất build.gradle/.xcodeproj vì flavor, CI injection và export có thể tạo khác biệt. Kiểm manifest/bundle metadata, signed entitlements và artifact hash như một release check.

### 20.10. CI xanh phải bao gồm tests đã chạy thật

Trạng thái **NOT_RUN/SKIPPED** không tương đương PASS. Nếu thiết bị iOS minimum không có trong lab, ghi rõ risk acceptance hoặc bổ sung test farm, không đặt tên job “all platforms verified” khi chỉ unit tests trên simulator.

## 21. Lập ma trận kiểm thử nhiều chiều nhưng đủ thực dụng

### 21.1. Các trục của ma trận

| Trục | Các nhóm nên xét |
| --- | --- |
| OS | Minimum supported, phổ biến, latest supported/beta khi thích hợp |
| Install path | Fresh install, upgrade-in-place, restore, reinstall |
| App build | Baseline, candidate, một bản cũ còn được hỗ trợ |
| Data | Empty, 1.000 records, 200 pending, corrupt/nullable legacy |
| Hardware | Low-memory, flagship, tablet/foldable/iPad, specific sensor |
| Network | Offline, slow, captive/packet loss, reconnect |
| Permissions | Granted, denied, revoked, limited/approximate |
| Lifecycle | Foreground, background, rotation, process death, reboot |
| Account | U7, logout, U8, pending callbacks |
| Build variant | Debug, release/minified, signed distribution |

Full Cartesian product có thể quá lớn. Chọn **risk-based combinations và pairwise coverage**, đồng thời bắt buộc test chuyên sâu cho data loss/security/OS behavior; không xem pairwise đủ để bắt mọi interaction bậc cao.

### 21.2. Ưu tiên đường có rủi ro cao

1. Existing user update có 200 pending → cold start/offline save.
2. Target SDK mới trên device OS mới → permission/service/edge-to-edge.
3. Xcode SDK mới trên iOS minimum → launch/auth/Keychain.
4. Release minified + SDK camera/native → ABI/camera.
5. Worker background + expired token → safe reauth/outbox.
6. U7 logout/U8 login với response U7 đến muộn → tenant safety.

### 21.3. Unit vs device tests

Unit có thể test JSON mapping, feature flags, version parsing, session generation, concurrency bằng fake clock. Integration DB test migration/transaction, SDK adapter test error contract. **Device test** mới xác nhận permission prompts, lifecycle, native hardware, backup/restore, signing và OS background behavior.

### 21.4. Dữ liệu fixture phải phản ánh legacy

Không tự tạo schema v3 bằng Entity mới version 4 rồi tuyên bố đã test migration. Cần fixture được xuất từ schema cũ, version/schema hash đúng, có pending drafts, relationships và file attachment cases.

### 21.5. Upgrade-in-place khác reinstall

Reinstall có thể xóa app DB/preferences và thay Keychain behavior; che bug migration. Ít nhất có:

- Fresh install B.
- A→B upgrade không xóa data.
- A→B upgrade với offline outbox + session.
- B process death/relaunch sau migration.
- B restore/device transfer nếu product hỗ trợ.

### 21.6. Beta OS có vai trò riêng

Kiểm OS beta cho chuẩn bị sớm là hữu ích; báo cáo kết quả chưa ổn định tách khỏi supported production OS. Không ship bug workaround cho beta chưa được xác nhận nếu làm regress stable users.

### 21.7. UI và accessibility

Test Dynamic Type/font scale, VoiceOver/TalkBack, edge-to-edge insets, RTL/locale nếu hỗ trợ, keyboard/IME, tablet/foldable layout và navigation back. Nâng compiler/SDK không đảm bảo semantics UI giữ nguyên.

### 21.8. Những điều test không chứng minh

Một run trên emulator Android API 35 không chứng minh NFC/BLE/camera physical; một simulator iOS không chứng minh BGTask timing, hardware biometric hay mọi entitlement distributions. Ghi **giới hạn tier và thiết bị** trong report.

### 21.9. Không dùng production user data làm fixture

Tạo 1.000 synthetic rows, attachment checksums và tokens giả. Nếu test migration trên dữ liệu thật cần quy trình được ủy quyền, ẩn danh, giới hạn quyền và thời gian giữ; không đẩy raw DB hay screenshot chứa vị trí cá nhân lên CI artifact.

### 21.10. Áp dụng mức test theo rủi ro

| Tác động | Mức kiểm chứng tối thiểu |
| --- | --- |
| Format/lint only | Unit/build/lint |
| Toolchain change | Clean release build + smoke |
| Target SDK change | Device OS/permissions/background matrix |
| Swift language mode change | Compiler + actor/concurrency runtime tests |
| DB schema change | Migration/upgrade-in-place/process death |
| Auth SDK/Keychain change | Device/secure-storage/logout/backend |
| New native SDK | ABI/R8/symbols + physical hardware |
| Store/signing change | Signed archive/TestFlight/Play track |

## 22. Giữ hiệu năng và tài nguyên trong suốt đợt nâng

### 22.1. Toolchain mới không tự tăng hoặc giảm hiệu năng

Compiler/OS/framework updates có thể làm startup, layout, image decode, memory hoặc binary size khác. Không đưa ra khẳng định “nâng Kotlin/Swift lên version mới giúp nhanh hơn 20%” khi chưa đo **cùng kịch bản và điều kiện**.

### 22.2. Gắn metric với workload thật

Field Inspection:

~~~text
S01: Cold start -> 1000 inspections visible/usable.
S02: Scroll 30 rows with fixed thumbnail fixture.
S03: Open INSP-0204 with image preview.
S04: Save local draft with DB + outbox committed.
S05: Reconnect and reconcile 200 pending commands.
~~~

Mỗi scenario có start/end markers, data/permissions/cache/network cố định, repeated runs và correctness guardrails.

### 22.3. Android Macrobenchmark và Perfetto

StartupTimingMetric/FrameTimingMetric trên release-like build, same compilation/Baseline Profile state, cùng physical device và screen refresh. Perfetto/Profiler giúp tìm hotspots; **emulator debug không đủ bằng chứng release performance**.

### 22.4. iOS XCTest và Instruments

XCTApplicationLaunchMetric, XCTClockMetric, Instruments Time Profiler/Allocations/Energy theo tool/OS hiện hành. Không so trực tiếp Android TTID với iOS responsive launch metric nếu endpoints khác. Dùng user-level readiness có cùng nghĩa khi cần cross-platform comparison.

### 22.5. Guardrails khi so trước/sau

| Metric | Điều kiện nghiệm thu |
| --- | --- |
| Startup median/p90 | Không tăng ngoài budget agreed |
| Scroll p90 frame duration | Không tăng tail rõ rệt |
| Peak/retained memory | Không OOM low-end, không leak |
| Local save latency | Không báo saved trước durable commit |
| Outbox backlog age | Không vượt SLO nghiệp vụ |
| Battery/network | So cùng completed work và điều kiện |
| Data integrity | Vẫn 1.000 rows/200 pending |

### 22.6. Nhiệt độ, cache, AOT/JIT

Chạy A trước, B sau liên tục có thể làm máy nóng dần; cân bằng thứ tự ABBA/BAAB hoặc paired blocks, nghỉ giữa sessions. Giữ cache/warmup/compiler profile state tương đương, đừng chọn một số đẹp nhất.

### 22.7. Hiệu năng khác correctness

Một query Room v4 trả 800 hàng nhanh hơn 1.000 hàng không phải tối ưu nếu 200 pending bị lọc sai. Một worker “hoàn thành” 180/200 operations sau nâng WorkManager không thể được xem nhanh hơn khi 20 errors bị bỏ qua.

### 22.8. Theo dõi field

Sau rollout, phân tầng metrics theo app build, OS, device class, locale và feature flags. Phân biệt absolute event count với crash/ANR/user-perceived slow rate có denominator nhất quán; rollout 5% không so raw crashes với 95% users.

## 23. Phát hành có kiểm soát và rollback thực tế

### 23.1. Rollback không giống nhau trên Android và iOS

**Phân phối binary:** cửa hàng thường kiểm version/build numbers và không hỗ trợ tùy tiện đưa mọi thiết bị trở lại build thấp hơn; process review, phased rollout/halt và app update constraints khác nhau. **Thay đổi server/feature flag:** có thể tắt chức năng theo cohort nhanh hơn, nhưng chỉ nếu client được thiết kế cho phép. **Migration dữ liệu:** có thể không rollback được khi schema đã đổi. Vì vậy kế hoạch cần **mitigation và roll-forward hotfix** chứ không chỉ ghi “revert commit”.

### 23.2. Rollout từng vòng

~~~text
Phase 0: Internal CI / developer smoke / device lab.
Phase 1: Internal distribution + TestFlight / Play testing.
Phase 2: Limited cohort canary, close monitoring.
Phase 3: Gradual rollout based on guards and denominators.
Phase 4: Wider availability and follow-up stability review.

At every phase:
  decide CONTINUE / PAUSE / MITIGATE / ROLL-FORWARD.
~~~

Các tính năng staged rollout của App Store/Google Play và khả năng halt/pause thay đổi theo loại release track/chính sách; kiểm chính thức trước khi lên lịch. Không hứa sẽ “hạ phiên bản ngay cho mọi người dùng” sau khi họ đã cập nhật.

### 23.3. Kill switch chỉ hiệu quả với code đã hỗ trợ

Nếu một camera SDK mới có vấn đề, flag có thể tắt chế độ chụp nâng cao và dùng picker fallback. Nhưng nếu binary crash **trước khi tải remote config**, kill switch không kịp; cần startup-safe defaults/last known config và khả năng hotfix.

### 23.4. “Rollback-safe” là thuộc tính phải thiết kế

| Thành phần | Trường hợp có thể phục hồi | Giới hạn |
| --- | --- | --- |
| UI feature flag | Tắt tính năng mới nếu có fallback | Không thay code đã crash trước config |
| Backend API expand | Old/new app cùng dùng v1/v2 | Contract bị xóa sớm sẽ phá old app |
| Room schema v4 | Bản mới biết đọc dữ liệu v3 | Binary cũ có thể không mở được v4 |
| Token storage migration | V1 vẫn đọc khi migration chưa commit | Xóa v1/rotate server không thể tự đảo ngược |
| Signing/entitlement | Submit hotfix signed đúng | Cần review/distribution, không tức thì |

### 23.5. Go/No-Go có điều kiện rõ

**No-Go ngay:** data loss, security exposure, token plaintext, cross-account leak, critical crash/ANR, server compatibility break, signing/store validation blocker. Các performance regressions có thể đặt budget/conditional approval nhưng phải minh bạch và có owner.

### 23.6. Quan sát theo cohort, không chỉ top-line

Ví dụ B phát hành 5% và A còn 95%:

~~~text
App A: 9500 daily active devices, 95 user-perceived ANRs.
App B:  500 daily active devices, 10 user-perceived ANRs.
Rates (synthetic):
  A = 95/9500 = 1.0%
  B = 10/500   = 2.0%
~~~

Raw count 10 nhỏ hơn 95 nhưng B có rate cao gấp đôi trong fixture. Chưa đủ kết luận causal vì mix devices/OS khác, nhưng là **tín hiệu cần điều tra và có thể pause**.

### 23.7. Monitor upgrade failures

Track upgrade-in-place failures, DB migration exceptions, auth re-login spikes, foreground service exceptions, camera errors, notification delivery, pending outbox age và app crash-free sessions. Gắn app build/OS/device để phân biệt vendor/OS-specific issues và data regressions.

### 23.8. Hỗ trợ người dùng ở OS cũ

Nếu tăng minimum OS, duy trì kế hoạch support cho bản tương thích cũ, thông báo lộ trình và hướng dẫn backup/sync trước khi không còn được cập nhật. Thiết bị bị bỏ lại có thể vẫn có dữ liệu offline; không ép người dùng uninstall khi chưa có dữ liệu được chuyển an toàn.

### 23.9. Roll-forward khi DB đã thay

Nếu B migration sang v4 nhưng crash, một hotfix 1.9.1 đọc được v4 và sửa lỗi thường an toàn hơn cố cài lại 1.8.0 không biết v4. Việc có thể roll-forward phụ thuộc khả năng tạo/kiểm/phát bản vá nhanh và giữ binary recovery path.

### 23.10. Incident review sau nâng cấp

Ghi: phiên nào, time window nào, người dùng nào bị ảnh hưởng (không lộ PII), căn nguyên và counterfactual test nào đáng lẽ phát hiện. Đưa regression test vào suite, cải thiện runbook; không chỉ revert rồi đóng issue.

## 24. Lịch trình, phụ thuộc và người chịu trách nhiệm

### 24.1. Mẫu lịch theo mốc, không hứa thời gian cố định

| Mốc | Deliverable | Owner | Điều kiện chuyển mốc |
| --- | --- | --- | --- |
| M0 — Discovery | Inventory + requirements/date check | Tech lead/release | Đủ baseline, impact |
| M1 — Compatibility | Valid version set + risk register | Android/iOS leads | Clean toolchain selection |
| M2 — Build | CI candidate debug/release/archive | Build owners | Signing, warnings triage |
| M3 — Runtime | Device/OS permissions/lifecycle tests | QA/platform | Critical paths pass |
| M4 — Data | v3→v4 migration + outbox recovery | Data/backend | 1.000/200 preserved |
| M5 — Perf/security | Benchmarks, secrets/SBOM | Perf/security | Budgets/gates |
| M6 — Distribution | TestFlight/Play internal | Release | Signed artifacts verified |
| M7 — Canary | Cohort monitoring, pause criteria | Release/ops | No critical regression |
| M8 — Closeout | Docs/adoption/issues | All owners | Handoff complete |

Từng mốc là **kết quả có thể nghiệm thu**, không phải “đã làm việc 3 ngày”. Thời lượng thực cần ước tính từ project/thiết bị/nhân lực và độ lớn thay đổi, không tự cho một lịch cố định của bài học thành cam kết.

### 24.2. Chia nhánh và pull requests

Ví dụ:

~~~text
PR-01 pin CI JDK/Gradle/Xcode environment
PR-02 AGP + Gradle upgrade (no targetSdk change)
PR-03 Kotlin + Compose compiler compatibility
PR-04 compileSdk upgrade, fix compilation
PR-05 targetSdk upgrade + behavior fixes
PR-06 local DB schema migration v3 -> v4
PR-07 iOS Xcode/Swift compiler upgrade
PR-08 iOS runtime/entitlement/SDK compatibility fixes
PR-09 regression/device matrix + release runbook
~~~

Phụ thuộc thực tế có thể buộc một vài PR cùng merge; điều quan trọng là **checkpoint và diff có thể review**, không áp đặt thứ tự cứng.

### 24.3. RACI mẫu

| Công việc | Android | iOS | Backend/data | QA | Release/security |
| --- | --- | --- | --- | --- | --- |
| Chọn AGP/Gradle/Kotlin | R/A | I | I | C | C |
| Chọn Xcode/Swift SDK | I | R/A | I | C | C |
| DB migration, outbox | R | R | A | C | C |
| API compatibility | C | C | R/A | C | I |
| Device matrix | C | C | C | R/A | C |
| Store policy/deadlines | C | C | I | I | R/A |
| Go/No-Go | C | C | C | C | R/A |

R=Responsible, A=Accountable, C=Consulted, I=Informed. Điều chỉnh theo cấu trúc nhóm; mỗi gate có một người accountable tránh quyết định bị bỏ trống.

### 24.4. Đầu vào cần từ product/support

- Danh sách OS/devices bắt buộc hỗ trợ.
- Tỷ lệ người dùng offline dài ngày và thiết bị doanh nghiệp khó update.
- SLA cho login/notifications/sync.
- Deadline liên quan khách hàng/cửa hàng.
- Quy trình truyền thông khi buộc user re-login hoặc nâng OS.
- Chấp nhận downtime/feature degradation ở mức nào.

### 24.5. Không gộp mọi cải thiện vào một release khẩn

Việc modernize toàn app, viết lại navigation hoặc thay backend auth giao thức có thể có giá trị nhưng nên tách khỏi đợt nâng bắt buộc ngắn hạn nếu không tạo điều kiện cho test/rollback. **Scope control là một biện pháp bảo đảm chất lượng**, không phải bỏ qua kỹ thuật.

### 24.6. Chính sách cho dependency bị chặn

Nếu SDK vendor chưa hỗ trợ Xcode mới/target API mới:

1. Xác minh issue theo reproducible minimal sample.
2. Làm việc với vendor hoặc chọn bản fix/alternative.
3. Đánh giá feature fallback/migration.
4. Cập nhật risk register và deadline.
5. Quyết định hold/release partial theo store policy, không giả mọi blocker có thể workaround.

### 24.7. Trạng thái phải rõ nghĩa

~~~text
NOT_STARTED: Chưa bắt đầu.
IN_PROGRESS: Có owner, có công việc đang làm.
BLOCKED: Thiếu SDK/vendor/tool/dependency/evidence.
READY_FOR_QA: Build đủ điều kiện chuyển test.
VERIFIED: Test đạt ở đúng phạm vi/tier.
RELEASED: Artifact đã phát hành ở track/cohort nêu rõ.
ROLLED_BACK/MITIGATED: Nêu chính xác hành động và giới hạn.
~~~

Không ghi VERIFIED khi unit xanh nhưng device/upgrade tests còn NOT_RUN.

### 24.8. Điều kiện chuyển từ “hoàn tất kỹ thuật” sang “phát hành”

Checklist commit/build xanh chỉ là mốc trung gian. Release cần sign-off migration/security/device, store validation, release artifacts, support communication và post-rollout monitoring. Việc hoàn tất nội dung bài Markdown này cũng **không có nghĩa** bất kỳ dự án mobile nào đã thực hiện những bước đó.

## 25. Mười hai tình huống nâng cấp thường gặp

### 25.1. Case A — AGP nâng nhưng Gradle JVM cũ

**Triệu chứng:** Build fail ngay khi load Gradle plugin, không liên quan code nghiệp vụ. **Giả thuyết:** AGP yêu cầu JDK/Gradle khác CI image. **Đối chứng:** cùng source, chọn JDK/Gradle theo official compatibility table và clean runner. **Hành động:** pin toolchain, ghi provenance; không “fix” bằng sửa Room queries.

### 25.2. Case B — Kotlin nâng, Compose compiler mismatch

**Triệu chứng:** Error liên quan compiler plugin hoặc Compose IR, debug Compose không build. **Đối chứng:** đối chiếu Kotlin/Compose compiler version chính thức, thay một nhóm plugin compatible, giữ Compose library/fixture nếu có thể. **Hành động:** cập nhật plugin config, build UI tests; không tắt Compose checks hoặc xóa UI.

### 25.3. Case C — compile SDK tăng, target không đổi

**Triệu chứng:** App build với SDK mới nhưng không hiển thị permission prompt/behavior như kỳ vọng của target mới. **Giải thích:** compileSdk khác targetSdk; compiler biết API mới không nghĩa target behavior được bật. **Test:** inspect merged manifest, runtime OS/target matrix, rồi có mốc target update riêng.

### 25.4. Case D — target SDK nâng và background sync fail

**Triệu chứng:** WorkManager/outbox tồn tại, nhưng app không thực hiện foreground service/broadcast path như cũ. **Điều tra:** OS/target behavior, service type, permissions, quotas và constraints. **Fix:** scheduling đúng supported APIs, fallback/retry; không giữ CPU sống bằng service trái chính sách.

### 25.5. Case E — Room v3→v4 xóa bản nháp

**Triệu chứng:** Fresh install 1.9.0 PASS nhưng update 1.8.0→1.9.0 mất 200 pending. **Nguyên nhân ứng viên:** destructive migration hoặc query lọc sai. **Test:** raw DB, schema hash, migration test với v3 fixture; data counts/invariants. **No-Go** cho tới khi không mất data.

### 25.6. Case F — Xcode mới, Swift 6 diagnostics

**Triệu chứng:** Code cũ có warnings/data races khi bật stricter language mode. **Chiến lược:** thử Xcode mới với compatibility mode, rồi tách migration actor/Sendable theo module. **Test:** UI state, async callbacks, cancellation, race regression; không rải `@unchecked Sendable` vô điều kiện.

### 25.7. Case G — iOS deployment target tăng ngoài chủ đích

**Triệu chứng:** Người dùng iOS 15 không nhận update; CI không build simulator cũ. **Điều tra:** `IPHONEOS_DEPLOYMENT_TARGET` thay do project/third-party library, phân phối. **Quyết định:** cân nhắc dependency alternative/fallback, impact OS coverage và hỗ trợ bản cũ. Không coi “Xcode mới yêu cầu iOS mới” là mặc định đúng cho mọi app.

### 25.8. Case H — TestFlight thất bại Push/Keychain

**Triệu chứng:** Debug works, signed distribution fail login callbacks/push. **Điều tra:** entitlements, App Groups, Keychain groups, APNs sandbox/production, associated domains, provisioning và actual signed binary. **Fix:** signing/capabilities đúng, test trên TestFlight, không disable auth guards.

### 25.9. Case I — SDK camera mới thiếu native ABI

**Triệu chứng:** Kotlin build thành công nhưng một số máy crash `UnsatisfiedLinkError`. **Điều tra:** APK/AAB ABI splits, vendor `.so`, NDK packaging, device ABI. **Fix:** vendor artifact/fallback phù hợp, verify physical devices. Không chặn cả thiết bị bằng model blacklist nếu chưa có bằng chứng.

### 25.10. Case J — Backend v2 phá app 1.8.0

**Triệu chứng:** App mới PASS, app cũ còn offline khi reconnect nhận 400 vì server xóa field. **Fix:** expand/contract API, schema version, version-aware serializer và support window; test 1.8.0 với server candidate trước backend deploy.

### 25.11. Case K — App rollback sau DB migration

**Triệu chứng:** Người dùng đã mở DB v4 bằng 1.9.0, cố cài 1.8.0 rồi crash do schema v3. **Giải pháp:** không giả binary downgrade, thiết kế hotfix 1.9.1/backward-compatible migration theo policy, kiểm test downgrade nếu sản phẩm hứa hỗ trợ.

### 25.12. Case L — Canary trông tốt do tỷ lệ rollout nhỏ

**Triệu chứng:** B 500 devices có 10 ANR; A 9500 có 95 ANR. Raw count B nhỏ nên nhóm nói “tốt hơn”. **Tính:** B 2%, A 1% trong fixture; cần matched cohorts, confidence và stop rule. Không mở rollout chỉ vì absolute events ít.

## 26. Ma trận 80 ca kiểm thử kế hoạch nâng cấp

Các mục **UPG-01 đến UPG-80** là **test specifications**, không phải kết quả đã chạy. Khi áp dụng cần điền `app build, commit, SDK/toolchain versions, OS/thiết bị, fixture hash, precondition, steps, actual evidence, PASS/FAIL/BLOCKED/NOT_RUN`. Các ca với thiết bị thật và store không được ghi PASS chỉ bằng unit test.

### 26.1. Inventory, phạm vi và compatibility (UPG-01 đến UPG-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-01 | Bắt đầu nâng không có baseline | Có inventory toolchain/dependencies/OS và artifacts |
| UPG-02 | Android local JDK khác CI | Chênh lệch bị phát hiện/pin |
| UPG-03 | Gradle wrapper khai version A, CI tự dùng B | CI chọn wrapper/pin đúng |
| UPG-04 | Compose BOM version được coi là compiler version | Phân biệt và kiểm compatibility |
| UPG-05 | Xcode mới được cài nhưng CI select bản cũ | Ghi selected Xcode thực |
| UPG-06 | iOS deployment target bị nhầm Base SDK | Kế hoạch ghi riêng hai giá trị |
| UPG-07 | App chạy Android API 35 nhưng target 33 | Không tuyên bố target 35 |
| UPG-08 | Vendor SDK kéo transitive dependency mới | Resolved graph được ghi/đánh giá |
| UPG-09 | App store submission deadline chưa xác minh | Chặn kết luận, kiểm official date |
| UPG-10 | Có user OS thấp hơn proposed min | Impact analysis và support plan |
| UPG-11 | Nâng cùng lúc UI rewrite và targetSdk | Ghi coupled risk hoặc tách PRs |
| UPG-12 | Cập nhật toolchain theo “latest” | Chọn tested compatible set, không phỏng đoán |

### 26.2. Android build tools và compiler (UPG-13 đến UPG-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-13 | Nâng AGP nhưng JDK quá cũ | Fail sớm có diagnosis; pin JDK đúng |
| UPG-14 | Nâng Gradle wrapper | Clean build và integrity của distribution |
| UPG-15 | AGP mới yêu cầu Gradle range khác | Compatibility check dựa release notes |
| UPG-16 | Kotlin plugin mới/Compose compiler cũ | Build/plugin config được sửa đúng |
| UPG-17 | Bản Kotlin mới thêm warnings | Warnings phân loại/owner, không suppress bừa |
| UPG-18 | Compose preview/UI build được | Lifecycle/semantics UI runtime tests còn PASS |
| UPG-19 | Release R8 fail reflection | Keep rules/SDK compat được sửa, không tắt hết |
| UPG-20 | Java API yêu cầu desugaring | API/minSdk behavior được kiểm |
| UPG-21 | `compileSdk` tăng, `targetSdk` giữ | Đúng checkpoint compile-only |
| UPG-22 | Plugin Gradle chạy script cũ | Kiểm incompatibility và supply chain |
| UPG-23 | Local incremental xanh, CI clean đỏ | Root build/cache issue được xác minh |
| UPG-24 | Android AAB cuối khác source metadata | Artifact inspection cảnh báo |

### 26.3. Android OS target và device behavior (UPG-25 đến UPG-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-25 | Target SDK đổi 33→35 | Kiểm changes cho các API level đi qua |
| UPG-26 | Camera permission denied | Không crash, fallback giữ draft |
| UPG-27 | Notification permission denied | Worker/data state không bị hiểu sai |
| UPG-28 | Location approximate/revoked | App xử lý theo quyền thực |
| UPG-29 | Foreground service restrictions thay | Work queue không mất, policy đúng |
| UPG-30 | Alarm/broadcast behavior thay | Scheduling tests trên OS mục tiêu |
| UPG-31 | Edge-to-edge/system bars mới | UI không bị che, accessibility đúng |
| UPG-32 | Photo picker URI sau restart | Permission/file lifetime handling đúng |
| UPG-33 | Android minSdk giữ 26 | App vẫn chạy trên device API 26 |
| UPG-34 | SDK camera thiếu arm64 library | Packaging test phát hiện trước release |
| UPG-35 | NDK/native crash sau nâng | Symbols đúng ABI/build ID, regression có test |
| UPG-36 | WorkManager process death sau nâng | Pending operation còn và sync được theo policy |

### 26.4. iOS Xcode, Swift và phân phối (UPG-37 đến UPG-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-37 | macOS CI không hỗ trợ Xcode candidate | Blocker được xác định trước build |
| UPG-38 | Xcode nâng, Swift language mode giữ | Compiler/SDK tests riêng, không ép semantic migration |
| UPG-39 | Strict Swift concurrency bật | Data race/actor isolation được xử lý đúng |
| UPG-40 | `@MainActor` UI callback sau logout | State đúng session generation |
| UPG-41 | iOS deployment target giữ 15 | Device iOS 15 test hoặc NOT_RUN rõ |
| UPG-42 | iOS SDK linked-on-or-after change | Same-device A/B runtime regression checked |
| UPG-43 | Info.plist thiếu privacy usage description | Test phát hiện trước TestFlight |
| UPG-44 | Xcode archive missing entitlement | Signed artifact validation fail đúng |
| UPG-45 | iOS Keychain service thay | Migration/re-auth không crash |
| UPG-46 | BGTask identifier/mode mismatch | Background behavior regression detected |
| UPG-47 | XCFramework missing device slice | Archive/device test phát hiện |
| UPG-48 | App Store SDK submission policy | Official version/date checked and recorded |

### 26.5. Dữ liệu, dependency và backend (UPG-49 đến UPG-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-49 | DB v3 có 1.000 rows | v4 migration vẫn giữ 1.000 |
| UPG-50 | 200 `PENDING_SYNC` trước nâng | Vẫn có 200 sau nâng offline |
| UPG-51 | INSP-0204 revision=7 | Revision/content không thay vô cớ |
| UPG-52 | App v4 migration đang dở thì process kill | Recovery không corrupt DB |
| UPG-53 | Migration thiếu nhưng destructive fallback có | No-Go; không xóa drafts |
| UPG-54 | Attachment copy trước DB commit | Orphan/reference recovery được test |
| UPG-55 | App B rollback về binary A | Rủi ro DB v4 không đọc v3 được mô tả |
| UPG-56 | Backend v2 loại field v1 | Test app 1.8.0 phát hiện incompatibility |
| UPG-57 | Client cũ sync sau 30 ngày offline | Backend hỗ trợ hoặc trả lỗi có recovery |
| UPG-58 | Refresh token rotate khi app upgrade | Không stale token overwrite |
| UPG-59 | Dependency auth SDK thêm permission/data collection | Security/privacy review được cập nhật |
| UPG-60 | Lockfile thay nhiều transitive packages | Diff/advisory/licensing được kiểm |

### 26.6. CI, hiệu năng, rollout và guardrails (UPG-61 đến UPG-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-61 | Android release build sau AGP | R8/native mapping đúng build |
| UPG-62 | iOS TestFlight signed archive | dSYM/entitlements/embedded frameworks đúng |
| UPG-63 | CI cache giữ build artifacts cũ | Clean build tái lập được |
| UPG-64 | Release logs chứa signing secret/token | Bị phát hiện và xử lý, không publish |
| UPG-65 | Benchmarks cold-start A/B | Cùng device/cache/compiler/fixture |
| UPG-66 | B query nhanh hơn vì thiếu 200 rows | Functional invalid, không chấp nhận gain |
| UPG-67 | Background sync không xong 200/200 | Bị chặn phát hành nếu vi phạm SLO |
| UPG-68 | U7 logout, U8 login, response U7 về | Không rò dữ liệu U7 |
| UPG-69 | Canary B 500 devices/10 ANRs vs A 9500/95 | So rate 2% vs 1%, không raw count |
| UPG-70 | B bị crash 3/10 chạy, 7 lần nhanh | Báo failures, không cherry-pick |
| UPG-71 | Rollback binary sau DB v4 | Không giả “revert commit” khôi phục schema |
| UPG-72 | Beta OS regression | Phân biệt beta diagnostics với supported stable |

### 26.7. Multi-platform và quyết định phát hành (UPG-73 đến UPG-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| UPG-73 | Flutter plugin native chưa hỗ trợ target SDK | Có plan/vendor/fallback được kiểm |
| UPG-74 | React Native template nâng lớn | Android/iOS native tests đều chạy |
| UPG-75 | KMP compiler/Swift bridge đổi | Binary/interop checks trên iOS/Android |
| UPG-76 | QA thiếu device min iOS | Ghi NOT_RUN/BLOCKED, không fake PASS |
| UPG-77 | Store submission deadline bị đổi | Owner rà official source và cập nhật timeline |
| UPG-78 | Critical security/data gate fail | No-Go/mitigation rõ, không override bằng lint |
| UPG-79 | Feature flag disable để giảm lỗi | Core offline/auth vẫn bảo toàn dữ liệu |
| UPG-80 | Release candidate được duyệt | Có baseline, traceability, matrix, sign-off, rollback plan |

### 26.8. Một test specification hoàn chỉnh

~~~text
ID: UPG-50
Scenario: UpgradeInPlace_RoomV3_to_V4
App A: 1.8.0, database schema 3
App B: 1.9.0, database schema 4
Device: Android API 34 test device; runtime details recorded
Fixture:
  account=U7, inspections=1000, pending=200,
  INSP-0204 revision=7, pressure=120 kPa
Given:
  A installed, logged in, offline, local DB seeded by A.
When:
  Install B over A without clearing app data; open DB.
Then:
  Schema migration completes.
  1000 records and 200 pending commands remain.
  Attachments/account/revision checksums unchanged.
  A local save after upgrade persists across restart.
Evidence:
  Fixture checksum, DB queries, app build metadata, test log.
Status:
  NOT_RUN until actually executed.
~~~

### 26.9. Không nhầm expected với actual

Đây là **80 yêu cầu kiểm thử**, không phải 80 kết quả PASS. Một build nhanh nhưng fail `UPG-50` hoặc `UPG-68` phải bị dừng, vì một app nâng được compiler mà mất dữ liệu/offline hoặc rò tài khoản vẫn không đạt mục tiêu.

## 27. Những sai lầm lập kế hoạch nâng cấp cần tránh

**“Update tất cả dependency lên latest rồi sửa lỗi sau.”** Làm nhiều thay đổi cùng lúc khiến không biết lỗi do đâu; chọn compatible set có mốc nghiệm thu.

**“Gradle wrapper version đồng nghĩa AGP version.”** Hai thành phần khác nhau và có bảng tương thích.

**“Cùng JDK version trên máy developer và CI chắc chắn build giống.”** Cần Gradle daemon JVM, installed SDK, toolchain, flags và resolved dependencies.

**“JDK build mới tự làm Java API mới chạy trên Android minSdk.”** Không; API availability/desugaring là vấn đề runtime riêng.

**“compileSdk tăng là Android target đã tăng.”** Không. `targetSdk` điều khiển nhiều target-gated behaviors.

**“App chạy trên Android API 35 nghĩa là app target 35.”** Sai: runtime OS và targetSdk khác nhau.

**“Android target SDK policy không cần kiểm vì năm ngoái đã biết.”** Requirements/deadlines thay đổi, phải kiểm official tại ngày release.

**“Một API level bump chỉ cần test trên emulator cao nhất.”** Thiếu minimum OS, physical hardware, lifecycle/permission cases.

**“OS mới chỉ đổi behavior khi targetSdk tăng.”** Có changes áp dụng cho mọi apps chạy trên OS đó.

**“MinSdk tăng không ảnh hưởng user.”** Có thể làm máy cũ không nhận update, tác động hỗ trợ lâu dài.

**“Tăng compile SDK cho phép bỏ @RequiresApi ở mọi nơi.”** Không. Runtime guard/compatibility vẫn cần.

**“Android behavior changes chỉ cần đọc của API đích.”** Khi nhảy nhiều API levels, phải xem cả changes của các level đi qua.

**“Nâng AGP nhưng không cần Gradle/JDK tương thích.”** Có thể fail build trước khi source được compile.

**“Compose BOM bao gồm luôn Compose compiler plugin.”** Không thể đồng nhất, kiểm version matrix.

**“Kotlin 2.x chỉ cần đổi một dòng version.”** Tùy dự án, cần plugin config/Compose compiler adjustments và tests.

**“Warnings strict compiler có thể tắt hết để qua deadline.”** Làm mất tín hiệu race/unsafe APIs; xử lý có chủ đích.

**“Cùng source Swift nhưng build Xcode mới chắc không đổi runtime.”** SDK linked-on-or-after/compile behavior có thể khác.

**“Bản Xcode đã cài trên Mac là bản CI đang dùng.”** Cần xác minh selected developer directory và `xcodebuild` output.

**“Xcode mới bắt buộc iOS deployment target phải tăng.”** Không mặc nhiên; kiểm project/dependency/runtime APIs và store requirements riêng.

**“Swift compiler mới = Swift language mode mới đã được bật.”** Không; có compatibility modes theo toolchain.

**“Dùng `@unchecked Sendable` cho mọi warning là migrate Swift concurrency xong.”** Có thể che data races thực.

**“Actor tự giải quyết auth session generation.”** Không. Actor bảo vệ memory state, không tự vô hiệu hóa callback phiên cũ.

**“Cài SDK iOS mới xong là App Store chắc chấp nhận.”** Cần signed archive, metadata/privacy, entitlements và App Review.

**“Debug iPhone build PASS nghĩa là TestFlight APNs/Keychain PASS.”** Signing/provisioning/environments khác.

**“Đổi target SDK không ảnh hưởng quyền từ chối.”** Có behavior permission mới cần fallback/UX.

**“Chuyển media files sang URI rồi giữ path cũ là đủ.”** URI permissions/lifetime phải theo contract hệ thống.

**“SDK vendor mới nhất luôn bảo mật và ít quyền hơn.”** Có thể thêm manifest entries/data collection; cần audit.

**“AGP compile success chứng minh native .so đủ ABI.”** Không; có thể fail lúc load.

**“R8 mapping là đủ cho native crash.”** Native cần symbols/build IDs riêng.

**“Nâng NDK chỉ ảnh hưởng code C/C++, không ảnh hưởng người dùng Kotlin.”** SDK có JNI/native libs có thể bị ảnh hưởng.

**“Flutter/React Native giúp bỏ nhu cầu cập nhật Xcode/AGP.”** Native packaging vẫn chịu yêu cầu nền tảng.

**“KMP chia sẻ domain logic nên iOS/Android lifecycle tests giống nhau.”** Không; platform scheduler/permissions/Keychain khác.

**“Một plugin build Android được thì iOS cũng chắc được.”** Native implementations/phụ thuộc khác.

**“Có file lock là build chắc reproducible.”** Cần toolchain/environment và source artifacts cũng được pin.

**“Cùng commit build xanh là đủ để biết đã deploy binary nào.”** Phải lưu artifact ID/hash, build number, symbols và track.

**“Dependencies transitive không cần review.”** Chúng có thể đổi permission, license, CVEs và APIs.

**“Trình quản lý package tự bảo đảm security của mọi script.”** Build/install scripts có quyền trên CI và rủi ro supply chain.

**“Fresh install DB v4 PASS chứng minh migration v3→v4.”** Không. Phải chạy app cũ tạo dữ liệu rồi nâng in-place.

**“Khi nâng DB fail cứ dùng destructive fallback cho nhanh.”** Có thể làm mất phiếu chưa sync vĩnh viễn.

**“200 pending items bị mất có thể sync lại từ server.”** Chưa hẳn, vì chưa từng được gửi.

**“Room migration transaction bao luôn file attachments.”** Không; filesystem cần recovery riêng.

**“Rollback binary thì DB tự hạ schema.”** Không. Có thể cần roll-forward hotfix.

**“Migration field default 0 luôn có nghĩa như timestamp thật.”** Không; cần semantics và backfill.

**“Backend API v2 ship thì mọi user app v1 đã biến mất.”** Client cũ còn offline/chưa update.

**“Server thay JSON key và bỏ field cũ không ảnh hưởng client.”** Có thể phá contract và pending sync.

**“Token refresh và Keychain chỉ cần test khi login mới.”** Phải test rotation, restore, logout, locked/reboot.

**“Auth token hết hạn nghĩa là phải xóa local drafts.”** Sai, data retention khác session lifecycle.

**“Một HTTP timeout nghĩa là backend chưa commit.”** Không; idempotency/reconciliation cần thiết.

**“Tăng SDK làm crash giảm trên flagship thì mọi máy được lợi.”** Low-memory/OS cũ/ABI khác cần riêng.

**“CI simulator PASS là đủ chứng minh camera và biometric thật.”** Không đủ hardware evidence.

**“Để job bị skip nhưng đặt build xanh là release verified.”** Phải ghi NOT_RUN/BLOCKED.

**“Benchmark debug trước và release sau vẫn so được.”** Compiler/optimization/debugger khác; điều kiện không tương đương.

**“Nếu B tải 800 hàng thay 1.000 thì query nhanh hơn là thành công.”** Thiếu 200 pending là functional regression.

**“Không có crash trong 1 canary hour chứng minh an toàn.”** Thiếu thời gian/adoption/sample.

**“Canary 5% có 10 errors, production 95% có 95 errors: canary tốt.”** So rates/denominators; có thể tệ hơn.

**“Feature flag tự sửa được lỗi crash trước khi app đọc config.”** Không; cần startup-safe mitigation/hotfix.

**“Dừng rollout là mọi thiết bị sẽ tự quay lại bản cũ.”** Thường không; những máy đã update vẫn ở binary mới.

**“Tăng min OS là cách đơn giản để không cần kiểm fallback.”** Có business/support cost, không chỉ kỹ thuật.

**“Có thể đổi build number thấp hơn để hạ bản ở mọi store.”** Version/distribution rules có giới hạn.

**“App Review từ chối thì cứ disable privacy checks.”** Không; cần sửa hành vi/metadada theo chính sách.

**“Một SDK thiếu compatibility thì tự bật tất cả permissions.”** Trái least privilege, có thể thêm privacy risk.

**“Bỏ unit tests để tiết kiệm thời gian nâng cấp.”** Tăng rủi ro regression và làm đắt QA/device fix.

**“Nâng compileSdk chỉ là việc của Android team.”** Backend, data, QA, security và release cần tham gia khi tác động trải nghiệm.

**“Migration hoàn tất khi dòng build.gradle mới đã merge.”** Release gates gồm device/data/security/performance và store acceptance.

### 27.1. Bốn câu hỏi trước khi đánh dấu “đã nâng cấp”

1. **Toolchain & constraints:** Có bằng chứng bộ compiler/SDK/dependencies tương thích và build được từ clean CI không?
2. **Runtime & dữ liệu:** Cả fresh install và upgrade-in-place có hoạt động trên OS/device đang hỗ trợ và không mất offline drafts không?
3. **Distribution & security:** Signed artifact có đúng entitlement/privacy/target policy và không rò secret không?
4. **Post-release:** Có metric cohort, stop criteria, owner và hotfix/recovery plan không?

## 28. Checklist kế hoạch nâng cấp từ đầu đến cuối

### 28.1. Trước khi chọn phiên bản

- [ ] Mục tiêu nâng cấp và business deadline đã viết rõ.
- [ ] Official store requirements đã kiểm ở ngày có ghi.
- [ ] Baseline AGP/Gradle/JDK/Kotlin/Compose/SDK đã xác minh.
- [ ] Baseline Xcode/macOS/Swift SDK/language mode đã xác minh.
- [ ] Có dependency graph và lockfiles được review.
- [ ] Có danh sách SDK vendor/native binaries/ABIs.
- [ ] Có OS/device/user distribution và minimum-support policy.
- [ ] Có risk register và owner của các critical paths.
- [ ] Có database schema/outbox/attachment migration plan.
- [ ] Có backend contract compatibility window.

### 28.2. Chọn phiên bản tương thích

- [ ] AGP–Gradle–JDK theo official compatibility table.
- [ ] Kotlin/Compose compiler và libraries tương thích.
- [ ] Android compileSdk/targetSdk/minSdk được phân biệt rõ.
- [ ] AndroidX/WorkManager/Room dependencies được pin.
- [ ] macOS runner hỗ trợ Xcode candidate.
- [ ] Xcode iOS SDK và Swift mode được xác minh.
- [ ] iOS deployment target không tăng ngoài quyết định product.
- [ ] SPM/CocoaPods/XCFrameworks support OS/build được kiểm.
- [ ] Flutter/RN/KMP toolchain/plugin constraints nếu dùng.
- [ ] Store submission policy/deadline có link, ngày và owner.

### 28.3. Build và CI

- [ ] Clean Android debug + release-like build pass.
- [ ] Merged manifest, app metadata, ABI splits kiểm đúng.
- [ ] R8/native symbols artifacts đúng build được lưu.
- [ ] iOS archive/TestFlight-compatible signed build pass.
- [ ] iOS entitlements, profiles, embedded frameworks đúng.
- [ ] CI runners/tool versions và caches có provenance.
- [ ] Third-party build scripts/secrets được kiểm soát.
- [ ] Dependency SBOM/advisories/licenses được review.
- [ ] Không để credential/signing secret rò vào logs.

### 28.4. Runtime và dữ liệu

- [ ] API changes theo targetSdk và OS runtime được đọc/đánh giá.
- [ ] Camera/location/notification/media denied flows test.
- [ ] Foreground/background scheduling và WorkManager/BGTask test.
- [ ] Navigation/back, process death, insets/IME/accessibility test.
- [ ] Room/SQLite schema upgrade-in-place test.
- [ ] SwiftData/Core Data store migration test nếu có.
- [ ] 1.000 records, 200 pending, local revisions và ảnh giữ nguyên.
- [ ] Không dùng destructive migration làm fallback thiếu kiểm.
- [ ] Token/Keychain/Keystore logout/recovery và sessions test.
- [ ] Backend vẫn nhận app versions còn hỗ trợ.

### 28.5. Hiệu năng, security và privacy

- [ ] Cold start và screen-ready latency không regress quá budget.
- [ ] Scroll frame/jank, memory/thermal/energy đo phù hợp.
- [ ] Low-end device và sustained workloads có coverage.
- [ ] Không tiết kiệm CPU bằng cách bỏ dữ liệu/chức năng.
- [ ] Privacy/manifest/data safety SDK thay đổi được review.
- [ ] Network/TLS/auth/redirect không bị downgrade.
- [ ] Account U7/U8 isolation và outbox idempotency pass.
- [ ] Crash/ANR/telemetry metrics có đúng denominator.

### 28.6. Phát hành và phục hồi

- [ ] TestFlight/Play internal distribution được test.
- [ ] Store metadata/review requirements đã đáp ứng.
- [ ] Go/No-Go có owner và critical blockers.
- [ ] Staged rollout/canary cohort được định nghĩa.
- [ ] Feature flags/kill switch và startup-safe mitigation có test.
- [ ] DB schema/old app rollback limitations đã ghi.
- [ ] Roll-forward hotfix/incident playbook đã sẵn.
- [ ] Support thông báo các OS/users không còn được cập nhật.
- [ ] Raw artifacts/symbols và build IDs được lưu đúng policy.
- [ ] Job NOT_RUN/BLOCKED không bị tô PASS.

### 28.7. Checklist chứng cứ của một mốc

~~~text
Milestone:
  code_revision, build_id, toolchain_versions
  selected OS/device/cohort + fixture hash
  test suite names + actual PASS/FAIL/NOT_RUN
  signed artifact link + mapping/dSYM symbols
  open blockers and accepted risks
  decision, approver, timestamp
  recovery/rollback constraints
~~~

### 28.8. Definition of Done học tập

Một kế hoạch hoàn chỉnh **không nhất thiết đã phát hành app**. Nó phải đưa ra đủ thông số, dependency matrix, gate, test evidence cần thu và decision rules để nhóm có thể thực thi. **Không ghi “Verified on all devices” nếu chỉ mới viết test specifications.**

## 29. Bài tập thực hành độc lập

**Quy ước:** 20 bài tập độc lập, dùng dữ liệu giả định. Không gom các điều kiện của bài A vào bài B khi không được nêu. Các version số như Android API 33→35 hoặc iOS 15 là **tình huống đào tạo**, không phải yêu cầu phiên bản/phát hành hiện hành. Mỗi câu trả lời cần có **giả thuyết, nguồn tương thích cần kiểm, quyết định thay đổi, điều kiện nghiệm thu, rủi ro chưa giải quyết**.

### Bài tập 1 — Phân biệt phiên bản Android

Một project ghi:

~~~text
compileSdk=35
targetSdk=33
minSdk=26
Build.VERSION.SDK_INT=35 (thiết bị test)
versionCode=1800
~~~

Một developer nói: “Ứng dụng đã target Android API 35 vì vừa chạy trên máy API 35 và compileSdk là 35.” Hãy chỉ ra từng giá trị có nghĩa gì và bước nào còn thiếu nếu yêu cầu sản phẩm thực sự là target API 35. Có cần tự tăng minSdk không?

### Bài tập 2 — AGP, Gradle và JDK

Candidate AGP B trong release notes yêu cầu Gradle ≥G2 và JDK ≥J2; CI hiện chạy Gradle G1/JDK J1, không thỏa cả hai. Nhóm muốn chỉ đổi AGP plugin. Hãy lập chuỗi cập nhật, phép thử trên clean runner và artifacts cần lưu. **Không tự gán con số version** khi đề chỉ nêu điều kiện.

### Bài tập 3 — Kotlin và Compose compiler

Project Kotlin 1.x dùng một Compose Compiler extension config kiểu cũ. Nhóm chọn Kotlin 2.x và chỉ đổi plugin Kotlin, build fail ở Compose compiler. Nêu nguồn cần đối chiếu, cơ chế plugin/compiler cần xem lại và các tests bảo vệ UI state/navigation/scroll sau khi build được.

### Bài tập 4 — Xcode mới, Swift mode cũ

Một team nâng Xcode để đáp ứng App Store SDK requirement nhưng hiện chưa có nhân lực migrate toàn bộ shared mutable state sang stricter Swift concurrency mode. Có bắt buộc bật ngay Swift language mode mới không? Hãy đề xuất hai mốc riêng, cách quản lý warnings và deadline cho phần migration semantic.

### Bài tập 5 — iOS deployment target và Base SDK

Project trước dùng Xcode A/iOS SDK A, iOS deployment target 15.0. Sau nâng Xcode B/iOS SDK B, một dependency đưa minimum deployment lên 17.0, làm nhóm thiết bị iOS 15 không được update. Viết quyết định product và technical options; có được tuyên bố “Xcode B bắt buộc iOS 17 minimum” khi chưa xác minh không?

### Bài tập 6 — Target SDK và notification permission

Field Inspection nâng targetSdk nhưng người dùng từ chối notification permission. Một engineer kết luận “WorkManager sync chắc chắn đã fail vì không thấy notification”. Nêu vì sao suy luận sai; thiết kế test phân biệt **worker/DB/server completion** với **notification delivery**.

### Bài tập 7 — Android background restrictions

Sau khi tăng target SDK, một background location/foreground-service flow fail với exception. Developer đề nghị tạo service luôn chạy và yêu cầu tất cả permissions. Lập kế hoạch điều tra qua behavior changes, service type/permission và scheduler constraints; đề xuất fallback không vi phạm policy.

### Bài tập 8 — Room migration

Build A 1.8.0 tạo schema v3, DB có 1.000 phiếu và 200 `PENDING_SYNC`, gồm INSP-0204 revision 7. Build B schema v4 thêm `last_local_edit_at`. Fresh install B PASS nhưng update A→B fail mở DB, một người đề xuất destructive migration. Nêu lý do không chấp nhận, test procedure đúng và cách fix/migrate không mất dữ liệu.

### Bài tập 9 — App rollback sau migration

Device đã chạy 1.9.0 và DB schema v4; app 1.9.0 có crash camera. Team muốn hạ lại APK/IPA 1.8.0 viết cho schema v3. Có được nói “rollback chắc chắn an toàn vì revert source” không? Nêu ít nhất hai cách giảm rủi ro, điều kiện giả định của từng cách.

### Bài tập 10 — Backend hỗ trợ app cũ

App 1.8.0 giữ 50 pending operations trong 3 tuần offline. Backend deploy API v2 và xóa field `baseRevision` từ request contract. App cũ reconnect, bị lỗi 400. Thiết kế expand–migrate–contract với tests tương thích, cách xử lý conflicts và điều kiện ngừng hỗ trợ v1.

### Bài tập 11 — CI/Xcode không cùng phiên

Máy cá nhân của developer sử dụng Xcode B, CI build vẫn dùng Xcode A vì selected developer directory chưa đổi. Developer nói “build B đã PASS trên CI”. Hãy đề xuất ba bằng chứng để phát hiện sự sai lệch, cách pin CI và một release gate không chỉ dựa vào source settings.

### Bài tập 12 — Signing và Keychain

Build debug iOS đăng nhập tốt, nhưng TestFlight build mới sau nâng Xcode không lấy được token Keychain và push fails. Lập ma trận nguyên nhân khác nhau ở provisioning, Keychain Access Groups, APNs environment và Entitlements. Vì sao không sửa bằng cách ghi token vào UserDefaults?

### Bài tập 13 — Native ABI và SDK camera

Một Android app thuần Kotlin sử dụng SDK camera chứa JNI. Bản B update SDK, phát hành AAB; vài thiết bị arm64 báo `UnsatisfiedLinkError` khi mở camera, debug emulator PASS. Hãy nêu tool/artefacts cần kiểm và device matrix, đồng thời phân biệt R8 mapping với native symbols.

### Bài tập 14 — Cross-platform plugin

Ứng dụng Flutter được nâng để target API mới trên Android, camera plugin version mới build Android nhưng iOS archive không qua privacy manifest validation. Có thể coi đợt nâng hoàn tất vì Android build PASS không? Đề xuất trách nhiệm owner và cách tách plugin-native workaround khỏi feature requirements.

### Bài tập 15 — Security advisory ở dependency

Một SDK auth đang dùng bị báo lỗ hổng ở transitive library. Có bản vendor mới sửa nhưng tăng minSdk; doanh nghiệp vẫn có thiết bị dưới minSdk đó. Lập risk decision: fix/alternative/backport/defer có hạn; cần những evidence gì từ security, product và QA? Có được im lặng loại bỏ users cũ không?

### Bài tập 16 — Data Safety/Privacy manifest thay đổi

SDK analytics mới thêm collection data và required-reason API use. App vẫn compile/signed. Hãy nêu kiểm thử nào không đủ, source metadata nào phải rà, cách đánh giá policy/consent, và điều kiện No-Go.

### Bài tập 17 — Benchmark không tương đương

A 1.8.0 đọc 1.000 records trong 950 ms; B 1.9.0 đọc 800 records trong 680 ms vì query filter thay đổi. Tính phần trăm latency giảm **nếu chỉ xét con số**, rồi giải thích vì sao không thể gọi patch tối ưu hợp lệ. Nêu guardrail.

### Bài tập 18 — Canary 5% so với 95%

Trong một ngày, B rollout cho 500 device-users, có 10 ANRs; A dùng bởi 9.500 device-users, có 95 ANRs. Tính ANR rate B và A, tỷ số rủi ro; nêu lý do raw counts gây nhầm và ít nhất hai confounders cần kiểm.

### Bài tập 19 — Lịch phát hành có deadline

Giả sử store policy yêu cầu nộp SDK mới trước ngày `D` (ký hiệu, **không phải ngày thật**). Toolchain candidate cần 4 mốc: compatibility, build, device QA, submission/review. Hãy lập timeline **ngược từ D**, có buffer cho review và fallback khi vendor SDK chưa sẵn sàng. Không tự chốt số ngày mà không có năng lực thực tế.

### Bài tập 20 — Kế hoạch nâng toàn module

Lập một kế hoạch gồm ít nhất **12 Given–When–Then tests**, bao phủ:

- Chọn AGP/Gradle/JDK/Kotlin/Compose.
- Tách compileSdk/targetSdk/minSdk.
- Xcode/Swift mode/iOS SDK/deployment target.
- Release archive/signing/entitlements.
- Permission/background behavior changes.
- Android ABI/native và third-party SDK.
- Room/SwiftData migration, 200 pending outbox.
- Authentication/Keychain/Keystore.
- Backend v1/v2 compatibility.
- Hiệu năng/low-end device.
- Store policy, canary, rollback.
- Cross-platform plugins nếu dự án áp dụng.

Mỗi test cần `build/OS/device, fixture/preconditions, actions, expected, actual evidence, owner, status`. Có ít nhất một test **fresh install** và một test **upgrade-in-place**, một test rollback bất khả thi sau DB migration, một test support app cũ, và một No-Go điều kiện dữ liệu/security.

## 30. Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án cho 20 bài tập độc lập</summary>

**Bài 1 — Các mức Android.** `compileSdk=35` là SDK API compiler dùng, `targetSdk=33` là target behavior app khai báo, `minSdk=26` là mức runtime tối thiểu, `SDK_INT=35` là OS của thiết bị đang test, `versionCode=1800` là version app. Nếu cần target 35, **phải đổi targetSdk theo kế hoạch**, xem behavior changes 34/35 và thử runtime OS/permission/foreground behaviors; inspect artifact cuối và policy store. **Không tự động tăng minSdk**, vì giữ hỗ trợ API 26 là quyết định riêng.

**Bài 2 — Toolchain constraints.** Không thể chỉ đổi AGP khi G1/J1 không đáp ứng. Xác minh official AGP compatibility, nâng/pin JDK runtime J2 hoặc bản tương thích đã chọn, Gradle wrapper G2 hoặc version đáp ứng, rồi AGP B; kiểm Kotlin/Compose/plugin constraints liên quan. Clean CI build cả debug/release, unit + smoke, manifest/R8/signing; lưu JDK/Gradle/AGP versions, commit, build artifacts và CI logs redacted. Đề không cho phiên bản thật nên không bịa.

**Bài 3 — Kotlin/Compose.** Cần xem tài liệu Kotlin Compose Compiler Gradle plugin/compatibility theo Kotlin 2.x, Compose BOM/library versions, AGP/Gradle support. Điều chỉnh compiler plugin setup đúng path, tránh giữ hai cơ chế xung đột. Sau build, test Compose recomposition/state restoration, navigation/back/dismiss, form input, accessibility semantics, scroll jank và lifecycle cancellation. Không quy mọi regression cho Compose trước khi cô lập các biến.

**Bài 4 — Xcode/Swift.** Không nhất thiết bật strict language mode mới ngay nếu Xcode candidate hỗ trợ compatibility language mode hiện tại. Mốc 1 nâng macOS/Xcode/Base SDK, build/sign/TestFlight smoke và đáp store policy. Mốc 2 migrate Swift concurrency per module: actor ownership, `Sendable`, `@MainActor`, callback/cancellation tests; ghi warnings có owner và deadline, không dùng unchecked annotations tràn lan. Nếu có compiler error bắt buộc ở mốc 1, phải sửa đủ để build mà không hạ an toàn.

**Bài 5 — Base SDK vs minimum OS.** Tăng Xcode/iOS SDK không tự buộc deployment target 17. Kiểm dependency minimum requirement/alternatives, branch availability guards và Swift APIs. Quyết định có thể giữ 15 bằng version dependency phù hợp/fallback hoặc nâng lên 17 nếu product chấp thuận sau khi biết OS distribution, device support và backend compatibility. Không coi giả thuyết “Xcode B buộc 17” là fact.

**Bài 6 — Notification vs sync.** Permission denied có thể chặn hiển thị notification nhưng **không chứng minh** Room/outbox/WorkManager/server sync không chạy. Test cùng data: inspect `permission.granted`, worker state/constraints, outbox reduction và backend operation IDs riêng với `notification.posted`. Yêu cầu app báo trạng thái đồng bộ trong UI đúng, không toast “sync failed” khi chỉ notification bị chặn.

**Bài 7 — Background restriction.** Kiểm exact Android API/target behavior changes, foreground service types, start restrictions, required permissions và WorkManager/alarm use. Tách app logic/manifest config khỏi OS policy; dùng persistent outbox và supported background scheduling với retry/constraints, fallback user-initiated sync nếu SLA đòi foreground. Không yêu cầu mọi quyền và tạo service vô thời hạn; test trên physical devices/denied/low battery.

**Bài 8 — Room migration.** Fresh install không kiểm dữ liệu legacy. Không dùng destructive migration vì sẽ xóa 200 pending chưa có trên server. Tạo fixture DB v3 từ binary/schema cũ, cài B đè lên A không clear data, dùng explicit `Migration(3,4)` thêm column với default/backfill đúng domain và export schemas/Room migration tests. Verify 1.000 rows, 200 pending, INSP-0204 revision 7, attachment checksums, post-upgrade save/restart/process death.

**Bài 9 — Rollback sau schema v4.** Revert code không rollback DB v4, hơn nữa store distribution/version rules có thể chặn downgrade. Phương án 1: roll-forward hotfix 1.9.1 đọc schema v4 và sửa camera, với staged release. Phương án 2: chuẩn bị schema backward compatibility/downgrade migration **trước rollout**, test binary A thật trên dữ liệu v4 nếu có cam kết hỗ trợ. Phương án 3: tắt camera path qua flag/fallback khi app còn chạy được. Không hứa phương án 2 luôn khả thi.

**Bài 10 — API expand/contract.** Expand server nhận cả v1 có `baseRevision` và v2 tương ứng, version-aware parsing/validation; thêm API contract tests cho app 1.8.0 với 50 pending requests và app 1.9.0, kiểm idempotency/conflicts/revisions. Migrate users/adoption, monitor app versions và queue age. Chỉ xóa v1 sau support window được phê duyệt, có hướng dẫn recovery cho thiết bị offline; nếu conflict, trả error có resolution thay vì bỏ operations.

**Bài 11 — CI Xcode.** Cần ghi output `xcodebuild -version`, `xcrun --sdk iphoneos --show-sdk-version` và selected developer directory/`DEVELOPER_DIR` ở **đúng CI job**; đối chiếu archive metadata với expected SDK/compiler, không chỉ screenshot máy developer. Pin macOS/Xcode CI image/selected toolchain, lưu artifact SHA/build/entitlements. Release gate đòi signed archive từ toolchain candidate và TestFlight/physical smoke, không chỉ unit test.

**Bài 12 — Keychain/TestFlight.** Kiểm provisioning profile, bundle ID, Team ID, Keychain Access Groups entitlement, Associated Domains callback, APNs environment/sandbox-vs-production, push capabilities và item `service/account`. Test read/update/delete Keychain trên signed TestFlight artifact, push token registration, backend environment; không ghi refresh token vào UserDefaults vì làm hạ bảo mật và che signing/config bug.

**Bài 13 — ABI.** Kiểm resolved camera SDK version và native `.so` archives cho `arm64-v8a`, AAB APK splits, Gradle packaging exclusions, NDK version và `System.loadLibrary` errors. Test release build trên arm64 physical device và những ABI app hỗ trợ, có symbols đúng. **R8 mapping giải Java/Kotlin obfuscated frames**, còn native crash cần symbols theo ABI/build ID; một bên không thay bên kia.

**Bài 14 — Flutter plugin.** Không đủ: iOS archive/privacy compliance còn FAIL. Flutter owner phối hợp iOS/native SDK owner và privacy/security review, kiểm plugin privacy manifest/required-reason APIs và vendor fix. Có thể update/replace plugin hoặc viết native bridge được review; phải giữ camera functionality/permissions, không tắt privacy declarations để bypass validation. Gate Android và iOS độc lập nhưng release chung phải đạt yêu cầu sản phẩm.

**Bài 15 — Dependency vulnerability.** Xác minh advisory applicability/reachability/severity và version fix, ảnh hưởng minSdk của vendor; lựa chọn alternative library, vendor backport/hotfix hoặc feature isolation. Nếu bắt buộc tăng minSdk, product/support phải phê duyệt và có plan cho users cũ; nếu defer cần risk acceptance có expiry, mitigations và monitoring. Không giữ lỗ hổng vô thời hạn hoặc loại thiết bị âm thầm.

**Bài 16 — Privacy metadata.** Compile/archive test không chứng minh policy compliance. Kiểm Android merged manifest/Google Play Data Safety, Apple App Privacy/Privacy Manifest/required-reason API declarations, third-party SDK docs/signatures, network destinations và thực tế thu dữ liệu. Nếu collection mới không có nhu cầu hợp pháp/consent/metadata chính xác hoặc vi phạm policy, No-Go; không copy disclosures của bản cũ để qua review.

**Bài 17 — Benchmark sai.** `(950−680)/950 × 100 ≈ 28,42%` là giảm latency số học trong hai workload **khác nhau**. B bỏ 200 records, nên **FAIL functional**, không gọi optimization; sửa query, assert count 1.000/200 pending và ID set, rồi đo lại trên cùng device/build mode/cache/data/network. Những runs trước chỉ dùng để tìm lỗi.

**Bài 18 — Canary.** B = `10/500=2,00%`, A = `95/9500=1,00%`; tỷ số `2,0×` trong dữ liệu giả. Không so 10 và 95 thô vì mẫu số khác. Confounders: device/OS mix, network/time-of-day, usage intensity, reporting coverage, chỉ 500 devices B; có thể pause và kiểm matched cohorts cùng statistical uncertainty. Không kết luận root chỉ từ tỷ lệ.

**Bài 19 — Backward planning.** Từ D, trừ buffer review/resubmit, rồi nội bộ submission validation, device QA, build/toolchain QA và compatibility research. Mỗi mốc có owner, deadline nội bộ, dependencies và fallback. Khi vendor SDK bị chặn, đánh giá vendor escalation/alternative/feature mitigation trước mốc critical; nếu không thể đáp deadline, báo product/release sớm, không tuyên bố hoàn thành bằng bản build chưa test. Vì đề không có thời lượng thực, không bịa số ngày.

**Bài 20 — Kế hoạch đạt.** Có thể dùng 14 cases: (1) clean AGP/JDK/Gradle build, (2) Kotlin/Compose compatibility, (3) compileSdk-only stage, (4) targetSdk+permission stage, (5) Android API-minimum runtime, (6) Android native camera ABI, (7) iOS Xcode/Swift language mode, (8) signed iOS archive/entitlements, (9) iOS minimum OS/Keychain, (10) Room v3→v4 upgrade-in-place 1.000/200, (11) fresh install v4, (12) backend old-client sync, (13) matched performance/low-end cohort, (14) canary+rollback hotfix. Thêm auth logout/refresh, cross-platform plugin và privacy tests theo risk. Mỗi case phải có expected + **actual evidence** khi chạy; trước đó ghi NOT_RUN. No-Go nếu mất 200 pending, rò tenant, signed artifact invalid hoặc app cũ bị backend phá trong support window.

</details>

## 31. Tài liệu chính thức cần kiểm tại ngày nâng cấp

Những URL sau là **nguồn để đối chiếu khi lập kế hoạch**, không được hiểu là phiên bản/deadline cụ thể đã được bài này xác minh theo thời gian thực. Công cụ, store policies và compatibility matrices thay đổi; owner của dự án phải **mở tài liệu, ghi ngày kiểm, applicability và số phiên bản thực** trước khi phê duyệt release.

### 31.1. Android build system, Gradle và Kotlin

1. **Android Gradle Plugin release notes & compatibility:** https://developer.android.com/build/releases/gradle-plugin
2. **Android Studio releases:** https://developer.android.com/studio/releases
3. **Gradle compatibility matrix:** https://docs.gradle.org/current/userguide/compatibility.html
4. **Gradle wrapper:** https://docs.gradle.org/current/userguide/gradle_wrapper.html
5. **Kotlin Gradle plugin:** https://kotlinlang.org/docs/gradle-configure-project.html
6. **Compose compiler Gradle plugin:** https://developer.android.com/develop/ui/compose/compiler
7. **Compose to Kotlin compatibility (older Kotlin workflows):** https://developer.android.com/jetpack/androidx/releases/compose-kotlin
8. **Android build configuration:** https://developer.android.com/build

**Lưu ý:** Đừng dùng một dòng AGP compatibility từ blog cũ làm constraint chính cho CI. Lấy official notes của **đúng version candidate** và kiểm Gradle/JDK/Kotlin/Compose cùng nhau. Không đánh đồng Compose library BOM với compiler/plugin.

### 31.2. Android SDK target, OS changes và app quality

1. **Google Play target API level requirements:** https://developer.android.com/google/play/requirements/target-sdk
2. **Android platform behavior changes:** https://developer.android.com/about/versions
3. **Android 14 behavior changes:** https://developer.android.com/about/versions/14/behavior-changes-14
4. **Android 15 behavior changes:** https://developer.android.com/about/versions/15/behavior-changes-15
5. **App compatibility framework:** https://developer.android.com/guide/app-compatibility
6. **Android manifest merging:** https://developer.android.com/build/manage-manifests
7. **WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
8. **Room database migrations:** https://developer.android.com/training/data-storage/room/migrating-db-versions
9. **Android Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
10. **Android app quality:** https://developer.android.com/quality

Khi jump nhiều target levels, đọc changes của **từng level trung gian** và phân biệt always-on vs target-gated changes. Store requirements có thể khác theo app update/new app và form factor; không tự suy chính sách hiện hành từ một ví dụ target 33→35.

### 31.3. Apple Xcode, Swift, App Store và privacy

1. **Xcode support/resources:** https://developer.apple.com/support/xcode/
2. **Upcoming App Store submission requirements:** https://developer.apple.com/news/upcoming-requirements/
3. **Xcode build settings reference:** https://developer.apple.com/documentation/xcode/build-settings-reference
4. **Swift 6 concurrency migration guide:** https://www.swift.org/migration/documentation/swift-6-concurrency-migration-guide/
5. **Swift concurrency:** https://developer.apple.com/documentation/swift/swift-concurrency
6. **Swift Package Manager in Xcode:** https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app
7. **SwiftData:** https://developer.apple.com/documentation/swiftdata
8. **Core Data migration:** https://developer.apple.com/documentation/coredata/migrating-your-data-model-automatically
9. **Privacy manifests:** https://developer.apple.com/documentation/bundleresources/privacy-manifest-files
10. **App Privacy details:** https://developer.apple.com/app-store/app-privacy-details/
11. **Testing with Xcode:** https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode

**Lưu ý:** App Store submission SDK yêu cầu gì là một câu hỏi **khác** so với iOS deployment target. Swift compiler có thể mới dù language mode cũ còn được dùng; kiểm Xcode/SDK linked behavior, signing và TestFlight archive thực khi nâng.

### 31.4. Cross-platform và dependencies

1. **Flutter upgrades:** https://docs.flutter.dev/install/upgrade
2. **React Native upgrading:** https://reactnative.dev/docs/upgrading
3. **Kotlin Multiplatform overview:** https://kotlinlang.org/docs/multiplatform.html
4. **Swift Package Manager:** https://www.swift.org/package-manager/
5. **OWASP Mobile Application Security Verification Standard:** https://mas.owasp.org/MASVS/

Cross-platform documentation không thay Android/iOS native SDK requirements. Khi plugin hỗ trợ một OS nhưng không hỗ trợ OS còn lại, test từng nền tảng và ghi blocker cụ thể.

### 31.5. Template “evidence of verification”

~~~text
Constraint:
  e.g. AGP X requires Gradle Y and JDK Z
Source:
  official URL + exact release notes page/section
Checked at:
  YYYY-MM-DD (project's planning date)
Applies to:
  Android app module / iOS archive / Store submission
Candidate version:
  exact version + distribution checksum when relevant
Verified by:
  named owner
Evidence:
  CI clean build output / signed artifact / device test
Decision:
  ACCEPT / BLOCK / DEFER with rationale
~~~

Chỉ đánh dấu **VERIFIED** sau khi đã xem nguồn thật và có kết quả tương ứng; vì bài này không chạy Gradle/Xcode hay kiểm chính sách online, mọi version/deadline đang minh họa đều **không phải kết quả xác minh hiện hành**.

## 32. Tổng kết

**Nâng phiên bản ứng dụng di động là một dự án tương thích và giảm rủi ro, không phải thao tác “Update All”.** Trên Android, cần tách `JDK–Gradle–AGP`, Kotlin/Compose compiler và `minSdk–compileSdk–targetSdk`; khi target tăng, phải kiểm cả behavior changes theo level trung gian, quyền, foreground/background execution và thiết bị thật. Trên iOS, cần tách **macOS/Xcode/Swift compiler/iOS Base SDK**, Swift language mode và **deployment target**; kiểm linked-on-or-after behavior, signing/entitlements và các yêu cầu App Store có thay đổi theo thời gian.

Một kế hoạch tốt bắt đầu bằng **inventory đủ bằng chứng**, giải **đồ thị tương thích** từ nguồn chính thức, chọn **tập version tối thiểu đáp ứng yêu cầu**, rồi chia thay đổi thành các checkpoint: toolchain, compiler, compile SDK, target behavior, SDK vendor, migration, CI, device QA và phân phối. Khi có lỗ hổng hoặc deadline, cần quyết định phạm vi và owner rõ thay vì kéo cả rewrite kiến trúc vào cùng một release.

Đối với ứng dụng có dữ liệu ngoại tuyến như Field Inspection, gate quan trọng nhất là **đổi phiên bản không làm mất dữ liệu**. Bản 1.9.0 phải mở được DB v3 của 1.8.0 và giữ 1.000 records/200 pending, hoạt động với bản app cũ còn ở ngoài thị trường, quản lý đúng Keychain/Keystore và token rotation, không làm lộ U7 sang U8. Rollback binary **không tự đảo ngược** database migration hoặc server token rotation; cần expand–contract compatibility, feature flags, **roll-forward hotfix** và kế hoạch data recovery thực tế.

Cuối cùng, **build xanh chưa phải release verified**. Phải có release-like/signed artifacts, tests trên OS và thiết bị phù hợp, permission denied/offline/process death scenarios, benchmark guardrails, privacy/security review, store submission validation và giám sát canary theo **rate với mẫu số đúng**. Test chưa chạy phải ghi **NOT_RUN**, deadline chưa xác minh phải ghi **UNKNOWN/PENDING VERIFICATION**, còn những rủi ro không chấp nhận phải kích **No-Go**.

Nguyên tắc cần nhớ: **nâng từng nhóm tương thích, đo bằng kịch bản và dữ liệu nhất quán, bảo toàn phiên và dữ liệu người dùng, xác minh đúng binary đã phát hành, và chỉ mở rộng rollout khi có bằng chứng**. Một đợt nâng thành công giúp đội phát triển tiếp tục bảo trì Android/iOS an toàn mà không biến người dùng hiện tại thành người thử nghiệm bất đắc dĩ.
