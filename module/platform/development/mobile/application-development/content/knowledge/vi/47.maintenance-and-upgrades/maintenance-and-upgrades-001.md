# Theo dõi deprecation và thay đổi hành vi của SDK

## 1. Vì sao một ứng dụng đang chạy tốt vẫn hỏng sau khi nâng cấp?

Một ứng dụng Android/iOS có thể chạy ổn định hàng tháng rồi đột nhiên gặp lỗi sau khi nâng **target SDK**, **iOS/Xcode SDK**, **thư viện giao diện**, hoặc khi khách hàng cập nhật hệ điều hành. Code vẫn biên dịch và API vẫn tồn tại, nhưng hành vi có thể thay đổi: nút Lưu bị thanh điều hướng che, thao tác Back không vào callback cũ, tác vụ nền chạy muộn, quyền truy cập bị từ chối, giao diện xoay trên máy tính bảng, hoặc notification không xuất hiện.

**Deprecation** chỉ là một nhóm tín hiệu. Một phương thức được đánh dấu deprecated có thể vẫn hoạt động lâu dài, trong khi một **behavior change** có thể làm đứt luồng người dùng **mà không tạo một cảnh báo deprecated nào**. Mục tiêu bảo trì là biết thay đổi nào ảnh hưởng sản phẩm, kiểm chứng bằng hành vi thực tế, và nâng cấp từng bước có đường khôi phục.

Bài thuộc chương **Bảo trì và nâng cấp** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS, quản lý SDK, vòng đời, quyền, offline storage và background work, đồng thời đánh giá các lựa chọn đa nền tảng. Ngữ cảnh **SPECIAL_NOTE rỗng**, không có PRACTICE_CONTEXT kèm theo; tình huống thực hành **FieldNotes** trong bài là **dữ liệu tổng hợp tự tạo**.

### 1.1. Người học sẽ làm được gì?

1. Phân biệt **deprecated, unavailable/removed, breaking behavior, security policy, store submission requirement**.
2. Theo dõi **OS version, compileSdk, targetSdk, minSdk, Android Gradle Plugin, Jetpack, Kotlin, Xcode, iOS SDK, deployment target và Swift package version**.
3. Đọc nguồn chính thức **release notes, API diffs, target-gated/all-app behavior changes, compatibility guides và migration docs**.
4. Lập **sổ đăng ký thay đổi (SDK Change Register)** có nguồn, phiên bản ảnh hưởng, owner, deadline, mức ưu tiên và bằng chứng test.
5. Dùng **Android Lint/compatibility framework, Kotlin availability guards, Swift @available/#available, Xcode warnings và tests** đúng vai trò.
6. Tách rủi ro **compile-time, runtime, user-flow, persistence, permission, background, network và distribution**.
7. Thiết kế ma trận **OS × target SDK × build SDK × feature state × thiết bị** mà không kiểm thử vô hạn.
8. Di trú API có **adapter, feature flag, dual-path/rollout, rollback và data migration safety**.
9. Phân tích số liệu mẫu và lựa chọn **GO/NO-GO** khi warning còn nhưng core flow đạt hoặc ngược lại.
10. Hoàn thành bài tập tự đối chiếu, Gherkin và checklist cho các đợt cập nhật SDK.

## 2. Deprecation không đồng nghĩa ứng dụng đã hỏng

| Loại thay đổi | Ý nghĩa | Compiler có báo không? | Cần xử lý |
|---|---|---|---|
| **API deprecated** | API còn nhưng platform/library khuyên chuyển sang lựa chọn mới | Thường có warning nếu build thấy annotation/availability | Đánh giá replacement, deadline và runtime tests. |
| **API removed/unavailable** | API không còn trong phiên bản/thư viện hoặc bị cấm sử dụng | Có thể compile/link error hoặc runtime error | Di trú bắt buộc trước khi nâng dependency/deployment. |
| **Signature/source incompatibility** | Đổi package/type/parameter/nullability hoặc generic contract | Thường compile error | Sửa caller, adapter và unit tests. |
| **Binary/ABI incompatibility** | Thay binary interface dù source có thể vẫn hợp lệ | Có thể chỉ crash/link fail khi chạy | Dependency/ABI compatibility checks. |
| **Behavior change** | Same API, khác policy/event/timing/layout trên OS/target mới | Có thể không warning | Scenario/device regression test. |
| **Permission/privacy change** | Quyền mới, dialog/limited access, entitlement hay policy bắt buộc | Compile vẫn có thể PASS | Permission-denied/limited/revoked tests. |
| **Store submission requirement** | Kho yêu cầu toolchain/target SDK tối thiểu để nộp bản mới | Có thể build bình thường nhưng upload fail | Theo dõi deadline và thực hiện upgrade plan. |
| **Backend protocol/schema change** | App cũ và server mới không còn tương thích | Build thường PASS | Version negotiation, backward compatibility. |

### 2.1. Một cảnh báo chỉ nói bạn đang phụ thuộc API không được ưu tiên

Nếu Xcode cảnh báo một UIKit API đã deprecated từ một iOS release, app vẫn có thể chạy trên nhiều OS version; nhóm cần biết **replacement, behavioral implications và ngày cần đổi**. Không nên thay bằng API mới một cách mù quáng nếu deployment target cũ chưa hỗ trợ.

### 2.2. Không có warning vẫn có thể là lỗi P0

Ví dụ Android nâng target từ 34 lên 35 trên thiết bị Android 15 khiến giao diện **edge-to-edge** mặc định; footer chưa xử lý insets có thể bị thanh điều hướng che dù Kotlin build xanh. **Behavior change** cần UI test có bàn phím, gesture navigation và thiết bị phù hợp. Xem [Android 15 behavior changes for apps targeting 15](https://developer.android.com/about/versions/15/behavior-changes-15).

### 2.3. Deprecated không phải removed ngay lập tức

Một API có thể được đánh dấu deprecated nhưng **vẫn hiện diện** trong SDK kế tiếp; tiến độ thay thế do vendor xác định. Ngược lại, một API có thể đổi semantics sau OS update mà không deprecate symbol. Quy trình đúng phải ghi **cả trạng thái mã nguồn và behavior matrix**, không chỉ danh sách warning.

## 3. Bốn nguồn thay đổi phải theo dõi song song

~~~mermaid
flowchart LR
    A["Platform OS behavior"] --> R["SDK Change Register"]
    B["Build toolchain / language"] --> R
    C["Libraries / native frameworks / SDKs"] --> R
    D["Store / backend / security policies"] --> R
    R --> I["Owner + impact + deadline"]
    I --> M["Compatibility matrix"]
    M --> T["Tests + evidence"]
    T --> G{"Release gate"}
    G -- "PASS" --> P["Controlled rollout"]
    G -- "FAIL/BLOCKED" --> F["Fix or approved deferral"]
    P --> W["Monitor + incident + update register"]
    W --> R
~~~

**OS behavior:** khi một thiết bị nâng từ OS cũ lên OS mới, hệ thống có thể điều chỉnh scheduling, permissions, rendering, storage hoặc lifecycle. **Build/toolchain:** thay Xcode, Swift, Android Gradle Plugin, Kotlin, JDK, compiler flags hoặc signing workflow. **Dependencies:** bản mới của Jetpack/Compose/OkHttp, Swift Package, CocoaPods/xcframework, Firebase hay SDK thanh toán. **Distribution/backend:** Play target API, App Store SDK requirement, API schema, CA rotation, server feature flags.

### 3.1. Một bản nâng cấp có thể chứa nhiều thay đổi

Khi team đồng thời tăng Android target, Compose BOM và plugin SDK, một lỗi UI sau build mới **không thể quy ngay cho Android OS**. Tách nhiều PR hoặc canary builds giúp xác định nguyên nhân; ghi **delta của mỗi axis** để tạo thử nghiệm có khả năng phản chứng.

### 3.2. Gắn tất cả thay đổi với tác vụ người dùng

Một warning trong SDK định vị đáng ưu tiên khi ảnh hưởng tác vụ **ghim vị trí**, chứ không phải chỉ vì nó nằm trong dependency lớn. Một đổi hành vi notifications cần kiểm **permission granted/denied, cold start, deep link, navigation** và user-visible outcomes. Một thay đổi Store deadline cần kế hoạch upload trước mốc hạn, dù runtime chưa có triệu chứng.

## 4. Những trục phiên bản cần phân biệt

| Trục | Android | iOS | Quyết định kỹ thuật |
|---|---|---|---|
| OS thực tế chạy app | Android OS/API level | iOS/iPadOS version | Behavior theo runtime OS. |
| SDK cung cấp API cho compiler | **compileSdk** | **Xcode-bundled iOS SDK** | Code nào compile được và headers/API mới. |
| Khai báo compatibility/behavior target | **targetSdk** | Không có targetSdk tương đương 1:1; build SDK và linked-on-or-after có thể ảnh hưởng | Không copy quy tắc Android sang iOS. |
| Phiên bản OS tối thiểu hỗ trợ | **minSdk** | **Deployment target** | Guard/cách hỗ trợ API trên máy cũ. |
| Compiler/build tools | AGP, Gradle, JDK, Kotlin/KSP | Xcode, Swift compiler, linker, SPM | Source/build reproducibility. |
| UI/framework libraries | AndroidX, Compose BOM, Material | SwiftUI/UIKit SDK, Swift Packages | API migration và behavior riêng. |
| App phát hành | versionCode/versionName và variant | build number/marketing version + scheme | So theo build chính xác. |
| Backend API contract | schema version, feature flags | schema version, feature flags | Support old clients khi rollout. |

### 4.1. Android compileSdk không tự bật mọi target behavior

**compileSdk=36** cho phép biên dịch với Android 16 API, nhưng **targetSdk vẫn có thể là 35** trong giai đoạn di trú (nếu chính sách distribution cho phép). Khi app chạy trên **Android 16**, những thay đổi áp cho **all apps** vẫn xảy ra dù target thấp. Ngược lại, thay đổi target-gated thường đợi target đạt ngưỡng; cần đọc tài liệu của từng change. <https://developer.android.com/about/versions/16/behavior-changes-all>

### 4.2. minSdk và compileSdk làm hai việc khác nhau

Tăng **minSdk** có thể loại người dùng đang chạy Android cũ khỏi các bản update mới; tăng **compileSdk** không tự làm việc đó. Nếu gọi API chỉ có từ Android 14 mà minSdk thấp, compiler có thể build, nhưng code cần **runtime availability guard/fallback** để tránh NoSuchMethod/NoClass errors.

### 4.3. iOS deployment target không tự nâng khi dùng SDK mới

Build bằng iOS SDK mới vẫn có thể hỗ trợ deployment target cũ nằm trong phạm vi toolchain cho phép, nhưng code gọi API mới cần **#available** hoặc fallback. Khi tăng deployment target, nhóm **chủ động thay tập người dùng có thể cài bản mới**; việc này khác với API mới được bổ sung cho developer. Xem [Running code on a specific OS version](https://developer.apple.com/documentation/xcode/running-code-on-a-specific-version/).

## 5. Lịch kiểm nguồn chính thức và mức độ tin cậy

**Ưu tiên nguồn chủ quản, có phiên bản và ngày thay đổi rõ.** Không lấy bài blog chưa rõ OS/build làm authority khi phát hành sản phẩm.

| Nguồn | Tín hiệu | Khi kiểm |
|---|---|---|
| Android release notes + behavior changes **all apps** | Hành vi OS tác động mọi target | Mỗi Developer Preview/beta/stable OS, trước tăng coverage. |
| Android behavior changes **targeting X+** | Hành vi bật theo target SDK | Trước PR tăng target và khi Play nâng target requirement. |
| Android SDK API diffs, API reference, Jetpack notes | New/deprecated/removed API, library behavior | Khi tăng compileSdk/dependency. |
| Android Studio/AGP/Kotlin/Gradle notes | Build, compiler, linter, packaging changes | Trước cập nhật toolchain/CI. |
| Xcode release notes + Apple framework docs | SDK/compiler, platform issues, known limitations | Mỗi bản Xcode cập nhật/build submission. |
| Apple SDK availability/API diffs, Swift evolution | Introduced/deprecated/unavailable, language behavior | Khi nâng SDK/Swift language mode. |
| Google Play policy/target API requirements | Upload/visibility rules | Theo thời điểm yêu cầu bắt buộc. |
| App Store Connect upcoming requirements | Xcode/SDK minimum upload | Theo thời điểm yêu cầu bắt buộc. |
| Vendor SDK release notes/changelog/advisories | Breaking SDK/ABI, privacy/security | Mỗi dependency upgrade/security advisory. |
| Internal crash/ANR/telemetry/support | Dấu hiệu lỗi thực tế theo OS/build | Sau rollout và hàng tuần. |

### 5.1. Một tín hiệu cần bằng chứng gốc

Mỗi bản ghi nên có **URL chính thức, ngày đọc, doc version/section, behavior trigger, deadline, affected versions** và owner. Nếu nguồn là beta, ghi **PREVIEW/PROVISIONAL**, không dùng làm bằng chứng cuối cho stable release; theo dõi thay đổi giữa beta→stable.

### 5.2. Không chỉ subscribe một feed duy nhất

Release notes của Android OS không thay changelog của **AndroidX/Kotlin**, và Xcode notes không thay **Swift Package/third-party SDK**. Các công cụ notification/RSS/issue tracker giúp nhắc lịch, nhưng người chịu trách nhiệm vẫn phải **triage theo product impact**.

### 5.3. Nếu không xác minh được thông tin mới

Ghi **UNVERIFIED / NEEDS_SOURCE** và chủ sở hữu tìm tài liệu chính thức. Không chép một giá trị target deadline từ bài tổng hợp không đề ngày rồi coi nó là sự thật bất biến; requirement kho ứng dụng có thể thay theo năm/đối tượng app.

## 6. Sổ đăng ký SDK Change Register

~~~yaml
id: SDK-AND-EDGE-001
isSynthetic: true
platform: Android
sourceType: OFFICIAL_TARGET_BEHAVIOR
sourceUrl: https://developer.android.com/about/versions/15/behavior-changes-15
sourceCheckedAt: "2026-12-15"
trigger:
  os: "Android 15+"
  targetSdkAtLeast: 35
  feature: "system bars / edge-to-edge"
impact:
  journeys: ["home-list", "editor-save", "keyboard-open"]
  risk: HIGH
  userVisible: true
owner: mobile-android-team
state: TRIAGED
compatibilityTests: ["E05", "E06", "E07"]
deadlineType: INTERNAL_RELEASE_CANDIDATE
evidence: NOT_EXECUTED
~~~

Đây là **YAML minh họa nằm trong Markdown**, không phải file metadata được giao và không phải issue thật. Trong dự án, register có thể là bảng/issue tracker với **ID ổn định**, mỗi record một thay đổi, có link tới test result và run metadata.

### 6.1. Phân biệt ngày phát hiện và ngày bắt buộc

**PublishedAt**, **DetectedAt**, **ReviewBy**, **FixBy**, **StoreDeadline** và **RolloutAt** không đồng nghĩa. Một thay đổi platform có từ vài tháng trước nhưng team vừa phát hiện không phải “tin mới”; ngược lại yêu cầu upload trong tương lai là **deadline external** phải được lên kế hoạch trước.

### 6.2. Không đóng record chỉ vì compiler xanh

Trạng thái gợi ý: **NEW → VERIFIED → TRIAGED → IN_PROGRESS → TESTED → APPROVED → MONITORING → CLOSED**, hoặc **DEFERRED_WITH_RISK_ACCEPTANCE**. Khi một test bị BLOCKED do thiết bị chưa sẵn, record chưa được TESTED; không chuyển CLOSED chỉ vì merge PR.

### 6.3. Truy nguyên giữa các artifacts

Một record có thể liên kết **changelog, code diff, issue, migration PR, unit/UI tests, beta run, RC run, release version và telemetry dashboard**. IDs nên được giữ qua nhiều release thay vì mỗi lần nâng Xcode lại copy cảnh báo thành một issue mới không liên quan.

## 7. Tác động nào cần ưu tiên?

Gợi ý dùng hai chiều **mức độ ảnh hưởng người dùng** và **khả năng xảy ra trên tập thiết bị/app build**; thêm **deadline** và mức độ có thể khôi phục.

| Loại ảnh hưởng | Ví dụ | Ưu tiên điển hình |
|---|---|---|
| Security/privacy/data integrity | Lộ ghi chú sau account switch, mất offline drafts, sai authorization | **P0/P1** tùy mức độ, không chờ số warning. |
| Core interaction blocked | Save che dưới navbar, Back không về đúng route, login không vào app | **P1** khi scope đáng kể. |
| Crash/ANR/background reliability | SDK startup crash, scheduler tác vụ sai | **P1/P2** theo cohort. |
| Accessibility/regulatory | Screen reader không đọc trạng thái, form mất focus | **P1/P2** theo tác động. |
| Noncritical UI regression | Icon lệch nhẹ trên một device profile | **P3** có thể theo dõi. |
| Deprecated API còn hoạt động | Warning không ảnh hưởng runtime hiện tại | **Triaged** với kế hoạch thay đúng mốc. |
| Distribution deadline approaching | Không thể upload bản bảo mật tiếp theo | **P1** dù chưa có bug runtime. |

**Đây là mức ưu tiên minh họa**, không phải policy tất cả tổ chức. Một warning deprecated của thư viện cryptography có security advisory có thể trở thành P0; một thay đổi system bar ảnh hưởng người dùng ít có thể P2. Ghi lý do **user impact + exposure + rollback risk + deadline**, không gán P0 cho mọi warning.

## 8. Android: hành vi áp dụng cho mọi app và hành vi phụ thuộc target

Android chia behavior changes theo **all apps running on Android X** và **apps targeting Android X+**. Nếu chỉ xem trang target-gated, có thể bỏ sót thay đổi áp cho app cũ khi thiết bị đã nâng OS. Ngược lại, nếu chỉ test OS mới mà không nâng target, có thể không thấy một breaking change sẽ xuất hiện khi Play yêu cầu target mới.

| Change group | Runtime OS | targetSdk | Khi nào kiểm |
|---|---|---|---|
| All-app behavior | Đạt version OS có thay đổi | Có thể bất kỳ | Khi thiết bị người dùng nâng OS, ngay cả app binary cũ. |
| Target-gated behavior | OS hỗ trợ change | Đạt threshold quy định | Khi tăng target và chạy trên OS tương ứng. |
| Compile-time/API availability | SDK compiler thấy symbol | Không nhất thiết target threshold | Khi code dùng API mới hoặc symbol deprecated/removed. |
| Library behavior | Phiên bản thư viện/runtime và cấu hình | Có thể không liên quan target | Khi đổi dependency/BOM/Swift Package. |
| Compatibility test override | Lab device có compat framework hỗ trợ | Theo giới hạn flags/debuggable | Để cô lập nguyên nhân; **không** là release config. |

### 8.1. Ví dụ Android 16: có hai danh sách phải đọc

Android 16 (API 36) có trang [all apps](https://developer.android.com/about/versions/16/behavior-changes-all) với thay đổi như **JobScheduler quota optimizations** áp cho apps chạy trên OS mới. Trang [apps targeting 16+](https://developer.android.com/about/versions/16/behavior-changes-16) nêu thay đổi **edge-to-edge opt-out, predictive back, adaptive layout trên màn hình lớn**. Trước tăng target, đọc **cả hai** và thử trên Android 16; trên OS cũ, một số change có behavior khác.

### 8.2. Biên phiên bản là điều kiện đồng thời

Ví dụ **edge-to-edge trên Android 15 target 35** phải xét **runtime Android 15+ và target 35+**. Không viết “mọi máy Android 14 lập tức áp Android 15 system bar policy” hoặc “target 35 chạy Android 15 sẽ luôn render giống Android 14”. Mô tả **OS/target threshold cụ thể** cùng exceptions khi có.

### 8.3. Không phải tất cả thay đổi đều có compat toggle

Một số Android behavior changes có **compatibility change ID**, cho phép toggle trong lab theo giới hạn OS/debuggable. Nhiều thay đổi **không thể** toggle hoặc bị hạn chế vì bảo mật; phải thiết kế tests trên OS/build thật. Không dùng compat toggle như production mitigation mặc định.

## 9. Android 15 target 35: edge-to-edge và insets

Android 15 (API 35) áp **edge-to-edge enforcement** cho app target Android 15 khi chạy trên Android 15 trở lên; UI có thể vẽ sau status/navigation bars và content bị che nếu không xử lý insets. Việc cũ dùng **window status/navigation bar colors** có deprecation/no-op hoặc khác tác dụng theo loại navigation và API version. Xem [Android 15 behavior changes](https://developer.android.com/about/versions/15/behavior-changes-15).

### 9.1. FieldNotes Editor có nút Lưu ở cuối

Giả định màn editor có **Bottom SaveBar** cao 56dp, người dùng mở keyboard và bấm Lưu. Trước nâng target, parent đã tự chừa navbar; sau đổi target và edge-to-edge, SaveBar có thể nằm dưới navigation area nếu app chưa áp **WindowInsetsCompat/Compose WindowInsets** đúng.

~~~mermaid
flowchart TD
    A["target 34 + Android 15: compatibility mode"] --> B["target 35 + Android 15"]
    B --> C{"UI xử lý system bars/IME insets?"}
    C -- "Có, mỗi edge có owner" --> D["SaveBar hiển thị, tappable"]
    C -- "Không" --> E["SaveBar bị che/không nhận tap"]
    E --> F["Sửa container insets + scroll + hit tests"]
    F --> D
~~~

### 9.2. Compose không chỉ thêm imePadding vào mọi view

Trong Compose, **Scaffold** và Material components có thể đã cung cấp windowInsets/padding. Nếu app thêm **imePadding/navigationBarsPadding** ở nhiều ancestor không có chính sách consume, nội dung có thể bị đẩy lên quá xa (double inset). Cần xác định **chủ sở hữu từng inset** và kiểm screenshot **keyboard ẩn/hiện, gesture/3-button navigation, orientation và font lớn**.

### 9.3. Views dùng WindowInsetsCompat

Một hướng thường dùng là **ViewCompat.setOnApplyWindowInsetsListener** cho root/action container, tính padding từ **WindowInsetsCompat.Type.systemBars()** hoặc **Type.ime()** theo layout policy; không hardcode 24dp/280dp cho mọi máy. Cẩn trọng khi **lấy inset lớn nhất hay cộng**: tuỳ API và cách layout, IME bottom có thể bao vùng navigation. Test **action vẫn tappable** quan trọng hơn chỉ so padding.

### 9.4. Không biến workaround thành quyết định dài hạn

Android 15 có lựa chọn opt-out edge-to-edge trong một số trường hợp, nhưng với Android 16 target 36 trên Android 16, **windowOptOutEdgeToEdgeEnforcement bị vô hiệu**. Vì vậy “opt-out cho qua RC này” cần có **owner, thời hạn, migration ticket** và không thay test xử lý insets thực. <https://developer.android.com/about/versions/16/behavior-changes-16>

## 10. Android 16 target 36: predictive back và callback cũ

Với app target Android 16 trên Android 16+, predictive back system animations bật theo mặc định; đường đi **Activity.onBackPressed** và xử lý **KEYCODE_BACK** cũ không còn được gọi/phân phối như trước trong bối cảnh tài liệu mô tả. Nếu app dùng hai cơ chế này để lưu draft hoặc hiện dialog “Bỏ thay đổi?”, có thể mất logic dù UI vẫn chạy. Xem [Android 16 target behavior](https://developer.android.com/about/versions/16/behavior-changes-16).

### 10.1. Dùng API điều hướng có hỗ trợ

Với AndroidX Activity/Compose, sử dụng **OnBackPressedDispatcher, BackHandler** và các API predictive-back thích hợp theo phiên bản AndroidX. Điều hướng và save-state cần được điều phối **trong navigation state machine**, không gắn business commit vào việc nhận một key event duy nhất.

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable

@Composable
fun DraftEditor(
    hasUnsavedChanges: Boolean,
    requestExitConfirmation: () -> Unit,
    navigateBack: () -> Unit
) {
    BackHandler(enabled = true) {
        if (hasUnsavedChanges) {
            requestExitConfirmation()
        } else {
            navigateBack()
        }
    }
    // Render editor, dialog state do ViewModel/route owner quản lý.
}
~~~

**Code là skeleton không có ViewModel/Navigation setup**, chỉ minh họa chuyển khỏi override key event. Khi cần **predictive-back animation progress**, có API tương ứng theo AndroidX version; đừng dùng callback thông thường để tuyên bố đã tích hợp animation tương tác. Các hành vi cần test gồm **Back gesture, Back button trên 3-button navigation, deep link, nested routes, unsaved draft, process death**.

### 10.2. Temporary opt-out có giới hạn

Android cung cấp **android:enableOnBackInvokedCallback="false"** như một escape hatch tạm thời trong các điều kiện được tài liệu nêu. Không dùng nó để giữ mã cũ vô thời hạn; lên migration plan và thử lại khi nâng AndroidX/toolchain.

### 10.3. Vì sao unit test điều hướng chưa đủ?

Một unit test gọi **navigateBack()** trực tiếp có thể PASS, nhưng trên Android 16 target36 **callback cũ không được kích hoạt** khi người dùng vuốt. Cần **UI/device test gửi thao tác Back thực** và xác minh dialog/save/route, không chỉ test một hàm.

## 11. Android 16 target 36: màn hình lớn và resize

Android 16 có thay đổi đối với **orientation/resizability/aspect-ratio restrictions** trên màn lớn **smallest width từ 600dp** cho các app target36 trong các trường hợp được tài liệu mô tả. Một app cũ ép portrait hoặc không resize có thể bị chạy ở kích thước khác trên tablet/foldable. Có **exception và temporary opt-out** cho những app thuộc diện hỗ trợ; không dựa vào opt-out lâu dài. <https://developer.android.com/about/versions/16/behavior-changes-16>

### 11.1. Những luồng FieldNotes dễ lỗi

Editor hai cột trên tablet, toolbar Save ở cạnh phải, dialog nhập tiêu đề, map picker và keyboard. Nếu app tính width/height một lần trong onCreate rồi cache, **window resize/multiwindow** có thể để node ngoài vùng hiển thị hoặc khiến dữ liệu nhập bị mất khi Activity recreate.

### 11.2. Test theo window class thay vì chỉ model

Kiểm **phone portrait/landscape**, **tablet >=600dp**, **split-screen/fold/unfold**, **font scaling**, **external keyboard** và **IME** theo scope. Không chỉ dựa vào orientation attribute; thiết kế adaptive layout, lưu UI state bằng ViewModel/SavedStateHandle hoặc state restoration theo contract.

### 11.3. Không nhầm điều kiện áp cho mọi thiết bị

Tài liệu Android 16 nêu exceptions như **games, user override, sw<600dp** và temporary escape hatch. Một số tài liệu phiên bản tương lai có thể bỏ opt-out; khi kế hoạch tới target mới, đọc lại changelog năm đó. Test case phải ghi **display smallest width** và target, không gắn nhãn đơn giản “Android 16 luôn phá portrait”.

## 12. Android 16 all-app: JobScheduler và periodic work

Một phần thay đổi quota/scheduling áp với **mọi app chạy Android 16**, không đợi nâng target. Với Android 16 target, một số behavior **scheduleAtFixedRate** sau thời gian process ở lifecycle không hợp lệ cũng khác: không replay tất cả missed executions theo cách cũ. Vì vậy xử lý sync offline không thể dựa vào “mỗi khoảng 5 phút chắc chắn chạy đúng một lần”.

### 12.1. Tại sao scheduler là hợp đồng best-effort?

**WorkManager/JobScheduler** có quota, Doze, standby bucket, pin/thermal và OS controls. Người dùng cần **lưu ghi chú ngay** thì phải commit vào local DB, còn background sync nên **idempotent, resumable, không phụ thuộc số lần callback**. Không được tạo ra “đã đồng bộ” chỉ vì job được schedule.

### 12.2. Định nghĩa bug report đúng

“Đặt WorkManager mỗi 15 phút nhưng sau cập nhật không thấy job đúng 15 phút” chưa tự chứng minh regression vì periodic work không bảo đảm thời điểm chính xác. Ghi **expected OS contract, constraints, enqueue/execute timestamps, standby state, device OS, quota reason**, và kiểm eventual sync khi điều kiện cho phép.

### 12.3. Phân biệt actual framework behavior với tài liệu hướng dẫn

**scheduleAtFixedRate** trong tài liệu Android 16 target behavior không đồng nhất với chính sách **WorkManager periodic execution**; đừng áp một change ID cho hai scheduler khác nhau. Chỉ kết luận khi biết code thực sự gọi **API nào**.

## 13. Những thay đổi quyền truy cập không gây compile error

Android có các mốc permission thay đổi theo OS/target và tính năng. Ví dụ **Android 13 (API 33)** đưa vào quyền runtime **POST_NOTIFICATIONS** cho app notifications, với exceptions và timing khác nhau theo target. App gọi NotificationManager như trước vẫn build nhưng user có thể từ chối thông báo. <https://developer.android.com/develop/ui/views/notifications/notification-permission>

### 13.1. Đường kiểm thử bắt buộc

**Fresh install, upgrade from older app, granted, denied, revoked in Settings, permission prompt timing, user taps notification, deep link**. Một test chỉ grant permission bằng adb trước khi mở app sẽ bỏ sót luồng từ chối của người dùng thật.

### 13.2. Quyền khác nhau với Android version và app target

Không áp logic “mọi máy Android 12 cũng cần POST_NOTIFICATIONS runtime permission” hoặc “người dùng cũ luôn phải thấy dialog ngay”. Ghi cụ thể **OS API, target SDK, install/upgrade path và hiện trạng permission**.

### 13.3. iOS cũng cần ma trận quyền riêng

iOS UserNotifications có authorization states **notDetermined, denied, authorized, provisional, ephemeral** theo availability. App phải xử lý permission state qua API được hỗ trợ; một OS update có thể đổi prompt/UX hoặc permission requirement mà source vẫn compile. **Không dùng permission granted trong test làm bằng chứng denied path đúng.**

## 14. Android foreground services: thay đổi policy và use case

Android 14 (API 34) và các phiên bản sau tăng yêu cầu về **foreground service types, permissions, background start restrictions và runtime exceptions** cho những trường hợp cụ thể. Android 15 tiếp tục giới hạn một số FGS bắt đầu từ **BOOT_COMPLETED** theo target/version. Xem [Android 14 behavior changes](https://developer.android.com/about/versions/14/behavior-changes-14) và [Android 15 behavior changes](https://developer.android.com/about/versions/15/behavior-changes-15).

### 14.1. Một lỗi maintenance thường gặp

Ứng dụng tracking tuyến đường dùng location foreground service, nhưng khi nâng target, service không khai báo đúng type/permission hoặc được khởi chạy không đúng lifecycle. Trên lab target cũ còn chạy, target mới có thể throw exception hoặc bị hạn chế. Cần **đọc yêu cầu của từng FGS type**, tránh chuyển bừa sang generic long-running service.

### 14.2. Không dùng FGS để lách background quotas

Foreground service chỉ dành cho tác vụ đủ điều kiện **thực sự được user nhận biết và cần ưu tiên**, với thông báo/permissions tương ứng. WorkManager/JobScheduler xử lý nhiều tác vụ deferrable. Khi upgrade, kiểm **permission revocation, notification state, reboot, app background/foreground, battery saver** và cleanup/cancel.

### 14.3. Pinpoint root cause trước khi đổi API

Nếu sync job ngừng, xem **OS restrictions, scheduler quota, background network state, worker constraints, FGS type, target-specific enforcement**. Đổi tất cả thành service chạy liên tục thường tăng battery drain, vẫn có thể bị OS chặn và gây policy violation.

## 15. Android Kotlin/Java deprecation: thông báo và thay thế

Trong Java có **@Deprecated** và documentation **@deprecated**; trong Kotlin, annotation **@Deprecated** có thể chỉ định **message, ReplaceWith và DeprecationLevel.WARNING/ERROR/HIDDEN**. Level HIDDEN thường làm symbol không hiện hữu khi biên dịch source dùng version đó, trong khi binary compatibility phụ thuộc thư viện/bytecode. Dự án phải đọc **release notes và migration guide của library**.

### 15.1. Ví dụ API nội bộ FieldNotes

~~~kotlin
data class Note(val id: String, val title: String)

class NotesRepository {
    fun listByOwner(ownerId: String): List<Note> {
        // Repository thật phải lọc owner và trả local source of truth.
        return emptyList()
    }

    @Deprecated(
        message = "Must scope query by ownerId; migrate to listByOwner",
        replaceWith = ReplaceWith("listByOwner(ownerId)"),
        level = DeprecationLevel.WARNING
    )
    fun listAllUnsafe(): List<Note> {
        // Chỉ là stub; không dùng để đọc production cache của user khác.
        return emptyList()
    }
}
~~~

**ReplaceWith ở ví dụ mang tính hướng dẫn, không thể áp tự động nếu caller chưa có ownerId**. Một code fix tự động không được bỏ bước lấy session/owner đúng chỉ để hết warning. Sau khi tất cả call sites di trú, nhóm có thể tăng deprecation severity trong library nội bộ theo policy và cuối cùng loại API trong major-version breaking change.

### 15.2. Không suppress warning thay cho migration

**@Suppress("DEPRECATION")** có thể hợp lệ khi dùng API cũ cần hỗ trợ một OS/library version với lý do rõ, nhưng phải có **issue ID, thời hạn và test**; suppress toàn project sẽ che thêm các cảnh báo quan trọng mới.

### 15.3. Binary compatibility và dependency graph

Thư viện A mới thay một method có thể build ứng dụng nhưng **SDK B biên dịch trước vẫn gọi signature cũ**, gây **NoSuchMethodError** hoặc tương đương lúc runtime. Kiểm dependency graph, ABI compatibility và integration tests; không chỉ tìm text tên method ở source app.

## 16. Guard Android API theo runtime, không theo compileSdk

Ví dụ một platform API **được giới thiệu từ API 33**, app minSdk thấp hơn cần guard khi chạy. Với Android, **Build.VERSION.SDK_INT** là OS API thực, khác compileSdk và targetSdk.

~~~kotlin
import android.os.Build
import androidx.annotation.ChecksSdkIntAtLeast

object PlatformAvailability {
    @ChecksSdkIntAtLeast(api = 33)
    fun supportsApi33(): Boolean =
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
}

fun choosePathForApi33(
    newPath: () -> Unit,
    oldPath: () -> Unit
) {
    if (PlatformAvailability.supportsApi33()) {
        newPath()
    } else {
        oldPath()
    }
}
~~~

**Code skeleton minh họa guard**, không gọi API mới cụ thể; nó không chứng minh newPath chỉ chứa API 33 vì callbacks có thể tham chiếu symbol cần guard riêng. Kotlin/Java compiler có lint **NewApi/RequiresApi**, và **@RequiresApi** báo contract cho caller, **không tự tạo fallback runtime**.

### 16.1. Không dùng targetSdk để kiểm API tồn tại

Nếu thiết bị chạy Android 12 (API 31) nhưng app target36, API chỉ có từ API33 vẫn không tồn tại. Guard theo **SDK_INT** khi cần platform availability; targetSdk dùng để phân biệt **hành vi target-gated**, không thay SDK_INT.

### 16.2. Behavior khác API presence

Một API có thể tồn tại từ API26 nhưng policy background mới chỉ áp khi target34/35. **SDK_INT >= 26** chỉ đủ để biết symbol khả dụng, **không** biết permission/scheduling hiện đang cho phép. Phải kết hợp **OS version, target behavior, runtime permission, foreground/background state** theo tài liệu.

### 16.3. Không đặt guard chỉ để tránh test máy cũ

Đường fallback phải đảm bảo mục tiêu người dùng trong phạm vi **minSdk**. Nếu feature không thể hỗ trợ an toàn trên OS cũ, có thể disable có thông báo và cân nhắc nâng minSdk theo dữ liệu người dùng, nhưng không crash hoặc gọi API thiếu rồi chờ exception.

## 17. Android Lint và compiler warnings: phát hiện sớm, không chứng minh runtime

**Android Lint** có các kiểm tra như **NewApi, InlinedApi, Deprecated** và nhiều nhóm khác cho source, manifest, resources. Nhiều cảnh báo chỉ xuất hiện khi bộ tooling mới có rule phù hợp, nên **nâng Android Gradle Plugin/Lint** có thể làm số warning tăng mà source không đổi. Xem [Android Studio Lint](https://developer.android.com/studio/write/lint).

### 17.1. Đưa Lint vào CI thay vì chỉ IDE

~~~bash
# Ví dụ dự án có module app và Gradle wrapper hợp lệ:
./gradlew :app:lintRelease

# Nếu dự án dùng task testReleaseUnitTest:
./gradlew :app:testReleaseUnitTest
~~~

**Lệnh là ví dụ để chạy trong dự án thực**, **không thực thi tại STEP 4**. Tên task tùy Android plugin/flavor. Lint có thể chỉ kiểm một variant mặc định nếu không chọn đúng task; build acceptance cần dùng **release artifact/merged manifest** để tránh bỏ sót permission và resource overrides.

### 17.2. Quản lý baseline cảnh báo

Tổ chức có thể dùng **Lint baseline** cho nợ kỹ thuật cũ, đặt **new-warning budget = 0** hoặc tăng severity với các rule quan trọng. Baseline không phải “xóa hết lỗi”; mỗi warning nặng cần **owner, risk, deadline và test**. Khi toolchain đổi khiến rule mới xuất hiện, phân loại **new findings vs existing violations**, không tự suppress hàng loạt.

### 17.3. Kiểm binary/resource cuối cùng

Một manifest source có thể ghi targetSdk35, nhưng **Gradle variant configuration và manifest merge** quyết định artifact cuối. Đọc **build outputs/merged manifest**, kiểm versionCode/signing configuration và thông số SDK của **APK/AAB thực được phát hành**. Không xem việc IDE tô vàng API là toàn bộ bằng chứng.

## 18. Android Compatibility Framework: thử thay đổi riêng lẻ trong lab

Android cung cấp cơ chế **App Compatibility Changes** trong Developer options và lệnh ADB trên thiết bị hỗ trợ, giúp bật/tắt một số **compat change IDs** để cô lập behavior trước khi nâng target. Đây là **công cụ chẩn đoán**, không phải chính sách được dùng trên thiết bị khách hàng. Xem [Android compatibility framework tools](https://developer.android.com/guide/app-compatibility/test-debug).

### 18.1. Quy trình hợp lệ

~~~bash
# Trong lab, thay PACKAGE_NAME và CHANGE_ID bằng giá trị chính thức.
# Có giới hạn theo build type/debuggable và loại change.
adb shell am compat enable CHANGE_ID PACKAGE_NAME
adb shell am compat disable CHANGE_ID PACKAGE_NAME
adb shell am compat reset CHANGE_ID PACKAGE_NAME
~~~

**Không chạy lệnh minh họa trên sản phẩm thật hoặc thiết bị khách hàng.** Công cụ có thể **kill app khi override change** để đảm bảo hiệu lực, làm thay lifecycle test; ghi rõ điều đó trong run. Không dùng toggle để né các security changes chỉ vì một test cũ thất bại.

### 18.2. Thí nghiệm có nhóm đối chứng

Với một behavior change có thể toggle, dựng **same OS, same target, same app build, same user flow**, lần một **compat change enabled**, lần hai **disabled**. Nếu test fail chỉ khi enabled, điều đó **hỗ trợ giả thuyết** change ảnh hưởng, nhưng vẫn cần code fix và real target/OS tests. Không biến compat override test PASS thành chứng nhận runtime production.

### 18.3. Không phải mọi flag đều cho phép toggle

Android giới hạn theo **user build/beta, app debuggable, change target-gated hay all-app**. Nếu ADB báo không thể toggle, ghi **NOT_SUPPORTED**, không cố vòng qua bảo vệ hệ thống. Test OS thật vẫn là bắt buộc.

## 19. Dependency upgrades và toolchain: dependency matrix là sản phẩm

Hệ sinh thái Android gồm **Gradle, Android Gradle Plugin, JDK, Kotlin compiler, KSP/KAPT, Compose Compiler, AndroidX/Compose BOM và third-party SDKs**. Một thay đổi Gradle plugin có thể yêu cầu **JDK version khác**; Kotlin version có thể tác động Compose compiler/metadata; thư viện native có thể yêu cầu NDK ABI hoặc minSdk cao hơn.

### 19.1. Đặt thứ tự thay đổi có thể truy nguyên

1. Lập danh sách **toolchain hiện tại** và phiên bản hỗ trợ trên CI/dev Macs/build agents.
2. Đọc compatibility matrix chính thức của **AGP/Gradle/JDK/Kotlin/Compose** theo bản dự kiến.
3. Nâng **một nhóm phụ thuộc hợp lý** tại một thời điểm, chạy compiler/lint/automated tests.
4. Đánh giá **transitive dependencies, minimum SDK, ABI, manifest merge, ProGuard/R8 rules và native libraries**.
5. Mới nâng **target SDK**/runtime-specific flags khi toolchain đủ và test matrix sẵn sàng.

**Không có thứ tự cứng cho mọi dự án**: một security patch SDK cần nâng song song AndroidX và AGP có thể gộp theo dependency requirement; điều quan trọng là có **known-good baseline và nguyên nhân rõ** nếu lỗi xuất hiện.

### 19.2. Đọc đúng migration notes của thư viện

Một thư viện đổi **package/class name** tạo compile error; một bản nâng thay **caching, retry, cancellation, lifecycle owner, nullability** có thể giữ source compile nhưng đổi hành vi. Cần test ngay các luồng liên quan: **login refresh**, **offline outbox**, **background sync**, **navigation**, **permissions**, **error retry/backoff**.

### 19.3. Không chạy dynamic latest trong production builds

Pin dependency versions và lockfiles tương ứng, xây **reproducible builds**, ghi checksums/SDK release versions. Nếu CI tự lấy bản mới nhất mỗi đêm và build thất bại, sẽ rất khó xác định library nào thay. Dùng bot dependency PRs có changelog/test gates thay vì tự nâng không kiểm soát.

## 20. iOS: deprecation và availability qua Swift

Trong Swift, **@available** có thể mô tả **introduced, deprecated, obsoleted và renamed/message** theo OS platform. **#available(iOS X, *)** kiểm runtime OS để chọn nhánh API mới hoặc fallback. Một API mới có trong Xcode SDK không có nghĩa nó có trên iOS cũ đang chạy.

### 20.1. API wrapper nội bộ với deprecation

~~~swift
import Foundation

struct NoteSummary {
    let id: String
    let title: String
}

protocol NotesStore {
    func listForActiveOwner() async throws -> [NoteSummary]
}

@available(
    *,
    deprecated,
    message: "Use NotesStore.listForActiveOwner; never read all users' notes"
)
func listAllNotesLegacy() -> [NoteSummary] {
    // Stub-only cho ví dụ. Không đọc dữ liệu production.
    return []
}
~~~

**Deprecation attribute** giúp cảnh báo caller nhưng không tự sửa logic và không chứng minh API đã bị loại khỏi binary. Trong thư viện nội bộ, bạn có thể đưa **renamed** vào khi replacement cùng semantics; nếu API mới đổi signature và security invariant, hãy **giải thích migration** thay vì gợi ý fix-it không an toàn.

### 20.2. Guard API iOS mới với fallback

~~~swift
import Foundation

enum PhotoPickerStrategy {
    case modernSystemPicker
    case legacyCompatibleFlow
}

func pickerStrategy() -> PhotoPickerStrategy {
    if #available(iOS 16.0, *) {
        // Đây là quyết định minh họa theo version, không khẳng định
        // mọi ảnh-picker API được giới thiệu tại iOS 16.
        return .modernSystemPicker
    } else {
        return .legacyCompatibleFlow
    }
}
~~~

**Đây là policy stub có điều kiện OS giả định**, không phải ví dụ gọi một API PhotoKit cụ thể. Trong code production, lấy **introduced version thực từ Apple API docs** rồi guard cho đúng API đó; không chọn iOS16 chỉ vì enum ghi modern.

### 20.3. #available khác #if

**#available(iOS 16, *)** là runtime availability check theo platform khi code được compile với SDK đủ symbol. **#if os(iOS)**, **#if canImport(Module)** hoặc compile-time flags chọn code khi **build**, không tự đảm bảo API sẽ tồn tại trên máy iOS 15. Một thay đổi chỉ biên dịch ở Xcode 26 nhưng app deployment target iOS 16 có thể yêu cầu guards theo version của API mới hơn.

### 20.4. Deployment target tăng cần quyết định sản phẩm

Nếu tăng từ iOS 16 lên 18, user dùng iOS 16–17 sẽ không nhận được bản mới tương thích; cần xem **active users, crash/security policy, khả năng cập nhật OS, thiết bị không hỗ trợ OS mới và quy trình support**. Không âm thầm tăng minimum OS để bỏ qua bài toán fallback mà không có business approval.

## 21. Xcode mới, SDK mới, Swift language mode: ba thay đổi khác nhau

Một bản Xcode chứa SDK/framework mới, compiler mới và build settings mới. Việc cài Xcode mới **không đồng nghĩa đã nâng deployment target** hoặc **mặc định bật mọi language mode tùy version**. Khi bật **Swift 6 strict concurrency checking/language mode** hoặc đổi build settings, compiler có thể báo **Sendable, actor isolation và data-race** ở các chỗ trước đây không báo.

### 21.1. Bốn phép thử khi nâng Xcode

1. **Baseline build bằng Xcode cũ** và archive/release-like tests đã biết.
2. **Build cùng source bằng Xcode mới**, giữ deployment target và package lock khi có thể; ghi compiler warnings/errors.
3. **Nâng SDK-specific code** nếu cần, test trên **OS cũ và OS mới**, Simulator lẫn physical devices theo scope.
4. **Nâng Swift language mode/strictness riêng** khi có thể để xác định lỗi concurrency là do language setting hay framework behavior.

### 21.2. Migration concurrency không phải xóa cảnh báo vô điều kiện

**@MainActor** cho UI state cần đúng isolation; shared mutable state cần actor/lock/immutable data. Không dùng **@unchecked Sendable** hoặc **nonisolated(unsafe)** tràn lan chỉ để compiler im, vì có thể tạo data races khó tái hiện trên thiết bị. Cần **unit/concurrency tests và Instruments/Thread Sanitizer trong môi trường thích hợp**.

### 21.3. Xcode release notes có known issues

Một lỗi SwiftUI preview hoặc signing sau Xcode update có thể là **tool issue**, không phải API runtime regression. Đọc [Xcode Release Notes](https://developer.apple.com/documentation/xcode-release-notes), phân biệt **known issue/resolved issue** và code change. Nếu lỗi chỉ xuất hiện khi build với compiler mới nhưng không ở runtime binary cũ, chẩn đoán source/toolchain trước.

## 22. iOS: thay đổi behavior không nhất thiết có deprecated attribute

App UIKit/SwiftUI vẫn có thể đổi **scene/window lifecycle, safe area, text metrics, keyboard, navigation/gesture, privacy prompts, background scheduling** sau iOS update. Không chờ compiler warning để mở UI regression tests.

### 22.1. SwiftUI và lifecycle state

**onAppear** không đồng nghĩa “app đã được mở bởi người dùng lần đầu” hoặc “view model chỉ tạo một lần”. Một SwiftUI view có thể bị render/appear lại khi navigation, scene phase hoặc container identity thay đổi; các tác vụ sync cần scope/cancel logic đúng. Khi nâng SwiftUI/SDK, test **background → foreground, multiwindow/iPad, notification deep link, state restoration và account switch**.

### 22.2. UIKit constraints có thể hợp lệ nhưng UI vẫn sai

Khi iOS thay đổi window safe area hoặc kiểu keyboard, constraint neo vào root bottom có thể giải được nhưng button vẫn bị keyboard che. Dùng **Xcode Debug View Hierarchy**, tính **geometry cùng coordinate space** và XCUITest **isHittable → tap → assert action**, không chỉ dựa Auto Layout warnings.

### 22.3. Đường iOS cũ cần chạy trên physical device

Simulator hữu ích cho nhiều OS runtimes, nhưng biometric, background scheduling, push notifications, camera hoặc power/thermal có thể khác thiết bị. Apple khuyến nghị **test release build trên thiết bị thực với nhiều OS/device profiles** khi có thể. <https://developer.apple.com/documentation/xcode/testing-a-release-build>

## 23. Quyền riêng tư và entitlement trên iOS sau khi nâng SDK

Một API mới có thể yêu cầu **Info.plist purpose strings, entitlement, privacy manifest, user consent hoặc runtime behavior** cụ thể. App compile và test trên developer device có thể thành công nhưng App Store review hoặc user flow trên fresh install fail.

### 23.1. Checklist cho mỗi API quyền

| Hạng mục | Kiểm |
|---|---|
| API/framework | Apple docs availability, deprecation, replacement. |
| Info.plist | Purpose string/usage description đúng quyền. |
| Entitlement/capability | Signing/provisioning/support matrix. |
| User state | notDetermined/authorized/denied/limited/revoked theo API. |
| Fresh install vs upgrade | Prompt/previous grants có thể khác. |
| App background | Permission bị đổi khi app paused/killed. |
| Data policy | Dữ liệu chỉ dùng đúng mục đích và retention. |

### 23.2. Không sửa bằng cách xin thêm mọi quyền

Nếu OS nâng dẫn đến permission denied nhiều hơn, nguyên nhân có thể là **prompt timing/UX, user choice hoặc thay đổi permission policy**. Xin quyền mạnh hơn không tự giải quyết, lại tạo privacy risk. Thiết kế degraded mode và chỉ request khi user thao tác cần quyền.

### 23.3. Plugin/SDK có privacy manifest riêng

Một SDK analytics/tracking có thể yêu cầu privacy declarations hoặc bị Store policy ảnh hưởng; quản lý dependency inventory, chính sách thu dữ liệu và supplier documents. Đừng nâng một SDK chỉ vì version mới nếu không biết nó thu thêm dữ liệu nào và quyền/consent tương ứng.

## 24. iOS background tasks và notifications: lịch không phải cam kết tức thì

**BGTaskScheduler, push notifications, background URLSession và app/scene lifecycle** có OS budgets/conditions. Nâng iOS SDK có thể thay tối ưu của scheduler và cách OS kết hợp network/power states. Không thiết kế offline sync như “đúng 15 phút background task sẽ chạy”; lưu local trước, sử dụng server sync eventual và kiểm replay/idempotency.

### 24.1. Test cases quan trọng

**Task scheduled, delayed, expired, cancelled, app force quit, low power, network offline, notification denied/authorized và process relaunch**. Kiểm kết quả cuối cùng thay vì assert callback phải chạy tại một timestamp chính xác khi OS không bảo đảm.

### 24.2. Không lạm dụng background modes

Thêm entitlement/background mode chỉ để lách scheduling có thể bị OS hạn chế hoặc App Review từ chối, tăng pin drain và privacy exposure. Một deprecation/migration cần chọn **API thay thế có cùng user intent**, không đơn giản thay scheduled API cũ bằng vòng lặp timer.

### 24.3. Đồng bộ và tài khoản

Trong lúc app ở background, user có thể logout/switch account hoặc permission bị rút. Tác vụ cũ phải kiểm **session owner/generation**, không ghi cache A vào UI của B; test các callback trễ khi quay foreground sau OS upgrade.

## 25. Theo dõi Xcode/Swift/API availability hiệu quả

Nguồn tham khảo ưu tiên:

- [Apple Xcode Release Notes](https://developer.apple.com/documentation/xcode-release-notes) theo build, bao gồm known/resolved issues.
- [Apple running code on specific OS version](https://developer.apple.com/documentation/xcode/running-code-on-a-specific-version/) hướng dẫn availability guards.
- [Apple testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build) khuyến nghị device/OS test matrix.
- [Apple Developer Documentation](https://developer.apple.com/documentation/) tìm **introduced/deprecated/obsoleted/replacement** của API cụ thể.
- [Swift Evolution](https://www.swift.org/swift-evolution/) cho language proposals, migration/compatibility impact.

### 25.1. Xcode warnings chưa đủ để biết business risk

API UIKit deprecated có thể nằm trong một codepath ít ai dùng, còn thay đổi **scene restoration** không có warning có thể khiến mọi app users bị mất draft khi mở từ notification. Tạo record từ **release notes + code inventory + production journey**.

### 25.2. Phiên bản Xcode đang dùng là một phần dữ liệu test

Ghi **Xcode build/version, iOS SDK, Swift compiler/language mode, deployment target, package resolved versions, signing config và archive identifier**. Nếu crash trên iOS 26 chỉ xuất hiện ở IPA được build bằng Xcode26, không thể tái hiện bằng một IPA khác build với Xcode cũ mà giả định mọi điều kiện giống nhau.

### 25.3. Không suy iOS SDK behavior từ Android targetSDK

Android có cơ chế target-gated behavior rất rõ theo **targetSdkVersion**. Apple có các ngưỡng **linked-on-or-after SDK** cho một số hành vi và app deployment target cho API availability, nhưng **không dùng một field tương đương duy nhất**. Mỗi thay đổi iOS phải đọc release notes/framework docs để xác định điều kiện OS/build/link/entitlement thực tế.

## 26. SDK bên thứ ba: breaking changes có thể nằm ngoài source code

Ứng dụng có thể dùng **Firebase messaging, payment SDK, camera/location plugin, analytics, authentication SDK, map tiles/CDN hoặc health data connectors**. Supplier có thể thay:

1. Package name/API signature hoặc return type.
2. Minimum Android API/iOS deployment target.
3. Kotlin/Swift language mode, AGP/Xcode requirement.
4. Required permissions/entitlements/privacy disclosure.
5. Default caching, retry, callback thread, cancellation.
6. TLS trust/network domain, redirect, certificate handling.
7. Data collection, SDK privacy/security posture.
8. Binary ABI/architecture và build packaging behavior.

### 26.1. SBOM/dependency inventory theo artifact

Dùng **bill of materials/dependency lock** và artifact inspection để biết **version thực đóng gói**, không chỉ version mong muốn trong source. Nếu có nhiều SDK trong một AAB/IPA, dependency graph và native library inventory giúp tìm thư viện gây crash/ANR, security advisory hoặc Play/App Store incompatibility.

### 26.2. Đặt contract tests ở ranh giới SDK

Ví dụ SDK địa điểm trả tọa độ/callback. Tạo **adapter** biến SDK callback thành domain model **LocationFix(age,accuracy,source)**; test **permission denied, approximate location, late callback, cancellation**. Khi đổi SDK mới, giữ **contract tests** và thay implementation, không để UI phụ thuộc trực tiếp mọi API provider.

### 26.3. SDK đa nền tảng không loại bỏ phần native

Flutter/React Native/KMM/other cross-platform vẫn dùng **Android host/manifest/target SDK, iOS runner/Info.plist/deployment SDK, native plugins và store policies**. Một phiên bản Flutter framework mới không tự bảo đảm **Android predictive back, iOS scene lifecycle hay permission prompt** đúng; cần test hai binaries theo platform.

## 27. Store policies: không trộn deadline submission với OS behavior

**Tính đến ngày 15/12/2026**, tài liệu Google Play công bố từ **31/08/2026** các **ứng dụng Android thông thường mới và bản cập nhật** phải target **Android 16/API 36 trở lên**; Wear OS/Automotive/TV/XR có ngoại lệ API khác. Với **existing app availability** có điều kiện riêng và extension window; không áp cùng mức API cho mọi form factor. <https://developer.android.com/google/play/requirements/target-sdk>

Apple quy định từ **28/04/2026** các ứng dụng tải lên App Store Connect phải được build bằng **Xcode 26 trở lên với SDK iOS 26 hoặc platform SDK tương ứng**. Đây là **upload/build SDK requirement**, không đồng nghĩa deployment target phải nâng lên iOS 26 hoặc mọi iPhone người dùng phải cài iOS 26. <https://developer.apple.com/support/upcoming-requirements/requirement-20260428a/>

### 27.1. Hai deadline tác động khác nhau

| Mục | Android Google Play 2026 | Apple App Store Connect 2026 |
|---|---|---|
| Trục chính | **target API level** khi submit app/update (có form-factor exceptions) | **Build with minimum Xcode/SDK** khi upload |
| Thời điểm công bố | **31/08/2026** bắt đầu quy định được dẫn | **28/04/2026** bắt đầu quy định được dẫn |
| Không đồng nghĩa | compileSdk/minSdk hoặc every-user runtime OS | Deployment target hoặc mức iOS tối thiểu người dùng |
| Điều cần test | Android target-gated behavior trên OS tương ứng | New SDK/compiler/link behavior trên các iOS support |
| Nguồn cần kiểm lại | Play policy target API page, Play Console | Apple upcoming requirements, App Store Connect/Xcode notes |

**Các chính sách này có thể thay đổi sau ngày soạn**; khi chuẩn bị bản phát hành tương lai, kiểm **ngày hiệu lực và yêu cầu hiện tại** từ nguồn chính thức thay vì tiếp tục dùng số 2026 như một hằng số vĩnh viễn.

### 27.2. Kế hoạch deadline thực tế

Ghi **policy publication date, enforcement date, exception form, internal code-freeze, RC window và rollback/approval time**. Không đợi ngày cuối mới tăng target: nếu phát hiện crash khi mở notification hoặc Back khi nâng target36, team cần thời gian sửa/test/canary trên thiết bị thật.

### 27.3. Một build hợp lệ với Store vẫn có thể chứa bug

App target36 qua Play validation vẫn có thể fail predictive back hoặc edge-to-edge. IPA build với Xcode26 đủ điều kiện upload nhưng vẫn có thể crash trên iOS phiên bản thấp đang được hỗ trợ. **Distribution compliance là một gate riêng, không thay correctness tests.**

## 28. Fixture FieldNotes: ba bản Android và hai bản iOS

FieldNotes là app ghi chú offline-first **giả định**, có login USER-A, local DB 120 ghi chú, màn Home, Editor với nút Lưu, tác vụ sync và notification mở trực tiếp bản ghi NOTE-101. Mọi account/record/build ID ở đây là **synthetic**, không phải kết quả build/run đã tồn tại.

| Build giả định | Compiler/SDK | Runtime/target | Mục tiêu |
|---|---|---|---|
| **AND-R0** | compileSdk 35 | targetSdk 34, minSdk 26 | Baseline trước tăng target. |
| **AND-R1** | compileSdk 35 | targetSdk 35, minSdk 26 | Kiểm edge-to-edge/insets, permission. |
| **AND-R2** | compileSdk 36 | targetSdk 36, minSdk 26 | Kiểm predictive back, large-screen, all-app changes. |
| **IOS-R0** | Xcode16 / iOS18 SDK | deployment target iOS16 | Baseline để so SDK/toolchain. |
| **IOS-R1** | Xcode26 / iOS26 SDK | deployment target iOS16 | Chấp nhận new SDK/toolchain nhưng vẫn hỗ trợ iOS16. |

**Không giả định** các build này đã được tạo; chúng giúp lý giải tác động của mỗi trục nâng cấp. Apple OS/runtime iOS 16, 18, 26 chỉ là **các cohort mẫu trong bài**, không nói máy khác không được hỗ trợ. Android compile35/target36 như trên chỉ áp cho AND-R2 khi compile SDK đủ symbol/config.

### 28.1. Ma trận hệ điều hành thử nghiệm

| App | OS/device fixture | UI/feature path cần test | Change dự kiến |
|---|---|---|---|
| AND-R0 | Android 14 phone | Save/Back/navigation | Baseline behavior. |
| AND-R0 | Android 16 phone | JobScheduler/outbox | **All-app** changes có thể tác động dù target34. |
| AND-R1 | Android 15 phone | Bottom SaveBar + keyboard | Target35 **edge-to-edge**. |
| AND-R1 | Android 16 phone | Editor/navigation | Target35, không tự áp mọi target36 changes. |
| AND-R2 | Android 15 phone | SaveBar, layout | Target35+ edge-to-edge vẫn đáng kiểm. |
| AND-R2 | Android 16 phone | Predictive Back/unsaved draft | Target36 behavior. |
| AND-R2 | Android 16 tablet sw>=600dp | Rotate/resize/editor state | Large-screen target36 changes. |
| IOS-R0 | iOS 16 phone | Editor/create/sync | Baseline deployment support. |
| IOS-R1 | iOS 16 phone | Availability fallback, login/offline | New SDK build, **old runtime**. |
| IOS-R1 | iOS 26 phone | SwiftUI scene, keyboard, notification | Latest runtime cohort. |

### 28.2. Feature acceptance contract

**READY-FieldNotes-v1** yêu cầu: đúng session owner; Home có list/valid-empty state; user có thể mở Editor và **lưu local**; Back khi có unsaved changes phải đưa ra dialog trước khi rời; Notification deeplink tới đúng NOTE-101 sau kiểm owner; Outbox sync có thể chờ mạng và không tạo trùng.

Đó là **semantic contract** để kiểm behavior, không phải một API/version số. Nếu SDK mới khiến Back không vào callback cũ nhưng user flow vẫn xử lý unsaved changes đúng, migration được xem là thành công theo contract.

### 28.3. Thử nghiệm phải có bản đối chứng

Khi AND-R1 Save bị che trên Android15 nhưng AND-R0 không bị, nghi edge-to-edge target35. Tuy nhiên vẫn phải kiểm **những thay đổi source giữa R0/R1**, OS/device, navigation mode, font scale và IME state. Nếu đồng thời đổi Compose BOM, cần tách influence của BOM trước khi quy lỗi chính thức.

## 29. Triage ba thay đổi FieldNotes theo nguồn và trigger

| Change ID | Loại | Trigger | Affected journey | Hướng migration |
|---|---|---|---|---|
| **CH-AND-01** | Target-gated UI | Android 15+ và targetSdk>=35 | Editor SaveBar/insets | Container xử lý system bars/IME, test tappable. |
| **CH-AND-02** | Target-gated Back | Android 16+ và targetSdk>=36 | Unsaved-draft confirmation | BackHandler/dispatcher/navigation state. |
| **CH-AND-03** | All-app scheduling | Android 16 runtime | Outbox/background sync | Job idempotent, không dựa deadline tuyệt đối. |
| **CH-IOS-01** | Build SDK/toolchain | IOS-R1 Xcode26/iOS26 SDK | Binary build, Swift warnings | Compiler migration, release build/OS tests. |
| **CH-IOS-02** | API availability | IOS-R1 vẫn hỗ trợ iOS16 | New-only UI API | Guard #available, fallback path. |
| **CH-DIST-01** | Distribution requirement | 2026 Store upload target/toolchain | Release publishing | Track Play/API36 và Apple/Xcode26 scope. |

### 29.1. Một record có nhiều tests

**CH-AND-01** cần UI screenshot/hit tests trên **gesture nav/3-button, keyboard hidden/open, fontScale lớn**. **CH-AND-02** cần **Back gesture + unsaved draft dialog**, không chỉ unit calling ViewModel.confirmExit(). **CH-AND-03** cần **offline/time-delayed worker/restart/idempotency**.

### 29.2. Không biến scheduling delay thành data loss

Nếu JobScheduler trì hoãn sync sau Android16 update nhưng local draft vẫn được commit và eventual sync khi điều kiện cho phép, đó có thể là **OS scheduling behavior phù hợp**. Nếu outbox record biến mất hoặc server tạo duplicate, đó là **functional/data-integrity bug** cần ưu tiên, không chấp nhận vì OS “cho phép chạy trễ”.

### 29.3. Code adapters giảm coupling

Ứng dụng nên gom OS-specific behavior ở **PlatformBackCoordinator, PermissionGateway, BackgroundSyncScheduler, StorageAdapter**. Domain layer chỉ biết **SaveDraft, ConfirmExit, SyncPending**, tránh ViewModel gọi trực tiếp API deprecated ở mọi nơi. Adapter phải có **contract tests**, không chỉ đổi tên để hết warning.

## 30. Chấm mức độ tác động theo ma trận rủi ro

**Bảng giả định** cho FieldNotes:

| Change | Ảnh hưởng nếu lỗi (1–5) | Xác suất gặp trong cohort (1–5) | Điểm tích | Giải thích |
|---|---:|---:|---:|---|
| **CH-AND-01** SaveBar che | **5** | **4** | **20** | Người dùng không lưu được trên nhiều Android15+ máy. |
| **CH-AND-02** Back bỏ dialog | **5** | **3** | **15** | Có thể mất draft chưa commit. |
| **CH-AND-03** Sync chạy trễ | **3** | **4** | **12** | Eventual sync có chậm nhưng local draft còn an toàn. |
| **CH-IOS-01** Compiler warnings | **2** | **4** | **8** | Chưa chứng minh runtime bug nhưng tốn migration. |
| **CH-IOS-02** New API không guard | **5** | **2** | **10** | Crash trên một số iOS16 devices nếu code path chạy. |
| **CH-DIST-01** Store submission fail | **4** | **5** | **20** | Không phát hành được bản sửa bảo mật khi gần deadline. |

**Công thức điểm = Severity × Likelihood**, các giá trị **1–5 đều do fixture tự đặt**, không phải xác suất thực hoặc kết luận chuẩn ngành. Điểm 20 không tự bằng P0, cần **blast radius, security, deadline, confidence và recoverability**; score chỉ để ưu tiên điều tra.

### 30.1. Không cộng các risk scores rồi gọi “tổng số lỗi”

**CH-AND-01 và CH-AND-02** là hai behavior changes riêng; điểm 20+15=35 không có đơn vị và không tạo ra “35 bugs”. Mỗi record cần tests/owner/mitigation; nếu muốn portfolio-level risk thì dùng framework governance có trọng số/correlation rõ.

### 30.2. Đặt trigger có thể tái hiện

Record tốt ghi **Android OS ≥15 + targetSdk≥35 + Editor keyboard open** thay vì “Android 15 issue”. Record iOS ghi **Xcode build SDK, deployment iOS16, exact API and introduced version** thay vì “iOS mới crash”. Điều đó giúp điều tra và triển khai targeted regression.

### 30.3. Deadline có thể đẩy việc ít warning lên trước

Distribution rule có thể làm team **không được submit security patch**; dù code hoàn toàn không deprecated, timeline có thể biến migration target SDK thành ưu tiên cao. Giữ lịch **RC, security testing, store review and staged rollout**, không ghép deadline vào mức severity của lỗi runtime.

## 31. Quy trình nâng cấp nhiều bước có thể rollback

~~~mermaid
flowchart TD
    S["Inventory SDK/toolchain/deps + current build"] --> B["Baseline release-like build + tests"]
    B --> N["Read official sources + create change records"]
    N --> P["Plan independent axes + OS/device matrix"]
    P --> U["Update build/compile SDK or library one group"]
    U --> L["Compiler/Lint/unit tests"]
    L --> T{"PASS?"}
    T -- "No" --> F["Fix/adapt/revert group"]
    F --> L
    T -- "Yes" --> V["Increase target SDK / adjust runtime code"]
    V --> R["Device UI/permission/background/offline tests"]
    R --> Q{"Release gate?"}
    Q -- "No" --> F
    Q -- "Yes" --> C["RC artifacts + staged rollout"]
    C --> M["Monitor by OS/build/cohort + rollback plan"]
~~~

### 31.1. Giai đoạn 0: khóa baseline

Ghi **source commit, Android Gradle/AGP/Kotlin versions, compile/target/minSDK, dependency lock, iOS Xcode/SDK/Swift mode/deployment target, artifacts và test results**. Baseline phải chạy được trước khi nâng; nếu baseline đang có lỗi, phân loại nó để không gán nhầm tất cả lỗi cũ cho SDK mới.

### 31.2. Giai đoạn 1: chuyển compiler và fix warnings có chủ đích

Nâng **compile SDK/Xcode SDK** khi cần, sửa **unavailable/NewApi/build errors**, nhưng giữ target/deployment khi phù hợp để giảm số biến. Kiểm Xcode/Gradle release-like archive, signing, lint, unit tests. **Compiler PASS** chỉ là điều kiện vào device tests, không phải cuối migration.

### 31.3. Giai đoạn 2: sửa behavior có thể quan sát

Nâng **target SDK** hoặc chuyển API dependency đã deprecate với **đường code/fallback tách rõ**. Test từng core flow trên OS version bắt buộc. Khi behavior không thể giữ như cũ vì policy OS, thiết kế UX mới có chấp nhận sản phẩm thay vì cố bypass restriction.

### 31.4. Giai đoạn 3: staged rollout và telemetry

Phát RC tới testers/closed track, sau đó tăng rollout theo policy. Theo dõi **crashes, ANR, launch success, navigation failures, drafts lost, sync backlog age, permission-denied rates, UI task completion** tách theo **app build + OS + device cohort**. Nếu phát hiện security/data issue, pause/rollback theo runbook.

## 32. Rollback không phải lúc nào cũng quay code cũ

Rollback binary/target SDK có thể bị hạn chế bởi **Store requirements**, dữ liệu đã **migrate schema**, hoặc backend đã **thay protocol**. Nếu đã phát hành app có schema V5 và client cũ chỉ biết V4, việc quay APK/IPA cũ có thể đọc dữ liệu sai hoặc crash.

### 32.1. Thiết kế forward/backward-compatible local migration

Với Room/SQLite/Core Data/SwiftData, thay đổi schema phải có **migration plan, backup/recovery, downgrade handling**, test với dữ liệu thực tế tổng hợp và old/new clients theo phạm vi. Nếu rollback không thể mở DB mới, ghi **ROLLBACK_BLOCKED_BY_SCHEMA** và chuẩn bị **forward-fix**, không hứa “một nút rollback”.

### 32.2. Feature flag có ích nhưng không thay platform requirement

Feature flag có thể tắt UI tính năng mới, chuyển sang adapter ổn định hoặc giảm sync frequency, nhưng **không** làm Android bỏ enforcement security/target behavior khi app đã target36; cũng không sửa lỗi iOS khi code gọi API chưa có trên runtime cũ. Không dùng flag để bypass permission/authorization.

### 32.3. Trong Store submission deadline

Nếu target SDK thấp không còn upload được, rollback có thể là **bản patch mới vẫn đạt target nhưng tắt feature lỗi**, không phải nộp binary target cũ. Khi Play/App Store không cho downgrade versionCode/build number hay users đã migrate schema, cần **roll-forward plan** và incident response chứ không phụ thuộc rollback giả định.

### 32.4. Giữ artifact/repro để học từ lỗi

Không sửa **FAILED RC-01** thành PASS khi RC-02 fix xong. Tạo new run IDs, giữ logs/OS/SDK/version/commit để so trước–sau; luôn ghi **what changed** giữa các runs.

## 33. Ma trận 56 trường hợp kiểm thử bảo trì SDK

Các **E01–E56 là test design**, không phải 56 lần chạy PASS. Mỗi ca là scenario độc lập với setup/môi trường cần ghi khi chạy. Một test có thể yêu cầu **emulator + physical device**, đặc biệt cho background/permission/push, và không thay được security/data tests.

| Mã | Điều kiện/thay đổi | Expected hoặc câu hỏi cần trả lời |
|---|---|---|
| **E01** | Android app compileSdk36 nhưng target34 | New API symbols compile được; target36 behavior không tự bật hết. |
| **E02** | Android target36 chạy OS API31 | API runtime OS31 vẫn phải guarded; target không tạo API mới. |
| **E03** | Android target34 chạy Android16 | All-app changes vẫn cần review/test. |
| **E04** | Android target35 chạy Android14 | Không tự giả định Android15 system-bar enforcement. |
| **E05** | AND-R1 target35 trên Android15 gesture nav | Editor SaveBar không nằm dưới system nav. |
| **E06** | AND-R1 Android15 keyboard mở | SaveBar tappable, scroll tới field cuối. |
| **E07** | AND-R1 Android15 3-button nav | Insets không double hoặc che CTA. |
| **E08** | AND-R2 target36 trên Android16 | Predictive-back integration xử lý Back thật. |
| **E09** | AND-R2 user có unsaved draft | Back gesture hiện confirmation, không mất draft. |
| **E10** | AND-R2 legacy onBackPressed implementation | Regression detected, migrate callback. |
| **E11** | AND-R2 temporary back opt-out | Documented mitigation + removal deadline. |
| **E12** | AND-R2 tablet sw>=600dp | Rotate/resize/multiwindow usable. |
| **E13** | AND-R2 phone sw<600dp | Không suy mọi large-screen restriction áp y hệt. |
| **E14** | AND-R2 tablet editor 2 columns | State preserved across resize. |
| **E15** | Android16 all-app JobScheduler quotas | Outbox eventual sync, no false exact-time guarantee. |
| **E16** | Android16 target36 scheduleAtFixedRate missed callbacks | Logic không phụ thuộc replay tất cả missed runs. |
| **E17** | Android13 notification permission fresh install | Granted/denied prompts được xử lý. |
| **E18** | Android13 notification permission revoked | No crash, clear user feedback. |
| **E19** | Android14 foreground-service type thiếu | Test phát hiện exception/policy error. |
| **E20** | Android15 BOOT_COMPLETED bắt đầu FGS loại bị hạn chế | Không lạm dụng FGS, có alternative scheduler. |
| **E21** | Android Lint NewApi warning | Guard/fallback thật, không global suppress. |
| **E22** | Android deprecated API còn chạy trên OS cũ | Decision/owner/deadline, không tự coi removed. |
| **E23** | Android API HIDDEN/removed trong library mới | Build/binary compatibility tests phát hiện. |
| **E24** | Android compile SDK mới, AGP cũ | Compatibility matrix trước build. |
| **E25** | Kotlin/KSP/Compose versions đổi | Lock/version compatibility, codegen/ABI tests. |
| **E26** | Android library thêm permission qua manifest merge | Kiểm artifact merged manifest và user flows. |
| **E27** | Android compat change toggle enabled | Run gắn lab override, không coi là release setting. |
| **E28** | Android compat flag không cho toggle | NOT_SUPPORTED, test OS/target thật. |
| **E29** | AND-R2 target36 trên Android15 | Phân biệt behavior threshold runtime Android16. |
| **E30** | AND-R0 target34 trên Android16 | Không nhầm all-app scheduling với target-gated Back. |
| **E31** | IOS-R1 Xcode26, deployment iOS16 | App vẫn chạy iOS16 nếu framework/APIs guarded. |
| **E32** | iOS API introduced sau iOS16 | Guard #available + tested fallback. |
| **E33** | Swift code dùng #if os(iOS) thay #available | Test iOS cũ phát hiện runtime API absence. |
| **E34** | iOS deprecated API vẫn compile | Migration risk/priority, không gọi removed ngay. |
| **E35** | iOS @available renamed marker | Caller migration có semantics tương ứng. |
| **E36** | IOS-R1 Swift language mode mới | Actor isolation/compiler diagnostics và correctness. |
| **E37** | iOS code suppress concurrency warnings | Review data race security/consistency impact. |
| **E38** | Xcode mới, SwiftUI view onAppear nhiều lần | Không sync trùng/lặp network work. |
| **E39** | iOS keyboard/safe area đổi | Footer Save hittable, input không bị che. |
| **E40** | iOS Scene phase background→foreground | Account/session state vẫn đúng. |
| **E41** | iOS app mở từ push deep link | Route đúng NOTE-101 sau owner check. |
| **E42** | iOS permission denied/provisional | UX degraded mode hợp lệ, không auto grant. |
| **E43** | iOS background task bị hoãn/expire | Persisted local sync, cancellation và retry đúng. |
| **E44** | iOS Xcode SDK mới nhưng signing config khác | Artifact integrity/entitlement test. |
| **E45** | iOS deployment target tăng | Review users bị loại khỏi updates. |
| **E46** | iOS/Android third-party SDK major upgrade | Check ABI/API, permissions, privacy, endpoints. |
| **E47** | React Native/Flutter plugin native đổi | Test Android/iOS host, không chỉ shared Dart/JS. |
| **E48** | Google Play target API requirement 2026 | Verify normal app API36 rule đúng thời điểm/exception. |
| **E49** | App Store Connect minimum SDK 2026 | Xcode26/iOS26 upload policy, không ép deployment iOS26. |
| **E50** | RC mới có warnings=0 nhưng Save fail | NO-GO do core flow; zero warnings không đủ. |
| **E51** | RC có deprecation warnings có owner nhưng core tests PASS | Có thể xét conditional approval theo deadline/risk. |
| **E52** | User A logout, late sync callback A tới khi B login | Không ghi data của A vào cache B. |
| **E53** | DB V5 đã migrate nhưng rollback binary chỉ hiểu V4 | Rollback blocked; forward-fix/migration recovery. |
| **E54** | Test runner bị signing error | INFRA_BLOCKED, không product FAIL. |
| **E55** | Release RC-02 PASS sau RC-01 FAIL | Ghi new run/build; RC-01 history bất biến. |
| **E56** | Logs chứa token/private notes trong crash report | Redaction/security controls trước khi upload. |

### 33.1. Vì sao cần nhiều nhóm ca khác nhau?

**E01–E30** bảo vệ Android build/runtime/target/library. **E31–E45** bảo vệ iOS API/toolchain/permission/lifecycle. **E46–E56** bảo vệ cross-platform vendor/store, security/data, CI và evidence. Một warning API sau Gradle upgrade không cần dùng UI test để xác minh **compiler đã hết warning**, nhưng phải dùng runtime tests để bảo vệ business path.

### 33.2. Những ca có đường âm tính quan trọng

E02/E10/E19/E33/E50/E52/E53 đặt điều kiện khiến một upgrade lỗi được phát hiện. Test chỉ gồm happy path **“mở app rồi đóng”** dễ bỏ sót **Back gesture, permission denied, keyboard, old OS, account switch và downgraded schema**.

### 33.3. Test design không phải chứng chỉ PASS

Chỉ khi case có **setup, build/OS/device, action, expected/actual, outcome, evidence URI và timestamp**, nó mới có execution record. Không tính 56 designed cases là 56 passed runs; nếu chưa thực thi ghi **DESIGNED/NOT_RUN**.

## 34. Hai mươi kịch bản Gherkin theo nguồn thay đổi

Các scenario mô tả **acceptance contract**, chưa có step definitions/runner. Những dòng “Then” là **kỳ vọng**, không phải kết quả đã quan sát.

~~~gherkin
Feature: Theo dõi deprecation và upgrade behavior cho FieldNotes

  Scenario: Compile SDK mới không tự nâng target
    Given app Android compileSdk36 và targetSdk34
    When build thành công
    Then build không chứng minh target36 behavior đã được kích hoạt
    And targetSdk thực phải được kiểm trên artifact

  Scenario: Android all-app behavior vẫn tác động target cũ
    Given AND-R0 targetSdk34
    And thiết bị chạy Android16
    When background sync được lên lịch
    Then JobScheduler behavior cần kiểm theo Android16 all-app changes
    And không loại trừ chỉ vì target34

  Scenario: Android target35 không che nút Save dưới navigation
    Given AND-R1 targetSdk35 chạy Android15
    And editor đang mở với gesture navigation
    When người dùng nhập rồi nhấn Lưu
    Then SaveBar còn trong vùng tương tác
    And ghi chú được commit local

  Scenario: Keyboard Android không tạo double inset
    Given AND-R1 có container xử lý system bar insets
    When keyboard hiện
    Then SaveBar không bị keyboard che
    And content vẫn cuộn tới trường cuối

  Scenario: Android 16 predictive back phải kiểm unsaved draft
    Given AND-R2 targetSdk36 chạy Android16
    And editor có nội dung chưa lưu
    When người dùng vuốt Back
    Then dialog xác nhận rời màn xuất hiện
    And draft không bị bỏ âm thầm

  Scenario: Android target36 phone không suy logic tablet
    Given AND-R2 chạy Android16 phone sw nhỏ hơn 600dp
    When người dùng xoay màn hình
    Then layout được kiểm theo phone capability
    And không gán tablet rule cho mọi phone

  Scenario: Android 16 tablet resize giữ editor state
    Given AND-R2 chạy Android16 tablet sw ít nhất 600dp
    And user đang nhập bản nháp
    When cửa sổ được resize
    Then input và route state còn chính xác
    And Save vẫn thao tác được

  Scenario: Android periodic sync không đòi chạy đúng giây
    Given NOTE-101 đã được lưu local và pending sync
    When OS hoãn scheduled background work
    Then ứng dụng không báo đã đồng bộ
    And outbox còn để retry khi điều kiện cho phép

  Scenario: Android notification permission bị từ chối
    Given app chạy Android13 hoặc cao hơn theo permission policy
    And user từ chối notification runtime permission
    When workflow gửi nhắc nhở
    Then app không crash hoặc giả vờ đã hiện notification
    And UX cung cấp trạng thái thay thế phù hợp

  Scenario: Deprecated API được phân loại thay vì xóa ngay
    Given Kotlin compiler báo API deprecated
    And API vẫn tồn tại trong phạm vi OS được hỗ trợ
    When team triage warning
    Then lưu owner, replacement, impact, deadline và test
    And không tự coi deprecated đồng nghĩa removed

  Scenario: Android NewApi guard không dùng targetSdk
    Given app targetSdk36 nhưng chạy trên Android12
    When feature cần API chỉ có từ Android13
    Then code chọn đường fallback
    And không crash vì thiếu API runtime

  Scenario: App compat toggle chỉ là test chẩn đoán
    Given Android lab device hỗ trợ compat change flag
    When tester bật và tắt change có kiểm soát
    Then report ghi override và app restart side effect
    And không dùng kết quả override làm release policy

  Scenario: iOS build SDK mới vẫn phải chạy deployment OS cũ
    Given IOS-R1 build bằng Xcode26 SDK iOS26
    And deployment target là iOS16
    When chạy trên iOS16 device
    Then feature new-only dùng availability guard hoặc fallback
    And app không gọi API absent trên OS16

  Scenario: Swift #if os(iOS) không thay runtime availability
    Given Swift source chỉ kiểm compile-time iOS platform
    When app chạy trên OS cũ chưa có method mới
    Then runtime availability vẫn phải được kiểm
    And test không coi #if là thay thế #available

  Scenario: SwiftUI onAppear lặp không đồng bộ trùng
    Given IOS-R1 quay background rồi foreground
    When view được dựng lại hoặc xuất hiện thêm lần nữa
    Then startup/sync task có idempotency và lifecycle owner
    And không tạo hai bản ghi NOTE-101

  Scenario: iOS permissions không được tự grant trong test
    Given user chưa cho quyền thông báo hoặc camera
    When app cần tính năng liên quan
    Then permission denied path được thực hiện
    And không dựa vào quyền đã grant sẵn của developer device

  Scenario: Store submission compliance tách khỏi chức năng
    Given AND-R2 target API36 đủ yêu cầu Android app thông thường năm 2026
    When CI xác minh Store policy
    Then vẫn phải chạy Back, edge-to-edge và offline tests
    And compliance không thay thế functional correctness

  Scenario: Migration schema chặn rollback unsafe
    Given bản mới đã migrate local database lên V5
    And binary cũ chỉ hỗ trợ V4
    When incident team cân nhắc rollback
    Then phải kiểm schema compatibility trước
    And nếu không an toàn thì chọn forward fix

  Scenario: False positive do tooling không phải product crash
    Given Xcode test runner mất signing entitlement
    When app không thể launch trên test device
    Then outcome là INFRA_BLOCKED
    And không ghi product startup crash khi chưa chạy

  Scenario: RC mới không thay lịch sử RC cũ
    Given RC-01 đã có failing tests
    And RC-02 nâng cấp và sửa các issues
    When RC-02 tests PASS
    Then tạo run và evidence riêng cho RC-02
    And giữ FAIL của RC-01 để audit
~~~

### 34.1. Gherkin cho planning và thực thi là hai thứ khác nhau

Trong CI, step bindings phải tạo **đúng app build, target, device OS, permissions, keyboard, user data, server stub**. Khi Then nói “ghi chú đã commit local”, test phải kiểm **repository/DB output**, không chỉ snackbar. Test blocked vì không có iOS16 device → **INFRA_BLOCKED/NOT_RUN**, không tính PASS.

### 34.2. Các scenario không cần mock hành vi hệ điều hành không có thật

Một test unit có thể giả lập **API supported/no supported** nhưng không chứng minh edge-to-edge thật; muốn xác nhận gesture/IME, chạy trên **Android 15/16 device** theo scenario. Tương tự, Swift availability guard có thể compile nhưng phải chạy **iOS deployment version cũ** để chứng minh fallback không crash.

## 35. Bài thực hành độc lập P1–P9

### 35.1. Cách làm bài

Chỉ dùng **fixture FieldNotes được nêu tại mục 28–30** và các dữ kiện riêng từng bài. **Không ghép các case độc lập thành một history**, không tự suy các build/SDK versions là sản phẩm đã phát hành, và không dùng kết quả giả lập để thông báo production đã PASS. Sau khi trả lời, đối chiếu với mục 36.

### 35.2. P1 — Phân loại deprecation, behavior và deadline

**Năm tín hiệu độc lập:**

- **A:** Kotlin IDE báo một method cũ deprecated, nhưng vẫn compile và chạy.
- **B:** Android 15 + target35, bottom SaveBar bị che dù không warning.
- **C:** Android SDK mới xóa một API và build fail vì unresolved symbol.
- **D:** Google Play cập nhật target API requirement cho app thường khi submit bản mới.
- **E:** Xcode mới báo Swift isolation error khi nhóm đổi language mode.

**Yêu cầu:** đặt nhãn loại change, cấp ưu tiên gợi ý, nguồn chính thức cần đọc, lớp test cần thiết; giải thích vì sao số lượng **5 warnings** không cho biết có **5 functional defects**.

### 35.3. P2 — Android version matrix

**Fixture riêng:**

| Scenario | Runtime OS | App target |
|---|---|---:|
| A | Android 14 / API34 | 34 |
| B | Android 15 / API35 | 34 |
| C | Android 15 / API35 | 35 |
| D | Android 16 / API36 | 35 |
| E | Android 16 / API36 | 36 |
| F | Android 14 / API34 | 36 |

**Yêu cầu:**

1. Xác định những scenario nào thuộc **Android15 edge-to-edge target35+**.
2. Xác định những scenario nào thuộc **Android16 predictive-back target36+**.
3. Ở D, all-app Android16 changes có thể xảy ra không?
4. Ở F, compileSdk36 và target36 có làm API36 tồn tại trên runtime Android14 không?
5. Đề xuất ít nhất **bốn test UI/behavior** để bảo vệ editor và Back khi nâng.

### 35.4. P3 — iOS build SDK và deployment target

**Fixture độc lập:** IOS-R0 build Xcode16 SDK iOS18, deployment iOS16; IOS-R1 build Xcode26 SDK iOS26, deployment **vẫn iOS16**. Một API mới chỉ tồn tại từ iOS18 (giả định minh họa) được app gọi trong UI.

**Yêu cầu:**

1. iOS16 users có tự bị loại khỏi IOS-R1 không?
2. Cần guard nào cho API chỉ có từ iOS18?
3. Vì sao **#if os(iOS)** không thay guard runtime?
4. Có thể test chỉ trên iOS26 Simulator rồi công bố iOS16 PASS không?
5. Nếu Swift 6 compiler báo race/isolation error sau upgrade, có nên suppress toàn bộ?

### 35.5. P4 — Lập bản ghi SDK Change Register

**Tình huống:** Android target tăng 34→35; user báo SaveBar bị che khi keyboard mở trên Android15. Nhóm chỉ viết “UI broken after upgrade” trong chat và định vá bằng marginBottom=300dp.

**Yêu cầu:** tạo một record gồm **ID, official source link, OS/target trigger, user journey, owner, severity, deadline type, expected/actual, tests/evidence và trạng thái**. Giải thích vì sao **hardcode margin** là sửa không bền vững; thiết kế **negative control** để chứng minh fix cần thiết.

### 35.6. P5 — Tính điểm rủi ro, không cộng sai

**Dữ liệu mục 30:** CH-AND-01 có Severity5/Likelihood4; CH-AND-02 5/3; CH-AND-03 3/4; CH-IOS-01 2/4; CH-IOS-02 5/2; CH-DIST-01 4/5.

**Yêu cầu:**

1. Tính sáu điểm Severity×Likelihood.
2. Sắp xếp từ điểm cao tới thấp, xử lý đồng hạng.
3. Vì sao không gọi tổng 85 điểm là “85 lỗi”?
4. Một security advisory nghiêm trọng trên SDK iOS có score 2×2 theo dữ liệu chưa đủ, có được tự coi thấp ưu tiên hơn icon lệch không?
5. Nêu khi nào deadline Store làm một change không có compile warning thành P1.

### 35.7. P6 — Tách một lần nâng SDK thành các phép thử

**Fixture riêng:** Một PR Android đồng thời đổi **compileSdk35→36, targetSdk34→36, AGP version, Kotlin version và Compose BOM**; sau merge editor crash và Back fail trên Android16. Bản cũ được biết hoạt động đúng.

**Yêu cầu:** đề xuất chuỗi build thí nghiệm ít biến, baseline/known-good, dependency/manifest inspection, compat framework khi khả dụng, và các test giúp xác định **source incompatibility vs runtime behavior**. Mô tả vì sao không chạy nguyên bộ PR mới rồi kết luận nguyên nhân là Compose.

### 35.8. P7 — Đánh giá lỗi môi trường và data integrity

**Bốn nhánh độc lập:**

- **A:** Xcode mới không archive vì signing provisioning profile thiếu entitlement.
- **B:** App chạy iOS16 gọi API chỉ có iOS18, crash trên đúng code path.
- **C:** Android16 background sync chạy trễ nhưng NOTE-101 vẫn pending/commit local, về sau sync idempotent.
- **D:** Android16 account USER-B đăng nhập, callback cũ của USER-A ghi dữ liệu A lên màn B.

**Yêu cầu:** phân loại **INFRA_BLOCKED, runtime compatibility, expected scheduling behavior hoặc P0/P1 data isolation bug**, evidence cần thu, phép sửa không làm yếu bảo mật/độ bền dữ liệu.

### 35.9. P8 — Release gate cho 12 ca smoke

Một **smoke fixture độc lập** dùng **RC-01** với các kết quả đã được đặt ra để tập tính toán, **không đại diện tests đã chạy thật**:

| ID | Test | Kết quả RC-01 |
|---|---|---|
| **S01** | Android target/SDK artifact metadata | **PASS** |
| **S02** | Android15 target35 SaveBar keyboard tappable | **FAIL** |
| **S03** | Android16 target36 Back unsaved draft | **FAIL** |
| **S04** | Android16 outbox persists during scheduler delay | **PASS** |
| **S05** | Android16 tablet resize state preserved | **PASS** |
| **S06** | Android13 notification denied path | **PASS** |
| **S07** | IOS-R1 iOS16 availability fallback | **PASS** |
| **S08** | IOS-R1 iOS26 Editor save | **PASS** |
| **S09** | iOS background→foreground session | **PASS** |
| **S10** | Cross-account callback isolation | **PASS** |
| **S11** | iOS notification deeplink on physical device | **BLOCKED** (lab thiếu device phù hợp) |
| **S12** | Final release-like physical-device smoke | **NOT_RUN** |

**Policy UPGRADE-GATE-V1 đã xác định trước:** execution coverage **≥95%**; pass rate among executed **≥95%**; **S02/S03/S10 phải PASS**; không có critical BLOCKED/NOT_RUN nếu không có waiver được phê duyệt; compliance với Store và metadata/release artifacts phải được xác minh.

1. Tính planned/executed/pass/fail/blocked/not-run, execution coverage, pass rate among executed và pass of all planned.
2. RC-01 có thể GO không? Nêu ít nhất bốn lý do.
3. Nếu một báo cáo sai tính BLOCKED vào executed, coverage sai bao nhiêu?
4. Trong **RC-02 giả định độc lập**, S01–S12 đều đã được thực thi trên đúng OS/build scope và cả 12 PASS; metadata/Store requirements/critical data security/evidence đều đạt. Đánh giá UPGRADE-GATE-V1 và release decision.
5. Có được sửa RC-01 failures thành PASS khi RC-02 đạt không?

### 35.10. P9 — Rollback qua thay đổi database và policy phát hành

**Tình huống:** Android bản R2 target36 đã được phát hành, local DB được migrate từ schema V4→V5; R0 target34 chỉ đọc V4. Khi phát hiện một lỗi UI trên R2, team muốn **upload lại R0 nguyên bản** và xóa records của bản R2 để làm báo cáo đẹp.

**Yêu cầu:**

1. Nêu hai lý do rollback R0 có thể không thực hiện được.
2. Đề xuất một **forward-fix** ít rủi ro có thể giữ target36/schema V5.
3. Những test nào phải PASS để đảm bảo NOTE-101 và pending outbox không mất?
4. Quy trình giữ **RC history, security owner approval, staged rollout và incident communication** cần gì?
5. Tại sao feature flag không đủ để “khôi phục Android14 behavior” khi runtime/target đã bật enforcement?

### 35.11. Tiêu chí bài làm

Mỗi nhóm nộp **bảng phân loại thay đổi, ma trận OS/target, kế hoạch guard API iOS, change-register record, risk scores, upgrade diff strategy, error taxonomy, release-gate calculations và rollback plan**. Phân biệt **đề xuất/expected** với **kết quả đã chạy**. Nếu chưa có thiết bị Android/iOS phù hợp, báo **NOT_RUN/INFRA_BLOCKED**, không khai PASS.

## 36. Đáp án tự đối chiếu P1–P9

### 36.1. P1 — Năm tín hiệu khác nhau

| Nhánh | Loại | Nguồn ưu tiên | Test/đánh giá |
|---|---|---|---|
| **A** | **API deprecation** còn compile | Kotlin/API/library docs và migration notes | Replacement, code usage, fallback/contract tests. |
| **B** | **Target-gated behavior** | Android15 target behavior docs | UI insets/keyboard/hit/Save test, ưu tiên cao. |
| **C** | **API removed/source break** | API diff/SDK release notes | Compiler/dependency compatibility, sửa migration bắt buộc. |
| **D** | **Distribution requirement** | Google Play target API policy | Deadline, submission compatibility + runtime tests. |
| **E** | **Toolchain/language compiler behavior** | Xcode/Swift release notes | Isolation correctness, build/tests và migration flags. |

Không thể suy số defects từ số compiler warnings. Một warning có thể ảnh hưởng **nhiều callsites**; một behavior change như B có thể gây mất chức năng nhưng **không warning**. Severity theo user impact, data/security, deadline; không gán mức P1/P3 chỉ theo số warning.

### 36.2. P2 — Android version matrix

| Scenario | Android15+ target35 edge-to-edge | Android16+ target36 predictive back | Ghi chú |
|---|---|---|---|
| **A** Android14,target34 | Không | Không | Baseline. |
| **B** Android15,target34 | Không theo target35 enforcement | Không | All-app Android15 changes có thể vẫn tồn tại. |
| **C** Android15,target35 | **Có** | Không | Kiểm SaveBar/insets. |
| **D** Android16,target35 | **Có** | Không theo target36 rule | Android16 all-app scheduling vẫn có thể áp. |
| **E** Android16,target36 | **Có** | **Có** | SaveBar và Back critical. |
| **F** Android14,target36 | Không | Không | API runtime chỉ có tới API34. |

Ở **F**, dù compileSdk36/target36, API36 vẫn không tồn tại trong OS API34, phải guard/fallback. Bốn test: **keyboard open Save tappable, gesture/3-button navbar, Back unsaved draft dialog, deep link navigation**; thêm **font scale/tablet resize/account switch** nếu scope có.

### 36.3. P3 — iOS SDK/deployment

**IOS-R1 deployment target iOS16** không tự loại iOS16 users chỉ vì build bằng Xcode26/iOS26 SDK, miễn app/framework/minimum requirements còn hỗ trợ và package/config phù hợp. Với API **introduced iOS18** (giả định), guard **if #available(iOS 18.0, *) { ... } else { fallback ... }**. **#if os(iOS)** chỉ biết target compile là iOS, không biết OS runtime phiên bản bao nhiêu.

Chỉ test iOS26 Simulator **không chứng minh iOS16 path**. Cần device/simulator iOS16 trong lab, ít nhất release-like smoke với actual API call/fallback. Compiler isolation warnings phải được sửa theo actor/ownership/thread-safety; không suppress hàng loạt hoặc thêm @unchecked Sendable thiếu chứng cứ.

### 36.4. P4 — Change Register

Một record tốt:

~~~yaml
id: SDK-AND-EDITOR-015
isSynthetic: true
source: https://developer.android.com/about/versions/15/behavior-changes-15
trigger: "Android OS >=15 and targetSdk >=35"
owner: android-ui-team
journey: editor-save-keyboard
impact: "SaveBar occluded, user cannot save"
severity: HIGH
deadlineType: TARGET_SDK_RELEASE
expected: "Save tappable with keyboard and navbar visible"
actual: "SaveBar hidden under system region in fixture"
tests: ["E05", "E06", "E07"]
negativeControl: "Disable intended inset handling; interaction test must fail"
evidence: NOT_RUN
state: TRIAGED
~~~

**Không hardcode 300dp** vì IME/nav bar, density, orientation, system navigation mode và window size khác nhau; cần **insets-aware container policy** với một owner mỗi edge. Negative control vô hiệu hóa inset fix trên test build, test **tap Save thực** phải FAIL khi action bị che; sau fix test PASS trên Android15 target35.

### 36.5. P5 — Risk scores

| Change | Phép tính | Điểm |
|---|---|---:|
| CH-AND-01 | 5 × 4 | **20** |
| CH-AND-02 | 5 × 3 | **15** |
| CH-AND-03 | 3 × 4 | **12** |
| CH-IOS-01 | 2 × 4 | **8** |
| CH-IOS-02 | 5 × 2 | **10** |
| CH-DIST-01 | 4 × 5 | **20** |

Xếp hạng **CH-AND-01 = CH-DIST-01 (20) → CH-AND-02 (15) → CH-AND-03 (12) → CH-IOS-02 (10) → CH-IOS-01 (8)**. Tổng giả định **85 điểm** là tổng **điểm rủi ro vô thứ nguyên**, không phải **85 lỗi**, cũng không phải xác suất rủi ro tổng. Một **security advisory** có severity thực tế nghiêm trọng cần được đánh giá riêng, không để score thiếu dữ kiện làm nó thấp hơn icon lệch. **Distribution deadline** có thể là P1 nếu không kịp nâng target sẽ **chặn phát hành bản sửa bảo mật**, dù warning count=0.

### 36.6. P6 — Tách nguyên nhân khỏi một PR lớn

Gợi ý các nhánh kiểm:

1. **R0 baseline:** build/test Android16 trên source cũ, ghi behavior all-app đã có.
2. **Compile SDK only:** nâng 35→36 khi toolchain hỗ trợ; build/lint và giữ target34.
3. **Toolchain group:** AGP/Kotlin thay theo compatibility matrix; giữ Compose BOM cũ nếu hỗ trợ để cô lập, hoặc ghi dependency coupling.
4. **Compose BOM only:** đổi Compose theo compatible compiler, test layout/editor.
5. **Target34→35:** test Android15/16 edge-to-edge/IME.
6. **Target35→36:** test Android16 predictive Back, tablet/adaptive, periodic/sync.
7. Dùng **Android Compatibility Changes** để đối chứng khi flag có hỗ trợ, không dùng như production workaround.

Build errors khi đổi AGP/Kotlin/Compose là **source/toolchain**; Back gesture chỉ fail target36 trên Android16 là dấu hiệu mạnh của **target-gated behavior**; crash khi gọi API mới trên Android cũ là **runtime availability**. Nếu tất cả trục đổi cùng lúc, không thể quy cho Compose từ tương quan thời gian.

### 36.7. P7 — Taxonomy và bằng chứng

| Nhánh | Outcome | Bằng chứng/cách xử lý |
|---|---|---|
| **A** | **INFRA_BLOCKED/BUILD_CONFIG_FAILURE** | Signing/provisioning entitlement mismatch, sửa scheme/profile, không giả product crash. |
| **B** | **RUNTIME_COMPATIBILITY_FAILURE** | iOS16 stack trace ở API iOS18, #available guard + fallback, test iOS16 thật. |
| **C** | **POSSIBLY_EXPECTED_SCHEDULING_BEHAVIOR** | Scheduler quota/constraints, local commit, eventual idempotent sync; không bắt fixed 15min deadline. |
| **D** | **CRITICAL DATA ISOLATION BUG** | Account generation, owner-scoped queries, late callback ID, DB/UI state; chặn A→B leak. |

Ở D, security/privacy severity có thể là **P0/P1** tùy thực tế; không hạ mức vì app không crash. Để sửa, hủy/stale-result guard theo session, tách cache owner, test switch A→B khi request A đang in-flight. Không xóa bản nháp local chỉ để tránh hiển thị sai.

### 36.8. P8 — RC-01 release gate

| Chỉ số | Công thức | Kết quả |
|---|---|---:|
| Planned | S01–S12 | **12** |
| PASS | S01,S04,S05,S06,S07,S08,S09,S10 | **8** |
| FAIL | S02,S03 | **2** |
| BLOCKED | S11 | **1** |
| NOT_RUN | S12 | **1** |
| Executed | PASS + FAIL | **10** |
| Execution coverage | 10 / 12 | **83,33%** |
| Pass rate among executed | 8 / 10 | **80%** |
| Pass among all planned | 8 / 12 | **66,67%** |
| **Sai khi tính BLOCKED vào executed** | 11 / 12 | **91,67%** |

**RC-01 NO-GO**: SaveBar S02 và Back S03 đều **FAIL** ở các luồng bắt buộc; coverage **83,33% <95%**; pass rate **80% <95%**; S11 BLOCKED và S12 NOT_RUN chưa được miễn trừ; release-like/evidence chưa đủ. Ở **RC-02 giả định**, 12/12 executed và 12/12 PASS cho **100% coverage, 100% pass rate**, S02/S03/S10 đạt, không còn blocker và Store/artifacts/evidence được xác minh: có thể **đề xuất GO** theo UPGRADE-GATE-V1, vẫn cần release owner phê duyệt cuối cùng. Không sửa lịch sử **RC-01**.

### 36.9. P9 — Rollback sau schema migration

**Hai rào cản:** (1) R0 chỉ hiểu schema **V4** nên mở DB **V5** có thể crash/mất dữ liệu; (2) Google Play target API requirement/ versionCode restrictions khiến upload lại artifact **target34 cũ** có thể không đáp ứng policy. Có thể còn backend protocol/security incompatibility.

**Forward-fix:** từ R2 tạo **R2.1 vẫn target36/schema V5**, sửa insets/back bằng API hỗ trợ, giữ local repository/outbox, thêm feature flag để tránh codepath lỗi không quan trọng nếu an toàn, phát **staged rollout** sau acceptance tests. Chạy **migration V4→V5, cold launch with existing data, NOTE-101 read/write, account owner, pending sync replay/idempotency, Back unsaved draft, Android15/16 keyboard**. Giữ **RC-01/RC-02 history, incident/change approval, rollback/forward-fix criteria và user communication**. Flag không thể đổi **OS/target enforcement** đang áp cho binary; chỉ kiểm soát code/feature phía app.

### 36.10. Rubric tự học

| Trọng số | Nội dung |
|---:|---|
| **20%** | Phân loại deprecated/removed/behavior/store, đúng source. |
| **20%** | Android OS/target/compile và iOS SDK/deployment tests. |
| **15%** | Code availability/adapter và runtime tests. |
| **15%** | Change Register có owner/deadline/evidence. |
| **15%** | Release gate toán học đúng, BLOCKED không executed. |
| **10%** | Data migration/rollback plan an toàn. |
| **5%** | Diễn đạt uncertainty, synthetic vs actual runs. |

Rubric chỉ để học, không phải kết quả QA hay CI execution thật.

## 37. Thiết kế release gates và ngoại lệ nâng cấp có kiểm soát

Một release candidate **không được coi an toàn chỉ vì compiler/lint không có cảnh báo**. Cần gates về **distribution compliance, core user journeys, security/privacy, data integrity, performance/crash và compatibility coverage**.

| Gate | Bằng chứng tối thiểu | Failure |
|---|---|---|
| **Toolchain/SDK** | Reproducible build, artifact SDK metadata, signing, dependency lock | Không có artifact đáng tin để test. |
| **Store policy** | Đúng Google Play target / Apple build SDK requirement theo ngày hiện tại | Không thể submit/update trong phạm vi bị yêu cầu. |
| **Critical journeys** | Login, Editor Save, Back unsaved, notification deeplink | User mất tác vụ chính hoặc dữ liệu. |
| **Old OS compatibility** | Android minSdk path, iOS deployment fallback | Crash trên thiết bị vẫn được hỗ trợ. |
| **Permissions/background** | Denied/revoked/fresh install, offline retry | False permission success, sync mất hoặc trùng. |
| **Privacy/security** | Owner-scoped data, safe transport/logging, no missing purpose strings | Rò dữ liệu hoặc policy violation. |
| **Evidence** | Build/OS/target/test run/actual outcome/artifact links | Không thể audit kết luận. |
| **Rollout control** | Device cohort monitoring, hold/pause/forward-fix plan | Không có đường phản ứng khi production lỗi. |

### 37.1. Waiver phải có thời hạn và rủi ro rõ

Một deprecated warning không critical có thể được **DEFERRED_WITH_RISK_ACCEPTANCE** nếu API vẫn hoạt động trong phạm vi hỗ trợ, replacement đã được đánh giá và có deadline di trú. Ngược lại **Back làm mất draft** hoặc **UI lộ dữ liệu tài khoản khác** không nên được miễn trừ chỉ để kịp deadline bằng cách sửa ngưỡng pass rate.

### 37.2. Một thất bại ở test lab chưa đủ nói app lỗi

Nếu **Xcode signing error, ADB disconnect, device lab chưa cấp Android 16 tablet**, ghi **INFRA_BLOCKED** với evidence; không gọi FAIL sản phẩm. Nhưng nếu chính ứng dụng đã chạy rồi crash khi gọi API trên iOS16, đó là **functional/runtime failure**, không hạ xuống “lab issue” để pass.

### 37.3. Một test pass trên Simulator không thay kiểm thiết bị thật

Với back gesture/IME/predictive animation, push, biometric, background quotas và power, hành vi thực tế khác Simulator/emulator. Kết quả đúng là **PASS_ON_SIMULATOR** trong scope; chỉ công bố **physical-device coverage** khi đã chạy thật.

### 37.4. Không đổi target ngược để né deadline

Ở năm 2026, Android app thông thường cập nhật qua Play theo quy định cần target API36; việc chỉ hạ target để tránh Back behavior có thể làm không submit được bản sửa. Thay vào đó **di trú navigation API, test Back và phát bản đáp ứng policy**. Trường hợp ngoại lệ/form factor cần áp quy tắc chính thức riêng.

## 38. CI và cảnh báo tự động về SDK/deprecation

Một pipeline phát hiện sớm có thể làm **read source → detect changes → open issue/PR → run static checks → smoke tests → release approval**, nhưng không nên tự merge dependency major upgrades nếu thiếu human review và OS-level tests.

~~~mermaid
flowchart TD
    SRC["Official release notes / dependency updates"] --> REG["SDK Change Register"]
    REG --> OWNER["Triage owner/deadline/risk"]
    OWNER --> PR["Pinned upgrade PR + exact versions"]
    PR --> BUILD["Release-like Android/iOS builds"]
    BUILD --> STATIC["Lint/compiler/availability/dependency audits"]
    STATIC --> UI["Device matrix critical UI/permission/background"]
    UI --> SEC["Local data/security/rollback checks"]
    SEC --> EVID{"Evidence and gate complete?"}
    EVID -- "No" --> FIX["Fix/waiver with risk approval"]
    FIX --> PR
    EVID -- "Yes" --> RELEASE["Staged rollout + production monitoring"]
~~~

### 38.1. Một pipeline Android mẫu

~~~text
Input:
  app commit + dependency locks
  Gradle/AGP/Kotlin/JDK versions
  compileSdk/targetSdk/minSdk
  Android versions and device profiles

Static:
  compile release variant
  lint release variant + new warnings report
  dependency/manifest merge check

Runtime:
  unit and repository migration tests
  Android 15: system bars/IME/save
  Android 16: Back gesture/large screen/scheduling
  Android 13: notification permission paths

Output:
  tested artifact hashes + test run IDs + release recommendation
~~~

**Không chạy các task Gradle trong STEP 4**; đây là pipeline cần triển khai trên dự án thật. Nếu Android Lint trên một flavor sạch nhưng flavor production có manifest permission khác, kết quả chưa đủ. Ghi **variant/test matrix** cùng report.

### 38.2. Một pipeline iOS mẫu

~~~text
Input:
  Xcode build + iOS SDK + Swift language mode
  deployment target + SPM resolved versions
  signing/provisioning configuration

Static:
  release-like archive/build
  compiler warnings/availability annotations
  package privacy/entitlement review

Runtime:
  oldest supported iOS: API fallback
  newest supported iOS: scene/navigation/keyboard
  physical device: push/background/permissions
  Core Data/SwiftData migrations + account isolation

Output:
  xcresult/run IDs, exact IPA/build, gate status, owners
~~~

**Không chạy Xcode ở STEP 4**. Xcode errors cần phân biệt **source/compiler vs signing infrastructure**; lưu artifact/checksum đúng release candidate.

### 38.3. Dependency bot không phải chủ sở hữu migration

Một bot có thể báo **new AndroidX/Swift Package version** và mở PR, nhưng vendor changelog có thể nói cần thêm runtime permission, entitlement hoặc API replacement. Giao **human reviewer** cho thay đổi hành vi, security/privacy và khả năng tương thích; không chỉ kiểm unit tests.

### 38.4. Không chạy tất cả tests vô hạn trên mọi PR

Thiết kế **tiered validation**: unit/static mỗi PR; emulator/Simulator smoke cho changes liên quan; physical device/nightly/RC full matrix; beta OS explorations theo kỳ. Khi migration target SDK hoặc Xcode lớn, tăng scope vì behavior risk cao. Giữ **mandatory core tests** trên RC, không quarantine vô thời hạn.

## 39. Theo dõi hậu phát hành và phân biệt nguyên nhân

Sau staged rollout, dashboard cần lọc theo **app version, build, OS version, target SDK/build SDK, device model/class, feature flag, network state** và user journeys.

### 39.1. Các chỉ số có ích

| Metric | Dấu hiệu |
|---|---|
| **Crash-free users/sessions** | New OS/SDK path gây runtime crashes. |
| **Android ANR / iOS hangs** | Main-thread I/O, background blocking/lock. |
| **Editor save completion rate** | SaveBar bị che, local DB failure, disabled action. |
| **Unsaved-draft confirmation rate** | Back gesture không vào expected route. |
| **Deep link success rate** | Notification/trampoline/scene navigation regression. |
| **Permission denied / limited / revoked rates** | Prompt timing/permission behavior mới. |
| **Sync backlog age + duplicate operation rate** | Scheduling/race/idempotency regression. |
| **App store submission result** | Toolchain/target SDK compliance issues. |
| **Release build adoption** | Bao nhiêu users thực sự ở phiên bản có fix. |

### 39.2. Một biểu đồ tổng hợp có thể đánh lừa

Nếu tỷ lệ Save success giảm 5 điểm phần trăm sau release, đừng suy ngay “Android 16 bị lỗi”: bản mới có thể được rollout nhiều hơn ở thiết bị tablet hoặc người dùng dùng hardware keyboard. Phân đoạn **OS/target/build/device/feature state**, so **baseline/candidate cùng cohort**, ghi sample counts và uncertainty.

### 39.3. Quan sát production phải giữ quyền riêng tư

Log nên là **duration, error bucket, anonymized cohort/build, route ID dạng mã**, không dump text ghi chú, bearer token, địa chỉ hay health data. Khi thu crash reports/screenshot, dùng **access control/retention/redaction**; không gửi user secrets vào issue tracker công khai.

### 39.4. Canary có cửa sổ theo dõi nhưng không bảo đảm mọi edge case

Một rollout 1% có thể không có iPad hoặc users Android16 phù hợp để biểu hiện bug. Cần **pre-release physical-device coverage** và production telemetry; canary chỉ là lớp bổ sung. Nếu một lỗi bảo mật/đánh mất dữ liệu nghiêm trọng có bằng chứng, dừng rollout theo incident policy mà không chờ tỷ lệ crash cao.

### 39.5. Báo cáo “không ghi nhận lỗi” cần mẫu số

Không có crash trong **20 sessions trên iOS16** không chứng minh 100% an toàn; phải nêu sample count, devices, actual journeys và các tests chưa chạy. Đặc biệt **background/push permission** có thể chỉ xảy ra sau nhiều giờ hoặc trạng thái OS hiếm; QA/monitoring nên bổ sung cho nhau.

## 40. Những cách xử lý sai phổ biến

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Coi deprecated là removed ngay | Ưu tiên sai, xóa code không cần thiết | Đọc API availability/removal timeline. |
| Chỉ tìm deprecated warnings | Bỏ sót target/all-app changes | Đọc behavior release notes và device tests. |
| Nâng compileSdk rồi tưởng đã target API mới | Test thiếu target-gated behavior | Kiểm targetSdk trong artifact. |
| Nâng target mà không đọc all-app changes | Bỏ sót OS update cho app cũ | Đọc cả all-app và target-gated. |
| Dùng targetSdk làm guard API tồn tại | Crash trên OS cũ | Guard theo runtime SDK_INT. |
| Dùng iOS deployment target như Android targetSdk | Suy sai platform behavior | Đọc SDK/linked-on-or-after specifics. |
| Dùng #if os(iOS) để guard runtime version | API unavailable crash | Dùng #available và fallback. |
| Tăng minSdk/deployment target vô tình | Người dùng mất update support | Đánh giá install base và approval. |
| Coi source compile PASS = runtime PASS | UX hỏng không warning | UI/device/lifecycle tests. |
| Coi warning count là defect count | Báo cáo không phản ánh tác vụ | Risk per change + user journey. |
| Suppress DEPRECATION toàn codebase | Che replacement/security warning | Narrow waiver với owner/deadline. |
| Suppress Swift concurrency bằng unchecked Sendable bừa | Data race và cache leak | Correct actor ownership/Sendable. |
| Hardcode 300dp để tránh IME | Sai device/orientation/nav mode | Insets ownership/scroll policy. |
| Opt-out edge-to-edge không thời hạn | Android16 target36 mất opt-out | Di trú UI đúng. |
| Bắt Back qua KEYCODE_BACK cũ | Android16 target36 mất callback | Back dispatcher/new supported APIs. |
| Chỉ test phone, bỏ tablet | Adaptive layout/resize regression | Window size matrix. |
| Buộc background job chạy mỗi 15 phút | Sai OS scheduler guarantee | Eventual sync và idempotency. |
| Đổi mọi sync thành FGS | Battery/policy/permissions issues | Dùng OS-appropriate scheduler. |
| Test chỉ granted permissions | Denied/revoked path hỏng | Permission state matrix. |
| Bật compat flags ở app khách để “fix” | Không phải production mitigation | Chỉ dùng lab diagnostics. |
| Không kiểm ADB override đã reset | Kết quả lab sai | Reset flags và ghi setup. |
| Nâng AGP/Kotlin/Compose cùng target trong một PR không phân tích | Không xác định root cause | Split/bisect/pinned versions. |
| Dùng dynamic dependency latest | CI không tái lập | Lock versions/automation PRs. |
| Không kiểm merged manifest | Permission/target behavior bất ngờ | Audit artifact release variant. |
| Coi iOS Simulator là device thật | Sai push/background behavior | Physical device release tests. |
| Dùng test account tự grant mọi permission | False confidence | Fresh install/denied/revoked cases. |
| Dùng onAppear thay lifecycle owner | Trùng network/sync tasks | Structured concurrency/idempotency. |
| App Store upload PASS nên khỏi test | Có thể crash trên iOS cũ | OS/device functional matrix. |
| Google Play target rule áp giống Wear/TV/Auto | Compliance conclusions sai | Form-factor exceptions/dates. |
| Xcode26 SDK build đồng nghĩa min iOS26 | Vô tình loại users | Phân biệt SDK và deployment target. |
| Quên schema/data downgrade | Rollback làm app crash/lost notes | Migrate/downgrade/forward-fix plan. |
| Hạ target sau deadline để tránh bug | Store có thể từ chối submit | Fix behavior với target compliant. |
| Feature flag dùng để lách OS enforcement | Lỗi vẫn tồn tại | Sửa platform-compatible code. |
| Test runner signing fail → app crash | Triage sai | INFRA_BLOCKED riêng. |
| BLOCKED được tính vào executed | Thổi phồng coverage | PASS+FAIL là executed. |
| Sửa FAIL RC-01 thành PASS RC-02 | Mất audit | Immutable historical results. |
| Không ghi OS/device/build trong logs | Không phân tích cohort | Structured evidence metadata. |
| Upload screenshot chứa note/token thật | Privacy leak | Synthetic fixtures/redaction. |
| Báo không có crash nhưng không có sample count | Sai confidence | Nêu mẫu số/cohort/observation window. |

### 40.1. Một antipattern đặc biệt nguy hiểm

“Tất cả deprecated warnings đã hết” có thể đạt bằng cách **xóa feature, bỏ account checks hoặc suppress diagnostics**, nhưng user journey sai. Định nghĩa **business acceptance invariants** như **draft local commit, account owner isolation, Back confirmation**; mọi migration phải giữ chúng dù code thay đổi lớn.

### 40.2. Không làm lẫn compile warnings với Store warnings

Compiler warning cho biết source/API cần chú ý; Store rejection có thể do policy/metadata/entitlement; device runtime bug chỉ xuất hiện khi thực thi. Trong triage, phân loại **BUILD, RUNTIME, DISTRIBUTION, INFRA** để sửa đúng nơi, thay vì gọi tất cả “SDK upgrade failed”.

## 41. Checklist nâng cấp SDK và nguồn tham khảo chính thức

### 41.1. Kiểm đầu vào của đợt bảo trì

- [ ] Có **baseline app build/commit**, Android/iOS runtime/device support matrix.
- [ ] Ghi **Android compileSdk, targetSdk, minSdk, AGP, Gradle, Kotlin, Compose BOM**, dependency locks.
- [ ] Ghi **Xcode version, iOS SDK, Swift language mode, deployment target, package versions, signing scheme**.
- [ ] Inventory **third-party SDKs, native plugins, permissions, entitlements, privacy manifest và backend protocols**.
- [ ] Đọc **release notes/API diffs** từ nguồn chính thức theo phiên bản đang nâng.
- [ ] Đọc **Android all-app** và **target-gated** behavior changes riêng.
- [ ] Ghi Store **deadline, exceptions, internal code freeze** theo chính sách hiện hành.
- [ ] Có **SDK Change Register** với owner, risk, affected journeys, tests, source/date.

### 41.2. Kiểm code/adapter theo availability

- [ ] Cảnh báo deprecated có **replacement decision**, không global suppress.
- [ ] API mới Android được guard theo **runtime SDK_INT** khi minSdk thấp.
- [ ] Android target-specific behavior được test theo **OS + target** đúng.
- [ ] Swift **#available**/fallback phù hợp introduced version thực từ Apple docs.
- [ ] Swift language/concurrency migration không dùng **unchecked/unsafe** làm đường tắt.
- [ ] Android/iOS feature adapters có **contract tests** và user-visible invariants.
- [ ] Manifest/Info.plist cuối của release variant không thêm permissions/entitlements ngoài ý định.
- [ ] Source/build artifacts và dependency metadata có thể tái lập.

### 41.3. Kiểm thiết bị/hành vi

- [ ] Android15+ target35 **system bars/IME/SaveBar** dùng được trên gesture và 3-button nav.
- [ ] Android16+ target36 **Back gesture/draft confirmation** hoạt động.
- [ ] Android16 tablet **resize/orientation/larger text** không mất input.
- [ ] Background **JobScheduler/WorkManager** giữ outbox và idempotency khi delayed.
- [ ] Notifications/permissions **granted, denied, revoked, fresh install/upgrade** được test.
- [ ] iOS oldest deployment OS **API fallback** không crash.
- [ ] iOS newest OS **SwiftUI/UIKit keyboard/navigation/scene** được test.
- [ ] iOS physical devices kiểm **push/background/biometric** nếu app sử dụng.
- [ ] Chuyển tài khoản A→B khi callback của A còn in-flight **không lộ ghi chú**.
- [ ] Local DB migration và rollback/forward-fix có data integrity tests.

### 41.4. Kiểm quyết định phát hành

- [ ] RC có **compiler/lint tests và device UI tests** trên đúng artifacts.
- [ ] Tất cả essential test IDs có **expected/actual, outcome và evidence**.
- [ ] **BLOCKED, NOT_RUN, INVALID_SAMPLE** không được tính PASS/executed.
- [ ] Tỷ lệ coverage/pass theo policy được tính đúng và có sample counts.
- [ ] Có **release owner approval, waiver có hạn, incident/rollback/forward-fix plan**.
- [ ] Google Play/App Store submission requirements được kiểm lại **ở ngày thực tế upload**.
- [ ] Staged rollout/monitoring phân đoạn theo **build, OS, device class, feature flag**.
- [ ] RC mới giữ **historical failures** của RC cũ và raw evidence bất biến.

### 41.5. Bảo mật dữ liệu kiểm thử

- [ ] Test users/drafts/locations là **synthetic**, không dùng dữ liệu sản xuất khi không có phép.
- [ ] Logs/snapshots không chứa note body, token, password hoặc dữ liệu nhạy cảm.
- [ ] Artifact URLs và checksums truy xuất được, retention/access control phù hợp.
- [ ] App security/privacy/owner isolation vẫn là **mandatory release gates** ngay cả khi performance tốt.

### 41.6. Nguồn Android nên bookmark

- [Android — Meet Google Play's target API level requirement](https://developer.android.com/google/play/requirements/target-sdk): chính sách upload và ngoại lệ theo form factor; từ 31/08/2026 yêu cầu target Android16/API36 đối với app thông thường mới/cập nhật tại thời điểm bài viết.
- [Android — Android 16 behavior changes: all apps](https://developer.android.com/about/versions/16/behavior-changes-all): thay đổi áp cho app trên Android16 không phụ thuộc target.
- [Android — Android 16 behavior changes: apps targeting 16+](https://developer.android.com/about/versions/16/behavior-changes-16): predictive back, edge-to-edge opt-out, large-screen behavior và target changes.
- [Android — Android 15 behavior changes: apps targeting 15+](https://developer.android.com/about/versions/15/behavior-changes-15): edge-to-edge enforcement và những thay đổi target35.
- [Android — Android 14 behavior changes](https://developer.android.com/about/versions/14/behavior-changes-14): FGS types, background/permission adjustments theo trường hợp.
- [Android — Android 13 notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): prompt và granted/denied/upgraded-app cases.
- [Android — App compatibility framework](https://developer.android.com/guide/app-compatibility/test-debug): compat change IDs, Developer options và ADB toggle restrictions.
- [Android Studio — Lint](https://developer.android.com/studio/write/lint): kiểm NewApi/Deprecated và chạy lint trong CI.
- [Android — Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin): compatibility với build tools/JDK/Gradle.
- [Android Developers — AndroidX release notes](https://developer.android.com/jetpack/androidx/versions): AndroidX/Compose/Activity/Lifecycle library changes và versioning.

### 41.7. Nguồn Apple/Swift nên bookmark

- [Apple — Xcode Release Notes](https://developer.apple.com/documentation/xcode-release-notes): SDK/toolchain features, known/resolved issues theo Xcode version.
- [Apple — Xcode 26 Release Notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-26-release-notes): Xcode26/iOS26 SDK, compiler/tooling behavior trong phạm vi cụ thể.
- [Apple — Running code on a specific OS version](https://developer.apple.com/documentation/xcode/running-code-on-a-specific-version/): runtime availability guards và deployment target.
- [Apple — Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): test release build trên devices/OS versions.
- [Apple — App Store Connect upcoming minimum SDK requirement](https://developer.apple.com/support/upcoming-requirements/requirement-20260428a/): từ 28/04/2026 upload dùng Xcode26/iOS26 SDK trở lên theo platform, không đồng nghĩa minimum deployment target.
- [Apple Developer Documentation](https://developer.apple.com/documentation/): API availability/deprecation và framework migration docs.
- [Swift.org — Swift Evolution](https://www.swift.org/swift-evolution/): language proposals và migration considerations.
- [Swift.org — Documentation](https://www.swift.org/documentation/): language/compiler tooling, API availability và kỹ thuật tương thích.

### 41.8. Những câu hỏi tự kiểm ngắn

| Câu hỏi | Câu trả lời cần đạt |
|---|---|
| **1.** Deprecated có nghĩa API bị xóa? | **Không**, thường vẫn có; xem trạng thái và deadline. |
| **2.** targetSdk khác compileSdk ở đâu? | target kích hoạt compatibility behavior, compile cung cấp API symbols cho build. |
| **3.** Android app target34 chạy Android16 cần đọc all-app changes không? | **Có**. |
| **4.** Android15 edge-to-edge target35 cần test gì? | System bars, IME, SaveBar tappable, layout/scroll. |
| **5.** Android16 predictive back target36 có thể bỏ callback cũ? | **Có**; dùng API điều hướng hỗ trợ và UI gesture tests. |
| **6.** API Android36 có trên điện thoại Android14 khi target36? | **Không**; guard runtime. |
| **7.** #if os(iOS) thay #available được không? | **Không**, compile-time vs runtime. |
| **8.** iOS build bằng SDK26 bắt buộc min deployment iOS26? | **Không**. |
| **9.** Warning count bằng defect count? | **Không**. |
| **10.** All-app scheduler delay có nghĩa local data mất? | **Không** nếu persisted outbox vẫn an toàn. |
| **11.** Test runner signing fail là app crash? | **Không**, INFRA_BLOCKED. |
| **12.** RC-01 executed bao nhiêu/12? | **10/12**, coverage 83,33%. |
| **13.** RC-01 pass rate among executed? | **8/10 = 80%**. |
| **14.** V5 DB luôn đọc được bởi V4 binary? | **Không**, phải kiểm downgrade compatibility. |
| **15.** RC-02 PASS có được sửa RC-01 FAIL? | **Không**, run history bất biến. |

### 41.9. Bài tập mở cuối chương

Chọn một ứng dụng thật có **đăng nhập, dữ liệu local, background work hoặc push notification**. Trong phạm vi dự án được phép, ghi **current build axes, hai nguồn thay đổi mới, ba user flows ảnh hưởng, một contract test Android, một availability test iOS, một risk record và một release gate**. Nếu không có SDK/device/test lab, trình bày **expected và NOT_VERIFIED**, không viết báo cáo kết quả đo đã chạy.

## 42. Kết luận

**Theo dõi SDK là quản lý sự thay đổi của hợp đồng giữa ứng dụng, hệ điều hành, thư viện và kênh phân phối — không chỉ sửa cảnh báo deprecated.** Cảnh báo ở compile time có thể giúp tìm API cần thay, nhưng **edge-to-edge, Back gesture, background quotas, permissions, lifecycle, minimum Store requirements và sự tương thích dữ liệu** có thể thay đổi mà không có cảnh báo nào.

Android cần phân biệt **compileSdk, targetSdk, minSdk và runtime OS**, đồng thời đọc cả **all-app** lẫn **target-gated behavior changes**. iOS cần phân biệt **Xcode/SDK, Swift language mode, deployment target và runtime availability**, dùng **@available/#available** đúng API introduced version. Các thư viện đa nền tảng và SDK bên thứ ba vẫn phải chịu **OS/native compatibility tests**.

Một đợt nâng cấp đáng tin bắt đầu từ **baseline cố định**, theo dõi **release notes chính thức**, tạo **SDK Change Register có owner/deadline**, thực hiện **nhiều bước kiểm được**, chạy **UI/permission/background/data integrity tests** trên đúng OS/devices, rồi **staged rollout và monitor theo cohort**. Khi gặp lỗi, triage bằng **đúng change trigger**, không đổ cho SDK mới chỉ vì hai sự kiện cùng xuất hiện. Với fixture RC-01, **8 PASS/10 executed** vẫn là **NO-GO** vì hai tác vụ Lưu và Back thất bại; chỉ một RC mới đã sửa và có evidence thật mới có thể được xét GO, trong khi lịch sử cũ phải được giữ nguyên.

Mục tiêu cuối cùng là trả lời minh bạch bốn câu hỏi: **Điều gì thay đổi, thay đổi đó áp cho ai/khi nào, test nào chứng minh tác vụ người dùng vẫn đúng, và phương án nào bảo vệ dữ liệu khi cần sửa hoặc khôi phục?**








