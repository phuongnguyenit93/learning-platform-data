# Đảo thứ tự trả kết quả của hai truy vấn và kiểm tra danh sách đang hiển thị

> **Chương:** Kết nối mạng  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; màn hình dùng ViewModel/StateFlow, dữ liệu Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Một màn hình tìm kiếm ghi chú có ô nhập từ khóa và danh sách kết quả. Người dùng gõ **“A”** rồi nhanh chóng đổi thành **“B”**. Ứng dụng gửi hai truy vấn theo đúng thứ tự đó, nhưng mạng không bảo đảm phản hồi sẽ đến theo cùng thứ tự. Nếu **B trả trước A**, một cách viết bất cẩn có thể hiển thị kết quả B trong chốc lát, rồi bị kết quả A đến muộn ghi đè. Người dùng thấy ô tìm kiếm ghi “B” nhưng danh sách lại chứa ghi chú của “A”.

Bài học này không chỉ nói cách “đợi HTTP xong”. Bạn sẽ **chủ động đảo thứ tự hoàn thành của hai truy vấn**, quan sát màn hình sau từng phản hồi, sửa lỗi “response cũ ghi đè response mới” và viết kiểm thử xác định được kết quả mà không cần đoán thời gian mạng.

Trong ví dụ, **A/B là hai từ khóa tìm kiếm độc lập**. Kết quả A là danh sách ghi chú có tiêu đề chứa A; kết quả B là danh sách dành cho từ khóa B. Đây là dữ liệu giả lập dùng để luyện xử lý thứ tự bất đồng bộ, không phải kết quả từ API có thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ timeline **request A → request B → response B → response A** và xác định vì sao danh sách có thể bị lỗi.
2. Phân biệt **yêu cầu được gửi trước**, **phản hồi đến trước** và **ý định tìm kiếm mới nhất** của người dùng.
3. Tạo `SearchUiState` gắn mỗi kết quả với chính `query` đã tạo ra nó.
4. Dùng `StateFlow`, `flatMapLatest` và `delay` trong inner flow để chỉ công bố kết quả của truy vấn còn hiệu lực.
5. Biết khi nào hủy coroutine/Retrofit là đủ và khi nào cần **request generation/token** để bỏ phản hồi callback đến muộn.
6. Viết fake repository điều khiển bằng `CompletableDeferred` để hoàn tất B trước A, rồi kiểm tra danh sách vẫn đúng B.
7. Tách logic mạng ở repository, UI ở ViewModel/Compose và phân biệt tìm kiếm tạm thời với dữ liệu lưu Room/đồng bộ WorkManager.
8. Kiểm thử cả lỗi mạng, trạng thái rỗng, xoay màn hình, nhấn liên tục và trường hợp không có hỗ trợ cancellation.

## 1. Tái hiện lỗi: gửi A trước, nhận B trước

Giả sử tìm kiếm ghi chú trong một API HTTP:

```http
GET /v1/notes/search?q=A HTTP/1.1
Accept: application/json
```

Sau đó ngay lập tức:

```http
GET /v1/notes/search?q=B HTTP/1.1
Accept: application/json
```

Hai response minh họa:

```json
{
  "query": "A",
  "items": [
    { "id": "note_a1", "title": "Android cơ bản" }
  ]
}
```

```json
{
  "query": "B",
  "items": [
    { "id": "note_b1", "title": "Build với Gradle" }
  ]
}
```

Ở ví dụ trên, response có trường `query` để nhìn rõ nó thuộc truy vấn nào; endpoint thực tế có thể không trả trường này. Client vẫn biết query vì mỗi lời gọi/coroutine đã giữ tham số request tương ứng.

### Timeline chủ động đảo thứ tự

```text
Thời gian ────────────────────────────────────────────────►

Người dùng:    nhập "A"            nhập "B"
Mạng:          ├── request A ───────────────────────► response A
                                ├── request B ──► response B
UI đúng:       Đang tìm A           Đang tìm B    Danh sách B    Danh sách B
UI bị lỗi:     Đang tìm A           Đang tìm B    Danh sách B    Danh sách A(!)

Thứ tự gửi:    A → B
Thứ tự về:     B → A
Ý định cuối:   B
```

| Thời điểm minh họa | Sự kiện | Query đang nhập | Kết quả UI đúng |
| --- | --- | --- | --- |
| `t=0 ms` | Gửi A. | A | Đang tìm A, không hiển thị kết quả cũ như kết quả A. |
| `t=80 ms` | Gửi B. | B | Đang tìm B, đã vô hiệu hóa ý nghĩa của kết quả A. |
| `t=180 ms` | Response B về. | B | Danh sách B: `note_b1`. |
| `t=450 ms` | Response A về muộn. | B | **Vẫn giữ danh sách B**, bỏ response A. |

Các mốc mili giây chỉ là **dữ kiện mô phỏng độc lập**, không phải SLA của mạng hay thời lượng cố định cần dùng trong code. Tiêu chí quan trọng là **truy vấn mới B vẫn có hiệu lực khi A hoàn tất muộn**.

### “Last completed wins” khác “latest intent wins”

Nếu mỗi response lập tức làm `notes.value = response.items`, UI tuân theo **phản hồi hoàn tất cuối cùng**, bất kể người dùng muốn gì. Trong timeline trên, A đến cuối nên thắng: **sai**.

Mục tiêu ở bài này là **latest intent wins**: người dùng đổi query sang B thì kết quả cuối chỉ có thể thuộc B. Có thể hủy request A, đánh dấu A hết hiệu lực hoặc dùng cả hai tùy kiểu API. Hành vi này phù hợp cho **tìm kiếm, autocomplete, chọn bộ lọc mới nhất**, nhưng **không áp dụng máy móc cho mọi thao tác nghiệp vụ** như gửi ba khoản thanh toán.

## 2. Đoạn code lỗi và vì sao nó sai

Ví dụ ViewModel chống chỉ định:

```kotlin
// Sai: mỗi ký tự tạo một coroutine không liên quan đến nhau.
class WrongSearchViewModel(
    private val repository: NotesSearchRepository
) : ViewModel() {
    val notes = MutableStateFlow<List<NoteRow>>(emptyList())

    fun onQueryChanged(text: String) {
        viewModelScope.launch {
            val result = repository.searchNotes(text)
            if (result is SearchOutcome.Found) {
                notes.value = result.notes
            }
        }
    }
}
```

Đoạn này giả định các kiểu `NotesSearchRepository`, `NoteRow`, `SearchOutcome` được định nghĩa ở mục 3. Mỗi lần gõ chữ sẽ tạo một `Job` riêng. Có thể có hai coroutine đang chờ mạng:

- Job A nhận response A sau 450 ms.
- Job B nhận response B sau 180 ms.

Job B sửa `notes` trước, nhưng Job A vẫn còn sống và sửa `notes` sau. **`viewModelScope` không tự quyết định request nào mới nhất**; nó chỉ gắn vòng đời coroutine với ViewModel.

Một “bản sửa” không đáng tin:

```kotlin
// Không nên dùng một delay cố định để chặn race.
fun onQueryChanged(text: String) {
    viewModelScope.launch {
        delay(300)
        val result = repository.searchNotes(text)
        // Vẫn có thể bị response cũ ghi đè!
    }
}
```

`delay` đơn thuần làm chậm việc gửi request; các coroutine cũ vẫn có thể tiếp tục và hoàn tất ngược thứ tự. Nếu dùng debounce, phải phối hợp với **hủy công việc cũ** hoặc **kiểm tra quyền được cập nhật UI**.

### Biến `isLoading` không đủ

Khóa ô tìm kiếm cho đến khi request hoàn tất có thể ngăn thao tác lặp nhưng làm trải nghiệm kém: người dùng không thể sửa từ khóa trong lúc chờ. Một cờ `isLoading` chung cũng không cho biết loading thuộc A hay B. Khi A kết thúc muộn, nó có thể đặt `isLoading=false` trong lúc B vẫn đang chạy.

Với tìm kiếm, người dùng nên được đổi ý nhanh và danh sách phải tuân **query hiện tại**, không buộc chờ một request chậm.

## 3. Mô hình dữ liệu và hợp đồng repository

Định nghĩa các kiểu đơn giản, độc lập với HTTP/Retrofit:

```kotlin
// data/NoteSearchModels.kt
data class NoteRow(
    val id: String,
    val title: String
)

enum class SearchProblem {
    CONNECTION,
    NEEDS_SIGN_IN,
    SERVER_UNAVAILABLE,
    INVALID_RESPONSE,
    UNKNOWN
}

sealed interface SearchOutcome {
    data class Found(
        val notes: List<NoteRow>
    ) : SearchOutcome

    data class Failed(
        val problem: SearchProblem
    ) : SearchOutcome
}

interface NotesSearchRepository {
    suspend fun searchNotes(query: String): SearchOutcome
}
```

`NoteRow` là **model ứng dụng** dùng để hiển thị danh sách, không phải DTO JSON hay `NoteEntity` của Room. Repository quản lý chi tiết request, HTTP status và giải mã; ViewModel không cần import `retrofit2.Response` để vẽ UI.

Tách state hiển thị ra khỏi trạng thái mạng:

```kotlin
// ui/SearchUiState.kt
sealed interface SearchUiState {
    data object EmptyQuery : SearchUiState

    data class Loading(
        val query: String
    ) : SearchUiState

    data class Content(
        val query: String,
        val notes: List<NoteRow>
    ) : SearchUiState

    data class Error(
        val query: String,
        val problem: SearchProblem
    ) : SearchUiState
}
```

Mỗi state sau khi bắt đầu tìm có **`query`** để đối chiếu. Ví dụ `Content("A", listOf(...))` không được hiển thị như kết quả của ô đang chứa B. Một danh sách rỗng hợp lệ thuộc `Content(query, emptyList())`, khác với `EmptyQuery` (chưa có từ khóa) và `Error` (không lấy được dữ liệu).

| State | Ý nghĩa | UI nên làm |
| --- | --- | --- |
| `EmptyQuery` | Chưa có từ khóa có ý nghĩa. | Hiển thị gợi ý nhập từ khóa, không nói “Không có kết quả”. |
| `Loading("B")` | Đang xử lý B; A đã không còn là truy vấn hiển thị. | Hiển thị loading của B, có thể giữ bản cũ với nhãn nếu sản phẩm chọn nhưng **không gắn nhầm A thành B**. |
| `Content("B", items)` | Kết quả thuộc B đã hoàn tất hợp lệ. | Hiển thị chỉ `items` của B; rỗng thì thông báo “Không tìm thấy ghi chú”. |
| `Error("B", CONNECTION)` | B gặp sự cố mạng. | Hiển thị lỗi/thử lại B và không xóa dữ liệu đang nhập. |

**Nguồn sự thật cho query nhập** sẽ là một `MutableStateFlow<String>` bên trong ViewModel. UI cập nhật nguồn này qua `onQueryChanged`. Nhờ vậy không có hai biến “query của TextField” và “query để tìm” độc lập có thể lệch nhau.

## 4. Cách ưu tiên: StateFlow + flatMapLatest

`flatMapLatest` của Kotlin Flow tạo luồng con cho mỗi giá trị từ nguồn và **hủy luồng con cũ khi có giá trị mới**. Với một API suspend hỗ trợ cancellation, đây thường là cách ngắn gọn để mô hình hóa tìm kiếm theo ý định mới nhất.

Điểm quan trọng của bài này: đặt **debounce delay ở bên trong inner flow**. Khi input B thay đổi, `flatMapLatest` nhận B **ngay**, hủy inner flow A rồi bắt đầu inner flow B. Inner flow B phát `Loading(B)` trước khi đợi 300 ms để hạn chế gửi quá nhiều request.

### 4.1. ViewModel minh họa đầy đủ

```kotlin
// ui/NotesSearchViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

@OptIn(ExperimentalCoroutinesApi::class)
class NotesSearchViewModel(
    private val repository: NotesSearchRepository
) : ViewModel() {

    private val _query = MutableStateFlow("")
    val query: StateFlow<String> = _query.asStateFlow()

    val results: StateFlow<SearchUiState> = _query
        .map { text -> text.trim() }
        .distinctUntilChanged()
        .flatMapLatest { normalized ->
            if (normalized.isBlank()) {
                flowOf<SearchUiState>(SearchUiState.EmptyQuery)
            } else {
                flow<SearchUiState> {
                    // Đổi target hiển thị ngay khi nhận query mới.
                    emit(SearchUiState.Loading(normalized))

                    // Chờ người dùng ngừng gõ, nhưng không chặn
                    // việc hủy inner flow khi query lại thay đổi.
                    delay(300L)

                    val outcome = repository.searchNotes(normalized)
                    currentCoroutineContext().ensureActive()

                    when (outcome) {
                        is SearchOutcome.Found -> emit(
                            SearchUiState.Content(
                                query = normalized,
                                notes = outcome.notes
                            )
                        )
                        is SearchOutcome.Failed -> emit(
                            SearchUiState.Error(
                                query = normalized,
                                problem = outcome.problem
                            )
                        )
                    }
                }.catch { problem ->
                    if (problem is CancellationException) {
                        throw problem
                    }
                    // Lỗi bất ngờ của pipeline cần được ghi nhận
                    // bằng logger phù hợp trong ứng dụng thực tế.
                    emit(
                        SearchUiState.Error(
                            normalized,
                            SearchProblem.UNKNOWN
                        )
                    )
                }
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = SearchUiState.EmptyQuery
        )

    fun onQueryChanged(text: String) {
        _query.value = text
    }
}
```

**Đọc từ trên xuống:**

1. `_query` lưu văn bản người dùng nhập, `query` là API đọc cho Compose.
2. `map { trim() }` chuẩn hóa khoảng trắng hai đầu; `distinctUntilChanged()` không gửi lại request nếu từ khóa chuẩn hóa chưa đổi.
3. `flatMapLatest` nhận query mới thì **hủy tác vụ của query cũ**. Với inner flow đang delay, request A thậm chí có thể chưa kịp được gửi; với inner flow đã gọi Retrofit, coroutine A được hủy và kết quả A không còn được phát vào danh sách.
4. `emit(Loading(normalized))` đặt trạng thái chuyển tiếp **trước** debounce, tránh giữ danh sách A như thể đã tìm xong B.
5. `delay(300L)` trong inner flow làm giảm request khi người dùng gõ liên tục. Đây là một lựa chọn UX để học, không phải thời gian phản hồi mạng hoặc quy tắc “luôn chờ 300 ms cho request xong”.
6. `repository.searchNotes(normalized)` là suspend function; việc thực thi cụ thể nằm ở data layer, có thể dùng Retrofit.
7. `currentCoroutineContext().ensureActive()` là điểm bảo vệ thêm trước khi công bố kết quả, đặc biệt hữu ích khi có đoạn xử lý không suspend kéo dài.
8. `catch` chỉ chuyển lỗi bất ngờ của inner flow thành state phù hợp; nó **ném lại `CancellationException`** thay vì biến hủy truy vấn cũ thành lỗi mới. Khi triển khai thật, ghi nhận lỗi bất ngờ bằng logger có redaction; không bỏ qua lỗi lập trình.
9. `stateIn(viewModelScope, WhileSubscribed(...))` chia sẻ kết quả dưới dạng `StateFlow`; upstream chỉ cần được thu thập khi có subscriber, giữ ngắn khoảng đệm sau khi tạm mất người xem.

**Phần kiểm soát race thật sự** là `flatMapLatest` và việc pipeline tôn trọng coroutine cancellation, **không phải** `delay(300L)`. Bỏ delay thì A→B vẫn latest-wins, chỉ gửi nhiều request hơn. Bỏ flatMapLatest và launch nhiều coroutine độc lập thì lỗi phản hồi cũ vẫn xuất hiện.

### 4.2. Khi request cũ đã phát xong trước khi B được nhập

Giả sử A trả ngay lúc người dùng vẫn đang nhập A. Hiển thị A lúc đó **không sai**. Khi người dùng đổi sang B, inner flow mới phát Loading B; sau khi B trả về, danh sách đổi sang B. Không yêu cầu “A tuyệt đối không bao giờ xuất hiện”, mà yêu cầu **A không ghi đè B sau khi B đã trở thành ý định mới**.

Có thể vẫn có khoảng ngắn giữa sự kiện nhập B và khung hình Flow/Compose xử lý B. Vì `Content` có trường query, composable có thể kiểm tra `state.query == input.trim()` trước khi render danh sách, bảo đảm không gắn nhầm dữ liệu của một query khác trong lúc pipeline đang cập nhật.

### 4.3. flatMapLatest không hoàn tác công việc phía server

Nếu server đã nhận một request tìm kiếm A thì việc hủy coroutine A **không quay ngược thời gian** hay bảo đảm server ngừng CPU/database query ngay. Nó chỉ giúp client không còn đợi hoặc công bố kết quả lỗi thời, tùy transport hỗ trợ cancellation.

Với thao tác **ghi** như tạo ghi chú, xóa hay thanh toán, hủy client không chứng minh backend chưa thực hiện thao tác. Đừng áp latest-wins cho POST thay cho idempotency/transaction/reconciliation ở repository/server.

## 5. Repository với Retrofit và lỗi HTTP

Một `NotesSearchRepository` có thể triển khai bằng Retrofit. Ví dụ API **giả định** trả danh sách JSON `[{ "id": "...", "title": "..." }]` cho `GET /v1/notes/search?q=...`.

### 5.1. Khai báo DTO và service

```kotlin
// data/remote/NoteSearchApi.kt
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Query

@Serializable
data class NoteSearchDto(
    val id: String,
    val title: String
)

interface NoteSearchApi {
    @GET("v1/notes/search")
    suspend fun search(
        @Query("q") query: String
    ): Response<List<NoteSearchDto>>
}
```

Đoạn mã dùng Kotlin serialization để mô tả DTO; dự án cần **Retrofit converter tương thích với Kotlin serialization** mới có thể chuyển JSON thành `NoteSearchDto`. Retrofit/OkHttp cần URL HTTPS thực và quyền `INTERNET` trong manifest. Tên endpoint và schema là minh họa; đừng gọi hostname giả làm dịch vụ thật.

### 5.2. Ánh xạ status và lỗi trong repository

```kotlin
// data/RemoteNotesSearchRepository.kt
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerializationException

class RemoteNotesSearchRepository(
    private val api: NoteSearchApi
) : NotesSearchRepository {

    override suspend fun searchNotes(
        query: String
    ): SearchOutcome {
        return try {
            val response = api.search(query)

            if (response.code() == 200) {
                val dto = response.body()
                if (dto == null) {
                    SearchOutcome.Failed(
                        SearchProblem.INVALID_RESPONSE
                    )
                } else {
                    SearchOutcome.Found(
                        dto.map { NoteRow(it.id, it.title) }
                    )
                }
            } else {
                val problem = when (response.code()) {
                    401 -> SearchProblem.NEEDS_SIGN_IN
                    in 500..599 -> SearchProblem.SERVER_UNAVAILABLE
                    else -> SearchProblem.UNKNOWN
                }
                SearchOutcome.Failed(problem)
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            SearchOutcome.Failed(SearchProblem.CONNECTION)
        } catch (serialization: SerializationException) {
            SearchOutcome.Failed(SearchProblem.INVALID_RESPONSE)
        }
    }
}
```

Với Retrofit trả `Response<T>`, HTTP 401/5xx **không nhất thiết ném `HttpException`**; phải đọc `response.code()`. Mẫu này cho phép ViewModel không phụ thuộc Retrofit và không có câu `catch(IOException)` rải rác ở mỗi màn hình.

**Giới hạn minh họa:** loại exception khi converter giải mã lỗi có thể khác nhau theo converter/phiên bản. Một bản production cần phân loại đúng lỗi được thư viện thực tế ném, validation cho field bắt buộc, timeout, response quá lớn, HTTP 429/`Retry-After` và chính sách xác thực. Tránh `catch(Throwable)` hoặc trả danh sách rỗng với mọi lỗi, vì điều đó khiến UI nói “Không có kết quả” ngay cả khi mạng hỏng.

### 5.3. Cancellation phải lan qua toàn bộ chuỗi

`flatMapLatest` hủy coroutine cũ. Retrofit suspend API và OkHttp có thể hợp tác hủy request khi coroutine bị hủy, nhưng code của chính bạn phải **không nuốt `CancellationException`**.

Mẫu nguy hiểm:

```kotlin
// Không nên đặt trong hàm repository.searchNotes():
// CancellationException cũng trở thành kết quả "UNKNOWN".
val response = runCatching { api.search(query) }
    .getOrNull()
    ?: return SearchOutcome.Failed(SearchProblem.UNKNOWN)
```

Đây là **phản mẫu có thể dùng trong thân hàm repository**: `runCatching` bắt cả `CancellationException`; `getOrNull()` biến việc hủy thành null rồi trả `Failed`. Điều này phá vỡ hủy hợp tác và có thể khiến UI hiển thị lỗi A khi A đã bị B thay thế. Bản repository ở trên ném lại cancellation, rồi chỉ map các lỗi thực sự dự kiến.

**Nếu API nguồn không hỗ trợ hủy** hoặc có callback trả về sau khi màn hình đã đổi query, cần một tầng kiểm tra **request ID/generation** khi nhận kết quả. Phần 7 trình bày trường hợp này.

## 6. Jetpack Compose: chỉ vẽ danh sách khớp với query hiện tại

Route nhận ViewModel, thu thập hai `StateFlow` theo vòng đời rồi truyền state/callback xuống composable. UI không tự gọi HTTP, không lưu riêng một bản `List<NoteRow>` có thể bị callback cũ ghi đè.

```kotlin
// ui/NotesSearchRoute.kt
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesSearchRoute(viewModel: NotesSearchViewModel) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val result by viewModel.results.collectAsStateWithLifecycle()

    NotesSearchScreen(
        query = query,
        state = result,
        onQueryChanged = viewModel::onQueryChanged
    )
}
```

Đây là Composable route được truyền ViewModel từ Navigation/DI. `collectAsStateWithLifecycle` nằm trong dependency `lifecycle-runtime-compose`. Với `SharingStarted.WhileSubscribed` của ViewModel, việc thu thập theo vòng đời giúp không phát sinh tìm kiếm mạng khi không còn collector, trừ những trường hợp nguồn dữ liệu/công việc khác chủ động chạy độc lập.

### Màn hình hiển thị và bảo vệ tính nhất quán

```kotlin
// ui/NotesSearchScreen.kt
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesSearchScreen(
    query: String,
    state: SearchUiState,
    onQueryChanged: (String) -> Unit
) {
    val activeQuery = query.trim()

    // Chỉ coi state là hợp lệ cho ô nhập hiện tại
    // nếu query gắn trên state trùng query mới nhất.
    val stateMatchesInput = when (state) {
        SearchUiState.EmptyQuery -> activeQuery.isEmpty()
        is SearchUiState.Loading ->
            state.query == activeQuery
        is SearchUiState.Content ->
            state.query == activeQuery
        is SearchUiState.Error ->
            state.query == activeQuery
    }

    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = query,
            onValueChange = onQueryChanged,
            label = { Text("Tìm ghi chú") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        if (!stateMatchesInput) {
            Text("Đang cập nhật từ khóa...")
        } else {
            when (state) {
                SearchUiState.EmptyQuery ->
                    Text("Nhập từ khóa để tìm ghi chú.")

                is SearchUiState.Loading -> {
                    CircularProgressIndicator()
                    Text("Đang tìm: ${state.query}")
                }

                is SearchUiState.Content -> {
                    if (state.notes.isEmpty()) {
                        Text("Không tìm thấy ghi chú phù hợp.")
                    } else {
                        LazyColumn {
                            items(
                                items = state.notes,
                                key = { it.id }
                            ) { note ->
                                Text(
                                    text = note.title,
                                    modifier = Modifier.padding(8.dp)
                                )
                            }
                        }
                    }
                }

                is SearchUiState.Error -> {
                    val message = when (state.problem) {
                        SearchProblem.CONNECTION ->
                            "Mất kết nối, hãy thử lại."
                        SearchProblem.NEEDS_SIGN_IN ->
                            "Cần đăng nhập để tìm ghi chú."
                        SearchProblem.SERVER_UNAVAILABLE ->
                            "Máy chủ đang bận."
                        SearchProblem.INVALID_RESPONSE ->
                            "Không đọc được dữ liệu máy chủ."
                        SearchProblem.UNKNOWN ->
                            "Chưa thể tải danh sách."
                    }
                    Text(message)
                }
            }
        }
    }
}
```

**Tại sao có `stateMatchesInput` dù ViewModel đã dùng `flatMapLatest`?** Việc nhập chữ và thu thập kết quả được phản ánh qua các state flow khác nhau; trong một khung hình chuyển tiếp, UI có thể vừa nhận query B trong khi `results` còn giữ `Content(A)`. Điều kiện này ngăn **nhãn query B đi cùng danh sách A**, kể cả trước khi Loading B được phát tới UI. Nó là lớp bảo vệ hiển thị, không thay thế việc ViewModel từ chối response A sau khi B đã được gửi.

**Chính sách giao diện khác có thể hợp lệ:** Một ứng dụng có thể **giữ danh sách A** trong lúc tải B để tránh màn hình trống. Khi đó phải ghi rõ đó là **“Kết quả trước đó cho A · Đang tìm B”**, không trình bày A như kết quả của B. Bài chọn phương án **ẩn kết quả cũ** cho dễ xác minh.

Các chuỗi giao diện ở đây chỉ minh họa; khi phát hành hãy chuyển vào `strings.xml`, kiểm tra TalkBack, cỡ chữ lớn, dark theme và trạng thái offline. Màn hình phải phân biệt `Content(query, emptyList())` với lỗi kết nối: không được nói “Không tìm thấy” chỉ vì request thất bại.

## 7. Khi API callback vẫn gọi về sau khi hủy: dùng mã phiên yêu cầu

Không phải API nào cũng có suspend function tuân thủ cancellation. Một SDK cũ có thể cung cấp callback:

```kotlin
interface CallbackNotesSearchClient {
    fun searchNotes(
        query: String,
        onResult: (Result<List<NoteRow>>) -> Unit
    )
}
```

SDK có thể giữ callback của A và gọi nó **sau khi đã có callback B**. Khi đó phải kiểm tra **request generation** trước khi cập nhật UI; chỉ việc gọi `cancel()` cho một request handle cũng không đủ nếu SDK có race giữa hủy và callback đã lên hàng đợi.

### ViewModel dùng generation ID

```kotlin
// ui/CallbackSearchViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class CallbackSearchViewModel(
    private val client: CallbackNotesSearchClient
) : ViewModel() {

    private val _state =
        MutableStateFlow<SearchUiState>(SearchUiState.EmptyQuery)
    val state = _state.asStateFlow()

    private var latestGeneration = 0L

    fun request(text: String) {
        // Phương thức này được gọi trên UI/main thread.
        val query = text.trim()
        val myGeneration = ++latestGeneration

        if (query.isEmpty()) {
            _state.value = SearchUiState.EmptyQuery
            return
        }

        _state.value = SearchUiState.Loading(query)

        client.searchNotes(query) { outcome ->
            // Callback có thể đến từ background thread.
            // Đưa việc kiểm tra và ghi StateFlow về Main.
            viewModelScope.launch {
                if (myGeneration != latestGeneration) {
                    return@launch
                }
                _state.value = outcome.fold(
                    onSuccess = { notes ->
                        SearchUiState.Content(query, notes)
                    },
                    onFailure = {
                        SearchUiState.Error(
                            query,
                            SearchProblem.UNKNOWN
                        )
                    }
                )
            }
        }
    }
}
```

**Đọc điều kiện quyết định:**

```kotlin
if (myGeneration != latestGeneration) {
    return@launch
}
```

Nếu A có generation `1` và B có generation `2`, mọi callback A tới sau khi B được phát lệnh đều bị bỏ. Dù request A đã gửi và server vẫn trả, nó **không được cập nhật `_state`**. Sau B, nếu người dùng lại tìm A thì A mới có generation `3`; callback A cũ `1` vẫn không được “đánh nhầm” là kết quả mới chỉ vì từ khóa trùng nhau.

**Phân biệt request token và server ID:** `latestGeneration` là số lần yêu cầu của **một ViewModel** dùng để quyết định response nào còn liên quan đến UI. Nó không phải ID ghi chú, không phải mã transaction, không dùng cho idempotency ở server và cũng không cần lưu vào Room.

### Ranh giới thread và vòng đời

- `latestGeneration` được tăng từ sự kiện UI trên main thread. Callback có thể chạy ở thread bất kỳ, nhưng được chuyển về `viewModelScope.launch` trước khi so sánh và ghi state. Không đọc/ghi biến này tùy ý đồng thời từ nhiều thread.
- Sau khi ViewModel bị clear, `viewModelScope` bị hủy, nên callback đến muộn không nên công bố state qua scope đó. Tuy nhiên SDK vẫn có thể giữ callback và tốn tài nguyên; nếu SDK hỗ trợ **cancel/unregister**, hãy đóng đăng ký khi hết nhu cầu để tránh memory leak.
- Khi gọi callback SDK, truyền một `Result.failure` tùy ý có thể cần phân loại theo contract thật; ví dụ trên map tất cả lỗi callback sang `UNKNOWN` để tập trung vào race, không phải thiết kế error handling hoàn chỉnh.
- Mẫu này không có debounce; có thể thêm lớp debounce riêng khi nhiều lần nhập liên tục, **nhưng vẫn phải giữ generation check** nếu SDK bỏ qua cancellation.
- Nếu một callback sẽ gọi trả **nhiều trang kết quả** thay vì một lần, phải kiểm tra generation **trước mỗi lần cập nhật state**; đừng chỉ kiểm tra ở callback đầu tiên.

## 8. Kiểm thử xác định: cho B hoàn tất trước A bằng CompletableDeferred

Một bài test chạy trên mạng thật không thể dựa vào xác suất B trả trước A. **Không dùng `Thread.sleep(450)` để hy vọng mạng tự đảo thứ tự.** Ta tạo một fake repository có thể **được test chủ động cấp response** cho từng query.

### 8.1. Fake repository có cổng chờ riêng

```kotlin
// test/GatedSearchRepository.kt
import kotlinx.coroutines.CompletableDeferred

class GatedSearchRepository : NotesSearchRepository {
    val startedQueries = mutableListOf<String>()

    private val responses =
        mutableMapOf<String, CompletableDeferred<SearchOutcome>>()

    fun prepare(query: String) {
        responses[query] = CompletableDeferred()
    }

    override suspend fun searchNotes(
        query: String
    ): SearchOutcome {
        startedQueries += query
        return requireNotNull(responses[query]) {
            "Test chưa chuẩn bị response cho $query"
        }.await()
    }

    fun deliver(query: String, notes: List<NoteRow>) {
        val completed = responses.getValue(query)
            .complete(SearchOutcome.Found(notes))
        check(completed) {
            "Response của $query đã được hoàn tất"
        }
    }

    fun fail(query: String, problem: SearchProblem) {
        check(
            responses.getValue(query).complete(
                SearchOutcome.Failed(problem)
            )
        )
    }
}
```

Mỗi `CompletableDeferred` là một promise riêng. `searchNotes("A")` sẽ treo tại `await()` cho đến khi test gọi `deliver("A", ...)`. **A có thể bị hủy trong lúc chờ**, nhưng deferred được tạo độc lập vẫn có thể hoàn tất sau đó; không có collector nào còn quyền dùng kết quả A để ghi đè B.

Fake này dùng map với query làm key cho **ca test hai query khác nhau**. Nếu cần test hai lần tìm cùng từ khóa A, hãy dùng token/sequence để phân biệt mỗi request thay vì map một key thành một deferred duy nhất.

### 8.2. Unit test: B trả trước, A trả sau

Test dùng `kotlinx-coroutines-test` để điều khiển thời gian ảo của debounce. Cần dependency JUnit4/coroutines-test, và ViewModel/Repository model ở các mục trên.

```kotlin
// test/NotesSearchViewModelTest.kt
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesSearchViewModelTest {

    @Test
    fun responseBThenA_doesNotReplaceListB() = runTest {
        Dispatchers.setMain(StandardTestDispatcher(testScheduler))
        try {
            val fake = GatedSearchRepository().apply {
                prepare("A")
                prepare("B")
            }
            val vm = NotesSearchViewModel(fake)

            // WhileSubscribed cần một collector đang hoạt động.
            backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                vm.results.collect()
            }
            runCurrent()

            vm.onQueryChanged("A")
            runCurrent()            // Loading(A)
            advanceTimeBy(300L)
            runCurrent()            // Request A bắt đầu.
            assertEquals(listOf("A"), fake.startedQueries)

            vm.onQueryChanged("B")
            runCurrent()            // Hủy A, Loading(B).
            advanceTimeBy(300L)
            runCurrent()            // Request B bắt đầu.
            assertEquals(
                listOf("A", "B"),
                fake.startedQueries
            )

            // Đảo thứ tự trả kết quả so với thứ tự gửi.
            fake.deliver(
                "B",
                listOf(NoteRow("note_b1", "Build với Gradle"))
            )
            runCurrent()

            val afterB =
                vm.results.value as SearchUiState.Content
            assertEquals("B", afterB.query)
            assertEquals(
                listOf("note_b1"),
                afterB.notes.map { it.id }
            )

            // Response A tới sau nhưng coroutine A đã bị hủy.
            fake.deliver(
                "A",
                listOf(NoteRow("note_a1", "Android cơ bản"))
            )
            runCurrent()

            val finalState =
                vm.results.value as SearchUiState.Content
            assertEquals("B", finalState.query)
            assertEquals(
                listOf("note_b1"),
                finalState.notes.map { it.id }
            )
        } finally {
            Dispatchers.resetMain()
        }
    }
}
```

**Giải thích phép chứng minh:**

1. Test nhập A, tiến thời gian ảo **300 ms** để request A thật sự bắt đầu.
2. Test nhập B, khiến `flatMapLatest` hủy inner flow A; tiến tiếp 300 ms để B bắt đầu.
3. Test tự cấp response B trước. Kết quả UI phải là `Content(query="B", notes=[note_b1])`.
4. Test cấp response A sau. Dù deferred A hoàn tất, `SearchUiState` vẫn giữ **B**.
5. Không có cuộc gọi mạng thật; không dùng `Thread.sleep`. Nếu code sai theo mẫu mục 2, ca test này có thể phát hiện việc A ghi đè.

**Lưu ý về test scheduler:** `runTest` và `StandardTestDispatcher` điều khiển `delay` theo thời gian ảo; `advanceTimeBy` làm thời gian tiến, còn `runCurrent()` thực thi những việc đã sẵn sàng ở mốc đó. Vì stateIn dùng `SharingStarted.WhileSubscribed`, ta tạo một collector bằng `backgroundScope.launch(UnconfinedTestDispatcher(...))`. Việc cấu hình `Dispatchers.Main` phải được khôi phục trong `finally`. Trong dự án có nhiều test ViewModel, nên trích cấu hình Main dispatcher thành một `MainDispatcherRule` dùng chung.

### 8.3. Test callback bị trả muộn: generation ID

Đối với ViewModel ở mục 7, fake callback có thể lưu hai closure rồi gọi theo thứ tự bất kỳ:

```kotlin
// test/ManualCallbackNotesClient.kt
class ManualCallbackNotesClient : CallbackNotesSearchClient {
    private val pending = mutableMapOf<
        String,
        (Result<List<NoteRow>>) -> Unit
    >()

    override fun searchNotes(
        query: String,
        onResult: (Result<List<NoteRow>>) -> Unit
    ) {
        pending[query] = onResult
    }

    fun deliver(query: String, notes: List<NoteRow>) {
        pending.getValue(query).invoke(Result.success(notes))
    }
}
```

Với fake này, kịch bản test (đặt trong `runTest` với Main test dispatcher như ví dụ trên) là:

```kotlin
val fake = ManualCallbackNotesClient()
val vm = CallbackSearchViewModel(fake)

vm.request("A")  // generation 1.
vm.request("B")  // generation 2.
fake.deliver("B", listOf(NoteRow("b", "B mới")))
runCurrent()
assertEquals(
    "B",
    (vm.state.value as SearchUiState.Content).query
)

fake.deliver("A", listOf(NoteRow("a", "A cũ")))
runCurrent()
assertEquals(
    listOf("b"),
    (vm.state.value as SearchUiState.Content)
        .notes.map { it.id }
)
```

Đoạn cuối là **phần thân test**, không phải lớp độc lập: phải cung cấp `@Test`, `runTest`, `Dispatchers.setMain/resetMain` và các import như mục 8.2. Nếu bỏ `myGeneration != latestGeneration`, callback A về muộn sẽ thay state B thành A: đây là một bài kiểm tra rõ ràng cho phương pháp generation.

### 8.4. Các trường hợp cần kiểm tra thêm

| Ca kiểm thử | Các bước | Kết quả |
| --- | --- | --- |
| A trả trước khi người dùng đổi sang B | Response A khi query vẫn là A; sau đó nhập B. | A được phép hiển thị khi là intent mới nhất; cuối cùng B thay A. |
| B trả trước A | Gửi A, B; deliver B rồi A. | Cuối cùng chỉ thấy B. |
| A hỏng mạng sau B thành công | Gửi A, B; B success; A trả lỗi sau. | Không hiện lỗi A đè danh sách B. |
| B lỗi mạng, A trả thành công muộn | B lỗi trước; A success sau. | Giữ lỗi của B, không đưa A thành kết quả B. |
| B không có kết quả | B trả `Found(emptyList())`. | Hiện “Không tìm thấy ghi chú” của B, không lấy kết quả A để lấp. |
| Xóa ô tìm kiếm khi A đang chờ | Query trở thành chuỗi rỗng. | `EmptyQuery`; A về muộn không hiện danh sách. |
| Người dùng gõ A→B trong vòng 300 ms | A chưa qua debounce. | Chỉ B được gửi, nếu không có request trước đó. |
| Gõ A, B, rồi lại A | Ba lần thay target. | Chỉ response của **lần A mới nhất** được phép cập nhật UI. |
| Màn hình rời composition | Collector biến mất/ViewModel scope thay đổi. | Không giữ request UI vô hạn; không crash vì callback tới muộn. |

## 9. Khi ứng dụng dùng Room và WorkManager: bảo vệ cả dữ liệu, không chỉ UI

Ví dụ tìm kiếm trước dùng kết quả mạng trực tiếp cho một màn hình tạm thời. Trong ứng dụng Android có Room, một số kết quả mạng còn được **ghi vào database** để tìm kiếm offline hoặc chia sẻ giữa nhiều màn hình. Khi đó xuất hiện một race khác:

```text
Truy vấn A (cũ)  ─────┐
                     ├── trả muộn ──► repository ghi cache/Room
Truy vấn B (mới) ──► trả sớm ────────► repository ghi cache/Room

Compose dùng flatMapLatest chỉ ngăn update từ collector A,
nhưng KHÔNG thể tự hoàn tác side effect đã xảy ra bên trong repository.
```

Nếu repository nhận response B, thay toàn bộ bảng kết quả tìm kiếm bằng B, rồi nhận A muộn và **xóa/ghi đè** bảng bằng A, thì ngay cả ViewModel đang thu thập Room có thể thấy danh sách A trở lại. Hủy một Flow ở UI không đủ để bảo vệ side effect đã vượt qua ranh giới đó.

### 9.1. Phân biệt hai loại dữ liệu

| Dữ liệu | Nguồn sự thật/đặc tính | Cách xử lý phản hồi đến muộn |
| --- | --- | --- |
| **Kết quả tìm kiếm tạm thời** cho query hiện tại | `SearchUiState.Content(query, items)` của màn hình. | `flatMapLatest` hoặc generation ID ngăn A ghi lên B. |
| **Bản ghi ghi chú** (id, title, revision, sync state) | Room/repository offline-first. | Cập nhật theo ID và version/transaction theo hợp đồng backend, không xóa sạch dữ liệu chỉ vì query thay đổi. |
| **Cache kết quả theo query** | Có key là query (và các điều kiện lọc/user tương ứng). | Lưu/truy vấn theo key tương ứng; A không được ghi vào key B. |
| **Thao tác đồng bộ đang chờ** | Outbox/Room và WorkManager. | Quản lý bằng operation ID, revision/idempotency; không bị hủy chỉ vì người dùng đổi ô tìm kiếm. |

Một thiết kế an toàn hơn là lưu cache theo query:

```text
search_cache
  query_key = "A" → [note_a1, ...]
  query_key = "B" → [note_b1, ...]

notes
  id = note_a1 → dữ liệu ghi chú có revision xác định
  id = note_b1 → dữ liệu ghi chú có revision xác định
```

Khi A về muộn, nó chỉ có thể cập nhật **cache của A** nếu còn hợp lệ, không xóa kết quả của B. Nếu nội dung ghi chú có revision, repository nên áp chính sách cập nhật theo revision/version để **response cũ không ghi đè nội dung bản mới**. Nếu không có revision từ server, phải có chính sách nhất quán và các ca kiểm thử conflict; không tự dùng thời điểm HTTP response về làm bằng chứng bản ghi mới hơn.

### 9.2. Một ví dụ lỗi khi lưu database

```kotlin
// Không nên: response tìm A/B đều ghi đè cùng một "cache toàn cục".
suspend fun cacheSearchResponse(
    response: List<NoteEntity>
) {
    noteDao.deleteAll()
    noteDao.insertAll(response)
}
```

Đây là **phản mẫu** rút gọn: nếu bảng `notes` còn chứa ghi chú đã tạo offline, việc xóa sạch rồi chèn chỉ để cache kết quả tìm kiếm còn có thể **mất dữ liệu chưa đồng bộ**. Thay bằng thiết kế Room cụ thể theo nhu cầu:

- Bảng ghi chú lưu bản ghi theo ID bền vững, có trạng thái pending/sync metadata khi cần.
- Cache truy vấn theo key (query, user/tenant, filter, thời gian hết hạn) nếu product cần caching.
- Cập nhật bằng transaction cho những thay đổi liên quan đến nhiều bảng; cần so sánh revision/thời điểm nguồn đáng tin theo hợp đồng.
- Màn hình đang tìm B chỉ quan sát `Flow` cho cache B hoặc kết quả trực tiếp của B, không dùng danh sách cache cuối cùng không có query key.
- Xử lý xóa và xung đột bằng tombstone/revision, không “đồng bộ” bằng xóa toàn bộ local rồi thay bằng một trang kết quả server.

### 9.3. WorkManager không cùng vòng đời với ô tìm kiếm

WorkManager phù hợp cho **đồng bộ bền vững**, có thể tiếp tục khi người dùng rời màn hình theo chính sách hệ thống. Nó không phải lựa chọn mặc định cho mỗi ký tự gõ vì một truy vấn tìm kiếm nhanh và tương tác tức thời không nên trở thành hàng trăm Worker.

- Tìm kiếm mạng tức thời: ViewModel/Flow + repository, có cancellation theo query.
- Đồng bộ dữ liệu ghi chú khi offline: repository/Room outbox + WorkManager, ràng buộc mạng, retry/backoff và idempotency.
- Đổi query A→B không được vô tình hủy Worker đang đồng bộ nội dung của ghi chú A nếu đó là thay đổi người dùng đã lưu thật.
- Một Worker tải danh sách server về Room cũng cần transaction/version policy; hoàn tất muộn không đồng nghĩa được quyền ghi đè dữ liệu local mới hơn.

Khi tìm kiếm local bằng Room, `Flow` query SQL có thể phản ánh thay đổi từ Worker. Vẫn cần **gắn tham số filter/query** đúng và, khi query thay đổi động, sử dụng `flatMapLatest` hoặc tương đương ở tầng quan sát để tránh UI hiển thị kết quả của tham số cũ.

## 10. Kiểm thử giao diện thật và kiểm thử tầng HTTP

Unit test ở mục 8 chứng minh **quy tắc xử lý**. Nhưng một ứng dụng thật còn có Retrofit converter, Flow theo vòng đời, Compose và back stack. Nên kiểm thử nhiều tầng; mỗi tầng trả lời một câu hỏi riêng.

### 10.1. Kiểm thử UI với state giả

`NotesSearchScreen` ở mục 6 nhận state và callback, nên có thể thử mà không tạo ViewModel hoặc server.

```kotlin
// androidTest/NotesSearchScreenTest.kt
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NotesSearchScreenTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun inputBDoesNotRenderResultA() {
        rule.setContent {
            MaterialTheme {
                NotesSearchScreen(
                    query = "B",
                    state = SearchUiState.Content(
                        query = "A",
                        notes = listOf(
                            NoteRow("a1", "Android cơ bản")
                        )
                    ),
                    onQueryChanged = {}
                )
            }
        }

        rule.onNodeWithText("Android cơ bản")
            .assertDoesNotExist()
        rule.onNodeWithText("Đang cập nhật từ khóa...")
            .assertIsDisplayed()
    }

    @Test
    fun resultBIsRenderedWhenQueryMatches() {
        rule.setContent {
            MaterialTheme {
                NotesSearchScreen(
                    query = "B",
                    state = SearchUiState.Content(
                        query = "B",
                        notes = listOf(
                            NoteRow("b1", "Build với Gradle")
                        )
                    ),
                    onQueryChanged = {}
                )
            }
        }

        rule.onNodeWithText("Build với Gradle")
            .assertIsDisplayed()
    }
}
```

Đây là **lớp instrumentation test Compose**, đặt trong `androidTest`, yêu cầu `androidx.compose.ui:ui-test-junit4` và runner. Test này không kiểm tra thứ tự response; nó kiểm tra **hợp đồng hiển thị**: khi ô đang chứa B, trạng thái Content(A) không được render như thể thuộc B. Kiểm thử ViewModel ở mục 8 mới chứng minh xử lý A/B khi trả về ngược.

### 10.2. Giả lập HTTP với MockWebServer

Ở tầng tích hợp Retrofit, có thể dùng **OkHttp MockWebServer** để phát response theo query. Một `Dispatcher` có thể trả nội dung A chậm và B nhanh, nhưng phép thử dùng thời gian thực dễ phụ thuộc lịch của CI, số kết nối và hệ thống.

Ví dụ **ý tưởng** cho MockWebServer:

```kotlin
// Phần cấu hình test, không phải lớp độc lập.
server.dispatcher = object : Dispatcher() {
    override fun dispatch(request: RecordedRequest): MockResponse {
        val query = request.requestUrl
            ?.queryParameter("q")
        return when (query) {
            "A" -> MockResponse()
                .setResponseCode(200)
                .setBody("""[{"id":"note_a1","title":"Android cơ bản"}]""")
                .setBodyDelay(450, TimeUnit.MILLISECONDS)
            "B" -> MockResponse()
                .setResponseCode(200)
                .setBody("""[{"id":"note_b1","title":"Build với Gradle"}]""")
                .setBodyDelay(80, TimeUnit.MILLISECONDS)
            else -> MockResponse().setResponseCode(404)
        }
    }
}
```

Các API `Dispatcher`, `RecordedRequest`, `MockResponse` thuộc phiên bản MockWebServer dự án đã chọn; mã trên giả định phiên bản tương thích và cần import `TimeUnit`. `setBodyDelay` làm chậm thời điểm trả body theo cấu hình; **không tự bảo đảm** B luôn hoàn tất trước A trên mọi máy nếu B chưa kịp được gửi hoặc connection bị tuần tự hóa. Do đó:

1. Dùng fake `CompletableDeferred` làm **unit test xác định** cho race.
2. Dùng MockWebServer để kiểm tra request path/query, status, JSON converter, timeout và cancellation thật.
3. Nếu cần test thứ tự chính xác ở tầng HTTP, dùng **barrier/latch có kiểm soát** và đồng bộ thời điểm từng request được ghi nhận, tránh phụ thuộc `Thread.sleep()` thuần túy.
4. Kiểm tra Logcat/HTTP inspector trong môi trường phát triển nhưng phải **ẩn token và nội dung ghi chú riêng tư**.

### 10.3. Khi có debounce, phải kiểm tra “A có thật được gửi chưa”

Đây là bẫy phổ biến khi viết bài test đảo thứ tự: nếu gõ A rồi B trong vòng 300 ms và debounce của ViewModel là 300 ms, request A **chưa hề được gửi**. Test “response B trước A” khi đó không kiểm tra race mạng; nó chỉ kiểm tra debounce.

Để bắt buộc có **hai request in-flight**, test ở mục 8 phải:

1. Gõ A, chạy scheduler để nhận Loading A.
2. Tiến đủ 300 ms **để request A bắt đầu và đang chờ**.
3. Gõ B, tiến thêm đủ 300 ms **để request B bắt đầu**.
4. Kiểm tra fake có `startedQueries == ["A", "B"]` trước khi deliver.
5. Deliver B rồi A. Kiểm tra final state vẫn là B.

Nếu không kiểm tra bước 4, test có thể “pass” đơn giản vì A chưa bao giờ chạy.

### 10.4. Quan sát trên emulator/thiết bị

Trong app debug, có thể hiển thị thêm dòng trạng thái nhỏ hoặc ghi log đã loại bỏ dữ liệu nhạy cảm:

```text
Search started: query=A, requestGeneration=1
Search started: query=B, requestGeneration=2
Search completed: query=B, displayed=true
Search completed: query=A, displayed=false (stale)
```

Đối với phương án `flatMapLatest`, request A có thể bị hủy nên **không có sự kiện “completed A” bình thường**. Đừng gắn logger sau một hàm suspend rồi mặc định nó chạy khi coroutine bị hủy; dùng `finally`/hook phù hợp nếu cần ghi log chấm dứt. Chú ý **không ghi nguyên nội dung ghi chú, access token hoặc thông tin nhạy cảm** vào log.

Đừng kiểm tra bằng cách chỉ nhìn danh sách sau 200 ms: cần quan sát **sau cả hai response**, kể cả response cũ đến cuối, rồi thử Back, xoay màn hình, rời và trở lại màn hình.

## 11. Hành vi người dùng và các tình huống biên

### 11.1. Lọc từ khóa và phân biệt chữ hoa/thường

Trong ví dụ A/B, ứng dụng giữ nguyên từ khóa để dễ hiểu. Một sản phẩm thật có thể cần chuẩn hóa chữ hoa/thường, dấu tiếng Việt, khoảng trắng và locale. Đừng tự ép `lowercase()` rồi giả định server/search index cùng áp đúng một thuật toán; API contract phải xác định tìm kiếm có phân biệt dấu và case hay không.

`distinctUntilChanged()` sau `trim()` có nghĩa nhập `"B"` rồi `" B "` không gửi request mới nếu normalize giống nhau. Nhưng UI vẫn giữ văn bản người dùng gõ nguyên dạng trong `query`; hai trạng thái phục vụ hai mục đích khác nhau.

### 11.2. Kết quả không tìm thấy và lỗi mạng

Danh sách rỗng có thể là kết quả đúng của B. Khi đó `Content("B", emptyList())` hiển thị “Không tìm thấy ghi chú”, không lấy danh sách A cũ làm thay thế.

Nếu B timeout, trạng thái nên là `Error("B", CONNECTION)`, không phải `Content("B", emptyList())`. Lỗi mạng là **chưa biết kết quả**, không phải bằng chứng không có ghi chú. Khi có Room, có thể cho người dùng xem **dữ liệu local cũ có nhãn** và khả năng thử lại, nhưng đừng hứa đó là kết quả server mới nhất.

### 11.3. Yêu cầu được gửi nhanh hơn tốc độ mạng

Nếu người dùng gõ liên tục, phải chọn chính sách giảm tải phù hợp:

- `delay(300L)` trong `flatMapLatest` đóng vai trò debounce; có thể điều chỉnh theo UX thực tế.
- `distinctUntilChanged()` bỏ query lặp sau chuẩn hóa.
- Nếu đang nhập text quá ngắn, có thể định nghĩa threshold (ví dụ ít nhất 2 ký tự) theo yêu cầu product; **không suy ra** từ bài này là bắt buộc.
- Nếu backend trả 429, repository cần phân loại rate limit/thời điểm thử lại; không tạo hàng chục coroutine retry ngay.
- Nếu cần trang tiếp theo của **cùng query**, quản lý pagination riêng và reset cursor khi query đổi. Không nối trang A vào danh sách B.

### 11.4. Rời màn hình, xoay máy và process death

- Thay đổi cấu hình thông thường: `ViewModel` có thể được giữ qua xoay màn hình theo owner phù hợp, query và `StateFlow` không nhất thiết mất.
- Khi màn hình ngừng thu thập, `SharingStarted.WhileSubscribed(5_000)` có thể cho upstream chạy tiếp ngắn rồi dừng. Cách này không có nghĩa tất cả request nhất định bị hủy ngay khi Activity chuyển nền.
- Khi ViewModel bị clear do destination bị pop, `viewModelScope` bị hủy. SDK callback cũ vẫn có thể cần unregister riêng để tránh giữ reference.
- Nếu hệ thống hủy process, instance ViewModel và coroutine mạng sẽ mất. Để khôi phục một từ khóa nhỏ, có thể dùng `SavedStateHandle` (nếu cần theo yêu cầu UX), còn dữ liệu ghi chú cần Room/repository. Không lưu cả danh sách kết quả mạng vào saved state.
- WorkManager đồng bộ dữ liệu bền vững **không cần** bị hủy khi màn tìm kiếm đóng; đây là vòng đời khác.

### 11.5. Không đánh đồng “thứ tự response” với “thứ tự phiên bản dữ liệu”

Bài A/B kiểm soát **ý định truy vấn hiển thị**. Nó không tự giải quyết trường hợp hai response cùng query B nhưng chứa dữ liệu ghi chú có revision khác nhau. Ví dụ server/cache A trả bản ghi `revision=7`, request khác trả `revision=8`: khi lưu vào Room cần dựa trên quy tắc version/transaction, **không mặc định rằng response về sau luôn mới hơn về nội dung**.

Với các thao tác ghi, server phải cung cấp hợp đồng concurrency/idempotency rõ. Một UI token sinh trong ViewModel chỉ loại kết quả **không còn phù hợp để vẽ**, không thay thế ETag, revision, transaction hay các ràng buộc dữ liệu.

## 12. Khắc phục lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Ô tìm B nhưng danh sách hiển thị A | Hai coroutine launch độc lập; response A về muộn ghi đè. | `flatMapLatest` hoặc request generation check; gắn query vào state. |
| Dùng `debounce(300)` nhưng lỗi vẫn xuất hiện | Debounce giảm request, không tự bảo vệ kết quả từ Job cũ nếu code vẫn launch tự do. | Kết hợp cancellation/flatMapLatest hoặc kiểm tra request ID. |
| A không bao giờ xuất hiện trong test “đảo response” | Gõ A→B nhanh hơn debounce; A chưa được gửi. | Chờ bằng thời gian ảo để **cả A và B đã bắt đầu** trước khi deliver. |
| B loading, A hoàn tất rồi tắt spinner | Một cờ `isLoading` chung bị Job cũ sửa. | Gắn loading với query/generation và chỉ cập nhật từ yêu cầu còn hiệu lực. |
| Callback cũ vẫn ghi state sau khi cancel SDK | SDK đã xếp callback hoặc không hỗ trợ cancel. | Token/generation check ngay trước ghi state trên main thread. |
| Trong màn B vẫn có item A thoáng qua | UI đọc query và result ở hai flow khác thời điểm. | Render `Content` chỉ nếu `state.query == input.trim()` hoặc mô hình state nguyên tử. |
| Request 401/500 trở thành danh sách trống | Catch lỗi rồi trả `emptyList()`. | Dùng `Error(query, reason)` riêng với `Content(emptyList())`. |
| App crash khi hủy request | `CancellationException` bị xử lý như lỗi không mong đợi hoặc cập nhật View đã hủy. | Tôn trọng coroutine cancellation, collect theo lifecycle, không giữ callback/binding cũ. |
| B được hiển thị rồi tự đổi lại A do Room | Repository ghi kết quả tìm kiếm của A/B vào cùng cache toàn cục. | Key cache theo query, guard side effect khi commit, transaction/revision. |
| Chuyển từ B sang A mới nhưng callback A cũ được chấp nhận | Kiểm tra chỉ bằng text query, không phân biệt đời request. | Dùng generation/request token tăng dần, không so khớp bằng chuỗi query đơn độc. |
| Test thường pass, đôi lúc fail trên CI | Dựa vào delay thực/Thread.sleep để đảo response. | Dùng CompletableDeferred, test scheduler và barrier, assertion sau cả hai response. |
| Danh sách có item trùng khi chuyển trang | Trang của query cũ được append vào query mới. | Reset pagination theo query, kiểm tra token và stable ID. |
| Màn hình liên tục gọi tìm kiếm sau recomposition | Gọi API trực tiếp trong body `@Composable`. | Phát sự kiện qua ViewModel/Flow, không side effect ở nhánh render. |
| Cùng thao tác POST bị gửi lại dẫn tới bản sao | Áp latest-wins như tìm kiếm cho một hành động ghi. | Dùng idempotency/transaction/reconciliation ở backend và repository. |

## 13. Bài thực hành: cố tình cho B hoàn tất trước A

**Bối cảnh:** Bạn đang phát triển màn tìm kiếm ghi chú trong ứng dụng Android dùng Kotlin, Retrofit, ViewModel và Jetpack Compose. Người dùng nhập **A** rồi **B**. Test có thể điều khiển response để nhận **B trước A**. Mỗi câu là một tình huống độc lập nếu không ghi rõ có kế thừa bước trước.

Dữ liệu giả định:

| Request | Thứ tự gửi | Khi test cho trả | Kết quả |
| --- | ---: | --- | --- |
| A | 1 | Sau B | `[note_a1: Android cơ bản]` |
| B | 2 | Trước A | `[note_b1: Build với Gradle]` |

Mục tiêu là sau **cả hai** kết quả, ô nhập vẫn là B và danh sách cuối **chỉ có `note_b1`**.

### Đề bài

1. Vẽ timeline của hai request theo thứ tự gửi/nhận. Trong mẫu `viewModelScope.launch { notes.value = result }` ở mục 2, danh sách cuối là A hay B? Giải thích.
2. Thêm một dấu hiệu vào `SearchUiState.Content` giúp UI xác minh kết quả thuộc query nào. Vì sao chỉ có `List<NoteRow>` không đủ để phát hiện sai khớp?
3. Viết lại luồng từ `MutableStateFlow<String>` bằng `flatMapLatest` để hủy request cũ khi query mới xuất hiện. Khi có debounce, đặt delay ở đâu để B vô hiệu hóa A ngay?
4. Thiết kế fake `CompletableDeferred` và test theo đúng thứ tự: A bắt đầu, B bắt đầu, deliver B, assert B, deliver A, assert B. Vì sao phải assert rằng **cả A và B đã được gửi**?
5. Giả sử một SDK trả callback dù đã gọi `cancel()`, hãy thêm `generation` tăng dần và điều kiện ở thời điểm ghi UI để bỏ response A muộn.
6. Người dùng nhập A→B→A. Nếu callback của **A đầu tiên** về sau cùng, kiểm tra bằng chuỗi query có đủ an toàn không? Cần so sánh gì?
7. Nếu B trả danh sách rỗng hợp lệ, UI nên hiển thị gì? Nếu B trả lỗi mạng thì sao? Có được dùng danh sách A làm “kết quả của B” không?
8. Khi có Room cache, response A trả muộn có thể ghi đè dữ liệu B dù `flatMapLatest` đã được áp dụng ở UI không? Đề xuất cách tổ chức cache/query key.
9. Một người trong nhóm đề xuất “để giải quyết race, khóa ô tìm kiếm cho đến khi A xong”. Nêu bất lợi và giải pháp phù hợp hơn.
10. Khi người dùng rời màn hình, request A còn đang chờ, hệ thống hủy ViewModel. Điều gì xảy ra với coroutine có cancellation và với callback SDK không hỗ trợ hủy? Cần dọn dẹp gì?
11. Viết ít nhất **sáu test cases** gồm: B→A trả ngược; B lỗi; query xóa rỗng; A→B trong debounce; callback A cũ sau A mới; UI đang B nhận Content(A).

### Tự đối chiếu sau khi làm

**1. Timeline và lỗi gốc:** request A được gửi trước, B được gửi sau; response B về trước và gán danh sách B, response A về sau và ghi lại danh sách A. Vì code lỗi dùng “response hoàn tất cuối cùng thắng”, kết quả cuối **A**, trái ý định B.

**2. Gắn nguồn kết quả:** `SearchUiState.Content(query="B", notes=[note_b1])`. UI so sánh `query` của state với từ khóa đang nhập trước khi render. Không thể xác định danh sách ẩn chứa dữ liệu cũ nếu chỉ giữ một list không có metadata query.

**3. Latest-wins với Flow:**

```kotlin
val results = query
    .map { it.trim() }
    .distinctUntilChanged()
    .flatMapLatest { q ->
        if (q.isBlank()) {
            flowOf(SearchUiState.EmptyQuery)
        } else {
            flow {
                emit(SearchUiState.Loading(q))
                delay(300)
                val notes = repository.searchNotes(q)
                emit(toSearchUiState(q, notes))
            }
        }
    }
```

Đây là **khung rút gọn**; `toSearchUiState` là hàm mapper từ `SearchOutcome`, và phải dùng kiểu flow thống nhất như mục 4. Debounce nằm **trong inner flow**, để B thay A ngay; luồng A bị hủy kể cả khi đang delay hoặc đang await. Không được nuốt `CancellationException`.

**4. Test xác định:** sau `advanceTimeBy(300)` cho từng query, kiểm tra `startedQueries == ["A", "B"]` trước khi deliver. Cho B hoàn tất trước, xác nhận `Content("B",[note_b1])`. Sau khi A hoàn tất, xác nhận state **vẫn là B**. Nếu A chưa bắt đầu do debounce, test không chứng minh hành vi với hai request mạng đang chờ.

**5. Callback token:**

```kotlin
val myGeneration = ++latestGeneration
client.searchNotes(q) { response ->
    viewModelScope.launch {
        if (myGeneration != latestGeneration) return@launch
        // Chỉ request còn hiệu lực được cập nhật state.
        publishResult(q, response)
    }
}
```

`publishResult` là hàm giả định của ViewModel. Việc kiểm tra diễn ra **trên main thread ngay trước ghi state**, không phải chỉ lúc gửi request. Nếu SDK hỗ trợ unregister/cancel, vẫn nên dùng để giải phóng tài nguyên.

**6. A→B→A:** kiểm tra **chỉ bằng text "A" là không đủ**: callback A phiên đầu có cùng text với A phiên mới, nhưng kết quả có thể đã lỗi thời. Generation `1/2/3` phân biệt từng lần request độc lập.

**7. Trống khác lỗi:** `Content("B", emptyList())` → “Không tìm thấy ghi chú phù hợp”; `Error("B", CONNECTION)` → “Mất kết nối; thử lại”. Không dùng item của A để giả lập kết quả B.

**8. Room:** có thể vẫn bị lỗi nếu repository ghi response A vào cùng bảng cache toàn cục với B. Phải **key theo query** (và user/filter liên quan), kiểm tra request generation/version tại commit, dùng transaction/revision cho bản ghi dữ liệu thật; không xóa sạch Room chỉ vì kết quả tìm kiếm thay đổi.

**9. Khóa ô nhập:** làm người dùng mất khả năng sửa từ khóa khi mạng chậm, không cần thiết cho search. Dùng `flatMapLatest`, debounce hợp lý và generation check khi callback cũ có thể hoàn tất.

**10. Hủy màn hình:** coroutine trong `viewModelScope` bị hủy khi ViewModel clear, Retrofit suspend thường hợp tác hủy; callback SDK cũ có thể vẫn đến và giữ tài nguyên, nên dùng token guard/unregister/cancel theo API. Không coi hủy request đọc UI là hủy tác vụ đồng bộ WorkManager đang chạy riêng.

**11. Test cases:** gửi A/B rồi deliver B→A; B trả `Error(CONNECTION)` rồi A trả success; xóa query khi A đang chờ; A→B trước 300 ms khiến A không gửi; A cũ trả sau A mới dùng generation ID; Compose nhận `query="B"` và `Content("A")` thì không render item A. Có thể bổ sung rời màn hình, pagination và cache Room.

## Ghi nhớ

**Thứ tự gửi request không bảo đảm thứ tự nhận response.** Với tìm kiếm ghi chú, UI phải tuân theo **ý định truy vấn mới nhất**, không phải kết quả HTTP hoàn tất sau cùng. Dùng `StateFlow + flatMapLatest` và cancellation hợp tác cho suspend API; với callback không bảo đảm hủy, thêm **generation ID** và kiểm tra ngay trước khi cập nhật state. Mỗi kết quả cần gắn query của nó; UI chỉ vẽ danh sách khớp từ khóa đang nhập.

Để chứng minh bản sửa đúng, tạo fake điều khiển response, **bắt đầu cả A và B rồi cho B trả trước A**, xác minh cuối cùng vẫn hiển thị B. Trong ứng dụng Room/WorkManager offline-first, còn cần giữ tính nhất quán ở **tầng dữ liệu**: một phản hồi cũ không được phép ghi đè cache hoặc bản ghi mới, và hủy tìm kiếm không đồng nghĩa hủy thao tác đồng bộ bền vững.

### Tài liệu tham khảo chính thức

- [Android Developers — Kotlin Flow trên Android](https://developer.android.com/kotlin/flow): thiết kế dòng dữ liệu bất đồng bộ và các toán tử Flow.
- [Android Developers — UI layer và UI state](https://developer.android.com/topic/architecture/ui-layer): state holder, ViewModel, unidirectional data flow và luồng trình bày.
- [Android Developers — Collect flows in a lifecycle-aware manner](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): `StateFlow` và cách quản lý việc thu thập dữ liệu theo vòng đời.
- [Kotlin — Asynchronous Flow](https://kotlinlang.org/docs/flow.html): `flatMapLatest`, hủy và toán tử chuyển đổi Flow.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): `CancellationException`, hủy hợp tác và `ensureActive`.
- [Kotlin — Coroutines test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, `StandardTestDispatcher`, thời gian ảo, `CompletableDeferred` trong test.
- [Android Developers — Test Jetpack Compose apps](https://developer.android.com/develop/ui/compose/testing): Compose UI testing và các assertion về phần tử hiển thị.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room là nguồn sự thật và WorkManager cho đồng bộ khi mất mạng.
- [Retrofit — Official project](https://square.github.io/retrofit/): API HTTP suspend và `Response<T>`.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/): kiểm thử request/response bằng HTTP server giả.
