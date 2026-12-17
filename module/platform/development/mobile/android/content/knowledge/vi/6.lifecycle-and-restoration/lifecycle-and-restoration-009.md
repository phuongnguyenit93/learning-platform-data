# Kiểm tra bản nháp khi xoay màn hình rồi mở lại sổ tay

## Mục tiêu bài học

Trong chương **Vòng đời và phục hồi** của lộ trình phát triển Android bằng Kotlin và Jetpack Compose, bài này hướng dẫn kiểm tra một hành vi người dùng rất cụ thể: **đang viết bản nháp, xoay điện thoại, rời màn hình rồi mở lại sổ tay thì nội dung nào phải còn và vì sao**.

Sau bài học, bạn có thể:

1. Phân biệt **recomposition**, **Activity recreation khi đổi cấu hình**, **rời màn hình rồi mở lại** và **hủy tiến trình**; nhận ra các cơ chế phục hồi khác nhau.
2. Xác định điều kiện thành công cho bản nháp **chưa lưu** và bản nháp **đã lưu xuống máy**, không đánh đồng hai trạng thái.
3. Sử dụng hợp lý `ViewModel`, `rememberSaveable`, `SavedStateHandle` và Room theo thời gian sống của dữ liệu.
4. Thực hiện bài kiểm tra thủ công có thể lặp lại trên điện thoại/emulator, bao gồm xoay nhiều lần, điều hướng và mở lại đúng sổ tay.
5. Phác thảo UI test bằng `createAndroidComposeRule` và `ActivityScenario.recreate()`, đồng thời hiểu những phần vẫn cần thử trên thiết bị thực.
6. Điều tra các lỗi thường gặp: draft mất khi xoay, Room ghi chậm, nội dung giữa hai sổ tay bị lẫn, dữ liệu cũ ghi đè phần đang nhập hoặc UI báo đã lưu quá sớm.

**Tình huống xuyên suốt:** ứng dụng học tập ngoại tuyến có chức năng **Sổ tay học tập**, trong đó người học mở sổ tay số `42`, gõ nội dung ôn Android, xoay từ dọc sang ngang, quay lại danh sách sổ tay, sau đó mở lại sổ số `42`. Nội dung cần được giữ đúng theo hợp đồng sản phẩm, ngay cả khi chưa có Internet.

---

## 1. Trước khi kiểm thử, định nghĩa rõ “bản nháp còn”

Câu “bản nháp không mất khi xoay và mở lại” thường che giấu **hai yêu cầu khác nhau**:

- **A — Giữ nội dung đang gõ khi xoay:** người học nhập text nhưng **chưa hoàn tất lưu**, Android tạo lại Activity do thay đổi cấu hình; text vẫn xuất hiện chính xác và người học tiếp tục chỉnh sửa.
- **B — Giữ bản nháp khi rời rồi mở lại sổ tay:** người học **đã có xác nhận dữ liệu được lưu vào máy**; sau khi điều hướng tới danh sách và mở lại cùng sổ tay, app tải đúng nội dung từ nguồn lưu trữ.

Nếu ứng dụng cam kết **tự động lưu mọi thay đổi**, yêu cầu B phải được diễn đạt chặt hơn: sau khi trạng thái `Đã lưu` xuất hiện, rời màn hình và mở lại phải đọc được nội dung đó. Chỉ gọi một hàm lưu bất đồng bộ rồi điều hướng ngay không đủ để chứng minh dữ liệu đã an toàn.

### 1.1. Bộ dữ liệu kiểm thử thống nhất

Dùng dữ liệu giả định, dễ xác minh:

| Thuộc tính | Giá trị kiểm thử |
|---|---|
| ID sổ tay cần kiểm tra | `42` |
| Tên sổ tay | `Ghi chú Android` |
| Nội dung ban đầu đã lưu | `Ôn vòng đời Activity` |
| Nội dung thêm khi kiểm thử | ` — Compose giữ bản nháp khi xoay; Room lưu để mở lại.` |
| ID sổ tay đối chứng | `43` |
| Nội dung sổ tay đối chứng | `Chỉ ôn WorkManager` |
| Kết nối mạng | Có thể tắt; bản nháp phải được lưu tại thiết bị |

Trong một lần chạy thật, ID và các text trên phải được **tạo bằng dữ liệu thử hoặc fixture riêng**. Không dựa vào số bản ghi tự tăng từ một cơ sở dữ liệu còn dữ liệu của lượt test trước. Khi tính năng dùng tên, mã hoặc cơ chế lưu khác, giữ nguyên tiêu chí thử, rồi thay fixture bằng giá trị tương ứng.

### 1.2. Kết quả mong đợi theo từng sự kiện

| Sự kiện | Nội dung vừa gõ chưa lưu | Bản nháp đã lưu Room |
|---|---|---|
| Compose recomposition | Còn nếu state đang được giữ đúng | Còn |
| Xoay khiến Activity được tạo lại | Còn nếu state thuộc ViewModel được scope đúng hoặc có saveable state | Còn; có thể đọc lại từ Room |
| Rời màn hình và quay lại cùng sổ tay | **Không đảm bảo** nếu chỉ giữ trong ViewModel của màn hình đã bị pop | Còn, nhờ dữ liệu bền vững |
| Hệ thống hủy tiến trình ở nền | `rememberSaveable`/`SavedStateHandle` chỉ hỗ trợ phần state nhỏ khi hệ thống phục hồi state tương ứng | Còn khi dữ liệu đã ghi xong |
| Người dùng force-stop, xóa task hoặc khởi động lại | Không dựa vào saved instance state để bảo đảm nội dung chưa lưu | Dữ liệu Room còn nếu không xóa dữ liệu app |
| Xóa dữ liệu ứng dụng | Không còn | Không còn, trừ khi có cơ chế khôi phục riêng |

**Nguyên tắc kiểm thử:** muốn kiểm tra **A**, không cần chạm nút Lưu trước khi xoay. Muốn kiểm tra **B**, phải biết thời điểm ứng dụng đã **xác nhận ghi thành công**. Nếu sản phẩm yêu cầu vẫn còn bản nháp sau khi bấm Back mà chưa từng được lưu, phải bổ sung cơ chế tự lưu hoặc yêu cầu xác nhận khi rời màn hình.

---

## 2. Vì sao xoay màn hình và mở lại là hai vòng đời khác nhau?

### 2.1. Xoay màn hình: configuration change

Ở cấu hình phổ biến, xoay màn hình làm Activity cũ bị hủy và Activity mới được tạo lại:

~~~mermaid
flowchart TD
    U[Người học đang nhập bản nháp] --> R[Thay đổi hướng thiết bị]
    R --> A1[Activity cũ: pause/stop/destroy]
    A1 --> A2[Activity mới: onCreate/start/resume]
    A2 --> Compose[Compose dựng lại giao diện]
    Compose --> State[Đọc trạng thái từ ViewModel hoặc saved state]
    State --> UI[TextField hiển thị đúng bản nháp]
~~~

Khi Activity được hệ thống tạo lại do thay đổi cấu hình, một `ViewModel` được gắn đúng `ViewModelStoreOwner` có thể **giữ lại cùng instance** và giữ state đang nhập. Nếu chỉ khai báo `var text = ""` bên trong `onCreate()` hoặc dùng `remember { mutableStateOf("") }` mà không có cơ chế save/restore, state có nguy cơ trở về giá trị ban đầu sau recreation.

**Chú ý:** một số app tự xử lý thay đổi cấu hình bằng `android:configChanges`, hoặc thiết bị không thay đổi hướng vì khóa xoay. Vì vậy, chỉ nhìn màn hình “đã xoay” chưa chứng minh Activity được tạo lại. Khi test lifecycle, phải xác định điều kiện thực sự đã xảy ra.

### 2.2. Rời rồi mở lại: vòng đời màn hình và dữ liệu bền vững

Khi người học bấm Back khỏi màn hình chi tiết, Navigation Compose thường **pop back stack entry**; ViewModel gắn với entry đó có thể bị `onCleared()`. Khi mở lại sổ `42`, màn hình tạo ViewModel mới và cần lấy nội dung từ repository/Room:

~~~mermaid
flowchart LR
    A[Nhập tại màn hình sổ 42] --> B[Lưu thành công]
    B --> DB[(Room: noteDrafts, ID 42)]
    B --> C[Pop màn hình chi tiết]
    C --> D[Mở lại sổ 42]
    D --> VM[ViewModel mới]
    VM --> DB
    DB --> E[Compose hiển thị bản nháp đã lưu]
~~~

Một phép thử chỉ điều hướng sang màn hình khác **nhưng giữ nguyên màn hình chi tiết trên back stack** có thể vô tình vẫn dùng cùng ViewModel. Bài kiểm tra B phải thực sự **rời/popup màn hình soạn thảo** và mở lại một entry mới, hoặc kiểm tra sau khi khởi động lại app, để chứng minh đã đọc dữ liệu lưu trữ.

### 2.3. Process death không phải chỉ là xoay

`ViewModel` không sống sót sau khi tiến trình ứng dụng bị hệ thống hủy. `rememberSaveable` và `SavedStateHandle` có thể phục hồi **UI state nhỏ** khi Android tái tạo task với saved instance state, nhưng chúng không thay thế lưu trữ bền vững. Saved state gắn với task/back stack, không bảo đảm sống qua `force-stop`, xóa task hoặc khởi động lại thiết bị.

Ngoài ra, saved state sử dụng cơ chế `Bundle` có giới hạn dung lượng và thời điểm ghi. **Không đưa toàn bộ nội dung ghi chú dài hoặc nhiều bản nháp lớn vào SavedStateHandle.** Room thích hợp cho dữ liệu bản nháp phải được giữ qua các phiên ứng dụng.

Tham khảo: [Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving), [Saving UI states](https://developer.android.com/topic/libraries/architecture/saving-states), [SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate).

---

## 3. Chọn chỗ giữ trạng thái theo thời gian sống

Ứng dụng sổ tay có thể chia state thành ba nhóm:

| State | Ví dụ | Cơ chế thường dùng |
|---|---|---|
| UI thuần, nhỏ và gắn với màn hình | Tab đang chọn, bộ lọc, vị trí cuộn/selection nhỏ | `rememberSaveable` hoặc `SavedStateHandle` tùy nơi sở hữu |
| Trạng thái soạn thảo hiện tại | Text người dùng đang gõ, cờ đang lưu/lỗi lưu | `ViewModel` + `StateFlow`; lựa chọn backup saved state khi nội dung đủ nhỏ |
| Dữ liệu cần tồn tại sau khi đóng và mở lại | ID sổ tay, body bản nháp, thời điểm cập nhật | Room qua repository/DAO; có thể đồng bộ server sau này |

### 3.1. `remember`, `rememberSaveable` và ViewModel

Ví dụ tối giản cho một bộ lọc giao diện:

~~~kotlin
@Composable
fun NotebookFilter() {
    var query by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { Text("Lọc sổ tay") }
    )
}
~~~

Ở ví dụ này, `rememberSaveable` phù hợp với một chuỗi UI nhỏ. `remember` thường chỉ giữ qua recomposition, không bảo đảm qua Activity recreation. Khi text thuộc logic lưu sổ tay, **nâng state lên ViewModel** để UI chỉ nhận state và phát sự kiện chỉnh sửa. Dù ở đâu, dữ liệu muốn mở lại sau khi rời màn hình phải được lưu ra Room hoặc cơ chế bền vững tương đương.

### 3.2. Không đồng nhất “ViewModel còn” với “đã lưu”

`viewModelScope.launch { repository.save(...) }` là một công việc bất đồng bộ. Nếu người dùng rời màn hình trước khi lưu hoàn tất, coroutine trong ViewModel scope có thể bị hủy. UI không được hiển thị `Đã lưu` chỉ vì sự kiện `onValueChange` đã cập nhật một `MutableStateFlow`.

Nếu thiết kế dùng **nút Lưu**, chỉ báo thành công **sau khi thao tác ghi hoàn tất**. Nếu thiết kế **tự lưu**, hiển thị trạng thái đang lưu/lỗi và xử lý yêu cầu rời màn hình khi vẫn còn thay đổi chưa bền vững. Đặt WorkManager cho đồng bộ với server sau này **không** thay thế bước bảo đảm draft đã lưu tại thiết bị.

---

## 4. Một triển khai tham khảo: Compose + ViewModel + Room

Để bài thực hành có tiêu chí kiểm thử rõ, ví dụ chọn chính sách:

- **Chỉnh sửa chưa bấm Lưu:** giữ trong ViewModel khi xoay màn hình; nếu cố rời màn hình khi chưa lưu, hiển thị cảnh báo.
- **Sau khi bấm Lưu và thấy “Đã lưu vào máy”:** nội dung ghi vào Room; có thể rời rồi mở lại, tắt mạng hoặc khởi động ứng dụng mới mà vẫn đọc được.
- **Mỗi sổ tay có ID riêng:** mở sổ `42` không được hiển thị bản nháp của sổ `43`.

Đây là **mã minh họa các thành phần chính** để tích hợp vào dự án đã có Room, lifecycle-viewmodel, lifecycle-runtime-compose và Navigation Compose. Ví dụ không bao gồm cấu hình Gradle, dependency injection, lớp `MainActivity` hoặc NavHost hoàn chỉnh. Những phần đó phải dùng cách khởi tạo thực sự của dự án.

### 4.1. Entity và DAO của Room

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert

@Entity(tableName = "note_drafts")
data class NoteDraftEntity(
    @PrimaryKey val notebookId: Long,
    val body: String
)

@Dao
interface NoteDraftDao {
    @Query(
        "SELECT * FROM note_drafts " +
            "WHERE notebookId = :notebookId LIMIT 1"
    )
    suspend fun findByNotebookId(notebookId: Long): NoteDraftEntity?

    @Upsert
    suspend fun upsert(draft: NoteDraftEntity)
}
~~~

Mỗi bản nháp được xác định bằng khóa `notebookId`. Truy vấn có `LIMIT 1`, trả `null` nếu chưa có bản nháp. `upsert` lưu bản nháp mới hoặc cập nhật bản nháp đã có cùng ID.

Database chứa DAO:

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteDraftEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDraftDao(): NoteDraftDao
}
~~~

Trong ứng dụng thật, tạo một instance database phù hợp trong tầng DI, khai báo cơ chế migration khi schema đổi phiên bản và không dùng `fallbackToDestructiveMigration()` cho dữ liệu ghi chú người dùng nếu không có chiến lược bảo toàn. `Room` lưu nội dung **trên thiết bị**; khi ngoại tuyến vẫn có thể đọc/ghi.

### 4.2. ViewModel giữ bản nhập và chỉ báo đã ghi thành công

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

data class DraftUiState(
    val body: String = "",
    val lastSavedBody: String = "",
    val isLoading: Boolean = true,
    val isSaving: Boolean = false,
    val loadFailed: Boolean = false,
    val hasPersistedDraft: Boolean = false,
    val errorMessage: String? = null
) {
    val hasUnsavedChanges: Boolean get() = body != lastSavedBody
}

class NotebookDraftViewModel(
    private val notebookId: Long,
    private val dao: NoteDraftDao
) : ViewModel() {

    private val _uiState = MutableStateFlow(DraftUiState())
    val uiState: StateFlow<DraftUiState> = _uiState.asStateFlow()

    init {
        loadDraft()
    }

    private fun loadDraft() {
        viewModelScope.launch {
            try {
                val stored = dao.findByNotebookId(notebookId)
                val storedBody = stored?.body.orEmpty()

                _uiState.update { current ->
                    current.copy(
                        body = storedBody,
                        lastSavedBody = storedBody,
                        isLoading = false,
                        loadFailed = false,
                        hasPersistedDraft = stored != null,
                        errorMessage = null
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        loadFailed = true,
                        errorMessage = "Không đọc được bản nháp."
                    )
                }
            }
        }
    }

    fun retryLoad() {
        if (_uiState.value.isSaving) return
        _uiState.update {
            it.copy(
                isLoading = true,
                loadFailed = false,
                errorMessage = null
            )
        }
        loadDraft()
    }

    fun onBodyChanged(newBody: String) {
        if (_uiState.value.isLoading || _uiState.value.loadFailed) return

        _uiState.update {
            it.copy(body = newBody, errorMessage = null)
        }
    }

    fun saveDraft() {
        val snapshot = _uiState.value
        if (
            snapshot.isLoading ||
            snapshot.loadFailed ||
            snapshot.isSaving ||
            !snapshot.hasUnsavedChanges
        ) return

        viewModelScope.launch {
            _uiState.update {
                it.copy(isSaving = true, errorMessage = null)
            }

            try {
                dao.upsert(
                    NoteDraftEntity(
                        notebookId = notebookId,
                        body = snapshot.body
                    )
                )

                _uiState.update { current ->
                    current.copy(
                        lastSavedBody = snapshot.body,
                        hasPersistedDraft = true,
                        isSaving = false
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        errorMessage = "Lưu thất bại. Hãy thử lại."
                    )
                }
            }
        }
    }
}
~~~

Đọc cách triển khai:

1. Khi tạo ViewModel cho **sổ `42`**, `init` đọc bản nháp cùng ID từ Room, rồi đưa vào `StateFlow`.
2. Khi gõ, `onBodyChanged()` cập nhật body **ngay**, Compose phản ánh lập tức. Việc này **chưa** được coi là đã lưu trên đĩa.
3. Khi bấm Lưu, `saveDraft()` chụp nội dung tại thời điểm đó và `upsert` vào Room.
4. Chỉ sau `upsert` thành công, `lastSavedBody` mới được cập nhật.
5. Nếu người dùng tiếp tục gõ **trong lúc đang lưu**, `body` mới có thể khác `lastSavedBody`; trạng thái `hasUnsavedChanges` vẫn đúng và ứng dụng có thể yêu cầu lưu lần nữa.
6. Khi `upsert` báo lỗi, UI giữ nguyên nội dung đang gõ để thử lại, không báo thành công giả; khi **đọc ban đầu** thất bại, UI khóa chỉnh sửa và có đường tải lại, tránh ghi đè bản cũ.

**Điều kiện sử dụng đoạn mã:** UI phải **khóa thao tác chỉnh sửa cho đến khi nạp xong** và mỗi notebook detail route phải có ViewModel đúng scope, đúng `notebookId`. Khi đi từ sổ `42` sang `43`, không dùng lại cùng instance ViewModel nếu nó còn giữ ID `42`. Ở dự án dùng Hilt/Koin/ViewModel factory, cách lấy `notebookId` từ navigation arguments và truyền DAO vào ViewModel phải được cấu hình tương ứng.

Trong một hệ thống lớn, nên ẩn Room DAO sau repository để dễ kiểm thử, thực hiện validation và đồng bộ; ví dụ gọi DAO trực tiếp ở đây để làm rõ luồng lưu/khôi phục.

### 4.3. Compose chỉ hiển thị state và chuyển sự kiện

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotebookDraftScreen(
    viewModel: NotebookDraftViewModel,
    onBackToNotebooks: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var showDiscardDialog by remember { mutableStateOf(false) }

    fun requestBack() {
        when {
            state.isSaving -> Unit // Chờ hoàn tất ghi.
            state.hasUnsavedChanges -> showDiscardDialog = true
            else -> onBackToNotebooks()
        }
    }

    BackHandler(enabled = state.hasUnsavedChanges || state.isSaving) {
        requestBack()
    }

    if (state.isLoading) {
        CircularProgressIndicator()
        return
    }

    if (state.loadFailed) {
        Column {
            Text(state.errorMessage ?: "Không đọc được bản nháp.")
            Button(onClick = viewModel::retryLoad) {
                Text("Thử tải lại")
            }
        }
        return
    }

    Column {
        OutlinedTextField(
            value = state.body,
            onValueChange = viewModel::onBodyChanged,
            label = { Text("Bản nháp của sổ tay") },
            modifier = Modifier.testTag("draftBody"),
            enabled = !state.isSaving
        )

        Button(
            onClick = viewModel::saveDraft,
            enabled = state.hasUnsavedChanges && !state.isSaving,
            modifier = Modifier.testTag("saveDraft")
        ) {
            Text(if (state.isSaving) "Đang lưu..." else "Lưu bản nháp")
        }

        if (
            state.hasPersistedDraft &&
            !state.hasUnsavedChanges &&
            !state.isSaving
        ) {
            Text(
                "Đã lưu vào máy",
                modifier = Modifier.testTag("draftSaved")
            )
        }

        state.errorMessage?.let { message ->
            Text(message, modifier = Modifier.testTag("draftError"))
        }

        Button(
            onClick = ::requestBack,
            modifier = Modifier.testTag("backToNotebooks"),
            enabled = !state.isSaving
        ) {
            Text("Về danh sách sổ tay")
        }
    }

    if (showDiscardDialog) {
        AlertDialog(
            onDismissRequest = { showDiscardDialog = false },
            title = { Text("Bản nháp chưa lưu") },
            text = { Text("Rời màn hình sẽ bỏ các thay đổi chưa lưu.") },
            confirmButton = {
                TextButton(onClick = {
                    showDiscardDialog = false
                    onBackToNotebooks()
                }) {
                    Text("Bỏ thay đổi")
                }
            },
            dismissButton = {
                TextButton(onClick = { showDiscardDialog = false }) {
                    Text("Tiếp tục viết")
                }
            }
        )
    }
}
~~~

**Vì sao UI này giúp kiểm tra dễ hơn?**

- `testTag("draftBody")` xác định TextField trong UI tests.
- `draftSaved` chỉ xuất hiện khi nội dung hiển thị trùng nội dung đã lưu thành công và không có ghi đang chạy.
- Người học có thể gõ rồi **xoay trước khi Lưu** để thử state trong ViewModel.
- Khi có thay đổi chưa lưu, cả nút quay lại và system Back đều đi qua cảnh báo bỏ thay đổi; trạng thái đang lưu tạm khóa thao tác rời trang.

Đây là màn hình minh họa cho quy trình **lưu thủ công**. Nó chưa phải trình soạn thảo đầy đủ về hiệu năng, bàn phím, accessibility hay điều phối nhiều phiên chỉnh sửa cùng một sổ tay. Khi lần đọc Room đầu tiên thất bại, UI chỉ hiển thị lỗi và nút thử tải lại; không cho chỉnh sửa/lưu một body rỗng có thể ghi đè bản nháp cũ. Trong sản phẩm thực, cần thêm trạng thái rỗng hợp lệ, lựa chọn điều hướng khi tải lỗi và khả năng phục hồi ở cấp repository.

---

## 5. Kiểm tra thủ công trên thiết bị/emulator

### 5.1. Chuẩn bị

Trước khi thử:

1. Dùng bản debug của ứng dụng có một màn hình danh sách sổ tay và màn hình chi tiết nối đúng `notebookId`.
2. Tạo sổ `42` với text `Ôn vòng đời Activity`, sổ `43` với `Chỉ ôn WorkManager`.
3. Bật chế độ xoay tự động của thiết bị; xác minh không có cấu hình cố định chiều màn hình làm test không thực sự đổi cấu hình.
4. Đảm bảo đang dùng **dữ liệu kiểm thử**, xác định được thời điểm ứng dụng báo `Đã lưu vào máy`; nếu dùng auto-save phải chờ trạng thái tương đương.
5. Ghi lại phiên bản APK, Android API, tên thiết bị/emulator, hướng ban đầu và kết nối mạng. Những thông tin này giúp tái hiện lỗi.

### 5.2. Ca TC-01 — Xoay khi nội dung chưa lưu

**Mục tiêu:** kiểm chứng yêu cầu A.

- **Given:** mở sổ `42`, màn hình đã nạp xong text `Ôn vòng đời Activity`.
- **When:** gõ thêm ` — Compose giữ bản nháp khi xoay; Room lưu để mở lại.` **nhưng chưa bấm Lưu**; xoay dọc → ngang.
- **Then:** TextField vẫn chứa đúng cả câu, không nhân đôi, không nhảy về text ban đầu. Nút Lưu vẫn có thể bấm; trạng thái chưa lưu không biến mất.
- **When:** xoay ngang → dọc thêm lần nữa, tiếp tục nhập ` Kiểm thử lần 2.`.
- **Then:** toàn bộ nội dung vẫn còn; thao tác gõ tiếp hoạt động bình thường.

**Kết quả sai thường thấy:** TextField trở lại `Ôn vòng đời Activity`. Điều này gợi ý state chỉ nằm trong composable `remember` hoặc Activity field và bị khởi tạo lại, hoặc logic nạp Room đã ghi đè state mới.

### 5.3. Ca TC-02 — Lưu rồi quay về và mở lại sổ tay

**Mục tiêu:** kiểm chứng yêu cầu B bằng một ViewModel mới.

- **Given:** đang ở sổ `42`, text đã sửa theo TC-01.
- **When:** bấm `Lưu bản nháp` và **đợi** nhãn `Đã lưu vào máy`.
- **When:** bấm `Về danh sách sổ tay` để pop detail route; chọn mở lại **sổ `42`**.
- **Then:** nội dung hiển thị phải khớp chính xác bản đã lưu, kể cả dấu câu và tiếng Việt.
- **Then:** sổ `43` vẫn chỉ có `Chỉ ôn WorkManager`.

**Chứng cứ đạt:** một bản ghi Room với khóa `42` chứa body mong đợi; lần mở lại đọc đúng ID, không dựa vào ViewModel đang còn ở back stack.

### 5.4. Ca TC-03 — Xoay, lưu, thoát và mở lại

Chạy kịch bản đầy đủ:

~~~text
Mở sổ tay 42
  → Gõ thêm text khi chưa lưu
  → Xoay dọc sang ngang
  → Kiểm tra text vẫn còn
  → Bấm Lưu bản nháp
  → Chờ "Đã lưu vào máy"
  → Về danh sách sổ tay
  → Mở lại sổ 42
  → Kiểm tra text khớp bản vừa lưu
  → Xoay ngang về dọc
  → Kiểm tra lại text
~~~

Tách kết quả kiểm tra thành hai mốc: **sau xoay** và **sau mở lại**. Nếu chỉ kiểm tra cuối chuỗi, không biết state sai ở Activity recreation hay ở lớp lưu trữ.

### 5.5. Ca TC-04 — Rời màn hình khi còn thay đổi chưa lưu

- **Given:** sổ `42` đã có bản lưu trước đó.
- **When:** gõ thêm một từ rồi bấm Back mà chưa lưu.
- **Then:** ứng dụng theo hợp đồng ví dụ hiển thị cảnh báo `Bản nháp chưa lưu`.
- **When:** chọn `Tiếp tục viết`.
- **Then:** vẫn ở editor, text vừa nhập còn nguyên.
- **When:** bấm Back rồi chọn `Bỏ thay đổi`, mở lại sổ `42`.
- **Then:** chỉ thấy nội dung **đã lưu từ trước**, không thấy phần đã chọn bỏ.

Nếu sản phẩm của bạn quy định **auto-save không cần nút Lưu**, kết quả mong đợi sẽ khác: Back phải đợi/hoàn tất lần ghi cuối hoặc bảo đảm một cơ chế bền vững trước khi rời màn hình. Phải ghi rõ hợp đồng đó khi viết test.

### 5.6. Ca TC-05 — Mở lại sau khi tiến trình kết thúc

- Lưu bản nháp và đợi `Đã lưu vào máy`.
- Đưa ứng dụng về nền, cho hệ thống có cơ hội dọn tiến trình hoặc dùng thao tác phù hợp trong môi trường kiểm thử.
- Khởi động lại ứng dụng, mở sổ `42`.
- Xác minh nội dung vẫn có trong Room.

Có thể dùng lệnh sau **chỉ khi kiểm thử dữ liệu đã lưu bền vững**:

~~~bash
adb shell am force-stop com.example.learning
~~~

Sau lệnh này, khởi chạy lại ứng dụng bằng launcher. `force-stop` **không phải mô phỏng tương đương** system-initiated process death để đánh giá `SavedStateHandle` hay `rememberSaveable`: nó làm mất ngữ cảnh khôi phục saved state mà hệ thống thường dùng, nhưng **không tự xóa Room database**. Không dùng `pm clear` hoặc Clear storage khi mục tiêu là kiểm tra draft đã lưu, vì thao tác đó xóa dữ liệu ứng dụng.

### 5.7. Ca TC-06 — Ngoại tuyến

- Tắt kết nối mạng hoặc bật chế độ máy bay trong môi trường kiểm thử.
- Mở sổ `42`, sửa và lưu thành công cục bộ.
- Xoay, rời màn hình, mở lại sổ `42`.
- Xác minh nội dung còn nguyên **không cần phản hồi từ máy chủ**.

Nếu ứng dụng còn đồng bộ server bằng WorkManager, kiểm tra riêng rằng lần sync khi có mạng không ghi đè một bản nháp local mới hơn bằng dữ liệu cũ. **Room là nguồn đọc bản nháp local** trong bài thực hành; đồng bộ mạng là nhu cầu khác có quy tắc xung đột riêng.

---

## 6. Tự động hóa một phần với Compose UI tests

Kiểm thử thủ công vẫn quan trọng để xác nhận rotation vật lý, bàn phím và trải nghiệm điều hướng. Tuy nhiên, các ca cốt lõi có thể tự động hóa để tránh hồi quy.

### 6.1. Điều kiện tiên quyết cho test

Các ví dụ sau giả định:

- `MainActivity` khởi động NavHost có danh sách sổ tay và màn hình soạn thảo.
- Màn hình danh sách có node gắn `testTag("openNotebook42")`; khi vào lại sổ `42`, tag đó vẫn được dùng.
- Màn hình soạn thảo sử dụng các tag `draftBody`, `saveDraft`, `draftSaved`, `backToNotebooks` như mã ở phần 4.
- Trước từng test, fixture tạo sổ `42` với nội dung xác định trong **Room database của môi trường test**; các test không dùng chung trạng thái bẩn.
- Ứng dụng tạo một `NotebookDraftViewModel` **đúng scope của notebook detail entry**, dùng ID từ navigation argument.

Đây là bộ khung minh họa. Muốn chạy trong project thật cần bổ sung import AndroidX Compose UI Test, test runner/dependencies và fixture/database test tương ứng; không thể chép thẳng vào một dự án chưa có những node/route này rồi coi là test đã hoàn chỉnh.

### 6.2. Xoay bằng `ActivityScenario.recreate()`

~~~kotlin
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextClearance
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookRotationTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun unsavedDraftSurvivesActivityRecreation() {
        // Fixture đã chuẩn bị notebook 42 trước khi bắt đầu test.
        rule.onNodeWithTag("openNotebook42").performClick()

        rule.waitUntil(timeoutMillis = 5_000) {
            rule.onAllNodesWithTag("draftBody")
                .fetchSemanticsNodes().isNotEmpty()
        }
        rule.onNodeWithTag("draftBody").performTextClearance()
        rule.onNodeWithTag("draftBody")
            .performTextInput("Kiểm thử xoay màn hình")

        // Chạy trên test thread, không gọi bên trong runOnUiThread.
        rule.activityRule.scenario.recreate()

        rule.onNodeWithTag("draftBody")
            .assertTextContains("Kiểm thử xoay màn hình")
    }
}
~~~

`ActivityScenario.recreate()` buộc Activity tạo lại và chuyển saved instance state sang Activity mới; nhờ đó kiểm tra hành vi recreation mà không phụ thuộc việc emulator có hỗ trợ thay hướng vật lý. **Nó không kiểm tra process death thật, không chứng minh dữ liệu đã lưu vào Room và không thay thế test xoay vật lý.**

Khi có dialog, animation hoặc tải dữ liệu bất đồng bộ, cần dùng khả năng chờ của Compose Test Rule/điều kiện trạng thái thích hợp. Không dùng `Thread.sleep(...)` tùy tiện khiến test chập chờn.

### 6.3. Lưu rồi mở lại sổ tay

~~~kotlin
import androidx.compose.ui.test.assertIsDisplayed

@Test
fun savedDraftIsReadAgainAfterReturningToNotebook() {
    rule.onNodeWithTag("openNotebook42").performClick()

    rule.waitUntil(timeoutMillis = 5_000) {
        rule.onAllNodesWithTag("draftBody")
            .fetchSemanticsNodes().isNotEmpty()
    }
    rule.onNodeWithTag("draftBody").performTextClearance()
    rule.onNodeWithTag("draftBody")
        .performTextInput("Bản nháp lưu trong Room")

    rule.onNodeWithTag("saveDraft").performClick()

    // Chờ tín hiệu chỉ xuất hiện sau khi DAO ghi thành công.
    rule.waitUntil(timeoutMillis = 5_000) {
        rule.onAllNodesWithTag("draftSaved")
            .fetchSemanticsNodes().isNotEmpty()
    }

    rule.onNodeWithTag("backToNotebooks").performClick()
    rule.onNodeWithTag("openNotebook42").performClick()

    rule.waitUntil(timeoutMillis = 5_000) {
        rule.onAllNodesWithTag("draftBody")
            .fetchSemanticsNodes().isNotEmpty()
    }
    rule.onNodeWithTag("draftBody")
        .assertTextContains("Bản nháp lưu trong Room")
}
~~~

Để đoạn trên độc lập về import trong file test, cần dùng các import `androidx.compose.ui.test.onAllNodesWithTag`, `performTextClearance`, `performTextInput` và `performClick` như ở đoạn mã trước (nếu chưa import trong cùng file). Mẫu đặt phương thức thứ hai **trong cùng lớp test** hoặc thêm `@get:Rule` tương đương.

Chạy test với database test riêng, dọn dữ liệu có chủ đích ở phần setup của fixture. Không lấy sự tồn tại của TextField sau khi điều hướng như bằng chứng đã đọc lại Room nếu app giữ nguyên ViewModel bằng cách không pop back stack.

### 6.4. Test nhỏ cho `rememberSaveable`

Nếu UI có bộ lọc sổ tay do Composable tự giữ, có thể dùng `StateRestorationTester` để kiểm tra riêng hành vi lưu/khôi phục state của composable:

~~~kotlin
val restoration = StateRestorationTester(composeTestRule)
restoration.setContent { NotebookFilter() }

// Thao tác nhập vào bộ lọc ở đây.
restoration.emulateSavedInstanceStateRestore()

// Khẳng định bộ lọc vẫn giữ query vừa nhập.
~~~

`StateRestorationTester` kiểm thử sự khôi phục state của composable, hữu ích cho `rememberSaveable`. Không dùng nó để thay thế test **đọc từ Room sau khi rời rồi mở lại sổ tay**.

Tài liệu: [Test your app's activities](https://developer.android.com/guide/components/activities/testing), [Compose testing](https://developer.android.com/develop/ui/compose/testing), [Compose testing common patterns](https://developer.android.com/develop/ui/compose/testing/common-patterns).

---

## 7. Vì sao bản nháp vẫn có thể mất dù đã dùng ViewModel?

### 7.1. ViewModel bị tạo lại do scope không đúng

Trên Navigation Compose, ViewModel nên gắn với **đúng màn hình hoặc navigation graph** mà state thuộc về. Nếu ứng dụng vô tình tạo ViewModel mới mỗi lần Compose recomposition, đang dùng factory không ổn định hoặc nắm ID sổ tay sai, xoay hoặc điều hướng có thể lấy nhầm state.

Ngược lại, nếu dùng một ViewModel quá rộng cho mọi sổ tay nhưng chỉ khởi tạo `notebookId` một lần, mở sổ `43` có thể hiển thị dữ liệu sổ `42`. Ghi rõ khóa sổ tay và ranh giới vòng đời.

### 7.2. Tải Room về muộn rồi ghi đè phần người dùng vừa gõ

Lỗi thường gặp:

~~~kotlin
// Minh họa thiết kế dễ lỗi, không dùng trực tiếp.
viewModelScope.launch {
    repository.observeDraft(notebookId).collect { draft ->
        _body.value = draft.body
    }
}
~~~

Nếu người dùng sửa `_body` cục bộ, một emission cũ từ repository có thể đi vào sau đó và **ghi đè** text chưa lưu. Tương tự, tải dữ liệu khi vừa vào màn hình rồi cập nhật state sau khi user đã nhập sớm cũng có thể gây lỗi.

Cách xử lý tùy hợp đồng:

- Đừng cho nhập cho tới khi initial load hoàn tất; trạng thái `isLoading` trong ví dụ làm điều đó.
- Duy trì rõ **`current editing body`** và **`last persisted body`**, không lẫn hai nguồn cập nhật.
- Nếu dùng Room `Flow` làm nguồn dữ liệu chính, cần chính sách hòa giải thay đổi từ database với bản đang sửa (ví dụ version/token, trạng thái dirty, merge/reload có kiểm soát).
- Nếu có server sync, cập nhật phiên bản và giải quyết xung đột theo quy tắc nghiệp vụ, không mặc định “bản đến sau là đúng”.

### 7.3. “Tự lưu” bằng debounce chưa hoàn tất trước khi Back

Ví dụ dễ sai:

~~~kotlin
// Chỉ minh họa một dạng rủi ro.
viewModelScope.launch {
    textChanges
        .debounce(600)
        .collectLatest { text -> dao.upsert(NoteDraftEntity(notebookId, text)) }
}
~~~

Trong ví dụ trên, nếu màn hình bị pop trước khi thời gian debounce kết thúc, coroutine `viewModelScope` có thể bị hủy và bản cuối **chưa được ghi**. `collectLatest` còn có thể hủy một lần lưu đang chạy nếu có thay đổi mới; việc giữ trạng thái “đã lưu” cần theo kết quả giao dịch thực.

Một triển khai tự lưu thực tế cần:

1. Định nghĩa **chính sách flush** khi rời màn hình; không chấp nhận điều hướng khi bản cuối chưa bền vững hoặc có cơ chế bảo đảm đáng tin cậy khác.
2. Đảm bảo thứ tự ghi, tránh lần ghi cũ hoàn tất sau và đè lần ghi mới.
3. Chỉ báo `Đã lưu` sau khi bản dữ liệu hiện tại thực sự được ghi thành công.
4. Kiểm thử chuyển màn hình **ngay sau khi gõ ký tự cuối**, khi đang mất mạng, khi thiết bị chậm và khi Room báo lỗi.
5. Không dùng saved state Bundle làm giải pháp cho bài toán lưu một ghi chú dài; dùng Room hoặc lưu trữ bền vững thích hợp.

### 7.4. Ghi vào sai bản ghi

Nếu repository luôn gọi `dao.upsert(NoteDraftEntity(notebookId = 42, ...))` dù đang ở sổ `43`, mở lại có thể thấy dữ liệu bị lẫn. Tương tự, tái sử dụng một `ViewModel` sai scope làm cả hai sổ chia sẻ cùng text. Luôn dùng ID ổn định từ navigation argument/đối tượng domain và kiểm tra cả **ghi** lẫn **đọc** bằng ID đó.

### 7.5. Chỉ thử bằng xoay rồi kết luận đã khôi phục dữ liệu

Trong một rotation thuần túy, cùng ViewModel có thể giữ text trong RAM. UI vẫn đúng dù ứng dụng **chưa lưu một byte nào vào Room**. Muốn chứng minh dữ liệu bền vững, phải thêm bước pop màn hình, tạo entry mới hoặc khởi động lại, và kiểm tra DB/luồng đọc được sử dụng.

---

## 8. Bộ tiêu chí chấp nhận cho tính năng

Một tính năng sổ tay được coi là đạt các yêu cầu trong bài khi thỏa bảng sau (với chính sách **nút Lưu** đã định nghĩa):

| Mã | Ca kiểm thử | Điều kiện đạt |
|---|---|---|
| AC-01 | Gõ rồi xoay ngang khi chưa lưu | Body vẫn đúng từng ký tự; không bị reset |
| AC-02 | Xoay lại dọc và tiếp tục gõ | Text không mất/nhân đôi; editor còn dùng được |
| AC-03 | Bấm Lưu rồi đợi xác nhận | Chỉ báo “Đã lưu” sau khi Room upsert thành công |
| AC-04 | Trở về danh sách rồi mở lại sổ `42` | ViewModel/route mới đọc đúng body từ Room |
| AC-05 | Mở sổ `43` | Không thấy text của sổ `42` |
| AC-06 | Back khi có thay đổi chưa lưu | Có cảnh báo; chọn “Tiếp tục viết” giữ text, “Bỏ” quay về dữ liệu cũ |
| AC-07 | Room ghi lỗi | Không báo thành công giả; text vẫn còn trong editor và có đường retry |
| AC-08 | Không có Internet | Lưu và mở lại local vẫn hoạt động |
| AC-09 | Force-stop sau khi đã lưu | Khởi động lại và mở đúng sổ vẫn đọc được Room |
| AC-10 | Xoay trong lúc đang lưu | Không ghi đè text và không mất trạng thái lưu; người dùng chỉ rời sau khi ghi hoàn tất |

**Nếu có auto-save:** thay AC-03 bằng “bản cuối được xác nhận đã tự lưu” và cập nhật AC-06 thành quy tắc Back chờ flush hoặc cảnh báo. Các ca còn lại vẫn có ý nghĩa.

### 8.1. Bảng thu thập bằng chứng khi test thực tế

Mẫu ghi kết quả cho một lượt test:

| Trường | Giá trị ví dụ |
|---|---|
| Thiết bị | Emulator Android, API theo môi trường test |
| Bản build | Debug build số... |
| Notebook ID | `42` |
| Trạng thái mạng | Offline |
| Text trước xoay | `Ôn vòng đời Activity — Compose giữ bản nháp khi xoay; Room lưu để mở lại.` |
| Text sau xoay | [Ghi chính xác text màn hình] |
| Đã có xác nhận lưu? | Có/Không, thời điểm quan sát |
| Text sau pop và mở lại | [Ghi chính xác text màn hình] |
| Thực tế so với mong đợi | PASS/FAIL |
| Bằng chứng | Ảnh/recording, log liên quan, phiên bản APK |

Khi lỗi xuất hiện, ghi cả **bước đầu tiên sai**. “Mở lại bị mất text” có thể do chưa bao giờ lưu, lưu lỗi, chọn sai ID hoặc logic read cũ; mỗi nguyên nhân cần sửa ở vị trí khác nhau.

---

## 9. Bài thực hành tự làm

### 9.1. Đề bài

Ứng dụng học có hai sổ tay:

- `notebookId = 42`, body trên đĩa lúc đầu là `Ôn ViewModel`.
- `notebookId = 43`, body trên đĩa lúc đầu là `Ôn Room`.

Người học mở sổ `42` và gõ thêm ` + saved state` nhưng chưa lưu. Họ xoay dọc → ngang, rồi chọn Lưu. Sau khi nhìn thấy `Đã lưu vào máy`, họ quay lại danh sách và mở sổ `43`, sau đó mở lại `42`. Cuối cùng họ tắt mạng, đóng ứng dụng và mở lại sổ `42`.

**Yêu cầu:**

1. Dự đoán body của sổ `42` tại **bốn mốc**: ngay sau gõ, sau xoay, sau mở lại sổ, sau khởi động app trong trạng thái offline.
2. Dự đoán body của sổ `43`.
3. Nếu không bấm Lưu mà pop màn hình, cơ chế ViewModel trong ví dụ có bảo đảm text còn sau khi mở lại không?
4. Nếu lỗi chỉ xảy ra khi xoay, nên xem state/scope nào trước?
5. Nếu lỗi chỉ xảy ra khi mở lại sau pop, nên xem phần nào trước?
6. Nếu mã auto-save dùng `debounce(600)` và người dùng bấm Back sau 100 ms, nguy cơ gì xuất hiện?
7. Nếu muốn bản nháp chưa kịp lưu vẫn được phục hồi sau **system-initiated process death**, liệu lưu toàn bộ body dài vào `SavedStateHandle` có phải giải pháp đúng không? Nêu hướng xử lý.

### 9.2. Tự đối chiếu

| Mốc | Body sổ `42` mong đợi |
|---|---|
| Ngay sau nhập | `Ôn ViewModel + saved state` |
| Sau xoay | `Ôn ViewModel + saved state` |
| Sau Lưu, pop và mở lại | `Ôn ViewModel + saved state` |
| Sau đóng/mở lại app, offline | `Ôn ViewModel + saved state` |

Sổ `43` phải luôn là `Ôn Room`; nó có khóa riêng và không nhận cập nhật của sổ `42`.

Giải thích các câu còn lại:

- **(3)** Không. `ViewModel` giữ state khi đổi cấu hình nhưng không bảo đảm sau khi màn hình bị pop và instance bị xóa.
- **(4)** Xem `remember`/`rememberSaveable`, ViewModel scope, luồng initial load và việc Activity có được recreate thật không.
- **(5)** Xem trạng thái xác nhận lưu, lỗi `dao.upsert`, ID khi ghi/đọc, navigation entry và truy vấn Room.
- **(6)** Coroutine debounce chưa kịp ghi; nếu ViewModel bị hủy, ký tự cuối có thể mất.
- **(7)** Không nên lưu ghi chú dài bằng Bundle/saved state. Lưu bản nháp vào Room theo chính sách đáng tin cậy; saved state chỉ giữ thông tin nhỏ để tái dựng UI khi hệ thống cho phép.

### 9.3. Phân tích một bug thực tế

Giả sử QA ghi: “Nhập `Ghi chú Compose`, xoay không mất, nhưng bấm Back ngay rồi mở lại chỉ còn `Ghi chú`.” Mã đang sử dụng một `StateFlow` cho UI và `debounce(800)` để ghi Room.

**Phân tích:** xoay thành công nhờ ViewModel, nhưng Back làm ViewModel bị hủy trước khi đợt debounce ghi xong. Dữ liệu Room vẫn là bản cũ, nên mở lại hiển thị text cũ.

**Hướng sửa:** đưa việc lưu về một cơ chế có xác nhận hoàn tất và xử lý Back phù hợp, hoặc chuyển thành nút Lưu nếu hợp đồng sản phẩm chấp nhận. Kiểm tra thêm thứ tự ghi nếu có nhiều yêu cầu song song. Viết ca hồi quy “gõ rồi Back ngay” để bảo đảm lỗi không tái diễn.

---

## 10. Checklist trước khi báo hoàn thành

- [ ] Đã định nghĩa rõ **chưa lưu** và **đã lưu**, cũng như cách UI xác nhận trạng thái.
- [ ] Đã kiểm thử xoay khi **chưa** nhấn Lưu; Body không reset.
- [ ] Đã xoay dọc ↔ ngang ít nhất hai lần, tiếp tục nhập được.
- [ ] Đã đợi kết quả Room lưu thành công trước khi pop màn hình.
- [ ] Đã pop detail route, tạo entry mới và mở lại đúng notebook ID.
- [ ] Đã kiểm tra sổ tay đối chứng không lẫn nội dung.
- [ ] Đã thử Back khi bản nháp còn thay đổi chưa lưu và khi đang lưu.
- [ ] Đã thử tắt mạng; bản nháp vẫn lưu/đọc local.
- [ ] Đã kiểm tra khởi động lại app với **dữ liệu đã lưu**, không nhầm với saved state.
- [ ] Đã phân biệt `ActivityScenario.recreate()` với việc thử process death thực.
- [ ] Đã có bằng chứng PASS/FAIL cho từng mốc, không chỉ xem màn hình cuối.

**Kết luận kỹ thuật:** giữ state trong ViewModel giúp bản nháp đang gõ vượt qua xoay màn hình khi ViewModel scope đúng; lưu vào Room mới cho bản nháp một thời gian sống dài hơn màn hình. Kiểm thử chỉ đầy đủ khi chứng minh được **cả hai mốc**: nội dung sau recreation và nội dung sau một lần mở lại màn hình thật sự.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving)
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states)
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Test your app's activities](https://developer.android.com/guide/components/activities/testing)
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Common patterns in Compose testing](https://developer.android.com/develop/ui/compose/testing/common-patterns)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
