# Nhận hành động người dùng và cập nhật trạng thái có thể kiểm tra

Trong ứng dụng Android bằng **Kotlin và Jetpack Compose**, người học mở một ghi chú, sửa tiêu đề, nhập nội dung rồi nhấn **Lưu**. Màn hình cần phản hồi đúng: hiển thị ký tự vừa nhập, phát hiện tiêu đề trống, vô hiệu nút Lưu khi tác vụ đang chạy, báo lỗi khi ghi thất bại và hiển thị bản mới sau khi Room đã cập nhật.

Nếu logic này nằm rải rác trong `TextField`, `onClick`, `LaunchedEffect` và các biến `remember`, hành vi rất khó kiểm tra. Một cách có hệ thống hơn là tổ chức **hành động người dùng → ViewModel → trạng thái UI bất biến → Compose**, đồng thời để **Repository/Room** đảm nhiệm dữ liệu bền vững.

Bài học thuộc chương **ViewModel và UI state** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, nơi ứng dụng dùng **Kotlin, Jetpack Compose, ViewModel, StateFlow, Room và WorkManager**, được kiểm thử trên thiết bị trước khi phát hành qua Google Play. Trọng tâm là thiết kế một **hợp đồng hành động – trạng thái** để có thể trả lời bằng test: *khi người dùng thực hiện X ở trạng thái Y, ứng dụng phải hiển thị trạng thái Z và gọi đúng nghiệp vụ nào?*

## 1. Luồng dữ liệu một chiều của một màn hình

**Unidirectional Data Flow (UDF)** phân tách hai hướng:

- **Trạng thái đi xuống:** Repository phát dữ liệu, ViewModel biến dữ liệu thành `UiState`, Composable đọc và render.
- **Hành động đi lên:** người dùng nhấn, gõ hoặc chọn trên Composable; callback gửi một **action** tới ViewModel, nơi quyết định cập nhật state hoặc gọi data layer.

~~~mermaid
flowchart LR
    A["Người dùng gõ / nhấn Lưu"] --> B["Compose: onValueChange / onClick"]
    B --> C["ViewModel.onAction(action)"]
    C --> D{"Hành động?"}
    D -->|Sửa bản nháp| E["StateFlow: UiState mới"]
    D -->|Lưu| F["Repository: kiểm tra & ghi Room"]
    F --> G["Room Flow: bản ghi mới"]
    G --> C
    F --> H["StateFlow: lưu xong / lỗi"]
    E --> I["Compose collectAsStateWithLifecycle"]
    H --> I
    I --> J["Render màn hình từ state"]
~~~

Các nguyên tắc cần giữ:

1. **Composable không trực tiếp sửa entity của Room** và không tự mở database.
2. **ViewModel không giữ tham chiếu đến Activity, NavController hoặc một Composable cụ thể**; nó nhận các hành động ở dạng dữ liệu/hàm.
3. **Một snapshot `UiState` đủ thông tin để render** kết quả tại thời điểm hiện tại; Composable không phải tự suy đoán trạng thái từ năm biến rời rạc.
4. **Đổi state bằng giá trị mới**, thường dùng immutable `data class` và `copy()`; không sửa mutable collection bên trong object mà `StateFlow` đang giữ.
5. **Ghi dữ liệu là thao tác của Repository**, không phải hệ quả tự động của recomposition.
6. **Không lấy việc phát một thông báo làm bằng chứng ghi thành công**: giao diện chỉ báo “đã lưu” sau khi thao tác data layer được xác nhận phù hợp.

## 2. Phân biệt action, UI state và dữ liệu đã lưu

Một màn sửa ghi chú có ba loại thông tin khác nhau:

| Loại | Ví dụ | Nguồn chịu trách nhiệm |
| --- | --- | --- |
| **Action** – ý định đầu vào | `TitleChanged("Flow")`, `SaveClicked` | Compose chuyển tới ViewModel |
| **UI state** – thông tin đang hiển thị | `Loading`, tiêu đề đang gõ, `isSaving`, lỗi nhập liệu | ViewModel phát qua `StateFlow` |
| **Persisted data** – bản ghi đã lưu | `noteId`, tiêu đề đã commit, `revision`, trạng thái chờ đồng bộ | Repository và Room |

**Action không phải state.** `SaveClicked` là một hành động xảy ra tại thời điểm người dùng chọn Lưu; `isSaving = true` là trạng thái có thể quan sát sau đó. **State không phải dữ liệu bền vững:** giá trị trong ViewModel sẽ mất khi tiến trình kết thúc, trừ khi thông tin cần thiết được lưu qua `SavedStateHandle` hoặc kho bền vững tương ứng.

Ví dụ thay vì đặt nhiều callback không liên quan:

~~~kotlin
onTitleChange(text)
onContentChange(text)
onSaveClick()
onDismissError()
~~~

ta có thể định nghĩa **một tập hành động** rõ ràng cho màn hình:

~~~kotlin
sealed interface NoteEditorAction {
    data class TitleChanged(val value: String) : NoteEditorAction
    data class ContentChanged(val value: String) : NoteEditorAction
    data object SaveClicked : NoteEditorAction
    data object DismissNotice : NoteEditorAction
}
~~~

Kiểu `sealed interface` giúp xử lý `when(action)` tường minh và được trình biên dịch hỗ trợ kiểm tra các nhánh khi tập action thay đổi. Đây là **một lựa chọn tổ chức**, không phải Android bắt buộc mọi màn hình phải dùng MVI hoặc sealed action. Với màn cực nhỏ, các hàm ViewModel riêng như `onTitleChanged()` và `save()` cũng tốt miễn hợp đồng vẫn rõ và kiểm thử được.

### Action nên biểu thị ý định, không mang chi tiết hạ tầng

Ưu tiên `SaveClicked` thay cho `InsertIntoNotesTable`; ưu tiên `NoteSelected(noteId)` thay cho `RunSqlQuery`. UI mô tả điều người học muốn làm; data layer quyết định SQL, transaction hoặc việc đồng bộ nền.

## 3. Mô hình hóa trạng thái để không phải đoán màn đang làm gì

Trạng thái màn có thể là một **state machine** với các trường hợp rõ ràng:

~~~kotlin
sealed interface EditorScreenState {
    data object Loading : EditorScreenState
    data object NotFound : EditorScreenState
    data class LoadFailure(val message: String) : EditorScreenState
    data class Editing(val editor: NoteEditorUiState) : EditorScreenState
}

data class NoteEditorUiState(
    val noteId: String,
    val title: String,
    val content: String,

    // Snapshot đã lưu làm mốc so sánh bản nháp.
    val savedTitle: String,
    val savedContent: String,
    val baseRevision: Long,

    val syncPending: Boolean,
    val saving: Boolean = false,
    val titleError: String? = null,
    val notice: String? = null,
    val externalChange: Boolean = false
) {
    val isDirty: Boolean
        get() = title != savedTitle || content != savedContent
}
~~~

Các trường có nhiệm vụ riêng:

- `Loading`: chưa có kết quả truy vấn, **không** phải ghi chú không tồn tại.
- `NotFound`: Repository xác định mã ghi chú không có bản ghi phù hợp.
- `LoadFailure`: dữ liệu chưa đọc được do lỗi, **không** đánh đồng với không tồn tại.
- `Editing`: có một bản ghi để chỉnh sửa; giữ nội dung đang nhập và snapshot đã lưu.
- `isDirty` là **giá trị suy ra** từ sự khác nhau giữa bản nháp và bản đã lưu; không có nguy cơ quên cập nhật một cờ boolean thứ ba.
- `saving` xác định thao tác Save đang chạy; UI có thể vô hiệu hóa nút và trường nhập để tránh hai lần ghi cạnh tranh trong ví dụ này.
- `titleError` là lỗi nhập liệu tại ô tiêu đề; `notice` là thông báo kết quả thao tác.
- `externalChange` cho biết dữ liệu nguồn đã đổi trong lúc có bản nháp. Đây là tín hiệu cần người dùng giải quyết, không phải lệnh tự ghi đè.

### Vì sao cần snapshot savedTitle/savedContent?

Giả sử Room đang có tiêu đề `"Kotlin cơ bản"`. Người học đổi thành `"Flow và StateFlow"`: `title` khác `savedTitle`, vậy `isDirty = true`. Nếu họ xóa hết phần vừa nhập để trở về `"Kotlin cơ bản"`, `isDirty` tự thành `false`. Một cờ được gán đơn thuần `dirty = true` ở mọi lần gõ sẽ không nhận ra việc **hoàn tác về trạng thái ban đầu**.

**Giới hạn:** Đối với tài liệu rất dài, không nhất thiết phải giữ nhiều bản sao nội dung trong memory. Có thể lưu draft riêng hoặc một dấu hiệu thay đổi được quản lý có kiểm soát. Ví dụ ở đây nhắm đến form văn bản ngắn/vừa để diễn giải ý tưởng có thể kiểm thử.

## 4. Đặt hợp đồng Repository trước khi viết ViewModel

ViewModel không nên phụ thuộc trực tiếp vào `NoteDao` hoặc chi tiết SQL. Ta khai báo **hợp đồng dữ liệu** độc lập với Compose:

~~~kotlin
import kotlinx.coroutines.flow.Flow

data class NoteRecord(
    val id: String,
    val title: String,
    val content: String,
    val revision: Long,
    val pendingSync: Boolean
)

sealed interface SaveResult {
    data class Saved(val note: NoteRecord) : SaveResult
    data object Conflict : SaveResult
    data object Missing : SaveResult
}

interface NoteRepository {
    /** Flow phát bản ghi hiện tại; null nếu không tồn tại. */
    fun observeNote(noteId: String): Flow<NoteRecord?>

    /**
     * Ghi khi revision hiện tại khớp expectedRevision.
     * Returned result phản ánh kết quả được xác nhận bởi data layer.
     */
    suspend fun save(
        noteId: String,
        title: String,
        content: String,
        expectedRevision: Long
    ): SaveResult
}
~~~

**Ba kết quả Save** có ý nghĩa nghiệp vụ khác nhau:

- `Saved(note)`: đã cập nhật bản ghi cục bộ thành công; ví dụ trả lại phiên bản mới và trạng thái `pendingSync`. **Không mặc định** đồng nghĩa đã gửi thành công lên server.
- `Conflict`: phiên bản dữ liệu thay đổi kể từ khi màn bắt đầu sửa; không được âm thầm ghi đè nội dung của phiên khác.
- `Missing`: bản ghi không còn tồn tại; hành vi phù hợp có thể là thông báo hoặc quay lại danh sách, không tự tạo một ghi chú trống với ID cũ.

Khi xây dựng data layer bằng Room, cơ chế `UPDATE ... WHERE id = :id AND revision = :expectedRevision` có thể dùng **optimistic locking**: nếu DAO cập nhật 0 hàng, Repository cần xác định là **Missing** hay **Conflict** bằng dữ liệu trong transaction. Nếu có outbox để đồng bộ, ghi bản ghi và outbox trong **cùng Room transaction** để hạn chế mất công việc. Chi tiết Worker không đưa vào ViewModel.

## 5. ViewModel nhận action và phát StateFlow

Dưới đây là ví dụ **nhất quán từ hợp đồng đến trạng thái**. Ta giả định ViewModel được tạo trong phạm vi màn sửa, `SavedStateHandle` có đối số `noteId` hợp lệ và `NoteRepository` được inject bằng factory/Hilt.

### Đọc ghi chú từ Room nhưng không ghi đè bản nháp

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NoteRepository
) : ViewModel() {

    private val noteId: String =
        requireNotNull(savedStateHandle["noteId"]) {
            "Thiếu noteId trong đối số điều hướng"
        }

    private val mutableState =
        MutableStateFlow<EditorScreenState>(EditorScreenState.Loading)

    val uiState: StateFlow<EditorScreenState> =
        mutableState.asStateFlow()

    init {
        require(noteId.isNotBlank()) { "noteId không được rỗng" }
        viewModelScope.launch {
            repository.observeNote(noteId)
                .catch { cause ->
                    if (cause is CancellationException) throw cause
                    mutableState.value = EditorScreenState.LoadFailure(
                        "Không thể tải ghi chú. Hãy thử mở lại."
                    )
                }
                .collect { record ->
                    applyRecord(record)
                }
        }
    }

    private fun stateFromRecord(
        note: NoteRecord,
        notice: String? = null
    ): NoteEditorUiState =
        NoteEditorUiState(
            noteId = note.id,
            title = note.title,
            content = note.content,
            savedTitle = note.title,
            savedContent = note.content,
            baseRevision = note.revision,
            syncPending = note.pendingSync,
            notice = notice
        )

    private fun applyRecord(record: NoteRecord?) {
        if (record == null) {
            mutableState.value = EditorScreenState.NotFound
            return
        }

        mutableState.update { current ->
            val previous = (current as? EditorScreenState.Editing)?.editor

            if (previous != null &&
                (previous.isDirty || previous.saving)
            ) {
                // Người dùng đang sửa: KHÔNG thay draft bằng dữ liệu Room.
                EditorScreenState.Editing(
                    previous.copy(
                        syncPending = record.pendingSync,
                        externalChange =
                            record.revision != previous.baseRevision
                    )
                )
            } else {
                // Không có draft: lấy snapshot đã lưu mới nhất.
                val oldNotice =
                    if (previous != null &&
                        previous.baseRevision == record.revision
                    ) previous.notice else null
                EditorScreenState.Editing(
                    stateFromRecord(record, notice = oldNotice)
                )
            }
        }
    }

    fun onAction(action: NoteEditorAction) {
        when (action) {
            is NoteEditorAction.TitleChanged ->
                editTitle(action.value)

            is NoteEditorAction.ContentChanged ->
                editContent(action.value)

            NoteEditorAction.SaveClicked ->
                save()

            NoteEditorAction.DismissNotice ->
                dismissNotice()
        }
    }

    private fun editTitle(value: String) {
        mutableState.update { current ->
            val editor = (current as? EditorScreenState.Editing)?.editor
                ?: return@update current
            if (editor.saving) return@update current

            EditorScreenState.Editing(
                editor.copy(
                    title = value,
                    titleError = null,
                    notice = null
                )
            )
        }
    }

    private fun editContent(value: String) {
        mutableState.update { current ->
            val editor = (current as? EditorScreenState.Editing)?.editor
                ?: return@update current
            if (editor.saving) return@update current

            EditorScreenState.Editing(
                editor.copy(
                    content = value,
                    notice = null
                )
            )
        }
    }

    private fun dismissNotice() {
        mutableState.update { current ->
            if (current is EditorScreenState.Editing) {
                current.copy(
                    editor = current.editor.copy(notice = null)
                )
            } else {
                current
            }
        }
    }

    private fun save() {
        val current = mutableState.value as? EditorScreenState.Editing
            ?: return
        val draft = current.editor

        // Ngăn thao tác không hợp lệ và nhấn Save lặp lại.
        if (draft.saving || !draft.isDirty) return

        val title = draft.title.trim()
        if (title.isBlank()) {
            mutableState.value = current.copy(
                editor = draft.copy(
                    titleError = "Tiêu đề không được để trống",
                    notice = null
                )
            )
            return
        }

        // Đánh dấu saving đồng bộ TRƯỚC khi launch để chặn 2 lần nhấn.
        mutableState.value = current.copy(
            editor = draft.copy(
                saving = true,
                titleError = null,
                notice = null
            )
        )

        viewModelScope.launch {
            try {
                when (
                    val result = repository.save(
                        noteId = noteId,
                        title = title,
                        content = draft.content,
                        expectedRevision = draft.baseRevision
                    )
                ) {
                    is SaveResult.Saved -> {
                        // Snapshot đã commit từ Repository được ưu tiên.
                        mutableState.value = EditorScreenState.Editing(
                            stateFromRecord(
                                result.note,
                                notice = "Đã lưu trên thiết bị"
                            )
                        )
                    }

                    SaveResult.Conflict -> {
                        mutableState.update { state ->
                            if (state is EditorScreenState.Editing) {
                                state.copy(
                                    editor = state.editor.copy(
                                        saving = false,
                                        externalChange = true,
                                        notice =
                                            "Ghi chú đã được sửa ở nơi khác"
                                    )
                                )
                            } else state
                        }
                    }

                    SaveResult.Missing -> {
                        mutableState.value = EditorScreenState.NotFound
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                mutableState.update { state ->
                    if (state is EditorScreenState.Editing) {
                        state.copy(
                            editor = state.editor.copy(
                                saving = false,
                                notice =
                                    "Lưu thất bại, bản nháp vẫn còn"
                            )
                        )
                    } else state
                }
            }
        }
    }
}
~~~

### Đọc ví dụ theo từng trách nhiệm

- **`observeNote(noteId)`:** cung cấp snapshot ban đầu từ Room và cập nhật khi dữ liệu thay đổi. ViewModel không biết truy vấn SQL nào chạy.
- **`applyRecord`:** nếu người dùng chưa sửa, màn áp dụng bản ghi mới; nếu có draft, giữ input và đánh dấu `externalChange` khi revision khác. Không có thao tác ghi lại dữ liệu chỉ vì Flow phát.
- **`editTitle` và `editContent`:** chỉ tạo **state mới**; không lập tức ghi database ở mỗi ký tự. UI phản hồi ngay trong bộ nhớ.
- **`save`:** chặn không có thay đổi/đang lưu; kiểm tra tiêu đề; gọi `repository.save` một lần cho thao tác hợp lệ. Kết quả `Saved` mới cho phép hiển thị thông báo thành công.
- **`Conflict`:** giữ bản nháp và báo cần giải quyết thay đổi đồng thời, không ghi đè phiên bản mới hơn.
- **`Missing`:** hiển thị trạng thái không tìm thấy. Ứng dụng cần chính sách lấy lại draft nếu người dùng muốn khôi phục bản đã bị xóa.
- **Hủy coroutine:** `CancellationException` được ném lại; không biến việc ViewModel bị hủy thành lỗi lưu giả.

**Một giới hạn có chủ ý của ví dụ:** trong lúc `saving = true`, sự kiện nhập mới bị bỏ qua; UI ở phần tiếp theo cũng tắt các TextField. Nhờ vậy, việc đặt lại state khi `save` trả kết quả không xóa nhầm một draft mới nhập sau khi nút Lưu được nhấn. Ứng dụng muốn cho phép nhập liên tục khi đang lưu cần quản lý **snapshot của lần lưu**, so sánh với nội dung mới và chỉ đánh dấu phần đã commit, không xóa toàn bộ draft vô điều kiện.

**Lưu ý về lịch phát Room:** Sau khi DAO commit, Room có thể phát dữ liệu mới **trước hoặc sau** khi `repository.save` trả về. ViewModel sử dụng thông tin bản ghi trong `SaveResult.Saved` để cập nhật ngay; một lần phát Room sau đó với cùng revision sẽ không đưa giao diện về bản cũ. Trong sản phẩm thực, cần kiểm tra thêm các trường hợp nhiều nguồn cập nhật gần nhau và idempotency của Repository.

## 6. Compose chỉ thu thập trạng thái và chuyển action

Không để Composable gọi `repository.save` trực tiếp hoặc khởi tạo một coroutine lưu trong thân `@Composable`. Màn hình chỉ hiển thị `uiState`, chuyển các thay đổi thành `NoteEditorAction` và giao quyết định xử lý cho ViewModel:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val screen = state) {
        EditorScreenState.Loading -> {
            CircularProgressIndicator()
        }

        EditorScreenState.NotFound -> {
            Text("Không tìm thấy ghi chú")
        }

        is EditorScreenState.LoadFailure -> {
            Text(screen.message)
        }

        is EditorScreenState.Editing -> {
            NoteEditorContent(
                editor = screen.editor,
                onAction = viewModel::onAction
            )
        }
    }
}

@Composable
fun NoteEditorContent(
    editor: NoteEditorUiState,
    onAction: (NoteEditorAction) -> Unit
) {
    Column {
        OutlinedTextField(
            value = editor.title,
            onValueChange = {
                onAction(NoteEditorAction.TitleChanged(it))
            },
            enabled = !editor.saving,
            isError = editor.titleError != null,
            label = { Text("Tiêu đề") },
            supportingText = {
                editor.titleError?.let { Text(it) }
            }
        )

        OutlinedTextField(
            value = editor.content,
            onValueChange = {
                onAction(NoteEditorAction.ContentChanged(it))
            },
            enabled = !editor.saving,
            label = { Text("Nội dung") }
        )

        if (editor.externalChange) {
            Text("Dữ liệu nguồn đã thay đổi. Kiểm tra trước khi lưu.")
        }

        Button(
            onClick = {
                onAction(NoteEditorAction.SaveClicked)
            },
            enabled = editor.isDirty &&
                      !editor.saving &&
                      !editor.externalChange
        ) {
            Text(
                if (editor.saving) "Đang lưu..."
                else "Lưu ghi chú"
            )
        }

        editor.notice?.let { message ->
            Text(message)
        }

        if (editor.syncPending) {
            Text("Đang chờ đồng bộ")
        }
    }
}
~~~

**Lưu ý về mẫu xử lý conflict:** Khi `externalChange = true`, ví dụ tắt nút Lưu để không âm thầm ghi đè. Ứng dụng thực cần bổ sung hành động **tải bản mới, so sánh thay đổi, giữ bản nháp hoặc hợp nhất**, sau đó xác nhận revision mới trước khi cho lưu lại. Không nên chỉ báo conflict rồi khiến người dùng bị kẹt vĩnh viễn.

**`collectAsStateWithLifecycle()`** thuộc `androidx.lifecycle:lifecycle-runtime-compose`, giúp giao diện thu thập `StateFlow` theo vòng đời. Mặc định, Compose ngừng thu thập khi lifecycle thấp hơn mức `STARTED` rồi đăng ký lại khi phù hợp. **Điều đó không xóa bản ghi Room**; ViewModel/Repository có thể đọc trạng thái hiện tại khi màn trở lại.

### Vì sao không cập nhật UI trong `LaunchedEffect` theo mỗi action?

Gõ vào TextField là một sự kiện rõ ràng. `onValueChange` có thể chuyển trực tiếp đến `viewModel.onAction`, không cần lưu `lastAction` thành Compose state rồi dùng `LaunchedEffect(lastAction)` để gọi nghiệp vụ. Cách trung gian đó dễ kích hoạt lại sau recomposition hoặc tạo vòng lặp state.

`LaunchedEffect` hữu ích cho side effect **gắn với vòng đời composition** (ví dụ focus hay thu thập một luồng sự kiện); nó không thay thế callback người dùng và không bảo đảm tác vụ Save tồn tại nếu màn bị gỡ khỏi composition.

## 7. Test hợp đồng hành động – trạng thái bằng fake Repository

Để kiểm tra ViewModel, ta cần nguồn dữ liệu có thể kiểm soát: phát ghi chú ban đầu, giả lập Save thành công, conflict hoặc lỗi mà **không mở Room thật**. `FakeNoteRepository` sau đây cung cấp một bản ghi trong `MutableStateFlow`.

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class FakeNoteRepository(initial: NoteRecord?) : NoteRepository {
    private val record = MutableStateFlow(initial)

    var saveCalls: Int = 0
        private set

    var shouldThrowOnSave: Boolean = false
    var forceConflict: Boolean = false

    override fun observeNote(noteId: String): Flow<NoteRecord?> =
        record.map { note ->
            note?.takeIf { it.id == noteId }
        }

    override suspend fun save(
        noteId: String,
        title: String,
        content: String,
        expectedRevision: Long
    ): SaveResult {
        saveCalls++
        if (shouldThrowOnSave) error("Lỗi ghi giả lập")

        val current = record.value
            ?: return SaveResult.Missing

        if (current.id != noteId) return SaveResult.Missing
        if (forceConflict || current.revision != expectedRevision) {
            return SaveResult.Conflict
        }

        val updated = current.copy(
            title = title,
            content = content,
            revision = current.revision + 1,
            pendingSync = true
        )
        record.value = updated
        return SaveResult.Saved(updated)
    }

    fun simulateExternalUpdate(newRecord: NoteRecord?) {
        record.value = newRecord
    }
}
~~~

Giả lập này đủ cho bài kiểm tra hành vi nhưng **không thay thế Room DAO test**:

- `saveCalls` giúp phát hiện ViewModel gọi Repository bao nhiêu lần.
- `shouldThrowOnSave` mô phỏng lỗi bất ngờ.
- `forceConflict` mô phỏng nghiệp vụ phát hiện xung đột.
- `simulateExternalUpdate` cho test một bản ghi từ nguồn khác phát qua Flow.
- `pendingSync = true` khẳng định **đã lưu cục bộ nhưng còn chờ đồng bộ**, không tuyên bố đã có server xác nhận.

Để test Room thật, cần `RoomDatabase`, DAO và migration test; không suy ra độ đúng SQL từ fake.

## 8. Thiết lập test dispatcher cho viewModelScope

`viewModelScope` mặc định dùng Main dispatcher phù hợp với Android. Trong unit test chạy trên JVM thuần, cần thay `Dispatchers.Main` bằng test dispatcher. Mẫu JUnit4:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    private val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

Trong file Gradle module, dùng `testImplementation` cho `junit:junit` và `org.jetbrains.kotlinx:kotlinx-coroutines-test` với các phiên bản **tương thích dự án**. `StandardTestDispatcher` đặt các công việc vào **TestCoroutineScheduler** để kiểm thử chủ động chạy bằng `runCurrent()` hay `advanceUntilIdle()`.

Lưu ý: `MainDispatcherRule` thiết lập Main *trước* `runTest` bắt đầu. Khi `Dispatchers.Main` là `TestDispatcher`, `runTest` có thể dùng cùng scheduler, giúp các coroutine `viewModelScope` của ViewModel được điều khiển dự đoán được. Đừng tạo thêm dispatcher với scheduler độc lập rồi tự hỏi vì sao coroutine chưa chạy.

## 9. Test 1: nhận action thay đổi tiêu đề và nội dung

Với test sau, ViewModel ban đầu nhận dữ liệu từ fake Repository. Khi có hành động nhập liệu, state thay đổi **ngay** nhưng chưa gọi Save.

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EditorInputTest {

    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun editsUpdateUiStateWithoutWritingRepository() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord(
                id = "note-17",
                title = "Room cơ bản",
                content = "Ghi chú ban đầu",
                revision = 1,
                pendingSync = false
            )
        )
        val viewModel = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )

        advanceUntilIdle() // Cho Flow ban đầu phát vào ViewModel.
        val initial = viewModel.uiState.value as
            EditorScreenState.Editing

        assertEquals("Room cơ bản", initial.editor.title)
        assertFalse(initial.editor.isDirty)

        viewModel.onAction(
            NoteEditorAction.TitleChanged("Room và Flow")
        )
        viewModel.onAction(
            NoteEditorAction.ContentChanged("Nội dung mới")
        )

        val changed = viewModel.uiState.value as
            EditorScreenState.Editing
        assertEquals("Room và Flow", changed.editor.title)
        assertEquals("Nội dung mới", changed.editor.content)
        assertTrue(changed.editor.isDirty)
        assertEquals(0, repository.saveCalls)
    }
}
~~~

**Đây là phép kiểm tra quyết định:** một ký tự người dùng gõ phải được biểu diễn bằng state mới, **chứ không âm thầm ghi Room** nếu chính sách màn là lưu theo nút bấm.

## 10. Test 2: tiêu đề rỗng bị chặn trước data layer

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EditorValidationTest {

    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun blankTitleDoesNotCallSave() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord("note-17", "Có tiêu đề", "Nội dung", 2, false)
        )
        val vm = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )
        advanceUntilIdle()

        vm.onAction(NoteEditorAction.TitleChanged("   "))
        vm.onAction(NoteEditorAction.SaveClicked)

        val state = (vm.uiState.value as
            EditorScreenState.Editing).editor
        assertEquals(
            "Tiêu đề không được để trống",
            state.titleError
        )
        assertFalse(state.saving)
        assertEquals(0, repository.saveCalls)
    }
}
~~~

UI có thể kiểm tra để hỗ trợ người dùng ngay khi gõ, nhưng **data layer vẫn phải bảo vệ quy tắc dữ liệu** vì Repository có thể được gọi từ Worker hoặc màn khác. Test này chỉ xác minh ViewModel *không gửi lệnh Save sai*, không chứng minh Repository đã bảo vệ đủ mọi đường gọi.

## 11. Test 3: lưu thành công cập nhật bản ghi và thông báo

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EditorSaveSuccessTest {

    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun savingChangesUpdatesUiStateOnce() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord("note-17", "Kotlin", "Cũ", 1, false)
        )
        val vm = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )
        advanceUntilIdle()

        vm.onAction(NoteEditorAction.TitleChanged("Kotlin và Flow"))
        vm.onAction(NoteEditorAction.SaveClicked)
        vm.onAction(NoteEditorAction.SaveClicked) // Nhấn lần 2 khi saving.

        val saving = (vm.uiState.value as
            EditorScreenState.Editing).editor
        assertTrue(saving.saving)

        advanceUntilIdle()

        val result = (vm.uiState.value as
            EditorScreenState.Editing).editor

        assertEquals("Kotlin và Flow", result.title)
        assertEquals(2L, result.baseRevision)
        assertFalse(result.saving)
        assertFalse(result.isDirty)
        assertTrue(result.syncPending)
        assertEquals("Đã lưu trên thiết bị", result.notice)
        assertEquals(1, repository.saveCalls)
    }
}
~~~

`saving = true` được đặt **trước** khi coroutine Save chạy nên cú nhấn thứ hai bị chặn. Tuy nhiên, ứng dụng thực vẫn cần **idempotency** tại Repository/server đối với những thao tác có thể được gửi lặp do retry, process recreation hoặc lỗi mạng; UI không thể là hàng rào duy nhất.

## 12. Test 4: khi lỗi hoặc xung đột, không làm mất draft

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EditorFailureTest {

    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun repositoryFailureKeepsUserInput() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord("note-17", "Gốc", "Nội dung", 1, false)
        )
        repository.shouldThrowOnSave = true

        val vm = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )
        advanceUntilIdle()

        vm.onAction(NoteEditorAction.TitleChanged("Bản nháp"))
        vm.onAction(NoteEditorAction.SaveClicked)
        advanceUntilIdle()

        val editor = (vm.uiState.value as
            EditorScreenState.Editing).editor

        assertEquals("Bản nháp", editor.title)
        assertTrue(editor.isDirty)
        assertFalse(editor.saving)
        assertEquals(
            "Lưu thất bại, bản nháp vẫn còn",
            editor.notice
        )
    }

    @Test
    fun conflictReportsExternalChangeAndPreservesDraft() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord("note-17", "Gốc", "Nội dung", 1, false)
        )
        repository.forceConflict = true

        val vm = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )
        advanceUntilIdle()

        vm.onAction(NoteEditorAction.TitleChanged("Bản đang sửa"))
        vm.onAction(NoteEditorAction.SaveClicked)
        advanceUntilIdle()

        val editor = (vm.uiState.value as
            EditorScreenState.Editing).editor
        assertEquals("Bản đang sửa", editor.title)
        assertTrue(editor.externalChange)
        assertFalse(editor.saving)
        assertEquals(1L, editor.baseRevision)
    }
}
~~~

Đây là một **invariant của trải nghiệm**: thao tác lưu lỗi không được âm thầm đưa TextField về dữ liệu cũ và làm mất nội dung vừa nhập. Nếu người dùng đóng ứng dụng sau lỗi, bản nháp vẫn có thể mất nếu chưa được lưu bền vững; mục tiêu **giữ draft trong state khi lỗi** khác với mục tiêu **autosave draft qua process death**.

## 13. Test 5: nguồn Room đổi trong lúc đang sửa

Một phiên khác hoặc Worker có thể cập nhật ghi chú khi màn sửa đang mở. ViewModel không nên ghi đè nội dung đang gõ bằng một lần `Flow` phát mới:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ExternalUpdateTest {

    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun sourceUpdateDoesNotOverwriteDirtyDraft() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord("note-17", "Bản cũ", "Cũ", 1, false)
        )
        val vm = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )
        advanceUntilIdle()

        vm.onAction(NoteEditorAction.TitleChanged("Tôi đang sửa"))
        repository.simulateExternalUpdate(
            NoteRecord("note-17", "Bản từ nơi khác", "Mới", 2, false)
        )
        advanceUntilIdle()

        val editor = (vm.uiState.value as
            EditorScreenState.Editing).editor
        assertEquals("Tôi đang sửa", editor.title)
        assertEquals(1L, editor.baseRevision)
        assertTrue(editor.externalChange)
        assertTrue(editor.isDirty)
    }
}
~~~

**Vì sao không tự động cập nhật `baseRevision` thành 2?** Người dùng bắt đầu sửa từ revision 1. Nếu ViewModel tự nâng baseRevision mà không cho người dùng xem bản mới, lần Save tiếp theo có thể ghi đè revision 2 của phiên khác. Cờ `externalChange` giúp UI yêu cầu người dùng xác nhận hợp nhất hoặc tải lại, còn Repository phải thực thi kiểm soát revision thực sự.

## 14. Kiểm thử chuỗi state, không chỉ kiểm tra state cuối

Các test trước dùng `uiState.value` để kiểm tra kết quả cuối. Khi cần chứng minh trình tự **Loading → Editing → Saving → Editing**, hãy thu thập `StateFlow` bằng test dispatcher thích hợp. Vì `StateFlow` có conflation, không mặc định mọi trạng thái trung gian đều được collector chậm nhận đủ.

Ví dụ kiểm tra trạng thái đơn giản, collector đã được khởi động trước khi phát action:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EditorStateSequenceTest {

    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun uiEmitsEditingAndSavingStates() = runTest {
        val repository = FakeNoteRepository(
            NoteRecord("note-17", "Bản cũ", "Nội dung", 1, false)
        )
        val vm = NoteEditorViewModel(
            SavedStateHandle(mapOf("noteId" to "note-17")),
            repository
        )

        val observed = mutableListOf<EditorScreenState>()
        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
            vm.uiState.collect { observed.add(it) }
        }

        advanceUntilIdle()
        vm.onAction(NoteEditorAction.TitleChanged("Bản mới"))
        vm.onAction(NoteEditorAction.SaveClicked)
        advanceUntilIdle()

        assertTrue(observed.first() is EditorScreenState.Loading)
        assertTrue(
            observed.any {
                it is EditorScreenState.Editing &&
                it.editor.isDirty &&
                !it.editor.saving
            }
        )
        assertTrue(
            observed.any {
                it is EditorScreenState.Editing &&
                it.editor.saving
            }
        )
        assertTrue(
            observed.last() is EditorScreenState.Editing &&
            !(observed.last() as EditorScreenState.Editing).editor.isDirty
        )
    }
}
~~~

Trong mã ví dụ, `UnconfinedTestDispatcher(testScheduler)` giúp test collector nhận nhiều cập nhật đồng bộ theo lịch được kiểm soát. Ở một thiết bị thực, collector có thể bỏ trạng thái rất ngắn như `saving = true` nếu thao tác Save cực nhanh. **UI phải đúng về trạng thái cuối**, không nên phụ thuộc một spinner bắt buộc hiển thị ít nhất một frame cho mọi tác vụ hoàn tất tức thì.

Có thể dùng thư viện Turbine để kiểm tra Flow theo một trình tự rõ ràng trong unit test, nhưng phải hiểu semantics **conflation** và lịch chạy. Bổ sung test kiểm tra sự kiện không có collector, delay, cancellation nếu use case của dự án yêu cầu.

## 15. Các điểm cần quyết định trước khi phát hành

### Đặt câu hỏi “action này có chạy lại an toàn không?”

| Action | Có thể xử lý trong ViewModel? | Rủi ro nếu xử lý lặp |
| --- | --- | --- |
| `TitleChanged("A")` | Có, tạo snapshot UI mới | Thường chỉ gán trạng thái; có thể có chi phí nếu mỗi lần gõ ghi Room/mạng |
| `ContentChanged(text)` | Có, cập nhật draft | Có thể mất nội dung nếu chỉ giữ trong RAM và ứng dụng bị đóng |
| `SaveClicked` | Có, điều phối Repository | Hai lần ghi, xung đột revision hoặc request trùng |
| `DeleteConfirmed(id)` | Có, gọi data layer | Xóa lặp, sai bản ghi hoặc thao tác phá hủy không thể hoàn tác |
| `RefreshRequested` | Có, yêu cầu Repository cập nhật | Tải lặp nhiều lần, quota/chi phí |
| `DismissNotice` | Có, thay state UI | Phải bảo đảm không xóa nhầm thông tin quan trọng chưa được người dùng biết |

**Sự kiện một lần** như chuyển màn, snackbar và hộp thoại không tự nhiên giống state hiển thị. Có thể mô hình hóa thành UI state có xác nhận tiêu thụ, hoặc một luồng event với semantics phù hợp. Nếu dùng `SharedFlow(replay = 0)`, sự kiện phát khi không có collector có thể bị mất; nếu `replay = 1`, sự kiện có thể bị thực hiện lại khi màn thu thập lại. Những kết quả quan trọng như “đã lưu nhưng chưa đồng bộ” cần được phản ánh từ **Room/Repository**, không chỉ bằng snackbar.

### Dữ liệu nào cần qua process death?

| Dữ liệu | Nguồn phù hợp |
| --- | --- |
| `noteId` đang mở | Route + `SavedStateHandle` |
| Tiêu đề/nội dung **đã Save** | Room |
| Draft nhỏ chưa lưu | `SavedStateHandle` hỗ trợ một số tình huống phục hồi |
| Draft dài bắt buộc không được mất | Autosave draft vào Room |
| Đang mở dialog hay cuộn ở đâu | Compose `rememberSaveable` hoặc state UI phù hợp |
| Việc đồng bộ còn chờ | Dữ liệu Room/outbox + WorkManager |

`SavedStateHandle` **không phải bộ nhớ bền vững**, không bảo đảm cứu mọi phím vừa gõ khi người dùng force-stop hoặc ứng dụng mở hoàn toàn mới. Ví dụ ViewModel trước đó **chưa autosave draft**, nên chỉ chứng minh trạng thái đúng khi màn đang hoạt động và lỗi Save không làm mất draft trong RAM. Nếu yêu cầu sản phẩm là “mở ứng dụng ngày mai và tiếp tục sửa từ chỗ dở”, hãy thêm bảng draft/transaction và kiểm thử quy trình khôi phục.

### Trường hợp tác vụ bị hủy trong khi Save

Nếu Activity bị đổi cấu hình, ViewModel scoped đúng thường tiếp tục; nhưng khi ViewModel bị xóa hoặc tiến trình kết thúc, coroutine `viewModelScope` có thể bị hủy. **Không hứa mọi thao tác Save đã bắt đầu sẽ hoàn tất** chỉ vì dùng ViewModel. Hãy thiết kế Repository/DAO với giao dịch bền vững; sau khi quay lại, đọc Room để biết thao tác đã commit chưa. Với việc đồng bộ có thể trì hoãn, dùng outbox/WorkManager và retry, không chỉ một coroutine trên màn hình.

## 16. Ma trận kiểm thử hành động – trạng thái

| Đầu vào/trạng thái ban đầu | Action | Kỳ vọng ở ViewModel | Kỳ vọng ở data layer |
| --- | --- | --- | --- |
| `Loading` | `TitleChanged("A")` | Không crash; bỏ qua hoặc chờ theo quy tắc | Không ghi |
| `Editing`, chưa sửa | `TitleChanged("B")` | Giá trị UI thành B, `isDirty = true` | Không ghi |
| `Editing`, sửa rồi hoàn tác | `TitleChanged(savedTitle)` | `isDirty = false` | Không ghi |
| `Editing`, tiêu đề toàn khoảng trắng | `SaveClicked` | Hiện lỗi nhập liệu; `saving = false` | Không gọi Save |
| `Editing`, có sửa hợp lệ | `SaveClicked` | `saving = true`; vô hiệu nút | Gọi Save một lần |
| `Saving` | `SaveClicked` thêm lần nữa | Không khởi tạo thao tác thứ hai | Không tăng số lần Save |
| `Saving` | Data layer trả `Saved` | Hiển thị “Đã lưu trên thiết bị”, hết dirty | Room đã commit, pending sync tùy kết quả |
| `Saving` | Data layer ném lỗi | Giữ draft, báo thất bại | Không tuyên bố thành công |
| `Saving` | Data layer trả `Conflict` | Giữ draft, đánh dấu externalChange | Không ghi đè bản mới |
| `Editing`, draft đang nhập | Room phát revision mới | Không ghi đè ô nhập | Repository phát bản mới |
| `Editing`, không có draft | Room phát bản mới | Áp dụng bản mới lên UI | Không phát sinh thao tác Save |
| `Editing` | Room phát `null` | NotFound hoặc luồng khôi phục phù hợp | Không tự tạo ghi chú |
| `Editing` có notice | `DismissNotice` | Xóa notice, giữ nội dung | Không gọi Repository |
| Màn bị tạo lại | Khôi phục `noteId` | Truy vấn lại và dựng state | Room cung cấp bản đã lưu |
| Màn ra nền, không có mạng | Đã Save vào Room | Thể hiện pending sync khi quay lại | Worker đọc outbox, không cần UI đang collect |

**Dấu hiệu một test có giá trị:** nó kiểm tra **hợp đồng đầu vào và đầu ra**, không chỉ test private function được gọi. Ví dụ test `SaveClicked` nên kiểm cả số lần Repository được gọi, snapshot người dùng không mất và kết quả được render có ý nghĩa, thay vì chỉ assert “nút có thể nhấn”.

## 17. Bài thực hành: mô hình hóa màn sửa ghi chú học tập

**Dữ liệu giả định ban đầu trong Room:**

| Trường | Giá trị |
| --- | --- |
| `id` | `note-17` |
| `title` | `Flow cơ bản` |
| `content` | `Quan sát dữ liệu từ Room.` |
| `revision` | `4` |
| `pendingSync` | `false` |

Yêu cầu của màn sửa:

1. Gõ tiêu đề mới **“Flow và ViewModel”** phải cập nhật ngay TextField, chưa ghi Room.
2. Nếu xóa hết tiêu đề và nhấn Lưu, hiển thị **“Tiêu đề không được để trống”**; Repository không bị gọi.
3. Nếu lưu hợp lệ và DAO commit, màn báo **“Đã lưu trên thiết bị”**, tăng revision theo quy tắc data layer, và nếu chưa có mạng thì `pendingSync = true`.
4. Nhấn Lưu hai lần liên tiếp trong lúc đang lưu chỉ tạo **một** lời gọi Repository trong phạm vi state màn.
5. Nếu một phiên khác cập nhật ghi chú từ revision `4` thành `5` trong lúc người học còn draft dựa revision `4`, ViewModel không được ghi đè bản nháp hoặc tự nâng expectedRevision. Màn phải báo xung đột.
6. Chuyển màn hoặc xoay thiết bị không được làm mất bản **đã commit** trong Room. Muốn chắc chắn không mất **bản nháp chưa lưu** khi ứng dụng khởi chạy mới thì cần cơ chế lưu draft riêng.

**Nhiệm vụ:**

- Viết `NoteEditorAction` gồm action nhập tiêu đề, nhập nội dung, Save và đóng thông báo.
- Định nghĩa `UiState` cho Loading, NotFound, Editing và LoadFailure; chỉ rõ dữ liệu suy ra nào không cần lưu thành biến mutable riêng.
- Vẽ luồng `SaveClicked → ViewModel → Repository → Room → StateFlow → Compose`.
- Viết tối thiểu **năm test**: nhập liệu chưa ghi, validation, Save thành công, nhấn lặp, giữ draft khi conflict.
- Giải thích nơi nào kiểm tra bất biến “tiêu đề không rỗng”; nơi nào quyết định thông điệp hiển thị.
- Nêu cách WorkManager biết ghi chú nào phải đồng bộ mà không cần Composable vẫn đang mở.

### Đáp án/gợi ý tự đối chiếu

- `TitleChanged` và `ContentChanged` chỉ cập nhật snapshot `UiState` mới; `isDirty` được suy ra bằng so sánh draft với nội dung đã lưu.
- `SaveClicked` kiểm tra dữ liệu ở ViewModel **để phản hồi UX** nhưng Repository/data layer **vẫn phải kiểm tra** hợp lệ trước ghi, vì có thể được gọi từ nơi khác.
- Trong lúc Saving, callback Save thêm bị bỏ qua; Repository chỉ được gọi khi trạng thái cho phép.
- `SaveResult.Saved` xác nhận Room đã lưu cục bộ; `pendingSync` phản ánh trạng thái chờ xử lý bằng WorkManager, không đồng nghĩa server đã đồng bộ.
- `SaveResult.Conflict` giữ draft dựa `baseRevision = 4`. Muốn lưu dựa revision 5 cần luồng xác nhận/hợp nhất có chủ đích.
- ViewModel dùng `StateFlow`, test dùng fake Repository và `runTest`; Room DAO test riêng để xác nhận giao dịch và optimistic locking.
- Công việc đồng bộ phải có trạng thái/outbox bền vững trong Room; Worker truy vấn các mục còn chờ, xử lý retry và idempotency.

**Tự mở rộng:** Người học nhấn Save lúc còn mạng, nhưng mất mạng ngay sau khi Room commit và trước khi WorkManager được enqueue. Thiết kế transaction lưu note + outbox để không mất thay đổi; đề xuất cơ chế rà lại outbox còn pending sau khi ứng dụng khởi động lại. Giải thích vì sao không thể chỉ dùng một event `SharedFlow("Saved")` ở ViewModel để làm bảo đảm đồng bộ.

## 18. Tài liệu chính thức

- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UDF, UI state, sự kiện và state holders.
- [Android Developers — UI events](https://developer.android.com/topic/architecture/ui-layer/events): xử lý hành động người dùng trong ViewModel, kết quả vào UI state.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): phạm vi ViewModel và quản lý state theo vòng đời.
- [Android Developers — State holders](https://developer.android.com/topic/architecture/ui-layer/stateholders): thiết kế state holder và giới hạn trách nhiệm UI.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): phát, thu thập và conflation của `StateFlow`.
- [Android Developers — Collect flows in lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines): thu thập có xét đến lifecycle.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): lựa chọn `rememberSaveable`, ViewModel, `SavedStateHandle` và lưu trữ bền vững.
- [Android Developers — Test Kotlin flows](https://developer.android.com/kotlin/flow/test): kiểm tra chuỗi phát bằng `runTest`.
- [Android Developers — Test Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `MainDispatcherRule`, test scheduler và kiểm soát các coroutine.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu bản ghi và cập nhật dữ liệu từ Flow.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room/outbox và xử lý trạng thái offline.

**Điểm cần nhớ:** Một ViewModel có thể kiểm tra tốt khi có **hợp đồng hành động rõ**, **trạng thái UI bất biến đủ để render**, **Repository được inject**, và một đường đi duy nhất từ action đến kết quả. Test phải kiểm cả **điều được phát ra** lẫn **điều không được làm** (không Save khi tiêu đề trống, không ghi lặp, không mất draft khi lỗi). Dữ liệu đã lưu thuộc **Room/Repository**; ViewModel tổ chức hành vi màn, còn **WorkManager** xử lý đồng bộ bền vững khi không có giao diện.

