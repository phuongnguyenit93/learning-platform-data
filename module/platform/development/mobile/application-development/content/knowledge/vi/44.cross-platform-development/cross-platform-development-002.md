# Phân biệt chia sẻ logic nghiệp vụ với chia sẻ toàn bộ giao diện

Một ứng dụng di động có thể chạy trên Android và iOS mà vẫn cần hai giao diện native riêng. Ngược lại, một nhóm có thể dùng chung gần như toàn bộ màn hình nhưng phải viết adapter native cho camera, thông báo, quyền truy cập và tác vụ nền. Hai quyết định này thường bị gộp thành câu hỏi “có nên dùng cross-platform không?”, dẫn tới kiến trúc chia sẻ quá nhiều hoặc quá ít.

Bài thuộc chương **Giải pháp đa nền tảng** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá lựa chọn native hay đa nền tảng. Đề bài trực tiếp là **“Phân biệt chia sẻ logic nghiệp vụ với chia sẻ toàn bộ giao diện”**.

> **Quy tắc cốt lõi:** chia sẻ **logic nghiệp vụ** nghĩa là giữ một cách diễn giải thống nhất về dữ liệu, quy tắc và use cases; chia sẻ **toàn bộ giao diện** nghĩa là dùng chung cả cấu trúc màn hình, widget/component, layout và phần lớn hành vi trình bày. Đây là hai trục độc lập. Có thể dùng native UI trên cả hai nền tảng nhưng dùng chung domain logic; cũng có thể dùng chung UI framework nhưng vẫn cần native adapters và platform-specific behavior.

Toàn bộ tên ứng dụng, package, mã giao dịch, dữ liệu và ngưỡng trong bài là **fixture tổng hợp để học tập (synthetic)**. Các đoạn Kotlin/Swift/Flutter/TypeScript là mẫu minh họa, chưa được build hoặc chạy. Bài không khẳng định một framework có thể chia sẻ 100% code hay tự động mang lại trải nghiệm, hiệu năng và khả năng truy cập tương đương trên mọi thiết bị.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **business/domain logic**, application/use-case logic, data/infrastructure adapters, presentation state và UI rendering.
2. Giải thích vì sao **chia sẻ logic nghiệp vụ** không đồng nghĩa phải chia sẻ component, navigation, animation hay design system.
3. Giải thích vì sao **chia sẻ toàn bộ UI** không xóa bỏ nhu cầu hiểu lifecycle, permissions, storage, background work và SDK native.
4. Thiết kế boundary giữa shared core và Android/iOS shell, tránh import platform APIs vào domain.
5. So sánh native apps với shared logic (ví dụ Kotlin Multiplatform), shared UI frameworks (ví dụ Flutter, React Native, .NET MAUI) và hybrid/WebView.
6. Xác định các phần nên chia sẻ: validation, calculations, state transitions, API contracts, sync conflict policy và business invariants.
7. Xác định các phần nên giữ native hoặc có adapter riêng: permission prompts, camera capture, notification scheduling, accessibility, navigation integration và platform lifecycle.
8. Đánh giá mức độ khác nhau giữa Android/iOS theo UX, accessibility, device APIs, performance, offline behavior, team skills và release cadence.
9. Thiết kế một architecture có thể thay đổi mức chia sẻ UI theo từng feature thay vì buộc cả sản phẩm vào một lựa chọn duy nhất.
10. Xây chiến lược unit, contract, integration, UI, device và release testing cho hai nền tảng.
11. Nhận diện các chi phí ẩn của bridge, plugin, build pipeline, framework upgrades, debugging và platform divergence.
12. Đưa ra quyết định có căn cứ bằng prototype/risk matrix/total cost of ownership, không dùng tỷ lệ code dùng chung làm KPI duy nhất.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường”

Ứng dụng **Nhật ký hiện trường** dành cho kỹ thuật viên kiểm tra máy móc. Người dùng tạo ghi chú, chụp ảnh, nhập kết quả kiểm tra, làm việc khi offline, đồng bộ khi mạng trở lại, nhận thông báo lịch kiểm tra và đăng nhập vào tài khoản doanh nghiệp. App cần chạy trên Android và iOS.

### 2.1. Các yêu cầu sản phẩm

| Yêu cầu | Nhu cầu nghiệp vụ | Khác biệt nền tảng có thể ảnh hưởng |
|---|---|---|
| Tạo và sửa ghi chú | Validation, ownership, status transition | Text input, keyboard, focus, accessibility |
| Lưu offline | Không mất draft, idempotent sync | Local database, lifecycle, background execution |
| Chụp ảnh | Lưu attachment và liên kết note | Camera permission, picker, capture UX, media pipeline |
| Đồng bộ | Revision, retry, conflict resolution | Network lifecycle, background limits, secure storage |
| Đăng nhập | Session, token refresh, account isolation | Secure storage, browser-based auth, app links |
| Nhắc lịch | Một schedule có ý nghĩa thống nhất | Notification permission, scheduling policy, OS delivery |
| Hỗ trợ trợ năng | Người dùng có thể hoàn thành tác vụ | Screen reader, focus order, dynamic type, semantics |
| Phát hành | Cùng nghiệp vụ, hai store pipelines | Signing, entitlements, build variants, review |

### 2.2. Fixture tổng hợp để phân tích kiến trúc

| Thuộc tính | Giá trị |
|---|---|
| Android application ID | `com.example.fieldjournal` |
| iOS bundle ID | `com.example.fieldjournal.ios` |
| Shared note ID | `NOTE-204` |
| Account scope | `ACCOUNT-A` |
| Offline operation | `OP-204` |
| Initial revision | `41` |
| Server revision sau sync | `42` |
| Nội dung status | `DRAFT → SUBMITTED` |
| Feature | `inspection-notes` |

Hai ứng dụng phải cùng hiểu `NOTE-204` thuộc `ACCOUNT-A`, operation `OP-204` chỉ được áp dụng một lần và revision `42` là kết quả server xác nhận. Nhưng Android có thể dùng Compose, iOS dùng SwiftUI/UIKit; hai màn hình có thể khác cách trình bày bàn phím, sheet, navigation và camera mà vẫn tuân cùng nghiệp vụ.

### 2.3. Câu hỏi kiến trúc

1. Rule “không thể submit note thiếu thiết bị, ngày kiểm tra và ít nhất một kết quả” có nên copy trong hai app?
2. UI nhập ngày/giờ, permission camera và navigation có cần giống pixel-by-pixel?
3. Offline conflict policy nên được viết một lần hay tự phát triển hai lần?
4. Nếu Android cần widget khác iOS để phù hợp platform convention, shared UI có còn là mục tiêu bắt buộc?
5. Khi một native API thay đổi, ai sở hữu adapter và contract của shared core?

Đáp án không nằm ở việc mọi thứ phải giống nhau. Hãy tìm **invariant nghiệp vụ phải nhất quán** và **hành vi giao diện phải phù hợp platform**.

## 3. Mô hình khái niệm: hai trục chia sẻ độc lập

### 3.1. Chia sẻ logic nghiệp vụ là chia sẻ ý nghĩa

Logic nghiệp vụ trả lời:

- Một note hợp lệ khi nào?
- Ai được sửa note nào?
- Status nào được chuyển sang status nào?
- Khi hai bản sửa xung đột, policy chọn merge hay yêu cầu người dùng?
- Retry có thể áp dụng một operation bao nhiêu lần?
- Tính tổng, thuế, quota, thời hạn hoặc eligibility ra sao?
- Khi nào một tác vụ được xem là hoàn tất?

Nếu cùng một rule được triển khai riêng trên Android và iOS, hai code paths có thể lệch nhau sau vài lần thay đổi. Một shared domain/use-case module có thể cung cấp **một nguồn thực thi và một bộ tests** cho các invariant chung.

### 3.2. Chia sẻ UI là chia sẻ cách người dùng tương tác

UI gồm nhiều hơn màu sắc và nút bấm:

- Component tree/widget hierarchy.
- Layout constraints, responsive/adaptive behavior.
- Navigation stack, modal/sheet behavior.
- Input focus, keyboard, selection, gestures.
- Animation, transition, scroll behavior.
- Accessibility semantics, screen reader order và dynamic type.
- Loading, empty, error, retry và offline states.
- System bars, safe areas, back behavior và OS conventions.

Shared UI framework thường cho phép tái sử dụng một phần lớn cây giao diện, nhưng **không bảo đảm** mọi behavior đều giống native hoặc mọi API platform đều được bao bọc giống nhau.

### 3.3. Ma trận hai trục

| | UI riêng native | UI dùng chung |
|---|---|---|
| **Business logic riêng** | Hai app native tách biệt hoàn toàn | Shared UI nhưng business rules bị duplicate ở app/backend |
| **Business logic dùng chung** | Shared domain + Compose/SwiftUI/UIKit | Shared domain + shared widget/component framework |

Ô **shared business logic + native UI** thường phù hợp khi nghiệp vụ cần thống nhất nhưng trải nghiệm platform có khác biệt đáng kể. Ô **shared business logic + shared UI** phù hợp khi UI patterns tương đồng, team có kỹ năng framework và platform adapters được quản lý tốt.

Ô **shared UI + duplicate business logic** có thể khiến một app trông giống nhau nhưng gửi dữ liệu/ra quyết định khác nhau. Ô **tách cả hai** vẫn hợp lý khi hai sản phẩm thực sự có mục tiêu, dữ liệu và release ownership khác nhau.

### 3.4. Không có tỷ lệ chia sẻ tối ưu cho mọi dự án

Một sản phẩm có thể chia sẻ:

- Hầu hết domain/use cases và data contracts.
- Một phần design tokens, icons, typography và content rules.
- Một số UI components thuần trình bày.
- Một số screens có tương tác đơn giản.
- Không chia sẻ camera/permission flow hoặc navigation shell.

Một sản phẩm khác có thể chia sẻ nhiều UI hơn. **Tỷ lệ dòng code** không đo đúng chất lượng kiến trúc: một plugin native nhỏ nhưng cực kỳ rủi ro có thể quan trọng hơn hàng nghìn dòng layout dùng chung.

## 4. Phân lớp kiến trúc: nơi nào chia sẻ, nơi nào phụ thuộc platform

### 4.1. Một cách chia lớp thực dụng

| Lớp | Trách nhiệm | Mức chia sẻ thường hợp lý |
|---|---|---|
| Domain | Entities, invariants, policies, calculations | Cao nếu nghiệp vụ giống nhau |
| Application/use cases | Orchestration, state transitions, workflows | Cao, qua interfaces |
| Data contracts | DTO mapping, serialization rules, API schemas | Cao nếu contract chung |
| Repository interfaces | Abstraction đọc/ghi | Cao |
| Data adapters | SQLite/Room/Core Data/Keychain/secure storage | Thường native hoặc framework-specific |
| Platform services | Camera, permissions, notifications, OS lifecycle | Adapter riêng |
| Presentation state | Screen state, validation result, actions | Có thể chia sẻ theo độ tương đồng |
| UI components/layout | Rendering, gestures, accessibility, navigation | Tùy framework và UX |
| App shell | Startup, deep links, OS integration, app lifecycle | Thường có phần native |
| Build/release | Signing, provisioning, store packaging | Riêng theo platform |

Không phải mọi module shared đều phải chạy trên mọi thread/runtime. Phải chỉ rõ concurrency, cancellation, ownership, memory management và error mapping ở boundary.

### 4.2. Sơ đồ shared core và hai native shells

```mermaid
flowchart TB
  subgraph Android["Android application"]
    AUI["Compose / Android Views"]
    AAD["Android adapters\nCamera, permissions, WorkManager"]
    AUI --> AAD
  end
  subgraph IOS["iOS application"]
    IUI["SwiftUI / UIKit"]
    IAD["iOS adapters\Camera, permissions, BGTaskScheduler"]
    IUI --> IAD
  end
  AAD --> CORE["Shared domain + use cases\nValidation, note rules, sync policy"]
  IAD --> CORE
  CORE --> REPO["Repository interfaces"]
  REPO --> API["Backend API / local persistence adapters"]
```

Sơ đồ thể hiện **logic chung được gọi từ hai app**, không bắt buộc hai UI giống nhau. Adapter thật có thể được đặt ở native module và implement interface theo dependency injection. Domain không cần biết một Android `Activity` hoặc iOS `UIViewController` tồn tại.

### 4.3. Sơ đồ shared UI và platform services

```mermaid
flowchart TB
  UI["Shared UI framework\nScreens, widgets, navigation, UI state"]
  DOMAIN["Shared business logic\nEntities, use cases, validation"]
  BRIDGE["Platform interface / plugin boundary"]
  ANDROID["Android native services\nPermissions, camera, notifications"]
  IOS["iOS native services\nPermissions, camera, notifications"]
  API["Backend and storage"]
  UI --> DOMAIN
  UI --> BRIDGE
  DOMAIN --> API
  BRIDGE --> ANDROID
  BRIDGE --> IOS
```

Shared UI không có nghĩa bỏ Android/iOS services. Khi plugin thiếu chức năng, cần adapter native; khi framework nâng cấp, boundary phải có tests để phát hiện contract drift.

### 4.4. Dependency direction

Một dependency rule dễ kiểm:

1. Domain không import Android/iOS UI frameworks.
2. Use case phụ thuộc repository/service interfaces.
3. Platform adapters implement interfaces.
4. UI gọi use cases qua state holder/view model/controller phù hợp runtime.
5. Backend vẫn là authority cho permission, ownership, revision và business rules cần bảo vệ.

Không để shared module gọi `UIApplication.shared`, `Context`, `Activity`, `UIView` hoặc `BuildContext` làm dependency trực tiếp trong domain. Nếu shared UI framework cần context, giữ ở presentation/platform boundary.

## 5. Phân biệt rule nghiệp vụ và quy tắc trình bày

### 5.1. Cùng một kết quả nghiệp vụ có thể có hai UI

Ví dụ status `SUBMITTED`:

- Android có thể hiển thị một status chip trong toolbar và action menu.
- iOS có thể hiển thị status trong navigation title/subtitle và toolbar menu.
- Cả hai đều phải cho biết note đã gửi, không cho submit lại nếu operation đã được xác nhận.
- Backend vẫn kiểm revision/ownership, không tin trạng thái UI.

**Business invariant:** không thể submit một note thiếu các field bắt buộc. **Presentation choice:** lỗi xuất hiện inline, trong summary banner hay focus vào field đầu tiên là quyết định UX/platform.

### 5.2. Phân loại ví dụ

| Quy tắc | Business logic? | UI/platform concern? |
|---|---|---|
| Note phải thuộc account hiện tại | Có | UI chỉ phản ánh access denied |
| Submit cần thiết bị và kết quả | Có | Field layout/validation focus khác nhau |
| Revision phải tăng theo server policy | Có | UI hiển thị conflict |
| Retry dùng cùng idempotency key | Có | UI có thể dùng native progress indicator |
| Nút back đóng sheet hay pop screen | Không phải domain invariant | Có |
| Camera permission cần giải thích trước prompt | Policy chung có thể share; OS prompt adapter riêng | Có |
| iOS safe area/Android edge-to-edge | Không | Có |
| Locale format ngày | Domain có thể giữ date type; presentation format theo locale | Có |
| Quota còn 3 ảnh | Rule limit là business | Picker layout/permission native |
| Offline badge/empty state | State meaning có thể share | Rendering/navigation tùy platform |

### 5.3. Một rule có thể cần cả shared policy và native implementation

Ví dụ permission camera:

- **Product policy chung:** chỉ xin camera khi user chủ động chọn chụp ảnh; nếu từ chối, cho phép tiếp tục ghi chú và chọn ảnh từ thư viện theo policy.
- **Android adapter:** kiểm permission state, request runtime permission, xử lý rationale/denied/permanently denied theo OS.
- **iOS adapter:** kiểm authorization status, gọi system request, xử lý restricted/denied và Settings path.
- **UI:** giải thích mục đích, đưa user đến Settings hoặc fallback, theo platform convention.

Shared code có thể quản lý state machine `NOT_REQUESTED → REQUESTING → GRANTED/DENIED/RESTRICTED`, nhưng native adapter phải chuyển đúng trạng thái OS và không giả có cùng quyền giữa hai nền tảng.

## 6. Chọn chiến lược kiến trúc trước khi chọn framework

### 6.1. Năm phương án thường gặp

| Phương án | Chia sẻ logic | Chia sẻ UI | Đặc trưng |
|---|---|---|---|
| Native riêng | Thấp hoặc qua API/contracts | Không | Tối đa tự do native, hai implementation cần đồng bộ |
| Native UI + shared logic | Cao | Không hoặc một ít component | Domain chung, UX platform-specific |
| Shared UI + shared logic | Cao | Cao | Một UI codebase chính, native plugins/adapters |
| Hybrid/WebView | Tùy web architecture | UI web dùng chung | Phù hợp content/workflow web-like, native integration cần kiểm |
| Chia sẻ theo feature | Chọn lọc | Chọn lọc | Mix native/shared theo rủi ro và nhu cầu từng feature |

Không có một phương án “cross-platform” duy nhất. Các sản phẩm có thể tiến hóa từ shared domain sang một số shared screens sau khi có evidence, hoặc ngược lại tách một feature quan trọng thành native.

### 6.2. Khi native UI + shared logic phù hợp

Chọn hướng này khi:

- App cần trải nghiệm khác nhau theo navigation/back behavior hoặc interaction conventions.
- Accessibility và system integrations cần kiểm soát chi tiết.
- Camera, media, Bluetooth, background tasks, widgets hoặc extensions chiếm tỷ trọng lớn.
- Hai đội có năng lực Android/iOS native nhưng muốn chia sẻ rule/validation/sync.
- Business logic thay đổi thường xuyên và phải giữ một nguồn đúng.
- Native release/build pipelines đã ổn định, shared UI không mang lại đủ lợi ích.

Đổi lại, UI screens và presentation state có thể có duplication; cần design system, UX specs và cross-platform acceptance tests để tránh hai app lệch nghiệp vụ.

### 6.3. Khi shared UI + shared logic phù hợp

Có thể chọn khi:

- Screen flows và component behavior tương đối giống nhau.
- Team có kỹ năng và khả năng duy trì framework lâu dài.
- Plugin/SDK cho thiết bị và enterprise services đã được kiểm chứng.
- Accessibility, localization, keyboard, navigation và performance đạt yêu cầu trên cả hai OS.
- Product cần cập nhật đồng thời, ít platform-specific UI.
- Có chiến lược native escape hatch và ownership cho plugins.

Không chọn chỉ vì demo ban đầu nhanh. Hãy prototype feature rủi ro cao như camera, background sync, auth, offline persistence, notification và accessibility trước khi cam kết kiến trúc toàn sản phẩm.

### 6.4. Khi hybrid/WebView phù hợp

Hybrid có thể phù hợp với nội dung, biểu mẫu, workflow gần web, dashboard hoặc đội đã có web platform. Cần đánh giá:

- Offline behavior và local data access.
- Camera/media upload và large files.
- Native navigation, keyboard và accessibility.
- Deep links, authentication callback và secure storage.
- WebView lifecycle/process termination.
- Performance của scroll/animation/data-heavy screens.
- App Store/Play policies và yêu cầu native capability.

Không gọi mọi WebView app là “native-like” mà không đo trên thiết bị mục tiêu.

### 6.5. Chia sẻ theo feature để tránh quyết định toàn cục

Ví dụ:

| Feature | Hướng có thể chọn | Lý do |
|---|---|---|
| Note validation/status rules | Shared domain | Invariant phải giống |
| Offline sync/conflict policy | Shared core + platform storage adapters | Policy chung, persistence khác |
| Settings/about/help | Shared UI | Flow đơn giản, ít native dependency |
| Camera capture | Native adapter/UI | Permission, capture UX, media APIs |
| Inspection calendar | Có thể shared logic, UI chọn theo platform | DST/business rule chung, picker behavior khác |
| Navigation shell | Native | Back/scene/navigation conventions |
| Report dashboard | Shared UI hoặc web content | Phụ thuộc chart/accessibility/performance |

Kiến trúc theo feature cần giữ một design system/contract chung; tránh để mỗi feature tự chọn framework mà không có quy tắc dependency/build ownership.

## 7. Shared business logic: cách thiết kế core có thể kiểm thử

### 7.1. Chọn invariant trước khi chọn ngôn ngữ

Một shared core nên được xác định bằng **quy tắc sản phẩm**, không bằng danh sách class muốn gom vào một module. Với `NOTE-204`, các invariant minh họa:

1. Note phải có owner scope.
2. Note chỉ submit khi có asset/device reference, inspection date và ít nhất một result hợp lệ.
3. Note đã submit không thể submit lại bằng cùng revision.
4. Một operation ID chỉ được server áp dụng một lần.
5. Conflict phải trả về trạng thái rõ, không tự ghi đè bản mới hơn.
6. Retry không tạo duplicate attachment hay note.
7. Không gửi dữ liệu của account A vào session B.

Những rule này phải được thực thi ở nơi có authority phù hợp. Shared client logic giúp hai UI nhất quán và báo lỗi sớm; **backend vẫn phải xác minh** các điều kiện quan trọng về quyền, ownership, revision và dữ liệu tin cậy.

### 7.2. Kotlin domain model thuần, không phụ thuộc Android

```kotlin
data class InspectionNote(
    val noteId: String,
    val ownerScope: String,
    val equipmentId: String?,
    val inspectionDate: String?,
    val resultCodes: List<String>,
    val status: NoteStatus,
    val revision: Long
)

enum class NoteStatus {
    DRAFT,
    SUBMITTED
}

sealed interface SubmitError {
    data object MissingOwner : SubmitError
    data object MissingEquipment : SubmitError
    data object MissingInspectionDate : SubmitError
    data object MissingResults : SubmitError
    data object AlreadySubmitted : SubmitError
}

fun validateSubmit(note: InspectionNote): SubmitError? {
    if (note.ownerScope.isBlank()) return SubmitError.MissingOwner
    if (note.equipmentId.isNullOrBlank()) return SubmitError.MissingEquipment
    if (note.inspectionDate.isNullOrBlank()) {
        return SubmitError.MissingInspectionDate
    }
    if (note.resultCodes.isEmpty()) return SubmitError.MissingResults
    if (note.status == NoteStatus.SUBMITTED) {
        return SubmitError.AlreadySubmitted
    }
    return null
}
```

Đoạn này chỉ minh họa **pure business validation**; production nên dùng kiểu `LocalDate`/date-only thay vì String, normalize result codes, validate owner qua authenticated context và kiểm revision server-side. Domain model không biết một Android `Activity` hoặc iOS `UIViewController` tồn tại.

### 7.3. Use case phụ thuộc interface, không phụ thuộc database cụ thể

```kotlin
interface NoteRepository {
    suspend fun find(noteId: String, ownerScope: String): InspectionNote?
}

interface SubmitGateway {
    suspend fun submit(
        note: InspectionNote,
        operationId: String,
        expectedRevision: Long
    ): SubmitOutcome
}

sealed interface SubmitOutcome {
    data class Accepted(
        val newRevision: Long,
        val committedAtUtc: String
    ) : SubmitOutcome
    data object Conflict : SubmitOutcome
    data object Unauthorized : SubmitOutcome
}

class SubmitInspectionNote(
    private val notes: NoteRepository,
    private val gateway: SubmitGateway
) {
    suspend operator fun invoke(
        noteId: String,
        ownerScope: String,
        operationId: String
    ): Result<SubmitOutcome> {
        val note = notes.find(noteId, ownerScope)
            ?: return Result.failure(IllegalStateException("NOT_FOUND"))
        val error = validateSubmit(note)
        if (error != null) {
            return Result.failure(IllegalArgumentException(error.toString()))
        }
        return Result.success(
            gateway.submit(note, operationId, note.revision)
        )
    }
}
```

Đây là mẫu Kotlin coroutine, chưa compile; production cần typed error thay `IllegalStateException`, cancellation semantics, idempotency persistence và xử lý network/auth. Ý quan trọng là use case phụ thuộc **interface**, không trực tiếp tạo Android Retrofit/Room hoặc iOS URLSession/Core Data.

### 7.4. Unit tests chỉ cần shared runtime

```kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class SubmitValidationTest {
    private fun validDraft() = InspectionNote(
        noteId = "NOTE-204",
        ownerScope = "ACCOUNT-A",
        equipmentId = "PUMP-2",
        inspectionDate = "2026-03-29",
        resultCodes = listOf("PASS"),
        status = NoteStatus.DRAFT,
        revision = 41
    )

    @Test fun validDraftCanPassLocalValidation() {
        assertNull(validateSubmit(validDraft()))
    }

    @Test fun emptyResultsCannotBeSubmitted() {
        val invalid = validDraft().copy(resultCodes = emptyList())
        assertEquals(
            SubmitError.MissingResults,
            validateSubmit(invalid)
        )
    }

    @Test fun submittedNoteCannotBeSubmittedAgain() {
        val submitted = validDraft().copy(status = NoteStatus.SUBMITTED)
        assertEquals(
            SubmitError.AlreadySubmitted,
            validateSubmit(submitted)
        )
    }
}
```

Các tests là **mẫu chưa chạy**. Chúng chứng minh pure validation logic trong fixture nếu được thực thi, không chứng minh server auth/revision/operation dedup. Cần contract/integration tests cho gateway và repository riêng.

### 7.5. Native UI có thể gọi cùng domain contract

Android Compose có thể hiển thị `MissingResults` dưới field result và focus field đó; iOS SwiftUI/UIKit có thể đưa accessibility focus vào validation summary hoặc field tương ứng. Hai màn hình chuyển cùng một domain error code thành trải nghiệm native.

```text
Android:
  user taps Submit
  -> SubmitInspectionNote(...)
  -> shared validation result
  -> Compose state maps error to field + semantics

iOS:
  user taps Submit
  -> same domain/use-case contract
  -> same validation result
  -> SwiftUI/UIKit state maps error to native accessibility focus
```

Không share nguyên một `UIAlertController` hoặc Compose `Snackbar` object qua shared domain. Share **meaningful error code/data**, để UI từng platform quyết định presentation.

### 7.6. Khi shared logic viết bằng Kotlin Multiplatform

Kotlin Multiplatform có thể chia sẻ `commonMain` cho domain/use cases và đưa phần implementation platform-specific vào source sets tương ứng. Ứng dụng Android có thể gọi code Kotlin trực tiếp; iOS tích hợp framework/API được export theo cách cấu hình dự án. Cần tính:

- API shared được export có ergonomic cho Swift hay không.
- Coroutine/Flow cancellation và mapping sang Swift concurrency/observation.
- Exceptions/generic types/collections có bridge behavior thế nào.
- Binary framework packaging, Xcode integration và debug symbols.
- Native dependency adapters, threading và memory/lifecycle.
- Cấu hình build/test cho từng target.

KMP **không bắt buộc chia sẻ UI**. Có thể giữ Compose/Android Views và SwiftUI/UIKit. Cũng không có nghĩa mọi thư viện JVM có thể dùng trong common source; chỉ dùng APIs/libraries hỗ trợ target tương ứng.

## 8. Shared UI: điều gì thực sự được dùng chung?

### 8.1. Shared UI có nhiều lớp

Một framework shared UI thường quản lý:

1. **Component tree:** text, buttons, fields, lists, dialogs.
2. **Layout:** constraints, spacing, responsive rules.
3. **Rendering:** text shaping, image decoding, compositing.
4. **Interaction:** gestures, keyboard, focus, selection.
5. **Navigation:** routes, stack, modals, deep links integration.
6. **State presentation:** loading/empty/error/success.
7. **Accessibility bridge:** semantics và native accessibility APIs.
8. **Platform embedding:** system bars, back gesture, lifecycle, notifications.

Không nên gộp “UI dùng chung” với “một ảnh screenshot giống hệt”. Cần kiểm behavior, accessibility và hệ điều hành, không chỉ pixel output.

### 8.2. UI có thể dùng chung nhưng shell vẫn native

Ví dụ shared screen `InspectionForm` có thể render các field và validation chung. Nhưng app shell vẫn có:

- Android `Activity` lifecycle, intent filters, back dispatcher.
- iOS `Scene` lifecycle, universal links, navigation container.
- Native permission/camera adapter.
- Native secure storage.
- OS-specific background scheduling.
- Store signing, entitlements và app extensions.

Shared UI framework được host trong app platform; **app không thoát khỏi mô hình vòng đời của OS**.

### 8.3. Design system không đồng nghĩa shared UI framework

Hai native apps có thể chia sẻ:

- Design tokens (color, typography scale, spacing).
- Icon assets và illustrations.
- Content guidelines/error wording.
- Component specs/states.
- Accessibility acceptance criteria.
- Screenshot/interaction test cases.

Nhưng implementation có thể là Compose components và SwiftUI/UIKit components. Đây vẫn là **chia sẻ hệ thống thiết kế**, không phải một UI runtime.

### 8.4. Giữ platform affordances

Ví dụ:

| Tương tác | Android convention có thể dùng | iOS convention có thể dùng |
|---|---|---|
| Back | System back gesture/button và back dispatcher | Navigation stack/back gesture |
| Modal | Dialog/BottomSheet theo pattern app | Sheet/presentation controller |
| Permission | Runtime permission + rationale | System authorization prompt + Settings |
| Date/time | Native picker/Material pattern | Native picker/Calendar behavior |
| Haptic | Android haptics APIs | UIKit/Core Haptics |
| Share | Android Sharesheet | UIActivityViewController/ShareLink |

Không phải mọi app cần UI khác nhau, nhưng nếu user kỳ vọng behavior platform, cố làm giống pixel có thể làm app kém tự nhiên. Ngược lại, không tạo hai UX khác nhau chỉ để “trông native” nếu workflow cần nhất quán và không có lý do.

### 8.5. Accessibility là phép thử shared UI

Một shared UI screen phải được test trên:

- Android TalkBack và iOS VoiceOver.
- Dynamic Type/font scaling và display size.
- Focus order, keyboard traversal, switch control.
- Contrast, semantic labels, roles, states và hints.
- Error announcements và focus management.
- Touch target, gestures và alternative actions.
- RTL layout và localization.

Một framework có accessibility bridge không tự bảo đảm component tùy chỉnh có semantics đúng. Các nút icon-only, custom canvas/chart và gesture-only interaction thường cần platform-aware work.

## 9. Frameworks: lựa chọn theo kiến trúc, không theo nhãn

### 9.1. Native Android + native iOS

**Chia sẻ:** API contracts, backend, test fixtures, design specs, có thể shared library/domain qua module độc lập. **UI:** hai implementation native.

Phù hợp khi native integration, platform conventions, accessibility, performance hoặc app extensions là yêu cầu trọng tâm. Chi phí là phải duy trì hai UI codebases và kiểm soát divergence.

### 9.2. Kotlin Multiplatform

KMP thường được dùng để chia sẻ domain/data/business logic trong khi giữ native UI. Cũng có thể kết hợp shared UI technologies, nhưng đây là lựa chọn bổ sung riêng. Đánh giá Swift interop, concurrency, dependency availability, build complexity và team ownership.

### 9.3. Flutter

Flutter thường cung cấp shared widget/UI rendering model và Dart business/presentation code. Platform plugins/platform channels kết nối native capabilities. Cần đánh giá:

- Widget behavior và platform adaptation.
- Rendering/accessibility semantics.
- Plugin maintenance/native escape hatches.
- App size/startup/performance trên thiết bị mục tiêu.
- Build/release integration và debugging khi lỗi nằm ở native plugin.

Flutter có thể chia sẻ nhiều UI, nhưng OS permission, native notification, background execution, signing và store rules vẫn cần hiểu riêng.

### 9.4. React Native

React Native dùng React/JavaScript/TypeScript để xây UI và kết nối native platform capabilities qua hệ thống native modules/runtime. Cần đánh giá:

- New Architecture/native module support theo phiên bản dự án.
- JS/native boundary và async event behavior.
- Plugin compatibility, native dependencies và build configuration.
- UI/accessibility behavior, startup/memory/performance.
- TypeScript contracts và validation ở runtime.
- Debugging khi lỗi phát sinh giữa JS, native module và OS lifecycle.

Không giả JavaScript types tự validate payload từ server; schema validation/domain invariants vẫn phải rõ.

### 9.5. .NET MAUI

.NET MAUI cho phép chia sẻ C#/.NET code và UI abstractions cho nhiều nền tảng, đồng thời tích hợp platform APIs/handlers. Cần kiểm:

- Native handler customization.
- Platform-specific lifecycle, permissions và entitlements.
- Package ecosystem và version support.
- UI/accessibility performance trên các device class.
- Build/signing/release pipeline cho iOS/Android.

Một control abstraction chung không xóa các khác biệt giữa native widgets và OS versions.

### 9.6. Hybrid/WebView

WebView thường chia sẻ HTML/CSS/JavaScript UI. Native host đảm nhiệm app shell, bridge, secure storage/permissions và deep links. Rủi ro cần prototype:

- Offline cache/data persistence và process termination.
- Web-to-native bridge security, origin validation, message schemas.
- File/camera upload và media lifecycle.
- Accessibility, keyboard, selection, text scaling.
- Startup/rendering, scroll performance và memory.
- Navigation/back/gesture consistency.

Không expose một generic bridge cho mọi JavaScript message có thể gọi arbitrary native actions. Chỉ publish capability cụ thể, validate schema và authorize ở native/server boundary.

### 9.7. Bảng tóm tắt

| Hướng | Logic chung | UI chung | Native escape hatch | Cần chú ý |
|---|---|---|---|---|
| Native + shared core | Có thể cao | Không | Trực tiếp | Hai UI và acceptance tests |
| Kotlin Multiplatform | Có thể cao | Không bắt buộc | Platform source sets/native UI | Swift interop/build |
| Flutter | Có thể cao | Thường cao | Plugins/platform channels | Widget/rendering/accessibility |
| React Native | Có thể cao | Thường cao | Native modules | JS/native boundary/version |
| .NET MAUI | Có thể cao | Thường cao | Handlers/platform APIs | Control behavior/build |
| WebView hybrid | Tùy web core | Web UI cao | Native bridge | Offline/security/performance |

Tên framework không quyết định mức chia sẻ thực tế; **architecture và boundary của ứng dụng** mới quyết định.

## 10. Ví dụ shared UI nhưng vẫn có platform adapters

### 10.1. Shared UI không nên gọi native APIs tùy tiện

Một screen chụp ảnh có thể hiển thị cùng action `Capture photo` trên hai nền tảng. Nhưng implementation nên gọi một interface mô tả capability:

```text
interface CameraCapture {
    fun currentAvailability(): CameraAvailability
    suspend fun capture(): CaptureResult
}

sealed result:
    Captured(localAssetReference)
    PermissionDenied
    Restricted
    Cancelled
    Failed(recoverableReason)
```

Shared UI render state và quyết định bước tiếp theo; Android/iOS adapter thực hiện permission request, picker/camera invocation, media URI/URL và lifecycle callbacks. Interface không nên trả một Android `Uri` hoặc iOS `UIImage` trực tiếp vào domain chung nếu cần portability; hãy định nghĩa một **asset abstraction** và để adapter mapping.

### 10.2. Flutter: widget gọi platform service abstraction

Ví dụ Dart pseudo-code:

```dart
abstract interface class CameraGateway {
  Future<CameraAvailability> availability();
  Future<CaptureResult> capture();
}

class InspectionPhotoController {
  InspectionPhotoController(this.camera);
  final CameraGateway camera;

  Future<CaptureResult> addPhoto() async {
    final state = await camera.availability();
    if (state != CameraAvailability.available) {
      return CaptureResult.unavailable(state);
    }
    return camera.capture();
  }
}
```

Đây là **pseudo-code**, chưa phải plugin implementation. Một Flutter Android implementation và iOS implementation có thể cùng tuân `CameraGateway`, nhưng cách xin permission và trình bày Settings/restricted state khác nhau. UI chung không tự làm hai OS cấp quyền như nhau.

### 10.3. React Native/TypeScript: contract có runtime validation

```typescript
type CaptureResult =
  | { kind: "captured"; assetRef: string }
  | { kind: "permissionDenied" }
  | { kind: "restricted" }
  | { kind: "cancelled" }
  | { kind: "failed"; code: string };

interface CameraGateway {
  capture(): Promise<CaptureResult>;
}

async function addInspectionPhoto(
  camera: CameraGateway
): Promise<CaptureResult> {
  const result = await camera.capture();
  return validateCaptureResultAtRuntime(result);
}
```

TypeScript union types giúp compile-time modeling, nhưng native module/JSON boundary có thể trả payload bất kỳ. Cần runtime schema validation và không cho UI gọi native capability ngoài allowlist. `assetRef` là opaque reference theo scope của app, không phải path tùy ý được phép đọc.

### 10.4. Native adapter phải có lifecycle ownership

Camera picker hoặc permission prompt có thể bị gián đoạn khi:

- App chuyển background/foreground.
- Activity/scene bị recreate hoặc process bị kill.
- Người dùng mở Settings rồi quay lại.
- Account switch xảy ra trong khi capture.
- Camera bị app khác giữ hoặc thiết bị không có capability.

Adapter phải phục hồi/cancel operation theo lifecycle và xác minh owner/session khi result quay về. Shared screen cần xử lý `Cancelled`, `PermissionDenied`, `Unavailable`, `Failed` như trạng thái bình thường; không giữ loading vô hạn vì plugin callback không tới.

### 10.5. Một capability, nhiều implementation

| Capability contract | Android implementation | iOS implementation |
|---|---|---|
| Camera capture | CameraX/system picker/approved library | AVFoundation/PHPicker/system picker |
| Secure secret storage | Android Keystore-backed solution | Keychain |
| Notification schedule | Android notification/alarm APIs | UserNotifications |
| Background sync | WorkManager/appropriate OS APIs | BGTaskScheduler/background URLSession as applicable |
| Deep links | App links/intent filters | Universal links/custom URL schemes |
| Share/export | Android Sharesheet/Storage Access Framework | ShareLink/UIActivityViewController/document picker |

Đây là ví dụ capability categories, không phải yêu cầu chọn một API cụ thể. Quyền, API availability, privacy disclosures và OS policies cần kiểm theo app deployment targets.

## 11. State management và navigation: dùng chung semantics, không ép cùng lifecycle

### 11.1. Presentation state nên mô tả ý nghĩa

Một form note có thể dùng các states:

```text
InspectionFormState:
  Loading
  Ready(note, validationErrors, pendingChanges)
  Saving(operationId)
  OfflineSaved(localRevision)
  Syncing(operationId)
  Submitted(serverRevision, committedAt)
  Conflict(localCopy, serverCopy)
  RecoverableError(reason)
  AccessDenied
```

State này có thể được dùng chung hoặc được map từ shared use case. Nhưng cách hiển thị:

- Android có thể dùng snackbar và inline field errors.
- iOS có thể dùng banner, toolbar state và focus/scroll behavior.
- Shared UI có thể render cùng state với platform-specific styling/semantics.

Không để state machine domain phụ thuộc widget đang mounted hoặc một Activity/Scene cụ thể.

### 11.2. State transitions cần deterministic

Ví dụ:

```mermaid
stateDiagram-v2
  [*] --> Loading
  Loading --> Ready: local note loaded
  Ready --> OfflineSaved: save locally
  Ready --> Saving: submit requested
  Saving --> Submitted: server receipt
  Saving --> Conflict: revision mismatch
  Saving --> RecoverableError: retryable failure
  OfflineSaved --> Syncing: connectivity and policy allow
  Syncing --> Submitted: receipt persisted
  Syncing --> Conflict: server conflict
  RecoverableError --> Saving: explicit retry
  Conflict --> Ready: user resolves merge
```

Các transitions nghiệp vụ cần có một nguồn logic chung hoặc contract thống nhất. UI platform có thể chọn animation, focus và transition presentation, nhưng không được đưa `Conflict` thành `Submitted`.

### 11.3. Navigation là nơi platform behavior thường khác

Không nhất thiết share toàn bộ navigation stack:

- Android back button/gesture có semantics theo navigation destination và modal state.
- iOS swipe-back và navigation bar có behavior riêng.
- Deep links phải xác thực route, account/session và authorization.
- Modal dismissal có thể khác khi keyboard mở hoặc form dirty.
- App process restoration có thể phục hồi route nhưng không được phục hồi secret/auth state một cách thiếu kiểm soát.

Có thể chia sẻ **route intents** (ví dụ `OpenNote(NOTE-204)`) và access policy; mỗi app native map intent sang navigation framework của nó.

### 11.4. Một navigation intent contract

```kotlin
sealed interface AppIntent {
    data object OpenHome : AppIntent
    data class OpenNote(val noteId: String) : AppIntent
    data class OpenInspection(val equipmentId: String) : AppIntent
}

fun authorizeIntent(
    intent: AppIntent,
    authenticatedOwner: String?
): Boolean {
    return authenticatedOwner != null
}
```

Đây là ví dụ rất đơn giản; production phải kiểm resource ownership và authorization ở server/repository, không coi `authenticatedOwner != null` là đủ để mở mọi note. Mục đích là share **ý nghĩa route**, còn native router xử lý back stack, animation và deep-link lifecycle.

### 11.5. Account isolation không phải UI concern

Khi user logout `ACCOUNT-A`, login `ACCOUNT-B`:

1. Cancel hoặc fence requests/outbox callbacks thuộc A.
2. Xóa/invalidate in-memory presentation state chứa dữ liệu A.
3. Repository chỉ truy vấn dữ liệu B theo authorized scope.
4. Không cho native adapter result cũ gắn vào form B.
5. Server xác minh owner trên mọi operation.
6. Shared domain nhận owner context có thẩm quyền; không lấy owner ID từ widget input.

Shared business rules giúp enforce consistent checks nhưng không thay secure storage, authentication và backend authorization.

## 12. Offline-first và đồng bộ: nơi chia sẻ logic đem lại lợi ích lớn

### 12.1. Chia sẻ policy, adapter có thể khác

Offline-first thường có nhiều invariant phức tạp:

- Draft phải được persist trước khi báo “đã lưu”.
- Operation có idempotency key ổn định.
- Server revision không được giả định theo device clock.
- Retry/backoff không tạo duplicate.
- Conflict policy nhất quán.
- Account scope được fence.
- Attachment upload có checksum/reference và trạng thái riêng.

Những policy này phù hợp để chia sẻ nếu Android/iOS cùng backend contract. Local DB, file access, background scheduling và secure storage vẫn có thể dùng native/framework adapters.

### 12.2. Sơ đồ sync shared policy và native workers

```mermaid
flowchart TB
  UIA["Android UI"] --> CORE["Shared sync coordinator / policy"]
  UII["iOS UI"] --> CORE
  CORE --> OUTBOX["Owner-scoped outbox contract"]
  OUTBOX --> ADAPTERA["Android persistence + WorkManager adapter"]
  OUTBOX --> ADAPTERI["iOS persistence + background execution adapter"]
  ADAPTERA --> API["Backend idempotent API"]
  ADAPTERI --> API
  API --> RECEIPT["Authoritative receipt + revision"]
  RECEIPT --> CORE
```

Shared coordinator có thể quyết định operation ordering/retry policy, nhưng việc OS cho chạy background khi nào là platform-specific. Không hứa hai nền tảng thực thi job ở cùng thời điểm.

### 12.3. Sync state contract

```text
PENDING_LOCAL
  -> QUEUED
  -> IN_FLIGHT
  -> ACKNOWLEDGED
  -> CONFLICT
  -> RETRYABLE_FAILURE
  -> PERMANENT_FAILURE / ACTION_REQUIRED
```

Các trạng thái và transitions phải được định nghĩa chính xác. Ví dụ HTTP 202 có thể chỉ là `ACCEPTED`, chưa phải `ACKNOWLEDGED` nếu server chưa trả final revision/receipt. Shared UI có thể trình bày cùng state semantics nhưng notification/toast khác platform.

### 12.4. Repository abstraction không ép cùng local database

| Interface | Android adapter ví dụ | iOS adapter ví dụ |
|---|---|---|
| Note repository | Room/SQLite hoặc storage framework đã chọn | Core Data/SwiftData/SQLite hoặc storage framework đã chọn |
| Outbox | Transactional local table | Transactional local store |
| Secure credentials | Keystore-backed secure storage | Keychain |
| Attachment files | App-private files/content URI mapping | App container/security-scoped URLs |
| Background execution | WorkManager/OS-appropriate APIs | BGTaskScheduler/background URLSession as appropriate |

Không expose Room entity/Core Data managed object vào shared domain. Dùng immutable domain model và mapping layer. Chú ý transaction boundaries, database migration, file lifetime và process death.

### 12.5. Conflict resolution là business policy

Ví dụ:

```text
Local NOTE-204 revision 41:
  result = PASS
  comment = "Pressure stable"

Server NOTE-204 revision 42:
  result = NEEDS_REPAIR
  comment = "Pressure outside range"

Shared policy:
  detect revision mismatch
  preserve both versions
  return Conflict(local, server)
  require explicit resolution if fields cannot be safely merged
```

Không tự `last-write-wins` theo timestamp client. Android và iOS phải cho cùng một conflict classification; UI có thể dùng native diff/merge editor khác nhau. Backend là authority cho revision và owner.

### 12.6. Shared logic cần test với adapter thật

Pure unit tests có thể test merge rules, nhưng cần integration tests cho:

- Crash sau local DB commit nhưng trước enqueue.
- Process kill khi request đang in-flight.
- ACK response mất sau server commit.
- File upload hoàn tất nhưng note operation chưa commit.
- Account switch trước callback.
- Storage migration khi nâng app.
- Background task bị OS trì hoãn.
- Retry cùng operation key.

Nếu chỉ test shared coordinator bằng fake repository, chưa chứng minh Room/Core Data adapters đảm bảo transaction semantics giống nhau.

## 13. Permission và platform capabilities: share policy, không share giả lập OS

### 13.1. Permission là state machine của từng OS

| Trạng thái product | Android có thể trả | iOS có thể trả |
|---|---|---|
| Chưa hỏi | Not requested | Not determined |
| Được phép | Granted | Authorized |
| Từ chối | Denied; có thể cần rationale/Settings | Denied |
| Bị giới hạn | Theo permission/service/OS state | Restricted hoặc limited tùy capability |
| Capability không có | Hardware/service unavailable | Hardware/service unavailable |

Tên và behavior cụ thể phụ thuộc capability/OS version. Đừng normalize mọi trạng thái thành một boolean `hasPermission` nếu UI cần giải thích denied vs restricted vs limited.

### 13.2. Shared policy có thể quyết định khi nào xin quyền

Ví dụ:

1. App không xin camera khi mới startup.
2. User chọn “Chụp ảnh” thì giải thích mục đích nếu phù hợp.
3. Native adapter kiểm trạng thái hiện tại.
4. Nếu chưa hỏi, gọi system request đúng một lần theo lifecycle.
5. Nếu từ chối, cho phép lưu note không có ảnh hoặc chọn file nếu policy cho phép.
6. Nếu cần mở Settings, native app dùng cách điều hướng đúng OS.
7. Khi quay lại, adapter đọc lại permission state; không tin state cache cũ.

Shared UI có thể hiển thị copy chung nhưng prompt system vẫn do OS tạo. Không tự vẽ một dialog giống system permission prompt để lừa người dùng.

### 13.3. Không xin quyền quá sớm

Một shared UI app có thể vô tình xin cùng lúc camera, location, notifications, photo library khi user vừa mở app. Đây là quyết định product/UX tệ dù code reuse cao. Xin theo **ngữ cảnh tính năng**, giải thích lợi ích và cung cấp fallback. Permission flow phải được review trên từng platform, kể cả app đã từ chối quyền và chuyển sang Settings.

### 13.4. Notification và background work khác nhau

Shared business rule có thể xác định reminder nào cần tạo và occurrence ID nào đã gửi; Android/iOS adapter phải:

- Kiểm notification authorization.
- Áp dụng exact/inexact scheduling rules/OS constraints.
- Reconcile pending requests khi schedule đổi.
- Tránh gửi duplicate khi app resume/retry.
- Không giả OS chắc chắn chạy background đúng giờ.

Đừng biến `scheduleReminder(Instant)` thành một interface chung rồi bỏ mất ý nghĩa wall-clock recurrence, DST, permission và delivery uncertainty.

## 14. Performance và trải nghiệm người dùng

### 14.1. Chia sẻ code không đồng nghĩa chia sẻ chi phí runtime

Một shared UI framework có thể thay rendering stack, memory behavior, startup path hoặc bridge overhead. Một shared business module nhỏ có thể gần như không ảnh hưởng UI performance. Đo trên thiết bị thật:

- Cold/warm startup và first usable frame.
- Screen transition, scrolling, animation frame pacing.
- Memory high-water mark và image decoding.
- CPU/battery/network khi background.
- Large list, chart, camera preview và media upload.
- Text input/keyboard responsiveness.
- Accessibility traversal/semantic tree.

Không suy performance từ emulator hoặc demo một màn hình tĩnh.

### 14.2. UI nặng và native escape hatch

Nếu một feature dùng camera preview, map, video, AR, complex chart hoặc native extension, shared UI framework có thể cần native view embedding/plugin. Kiểm:

- Input/output coordinate mapping.
- Gesture arbitration giữa parent scroll và embedded view.
- Lifecycle attach/detach/dispose.
- Memory ownership và image/video resources.
- Accessibility tree integration.
- Rotation/resizing/background/resume.

Một native view embed không phải thất bại của cross-platform; nó là một boundary có chủ đích. Rủi ro là khi plugin trở thành phần cốt lõi không có owner/test matrix.

### 14.3. Không tối ưu “ít code” bằng cách tạo nhiều bridge calls

Ví dụ UI shared gọi native API 200 lần để lấy từng dòng metadata có thể tạo overhead và lifecycle complexity. Hãy thiết kế coarse-grained capability calls, batch data, cancellation và errors. Nhưng cũng không gom một API khổng lồ khó test. Boundary tốt có semantics ổn định và payload có version/schema.

### 14.4. Startup và lazy initialization

Không khởi tạo mọi plugin, camera, analytics, notification và database migration trên main/UI thread chỉ vì shared app startup có một bootstrap file. Phân biệt:

- Bắt buộc trước khi render app shell.
- Có thể lazy khi feature mở.
- Có thể initialize async/background theo lifecycle.
- Cần chờ permission/user interaction.

Shared UI framework cũng cần startup profiling; plugin registration có thể làm app chậm hoặc crash trước khi màn hình đầu tiên xuất hiện.

## 15. Accessibility, localization và adaptive UI

### 15.1. Accessibility phải được kiểm trên hai OS

Một shared component có thể render cùng label nhưng semantic tree khác giữa Android/iOS. Đừng chỉ test “nút có text”:

- TalkBack/VoiceOver có đọc đúng role, label, value, state và hint không?
- Focus có đi đúng thứ tự khi keyboard mở không?
- Error mới có được thông báo và focus tới vị trí cần sửa không?
- Dynamic Type/font scale lớn có cắt nội dung hoặc làm action mất khỏi viewport không?
- Switch Control/keyboard navigation có thể thao tác mọi chức năng không?
- Gesture có alternative action không?
- Chart/canvas/image có mô tả nội dung quan trọng không?

Nếu shared UI framework có semantic API, vẫn cần device tests trên từng OS. Một button custom được vẽ bằng canvas có thể trông đúng nhưng không xuất hiện như một control cho screen reader.

### 15.2. Localization không chỉ dịch chuỗi

Các quy tắc có thể chia sẻ:

- Message keys và product terminology.
- Pluralization intent/translation catalog contract.
- Validation codes.
- Date/number/currency domain types.
- RTL acceptance requirements.

Phần format và native text behavior có thể khác:

- Locale settings và calendar preferences.
- Number/date/currency formatting.
- Font fallback, line breaking, text shaping.
- Dynamic Type/font scale.
- Keyboard layout và IME behavior.
- VoiceOver/TalkBack pronunciation.

Không nối chuỗi theo kiểu `"You have " + count + " notes"`; dùng localization message có plural rules. Đừng giả locale hiện tại luôn bằng ngôn ngữ của account.

### 15.3. Responsive/adaptive layout

Một UI dùng chung phải thích ứng với:

- Compact phone, large phone, tablet và foldable.
- Portrait/landscape và window resizing.
- Split-screen/multi-window nếu platform hỗ trợ.
- Safe areas, system bars và keyboard insets.
- Dynamic Type/font scale và display size.
- External keyboard và pointer input.

Không dùng một breakpoint cố định từ iPhone mockup để kết luận mọi Android tablet đều giống nhau. Hãy định nghĩa **layout intent** (single-pane/two-pane, minimum content width) và kiểm device classes thật.

### 15.4. Design tokens có thể chia sẻ, nhưng semantic color cần giữ ý nghĩa

Ví dụ shared tokens:

```text
spacing.small = 8
spacing.medium = 16
spacing.large = 24
semantic.success = SuccessColorToken
semantic.warning = WarningColorToken
semantic.error = ErrorColorToken
typography.body = BodyTextToken
```

Token là contract về ý nghĩa; mapping màu cụ thể có thể theo dark/light mode, contrast và platform appearance. Không để shared UI hardcode màu đỏ/xanh cho mọi trạng thái mà không xét color blindness/contrast.

## 16. Kiểm thử theo nhiều lớp: shared code không làm mất platform matrix

### 16.1. Ma trận kiểm thử

| Lớp test | Phần chính | Ví dụ evidence |
|---|---|---|
| Shared unit | Domain invariants, validation, calculations, state transitions | Test report từ shared module |
| Shared use-case | Workflow orchestration, cancellation, retry policy | Fake repository/gateway |
| Contract/schema | API request/response, serialization, error mapping | Golden fixtures/schema validation |
| Adapter integration | Room/Core Data, secure storage, native services | Integration run trên platform |
| UI component | Rendering, focus, validation, accessibility | Component tests từng framework |
| End-to-end | Login, create note, offline, sync, conflict | Android/iOS device flows |
| Performance | Startup, scroll, memory, media, background | Baseline theo device class |
| Release | Signing, entitlements, store build, upgrade/migration | Artifact metadata/release checks |

Shared unit test pass không chứng minh native adapters hoặc UI đã pass. Tương tự, một UI screenshot test pass không chứng minh business rule phía server đúng.

### 16.2. Kiểm thử domain một lần, contract trên cả hai clients

Nếu shared module chứa `validateSubmit`, một bộ unit tests có thể xác minh implementation chung. Nhưng cần contract tests đảm bảo:

- Android adapter map API 409 conflict thành domain `Conflict`.
- iOS adapter map cùng response thành cùng domain result.
- Null/missing fields không được biến thành empty success ở một nền tảng.
- Timestamp, enum và decimal precision không bị mapping khác.
- Serialization không thay đổi semantics khi app nâng version.

Nếu business logic duplicate, phải có cùng test vectors chạy trên hai implementation; nhưng vẫn còn nguy cơ hai code paths khác behavior giữa các test cases chưa được viết.

### 16.3. Test matrix theo platform và lifecycle

| Kịch bản | Android | iOS |
|---|---|---|
| Cold start sau cài mới | Có | Có |
| Resume sau OS kill | Có | Có |
| Permission grant/deny/revoke | Có | Có |
| Offline draft/process death | Có | Có |
| Background sync bị trì hoãn | Có | Có |
| Account switch khi request in-flight | Có | Có |
| Deep link chưa đăng nhập | Có | Có |
| Keyboard/font scaling/screen reader | TalkBack | VoiceOver |
| Camera picker cancel/limited access | Có | Có |
| Upgrade DB schema từ bản cũ | Có | Có |
| App store signed release build | Play artifact | App Store/TestFlight artifact |

Các kịch bản có thể dùng cùng fixture, nhưng không dùng chung một test runner để giả định native lifecycle giống nhau.

### 16.4. Visual regression cần acceptance criteria, không chỉ ảnh

Screenshot tests hữu ích cho layout/visual consistency, nhưng có thể fail do font/OS rendering và có thể pass dù focus/accessibility sai. Kết hợp:

- Screenshot/visual snapshots trên OS versions được hỗ trợ.
- Semantic tree assertions.
- Interaction/navigation tests.
- Keyboard and focus tests.
- Manual accessibility review cho flows quan trọng.
- Localization/RTL and text expansion tests.

Nếu hai UI cố ý khác nhau, dùng **platform-specific expected snapshots** và shared acceptance criteria; không ép ảnh Android bằng iOS pixel output.

### 16.5. Test shared UI framework plugin boundary

Với mỗi plugin:

- Plugin version và native SDK version có được pin/ghi lại?
- Permission state changes có được trả về đúng không?
- Cancel/timeout/process death có làm Promise/continuation bị treo?
- Native object/resource có được dispose?
- Error code có ổn định qua platform?
- Background callback có được dispatch đúng executor/thread?
- New architecture/bridge changes có ảnh hưởng?

Plugin phải có owner, compatibility matrix và plan khi maintainer ngừng hỗ trợ.

### 16.6. Test upgrade và migration

App mobile sống lâu trên thiết bị. User có thể nhảy từ build rất cũ lên build mới, offline vài tuần rồi mới mở. Test:

- Local DB migrations trên cả platform.
- Serialized shared domain models cũ.
- Pending outbox operations schema cũ.
- Attachment paths/URI permissions sau upgrade.
- Shared framework/plugin registration changes.
- Account/session restoration.
- Background task bị OS trì hoãn.
- App downgrade policy nếu store/internal distribution cho phép.

Đừng chỉ test fresh install trên emulator rồi kết luận release an toàn.

## 17. Build, CI/CD và phát hành: hai pipeline vẫn tồn tại

### 17.1. Shared source không làm artifact giống nhau

Android và iOS vẫn có:

- Application/package IDs và bundle IDs.
- Signing keys/certificates/profiles.
- Entitlements, manifest, privacy declarations.
- Build flavors/configuration và environment variables.
- Native dependencies/plugins.
- Store packaging, review và staged release controls.
- Crash/performance symbol upload.

Một shared UI/business repo có thể dùng chung CI orchestration nhưng cần platform-specific jobs và signing controls. Không lưu signing secrets trong shared code hoặc plugin configuration công khai.

### 17.2. Release train có thể độc lập

Nếu Android build 4.7.0 và iOS build 4.6.2 phát hành khác ngày:

- API contracts phải backward-compatible với cả hai.
- Shared domain schema changes cần rollout strategy.
- Feature flags phải có platform/build targeting rõ.
- Backend không giả hai client version được nâng đồng thời.
- Migration phải support old client/outbox đang pending.
- Dashboard phải ghi platform/build khi so crash/behavior.

Shared UI codebase không có nghĩa store review/rollout hoàn tất cùng thời điểm.

### 17.3. Chiến lược versioning shared core

Với shared library:

1. Version API của shared module hoặc lock dependency theo release.
2. Tránh breaking changes đột ngột cho một app đang release chậm hơn.
3. Có contract tests cho Swift/native consumers.
4. Ghi exact source revision/shared artifact version vào build metadata.
5. Kiểm symbol/debugging cho production crash.
6. Có rollback/feature flag nếu shared logic gây regression.

Nếu shared code là monorepo package, vẫn cần release ownership và compatibility matrix. Nếu code nằm hai repo, cần publish artifact và kiểm dependency updates.

### 17.4. Build matrix và trách nhiệm

| Job | Android | iOS |
|---|---|---|
| Compile shared code | Target Android | Target iOS framework |
| Native compile | Gradle/Android toolchain | Xcode/Swift toolchain |
| Unit tests | Shared + Android-specific | Shared + iOS-specific |
| Integration tests | Emulator/device/services | Simulator/device/services |
| Signing | Keystore/signing config | Certificates/profiles/entitlements |
| Packaging | APK/AAB theo distribution | IPA/archive theo distribution |
| Symbols | Mapping files/native symbols | dSYM |
| Store delivery | Play Console flow | App Store Connect flow |

Các lệnh và phiên bản toolchain phụ thuộc dự án; bài không giả định một cấu hình CI cụ thể.

## 18. Team ownership và tổng chi phí sở hữu

### 18.1. Ai sở hữu shared core?

Trước khi chia sẻ code, cần chỉ rõ:

- Team nào quyết định domain contract?
- Ai review breaking changes?
- Ai sửa shared module khi Android và iOS cần behavior mới?
- Ai sở hữu native adapters/plugins?
- Ai xử lý issue chỉ xảy ra trên một OS?
- Ai duy trì CI, dependency updates và framework upgrades?
- Ai chịu trách nhiệm accessibility/security/privacy?

Shared code không phải “code của tất cả nên không ai sở hữu”. Phải có maintainer và SLA triage.

### 18.2. Total cost of ownership (TCO)

Đừng chỉ so thời gian viết màn hình đầu tiên. Tổng chi phí nên tính:

```text
TCO over product lifetime =
  initial implementation
  + native/platform adapters
  + CI and signing pipelines
  + testing and device coverage
  + framework/plugin maintenance
  + debugging and incident response
  + accessibility/localization work
  + OS/API migration
  + release coordination
  + future team onboarding
```

Shared UI có thể giảm duplicate screen work nhưng tăng plugin/framework costs. Native UI có thể tốn hai lần implementation nhưng giảm friction với native features. Shared business logic có thể giảm rule divergence mà không buộc UI runtime. Cần ước lượng bằng feature thật, không dựa brochure.

### 18.3. Chi phí ẩn cần hỏi

| Chi phí | Câu hỏi |
|---|---|
| Framework upgrades | Có thể nâng khi OS mới ra không? Ai xử lý breaking changes? |
| Native plugins | Maintainer active? Có fallback/escape hatch? |
| Debugging | Có symbol/source map và repro native được không? |
| Accessibility | Có đủ API semantics? Có team test riêng? |
| Background work | Framework có expose đầy đủ lifecycle/OS constraints? |
| Offline persistence | Transaction, migrations và large attachments được bảo đảm thế nào? |
| Security | Bridge/serialization/storage có audit được không? |
| Release | Một platform có thể bị block bởi build target khác không? |
| Hiring/onboarding | Team tìm được skillset và duy trì lâu dài? |
| Product evolution | Native feature mới có thể được tích hợp mà không rewrite? |

### 18.4. Đừng dùng “% shared code” làm mục tiêu đơn

Một báo cáo 85% shared code không nói:

- Phần 15% còn lại có chứa camera/auth/security/background critical path không.
- Hai nền tảng có accessibility parity không.
- Có duplicate business rules ngoài module shared không.
- Có plugin bị fork không ai maintain không.
- Có phải workaround để ép UI giống nhau không.
- Cost của framework upgrade có tăng không.

Chỉ số hữu ích hơn: defect divergence giữa platform, lead time feature, crash/performance, test coverage theo risk, plugin health, release cadence và maintenance effort.

## 19. Khung quyết định kiến trúc theo yêu cầu sản phẩm

### 19.1. Đặt câu hỏi theo rủi ro

1. Business rules có giống nhau hoàn toàn không? Nếu có, shared core có giá trị.
2. UI flows có thực sự tương đồng không, hay chỉ giống screenshot?
3. Platform-specific APIs chiếm bao nhiêu critical workflows?
4. Accessibility và native conventions có phải acceptance requirement?
5. Offline/background guarantees cần tới mức nào?
6. Team có native expertise và cross-platform expertise nào?
7. Build/release/QA infrastructure đã có chưa?
8. Có thể prototype plugin/critical flows trước khi quyết định không?
9. Khi framework không hỗ trợ một feature, native escape hatch có khả thi?
10. Tổng chi phí 2–3 năm có thấp hơn và rủi ro có chấp nhận được?

### 19.2. Ví dụ scorecard minh họa

Các điểm 1–5 dưới đây là **ví dụ giả định cho fixture Nhật ký hiện trường**, không phải benchmark phổ quát:

| Tiêu chí | Trọng số | Native UI + shared logic | Shared UI + shared logic |
|---|---:|---:|---:|
| Platform-specific camera/background | 5 | 5 | 3 |
| Business rules consistency | 5 | 5 | 5 |
| Native accessibility/UX control | 4 | 5 | 3 |
| UI similarity/simple workflows | 3 | 3 | 5 |
| Existing team native skills | 4 | 5 | 3 |
| Plugin/framework maintenance capacity | 4 | 4 | 3 |
| Release pipeline maturity | 3 | 4 | 3 |

Không cộng điểm máy móc rồi chọn phương án cao nhất. Trọng số phải do stakeholders thống nhất; tiêu chí hard requirement (ví dụ accessibility hoặc background behavior) có thể là **gate**, không được bù bằng điểm rẻ ở UI similarity.

### 19.3. Quyết định cho fixture Nhật ký hiện trường

Một lựa chọn hợp lý để **prototype**:

- Chia sẻ domain/use cases cho note validation, status transitions, idempotent sync và conflict policy.
- Giữ Room/SQLite hoặc data adapter phù hợp Android; giữ storage adapter phù hợp iOS.
- Giữ camera, permissions, notifications và background execution là native adapters.
- Dùng native navigation shell và form UI để tôn trọng keyboard/accessibility.
- Có thể chia sẻ design tokens, content specs và một số UI components thuần.
- Sau khi đo mức trùng UI ở các màn hình settings/help/dashboard, cân nhắc shared UI cho đúng feature đó.

Đây là **giả thuyết kiến trúc**, cần prototype, team review và test trên device trước khi commit toàn dự án. Nếu sản phẩm thực tế có form đơn giản, ít native integration và UI rất giống nhau, shared UI có thể hợp lý hơn.

### 19.4. Decision record nên ghi gì?

```text
ADR: MOBILE-CROSS-PLATFORM-001
Context:
  two mobile platforms, shared note workflow, offline sync,
  camera, permissions, background tasks, enterprise accounts

Decision:
  share domain/use-case logic
  keep platform adapters and native app shells
  evaluate shared UI per feature after prototype

Drivers:
  invariant consistency, native UX/accessibility,
  offline reliability, team skills, maintenance cost

Alternatives:
  two fully native implementations
  shared UI + shared logic
  hybrid WebView

Risks:
  native UI duplication, shared-core API/interop,
  platform-specific persistence and release pipelines

Validation:
  prototype camera, offline sync, account switch,
  accessibility, startup/performance, CI signing

Review trigger:
  feature mix or team capacity changes materially
```

ADR trên chỉ là mẫu; một quyết định thật cần owners, date, status, measurable acceptance criteria và evidence.

## 20. Bài thực hành tổng hợp: chọn boundary cho Nhật ký hiện trường

### 20.1. Quy ước chung

Bạn là technical lead cho Android/iOS của ứng dụng **Nhật ký hiện trường**. Hai app dùng cùng backend và phục vụ cùng quy trình kiểm tra máy móc. Product muốn giảm duplication nhưng phải giữ offline reliability, quyền truy cập, camera và accessibility. Các nhánh A–L dưới đây là **tình huống độc lập**, không cộng các effort points thành một dự án chung.

Hãy phân loại mỗi yêu cầu thành:

- **SHARED DOMAIN:** invariant/use case có thể thực thi một lần.
- **SHARED CONTRACT:** schema/API/error semantics dùng chung.
- **PLATFORM ADAPTER:** native capability hoặc storage/lifecycle boundary.
- **NATIVE UI:** UI riêng theo OS.
- **SHARED UI:** widget/component/screen tree có thể dùng chung.
- **DECISION NEEDED:** cần prototype/acceptance evidence trước khi chọn.

Không giả một feature chỉ có thể nằm trong một nhóm; ví dụ permission camera có policy chung, native adapter và UI riêng.

### 20.2. Nhánh A — Validation submit

**Đề:** Android và iOS đều yêu cầu note có thiết bị, ngày kiểm tra và ít nhất một result trước khi submit. Mỗi app hiện tự viết validation riêng. Nên chia sẻ gì?

**Tự đối chiếu:** Chia sẻ **domain validation/error codes** và tests. UI từng platform map lỗi sang field focus, accessibility announcement, summary banner hoặc inline message. Backend vẫn validate ownership/revision và các rule có ảnh hưởng bảo mật. Không share widget chỉ để share rule.

### 20.3. Nhánh B — Camera permission và capture

**Đề:** Một shared UI screen cần chụp ảnh. Android và iOS có authorization states, picker behavior và media references khác nhau. Nên dùng một implementation?

**Tự đối chiếu:** Share **product policy và capability contract**, viết Android/iOS adapters riêng; có thể share UI action/state presentation nếu behavior tương đồng. Native adapter xử lý permission, lifecycle, cancellation và file/asset mapping. Không trả trực tiếp Android `Uri`/iOS `UIImage` vào domain chung nếu cần portability.

### 20.4. Nhánh C — Offline sync

**Đề:** Hai app đều tạo note offline, retry khi mạng trở lại, dùng revision và idempotency. Database/OS background APIs khác nhau. Chia sẻ phần nào?

**Tự đối chiếu:** Share state transitions, operation identity, retry/conflict policy và API contract. Local database, transactional outbox, file handling và OS background scheduling là adapters theo platform/framework. Cần integration tests riêng trên Android/iOS.

### 20.5. Nhánh D — Settings/help screens

**Đề:** Settings/help/about có flow và nội dung giống nhau, ít OS integration, accessibility đã được test trong framework. Có thể dùng shared UI không?

**Tự đối chiếu:** Đây là ứng viên shared UI tốt nếu prototype xác minh dynamic type, screen reader, navigation/back, localization và layout. App shell vẫn native. Không suy từ một screenshot tĩnh.

### 20.6. Nhánh E — Navigation shell

**Đề:** Android dùng back dispatcher/gesture, iOS dùng navigation stack/swipe-back; một framework có thể render chung các màn hình. Có nên ép một navigation implementation?

**Tự đối chiếu:** Share route intents, authorization và deep-link semantics; native navigation shell có thể phù hợp hơn. Nếu dùng shared navigation, phải chứng minh behavior với OS back, modal, keyboard, process restoration và accessibility trên cả hai.

### 20.7. Nhánh F — Camera preview và xử lý ảnh lớn

**Đề:** Feature cần camera preview liên tục, crop, rotate, compress và upload ảnh lớn. Shared UI framework cần embedded native view/plugin.

**Tự đối chiếu:** Prototype trên thiết bị thật; có thể giữ capture/media pipeline native và share metadata/domain contracts. Đánh giá lifecycle, resource disposal, coordinate mapping, accessibility, memory và background upload. Một native escape hatch có chủ đích không đồng nghĩa kiến trúc thất bại.

### 20.8. Nhánh G — Shared design system

**Đề:** Product muốn cùng màu, typography, spacing và icon nhưng cho phép mỗi OS có navigation/modal conventions khác nhau.

**Tự đối chiếu:** Chia sẻ **design tokens, component specs, content và acceptance criteria**; implementation Compose/SwiftUI/UIKit riêng. Đây là shared design system, không bắt buộc shared UI runtime.

### 20.9. Nhánh H — Team chỉ có web developers

**Đề:** Đội có kinh nghiệm TypeScript/web nhưng ít native expertise. App cần login, secure storage, camera, offline sync, notifications và background work.

**Tự đối chiếu:** React Native/WebView có thể giảm learning curve ở UI, nhưng cần đầu tư native ownership/consulting cho security, permissions, storage, background, signing và plugins. Đừng coi TypeScript types là runtime validation hoặc bỏ native build/release expertise. Prototype critical paths trước.

### 20.10. Nhánh I — Shared UI nhưng business rules duplicate

**Đề:** Một UI codebase gọi Android service và iOS service; mỗi service tự tính quota và quyết định submit eligibility. Có thể gọi đây là chia sẻ toàn bộ ứng dụng không?

**Tự đối chiếu:** UI dùng chung nhưng business logic **vẫn bị duplicate**. Cần chuyển invariant vào shared domain hoặc backend authority, chuẩn hóa contract và test parity. Shared UI không tự tạo business consistency.

### 20.11. Nhánh J — Native UI nhưng rule lệch

**Đề:** Android cho submit note thiếu result; iOS chặn submit. UI khác nhau có hợp lý không?

**Tự đối chiếu:** Đây là business divergence nếu rule là cùng một invariant. Share rule/contract hoặc cùng test vectors, sửa cả hai implementation. UI khác nhau vẫn được phép, nhưng kết quả nghiệp vụ phải nhất quán.

### 20.12. Nhánh K — Performance và accessibility

**Đề:** Shared UI giúp tái sử dụng screen nhưng camera preview lag và VoiceOver không đọc custom chart. Team muốn giữ framework để giảm code.

**Tự đối chiếu:** Acceptance requirements quan trọng hơn tỷ lệ shared code. Có thể dùng native view cho camera/chart, sửa semantics hoặc tách feature native. Đo startup/frame pacing/memory và test VoiceOver/TalkBack. Chỉ giữ shared UI khi các giới hạn được khắc phục và có owner.

### 20.13. Nhánh L — Quyết định bằng prototype

**Đề:** Team chưa biết chọn native UI + shared logic hay shared UI + shared logic. Hãy chọn ba prototype có giá trị thông tin cao nhất.

**Tự đối chiếu:** Một bộ prototype tốt có thể gồm:

1. **Offline note sync + account switch:** kiểm domain policy, persistence adapters, retry và owner fencing.
2. **Camera permission/capture + media upload:** kiểm native APIs/plugins, lifecycle và file boundary.
3. **Complex form/accessibility/navigation:** kiểm shared UI framework với keyboard, TalkBack/VoiceOver, dynamic type và back behavior.

Đo thời gian triển khai, defect rate, performance, test effort, native escape-hatch cost và developer experience. Chọn theo evidence; không chỉ demo happy path.

### 20.14. Phiếu ghi kết quả thực hành

```text
STUDY: CROSS-PLATFORM-002
SCENARIO: [A-L]
DATA: SYNTHETIC

Business invariants:
  [...]
Shared contracts:
  [...]
Native/platform capabilities:
  [...]
UI sharing candidate:
  [...]
Accessibility/performance risks:
  [...]
Offline/security/release risks:
  [...]

Prototype/evidence:
  unit tests: NOT_RUN in this lesson
  Android device tests: NOT_RUN
  iOS device tests: NOT_RUN
  production API/store: NOT_RUN

Decision:
  [...]
Trade-offs and owner:
  [...]
Review trigger:
  [...]
```

Không chấm điểm dựa trên việc chọn framework nào. Điểm nằm ở cách xác định invariant, boundary, risks, evidence và chi phí duy trì.

## 21. Ma trận 80 ca kiểm thử kiến trúc đa nền tảng

Các mã **`XPL-01…XPL-80`** là **test designs chưa được thực thi**. Mỗi ca cần ghi app build, OS version, framework/plugin versions, fixture, expected/observed, run ID, evidence và reviewer. Trạng thái mặc định của bảng là **NOT_RUN**; không đánh PASS chỉ vì expected result đã được viết.

### 21.1. Shared domain và business invariants (XPL-01…XPL-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPL-01** | Note hợp lệ trên Android/iOS cùng fixture | Cùng domain validation result | Shared logic |
| **XPL-02** | Thiếu equipment ID | Cùng error code trên hai clients | Validation |
| **XPL-03** | Thiếu inspection date | Cùng error code, UI map phù hợp | Validation |
| **XPL-04** | Không có result code | Không submit trên cả hai | Invariant |
| **XPL-05** | Note đã SUBMITTED được submit lại | Cùng rule reject/idempotent handling | State |
| **XPL-06** | Account A truy cập note của B | Deny ở repository/backend, không tin UI | Authorization |
| **XPL-07** | Server revision thay đổi | Cả hai clients map conflict giống nhau | Contract |
| **XPL-08** | Operation ID retry cùng payload | Không tạo duplicate server operation | Idempotency |
| **XPL-09** | Cùng operation ID nhưng payload khác | Server reject/conflict theo contract | Integrity |
| **XPL-10** | Empty/unknown result code | Validation nhất quán và versioned | Domain |
| **XPL-11** | Decimal/quantity boundary | Cùng precision/rounding semantics | Math |
| **XPL-12** | Business rule mới trong shared core | Cả hai app dùng đúng version artifact | Versioning |
| **XPL-13** | Shared module throws typed domain error | Native mapping không mất meaning | Error mapping |
| **XPL-14** | Cancellation giữa use case | Không commit trạng thái giả | Concurrency |
| **XPL-15** | Shared logic không import platform UI | Architecture dependency test pass | Boundary |
| **XPL-16** | Server từ chối unauthorized operation | Cả hai hiển thị access state, không fake success | Security |

### 21.2. Shared UI và platform behavior (XPL-17…XPL-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPL-17** | Shared form render compact Android phone | Layout không overflow | UI |
| **XPL-18** | Shared form render iPhone compact size | Layout/keyboard usable | UI |
| **XPL-19** | Android back khi modal mở | Modal dismiss theo app policy | Navigation |
| **XPL-20** | iOS swipe-back trên navigation stack | Navigation state nhất quán | Navigation |
| **XPL-21** | Android keyboard mở trên form dài | Focus/scroll không che submit | Input |
| **XPL-22** | iOS keyboard mở trên form dài | Focus/scroll không che submit | Input |
| **XPL-23** | Screen reader Android | Label/role/state/focus đúng | Accessibility |
| **XPL-24** | Screen reader iOS | Label/role/state/focus đúng | Accessibility |
| **XPL-25** | Font scaling lớn Android | Không mất action/content | Accessibility |
| **XPL-26** | Dynamic Type lớn iOS | Layout reflows, action accessible | Accessibility |
| **XPL-27** | RTL locale | Layout/order/alignment hợp lệ | Localization |
| **XPL-28** | Text expansion 40% | Không clipping/overlap | Localization |
| **XPL-29** | Shared icon-only button | Accessible label và hint | Semantics |
| **XPL-30** | Custom chart/canvas | Semantic alternative cho screen reader | Semantics |
| **XPL-31** | Dark mode/high contrast | Semantic colors đạt contrast | Theme |
| **XPL-32** | Tablet/foldable/window resize | Adaptive layout theo constraints | Adaptive UI |

### 21.3. Native adapters, permissions và lifecycle (XPL-33…XPL-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPL-33** | Android camera permission granted | Adapter trả Captured/available đúng | Permission |
| **XPL-34** | iOS camera permission authorized | Adapter trả cùng capability meaning | Permission |
| **XPL-35** | Camera permission denied Android | Fallback và Settings path đúng | Permission |
| **XPL-36** | Camera permission denied iOS | Fallback/restricted state đúng | Permission |
| **XPL-37** | Limited photo library access iOS | Chỉ asset được phép sử dụng | Privacy |
| **XPL-38** | Device không có camera | Unavailable, không crash | Capability |
| **XPL-39** | Picker cancel | Cancelled, không tạo empty attachment | Lifecycle |
| **XPL-40** | App process killed khi picker mở | Restore/cancel operation an toàn | Lifecycle |
| **XPL-41** | Account switch khi capture callback về | Không gắn asset vào account mới | Security |
| **XPL-42** | Android notification permission denied | Không báo đã schedule thành công | Notification |
| **XPL-43** | iOS notification authorization denied | State/UX đúng, không fake delivery | Notification |
| **XPL-44** | Background task bị OS trì hoãn | Sync state vẫn pending, reconcile sau | Background |
| **XPL-45** | Deep link mở note chưa login | Auth flow trước khi load protected data | Navigation/security |
| **XPL-46** | App resume sau Settings permission change | Adapter re-read permission | Lifecycle |
| **XPL-47** | Native resource disposal | Camera/file handles được release | Resource |
| **XPL-48** | Plugin callback timeout/process death | No stuck promise/continuation | Reliability |

### 21.4. Offline, storage, bridge và API (XPL-49…XPL-64)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPL-49** | Local draft persist trước khi báo saved | UI chỉ báo saved sau durable write | Offline |
| **XPL-50** | App crash sau local commit trước enqueue | Reconcile outbox, không mất operation | Persistence |
| **XPL-51** | Process kill khi request in-flight | Retry/reconcile idempotently | Sync |
| **XPL-52** | ACK response lost sau server commit | Same operation receipt, no duplicate | Sync |
| **XPL-53** | Android local DB migration | Existing notes/outbox preserved | Migration |
| **XPL-54** | iOS local DB migration | Existing notes/outbox preserved | Migration |
| **XPL-55** | Large attachment upload interruption | Resume/retry/checksum according to contract | Media |
| **XPL-56** | Attachment permission/file access expired | Recoverable error, no data leak | Storage |
| **XPL-57** | Conflict on revision mismatch | Preserve both versions and same classification | Domain |
| **XPL-58** | Account A logout then B login | Cache/outbox/session fenced | Security |
| **XPL-59** | API response omits required field | Both adapters reject/handle same schema error | Contract |
| **XPL-60** | API enum unknown to older client | Forward compatibility policy applied | Contract |
| **XPL-61** | Decimal/date/time serialization | Same domain semantics on both clients | Contract |
| **XPL-62** | Shared UI web/native bridge sends malformed payload | Runtime schema validation rejects | Bridge security |
| **XPL-63** | JavaScript tries unapproved native method | Capability allowlist blocks call | Bridge security |
| **XPL-64** | Secure credential storage adapter fails | Safe auth error, no plaintext fallback | Security |

### 21.5. Performance, release, ownership và architecture fitness (XPL-65…XPL-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPL-65** | Cold startup on low-end Android | Meets defined product baseline | Performance |
| **XPL-66** | Cold startup on supported iPhone | Meets defined product baseline | Performance |
| **XPL-67** | Long list scrolling on Android | No unacceptable jank/memory growth | Performance |
| **XPL-68** | Long list scrolling on iOS | No unacceptable jank/memory growth | Performance |
| **XPL-69** | Camera preview embedded in shared UI | Correct lifecycle/gesture/accessibility | Performance |
| **XPL-70** | Framework/plugin upgrade | Native adapter contracts still pass | Maintenance |
| **XPL-71** | Android release signed artifact | Package ID/signing/config correct | Release |
| **XPL-72** | iOS release signed artifact | Bundle/entitlements/profiles correct | Release |
| **XPL-73** | Old Android app talks to new backend | Backward compatibility or explicit minimum | Compatibility |
| **XPL-74** | Old iOS app talks to new backend | Backward compatibility or explicit minimum | Compatibility |
| **XPL-75** | Shared core breaking change | Versioning/consumer tests detect break | Versioning |
| **XPL-76** | Crash in native plugin | Symbol/source mapping and owner known | Observability |
| **XPL-77** | Shared UI has TalkBack/VoiceOver mismatch | Acceptance test detects divergence | Accessibility |
| **XPL-78** | Shared code ratio rises but plugin defects rise | Architecture review does not optimize % alone | Governance |
| **XPL-79** | New OS API not supported by framework plugin | Native escape hatch/roadmap available | Architecture |
| **XPL-80** | Re-evaluate TCO after product feature mix changes | ADR review triggered with evidence | Governance |

### 21.6. Cách báo kết quả test

```text
TEST ID: XPL-xx
APP: Android / iOS / both
BUILD: exact app build and shared artifact version
OS: exact OS/device class
FRAMEWORK/PLUGIN: versions
FIXTURE: synthetic data reference
EXPECTED: [...]
OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
EVIDENCE: test run, logs, screenshot, accessibility report
OWNER: [...]
FOLLOW-UP: [...]
```

Không ghi `PASS` cho test chưa chạy. Shared module unit tests, native adapter integration và store-signed build là ba bằng chứng khác nhau.

## 22. Checklist trước khi chốt kiến trúc và đưa feature vào sản xuất

### 22.1. Business logic và shared core

- [ ] Các business invariants được viết thành câu có thể kiểm thử.
- [ ] Domain entities không phụ thuộc UI framework hoặc Android/iOS APIs.
- [ ] Use cases phụ thuộc interfaces, không tự tạo platform adapters.
- [ ] Backend authority được xác định cho ownership, authorization, revision và idempotency.
- [ ] Shared errors có code/meaning ổn định, không chỉ là text hiển thị.
- [ ] Date, money, decimal, identifier và enum semantics có contract rõ.
- [ ] Cancellation/concurrency/threading có behavior xác định.
- [ ] Shared core có maintainer, versioning và consumer compatibility tests.
- [ ] Không duplicate rule quan trọng ở Android/iOS mà thiếu test parity.
- [ ] Không xem shared client logic là lớp bảo mật duy nhất.

### 22.2. UI và platform adapters

- [ ] Đã phân biệt shared design tokens với shared UI runtime.
- [ ] Đã quyết định navigation shell và back behavior.
- [ ] Keyboard, focus, text selection và form validation được test.
- [ ] TalkBack/VoiceOver semantics và focus order đạt acceptance.
- [ ] Dynamic Type/font scaling, RTL và localization được kiểm.
- [ ] Responsive/adaptive layouts chạy trên device classes mục tiêu.
- [ ] Permission prompts được xin đúng ngữ cảnh, có fallback khi denied.
- [ ] Camera/media/file references có adapter contract rõ.
- [ ] Notifications/background work phản ánh OS scheduling limits.
- [ ] Native escape hatch có owner và test coverage.
- [ ] Plugin/bridge chỉ expose capabilities cần thiết, validate payload.
- [ ] Native resource lifecycle/disposal được kiểm khi app background/kill.

### 22.3. Offline, data và security

- [ ] Local write được persist trước khi báo saved.
- [ ] Outbox/operation ID/idempotency behavior giống nhau.
- [ ] Conflict policy và server revision không phụ thuộc device clock.
- [ ] Account switch/logout fence callbacks, caches và local data.
- [ ] Secure storage không fallback sang plaintext.
- [ ] API schemas có compatibility policy cho old app builds.
- [ ] Database/file migrations được test từ nhiều phiên bản cũ.
- [ ] Background jobs có retry/reconciliation sau process death.
- [ ] Web/native bridge kiểm origin, schema, capability và authorization.
- [ ] Attachment/large media upload xử lý cancel/retry/resume.
- [ ] Logs/telemetry không lộ tokens, note content hoặc identifiers nhạy cảm.

### 22.4. Performance, QA và release

- [ ] Prototype critical paths trước khi chọn shared UI toàn app.
- [ ] Startup, frame pacing, memory, media và background được đo trên thiết bị.
- [ ] Shared unit, contract, adapter integration và E2E tests đều có owner.
- [ ] Test matrix có Android và iOS OS versions/devices được hỗ trợ.
- [ ] Accessibility/manual review không bị thay bằng screenshot tests.
- [ ] Plugin/framework upgrades có compatibility checks.
- [ ] Android/iOS signing, entitlements, bundle/package IDs và symbols đúng.
- [ ] Store rollout có thể độc lập, backend hỗ trợ version skew.
- [ ] Shared artifact version/exact app build ghi trong diagnostics.
- [ ] Có rollback/feature flags và incident ownership.
- [ ] ADR ghi drivers, alternatives, risks, evidence, owners và review triggers.
- [ ] TCO tính maintenance, debugging, accessibility, release và onboarding.

## 23. Sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| “Cross-platform nghĩa là share toàn bộ code” | OS integrations, release và UX vẫn khác | Chia sẻ theo boundary/feature |
| “Share UI là đã share business logic” | Rules có thể bị duplicate trong adapters/backend | Shared domain/contracts |
| “Share business logic thì phải share UI” | Hai trục độc lập | Native UI + shared core nếu phù hợp |
| “Cùng screenshot nghĩa là cùng UX” | Focus, back, accessibility và lifecycle khác | Test interaction/semantics |
| “Native UI thì không thể share gì” | Domain/data contracts có thể share | Chia sẻ core độc lập |
| “Shared UI loại bỏ native code” | Permissions/camera/background cần OS APIs | Native adapters/plugin boundary |
| “Tỷ lệ shared code càng cao càng tốt” | Không phản ánh risk/maintenance | Đo TCO, defect divergence, user outcomes |
| “Plugin có sẵn là đủ production” | Có thể thiếu lifecycle, permissions, maintenance | Prototype critical paths, review owner |
| “Một boolean permission dùng cho mọi OS” | Denied/restricted/limited có semantics khác | Model state đầy đủ, adapter-specific |
| “Background worker chạy đúng giờ trên cả hai OS” | OS quản lý scheduling | Delivery state/uncertainty rõ |
| “Chỉ cần unit test shared core” | Adapters/native lifecycle có thể hỏng | Integration/E2E theo platform |
| “Một screenshot test chứng minh accessibility” | Không kiểm semantics/focus | TalkBack/VoiceOver tests |
| “Native navigation khác nhau là bug” | Platform affordances có chủ đích | Share route semantics, giữ navigation phù hợp |
| “Một date picker chung sẽ giải quyết mọi locale” | Calendar/zone/keyboard behaviors khác | Test native input và domain contracts |
| “TypeScript types validate server payload” | Runtime data không có type guarantee | Runtime schema validation |
| “KMP luôn có Swift API ergonomic” | Interop/concurrency cần đánh giá | Prototype Swift consumer API |
| “Flutter/React Native/.NET MAUI luôn nhanh hơn native” | Performance tùy workload/device/plugins | Benchmark feature rủi ro cao |
| “WebView là cách share UI miễn phí” | Bridge/security/offline/accessibility costs | Prototype and TCO review |
| “Một database abstraction có thể che hết khác biệt” | Transactions, migration, file lifecycle khác | Adapter integration tests |
| “Client shared rules đủ để bảo vệ backend” | Client có thể bị sửa/old versions | Server validates critical invariants |
| “Hai app phải release cùng ngày” | Store pipelines độc lập | Backward-compatible APIs/version skew |
| “Một shared module không cần owner” | Breaking changes không ai chịu trách nhiệm | Maintainer/review policy |
| “Tất cả feature đều phải dùng cùng UI strategy” | Risk và platform needs khác nhau | Feature-level architecture |
| “Native escape hatch là thất bại” | Có thể là boundary đúng | Quản lý plugin/adapter có chủ đích |
| “Prototype màn hình đơn giản là đủ” | Không thử camera/offline/background/security | Prototype critical workflows |
| “Shared UI đã xử lý accessibility tự động” | Custom widgets có thể mất semantics | Native screen reader testing |
| “Đổi framework là giải quyết hết tech debt” | Contracts/ownership/data bugs vẫn còn | Fix architecture causes and migration |
| “Có thể bỏ native expertise khi dùng framework” | Signing, entitlements, lifecycle vẫn native | Duy trì platform ownership |
| “API model dùng chung nên storage phải giống” | Persistence engine khác semantics | Shared domain + adapter mapping |
| “Business state có thể lấy từ widget state” | UI lifecycle không phải source of truth | Domain/application state machine |
| “Camera URI/image object dùng chung được” | Platform object/lifetime khác | Opaque asset abstraction |
| “Bridge generic càng linh hoạt càng tốt” | Tăng attack surface và khó audit | Capability allowlist, typed schema |
| “Một build pass nghĩa là hai app release-ready” | Native signing/store jobs khác | Platform build/release matrix |
| “TCO chỉ là số developer tháng đầu” | Maintenance/upgrade/support dài hạn | Lifecycle cost model |
| “Shared UI không cần visual QA vì code một lần” | OS fonts/rendering/accessibility khác | Per-platform acceptance tests |
| “Native apps không thể chia sẻ design system” | Tokens/specs/assets có thể share | Shared design system, native implementations |
| “Conflict policy có thể last-write-wins theo client time” | Clock skew và offline edits | Server revision/explicit merge |
| “Một feature mới nên đợi cả hai app release” | Release train có thể lệch | Contract/version compatibility |
| “Tất cả lỗi plugin là lỗi framework” | Có thể do adapter/lifecycle/OS policy | Reproduce theo boundary và ownership |
| “Một architecture scorecard tự quyết định” | Hard requirements không bù bằng điểm khác | Use scorecard + gates + evidence |

### 23.1. Cách diễn đạt kết luận kiến trúc có căn cứ

Không nên viết:

> “Chúng ta chọn cross-platform vì có thể dùng lại 90% code và phát triển nhanh hơn.”

Nên viết:

> “Chúng ta dự định chia sẻ domain/use cases cho validation, sync và conflict policy vì hai nền tảng có cùng business invariants. Camera, permissions, persistence adapters và background scheduling giữ theo platform do lifecycle/OS behavior khác nhau. Native UI được giữ cho navigation và form accessibility; settings/help có thể thử shared UI sau prototype. Quyết định sẽ được xác nhận bằng offline/account-switch, camera, accessibility và performance tests trên thiết bị Android/iOS mục tiêu. TCO sẽ tính cả plugin maintenance, signing và framework upgrades.”

Một decision record tốt nêu **vì sao boundary này hợp yêu cầu**, những rủi ro còn lại và evidence nào có thể khiến team đổi quyết định.

## 24. Câu hỏi tự kiểm tra

1. Business logic khác presentation logic và UI rendering như thế nào?
2. Vì sao chia sẻ logic nghiệp vụ và chia sẻ toàn bộ giao diện là hai quyết định độc lập?
3. Shared domain module nên chứa những invariants nào của `NOTE-204`?
4. Vì sao UI Android và iOS có thể khác nhau nhưng vẫn đúng cùng business contract?
5. Design system dùng chung có đồng nghĩa shared UI runtime không?
6. Một app dùng Flutter/React Native/.NET MAUI có còn cần native adapters không? Vì sao?
7. Kotlin Multiplatform có bắt buộc dùng chung UI không?
8. Khi nào native UI + shared logic phù hợp hơn shared UI + shared logic?
9. Khi nào shared UI có lợi rõ ràng?
10. Khi nào hybrid/WebView là một lựa chọn hợp lý?
11. Vì sao không dùng tỷ lệ dòng code chia sẻ làm KPI duy nhất?
12. Domain layer có nên import Android `Activity` hoặc iOS `UIViewController` không?
13. Repository interface và data adapter có vai trò khác nhau thế nào?
14. Vì sao backend vẫn phải kiểm ownership/revision dù shared client đã validate?
15. Một permission camera feature có thể chứa policy chung và implementation riêng như thế nào?
16. Vì sao một boolean `hasPermission` có thể làm mất thông tin quan trọng?
17. Shared UI framework có tự bảo đảm TalkBack/VoiceOver hoạt động đúng không?
18. Tại sao screenshot test không đủ để chứng minh accessibility?
19. Platform affordances là gì? Nêu ví dụ về back navigation hoặc modal.
20. Vì sao cùng design tokens không yêu cầu hai app có layout giống hệt?
21. Khi nào nên share route intent nhưng giữ native navigation stack?
22. Account switch cần fence những callbacks/caches/outbox nào?
23. Vì sao offline retry policy là ứng viên tốt cho shared business logic?
24. Vì sao local database implementation có thể khác nhau dù domain model dùng chung?
25. Shared sync coordinator có thể đảm bảo WorkManager và iOS background tasks chạy cùng thời điểm không?
26. HTTP 202 có thể khác ACK cuối cùng như thế nào?
27. Vì sao server revision tốt hơn client wall-clock để xử lý conflict?
28. Một native adapter interface nên trả typed result nào cho permission/camera failure?
29. Vì sao TypeScript union types chưa đủ validate payload từ native module/server?
30. WebView bridge nên giới hạn capability và validate message ra sao?
31. KMP Swift interop/concurrency cần prototype những gì?
32. Flutter/React Native plugin maintenance là một phần của TCO như thế nào?
33. .NET MAUI handlers cần được kiểm thử theo platform behavior nào?
34. Vì sao shared UI vẫn cần kiểm startup/frame pacing/memory trên thiết bị thật?
35. Native view embedding có thể gây những vấn đề gesture/lifecycle/accessibility nào?
36. Một shared UI component cần xử lý dynamic type/font scaling ra sao?
37. Localization ngoài dịch chuỗi còn gồm những gì?
38. Vì sao UI và app shell vẫn cần tôn trọng Android/iOS lifecycle khi dùng framework chung?
39. Shared unit tests khác adapter integration tests ở bằng chứng nào?
40. Test matrix tối thiểu cần có những scenario offline/account switch/permission nào?
41. Vì sao fresh-install-only tests không đủ cho app mobile?
42. Signing/entitlements/store packaging khác nhau ra sao giữa Android và iOS?
43. Vì sao hai platform có thể release ở thời điểm khác nhau dù dùng chung code?
44. Shared core versioning phải bảo vệ những consumers nào?
45. Ai nên sở hữu shared module và native plugins?
46. TCO của shared UI gồm những khoản nào ngoài implementation ban đầu?
47. Khi nào tiêu chí accessibility/background behavior phải là hard gate thay vì weighted score?
48. Ba prototype nào có giá trị cao cho Nhật ký hiện trường và tại sao?
49. Khi nào nên giữ một feature native dù phần lớn app dùng shared UI?
50. Evidence nào cần có trước khi kết luận một kiến trúc cross-platform đáp ứng chất lượng, chi phí và khả năng bảo trì của cả Android lẫn iOS?

## 25. Kết luận: chia sẻ đúng boundary quan trọng hơn chia sẻ tối đa

Một ứng dụng Android/iOS không cần chọn giữa “viết hai app hoàn toàn độc lập” và “dùng một codebase cho mọi thứ”. Có thể chia sẻ **domain invariants, use cases, API contracts, validation, sync và conflict policy**, trong khi giữ **UI, navigation shell, permissions, camera, storage, background scheduling và release adapters** phù hợp từng nền tảng. Ngược lại, shared UI có thể là lựa chọn tốt cho những flows đơn giản, tương đồng, nhưng không làm biến mất trách nhiệm native.

Với **Nhật ký hiện trường**, business rule như note nào được submit, operation nào được retry và revision nào là conflict cần có cùng ý nghĩa trên cả hai nền tảng. Tuy nhiên, cách Android trình bày back navigation, camera permission, form focus hoặc snackbar có thể khác iOS navigation, authorization prompt, accessibility focus và sheet. Một shared domain error code có thể được hiển thị bằng hai trải nghiệm native khác nhau mà không tạo business divergence.

Kotlin Multiplatform có thể chia sẻ domain/data logic mà không bắt buộc shared UI; Flutter, React Native và .NET MAUI thường cung cấp khả năng chia sẻ UI rộng hơn nhưng vẫn cần platform plugins/adapters, lifecycle, signing, background/notification handling và device tests. Hybrid/WebView có thể hợp workflow web-like, nhưng phải kiểm bridge security, offline, accessibility và performance. Không framework nào tự động giải quyết ownership, backend authorization, conflict policy hoặc release management.

Quyết định tốt nên dựa trên **invariants, platform-specific risk, UX/accessibility, native API coverage, offline reliability, team skills và total cost of ownership**. Prototype camera, offline sync/account switch và complex form/accessibility trước khi cam kết. Chia sẻ theo feature khi phù hợp; giữ escape hatch native có owner; kiểm thử shared core và native adapters ở các tầng khác nhau; ghi lại ADR với evidence và trigger để xem xét lại.

Toàn bộ `NOTE-204`, `ACCOUNT-A/B`, `OP-204`, revisions, scorecard và nhánh A–L trong bài là **synthetic**. Ma trận **80 ca XPL-01…XPL-80** và các code snippets chỉ là thiết kế/hướng dẫn học tập, chưa được thực thi, build trên SDK, chạy trên thiết bị hay phát hành qua store. Content QA/refactor chuyên môn ở các bước tiếp theo của quy trình.

**Nguyên tắc cuối:** chia sẻ **logic nghiệp vụ** để hai nền tảng đưa ra cùng quyết định cho cùng dữ liệu; chia sẻ **giao diện** khi component, interaction và accessibility thực sự phù hợp với cả hai OS. Đặt boundary theo ý nghĩa và rủi ro của feature, không theo mong muốn đạt tỷ lệ code dùng chung cao nhất.
