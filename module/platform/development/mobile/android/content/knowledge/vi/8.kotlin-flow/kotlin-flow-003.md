# Dùng debounce và distinctUntilChanged cho ô tìm kiếm

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, mỗi ký tự người dùng nhập vào ô tìm kiếm có thể khiến trạng thái giao diện thay đổi. Nếu cứ thay đổi một ký tự là gọi API hoặc truy vấn lại cơ sở dữ liệu, ứng dụng dễ tạo nhiều công việc thừa: mạng bị gọi liên tục, kết quả cũ có thể xuất hiện sau kết quả mới và giao diện nhấp nháy khi người dùng đang gõ.

Kotlin **Flow** cung cấp hai toán tử hữu ích để giải quyết phần đầu của bài toán:

- `debounce`: chỉ chuyển tiếp một giá trị khi nguồn phát đã **không phát giá trị mới trong một khoảng thời gian**.
- `distinctUntilChanged`: bỏ qua giá trị mới nếu nó **bằng giá trị vừa được chuyển tiếp trước đó**.

Bài học này thuộc chương **Flow** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Bạn sẽ kết hợp hai toán tử với `StateFlow` trong ViewModel, ô `OutlinedTextField` của Jetpack Compose và một repository tìm kiếm. Phần mở rộng cho thấy cách áp dụng tương tự với dữ liệu Room ở chế độ ngoại tuyến, đồng thời tránh hiểu nhầm giữa việc giới hạn số lần tìm kiếm và việc hủy tác vụ tìm kiếm cũ.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích khác biệt giữa `debounce` và `distinctUntilChanged` bằng dòng thời gian có mốc mili giây.
2. Chọn đúng vị trí chuẩn hóa chuỗi, lọc giá trị trùng, trì hoãn phát và thực hiện truy vấn.
3. Tạo ô tìm kiếm Compose có phản hồi nhập liệu tức thì nhưng chỉ gửi truy vấn sau khi người dùng tạm dừng.
4. Sử dụng `flatMapLatest` hoặc `collectLatest` hợp lý để hạn chế việc kết quả của truy vấn trước ghi đè kết quả truy vấn sau.
5. Phân biệt `StateFlow`, `SharedFlow`, Flow lạnh và tác động của từng loại tới pipeline tìm kiếm.
6. Hiển thị các trạng thái chưa nhập đủ ký tự, đang tìm kiếm, có kết quả, không có kết quả và lỗi.
7. Thử nghiệm tình huống nhập nhanh, nhập trùng, xóa ô tìm kiếm, mất mạng và mở lại màn hình.

**Điều kiện:** Bạn đã biết Kotlin coroutine, ViewModel, `Flow` cơ bản và tạo một màn hình Compose. Ví dụ viết theo kiểu Gradle Kotlin DSL, không phụ thuộc vào một phiên bản cố định của thư viện; dự án cần các dependency AndroidX Lifecycle Compose, ViewModel và Kotlin Coroutines phù hợp.

## 2. Ô tìm kiếm tạo ra những sự kiện nào?

Giả sử người dùng định tìm từ **“kotlin”**. Ô nhập có thể phát các giá trị liên tiếp:

```text
"k" → "ko" → "kot" → "kotl" → "kotli" → "kotlin"
```

Đây là **sự kiện nhập liệu**, không nhất thiết là **sáu yêu cầu tìm kiếm cần gửi**. Trong một ứng dụng có API máy chủ, gửi sáu request liên tục có thể lãng phí băng thông và tài nguyên server. Với Room, gửi nhiều truy vấn không cần thiết cũng tạo thêm công việc dù dữ liệu nằm trên thiết bị.

Một luồng xử lý hợp lý:

```mermaid
flowchart TD
    A["Người dùng gõ trong Compose"] --> B["ViewModel: MutableStateFlow<String>"]
    B --> C["Chuẩn hóa query: trim"]
    C --> D["distinctUntilChanged"]
    D --> E["debounce 350 ms"]
    E --> F{"Đủ độ dài?"}
    F -- Không --> G["Hiển thị gợi ý"]
    F -- Có --> H["flatMapLatest: tìm kiếm"]
    H --> I["Repository: API hoặc Room"]
    I --> J["StateFlow kết quả cho Compose"]
```

**Điểm quan trọng:** Ô nhập vẫn phải hiển thị ký tự mới **ngay khi người dùng gõ**. Chỉ **luồng gây ra thao tác tìm kiếm** mới cần debounce. Không đặt trì hoãn vào `onValueChange` theo cách làm cho văn bản cập nhật chậm.

## 3. Hiểu chính xác `debounce`

Toán tử `debounce(timeoutMillis)` theo dõi các giá trị đầu vào. Nếu có một giá trị mới trước khi hết khoảng chờ, giá trị đang chờ sẽ bị thay thế. Khi không có giá trị mới trong đủ thời gian chờ, giá trị gần nhất được phát xuống bước tiếp theo.

Ví dụ với `debounce(350L)`:

| Thời điểm | Người dùng nhập | Diễn giải |
| ---: | --- | --- |
| 0 ms | `"k"` | Bắt đầu chờ 350 ms. |
| 100 ms | `"ko"` | Thay thế `"k"`; bắt đầu chờ lại. |
| 240 ms | `"kot"` | Thay thế `"ko"`; bắt đầu chờ lại. |
| 590 ms | Không nhập thêm | Đủ 350 ms sau sự kiện ở 240 ms; phát `"kot"`. |
| 900 ms | `"kotl"` | Bắt đầu khoảng chờ mới. |
| 1.250 ms | Không nhập thêm | Phát `"kotl"`. |

Với dòng sự kiện **tiếp tục hoạt động** như `StateFlow`, `debounce` không phát các giá trị trung gian liên tục bị thay thế trong khoảng chờ. Tuy nhiên, một **Flow hữu hạn kết thúc** có thể phát giá trị cuối khi hoàn thành mà không chờ hết timeout; điều này cần nhớ khi viết ví dụ `flowOf(...)` trong bài kiểm thử.

`debounce` không phải là cơ chế “mỗi 350 ms gửi một request”. Nếu người dùng tiếp tục gõ nhanh hơn khoảng chờ, truy vấn có thể tiếp tục bị hoãn. Đây là hành vi phù hợp khi ta cần chờ người dùng tạm dừng.

### 3.1. Chọn khoảng chờ bao nhiêu?

Không có số mili giây duy nhất phù hợp mọi ứng dụng:

| Khoảng chờ | Tác động thường gặp | Cần cân nhắc |
| --- | --- | --- |
| 150–250 ms | Kết quả xuất hiện sớm khi ngừng gõ. | Có thể vẫn phát nhiều truy vấn khi người dùng gõ chậm. |
| 300–400 ms | Mốc khởi đầu thực hành hợp lý cho tìm kiếm văn bản thông thường. | Cần thử trên thiết bị và mạng thật. |
| 500–700 ms | Giảm khả năng gửi request liên tục khi người dùng ngập ngừng. | Người dùng có thể thấy ứng dụng phản hồi chậm. |

Trong bài dùng **350 ms** chỉ để minh họa. Với tìm kiếm cục bộ rất nhẹ, debounce có thể ngắn hơn hoặc không cần. Với API tốn tài nguyên, ngoài debounce còn cần chính sách từ server, phân trang, cache và giới hạn tốc độ thích hợp.

## 4. Hiểu chính xác `distinctUntilChanged`

Toán tử `distinctUntilChanged` chỉ phát giá trị nếu nó **khác với giá trị gần nhất đã được phát xuống**.

Ví dụ:

```text
Đầu vào:  "java", "java", "kotlin", "kotlin", "java"
Đầu ra:  "java",         "kotlin",           "java"
```

Giá trị `"java"` cuối **vẫn được phát** vì nó khác `"kotlin"` đứng ngay trước. `distinctUntilChanged` không lưu danh sách tất cả truy vấn từng gặp và **không phải cache** kết quả tìm kiếm.

Với `String`, so sánh mặc định dựa trên sự bằng nhau của chuỗi:

- `"kotlin"` khác `"Kotlin"`.
- `"kotlin"` khác `"kotlin "`.
- `"kotlin"` bằng chính `"kotlin"` khi được đưa vào nhiều lần.

Nếu yêu cầu sản phẩm coi hai chuỗi có thêm khoảng trắng đầu/cuối là tương đương, hãy **chuẩn hóa trước khi so sánh**:

```kotlin
val searchTerms: Flow<String> = rawQuery
    .map { it.trim() }
    .distinctUntilChanged()
```

Bây giờ `" kotlin "` và `"kotlin"` cùng trở thành `"kotlin"` trước khi đi qua toán tử distinct.

**Không tùy tiện chuyển hết sang chữ thường** nếu hệ thống tìm kiếm có quy định khác về phân biệt chữ hoa/chữ thường hoặc tiếng Việt. Chọn chính sách chuẩn hóa theo repository/server thực tế; ví dụ trong bài chỉ dùng `trim()`.

### 4.1. Một lưu ý quan trọng với `StateFlow`

`MutableStateFlow` vốn có cơ chế gộp các cập nhật **bằng nhau theo `equals`**. Gán hai lần cùng một `String` thường không khiến collector của `StateFlow` nhận hai sự kiện riêng biệt. Vì thế:

```kotlin
val rawQuery = MutableStateFlow("")

// Không cần gọi distinctUntilChanged() trực tiếp trên rawQuery:
// StateFlow vốn đã gộp các giá trị bằng nhau theo equals.
```

Với các phiên bản coroutine hỗ trợ cơ chế tối ưu/fusion này, gọi `distinctUntilChanged()` trực tiếp lên `StateFlow` không làm thay đổi hành vi vốn đã gộp các giá trị bằng nhau.

Nhưng **sau khi `map { it.trim() }`**, bạn có một Flow biến đổi, có thể tạo **cùng một chuỗi chuẩn hóa từ hai đầu vào khác nhau**; khi đó `distinctUntilChanged` vẫn hữu ích:

```text
Raw StateFlow:     "kotlin" → "kotlin " → "kotlin  " → "room"
Sau trim():       "kotlin" → "kotlin"  → "kotlin"   → "room"
Sau distinct:     "kotlin"                            → "room"
```

Không nên tuyên bố rằng cứ thêm `distinctUntilChanged` là mọi pipeline `StateFlow` sẽ nhanh hơn. Hiệu quả phụ thuộc vị trí toán tử và việc có chuẩn hóa/biến đổi dữ liệu hay không.

## 5. Kết hợp hai toán tử và hiểu thứ tự

Trong bài này, dùng pipeline:

```kotlin
val normalizedTerms = rawQuery
    .map { it.trim() }
    .distinctUntilChanged()
    .debounce(350L)
```

Thứ tự được chọn vì:

1. `map { it.trim() }` tạo dạng truy vấn thực sự sẽ dùng.
2. `distinctUntilChanged()` bỏ các thay đổi chỉ tạo ra cùng một truy vấn chuẩn hóa.
3. `debounce(350L)` chờ **truy vấn có ý nghĩa mới nhất** ổn định.
4. Repository chỉ được gọi sau bước kiểm tra chuỗi có đủ điều kiện tìm kiếm.

Nếu bạn đảo thành:

```kotlin
rawQuery
    .map { it.trim() }
    .debounce(350L)
    .distinctUntilChanged()
```

thì các truy vấn cuối cùng giống nhau vẫn có thể bị loại, nhưng **mỗi lần nhập thêm khoảng trắng tạo raw value mới** có thể làm bộ đếm chờ của debounce bắt đầu lại trước khi distinct nhìn thấy chúng. Do đó hai thứ tự **không hoàn toàn đồng nhất về thời điểm phát**.

Để hiểu, giả sử người dùng đã có `"room"`, sau đó nhập một dấu cách nhưng yêu cầu tìm kiếm chuẩn hóa vẫn là `"room"`. Với distinct trước debounce, sự kiện chuẩn hóa trùng có thể bị loại **trước khi làm chậm** truy vấn đang chờ.

### 5.1. Phân biệt với `filter` và `sample`

- `filter` chỉ giữ những giá trị đáp ứng điều kiện, ví dụ `query.length >= 2`. Nếu chỉ lọc bỏ chuỗi rỗng, bạn còn cần một đường phát trạng thái “nhập truy vấn” để **xóa kết quả cũ** khi người dùng xóa hết chữ.
- `sample` phát giá trị gần nhất theo nhịp lấy mẫu; nó không có cùng ý nghĩa “chờ người dùng ngừng nhập”.
- `debounce` không tự loại trùng; `distinctUntilChanged` không chờ thời gian. Chúng bổ sung cho nhau.

## 6. Chuẩn bị ViewModel và repository cho ví dụ

Ta xây dựng màn hình tìm kiếm ghi chú. Trong dự án thực tế, repository có thể đọc Room khi offline hoặc gọi API khi có mạng; để tập trung vào Flow, ví dụ chính dùng một giao diện repository có hàm `suspend` trả về danh sách kết quả.

```kotlin
data class SearchItem(
    val id: String,
    val title: String
)

interface SearchRepository {
    suspend fun search(term: String): List<SearchItem>
}
```

**Trách nhiệm của repository:** Nhận một truy vấn đã chuẩn hóa, thực hiện truy vấn và trả kết quả hoặc ném lỗi thích hợp. Với HTTP, dùng client hỗ trợ coroutine/cancellation và đưa lỗi mạng về tầng gọi. Với Room, ưu tiên DAO suspend hoặc Flow phù hợp.

### 6.1. UI state cần những trường hợp nào?

Ta định nghĩa trạng thái tìm kiếm như sau:

```kotlin
sealed interface SearchUiState {
    object Prompt : SearchUiState

    data class Loading(val term: String) : SearchUiState

    data class Ready(
        val term: String,
        val items: List<SearchItem>
    ) : SearchUiState

    data class Failure(
        val term: String,
        val message: String
    ) : SearchUiState
}
```

- `Prompt`: chưa có truy vấn đủ điều kiện; người dùng cần nhập thêm.
- `Loading`: đang thực hiện tìm kiếm cho một `term`.
- `Ready`: truy vấn trả kết quả thành công, có thể là danh sách rỗng.
- `Failure`: gặp lỗi khi tìm kiếm; thông báo có thể hiển thị cùng truy vấn gây lỗi.

Vì `Ready` và `Loading` mang theo `term`, UI có thể biết kết quả đang thuộc truy vấn nào. Đây là chi tiết quan trọng để tránh hiển thị kết quả cũ khi người dùng đã gõ query mới nhưng debounce chưa hết.

## 7. ViewModel: pipeline tìm kiếm hoàn chỉnh

Trong một ViewModel, giữ **hai luồng trạng thái độc lập về vai trò**:

- `query`: văn bản đang có trong ô nhập; cập nhật ngay.
- `uiState`: trạng thái tìm kiếm của truy vấn đã đi qua pipeline.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class SearchViewModel(
    private val repository: SearchRepository
) : ViewModel() {

    private val _query = MutableStateFlow("")
    val query: StateFlow<String> = _query.asStateFlow()

    fun onQueryChanged(value: String) {
        _query.value = value
    }

    val uiState: StateFlow<SearchUiState> = _query
        .map { it.trim() }
        .distinctUntilChanged()
        .debounce(350L)
        .flatMapLatest { term ->
            if (term.length < 2) {
                flowOf<SearchUiState>(SearchUiState.Prompt)
            } else {
                flow<SearchUiState> {
                    emit(SearchUiState.Loading(term))

                    val items = repository.search(term)
                    emit(SearchUiState.Ready(term, items))
                }.catch { error ->
                    if (error is CancellationException) throw error
                    emit(
                        SearchUiState.Failure(
                            term = term,
                            message = "Không thể tìm kiếm. Hãy thử lại."
                        )
                    )
                }
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = SearchUiState.Prompt
        )
}
```

Đây là mẫu có thể đưa vào dự án Compose/Android có dependency phù hợp sau khi bạn cung cấp implementation `SearchRepository` và cách tạo ViewModel. Mức `@OptIn` phụ thuộc trạng thái API của phiên bản Kotlin Coroutines trong dự án; ví dụ nêu rõ chỗ opt-in để tương thích với các phiên bản vẫn đánh dấu `debounce` và `flatMapLatest` là API cần opt-in.

### 7.1. Giải thích từng bước

| Bước | Code | Tác dụng |
| --- | --- | --- |
| 1 | `MutableStateFlow("")` | Lưu văn bản nhập hiện tại trong ViewModel. |
| 2 | `onQueryChanged(value)` | Cập nhật ô nhập ngay, không đợi debounce. |
| 3 | `map { it.trim() }` | Loại khoảng trắng đầu/cuối cho việc tìm kiếm. |
| 4 | `distinctUntilChanged()` | Chặn truy vấn **đã chuẩn hóa** trùng lần phát gần nhất. |
| 5 | `debounce(350L)` | Chờ người dùng tạm dừng tạo truy vấn có ý nghĩa mới. |
| 6 | `term.length < 2` | Không gọi repository khi chuỗi quá ngắn; phát trạng thái Prompt. |
| 7 | `flatMapLatest` | Khi truy vấn mới đi tới bước này, hủy việc thu thập luồng tìm kiếm trước. |
| 8 | `flow { emit(Loading); search(); emit(Ready) }` | Tạo trạng thái loading và kết quả cho từng truy vấn. |
| 9 | `catch` bên trong nhánh tìm kiếm | Chuyển lỗi của từng lần tìm kiếm thành `Failure` mà vẫn cho phép luồng truy vấn bên ngoài tiếp tục. |
| 10 | `stateIn(viewModelScope, ...)` | Chuyển kết quả thành `StateFlow` cho UI quan sát theo vòng đời. |

**Vì sao `catch` nằm trong nhánh `flatMapLatest`?** Nếu một ngoại lệ của repository đi ra làm kết thúc toàn bộ pipeline và bạn chỉ xử lý tại cuối chuỗi, luồng tìm kiếm lâu dài có thể dừng thu thập. Bắt lỗi trong từng flow truy vấn giúp các lần nhập tiếp theo vẫn tiếp tục hoạt động. Ngoại lệ `CancellationException` được ném lại để giữ đúng cơ chế hủy coroutine.

**Vì sao `flatMapLatest` chưa giải quyết toàn bộ trường hợp kết quả cũ?** Nó hủy luồng cũ **khi truy vấn mới vượt qua `debounce` và được phát tới nó**. Trong khoảng chờ 350 ms, truy vấn trước có thể vừa trả kết quả. UI cần so sánh `term` trên kết quả với văn bản đang gõ nếu không muốn hiện dữ liệu của truy vấn cũ trong khoảng thời gian này.

### 7.2. Cancellation không giống “server đã ngừng làm việc”

`flatMapLatest` hủy việc thu thập/nhánh trước theo cơ chế coroutine. Nếu `repository.search` dùng suspend API hỗ trợ cancellation, tác vụ phía ứng dụng thường được dừng phù hợp. Nhưng:

- Một API đồng bộ blocking không kiểm tra hủy có thể tiếp tục chiếm thread.
- Request HTTP đã gửi có thể đã được máy chủ nhận và xử lý dù phía client hủy chờ kết quả.
- Thư viện tự nuốt `CancellationException` có thể làm sai hành vi hủy.
- Chuyển luồng quá nhanh vẫn có thể tạo nhiều request nếu người dùng nghỉ nhập lâu hơn timeout.

Vì thế, dùng **debounce + distinct** để giảm yêu cầu thừa, **latest/cancellation** để giới hạn công việc cũ trong UI, và chính sách cache/rate limit phù hợp ở repository hoặc server khi cần.

### 7.3. Tại sao `WhileSubscribed(5_000L)`?

Khi màn hình có collector, `stateIn` duy trì pipeline tìm kiếm. Sau khi không còn subscriber, `SharingStarted.WhileSubscribed(5_000L)` cho phép nguồn tiếp tục trong thời gian ngắn rồi ngừng nếu UI không quay lại; khi có subscriber mới, nguồn có thể được bắt đầu lại.

Điều này hữu ích khi màn hình tạm ngừng vì chuyển Activity hoặc điều hướng ngắn. **Không nên coi `stateIn` là lưu bền vững**: ViewModel và StateFlow vẫn thuộc tiến trình. Nếu cần nhớ truy vấn qua process death, có thể dùng `SavedStateHandle` cho trạng thái ngắn phù hợp hoặc lưu bền vững theo yêu cầu sản phẩm.

## 8. Compose: nhập ngay, kết quả theo Flow

Màn hình Compose đọc `query` và `uiState` bằng `collectAsStateWithLifecycle`. Các phần có thể tự chạy trong một dự án Compose với Material 3 và AndroidX Lifecycle Compose thích hợp.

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
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SearchScreen(viewModel: SearchViewModel) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val normalized = query.trim()
    // Bản sao local ổn định để Kotlin smart cast sau kiểm tra is.
    val displayed = uiState

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = query,
            onValueChange = viewModel::onQueryChanged,
            label = { Text("Tìm ghi chú") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        when {
            normalized.length < 2 -> {
                Text("Nhập ít nhất 2 ký tự để tìm kiếm.")
            }

            displayed is SearchUiState.Loading &&
                displayed.term == normalized -> {
                CircularProgressIndicator()
            }

            displayed is SearchUiState.Ready &&
                displayed.term == normalized -> {
                if (displayed.items.isEmpty()) {
                    Text("Không tìm thấy kết quả.")
                } else {
                    LazyColumn {
                        items(
                            items = displayed.items,
                            key = { item -> item.id }
                        ) { item ->
                            Text(
                                text = item.title,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }
            }

            displayed is SearchUiState.Failure &&
                displayed.term == normalized -> {
                Text(displayed.message)
            }

            else -> {
                Text("Đang chờ cập nhật kết quả...")
            }
        }
    }
}
```

**Điểm quyết định** trong code UI là so sánh `uiState.term == normalized`. Ví dụ:

1. Repository vừa trả kết quả của `"room"`.
2. Người dùng thêm chữ thành `"room database"`.
3. Ô nhập cập nhật ngay thành `"room database"`; pipeline còn chờ debounce.
4. UI không hiển thị kết quả `"room"` như thể đó là kết quả của `"room database"`.
5. Khi trạng thái của truy vấn mới xuất hiện, UI hiển thị loading hoặc dữ liệu đúng.

Đối với ứng dụng thực tế, bạn có thể giữ lại danh sách cũ và hiển thị nhãn **“Kết quả trước đó”** trong lúc chờ; nhưng nếu làm vậy, cần phân biệt rõ nội dung đó thuộc query cũ. Không ngầm coi danh sách cũ là kết quả chính xác cho chuỗi mới.

### 8.1. Khi nào hiển thị “không có kết quả”?

Danh sách rỗng trong `Ready(term, emptyList())` thể hiện truy vấn **đã hoàn thành và không tìm được bản ghi**. Trong khi đó, `Prompt` nghĩa là người dùng chưa cung cấp đủ chữ, và `Loading` nghĩa là kết quả chưa về. Ba trạng thái không nên có cùng một thông điệp “Không tìm thấy”.

Nếu gọi API phân trang, kết quả đầu tiên có thể rỗng trong khi các trang sau chưa tải xong; lúc đó mô hình trạng thái cần thêm phân trang và các điều kiện phù hợp.

### 8.2. Tạo ViewModel như thế nào?

Tại điểm gọi `SearchScreen`, bạn cần một `SearchViewModel` được cung cấp bằng ViewModel factory hoặc dependency injection, có `SearchRepository` hợp lệ. Không tạo `SearchViewModel(repository)` trực tiếp bên trong body composable mỗi lần recomposition; nếu làm vậy, state và coroutine scope không thuộc vòng đời ViewModel đúng cách.

Nếu app đang dùng Hilt, có thể inject repository; nếu là dự án nhỏ, dùng `ViewModelProvider.Factory` như các ViewModel có constructor tham số khác. Nội dung bài tập trung vào Flow, nên không ép một framework dependency injection cụ thể.

## 9. Dòng thời gian: điều gì thực sự được tìm kiếm?

Giả sử `debounce(350L)`, điều kiện ít nhất 2 ký tự, input bắt đầu rỗng:

| Thời điểm | Query gõ | Sau `trim` / distinct | Có gọi repository ngay? |
| ---: | --- | --- | --- |
| 0 ms | `"r"` | `"r"` | Không; chưa hết debounce, và quá ngắn. |
| 80 ms | `"ro"` | `"ro"` | Không; đặt lại bộ đếm. |
| 180 ms | `"roo"` | `"roo"` | Không; đặt lại bộ đếm. |
| 250 ms | `"room"` | `"room"` | Không; đặt lại bộ đếm. |
| 600 ms | Không nhập thêm | `"room"` được debounce phát | Có, gọi tìm kiếm `"room"`. |
| 850 ms | `"room "` | Vẫn là `"room"` | Không; distinct bỏ giá trị chuẩn hóa trùng. |
| 1.100 ms | `"room d"` | `"room d"` | Không; đang chờ 350 ms. |
| 1.450 ms | Không nhập thêm | `"room d"` được phát | Có, bắt đầu tìm kiếm mới; nhánh tìm kiếm cũ bị hủy nếu còn hoạt động. |

Đây là lịch mô phỏng **các thời điểm phát từ nguồn và điều kiện chờ**, giả sử không có độ trễ scheduling đáng kể. Kết quả từ repository còn phụ thuộc mạng hoặc thời gian thực thi Room.

Có hai điều không nên suy ra từ bảng:

- **Đếm request:** Nếu repository mất 20 ms thì khi người dùng ngừng gõ lâu giữa các cụm từ, nhiều request khác nhau vẫn có thể hoàn thành. Debounce chỉ giảm yêu cầu từ các thay đổi liên tiếp quá nhanh.
- **Hủy request:** Khi `flatMapLatest` nhận `"room d"` ở 1.450 ms, nó hủy nhánh trước nếu chưa hoàn tất; không thể “thu hồi” câu trả lời đã hiển thị từ trước. UI so khớp term để không hiển thị kết quả không phù hợp với query hiện tại.

## 10. Vì sao cần xử lý query rỗng và ngắn?

Một lỗi phổ biến:

```kotlin
rawQuery
    .map { it.trim() }
    .filter { it.length >= 2 }
    .debounce(350L)
    .collectLatest { repository.search(it) }
```

Lọc chuỗi ngắn có vẻ giúp tiết kiệm request, nhưng khi người dùng gõ `"room"` rồi **xóa hết ô nhập**, sự kiện chuỗi rỗng bị `filter` loại bỏ. Nếu không có cơ chế UI riêng, kết quả tìm kiếm `"room"` có thể vẫn còn hiển thị.

Mẫu ở mục 7 **không lọc bỏ** query ngắn. Nó chuyển query ngắn thành `SearchUiState.Prompt`, giúp giao diện biết lúc nào phải hiển thị trạng thái ban đầu.

Một số sản phẩm lại muốn hiển thị danh sách gợi ý phổ biến khi query rỗng. Trong trường hợp đó, nhánh query rỗng có thể phát `Suggestions` hoặc gọi repository phù hợp. Quyết định là yêu cầu trải nghiệm sản phẩm, không phải quy tắc cố định của Flow.

### 10.1. Cần phản hồi xóa chữ ngay lập tức?

Vì UI đọc `query` trực tiếp, khi người dùng xóa còn dưới 2 ký tự, ví dụ Compose ở mục 8 **hiển thị gợi ý ngay** qua điều kiện `normalized.length < 2`, dù pipeline `uiState` còn đợi debounce để chuyển về `Prompt`. Đây là cách đơn giản tránh kết quả cũ lóe lên trong khoảng chờ.

Nếu ViewModel dùng ở nhiều UI, bạn có thể thiết kế trạng thái hiển thị dẫn xuất từ cả raw query và kết quả để quy tắc đồng nhất ở tầng ViewModel, hoặc dùng một kênh điều khiển cập nhật tức thì cho trạng thái rỗng. Quan trọng là không làm ô nhập bị chậm chỉ vì tìm kiếm cần được trì hoãn.

## 11. `flatMapLatest`, `collectLatest` và `mapLatest`

Hai toán tử đề bài cần là `debounce` và `distinctUntilChanged`, nhưng chúng **không bảo đảm** các thao tác I/O đến sau sẽ tự hủy thao tác cũ. Khi có request bất đồng bộ, một toán tử “latest” thường cần thiết.

| Toán tử | Vai trò | Ví dụ dùng |
| --- | --- | --- |
| `flatMapLatest` | Chuyển mỗi query thành một Flow mới; ngừng thu thập Flow cũ khi query mới tới. | Repository trả về Flow kết quả, hoặc muốn phát Loading rồi Ready/Failure cho một query. |
| `collectLatest` | Collector cuối: hủy xử lý khối collect của giá trị trước khi giá trị mới tới. | Muốn gọi một suspend API cho từng query từ một coroutine. |
| `mapLatest` | Biến đổi bất đồng bộ, hủy phép biến đổi cũ khi giá trị mới tới. | Repository trả về một kết quả; cần biến đổi latest trong pipeline, nếu API có sẵn/phù hợp. |

Ví dụ cách dùng terminal `collectLatest`:

```kotlin
viewModelScope.launch {
    rawQuery
        .map { it.trim() }
        .distinctUntilChanged()
        .debounce(350L)
        .collectLatest { term ->
            if (term.length < 2) {
                // Cập nhật UI về trạng thái gợi ý.
            } else {
                // Gọi suspend search, rồi cập nhật kết quả hiện tại.
                val items = repository.search(term)
                // Cập nhật UI với items.
            }
        }
}
```

Đây là **khung ý tưởng**, không phải implementation độc lập đầy đủ của UI state. Mẫu ở mục 7 dùng `flatMapLatest` vì rõ ràng hơn cho nhiều trạng thái Loading/Ready/Failure.

### 11.1. `debounce` không thay thế cancellation

Nếu người dùng gõ `"kotlin"`, dừng 400 ms khiến API bắt đầu truy vấn, rồi gõ `"kotlin flow"`, truy vấn thứ nhất có thể vẫn đang chạy. `debounce` không biết gì về request đó. Cần một phương án:

- **Cancellation theo truy vấn mới** với coroutine/Flow latest;
- **request sequence/version** và chỉ chấp nhận kết quả ứng với truy vấn mới nhất, nếu API không hỗ trợ hủy đúng cách;
- **trạng thái có khóa query**, giúp UI không đưa kết quả cũ lên như dữ liệu hiện tại.

Đây là ba lớp giải pháp có mục tiêu liên quan nhưng không hoàn toàn thay thế nhau.

### 11.2. Lỗi xử lý exception

Không nuốt `CancellationException` như một lỗi mạng bình thường. Khi Flow bị hủy vì có query mới, cancellation là **cơ chế điều phối**, không phải một thông báo “Không tìm kiếm được” nên hiển thị.

Cũng cần tránh một `catch` chỉ tồn tại ở cuối pipeline rồi làm upstream dừng vĩnh viễn sau lỗi đầu tiên. Với truy vấn liên tục, nên xử lý lỗi **trong nhánh query** hoặc thiết kế retry phù hợp để dòng nhập tiếp theo còn hoạt động.

Nếu muốn nút **Thử lại** ngay khi query không thay đổi, không thể chỉ viết `_query.value = _query.value`: `StateFlow` gộp giá trị giống nhau và `distinctUntilChanged` cũng không phát lại truy vấn đó. Cần một **sự kiện retry riêng** hoặc API refresh được thiết kế chủ động.

## 12. Áp dụng tìm kiếm với Room ở chế độ offline

Ở ứng dụng Android có lưu ghi chú bằng Room, repository có thể cung cấp `Flow<List<NoteEntity>>` để tự phát kết quả mới khi dữ liệu được cập nhật. Khi đó `flatMapLatest` chuyển sang **quan sát Room theo query mới**, không chỉ gọi một suspend API một lần.

Ví dụ DAO đơn giản:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE title LIKE '%' || :term || '%' " +
        "ORDER BY updatedAtMillis DESC"
    )
    fun observeByTitle(term: String): Flow<List<NoteEntity>>
}
```

Ở đây `NoteEntity` giả định đã được khai báo với bảng `notes` và các cột `title`, `updatedAtMillis`. Đoạn DAO minh họa truy vấn; muốn build được bạn cần entity/database/Room KSP phù hợp.

Lưu ý chuyên môn:

- Tham số `:term` được Room bind thay vì nối thẳng vào chuỗi câu lệnh trong Kotlin, tránh lắp ghép SQL từ dữ liệu người dùng.
- Trong SQL `LIKE`, ký tự `%` và `_` có nghĩa wildcard. Nếu bạn muốn tìm kiếm chúng như **ký tự chữ** của người dùng, phải thiết kế cách escape cùng `ESCAPE` nhất quán hoặc chọn FTS/cơ chế khác.
- `LIKE '%term%'` có thể phải quét dữ liệu nhiều hơn với bảng lớn; cần đo hiệu năng, chỉ mục hoặc Full-Text Search theo nhu cầu. Debounce không tự tối ưu hóa câu SQL.

Giả sử repository cung cấp:

```kotlin
interface LocalSearchRepository {
    fun observeSearch(term: String): Flow<List<SearchItem>>
}
```

Bạn có thể xây dựng nhánh tìm kiếm như sau:

```kotlin
.flatMapLatest { term ->
    if (term.length < 2) {
        flowOf<SearchUiState>(SearchUiState.Prompt)
    } else {
        repository.observeSearch(term)
            .map<List<SearchItem>, SearchUiState> { items ->
                SearchUiState.Ready(term, items)
            }
            .onStart {
                emit(SearchUiState.Loading(term))
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(
                    SearchUiState.Failure(
                        term,
                        "Không thể đọc ghi chú trên thiết bị."
                    )
                )
            }
    }
}
```

Đây là **đoạn thay thế riêng cho nhánh `flatMapLatest`** của ví dụ ViewModel, không phải hàm Kotlin độc lập. Khi áp dụng, thêm import `kotlinx.coroutines.flow.onStart` và các import Flow khác đã xuất hiện ở mục 7.

Khác biệt với API mạng:

- **API suspend** trong ví dụ chính: mỗi query có một kết quả rồi hoàn thành.
- **Room Flow**: một query có thể phát nhiều kết quả theo thời gian khi bảng được thay đổi; `flatMapLatest` sẽ chuyển sang quan sát query mới.

Nếu ứng dụng theo kiến trúc **offline-first**, repository có thể phối hợp Room với việc đồng bộ từ máy chủ. WorkManager hỗ trợ đồng bộ khi đủ điều kiện, nhưng không phải nơi đặt debounce cho từng lần người dùng nhập ký tự. Bước debounce thuộc luồng UI/repository thích hợp; thao tác đồng bộ nền cần thiết kế và lịch riêng.

## 13. Thiết kế UI, hiệu năng và quyền riêng tư

### 13.1. Tính đến truy vấn tiếng Việt

Chuỗi người dùng nhập có thể gồm dấu tiếng Việt, khoảng trắng kép hoặc ký tự Unicode nhiều code unit. Mốc tối thiểu `term.length >= 2` trong Kotlin đếm **đơn vị UTF-16**, không nhất thiết tương đương số ký tự người dùng nhìn thấy. Trong bài thực hành, mốc hai đơn vị là quy tắc minh họa. Với ứng dụng đa ngôn ngữ hoặc yêu cầu tìm kiếm phức tạp, cần chọn cách đếm và chuẩn hóa Unicode dựa trên trải nghiệm mong muốn.

Cân nhắc thêm việc không phân biệt hoa/thường hoặc tìm kiếm không dấu **tại tầng search engine/repository**, thay vì áp dụng thuật toán đơn giản làm thay đổi ý nghĩa của truy vấn.

### 13.2. Query có thể được lưu lại không?

`StateFlow` trong ViewModel giữ query khi ViewModel còn sống. Khi Activity được tạo lại do thay đổi cấu hình, ViewModel theo scope có thể tiếp tục tồn tại. Khi tiến trình bị hủy, `ViewModel` biến mất; nếu muốn phục hồi từ khóa tìm kiếm nhỏ, có thể dùng `SavedStateHandle` hoặc trạng thái UI có khả năng khôi phục phù hợp.

**Không nên lưu query nhạy cảm vào log hoặc analytics theo mặc định.** Một số chuỗi tìm kiếm có thể chứa dữ liệu riêng tư. Nếu ghi analytics, cần giới hạn, tổng hợp và bảo vệ dữ liệu theo chính sách sản phẩm.

### 13.3. Tránh đưa công việc nặng lên main thread

- Cập nhật `MutableStateFlow` trong `onValueChange` nên nhanh.
- Xử lý truy vấn SQL hoặc network blocking không chạy trực tiếp trong composable.
- Room `Flow` và các DAO bất đồng bộ phù hợp với tác vụ dữ liệu; HTTP client coroutine cần hỗ trợ cancellation.
- Nếu phải xử lý danh sách lớn trên CPU, sử dụng dispatcher và chiến lược biến đổi phù hợp trong repository.
- UI danh sách dài nên dùng `LazyColumn` và khóa item ổn định để giảm công việc vẽ lại.

Debounce giảm số truy vấn nhưng không sửa được một hàm tìm kiếm chậm, truy vấn SQL không có chỉ mục hoặc server phải quét dữ liệu lớn.

### 13.4. Cache và phân trang

`distinctUntilChanged` chỉ loại **hai truy vấn bằng nhau liên tiếp** sau bước chuẩn hóa; nếu người dùng tìm `"room"`, sau đó `"kotlin"`, rồi `"room"` lần nữa, truy vấn `"room"` cuối vẫn có thể đến repository. Nếu cần tái sử dụng kết quả, phải có **cache** với khóa truy vấn, tuổi dữ liệu, chính sách làm mới và phạm vi tài khoản phù hợp.

Với nhiều kết quả, cân nhắc Paging 3 để tải theo trang và hạn chế chi phí danh sách lớn. Bài này tập trung vào việc tạo luồng query đúng; phân trang là phần mở rộng của tầng repository/UI.

## 14. Kiểm thử hành vi của pipeline

Đừng chỉ quan sát “gõ nhanh có vẻ đỡ lag”. Hãy xác định các ca có thể so sánh với kỳ vọng.

| Ca | Dòng nhập | Điều cần xác minh |
| --- | --- | --- |
| T1 — Nhập nhanh | `"k" → "ko" → "kot" → "kotlin"`, mỗi lần cách nhau 50–100 ms | Chỉ truy vấn cuối đủ điều kiện được gửi sau khoảng im lặng 350 ms. |
| T2 — Trùng nội dung | `"room" → "room"` hoặc các giá trị chuẩn hóa giống nhau | Không gửi thêm request chỉ vì giá trị lặp. |
| T3 — Khác raw, giống chuẩn hóa | `"room" → "room " → " room "` | Kết quả normalize giống nhau và được distinct loại trùng; không reset debounce vô ích. |
| T4 — Xóa hết | `"compose" → ""` | UI trở về gợi ý, không hiển thị kết quả cũ như thể chúng ứng với chuỗi rỗng. |
| T5 — Request cũ chậm | Bắt đầu tìm `"room"`, rồi chuyển sang `"compose"` | Kết quả cũ không đè lên kết quả mới; xử lý cancellation phù hợp. |
| T6 — Lỗi mạng | API báo lỗi với một truy vấn | UI báo lỗi cho query hiện hành; nhập query mới vẫn tìm được. |
| T7 — Không có kết quả | Query hợp lệ trả danh sách rỗng | Hiện “Không tìm thấy”, khác với Prompt/Loading/Failure. |
| T8 — Xoay màn hình | Đang nhập và xoay | Chữ không bị mất khi ViewModel theo scope được giữ; pipeline và subscriber theo lifecycle hoạt động hợp lý. |
| T9 — Ngoại tuyến/Room | Ngắt mạng, tìm dữ liệu Room | Có thể tìm dữ liệu đã lưu cục bộ nếu repository hỗ trợ offline. |
| T10 — Query sau query | `"room" → "kotlin" → "room"`, đều có khoảng nghỉ đủ dài | Lần `"room"` cuối vẫn có thể tìm kiếm; distinct không phải cache toàn lịch sử. |

### 14.1. Dùng nhật ký repository để đo request

Bạn có thể tạo repository giả có bộ đếm lời gọi, ví dụ:

```kotlin
import kotlinx.coroutines.delay

class FakeSearchRepository : SearchRepository {
    val requestedTerms = mutableListOf<String>()

    override suspend fun search(term: String): List<SearchItem> {
        requestedTerms += term
        delay(200L) // Giả lập API có thể bị hủy qua coroutine.
        return listOf(
            SearchItem(id = term, title = "Kết quả cho: $term")
        )
    }
}
```

**Đây là fake phục vụ kiểm thử đơn giản**, không phải repository thread-safe cho app đa luồng thực. Khi viết kiểm thử tự động, cần kiểm soát coroutine dispatcher và scheduler để tránh phụ thuộc thời gian thực.

Bạn có thể theo dõi `requestedTerms` và so sánh với bảng T1–T10. Nếu không muốn lộ query trong môi trường production, chỉ ghi số lần request hoặc các thông tin đã làm sạch trong log test.

### 14.2. Kiểm thử với thời gian ảo

Với `kotlinx-coroutines-test`, có thể dùng `runTest` và các hàm điều khiển scheduler như `advanceTimeBy`, `runCurrent`, `advanceUntilIdle` để kiểm tra mốc debounce một cách xác định.

Ví dụ **ý tưởng về timeline**, giả sử collector đã được khởi động và đang hoạt động:

```text
t =   0 ms   nhập "r"
t = 100 ms   nhập "ro"
t = 200 ms   nhập "room"
t = 549 ms   chưa nên gọi repository cho "room"
t = 550 ms   đủ 350 ms từ lần nhập cuối, query "room" có thể được phát
```

Khi cài đặt test thật, cần xét scheduler chạy các tác vụ tại mốc thời gian, start policy của `stateIn` và cách collector được giữ sống. Nếu dùng `WhileSubscribed`, phải có một collector trong test để pipeline được kích hoạt. Nếu dùng `MutableSharedFlow(replay = 0)`, cần bảo đảm collector đã subscribe trước khi phát sự kiện, nếu không event có thể bị bỏ lỡ.

Để kiểm tra cancellation, fake repository có thể dùng `delay` để mô phỏng tác vụ suspend; khi query mới đến sau debounce, xem công việc cũ có bị hủy và không phát `Ready` cũ hay không.

### 14.3. Đo trên thiết bị

Ngoài unit test, chạy trên Android Emulator và ít nhất một thiết bị thật khi có điều kiện:

1. Gõ bằng bàn phím phần mềm và gõ nhanh từ dài.
2. Dán nguyên một cụm từ rồi xóa toàn bộ.
3. Chuyển dọc/ngang và chuyển ứng dụng ra nền.
4. Mô phỏng mạng chậm và mất kết nối nếu dùng API.
5. Quan sát Logcat/Network Inspector hoặc instrumentation phù hợp để đếm request.
6. Kiểm tra tương tác với bàn phím, khả năng đọc thông báo loading/lỗi và danh sách khi phông chữ lớn.

Không cần áp dụng WorkManager để thực hiện từng request tìm kiếm tức thời; WorkManager dành cho các công việc nền có yêu cầu bền vững và điều kiện chạy khác với tương tác đang diễn ra trên màn hình.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Một ký tự gọi API ngay | Gọi repository trực tiếp trong `onValueChange`. | Đưa query qua pipeline Flow trong ViewModel, debounce trước khi tìm. |
| Ô nhập phản hồi chậm | Đặt `delay` trong callback cập nhật văn bản hoặc trì hoãn state input. | Cho ô nhập nhận state ngay; chỉ debounce thao tác tìm. |
| Hai chuỗi `"room"` và `"room "` đều tìm | Chưa chuẩn hóa hoặc distinct đặt trước khi chuẩn hóa. | `map { it.trim() }` rồi `distinctUntilChanged`. |
| Thêm distinct nhưng không thấy khác biệt | Gọi trực tiếp trên `StateFlow` vốn đã gộp giá trị bằng nhau. | Kiểm tra chuẩn hóa và vị trí distinct trong pipeline. |
| Xóa ô tìm kiếm nhưng vẫn còn kết quả cũ | Dùng `filter` loại chuỗi rỗng mà không phát trạng thái reset. | Phát Prompt/Suggestions cho query ngắn; UI kiểm tra query hiện tại. |
| Kết quả query cũ hiện lên | Chỉ debounce; repository cũ vẫn đang chạy hoặc UI không phân biệt term. | Dùng latest/cancellation, gắn term với state, so khớp query khi hiển thị. |
| Sau một lỗi mạng, nhập tiếp không tìm được | Ngoại lệ kết thúc toàn bộ luồng upstream. | Bắt lỗi trong mỗi nhánh tìm kiếm; không nuốt cancellation. |
| Nhấn “Thử lại” nhưng không có request | Gán cùng giá trị cho `StateFlow` và chờ nó phát lại. | Dùng trigger retry riêng, không chỉ gán lại cùng query. |
| Room tìm kiếm chậm dù đã debounce | SQL quét bảng lớn hoặc thiếu chiến lược chỉ mục/FTS. | Đo truy vấn, tối ưu repository/Room và phân trang. |
| Khi trở lại màn hình có thêm lần tìm kiếm | `WhileSubscribed` dừng rồi khởi động lại upstream; repository không cache. | Xác định hành vi mong muốn, chọn sharing/cache phù hợp, không xem distinct là cache. |

### 15.1. Chẩn đoán theo thứ tự

Khi thấy quá nhiều request hoặc kết quả sai, lần lượt kiểm tra:

1. `onValueChange` có cập nhật `_query.value` một lần cho mỗi lần nhập, **không** trực tiếp gọi API?
2. Pipeline đã normalize query theo ý định tìm kiếm trước distinct chưa?
3. `debounce` thực sự nằm **trước** thao tác I/O không?
4. Query rỗng/ngắn có đưa UI về trạng thái rõ ràng?
5. Repository có dùng suspend/Flow có thể bị hủy, hay đang blocking?
6. UI có so sánh term của kết quả với query đang nhập?
7. Lỗi có được xử lý bên trong từng lượt tìm kiếm để các lượt sau hoạt động?
8. Nếu dùng Room, vấn đề có nằm ở câu SQL hoặc thiết kế chỉ mục thay vì số lần phát Flow?

Đừng tăng timeout lên một giá trị rất lớn để che lỗi request không được hủy hay lỗi hiển thị kết quả cũ. Timeout và cancellation giải quyết những vấn đề khác nhau.

## 16. Bài thực hành tự làm

**Tình huống:** Bạn đang phát triển ứng dụng Android ghi chú bằng Kotlin/Compose. Người dùng cần tìm ghi chú theo tiêu đề. Dữ liệu có thể đến từ Room khi ngoại tuyến hoặc API khi trực tuyến. Tìm kiếm chỉ kích hoạt khi query có ít nhất hai ký tự sau khi `trim`; người dùng mong ô nhập hiển thị chữ ngay.

### 16.1. Nhiệm vụ

1. Tạo `SearchItem` và `SearchRepository` hoặc triển khai repository fake.
2. Dùng `MutableStateFlow<String>` trong `SearchViewModel` cho text input.
3. Cài pipeline `map { it.trim() } → distinctUntilChanged() → debounce(350L)`.
4. Với query dưới hai ký tự, trả trạng thái Prompt. Với query hợp lệ, gọi repository qua `flatMapLatest` và phát Loading/Ready/Failure.
5. Trong Compose, dùng `OutlinedTextField` gắn với query; không trì hoãn `onValueChange`.
6. Hiển thị kết quả chỉ khi `term` trong state khớp query chuẩn hóa đang gõ.
7. Chạy ít nhất các ca T1, T3, T4, T5 và T6 ở mục 14; ghi số request, mốc thời gian và UI quan sát.
8. Thử kết nối nguồn dữ liệu Room `Flow` thay cho suspend API; giải thích vì sao một query có thể phát kết quả nhiều lần khi database thay đổi.

### 16.2. Mẫu ghi kết quả

| Ca | Raw query cuối | Query dùng để tìm | Số request thực tế | Trạng thái UI | PASS/FAIL |
| --- | --- | --- | --- | --- | --- |
| Gõ `"r" → "ro" → "room"` nhanh | [Điền] | [Điền] | [Đếm] | [Quan sát] | [Kết luận] |
| Thêm khoảng trắng quanh `"room"` | [Điền] | [Điền] | [Đếm] | [Quan sát] | [Kết luận] |
| Xóa hết ô nhập | [Điền] | [Điền] | [Đếm] | [Quan sát] | [Kết luận] |
| Truy vấn chậm rồi thay query | [Điền] | [Điền] | [Đếm] | [Quan sát] | [Kết luận] |
| Mạng trả lỗi rồi nhập lại từ khác | [Điền] | [Điền] | [Đếm] | [Quan sát] | [Kết luận] |

**Tiêu chí hoàn thành:** Text input phản hồi ngay; các giá trị chuẩn hóa trùng không tạo truy vấn thừa; debounce giảm request khi gõ nhanh; không để kết quả truy vấn cũ giả làm kết quả mới; query ngắn hiển thị gợi ý; lỗi một request không làm hỏng toàn bộ luồng tìm kiếm.

### 16.3. Câu hỏi tự kiểm tra

1. `debounce(350)` có nghĩa là cứ đúng 350 ms sẽ gọi API một lần không?
2. `distinctUntilChanged` có nhớ mọi từ khóa từng tìm và luôn bỏ qua nếu gặp lại không?
3. Vì sao `map { it.trim() }` nên nằm trước `distinctUntilChanged` trong tình huống người dùng nhập thêm khoảng trắng?
4. Nếu `StateFlow` đã gộp giá trị giống nhau, distinct còn có giá trị trong pipeline này ở đâu?
5. Vì sao chỉ có debounce không đủ để ngăn hiển thị kết quả cũ?
6. Nếu xóa query về rỗng, `filter { it.isNotBlank() }` có thể tạo vấn đề UX gì?
7. Vì sao một lần `catch` đặt sai vị trí có thể khiến mọi lượt tìm kiếm sau đều dừng?
8. Với Room `Flow`, điều gì xảy ra nếu database thay đổi nhưng người dùng không nhập từ khóa mới?
9. Nếu muốn người dùng bấm “Thử lại” với cùng query, tại sao không nên chỉ gán lại `_query.value` bằng chính nó?

### 16.4. Gợi ý tự đối chiếu

1. Không. Debounce chờ khoảng **im lặng** sau giá trị gần nhất.
2. Không. Distinct chỉ so với giá trị được phát gần nhất.
3. Vì nhiều raw query khác nhau có thể đại diện cùng query sau chuẩn hóa.
4. Sau các phép biến đổi như `trim`, có thể sinh ra nhiều giá trị đầu ra bằng nhau từ raw values khác nhau.
5. Request cũ vẫn có thể còn hoạt động; khi query mới chưa vượt debounce, kết quả trước có thể trả về. Cần latest/cancellation và/hoặc so khớp query.
6. Không phát trạng thái để UI dọn kết quả cũ khi query bị xóa.
7. Nếu lỗi làm outer flow kết thúc, collector không tiếp tục nhận query mới. Nên bắt lỗi ở từng nhánh tìm kiếm.
8. Room Flow có thể phát lại danh sách tương ứng với query hiện hành khi dữ liệu liên quan bị invalidated và truy vấn được chạy lại.
9. StateFlow gộp cập nhật bằng nhau; cần event retry riêng để chủ động yêu cầu lại.

## 17. Ghi nhớ

- **`debounce` kiểm soát thời điểm phát**, còn **`distinctUntilChanged` kiểm soát giá trị trùng liền kề**. Không toán tử nào tự thay thế việc hủy request cũ.
- Ô nhập trong Compose phải **cập nhật tức thời**; debounce được áp dụng trên Flow dùng để tìm kiếm.
- **Chuẩn hóa trước rồi distinct** giúp loại những thay đổi bề mặt như khoảng trắng.
- `StateFlow` đã gộp giá trị bằng nhau, nhưng distinct sau phép biến đổi vẫn có thể quan trọng.
- Với I/O, dùng `flatMapLatest`/`collectLatest` phù hợp, xử lý cancellation đúng và gắn query với UI state để tránh kết quả cũ.
- Query rỗng/ngắn cần một trạng thái UI rõ ràng; tránh chỉ `filter` rồi giữ nguyên danh sách cũ.
- Repository đọc Room, gọi API hoặc phối hợp offline-first có thể dùng cùng mô hình query; đo hiệu năng và tối ưu nguồn dữ liệu riêng.

### Tài liệu tham khảo chính thức

- [Kotlin Coroutines — Flow](https://kotlinlang.org/docs/flow.html).
- [Kotlinx Coroutines API — debounce](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/debounce.html).
- [Kotlinx Coroutines API — distinctUntilChanged](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/distinct-until-changed.html).
- [Kotlinx Coroutines API — flatMapLatest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html).
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow).
- [Android Developers — Collect flows in a lifecycle-aware manner](https://developer.android.com/topic/libraries/architecture/coroutines).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
