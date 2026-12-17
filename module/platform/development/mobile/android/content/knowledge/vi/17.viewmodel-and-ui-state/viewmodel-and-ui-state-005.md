# Dùng SavedStateHandle cho mã ghi chú và bộ lọc cần phục hồi

> **Chương:** ViewModel và UI state  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel/Flow, dữ liệu Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị và phát hành Google Play.

Người dùng mở danh sách ghi chú, chọn bộ lọc **Đã ghim**, rồi chạm ghi chú có ID `102` để xem chi tiết. Họ chuyển sang ứng dụng khác; trong lúc ứng dụng ở nền, hệ thống có thể giải phóng tiến trình vì thiếu bộ nhớ. Khi quay lại, người dùng mong đợi màn hình vẫn biết **đang xem ghi chú nào**, còn khi quay về danh sách vẫn giữ **bộ lọc đã chọn**.

Chỉ lưu state trong biến Kotlin thông thường hoặc trong `ViewModel` là chưa đủ cho tình huống hệ thống tạo lại tiến trình: instance `ViewModel` cũ đã biến mất. `SavedStateHandle` cung cấp một nơi lưu **những giá trị UI nhỏ cần để dựng lại màn hình**, như `noteId` và mã bộ lọc. Nội dung ghi chú, danh sách kết quả, file ảnh và trạng thái đồng bộ vẫn phải được lấy lại từ **repository/Room** chứ không nhét nguyên vào saved state.

Bài học sử dụng hai màn hình: **danh sách ghi chú** với bộ lọc `ALL/PINNED/UNPINNED` và **chi tiết ghi chú** nhận `noteId` từ Navigation. Phần cài đặt dùng Kotlin, `StateFlow` và Jetpack Compose; cũng giải thích cách thử phục hồi, xử lý dữ liệu bị xóa và phân biệt với lưu trữ bền vững.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu trong `ViewModel`, dữ liệu sao lưu bằng `SavedStateHandle` và dữ liệu bền vững trong Room.
2. Nhận `SavedStateHandle` qua constructor ViewModel và đọc mã ghi chú từ navigation arguments.
3. Dùng `getStateFlow()` và `savedStateHandle[key] = value` để giữ bộ lọc khi Activity được hệ thống tạo lại.
4. Xây `UiState` từ mã ghi chú/bộ lọc đã phục hồi kết hợp dữ liệu thực tế từ repository.
5. Tích hợp màn hình Compose bằng `collectAsStateWithLifecycle()` và định tuyến có chủ sở hữu `ViewModel` phù hợp.
6. Xử lý argument thiếu/sai, ghi chú đã bị xóa, bộ lọc không còn hợp lệ và giới hạn phục hồi khi task stack biến mất.
7. Viết kiểm thử cho kết quả phục hồi và xác minh bằng mô phỏng tiến trình bị hệ thống hủy.

## 1. Lưu gì ở đâu?

Một `ViewModel` thường sống qua thay đổi cấu hình như xoay màn hình, nhưng **không sống qua việc hệ thống hủy tiến trình**. Khi Android có saved state phù hợp để dựng lại Activity hoặc destination, một instance ViewModel mới có thể nhận các giá trị đã được lưu trước đó qua `SavedStateHandle`.

| Dữ liệu | Nên đặt ở đâu? | Vì sao? |
| --- | --- | --- |
| ID ghi chú đang mở (`102L`) | Navigation argument / `SavedStateHandle` | Nhỏ, đủ để yêu cầu repository đọc lại ghi chú. |
| Bộ lọc ghi chú (`"PINNED"`) do ViewModel dùng | `SavedStateHandle` | Trạng thái lựa chọn nhỏ, ảnh hưởng logic tạo danh sách. |
| Chuỗi nhập ngắn chỉ dùng trong một composable | `rememberSaveable` khi logic chỉ thuộc UI | Không cần đưa mọi state nhỏ lên ViewModel. |
| Danh sách 500 ghi chú | Repository/Room + `StateFlow` UI | Dữ liệu lớn, thường được tính/đọc lại từ nguồn lưu. |
| Nội dung ghi chú người dùng đã lưu | Room/database hoặc nguồn bền vững thích hợp | Phải còn khi người dùng mở app mới hoặc máy khởi động lại. |
| Trạng thái upload thay đổi chưa gửi | Room và/hoặc WorkManager | Phải có cơ chế phục hồi công việc ngoài vòng đời màn hình. |
| Snackbar “Đã lưu” thoáng qua | Event UI hoặc thiết kế trạng thái đã xử lý | Không nên tự phát lại mỗi khi khôi phục màn hình. |

`SavedStateHandle` dùng cơ chế saved instance state (thường dựa trên `Bundle`), nên chỉ lưu **giá trị nhỏ, đơn giản, có kiểu được hỗ trợ**. Không lưu bitmap, danh sách lớn, entity Room kèm quan hệ phức tạp, coroutine, repository hay toàn bộ `UiState` có nguồn từ database. Các dữ liệu đó có thể làm tăng thời gian/chi phí tuần tự hóa và thậm chí vượt giới hạn lưu trạng thái.

### Đường đi của dữ liệu sau phục hồi

```mermaid
flowchart TD
    A["Hệ thống tạo lại Activity / NavBackStackEntry"] --> B["ViewModel mới"]
    S["SavedStateHandle: noteId, filterCode"] --> B
    B --> C["Repository: observeNote(id) / observeNotes()"]
    C --> D["Room: dữ liệu bền vững"]
    D --> C
    C --> E["UiState qua StateFlow"]
    E --> F["Compose thu thập theo Lifecycle"]
```

`SavedStateHandle` chỉ giữ **chìa khóa để dựng lại**, không giữ “bản sao đầy đủ” của Room. Bởi vậy khi dữ liệu Room thay đổi trong lúc app ở nền (ví dụ Worker đồng bộ), giao diện sau phục hồi vẫn hiển thị dữ liệu **mới từ repository**, không hiển thị bản chụp cũ của cả danh sách.

## 2. Cơ chế SavedStateHandle và giới hạn phục hồi

Lớp AndroidX `SavedStateHandle` là một bản đồ key-value, được ViewModel nhận thông qua constructor:

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

class ExampleViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    val noteId: Long? = savedStateHandle["noteId"]

    fun setFilter(code: String) {
        savedStateHandle["filter"] = code
    }
}
```

`savedStateHandle["noteId"]` đọc giá trị theo khóa; `savedStateHandle["filter"] = code` cập nhật state được lưu. `SavedStateHandle` còn hỗ trợ `getStateFlow()` để theo dõi thay đổi như một `StateFlow` đọc được, và ở AndroidX Lifecycle từ **2.9.0** có thêm `getMutableStateFlow()` nếu muốn đọc và ghi trực tiếp qua flow.

### Những thay đổi vòng đời quan trọng

| Tình huống | Điều thường xảy ra |
| --- | --- |
| Xoay màn hình / thay đổi cấu hình | ViewModel phù hợp được giữ lại, nên state trong ViewModel vẫn có; `SavedStateHandle` hỗ trợ cơ chế lưu/khôi phục bổ sung. |
| App vào nền, hệ thống hủy tiến trình, sau đó khôi phục task | ViewModel cũ mất; ViewModel mới nhận dữ liệu đã được lưu trong saved state nếu có bản snapshot hợp lệ. |
| Người dùng rời destination và destination bị pop khỏi back stack | ViewModel thuộc destination bị clear; không mặc nhiên phục hồi như cùng một màn hình còn nằm trong task. |
| Người dùng chủ động đóng task, force-stop ứng dụng hoặc khởi động lại thiết bị | Không được coi `SavedStateHandle` là cơ chế giữ dữ liệu lâu dài; task stack/saved state có thể mất. |
| Một giá trị được thay đổi trong khi host Activity đã STOPPED | Giá trị mới không nhất thiết nằm trong snapshot saved state cho đến khi host có vòng START → STOP tiếp theo. |

**Giới hạn thường bị hiểu sai:** các giá trị trong `SavedStateHandle` được hệ thống lưu khi Activity ở pha lưu trạng thái, gắn với việc chuyển sang STOP. Một lần ghi mới khi Activity **đã ở trạng thái STOPPED** không bảo đảm được lưu vào bản snapshot trước khi tiến trình bị hủy. Do đó không dùng cơ chế này như một database cho công việc nền. Tương tự, việc chỉ bấm **Force stop** rồi mở app lại **không phải** phép thử đúng cho hệ thống phục hồi một task còn tồn tại.

`ViewModel` và `SavedStateHandle` giúp **phục hồi trải nghiệm**, còn dữ liệu ghi chú đã lưu phải tiếp tục tồn tại trong Room. Để giữ bộ lọc qua cả việc người dùng đóng hẳn app rồi mở một phiên mới, cần cơ chế bền vững khác (chẳng hạn DataStore) nếu đó là yêu cầu sản phẩm.

## 3. Thiết kế hợp đồng dữ liệu không để UI phụ thuộc Room

Dùng model ghi chú và hợp đồng repository tối thiểu:

```kotlin
// data/Note.kt
data class Note(
    val id: Long,
    val title: String,
    val content: String,
    val isPinned: Boolean
)

// data/NotesRepository.kt
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
    fun observeNote(noteId: Long): Flow<Note?>
}
```

Hai phương thức trả `Flow`: một dòng danh sách và một dòng chi tiết theo ID. Repository có thể lấy dữ liệu từ Room, hoặc từ fake ở test. Với app offline-first, UI đọc Room như nguồn sự thật còn WorkManager đồng bộ API ở nền; ViewModel không cần biết URL, câu SQL hay cache.

Một fake ngắn để hiểu hai màn hình:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class InMemoryNotesRepository(
    initial: List<Note>
) : NotesRepository {
    private val notes = MutableStateFlow(initial)

    override fun observeNotes(): Flow<List<Note>> = notes

    override fun observeNote(noteId: Long): Flow<Note?> =
        notes.map { items ->
            items.firstOrNull { it.id == noteId }
        }

    fun replaceAll(newNotes: List<Note>) {
        notes.value = newNotes
    }
}
```

`InMemoryNotesRepository` chỉ là dữ liệu giả trong RAM, không thay thế Room khi cần lưu ghi chú bền vững. Nhưng nó đủ để kiểm tra ViewModel có dùng **ID và bộ lọc được khôi phục** một cách đúng đắn.

Dữ liệu minh họa xuyên suốt:

```kotlin
val sampleNotes = listOf(
    Note(101L, "Học Compose", "Tạo màn danh sách", isPinned = false),
    Note(102L, "Kế hoạch tuần", "Ưu tiên việc quan trọng", isPinned = true),
    Note(103L, "Room và Flow", "Đọc dữ liệu offline", isPinned = true),
    Note(104L, "Kiểm thử", "Viết test ViewModel", isPinned = false)
)
```

Nếu màn hình chọn bộ lọc `PINNED`, các ID được hiển thị là **102** và **103**; người dùng nhấn ID 102 để mở chi tiết. Những ID này là dữ kiện của **ví dụ**, không phải số cố định trong sản phẩm thật.

## 4. Giữ mã bộ lọc trong SavedStateHandle và tạo StateFlow

Bộ lọc có ba lựa chọn. Thay vì lưu cả object filter tùy ý, lưu một `String` đơn giản được chuẩn hóa:

```kotlin
// ui/NotesFilter.kt
enum class NotesFilter {
    ALL,
    PINNED,
    UNPINNED;

    companion object {
        fun fromSavedCode(raw: String?): NotesFilter =
            values().firstOrNull { it.name == raw } ?: ALL
    }
}
```

Khi phiên bản ứng dụng thay đổi (ví dụ xóa lựa chọn bộ lọc cũ), `fromSavedCode` trả về `ALL` cho mã không còn hợp lệ, tránh crash sau phục hồi.

Định nghĩa state để Compose hiển thị:

```kotlin
data class NotesListUiState(
    val filter: NotesFilter = NotesFilter.ALL,
    val visibleNotes: List<Note> = emptyList()
)
```

ViewModel dùng `getStateFlow()` để quan sát lựa chọn:

```kotlin
// ui/NotesListViewModel.kt
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

class NotesListViewModel(
    private val repository: NotesRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    companion object {
        const val FILTER_KEY = "notesFilter"
    }

    private val savedFilterCode: StateFlow<String> =
        savedStateHandle.getStateFlow(
            FILTER_KEY,
            NotesFilter.ALL.name
        )

    val uiState: StateFlow<NotesListUiState> =
        combine(
            repository.observeNotes(),
            savedFilterCode
        ) { allNotes, code ->
            val filter = NotesFilter.fromSavedCode(code)
            val visible = when (filter) {
                NotesFilter.ALL -> allNotes
                NotesFilter.PINNED ->
                    allNotes.filter { it.isPinned }
                NotesFilter.UNPINNED ->
                    allNotes.filterNot { it.isPinned }
            }
            NotesListUiState(
                filter = filter,
                visibleNotes = visible
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesListUiState(
                filter = NotesFilter.fromSavedCode(
                    savedStateHandle[FILTER_KEY]
                )
            )
        )

    fun selectFilter(filter: NotesFilter) {
        savedStateHandle[FILTER_KEY] = filter.name
    }
}
```

**Tại sao cách này phục hồi được?** Khi ViewModel được tạo lại với một handle có khóa `notesFilter = "PINNED"`, `getStateFlow` đọc giá trị hiện có thay cho mặc định `ALL`. Khi `selectFilter(PINNED)` được gọi, gán vào handle làm flow phát thay đổi, `combine` tính lại danh sách và Compose nhận state mới.

- `FILTER_KEY` phải được sử dụng **nhất quán** khi đọc và ghi.
- `getStateFlow(key, initialValue)` sử dụng giá trị mặc định **khi khóa chưa có**. Giá trị ban đầu không nên thay thế một giá trị phục hồi đã có.
- `getStateFlow` cung cấp flow **chỉ đọc**. Việc cập nhật vẫn qua `savedStateHandle[FILTER_KEY] = ...`.
- `SharingStarted.WhileSubscribed(5_000)` có nghĩa upstream trong `stateIn` có thể còn chạy ngắn sau khi UI ngừng subscribe; nó **không đổi** chính sách lưu state của `SavedStateHandle`.
- `visibleNotes = emptyList()` trong `initialValue` là placeholder trước khi repository phát giá trị, **không chứng minh database thực sự không có ghi chú**. Trong app hoàn chỉnh nên thêm `Loading/Empty/Error` nếu UI cần phân biệt các trạng thái này.

### Biến thể với getMutableStateFlow

Nếu dependency AndroidX Lifecycle của dự án có `getMutableStateFlow` (từ 2.9.0), có thể cập nhật flow ngay:

```kotlin
private val filterCode = savedStateHandle.getMutableStateFlow(
    "notesFilter",
    NotesFilter.ALL.name
)

fun selectFilter(filter: NotesFilter) {
    filterCode.value = filter.name
}
```

`getStateFlow` và cách gán key ở ví dụ chính thường phù hợp với nhiều phiên bản Lifecycle hơn, nên bài sử dụng cách đó làm chuẩn. **Không trộn** `getMutableStateFlow` và `getLiveData` trên cùng key theo kiểu không được AndroidX hỗ trợ; giữ một cơ chế quan sát/ghi rõ ràng.

## 5. Màn hình chi tiết: lưu ID, tải lại nội dung từ repository

Màn chi tiết nhận ID ghi chú qua Navigation, ví dụ `noteId = 102L`. `SavedStateHandle` được ViewModel nhận từ lifecycle/navigation owner thích hợp sẽ chứa argument được cung cấp ở lúc tạo destination. **Không lưu toàn bộ `Note` vào handle** chỉ để đỡ gọi Room.

Tạo trạng thái màn hình:

```kotlin
// ui/NoteDetailUiState.kt
sealed interface NoteDetailUiState {
    data object Loading : NoteDetailUiState
    data object NotFound : NoteDetailUiState
    data class Content(val note: Note) : NoteDetailUiState
}
```

Mã ViewModel:

```kotlin
// ui/NoteDetailViewModel.kt
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NoteDetailViewModel(
    private val repository: NotesRepository,
    savedStateHandle: SavedStateHandle
) : ViewModel() {

    companion object {
        const val NOTE_ID_KEY = "noteId"
    }

    private val noteId: Long = requireNotNull(
        savedStateHandle.get<Long>(NOTE_ID_KEY)
    ) {
        "Thiếu argument noteId cho màn hình chi tiết"
    }.also { id ->
        require(id > 0L) { "noteId phải là số dương" }
    }

    val uiState: StateFlow<NoteDetailUiState> =
        repository.observeNote(noteId)
            .map { note ->
                if (note == null) {
                    NoteDetailUiState.NotFound
                } else {
                    NoteDetailUiState.Content(note)
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NoteDetailUiState.Loading
            )
}
```

Đọc ID chỉ **một lần** vì trong ví dụ này mỗi destination gắn với một ghi chú cố định. Khi người dùng chuyển sang ghi chú khác bằng **một destination mới**, Navigation tạo hoặc lấy ViewModel theo back stack entry tương ứng; không sửa `noteId` trong cùng ViewModel rồi mong mọi repository/`stateIn` tự đổi đích. Nếu kiến trúc màn hình được tái sử dụng ViewModel để đổi ID động, cần mô hình hóa ID thành `StateFlow` và dùng `flatMapLatest`/hủy truy vấn cũ một cách chủ động.

### Vì sao phải có NotFound?

Một ID hợp lệ như `102L` vẫn có thể **không còn tồn tại**: người dùng đã xóa ghi chú trên thiết bị khác, WorkManager đã đồng bộ thay đổi hoặc dữ liệu Room vừa được dọn. `SavedStateHandle` giữ lại **ID**, không bảo đảm bản ghi còn đó. Khi repository phát `null`, UI phải hiển thị “Không tìm thấy ghi chú” hoặc hướng người dùng quay lại danh sách.

Việc ném ngoại lệ khi **thiếu/không hợp lệ argument** ở ví dụ giúp phát hiện lỗi lập trình/điều hướng sớm. Trong ứng dụng nhận deep link không đáng tin cậy, có thể thay bằng trạng thái invalid ID để UI thông báo và cho người dùng quay lại, nhưng không nên đọc ID không hợp lệ thành ID 0 rồi âm thầm hiển thị sai dữ liệu.

## 6. Compose đọc StateFlow và phát sự kiện, không thao tác SavedStateHandle trực tiếp

Màn hình danh sách có thể hiển thị bộ lọc bằng chip và danh sách ghi chú; ViewModel nắm state và nhận sự kiện chọn bộ lọc.

```kotlin
// ui/NotesListRoute.kt
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel,
    onOpenNote: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        Row {
            NotesFilter.values().forEach { filter ->
                FilterChip(
                    selected = filter == state.filter,
                    onClick = { viewModel.selectFilter(filter) },
                    label = { Text(filter.name) },
                    modifier = Modifier.padding(end = 6.dp)
                )
            }
        }

        LazyColumn {
            items(
                items = state.visibleNotes,
                key = { note -> note.id }
            ) { note ->
                TextButton(onClick = { onOpenNote(note.id) }) {
                    Text(note.title)
                }
            }
        }
    }
}
```

`collectAsStateWithLifecycle()` giúp Compose chỉ thu thập `StateFlow` khi lifecycle phù hợp. `FilterChip` ở ví dụ cố ý hiển thị mã tiếng Anh `ALL/PINNED/UNPINNED` để thấy liên hệ dữ liệu; khi phát hành, thay bằng nhãn tiếng Việt trong resource, **không thay mã lưu state** theo chuỗi đã dịch vì có thể làm phục hồi khác nhau theo locale.

Màn chi tiết:

```kotlin
// ui/NoteDetailRoute.kt
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(viewModel: NoteDetailViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        NoteDetailUiState.Loading ->
            Text("Đang tải ghi chú...")

        NoteDetailUiState.NotFound ->
            Text("Ghi chú không còn tồn tại")

        is NoteDetailUiState.Content ->
            Text(current.note.title + "\n" + current.note.content)
    }
}
```

Trong hai màn hình, không có câu SQL, API Retrofit, logic khôi phục `Bundle` thủ công hoặc tham chiếu đến `SavedStateHandle` trong composable. Khi user đổi filter, UI gọi `viewModel.selectFilter()`; khi user nhấn ghi chú, UI gọi `onOpenNote(id)`. ViewModel/repository tự quyết định cách khôi phục và truy vấn dữ liệu.

## 7. Kết nối Navigation và tạo ViewModel đúng phạm vi

### 7.1. Khớp key của navigation arguments

Trong Navigation Compose dạng route chuỗi, khai báo `noteId` là `Long`:

```kotlin
// Phần NavHost minh họa, đã có navController và factory tương ứng.
NavHost(navController, startDestination = "notes") {
    composable("notes") {
        val vm: NotesListViewModel =
            viewModel(factory = notesListFactory)
        NotesListRoute(
            viewModel = vm,
            onOpenNote = { id ->
                navController.navigate("note/$id")
            }
        )
    }

    composable(
        route = "note/{noteId}",
        arguments = listOf(
            navArgument("noteId") { type = NavType.LongType }
        )
    ) {
        val vm: NoteDetailViewModel =
            viewModel(factory = noteDetailFactory)
        NoteDetailRoute(vm)
    }
}
```

Đây là **đoạn tích hợp của một `NavHost`**, không phải ví dụ chạy độc lập: cần `rememberNavController()`, `NavHost`/`composable` từ `navigation-compose`, `navArgument`/`NavType` từ Navigation, `viewModel()` của `lifecycle-viewmodel-compose`, và hai factory do tầng app/DI cung cấp. Factory cần dùng đúng **`CreationExtras`** của NavBackStackEntry để handle có sẵn arguments; **đừng tự tạo `SavedStateHandle()` rỗng khi chạy production**.

Điểm then chốt là khóa `"noteId"` trong route phải **khớp chính xác** với `NOTE_ID_KEY = "noteId"` trong `NoteDetailViewModel`. Tại destination chi tiết, `viewModel(...)` dùng owner tương ứng NavBackStackEntry (trừ khi bạn cố tình đổi owner). Một ViewModel ở phạm vi toàn Activity có thể không nhận đúng arguments cho từng destination.

### 7.2. Tạo factory có hỗ trợ SavedStateHandle

Khi ViewModel cần repository và handle, ví dụ một factory được định nghĩa ở tầng khởi tạo:

```kotlin
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory

fun notesListViewModelFactory(
    repository: NotesRepository
): ViewModelProvider.Factory = viewModelFactory {
    initializer {
        NotesListViewModel(
            repository = repository,
            savedStateHandle = createSavedStateHandle()
        )
    }
}

fun noteDetailViewModelFactory(
    repository: NotesRepository
): ViewModelProvider.Factory = viewModelFactory {
    initializer {
        NoteDetailViewModel(
            repository = repository,
            savedStateHandle = createSavedStateHandle()
        )
    }
}
```

Gọi các factory **tại chỗ cung cấp ViewModel** bằng instance repository chung do Application/container tạo, không tạo Room database mới trong từng composable. `createSavedStateHandle()` cần ngữ cảnh owner hỗ trợ saved state trong `CreationExtras`; Navigation Compose/Activity/Fragment thường cung cấp extras này khi dùng đúng API. Nếu dùng Hilt, `@HiltViewModel` và constructor injection có thể để Hilt tạo factory phù hợp, không cần viết hai hàm trên.

**Phân biệt hai đối tượng cùng tên:** `NavBackStackEntry.savedStateHandle` thường được dùng truyền kết quả giữa destinations; còn `SavedStateHandle` của một ViewModel được tạo bằng factory/owner để nhận arguments và lưu state của **ViewModel đó**. Chúng gắn với cùng cơ chế saved state/navigation nhưng **không nên giả định là cùng một instance** hoặc lấy handle của destination khác rồi tự đưa vào ViewModel.

### 7.3. Route type-safe ở Navigation hiện đại

Nếu dự án dùng Navigation Compose với **type-safe routes** và Kotlin Serialization, có thể thay route chuỗi bằng:

```kotlin
@kotlinx.serialization.Serializable
data class NoteDetailsDestination(val noteId: Long)

// Khi điều hướng:
navController.navigate(NoteDetailsDestination(noteId = 102L))

// Trong ViewModel dùng route-typed API:
val destination =
    savedStateHandle.toRoute<NoteDetailsDestination>()
val noteId: Long = destination.noteId
```

`toRoute<T>()` từ `androidx.navigation` (import `androidx.navigation.toRoute`) yêu cầu cấu hình Navigation và Kotlin Serialization tương thích. Đoạn này là **biến thể** của mô hình route `"note/{noteId}"`, không trộn cả hai kiểu trong cùng một destination. Type-safe route giúp tránh sai tên key và sai kiểu `Long` khi truyền argument, nhưng vẫn phải xử lý ghi chú không còn tồn tại trong repository.

## 8. Tải lại dữ liệu thật sau khi phục hồi: Room và WorkManager

Mã `noteId` và bộ lọc chỉ có ý nghĩa nếu nguồn dữ liệu còn tồn tại. Trong ứng dụng Android của bài học này, có thể chọn Room là nguồn sự thật của UI:

```kotlin
// data/local/NoteDao.kt — minh họa với NoteEntity tương ứng
@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeAll(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :noteId LIMIT 1")
    fun observeById(noteId: Long): Flow<NoteEntity?>
}
```

Tại repository:

```kotlin
// Data layer, không đặt mã này trong ViewModel.
class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<Note>> =
        dao.observeAll().map { entities ->
            entities.map { it.toDomainNote() }
        }

    override fun observeNote(noteId: Long): Flow<Note?> =
        dao.observeById(noteId).map { entity ->
            entity?.toDomainNote()
        }
}
```

Đoạn này minh họa ranh giới data layer; cần định nghĩa `NoteEntity`, `toDomainNote()`, database và dependency Room/KSP theo cấu hình dự án. Không đưa `NoteEntity` vào `SavedStateHandle` vì entity/quan hệ và schema có thể thay đổi, dữ liệu có thể lớn hoặc hết hạn so với database thật.

Sau khi hệ thống tạo lại tiến trình:

1. Navigation dựng lại destination với `noteId` nếu saved state của task còn tồn tại.
2. `NoteDetailViewModel` mới được tạo, đọc `noteId` từ handle, bắt đầu quan sát repository.
3. Room cung cấp nội dung mới nhất hoặc `null` nếu ghi chú không còn tồn tại.
4. `NoteDetailRoute` hiển thị Loading rồi Content/NotFound theo trạng thái.
5. Nếu ViewModel của danh sách được dựng lại, `notesFilter` trong handle khởi tạo bộ lọc; danh sách thực tế vẫn lấy từ Room.

### Nếu dữ liệu thay đổi khi ứng dụng ở nền

Giả sử ghi chú ID 102 từng được ghim, nhưng một lần đồng bộ do WorkManager thực hiện đã bỏ ghim nó. Khi trở lại danh sách đang lọc `PINNED`, `SavedStateHandle` vẫn biết **chế độ lọc** còn được chọn; `RoomNotesRepository.observeNotes()` phát dữ liệu mới và `combine` tự loại ghi chú 102 khỏi danh sách được hiển thị. Đây là hành vi đúng. **Đừng lưu sẵn danh sách hai ID [102, 103] trong saved state** làm “bản sao kết quả”; nó sẽ nhanh chóng không còn phản ánh dữ liệu thực.

Nếu user đang xem ghi chú 102 mà bản ghi bị xóa, ViewModel chuyển sang `NotFound`. **Đừng chuyển `noteId` sang một ghi chú khác chỉ để UI không trống**; đó là thay đổi mục tiêu của người dùng. Hãy cho họ quay lại danh sách hoặc hiển thị thông báo phù hợp.

### Không biến lưu trạng thái UI thành lưu dữ liệu offline

`SavedStateHandle` không thay thế database hay WorkManager:

| Yêu cầu | Công cụ phù hợp |
| --- | --- |
| Giữ ID ghi chú khi Activity/Navigation destination được hệ thống dựng lại | `SavedStateHandle` / navigation arguments. |
| Khôi phục bộ lọc màn hình do ViewModel sở hữu | `SavedStateHandle` và `getStateFlow()`. |
| Lưu nội dung ghi chú để tồn tại qua app restart/reboot | Room hoặc lưu trữ bền vững. |
| Nhớ bộ lọc qua các phiên dùng ứng dụng, kể cả khi task đã bị xóa | DataStore/nguồn bền vững nếu đó là yêu cầu sản phẩm. |
| Đồng bộ khi mất mạng, retry ngoài vòng đời màn hình | WorkManager kết hợp repository, trạng thái pending trong data layer. |
| Hiển thị danh sách/chi tiết hiện tại | ViewModel `StateFlow` lấy dữ liệu từ repository, UI thu thập theo lifecycle. |

## 9. Phục hồi qua Navigation: scope ViewModel và back stack

Một lỗi khó phát hiện là ViewModel được gắn với **sai chủ sở hữu**. Khi dùng `NavHost`, một destination có `NavBackStackEntry` riêng. Thông thường ViewModel chi tiết nên được lấy trong content của destination tương ứng; list ViewModel có scope của destination danh sách.

Tình huống bình thường:

```text
A. Mở NotesList (back stack entry #1)
   -> NotesListViewModel: notesFilter = PINNED

B. Nhấn ghi chú 102
   -> Push NoteDetail(102), back stack entry #2
   -> NoteDetailViewModel: noteId = 102

C. Nhấn Back
   -> Pop entry #2, NoteDetailViewModel bị clear
   -> Quay lại entry #1: notesFilter vẫn là PINNED

D. Hệ thống hủy tiến trình khi app ở nền nhưng giữ task
   -> Khi được tạo lại, hai ViewModel có thể được dựng mới
   -> SavedStateHandle giúp phục hồi state phù hợp từng entry
```

Nếu bạn **pop hẳn màn hình danh sách ra khỏi back stack**, ViewModel/handle của entry đó không phải một nguồn bảo đảm duy trì state cho màn hình danh sách mới ở lần điều hướng sau. Khi cần giữ lựa chọn qua nhiều lần truy cập một màn hình mới hoặc trong toàn ứng dụng, hãy thiết kế phạm vi state/nguồn lưu khác theo yêu cầu.

Không nên tạo một `NotesListViewModel` mới **mỗi recomposition** bằng cách gọi constructor trực tiếp trong composable. ViewModel phải được lấy qua `viewModel()`/Hilt với owner và factory đúng, để Android quản lý vòng đời và `SavedStateHandle`.

### Đừng chuyển nguyên Note qua navigation

Ví dụ cần tránh:

```kotlin
// Không khuyến khích: serialize nguyên model có thể lớn hoặc lỗi thời.
navController.navigate(/* route chứa nguyên Note JSON */)
```

Giữ navigation gọn:

```kotlin
navController.navigate("note/102")
```

Sau đó chi tiết lấy ID, repository trả nội dung. Cách này giảm dữ liệu truyền, tránh phụ thuộc schema model trong route và cho phép ghi chú thay đổi từ Room trong thời gian destination còn hoạt động.

### Deep link không hợp lệ và ghi chú không còn tồn tại

Nếu ứng dụng nhận URL từ bên ngoài, kiểm tra định dạng route và ID. ID thuộc loại `Long` nhưng âm hoặc bằng 0 thì **không tự trở thành một ghi chú hợp lệ**. Nếu token/ID mang tính nhạy cảm, đừng nhúng bí mật trong route/saved state. Những dữ kiện từ deep link có thể bị thao túng; khi repository đọc nội dung quan trọng, vẫn cần kiểm tra quyền truy cập và xác thực phía dữ liệu/server.

`SavedStateHandle` chỉ là cơ chế phục hồi giá trị, **không là bằng chứng người dùng có quyền đọc ghi chú đó**.

## 10. So sánh rememberSaveable, SavedStateHandle và DataStore

Đây là ba cơ chế có thể cùng xuất hiện trong một app Compose, nhưng không nên dùng lẫn nhau:

| Tiêu chí | `rememberSaveable` | `SavedStateHandle` | DataStore/Room |
| --- | --- | --- | --- |
| Chủ sở hữu điển hình | Composable và state logic UI. | ViewModel / NavBackStackEntry. | Data layer, lưu trữ lâu dài. |
| Giá trị mẫu | Ô tìm kiếm hiển thị thuần UI, vị trí tab trình bày. | Mã ghi chú điều hướng, bộ lọc ViewModel áp dụng cho dữ liệu. | Cài đặt mặc định lâu dài, nội dung ghi chú, pending sync. |
| Qua recomposition | Có. | Có khi ViewModel/Flow quan sát. | Có sau khi đọc lại. |
| Qua thay đổi cấu hình | Có khi chủ sở hữu và saver phù hợp. | Có; ViewModel thường sống qua cấu hình. | Có. |
| Qua hệ thống hủy tiến trình khi task được phục hồi | Có thể, nếu saved-state snapshot hợp lệ. | Có thể, nếu saved-state snapshot hợp lệ. | Có, theo chính sách ghi bền vững. |
| Qua đóng task/force-stop rồi mở app như phiên mới | Không cam kết. | Không cam kết. | Có, miễn dữ liệu chưa bị xóa. |
| Dữ liệu lớn | Không phù hợp. | Không phù hợp. | Phù hợp hơn theo loại dữ liệu và cấu trúc. |

**Quy tắc chọn:** Nếu giá trị chỉ phục vụ cách hiển thị của composable, có thể dùng `rememberSaveable`. Nếu giá trị tham gia logic kết hợp `Flow`/repository ở ViewModel và cần phục hồi, `SavedStateHandle` thường phù hợp. Nếu phải giữ qua phiên app mới (như “mặc định luôn chỉ xem ghi chú ghim”), DataStore là ứng viên. Khi nội dung ghi chú thay đổi thực sự, Room là nguồn phù hợp.

### Không nhân đôi hai nguồn sự thật cho cùng bộ lọc

Một lỗi dễ gặp:

```kotlin
// Hai biến độc lập có thể lệch nhau:
var filterByUi by rememberSaveable { mutableStateOf("ALL") }
val filterByVm by viewModel.filter.collectAsStateWithLifecycle()
```

Nếu cả hai đều được phép sửa, UI có thể hiển thị chip PINNED nhưng ViewModel vẫn lọc ALL. Trong kiến trúc bài này, **ViewModel sở hữu bộ lọc**, Compose đọc `uiState.filter` và chỉ phát `selectFilter(...)`. Không tạo thêm `rememberSaveable` thứ hai cho cùng lựa chọn.

Tuy nhiên không phải mọi state đều phải chuyển lên ViewModel. State chỉ phục vụ mở/đóng menu, tooltip hay hoạt ảnh cục bộ có thể giữ trong composable, tùy khả năng phục hồi mong muốn.

### Dùng giá trị được hỗ trợ và khóa ổn định

`SavedStateHandle` dựa trên lưu state có kiểu phù hợp `Bundle` (ví dụ `Long`, `String`). Khi đổi kiểu cùng một key từ `"noteId"` (String) sang `Long` mà không xử lý migration, bản state cũ có thể làm lỗi khôi phục hoặc dẫn tới giá trị null. Nên dùng key có ý nghĩa ổn định, quy ước rõ với Navigation và bảo vệ các trường hợp dữ liệu không hợp lệ.

Đừng chứa password/token đăng nhập, khóa bí mật hoặc lượng thông tin người dùng lớn trong saved state để tiện khôi phục. Chọn cơ chế lưu trữ phù hợp độ nhạy cảm và vòng đời dữ liệu.

## 11. Kiểm thử bằng SavedStateHandle giả lập

Bạn có thể kiểm tra phần logic ViewModel mà **không cần** chạy Android process death thật. Tạo một handle mới với key-value giả như khi Android khôi phục từ snapshot.

### 11.1. Kiểm tra bộ lọc

Giả sử đã có `NotesListViewModel`, `InMemoryNotesRepository` và `sampleNotes` từ các mục trước:

```kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class NotesListViewModelTest {
    @Test
    fun selectedFilterIsReadFromRestoredHandle() = runTest {
        val repository = InMemoryNotesRepository(sampleNotes)
        val originalHandle = SavedStateHandle()
        val original = NotesListViewModel(repository, originalHandle)

        original.selectFilter(NotesFilter.PINNED)
        assertEquals(
            "PINNED",
            originalHandle.get<String>(NotesListViewModel.FILTER_KEY)
        )

        // Giả lập một SavedStateHandle được tạo lại từ snapshot nhỏ.
        val restoredHandle = SavedStateHandle(
            mapOf(NotesListViewModel.FILTER_KEY to "PINNED")
        )
        val recreated = NotesListViewModel(repository, restoredHandle)

        val state = recreated.uiState.first {
            it.filter == NotesFilter.PINNED &&
                it.visibleNotes.size == 2
        }
        assertEquals(
            listOf(102L, 103L),
            state.visibleNotes.map { it.id }
        )
    }

    @Test
    fun unknownFilterFallsBackToAll() = runTest {
        val repository = InMemoryNotesRepository(sampleNotes)
        val restoredHandle = SavedStateHandle(
            mapOf(NotesListViewModel.FILTER_KEY to "ARCHIVED")
        )
        val vm = NotesListViewModel(repository, restoredHandle)

        val state = vm.uiState.first {
            it.filter == NotesFilter.ALL &&
                it.visibleNotes.size == 4
        }
        assertEquals(NotesFilter.ALL, state.filter)
    }
}
```

Test xác minh hợp đồng khôi phục và lọc qua `Flow`, chưa chứng minh Android đã thực sự ghi một snapshot saved state trong một tiến trình hệ thống. Trong thực tế cần chạy bộ test với `kotlinx-coroutines-test`, JUnit và Main dispatcher được thiết lập phù hợp nếu test sử dụng `viewModelScope`. `runTest` cung cấp test scheduler, nhưng không tự thiết lập `Dispatchers.Main` cho mọi môi trường JVM; nhiều project cần `MainDispatcherRule`/`Dispatchers.setMain` theo cấu hình test của nhóm.

### 11.2. Kiểm tra màn chi tiết theo ID

```kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteDetailViewModelTest {
    @Test
    fun restoredNoteIdLoadsCorrectNote() = runTest {
        val repository = InMemoryNotesRepository(sampleNotes)
        val vm = NoteDetailViewModel(
            repository,
            SavedStateHandle(mapOf("noteId" to 102L))
        )

        val state = vm.uiState.first {
            it is NoteDetailUiState.Content
        } as NoteDetailUiState.Content

        assertEquals(102L, state.note.id)
        assertEquals("Kế hoạch tuần", state.note.title)
    }

    @Test
    fun deletedNoteIsNotFoundAfterRecreation() = runTest {
        val repository = InMemoryNotesRepository(
            sampleNotes.filterNot { it.id == 102L }
        )
        val vm = NoteDetailViewModel(
            repository,
            SavedStateHandle(mapOf("noteId" to 102L))
        )

        val state = vm.uiState.first {
            it is NoteDetailUiState.NotFound
        }
        assertTrue(state is NoteDetailUiState.NotFound)
    }
}
```

Ở đây test khẳng định ViewModel dùng **đúng ID từ handle**, và **không giả định** ghi chú còn tồn tại. Nếu repository trống do đang tải, cần phân biệt Loading thật với NotFound bằng hợp đồng Flow phù hợp; ví dụ giả phát danh sách ngay, còn hệ thống Room thực có quá trình load/khởi tạo.

### 11.3. Kiểm thử phục hồi thực tế trên thiết bị

Một kịch bản kiểm tra thủ công:

1. Mở ứng dụng, chọn bộ lọc **PINNED** rồi mở ghi chú **102**. Xác nhận màn chi tiết đúng tiêu đề.
2. Xoay thiết bị: ghi chú 102 vẫn được nhận diện; quay Back về danh sách vẫn ở bộ lọc PINNED.
3. Đưa app **vào nền** để Activity có cơ hội đi qua pha STOP/lưu saved state.
4. Trên môi trường test thích hợp, khiến **hệ thống hủy tiến trình nền mà không force-stop/xóa task**; sau đó chọn lại **task còn nằm trong Recents** để phục hồi, thay vì mở một task hoàn toàn mới. Cách thao tác phụ thuộc thiết bị/emulator và chính sách hệ thống; có thể dùng `adb shell am kill <package>` khi tiến trình nền có thể bị kết thúc, nhưng phải xác nhận tiến trình thực sự đã chết và task vẫn được giữ.
5. Kiểm tra màn chi tiết biết ID 102, đọc lại dữ liệu từ repository/Room và màn danh sách vẫn áp dụng filter đã lưu.
6. Thử ghi chú bị xóa ở data layer trước khi màn hình được dựng lại: màn chi tiết hiện **NotFound**, không crash hoặc hiển thị bản ghi cũ.
7. Thử user **chủ động force-stop/đóng task**: **không** đánh dấu fail chỉ vì bộ lọc không được phục hồi; đây là tình huống ngoài bảo đảm của saved-state task restoration.

**Không nhầm** “Don't keep activities” với system process death: tùy chọn đó chủ yếu ép Activity bị phá hủy khi rời màn hình để kiểm tra vòng đời; nó không nhất thiết mô phỏng toàn bộ việc tiến trình bị hệ thống kill. `ActivityScenario.recreate()` kiểm tra khôi phục Activity qua thay đổi cấu hình, không thay thế phép thử tiến trình chết.

Khi đo kết quả, không chỉ nhìn thấy cùng tiêu đề: kiểm tra `noteId` đang dùng, bộ lọc được chọn, nội dung Room và thao tác Back. Nếu có worker đồng bộ chạy nền, xác minh dữ liệu Room mới được tái hiện thay vì giá trị bản chụp cũ.

## 12. Sai lầm thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng giải quyết |
| --- | --- | --- |
| Xoay màn hình giữ dữ liệu, nhưng sau hệ thống kill lại mất ID | Chỉ giữ ID trong biến ViewModel, không có SavedStateHandle/argument. | Đưa ID navigation vào handle đúng owner; lưu giá trị nhỏ có thể restore. |
| `savedStateHandle["noteId"]` trả null | Key sai, argument chưa được khai báo, ViewModel không gắn với đúng back stack entry, factory tự tạo handle rỗng. | Khớp key `noteId`, khai báo `NavType.LongType` hoặc type-safe route; dùng factory có `createSavedStateHandle()`. |
| Detail hiển thị ghi chú khác | Đưa sai ID, dùng ViewModel phạm vi Activity cho nhiều destinations, hoặc dùng ID mới khi restore. | Dùng ViewModel đúng entry và kiểm tra ID từ route; repository đọc lại theo ID đó. |
| Bộ lọc đã chọn không giữ sau phục hồi | Chỉ lưu bằng `remember`, hoặc ghi key khác key đọc trong handle. | `getStateFlow("notesFilter", ...)` và `savedStateHandle["notesFilter"] = ...`. |
| Chip hiển thị PINNED nhưng danh sách ALL | Bộ lọc có hai nơi sở hữu: composable và ViewModel. | Dùng một state từ ViewModel, UI phát callback chọn filter. |
| State phục hồi có mã bộ lọc lạ, app crash | Phân tích enum cứng bằng `valueOf` trên dữ liệu cũ. | Parse an toàn, fallback `ALL` hoặc migration rõ ràng. |
| `noteId` có giá trị nhưng không có nội dung | Bản ghi đã xóa, chưa có dữ liệu hoặc permission không đủ. | Phân biệt Loading/NotFound/Error; không lưu nguyên ghi chú trong handle. |
| UI sau restore hiển thị dữ liệu offline cũ | Coi bản saved state là nguồn sự thật thay vì Room. | Lưu ID/filter trong handle, dữ liệu trong repository/Room, đồng bộ theo chính sách. |
| App bị force-stop rồi mở mới không phục hồi filter | Task/saved state không còn; đây không phải system restore của task cũ. | Nếu cần giữ qua phiên mới, dùng DataStore/Room cho lựa chọn dài hạn. |
| Handle chứa danh sách hàng nghìn ghi chú | Lạm dụng Bundle, gây chậm hoặc lỗi lưu state. | Chỉ giữ ID/filter nhỏ và tái truy vấn data layer. |
| Màn hình xoay lại hiện snackbar “Đã lưu” | Dùng `Success` lâu dài như một event phát một lần. | Quản lý event/acknowledgment và state UI tách biệt. |
| Bộ lọc thay đổi trong background rồi không lưu sau process death | Giá trị cập nhật khi Activity đã STOPPED chưa vào snapshot. | Không dùng handle cho trạng thái nền bắt buộc bền vững; lưu data layer. |
| Test dùng `SavedStateHandle(mapOf(...))` pass nhưng app vẫn lỗi | Factory/Navigation owner sai hoặc lifecycle snapshot chưa đúng. | Test bổ sung tuyến Navigation và kịch bản trên emulator. |

## 13. Thực hành: phục hồi ghi chú 102 và bộ lọc PINNED

**Dữ kiện của bài thực hành:**

Ứng dụng có bốn ghi chú sau trong Room/repository:

| ID | Tiêu đề | Đã ghim |
| ---: | --- | --- |
| 101 | Học Compose | Không |
| 102 | Kế hoạch tuần | Có |
| 103 | Room và Flow | Có |
| 104 | Kiểm thử | Không |

Khi người dùng đang ở danh sách, họ chọn **PINNED** rồi mở chi tiết **102**. Sau khi app được đưa vào nền, hệ thống có thể hủy tiến trình và sau đó khôi phục task nếu có saved state hợp lệ. Giả sử sau khi tiến trình được dựng lại, repository vẫn có các bản ghi trên trừ những thay đổi được mô tả riêng ở từng câu.

**Yêu cầu:**

1. Chọn **hai giá trị nhỏ** cần lưu trong `SavedStateHandle` và nêu chính xác các key/kiểu dữ liệu sẽ sử dụng; có cần lưu cả danh sách `List<Note>` hay không?
2. Viết `NotesListViewModel` đọc bộ lọc qua `getStateFlow()`, ghi khi nhấn chip PINNED và tính lại danh sách từ `repository.observeNotes()`.
3. Viết `NoteDetailViewModel` đọc `noteId` từ arguments/handle và dùng `repository.observeNote(noteId)`. Màn hình phải làm gì nếu ID không tồn tại?
4. Nếu phục hồi handle chứa `notesFilter = "UNPINNED"`, danh sách phải có những ID nào? Nếu handle chứa `notesFilter = "DELETED"` thì UI nên dùng filter nào?
5. Nếu người dùng đang lọc PINNED nhưng Worker làm ghi chú 102 không còn ghim trong Room trước khi trở lại app, những ID nào nên hiển thị khi danh sách được làm mới?
6. Phân biệt kiểm thử xoay màn hình, hệ thống kill tiến trình nền và force-stop app: trường hợp nào cần được kỳ vọng phục hồi bằng saved state?
7. Viết hai unit test: một kiểm tra filter PINNED được tái dựng từ `SavedStateHandle(mapOf(...))`, một kiểm tra chi tiết trả NotFound khi ghi chú 102 đã bị xóa.

### Tự đối chiếu

**1. Dữ liệu cần lưu:** `"notesFilter" → "PINNED"` (`String`) cho list ViewModel; `"noteId" → 102L` (`Long`) cho detail ViewModel (được truyền qua Navigation). Không lưu cả danh sách; danh sách được tính lại từ repository/Room. Hai handle có thể thuộc **hai back stack entry khác nhau**.

**2. Lọc sau phục hồi:**

```kotlin
private val filterCode = savedStateHandle.getStateFlow(
    "notesFilter",
    NotesFilter.ALL.name
)

fun selectFilter(filter: NotesFilter) {
    savedStateHandle["notesFilter"] = filter.name
}

val uiState = combine(
    repository.observeNotes(),
    filterCode
) { notes, code ->
    when (NotesFilter.fromSavedCode(code)) {
        NotesFilter.ALL -> notes
        NotesFilter.PINNED -> notes.filter { it.isPinned }
        NotesFilter.UNPINNED -> notes.filterNot { it.isPinned }
    }
}
```

Đoạn ngắn này mô tả phép biến đổi; phần ViewModel hoàn chỉnh có kiểu `NotesListUiState`, `stateIn` và scope như mục 4. Không để bộ lọc có hai nguồn sự thật độc lập ở ViewModel và Compose.

**3. Chi tiết:** đọc `Long` từ khóa `"noteId"`, yêu cầu ID hợp lệ, quan sát `Flow<Note?>`. Nếu repository trả `null`, chuyển sang trạng thái `NotFound` và cho người dùng quay lại danh sách hoặc xử lý phù hợp; không tự chọn ID khác.

**4. Bộ lọc và kết quả:** `UNPINNED` hiển thị ID **101, 104** theo thứ tự nguồn giả của bài. `"DELETED"` là mã không hợp lệ, nên parser trả `ALL`, hiển thị **101, 102, 103, 104**.

**5. Dữ liệu mới từ Room:** `PINNED` vẫn là filter được chọn, nhưng bản ghi 102 đã bỏ ghim nên danh sách chỉ còn ID **103**. Đây là kết quả đúng; filter được phục hồi không đồng nghĩa giữ nguyên những ghi chú đã lọc trước khi đi nền.

**6. Vòng đời:** xoay màn hình thường được ViewModel giữ trong bộ nhớ; hệ thống kill tiến trình nền rồi khôi phục task có thể tái dựng state từ snapshot; force-stop/đóng task như một phiên mới không được bảo đảm phục hồi. Không dùng force-stop để đánh giá tính đúng của `SavedStateHandle`.

**7. Kiểm thử:** tạo `SavedStateHandle(mapOf("notesFilter" to "PINNED"))` và kiểm tra ViewModel tính danh sách `[102, 103]`; tạo `SavedStateHandle(mapOf("noteId" to 102L))` với repository không còn 102 và kiểm tra state `NotFound`. Đây là kiểm thử logic, không thay thế kịch bản thử process death trên thiết bị.

## Ghi nhớ

**`SavedStateHandle` nên giữ “đủ thông tin để dựng lại”, không phải toàn bộ màn hình.** Với ứng dụng ghi chú, hãy giữ `noteId` từ Navigation và `notesFilter` do ViewModel quản lý; đọc chúng qua `get()`/`getStateFlow()`, ghi bộ lọc bằng `savedStateHandle[key] = ...`. Khi được phục hồi, ViewModel mới dùng ID/bộ lọc đó để **truy vấn lại repository/Room** và tạo `UiState` cho Compose. Nếu dữ liệu thật đã xóa hoặc đổi ghim, UI phải phản ánh sự thật mới. Giới hạn bảo đảm khôi phục của saved state khác với lưu trữ lâu dài; dùng DataStore/Room cho dữ liệu cần tồn tại qua phiên ứng dụng mới.

### Tài liệu chính thức

- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): constructor `SavedStateHandle`, `getStateFlow()`, `getMutableStateFlow()` và giới hạn lưu trạng thái.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): ranh giới ViewModel, saved state, lưu trữ bền vững và tình huống process death.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): `rememberSaveable` và lựa chọn `SavedStateHandle` cho state trong ViewModel.
- [Android Developers — Type safety in Navigation Compose](https://developer.android.com/guide/navigation/design/type-safety): route có kiểu và `SavedStateHandle.toRoute<T>()`.
- [Android Developers — Create ViewModels with dependencies](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-factories): `viewModelFactory`, `CreationExtras.createSavedStateHandle()` và injection.
- [Android Developers — Android app architecture: data layer](https://developer.android.com/topic/architecture/data-layer): repository, single source of truth và phối hợp dữ liệu.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): `viewModelScope` và quan sát Flow theo vòng đời.
