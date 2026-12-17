# Khôi phục trạng thái nhỏ bằng saved state thay vì lưu cả đối tượng lớn

Hãy tưởng tượng bạn đang viết ứng dụng ghi chú Android bằng **Kotlin và Jetpack Compose**. Bạn mở danh sách hàng trăm ghi chú, nhập từ khóa tìm kiếm, chọn một ghi chú rồi chuyển sang ứng dụng khác. Android có thể hủy tiến trình của ứng dụng khi cần bộ nhớ. Khi người dùng quay lại, giao diện nên nhớ **từ khóa và ghi chú đang chọn**, sau đó tải lại nội dung thật từ nơi lưu trữ. Không cần sao chép toàn bộ danh sách ghi chú vào saved state.

Đây là chủ đề của bài **“Khôi phục trạng thái nhỏ bằng saved state thay vì lưu cả đối tượng lớn”**, thuộc chương **Vòng đời và phục hồi** của lộ trình **Android Application Development**. Cách thiết kế này đặc biệt hữu ích khi màn hình kết hợp **ViewModel, StateFlow, Room**, cơ chế offline-first và tác vụ nền với **WorkManager**.

> **Quy tắc thực hành:** Saved state chỉ nên giữ *thông tin nhỏ cần thiết để dựng lại màn hình*: ID, bộ lọc, tab đang chọn, vị trí cuộn hoặc một phần nhập liệu ngắn. Dữ liệu nghiệp vụ quan trọng và có thể lớn nên được lưu tại tầng dữ liệu bền vững rồi đọc lại.

## 1. Bạn sẽ học được gì?

Sau bài này, bạn có thể:

1. Phân biệt **recomposition**, thay đổi cấu hình, hủy Activity và **system-initiated process death**.
2. Chọn đúng giữa `remember`, `rememberSaveable`, `ViewModel`, `SavedStateHandle` và lưu trữ bền vững bằng Room/DataStore.
3. Lưu từ khóa tìm kiếm và ID ghi chú bằng saved state mà không ghi toàn bộ danh sách hoặc đối tượng chứa nhiều dữ liệu vào `Bundle`.
4. Khôi phục màn hình Compose từ các khóa nhỏ kết hợp `Flow` dữ liệu của Room.
5. Hiểu giới hạn dung lượng, vòng đời và độ tin cậy của saved state.
6. Kiểm thử khôi phục màn hình đúng tình huống, kể cả khi hệ thống tạo lại tiến trình.

## 2. Vấn đề thực tế: điều gì thực sự cần khôi phục?

Giả sử một màn hình hiển thị 2.000 ghi chú, mỗi ghi chú gồm tiêu đề, nội dung, ảnh đính kèm và metadata. Người dùng:

- Nhập từ khóa tìm kiếm `"Compose"`.
- Chọn ghi chú có ID `42L`.
- Cuộn danh sách đến phần tử thứ 15.
- Mở giao diện xem chi tiết.
- Rời ứng dụng trong một lúc.

Nếu Android hủy tiến trình rồi khôi phục lại màn hình, bạn cần khôi phục **ngữ cảnh điều hướng và tương tác**, không nhất thiết giữ một bản sao của 2.000 ghi chú trong saved state.

| Thông tin | Lưu ở đâu phù hợp? | Vì sao? |
| --- | --- | --- |
| Từ khóa tìm kiếm ngắn `"Compose"` | `SavedStateHandle` nếu dùng để tính trạng thái trong ViewModel | Chỉ là một chuỗi nhỏ, đủ để lọc lại dữ liệu. |
| ID ghi chú được chọn `42L` | `SavedStateHandle` hoặc navigation argument | Có thể tìm lại ghi chú từ nguồn dữ liệu. |
| Tab đang chọn | `rememberSaveable` nếu chỉ phục vụ logic giao diện | Giá trị `Int`/`String` nhỏ, không cần đưa vào ViewModel. |
| Vị trí cuộn danh sách | State của thành phần Compose hỗ trợ saver, ví dụ `rememberLazyListState()` | Chỉ cần vị trí/index và offset, không cần sao chép danh sách. |
| 2.000 ghi chú và ảnh | Room / lưu trữ tệp / repository | Dữ liệu lớn, phải còn sau khi app mở lại. |
| Bản nháp người dùng cần giữ chắc chắn | Room hoặc nơi lưu bền vững phù hợp | Saved state không có bảo đảm lưu lâu dài. |
| Trạng thái tác vụ đồng bộ nền | WorkManager/repository/database | Không thuộc trạng thái khôi phục của một màn hình. |

Một lỗi thiết kế thường gặp là đưa cả đối tượng ghi chú, danh sách kết quả hoặc ảnh vào `rememberSaveable`/`SavedStateHandle` “cho chắc”. Việc đó có thể làm tăng chi phí tuần tự hóa, khiến trạng thái bị cũ so với database và gây lỗi `TransactionTooLargeException`.

## 3. Hiểu những loại “mất trạng thái” trên Android

Cùng là màn hình “xuất hiện lại”, nhưng nguyên nhân khác nhau dẫn đến cơ chế phục hồi khác nhau.

| Tình huống | Điều gì xảy ra? | Cơ chế thường phù hợp |
| --- | --- | --- |
| **Compose recomposition** | Một phần UI được gọi lại để cập nhật nội dung; Activity/tiến trình vẫn sống. | `remember` hoặc state từ ViewModel vẫn còn. |
| **Đổi cấu hình** (ví dụ xoay thiết bị) | Activity có thể bị hủy rồi tạo lại; tiến trình thường còn. | ViewModel được giữ qua configuration change; `rememberSaveable` hỗ trợ UI state. |
| **Tạm rời màn hình/đi nền** | Activity chuyển trạng thái vòng đời, có thể bị dừng. | ViewModel còn trong khi owner chưa bị hủy vĩnh viễn; Room giữ dữ liệu bền vững. |
| **Hệ thống hủy tiến trình khi app ở nền** | Bộ nhớ tiến trình, ViewModel và `remember` mất; Android có thể tạo lại task/Activity từ trạng thái đã lưu. | `rememberSaveable`, `SavedStateHandle` cho dữ liệu nhỏ; Room để tải dữ liệu thật. |
| **Người dùng đóng hẳn task, force-stop, gỡ ứng dụng hoặc thiết bị khởi động lại** | Task và trạng thái tạm có thể không còn, hoặc dữ liệu ứng dụng bị xóa khi gỡ/cài lại. | Không trông đợi saved state; dùng lưu trữ bền vững nếu dữ liệu phải tồn tại. |

**Điểm mấu chốt:** `ViewModel` giúp giữ trạng thái trong thay đổi cấu hình, nhưng **không sống sót qua cái chết của tiến trình**. `SavedStateHandle` có thể cung cấp lại một phần dữ liệu nhỏ khi một ViewModel mới được tạo, nếu Android đã lưu trạng thái cho task đó và có đường khôi phục phù hợp.

### 3.1. Saved state không phải cơ sở dữ liệu

Saved instance state dựa trên cơ chế lưu trạng thái của Activity/`SavedStateRegistry` và dữ liệu có thể được đóng gói trong `Bundle`. Nó có các đặc điểm:

- Thích hợp cho **thông tin khôi phục giao diện** chứ không phải nguồn dữ liệu bền vững.
- Chỉ được lưu theo các mốc vòng đời nhất định, gắn với task/back stack của ứng dụng.
- Có giới hạn kích thước tổng thể và được chia sẻ với những thành phần khác cũng ghi vào saved state.
- Không bảo đảm giữ lại sau force-stop, task bị loại bỏ, crash hay mọi dạng thoát ứng dụng.
- Không phải kho lưu bí mật an toàn; tránh đưa token, mật khẩu hoặc dữ liệu nhạy cảm vào đó.

Vì vậy, câu hỏi thiết kế không phải “đối tượng có chuyển thành `Parcelable` được không?” mà là **“cần lưu ít thông tin nào nhất để truy xuất hoặc tính lại đối tượng?”**

## 4. Chọn API lưu trạng thái đúng phạm vi

| API | Phạm vi | Qua recomposition | Qua thay đổi cấu hình | Có thể phục hồi sau system process death? | Nên giữ |
| --- | --- | --- | --- | --- | --- |
| `remember` | Một vị trí trong Compose composition | Có | Không mặc định | Không | Trạng thái thuần giao diện, dễ tái tạo. |
| `rememberSaveable` | UI Compose, thông qua SaveableStateRegistry | Có | Có khi trạng thái được lưu/khôi phục | Có điều kiện | Tab, công tắc, phần nhập ngắn, trạng thái tương tác nhỏ. |
| `ViewModel` (state trong RAM) | Logic/trạng thái màn hình theo `ViewModelStoreOwner` | Có | Thường có | Không tự động | Dữ liệu đang xử lý, luồng trạng thái UI. |
| `SavedStateHandle` | Dữ liệu nhỏ của ViewModel | Có | Có | Có điều kiện | ID, search query, bộ lọc, tham số nhỏ để dựng lại UI. |
| Room/DataStore/tệp | Tầng dữ liệu lưu bền vững | Có qua việc đọc lại | Có | Có, không phụ thuộc saved instance state | Ghi chú, cài đặt, bản nháp quan trọng, dữ liệu ứng dụng. |

“Có điều kiện” nghĩa là **Android phải còn trạng thái đã lưu của task/back stack**. Việc chỉ đóng rồi khởi động mới ứng dụng không luôn kích hoạt cùng một đường khôi phục. Với Navigation Compose, phạm vi lưu trạng thái còn phụ thuộc vào back stack entry và việc màn hình được giữ hay bị loại bỏ.

Một màn hình có thể dùng **nhiều cơ chế cùng lúc** nhưng cần có **một nguồn sự thật rõ ràng** cho mỗi thông tin. Ví dụ: từ khóa lọc nằm ở `SavedStateHandle` của ViewModel; công tắc hiển thị mẹo nằm ở `rememberSaveable`; danh sách ghi chú đến từ Room qua `Flow`.

## 5. Compose: lưu trạng thái nhỏ với `rememberSaveable`

### 5.1. Vì sao `remember` chưa đủ?

```kotlin
@Composable
fun HelpToggle() {
    var expanded by remember { mutableStateOf(false) }

    TextButton(onClick = { expanded = !expanded }) {
        Text(if (expanded) "Ẩn hướng dẫn" else "Hiện hướng dẫn")
    }

    if (expanded) {
        Text("Bạn có thể tìm kiếm ghi chú theo tiêu đề.")
    }
}
```

`remember` giữ biến `expanded` khi Composable recomposition, nhưng khi Activity được tạo lại, giá trị này có thể về `false`.

Nếu chỉ cần giữ một `Boolean` nhỏ qua recreation, dùng:

```kotlin
@Composable
fun HelpToggle() {
    var expanded by rememberSaveable { mutableStateOf(false) }

    TextButton(onClick = { expanded = !expanded }) {
        Text(if (expanded) "Ẩn hướng dẫn" else "Hiện hướng dẫn")
    }

    if (expanded) {
        Text("Bạn có thể tìm kiếm ghi chú theo tiêu đề.")
    }
}
```

Hai đoạn trên giả định các import Compose như `androidx.compose.runtime.*`, `androidx.compose.material3.Text` và `TextButton`. `rememberSaveable` vẫn hoạt động giống `remember` trong recomposition, đồng thời đăng ký giá trị đủ nhỏ để hệ thống lưu khi phù hợp.

`Boolean`, `Int`, `Long`, `String` và nhiều kiểu được `Bundle` hỗ trợ là những ứng viên điển hình. Với kiểu tùy chỉnh, Compose có cơ chế `Saver` hoặc các công cụ lưu state tương ứng, **nhưng khả năng serialize được không đồng nghĩa nên lưu cả đối tượng lớn**.

### 5.2. Danh sách cuộn: lưu vị trí, không lưu các phần tử

```kotlin
@Composable
fun NotesList(notes: List<Note>) {
    val listState = rememberLazyListState()

    LazyColumn(state = listState) {
        items(notes, key = { it.id }) { note ->
            Text(note.title)
        }
    }
}
```

`rememberLazyListState()` dùng cơ chế saveable state cho thông tin cuộn như chỉ số phần tử đầu đang hiển thị và offset. Danh sách `notes` vẫn do ViewModel/repository cung cấp.

Để vị trí cuộn được khôi phục đúng ý nghĩa, danh sách sau khi tải lại nên giữ **ID ổn định**, cách sắp xếp nhất quán và có dữ liệu tương ứng. Lưu index/offset sẽ không bảo đảm hiển thị đúng bản ghi nếu danh sách đã thay đổi hoàn toàn.

### 5.3. Khi nào không dùng `rememberSaveable`?

Không lưu ở đây:

```kotlin
// Ví dụ phản diện: tránh đưa cả danh sách kết quả lớn vào saved state.
val savedNotes = rememberSaveable {
    mutableStateOf(hugeListOfNotes)
}
```

Ngoài vấn đề danh sách có thể không phải kiểu lưu trực tiếp hợp lệ, thử chuyển cả danh sách thành `Parcelable`/`Serializable` hoặc JSON rồi lưu `String` cũng không giải quyết hạn mức Bundle và chi phí serialize.

Thay vào đó:

```kotlin
var selectedNoteId by rememberSaveable {
    mutableStateOf<Long?>(null)
}
```

Mã chỉ lưu khóa nhỏ. Khi cần hiển thị bản ghi, tra `selectedNoteId` qua ViewModel/repository. Nếu ID được sử dụng trong logic màn hình của ViewModel, đặt nó trong `SavedStateHandle` sẽ phù hợp hơn.

## 6. ViewModel: lưu từ khóa và ID qua `SavedStateHandle`

### 6.1. Bài toán và mô hình

Ta có một repository trả dữ liệu ghi chú dưới dạng `Flow`. Trong ứng dụng thực tế, repository có thể lấy dữ liệu từ **Room** và tự cập nhật khi bảng thay đổi.

```kotlin
import kotlinx.coroutines.flow.Flow

data class Note(
    val id: Long,
    val title: String,
    val updatedAtEpochMs: Long
)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
}
```

Yêu cầu màn hình:

- Quan sát toàn bộ ghi chú từ repository.
- Cho phép tìm kiếm bằng một chuỗi ngắn.
- Nhớ ID ghi chú hiện được chọn.
- Khôi phục lại danh sách đã lọc và đối tượng được chọn **bằng cách đọc repository**, không lưu đối tượng vào Bundle.

### 6.2. ViewModel có hai khóa nhỏ

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

private const val KEY_QUERY = "notes_search_query"
private const val KEY_SELECTED_ID = "selected_note_id"
private const val MAX_QUERY_LENGTH = 120

data class NotesUiState(
    val query: String = "",
    val visibleNotes: List<Note> = emptyList(),
    val selectedNote: Note? = null
)

class NotesViewModel(
    private val repository: NotesRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val query: StateFlow<String> =
        savedStateHandle.getStateFlow(KEY_QUERY, "")

    private val selectedId: StateFlow<Long?> =
        savedStateHandle.getStateFlow(KEY_SELECTED_ID, null)

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeNotes(),
            query,
            selectedId
        ) { allNotes, search, selected ->
            NotesUiState(
                query = search,
                visibleNotes = allNotes
                    .filter {
                        it.title.contains(search, ignoreCase = true)
                    }
                    .sortedByDescending { it.updatedAtEpochMs },
                selectedNote = allNotes.firstOrNull {
                    it.id == selected
                }
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState()
        )

    fun updateQuery(value: String) {
        savedStateHandle[KEY_QUERY] = value.take(MAX_QUERY_LENGTH)
    }

    fun selectNote(id: Long?) {
        savedStateHandle[KEY_SELECTED_ID] = id
    }
}
```

Giải thích từng phần:

1. `KEY_QUERY` và `KEY_SELECTED_ID` là **tên khóa ổn định**, để dữ liệu lưu trước đó được đọc đúng sau khi ViewModel được tạo lại.
2. `getStateFlow` cho một `StateFlow` **chỉ đọc**. Khi ghi bằng `savedStateHandle[key] = value`, luồng tương ứng cập nhật.
3. `repository.observeNotes()` phát danh sách thực tế từ tầng dữ liệu; danh sách này **không bao giờ được gán vào `SavedStateHandle`**.
4. `combine` sử dụng dữ liệu mới nhất, từ khóa và ID để tạo `NotesUiState`.
5. `visibleNotes` và `selectedNote` có thể là đối tượng lớn trong bộ nhớ ViewModel, nhưng **chỉ `query` và `selectedId` được lưu trong saved state**.
6. `stateIn` giúp màn hình quan sát một trạng thái thống nhất. `initialValue` là trạng thái mặc định trong lúc chờ dữ liệu; ứng dụng thật nên có thêm trạng thái tải/lỗi nếu cần.
7. Giới hạn 120 ký tự là **quy ước minh họa cho ô tìm kiếm** nhằm giữ dữ liệu nhỏ; nếu sản phẩm có giới hạn khác, thay bằng giới hạn đã thiết kế và hiển thị rõ cho người dùng.

**Lưu ý phiên bản:** `getStateFlow` là API phù hợp khi muốn đọc luồng và cập nhật qua key của handle. Một số bản Lifecycle mới còn có `getMutableStateFlow` để ghi trực tiếp, nhưng không cần dùng ở ví dụ này. Đừng tạo `MutableStateFlow` riêng chứa cùng query rồi cố đồng bộ thủ công với `SavedStateHandle`; rất dễ tạo hai nguồn trạng thái lệch nhau.

### 6.3. Màn hình Compose quan sát ViewModel

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesScreen(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = state.query,
            onValueChange = viewModel::updateQuery,
            label = { Text("Tìm ghi chú") }
        )

        Text(
            text = "Đang chọn: " +
                (state.selectedNote?.title ?: "Chưa chọn")
        )

        LazyColumn {
            items(state.visibleNotes, key = { it.id }) { note ->
                TextButton(
                    onClick = { viewModel.selectNote(note.id) }
                ) {
                    Text(note.title)
                }
            }
        }
    }
}
```

Mỗi thay đổi query đi tới `SavedStateHandle` trong ViewModel. Khi Android khôi phục ViewModel và repository phát dữ liệu từ Room, màn hình có thể dựng lại danh sách và ghi chú được chọn.

ViewModel có constructor với repository và `SavedStateHandle` cần được tạo thông qua **factory/DI tích hợp với Lifecycle** (ví dụ factory có `CreationExtras` hoặc Hilt), đồng thời gắn với đúng `ViewModelStoreOwner`. Không tự tạo `NotesViewModel(...)` bên trong Composable mỗi lần recomposition.

Nếu dùng Navigation Compose, một `SavedStateHandle` thường gắn với back stack entry sở hữu ViewModel. **Bỏ hẳn destination khỏi back stack** có thể xóa scope và dữ liệu saveable của nó. Khi ID ghi chú nằm trong tham số tuyến điều hướng, có thể để Navigation cung cấp ID từ argument thay vì lưu trùng ở nhiều nơi.

## 7. Room là nơi lưu nguồn dữ liệu cần tồn tại lâu dài

`SavedStateHandle` chỉ ghi `"notes_search_query"` và `"selected_note_id"`. Vậy ai lưu danh sách và nội dung ghi chú? Trong ứng dụng Android hỗ trợ offline-first, tầng dữ liệu cục bộ bằng Room là một lựa chọn thường gặp.

Ví dụ DAO và entity rút gọn:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val updatedAtEpochMs: Long
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes")
    fun observeNotes(): Flow<List<NoteEntity>>
}
```

Adapter repository chuyển entity của Room sang model nghiệp vụ:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<Note>> =
        dao.observeNotes().map { entities ->
            entities.map { entity ->
                Note(
                    id = entity.id,
                    title = entity.title,
                    updatedAtEpochMs = entity.updatedAtEpochMs
                )
            }
        }
}
```

Để chạy ví dụ Room cần cấu hình `RoomDatabase`, dependency/kotlin processor phù hợp và phương thức ghi dữ liệu; phần này chỉ minh họa **nơi dữ liệu đến từ đâu**. Danh sách có thể được truy vấn bằng SQL hoặc đã được repository phân trang, nhưng nó không phải dữ liệu cần đặt trong `SavedStateHandle`.

### 7.1. Dòng dữ liệu trong lần khôi phục

```mermaid
flowchart TD
    A[Android tạo lại Activity / ViewModel] --> B[SavedStateHandle nhận query và selected ID]
    A --> C[Repository đọc dữ liệu từ Room]
    B --> D[combine trong ViewModel]
    C --> D
    D --> E[NotesUiState mới]
    E --> F[Compose hiển thị danh sách đã lọc và ghi chú được chọn]
```

Sau khi process death, **danh sách trong bộ nhớ đã mất**. Điều đó vẫn ổn: Room lưu các bản ghi và cung cấp lại dữ liệu. Query và ID được khôi phục chỉ đóng vai trò **chỉ dẫn để tạo UI state mới**.

Trường hợp ID đã bị xóa hoặc bản ghi thay đổi bởi đồng bộ:

- `selectedNote` có thể là `null`.
- UI nên hiển thị trạng thái “Ghi chú không còn tồn tại” hoặc cho người dùng quay về danh sách.
- Không cố hiển thị một snapshot đối tượng cũ được nhét vào Bundle, vì nó có thể không còn đúng.

Đây là lợi ích quan trọng của việc **tải lại dữ liệu theo ID thay vì lưu đối tượng lớn**: màn hình nhận dữ liệu mới nhất mà tầng lưu trữ đang biết.

## 8. Khi nào bản nháp cần lưu bền vững?

Một ô tìm kiếm ngắn chỉ phục vụ trải nghiệm tương tác. Ngược lại, nội dung đang soạn có thể là **dữ liệu người dùng chưa thể tạo lại**.

Giả sử người dùng đã viết bản nháp dài và chưa bấm “Lưu”. Nếu chỉ dùng `rememberSaveable` hoặc `SavedStateHandle`, bản nháp có thể biến mất khi task bị xóa, app bị force-stop hoặc một đường khôi phục khác không lưu state.

Một chiến lược rõ ràng hơn:

1. Tạo **draft ID** ổn định.
2. Lưu nội dung bản nháp tại Room theo nhịp phù hợp (ví dụ khi người dùng ngừng nhập trong một khoảng ngắn, hoặc theo sự kiện đã xác định).
3. Lưu **draft ID** trong navigation argument hoặc `SavedStateHandle`.
4. Khi Activity/ViewModel được tạo lại, dùng ID đọc nội dung từ Room.
5. Sau khi xuất bản/lưu chính thức, thay đổi trạng thái bản nháp trong database theo quy tắc nghiệp vụ.

Không thực hiện thao tác ghi database nặng trực tiếp trên main thread. Với coroutine/Room, dùng API `suspend`, Flow và chính sách debouncing/lưu phù hợp để tránh quá nhiều lần ghi. Nếu có dữ liệu chưa kịp ghi, sản phẩm cần một chính sách rõ ràng về thời điểm được xem là “đã lưu”.

Đôi khi một trường nhập ngắn, không quá quan trọng, có thể lưu bằng `rememberSaveable` để phục hồi tiện lợi. Hãy quyết định dựa trên **mức độ mất mát chấp nhận được**, không chỉ kích thước dữ liệu.

## 9. Ranh giới với WorkManager và đồng bộ offline-first

Khi ứng dụng có đồng bộ sau khi mạng trở lại, đừng đưa “toàn bộ công việc đang chạy” vào saved state của màn hình.

```mermaid
flowchart LR
    UI[Compose UI] --> VM[ViewModel]
    VM --> DB[(Room: ghi chú, trạng thái sync)]
    WM[WorkManager] --> SW[SyncWorker]
    SW --> DB
    SW --> API[Remote API]
    DB --> VM
    HANDLE[SavedStateHandle: ID/query] --> VM
```

Trách nhiệm nên phân chia:

| Nơi lưu | Ví dụ | Mục đích |
| --- | --- | --- |
| `SavedStateHandle` | `selectedNoteId = 42L`, `query = "Compose"` | Khôi phục ngữ cảnh màn hình. |
| Room | Ghi chú, thay đổi chưa đồng bộ, trạng thái nghiệp vụ | Dữ liệu còn sau khi tiến trình bị hủy. |
| WorkManager | Yêu cầu công việc và trạng thái công việc đã lên lịch | Chạy lại công việc nền theo điều kiện và chính sách retry. |
| ViewModel/Compose | `UiState` tổng hợp, loading, lỗi, danh sách hiển thị | Hiển thị và phản hồi tương tác người dùng. |

WorkManager có cơ chế lưu trạng thái công việc riêng; màn hình nên quan sát thông tin phù hợp từ WorkManager/repository, thay vì cố sao chép mọi đối tượng `WorkInfo` hoặc payload đồng bộ vào `SavedStateHandle`. Nếu cần nối lại giao diện với một tác vụ, có thể giữ **ID nhỏ** của công việc hoặc khóa nghiệp vụ ổn định, rồi truy vấn lại trạng thái thật.

Dù WorkManager giúp xử lý công việc nền bền vững hơn coroutine gắn với màn hình, nó không tự quyết định quy tắc hợp nhất bản ghi, xử lý xung đột hay đảm bảo dữ liệu đã đồng bộ; các phần này thuộc logic repository/đồng bộ.

## 10. Giới hạn của `Bundle`: vì sao không lưu đối tượng lớn?

`rememberSaveable`, `SavedStateHandle` và một số thành phần Android khác cùng sử dụng cơ chế saved instance state. Kích thước dữ liệu có giới hạn vì Android phải truyền và quản lý trạng thái đó.

Một ý tưởng không nên dùng:

```kotlin
// Không nên: cố lưu toàn bộ kết quả truy vấn vào saved state.
savedStateHandle["all_notes"] = listOfAllNotes
```

Dù đối tượng được chuyển thành `Parcelable`/`Serializable`, bạn vẫn có thể gặp các vấn đề:

- **`TransactionTooLargeException`** khi tổng dữ liệu tham gia giao dịch hệ thống vượt khả năng cho phép.
- Tốn CPU và bộ nhớ để serialize/deserialize trên các đường vòng đời, ảnh hưởng độ mượt.
- Tạo bản sao dữ liệu đã có trong Room.
- Dữ liệu khôi phục bị cũ hoặc không còn hợp lệ sau đồng bộ.
- Tăng phụ thuộc UI vào cấu trúc của entity/DTO, làm migration khó hơn.

Không có một “hạn mức số phần tử” cố định đáng tin cậy cho mọi thiết bị. Kích thước transaction phụ thuộc toàn bộ dữ liệu mà nhiều thành phần cùng lưu, nên cách làm an toàn là **lưu vài giá trị nhỏ có ý nghĩa**, không thử tận dụng cho hết hạn mức.

**Phép so sánh:**

```text
Cách dễ lỗi:
  SavedStateHandle["notes"] = 2.000 bản ghi + ảnh + metadata

Cách phù hợp:
  SavedStateHandle["query"] = "Compose"
  SavedStateHandle["selected_note_id"] = 42L

  NotesRepository.observeNotes() -> đọc lại dữ liệu từ Room
  ViewModel.combine(...)        -> dựng lại UI state
```

Nếu `Note` có trường ảnh, bản thân ảnh nên được lưu thành tệp/blob theo kiến trúc phù hợp; UI giữ URI/ID hoặc reference nhỏ chứ không lưu cả `Bitmap` vào Bundle.

## 11. Các thời điểm mà saved state không bảo đảm giữ được dữ liệu

Cần đặc biệt lưu ý các điều kiện biên:

1. **Trạng thái được chụp theo vòng đời.** Các API saved state lưu dữ liệu đã ghi khi host Activity đi qua mốc lưu trạng thái phù hợp, thường khi bị dừng. Thay đổi `SavedStateHandle` trong lúc Activity đã ở trạng thái stopped có thể không được ghi lại nếu Activity chưa trải qua chu kỳ `onStart` rồi `onStop` tiếp theo.
2. **Task/back stack có thể mất.** Khi người dùng xóa task khỏi Recents, force-stop hoặc có các tình huống tương tự, đừng coi saved state là bản lưu vĩnh viễn.
3. **Màn hình bị loại khỏi navigation stack.** Khi ViewModel owner bị loại bỏ thật sự, `SavedStateHandle` và state gắn với destination đó cũng không có nghĩa vụ được giữ lại.
4. **Giá trị trong nguồn dữ liệu có thể thay đổi.** ID từng đúng có thể không tìm thấy nữa; cần xử lý `null`/not found.
5. **Saved state không phục hồi tác vụ.** Coroutine trong `viewModelScope` của ViewModel cũ bị hủy khi ViewModel bị xóa; không tự “chạy tiếp” sau process death. Tác vụ nền bền vững nên dùng cơ chế phù hợp như WorkManager.
6. **Không lưu bí mật.** Saved state không phải keystore hay kho mã hóa; token/mật khẩu cần giải pháp bảo vệ riêng.

Một số bài hướng dẫn dùng `onSaveInstanceState()` trực tiếp trong Activity/Fragment để minh họa cơ chế gốc. Trong Compose, bạn thường làm việc qua `rememberSaveable`; trong ViewModel, qua `SavedStateHandle`. Đặt dữ liệu đúng lớp sẽ giảm code phải đồng bộ thủ công.

## 12. Kiểm thử khôi phục: đừng nhầm xoay màn hình với process death

### 12.1. Kiểm tra nhanh khi đổi cấu hình

1. Mở danh sách ghi chú.
2. Nhập `"Compose"` và chọn ghi chú có ID `42L`.
3. Xoay thiết bị hoặc tạo lại Activity bằng cơ chế kiểm thử phù hợp.
4. Xác nhận query và lựa chọn được giữ; danh sách được lấy từ repository.
5. Nếu chỉ dùng `remember` cho một tùy chọn UI, dự kiến nó có thể trở về mặc định sau khi Activity được tạo lại.

Trong kiểm thử Compose, `StateRestorationTester` giúp kiểm tra những Composable dùng saveable state. Với Activity, `ActivityScenario.recreate()` hỗ trợ kiểm tra đường Activity recreation. **Hai cách này không tự chứng minh đã phục hồi sau khi tiến trình ứng dụng thật sự bị hệ thống hủy.**

### 12.2. Kiểm tra kịch bản hệ thống hủy tiến trình

Một quy trình kiểm thử thủ công có thể là:

1. Dùng bản debug có ghi chú lưu **thật** vào Room.
2. Nhập query và chọn bản ghi, sau đó đưa ứng dụng ra nền bằng nút Home để tạo điều kiện cho Android lưu task state.
3. Dùng công cụ kiểm thử/ADB phù hợp để hủy **tiến trình nền** mà không force-stop cả package hoặc xóa task. Ví dụ lệnh `adb shell am kill <package.name>` có thể yêu cầu hệ thống kết thúc những tiến trình nền đủ điều kiện; phải kiểm tra log/tiến trình để xác nhận có bị hủy thực tế hay không.
4. Quay lại từ Recents nếu task còn đó và hệ thống cho phép khôi phục.
5. Kiểm tra query/ID có được khôi phục, danh sách Room phát lại dữ liệu, màn hình xử lý được bản ghi đã thay đổi hoặc mất.

`adb shell am force-stop <package.name>` không phải phép thử tương đương: nó thay đổi trạng thái package/task và có thể làm mất đường khôi phục cần kiểm tra. Bật **Don't keep activities** trong Developer options có thể giúp phát hiện vấn đề Activity recreation, nhưng **không bảo đảm mô phỏng process death**. Không kết luận “đã test process death” chỉ vì xoay màn hình không mất dữ liệu.

### 12.3. Bảng trường hợp cần đánh giá

| Kiểm thử | Kỳ vọng chính |
| --- | --- |
| Recomposition bình thường | UI không tự xóa query. |
| Xoay thiết bị | Query/ID nhỏ và trạng thái Compose saveable được giữ khi đủ điều kiện. |
| System process death với task được phục hồi | Query/ID có thể phục hồi; nội dung được đọc lại từ Room. |
| Ghi chú được chọn bị xóa trong database | Màn hình xử lý `selectedNote == null`, không crash. |
| Danh sách cập nhật do WorkManager đồng bộ | UI nhận dữ liệu mới qua Flow; không dùng snapshot cũ trong Bundle. |
| Task bị xóa/force-stop | Không dựa vào saved state; dữ liệu đã commit trong Room vẫn cần tồn tại. |
| Hàng trăm hoặc hàng nghìn bản ghi | Saved state vẫn chứa vài khóa nhỏ, không tăng theo số bản ghi. |

Nếu khôi phục không đúng, trước tiên kiểm tra xem **vấn đề nằm ở ID/query không được lưu**, hay **dữ liệu nguồn chưa được lấy lại**, hay **navigation scope đã bị xóa**. Ba lỗi này cần cách xử lý khác nhau.

## 13. Bài thực hành: màn hình danh sách và chi tiết ghi chú

### Đề bài

Bạn đang xây một ứng dụng ghi chú Android bằng Kotlin/Jetpack Compose, có ViewModel và Room. Dữ liệu hiện có:

| ID | Tiêu đề | Cập nhật lúc (mili giây Unix epoch, ví dụ) |
| --- | --- | --- |
| `101L` | `"Compose cơ bản"` | `1_700_000_003_000L` |
| `102L` | `"Room và Flow"` | `1_700_000_002_000L` |
| `103L` | `"Lưu trạng thái Compose"` | `1_700_000_001_000L` |

Người dùng nhập query `"Compose"`, chọn ID `103L` rồi đưa ứng dụng ra nền. Sau khi hệ thống hủy tiến trình và khôi phục task, màn hình cần hiển thị các ghi chú khớp query và xác định lại ghi chú được chọn.

**Yêu cầu thực hiện:**

1. Liệt kê chính xác **hai giá trị nhỏ** cần giữ trong `SavedStateHandle`.
2. Thiết kế `NotesRepository` đọc danh sách ghi chú từ Room qua `Flow`.
3. Sử dụng `getStateFlow` cho query và selected ID trong ViewModel.
4. Kết hợp ba nguồn dữ liệu (Room notes, query, ID) để tính `visibleNotes` và `selectedNote`.
5. Không gán toàn bộ danh sách ghi chú hoặc `NoteEntity` vào saved state.
6. Dự kiến trạng thái màn hình khi bản ghi `103L` bị xóa trước lúc ứng dụng khôi phục.
7. Phân biệt cách kiểm thử configuration change và system process death.

### Gợi ý tự đối chiếu

<details>
<summary>Xem lời giải và giải thích</summary>

**Hai giá trị tối thiểu:**

```kotlin
savedStateHandle["notes_search_query"] = "Compose"
savedStateHandle["selected_note_id"] = 103L
```

Khi repository phát lại ba ghi chú đã lưu, query khớp `101L` và `103L`, còn `selectedNote` có ID `103L`. Nếu database đã xóa `103L`, danh sách lọc chỉ còn `101L` và `selectedNote == null`. ViewModel/UI cần hiển thị trạng thái không tìm thấy, không khôi phục lại một đối tượng đã bị xóa từ Bundle.

**Cách dựng lại:** dùng `combine(repository.observeNotes(), query, selectedId)` như ví dụ phần 6.2. `visibleNotes` được tính lại từ nguồn dữ liệu mới nhất. Không cần hoặc không nên lưu một `List<Note>` thứ hai vào `SavedStateHandle`.

**Kiểm thử:** Activity recreation có thể được kiểm tra bằng xoay màn hình hoặc `ActivityScenario.recreate()`. Muốn thử system process death, phải thực sự hủy tiến trình nền theo điều kiện cho phép và quay lại task còn lưu; ghi nhận log xác nhận tiến trình được tạo lại. Nếu task bị xóa, saved state không có nghĩa vụ tồn tại.

</details>

### Câu hỏi mở rộng

Nếu màn hình chuyển từ danh sách sang trang chi tiết theo route chứa note ID, bạn có thể giữ ID trong **navigation argument** và để ViewModel trang chi tiết lấy tham số từ `SavedStateHandle` tương ứng. Khi đó, điều gì sẽ xảy ra nếu người dùng điều hướng Back làm destination chi tiết bị pop khỏi back stack? Tại sao Room vẫn phải giữ dữ liệu ghi chú nhưng trạng thái UI của destination đó không nhất thiết được phục hồi?

## 14. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `remember` rồi mong giữ state sau Activity recreation | Query/tab trở về giá trị mặc định. | Dùng `rememberSaveable` cho UI state nhỏ, hoặc ViewModel + `SavedStateHandle` nếu state thuộc logic màn hình. |
| Tin rằng ViewModel luôn sống sau process death | Mất dữ liệu chỉ nằm trong RAM. | SavedStateHandle giữ khóa tối thiểu; repository/Room giữ dữ liệu thật. |
| Lưu `List<Note>`/`Bitmap` vào Bundle | Tăng dữ liệu tuần tự hóa, nguy cơ `TransactionTooLargeException`. | Lưu ID/query/offset; đọc lại từ storage. |
| Lưu cả đối tượng Note khi đã có ID | Snapshot cũ, khó đồng bộ và migration. | Chỉ lưu ID, đọc bản mới nhất từ repository. |
| Cùng một query nằm trong `rememberSaveable` và `SavedStateHandle` | Hai nguồn trạng thái có thể lệch nhau. | Chọn một nơi sở hữu query; UI quan sát nguồn đó. |
| Coi mọi lần mở app mới đều phải có saved state | Dữ liệu biến mất khi task mất. | Tách dữ liệu cần lưu lâu dài sang Room/DataStore. |
| Chỉ thử xoay màn hình rồi tuyên bố đã test process death | Bỏ sót lỗi tạo ViewModel mới và khôi phục task. | Kiểm thử riêng cả configuration change và hệ thống hủy tiến trình. |
| Chỉ lưu trạng thái “đang đồng bộ” vào màn hình | Công việc thật không được theo dõi sau khi app rời màn hình. | Quan sát repository/WorkManager và lưu trạng thái công việc đúng nơi. |
| Không xử lý ID không còn tồn tại | Màn hình chi tiết crash hoặc hiển thị sai. | Xử lý `null`, thông báo không tìm thấy hoặc quay lại danh sách. |
| Đưa nội dung quan trọng chưa lưu vào saved state | Có thể mất bản nháp khi task bị xóa/force-stop. | Lưu bản nháp bền vững theo chính sách của sản phẩm. |

## 15. Checklist thiết kế trạng thái khôi phục

Trước khi triển khai tính năng tiếp theo, hãy tự kiểm tra:

- [ ] Xác định trạng thái nào chỉ phục vụ **giao diện**, trạng thái nào là **dữ liệu nghiệp vụ**.
- [ ] Dùng `rememberSaveable` cho trạng thái Compose nhỏ không thuộc ViewModel.
- [ ] Dùng `SavedStateHandle` cho query, ID, filter nhỏ cần được ViewModel sử dụng.
- [ ] Không đưa danh sách kết quả, entity lớn, ảnh hoặc toàn bộ đối tượng vào Bundle.
- [ ] Đọc lại dữ liệu nghiệp vụ từ Room/repository sau khi ViewModel được tạo lại.
- [ ] Sử dụng `Flow` và `collectAsStateWithLifecycle` để màn hình theo dõi dữ liệu mới.
- [ ] Xử lý trường hợp bản ghi đã bị xóa hoặc thay đổi trong lúc app ở nền.
- [ ] Có phương án lưu **bản nháp quan trọng** bền vững, không chỉ dựa vào saved state.
- [ ] Không dùng saved state làm nơi lưu bí mật hoặc dữ liệu đồng bộ nền.
- [ ] Kiểm thử riêng rotation/Activity recreation và system-initiated process death.
- [ ] Hiểu rằng trạng thái lưu gắn với task/back stack và có thể mất khi người dùng chủ động đóng task.
- [ ] Đảm bảo logic của Room, WorkManager và UI được kiểm thử độc lập với việc saved state có được khôi phục hay không.

## 16. Tài liệu tham khảo chính thức

- [Saving UI States — Android Developers](https://developer.android.com/topic/libraries/architecture/saving-states): lựa chọn cơ chế theo vòng đời, giới hạn dữ liệu saved state.
- [Save UI state in Compose — Android Developers](https://developer.android.com/develop/ui/compose/state-saving): `rememberSaveable`, saver và nguyên tắc lưu ID thay vì đối tượng lớn.
- [Saved State module for ViewModel — Android Developers](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): `SavedStateHandle`, `getStateFlow` và giới hạn thời điểm ghi.
- [State and Jetpack Compose — Android Developers](https://developer.android.com/develop/ui/compose/state): `remember`, `rememberSaveable` và quản lý state trong Compose.
- [Persist data with Room — Android Developers](https://developer.android.com/training/data-storage/room): lưu trữ dữ liệu có cấu trúc bền vững trên thiết bị.
- [WorkManager — Android Developers](https://developer.android.com/topic/libraries/architecture/workmanager): chạy công việc nền có yêu cầu bền vững theo vòng đời ứng dụng.

**Ghi nhớ:** Saved state là **bản chỉ dẫn nhỏ để phục dựng màn hình**, không phải bản sao database. Với Android Kotlin/Jetpack Compose, hãy lưu một vài **khóa, bộ lọc hoặc lựa chọn** bằng `rememberSaveable`/`SavedStateHandle`, rồi xây dựng lại dữ liệu hiển thị từ **ViewModel và Room**. Cách phân chia này vừa hạn chế rủi ro quá tải Bundle, vừa giúp màn hình phục hồi chính xác hơn trong ứng dụng có lưu trữ offline-first và đồng bộ WorkManager.
