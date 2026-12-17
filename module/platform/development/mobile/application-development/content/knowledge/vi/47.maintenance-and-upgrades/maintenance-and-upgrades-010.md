# Theo dõi nợ kỹ thuật, mã nền tảng riêng và chi phí plugin

## 1. Khi ứng dụng đã phát hành, chi phí lớn nhất có thể nằm ở lần nâng cấp tiếp theo

Ứng dụng **Sổ tay hiện trường** phục vụ nhân viên kiểm tra công trình trên Android và iOS. Người dùng có thể chụp ảnh, lấy vị trí, ghi chú ngoại tuyến, đồng bộ bằng tác vụ nền và nhận thông báo. Nhóm sản phẩm đang cân nhắc giữ phần giao diện và nghiệp vụ dùng chung bằng Flutter, sử dụng plugin để nối camera/vị trí/thông báo, đồng thời có mã Kotlin và Swift khi plugin không đáp ứng được những khác biệt của hệ điều hành. Một nhóm khác dùng React Native hoặc Kotlin Multiplatform có thể gặp vấn đề tương tự.

Ở phiên bản đầu, một plugin giải quyết tính năng chỉ trong vài giờ. Sau nhiều lần nâng cấp, nhóm có thể phải đối mặt với các thay đổi không hiển thị trong backlog tính năng:

- Plugin phụ thuộc phiên bản Gradle, Android Gradle Plugin (AGP), Kotlin, Swift, Xcode hoặc CocoaPods không còn phù hợp.
- Android yêu cầu xử lý quyền/vòng đời/tác vụ nền theo cách khác iOS; mã `if (Platform.isAndroid)` rải khắp giao diện.
- Nhóm phải giữ một bản fork của plugin đã sửa lỗi, nhưng không còn ai nhớ nó khác upstream ở đâu.
- Một bản cập nhật framework làm thay đổi cơ chế bridge, native module hoặc platform channel, kéo theo nhiều ca kiểm thử hồi quy.
- Plugin có thể thu thập metadata/vị trí vượt nhu cầu, hoặc license mới không phù hợp điều kiện phân phối.
- Mỗi lần phát hành phải dành thêm thời gian vá build scripts, tái ký, kiểm trường hợp thiết bị cũ và khắc phục lỗi đồng bộ ngoại tuyến.

**Nợ kỹ thuật** không phải đồng nghĩa với “viết mã tệ”, và **plugin** không tự là một khoản nợ. Khoản nợ hình thành khi quyết định kỹ thuật hôm nay tạo ra **nghĩa vụ bảo trì, rủi ro hoặc chi phí đổi hướng** mà nhóm chưa đo, chưa có người chịu trách nhiệm hoặc trì hoãn trả. Một phần mã Kotlin/Swift cần thiết để giao tiếp SDK gốc cũng không phải nợ tự thân; phần nợ có thể nằm ở **phụ thuộc quá sâu, thiếu adapter/test, mã trùng lặp hoặc thiếu lộ trình nâng cấp**.

Đây là bài của chương **Bảo trì và nâng cấp**, thuộc module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời biết khi nào lựa chọn giải pháp đa nền tảng. `SPECIAL_NOTE` do Prime cung cấp rỗng; bài không tự bổ sung chỉ thị đặc biệt. Mã, chi phí, tỷ lệ và các plugin có tên minh họa dưới đây là **dữ liệu huấn luyện**, không phải dự án được kiểm toán hay báo giá nhà cung cấp.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **nợ kỹ thuật, lỗi sản phẩm, thiếu tính năng, thay đổi chính sách nền tảng, rủi ro nhà cung cấp và chi phí vận hành thông thường**.
2. Lập **debt register** có nguyên nhân, tác động, bằng chứng, owner, hạn xem lại, phương án trả nợ, kết quả kiểm và điều kiện dừng.
3. Vẽ ranh giới giữa **logic chung** và **mã nền tảng riêng** (Kotlin/Android, Swift/iOS), bao bọc SDK/plugin bằng adapter có contract rõ.
4. Theo dõi plugin trực tiếp và transitive: phiên bản, maintainer, release cadence, giấy phép, quyền truy cập, SDK/ABI tối thiểu, dữ liệu thu thập, security advisories và lộ trình thay thế.
5. Tính **total cost of ownership (TCO)** cho plugin so với tự viết native/hybrid, gồm chi phí tích hợp, nâng cấp, kiểm thử, sự cố, license và chi phí rút lui.
6. Đọc **compatibility matrix** cho Flutter/React Native/KMP và toolchains Android/iOS trước khi nâng cấp.
7. Lập kế hoạch nâng cấp theo **thay đổi nhỏ, canary, rollout, rollback/migration** mà không mất dữ liệu ngoại tuyến.
8. Phân loại ưu tiên bằng tác động, xác suất, độ phơi nhiễm, công sức và **security/compliance overrides** thay vì chỉ đếm dòng code cũ.
9. Thiết kế test regression và đo **crash, ANR, cold start, bộ nhớ, pin, tốc độ build, số giờ bảo trì** theo phiên bản và OS.
10. Tổ chức review nợ kỹ thuật theo chu kỳ, có lộ trình trả nợ cùng release milestones và product outcomes.

### 1.2. Bộ dữ kiện chung để minh họa

| Mã/nhãn | Giải thích | Phân biệt |
|---|---|---|
| `APP-101` | Ứng dụng Sổ tay hiện trường Android/iOS. | Một sản phẩm, hai hành vi OS cần kiểm. |
| `GEO-BRIDGE` | Plugin vị trí **giả định** có native Android/iOS code. | Không phải tên package thực trên pub.dev/npm. |
| `CAM-PLUGIN` | Plugin camera **giả định**. | Có thể cập nhật độc lập GEO-BRIDGE. |
| `SYNC-ADAPTER` | Giao diện nội bộ cho đồng bộ ngoại tuyến. | Không nên expose cụ thể library bên dưới. |
| `PATCH-01`–`PATCH-03` | Ba bản vá nội bộ lên fork GEO-BRIDGE. | Phải biết upstream/owner/rebase status. |
| `DEBT-017` | Khoản nợ do bridge gọi vị trí bị rải rác. | Debt record có owner và acceptance criteria. |
| `UPG-024` | Đợt nâng cấp SDK/framework định kỳ. | Không ngầm là bản phát hành của vendor cụ thể. |
| `A`/`B` | Hai tài khoản kiểm thử offline. | Không trộn dữ liệu khi đổi phiên. |
| `DRAFT-101` | Nháp A chưa đồng bộ. | Test nâng cấp/migration không xóa nháp. |
| `OP-301` | Một operation gửi nháp đã lưu bền. | Không bị gửi trùng bởi plugin mới. |

Không có `PRACTICE_CONTEXT` được giao riêng; các tình huống luyện tập ở phần sau tự chứa toàn bộ thông số và **độc lập**, không cộng dồn dữ kiện của ca khác.

## 2. Phân biệt nợ kỹ thuật với những việc bảo trì khác

### 2.1. Sáu loại tình huống thường bị gọi chung là “tech debt”

| Loại | Ví dụ | Có nhất thiết là nợ? |
|---|---|---|
| **Debt do quyết định có chủ ý** | Để kịp pilot, nhóm dùng plugin vị trí chưa có adapter, ghi rõ sẽ refactor. | Có: biết trade-off và nghĩa vụ tương lai. |
| **Debt phát hiện muộn** | Native callback gắn chặt Widget khiến test/upgrade khó. | Có thể có dù không cố tình tạo. |
| **Defect** | Mất ảnh khi tiến trình bị kill. | Là lỗi cần sửa ngay; có thể đồng thời xuất phát từ debt kiến trúc. |
| **Feature request** | Thêm Apple Watch companion app. | Không mặc nhiên là nợ của app chưa có tính năng. |
| **Platform change** | Android/iOS đổi SDK/permission contract. | Là thay đổi bên ngoài; debt tăng nếu thiết kế làm ứng phó quá tốn. |
| **Routine upkeep** | Cập nhật dependencies đã test theo chu kỳ. | Là chi phí bảo trì bình thường, không phải mọi giờ upgrade đều là debt interest. |

Không nên gọi một yêu cầu bảo mật bắt buộc là “debt để trả khi rảnh”; lỗi dữ liệu người dùng, lỗ hổng nghiêm trọng và vi phạm quyền riêng tư có **cơ chế ưu tiên riêng**.

### 2.2. Principal và interest

Tư duy “nợ” giúp đặt hai câu hỏi: **để khắc phục kiến trúc thiếu hợp lý hôm nay tốn bao nhiêu** (principal), và **mỗi kỳ trì hoãn khiến đội mất thêm bao nhiêu công** (interest). Ví dụ:

~~~text
Principal:
  80 engineer-hours to replace scattered location calls
  with one versioned GeoPort and platform adapters

Observed interest (hypothetical quarter):
  12h patch conflict
  10h repeated Android/iOS bug fixes
   6h extra regression support
  = 28h / quarter
~~~

Nếu không có bằng chứng, ghi `estimatedInterestHours` và giả định; **không gọi 28h là phép đo**. Principal có thể tăng khi API/platform tiếp tục đổi, nhưng không thể suy một lãi suất cố định cho mọi khoản nợ.

### 2.3. “Không làm gì” cũng là một phương án phải ghi

Khoản nợ nhỏ, cô lập, ổn định có thể được **chấp nhận có thời hạn** nếu không ảnh hưởng user/privacy, chi phí trả nợ lớn hơn lợi ích và có trigger xem lại. Điều này khác với quên item. Một `DEBT-017` có review date, owner và trigger sẽ minh bạch hơn một FIXME nằm trong code không ai theo dõi.

### 2.4. Phân biệt dấu hiệu và nguyên nhân

“Mỗi lần nâng Xcode mất 3 ngày” là **triệu chứng**. Nguyên nhân có thể là plugin không cập nhật Swift concurrency, manual signing lỗi, native code gọi deprecated SDK hoặc test suite không tự động. Không kết luận “bỏ Flutter” hoặc “thay tất cả plugin” chỉ dựa triệu chứng; đo nguyên nhân và mức tác động.

## 3. Bản đồ nợ kỹ thuật đặc thù mobile

### 3.1. Các tầng dễ phát sinh nghĩa vụ nâng cấp

~~~mermaid
flowchart TD
    PRODUCT[Product behavior & offline domain rules] --> UI[Shared UI / navigation]
    UI --> PORTS[Internal ports / interfaces]
    PORTS --> PLUGINS[Third-party plugins & SDK wrappers]
    PLUGINS --> NATIVE[Android Kotlin / iOS Swift implementations]
    NATIVE --> OS[Permissions, background policy, SDK/ABI]
    NATIVE --> TOOLCHAIN[Gradle/AGP/Kotlin/JDK & Xcode/Swift/SPM]
    PLUGINS --> SUPPLY[Maintainers, licenses, vulnerabilities, registries]
    PORTS --> TEST[Contract tests & observability]
    OS --> RELEASE[Store requirements & deployment channels]
~~~

Một thay đổi cuối chuỗi — ví dụ iOS đổi yêu cầu scene/background handling — có thể lan lên plugin wrapper, state UI, bộ test và release. Nợ kiến trúc khiến tác động lan quá rộng hoặc không thể kiểm độc lập.

### 3.2. Các nhóm nợ nên ghi

| Nhóm | Dấu hiệu | Bằng chứng gợi ý |
|---|---|---|
| Platform-coupling | `BuildContext`/screen trực tiếp gọi location plugin và xử lý quyền. | Số nơi import plugin, bug fixes chạm nhiều modules. |
| Native-bridge | Channel method names là string tản mạn, lỗi kiểu dữ liệu không có schema. | Crash `MissingPluginException`/callback errors, contract tests. |
| Dependency drift | Gradle/AGP/Xcode/SDK nâng không đồng bộ. | Compatibility matrix, CI build failures. |
| Fork divergence | 3 patches không upstream, rebase phải xử lý conflict. | Diff/commit IDs, review hours. |
| Security/privacy | Plugin đòi permissions hoặc network endpoints ngoài mục đích. | Manifest/Info.plist diff, data flows, audit. |
| Runtime performance | Native callbacks phát quá nhiều, memory leaks, pin cao. | Profile theo OS/device, frame time/ANR. |
| Offline integrity | Upgrade xóa DB/outbox hoặc sync trùng. | Migration tests, server operation ledger. |
| Testability | Plugin chỉ test qua device, không fake, khó replay timing. | Coverage/contract test gap, flaky CI. |
| Operations/support | Một bản OS update gây tăng ticket/crash. | Support tags, incident hours/version cohort. |
| Knowledge concentration | Chỉ một developer hiểu iOS bridge. | Bus-factor assessment, review/onboarding time. |

### 3.3. Chỉ số “bao nhiêu dòng Kotlin/Swift” không đủ

500 dòng Swift có test, boundary rõ và owner đáng tin có thể ít nợ hơn plugin 50 dòng Dart nhưng phụ thuộc upstream không còn hoạt động. Hãy đo **cost of change, failure impact và exit difficulty**, không dùng tỷ lệ code native làm điểm xấu mặc định.

### 3.4. Một quyết định có thể tốt trong năm 1 và kém ở năm 3

Plugin giúp MVP tiết kiệm hàng trăm giờ. Sau ba năm, plugin không tương thích target SDK và nhóm không có quyền sửa, phương án tự viết adapter có thể tốt hơn. Không dùng kết quả TCO một lần như chân lý vĩnh viễn; định kỳ cập nhật giả định và dữ liệu.

## 4. Quy trình ghi nhận và trả nợ có trách nhiệm

### 4.1. Từ phát hiện tới kết thúc

~~~mermaid
flowchart LR
    FIND[Observation or incident] --> CLASSIFY[Classify defect / risk / debt]
    CLASSIFY --> EVIDENCE[Attach reproducible evidence]
    EVIDENCE --> OWNER[Assign owner and review date]
    OWNER --> CHOICES[Fix / mitigate / accept temporarily / replace]
    CHOICES --> SCHEDULE[Plan with release window]
    SCHEDULE --> VALIDATE[Tests, metrics, migration, rollback]
    VALIDATE --> CLOSE[Verify criteria and close, or reopen]
~~~

### 4.2. Mỗi debt item cần tối thiểu

- **ID, title, module, owner**, ngày phát hiện và mốc xem lại.
- **Trigger/bối cảnh:** OS/SDK/plugin version, biểu hiện, users bị ảnh hưởng.
- **Gốc rễ/assumption:** kiến trúc gây chi phí, không chỉ triệu chứng.
- **Bằng chứng:** crash rate, incident hours, PR lead time, CPU/battery hoặc test failures.
- **Principal estimate, interest estimate, uncertainty** và độ tin cậy.
- **Rủi ro:** security/privacy, store deadline, customer impact và blast radius.
- **Phương án:** trả nợ, cô lập, nâng phiên bản, thay plugin, fork tạm, chấp nhận có hạn.
- **Acceptance criteria, regression tests, migration, rollback, owner quyết định**.

### 4.3. Không để nợ tồn tại chỉ dưới dạng TODO

`TODO: fix after release` không có owner, hạn hay bằng chứng sẽ mất khi người viết rời nhóm. Liên kết comment với ticket `DEBT-017`, ADR và dashboard; khi đã trả nợ, đóng ticket sau kiểm biến động trước/sau. Không bắt mọi developer viết RFC 20 trang cho một cảnh báo nhỏ; độ sâu tài liệu tương xứng impact.

## 5. Cô lập mã nền tảng riêng bằng port/adapter

### 5.1. Tách nhu cầu nghiệp vụ khỏi SDK cụ thể

Màn ghi chú chỉ cần một câu hỏi: **“Tôi có thể nhận vị trí đủ chính xác, được người dùng cho phép, trước thời hạn không?”**. Nó không cần biết Android `FusedLocationProviderClient`, iOS `CLLocationManager` hoặc tên plugin Flutter. Từ đó định nghĩa port của domain, các adapters platform triển khai, UI chỉ nhận trạng thái nghiệp vụ.

~~~mermaid
flowchart TD
  SCREEN[Field note screen] --> VM[State holder / ViewModel]
  VM --> USECASE[Capture evidence use case]
  USECASE --> PORT[GeoPort interface & semantic contract]
  PORT --> ANDROID[Android GeoAdapter, Kotlin SDK]
  PORT --> IOS[iOS GeoAdapter, Swift Core Location]
  PORT --> FLUTTER[Flutter plugin adapter if applicable]
  PORT --> FAKE[Deterministic fake for tests]
~~~

### 5.2. Contract phải định nghĩa semantics chứ không chỉ method name

| Thuộc tính | Cần quy ước |
|---|---|
| Permission | Chưa hỏi, denied, restricted, approximate/precise, temporarily unavailable. |
| Freshness | Vị trí cache được chấp nhận tối đa bao lâu; không mặc định luôn mới. |
| Accuracy | Độ chính xác mong đợi, khả năng OS chỉ cấp approximate. |
| Timeout | Bao lâu thì UI chuyển sang “không có vị trí”, không treo chờ. |
| Cancellation | Màn rời đi thì ngắt yêu cầu nào? Tác vụ chia sẻ/background ra sao? |
| Lifecycle | Khi app background/foreground, policy còn cho phép truy vấn không? |
| Privacy | Vị trí lưu bao lâu, ai được upload, plugin có gửi sang bên thứ ba không? |
| Error mapping | Native errors thành loại nghiệp vụ để UI xử lý nhất quán. |
| Ownership | Callback cũ của tài khoản A có được ghi vào nháp B không? Không. |

Một port thiếu contract về quyền/freshness khiến app vẫn phải viết `if Android...` trên mọi màn, chỉ “ẩn” tên API chứ chưa giảm coupling.

### 5.3. Kotlin: interface domain độc lập với Android

~~~kotlin
data class GeoPoint(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float,
    val observedAtEpochMs: Long
)

sealed interface GeoOutcome {
    data class Available(val point: GeoPoint) : GeoOutcome
    data object PermissionRequired : GeoOutcome
    data object PermissionDenied : GeoOutcome
    data object Unavailable : GeoOutcome
    data object TimedOut : GeoOutcome
}

interface GeoPort {
    suspend fun currentLocation(
        maxAgeMillis: Long,
        timeoutMillis: Long
    ): GeoOutcome
}
~~~

Đây là code Kotlin minh họa, không phải toàn bộ Android implementation. `GeoPort` không import `android.location`, `Context` hoặc plugin types. Adapter Android nhận dependency Android SDK và mapping trạng thái, được inject vào use case. Với iOS dùng KMP có thể dùng interface chung dạng tương ứng; dự án native Swift có port protocol riêng.

### 5.4. Swift: protocol với dữ liệu độc lập Core Location

~~~swift
struct GeoPoint {
    let latitude: Double
    let longitude: Double
    let accuracyMeters: Double
    let observedAt: Date
}

enum GeoOutcome {
    case available(GeoPoint)
    case permissionRequired
    case permissionDenied
    case unavailable
    case timedOut
}

protocol GeoPort {
    func currentLocation(
        maxAge: TimeInterval,
        timeout: TimeInterval
    ) async -> GeoOutcome
}
~~~

`CoreLocationGeoAdapter` sẽ chuyển callback `CLLocationManagerDelegate` hoặc async wrapper phù hợp SDK thành `GeoOutcome`; xử lý authorization, thread/delegate lifetime và cancellation. Không cài `CLLocationManager` mỗi lần SwiftUI re-render hay trả vị trí cache quá hạn mà không đánh dấu.

### 5.5. Vì sao có adapter giúp giảm nợ?

Nếu `GEO-BRIDGE` đổi API, nhóm thay **một adapter** và bộ contract tests thay vì sửa 14 screens. Tương tự khi chuyển sang SDK native, domain logic và UI states có thể giữ nguyên. Lợi ích này là **khả năng thay thế**; vẫn phải trả chi phí xây adapter, viết tests và quản lý version, không tự động rẻ hơn trong app quá đơn giản.

## 6. Android-specific code: giữ phần riêng ở đúng tầng

### 6.1. Nhiệm vụ phù hợp với Android adapter

- Runtime permission + approximate/precise accuracy theo phiên bản OS.
- Foreground/background location policy và user-visible indicators.
- Activity/Fragment/ViewModel/coroutine lifecycle.
- CameraX/camera permission/capture URI, MediaStore/FileProvider khi cần.
- WorkManager/foreground services cho tác vụ bền theo hạn chế hệ điều hành.
- Android Keystore, credential APIs, Room/DataStore và scoped storage.
- Notification permission/channels/intents đúng target SDK.

Không đẩy toàn bộ Android `Context` vào domain để “tiện gọi một lần”. Adapter phải chịu trách nhiệm kiểm OS version/capabilities, tránh để tầng Flutter UI xử lý permission exceptions của Kotlin.

### 6.2. Kotlin adapter skeleton kiểm tham số và quyền

~~~kotlin
class AndroidGeoAdapter(
    private val permissionGateway: AndroidPermissionGateway,
    private val locationSource: AndroidLocationSource
) : GeoPort {
    override suspend fun currentLocation(
        maxAgeMillis: Long,
        timeoutMillis: Long
    ): GeoOutcome {
        require(maxAgeMillis >= 0)
        require(timeoutMillis > 0)
        if (!permissionGateway.isLocationGranted()) {
            return GeoOutcome.PermissionRequired
        }
        return locationSource.readPoint(
            maxAgeMillis = maxAgeMillis,
            timeoutMillis = timeoutMillis
        )
    }
}
~~~

`AndroidPermissionGateway` và `AndroidLocationSource` là **interfaces do dự án tự định nghĩa**, không phải classes có sẵn của SDK. Trong production cần xử lý revoked permissions giữa check và call, cancellation, provider disabled, stale cached location, user precise/approximate choice, thread-affinity và security policy. Không coi `isLocationGranted()` là bằng chứng đã có quyền background.

### 6.3. Android build/toolchain là một phần chi phí native

Khi plugin Android module nâng AGP/Gradle/Kotlin, nó có thể kéo theo compileSdk, Java toolchain, manifest merge, namespace, build variants và NDK/ABI. Ghi ma trận phiên bản được **đọc từ build thực tế**, không hardcode “phải dùng Kotlin X/AGP Y” trong domain code. Quy trình nâng từng lớp có thể cần nâng wrapper/AGP/toolchain trước, sau đó plugin, rồi targetSdk khi policy cho phép; kiểm release notes và constraints chính thức.

### 6.4. Native Android code phải có owner

Nếu chỉ một developer biết cách sửa JNI/NDK/CameraX integration, chi phí bảo trì và thời gian xử lý sự cố sẽ tăng. Giao owner và backup reviewer, viết test trên emulator và thiết bị thật, lưu ADR nêu lý do dùng native thay plugin; không chỉ đếm file `*.kt` để đánh giá nợ.

## 7. iOS-specific code: ranh giới Swift, SDK, signing và lifecycle

### 7.1. Nhiệm vụ phù hợp iOS adapter

- Core Location authorization (When In Use/Always), accuracy, authorization callbacks.
- AVFoundation/PhotosUI camera/media permission, capture session lifecycle.
- URLSession/background URLSession, BGTaskScheduler và file Data Protection.
- Keychain, AuthenticationServices, Apple Pay/PassKit theo capability.
- UNUserNotificationCenter/APNs token lifecycle và entitlements.
- SceneDelegate/multi-window/iPad lifecycle và UIKit/SwiftUI integration.
- Xcode/Swift compiler, iOS deployment target, frameworks, SPM/CocoaPods, provisioning entitlements.

Native iOS wrapper có thể phải sửa khi Apple thay capability hoặc lifecycle; không nên giấu điều đó sau plugin và gọi “đã share code 100%”.

### 7.2. Swift adapter phải xét cancellation và thread

~~~swift
protocol GeoAuthorization {
    func canRequestForegroundLocation() async -> Bool
}

final class IOSGeoAdapter: GeoPort {
    private let authorization: GeoAuthorization
    private let source: IOSLocationSource

    init(authorization: GeoAuthorization, source: IOSLocationSource) {
        self.authorization = authorization
        self.source = source
    }

    func currentLocation(
        maxAge: TimeInterval,
        timeout: TimeInterval
    ) async -> GeoOutcome {
        guard maxAge >= 0, timeout > 0 else {
            return .unavailable
        }
        guard await authorization.canRequestForegroundLocation() else {
            return .permissionRequired
        }
        return await source.readLocation(maxAge: maxAge, timeout: timeout)
    }
}
~~~

`IOSLocationSource` là protocol giả định. Production cần tương thích Swift concurrency/actor isolation, permission transitions, CLLocationManager delegate lifetime, exact location accuracy, timeout và Task cancellation. Nếu library Swift là `@MainActor`, không được gọi từ background arbitrary thread rồi bỏ qua compiler warnings; kiểm Swift language mode và SDK.

### 7.3. Swift Package Manager và binary frameworks

SPM `Package.resolved` và Xcode project/package requirements cần cùng version resolution được lưu để CI có thể dựng lại; binary XCFrameworks phải có checksum/trusted distribution/source. Plugin mang một binary SDK chưa có source, không rõ privacy manifest/data practices hoặc không tương thích Xcode mới có **exit cost** lớn hơn open-source SDK có adapter và tests. Việc plugin open-source không bảo đảm license hợp hoặc maintainer active.

### 7.4. Kiểm chứng trên thiết bị thật

Simulator không phản ánh hoàn toàn camera hardware, BLE, background execution, sensor precision, push/entitlement và memory thermal limits. Nợ plugin cần được đánh giá qua **matrix thiết bị/OS** đã xác định, đặc biệt khi thay iOS min target hoặc deployment capabilities.

## 8. Flutter plugin và platform channel: đầu tư vào một lớp chuyển đổi bền

### 8.1. Một plugin Flutter có thể chứa nhiều tầng

Plugin Flutter không nhất thiết chỉ là Dart. Theo tài liệu Flutter, package plugin có thể gồm Dart API + mã Kotlin/Java cho Android và Swift/Objective-C cho iOS, ngoài các targets khác. Nếu app dùng một plugin để gọi API vị trí, nó vẫn phải được bảo trì theo **hai hệ sinh thái native**. Một package Dart-only xử lý JSON khác bản chất với plugin yêu cầu Android Manifest, Info.plist và background permissions.

### 8.2. Dart facade không để màn hình gọi channel string trực tiếp

~~~dart
import 'package:flutter/services.dart';

abstract class GeoRepository {
  Future<GeoResult> current({required Duration timeout});
}

sealed class GeoResult {
  const GeoResult();
}

final class GeoAvailable extends GeoResult {
  const GeoAvailable(this.latitude, this.longitude);
  final double latitude;
  final double longitude;
}

final class GeoUnavailable extends GeoResult {
  const GeoUnavailable(this.reason);
  final String reason;
}

class GeoChannelAdapter implements GeoRepository {
  static const _channel = MethodChannel('app.fieldnotes/geo.v2');

  @override
  Future<GeoResult> current({required Duration timeout}) async {
    try {
      final payload = await _channel.invokeMapMethod<String, Object?>(
        'getCurrentLocation',
        {'timeoutMs': timeout.inMilliseconds},
      );
      if (payload == null) return const GeoUnavailable('empty');
      final lat = payload['lat'];
      final lon = payload['lon'];
      if (lat is! num || lon is! num) {
        return const GeoUnavailable('invalid_payload');
      }
      return GeoAvailable(lat.toDouble(), lon.toDouble());
    } on MissingPluginException {
      return const GeoUnavailable('not_installed');
    } on PlatformException {
      // Map stable error codes instead of sending raw native messages.
      return const GeoUnavailable('platform_failure');
    }
  }
}
~~~

Ví dụ Dart minh họa **contract adapter**; chưa xử lý cancellation của native request, permission/accuracy/freshness, background lifecycle hay validation các giá trị latitude/longitude. `timeout` truyền xuống native không bảo đảm plugin thực thi timeout; phải có đồng hồ/cancellation contract và tests. Flutter channel names/method names cần có versioning, native implementations cho cả Android/iOS, không thay API trực tiếp ở từng Widget.

### 8.3. Contract version và lỗi

~~~text
Channel: app.fieldnotes/geo.v2
Method: getCurrentLocation
Request: { timeoutMs: int, maxAgeMs?: int }
Success: { lat: double, lon: double, accuracyM: double, timestampMs: int }
Errors: PERMISSION_DENIED | UNAVAILABLE | TIMEOUT | UNSUPPORTED
~~~

Version khi **breaking schema change**, viết compatibility tests trên cả Android/iOS và phiên bản build được hỗ trợ. Không đổi từ `lat` sang `latitude` một bên rồi để Flutter UI nhận null trên bên kia. Với event streams/location updates, phải định nghĩa subscription removal và xử lý khi Flutter engine/Activity/Scene bị hủy.

### 8.4. Federated plugin và migration

Flutter hỗ trợ mô hình **federated plugin**: package API/app-facing và implementations theo platform có thể tách nhau, giúp thay riêng một backend. Nhưng compatibility giữa API/implementation phải được quản lý bằng constraints/contracts; thay implementation Android không có nghĩa API chung không đổi. Khi fork, lưu bản vá và upstream relation, tránh clone toàn bộ plugin chỉ để sửa một dòng.

## 9. React Native native modules và Kotlin Multiplatform boundaries

### 9.1. React Native: JavaScript không xoá chi phí native

Các library có native modules vẫn yêu cầu Android/iOS SDK, toolchain, lifecycle, permissions và packaging. React Native **New Architecture** sử dụng TurboModules/Codegen cho native APIs và Fabric cho native components; các khả năng hỗ trợ, yêu cầu và đường migration phụ thuộc version React Native của dự án. Không lựa chọn một plugin vì README ghi “React Native compatible” mà chưa kiểm **architecture compatibility** với app hiện tại và dải target dự kiến.

Ví dụ TS contract mang ý nghĩa thiết kế:

~~~typescript
type GeoFix = {
  latitude: number;
  longitude: number;
  accuracyMeters: number;
  observedAtEpochMs: number;
};

export interface GeoPort {
  currentLocation(timeoutMillis: number): Promise<
    {type: 'available'; value: GeoFix} |
    {type: 'permission_denied' | 'unavailable' | 'timed_out'}
  >;
}
~~~

Đây là **domain-facing TypeScript interface**, không phải `TurboModuleSpec` codegen hoàn chỉnh. Một implementation React Native cần dùng đúng Spec/Codegen và Kotlin/Swift/C++ path theo phiên bản RN; không dùng legacy bridge code làm ví dụ production nếu stack đã yêu cầu New Architecture.

### 9.2. Kotlin Multiplatform: chia sẻ logic, không giả mọi SDK đều portable

KMP cho phép chia sẻ domain code trong `commonMain`, đặt adapters ở `androidMain` và `iosMain`. Có thể dùng `expect/actual` cho functions đơn giản, nhưng Kotlin docs khuyến nghị **interfaces + dependency injection** khi phù hợp để có nhiều implementations/fakes và giảm coupling. `expect/actual` không phải bắt buộc cho mọi API call.

~~~kotlin
// commonMain: dependency inversion.
interface SecureClock {
    fun currentEpochMillis(): Long
}

class MarkDraftUseCase(private val clock: SecureClock) {
    fun markEdited(): Long = clock.currentEpochMillis()
}

// androidMain / iosMain supply platform-specific SecureClock adapters.
~~~

`SecureClock` chỉ là tên minh họa cho nguồn thời gian, không có nghĩa system clock chống giả mạo; với security token expiration dùng thời gian nguồn tin cậy/phù hợp. Nếu KMP muốn truy cập BLE/passkey/entitlements, vẫn phải viết và kiểm adapters native theo platform.

### 9.3. Khi nào viết native thay plugin?

Nếu API có semantics phức tạp về background, quyền riêng tư, hardware hoặc cần tùy biến mà plugin chưa hỗ trợ, wrapper native có thể tiết kiệm chi phí dài hạn. Nếu tính năng tiêu chuẩn, plugin có maintainer ổn, hợp target/giấy phép và có tests tốt, dùng plugin có thể rẻ hơn nhiều. **Không có lựa chọn phổ quát** chỉ từ nhãn Flutter/RN/KMP/native.

## 10. Lập danh mục plugin theo rủi ro, chủ sở hữu và khả năng rút lui

### 10.1. Plugin inventory không phải danh sách import

Mỗi plugin cần một record có người chịu trách nhiệm, không chỉ `name@version`. Các trường hữu ích:

| Nhóm | Trường cần ghi | Câu hỏi quyết định |
|---|---|---|
| Identity | Package name, registry/source, version, checksum/commit. | Có đúng package mà ta đã review không? |
| Ownership | Internal owner, upstream maintainer, repo/license. | Ai nhận cảnh báo và sửa nếu maintainer ngừng hoạt động? |
| Function | Feature/tầng sử dụng, alternative, criticality. | Nếu plugin bị gỡ, tính năng nào dừng? |
| Platform | Android/iOS/web support, min OS/SDK, architectures/ABIs. | Có đáp ứng toàn bộ device matrix của APP-101? |
| Toolchain | Flutter/RN/KMP version range, AGP/Kotlin/JDK, Xcode/Swift, SPM/CocoaPods. | Upgrade có buộc thay toolchain không? |
| Permissions | Android manifest, iOS Info.plist/entitlements, network endpoints. | Có xin thêm quyền vượt mục đích? |
| Security | Advisories, transitive dependencies, privacy/data collection, native binary provenance. | Có đường xử lý vulnerability không? |
| Maintenance | Last reviewed/release, issue response, changelog, CI/tests. | Có thể cập nhật an toàn theo roadmap? |
| Cost | License/support, integration/upkeep/test/incident hours, exit estimate. | Plugin còn hiệu quả về kinh tế không? |
| Fork | Fork branch, base version, patch IDs, upstream PR, rebase date. | Chúng ta có sở hữu nghĩa vụ sửa fork không? |

**Số stars, lượt tải và tuổi bản release chỉ là tín hiệu**, không phải chứng minh an toàn/chất lượng. Một plugin có bản release cách đây 12 tháng nhưng API ổn định và có security contact có thể vẫn phù hợp; một package cập nhật hàng ngày nhưng có mã nguy hiểm không tốt hơn. Phải xem các bằng chứng khác nhau.

### 10.2. Record mẫu không chứa dữ liệu nhà cung cấp thật

~~~yaml
pluginId: GEO-BRIDGE
source: fictional-internal-registry
resolvedVersion: "2.4.0-fixture"
kind: platform-native-plugin
features:
  - foreground-location
platforms:
  android: supported-in-test
  ios: supported-in-test
owner: mobile-platform-team
dataClasses:
  - approximate-location
permissions:
  android: ["foreground-location"]
  ios: ["when-in-use-location"]
status: watch
localPatches: ["PATCH-01", "PATCH-02", "PATCH-03"]
nextReview: "2027-01-15"
exitOption: own-GeoPort-native-adapters
evidence:
  - "DEBT-017: repeated native-callback handling"
~~~

Đây là **YAML inventory ví dụ bên trong bài**, không phải metadata thật của lesson. `resolvedVersion` nên lấy từ lockfile/CI resolution đã xác minh thay vì gõ bằng tay; `dataClasses`/permissions là dữ liệu cần security review, không đủ bằng việc khai báo trong inventory.

### 10.3. Nhìn cả direct và transitive dependencies

Một plugin camera có thể phụ thuộc native image decoder, AndroidX, CocoaPods/Swift packages và thư viện network. Vấn đề security/license có thể nằm ở **transitive dependency** dù package top-level không có advisory. Dùng dependency graph/lockfile/SBOM và tools phù hợp hệ sinh thái. Ví dụ Flutter `pubspec.yaml` mô tả constraints, `pubspec.lock` ghi versions đã resolve; Gradle dependency graph/locking, npm/yarn/pnpm lockfile và SPM `Package.resolved` phục vụ các target tương ứng.

### 10.4. Không trộn dữ liệu quan sát và nhận định

Record nên ghi `lastReleaseDate`/`lastReviewedDate` (dữ kiện), `maintenanceRisk=high` (nhận định), `why="unsupported target SDK in verified build"` (bằng chứng) và `confidence`. “Maintainer bỏ rơi plugin” nếu chỉ có một Issue chưa trả lời là kết luận thiếu bằng chứng; cần policy window và severity.

## 11. Quy trình lựa chọn plugin mới: thử thay trước khi phụ thuộc sâu

### 11.1. Ba phương án tối thiểu để so

| Phương án | Ưu điểm | Nghĩa vụ dài hạn |
|---|---|---|
| Dùng plugin có sẵn, wrap bằng port | Time-to-market nhanh, cộng đồng sửa lỗi, ít native code của app. | Upstream compatibility, license, privacy, transitive dependency, lock-in. |
| Tự viết native Kotlin + Swift adapters | Toàn quyền SDK/permission/background behaviors, ít third-party integration layer. | Hai toolchains, platform changes, test matrix, staffing/bus factor. |
| Hybrid/plugin fork/managed SDK | Giữ API chung, tự sửa điểm thiếu, hoặc mua vendor support. | Fork divergence, license/support SLA, phí, vendor dependency. |

Đôi khi phương án tốt nhất là **bỏ tính năng** hoặc giảm scope — chẳng hạn chỉ dùng foreground vị trí thay vì background tracking — từ đó giảm quyền truy cập, plugin count và chi phí.

### 11.2. Proof of concept cần đo gì?

Trước khi đưa plugin vào domain:

1. Đọc license và quyền sử dụng/redistribution, kiểm nguồn package và maintainer.
2. Tạo một project spike theo **toolchain và dải OS thật** của app.
3. Test Android permission revoked/approximate, iOS authorization denied/restricted, background/foreground transitions.
4. Test Flutter/RN/KMP bridge schema/errors, cancellation/timeout, hot restart/Activity recreation/scene changes.
5. Profile startup, binary size, memory, battery/network, ANR/crash so với baseline **matched cohorts**.
6. Xác định dependency transitive, privacy endpoints/data policies, binary XCFramework/JNI packages.
7. Đánh giá upgrade path của framework/OS, release cadence và support response.
8. Đặt một adapter + fake implementation **trước** khi nhiều màn phụ thuộc trực tiếp plugin.
9. Viết exit plan: thay plugin bằng thứ khác cần đổi những modules/tests nào?

### 11.3. Checklist “adopt”

Không quyết định chỉ theo câu “plugin được 5.000 likes”. Hỏi **feature coverage**, supported OS/SDK, API contract, license, permission/privacy, maintainership, source provenance, security, performance, testability, upgrade plan và TCO. Plugin mã nguồn mở miễn phí về phí license nhưng không miễn phí thời gian tích hợp/kiểm thử/xử lý sự cố.

### 11.4. Cẩn trọng với plugin có cloud SDK đi kèm

Một SDK có tracking/analytics/cloud connection là dependency nghiệp vụ và privacy, không chỉ thư viện chức năng. Nó có thể thêm permissions/endpoints/collect device IDs và yêu cầu terms phí theo MAU, API calls hay devices. TCO phải xét **chi phí biến đổi theo usage** và pháp lý; không chỉ nhân số giờ developer.

## 12. Compatibility matrix: trước khi nâng phải biết nâng cái gì

### 12.1. Có nhiều chiều độc lập

| Trục | Android | iOS | Cross-platform layer |
|---|---|---|---|
| OS deployment | minSdk, targetSdk, runtime permission/background rules. | Minimum iOS target, device class, entitlement. | Runtime APIs supported on targets. |
| Compiler/build | JDK, AGP, Gradle wrapper, Kotlin, NDK, desugaring. | Xcode, Swift language mode, linker, XCFramework, SPM/CocoaPods. | Flutter/Dart hoặc RN/JS/Metro hoặc KMP/Gradle. |
| Native plugin | AndroidX/Manifest/ABI, Java/Kotlin version. | ObjC/Swift APIs, modules, Info.plist/privacy manifests. | Channel/bridge/Codegen/API package version. |
| App data | Room/SQLite schema, outbox; file storage. | Core Data/SQLite, Keychain, Data Protection. | Shared data model, serialized payload contract. |
| Delivery | AAB/APK, Play target policies/signature. | IPA/archiving, App Store policies/cert/profile. | CI runner image, build caching. |

**Không** mặc định một plugin chạy tốt trên Android emulator sẽ chạy tốt trên iPhone, hoặc một minor upgrade Flutter không thể có breaking behavior. Release notes, CI matrix và official compatibility tables phải được đọc **tại thời điểm nâng cấp**.

### 12.2. Ma trận mẫu dùng biến phiên bản, không giả đang dùng SDK nào

~~~text
APP-101 release baseline:
  Flutter: F_BASE
  Dart: D_BASE
  Android: AGP_A / Gradle_G / JDK_J / Kotlin_K / targetSdk_T
  iOS: Xcode_X / Swift_S / minimumIOS_I
  GEO-BRIDGE: resolved plugin P_BASE

Upgrade proposal UPG-024:
  Flutter: F_NEXT
  Android: AGP_A2 / Gradle_G2 / Kotlin_K2 / targetSdk_T2
  iOS: Xcode_X2 / Swift_S2
  GEO-BRIDGE: P_NEXT or internal adapter

Record:
  required / optional / incompatible for EACH dimension
  verification source and date for each vendor statement
  tests observed per device/OS/feature
~~~

Không có cặp phiên bản chính xác do Prime cung cấp, nên không bịa “AGP X bắt buộc Kotlin Y”. Ví dụ phiên bản ở mục này là symbolic. Dùng official AGP release notes, Xcode release notes và release matrix của framework/plugin ở ngày dự án quyết định.

### 12.3. Các constraint có thể va nhau

Plugin A cần minSdk mới hơn app đang hỗ trợ; plugin B kéo Kotlin/AGP khác; Flutter/RN version đang dùng không tương thích native extension mới; Xcode nâng Swift compiler khiến binary XCFramework cũ không link được. Dependency resolver tìm được **một tập version hợp lệ** không chứng minh runtime permissions và features hoạt động.

### 12.4. Không nâng tất cả trong một PR nếu không cần

Đổi Flutter + Android targetSdk + AGP + Kotlin + Xcode + GeoPlugin cùng lúc làm failure attribution rất khó. Tách theo lớp có tests/rollback, trừ khi vendor compatibility bắt buộc một nhóm thay đổi atomic. Dùng lockfiles và baseline manifest để tái lập trước/sau, ghi chính xác lý do nhóm nâng đồng thời.

## 13. Phát hiện sớm drift và phiên bản không còn hỗ trợ

### 13.1. Nguồn tín hiệu cần kiểm

- Official Android SDK, AGP, Kotlin, Gradle, JDK compatibility/release notes.
- Xcode/Swift/iOS minimum target, Apple developer news, certificate/capability requirements.
- Flutter breaking changes / packages changelog, React Native upgrade guides/native module notes.
- Kotlin Multiplatform compatibility documentation for Gradle/Android/iOS toolchains.
- Plugin/plugin vendor releases, security advisories, deprecated APIs, repository issues và support SLA.
- Package manager lockfile diff, dependency review, SBOM/third-party security scans.
- CI nightly compatibility lane trên preview OS/SDK khi khả thi; nội bộ không lấy bản beta làm release mặc định.
- Crash/ANR/OS-specific errors ở production cohorts, thời gian build/upgrade, số bug mỗi plugin.

### 13.2. Đừng gán “trễ phiên bản” đồng nghĩa “nguy hiểm”

Một plugin không nâng version vì không cần thay đổi có thể ổn định; một plugin luôn cập nhật vẫn có thể tạo breaking changes. Rủi ro tăng khi có **vulnerability chưa xử lý, toolchain incompatible, maintainer unresponsive đối với sự cố critical, license/permission mismatch hoặc không có phương án rút lui**. Ghi bằng chứng thay vì suy theo số ngày từ release.

### 13.3. Window kiểm tra gợi ý

Nhóm có thể dùng chu kỳ **hàng tuần** để scan advisories/store policy changes, **hàng tháng** để review version drift/issue response và **hàng quý** để cập nhật TCO/roadmap/exit plans. Đây chỉ là ví dụ governance, không là quy định Android/Apple. Critical remote exploit/privacy leak cần immediate triage dù chưa đến lịch.

### 13.4. Khi plugin không còn maintainer

Các lựa chọn:

1. **Chấp nhận tạm** nếu plugin cô lập, risk thấp, không có breakages, có owner/monitoring.
2. **Tự duy trì fork** có patch ledger, CI, license compliance và roadmap upstream/exit.
3. **Thay plugin** sau khi so compatibility/contract/data migration.
4. **Viết native adapter** nếu chức năng nhỏ/critical và plugin không đáp ứng.
5. **Giảm scope hoặc ngừng tính năng** nếu chi phí/rủi ro không còn hợp lý.

Fork có nghĩa nhóm đã nhận vai trò **maintainer** cho phần mình sử dụng; không làm giảm obligation chỉ vì mã nguồn ở repository khác.

## 14. Quy trình nâng cấp theo từng bước có thể kiểm và hoàn tác

### 14.1. Chuỗi thay đổi đề xuất

~~~mermaid
flowchart TD
    SIGNAL[Debt item / SDK advisory / target requirement] --> BASE[Record baseline, lockfile, owners, user impact]
    BASE --> POC[Compatibility spike on upgrade branch]
    POC --> ADAPTER[Update one plugin or platform adapter]
    ADAPTER --> TEST[Contracts, migrations, security, device/OS matrix]
    TEST --> GATE{Regression and policy gates pass?}
    GATE -->|No| FIX[Find incompatibility or choose alternative]
    FIX --> POC
    GATE -->|Yes| CANARY[Staged rollout / beta cohorts]
    CANARY --> MONITOR{Crash, ANR, sync, battery within limits?}
    MONITOR -->|No| ROLL[Stop/rollback/forward-fix by safe plan]
    MONITOR -->|Yes| RECORD[Update inventory, debt register, ADR and owner]
~~~

### 14.2. Thứ tự không cố định, lý do phải rõ

Ví dụ nâng từ một plugin location cũ: đo baseline → cập nhật adapter contract tests → nâng plugin/AndroidX/Swift compatibility → kiểm quyền/foreground/background → kiểm dữ liệu offline → beta → staged rollout → dọn code cũ. Nếu plugin mới bắt buộc AGP mới, có thể nâng toolchain trước trên branch riêng để xác định lỗi. Không biến đây thành công thức bất biến; release notes thực tế quyết định thứ tự.

### 14.3. Giữ lockfile và snapshot build

Khi thử plugin mới, chốt resolved versions trong lockfiles đúng theo package manager và giữ manifest baseline/CI runner image. Nếu không, “plugin update làm app lỗi” có thể thực chất do một transitive dependency âm thầm thay version. Pin quá lâu cũng có rủi ro security/OS compatibility; cần **managed upgrades** thay vì “không bao giờ đổi version”.

### 14.4. Data migrations làm rollback khó hơn revert Git

Khi phiên bản mới ghi DB schema v12, phiên bản cũ hiểu v11 có thể không mở được DB nếu user hạ app hoặc app bị rollback qua MDM. Tính backward/forward compatibility, outbox queued payload version, server/client mixed versions và key/credential migrations trước khi phát hành. **Git revert không tự khôi phục dữ liệu user**.

### 14.5. Trạng thái khó hoàn tác

- Store target SDK/min OS increase có thể loại thiết bị cũ.
- User đã cấp/từ chối quyền theo semantics mới; không tự reset được.
- DB đã migrate, plugin đã gửi operation lên server.
- App signing/keychain/entitlement thay đổi làm khả năng nâng cấp/xác thực khác.
- Plugin cloud SDK đã gửi telemetry sang vendor.

Đặt rollback plan theo từng tình huống: stop rollout/feature flag/forward-fix/migration recovery/server compatibility; không hứa “rollback bằng nút” nếu side effects không đảo ngược được.

## 15. Debt register + ADR: biến “khó nâng cấp” thành công việc đo được

### 15.1. Record `DEBT-017`

~~~yaml
id: DEBT-017
title: "Cô lập lời gọi vị trí vào GeoPort"
origin: "MVP trực tiếp gọi GEO-BRIDGE ở nhiều màn"
classification: platform-coupling
owner: mobile-platform-team
status: accepted-for-repayment
detectedAt: "2026-12-15"
nextReviewAt: "2027-01-15"
scope:
  platforms: [android, ios]
  modules: [field-note, map, capture-evidence]
currentRisk:
  kind: upgrade-fragility
  evidence: "Nhiều screens import plugin; PATCH-01..03"
estimates:
  principalEngineerHours: 80
  recurringInterestHoursPerQuarter: 28
  confidence: medium
decision:
  chosen: "Port + Android/iOS adapters + contract tests"
  alternatives: ["Keep direct calls", "Replace plugin immediately"]
acceptance:
  - "UI/domain does not import GEO-BRIDGE"
  - "Android/iOS permission and lifecycle tests pass"
  - "DRAFT-101 and OP-301 survive migration"
  - "Matched crash/latency cohorts show no regression"
~~~

Đây là **schema minh họa cho một khoản nợ** nằm trong bài, không được viết vào tệp YAML bài học. Số `80h/28h` là **ước tính bài tập**, không phải kết quả đã đo. Khi implement, sửa hướng dẫn acceptance dựa test fixtures và bằng chứng.

### 15.2. ADR cho quyết định chiến lược

ADR (Architecture Decision Record) nên ghi:

- Context: tại sao dùng plugin/native, constraints OS/performance/privacy.
- Options: plugin, adapter native, maintained fork, vendor SDK.
- Decision và lý do vào thời điểm đó, kỳ vọng TCO/risk.
- Consequences: phụ thuộc upstream, test matrix, những giả định cần theo dõi.
- Revisit trigger: deprecation, license change, critical vulnerability, expected TCO threshold, plugin unsupported.

Không ghi “đã chọn Flutter vì nhanh” rồi coi như ADR đủ; hãy ghi những gì khiến quyết định phải được **xem lại** khi dữ kiện đổi.

### 15.3. Trạng thái theo vòng đời

~~~text
observed -> triaged -> accepted | scheduled | mitigated
scheduled -> in_progress -> validating -> closed
validating -> reopened (if acceptance fails)
accepted -> due_for_review -> scheduled | accepted again
~~~

Trạng thái `accepted` **không** là xóa bỏ vấn đề; cần review/owner. `closed` phải có evidence tests/metrics sau sửa; “PR merged” chưa chứng minh plugin không còn gây nợ.

## 16. Chấm ưu tiên theo rủi ro và chi phí, không chạy theo tổng điểm mù quáng

### 16.1. Một công thức triage đơn giản

Giả định nhóm quy ước:

- **Impact I** từ 1–5: mức ảnh hưởng người dùng, dữ liệu, release hoặc doanh thu.
- **Likelihood L** từ 1–5: khả năng vấn đề xuất hiện trong kỳ xem xét.
- **Exposure E** từ 1–3: mức độ phổ biến tính năng/OS/device cohort.
- **Effort H**: giờ kỹ thuật dự kiến để khắc phục, có khoảng bất định.

\[
R_{\mathrm{triage}}=I\times L\times E
\]

Đây là **điểm thảo luận**, không phải xác suất hay expected monetary loss. Ví dụ `DEBT-017` có \(I=4,L=4,E=3\) ⇒ \(R=48\). Một lỗi giao diện nhỏ \(I=2,L=2,E=1\) ⇒ \(R=4\). Không có quy tắc pháp lý/OS buộc sử dụng công thức này; team có thể thay score với tiêu chí minh bạch hơn.

### 16.2. Override đối với sự cố nghiêm trọng

Một vấn đề lộ refresh token, mất dữ liệu ngoại tuyến, chặn hoàn toàn store approval hoặc vi phạm giấy phép **không** được xếp thấp chỉ vì số người dùng bị ảnh hưởng hiện tại nhỏ. Security/compliance/data-loss blockers phải đi theo SLA/incident process riêng, **override** thứ tự điểm công sức.

### 16.3. Priority gắn với cửa sổ thay đổi

| Ví dụ | Hành động | Lý do |
|---|---|---|
| Critical vulnerability đang khai thác trong plugin upload. | Chặn/mitigate ngay, thay/patch trước release. | Không chờ review quý. |
| Plugin chỉ cần nâng 2h, test đầy đủ và giảm drift. | Opportunistic maintenance trong sprint. | Principal thấp, giảm rủi ro tích lũy. |
| Refactor native bridge 80h, interest 28h/quý. | Đưa vào roadmap theo payback và release gates. | Có lợi khi được đo/confirmed. |
| Deprecated API chưa ảnh hưởng target hiện tại nhưng deadline đã xác định. | Đặt review và test lane trước hạn. | Không làm quá sớm, không để sát deadline. |
| Plugin còn ổn, không có active incidents và có exit plan. | Accept có thời hạn, theo dõi. | Không phải mọi version cũ là lỗi. |

### 16.4. Phân biệt confidence

Estimate 80h với confidence `low` không được báo cáo như con số chắc chắn. Ghi khoảng hoặc P50/P90 nếu có dữ liệu, nêu giả định kỹ năng/team availability. Với rủi ro thấp nhưng không biết upgrade effort, làm **time-boxed spike** 1–2 ngày để giảm bất định trước khi cam kết refactor lớn.

### 16.5. Không dùng một điểm rủi ro để ẩn ưu tiên sản phẩm

Backlog chung còn có customer value, release deadline, regulatory requirements, staffing, critical path và migration coupling. Có thể dùng WSJF/value-vs-effort hoặc portfolio trade-offs nhưng phải chỉ rõ data. Không biến metric thành mục tiêu “giảm debt count bằng mọi giá” rồi đóng ticket mà không sửa chất lượng.

## 17. Tính tổng chi phí sở hữu plugin và mã native

### 17.1. Thành phần TCO

Với khoảng đánh giá \(N\) năm:

\[
\mathrm{TCO}=\mathrm{InitialIntegration}
+\sum_{y=1}^{N}(
\mathrm{Maintenance}_y+
\mathrm{RegressionQA}_y+
\mathrm{IncidentRecovery}_y+
\mathrm{LicenseSupport}_y+
\mathrm{Infrastructure}_y)
+\mathrm{MigrationExit}
\]

Các khoản thời gian phải đổi sang cùng **đơn vị tiền** hoặc tổng giờ so sánh; không cộng giờ với VND trực tiếp. Tham số rủi ro như probability/expected-loss nên thành **kịch bản riêng** nếu thiếu dữ liệu xác suất. Chú ý double counting: nếu estimate “maintenance hours” đã gồm QA regression thì không cộng QA lần hai.

### 17.2. Ví dụ một năm — số liệu giả có thể tự tính

Giả sử chi phí nội bộ **600.000 VND/giờ kỹ thuật** (đã bao gồm chi phí nhân sự quy ước cho mô hình, không phải mức lương thị trường). Hai phương án cho `GEO-BRIDGE`:

| Hạng mục | Plugin + adapter | Tự viết native Android/iOS |
|---|---:|---:|
| Tích hợp/làm mới ban đầu | 36 giờ | Android 130 + iOS 110 = 240 giờ |
| Bảo trì mỗi quý | 12 giờ × 4 = 48 giờ/năm | 24 giờ × 4 = 96 giờ/năm |
| QA regression hàng năm | 32 giờ | 40 giờ |
| Sự cố kỳ vọng theo giả định | 18 giờ/năm | 10 giờ/năm |
| License/support | 8.000.000 VND/năm | 0 VND/năm trong fixture |

\[
H_{\mathrm{plugin,year1}}=36+48+32+18=\boxed{134\ \mathrm{h}}
\]
\[
C_{\mathrm{plugin,year1}}=134\times600\,000+8\,000\,000
=\boxed{88\,400\,000\ \mathrm{VND}}
\]

\[
H_{\mathrm{native,year1}}=240+96+40+10=\boxed{386\ \mathrm{h}}
\]
\[
C_{\mathrm{native,year1}}=386\times600\,000
=\boxed{231\,600\,000\ \mathrm{VND}}
\]

**Kết luận trong kịch bản này:** plugin thấp hơn \(143\,200\,000\) VND ở năm 1, **chưa tính các yếu tố chưa biết** (rủi ro vendor, scope thay đổi, hạ tầng, costs of exit, discount). Đây không phải giá thực của plugin hoặc định mức phát triển Android/iOS.

### 17.3. Không dùng một năm để kết luận mãi mãi

Trong năm 2/3 không lặp lại integration ban đầu nếu giả định không có rewrite:

\[
C_{\mathrm{plugin,recurring}}
=(48+32+18)\times600\,000+8\,000\,000
=\boxed{66\,800\,000\ \mathrm{VND/year}}
\]
\[
C_{\mathrm{native,recurring}}
=(96+40+10)\times600\,000
=\boxed{87\,600\,000\ \mathrm{VND/year}}
\]

TCO 3 năm không discount:

\[
\mathrm{Plugin}_{3y}=88{,}4+2\times66{,}8
=\boxed{222{,}0\ \mathrm{million\ VND}}
\]
\[
\mathrm{Native}_{3y}=231{,}6+2\times87{,}6
=\boxed{406{,}8\ \mathrm{million\ VND}}
\]

So sánh **một capability tương đương**, cùng expected requirements và cùng chất lượng kiểm thử; nếu plugin thiếu background location quan trọng còn native có, không được xem hai phương án tương đương chỉ vì chênh lệch TCO.

### 17.4. Exit/migration cost có thể đảo kết quả

Nếu plugin ngừng hoạt động và bắt buộc rewrite giữa vòng đời, thêm chi phí di chuyển một lần \(H_m\) giờ. Muốn plugin TCO 3 năm không vượt native theo fixture:

\[
222{,}0+0{,}6H_m\le406{,}8
\]
\[
H_m\le\frac{406{,}8-222{,}0}{0{,}6}
=\boxed{308\ \mathrm{hours}}
\]

Ví dụ migration **400 giờ** làm plugin 3-year TCO thành \(222+400\times0{,}6=\boxed{462\ \mathrm{million\ VND}}\), cao hơn native \(55{,}2\) triệu VND. Tuy nhiên migration không chắc xảy ra; mô hình cần các scenarios/probabilities có bằng chứng, không tự gán 400h là forecast chắc chắn.

### 17.5. Chi phí không quy ra giờ dễ dàng

Plugin có thể tăng binary size, quyền truy cập/vị trí gửi bên thứ ba, license obligations, SLA phụ thuộc vendor, rủi ro dữ liệu hoặc compliance. Các yếu tố này cần **risk register và hard gates**, không ép mọi điều thành tiền bằng một trọng số tùy ý. Một plugin rẻ hơn 50 triệu nhưng làm rò vị trí trái policy thì không hợp lệ.

## 18. Payback cho việc trả nợ và phân tích độ nhạy

### 18.1. Một phép tính debt interest minh họa

`DEBT-017` có principal 80h, interest giả định 28h/quý, và giả định sau refactor interest bị **loại bỏ hoàn toàn** (giả định mạnh):

\[
\mathrm{SimplePaybackQuarters}=\frac{80}{28}
\approx \boxed{2{,}86\ \mathrm{quarters}}
\]

Nếu cải tiến chỉ giảm interest từ 28 xuống 12h/quý, lợi ích là \(16\)h/quý và payback mới:

\[
\frac{80}{28-12}=\boxed{5\ \mathrm{quarters}}
\]

Chỉ số simple payback bỏ qua time value of money, thời gian thực hiện, biến động interest, test maintenance và sự cố hiếm. Nó hữu ích để **so sánh tương đối và xem lại**, không là căn cứ duy nhất quyết định.

### 18.2. Sensitivity table TCO 3 năm

| Kịch bản riêng | Plugin TCO 3 năm | Native 3 năm | Nhận xét |
|---|---:|---:|---|
| Không có migration, assumptions giữ nguyên | 222,0 triệu VND | 406,8 triệu VND | Plugin rẻ hơn 184,8 triệu. |
| Plugin rewrite một lần 200 giờ | 342,0 triệu VND | 406,8 triệu VND | Plugin vẫn rẻ hơn 64,8 triệu. |
| Plugin rewrite một lần 308 giờ | 406,8 triệu VND | 406,8 triệu VND | Break-even theo mô hình. |
| Plugin rewrite một lần 400 giờ | 462,0 triệu VND | 406,8 triệu VND | Native rẻ hơn 55,2 triệu. |

Các dòng **là các kịch bản độc lập**, không cộng lần lượt 200+308+400h vào cùng dự án. Không đưa số liệu “migration 400h” trở thành bằng chứng maintainer hiện không đáng tin.

### 18.3. Đừng nhầm chi phí chìm

Nếu đã bỏ 200 giờ tích hợp plugin năm ngoái, quyết định hôm nay phải xét **future incremental cost and risk**: giữ, upgrade, fork, thay, hoặc viết native từ thời điểm hiện tại. Chi phí đã bỏ ra là sunk cost trong quyết định so sánh, dù báo cáo lịch sử TCO vẫn ghi nhận. Đừng giữ một plugin có lỗ hổng vì “đã đầu tư quá nhiều”.

### 18.4. Cập nhật mô hình từ dữ liệu thật

Sau từng đợt nâng, ghi:

- Engineer hours trên PR/rebase/integration, tách QA và incident nếu có.
- License/support bills/seat/MAU/API usage.
- Crash/ANR/ticket attributable với plugin, theo cohort.
- Những lần nâng thành công/failed, build lead time.
- Khả năng thay thế, số màn/imports và test contract coverage.

Một nhà quản lý có thể dùng spreadsheet để tính chi phí, nhưng bài này chỉ cung cấp công thức; không có dữ liệu sản xuất để chứng minh kết quả nào là thực tế.

## 19. Supply chain, license, privacy và plugin vendor risk

### 19.1. Bốn câu hỏi khi kiểm nguồn

1. **Nguồn có xác định được không?** Registry package, maintainer, repository, signed releases/checksums hoặc provenance phù hợp.
2. **Dải phụ thuộc có biết không?** Direct/transitive Gradle/SPM/CocoaPods/npm/pub và binary SDKs.
3. **License/terms cho phép ứng dụng thương mại phân phối theo cách của ta không?** Có obligations về source/attribution/copy-left cần xử lý?
4. **Dữ liệu/quyền truy cập có phù hợp không?** Permissions, privacy manifests, network endpoints, device identifiers, telemetry và retention.

### 19.2. “Open source” không đồng nghĩa không có chi phí

Một plugin có license 0 VND vẫn có testing/upgrades/incident/fork cost. Một SDK tính phí theo số lượt gọi API/MAU có thể bùng chi phí khi app tăng người dùng; tính các tiers và vendor SLA. Một plugin closed-source có hỗ trợ chính thức có thể đáng tiền với use case rủi ro cao, nhưng cần đánh giá vendor lock-in/recovery.

### 19.3. Đánh giá license không dựa suy luận đơn giản

MIT/Apache/BSD, GPL/LGPL, dual-license hay source-available có obligations khác; việc liên kết code vào ứng dụng và phân phối dưới các nền tảng khác nhau cần legal review theo use case. Không tuyên bố mọi GPL plugin đều bị cấm hoặc mọi LGPL plugin luôn an toàn khi static linking; ghi license version, notices, SBOM và nhờ bộ phận pháp lý khi cần.

### 19.4. Tấn công dependency và binary artifact

Plugin có thể thêm postinstall scripts, Gradle plugins, Ruby/Pod hooks, XCFramework, JNI binary, network SDKs. Attackers có thể chiếm package name/version hoặc inject mã ở transitive packages. Giới hạn trusted registries, review lockfile diffs, pin/verify release digests, CI secrets isolation và scan advisories. **Dependency scanner không chứng minh toàn bộ binary an toàn** và có thể thiếu advisory.

### 19.5. Privacy/permission drift sau upgrade

Thay plugin camera có thể thêm microphone permission; thay maps SDK có thể gọi endpoint đo analytics; iOS privacy manifest hoặc Android Data safety khai báo có thể cần cập nhật. Compare merged Android Manifest, iOS Info.plist/entitlements/privacy reports và behavior mạng **trước/sau**. Nếu data collection khác policy, block rollout dù plugin build xanh.

### 19.6. Security issue có priority override

Một CVE/critical exploit đã xác thực cần triage theo exposure và mitigation, kể cả plugin “được sửa nhiều nhất quý này” không có cost estimate. Nếu chưa có patch upstream, lựa chọn disable feature, vendor hotfix, maintain fork hoặc native replacement theo threat model; không giấu nó vào tổng điểm TCO.

## 20. Đo tác động của plugin bằng dữ liệu thay vì cảm giác

### 20.1. Đặt baseline đúng

Trước mỗi upgrade, xác định:

~~~text
Build baseline:
  Android toolchain, AGP/Gradle/JDK/Kotlin versions
  iOS Xcode/Swift/min iOS versions
  Flutter/RN/KMP version, plugin resolved versions, lock hashes

Runtime baseline:
  app release version, OS/device cohorts
  crash-free users/sessions, ANR rate, p95 startup
  frame timing, memory peak, network bytes, battery/thermal
  offline draft integrity, sync success, duplicated operations

Engineering baseline:
  time to upgrade, CI build time, flaky tests,
  maintenance hours, number of plugin patches and incidents
~~~

### 20.2. KPI và điều dễ gây nhầm

| KPI | Diễn giải đúng | Sai lầm thường gặp |
|---|---|---|
| Crash-free sessions | Tỷ lệ sessions không crash trong cohort xác định. | So 100 users beta với 1 triệu users prod mà bỏ sample/OS mix. |
| Android ANR rate | Tỷ lệ ứng dụng không phản hồi theo định nghĩa nguồn đo. | Gán mọi ANR cho một plugin mới vì cùng ngày release. |
| p95 cold start | 95th percentile trong tập cold-start tương đồng. | Dùng average hoặc khác thiết bị/connection. |
| Memory/battery | Peak/energy theo scenario/device, frame timing. | Kết luận giảm pin chỉ từ kích thước plugin. |
| Plugin import count | Độ lan vào UI/domain, indicator coupling. | Càng ít imports thì luôn an toàn (adapter có thể che behavior xấu). |
| Patch divergence | Số local patches/rebase conflicts. | Patch count đơn thuần không đo độ khó nếu một patch là rewrite. |
| Engineering interest | Giờ extra do nợ trong kỳ, confidence/attribution. | Gộp tất cả feature work thành debt interest. |
| Build lead time | Thời gian PR→validated artifact, xét CI state. | So cold CI với warm cache mà không tách cohorts. |

### 20.3. Attribution cần test có đối chứng

Khi Flutter/Xcode/toolchain/SDK/plugin đổi cùng lúc, tăng crash có thể do nhiều thứ. Dùng staged flags, version cohorts, feature-specific trace IDs và controlled benchmark để tìm nguyên nhân. Plugin cost trong issue tracker nên có liên kết test/stack trace/commit và thời gian sửa; không gán mọi incident cho plugin chỉ vì nó là dependency mới.

### 20.4. Privacy của telemetry

Để đo chi phí plugin không cần lưu vị trí GPS của user, ảnh camera hoặc raw access token. Log `plugin_family`, `operation_category`, `os_version_bucket`, `error_class`, elapsed time buckets và synthetic correlation IDs theo privacy policy. SDK plugin có telemetry riêng cũng phải được review, không mặc định được bật.

## 21. Nâng cấp plugin ảnh hưởng offline/background và release

### 21.1. Đặc biệt chú ý dữ liệu bền

Một plugin đồng bộ/offline có thể đổi serialization, DB migration, outbox claim order, retry/idempotency và file URI handling. Nếu `DRAFT-101` chưa sync, upgrade **không được xóa bản gốc, reset owner hoặc gửi OP-301 bằng phiên B**. Test cả crash giữa migration và operation response lost, không chỉ happy-path sync.

### 21.2. Background execution là semantics OS, không là cam kết của plugin

Android WorkManager/foreground services và iOS BGTaskScheduler/background URLSession chịu giới hạn OS, năng lượng và quyền. Plugin có API `scheduleEveryMinute` **không bảo đảm** thực hiện mỗi phút khi app bị treo/kill. Sau upgrade, kiểm eligibility, notification/foreground-service policy, user-visible effects và fallback UX; tránh dùng plugin promise thay tài liệu OS.

### 21.3. Quyền truy cập có thể thay giữa runtime

Location permission bị revoke/approximate, Photos limited selection, notification denial, background permissions, camera/microphone grants và iOS entitlements có thể khác trên các OS. API contract phải mapping rõ **permission denied vs no data vs timeout**, để domain không làm sai quyết định; CI UI tests không thể thay thử trên device.

### 21.4. App-store compatibility deadline

Đợt nâng target SDK/min deployment target có thể phải tuân store policy theo thời điểm. Không hardcode lịch targetSdk hay ngày Apple yêu cầu một Xcode version trong bài chưa được giao; nhóm phải tra **chính sách store cập nhật** khi lên release calendar. Nếu có deadline bắt buộc, biến thành **release blocker theo lịch** chứ không để cùng nhóm low-priority refactor.

### 21.5. Hệ quả khi tăng min OS

Nâng minimum iOS/Android làm giảm device coverage; user trên OS cũ có thể không nhận cập nhật, data server compatibility vẫn cần đảm bảo. Tính tỷ lệ cohort thiết bị bị ảnh hưởng, retention, security patches và cost of supporting old OS; quyết định không chỉ dựa plugin yêu cầu minSdk cao hơn.

## 22. Chiến lược thay plugin hoặc thu hẹp mã native theo từng bước

### 22.1. Không rewrite một lần nếu có thể thay dần

Với `DEBT-017`, thay plugin vị trí có thể làm theo chiến lược strangler:

1. Tạo `GeoPort` và viết contract tests **trước** khi chuyển adapter.
2. Đổi các screens gọi plugin trực tiếp sang use case/port, giữ implementation cũ.
3. Tạo `NativeGeoAdapter` hoặc plugin mới phía sau cùng contract.
4. Canary trên device/OS matrix, so accuracy/privacy/performance và timeout.
5. Dùng feature flag **kiểm được theo phiên** để chuyển users/cohorts.
6. Nếu lỗi, ngừng rollout/đổi adapter về cũ khi data schema/API còn tương thích.
7. Gỡ plugin cũ, xóa patches/permissions/dependencies không còn cần.
8. Đóng `DEBT-017` chỉ sau khi không còn import/late callback/old data format đáng kể.

### 22.2. Feature flag không tự làm mọi thứ rollback được

Nếu plugin mới đã migrate DB, gửi dữ liệu tới server hoặc sửa background schedule, tắt flag không hoàn tác side effects. Kiểm **read-old/write-new**, dual-read/dual-write có owner/idempotency, database migrations và cleanup trước khi canary. Đừng dual-send một event có side effects nếu không có server de-dup contract.

### 22.3. Versioned contract để bridge có thể thay

~~~text
GeoPort v2:
  request: timeoutMs, maxAgeMs, desiredAccuracy
  response: lat, lon, accuracyM, observedAtEpochMs
  errors: PERMISSION_DENIED, UNAVAILABLE, TIMEOUT, UNSUPPORTED
  invariant: no cross-owner writes
  cancellation: clear subscriber when screen stops
~~~

Không expose native enum integer codes trực tiếp lên mọi screen. Khi schema khác, chuyển đổi ở adapter và thử trên cả hai OS; giữ backwards compatibility nếu hot update/JS runtime có thể khác native binary version.

### 22.4. Gỡ nợ khác với chuyển nợ

Nếu refactor chỉ dời mã `Platform.isAndroid` từ Widget vào một file dài 2.000 dòng không có tests, debt có thể vẫn tồn tại. Tiêu chí đóng: coupling giảm, test seams có, owner rõ, permissions không tăng, build/runtime stable, upgrade sau đó chứng minh ít giờ hơn (hoặc ít nhất không còn nguy cơ được định nghĩa).

## 23. Release gates cho nâng cấp plugin và platform code

### 23.1. Ma trận kiểm thử nhỏ nhưng đúng rủi ro

| Gate | Android | iOS | Shared/cross-platform |
|---|---|---|---|
| Compile/build | AGP/Gradle/Kotlin/JDK/NDK/manifest. | Xcode/Swift/SPM/profile/entitlements. | Flutter/RN/KMP package/bridge codegen. |
| Unit/contract | Fake GeoPort/permission and timeout. | Fake GeoPort/authorization/cancellation. | Shared payload parsing and error mapping. |
| Integration | Activity recreation, process kill, background constraints. | Scenes, lock, background task, Keychain/data protection. | Plugin method calls/event subscription lifecycle. |
| Device | Camera/location accuracy/permissions, low-memory. | iPhone/iPad hardware/OS variants, permissions. | App UI states and parity. |
| Data | Room/data migrations, account A/B, outbox. | Local DB/files/key storage, A/B. | DRAFT-101/OP-301 integrity. |
| Privacy/security | Merged manifest, SDK network endpoints, storage. | Info.plist/entitlements/privacy declarations. | License/SBOM/dependency/provenance. |
| Release | AAB signing and distribution settings. | Archive/IPA/ASC signing. | Staged rollout, crash/ANR/sync monitoring. |

### 23.2. Hành vi quan trọng hơn báo cáo “build xanh”

Plugin có thể compile nhưng không xử lý case permission denied; người dùng Android 13/14+ hoặc iOS version cụ thể gặp lỗi sau phát hành. Gate phải chạy **behavioral contract tests** cho các chức năng critical, không chỉ lint, build và snapshot UI.

### 23.3. Rollout theo cohort có kill switch khi có thể

Với plugin chỉ ảnh hưởng remote feature, có thể điều khiển bằng flag từ server và giảm cohort. Với binary native code/ABI/entitlements lỗi, tắt flag có thể không ngăn crash ở startup; cần hotfix mới qua store và kế hoạch rollback thực tế. Theo dõi crash-free sessions, ANR, startup, permission denial, offline-sync success theo app version/OS cohort.

### 23.4. Tiêu chí stop-rollout cần định trước

Ví dụ policy nội bộ giả: stop nếu migration làm mất một bản DRAFT-101 test, xảy ra cross-account sync hoặc crash/ANR vượt threshold đã thỏa thuận. Không lấy tỷ lệ lỗi trung bình của toàn app che regression ở một OS/ABI nhỏ nhưng quan trọng. Threshold định nghĩa bởi SLO/product risk, không mặc định các con số trong bài là chuẩn của Google/Apple.

### 23.5. Update documentation là một gate

Sau nâng, cập nhật resolved versions/lockfiles, owner, tested OS matrix, plugin patch status, migration notes, runbook khôi phục, known limitations và ADR. Một PR merged nhưng inventory vẫn ghi plugin cũ khiến đợt nâng sau phải điều tra lại, chính là interest mới.

## 24. Quản trị định kỳ: ai trả nợ, khi nào, bằng chứng nào?

### 24.1. Phân quyền không theo “người viết nhiều code”

| Vai trò | Trách nhiệm |
|---|---|
| Feature owner | Nêu user impact, requirements, acceptance cho chức năng. |
| Mobile platform owner | Theo dõi Android/iOS SDK, adapters, plugin inventory/upgrade windows. |
| Security/privacy reviewer | Xét permissions, data flow, SBOM, license escalation khi cần. |
| QA/release owner | Device matrix, migration tests, rollout/rollback evidence. |
| Product manager | Cân bằng roadmap với thời gian trả nợ và deadline store. |
| Tech lead/architect | Quyết định ADR, risk acceptance, exit strategy, debt closure. |

Team nhỏ có thể một người đảm nhận nhiều vai, nhưng **quyền quyết định** và **người nhận cảnh báo** phải rõ, đặc biệt với plugin có thể chặn release/đồng bộ offline.

### 24.2. Nhịp review gợi ý

~~~text
Weekly:
  inspect critical advisories, blocking CI/SDK issues
  triage new incidents and assign owners

Monthly:
  review plugin versions/license/privacy drift
  update debt interest and CI upgrade cost evidence
  select safe dependency upgrade batch

Quarterly:
  revisit TCO and build-vs-buy assumptions
  rehearse native adapter/plugin replacement if high risk
  review OS/store roadmap and release staffing
~~~

Đây là cadence **gợi ý**, không có nghĩa cứ đến quý mới sửa lỗi bảo mật. Một CVE critical, mất dữ liệu hay store deadline cần phản ứng theo urgency thực tế.

### 24.3. Ngân sách trả nợ không phải quota cứng cho mọi sprint

Một nhóm có thể dành **một phần capacity** cho migration/upgrade, nhưng tỷ lệ cố định không phù hợp mọi giai đoạn. Thời điểm sát deadline store có thể cần ưu tiên platform upgrades; giai đoạn MVP có thể chấp nhận debt được ghi nhận; lúc incident phải xử lý ngay. Dùng product roadmap và data để điều chỉnh, không lấy “20% sprint cho tech debt” làm chuẩn bất biến.

### 24.4. Khi nào đóng nợ?

Ít nhất: nguyên nhân đã được xử lý hoặc rủi ro được chấp nhận có thẩm quyền; acceptance tests pass; data migration và owner isolation kiểm; không mở thêm permissions trái policy; metrics không regression; inventory/ADR updated; không còn side effects chưa cleanup. Nếu mới “đổi tên class”, chưa chứng minh tác dụng, để `validating`.

### 24.5. Báo cáo cho stakeholder không chuyên kỹ thuật

Thay vì “giảm 2.000 dòng code native”, có thể báo:

> “Đợt nâng cấp GEO-BRIDGE trước đây phát sinh khoảng 28 giờ xử lý bổ sung mỗi quý theo ước tính. Đội đã cô lập lớp truy cập vị trí vào adapter và triển khai kiểm thử Android/iOS; các chỉ số đo sau hai đợt nâng tiếp theo sẽ xác nhận liệu thời gian hỗ trợ có giảm hay không. Rủi ro dữ liệu nháp ngoại tuyến và quyền vị trí được kiểm riêng.”

Đây là một **mẫu thông báo**, không phải báo cáo đo được. Nói rõ ước tính và điều chưa xác minh giúp người quản lý quyết định mà không bị thuyết phục bởi “điểm nợ giảm 80%” không có mẫu số.

## 25. Ma trận 48 ca kiểm thử theo dõi nợ, mã native và plugin

**T01–T48 là đề xuất kiểm thử**, chưa được chạy. Mỗi case có **setup → trigger → expected oracle → cleanup**; không phụ thuộc trạng thái của case trước nếu không nêu rõ chuỗi trong cùng ca. Dùng plugin/mock giả, không tải package chưa được kiểm, không dùng tài khoản user hoặc khóa ký thật để thí nghiệm.

### 25.1. T01–T12: ghi nợ, đánh giá ranh giới và native adapters

| Ca | Setup/trigger độc lập | Expected oracle |
|---|---|---|
| **T01** | Một PR thêm TODO “fix location later” nhưng không có owner/ticket. | Debt governance gate yêu cầu link/owner nếu là accepted debt có impact. |
| **T02** | Bug mất original ảnh sau cache eviction bị gọi là “debt thấp”. | Reclassify **data-loss defect/blocker**, không trì hoãn bằng score thấp. |
| **T03** | Android/iOS adapter có 500 LOC nhưng tests/coupling tốt. | Không tự đánh giá debt chỉ vì native LOC count. |
| **T04** | 14 screens import GEO-BRIDGE trực tiếp; refactor qua GeoPort. | UI/domain không import plugin; behavior giữ theo contract. |
| **T05** | GeoPort trả `PermissionDenied` khi user từ chối. | UI không tiếp tục dùng location/không crash. |
| **T06** | Android location permission bị revoke giữa check và read. | Adapter xử lý failure/recheck; không ghi sai nháp. |
| **T07** | iOS callback về sau khi Task bị cancel/scene đóng. | Không giữ delegate/leak hoặc áp stale result. |
| **T08** | Request yêu cầu location max age 30s, SDK trả cached point 5 phút. | Adapter reject/mark stale theo contract. |
| **T09** | Flutter channel đổi field `lat` thành `latitude` chỉ Android. | Cross-platform contract test fail trước release. |
| **T10** | Native plugin không được đăng ký trên test engine. | Adapter map MissingPluginException/unsupported state an toàn. |
| **T11** | RN module chạy legacy interface trong app New Architecture không tương thích. | Build/integration gate phát hiện và yêu cầu migrate/alternative. |
| **T12** | KMP common interface không có iOS implementation. | Build/DI integration fail; không ship “Android-only” ngoài ý muốn. |

### 25.2. T13–T24: dependency inventory, security, license và cost

| Ca | Setup/trigger độc lập | Expected oracle |
|---|---|---|
| **T13** | GEO-BRIDGE version trong inventory khác `pubspec.lock`. | CI/review phát hiện resolved-version drift và cập nhật bằng chứng. |
| **T14** | Transitive package C có security advisory được xác minh. | Dependency review xét exposure/patch, không chỉ direct plugin A. |
| **T15** | Plugin thêm Android microphone permission sau upgrade. | Manifest diff/privacy review block nếu ngoài product purpose. |
| **T16** | Plugin mới thêm endpoint telemetry bên thứ ba. | Data-flow/consent/security gate phát hiện. |
| **T17** | Plugin license đổi từ một loại sang license có obligations mới. | Legal/license review trước nâng/distribution. |
| **T18** | Plugin không có release 12 tháng nhưng passes tests và maintainer phản hồi. | Không tự gắn “unmaintained” chỉ theo ngày. |
| **T19** | Plugin có frequent releases nhưng đưa native binary không rõ nguồn. | Provenance/SBOM gate fail dù version mới. |
| **T20** | GEO-BRIDGE fork có PATCH-01..03, không lưu base version. | Debt record thiếu patch ledger, cần bổ sung trước rebase. |
| **T21** | Plugin giả định năm 1 với 134h ×600k +8m license. | Cost model trả **88,4 triệu VND**. |
| **T22** | Native giải pháp năm 1 386h ×600k. | Cost model trả **231,6 triệu VND**. |
| **T23** | Plugin năm 2 chỉ recurring 98h +8m. | Chi phí **66,8 triệu VND**, không tính integration lại. |
| **T24** | Plugin có TCO 3y 222m, native 406,8m; extra rewrite 400h. | Plugin 462m, cao hơn native 55,2m theo fixture. |

### 25.3. T25–T36: nâng SDK, dữ liệu offline và compatibility

| Ca | Setup/trigger độc lập | Expected oracle |
|---|---|---|
| **T25** | Flutter plugin upgrade chỉ thay Dart mà native Android Manifest thay permission. | Gate xem native merged manifest, không chỉ unit Dart. |
| **T26** | Nâng Flutter + AGP + Kotlin + Xcode đồng thời rồi build fail. | Chẩn đoán theo baseline/proposed matrix; tách thay đổi khi khả thi. |
| **T27** | Android minSdk mới cao hơn minSdk app yêu cầu. | Block/đánh giá user cohorts, không âm thầm bỏ support. |
| **T28** | iOS XCFramework binary cũ không link Xcode mới. | Dùng compatible vendor release/alternative; không bypass verify. |
| **T29** | Android plugin code vẫn dùng permission API deprecated. | Theo target OS/SDK kiểm semantics thật trước release. |
| **T30** | iOS app extension bị profile/entitlement mismatch sau plugin update. | Signing/export gate fail đúng lý do, không xóa entitlement bừa. |
| **T31** | DRAFT-101 chưa sync, plugin DB migration lỗi lúc process kill. | Durable draft recoverable, migration idempotent/transactional. |
| **T32** | OP-301 server commit nhưng ACK mất, plugin sync mới retry. | Same stable operation ID, server record count **1**. |
| **T33** | A logout/B login khi async plugin callback A về trễ. | Không đưa dữ liệu A vào B UI/cache/outbox. |
| **T34** | Plugin mới schedule background sync mỗi phút nhưng OS defer. | UX/worker state đúng; không hứa exact schedule. |
| **T35** | Release có migration DB v12, muốn rollback binary v11. | Test compatibility/forward fix, không coi git revert là data rollback. |
| **T36** | Tăng minimum iOS OS do plugin, 8% devices cohort cũ trong fixture. | Product approval nhận diện impact; không làm mất support im lặng. |

### 25.4. T37–T48: đo lường, release, ownership và governance

| Ca | Setup/trigger độc lập | Expected oracle |
|---|---|---|
| **T37** | Baseline crash rate đo trên prod toàn bộ, bản mới trên internal testers. | Báo cohorts không tương đương, không tự claim improvement. |
| **T38** | Giảm số imports plugin nhưng memory leak vẫn còn. | Debt closure FAIL nếu acceptance runtime không đạt. |
| **T39** | Plugin bị gỡ nhưng vẫn còn permission/SDK trong binary. | Manifest/Info.plist/SBOM cleanup gate phát hiện. |
| **T40** | Plugin canary làm tăng ANR ở Android OS bucket nhỏ. | Stop/mitigate theo threshold cohort, không lấy overall rate che. |
| **T41** | Code migration có flag off nhưng DB side effects đã chạy. | Rollback test không hứa đảo side effects. |
| **T42** | Crash app ngay startup trước khi feature flag tải về. | Flag remote không đủ kill switch; cần hotfix/rollout stop. |
| **T43** | Plugin upgrade PR pass lint, chưa test permission denied. | INCONCLUSIVE cho functional compatibility. |
| **T44** | Debt principal 80h, interest 28h/quý giảm hết sau refactor. | Simple payback khoảng **2,86 quý** theo giả định. |
| **T45** | Debt interest sau refactor còn 12h/quý. | Payback **5 quý**, không dùng 2,86. |
| **T46** | Security vulnerability confirmed nhưng score công sức cao. | Immediate security triage, không xếp cuối chỉ bởi effort. |
| **T47** | Debt ticket merged, không có test/metrics/docs. | Giữ `validating`, chưa đóng. |
| **T48** | Không có device iOS thật để kiểm background behavior sau upgrade. | Ghi **NOT TESTED/INCONCLUSIVE**, không tự PASS. |

### 25.5. Oracle và fixture cho từng tầng

- **Code/architecture:** count imports, dependency direction, adapter contract, unit/fake evidence, fork patch ledger.
- **Dependency:** resolved lockfile/graph, transitive packages, license, security advisories, native binary provenance, toolchain matrix.
- **Platform:** đúng OS/device permission/lifecycle APIs, signing, cold-start/ANR, cancellation, background restrictions.
- **Data:** owner A/B, DRAFT-101 not lost, OP-301 idempotency, DB/key migration.
- **Finance:** đồng nhất currency, hourly rates, time horizon, initial vs recurring, sensitivity/uncertainty.
- **Governance:** owner/review date, accepted risk, exact release acceptance, metric baselines, rollback/stop criteria.

Test sử dụng mock không tự chứng minh thật sự đã upgrade SDK hoặc thư viện native; với iOS lock-state/background/hardware và Android targetSdk/permission behavior phải dùng platform-specific test environments. Những điều chưa chạy phải được ghi đúng trạng thái.

## 26. Bài thực hành: quyết định giữ GEO-BRIDGE hay tự xây mã nền tảng

### 26.1. Dữ kiện chung

Nhóm APP-101 có ứng dụng Flutter với Kotlin/Android và Swift/iOS integrations. `GEO-BRIDGE` là plugin vị trí **giả**, có 3 local patches; `CAM-PLUGIN` là plugin camera **giả**. Phần domain có `DRAFT-101` chưa sync thuộc A và `OP-301` là một operation đồng bộ cần idempotency. Mọi tính năng mới phải hoạt động đúng khi user denied permissions, đổi tài khoản hoặc mất mạng.

Để tính chi phí, giả định:

| Tham số | Giá trị |
|---|---:|
| Engineer-hour cost (giả định, đã quy đổi) | **600.000 VND/giờ** |
| Plugin initial integration | **36 giờ** |
| Plugin quarterly upkeep | **12 giờ/quý** |
| Plugin QA regression | **32 giờ/năm** |
| Plugin incident recovery | **18 giờ/năm** |
| Plugin license/support | **8.000.000 VND/năm** |
| Native initial Android | **130 giờ** |
| Native initial iOS | **110 giờ** |
| Native combined quarterly upkeep | **24 giờ/quý** |
| Native QA regression | **40 giờ/năm** |
| Native incident recovery | **10 giờ/năm** |
| Native license | **0 VND/năm** trong fixture |
| Thời gian so sánh | **3 năm**, không chiết khấu |
| DEBT-017 principal | **80 giờ** |
| DEBT-017 interest trước cải tiến | **28 giờ/quý** |
| DEBT-017 interest sau cải tiến (scenario riêng) | **12 giờ/quý** |
| Debt score | \(I\) 1–5, \(L\) 1–5, \(E\) 1–3; \(R=I L E\). |

**Mỗi ca C1–C20 hoàn toàn độc lập.** Trước mỗi ca, giả định resets dữ liệu, phiên tài khoản, plugin versions, CI state và các khoản chi phí. Chỉ liên kết các bước nằm trong *chính* một ca; nếu C6 và C7 dùng số liệu TCO nền giống nhau, không có nghĩa phải cộng kết quả cả hai vào một dự án. Không tự thêm phí hạ tầng, thuế, chiết khấu, premium license hay xác suất sự cố chưa được đề cho.

### 26.2. Đề bài C1–C20

| Ca | Dữ kiện riêng | Câu hỏi |
|---|---|---|
| **C1 — Phân loại** | Original PHOTO-201 bị mất sau cache eviction, developer ghi “để quý sau trả nợ”. | Đây chỉ là tech debt có thể trì hoãn hay là defect? |
| **C2 — Interest** | DEBT-017 principal 80h, interest 28h/quý; refactor **loại bỏ toàn bộ** interest. | Simple payback bao nhiêu quý? |
| **C3 — Partial saving** | DEBT-017 principal 80h, interest sau refactor còn 12h/quý. | Simple payback thực là bao nhiêu quý? |
| **C4 — Risk score** | GEO-BRIDGE: Impact 4, Likelihood 4, Exposure 3. | \(R\) là bao nhiêu? Có phải % xác suất rủi ro không? |
| **C5 — Year 1 plugin** | Dùng toàn bộ các số liệu plugin năm 1 trong bảng chung. | Tổng giờ, tổng VND? |
| **C6 — Year 1 native** | Dùng toàn bộ số liệu native năm 1 trong bảng chung. | Tổng giờ, VND và chênh so plugin năm 1? |
| **C7 — Three years** | Plugin không phải rewrite; native upkeep như bảng. | TCO 3 năm mỗi phương án và chênh lệch? |
| **C8 — Exit threshold** | Plugin base TCO 3y 222 triệu, native 406,8 triệu; migration cần \(H_m\) giờ ở rate chung. | Ngưỡng giờ break-even là bao nhiêu? |
| **C9 — Migration 400h** | Plugin một lần rewrite thêm **400 giờ** trong 3 năm. | Plugin 3y TCO mới, hơn/kém native bao nhiêu? |
| **C10 — Migration 200h** | Plugin một lần rewrite thêm **200 giờ** trong 3 năm. | Plugin 3y TCO mới, hơn/kém native bao nhiêu? |
| **C11 — Import count** | Trước refactor có 14 screens import plugin, sau chỉ một adapter import. | Giảm bao nhiêu imports / %? Có chứng minh chất lượng tốt hơn không? |
| **C12 — Transitive issue** | Plugin A phụ thuộc B, B phụ thuộc C; C có advisory được xác thực. | Chỉ đổi A nếu chưa thấy patch là đủ chưa? |
| **C13 — Permission** | User iOS từ chối location; plugin trả generic null. | GeoPort cần mapping/UI như thế nào? |
| **C14 — Android target** | Bản plugin mới yêu cầu minSdk cao hơn phần thiết bị APP-101 còn phục vụ. | Có được nâng minSdk âm thầm không? |
| **C15 — iOS framework** | Plugin đóng gói XCFramework không tương thích Xcode dự kiến. | Phương án trước release? |
| **C16 — Fork patches** | GEO-BRIDGE có PATCH-01..03 chưa upstream, nâng lên bản major mới. | Cần inventory/kiểm gì trước rebase? |
| **C17 — Feature migration** | Chuyển sang native adapter; flag off nhưng DB migration đã chạy. | Có thể rollback bằng cách tắt flag không? |
| **C18 — License change** | Plugin free đổi sang dual-license với điều kiện mới. | Chỉ xem giá 0 VND và tiếp tục không? |
| **C19 — Offline safety** | Nâng plugin sync làm OP-301 bị server commit rồi client timeout và thử gửi bằng token B. | Bất biến và hành động đúng? |
| **C20 — Release cohort** | Bản mới giảm build time nhưng Android một nhóm OS tăng ANR, và chưa có test iOS locked-device. | Có thể kết luận upgrade pass toàn diện không? |

### 26.3. Sản phẩm cần nộp

1. **Debt register DEBT-017** với owner, root cause, impact, principal/interest, alternative, tests và review date.
2. **Plugin inventory GEO-BRIDGE/CAM-PLUGIN** có direct/transitive dependencies, native SDK/toolchain, permission/privacy/license, maintainer, fork patches và exit option.
3. **Compatibility matrix UPG-024** cho các Android/iOS SDK/toolchain/build/permission/DB versions, đặt `UNKNOWN` khi chưa có xác minh.
4. **C1–C20 worksheet**: mỗi ca có assumptions, decision, numeric derivation nếu cần, security/data gates và expected oracle.
5. **Sơ đồ adapter** cho Flutter/Android/iOS và test case cho denied permission, timeout, stale callback và data owner.
6. Tối thiểu 10 regression tests trong T01–T48; nêu test nào chạy bằng fake, emulator, iPhone thật hoặc store/test environment.
7. Một **TCO comparison** chi tiết year1/year2/year3, sensitivity \(H_m=0,200,308,400\) giờ, không gộp scenarios.
8. Release note/rollback plan giải thích rõ khi nào Git revert không thể đảo DB/outbox/cloud side effects.

### 26.4. Tiêu chí đánh giá

| Nhóm | Tỷ trọng đề xuất |
|---|---:|
| Debt taxonomy, owner/interest/priority | 20% |
| Native adapter và cross-platform plugin lifecycle | 20% |
| Dependency/license/security/toolchain/upgrade matrix | 20% |
| TCO, units, uncertainty/sensitivity | 25% |
| Offline data safety, tests, release/governance | 15% |

**Điều kiện loại:** mất DRAFT-101, gửi OP-301 sai account/trùng, dùng plugin xâm phạm dữ liệu/vượt quyền, hoặc release khi critical security block chưa giải quyết — **FAIL** dù chi phí plugin thấp hơn native.

## 27. Đáp án và phép tính C1–C20

### 27.1. Bảng đáp án tóm tắt

| Ca | Kết luận | Oracle |
|---|---|---|
| **C1** | Data loss là **defect nghiêm trọng**, không được xếp như debt có thể trì hoãn vô hạn. | Original còn sau cache eviction/process death. |
| **C2** | \(80/28\approx\)**2,86 quý**. | Interest loại bỏ hoàn toàn theo giả định. |
| **C3** | \(80/(28-12)=\)**5 quý**. | Tiết kiệm thực 16h/quý. |
| **C4** | \(4\times4\times3=\)**48 điểm**; không phải 48% probability. | Risk scoring có source/assumptions. |
| **C5** | Plugin năm 1 **134h; 88,4 triệu VND**. | Hours và fee không double count. |
| **C6** | Native năm 1 **386h; 231,6 triệu VND**, plugin rẻ hơn **143,2 triệu**. | Cùng scope/quality theo fixture. |
| **C7** | Plugin 3y **222,0 triệu**; native **406,8 triệu**; plugin thấp hơn **184,8 triệu**. | Không lặp lại initial hours năm 2/3. |
| **C8** | Break-even \(H_m=\)**308 giờ**. | Chi phí migration 0,6 triệu/giờ. |
| **C9** | Plugin 3y **462,0 triệu**, cao hơn native **55,2 triệu**. | Chỉ một rewrite 400h. |
| **C10** | Plugin 3y **342,0 triệu**, thấp hơn native **64,8 triệu**. | Chỉ một rewrite 200h. |
| **C11** | Từ 14 imports còn 1: giảm **13**, \(\approx92,86\%\); chỉ là proxy coupling. | Contract/performance/privacy vẫn cần kiểm. |
| **C12** | Không đủ; phân tích dependency graph, version C fix, resolver, patch/workaround, exposure. | C advisories được xử lý đúng dependency path. |
| **C13** | Map `permissionDenied`/explain UX, không coi null là vị trí 0 hoặc retry vô hạn. | Không xin quyền trái user choice. |
| **C14** | Không; đánh giá device cohort/support, plugin alternative, store policy và approval. | Không drop users im lặng. |
| **C15** | Vendor compatible XCFramework, managed source rebuild nếu hợp lệ hoặc thay native/plugin; test macOS/Xcode. | Link/sign/release gates pass. |
| **C16** | Ledger 3 patches, base diff/upstream PR, conflict, CI SDK tests, license/owner/exit. | Fork behavior không mất khi rebase. |
| **C17** | Không chắc; DB migration đã xảy ra, cần compatibility/migration recovery/forward fix. | Không làm dữ liệu không đọc được. |
| **C18** | Không; review license/terms/legal, rollout, alternative và TCO mới. | Distribution rights được xác thực. |
| **C19** | Giữ owner A, same OP-301 idempotency key, reconcile server; không gửi với token B. | Server record count 1; A/B isolated. |
| **C20** | Không; ANR regression cần triage/stop cohort, iOS locked test ghi INCONCLUSIVE. | Matched platform cohort tests. |

### 27.2. C1–C4: loại lỗi, hoàn vốn và điểm rủi ro

**C1:** Khi original PHOTO-201 chưa sync bị OS xóa vì nằm duy nhất trong cache, đó là data-loss defect với ưu tiên theo impact; debt kiến trúc underlying có thể là ticket khác. Chỉ chấp nhận việc không có backup nếu user/product đã hiểu và có policy, không lấy cache eviction làm hành vi đúng.

**C2:** Principal 80h, tránh được 28h/quý ⇒ \(80/28 \approx 2{,}857\) quý. **C3:** Sau cải tiến vẫn cần 12h/quý nên tránh được **16h/quý**, payback \(80/16=5\) quý. Không dùng 2,86 cho scenario C3.

**C4:** Điểm \(R=4\times4\times3=48\), đây là **ordinal triage heuristic**, không phải expected number of incidents hay xác suất 48%; severity data loss/security có thể override.

### 27.3. C5/C6: tính năm 1 đúng đơn vị

\[
H_{P1}=36+(12\times4)+32+18
=\boxed{134\ \mathrm{h}}
\]
\[
C_{P1}=(134\times600\,000)+8\,000\,000
=\boxed{88\,400\,000\ \mathrm{VND}}
\]

\[
H_{N1}=(130+110)+(24\times4)+40+10
=\boxed{386\ \mathrm{h}}
\]
\[
C_{N1}=386\times600\,000
=\boxed{231\,600\,000\ \mathrm{VND}}
\]

\[
\Delta C_1=231{,}6-88{,}4
=\boxed{143{,}2\ \mathrm{million\ VND}}.
\]

Native initial 240h là tổng cả Android+iOS, còn native upkeep 24h/quý là **combined** theo giả định. Nếu nhầm upkeep “24h cho mỗi nền tảng” sẽ tính sai đề.

### 27.4. C7: ba năm không tính integration lại

Plugin recurring hằng năm:

\[
(48+32+18)\times0{,}6+8=66{,}8\ \mathrm{million\ VND}.
\]

Native recurring hằng năm:

\[
(96+40+10)\times0{,}6=87{,}6\ \mathrm{million\ VND}.
\]

~~~text
PLUGIN:
  Y1 =  88.4 million VND
  Y2 =  66.8 million VND
  Y3 =  66.8 million VND
  SUM = 222.0 million VND

NATIVE:
  Y1 = 231.6 million VND
  Y2 =  87.6 million VND
  Y3 =  87.6 million VND
  SUM = 406.8 million VND

DIFFERENCE = 406.8 - 222.0 = 184.8 million VND
~~~

Mô hình không chiết khấu, không tính thuế hoặc biến đổi chi phí/license/feature parity; không tuyên bố plugin thực tế luôn tiết kiệm số tiền đó.

### 27.5. C8–C10: migration sensitivity độc lập

**C8:** \(222+0{,}6H_m=406{,}8\), nên \(H_m=(406{,}8-222)/0{,}6=\boxed{308h}\).

**C9:** 400h ×0,6 triệu =240 triệu; plugin tổng \(222+240=\boxed{462}\) triệu, cao hơn native \(462-406{,}8=\boxed{55{,}2}\) triệu.

**C10:** 200h ×0,6 triệu =120 triệu; plugin tổng \(222+120=\boxed{342}\) triệu, thấp hơn native \(406{,}8-342=\boxed{64{,}8}\) triệu.

Không cộng migration 200 và 400 ở cùng một ca. Giá trị migration là **kịch bản**, không bảo đảm sẽ xảy ra; có thể đưa probability/uncertainty theo evidence nếu muốn ra quyết định đầu tư.

### 27.6. C11: metric kỹ thuật chỉ là dấu hiệu

\[
14-1=13\ \text{imports removed},\quad
\frac{13}{14}\times100\%\approx\boxed{92{,}86\%}.
\]

Kết quả đo mức độ lan thư viện vào source, không chứng minh adapter đúng semantics hoặc giảm crash. Test GeoPort denied/timeout/accuracy, Swift/Kotlin lifecycle, backend ownership và số giờ nâng cấp sau đó.

### 27.7. C12/C16/C18: upstream, forks và license

**C12:** A→B→C là dependency graph. Advisory ở C cần kiểm version resolved, dependency path và có bị ảnh hưởng bởi điều kiện khai thác không; nâng A chỉ đủ nếu thật sự đưa C lên bản đã sửa hoặc cô lập/mitigate. **C16:** local patch ledger bắt buộc ghi base commit/version, mục đích PATCH-01..03, upstream issue/PR, tests và rebase conflicts. **C18:** license mới cần legal/compliance review và tính lại TCO; free download không bằng free redistribution.

### 27.8. C13–C15: đặc tính OS và compatibility

**C13:** User đã từ chối, adapter trả `permissionDenied`, UI cho chọn phương án không vị trí hoặc mở Settings khi user chủ động; không retry permission prompt vô hạn. **C14:** Không nâng minSdk im lặng; xác minh device cohort, product support commitments, alternative plugin/version, store deadline và policy approval. **C15:** Tìm binary compatible/vendor update hoặc dùng source-supported/native replacement, smoke test link/sign/entitlements trên Xcode mới; không bỏ verify signature để build xanh.

### 27.9. C17/C19: “tắt flag” không đảo database/server

**C17:** Data đã migrate v12 có thể không đọc bằng v11; cần forward/rollback migration strategy với integrity/backups, không tự hạ binary và mong DB quay lại. **C19:** A logout/B login không biến OP-301 thành operation B. Giữ A owner + stable key, reconcile status server, không gửi trùng; backend final record count **1** nếu idempotency contract đáp ứng.

### 27.10. C20: không dùng build speed để che release regression

Giảm CI time là một metric, nhưng ANR tăng trên một Android cohort là quality regression cần stop/mitigate theo SLO; chưa test iOS locked background behavior → đánh dấu **INCONCLUSIVE** cho nhánh đó. Test cùng cohort/device/OS/network/cache state trước/sau, giữ release gates đúng với data correctness/security.

## 28. Test harness: kiểm kiến trúc và chi phí trước khi quyết định nâng cấp

### 28.1. Tách logic kiểm thử khỏi API native

~~~text
FieldNoteUseCase
   -> GeoPort
       -> FakeGeoPort (deterministic unit tests)
       -> AndroidGeoAdapter (Android SDK integration tests)
       -> IOSGeoAdapter (iOS device/XCTest)
       -> FlutterGeoChannelAdapter (Dart/platform channel tests)

PluginInventory
   -> VersionResolver snapshot / lockfile comparison
   -> RiskPolicy (license, permissions, owner, advisory)
   -> CostModel (initial, recurring, migration, scenarios)
   -> ReleaseGate (contract + data migration + device cohorts)
~~~

Không cần quyền camera/GPS thật để chạy unit test tính TCO hay mapping `GeoOutcome`. Ngược lại, unit fake không xác nhận iOS background location hoặc Android foreground-service permission; phải chạy integration/device test tại tầng phù hợp.

### 28.2. Kotlin: test được đường lỗi quyền không có Android Context

~~~kotlin
class FakeGeoPort(
    private val configured: GeoOutcome
) : GeoPort {
    var callCount: Int = 0
        private set

    override suspend fun currentLocation(
        maxAgeMillis: Long,
        timeoutMillis: Long
    ): GeoOutcome {
        callCount++
        return configured
    }
}

class CaptureEvidenceUseCase(
    private val geo: GeoPort
) {
    suspend fun locationDescription(): String =
        when (geo.currentLocation(30_000L, 5_000L)) {
            is GeoOutcome.Available -> "location_attached"
            GeoOutcome.PermissionRequired,
            GeoOutcome.PermissionDenied -> "location_not_permitted"
            GeoOutcome.Unavailable,
            GeoOutcome.TimedOut -> "location_unavailable"
        }
}
~~~

Một test thiết kế (giả sử đã thêm `kotlinx.coroutines.test`/test source set):

~~~kotlin
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class CaptureEvidenceUseCaseTest {
    @Test
    fun deniedLocationDoesNotAttachCoordinates() = runTest {
        val fake = FakeGeoPort(GeoOutcome.PermissionDenied)
        val useCase = CaptureEvidenceUseCase(fake)

        assertEquals("location_not_permitted", useCase.locationDescription())
        assertEquals(1, fake.callCount)
    }
}
~~~

Test này chứng minh **use case không trực tiếp phụ thuộc Android SDK/plugin**, chưa chứng minh màn Flutter/Swift/iOS mapping chính xác, GeoPoint timestamps hợp lệ hoặc không có plugin data leaks. Integration test cần inject native source thật và test permission transitions, stale callbacks, foreground/background.

### 28.3. Dart: fake adapter cho Flutter

~~~dart
class FakeGeoRepository implements GeoRepository {
  FakeGeoRepository(this.result);
  final GeoResult result;
  int invocations = 0;

  @override
  Future<GeoResult> current({required Duration timeout}) async {
    invocations += 1;
    return result;
  }
}

Future<bool> shouldOfferLocationFallback(GeoRepository geo) async {
  final value = await geo.current(timeout: const Duration(seconds: 5));
  return value is GeoUnavailable;
}
~~~

Widget/unit test có thể truyền fake và assert UI fallback. Integration test **cần MethodChannel handler thực**, kiểm native payload version/error cases. Khi thay plugin, UI test không nên cần sửa vì `GeoRepository` contract giữ ổn định; đó là một chỉ dấu giảm coupling.

### 28.4. Swift: test pure domain protocol

~~~swift
import Foundation
import XCTest

struct FakeGeoPort: GeoPort {
    let value: GeoOutcome
    func currentLocation(
        maxAge: TimeInterval,
        timeout: TimeInterval
    ) async -> GeoOutcome { value }
}

final class GeoContractTests: XCTestCase {
    func testPermissionDeniedHasExplicitState() async {
        let port = FakeGeoPort(value: .permissionDenied)
        let result = await port.currentLocation(maxAge: 30, timeout: 5)
        switch result {
        case .permissionDenied:
            break
        default:
            XCTFail("Expected a denied state")
        }
    }
}
~~~

Swift code dùng các types/protocol từ mục 5 trong cùng test target. Test iOS `CLLocationManager` và app scene/cancellation riêng; một mock không mô phỏng entitlement/background scheduling hoặc OS permission prompt.

### 28.5. Kotlin pure TCO function và tính cùng đơn vị

~~~kotlin
data class CostInputs(
    val initialHours: Double,
    val recurringHoursPerYear: Double,
    val laborVndPerHour: Double,
    val annualLicenseVnd: Double
)

fun totalCostVnd(
    inputs: CostInputs,
    years: Int,
    oneTimeMigrationHours: Double = 0.0
): Double {
    require(years > 0)
    require(inputs.initialHours >= 0)
    require(inputs.recurringHoursPerYear >= 0)
    require(inputs.laborVndPerHour >= 0)
    require(inputs.annualLicenseVnd >= 0)
    require(oneTimeMigrationHours >= 0)

    val hours = inputs.initialHours +
        years * inputs.recurringHoursPerYear +
        oneTimeMigrationHours
    return hours * inputs.laborVndPerHour +
        years * inputs.annualLicenseVnd
}
~~~

Ví dụ sử dụng:

~~~kotlin
val plugin = CostInputs(
    initialHours = 36.0,
    recurringHoursPerYear = 98.0,
    laborVndPerHour = 600_000.0,
    annualLicenseVnd = 8_000_000.0
)
val native = CostInputs(
    initialHours = 240.0,
    recurringHoursPerYear = 146.0,
    laborVndPerHour = 600_000.0,
    annualLicenseVnd = 0.0
)

check(totalCostVnd(plugin, 3) == 222_000_000.0)
check(totalCostVnd(native, 3) == 406_800_000.0)
check(totalCostVnd(plugin, 3, 400.0) == 462_000_000.0)
~~~

Vì code dùng `Double` nên **không thích hợp tính tiền thật** cần precision/audit. Với accounting production có thể dùng `BigDecimal` hoặc integer smallest currency unit, rounding/discount/contract costs rõ. Trong bài, các giá trị là số nguyên VND/h và biểu thức đơn giản nên phép so sánh có thể tái lập; không suy ra phí thực tế.

### 28.6. Kiểm dependency registry bằng metadata, không tin string

~~~text
Given:
  inventory says GEO-BRIDGE resolvedVersion 2.4.0-fixture
  lockfile says actual version 2.5.0-fixture

Expected:
  fail inventory synchronization check
  or create review task with source/lockfile evidence

Given:
  plugin A -> library B -> C with confirmed advisory

Expected:
  identify resolved C version and exposure
  mark vulnerable/mitigated after verify, not solely by bumping A
~~~

Khi sản phẩm có Android/iOS native dependencies ngoài Flutter lockfile, cần lấy thêm Gradle dependency graph, CocoaPods/SPM resolutions và binary checksums. Một `pubspec.lock` đầy đủ vẫn không nhất thiết biểu diễn **mọi** native component được tích hợp sâu trong platform-specific sources.

### 28.7. Test migration bằng synthetic A/B data

~~~text
Setup:
  account A owns DRAFT-101, unsynced edit rev7
  OP-301 queued with stable key
  account B exists, no permission to read A data

Upgrade:
  run DB/plugin migration in test copy
  simulate process death before final commit
  relaunch; inspect transactional recovery

Assert:
  DRAFT-101 still readable by A
  B cannot see A draft/cache
  OP-301 remains owner A
  backend commit/retry produces one report
  app state exposes an explicit recovery path if needed
~~~

Test này phải có **DB transaction/fault injection** thực, không chỉ fake `migrationSucceeded=true`. Đối với background work iOS, App Store entitlement, power/memory pressure hoặc Android process death, dùng device/emulator/scenario-specific harness.

### 28.8. Kiểm license và quyền sau upgrade

~~~text
Before:
  Android Manifest permissions: LOCATION_FOREGROUND
  iOS Info.plist usage: WhenInUseLocation
  plugin data flow: no third-party telemetry verified

After:
  merged permissions includes MICROPHONE

Expected:
  gate flags permission drift
  security/product reviews actual plugin need
  release blocked if permission not approved
~~~

Không tự xóa microphone permission khi feature thực cần: phải đánh giá use case, user consent, runtime prompts và store privacy declarations. Mục đích gate là **phát hiện khác biệt có ý nghĩa**, không phải giữ manifest bất biến.

### 28.9. CI plan cho upgrade

~~~text
upgrade-proposal:
  validate dependency graph and license
  compile Android and iOS with approved toolchain
  run shared GeoPort contract tests
  run platform integration (permission/cancellation)
  run offline DB/outbox migration tests
  compare manifest, Info.plist and privacy endpoints
  canary OS/device cohorts if tests pass
  store result + owner + dates in debt register
~~~

Đây là **pipeline concept**, chưa phải GitHub Actions/GitLab YAML chạy được. Khi triển khai, build scripts/dependency actions phải được tin cậy; không chạy arbitrary forks với publishing secrets. Một upgrade PR có thể pass test nhưng cần người review license/security/migration trước release.

### 28.10. Quy tắc ghi test outcome

| Outcome | Ý nghĩa |
|---|---|
| **PASS** | Fault/điều kiện đã thực sự được kích hoạt, oracle và evidence đúng. |
| **FAIL** | Điều kiện xảy ra nhưng invariant/expected behavior bị vi phạm. |
| **INCONCLUSIVE** | Không đủ bằng chứng, test harness không thực hiện đúng đường cần kiểm. |
| **NOT TESTED** | Chưa có thiết bị/SDK/credential/vendor environment hoặc chưa chạy. |
| **BLOCKED** | Rủi ro chính sách/bảo mật ngăn việc chạy test hay release. |

Nếu một test “background location” chỉ gọi fake adapter foreground, không được báo đã kiểm iOS background policy. Báo rõ phạm vi để tránh **false confidence** khi nâng cấp nền tảng.

## 29. Anti-pattern: tưởng đã giảm nợ nhưng chỉ chuyển chi phí sang nơi khác

| Anti-pattern | Hậu quả | Điều chỉnh |
|---|---|---|
| Gọi mọi bug là tech debt. | Mất dữ liệu/security issue bị trì hoãn như backlog tùy chọn. | Triage defect/incident/debt riêng. |
| Dùng “nợ kỹ thuật cao” không có bằng chứng. | Không prioritise được, khó audit. | Debt record root cause, owner, metric, uncertainty. |
| Chấm debt theo LOC native. | Phạt code cần thiết, bỏ qua plugin rủi ro. | Đo cost of change, failure, exit options. |
| Chỉ ghi `TODO` không có owner/deadline. | Mất dấu khi người viết nghỉ việc. | Gắn ticket DEBT-ID/ADR/review trigger. |
| Đóng ticket khi PR merged, không có tests. | Nợ tiếp tục gây lỗi. | Acceptance + regression + release evidence. |
| Giữ khoản nợ vô hạn dưới trạng thái `accepted`. | Không còn người chịu trách nhiệm. | Explicit owner/nextReviewAt/exit trigger. |
| Refactor lớn không đo baseline. | Không biết kết quả tốt hay kém. | Lưu số giờ/quality trước-sau. |
| Dùng score \(R=I L E\) như xác suất thống kê. | Ước lượng rủi ro sai và gây quyết định giả chính xác. | Nêu heuristic, hard security gates riêng. |
| Chọn plugin chỉ vì nhiều lượt tải/stars. | Không biết owner, license, platform compatibility. | Inventory + proof of concept. |
| Xem plugin miễn phí license là miễn phí bảo trì. | Không dự toán upgrade/QA/incidents. | TCO cả vòng đời. |
| Plugin có bản release 12 tháng trước ⇒ chắc bỏ rơi. | Kết luận vô căn cứ. | Xem bug response, vulnerabilities, OS compatibility. |
| Plugin nhiều releases ⇒ chắc an toàn. | Có thể có supply chain compromise/breaking changes. | Review provenance/security/tests. |
| Không có plugin owner nội bộ. | Security advisories không ai xử lý. | Assign mobile-platform owner/backups. |
| Không kiểm direct/transitive dependencies. | Bỏ sót security/license ở native SDK con. | Lockfile/SBOM/dependency graph. |
| Dependency resolver build xanh ⇒ runtime luôn đúng. | Permission/lifecycle/ABI vẫn sai. | Contract/device integration tests. |
| Chỉ kiểm Flutter package Dart, bỏ Android manifest/Swift code. | Xin quyền ngoài ý muốn, iOS build fail. | Review platform-specific artifacts. |
| Dùng `if (Platform.isAndroid)` trong 14 Widgets. | Mọi upgrade sửa UI nhiều nơi. | GeoPort + adapters, centralized semantics. |
| Giấu plugin bằng class wrapper nhưng contract không có. | Vẫn trộn null/error/freshness/permissions. | Typed outcomes, timeout and lifecycle contract. |
| Domain import `android.location`/`CLLocation`. | Khó test/chia sẻ mã và thay SDK. | Domain-owned data types/interfaces. |
| Android adapter chỉ check quyền một lần. | Permission revoke race gây lỗi. | Handle runtime permission transitions. |
| Flutter MethodChannel string ở mọi màn. | Renaming/native mismatch khó phát hiện. | Versioned channel behind facade/tests. |
| iOS plugin giữ delegate sau scene destruction. | Leak/callback stale, privacy risk. | Lifecycle/cancellation owner/cleanup. |
| React Native dùng module legacy không kiểm architecture. | Upgrade RN breaking integration. | Check target RN New Architecture and Codegen. |
| KMP dùng `expect/actual` cho mọi thứ không cần. | Nhiều boilerplate khó fake/DI. | Interfaces + injection khi thích hợp. |
| Mã native ít hơn bằng cách để plugin thu mọi dữ liệu. | Privacy/compliance risk. | Data minimization/permission review. |
| Fork plugin nhưng không ghi base commit/patch IDs. | Rebase/merge conflict không trace được. | Patch ledger, upstream contributions, tests. |
| Đặt fork vô thời hạn mà không có owner. | Nhóm thành maintainer không nhận ra. | Periodic review, alternative/exit plan. |
| Plugin binary XCFramework không rõ nguồn. | Supply chain và migration khó kiểm. | Provenance/vendor SLA/alternative. |
| Đổi nhiều AGP/Kotlin/Xcode/Flutter/plugin cùng lúc. | Attribution khó, rollback phức tạp. | Layered change plan with baseline. |
| Không commit/apply lockfiles phù hợp. | Transitive versions tự thay, build không reproducible. | Resolved versions/CI snapshots. |
| Pin plugin vô thời hạn vì build đang xanh. | Bỏ lỡ security/SDK policy updates. | Managed upgrade cadence. |
| Tăng minSdk/min iOS chỉ để đáp ứng plugin, không review users. | Mất hỗ trợ cho thiết bị cũ. | Cohort impact/product decision. |
| Dùng plugin SDK background `everyMinute` như SLA. | OS trì hoãn/kill làm user mất tin tưởng. | Model OS scheduling constraints. |
| Coi rollback như Git revert. | DB/cloud side effects không đảo được. | Data migration/forward-fix/recovery. |
| Feature flag tắt nhưng plugin mới đã chạy DB migration. | Phiên cũ không đọc được data. | Safe rollout/versioned persistence. |
| Thử migration với DB rỗng. | Không thấy lỗi owner/outbox/unsynced drafts. | Synthetic A/B durable fixtures. |
| Sync plugin mới tạo operation ID khác mỗi retry. | Duplicate reports. | Server-enforced idempotency/stable key. |
| Logout A, callback cũ ghi vào B. | Cross-account disclosure. | Owner/generation guard tại write points. |
| Test Android emulator rồi tuyên bố iOS hardware pass. | Bỏ sót Core Location/background behavior. | Real-device matrix when necessary. |
| Tăng crash của OS nhỏ bị overall average che. | Rollout sai. | OS-specific cohort SLOs. |
| Đo cold baseline và warm upgraded build. | False speed gain. | Matched experimental conditions. |
| Đếm imports giảm ⇒ tuyên bố debt trả xong. | Có thể vẫn memory leak/privacy issue. | Contract/quality/interest evidence. |
| Sử dụng incident hours vừa trong maintenance vừa cộng lần nữa. | TCO bị phóng đại. | Define non-overlapping cost categories. |
| Nhân giờ năm đầu cho cả ba năm. | TCO plugin/native sai. | Initial once, recurring per year. |
| Cộng giờ trực tiếp với VND. | Sai đơn vị. | Quy đổi rate, fee, currency/horizon. |
| Cộng migration 200 và 400h từ hai scenarios độc lập. | Double-count exit cost. | Sensitivity cases tách rời. |
| Không tính vendor usage/seat-based pricing. | Cost tăng khi scale bị bỏ sót. | License/support/API/MAU scenarios. |
| Bỏ license/privacy gate vì plugin rẻ hơn. | Rủi ro pháp lý/bảo mật không được phép. | Hard gates outside cost optimization. |
| So plugin thiếu tính năng với native đáp ứng đủ. | Apples-to-oranges TCO. | Normalize capability, quality, SLAs. |
| Cho sunk cost quyết định giữ plugin nguy hiểm. | Tiếp tục chịu risk chỉ vì đã đầu tư. | Future incremental options and risk. |
| Báo cost estimate như actual measured. | Stakeholder hiểu sai. | Label estimates/confidence/source. |
| Không cập nhật inventory/ADR sau upgrade. | Mỗi lần nâng bắt đầu lại từ đầu. | Closure gates include documentation. |
| Root cause “plugin cũ” không có lỗi cụ thể. | Thay plugin không chữa nguyên nhân. | Repro/test evidence and causal analysis. |
| Chỉ chạy unit fake và báo production compatible. | Không kiểm native device/toolchain/store. | Integration/device acceptance and INCONCLUSIVE. |

## 30. Checklist kiểm soát nợ kỹ thuật, mã nền tảng và plugin trước release

### 30.1. Phân loại và ghi nhận

- [ ] Mỗi item được phân loại defect, debt, feature, platform mandate hay routine upkeep.
- [ ] Data loss/security/privacy/regulatory blockers không bị xếp thấp vì debt score.
- [ ] Debt ID/title/owner/affected modules và ngày xem lại rõ.
- [ ] Có root cause và reproduction/evidence, không chỉ symptom.
- [ ] Principal/interest/tác động được ghi cùng giả định và confidence.
- [ ] Có alternatives và lý do chấp nhận/sửa/thay plugin.
- [ ] ADR có decision, trade-offs, revisit triggers và exit option.
- [ ] Không dùng native LOC hay số plugin làm KPI chất lượng duy nhất.
- [ ] Acceptance criteria và rollback/migration được nêu trước khi code.

### 30.2. Plugin inventory và supply chain

- [ ] Có package identity, registry, resolved version, checksum/commit khi phù hợp.
- [ ] Direct và transitive dependencies được inventory bằng lockfile/graph.
- [ ] Owner/maintainer upstream/contact/release notes/last review được ghi.
- [ ] Plugin fork có upstream base + patch IDs + tests + rebase plan.
- [ ] License version/attribution/redistribution obligations được review.
- [ ] Security advisories và native binary provenance được kiểm.
- [ ] Thay đổi manifest/Info.plist/entitlements/privacy data flows được diff.
- [ ] Plugin có permissions/network endpoints phù hợp product purpose.
- [ ] Không thêm SDK analytics/tracking ngoài privacy policy.
- [ ] Có exit path nếu maintainer bỏ hỗ trợ/breaking change.
- [ ] Không kết luận an toàn chỉ dựa vào stars, downloads hay release age.
- [ ] TCO bao gồm fee/license/support và developer/QA/incident work.

### 30.3. Mã Android native

- [ ] Android feature adapters không làm domain import Android Context/SDK classes.
- [ ] Permission states và revoked/approximate access được mapping.
- [ ] Activity/Fragment/Compose/coroutine lifecycle và cancellation đúng.
- [ ] Camera/media/storage URI grants không rò files/private data.
- [ ] WorkManager/foreground service semantics và OS restrictions được test.
- [ ] AGP/Gradle/JDK/Kotlin/NDK/targetSdk/minSdk compatibility được kiểm.
- [ ] Manifest merged permissions/services/queries không drift ngoài scope.
- [ ] Emulator/test devices bao gồm OS/API/ABI quan trọng.
- [ ] Android release variant/signing/bundle build pass sau nâng.
- [ ] Offline DRAFT-101/OP-301 persist đúng qua process death.

### 30.4. Mã iOS native

- [ ] iOS adapters/protocols che Core Location/AVFoundation/API details khỏi domain.
- [ ] Authorization/accuracy/permission-denied/timeout/cancellation có contract.
- [ ] Scene/SwiftUI/UIKit lifecycle và delegate ownership được test.
- [ ] BackgroundTasks/URLSession behavior kiểm theo iOS scheduling.
- [ ] File Data Protection, Keychain và account scope không bị phá khi nâng.
- [ ] Xcode/Swift/iOS deployment target/SPM/CocoaPods/XCFramework compatibility được xác minh.
- [ ] App Group/extension/entitlements/privacy settings đúng.
- [ ] iPhone/iPad thật được thử khi hardware/background requirements cần.
- [ ] Archive/IPA signing/export/TestFlight acceptance kiểm đúng track.
- [ ] DB/file migration và local draft không bị mất sau nâng.

### 30.5. Cross-platform contracts

- [ ] Flutter/RN/KMP code có port/interface và fallback phù hợp.
- [ ] Không rải MethodChannel/native module names ở mọi screen.
- [ ] Method payload fields/version/errors được test trên cả Android/iOS.
- [ ] React Native architecture/native module support được kiểm theo version.
- [ ] KMP `commonMain` không phụ thuộc SDK riêng nếu không có lý do.
- [ ] Fake adapters kiểm domain logic; native integrations kiểm behavior thật.
- [ ] Permission denial, stale location, timeout và lifecycle behaviors có UX.
- [ ] Không ghép local account A callback vào session B khi upgrade.
- [ ] Plugin-specific knowledge có owner khác với product domain semantics.
- [ ] Alternative/exit plan không yêu cầu rewrite toàn UI nếu có thể tránh.

### 30.6. Compatibility và migration

- [ ] Có baseline toolchain/dependency/lockfile manifest trước upgrade.
- [ ] Đọc official breaking changes và plugin compatibility matrix.
- [ ] Upgrade theo lớp nhỏ hoặc ghi lý do bắt buộc nâng một nhóm atomic.
- [ ] Không tăng minSdk/min iOS ngoài product approval/user cohort review.
- [ ] Device/OS/permission/ABI/feature tests đủ rủi ro.
- [ ] DB schema, on-disk files và queued operation versions được test migration.
- [ ] Crash giữa migration và mất mạng có recovery.
- [ ] Stable idempotency keys được giữ khi retry OP-301.
- [ ] Rollback/forward-fix tách rõ code vs DB/cloud side effects.
- [ ] Canary/staged rollout và stop conditions được đặt từ trước.
- [ ] Crash/ANR/performance được so theo matched platform cohorts.
- [ ] Chỉ đóng debt sau khi behavior/metrics/ownership/docs đạt.

### 30.7. TCO, báo cáo và governance

- [ ] Phạm vi plugin/native đáp ứng capability/SLAs tương đương khi so.
- [ ] Tách initial và recurring hours, QA và incident không double count.
- [ ] Đơn vị giờ/VND/horizon/license được chuẩn hóa.
- [ ] Có sensitivity cho migration/exit/vendor fee và confidence.
- [ ] Không suy TCO thấp hơn = security/privacy được chấp nhận.
- [ ] Payback tính trên **net savings** sau refactor, không gross interest.
- [ ] Sunk cost không dẫn tới giữ plugin không phù hợp.
- [ ] Owner/review cadence và evidence sau thay đổi được ghi.
- [ ] Logs/analytics chỉ dùng privacy-safe categories, không raw user data.
- [ ] Test chưa thực sự chạy hoặc không khớp fault phải ghi INCONCLUSIVE.
- [ ] Báo cáo stakeholder phân biệt estimate vs measured/validated result.

## 31. Câu hỏi tự kiểm tra và đáp án gợi ý

### 31.1. Bộ câu hỏi

**Câu 1.** Nợ kỹ thuật khác defect, feature request và routine upkeep ở những điểm nào?

**Câu 2.** Một plugin đang chạy tốt nhưng chưa cập nhật 12 tháng có chắc là khoản nợ không?

**Câu 3.** Principal và interest của nợ kỹ thuật nên được đo hoặc ước lượng thế nào?

**Câu 4.** Vì sao không thể dùng số dòng code Kotlin/Swift để kết luận app có nhiều nợ?

**Câu 5.** Một debt record tối thiểu cần có những trường nào?

**Câu 6.** Vì sao item `accepted` vẫn cần owner và hạn xem lại?

**Câu 7.** Giải thích dependency inversion và vai trò của `GeoPort` trong APP-101.

**Câu 8.** Contract của một location adapter phải quy định những hành vi nào ngoài `latitude/longitude`?

**Câu 9.** Vì sao UI không nên gọi Android `FusedLocationProviderClient` hoặc iOS `CLLocationManager` trực tiếp nếu app cần khả năng thay thế?

**Câu 10.** Nếu Android permission bị revoke giữa lúc check và đọc, adapter nên làm gì?

**Câu 11.** Một Flutter MethodChannel đổi field `lat` thành `latitude` ở Android nhưng không đổi iOS; lỗi gì xuất hiện?

**Câu 12.** Plugin Flutter có phải chỉ gồm Dart không? Vì sao điều này ảnh hưởng bảo trì?

**Câu 13.** React Native New Architecture có ý nghĩa gì đối với việc lựa chọn native module?

**Câu 14.** Với KMP, khi nào interfaces + dependency injection phù hợp hơn `expect/actual`?

**Câu 15.** Một native adapter có 500 dòng nhưng được test tốt có nên bị xem là nợ cao hơn plugin 50 dòng chưa có maintainer?

**Câu 16.** Trường nào không thể thiếu trong plugin inventory? Vì sao cần internal owner?

**Câu 17.** Direct dependency và transitive dependency khác nhau thế nào?

**Câu 18.** Tại sao `pubspec.lock`/`Package.resolved`/Gradle lockfile hữu ích nhưng không chứng minh runtime compatibility?

**Câu 19.** Vì sao license miễn phí không đồng nghĩa chi phí sở hữu bằng 0?

**Câu 20.** Một plugin mới thêm microphone permission dù chỉ dùng camera still-photo; quy trình kiểm nào cần chạy?

**Câu 21.** Android toolchain compatibility có những trục nào cần ghi lại?

**Câu 22.** iOS plugin phụ thuộc những thành phần nào ngoài Swift source?

**Câu 23.** Vì sao nâng Flutter, AGP, Kotlin, Xcode và 5 plugin cùng lúc có thể nguy hiểm?

**Câu 24.** Việc tăng minSdk/min iOS cần quyết định của ai và bằng chứng nào?

**Câu 25.** Một bản fork có 3 patches chưa upstream gây nghĩa vụ gì?

**Câu 26.** Nếu plugin không có maintainer phản hồi, hãy nêu bốn phương án xử lý có kiểm soát.

**Câu 27.** Khi thay plugin bằng native adapter, điều gì cần giữ ổn định?

**Câu 28.** Vì sao tắt feature flag chưa chắc rollback được DB migration và server operations?

**Câu 29.** Với `DEBT-017` principal 80h và tránh được 28h/quý, simple payback bao nhiêu quý?

**Câu 30.** Nếu refactor chỉ giảm interest từ 28 còn 12h/quý, simple payback thay đổi ra sao?

**Câu 31.** Vì sao điểm \(R=I\times L\times E\) không phải % xác suất sự cố?

**Câu 32.** Một security leak có score thấp do ít users, có thể trì hoãn theo score không?

**Câu 33.** Với plugin 134h năm 1, rate 600.000 VND/h và license 8 triệu, tổng chi phí bao nhiêu?

**Câu 34.** Với native 386h năm 1 và cùng rate, tổng chi phí bao nhiêu?

**Câu 35.** Tính TCO 3 năm plugin/native trong fixture khi không có migration.

**Câu 36.** Nếu plugin cần rewrite 400h một lần trong kỳ 3 năm, kết quả so với native thế nào?

**Câu 37.** Tại sao phải tách initial cost và recurring cost, tránh cộng cùng hạng mục hai lần?

**Câu 38.** Khi quyết định thay plugin hôm nay, sunk cost của năm ngoái cần được hiểu thế nào?

**Câu 39.** Nêu ít nhất tám kiểm thử quan trọng trước khi nâng plugin đồng bộ/vị trí.

**Câu 40.** Khi nào có thể đóng một debt item sau khi refactor đã merge?

### 31.2. Đáp án và lý do

1. Debt là nghĩa vụ/interest do quyết định/kiến trúc làm thay đổi sau khó tốn hơn; defect là behavior sai, feature là capability chưa có, routine upkeep là công việc bảo trì bình thường. Có thể liên quan nhưng không đồng nhất.
2. Không. Cần bằng chứng OS/toolchain compatibility, security advisories, maintainer response, test behavior và exit risk; release age đơn lẻ không đủ.
3. Principal = giờ/chi phí sửa gốc vấn đề; interest = giờ/phát sinh thêm do trì hoãn trong mỗi kỳ. Ghi estimate/source/confidence, không trộn QA đã tính ở khoản khác.
4. LOC không cho biết owner, test, coupling, security và effort nâng cấp; mã native ổn định có thể ít nợ hơn plugin nhỏ nhưng không thể sửa.
5. ID, title, owner, scope, root cause, impact, evidence, principal/interest, alternatives, risk, next review, acceptance/tests, migration/rollback và status.
6. Risk chưa biến mất; owner phải theo dõi trigger mới như advisory, OS deprecation, license change hoặc cost threshold, không để `accepted` trở thành nghĩa quên.
7. Domain/use case phụ thuộc `GeoPort` trừu tượng; Android/iOS/plugin adapters triển khai port, nên đổi SDK không buộc sửa logic mọi màn và có thể inject fake.
8. Permissions, precision/accuracy, freshness, timeout, cancellation, lifecycle/background, privacy, errors, ownership, callback lifetime.
9. UI/domain gắn thẳng SDK làm khó unit test, tăng nơi cần sửa khi API đổi, trộn quyền/lifecycle logic vào màn hình.
10. Xử lý revoke race/exception, trả explicit permission/error state và không dùng dữ liệu trái quyền; không coi check ban đầu bảo đảm quyền mãi.
11. Schema mismatch có thể tạo null/cast errors hoặc dữ liệu sai; versioned contract tests trên cả Android/iOS cần phát hiện.
12. Không. Plugin Flutter có thể chứa Kotlin/Java, Swift/ObjC và native dependencies, nên vẫn chịu trách nhiệm nâng hai OS/toolchains.
13. TurboModules/Codegen/native API compatibility phụ thuộc RN version/architecture; plugin chỉ quảng cáo “supports RN” chưa chứng minh hoạt động với architecture app đang chạy.
14. Khi cần nhiều implementations, DI/test fakes và tránh boilerplate per target; Kotlin docs hướng dùng interfaces/DI khi phù hợp, `expect/actual` cho access platform-specific nhỏ.
15. Không. Chất lượng dựa cost of change, maintainership, rủi ro, tests và business needs, không phải LOC.
16. Package/source/resolved version, platforms/toolchains, native permissions, license/privacy, maintainers, internal owner, advisories, fork patches, cost/exit; owner chịu trách nhiệm xử lý sự cố/upgrade.
17. Direct được app khai báo; transitive là dependency được kéo qua package khác, vẫn có thể ảnh hưởng license, build, security và runtime.
18. Lockfiles giúp resolved versions tái lập, nhưng không kiểm permissions, hardware, iOS entitlements, runtime background, link/ABI và data migrations.
19. Phí license 0 nhưng integration, regression QA, developer upkeep, incidents, build infrastructure, exit/migration và privacy/legal review vẫn có chi phí.
20. Compare merged manifest/Info.plist/privacy declarations và data flow trước-sau, xác minh cần microphone không, xin quyền/UX có hợp pháp, block nếu ngoài scope.
21. minSdk/targetSdk/compileSdk, AGP, Gradle wrapper, JDK, Kotlin, AndroidX/NDK/ABI, manifest merge và device cohorts.
22. Xcode/Swift version, min deployment target, framework/Swift Package/CocoaPods/XCFramework build, signing/entitlements, Info.plist/privacy, scene/lifecycle và hardware.
23. Failure attribution khó, dependency conflicts/rollback/data migrations chồng lên nhau; nên chia theo lớp với tests hoặc ghi rõ lý do upgrade nhóm atomic.
24. Product/release/platform/security owners theo tác động; cần user OS distribution, support obligations, store deadlines, plugin compatibility, migration and UX evidence.
25. Nhóm trở thành maintainer của phần fork: ghi base version/patch IDs, regression tests, rebase conflicts, upstream PR, license và exit owner.
26. Accept có hạn/risk monitor; giữ maintained fork; chuyển plugin; viết native adapter; cũng có thể giảm/bỏ scope nếu không còn hợp lý.
27. Behavior contract, user-facing permission states, data schema/ownership, outbox IDs, privacy policy và release quality; changes nên nằm sau port.
28. Feature flag không undo DB schema, deleted files, server commits hoặc đã gửi telemetry; cần migration/forward-fix/version compatibility plan.
29. \(80/28\approx2{,}86\) quý, giả định interest được loại bỏ hoàn toàn.
30. Tiết kiệm ròng \(28-12=16\)h/quý; \(80/16=5\) quý, không phải 2,86.
31. I/L/E là ordinal scores theo policy, nhân để xếp hạng tương đối; không có calibration xác suất từ thống kê thật.
32. Không. Security/privacy/data-loss blockers có override process và triage theo severity/exposure, không đợi đủ điểm hoặc tới review quý.
33. \(134\times600\,000+8\,000\,000=\boxed{88\,400\,000\ \mathrm{VND}}\).
34. \(386\times600\,000=\boxed{231\,600\,000\ \mathrm{VND}}\).
35. Plugin \(88{,}4+66{,}8+66{,}8=\boxed{222{,}0}\) triệu; native \(231{,}6+87{,}6+87{,}6=\boxed{406{,}8}\) triệu VND; plugin thấp hơn 184,8 triệu trong mô hình.
36. Plugin \(222+400\times0{,}6=462\) triệu, cao hơn native \(462-406{,}8=\boxed{55{,}2}\) triệu VND.
37. Initial integration xuất hiện một lần; quarterly upkeep ×4 mỗi năm; không tính incident hours lại nếu đã nằm trong upkeep và không cộng giờ trực tiếp với fee VND.
38. Chi phí đã phát sinh là sunk cost khi chọn tương lai; so future incremental cost/risk options, nhưng vẫn ghi chi phí lịch sử trong báo cáo TCO.
39. Ví dụ: dependency graph, Android/iOS build, permission denied/revoked, stale callback, timeout/cancellation, background policy, DRAFT-101 migration/process death, OP-301 idempotency, owner A/B isolation, privacy permissions, memory/ANR, store signing và beta rollout.
40. Khi root cause được giải quyết/mitigated có quyền chấp nhận; acceptance/test/device metrics đạt, data migration safe, owner/ADR/inventory cập nhật, release evidence pass và không còn residual unknown risks bị giấu.

## 32. Nguồn tham khảo và phạm vi áp dụng

### 32.1. Android: tổ chức module, phụ thuộc và upgrade

- [Android Developers — Common modularization patterns](https://developer.android.com/topic/modularization/patterns): low coupling/high cohesion, abstraction/implementation modules và hướng dependency inversion; không có một cách modularization đúng cho mọi app.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): domain/data/UI layers, lifecycle, testability và state management.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): source of truth, local persistence, synchronization và conflict handling.
- [Android Developers — Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin): kiểm AGP/Gradle/JDK/SDK compatibility đúng bản đang dùng, không suy đoán từ plugin name.
- [Android Developers — About AGP](https://developer.android.com/build/releases/about-agp): quan hệ Android Studio/AGP compatibility theo từng thế hệ sản phẩm, yêu cầu cập nhật chính sách.
- [Android Developers — App compatibility](https://developer.android.com/guide/topics/manifest/uses-sdk-element): `minSdkVersion`/`targetSdkVersion` và khả năng tương thích theo OS.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background work, scheduling constraints, persistence và retry.
- [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview): runtime permission/permission changes và privacy principles.
- [Google Play — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): yêu cầu target API để phát hành theo thời điểm; phải kiểm khi lập release calendar.

### 32.2. Flutter, React Native và Kotlin Multiplatform

- [Flutter — Developing packages and plugins](https://docs.flutter.dev/packages-and-plugins/developing-packages): Dart packages, native Android/iOS plugin implementations, FFI và federated plugin structures.
- [Flutter — Using packages](https://docs.flutter.dev/packages-and-plugins/using-packages): version constraints, plugins, resolved dependencies và `pubspec.lock`.
- [Flutter — Package dependency management](https://docs.flutter.dev/packages-and-plugins/dependency-management): direct/transitive graph, `pub outdated/upgrade` và version conflicts; lockfiles cần phù hợp app package strategy.
- [Flutter — Breaking changes and migration guides](https://docs.flutter.dev/release/breaking-changes): breaking changes theo release; các workaround cũ có thể không còn đúng khi framework tiến lên.
- [Flutter — Platform-specific code](https://docs.flutter.dev/platform-integration/platform-channels): `MethodChannel`, Android Kotlin/Java và iOS Swift/Objective-C integration, serialization/error mapping.
- [React Native — The New Architecture](https://reactnative.dev/architecture/landing-page): tổng quan Fabric/TurboModules/Codegen, native integration và sự tiến hóa giữa các phiên bản.
- [React Native — Legacy Native Modules](https://reactnative.dev/docs/legacy/native-modules-intro): historical bridge implementation và lý do kiểm migration/compatibility với architecture mới.
- [Kotlin Multiplatform — Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html): `commonMain`, platform modules, `expect/actual` và dependency injection.
- [Kotlin Multiplatform — Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html): contract/compilation rules; interface + DI khi phù hợp thường giúp thay implementations/fakes.
- [Kotlin — Build libraries for multiplatform](https://kotlinlang.org/docs/api-guidelines-build-for-multiplatform.html): common behavior across platforms, source sets và compatibility constraints.

### 32.3. Apple, dependency packaging và platform behavior

- [Apple Developer — Adding package dependencies to your app](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app): Swift Package version requirements, `Package.resolved` và binary dependency tradeoffs.
- [Apple Developer — Swift Package Manager documentation](https://www.swift.org/package-manager/): package manifests, resolution và dependency lifecycle.
- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation): iOS authorization, location accuracy, delegate/lifecycle.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): OS-scheduled background work và expiration constraints.
- [Apple Developer — Xcode release notes](https://developer.apple.com/documentation/xcode-release-notes): Swift/Xcode changes, toolchain fixes và compatibility.
- [Apple Developer — Distributing your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): archive, TestFlight/App Store distribution và signing.
- [Apple Developer — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy_manifest_files): SDK privacy declaration requirements phụ thuộc việc sử dụng và chính sách hiện hành.

### 32.4. Supply-chain, license và quản trị rủi ro

- [GitHub Docs — Dependency review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review): thay đổi dependencies ở PR, vulnerability/license context và release dates, tùy quyền repo/plan.
- [OSV — Open Source Vulnerabilities](https://osv.dev/): thông tin advisories theo package/ecosystem để triage, không thay threat model.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): provenance, trusted build và artifact integrity.
- [OpenSSF Scorecard](https://scorecard.dev/): các tín hiệu bảo mật repository/open-source projects, không là chứng nhận plugin không có lỗi.
- [SPDX specification](https://spdx.dev/specifications/): định danh licenses và SBOM metadata cho inventory/compliance.
- [CycloneDX](https://cyclonedx.org/): SBOM chuẩn phục vụ dependency/license/supply-chain inventory.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile platform/privacy/network/storage security controls.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): phương pháp kiểm tra plugins, API/permissions, data storage và mobile security.

### 32.5. Giới hạn kỹ thuật và phép tính của bài

1. **Chỉ viết kiến thức STEP 4** vào Markdown. Mã Kotlin, Swift, Dart, TypeScript, Gradle/CI conceptual examples chưa được biên dịch, chạy unit/integration tests, thực hiện Android/iOS device profiling hay qua vòng Content QA STEP 6.
2. Tên `APP-101`, `GEO-BRIDGE`, `CAM-PLUGIN`, `DEBT-017`, `UPG-024`, `PATCH-01..03`, các usernames/test IDs là **fixture**, không mô tả một package/vendor cụ thể đã được khảo sát.
3. Các con số **600.000 VND/h, 36/240 giờ initial, 12/24 giờ mỗi quý, 8 triệu license/năm, 80h principal và 28/12h quarterly interest** chỉ để học phép tính. Không phải báo giá thị trường, chi phí thực tế, guarantee TCO hay dự đoán khi nào plugin phải rewrite.
4. TCO 3 năm không discount/thuế/inflation, không tính biến động tỷ giá, năng lực đội ngũ, chi phí hạ tầng/MAU/API usage hay risk probabilities nếu đề không cung cấp. **So cùng capability/quality**, không kết luận plugin tốt hơn native chỉ bởi chi phí thấp trong fixture.
5. Simple payback \(80/28\approx2{,}86\) quý **chỉ** đúng nếu interest giảm về 0; nếu vẫn 12h/quý thì payback là \(80/16=5\) quý. Không lấy score rủi ro như probability.
6. Version cụ thể của Flutter, React Native New Architecture, Kotlin Multiplatform, AGP/Gradle/JDK/Kotlin, Xcode/Swift, iOS/Android target SDK hoặc store deadlines **thay đổi theo thời gian**. Bài tránh khẳng định “latest”/“mandatory” với một số version chưa được Prime cho; khi áp dụng phải đọc docs/changelog tương ứng chính xác thời điểm và OS matrix.
7. Native/Flutter/RN/KMP adapter examples là **contracts/skeletons**, không tự bao quát OS permission revocation race, exact accuracy, background/locked-device behavior, hot restart, cancellations, battery or Swift concurrency compilation constraints.
8. `GeoPort` với Kotlin `data object`, Dart `sealed class` và Swift async protocols đòi hỏi ngôn ngữ/toolchain phù hợp; dự án phải đối chiếu actual compiler, dependency versions và native targets.
9. Plugin inventory/SBOM/lockfile scan có thể thiếu proprietary/native binaries, security advisories hoặc vendor data flows; cần kết hợp source review, dynamic tests và privacy assessment, không coi “scanner green” là chứng nhận bảo mật.
10. Release rollback không đảm bảo rollback DB migrations/outbox/server operations; thiết kế data compatibility/idempotency và real device/process-death tests trước release.
11. Phân tích license/terms chỉ là khung đánh giá; ứng dụng chịu ràng buộc GPL/LGPL/dual-license, privacy laws hay điều kiện SDK nên cần review pháp lý/chuyên gia nếu có ảnh hưởng material. Không áp quy tắc một dòng cho mọi package.
12. Những ca chưa kiểm được trên iOS device, Android OS/ABI, cloud SDK permission flow hoặc store integration phải ghi **NOT TESTED/INCONCLUSIVE**, không tự đánh PASS vì unit fake pass.

## 33. Tổng kết: kiểm soát nợ kỹ thuật là kiểm soát khả năng đổi hướng

### 33.1. Bảy nguyên tắc mang vào dự án

1. **Gọi đúng tên vấn đề:** defect, vulnerability, platform mandate, feature và debt có cơ chế ưu tiên khác nhau; nợ phải có owner/interest/trigger.
2. **Mã native không phải thất bại của đa nền tảng:** Android Kotlin/iOS Swift là lớp cần thiết khi OS APIs khác nhau; debt nằm ở coupling/testability/ownership chứ không chỉ số dòng.
3. **Che plugin sau port:** domain/UI nhận typed result, permission/freshness/cancellation contract, adapter giữ SDK-specific details; nhờ đó có đường thay plugin mà không rewrite toàn sản phẩm.
4. **Quản lý cả dependency tree:** plugin registry, lockfiles, versions, native binaries, license, privacy, maintainers, fork patches, support và exit path.
5. **TCO có thời hạn và kịch bản:** initial vs recurring vs license/incident/exit, cùng currency/quality; quyết định hôm nay dựa future cost/risk, không bám sunk cost.
6. **Nâng theo phép kiểm có thể khôi phục:** Android/iOS build/toolchain, permissions, DRAFT-101/OP-301, actual device/OS cohorts, staged rollout và data migration trước khi đóng debt.
7. **Đánh giá lại theo bằng chứng:** crash/ANR/support hours, upgrades thành công, security notices và roadmap OS thay đổi; một lựa chọn tốt ở MVP có thể cần thay vào giai đoạn phát triển tiếp theo.

### 33.2. Sơ đồ quyết định khi xuất hiện một plugin cần nâng cấp

~~~mermaid
flowchart TD
    CHANGE[Plugin or OS/SDK change] --> CLASS{Defect, security blocker, or debt?}
    CLASS -->|Critical risk| BLOCK[Immediate containment / patch / disable]
    CLASS -->|Maintenance or debt| INV[Update inventory, owner, evidence]
    INV --> OPTIONS[Keep, upgrade, fork, native replacement, remove feature]
    OPTIONS --> COST[Compare TCO, exit, confidence, capability and risks]
    COST --> PORT[Implement behind stable port and versioned contract]
    PORT --> TEST[Android/iOS tests, permission, offline migration, security]
    TEST --> GATE{Quality, cost and compliance gates pass?}
    GATE -->|No| REASSESS[Rollback or forward-fix plan, revisit decision]
    GATE -->|Yes| CANARY[Staged release and cohort monitoring]
    CANARY --> CLOSE[Update ADR/debt register and schedule review]
~~~

### 33.3. Bảng hỏi ngắn trước khi chọn plugin

~~~text
What functionality must be identical on Android and iOS?
Who owns the native adapter, plugin inventory and security advisories?
Can the UI/domain work if the plugin is replaced by a fake/native adapter?
Do permissions, lifecycle, background tasks and offline data stay correct?
What do package lockfiles, toolchain matrix and license terms actually show?
How much are initial, recurring, QA, incident, vendor and exit costs?
What happens if the maintainer disappears or Xcode/AGP changes?
Which tests and rollout thresholds prove the upgrade is safe?
What will trigger a review of this decision in six or twelve months?
~~~

**Kết luận:** quản lý nợ kỹ thuật, mã nền tảng riêng và chi phí plugin không phải cuộc thi giảm số lượng package hay loại bỏ mọi dòng Kotlin/Swift. Đó là cách bảo đảm đội phát triển **biết mình đang phụ thuộc vào ai, điều gì làm bản nâng cấp tiếp theo khó khăn, chi phí duy trì và chi phí thoát khỏi phụ thuộc là bao nhiêu, rủi ro nào không thể chấp nhận và bằng chứng nào đủ để phát hành Android/iOS an toàn**. Khi có danh mục plugin, port/adapter, debt register, mô hình TCO và regression tests cho quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và từng phiên bản OS, nhóm có thể chọn native hoặc đa nền tảng theo nhu cầu thực **mà không đánh đổi khả năng bảo trì, an toàn dữ liệu và quyền quyết định nâng cấp trong tương lai**.
