# Phân biệt đang lưu, đã lưu và lưu thất bại trên màn sửa

Một người học mở ghi chú của bài giảng, chỉnh sửa tiêu đề và nội dung rồi nhấn **Lưu**. Nếu ứng dụng chỉ đóng màn hình ngay khi người học bấm nút, họ không biết dữ liệu đã được ghi thật hay chưa. Nếu giao diện hiện **Đã lưu** trước khi thao tác lưu hoàn thành, người học có thể rời màn hình và mất nội dung. Ngược lại, nếu một lỗi mạng được hiển thị như **Lưu thất bại** dù dữ liệu đã ghi an toàn vào thiết bị, thông báo cũng sai với thực tế.

Trong chương **Material và biểu mẫu** của lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**, bài học này tập trung vào cách phân biệt rõ **đang lưu**, **đã lưu**, **lưu thất bại** trên màn hình chỉnh sửa. Ta sẽ thiết kế trạng thái với ViewModel và StateFlow, xây dựng phản hồi bằng các thành phần Material 3, lưu ghi chú trong Room, rồi tách trạng thái lưu cục bộ khỏi đồng bộ nền bằng WorkManager.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả chính xác ý nghĩa của trạng thái **Chưa lưu thay đổi**, **Đang lưu**, **Đã lưu** và **Lưu thất bại**.
2. Chỉ hiển thị **Đã lưu** khi hệ thống lưu trữ đã xác nhận theo hợp đồng của ứng dụng.
3. Mô hình hóa trạng thái lưu bằng `sealed interface` và phát nó qua `StateFlow` của ViewModel.
4. Xây dựng biểu mẫu Compose với `OutlinedTextField`, `Button`, `CircularProgressIndicator`, hỗ trợ lỗi và retry.
5. Giữ dữ liệu người dùng đã nhập sau lỗi và ngăn thao tác lưu lặp không chủ ý.
6. Phân biệt **lưu Room thành công** với **đồng bộ lên máy chủ thành công** khi thiết bị mất mạng.
7. Thiết kế xử lý đóng màn hình, validation, cancellation và lưu chồng các phiên bản chỉnh sửa.
8. Kiểm thử các chuyển trạng thái và đảm bảo phản hồi rõ ràng cho người dùng, kể cả với công cụ hỗ trợ tiếp cận.

## 2. Xác định “lưu” là gì trước khi thiết kế thông báo

Từ **lưu** có thể chỉ nhiều mức cam kết khác nhau:

| Mốc | Hệ thống đã làm gì? | Có thể nói gì với người dùng? |
|---|---|---|
| Người học bấm **Lưu** | UI đã nhận sự kiện | “Đang lưu...” nếu công việc thực sự bắt đầu |
| ViewModel đã gọi repository | Đã gửi yêu cầu trong ứng dụng | Chưa được khẳng định “Đã lưu” |
| Giao dịch Room hoàn tất thành công | Dữ liệu đã được ghi cục bộ theo hợp đồng lưu trữ | **“Đã lưu trên thiết bị”** |
| WorkManager đã được lên lịch | Đã có yêu cầu thực hiện đồng bộ nền | **“Chờ đồng bộ”** nếu dữ liệu đã được ghi cục bộ và đánh dấu chờ |
| Máy chủ đã xác nhận bản ghi | Đã được backend chấp nhận theo hợp đồng API | **“Đã đồng bộ”** |
| Yêu cầu gặp lỗi | Chưa đạt mốc xác nhận mong muốn | Báo lỗi đúng giai đoạn và cho biết cách tiếp tục |

Trong bài này, **nút Lưu ghi dữ liệu vào Room trước**. Vì thế trạng thái **Đã lưu** của biểu mẫu có nghĩa **“đã lưu trên thiết bị”**. Trạng thái đồng bộ với máy chủ được hiển thị riêng. Đây là cách tổ chức phù hợp với ứng dụng học tập có khả năng hoạt động khi mất mạng.

Nếu sản phẩm có yêu cầu “chỉ hoàn thành khi máy chủ xác nhận”, hợp đồng nghiệp vụ sẽ khác và nội dung nút/trạng thái phải thể hiện rõ. Không dùng nhãn **Đã lưu** mơ hồ để che sự khác biệt giữa hai mốc.

## 3. Mô hình trạng thái cần có trên màn chỉnh sửa

Một màn hình sửa ghi chú cần phân biệt tối thiểu những trường hợp:

| Trạng thái | Ý nghĩa | Nút Lưu | Phản hồi |
|---|---|---|---|
| **Chưa có thay đổi** | Nội dung đang hiển thị khớp dữ liệu đã tải | Thường vô hiệu hóa | Không cần thông báo nổi bật |
| **Có thay đổi chưa lưu** | Người dùng sửa nội dung nhưng chưa bắt đầu lưu | Cho phép, nếu hợp lệ | “Có thay đổi chưa lưu” |
| **Đang lưu** | Thao tác ghi đang thực hiện | Ngăn gửi lặp | Spinner và “Đang lưu...” |
| **Đã lưu** | Thao tác lưu đã được xác nhận | Vô hiệu hóa cho đến khi có sửa mới | “Đã lưu trên thiết bị” |
| **Lưu thất bại** | Thao tác lưu không đạt hợp đồng thành công | Cho phép thử lại | Lỗi cụ thể, giữ dữ liệu đang nhập |

**Chưa có thay đổi** và **có thay đổi chưa lưu** có thể dùng chung một loại trạng thái `Editing` cùng cờ `hasUnsavedChanges`. Còn các pha lưu chính `Editing`, `Saving`, `Saved` và `Failed` nên loại trừ nhau trong một thời điểm.

Không tạo ba Boolean độc lập `isSaving`, `isSaved`, `isFailed` nếu mã có thể tạo ra trạng thái `true / true / true`. Một sealed type mô tả rõ hơn lựa chọn hợp lệ.

### 3.1. Sơ đồ chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> Saving: Nhấn Lưu, dữ liệu hợp lệ
    Editing --> Editing: Nhập/chỉnh sửa hoặc lỗi validation
    Saving --> Saved: Room xác nhận lưu thành công
    Saving --> Failed: Lưu gặp lỗi
    Failed --> Editing: Người dùng sửa tiếp
    Failed --> Saving: Nhấn Thử lại
    Saved --> Editing: Có sửa đổi mới
    Saved --> [*]: Rời màn hình hợp lệ
~~~

Sơ đồ này mô tả phương án **khóa chỉnh sửa trong lúc đang lưu** để đơn giản hóa quan hệ giữa nội dung và kết quả. Sản phẩm có thể cho người dùng tiếp tục gõ khi lưu nền, nhưng khi đó cần quản lý các **phiên bản bản nháp**; mục 11 trình bày cách làm.

Một điều kiện quan trọng: **validation thất bại không phải lưu vào Room thất bại**. Ví dụ tiêu đề trống được phát hiện trước khi gọi repository; ô nhập cần hiển thị lỗi để người học sửa, thay vì hiển thị một thông báo chung rằng lưu trữ hỏng.

## 4. Chọn thông điệp Material 3 phù hợp

Material 3 cung cấp nhiều thành phần; mỗi loại phù hợp một mức phản hồi:

| Thành phần | Dùng cho | Tránh lạm dụng |
|---|---|---|
| `OutlinedTextField` với `isError` và `supportingText` | Lỗi validation gắn với một trường cụ thể | Đưa lỗi của tiêu đề thành snackbar vô danh |
| `Button` + spinner nhỏ | Thao tác đang chờ hoàn tất | Hiển thị spinner vô hạn khi không có công việc |
| Dòng trạng thái cạnh nút | “Có thay đổi”, “Đang lưu”, “Đã lưu” | Chỉ dùng màu hoặc icon không có chữ |
| `Snackbar` | Phản hồi ngắn và bổ sung, ví dụ “Đã lưu”, “Lưu không thành công” | Là cách **duy nhất** báo lỗi nghiêm trọng rồi tự biến mất |
| `AlertDialog` | Quyết định có khả năng mất dữ liệu, ví dụ rời màn hình khi chưa lưu | Hỏi xác nhận cho mọi lần lưu thành công |
| `LinearProgressIndicator` / `CircularProgressIndicator` | Công việc đang thực hiện, chưa biết hoặc có tiến độ | Giả lập phần trăm khi hệ thống không đo được |
| Trạng thái `enabled` của nút | Ngăn thao tác trùng khi lưu | Để nút bị vô hiệu hóa mà không giải thích lý do |

Một thiết kế dễ hiểu: khi người học nhấn **Lưu**, nút chuyển sang đang xử lý, dòng trạng thái hiện **Đang lưu trên thiết bị...**; khi Room hoàn thành, dòng trạng thái chuyển **Đã lưu trên thiết bị**. Nếu lỗi, hiện **Không lưu được. Thay đổi vẫn còn trên màn hình.** cùng nút **Thử lại** hoặc nút **Lưu** cho phép thử lại.

**Không dùng màu sắc làm tín hiệu duy nhất.** Màu đỏ/xanh có thể hỗ trợ nhận biết nhưng cần chữ, icon có mô tả và trạng thái hỗ trợ tiếp cận phù hợp.

## 5. Mô hình dữ liệu và trạng thái bằng Kotlin

Giả sử mỗi ghi chú thuộc một bài học và có ID ổn định:

~~~kotlin
data class NoteDraft(
    val noteId: Long,
    val title: String,
    val body: String
)
~~~

Một kiểu sealed giữ **pha lưu cục bộ**:

~~~kotlin
sealed interface SaveStatus {
    object Editing : SaveStatus
    object Saving : SaveStatus
    object Saved : SaveStatus

    data class Failed(
        val reason: SaveFailure
    ) : SaveStatus
}

enum class SaveFailure {
    STORAGE,
    UNKNOWN
}
~~~

`SaveStatus.Saved` chỉ có ý nghĩa nếu bản nháp tương ứng đã được repository xác nhận lưu. Không tự chuyển sang `Saved` ở callback click. `Failed` mang một mã lỗi ổn định thay vì chứa trực tiếp exception hoặc stack trace để UI quyết định văn bản an toàn.

Trạng thái toàn màn hình:

~~~kotlin
data class NoteEditorUiState(
    val draft: NoteDraft,
    val hasUnsavedChanges: Boolean = false,
    val saveStatus: SaveStatus = SaveStatus.Editing,
    val titleError: String? = null
)
~~~

Phần nhập liệu và pha lưu phục vụ hai mục đích:

- `draft` và `hasUnsavedChanges` nói **đang chỉnh sửa nội dung gì** và có cần lưu tiếp không.
- `saveStatus` nói **lần lưu đang ở pha nào**.
- `titleError` biểu diễn lỗi validation ngay tại trường nhập, không trộn với lỗi ghi Room.

Ở hệ thống nhiều ngôn ngữ, nên thay chuỗi lỗi nhập liệu bằng mã thông báo hoặc `UiText` để Compose dùng `stringResource()`; ví dụ trên dùng `String?` cho dễ tập trung vào luồng lưu.

## 6. Tầng repository xác nhận kết quả lưu

ViewModel nên gọi một hàm có **hợp đồng rõ ràng**: khi hàm `saveLocally()` trả về bình thường, thao tác ghi cục bộ đã hoàn tất; nếu không lưu được, hàm ném lỗi hoặc trả về kết quả thất bại có kiểu.

~~~kotlin
interface NoteEditorRepository {
    suspend fun saveLocally(draft: NoteDraft)
}
~~~

Một ví dụ với Room:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val noteId: Long,
    val title: String,
    val body: String,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query("SELECT * FROM notes WHERE noteId = :id")
    suspend fun findById(id: Long): NoteEntity?
}

class RoomNoteEditorRepository(
    private val dao: NoteDao
) : NoteEditorRepository {

    override suspend fun saveLocally(draft: NoteDraft) {
        dao.upsert(
            NoteEntity(
                noteId = draft.noteId,
                title = draft.title,
                body = draft.body,
                pendingSync = true
            )
        )
    }
}
~~~

Đây là ví dụ giản lược, giả định `NoteEntity` đã được thêm vào `RoomDatabase`, đã có migration thích hợp và `noteId` là khóa duy nhất toàn bảng. Với ứng dụng nhiều tài khoản, cần thêm chủ sở hữu và ràng buộc quyền truy cập/khóa sao cho dữ liệu không bị ghi nhầm giữa các tài khoản.

**Thời điểm xác nhận:** sau khi lời gọi suspend DAO `upsert()` hoàn thành bình thường, repository có thể trả về thành công cho thao tác ghi cục bộ. Nếu nghiệp vụ cần ghi cả ghi chú và một bản ghi outbox để đồng bộ, hãy thực hiện các thay đổi có liên quan **trong cùng transaction Room**, không ghi nửa chừng rồi báo thành công.

Room suspend DAO đã sử dụng cơ chế thực thi bất đồng bộ của Room; không cần máy móc bọc mọi DAO vào `withContext(Dispatchers.IO)`. Nếu repository gọi một API file/database đồng bộ khác có thể chặn main thread, hãy chuyển phần blocking sang dispatcher thích hợp.

### 6.1. Khi nào không được đánh dấu “Đã lưu”?

Không chuyển sang `Saved` khi:

- Người học vừa nhấn nút nhưng DAO chưa hoàn thành.
- Chỉ mới gọi `viewModelScope.launch`.
- WorkManager được enqueue nhưng dữ liệu chưa ghi an toàn vào Room.
- API máy chủ chỉ trả “đã nhận yêu cầu”, chưa xác nhận kết quả theo hợp đồng.
- Một nhánh `catch` đã xử lý lỗi mà không có bằng chứng ghi thành công.
- Nội dung người dùng đang nhìn thấy **đã khác** snapshot thực sự vừa được lưu.

Mốc “đã lưu” phải phản ánh kết quả, không phản ánh dự đoán UI.

## 7. ViewModel quản lý các chuyển trạng thái

Dưới đây là cách triển khai **lưu theo yêu cầu (explicit save)**: người dùng có thể sửa khi đang ở `Editing`, nhấn lưu, rồi tạm khóa các trường trong lúc thao tác lưu thực hiện. Cách này giảm các trường hợp kết quả cũ ghi đè trạng thái mới.

Giả định `initialDraft` là bản ghi đã được nạp từ Room trước khi tạo state của ví dụ. Với chức năng **tạo mới**, có thể khởi tạo `hasUnsavedChanges = true` theo yêu cầu nghiệp vụ.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NoteEditorRepository,
    initialDraft: NoteDraft
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        NoteEditorUiState(draft = initialDraft)
    )

    val uiState: StateFlow<NoteEditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChange(value: String) {
        _uiState.update { state ->
            if (state.saveStatus == SaveStatus.Saving) {
                state
            } else {
                state.copy(
                    draft = state.draft.copy(title = value),
                    hasUnsavedChanges = true,
                    saveStatus = SaveStatus.Editing,
                    titleError = null
                )
            }
        }
    }

    fun onBodyChange(value: String) {
        _uiState.update { state ->
            if (state.saveStatus == SaveStatus.Saving) {
                state
            } else {
                state.copy(
                    draft = state.draft.copy(body = value),
                    hasUnsavedChanges = true,
                    saveStatus = SaveStatus.Editing
                )
            }
        }
    }

    fun save() {
        val snapshot = _uiState.value

        if (snapshot.saveStatus == SaveStatus.Saving) return
        if (!snapshot.hasUnsavedChanges) return

        if (snapshot.draft.title.isBlank()) {
            _uiState.update {
                it.copy(titleError = "Cần nhập tiêu đề ghi chú")
            }
            return
        }

        _uiState.update {
            it.copy(
                saveStatus = SaveStatus.Saving,
                titleError = null
            )
        }

        viewModelScope.launch {
            try {
                repository.saveLocally(snapshot.draft)

                _uiState.update {
                    it.copy(
                        saveStatus = SaveStatus.Saved,
                        hasUnsavedChanges = false
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        saveStatus = SaveStatus.Failed(
                            SaveFailure.UNKNOWN
                        ),
                        hasUnsavedChanges = true
                    )
                }
            }
        }
    }
}
~~~

Ví dụ giả định **chỉ ViewModel này** có quyền thay đổi nội dung bản nháp của phiên đang lưu; nhánh thay đổi input đã được khóa khi `Saving`, còn các thao tác ghi khác trên cùng bản ghi nếu có phải được điều phối riêng. `save()` chuyển sang `Saving` **trước khi** khởi chạy coroutine nên hai cú bấm liên tiếp không dễ tạo hai lần lưu giống nhau.

Trong dự án thực, cần bổ sung cơ chế tạo ViewModel/DI, phân loại lỗi lưu trữ chính xác hơn, xử lý loading ban đầu và chính sách điều hướng. Phần `catch (Exception)` chỉ chuyển lỗi bất ngờ sang mã lỗi an toàn; tầng kỹ thuật vẫn nên ghi log có chọn lọc, tránh log nội dung ghi chú nhạy cảm.

### 7.1. Vì sao không dùng một Boolean `isLoading`?

`isLoading` không cho biết ứng dụng đang **tải bản nháp ban đầu** hay **lưu nội dung người học vừa sửa**. Đây là hai tác vụ với cách phản hồi và khả năng hủy khác nhau.

Nếu màn hình phải tải ghi chú từ Room khi mở, có thể tạo một trạng thái tải riêng ở cấp màn hình:

~~~kotlin
sealed interface EditorScreenState {
    object InitialLoading : EditorScreenState

    data class Ready(
        val editor: NoteEditorUiState
    ) : EditorScreenState

    object LoadFailed : EditorScreenState
}
~~~

`InitialLoading` phản ánh việc nạp bản ghi để bắt đầu chỉnh sửa; `Ready.editor.saveStatus` phản ánh việc lưu **sau khi đã có biểu mẫu**. Đây là một **phương án mở rộng**, không phải phần bắt buộc phải thêm vào ví dụ ViewModel đã dùng `NoteEditorUiState` trực tiếp.

### 7.2. Vì sao không nuốt `CancellationException`?

Khi người dùng rời màn hình và ViewModel bị hủy, coroutine của lần lưu có thể bị cancel. Cần để cancellation lan truyền thay vì bắt như một lỗi lưu trữ thông thường. Tuy nhiên thao tác Room có thể hoàn tất hoặc không hoàn tất gần thời điểm hủy; từ phía UI đang mất vòng đời, **không nên suy đoán chắc chắn bản ghi đã lưu** chỉ dựa trên việc coroutine bị hủy.

Nếu ứng dụng có yêu cầu đảm bảo lưu quan trọng trước khi cho phép rời màn hình, cần chính sách điều hướng rõ và/hoặc cơ chế lưu dữ liệu bền vững độc lập với màn hình.

## 8. Xây dựng biểu mẫu Material 3 bằng Compose

Một màn hình có thể nhận toàn bộ `NoteEditorUiState` cùng các callback để dễ xem trước và kiểm thử:

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorScreen(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    val saving = state.saveStatus == SaveStatus.Saving

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.draft.title,
            onValueChange = onTitleChange,
            enabled = !saving,
            label = { Text("Tiêu đề") },
            isError = state.titleError != null,
            supportingText = {
                state.titleError?.let { Text(it) }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.draft.body,
            onValueChange = onBodyChange,
            enabled = !saving,
            label = { Text("Nội dung ghi chú") },
            minLines = 4,
            modifier = Modifier.fillMaxWidth()
        )

        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = onSave,
                enabled = state.hasUnsavedChanges && !saving
            ) {
                Text("Lưu")
            }

            if (saving) {
                CircularProgressIndicator(
                    modifier = Modifier.size(20.dp),
                    strokeWidth = 2.dp
                )
            }
        }

        SaveStatusMessage(
            status = state.saveStatus,
            hasUnsavedChanges = state.hasUnsavedChanges
        )
    }
}

@Composable
fun SaveStatusMessage(
    status: SaveStatus,
    hasUnsavedChanges: Boolean
) {
    val message = when (status) {
        SaveStatus.Editing ->
            if (hasUnsavedChanges) {
                "Có thay đổi chưa lưu"
            } else {
                "Chưa có thay đổi"
            }

        SaveStatus.Saving ->
            "Đang lưu trên thiết bị..."

        SaveStatus.Saved ->
            "Đã lưu trên thiết bị"

        is SaveStatus.Failed ->
            "Lưu thất bại. Bạn có thể thử lại."
    }

    Text(message)
}
~~~

Đoạn mã này minh họa **màn hình thuần trạng thái** và cố ý lược bớt theme, cuộn/IME, xử lý bàn phím, accessibility nâng cao và cách trình bày lỗi theo ngôn ngữ. Những chuỗi hiển thị nên chuyển sang `strings.xml` trong ứng dụng thật.

Từ góc nhìn người học:

- Nhập/chỉnh sửa → dòng trạng thái **Có thay đổi chưa lưu**.
- Nhấn Lưu → ô nhập tạm khóa, nút Lưu vô hiệu hóa, spinner và **Đang lưu trên thiết bị...**.
- Room lưu thành công → spinner biến mất, **Đã lưu trên thiết bị**.
- Lỗi ghi → dữ liệu trong `draft` vẫn tồn tại trong trạng thái của màn hình, hiện **Lưu thất bại** và có thể nhấn Lưu lần nữa.

**Giới hạn của cơ chế giữ draft:** dữ liệu còn trên màn hình sau lỗi không đồng nghĩa đã tồn tại bền vững qua force-stop hoặc mất điện. Bản nháp quan trọng phải được lưu theo một cơ chế bền vững riêng.

### 8.1. Nối ViewModel với Compose

~~~kotlin
@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorScreen(
        state = state,
        onTitleChange = viewModel::onTitleChange,
        onBodyChange = viewModel::onBodyChange,
        onSave = viewModel::save
    )
}
~~~

`collectAsStateWithLifecycle()` nằm trong AndroidX lifecycle-compose và cần các import tương ứng. ViewModel được cung cấp bởi hệ thống tạo ViewModel/DI của ứng dụng, không được tạo mới tự phát trong mỗi recomposition.

Nhờ luồng dữ liệu một chiều, Compose chỉ hiển thị `state` và phát sự kiện; ViewModel kiểm tra validation, cập nhật pha lưu, gọi repository và xử lý lỗi. Giao diện không tự gọi Room trong thân Composable.

## 9. Chọn thời điểm và hình thức báo thành công

**Trạng thái thành công nên tồn tại đủ lâu để người dùng nhận biết**, nhưng không phải lúc nào cũng cần mở hộp thoại.

Một lựa chọn phù hợp cho màn sửa:

- Giữ dòng **Đã lưu trên thiết bị** gần nút Lưu.
- Có thể hiển thị Snackbar ngắn “Đã lưu” khi thao tác quan trọng hoàn thành.
- Không chặn thao tác với AlertDialog chỉ để thông báo thành công.
- Nếu sản phẩm điều hướng về danh sách sau lưu, có thể điều hướng **sau khi** đã xác nhận dữ liệu cục bộ; bảo đảm người dùng thấy phản hồi đúng khi quay về màn trước.

### 9.1. Tránh Snackbar bị phát lại

Không viết:

~~~kotlin
@Composable
fun WrongSnackbar(state: NoteEditorUiState) {
    if (state.saveStatus == SaveStatus.Saved) {
        // Sai nếu trực tiếp gọi side effect trong composition:
        // snackbarHostState.showSnackbar("Đã lưu")
    }
}
~~~

Vì Composable có thể recomposition nhiều lần. Ngoài ra `showSnackbar()` là hàm suspend, không thể gọi trực tiếp trong thân Composable như một lệnh thuần.

Có thể dùng sự kiện một lần được phát từ ViewModel, hoặc xử lý trạng thái đã lưu với khóa sự kiện/lần lưu phù hợp trong `LaunchedEffect`. Khi cần Snackbar có thể xuất hiện một lần trong lifecycle, phải cân nhắc trường hợp màn hình quay lại foreground, Activity được tạo lại và cách xử lý đã hiện sự kiện.

Không cần một cơ chế sự kiện phức tạp nếu dòng trạng thái tồn tại là đủ. Đối với lỗi ghi dữ liệu, thông báo nội tuyến có giá trị vì người dùng vẫn nhìn thấy và biết cần làm gì sau khi Snackbar biến mất.

### 9.2. Hành vi khi người dùng sửa tiếp sau khi đã lưu

Sau trạng thái `Saved`, một thay đổi mới phải chuyển về `Editing`. Không được để dòng **Đã lưu trên thiết bị** tiếp tục xuất hiện như thể nội dung mới vừa gõ đã được ghi.

Ví dụ:

~~~text
09:00:00  Ghi chú đang hiển thị, chưa có thay đổi.
09:00:05  Người học sửa tiêu đề -> Có thay đổi chưa lưu.
09:00:07  Nhấn Lưu -> Đang lưu trên thiết bị...
09:00:08  Room xác nhận -> Đã lưu trên thiết bị.
09:00:11  Người học thêm một câu -> Có thay đổi chưa lưu.
~~~

Chuỗi thời gian chỉ minh họa quá trình; không phải SLA hoặc cam kết thời gian hoàn thành cho thao tác lưu.

## 10. Validation: lỗi nhập liệu không phải lỗi lưu trữ

Một biểu mẫu có thể cần tiêu đề không rỗng, nội dung không quá dài hoặc ngày hợp lệ. Nên kiểm tra các ràng buộc **trước khi** bắt đầu lưu và hiển thị lỗi tại trường liên quan.

Ví dụ:

~~~kotlin
fun validateTitle(title: String): String? =
    when {
        title.isBlank() ->
            "Cần nhập tiêu đề ghi chú"

        title.length > 100 ->
            "Tiêu đề không vượt quá 100 ký tự"

        else -> null
    }
~~~

Giới hạn 100 ký tự ở trên là **giả định sản phẩm cho bài học**. Dự án thực cần thống nhất validation giữa UI, repository và backend, đặc biệt với giới hạn theo byte/Unicode và các ngôn ngữ khác nhau.

Nếu `validateTitle()` trả lỗi:

1. Không gọi repository.
2. Hiển thị `isError = true` trên ô tiêu đề và `supportingText` giải thích.
3. Giữ nguyên nội dung người học đã nhập.
4. Khi người học sửa lỗi, cập nhật thông báo validation phù hợp.
5. Không tự gán `SaveStatus.Failed` vì chưa có thao tác lưu trữ nào thất bại.

Đừng xóa toàn bộ form khi validation sai. Không tự sửa dữ liệu theo cách bất ngờ (ví dụ xóa dấu, cắt nội dung) nếu chưa có quy tắc sản phẩm rõ ràng.

### 10.1. Validation phía máy chủ khác validation cục bộ

Nếu ứng dụng đồng bộ ghi chú lên máy chủ, backend có thể từ chối bản ghi theo quy tắc mà client chưa biết. Khi **lưu Room** đã hoàn tất nhưng **server từ chối đồng bộ**, màn hình có thể hiển thị:

> Đã lưu trên thiết bị. Không thể đồng bộ vì tiêu đề không hợp lệ trên máy chủ; hãy sửa để gửi lại.

Đó là trạng thái **đã lưu cục bộ + đồng bộ bị từ chối**, không phải **Room lưu thất bại**. Tách hai loại trạng thái giúp người dùng hiểu dữ liệu vẫn còn an toàn trên thiết bị.

## 11. Nếu cho phép sửa trong lúc đang lưu: quản lý phiên bản bản nháp

Khóa ô nhập lúc lưu là phương án đơn giản, nhưng một ứng dụng có tự động lưu hoặc thao tác lưu kéo dài có thể muốn cho người dùng tiếp tục gõ. Khi đó có thể xảy ra tình huống:

1. Người dùng đang sửa **bản nháp phiên bản 5** và nhấn Lưu.
2. Repository bắt đầu ghi snapshot phiên bản 5.
3. Người dùng nhập thêm ký tự, bản nháp trở thành **phiên bản 6**.
4. Repository trả về: phiên bản 5 đã lưu.
5. Nếu UI hiện “Đã lưu” cho phiên bản 6, thông báo sai.

Một cách xử lý là gán mã phiên bản cho bản nháp:

~~~kotlin
data class RevisionedDraft(
    val value: NoteDraft,
    val revision: Long,
    val persistedRevision: Long
)
~~~

Khi người dùng sửa, `revision` tăng. Một lần lưu bắt đầu với một snapshot và ghi nhận `requestedRevision`. Khi repository xác nhận:

~~~kotlin
fun savedStatusFor(
    currentRevision: Long,
    requestedRevision: Long
): SaveStatus =
    if (currentRevision == requestedRevision) {
        SaveStatus.Saved
    } else {
        SaveStatus.Editing
    }
~~~

Ví dụ chỉ minh họa **quyết định trạng thái sau khi lưu**; triển khai hoàn chỉnh còn phải quản lý các yêu cầu đồng thời, xử lý lỗi, thứ tự ghi và `persistedRevision`.

Một chiến lược an toàn:

- Chỉ có **một lần lưu thực sự** đang ghi cùng bản ghi tại một thời điểm, hoặc dùng điều kiện phiên bản/transaction để chặn kết quả cũ ghi đè kết quả mới.
- Mỗi lần lưu sử dụng **snapshot bất biến** của bản nháp.
- Khi phiên bản đã lưu xong khác phiên bản hiện đang hiển thị, vẫn thông báo **Có thay đổi chưa lưu**.
- Nếu tính năng tự lưu, đặt lịch lưu lại bản mới theo debounce hoặc hàng đợi công việc có kiểm soát.
- Không mặc định một thao tác lưu cũ hoàn tất sau sẽ chứa nội dung mới hơn.

Trên màn sửa đơn giản của bài này, khóa trường nhập trong `Saving` giúp tránh phần lớn những phức tạp trên. Nếu sản phẩm yêu cầu tiếp tục gõ liên tục, phải thiết kế theo phiên bản và kiểm thử tranh chấp.

## 12. Khi lưu thất bại: bảo toàn dữ liệu và hướng khắc phục

Một lỗi lưu có thể đến từ nhiều nguyên nhân:

- Lỗi ghi cơ sở dữ liệu hoặc thiếu dung lượng lưu trữ.
- Bản ghi không còn tồn tại, bị thay đổi bởi phiên khác hoặc vi phạm ràng buộc.
- Lỗi quyền truy cập tệp nếu dữ liệu nằm ngoài Room.
- Lỗi logic bất ngờ trong repository.
- Với luồng cần xác nhận server: lỗi mạng, timeout hoặc server từ chối.

Cần **phân loại đủ để UI đưa ra hành động đúng**. Không hiển thị raw exception, đường dẫn lưu trữ nội bộ, SQL hoặc nội dung riêng tư ra màn hình.

| Loại lỗi | Phản hồi gợi ý | Hành động |
|---|---|---|
| Validation cục bộ | Lỗi tại `TextField` | Sửa trường có lỗi |
| Lỗi lưu Room tạm thời | “Không lưu được trên thiết bị” | Thử lại, kiểm tra dung lượng nếu phù hợp |
| Bản ghi bị xóa/xung đột | “Ghi chú đã thay đổi ở nơi khác” | Tải lại, hợp nhất hoặc lưu bản sao theo quy tắc |
| Mất mạng sau khi Room đã lưu | “Đã lưu trên thiết bị, chờ đồng bộ” | Tiếp tục ngoại tuyến |
| Máy chủ từ chối đồng bộ | “Đã lưu cục bộ, chưa đồng bộ” | Chỉnh sửa/xác minh lại rồi gửi lại |

**Khi lỗi, không xóa `draft`.** Người học vừa nhập một ghi chú dài; nội dung này có giá trị hơn trạng thái phản hồi của nút. Nếu lưu chưa thành công, giữ bản nháp trong UI và cung cấp đường thử lại hoặc sao chép nội dung nếu sản phẩm cần.

Một lưu ý thực tế: có một số tình huống hệ thống **không biết chắc thao tác đã hoàn tất hay chưa**, như timeout sau khi gửi mạng. Khi đó cần tra cứu trạng thái hoặc dùng idempotency key/revision từ backend để xác minh; không tự kết luận chắc chắn “đã thất bại và không có dữ liệu nào được lưu”.

### 12.1. Nút Thử lại nên làm gì?

Thử lại phải dùng **bản nháp hiện tại**, sau khi kiểm tra validation và ràng buộc trạng thái. Không nên sử dụng một snapshot cũ nếu người dùng đã sửa lỗi sau thất bại.

Trong ví dụ ViewModel, `onTitleChange()` và `onBodyChange()` chuyển từ `Failed` về `Editing`. Nút Lưu tiếp tục bật vì `hasUnsavedChanges = true`, nên người dùng có thể thử lại mà không phải nhập lại dữ liệu.

Nếu lỗi đến từ thao tác đồng bộ API và retry có thể tạo bản ghi trùng, tầng backend/repository phải hỗ trợ idempotency; việc vô hiệu hóa nút trong UI chưa đủ để chống gửi trùng ở tầng mạng.

## 13. Lưu cục bộ và đồng bộ từ xa là hai quá trình độc lập

Đối với ứng dụng học tập cần hoạt động ngoại tuyến, **trạng thái lưu biểu mẫu** và **trạng thái đồng bộ** nên được mô hình hóa riêng.

~~~kotlin
sealed interface SyncStatus {
    object Pending : SyncStatus
    object Syncing : SyncStatus
    object Synced : SyncStatus

    data class Failed(
        val retryable: Boolean
    ) : SyncStatus
}
~~~

Một ghi chú có thể đồng thời:

- `SaveStatus.Saved`: dữ liệu đã được ghi trong Room.
- `SyncStatus.Pending`: dữ liệu đang chờ gửi khi có mạng.

Đây không phải hai trạng thái mâu thuẫn. Chúng mô tả **hai cam kết khác nhau**.

~~~mermaid
flowchart TD
    A["Người dùng sửa ghi chú"] --> B["SaveStatus.Editing"]
    B --> C["Nhấn Lưu"]
    C --> D["SaveStatus.Saving"]
    D --> E{"Room ghi thành công?"}
    E -- "Không" --> F["SaveStatus.Failed: giữ bản nháp"]
    E -- "Có" --> G["SaveStatus.Saved: đã lưu trên thiết bị"]
    G --> H["SyncStatus.Pending: chờ đồng bộ"]
    H --> I["WorkManager gửi lên máy chủ"]
    I --> J{"Server xác nhận?"}
    J -- "Có" --> K["SyncStatus.Synced"]
    J -- "Lỗi tạm thời" --> L["SyncStatus.Failed / Retry"]
    L --> I
~~~

### 13.1. Gắn cờ chờ đồng bộ trong cùng giao dịch lưu

Trong ví dụ `NoteEntity`, `pendingSync = true` được đặt ngay khi Room ghi bản nháp. Nếu ứng dụng dùng một bảng outbox riêng, bản ghi ghi chú và bản ghi outbox cần được ghi **nguyên tử** khi chúng là một đơn vị nghiệp vụ.

Sau khi Room xác nhận, repository/điều phối có thể lên lịch đồng bộ bằng WorkManager với ràng buộc có mạng:

~~~kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setConstraints(constraints)
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "sync-pending-notes",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Đây là ví dụ lên lịch; cần các import WorkManager, định nghĩa `SyncNotesWorker` và chiến lược đồng bộ cụ thể. `CONNECTED` là điều kiện hệ thống báo có mạng, **không bảo đảm** máy chủ đang truy cập được.

Với `ExistingWorkPolicy.KEEP`, yêu cầu mới có thể bị bỏ qua nếu một công việc cùng tên đang chờ/chạy. Worker phải có chiến lược **quét hết dữ liệu pending** hoặc ứng dụng phải bảo đảm những thay đổi phát sinh trong lúc Worker chạy sẽ được lên lịch xử lý sau, tránh bỏ sót bản ghi.

Đừng đánh dấu `SyncStatus.Synced` chỉ vì `enqueueUniqueWork()` trả về. Trạng thái đồng bộ chỉ hoàn tất khi server thực sự xác nhận và repository cập nhật thông tin đồng bộ trong Room.

### 13.2. Hiển thị hai lớp trạng thái trên giao diện

Nếu bản nháp đã lưu Room nhưng chưa có mạng, màn sửa có thể hiển thị:

~~~text
Đã lưu trên thiết bị
Đang chờ đồng bộ với tài khoản của bạn
~~~

Khi WorkManager gửi thành công:

~~~text
Đã lưu trên thiết bị
Đã đồng bộ
~~~

Nếu mạng lỗi:

~~~text
Đã lưu trên thiết bị
Chưa đồng bộ. Ứng dụng sẽ thử lại khi đủ điều kiện.
~~~

Các nhãn cần phản ánh chính sách retry thực tế. Nếu Worker đã thất bại vĩnh viễn và **không có kế hoạch thử lại**, không nói chắc chắn “sẽ tự thử lại”.

### 13.3. Room là nguồn sự thật cho trạng thái dữ liệu

Nếu Worker cập nhật `pendingSync` từ `true` sang `false` sau khi server xác nhận, DAO `Flow` quan sát ghi chú có thể phát bản ghi mới. ViewModel kết hợp dữ liệu Room với trạng thái form, Compose hiển thị thay đổi, không cần Worker gọi trực tiếp Composable.

Điều này tách vòng đời màn hình khỏi đồng bộ nền và phù hợp với cách WorkManager có thể chạy khi màn hình đã đóng.

## 14. Điều hướng khi có thay đổi chưa lưu

Người học có thể bấm nút quay lại khi đang sửa hoặc khi vẫn đang lưu. Đây là tình huống dễ gây mất dữ liệu nếu không có quy tắc rõ ràng.

Một cách xử lý:

| Tình huống | Hành vi gợi ý |
|---|---|
| Không có thay đổi chưa lưu | Cho rời màn hình |
| Đã lưu thành công bản nháp hiện tại | Cho rời màn hình |
| Có thay đổi chưa lưu | Hỏi **Hủy thay đổi** hay **Tiếp tục chỉnh sửa**; có thể đề xuất **Lưu** |
| Đang lưu | Không tuyên bố đã lưu; đợi kết quả hoặc cung cấp hành vi rời màn hình có giải thích |
| Lưu thất bại | Giữ bản nháp; gợi ý thử lại hoặc lưu bản nháp bền vững theo chính sách |
| Đã lưu Room, còn chờ đồng bộ | Có thể rời nếu nghiệp vụ chấp nhận offline-first; WorkManager tiếp tục đồng bộ nền |

Android hỗ trợ xử lý hành vi Back trong Compose bằng `BackHandler` và tích hợp điều hướng với Navigation Compose. Tuy nhiên **không được chặn Back vô thời hạn**; người dùng phải có một quyết định hợp lệ và rõ ràng.

Nếu cần hộp thoại:

- **Ở lại chỉnh sửa**: đóng hộp thoại, giữ dữ liệu.
- **Lưu và rời**: khởi động lưu, chỉ điều hướng sau khi mốc cam kết mong muốn đã thành công.
- **Bỏ thay đổi**: loại bỏ chỉnh sửa chưa lưu sau xác nhận rõ ràng.

Đừng dùng nhãn **Thoát** mơ hồ nếu hành động sẽ làm mất bản nháp.

### 14.1. `rememberSaveable` có đủ cho bản nháp không?

`rememberSaveable` có thể giữ chuỗi ngắn của form qua thay đổi cấu hình và một số trường hợp Activity được khôi phục từ saved instance state. Nó **không phải kho lưu bền vững cho nội dung quan trọng**, không bảo đảm giữ sau mọi cách kết thúc ứng dụng và có giới hạn dung lượng.

Với ghi chú dài, hãy lưu bản nháp định kỳ vào Room hoặc nơi lưu bền vững theo chính sách sản phẩm. Từ khóa, tab đang chọn, con trỏ hoặc thông số UI nhỏ có thể nằm trong `rememberSaveable` hoặc `SavedStateHandle`. Khi ViewModel sở hữu form state, tránh hai bản sao dữ liệu nhập cạnh tranh giữa Compose và ViewModel.

## 15. Một chiều dữ liệu và tác dụng của StateFlow

Với kiến trúc Android thông dụng, luồng đi qua các tầng:

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant C as Compose
    participant V as ViewModel
    participant R as Repository
    participant D as Room
    U->>C: Sửa tiêu đề và nhấn Lưu
    C->>V: onTitleChange / save
    V-->>C: StateFlow = Saving
    V->>R: saveLocally(snapshot)
    R->>D: DAO upsert
    D-->>R: Ghi thành công
    R-->>V: Hoàn tất
    V-->>C: StateFlow = Saved
    C-->>U: Đã lưu trên thiết bị
~~~

Khi có lỗi, nhánh phản hồi được chuyển thành `Failed`. Compose vẽ trạng thái dựa trên `uiState` hiện tại. Nhờ vậy:

- Logic lưu không nằm trong Composable và không chạy lại do recomposition.
- ViewModel quản lý validation, trạng thái và lần gọi repository.
- Repository chịu trách nhiệm mốc cam kết thực tế của ghi Room.
- Các màn hình có thể được kiểm thử với trạng thái giả lập mà không phải truy cập database.
- Khi có nhiều màn hình cần cùng dữ liệu, Room/Flow cung cấp nguồn sự thật bền vững.

Không nên dùng `LaunchedEffect(Unit)` để tự lưu chỉ vì Composable xuất hiện; hiệu ứng có vòng đời riêng và sẽ chạy lại trong một số tình huống tạo lại composition nếu không kiểm soát điều kiện. Một hành động Lưu rõ ràng nên được phát từ sự kiện người dùng hoặc chính sách autosave được thiết kế riêng.

## 16. Xử lý lỗi, bảo mật và khả năng truy cập

### 16.1. Không để người dùng đoán trạng thái

Một spinner tự xuất hiện rồi biến mất mà không có thông điệp có thể gây khó hiểu. Khi đang lưu, nên có chữ **Đang lưu...**; khi hoàn thành, có chữ **Đã lưu trên thiết bị**; khi lỗi, có chữ **Lưu thất bại** và thao tác khôi phục rõ ràng.

Không dựa riêng vào icon dấu tích hoặc màu xanh. Cũng không thay đổi nhãn quá nhanh khiến người dùng khó đọc; với autosave, nên hạn chế nhấp nháy trạng thái khi mỗi ký tự gây ra một lần lưu mới.

### 16.2. Hỗ trợ TalkBack và nội dung được đọc

Material 3 TextField đã cung cấp nhiều ngữ nghĩa tương tác, nhưng cần nhãn có ý nghĩa và vùng hiển thị lỗi dễ tiếp cận:

~~~kotlin
OutlinedTextField(
    value = title,
    onValueChange = onTitleChanged,
    label = { Text("Tiêu đề ghi chú") },
    isError = titleError != null,
    supportingText = {
        titleError?.let { Text(it) }
    }
)
~~~

Với thông điệp trạng thái lưu, có thể đặt semantics cho vùng trạng thái:

~~~kotlin
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

Text(
    text = saveMessage,
    modifier = Modifier.semantics {
        liveRegion = LiveRegionMode.Polite
    }
)
~~~

`saveMessage` là chuỗi được tạo từ trạng thái ở ViewModel/Composable. `LiveRegionMode.Polite` gợi ý công cụ hỗ trợ đọc cập nhật mà không cắt ngang thông báo quan trọng; cần thử thật với TalkBack vì hành vi phụ thuộc phiên bản và môi trường hỗ trợ tiếp cận.

Không phát thông báo trạng thái cho mỗi ký tự nếu nó khiến screen reader liên tục đọc. Khi đổi sang `Saving`, `Saved`, `Failed`, thông điệp rõ ràng quan trọng hơn animation cầu kỳ.

### 16.3. Giữ riêng thông tin kỹ thuật và thông tin người dùng

Exception có thể chứa đường dẫn tệp, câu SQL hoặc dữ liệu nhạy cảm. Tầng UI nên chỉ nhận mã lỗi và văn bản an toàn. Log kỹ thuật phải cân nhắc dữ liệu riêng tư; không ghi thẳng nội dung ghi chú, token đăng nhập hoặc payload cá nhân vào log phát hành.

Nếu ghi chú có chủ sở hữu, xác minh đúng tài khoản trước khi tải/lưu. Trạng thái **Đã lưu** chỉ có ý nghĩa cho đúng bản ghi và đúng chủ thể; không được nhầm bản ghi do thay tài khoản hoặc chuyển tab.

## 17. Những lỗi triển khai thường gặp

### 17.1. Đánh dấu đã lưu ngay sau click

~~~kotlin
fun onSaveClicked() {
    uiState.value = uiState.value.copy(
        saveStatus = SaveStatus.Saved
    )
    viewModelScope.launch {
        repository.saveLocally(uiState.value.draft)
    }
}
~~~

Đây là **ví dụ sai**: lời gọi repository chưa hoàn tất mà UI đã cam kết dữ liệu được lưu. Nếu DAO lỗi, người học đã nhận tín hiệu sai. Hãy chuyển sang `Saving` trước, rồi chỉ sang `Saved` sau khi lời gọi hoàn thành thành công.

### 17.2. Gộp lưu Room và đồng bộ server thành một Boolean

Một `isSaved` không nói rõ lưu ở đâu. Khi offline, người học không biết nội dung đã được ghi trên máy hay vẫn chỉ nằm trong ô nhập. Tách `SaveStatus` cho Room với `SyncStatus` cho backend.

### 17.3. Reset form sau khi lỗi

Nếu catch lỗi rồi xóa tiêu đề và nội dung, người dùng phải nhập lại. Hãy bảo toàn bản nháp ở tầng UI và cung cấp retry. Nếu dữ liệu quan trọng, lưu nháp bền vững thay vì dựa vào bộ nhớ.

### 17.4. Cho phép nhiều lần lưu đè lên nhau

Hai request đồng thời có thể hoàn tất ngược thứ tự. Kết quả cũ có thể ghi đè dữ liệu mới hoặc UI báo sai revision. Vô hiệu hóa nút khi đang lưu cho màn đơn giản; với autosave và chỉnh sửa liên tục, dùng snapshot/version cùng quy tắc điều phối.

### 17.5. Bắt mọi lỗi và trả về thành công

Không viết một hàm repository `try/catch` rồi lặng lẽ bỏ exception mà vẫn trả thành công. Khi không đạt mốc cam kết, hãy trả thất bại hoặc ném lỗi để ViewModel phản hồi đúng. Cũng cần để `CancellationException` lan truyền.

### 17.6. Coi lưu chậm là tiến độ có phần trăm

Nếu Room không có API cung cấp phần trăm hoàn thành phù hợp, dùng progress indicator vô định. Không hiện “90%” giả chỉ để tạo cảm giác nhanh hơn.

### 17.7. Hiện Snackbar thành công liên tục khi recomposition

Compose có thể vẽ lại nhiều lần. Không phát side effect ngay trong thân Composable theo một điều kiện state không đổi. Dùng cơ chế effect một lần, hoặc dòng trạng thái cố định.

### 17.8. Không xét Back và thay đổi cấu hình

Khi người học rời màn hình đang lưu, `viewModelScope` có thể bị hủy theo vòng đời. Nếu sản phẩm yêu cầu bảo đảm lưu trước khi rời, phải thiết kế chính sách điều hướng; `rememberSaveable` không đảm bảo thay cho Room.

### 17.9. Thiết kế thông báo lỗi chung chung

Thông báo “Có lỗi” không nói người học có mất dữ liệu hay được thử lại không. Nên dùng lời rõ: “Không lưu được trên thiết bị. Nội dung bạn nhập vẫn còn trên màn hình. Hãy thử lại.” Kết hợp với xử lý dữ liệu để thông điệp đó luôn đúng.

## 18. Kiểm thử chuyển trạng thái và tính toàn vẹn dữ liệu

Không chỉ kiểm tra screenshot có spinner hoặc dòng “Đã lưu”. Cần xác minh **mỗi trạng thái gắn với kết quả thật của repository**.

### 18.1. Ma trận kiểm thử

| Trường hợp | Hành động | Kết quả mong đợi |
|---|---|---|
| Mở bản ghi chưa thay đổi | Vào màn sửa, chưa nhập gì | Nút Lưu không cần bật; không tuyên bố có dữ liệu mới được lưu |
| Sửa tiêu đề hợp lệ | Nhập ký tự mới | `Editing` và `hasUnsavedChanges = true` |
| Nhấn Lưu | Fake repository đang tạm dừng | `Saving`, ngăn gửi lặp và spinner xuất hiện |
| Room hoàn tất | Fake repository trả thành công | `Saved`, dirty false; chỉ sau đó mới hiện “Đã lưu” |
| Room thất bại | Fake repository ném lỗi | `Failed`; dữ liệu nhập giữ nguyên và có thể retry |
| Thiếu tiêu đề | Xóa tiêu đề rồi nhấn Lưu | Lỗi validation tại trường, repository không được gọi |
| Nhấn Lưu hai lần rất nhanh | Hai callback liên tiếp | Chỉ một thao tác lưu đang chạy |
| Thử lại sau thất bại | Fake repository lần hai thành công | Từ `Failed` sang `Saving` rồi `Saved` |
| Sửa tiếp sau thành công | Thêm chữ vào nội dung | Quay về `Editing`, không còn hiện “Đã lưu” cho bản mới |
| Mất mạng | Room vẫn lưu thành công | `Saved` cục bộ; sync Pending/Failed riêng |
| Quay lại khi còn dirty | Nhấn Back | Hỏi xác nhận theo quy tắc; không âm thầm làm mất bản nháp |
| Đồng bộ WorkManager | Worker cập nhật `pendingSync` sau server ack | UI đổi trạng thái đồng bộ, không làm sai trạng thái lưu cục bộ |

### 18.2. Kiểm thử ViewModel bằng repository giả

Có thể thiết kế fake dùng `CompletableDeferred<Unit>` để giữ thao tác save ở trạng thái pending:

~~~kotlin
class FakeNoteEditorRepository : NoteEditorRepository {
    val completion = CompletableDeferred<Unit>()
    var callCount = 0
        private set

    var lastDraft: NoteDraft? = null
        private set

    override suspend fun saveLocally(draft: NoteDraft) {
        callCount++
        lastDraft = draft
        completion.await()
    }
}
~~~

Một ca kiểm thử ý tưởng:

~~~kotlin
@Test
fun savingCompletesOnlyAfterRepositoryConfirms() = runTest {
    val repository = FakeNoteEditorRepository()

    val viewModel = NoteEditorViewModel(
        repository = repository,
        initialDraft = NoteDraft(
            noteId = 1L,
            title = "Ghi chú ban đầu",
            body = "Nội dung"
        )
    )

    viewModel.onTitleChange("Ghi chú đã sửa")
    viewModel.save()
    runCurrent()

    assertEquals(
        SaveStatus.Saving,
        viewModel.uiState.value.saveStatus
    )

    repository.completion.complete(Unit)
    runCurrent()

    assertEquals(
        SaveStatus.Saved,
        viewModel.uiState.value.saveStatus
    )
}
~~~

Ví dụ này giả định các import JUnit và `kotlinx-coroutines-test` đã được thêm. Vì `viewModelScope` sử dụng Main dispatcher, môi trường unit test cần thiết lập `Dispatchers.Main` bằng test dispatcher phù hợp (thường qua một JUnit rule) để `runCurrent()` điều khiển lịch chạy. `runTest` đơn độc không tự thay Main dispatcher của mọi ViewModel trong mọi cấu hình dự án.

Test trên không mô phỏng được độ trễ ổ đĩa thật; nó kiểm chứng **hợp đồng trạng thái**: chỉ sau khi repository xác nhận thì UI mới chuyển sang `Saved`.

### 18.3. Test lỗi mà không mất draft

Với fake trả lỗi:

~~~kotlin
repository.completion.completeExceptionally(
    IllegalStateException("Giả lập lỗi ghi")
)
~~~

Sau khi coroutine xử lý, cần kiểm tra:

- `saveStatus` là `SaveStatus.Failed`.
- `draft.title` và `draft.body` vẫn đúng nội dung người học nhập.
- `hasUnsavedChanges = true`.
- Nút Lưu/Thử lại có thể sử dụng sau khi lỗi.
- Việc nhấn lại dùng đúng bản nháp mới nhất.

Tuy nhiên fake `CompletableDeferred` ở trên chỉ hỗ trợ **một lần hoàn tất**; để kiểm thử retry cần fake có thể nhận nhiều lần gọi với các kết quả định trước, không tái sử dụng deferred đã hoàn thành như thể đó là một lần lưu mới.

### 18.4. Kiểm thử giao diện và khả năng tiếp cận

Trong Compose UI test:

- Đặt trạng thái `Saving` để xác nhận nút Lưu bị vô hiệu hóa và có thông điệp đang lưu.
- Đặt trạng thái `Saved` để xác nhận có thông điệp xác nhận.
- Đặt `Failed` để kiểm tra thông báo lỗi và việc người dùng có thể thử lại.
- Thử `titleError` để xác nhận `TextField` thể hiện lỗi đúng.
- Kiểm tra màn hình với font scale lớn, độ tương phản của theme sáng/tối và TalkBack.

Đối với ứng dụng học tập thật, cần kiểm thử thêm thay đổi cấu hình, đa cửa sổ, máy có bộ nhớ hạn chế và tiến trình bị hệ thống hủy. State lưu bền vững ở Room phải tồn tại độc lập với trạng thái của một Composable.

## 19. Bài thực hành: màn sửa ghi chú học tập

**Bối cảnh.** Một ứng dụng Android bằng Kotlin và Jetpack Compose cho phép người học sửa tiêu đề và nội dung ghi chú. Ghi chú được lưu trong Room; WorkManager đồng bộ khi có mạng. Người học có thể gặp lỗi lưu trữ hoặc mất mạng ngay sau khi nhấn Lưu. Mỗi thao tác sửa phải giữ được nội dung người học nhập và thông báo trung thực.

**Yêu cầu:**

1. Định nghĩa `SaveStatus` với bốn nhánh `Editing`, `Saving`, `Saved` và `Failed`. Giải thích vì sao các nhánh loại trừ nhau.
2. Tạo `NoteEditorUiState` chứa `NoteDraft`, trạng thái lưu, cờ có thay đổi và lỗi validation.
3. Viết ViewModel có sự kiện `onTitleChange()`, `onBodyChange()`, `save()`; sau khi bấm Lưu, UI phải chuyển sang `Saving`, chỉ chuyển sang `Saved` nếu repository xác nhận.
4. Tạo Composable Material 3 với hai ô nhập, nút Lưu, spinner, dòng trạng thái và thông báo validation.
5. Quy định hành vi khi Room ném lỗi: dữ liệu form còn không, người dùng có thể thử lại thế nào?
6. Thiết kế riêng `SyncStatus` với ít nhất `Pending`, `Syncing`, `Synced`, `Failed`. Giải thích cách UI mô tả **Room đã lưu nhưng mạng đã mất**.
7. Đề xuất hành vi khi nhấn Back trong lúc còn thay đổi chưa lưu và lúc thao tác lưu đang thực hiện.
8. Nêu ít nhất sáu ca kiểm thử, gồm bấm Lưu hai lần, Room lỗi, retry thành công và mất mạng khi đồng bộ.

### Gợi ý tự đối chiếu

Một cách mô hình hóa:

~~~kotlin
sealed interface SaveStatus {
    object Editing : SaveStatus
    object Saving : SaveStatus
    object Saved : SaveStatus
    data class Failed(val reason: String) : SaveStatus
}
~~~

Luồng cơ bản:

~~~text
Chỉnh sửa nội dung
    -> Editing (hasUnsavedChanges = true)
Nhấn Lưu
    -> Validation
    -> Saving (khóa gửi lặp)
Repository/Room trả thành công
    -> Saved (hasUnsavedChanges = false)
Repository/Room trả lỗi
    -> Failed (giữ nguyên draft, cho phép retry)
Sau Saved, người học sửa tiếp
    -> Editing (hasUnsavedChanges = true)
~~~

Nếu Room đã hoàn thành nhưng server chưa đồng bộ, biểu mẫu vẫn được phép hiển thị **Đã lưu trên thiết bị** kèm **Chờ đồng bộ**. Nếu server lỗi tạm thời, WorkManager xử lý retry theo chính sách; không được làm mất dữ liệu Room.

### Câu hỏi mở rộng

Sản phẩm yêu cầu người dùng vẫn gõ được trong lúc đang lưu. Hãy mô tả cách gán **revision** cho mỗi bản nháp, chụp **snapshot** ở thời điểm gửi và so sánh phiên bản sau khi repository trả kết quả. Vì sao kết quả **lưu phiên bản 5 thành công** không cho phép UI báo **phiên bản 6 đã lưu**? Nếu hai request có thể hoàn tất ngược thứ tự, repository và cơ sở dữ liệu cần điều kiện gì để ngăn bản cũ ghi đè bản mới?

## 20. Checklist trước khi phát hành

- [ ] Tôi xác định rõ **“Đã lưu”** nghĩa là lưu ở Room hay đã đồng bộ với server.
- [ ] UI chỉ chuyển sang `Saved` khi nhận xác nhận theo hợp đồng lưu thực tế.
- [ ] `Saving` có thông điệp và tiến trình rõ ràng; không cho gửi lặp không kiểm soát.
- [ ] Lỗi validation được hiển thị tại trường nhập, không giả làm lỗi ghi database.
- [ ] Lưu thất bại **không xóa** nội dung người học vừa nhập.
- [ ] Người dùng có thể thử lại với dữ liệu hiện tại và biết thao tác tiếp theo.
- [ ] Nếu đang lưu mà được gõ tiếp, mã có cơ chế snapshot/revision chống kết quả cũ.
- [ ] Lưu cục bộ và đồng bộ từ xa có trạng thái riêng; WorkManager không đánh dấu thành công khi chưa có server ack.
- [ ] Thay đổi quan trọng được lưu bền vững; không dựa vào saved instance state như database.
- [ ] Hành vi Back, điều hướng, đóng Activity và cancellation đã được quyết định rõ.
- [ ] Giao diện có hỗ trợ accessibility, font scale, theme và thông báo không chỉ bằng màu.
- [ ] Unit test xác nhận **chuyển trạng thái**, lỗi, retry và giới hạn yêu cầu đồng thời.
- [ ] Đã kiểm tra trên thiết bị/emulator về độ phản hồi, mạng mất kết nối và phục hồi dữ liệu.

## 21. Tài liệu tham khảo

- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state, recomposition và mô hình UI một chiều.
- [Android Developers — Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3): các thành phần và theme Material 3.
- [Android Developers — Text fields in Compose](https://developer.android.com/develop/ui/compose/text/user-input): biểu mẫu nhập liệu và cách quản lý dữ liệu TextField.
- [Android Developers — Snackbar](https://developer.android.com/develop/ui/compose/components/snackbar): phản hồi ngắn trong Material Compose.
- [Android Developers — Dialogs](https://developer.android.com/develop/ui/compose/components/dialog): hộp thoại xác nhận khi người dùng có nguy cơ mất dữ liệu.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý state và vòng đời màn hình.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): luồng trạng thái bất đồng bộ.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu cục bộ, DAO suspend và quan sát dữ liệu.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền, ràng buộc và retry.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, nhãn và hỗ trợ công cụ đọc màn hình.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): kiểm thử thành phần Compose.

**Ghi nhớ:** trên màn sửa, thông báo **Đang lưu**, **Đã lưu** và **Lưu thất bại** phải xuất phát từ trạng thái thực tế của thao tác ghi dữ liệu. Đánh dấu **Đã lưu trên thiết bị** khi Room đã hoàn tất, tách riêng trạng thái **Chờ đồng bộ/Đã đồng bộ**, giữ bản nháp khi lỗi và chỉ cho người dùng rời màn hình theo quy tắc không gây mất dữ liệu ngoài ý muốn. Một biểu mẫu Material 3 rõ ràng giúp người học tin vào phản hồi vì phản hồi đó đúng với kết quả hệ thống.
