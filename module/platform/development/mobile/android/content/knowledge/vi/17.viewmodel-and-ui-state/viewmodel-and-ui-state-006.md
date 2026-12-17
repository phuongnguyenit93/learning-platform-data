# Khởi tạo lại UI state từ repository sau khi tiến trình bị hủy

> **Học phần:** ViewModel và UI state  
> **Phạm vi:** Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình qua ViewModel/Flow, lưu trữ Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị và đo hiệu năng. Bài tập trung vào cách **tạo lại trạng thái màn hình từ nguồn dữ liệu bền vững** khi Android đã kết thúc tiến trình ứng dụng.

## 1. Tình huống: trở lại màn hình sau khi Android kết thúc tiến trình

Một ứng dụng ghi chú cho phép người dùng mở ghi chú có ID `42`. Màn hình hiển thị tiêu đề, nội dung và nhãn “Chờ đồng bộ”. Người dùng nhấn Home, mở ứng dụng khác; trong lúc ứng dụng ghi chú ở nền, Android có thể kết thúc tiến trình để thu hồi bộ nhớ. Khi người dùng quay lại từ màn hình gần đây, hệ thống có thể tạo tiến trình, Activity và ViewModel **mới**.

Yêu cầu sản phẩm:

- Nếu Android có thể khôi phục trạng thái màn hình, người dùng vẫn ở ghi chú `42`.
- Nội dung hiển thị phải được **đọc lại từ repository/Room**, không dùng một bản sao trong RAM đã mất.
- Trong thời gian dữ liệu chưa được phát, UI phải có trạng thái `Loading`; nếu bản ghi đã bị xóa, phải có `NotFound`.
- Nếu thay đổi offline đã lưu trong Room, dữ liệu vẫn tồn tại và nhãn chờ đồng bộ phản ánh đúng trạng thái.
- Đồng bộ đã được lên lịch đúng cách bằng WorkManager không phụ thuộc việc ViewModel cũ còn tồn tại.

Một mẫu viết dễ gặp lỗi:

```kotlin
class NoteViewModel : ViewModel() {
    // Sai nếu đây là nơi duy nhất giữ nội dung ghi chú.
    private val _title = MutableStateFlow("Ghi chú 42")
    val title = _title.asStateFlow()
}
```

`MutableStateFlow` trong ViewModel chỉ giữ giá trị trong **bộ nhớ của tiến trình hiện tại**. Khi tiến trình mất, ViewModel và StateFlow cũng mất. Không thể kỳ vọng Android tự sao chép một instance ViewModel sang tiến trình mới.

Bài học này xây dựng lại luồng trạng thái đúng: **khôi phục khóa định danh nhỏ → đăng ký dữ liệu từ repository → phát UI state mới → Compose hiển thị**.

## 2. Phân biệt tái tạo Activity, hủy tiến trình và mở mới ứng dụng

Ba tình huống nhìn bên ngoài có thể giống nhau, nhưng hợp đồng khôi phục khác nhau.

| Tình huống | ViewModel cũ | SavedStateHandle | Room / lưu trữ bền vững |
|---|---|---|---|
| Recomposition của Compose | Vẫn là instance đang dùng. | Không phải khởi tạo lại. | Không đổi vì riêng recomposition. |
| Thay đổi cấu hình, như xoay màn hình | Thường được giữ nếu cùng `ViewModelStoreOwner`. | Giữ các khóa đã có. | Vẫn tồn tại. |
| Hệ thống hủy tiến trình khi ứng dụng ở nền rồi khôi phục task | **Instance cũ mất**, tạo instance mới. | Có thể phục hồi các giá trị nhỏ đã được hệ thống lưu trong saved state. | Dữ liệu đã commit vẫn tồn tại. |
| Mở ứng dụng mới không có saved state hợp lệ | ViewModel mới. | Khởi đầu từ argument/default. | Vẫn là nguồn dữ liệu nếu dữ liệu ứng dụng chưa bị xóa. |
| Force-stop, xóa dữ liệu ứng dụng hoặc thao tác đặc biệt của hệ thống | Không được dựa vào đường restore như tình huống nền. | Không bảo đảm còn state trước đó. | Xóa dữ liệu ứng dụng có thể xóa cả Room; force-stop đơn thuần không đồng nghĩa xóa Room. |

**Điểm cốt lõi:** `ViewModel` vượt qua *nhiều thay đổi cấu hình*, nhưng **không sống qua process death**. `SavedStateHandle` giúp khôi phục một lượng nhỏ trạng thái từ cơ chế saved-instance-state khi điều kiện phù hợp; Room lưu dữ liệu bền vững độc lập với vòng đời UI.

Không dùng tùy chọn nhà phát triển “Don't keep activities” như bằng chứng duy nhất của process death: tùy chọn đó chủ yếu ảnh hưởng tới Activity, không nhất thiết kết thúc cả tiến trình.

## 3. Những gì phải lưu, những gì phải dựng lại

Trước khi viết code, phân loại thông tin.

| Thông tin | Vòng đời cần thiết | Nơi phù hợp |
|---|---|---|
| ID ghi chú đang mở | Nên khôi phục khi hệ thống phục hồi màn hình. | Route argument và/hoặc `SavedStateHandle`. |
| Nội dung ghi chú đã lưu | Phải giữ qua process death, offline và nhiều lần mở app. | Room, qua repository. |
| Cờ `pendingSync` | Phải giữ qua process death để đồng bộ lại. | Room/outbox bền vững. |
| `Loading`, `Error` của lần thu thập hiện tại | Tính lại khi ViewModel mới bắt đầu. | `UiState` của ViewModel mới. |
| Tác vụ coroutine đang tải | Có thể bị hủy/mất khi tiến trình bị kết thúc. | Khởi chạy lại theo luồng dữ liệu; không giả định tự tiếp tục. |
| Vị trí cuộn của màn hình | Có thể muốn khôi phục để tiện sử dụng. | `rememberSaveable`/`SavedStateHandle` cho trạng thái nhỏ, phù hợp navigation. |
| Nội dung bản nháp chưa lưu quan trọng | Có thể cần tồn tại cả khi hệ thống không restore được state. | Cơ chế autosave vào Room hoặc lưu trữ bền vững khác. |
| Snackbar vừa hiện, hiệu ứng animation | Thường là hiệu ứng tạm thời. | Không mặc định lưu; tính lại/hủy theo UX. |
| Lựa chọn lọc/sắp xếp lâu dài | Tùy yêu cầu: trong phiên hay qua mọi lần mở. | `SavedStateHandle` hoặc DataStore nếu là preference bền vững. |

Từ bảng trên, **không nên serialize toàn bộ `NoteEntity` vào `SavedStateHandle`** để “giữ ghi chú”. Cách đó tạo hai nguồn dữ liệu dễ lệch: một bản chụp trong saved state và một bản ghi có thể đã được WorkManager/Room cập nhật.

Lưu **ID** đủ để ViewModel mới tự đọc dữ liệu đang có. Nếu dữ liệu bị xóa trong lúc app không hoạt động, UI cần báo `NotFound` thay vì hiển thị bản chụp cũ.

## 4. Kiến trúc khởi tạo lại theo một chiều

Luồng khi tiến trình được tạo lại:

```mermaid
flowchart TD
    A["Android tạo lại tiến trình/Activity"] --> B["Tạo ViewModel mới"]
    B --> C["SavedStateHandle / route: noteId"]
    C --> D["Repository.observeNote(noteId)"]
    E["Room: dữ liệu đã commit"] --> D
    D --> F["Flow<NoteEntity?>"]
    F --> G["map + onStart + catch"]
    G --> H["StateFlow<NoteUiState>"]
    H --> I["Compose collectAsStateWithLifecycle"]
    I --> J{"Trạng thái?"}
    J -->|Loading| K["Hiện loading"]
    J -->|Content| L["Hiện dữ liệu Room mới nhất"]
    J -->|NotFound| M["Ghi chú không còn tồn tại"]
    J -->|Error| N["Thông báo lỗi và đường thử lại"]
    O["WorkManager đồng bộ sau đó"] --> E
```

Quy tắc **single source of truth** trong ví dụ:

- Repository/Room là nơi xác định **nội dung đã lưu**.
- SavedStateHandle/route xác định **đang muốn mở ID nào** khi task được khôi phục.
- ViewModel biến thông tin đó thành **`NoteUiState`** phù hợp cho UI.
- Compose hiển thị state và phát action; nó không tự đọc lại DAO từ nhiều chỗ.

Đây là mô hình unidirectional data flow (UDF): **UI → action → ViewModel/repository → Flow → UI state → Compose**. Khi tiến trình cũ biến mất, tiến trình mới tạo lại cùng một đường dữ liệu, chứ không cố “hồi sinh” các object trong RAM.

## 5. Entity và DAO Room: dữ liệu phải còn sau khi ViewModel mất

Một mô hình ghi chú tối giản:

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
    val body: String,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :noteId LIMIT 1")
    fun observeNote(noteId: Long): Flow<NoteEntity?>
}
```

`Flow<NoteEntity?>` cho phép Room phát:

1. Bản ghi hiện tại khi có collector.
2. Giá trị mới khi bảng liên quan được cập nhật theo cơ chế theo dõi của Room.
3. `null` nếu không còn bản ghi có ID đó.

Một repository không nên buộc UI biết bảng, câu SQL hoặc cách đồng bộ:

```kotlin
interface NotesRepository {
    fun observeNote(id: Long): Flow<NoteEntity?>
}

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {
    override fun observeNote(id: Long): Flow<NoteEntity?> =
        dao.observeNote(id)
}
```

Trong sản phẩm thực tế, repository có thể map entity sang domain model. Bài học giữ `NoteEntity` để giảm số lớp minh họa; điều quan trọng là **Flow được khởi tạo từ dữ liệu bền vững**, không từ một `MutableStateFlow` chỉ sống trong ViewModel.

**Một giới hạn:** Room không bảo đảm dữ liệu còn nếu người dùng xóa app data, gỡ ứng dụng không có khôi phục dữ liệu, hoặc bản ghi chưa được commit trước khi tiến trình mất. Những dữ liệu đã commit sẽ không phụ thuộc vào StateFlow trong RAM.

## 6. Mô hình UI state: Loading, Content, NotFound, Error

Định nghĩa state theo những trường hợp UI thật sự cần phân biệt:

```kotlin
sealed interface NoteUiState {
    data object Loading : NoteUiState
    data object NoSelection : NoteUiState

    data class Content(
        val note: NoteEntity
    ) : NoteUiState

    data class NotFound(
        val requestedId: Long
    ) : NoteUiState

    data class Error(
        val message: String
    ) : NoteUiState
}
```

Không dùng cùng một `NoteEntity?` cho tất cả tình huống:

- `null` **trước khi Room trả kết quả** không đồng nghĩa `null` **sau khi DAO xác nhận không có bản ghi**.
- Lỗi đọc dữ liệu không nên bị biến thành `NotFound`, vì người dùng sẽ hiểu nhầm ghi chú đã bị xóa.
- `Content(note)` phải dựa trên kết quả mới nhất của repository, không phải nội dung hardcode lúc tạo ViewModel.

Với ứng dụng có trạng thái làm mới phức tạp, có thể bổ sung `isRefreshing` hoặc timestamp cho `Content`. Không nên xóa nội dung đã tải chỉ để hiện spinner nếu sản phẩm muốn hiển thị nội dung cũ trong lúc cập nhật.

## 7. ViewModel mới xây lại state từ SavedStateHandle và repository

Ta giả định ID hợp lệ **lớn hơn 0**, dùng `-1L` làm giá trị “chưa chọn”. Đây là một quy ước của ví dụ; nếu miền dữ liệu cho phép ID âm, phải đổi cách biểu diễn.

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

@OptIn(ExperimentalCoroutinesApi::class)
class NoteViewModel(
    private val repository: NotesRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    companion object {
        const val SELECTED_NOTE_ID = "selected_note_id"
        const val NO_SELECTION = -1L
    }

    private val selectedId =
        savedStateHandle.getStateFlow(SELECTED_NOTE_ID, NO_SELECTION)

    val uiState: StateFlow<NoteUiState> = selectedId
        .flatMapLatest { id ->
            if (id == NO_SELECTION) {
                flowOf<NoteUiState>(NoteUiState.NoSelection)
            } else {
                repository.observeNote(id)
                    .map<NoteEntity?, NoteUiState> { note ->
                        if (note == null) {
                            NoteUiState.NotFound(requestedId = id)
                        } else {
                            NoteUiState.Content(note)
                        }
                    }
                    .onStart {
                        emit(NoteUiState.Loading)
                    }
                    .catch { failure ->
                        if (failure is CancellationException) throw failure
                        emit(NoteUiState.Error("Không thể tải ghi chú"))
                    }
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(
                stopTimeoutMillis = 5_000
            ),
            initialValue = NoteUiState.Loading
        )

    fun openNote(id: Long) {
        require(id > 0L) { "ID phải lớn hơn 0" }
        savedStateHandle[SELECTED_NOTE_ID] = id
    }

    fun clearSelection() {
        savedStateHandle[SELECTED_NOTE_ID] = NO_SELECTION
    }
}
```

### Giải thích từng quyết định

1. **`SavedStateHandle.getStateFlow`:** khi ViewModel mới được dựng từ saved state phù hợp, khóa `selected_note_id` có thể nhận lại ID `42`. Khi không có giá trị, mặc định là `NO_SELECTION`.
2. **`flatMapLatest`:** khi người dùng đổi ghi chú, việc thu thập Flow cho ID trước bị hủy và Flow của ID mới được dùng. Điều này tránh tiếp tục quan sát ghi chú cũ sau khi đã chọn ghi chú khác.
3. **`map`:** chuyển dữ liệu từ Room thành `Content` hoặc `NotFound`; không đoán trạng thái từ kết quả cache cũ.
4. **`onStart`:** phát `Loading` khi bắt đầu quan sát một ID hợp lệ. Nhờ vậy, trạng thái trước khi DAO phát dữ liệu được mô tả rõ.
5. **`catch`:** chuyển lỗi đọc Room/repository thành trạng thái có thể hiển thị, nhưng **ném lại `CancellationException`** để không coi việc hủy là lỗi nghiệp vụ.
6. **`stateIn`:** tạo một `StateFlow` dùng chung trong `viewModelScope`; collector mới có thể đọc `value` ngay, đầu tiên là `Loading`.
7. **`SharingStarted.WhileSubscribed(5_000)`:** chỉ thu thập upstream khi có người quan sát (với khoảng chờ 5 giây sau khi collector cuối rời đi). Khi quay lại, Room phát dữ liệu hiện có. Giá trị `StateFlow` trong cùng ViewModel có thể được giữ khi không có collector, nhưng không phải cache bền vững qua process death.

**Quan trọng:** `stateIn` có thể phát giá trị khởi đầu `Loading` trước khi Flow repository chạy; không có bảo đảm `uiState.value` đã chứa `Content` ngay khi constructor ViewModel trả về. Compose cần quan sát và chờ Flow phát.

### Các tình huống lỗi cần xử lý thêm

`catch` trong mỗi nhánh ID cho phép phát `Error` khi nguồn đó lỗi, nhưng **không tự retry**. Nếu muốn nút “Thử lại”, có thể thiết kế một trigger riêng để khởi động lại việc thu thập, hoặc repository cung cấp API refresh rõ ràng. Không xem việc thay `NO_SELECTION` rồi đặt lại ID trong UI như cơ chế retry tốt.

Đoạn `openNote` cố ý chỉ nhận ID dương, nhưng một route/deep link có thể chứa chuỗi rác: phải **parse và xác thực ở ranh giới điều hướng** rồi mới gọi `openNote`. Không cho một đầu vào ngoại lai sai gây crash.

Khi chọn ID mới mà collector đang quan sát ID cũ, `StateFlow` có thể còn giữ `Content` của ID cũ trong một khoảng rất ngắn trước khi `Loading` của nguồn mới được phát. Nếu UI có yêu cầu bảo mật hoặc không được hiển thị nhầm nội dung, hãy gắn requested ID vào state và đối chiếu với route/current selected ID trước khi render; đây là chính sách trình bày cần thiết chứ không được giả định mọi phát xạ diễn ra đồng bộ tức thì.

## 8. Kết nối ViewModel với Compose theo lifecycle

Một composable hiển thị trạng thái mà không gọi DAO trực tiếp:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteRoute(
    viewModel: NoteViewModel,
    onBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        when (val current = state) {
            NoteUiState.Loading -> CircularProgressIndicator()

            NoteUiState.NoSelection -> {
                Text("Hãy chọn một ghi chú")
            }

            is NoteUiState.NotFound -> {
                Text("Không tìm thấy ghi chú đã chọn")
                Button(onClick = onBack) {
                    Text("Về danh sách")
                }
            }

            is NoteUiState.Error -> {
                Text(current.message)
                Text("Có thể thử mở lại hoặc kiểm tra dữ liệu.")
            }

            is NoteUiState.Content -> {
                Text(current.note.title)
                Text(current.note.body)
                if (current.note.pendingSync) {
                    Text("Đã lưu trên thiết bị · Chờ đồng bộ")
                }
            }
        }
    }
}
```

`collectAsStateWithLifecycle()` thu thập `StateFlow` theo lifecycle thích hợp. Khi người dùng rời màn hình, collector của UI có thể dừng; `WhileSubscribed` giảm công việc không cần thiết. Khi màn hình được mở lại và ViewModel còn sống, `StateFlow` có thể phát state gần nhất rồi cập nhật từ Room.

Khi **tiến trình đã mất**, một ViewModel và `StateFlow` hoàn toàn mới được tạo; composable nhìn thấy `Loading` rồi dữ liệu repository phát lại. Không cần thêm `LaunchedEffect(Unit) { viewModel.fetch(...) }` chỉ để “ép reload” nếu state đã được xây từ Room Flow. Việc gọi fetch từ mỗi lần composable xuất hiện có thể làm tải trùng hoặc ghi đè state nếu không quản lý.

Ví dụ UI cố ý rút gọn để tập trung vào state restoration; màn hình ghi chú dài trong sản phẩm cần container có thể cuộn, chữ hỗ trợ font scaling và hành động rõ ràng khi có lỗi.

## 9. Dòng thời gian: quay lại ghi chú 42 sau process death

Giả sử Room đã commit bản ghi số `42` với `pendingSync = true` và hệ thống đã lưu được ID màn hình.

| Giai đoạn | Điều xảy ra | UI/đầu ra |
|---|---|---|
| 1. Mở ghi chú 42 | `openNote(42)` ghi ID vào `SavedStateHandle`. | ViewModel đang quan sát dữ liệu 42. |
| 2. Người dùng chuyển app khác | Activity có thể xuống trạng thái nền, UI ngừng collect. | Room vẫn giữ bản ghi đã commit. |
| 3. Android kết thúc tiến trình | ViewModel, coroutine và StateFlow trong RAM biến mất. | Không còn đối tượng UI cũ. |
| 4. Hệ thống khôi phục task | Tạo tiến trình/Activity/ViewModel mới; nếu saved state hợp lệ, ID 42 được phục hồi. | `uiState` mới bắt đầu từ `Loading`. |
| 5. Compose collect | `stateIn` bắt đầu Flow của repository theo ID 42. | Tạm hiển thị tiến trình tải. |
| 6. Room phát bản ghi | DAO emit `NoteEntity(id = 42, ...)`. | `Content(note)` hiển thị dữ liệu mới nhất và nhãn chờ đồng bộ. |
| 7. WorkManager đồng bộ sau đó | Worker cập nhật Room, ví dụ `pendingSync = false`. | Flow phát lại, UI cập nhật nhãn khi đang quan sát. |

Trường hợp không có saved state hợp lệ, ViewModel có thể xuất `NoSelection`. Nếu yêu cầu sản phẩm là “mở lại đúng ghi chú cuối cùng kể cả sau khi người dùng đóng hẳn ứng dụng”, cần lưu ID ưu tiên một cách **bền vững** như DataStore (hoặc lưu dưới dạng preference trong tầng dữ liệu phù hợp), không chỉ dựa vào `SavedStateHandle`.

Nếu Room không còn bản ghi 42, `NotFound(42)` là kết quả đúng. Đừng tự chuyển sang bản ghi đầu tiên mà không có quy tắc UX rõ ràng.

## 10. Bản chụp dữ liệu trong saved state dễ thành dữ liệu cũ

Một anti-pattern:

```kotlin
// Không nên lưu toàn bộ nội dung đã lưu vào SavedStateHandle
// rồi xem đó là sự thật lâu dài của dữ liệu.
savedStateHandle["note_title"] = note.title
savedStateHandle["note_body"] = note.body
```

Giả sử lúc app ở nền, WorkManager đồng bộ nội dung từ server và cập nhật Room. Nếu ViewModel mới ưu tiên khôi phục chuỗi từ saved state mà không đọc repository, người dùng có thể thấy nội dung cũ. Điều này còn gây xung đột khi có sửa đổi trên thiết bị khác.

Cách đúng:

```kotlin
// Bên trong ViewModel, sau khi người dùng chọn ghi chú: lưu ID nhỏ.
savedStateHandle[NoteViewModel.SELECTED_NOTE_ID] = note.id

// Nội dung được lấy từ repository.observeNote(note.id).
// Khi Room đổi, UI state cũng đổi.
```

`SavedStateHandle` không phải công cụ thay thế database, và saved state có giới hạn kích thước cùng thời điểm snapshot. Nó phù hợp cho những **thông tin UI nhỏ cần thiết để tái tạo luồng**, chẳng hạn ID, tab đang chọn, query ngắn hoặc vị trí cuộn có thể serialize.

## 11. Khôi phục bản nháp chưa lưu: bài toán khác với khôi phục dữ liệu đã lưu

Người dùng có thể đang sửa nội dung nhưng chưa nhấn Lưu lúc tiến trình bị kết thúc. Khi đó, **Room đang chứa phiên bản đã lưu**; nếu chỉ khởi tạo state từ repository, bản nháp chưa lưu có thể mất.

Cần xác định yêu cầu sản phẩm:

| Mức yêu cầu | Chiến lược |
|---|---|
| Chấp nhận mất bản nháp chưa lưu nếu không có đường saved state | Chỉ khôi phục nội dung đã commit từ Room. |
| Mong khôi phục input ngắn khi Android phục hồi task | `SavedStateHandle` hoặc `rememberSaveable` cho state nhỏ, áp dụng nhất quán với route. |
| Bản nháp quan trọng phải sống qua việc đóng/mở app hoặc process death không có restore | Autosave bản nháp vào Room/nguồn bền vững, có ID và chính sách xung đột. |
| Nhiều thiết bị sửa cùng ghi chú | Cần chính sách đồng bộ/version/conflict tại repository; saved state không giải quyết. |

Một lỗi là cứ khi Flow Room phát giá trị mới thì gán lại `form.title = note.title`. Nếu người dùng đang gõ, bản nháp sẽ bị ghi đè bất ngờ. ViewModel nên phân biệt:

- **Nội dung đã lưu:** dữ liệu đến từ repository.
- **Bản nháp đang chỉnh sửa:** state riêng cùng ID/version của nguồn.
- **Quy tắc khởi tạo draft:** ví dụ chỉ chép bản ghi từ Room **một lần cho mỗi phiên chỉnh sửa**, không chép lại khi mọi emission của Flow đến.
- **Quy tắc lưu/hủy:** xác nhận dữ liệu đã commit trước khi xóa trạng thái bản nháp.

Một mô hình draft tối giản:

```kotlin
data class NoteDraft(
    val noteId: Long,
    val originalVersion: Long,
    val title: String,
    val body: String,
    val dirty: Boolean
)
```

Nếu phải lưu draft lâu dài, lưu theo `noteId` và version để phát hiện nguồn đã thay đổi trong lúc app không chạy. Trong ví dụ ViewModel ở mục 7, màn hình chỉ **đọc**, nên không giải quyết logic draft; việc này cần được bổ sung riêng khi xây dựng editor.

## 12. Lỗi và thử lại: khởi tạo lại state phải có đường hồi phục

Có ít nhất ba dạng thất bại khác nhau:

1. **Không có bản ghi:** Room đọc thành công nhưng trả `null` → `NotFound`.
2. **Đọc thất bại:** Room/repository ném ngoại lệ → `Error`, có thông điệp phù hợp và cách thử lại.
3. **Mất mạng:** dữ liệu Room vẫn có thể đọc và hiển thị, chỉ việc đồng bộ remote bị trì hoãn; không biến thành `NotFound` hoặc màn hình trắng.

### Thêm retry trigger khi nguồn dữ liệu bị lỗi

Nếu repository có thể gặp lỗi thoáng qua trong quá trình đọc, `catch` phát `Error` rồi một Flow nhánh có thể kết thúc. `stateIn` **không tự khởi động lại một upstream đã hoàn tất do lỗi** chỉ vì người dùng nhấn nút bất kỳ.

Một lựa chọn rõ ràng là cho ViewModel có `retryRequests: MutableStateFlow<Long>` hoặc SharedFlow, rồi kết hợp với ID để **tạo lại subscription** khi người dùng nhấn `Retry`:

```kotlin
// Minh họa phần mở rộng cho ViewModel, thay cho selectedId.flatMapLatest:
private val retryGeneration = MutableStateFlow(0L)

val requestFlow = combine(
    selectedId,
    retryGeneration
) { noteId, generation ->
    noteId to generation
}

// requestFlow.flatMapLatest { (id, _) -> repository.observeNote(id)... }
// Mỗi lần generation đổi sẽ thu thập lại repository Flow.

fun retry() {
    retryGeneration.update { it + 1L }
}
```

Khi tích hợp, cần import `combine`, `MutableStateFlow` và `update`. Đây là **minh họa chính sách retry**, không phải một đoạn bổ sung có thể dán nguyên vào class trước khi thay luồng nguồn. Nút retry ở UI phải gọi đúng API được triển khai thực tế.

Không retry vô hạn cho mọi lỗi. Nếu database hỏng hoặc dữ liệu không hợp lệ, phát lại truy vấn liên tục vừa lãng phí CPU vừa che nguyên nhân. Nên xác định lỗi nào là tạm thời, số lần/độ trễ thử lại và cách ghi log an toàn.

### Hủy là điều khiển vòng đời, không phải lỗi đọc dữ liệu

`CancellationException` xảy ra khi ViewModel bị dọn hoặc `flatMapLatest` đổi ID. Đừng nuốt rồi phát “Không thể tải ghi chú”; đó có thể là hành vi bình thường. Khi coroutine bị hủy, các API hỗ trợ cancellation sẽ dừng phù hợp, còn I/O đồng bộ blocking có thể cần thiết kế khác.

## 13. WorkManager và đồng bộ offline sau khi tiến trình mất

`viewModelScope` phục vụ màn hình; coroutine trong đó **không** là công việc nền bền vững qua process death. Với ghi chú offline, cách thiết kế thường là:

1. Ghi dữ liệu và cờ `pendingSync = true` hoặc một outbox bền vững trong Room.
2. Lên lịch WorkManager với ràng buộc mạng khi thích hợp.
3. Worker đọc bản ghi chờ đồng bộ từ repository, gửi yêu cầu idempotent tới server và cập nhật Room.
4. Khi app được mở lại, ViewModel mới quan sát Room, bất kể công việc đồng bộ đã chạy xong hay vẫn đang chờ.

```mermaid
sequenceDiagram
    participant UI as Compose
    participant Repo as Repository
    participant DB as Room
    participant WM as WorkManager
    UI->>Repo: Người dùng lưu ghi chú 42
    Repo->>DB: Ghi note + pendingSync
    Repo->>WM: Enqueue công việc sync
    Note over UI,WM: Tiến trình có thể bị kết thúc
    WM->>Repo: Worker chạy lại khi đủ điều kiện
    Repo->>DB: Cập nhật sau đồng bộ
    Note over UI,DB: Khi UI mới collect: Room phát giá trị đang có
```

Ví dụ lập lịch (minh họa ở tầng repository/điều phối, không đặt trong composable):

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleNoteSync(workManager: WorkManager) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(constraints)
        .build()

    workManager.enqueueUniqueWork(
        "sync-notes",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`SyncNotesWorker` được giả định là một worker được đăng ký đúng cách trong project; ví dụ không triển khai cả worker ở đây. `ExistingWorkPolicy.KEEP` giúp tránh tạo thêm công việc độc lập cùng tên khi đã có công việc chưa hoàn thành; cần kiểm tra xem chính sách này có đáp ứng các sự kiện đồng bộ mới và yêu cầu retry của ứng dụng hay không.

**Chú ý độ bền:** ghi Room và enqueue WorkManager **không tự tạo một transaction nguyên tử**. Tiến trình có thể chết giữa hai bước. Vì vậy, dữ liệu pending/outbox trong Room và một cơ chế đối soát/lên lịch lại là cần thiết nếu đồng bộ phải tin cậy. WorkManager hỗ trợ công việc được lên lịch bền vững theo cơ chế của nó, nhưng không đảm bảo chạy tức thì, và bản ghi chưa kịp commit vào Room vẫn có thể mất.

Không sử dụng một `Boolean isSyncing` chỉ có trong ViewModel cũ để quyết định có còn dữ liệu chờ đồng bộ hay không. Sau khi tiến trình bị kết thúc, thông tin này biến mất; hãy dựa trên dữ liệu pending và trạng thái công việc được quản lý đúng.

## 14. Điều hướng, deep link và ID được khôi phục

Trong ứng dụng dùng Navigation Compose, route có thể chứa ID ghi chú:

```text
notes
notes/42
```

Khi hệ thống khôi phục back stack, route argument hoặc các giá trị liên quan có thể được cung cấp lại trong `SavedStateHandle` của **đúng entry**. ViewModel cần được scope vào owner phù hợp: nếu màn hình chi tiết dùng ViewModel riêng cho route, key phải được lấy từ entry đó; không mặc định lấy khóa từ một ViewModel của Activity khác.

Các vấn đề cần giải quyết:

- **Đối chiếu nguồn ID:** nếu route cho biết 42 còn saved state nội bộ lại cho biết 90, phải có quy tắc ưu tiên rõ ràng. Không tạo hai nguồn sự thật đối nghịch.
- **Parse và xác thực:** deep link là dữ liệu đầu vào; chỉ chấp nhận ID đúng định dạng/miền, có xử lý lỗi.
- **Không lưu object đầy đủ trong route:** route mang ID; repository đọc bản ghi.
- **Không điều hướng lặp từ recomposition:** không viết `if (uiState is Content) navController.navigate(...)` trực tiếp trong thân composable.
- **Phạm vi ViewModel:** tạo lại đúng ViewModelStoreOwner và cung cấp repository qua factory/DI khi process khởi động lại.

Nếu sản phẩm muốn mở lại *ghi chú gần nhất ngay cả khi task không được restore*, lưu recent ID như một preference bền vững hoặc lấy từ lịch sử tại repository. Khi đó cần quyết định quy tắc ưu tiên so với deep link mới nhận.

## 15. Tác động của stateIn và SharingStarted khi khôi phục

`stateIn` thường được viết:

```kotlin
val uiState = source.stateIn(
    scope = viewModelScope,
    started = SharingStarted.WhileSubscribed(5_000),
    initialValue = NoteUiState.Loading
)
```

Nó có những hệ quả quan trọng:

- `initialValue` là giá trị của **StateFlow mới ngay sau khi tạo**, không phải nội dung Room được phục hồi. Trong luồng ví dụ, UI sẽ nhận `Loading` trước dữ liệu.
- `WhileSubscribed` **chưa chạy upstream khi không có collector**. Vì vậy, test chỉ gọi `viewModel.uiState.value` mà không bắt đầu collect có thể đọc mãi `Loading`.
- `collectAsStateWithLifecycle` sẽ thu thập khi lifecycle UI đạt mức phù hợp; nếu app còn đang nền, có thể chưa có subscription.
- Khi không có collector, có thể dừng thu thập Room sau `stopTimeoutMillis` nhưng `StateFlow` của **cùng ViewModel** vẫn giữ giá trị mới nhất theo `replayExpirationMillis` mặc định.
- Khi process death, instance StateFlow cũ mất hoàn toàn. Một StateFlow mới được tạo với `initialValue`; không được coi replay trong RAM là nơi lưu dữ liệu.
- `SharingStarted.Eagerly` có thể khởi chạy upstream ngay dù chưa có UI, nhưng không tạo tính bền vững; chọn theo chi phí và nhu cầu nghiệp vụ, không để “sửa” lỗi thiếu cơ chế restore.

Nếu một màn hình cần dữ liệu khi không có collector UI, hãy quyết định phạm vi scope và chính sách làm việc riêng; không nâng `viewModelScope` thành nền tảng đồng bộ sau process death.

## 16. Kiểm thử logic khởi tạo lại bằng ViewModel mới và fake repository

Một bài test cần xác minh **ViewModel mới có thể đọc lại dữ liệu**, không phải chỉ xác minh ViewModel cũ giữ value sau một lần xoay.

Fake repository phát dữ liệu giống hợp đồng Room:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class FakeNotesRepository : NotesRepository {
    private val notes =
        MutableStateFlow<Map<Long, NoteEntity>>(emptyMap())

    override fun observeNote(id: Long): Flow<NoteEntity?> =
        notes.map { records -> records[id] }

    fun put(note: NoteEntity) {
        notes.value = notes.value + (note.id to note)
    }

    fun remove(id: Long) {
        notes.value = notes.value - id
    }
}
```

Kiểm thử hành vi cần có những bước:

1. Tạo fake repository chứa ghi chú 42 (đã “commit” theo mô hình fake).
2. Tạo một `SavedStateHandle` mới với `selected_note_id = 42L` để mô phỏng **đầu vào được restore**.
3. Tạo **ViewModel thứ hai mới hoàn toàn** từ repository và SavedStateHandle đó.
4. Bắt đầu collect `uiState`, chạy test scheduler để upstream phát dữ liệu.
5. Xác nhận `Content(note.id == 42L)`, title/body/pendingSync đúng repository.
6. Cập nhật fake `put` với nội dung mới, xác nhận ViewModel mới nhận emission mới.
7. Xóa bản ghi và xác nhận `NotFound(42)`, không hiển thị state cũ.
8. Tạo ViewModel không có saved ID, xác nhận `NoSelection` sau khi có collector.

Ví dụ một kiểm thử logic với `kotlinx-coroutines-test` và JUnit (giả định đã có các lớp từ những mục trước):

```kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NoteRestoreTest {

    @Test
    fun newViewModelReadsRepositoryAfterRestore() = runTest {
        Dispatchers.setMain(StandardTestDispatcher(testScheduler))
        try {
            val repository = FakeNotesRepository()
            repository.put(
                NoteEntity(
                    id = 42L,
                    title = "Đã lưu trong Room",
                    body = "Nội dung bền vững",
                    pendingSync = true
                )
            )

            val restored = SavedStateHandle(
                mapOf(NoteViewModel.SELECTED_NOTE_ID to 42L)
            )
            val recreated = NoteViewModel(repository, restored)

            // WhileSubscribed cần collector thật để bắt đầu upstream.
            val collecting = backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                recreated.uiState.collect()
            }

            runCurrent()

            val state = recreated.uiState.value
            assertTrue(state is NoteUiState.Content)
            assertEquals(
                42L,
                (state as NoteUiState.Content).note.id
            )

            collecting.cancel()
        } finally {
            Dispatchers.resetMain()
        }
    }
}
```

**Ý nghĩa và giới hạn:**

- Test tái tạo **ViewModel từ một handle mới**, không tái sử dụng object cũ, nên kiểm tra đúng thiết kế khởi tạo lại.
- `SavedStateHandle(mapOf(...))` ở đây **mô phỏng** saved data; không chứng minh Android luôn có thể cung cấp map đó sau mọi kiểu kết thúc app.
- `Dispatchers.setMain` cần được reset sau test; `runTest` không tự thay dispatcher Main của môi trường JVM trong mọi trường hợp.
- `backgroundScope` giúp quản lý collector liên tục; `UnconfinedTestDispatcher` giúp test bắt đầu thu thập chủ động, không nên suy từ đó ra thứ tự chạy trong app thật.
- Test fake không xác nhận Room schema, migration, WorkManager hay điều hướng thật. Các lớp đó cần integration/instrumentation test riêng.

Muốn kiểm tra bản ghi thay đổi sau restore, thêm `repository.put(...)`, chạy `runCurrent()`, rồi khẳng định state mới. Muốn kiểm tra xóa, gọi `repository.remove(42L)`, chạy scheduler và khẳng định `NotFound`.

## 17. Kiểm thử thực tế trên emulator và thiết bị

Một test process-death đúng phải tạo **dữ liệu đã lưu**, đưa app vào nền, cho tiến trình kết thúc, rồi quay lại qua luồng phù hợp để quan sát restore. Không được chỉ giả lập đổi cấu hình hoặc giữ nguyên ViewModel.

| Tình huống | Hành động thử | Điều cần kiểm chứng |
|---|---|---|
| Xoay thiết bị | Đang xem ghi chú 42, xoay màn hình. | ViewModel/state hoạt động đúng; không mất ID. |
| App vào nền rồi quay lại, tiến trình còn sống | Home → quay về. | StateFlow có thể hiển thị state gần nhất, rồi cập nhật Room. |
| Hệ thống hủy tiến trình nền và khôi phục task | Tạo nội dung Room, mở 42, đưa app về nền, mô phỏng background process kill phù hợp, quay lại từ Recents. | ViewModel mới, ID được restore nếu hệ thống lưu state, nội dung được đọc lại từ Room. |
| Force-stop | Dùng tính năng force-stop rồi mở app từ launcher. | Không giả định saved state/back stack cũ còn; dữ liệu đã commit vẫn được xét riêng. |
| Không có saved ID | Mở fresh task không có deep link. | `NoSelection` hoặc màn hình mặc định theo UX. |
| Ghi chú bị xóa | Restore ID 42 nhưng xóa record 42 trong DB. | `NotFound` và đường quay về danh sách. |
| Offline khi khôi phục | Tắt mạng, còn dữ liệu Room. | Nội dung vẫn xuất hiện, trạng thái pending vẫn đúng. |
| Worker cập nhật lúc app ở nền | Có pending sync, WorkManager chạy khi đủ điều kiện. | Khi trở lại, Flow phát tình trạng Room mới nhất. |
| Bản nháp chưa commit | Gõ nội dung rồi chưa lưu, gây process death. | Hành vi khôi phục tuân theo chính sách draft đã thiết kế. |
| Cửa sổ chia đôi / thiết bị gập | Thay đổi bố cục trong khi đang xem 42. | Layout thay đổi, selection không bị vô tình reset. |

**Lưu ý về thao tác thử:** trên một số emulator/phiên bản Android, lệnh `adb shell am kill <package>` có thể dừng **tiến trình nền** của ứng dụng nếu đủ điều kiện; nó không phải kịch bản tương đương mọi lần hệ thống thu hồi bộ nhớ. Tránh dùng `adb shell am force-stop` làm phép thử duy nhất cho khôi phục task vì force-stop có semantics khác. Hãy xác minh tiến trình thật sự đã bị kết thúc (ví dụ log khởi tạo mới), không chỉ dựa vào Activity `onStop`.

Trong Android Studio, các lựa chọn kết thúc app hoặc phát lại tiến trình có thể khác theo phiên bản IDE. Quan trọng là **đường đi của test**: một process mới, một đầu vào saved state/route có thể hoặc không thể phục hồi, và repository/Room tạo lại dữ liệu.

## 18. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Quay lại app thấy ghi chú trống | ViewModel chỉ chứa `MutableStateFlow` trong RAM, không đọc repository. | Lưu dữ liệu Room, khởi tạo state từ repository. |
| Nội dung cũ xuất hiện sau sync | Ưu tiên `SavedStateHandle` bản chụp nội dung trước Room. | Chỉ lưu ID, quan sát nội dung mới nhất từ DB. |
| Test ViewModel đọc mãi Loading | `WhileSubscribed` chưa có collector. | Bắt đầu collect theo lifecycle/test scope. |
| Không khôi phục được sau force-stop | Hiểu nhầm saved state luôn có qua mọi kiểu khởi động. | Phân biệt background restore, fresh launch và force-stop. |
| Xoay màn hình thì được, kill tiến trình thì mất | Lầm tưởng ViewModel được giữ qua process death. | Tạo mới ViewModel từ saved ID và repository. |
| Có ID nhưng ghi chú đã bị xóa | Lấy ID là bằng chứng dữ liệu còn tồn tại. | Xử lý Flow phát `null` → `NotFound`. |
| UI nháy ghi chú cũ khi chọn ID mới | StateFlow giữ state trước khi nguồn mới phát. | Theo dõi requested ID, phát Loading theo ID và kiểm tra trước khi render. |
| Mạng mất khiến nội dung cục bộ biến mất | UI chỉ hiển thị kết quả remote, không dùng nguồn Room. | Offline-first với Room làm nguồn đọc local. |
| Sync bị mất khi app đóng | Chỉ chạy tác vụ trong `viewModelScope`. | Room lưu pending + WorkManager; có cơ chế đối soát enqueue. |
| Draft bị ghi đè khi Room phát update | Mỗi emission lại copy DB vào form không có phiên bản. | Giữ draft và quy tắc khởi tạo theo phiên. |
| Chuyển màn hình rồi về không có dữ liệu | ViewModel scope sai owner hoặc route không có ID. | Gắn đúng NavBackStackEntry/ViewModelStoreOwner và args. |
| Lỗi query bị hiển thị thành “đã xóa” | Bắt mọi lỗi và trả `null`. | Phân biệt `Error` và `NotFound`. |
| Cứ trở lại là gửi thêm HTTP | UI phát fetch trong `LaunchedEffect` mỗi lần xuất hiện dù Room có Flow. | Dùng nguồn dữ liệu repository, phân biệt refresh với restore. |

## 19. Bài tập thực hành

### Bài 1 — Chọn nơi lưu từng loại state

Cho các thông tin: ID ghi chú đang mở, nội dung ghi chú đã lưu, vị trí cuộn, bản nháp nhiều đoạn chưa lưu, cờ pendingSync và trạng thái Loading. Hãy xác định nơi lưu phù hợp nếu yêu cầu là **khôi phục được sau khi Android kết thúc tiến trình nền**. Nêu thêm trường hợp phải lưu bền vững ngay cả khi **không có saved state**.

### Bài 2 — Vẽ luồng khởi tạo lại

Một ứng dụng đã lưu note 42 vào Room. Khi hệ thống restore task, `SavedStateHandle` cung cấp ID 42 và ViewModel mới được tạo. Vẽ luồng từ saved ID đến Compose, giải thích vì sao `uiState.value` ban đầu có thể là Loading, và vì sao không nên hiện lại nội dung snapshot đã lưu ở handle.

### Bài 3 — Phân biệt hai kết quả null

Một DAO có `observeNote(42): Flow<NoteEntity?>`. Trước khi Flow phát giá trị đầu tiên, UI chưa biết có ghi chú 42 hay không. Khi Flow phát `null`, kết luận nào hợp lý? Nếu DAO ném lỗi truy vấn thì nên hiện `NotFound` hay `Error`?

### Bài 4 — Phát hiện lỗi lifecycle và retry

Một ViewModel dùng `stateIn(WhileSubscribed(5_000), Loading)`. Unit test khởi tạo ViewModel rồi assert rằng `uiState.value is Content` mà không có collector, kết quả thất bại. Giải thích và nêu cách sửa test. Nếu repository phát Error rồi kết thúc, nút “Thử lại” phải làm gì để tạo subscription mới?

### Bài 5 — Draft và đồng bộ ngoại tuyến

Người dùng đang sửa ghi chú 42. Room giữ bản cũ, UI có draft chưa lưu, WorkManager cập nhật Room từ server trong lúc app ở nền. Hãy nêu hai rủi ro nếu chỉ lưu `NoteEntity` snapshot vào SavedStateHandle; đề xuất chính sách cho draft quan trọng và cách ngăn overwrite khi Room phát dữ liệu mới.

### Bài 6 — Lập kế hoạch kiểm thử process death

Hãy thiết kế ít nhất năm kịch bản kiểm thử trên emulator: khác nhau giữa xoay màn hình, background process kill, force-stop, bản ghi bị xóa và offline. Mỗi kịch bản nêu đầu vào saved state, dữ liệu Room và UiState mong đợi.

### Gợi ý tự đối chiếu

**Bài 1.** ID ghi chú: route/SavedStateHandle; nội dung đã lưu và pendingSync: Room; vị trí cuộn nhỏ: rememberSaveable hoặc saved state nếu phù hợp; draft dài quan trọng: Room/autosave; Loading: tính lại trong ViewModel. Khi cần nhớ thông tin qua fresh launch không có saved state, dùng lưu trữ bền vững thích hợp như Room/DataStore.

**Bài 2.** `Android restore → ViewModel mới → SavedStateHandle(42) → repository.observeNote(42) → Flow Room → map/onStart/catch → StateFlow → collectAsStateWithLifecycle → Compose`. StateFlow mới khởi đầu Loading trước emission. Snapshot nội dung từ handle có thể cũ so với Room/server.

**Bài 3.** Chưa phát dữ liệu: Loading. Đã phát `null` từ query thành công: NotFound. Có ngoại lệ: Error; không trộn lỗi truy vấn với bản ghi không tồn tại.

**Bài 4.** `WhileSubscribed` chưa có collector nên upstream có thể chưa chạy; test phải bắt đầu collect và điều khiển test scheduler. Nếu Flow nhánh kết thúc do lỗi, retry cần trigger tái subscribe hoặc API refresh cụ thể; chỉ render lại UI không bảo đảm query chạy lại.

**Bài 5.** Bản chụp trong handle có thể ghi đè cập nhật mới và kích thước dữ liệu có thể vượt giới hạn saved state. Draft quan trọng cần autosave vào Room theo ID/version; không chép lại nội dung Room vào draft sau mọi emission khi người dùng đang chỉnh sửa.

**Bài 6.** Xoay: giữ ViewModel hoặc restore UI đúng; background kill: ViewModel mới với saved ID nếu có, đọc Room; force-stop: không giả định task restore; bản ghi xóa: NotFound; offline: Content từ Room và pendingSync giữ nguyên. Kiểm tra process thật sự mới và dữ liệu được commit trước khi thử.

## 20. Checklist trước khi tích hợp

- [ ] Nội dung đã lưu nằm ở Room/repository, **không chỉ** trong MutableStateFlow của ViewModel.
- [ ] SavedStateHandle/route chỉ giữ ID hoặc trạng thái UI nhỏ cần khôi phục.
- [ ] ViewModel mới có thể tái dựng UiState mà không phụ thuộc object của tiến trình cũ.
- [ ] UiState phân biệt Loading, NoSelection, Content, NotFound và Error.
- [ ] Repository phát Flow khi dữ liệu cập nhật; Compose collect theo lifecycle.
- [ ] `stateIn(WhileSubscribed)` được kiểm thử với collector thật, không chỉ đọc value ban đầu.
- [ ] Có quy tắc xử lý ID không hợp lệ, deep link và nguồn sự thật khi route/handle mâu thuẫn.
- [ ] Có phương án riêng cho draft quan trọng, chọn lọc thông tin cần lưu bền vững.
- [ ] Cancellation không bị biến thành lỗi nghiệp vụ.
- [ ] Room pending/outbox và WorkManager có chiến lược khôi phục khi chết giữa lưu và enqueue.
- [ ] Unit test tái tạo ViewModel mới; instrumentation test xác nhận process death trên thiết bị.
- [ ] Test trường hợp không có saved state, force-stop, offline và ghi chú đã bị xóa.
- [ ] Không suy rằng UI đã có Content ngay khi ViewModel constructor hoàn thành.

## 21. Tổng kết

**Khởi tạo lại UI state sau khi tiến trình bị hủy là quá trình dựng lại, không phải khôi phục các object trong RAM.** Android có thể cung cấp saved state nhỏ như ID ghi chú nếu task được phục hồi; ViewModel mới dựa vào ID đó để đăng ký repository Flow, nhận dữ liệu Room đã lưu và phát các trạng thái `Loading`, `Content`, `NotFound` hoặc `Error` cho Compose.

Trong kiến trúc Kotlin/Jetpack Compose, **Room** giữ dữ liệu, **SavedStateHandle** giúp tái tạo ngữ cảnh màn hình trong điều kiện khôi phục phù hợp, **ViewModel + StateFlow** dựng trạng thái giao diện mới, còn **WorkManager** điều phối công việc đồng bộ bền vững. Tách rõ các vòng đời này giúp ứng dụng ổn định khi thiết bị thiếu bộ nhớ, khi người dùng quay lại từ nền và khi mạng không khả dụng.

