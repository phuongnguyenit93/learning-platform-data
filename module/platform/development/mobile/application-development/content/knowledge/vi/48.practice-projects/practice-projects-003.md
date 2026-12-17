# Kiểm thử khôi phục trạng thái sau xoay màn hình, gián đoạn và process death

## Mục tiêu dự án

Trong dự án thực hành này, người học sẽ xây dựng và kiểm thử luồng soạn ghi chú hiện trường có thể tiếp tục an toàn khi ứng dụng bị xoay màn hình, chuyển sang nền, nhận gián đoạn hệ thống hoặc bị hệ điều hành kết thúc process.

Sau khi hoàn thành, người học có thể:

1. Phân biệt UI state tạm thời, state cần khôi phục sau configuration change, state cần phục hồi sau process death và dữ liệu nghiệp vụ phải lưu bền vững.
2. Xác định state nào nên đặt trong ViewModel, SavedStateHandle, `rememberSaveable`, `@SceneStorage` hoặc persistent storage.
3. Thiết kế draft repository có cơ chế lưu an toàn khi người dùng chỉnh sửa.
4. Xử lý lifecycle và interruption mà không mất dữ liệu hoặc tạo bản ghi trùng.
5. Kiểm thử Android Activity recreation, task restoration và system-initiated process death.
6. Kiểm thử iOS scene transitions, state restoration và việc app bị hệ điều hành terminate khi ở background.
7. Phân biệt process death có thể phục hồi state với force-stop, user force-quit và explicit discard.
8. Thiết kế test matrix bao gồm xoay màn hình, multi-window, app switch, permission sheet, cuộc gọi, low-memory, background/foreground và restart.
9. Thu thập evidence có thể đối chiếu: draft ID, revision, save state, lifecycle event, restoration result và duplicate count.
10. Xác định tiêu chí PASS/FAIL và điều kiện phát hành cho tính năng recovery.

Bài thuộc chương **Dự án thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung vào thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền. Vì vậy dự án dùng native lifecycle API của từng nền tảng và một bộ quy tắc nghiệp vụ nhất quán.

> **Nguyên tắc thiết kế:** UI restoration giúp người dùng quay lại đúng màn hình và vị trí đang làm. Durable persistence bảo vệ nội dung đã nhập. Hai việc này có liên quan nhưng không thay thế nhau.

**Phạm vi và dữ liệu:** Không có fixture nghiệp vụ bổ sung. Tên ứng dụng, draft ID, dữ liệu mẫu, thời điểm, số lượng test và kết quả minh họa trong bài là fixture tổng hợp. Không có thiết bị, build hoặc hệ thống thật nào được chạy khi soạn tài liệu. Không có ràng buộc bổ sung ngoài phạm vi module được giao.

## 1. Bối cảnh: FieldLog cần khôi phục bản nháp

### 1.1. Ứng dụng giả lập

FieldLog là ứng dụng ghi nhận công việc tại hiện trường. Người dùng tạo một báo cáo gồm:

- Tiêu đề.
- Mô tả sự việc.
- Mức độ ưu tiên.
- Địa điểm đã chọn.
- Ảnh đính kèm.
- Trạng thái lưu local và đồng bộ.

Ứng dụng có hai bản native:

- Android: Kotlin, Jetpack Compose, ViewModel, SavedStateHandle và Room.
- iOS: Swift, SwiftUI, scene lifecycle và persistent store native.

Người dùng có thể đang nhập báo cáo khi:

- Thiết bị đổi orientation hoặc kích thước cửa sổ.
- Họ mở app khác để tra cứu thông tin.
- Permission prompt hoặc system sheet xuất hiện.
- Có cuộc gọi hoặc interruption khác.
- App chuyển background và bị hệ điều hành kết thúc process.
- Thiết bị khởi động lại hoặc app được mở lại sau một khoảng thời gian.

Mục tiêu là khi quay lại, người dùng không phải nhập lại nội dung đã được lưu và không nhìn thấy trạng thái UI sai với dữ liệu thực tế.

### 1.2. Kịch bản người dùng

Một nhân viên tạo báo cáo:

~~~text
Draft ID: FLD-2048
Title: Rò rỉ nước tại phòng máy
Description: Phát hiện nước gần tủ điện phía đông.
Priority: High
Location: Building B / Room 03
Attachments: photo-01.jpg
Sync state: Pending
~~~

Người dùng nhập phần mô tả, chọn mức ưu tiên, mở camera hoặc photo picker, sau đó chuyển sang ứng dụng khác. Trong thời gian đó hệ điều hành có thể tạm dừng hoặc kết thúc app. Khi mở lại, app phải tải đúng draft và thể hiện chính xác phần nào đã lưu, phần nào còn đang chờ.

### 1.3. Vấn đề cần giải quyết

Một ứng dụng có thể vượt qua xoay màn hình nhưng vẫn mất dữ liệu sau process death. Ngược lại, nội dung có thể đã lưu trong database nhưng app lại mở về màn hình Home, khiến người dùng tưởng bản nháp biến mất. Vì thế cần kiểm thử riêng:

1. **UI continuity:** màn hình, tab, navigation destination, selection và scroll position.
2. **Draft durability:** nội dung người dùng đã nhập, attachment references và revision.
3. **Lifecycle correctness:** không chạy hai save/sync job cạnh tranh hoặc giữ callback của screen cũ.
4. **Recovery clarity:** trạng thái saved locally, saving, pending sync, conflict và failed được trình bày đúng.

### 1.4. Kết quả mong muốn

- Xoay màn hình không làm mất nội dung hoặc tạo draft mới.
- App switch và quay lại giữ được draft.
- System process death sau khi draft đã được persist không làm mất dữ liệu.
- App khôi phục đúng draft và navigation context hợp lệ.
- Attachment reference còn hợp lệ hoặc UI báo rõ nếu file không còn.
- Không tự gửi lại một mutation đã được server xác nhận.
- Không tuyên bố “đã lưu” trước khi local transaction thành công.
- User discard là hành động rõ ràng và không bị nhầm với process death.

### 1.5. Ngoài phạm vi

Lab không thiết kế backend đồng bộ đầy đủ, không xây camera/photo picker, không triển khai app production và không giả định OS đảm bảo app luôn được khôi phục đúng thời điểm. Tập trung vào state ownership, local durability, lifecycle và kiểm thử recovery.

## 2. Phân loại state trước khi chọn API

### 2.1. Bốn nhóm state

| Nhóm | Ví dụ | Vòng đời | Nơi lưu phù hợp |
| --- | --- | --- | --- |
| Ephemeral UI state | Menu đang mở, animation progress, hover/focus | Có thể mất khi view biến mất | Compose `remember` / SwiftUI `@State` |
| Restorable UI state | Draft ID đang mở, tab, navigation path, filter, scroll anchor | Cần khôi phục khi screen/scene được tái tạo | Android SavedStateHandle/rememberSaveable; iOS SceneStorage/restoration |
| Durable draft state | Title, description, priority, location, attachment metadata | Phải còn sau process death/relaunch | Room/Core Data/SwiftData/SQLite hoặc repository bền vững |
| Sync/transaction state | Pending mutation, server revision, idempotency key, upload state | Phải tồn tại qua retry và restart | Persistent database/outbox |

Không lưu mọi thứ vào một Bundle, SavedStateHandle hay SceneStorage. UI restoration chỉ nên giữ dữ liệu nhỏ, có thể serialize nhanh và có thể tái tạo. Nội dung nghiệp vụ và queue phải được persist riêng.

### 2.2. Ma trận quyết định cho từng field

| Field | Nhóm | Quy tắc khôi phục |
| --- | --- | --- |
| Current draft ID | Restorable UI | Lưu key nhỏ; sau restore load draft từ repository |
| Title | Durable draft | Persist sau mỗi thay đổi theo policy autosave |
| Description | Durable draft | Persist theo debounce có giới hạn và flush khi lifecycle thích hợp |
| Priority | Durable draft | Persist ngay khi lựa chọn |
| Location ID | Durable draft | Lưu stable identifier và display snapshot cần thiết |
| Attachment file reference | Durable metadata | Lưu file URL/ID và ownership; file nằm trong app storage |
| Selected tab | Restorable UI | Save state nhỏ |
| Scroll position | Restorable UI | Save anchor/index/offset nếu UX cần |
| Open overflow menu | Ephemeral UI | Không cần phục hồi |
| Keyboard visible | Ephemeral/system UI | OS quyết định; không ép mở lại |
| In-flight network socket | Runtime-only | Tạo request mới từ durable outbox |
| Pending upload operation | Durable sync state | Persist operation ID và trạng thái |
| Access token | Sensitive credential | Secure storage/session manager; không đưa vào saved UI state |

### 2.3. State không nên lưu trực tiếp

Không serialize:

- Activity, View, Compose state holder hoặc SwiftUI View.
- Context, UIViewController, file handle hoặc open database cursor.
- Bitmap lớn, full image bytes hoặc file content trong saved-state bundle.
- Coroutine, Task, callback closure hoặc network socket.
- Access token, refresh token, private key hay secret vào UI restoration payload.

Lưu identifier và khôi phục dependency từ owner phù hợp. Ví dụ, lưu `draftId` rồi truy vấn repository; không cố serialize toàn bộ object graph chứa platform resource.

### 2.4. State ownership

Mỗi state cần có một owner có thể trả lời:

- Ai tạo state?
- Ai được sửa?
- Khi nào state được persist?
- Ai khôi phục?
- Khi nào state hết hạn hoặc bị xóa?
- Nếu save thất bại, UI hiển thị điều gì?

Nếu ViewModel và Activity cùng là owner của một field hoặc SwiftUI view và singleton store cùng ghi nội dung, race condition có thể xuất hiện. Chọn một nguồn dữ liệu chuẩn và để UI quan sát state từ nguồn đó.

### 2.5. Hai lớp phục hồi

~~~mermaid
flowchart TD
    A["App / screen is recreated"] --> B["Restore small navigation context"]
    B --> C["Read draft ID"]
    C --> D["Load durable draft from local repository"]
    D --> E{"Draft exists and is valid?"}
    E -->|Yes| F["Render restored editor state"]
    E -->|No| G["Show safe fallback / expired draft"]
    F --> H["Resume pending sync from durable outbox"]
~~~

Navigation state giúp tìm đúng bản nháp; repository mới là nguồn dữ liệu của nội dung.

## 3. Phân biệt configuration change, interruption và process death

### 3.1. Configuration change

Configuration change là thay đổi cấu hình khiến Android có thể destroy/recreate Activity, ví dụ orientation, window size hoặc một số thay đổi configuration khác. View tree cũ bị hủy; Activity mới được tạo. ViewModel thường sống qua configuration change trong cùng owner scope, còn state chỉ nằm trong local variable hoặc `remember` thông thường có thể mất.

Đối với iOS, rotation, size class hoặc view hierarchy update không đồng nghĩa process death. SwiftUI có thể tái tạo view value nhiều lần; `@State` và `@StateObject` có lifecycle gắn với identity của view/scene, không phải database bền vững.

### 3.2. Interruption

Interruption là sự kiện tạm thời làm app mất focus hoặc chuyển trạng thái:

- App switcher / Home gesture.
- Incoming call hoặc system overlay.
- Permission dialog, photo picker, share sheet.
- Biometric/system authentication prompt.
- Màn hình khóa.
- Multi-window hoặc scene chuyển inactive.
- Network loss hoặc tác vụ background bị trì hoãn.

Interruption không nhất thiết làm process chết. Nhưng app không được giả định sẽ luôn trở lại foreground trước khi OS kết thúc process.

### 3.3. Process death

Process death là process của ứng dụng bị kết thúc. Các object trong memory như ViewModel, singleton, `@StateObject` và coroutine/task đang chạy không còn. Khi app được tạo lại, chỉ dữ liệu đã persist hoặc state restoration được OS cung cấp mới có thể phục hồi.

### 3.4. Những tình huống không tương đương

| Tình huống | Ý nghĩa | Kỳ vọng |
| --- | --- | --- |
| Android rotation | Activity recreation do configuration | ViewModel/restorable UI state giữ đúng; durable draft vẫn đọc từ DB |
| Android background process killed by system | Process chết khi task đã background | Có thể restore saved instance state nếu OS giữ task/state; durable draft luôn có thể tải lại |
| Android user presses Back/finishes editor | User kết thúc màn hình | Theo policy: save draft hoặc confirm discard |
| Android force-stop từ Settings/ADB | User/tool yêu cầu dừng app | Không coi là đại diện cho system memory pressure; không giả định task restoration |
| iOS scene inactive/background | Scene không active hoặc app chuyển background | Persist nội dung; UI state restoration tùy lifecycle/API |
| iOS app process terminated while suspended | OS kết thúc process nền | Khởi tạo process mới và khôi phục từ persistent data/scene restoration nếu có |
| iOS user force-quits app | Người dùng chủ động đóng app | Không giả định background relaunch hoặc restoration y hệt system termination |
| Device reboot | Process và memory đều mất | Durable draft vẫn còn sau khi app mở lại; scene restoration có thể phụ thuộc OS |

### 3.5. Không dùng một thao tác test thay cho mọi tình huống

- Android “Don't keep activities” hữu ích để kiểm tra Activity recreation nhưng không tương đương process death thật.
- Android force-stop không đại diện cho hệ điều hành thu hồi process vì memory pressure.
- iOS swipe-to-quit là user force-quit, không tương đương system termination khi app suspended.
- Tắt mạng kiểm tra offline/retry, không kiểm tra process restoration.

Ghi đúng thao tác gây ra tình huống và không gộp kết quả thành một nhãn “restart test”.

## 4. Hợp đồng phục hồi cho FieldLog

### 4.1. Draft lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Editing: Create draft
    Editing --> Saving: User changes field
    Saving --> SavedLocally: Local transaction commits
    Saving --> SaveFailed: Persistence fails
    SaveFailed --> Saving: Retry local save
    SavedLocally --> PendingSync: Queue mutation
    PendingSync --> Synced: Server ACK
    PendingSync --> PendingSync: Temporary failure
    Editing --> DiscardConfirm: User requests discard
    SavedLocally --> DiscardConfirm: User requests discard
    DiscardConfirm --> Editing: Cancel discard
    DiscardConfirm --> Discarded: Confirm discard
    Synced --> [*]
    Discarded --> [*]
~~~

Đây là state machine nghiệp vụ rút gọn. Screen lifecycle không phải draft lifecycle: Activity/scene có thể bị tạo lại trong khi draft vẫn Editing hoặc PendingSync.

### 4.2. Invariants

1. Mỗi draft có ID ổn định qua mọi lần recreate.
2. Chỉ một canonical local record cho một draft ID.
3. Mỗi lần save thành công tăng local revision hoặc updated sequence theo transaction.
4. UI chỉ hiển thị “Saved locally” sau local transaction commit.
5. Saved UI state chỉ lưu identifiers/những giá trị nhỏ.
6. Attachment reference chỉ trỏ tới file đã được app sở hữu hoặc có quyền truy cập còn hiệu lực.
7. Process death không tự động xóa draft.
8. User discard phải là hành động tường minh và có policy rõ.
9. Restore không tự submit báo cáo.
10. Sync retry dùng operation/idempotency ID ổn định cho cùng một payload.
11. Stale callback từ screen/session cũ không ghi đè draft mới hơn.
12. Một lần restore không tạo thêm draft hoặc attachment duplicate.

### 4.3. Recovery contract

Khi app mở editor với `draftId`:

1. Validate identifier và account scope.
2. Load durable draft.
3. Load attachment metadata và kiểm tra file existence/access.
4. Load pending sync status.
5. Áp dụng UI restoration keys còn hợp lệ (tab, scroll, selection).
6. Nếu draft đã submit/synced, mở read-only/detail state hoặc trạng thái phù hợp.
7. Nếu draft bị discard/expired, hiển thị fallback; không tự tạo lại dữ liệu đã xóa.

### 4.4. Recovery precedence

Khi UI saved state và database có giá trị khác nhau:

- Nội dung draft: persistent repository thắng.
- Server status/revision đã được ACK: canonical sync record quyết định trạng thái phía server; không ghi đè phần local chưa đồng bộ.
- Navigation path: validate với dữ liệu hiện có; bỏ destination không còn hợp lệ.
- Scroll/selection: chỉ áp dụng nếu field/item còn tồn tại.
- Ephemeral state: khởi tạo mặc định.

Không để bundle cũ ghi đè nội dung mới hơn trong database.

### 4.5. Autosave policy

Lab chọn:

- Priority, category, location: persist ngay sau lựa chọn.
- Title và description: ghi qua repository theo thứ tự; UI chỉ báo Saved locally sau commit.
- Nếu tối ưu bằng debounce, phải có durable edit journal hoặc cơ chế flush có giới hạn mất dữ liệu được công bố; không để timer trong memory là bản duy nhất của nội dung mới.
- Attachment: copy/import vào app-owned storage trước, sau đó persist metadata trong transaction.
- Submit: flush draft, validate, tạo operation bền vững rồi mới bắt đầu network request.

Debounce cải thiện hiệu năng nhưng không được là cơ chế bảo vệ duy nhất. Nếu process chết trước khi timer chạy, ký tự mới nhất có thể mất. Production cần chọn giữa write-through, debounce ngắn kết hợp flush, hoặc draft journal; phải đo và ghi rõ mất dữ liệu tối đa có thể chấp nhận.

## 5. Android implementation

### 5.1. Phân chia state

| Thành phần | Lưu gì? |
| --- | --- |
| Compose `rememberSaveable` | State UI nhỏ thuộc composable như filter/selection |
| ViewModel | UI state và logic sống qua configuration change |
| SavedStateHandle | Draft ID, route hoặc key nhỏ để dựng lại screen |
| Room/repository | Draft content, attachment metadata, revision, sync/outbox |
| WorkManager | Lịch chạy công việc bền vững; không lưu nội dung draft làm nguồn chuẩn trong input data |

ViewModel sống qua configuration change trong cùng ViewModelStore owner, nhưng không sống qua process death. SavedStateHandle có thể khôi phục state nhỏ khi Activity/task được phục hồi từ saved state; không phải nơi lưu toàn bộ nội dung hay dữ liệu quan trọng duy nhất.

### 5.2. Domain model

~~~kotlin
@JvmInline
value class DraftId(val value: String)

data class FieldLogDraft(
    val id: DraftId,
    val accountId: String,
    val title: String,
    val description: String,
    val priority: Priority,
    val locationId: String?,
    val attachmentIds: List<String>,
    val localRevision: Long,
    val syncState: DraftSyncState
)

enum class Priority { LOW, NORMAL, HIGH }

enum class DraftSyncState {
    LOCAL_ONLY,
    PENDING,
    SYNCED,
    FAILED,
    CONFLICT
}
~~~

Model minh họa; production nên dùng account identity từ authenticated session, không tin account ID do UI tự gửi để authorize. Database cần unique key theo account/draft ID nếu cùng thiết bị hỗ trợ nhiều tài khoản.

### 5.3. Repository contract

~~~kotlin
interface DraftRepository {
    fun observeDraft(
        accountId: String,
        draftId: DraftId
    ): Flow<FieldLogDraft?>

    suspend fun createDraft(accountId: String): DraftId

    suspend fun updateTitle(
        accountId: String,
        draftId: DraftId,
        title: String
    )

    suspend fun updateDescription(
        accountId: String,
        draftId: DraftId,
        description: String
    )

    suspend fun updatePriority(
        accountId: String,
        draftId: DraftId,
        priority: Priority
    )

    suspend fun flushPendingEdits(
        accountId: String,
        draftId: DraftId
    )
}
~~~

Repository là nguồn dữ liệu chuẩn. Các update method cần transaction hoặc cơ chế serialize write để hai event nhanh liên tiếp không ghi đè revision mới hơn bằng snapshot cũ.

### 5.4. ViewModel dùng SavedStateHandle

~~~kotlin
interface AccountProvider {
    fun currentAccountId(): String?
}

class DraftEditorViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val repository: DraftRepository,
    private val accountProvider: AccountProvider
) : ViewModel() {
    private val draftId = DraftId(
        checkNotNull(savedStateHandle["draft_id"])
    )
    private val accountId =
        checkNotNull(accountProvider.currentAccountId())

    val draft: StateFlow<FieldLogDraft?> =
        repository.observeDraft(
            accountId = accountId,
            draftId = draftId
        ).stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = null
        )

    fun onTitleChanged(value: String) {
        viewModelScope.launch {
            repository.updateTitle(
                accountId = accountId,
                draftId = draftId,
                title = value
            )
        }
    }

    fun onDescriptionChanged(value: String) {
        viewModelScope.launch {
            repository.updateDescription(
                accountId = accountId,
                draftId = draftId,
                description = value
            )
        }
    }

    override fun onCleared() {
        super.onCleared()
        // Do not rely on this callback for durable persistence.
    }
}
~~~

Ví dụ giả định `draft_id` được truyền qua navigation arguments, account đã được restore trước khi tạo ViewModel và repository ghi local bền vững. Account scope được chụp cho vòng đời editor này; khi session đổi, đóng/clear editor scope và loại callback cũ thay vì đổi account ID giữa một luồng đang chạy. Account ID chỉ là khóa phân vùng local, không thay thế backend authorization. Nếu session còn đang loading, production nên expose session state và trì hoãn tạo editor thay vì gọi `checkNotNull` rồi crash. Không gọi database write chỉ trong `onCleared`: process death không bảo đảm callback này được gọi. Các method ví dụ cũng cần error/loading state trong app thật.

### 5.5. Navigation lưu identifier

Navigation route nên chứa draft ID, không nhúng toàn bộ draft object vào saved state:

~~~kotlin
@Serializable
data class DraftEditorRoute(val draftId: String)
~~~

Khi restore route, validate draft tồn tại và account scope hợp lệ. Nếu không tồn tại, điều hướng tới màn hình thông báo hoặc danh sách draft; không tự tạo draft thay thế mà không có user intent.

### 5.6. Compose UI

~~~kotlin
@Composable
fun DraftEditorScreen(
    viewModel: DraftEditorViewModel
) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()

    when (val value = draft) {
        null -> LoadingOrMissingDraft()
        else -> {
            var showHelp by rememberSaveable { mutableStateOf(false) }

            Column {
                OutlinedTextField(
                    value = value.title,
                    onValueChange = viewModel::onTitleChanged,
                    label = { Text("Tiêu đề") }
                )
                OutlinedTextField(
                    value = value.description,
                    onValueChange = viewModel::onDescriptionChanged,
                    label = { Text("Mô tả") }
                )
                Text("Trạng thái: " + value.syncState)
                if (showHelp) HelpDialog(onDismiss = { showHelp = false })
            }
        }
    }
}
~~~

Text field hiển thị dữ liệu từ repository-backed state. `showHelp` là UI state nhỏ, phù hợp `rememberSaveable`. Không giữ bản sao title/body độc lập trong composable nếu mỗi lần render có thể ghi ngược snapshot cũ.

### 5.7. SavedStateHandle giới hạn dữ liệu

Lưu:

- `draft_id`.
- Route/tab nhỏ.
- Filter/selected item ID.
- Một số input tạm thời nhỏ nếu chưa được persist.

Không lưu:

- Ảnh bytes.
- Toàn bộ collection attachment.
- Nội dung form dài như nguồn chuẩn duy nhất.
- Database entity graph.
- Token/secret.

Saved state có giới hạn kích thước và được serialize trong lifecycle; payload lớn có thể gây lỗi hoặc làm chậm recreation. Durable content phải ở Room/repository.

### 5.8. Room transaction và revision

Pseudocode:

~~~kotlin
@Transaction
suspend fun updateDescription(
    accountId: String,
    draftId: String,
    description: String
) {
    val current = dao.find(accountId, draftId) ?: return
    dao.update(
        current.copy(
            description = description,
            localRevision = current.localRevision + 1,
            syncState = DraftSyncState.PENDING
        )
    )
}
~~~

Đây là transaction sketch, không phải khai báo Room DAO hoàn chỉnh. Nếu có nhiều coroutine update đồng thời, dùng SQL update có điều kiện/increment atomically hoặc serialize writes để tránh lost update do read-modify-write race. Kiểm tra kết quả row count và xử lý draft đã bị xóa.

### 5.9. Process restoration test trên Android

Quy trình kiểm tra system process death:

1. Mở draft và nhập nội dung có marker duy nhất.
2. Đợi UI hiển thị Saved locally và xác nhận local transaction đã commit.
3. Nhấn Home để đưa app vào background.
4. Chờ Activity đi qua lifecycle save/stop theo thiết bị/API.
5. Dùng công cụ test để kết thúc process background đủ điều kiện bị kill; ví dụ `adb shell am kill <applicationId>` khi app đã background.
6. Mở lại task từ Recents nếu task còn tồn tại.
7. Kiểm draft ID, nội dung, attachment references và sync state.
8. Đối chiếu database revision và log restore.

`am kill` chỉ tác động process đủ điều kiện bị hệ thống coi là an toàn để kill; cần xác minh process thực sự đã đổi PID. Không dùng `force-stop` rồi tuyên bố đã kiểm tra system memory-pressure process death. Task/recents restoration còn phụ thuộc OS và cách app được kết thúc; durable draft phải có thể tìm lại từ danh sách draft ngay cả khi task stack không được phục hồi.

## 6. iOS implementation

### 6.1. Phân chia state

| Thành phần | Lưu gì? |
| --- | --- |
| SwiftUI `@State` | Ephemeral view state |
| `@StateObject` / `@Observable` model | State presentation trong vòng đời owner |
| `@SceneStorage` | Key nhỏ theo từng scene: draft ID, tab hoặc navigation value |
| `@AppStorage` | Preference dùng chung theo app/user defaults; không phải durable draft store |
| Core Data/SwiftData/SQLite repository | Nội dung draft, attachment metadata, revision và pending operations |
| Background task adapter | Yêu cầu cơ hội xử lý; không phải nơi lưu dữ liệu |

`@State` và observable model ở memory không phải nguồn bền vững. `@SceneStorage` phù hợp cho UI state nhỏ theo scene; hệ điều hành quản lý thời điểm ghi/khôi phục và dữ liệu này không thay thế persistent store.

### 6.2. Draft model và repository

~~~swift
struct FieldLogDraft: Codable, Identifiable {
    let id: String
    let accountID: String
    var title: String
    var description: String
    var priority: Priority
    var locationID: String?
    var attachmentIDs: [String]
    var localRevision: Int64
    var syncState: DraftSyncState
}

enum Priority: String, Codable {
    case low
    case normal
    case high
}

enum DraftSyncState: String, Codable {
    case localOnly
    case pending
    case synced
    case failed
    case conflict
}

protocol DraftRepository {
    func createDraft(accountID: String) async throws -> String

    func loadDraft(
        accountID: String,
        draftID: String
    ) async throws -> FieldLogDraft?

    func updateTitle(
        accountID: String,
        draftID: String,
        value: String
    ) async throws

    func updateDescription(
        accountID: String,
        draftID: String,
        value: String
    ) async throws

    func flushPendingEdits(
        accountID: String,
        draftID: String
    ) async throws
}
~~~

Đây là protocol minh họa. Implementation cần transaction/serialized writes để cập nhật liên tiếp không ghi ngược revision cũ. Nếu dùng SwiftData, Core Data hoặc SQLite, xác định rõ migration và concurrency model của persistence framework.

### 6.3. SceneStorage chỉ lưu navigation context

~~~swift
struct FieldLogSceneRoot: View {
    @Environment(\.scenePhase) private var scenePhase
    @SceneStorage("fieldlog.activeDraftID")
    private var activeDraftID: String?
    @SceneStorage("fieldlog.selectedTab")
    private var selectedTab = "drafts"

    let repository: DraftRepository
    let accountID: String

    var body: some View {
        DraftListOrEditor(
            activeDraftID: activeDraftID,
            selectedTab: selectedTab
        )
        .task {
            await restoreActiveDraftIfPresent()
        }
        .onChange(of: scenePhase) { phase in
            if phase != .active {
                Task {
                    await flushActiveDraftBestEffort()
                }
            }
        }
    }

    private func restoreActiveDraftIfPresent() async {
        guard let id = activeDraftID else { return }

        do {
            _ = try await repository.loadDraft(
                accountID: accountID,
                draftID: id
            )
        } catch {
            // Present a recoverable load error in the actual app.
        }
    }

    private func flushActiveDraftBestEffort() async {
        guard let id = activeDraftID else { return }

        do {
            try await repository.flushPendingEdits(
                accountID: accountID,
                draftID: id
            )
        } catch {
            // The durable draft remains pending; show status on next activation.
        }
    }
}
~~~

Đoạn code minh họa scene-scoped restoration. `accountID` được inject từ session đã xác thực khi tạo scene scope và không đổi giữa một luồng editor; khi account switch, hủy scope cũ và tạo scope mới sau khi validate lại draft. Đây chỉ là khóa phân vùng local, backend vẫn phải authorize bằng credential. `onChange` và lifecycle callback chỉ là cơ hội flush tốt nhất; không bảo đảm async task hoàn tất trước khi OS terminate process. Vì vậy mỗi lần chỉnh sửa phải được persist theo policy, không chờ đến lúc scene background mới lưu toàn bộ draft. Khi dùng nhiều window/scene, mỗi scene cần state key và draft ownership riêng.

### 6.4. Editor model

~~~swift
enum SaveStatus {
    case loading
    case missing
    case savedLocally
    case failed
}

@MainActor
final class DraftEditorModel: ObservableObject {
    @Published private(set) var draft: FieldLogDraft?
    @Published private(set) var saveStatus: SaveStatus = .loading

    private let repository: DraftRepository
    private let accountID: String
    private let draftID: String

    init(
        repository: DraftRepository,
        accountID: String,
        draftID: String
    ) {
        self.repository = repository
        self.accountID = accountID
        self.draftID = draftID
    }

    func load() async {
        do {
            draft = try await repository.loadDraft(
                accountID: accountID,
                draftID: draftID
            )
            saveStatus = draft == nil ? .missing : .savedLocally
        } catch {
            saveStatus = .failed
        }
    }

    func updateDescription(_ value: String) {
        Task {
            do {
                try await repository.updateDescription(
                    accountID: accountID,
                    draftID: draftID,
                    value: value
                )
                draft = try await repository.loadDraft(
                    accountID: accountID,
                    draftID: draftID
                )
                saveStatus = .savedLocally
            } catch {
                saveStatus = .failed
            }
        }
    }
}
~~~

Ví dụ tập trung vào ranh giới persistence. Production cần xử lý thứ tự các Task khi người dùng gõ nhanh: dùng actor/serial queue hoặc revision token để response cũ không ghi đè state mới. Không tạo một Task không được quản lý cho mỗi ký tự nếu chưa có chiến lược cancellation/coalescing.

### 6.5. Scene lifecycle và app lifecycle

`scenePhase` có thể phản ánh trạng thái active/inactive/background của scene. Với app nhiều scene, một scene có thể inactive trong khi scene khác vẫn active. Không dùng một biến global để giả định toàn bộ app đã background nếu app hỗ trợ nhiều cửa sổ.

Khi scene rời active:

- Persist các chỉnh sửa đã nhận vào durable store theo policy.
- Dừng UI-only timers/subscriptions không còn cần.
- Không hủy hoặc xóa pending upload/outbox.
- Flush thêm phần đang chờ nếu có thời gian, nhưng coi đó là best effort.
- Không thực hiện network sync dài như điều kiện để giữ draft.

### 6.6. iOS process termination test

Quy trình kiểm tra:

1. Tạo draft và nhập marker duy nhất.
2. Chờ repository xác nhận transaction local thành công.
3. Chuyển app sang background, ghi lại scene phase và draft ID.
4. Để thiết bị/Simulator ở background; trong exploratory test, quan sát trường hợp OS thu hồi process khi app suspended.
5. Mở lại app từ icon/task switcher theo cách phù hợp với kịch bản.
6. Xác minh process mới, scene/session behavior và dữ liệu load từ persistent store.
7. Nếu scene restoration được OS cung cấp, kiểm draft ID/navigation context; nếu không, tìm draft trong danh sách và mở lại.

Không có API UI test công khai đơn giản để ép hệ điều hành thực hiện đúng kịch bản memory-pressure termination. `XCUIApplication.terminate()` là lệnh test harness kết thúc app có chủ đích; hữu ích để kiểm durable draft qua relaunch nhưng không chứng minh system-initiated termination hoặc background scene restoration giống hệt production. Swipe-to-quit cũng là user force-quit và cần được ghi thành test case riêng.

### 6.7. Multi-scene

Nếu app hỗ trợ nhiều cửa sổ:

- Mỗi scene giữ active draft ID riêng.
- Không để hai scene ghi cùng một draft bằng hai stale snapshots.
- Repository serialize update hoặc dùng revision check.
- Scene bị đóng không được tự discard draft nếu user chưa xác nhận.
- Khi mở scene mới, tạo scene context mới; không sao chép ephemeral state của scene khác.

### 6.8. iOS restoration fallback

Nếu scene state không được khôi phục:

1. Khởi tạo app bình thường.
2. Load account/session.
3. Query danh sách draft local còn mở.
4. Hiển thị nhãn “Bản nháp chưa gửi”.
5. Người dùng chọn tiếp tục.

Fallback này đảm bảo draft không bị phụ thuộc vào khả năng restoration của OS.

## 7. Xử lý interruption và attachment

### 7.1. Permission prompt và system sheet

Khi app mở permission prompt, photo picker, share sheet hoặc biometric prompt:

- Không giả định screen sẽ nhận lại focus ngay.
- Không xóa draft khi callback chưa về.
- Persist lựa chọn trước khi mở system UI nếu cần.
- Sau callback, kiểm tra draft ID/scene ID còn khớp.
- Nếu callback trả về sau account switch hoặc editor đã đóng, bỏ callback stale hoặc ghi vào đúng draft theo policy.

### 7.2. Incoming call và app switch

Khi có cuộc gọi hoặc người dùng chuyển app:

- UI có thể chuyển inactive/background.
- Dừng animation/timer không cần thiết.
- Nội dung đã nhập phải có local commit độc lập với callback background.
- Khi active trở lại, reload canonical local state và hiển thị save status.
- Không tự submit hoặc gửi attachment chỉ vì app vừa active.

### 7.3. Network interruption

Network loss không làm mất draft:

- Giữ local content và pending operation.
- Không xóa queue khi request timeout.
- Dùng operation ID/idempotency key ổn định khi retry cùng payload.
- Phân biệt offline, retrying, conflict và permanent rejection.
- Chỉ hiển thị Synced khi nhận canonical ACK và persist kết quả.

### 7.4. Attachment ownership

Không lưu bitmap/file bytes trong saved UI state. Quy trình:

1. Nhận URI/URL từ picker.
2. Kiểm tra quyền đọc hoặc security-scoped access.
3. Copy/import file vào app-owned storage nếu cần quyền sở hữu dài hạn.
4. Tính metadata (ID, size, media type, checksum nếu phù hợp).
5. Persist metadata và draft reference trong transaction.
6. Sau process death, kiểm tra file tồn tại và quyền truy cập.

Android Storage Access Framework có thể trả URI với quyền truy cập cần persist theo contract; iOS document picker có thể yêu cầu security-scoped resource access. Không chỉ lưu path tạm hoặc URI mà app không còn quyền đọc.

### 7.5. Crash giữa copy file và persist metadata

Nếu process chết sau khi copy file nhưng trước khi metadata commit, file có thể thành orphan. Dùng staging directory và trạng thái import:

- Copy vào temporary filename.
- Verify file.
- Transaction ghi attachment row và draft relation.
- Promote file thành final name hoặc dùng atomic move theo filesystem capability.
- Cleanup staging/orphan files bằng job có kiểm tra age/ownership.

Không xóa file chỉ vì UI restoration không tìm thấy reference; cần xác minh không có draft khác sử dụng file đó.

### 7.6. Crash giữa persist metadata và upload

Attachment metadata/outbox phải tồn tại. Khi app chạy lại, worker đọc trạng thái và tiếp tục upload từ file local. Nếu server đã nhận file nhưng ACK bị mất, dùng upload/session ID hoặc idempotency contract để tránh duplicate object.

### 7.7. Keyboard và text selection

Keyboard visibility thường do OS điều khiển. Không ép mở keyboard sau process death vì có thể gây UX bất ngờ. Nếu sản phẩm cần khôi phục cursor/selection:

- Lưu selection range nhỏ gắn với draft revision.
- Kiểm tra range vẫn hợp lệ với text hiện tại.
- Nếu text đã đổi, bỏ selection cũ và đặt cursor ở vị trí an toàn.
- Không coi keyboard visible là điều kiện bắt buộc của recovery.

## 8. Kiểm thử tự động

### 8.1. Test pyramid

| Tầng | Mục tiêu | Công cụ/đối tượng |
| --- | --- | --- |
| Unit | State reducer, recovery precedence, validation, autosave policy | Kotlin/JUnit, Swift Testing/XCTest |
| Repository integration | Transaction, revision, attachment metadata, outbox | Room in-memory/temporary DB, Core Data/SwiftData test store |
| UI/component | Form renders restored repository state; selection/navigation | Compose UI test, SwiftUI/XCUITest |
| Lifecycle integration | Activity recreation, scene background/foreground | ActivityScenario, XCTest + simulator/device |
| Process recovery | Durable data survives new process; task/scene restoration behavior | Instrumented device test and controlled manual test |
| End-to-end | Draft edit, interruption, resume, attachment, sync | Android/iOS app + test backend |

Không dùng UI test thay cho repository transaction test. Không dùng unit test để khẳng định OS process restoration behavior.

### 8.2. Android rotation test

~~~kotlin
@RunWith(AndroidJUnit4::class)
class DraftEditorRecoveryTest {
    @get:Rule
    val composeRule = createAndroidComposeRule<DraftEditorActivity>()

    @Test
    fun activityRecreationKeepsSameDraftAndContent() {
        composeRule.onNodeWithTag("description")
            .performTextReplacement("Marker before rotation")

        waitForDraftSaved("FLD-2048")
        composeRule.activityRule.scenario.recreate()

        composeRule.onNodeWithTag("description")
            .assertTextEquals("Marker before rotation")
        assertSingleDraft("FLD-2048")
    }
}
~~~

Đây là skeleton Compose UI test; bổ sung các import test tương ứng trong project. `waitForDraftSaved` và `assertSingleDraft` là test helpers cần triển khai. `composeRule.activityRule.scenario.recreate()` kiểm tra Activity recreation, không mô phỏng thao tác xoay cảm biến hoặc system process death. Test ROT-01/ROT-02 cần thêm thao tác đổi orientation thật trên emulator/thiết bị.

### 8.3. Repository recovery test

~~~kotlin
@Test
fun draftCanBeLoadedByIdAfterRepositoryRecreation() = runTest {
    val firstRepository = createRepository(testDatabase)
    val id = firstRepository.createDraft(accountId = "ACCOUNT-A")
    firstRepository.updateDescription(
        accountId = "ACCOUNT-A",
        draftId = id,
        description = "Persisted marker"
    )

    closeRepository(firstRepository)

    val reopenedRepository = createRepository(reopenTestDatabase())
    val restored = reopenedRepository
        .observeDraft("ACCOUNT-A", id)
        .first()

    assertEquals("Persisted marker", restored?.description)
}
~~~

Test này chứng minh dữ liệu đọc lại từ persistent database sau khi repository instance bị đóng/mở lại. Nó không chứng minh process death của OS; nhưng là nền tảng cho test process recovery.

### 8.4. iOS repository test

~~~swift
func testDraftIsLoadedFromPersistentStoreAfterStoreRecreation() async throws {
    let url = temporaryDatabaseURL()
    let firstStore = try makeDraftStore(url: url)
    let id = try await firstStore.createDraft(accountID: "ACCOUNT-A")
    try await firstStore.updateDescription(
        accountID: "ACCOUNT-A",
        draftID: id,
        value: "Persisted marker"
    )
    try await firstStore.close()

    let reopenedStore = try makeDraftStore(url: url)
    let restored = try await reopenedStore.loadDraft(
        accountID: "ACCOUNT-A",
        draftID: id
    )

    XCTAssertEqual(restored?.description, "Persisted marker")
}
~~~

Đây là XCTest-style example; factory/close API tùy implementation. Test dùng persistent temporary store, không dùng in-memory store nếu mục tiêu là kiểm durability.

### 8.5. UI test app switch

Android:

1. Nhập marker.
2. Đợi save indicator.
3. Đưa app background bằng Home/UiDevice.
4. Mở app lại từ launcher/Recents.
5. Xác minh draft ID, content và status.

iOS:

1. Nhập marker và đợi repository save.
2. Gọi Home/background thông qua UI test harness hoặc manual device.
3. Activate app.
4. Xác minh scene/editor state và content từ persistent store.

App switch test chủ yếu kiểm interruption/foreground; không gọi đó là process death nếu PID/process chưa được chứng minh đã đổi.

### 8.6. Android process death test

Automation cần orchestration bên ngoài app:

- App test ghi draft marker và xác nhận transaction.
- Test harness đưa app background.
- Harness ghi PID.
- Harness gọi lệnh kill background process đủ điều kiện.
- Harness kiểm PID/process mới sau relaunch.
- App restore task nếu OS giữ task, nếu không mở draft từ danh sách.
- Test đọc DB và UI, so marker/revision/attachment count.

Không gọi kill từ bên trong process đang kiểm tra rồi giả định test đã kiểm soát được thứ tự. Ghi rõ API level, device, thao tác kill và việc task có còn trong Recents.

### 8.7. iOS process recovery test

Do OS quyết định thời điểm thu hồi app suspended, tách hai test:

1. **Deterministic persistence test:** test harness terminate app có chủ đích rồi relaunch, xác minh durable draft. Đây là test relaunch, không chứng minh system kill.
2. **System termination exploratory test:** trên thiết bị/Simulator phù hợp, đưa app background, để hệ thống quản lý memory, quan sát process termination nếu xảy ra và mở lại app. Ghi OS version, thiết bị, scene restoration result; nếu OS không terminate process trong lần thử, đánh dấu NOT REPRODUCED chứ không PASS.

Không tuyên bố đã test system termination nếu chỉ gọi `XCUIApplication.terminate()` hoặc swipe-to-quit.

### 8.8. Test interruption có chủ đích

- Permission prompt: từ chối/cấp quyền, quay lại editor.
- Photo picker: chọn/cancel file, quay lại đúng draft.
- Incoming call/system overlay: app inactive rồi active.
- Screen lock: mở khóa, kiểm nội dung.
- Network loss: pending operation còn nguyên.
- Background task bị dừng: outbox còn pending và có thể retry.

Mỗi test ghi trạng thái trước interruption, event thực tế và trạng thái sau resume.

## 9. Ma trận test dự án

### 9.1. Rotation và configuration

| ID | Platform | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| ROT-01 | Android | Xoay portrait → landscape khi nhập title | Cùng draft ID, title không mất |
| ROT-02 | Android | Xoay khi nhập description | Nội dung đã persist được load lại |
| ROT-03 | Android | Xoay liên tục nhiều lần | Không tạo draft duplicate hoặc observer leak |
| ROT-04 | Android | Resize multi-window | UI thích ứng, draft giữ nguyên |
| ROT-05 | iOS | Xoay thiết bị khi editor active | Cùng scene/draft context, nội dung còn |
| ROT-06 | iOS | Thay đổi size class/window | View recreation không tạo draft mới |
| ROT-07 | Cả hai | Thay đổi theme/font scale nếu app hỗ trợ | Durable content giữ nguyên; layout cập nhật |

### 9.2. Interruption và foreground/background

| ID | Platform | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| INT-01 | Cả hai | Home/app switch rồi quay lại | Draft và save status đúng |
| INT-02 | Cả hai | Screen lock/unlock | Draft không mất |
| INT-03 | Cả hai | Incoming call/system interruption | Resume đúng state, không submit |
| INT-04 | Android | Permission dialog allow/deny | Callback cập nhật đúng draft |
| INT-05 | iOS | Photo picker select/cancel | Draft còn, attachment metadata hợp lệ |
| INT-06 | Cả hai | Network off/on khi có pending sync | Outbox giữ nguyên và retry idempotent |
| INT-07 | iOS | Một scene inactive, scene khác active | State scene không bị trộn |

### 9.3. Process death và restart

| ID | Platform | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| PD-01 | Android | Background rồi kill process đủ điều kiện | PID mới; draft load từ DB |
| PD-02 | Android | Restore task từ Recents | Route/draft ID đúng nếu task state còn |
| PD-03 | iOS | Terminate qua test harness rồi relaunch | Durable draft còn; không khẳng định system kill |
| PD-04 | iOS | System termination exploratory khi suspended | Nếu xảy ra, draft còn; scene restore nếu OS cung cấp |
| PD-05 | Cả hai | Reboot thiết bị rồi mở app | Draft bền vững còn, nếu account/storage vẫn hợp lệ |
| PD-06 | Cả hai | Force-stop/force-quit như negative control | Ghi khác biệt; không kỳ vọng background relaunch |
| PD-07 | Cả hai | Process death khi có attachment đã import | File và metadata nhất quán |
| PD-08 | Cả hai | Process death sau local save, trước sync ACK | Pending operation còn, retry cùng operation ID |

### 9.4. Data integrity và navigation

| ID | Platform | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| DATA-01 | Cả hai | Double tap create/restore | Một draft ID, không duplicate |
| DATA-02 | Cả hai | Draft bị discard trước restore | Không tái tạo draft đã xóa |
| DATA-03 | Cả hai | Account switch khi app background | Không lộ draft của account cũ |
| DATA-04 | Cả hai | Callback save cũ về sau save mới | Revision mới không bị ghi đè |
| DATA-05 | Cả hai | File reference không còn hợp lệ | Hiển thị attachment unavailable, không crash |
| DATA-06 | Cả hai | Restore route tới draft đã submit | Mở detail/read-only state phù hợp |

### 9.5. Kích thước bộ test

Ma trận có 7 rotation/configuration, 7 interruption, 8 process/restart và 6 data/navigation cases, tổng cộng **28 test cases**. Một số case cần manual/exploratory execution vì OS không cung cấp cơ chế deterministic để ép mọi loại process termination.

## 10. Evidence, logging và observability

### 10.1. Event cần ghi

Mỗi lifecycle/recovery event nên có:

- Event name và timestamp monotonic/wall-clock phù hợp.
- App version, build number, OS version.
- Platform, device model và process/session identifier.
- Scene/activity identifier.
- Draft ID dạng opaque ID không chứa dữ liệu cá nhân.
- Local revision và sync state.
- Save result/error code.
- Recovery source: database, saved state, scene restoration hoặc fallback list.

Không ghi title/description, access token, ảnh hoặc thông tin cá nhân vào telemetry.

### 10.2. Event sequence mẫu

~~~text
draft_opened         draft=FLD-2048 revision=4
field_changed        field=description
local_save_started   draft=FLD-2048 revision=5
local_save_committed draft=FLD-2048 revision=5
scene_backgrounded   scene=SCENE-A
process_terminated   session=SESSION-OLD
process_started      session=SESSION-NEW
draft_restored       source=database draft=FLD-2048 revision=5
sync_pending         operation=OP-991
~~~

Event names là fixture gợi ý. Nếu app dùng analytics SDK, bảo đảm event ordering và privacy policy; không dựa duy nhất vào log để xác nhận database commit.

### 10.3. Metrics

| Metric | Định nghĩa | Cách đọc |
| --- | --- | --- |
| Draft recovery success | Số lần restore đúng draft / số lần recovery có draft hợp lệ | Đo độ tin cậy |
| Draft content loss | Số lần nội dung đã báo Saved locally nhưng không khôi phục được | Mục tiêu bằng 0 |
| Duplicate draft rate | Số draft duplicate do restore / tổng lần restore | Mục tiêu bằng 0 |
| Attachment recovery failure | Số attachment reference mất/hỏng sau recovery | Theo dõi theo loại storage |
| Recovery latency | Từ app/scene active đến editor usable | Đo trải nghiệm |
| Stale write count | Số lần callback cũ ghi đè revision mới | Mục tiêu bằng 0 |
| False synced state | UI báo synced khi chưa canonical ACK | Mục tiêu bằng 0 |

### 10.4. Evidence cho một test case

Mỗi test case lưu:

1. Test ID và platform.
2. Device/OS/app build.
3. Draft ID marker.
4. Precondition và nội dung trước khi interruption.
5. Exact action đã gây interruption/termination.
6. Bằng chứng process/session có đổi hay không.
7. Database row/revision trước và sau.
8. UI screenshot/log state sau recovery.
9. Attachment count/reference verification.
10. PASS/FAIL/NOT REPRODUCED và defect ID nếu có.

### 10.5. PASS khác với NOT REPRODUCED

Nếu iOS system termination không xảy ra trong lần exploratory test, kết quả là NOT REPRODUCED. Nếu process thực sự không đổi, không thể kết luận test process death đã PASS. Nếu app không khôi phục scene nhưng draft vẫn còn trong danh sách, durable data test có thể PASS trong khi scene restoration assertion là NOT MET; ghi hai kết quả riêng.

## 11. Kế hoạch triển khai dự án

### 11.1. Chia giai đoạn

| Giai đoạn | Công việc | Deliverable |
| --- | --- | --- |
| P0 — Define | Chốt state inventory, recovery contract và discard policy | State map + acceptance criteria |
| P1 — Persist | Tạo draft repository, transaction và attachment metadata | Durable draft store |
| P2 — Restore Android | SavedStateHandle, ViewModel, navigation và Compose | Android recovery flow |
| P3 — Restore iOS | SceneStorage, scene context và native persistence | iOS recovery flow |
| P4 — Interrupt | Xử lý permission, picker, app switch, network loss | Interruption handling |
| P5 — Test | Unit, repository, UI, lifecycle và process recovery | Test evidence bundle |
| P6 — Release | Gate, telemetry, rollout và rollback | Release decision |

### 11.2. Deliverables bắt buộc

1. State inventory cho tất cả field của FieldLog draft.
2. Recovery contract và precedence rules.
3. Android implementation hoặc executable prototype.
4. iOS implementation hoặc executable prototype.
5. Durable local store và attachment ownership policy.
6. Test matrix 28 cases có trạng thái execution.
7. Log/evidence cho process recovery.
8. Defect list và known limitations.
9. GO/NO GO report.

### 11.3. Quy ước test data

Tạo dữ liệu test duy nhất, không dùng nội dung người dùng thật:

~~~json
{
  "draftId": "FLD-2048",
  "accountId": "ACCOUNT-A",
  "title": "Rò rỉ nước tại phòng máy",
  "description": "Persist marker RECOVERY-CASE-01",
  "priority": "HIGH",
  "locationId": "BUILDING-B-ROOM-03",
  "attachmentIds": ["ATT-01"],
  "localRevision": 5,
  "syncState": "PENDING"
}
~~~

Marker giúp xác minh nội dung đúng sau recovery. Trong test multi-account, dùng một marker khác cho account khác để phát hiện data leakage.

### 11.4. Definition of Done cho một draft edit

- Draft ID được tạo một lần.
- Nội dung được ghi local bằng transaction.
- Save status phản ánh đúng transaction result.
- Repository observer phát state mới nhất.
- Saved UI state chỉ giữ identifier/route.
- Attachment được import vào app-owned storage hoặc có access contract còn hiệu lực.
- Process restart không tạo draft duplicate.
- Sync outbox còn nguyên nếu chưa ACK.

### 11.5. Definition of Done cho recovery

- App/scene mở đúng draft nếu context còn hợp lệ.
- Nếu context mất, draft vẫn tìm được từ danh sách.
- Nội dung từ persistent store thắng snapshot UI cũ.
- Không restore keyboard/menu/animation ngoài ý muốn.
- Không chạy callback stale hoặc duplicate worker.
- Không báo synced trước canonical ACK.
- Có evidence cho platform, OS, thao tác và kết quả.

## 12. Release gates và rollback

### 12.1. Acceptance criteria

| ID | Tiêu chí | Evidence |
| --- | --- | --- |
| REC-01 | Draft ID giữ nguyên sau rotation | Android/iOS UI test |
| REC-02 | Title/description đã báo Saved locally không mất | Repository + recovery test |
| REC-03 | Priority/location giữ đúng | Database assertion |
| REC-04 | Không tạo draft duplicate khi recreate | Unique ID/count assertion |
| REC-05 | Navigation restore tới draft hợp lệ | UI/navigation test |
| REC-06 | Draft đã discard không tự xuất hiện lại | Negative recovery test |
| REC-07 | Android Activity recreation được kiểm riêng | ActivityScenario evidence |
| REC-08 | Android system process kill được xác minh bằng PID | Device/harness evidence |
| REC-09 | iOS terminate/relaunch được ghi đúng là persistence test | XCTest evidence |
| REC-10 | iOS system termination chỉ PASS khi process termination thực sự xảy ra | Exploratory evidence |
| REC-11 | Attachment file và metadata nhất quán | File/DB assertion |
| REC-12 | Permission/picker callback cập nhật đúng draft | UI integration test |
| REC-13 | Account switch không lộ draft khác | Authorization/isolation test |
| REC-14 | Stale callback không ghi đè revision mới | Race/repository test |
| REC-15 | Pending sync không bị xóa khi process death | Outbox assertion |
| REC-16 | Retry cùng operation ID không tạo duplicate submission | Idempotency test |
| REC-17 | False synced state bằng 0 trong test suite | State transition assertion |
| REC-18 | Recovery latency và failure được ghi telemetry an toàn | Evidence/metrics review |

### 12.2. Hard gates

**GO** khi:

- Không mất nội dung đã báo Saved locally.
- Không có duplicate draft hoặc duplicate submission.
- Attachment reference không trỏ tới file mất mà UI vẫn báo hợp lệ.
- Account isolation và authorization pass.
- Stale callback không ghi đè revision mới.
- Android và iOS có fallback nếu scene/task restoration không được OS cung cấp.
- Tất cả case bắt buộc đã có evidence hoặc exception được owner chấp thuận.

**NO GO** khi:

- Draft đã xác nhận local save nhưng mất sau restart.
- App restore nhầm account hoặc lộ nội dung.
- App tự submit hoặc discard draft khi restore.
- Pending operation bị xóa trước canonical ACK.
- Duplicate submit có thể tạo tác động nghiệp vụ.
- Attachment metadata/file không nhất quán gây mất dữ liệu.

**BLOCKED** khi chưa thể kiểm tra process behavior trên thiết bị/OS cần hỗ trợ, thiếu build artifact, không có persistent store test hoặc thiếu evidence quan trọng. BLOCKED không được tính PASS.

### 12.3. Rollback plan

Nếu recovery regression xuất hiện sau release:

1. Dừng rollout hoặc tắt feature flag nếu kiến trúc cho phép.
2. Giữ nguyên database draft/outbox; không chạy cleanup phá hủy.
3. Khôi phục đường đọc tương thích với schema cũ/mới.
4. Không tự migrate ngược bằng cách xóa field hoặc draft.
5. Phát hành hotfix với migration tương thích.
6. Kiểm tra lại draft/attachment count và pending operation.
7. Mở rollout lại sau khi test recovery trên cả hai nền tảng.

### 12.4. Schema migration

Khi thay đổi draft schema:

- Migration phải giữ draft content và attachment relation.
- Default value không được biến pending thành synced.
- Không đổi ID của draft đang được navigation state tham chiếu nếu không có mapping.
- Migration thất bại phải có recovery path; không xóa database âm thầm.
- Test upgrade từ ít nhất schema version liền trước.

## 13. Lỗi thường gặp và cách chẩn đoán

### 13.1. Chỉ kiểm tra rotation

Rotation chỉ kiểm tra Activity/view recreation. Nó không chứng minh dữ liệu tồn tại sau process death. Bổ sung repository recreation và process recovery tests.

### 13.2. Lưu toàn bộ form trong SavedStateHandle

Bundle/serialized saved state có giới hạn. Lưu draft ID và UI context nhỏ; nội dung dài ở database.

### 13.3. Chờ onCleared/onDisappear mới save

Các callback này không phải cam kết sẽ chạy trước process termination. Persist khi user chỉnh sửa hoặc tại transaction boundary; lifecycle callback chỉ flush phần đang chờ.

### 13.4. Dùng ViewModel như durable store

ViewModel sống qua configuration change trong owner scope nhưng mất khi process chết. Repository phải giữ nội dung.

### 13.5. Dùng `@AppStorage` cho draft

UserDefaults/AppStorage phù hợp preferences nhỏ, không phải database cho form phức tạp, attachments và transaction state.

### 13.6. Coi iOS terminate test là system kill

Test harness terminate và user force-quit không mô phỏng system memory-pressure termination. Ghi đúng loại test và không báo PASS cho kịch bản chưa tái hiện.

### 13.7. Flush mọi thứ khi background rồi mới coi là an toàn

Background callback có thời gian hạn chế và có thể không hoàn tất. Durable write phải xảy ra trong lúc user chỉnh sửa; background flush chỉ là best effort.

### 13.8. Ghi bất đồng bộ không giữ thứ tự

Hai update liên tiếp có thể hoàn tất ngược thứ tự. Serialize writes hoặc gắn revision/sequence để kết quả cũ không ghi đè mới.

### 13.9. Callback của picker cập nhật screen cũ

Capture draft ID và scene/session token lúc mở picker. Khi callback về, xác minh token còn hợp lệ trước khi update.

### 13.10. Chỉ lưu external URI

Quyền truy cập có thể hết hạn hoặc URI không còn tồn tại. Persist permission khi API hỗ trợ hoặc copy file vào app-owned storage.

### 13.11. Tự động resume submit khi app mở lại

Recovery chỉ phục hồi draft và trạng thái pending. Submit là hành động có ý nghĩa nghiệp vụ; cần operation record và user intent rõ.

### 13.12. Nhầm NOT REPRODUCED với PASS

Nếu OS không terminate process trong exploratory run, test process death chưa được thực hiện. Báo NOT REPRODUCED và chạy lại trên thiết bị/điều kiện phù hợp.

### 13.13. Restore stale navigation route

Draft có thể đã bị submit, discard hoặc account khác sở hữu. Validate route và account scope trước khi mở editor; dùng fallback an toàn.

### 13.14. Không kiểm tra attachment orphan

Crash giữa file copy và metadata commit có thể để lại orphan. Dùng staging, transaction và cleanup có xác minh ownership.

## 14. Bài tập thực hành và tự đối chiếu

### 14.1. Đề bài

Không xem đáp án trước khi hoàn thành.

**Bài A — Phân loại state**

Phân loại các giá trị sau thành ephemeral UI, restorable UI, durable draft hoặc durable sync:

1. Draft ID đang mở.
2. Description người dùng đã nhập và app báo Saved locally.
3. Menu trợ giúp đang mở.
4. Pending upload operation ID.
5. Selected tab.
6. Access token.
7. Attachment file bytes.
8. Scroll anchor.

Với mỗi giá trị, chọn owner và giải thích vì sao.

**Bài B — Recovery precedence**

Saved UI state ghi:

~~~text
draft_id = FLD-2048
description = "Phiên bản cũ trong saved state"
selected_tab = "editor"
~~~

Persistent database ghi:

~~~text
draft_id = FLD-2048
description = "Phiên bản mới đã commit"
local_revision = 8
sync_state = PENDING
~~~

Hãy xác định dữ liệu nào hiển thị sau restore và vì sao.

**Bài C — Chọn test phù hợp**

Với mỗi mục tiêu, chọn test đúng:

1. Activity bị recreate do rotation.
2. App process Android bị kill khi background và task được mở lại.
3. iOS app bị test harness terminate rồi relaunch.
4. iOS app bị hệ điều hành thu hồi process khi suspended.
5. App bị force-quit bởi người dùng.

Giải thích test nào có thể automation deterministic và test nào phải ghi exploratory/NOT REPRODUCED khi OS không thực hiện termination.

**Bài D — Tìm lỗi race**

Người dùng gõ description A rồi B. Hai repository write chạy song song; write B commit trước, write A commit sau. Kết quả cuối là A. Nêu ít nhất hai cách ngăn stale write.

**Bài E — Attachment recovery**

App copy photo vào app storage rồi process chết trước khi ghi metadata. Sau restart, file còn nhưng không draft nào tham chiếu. Đề xuất cleanup an toàn và evidence cần kiểm tra.

### 14.2. Tự đối chiếu Bài A

| Giá trị | Nhóm | Owner |
| --- | --- | --- |
| Draft ID | Restorable UI | SavedStateHandle/SceneStorage/navigation context |
| Description đã Saved locally | Durable draft | Room/Core Data/SwiftData repository |
| Menu trợ giúp | Ephemeral UI | remember/State |
| Pending upload operation ID | Durable sync | Outbox/database |
| Selected tab | Restorable UI | rememberSaveable/SceneStorage |
| Access token | Sensitive credential | Secure credential/session manager |
| Attachment file bytes | Durable file | App-owned file storage |
| Scroll anchor | Restorable UI | UI saved state nếu UX cần |

Không lưu access token hoặc file bytes trong saved UI state. Attachment metadata và operation references cần persistent store; file nằm ở file storage.

### 14.3. Tự đối chiếu Bài B

Hiển thị description từ database: “Phiên bản mới đã commit”, revision 8, sync state Pending. Saved UI state chỉ khôi phục draft ID và selected tab. Không dùng description cũ trong saved state để ghi đè repository.

### 14.4. Tự đối chiếu Bài C

| Mục tiêu | Test |
| --- | --- |
| Android rotation | ActivityScenario/Compose recreation test |
| Android background process death | Device/harness test, xác minh PID/process mới và task restoration |
| iOS test harness terminate | Deterministic persistence/relaunch test, không gọi system kill |
| iOS system termination | Exploratory device test; chỉ PASS nếu termination thực sự xảy ra |
| User force-quit | Negative control riêng, không dùng thay system termination |

### 14.5. Tự đối chiếu Bài D

- Serialize writes trong actor/Mutex/single-threaded repository queue.
- Dùng revision/sequence và conditional update để write cũ không commit sau write mới.
- Có thể coalesce rapid edits và chỉ persist phiên bản mới nhất sau debounce, nhưng phải định nghĩa durability window và flush policy.

Không chỉ hủy UI coroutine rồi giả định transaction đã dừng; một write đã gửi tới database có thể vẫn hoàn tất. Repository phải kiểm soát ordering tại persistence boundary.

### 14.6. Tự đối chiếu Bài E

Cleanup cần:

1. Kiểm tra file thuộc staging namespace và đã vượt quá retention window.
2. Xác minh không có attachment row/draft reference nào dùng file.
3. Kiểm tra file không đang được upload hoặc một import transaction khác sở hữu.
4. Ghi cleanup event và file ID opaque.
5. Xóa file theo transaction/compensation policy; không xóa file canonical chỉ dựa vào việc UI không hiển thị.

Evidence gồm file ID/path scope, creation time, database reference count, upload state và cleanup result. Không ghi tên file chứa dữ liệu cá nhân vào telemetry.

## 15. Mẫu báo cáo kết quả

### 15.1. Metadata

~~~text
PROJECT: FieldLog
APP_VERSION:
BUILD_NUMBER:
PLATFORM:
DEVICE_MODEL:
OS_VERSION:
TEST_ID:
DRAFT_ID:
ACCOUNT_SCOPE:
LOCAL_REVISION_BEFORE:
LOCAL_REVISION_AFTER:
~~~

### 15.2. Interruption/recovery record

~~~text
PRECONDITION:
PRE_SAVE_STATUS:
INTERRUPTION_TYPE:
EXACT_ACTION:
PROCESS_ID_BEFORE:
PROCESS_ID_AFTER:
SCENE_OR_TASK_RESTORED:
RECOVERY_SOURCE:
CONTENT_MATCH:
ATTACHMENT_MATCH:
SYNC_STATE_MATCH:
DUPLICATE_COUNT:
RESULT: PASS / FAIL / NOT REPRODUCED / BLOCKED
DEFECT_ID:
EVIDENCE_LINKS:
~~~

### 15.3. Defect report

Một defect cần có:

- Điều kiện tái hiện và loại lifecycle event.
- Draft ID/account scope dạng test fixture.
- Revision trước/sau và save state.
- Device/OS/app build.
- Expected/actual result.
- Có mất nội dung đã báo Saved locally hay không.
- Có duplicate submission/attachment hay không.
- Root cause: UI state, repository, lifecycle, file ownership, sync hoặc OS behavior.
- Regression test và evidence sau fix.

### 15.4. Kết quả test không chạy

Không điền PASS cho test chưa thực hiện. Dùng:

- **NOT RUN:** chưa thực thi.
- **NOT REPRODUCED:** đã thực hiện exploratory attempt nhưng điều kiện OS cần thiết không xảy ra.
- **BLOCKED:** thiếu thiết bị/build/quyền/evidence để chạy.
- **FAIL:** điều kiện đã xảy ra và kết quả không đạt.
- **PASS:** đã chạy, có evidence xác nhận expected result.

## 16. Tài liệu tham khảo kỹ thuật

- [Android — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — phân biệt saved state với persistent data và chọn SavedStateHandle.
- [Android — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle) — callback và lifecycle của Activity.
- [Android — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle) — process importance và khả năng process bị hệ thống kết thúc.
- [Android — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel) — state holder qua configuration changes.
- [Android — Room](https://developer.android.com/training/data-storage/room) — local relational persistence.
- [Apple — Restoring your app's state](https://developer.apple.com/documentation/uikit/restoring-your-app-s-state) — state restoration cho UIKit.
- [Apple — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage) — lưu scene-scoped state trong SwiftUI.
- [Apple — Managing your app's life cycle](https://developer.apple.com/documentation/swiftui/managing-your-app-s-life-cycle) — scene phase và lifecycle SwiftUI.
- [Apple — App and environment](https://developer.apple.com/documentation/swiftui/environmentvalues/scenephase) — trạng thái active/inactive/background của scene.
- [Apple — Document picker](https://developer.apple.com/documentation/uikit/uidocumentpicker) — quyền truy cập tài liệu và file URL.

Tài liệu tham khảo là điểm bắt đầu. API và behavior có thể khác theo Android API level, iOS version, scene configuration và persistence framework. Luôn kiểm tra đúng deployment targets của sản phẩm; không suy diễn guarantee của OS từ một lần thử trên Simulator.

## 17. Kết luận

### 17.1. Luồng recovery chuẩn

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Native UI
    participant VM as ViewModel / Scene Model
    participant DB as Durable Draft Store
    participant OS as Operating System
    U->>UI: Edit draft
    UI->>VM: Field changed
    VM->>DB: Persist draft transaction
    DB-->>VM: Commit confirmed
    VM-->>UI: Saved locally
    OS->>UI: Rotate / interrupt / background
    OS->>OS: Recreate screen or terminate process
    U->>UI: Return / relaunch
    UI->>VM: Restore draft ID / scene context
    VM->>DB: Load latest durable draft
    DB-->>VM: Draft + revision + sync state
    VM-->>UI: Render recovered editor
~~~

### 17.2. Những điểm phải nhớ

1. Rotation, interruption và process death là ba tình huống khác nhau.
2. ViewModel/StateObject giữ state trong một số lifecycle scope, không thay thế durable persistence.
3. SavedStateHandle và SceneStorage nên lưu key/UI context nhỏ.
4. Draft content, attachment metadata và pending operation phải được lưu bền vững.
5. Lifecycle callbacks chỉ là cơ hội flush; không phải bảo đảm process sẽ chờ.
6. Android force-stop, iOS force-quit và system process termination không tương đương.
7. iOS system termination exploratory test có thể không tái hiện; ghi NOT REPRODUCED thay vì PASS.
8. Recovery phải validate account, draft status, attachment access và revision.
9. Không tự submit, discard hoặc mark synced khi khôi phục.
10. Release gate dựa trên evidence của cả Android và iOS.

### 17.3. Kết luận

Khả năng khôi phục đáng tin cậy bắt đầu từ việc phân loại state và đặt đúng owner. UI state nhỏ giúp tái tạo màn hình; persistent repository bảo vệ nội dung đã lưu; outbox giữ công việc chưa hoàn tất qua process death. Android cần kiểm riêng Activity recreation và system process kill; iOS cần phân biệt scene restoration, test harness termination, user force-quit và system termination khi suspended. **Một recovery flow đạt yêu cầu khi app có thể dựng lại trải nghiệm từ context còn hợp lệ, luôn tải nội dung mới nhất từ durable store và không biến một lần interruption thành mất dữ liệu, duplicate operation hoặc hành động gửi ngoài ý muốn.**
