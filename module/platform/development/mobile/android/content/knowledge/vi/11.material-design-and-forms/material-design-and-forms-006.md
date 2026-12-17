# Hiển thị trạng thái đang tải, danh sách trống và lỗi có thể thử lại

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định khi nào màn hình Android cần hiển thị **đang tải (loading)**, **không có dữ liệu (empty)**, **có dữ liệu (content)** và **lỗi có thể thử lại (retryable error)**.
2. Biểu diễn những trạng thái loại trừ nhau bằng **sealed interface** trong Kotlin, rồi chuyển chúng thành giao diện **Material 3 / Jetpack Compose**.
3. Tổ chức callback **Thử lại** từ Compose tới **ViewModel** và Repository mà không tạo nhiều yêu cầu đồng thời do người dùng bấm nhanh.
4. Hiển thị **dữ liệu đã lưu trong Room** ngay cả khi làm mới từ mạng thất bại; phân biệt lỗi tải ban đầu với lỗi làm mới.
5. Xây dựng trải nghiệm hợp lý cho màn hình và biểu mẫu, bao gồm văn bản hướng dẫn, thao tác tiếp theo, phản hồi tiến độ và hỗ trợ tiếp cận.
6. Kiểm tra các chuyển trạng thái với dữ liệu giả, thử không có mạng và xác minh màn hình vẫn sử dụng được trước khi phát hành ứng dụng.

## 1. Bối cảnh: một màn hình sổ tay không phải lúc nào cũng có dữ liệu

Bạn đang xây dựng ứng dụng ghi chú bằng **Kotlin, Jetpack Compose và Material 3**. Dữ liệu người dùng được lưu cục bộ bằng **Room**, ViewModel cung cấp trạng thái hiển thị, và **WorkManager** hỗ trợ đồng bộ những thay đổi chờ gửi khi có mạng.

Khi người dùng mở danh sách ghi chú, có ít nhất bốn tình huống:

- Dữ liệu chưa tải xong nên chưa biết có ghi chú hay không.
- Đã tải thành công nhưng người dùng chưa tạo ghi chú nào.
- Có một hoặc nhiều ghi chú để hiển thị.
- Không lấy được dữ liệu cần thiết, và người dùng có thể bấm **Thử lại**.

Nếu chỉ gọi `LazyColumn` với danh sách mặc định rỗng, màn hình không thể phân biệt **“đang tải”** với **“đã tải xong và thật sự không có bản ghi”**. Nếu chỉ hiện một hộp thoại lỗi rồi xóa danh sách hiện tại, người dùng mất khả năng xem ghi chú đã có khi mạng yếu.

Vì vậy, trước khi viết thành phần giao diện, cần xác định **mô hình trạng thái và các hành động có ý nghĩa**.

### Bốn trạng thái cốt lõi

| Trạng thái | Điều ứng dụng đã biết | Nội dung trên màn hình | Hành động phù hợp |
| --- | --- | --- | --- |
| **Loading** | Chưa có kết quả đủ tin cậy để hiển thị | Chỉ báo tiến độ và nhãn “Đang tải ghi chú…” | Chờ; tránh lặp yêu cầu |
| **Empty** | Đã tải thành công, danh sách thật sự rỗng | Tiêu đề “Chưa có ghi chú”, giải thích và nút tạo mới | Tạo ghi chú, có thể làm mới |
| **Content** | Có dữ liệu | Danh sách ghi chú với key ổn định | Mở ghi chú, làm mới |
| **Error** | Tải thất bại và không có dữ liệu có thể dùng | Lời giải thích ngắn, nút **Thử lại** | Yêu cầu tải lại |

**Quan trọng:** khi đã có ghi chú trong Room nhưng lần đồng bộ mới thất bại, giao diện nên tiếp tục ở **Content** kèm cảnh báo nhẹ. Chỉ chuyển sang **Error toàn màn hình** khi không có dữ liệu hữu ích để hiển thị hoặc không thể mở dữ liệu cần thiết.

## 2. Thiết kế luồng chuyển trạng thái trước khi viết Compose

Một sơ đồ đơn giản giúp tránh các nhánh giao diện chồng chéo:

```mermaid
stateDiagram-v2
    [*] --> Loading
    Loading --> Empty: Tải thành công, không có ghi chú
    Loading --> Content: Tải thành công, có ghi chú
    Loading --> Error: Tải thất bại, không có dữ liệu
    Error --> Loading: Người dùng bấm Thử lại
    Empty --> Loading: Người dùng bấm Tải lại
    Empty --> Content: Tạo ghi chú thành công
    Content --> Content: Làm mới / ghim / thêm / xóa
    Content --> Empty: Xóa bản ghi cuối cùng
```

Sơ đồ diễn tả **trạng thái nhìn thấy**. Khi đang ở Content và người dùng bấm làm mới, có thể giữ nguyên danh sách rồi hiển thị thêm **chỉ báo đang làm mới** ở phía trên. Nếu mạng lỗi, vẫn giữ Content nhưng thêm thông báo: “Không thể cập nhật. Bạn vẫn có thể xem ghi chú trên thiết bị.”

### Các câu hỏi nghiệp vụ cần trả lời

1. **Tải thành công nhưng danh sách rỗng:** đây là empty state, không phải lỗi.
2. **Có dữ liệu Room nhưng mất Internet:** đây là content state với dữ liệu ngoại tuyến; có thể hiển thị cảnh báo không cập nhật được.
3. **Người dùng nhập bộ lọc không có kết quả:** đây là “không có kết quả tìm kiếm”, khác với việc chưa có một ghi chú nào; lời hướng dẫn nên là **Xóa bộ lọc**, không phải luôn **Tạo ghi chú**.
4. **Đang tải lại khi có sẵn danh sách:** hiển thị danh sách cùng thanh tiến độ, tránh thay cả màn hình bằng spinner.
5. **Một yêu cầu lỗi do người dùng không có quyền:** không phải mọi lỗi đều có thể được xử lý chỉ bằng retry; cần giải thích đăng nhập lại hoặc xin quyền khi thích hợp.

Các quy tắc này quyết định khi nào sử dụng thành phần Material 3 và nút nào cần xuất hiện.

## 3. Biểu diễn trạng thái rõ ràng bằng Kotlin

Dùng `sealed interface` để giới hạn những trường hợp mà Compose phải xử lý. Trước tiên tạo một mô hình đơn giản cho từng ghi chú:

```kotlin
data class NoteSummary(
    val id: Long,
    val title: String,
    val preview: String
)

sealed interface NotesUiState {
    data object Loading : NotesUiState
    data object Empty : NotesUiState

    data class Content(
        val notes: List<NoteSummary>,
        val isRefreshing: Boolean = false,
        val refreshError: String? = null
    ) : NotesUiState

    data class Error(
        val message: String
    ) : NotesUiState
}
```

Quy ước của màn hình:

- **Loading** nghĩa là chưa có bản ghi đáng tin để đưa vào giao diện và một thao tác tải đang diễn ra.
- **Empty** chỉ dùng sau khi nguồn dữ liệu đã được kiểm tra, kết quả thật sự không có ghi chú.
- **Content.notes** phải có ít nhất một phần tử. `isRefreshing` là tiến độ phụ; `refreshError` là cảnh báo khi cập nhật thất bại nhưng dữ liệu cũ vẫn còn.
- **Error** là lỗi chặn màn hình; `message` phải là lời giải thích an toàn, dễ hiểu, không chứa stack trace, token hoặc dữ liệu kỹ thuật nhạy cảm.

Vì mỗi giá trị thuộc một nhánh riêng, Compose không phải suy đoán từ hàng loạt cờ như `isLoading`, `isEmpty`, `hasError` cùng lúc. Tổ hợp mâu thuẫn “vừa đang tải ban đầu, vừa thành công nhưng rỗng, vừa lỗi” sẽ khó phát sinh hơn.

### Tại sao vẫn có các cờ trong Content?

Lần đầu tải và lần **làm mới** khác nhau. Màn hình có dữ liệu vẫn cần biết tiến trình cập nhật, nhưng **việc có dữ liệu** không thay đổi chỉ vì một request đang chạy. Vì thế Content có thể mang thêm trạng thái `isRefreshing` hoặc `refreshError` mà không mất danh sách.

Có thể mở rộng bằng trạng thái phân trang, lỗi từng hàng hoặc cấu trúc UI state thống nhất khi sản phẩm phức tạp hơn. Trong bài này, bốn nhánh đủ để làm rõ nguyên tắc và kiểm thử.

## 4. Dựng bốn trạng thái bằng Compose Material 3

Ví dụ dưới dùng các thành phần **`CircularProgressIndicator`**, **`LinearProgressIndicator`**, **`Text`**, **`Button`**, **`TextButton`**, **`Card`** và **`LazyColumn`** của Compose/Material 3.

Các tham số callback giữ UI độc lập với cơ chế lấy dữ liệu:

- `onRetry` yêu cầu ViewModel chạy lại thao tác tải/làm mới.
- `onCreateNote` đưa người dùng sang chức năng tạo ghi chú.
- `onOpenNote` mở đúng ghi chú theo ID.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    state: NotesUiState,
    onRetry: () -> Unit,
    onCreateNote: () -> Unit,
    onOpenNote: (Long) -> Unit
) {
    when (state) {
        NotesUiState.Loading -> CenteredState {
            CircularProgressIndicator()
            Text(
                "Đang tải ghi chú…",
                modifier = Modifier.semantics {
                    liveRegion = LiveRegionMode.Polite
                }
            )
        }

        NotesUiState.Empty -> CenteredState {
            Text(
                "Chưa có ghi chú",
                style = MaterialTheme.typography.titleLarge
            )
            Text("Tạo ghi chú đầu tiên để bắt đầu sổ tay.")
            Button(onClick = onCreateNote) {
                Text("Tạo ghi chú")
            }
            TextButton(onClick = onRetry) {
                Text("Tải lại")
            }
        }

        is NotesUiState.Error -> CenteredState {
            Text(
                "Không tải được ghi chú",
                style = MaterialTheme.typography.titleLarge
            )
            Text(
                state.message,
                modifier = Modifier.semantics {
                    liveRegion = LiveRegionMode.Polite
                }
            )
            Button(onClick = onRetry) {
                Text("Thử lại")
            }
        }

        is NotesUiState.Content -> Column(
            modifier = Modifier.fillMaxSize()
        ) {
            if (state.isRefreshing) {
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth()
                )
            }

            state.refreshError?.let { message ->
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = message,
                        modifier = Modifier.weight(1f),
                        color = MaterialTheme.colorScheme.error
                    )
                    TextButton(onClick = onRetry) {
                        Text("Thử lại")
                    }
                }
            }

            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                items(
                    items = state.notes,
                    key = { note -> note.id }
                ) { note ->
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.padding(16.dp)) {
                            Text(
                                note.title,
                                style = MaterialTheme.typography.titleMedium
                            )
                            Text(note.preview)
                            TextButton(
                                onClick = { onOpenNote(note.id) }
                            ) {
                                Text("Xem ghi chú")
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun CenteredState(
    content: @Composable ColumnScope.() -> Unit
) {
    Box(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        contentAlignment = Alignment.Center
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content
        )
    }
}
```

### Đọc mã theo từng nhánh

**Loading:** `CircularProgressIndicator` là chỉ báo không xác định phần trăm (*indeterminate*) vì ứng dụng chưa biết mức tiến độ cụ thể. Kèm văn bản “Đang tải ghi chú…” để người dùng và công cụ hỗ trợ biết chuyện gì đang diễn ra. Không bịa phần trăm nếu tiến độ thực tế không đo được.

**Empty:** đây là trạng thái đã có kết quả hợp lệ nhưng danh sách rỗng. Nút **Tạo ghi chú** là hành động chủ yếu; nút **Tải lại** là lựa chọn bổ sung nếu người dùng vừa đồng bộ trên thiết bị khác.

**Error:** cho biết thao tác không thành công, đồng thời đặt **Thử lại** gần nội dung lỗi. Callback không gọi API ngay trong composable; nó chuyển ý định của người dùng cho tầng quản lý trạng thái.

**Content:** dùng `LazyColumn` có `key = { note.id }`. Nếu làm mới, danh sách vẫn hiển thị và một thanh `LinearProgressIndicator` xuất hiện phía trên. Nếu cập nhật lỗi, một dòng cảnh báo và nút retry xuất hiện nhưng ghi chú cũ vẫn xem được.

**Chú ý:** màn hình này là ví dụ tập trung vào trạng thái; ứng dụng thực tế có thể thêm App Bar, nút tạo ghi chú, Snackbar, chế độ kéo để làm mới và điều hướng tùy thiết kế.

## 5. Vì sao không thực hiện tải dữ liệu trực tiếp trong composable?

Compose có thể **recompose** khi trạng thái thay đổi. Nếu gọi request hoặc tạo coroutine tùy tiện ngay trong phần thân composable, một lần vẽ lại có thể kéo theo nhiều yêu cầu lặp.

Không nên viết:

```kotlin
@Composable
fun WrongNotesScreen(repository: NotesRepository) {
    // Không làm như sau trong phần thân composable:
    // repository.refreshFromRemote()
}
```

Thay vào đó:

```text
Người dùng bấm Thử lại
        |
        v
onRetry() của NotesScreen
        |
        v
NotesViewModel.retry()
        |
        v
Repository: đọc Room / gọi API / cập nhật Room
        |
        v
StateFlow<NotesUiState>
        |
        v
Compose hiển thị trạng thái mới
```

ViewModel sở hữu quá trình tải; Compose chỉ nhận state và phát sự kiện tương tác. Những thao tác dài cần gắn với scope phù hợp. UI không nên phải biết địa chỉ API, exception từ HTTP client hoặc câu SQL.

Trong các trường hợp chỉ có composable đơn giản, `LaunchedEffect` có thể quản lý tác dụng phụ theo key và vòng đời composition. Với màn hình có Repository, retry, Room và đồng bộ, **ViewModel** thường là nơi thích hợp để điều phối công việc và bảo vệ dữ liệu khỏi những lần recomposition.

## 6. ViewModel quản lý loading, retry và dữ liệu cục bộ

Ví dụ sau minh họa cơ chế tải **ưu tiên dữ liệu đã có trên máy**. Repository cung cấp hai thao tác bất đồng bộ:

- `readLocalNotes()` đọc ghi chú đã lưu từ Room.
- `refreshFromRemote()` lấy dữ liệu từ API và cập nhật Room; nếu kết nối lỗi, hàm có thể ném exception. Repository là nơi chịu trách nhiệm về mapping và transaction.

```kotlin
interface NotesRepository {
    suspend fun readLocalNotes(): List<NoteSummary>
    suspend fun refreshFromRemote()
}
```

ViewModel quản lý kết quả và ngăn nhiều lượt tải chồng nhau:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val _uiState =
        MutableStateFlow<NotesUiState>(NotesUiState.Loading)

    val uiState: StateFlow<NotesUiState> = _uiState.asStateFlow()

    private var loadJob: Job? = null

    init {
        retry()
    }

    fun retry() {
        // Bỏ qua nhấn liên tục khi một lần tải đang chạy.
        if (loadJob?.isActive == true) return

        loadJob = viewModelScope.launch {
            val previouslyShown =
                (_uiState.value as? NotesUiState.Content)
                    ?.notes.orEmpty()

            if (previouslyShown.isNotEmpty()) {
                _uiState.value = NotesUiState.Content(
                    notes = previouslyShown,
                    isRefreshing = true
                )
            } else {
                _uiState.value = NotesUiState.Loading
            }

            // Ưu tiên dữ liệu đã ghi trên thiết bị.
            val cached = try {
                repository.readLocalNotes()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.value = if (previouslyShown.isNotEmpty()) {
                    NotesUiState.Content(
                        notes = previouslyShown,
                        refreshError = "Không đọc được dữ liệu mới trên máy."
                    )
                } else {
                    NotesUiState.Error(
                        "Không đọc được dữ liệu trên thiết bị. Hãy thử lại."
                    )
                }
                return@launch
            }

            val available = cached.ifEmpty { previouslyShown }

            _uiState.value = if (available.isNotEmpty()) {
                NotesUiState.Content(
                    notes = available,
                    isRefreshing = true
                )
            } else {
                NotesUiState.Loading
            }

            try {
                // Repository cập nhật Room sau khi API trả dữ liệu hợp lệ.
                repository.refreshFromRemote()

                val latest = repository.readLocalNotes()
                _uiState.value = if (latest.isEmpty()) {
                    NotesUiState.Empty
                } else {
                    NotesUiState.Content(notes = latest)
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.value = if (available.isNotEmpty()) {
                    NotesUiState.Content(
                        notes = available,
                        refreshError =
                            "Không thể cập nhật. Bạn vẫn xem được ghi chú đã lưu."
                    )
                } else {
                    NotesUiState.Error(
                        "Không tải được ghi chú. Kiểm tra kết nối rồi thử lại."
                    )
                }
            }
        }
    }
}
```

### Những bảo đảm và giới hạn của ví dụ

- `loadJob?.isActive == true` tránh người dùng bấm **Thử lại** liên tục làm mở nhiều request trùng nhau trong cùng ViewModel.
- Khi dữ liệu Room đã có, ViewModel chuyển sang **Content** ngay cả lúc network refresh đang chờ; người dùng không phải nhìn một màn hình trống.
- Khi tải từ xa thành công nhưng danh sách Room rỗng, ViewModel chọn **Empty**.
- Khi tải thất bại và không có ghi chú cục bộ, ViewModel chọn **Error**; nút retry cho phép thử lại.
- Khi có dữ liệu cục bộ nhưng mạng lỗi, ViewModel chọn **Content** kèm thông báo lỗi phụ, giữ khả năng đọc offline.
- `CancellationException` được ném lại để giữ đúng cơ chế hủy coroutine khi ViewModel không còn được sử dụng.

Đây là ví dụ **đọc snapshot** để tập trung vào chuyển trạng thái. Trong ứng dụng thực tế, để giao diện cập nhật ngay khi người dùng sửa ghi chú hoặc khi WorkManager ghi vào Room, Repository thường cung cấp **`Flow<List<NoteSummary>>`** từ DAO và ViewModel thu luồng đó. Khi ấy, phần xử lý trạng thái tải từ mạng nên được kết hợp với luồng Room, thay vì coi `readLocalNotes()` một lần là nguồn cập nhật duy nhất.

## 7. Thu StateFlow theo vòng đời của màn hình Compose

Tầng hiển thị nên thu state bằng API tích hợp vòng đời:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onCreateNote: () -> Unit,
    onOpenNote: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onRetry = viewModel::retry,
        onCreateNote = onCreateNote,
        onOpenNote = onOpenNote
    )
}
```

`collectAsStateWithLifecycle()` thu `StateFlow` theo vòng đời để UI không cần chủ động nhận cập nhật khi đã chuyển sang trạng thái không phù hợp. Dependency chứa API này là **Lifecycle Runtime Compose** thuộc AndroidX.

**Không khởi tạo ViewModel mới trong mỗi lần recomposition**. Ứng dụng phải lấy ViewModel từ đúng `ViewModelStoreOwner` thông qua cơ chế ViewModel/factory hoặc dependency injection đã thiết lập. Nếu ViewModel bị tạo lại không chủ đích, màn hình dễ quay về Loading và gọi mạng nhiều lần.

### Luồng với Room và đồng bộ nền

```mermaid
flowchart LR
    API["API từ xa"] --> Repo["Repository"]
    Repo --> Room["Room / SQLite"]
    Room --> DAO["DAO: Flow ghi chú"]
    DAO --> VM["ViewModel: StateFlow UI"]
    VM --> UI["Material 3 / Compose"]
    UI -->|"Thử lại"| VM
    WM["WorkManager: đồng bộ nền"] --> Repo
```

Trong kiến trúc ưu tiên offline, **Room là nguồn sự thật cục bộ**. Khi một worker đồng bộ xong và ghi dữ liệu mới vào Room, DAO phát dữ liệu mới để màn hình cập nhật. UI không cần biết worker đang chạy ở tiến trình hay lịch hệ thống nào; nếu muốn hiển thị tiến độ đồng bộ nền, phải quan sát một nguồn trạng thái phù hợp thay vì tự giả định từ `isLoading` của request trước.

## 8. Tách lỗi tải ban đầu và lỗi làm mới

Có hai tình huống trông giống nhau về mặt mạng nhưng yêu cầu UI khác nhau:

| Tình huống | Dữ liệu đang có | Phản hồi UI hợp lý |
| --- | --- | --- |
| Lần đầu mở, Room không có gì, API lỗi | Không có danh sách dùng được | **Error toàn màn hình** + Thử lại. |
| Đang xem 12 ghi chú đã lưu, API lỗi | Vẫn có 12 ghi chú | **Content** giữ danh sách + cảnh báo + Thử lại. |
| Lần đầu mở, API phản hồi thành công với 0 ghi chú | Đã biết danh sách rỗng | **Empty**, đề xuất Tạo ghi chú. |
| Có 12 ghi chú, bấm cập nhật | Vẫn có 12 ghi chú | **Content** + `LinearProgressIndicator`. |
| Đã tạo ghi chú ở Room và đang offline | Ghi chú mới đã lưu tại máy | Hiển thị ghi chú; đánh dấu chờ đồng bộ nếu sản phẩm yêu cầu. |

Đặt toàn màn hình Loading cho **mọi** thao tác làm mới gây nhấp nháy, che dữ liệu và làm mất ngữ cảnh người dùng đang đọc. Không nên xóa những item đã có chỉ vì máy chủ tạm thời không phản hồi.

### Retry cần được định nghĩa theo thao tác nào?

Nút **Thử lại** nên chạy lại thao tác đã thất bại, ví dụ tải danh sách hoặc cập nhật từ xa. Nó không được lặng lẽ xóa dữ liệu cục bộ hay thực hiện lại một thay đổi có thể gây trùng lặp nếu thao tác không idempotent.

Với `GET` đọc dữ liệu, việc thử lại thường đơn giản hơn. Với thao tác **tạo ghi chú**, **gửi bản sửa** hoặc **đồng bộ ghi chú**, có thể cần **ID yêu cầu**, khóa idempotency hoặc logic chống gửi trùng ở Repository/server. Chỉ mở lại một request sau khi chắc chắn trạng thái hệ thống có thể xử lý an toàn.

Đối với lỗi cần đăng nhập lại, hết quyền hoặc xung đột ghi, “Thử lại” đơn thuần có thể không khắc phục được; giao diện nên gợi ý hành động thực tế như **Đăng nhập** hoặc **Xem xung đột** thay cho một vòng retry vô hạn.

## 9. Đừng nhầm danh sách trống với kết quả tìm kiếm trống

Có hai câu chuyện khác nhau:

- **Danh sách dữ liệu gốc rỗng:** người dùng chưa có ghi chú → “Chưa có ghi chú”, nút **Tạo ghi chú**.
- **Có ghi chú nhưng bộ lọc không tìm thấy:** người dùng nhập từ khóa không khớp → “Không tìm thấy ghi chú phù hợp”, nút **Xóa bộ lọc**.

Ví dụ:

```kotlin
val allNotes = listOf(
    NoteSummary(1L, "Room", "Lưu offline"),
    NoteSummary(2L, "Compose", "Xây dựng UI")
)

val query = "WorkManager"
val filtered = allNotes.filter { note ->
    note.title.contains(query, ignoreCase = true) ||
        note.preview.contains(query, ignoreCase = true)
}

val noNotesAtAll = allNotes.isEmpty()         // false
val noSearchResults = filtered.isEmpty()      // true
```

Nếu không có kết quả lọc, **đừng xóa `allNotes` hoặc đánh dấu Repository lỗi**. UI có thể có nhánh phụ `NoSearchResults(query)` hoặc một khu vực empty riêng của màn hình tìm kiếm. Khi người dùng xóa từ khóa, danh sách gốc hiện lại mà không cần gọi API.

Với ứng dụng có nhiều bộ lọc, hãy giải thích rõ bộ lọc nào đang hoạt động để người dùng hiểu vì sao danh sách trống. Có thể thêm nút “Xóa tất cả bộ lọc” khi phù hợp.

## 10. Áp dụng cùng nguyên tắc cho biểu mẫu Material 3

Chương **Material và biểu mẫu** cũng cần xử lý trạng thái khi người dùng **lưu một ghi chú mới**. Khác với màn hình tải danh sách, biểu mẫu phải **giữ nguyên nội dung người dùng đã nhập khi gửi thất bại**.

Mô hình đơn giản:

```kotlin
data class NoteFormUiState(
    val title: String = "",
    val titleError: String? = null,
    val isSubmitting: Boolean = false,
    val submitError: String? = null
)
```

Một thành phần giao diện có thể nhận state và callback:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteForm(
    state: NoteFormUiState,
    onTitleChange: (String) -> Unit,
    onSubmit: () -> Unit
) {
    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề ghi chú") },
            isError = state.titleError != null,
            supportingText = {
                state.titleError?.let { Text(it) }
            },
            modifier = Modifier.fillMaxWidth()
        )

        state.submitError?.let { message ->
            Text(message)
        }

        Button(
            onClick = onSubmit,
            enabled = !state.isSubmitting
        ) {
            if (state.isSubmitting) {
                CircularProgressIndicator(
                    modifier = Modifier.padding(end = 8.dp)
                )
                Text("Đang lưu…")
            } else {
                Text("Lưu ghi chú")
            }
        }
    }
}
```

Quy tắc:

1. Khi nhập sai, hiển thị lỗi **ngay cạnh trường có vấn đề**, ví dụ tiêu đề chỉ có khoảng trắng; không chuyển cả biểu mẫu sang trang lỗi.
2. Khi đang lưu, thay nhãn nút bằng “Đang lưu…” và tạm khóa nút để tránh hai lần gửi.
3. Khi gửi thất bại, **giữ `state.title`**, hiện thông báo dễ hiểu và cho phép người dùng thử lại sau khi vấn đề được khắc phục.
4. Khi lưu thành công, xác nhận bản ghi đã được ghi vào nguồn dữ liệu phù hợp (chẳng hạn Room) trước khi điều hướng hoặc báo hoàn tất.
5. Đừng hiển thị một biểu mẫu trống sau lỗi nếu người dùng đã mất thời gian nhập dữ liệu.

Ví dụ `CircularProgressIndicator` trong nút chỉ minh họa trạng thái đang lưu; khi thiết kế thực tế nên dùng kích thước phù hợp với chiều cao nút và kiểm tra accessibility, nhất là nếu có văn bản dài hoặc phóng to cỡ chữ.

## 11. Thiết kế thông báo lỗi và hành động có thể phục hồi

Một thông báo tốt trả lời ba câu hỏi: **điều gì xảy ra, còn xem được gì, người dùng nên làm gì**.

| Thông báo mơ hồ | Thông báo dễ hành động hơn |
| --- | --- |
| “Error 500” | “Chưa thể cập nhật ghi chú. Bạn có thể thử lại.” |
| “ConnectionException” | “Không kết nối được. Kiểm tra mạng rồi thử lại.” |
| “Empty data” | “Chưa có ghi chú. Tạo ghi chú đầu tiên của bạn.” |
| “Loading...” không có nhãn chức năng | “Đang tải ghi chú…” |
| “Sync failed” khi vẫn có cache | “Không thể cập nhật. Ghi chú đã lưu trên thiết bị vẫn có thể xem.” |

Không đưa nguyên văn exception từ HTTP client lên giao diện. Mã lỗi chi tiết, tên lớp và stack trace có thể hữu ích cho **log chẩn đoán** nhưng không thích hợp cho phần lớn người dùng; tránh ghi token, nội dung ghi chú nhạy cảm hoặc thông tin xác thực vào log.

### Tránh retry vô hạn

Nút **Thử lại** do người dùng chủ động bấm khác với retry nền tự động. Với một số lỗi tạm thời, Repository có thể áp dụng backoff có giới hạn. Nhưng không nên có:

```kotlin
while (true) {
    // Gọi lại API ngay lập tức khi lỗi:
    // gây vòng lặp tiêu thụ mạng, pin và có thể làm quá tải server.
}
```

Với đồng bộ chạy nền, WorkManager có cơ chế yêu cầu chạy lại theo chính sách và điều kiện. UI có thể cho người dùng chủ động tải lại một lần; WorkManager đảm nhiệm các công việc bền vững cần hoạt động khi không còn màn hình. Hai cơ chế không nên cùng gửi một thay đổi nghiệp vụ mà thiếu phối hợp.

## 12. Material 3, khả năng tiếp cận và trải nghiệm thực tế

**Không chỉ hiển thị một spinner hoặc một dòng chữ “Lỗi”.** Cần bảo đảm trạng thái có ý nghĩa với nhiều cách sử dụng ứng dụng:

- **Phản hồi bằng chữ:** không chỉ phụ thuộc màu đỏ, biểu tượng hoặc hoạt ảnh. Loading có nhãn rõ; lỗi có lời giải thích và nút hành động.
- **Nút có tên dễ hiểu:** “Thử lại”, “Tạo ghi chú”, “Xóa bộ lọc” rõ hơn một biểu tượng không có `contentDescription`.
- **Tương phản và kiểu chữ:** dùng `MaterialTheme.colorScheme` và `typography` để phù hợp giao diện Material 3, kể cả chế độ tối. Kiểm tra khi người dùng tăng cỡ chữ.
- **Trạng thái động:** với thông điệp thay đổi quan trọng, cân nhắc `Modifier.semantics { liveRegion = LiveRegionMode.Polite }` để công cụ hỗ trợ nhận biết cập nhật. Không thông báo lại liên tục ở mọi recomposition.
- **Vùng chạm:** các nút quan trọng nên đủ lớn, không đặt hai hành động cạnh nhau quá sát khiến người dùng bấm nhầm.
- **Đang tải lâu:** nếu request có thể kéo dài, hiển thị lý do đang chờ hoặc phương án tiếp tục xem dữ liệu offline. Không khóa toàn bộ ứng dụng chỉ vì một thao tác đồng bộ nền.

### Progress indicator và dữ liệu có sẵn

| Mục đích | Thành phần minh họa | Cách dùng |
| --- | --- | --- |
| Tải ban đầu không biết thời lượng | `CircularProgressIndicator` | Trung tâm vùng trạng thái, có nhãn văn bản. |
| Làm mới trong khi danh sách vẫn hiển thị | `LinearProgressIndicator` | Một thanh tiến độ nhỏ phía trên danh sách. |
| Biết chính xác tiến độ công việc | Progress indicator có giá trị tiến độ | Chỉ dùng khi có số liệu đáng tin, không suy đoán. |
| Form đang gửi | Chỉ báo nhỏ trong nút hoặc vùng form | Giữ các trường đã nhập, hạn chế gửi trùng. |
| Công việc đồng bộ nền kéo dài | Thông báo trạng thái phù hợp / WorkManager state | Cân nhắc hiển thị ở mức độ không làm gián đoạn thao tác chính. |

Không dùng `Snackbar` làm **nơi duy nhất** chứa lỗi chặn màn hình, vì Snackbar tồn tại ngắn và dễ bị bỏ qua. Với lỗi có thể thử lại và không có dữ liệu, nên giữ thông báo cùng nút retry trên màn hình đến khi có thao tác tiếp theo.

## 13. Preview và kiểm thử từng trạng thái không cần mạng

Vì `NotesScreen` chỉ nhận `NotesUiState` và callback, ta có thể xem từng trạng thái trong Compose Preview mà không cần chạy Repository.

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(showBackground = true)
@Composable
fun NotesErrorPreview() {
    MaterialTheme {
        NotesScreen(
            state = NotesUiState.Error(
                "Không tải được ghi chú. Kiểm tra kết nối rồi thử lại."
            ),
            onRetry = {},
            onCreateNote = {},
            onOpenNote = {}
        )
    }
}

@Preview(showBackground = true)
@Composable
fun NotesEmptyPreview() {
    MaterialTheme {
        NotesScreen(
            state = NotesUiState.Empty,
            onRetry = {},
            onCreateNote = {},
            onOpenNote = {}
        )
    }
}
```

Có thể tạo thêm Preview cho **Loading**, **Content với dữ liệu** và **Content có `refreshError`**. Preview chỉ giúp kiểm tra bố cục tĩnh, không xác minh request thật hoặc vòng đời coroutine.

### Kiểm thử UI: nút Thử lại phải phát đúng callback

Với **Compose UI Testing** và JUnit, có thể kiểm tra nút retry:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NotesScreenTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun retryButtonInvokesCallback() {
        var retryCount = 0

        composeRule.setContent {
            MaterialTheme {
                NotesScreen(
                    state = NotesUiState.Error("Không có kết nối."),
                    onRetry = { retryCount++ },
                    onCreateNote = {},
                    onOpenNote = {}
                )
            }
        }

        composeRule.onNodeWithText("Thử lại").performClick()

        composeRule.runOnIdle {
            assertEquals(1, retryCount)
        }
    }
}
```

Test này chỉ xác nhận **sự kiện giao diện**. Để bảo đảm ViewModel gọi Repository, không tải đồng thời và chuyển Error → Loading → Content, nên có unit test riêng với fake Repository và dispatcher kiểm thử coroutine.

### Bảng tình huống nên kiểm tra

| Dữ kiện đầu vào | Kết quả cần thấy | Điều cần xác nhận |
| --- | --- | --- |
| Chưa có dữ liệu, request đang chạy | Loading | Có nhãn trạng thái; không hiển thị danh sách giả. |
| Repository thành công, trả `[]` | Empty | Có CTA “Tạo ghi chú”; không hiện lỗi. |
| Repository thành công, trả hai ghi chú ID 1 và 2 | Content | Hai hàng đúng ID; bấm đúng hàng mở đúng ghi chú. |
| Request lỗi, Room không có ghi chú | Error | Có thông báo và nút “Thử lại”. |
| Người dùng bấm “Thử lại” | Loading, sau đó trạng thái mới | Một lượt retry đang chạy; không tạo hai request do bấm liên tục. |
| Room có hai ghi chú, refresh từ xa lỗi | Content + cảnh báo | Hai ghi chú vẫn xem được, có nút retry phụ. |
| Người dùng nhập bộ lọc không khớp | No search results | Có giải thích “Không tìm thấy”, có thể xóa bộ lọc. |
| Form gửi thất bại | Form + lỗi | Nội dung đã nhập còn nguyên; có thể gửi lại an toàn. |
| Xoay màn hình khi loading | State tiếp tục theo ViewModel | Không gọi request lặp vô chủ đích. |
| Mất mạng rồi kết nối trở lại | Cache hiển thị trước, làm mới sau | Room và luồng trạng thái phản ánh dữ liệu mới. |

Khi kiểm thử trên thiết bị hoặc emulator, thay đổi trạng thái mạng và kiểm tra **Logcat**, response, cache Room cùng hành vi giao diện. Không suy từ việc nút retry xuất hiện rằng backend chắc chắn sẽ hoạt động.

## 14. Bài thực hành: danh sách sổ tay ngoại tuyến

Giả sử bạn có ba trường hợp dữ liệu độc lập:

- **A:** người dùng chưa có ghi chú; lần đọc từ nguồn dữ liệu hoàn tất thành công và nhận danh sách rỗng.
- **B:** Room đang có **2 ghi chú**: ID 11 “Lịch học Kotlin”, ID 12 “Ví dụ Compose”. API từ xa thất bại do mất mạng.
- **C:** lần đầu khởi chạy, Room chưa có ghi chú, API lỗi kết nối. Người dùng sau đó bấm **Thử lại**; yêu cầu mới thành công và lưu được một ghi chú ID 13 “Bắt đầu với Room”.

### Đề bài

1. Với mỗi trường hợp A, B, C, chọn **NotesUiState** tương ứng và giải thích điều gì phải hiển thị.
2. Trong B, nên hiện **Error toàn màn hình** hay **Content có cảnh báo**? Tại sao?
3. Với C, viết chuỗi trạng thái từ lúc mở màn hình, lỗi lần đầu, bấm retry, đến khi có ghi chú.
4. Nếu người dùng nhấn **Thử lại** ba lần liên tục trong lúc request đầu tiên đang chạy, ViewModel cần làm gì?
5. Mở rộng màn hình tìm kiếm: người dùng có 2 ghi chú ở B nhưng nhập từ khóa `"WorkManager"` không khớp. Đây có phải Empty của nguồn dữ liệu không?
6. Với form tạo ghi chú, người dùng nhập tiêu đề “Ôn Kotlin” nhưng mạng lỗi khi gửi. Nên giữ, xóa hay ghi đè giá trị trường nhập?

### Đáp án tự đối chiếu

| Trường hợp | Trạng thái | Nội dung hiển thị |
| --- | --- | --- |
| **A** | `NotesUiState.Empty` | “Chưa có ghi chú”, nút “Tạo ghi chú”; không báo lỗi. |
| **B** | `NotesUiState.Content(notes = cached, refreshError = "...")` | Hai ghi chú 11 và 12 vẫn hiển thị, có cảnh báo cập nhật lỗi cùng nút retry. |
| **C — trước phản hồi** | `NotesUiState.Loading` | Chỉ báo tiến độ và văn bản đang tải. |
| **C — request lỗi** | `NotesUiState.Error(message)` | Lời giải thích và nút “Thử lại”. |
| **C — bấm retry** | `NotesUiState.Loading` | Thể hiện đang thử tải lại. |
| **C — request thành công** | `NotesUiState.Content(listOf(note13))` | Hàng “Bắt đầu với Room”. |

**B:** Không nên thay danh sách bằng màn hình lỗi: người dùng vẫn có hai ghi chú đã lưu cục bộ. Nếu máy chủ chậm, lỗi không đồng nghĩa dữ liệu offline đã mất.

**C:** Chuỗi là **Loading → Error → Loading → Content**. ViewModel nên khóa một lượt tải đang hoạt động bằng `Job`, trạng thái gửi yêu cầu hoặc cơ chế tương đương; lần bấm tiếp theo trong lúc tải không tạo thêm request trùng.

**Dữ liệu lọc:** hai ghi chú trong Room vẫn tồn tại, nên không dùng **Empty của dữ liệu gốc** cho việc không khớp từ khóa. Hãy hiển thị trạng thái “Không tìm thấy ghi chú phù hợp” và nút xóa bộ lọc.

**Biểu mẫu:** giữ nguyên “Ôn Kotlin”. Chỉ xóa trường nhập sau khi ứng dụng xác nhận lưu thành công theo yêu cầu sản phẩm. Nếu cần đồng bộ ngoại tuyến, lưu thay đổi ở Room kèm trạng thái chờ đồng bộ trước khi báo người dùng rằng ghi chú đã được lưu tại thiết bị.

### Bài tập mở rộng

Thêm chức năng **Làm mới** khi danh sách đang có dữ liệu. Thực hiện:

1. Chuyển Content sang `Content(isRefreshing = true)` mà không xóa các bản ghi hiện có.
2. Gọi Repository để cập nhật dữ liệu từ API.
3. Nếu thành công, đọc danh sách mới từ Room rồi chuyển thành Content hoặc Empty phù hợp.
4. Nếu thất bại, giữ nội dung cũ, đặt `refreshError` và cho phép retry.
5. Kiểm tra rằng các item có **key theo ID ổn định** không mất danh tính chỉ vì dữ liệu mới được phát qua Flow.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Mặc định `emptyList()` và luôn hiển thị “Chưa có ghi chú” | Người dùng thấy empty giả trong lúc request chưa xong | Có trạng thái Loading riêng. |
| Xóa dữ liệu đang hiển thị khi refresh thất bại | Mất khả năng đọc offline dù Room còn bản ghi | Giữ Content và báo lỗi phụ. |
| Gọi API trực tiếp trong thân composable | Request lặp khi recomposition | ViewModel điều phối qua callback. |
| Cho nút retry chạy không giới hạn | Gửi nhiều request trùng, UI nhấp nháy | Bảo vệ thao tác đang chạy, retry có giới hạn khi tự động. |
| Hiện exception kỹ thuật nguyên văn | Khó hiểu, có thể lộ thông tin không phù hợp | Chuyển exception thành thông báo thân thiện. |
| Không phân biệt danh sách gốc rỗng với không có kết quả lọc | CTA sai, người dùng bị hướng đi tạo ghi chú không cần thiết | Tách “Chưa có ghi chú” và “Không tìm thấy”. |
| Spinner không có nhãn | Công cụ hỗ trợ và người dùng khó biết chuyện gì đang chờ | Có văn bản mô tả và semantics phù hợp. |
| Form mất dữ liệu sau lỗi gửi | Người dùng phải nhập lại | Giữ form state, hiển thị lỗi gần trường/vùng hành động. |
| Đưa mọi retry lên WorkManager | Trễ phản hồi cho thao tác người dùng vừa yêu cầu | Dùng retry UI cho tải tức thời; WorkManager cho công việc nền bền vững. |
| Chỉ kiểm tra happy path | Lỗi offline và empty dễ xuất hiện khi phát hành | Preview, test UI, fake Repository, thử trên emulator/thiết bị. |

## 16. Ghi nhớ

- **Loading**: chưa có dữ liệu đủ tin cậy, đang thực hiện thao tác tải; dùng tiến độ cùng nhãn.
- **Empty**: tải thành công nhưng thực sự không có ghi chú; đưa ra hành động hữu ích như **Tạo ghi chú**.
- **Error**: không lấy được dữ liệu cần thiết, không có dữ liệu dùng được; cung cấp **Thử lại** khi lỗi có thể phục hồi.
- **Content**: có dữ liệu; giữ nguyên danh sách khi làm mới hoặc lỗi tạm thời, hiển thị trạng thái phụ thay vì che toàn màn hình.
- **ViewModel + StateFlow** sở hữu trạng thái và điều phối retry; **Compose Material 3** chỉ hiển thị trạng thái và phát callback.
- **Room** giữ dữ liệu ngoại tuyến và phát thay đổi; **WorkManager** điều phối đồng bộ nền, không thay thế thao tác retry tức thời của người dùng.
- Thông báo tốt phải **dễ hiểu, có hành động cụ thể, hỗ trợ tiếp cận và không làm mất dữ liệu người dùng**.
- Trước khi phát hành Android qua Google Play, cần kiểm thử cả **đang tải, dữ liệu rỗng, mất mạng, retry, dữ liệu cache, form lỗi và phục hồi vòng đời** trên thiết bị phù hợp.

### Tài liệu tham khảo

- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state, recomposition và hoisting.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UI state, ViewModel và luồng sự kiện.
- [Android Developers — Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3): thành phần và hệ chủ đề Material 3.
- [Android Developers — Lifecycle-aware state collection](https://developer.android.com/develop/ui/compose/state#use-other-types-of-state-in-jetpack-compose): dùng trạng thái từ luồng bên ngoài trong Compose.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu dữ liệu cục bộ và quan sát.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững.
