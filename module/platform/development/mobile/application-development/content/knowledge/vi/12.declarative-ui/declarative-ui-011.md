# Preview, testability và ranh giới với logic nghiệp vụ

Trong giao diện khai báo (*declarative UI*), lập trình viên diễn tả **giao diện phải trông như thế nào với một trạng thái hiện tại**, thay vì viết chuỗi lệnh đổi từng widget. Android Jetpack Compose và iOS SwiftUI đều dựa vào tư tưởng này. Điều đó mở ra một khả năng quan trọng: có thể **Preview trong IDE** một màn hình đang loading, offline, báo lỗi, đã đồng bộ hoặc chưa được cấp quyền, mà không cần đăng nhập tài khoản thật hay kết nối production.

Tuy nhiên, giao diện khai báo **không tự động dễ kiểm thử**. Nếu một Composable hay SwiftUI View tự kết nối API, đọc database, quyết định quyền người dùng và khởi động công việc nền trong lúc render, kết quả có thể là Preview không chạy, test khó cô lập, request lặp khi state thay đổi, và các quy tắc nghiệp vụ bị rải khắp giao diện.

Bài **“Preview, testability và ranh giới với logic nghiệp vụ”** thuộc chương **Giao diện khai báo**, áp dụng trong phạm vi phát triển ứng dụng di động Android/iOS: thiết kế, kiểm thử và phát hành; dùng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền. Nội dung tập trung vào thiết kế **state/event contract**, xây UI có thể preview độc lập, lựa chọn fake dependency và kiểm tra đúng trách nhiệm của các tầng.

> **Nguyên tắc:** UI tốt có thể được dựng từ **state + callbacks**; nghiệp vụ, quyền, lưu dữ liệu và đồng bộ được kiểm soát ở các tầng có owner rõ ràng. Preview giúp phát hiện lỗi trình bày, nhưng **không chứng minh backend, bảo mật hoặc persistence hoạt động đúng**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mô hình UI khai báo là **một hàm trình bày từ state** và vì sao render/recomposition phải hạn chế side effect.
2. Phân biệt **UI state**, **user event**, **UI-only effect** và **business operation**.
3. Thiết kế state hoisting hợp lý, phân ranh giới giữa Content, Route/ViewModel, use case, repository và hệ điều hành.
4. Tạo Jetpack Compose **@Preview** và **@PreviewParameter** với các tình huống dữ liệu giả không cần internet, đăng nhập hoặc database.
5. Tạo SwiftUI **#Preview** hoặc **PreviewProvider** với dữ liệu mẫu và Binding/State để xem trước cách nhập liệu.
6. Viết Compose UI tests và XCTest/XCUITest với assertions về hành vi, đồng thời phân biệt chúng với unit/integration tests.
7. Tách việc xin quyền, camera/location, truy cập storage và background sync khỏi code render của màn hình.
8. Nhận ra lỗi race condition, trạng thái offline không bền vững, snapshot test thiếu tính quyết định và lỗi accessibility.

## 2. “UI là hàm của state” nghĩa là gì?

Một mô hình khái niệm:

~~~text
UI = Render(UIState)

Người dùng tương tác
    -> Event
    -> Screen owner / use case
    -> Repository + OS / backend nếu cần
    -> UIState mới
    -> Render lại
~~~

Một màn hình hiển thị phiếu `F-204` có thể có state:

~~~text
DraftUiState(
  draftId = "F-204",
  note = "Kiểm tra thiết bị ngoại tuyến",
  syncStatus = PENDING,
  isSaving = false,
  errorMessage = null
)
~~~

Từ state này, UI cần biết nên hiển thị tiêu đề nào, dòng “Chờ đồng bộ” hay “Đã đồng bộ”, nút Lưu đang enabled hay disabled và có lỗi nào cần thông báo. UI **không nên phải tự gọi backend** chỉ để xác định nhãn.

**Render có thể xảy ra nhiều lần.** Compose recomposition và SwiftUI body evaluation không phải thao tác chỉ chạy một lần sau khi mở màn hình. Mỗi lần render phải có thể diễn ra mà không tự ý tạo thêm phiếu, thanh toán hay upload. Các effect phải được gắn vào sự kiện/lifecycle và owner phù hợp.

| Công việc | UI có thể trực tiếp thực hiện | Tầng khác cần chịu trách nhiệm |
| --- | --- | --- |
| Vẽ ghi chú, trạng thái đồng bộ, icon | Có | Repository cung cấp trạng thái đúng |
| Người dùng bấm “Lưu” | Phát event/callback | Use case xác thực, ghi transaction và báo kết quả |
| Quyết định user có được xóa phiếu | Có thể hiển thị quyền đã tính | Domain/backend thực thi authorization |
| Xin quyền camera | UI đưa ra yêu cầu thao tác và giải thích | Permission adapter dùng OS API, quản lý result |
| Camera preview | UI đặt vùng xem và thông báo | CameraX/AVFoundation session owner |
| Lưu offline | UI hiển thị progress/result | Room/SQLite/Core Data/file và transaction |
| Đồng bộ khi có mạng | UI quan sát pending/synced | WorkManager/BackgroundTasks/service và backend |
| Chọn theme, bố cục, kích thước chữ | Có | Design system cung cấp token |
| Đổi route sau lưu thành công | Có thể thực thi hiệu ứng điều hướng | Screen owner quyết định thời điểm được phép điều hướng |

**Testability** không chỉ là “gọi được hàm trong unit test”. Nó gồm khả năng **tạo input có kiểm soát, thay dependency gây side effect, định trước thứ tự phản hồi và assert được state/operation**.

## 3. Kiến trúc ranh giới: Content, Route, domain, data

Ví dụ một ứng dụng khảo sát hiện trường `FieldNotes`:

~~~mermaid
flowchart TD
    UI["DraftContent: chỉ render từ State"] -->|"onEvent"| ROUTE["DraftRoute / Screen ViewModel"]
    ROUTE --> UC["SaveDraftUseCase / PermissionUseCase"]
    UC --> REPO["Repository interfaces"]
    REPO --> LOCAL["Room / SQLite / Core Data / files"]
    REPO --> API["HTTPS / auth / storage"]
    LOCAL --> ROUTE
    API --> ROUTE
    ROUTE -->|"UIState"| UI
    PREV["Preview + sample State"] --> UI
    CTEST["Component UI tests"] --> UI
    UTEST["Use-case unit tests"] --> UC
~~~

Một cách chia trách nhiệm vừa đủ:

- **Content/Presentation:** nhận state và callback; quyết định text, layout, semantics và enabled/disabled theo các giá trị đã được tính. Không tự nắm client API hoặc database.
- **Route/Screen owner:** kết nối Content với ViewModel/Observable model, điều phối events, chuyển dữ liệu nghiệp vụ thành UI state và quản lý tác vụ chỉ dùng trong phạm vi màn hình.
- **Domain/use case:** validation có ý nghĩa nghiệp vụ, kiểm tra quyền và trạng thái phiếu, quyết định save/delete/sync, kiểm soát request trùng và conflict.
- **Repository/infrastructure:** database, network, storage, auth SDK, sensor/permission adapters và job scheduler. Các nguồn dữ liệu này có IO và side effect cần kiểm tra riêng.

Không bắt buộc mỗi tầng là một Gradle module/Swift Package: có thể bắt đầu bằng các kiểu và interface riêng. Ranh giới logic quan trọng hơn số folder.

### 3.1. Tại sao UI không tự giữ API client?

Nếu Content tự tạo `Retrofit`/`URLSession`, đọc Keychain hoặc dùng singleton auth, Preview có thể kéo theo kết nối server, yêu cầu quyền hoặc gặp lỗi thiếu application lifecycle. Một UI test muốn dựng trạng thái “403 – không có quyền” cũng phải cấu hình cả network.

Thay vào đó, Content nhận `DraftUiState(errorMessage = "...")` và render ngay. Unit/integration tests ở tầng dưới kiểm tra vì sao error được phát ra.

### 3.2. Vì sao ranh giới không làm mất tính linh hoạt?

Có thể giữ logic UI hợp lý trong Content: format label, chọn icon theo trạng thái, animation, responsive layout. Không cần đưa “từng màu nút” vào use case. Câu hỏi phân định: **“Khi quy tắc này thay đổi, có ảnh hưởng đến dữ liệu, phân quyền, nghiệp vụ hoặc API không?”** Nếu có, nó có khả năng thuộc lớp khác hơn là hàm render.

## 4. UI State, UI Event và Effect không giống nhau

### 4.1. UI State

State mô tả **thực tại mà UI đang trình bày**, ví dụ:

~~~text
Loading
Empty
Ready(data, localSaved=true, sync=PENDING)
Saving(data, localSaved=false)
PermissionDenied(kind=CAMERA)
AuthRequired
Error(reason=STORAGE_FULL)
~~~

Một state tốt nên:

- rõ ngữ nghĩa: `PENDING` là “chờ đồng bộ”, không phải “đã đồng bộ”;
- có thể tạo được bằng sample object trong Preview/test;
- không mang access token, private key hay object Activity/UIViewController;
- có kiểu và invariants rõ, tránh `isLoading=true` cùng lúc `isSuccess=true` không có lý do;
- bao gồm trạng thái ngoại lệ: offline, missing data, revoked permission, storage error.

Một database entity thường có nhiều thuộc tính nội bộ không dành cho UI. ViewModel/presenter nên **map entity/domain model sang presentation state**, tránh đưa toàn bộ schema hoặc PII vào View.

### 4.2. UI Event

Event thể hiện **ý định của người dùng**, không phải quyết định việc làm thế nào:

~~~text
NoteChanged(text)
SaveClicked
RetrySyncClicked
PickImageClicked
DismissError
OpenDraftClicked(draftId)
~~~

Callback có kiểu rõ giúp Preview sử dụng no-op hoặc fake event recorder, còn app thật chuyển sự kiện tới use case. Không để UI tự chọn endpoint hoặc tự tính server authorization.

### 4.3. Effect

Một số kết quả thuộc tương tác một lần: yêu cầu mở picker, điều hướng, hiển thị snackbar, gửi focus request. Chúng cần được xử lý theo lifecycle/owner, không đặt trong code render thuần.

**Một event điều hướng có thể là effect một lần; một lệnh lưu đã cam kết không được chỉ tồn tại như effect có thể mất khi screen collector dừng.** Với lưu offline, trạng thái nghiệp vụ và yêu cầu chờ đồng bộ phải được đưa vào persistent store.

## 5. State hoisting và chủ sở hữu dữ liệu

`State hoisting` là đưa trạng thái lên owner có trách nhiệm phù hợp, để component con nhận dữ liệu và phát callback.

~~~text
Owner giữ state
  -> Content nhận value
  <- Content phát onValueChange
Owner xử lý event, cập nhật state
  -> Content render lại
~~~

Không phải mọi state đều cần ViewModel:

| Loại dữ liệu | Owner thường hợp lý | Bảo đảm |
| --- | --- | --- |
| Hiệu ứng animation, control đang pressed | Nội bộ UI component | Tồn tại theo view/composition |
| Text đang gõ hoặc tab đang mở | View/Screen owner theo chính sách | Không mặc định đã lưu |
| UI state cần qua tạo lại màn hình | Android `rememberSaveable`/`SavedStateHandle` với dữ liệu nhỏ; iOS state restoration phù hợp | Phụ thuộc lifecycle/saved state |
| Phiếu đã lưu ngoại tuyến | Repository + persistent storage | Có thể tải lại sau process death nếu commit thành công |
| Auth session và quyền nghiệp vụ | Session/domain/backend | Không tin state UI làm bằng chứng |
| Job đồng bộ cần tiếp tục | Persistent outbox + OS scheduler | Không phụ thuộc view còn hiển thị |
| Thumbnail đang tải | Image loader/cache với owner đã định | Có thể hủy khi không ai dùng |

**Một ô nhập có thể có state đang chỉnh sửa và state đã commit.** Preview thường chỉ thể hiện state đang trình bày; app thật phải có quy ước khi nào mới được hiển thị “Đã lưu ngoại tuyến”.

## 6. Android Jetpack Compose: tạo Content thuần state/callback

Ví dụ mẫu trong một Android module đã cài đặt Jetpack Compose, Material 3 và các import cần thiết:

~~~kotlin
enum class SyncStatus {
    PENDING, SYNCING, SYNCED
}

data class DraftUiState(
    val draftId: String,
    val note: String,
    val syncStatus: SyncStatus,
    val isSaving: Boolean = false,
    val errorMessage: String? = null
)

@Composable
fun DraftContent(
    state: DraftUiState,
    onNoteChange: (String) -> Unit,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Phiếu " + state.draftId,
            style = MaterialTheme.typography.titleLarge
        )

        OutlinedTextField(
            value = state.note,
            onValueChange = onNoteChange,
            label = { Text("Ghi chú") },
            modifier = Modifier
                .fillMaxWidth()
                .testTag("draft.note")
        )

        val statusText = when (state.syncStatus) {
            SyncStatus.PENDING -> "Chờ đồng bộ"
            SyncStatus.SYNCING -> "Đang đồng bộ"
            SyncStatus.SYNCED -> "Đã đồng bộ"
        }
        Text(
            text = statusText,
            modifier = Modifier.testTag("draft.sync")
        )

        state.errorMessage?.let { message ->
            Text(
                text = message,
                color = MaterialTheme.colorScheme.error
            )
        }

        Button(
            onClick = onSave,
            enabled = !state.isSaving,
            modifier = Modifier.testTag("draft.save")
        ) {
            Text(
                if (state.isSaving) "Đang lưu" else "Lưu ngoại tuyến"
            )
        }
    }
}
~~~

`DraftContent` có các đặc điểm quan trọng:

1. Không khởi tạo `ViewModel`, Retrofit, Room hay WorkManager.
2. Không biết tên backend dev/staging/production hoặc trạng thái session thật.
3. Nhận tất cả dữ liệu cần để hiển thị nhãn/status.
4. Thông báo ý định người dùng qua callback mà không quyết định kết quả save.
5. Có thể Preview nhiều trạng thái bằng cách truyền `DraftUiState` cụ thể.

`testTag` trong ví dụ giúp UI tests định vị các node; **nó không thay label/semantics accessibility cho TalkBack**. Khi triển khai production, đưa chuỗi hiển thị vào resources/localization thay vì hardcode như trong ví dụ học tập.

## 7. Compose @Preview với dữ liệu giả và tương tác cục bộ

~~~kotlin
@Preview(
    name = "Offline - pending sync",
    showBackground = true
)
@Composable
private fun DraftPendingPreview() {
    var text by remember {
        mutableStateOf("Ảnh hiện trường đã lưu offline")
    }

    MaterialTheme {
        DraftContent(
            state = DraftUiState(
                draftId = "F-204",
                note = text,
                syncStatus = SyncStatus.PENDING
            ),
            onNoteChange = { text = it },
            onSave = { /* Không lưu trong Preview */ }
        )
    }
}
~~~

Preview có thể render mà không có server hoặc database; `remember` ở host chỉ cung cấp state để thử nhập liệu cục bộ, **không phải bảo đảm persistence**. `onSave` cố ý là no-op; muốn xác minh nút Lưu có tạo tác động phù hợp, viết test hoặc fake coordinator với assertion.

### 7.1. PreviewParameterProvider: một UI, nhiều mẫu

~~~kotlin
class DraftPreviewCases : PreviewParameterProvider<DraftUiState> {
    override val values = sequenceOf(
        DraftUiState(
            draftId = "F-204",
            note = "Chưa có mạng",
            syncStatus = SyncStatus.PENDING
        ),
        DraftUiState(
            draftId = "F-205",
            note = "Ảnh đang tải",
            syncStatus = SyncStatus.SYNCING,
            isSaving = true
        ),
        DraftUiState(
            draftId = "F-206",
            note = "Đã hoàn tất",
            syncStatus = SyncStatus.SYNCED
        ),
        DraftUiState(
            draftId = "F-207",
            note = "Thiếu dung lượng",
            syncStatus = SyncStatus.PENDING,
            errorMessage = "Không lưu được bản nháp"
        )
    )
}

@Preview(showBackground = true)
@Composable
private fun DraftCasesPreview(
    @PreviewParameter(DraftPreviewCases::class)
    state: DraftUiState
) {
    MaterialTheme {
        DraftContent(
            state = state,
            onNoteChange = {},
            onSave = {}
        )
    }
}
~~~

Ví dụ dùng Compose tooling `@PreviewParameter`/`PreviewParameterProvider`; cần các dependency tooling/preview và import đúng phiên bản dự án. Với mỗi mẫu, nên cố tình kiểm tra một điều kiện: Saving disable Save, Pending hiển thị rõ, lỗi dài không làm mất nút hoặc note dài không tràn.

### 7.2. Giới hạn của Compose Preview

**Preview nhìn thấy được:** bố cục, color theme, nhãn lỗi, dark mode, font scale/kích thước thiết bị trong phạm vi tooling, một số tương tác khi công cụ hỗ trợ.

**Preview không chứng minh được:** Room commit, permissions thật, hardware camera, auth backend, WorkManager constraints, navigation/system lifecycle và bản Release ký phát hành. Một preview chạy tốt với fake state nhưng app thật có thể vẫn lỗi khi process chết, quyền bị thu hồi hoặc phiên đăng nhập thay đổi.

### 7.3. Nếu Composable không Preview được vì Hilt/DI?

Thường không nên thêm hàng chục mock service ngay bên trong `@Preview`. Hãy tách `DraftRoute` (tạo/nhận ViewModel và collect state) khỏi `DraftContent` (state/callback). Preview chỉ dựng Content với sample state. Route vẫn sử dụng DI ở application thực, không cần bỏ Hilt hay kiến trúc hiện tại.

## 8. Android DraftRoute: side effect thuộc owner có lifecycle

~~~kotlin
@Composable
fun DraftRoute(
    viewModel: DraftViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    DraftContent(
        state = state,
        onNoteChange = viewModel::onNoteChange,
        onSave = viewModel::save
    )
}
~~~

Giả định `DraftViewModel.uiState` là `StateFlow<DraftUiState>` và thư viện AndroidX Lifecycle Compose đã có. Trong app thực, ViewModel có thể được cung cấp bởi Hilt/Navigation/Factory ở tầng khác, thay vì tạo trực tiếp bên trong Content.

ViewModel thường:

- nhận argument ID của phiếu;
- đọc `Flow` từ repository theo tài khoản hiện hành;
- hợp nhất edit state, loading, saving, errors và trạng thái đồng bộ;
- gọi use case khi `onSave`;
- cập nhật UI state sau khi commit thành công/thất bại;
- hủy tác vụ chỉ phục vụ màn hình theo lifecycle;
- không giữ phiếu đã lưu như bản duy nhất chỉ tồn tại trong RAM.

Một phác thảo contract:

~~~kotlin
interface DraftScreenActions {
    fun onNoteChange(text: String)
    fun save()
}

interface DraftStateSource {
    val uiState: StateFlow<DraftUiState>
}
~~~

Có thể triển khai các interface này bằng ViewModel, nhưng **không cần bắt mọi Content implement interface**. Tách contract để test và preview thuận tiện, giữ số lớp hợp lý.

### 8.1. Phân biệt state và effect điều hướng

Sau khi lưu thành công, ViewModel có thể yêu cầu điều hướng hoặc đóng màn hình qua một cơ chế effect phù hợp. Dữ liệu “phiếu đã commit” phải được biểu diễn bằng repository state, **không phụ thuộc sự kiện điều hướng đã được collector nhận hay chưa**. Nếu app bị kết thúc giữa lúc phát effect, khi mở lại có thể nạp trạng thái đã lưu từ database.

## 9. SwiftUI: View nhận presentation state và callback

SwiftUI có thể dùng cùng contract mà không buộc View biết repository, URLSession hoặc Keychain:

~~~swift
import SwiftUI

enum SyncPhase {
    case pending
    case syncing
    case synced
}

struct DraftViewData {
    let draftID: String
    let note: String
    let syncPhase: SyncPhase
    let isSaving: Bool
    let errorMessage: String?
}

struct DraftContent: View {
    let state: DraftViewData
    let onNoteChange: (String) -> Void
    let onSave: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Phiếu " + state.draftID)
                .font(.title2.bold())

            TextField(
                "Ghi chú",
                text: Binding(
                    get: { state.note },
                    set: onNoteChange
                )
            )
            .textFieldStyle(.roundedBorder)
            .accessibilityIdentifier("draft.note")

            Text(statusText)
                .accessibilityIdentifier("draft.sync")

            if let error = state.errorMessage {
                Text(error)
                    .foregroundStyle(.red)
            }

            Button("Lưu ngoại tuyến", action: onSave)
                .disabled(state.isSaving)
                .accessibilityIdentifier("draft.save")
        }
        .padding()
    }

    private var statusText: String {
        switch state.syncPhase {
        case .pending: return "Chờ đồng bộ"
        case .syncing: return "Đang đồng bộ"
        case .synced: return "Đã đồng bộ"
        }
    }
}
~~~

`Binding` này chuyển thay đổi text về owner. Nếu callback không cập nhật state của host, TextField có thể quay về giá trị cũ trong lần render tiếp theo. Do đó Preview tương tác cần `@State` ở một host (hoặc model giả phát state mới) để mô phỏng việc xử lý user event.

## 10. SwiftUI #Preview và PreviewProvider

### 10.1. Preview host có State

~~~swift
private struct DraftPreviewHost: View {
    @State private var note =
        "Bản nháp chưa đồng bộ"

    var body: some View {
        DraftContent(
            state: DraftViewData(
                draftID: "F-204",
                note: note,
                syncPhase: .pending,
                isSaving: false,
                errorMessage: nil
            ),
            onNoteChange: { note = $0 },
            onSave: { /* Không gọi API/storage */ }
        )
    }
}

#Preview("Offline draft") {
    DraftPreviewHost()
}
~~~

`#Preview` là macro preview của các phiên bản Xcode/Swift tương thích. Với dự án có deployment target/toolchain không hỗ trợ macro, dùng phương thức PreviewProvider phù hợp:

~~~swift
struct DraftContent_Previews: PreviewProvider {
    static var previews: some View {
        DraftPreviewHost()
            .preferredColorScheme(.dark)
    }
}
~~~

Đây là **hai lựa chọn minh họa**, không bắt buộc đưa cả hai vào cùng một tệp. Kiểm tra phiên bản Xcode/Swift và deployment target của app/extension trước khi chọn cú pháp. Preview iOS không có nghĩa app cần nâng minimum OS chỉ để dùng giao diện preview mới.

### 10.2. Kiểm tra những điều UI Preview hỗ trợ

Có thể tạo trạng thái:

- Pending/Syncing/Synced/Error, disabled Save, note rất dài.
- Light/dark, Dynamic Type và thiết bị iPhone/iPad tùy công cụ hỗ trợ.
- Text localization mẫu, icon và bố cục trong các kích thước khác nhau.
- View khi có/không có quyền hoặc chưa đăng nhập thông qua fake state.

Nhưng Preview không xác minh Apple Keychain, APNs, camera, CoreLocation, BGTaskScheduler, backend auth, persistence hoặc signing của build TestFlight. Các phần ấy phải có bài test khác.

## 11. SwiftUI screen owner và phân biệt UI work với nghiệp vụ

Một model dùng `ObservableObject` có thể nhận use case qua initializer và công bố state:

~~~swift
import Combine
import SwiftUI

protocol DraftSaving {
    func save(draftID: String, note: String) async throws
}

@MainActor
final class DraftScreenModel: ObservableObject {
    @Published private(set) var state: DraftViewData
    private let saver: DraftSaving

    init(state: DraftViewData, saver: DraftSaving) {
        self.state = state
        self.saver = saver
    }

    func noteChanged(_ value: String) {
        state = DraftViewData(
            draftID: state.draftID,
            note: value,
            syncPhase: state.syncPhase,
            isSaving: state.isSaving,
            errorMessage: state.errorMessage
        )
    }

    func save() {
        // Production: tổ chức Task theo ownership của feature,
        // cập nhật Saving/Success/Error sau commit thật.
        // Không đưa network call vào DraftContent.body.
    }
}

struct DraftRoute: View {
    @ObservedObject var model: DraftScreenModel

    var body: some View {
        DraftContent(
            state: model.state,
            onNoteChange: model.noteChanged,
            onSave: model.save
        )
    }
}
~~~

`save()` là **sườn contract**, chưa triển khai lệnh ghi thực tế; mã này dùng để minh họa dependency injection và tách View khỏi use case. App thật phải cập nhật state theo MainActor, đảm bảo commit và xử lý lỗi có ý nghĩa. Với `@Observable`/Observation của toolchain mới, nguyên tắc tách trách nhiệm tương tự; không nên chuyển mọi logic nghiệp vụ vào `View.body` chỉ vì SwiftUI observation tự động.

**Ownership:** `@StateObject` phù hợp khi một view tạo/sở hữu model trong lifetime của nó, `@ObservedObject` khi model do nơi khác tạo và truyền vào. Việc đổi annotation không làm một Task/operation bền vững qua process death.

### 11.1. SwiftUI .task có thể bị hủy khi View biến mất

`.task` và `.task(id:)` phù hợp với fetch/tính toán **chỉ còn ý nghĩa khi màn hình đang hiển thị**. UI state cần xử lý cancellation và stale result. Việc “Lưu phiếu” đã cam kết hoặc “Upload chờ đồng bộ” cần owner và persistent state ngoài view; không giữ hoạt động đó trong một UI-only task rồi trông đợi nó tiếp tục sau khi user Back hoặc app bị hệ thống thu hồi.

### 11.2. Vì sao Preview nên nhận trực tiếp Content?

Nếu Preview tạo `DraftScreenModel` thật và phải fake cả Keychain, URLSession, Core Data và push SDK, trách nhiệm Preview đã quá rộng. Preview trực tiếp Content giúp tập trung vào bố cục; unit/integration test của model kiểm tra orchestration. Đây là **tách bài kiểm tra theo hợp đồng**, không phải bỏ qua kiểm tra luồng thật.

## 12. Side effects đúng chỗ: render không phải nơi thực thi lệnh

Một màn hình khai báo có thể bị render nhiều lần. Mẫu nguy hiểm Android:

~~~kotlin
@Composable
fun BadDraftContent(repository: DraftRepository) {
    // SAI: mỗi recomposition có thể kích hoạt lệnh đồng bộ lần nữa.
    repository.startSyncAll()

    Text("Đang đồng bộ")
}
~~~

Tương tự ở iOS:

~~~swift
struct BadDraftView: View {
    let syncService: SyncService

    var body: some View {
        // SAI: body được đánh giá lại, không phải một lần duy nhất.
        syncService.startSyncAll()
        return Text("Đang đồng bộ")
    }
}
~~~

Hai đoạn trên là **anti-pattern minh họa**; các type và phương thức dịch vụ được giả định tồn tại. Điểm sai không nằm ở cú pháp cụ thể mà ở việc **render tạo side effect nghiệp vụ**. Việc đồng bộ nên do event/use case hoặc persistent scheduler khởi tạo, sau đó UI quan sát kết quả.

### 12.1. Android Compose có API effect riêng

| API | Dùng cho | Không nên dùng để |
| --- | --- | --- |
| `LaunchedEffect(key)` | Coroutine gắn với composition/key, được cancel/restart khi key đổi | Đảm bảo upload nghiệp vụ sống qua process death |
| `DisposableEffect(key)` | Đăng ký và hủy listener/tài nguyên của UI | Lưu dữ liệu hoặc thay thế repository |
| `rememberUpdatedState` | Đọc callback/value mới nhất trong effect có lifetime cần ổn định | Lưu data offline dài hạn |
| `rememberCoroutineScope` | Launch thao tác coroutine gắn composition từ sự kiện | Cam kết background job luôn hoàn tất sau khi view mất |
| `collectAsStateWithLifecycle` | Quan sát Flow theo vòng đời Android | Gọi lại database trong từng recomposition |
| `SideEffect` | Công bố state Compose đã commit tới hệ thống ngoài theo contract | Lặp hành động nghiệp vụ không idempotent |

Ví dụ một listener thuần phục vụ UI:

~~~kotlin
@Composable
fun VisibleEventListener(
    source: ListenerSource,
    onEvent: () -> Unit
) {
    val latestCallback by rememberUpdatedState(onEvent)

    DisposableEffect(source) {
        val registration = source.register {
            latestCallback()
        }

        onDispose {
            registration.unregister()
        }
    }
}
~~~

`ListenerSource` và `registration` là interface/kiểu do app tự định nghĩa. Nếu callback từ SDK được gọi ở thread khác, adapter cần chuyển về context phù hợp trước khi thao tác với UI. Mã này chỉ cho thấy **setup/cleanup resource thuộc UI**, không phải ví dụ triển khai scheduler.

### 12.2. SwiftUI .task, onDisappear và scenePhase

- `.task(id:)` hữu ích cho truy vấn search/preview theo ID; task cũ cần được hủy và kết quả cũ không được ghi đè view mới.
- `onDisappear` có thể được gọi do điều hướng hoặc thay đổi hierarchy; không bảo đảm là sự kiện cuối trước khi process chết.
- `scenePhase` phản ánh activity của scene, không thay thế trạng thái một màn hình con. Trên iPad, nhiều scene có thể có vòng đời khác nhau.
- Với background upload và công việc đã được cam kết, dùng service/persistent state và API iOS được thiết kế cho tác vụ nền theo use case, không phải `Task.detached` chỉ để tránh hủy UI.

**Nguyên tắc điều phối:** Side effect chỉ có ý nghĩa khi màn hình còn hiển thị thì thuộc screen owner. Side effect phải hoàn tất theo lời hứa với người dùng thì thuộc use case/repository/business queue có tính bền vững.

## 13. Trạng thái Loading, Empty, Error, Offline và Permission

Một Preview chỉ có màn hình “thành công” là chưa đủ cho ứng dụng thực.

| State | Điều UI phải diễn đạt | Tầng khác phải làm |
| --- | --- | --- |
| **Loading** | Progress/skeleton, tránh nhấp nháy “không có dữ liệu” | Query repository/cache/network |
| **Empty** | Dữ liệu thật sự rỗng, CTA tạo phiếu | Phân biệt empty và query lỗi |
| **Ready** | Dữ liệu được phép hiển thị | Domain/backend kiểm tra account/quyền |
| **Saving** | Lưu chưa được xác nhận, khóa nút Save trùng | Ghi transaction, validation, xử lý I/O |
| **OfflinePending** | Đã lưu local, chưa được server xác nhận | Persistent store + queue + idempotency |
| **PermissionDenied** | Xin quyền/hướng dẫn Settings hoặc fallback | Android/iOS permission adapter lấy trạng thái OS |
| **AuthRequired** | Đăng nhập lại, không lộ dữ liệu account trước | Session manager và backend |
| **Error** | Thông báo có cách khắc phục, không che dữ liệu đã lưu | Phân loại recoverable/permanent/auth/storage errors |

Khi một trạng thái loại trừ trạng thái khác, dùng sealed class/enum thay vì nhiều Boolean mâu thuẫn.

Android:

~~~kotlin
sealed interface DraftLoadState {
    data object Loading : DraftLoadState
    data object Empty : DraftLoadState
    data object AuthRequired : DraftLoadState
    data class Ready(val draft: DraftUiState) : DraftLoadState
    data class Error(val message: String) : DraftLoadState
}
~~~

iOS:

~~~swift
enum DraftLoadState {
    case loading
    case empty
    case authRequired
    case ready(DraftViewData)
    case error(message: String)
}
~~~

Nếu màn hình đang hiển thị cache hợp lệ mà có một request refresh chạy song song, có thể giữ `Ready(data, isRefreshing=true)` thay vì thay toàn màn hình bằng Loading. Quy tắc quan trọng là **state phản ánh chính xác cam kết dữ liệu**, không biến mất mạng thành “không có phiếu”.

### 13.1. Không hiển thị nguyên exception cho người dùng

Stack trace, URI nội bộ, token hoặc raw server response không phải error message dành cho UI. Data/domain phân loại lỗi; screen owner chuyển thành mã hoặc thông điệp an toàn, có thể bản địa hóa. Preview/test nên dùng dữ liệu giả và không chụp màn hình chứa PII.

## 14. Fake, stub, mock và seam để kiểm soát phụ thuộc

| Loại | Đặc điểm | Dùng khi nào |
| --- | --- | --- |
| **Sample UI state** | Chỉ là object cố định | Preview, layout/snapshot, component test |
| **Fake repository** | Implementation đơn giản có hành vi thật theo một hợp đồng | ViewModel test, kịch bản save/observe |
| **Stub** | Trả kết quả định trước | Test Loading/Error/Empty/Auth |
| **Mock/spy** | Ghi nhận lời gọi hoặc yêu cầu đúng tham số | Test SaveClicked gọi use case một lần |
| **Real local store** | Room/SQLite/Core Data thật trong môi trường test | Transaction, migration, data observation |
| **Backend sandbox** | Dịch vụ test có auth và dữ liệu giả | Integration gần production |
| **Device E2E** | UI, SDK, OS permission và network thật | Lifecycle, sensor, release behavior |

Một Content preview không nên yêu cầu dựng toàn bộ graph Hilt/Keychain. **Sample state là seam nhỏ nhất**. Khi test screen owner, đưa fake repository. Khi test transaction, dùng database thật với test fixture. Chọn dụng cụ theo hợp đồng cần xác minh, không cố “mock mọi lớp”.

### 14.1. Kotlin fake repository cho test

~~~kotlin
interface DraftRepository {
    fun observe(draftId: String): Flow<Draft>
    suspend fun saveNote(draftId: String, note: String)
}

class FakeDraftRepository(initial: Draft) : DraftRepository {
    private val value = MutableStateFlow(initial)

    var saveCallCount: Int = 0
        private set

    override fun observe(draftId: String): Flow<Draft> =
        value.filter { it.id == draftId }

    override suspend fun saveNote(
        draftId: String,
        note: String
    ) {
        require(value.value.id == draftId)
        saveCallCount += 1
        value.value = value.value.copy(note = note)
    }
}
~~~

`Draft` là domain data class do app khai báo; ví dụ cần Kotlin Coroutines Flow và các import phù hợp. Fake mô phỏng một phiếu, không phải database thật và không có authorization. Nếu test cần kiểm tra “không hiển thị phiếu của account A sau login B”, cần fake model/queries có **account partition** và unit test tại owner/use case.

### 14.2. Swift protocol và actor fake

~~~swift
protocol DraftSaving {
    func save(draftID: String, note: String) async throws
}

actor FakeDraftSaver: DraftSaving {
    private var savedIDs: [String] = []

    func save(draftID: String, note: String) async throws {
        savedIDs.append(draftID)
    }

    func savedCount() -> Int {
        savedIDs.count
    }
}
~~~

Một unit test có thể gọi `try await fake.save(...)` rồi lấy `let count = await fake.savedCount()` và assert. Đây là test logic giả lập, **không chứng minh database đã ghi bền vững qua app restart**. Chứng minh persistence cần test với storage thật và kịch bản process death theo OS.

### 14.3. Không đưa fake vào binary phát hành như bypass bảo mật

Các flag khởi chạy/fixture dùng trong UI test phải có đường inject được kiểm soát; tuyệt đối không để một launch argument đơn giản bật quyền admin, chuyển server tùy ý hoặc bỏ qua authentication ở bản phát hành production. Fake repository nên được cấu hình trong **test target/build configuration** hoặc composition root được bảo vệ theo chính sách nhóm.

## 15. Android Compose UI tests: assert event và trạng thái

Với `DraftContent` đã định nghĩa ở mục 6, test dưới đây không cần ViewModel, network hay database:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class DraftContentTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun clickingSaveEmitsOneEvent() {
        var saveCalls = 0

        composeRule.setContent {
            MaterialTheme {
                DraftContent(
                    state = DraftUiState(
                        draftId = "F-204",
                        note = "Ghi chú thử",
                        syncStatus = SyncStatus.PENDING
                    ),
                    onNoteChange = {},
                    onSave = { saveCalls += 1 }
                )
            }
        }

        composeRule.onNodeWithTag("draft.save")
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, saveCalls)
        }
    }

    @Test
    fun savingStateDisablesSave() {
        composeRule.setContent {
            DraftContent(
                state = DraftUiState(
                    draftId = "F-204",
                    note = "",
                    syncStatus = SyncStatus.SYNCING,
                    isSaving = true
                ),
                onNoteChange = {},
                onSave = {}
            )
        }

        composeRule.onNodeWithTag("draft.save")
            .assertIsNotEnabled()
    }
}
~~~

Code cần `androidx.compose.ui.test`, AndroidJUnit4, Compose test rule và các import tương ứng; test runner/dependencies được cấu hình trong project. **Kết quả PASS chứng minh contract UI**, không phải Room đã commit.

### 15.1. Test TextField với state host nhỏ

Một method bổ sung trong class test trên:

~~~kotlin
@Test
fun editingNoteEmitsText() {
    var latest = ""

    composeRule.setContent {
        var note by remember { mutableStateOf("") }

        DraftContent(
            state = DraftUiState(
                draftId = "F-204",
                note = note,
                syncStatus = SyncStatus.PENDING
            ),
            onNoteChange = {
                latest = it
                note = it
            },
            onSave = {}
        )
    }

    composeRule.onNodeWithTag("draft.note")
        .performTextInput("Ngoại tuyến")

    composeRule.runOnIdle {
        assertEquals("Ngoại tuyến", latest)
    }
}
~~~

Host state trong test tương tự Preview: khi người dùng nhập, callback cập nhật state để UI render lại. Nhưng muốn chứng minh validation “ghi chú tối đa N ký tự” hoặc “user không có quyền sửa”, phải test thêm policy/use case và backend authorization. UI disable một nút **không phải biện pháp bảo mật**.

### 15.2. Semantics tree và sự khác biệt với testTag

Compose có merged/unmerged semantics tree; một thành phần con có thể bị merge nên test không tìm thấy node dù giao diện vẫn đúng. Kiểm tra semantics và matcher tương ứng trước khi thêm tag vô tội vạ. `testTag` dùng để ổn định automation; nhãn có ý nghĩa, role, state description và accessibility actions mới phục vụ TalkBack.

## 16. iOS XCTest/XCUITest: kiểm tra hành vi người dùng

Trên iOS, XCUITest thường tìm element qua accessibility tree. Với `DraftContent` ở mục 9 đã có `accessibilityIdentifier("draft.save")`:

~~~swift
import XCTest

final class DraftScreenUITests: XCTestCase {
    func testSavingDisablesSaveButton() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-ui-testing",
            "-fixture",
            "draft-saving"
        ]
        app.launch()

        let saveButton = app.buttons["draft.save"]
        XCTAssertTrue(
            saveButton.waitForExistence(timeout: 5)
        )
        XCTAssertFalse(saveButton.isEnabled)
    }
}
~~~

`-ui-testing` và `-fixture draft-saving` là **giả định về một hợp đồng do ứng dụng test tự thiết kế**, không phải tham số mặc định của SwiftUI. App cần có một composition root nhận fixture trong cấu hình test thích hợp và hiển thị màn hình Saving. Không nên đem cơ chế bỏ qua auth hoặc mock dữ liệu production ra bản App Store.

### 16.1. Unit test và UI test kiểm tra hai trách nhiệm

| Hành vi | Unit test | UI test |
| --- | --- | --- |
| Quy tắc “không cho lưu khi dữ liệu thiếu” | Kiểm tra validation policy | Nút Save disable hoặc hiển thị lỗi |
| Event Save gọi use case một lần | Test ViewModel/coordinator với spy | Nhấn Save và quan sát state/fixture |
| Room/Core Data commit | Integration với database thật | Chỉ quan sát UI từ repository sau commit |
| Deep link vào phiếu | Parse/authorization tests | Launch với link và kiểm tra route |
| Permission bị từ chối | Fake permission result | Thao tác OS dialog trên thiết bị/simulator phù hợp |
| Background sync sau process death | Persistent work tests | Device/integration test với lifecycle thật |

**Không bắt UI test chịu trách nhiệm chứng minh tất cả nghiệp vụ.** Nó dễ chậm và khó khống chế hơn unit test. Dùng nhiều lớp test bổ sung, không thay thế nhau.

### 16.2. Identifier và VoiceOver label có mục đích khác nhau

`accessibilityIdentifier` định vị element cho automation; `accessibilityLabel`/nội dung của Button giúp người dùng VoiceOver hiểu nó. Một identifier kỹ thuật như `draft.save` không phải là văn bản tiếng Việt nên được đọc to cho người dùng. Đừng nhúng token, URI riêng tư hay email khách hàng vào accessibility identifier.

## 17. Snapshot/golden tests và giới hạn của ảnh so sánh

Visual regression test thường so ảnh kết quả render với baseline đã được review. Nó hữu ích cho giao diện khai báo vì các trạng thái được cung cấp cụ thể.

| Snapshot | Điểm cần kiểm tra | Lỗi phổ biến |
| --- | --- | --- |
| Pending – light | Nhãn “Chờ đồng bộ” và nút Save | Thiếu chỉ báo offline |
| Pending – dark | Màu nền/contrast | Chữ không đọc được |
| Error – text dài | Không tràn, có retry/cách khắc phục | Lỗi bị cắt hoặc nút bị che |
| Saving | Nút disable và progress | Người dùng nhấn lặp |
| Thiết bị compact | Scroll và vùng chạm | Nút nằm ngoài màn hình |
| Font lớn/Dynamic Type | Không chồng chữ | Không đáp ứng accessibility |
| Tiếng Việt | Label dài, dấu, ngắt dòng | Cắt chữ |
| Tablet/iPad | Khoảng trắng, responsive layout | Bố cục quá rộng |

### 17.1. Làm ảnh ổn định

Để snapshot có thể lặp lại, cố định những nguồn khác biệt:

- OS/simulator/emulator, theme, density, kích thước và font scale.
- Locale, format ngày giờ, múi giờ test nếu UI thể hiện chúng.
- Clock giả cố định thay vì `Date()`/`Instant.now()` dùng trực tiếp.
- Ảnh fixture tĩnh thay vì tải qua internet.
- ID và thứ tự danh sách ổn định, không phụ thuộc random data.
- Animation state và asynchronous rendering được điều khiển đúng API test.
- Phiên bản SDK/design system và font.

**Không tự động chấp thuận baseline mới chỉ để CI xanh.** Khi ảnh khác, phải xác nhận thay đổi chủ đích và kiểm tra ảnh hưởng accessibility.

### 17.2. Snapshot không thay hành vi

Ảnh giống baseline **không chứng minh**:
- nút Save có gọi đúng event không;
- nhấn hai lần có gửi request trùng không;
- một ViewModel có dùng dữ liệu của account cũ không;
- permission bị thu hồi có được xử lý không;
- database có thể khôi phục sau process death không;
- tác vụ nền có hoạt động theo chính sách hệ điều hành không.

Kết hợp snapshot với assertions tương tác, unit/integration và device QA.

## 18. Determinism: kiểm soát thời gian, mạng và thứ tự kết quả

Những nguồn không ổn định trong Preview/test:

~~~text
Clock            -> FixedClock (test), system clock (prod)
ID generator     -> Known IDs (test), UUID (prod)
Repository       -> Fake/fixture (preview), real DB (prod)
Image loader     -> Static image (snapshot), network/cache (prod)
Permission port  -> Fake DENIED/GRANTED (component test), OS API (device)
Session          -> Fake account A/B (test), auth manager (prod)
Scheduler        -> Manual/fake (unit test), OS background mechanism (prod)
~~~

Không cần tạo abstraction cho mọi phép cộng hay font. Chỉ bọc **phụ thuộc gây I/O, side effect hoặc tính ngẫu nhiên** mà test cần chủ động điều khiển.

### 18.1. Race condition khi người dùng thay query

Kịch bản:

1. User tìm “ca”, request A bắt đầu.
2. User đổi thành “camera”, request B bắt đầu.
3. B hoàn tất trước và màn hình hiện kết quả B.
4. A trả về muộn, ghi đè state thành kết quả A.

Giải pháp đặt ở screen owner: cancel A khi query đổi, kiểm tra cancellation sau await, gắn request generation/query ID khi cần, không áp kết quả cũ. Android có thể dùng `collectLatest` hoặc coroutine job được quản lý; SwiftUI dùng `.task(id:)` hoặc Task handle. Nếu SDK không hỗ trợ cancellation đúng cách, request generation ID vẫn cần thiết.

Test phải dùng fake service **điều khiển được thứ tự hoàn tất**, không dùng `sleep` thời gian ngẫu nhiên rồi hy vọng CI tái hiện được.

### 18.2. Backend xác nhận revision cũ

Một Worker gửi revision 3 của F-204, nhưng user đã sửa lên revision 4. Server xác nhận revision 3. Không được hiển thị “Đã đồng bộ” cho revision 4. Repository/use case phải so revision/operation ID khi cập nhật storage; UI state chỉ trình bày kết quả đã được xác minh.

### 18.3. Logout A, login B

Callback của account A có thể trả về sau khi account B đã đăng nhập. Owner phải hủy, phân vùng query/cache theo account và không phát dữ liệu A vào UI B. Server phải enforce quyền thực sự. Preview một trạng thái B đẹp **không đủ**; cần test chuyển session trong lúc request đang chạy.

## 19. Camera, permission, auth và SDK native không thuộc View thuần

Một Preview “Camera được cấp quyền” chỉ là phép dựng UI **nếu adapter báo có quyền**; nó không tự xin quyền hệ điều hành hay kiểm tra phần cứng.

| Phụ thuộc | Ranh giới đúng | Bài test phù hợp |
| --- | --- | --- |
| CameraX/AVFoundation | Camera/session owner, quyền và lifecycle adapter | Test trên thiết bị với granted/denied/revoked |
| LocationManager/CoreLocation | Location adapter, permission/current capability | Thiết bị, GPS, background policy |
| Android Activity Result / iOS picker | UI event mở picker và adapter kết quả | Instrumented/UI tests với OS flow |
| Keychain/Keystore | Credential/session service | Security/integration tests và logout |
| Room/Core Data/SQLite | Repository | Transaction, migration, process restart |
| WorkManager/BGTaskScheduler | Business queue + scheduler adapter | Job state, constraint, background/device QA |
| Push notification | Notification integration | Entitlement/config + device test |
| Auth backend | Use case/repository & backend | Integration/E2E có tài khoản giả và policy |

Không làm Preview chạy được bằng cách tự thêm permission giả vào production, chuyển sang host production hay lưu credentials trong mã UI. Preview chỉ cần data mẫu; test hệ điều hành thật phải diễn ra ở môi trường đúng.

### 19.1. Ví dụ giao diện permission denied

~~~text
CameraUiState(
  permission = DENIED,
  deviceAvailable = true,
  explanatoryText = "Bạn cần cho phép truy cập camera",
  action = OPEN_SETTINGS
)
  -> CameraContent(state, onRequestPermission, onOpenSettings)
~~~

Khi nhấn nút, UI phát event. Android/iOS adapter mới gọi API xin quyền/mở Settings theo contract; khi app trở lại foreground, owner kiểm tra lại OS permission và phát state mới. Không giữ `hasPermission=true` từ một singleton đã cũ rồi cho rằng quyền không bao giờ bị thu hồi.

## 20. Case Study: phiếu F-204 lưu ngoại tuyến và đồng bộ nền

Giả sử ứng dụng `FieldNotes` cho nhân viên nhập ghi chú và ảnh, lưu offline, sau đó đồng bộ.

**Bối cảnh mẫu (dữ liệu giả):**

~~~text
Draft:
  id = F-204
  account = test-account-A
  note = "Kiểm tra ảnh sau mưa"
  localRevision = 3
  localSave = COMMITTED
  syncState = PENDING
  attachmentState = READY
~~~

Presentation state có thể đơn giản:

~~~text
DraftUiState:
  title = "Phiếu F-204"
  note = "Kiểm tra ảnh sau mưa"
  syncLabel = "Đã lưu ngoại tuyến • Chờ đồng bộ"
  isSaving = false
  canRetry = true
~~~

**Không đưa access token, quyền backend nội bộ hoặc raw GPS vào View state** nếu UI không cần hiển thị. Dữ liệu sản phẩm thật có thể chứa PII nên không dùng làm fixture mặc định.

### 20.1. Đường đi của SaveClicked

~~~mermaid
flowchart TD
    USER["Nhấn Lưu"] --> EVENT["SaveClicked"]
    EVENT --> USECASE["SaveDraftUseCase"]
    USECASE --> AUTH["Kiểm tra account/validation"]
    AUTH --> DB["Commit vào local store + PENDING"]
    DB -->|"Success"| UI["UI: Đã lưu offline, chờ đồng bộ"]
    DB -->|"Error"| ERROR["UI: Chưa lưu, có Retry"]
    DB --> QUEUE["Persistent outbox"]
    QUEUE --> SCHEDULE["Android WorkManager / iOS background mechanism"]
    SCHEDULE --> NETWORK["HTTPS + auth + idempotency"]
    NETWORK --> RESULT["Lưu revision đã xác nhận"]
    RESULT --> UI
~~~

Không đưa WorkManager/BGTaskScheduler vào Content. Nếu app bị hệ thống kill ngay sau khi Room/SQLite commit nhưng trước khi enqueue job, **outbox/reconciliation** phải giúp phát hiện bản ghi PENDING để xếp lịch lại. UI preview có thể render trạng thái Pending; chỉ device/integration test mới chứng minh công việc được thực hiện đúng.

### 20.2. Hai Preview quan trọng

**Pending/offline:** bản nháp đã lưu local nhưng server chưa xác nhận. Nút có thể có hành động “Thử đồng bộ” nếu chính sách cho phép. Không gọi “Đã đồng bộ” chỉ vì lưu database thành công.

**Permission denied:** ảnh chưa thể lấy hoặc URI hết quyền đọc. UI hướng dẫn chọn lại file/cấp quyền, không tự bypass permission. Nếu ảnh đã sao chép vào app-private storage, trạng thái phải phân biệt file sẵn có với URI ngoài tạm thời.

### 20.3. Rủi ro lifecycle

- Android ViewModel có thể mất khi process death; SwiftUI `@State` cũng không tự là persistent store.
- Công việc background chịu OS scheduling và không được bảo đảm chạy đúng giây.
- Một Compose `LaunchedEffect` hoặc SwiftUI `.task` gắn màn hình có thể bị cancel khi user rời; **không nên là owner của việc lưu/đồng bộ đã cam kết**.
- Việc dùng framework đa nền tảng không xóa giới hạn của Android/iOS permission, lifecycle, background và SDK native.

## 21. Accessibility, locale và responsive design là một phần testability

Một màn hình có thể đẹp trong IDE nhưng khó sử dụng với TalkBack/VoiceOver.

| Khía cạnh | Android Compose | iOS SwiftUI |
| --- | --- | --- |
| Nhãn dễ hiểu | `Text`, `contentDescription` khi cần | `Text`, `accessibilityLabel` |
| Trạng thái | `stateDescription` và semantics | `accessibilityValue`/hint theo trường hợp |
| Test identifier | `testTag` | `accessibilityIdentifier` |
| Cỡ chữ | Font scale, layout và scroll | Dynamic Type và layout thích ứng |
| Chế độ tối | Compose Material theme | Color scheme |
| Điều khiển ngoài cảm ứng | TalkBack, switch/keyboard | VoiceOver, Switch Control, keyboard |
| Thứ tự đọc | Semantics grouping/traversal | Accessibility grouping/sort priority |

Preview nên kiểm tra ít nhất một mẫu tiếng Việt dài, cỡ chữ lớn và màu tương phản. UI test/accessibility audit trên thiết bị hoặc công cụ được hỗ trợ cần xác minh nhãn và thao tác thực, không chỉ nhìn hình.

Một thay đổi state như “Đang lưu → Đã lưu” phải có khả năng được người dùng dùng screen reader nhận biết khi phù hợp; không chỉ đổi màu chấm trạng thái. Identifier để test **không phải text cho VoiceOver đọc**.

### 21.1. Định dạng địa phương

Ví dụ ngày tháng, số, giờ và văn bản phụ thuộc locale nên có formatter/helper nhận timezone/locale rõ. Dùng fixed clock trong test để snapshot không đổi từng phút. Không chèn `Date()` hoặc `LocalDateTime.now()` trực tiếp vào mọi View Preview nếu muốn so ảnh ổn định.

## 22. Lỗi phổ biến và cách khắc phục

| Mẫu sai | Hậu quả | Sửa thế nào |
| --- | --- | --- |
| Preview tạo ViewModel thật, yêu cầu Hilt/Keychain/network | Không preview được, test chậm | Content nhận state/callback; Route inject dependencies |
| UI gọi API từ Compose body/SwiftUI body | Recomposition làm request lặp | Chuyển vào use case/lifecycle effect phù hợp |
| Mọi UI state nằm trong singleton | Rò dữ liệu và phụ thuộc process RAM | Owner theo screen/session; persistence ở storage |
| UI trực tiếp kiểm tra role rồi xóa trên API | Business logic phân tán, dễ bypass | Domain/backend authorization; UI chỉ phát ý định |
| View chứa cả database entity/credential | Tăng coupling, nguy cơ rò thông tin | Map sang presentation state tối thiểu |
| Chỉ Preview trạng thái Ready | Bỏ qua loading, offline, lỗi/quyền | Tạo state mẫu và PreviewParameter |
| Nhấn Lưu là hiển thị “Đã lưu” ngay | Commit có thể thất bại | Chỉ thông báo sau kết quả lưu thành công |
| WorkManager được gọi trong render | Job trùng hoặc bị tạo lại sai | Use case/queue + reconciliation |
| SwiftUI `.task` làm chủ upload quan trọng | View biến mất, task có thể bị hủy | Business owner và mechanism nền thích hợp |
| UI test chỉ nhìn screenshot | Không chứng minh event/permission/persistence | Assertions semantics/interaction + integration |
| Fake test backend trong production | Khả năng bypass/host sai | Tách test target/build configuration, review security |
| Snapshot chứa ảnh remote, thời gian thực | Test không ổn định | Fixed clock, static fixture, môi trường chụp cố định |
| TestTag xem như nhãn accessibility | Người dùng screen reader không hiểu | Label/value/role riêng cho accessibility |
| Ngăn nút Delete là coi như bảo mật | Client khác vẫn gọi backend được | Server-side authorization |
| Race request cũ đè request mới | Hiển thị sai phiếu hoặc account | Cancel + generation/revision/account checks |
| ViewModel mất khi process death nên mất phiếu | Dữ liệu chỉ ở RAM | Commit Room/Core Data/SQLite rồi đọc lại |

## 23. Bài tập thực hành và tự đối chiếu

**Bài A — Phân ranh giới.** Một Composable trực tiếp gọi `hiltViewModel()`, mở Room, đọc token và render danh sách. Preview chỉ hoạt động khi app được khởi động. Hãy đề xuất một cặp `DraftRoute`/`DraftContent` để Preview không cần Room hoặc đăng nhập, nhưng app vẫn giữ DI thật.

**Bài B — SwiftUI Binding.** Vì sao một `TextField` nhận `Binding(get: { state.note }, set: { _ in })` có thể không phản ánh input của người dùng? Thiết kế Preview host với `@State` và callback đúng.

**Bài C — Save offline.** Người dùng nhấn “Lưu” rồi mất mạng. App hiển thị “Đồng bộ thành công” vì Room đã commit bản nháp. Hãy chỉ ra lỗi ngữ nghĩa và cách thiết kế state/lưu trữ khác.

**Bài D — Snapshot.** Một baseline được chụp bằng ảnh tải từ internet và dòng “Vừa cập nhật lúc 10:23”. CI khác giờ/khác thiết bị thì ảnh khác. Đề xuất các dependency cần cố định và test hành vi cần bổ sung.

**Bài E — Quyền Camera.** Preview trên Android hiển thị nút camera enabled. Có thể kết luận CameraX sẽ hoạt động khi user đã thu hồi quyền trong Settings không? Nêu các lớp test bắt buộc.

**Bài F — Race condition.** Query A bắt đầu trước B nhưng trả về sau B. Hãy nêu cách kiểm soát thứ tự và assertion chứng minh UI chỉ hiển thị kết quả của query mới nhất.

**Bài G — Thay đổi tài khoản.** Trong khi account A đang tải phiếu F-204, user chuyển sang B. Callback A trả về. Bạn sẽ bảo vệ ranh giới UI/domain/storage ra sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Để Route lấy ViewModel qua DI và collect state theo lifecycle; Content chỉ nhận `DraftUiState`/callback, Preview trực tiếp Content với sample state.
- **B:** Setter no-op không phát state mới; TextField phụ thuộc Binding getter, nên sau render sẽ quay về dữ liệu cũ. Host dùng `@State var note`, truyền setter cập nhật note để view vẽ lại.
- **C:** “Đã lưu offline” khác “Đã đồng bộ”. Repository ghi PENDING; UI hiển thị Pending, scheduler retry khi OS cho phép, chỉ chuyển Synced sau backend xác nhận.
- **D:** Dùng fixed clock/timezone, ảnh fixture tĩnh, OS/locale/theme/font cố định; thêm test callback, disabled state và accessibility vì snapshot không chứng minh tương tác.
- **E:** Không. Preview chỉ là state giả; phải kiểm tra permission adapter, device camera, luồng cấp/thu hồi quyền, lifecycle và bản build thực.
- **F:** Cancel request cũ, kiểm tra cancellation/generation ID sau await; fake service trả B trước A, assert UI vẫn chỉ hiển thị B.
- **G:** Phân vùng repository/cache theo account, hủy hoặc bỏ kết quả thuộc session A, kiểm tra authorization tại backend, không dựa vào ID UI hoặc state cũ.

</details>

## 24. Checklist review và CI

**Kiến trúc và state**

- [ ] Content nhận state và callback, không tự tạo repository/SDK client.
- [ ] Render không gọi API, ghi database hay tạo job nghiệp vụ.
- [ ] UI State, user event và effect được phân biệt.
- [ ] State hoisting có owner rõ, không nhân đôi bản dữ liệu dễ mất đồng bộ.
- [ ] Loading/Empty/Ready/Error/Offline/Permission/Auth có ngữ nghĩa nhất quán.
- [ ] UI chỉ hiển thị “Đã lưu” sau khi persistence xác nhận theo contract.

**Preview và dữ liệu mẫu**

- [ ] Compose @Preview hoặc SwiftUI Preview dựng được offline, error và saving.
- [ ] Preview không phụ thuộc production auth, network, camera hay user data thật.
- [ ] Mẫu có chuỗi dài, dark mode, font lớn và locale sản phẩm.
- [ ] Mock/fake không trở thành security bypass trong production.
- [ ] Cấu hình Xcode/Compose tooling tương thích SDK/deployment target.

**Kiểm thử và accessibility**

- [ ] Unit test mapper/validation/domain policy.
- [ ] UI component test tương tác note/Save và nút disabled.
- [ ] Integration test persistence, account partition, retry/idempotency.
- [ ] Device test quyền camera/location, offline, lifecycle và background theo OS.
- [ ] Snapshot baseline có môi trường và dữ liệu ổn định, được review trước khi cập nhật.
- [ ] TalkBack/VoiceOver có label, state/value đúng; identifier không chứa PII.
- [ ] Thử race A-after-B và logout A → login B khi request đang chạy.

**Phát hành**

- [ ] Test đúng variant/configuration, target SDK/deployment target và thiết bị đại diện.
- [ ] Xác minh bản Release/TestFlight, không chỉ IDE Preview.
- [ ] Không log token/ảnh riêng tư/dữ liệu người dùng ở screenshot và console.
- [ ] Không để UI gửi nghiệp vụ lặp khi recomposition hoặc scene/view restart.
- [ ] Tài liệu test chỉ mô tả những bước đã kiểm chứng; Preview PASS không được coi là QA sản phẩm hoàn chỉnh.

## 25. Tổng kết

- **Preview hiệu quả là kết quả của kiến trúc rõ ràng**, không phải một annotation có thể thay mọi lớp.
- UI khai báo nên **render từ state và phát event**, không trực tiếp xử lý logic nghiệp vụ hoặc tạo side effect mỗi lần body/recomposition.
- **State hoisting** đặt state tại owner phù hợp: local UI ở view, state màn hình ở ViewModel/Observable model, dữ liệu bền vững ở repository/storage, đồng bộ nền ở service/scheduler.
- **Jetpack Compose @Preview/@PreviewParameter** và **SwiftUI #Preview/PreviewProvider** đều giúp dựng nhiều trạng thái với dữ liệu giả, nhưng có yêu cầu toolchain và giới hạn khác nhau.
- **Testability cần nhiều tầng:** unit cho policy/mapper, UI tests cho tương tác, integration cho persistence/network, device tests cho permission/lifecycle/background, snapshot cho visual regression.
- **Một nút disabled không phải authorization**, “đã lưu offline” không phải “đã đồng bộ”, và một Preview đẹp không chứng minh app hoạt động sau process death.
- **Tính quyết định, accessibility và dữ liệu test an toàn** giúp Preview/test đáng tin hơn và tránh rò rỉ dữ liệu.

Một màn hình tốt **không chỉ đẹp trong IDE**. Nó phải dễ tạo các trạng thái khó, dễ kiểm thử hành vi, không thực thi nghiệp vụ ngoài ý muốn khi render và vẫn an toàn khi Android/iOS đổi quyền, mạng, account hoặc vòng đời ứng dụng.

## Tài liệu tham khảo chính thức

- Android Developers — [Jetpack Compose previews](https://developer.android.com/develop/ui/compose/tooling/previews).
- Android Developers — [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
- Android Developers — [State hoisting](https://developer.android.com/develop/ui/compose/state-hoisting).
- Android Developers — [Side effects in Compose](https://developer.android.com/develop/ui/compose/side-effects).
- Android Developers — [Testing Compose apps](https://developer.android.com/develop/ui/compose/testing).
- Android Developers — [Test your app's accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing).
- Android Developers — [Lifecycle-aware coroutines and flows](https://developer.android.com/topic/libraries/architecture/coroutines).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [WorkManager and persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Apple Developer — [SwiftUI documentation](https://developer.apple.com/documentation/swiftui).
- Apple Developer — [Binding](https://developer.apple.com/documentation/swiftui/binding).
- Apple Developer — [State](https://developer.apple.com/documentation/swiftui/state).
- Apple Developer — [Xcode documentation](https://developer.apple.com/documentation/xcode).
- Apple Developer — [View.task](https://developer.apple.com/documentation/swiftui/view/task(priority:_:)).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [XCUIApplication](https://developer.apple.com/documentation/xctest/xcuiapplication).
- Apple Developer — [Accessibility](https://developer.apple.com/documentation/accessibility).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).

