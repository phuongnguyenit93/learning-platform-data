# Thiết kế luồng dữ liệu một chiều từ thao tác đến trạng thái

> **Học phần:** Kiến trúc ứng dụng  
> **Phạm vi:** Phát triển ứng dụng Android với Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel và Flow/StateFlow, lưu trữ Room, đồng bộ ngoại tuyến với WorkManager, kiểm thử và theo dõi hiệu năng trước khi phát hành. Bài tập trung vào **unidirectional data flow (UDF)**: sự kiện của người dùng đi vào logic điều phối, còn trạng thái mới chảy về UI để dựng lại.

## 1. Bài toán: người dùng nhấn Lưu, điều gì phải xảy ra?

Giả sử ứng dụng quản lý ghi chú cho phép người dùng nhập tiêu đề, nhấn **Lưu**, xem danh sách ghi chú và theo dõi trạng thái đồng bộ. Ứng dụng phải dùng được khi mất mạng.

Một cách triển khai thiếu cấu trúc là để composable vừa sửa danh sách cục bộ, vừa gọi API, vừa ghi Room, vừa hiện Snackbar. Sau vài lần nhấn hoặc khi xoay màn hình, danh sách trên UI có thể không khớp dữ liệu trong cơ sở dữ liệu; tác vụ mạng có thể bị gọi lặp do recomposition.

**Luồng dữ liệu một chiều** đưa ra một hợp đồng đơn giản:

1. Người dùng tương tác với UI → phát **Action/Event** có ý nghĩa.
2. ViewModel nhận action → kiểm tra đầu vào và phối hợp **use case/repository**.
3. Repository ghi/đọc dữ liệu qua Room, thực hiện I/O thích hợp, lên lịch đồng bộ qua WorkManager.
4. Dữ liệu mới và tiến trình xử lý → được **chuyển thành UiState** bất biến từ góc nhìn UI.
5. Compose quan sát UiState → dựng giao diện mới. Người dùng lại có thể thực hiện action tiếp theo.

```mermaid
flowchart TD
    A["Người dùng: nhập / nhấn Lưu"] --> B["Compose: phát NotesAction"]
    B --> C["ViewModel: onAction"]
    C --> D{"Thao tác?"}
    D -->|Chỉnh nhập liệu| E["Cập nhật state của biểu mẫu"]
    D -->|Lưu ghi chú| F["Repository: lưu cục bộ"]
    F --> G["Room: nguồn dữ liệu bền vững"]
    F --> H["WorkManager: đồng bộ khi phù hợp"]
    G --> I["Flow dữ liệu"]
    I --> J["ViewModel: combine / stateIn"]
    E --> J
    J --> K["NotesUiState"]
    K --> L["Compose: vẽ màn hình"]
    L --> A
    H -->|Kết quả đồng bộ cập nhật Room| G
```

Mũi tên cuối từ UI quay lại tương tác không có nghĩa là dữ liệu hai chiều giữa UI và ViewModel: **UI gửi action**, còn **ViewModel phát state**. Hai hướng dùng hai kênh với trách nhiệm khác nhau.

### Mục tiêu sau bài

Người học có thể phân biệt action, state và side effect; thiết kế một ViewModel có đầu vào và đầu ra rõ ràng; nối Room Flow vào StateFlow; trình bày Loading/Content/Error; xử lý nhấn Lưu nhiều lần, lỗi offline, điều hướng; và kiểm thử từng mắt xích từ tương tác đến màn hình.

## 2. Ba thành phần cốt lõi: Action, State, Effect

| Thành phần | Trả lời câu hỏi | Ví dụ | Quy ước |
|---|---|---|---|
| **Action** | Người dùng/hệ thống vừa yêu cầu điều gì? | `TitleChanged("Ghi chú mới")`, `SaveClicked` | Đầu vào do UI gửi lên, không chứa lệnh trực tiếp chỉnh database. |
| **UiState** | Màn hình cần hiển thị điều gì **ngay lúc này**? | Tiêu đề đang nhập, danh sách ghi chú, `isSaving`, lỗi | Đầu ra từ ViewModel, UI đọc và hiển thị; nên là cấu trúc bất biến. |
| **Side effect** | Có công việc nào vượt ra ngoài phép tính state thuần túy? | Ghi Room, HTTP, lên lịch WorkManager, điều hướng | Phải có chủ sở hữu/vòng đời và chính sách xử lý lỗi phù hợp. |

Ví dụ:

```kotlin
sealed interface NotesAction {
    data class TitleChanged(val value: String) : NotesAction
    data object SaveClicked : NotesAction
    data object DismissSaveError : NotesAction
}

data class NoteSummary(
    val id: Long,
    val title: String,
    val pendingSync: Boolean
)

data class FormState(
    val title: String = "",
    val isSaving: Boolean = false,
    val saveError: String? = null
)

sealed interface NotesDataState {
    data object Loading : NotesDataState
    data class Ready(val notes: List<NoteSummary>) : NotesDataState
    data class Error(val message: String) : NotesDataState
}

data class NotesUiState(
    val data: NotesDataState = NotesDataState.Loading,
    val form: FormState = FormState()
)
```

**Vì sao dùng `NotesDataState` riêng?** Danh sách trống là kết quả hợp lệ (`Ready(emptyList())`), khác với chưa tải (`Loading`) hoặc truy vấn thất bại (`Error`). Trộn ba tình huống thành `List<NoteSummary> = emptyList()` khiến UI không biết có cần hiển thị spinner, nút thử lại hay thông báo “Chưa có ghi chú”.

`FormState` được tách để lỗi tải danh sách không vô tình xóa tiêu đề người dùng đã nhập. Cả hai phần vẫn được công bố chung qua **một đối tượng `NotesUiState`**.

## 3. “Một chiều” không có nghĩa mọi thứ phải ở một class

UDF mô tả **hợp đồng truyền dữ liệu**, không bắt buộc một thư viện reducer hoặc một ViewModel khổng lồ.

| Tầng | Sở hữu | Không nên làm |
|---|---|---|
| **Compose / UI** | Hiển thị state, nhận tương tác, quyết định bố cục, hiệu ứng UI gắn lifecycle | Gọi DAO trực tiếp từ thân composable hoặc tự sửa dữ liệu miền để “đồng bộ” với Room. |
| **ViewModel** | Nhận action, kiểm tra input, điều phối coroutine/use case, cung cấp `StateFlow<UiState>` | Giữ `Context`/Activity hoặc triển khai HTTP/SQL chi tiết ngay trong mỗi handler. |
| **Use case** (nếu cần) | Quy tắc nghiệp vụ có thể tái sử dụng, phối hợp nhiều repository | Thêm chỉ để có đủ tầng dù không có logic đáng kể. |
| **Repository** | API dữ liệu rõ ràng, phối hợp local/remote và chính sách offline-first | Phụ thuộc trực tiếp vào composable hoặc màu sắc/nội dung hiển thị của UI. |
| **Room/remote/WorkManager** | Lưu/đọc bền vững, gọi máy chủ, lịch đồng bộ nền | Tự sửa một biến `remember` thuộc màn hình đang mở. |

Trong ứng dụng nhỏ, `ViewModel → Repository` có thể đủ. Khi nghiệp vụ phức tạp, use case có thể giúp tách logic. Quan trọng là **các phụ thuộc dữ liệu không chạy ngược từ repository vào UI**.

## 4. Single source of truth và state dẫn xuất

**Nguồn sự thật duy nhất** (single source of truth, SSOT) không nhất thiết là đúng một biến cho toàn ứng dụng. Mỗi loại thông tin nên có **một nơi được phép quyết định giá trị cuối cùng**:

- **Nội dung ghi chú đã lưu:** Room là nguồn sự thật cục bộ; repository cung cấp Flow quan sát thay đổi.
- **Tiêu đề đang nhập, chưa lưu:** ViewModel hoặc `rememberSaveable` ở phạm vi biểu mẫu phù hợp.
- **Trạng thái đang lưu/lỗi lưu:** ViewModel điều phối trong lúc chạy action.
- **Độ rộng cửa sổ, chữ lớn/nhỏ:** Compose đọc thông tin layout/configuration thực tế để quyết định hiển thị, không ghi chúng vào Room.
- **Công việc đồng bộ đang chờ:** Room lưu cờ/queue bền vững; WorkManager quản lý lịch thực thi.

Ví dụ sai là giữ song song `val notes by remember { mutableStateOf(...) }` trong UI và `Flow<List<NoteEntity>>` từ Room, rồi cập nhật cả hai bằng tay sau mỗi lần Lưu. Chỉ cần một nhánh lỗi mạng, một sự kiện từ worker hoặc một lần khởi tạo lại UI là hai bản sao có thể lệch.

**Quy tắc:** khi dữ liệu Room đổi, **Flow phát dữ liệu mới**, ViewModel biến đổi thành state, Compose tự cập nhật. Không cần “ép” UI dựng lại bằng một cờ `refreshScreen = !refreshScreen`.

## 5. Giao diện dữ liệu cho ứng dụng ghi chú offline-first

Ta xây dựng hợp đồng repository trước, không buộc ViewModel biết cách lên lịch WorkManager.

```kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    /** Nguồn quan sát liên tục, cập nhật khi dữ liệu cục bộ thay đổi. */
    fun observeNotes(): Flow<List<NoteSummary>>

    /** Lưu ghi chú cục bộ; có thể đánh dấu chờ đồng bộ. */
    suspend fun createNote(title: String)
}
```

Ví dụ cấu trúc Room:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val title: String,
    val pendingSync: Boolean = true
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>

    @Insert
    suspend fun insert(note: NoteEntity): Long
}
```

Tầng repository có thể `map` `NoteEntity` sang `NoteSummary`; ViewModel chỉ phụ thuộc `NotesRepository`, không cần cầm `NoteDao`. Mã mapping minh họa:

```kotlin
import kotlinx.coroutines.flow.map

fun NoteDao.observeSummaries(): Flow<List<NoteSummary>> =
    observeNotes().map { entities ->
        entities.map { entity ->
            NoteSummary(
                id = entity.id,
                title = entity.title,
                pendingSync = entity.pendingSync
            )
        }
    }
```

`createNote(title)` cần **lưu vào Room trước** để người dùng thấy dữ liệu ngay cả khi offline, rồi bố trí đồng bộ phù hợp. Việc lên lịch phải có chiến lược khôi phục nếu tiến trình bị kết thúc giữa lưu và enqueue (phân tích ở mục 12). Không dùng state trong Compose làm nơi chứa duy nhất dữ liệu cần giữ lâu dài.

## 6. ViewModel: một cổng nhận action, một luồng UiState công khai

Ví dụ sau triển khai đúng luồng **action → xử lý → state** và dùng `combine` để ghép dữ liệu Room với trạng thái biểu mẫu.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    // Chỉ ViewModel được sửa FormState.
    private val formState = MutableStateFlow(FormState())

    // Room (qua repository) là nguồn sự thật cho danh sách.
    private val dataState: Flow<NotesDataState> =
        repository.observeNotes()
            .map<List<NoteSummary>, NotesDataState> { notes ->
                NotesDataState.Ready(notes)
            }
            .onStart { emit(NotesDataState.Loading) }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(NotesDataState.Error("Không tải được ghi chú"))
            }

    // Chỉ công khai giao diện đọc state.
    val uiState: StateFlow<NotesUiState> =
        combine(dataState, formState) { data, form ->
            NotesUiState(data = data, form = form)
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState()
        )

    fun onAction(action: NotesAction) {
        when (action) {
            is NotesAction.TitleChanged -> {
                formState.update { current ->
                    // Chính sách ví dụ: không cho đổi input khi đang lưu.
                    if (current.isSaving) current
                    else current.copy(
                        title = action.value,
                        saveError = null
                    )
                }
            }
            NotesAction.SaveClicked -> saveNote()
            NotesAction.DismissSaveError -> {
                formState.update { it.copy(saveError = null) }
            }
        }
    }

    private fun saveNote() {
        val current = formState.value
        if (current.isSaving) return // Chặn nhấn Lưu trùng.

        val title = current.title.trim()
        if (title.isBlank()) {
            formState.update {
                it.copy(saveError = "Vui lòng nhập tiêu đề")
            }
            return
        }

        // Đánh dấu đang lưu ngay khi nhận action, trước khi launch.
        formState.update {
            it.copy(isSaving = true, saveError = null)
        }

        viewModelScope.launch {
            try {
                repository.createNote(title)
                formState.update {
                    it.copy(title = "", saveError = null)
                }
                // Danh sách tự đổi khi Room phát giá trị mới.
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                formState.update {
                    it.copy(saveError = "Lưu ghi chú thất bại")
                }
            } finally {
                formState.update {
                    it.copy(isSaving = false)
                }
            }
        }
    }
}
```

### Những quyết định quan trọng

1. `onAction` là **điểm vào** cho tương tác; composable không tự gọi `repository.createNote(...)`.
2. `formState` riêng tư; UI chỉ nhận `StateFlow<NotesUiState>`, không thể gọi `uiState.value = ...`.
3. `combine` gộp hai nguồn theo giá trị mới nhất: Room cập nhật có thể làm thay danh sách **mà không làm mất title đang nhập**.
4. `stateIn(viewModelScope, WhileSubscribed(5_000))` chia sẻ upstream trong một instance; ViewModel sở hữu vòng đời. Khi không có collector quá timeout, upstream có thể dừng, sau đó thu thập lại khi UI quay lại.
5. `onStart` phát `Loading` trước khi Flow repository phát giá trị đầu tiên. `catch` xử lý lỗi upstream và vẫn để tín hiệu hủy lan truyền.
6. Khi nhấn Lưu, `isSaving` được đổi **trước** khi khởi chạy coroutine để giảm nguy cơ nhận hai action trùng liên tiếp; handler từ chối lưu khi đang bận.
7. Mẫu này **khóa chỉnh sửa tiêu đề khi đang lưu**. Nếu sản phẩm cần cho phép nhập tiếp trong lúc ghi, phải dùng snapshot/version của bản nháp và chỉ xóa nếu bản nháp chưa thay đổi; không được xóa text người dùng vừa gõ sau khi yêu cầu cũ hoàn tất.

Lưu ý: `NotesViewModel` nhận repository qua constructor; project cần cung cấp nó bằng factory hoặc dependency injection. Các ví dụ là khối minh họa nghiệp vụ, không phải toàn bộ project Android có Gradle/Manifest.

### Giới hạn và cách nâng cấp

`catch` ở `dataState` phát `Error` rồi kết thúc Flow nếu upstream có ngoại lệ; nó không tự tạo yêu cầu retry. Nếu màn hình có nút “Thử lại”, phải **thiết kế rõ một nguồn trigger retry** hoặc một API refresh ở repository, thay vì chỉ thêm enum action mà không làm gì. Các lỗi save được tách khỏi lỗi tải để người dùng còn thấy tiêu đề chưa lưu.

Đoạn này cũng không phân biệt được “đã lưu Room nhưng enqueue đồng bộ gặp lỗi” nếu repository trả lỗi tổng quát. Với ứng dụng offline-first, API repository nên bảo đảm **lưu cục bộ thành công** được phản ánh là thành công cục bộ, còn trạng thái đồng bộ do nguồn bền vững riêng phản ánh. Không báo “mất ghi chú” chỉ vì máy chủ offline khi Room đã lưu thành công.

## 7. Compose chỉ đọc state và gửi action

Màn hình Compose không cần biết Room hoạt động thế nào. Nó hiển thị dựa trên `uiState` và gọi `onAction`.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesContent(
    state: NotesUiState,
    onAction: (NotesAction) -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.form.title,
            onValueChange = {
                onAction(NotesAction.TitleChanged(it))
            },
            enabled = !state.form.isSaving,
            label = { Text("Tiêu đề ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = { onAction(NotesAction.SaveClicked) },
            enabled = !state.form.isSaving,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(if (state.form.isSaving) "Đang lưu…" else "Lưu")
        }

        state.form.saveError?.let { message ->
            Text(text = message)
        }

        when (val data = state.data) {
            NotesDataState.Loading -> CircularProgressIndicator()
            is NotesDataState.Error -> Text(data.message)
            is NotesDataState.Ready -> {
                if (data.notes.isEmpty()) {
                    Text("Chưa có ghi chú")
                } else {
                    data.notes.forEach { note ->
                        Text(
                            note.title +
                                if (note.pendingSync) " · Chờ đồng bộ" else ""
                        )
                    }
                }
            }
        }
    }
}
```

Composable làm nhiệm vụ **mô tả màn hình từ state**; không gọi `viewModelScope.launch`, không gọi API mạng trong thân composable, không giữ một danh sách notes để tự chèn phần tử khi nút được nhấn. Khi `state.form.isSaving` đổi, Compose tự cập nhật nút; khi Flow từ Room phát dữ liệu mới, danh sách tự thay đổi.

Đoạn `forEach` chỉ phù hợp cho danh sách ngắn để minh họa UDF. Với nhiều ghi chú, dùng `LazyColumn` có `items(key = ...)` và tổ chức vùng cuộn tương ứng; tránh lồng hai container cuộn dọc không được ràng buộc kích thước.

Màn hình bao ngoài kết nối ViewModel bằng API quan sát có xét lifecycle:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesScreen(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesContent(
        state = state,
        onAction = viewModel::onAction
    )
}
```

`collectAsStateWithLifecycle()` giúp thu thập theo trạng thái vòng đời màn hình. Nếu lifecycle dừng thu thập, chính sách `WhileSubscribed` có thể dừng upstream sau timeout; khi quay lại, ViewModel vẫn có thể cung cấp state gần nhất rồi nhận cập nhật mới.

**Cần phân biệt:** recomposition chỉ dựng lại nội dung dựa trên state; không nên tạo lần gọi `repository.createNote()` mới chỉ vì `NotesContent` được chạy lại. Action **chỉ phát khi người dùng thực sự tương tác** hoặc khi một effect được thiết kế rõ ràng phát action theo vòng đời.

## 8. Dòng thời gian cho một lần nhấn Lưu

Giả sử người dùng chưa có ghi chú, nhập tiêu đề “Việc cần làm” rồi nhấn Lưu khi offline:

| Thời điểm | Action / dữ liệu | State và UI mong đợi |
|---|---|---|
| Mở màn hình | Chưa có action | `Loading`, tiêu đề rỗng, chưa lưu. |
| Room phát `emptyList()` | Data Flow cập nhật | `Ready(emptyList())` → “Chưa có ghi chú”. |
| Gõ “Việc cần làm” | `TitleChanged("Việc cần làm")` | `form.title` đổi, TextField hiển thị nội dung. |
| Nhấn Lưu | `SaveClicked` | `isSaving = true`, nút bị vô hiệu hóa. |
| Repository ghi thành công vào Room | `NoteEntity(pendingSync = true)` | Room phát bản ghi mới; danh sách hiện tiêu đề kèm “Chờ đồng bộ”. |
| Hàm lưu cục bộ hoàn tất | Coroutine của ViewModel | `isSaving = false`, ô nhập được xóa theo chính sách ví dụ. |
| WorkManager đồng bộ thành công sau đó | Repository/worker cập nhật Room | `pendingSync = false`, nhãn “Chờ đồng bộ” biến mất. |

Thứ tự chính xác giữa thông báo Flow và thời điểm `createNote()` trả về còn phụ thuộc scheduler và triển khai repository. **Không dựa vào thứ tự tuyệt đối của hai sự kiện này** để xác định dữ liệu thành công; tất cả thông tin UI nên xuất phát từ nguồn state rõ ràng.

Nếu ghi Room thất bại, FormState phát lỗi và giữ tiêu đề để người dùng sửa/thử lại. Nếu chỉ mạng thất bại sau khi ghi Room thành công, bản ghi vẫn được giữ cục bộ cùng cờ `pendingSync` và công việc đồng bộ có thể thử lại; không xóa dữ liệu mới chỉ vì không có mạng.

## 9. State bất biến và phép chuyển trạng thái có thể kiểm thử

UDF dễ kiểm thử nhất khi phần cập nhật state có thể biểu diễn thành một **hàm thuần**. Không phải mọi action đều là reducer thuần — thao tác Lưu còn cần coroutine và I/O — nhưng phần biến đổi dữ liệu UI có thể tách riêng.

Ví dụ reducer nhỏ cho biểu mẫu:

```kotlin
fun reduceForm(
    current: FormState,
    action: NotesAction
): FormState = when (action) {
    is NotesAction.TitleChanged -> {
        if (current.isSaving) current
        else current.copy(
            title = action.value,
            saveError = null
        )
    }
    NotesAction.DismissSaveError ->
        current.copy(saveError = null)
    NotesAction.SaveClicked ->
        current // Side effect lưu do ViewModel điều phối riêng.
}
```

Có thể áp dụng:

```kotlin
formState.update { old ->
    reduceForm(old, NotesAction.TitleChanged("Học Compose"))
}
```

Reducer thuần dễ unit test vì **cùng đầu vào → cùng đầu ra**, không cần emulator, mạng hoặc Room. Tầng ViewModel vẫn quản lý `launch`, retry, hủy và thay đổi `isSaving`.

**Tránh sửa collection tại chỗ** rồi phát lại cùng object:

```kotlin
// Không nên: danh sách mutable chia sẻ có thể bị sửa ngoài kiểm soát.
val internalNotes = mutableListOf<NoteSummary>()
internalNotes.add(newNote)

// Nên: trạng thái hiển thị là snapshot không bị UI tùy ý sửa.
val visibleNotes: List<NoteSummary> = internalNotes.toList()
```

Khi cần cập nhật bộ sưu tập UI state, tạo danh sách mới qua `map`, `filter`, `+`, hoặc lấy snapshot mới từ Room. Một dữ liệu bất biến có ngữ nghĩa `equals` đúng giúp StateFlow/Compose đánh giá thay đổi dễ dự đoán hơn.

## 10. Bố cục thích ứng không làm đổi nguồn state

Trên điện thoại, màn hình ghi chú có thể hiển thị **danh sách hoặc chi tiết**; trên tablet rộng, có thể có **hai pane cùng lúc**. UDF vẫn hoạt động:

```mermaid
flowchart TD
    S["NotesUiState: selectedId, notes, loading..."] --> M{"Cửa sổ đủ rộng?"}
    M -->|Hẹp| C["Một pane: danh sách/chi tiết"]
    M -->|Rộng| W["Hai pane: danh sách + chi tiết"]
    C --> A["SelectNote(id)"]
    W --> A
    A --> VM["ViewModel cập nhật selectedId"]
    VM --> S
```

`selectedNoteId` thuộc trạng thái màn hình hoặc trạng thái điều hướng có chủ sở hữu rõ ràng, **không** nằm riêng bên trong hai nhánh `if (wide)`. Thay đổi độ rộng không phải action chọn ghi chú mới. Khi cùng `UiState` được truyền cho cả danh sách và chi tiết, hai pane sẽ thống nhất item đang chọn.

Nếu người dùng nhấn Back khi đang ở chi tiết trên màn hình hẹp, action có thể đổi pane về danh sách nhưng vẫn giữ ID được chọn. Ngược lại, nếu nghiệp vụ yêu cầu bỏ chọn, phải có action riêng như `ClearSelection`. Đừng để một hiệu ứng đo layout tự động reset selection.

## 11. One-off event: điều hướng, Snackbar và tác vụ không phải state

“Đã lưu thành công” có thể dẫn đến:

- **Trạng thái bền vững:** ghi chú mới tồn tại trong Room và hiện ở danh sách.
- **Tác động UI ngắn hạn:** hiển thị Snackbar “Đã lưu”.
- **Điều hướng:** mở chi tiết của ghi chú vừa tạo.

Không nên thực hiện điều hướng trực tiếp từ **thân composable** mỗi khi state có `saveSucceeded = true`:

```kotlin
// Anti-pattern: có thể điều hướng lặp ở mỗi lần recomposition.
if (state.saveSucceeded) {
    navController.navigate("notes")
}
```

Thay vào đó, hãy chọn một chiến lược rõ ràng. Với tín hiệu UI **không cần khôi phục** (chẳng hạn Snackbar ngắn hạn), có thể dùng kênh effect riêng:

```kotlin
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow

sealed interface NotesEffect {
    data class ShowMessage(val text: String) : NotesEffect
}

// Trong ViewModel:
private val _effects = MutableSharedFlow<NotesEffect>(
    extraBufferCapacity = 1
)
val effects = _effects.asSharedFlow()

// Sau một hành động phù hợp:
_effects.tryEmit(NotesEffect.ShowMessage("Đã lưu vào thiết bị"))
```

Và composable quan sát kênh effect **trong hiệu ứng có vòng đời**, không gọi `collect` từ thân composable:

```kotlin
@Composable
fun NotesEffectListener(
    viewModel: NotesViewModel,
    snackbarHostState: SnackbarHostState
) {
    LaunchedEffect(viewModel, snackbarHostState) {
        viewModel.effects.collect { effect ->
            when (effect) {
                is NotesEffect.ShowMessage ->
                    snackbarHostState.showSnackbar(effect.text)
            }
        }
    }
}
```

Đây là **mẫu minh họa**: cần khai báo `effects` trong ViewModel thật và cung cấp import Compose/Material 3 tương ứng khi tích hợp. `LaunchedEffect` gắn với *composition*, không tự giới hạn việc thu thập ở trạng thái lifecycle `STARTED`; nếu yêu cầu chỉ nhận sự kiện khi màn hình thực sự hoạt động, hãy điều phối thu thập bằng lifecycle (chẳng hạn `repeatOnLifecycle`). `MutableSharedFlow` với `replay = 0` **không giữ sự kiện cho collector đến muộn**; `extraBufferCapacity` không làm sự kiện tồn tại khi không có subscriber. Nó phù hợp với thông báo thoáng qua **được phép bỏ lỡ**, không phù hợp nếu điều hướng hoặc xác nhận quan trọng phải được bảo đảm sau khi UI bị dừng.

Nếu điều hướng phải được duy trì, cân nhắc biểu diễn đích điều hướng bằng **state/route có cơ chế tiêu thụ rõ** hoặc đưa việc điều hướng vào một tầng điều phối riêng có semantics phù hợp, thay vì dựa vào event phát một lần và hy vọng collector luôn hiện diện.

Không gửi một sự kiện Snackbar chỉ để thay thế dữ liệu `pendingSync` quan trọng. Trạng thái chờ đồng bộ phải tiếp tục được trình bày từ nguồn bền vững khi người dùng quay lại.

## 12. Offline-first: side effect không thay nguồn sự thật cục bộ

Với ứng dụng ghi chú, dữ liệu cần được lưu vào Room trước rồi đồng bộ khi mạng có sẵn. Một lựa chọn triển khai:

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant Repo as Repository
    participant DB as Room
    participant WM as WorkManager
    UI->>VM: SaveClicked
    VM->>Repo: createNote(title)
    Repo->>DB: insert(pendingSync = true)
    DB-->>Repo: id
    DB-->>VM: Flow phát danh sách mới
    VM-->>UI: UiState có ghi chú chờ đồng bộ
    Repo->>WM: Lên lịch công việc đồng bộ
    WM->>Repo: syncPendingNotes() khi có điều kiện
    Repo->>DB: cập nhật pendingSync = false
    DB-->>VM: Flow phát trạng thái mới
    VM-->>UI: UiState đã đồng bộ
```

**Những bảo đảm không nên giả định:**

1. `WorkManager.enqueue(...)` và `Room.insert(...)` không tự tạo một transaction nguyên tử xuyên hai hệ thống.
2. Tiến trình có thể bị kết thúc **sau khi Room ghi xong nhưng trước khi job được lên lịch**. Vì vậy, cần cờ `pendingSync`/outbox trong lưu trữ bền vững và một cơ chế **lên lịch lại** khi thích hợp.
3. Một công việc có thể được thử lại; thao tác server nên được thiết kế **idempotent** hoặc có khóa chống trùng để không tạo bản sao dữ liệu.
4. Mạng “đã kết nối” không bảo đảm HTTP thành công. Phải phân loại lỗi tạm thời, xác thực và lỗi dữ liệu trước khi retry.
5. WorkManager thực thi theo ràng buộc/chính sách lập lịch, không phải bộ hẹn giờ bảo đảm chạy ngay lập tức.

Khi WorkManager cập nhật Room, chính Room Flow là nguồn làm mới UI. Worker không cần biết composable hiện đang ở màn hình nào, và Compose không phải tự “refresh thủ công” sau mỗi lần đồng bộ.

## 13. Coroutine, StateFlow và xử lý tương tác lặp

### Chạy bất đồng bộ, không chặn main thread

Các lời gọi suspend hỗ trợ chờ I/O mà không khóa thread khi thư viện triển khai đúng. Tuy nhiên, **đánh dấu hàm là `suspend` không tự đưa mã blocking ra khỏi main thread**. Với API đọc file đồng bộ cũ, dùng `withContext(Dispatchers.IO)`; với tính toán CPU nặng, dùng `Dispatchers.Default` theo nhu cầu. DAO Room suspend và nhiều client mạng suspend thường đã có cách điều phối phù hợp, không cần bọc mọi lần gọi trong `withContext(IO)` theo thói quen.

### Action trùng và thao tác mới nhất

| Kịch bản | Chính sách gợi ý |
|---|---|
| Nhấn Lưu liên tục | Vô hiệu hóa nút + kiểm tra `isSaving` ở ViewModel; cân nhắc khóa/idempotency phía dữ liệu. |
| Gõ vào ô tìm kiếm liên tục | Debounce và/hoặc hủy tác vụ truy vấn cũ; chỉ công bố kết quả phiên mới nhất. |
| Refresh kéo xuống liên tục | Tránh chạy chồng hoặc xác định rõ yêu cầu nào được ưu tiên. |
| Một bản ghi được cập nhật đồng thời từ worker | Room/repository giải quyết xung đột; UI quan sát trạng thái đã hợp nhất. |
| Màn hình bị đóng giữa công việc | Công việc chỉ phục vụ màn hình có thể bị hủy cùng `viewModelScope`; đồng bộ bền vững phải do WorkManager. |

Chặn nút trong Compose **không đủ** nếu action được gọi từ nhiều nguồn hoặc giao diện chưa kịp vẽ lại. Vì vậy, bảo vệ ở ViewModel và đảm bảo nhất quán ở repository/DB là hai lớp khác nhau.

**Cancellation phải được giữ đúng ý nghĩa:** khi catch lỗi trong coroutine, xử lý riêng `CancellationException` và ném lại; không biến việc người dùng rời màn hình thành “Lưu thất bại” ngoài ý muốn. Nếu việc lưu địa phương bắt buộc hoàn tất sau khi người dùng bấm, cần xác định scope/công việc bền vững phù hợp thay vì mặc định dùng một scope dài vô hạn.

## 14. Những lỗi thiết kế UDF thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách chỉnh |
|---|---|---|
| Một lần nhấn nút tạo hai bản ghi | Side effect chạy từ thân composable hoặc action bị nhận nhiều lần mà không chặn. | Gửi event từ callback; guard ViewModel và bảo đảm idempotency khi cần. |
| UI và Room không đồng bộ | Giữ hai bản sao danh sách và cập nhật thủ công. | Room làm nguồn sự thật; công bố Flow đến UiState. |
| Quay lại màn hình vẫn hiển thị Loading vô thời hạn | `stateIn(WhileSubscribed)` chưa có collector hoặc upstream không phát như mong đợi. | Collect theo lifecycle và kiểm tra contract upstream; phân biệt Loading/Error. |
| Danh sách trống bị hiển thị như lỗi | Dùng `emptyList()` cho cả chưa tải và đã tải. | Kiểu state riêng `Loading`, `Ready` và `Error`. |
| Màn hình tự mất bản nháp sau một lần cập nhật Room | Ghép dữ liệu từ Room rồi reset cả form state không có lý do. | Tách state nhập liệu với dữ liệu đã lưu; combine có chủ đích. |
| Lỗi tải dữ liệu làm mất tiêu đề đang gõ | Dùng một nhánh state duy nhất cho cả lỗi và nội dung form. | Giữ FormState độc lập với NotesDataState. |
| Snackbar/điều hướng bị lặp | Gọi `navigate` trực tiếp trong thân composable khi state vẫn true. | Dùng effect phù hợp hoặc route/state có quy tắc tiêu thụ. |
| Snackbar quan trọng mất sau khi app vào nền | Dựa trên SharedFlow không replay như hàng đợi bền vững. | Dùng state bền vững nếu không được phép bỏ lỡ. |
| Đóng màn hình thì mất đồng bộ | Chỉ chạy đồng bộ trong `viewModelScope`. | Room lưu pending và WorkManager lên lịch sync. |
| Lỗi mạng khiến bản ghi vừa lưu biến mất | Coi lưu cục bộ và sync remote là một trạng thái thành công duy nhất. | Tách “đã lưu trên thiết bị” và “đã đồng bộ”. |
| Compose có nhiều Recomposition hơn kỳ vọng | Đọc state quá rộng, đối tượng mutable hoặc phép tính nặng trong UI. | Chia nhỏ composable, state bất biến, đo bằng Profiler; không phá UDF để tối ưu sớm. |

## 15. Kiểm thử theo từng mắt xích của dữ liệu

### 15.1. Unit test reducer: không cần Android

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FormReducerTest {
    @Test
    fun titleChangedClearsOldError() {
        val initial = FormState(
            title = "",
            saveError = "Vui lòng nhập tiêu đề"
        )

        val next = reduceForm(
            initial,
            NotesAction.TitleChanged("Kotlin Compose")
        )

        assertEquals("Kotlin Compose", next.title)
        assertNull(next.saveError)
    }

    @Test
    fun cannotChangeTitleWhileSaving() {
        val current = FormState(title = "Ban đầu", isSaving = true)
        val next = reduceForm(
            current,
            NotesAction.TitleChanged("Thay trong khi lưu")
        )
        assertEquals(current, next)
    }
}
```

### 15.2. Test ViewModel với fake repository

Một fake có thể dùng `MutableStateFlow<List<NoteSummary>>` làm nguồn dữ liệu và cập nhật nó khi `createNote` được gọi, mô phỏng vòng dữ liệu từ Room trở về ViewModel:

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.Flow

class FakeNotesRepository : NotesRepository {
    private val notes = MutableStateFlow<List<NoteSummary>>(emptyList())
    private var nextId = 1L

    override fun observeNotes(): Flow<List<NoteSummary>> = notes

    override suspend fun createNote(title: String) {
        val newNote = NoteSummary(
            id = nextId++,
            title = title,
            pendingSync = true
        )
        notes.value = listOf(newNote) + notes.value
    }
}
```

Kiểm tra các bước theo hợp đồng:

1. Khởi tạo ViewModel với fake và dispatcher test phù hợp.
2. **Bắt đầu collect** `uiState` trước khi mong có dữ liệu từ `stateIn(WhileSubscribed(...))`.
3. Gửi `TitleChanged("Học Compose")`, rồi `SaveClicked`.
4. Chạy lịch test đến khi coroutine lưu hoàn tất.
5. Xác nhận màn hình thấy `Ready` có ghi chú mới, `pendingSync = true`, ô nhập rỗng và nút hết loading.
6. Dùng fake báo lỗi `createNote` để xác nhận lỗi lưu xuất hiện nhưng tiêu đề không bị xóa.
7. Gửi `SaveClicked` hai lần khi đang saving, xác nhận repository không bị gọi hai lần. Muốn test trạng thái in-flight thực sự phải dùng fake có điểm tạm dừng kiểm soát được, không chỉ fake trả kết quả tức thì.

`runTest` và test dispatcher giúp điều khiển thời gian/coroutine; với ViewModel cần thay `Dispatchers.Main` bằng dispatcher kiểm thử và khôi phục sau test. Không xem `runTest` là đảm bảo mọi API I/O ngoài test scheduler sẽ dùng thời gian ảo.

### 15.3. Compose UI test

Với `NotesContent` thuần nhận `NotesUiState` và callback, có thể test:

- Khi `isSaving = true`, nút Lưu bị disabled và nhãn hiện “Đang lưu…”.
- Khi `NotesDataState.Loading`, có tiến trình tải.
- Khi `Ready(emptyList())`, hiện “Chưa có ghi chú”.
- Khi `Ready(listOf(...pendingSync = true))`, có nhãn “Chờ đồng bộ”.
- Khi gõ tiêu đề, callback nhận `TitleChanged` với đúng giá trị; khi nhấn nút, callback nhận `SaveClicked`.

UI test kiểm tra **giao diện render từ state và event được phát**; test ViewModel kiểm tra **event tạo state mới**; integration test với Room/WorkManager kiểm tra dữ liệu thực và đồng bộ. Phân tách như vậy cho phép xác định lỗi ở đúng tầng.

### 15.4. Kiểm thử thiết bị và điều kiện nền

Trên thiết bị/emulator, cần thử offline rồi online, thay đổi cấu hình, thoát màn hình, mở lại app và giả lập process death bằng cơ chế kiểm thử phù hợp. Kiểm tra dữ liệu Room có tồn tại sau khi UI bị tạo lại và lịch WorkManager không phụ thuộc một coroutine chỉ sống trong màn hình.

Khi đo hiệu năng, dùng Logcat/Android Studio Profiler để kiểm tra main thread không bị chặn, số lần repository được gọi, số collector upstream và số lần UI recomposition. Chỉ tối ưu sau khi có dấu hiệu nghẽn cụ thể.

## 16. Bài tập thực hành

### Bài 1 — Vẽ sơ đồ UDF

Màn hình có ô nhập tiêu đề, nút Lưu và danh sách ghi chú. Hãy liệt kê **đúng thứ tự** các thành phần tham gia từ `SaveClicked` đến khi tiêu đề mới xuất hiện trong Compose. Nêu vai trò của Flow và giải thích vì sao không cần thêm phần tử vào một danh sách `remember`.

### Bài 2 — Phân biệt state với event

Phân loại những thứ sau là **Action**, **UiState** hay **Side effect** (có thể thuộc nhiều bước khác nhau nếu bạn giải thích rõ): “người dùng nhập chữ A”, “đang lưu”, “gọi Room.insert”, “danh sách mới có ba ghi chú”, “hiện Snackbar”, “đổi sang trang chi tiết”.

### Bài 3 — Tìm lỗi trong code

Giải thích tối thiểu ba vấn đề của đoạn giả mã:

```kotlin
@Composable
fun WrongNotesScreen(repository: NotesRepository) {
    var notes by remember { mutableStateOf(emptyList<NoteSummary>()) }
    Button(onClick = {
        notes = notes + NoteSummary(0L, "Ghi chú", true)
    }) {
        Text("Lưu")
    }
}
```

Người dùng thấy ghi chú mới nhưng tại sao dữ liệu có thể biến mất sau khi mở lại ứng dụng? Hãy đề xuất sửa theo UDF.

### Bài 4 — Offline-first và một trạng thái đồng bộ

Ứng dụng lưu ghi chú vào Room thành công khi không có mạng. WorkManager chưa đồng bộ được, nên `pendingSync = true`. Mô tả UiState phải hiển thị điều gì; nếu WorkManager đồng bộ sau 10 phút thì UI cập nhật bằng cách nào? Vì sao không nên hiện lỗi “Lưu thất bại” chỉ vì HTTP không thành công?

### Bài 5 — Kiểm thử tương tác trùng

Thiết kế test cho người dùng chạm nút Lưu ba lần rất nhanh trong lúc repository trì hoãn. Bạn cần kiểm tra các trạng thái nào và chứng minh điều gì ở fake repository? Vì sao `Button(enabled = false)` chưa phải cơ chế bảo vệ duy nhất?

### Bài 6 — Điều hướng sau lưu

Một bản ghi được lưu thành công và màn hình cần mở chi tiết của bản ghi đó. Vì sao `if (uiState.saved) navigate()` ở thân composable không an toàn? Hãy chọn một chiến lược đảm bảo việc điều hướng không bị gọi lại ngoài ý muốn, đồng thời giải thích khả năng bị mất nếu dùng `SharedFlow(replay = 0)` khi UI không thu thập.

### Gợi ý tự đối chiếu

**Bài 1.** `SaveClicked → ViewModel.onAction → repository.createNote → Room.insert → Flow<List<NoteEntity>> → mapping/combine/stateIn ở ViewModel → UiState.Ready → Compose recompose`. Nếu offline, cờ `pendingSync` vẫn được giữ; không cần hai danh sách riêng trong UI.

**Bài 2.** Nhập chữ A là action `TitleChanged`; đang lưu và danh sách ba ghi chú là UiState; `Room.insert` là side effect dữ liệu; hiển thị Snackbar/điều hướng là tác động UI cần cơ chế xử lý theo lifecycle. Một action có thể dẫn đến cả state mới và side effect.

**Bài 3.** Chỉ sửa danh sách `remember`, không lưu dữ liệu bền vững; ID cố định 0 gây nhầm/đụng khóa; UI tự tạo dữ liệu miền không qua quy tắc nghiệp vụ; khi Room hoặc worker cập nhật cũng không tự đồng bộ danh sách. Sửa bằng action, ViewModel, repository và Room Flow.

**Bài 4.** UiState hiển thị bản ghi mới và trạng thái “Chờ đồng bộ”; local save vẫn thành công. Worker cập nhật cờ `pendingSync = false` trong Room, Flow phát mới và Compose dựng lại. Việc lưu cục bộ và đồng bộ remote là hai mốc khác nhau.

**Bài 5.** Fake phải giữ lần gọi `createNote` đang chờ để gửi hai action bổ sung trong khoảng `isSaving = true`; xác minh chỉ một lời gọi được nhận, nút hiển thị trạng thái disabled, sau thành công không còn saving. ViewModel guard bảo vệ ngay cả khi có nguồn action khác.

**Bài 6.** Composable có thể recompose nhiều lần, khiến lệnh navigate bị gọi lặp. Có thể dùng event effect được thu thập một lần hoặc trạng thái điều hướng với quy tắc tiêu thụ rõ. `SharedFlow(replay=0)` không bảo đảm phát lại khi UI đã dừng; nếu điều hướng bắt buộc được giữ, phải biểu diễn bằng state/back stack bền phù hợp.

## 17. Checklist thiết kế trước khi kết thúc

- [ ] Mọi tương tác chính của màn hình có **Action** rõ ràng.
- [ ] UI chỉ nhận **UiState công khai dạng đọc**, không chỉnh dữ liệu domain hoặc DAO trực tiếp.
- [ ] Trạng thái Loading, Ready rỗng, Error và Saving được phân biệt.
- [ ] Room là nguồn sự thật cho dữ liệu đã lưu; ViewModel giữ state biểu mẫu chưa lưu.
- [ ] Flow được chuyển thành StateFlow trong scope có vòng đời rõ; Compose collect theo lifecycle.
- [ ] Không chạy I/O, navigation hoặc enqueue WorkManager trực tiếp trong thân composable.
- [ ] Cập nhật state theo bản sao bất biến, tránh chỉnh `MutableList` rồi phát lại cùng tham chiếu.
- [ ] Nhấn action lặp, thao tác đồng thời, cancellation và lỗi được xử lý đúng tầng.
- [ ] Lưu cục bộ và đồng bộ server có trạng thái riêng; pending work được ghi bền vững.
- [ ] Side effect thoáng qua và hành động quan trọng cần khôi phục được phân biệt.
- [ ] Unit test reducer, ViewModel, UI và integration test có trách nhiệm riêng.
- [ ] Đã thử offline, quay lại màn hình, tái tạo Activity và process death.

## 18. Tổng kết

**Luồng dữ liệu một chiều** không phải chỉ là “dùng StateFlow” hay “đặt mọi thứ vào ViewModel”. Đó là cách chia trách nhiệm: **UI phát action → logic xử lý và ghi/đọc nguồn dữ liệu → ViewModel công bố trạng thái → Compose dựng lại**. Mỗi phần có một chủ sở hữu, không cần hai phía cùng tự sửa một danh sách.

Khi kết hợp Kotlin/Jetpack Compose với **ViewModel, Flow/StateFlow, Room và WorkManager**, mô hình này giúp thao tác Lưu chạy ổn định khi mất mạng, giao diện phản ánh dữ liệu mới nhất từ lưu trữ cục bộ, tránh side effect bị gọi lặp do recomposition và làm hệ thống dễ kiểm thử hơn trên thiết bị thực tế trước khi phát hành qua Google Play.

