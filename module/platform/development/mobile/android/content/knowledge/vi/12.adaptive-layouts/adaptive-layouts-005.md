# Giữ lựa chọn ghi chú khi đổi bố cục

> **Học phần:** Bố cục thích ứng  
> **Bối cảnh ứng dụng:** Phát triển Android với Kotlin và Jetpack Compose, màn hình quản lý ghi chú có ViewModel và Flow, lưu trữ bằng Room, đồng bộ ngoại tuyến bằng WorkManager. Mục tiêu của bài là giữ đúng ghi chú người dùng đang chọn khi cửa sổ chuyển giữa bố cục một cột và hai cột trên điện thoại, máy tính bảng hoặc thiết bị gập.

## 1. Tình huống và mục tiêu học tập

Một ứng dụng ghi chú có danh sách bên trái và vùng chi tiết bên phải trên màn hình rộng. Khi không đủ không gian, ứng dụng chỉ hiển thị một vùng tại một thời điểm: danh sách **hoặc** chi tiết. Người dùng chọn ghi chú số 42 trên điện thoại, xoay sang ngang hoặc kéo cửa sổ lớn hơn, rồi thu nhỏ trở lại.

Yêu cầu là **ghi chú số 42 vẫn được chọn**, không tự chuyển sang ghi chú đầu tiên, không trở về màn hình trống và không yêu cầu nhấn chọn lại chỉ vì bố cục thay đổi.

Sau bài học, bạn có thể:

1. Phân biệt **danh tính ghi chú được chọn** với **bố cục đang hiển thị** và **trang/pane đang được xem**.
2. Giữ lựa chọn bằng một nguồn sự thật dùng chung, thay vì hai biến `remember` trong hai nhánh UI.
3. Tổ chức trạng thái bằng `ViewModel`, `SavedStateHandle` và `StateFlow`; lấy nội dung thực từ Room.
4. Thiết kế bố cục một pane và hai pane bằng Compose, giữ lựa chọn khi độ rộng cửa sổ thay đổi.
5. Quy định hành vi Back, thay đổi ghi chú, xóa ghi chú và khôi phục sau tái tạo Activity.
6. Kiểm thử trên emulator, máy tính bảng, thiết bị gập và các chế độ chia cửa sổ.

> **Phạm vi:** Đây là bài về **bảo toàn lựa chọn trong UI thích ứng**, không phải bài hướng dẫn lưu toàn bộ nội dung ghi chú hay triển khai một hệ thống điều hướng đầy đủ. Những thành phần Room và WorkManager được đưa vào để xác định rõ trách nhiệm của từng tầng.

## 2. Mô hình tư duy: chọn gì khác với hiện như thế nào

Có ba câu hỏi khác nhau:

| Câu hỏi | Ví dụ trạng thái | Tầng sở hữu phù hợp |
|---|---|---|
| **Ghi chú nào đang được chọn?** | `selectedNoteId = 42L` | ViewModel / trạng thái màn hình dùng chung. |
| **Cửa sổ đang rộng hay hẹp?** | `twoPane = true/false` | Compose tính từ không gian bố cục hiện tại hoặc API thích ứng. |
| **Khi hẹp đang xem danh sách hay chi tiết?** | `showDetailOnCompact = true/false` | Trạng thái điều hướng/pane, có thể đặt ở ViewModel hoặc back stack. |

Không nên dùng biến độ rộng màn hình để **tính lại lựa chọn**. Độ rộng chỉ quyết định **cách trình bày** cùng một lựa chọn.

```mermaid
flowchart TD
    A["Room: danh sách ghi chú"] --> B["ViewModel: uiState"]
    C["SavedStateHandle: selectedNoteId"] --> B
    D["Trạng thái pane khi hẹp"] --> B
    B --> E["Compose: đọc state"]
    F["Độ rộng cửa sổ / thông tin gập"] --> G{"Bố cục hiện tại"}
    E --> G
    G -->|Một pane| H["Danh sách HOẶC chi tiết của ID đã chọn"]
    G -->|Hai pane| I["Danh sách + chi tiết của cùng ID"]
    H -->|Người dùng chọn ghi chú| C
    I -->|Người dùng chọn ghi chú| C
```

Nhìn vào sơ đồ, việc chuyển một pane sang hai pane **không** tạo thêm một ID đang chọn. Hai phiên bản UI cùng đọc một giá trị `selectedNoteId`.

## 3. Một số nguyên tắc cốt lõi

**Chọn bằng ID ổn định, không chọn bằng vị trí trong danh sách.** Chỉ số `selectedIndex = 0` có thể đổi ý nghĩa khi danh sách được sắp xếp, lọc, đồng bộ từ server hoặc thêm ghi chú. Một ID miền dữ liệu như khóa chính trong Room ổn định hơn.

**Không dùng “ghi chú đầu tiên” làm lựa chọn mặc định một cách âm thầm.** Nếu chưa có lựa chọn, màn hình rộng có thể hiển thị thông điệp “Chọn một ghi chú”. Nếu sản phẩm muốn tự chọn bản ghi đầu tiên, đó phải là quy tắc nghiệp vụ có chủ đích, áp dụng nhất quán và được kiểm thử.

**Không nhân đôi trạng thái lựa chọn giữa hai nhánh.** Danh sách và chi tiết phải lấy `selectedNoteId` từ cùng một chủ sở hữu. Nếu mỗi pane có `remember { mutableStateOf(...) }` riêng, khi đổi bố cục một pane bị gỡ khỏi composition, state cục bộ đó có thể mất.

**Không lưu cả ghi chú vào saved state.** Lưu ID nhỏ gọn trong `SavedStateHandle`; nội dung, trạng thái đồng bộ và sửa đổi phải nằm ở Room/repository. Việc cố lưu cả đối tượng lớn vào Bundle dễ gây phình trạng thái, dữ liệu cũ và giới hạn kích thước.

## 4. Ví dụ sai: lựa chọn nằm trong một nhánh bố cục

Xem đoạn mã cố ý có vấn đề:

```kotlin
@Composable
fun WrongAdaptiveNotes(
    notes: List<NoteEntity>,
    useTwoPanes: Boolean
) {
    if (useTwoPanes) {
        var selectedId by remember { mutableStateOf<Long?>(null) }
        // Hiển thị danh sách + ghi chú selectedId.
    } else {
        var selectedId by remember { mutableStateOf<Long?>(null) }
        // Hiển thị danh sách hoặc chi tiết.
    }
}
```

Hai biến `selectedId` nằm trong **hai nhóm composition khác nhau**. Khi điều kiện `useTwoPanes` thay đổi, nhánh cũ rời composition và nhánh mới có thể được tạo với `null`. Việc bố cục thay đổi đã vô tình làm mất danh tính lựa chọn.

Bản sửa tối thiểu cho ví dụ cục bộ:

```kotlin
@Composable
fun LocalAdaptiveNotes(
    notes: List<NoteEntity>,
    useTwoPanes: Boolean
) {
    var selectedId by rememberSaveable {
        mutableStateOf<Long?>(null)
    }

    if (useTwoPanes) {
        // Danh sách và chi tiết đều dùng selectedId.
    } else {
        // Pane đang xem vẫn đọc cùng selectedId.
    }
}
```

Đặt `rememberSaveable` **bên ngoài nhánh điều kiện** giúp state chung tồn tại qua recomposition và nhiều lần tái tạo Activity khi Compose có cơ chế lưu/khôi phục thích hợp. Tuy nhiên, với màn hình thực tế có điều hướng, nhiều thành phần cần dùng chung và dữ liệu Room, thường nên **nâng state lên ViewModel**, dùng `SavedStateHandle` cho ID cần khôi phục.

**Giới hạn của `rememberSaveable`:** nó không thay thế cơ chế lưu trữ bền vững. Khi composable bị gỡ hẳn khỏi cây và không có `SaveableStateHolder` hoặc back stack quản lý lưu state, không nên giả định lựa chọn cục bộ còn đó. Việc khôi phục cũng phụ thuộc đường đi lưu/khôi phục trạng thái của Android.

## 5. Thiết kế trạng thái màn hình

Ta sử dụng hai thông tin độc lập:

- `selectedNoteId`: ghi chú nào đang được chọn; `null` nghĩa là chưa chọn.
- `showDetailOnCompact`: khi cửa sổ hẹp, đang ưu tiên mở pane chi tiết hay pane danh sách.

Sự tách biệt này cho phép **bấm Back từ chi tiết về danh sách trên điện thoại nhưng vẫn giữ ID đang chọn**. Khi chuyển lại màn hình rộng, pane chi tiết vẫn biết ghi chú được chọn gần nhất.

Ví dụ mô hình:

```kotlin
data class NotesUiState(
    val notes: List<NoteEntity> = emptyList(),
    val selectedNoteId: Long? = null,
    val showDetailOnCompact: Boolean = false,
    val isLoading: Boolean = true
)
```

`isLoading` phân biệt “Room chưa phát kết quả” với “Room đã trả danh sách rỗng”. Khi loading kết thúc, danh sách trống thực sự là dữ liệu hợp lệ.

Tùy yêu cầu sản phẩm, trạng thái pane trên điện thoại cũng có thể được quản lý bằng **Navigation back stack** thay vì một Boolean. Khi đó, **route hiện tại** trả lời câu hỏi pane nào hiển thị, còn `selectedNoteId` vẫn không được suy ra từ kích thước cửa sổ. Ví dụ này dùng Boolean để làm nổi bật nguyên tắc giữ lựa chọn.

## 6. Dữ liệu Room với khóa chính ổn định

Ví dụ một entity ghi chú:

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
    val pendingSync: Boolean = false
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>
}

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteEntity>>
}
```

`NoteEntity.id` là **khóa định danh** được dùng để đánh dấu item đang chọn và tìm bản ghi tương ứng. Cần quy định ID không đổi khi sửa tiêu đề, nội dung, thứ tự hiển thị hoặc sau khi đồng bộ. Với dữ liệu từ server, nếu ID tạm khác ID sau đồng bộ, repository phải có quy tắc ánh xạ/tái định danh để tránh lựa chọn trỏ tới một ID không còn tồn tại.

`observeNotes()` trả `Flow`; khi Room có thay đổi phù hợp, UI nhận danh sách mới. **Không** giữ một bản sao riêng của toàn bộ `NoteEntity` làm “ghi chú được chọn” trong ViewModel rồi quên cập nhật theo Flow. Hãy lấy chi tiết tương ứng với `selectedNoteId` từ dữ liệu mới nhất hoặc có repository/DAO quan sát theo ID.

## 7. ViewModel giữ lựa chọn qua thay đổi bố cục

Ví dụ ViewModel có `SavedStateHandle`. Để lưu một giá trị đơn giản và dễ khôi phục, ta dùng sentinel `NO_SELECTION = -1L`, với giả định ID ghi chú hợp lệ **dương**. Nếu domain cho phép ID âm, phải chọn biểu diễn khác không xung đột.

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    private val repository: NotesRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    private companion object {
        const val KEY_SELECTED_ID = "selected_note_id"
        const val KEY_DETAIL_OPEN = "compact_detail_open"
        const val NO_SELECTION = -1L
    }

    private val selectedIdState =
        savedStateHandle.getStateFlow(KEY_SELECTED_ID, NO_SELECTION)

    private val compactDetailState =
        savedStateHandle.getStateFlow(KEY_DETAIL_OPEN, false)

    val uiState: StateFlow<NotesUiState> = combine(
        repository.observeNotes(),
        selectedIdState,
        compactDetailState
    ) { notes, selectedId, detailOpen ->
        NotesUiState(
            notes = notes,
            selectedNoteId = selectedId.takeIf { it != NO_SELECTION },
            showDetailOnCompact = detailOpen,
            isLoading = false
        )
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = NotesUiState()
    )

    fun selectNote(id: Long) {
        require(id > 0L) { "ID ghi chú phải dương" }
        savedStateHandle[KEY_SELECTED_ID] = id
        savedStateHandle[KEY_DETAIL_OPEN] = true
    }

    fun showListOnCompact() {
        // Đổi pane nhưng KHÔNG xóa ID được chọn.
        savedStateHandle[KEY_DETAIL_OPEN] = false
    }

    fun clearSelection() {
        // Chỉ gọi khi người dùng hoặc nghiệp vụ muốn bỏ lựa chọn.
        savedStateHandle[KEY_SELECTED_ID] = NO_SELECTION
        savedStateHandle[KEY_DETAIL_OPEN] = false
    }
}
```

**Từng lớp trách nhiệm:**

1. `NotesRepository.observeNotes()` cung cấp dữ liệu đã lưu hoặc đồng bộ.
2. `selectedIdState` giữ danh tính lựa chọn; thay đổi kích thước cửa sổ **không ghi** vào khóa này.
3. `compactDetailState` chỉ ghi nhận pane cần ưu tiên khi màn hình hẹp.
4. `combine` tạo `NotesUiState` từ dữ liệu và hai giá trị điều khiển UI.
5. `stateIn(viewModelScope, WhileSubscribed(...))` chia sẻ trạng thái màn hình cho Compose và tránh tạo nguồn Flow riêng cho từng pane.
6. `SavedStateHandle` lưu các giá trị nhỏ, có thể phục hồi trong những trường hợp Android hỗ trợ lưu/khôi phục trạng thái. ViewModel sống qua nhiều thay đổi cấu hình nếu cùng `ViewModelStoreOwner`; nó **không** sống qua process death.
7. `selectNote` đặt ID và mở pane chi tiết; `showListOnCompact` chỉ thay đổi cách xem, không mất lựa chọn.

**Ranh giới ví dụ:** ViewModel này giả định cùng một instance được cấp cho màn hình thích ứng, qua factory/dependency injection thích hợp. Nếu tạo hai ViewModel riêng ở hai pane hoặc hai entry điều hướng khác nhau, mỗi bên vẫn có state riêng. Khi cần dùng một lựa chọn chung, phải xác định ViewModel owner chung hoặc đưa state đến tầng sở hữu cao hơn.

Ở một hệ thống phức tạp, cần điều phối các cập nhật nhiều khóa `SavedStateHandle` thành một hành động UI nhất quán và tránh xử lý trạng thái trung gian không mong muốn; ở đây các cập nhật đơn giản được sử dụng để minh họa. Nếu có navigation back stack, nên thống nhất Boolean pane với tuyến điều hướng để không có hai nguồn sự thật mâu thuẫn.

## 8. Compose tạo một pane hoặc hai pane nhưng dùng cùng lựa chọn

Để minh họa một cách dễ chạy, ví dụ dùng `BoxWithConstraints` và ngưỡng **600 dp của vùng chứa**. Đây chỉ là **ngưỡng cho bản mẫu**, không phải quy tắc cố định cho mọi điện thoại, tablet, thiết bị gập hay cửa sổ bị chia.

### 8.1. Các composable hiển thị danh sách và chi tiết

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesListPane(
    notes: List<NoteEntity>,
    selectedNoteId: Long?,
    onSelectNote: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier = modifier) {
        if (notes.isEmpty()) {
            item {
                Text("Chưa có ghi chú", Modifier.padding(16.dp))
            }
        } else {
            items(items = notes, key = { it.id }) { note ->
                ListItem(
                    headlineContent = { Text(note.title) },
                    supportingContent = {
                        if (note.id == selectedNoteId) {
                            Text("Đang được chọn")
                        }
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable { onSelectNote(note.id) }
                )
            }
        }
    }
}

@Composable
fun NoteDetailPane(
    note: NoteEntity?,
    hadSelection: Boolean,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier.padding(16.dp)) {
        when {
            note != null -> {
                Text(note.title)
                Text(note.body)
            }
            hadSelection -> {
                Text("Ghi chú đã chọn không còn khả dụng")
            }
            else -> {
                Text("Chọn một ghi chú từ danh sách")
            }
        }
    }
}
```

Dùng `key = { it.id }` cho item giúp Compose phân biệt phần tử khi thứ tự thay đổi; nhưng `key` trong `LazyColumn` **không thay thế** state lựa chọn ở ViewModel.

`hadSelection` giúp phân biệt hai trường hợp `note == null`: chưa chọn gì, hoặc đã chọn một ID nhưng bản ghi không còn có trong danh sách hiện tại. Không nên âm thầm đổi sang bản ghi đầu tiên trong trường hợp thứ hai.

### 8.2. Một UI thích ứng thống nhất

```kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesAdaptiveContent(
    state: NotesUiState,
    onSelectNote: (Long) -> Unit,
    onBackToList: () -> Unit
) {
    if (state.isLoading) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center
        ) {
            CircularProgressIndicator()
        }
        return
    }

    val selected = state.notes.firstOrNull {
        it.id == state.selectedNoteId
    }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val twoPane = maxWidth >= 600.dp
        val detailOnCompact =
            state.showDetailOnCompact && state.selectedNoteId != null

        BackHandler(enabled = !twoPane && detailOnCompact) {
            onBackToList()
        }

        if (twoPane) {
            Row(modifier = Modifier.fillMaxSize()) {
                NotesListPane(
                    notes = state.notes,
                    selectedNoteId = state.selectedNoteId,
                    onSelectNote = onSelectNote,
                    modifier = Modifier.weight(1f)
                )
                VerticalDivider(Modifier.fillMaxHeight())
                NoteDetailPane(
                    note = selected,
                    hadSelection = state.selectedNoteId != null,
                    modifier = Modifier.weight(1.2f)
                )
            }
        } else if (detailOnCompact) {
            NoteDetailPane(
                note = selected,
                hadSelection = true,
                modifier = Modifier.fillMaxSize()
            )
        } else {
            NotesListPane(
                notes = state.notes,
                selectedNoteId = state.selectedNoteId,
                onSelectNote = onSelectNote,
                modifier = Modifier.fillMaxSize()
            )
        }
    }
}
```

`BoxWithConstraints` cung cấp `maxWidth` **theo không gian bố cục thực tế** tại vị trí composable, không nhất thiết bằng chiều rộng vật lý toàn thiết bị. Trong ví dụ, `twoPane` chỉ quyết định UI cần dựng theo kiểu nào; **không gọi `selectNote` và không xóa lựa chọn** trong nhánh chuyển layout.

`BackHandler` chỉ được bật khi đang xem pane chi tiết ở chế độ hẹp. Nhấn Back đưa người dùng về danh sách bằng `showListOnCompact`; giá trị `selectedNoteId` vẫn giữ nguyên để highlight hoặc mở chi tiết khi cửa sổ rộng trở lại.

Lưu ý về `BackHandler`: với ứng dụng dùng Navigation và back stack thật, hãy tích hợp hành vi Back vào bộ điều hướng, tránh tạo hai đường xử lý Back xung đột. Ví dụ này không giả định có NavHost.

### 8.3. Composable kết nối với ViewModel

```kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue

@Composable
fun NotesScreen(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesAdaptiveContent(
        state = state,
        onSelectNote = viewModel::selectNote,
        onBackToList = viewModel::showListOnCompact
    )
}
```

Trong Android, `collectAsStateWithLifecycle()` giúp thu thập Flow theo lifecycle phù hợp, tránh giữ collector UI khi màn hình không hoạt động. `StateFlow` được ViewModel chia sẻ cho tất cả phần hiển thị, còn dữ liệu Room giữ nội dung ghi chú qua các lần tạo lại.

Đây là các đoạn ví dụ ở mức màn hình; khi ghép vào project thật phải thêm các dependency tương ứng (Room, lifecycle-viewmodel, lifecycle-runtime-compose, Activity Compose, Material 3) và cấu hình cung cấp ViewModel/repository qua factory hoặc DI.

## 9. Diễn tiến cụ thể khi đổi bố cục

Giả sử Room có ba bản ghi với ID 10, 42 và 90. Người dùng chọn ID **42**. Theo cách hiện thực trên:

| Thao tác | `selectedNoteId` | `showDetailOnCompact` | Điều người dùng thấy |
|---|---:|---|---|
| Mở ở cửa sổ 420 dp, chưa chọn | `null` | `false` | Danh sách ghi chú. |
| Chạm ghi chú 42 | `42L` | `true` | Chi tiết ghi chú 42. |
| Mở rộng cửa sổ đến 840 dp | `42L` | `true` | Danh sách + chi tiết 42; item 42 được đánh dấu. |
| Thu nhỏ lại 420 dp | `42L` | `true` | Vẫn là chi tiết 42. |
| Nhấn Back về danh sách | `42L` | `false` | Danh sách, item 42 vẫn được đánh dấu. |
| Mở rộng lại 840 dp | `42L` | `false` | Danh sách + chi tiết 42. |
| Chọn ghi chú 90 | `90L` | `true` | Chi tiết 90 hoặc hai pane với ID 90. |

Điểm quan trọng: kích thước đổi nhưng **không có hành động chọn một ghi chú mới**. Do đó, nó không nên làm `selectedNoteId` đổi.

Trong thiết kế khác, người dùng nhấn Back từ chi tiết có thể được yêu cầu **bỏ lựa chọn**. Điều đó không sai nếu là quyết định UX nhất quán. Nhưng hành động “đổi bố cục” và hành động “bỏ lựa chọn” vẫn phải được tách riêng.

## 10. Thiết bị gập, tablet và giới hạn của ngưỡng 600 dp

`maxWidth >= 600.dp` minh họa điều kiện đơn giản để học **đường dữ liệu selection → UI**. Ở sản phẩm Android thích ứng, cần xét thêm:

- **Window size class**: kích thước cửa sổ hiện có cho ứng dụng, không chỉ hướng dọc/ngang hoặc độ lớn vật lý của màn hình.
- **Multi-window**: một tablet lớn có thể chạy ứng dụng trong cửa sổ rất hẹp.
- **Fold posture / bản lề**: dù tổng chiều rộng lớn, nội dung có thể không được đặt xuyên qua vùng bản lề hoặc vùng ngăn cách vật lý.
- **Khu vực hệ thống và inset**: thanh hệ thống, bàn phím ảo và các vùng không thể tương tác làm thay đổi không gian sử dụng.
- **Khả năng truy cập và cỡ chữ**: hai pane quá hẹp có thể khó dùng khi người dùng tăng kích thước chữ.

Trong dự án thực tế, cân nhắc **Material 3 adaptive layout** và các thành phần list-detail scaffold/pane navigator tương ứng với phiên bản thư viện đang sử dụng. Chúng có thể đưa ra chiến lược phân pane dựa trên không gian và thông tin gập thay vì tự viết ngưỡng cố định. Tuy nhiên, ngay cả khi chuyển sang adaptive scaffold, **danh tính lựa chọn vẫn là state riêng** do ViewModel hoặc tuyến điều hướng quản lý.

Ví dụ sơ đồ bố cục:

```text
Cửa sổ hẹp (một pane)                Cửa sổ rộng (hai pane)

+--------------------+              +----------------+--------------------+
| Danh sách          |              | Danh sách      | Chi tiết ghi chú 42 |
|  10 - Ý tưởng      |              |  10            |                    |
| >42 - Công việc    |  <---->      | >42 [selected] | Tiêu đề...         |
|  90 - Nhật ký      |              |  90            | Nội dung...        |
+--------------------+              +----------------+--------------------+

Khi cửa sổ hẹp đã mở chi tiết:
+--------------------+
| Chi tiết ghi chú 42|
| [Back -> danh sách]|
+--------------------+
```

Không nên suy luận **cứ tablet là hai pane** hoặc **cứ điện thoại là một pane**. Quyết định dựa trên không gian khả dụng và bố cục có thể sử dụng được, trong khi selected ID độc lập với quyết định ấy.

## 11. Khi dùng Navigation: selection và back stack phải nhất quán

Nếu ứng dụng đã dùng Navigation Compose hoặc API điều hướng thích ứng, có thể có route `notes` và `notes/{noteId}`. Route xác định người dùng **đang ở màn hình/pane nào** và có thể chứa ID ghi chú.

Cần phân biệt hai trường hợp:

**Một điểm điều hướng sang chi tiết trên màn hình hẹp:**

1. Người dùng chọn ID 42 trong danh sách.
2. ViewModel cập nhật `selectedNoteId = 42L` hoặc route điều hướng ghi nhận ID 42 theo kiến trúc.
3. Màn hình hẹp hiển thị chi tiết, Back trở về danh sách.
4. Trên màn hình rộng, có thể hiển thị danh sách và chi tiết 42 đồng thời.

**Deep link mở thẳng ghi chú 42:**

1. Giải mã và xác thực ID từ URL/route, không tin dữ liệu chuỗi bất kỳ.
2. Đặt ID lựa chọn cho màn hình hoặc cung cấp ID qua `SavedStateHandle` của đúng back stack entry.
3. Hẹp: vào chi tiết ghi chú 42. Rộng: cả danh sách và chi tiết đều trỏ đến ID 42.
4. Nếu ID không tồn tại trong Room, hiển thị trạng thái không tìm thấy, không đổi sang ID khác một cách âm thầm.

Tránh tình huống route nói “ghi chú 42” trong khi ViewModel vẫn giữ “ghi chú 90”. Hãy quy định **nguồn sự thật cuối cùng**: ví dụ route là đầu vào khi mở màn hình, rồi cập nhật ViewModel; hoặc state điều hướng được biểu diễn từ cùng đối tượng lựa chọn. Không giữ hai biến độc lập rồi dựa vào recomposition để chúng “tự khớp”.

Việc dùng pane navigator có thể quản lý lịch sử quay lại/hiển thị pane, nhưng nó không thay cho repository/Room lưu nội dung, cũng không thay cho quy tắc selection nếu sản phẩm muốn giữ ID qua thay đổi bố cục.

## 12. Khi bản ghi thay đổi, bị lọc hoặc bị xóa

Chọn một ID ổn định chưa đủ nếu nội dung của ID đó có thể thay đổi do Room/WorkManager.

### Sắp xếp và tìm kiếm

Nếu bản ghi số 42 chuyển từ vị trí thứ 1 xuống vị trí thứ 9 do sắp xếp, `selectedNoteId` vẫn là `42L`. Khi danh sách được lọc và không còn hiển thị item 42, có hai chính sách hợp lý:

- **Giữ lựa chọn** và tiếp tục hiển thị chi tiết của 42 (nếu nguồn chi tiết độc lập), dù item không còn trong danh sách đã lọc.
- **Bỏ hoặc chuyển lựa chọn có chủ đích** nếu quy tắc sản phẩm yêu cầu chỉ được chọn item đang hiển thị.

Ví dụ này tìm chi tiết bằng `state.notes.firstOrNull { it.id == state.selectedNoteId }`, nên khi dữ liệu được truyền vào đã bị lọc và không có ID 42, vùng chi tiết sẽ hiển thị “không còn khả dụng”. Trong hệ thống có bộ lọc, nên cân nhắc **quan sát chi tiết theo ID tại repository** thay vì bắt buộc nó phải xuất hiện trong danh sách đã lọc. Không tự nhảy sang item ở cùng chỉ số cũ.

### Xóa ghi chú

Nếu ID 42 bị xóa khỏi Room khi đang chọn:

1. Flow phát danh sách mới.
2. `selectedNoteId` vẫn là 42 cho đến khi logic nghiệp vụ quyết định.
3. `firstOrNull` không tìm thấy dữ liệu, UI hiển thị “Ghi chú đã chọn không còn khả dụng”.
4. Người dùng có thể nhấn Back, chọn ghi chú khác hoặc UI có thể cung cấp hành động “Bỏ lựa chọn”.

Một lựa chọn khác là tự clear selection **chỉ khi repository đã xác nhận bản ghi thực sự bị xóa**, không phải lúc danh sách tạm rỗng do đang loading. Vì thế cần phân biệt trạng thái loading, danh sách đã tải và lỗi.

### Thay đổi ID sau đồng bộ

Nếu ghi chú được tạo offline bằng ID cục bộ và server trả ID khác, đừng tùy tiện thay khóa mà quên cập nhật selection. Có thể giữ một **khóa local ổn định** và lưu server ID thành trường riêng, hoặc thực hiện chuyển đổi ID có chủ đích. Không dùng vị trí trong danh sách làm phương án né vấn đề.

## 13. Khôi phục sau thay đổi cấu hình và process death

Hai loại sự kiện khác nhau:

| Sự kiện | ViewModel | `SavedStateHandle` | Room |
|---|---|---|---|
| Recomposition vì state đổi | Instance vẫn được dùng trong composition hiện tại nếu owner không đổi. | Giữ cùng dữ liệu. | Không liên quan trực tiếp đến quá trình vẽ lại. |
| Xoay máy / đổi cấu hình | Thường được giữ nếu cùng `ViewModelStoreOwner` đúng cơ chế. | Tiếp tục chứa các khóa đã ghi. | Dữ liệu bền vững không mất. |
| Cửa sổ thu phóng nhưng Activity không tái tạo | ViewModel không cần tạo lại. | Giữ lựa chọn. | Không thay đổi. |
| Process death và hệ thống khôi phục saved state | ViewModel mới được tạo. | Có thể nhận lại ID/pane từ state đã được hệ thống lưu. | Cung cấp lại nội dung ghi chú. |
| Force-stop, xóa dữ liệu hoặc không có đường khôi phục saved state | Không nên trông chờ state UI cũ. | Không bảo đảm còn ID. | Dữ liệu Room vẫn tùy việc app data có bị xóa hay không. |

**Không hứa `SavedStateHandle` là database.** Việc khôi phục state phụ thuộc cơ chế hệ thống lưu và restore, thời điểm cập nhật/ghi trạng thái và cách ứng dụng được mở lại. Nếu sản phẩm cần **nhớ ghi chú đang chọn qua mọi lần mở lại**, lưu ID lựa chọn như một preference bền vững bằng DataStore hoặc trong tầng dữ liệu phù hợp, không dựa duy nhất vào `SavedStateHandle`.

Với một ghi chú đang sửa dở, phải thiết kế riêng việc lưu nháp. Nếu chỉ lưu ID lựa chọn nhưng trường soạn thảo giữ nội dung trong `remember` của pane, đổi layout có thể làm mất bản nháp. Đó là một yêu cầu **khác** với giữ selection: draft có thể cần ViewModel, `SavedStateHandle` cho dữ liệu nhỏ hoặc Room cho nội dung cần lưu bền vững.

## 14. Đồng bộ ngoại tuyến và WorkManager không được đổi selection ngoài ý muốn

Ứng dụng dùng Room làm nguồn dữ liệu cục bộ và WorkManager đồng bộ khi có mạng:

```mermaid
sequenceDiagram
    participant UI as Compose một/hai pane
    participant VM as NotesViewModel
    participant DB as Room
    participant WM as WorkManager
    UI->>VM: selectNote(42)
    VM-->>UI: selectedNoteId = 42
    UI->>VM: Sửa nội dung ghi chú 42
    VM->>DB: Lưu dữ liệu + pendingSync
    DB-->>UI: Flow phát nội dung mới
    WM->>DB: Đọc pending notes khi có mạng
    WM->>DB: Lưu kết quả đồng bộ
    DB-->>UI: Flow phát trạng thái mới
    Note over VM,UI: ID lựa chọn giữ 42 nếu bản ghi còn hợp lệ
```

WorkManager chỉ xử lý vòng đời công việc nền, ràng buộc và retry; nó **không biết** người dùng đang xem một hay hai pane, và không nên tự đặt selection về bản ghi đầu tiên sau mỗi lần đồng bộ. Việc upsert/sắp xếp danh sách phải giữ ID ổn định như đã phân tích.

Nếu đồng bộ làm mất ghi chú đang chọn do xóa từ server hoặc xung đột, xử lý đó thuộc chính sách dữ liệu/UX: có thể thông báo không còn ghi chú, cho phép khôi phục hoặc chuyển về danh sách bằng hành động rõ ràng. Không giấu sự kiện bằng cách chọn một dòng khác mà không báo người dùng.

## 15. Kiểm thử thay đổi bố cục trên thiết bị và trong Compose

Các bước thử nghiệm phải xác minh **giá trị lựa chọn**, **pane đang hiển thị**, và **dữ liệu thực của ghi chú** — không chỉ xác nhận giao diện không crash.

| Kịch bản | Thao tác | Kết quả mong đợi |
|---|---|---|
| Hẹp → rộng → hẹp | Chọn ID 42, thay kích thước 420 → 840 → 420 dp | Vẫn chọn ID 42; chi tiết không nhảy sang ID khác. |
| Hẹp: Back từ chi tiết | Chọn 42, nhấn Back | Danh sách hiện ra, item 42 vẫn được đánh dấu trong thiết kế ví dụ. |
| Rộng: đổi lựa chọn | Hiển thị hai pane, chạm ID 90 | Pane chi tiết chuyển đúng sang 90; không thay đổi kích thước. |
| Thay đổi thứ tự Room | Chọn 42 rồi thêm ID 100 hoặc đổi sort | Vẫn là ID 42, không phải vị trí thứ 2. |
| Xóa ghi chú được chọn | Chọn 42, xóa từ Room | Có thông báo không khả dụng hoặc đường bỏ lựa chọn theo UX; không crash. |
| Chuyển sang multi-window | Từ cửa sổ rộng thu hẹp tới một pane | Selection không bị khởi tạo lại. |
| Xoay thiết bị | Chọn 42, xoay dọc/ngang | Cùng selection nếu owner/saved state được giữ đúng. |
| Khôi phục sau process death | Chọn 42, để hệ thống lưu state rồi mô phỏng kill/restore phù hợp | Khôi phục ID khi saved state tồn tại; nội dung tải lại từ Room. |
| Room đang tải | Mở màn hình trước khi Flow phát đầu tiên | Hiển thị loading, không kết luận “không tìm thấy” quá sớm. |
| Font lớn và thiết bị gập | Tăng cỡ chữ/thử bản lề và chuyển tư thế | Pane không bị bóp méo hoặc hiển thị trên vùng bất khả dụng. |

Có thể thử hai kích thước trong **Compose Preview** với một composable giao diện thuần nhận `NotesUiState` giả lập, vì `NotesAdaptiveContent` không bắt buộc ViewModel. Việc dựng Preview ở 420 dp và 840 dp chỉ giúp kiểm tra bố cục; kiểm tra **bảo toàn lựa chọn qua chuyển đổi** còn cần điều khiển cùng ViewModel khi thay đổi kích thước hoặc kiểm thử logic state.

Đối với màn hình dùng Navigation, thêm test cho Back và deep link. Đối với ứng dụng nhiều cửa sổ hoặc thiết bị gập, kiểm thử thay đổi kích thước **trong lúc cửa sổ đang mở**, không chỉ launch app hai lần ở hai cấu hình khác nhau.

### Một phép kiểm thử logic selection độc lập UI

Ý tưởng test với repository giả và ViewModel:

```kotlin
// Giả mã test: dùng fake repository và SavedStateHandle.
val viewModel = NotesViewModel(
    repository = fakeRepositoryWithIds(10L, 42L, 90L),
    savedStateHandle = SavedStateHandle()
)

viewModel.selectNote(42L)
// Xác nhận state phản ánh selectedNoteId = 42L.

viewModel.showListOnCompact()
// Xác nhận selectedNoteId vẫn là 42L,
// còn showDetailOnCompact = false.

// Thay layout chỉ ở UI; không gọi clearSelection().
```

Khi viết unit test thực tế, dùng `kotlinx-coroutines-test` để kiểm soát dispatcher Main và subscription của `stateIn(WhileSubscribed(...))`. `StateFlow` với chính sách này thường cần một collector hoạt động để upstream bắt đầu; đọc `value` ngay khi chưa có collector có thể chỉ nhận `initialValue`. Đừng nhầm đó là lỗi chọn ID bị mất.

## 16. Những lỗi phổ biến và cách sửa

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
|---|---|---|
| Mở rộng cửa sổ thì mất item đang chọn | `remember` nằm trong nhánh `if (twoPane)`. | Hoist selection ra ViewModel hoặc ít nhất ra ngoài nhánh. |
| Hai pane tô sáng hai ghi chú khác nhau | Mỗi pane có biến selection riêng. | Cùng dùng một `selectedNoteId`. |
| Xoay màn hình chọn ghi chú đầu tiên | Logic khởi tạo chọn item đầu chạy khi layout tạo lại. | Chỉ áp dụng default nếu được thiết kế rõ; khôi phục ID trước. |
| Sắp xếp danh sách làm nhảy sang ghi chú khác | Lưu `selectedIndex` thay vì ID. | Lưu khóa miền dữ liệu ổn định. |
| Nhấn Back ở màn hình hẹp làm quên lựa chọn | Back gọi `clearSelection()` dù chỉ cần hiện danh sách. | Tách `showListOnCompact()` khỏi `clearSelection()`. |
| Cửa sổ rộng không hiển thị chi tiết đúng sau deep link | Route và ViewModel giữ hai ID khác nhau. | Quy định nguồn sự thật và đồng bộ đầu vào route có chủ đích. |
| Ghi chú đang chọn bị xóa, UI crash | Dùng `!!` khi tra cứu ID không còn tồn tại. | Xử lý `null` và hiển thị trạng thái không khả dụng. |
| Process death khiến mất nội dung note | Chỉ lưu nội dung trong `remember`/`SavedStateHandle`. | Room cho dữ liệu, lưu ID nhỏ trong saved state. |
| Cùng một ghi chú nhưng hai cửa sổ liên tục gọi query | Mỗi pane tạo repository collector/state riêng không cần thiết. | Chia sẻ upstream trong ViewModel bằng `stateIn` khi phù hợp. |
| Hai pane đè lên bản lề | Quyết định chỉ dựa trên tổng chiều rộng, bỏ qua folding feature. | Dùng API adaptive/layout phù hợp tư thế và vùng hiển thị. |

## 17. Bài tập tự thực hành

### Bài 1 — Phát hiện lỗi state

Một màn hình có hai nhánh `if (expanded) ... else ...`, mỗi nhánh khai báo `var selectedId by remember { mutableStateOf<Long?>(null) }`. Người dùng chọn ghi chú 42 rồi xoay máy. Vì sao lựa chọn có thể mất? Hãy nêu ít nhất hai cách sửa với ưu/nhược điểm.

### Bài 2 — Back nhưng không bỏ selection

Màn hình hẹp đang xem chi tiết ID 42. Yêu cầu: khi nhấn Back phải hiện danh sách, vẫn tô sáng ID 42; khi mở cửa sổ rộng lại thì hiển thị chi tiết 42. Hãy cho biết nên thay đổi giá trị nào và **không** thay đổi giá trị nào trong `NotesViewModel`.

### Bài 3 — Thêm bộ lọc

Người dùng chọn ghi chú 42, rồi bật “chỉ hiện ghi chú chưa đồng bộ”, khiến ID 42 không còn trong danh sách đã lọc dù bản ghi còn trong Room. Giải thích vì sao `firstOrNull` trên danh sách đã lọc chưa đủ. Đề xuất cách tổ chức repository/DAO để hiển thị chi tiết đúng ID đã chọn.

### Bài 4 — Deep link và khôi phục

Ứng dụng mở từ đường dẫn tới note ID 90 khi đang dùng layout hai pane. Hãy mô tả cách tạo màn hình sao cho danh sách đánh dấu ID 90 và vùng chi tiết hiển thị ID 90; khi cửa sổ thu hẹp thì không tự chọn ghi chú khác. Phân biệt việc khôi phục ID và việc tải nội dung ghi chú.

### Bài 5 — Chính sách chọn pane

Đưa ra quy tắc cho ba tình huống: (a) chưa chọn ghi chú trên màn hình rộng; (b) chọn ghi chú ở màn hình hẹp; (c) từ chi tiết ở màn hình hẹp nhấn Back rồi mở rộng cửa sổ. Viết bảng trạng thái `selectedNoteId`, `showDetailOnCompact` và pane hiển thị.

### Gợi ý tự đối chiếu

**Bài 1.** Mỗi nhánh có `remember` riêng, nhánh bị gỡ khỏi composition có thể mất state. Cách đơn giản: đưa một biến `rememberSaveable` ra ngoài `if`; phù hợp UI cục bộ nhưng hạn chế khi luồng điều hướng phức tạp. Cách vững hơn: đưa `selectedNoteId` lên ViewModel và giữ ID qua `SavedStateHandle`; cần bảo đảm hai pane dùng cùng ViewModel owner.

**Bài 2.** Gọi `showListOnCompact()` đặt `showDetailOnCompact = false`; **không** đặt `selectedNoteId = null`. Khi rộng, hiển thị hai pane với ID 42. Chỉ gọi `clearSelection()` khi người dùng hoặc nghiệp vụ thật sự yêu cầu bỏ lựa chọn.

**Bài 3.** Danh sách được lọc không đại diện cho toàn bộ dữ liệu; ID 42 có thể đang được chọn nhưng không hiển thị trong kết quả lọc. Repository có thể cung cấp `observeNoteById(id): Flow<NoteEntity?>` riêng cho pane chi tiết, còn list dùng Flow có lọc. Giữ selection bằng ID ổn định.

**Bài 4.** Parse ID 90 từ route/deep link và đưa vào state lựa chọn theo kiến trúc điều hướng. Room/repository nạp bản ghi ID 90; không lưu cả note trong route hay `SavedStateHandle`. Kích thước cửa sổ chỉ quyết định một/hai pane, không quyết định ID được chọn.

**Bài 5.** (a) `null / false`: hai pane, bên phải hiện “Chọn một ghi chú”. (b) `42L / true`: màn hình hẹp hiện chi tiết 42. (c) `42L / false`: hẹp hiện danh sách và tô sáng 42; khi rộng hiện danh sách + chi tiết 42.

## 18. Tổng kết

Giữ lựa chọn khi đổi bố cục thực chất là **giữ một state mang danh tính dữ liệu độc lập với cây UI**. Danh sách, chi tiết và bố cục thích ứng cần đọc chung `selectedNoteId`. Độ rộng chỉ quyết định số pane; hành động Back chỉ đổi pane khi cần; việc sửa, xóa hoặc đồng bộ dữ liệu phải được xử lý theo ID và chính sách sản phẩm.

Trong kiến trúc Android dùng Kotlin và Jetpack Compose, cách triển khai thường gặp là **Room/Flow làm nguồn dữ liệu**, **ViewModel + StateFlow giữ trạng thái màn hình**, **SavedStateHandle lưu ID nhỏ phục vụ khôi phục**, và **WorkManager điều phối đồng bộ nền**. Khi tách rạch ròi *lựa chọn*, *hiển thị*, *điều hướng* và *dữ liệu bền vững*, ứng dụng hoạt động ổn định hơn trên điện thoại, máy tính bảng, cửa sổ chia đôi và thiết bị gập.

