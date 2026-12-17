# State, recomposition và side effect trong Compose

## 1. Vì sao ba khái niệm này phải học cùng nhau?

**Jetpack Compose** là bộ công cụ xây dựng giao diện khai báo của Android. Thay vì nhận một `TextView` rồi liên tục gọi `setText()`, lập trình viên mô tả **giao diện ứng với trạng thái hiện tại**. Compose theo dõi một số giá trị trạng thái đã được đọc, sau đó yêu cầu chạy lại những phần giao diện chịu ảnh hưởng khi dữ liệu thay đổi.

Cơ chế này chỉ đáng tin khi người phát triển hiểu ba vấn đề:

1. **State:** dữ liệu nào quyết định hình ảnh và hành vi UI, ai sở hữu nó, nó cần tồn tại trong bao lâu?
2. **Recomposition:** khi state đổi, Compose đánh giá lại phần nào; tại sao một hàm `@Composable` có thể được gọi nhiều lần hoặc bị bỏ qua?
3. **Side effect:** những thao tác có tác động ra bên ngoài việc mô tả UI — gọi mạng, điều hướng, analytics, đăng ký listener, đưa focus, hiển thị snackbar — cần chạy ở đâu để không bị lặp hoặc rò tài nguyên?

Ví dụ xuyên suốt: ứng dụng Android **Sổ ghi chép ngoại tuyến** có ô nhập ghi chú, danh sách được lưu trong Room và trạng thái “Đã lưu trên thiết bị / Đang chờ đồng bộ”. Khi người dùng xoay máy, đóng màn hình hoặc mất mạng, ứng dụng vẫn phải giữ đúng dữ liệu và không nhân đôi thao tác.

### Mục tiêu học tập

- Giải thích vì sao Compose dựa vào state được quan sát thay vì cập nhật thủ công từng View.
- Phân biệt `remember`, `rememberSaveable`, `MutableState`, `StateFlow` và state bền vững trong repository.
- Áp dụng **state hoisting** và **unidirectional data flow (UDF)** để UI có đầu vào/đầu ra rõ ràng.
- Hiểu **recomposition, skipping, stability, keys** và các rủi ro khi thực hiện tác vụ bên trong thân Composable.
- Chọn đúng `LaunchedEffect`, `DisposableEffect`, `SideEffect`, `rememberCoroutineScope`, `rememberUpdatedState`, `produceState`, `snapshotFlow` và `derivedStateOf`.
- Kiểm thử Compose gắn với vòng đời Android, permission, dữ liệu ngoại tuyến và tác vụ nền.

## 2. Tư duy giao diện khai báo: UI là hàm của state

Ý tưởng đơn giản có thể viết:

~~~text
UI = render(state)

User action -> event -> state holder / ViewModel -> updated state -> UI
~~~

Ví dụ bộ đếm chỉ dùng Compose state:

~~~kotlin
@Composable
fun Counter() {
    var count by remember { mutableIntStateOf(0) }

    Column {
        Text("Đã nhấn: $count")
        Button(onClick = { count += 1 }) {
            Text("Tăng")
        }
    }
}
~~~

Ở đây `count` là **observable Compose snapshot state**; lệnh `count += 1` thay đổi dữ liệu, còn Compose tổ chức việc cập nhật giao diện. Lập trình viên không cần lấy tham chiếu đến `Text` để sửa chữ thủ công.

### 2.1. Những thứ *không phải* state có thể quan sát tự động

~~~kotlin
// Dữ liệu thường, không tự khiến Compose cập nhật khi thay đổi:
val notes = mutableListOf<String>()

// Trạng thái snapshot có thể quan sát:
val observableNotes = mutableStateListOf<String>()
~~~

Nếu một Composable hiển thị `notes.size` rồi một callback thêm phần tử vào `notes`, thao tác đó **không tự báo cho Compose** rằng có một thay đổi cần render. Ngược lại, thao tác trên `SnapshotStateList` được theo dõi ở những scope đã đọc nó.

Một cách khác là giữ **danh sách bất biến trong state**:

~~~kotlin
var notes by mutableStateOf(listOf("Ghi chú A"))

// Tạo giá trị List mới, thay vì thay đổi lén bên trong:
notes = notes + "Ghi chú B"
~~~

**Không đồng nhất “biến Kotlin thay đổi” với “Compose quan sát được thay đổi”.** Compose theo dõi những state có hợp đồng observable phù hợp. Các thay đổi của object mutable thông thường được giữ bên trong một `State` có thể vẫn không được phát hiện nếu bản thân `State.value` không đổi.

### 2.2. Một state có thể có nhiều nơi đọc

Một `State<Boolean>` điều khiển trạng thái loading có thể được đọc ở cả nút Lưu và progress indicator. Khi nó thay đổi, Compose có thể đánh dấu những **recomposition scope** đọc giá trị đó là cần cập nhật. Điều này không có nghĩa mọi Composable trong toàn ứng dụng chắc chắn chạy lại; cũng không bảo đảm một số lượng lần gọi cố định.

~~~mermaid
flowchart LR
    Click[Người dùng bấm Lưu] --> Event[onSave event]
    Event --> VM[ViewModel / use case]
    VM --> State[UiState mới]
    State -->|Observable state| Compose[Composable đọc state]
    Compose --> Frame[Giao diện hiển thị mới]
~~~

Một Composable nên **mô tả kết quả** dựa trên state. Nó không nên cố tự “điều khiển” việc chạy lại bằng các lệnh cập nhật View cũ hoặc gọi tác vụ mạng mỗi khi hàm được đánh giá.

## 3. Ai nên sở hữu từng loại state?

Chọn nơi đặt state bằng hai câu hỏi: **ai dùng state này?** và **state phải sống qua sự kiện vòng đời nào?**

| Loại state | Ví dụ | Nơi sở hữu đề xuất | Điều cần lưu ý |
|---|---|---|---|
| **UI element state** | Menu mở, checkbox chỉ dùng cục bộ, trạng thái ẩn/hiện mật khẩu. | `remember` trong Composable phù hợp. | Chỉ giữ khi composition tương ứng còn tồn tại. |
| **UI state nhỏ cần khôi phục** | Chuỗi tìm kiếm đang nhập, bộ lọc và lựa chọn tab. | `rememberSaveable` hoặc `SavedStateHandle` theo owner. | Chỉ cho dữ liệu nhỏ, có thể lưu qua Bundle/Saver; không phải database. |
| **Screen UI state** | Danh sách ghi chú, loading/error, trạng thái save. | `ViewModel`/state holder nhận dữ liệu từ repository. | Không giữ Activity, View hoặc đối tượng Compose như nguồn dữ liệu chính. |
| **Nghiệp vụ bền vững** | Ghi chú đã lưu, ảnh đính kèm, hàng đợi chờ sync. | Repository, Room hoặc file storage phù hợp. | Cần transaction, migration, phân biệt lưu local với sync server. |
| **Thông tin phiên người dùng** | Token truy cập được cấp sau đăng nhập. | Lớp quản lý phiên và lưu trữ bảo mật thích hợp. | Không đưa secret vào `rememberSaveable`, route arguments hoặc mã nguồn. |
| **Công việc nền** | Upload ghi chú khi có mạng. | Scheduler/WorkManager và repository bền vững. | Không gắn cam kết hoàn tất với việc Composable còn hiển thị. |

**Ví dụ:** Nếu người dùng nhấn “Lưu” và app chỉ thay `remember { mutableStateOf(noteText) }`, dữ liệu có thể biến mất khi màn hình bị loại khỏi composition hoặc tiến trình bị kết thúc. Nếu nút Lưu đã thông báo thành công, phải dựa vào một **thao tác lưu bền vững thực sự** theo hợp đồng sản phẩm, không chỉ thay state hiển thị.

### 3.1. Dữ liệu nào cần chia sẻ?

Một trạng thái ở cấp Composable có thể được nâng lên (hoist) khi nhiều thành phần dùng chung. Nhưng **đừng đưa toàn bộ trạng thái cục bộ vào một ViewModel toàn ứng dụng**. Việc mở một menu ở màn hình A không nên khiến màn hình B bị ràng buộc vào trạng thái đó.

Với ứng dụng gồm nhiều màn hình, có thể đặt screen state trong ViewModel có scope màn hình hoặc navigation graph; data state tại repository; state cục bộ ngắn hạn ở Composable. Cách phân chia này giúp Compose lẫn luồng kiểm thử rõ ràng.

## 4. State hoisting và luồng dữ liệu một chiều

**State hoisting** là việc chuyển nơi sở hữu state lên cấp đủ cao để những thành phần cần sử dụng có thể nhận cùng một giá trị. Composable con nhận **value** và **event callback**, thay vì tự giấu state nghiệp vụ bên trong.

### 4.1. Stateful và stateless Composable

~~~kotlin
@Composable
fun SearchField(
    query: String,
    onQueryChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = query,
        onValueChange = onQueryChange,
        modifier = modifier,
        label = { Text("Tìm kiếm") }
    )
}

@Composable
fun SearchPanel() {
    var query by rememberSaveable { mutableStateOf("") }
    SearchField(
        query = query,
        onQueryChange = { query = it }
    )
}
~~~

`SearchField` không cần biết state đến từ `rememberSaveable`, ViewModel hay một bài test. Nó chỉ biểu diễn tham số `query` và gửi event khi giá trị thay đổi. `SearchPanel` giữ state vì đó là phạm vi đủ cho ví dụ.

**Quy tắc nhận biết:** một child được thiết kế tốt thường có API dạng `value: T` và `onValueChange: (T) -> Unit`. Khi nghiệp vụ phải kiểm tra quyền hoặc đồng bộ dữ liệu, callback nên chuyển sang use case/ViewModel thay vì nhét logic mạng vào `SearchField`.

### 4.2. Không có hai “nguồn sự thật” mâu thuẫn

Một lỗi thường gặp:

~~~kotlin
@Composable
fun BadSearchField(queryFromViewModel: String) {
    var query by remember { mutableStateOf(queryFromViewModel) }
    TextField(value = query, onValueChange = { query = it })
}
~~~

Nếu `queryFromViewModel` thay đổi từ ngoài, local `query` có thể giữ giá trị cũ vì `remember` không khởi tạo lại mỗi lần tham số thay đổi. Cần **xác định một owner**: hoặc child nhận state và callback từ bên ngoài, hoặc local state được reset theo một ID/kịch bản có chủ đích.

Với editor, có thể cần **draft riêng** không cập nhật ngay vào tài liệu đã lưu. Khi đó phân biệt minh bạch `persistedNote` và `editingDraft`, cùng quy tắc khởi tạo, lưu, bỏ thay đổi và phát hiện conflict. Đây không phải hai nguồn chân lý cùng loại mà là hai **trạng thái có vai trò khác nhau**.

### 4.3. Luồng UDF cho màn hình ghi chú

~~~mermaid
flowchart TB
    User[Nhập nội dung / Nhấn Lưu] --> Events[onTextChange / onSave]
    Events --> Holder[ViewModel / state holder]
    Holder --> UseCase[SaveNote use case]
    UseCase --> Repository[NotesRepository]
    Repository --> Room[Room: note + pending sync]
    Room -->|Flow dữ liệu| Repository
    Repository -->|Flow / kết quả| Holder
    Holder -->|StateFlow UiState| UI[Compose: đọc state + render]
~~~

Luồng “UI phát event → state holder cập nhật state → Compose render lại” đơn giản hóa việc dự đoán và kiểm thử. **Side effect** như ghi database nằm ở nơi có trách nhiệm, không chạy do một lần recomposition tình cờ.

## 5. `remember`, `rememberSaveable` và vòng đời của state

### 5.1. `remember` chỉ lưu trong composition tương ứng

~~~kotlin
@Composable
fun ExpandableHelp() {
    var expanded by remember { mutableStateOf(false) }
    Column {
        TextButton(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Xem hướng dẫn")
        }
        if (expanded) {
            Text("Hướng dẫn sử dụng tính năng")
        }
    }
}
~~~

`remember` bảo toàn giá trị qua recomposition của call site khi nó vẫn thuộc composition với identity tương ứng. Nó **không phải lưu trữ bền vững** và không hứa sống qua mọi thay đổi cấu hình hoặc khi màn hình bị tháo khỏi UI tree.

Đừng hiểu “remember” là cache bất biến toàn app. Khi Composable rời composition, state gắn với vị trí đó có thể bị bỏ. Điều này là mong đợi đối với một popover, không phù hợp với ghi chú quan trọng chưa được lưu.

### 5.2. `rememberSaveable` cho state UI nhỏ

~~~kotlin
@Composable
fun DraftInput() {
    var text by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = text,
        onValueChange = { text = it },
        label = { Text("Bản nháp ngắn") }
    )
}
~~~

`rememberSaveable` sử dụng cơ chế **saved instance state** của host và `SaveableStateRegistry` để khôi phục các giá trị tương thích (hoặc có `Saver`) trong những tình huống hệ thống hỗ trợ. Đây là lựa chọn tốt cho chuỗi nhập liệu nhỏ; **không bảo đảm khôi phục sau mọi cách app bị đóng, force-stop hoặc crash** và không nên lưu dữ liệu lớn vì có các giới hạn truyền trạng thái của Android.

Không lưu `Bitmap` lớn, hàng nghìn entity, private key hoặc token vào `rememberSaveable`. Nếu bản nháp phải chắc chắn tồn tại sau process death hoặc cần khôi phục nhiều ngày sau, **autosave/draft storage** là một yêu cầu riêng.

### 5.3. Giá trị tùy biến có thể cần Saver

Đối tượng lưu được phải theo những kiểu mà hệ thống lưu trạng thái hỗ trợ hoặc có `Saver` chuyển đổi sang dạng lưu được. Ví dụ một data class phức tạp chứa file handle, Context hoặc coroutine scope không thể tự động được lưu bền vững bằng `rememberSaveable`.

Hãy ưu tiên lưu **ID đơn giản** trong saved state rồi khôi phục domain object từ repository. Điều này còn giúp xử lý trường hợp object đã bị xóa, user đổi tài khoản hoặc dữ liệu đã thay đổi trong lúc ứng dụng không hoạt động.

### 5.4. `remember(key)` để kiểm soát vòng đời giá trị

~~~kotlin
@Composable
fun NoteEditor(noteId: String, initialText: String) {
    var draft by remember(noteId) { mutableStateOf(initialText) }
    TextField(value = draft, onValueChange = { draft = it })
}
~~~

Đổi `noteId` khiến giá trị được nhớ với key cũ không còn dùng cho call site mới và state được khởi tạo lại. Tuy nhiên, **việc cập nhật `initialText` mà không đổi `noteId` không tự cập nhật draft**, vì đây là bản nháp riêng. Dự án thật cần chính sách “người dùng đang nhập thì dữ liệu server thay đổi” để tránh ghi đè nháp hoặc âm thầm bỏ cập nhật.

Nếu draft cần khôi phục khi đổi cấu hình, hãy cân nhắc `rememberSaveable` với input/key phù hợp và cơ chế saveable; nếu cần bảo toàn qua nhiều phiên làm việc, dùng repository.

## 6. ViewModel, StateFlow và thu thập theo vòng đời Android

Một màn hình có dữ liệu mạng/database nên tách **screen state** khỏi view. ViewModel có thể quan sát repository, chuyển dữ liệu thành `UiState` và phát ra `StateFlow`. Compose **không cần nắm DAO, Retrofit hoặc WorkManager** để render danh sách.

### 6.1. Hợp đồng cơ bản

~~~kotlin
data class Note(
    val id: String,
    val text: String,
    val pendingSync: Boolean
)

data class NotesUiState(
    val loading: Boolean = true,
    val notes: List<Note> = emptyList(),
    val errorMessage: String? = null
)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun saveLocally(text: String)
}
~~~

`NotesUiState` phân biệt màn hình **loading**, danh sách thật sự rỗng và lỗi. Nếu chỉ dùng `List<Note>` với giá trị ban đầu rỗng, UI dễ hiển thị “Chưa có ghi chú” trước khi database trả dữ liệu.

### 6.2. ViewModel điều phối state và tác vụ lưu

~~~kotlin
class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    val uiState: StateFlow<NotesUiState> =
        repository.observeNotes()
            .map { notes ->
                NotesUiState(loading = false, notes = notes)
            }
            .catch { error ->
                emit(
                    NotesUiState(
                        loading = false,
                        errorMessage = "Không đọc được ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState()
            )

    fun saveDraft(text: String) {
        if (text.isBlank()) return
        viewModelScope.launch {
            // Production cần có trạng thái saving/error, chống lưu trùng
            // và báo thành công chỉ sau khi repository thực sự ghi xong.
            repository.saveLocally(text)
        }
    }
}
~~~

Đây là **khung dạy kiến trúc**, chưa có handling đầy đủ cho lỗi ghi, validation và transaction. `saveDraft` cần báo lỗi/thành công theo hợp đồng thật; không nên nuốt exception trong `viewModelScope` hoặc giả định thao tác bất đồng bộ luôn thành công.

`SharingStarted.WhileSubscribed(5_000)` là lựa chọn minh họa: khi không còn collector, upstream có thể dừng sau timeout cấu hình; khi có subscriber trở lại, flow sẽ hoạt động theo chính sách. **Không suy ra rằng ViewModel hay database bị hủy** chỉ vì collector UI tạm dừng.

### 6.3. Compose quan sát StateFlow theo lifecycle

~~~kotlin
@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onSave = { text -> viewModel.saveDraft(text) }
    )
}
~~~

`collectAsStateWithLifecycle()` thuộc thư viện `androidx.lifecycle:lifecycle-runtime-compose` trên Android; nó thu thập flow theo lifecycle owner và ngưỡng trạng thái phù hợp, thường là `STARTED`. Khi lifecycle xuống dưới ngưỡng, việc collection được dừng; khi trở lại, collection có thể bắt đầu lại và nhận state hiện hành.

Không nên đặt `collectAsState()` không quan tâm lifecycle cho mọi nguồn dữ liệu Android một cách vô điều kiện nếu luồng làm công việc tốn tài nguyên khi màn hình không hiển thị. Với state chỉ dùng ở Compose trên nền tảng khác, cơ chế thu thập có thể khác; bài này tập trung Android.

### 6.4. UI thuần, không ghi database trong lúc render

~~~kotlin
@Composable
fun NotesScreen(
    state: NotesUiState,
    onSave: (String) -> Unit
) {
    var draft by rememberSaveable { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = draft,
            onValueChange = { draft = it },
            label = { Text("Nội dung ghi chú") },
            modifier = Modifier.testTag("note-input")
        )

        Button(
            onClick = { onSave(draft) },
            enabled = draft.isNotBlank()
        ) {
            Text("Lưu trên thiết bị")
        }

        when {
            state.loading -> CircularProgressIndicator()
            state.errorMessage != null -> Text(state.errorMessage)
            state.notes.isEmpty() -> Text("Chưa có ghi chú")
            else -> LazyColumn {
                items(state.notes, key = { it.id }) { note ->
                    Text(
                        if (note.pendingSync)
                            "Chờ đồng bộ: " + note.text
                        else note.text
                    )
                }
            }
        }
    }
}
~~~

Ví dụ này giả định các import Compose Material, foundation, lazy list, lifecycle và `testTag` tương ứng. Nó chỉ mô tả UI; **nút chưa tự xóa draft sau khi lưu thành công**, vì ViewModel hiện chưa công bố kết quả lưu. Đây là một điểm cần bổ sung trong dự án thật: UI chỉ xóa draft **sau tín hiệu lưu thành công**, không phải ngay khi callback onSave được gọi.

Khi một màn hình chuyển sang màn hình khác, ViewModel được scope theo navigation destination/Activity tương ứng. ViewModel thường sống qua thay đổi cấu hình nhưng **không phải nơi lưu bền vững qua process death**. Ghi chú đã xác nhận lưu nên nằm trong repository và có migration theo phiên bản app.

## 7. Recomposition diễn ra như thế nào?

**Composition** là quá trình Compose chạy các hàm Composable để xây dựng và ghi nhớ mô tả UI. Khi một observable state đã được đọc trong một phần composition thay đổi, Compose có thể **invalidate** những scope liên quan rồi thực hiện **recomposition** để cập nhật UI.

### 7.1. Recomposition không phải gọi lại mọi thứ từ đầu

Hãy tưởng tượng:

~~~kotlin
@Composable
fun NoteDashboard(
    noteCount: Int,
    username: String
) {
    Column {
        Text("Xin chào, $username")
        NoteCounter(noteCount)
    }
}

@Composable
fun NoteCounter(count: Int) {
    Text("Số ghi chú: $count")
}
~~~

Nếu dữ liệu chỉ đổi `noteCount`, Compose có thể bỏ qua những lời gọi con khi đầu vào và các điều kiện tối ưu hóa cho phép, thay vì vẽ lại mọi thành phần không bị ảnh hưởng. **Không dựa vào một số lần gọi Composable cố định**: trình biên dịch, runtime, trạng thái của tham số và cấu trúc composition ảnh hưởng việc scope nào được recompose hoặc skipped.

Đặc điểm cần nhớ:

- Recomposition có thể xảy ra **nhiều lần**, bị trì hoãn, bị gộp hoặc bị hủy nếu một frame khác trở nên phù hợp hơn.
- Compose cố gắng **bỏ qua (skip)** các phần không cần cập nhật khi có đủ điều kiện; điều kiện thực tế phụ thuộc stability và tối ưu hóa compiler/runtime.
- **Thứ tự và số lần gọi Composable không phải hợp đồng nghiệp vụ**.
- Không được dùng một lần gọi Composable để biểu diễn đúng một request mạng, analytics event, transaction hoặc điều hướng.

### 7.2. Lỗi nguy hiểm: side effect ngay trong thân Composable

~~~kotlin
@Composable
fun BadNoteHeader(noteId: String, analytics: Analytics) {
    analytics.trackScreenOpened(noteId) // Sai vị trí
    Text("Ghi chú: $noteId")
}
~~~

Nếu Compose gọi lại hàm khi dữ liệu thay đổi, analytics có thể bị ghi nhiều lần. Ngay cả khi hàm hiện tại *thường* được skip, đó không phải bảo đảm ngữ nghĩa. Mọi thao tác gây tác động ra bên ngoài việc mô tả UI cần **event handler, effect API hoặc lớp nghiệp vụ** phù hợp.

Ngược lại, tính toán thuần túy để hiển thị là hợp lý:

~~~kotlin
@Composable
fun NoteTitle(title: String) {
    Text(title.trim())
}
~~~

`trim()` không có side effect bên ngoài. Nếu tính toán đắt, có thể cân nhắc `remember` theo key và đo hiệu năng, không cần đưa mọi biểu thức nhỏ vào cache.

### 7.3. Việc đọc state ở đâu có ý nghĩa

Compose theo dõi các lần đọc snapshot state theo scope. Nếu một state được đọc ở Composable cha, cha có thể cần recomposition dù chỉ một child thực sự hiển thị giá trị đó. Khi cần tối ưu UI phức tạp, cân nhắc **để state được đọc ở nơi nhỏ nhất phù hợp** hoặc trì hoãn việc đọc giá trị ở phase thích hợp theo hướng dẫn Compose.

Đây là một lựa chọn hiệu năng **sau khi đã có vấn đề đo được**; đừng xây cây Composable phức tạp chỉ để “ép Compose skip”, vì code khó bảo trì đôi khi tốn kém hơn vài lần tính toán đơn giản.

## 8. Identity, key, stability và mutable collection

### 8.1. Identity của Composable quyết định state được gắn vào đâu

Compose xác định các vị trí trong cây composition để ghi nhớ state. Khi danh sách thay đổi thứ tự, nếu không có **key ổn định**, trạng thái cục bộ của item có thể bị gắn nhầm theo vị trí.

~~~kotlin
@Composable
fun NoteRows(notes: List<Note>) {
    LazyColumn {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            NoteRow(note)
        }
    }
}
~~~

`note.id` phải là **duy nhất và ổn định** trong danh sách. Các key dùng cho Lazy layout cần tuân thủ điều kiện lưu trạng thái của Compose/Android khi có yêu cầu khôi phục. Không dùng một giá trị random tạo mới ở mỗi render và không dựa vào chỉ số của phần tử khi danh sách có thể thêm/xóa/sắp xếp lại.

Một ví dụ rủi ro: item A ở vị trí 0 có checkbox mở; sau khi thêm item Z vào đầu danh sách, A chuyển sang vị trí 1. Nếu identity gắn với vị trí, state checkbox có thể “đi theo” item sai. Key theo ID giúp Compose giữ đúng state của item tương ứng.

### 8.2. Stability không phải chứng chỉ bất biến dữ liệu

Compose có cơ chế suy luận **stability** cho kiểu tham số để hỗ trợ tối ưu recomposition. Một kiểu có thể được Compose coi là stable/immutable theo hợp đồng và thông tin compiler. Tuy vậy:

- Không được dùng `@Stable` hoặc `@Immutable` chỉ như “mẹo ép nhanh” khi dữ liệu bên trong thực tế mutable không thông báo thay đổi.
- Một `data class` có thuộc tính `val` nhưng chứa `MutableList` vẫn có thể che sự thay đổi trong danh sách.
- Không giả định mọi kiểu từ thư viện bên ngoài đều được compiler nhận diện ổn định như mong muốn.
- Với state mô hình nghiệp vụ, ưu tiên immutable data và phát **giá trị mới** qua `StateFlow`/Compose state khi cập nhật.

Ví dụ nên tránh:

~~~kotlin
data class BadUiState(val items: MutableList<Note>)

// Nếu sửa items.add(...), không nhất thiết có emission/state notification.
~~~

Thay bằng:

~~~kotlin
data class NotesUiStateSnapshot(val notes: List<Note>)

// Tại state holder: phát UiState mới với List giá trị mới.
// MutableStateFlow cần cập nhật .value hoặc .update phù hợp.
~~~

`List` trong Kotlin là interface chỉ đọc, **không tự bảo đảm implementation bất biến sâu**; cần giữ quy ước không mutate lén shared list. Nếu thật sự cần danh sách mutable được Compose quan sát, dùng snapshot collection và xác định rõ owner của nó.

### 8.3. Tránh tối ưu premature

Nếu mọi input bất biến, recomposition theo nhu cầu thường đủ nhanh. Chỉ thêm `remember` cho các tính toán tốn kém, `derivedStateOf` khi tần suất dữ liệu đổi cao hơn tần suất UI thật sự cần cập nhật, hoặc tối ưu key/list item khi profile chỉ ra vấn đề.

**Không dùng log đếm số lần Composable chạy như một tiêu chí đúng/sai duy nhất.** Điều quan trọng là UI nhất quán với state, hành động không bị lặp và thời gian render đáp ứng mục tiêu thiết bị.

## 9. Side effect là gì và tại sao phải có API riêng?

Một **side effect** là thao tác thay đổi thứ gì đó bên ngoài quá trình mô tả UI thuần túy: ví dụ bắt đầu coroutine tải dữ liệu, đăng ký broadcast receiver, ghi analytics, di chuyển focus, điều khiển snackbar hoặc liên kết đối tượng không thuộc Compose.

Nơi thực hiện side effect phụ thuộc **thời điểm**, **phạm vi sở hữu** và **điều kiện hủy/khởi động lại**.

| Nhu cầu | API hoặc cách làm | Khi nào dùng | Rủi ro nếu dùng sai |
|---|---|---|---|
| Gọi nghiệp vụ khi user bấm nút. | `onClick` → ViewModel/use case. | **Event trực tiếp của người dùng**. | Chuyển vào thân Composable có thể gọi nhiều lần. |
| Chạy coroutine khi Composable xuất hiện hoặc key đổi. | **`LaunchedEffect`**. | Effect bất đồng bộ gắn với composition. | Key sai làm khởi chạy lại, hủy hoặc giữ dữ liệu cũ. |
| Chạy coroutine từ callback UI. | **`rememberCoroutineScope`**. | Snackbar, animation/focus gắn UI khi click. | Dùng để upload dài hạn làm mất việc khi UI rời composition. |
| Đăng ký và giải phóng observer/listener. | **`DisposableEffect`**. | Resource cần init/dispose đúng lifetime. | Không dọn gây leak và callback trùng. |
| Đồng bộ trạng thái mới sang object không phải Compose sau commit. | **`SideEffect`**. | Cập nhật thuộc tính analytics/SDK theo state UI. | Dùng để gọi mạng mỗi recomposition gây spam. |
| Giữ callback/value mới mà không restart effect dài hạn. | **`rememberUpdatedState`**. | Timer/observer tồn tại theo một key ổn định. | Closure cũ dùng dữ liệu/hành động đã lỗi thời. |
| Chuyển nguồn bất đồng bộ thành Compose State. | **`produceState`**. | Kết nối dữ liệu từ API/callback có lifetime gắn UI. | Không cleanup subscription, khởi tạo lại quá nhiều. |
| Chuyển các lần đọc snapshot state thành Flow. | **`snapshotFlow`**. | Quan sát scroll/state Compose trong coroutine. | Thu thập snapshot không đúng scope hoặc spam event. |
| Tạo state dẫn xuất khi có lợi về hiệu năng. | **`derivedStateOf`**. | Tránh UI cập nhật quá thường xuyên vì input đổi liên tục. | Dùng mọi nơi khiến code phức tạp và tốn overhead. |

**Không có effect API nào biến công việc bất đồng bộ thành “chạy dù app bị kết thúc”.** Các effect trong Compose gắn với composition; công việc nền bền vững cần thiết kế ở repository/scheduler và tuân theo Android OS.

## 10. LaunchedEffect: khởi chạy, restart và cancellation

### 10.1. Effect có key

~~~kotlin
@Composable
fun NoteDetails(
    noteId: String,
    focusRequester: FocusRequester
) {
    LaunchedEffect(noteId, focusRequester) {
        // Minh họa hành động UI khi mở một note/target mới.
        focusRequester.requestFocus()
    }
    OutlinedTextField(
        value = noteId,
        onValueChange = {},
        modifier = Modifier.focusRequester(focusRequester),
        readOnly = true
    )
}
~~~

`LaunchedEffect(noteId, focusRequester)` chạy khi bước vào composition và **hủy rồi chạy lại** nếu một key được đánh giá là thay đổi. Khi call site bị loại khỏi composition, coroutine gắn với effect bị hủy. Ví dụ chỉ minh họa focus; ứng dụng thực tế cần biết đúng thời điểm UI focusable và có thể đặt focus requester theo vòng đời Composable.

Một số lựa chọn key:

| Key | Ý nghĩa | Lưu ý |
|---|---|---|
| `LaunchedEffect(noteId)` | Effect cần chạy lại khi tài liệu thay đổi. | Không làm lại vì tham số không liên quan thay đổi. |
| `LaunchedEffect(Unit)` | Effect sống theo **một lần tham gia composition của call site**. | Nếu view rời rồi trở lại, có thể chạy lại; không phải “một lần suốt đời app”. |
| `LaunchedEffect(state)` | Restart mỗi khi toàn bộ state key đổi. | Dễ quá rộng; loading, text hoặc nhiều field đổi gây hủy/restart không cần thiết. |
| `LaunchedEffect(lifecycleOwner)` | Effect gắn owner và được restart nếu owner thay. | Hữu ích khi kết nối lifecycle cụ thể, vẫn cần điều kiện bên trong đúng. |

**Không đặt một `data class UiState` chứa hàng chục trường làm key chỉ để thực hiện một hành động dựa vào `noteId`.** Hãy chọn key phản ánh đúng identity của công việc.

### 10.2. Chống gọi mạng lặp do recomposition

Ví dụ không nên:

~~~kotlin
@Composable
fun BadDetails(viewModel: DetailsViewModel, noteId: String) {
    viewModel.load(noteId) // Không nên gọi side effect trong thân Composable.
    Text("Đang tải...")
}
~~~

Một cải thiện cho luồng gắn màn hình:

~~~kotlin
@Composable
fun DetailsRoute(viewModel: DetailsViewModel, noteId: String) {
    LaunchedEffect(viewModel, noteId) {
        viewModel.onNoteSelected(noteId)
    }

    val state by viewModel.uiState.collectAsStateWithLifecycle()
    DetailsContent(state)
}
~~~

`DetailsViewModel` và `DetailsContent` là lớp/Composable giả định. ViewModel vẫn cần **chống tải trùng**, cancel request cũ hoặc chọn kết quả đúng khi noteId đổi nhanh. Có thể tốt hơn nếu ViewModel nhận `noteId` từ `SavedStateHandle`/route và tự quan sát repository theo ID; khi đó không cần dùng effect của UI để khởi tạo dữ liệu nghiệp vụ.

**LaunchedEffect không bảo đảm “request chỉ chạy đúng một lần trong đời app”.** Khi màn hình rời composition hoặc key đổi, effect có thể khởi chạy lại. Phần nghiệp vụ quan trọng phải idempotent hoặc dựa vào nguồn dữ liệu có thẩm quyền.

### 10.3. Cancellation là một phần của hợp đồng

Nếu effect đang chờ `delay()` hoặc hàm suspend hỗ trợ cancellation, khi key đổi hoặc Composable rời composition, task có thể bị hủy. Các callback API bên ngoài không nhất thiết tự hủy chỉ vì coroutine bị cancel; adapter phải thực hiện cleanup/hủy đăng ký theo SDK thực tế.

Đừng bắt `CancellationException` rồi biến thành lỗi chung hoặc cố tiếp tục một request không còn phù hợp. Với công việc tải dữ liệu UI, cancellation thường là **hành vi mong muốn**; với thao tác lưu đã xác nhận, cần tổ chức tại tầng dữ liệu để không bị mất khi màn hình đóng.

## 11. DisposableEffect và SideEffect: hai loại tác động khác nhau

### 11.1. DisposableEffect cho tài nguyên cần dọn

Ví dụ theo dõi sự kiện lifecycle của owner đang được cung cấp:

~~~kotlin
@Composable
fun LifecycleAwarePreview(
    onStartPreview: () -> Unit,
    onStopPreview: () -> Unit
) {
    val lifecycleOwner = LocalLifecycleOwner.current
    val currentOnStart by rememberUpdatedState(onStartPreview)
    val currentOnStop by rememberUpdatedState(onStopPreview)

    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> currentOnStart()
                Lifecycle.Event.ON_STOP -> currentOnStop()
                else -> Unit
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)

        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
        }
    }
}
~~~

`DisposableEffect(lifecycleOwner)` đăng ký một observer khi effect được áp dụng; khi key thay đổi hoặc call site rời composition, `onDispose` được gọi để **tháo observer**. Hai `rememberUpdatedState` giúp observer đang tồn tại dùng callback mới nhất mà không phải đăng ký lại chỉ vì lambda đổi.

Đoạn code minh họa cơ chế observer; một camera preview thật còn cần xử lý trạng thái lifecycle hiện hành khi đăng ký, quyền truy cập, resource bị chiếm và stop/release theo API cụ thể. Không thể kết luận camera được giải phóng chỉ vì listener Lifecycle bị gỡ.

**Đặt key đúng:** nếu đăng ký phụ thuộc vào ID tài nguyên hoặc một đối tượng SDK mới, key cũng phải phản ánh sự thay đổi đó. Nếu dùng key quá ít, resource cũ có thể không được thay; nếu dùng key quá nhiều, effect bị hủy/đăng ký lại liên tục.

### 11.2. SideEffect sau khi composition thành công

Giả sử một analytics SDK cần biết phân nhóm người dùng đang hiển thị:

~~~kotlin
@Composable
fun UserProfileHeader(
    userType: String,
    analytics: Analytics
) {
    SideEffect {
        analytics.setUserType(userType)
    }
    Text("Nhóm tài khoản: $userType")
}
~~~

`SideEffect` được chạy **sau mỗi composition/recomposition thành công** của call site thích hợp, để đồng bộ thông tin ra một object không thuộc Compose. Vì nó có thể chạy nhiều lần, `setUserType` nên là thao tác **an toàn khi lặp/idempotent**.

**Không dùng `SideEffect { analytics.logPurchase() }` để ghi nhận giao dịch.** Mỗi lần UI được recompose có thể tạo thêm event. Giao dịch thực tế phải được ghi ở event handler/use case với ID và quy tắc idempotency thích hợp.

### 11.3. Chọn giữa hai API

- Cần **đăng ký listener rồi hủy** khi màn hình rời? Dùng `DisposableEffect`.
- Cần **đồng bộ thuộc tính mới nhất** ra một SDK sau khi Compose commit UI? Cân nhắc `SideEffect`.
- Cần **gọi hàm suspend** khi vào composition hoặc key đổi? `LaunchedEffect`.
- Cần **thực hiện nghiệp vụ khi người dùng click**? Callback → ViewModel/use case là đường mặc định, không phải bất kỳ effect nào.

## 12. rememberCoroutineScope và rememberUpdatedState

### 12.1. Coroutine bắt đầu từ hành động người dùng

`LaunchedEffect` dùng cho một effect được ràng buộc bởi composition/key. Còn khi người dùng bấm nút và cần gọi hàm suspend thuộc **UI**, `rememberCoroutineScope()` cung cấp một scope phù hợp để khởi động coroutine từ callback.

~~~kotlin
@Composable
fun HelpWithSnackbar() {
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { padding ->
        Button(
            modifier = Modifier.padding(padding),
            onClick = {
                scope.launch {
                    snackbarHostState.showSnackbar(
                        "Nội dung được lưu trên thiết bị khi bạn bấm Lưu."
                    )
                }
            }
        ) {
            Text("Xem hướng dẫn")
        }
    }
}
~~~

Scope từ `rememberCoroutineScope` được hủy khi call site không còn thuộc composition. Đặc điểm này phù hợp với snackbar, animation hoặc thao tác UI mà không cần tồn tại sau khi màn hình đóng.

**Không dùng scope này để bảo đảm ghi database và upload hoàn tất sau khi người dùng rời màn hình.** Với nghiệp vụ, `onClick` nên gọi ViewModel/use case và có cơ chế ghi bền vững, lỗi, thử lại phù hợp. Có thể vẫn dùng coroutine UI để **chờ hiển thị phản hồi** từ một thao tác đã được giao cho tầng có trách nhiệm, nhưng không biến scope giao diện thành hệ thống job nền.

### 12.2. Callback mới nhất trong effect có key ổn định

Giả sử một màn hình chờ đủ thời gian rồi gọi `onTimeout`. Nếu callback từ Composable cha thay đổi trong khi bộ đếm đang chạy, ta muốn dùng callback mới nhất nhưng **không restart** thời gian chờ.

~~~kotlin
@Composable
fun TimeoutPrompt(
    onTimeout: () -> Unit
) {
    val currentOnTimeout by rememberUpdatedState(onTimeout)

    LaunchedEffect(Unit) {
        delay(2_000)
        currentOnTimeout()
    }
}
~~~

`rememberUpdatedState` cập nhật value mà coroutine dài hạn đang đọc, trong khi `LaunchedEffect(Unit)` vẫn có key không đổi. **Không dùng `LaunchedEffect(onTimeout)` chỉ để lấy callback mới**, vì mỗi lambda mới có thể làm effect bị hủy và đếm lại từ đầu.

Ngược lại, nếu thay đổi một **task identity** thật sự cần khởi động lại thời gian (ví dụ chuyển ghi chú hoặc phiên đăng nhập), phải đưa identity đó vào key. `rememberUpdatedState` không phải cách che đi một thay đổi mà nghiệp vụ cần xử lý.

### 12.3. Nhận biết stale capture

Một lambda trong coroutine có thể “nhớ” giá trị tại thời điểm effect bắt đầu. Nếu effect chỉ chạy một lần nhưng dữ liệu được cập nhật, coroutine có thể tiếp tục sử dụng tham số đã cũ.

Chọn một trong hai hướng có chủ đích:

- **Thay đổi dữ liệu nghĩa là task mới:** đưa dữ liệu/ID vào key để effect cancel và restart.
- **Task không đổi nhưng callback/value mới nhất phải được dùng:** dùng `rememberUpdatedState` hoặc cơ chế cập nhật subscription tương đương.

Quyết định phải dựa vào ngữ nghĩa công việc, không chỉ dựa vào việc đoạn mã đã hết cảnh báo compiler.

## 13. produceState, snapshotFlow và derivedStateOf

Ba API này giải quyết ba tình huống khác nhau; dùng lẫn sẽ làm luồng state khó hiểu.

### 13.1. produceState: dữ liệu bất đồng bộ thành Compose State

`produceState` tạo một Compose `State` và chạy một producer gắn với composition. Producer có thể thu thập Flow, đợi hàm suspend hoặc kết nối callback với cleanup khi phù hợp.

~~~kotlin
@Composable
fun rememberOnlineState(
    connectivityFlow: Flow<Boolean>
): State<Boolean?> =
    produceState<Boolean?>(
        initialValue = null,
        key1 = connectivityFlow
    ) {
        connectivityFlow.collect { online ->
            value = online
        }
    }
~~~

Giá trị `null` ở ví dụ nghĩa là “chưa nhận trạng thái đầu tiên”, không tự ý coi chưa biết là offline. Nếu `connectivityFlow` đổi instance/key, producer cũ bị hủy và producer mới chạy lại.

**Trên màn hình Android, đối với `StateFlow`/`Flow` từ ViewModel, ưu tiên `collectAsStateWithLifecycle()`** thay vì viết lại một adapter với `produceState` khi không có nhu cầu đặc biệt. `produceState` hữu ích nếu cần tích hợp một nguồn khác theo lifecycle composition và kiểm soát conversion cụ thể.

Với API callback không phải Flow, producer có thể dùng `awaitDispose { unregisterListener(...) }` khi thích hợp. Phải đăng ký/hủy đối xứng; không để callback của object SDK tiếp tục cập nhật `value` sau khi call site đã bị loại khỏi composition.

### 13.2. snapshotFlow: từ snapshot state sang Kotlin Flow

Khi muốn quan sát giá trị Compose state từ coroutine, `snapshotFlow` ghi nhận những snapshot state được đọc trong block và phát giá trị khi kết quả thay đổi theo ngữ nghĩa so sánh của nó.

Ví dụ chỉ ghi analytics khi người dùng **đi từ đầu danh sách sang phần đã cuộn qua item đầu**:

~~~kotlin
@Composable
fun NotesListWithScrollMetric(
    notes: List<Note>,
    analytics: Analytics
) {
    val listState = rememberLazyListState()

    LaunchedEffect(listState, analytics) {
        snapshotFlow {
            listState.firstVisibleItemIndex > 0
        }
            .distinctUntilChanged()
            .filter { it }
            .collect {
                analytics.trackScrolledPastFirstItem()
            }
    }

    LazyColumn(state = listState) {
        items(notes, key = { it.id }) { note ->
            Text(note.text)
        }
    }
}
~~~

Nếu UI rời composition, effect bị hủy; khi quay lại, collection mới có thể phát lại trạng thái hiện hành. **Ví dụ này thống kê sự kiện UI theo phiên xuất hiện, không phải bảo đảm chính xác một lần trong toàn bộ vòng đời người dùng.** Nếu analytics phải đúng một lần theo nghiệp vụ, lưu event ID và thực hiện deduplication ở tầng phù hợp.

Trong block của `snapshotFlow`, hãy **đọc snapshot state thuần túy**, không thực hiện side effect hoặc sửa state. Nó cũng không được hiểu là luồng ghi lại mọi biến cố trung gian: nếu nhiều thay đổi xảy ra nhanh và kết quả cuối so sánh bằng nhau, người thu thập có thể không nhận một event riêng cho từng thay đổi.

### 13.3. derivedStateOf: chỉ cập nhật khi kết quả thực sự cần đổi

Giả sử vị trí cuộn thay đổi liên tục, nhưng nút “Lên đầu” chỉ cần bật khi đã qua item đầu.

~~~kotlin
@Composable
fun ScrollToTopContent(notes: List<Note>) {
    val listState = rememberLazyListState()
    val showScrollToTop by remember(listState) {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }

    Box {
        LazyColumn(state = listState) {
            items(notes, key = { it.id }) { note ->
                Text(note.text)
            }
        }

        if (showScrollToTop) {
            Text("Đã cuộn qua phần đầu danh sách")
        }
    }
}
~~~

`derivedStateOf` giúp tạo state dẫn xuất với chính sách theo dõi dependency, hữu ích khi **đầu vào thay đổi thường xuyên hơn kết quả mà UI quan tâm**. Nó có overhead và không tự có lợi cho mọi phép tính.

Ví dụ **không cần** `derivedStateOf`:

~~~kotlin
// Phép nối nhỏ, phụ thuộc trực tiếp vào hai giá trị đã có:
val fullName = firstName + " " + lastName
~~~

Đừng bọc từng chuỗi, biểu thức cộng nhỏ hoặc phép so sánh đơn giản trong `derivedStateOf` chỉ vì nghĩ rằng mọi dữ liệu dẫn xuất đều phải cache. Chỉ tối ưu khi đã xác định nhu cầu và kiểm chứng qua công cụ đo.

### 13.4. So sánh nhanh các hướng dữ liệu

| Hướng | API | Hình dung đúng |
|---|---|---|
| **Flow / coroutine → Compose State** | `collectAsStateWithLifecycle`, `produceState` khi phù hợp. | Dữ liệu bất đồng bộ được trình bày như state để Composable đọc. |
| **Compose snapshot State → Flow** | `snapshotFlow`. | Giá trị của snapshot state được quan sát trong coroutine, hữu ích cho analytics hoặc xử lý stream. |
| **Snapshot state → derived snapshot state** | `derivedStateOf`. | State dẫn xuất cho UI với kiểm soát invalidation. |
| **Event người dùng → nghiệp vụ** | `onClick`/`onValueChange` → ViewModel. | Không cần effect nếu đã có một event cụ thể. |

## 14. Xử lý navigation, snackbar và “event chỉ một lần”

### 14.1. Vì sao một flag có thể gây điều hướng lặp?

Ví dụ sai:

~~~kotlin
@Composable
fun BadSaveScreen(
    state: NotesUiState,
    navigateBack: () -> Unit
) {
    if (!state.loading && state.notes.isNotEmpty()) {
        navigateBack() // Side effect trong composition.
    }
}
~~~

Lần recomposition hoặc khôi phục UI có thể thực hiện lệnh điều hướng lại. Ngoài ra, “danh sách không rỗng” không có nghĩa vừa lưu xong ghi chú hiện tại.

### 14.2. Sự kiện đồng bộ và bất đồng bộ cần chính sách riêng

**Điều hướng trực tiếp** do người dùng nhấn vào một item thường đơn giản nhất:

~~~kotlin
@Composable
fun NoteRow(
    note: Note,
    onOpenNote: (String) -> Unit
) {
    Text(
        text = note.text,
        modifier = Modifier.clickable { onOpenNote(note.id) }
    )
}
~~~

Host/nav layer sở hữu `NavController` và truyền `onOpenNote` xuống; domain/data layer không tự gọi `navigate()`. Dùng ID ổn định thay vì chuyển cả entity lớn.

**Điều hướng sau một thao tác bất đồng bộ** cần kết quả rõ ràng: ViewModel có thể công bố một dòng event UI tạm thời và route Composable thu thập trong `LaunchedEffect` phù hợp, hoặc giữ một state “đã lưu, chờ người dùng xác nhận” nếu sự kiện phải tồn tại qua việc app dừng.

~~~kotlin
@Composable
fun SaveResultListener(
    events: Flow<SaveUiEvent>,
    onSavedNavigateBack: () -> Unit,
    snackbarHostState: SnackbarHostState
) {
    val currentNavigate by rememberUpdatedState(
        onSavedNavigateBack
    )

    LaunchedEffect(events, snackbarHostState) {
        events.collect { event ->
            when (event) {
                SaveUiEvent.Saved -> currentNavigate()
                is SaveUiEvent.Failed ->
                    snackbarHostState.showSnackbar(event.message)
            }
        }
    }
}
~~~

Ví dụ giả định:

~~~kotlin
sealed interface SaveUiEvent {
    data object Saved : SaveUiEvent
    data class Failed(val message: String) : SaveUiEvent
}
~~~

**Các đoạn này minh họa cơ chế, chưa xác định chính sách giao event khi màn hình STOPPED.** Nếu dùng `SharedFlow` không replay, event có thể không được nhận khi collector vắng; nếu replay, có thể điều hướng lặp khi đăng ký lại. Dự án cần quyết định event được phép mất hay phải được xử lý đúng một lần, và khi cần bảo đảm giao/khôi phục thì dùng state có acknowledgment hoặc một hàng đợi sự kiện do state holder quản lý.

Nếu muốn chỉ xử lý event khi lifecycle STARTED, tích hợp `repeatOnLifecycle` ở owner phù hợp hoặc công cụ Android cung cấp; vẫn cần giải quyết **semantics của event delivery**, không chỉ đổi API collection.

### 14.3. Snackbar không phải bằng chứng dữ liệu đã lưu

Hiển thị `snackbarHostState.showSnackbar("Đã lưu")` ngay trong click handler trước khi coroutine ghi Room xong có thể nói sai sự thật. Phải phân biệt:

- **Save requested:** người dùng yêu cầu lưu.
- **Local commit succeeded:** repository đã ghi bền vững, có thể hiển thị “Đã lưu trên thiết bị”.
- **Pending sync:** dữ liệu chờ gửi khi có điều kiện.
- **Server acknowledged:** bản ghi được server chấp nhận, mới hiển thị “Đã đồng bộ”.

Một side effect UI như snackbar chỉ nên được khởi động **sau tín hiệu nghiệp vụ phù hợp**. Nếu màn hình không còn hiển thị, việc hiển thị snackbar có thể bỏ qua; điều quan trọng là trạng thái lưu vẫn có thể đọc lại từ repository.

## 15. Compose không thay thế vòng đời Android hoặc tác vụ nền

### 15.1. Ba vòng đời riêng cần phân biệt

| Vòng đời | Chủ sở hữu | Điều bị ảnh hưởng |
|---|---|---|
| **Composition** | Compose runtime và vị trí call site. | `remember`, `LaunchedEffect`, `DisposableEffect`, một số scope UI. |
| **Lifecycle của Android owner** | Activity, Fragment hoặc navigation back-stack entry theo cấu hình. | Thu thập Flow theo STARTED/RESUMED, ViewModel scope, quyền và UI visibility. |
| **Nghiệp vụ bền vững/tác vụ nền** | Repository/database, WorkManager và OS. | Ghi offline, pending queue, retry, đồng bộ sau khi UI đóng khi được OS cho phép. |

Một Composable có thể bị loại khỏi composition vì điều hướng, trong khi Activity vẫn hoạt động. Một ViewModel có thể sống qua thay đổi cấu hình nhưng không qua process death. Một bản ghi Room vẫn tồn tại dù cả Composable và ViewModel đã bị hủy. **Chọn đúng lifetime cho mỗi trách nhiệm.**

### 15.2. WorkManager và offline-first

Với ứng dụng ghi chép, một quy trình đúng có thể là:

1. Người dùng nhấn Lưu, gửi event tới ViewModel.
2. Repository ghi dữ liệu vào Room và đánh dấu `pendingSync` bằng transaction phù hợp.
3. UI quan sát dữ liệu local và cho biết “Đã lưu trên thiết bị”.
4. Tầng data/scheduler lên lịch WorkManager cho công việc **có thể trì hoãn** và cần kết nối mạng.
5. Worker đọc hàng đợi từ Room, lấy credential runtime phù hợp, gửi bản ghi với idempotency/revision và cập nhật kết quả.
6. Khi UI mở lại, ViewModel quan sát repository và render state mới; không chờ callback từ `LaunchedEffect` cũ.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Compose UI
    participant V as ViewModel
    participant D as Repository / Room
    participant W as WorkManager Worker
    participant S as Backend
    U->>C: Bấm Lưu
    C->>V: onSave(draft)
    V->>D: saveLocally + pendingSync
    D-->>V: Local commit thành công
    D-->>C: Flow cập nhật trạng thái local
    Note over C,V: Màn hình có thể đóng hoặc recompose
    D->>W: Đã yêu cầu xử lý sync theo policy
    W->>D: Đọc mục pending
    W->>S: Gửi revision + auth
    S-->>W: ACK hoặc lỗi
    W->>D: Cập nhật đúng revision
    D-->>C: Khi UI hoạt động: render state mới
~~~

Sơ đồ diễn đạt trách nhiệm, không yêu cầu Room trực tiếp gọi Worker. Thường tầng data/use case gọi một `SyncScheduler` implementation dùng WorkManager. Nếu WorkManager đang có unique work chờ hoặc đang chạy, thiết kế phải bảo đảm các mục pending mới **được xử lý ở đợt phù hợp**, chứ không chỉ tin một lần enqueue là đủ.

### 15.3. Không chạy công việc nền bền vững bằng effect UI

Sai mục đích:

~~~kotlin
@Composable
fun BadSyncScreen(repository: NotesRepository) {
    LaunchedEffect(Unit) {
        while (true) {
            // Sai: màn hình tự giữ vòng lặp đồng bộ dài hạn.
            delay(5_000)
            // gọi server hoặc upload từ đây...
        }
    }
}
~~~

Rời composition hủy effect; Android có thể đình chỉ app khi nền. Đối với đồng bộ cần bền vững, **lưu ý định nghiệp vụ vào database và chọn cơ chế OS được hỗ trợ**. WorkManager không bảo đảm chạy chính xác một thời điểm hay chạy bất chấp mọi giới hạn pin/mạng; thiết kế phải chấp nhận trì hoãn.

### 15.4. Quyền truy cập và SDK gốc

Compose có thể hiển thị UI xin quyền hoặc gọi Activity Result API thông qua launcher phù hợp. Nhưng **permission không được quyết định bằng việc một Composable được recompose**. Việc xin quyền nên xuất phát từ hành động người dùng, có kiểm tra trạng thái hiện hành, giải thích và xử lý từ chối/thu hồi.

~~~kotlin
@Composable
fun ImagePickerButton(
    onImagePicked: (Uri) -> Unit
) {
    val currentOnImagePicked by rememberUpdatedState(onImagePicked)
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri ->
        if (uri != null) currentOnImagePicked(uri)
    }

    Button(onClick = { picker.launch("image/*") }) {
        Text("Đính kèm ảnh")
    }
}
~~~

Mẫu này minh họa Activity Result trong Compose; ứng dụng thực tế có thể ưu tiên **Photo Picker** bằng contract phù hợp để giảm quyền truy cập thư viện ảnh. Không mặc định URI từ `GetContent` có quyền đọc lâu dài sau mọi lần app khởi động lại; ảnh cần dùng trong hàng đợi offline có thể phải được sao chép vào vùng lưu trữ do app quản lý hoặc dùng cách giữ quyền được API hỗ trợ.

Không gọi `picker.launch()` trực tiếp trong thân Composable: nó có thể lặp lại khi recompose. Launcher có lifetime gắn với composition; nếu kết quả đến sau khi người dùng chuyển màn hình, cần chính sách điều phối qua state holder hoặc data layer.

## 16. Kiểm thử state, recomposition và side effect

### 16.1. Kiểm thử UI bằng Compose Test

Compose cung cấp semantics tree để kiểm thử những gì người dùng có thể tương tác, thay vì phụ thuộc trực tiếp vào chi tiết nội bộ của cây composition. Ví dụ kiểm tra ô nhập và event Lưu của `NotesScreen`:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class NotesScreenTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun saveButtonSendsLatestDraft() {
        var capturedText: String? = null

        composeRule.setContent {
            NotesScreen(
                state = NotesUiState(loading = false),
                onSave = { text -> capturedText = text }
            )
        }

        composeRule.onNodeWithTag("note-input")
            .performTextInput("Ghi chú thử nghiệm")

        composeRule.onNodeWithText("Lưu trên thiết bị")
            .performClick()

        composeRule.runOnIdle {
            assertEquals("Ghi chú thử nghiệm", capturedText)
        }
    }
}
~~~

Ví dụ cần thư viện Compose UI test, AndroidX test runner, JUnit, các import và cấu hình instrumented test thích hợp. Nó chứng minh **event ở màn hình** mang nội dung mới nhất; **không chứng minh dữ liệu đã được ghi trong Room** vì callback ở đây chỉ ghi một biến của bài test.

Hãy dùng các loại test riêng cho từng trách nhiệm:

| Tầng/đặc điểm | Phép thử | Điều chứng minh |
|---|---|---|
| **Composable stateless** | Compose UI test với state giả. | Rendering của loading/empty/error, click event và accessibility semantics. |
| **UI state hoisting** | Test nhập liệu, parent cập nhật state, child render lại. | Child phản ánh đầu vào; không giữ bản sao state lỗi thời. |
| **ViewModel + StateFlow** | Unit test với fake repository và coroutine test dispatcher. | Chuyển trạng thái, kết quả bất đồng bộ, handling lỗi và dữ liệu đến đảo thứ tự. |
| **Effect theo key** | Test thay `noteId` hoặc remove call site; quan sát behavior. | Không gọi tác vụ không cần thiết, hủy/restart đúng ngữ nghĩa. |
| **DisposableEffect** | Fake listener đếm register/unregister. | Đăng ký/hủy cân đối khi key/owner đổi hoặc UI biến mất. |
| **Room/repository** | Integration test DAO, migration, concurrency. | Transaction và dữ liệu offline đúng; không chỉ đúng màn hình. |
| **WorkManager** | WorkManager test hỗ trợ + thiết bị thật. | Scheduling/constraints/retry theo chính sách, không hứa chạy đúng thời điểm. |
| **Permission/Activity Result** | UI/instrumented test và thử trên thiết bị. | Cho phép/từ chối, thay đổi vòng đời, kết quả picker và quyền URI. |

### 16.2. Kiểm thử khi recomposition xảy ra nhiều lần

Một bài test hiệu quả cần **ép state thay đổi liên tục** rồi kiểm tra:

1. UI hiển thị giá trị cuối đúng với state.
2. Số request nghiệp vụ không tăng chỉ vì state loading, theme hoặc kích thước màn hình đổi.
3. Không có callback từ effect đã bị hủy tiếp tục ghi vào state thuộc màn hình cũ.
4. Những item có ID ổn định không bị gắn nhầm state khi danh sách đổi thứ tự.
5. Không có vòng lặp state kiểu “composition cập nhật state → recompose → cập nhật state”.

**Đừng viết test phụ thuộc trực tiếp vào con số recomposition “chính xác ba lần”.** Compose có thể thay đổi chiến lược tối ưu giữa phiên bản compiler/runtime; test nên xác nhận hợp đồng người dùng và tác dụng phụ có chủ đích.

### 16.3. Recomposition và hiệu năng: đo trước, sửa sau

Khi có giật khung hình, các hướng điều tra gồm:

- Android Studio **Layout Inspector** và công cụ kiểm tra composition/recomposition khi phiên bản công cụ hỗ trợ.
- **System Trace/Perfetto** để xem thời gian frame và công việc ở main thread.
- Macrobenchmark hoặc benchmark phù hợp để so sánh startup, scroll và animation.
- Kiểm tra có gọi I/O, parse ảnh, query database hoặc tính toán tốn kém trực tiếp trong Composable không.
- Kiểm tra Lazy list: key ổn định, item quá nặng, thay toàn bộ object không cần thiết.
- Kiểm tra Flow/state phát thay đổi quá dày và có thật sự cần hiển thị mọi giá trị không.

Một màn hình “recompose nhiều” **không đồng nghĩa luôn chậm**; vấn đề là có khối lượng công việc tốn kém làm ảnh hưởng thời gian frame hay không. Không dùng annotation stability hoặc cache như một cách che đi việc thiết kế sai luồng dữ liệu.

### 16.4. Thử vòng đời và process recreation

Với ứng dụng ngoại tuyến, cần test ít nhất các chuỗi:

~~~text
Nhập draft → xoay máy → tiếp tục nhập → Lưu → kiểm tra dữ liệu cục bộ
Lưu local → đóng màn hình → mất mạng → mở lại → thấy pendingSync
Đang tải → chuyển màn hình → response về muộn → không cập nhật UI cũ
Đang cuộn → thêm item đầu danh sách → item identity/state không nhầm
Lưu local → tiến trình bị hệ thống kết thúc → mở lại → đọc đúng Room
Token hết hạn → WorkManager retry có kiểm soát → không báo đã đồng bộ sai
~~~

`rememberSaveable` chỉ hỗ trợ một phần của quá trình khôi phục state giao diện; để khẳng định không mất ghi chú cần kiểm tra repository thật và kịch bản ứng dụng khởi động từ trạng thái tiến trình mới.

## 17. Những lỗi thường gặp trong Compose

| Mẫu lỗi | Hậu quả | Cách tiếp cận đúng |
|---|---|---|
| Gọi API hoặc analytics trực tiếp trong thân `@Composable`. | Recomposition có thể gọi lại, gây request/event trùng. | Event handler, effect API hoặc use case theo trách nhiệm. |
| Dùng `mutableListOf` rồi `add()` như thể là snapshot state. | UI không biết dữ liệu đã thay đổi. | Snapshot collection hoặc List bất biến qua observable state. |
| Child tự `remember(valueFromParent)` mà không đồng bộ với parent. | UI giữ giá trị cũ, hai nguồn sự thật. | State hoisting; reset theo key rõ hoặc draft semantics riêng. |
| Dùng `remember` cho ghi chú đã xác nhận lưu. | Dữ liệu biến mất khi composition kết thúc. | Repository/Room và trạng thái đồng bộ bền vững. |
| Dùng `rememberSaveable` cho Bitmap lớn hoặc token. | Vượt giới hạn saved state hoặc rò thông tin. | File/database cho dữ liệu lớn; lưu trữ bảo mật phù hợp cho credential. |
| Gọi `LaunchedEffect(uiState)` cho mọi tác vụ. | Restart liên tục vì field không liên quan. | Chọn key theo identity công việc, hoặc event handler phù hợp. |
| Dùng `LaunchedEffect(Unit)` như cơ chế “chỉ chạy một lần mãi mãi”. | Màn hình rời rồi trở lại vẫn có thể chạy lần mới. | Nghiệp vụ idempotent hoặc đặt logic ở scope phù hợp. |
| Không cleanup callback/lifecycle listener. | Rò object, nhiều callback trùng. | `DisposableEffect` với `onDispose`, hủy đăng ký đúng resource. |
| Hiển thị snackbar từ body Composable khi `state.saved == true`. | Snackbar bị lặp, nhất là khi khôi phục state. | Event có chính sách giao nhận hoặc ack state rõ. |
| Dùng `SideEffect` để gửi thanh toán/ghi dữ liệu. | Tác vụ có thể chạy mỗi successful recomposition. | Use case có idempotency và xác nhận nghiệp vụ. |
| Chọn `rememberUpdatedState` khi đáng lẽ phải restart theo document ID. | Effect tiếp tục task cho tài liệu cũ. | Đưa document ID vào key; dùng updated state chỉ cho callback/value mới. |
| Dùng `derivedStateOf` cho mọi biểu thức đơn giản. | Tăng overhead, khó đọc hơn. | Tính trực tiếp, chỉ dùng derived state khi có vấn đề tần suất/đo đạc. |
| Dùng item index/random làm key trong danh sách động. | State của item nhảy sang phần tử khác. | ID ổn định, duy nhất, phù hợp saveable state. |
| Luôn collect Flow mà không xét Lifecycle Android. | Tiếp tục công việc tốn tài nguyên khi UI dừng. | `collectAsStateWithLifecycle` hoặc điều phối lifecycle tương ứng. |
| Upload dài hạn trong `LaunchedEffect` hoặc `rememberCoroutineScope`. | Rời UI là công việc có thể bị hủy. | Pending queue + WorkManager/background API đúng OS. |
| Cập nhật `StateFlow` từ nhiều source bằng list mutable dùng chung. | Race, UI không phát hiện thay đổi hoặc dữ liệu sai. | Immutable snapshot, concurrency control và state holder có owner. |
| Chỉ đo số lần recomposition mà không đo frame time. | Tối ưu nhầm chỗ. | Profile công việc thực, rendering và chi phí I/O/main thread. |

## 18. Quy trình quyết định trước khi viết một effect

Khi sắp thêm một `LaunchedEffect` hoặc `DisposableEffect`, hãy tự hỏi theo thứ tự:

1. **Đây có thật là side effect không?** Nếu chỉ tạo chuỗi hoặc tính tổng để hiển thị, dùng biểu thức thuần.
2. **Có phải hành động trực tiếp của người dùng?** Nếu có, dùng callback như `onClick`; nghiệp vụ chuyển cho ViewModel/use case.
3. **Nó cần sống bao lâu?** Theo item Composable, màn hình, ViewModel, session hay phải tồn tại qua process death?
4. **Điều gì khiến nó cần restart?** Document ID, lifecycle owner, instance SDK hay không có gì? Đây là cơ sở chọn key.
5. **Có tài nguyên phải giải phóng?** Listener/observer/callback/receiver cần đăng ký và tháo đối xứng.
6. **Nếu Composable biến mất giữa chừng thì sao?** Cần cancel, giữ draft, hay tiếp tục bằng repository/worker?
7. **Có thể chạy lặp không?** Analytics/event hay thao tác tính phí có idempotency và event identity chưa?
8. **Có thể test được không?** Fake dependency để đếm request, thử đổi key hoặc dispose, xác nhận UI sau state update.

### Bảng chọn nhanh

| Bài toán | Giải pháp đầu tiên nên cân nhắc |
|---|---|
| TextField cập nhật khi nhập. | `value` + `onValueChange` với state hoisting. |
| Mở/đóng menu cục bộ. | `remember`; `rememberSaveable` nếu cần khôi phục nhỏ. |
| Danh sách Room thay đổi. | Repository Flow → ViewModel StateFlow → `collectAsStateWithLifecycle`. |
| Bấm Lưu ghi chú. | Callback → ViewModel/use case → Room; UI render trạng thái kết quả. |
| Hiển thị snackbar sau click UI thuần. | `rememberCoroutineScope` + `SnackbarHostState`. |
| Tự scroll đến item khi ID đích đổi. | `LaunchedEffect(targetId)` + `LazyListState`. |
| Đăng ký listener SDK theo lifecycle view. | `DisposableEffect`; cleanup chính xác trong `onDispose`. |
| Cập nhật thuộc tính SDK sau composition. | `SideEffect` nếu thao tác lặp an toàn. |
| Coroutine dài cần callback mới, không restart. | `rememberUpdatedState`. |
| Thu thập trạng thái Compose để phân tích scroll. | `snapshotFlow` trong effect có owner/key rõ. |
| Tạo giá trị ngưỡng từ scroll position liên tục. | `derivedStateOf` khi có ích cho hiệu năng. |
| Đồng bộ ngoại tuyến sau khi đóng màn hình. | Room/pending queue + WorkManager theo OS, không dùng effect UI. |

## 19. Bài tập tình huống: màn hình ghi chú ngoại tuyến bị gửi lặp

**Đề bài:** một nhóm phát triển app Android có màn hình Compose gồm ô nhập, nút Lưu, danh sách ghi chú và chỉ báo đồng bộ. Sau khi thêm trạng thái loading, nhóm thấy API lưu ghi chú bị gọi **nhiều lần khi xoay màn hình hoặc quay lại màn hình**.

Đoạn mã ban đầu được rút gọn:

~~~kotlin
@Composable
fun ProblemScreen(
    viewModel: NotesViewModel,
    noteId: String
) {
    var text by remember { mutableStateOf("") }

    if (text.isNotBlank()) {
        viewModel.saveDraft(text) // Sai: gọi khi render.
    }

    val state by viewModel.uiState.collectAsStateWithLifecycle()
    TextField(value = text, onValueChange = { text = it })
    Text("Có " + state.notes.size + " ghi chú")
}
~~~

**Yêu cầu thực hiện:**

1. Chỉ ra **hai vấn đề**: thao tác lưu trong thân Composable và lifetime không phù hợp của draft.
2. Tách màn hình thành `NotesRoute` nhận ViewModel và `NotesScreen` nhận state + event callbacks.
3. Chuyển thao tác lưu sang **nút Lưu**; ViewModel thực hiện transaction Room và công bố saving/saved/error rõ.
4. Chọn `rememberSaveable` cho draft ngắn khi cần giữ qua tái tạo UI, hoặc thiết kế autosave bền vững nếu draft quan trọng.
5. Giải thích tại sao `LaunchedEffect(text) { saveDraft(text) }` **không phải cách sửa đúng**: gõ mỗi ký tự sẽ restart/sinh thao tác lưu, khó kiểm soát race và lỗi.
6. Nếu noteId đổi, xác định cách khởi tạo draft mới mà không ghi đè bản nháp chưa lưu của ghi chú cũ.
7. Thiết kế hàng đợi sync khi offline bằng repository/Room và WorkManager; tách “lưu local” khỏi “server ACK”.
8. Viết test Compose đảm bảo mỗi lần bấm Lưu phát một event theo thao tác, không phát khi loading state thay đổi.
9. Viết test ViewModel với fake repository: save lỗi, save thành công, nhấn hai lần nhanh và kết quả mạng đến không đúng thứ tự.
10. Viết test integration xác minh hai lần gửi một revision không tạo hai bản ghi trên server hoặc data layer.

### Gợi ý kiến trúc để tự đối chiếu

~~~mermaid
flowchart LR
    Input[Compose TextField] -->|onValueChange| Draft[Draft state]
    Draft -->|Click Save| Event[onSave]
    Event --> VM[ViewModel]
    VM --> Repo[NotesRepository]
    Repo --> Room[Room: Note + pendingSync]
    Room -->|Flow| VM
    VM -->|UiState| Screen[Compose rendering]
    Room --> Worker[WorkManager sync]
    Worker --> Server[Backend]
~~~

**Tiêu chí nghiệm thu:** nhập 10 ký tự không tự tạo 10 request lưu; chỉ khi bấm Lưu, nghiệp vụ mới ghi. Recomposition do progress, theme hoặc dữ liệu danh sách không tạo lần lưu mới. Sau khi local commit thành công UI mới báo “Đã lưu trên thiết bị”. Nếu người dùng đóng màn hình, bản ghi đã lưu vẫn tồn tại và có trạng thái pending sync; khi mạng trở lại, hệ thống xử lý theo chính sách OS với idempotency.

Không cần chứng minh bằng việc khóa hoàn toàn recomposition. **Một màn hình có thể recompose nhiều lần nhưng vẫn hoàn toàn đúng** nếu side effect được đặt đúng owner.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao gọi `repository.save(note)` ngay trong thân `@Composable` có thể sai, ngay cả khi hiện tại màn hình dường như chỉ recompose một lần?

**Câu 2.** Khi nào `remember` phù hợp hơn `rememberSaveable`? Có nên dùng một trong hai làm nguồn lưu duy nhất cho ghi chú đã xác nhận không?

**Câu 3.** Child `SearchField` giữ local query khởi tạo từ tham số `query` của parent. Parent thay query sau khi người dùng nhấn “Xóa bộ lọc”, nhưng child vẫn hiện giá trị cũ. Thiết kế nào khắc phục?

**Câu 4.** Một danh sách ghi chú dùng `items(notes)` không có key và các item có state mở/đóng chi tiết. Sau khi sắp xếp lại, checkbox của một item bị chuyển sang item khác. Cần sửa gì?

**Câu 5.** `LaunchedEffect(noteId)` đang chờ tải chi tiết, người dùng chọn noteId mới rồi rời màn hình. Coroutine cũ sẽ được xử lý theo nguyên tắc nào? Điều gì phải làm nếu SDK chỉ có callback không hủy được?

**Câu 6.** Tại sao `DisposableEffect` phải có `onDispose`? Việc bỏ qua cleanup của listener SDK có thể gây lỗi gì?

**Câu 7.** Một effect cần đợi 3 giây rồi gọi callback mới nhất, nhưng thay callback không được reset thời gian. Nên phối hợp những API nào?

**Câu 8.** Phân biệt `collectAsStateWithLifecycle`, `snapshotFlow` và `derivedStateOf` theo hướng dữ liệu và mục đích.

**Câu 9.** Vì sao UI nên hiển thị “Đã lưu trên thiết bị” sau Room commit nhưng chưa được hiển thị “Đã đồng bộ” trước server ACK? Compose có tự giải quyết idempotency không?

**Câu 10.** Một app đang upload video bằng `rememberCoroutineScope.launch`. Khi user chuyển màn hình, upload có thể dừng. Cần tái thiết kế ra sao và WorkManager có hứa chạy đúng giờ không?

### Gợi ý tự đối chiếu

1. Composable có thể chạy lại hoặc bị hủy/skip; số lần render không phải số lần thực hiện nghiệp vụ. Chỉ gọi lưu từ event/use case có quản lý idempotency, không phải trong body.
2. `remember` cho UI state ngắn trong composition; `rememberSaveable` cho state nhỏ có thể khôi phục qua cơ chế saved state. Cả hai không thay database/file storage cho ghi chú bền vững.
3. State hoisting: parent là owner query, child nhận `value` và `onValueChange`; nếu là draft riêng thì cần policy reset theo key hoặc xử lý dữ liệu ngoài.
4. Đặt key ổn định/duy nhất theo `note.id` trong Lazy list, không dùng chỉ số/random khi danh sách đổi thứ tự.
5. Effect bị hủy và restart khi key đổi; rời composition sẽ hủy effect. Adapter callback phải hỗ trợ hủy/cleanup hoặc loại bỏ kết quả đã lỗi thời theo ID.
6. Để tháo listener/receiver và tránh callback trùng, leak, cập nhật view đã mất; `onDispose` chạy khi effect rời composition hoặc key đổi.
7. `LaunchedEffect(Unit)` hoặc key phản ánh task lifetime, kết hợp `rememberUpdatedState(onTimeout)` để đọc callback mới nhất mà không restart vì lambda đổi.
8. `collectAsStateWithLifecycle`: Flow → Compose State theo Android lifecycle; `snapshotFlow`: Compose snapshot state → Flow; `derivedStateOf`: snapshot state → state dẫn xuất để giảm cập nhật không cần thiết khi có lợi.
9. Hai thời điểm xác nhận khác nhau; repository/worker/backend phải quản lý revision, retry và idempotency. Compose chỉ render state đúng từ nguồn.
10. Upload cần cơ chế nền phù hợp (với tệp và API cụ thể có thể cân nhắc WorkManager hoặc các giải pháp do OS cung cấp), ghi hàng đợi bền vững và kiểm soát auth/retry. WorkManager dành cho công việc có thể trì hoãn, **không bảo đảm chạy đúng thời điểm**.

## 21. Tài liệu học thêm và kết luận

Các nguồn chính thức nên tra cứu theo phiên bản Android/Compose mà dự án đang sử dụng:

- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — State hoisting](https://developer.android.com/develop/ui/compose/state-hoisting)
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects)
- [Android Developers — Lifecycle of composables](https://developer.android.com/develop/ui/compose/lifecycle)
- [Android Developers — Mental model](https://developer.android.com/develop/ui/compose/mental-model)
- [Android Developers — Phases of Jetpack Compose](https://developer.android.com/develop/ui/compose/phases)
- [Android Developers — Performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices)
- [Android Developers — Use ViewModel with Compose](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Collect Flow in a lifecycle-aware manner](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)

**Phạm vi ví dụ:** các đoạn Kotlin minh họa trong bài có thể lược bỏ import, dependency Gradle, cấu hình DI, xử lý lỗi, test runner hoặc integration details để tập trung vào khái niệm. Các API thuộc Compose, Lifecycle và Kotlin có thể có yêu cầu phiên bản khác nhau. Khi triển khai, cần kiểm tra tài liệu của phiên bản đang dùng và chạy thử trên thiết bị Android mục tiêu; không biến đoạn code giảng dạy thành giả định nó là ứng dụng production hoàn chỉnh.

**Kết luận:** Compose hoạt động tốt nhất khi **state có một owner rõ ràng**, Composable **mô tả UI từ state**, còn **side effect được thực hiện theo event và lifetime thích hợp**. Recomposition không phải lỗi cần triệt tiêu, mà là một phần cơ chế cập nhật giao diện; lỗi phát sinh khi nghiệp vụ được buộc vào số lần render. `remember` và `rememberSaveable` giải quyết state UI ngắn hạn; ViewModel/StateFlow cấp screen state; repository/Room giữ dữ liệu bền vững; WorkManager hoặc API hệ điều hành thích hợp hỗ trợ công việc nền. Chọn đúng key, cancellation, cleanup và chiến lược event sẽ giúp ứng dụng Android có thể kiểm thử, khôi phục và đồng bộ ổn định dù người dùng xoay máy, rời màn hình hoặc mất mạng.
