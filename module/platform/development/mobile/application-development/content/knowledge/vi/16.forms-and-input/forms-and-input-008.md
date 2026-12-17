# Giữ dữ liệu biểu mẫu qua xoay màn hình hoặc gián đoạn

Người dùng đang nhập một phiếu khảo sát trên điện thoại: mã phiếu **F-204**, ghi chú về hiện trường, lựa chọn mức ưu tiên và một ảnh đính kèm. Khi họ **xoay màn hình**, nhận cuộc gọi, chuyển ứng dụng, mở trình chọn ảnh hoặc hệ điều hành thu hồi tiến trình vì thiếu bộ nhớ, điều gì xảy ra với những ký tự đã nhập nhưng chưa bấm **Lưu**?

Một ứng dụng có thể trông đúng trong điều kiện bình thường nhưng lại để trống form sau khi xoay, đặt lại con trỏ, mất ảnh đính kèm hoặc — nghiêm trọng hơn — hiển thị “Đã lưu” dù dữ liệu mới chỉ còn trong RAM. Ngược lại, cố ghi cả ảnh, token và mọi field vào cơ chế saved state của giao diện có thể gây lỗi hiệu năng, rủi ro bảo mật và **không mang lại bảo đảm dữ liệu bền vững**.

Bài **“Giữ dữ liệu biểu mẫu qua xoay màn hình hoặc gián đoạn”** thuộc chương **Biểu mẫu và nhập liệu**, phạm vi dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng Android và iOS bằng SDK gốc; quản lý lifecycle, quyền truy cập, lưu ngoại tuyến và tác vụ nền. Nội dung sử dụng **Jetpack Compose, Android ViewModel/SavedStateHandle, Room**, cùng **SwiftUI, @SceneStorage, SwiftData/Core Data và storage của iOS**, với một tình huống minh họa xuyên suốt.

> **Thông điệp then chốt:** *Giữ giao diện qua xoay màn hình* là vấn đề **UI state restoration**; *không mất bản nháp đã được người dùng tin là đã lưu* là vấn đề **durable persistence**; *khôi phục đúng sau gián đoạn* đòi một thiết kế kết hợp cả hai, với quy tắc xác nhận lưu trung thực.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **recomposition/re-render**, **thay đổi cấu hình**, **scene inactive/background**, **Activity/View recreation**, **system process death**, **force-stop/force-quit** và **điều hướng đóng màn hình**.
2. Phân loại trạng thái form: text đang sửa, selection/cursor, field errors, dirty flag, attachment URI, bản ghi đã commit và công việc đồng bộ.
3. Dùng `rememberSaveable`, `ViewModel` và `SavedStateHandle` ở Android đúng giới hạn; sử dụng storage bền vững cho nội dung nghiệp vụ.
4. Dùng SwiftUI `@State`/`@StateObject`/`@SceneStorage` theo ownership; biết sự khác nhau giữa màn hình xoay và scene/process được tạo lại.
5. Thiết kế luồng **draft autosave/explicit save**, xử lý lỗi ghi, cạnh tranh phiên bản, thao tác Back khi form chưa lưu và khôi phục sau process death.
6. Quản lý ảnh/file đã chọn, quyền URI/security-scoped URL và dữ liệu nhạy cảm mà không cố serializing bitmap hoặc token vào saved state.
7. Kiểm thử rotation, background/foreground, process kill/relaunch, điều hướng, nhiều cửa sổ, offline và race giữa các lần lưu.
8. Xác định điều ứng dụng có thể **cam kết** cho người dùng và điều chỉ là **best effort** từ cơ chế hệ điều hành.

## 2. “Gián đoạn” có nhiều cấp độ khác nhau

Không nên dùng một biến `wasInterrupted` để đánh đồng các sự kiện:

| Sự kiện | Android | iOS | Hệ quả đối với form |
| --- | --- | --- | --- |
| UI render lại | Compose recomposition | SwiftUI `body` evaluation | State ở owner ổn định thường còn; không ghi DB từ render |
| Xoay/đổi kích thước | Activity thường bị recreate nếu là configuration change không tự xử lý | Thường cập nhật layout/size class; không nhất thiết tạo lại controller/process | Android `remember` có thể mất; iOS `@State` thường còn nếu identity ổn định |
| Chuyển tab/push/modal | Destination có thể vẫn trong back stack hoặc bị remove | View identity/lifetime tùy NavigationStack/TabView/sheet | State gắn view mất khi owner kết thúc |
| Cuộc gọi/notification | Activity có thể pause/stop | Scene có thể inactive rồi active | Visibility không chứng minh đã commit |
| Mở ứng dụng khác | App background, vẫn có thể sống | Scene background, process có thể suspend | RAM có thể còn, nhưng OS có quyền thu hồi |
| OS kết thúc process | ViewModel và object RAM mất | Swift objects/Tasks RAM mất | Restore saved snapshot nếu còn, tải lại dữ liệu đã commit |
| User force-stop/force-quit | Hậu quả tùy loại thao tác/task | Force-quit khác OS thu hồi process | Không hứa transient state/background job được tiếp tục |
| Thiết bị restart/app mở mới | Process mới | Process/scene mới | Durable storage mới là nguồn đáng tin |
| App bị gỡ/user xóa app data | Local store bị xóa theo OS | App container thường bị xóa | Không hứa bản local tồn tại sau uninstall |

Android và iOS **không đối xứng hoàn toàn khi xoay máy**. Android có cơ chế **configuration change thường tái tạo Activity**; iOS thường thay đổi kích thước và layout của scene mà không khởi động lại process. Nhưng trong cả hai hệ sinh thái, **view/screen owner có thể kết thúc do navigation hoặc quản lý bộ nhớ**, nên không chỉ test rotation.

### 2.1. Không có callback cuối cùng được bảo đảm

Khi process bị hệ điều hành kết thúc đột ngột, mã ở `onStop`, `onDestroy`, `onDisappear`, `scenePhase` hay `deinit` **không được bảo đảm chạy đủ để hoàn tất một tác vụ ghi mới**. Các callback là nơi *giảm rủi ro* và *dọn resource*, không thay thế cho thiết kế commit dữ liệu trong lúc app vẫn hoạt động.

### 2.2. Ba lớp kết quả cần xác nhận

Một yêu cầu “giữ dữ liệu form” có thể đòi ba mức:

1. **UI continuity:** text/cursor/focus/scroll được giữ khi giao diện thay đổi kích thước trong cùng phiên.
2. **Transient state restoration:** form nhỏ có thể khôi phục sau system-initiated recreation nếu snapshot saved state còn hợp lệ.
3. **Durable draft:** dữ liệu đã được ghi xuống storage có thể nạp lại qua một lần khởi chạy mới, kể cả khi view/back stack không còn.

**Không tuyên bố mức 3 chỉ vì đã dùng API của mức 2.**

## 3. Bảng chọn nơi lưu trạng thái

| Dữ liệu cần giữ | Android | iOS | Tính chất |
| --- | --- | --- | --- |
| Cursor/selection, tab form đang chọn | `rememberSaveable`, TextFieldValue Saver; View saved state | `@State`, focus state, scene restoration nếu cần | Transient UI state |
| Nội dung nhập ngắn chưa lưu | `rememberSaveable`/`SavedStateHandle` phù hợp; cân nhắc autosave | `@State`/Observable model; `@SceneStorage` cho dữ liệu **nhẹ** | Khôi phục có điều kiện |
| Draft ID, bước form hiện tại | Navigation args / `SavedStateHandle` | `@SceneStorage`/navigation path | Khôi phục định danh |
| Dữ liệu phiếu đã bấm Lưu | Room/SQLite/file | Core Data/SwiftData/SQLite/file | **Durable local data** sau commit |
| Preferences chung | DataStore | `@AppStorage`/UserDefaults | Không dành cho bản nháp lớn |
| Password/token/bí mật | Credential storage phù hợp, không ở Bundle | Keychain | Không ở saved state/log |
| Ảnh đã chọn | App-private file/URI grant còn hiệu lực | App-private file/security-scoped access | Không serialize bitmap |
| Upload đang chờ | Outbox + WorkManager | Outbox + background URLSession/BackgroundTasks phù hợp | Job nghiệp vụ ngoài view |
| Validation error có thể tính lại | Tính lại từ data/domain | Tính lại từ data/domain | Không cần lưu message cũ |

**Quy tắc chọn:** memory cho phản hồi nhanh; saved state cho **tham số tối thiểu phục hồi UI**; persistent storage cho **dữ liệu có giá trị phải giữ sau khi app kết thúc**. Cùng một field có thể có hai dạng: text đang gõ (*working copy*) và note đã commit (*saved revision*).

## 4. Tình huống xuyên suốt: FieldNotes và phiếu F-204

Giả sử `FieldNotes` là ứng dụng khảo sát hiện trường. Nhân viên đang tạo/sửa phiếu **F-204**, với các field:

| Field | Ví dụ giả | Quy tắc |
| --- | --- | --- |
| `draftId` | `F-204` | ID ổn định, không phải secret |
| `title` | “Kiểm tra kho” | Bắt buộc, giới hạn độ dài theo domain |
| `note` | “Hộp điện được niêm phong” | Có thể đang gõ chưa commit |
| `priority` | `NORMAL` | Chọn từ tập giá trị đã định |
| `needsFollowUp` | `true` | Checkbox |
| `attachment` | Ảnh số 1 | File/metadata, không nhúng bytes vào saved state |
| `localRevision` | `4` | Phiên bản đã commit tại local store |
| `syncStatus` | `PENDING` | Đã lưu local nhưng server chưa xác nhận |

Mục tiêu người dùng:

- Xoay máy khi đang nhập `note`: ký tự đang gõ không mất.
- Mở trình chọn ảnh rồi quay lại: nội dung form và kết quả chọn vẫn đúng.
- Chuyển app trả lời cuộc gọi rồi quay lại: không nhập lại không cần thiết.
- Bấm **Lưu ngoại tuyến**: chỉ thấy “Đã lưu” sau local transaction thành công.
- Nếu OS kết thúc process sau commit: mở lại vẫn đọc được F-204 và trạng thái `PENDING`.
- Nếu user sửa tiếp thành revision 5, callback lưu revision 4 về muộn **không ghi đè** revision 5.
- Nếu account A logout, account B không thấy nội dung form hoặc ảnh của A.

### 4.1. Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    UI["Editor UI: TextField/Picker/Checkbox"] --> EVT["User events"]
    EVT --> OWNER["Screen owner: edit state & validation"]
    OWNER -->|"small UI state"| SNAP["Saveable / SavedStateHandle / SceneStorage"]
    OWNER -->|"Save/Autosave commit"| UC["SaveDraftUseCase"]
    UC --> STORE["Persistent draft + revision + attachment metadata"]
    STORE --> QUEUE["Sync outbox: PENDING"]
    QUEUE --> BG["OS background mechanism"]
    BG --> API["Authorized HTTPS API"]
    STORE -->|"reload after restart"| OWNER
    OWNER -->|"Render UI state"| UI
~~~

`SNAP` hỗ trợ dựng lại **giao diện đang làm việc**; `STORE` là nguồn sự thật khi ứng dụng hứa **đã lưu**. UI không nên lấy trạng thái Saved từ việc set Boolean trong RAM khi transaction chưa commit.

## 5. Hợp đồng trạng thái của một form có khả năng phục hồi

~~~text
LoadingDraft(id)
Editing(id, workingFields, persistedRevision, dirty)
Saving(id, snapshotRevision, workingFields)
SavedLocally(id, committedRevision, syncStatus=PENDING)
SaveFailed(id, workingFields, error)
~~~

Có thể có `Conflict` hoặc `AuthRequired` theo domain. `Saving` có thể cùng tồn tại với việc tiếp tục gõ; khi đó cần snapshot/revision. Mô hình trên là **hợp đồng khái niệm**, không bắt buộc mọi state là enum loại trừ nhau.

### 5.1. Những invariant quan trọng

- **“Đã lưu” phản ánh kết quả storage**, không phản ánh một coroutine/task vừa được tạo.
- **dirty** là working input khác saved revision hoặc được theo dõi bằng version, không chỉ là một cờ không cập nhật khi restore.
- **Save retry không làm mất input** khi I/O thất bại.
- **Restore không gửi lại giao dịch phá hủy**; upload có operation ID/idempotency.
- **Screen route chỉ giữ draft ID**, không đưa toàn bộ entity/ảnh vào navigation arguments.
- **Quyền đối với draft được kiểm tra lại** sau process recreation, logout và đổi account.
- **Mọi đường rời editor** (Back, Up, swipe-dismiss, đổi tab, logout) có cùng chính sách về dữ liệu chưa lưu.

### 5.2. Explicit save hay autosave?

| Chiến lược | Ưu điểm | Rủi ro và giảm thiểu |
| --- | --- | --- |
| Nút Lưu và xác nhận commit | UX/audit rõ | Người dùng có thể rời trước khi bấm; cần dirty guard |
| Autosave sau khoảng im lặng | Ít mất dữ liệu do gián đoạn | Debounce có cửa sổ mất dữ liệu; cần policy flush |
| Ghi local khi thay đổi quan trọng | Thu hẹp cửa sổ mất dữ liệu | Tăng I/O, phải tối ưu transaction và event volume |
| Persistent edit journal/outbox | Phục hồi thao tác theo phiên bản | Complexity cao, cần cleanup và conflict policy |
| Chỉ save ở `onStop`/`onDisappear` | Dễ viết | **Không đáng tin làm cơ chế duy nhất** |

**Đừng nhầm** “autosave đã được lên lịch” với “autosave đã commit”. UI chỉ báo thành công sau khi storage xác nhận.

## 6. Android: xoay màn hình, Activity recreation và ViewModel

Theo cấu hình thông thường, Android có thể phá Activity cũ rồi tạo Activity mới khi orientation/window configuration đổi. Đây không phải Compose recomposition: composable có thể render nhiều lần trong cùng Activity.

### 6.1. Dòng sự kiện khái quát

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant Old as Activity cũ
    participant VM as ViewModel scope
    participant State as Saved state registry
    participant New as Activity mới
    User->>Old: Nhập ghi chú
    User->>Old: Xoay thiết bị
    Old->>State: Đóng góp UI state theo lifecycle
    Old--xNew: Destroy/recreate theo config
    New->>VM: Dùng lại ViewModel qua config khi phù hợp
    New->>State: Restore saved values
    VM-->>New: UI state hiện tại
~~~

Sơ đồ mô tả **recreation thông thường**, không khẳng định mọi máy gọi callback cùng thứ tự hoặc mọi form được snapshot. Khi system process death, **ViewModel cũ mất** và phải tạo lại từ saved state/repository.

### 6.2. Công cụ giữ state Android

| Công cụ | Recomposition | Configuration recreation | System process recreation nếu snapshot có hiệu lực | Đã persist dài hạn |
| --- | --- | --- | --- | --- |
| `remember` | Có, khi composition identity còn | Không mặc định | Không | Không |
| `rememberSaveable` | Có | Thường có | Có thể | **Không** |
| `ViewModel` | Trong scope owner | Thường giữ | ViewModel cũ mất | Không |
| `SavedStateHandle` | Theo owner | Có | Có thể khôi phục small state | **Không** |
| Room/SQLite/file | Có sau commit | Có | Có | Có nếu dữ liệu app còn |

Không thể hứa `rememberSaveable`/`SavedStateHandle` sống qua **force-stop, deliberate finish/pop, uninstall** hoặc mọi thao tác kết thúc của user. Android lưu snapshot saved state ở thời điểm lifecycle thích hợp (đáng chú ý khi host dừng); **chỉnh sửa xảy ra sau snapshot mà không có snapshot tiếp theo có thể không được khôi phục**.

### 6.3. Giới hạn kích thước

Các API dựa trên `Bundle` có giới hạn/chi phí serialize, không thích hợp cho bitmap, list hàng nghìn bản ghi, entity JSON lớn, access token hoặc object giữ Context. Chỉ lưu **ID, bước đang mở, filter, lựa chọn nhỏ và một số text ngắn** nếu phù hợp. Nội dung quan trọng/dài dùng repository; đừng cố nhồi sát giới hạn IPC/saved state.

## 7. Jetpack Compose: giữ text và thao tác qua rotation

Một form nhỏ sở hữu state ở UI:

~~~kotlin
@Composable
fun QuickNoteForm(
    onSubmit: (String, Boolean) -> Unit
) {
    var note by rememberSaveable { mutableStateOf("") }
    var needsFollowUp by rememberSaveable {
        mutableStateOf(false)
    }

    Column(Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = note,
            onValueChange = { note = it },
            label = { Text("Ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        Row(
            modifier = Modifier.toggleable(
                value = needsFollowUp,
                role = Role.Checkbox,
                onValueChange = { needsFollowUp = it }
            )
        ) {
            Checkbox(
                checked = needsFollowUp,
                onCheckedChange = null
            )
            Text("Cần kiểm tra lại")
        }

        Button(
            onClick = { onSubmit(note, needsFollowUp) }
        ) {
            Text("Lưu")
        }
    }
}
~~~

Giả định Android module đã cấu hình Compose, Material 3 và imports tương ứng. `onSubmit` chỉ phát event; UI chưa biết storage commit đã thành công hay chưa. Trong production, nên có saving/error state, localization và semantics.

### 7.1. Khi nào rememberSaveable chưa đủ?

Nếu user xoay máy, `rememberSaveable` thường giữ text, nhưng nếu user pop khỏi destination, xóa task hoặc system không có saved-state snapshot khả dụng, nội dung vẫn có thể mất. **Không hiển thị “Đã lưu” chỉ vì biến `note` còn trong RAM.**

### 7.2. Cursor và selection

~~~kotlin
@Composable
fun NoteWithSelection() {
    var field by rememberSaveable(
        stateSaver = TextFieldValue.Saver
    ) {
        mutableStateOf(TextFieldValue(""))
    }

    OutlinedTextField(
        value = field,
        onValueChange = { field = it },
        label = { Text("Ghi chú chi tiết") }
    )
}
~~~

`TextFieldValue` chứa text/selection; tùy phiên bản Compose và IME, **composing region, keyboard visibility, focus** có thể không phục hồi hoàn hảo. Kiểm thử nhập tiếng Việt có dấu, paste, emoji và chỉnh sửa nhiều dòng.

### 7.3. SaveableStateHolder và form động

Khi các bước form hoặc tab con bị remove tạm khỏi composition, `SaveableStateHolder` có thể giữ **small UI state** theo key ổn định. Dùng `draftId` hoặc form-step key, không dùng index thay đổi khi reorder. Navigation library còn có cơ chế restore riêng; **không mặc nhiên mọi form/tab sống sau process death**.

## 8. Android: ViewModel và SavedStateHandle cho form có nghiệp vụ

Khi một form có validation, nhiều field, loading/error và lệnh lưu, có thể đưa **working state** vào `ViewModel`, còn `SavedStateHandle` lưu một số input nhỏ trong snapshot để phục hồi sau system process recreation. Repository là nguồn dữ liệu **đã commit**.

### 8.1. ViewModel quản lý working note và trạng thái Save

~~~kotlin
sealed interface SaveStatus {
    data object Idle : SaveStatus
    data object Saving : SaveStatus
    data object Saved : SaveStatus
    data class Failed(val reason: String) : SaveStatus
}

interface DraftRepository {
    suspend fun saveNote(draftId: String, note: String)
}

class DraftEditorViewModel(
    private val handle: SavedStateHandle,
    private val repository: DraftRepository
) : ViewModel() {
    private val draftId: String =
        checkNotNull(handle.get<String>("draftId"))

    val note: StateFlow<String> =
        handle.getStateFlow("edit.note", "")

    private val _status =
        MutableStateFlow<SaveStatus>(SaveStatus.Idle)

    val status: StateFlow<SaveStatus> =
        _status.asStateFlow()

    fun noteChanged(text: String) {
        handle["edit.note"] = text.take(2_000)
        _status.value = SaveStatus.Idle
    }

    fun initializeFromStored(noteFromDatabase: String) {
        // Không ghi đè working text được restore.
        if (!handle.contains("edit.note")) {
            handle["edit.note"] = noteFromDatabase
        }
    }

    fun save() {
        if (_status.value == SaveStatus.Saving) return

        val snapshot = note.value
        _status.value = SaveStatus.Saving

        viewModelScope.launch {
            try {
                repository.saveNote(draftId, snapshot)
                _status.value = if (note.value == snapshot) {
                    SaveStatus.Saved
                } else {
                    SaveStatus.Idle
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _status.value = SaveStatus.Failed(
                    "Không thể lưu bản nháp"
                )
            }
        }
    }
}
~~~

Đoạn mã giả định Navigation/Factory cung cấp `draftId`, AndroidX ViewModel/KTX và Kotlin Coroutines đã được thiết lập. `viewModelScope` bị hủy khi ViewModel owner bị clear: **đây là sườn lưu ở phạm vi màn hình, không bảo đảm commit sau khi user pop editor trong lúc đang Saving**. Ứng dụng thật cần giữ form hoặc bàn giao lệnh nghiệp vụ cho một owner/persistent queue có contract rõ; dữ liệu đã ghi phải dùng transaction atomic.

Đoạn kiểm tra `note.value == snapshot` cũng chỉ đơn giản để minh họa. Nếu người dùng sửa A→B→A hay nhiều cửa sổ cùng ghi, cần **revision/operation ID**, không chỉ so chuỗi.

### 8.2. Kết nối Compose

~~~kotlin
@Composable
fun DraftEditorRoute(model: DraftEditorViewModel) {
    val note by model.note.collectAsStateWithLifecycle()
    val status by model.status.collectAsStateWithLifecycle()

    Column(Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = note,
            onValueChange = model::noteChanged,
            label = { Text("Ghi chú") }
        )

        if (status is SaveStatus.Failed) {
            Text("Lưu thất bại. Hãy thử lại.")
        }

        Button(
            enabled = status != SaveStatus.Saving,
            onClick = model::save
        ) {
            Text(
                if (status == SaveStatus.Saving)
                    "Đang lưu..."
                else
                    "Lưu ngoại tuyến"
            )
        }
    }
}
~~~

`collectAsStateWithLifecycle` chỉ tổ chức việc quan sát state theo lifecycle; nó không tự lưu nội dung. Nếu ViewModel sở hữu `note` thì **không giữ thêm một bản note cạnh tranh** trong `rememberSaveable` của cùng màn hình. Có thể dùng saveable state riêng cho section đang mở hoặc tab trong form.

### 8.3. Khôi phục với hai nguồn khác nhau

Khi process mới được khởi động:

1. Lấy `draftId` nhỏ từ navigation/saved state.
2. Xác định session/account hiện hành; không dùng saved state làm bằng chứng ủy quyền.
3. Đọc bản ghi đã commit từ repository.
4. Nếu `SavedStateHandle` còn working copy hợp lệ, dùng nó để dựng UI; nếu không, nạp note đã persist.
5. Tính dirty/conflict theo revision, không ghi đè database ngay lúc restore.
6. Chỉ tạo lại màn hình; **không gửi lại Save/Delete** vì ViewModel được tạo lại.

`SavedStateHandle` sử dụng saved-state mechanism kích thước nhỏ, có điều kiện lifecycle; **không phải local database**.

## 9. Android: Room transaction là ranh giới “Đã lưu”

Một ví dụ mô hình ghi ngoại tuyến:

~~~kotlin
@Entity(tableName = "drafts")
data class DraftEntity(
    @PrimaryKey val id: String,
    val accountId: String,
    val note: String,
    val localRevision: Long,
    val syncStatus: String
)

@Dao
interface DraftDao {
    @Query(
        "SELECT * FROM drafts WHERE id = :id AND accountId = :accountId"
    )
    suspend fun find(
        id: String,
        accountId: String
    ): DraftEntity?

    @Query(
        """
        UPDATE drafts SET
            note = :note,
            localRevision = localRevision + 1,
            syncStatus = 'PENDING'
        WHERE id = :id AND accountId = :accountId
        """
    )
    suspend fun updateNote(
        id: String,
        accountId: String,
        note: String
    ): Int
}
~~~

Các type và imports cần được tích hợp vào Room module thật. `updateNote` trả số row thay đổi. Nếu kết quả bằng 0, chưa thể báo “Đã lưu” — record có thể không tồn tại hoặc không thuộc account hiện hành.

### 9.1. Transaction lưu và outbox

~~~kotlin
class RoomDraftRepository(
    private val database: AppDatabase,
    private val accountIdProvider: () -> String
) {
    suspend fun saveNote(
        draftId: String,
        note: String
    ) {
        val accountId = accountIdProvider()

        database.withTransaction {
            val count = database.draftDao().updateNote(
                id = draftId,
                accountId = accountId,
                note = note
            )
            check(count == 1) { "Draft không hợp lệ" }

            // Production: ghi record outbox PENDING
            // trong cùng transaction nếu đã cam kết sync.
        }
    }
}
~~~

`AppDatabase` là RoomDatabase do dự án định nghĩa, yêu cầu import `androidx.room.withTransaction`. Comment outbox **chưa phải implementation thực tế**. Sau transaction thành công, UI có thể thông báo **“Đã lưu ngoại tuyến”**, nhưng chỉ hiển thị **“Đã đồng bộ server”** sau khi server xác nhận đúng revision.

### 9.2. Tránh hai cửa sổ ghi đè nhau

Khi hai editor mở cùng F-204, SQL nên có điều kiện update kiểu **compare-and-swap** `localRevision = :expectedRevision` và chuyển revision lên khi commit. Nếu không có row phù hợp, trả `Conflict` và cho phép lựa chọn merge/reload theo domain. Không dùng timestamp UI hoặc order callback mạng như bằng chứng phiên bản mới nhất.

Room giữ dữ liệu sau restart, nhưng không tự giữ focus/cursor: **UI saved state và durable storage làm việc khác nhau**.

## 10. Android: Back và system picker không giống xoay màn hình

### 10.1. Pop destination có thể hủy owner

Route như `draft/edit/F-204` chỉ cần ID nhỏ để tải từ repository. Khi destination bị pop khỏi Navigation back stack, ViewModel có thể bị clear; những edit chưa commit có thể mất. **Back khác rotation**, nên cần dirty-check và quy tắc bỏ/sửa rõ.

~~~kotlin
@Composable
fun DiscardChangesGuard(
    dirty: Boolean,
    onLeaveConfirmed: () -> Unit
) {
    var showing by rememberSaveable {
        mutableStateOf(false)
    }

    BackHandler(enabled = dirty) {
        showing = true
    }

    if (showing) {
        AlertDialog(
            onDismissRequest = { showing = false },
            title = { Text("Bỏ thay đổi?") },
            text = { Text("Dữ liệu chưa lưu có thể bị mất.") },
            confirmButton = {
                TextButton(onClick = {
                    showing = false
                    onLeaveConfirmed()
                }) {
                    Text("Bỏ thay đổi")
                }
            },
            dismissButton = {
                TextButton(onClick = { showing = false }) {
                    Text("Tiếp tục sửa")
                }
            }
        )
    }
}
~~~

Guard chỉ xử lý system Back. Với sản phẩm thật, áp cùng hợp đồng cho Up button, swipe-dismiss, đổi tab, deep link hay logout; bảo đảm nhấn đồng ý không kích hoạt prompt lặp. Không hủy lệnh lưu đã được cam kết chỉ để pop nhanh.

### 10.2. Trình chọn ảnh trả kết quả sau thay đổi lifecycle

Khi dùng Photo Picker/Storage Access Framework:

- Register launcher bằng `rememberLauncherForActivityResult` hoặc API lifecycle thích hợp.
- Giữ draft ID và state form ở owner không phụ thuộc callback của picker.
- Khi callback trả URI, xác nhận request vẫn thuộc draft/account hiện hành.
- Nếu cần truy cập file sau restart, sao chép dữ liệu vào app-private storage hoặc dùng URI permission persistable **chỉ khi action/provider hỗ trợ**.
- Lưu metadata và path/URI được phép truy cập ở repository; không giữ bitmap bytes trong saved-state Bundle.

`takePersistableUriPermission()` **không áp dụng được với mọi content URI**; phải kiểm tra flags/contract. Cũng không được lấy bytes ảnh bằng cách serialize vào route chỉ vì app muốn giữ qua rotation.

## 11. iOS: xoay màn hình không giống Android Activity recreation

SwiftUI có thể đánh giá lại `body` khi state/layout đổi; UIKit có thể thực hiện view/layout/size transition. **Xoay iPhone thường không tái tạo cả process hay UIWindowScene theo kiểu configuration change của Android Activity**. `@State` có thể tiếp tục sống nếu View identity còn.

Nhưng form iOS vẫn mất dữ liệu nếu:

- View identity thay đổi bởi `if`/`id(...)` hoặc navigation route bị remove.
- Sheet bị dismiss rồi được mở lại với state mặc định.
- Scene background, process bị OS thu hồi.
- iPad có nhiều scene cùng truy cập draft.
- User force-quit, xóa scene hoặc gỡ app.
- Callback từ picker/async task đến sau khi user đổi draft/account.

**Test xoay trên iPhone không chứng minh khả năng khôi phục sau process death**.

~~~mermaid
flowchart TD
    APP["App process"] --> A["Scene A: editor F-204"]
    APP --> B["Scene B: editor F-205"]
    A --> AV["View + @State"]
    B --> BV["View + @State"]
    A --> AS["@SceneStorage A"]
    B --> BS["@SceneStorage B"]
    AV --> DB["Repository: committed drafts"]
    BV --> DB
~~~

`@SceneStorage` thuộc từng scene; repository chịu trách nhiệm revision/conflict khi nhiều editor dùng chung dữ liệu.

## 12. SwiftUI @State, @StateObject và View identity

~~~swift
import SwiftUI

struct QuickNoteForm: View {
    @State private var note = ""
    @State private var followUp = false

    let onSave: (String, Bool) -> Void

    var body: some View {
        Form {
            TextField(
                "Ghi chú",
                text: $note,
                axis: .vertical
            )

            Toggle("Cần kiểm tra lại", isOn: $followUp)

            Button("Lưu ngoại tuyến") {
                onSave(note, followUp)
            }
        }
    }
}
~~~

`@State` tồn tại theo **identity của View**, không mất chỉ vì SwiftUI body evaluation. Nhưng `onSave` chỉ phát event, chưa chứng minh storage đã commit. Cú pháp `TextField(..., axis:)` cần SwiftUI/iOS phiên bản hỗ trợ; dự án có deployment target thấp hơn phải dùng input API tương thích.

| Wrapper / loại | Vai trò | Dữ liệu bền vững? |
| --- | --- | --- |
| `@State` | State tại View identity | Không |
| `@Binding` | Quyền đọc/ghi state owner | Không |
| `@StateObject` | Tạo/sở hữu ObservableObject theo lifetime View | Không |
| `@ObservedObject` | Quan sát object được truyền vào | Không |
| `@Observable`/Observation | Theo dõi model với toolchain mới | Không |
| `@EnvironmentObject` | Nhận shared dependency từ hierarchy | Không |
| `@SceneStorage` | Values nhẹ và restoration theo scene | Không như DB |
| `@AppStorage` | Preferences dựa UserDefaults | Không dùng cho draft lớn |

### 12.1. Đừng ép identity mới bằng UUID tùy tiện

~~~swift
// Nguy hiểm: ID đổi khi body được đánh giá lại.
DraftEditorView(draftID: currentDraftID)
    .id(UUID())
~~~

Nếu identity đổi, `@State` bên trong có thể reset. Sử dụng ID ổn định cho đối tượng:

~~~swift
DraftEditorView(draftID: currentDraftID)
    .id(currentDraftID)
~~~

Khi chuyển từ F-204 sang F-205, thay identity có thể đúng nhưng **phải xử lý working edits cũ trước**. Không dùng refresh bằng random ID để che vấn đề đồng bộ state.

## 13. SwiftUI @SceneStorage: nhớ ID và tab theo scene

`@SceneStorage` là nơi hệ thống hỗ trợ restoration **của giá trị nhẹ per-scene**; Apple không bảo đảm khi nào và thường xuyên ra sao dữ liệu được persist. Khi scene bị xóa rõ ràng, state đó cũng có thể mất.

~~~swift
import SwiftUI

struct DraftSceneShell: View {
    @SceneStorage("fieldnotes.selectedTab")
    private var selectedTab = "drafts"

    @SceneStorage("fieldnotes.currentDraftID")
    private var selectedDraftID = ""

    var body: some View {
        TabView(selection: $selectedTab) {
            DraftListScreen(
                onOpenDraft: { id in
                    selectedDraftID = id
                }
            )
            .tabItem {
                Label("Bản nháp", systemImage: "doc.text")
            }
            .tag("drafts")

            SyncStatusScreen()
                .tabItem {
                    Label("Đồng bộ", systemImage: "arrow.triangle.2.circlepath")
                }
                .tag("sync")
        }
    }
}
~~~

`DraftListScreen` và `SyncStatusScreen` là component app tự định nghĩa, ví dụ chỉ minh họa selected tab/ID, **không phải NavigationStack hoàn chỉnh**. Sau khôi phục ID vẫn phải re-authorize và tải dữ liệu từ repository. Không lưu cả nội dung form dài, bitmap hay token vào SceneStorage.

### 13.1. AppStorage không phải nơi giữ phiếu

`@AppStorage("preferredTheme")` phù hợp với setting nhỏ. Draft nghiệp vụ có revision, attachments, account và transaction nên nằm trong database hoặc file qua repository. Dùng UserDefaults/SceneStorage cho toàn bộ JSON draft có thể dẫn tới lost updates, thiếu migration và rủi ro private data.

## 14. iOS: ghi dữ liệu bền vững bằng SwiftData, Core Data hoặc file

Trên iOS, lựa chọn phổ biến gồm:

- **SwiftData** cho app có deployment target hỗ trợ (iOS 17+), với `@Model` và `ModelContext`.
- **Core Data** cho app cần hỗ trợ OS cũ hơn, migration/phức tạp dữ liệu lớn hoặc hệ thống hiện có đã chọn Core Data.
- **SQLite** trực tiếp/thông qua thư viện và repository khi cần kiểm soát SQL hoặc dùng chung schema.
- **File trong Application Support** cho một cấu trúc nhỏ theo định dạng đã định, với cơ chế ghi atomic/version và quản lý file protection.
- **Keychain** cho credential, **không dùng Keychain làm kho bản nháp lớn**.

Chọn theo migration, backup, policy xóa dữ liệu, encryption at rest, đồng bộ và năng lực nhóm. Không có công nghệ nào tự bảo đảm không mất mọi ký tự **chưa từng được commit**.

### 14.1. SwiftData: model và save rõ ràng

~~~swift
import Foundation
import SwiftData

@Model
final class DraftRecord {
    var id: String
    var accountID: String
    var note: String
    var localRevision: Int
    var syncStatus: String

    init(
        id: String,
        accountID: String,
        note: String = ""
    ) {
        self.id = id
        self.accountID = accountID
        self.note = note
        self.localRevision = 0
        self.syncStatus = "PENDING"
    }
}

@MainActor
func updateDraftNote(
    _ record: DraftRecord,
    note: String,
    context: ModelContext
) throws {
    record.note = note
    record.localRevision += 1
    record.syncStatus = "PENDING"
    try context.save()
}
~~~

Code minh họa API của SwiftData với toolchain/deployment target phù hợp; app cần cấu hình `ModelContainer`, quan hệ, error handling và policy concurrency. `try context.save()` có thể ném lỗi; chỉ báo “Đã lưu offline” **sau khi operation save được xác nhận**. Nếu thao tác cần update record **và outbox** như một transaction nghiệp vụ, phải thiết kế persistence/consistency tương ứng, không tin một nút Save trên UI tự có tính atomic.

Đừng gọi `modelContext.save()` trực tiếp trong SwiftUI `body` vì body được đánh giá lại nhiều lần. Gửi `SaveClicked` tới feature owner/use case; đó mới là nơi validation, transaction, error state và các bước tiếp theo được điều phối.

### 14.2. Ví dụ file JSON atomic cho bản nháp nhỏ

Với app không dùng database, có thể tạo một repository lưu **một bản ghi nhỏ** dưới dạng JSON. Sườn sau minh họa việc ghi và đọc tệp:

~~~swift
import Foundation

struct DraftSnapshot: Codable, Sendable, Equatable {
    let id: String
    let accountID: String
    let note: String
    let revision: Int
}

actor DraftFileStore {
    private let fileURL: URL

    init(fileURL: URL) {
        self.fileURL = fileURL
    }

    func save(_ draft: DraftSnapshot) throws {
        let directory = fileURL.deletingLastPathComponent()
        try FileManager.default.createDirectory(
            at: directory,
            withIntermediateDirectories: true
        )

        let bytes = try JSONEncoder().encode(draft)
        try bytes.write(to: fileURL, options: .atomic)
    }

    func load() throws -> DraftSnapshot? {
        guard FileManager.default.fileExists(
            atPath: fileURL.path
        ) else {
            return nil
        }

        let bytes = try Data(contentsOf: fileURL)
        return try JSONDecoder().decode(
            DraftSnapshot.self,
            from: bytes
        )
    }
}
~~~

Ví dụ test/integration có thể truyền `fileURL` nằm trong thư mục tạm; production chọn app container như Application Support qua một composition root thích hợp. `Data.write(options: .atomic)` giảm nguy cơ file bị ghi dở trong một lần thay thế, **không tạo transaction nhiều tệp**, không tự có conflict detection, backup hoặc đảm bảo chống mất dữ liệu do lỗi phần cứng/thiết bị. Với nhiều draft hoặc nhiều writer, ưu tiên database có transaction và migration. Đừng lưu dữ liệu nhạy cảm dạng text trần nếu threat model yêu cầu encryption/file protection.

### 14.3. Khôi phục bằng store, không phụ thuộc SceneStorage

~~~swift
func reopenDraft(
    id: String,
    using store: DraftFileStore
) async throws -> DraftSnapshot? {
    let saved = try await store.load()
    guard saved?.id == id else { return nil }
    return saved
}
~~~

Sườn trên chỉ minh họa **đọc tệp**. Ứng dụng thật phải bảo vệ account/session, version và location của file; không tin một ID trong scene storage cho phép đọc dữ liệu của user khác. Nếu file không tồn tại hoặc lỗi giải mã, UI cần trạng thái NotFound/Recovery/Error rõ, không tự lấp input bằng chuỗi trống rồi im lặng ghi đè bản trước.

## 15. Autosave và debounce: cửa sổ mất dữ liệu vẫn tồn tại

Autosave giúp giảm mất dữ liệu, nhưng cần định nghĩa **khi nào người dùng thật sự được coi là đã lưu**.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Form
    participant Owner as Screen owner
    participant DB as Persistent store
    U->>UI: Gõ ký tự cuối
    UI->>Owner: NoteChanged
    Owner->>Owner: Debounce 700ms
    U->>UI: Đổi app bất ngờ
    Owner->>DB: Save snapshot nếu task còn chạy
    DB-->>Owner: Commit OK hoặc error
    Owner-->>UI: Saved hoặc Failed
~~~

Nếu OS kết thúc process **trong 700 ms chờ debounce**, text chưa commit có thể mất dù được giữ tạm trong memory. `rememberSaveable`/`@SceneStorage` có thể hỗ trợ cứu một phần theo snapshot hiện có nhưng **không thay một lần commit**.

### 15.1. Kotlin Flow autosave minh họa

~~~kotlin
class DraftAutosaver(
    private val repository: DraftRepository,
    private val scope: CoroutineScope
) {
    private val changes =
        MutableStateFlow<Pair<String, String>?>(null)

    fun onNoteChange(draftId: String, text: String) {
        changes.value = draftId to text
    }

    fun start() {
        scope.launch {
            changes
                .filterNotNull()
                .debounce(700)
                .distinctUntilChanged()
                .collect { (draftId, text) ->
                    repository.saveNote(draftId, text)
                }
        }
    }
}
~~~

Sườn này giả định owner chỉ gọi `start()` một lần, đã có exception handling, có scope/lifecycle đúng, và repository cập nhật revision/đảm bảo account. `collect` thực hiện từng lần ghi theo thứ tự, **khác `collectLatest` có thể cancel operation ghi đang chạy**. Tuy nhiên nếu scope bị cancel khi user rời màn hình thì những thay đổi chưa được commit vẫn có thể mất. Do đó production nên có **flush khi có yêu cầu rời editor**, trạng thái dirty/saving và cách persist gần thời điểm thay đổi hơn nếu cam kết sản phẩm đòi hỏi.

### 15.2. SwiftUI autosave với task debounce cần ownership rõ

Sườn ý tưởng:

~~~swift
@MainActor
final class DraftAutosaveCoordinator {
    private var pending: Task<Void, Never>?
    private let store: DraftFileStore

    init(store: DraftFileStore) {
        self.store = store
    }

    func schedule(_ draft: DraftSnapshot) {
        pending?.cancel()
        let store = self.store

        pending = Task {
            do {
                try await Task.sleep(
                    nanoseconds: 700_000_000
                )
                try Task.checkCancellation()
                try await store.save(draft)
                try Task.checkCancellation()
                // Owner có thể ghi nhận revision đã commit.
            } catch is CancellationError {
                // Chưa được hứa là đã lưu.
            } catch {
                // Phát SaveFailed an toàn, giữ working copy.
            }
        }
    }

    func cancelPendingDebounce() {
        pending?.cancel()
        pending = nil
    }
}
~~~

**Đây chỉ là ví dụ debounce, không phải autosave production bảo đảm độ bền.** `cancel()` có thể được yêu cầu sau khi lệnh file write đã bắt đầu; kết quả ghi và cập nhật UI cần cơ chế reconciliation. Nếu người dùng thoát/OS kill trước sleep, bản thay đổi chưa được commit. Muốn cam kết mạnh, hãy có save actor/queue theo revision và UI chỉ thông báo thành công sau `await store.save`, thêm persistent journal khi cần.

### 15.3. Các chính sách nên quyết định trước

| Quyết định | Ví dụ một chính sách rõ ràng |
| --- | --- |
| Có cho phép rời editor khi dirty? | Hỏi “Lưu / Bỏ / Tiếp tục sửa” |
| Autosave sau bao lâu? | Sau một khoảng không nhập, nhưng không hứa dữ liệu chưa commit |
| Có force flush khi app background? | Cố gắng flush, nhưng không phụ thuộc callback cuối |
| Thế nào là Save thành công? | Transaction/file commit trả thành công |
| Nếu Save lỗi thì sao? | Giữ working copy, báo lỗi có retry; không dismiss thành công |
| Nếu save A và B đến đảo thứ tự? | Kiểm tra revision, áp kết quả/commit đúng phiên |
| Nếu storage đầy? | Error state, không nói đã lưu; hướng dẫn giải phóng dung lượng |
| Khi offline? | Commit local, đặt PENDING, không nhầm với SYNCED |

**Không dùng số lần “callback save được gọi” để làm số lần “dữ liệu đã được lưu”**.

## 16. Validation, bàn phím và trải nghiệm nhập liệu sau recreation

Giữ note text là một phần; người dùng còn quan tâm **con trỏ đang ở đâu, field nào focus, bàn phím có che nút không, lỗi validation đã được xử lý hay chưa**.

### 16.1. Phân chia dữ liệu nên khôi phục

| Dữ liệu UI | Restore theo cách nào? | Lưu ý |
| --- | --- | --- |
| Text ngắn đang gõ | Small saved state nếu thích hợp | Không bao gồm password/token |
| Cursor/selection | State editor như TextFieldValue hoặc hệ native | IME composing region có thể không khôi phục nguyên vẹn |
| Focus field | Phục hồi có chọn lọc sau layout nếu UX cần | Không ép keyboard mở gây giật focus |
| Lỗi validation | Tính lại từ working fields | Không giữ stack trace hoặc message cũ không còn đúng |
| Chỉ số bước wizard | Route/saved scene state nhỏ | Kiểm tra bước còn hợp lệ với draft hiện hành |
| Scroll position | Scroll state saveable/restoration | Nếu layout đổi mạnh, áp vị trí hợp lý |
| Progress upload | Quan sát job/persistent status | Không tự đếm tiếp từ biến RAM |
| Password field | Không tự lưu plain-text vào UI saved state | Có thể yêu cầu nhập lại sau restart vì bảo mật |

### 16.2. Android Compose: state của field và lỗi

~~~kotlin
@Composable
fun TitleField(
    title: String,
    error: String?,
    onChange: (String) -> Unit
) {
    OutlinedTextField(
        value = title,
        onValueChange = onChange,
        label = { Text("Tên phiếu") },
        isError = error != null,
        supportingText = {
            if (error != null) {
                Text(error)
            }
        },
        modifier = Modifier.fillMaxWidth()
    )
}
~~~

Lỗi có thể được tính lại khi restore từ working values. Đừng chỉ đổi viền đỏ: TalkBack cần thông báo/lời giải thích phù hợp. Trong sản phẩm thật, thêm accessibility error semantics nếu cần sau khi kiểm thử thực tế.

### 16.3. SwiftUI: state và form dễ dùng

~~~swift
struct TitleField: View {
    @Binding var title: String
    let error: String?

    var body: some View {
        VStack(alignment: .leading) {
            TextField("Tên phiếu", text: $title)
                .textInputAutocapitalization(.sentences)
                .accessibilityIdentifier("form.title")

            if let error {
                Text(error)
                    .foregroundStyle(.red)
            }
        }
    }
}
~~~

Cú pháp modifier phụ thuộc deployment target, cần đặt cấu hình phù hợp với phiên bản iOS. `@Binding` có owner bên ngoài, cho phép form được render từ dữ liệu mới khi đã khôi phục. Lỗi phải có văn bản và action rõ, không chỉ dấu chấm than.

### 16.4. Không nhầm “text restored” với “valid form”

Một record đã lưu có thể không còn hợp lệ sau khi:

- server thay đổi validation contract;
- quyền user bị thu hồi;
- attachment bị xóa;
- account switch;
- backend đã nhận revision mới;
- locale/timezone thay đổi ý nghĩa một input.

Khi restore, **validate lại trước khi submit**, không coi vì form từng hợp lệ nên mọi điều kiện hiện tại vẫn đúng. Validation ở UI hỗ trợ phản hồi nhanh, domain/backend mới kiểm tra bất biến nghiệp vụ.

## 17. Attachment và quyền truy cập file qua gián đoạn

Một biểu mẫu chụp ảnh hoặc chọn tệp có **hai trạng thái khác nhau**:

1. UI đang hiển thị preview ảnh đã chọn.
2. Ứng dụng có **quyền và đường dẫn bền vững** để mở file khi process được tạo lại.

Đừng coi một `Bitmap`/`UIImage` còn trong RAM là bằng chứng ảnh đã được lưu.

### 17.1. Android: URI từ picker

- Activity Result trả URI có quyền theo contract.
- Lưu draft ID và request identity ở screen owner/saved state nhỏ.
- Sau callback, kiểm tra user vẫn ở đúng account/draft.
- Khi cần dùng lâu dài, sao chép bytes vào app-private storage hoặc giữ URI permission khi **được phép bởi provider/action**.
- Persist metadata gồm tên file nội bộ, MIME type, kích thước, checksum khi phù hợp và revision gắn với draft.
- Dọn file tạm chưa được reference sau lỗi/cancel.
- Không đưa bitmap/byte array vào `SavedStateHandle`/`rememberSaveable`.

### 17.2. iOS: PhotosPicker và security-scoped resources

- Với Photos Picker, dùng item provider/`loadTransferable` để nhận nội dung theo contract; **`PhotosPickerItem` không phải bản sao file bền vững** của ứng dụng.
- Với Document Picker/file URL có security scope, quản lý `startAccessingSecurityScopedResource()`/`stopAccessingSecurityScopedResource()` khi áp dụng, và bookmark khi use case yêu cầu truy cập lâu dài và policy cho phép.
- Nếu sản phẩm phải giữ ảnh offline, đưa dữ liệu vào app container và ghi metadata vào repository.
- File URL có thể không còn quyền đọc khi mở lại; phải có state “Yêu cầu chọn lại tệp” thay vì crash.
- Ảnh cá nhân/GPS metadata cần theo chính sách riêng tư; không log full URL hoặc nhúng ảnh thật vào fixture.

### 17.3. Đồng bộ tệp và record nhất quán

Nếu ghi database thành công nhưng copy ảnh thất bại, record phải thể hiện `ATTACHMENT_MISSING`/`PENDING_COPY`, không tự coi phiếu hoàn chỉnh. Có thể dùng staged file + checksum/atomic rename, rồi transaction cập nhật metadata; cần reconciliation dọn orphan files và phát hiện missing files. **Một transaction SQLite không tự transaction cả filesystem**, nên phải thiết kế consistency ở tầng ứng dụng.

## 18. Background, scene và lifecycle callback: chỉ là cơ hội, không phải bảo đảm

### 18.1. Android

`onPause`/`onStop` cho biết thay đổi lifecycle; có thể ghi một phần state hoặc yêu cầu flush theo điều kiện. Nhưng không bảo đảm process sẽ luôn có cơ hội tiếp tục một coroutine pending sau khi app vào background. Với job đồng bộ đã cam kết, **ghi outbox vào Room trước**, sau đó dùng WorkManager và reconciliation phù hợp.

Nếu job đang upload khi user xoay màn hình, không được hủy job chỉ vì Activity recreate. Một job nghiệp vụ có owner/service riêng; UI mới quan sát lại trạng thái.

### 18.2. iOS

`scenePhase` phản ánh `active`, `inactive`, `background` của scene, không phải “báo trước chắc chắn app sắp chết”. Có thể dùng nó để giảm resource và cơ hội flush nếu UI có dirty state, nhưng app có thể bị suspend/terminated trước khi hoàn tất việc ghi dài. Với upload/download cần chạy nền, đánh giá background URLSession/BackgroundTasks và giới hạn OS, không dùng `Task.detached` với kỳ vọng sống qua process death.

### 18.3. Không hứa độ bền từ timer hay navigation

- Autosave chỉ do timer kích hoạt có cửa sổ mất dữ liệu.
- `onDisappear` có thể xảy ra khi chuyển tab nhưng không bảo đảm xảy ra khi OS kill.
- Draft đã commit phải đọc lại từ persistent storage, không từ route object.
- Background jobs có thể bị trì hoãn, thay đổi policy hoặc fail; UI trạng thái PENDING là chính xác trong lúc chờ.
- Force-quit/force-stop có hậu quả khác background thông thường; không đồng nhất trong tài liệu test.

## 19. Khôi phục theo revision: working copy và bản đã commit có thể khác nhau

Sau một gián đoạn, ứng dụng có thể có:

- **Bản đã commit** trong database: F-204 revision 4, note “Ảnh đầu ca”.
- **Working copy** được restore từ saved state: note “Ảnh đầu ca, cần kiểm tra thêm”, tạo từ revision 4.
- **Bản trên server**: revision 5 được một thiết bị khác đồng bộ trong lúc người dùng offline.

Nếu cứ lấy working copy và ghi đè lên repository không kiểm tra, ta có thể mất cập nhật mới của user khác. Cần có **quy tắc khôi phục và conflict**.

### 19.1. Thuật toán phục hồi đề xuất

~~~mermaid
flowchart TD
    OPEN["Mở editor hoặc recreate scene"] --> ID["Lấy draft ID / account scope"]
    ID --> AUTH{"Session còn hợp lệ?"}
    AUTH -->|"Không"| LOGIN["AuthRequired; không hiển thị draft cũ"]
    AUTH -->|"Có"| DB["Đọc bản đã commit + revision"]
    DB --> SNAP{"Có working snapshot hợp lệ?"}
    SNAP -->|"Không"| READY["Dùng bản đã commit"]
    SNAP -->|"Có"| CHECK{"baseRevision khớp?"}
    CHECK -->|"Có"| MERGE["Khôi phục working text; dirty=true"]
    CHECK -->|"Không"| CONFLICT["Conflict: so sánh, chọn merge/reload"]
    READY --> FORM["Render form"]
    MERGE --> FORM
    CONFLICT --> FORM
~~~

`baseRevision` là revision mà working copy bắt đầu chỉnh sửa. Nếu chỉ lưu note nhỏ vào SavedStateHandle nhưng không lưu base revision, app không biết được note đó được tạo trên bản nào. Nếu form quan trọng, lưu thêm `draftId`/`baseRevision` nhỏ cùng với working text hoặc lưu một draft staging record bền vững hơn.

### 19.2. Trường hợp khó

| Trường hợp | Hành vi an toàn |
| --- | --- |
| Draft đã bị xóa khi app background | Không âm thầm tạo lại record bằng ID cũ; giải thích và cho chọn hành động hợp lệ |
| Account đổi từ A sang B | Bỏ snapshot UI của A, chặn truy cập tệp/cache A |
| Saved state có working copy cũ hơn DB | Không tự overwrite DB, cân nhắc conflict UI |
| Tệp ảnh bị thiếu hoặc quyền hết hạn | Hiện “Ảnh không còn truy cập được”, cho chọn lại |
| Server ack revision 4 trong khi local revision 5 | Giữ revision 5 PENDING, không chuyển thành SYNCED |
| Database migration thất bại | Error/recovery path, không set text rỗng và Save đè dữ liệu |
| User bấm Lưu hai lần | Debounce/disable/operation ID, không tạo hai lệnh nghiệp vụ ngoài ý muốn |
| Hai scene cùng chỉnh một draft | Version check, transaction và conflict handling |

### 19.3. Không lưu error message cũ như dữ liệu bất biến

Một lỗi “không có mạng” có thể hết khi người dùng quay lại, và một lỗi “field bắt buộc” có thể không còn sau khi restore nội dung mới. Lưu input và trạng thái nghiệp vụ, sau đó **tính lại validation/error từ state hiện hành** thay vì replay mọi toast/alert cũ.

## 20. Bảo mật dữ liệu biểu mẫu khi khôi phục

Biểu mẫu có thể chứa mật khẩu, thông tin cá nhân, địa điểm, ảnh hoặc dữ liệu công việc. Cơ chế restore phải thuộc cùng security boundary với dữ liệu thật.

### 20.1. Không lưu bí mật trong snapshot UI

- Không đưa password, access token, refresh token, khóa riêng hoặc nguyên file ảnh vào `SavedStateHandle`/`rememberSaveable`/`SceneStorage`.
- Với form đăng nhập, có thể chấp nhận người dùng phải nhập lại password sau interruption.
- Dữ liệu riêng tư đã commit cần storage/file protection/encryption và chính sách xóa phù hợp threat model.
- Không ghi nội dung field vào console/analytics/crash reports hoặc test screenshot khi chứa PII.
- Không đưa toàn bộ draft vào route/deep link/notification extras.

### 20.2. Account và tenant phải nằm trong namespace dữ liệu

Nếu F-204 chỉ là ID cục bộ, cùng chuỗi ID có thể tồn tại ở hai tài khoản. Repository/cache/file path cần **account/tenant partition** và kiểm tra session. Saved UI state “đã chọn F-204” không chứng minh quyền xem F-204.

Khi logout:

1. Hủy/giới hạn các request UI của account cũ.
2. Clear/sanitize form transient state, modals và navigation route nhạy cảm.
3. Tách hoặc xóa local drafts theo retention policy và quyền của người dùng.
4. Ngăn callbacks đến muộn từ account A cập nhật UI của B.
5. Không tự động resume upload A dưới token của B.

### 20.3. Không lưu raw ảnh vào test fixture

Các ví dụ và UI test nên dùng bản nháp giả, ảnh fixture tự tạo và mã `F-204`. Tránh ảnh chụp thực địa chứa tọa độ/biển số/thông tin khách hàng. Công cụ test và screenshot CI có thể lưu artifact lâu hơn dự kiến.

## 21. Kiểm thử Android: xoay, tạo lại Activity và process death

### 21.1. Ma trận cần phân biệt

| Tình huống | Cách thử | Điều mong đợi |
| --- | --- | --- |
| Compose recomposition | Đổi một state không liên quan | Note không bị reset |
| Activity recreation | `ActivityScenario.recreate()` hoặc rotate thiết bị | State nhỏ từ rememberSaveable/handle vẫn phù hợp |
| Mở picker rồi quay lại | Activity Result với fixture ảnh | Note/priority còn, kết quả ảnh gắn đúng draft |
| Đổi tab/đóng modal | Điều hướng thật | Dirty form theo policy, không mất âm thầm |
| App background/foreground | Home, mở app khác, quay lại | Không gán Saved khi chưa commit |
| OS process death | Đưa app xuống nền, thử thu hồi process rồi relaunch theo điều kiện | Load local committed draft; transient restore chỉ nếu snapshot có |
| Force-stop | `am force-stop` và relaunch | Không giả định saved-state restore như OS kill |
| Storage full/error | Fake repository ném lỗi | Giữ working copy, báo Failed |
| Account switch | Logout A → login B khi request còn chạy | Không lộ nội dung/URI A |
| Multiwindow | Hai editor cùng draft | Không ghi đè revision mới âm thầm |

### 21.2. Unit test SavedStateHandle với input nhỏ

~~~kotlin
@Test
fun restoredWorkingNoteIsVisible() {
    val handle = SavedStateHandle(
        mapOf(
            "draftId" to "F-204",
            "edit.note" to "Nội dung vừa nhập"
        )
    )
    val fakeRepository = FakeDraftRepository()

    val model = DraftEditorViewModel(
        handle = handle,
        repository = fakeRepository
    )

    assertEquals(
        "Nội dung vừa nhập",
        model.note.value
    )
}
~~~

`FakeDraftRepository` là implementation test phải định nghĩa theo `DraftRepository` trong dự án. Test cho thấy **một ViewModel mới đọc được dữ liệu đã có trong handle**, không tự mô phỏng OS từng lưu nó hoặc bảo đảm file được ghi.

### 21.3. Compose UI test ActivityScenario.recreate

Ví dụ test skeleton khi app có `MainActivity` và form có test tag:

~~~kotlin
@get:Rule
val composeRule = createAndroidComposeRule<MainActivity>()

@Test
fun recreatingActivityKeepsWorkingTitle() {
    composeRule.onNodeWithTag("form.title")
        .performTextInput("Kho phía nam")

    composeRule.activityRule.scenario.recreate()

    composeRule.onNodeWithTag("form.title")
        .assertTextContains("Kho phía nam")
}
~~~

Đây là **test skeleton**; app phải có MainActivity dẫn thẳng tới form fixture, TextField `Modifier.testTag("form.title")`, Compose UI Testing và runner phù hợp. `scenario.recreate()` test **Activity recreation**, không phải system process death. Để xác minh business persistence cần test database/launch lại process riêng.

### 21.4. Thử trên thiết bị bằng ADB

Khi cần khảo sát khác biệt giữa recreation và process kill:

~~~text
# Ví dụ minh họa, thay package và bảo đảm dữ liệu test.
adb shell pidof com.example.fieldnotes

# Đưa app xuống nền rồi, trong điều kiện được phép,
# thử yêu cầu hệ thống kill process nền:
adb shell am kill com.example.fieldnotes

# Force-stop có ngữ nghĩa khác; không dùng làm mô phỏng
# tương đương system-initiated process death:
adb shell am force-stop com.example.fieldnotes
~~~

`am kill` chỉ tác động theo policy hệ thống cho process phù hợp, **không đảm bảo mọi lần đều giết được process**. Kiểm tra PID trước/sau và quan sát relaunch thật. `am force-stop` là thao tác chủ động có ngữ nghĩa khác OS memory kill; không dùng kết quả force-stop để kết luận cơ chế saved-state restoration.

Bật Developer option “Don't keep activities” có thể giúp thử Activity destruction nhưng **không tương đương process death**. Một test đáng tin cần xác định chính xác điều kiện nào đã xảy ra, ghi lại phiên bản Android và kết quả snapshot.

## 22. Kiểm thử iOS: xoay, scene lifecycle và khởi chạy lại

### 22.1. Test storage bằng hai instance khác nhau

Với `DraftFileStore` ở mục 14:

~~~swift
import XCTest
import Foundation

final class DraftFileStoreTests: XCTestCase {
    func testDraftCanBeLoadedFromNewStoreInstance() async throws {
        let folder = FileManager.default.temporaryDirectory
            .appendingPathComponent(
                UUID().uuidString,
                isDirectory: true
            )
        defer {
            try? FileManager.default.removeItem(at: folder)
        }

        let url = folder.appendingPathComponent("draft.json")
        let input = DraftSnapshot(
            id: "F-204",
            accountID: "test-A",
            note: "Đã lưu offline",
            revision: 4
        )

        let first = DraftFileStore(fileURL: url)
        try await first.save(input)

        let second = DraftFileStore(fileURL: url)
        let restored = try await second.load()

        XCTAssertEqual(restored, input)
    }
}
~~~

Test này chứng minh **đã ghi một file và instance mới đọc lại**, chưa chứng minh iOS scene restoration, file protection trên thiết bị khóa, migration hoặc quá trình bị OS kill thật. Với Core Data/SwiftData, dùng test container/database phù hợp và tạo context/container mới để kiểm tra reload.

### 22.2. XCUITest kiểm tra form sau xoay

~~~swift
import XCTest

final class EditorUITests: XCTestCase {
    func testTextRemainsAfterRotation() {
        let app = XCUIApplication()

        app.launchArguments = [
            "-ui-testing",
            "-fixture",
            "draft-F204"
        ]
        app.launch()

        let title = app.textFields["form.title"]
        XCTAssertTrue(
            title.waitForExistence(timeout: 5)
        )

        title.tap()
        title.typeText("Kho phía nam")

        XCUIDevice.shared.orientation = .landscapeLeft

        XCTAssertTrue(
            title.waitForExistence(timeout: 5)
        )
        XCTAssertTrue(
            (title.value as? String ?? "")
                .contains("Kho phía nam")
        )

        XCUIDevice.shared.orientation = .portrait
    }
}
~~~

`-ui-testing`/`-fixture` và `form.title` là test contract **do app tự triển khai**. Test cần target phù hợp và loại control đúng theo accessibility tree; input nhiều dòng có thể xuất hiện dưới `textViews` thay vì `textFields`. Nên khôi phục orientation trong teardown nếu bộ test có nhiều case. **Rotation test thành công chưa chứng minh form được khôi phục sau app relaunch.**

### 22.3. Test app background/process restart

- Dùng simulator và thiết bị thật để xoay, chuyển app, mở sheet/PhotosPicker, trở về, rồi kiểm tra note và focus.
- Dùng UI test hoặc manual flow: **Save → đóng app → launch lại → đọc từ repository**, assert bản commit vẫn còn.
- Với process termination do test/simulator command, ghi rõ đây là **terminated process**, không khẳng định giống OS jetsam hoặc force-quit ở mọi hoàn cảnh.
- Đối với `@SceneStorage`, test khi scene được giữ/khôi phục và khi scene bị xóa; không giả định cả hai giống nhau.
- Trên iPad, mở hai cửa sổ cùng app và thử revision/conflict cũng như scene isolation.
- Test với iOS thấp nhất mà sản phẩm hỗ trợ, phiên bản OS đại diện và thiết bị thật khi liên quan tới file protection/picker/background.

## 23. Mười lỗi thiết kế hay gặp

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Chỉ dùng Compose `remember` cho input cần giữ qua Activity recreation | Xoay máy làm trống field | `rememberSaveable` hoặc screen owner thích hợp |
| Tin ViewModel sống qua OS process death | Form bị reset khi process mới | `SavedStateHandle` nhỏ + tải repository |
| Lưu bitmap lớn vào Bundle | IPC/serialization lỗi hoặc lag | File app-private + metadata ID |
| “Đã lưu” ngay khi người dùng nhấn nút | Mất dữ liệu nếu transaction fail | Chờ commit mới xác nhận |
| Lưu chỉ ở `onStop`/`onDisappear` | OS kill có thể xảy ra không có callback đáng tin | Commit sớm, autosave policy và durable storage |
| Debounce chưa commit nhưng báo Saved | Mất ký tự trong thời gian chờ | Phân biệt Scheduled/Saving/Saved |
| Hai owner cùng giữ một bản note | Restore/async load ghi đè input mới | Một source of truth + mapper |
| SwiftUI `.id(UUID())` ép refresh | View identity đổi, `@State` reset | ID ổn định theo draft |
| Dùng `@SceneStorage` cho toàn bộ phiếu | Không bảo đảm persistence, dữ liệu lớn | Scene storage chỉ lưu ID/bước nhỏ |
| Ghi file ảnh và DB độc lập không reconciliation | Mất ảnh hoặc orphan files | Stage/transaction/cleanup |
| Callback lưu revision cũ ghi đè revision mới | Lost update | Compare-and-swap, operation ID |
| Force-stop được coi giống OS background kill | Đánh giá sai saved state | Test từng loại gián đoạn riêng |
| Logout nhưng giữ form saved state của A | Rò dữ liệu giữa account | Reset/sanitize account-scoped state |
| UI tự upload khi render lại | Request trùng khi xoay/recomposition | Use case/outbox và idempotency |
| Khôi phục lỗi validation cũ nguyên xi | Báo lỗi sai trạng thái | Revalidate working copy |
| Không test keyboard/cursor | Người dùng mất vị trí nhập dù text còn | TextFieldValue/focus tests phù hợp |
| Không kiểm tra dung lượng đầy | “Saved” giả trong khi IO lỗi | SaveFailed, giữ input và retry |
| Restore draft bị xóa từ server rồi ghi lại | Tái tạo dữ liệu không hợp lệ | Auth/NotFound/Conflict flow |

## 24. Case Study: bảo vệ phiếu F-204 trong mọi gián đoạn

**Bối cảnh giả định:** Nhân viên A đang dùng `FieldNotes`, ở chế độ offline, sửa phiếu F-204. Bản đã lưu hiện tại là **revision 4**, `syncStatus = PENDING` và note “Ảnh đầu ca”. Người dùng nhập thêm “Cần kiểm tra niêm phong”, chọn ảnh mới, xoay màn hình, trả lời cuộc gọi rồi tiếp tục sửa. Sau đó nhấn **Lưu ngoại tuyến** và chuyển tab Đồng bộ. Khi app mở lại, họ muốn phiếu và trạng thái đúng.

### 24.1. Thứ tự thời gian và cam kết

| Bước | Sự kiện | Working state | Durable state | UI nên nói gì? |
| --- | --- | --- | --- | --- |
| 1 | Mở F-204 | Text từ revision 4 | Revision 4, PENDING | “Đang chỉnh sửa” |
| 2 | Nhập thêm nhưng chưa Save | Text mới, dirty=true | Vẫn revision 4 | “Chưa lưu” hoặc trạng thái autosave đúng |
| 3 | Xoay điện thoại | Restored transient text theo cơ chế Android/iOS | Vẫn revision 4 | Không nói đã lưu chỉ vì text còn |
| 4 | Chuyển app trả lời cuộc gọi | Working copy có thể còn hoặc được snapshot | Vẫn revision 4 | Không cam kết text chưa commit sống qua mọi process kill |
| 5 | Chọn ảnh | Preview + attachment staging | File có thể chưa commit vào draft | “Ảnh đã chọn” khác “Ảnh đã lưu” |
| 6 | Nhấn Lưu | Saving với snapshot/input | Transaction đang chạy | “Đang lưu...” |
| 7 | Transaction thành công | Working copy khớp revision 5 | Revision 5, PENDING | “Đã lưu ngoại tuyến, chờ đồng bộ” |
| 8 | Chuyển tab | View editor có thể bị loại | Revision 5 còn | Job sync vẫn thuộc business owner |
| 9 | Process bị OS kết thúc | Objects RAM mất | Revision 5 còn | Khi mở lại, tải revision 5 |
| 10 | Server xác nhận revision 5 | State được observe mới | Revision 5, SYNCED | “Đã đồng bộ” |

Nếu app chết ở bước 6 **trước commit**, bản revision 5 chưa chắc tồn tại. Nếu ghi transactional hoàn tất trước khi process chết, lần mở mới phải đọc revision mới từ local storage. Cần báo trạng thái chính xác, không suy đoán dựa trên việc một Task đã được tạo.

### 24.2. Luồng khôi phục có thể kiểm chứng

~~~mermaid
flowchart TD
    LAUNCH["Mở lại editor"] --> AUTH{"Account có quyền với draft?"}
    AUTH -->|"Không"| BLOCK["AuthRequired/NotFound; không lộ dữ liệu"]
    AUTH -->|"Có"| READ["Read persistent draft + revision"]
    READ --> SMALL["Restore transient input nhỏ nếu snapshot hợp lệ"]
    SMALL --> DIFF{"Cùng base revision?"}
    DIFF -->|"Có"| EDIT["Giữ working text; tính dirty"]
    DIFF -->|"Không"| CONFLICT["Conflict/merge/ask user"]
    EDIT --> VIEW["Render form"]
    CONFLICT --> VIEW
    VIEW --> SAVE["User Save / autosave policy"]
    SAVE --> TX["Commit + PENDING outbox"]
    TX --> CONFIRM["SavedLocally"]
~~~

**Không biến nhánh restore thành “tự bấm Save”**: việc tạo lại UI có thể diễn ra nhiều lần, và tự động submit khi restore có thể dẫn tới upload trùng hoặc ghi đè bản mới.

### 24.3. Đề xuất cấu trúc trách nhiệm

~~~text
DraftEditorContent
  - render fields; noteChanged, priorityChanged, saveClicked
  - keyboard focus, scroll, field labels

DraftEditorScreenOwner (Android ViewModel / iOS Observable model)
  - draftID/account scope
  - working copy; baseRevision; dirty/saving/errors
  - restore small UI state; load committed draft
  - call SaveDraftUseCase, manage UI-only tasks

SaveDraftUseCase
  - validate business constraints
  - check authorization/session
  - save with expectedRevision and atomic transaction
  - ensure outbox state is consistent

DraftRepository
  - Room/SQLite or Core Data/SwiftData/files
  - attachment metadata/file ownership
  - observe current revision and sync state

SyncCoordinator
  - observes PENDING records
  - WorkManager / iOS mechanism appropriate for job
  - idempotent HTTPS + reconcile acknowledgements
~~~

### 24.4. Tiêu chí chấp nhận

1. Xoay Android không làm mất input ngắn nếu screen/config đã triển khai saveable state phù hợp.
2. iOS rotation/layout re-evaluation không tự tạo lại working copy vô cớ.
3. Sau user đã được báo **“Đã lưu ngoại tuyến”**, close/relaunch app vẫn đọc được nội dung commit.
4. Không hiện **“Đã đồng bộ”** khi local vẫn PENDING.
5. Trình chọn ảnh không làm mất text; nếu quyền URI mất, UI yêu cầu chọn lại thay vì crash.
6. SaveFailed không xóa working copy, có retry và không điều hướng coi như thành công.
7. Có version check, một request cũ không ghi đè revision mới.
8. Logout A → login B không để lại text/ảnh/restore state của A.
9. Khi hai cửa sổ cùng chỉnh draft, có conflict policy thay vì last-write-wins ngầm.
10. Test phân biệt rõ **recreate Activity**, **terminate process**, **system memory reclaim** và **force-stop**, không dùng kết quả của một loại để chứng minh loại khác.

## 25. Bài tập thực hành

### Bài A — Chọn owner và storage

Bạn có form gồm: text ghi chú 300 ký tự, password đăng nhập, checkbox “Cần kiểm tra lại”, cursor position, draft ID, ảnh 8 MB, job upload và trạng thái Saved. Hãy đưa từng loại vào Android Compose state/`SavedStateHandle`/Room và iOS state/SceneStorage/Keychain/storage thích hợp. Giải thích phần nào không nên serialize.

### Bài B — Xoay và process death

Một developer dùng `remember { mutableStateOf("") }` cho note, và cho rằng `ViewModel` sẽ giữ nó sau process death. Hãy sửa mô hình này và mô tả điều kiện `rememberSaveable`/`SavedStateHandle` có thể khôi phục, cũng như giới hạn không bảo đảm.

### Bài C — SwiftUI state identity

Một SwiftUI View nhận `.id(UUID())` được tạo trong `body`. Người dùng gõ text, state khác thay đổi làm body chạy lại và note trở về chuỗi rỗng. Vì sao? Sửa bằng ID ổn định và nêu khi nào nên khôi phục từ store.

### Bài D — Autosave chưa được commit

Trong app, `onNoteChanged` khởi động debounce 700 ms và UI lập tức hiển thị “Đã lưu”. Sau 300 ms, OS thu hồi process. Chỉ ra lời hứa nào sai; đề xuất hai chiến lược giảm rủi ro và trạng thái UI cần dùng.

### Bài E — Ảnh đính kèm

Người dùng chọn ảnh trong picker rồi xoay máy hoặc mở lại app sau một ngày. Trình bày cách giữ liên kết giữa draft ID, file copy/URI, metadata và quyền truy cập trên Android và iOS. Nêu điều kiện phải yêu cầu chọn lại ảnh.

### Bài F — Revision conflict

Người dùng tạo working note ở revision 4, nhưng background worker/server đã cập nhật local record lên revision 5. Trước khi user bấm Save, app nên làm gì? Vì sao không chỉ ghi note mới vào database mà bỏ qua baseRevision?

### Bài G — Thiết kế test

Phân loại những test sau thành unit, UI/instrumented, integration hoặc manual device test: ViewModel đọc SavedStateHandle, ActivityScenario.recreate, Room commit/reopen, XCUITest rotation, scene restoration iPad, URI permission bị thu hồi và account switch.

### Bài H — Form bảo mật

Form nhập mật khẩu, ghi chú riêng tư và thông tin profile. Người dùng force-quit rồi mở lại dưới account khác. Hãy đề xuất chính sách restore field, clear saved state, Keychain/Keystore và log/screenshot fixture.

### Bài I — Save giữa navigation

Một màn hình gọi `viewModelScope.launch { saveDraft() }` rồi pop ngay. Có bảo đảm save thành công không? Nếu cần cho người dùng rời ngay, cần thiết kế lưu bền vững/outbox và thông báo kết quả như thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Ghi chú ngắn/checkbox/cursor có thể giữ trong transient UI state khi phù hợp; ID và bước có thể lưu nhẹ; password/token không ở saved UI state; ảnh bytes ở file; dữ liệu đã commit ở DB; job ở outbox/scheduler. SceneStorage chỉ phù hợp dữ liệu nhẹ.
- **B:** `remember` không mặc định qua Activity recreation; ViewModel giúp qua config nhưng cũ mất sau process death. `rememberSaveable`/`SavedStateHandle` dựa vào saved-state snapshot theo lifecycle, không phải database và không bảo đảm qua mọi force-stop/pop.
- **C:** ID ngẫu nhiên làm đổi View identity dẫn đến reset `@State`. Dùng ID ổn định theo draft, giữ owner đúng scope và nạp dữ liệu đã commit từ repository khi cần.
- **D:** UI đã hứa Saved trước commit. Có thể commit sớm hơn, explicit save/flush có xác nhận hoặc persistent journal. “Đang lưu/Chưa lưu” là trạng thái trung thực trước commit.
- **E:** Android quản lý URI flags/permission hoặc sao chép file vào app-private; iOS dùng PhotosPicker/DocumentPicker theo contract và sao chép/security scope thích hợp; persist metadata/ownership. Nếu file không còn, hiển thị missing attachment và picker lại.
- **F:** Compare-and-swap với base revision, phát Conflict và cho merge/reload. Ghi đè không kiểm tra sẽ làm mất thay đổi của nguồn khác.
- **G:** Unit cho state mapping/handle; Compose UI/instrumented cho Activity recreation; integration cho Room/durable file; XCUITest và device/manual cho rotation/scene/picker/permission; account switch cần nhiều tầng.
- **H:** Không restore password và token bằng UI snapshots. Data cần account partition, bảo vệ bằng storage/credential mechanism phù hợp, clear khi logout, không log PII. Khi B login, phải kiểm tra quyền trước khi render.
- **I:** Không; ViewModel có thể bị clear và scope cancel. Chờ commit trước pop hoặc gửi operation bền vững tới repository/outbox với trạng thái nghiệp vụ; không nói Saved khi mới enqueue in-memory.

</details>

## 26. Checklist review và kiểm thử trước phát hành

**Phân định dữ liệu**

- [ ] Có danh sách field nào là working state, field nào là persisted business data.
- [ ] UI chỉ hiển thị Saved sau khi local persistence trả thành công.
- [ ] “Saved offline” và “Synced server” khác trạng thái và khác câu thông báo.
- [ ] Route chỉ giữ ID/args nhỏ, không chứa entity/bitmap/credential.
- [ ] Saved UI state nhỏ, không gây chậm serialize hoặc TransactionTooLarge.
- [ ] Field nhạy cảm không bị ghi vào saved-state snapshots/logs/test artifacts.

**Android**

- [ ] Xoay/Activity recreation giữ input theo `rememberSaveable`/`SavedStateHandle` khi hợp đồng yêu cầu.
- [ ] ViewModel không được coi là object sống qua process death.
- [ ] State trong ViewModel và Compose không có hai nguồn thay đổi cạnh tranh.
- [ ] Room save có transaction, account scope và revision/conflict handling.
- [ ] Activity Result/URI permissions được kiểm tra và attachment lưu riêng.
- [ ] Navigation Back/Up/đổi tab có dirty policy, không hủy lưu đã cam kết.
- [ ] Test system kill khác test force-stop và `ActivityScenario.recreate`.

**iOS**

- [ ] `@State`/`@StateObject`/`@ObservedObject` có ownership/identity đúng.
- [ ] Không dùng `.id(UUID())` chỉ để ép redraw khiến working copy reset.
- [ ] `@SceneStorage` chỉ giữ giá trị nhẹ per-scene và không được coi là DB.
- [ ] SwiftData/Core Data/SQLite/file save có error handling và reload test.
- [ ] Document/PhotosPicker có policy copy file và security scope phù hợp.
- [ ] `onDisappear`/`scenePhase` không phải điểm commit duy nhất.
- [ ] Test iPad multiwindow nếu sản phẩm hỗ trợ.

**Trạng thái, UX và concurrency**

- [ ] Dirty/Loading/Saving/Saved/Failed/Conflict có nghĩa rõ và accessible labels đúng.
- [ ] Save retry không mất working input; storage full báo lỗi cụ thể/an toàn.
- [ ] Autosave debounce có cửa sổ mất dữ liệu được chấp nhận/giảm thiểu.
- [ ] Revalidate form sau restore, không tin field từng hợp lệ mãi mãi.
- [ ] Không ghi đè revision mới bằng kết quả save cũ.
- [ ] Job đồng bộ có owner/persistent outbox và không thuộc một View.
- [ ] Logout/account switch xóa state nhạy cảm và không gán nhầm callbacks.

**Kiểm thử thực tế**

- [ ] Recomposition/rotation, background/foreground, picker và pop được test.
- [ ] Commit/relaunch/reopen repository được test bằng dữ liệu giả.
- [ ] System process death được phân biệt với force-stop/force-quit.
- [ ] Có test lỗi storage, conflict, offline và permission revoked.
- [ ] Cursor, keyboard, font scale, TalkBack/VoiceOver không làm mất khả năng nhập.
- [ ] Build Release hoặc cấu hình phát hành đại diện được thử, không chỉ Preview.
- [ ] Dữ liệu test không chứa PII/credential hoặc ảnh người dùng thật.

## 27. Tổng kết

- **Xoay màn hình không đồng nghĩa process death.** Android thường có Activity configuration recreation; iOS thường relayout scene/view. Cả hai vẫn cần quản lý view identity, navigation và lifecycle.
- **UI state và durable data phải tách biệt.** `rememberSaveable`/`SavedStateHandle` và `@SceneStorage` hỗ trợ restoration của trạng thái nhẹ theo điều kiện hệ điều hành, **không phải kho lưu bản nháp đáng tin lâu dài**.
- **Một form bền vững cần repository và commit rõ ràng.** Room, SwiftData/Core Data, SQLite hoặc file thích hợp giữ dữ liệu đã lưu; transaction, revision và account scope bảo vệ khỏi lost update.
- **Autosave là một chính sách với cửa sổ rủi ro**, không phải phép màu. UI chỉ báo “Đã lưu” sau kết quả commit, có đường xử lý Failed/Retry/Conflict.
- **Ảnh đính kèm là dữ liệu và quyền truy cập thực**, không phải URI/bitmap tùy ý được chép vào Bundle hoặc SceneStorage.
- **Process death không được đảm bảo có callback cuối**. Nên persist sớm theo cam kết, khôi phục từ nguồn bền vững và không tự submit lại side effect khi dựng UI.
- **Kiểm thử phải phân biệt các loại gián đoạn** và bao gồm rotation, Activity recreation, process relaunch, modal/picker, multiwindow, account switch, permission và lỗi I/O.

Một biểu mẫu tốt phải giúp người dùng **tiếp tục công việc ở vị trí hợp lý**, nhưng quan trọng hơn, nó không tạo ra lời hứa sai rằng dữ liệu đã được lưu. Thiết kế đủ chặt để phân biệt “đang gõ”, “đã commit local” và “đã đồng bộ server” là nền tảng của ứng dụng di động đáng tin cậy.

## Tài liệu tham khảo chính thức

- Android Developers — [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving).
- Android Developers — [State lifespans in Compose](https://developer.android.com/develop/ui/compose/state-lifespans).
- Android Developers — [ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel).
- Android Developers — [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
- Android Developers — [Side effects in Compose](https://developer.android.com/develop/ui/compose/side-effects).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [DataStore](https://developer.android.com/topic/libraries/architecture/datastore).
- Android Developers — [Activity Result APIs](https://developer.android.com/training/basics/intents/result).
- Android Developers — [Photo picker](https://developer.android.com/training/data-storage/shared/photopicker).
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- Apple Developer — [SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage).
- Apple Developer — [Restoring your app's state with SwiftUI](https://developer.apple.com/documentation/swiftui/restoring-your-app-s-state-with-swiftui).
- Apple Developer — [State](https://developer.apple.com/documentation/swiftui/state).
- Apple Developer — [StateObject](https://developer.apple.com/documentation/swiftui/stateobject).
- Apple Developer — [AppStorage](https://developer.apple.com/documentation/swiftui/appstorage).
- Apple Developer — [SwiftData](https://developer.apple.com/documentation/swiftdata).
- Apple Developer — [Core Data](https://developer.apple.com/documentation/coredata).
- Apple Developer — [FileManager](https://developer.apple.com/documentation/foundation/filemanager).
- Apple Developer — [PhotosPicker](https://developer.apple.com/documentation/photospicker).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [URLSession background transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).




