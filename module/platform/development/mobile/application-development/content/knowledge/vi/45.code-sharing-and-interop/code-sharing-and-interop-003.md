# Giao tiếp giữa lớp dùng chung với Kotlin, Swift hoặc mã nền tảng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định ranh giới giữa domain logic dùng chung, adapter nền tảng và UI Android/iOS trong một ứng dụng Kotlin Multiplatform (KMP).
2. Thiết kế API Kotlin có thể gọi ổn định từ Swift qua framework Objective-C interop, hiểu giới hạn kiểu dữ liệu và cách đặt tên ở ranh giới ngôn ngữ.
3. Chọn cách biểu diễn model, enum, sealed result, error, nullability, collection và binary data để Swift/Kotlin hiểu cùng một contract.
4. Chuyển `suspend` và `Flow` thành API phù hợp với async/await, `AsyncSequence`, callback hoặc wrapper Swift có quản lý cancellation.
5. Xử lý ownership, lifetime, callback, retain cycle, thread/actor và main-thread UI update an toàn.
6. Chọn giữa `expect/actual`, interface injection, adapter và dependency inversion cho API phụ thuộc Android/iOS.
7. Kết nối repository, database, network, Keychain/Keystore, file picker, camera, share sheet và notification với shared use cases.
8. Giữ business contract độc lập với framework, `Context`, `UIViewController`, `UIView`, `Activity`, `UIApplication` và `UIKit`.
9. Kiểm thử contract xuyên ngôn ngữ, native integration, concurrency, cancellation, ABI và binary compatibility.
10. Đóng gói Kotlin framework/XCFramework, tích hợp Xcode/Gradle và phát hành phiên bản tương thích.
11. Phát hiện các lỗi thường gặp như Swift gọi API quá rộng, exception xuyên boundary, Flow không cancel, callback giữ controller, object mutable chia sẻ thread hoặc `actual` chứa business logic.
12. Đánh giá release GO/NO GO bằng test evidence và dữ liệu giả lập, không nhầm ví dụ với kết quả build thực.

Bài thuộc chương **Chia sẻ mã và tích hợp** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, xử lý vòng đời, quyền, offline storage và background work. Trọng tâm là **hợp đồng giao tiếp giữa phần dùng chung và mã Kotlin/Swift/nền tảng**. Chia sẻ code không tự động tạo ra một API liên ngôn ngữ tốt; một use case có thể chạy chung nhưng vẫn cần facade, adapter và lifecycle đúng cho từng nền tảng.

> **Nguyên tắc:** Chia sẻ hành vi nghiệp vụ có ý nghĩa ổn định; để Android/iOS sở hữu tích hợp hệ thống và trải nghiệm native. Boundary phải nhỏ, typed, có quy tắc lỗi, luồng bất đồng bộ, cancellation, thread-safety và versioning rõ.

**Giả định:** ví dụ dùng Kotlin Multiplatform với Kotlin/JVM cho Android và Kotlin/Native cho iOS, Swift/SwiftUI ở lớp iOS, Android SDK/Jetpack ở lớp Android. Cú pháp export, Swift concurrency interop, framework packaging, Gradle plugin và availability phụ thuộc phiên bản Kotlin, Xcode, iOS deployment target và plugin bên thứ ba. Các mã dự án, API, dữ liệu, số liệu và kết quả trong bài là **fixture giả lập để học**, không chứng minh một dự án đã build, test trên thiết bị hay phát hành. `SPECIAL_NOTE` được cung cấp rỗng; bài không thêm ràng buộc riêng ngoài phạm vi module.

## 1. Tình huống xuyên suốt: BridgeBoard Mobile

### 1.1. Sản phẩm

**BridgeBoard Mobile** là ứng dụng quản lý công việc hiện trường. Nhân viên tạo checklist, chụp ảnh, ghi chú offline, đồng bộ với backend, nhận notification và mở bản đồ. Sản phẩm có:

- Android app viết Kotlin + Jetpack Compose.
- iOS app viết Swift + SwiftUI.
- Shared Kotlin module chứa domain model, validation, use cases, sync orchestration và một phần repository contract.
- Native adapters cho database, file system, camera, permissions, keychain/keystore, notifications và platform navigation.
- Backend HTTP API dùng JSON, typed IDs, revision và idempotency key.

Team muốn dùng chung logic xác nhận checklist và upload retry, nhưng giữ camera picker, permission prompts, UI navigation và notification scheduling theo platform. Nếu shared layer trả về `UIViewController`, `Activity` hoặc `UIImage`, module không còn độc lập với nền tảng.

### 1.2. Fixture dự án

| Thành phần | Giá trị giả lập | Mục đích |
| --- | --- | --- |
| Case ID | `bridgeboard-interop-2026r1` | Test plan |
| Android applicationId | `com.example.bridgeboard` | Minh họa |
| iOS Bundle ID | `com.example.bridgeboard` | Minh họa |
| Android candidate | `5.1.0 (510000)` | versionName/versionCode |
| iOS candidate | `5.1.0 (410)` | marketing/build number |
| Shared module | `shared` | Kotlin Multiplatform |
| Android source set | `androidMain` | Android implementation |
| iOS source set | `iosMain` | iOS implementation |
| Shared API revision | **3** | Contract version |
| Native API revision | **2** | Adapter protocol |
| Use cases | **12** | Checklist, media, sync, settings |
| Shared contract models | **18** | Typed values |
| Cross-language operations | **24** | Async/callback/stream |
| Critical operations | **8** | Save, upload, auth, delete |
| Contract test cases | **48** | API/interop |
| Device integration cases | **24** | Platform/lifecycle |
| Pending records | **21** | Offline queue |
| Original media files | **5** | Chờ server ACK |
| Record | `BB-071`, revision **4** | Synthetic checklist |
| Operation ID | `OP-BB-071-2` | Idempotent request |
| Owner | `TECH-E / TEAM-EAST` | Data scope |
| Other account | `TECH-W / TEAM-WEST` | Negative authorization |

### 1.3. Boundary cần giải quyết

Shared use case cần gọi một số khả năng mà platform sở hữu:

- Lấy secure credential.
- Đọc/ghi file đính kèm.
- Chụp ảnh hoặc chọn media.
- Lấy network reachability nếu sản phẩm thực sự cần.
- Hiển thị notification hoặc yêu cầu quyền.
- Lấy clock/locale/timezone theo policy.
- Lưu dữ liệu bằng database driver thích hợp.

Không phải tất cả API trên đều cần `expect/actual`. Có thể truyền interface implementation vào constructor; hoặc dùng `expect/actual` cho capability nhỏ, ổn định và có implementation tự nhiên theo target. Chọn theo ownership, khả năng test và coupling.

### 1.4. Các invariant nghiệp vụ

- Record `BB-071` giữ revision 4 đến khi server xác nhận revision mới.
- Operation `OP-BB-071-2` không đổi qua retry.
- Năm original media files không bị xóa trước canonical server ACK.
- UI Android/iOS nhận cùng trạng thái domain, dù presentation khác nhau.
- Shared layer không biết `Activity`, `UIViewController`, `UIImage` hoặc SwiftUI `View`.
- TECH-W không đọc record của TECH-E.
- Cancel UI task không đồng nghĩa tự ý rollback một upload đã được server chấp nhận.

### 1.5. Điều gì là shared và điều gì là native?

| Concern | Shared Kotlin | Android native | iOS native |
| --- | --- | --- | --- |
| Domain validation | Có | Adapter/use case call | Adapter/use case call |
| Checklist state machine | Có | Render/interaction | Render/interaction |
| HTTP contract/retry policy | Có thể | Engine/config adapter | Engine/config adapter |
| SQL schema/queries | Có thể qua SQLDelight/driver | Driver Android | Driver Native |
| Camera picker | Không nên | CameraX/Photo Picker | AVFoundation/PhotosUI |
| Permission prompt | Không | Runtime permissions | Privacy usage descriptions/system prompt |
| Secure storage | Interface/contract | Android Keystore-backed adapter | Keychain adapter |
| Navigation | Route/intent data nếu phù hợp | Navigation Compose | SwiftUI/UIKit navigation |
| UI | Không | Compose/Views | SwiftUI/UIKit |
| Background scheduling | Policy/worker input | WorkManager/AlarmManager | BackgroundTasks/UserNotifications |

## 2. Các kiểu giao tiếp ở boundary

### 2.1. Shared code không có nghĩa mọi code đều chạy chung

Trong KMP, `commonMain` chứa code không phụ thuộc target; `androidMain` chứa Android implementation; `iosMain` chứa code dùng chung cho iOS targets; `iosArm64Main`, `iosSimulatorArm64Main` hoặc source sets khác có thể tồn tại theo cấu hình. Source-set hierarchy phụ thuộc targets/plugin version. Swift app thường gọi Kotlin framework được build cho iOS; Kotlin không trực tiếp import mọi Swift type như import một Kotlin module.

### 2.2. Bốn hướng giao tiếp

1. **Kotlin Android → Android SDK:** Kotlin gọi API Android trực tiếp trong `androidMain` hoặc app layer.
2. **Swift → shared Kotlin:** Swift gọi symbols được export qua Kotlin/Native framework và Objective-C interop, hoặc một integration mechanism được cấu hình.
3. **Shared Kotlin → platform capability:** shared code gọi interface được inject hoặc declaration `expect` có `actual` implementation.
4. **Platform event → shared state:** native callback/notification được adapter chuyển thành typed event, state update hoặc use case call.

### 2.3. Chọn boundary theo ownership

Hãy hỏi:

- Ai sở hữu lifecycle của object?
- API nào phải chạy trên main thread/main actor?
- Ai tạo và hủy task?
- Ai xử lý permission/user cancellation?
- Error có cần được trình bày khác nhau trên Android/iOS?
- Type nào cần giữ binary compatibility?
- Có thể fake capability trong unit test không?
- Platform-specific policy có thể thay đổi mà không sửa domain không?

Nếu không trả lời được, boundary chưa đủ rõ.

### 2.4. Dependency direction

Domain/use case nên phụ thuộc abstraction. Platform adapter phụ thuộc Android/iOS SDK và implement abstraction đó. UI phụ thuộc use case facade và platform presentation. Không để domain import `android.*`, `UIKit`, `SwiftUI`, `CoreLocation` hoặc `AVFoundation`.

~~~mermaid
flowchart TD
    UIA["Android Compose"] --> AFacade["Android ViewModel / facade"]
    UIF["iOS SwiftUI"] --> SFacade["Swift facade / ObservableObject"]
    AFacade --> Shared["Shared Kotlin use cases"]
    SFacade --> Shared
    Shared --> Ports["Domain ports / repository interfaces"]
    Ports --> AAdapter["Android adapters"]
    Ports --> IAdapter["iOS adapters"]
    AAdapter --> AndroidSDK["Android SDK / storage / network"]
    IAdapter --> AppleSDK["Foundation / UIKit / Keychain / storage"]
~~~

Đây là sơ đồ dependency logic. Build graph/source sets thực tế có thể khác; chiều phụ thuộc phải giữ được nguyên tắc domain không phụ thuộc UI/platform framework.

## 3. Thiết kế API shared ổn định cho Kotlin và Swift

### 3.1. Thiết kế cho người gọi, không thiết kế theo tiện ích nội bộ

Một public Kotlin API có thể xuất sang Objective-C header/framework sẽ bị ràng buộc bởi khả năng biểu diễn của bridge. Trước khi public class/function, hãy xem Swift caller sẽ hiểu nó thế nào:

- Tên class/property/function có tự nhiên không?
- Nullability có rõ?
- Generic type có được export như mong đợi không?
- Enum/sealed class có API Swift dễ dùng không?
- Error có contract ổn định không?
- Async operation có cách cancel không?
- Model có mutable sau khi trả ra không?
- Swift có phải biết quá nhiều implementation detail không?

### 3.2. Dùng API facade hẹp

~~~kotlin
class ChecklistFacade(
    private val loadChecklist: LoadChecklist,
    private val saveChecklist: SaveChecklist
) {
    suspend fun load(recordId: String): ChecklistSnapshot? =
        loadChecklist(RecordId(recordId))

    suspend fun save(command: SaveChecklistCommand): SaveResult =
        saveChecklist(command)
}
~~~

Facade chỉ expose use cases cần cho client. Repository implementation, SQL transaction, retry internals và networking details vẫn là implementation. Không export toàn bộ package nội bộ hoặc singleton service locator.

### 3.3. Model nhỏ, immutable và typed

~~~kotlin
data class ChecklistSnapshot(
    val id: String,
    val revision: Long,
    val title: String,
    val isComplete: Boolean
)

data class SaveChecklistCommand(
    val id: String,
    val expectedRevision: Long,
    val title: String,
    val isComplete: Boolean
)
~~~

Snapshot immutable giúp Swift/UI render dễ hơn, tránh caller mutate object shared sau khi nhận. Nếu field có ý nghĩa riêng, cân nhắc value type wrapper (`RecordId`, `Revision`, `OperationId`) ở domain; tại ObjC boundary có thể cần facade primitive/string nếu wrapper/generic không export tốt. Validate ở constructor/use case, không tin caller đã validate.

### 3.4. Không expose entity/database model trực tiếp

Database entity thường có annotation, lazy relation, mutable field, primary key kỹ thuật hoặc serialization metadata. Expose entity khiến Swift phụ thuộc storage schema và migration. Tạo DTO/domain snapshot ổn định rồi map:

~~~kotlin
fun ChecklistEntity.toSnapshot() = ChecklistSnapshot(
    id = recordId,
    revision = revision,
    title = title,
    isComplete = completedAt != null
)
~~~

Mapping giữ schema database độc lập với contract native. Thay index, column hoặc ORM không bắt buộc sửa Swift.

### 3.5. Dùng String/primitive ở boundary khi có chủ đích

Kotlin `String`, `Boolean`, integer numeric types và một số Foundation-compatible types dễ bridge hơn các type phức tạp. Nhưng primitive string ID dễ bị truyền nhầm. Có thể giữ typed ID trong domain, rồi expose facade nhận/ trả string với validation:

~~~kotlin
@JvmInline
value class RecordId(val value: String)

fun parseRecordId(raw: String): RecordId {
    require(raw.isNotBlank())
    require(raw.length <= 80)
    return RecordId(raw)
}
~~~

`value class`/inline class có giới hạn export tùy Kotlin/Native/compiler version; không giả nó trở thành Swift struct tự nhiên. Nếu cần API tương thích ổn định, expose một wrapper reference type hoặc plain string facade và validate bên trong.

### 3.6. Version contract riêng với version app

Không nên để Swift phải biết internal shared class revision. Có thể công bố API revision/capability:

~~~kotlin
class SharedCapabilities {
    val contractRevision: Int = 3
    val supportsAttachmentRetry: Boolean = true
}
~~~

Khi native app và shared framework có version lệch, kiểm compatibility lúc integration/build hoặc runtime handshake nếu framework/backend update độc lập. Không dùng `versionName` làm substitute cho API contract.

### 3.7. Không expose implementation object có thể thay thế

Tránh trả trực tiếp `HttpClient`, SQL driver, database connection, coroutine scope hoặc platform singleton cho Swift. Expose use case operations và typed values. Điều này giới hạn API surface, giảm coupling và giúp test.

### 3.8. Public API là một cam kết

Mọi public symbol có thể được Swift gọi đều có chi phí compatibility. Trước khi thêm:

- Xác định consumer và owner.
- Chọn visibility tối thiểu.
- Ghi semantics/nullability/thread/cancellation.
- Đánh giá binary/source compatibility.
- Thêm contract tests.
- Chỉ remove/rename theo deprecation/migration policy.

Không public class chỉ vì tiện debug.

## 4. Kotlin/Native và Swift interop: cách framework được nhìn từ Swift

### 4.1. Mô hình bridge

Trong cách tích hợp KMP truyền thống, Kotlin/Native có thể tạo framework iOS. API Kotlin được export qua Objective-C compatibility layer; Swift nhìn thấy symbols tương ứng qua generated framework/module. Nó không có nghĩa mọi Kotlin construct được map 1:1 thành Swift construct.

### 4.2. Build framework trong Gradle

~~~kotlin
// build.gradle.kts — illustrative KMP target setup
kotlin {
    iosArm64()
    iosSimulatorArm64()

    targets.withType<org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget>()
        .configureEach {
            binaries.framework {
                baseName = "Shared"
                isStatic = true
            }
        }
}
~~~

Đoạn minh họa cần được điều chỉnh theo Kotlin Gradle Plugin version, target set, Xcode architecture và framework distribution strategy. Không copy nguyên vào dự án mà không kiểm plugin APIs. Có thể build static/dynamic framework hoặc XCFramework theo cấu hình.

### 4.3. Generated Objective-C header là hợp đồng kỹ thuật

Framework export thường tạo header/module map và binary. Swift import module đã build. Khi Kotlin đổi function signature, nullability, inheritance, generic, visibility hoặc exception annotation, generated header/API Swift có thể đổi. Vì vậy:

1. Build framework.
2. Inspect generated header/module interface.
3. Compile Swift caller.
4. Kiểm runtime semantics.
5. Kiểm API diff trước khi release.

Đừng chỉ nhìn Kotlin source và đoán Swift signature.

### 4.4. Tên Kotlin có thể được đổi khi export

Objective-C/Swift naming conventions khác Kotlin. Một property/function có thể được expose với prefix hoặc selector khác do compiler export rules và annotation. Dùng API naming rõ, kiểm actual generated interface; không đoán selector theo style Swift.

### 4.5. `@ObjCName` và naming controls

Kotlin/Native cung cấp annotations để điều chỉnh một số tên export trong các trường hợp hỗ trợ. Availability và constraints phụ thuộc compiler version. Chỉ dùng khi generated API thực sự khó dùng; giữ tên ổn định, tránh collision và kiểm header. Không dùng annotation như cách biến toàn bộ Kotlin API thành Swift-native API.

### 4.6. Swift export/direct integration có thể thay đổi theo toolchain

Kotlin có các hướng cải tiến interop và Swift export theo từng phiên bản/experimental status. Không đồng nhất thử nghiệm Swift export với framework Objective-C interop truyền thống. Ghi rõ:

- Kotlin compiler/KGP version.
- Export mechanism đang bật.
- Supported type surface.
- Async/Flow mapping.
- Xcode/Swift version.
- Known limitations và fallback.

Nếu chọn experimental feature, khóa version và có migration plan. Không tuyên bố tương thích Swift API chỉ từ một snippet trên tài liệu phiên bản khác.

### 4.7. Swift không nên phụ thuộc generated internals

Tạo một Swift adapter/facade nhỏ ở iOS app target. SwiftUI View gọi adapter, adapter gọi shared framework. Nhờ vậy nếu export name thay đổi hoặc cần chuyển framework distribution, phần UI không phải sửa khắp nơi.

~~~swift
protocol ChecklistServicing {
    func load(recordID: String) async throws -> ChecklistViewData?
    func save(_ command: SaveChecklistInput) async throws -> SaveOutcome
}
~~~

Đây là Swift-owned protocol. Adapter cụ thể implement bằng shared Kotlin facade; SwiftUI chỉ biết protocol.

## 5. Nullability, generics, collections và type mapping

### 5.1. Nullability là một phần contract

Kotlin nullable `T?` được export thành nullable reference theo bridge. Swift caller cần xử lý optional. Đừng dùng nullable như trạng thái tổng quát “không tìm thấy/lỗi/chưa tải”; dùng explicit result state. Tránh platform types không rõ nullability nếu API đi qua Java/Objective-C.

~~~kotlin
data class UserSummary(
    val displayName: String,
    val avatarURL: String?
)
~~~

Swift caller phải phân biệt `nil` có nghĩa avatar chưa tồn tại, user không cho phép, hay tải chưa xong? Contract nên ghi semantics. Nếu nhiều trạng thái, dùng enum/status model thay nullable field.

### 5.2. Không lạm dụng nested generics

Generic Kotlin types có thể bị giới hạn hoặc erase khi export Objective-C. Nested generic, type parameter bounds, variance, extension function receiver hoặc type alias không nhất thiết xuất ra như Swift generic API mong đợi. Giữ public boundary concrete và đơn giản:

~~~kotlin
data class PageResult(
    val items: List<ChecklistSnapshot>,
    val nextCursor: String?
)
~~~

Nếu cần `Result<T>`/`Either<E,T>` generic cho internal domain, map thành concrete public result type cho từng use case hoặc facade interface có thể export. Inspect generated header.

### 5.3. Collection phải có ownership/mutability rõ

Kotlin `List<T>` read-only interface không đảm bảo underlying object immutable nếu reference bị chia sẻ. Swift có thể nhận Foundation collection bridge. Tránh expose mutable list/map hoặc mutate sau khi trả. Tạo snapshot copy, immutable DTO và document ordering:

~~~kotlin
fun recentChecklists(): List<ChecklistSnapshot> =
    repository.loadRecent().map { it.toSnapshot() }.toList()
~~~

Ở boundary, `List` order nên ổn định theo contract; map iteration order không được coi là business ordering nếu chưa định nghĩa.

### 5.4. Dictionary key và value types

`Map<String, String>` có thể phù hợp metadata đơn giản, nhưng không nên nhét toàn bộ domain model vào `[String: Any]`. Kiểu `Any`, heterogeneous dictionary, enum associated values hoặc custom key type có thể khó bridge và mất compile-time safety. Dùng DTO cụ thể, field typed và versioned payload.

### 5.5. Numeric precision

Kotlin `Long` thường map sang 64-bit integer/NSNumber-compatible type; Swift `Int` cũng 64-bit trên Apple platforms hiện đại, nhưng API bridge/generated signature cần kiểm. Không convert ID/version/timestamp qua `Double` nếu cần integer exactness. Decimal tiền tệ dùng integer minor units hoặc decimal representation có quy tắc rounding, không dùng binary float làm nguồn canonical.

### 5.6. Unsigned types

Kotlin `UInt`/`ULong` không có mapping tự nhiên tương đương Objective-C/Swift trong mọi bridge path. Tránh public unsigned type nếu API cần tương thích rộng; dùng non-negative signed integer với validation hoặc string/typed wrapper theo contract. Kiểm max range.

### 5.7. Enum và sealed class

Kotlin enum có thể export khác Swift enum; sealed class/associated data có thể thành class hierarchy và không có switch pattern Swift đẹp. Để API dễ gọi, có thể dùng enum code ổn định hoặc result DTO:

~~~kotlin
enum class UploadStatusCode {
    QUEUED,
    UPLOADING,
    SUCCEEDED,
    FAILED,
    CANCELLED
}

data class UploadStatus(
    val code: UploadStatusCode,
    val completedBytes: Long,
    val totalBytes: Long
)
~~~

Swift adapter map code thành Swift enum nội bộ; có `unknown` fallback nếu contract cho phép server/framework thêm giá trị. Không giả mọi enum export được Swift `CaseIterable`/associated value tự động.

### 5.8. Date/time types cần semantics rõ

Không truyền `String` formatted theo locale giữa Kotlin/Swift. Với event đã xảy ra, truyền epoch/ISO instant typed; với due date cả ngày, truyền date-only representation; với appointment local, truyền local components + IANA zone ID + resolution policy. Kotlin `Instant`, `LocalDate`, `LocalDateTime` hoặc kotlinx-datetime types có export constraints riêng; facade có thể expose ISO canonical string/primitive fields nhưng phải validate, không dùng localized string.

### 5.9. UUID và identifiers

UUID có thể expose string canonical lowercase/uppercase theo contract. Không dựa Swift `UUID`/Kotlin UUID serialization default mà không kiểm format. Stable IDs, operation IDs và idempotency keys không được tái tạo mỗi lần retry.

### 5.10. Binary data và file URLs

Đừng chuyển ảnh/video lớn qua boundary dưới dạng `ByteArray`/`NSData` mỗi frame hoặc copy nhiều lần. Truyền file handle/reference có lifecycle rõ (sandbox URL/path token) và để platform adapter đọc stream; giới hạn quyền truy cập. Nếu API trả file URL, ghi rõ owner, expiry, cleanup và security scope. Không expose absolute path tùy tiện cho backend.

### 5.11. Value types và reference types

Kotlin `data class` export thành object/reference, không nhất thiết Swift struct value semantics. Nếu Swift caller mutate/copy, không giả bản sao độc lập. Có thể map sang Swift `struct` immutable ở adapter để UI state rõ ràng; shared domain vẫn dùng Kotlin model.

### 5.12. Type mapping table

| Kotlin concept | Boundary recommendation | Swift-side handling |
| --- | --- | --- |
| `String` | Stable text/ID with validation | `String` |
| `Boolean`, signed integer | Range/meaning documented | `Bool`, integer |
| `T?` | Nullable only for one clear absence state | Optional |
| `List<T>` | Immutable snapshot, stable order | Array/read-only view |
| `Map<K,V>` | Fixed homogeneous schema | Dictionary if supported |
| Nested generics | Concrete DTO/facade | Avoid exposing directly |
| `enum class` | Stable enum code, inspect export | Map to Swift enum |
| `sealed class` | Concrete result DTO or adapter mapping | Exhaustive Swift model |
| `data class` | Immutable snapshot DTO | Map to Swift struct if useful |
| `ByteArray` | Stream/file reference for large payload | URL/Data with ownership |
| `Instant`/`date` | Canonical typed representation | Foundation `Date` only for instant |
| `LocalDate` | Date-only contract | Swift date-only model |
| `Flow<T>` | Explicit stream bridge | AsyncSequence/callback adapter |
| `suspend` | Explicit async bridge | async/throws or callback adapter |

## 6. Bất đồng bộ: Kotlin suspend và Swift async/await

### 6.1. Một use case không nên block thread để chờ native caller

Network, database và file I/O cần asynchronous API. Trong shared Kotlin, `suspend` thể hiện hàm có thể suspend mà không block thread:

~~~kotlin
class LoadChecklist(
    private val repository: ChecklistRepository
) {
    suspend operator fun invoke(id: RecordId): ChecklistSnapshot? =
        repository.get(id)
}
~~~

Trong ví dụ này, `null` chỉ có một nghĩa: record không tồn tại; lỗi network/storage được biểu diễn riêng. Không gọi `runBlocking` để làm hàm suspend trông như synchronous cho Swift. `runBlocking` có thể block caller thread, gây UI freeze/deadlock và phá cancellation. Boundary phải giữ async semantics.

### 6.2. Suspend export qua Objective-C interop

Với framework Objective-C interop truyền thống, suspend function được biểu diễn qua completion-handler convention; Swift importer/compiler có thể cung cấp async form trong các cấu hình tương thích. Signature cụ thể phụ thuộc Kotlin compiler, annotations, Swift/Xcode và export mechanism. Hãy inspect generated header và compile Swift caller thay vì giả định tên/kiểu trả về.

### 6.3. Swift facade dùng async/throws

Swift app nên expose protocol tự nhiên cho UI:

~~~swift
protocol ChecklistServicing {
    func load(recordID: String) async throws -> ChecklistViewData?
    func save(_ input: SaveChecklistInput) async throws -> SaveOutcome
}
~~~

Adapter có thể gọi async-imported Kotlin API hoặc bọc completion handler:

~~~swift
func load(recordID: String) async throws -> ChecklistViewData? {
    let sharedSnapshot = try await sharedFacade.load(recordId: recordID)
    return sharedSnapshot.map { ChecklistViewData(snapshot: $0) }
}
~~~

Đây là pseudocode ở mức adapter; tên method/selector phải lấy từ generated framework interface. Nếu framework chỉ cung cấp callback signature, dùng checked continuation trong Swift wrapper, đảm bảo completion chỉ resume một lần và xử lý cancellation.

### 6.4. Không assume Swift Task cancellation tự động cancel Kotlin Job

Swift `Task.cancel()` chỉ đặt cancellation state cho Swift task. Kotlin coroutine được tạo bởi bridge có được cancel hay không tùy interop layer/plugin/wrapper. Nếu không nối cancellation, SwiftUI screen biến mất nhưng shared network/database work vẫn tiếp tục.

Contract nên quy định:

- Cancel có propagate sang Kotlin Job không?
- Cancel là best-effort hay operation abort guarantee?
- Request đã gửi tới server có thể tiếp tục không?
- Retry có giữ idempotency key không?
- Result đến sau cancel được bỏ qua, lưu cache hay vẫn cập nhật domain?

Không hứa cancellation rollback một mutation server đã commit.

### 6.5. Cancellation-aware bridge bằng token

Nếu async bridge không cung cấp cancellation propagation theo yêu cầu, expose một operation handle có lifecycle rõ:

~~~kotlin
class OperationHandle internal constructor(
    private val cancelAction: () -> Unit
) {
    fun cancel() = cancelAction()
}
~~~

Handle thật cần bảo vệ thread-safety, idempotent cancel, owner/lifetime và không expose lambda nếu không export được. Swift wrapper giữ handle trong task state và gọi cancel đúng một lần. Đừng tạo token rỗng chỉ để API có tên cancel.

### 6.6. Swift continuation wrapper

Khi chỉ có callback, pattern Swift có thể dùng:

~~~swift
func loadSnapshot(recordID: String) async throws -> ChecklistViewData {
    try await withCheckedThrowingContinuation { continuation in
        sharedFacade.load(recordId: recordID) { snapshot, error in
            if let error {
                continuation.resume(throwing: mapSharedError(error))
            } else if let snapshot {
                continuation.resume(returning: ChecklistViewData(snapshot: snapshot))
            } else {
                continuation.resume(throwing: BridgeError.invalidResponse)
            }
        }
    }
}
~~~

Pseudocode này cần đúng callback signature do generated header cung cấp; continuation phải resume chính xác một lần. Để hỗ trợ cancellation, dùng cancellation handler và operation handle; không bỏ qua callback đến muộn nếu nó có thể mutate state.

### 6.7. Structured concurrency và scope

Mỗi operation cần owner:

- View task: load data cho screen, thường cancel khi screen/task lifecycle kết thúc.
- App/domain scope: sync outbox cần tiếp tục qua screen recreation.
- Process/background scheduler: công việc bền theo OS scheduling policy.
- User-initiated upload: có thể cần persist job/operation state, không phụ thuộc ViewModel tồn tại.

Không gắn mọi coroutine vào scope của một View nếu công việc cần sống lâu hơn view. Ngược lại, không để task vô hạn sống trong global scope sau logout.

### 6.8. Timeout, retry và cancellation là ba policy khác nhau

Timeout giới hạn thời gian chờ; retry tạo lần thử mới; cancellation thể hiện owner không còn muốn tiếp tục. Không retry lỗi validation/permission denial vô hạn. Với upload idempotent, retry dùng cùng operation ID; cancellation UI không tự xóa pending record hoặc original media.

### 6.9. Kết quả đến sau khi Swift view đã biến mất

Swift adapter cần kiểm task/owner trước khi publish UI state. Nếu operation có side effect bền, shared layer có thể vẫn hoàn tất và ghi canonical result; UI không còn active thì không cập nhật controller cũ. Không dùng weak reference như cách bỏ qua consistency.

### 6.10. Không biến async API thành callback lồng nhau

Một facade callback cho mỗi bước network/database/file sẽ buộc caller lồng nhiều closure, tự nối cancellation và error. Nếu bridge hỗ trợ async/await ổn định, dùng wrapper một lần ở boundary. Nếu không, cung cấp operation API có typed completion và handle thống nhất, không leak callback internals.

## 7. Kotlin Flow và Swift stream

### 7.1. Flow là abstraction Kotlin

`Flow<T>` phù hợp stream trạng thái/progress trong shared layer:

~~~kotlin
interface UploadRepository {
    fun observeProgress(operationId: OperationId): Flow<UploadProgress>
}
~~~

Flow không mặc nhiên là Swift `AsyncSequence` trong mọi Kotlin/Native export path. Cần chọn bridge rõ: callback listener + subscription, wrapper Swift, hoặc library interop đã được kiểm phiên bản.

### 7.2. Khi nào dùng StateFlow?

`StateFlow<T>` lưu current state và phát giá trị mới cho collector. Nó hợp với UI state khi shared state thực sự cần có owner/lifecycle. Tuy nhiên:

- StateFlow là Kotlin type; không assume Swift import thành `@Published`.
- Cần mapping thành Swift ObservableObject/@Observable hoặc async sequence.
- Collector phải cancel khi owner kết thúc.
- Initial value và replay semantics phải được hiểu.
- Không dùng StateFlow để thay persistence bền.

### 7.3. Callback listener có subscription

Một boundary có thể expose protocol listener và cancellable subscription:

~~~kotlin
interface UploadProgressListener {
    fun onProgress(progress: UploadProgress)
    fun onCompleted()
    fun onFailed(error: SharedError)
}

class UploadSubscription internal constructor(
    private val cancelBlock: () -> Unit
) {
    fun cancel() = cancelBlock()
}
~~~

Swift implementation listener nhận event; shared wrapper collect Flow và gọi listener. Subscription cancel coroutine collector. Các function/lambda/interface types phải kiểm actual Objective-C export; có thể dùng class/facade cụ thể nếu compiler không export signature mong muốn.

### 7.4. Implement adapter ở shared boundary

~~~kotlin
class UploadObserver(
    private val scope: CoroutineScope,
    private val repository: UploadRepository
) {
    fun observe(
        operationId: String,
        listener: UploadProgressListener
    ): UploadSubscription {
        val job = scope.launch {
            repository.observeProgress(OperationId(operationId))
                .collect { listener.onProgress(it) }
            listener.onCompleted()
        }
        return UploadSubscription { job.cancel() }
    }
}
~~~

Đây là phác thảo; production cần map lỗi/cancellation, ensure completion không gọi sau cancel, chọn dispatcher phù hợp và xác định listener có callback trên main thread hay background. Nếu listener giữ ViewController, caller phải detach/cancel khi screen kết thúc.

### 7.5. Swift AsyncSequence adapter

Nếu project dùng interop library hỗ trợ Flow-to-AsyncSequence, xác minh version, cancellation và error mapping; API caller có thể gần dạng:

~~~swift
for try await progress in uploadProgressStream {
    await MainActor.run {
        viewModel.progress = progress.fraction
    }
}
~~~

Đây là shape minh họa, không là signature mặc định của mọi KMP framework. Nếu không dùng library, có thể wrap listener/subscription bằng AsyncStream; `onTermination` phải cancel Kotlin subscription.

### 7.6. AsyncStream wrapper và onTermination

~~~swift
func progressStream(for operationID: String) -> AsyncStream<UploadProgressViewData> {
    AsyncStream { continuation in
        let listener = SwiftUploadListener { event in
            continuation.yield(UploadProgressViewData(event))
        }
        let subscription = sharedObserver.observe(
            operationId: operationID,
            listener: listener
        )
        continuation.onTermination = { _ in
            subscription.cancel()
        }
    }
}
~~~

Tên `observe`/listener là minh họa; dùng đúng imported symbols. Lưu listener và subscription đủ lâu để callback còn hợp lệ; `onTermination` phải release references. Nếu producer có thể phát đồng thời, xác định buffering/backpressure/drop policy.

### 7.7. Backpressure và progress frequency

Progress có thể phát hàng trăm lần mỗi giây. UI không cần render mọi byte delta. Có thể throttle/coalesce ở adapter, nhưng không drop state transitions quan trọng như failed/completed/cancelled. Document:

- Buffer unbounded/bounded.
- Drop oldest/drop latest/suspend producer.
- Throttle interval.
- Terminal event priority.
- Sequence ordering.

Không để unbounded queue làm tăng memory trong upload dài.

### 7.8. Error và completion semantics

Phân biệt:

- Complete bình thường.
- Failed với typed domain/platform error.
- Cancelled do owner.
- Stream kết thúc vì logout/shutdown.

Không gọi `onCompleted` sau `onFailed` trừ khi contract quy định stream terminal event khác. Không biến cancellation thành failure hiển thị đỏ.

### 7.9. Thread delivery

Callback có thể được gọi từ coroutine dispatcher/background thread. SwiftUI state/ObservableObject mutation thường cần MainActor; UIKit view update cần main thread. Adapter nên chuyển đúng actor/dispatcher và document callback context. Không giả `Dispatchers.Main` luôn tồn tại/được khởi tạo giống nhau trong mọi KMP test/runtime.

### 7.10. Subscription ownership

Ai tạo subscription thì sở hữu cancel/dispose. Tránh singleton observer giữ listener mạnh mãi. Kiểm khi screen dismiss, app background, logout, operation complete và shared framework deinitialize. Subscription cancel cần idempotent và safe nếu callback đang chạy.

## 8. Error handling xuyên Kotlin/Swift/platform

### 8.1. Phân loại lỗi theo layer

| Layer | Ví dụ | Ai quyết định xử lý? |
| --- | --- | --- |
| Domain | Conflict revision, invalid state | Shared use case |
| Network | Offline, timeout, HTTP 5xx | Shared/network policy |
| Authentication | Expired session, unauthorized | Auth/session layer |
| Platform | Permission denied, file unavailable | Native adapter |
| Cancellation | User/task cancellation | Operation owner |
| Programmer defect | Illegal invariant, unexpected null | Diagnostics/fail fast |

Không gộp tất cả thành string message hoặc một boolean success.

### 8.2. Result type cho expected outcomes

~~~kotlin
enum class SaveFailureCode {
    CONFLICT,
    VALIDATION,
    NOT_FOUND,
    UNAUTHORIZED,
    OFFLINE
}

data class SaveResult(
    val saved: Boolean,
    val failureCode: SaveFailureCode?,
    val currentRevision: Long?
)
~~~

Đây là DTO đơn giản cho export. Một thiết kế tốt hơn có thể là sealed result nội bộ rồi map sang public DTO. Invariant: `saved=true` thì failureCode/currentRevision semantics phải được định nghĩa; không cho trạng thái mâu thuẫn.

### 8.3. Expected failure không phải exception

Conflict revision, validation, missing permission hoặc offline thường là expected outcomes; caller cần trình bày/retry theo policy. Dùng result/error code typed. Exception dành cho exceptional execution hoặc API boundary có contract rõ. Không ném `IllegalStateException` cho mỗi HTTP 409 rồi bắt Swift parse localized message.

### 8.4. @Throws và Objective-C exception boundary

Trong Kotlin/Native Objective-C export, exception propagation cần được khai báo/thiết kế có chủ đích. Annotation `@Throws` có thể chỉ định exception classes được expose qua NSError-style error convention. Exception không được khai báo mà vượt qua boundary có thể dẫn tới process termination/unhandled failure tùy runtime. Kiểm docs đúng Kotlin version; đừng dùng `@Throws(Exception::class)` bừa bãi cho mọi public API.

~~~kotlin
interface RecordValidator {
    @Throws(InvalidRecordException::class)
    fun validateRecord(recordId: String): ChecklistSnapshot
}
~~~

Đây là interface signature minh họa. Với expected business failures, result DTO thường rõ hơn. Nếu dùng `@Throws`, giữ exception hierarchy nhỏ, documented và ổn định.

### 8.5. Không để NSError message là business contract

Localized `NSError.localizedDescription` có thể thay theo locale/OS. Không parse string để quyết định retry, authorization hay UI state. Map domain error code và associated fields; native app tự localize presentation. Diagnostic message có thể thay đổi, machine-readable code phải ổn định.

### 8.6. Error DTO

~~~kotlin
data class SharedError(
    val code: String,
    val retryable: Boolean,
    val correlationId: String?,
    val safeMessageKey: String?
)
~~~

Không gửi raw server body, token, file path, PII hoặc stack trace cho UI. `safeMessageKey` chỉ là localization key đã duyệt; nếu key thiếu, dùng fallback. `correlationId` không phải credential.

### 8.7. Mapping sang Swift Error

~~~swift
enum BridgeError: Error {
    case conflict(currentRevision: Int64?)
    case validation(messageKey: String?)
    case unauthorized
    case offline
    case cancelled
    case unexpected(correlationID: String?)
}
~~~

Swift adapter map stable shared error codes thành Swift enum; SwiftUI chọn text/CTA phù hợp. Có unknown fallback cho code mới. Không để mỗi view tự switch trên raw strings.

### 8.8. Mapping sang Kotlin Android UI

Android ViewModel map shared error code thành UI state/resource. Domain layer không trả `Context.getString()` hoặc Android `StringRes` IDs. Compose render message, retry action và accessibility semantics. Cùng một code có thể có presentation khác giữa Android và iOS.

### 8.9. Retryability không phải HTTP status đơn lẻ

HTTP 401 có thể cần refresh credential; 403 không retry; 409 có thể yêu cầu reload/reconcile; 429 cần honor retry-after; 5xx có thể retry có giới hạn; network offline có thể queue. Shared layer cần phân loại theo API contract và idempotency, không retry mọi exception.

### 8.10. Error sau logout/account switch

Async error từ account A không được publish vào screen/account B. Gắn operation với session generation/account scope; khi logout, cancel/close subscriptions và xóa secure session state theo policy. Không log secrets.

### 8.11. Stack traces và diagnostics

Log technical exception trong diagnostics channel có redaction; UI chỉ nhận safe code. Không cross boundary bằng raw Throwable/NSException. Giữ cause chain ở layer phù hợp, correlation ID xuyên client/backend và tránh log token/file contents.

## 9. expect/actual, interface injection và platform adapters

### 9.1. Hai cách tiếp cận chính

KMP thường có hai lựa chọn để shared code dùng capability platform:

- **Interface injection:** domain định nghĩa interface/port; target composition root cung cấp implementation.
- **expect/actual:** common source set khai báo API expected; target source set cung cấp implementation tương ứng.

Không có lựa chọn nào tốt cho mọi trường hợp. Interface injection phù hợp khi cần fake/mock, nhiều implementation, runtime configuration hoặc domain ownership rõ. expect/actual phù hợp cho platform primitive nhỏ, ổn định và cần một implementation theo target.

### 9.2. Interface injection cho secure storage

~~~kotlin
interface CredentialStore {
    suspend fun readAccessToken(): String?
    suspend fun writeAccessToken(token: String)
    suspend fun clear()
}

class RefreshSession(
    private val credentials: CredentialStore,
    private val api: AuthApi
) {
    suspend operator fun invoke(): SessionResult {
        val token = credentials.readAccessToken()
            ?: return SessionResult.SignedOut
        return api.refresh(token)
    }
}
~~~

Domain phụ thuộc contract. Android adapter có thể dùng Android Keystore-backed storage; iOS adapter dùng Keychain. Test fake in-memory store. Không để shared use case gọi `KeyStore.getInstance`, `SecItemCopyMatching` hoặc đọc raw preference trực tiếp.

### 9.3. Android implementation

~~~kotlin
class AndroidCredentialStore(
    private val encryptedStore: EncryptedTokenDataSource
) : CredentialStore {
    override suspend fun readAccessToken(): String? =
        encryptedStore.read("access_token")

    override suspend fun writeAccessToken(token: String) {
        encryptedStore.write("access_token", token)
    }

    override suspend fun clear() {
        encryptedStore.clear()
    }
}
~~~

`EncryptedTokenDataSource` là adapter minh họa. Cần chọn Android Keystore/EncryptedSharedPreferences hoặc giải pháp được duy trì phù hợp API/target; kiểm backup, key invalidation, biometric policy và device security. Không lưu token trong plain preferences hoặc log.

### 9.4. iOS implementation

~~~kotlin
class IosCredentialStore(
    private val keychain: KeychainDataSource
) : CredentialStore {
    override suspend fun readAccessToken(): String? =
        keychain.read("access_token")

    override suspend fun writeAccessToken(token: String) {
        keychain.write("access_token", token)
    }

    override suspend fun clear() {
        keychain.delete("access_token")
    }
}
~~~

`KeychainDataSource` là abstraction nội bộ. Implementation có thể dùng Kotlin/Native Apple Security interop hoặc một native adapter khác. Xác định Keychain accessibility class, access group, device-only vs migratable, error mapping và behavior khi keychain item bị invalidated.

### 9.5. Composition root theo target

~~~kotlin
class SharedGraph(
    credentialStore: CredentialStore,
    checklistRepository: ChecklistRepository,
    authApi: AuthApi
) {
    val refreshSession = RefreshSession(credentialStore, authApi)
    val loadChecklist = LoadChecklist(checklistRepository)
}

// Each platform composition root supplies its own adapters.
~~~

Đoạn minh họa cho thấy wiring được thực hiện tại target. Composition root có thể dùng DI framework hoặc constructor injection thủ công. Không khởi tạo Android Context/Keychain singleton trong commonMain.

### 9.6. expect/actual cho platform primitive

~~~kotlin
// commonMain/PlatformClock.kt
expect class PlatformClock() {
    fun epochMillis(): Long
}
~~~

~~~kotlin
// androidMain/PlatformClock.kt
actual class PlatformClock actual constructor() {
    actual fun epochMillis(): Long = System.currentTimeMillis()
}
~~~

~~~kotlin
// iosMain/PlatformClock.kt
import platform.Foundation.NSDate

actual class PlatformClock actual constructor() {
    actual fun epochMillis(): Long =
        (NSDate().timeIntervalSince1970 * 1000.0).toLong()
}
~~~

Đây là ví dụ rút gọn. Kotlin/Native cần import Foundation và cú pháp interop tương ứng; actual declarations phải khớp expect API. Nếu muốn deterministic test, interface Clock injection thường linh hoạt hơn. Đừng dùng epoch millis thay Instant semantics trong mọi domain field.

### 9.7. Khi nào không nên dùng expect/actual?

Không dùng expect/actual chỉ để giấu toàn bộ platform SDK. Các API như camera UI, photo picker, permission prompt, navigation controller và notification authorization có lifecycle/user interaction phức tạp; thường nên do native UI/adapter điều khiển. Shared layer nhận typed result sau khi native flow hoàn tất.

### 9.8. expect/actual không phải nơi đặt business policy

Nếu `actual` Android cho retry 5 lần còn iOS retry 2 lần vì một người viết khác nhau, shared behavior không còn nhất quán. Business retry/backoff nên ở commonMain; actual chỉ cung cấp platform capability/constraint (clock, storage driver, connectivity source) nếu cần. Platform-specific behavior có thể khác, nhưng phải được biểu diễn trong contract.

### 9.9. Swift implement Kotlin interface: dùng có chọn lọc

Kotlin interfaces export thành Objective-C-compatible protocols trong nhiều framework interop path; Swift có thể conform trong những trường hợp signature tương thích. Nhưng generics, suspend, function types, nullability và lifecycle có thể làm protocol khó implement. Trước khi chọn, inspect generated header và build một proof nhỏ. Nếu Swift-owned service phức tạp, đôi khi dễ hơn để Swift gọi use case sau khi có result, hoặc dùng adapter API rõ thay vì bắt common Kotlin gọi trực tiếp vào Swift.

### 9.10. Native UI trả kết quả cho shared use case

Ví dụ user chọn ảnh:

1. SwiftUI/PhotosPicker hoặc Android Photo Picker mở native UI.
2. Native adapter nhận file/URI/permission result.
3. Adapter tạo sandbox-scoped file reference hoặc stream.
4. Shared use case nhận metadata/handle theo contract.
5. Shared layer tạo attachment record và upload operation.
6. Native adapter quản lý quyền đọc file và cleanup sau canonical ACK.

Shared layer không cần sở hữu `PHPickerViewController`, `PhotosPickerItem`, Android `Intent` hay `ActivityResultLauncher`.

### 9.11. Adapter cần normalize semantics

Hai platform có thể trả ảnh ở format, orientation, metadata, permission lifetime và file URL khác nhau. Adapter chuyển thành shared input đã định nghĩa:

~~~kotlin
data class SelectedMedia(
    val localReference: String,
    val mediaType: String,
    val byteCount: Long,
    val createdAtEpochMillis: Long?
)
~~~

Đây là ví dụ contract đơn giản; `localReference` cần token opaque có quyền/lifetime, không phải absolute path tùy ý. Nếu shared layer đọc file trực tiếp, phải có abstraction stream/reader và bảo đảm quyền tồn tại đủ lâu.

### 9.12. Chọn strategy theo capability

| Capability | Khuyến nghị | Lý do |
| --- | --- | --- |
| Clock/time source | Interface hoặc expect/actual | Nhỏ, dễ fake |
| Secure storage | Interface injection | Security policy/implementation khác |
| SQL driver | Interface/DI hoặc library driver | Shared query, native driver |
| Camera/photo picker UI | Native UI + shared result | User interaction/lifecycle |
| Permission prompt | Native adapter | OS-owned |
| HTTP business retry | Shared policy | Hành vi thống nhất |
| Background scheduling | Native scheduler + shared job input | OS constraints khác |
| Navigation | Native | Navigation stack/UI ownership |
| Locale/date formatting | Platform formatter hoặc shared policy + native renderer | OS conventions/availability |

## 10. Ownership, lifecycle, ARC và Kotlin/Native memory

### 10.1. Xác định owner cho mọi object boundary

Với mỗi facade, listener, subscription, file reference và operation handle, ghi:

- Ai tạo object?
- Ai giữ strong reference?
- Khi nào object hết hiệu lực?
- Ai gọi close/cancel/dispose?
- Có callback đến muộn không?
- Object có thể sống qua screen/account switch không?

Nếu không có owner rõ, memory leak hoặc use-after-lifecycle bug rất dễ xuất hiện.

### 10.2. Kotlin/Native và ARC có mô hình quản lý bộ nhớ khác nhau

Kotlin/Native có garbage collector; Swift/Objective-C dùng ARC cho object tương ứng. Interop có bridge object và reference giữ lẫn nhau. Không giả Kotlin object được giải phóng ngay khi Swift biến local reference mất scope; không giả ARC tự phá mọi retain cycle xuyên bridge. Thiết kế lifecycle rõ, tránh object graph giữ qua lại.

### 10.3. Tránh retain cycle qua callback

Một Swift controller giữ shared subscription; shared listener giữ closure; closure capture controller mạnh. Chuỗi đó có thể giữ controller sau dismiss. Dùng owner model, weak capture ở nơi phù hợp và cancel/detach rõ:

~~~swift
subscription = service.observe(recordID: id) { [weak self] event in
    guard let self else { return }
    self.render(event)
}

func closeScreen() {
    subscription?.cancel()
    subscription = nil
}
~~~

Pseudocode; actual subscription type tùy bridge. Weak capture không thay thế cancellation nếu producer vẫn chạy hoặc giữ tài nguyên.

### 10.4. Kotlin callback không nên giữ Activity/UIViewController

Shared module nên nhận listener/port không chứa view controller. Android ViewModel hoặc iOS adapter sở hữu callback; khi lifecycle kết thúc thì detach. Không cất Activity, Fragment, UIViewController hoặc SwiftUI View trong singleton shared graph.

### 10.5. File reference có lifetime riêng

Photo picker/security-scoped URL có thể chỉ đọc được trong thời hạn hoặc khi giữ security scope. Adapter cần:

- Bắt đầu access theo platform rule.
- Copy vào app-controlled storage nếu cần giữ lâu.
- Kiểm dung lượng/type/permission.
- Ghi metadata/operation ID.
- Chỉ cleanup original sau canonical server ACK và policy.
- Release scope/handle đúng lúc.

Không lưu URL tạm của picker rồi kỳ vọng background upload nhiều giờ sau vẫn đọc được.

### 10.6. Logout và account switch

Khi logout:

1. Ngăn operation mới dùng credential cũ.
2. Cancel subscriptions/task thuộc session.
3. Xử lý upload pending theo product policy.
4. Xóa/rotate secure credentials.
5. Xóa account-scoped caches theo policy, không xóa dữ liệu pending chưa đồng bộ nếu có thể mất data.
6. Tạo session generation mới.
7. Bỏ qua callback/error thuộc generation cũ.

Không để listener từ TECH-E cập nhật UI của TECH-W.

### 10.7. Kotlin/Native concurrency và object sharing

Kotlin/Native memory manager hiện đại hỗ trợ object sharing giữa threads tốt hơn mô hình freezing cũ; không nên sao chép hướng dẫn cũ bắt buộc freeze mọi object. Tuy vậy, thread-safe không có nghĩa mutable object an toàn khi nhiều thread mutate đồng thời. Dùng immutable snapshots, synchronization/atomic primitive và confined mutable state. Kiểm compiler/runtime version.

### 10.8. Swift actor isolation

SwiftUI state và UIKit view thường thuộc MainActor/main thread. Shared callback không tự động là MainActor-isolated. Swift adapter chuyển sang actor đúng:

~~~swift
await MainActor.run {
    viewModel.state = mappedState
}
~~~

Nếu dùng `@MainActor` protocol/class, bảo đảm generated callback boundary và concurrency annotations tương thích. Đừng đánh dấu tất cả API MainActor nếu network/database không cần main thread.

### 10.9. Dispatcher và main dispatcher trên iOS

Shared coroutine cần dispatcher được cấu hình đúng cho K/N runtime. Không hardcode `Dispatchers.Main` nếu target/runtime test không có Main dispatcher dependency được cấu hình. Business work có thể chạy Default/IO theo library/runtime phù hợp; UI callback được marshal sang main ở adapter. Kiểm actual threading trong simulator/device.

### 10.10. Data race và duplicate delivery

Test hai callbacks cùng cập nhật progress, cancellation xảy ra khi completion chạy, logout xảy ra khi request trả về. Dùng atomic state machine/serialized reducer để bảo đảm terminal state chỉ một lần. UI không nên tự giả thứ tự callback nếu bridge không cam kết ordering.

### 10.11. Không dùng freeze API cũ như thuốc chữa mọi race

Tài liệu cũ có thể đề cập `freeze`, `ensureNeverFrozen` hoặc legacy memory model. Với memory manager hiện đại, không áp dụng máy móc. Hãy đọc docs theo Kotlin version, tìm data race thật và thiết kế ownership/synchronization. Frozen object không thay thế contract thread-safe.

### 10.12. Main-thread assertions

Trong debug, assert nơi cập nhật UIKit/SwiftUI/Compose state và callback thread. Ghi callback thread semantics trong facade docs. Không để Kotlin callback trực tiếp thay đổi `UILabel` hoặc SwiftUI ObservableObject từ arbitrary background dispatcher.

## 11. UI state và presentation ở mỗi nền tảng

### 11.1. Shared domain state khác native UI state

Shared state có thể biểu diễn:

- Checklist snapshot.
- Sync status.
- Domain validation.
- Upload progress.
- User action result.

Native UI state còn có:

- Focus, keyboard, sheet/presentation.
- Navigation stack.
- Permission rationale/dialog.
- Scroll position, animation.
- UIKit/SwiftUI/Compose lifecycle.

Không đưa toàn bộ native view state vào shared module chỉ để “share more code”.

### 11.2. SwiftUI adapter

SwiftUI có thể dùng ObservableObject/@Observable làm façade state:

~~~swift
@MainActor
final class ChecklistViewModel: ObservableObject {
    @Published private(set) var state: ChecklistScreenState = .loading
    private let service: ChecklistServicing

    init(service: ChecklistServicing) {
        self.service = service
    }

    func load(id: String) async {
        state = .loading
        do {
            if let snapshot = try await service.load(recordID: id) {
                state = .loaded(snapshot)
            } else {
                state = .notFound
            }
        } catch let cancellation as CancellationError {
            throw cancellation
        } catch {
            state = .failed(mapError(error))
        }
    }
}
~~~

Đây là Swift-owned presentation state. Shared model được map sang `ChecklistViewData`; không bind generated Kotlin object trực tiếp vào mọi view nếu cần kiểm soát mutation/observation.

### 11.3. Android ViewModel/Compose adapter

~~~kotlin
class ChecklistViewModel(
    private val loadChecklist: LoadChecklist
) : ViewModel() {
    private val _state = MutableStateFlow<ChecklistUiState>(
        ChecklistUiState.Loading
    )
    val state: StateFlow<ChecklistUiState> = _state

    fun load(id: String) {
        viewModelScope.launch {
            _state.value = ChecklistUiState.Loading
            try {
                val snapshot = loadChecklist(RecordId(id))
                _state.value = snapshot?.let {
                    ChecklistUiState.Loaded(it)
                } ?: ChecklistUiState.NotFound
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                _state.value = mapFailure(failure)
            }
        }
    }
}
~~~

Ví dụ dùng ViewModel lifecycle trên Android; mapping errors cần phân biệt cancellation và expected domain result. Không catch mọi Throwable để chuyển thành màn lỗi bình thường; fatal/programmer errors cần diagnostics.

### 11.4. Map shared model sang native view data

Shared DTO nên phản ánh domain; view data phản ánh presentation. Ví dụ:

- Shared `UploadStatusCode.UPLOADING`, bytes sent/total.
- Swift view model tạo localized percent label/progress style.
- Android UI tạo semantics/content description và animation.

Không đặt localized text hoặc `Color`/`UIColor` trong shared domain model.

### 11.5. UI event và one-shot effect

Navigation, open camera, show permission rationale và share sheet là native effects. Shared use case có thể trả typed outcome (`NeedsAttachment`, `Saved`, `RequiresReauthentication`); native ViewModel quyết định điều hướng/prompt. Không phát event một lần qua StateFlow mà không định nghĩa replay/consumption, gây mở sheet lặp sau rotation/re-render.

### 11.6. Back navigation và cancellation

Khi user back:

- Cancel load dành riêng screen.
- Giữ sync/upload durable nếu policy yêu cầu.
- Dismiss native picker và release file access.
- Detach listener.
- Không rollback server commit.

UI navigation lifecycle thuộc platform; shared operation lifecycle thuộc domain policy.

### 11.7. Compose Multiplatform không xóa mọi native boundary

Ngay cả khi UI dùng Compose Multiplatform, permission, camera, Keychain, background scheduling, push, platform navigation và app lifecycle vẫn có platform-specific behavior. Chọn shared UI không có nghĩa domain phải biết Android/iOS view classes.

## 12. API contract, serialization và version compatibility

### 12.1. Ba hợp đồng khác nhau

Phân biệt:

1. **Domain contract:** semantics của checklist, revision, validation và operation.
2. **Kotlin/Swift interop contract:** public symbols, types, nullability, async/error mapping.
3. **Backend wire contract:** JSON schema, enum strings, dates, versioning, idempotency.

Thay đổi một contract có thể tác động các lớp khác, nhưng không nên gộp versioning của chúng thành một con số.

### 12.2. Versioned request/response

~~~json
{
  "schema_version": 2,
  "record_id": "BB-071",
  "expected_revision": 4,
  "operation_id": "OP-BB-071-2",
  "title": "Kiểm tra cửa thoát hiểm",
  "is_complete": true
}
~~~

Đây là JSON synthetic. Backend cần quy định unknown fields, missing fields, enum extension, timestamp/date semantics và conflict response. Shared DTO map từ wire model; không deserialize JSON thẳng vào UI state.

### 12.3. Unknown enum values

Backend có thể thêm status mới trong khi app cũ chưa biết. Parser phải có policy:

- Unknown noncritical state → map `.unknown(rawCode)` hoặc fallback an toàn.
- Unknown destructive/security state → fail closed hoặc require update.
- Không map unknown thành success.
- Giữ raw code để diagnostics có redaction.

Swift enum switch cần `default`/unknown strategy; Kotlin parser không dùng `valueOf` rồi crash nếu API mở rộng enum.

### 12.4. Missing vs null vs default

JSON field bị thiếu có thể nghĩa server cũ, null có thể nghĩa clear value, default có thể nghĩa client default. Serializer phải phân biệt nếu API cần. Không để Kotlin default constructor value vô tình ghi đè server value khi deserialize old payload.

### 12.5. Date/time serialization

- Instant: ISO-8601 UTC/offset theo contract.
- Date-only: canonical date-only string, không thêm `Z`.
- Local time + zone: local components + IANA zone ID + gap/fold policy.
- Duration: integer unit rõ (milliseconds/seconds) và range.

Không serialize `Date.toString()` hoặc localized display label.

### 12.6. Decimal, currency và numeric precision

Tiền nên dùng integer minor units hoặc decimal wire format theo backend contract. Không truyền Float/Double rồi kỳ vọng Kotlin/Swift/JSON giữ decimal exact. Define currency code, scale, rounding mode và range. UI localize format riêng.

### 12.7. Idempotency và retry

Mỗi logical mutation có operation ID bền; retry gửi lại cùng ID và cùng semantic payload. Nếu user chỉnh command, tạo revision/operation mới theo contract. Không tạo UUID mới mỗi lần Swift Task retry hoặc Android worker restart. Server cần lưu idempotency result và authorize record owner.

### 12.8. Schema evolution

Add optional field thường dễ tương thích hơn rename/remove required field, nhưng vẫn phải xem parser defaults và behavior. Đối với shared framework, binary API compatibility khác wire compatibility. Có thể backend backward-compatible nhưng Swift app compile fail vì generated framework signature đổi.

### 12.9. API revision handshake

Nếu app và shared framework được đóng gói cùng binary, build-time dependency thường bảo đảm version match. Nếu framework/plugin được phân phối độc lập, expose capabilities/revision và fail rõ nếu không tương thích. Không dựa `isSupported` flag nếu implementation không thực sự đáp ứng contract.

### 12.10. Migration policy

Khi đổi model:

1. Add new type/field trước.
2. Map old representation vào new domain.
3. Hỗ trợ old persisted records.
4. Test downgrade/upgrade nếu product cho phép.
5. Deprecate old API.
6. Remove khi consumers đã migrate và release policy cho phép.

Không xóa field/file/outbox khi nâng framework chỉ vì Swift model mới không đọc nó.

## 13. Kiểm thử contract xuyên Kotlin và Swift

### 13.1. Kiểm thử shared domain trước

Shared Kotlin unit tests xác minh business rules không cần Android/iOS:

- Validation checklist.
- Revision conflict.
- Retry/idempotency.
- Permission result mapping.
- State transition.
- Date/time contract.
- Error classification.
- Cancellation semantics.

Không cần build UI native để test mỗi domain invariant. Dùng fake repository/clock/file port và deterministic dispatcher.

### 13.2. Fake platform ports

~~~kotlin
class FakeCredentialStore(
    var token: String? = null
) : CredentialStore {
    override suspend fun readAccessToken(): String? = token
    override suspend fun writeAccessToken(token: String) {
        this.token = token
    }
    override suspend fun clear() {
        token = null
    }
}
~~~

Fake nên mô phỏng semantics thật: null token, write failure, cancellation, latency và concurrent calls. Một fake luôn trả success sẽ không kiểm error path.

### 13.3. Contract tests cho interface

Một contract suite có thể chạy trên Android/iOS adapters:

- Write rồi read giữ đúng value.
- Clear xóa credential theo policy.
- Permission denied trả platform error code ổn định.
- File reference tồn tại trong lifetime đã cam kết.
- Stream cancel ngừng callback.
- Callback thread tuân contract.
- Database transaction rollback khi failure.

Test dùng cùng fixture/input/expected, nhưng adapter setup và evidence riêng theo platform.

### 13.4. Swift compile tests

Một test quan trọng là **Swift compiler có thể gọi đúng API đã export**. Tạo test target/sample consumer import framework, khởi tạo facade, gọi model properties, async methods và error mapping. Nếu Kotlin source compile nhưng generated framework API không compile từ Swift, release vẫn fail.

### 13.5. Generated header/API snapshot

Có thể lưu public API dump/generated header snapshot làm review artifact. Khi diff:

- Symbol mới có chủ đích không?
- Selector/property name có đổi không?
- Nullability thay không?
- Method async/callback signature thay không?
- Generic/class inheritance export có đổi không?
- Deprecated symbol có bị xóa sớm không?

Snapshot là tín hiệu review, không thay compile/runtime tests. Không hardcode generated private implementation details làm API contract.

### 13.6. Shared tests vs platform tests

| Test type | Chạy ở đâu | Kiểm điều gì |
| --- | --- | --- |
| commonTest | Shared test source set | Domain contract |
| androidUnitTest | JVM | Android mapping logic/fakes |
| androidInstrumentedTest | Emulator/device | Android SDK/Room/permissions/lifecycle |
| iosTest | Kotlin/Native target | Native runtime/interoperability |
| XCTest | Xcode target | Swift facade, generated framework, actor |
| UI tests | Android/iOS device/simulator | Native lifecycle/picker/navigation |
| End-to-end | Backend + device | Auth, offline sync, ACK/idempotency |

Source set/test task names phụ thuộc KMP plugin và project setup. Xác minh task thật bằng Gradle configuration, không copy task name từ project khác.

### 13.7. Test nullability và collection edge cases

Bao gồm:

- Nullable field null/empty/missing.
- Empty list vs null list.
- List order.
- Unicode text/emoji/RTL.
- Numeric min/max/overflow.
- Unknown enum code.
- Long string/invalid identifier.
- Byte count lớn và file không còn quyền.

Kiểm giá trị từ Swift và Kotlin theo roundtrip; không chỉ assert object được tạo.

### 13.8. Test exception boundary

Với mỗi public throwing method:

1. Expected success.
2. Declared exception.
3. Unexpected exception/programmer defect.
4. Cancellation.
5. Nullability/bridge failure.
6. Swift error mapping.
7. App process behavior khi error không được khai báo.

Không intentionally crash production process để test mọi case; dùng isolated test app/process nếu cần xác minh unhandled exception policy.

### 13.9. Test async cancellation và late completion

Tạo deterministic fake operation:

- Start load, cancel trước response.
- Cancel khi response đang dispatch.
- Screen dismiss, rồi callback đến.
- Logout, rồi request cũ hoàn tất.
- Cancel hai lần.
- Completion hai lần do faulty adapter.
- Network request đã commit rồi UI task cancel.

Assert state machine không publish stale data, không double resume continuation và không xóa durable operation sai.

### 13.10. Test Flow subscription

Kiểm:

- Subscription nhận initial/current state đúng.
- Event order và terminal event.
- Cancel ngừng collector/callback.
- Listener deallocate sau dispose.
- Buffer không tăng vô hạn.
- Backpressure/drop policy.
- Error vs cancellation.
- Logout/account switch.

### 13.11. Test thread/actor contract

Android kiểm dispatcher/Looper; iOS kiểm main thread/MainActor. Test callbacks không mutate UI ngoài actor. Không dựa vào race timing bằng sleep; dùng latches/test scheduler hoặc explicit synchronization.

### 13.12. Contract test với native UI adapter

Native adapter test permission denied/cancelled/granted, picker no-selection, file expired, background resume và share extension. Shared use case nhận một typed result cho mỗi outcome; không parse UI label để quyết định.

### 13.13. Cross-platform parity không có nghĩa screenshot giống nhau

Android/iOS có thể có control, navigation và system prompt khác nhau. So sánh **domain outcomes**:

- Cùng input/owner/revision → cùng validation result.
- Cùng operation ID → cùng idempotency semantics.
- Cùng error code → cùng business meaning.
- Cùng offline command → cùng persistence/sync contract.

Presentation native được đánh giá theo HIG/Material/accessibility riêng.

### 13.14. Test old persisted data

Shared framework mới phải đọc dữ liệu offline do app version cũ ghi. Test:

- Database schema cũ.
- Serialized DTO cũ.
- Unknown enum value.
- Pending outbox command.
- Original file reference.
- Session/account metadata.

Không chỉ test fresh install.

## 14. Build và phân phối shared framework

### 14.1. Framework là artifact của một toolchain cụ thể

Kotlin/Native framework phụ thuộc Kotlin compiler/KGP, target architecture, Apple SDK/Xcode và build flags. Binary phải được tạo cho đúng device/simulator target hoặc đóng gói XCFramework theo strategy. Một framework simulator không thay thế framework device.

### 14.2. XCFramework

XCFramework có thể gom slices cho nhiều Apple platforms/architectures phù hợp. Kiểm:

- iOS device architecture.
- iOS Simulator architecture (Intel/Apple Silicon nếu còn hỗ trợ).
- Minimum deployment target.
- Static/dynamic linkage.
- Framework module/header visibility.
- Resource bundle nếu shared library có resources.
- Debug symbols/dSYM và symbolication.

Không copy một `.framework` slice sai vào Xcode rồi cho rằng archive sẽ tự chọn đúng.

### 14.3. Tích hợp Gradle/Xcode

Các dự án KMP có thể dùng direct integration, CocoaPods integration, Swift Package Manager distribution hoặc XCFramework thủ công. Chọn một con đường chính và ghi rõ ownership:

- Ai build shared binary?
- Xcode build có trigger Gradle không?
- CI cache nằm ở đâu?
- Signing/codesign step ở đâu?
- Artifact version/hash nào được app link?
- Khi Gradle/Xcode build fail, log ở đâu?

Tránh đồng thời nhiều cơ chế link framework gây duplicate symbols hoặc build graph khó hiểu.

### 14.4. Xcode build phase và Gradle task

Một số template KMP thêm script phase để build/pack framework cho Xcode. Task names/flags thay đổi theo plugin version. Đọc generated project/template đúng version, không tự đoán `embedAndSignAppleFrameworkForXcode` hay task tương tự luôn tồn tại. CI phải dùng command đã xác minh với Gradle wrapper/project.

### 14.5. Build variants

Android có debug/release/flavors; iOS có scheme/configuration. Shared module có thể cần build config/BuildKonfig hoặc generated constants. Không để debug endpoint/feature flag lọt vào release. Tránh hardcode secret trong shared binary: mọi client-side secret có thể bị trích xuất.

### 14.6. ABI và source compatibility

Binary framework consumers cần symbol/class/method phù hợp. Source-compatible không đồng nghĩa binary-compatible; Kotlin public API có thể compile mới nhưng Swift consumer cũ cần rebuild. Nếu phát framework như artifact riêng:

- Theo dõi exported API diff.
- Có deprecation window.
- Giữ binary versioning policy.
- Rebuild/relink native app theo contract.
- Kiểm symbols architecture và deployment target.

### 14.7. Framework resources

Localization files, SQL migrations, certificates/pins (nếu phù hợp), native resources và generated config có thể cần đóng gói riêng. Kiểm bundle lookup path ở app/extension; không giả resource trong framework được tìm giống app main bundle. Không bundle credential/secret.

### 14.8. Reproducible build

Pin Gradle wrapper, Kotlin/KGP, plugin, dependency versions, Xcode toolchain và signing configuration. Lưu build provenance/commit/artifact hash. Build sạch trên CI để phát hiện local cache/IDE state che lỗi.

### 14.9. Cache và incremental build

Gradle/Xcode cache cải thiện tốc độ nhưng cache key cần gồm compiler/plugin/target/flags. Khi generated framework header thay đổi mà Xcode dùng cache cũ, lỗi có thể khó tái hiện. Có clean-build verification theo cadence/release gate; không clean toàn bộ cache sau mọi lỗi mà không điều tra.

### 14.10. Distribution options

| Cách tích hợp | Ưu điểm | Rủi ro/điều cần quản |
| --- | --- | --- |
| Direct Gradle/Xcode integration | Source gần nhau, dễ dev loop | Xcode build phụ thuộc Gradle/JDK |
| CocoaPods | Workflow quen thuộc với một số dự án | Podspec/toolchain/version integration |
| XCFramework artifact | Native consumer nhận binary rõ | Publish/version/API compatibility |
| Swift Package wrapper | Native dependency graph thuận tiện | Cần package binary/source wrapper phù hợp |
| Compose Multiplatform UI | Chia sẻ thêm UI khi phù hợp | Vẫn có native integration/lifecycle |

Không có một lựa chọn tối ưu cho mọi team. Chọn theo CI, release cadence, build reproducibility, consumer ownership và khả năng debug.

### 14.11. Signing và supply chain

Ký iOS app/archive theo pipeline Apple; Android app theo signing config tương ứng. Shared framework phải nằm trong artifact đã ký/được link đúng. Verify checksum, provenance, dependency lock và nguồn binary. Không commit keystore, provisioning profile private key, Keychain export hoặc token.

### 14.12. Release rollback

Nếu shared framework thay đổi schema hoặc API không tương thích, rollback app version có thể vẫn cần đọc dữ liệu đã ghi bởi version mới. Plan rollback phải bao gồm data schema/outbox compatibility, backend compatibility và migration. Không giả rollback binary đồng nghĩa rollback dữ liệu.

## 15. Debugging, logging và observability xuyên boundary

### 15.1. Một operation cần correlation ID

Khi Swift gọi shared use case, shared gọi repository, repository gọi backend, dùng operation/correlation ID để nối trace:

~~~text
UI action
  -> Swift/Android facade
  -> shared use case
  -> repository adapter
  -> HTTP request
  -> server response
  -> shared state update
  -> native UI state
~~~

Không dùng operation ID thay user/session authorization. Log identifiers đã được thiết kế để không tiết lộ thông tin cá nhân.

### 15.2. Log theo layer, không log toàn object

Ghi:

- operation name/code.
- correlation ID.
- duration/attempt number.
- adapter/platform/build version.
- outcome/error code.
- cancellation reason.
- schema/API revision.

Không log access token, request body có PII, file path, ảnh, Keychain item hoặc raw database record. Redact ở logger chung và test redaction.

### 15.3. Error mapping cần giữ cause

Nếu network timeout → shared `OFFLINE/NETWORK_UNAVAILABLE` → Swift `BridgeError.offline` → UI hiển thị retry, diagnostics vẫn giữ root cause/correlation. Không flatten thành “Something went wrong” ở đầu boundary rồi mất thông tin điều tra.

### 15.4. Symbolication

Kotlin/Native crash và Swift/Objective-C crash có stack/symbol format khác nhau. Lưu dSYM/framework symbols tương ứng build; giữ mapping build ID/hash. Không dùng dSYM của build khác để symbolicate crash. Android R8 mapping cũng phải lưu đúng release artifact.

### 15.5. Debug generated framework

Khi Swift compile fail:

1. Kiểm framework slice/import path.
2. Kiểm module/header generated từ đúng build.
3. Kiểm selector/nullability/generic signature.
4. Kiểm Swift/Xcode version.
5. Clean/rebuild targeted artifact nếu cache stale được chứng minh.
6. Compile minimal Swift consumer để cô lập.

Không sửa business source để chữa lỗi framework path hoặc cache.

### 15.6. Debug Flow/callback

Ghi subscription ID, listener attach/detach, callback thread, event sequence và terminal reason. Không log payload nhạy cảm. Nếu callback đến sau dismiss, kiểm owner/cancel path; không chỉ bỏ crash stack.

### 15.7. Debug account/session races

Log session generation opaque, operation owner scope và stale callback dropped count. Không log email/phone/token để correlate. Kiểm TECH-E logout rồi TECH-W login trong lúc request cũ đang chạy.

### 15.8. Metrics

Các metrics hữu ích:

- API bridge call duration.
- Cancellation propagation latency.
- Flow listener count/active subscription age.
- Framework load/init time.
- Shared/native crash rate.
- Offline queue age/retry count.
- File upload ACK latency.
- Adapter permission failure counts.

Không thu thập metrics làm lộ file names hoặc nội dung user.

## 16. Case study: BridgeBoard tích hợp shared checklist với Android và Swift

### 16.1. Mục tiêu release

BridgeBoard 5.1.0 muốn đưa checklist/offline sync logic vào shared module. Android Compose và iOS SwiftUI cùng gọi 12 use cases; camera, permissions, secure storage, navigation và notification vẫn do native adapters sở hữu. Shared API revision 3 phải tương thích với hai app native candidate.

Mọi con số và kết quả ở case này là **synthetic** để thực hành tính release decision. Không có framework đã build, archive đã ký, thiết bị, backend hay Store nào được kiểm tra.

### 16.2. Public contract dự kiến

~~~kotlin
class BridgeBoardFacade(
    private val loadChecklist: LoadChecklist,
    private val saveChecklist: SaveChecklist,
    private val startUpload: StartUpload,
    private val observeUpload: ObserveUpload
) {
    suspend fun load(recordId: String): ChecklistSnapshot? =
        loadChecklist(RecordId(recordId))

    suspend fun save(command: SaveChecklistCommand): SaveResult =
        saveChecklist(command)

    suspend fun upload(command: UploadCommand): UploadStartResult =
        startUpload(command)

    fun observeUpload(
        operationId: String,
        listener: UploadProgressListener
    ): UploadSubscription =
        observeUpload.start(operationId, listener)
}
~~~

Đây là facade sketch; exported names/signatures phải được kiểm generated header. Constructor có thể không phải public entrypoint cuối cùng; factory/composition root có thể tạo instance đã wiring.

### 16.3. Native integration

Android:

- Application/composition root tạo shared graph.
- ViewModel gọi facade/use case.
- Android adapters cung cấp SQL driver, credential store và file access.
- Compose collect UI state và điều khiển camera/permission flow.

iOS:

- App composition root tạo/import shared framework.
- Swift adapter map generated Kotlin types thành Swift view data.
- SwiftUI ViewModel quản lifecycle/task.
- PhotosUI/AVFoundation/Keychain adapter cung cấp native capability.
- Swift wrapper map suspend/Flow/errors/cancellation.

### 16.4. Contract coverage

| Nhóm | Expected | Passed | Failed | Blocked |
| --- | ---: | ---: | ---: | ---: |
| Public model/type mapping | 8 | 8 | 0 | 0 |
| Async/suspend/error | 10 | 9 | 1 | 0 |
| Flow/callback/lifecycle | 8 | 7 | 1 | 0 |
| expect/actual/platform ports | 8 | 8 | 0 | 0 |
| Serialization/idempotency | 8 | 8 | 0 | 0 |
| API compatibility | 6 | 6 | 0 | 0 |
| **Tổng** | **48** | **46** | **2** | **0** |

\[
\mathrm{ContractPassRate}=\frac{46}{48}\times100\%
\approx95.83\%.
\]

Critical operations:

| Operation | Critical? | Result |
| --- | --- | --- |
| Save checklist | Yes | PASS |
| Upload start/idempotency | Yes | PASS |
| Cancel upload | Yes | FAIL |
| Session refresh | Yes | PASS |
| Read secure credential | Yes | PASS |
| Delete attachment after ACK | Yes | PASS |
| Record owner authorization | Yes | PASS |
| Offline restore | Yes | PASS |
| Noncritical model formatting | No | PASS |
| Noncritical debug metadata | No | PASS |

Critical result:

\[
\mathrm{CriticalPassRate}=\frac78\times100\%=87.50\%.
\]

### 16.5. Lỗi critical: Swift cancellation không hủy Kotlin collection

Khi user đóng upload screen, Swift Task bị cancel nhưng Kotlin Flow collector vẫn active. Callback progress tiếp tục giữ listener; một lần reopen tạo subscription mới. Hậu quả:

- Hai listener nhận cùng progress.
- SwiftUI state bị cập nhật sau dismiss.
- Listener cũ còn giữ object graph.
- Cancel UI task không dừng native subscription.

Fix yêu cầu:

1. Expose cancellable subscription hoặc dùng bridge có cancellation đã xác minh.
2. Nối Swift task termination với subscription cancel.
3. Đảm bảo cancel idempotent và terminal callback một lần.
4. Detach listener khi screen dismiss/logout.
5. Test late callback, double cancel và collector count.

Không sửa bằng cách chỉ bỏ qua UI update; collector và retained resources vẫn còn.

### 16.6. Lỗi noncritical: continuation có thể resume hai lần

Một callback adapter gọi completion khi vừa nhận error, sau đó gọi completion lần nữa trong finally. Swift checked continuation có thể báo misuse/crash. Fix:

- Single terminal-state guard.
- Callback exactly-once contract.
- Cancel/error/success race tests.
- Không gọi completion trong cả catch và finally.

Nếu lỗi chỉ ảnh hưởng một noncritical preview operation, vẫn cần sửa trước release nếu crash có thể ảnh hưởng process; classification dựa impact thật, không dựa tên màn hình.

### 16.7. Device integration results

| Platform | Expected | Passed | Failed | Blocked |
| --- | ---: | ---: | ---: | ---: |
| Android API/device matrix | 12 | 12 | 0 | 0 |
| iOS simulator/device matrix | 12 | 10 | 0 | 2 |
| **Tổng** | **24** | **22** | **0** | **2** |

Hai iOS cases **BLOCKED** vì fixture chưa có Keychain entitlement/device access evidence và chưa có XCFramework device slice artifact. Blocked không được tính PASS. Các số trên không phải kết quả thực tế; chúng minh họa cách báo cáo.

### 16.8. Offline data invariants

Trước native/interop test:

~~~text
pending records = 21
original media files = 5
record = BB-071 revision 4
operation ID = OP-BB-071-2
owner = TECH-E / TEAM-EAST
status = PENDING_UPLOAD
canonical server ACK = NONE
~~~

Sau app recreation, Swift/Android cancellation, retry và account switch:

- 21/21 pending records vẫn còn.
- 5/5 originals vẫn còn trước canonical ACK.
- Revision 4, operation ID và owner không đổi.
- Không duplicate server mutation.
- TECH-W không đọc được TECH-E data.
- Original chỉ cleanup sau canonical ACK và retention policy.

### 16.9. Decision

**Synthetic decision: NO GO** vì:

- 7/8 critical operations pass; cancellation propagation là critical FAIL.
- 2 iOS device integration cases BLOCKED.
- Chưa có XCFramework device slice/signing evidence trong fixture.
- Flow listener lifetime chưa được chứng minh an toàn.

Chỉ khi critical cancellation pass, continuation exactly-once pass, iOS artifacts/device cases hoàn tất, offline data invariants pass và API compatibility review được ký mới có thể xét GO. Không dùng 95,83% overall contract pass để bỏ qua một critical fail.

### 16.10. Release evidence bundle

~~~text
shared commit + Kotlin/KGP/Xcode versions
shared API revision and exported header/API diff
Android app build + dependency graph + R8 mapping
iOS XCFramework slices + checksum + dSYM
Swift compile consumer result
48 contract case results
24 native integration case results
8 critical operation approvals
21/21 record + 5/5 original + ACK evidence
owner/tenant negative authorization result
signing/provenance + release decision owner
~~~

Không tạo hash/signing evidence giả hoặc ghi “device PASS” khi chưa có device result.

## 17. Ma trận kiểm thử interop

### 17.1. Cấu trúc test record

~~~text
case_id / severity / owner
shared API revision / Kotlin compiler / KGP
Xcode / Swift / iOS deployment target
Android API/minSdk/targetSdk if applicable
generated framework hash / architecture slice
input DTO / expected result / error code
thread/actor / task owner / cancellation point
listener/subscription lifetime
persisted record/revision/operation ID
actual result / PASS / FAIL / BLOCKED / NOT_RUN
evidence / reviewer / tested_at
~~~

### 17.2. Nhóm A — API surface và type mapping

| ID | Test | Expected |
| --- | --- | --- |
| API-01 | Swift import framework | Module/header load |
| API-02 | Swift call public facade factory | Symbol/signature đúng |
| API-03 | Read Kotlin DTO properties | Nullability đúng |
| API-04 | Empty/null/missing values | Semantics phân biệt |
| API-05 | Collection ordering | Stable order |
| API-06 | Nested generic mapping | Không expose unsupported signature |
| API-07 | Enum known value | Map đúng |
| API-08 | Unknown enum value | Safe fallback/fail closed |
| API-09 | Long/unsigned boundary | Range chính xác |
| API-10 | Unicode/emoji/RTL string | Roundtrip đúng |
| API-11 | Date/Instant/date-only mapping | Canonical semantics giữ nguyên |
| API-12 | UUID/operation ID | Canonical stable value |

### 17.3. Nhóm B — async, error và stream

| ID | Test | Expected |
| --- | --- | --- |
| ASY-13 | Suspend success qua Swift | Result đúng |
| ASY-14 | Suspend expected failure | Typed error/result |
| ASY-15 | Declared @Throws exception | NSError/Swift error mapping đúng |
| ASY-16 | Unexpected exception | Không vượt boundary ngoài policy |
| ASY-17 | Swift Task cancellation | Kotlin operation theo contract |
| ASY-18 | Double cancel | Idempotent |
| ASY-19 | Callback exactly once | Không double resume |
| ASY-20 | Callback after dismiss | Không stale UI publish |
| ASY-21 | Flow initial/current state | Replay semantics đúng |
| ASY-22 | Flow terminal event | Completed/failed/cancelled rõ |
| ASY-23 | Flow subscription cancel | Collector stop/release |
| ASY-24 | Flow high-frequency progress | Buffer bounded/coalesced |

### 17.4. Nhóm C — platform ports và lifecycle

| ID | Test | Expected |
| --- | --- | --- |
| PLT-25 | Android credential adapter | Secure read/write/clear |
| PLT-26 | iOS Keychain adapter | Accessibility/error policy |
| PLT-27 | Android file URI/reference | Permission/lifetime đúng |
| PLT-28 | iOS security-scoped URL | Start/stop access đúng |
| PLT-29 | Permission denied | Typed platform outcome |
| PLT-30 | User cancels picker | No invalid attachment |
| PLT-31 | App background/foreground | Operation owner đúng |
| PLT-32 | Activity/Scene destroyed | No retained UI owner |
| PLT-33 | Logout/account switch | Old callbacks ignored |
| PLT-34 | Callback thread | Main actor/dispatcher đúng |
| PLT-35 | Concurrent state updates | Serialized/atomic invariant |
| PLT-36 | Shared graph lifecycle | No duplicate singleton/resource |

### 17.5. Nhóm D — serialization, build và security

| ID | Test | Expected |
| --- | --- | --- |
| REL-37 | JSON schema v1/v2 | Backward compatibility |
| REL-38 | Unknown field/missing/null | Defined parser policy |
| REL-39 | Idempotency retry | Same operation ID |
| REL-40 | Old offline database | Migration/read compatibility |
| REL-41 | Generated API diff | Reviewed/approved |
| REL-42 | Device/simulator XCFramework slices | Correct architecture |
| REL-43 | Static/dynamic linkage | No duplicate/missing symbols |
| REL-44 | Signing/provenance | Artifact traceable |
| REL-45 | Secret scan/log redaction | No secret leakage |
| REL-46 | Tenant negative authorization | Backend DENY |
| REL-47 | Original cleanup before ACK | Must not happen |
| REL-48 | Rollback old app with new data | Data remains readable |

### 17.6. Status semantics

| Status | Ý nghĩa | Có tính vào pass rate? |
| --- | --- | --- |
| PASS | Đã chạy đúng artifact/platform, expected khớp và có evidence | Có |
| FAIL | Actual sai contract hoặc invariant | Không |
| BLOCKED | Thiếu artifact/device/permission/entitlement | Không |
| NOT_RUN | Chưa chạy | Không |
| N/A | Feature không áp dụng, có owner duyệt | Không tính expected nếu scope được duyệt |
| ACCEPTED_RISK | Exception noncritical có owner/expiry | Không thay critical gate |

### 17.7. Contract test cho revision conflict

~~~kotlin
class FakeChecklistRepository : ChecklistRepository {
    var currentRevision = 5L

    override suspend fun save(command: SaveChecklistCommand): SaveResult {
        if (command.expectedRevision != currentRevision) {
            return SaveResult.Conflict(currentRevision)
        }
        currentRevision += 1
        return SaveResult.Saved(currentRevision)
    }
}
~~~

Ví dụ minh họa business behavior; type/result cần khớp project contract. Test expectedRevision cũ phải trả conflict, không ghi đè revision mới. Cùng test vector có thể gọi từ Kotlin unit test và Swift integration consumer.

### 17.8. Test callback exactly once

Thiết kế fake completion có counter/terminal guard và kích hoạt race:

1. Start operation.
2. Trigger failure.
3. Trigger late success.
4. Trigger cancellation.
5. Assert chỉ một terminal result.
6. Assert listener/subscription được release.

Đừng dùng delay ngẫu nhiên để mong race xuất hiện; dùng controlled scheduler/latch.

### 17.9. Test API compatibility

So public framework API revision N với N+1:

- Add method không đổi signature cũ.
- Rename/deprecate theo policy.
- Nullability change được review.
- Generic/enum/exported class change có Swift compile test.
- Old native app có thể build/link theo supported matrix.
- Old persisted data và backend schema còn đọc được.

### 17.10. Test data integrity và authorization

Sau các test cancellation, callback và logout:

- 21/21 pending records còn.
- 5/5 original media còn trước ACK.
- Operation ID `OP-BB-071-2` không đổi.
- Record owner/revision giữ nguyên.
- TECH-W không đọc/update record TECH-E.
- Duplicate request trả idempotent result.

### 17.11. Test build variants

Kiểm debug/release/flavor/scheme:

- API endpoint đúng.
- Feature flags đúng.
- No debug introspection in release.
- Framework slice/architecture đúng.
- dSYM/R8 mapping thuộc đúng build.
- Signing/provenance đúng.

### 17.12. Test app upgrade/downgrade

Chạy sequence app version cũ → shared framework mới → app update; nếu downgrade được hỗ trợ, kiểm app cũ đọc data mới. Test pending upload/outbox, schema migration và file references. Không chỉ test install fresh.

## 18. Mười sáu tiêu chí nghiệm thu interop

| ID | Tiêu chí | Evidence cần có |
| --- | --- | --- |
| INT-01 | Domain/shared API không phụ thuộc UI/framework platform | Dependency/source-set review |
| INT-02 | Public facade nhỏ, typed, có owner và version | API surface review |
| INT-03 | Generated Objective-C/Swift interface khớp contract | Header/API diff + Swift compile |
| INT-04 | Nullability, generics, collection và enum mapping rõ | Type mapping tests |
| INT-05 | Suspend/async wrapper không block và có cancellation policy | Async tests |
| INT-06 | Flow/StateFlow bridge có lifecycle/backpressure/terminal semantics | Stream tests |
| INT-07 | Expected errors có typed code; exception export được khai báo | Error mapping tests |
| INT-08 | expect/actual hoặc injected ports có target implementation | Android/iOS adapter tests |
| INT-09 | Ownership/ARC/GC/lifecycle không leak listener/controller | Leak/lifecycle tests |
| INT-10 | Main thread/actor/dispatcher semantics đúng | Thread/actor tests |
| INT-11 | Backend schema/idempotency/old data tương thích | Contract/upgrade tests |
| INT-12 | Framework slices/linkage/resources đúng architecture | XCFramework/build evidence |
| INT-13 | Debug symbols/provenance/signing khớp artifact | Release dossier |
| INT-14 | Secure storage/file/permission boundaries an toàn | Security/privacy tests |
| INT-15 | Offline data/originals/owner/ACK không bị mất hoặc rò | Data integrity/authz tests |
| INT-16 | Critical operations PASS, không còn P0/P1 và owner ký release | Release decision |

### 18.1. Release decision

| Trạng thái | Quyết định |
| --- | --- |
| 48/48 contract PASS, 24/24 device PASS, 8/8 critical PASS | Có thể xét GO nếu các gate khác đủ |
| 46/48 contract, 7/8 critical | **NO GO** |
| iOS XCFramework device slice BLOCKED | **BLOCKED**, không claim iOS ready |
| Flow collector không cancel khi dismiss | **NO GO** |
| Original file mất trước canonical ACK | **P0 NO GO** |
| Tenant negative authorization FAIL | **P0 NO GO** |
| Debug secret/log leakage | **P0 NO GO** |
| Cosmetic native UI difference, domain contract đúng | Có thể track nonblocking theo owner |

Không dùng overall pass rate để bù một critical failure. BLOCKED và NOT_RUN không được cộng vào PASS.

### 18.2. Mẫu review public API

~~~text
API symbol / visibility:
Kotlin declaration:
Generated Objective-C/Swift signature:
Nullability and collection semantics:
Thread/actor callback context:
Async/cancellation contract:
Error/exception contract:
Object owner/lifetime:
Compatibility/deprecation policy:
Consumer/test evidence:
Reviewer / approval:
~~~

### 18.3. Mẫu platform adapter review

~~~text
Capability:
Android implementation:
iOS implementation:
Shared port/expect declaration:
Permission/availability:
Error mapping:
Threading/lifecycle:
Resource cleanup:
Fake/test implementation:
Security/privacy:
Fallback/unsupported behavior:
~~~

## 19. Hai mươi bốn phản mẫu khi chia sẻ mã và interop

### 19.1. Expose toàn bộ shared package cho Swift

**Sai:** mọi class public, Swift phụ thuộc implementation details. **Đúng:** facade hẹp, DTO ổn định, visibility tối thiểu.

### 19.2. Trả Activity hoặc UIViewController từ shared layer

**Sai:** domain bị buộc vào UI lifecycle. **Đúng:** native coordinator sở hữu UI, shared use case trả typed outcome.

### 19.3. Expose database entity trực tiếp

**Sai:** Swift bị coupling schema/ORM. **Đúng:** map sang immutable snapshot/DTO.

### 19.4. Dùng Any/Dictionary cho mọi model

**Sai:** mất type safety và nullability semantics. **Đúng:** concrete DTO, enum code và schema version.

### 19.5. Giả Kotlin data class thành Swift struct

**Sai:** object/reference semantics bị hiểu nhầm. **Đúng:** map sang Swift struct khi cần value semantics.

### 19.6. Public nested generic mà không inspect header

**Sai:** compiler export không biểu diễn được type như dự kiến. **Đúng:** concrete boundary type và Swift compile test.

### 19.7. Dùng nullable để biểu diễn mọi trạng thái

**Sai:** nil có thể là absent, loading, denied hoặc failure. **Đúng:** explicit state/result.

### 19.8. Parse NSError.localizedDescription để điều khiển logic

**Sai:** message thay theo locale/OS. **Đúng:** stable error code, localized presentation ở native layer.

### 19.9. Ném exception cho mọi expected failure

**Sai:** conflict/offline/validation bị thành exceptional crash path. **Đúng:** result/error code typed; @Throws có chọn lọc.

### 19.10. Dùng runBlocking để Swift gọi sync

**Sai:** block main thread và có thể deadlock. **Đúng:** async bridge/completion/operation handle.

### 19.11. Giả Swift Task cancel tự động cancel Kotlin Job

**Sai:** collector/network operation tiếp tục chạy. **Đúng:** nối cancellation qua bridge và test.

### 19.12. Expose Flow trực tiếp và giả Swift hiểu được

**Sai:** Flow không mặc định là AsyncSequence. **Đúng:** bridge explicit, subscription/AsyncStream/library đã xác minh.

### 19.13. Không cancel listener/subscription

**Sai:** retained controller, callback stale và memory leak. **Đúng:** owner, dispose và terminal contract.

### 19.14. Callback chạy trên background nhưng mutate UI

**Sai:** race/actor violation. **Đúng:** marshal qua MainActor/main thread/dispatcher.

### 19.15. Đặt camera picker trong commonMain

**Sai:** UI và permission flow bị trừu tượng hóa sai. **Đúng:** native picker, shared result/input contract.

### 19.16. Dùng expect/actual cho cả business logic

**Sai:** Android/iOS drift policy. **Đúng:** business rules trong commonMain, actual chỉ platform capability.

### 19.17. Không fake platform ports

**Sai:** unit tests phụ thuộc device/Keychain/network. **Đúng:** interface injection và fake deterministic.

### 19.18. Gọi platform API trực tiếp từ shared code không có adapter

**Sai:** dependency khó thay/test và source set lẫn lộn. **Đúng:** adapter/expect actual rõ ownership.

### 19.19. Chia sẻ mutable object qua nhiều thread

**Sai:** data race dù memory manager mới cho phép object sharing. **Đúng:** immutable snapshot, synchronization và confinement.

### 19.20. Dựa freeze API legacy để chữa race

**Sai:** hướng dẫn cũ không khớp memory manager hiện tại. **Đúng:** kiểm Kotlin version, thiết kế synchronization/ownership.

### 19.21. Chuyển image bytes qua boundary nhiều lần

**Sai:** copy lớn, memory churn và OOM. **Đúng:** scoped file reference/stream, bounded buffer.

### 19.22. Mỗi UI cell gọi shared API nhiều lần

**Sai:** chatty interop và snapshot không nhất quán. **Đúng:** batch snapshot/page/stream diff.

### 19.23. Tin client-side authorization

**Sai:** app binary có thể bị instrument. **Đúng:** backend authorize owner/tenant mỗi request; shared validation chỉ hỗ trợ UX.

### 19.24. Coi framework build thành công là release thành công

**Sai:** chưa kiểm Swift consumer, device slice, signing, lifecycle, data và API compatibility. **Đúng:** release dossier đầy đủ, critical gates PASS và owner quyết định.

## 20. Debug-only introspection

Có thể expose diagnostic facade trong debug build để inspect contract revision, adapter availability và runtime version. Không export internal mutable state hoặc debug backdoor vào release. Build flag phải được kiểm trong artifact.

## 21. Hiệu năng và chi phí qua language boundary

### 21.1. Boundary call có overhead

Interop call có thể chuyển object/reference, boxing/unboxing, thread scheduling hoặc callback dispatch. Một vài call cho use case không đáng lo; gọi qua boundary hàng chục nghìn lần mỗi frame có thể thành bottleneck. Profile trước khi tối ưu.

### 21.2. Batch dữ liệu thay vì chatty API

Không expose:

~~~text
getRecordCount()
getRecordAt(index)
getTitleAt(index)
getStatusAt(index)
...
~~~

cho từng cell của UI. Thay bằng một immutable snapshot/page result hoặc stream diff đã thiết kế. Giảm call count và bảo đảm dữ liệu nhất quán giữa các lần đọc.

### 21.3. Tránh copy binary lớn

Ảnh/video nên dùng file stream/reference; không copy bytes Kotlin → Objective-C NSData → Swift Data nhiều lần nếu không cần. Đo peak memory và lifetime, especially khi upload nhiều file.

### 21.4. Formatter/mapping ở đúng nơi

Map domain DTO sang Swift struct/Android UI model một lần ở boundary; tránh tạo hàng nghìn bridge objects trong mỗi recomposition. Nhưng đừng cache mutable DTO lâu hơn lifecycle hoặc giữ stale values.

### 21.5. Flow progress coalescing

Progress update nên coalesce/throttle cho UI; giữ terminal states. Đo frame time, memory và event drop. Không throttle state transitions như failed/cancelled.

### 21.6. Cold start/framework initialization

Shared graph có thể khởi tạo DI, database, logger, network client. Tránh eager init quá nhiều khi app launch nếu không cần. Dùng lazy/feature scope nhưng không để race tạo duplicate singleton/database connections. Đo startup.

### 21.7. Memory churn và object lifetime

Một DTO nhỏ mỗi event là bình thường; hàng triệu object bridge do polling có thể gây GC pressure/ARC churn. Prefer batch snapshots, incremental state và bounded stream. Kiểm memory trên thiết bị thấp tài nguyên.

### 21.8. Profile cả hai runtime

Android profiler và Instruments có góc nhìn khác nhau. Shared Kotlin stack không tự hiện cùng tên trong mọi symbol trace; giữ debug symbols. Đo CPU, allocations, network, file I/O và main-thread stalls trên cả Android/iOS.

## 22. Security và quyền truy cập ở interop boundary

### 22.1. Shared API không phải security boundary

Swift/Kotlin code nằm trong app client có thể bị inspect/instrument. Không tin app-side validation là authorization. Backend phải kiểm owner/tenant/role cho từng record/operation. Shared layer có thể validate để UX tốt, nhưng server là authority.

### 22.2. Không export secret hoặc debug override

Không đưa API public cho Swift đọc raw refresh token, signing key, database master key hoặc certificate private key. Expose operation tối thiểu (refresh session, sign request qua secure adapter) nếu có thể. Không nhúng service account secret trong framework.

### 22.3. Secure storage adapter

Android Keystore và Apple Keychain có policy/availability khác. Adapter cần định nghĩa:

- Key/item accessibility.
- Device migration/backup.
- Biometric/user presence.
- Key invalidation.
- Error/locked state.
- Logout/revoke/delete behavior.

Không giả một abstraction chung xóa hết khác biệt security; surface differences qua typed capability/error khi cần.

### 22.4. File access và sandbox

Native file reference phải scoped, validate file type/size, tránh path traversal, symlink escape hoặc file replacement race. Shared upload layer nhận stream handle đã được authorize. Không nhận arbitrary path từ server rồi mở local file.

### 22.5. Permission là user decision của OS

Shared use case có thể trả `NeedsCameraPermission` hoặc `NeedsPhotoSelection`; native app quyết thời điểm xin quyền, rationale và xử lý denied/restricted. Không gọi permission prompt từ background shared coroutine. Không coi denied là exception programmer.

### 22.6. Authorization test xuyên platform

Dùng hai account/tenant fixture:

- TECH-E có thể đọc/update `BB-071`.
- TECH-W không thể đọc/update `BB-071`.
- Thay đổi locale, API bridge, offline retry hoặc Swift adapter không thay quyền.
- Backend kiểm record ownership cho mỗi mutation.
- Cache/session switch không hiển thị data cũ.

### 22.7. Logging/analytics privacy

Chỉ log operation code/correlation ID, không log token, photo bytes, file path, raw personal note hoặc secret. Native analytics event names cần consent/privacy policy. Không thêm fingerprint/device ID để debug bridge nếu không có mục đích/consent hợp lệ.

### 22.8. API exposure review

Trước release, audit public framework symbols:

- Có getter nào lộ secret/raw data?
- Có constructor nào cho caller tạo invalid internal object?
- Có method debug/test được export?
- Có callback nào cho phép mutate state không kiểm soát?
- Có file URL/path nào vượt sandbox contract?
- Có exception message nào lộ server response?

Public API nhỏ giúp review security dễ hơn.

## 23. Runbook xử lý lỗi interop

### 23.1. Thông tin chung trước khi điều tra

~~~text
incident_id / severity / owner
Android app build / iOS app build
Kotlin compiler / KGP / Gradle / Xcode / Swift versions
shared API revision / generated framework hash
device/simulator architecture / deployment target
public symbol / generated signature / caller
operation ID / session generation / correlation ID
task owner / callback thread / listener count
expected vs actual / stack / error code
persisted records / originals / canonical ACK
~~~

Không log access token, file content, private key hoặc personal data chỉ để debug interop.

### 23.2. Runbook A — Swift không tìm thấy Kotlin symbol

1. Kiểm framework/module được link đúng target.
2. Kiểm device/simulator slice.
3. Kiểm generated header/module interface từ build mới nhất.
4. Kiểm visibility và export rules.
5. Kiểm Swift/Xcode/Kotlin version compatibility.
6. Tạo minimal Swift consumer chỉ import/call symbol.
7. Kiểm cache nếu header/binary không đồng bộ.
8. Lưu header/API diff và artifact hash.

Không sửa domain logic khi nguyên nhân là framework path hoặc generated API stale.

### 23.3. Runbook B — Swift compile fail sau Kotlin API change

- So generated selector/signature trước và sau.
- Kiểm nullability/generic/enum/annotation change.
- Kiểm Swift call site và naming import.
- Kiểm deprecation/compatibility policy.
- Rebuild đúng framework slice.
- Chạy Swift compile consumer tests.
- Thêm API diff review vào release.

### 23.4. Runbook C — Exception làm crash iOS

1. Xác định exception phát từ Kotlin hay Swift/ObjC.
2. Kiểm public method có @Throws contract đúng không.
3. Phân biệt expected domain error với programmer defect.
4. Map expected errors thành typed result.
5. Giữ unexpected cause/correlation trong diagnostics đã redaction.
6. Test isolated process/runtime theo Kotlin version.
7. Không catch mọi Throwable rồi trả success/default.

### 23.5. Runbook D — Swift Task cancel nhưng Kotlin vẫn chạy

- Xác định bridge mechanism và task owner.
- Kiểm Kotlin Job có cancellation handle không.
- Kiểm listener/subscription còn active không.
- Nối Swift task termination với Kotlin cancel.
- Test cancel trước/during/after callback.
- Kiểm request đã commit có cần hoàn tất domain update không.
- Assert collector count về 0 sau owner teardown.

### 23.6. Runbook E — Flow callback không dừng sau dismiss

1. Ghi subscription ID và listener owner.
2. Kiểm screen/view model teardown.
3. Kiểm cancel/dispose được gọi đúng một lần.
4. Kiểm Kotlin scope có bị giữ bởi singleton không.
5. Kiểm AsyncStream onTermination/bridge wrapper.
6. Kiểm listener closure capture strong reference.
7. Profile retain graph/active coroutine.
8. Thêm regression test dismiss/reopen/logout.

### 23.7. Runbook F — Callback chạy sai thread

- Log thread/dispatcher ở producer.
- Xác định UI owner (MainActor/main Looper).
- Chuyển actor/dispatcher ở native adapter.
- Kiểm callback ordering và concurrent events.
- Không đổi shared business dispatcher chỉ để che UI bug.
- Thêm main-thread/actor assertion và test.

### 23.8. Runbook G — Android/iOS cho business outcome khác nhau

1. So input DTO và contract revision.
2. So adapter behavior/error mapping.
3. Kiểm timezone/locale/config chỉ khi ảnh hưởng semantics.
4. Kiểm serialization/default/null/enum handling.
5. Kiểm retry/idempotency và request IDs.
6. Chạy cùng contract fixture trên cả hai targets.
7. Đặt shared policy trong commonMain nếu đây là business rule.
8. Giữ presentation differences ở native layer nếu hợp lệ.

### 23.9. Runbook H — Kotlin/Native memory/retain leak

- Xác định object graph Kotlin ↔ Swift/ObjC.
- Kiểm listener/closure/controller strong references.
- Kiểm cancellation/close/dispose.
- Kiểm scope/singleton sống lâu hơn account/screen.
- Kiểm file handle/security-scoped URL.
- Profile Instruments/Kotlin Native memory diagnostics theo version.
- Thêm test repeated open/close/logout.

Không áp freeze legacy API như fix mặc định.

### 23.10. Runbook I — Keychain/Keystore adapter fail

1. Xác định platform error code, accessibility/alias.
2. Kiểm entitlement/access group/manifest/config.
3. Kiểm item/key invalidated hoặc device locked.
4. Kiểm backup/migration behavior.
5. Map typed error cho user/session layer.
6. Không log secret/value.
7. Test reinstall/restore/device change theo policy.
8. Không tự fallback sang plain storage.

### 23.11. Runbook J — File upload mất original hoặc permission

- Kiểm native picker returned URL/URI type.
- Kiểm security scope/permission lifetime.
- Kiểm app copy vào controlled storage trước background.
- Kiểm file owner/cleanup policy.
- Kiểm upload operation ID và pending state.
- Chỉ delete original sau canonical ACK.
- Test process death/offline/retry.
- Nếu mất file trước ACK, phân loại data integrity incident.

### 23.12. Runbook K — Duplicate mutation sau retry

1. Kiểm idempotency key có được tạo một lần không.
2. Kiểm retry giữ cùng operation ID/payload semantics.
3. Kiểm Swift callback double invoke hoặc Kotlin Flow duplicate.
4. Kiểm worker restart/outbox state.
5. Kiểm backend idempotency record/owner check.
6. Dedupe notification/UI effects.
7. Không tạo operation mới khi chỉ re-render.

### 23.13. Runbook L — XCFramework link/archive fail

- Kiểm framework slice architecture/platform.
- Kiểm static/dynamic linkage và duplicate symbols.
- Kiểm module map/header/resource bundle.
- Kiểm minimum deployment target.
- Kiểm Xcode/Kotlin/Gradle versions.
- Kiểm signing phase và generated binary.
- Rebuild artifact có provenance rõ.
- Compile minimal app target và archive target.

### 23.14. Runbook M — Crash stack không symbolicate

1. Lấy exact app/framework build ID/hash.
2. Tìm dSYM/framework symbols của đúng artifact.
3. Kiểm architecture/UUID match.
4. Kiểm R8 mapping cho Android release.
5. Không dùng symbols từ build khác.
6. Lưu symbol files theo retention policy.
7. Reproduce trên build tương ứng nếu có.

### 23.15. Runbook N — Account switch nhận callback cũ

- Gắn operation với session generation/account scope.
- Cancel old subscriptions/tasks theo policy.
- Kiểm shared singleton/cache giữ user state.
- Kiểm native ViewModel/Swift actor bỏ stale response.
- Backend re-authorize owner/tenant mỗi request.
- Test TECH-E logout rồi TECH-W login khi request còn chạy.
- Không log PII để nhận diện session.

### 23.16. Runbook O — Shared framework mới không đọc offline data cũ

1. Dừng rollout nếu nguy cơ mất pending data.
2. Xác định database/DTO/outbox schema version.
3. Kiểm migration old → new.
4. Kiểm downgrade nếu hỗ trợ.
5. Giữ original files và operation IDs.
6. Test 21 pending records/5 originals trong fixture.
7. Kiểm server ACK/duplicate semantics.
8. Thêm regression upgrade test.

### 23.17. Severity

| Mức | Ví dụ | Quyết định |
| --- | --- | --- |
| P0 | Secret leak, tenant access, mất original trước ACK, duplicate destructive mutation | NO GO/incident |
| P1 | Cancellation/exception gây crash, upload không cancel hoặc data stale | Hold affected release |
| P2 | API ergonomic/performance issue không làm sai data | Fix/conditional review |
| P3 | Cosmetic naming/log detail | Track |
| BLOCKED | Thiếu framework slice/device/entitlement/symbols | Không claim PASS |

Không hạ lỗi critical thành cosmetic vì shared code đã chạy trên Android.

## 24. Checklist tích hợp và phát hành

### 24.1. Architecture/API

- [ ] Domain logic nằm trong shared layer khi semantics thực sự dùng chung.
- [ ] Platform SDK chỉ nằm trong adapter/source set/native app.
- [ ] Public facade hẹp và typed.
- [ ] DTO immutable, semantics/nullability rõ.
- [ ] Database entity/internal service không bị export.
- [ ] expect/actual chỉ cho capability nhỏ, có lý do.
- [ ] Interface injection/fake có test.
- [ ] Swift facade cô lập generated framework symbols.
- [ ] Public API revision/deprecation policy có owner.

### 24.2. Type mapping và errors

- [ ] Null vs missing vs empty được phân biệt.
- [ ] Nested generic/unsigned/value class được kiểm export.
- [ ] Enum unknown fallback có policy.
- [ ] Date/Instant/date-only có wire semantics.
- [ ] Decimal/Long/UUID precision đúng.
- [ ] Binary data/file reference có ownership.
- [ ] Expected failures là typed result/code.
- [ ] @Throws chỉ khai báo exception contract có chủ đích.
- [ ] NSError/localized message không dùng làm machine contract.
- [ ] Stack trace/correlation redacted.

### 24.3. Async, Flow và lifecycle

- [ ] Không runBlocking/block UI thread.
- [ ] Suspend bridge có signature được compile verify.
- [ ] Swift Task cancellation nối Kotlin Job khi cần.
- [ ] Durable upload có owner/scope riêng.
- [ ] Flow bridge có initial/replay/backpressure semantics.
- [ ] Subscription cancel/dispose idempotent.
- [ ] Callback terminal exactly once.
- [ ] Callback thread/actor documented.
- [ ] Late callback không update stale screen/account.
- [ ] Retain cycle và listener lifetime được test.

### 24.4. Platform integration

- [ ] Android Keystore/credential adapter được kiểm.
- [ ] iOS Keychain/entitlement/access group được kiểm.
- [ ] Camera/photo picker do native UI sở hữu.
- [ ] File URL/URI lifetime và permission được quản.
- [ ] Permission denied/cancelled/granted mapping rõ.
- [ ] Native navigation/notification/background scheduling có owner.
- [ ] Android/iOS adapter contract suite chạy.
- [ ] No UI/controller stored in shared singleton.

### 24.5. Build và compatibility

- [ ] Kotlin/KGP/Gradle/Xcode/Swift versions được pin.
- [ ] Generated header/API diff được review.
- [ ] Swift compile consumer test pass.
- [ ] Android source/JVM/Native target build pass.
- [ ] XCFramework có device và simulator slices đúng.
- [ ] Linkage/resources/module map đúng.
- [ ] dSYM/R8 mapping đúng artifact.
- [ ] Signing/provenance/checksum đầy đủ.
- [ ] Old offline schema/outbox đọc được.
- [ ] Rollback plan giữ data compatibility.

### 24.6. Data/security

- [ ] Backend authorization là authority.
- [ ] TECH-W không truy cập record TECH-E.
- [ ] Operation ID/idempotency key ổn định qua retry.
- [ ] 21/21 pending records giữ nguyên.
- [ ] 5/5 original media giữ đến canonical ACK.
- [ ] Logout/account switch dọn session/callback đúng.
- [ ] Không log secret/PII/file content.
- [ ] No debug backdoor hoặc test API trong release.

### 24.7. Release decision

- [ ] 48 contract tests API-01..REL-48 có status/evidence.
- [ ] 16 INT gates được owner review.
- [ ] 8 critical operations PASS.
- [ ] 24 device integration cases PASS.
- [ ] No P0/P1 open.
- [ ] iOS device XCFramework slice và signing đã xác minh.
- [ ] Android release build/signing/provenance đã xác minh.
- [ ] Shared API revision và backend schema tương thích.
- [ ] Release owner ký GO/CONDITIONAL GO/NO GO.

### 24.8. Mẫu bàn giao release

~~~text
PROJECT / RELEASE:
  Android applicationId/versionCode:
  iOS Bundle ID/build number:
  shared module/API revision:
  commit / Kotlin / KGP / Gradle / Xcode / Swift:

INTEROP:
  export mechanism / generated API hash:
  public facade / nullability / error mapping:
  suspend / Flow / cancellation contract:
  thread/actor / owner / subscription policy:

PLATFORM:
  Android adapters / minSdk / targetSdk:
  iOS adapters / deployment target:
  XCFramework slices / linkage / resources:
  Keychain/Keystore / file permission:

QUALITY:
  contract test results:
  device integration results:
  critical operation approvals:
  offline records/originals/ACK:
  authorization / privacy / diagnostics:

RELEASE:
  artifact hashes / signing / symbols:
  GO / CONDITIONAL GO / NO GO / BLOCKED:
  release owner / timestamp / evidence:
~~~

Không điền build hash, signing result hoặc PASS giả. Nếu chưa chạy đúng artifact/device, ghi NOT_RUN hoặc BLOCKED.

## 25. Tài liệu chuẩn và tài liệu SDK để đối chiếu

### 25.1. Kotlin Multiplatform và Kotlin/Native

- [Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform.html) — mô hình source sets, targets và code sharing.
- [Kotlin Multiplatform project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html) — source-set hierarchy/project structure.
- [Kotlin/Native Objective-C interop](https://kotlinlang.org/docs/native-objc-interop.html) — framework export, type mapping, naming và exception interop.
- [Kotlin/Native Swift export](https://kotlinlang.org/docs/native-swift-export.html) — hướng Swift export và trạng thái/giới hạn theo compiler.
- [Kotlin/Native memory management](https://kotlinlang.org/docs/native-memory-manager.html) — GC, object sharing và concurrency model.
- [Kotlin/Native concurrency](https://kotlinlang.org/docs/native-concurrency.html) — tài liệu concurrency; đối chiếu trạng thái/phiên bản hiện tại.
- [Kotlin expect/actual declarations](https://kotlinlang.org/docs/multiplatform-expect-actual.html) — platform-specific declarations.
- [Kotlin Gradle plugin](https://kotlinlang.org/docs/multiplatform-dsl-reference.html) — DSL/targets/framework configuration.
- [Kotlin Coroutines and Flow](https://kotlinlang.org/docs/coroutines-flow.html) — coroutine/Flow semantics.
- [kotlinx.coroutines API](https://kotlinlang.org/api/kotlinx.coroutines/) — scope, cancellation, dispatchers và Flow.

### 25.2. Swift và Apple interoperability

- [Apple — Importing Objective-C into Swift](https://developer.apple.com/documentation/swift/importing-objective-c-into-swift) — Objective-C/Swift import behavior.
- [Swift Language Guide — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) — Task, async/await, actor isolation.
- [Apple — AsyncStream](https://developer.apple.com/documentation/swift/asyncstream) — adapting callback events to AsyncSequence.
- [Apple — withCheckedThrowingContinuation](https://developer.apple.com/documentation/swift/withcheckedthrowingcontinuation(_:)) — callback-to-async continuation.
- [Apple — MainActor](https://developer.apple.com/documentation/swift/mainactor) — main actor isolation.
- [Apple — Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/) — strong/weak/unowned references and cycles.
- [Apple — Foundation](https://developer.apple.com/documentation/foundation) — Date, URL, Data, collections và formatter APIs.
- [Apple — PhotosUI](https://developer.apple.com/documentation/photosui) — native photo picker.
- [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain_services) — secure credential storage.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — background scheduling.
- [Apple — Creating a multiplatform binary framework bundle](https://developer.apple.com/documentation/xcode/creating-a-multiplatform-binary-framework-bundle) — XCFramework distribution.
- [Apple — Distributing binary frameworks as Swift packages](https://developer.apple.com/documentation/xcode/distributing-binary-frameworks-as-swift-packages) — Swift Package binary targets.

### 25.3. Android

- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore) — hardware-backed key storage.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore) — preference/data persistence.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — persistent background work.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result) — native picker/permission result handling.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker) — user-selected media access.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture) — UI/domain/data layer boundaries.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel) — UI state owner/lifecycle.

### 25.4. Build, signing và diagnostics

- [Gradle Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html) — Gradle build configuration/execution.
- [Gradle Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — dependency checksums/signatures.
- [Apple Xcode build settings](https://developer.apple.com/documentation/xcode/build-settings-reference) — architecture/deployment/signing configuration.
- [Apple Debugging and symbolication](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report) — crash symbolication.
- [Android R8 retrace](https://developer.android.com/tools/retrace) — obfuscated stack trace mapping.

### 25.5. Điều phải xác minh theo phiên bản

| Thành phần | Cần xác minh |
| --- | --- |
| Kotlin/Native Objective-C export | Type mapping, nullability, naming, @Throws behavior |
| Swift export | Experimental/stable status, supported types và compiler flags |
| Suspend import | Generated completion/async signature và cancellation |
| Flow bridge | Library/plugin version, AsyncSequence mapping và termination |
| Kotlin/Native GC | Runtime version, lifecycle và diagnostics |
| expect/actual | Source-set hierarchy/target plugin APIs |
| Android secure storage | API levels, backup, key invalidation, maintenance status |
| iOS Keychain | Entitlements, accessibility class, access groups |
| XCFramework | Device/simulator slices, linkage, deployment target |
| Xcode/Gradle integration | Generated script/task names theo template/plugin version |
| Swift concurrency | Swift/Xcode version, Sendable/MainActor checks |
| Background work | OS restrictions, permission và delivery guarantees |

Các liên kết trên là **điểm bắt đầu tài liệu chính thức**; không có nghĩa API đã được kiểm trực tuyến ở thời điểm biên soạn hoặc tồn tại trên mọi target. Khi áp dụng, đọc docs đúng Kotlin/KGP/Xcode/Swift/Android version, build một consumer tối thiểu và kiểm generated API thực tế. Đặc biệt, không áp dụng hướng dẫn legacy memory freezing hoặc Swift export experimental vào project mà chưa xác minh toolchain.

## 26. Tổng kết và kết luận

### 26.1. Luồng giao tiếp đề xuất

~~~mermaid
flowchart TD
    A["Native UI action"] --> B["Android ViewModel / Swift facade"]
    B --> C["Typed shared facade"]
    C --> D["Shared use case and domain policy"]
    D --> E["Repository/platform port"]
    E --> F["Android or iOS adapter"]
    F --> G["OS SDK / storage / network"]
    G --> H["Typed result, error or event"]
    H --> I["Map to native UI state"]
    I --> J["Render on Compose / MainActor"]
    C --> K["Async/Flow bridge and cancellation owner"]
    K --> H
~~~

Sơ đồ mô tả dependency và data flow khái quát. Mọi operation phải có owner, typed outcome, cancellation semantics, thread/actor context và resource lifetime.

### 26.2. Bảng chọn abstraction

| Tình huống | Ưu tiên |
| --- | --- |
| Business rule giống nhau trên Android/iOS | commonMain use case |
| Nhiều implementation/fake/runtime config | Interface injection |
| Primitive nhỏ có actual theo target | expect/actual |
| Swift UI cần native async API | Swift facade + verified suspend/callback wrapper |
| Shared progress stream | Flow nội bộ + explicit stream bridge |
| Permission/camera/navigation | Native adapter/UI |
| Secure storage | Platform adapter với typed error/capability |
| Backend payload | Versioned wire DTO, map sang domain |
| Cross-language error | Stable code/result, native localized presentation |
| Framework phát hành độc lập | API/ABI diff, versioning và consumer compile tests |

### 26.3. Những điều phải nhớ

1. **KMP chia sẻ code, không tự thiết kế boundary.** Shared layer cần API facade nhỏ và native adapter có ownership.
2. **Swift gọi Kotlin qua export mechanism đã cấu hình.** Objective-C framework interop và Swift export có behavior khác; inspect generated API.
3. **Type mapping là contract.** Nullability, generic, enum, collection, numeric precision và value/reference semantics phải được kiểm.
4. **Async phải có cancellation owner.** Suspend/Flow không tự động trở thành Swift async/AsyncSequence trong mọi project; nối task cancellation và subscription lifecycle rõ.
5. **Error code ổn định hơn message.** Expected business failures nên typed; @Throws chỉ dùng có chủ đích.
6. **Platform UI và capability có lifecycle riêng.** Camera, permissions, Keychain/Keystore, file URLs, notifications và background scheduling cần native adapter.
7. **Thread-safe không có nghĩa mutable state tự an toàn.** Dùng immutable snapshots, actor/dispatcher và synchronization.
8. **Binary compatibility khác wire compatibility.** Kiểm header/API diff, Swift compile consumer, XCFramework slices, signing và old data.
9. **Backend vẫn là authority cho authorization.** Shared validation không thay owner/tenant checks.
10. **Offline data phải bền qua app lifecycle và version update.** Không xóa original trước canonical ACK.

### 26.4. Kết luận

Giao tiếp giữa lớp dùng chung với Kotlin, Swift hoặc mã nền tảng là bài toán thiết kế contract và ownership. Shared Kotlin nên giữ domain model, validation, use case và policy thật sự dùng chung; Android/iOS adapters sở hữu API hệ thống, permission, secure storage, file lifetime, background scheduling và native UI. Swift gọi shared code qua framework/export mechanism đã được xác minh, với facade xử lý type mapping, nullability, errors, async/Flow và cancellation. Mỗi callback, task, listener và file handle cần owner/lifetime rõ; mỗi UI update phải về đúng main thread/actor. Release cần kiểm generated API/ABI, Swift consumer compile, Android/iOS adapters, binary slices, signing, old persisted data và authorization. **Một shared module chỉ thực sự tích hợp tốt khi hai nền tảng cùng thực thi một domain contract, giữ đúng dữ liệu và quyền truy cập, có cancellation/lifecycle an toàn, đồng thời vẫn cho mỗi nền tảng sở hữu trải nghiệm native của mình.**
