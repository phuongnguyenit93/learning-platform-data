# Hủy tải tìm kiếm cũ và kiểm tra mã truy vấn trước khi nhận kết quả

> **Học phần:** Kết nối mạng  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; quản lý màn hình qua ViewModel và Flow/StateFlow, lưu ghi chú bằng Room, hỗ trợ offline, đồng bộ thay đổi bền vững với WorkManager. Bài tập trung vào **tìm kiếm bất đồng bộ an toàn khi người dùng nhập nhanh**: hủy công việc của truy vấn cũ và kiểm tra mã yêu cầu trước khi cho kết quả đi vào UI.

## 1. Lỗi dễ gặp: kết quả của từ khóa cũ ghi đè từ khóa mới

Một màn hình ghi chú có ô “Tìm ghi chú”. Người dùng nhập liên tiếp:

1. `k` → Android gửi request tìm “k”.
2. `ko` → Android gửi request tìm “ko”.
3. `kotlin` → Android gửi request tìm “kotlin”.

Mạng không bảo đảm request được trả về theo thứ tự gửi. Ví dụ:

| Thời điểm | Hành động | Kết quả |
|---|---|---|
| `t=0 ms` | Gửi truy vấn `k` (ID 1). | Server bắt đầu xử lý. |
| `t=80 ms` | Gửi `ko` (ID 2). | Request thứ hai đi qua mạng. |
| `t=160 ms` | Gửi `kotlin` (ID 3). | Request thứ ba đi qua mạng. |
| `t=280 ms` | Server trả `kotlin`. | UI hiển thị ghi chú Kotlin — đúng. |
| `t=700 ms` | Server mới trả `k`. | Nếu cập nhật không kiểm tra, UI bị thay bằng kết quả **không còn phù hợp**. |

Hiện tượng này thường được gọi là **stale response** hoặc **out-of-order response**. Đây là lỗi điều phối bất đồng bộ, không phải lỗi của thuật toán tìm kiếm.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as ViewModel
    participant API as Server
    participant UI as Compose
    U->>VM: QueryChanged("k") ID=1
    VM->>API: GET q=k
    U->>VM: QueryChanged("kotlin") ID=2
    VM--xAPI: Hủy request ID=1 nếu có thể
    VM->>API: GET q=kotlin
    API-->>VM: Kết quả ID=2
    VM->>VM: ID=2 vẫn là request hiện hành?
    VM-->>UI: Hiển thị kết quả kotlin
    Note over VM,UI: Phản hồi ID=1 đến muộn không được cập nhật UI
```

**Mục tiêu:** bất kể server trả theo thứ tự nào, màn hình chỉ nhận kết quả thuộc về **ý định tìm kiếm mới nhất**.

Sau bài, bạn sẽ biết cách dùng `collectLatest` / `flatMapLatest`, `delay` hoặc `debounce`, `CancellationException`, một **request ID** tăng dần và bước **kiểm tra ID ngay trước khi công bố kết quả**. Bạn cũng sẽ kiểm thử race condition bằng `kotlinx-coroutines-test`.

## 2. Hai lớp bảo vệ: hủy cũ và chặn kết quả đến muộn

Chỉ làm một trong hai việc đôi khi chưa đủ.

**Lớp 1 — Hủy công việc cũ (cancellation):**

- Khi người dùng nhập truy vấn mới, ViewModel hủy coroutine/request cho truy vấn trước.
- Retrofit với API `suspend` và OkHttp thường phối hợp với coroutine cancellation, giúp ngừng request đang chạy khi có thể.
- Điều này tiết kiệm băng thông và công việc không còn cần thiết.

**Lớp 2 — Kiểm tra danh tính truy vấn (request identity):**

- Mỗi lần thay đổi ý định tìm kiếm được gán một `requestId` tăng dần.
- Khi một kết quả định cập nhật state, chỉ chấp nhận nếu `requestId` của kết quả **bằng** ID hiện hành.
- Nếu nguồn callback cũ không hỗ trợ hủy hoặc phản hồi đã đến trước khi cancellation hoàn tất, bước kiểm tra vẫn giúp **không ghi đè UI bằng kết quả cũ**.

```text
Truy vấn mới
    |
    +--> tăng requestId, xóa/đánh dấu kết quả UI cũ
    |
    +--> hủy collector/coroutine của request trước
    |
    +--> sau debounce -> gửi request mạng
                              |
                              v
                         nhận response
                              |
                 result.id == current.id ?
                         /          \
                       Đúng          Sai
                        |             |
                    hiện kết quả     bỏ qua
```

**Hủy là nỗ lực dừng công việc; kiểm tra ID là quy tắc chấp nhận kết quả.** Một hệ thống đáng tin nên áp dụng cả hai, nhất là khi có API bên thứ ba, callback, cache hoặc nhiều tầng bất đồng bộ.

## 3. Phân biệt text đang nhập, từ khóa dùng để tìm và mã yêu cầu

Có ba loại dữ liệu khác nhau:

| Thông tin | Ví dụ | Công dụng |
|---|---|---|
| `rawText` | `" Kotlin "` | Giữ nguyên điều người dùng đang gõ trong `TextField`. |
| `queryKey` | `"Kotlin"` | Từ khóa đã chuẩn hóa để gửi server; có thể kèm filter/sort. |
| `requestId` | `17L` | Mã **thế hệ yêu cầu** trong màn hình hiện tại, dùng phát hiện kết quả lỗi thời. |

`requestId` **không phải** ID ghi chú từ Room hay ID công việc WorkManager. Nó chỉ xác định **ý định truy vấn nào đang được thực hiện** trong phạm vi ViewModel.

Hai request có cùng `queryKey` vẫn có thể khác `requestId`:

- Người dùng tìm “Kotlin”, sau đó sửa thành “Kot”, rồi lại “Kotlin”.
- Người dùng nhấn nút **Thử lại** sau một lỗi mạng.
- Bộ lọc hoặc kiểu sắp xếp đổi trong khi chuỗi hiển thị vẫn giống nhau.

Không thể chỉ so sánh `queryKey` và kết luận response mới nhất vì **hai lần yêu cầu cùng từ khóa có thể có kết quả khác nhau**. Với một màn hình đang chạy, ID tăng dần giải quyết danh tính theo thứ tự thao tác.

### Mã truy vấn và phạm vi sử dụng

Một `Long` tăng dần từ `0` đủ cho ví dụ trong vòng đời một ViewModel. Khi ViewModel được tạo mới sau process death, số đếm có thể khởi tạo lại vì toàn bộ request/coroutine cũ của tiến trình trước đã mất. Không cần lưu bộ đếm này lên server hoặc vào Room. Nếu ứng dụng có **nhiều ViewModel hoặc nhiều nguồn độc lập**, token phải bao gồm scope/owner phù hợp, hoặc mỗi nơi quản lý số đếm riêng.

## 4. Anti-pattern: mỗi lần gõ lại launch một coroutine không điều phối

Ví dụ dễ viết nhưng sai:

```kotlin
class WrongSearchViewModel(
    private val repository: SearchRepository
) : ViewModel() {
    val results = MutableStateFlow<List<SearchHit>>(emptyList())

    fun search(query: String) {
        viewModelScope.launch {
            val response = repository.searchRemote(query)
            results.value = response // Response cũ có thể đến sau.
        }
    }
}
```

Nếu `search("k")` và `search("kotlin")` chạy gần nhau, có **hai coroutine độc lập**. Dù Kotlin đảm bảo việc gán `MutableStateFlow.value` là an toàn ở mức biến, nó không đảm bảo logic “phản hồi mới nhất thắng”. Kết quả trả về muộn nhất **chưa chắc** thuộc truy vấn mới nhất.

Đừng sửa bằng cách:

- Gọi HTTP trực tiếp trong thân `@Composable`: recomposition có thể tạo request ngoài ý muốn.
- Chỉ thêm `debounce` nhưng vẫn cho request cũ viết state khi server trả muộn.
- Chỉ check `if (query == textFieldValue)`: có thể gặp chuỗi A → B → A và nhận sai thế hệ A.
- Xóa danh sách rồi cho mọi response về sau ghi vào: càng làm UI nhấp nháy mà không giải quyết race.

## 5. Kiến trúc dữ liệu cho tìm kiếm ghi chú

Tổ chức theo **unidirectional data flow**:

```mermaid
flowchart TD
    A["Compose TextField"] -->|onValueChange| B["ViewModel.onQueryChanged"]
    B --> C["SearchRequest(id, query)"]
    C --> D["collectLatest + delay"]
    D --> E["SearchRepository"]
    E --> F["Retrofit / HTTPS"]
    F --> E
    E --> G{"Request ID còn hiện hành?"}
    G -->|Có| H["SearchUiState: Success / Error"]
    G -->|Không| I["Bỏ qua kết quả"]
    H --> J["StateFlow"]
    J --> K["collectAsStateWithLifecycle"]
    K --> A
    L["Room: ghi chú local / offline"] --> E
```

Tầng trách nhiệm:

| Tầng | Làm gì? | Không nên làm |
|---|---|---|
| Compose | Giữ giá trị input do ViewModel công bố, hiển thị Loading/Results/Empty/Error, phát action. | Tự launch network từ body composable; tự quyết response nào thắng. |
| ViewModel | Cấp `requestId`, hủy công việc cũ, debounce, kiểm tra ID trước khi công bố. | Giữ `Activity`/`Context` để cập nhật view trực tiếp; viết HTTP detail tại handler. |
| Repository | Giao tiếp dữ liệu, phân loại lỗi và nguồn local/remote. | Tự gán một `MutableStateFlow` của UI khác. |
| Retrofit/network | Encode query, thực hiện request và hỗ trợ cancellation. | Quyết định trạng thái TextField hay thay đổi màn hình. |
| Room | Lưu dữ liệu người dùng offline và cung cấp tìm kiếm local nếu có. | Thay thế một request ID gắn với ý định nhập liệu. |
| WorkManager | Đồng bộ tác vụ cần bền vững khi offline. | Chạy một WorkRequest cho **mỗi ký tự vừa gõ**. |

## 6. Hợp đồng repository và DTO: tách HTTP khỏi màn hình

Ví dụ server cung cấp endpoint:

```http
GET /v1/notes/search?q=kotlin&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Body phản hồi thành công:

```json
{
  "items": [
    {
      "id": "note_42",
      "title": "Kotlin Flow trong ứng dụng ghi chú",
      "snippet": "collectLatest có thể hủy tác vụ cũ."
    }
  ],
  "nextCursor": null
}
```

Ghi chú API này là **ví dụ hợp đồng**, không phải một server đã được cấu hình. Trong sản phẩm thực tế phải định nghĩa rõ xác thực, quyền đọc, giới hạn `q`, độ dài tối thiểu và semantics phân trang.

Mô hình Kotlin:

```kotlin
import kotlinx.serialization.Serializable

@Serializable
data class SearchHitDto(
    val id: String,
    val title: String,
    val snippet: String
)

@Serializable
data class SearchPageDto(
    val items: List<SearchHitDto>,
    val nextCursor: String? = null
)

data class SearchHit(
    val id: String,
    val title: String,
    val snippet: String
)
```

Retrofit:

```kotlin
import retrofit2.http.GET
import retrofit2.http.Query

interface NotesSearchApi {
    @GET("v1/notes/search")
    suspend fun searchNotes(
        @Query("q") query: String,
        @Query("limit") limit: Int = 20,
        @Query("cursor") cursor: String? = null
    ): SearchPageDto
}

interface SearchRepository {
    suspend fun searchRemote(query: String): List<SearchHit>
}

class NetworkSearchRepository(
    private val api: NotesSearchApi
) : SearchRepository {
    override suspend fun searchRemote(
        query: String
    ): List<SearchHit> {
        val response = api.searchNotes(query, limit = 20)
        return response.items.map { item ->
            SearchHit(
                id = item.id,
                title = item.title,
                snippet = item.snippet
            )
        }
    }
}
```

**Lợi ích:** ViewModel không quan tâm server dùng Retrofit, JSON converter nào, hay URL cụ thể. `@Query("q")` để Retrofit encode tham số; không tự nối `"?q=" + userInput` rồi gửi chuỗi có khoảng trắng/ký tự đặc biệt.

Nếu repository làm việc qua cả local/remote, có thể đưa kết quả local từ Room lên trước, rồi làm mới từ server. Khi đó vẫn cần gắn kết quả với **queryKey hoặc request ID** để không làm lẫn các danh sách tìm kiếm.

## 7. Biểu diễn UI state để không nhầm Loading với kết quả rỗng

Ta tạo mô hình biểu diễn **trạng thái của truy vấn hiện hành**, không chỉ một danh sách.

```kotlin
sealed interface SearchPhase {
    data object Idle : SearchPhase

    // Đang chờ debounce hoặc đang tải.
    data object Waiting : SearchPhase
    data object Loading : SearchPhase

    data class Success(
        val hits: List<SearchHit>
    ) : SearchPhase

    data class Failure(
        val message: String
    ) : SearchPhase
}

data class SearchUiState(
    val rawText: String = "",
    val requestId: Long = 0L,
    val phase: SearchPhase = SearchPhase.Idle
)

data class SearchRequest(
    val id: Long,
    val queryKey: String
)
```

Phân biệt rõ:

- `Idle`: ô tìm kiếm trống; không gửi HTTP.
- `Waiting`: người dùng vừa gõ, đang chờ debounce để giảm request.
- `Loading`: request hiện hành đang được thực hiện.
- `Success(emptyList())`: server trả thành công nhưng **không có kết quả**.
- `Failure`: request hiện hành thất bại, không phải “không có ghi chú”.

**Không dùng danh sách rỗng cho cả Loading/Error/Empty**, vì người dùng sẽ không biết nên chờ, sửa từ khóa hay thử lại.

## 8. ViewModel hoàn chỉnh: collectLatest + requestId

Đây là phiên bản **một màn hình tìm kiếm** kết hợp hai lớp bảo vệ: dùng `collectLatest` để hủy request trước ngay khi có input mới và kiểm tra ID trước khi cập nhật state.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NotesSearchViewModel(
    private val repository: SearchRepository
) : ViewModel() {

    private val requests = MutableStateFlow(
        SearchRequest(id = 0L, queryKey = "")
    )

    private val _uiState = MutableStateFlow(SearchUiState())
    val uiState: StateFlow<SearchUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            requests.collectLatest { request ->
                // Khi blank, onQueryChanged đã đặt phase Idle.
                if (request.queryKey.isBlank()) {
                    return@collectLatest
                }

                // Debounce trong child: yêu cầu mới hủy delay/request cũ.
                delay(350)

                // Truy vấn đã bị thay trong lúc chờ?
                if (requests.value.id != request.id) {
                    return@collectLatest
                }

                updateIfCurrent(request) { state ->
                    state.copy(phase = SearchPhase.Loading)
                }

                try {
                    val hits = repository.searchRemote(request.queryKey)

                    // Chỉ ghi kết quả nếu request này vẫn hiện hành.
                    updateIfCurrent(request) { state ->
                        state.copy(
                            phase = SearchPhase.Success(hits)
                        )
                    }
                } catch (cancelled: CancellationException) {
                    // Chuyển truy vấn/rời scope -> hủy bình thường.
                    throw cancelled
                } catch (error: Exception) {
                    // Mã lỗi dành cho UI nên được chuẩn hóa ở repository.
                    updateIfCurrent(request) { state ->
                        state.copy(
                            phase = SearchPhase.Failure(
                                "Không tải được kết quả. Hãy thử lại."
                            )
                        )
                    }
                }
            }
        }
    }

    /**
     * Gọi từ event UI trên main thread.
     * rawText giữ nguyên khoảng trắng người dùng đang nhập.
     */
    fun onQueryChanged(rawText: String) {
        val next = SearchRequest(
            id = requests.value.id + 1L,
            queryKey = rawText.trim()
        )

        // Hai cập nhật liên tục, không có suspension.
        // Mọi action vào ViewModel này cần được serialize trên main.
        requests.value = next

        _uiState.value = SearchUiState(
            rawText = rawText,
            requestId = next.id,
            phase = if (next.queryKey.isBlank()) {
                SearchPhase.Idle
            } else {
                SearchPhase.Waiting
            }
        )
    }

    fun retry() {
        val current = _uiState.value.rawText
        if (current.isNotBlank()) {
            // Cùng từ khóa nhưng yêu cầu mới phải có ID mới.
            onQueryChanged(current)
        }
    }

    private fun updateIfCurrent(
        request: SearchRequest,
        change: (SearchUiState) -> SearchUiState
    ) {
        _uiState.update { current ->
            // Cả token của request và state UI phải còn khớp.
            if (
                requests.value.id == request.id &&
                current.requestId == request.id &&
                current.rawText.trim() == request.queryKey
            ) {
                change(current)
            } else {
                current // Kết quả lỗi thời: không ghi đè.
            }
        }
    }
}
```

### Tại sao mẫu này giải quyết được race?

1. Mỗi `onQueryChanged` tăng ID **trước** khi bắt đầu công việc mới.
2. `requests.collectLatest` nhận request mới và hủy child đang xử lý request cũ. Cả `delay` và lời gọi Retrofit suspend phối hợp với cancellation nếu triển khai đúng.
3. `onQueryChanged` đặt `Waiting` hoặc `Idle` **ngay lập tức**. Màn hình không tiếp tục gắn nhãn kết quả cũ vào từ khóa mới trong khoảng debounce.
4. Sau `delay(350)`, code kiểm tra ID lần nữa rồi mới chạy mạng.
5. Khi HTTP hoàn thành, `updateIfCurrent` đối chiếu **ID hiện hành, ID trong UiState, queryKey** trước khi công bố.
6. Khi request bị hủy, `CancellationException` được ném lại, không biến thành `Failure` của truy vấn mới.
7. Hàm `retry` tạo một request ID mới, dù text không đổi.

### Giới hạn để tích hợp an toàn

- Ví dụ giả định **mọi action gọi `onQueryChanged/retry` đi qua main thread** như callback Compose thông thường. Nếu nhiều thread có thể cùng cập nhật request, cần serialized actor/Mutex hoặc quy tắc đồng bộ khác để cấp ID và cập nhật hai nguồn state nhất quán; không dùng `requests.value.id + 1L` từ hai thread tùy ý.
- `Long` tăng dần có thể tràn về mặt lý thuyết sau số lượt quá lớn; với vòng đời một màn hình thông thường không phải rủi ro thực tế. Trong thiết kế cần token phân tán hoặc bền vững, dùng UUID/request key riêng.
- Code minh họa đối chiếu state sau request; nó không tự phân loại `401`, `429`, lỗi parse hay trạng thái offline. Repository nên chuẩn hóa những lỗi đó để UI hiển thị chính xác.
- `collectLatest` ưu tiên yêu cầu mới, nhưng **không cam kết server đã dừng xử lý request cũ**. Nếu server có side effect riêng, cancellation phía client không hoàn tác được chúng. Tìm kiếm GET là hoạt động đọc, nên phù hợp với cơ chế hủy.

## 9. Phân tích diễn tiến: hủy + kiểm tra ID cùng hoạt động

Giả sử người dùng gõ “ko” khi coroutine đang chờ response cho “k”.

```text
Current request: id=1, queryKey="k"
UI: Loading
                |
User types "ko"|
                v
requests: id=2, queryKey="ko"
UI: Waiting, requestId=2
collectLatest: cancel work id=1
                |
HTTP id=1 đã kết thúc sát thời điểm cancel?
                |
    +-----------+-------------+
    |                         |
    v                         v
CancellationException      Response đến muộn
    |                         |
không cập nhật          updateIfCurrent(id=1)
                              |
                id=1 != requests.value.id=2
                              |
                         bỏ kết quả
                |
350 ms không có input mới
                |
Request id=2 -> HTTP -> kiểm tra id -> Success
```

Lưu ý coroutine cancellation trong Kotlin là **cooperative**: hầu hết hàm suspend chuẩn kiểm tra trạng thái hủy; đoạn tính toán blocking không kiểm tra cancellation có thể tiếp tục làm việc. Vì vậy, muốn bảo đảm “response cũ không thể lọt vào UI”, **không được chỉ dựa vào việc đã gọi `cancel()`**.

**Không xử lý sai trong `finally`.** Ví dụ một coroutine cũ có `finally { state.isLoading = false }` không kiểm tra ID vẫn có thể tắt loading của request mới. Mọi cập nhật state gắn với request, kể cả cleanup, phải áp dụng bước đối chiếu danh tính tương tự.

## 10. Debounce, distinctUntilChanged, mapLatest, flatMapLatest khác nhau thế nào?

| Công cụ | Mục đích | Cần nhớ |
|---|---|---|
| `debounce(350)` | Chỉ phát input sau khi không có thay đổi trong khoảng chờ. | Giảm request, **không tự hủy ngay** request cũ nếu đặt sai vị trí trong pipeline. |
| `distinctUntilChanged()` | Bỏ giá trị liên tiếp giống nhau theo `equals`. | Đặt trên `queryKey` nếu chỉ muốn so sánh từ khóa; không đặt lên request object chứa ID luôn mới nếu mục đích là khử từ khóa trùng. |
| `mapLatest { ... }` | Hủy việc map trước khi upstream phát giá trị mới. | Phù hợp khi mỗi input chuyển thành một kết quả. |
| `flatMapLatest { ... }` | Chuyển mỗi input thành Flow, chỉ thu thập Flow mới nhất. | Hữu ích khi mỗi query có nhiều emission như local cache → remote result. |
| `collectLatest { ... }` | Hủy block xử lý collection trước khi có emission mới. | Hữu ích cho ViewModel chủ động đổi UiState theo Loading/Success/Error. |
| `StateFlow` | Giữ giá trị state gần nhất, phát cho UI. | Không tự xử lý race giữa **những coroutine riêng** nếu logic nhận kết quả không có guard. |

### Lỗi tinh vi khi đặt debounce quá sớm

Ví dụ:

```kotlin
queryTextFlow
    .debounce(350)
    .flatMapLatest { query ->
        flow {
            emit(repository.searchRemote(query))
        }
    }
```

Pipeline này chỉ gửi query **sau** debounce, giúp giảm số request. Nhưng khi người dùng vừa gõ ký tự mới, **trong 350 ms trước khi `debounce` phát giá trị mới**, nguồn `flatMapLatest` vẫn chưa nhận input mới để hủy request cũ. Nếu request cũ trả về đúng trong khoảng đó, UI có thể thấy kết quả cũ dưới từ khóa mới khi trạng thái input được cập nhật độc lập.

**Hai cách giải quyết:**

1. Hủy bằng `collectLatest` **ngay trên raw request stream**, rồi `delay(350)` bên trong block, như ví dụ ViewModel. Khi có input mới, old block bị hủy ngay.
2. Dùng `flatMapLatest` **trước**, và đặt `delay(350)` bên trong Flow của request; đồng thời gắn request ID/guard ở ranh giới nhận kết quả.

Với bất kỳ cách nào, cập nhật state đầu vào ngay và kiểm tra mã yêu cầu trước khi nhận response để tránh các đường bất đồng bộ không hợp tác.

## 11. Cách khác: flatMapLatest theo từng SearchRequest

Có thể trình bày pipeline dưới dạng Flow kết quả, tách logic fetch khỏi một khối `collectLatest` chủ động.

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf

sealed interface SearchEmission {
    data class Idle(val id: Long) : SearchEmission
    data class Loading(val id: Long) : SearchEmission
    data class Ready(
        val id: Long,
        val hits: List<SearchHit>
    ) : SearchEmission
    data class Failed(val id: Long) : SearchEmission
}

@OptIn(ExperimentalCoroutinesApi::class)
fun searchEmissions(
    requests: Flow<SearchRequest>,
    repository: SearchRepository
): Flow<SearchEmission> =
    requests.flatMapLatest { request ->
        if (request.queryKey.isBlank()) {
            flowOf(SearchEmission.Idle(request.id))
        } else {
            flow<SearchEmission> {
                delay(350) // Hủy ngay khi request mới phát.
                emit(SearchEmission.Loading(request.id))
                val hits = repository.searchRemote(request.queryKey)
                emit(SearchEmission.Ready(request.id, hits))
            }.catch { failure ->
                if (failure is CancellationException) throw failure
                emit(SearchEmission.Failed(request.id))
            }
        }
    }
```

Khi xử lý `SearchEmission.Ready` để đưa vào `UiState`, **vẫn so sánh `emission.id` với ID hiện hành**. Cơ chế `flatMapLatest` là lớp hủy; ID là lớp chấp nhận kết quả. Điều này đặc biệt quan trọng khi một thành phần phụ dùng callback hoặc khi nhiều đường xử lý/cache cùng cung cấp kết quả.

**Chú ý triển khai:** `flatMapLatest` có semantics hủy inner flow trước, nhưng API là experimental ở một số phiên bản `kotlinx.coroutines`; tham khảo annotation và cấu hình dependency đang dùng trong dự án. Không tự bỏ `@OptIn` nếu phiên bản thực tế yêu cầu.

## 12. Retrofit, OkHttp và coroutine cancellation

Ví dụ Retrofit:

```kotlin
interface NotesSearchApi {
    @GET("v1/notes/search")
    suspend fun searchNotes(
        @Query("q") query: String
    ): SearchPageDto
}
```

Khi coroutine gọi `suspend fun searchNotes` bị hủy, tích hợp Retrofit suspend thường hủy underlying OkHttp call. Tuy nhiên, cần phân biệt:

- **Client dừng chờ:** UI không còn quan tâm kết quả đó.
- **Request trên mạng được hủy:** thư viện có thể ngắt kết nối/call, giảm tài nguyên.
- **Server đã xử lý tới đâu:** client **không biết chắc**. Server có thể đã nhận và xử lý request trước khi nhận tín hiệu đóng kết nối.

Với tìm kiếm GET, việc hủy request cũ là hợp lý. Với POST sửa/xóa dữ liệu, không được coi cancellation là rollback của server: phải thiết kế idempotency/version riêng.

### Không được nuốt CancellationException

Sai:

```kotlin
try {
    val hits = repository.searchRemote(query)
    show(hits)
} catch (exception: Exception) {
    showError("Tìm kiếm thất bại")
}
```

`CancellationException` cũng thuộc nhóm exception của coroutine. Nếu catch nó như lỗi mạng, một request vừa bị hủy do người dùng nhập mới có thể hiển thị Error đè lên UI của query mới.

Đúng:

```kotlin
try {
    val hits = repository.searchRemote(query)
    // Chỉ nhận nếu request ID còn khớp.
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (exception: Exception) {
    // Phân loại lỗi thật và guard request ID trước khi cập nhật UI.
}
```

Khi dùng `Flow.catch`, cancellation nên tiếp tục lan truyền; không phát `Error` chỉ vì collector bị hủy hoặc ViewModel bị clear.

### API blocking/legacy thì sao?

Một HTTP client đồng bộ chạy trong `withContext(Dispatchers.IO)` không nhất thiết dừng ngay khi coroutine bị hủy: phần blocking có thể chạy tới timeout. Không có lý do đưa blocking I/O lên main thread. Nếu library hỗ trợ hủy call riêng, tích hợp nó; nếu không, **request ID guard** giúp đảm bảo kết quả không được công bố dù công việc cũ còn tiếp tục chạy.

## 13. Callback cũ: gắn request ID ở ranh giới callback

Có API SDK tìm kiếm dùng callback thay vì hàm suspend. Nếu callback của request cũ vẫn tới sau khi bạn gọi cancel, chỉ một phép kiểm tra ID trước khi cập nhật state sẽ ngăn nó ghi đè.

Ví dụ giả định SDK có:

```kotlin
interface CancelHandle {
    fun cancel()
}

interface LegacySearchSdk {
    fun search(
        query: String,
        callback: (Result<List<SearchHit>>) -> Unit
    ): CancelHandle
}
```

Bọc callback thành suspend API có cancellation:

```kotlin
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

suspend fun LegacySearchSdk.awaitResults(
    query: String
): List<SearchHit> = suspendCancellableCoroutine { continuation ->
    val handle = search(query) { result ->
        if (continuation.isActive) {
            result.fold(
                onSuccess = { continuation.resume(it) },
                onFailure = { continuation.resumeWithException(it) }
            )
        }
    }

    continuation.invokeOnCancellation {
        handle.cancel()
    }
}
```

Đây là **adapter minh họa**. SDK thật cần đặc tả callback có thể được gọi bao nhiêu lần, có thể gọi đồng bộ trước khi `search` trả handle hay không, `cancel()` có an toàn khi gọi nhiều lần không, và thread callback nào. Nếu cần chống callback nhiều lần/race phức tạp, adapter phải quản lý trạng thái hoàn tất nguyên tử theo contract của SDK.

`suspendCancellableCoroutine` có cơ chế hủy phù hợp, nhưng không biến một SDK không hợp tác thành hoàn hảo. Khi đem response vào UI, **vẫn so sánh requestId**. Đừng để callback SDK trực tiếp gọi `viewModel.uiState.value = ...` mà không biết mình thuộc truy vấn nào.

## 14. Compose: một TextField và các trạng thái hiển thị

Compose nhận state chỉ đọc và gửi action lên ViewModel. Ví dụ UI tự chứa:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
fun NotesSearchContent(
    state: SearchUiState,
    onQueryChanged: (String) -> Unit,
    onRetry: () -> Unit,
    onOpenNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.rawText,
            onValueChange = onQueryChanged,
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Tìm ghi chú") },
            singleLine = true
        )

        when (val phase = state.phase) {
            SearchPhase.Idle -> Text("Nhập từ khóa để tìm.")

            SearchPhase.Waiting -> {
                Text("Đang chờ bạn nhập xong…")
            }

            SearchPhase.Loading -> {
                CircularProgressIndicator()
                Text("Đang tìm ghi chú…")
            }

            is SearchPhase.Success -> {
                if (phase.hits.isEmpty()) {
                    Text("Không tìm thấy ghi chú phù hợp.")
                } else {
                    LazyColumn {
                        items(phase.hits, key = { it.id }) { note ->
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

            is SearchPhase.Failure -> {
                Text(phase.message)
                TextButton(onClick = onRetry) {
                    Text("Thử lại")
                }
            }
        }
    }
}
```

Composable không gọi repository và không quản lý coroutine tìm kiếm riêng; nó chỉ lấy `state.rawText` và phát `onQueryChanged` theo giá trị người dùng nhập.

Kết nối ViewModel:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesSearchRoute(
    viewModel: NotesSearchViewModel,
    onOpenNote: (String) -> Unit
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    NotesSearchContent(
        state = uiState,
        onQueryChanged = viewModel::onQueryChanged,
        onRetry = viewModel::retry,
        onOpenNote = onOpenNote
    )
}
```

`collectAsStateWithLifecycle()` khiến UI thu thập state theo lifecycle. `viewModelScope` gắn với ViewModel: rời destination và ViewModel bị clear thì coroutine tìm kiếm bị hủy. Trường hợp màn hình tạm xuống nền nhưng ViewModel vẫn tồn tại, việc có tiếp tục search hay không phụ thuộc chính sách scope/collector; nếu muốn dừng request khi UI không hoạt động, cần thiết kế upstream SharingStarted/lifecycle phù hợp, **không giả định** `collectAsStateWithLifecycle` tự hủy tất cả công việc trong `viewModelScope`.

### UX: có nên giữ kết quả cũ khi chờ?

Ví dụ trên chuyển thành `Waiting` ngay khi query đổi, vì vậy không hiện danh sách cũ dưới từ khóa mới. Một sản phẩm có thể giữ kết quả cũ **nhưng phải ghi rõ đang là kết quả của từ khóa trước**, ví dụ `Results(queryKey="k", isStale=true)`, không gắn nhầm vào text mới.

Khi hiển thị dữ liệu cũ, cần tránh việc người dùng bấm vào một kết quả tưởng thuộc truy vấn hiện tại. Đặc biệt với tìm kiếm liên quan quyền truy cập, dữ liệu ở cache phải được kiểm tra theo tài khoản/phiên đăng nhập hiện tại.

## 15. Chuẩn hóa truy vấn, filters và paging: ID phải đại diện đúng yêu cầu

Từ khóa text chỉ là một phần của query. Một lượt tìm kiếm có thể phụ thuộc:

- `queryKey` đã trim/chuẩn hóa.
- Bộ lọc `archived`, tags, folder hoặc account.
- Sort: `updatedAt DESC` hay `title ASC`.
- Ngôn ngữ/locale nếu server có tìm kiếm phân từ.
- Cursor của trang tiếp theo.
- Phiên người dùng/tenant nếu ứng dụng đa tài khoản.

Một kiểu khóa:

```kotlin
data class SearchKey(
    val query: String,
    val archived: Boolean,
    val sort: String
)

data class SearchGeneration(
    val id: Long,
    val key: SearchKey
)
```

**Quy tắc:** khi **bất kỳ trường nào ảnh hưởng tập kết quả đổi**, tăng request ID và hủy query cũ. Không chỉ tăng khi chuỗi text đổi.

Với phân trang:

1. Trang đầu gắn `generationId = 12`, `queryKey="kotlin"`.
2. Người dùng cuộn yêu cầu trang tiếp theo, gửi cùng ID 12 và `cursor` server cấp.
3. Nếu người dùng đổi query sang `room`, tạo ID 13, reset danh sách/cursor.
4. Nếu trang 2 của ID 12 trả muộn, **không append** vào danh sách ID 13.

```kotlin
data class SearchPageRequest(
    val generationId: Long,
    val key: SearchKey,
    val cursor: String?
)

fun shouldAcceptPage(
    page: SearchPageRequest,
    current: SearchGeneration
): Boolean = page.generationId == current.id &&
    page.key == current.key
```

Mã này chỉ minh họa điều kiện chấp nhận trang, chưa xử lý thứ tự trang, duplicate ID hoặc trường hợp cursor hết hạn. Trong dự án nhiều dữ liệu, dùng `Paging 3` với nguồn dữ liệu theo query hoặc cơ chế phân trang rõ ràng thay vì tự tạo một list không giới hạn.

**Không trộn server note ID với request ID:** note `note_42` có thể xuất hiện trong nhiều lượt search, còn request ID thay đổi mỗi khi ý định người dùng đổi.

## 16. Lỗi mạng, timeout, retry và xác thực

Không nên coi mọi failure là “Không có kết quả”.

| Tình huống | Có kết quả HTTP? | Chính sách gợi ý |
|---|---|---|
| `200` + `items=[]` | Có, thành công. | `Success(emptyList())`, hiển thị “Không tìm thấy”. |
| Timeout / mất kết nối | Có thể không có response. | Giữ query hiện hành; hiển thị lỗi/retry hoặc dữ liệu local. |
| `401 Unauthorized` | Có. | Đi qua auth refresh/sign-in theo ứng dụng, không retry mù. |
| `403 Forbidden` | Có. | Thông báo quyền truy cập, không biến thành danh sách rỗng. |
| `429 Too Many Requests` | Có. | Tôn trọng `Retry-After` và backoff; debounce không thay thế rate limit server. |
| `5xx` | Có. | Giới hạn retry phù hợp nếu còn là request hiện hành. |
| JSON không parse được | Có thể có body nhưng contract lỗi. | Phân loại lỗi schema, không tự retry vô hạn. |
| `CancellationException` | Không phải lỗi nghiệp vụ. | Ném lại; không gán Failure. |

### Retry nhưng không tái nhận kết quả cũ

Khi người dùng nhấn `Thử lại`, **cấp requestId mới** dù queryKey không đổi. Nếu retry chạy trong một job khác mà không hủy request trước, guard ID vẫn phải ngăn response từ lượt trước cập nhật UI.

Server-side rate limiting, HTTP backoff và debounce giải quyết **những vấn đề khác nhau**: debounce giảm số request theo thao tác nhập; backoff tránh gửi quá dồn sau lỗi; request ID bảo đảm đúng kết quả. Không dùng một thời gian delay cố định ở UI để giả vờ đã xử lý 429.

### Độ dài truy vấn và quyền riêng tư

- Giới hạn chiều dài query gửi server theo contract (ví dụ 200 ký tự sau chuẩn hóa) nhưng không cắt âm thầm phần input của người dùng mà không thông báo.
- Không log chuỗi query hoặc body ghi chú ở bản production khi chúng có thể chứa dữ liệu nhạy cảm.
- Encode query qua `@Query` thay vì tự nối URL.
- Nếu user/account đổi, phải vô hiệu hóa request hiện hành và cache tương ứng; kết quả tài khoản cũ không được hiện trong phiên mới.
- HTTPS, xác thực và kiểm tra quyền trên từng ghi chú vẫn cần thiết; cơ chế cancellation không xử lý được quyền truy cập.

## 17. Tìm kiếm offline với Room: kết quả local khác response từ server

Một ứng dụng offline-first có thể hỗ trợ tìm kiếm ghi chú đã lưu ngay khi không có mạng. Khi đó, repository có thể cung cấp:

```kotlin
interface OfflineSearchRepository {
    fun searchLocal(query: String): Flow<List<SearchHit>>
    suspend fun searchRemote(query: String): List<SearchHit>
}
```

DAO Room minh họa:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteSearchDao {
    @Query(
        "SELECT id, title, body AS snippet FROM notes " +
        "WHERE title LIKE '%' || :query || '%' " +
        "ORDER BY updatedAt DESC LIMIT 20"
    )
    fun searchTitles(query: String): Flow<List<LocalHitEntity>>
}
```

Giả định `LocalHitEntity` có các trường `id`, `title`, `snippet` phù hợp projection. Room bind `:query` thành parameter, an toàn hơn việc ghép chuỗi SQL từ raw input. Tuy nhiên, ký tự `%` và `_` trong `LIKE` có ý nghĩa wildcard; nếu sản phẩm muốn tìm chúng theo nghĩa **ký tự nguyên văn**, phải thống nhất cách escape với biểu thức SQL. Với tìm kiếm toàn văn thực sự, có thể dùng **Room FTS** và thiết kế tokenization/query semantics riêng.

### Hai phương án trình bày

**Local-first:** hiện kết quả Room ngay cho query hiện hành rồi làm mới bằng server. Phải gắn cả local và remote với `SearchRequest.id`. Không cho emission của local Flow của query cũ cập nhật danh sách sau khi query mới được chọn.

**Remote-only với fallback:** gọi server khi có mạng, hiển thị lỗi hoặc local cache khi offline. Cần đánh dấu nguồn và tính mới của dữ liệu; không ngầm khẳng định cache bằng kết quả server mới nhất.

### Đặc biệt: guard trước khi ghi Room

Nếu server search trả kết quả đến muộn và repository ghi chúng vào **một bảng cache kết quả dùng chung**, dù ViewModel bỏ qua stale response, cache có thể bị ghi bằng query cũ rồi Flow khiến UI hiển thị sai. Thiết kế đúng có thể là:

- Cache theo `SearchKey`/generation, không ghi đè một bảng kết quả “hiện hành” chung; hoặc
- Trước khi ghi cache dùng chung, kiểm tra request có còn hợp lệ ở tầng sở hữu state; hoặc
- Lưu dữ liệu ghi chú canonical theo ID/version (không phụ thuộc lượt query) nhưng giữ **quan hệ membership/result list** theo khóa query riêng.

**Phân biệt hai hành động:** một response cũ có thể vẫn chứa thông tin note canonical hữu ích, nhưng không được xem là danh sách kết quả của query mới. Nếu có ghi note canonical, cũng phải bảo vệ phiên bản và pending edit của người dùng.

## 18. WorkManager không thay việc hủy tìm kiếm theo từng ký tự

`WorkManager` phục vụ công việc cần thực hiện bền vững, ví dụ đồng bộ ghi chú đã sửa khi offline. Tìm kiếm gợi ý theo từng ký tự là một tác vụ **ngắn, gắn với màn hình**; dùng `viewModelScope` và request cancellation phù hợp hơn.

| Nhu cầu | Công cụ phù hợp | Vì sao |
|---|---|---|
| Gõ “kotlin” và nhận gợi ý ngay | ViewModel coroutine/Flow + Retrofit | Người dùng đổi query liên tục; yêu cầu cũ cần hủy. |
| Lưu ghi chú khi offline | Room transaction/repository | Dữ liệu phải tồn tại qua process death. |
| Gửi các sửa đổi lên server khi có mạng | WorkManager + pending/outbox | Có thể chạy khi UI không còn mở, hỗ trợ constraint/retry. |
| Hiển thị kết quả tìm kiếm local | Room Flow/FTS | Không cần mạng, thay đổi cùng dữ liệu local. |
| Thay kết quả UI khi request về | Request ID guard + StateFlow | Quyết định có còn phù hợp với ý định hiện tại hay không. |

**Không tạo một WorkRequest cho mỗi keystroke.** Scheduler, retry và độ trễ của WorkManager không được thiết kế làm công cụ autocomplete tức thì. Ngược lại, không dùng một request Retrofit tìm kiếm có vòng đời ViewModel để thay thế tác vụ đồng bộ bền vững.

Khi WorkManager cập nhật Room sau sync, danh sách local có thể thay đổi. Nếu UI đang áp dụng filter tìm kiếm, bảo đảm đó là **filter hiện hành**, không dùng state của một request cũ để thay đổi selection/list.

## 19. Lifecycle, điều hướng và process death

Một số đường đi cần xác định:

**Đổi destination Compose:** nếu ViewModel được scope theo `NavBackStackEntry` của màn tìm kiếm và entry bị pop, ViewModel bị clear theo lifecycle thích hợp; `viewModelScope` hủy request đang chạy.

**Activity xoay màn hình:** nếu cùng ViewModelStoreOwner, ViewModel thường được giữ qua cấu hình, request có thể tiếp tục; Compose được dựng lại và collect `uiState`. Nếu sản phẩm muốn hủy/restart khi cấu hình thay đổi, cần một quy tắc có chủ đích.

**Ứng dụng xuống nền:** `collectAsStateWithLifecycle()` dừng thu thập từ ViewModel theo lifecycle, nhưng coroutine đã launch trong `viewModelScope` **không tự biến mất** chỉ vì collector UI dừng. Có thể sử dụng pipeline `stateIn(SharingStarted.WhileSubscribed(...))` cho công việc phụ thuộc subscriber hoặc thêm cơ chế vòng đời nếu phải ngừng network khi background.

**Process death:** mọi coroutine và token ID trong RAM mất, ViewModel mới bắt đầu với request ID ban đầu. Có thể khôi phục **text query nhỏ** qua `SavedStateHandle` nếu trải nghiệm yêu cầu, nhưng phải khởi tạo lại request mới và tìm lại bằng repository. Không cần lưu response cũ của API vào saved state như một dữ liệu bền vững.

**Đổi tài khoản:** hủy request của tài khoản cũ, tăng generation và xóa/partition cache theo account. Đây không đơn thuần là chuyện giữ TextField khi xoay màn.

## 20. Test race bằng kotlinx-coroutines-test và repository giả

Một test tốt phải **kiểm soát thứ tự hoàn tất**, không trông chờ mạng nhanh/chậm tự nhiên. Ta dùng một fake repository với `CompletableDeferred` để chủ động cho từng query trả kết quả khi muốn.

```kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledSearchRepository : SearchRepository {
    val started = mutableListOf<String>()
    val pending = mutableMapOf<
        String, CompletableDeferred<List<SearchHit>>
    >()

    override suspend fun searchRemote(
        query: String
    ): List<SearchHit> {
        started += query
        val deferred = CompletableDeferred<List<SearchHit>>()
        pending[query] = deferred
        return deferred.await() // Cancellable: hủy -> ngừng chờ.
    }
}
```

### Test: chỉ lượt mới nhất được nhận

Đoạn kiểm thử sử dụng JUnit và test dispatcher; nó mô phỏng hai lần nhập cách nhau hơn debounce.

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.test.resetMain
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesSearchViewModelTest {

    @Test
    fun oldSearchCannotOverwriteNewQuery() = runTest {
        Dispatchers.setMain(StandardTestDispatcher(testScheduler))
        try {
            val fake = ControlledSearchRepository()
            val viewModel = NotesSearchViewModel(fake)
            runCurrent() // Bắt đầu collector trong init.

            viewModel.onQueryChanged("k")
            advanceTimeBy(350)
            runCurrent() // Bắt đầu HTTP cho k.
            assertEquals(listOf("k"), fake.started)

            viewModel.onQueryChanged("kotlin")
            runCurrent() // collectLatest hủy request k.

            advanceTimeBy(350)
            runCurrent() // Bắt đầu HTTP cho kotlin.
            assertEquals(listOf("k", "kotlin"), fake.started)

            val latest = SearchHit(
                id = "note_42",
                title = "Học Kotlin",
                snippet = "Flow"
            )
            fake.pending.getValue("kotlin").complete(listOf(latest))
            runCurrent()

            val state = viewModel.uiState.value
            assertEquals("kotlin", state.rawText)
            assertTrue(state.phase is SearchPhase.Success)
            assertEquals(
                listOf(latest),
                (state.phase as SearchPhase.Success).hits
            )

            // Phản hồi giả của request k không được đổi state.
            fake.pending.getValue("k").complete(
                listOf(
                    SearchHit("note_1", "Sai từ khóa", "")
                )
            )
            runCurrent()
            assertEquals(state, viewModel.uiState.value)
        } finally {
            Dispatchers.resetMain()
        }
    }
}
```

**Giải thích giới hạn của test:**

- Fake `CompletableDeferred.await()` **hợp tác với cancellation**, nên test chứng minh `collectLatest` hủy tác vụ và không có kết quả cũ. Việc hoàn tất một `CompletableDeferred` sau khi không còn ai await **không** tự mô phỏng SDK callback không hợp tác.
- Muốn chứng minh **guard ID** khi callback cũ vẫn cố cập nhật UI, cần test riêng cho adapter legacy/điểm tiếp nhận `updateIfCurrent` với token cũ. Đừng báo test trên đã chứng minh đủ mọi race.
- `runTest` điều khiển virtual time. `advanceTimeBy(350)` di chuyển đến đúng thời điểm delay hết; `runCurrent()` chạy những task được xếp tại thời điểm đó.
- `Dispatchers.setMain`/`resetMain` phù hợp với test JVM có ViewModel `viewModelScope`, phải khôi phục trong `finally`.
- Test không gọi API thật, không chứng minh server đã hủy request. Cần kiểm thử tích hợp bằng MockWebServer/HTTP client tương ứng.

### Test: gõ nhanh thì chỉ phát request cuối

Kịch bản:

1. `onQueryChanged("k")`.
2. Sau 100 ms, `onQueryChanged("ko")`.
3. Sau 100 ms, `onQueryChanged("kot")`.
4. Sau 350 ms không nhập thêm, chỉ fake nhận `searchRemote("kot")`.

Test nên assert `fake.started == listOf("kot")`. Đây là phép kiểm chứng debounce trong phạm vi child được hủy ngay khi truy vấn mới tới.

### Test: query trống ngay khi đổi input

- Đang `Loading("kotlin")`, người dùng xóa hết text.
- `onQueryChanged("")` phải đặt `Idle` ngay; không chờ 350 ms mới xóa kết quả cũ.
- Fake request cũ bị hủy, response đến muộn không tạo `Success`.

### Test: lỗi request cũ không che kết quả mới

- Request ID 1 được khởi chạy, sau đó ID 2 thay thế.
- Fake ID 1 ném lỗi hoặc callback báo failure muộn.
- UI của ID 2 phải ở `Waiting/Loading/Success`, **không** chuyển `Failure` chỉ vì lỗi ID 1.

## 21. Kiểm thử tích hợp và các ca đặc biệt

| Tình huống | Cách tạo | Điều cần xác nhận |
|---|---|---|
| Response đến sai thứ tự | MockWebServer hoặc fake với response trì hoãn. | Chỉ query ID mới nhất được hiển thị. |
| Typing liên tục | Gõ 10 ký tự nhanh. | Không gửi một HTTP request cho mọi ký tự nếu debounce đang bật. |
| Xóa sạch ô tìm kiếm | Khi request cũ đang chạy, xóa text. | UI thành Idle ngay; response cũ không quay lại. |
| A → B → A | Gõ query A, đổi sang B, rồi về A. | Request A cũ không lẫn với request A mới, dù cùng queryKey. |
| Nhấn Retry | Cho server trả 503 rồi retry. | Request ID tăng; kết quả lần trước không ghi đè lần retry. |
| Pagination | Đang tải trang 2 của A thì đổi sang B. | Không append kết quả trang A vào B. |
| Thêm/bỏ filter | Giữ text, đổi archived/sort. | Query generation đổi; list/cursor reset. |
| Chuyển tài khoản | Search tài khoản 1, chuyển sang tài khoản 2. | Không hiện note/cache thuộc tài khoản 1. |
| Không có mạng | Tắt mạng, thử tìm. | Phân biệt Failure và Success rỗng; local search vẫn hoạt động nếu hỗ trợ. |
| Back khỏi màn tìm kiếm | Khi đang Loading, pop destination. | ViewModel/coroutine hủy theo scope. |
| Xoay và quay lại app | Khi đang Waiting/Loading. | Không tạo request trùng không chủ đích, state/owner đúng. |
| Process death | Lưu query nhỏ nếu cần, kill background rồi restore. | Tạo lại query, không phục hồi response RAM cũ như sự thật. |
| Query dài/ký tự đặc biệt | Nhập tiếng Việt, dấu &, ?, % và newline nếu hỗ trợ. | Tham số URL encode đúng, không log nội dung nhạy cảm. |

**Đo hiệu năng đúng phạm vi:** quan sát số HTTP call thực tế, thời gian phát Loading, tỷ lệ canceled/abandoned requests, tổng bytes tải và độ ổn định của màn hình khi nhập nhanh. Không mặc định rằng `debounce = 350ms` là tối ưu cho mọi người dùng; hãy đo độ trễ, khả năng nhập tiếng Việt bằng IME và nhu cầu accessibility. Có thể cần nút tìm kiếm rõ ràng nếu tác vụ nặng hoặc server hạn chế request.

## 22. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
|---|---|---|
| Kết quả “k” hiện khi đang gõ “kotlin” | Các request độc lập hoàn tất lệch thứ tự. | Hủy bằng collectLatest/flatMapLatest, kiểm tra requestId. |
| Đã debounce nhưng vẫn flash kết quả cũ | `debounce` đặt **trước** `flatMapLatest` nên old request chưa bị hủy trong khoảng chờ. | Hủy theo raw input ngay; delay bên trong job mới; guard ID. |
| Nhấn Retry nhưng response cũ vẫn ghi đè | Retry dùng lại cùng ID hoặc không hủy job trước. | Cấp generation mới, kiểm tra ở điểm nhận. |
| “Không tìm thấy” khi mất mạng | Dùng `emptyList()` cho cả error và result rỗng. | Dùng `Success(emptyList())` và `Failure` riêng. |
| Loading bị tắt khi request khác vừa chạy | `finally { isLoading=false }` không kiểm tra request ID. | Mọi cập nhật state phải guard. |
| Cancel hiển thị “Tìm kiếm thất bại” | Nuốt `CancellationException` trong catch. | Ném lại cancellation, không tạo error UI. |
| Xóa input nhưng danh sách cũ hiện thêm một lúc | Chỉ clear sau debounce/network. | Đặt Idle ngay trong `onQueryChanged`. |
| Query giống nhau A → B → A nhận nhầm dữ liệu | Chỉ so sánh query text, không có token. | Request ID tăng theo mỗi lần ý định thay đổi. |
| Scroll trang 2 của A làm rối B | Không gắn page với query generation. | Kiểm tra generationId + query key trước khi append. |
| Search vẫn đòi mạng khi offline dù có Room | Repository chỉ biết HTTP. | Thiết kế local search hoặc fallback rõ ràng. |
| Request bị hủy nhưng cache bị ghi bằng query cũ | Guard chỉ ở UI, không ở tầng ghi cache kết quả. | Cache theo queryKey/version hoặc kiểm tra trước mutation. |
| Từ khóa tiếng Việt bị sai URL | Nối URL thủ công. | Dùng Retrofit `@Query`/encoder và contract UTF-8. |
| Dữ liệu ghi chú rò vào Logcat | Ghi raw query/body/token. | Redact, không log dữ liệu nhạy cảm khi phát hành. |
| App bị nghẽn khi nhập nhanh | Chạy blocking I/O hoặc lọc danh sách lớn trên main. | Suspend phù hợp, dispatcher đúng, phân trang/Room FTS. |

## 23. Bài tập thực hành

### Bài 1 — Chọn response nào được chấp nhận?

Người dùng nhập `a` (ID 10), `ab` (ID 11), `abc` (ID 12). Server trả lần lượt: response ID 11 ở 280 ms, ID 12 ở 310 ms và ID 10 ở 900 ms. Giả sử ID hiện hành luôn là 12 sau lần nhập cuối, hãy nêu response nào được hiển thị và vì sao.

### Bài 2 — Vì sao debounce chưa đủ?

Giải thích vấn đề khi dùng `queryFlow.debounce(350).flatMapLatest { search(it) }`, trong khi TextField thay đổi ngay. Nêu cách đổi thứ tự hoặc cấu trúc Flow để hủy request trước **ngay khi raw query đổi**.

### Bài 3 — Kiểm tra ID ở đâu?

Một callback HTTP cũ không hỗ trợ hủy. Callback của ID 5 gọi khi UI đã ở ID 6. Hãy viết điều kiện để bỏ qua response ID 5. Nếu callback đồng thời ghi một danh sách cache dùng chung trong Room, chỉ kiểm tra ID ở Compose có đủ không?

### Bài 4 — CancellationException

Một ViewModel catch `Exception` từ Retrofit rồi đặt `SearchPhase.Failure`. Người dùng gõ một ký tự mới làm `collectLatest` hủy request cũ, và màn hình hiện lỗi dù mạng bình thường. Hãy sửa catch và giải thích vì sao cleanup trong `finally` cũng cần guard.

### Bài 5 — Search offline

Khi mất mạng, màn hình vẫn có 200 ghi chú đã lưu trong Room. Đề xuất hai API repository cho tìm local và remote, thiết kế các trạng thái UI để tránh hiển thị cache như kết quả server vừa tải, và chỉ ra nên hay không nên dùng WorkManager cho thao tác gõ từng ký tự.

### Bài 6 — A → B → A

Một người dùng tìm “room”, chuyển sang “compose”, rồi quay lại “room”. Response của lượt “room” đầu tiên đến sau response của lượt “room” thứ hai. Vì sao chỉ kiểm tra `if (response.query == currentQuery)` chưa đủ? Viết quy tắc dùng `requestId`.

### Bài 7 — Pagination và đổi bộ lọc

Trong khi đang tải trang 3 của `query="kotlin", archived=false, sort=updated`, người dùng bật `archived=true`. Cần làm gì với generation ID, cursor, danh sách hiện tại và response trang 3 cũ?

### Bài 8 — Thiết kế test race

Dùng `kotlinx-coroutines-test` và fake repository có thể kiểm soát kết quả. Hãy mô tả ba test độc lập: (1) debounce gõ nhanh, (2) response cũ đến muộn, (3) retry cùng query nhưng ID khác. Mỗi test nêu event, thứ tự hoàn tất và assertion quan trọng.

### Gợi ý tự đối chiếu

**Bài 1.** Chỉ response ID **12** được phép cập nhật UI. ID 10 và 11 đều cũ, kể cả khi ID 10 có dữ liệu hợp lệ và đến muộn nhất.

**Bài 2.** Old request không bị hủy cho đến khi `debounce` phát giá trị mới. Dùng `collectLatest` trực tiếp trên raw request stream và `delay(350)` bên trong, hoặc `flatMapLatest` trước rồi debounce/đợi trong inner flow. Cấp ID và invalidate kết quả cũ ngay ở input handler.

**Bài 3.** Chỉ nhận nếu `response.id == activeRequest.id` và query key/owner phù hợp. Guard chỉ ở Compose không ngăn repository ghi sai một cache membership chung; cần giữ cache theo query hoặc kiểm tra trước khi cập nhật cache dùng chung.

**Bài 4.** `catch (cancelled: CancellationException) { throw cancelled }` trước catch lỗi thật. Với finally, chỉ xóa Loading nếu request ID trong cleanup vẫn là request hiện hành; không reset UI của request mới.

**Bài 5.** Có thể có `searchLocal(query): Flow<List<SearchHit>>` từ Room và `suspend searchRemote(query): List<SearchHit>`. State cần phân biệt nguồn/cached/stale và lỗi mạng. WorkManager dành cho sync bền vững, **không** dành cho search mỗi keystroke.

**Bài 6.** Hai lượt “room” có cùng text nhưng **khác thế hệ yêu cầu**. Ví dụ ID 3 cho “room” đầu, ID 5 cho “room” sau; chỉ response ID 5 được phép công bố nếu ID hiện hành vẫn là 5.

**Bài 7.** Tăng ID, tạo `SearchKey` mới với archived=true, reset cursor/list theo UX, hủy request trang cũ và bỏ response page của generation trước. Không thêm trang 3 của bộ lọc cũ vào bộ lọc mới.

**Bài 8.** (1) Gõ a→ab→abc trong khoảng < 350 ms, fake chỉ thấy abc. (2) ID mới thắng dù response cũ trả sau; giả lập callback không hợp tác để test guard. (3) Retry cùng text tăng ID và bỏ kết quả của lần trước; không chỉ assert chuỗi query trùng.

## 24. Checklist trước khi phát hành

- [ ] UI có một nguồn `rawText` và một trạng thái tìm kiếm rõ `Idle/Waiting/Loading/Success/Failure`.
- [ ] Mỗi ý định truy vấn mới được cấp `requestId`; các bộ lọc/sort liên quan thuộc cùng key.
- [ ] Request cũ bị hủy khi raw input đổi, không phải chỉ sau khi debounce hoàn tất.
- [ ] `CancellationException` được ném lại; cleanup không làm hỏng state của ID mới.
- [ ] Mọi response và trang dữ liệu đều kiểm tra generation trước khi nhận.
- [ ] Query rỗng reset UI ngay, không gọi HTTP.
- [ ] Retry cùng query tạo generation mới.
- [ ] Empty result khác network error và auth error.
- [ ] Retrofit dùng `@Query` encode tham số; có validation độ dài và phân loại HTTP status.
- [ ] Không gửi request từ thân composable hay do recomposition.
- [ ] Local cache/Room không bị ghi sai membership của query khi response cũ tới.
- [ ] Room giữ dữ liệu offline; WorkManager dùng cho tác vụ đồng bộ bền vững, không cho mỗi ký tự.
- [ ] Test A→B→A, thứ tự response đảo ngược, xóa query, retry và đổi filter trong lúc phân trang.
- [ ] Kiểm thử khi màn hình vào nền, điều hướng trở lại và process death.
- [ ] Không log từ khóa/bodies/tokens nhạy cảm; kiểm thử thời gian đáp ứng với IME tiếng Việt.
- [ ] Đo số request thực, latency và tình trạng canceled requests trước khi tối ưu debounce.

## 25. Tổng kết

Tìm kiếm bất đồng bộ trên Android không thể giả định **request gửi trước sẽ trả trước**. Khi người dùng thay từ khóa, cần **hủy công việc cũ càng sớm càng tốt** và **kiểm tra mã truy vấn trước khi công bố bất cứ kết quả nào**. `collectLatest`/`flatMapLatest` giúp quản lý cancellation theo luồng; `requestId` tăng dần bảo vệ UI trước response đến muộn, callback không hợp tác và các tình huống A → B → A.

Trong ứng dụng Kotlin/Jetpack Compose, **ViewModel + StateFlow** giữ ý định và kết quả hiện hành, **Retrofit/Repository** thực hiện tìm kiếm, **Room** hỗ trợ dữ liệu đã lưu/offline và **WorkManager** chịu trách nhiệm đồng bộ bền vững. Phân biệt đúng những vòng đời này giúp màn hình hiển thị kết quả phù hợp với truy vấn mới nhất, giảm request thừa, tránh giao diện nhấp nháy hoặc hiển thị sai ghi chú khi kết nối mạng chập chờn.

