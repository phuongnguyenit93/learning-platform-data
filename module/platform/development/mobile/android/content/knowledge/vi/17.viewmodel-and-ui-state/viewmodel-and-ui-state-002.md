# Thu thập StateFlow từ ViewModel bằng collectAsStateWithLifecycle trong Compose

Trong ứng dụng Android dùng **Kotlin và Jetpack Compose**, dữ liệu màn hình thường thay đổi theo thời gian: người dùng nhập từ khóa tìm ghi chú, Room phát danh sách mới, một thao tác lưu hoàn tất hoặc một tiến trình đồng bộ thay đổi trạng thái bản ghi. **ViewModel** nên cung cấp trạng thái có thể quan sát, còn Compose vẽ lại màn hình theo trạng thái đó.

Tuy nhiên, Compose và vòng đời Android không phải một thứ. Một màn hình có thể tạm chuyển vào nền hoặc bị điều hướng che khuất. Nếu nó tiếp tục thu thập luồng dữ liệu không cần thiết khi không còn ở trạng thái hoạt động, ứng dụng có thể lãng phí tài nguyên, giữ những công việc đắt đỏ lâu hơn cần thiết hoặc tạo hành vi khó dự đoán.

Để kết nối **`StateFlow` từ ViewModel** với **Compose** một cách nhận biết vòng đời, Android cung cấp `collectAsStateWithLifecycle()` trong thư viện `lifecycle-runtime-compose`. Bài thuộc chương **ViewModel và UI state** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, gắn với kiến trúc Compose → ViewModel → Repository → Room, cũng như bối cảnh các tác vụ nền WorkManager không phụ thuộc việc người dùng đang mở màn hình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `StateFlow` trong việc biểu diễn **UI state** và lý do Compose cần chuyển luồng thành `State<T>`.
2. Phân biệt `collectAsState()` và `collectAsStateWithLifecycle()` trong giao diện Android.
3. Thu thập `StateFlow` với cú pháp `val uiState by viewModel.uiState.collectAsStateWithLifecycle()`.
4. Hiểu mặc định **`Lifecycle.State.STARTED`**, các thời điểm bắt đầu/dừng thu thập và cách lấy **giá trị mới nhất** khi màn hình hoạt động lại.
5. Viết một màn hình danh sách ghi chú có **Route composable**, **Screen composable**, ViewModel và nguồn dữ liệu Room/Flow.
6. Biết khi nào dùng `stateIn(SharingStarted.WhileSubscribed(...))` để chia sẻ một nguồn Flow có nhiều subscriber.
7. Tránh những lỗi như `collect` ngay trong thân composable, lộ `MutableStateFlow` ra bên ngoài hoặc dùng `StateFlow` như hàng đợi sự kiện một lần.
8. Kiểm thử việc cập nhật UI, trạng thái loading/error và hành vi khi lifecycle thay đổi.

## 2. Từ dữ liệu đến màn hình: bốn lớp cần phân biệt

Xét một ứng dụng ghi chú:

- **Room DAO** phát danh sách ghi chú mới khi bảng thay đổi.
- **Repository** chuyển dữ liệu bền vững thành model phục vụ tầng nghiệp vụ/UI.
- **ViewModel** phối hợp nguồn dữ liệu, trạng thái tải, từ khóa tìm kiếm và lỗi thành `NotesUiState`.
- **Compose** nhận trạng thái, vẽ danh sách/nút và gửi sự kiện người dùng trở lại ViewModel.

```mermaid
flowchart TD
    A["Room DAO: Flow<List<NoteEntity>>"] --> B["Repository"]
    B --> C["ViewModel"]
    C --> D["StateFlow<NotesUiState>"]
    D --> E["collectAsStateWithLifecycle()"]
    E --> F["Compose State / tái tổ hợp"]
    F --> G["NotesScreen: TextField, danh sách, loading"]
    G --> H["Sự kiện người dùng"]
    H --> C
```

Đây là **luồng dữ liệu một chiều** (*unidirectional data flow*):

1. **State đi xuống**: ViewModel phát một giá trị `NotesUiState`.
2. **UI được vẽ lại**: Compose đọc giá trị state mới và cập nhật những phần cần thay đổi.
3. **Event đi lên**: người dùng nhập tìm kiếm hoặc chọn ghi chú; callback gọi hàm của ViewModel.
4. **Nguồn dữ liệu thay đổi**: ViewModel hoặc repository cập nhật dữ liệu; trạng thái mới lại được phát xuống.

Không nên để composable tự gọi DAO, tự giữ một coroutine quan sát Room vô thời hạn hoặc tự sửa `MutableStateFlow` công khai của ViewModel.

## 3. `StateFlow` và Compose `State` khác nhau thế nào?

### 3.1. `StateFlow` là luồng trạng thái nóng

`StateFlow<T>` trong Kotlin coroutines:

- **Luôn có giá trị hiện tại** có thể đọc bằng `value`.
- Là **hot flow**: đối tượng luồng tồn tại độc lập với việc có collector hay không.
- Khi collector mới bắt đầu, nó nhận **giá trị hiện tại**, sau đó nhận những giá trị được phát tiếp.
- **Conflated**: một collector chậm có thể bỏ qua các giá trị trung gian để theo kịp giá trị mới nhất.
- Các giá trị liên tiếp được so sánh theo `equals`; cập nhật “bằng” giá trị trước có thể không tạo emission mới.

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

private val _count = MutableStateFlow(0)
val count: StateFlow<Int> = _count.asStateFlow()
```

Đoạn code minh họa một thuộc tính trạng thái; trong ViewModel, `_count` nên là thuộc tính `private`, còn `count` là API chỉ đọc.

**Tại sao `StateFlow` hợp với UI state?** Khi màn hình được hiển thị lại, thường bạn cần **trạng thái mới nhất**, không phải phát lại từng bước loading hoặc từng giá trị người dùng đã gõ khi màn hình đang nền.

### 3.2. Compose `State<T>` phục vụ cơ chế quan sát UI

Compose biết những vị trí composable đã đọc một `State<T>`. Khi giá trị `State` thay đổi, Compose có thể lên lịch tái tổ hợp (*recomposition*) cho những phần liên quan.

```kotlin
val uiState by viewModel.uiState.collectAsStateWithLifecycle()
```

Ở đây:

- Phía **ViewModel** cung cấp `StateFlow<NotesUiState>`.
- `collectAsStateWithLifecycle()` chuyển luồng thành Compose `State<NotesUiState>` và quản lý việc thu thập theo vòng đời.
- Từ khóa Kotlin `by` giúp lấy trực tiếp giá trị `NotesUiState`, thay vì phải viết `uiState.value`.

Hai cách sau tương đương về ý nghĩa:

```kotlin
val state: State<NotesUiState> =
    viewModel.uiState.collectAsStateWithLifecycle()

Text(text = state.value.query)
```

```kotlin
val uiState by viewModel.uiState.collectAsStateWithLifecycle()

Text(text = uiState.query)
```

Cách dùng `by` thường ngắn và dễ đọc hơn trong Compose.

### 3.3. Không lẫn `Flow` và `StateFlow`

Một `Flow<NotesUiState>` thông thường **không buộc có giá trị ban đầu**; còn `StateFlow<NotesUiState>` luôn có `value`.

Do vậy, với `StateFlow`:

```kotlin
val uiState by viewModel.uiState.collectAsStateWithLifecycle()
```

Với một `Flow` chưa chuyển thành `StateFlow`, bạn thường cần truyền giá trị ban đầu:

```kotlin
val uiState by viewModel.uiStateFlowWithoutInitialValue
    .collectAsStateWithLifecycle(
        initialValue = NotesUiState()
    )
```

Tên `uiStateFlowWithoutInitialValue` trong đoạn cuối chỉ là một thuộc tính minh họa kiểu `Flow<NotesUiState>`. Trong ứng dụng có UI state cần giá trị hiện tại, ưu tiên ViewModel xuất `StateFlow` để hợp đồng rõ ràng.

## 4. Tại sao cần nhận biết lifecycle?

Một Activity/Fragment hoặc điểm đến Navigation có **Lifecycle**. Vòng đời này biểu thị lúc màn hình được tạo, bắt đầu hiển thị, có thể tương tác, chuyển nền và bị hủy.

`collectAsStateWithLifecycle()` mặc định thu thập khi lifecycle của owner đạt **ít nhất `Lifecycle.State.STARTED`**. Khi lifecycle xuống dưới ngưỡng này, việc thu thập cho Compose được dừng; khi đạt ngưỡng trở lại, nó bắt đầu lại.

| Trạng thái lifecycle | Thu thập theo mặc định `STARTED`? | Ý nghĩa thực tế |
| --- | --- | --- |
| `INITIALIZED` | Không | Owner chưa đạt trạng thái hoạt động; **không dùng** trạng thái này làm `minActiveState` |
| `CREATED` | Không | Có thể đã tạo cấu trúc màn hình nhưng chưa ở ngưỡng STARTED |
| `STARTED` | Có | Màn hình đạt trạng thái bắt đầu hiển thị |
| `RESUMED` | Có | Màn hình đang ở trạng thái tương tác cao nhất |
| Trở xuống `CREATED` sau `ON_STOP` | Không | Collector UI tạm dừng |
| `DESTROYED` | Không | Vòng đời kết thúc; công việc gắn với owner được giải phóng theo cơ chế tương ứng |

**Đừng đồng nhất `onPause()` với dừng thu thập.** Lifecycle có thể còn ở mức `STARTED` trong khoảng thời gian tạm dừng (ví dụ màn hình vẫn thấy một phần). Mặc định thu thập khi trạng thái ≥ STARTED, nên không có nghĩa “mất focus là ngừng ngay”.

### Sơ đồ thời gian

```mermaid
sequenceDiagram
    participant Owner as LifecycleOwner
    participant Flow as ViewModel StateFlow
    participant UI as Compose
    Owner->>UI: ON_START
    UI->>Flow: Bắt đầu collect
    Flow-->>UI: State A hiện tại
    Flow-->>UI: State B
    UI->>UI: Recompose theo B
    Owner->>UI: ON_STOP
    UI-xFlow: Dừng collect
    Note over Flow: StateFlow có thể tiếp tục nhận cập nhật
    Owner->>UI: ON_START
    UI->>Flow: Thu thập lại
    Flow-->>UI: State mới nhất (ví dụ D)
    UI->>UI: Recompose theo D
```

Khi quay lại màn hình, mục tiêu của **StateFlow** là cho UI thấy **giá trị hiện tại**, không nhất thiết hiển thị tuần tự mọi trạng thái B → C → D đã từng tồn tại khi màn hình không thu thập.

## 5. Cài dependency đúng chỗ

Để dùng extension này trong Android Compose, cần thư viện lifecycle tích hợp Compose:

```kotlin
// build.gradle.kts của module Android
dependencies {
    // Version lấy từ version catalog hoặc phiên bản
    // AndroidX Lifecycle tương thích do dự án quản lý.
    implementation(libs.androidx.lifecycle.runtime.compose)

    // Những dependency khác thường có trong app Compose:
    implementation(libs.androidx.lifecycle.viewmodel.compose)
}
```

**Đây là ví dụ dùng version catalog**: các alias `libs.androidx.lifecycle.runtime.compose` và `libs.androidx.lifecycle.viewmodel.compose` phải thực sự được khai báo trong dự án của bạn. Nếu dự án không có alias, thay bằng tọa độ artifact `androidx.lifecycle:lifecycle-runtime-compose` với phiên bản hợp lệ và `androidx.lifecycle:lifecycle-viewmodel-compose` khi dùng hàm `viewModel()` trong Compose.

Các import cơ bản:

```kotlin
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.StateFlow
import androidx.compose.runtime.getValue
```

Không nhập nhầm `collectAsState` từ Compose Runtime khi mục tiêu là **thu thập theo vòng đời Android**. `collectAsState` không tự thêm chính sách thu thập STARTED/STOPPED như `collectAsStateWithLifecycle`.

## 6. Định nghĩa UI state cho ứng dụng ghi chú

Một màn hình danh sách thường cần biết **đang tải**, **danh sách ghi chú**, **từ khóa tìm kiếm** và **lỗi**.

```kotlin
data class NoteSummary(
    val id: Long,
    val title: String,
    val preview: String
)

data class NotesUiState(
    val notes: List<NoteSummary> = emptyList(),
    val query: String = "",
    val isLoading: Boolean = true,
    val errorMessage: String? = null
)
```

Hãy để `NotesUiState` là một **snapshot bất biến về mặt sử dụng**:

- `val` tránh việc tầng UI trực tiếp thay đổi từng thuộc tính bên trong đối tượng.
- `List<NoteSummary>` là giao diện chỉ đọc; nên cung cấp danh sách không bị sửa từ bên ngoài.
- Khi cần cập nhật, tạo giá trị mới qua `copy()` hoặc một phép biến đổi tương đương.
- Tránh đưa `MutableList`/`MutableMap` dùng chung vào state rồi sửa tại chỗ; `StateFlow` và Compose có thể không nhận ra thay đổi dựa trên `equals`/observable state.

Ví dụ khi Room phát một ghi chú mới, ViewModel tạo `NotesUiState(notes = newNotes, ...)`. Compose chỉ cần đọc state, không cần tự gọi `refresh()` sau mỗi lần cập nhật DB nếu nguồn Flow được thiết kế đúng.

### Phân biệt loading, empty và error

`notes.isEmpty()` tự nó không đủ để diễn đạt giao diện:

- Ban đầu chưa nhận dữ liệu: có thể cần **Loading**.
- Đã tải xong nhưng không có ghi chú: **Empty**.
- Truy vấn/đọc dữ liệu lỗi: **Error**.
- Đã tải danh sách: **Content**.

Có thể dùng các cờ và trường như ví dụ, hoặc một `sealed interface` cho những trạng thái loại trừ nhau. Dù chọn cách nào, UI phải tránh tự suy luận “danh sách rỗng nghĩa là đang tải”.

## 7. Repository cung cấp Flow của ghi chú

Để ViewModel không phụ thuộc trực tiếp cấu trúc SQL, định nghĩa một interface:

```kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteSummary>>
}
```

Trong ứng dụng thật, một triển khai dùng Room có thể định nghĩa:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val title: String,
    val body: String
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeAll(): Flow<List<NoteEntity>>
}
```

Adapter repository:

```kotlin
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<NoteSummary>> =
        dao.observeAll().map { entities ->
            entities.map { entity ->
                NoteSummary(
                    id = entity.id,
                    title = entity.title,
                    preview = entity.body.take(120)
                )
            }
        }
}
```

`observeAll()` trả một **Flow quan sát Room**. Mỗi khi các bảng liên quan bị vô hiệu hóa do thay đổi dữ liệu, Room có thể thực hiện lại truy vấn và phát kết quả mới. Khi thích hợp, dùng `distinctUntilChanged()` ở tầng phù hợp nếu muốn bỏ các danh sách bằng nhau; không mặc định mọi thông báo invalidation đều tạo nội dung khác.

**Cần phân biệt:** Room DAO trả `Flow` là một nguồn dữ liệu có thể được thu thập lại, còn ViewModel xuất `StateFlow` đại diện **trạng thái hiện tại của màn hình**.

## 8. ViewModel xuất `StateFlow` chỉ đọc

Một triển khai dễ hiểu cho người mới là ViewModel giữ `MutableStateFlow` riêng tư và cập nhật nó khi repository phát dữ liệu:

```kotlin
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

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(NotesUiState())
    val uiState: StateFlow<NotesUiState> =
        _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            repository.observeNotes()
                .catch { error ->
                    if (error is CancellationException) throw error
                    _uiState.update { current ->
                        current.copy(
                            isLoading = false,
                            errorMessage = "Không thể tải ghi chú"
                        )
                    }
                }
                .collect { latestNotes ->
                    _uiState.update { current ->
                        current.copy(
                            notes = latestNotes,
                            isLoading = false,
                            errorMessage = null
                        )
                    }
                }
        }
    }

    fun onQueryChanged(newQuery: String) {
        _uiState.update { current ->
            current.copy(query = newQuery)
        }
    }
}
```

### Những quyết định quan trọng

1. **`_uiState` là private**: Compose không tự gán `_uiState.value` từ bên ngoài.
2. **`uiState` là `StateFlow` chỉ đọc**: màn hình có quyền quan sát nhưng không có quyền sửa nguồn trạng thái.
3. **`viewModelScope.launch`**: công việc của ViewModel được quản lý theo vòng đời ViewModel, không theo sự tồn tại của một composable cụ thể.
4. **`update { old -> ... }`**: tránh làm mất cập nhật từ hai nguồn nếu chúng cùng thay đổi các trường của `NotesUiState`.
5. **`catch`**: chuyển lỗi đọc repository thành trạng thái UI có ý nghĩa; không nuốt `CancellationException`.
6. **`collect`**: mỗi emission từ repository cập nhật snapshot của UI.

Nếu một Flow có lỗi và kết thúc sau `catch`, collector ở ví dụ **không tự khởi động lại** chỉ vì UI quay về STARTED. App thực tế cần chính sách retry/refresh hoặc để repository phát một kiểu kết quả có thể hồi phục. Bài này tập trung vào **thu thập state từ ViewModel** chứ không giả định đã có toàn bộ cơ chế retry.

### ViewModel không tự có constructor mặc định

`NotesViewModel` nhận `NotesRepository` qua constructor. Vì vậy, trong ứng dụng thật bạn cần tạo ViewModel bằng **ViewModelProvider.Factory**, dependency injection (ví dụ Hilt) hoặc cơ chế cấp repository tương thích. Không viết `viewModel<NotesViewModel>()` mà không cấu hình factory rồi mong framework tự biết phải tạo repository thế nào.

## 9. Compose Route: thu thập và chuyển callback

Một mẫu dễ kiểm thử là tách:

- **Route composable**: biết ViewModel, thu thập `StateFlow`.
- **Screen composable**: chỉ nhận dữ liệu và callback, không biết ViewModel hay Room.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (Long) -> Unit
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        uiState = uiState,
        onQueryChanged = viewModel::onQueryChanged,
        onOpenNote = onOpenNote
    )
}
```

**Dòng quan trọng nhất:**

```kotlin
val uiState by viewModel.uiState.collectAsStateWithLifecycle()
```

Khi ViewModel phát `NotesUiState` mới trong lúc lifecycle ở mức STARTED trở lên, Compose `State` tương ứng nhận giá trị mới và các composable đọc nó có thể được tái tổ hợp.

Route này **không tự tạo ViewModel**: thành phần điều hướng/Activity hoặc dependency injection cung cấp instance đã được khởi tạo với repository đúng. Điều này làm ví dụ sử dụng được cả với factory thông thường lẫn Hilt.

### Màn hình thuần Compose

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    uiState: NotesUiState,
    onQueryChanged: (String) -> Unit,
    onOpenNote: (Long) -> Unit
) {
    val visibleNotes = uiState.notes.filter { note ->
        note.title.contains(
            other = uiState.query.trim(),
            ignoreCase = true
        )
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = uiState.query,
            onValueChange = onQueryChanged,
            label = { Text("Tìm ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        when {
            uiState.isLoading -> {
                CircularProgressIndicator()
            }

            uiState.errorMessage != null -> {
                Text(uiState.errorMessage)
            }

            visibleNotes.isEmpty() -> {
                Text("Chưa có ghi chú phù hợp")
            }

            else -> {
                LazyColumn(
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(
                        items = visibleNotes,
                        key = { note -> note.id }
                    ) { note ->
                        TextButton(
                            onClick = { onOpenNote(note.id) },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(note.title)
                        }
                    }
                }
            }
        }
    }
}
```

Mẫu này chọn lọc ghi chú **trong UI** cho dễ thấy luồng dữ liệu. Nếu danh sách lớn, có phân trang hoặc tìm kiếm cần truy vấn SQL, nên chuyển việc lọc sang repository/ViewModel, sử dụng Flow/thư viện phân trang phù hợp. Không đưa hàng nghìn phần tử qua một composable chỉ để lọc mỗi lần nhập.

Với ứng dụng phát hành thật, các nhãn như “Tìm ghi chú” và “Chưa có ghi chú phù hợp” nên chuyển sang `strings.xml` để bản địa hóa. Đây là việc của lớp UI, không làm thay đổi cơ chế thu thập state.

### Tại sao không gọi repository trực tiếp trong `NotesScreen`?

`NotesScreen` chỉ cần dữ liệu và callback để hiển thị. Nhờ đó:

- Có thể tạo Preview với `NotesUiState` giả mà không tạo database.
- Có thể viết Compose UI Test không cần Worker hoặc Room thật.
- Có thể tái sử dụng Screen trong màn hình hoặc môi trường thử nghiệm khác.
- Không tạo coroutine hay truy vấn Room mới mỗi lần recomposition.

## 10. Điều gì xảy ra khi người dùng nhập tìm kiếm?

Ví dụ người dùng nhập “Họp”:

1. `OutlinedTextField` gọi `onValueChange("Họp")`.
2. Callback chuyển thành `viewModel.onQueryChanged("Họp")`.
3. ViewModel gọi `_uiState.update { old -> old.copy(query = "Họp") }`.
4. `uiState` phát giá trị mới nếu khác trạng thái trước.
5. `collectAsStateWithLifecycle()` chuyển emission mới thành Compose `State` khi lifecycle đang hoạt động.
6. `NotesScreen` nhận `uiState.query = "Họp"`; ô nhập và danh sách lọc được cập nhật theo state mới.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as NotesScreen
    participant V as NotesViewModel
    participant F as StateFlow
    U->>C: Gõ "Họp"
    C->>V: onQueryChanged("Họp")
    V->>F: update(copy(query="Họp"))
    F-->>C: collectAsStateWithLifecycle
    C->>C: Recomposition và lọc ghi chú
```

Không cần viết thủ công `setState(...)` trong Compose sau mỗi lần gõ: **ViewModel là nguồn trạng thái màn hình**, và Compose phản ứng với giá trị mới.

### Khi Room thay đổi thay vì người dùng gõ

Nếu một ghi chú mới được lưu trong Room:

1. Room Flow có thể phát danh sách mới.
2. ViewModel nhận và cập nhật `NotesUiState.notes`.
3. `StateFlow` phát trạng thái mới.
4. Compose nhận cập nhật qua collector lifecycle-aware và hiển thị hàng mới khi màn hình hoạt động.

Đường này cũng áp dụng nếu **WorkManager** đồng bộ dữ liệu trong nền rồi ghi các thay đổi vào Room. ViewModel/Room vẫn là nguồn sự thật; màn hình không cần tự biết worker nào đã thay đổi dữ liệu.

## 11. So sánh `collectAsState()` và `collectAsStateWithLifecycle()`

| Tiêu chí | `collectAsState()` | `collectAsStateWithLifecycle()` |
| --- | --- | --- |
| Thư viện | Compose Runtime | AndroidX Lifecycle Compose |
| Biến `StateFlow` thành Compose `State` | Có | Có |
| Đọc giá trị ban đầu của `StateFlow` | Có | Có |
| Tự đặt ngưỡng lifecycle STARTED/STOPPED | Không | Có, mặc định từ STARTED |
| Ngừng collect khi owner xuống dưới STARTED | Không tự làm theo chính sách Android lifecycle | Có |
| Phù hợp màn hình Compose trên Android thông thường | Có thể dùng, nhưng cần tự cân nhắc lifecycle | **Ưu tiên** |
| Phù hợp Compose không phụ thuộc Android lifecycle | Thường có | Phụ thuộc thư viện/cơ chế lifecycle tương ứng |

Không nên hiểu rằng `collectAsState()` **luôn** rò rỉ bộ nhớ. Nó vẫn là API đúng của Compose và dừng khi composable rời composition; vấn đề là **nó không tự áp dụng ngưỡng lifecycle Android** cho thời gian composable còn trong composition.

`collectAsStateWithLifecycle()` là lựa chọn mặc định phù hợp cho **UI Android** đọc `Flow` hoặc `StateFlow` từ ViewModel, trừ khi có lý do rõ ràng cần thu thập bất kể trạng thái STARTED.

## 12. Tùy chỉnh `minActiveState` khi thật sự cần

Hàm có tham số tùy chọn `minActiveState`:

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle

val uiState by viewModel.uiState.collectAsStateWithLifecycle(
    minActiveState = Lifecycle.State.STARTED
)
```

Đây là giá trị mặc định và thường không cần ghi tường minh.

Nếu màn hình chỉ cần thu thập khi ở trạng thái `RESUMED`, có thể viết:

```kotlin
val uiState by viewModel.uiState.collectAsStateWithLifecycle(
    minActiveState = Lifecycle.State.RESUMED
)
```

Tuy nhiên, dùng `RESUMED` có thể làm UI tạm ngừng phản ứng trong những thời điểm màn hình vẫn được nhìn thấy nhưng chưa resumed. Chỉ lựa chọn nếu yêu cầu sản phẩm thực sự phù hợp; không đổi ngưỡng để “tối ưu” khi chưa hiểu lifecycle.

**Không đặt `minActiveState = Lifecycle.State.INITIALIZED`**: API không hỗ trợ ngưỡng này và sẽ ném ngoại lệ. Với ngưỡng khác STARTED/RESUMED, cần hiểu rõ lifecycle của owner mà ứng dụng đang truyền vào.

### Lifecycle owner nào đang được dùng?

Mặc định, extension sử dụng `LocalLifecycleOwner.current` từ Compose. Tùy nơi màn hình được đặt, owner có thể tương ứng với Activity, Fragment hoặc một `NavBackStackEntry` của Navigation Compose. Khi màn hình bị điều hướng che hoặc rời back stack, lifecycle của owner thích hợp quyết định việc thu thập.

Nếu bạn **truyền owner riêng**, hãy kiểm tra rằng đó thật sự là vòng đời muốn gắn với màn hình. Dùng owner quá rộng có thể khiến collector hoạt động lâu hơn mong muốn.

## 13. `collectAsStateWithLifecycle` không hủy ViewModel

Đây là hiểu nhầm cần tránh.

**Ngừng thu thập cho UI không có nghĩa ViewModel bị hủy.** Khi màn hình bị stop:

- Collector do `collectAsStateWithLifecycle` quản lý có thể tạm dừng.
- `StateFlow` đang được giữ trong ViewModel vẫn tồn tại nếu ViewModel chưa bị clear.
- Những coroutine ViewModel đã khởi chạy trong `viewModelScope` **không tự động dừng chỉ vì Activity bị stop**.
- Nếu ViewModel đang thu thập Room Flow trong `init` như mục 8, collection đó có thể tiếp tục cho đến khi ViewModel được clear, Flow kết thúc hoặc chính mã quyết định dừng.
- Một `CoroutineWorker` được WorkManager quản lý có vòng đời riêng; việc người dùng rời màn hình không đồng nghĩa công việc bền vững bị hủy.

### Bảng phân biệt vòng đời

| Đối tượng | Ai quản lý? | Khi màn hình chuyển `STOPPED` |
| --- | --- | --- |
| Compose collector của `collectAsStateWithLifecycle` | Lifecycle owner của composable | Tạm dừng theo ngưỡng STARTED |
| `MutableStateFlow`/`StateFlow` trong ViewModel | ViewModel còn sống | Vẫn giữ giá trị hiện tại |
| `viewModelScope` của ViewModel | Vòng đời ViewModel | Thường vẫn chạy, trừ khi ViewModel bị clear hoặc công việc tự dừng |
| Flow Room đang được `viewModelScope` thu thập | Coroutine ViewModel + nguồn Room | Có thể tiếp tục nếu ViewModel vẫn thu thập |
| WorkManager `CoroutineWorker` | WorkManager | Không phụ thuộc trực tiếp lifecycle màn hình |
| Compose UI `remember` | Composition của màn hình | Gắn với composition; có thể mất khi rời composition |

Khi người dùng **đổi cấu hình**, ViewModel thường được giữ lại nếu vẫn cùng ViewModel owner phù hợp, và UI bắt đầu thu thập lại state sau khi được tạo lại. Khi **hệ thống hủy tiến trình**, ViewModel không tồn tại nữa; cần Room cho dữ liệu bền vững và `SavedStateHandle` hoặc cơ chế state phù hợp cho thông tin UI nhỏ có điều kiện phục hồi.

## 14. `stateIn` và `SharingStarted.WhileSubscribed`

Mẫu `MutableStateFlow` ở mục 8 đơn giản, nhưng nó bắt đầu thu thập Room trong `init` và có thể tiếp tục ngay cả khi UI không có subscriber. Khi kết hợp nhiều Flow hoặc dùng nguồn đắt đỏ, có thể chuyển một cold Flow thành `StateFlow` bằng `stateIn`.

### Ví dụ ViewModel khai báo StateFlow theo phép biến đổi

Đây là **một cách triển khai ViewModel thay thế** cho mục 8, không phải đoạn mã thêm vào cùng class:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

class ReactiveNotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    private val query = MutableStateFlow("")

    val uiState: StateFlow<NotesUiState> =
        combine(
            query,
            repository.observeNotes()
        ) { currentQuery, notes ->
            NotesUiState(
                query = currentQuery,
                notes = notes,
                isLoading = false,
                errorMessage = null
            )
        }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(
                    NotesUiState(
                        query = query.value,
                        isLoading = false,
                        errorMessage = "Không thể tải ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState()
            )

    fun onQueryChanged(text: String) {
        query.value = text
    }
}
```

**Giải thích:**

- `combine` kết hợp trạng thái từ khóa hiện tại và danh sách mà Room phát.
- `stateIn` chuyển Flow kết quả thành **một `StateFlow` có giá trị ban đầu**.
- `SharingStarted.WhileSubscribed(5_000)` khởi động thu thập upstream khi có subscriber và đợi **5 giây sau khi hết subscriber** trước khi dừng việc thu thập upstream.
- Tham số 5.000 là **thời gian chờ dừng** tính bằng mili giây, không phải thời gian chờ tải dữ liệu.
- Khi UI còn subscriber, mỗi thay đổi query hoặc danh sách có thể tạo `NotesUiState` mới.
- `initialValue` cho phép UI vẽ ngay màn hình loading khi chưa có dữ liệu thực.

Mốc 5 giây chỉ là cấu hình thường gặp để tránh khởi động/dừng nguồn quá thường xuyên khi chuyển màn hình hoặc tái tạo Activity ngắn hạn; hãy chọn theo nhu cầu tài nguyên và trải nghiệm của app.

### Điều gì xảy ra khi tất cả subscriber biến mất?

Với `WhileSubscribed(5_000)`, sau khoảng chờ, upstream có thể ngừng được thu thập. Tuy nhiên, `StateFlow` do `stateIn` tạo ra vẫn giữ **giá trị replay hiện tại** theo mặc định. Khi có subscriber trở lại, nó có thể nhận snapshot cũ ngay rồi được cập nhật khi nguồn phát dữ liệu mới.

**Không suy luận rằng ViewModel hoặc Room database bị xóa.** `WhileSubscribed` chỉ điều khiển **khi nào upstream được thu thập**, không phải xóa dữ liệu, hủy ViewModel hay dừng WorkManager.

### Phân biệt với mẫu `init { launch { collect(...) } }`

| Mẫu | Thu thập upstream bắt đầu khi | Khi không có UI collector |
| --- | --- | --- |
| `init + viewModelScope.launch + collect` | ViewModel khởi tạo và coroutine chạy | Thường tiếp tục cho đến khi ViewModel bị clear/Flow kết thúc |
| `stateIn(viewModelScope, WhileSubscribed(...))` | Có subscriber đầu tiên | Có thể dừng sau timeout, giữ giá trị gần nhất |
| `stateIn(viewModelScope, Eagerly, ...)` | ViewModel tạo StateFlow | Tiếp tục theo chính sách eager, kể cả không có subscriber |
| `stateIn(viewModelScope, Lazily, ...)` | Subscriber đầu tiên xuất hiện | Bắt đầu rồi tiếp tục theo chính sách lazy, kể cả sau khi subscriber rời |

Không có một chính sách **đúng tuyệt đối cho mọi nguồn**. Với Room Flow quan sát danh sách, `WhileSubscribed` có thể hợp lý. Với một công việc nghiệp vụ cần hoàn tất dù UI rời màn hình, không dùng riêng việc thu thập UI để quyết định có chạy hay không: hãy đưa công việc vào repository/WorkManager theo yêu cầu.

## 15. Nhiều collector, nhiều màn hình và hiệu năng

Một composable có thể được vẽ lại nhiều lần, nhưng `collectAsStateWithLifecycle()` được thiết kế để tích hợp với composition và lifecycle; bạn **không phải tự launch một coroutine mới trong thân composable** ở mỗi lần recomposition.

Tuy nhiên, nếu nhiều Route khác nhau cùng thu thập một **cold Flow** riêng, chúng có thể kích hoạt nhiều công việc upstream. Cấp một `StateFlow` đã được chia sẻ từ ViewModel (hoặc dùng `shareIn`/`stateIn` ở đúng tầng) giúp tránh tạo các nguồn dữ liệu lặp không cần thiết.

### Không truyền cả ViewModel xuống toàn bộ cây khi không cần

Nếu một composable con chỉ hiển thị ghi chú, hãy truyền:

```kotlin
@Composable
fun NoteTitle(title: String) {
    Text(
        text = title,
        style = MaterialTheme.typography.titleMedium
    )
}
```

Thay vì mọi thành phần nhỏ đều tự gọi `viewModel.uiState.collectAsStateWithLifecycle()`. Thu thập ở **Route** và truyền dữ liệu/callback xuống những vùng UI phù hợp giúp dễ kiểm thử và hiểu đường dữ liệu.

Dĩ nhiên, với màn hình phức tạp, bạn có thể tách trạng thái thành nhiều luồng nếu có lợi; đó là quyết định kiến trúc, không phải yêu cầu mỗi Text đều cần một collector.

### Recomposition không phải render lại toàn bộ màn hình từ đầu

Compose có cơ chế theo dõi state và có thể bỏ qua hoặc giới hạn công việc khi dữ liệu/đầu vào không thay đổi. Nhưng UI vẫn nên tránh xử lý nặng trong thân composable. Với danh sách lớn, dùng Room query, paging hoặc tính toán trong ViewModel/repository; `collectAsStateWithLifecycle` không tự tối ưu một phép lọc/phân tích dữ liệu tốn tài nguyên đặt ngay trong UI.

## 16. Những lỗi thường gặp

### Lỗi 1: thu thập trong thân composable

```kotlin
@Composable
fun BadScreen(viewModel: NotesViewModel) {
    // SAI: khởi chạy công việc mỗi lần composable được thực thi.
    viewModel.viewModelScope.launch {
        viewModel.uiState.collect {
            // Cập nhật một biến UI thủ công.
        }
    }
}
```

Đây là minh họa **anti-pattern**: tạo tác dụng phụ khi thực thi thân composable, có thể sinh thêm collector qua nhiều lần recomposition. Ngoài ra, `viewModelScope` không cần được gọi từ UI; màn hình không nên tự sở hữu collection business state kiểu này.

Cách đúng cho UI state:

```kotlin
@Composable
fun GoodScreen(viewModel: NotesViewModel) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    Text(uiState.query)
}
```

### Lỗi 2: đọc một snapshot bằng `.value` rồi chờ UI tự đổi

```kotlin
@Composable
fun SnapshotMistake(viewModel: NotesViewModel) {
    val uiState = viewModel.uiState.value
    Text(uiState.query)
}
```

Đọc `.value` trong một composable **không tự đăng ký quan sát StateFlow cho Compose**. UI có thể không tái tổ hợp khi `StateFlow` phát dữ liệu mới. Hãy chuyển thành Compose `State` qua `collectAsStateWithLifecycle()`.

### Lỗi 3: sửa object mutable bên trong StateFlow

```kotlin
// Ví dụ sai thiết kế khi giữ danh sách mutable dùng chung.
val list = mutableListOf<NoteSummary>()
val state = MutableStateFlow(list)

list.add(NoteSummary(1L, "Ghi chú", "Nội dung"))
// StateFlow chưa nhận một giá trị mới qua update/value.
```

Nội dung danh sách thay đổi nhưng Compose không nhất thiết biết cần render lại. Hãy cung cấp snapshot danh sách mới và cập nhật state một cách rõ ràng; không chia sẻ `MutableList` để các tầng khác sửa âm thầm.

### Lỗi 4: mọi lần đổi từ khóa đều làm công việc nặng trong UI

`collectAsStateWithLifecycle` giúp thu thập đúng vòng đời, **không** giải quyết việc truy vấn tìm kiếm quá nhiều, trễ mạng hoặc kết quả về ngược thứ tự. Nếu tìm kiếm qua API, dùng chính sách Flow như `debounce`, `flatMapLatest`, xử lý loading/error và hủy truy vấn cũ tại repository/ViewModel.

### Lỗi 5: quên phân biệt tạm ngừng UI collection với dừng công việc nghiệp vụ

Đừng dựa vào collector Compose để đảm bảo một thao tác ghi chú xuống Room đã hoàn thành. Khi app rời màn hình, UI collection có thể tạm dừng; nghiệp vụ lưu, đồng bộ và retry phải do ViewModel/repository/WorkManager quản lý theo yêu cầu bền vững tương ứng.

## 17. `StateFlow` không phải hàng đợi sự kiện một lần

UI state như `notes`, `query`, `isLoading` phù hợp với `StateFlow` vì màn hình cần **giá trị gần nhất**. Nhưng các sự kiện kiểu “hiện Snackbar đúng một lần” có ngữ nghĩa khác:

- Nếu lưu `showSnackbar = true` trong `StateFlow` rồi không reset hợp lý, màn hình quay lại có thể hiện lặp.
- Nếu dùng `SharedFlow` không replay và màn hình đang STOPPED, một sự kiện có thể không có collector nên bị mất, tùy cấu hình phát.
- Nếu dùng `Channel`, phải xác định rõ một hay nhiều consumer, buffer, thời điểm xử lý và việc hủy.

Đừng cho rằng có một loại Flow tự đảm bảo **exactly-once event** xuyên mọi trạng thái lifecycle hoặc process death. Với thông báo dựa trên trạng thái bền vững, đôi khi cách tốt nhất là **biểu diễn điều kiện trong UI state** rồi đánh dấu đã xử lý ở nơi sở hữu trạng thái. Với sự kiện thuần UI, có thể dùng `LaunchedEffect` và chính sách lifecycle/callback phù hợp.

Ví dụ màn hình muốn hiển thị thông báo sau khi lưu thành công: hãy quyết định rõ cần **hiện lại sau khi quay về** hay không; sau đó chọn kiến trúc sự kiện nhất quán. Bài này tập trung vào **state** thay vì xây dựng toàn bộ cơ chế one-off events.

## 18. `remember`, `rememberSaveable` và ViewModel khác nhau thế nào?

Cả ba có thể xuất hiện trên cùng màn hình nhưng có trách nhiệm riêng:

| Công cụ | Dùng cho | Vòng đời và giới hạn |
| --- | --- | --- |
| `remember { mutableStateOf(...) }` | Trạng thái UI thuần cục bộ, ví dụ menu đang mở | Gắn với composition; có thể mất khi composable rời cây |
| `rememberSaveable { ... }` | Trạng thái UI nhỏ có thể lưu/khôi phục qua cơ chế saved state phù hợp | Không thay thế Room; không nên lưu dữ liệu lớn |
| `ViewModel + StateFlow` | Trạng thái màn hình và phối hợp dữ liệu/logic | Sống theo ViewModel owner, thường qua đổi cấu hình, không qua process death |
| `SavedStateHandle` | Một số khóa UI cần phục hồi có điều kiện sau process recreation | Giữ state nhỏ, không phải dữ liệu nghiệp vụ bền vững |
| **Room** | Ghi chú, nội dung và dữ liệu nghiệp vụ bền vững | Dữ liệu tồn tại ngoài vòng đời màn hình/tiến trình theo lưu trữ ứng dụng |

Ví dụ **menu ba chấm đang mở** có thể dùng `remember` ở Compose. Danh sách ghi chú nên đến từ Room qua ViewModel. ID ghi chú đang xem có thể là navigation argument hoặc `SavedStateHandle` tùy cấu trúc điều hướng. Nội dung ghi chú quan trọng cần lưu vào Room theo chính sách autosave/lưu của sản phẩm.

**Không dùng `collectAsStateWithLifecycle` như cơ chế lưu dữ liệu.** Nó chỉ thay đổi cách UI **quan sát** giá trị từ Flow.

## 19. Kiểm thử ViewModel và Compose

### 19.1. Kiểm thử một Screen composable không cần database

Vì `NotesScreen` nhận `NotesUiState` làm tham số, ta kiểm tra được giao diện với dữ liệu cố định:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NotesScreenTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun displaysNoteFromUiState() {
        composeRule.setContent {
            MaterialTheme {
                NotesScreen(
                    uiState = NotesUiState(
                        notes = listOf(
                            NoteSummary(
                                id = 10L,
                                title = "Mua sữa",
                                preview = "Hai hộp"
                            )
                        ),
                        isLoading = false
                    ),
                    onQueryChanged = {},
                    onOpenNote = {}
                )
            }
        }

        composeRule
            .onNodeWithText("Mua sữa")
            .assertIsDisplayed()
    }
}
```

Kiểm thử này cho thấy **Screen hiển thị state đã được cấp**, chưa kiểm tra việc Route thu thập `StateFlow`.

### 19.2. Kiểm thử chuyển `StateFlow` thành UI state quan sát được

Ta có thể tạo một host nhỏ chỉ để kiểm tra cơ chế thu thập:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Rule
import org.junit.Test

@Composable
private fun StateFlowHost(
    source: MutableStateFlow<String>
) {
    val label by source.collectAsStateWithLifecycle()
    Text(label)
}

class StateFlowHostTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun updatesUiWhenStateFlowChanges() {
        val source = MutableStateFlow("Đang tải")

        composeRule.setContent {
            MaterialTheme {
                StateFlowHost(source)
            }
        }

        composeRule
            .onNodeWithText("Đang tải")
            .assertIsDisplayed()

        composeRule.runOnIdle {
            source.value = "Đã tải xong"
        }

        composeRule
            .onNodeWithText("Đã tải xong")
            .assertIsDisplayed()
    }
}
```

Đây là ví dụ **Compose Android instrumentation test** với Activity/lifecycle mà `createComposeRule` cung cấp trong môi trường test. Nó kiểm tra state cập nhật khi UI đang hoạt động; **chưa khẳng định** collector dừng đúng tại STOPPED.

### 19.3. Kiểm tra lifecycle bằng kịch bản thực tế

Để xác minh hành vi lifecycle-aware, ngoài test UI đơn giản, cần tạo kịch bản:

1. Mở màn hình ghi chú ở trạng thái `RESUMED`, xác nhận đang hiển thị state A.
2. Chuyển Activity sang nền hoặc chuyển điểm đến Navigation để lifecycle owner của màn hình xuống dưới `STARTED`.
3. Trong lúc đó, thay đổi nguồn dữ liệu (ví dụ fake `MutableStateFlow` hoặc dữ liệu Room) thành state B.
4. Xác minh collector UI không làm công việc thu thập không cần thiết khi lifecycle dưới ngưỡng đã chọn (dùng fake Flow đếm collector hoặc công cụ tracing phù hợp).
5. Đưa màn hình về `STARTED/RESUMED`, xác nhận nó nhận **state B mới nhất**.
6. Lặp với thay đổi cấu hình, hệ thống hủy tiến trình (khi có điều kiện test) và bản ghi Room để đánh giá khả năng phục hồi.

Nếu dùng thư viện lifecycle testing như `TestLifecycleOwner`, có thể điều khiển state của owner trong test phù hợp. Khi dùng Navigation Compose, kiểm tra đúng **lifecycle owner của destination**, không chỉ lifecycle của Activity.

**Lưu ý:** Việc test chỉ quan sát `Text("B")` sau khi quay lại **không chứng minh** upstream đã dừng trong thời gian nền. Có thể kiểm tra số lượng subscription hoặc tác vụ upstream để xác nhận chính sách `WhileSubscribed` và STARTED.

## 20. Ma trận quyết định nhanh

| Tình huống | Lựa chọn |
| --- | --- |
| Compose Android đọc state từ ViewModel | `uiState.collectAsStateWithLifecycle()` |
| ViewModel chỉ cho phép UI quan sát state | `private MutableStateFlow` + `asStateFlow()` |
| Flow Room cần đưa thành trạng thái hiện tại | `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...), initialValue)` hoặc quản lý `MutableStateFlow` |
| Muốn mỗi lần gõ lọc vài phần tử trong UI | StateFlow query → Screen render theo state |
| Tìm kiếm API có nhiều yêu cầu trả về ngược thứ tự | Xử lý ở ViewModel/repository bằng `flatMapLatest`/hủy tác vụ cũ; không phải việc của `collectAsStateWithLifecycle` |
| Màn hình không còn hiển thị | Collector UI dừng khi dưới STARTED; ViewModel còn hay không tùy owner |
| Công việc lưu/sync cần tiếp tục sau khi rời màn hình | Repository và cơ chế bền vững như Room/WorkManager |
| Hiện Snackbar một lần | Thiết kế event/state acknowledgment riêng; không phụ thuộc vào `StateFlow` replay một cách máy móc |
| Khôi phục ghi chú sau process death | Room cho nội dung bền vững, saved state cho thông tin UI nhỏ |
| Test giao diện từ state cố định | Screen thuần với tham số data/callback |
| Test lifecycle collection | Fake Flow + điều khiển LifecycleOwner hoặc thử chuyển foreground/background |

## 21. Bài thực hành

### Bài 1 — Sửa một composable thu thập sai cách

Cho đoạn mã:

```kotlin
@Composable
fun NotesRouteBad(viewModel: NotesViewModel) {
    val current = viewModel.uiState.value
    Text(current.query)
}
```

Hãy viết lại để Compose **tự cập nhật khi ViewModel phát state mới**, đồng thời **không thu thập khi màn hình dưới STARTED** theo chính sách mặc định. Nêu import cần thiết.

### Bài 2 — Suy luận vòng đời

Một màn hình đã nhận `NotesUiState(notes = [A])`. Người dùng nhấn Home; Activity xuống dưới STARTED. Trong lúc đó WorkManager đồng bộ xong và Room có thêm ghi chú B, ViewModel vẫn còn tồn tại.

Khi người dùng trở lại, màn hình nên hiển thị dữ liệu nào? Phân biệt điều gì xảy ra ở **collector Compose**, **StateFlow** và **Worker**.

### Bài 3 — Sửa kiến trúc cho Room Flow

Một DAO trả `Flow<List<NoteEntity>>`. Người học thu thập DAO trực tiếp trong `NotesScreen` bằng `viewModelScope.launch` rồi tự gán một list mutable cho màn hình.

Hãy thiết kế lại thành **DAO → Repository → ViewModel → Route → Screen**. Chỉ rõ nơi dùng `StateFlow` và nơi gọi `collectAsStateWithLifecycle`.

### Bài 4 — Chọn chính sách `SharingStarted`

ViewModel cần quan sát Room cho một màn hình danh sách. Người dùng thường xoay máy hoặc chuyển sang màn hình chi tiết trong thời gian ngắn.

So sánh `init { viewModelScope.launch { collect(...) } }` với `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), ...)` về thời điểm bắt đầu, dừng upstream và giá trị UI khi quay lại.

### Bài 5 — Viết test cập nhật UI

Viết một Compose UI Test có `MutableStateFlow("Đang tải")`. Cho composable thu thập bằng `collectAsStateWithLifecycle()`, sau đó đổi nguồn thành `"Hoàn thành"`. Xác minh Text mới xuất hiện.

Giải thích vì sao test đó **không đủ** để chứng minh việc thu thập bị dừng ở trạng thái STOPPED, và đề xuất cách mở rộng test.

### Bài 6 — Xử lý nhầm lẫn StateFlow và sự kiện

Ứng dụng lưu `showToast = true` trong `NotesUiState`. Người dùng rời màn hình rồi quay lại, thông báo “Lưu thành công” xuất hiện lần nữa dù không có thao tác lưu mới.

Giải thích nguyên nhân liên quan đến `StateFlow` và đề xuất chiến lược không phát thông báo lặp ngoài ý muốn.

### Tự đối chiếu

- **Bài 1:** Dùng `val uiState by viewModel.uiState.collectAsStateWithLifecycle()` và `Text(uiState.query)`; import `androidx.lifecycle.compose.collectAsStateWithLifecycle` và `androidx.compose.runtime.getValue`. StateFlow được thu thập theo lifecycle owner, mặc định từ STARTED.
- **Bài 2:** Nếu ViewModel và Room source còn được giữ/cập nhật, khi màn hình STARTED lại, collector nhận giá trị mới nhất có A và B. Collector UI đã ngừng khi dưới STARTED; ViewModel/Worker không tự dừng chỉ vì vậy. Nếu ViewModel dùng `WhileSubscribed`, upstream có thể dừng sau timeout rồi truy vấn lại khi subscribe.
- **Bài 3:** DAO cung cấp `Flow`; repository ánh xạ model; ViewModel xuất `StateFlow<NotesUiState>` chỉ đọc; Route dùng `collectAsStateWithLifecycle`; Screen nhận data/callback. Không khởi tạo coroutine vô kiểm soát trong thân Screen.
- **Bài 4:** Thu thập trong `init` thường chạy theo ViewModel; `WhileSubscribed(5_000)` có thể dừng upstream sau 5 giây không subscriber và khởi động lại khi có subscriber mới. StateFlow từ `stateIn` thường giữ giá trị hiện tại trong lúc không có subscriber.
- **Bài 5:** Dùng `runOnIdle` đổi `MutableStateFlow.value` rồi kiểm tra node Text. Để kiểm tra STARTED/STOPPED, phải điều khiển lifecycle owner hoặc đưa màn hình nền và theo dõi số lần collect/subscription; chỉ kiểm tra text sau khi resumed không đủ.
- **Bài 6:** StateFlow giữ giá trị hiện tại; `showToast = true` vẫn tồn tại nên UI có thể phát lại side effect khi thu thập mới. Thiết kế sự kiện có chính sách acknowledgment/reset hoặc gắn thông báo với trạng thái nghiệp vụ và đánh dấu đã xử lý; thử trong nhiều vòng đời thay vì coi StateFlow như event queue exactly-once.

## 22. Ghi nhớ

**`collectAsStateWithLifecycle()` là cầu nối nhận biết lifecycle giữa `StateFlow` của ViewModel và `State` trong Jetpack Compose.** Mặc định, nó thu thập từ `STARTED`, tạm dừng khi lifecycle xuống dưới ngưỡng và nhận lại giá trị StateFlow mới nhất khi màn hình hoạt động. ViewModel nên giữ nguồn trạng thái có quyền ghi ở phạm vi private, còn UI nhận một API `StateFlow` chỉ đọc và gửi sự kiện thông qua callback.

Trong ứng dụng Android dùng **Compose, ViewModel, Room và WorkManager**, hãy phân biệt ba vòng đời: **collector UI**, **ViewModel** và **công việc dữ liệu/nền**. Việc UI ngừng thu thập không xóa dữ liệu Room hay hủy WorkManager; việc dùng `stateIn(WhileSubscribed)` chỉ điều phối nguồn Flow chứ không thay thế lưu trữ bền vững. Kiểm thử cả lúc màn hình hoạt động, chuyển nền/quay lại và tình huống dữ liệu thay đổi để xác nhận UI luôn phản ánh **trạng thái phù hợp với vòng đời hiện tại**.
