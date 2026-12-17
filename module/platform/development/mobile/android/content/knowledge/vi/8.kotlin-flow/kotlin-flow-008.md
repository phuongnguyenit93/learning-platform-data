# Loại phản hồi tìm kiếm cũ khi truy vấn trước trả về sau truy vấn mới

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng có thể gõ từ khóa mới ngay khi một yêu cầu tìm kiếm trước đó vẫn đang chờ phản hồi. Nếu hai yêu cầu hoàn tất không theo thứ tự được gửi, giao diện có nguy cơ hiển thị **kết quả của từ khóa cũ** dưới ô tìm kiếm đang chứa từ khóa mới.

Bài thuộc chương **Flow** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Bạn sẽ dùng **Kotlin Flow**, **StateFlow** và các toán tử xử lý yêu cầu mới nhất để xây dựng tìm kiếm ghi chú qua ViewModel, có thể áp dụng cho dữ liệu từ **Room** hoặc API mạng. Chủ đề chính là **loại kết quả lỗi thời (stale result)**; sau đó bài liên hệ với vòng đời Compose, hủy coroutine, kiểm thử, đồng bộ nền bằng WorkManager và chất lượng trải nghiệm khi ứng dụng phát hành.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Mô tả lỗi **out-of-order response**: yêu cầu được gửi trước nhưng hoàn tất sau yêu cầu được gửi sau.
- Phân biệt ba việc: **giảm số yêu cầu** bằng `debounce`, **tránh truy vấn trùng nhau** bằng `distinctUntilChanged` và **loại công việc cũ** bằng `flatMapLatest` hoặc `collectLatest`.
- Thiết kế luồng tìm kiếm từ `OutlinedTextField` → `ViewModel` → `Flow` → repository → trạng thái UI.
- Hủy truy vấn trước khi truy vấn mới xuất hiện, ngăn kết quả cũ thay thế kết quả mới.
- Hiểu giới hạn của cancellation khi gọi API hoặc callback không hỗ trợ hủy; bổ sung kiểm tra định danh truy vấn khi cần.
- Kiểm thử tình huống phản hồi về **ngược thứ tự** bằng `kotlinx-coroutines-test`.
- Chọn công cụ phù hợp giữa tìm kiếm tương tác trên màn hình và công việc nền bền vững.

## 2. Vấn đề: phản hồi đến không theo thứ tự

Giả sử người dùng tìm ghi chú:

1. Nhập `"an"`, ứng dụng bắt đầu tìm kiếm A.
2. Ngay sau đó nhập thêm `"d"` thành `"and"`, ứng dụng bắt đầu tìm kiếm B.
3. Yêu cầu B mất **100 ms** và trả kết quả cho `"and"`.
4. Yêu cầu A mất **800 ms** và trả kết quả cho `"an"` sau B.
5. Nếu mỗi yêu cầu đều tự ghi vào cùng trạng thái giao diện, kết quả A có thể **ghi đè** B.

| Mốc minh họa | Sự kiện | Nội dung ô tìm kiếm | Nếu không bảo vệ |
| --- | --- | --- | --- |
| 0 ms | Gửi A cho `"an"` | `"an"` | Đang tải A |
| 50 ms | Gửi B cho `"and"` | `"and"` | Đang tải B |
| 150 ms | B trả về | `"and"` | Hiện kết quả **B** (đúng) |
| 800 ms | A trả về | `"and"` | Hiện kết quả **A** (sai) |

Đây là lỗi **stale search response**: kết quả dữ liệu hợp lệ đối với truy vấn lúc gửi, nhưng không còn hợp lệ đối với **truy vấn người dùng đang xem**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as ViewModel
    participant R as Repository/API
    U->>VM: query = "an"
    VM->>R: Search A ("an")
    U->>VM: query = "and"
    VM->>R: Search B ("and")
    R-->>VM: B về nhanh
    VM-->>U: Hiện kết quả "and"
    R-->>VM: A về muộn
    VM-->>U: Ghi đè bằng "an" (lỗi)
```

Vấn đề không nhất thiết do server chậm hoặc Room bị sai. Nó thường bắt nguồn từ **thiếu quy tắc xác định yêu cầu nào còn quyền cập nhật UI**.

## 3. Cách dễ viết nhưng sai: tạo coroutine độc lập cho mỗi ký tự

Ví dụ trong một ViewModel:

```kotlin
fun onQueryChanged(text: String) {
    query.value = text

    viewModelScope.launch {
        val notes = repository.search(text)
        _uiState.value = SearchUiState.Results(text, notes)
    }
}
```

Mỗi lần gõ tạo **một coroutine độc lập**. Những coroutine này có thể hoàn thành theo thứ tự bất kỳ. Khi A trả về sau B, lệnh gán `_uiState.value` của A vẫn chạy và ghi đè kết quả mới hơn.

Kể cả thêm `Dispatchers.IO`, `Mutex` hay `StateFlow` vào ví dụ, lỗi vẫn có thể xảy ra: những công cụ đó không tự quyết định **kết quả nào là mới nhất**. Cần đặt quy tắc vào luồng yêu cầu.

Một cách sửa thủ công là lưu `Job` hiện tại rồi hủy khi có từ khóa mới:

```kotlin
private var searchJob: Job? = null

fun onQueryChanged(text: String) {
    searchJob?.cancel()
    searchJob = viewModelScope.launch {
        val notes = repository.search(text)
        _uiState.value = SearchUiState.Results(text, notes)
    }
}
```

Cách này có thể dùng khi được triển khai cẩn thận, nhưng bạn còn phải tự quản lý job, trạng thái loading/error, thời gian chờ và callback không hỗ trợ cancellation. **Flow cung cấp cách biểu diễn chính sách “chỉ giữ công việc mới nhất” rõ ràng hơn.**

## 4. Ba toán tử cần phân biệt

| Toán tử | Ý nghĩa | Có tự loại yêu cầu cũ đang chạy không? |
| --- | --- | --- |
| `debounce(300)` | Đợi đầu vào tạm yên khoảng 300 ms rồi mới phát giá trị mới | **Không.** Chỉ trì hoãn việc phát đầu vào; tác vụ đang chạy ở downstream chưa bị hủy ngay khi người dùng gõ |
| `distinctUntilChanged()` | Bỏ các giá trị **liên tiếp bằng nhau** trên một Flow thông thường | **Không.** Chỉ lọc giá trị trùng, không hủy truy vấn cũ |
| `flatMapLatest { ... }` | Khi upstream phát giá trị mới, hủy việc thu thập luồng con cũ và chuyển sang luồng mới | **Có**, trong phạm vi luồng con hỗ trợ hủy có cấu trúc |
| `collectLatest { ... }` | Hủy **khối xử lý** lần phát trước khi giá trị mới tới | **Có**, nếu công việc được thực hiện bên trong khối đó |
| `mapLatest { ... }` | Hủy phép biến đổi đang xử lý giá trị cũ khi nhận giá trị mới | **Có**, cho một phép biến đổi bất đồng bộ |

### `debounce` không đồng nghĩa hủy ngay

Một pipeline dễ gặp:

```kotlin
query
    .debounce(300)
    .distinctUntilChanged()
    .flatMapLatest { searchText ->
        flow { emit(repository.search(searchText)) }
    }
```

Pipeline trên **giảm số yêu cầu** khi người dùng gõ liên tục. Tuy nhiên, nếu tìm kiếm cho `"an"` đã chạy và người dùng bắt đầu nhập `"and"`, đầu vào `"and"` chỉ đi tới `flatMapLatest` **sau khoảng debounce**. Trong thời gian chờ đó, kết quả `"an"` vẫn có thể trả về và được phát ra.

Đối với một số UI, chớp kết quả cũ trong lúc gõ có thể chấp nhận được. Nhưng nếu yêu cầu là **không để kết quả của truy vấn cũ hiện dưới truy vấn mới**, cần **hủy hoặc vô hiệu hóa yêu cầu cũ ngay khi đầu vào thay đổi**.

### Đưa khoảng chờ vào bên trong `flatMapLatest`

Cấu trúc sử dụng trong bài:

```kotlin
query.flatMapLatest { latestText ->
    flow {
        // 1. Phát Loading/Empty ngay khi nhận latestText.
        // 2. Đợi 300 ms rồi mới gọi repository.
        // 3. Chỉ phát kết quả nếu luồng này chưa bị hủy.
    }
}
```

Khi `query` đổi, `flatMapLatest` lập tức hủy luồng con của query trước; luồng con mới có thể phát trạng thái **Loading** ngay rồi `delay(300)` trước khi tìm kiếm. Như vậy khoảng chờ vẫn có tác dụng giảm truy vấn, còn việc loại truy vấn cũ không phải đợi hết debounce.

> **Điều kiện:** cơ chế hủy có tác dụng trong phạm vi coroutine/Flow. Một API callback bên ngoài không tuân theo cancellation vẫn có thể gọi callback trễ. Nếu callback đó tự ghi thẳng vào UI, cần thêm cơ chế chặn kết quả lỗi thời; xem mục 9.

## 5. Ví dụ hoàn chỉnh: tìm kiếm ghi chú trong ViewModel

### 5.1. Định nghĩa dữ liệu và giao diện repository

Ví dụ giả định repository tìm kiếm ghi chú bằng một hàm `suspend`, có thể lấy dữ liệu từ API hoặc từ một nguồn cục bộ. Để tập trung vào Flow, phần triển khai thật của repository sẽ được thay thế bằng fake trong kiểm thử.

```kotlin
data class Note(
    val id: Long,
    val title: String
)

interface NoteSearchRepository {
    suspend fun search(query: String): List<Note>
}
```

Ta dùng trạng thái UI phân biệt **chưa nhập**, **đang tải**, **có kết quả** và **lỗi**. Mỗi trạng thái liên quan đến truy vấn đều chứa `query` để dễ đối chiếu và kiểm thử:

```kotlin
sealed interface SearchUiState {
    object Empty : SearchUiState

    data class Loading(
        val query: String
    ) : SearchUiState

    data class Results(
        val query: String,
        val notes: List<Note>
    ) : SearchUiState

    data class Failure(
        val query: String,
        val message: String
    ) : SearchUiState
}
```

Giữ `query` trong `Results` cũng giúp phát hiện một kết quả không khớp với nội dung ô nhập hiện tại, thay vì chỉ nhìn danh sách ghi chú.

### 5.2. Tạo luồng “latest wins”

Tách chính sách tìm kiếm thành một hàm nhận `Flow<String>`. Điều này cho phép kiểm thử **không phụ thuộc Android UI**:

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow

@OptIn(ExperimentalCoroutinesApi::class)
fun searchStates(
    queries: Flow<String>,
    repository: NoteSearchRepository,
    typingDelayMillis: Long = 300L
): Flow<SearchUiState> {
    require(typingDelayMillis >= 0L)

    return queries.flatMapLatest { rawQuery ->
        val term = rawQuery.trim()

        flow<SearchUiState> {
            if (term.isEmpty()) {
                emit(SearchUiState.Empty)
                return@flow
            }

            // Phát trạng thái mới ngay khi ký tự thay đổi.
            emit(SearchUiState.Loading(term))

            // Trì hoãn yêu cầu mới, nhưng truy vấn cũ đã bị hủy.
            delay(typingDelayMillis)

            val found = repository.search(term)
            emit(SearchUiState.Results(term, found))
        }.catch { error ->
            // CancellationException không phải lỗi tìm kiếm.
            if (error is CancellationException) throw error

            emit(
                SearchUiState.Failure(
                    query = term,
                    message = "Không thể tìm kiếm. Hãy thử lại."
                )
            )
        }
    }
}
```

**Từng bước của một lần nhập mới:**

1. `queries` phát chuỗi mới.
2. `flatMapLatest` hủy luồng con đang xử lý chuỗi trước, rồi tạo luồng con cho chuỗi mới.
3. `trim()` chuẩn hóa khoảng trắng ở đầu/cuối.
4. Chuỗi rỗng phát `Empty`; chuỗi có nội dung phát `Loading(term)`.
5. Luồng con đợi `delay(300)`; nếu trong lúc đó có chuỗi mới, luồng bị hủy và **không gọi repository** cho chuỗi đã bị thay thế.
6. Nếu chưa bị hủy, repository thực hiện tìm kiếm.
7. Khi trả về, luồng phát `Results(term, found)`. Nếu luồng đã bị hủy trong lúc đợi repository, cơ chế Flow/coroutine không cho phép kết quả cũ được phát thành công qua luồng đã hủy.
8. Nếu tìm kiếm ném lỗi thông thường, `catch` của **luồng con** phát `Failure(term, ...)`; một truy vấn sau vẫn có thể bắt đầu bình thường.

Ở đây `catch` nằm **bên trong** `flatMapLatest`. Nếu đặt `catch` chỉ ở cuối một pipeline dài rồi phát một giá trị lỗi mà không tiếp tục upstream, một ngoại lệ ở truy vấn cũ có thể khiến toàn bộ quá trình thu thập kết thúc, làm những truy vấn sau không được xử lý.

**Điểm cần hiểu về chuẩn hóa:** `trim()` giúp không tìm kiếm chuỗi toàn khoảng trắng. Nhưng nếu người dùng thêm khoảng trắng cuối chuỗi, input mới vẫn có thể tạo lần xử lý mới dù `term` sau `trim()` không đổi. Đây là lựa chọn ưu tiên **hủy ngay khi raw input thay đổi**; nếu muốn tránh truy vấn lặp do chuẩn hóa, có thể quản lý riêng khóa truy vấn chuẩn hóa và trạng thái hiển thị, miễn sao không cho phép kết quả cũ hiện dưới một input không còn phù hợp.

### 5.3. Kết nối với ViewModel

`ViewModel` chỉ cần lưu truy vấn người dùng gõ và thu thập trạng thái từ pipeline:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteSearchViewModel(
    private val repository: NoteSearchRepository
) : ViewModel() {
    private val _query = MutableStateFlow("")
    val query: StateFlow<String> = _query.asStateFlow()

    private val _uiState =
        MutableStateFlow<SearchUiState>(SearchUiState.Empty)
    val uiState: StateFlow<SearchUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            searchStates(_query, repository).collect { state ->
                _uiState.value = state
            }
        }
    }

    fun onQueryChanged(newQuery: String) {
        _query.value = newQuery
    }
}
```

`viewModelScope` gắn vòng đời công việc tìm kiếm với ViewModel; khi ViewModel bị giải phóng bình thường, coroutine đang thu thập được hủy. Hai `StateFlow` có vai trò riêng: `query` là đầu vào đang hiển thị; `uiState` là kết quả xử lý.

Một `MutableStateFlow` vốn **không phát lại giá trị bằng giá trị hiện tại** theo phép so sánh `equals`; do đó thêm `distinctUntilChanged()` trực tiếp lên StateFlow là dư thừa. Với một luồng đầu vào khác như `callbackFlow`, toán tử đó vẫn có thể hữu ích.

Ví dụ sử dụng constructor có repository, nên ứng dụng thực tế cần tạo ViewModel bằng **ViewModelProvider.Factory** hoặc dependency injection phù hợp; không giả định `viewModel()` có thể tự tạo nó mà không cung cấp dependency.

### 5.4. Hiển thị trong Jetpack Compose

Màn hình nhận ViewModel đã được khởi tạo và thu thập trạng thái theo vòng đời:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteSearchScreen(viewModel: NoteSearchViewModel) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column(Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = query,
            onValueChange = viewModel::onQueryChanged,
            label = { Text("Tìm ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        if (query.isBlank()) {
            Text("Nhập từ khóa để tìm ghi chú")
        } else {
            when (val current = state) {
                SearchUiState.Empty -> {
                    Text("Đang chuẩn bị tìm kiếm...")
                }
                is SearchUiState.Loading -> {
                    CircularProgressIndicator()
                }
                is SearchUiState.Results -> {
                    if (current.query != query.trim()) {
                        Text("Đang cập nhật truy vấn...")
                    } else if (current.notes.isEmpty()) {
                        Text("Không tìm thấy ghi chú")
                    } else {
                        LazyColumn {
                            items(
                                items = current.notes,
                                key = { note -> note.id }
                            ) { note ->
                                Text(note.title)
                            }
                        }
                    }
                }
                is SearchUiState.Failure -> {
                    if (current.query != query.trim()) {
                        Text("Đang cập nhật truy vấn...")
                    } else {
                        Text(current.message)
                    }
                }
            }
        }
    }
}
```

Ở phần `Results` và `Failure`, điều kiện `current.query != query.trim()` là một **hàng rào hiển thị bổ sung**: nếu Compose đã nhận chuỗi mới nhưng luồng xử lý chưa kịp phát trạng thái tương ứng trong cùng lượt vẽ, UI cũng không hiển thị kết quả gắn với truy vấn khác.

Để dùng `collectAsStateWithLifecycle()`, dự án cần dependency `lifecycle-runtime-compose`; `LazyColumn` thuộc Compose Foundation và các thành phần hiển thị thuộc Material 3. Đối với ứng dụng đa ngôn ngữ, nên chuyển chuỗi hiển thị sang `string resources` thay vì hard-code.

## 6. Quan sát luồng thời gian của giải pháp

Giả sử người dùng nhập hai truy vấn và ta dùng `typingDelayMillis = 300`:

| Thời điểm minh họa | Sự kiện | Pipeline hành động |
| --- | --- | --- |
| 0 ms | Nhập `"an"` | Phát `Loading("an")`, bắt đầu đợi 300 ms |
| 300 ms | Không có thay đổi mới | Bắt đầu repository.search("an") |
| 350 ms | Đổi thành `"and"` | **Hủy luồng "an" ngay**, phát `Loading("and")`, bắt đầu đợi mới |
| 650 ms | Không có thay đổi mới | Bắt đầu repository.search("and") |
| 750 ms | `"and"` trả về | Phát và hiển thị `Results("and", ...)` |
| 1.100 ms | Server từng xử lý `"an"` trả muộn | Không được đưa vào pipeline đã hủy; UI vẫn là `"and"` |

Với repository dựa trên hàm `suspend` hỗ trợ cancellation, công việc cũ dừng khi không còn cần thiết. Nếu request mạng đã được gửi đi, việc hủy client **không nhất thiết làm server ngừng xử lý**, nhưng kết quả trả muộn không còn có quyền cập nhật UI theo pipeline.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant F as flatMapLatest
    participant A as Search A
    participant B as Search B
    participant UI as StateFlow/Compose
    U->>F: "an"
    F->>UI: Loading("an")
    F->>A: Bắt đầu A sau khoảng chờ
    U->>F: "and"
    F-xA: Hủy luồng cũ
    F->>UI: Loading("and")
    F->>B: Bắt đầu B sau khoảng chờ
    B-->>F: Results("and")
    F->>UI: Chỉ hiện kết quả mới
```

Không nên suy luận rằng mỗi lần gõ **đều chắc chắn tạo một yêu cầu mạng**: nếu người dùng gõ liên tục trong 300 ms, phần lớn luồng con bị hủy khi vẫn đang `delay`, nên repository chưa được gọi.

## 7. Khi nào chọn `collectLatest` hoặc `mapLatest`?

### `collectLatest` khi chỉ cần xử lý tại điểm tiêu thụ

Nếu bạn không cần biến mỗi truy vấn thành một Flow con, có thể thực hiện tìm kiếm ngay trong `collectLatest`:

```kotlin
viewModelScope.launch {
    query.collectLatest { raw ->
        val term = raw.trim()

        if (term.isEmpty()) {
            _uiState.value = SearchUiState.Empty
            return@collectLatest
        }

        _uiState.value = SearchUiState.Loading(term)
        delay(300)

        try {
            val notes = repository.search(term)
            _uiState.value = SearchUiState.Results(term, notes)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _uiState.value = SearchUiState.Failure(
                term,
                "Không thể tìm kiếm. Hãy thử lại."
            )
        }
    }
}
```

Khi `query` có giá trị mới, `collectLatest` hủy khối xử lý đang thực hiện. Mẫu này dễ đọc với thao tác tìm kiếm đơn giản. Nếu cần ghép nhiều nguồn Flow hoặc muốn kiểm thử pipeline thuần Kotlin, `flatMapLatest` thường tiện hơn.

Cần import `kotlinx.coroutines.flow.collectLatest` và `kotlinx.coroutines.CancellationException`, cùng các API coroutine được sử dụng.

### `mapLatest` khi mỗi đầu vào tạo một kết quả bất đồng bộ

`mapLatest` phù hợp khi bạn muốn tạo ra **một giá trị kết quả cho mỗi đầu vào đang còn hiệu lực**:

```kotlin
query.mapLatest { raw ->
    val term = raw.trim()
    if (term.isEmpty()) {
        emptyList()
    } else {
        delay(300)
        repository.search(term)
    }
}
```

Tuy nhiên, đoạn ngắn này chưa biểu diễn trạng thái **Loading**, **Empty**, **Failure** và chưa gắn `query` vào kết quả. Nó minh họa semantics “latest”; cho UI hoàn chỉnh, dùng cấu trúc trạng thái rõ ràng như ở mục 5.

`flatMapLatest` đặc biệt hữu ích nếu repository **trả về một Flow liên tục** thay vì một kết quả duy nhất, ví dụ Room phát dữ liệu mới mỗi khi bảng thay đổi.

## 8. Kết hợp với Room Flow

Với tìm kiếm cục bộ, một DAO Room thường trả về `Flow<List<NoteEntity>>`:

```kotlin
@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE title LIKE '%' || :keyword || '%' " +
            "ORDER BY title"
    )
    fun observeByTitle(keyword: String): Flow<List<NoteEntity>>
}
```

Ví dụ này giả định `NoteEntity` tương ứng bảng `notes` có cột `title`. Truy vấn `LIKE` chỉ nhằm minh họa: ký tự `%` và `_` trong từ khóa có ý nghĩa đặc biệt với SQL, nên sản phẩm thực tế cần quyết định quy tắc **escape** ký tự tìm kiếm hoặc dùng FTS phù hợp.

Vì `observeByTitle(...)` là Flow, mỗi truy vấn mới nên **chuyển việc thu thập sang Flow mới**, thay vì launch nhiều collector sống song song:

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
fun observeLatestSearch(
    queries: Flow<String>,
    dao: NoteDao
): Flow<List<NoteEntity>> =
    queries.flatMapLatest { raw ->
        val term = raw.trim()

        if (term.isEmpty()) {
            flowOf(emptyList())
        } else {
            flow {
                delay(300)
                emitAll(dao.observeByTitle(term))
            }
        }
    }
```

Ví dụ dùng các import `kotlinx.coroutines.delay`, `kotlinx.coroutines.flow.*` và `kotlinx.coroutines.ExperimentalCoroutinesApi`. `emitAll` thu thập dữ liệu từ Room rồi phát vào luồng hiện tại. Khi query đổi, `flatMapLatest` hủy collector của query cũ và bắt đầu luồng mới; danh sách không còn trộn giữa các truy vấn.

**Chú ý phân biệt:** Room có thể phát lại kết quả nhiều lần vì dữ liệu bảng thay đổi; đó là hành vi hợp lệ của Flow quan sát dữ liệu. `flatMapLatest` giúp chuyển từ **một truy vấn** sang **truy vấn khác**, không ngăn các cập nhật hợp lệ cho truy vấn đang dùng.

Room giải quyết lưu trữ bền vững; việc hủy tìm kiếm cũ chỉ là chính sách hiển thị. Với ứng dụng offline-first, bạn có thể tìm trong dữ liệu Room trước, còn công việc đồng bộ qua **WorkManager** làm thay đổi database sau; Flow của Room sẽ phát danh sách cập nhật cho truy vấn hiện tại khi dữ liệu thay đổi.

## 9. Nếu API không hỗ trợ cancellation thì sao?

Một số SDK cũ có API callback:

```kotlin
legacyApi.search(query) { notes ->
    // Callback có thể chạy muộn dù người dùng đã đổi query.
}
```

Nếu callback này **ghi thẳng vào `_uiState`**, nó nằm ngoài cấu trúc hủy của Flow; kết quả A có thể vẫn ghi đè B. Có hai hướng:

1. **Ưu tiên bọc API callback thành suspend/Flow có hỗ trợ hủy**, dùng `suspendCancellableCoroutine` hoặc `callbackFlow`, và hủy/đăng ký lại callback nếu SDK cung cấp cách làm. Không quên thu hồi listener để tránh rò rỉ tài nguyên.
2. **Kiểm tra thế hệ yêu cầu** (request generation) trước khi chấp nhận kết quả, kể cả khi việc hủy request bên ngoài không thực hiện được.

Ví dụ ý tưởng cho API callback trả kết quả một lần. Đây là ví dụ **thay thế** cho pipeline Flow ở mục 5 nếu buộc phải dùng SDK callback không tuân theo cancellation:

```kotlin
import java.util.concurrent.atomic.AtomicLong
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.launch

class LegacySearchCoordinator(
    private val api: LegacySearchApi
) : ViewModel() {
    private val latestGeneration = AtomicLong(0L)

    fun onQueryChanged(text: String) {
        // Tăng ngay khi người dùng đổi input, không đợi debounce.
        val generation = latestGeneration.incrementAndGet()

        api.search(text) { notes ->
            viewModelScope.launch {
                if (generation != latestGeneration.get()) {
                    return@launch // Bỏ phản hồi lỗi thời.
                }

                // Chỉ cập nhật trạng thái kết quả mới nhất ở đây.
                showResultsFor(text, notes)
            }
        }
    }

    private fun showResultsFor(
        query: String,
        notes: List<Note>
    ) {
        // Cập nhật StateFlow của lớp điều phối thực tế.
    }
}

interface LegacySearchApi {
    fun search(
        query: String,
        callback: (List<Note>) -> Unit
    )
}
```

Điểm quan trọng là `latestGeneration` được tăng **khi input thay đổi**, không chỉ khi request mới bắt đầu. Nhờ vậy, phản hồi cũ cũng bị vô hiệu hóa trong lúc UI đang chờ debounce.

Mẫu trên dùng một số phương thức minh họa và cần bổ sung xử lý lỗi, loading, dọn callback và chính sách luồng cho SDK cụ thể. `AtomicLong` đảm bảo việc đọc/ghi generation an toàn giữa các thread; `viewModelScope.launch` đưa bước cập nhật UI vào ngữ cảnh coroutine phù hợp.

**Tại sao không chỉ so sánh chuỗi query?** Người dùng có thể gõ `"an"` → `"and"` → xóa trở lại `"an"`. Phản hồi của **yêu cầu "an" đầu tiên** có cùng chuỗi với input hiện tại nhưng không nhất thiết phản ánh ngữ cảnh hoặc dữ liệu mới nhất. Generation giúp phân biệt hai lượt yêu cầu cùng nội dung (vấn đề thường được gọi là *ABA*). Trong pipeline Flow, một collection cũ đã bị hủy không được phép tự phát kết quả hợp lệ nữa.

## 10. Cancellation là hợp tác, không phải hoàn tác mọi công việc

Trong Kotlin coroutines, hủy hoạt động tốt tại các **suspension point** có hỗ trợ cancellation như `delay` hoặc nhiều API `suspend` hiện đại. Tuy nhiên, cần hiểu giới hạn:

- Nếu một hàm tìm kiếm dùng **I/O chặn luồng**, không kiểm tra hủy và không hỗ trợ ngắt, việc dừng công việc thực tế có thể chậm hơn mong đợi. Cần dùng client/adapter có hỗ trợ hủy phù hợp.
- Nếu yêu cầu đã được server nhận, hủy ở client **không hoàn tác** việc server từng xử lý. Đối với tìm kiếm chỉ đọc, điều này thường chỉ làm tốn tài nguyên; với lệnh ghi dữ liệu thì cần cơ chế idempotency riêng.
- Nếu mã dùng `withContext(NonCancellable)` hoặc tự launch coroutine không cùng cấu trúc để xử lý kết quả, nó có thể tiếp tục chạy dù luồng tìm kiếm cũ bị hủy. Không dùng `NonCancellable` để “bảo vệ” thao tác search thông thường.
- Nếu repository dùng callback tự đẩy trạng thái trực tiếp vào ViewModel, cancellation của Flow không quản lý được đường cập nhật đó.

**Không nuốt `CancellationException`:**

```kotlin
try {
    repository.search(query)
} catch (e: CancellationException) {
    throw e
} catch (e: Exception) {
    // Xử lý lỗi mạng hoặc truy vấn thông thường.
}
```

Nếu biến cancellation thành `Failure` hoặc `emptyList()`, logic xử lý có thể hiểu nhầm việc hủy là một yêu cầu vừa hoàn tất. `catch` của Kotlin Flow thường bỏ qua ngoại lệ hủy dòng đúng cách; viết nhánh ném tiếp giúp bảo toàn ngữ nghĩa khi thay đổi code.

## 11. Những lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Điều chỉnh |
| --- | --- | --- |
| Kết quả cũ xuất hiện sau kết quả mới | Mỗi ký tự tạo `launch` độc lập, không có chính sách latest | Dùng `flatMapLatest`/`collectLatest` cho cùng luồng input |
| Kết quả cũ thoáng hiện **trong lúc gõ** | `debounce` nằm trước `flatMapLatest`, nên chưa hủy in-flight request | Chuyển khoảng chờ vào luồng con; phát Loading ngay khi raw input đổi |
| Truy vấn cứ chạy mãi dù rời màn hình | Collector gắn với scope sống quá lâu hoặc tự tạo scope không được quản lý | Dùng `viewModelScope`/scope theo vòng đời, tránh `GlobalScope` |
| Bấm tiếp mà tìm kiếm không chạy sau một lần gặp lỗi | Ngoại lệ làm kết thúc collector bao ngoài | Bắt và chuyển lỗi thành trạng thái ngay trong luồng con của từng query |
| Chỉ nhập khoảng trắng vẫn gửi request | Không chuẩn hóa và xử lý rỗng | `trim()` và phát `Empty` sớm |
| Kết quả mới hiện nhưng ô nhập đã đổi | Hai StateFlow được cập nhật vào hai thời điểm khác nhau | Gắn `query` vào state và kiểm tra sự phù hợp trước khi render |
| Callback SDK cũ vẫn ghi đè UI | Callback chạy ngoài phạm vi cancel của Flow | Hủy listener nếu được; dùng request generation trước khi nhận kết quả |
| Hai từ khóa bằng nhau chạy nhiều lần | Input đến từ Flow không loại giá trị trùng hoặc thay đổi chuẩn hóa không cần thiết | Dùng `distinctUntilChanged` trên Flow thông thường; xem cách chuẩn hóa query |
| Danh sách từ Room không cập nhật sau khi dữ liệu thay đổi | Repository trả snapshot một lần thay vì Flow liên tục | Dùng DAO trả `Flow` và thu thập bằng `flatMapLatest` |
| UI bị giật khi gõ | Gọi mạng/đọc DB đồng bộ nặng trên main, hoặc search quá nhiều | Dùng API suspend/dispatcher đúng, delay trước tìm kiếm và giới hạn số yêu cầu |

### Phân biệt lỗi phản hồi cũ với lỗi tranh chấp dữ liệu

Nếu cả A và B cùng cập nhật một biến dùng chung, có thể xuất hiện **race condition**. Nhưng “chỉ hiện phản hồi của truy vấn hiện tại” là một quy tắc **ngữ nghĩa về thứ tự và tính mới**, không chỉ là an toàn ghi nhớ. `Mutex` có thể khiến hai câu lệnh ghi không chạy cùng lúc nhưng vẫn cho phép A ghi **sau** B; do đó cần chính sách latest hoặc kiểm tra định danh request.

## 12. Kiểm thử phản hồi về ngược thứ tự

Để kiểm thử đáng tin cậy, tách pipeline `searchStates` khỏi Android ViewModel. Dùng một fake repository có thời gian phản hồi xác định; `runTest` giúp điều khiển thời gian ảo thay vì chờ mạng thật.

Ví dụ dưới đây dùng JUnit 4 và `kotlinx-coroutines-test`:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchStatesTest {

    @Test
    fun slowOldQueryNeverReplacesNewerResults() = runTest {
        val queries = MutableSharedFlow<String>()
        val observed = mutableListOf<SearchUiState>()

        val fake = object : NoteSearchRepository {
            override suspend fun search(
                query: String
            ): List<Note> {
                delay(if (query == "an") 800 else 50)
                return listOf(Note(id = 1, title = query))
            }
        }

        backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            searchStates(queries, fake).collect { observed += it }
        }

        queries.emit("an")
        advanceTimeBy(350)  // Search "an" đã bắt đầu.
        runCurrent()

        queries.emit("and") // Hủy "an" ngay.
        advanceTimeBy(400)  // 300 ms đợi + 50 ms search "and".
        runCurrent()

        assertTrue(
            observed.any {
                it is SearchUiState.Results && it.query == "and"
            }
        )
        assertFalse(
            observed.any {
                it is SearchUiState.Results && it.query == "an"
            }
        )
    }
}
```

Ở ví dụ này, `UnconfinedTestDispatcher(testScheduler)` giúp collector bắt đầu trước lúc phát query đầu; `backgroundScope` được hủy khi `runTest` kết thúc. Với timeline trên:

- `"an"` bắt đầu repository sau 300 ms, nhưng yêu cầu kéo dài 800 ms.
- Tại 350 ms, `"and"` xuất hiện và hủy luồng con `"an"`.
- `"and"` đợi 300 ms rồi trả kết quả sau 50 ms nữa.
- Khi tiến thời gian ảo 400 ms, chỉ kết quả `"and"` được chấp nhận.

### Các trường hợp nên kiểm thử thêm

1. **Nhập rất nhanh:** `"a"` → `"an"` → `"and"` trong khoảng ngắn hơn 300 ms; repository chỉ nên được gọi cho truy vấn còn hiệu lực sau khoảng chờ.
2. **Xóa sạch từ khóa:** đang tìm `"and"` rồi xóa thành chuỗi rỗng; UI chuyển `Empty` và không nhận kết quả `"and"` đến muộn.
3. **Lỗi mạng:** repository ném `IOException` cho một truy vấn; UI hiển thị `Failure` và vẫn xử lý được truy vấn mới.
4. **Hủy collector:** ViewModel kết thúc; không có kết quả mới được phép ghi sau khi coroutine bị hủy.
5. **Callback không hợp tác:** giả lập callback A đến sau B; xác minh generation của A bị bỏ qua.
6. **Trùng dữ liệu:** DAO Room phát cập nhật mới cho **cùng truy vấn**; UI chấp nhận kết quả đó vì không phải phản hồi lỗi thời.

Một test chạy thành công là bằng chứng cho kịch bản được mô phỏng. Bạn vẫn cần kiểm tra trên thiết bị thật với mạng chậm, chuyển giữa nền/tiền cảnh và thao tác nhập nhanh để xác minh trải nghiệm.

## 13. Thực hành

### Bài 1 — Dự đoán trạng thái

Người dùng nhập `"hoa"` tại **0 ms**, tìm kiếm bắt đầu ở **300 ms** và được giả lập sẽ trả sau **1.000 ms**. Tại **350 ms**, người dùng đổi thành `"hoan"`; lần tìm kiếm mới bắt đầu sau 300 ms và trả sau 100 ms.

Với `searchStates` ở mục 5, hãy xác định trạng thái UI được phát ở mốc 0, 350 và 750 ms, cũng như trạng thái sau thời điểm phản hồi cũ lẽ ra hoàn tất.

### Bài 2 — Phát hiện lỗi `debounce`

Bạn có pipeline:

```kotlin
query
    .debounce(500)
    .flatMapLatest { text ->
        flow { emit(repository.search(text)) }
    }
```

Giải thích vì sao `debounce` **không ngăn hoàn toàn** việc hiển thị kết quả cũ trong khoảng 500 ms sau khi người dùng đổi query. Hãy thay đổi vị trí chờ để hủy công việc cũ ngay khi nhận đầu vào mới.

### Bài 3 — Chặn callback muộn

Một SDK tìm kiếm không có phương thức hủy và trả callback không theo thứ tự. Người dùng nhập `"a"`, tiếp theo `"ab"`, rồi xóa quay lại `"a"`. Phản hồi từ lần `"a"` đầu tiên cuối cùng mới đến.

Hãy giải thích vì sao chỉ dùng phép so sánh `response.query == currentQuery` chưa đủ và đề xuất một cơ chế đảm bảo callback cũ không được cập nhật UI.

### Bài 4 — Chọn giữa Room và WorkManager

Ứng dụng ghi chú cho phép tìm kiếm tức thời trên dữ liệu Room, đồng thời dùng WorkManager để đồng bộ ghi chú từ máy chủ khi có mạng.

Hãy nêu phần nào cần `flatMapLatest` và phần nào nên được quản lý bằng WorkManager. Giải thích tại sao **không tạo một WorkRequest cho mỗi ký tự gõ**.

### Tự đối chiếu

- **Bài 1:** 0 ms phát `Loading("hoa")`; 350 ms hủy luồng `"hoa"` và phát `Loading("hoan")`; khoảng 750 ms phát `Results("hoan", ...)`. Kết quả `"hoa"` cũ không được phép cập nhật UI sau khi luồng bị hủy.
- **Bài 2:** Truy vấn cũ chỉ bị hủy khi giá trị mới đi qua debounce. Đặt `flatMapLatest` ngay sau luồng raw query và gọi `delay(500)` **bên trong** luồng con, sau khi phát Loading.
- **Bài 3:** Hai lượt tìm kiếm khác nhau có cùng chuỗi `"a"`; cần một **request generation** tăng ngay mỗi khi input đổi, hoặc cấu trúc hủy Flow đúng và không để callback tự ghi state từ bên ngoài.
- **Bài 4:** Dùng `flatMapLatest` cho **truy vấn tìm kiếm đang hiển thị** hoặc Flow quan sát Room theo từ khóa. WorkManager phù hợp với **đồng bộ có thể trì hoãn, cần chạy lại và lưu lịch qua vòng đời tiến trình**. Tạo WorkRequest theo từng ký tự gây công việc nền thừa, không đáp ứng nhu cầu phản hồi tức thời.

## 14. Ghi nhớ

Khi người dùng thay từ khóa, **truy vấn cũ mất quyền cập nhật kết quả trên màn hình**. `debounce` giúp hạn chế số yêu cầu nhưng không tự bảo đảm điều đó. `flatMapLatest` và `collectLatest` diễn đạt rõ quy tắc **ưu tiên đầu vào mới nhất**; đặt cơ chế hủy ngay sau đầu vào gốc nếu cần loại kết quả lỗi thời ngay cả trong khoảng chờ gõ.

Đối với ứng dụng Android dùng **Compose, ViewModel, Kotlin Flow và Room**, nên có một luồng trạng thái nhất quán với từ khóa hiện tại, xử lý loading/error theo từng truy vấn và kiểm thử trường hợp phản hồi về ngược thứ tự. Khi tích hợp API không hỗ trợ hủy, cần bảo vệ thêm bằng **request generation**. Còn những công việc nền như đồng bộ dữ liệu bằng **WorkManager** phải được xử lý theo chính sách retry và lưu trữ bền vững riêng, thay vì gắn trực tiếp vào mỗi phím người dùng nhập.
