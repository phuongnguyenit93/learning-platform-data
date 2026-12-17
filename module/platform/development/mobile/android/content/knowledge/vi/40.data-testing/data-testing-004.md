# Điều khiển máy chủ giả để phản hồi tìm kiếm về sai thứ tự

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Mô tả **race condition** khi người dùng gõ truy vấn tìm kiếm mới trước khi phản hồi của truy vấn cũ trở về.
2. Phân biệt **thứ tự gửi request**, **thứ tự server trả response**, **thứ tự coroutine hoàn thành** và **trạng thái cuối cùng của UI**.
3. Dùng **MockWebServer** với `Dispatcher` phân loại request theo tham số `q`, không phụ thuộc giả định các request luôn đến đúng thứ tự.
4. Dùng `CountDownLatch` để **giữ** response cũ, cho response mới hoàn tất trước rồi **giải phóng** response cũ, thay cho kiểm thử thời gian ngẫu nhiên.
5. Tách kiểm thử HTTP thật với MockWebServer khỏi kiểm thử logic coroutine bằng `runTest`, `StandardTestDispatcher` và `CompletableDeferred`.
6. Viết logic **latest-query-wins** với generation/request ID và/hoặc `flatMapLatest`, kể cả khi HTTP client hoặc một callback cũ không hủy kịp.
7. Kiểm tra **Loading / Empty / Content / Error** theo truy vấn tương ứng; phản hồi lỗi hoặc danh sách rỗng cũ không được che kết quả mới.
8. Giữ trạng thái tìm kiếm theo tài khoản khi A đăng xuất, B đăng nhập; không để response/cache của A hiện trên màn B.
9. Thiết kế kết quả từ Retrofit/Repository/Room/StateFlow để dữ liệu phản hồi sai thứ tự không làm bẩn bảng cache dùng chung.
10. Kiểm thử trong JVM và Android instrumentation với các giả định rõ ràng; tránh `Thread.sleep()`, test phụ thuộc tốc độ máy hoặc chạy mạng thật.
11. Dùng các ca kiểm thử tương tự để kiểm tra tìm kiếm có debounce, filter, phân trang, retry, timeout và chuyển màn hình.
12. Chứng minh bằng assertion rõ ràng rằng **phản hồi cũ thực sự đến sau** nhưng **UI cuối cùng thuộc truy vấn mới**.

## 1. Bài toán: hai truy vấn về sai thứ tự

Trong ứng dụng sổ tay Android bằng Kotlin và Jetpack Compose, người dùng tìm ghi chú trên màn **Tìm kiếm**. ViewModel kết hợp `StateFlow`, Repository truy vấn backend qua Retrofit/OkHttp; Room lưu ghi chú offline, WorkManager đồng bộ nền khi có mạng.

Bài học thuộc chương **Kiểm thử dữ liệu**, chủ đề trực tiếp là **“Điều khiển máy chủ giả để phản hồi tìm kiếm về sai thứ tự”**. Mục tiêu không chỉ giả lập một HTTP response, mà **chủ động gây ra điều kiện cạnh tranh có thể lặp lại** để xác nhận hành vi dữ liệu và UI.

Giả định tài khoản **A** có hai ghi chú:

| ID | Tiêu đề | Query khớp |
| --- | --- | --- |
| `N01` | “Flow và coroutine” | `flow` |
| `N02` | “Room database” | `room` |

Người dùng nhập “flow”, rồi nhanh chóng đổi thành “room”. Mô phỏng:

| Mốc | Hoạt động | Trạng thái đúng |
| --- | --- | --- |
| T0 | App gửi `GET /v1/notes/search?q=flow` | Loading cho **flow** |
| T1 | Server nhận `flow` nhưng **chưa trả** | Request cũ đang chờ |
| T2 | App gửi `GET /v1/notes/search?q=room` | Loading cho **room** |
| T3 | Server trả **room**: danh sách [N02] | UI hiển thị N02 |
| T4 | Server trả **flow**: danh sách [N01] | UI **vẫn hiển thị N02** |

**Điều kiện vượt qua bài test:** tại T4, từ khóa hiện tại là `room`, kết quả trên màn thuộc `room`; N01 không được “bật lại” chỉ vì response `flow` đến sau.

### Sai lầm cần tái hiện

Một ViewModel chưa chống race có thể làm thế này:

```kotlin
// SAI — hai coroutine hoàn tất theo thời gian mạng bất kỳ.
fun search(query: String) {
    viewModelScope.launch {
        val hits = repository.search(query)
        _results.value = hits
    }
}
```

Khi response `flow` về muộn, coroutine cũ vẫn gán N01 vào `_results`, ghi đè N02. **Response đến sau không có nghĩa nó phù hợp với ý định mới nhất của người dùng.**

## 2. Ba thứ tự cần phân biệt

| Thứ tự | Định nghĩa | Có thể khác nhau không? |
| --- | --- | --- |
| **Intent order** | Người dùng nhập/chọn truy vấn trước sau | Có thứ tự xác định trong màn hình |
| **Request arrival order** | HTTP request tới MockWebServer/backend | Có thể khác do debounce, thread, cache |
| **Response completion order** | Body/Retrofit call hoàn tất và coroutine tiếp tục | Có thể đảo với request order |
| **State commit order** | Repository/ViewModel cập nhật kết quả UI/cache | **Phải tuân thủ chính sách hiển thị** |

Trong bài này, **latest-query-wins** nghĩa là trạng thái UI chỉ phản ánh **truy vấn hiện đang có hiệu lực** chứ không phải “response nào hoàn thành cuối”.

Chính sách khác, như *merge all results*, có thể phù hợp tải nhiều trang hoặc nhiều nguồn dữ liệu, nhưng không phải hành vi mong muốn cho **một ô tìm kiếm thay đổi liên tục**.

## 3. Sơ đồ luồng gây lỗi

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as ViewModel
    participant HTTP as HTTP client
    participant M as MockWebServer
    participant UI as Compose

    U->>VM: query = flow
    VM->>HTTP: GET search?q=flow
    HTTP->>M: Request flow
    Note over M: Giữ response flow
    U->>VM: query = room
    VM->>HTTP: GET search?q=room
    HTTP->>M: Request room
    M-->>HTTP: 200 [N02] cho room
    HTTP-->>VM: Kết quả room
    VM-->>UI: Render N02
    Note over M: Cho phép response flow về
    M-->>HTTP: 200 [N01] cho flow
    HTTP-->>VM: Kết quả flow cũ
    VM-->>UI: BỎ QUA nếu query hiện tại là room
```

**Hai điều cần chứng minh tách biệt:**

1. **Fixture server tạo thứ tự đảo thật:** `room` nhận HTTP response trước `flow`.
2. **Client không lộ stale result:** sau khi `flow` về, UI vẫn hiển thị `room`.

Một test chỉ enqueue hai JSON rồi nhìn kết quả cuối không chứng minh yêu cầu (1). Một test chỉ quan sát `responseCode=200` không chứng minh yêu cầu (2).

## 4. Điều kiện kiểm thử rõ ràng

Mọi ví dụ dùng dữ liệu **giả**, không truy cập server sản phẩm:

```text
Account: A

Request OLD: GET /v1/notes/search?q=flow
Response OLD (trả cuối): 200
  {"items":[{"id":"N01","title":"Flow và coroutine"}]}

Request NEW: GET /v1/notes/search?q=room
Response NEW (trả trước): 200
  {"items":[{"id":"N02","title":"Room database"}]}

Expected UI after NEW: Content(query="room", items=[N02])
Expected UI after OLD: Content(query="room", items=[N02])
```

Chúng ta không phụ thuộc thứ tự thứ tự map requests trong hàng đợi server. Khi có nhiều kết nối hoặc coroutine chạy song song, HTTP request có thể đến khác với `launch()` trên test thread. Vì vậy server **phân nhánh theo query**, không đếm “request thứ nhất, request thứ hai” một cách mù quáng.

## 5. Tại sao dùng MockWebServer?

**MockWebServer** là một HTTP server chạy cục bộ trong môi trường test. Nó cho phép:

- Gửi response tùy chỉnh về HTTP status, header, JSON body.
- Quan sát `RecordedRequest` (method, path, query, headers).
- Dùng `Dispatcher` trả response theo request thay vì queue tuần tự.
- Chặn/giải phóng response ở đúng điểm kiểm thử.
- Mô phỏng error, body chậm, retry, timeout, disconnect.
- Chạy test không cần truy cập backend thật, không phát sinh dữ liệu production.

### So sánh các cách giả lập

| Cách | Phù hợp | Nhược điểm khi test sai thứ tự |
| --- | --- | --- |
| MockWebServer `enqueue()` | Chuỗi HTTP đơn giản một request tại một thời điểm | Dễ gán sai response khi hai request tới không theo thứ tự dự kiến |
| MockWebServer `Dispatcher` | Xử lý theo path/query/HTTP method | Cần đồng bộ rõ khi muốn giữ response |
| `MockResponse.setBodyDelay()` | Giả lập body chậm tương đối | Dùng đồng hồ thực, có thể flaky nếu chỉ `sleep()` rồi assert |
| Fake Repository + `CompletableDeferred` | Unit test thứ tự hoàn tất của coroutine | **Không** chứng minh HTTP thật đã gửi/parse request đúng |
| `runTest` / TestScheduler | Điều khiển coroutine `delay()`, debounce, scheduler | **Không điều khiển thời gian của network/socket thật** |
| Kiểm thử backend staging | Kiểm business contract thực | Khó ép race lặp lại; không lý tưởng để điều khiển thứ tự từng byte |

**Chiến lược của bài:** dùng **hai tầng**. MockWebServer chứng minh mạng có thể trả sai thứ tự; fake `CompletableDeferred` chứng minh ViewModel/Repository bỏ response không còn hợp lệ. Có thể bổ sung một integration test kết hợp cả hai sau khi cấu trúc code đã rõ.

## 6. Dependencies và phạm vi phiên bản

Với dự án Kotlin/Android dùng version catalog, thường cần:

```kotlin
dependencies {
    // Code chạy của ứng dụng.
    implementation(libs.retrofit)
    implementation(libs.retrofit.converter.gson)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)

    // JVM unit tests.
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)

    // Test instrumented nếu thật sự cần quan sát Compose/Room.
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
```

`libs.*` là **bí danh version catalog minh họa**; dự án cần khai báo trong `libs.versions.toml` theo phiên bản Retrofit, OkHttp, coroutines, AndroidX và Compose đang sử dụng. Không copy vào project không có aliases rồi kỳ vọng Gradle build thành công.

Các đoạn `okhttp3.mockwebserver.*` bên dưới dùng **API của MockWebServer 4.x**. Nhánh MockWebServer 5.x có namespace/kiểu `mockwebserver3` và cấu trúc builder khác; khi nâng phiên bản phải đổi imports/constructor theo API thực, không trộn 4.x và 5.x.

### Không sửa file Gradle trong bài STEP 4

Đây là **bài Knowledge Markdown**, không phải yêu cầu chạy unit test hoặc chỉnh source project. Ví dụ chỉ minh họa cấu hình cần thiết; QA chuyên môn/build sẽ thực hiện ở giai đoạn sau.

## 7. API tìm kiếm qua Retrofit

Một contract HTTP đủ nhỏ để test thứ tự:

```kotlin
import retrofit2.http.GET
import retrofit2.http.Query

data class NoteHit(
    val id: String,
    val title: String
)

data class SearchPayload(
    val items: List<NoteHit>
)

interface NotesSearchApi {
    @GET("v1/notes/search")
    suspend fun search(
        @Query("q") query: String
    ): SearchPayload
}
```

`@Query("q")` để Retrofit/OkHttp encode query parameter; đừng tự nối URL `"/search?q=$query"` vì dấu %, &, ?, ký tự tiếng Việt và khoảng trắng có thể gây lỗi.

### Backend thật phải có auth

Ví dụ contract chưa đưa `Authorization` vào interface để fixture MockWebServer tập trung vào **thứ tự**. Trong sản phẩm, OkHttp interceptor hoặc cơ chế auth riêng phải gắn access token đúng phiên, backend kiểm account A/B và quyền với từng ghi chú. Không dùng `accountId=A` do client tự truyền như bằng chứng phân quyền.

### Dữ liệu trả về

```json
{
  "items": [
    { "id": "N02", "title": "Room database" }
  ]
}
```

Nên tránh mock chứa trường dư mà ứng dụng không dùng: test này không cần tạo nguyên `NoteEntity`, attachment hay session secret.

## 8. Gateway/Repository tách với UI

Dùng một interface để chạy cùng logic tìm kiếm với server thật hoặc fake trong unit test:

```kotlin
interface SearchGateway {
    suspend fun fetch(
        accountId: String,
        query: String
    ): List<NoteHit>
}
```

Adapter Retrofit đơn giản:

```kotlin
class RetrofitSearchGateway(
    private val api: NotesSearchApi
) : SearchGateway {
    override suspend fun fetch(
        accountId: String,
        query: String
    ): List<NoteHit> =
        api.search(query).items
}
```

**Đây là adapter giản lược cho test:** `accountId` chưa được dùng để tạo token trong ví dụ. Trong production, Repository phải kiểm session và lấy token của **đúng account** theo chính sách, không đưa kết quả của A vào UI B. Backend phải thực thi phân quyền.

### Phân biệt dữ liệu business và kết quả search

`NoteHit` chỉ chứa trường hiển thị của kết quả tìm kiếm. Nó không phải ghi chú Room đầy đủ, và một lần trả kết quả search không tự cho phép ghi đè dữ liệu canonical trong database.

## 9. Thiết kế UI state có query và account

Không dùng `List<NoteHit>` đơn độc làm state; cần biết danh sách thuộc **truy vấn nào** và **phiên nào**.

```kotlin
sealed interface SearchUiState {
    data object Idle : SearchUiState
    data object SignedOut : SearchUiState

    data class Loading(
        val accountId: String,
        val query: String
    ) : SearchUiState

    data class Content(
        val accountId: String,
        val query: String,
        val items: List<NoteHit>
    ) : SearchUiState

    data class Empty(
        val accountId: String,
        val query: String
    ) : SearchUiState

    data class Error(
        val accountId: String,
        val query: String,
        val kind: SearchErrorKind
    ) : SearchUiState
}

enum class SearchErrorKind {
    NETWORK, UNAUTHORIZED, UNKNOWN
}
```

Đường UI sẽ phân biệt:

- `Idle`: chưa có truy vấn hợp lệ.
- `Loading("room")`: đang tìm đúng query mới.
- `Content("room", [N02])`: dữ liệu mới có kết quả.
- `Empty("room")`: server trả danh sách rỗng cho query hiện tại.
- `Error("room")`: query hiện tại gặp lỗi; không lấy error cũ thay thế.
- `SignedOut`: kết quả account trước không được render.

Không hiển thị raw HTTP error body/exception (có thể chứa snippet riêng tư hoặc token) trong `SearchUiState.Error`. Map lỗi sang enum chẩn đoán an toàn.

## 10. Bug cố ý: response cũ ghi đè response mới

Một class sai để làm đối chứng:

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class BrokenSearchController(
    private val gateway: SearchGateway,
    private val scope: CoroutineScope
) {
    private val mutableState =
        MutableStateFlow<SearchUiState>(SearchUiState.Idle)

    val state = mutableState.asStateFlow()

    fun submit(accountId: String, query: String) {
        mutableState.value =
            SearchUiState.Loading(accountId, query)

        scope.launch {
            val results = gateway.fetch(accountId, query)

            mutableState.value =
                if (results.isEmpty()) {
                    SearchUiState.Empty(accountId, query)
                } else {
                    SearchUiState.Content(
                        accountId,
                        query,
                        results
                    )
                }
        }
    }
}
```

Nếu gọi:

```text
submit(A, "flow")
submit(A, "room")
response("room") -> Content(A, "room", [N02])
response("flow") -> Content(A, "flow", [N01])  // SAI
```

thì test phải **đỏ**, rồi dùng logic có generation để làm test **xanh**. Không sửa test bằng cách chỉ tăng `delay` cho query mới, vì sẽ che bug thay vì sửa.

## 11. Chống stale response bằng request generation

Một cách đơn giản, rõ ràng là mỗi ý định tìm kiếm mới nhận một **generation** tăng dần. Response chỉ được commit nếu generation và account còn trùng với request đang hoạt động.

Mẫu lớp điều phối có thể test trên JVM:

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class SearchCoordinator(
    private val gateway: SearchGateway,
    private val scope: CoroutineScope
) {
    private val gate = Any()
    private var generation: Long = 0L
    private var activeAccount: String? = null

    private val mutableState =
        MutableStateFlow<SearchUiState>(SearchUiState.SignedOut)

    val state = mutableState.asStateFlow()

    fun activateAccount(accountId: String?) {
        synchronized(gate) {
            activeAccount = accountId
            ++generation
            mutableState.value =
                if (accountId == null) {
                    SearchUiState.SignedOut
                } else {
                    SearchUiState.Idle
                }
        }
    }

    fun submit(rawQuery: String) {
        val query = rawQuery.trim()

        val request = synchronized(gate) {
            ++generation
            val account = activeAccount

            when {
                account == null -> {
                    mutableState.value = SearchUiState.SignedOut
                    null
                }

                query.isEmpty() -> {
                    mutableState.value = SearchUiState.Idle
                    null
                }

                else -> {
                    mutableState.value =
                        SearchUiState.Loading(account, query)

                    Request(
                        accountId = account,
                        query = query,
                        generation = generation
                    )
                }
            }
        }

        if (request == null) return

        scope.launch {
            try {
                val hits = gateway.fetch(
                    request.accountId,
                    request.query
                )

                commitIfCurrent(request) {
                    if (hits.isEmpty()) {
                        SearchUiState.Empty(
                            request.accountId,
                            request.query
                        )
                    } else {
                        SearchUiState.Content(
                            request.accountId,
                            request.query,
                            hits
                        )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                commitIfCurrent(request) {
                    SearchUiState.Error(
                        request.accountId,
                        request.query,
                        SearchErrorKind.NETWORK
                    )
                }
            }
        }
    }

    private inline fun commitIfCurrent(
        request: Request,
        newState: () -> SearchUiState
    ) {
        synchronized(gate) {
            if (
                generation == request.generation &&
                activeAccount == request.accountId
            ) {
                mutableState.value = newState()
            }
        }
    }

    private data class Request(
        val accountId: String,
        val query: String,
        val generation: Long
    )
}
```

### Những chi tiết không nên bỏ qua

- `generation` tăng **ngay khi người dùng thay query**, trước network call; clear/signed out cũng tăng.
- `commitIfCurrent()` kiểm và gán state **trong cùng khóa**: không có khoảng race giữa kiểm generation và gán kết quả.
- Mỗi result/error đều có query và account, giúp test/assertion chính xác.
- Một response thuộc A không được commit nếu `activeAccount` đã đổi B, dù query giống hệt.
- `CancellationException` phải được ném lại, không biến hủy coroutine thành lỗi UI.
- Class minh họa **không hủy HTTP request cũ**, để test thấy response cũ thực sự đến và bị bỏ. Trong production có thể thêm hủy để tiết kiệm tài nguyên, nhưng phải giữ guard ở các điểm cập nhật dữ liệu dễ bị race.
- `synchronized` dùng với các đoạn cực ngắn, **không thực hiện network hoặc hàm suspend trong lock**.
- `SearchErrorKind.NETWORK` là mapping tối giản; production tách unauthorized/timeout/server 5xx để UX phù hợp.

### Vì sao không chỉ kiểm query string?

Nếu người dùng nhập `room`, xóa rồi lại nhập `room`, hai request có **cùng query** nhưng khác generation. Response cũ có thể đến sau một thay đổi filter/sort, session hoặc refresh. Request generation tránh việc dùng duy nhất string làm danh tính request.

## 12. Điều kiện nghiệm thu cho generation

Giả sử:

```text
Generation 10: submit("flow") -> server giữ response
Generation 11: submit("room") -> server trả N02
Current generation = 11
Response 11 -> COMMIT Content(room, N02)
Response 10 -> DISCARD (10 != 11)
```

Nếu query mới trả Empty hoặc Error thì **đó vẫn là kết quả của truy vấn đang có hiệu lực**. Không được hồi sinh Content("flow") sau đó, vì response cũ không còn phù hợp.

**Điều kiện cần chứng minh bằng test:** không chỉ có N02 cuối cùng, mà đã tạo ra **cả hai completion** theo thứ tự có chủ đích; nếu request `flow` vô tình chưa bao giờ gửi, test sẽ không chứng minh xử lý stale response.


## 13. Fake Repository có thể “mở van” response theo ý test

Để kiểm logic `SearchCoordinator` mà không chờ HTTP, dùng `CompletableDeferred` làm cổng cho từng query. Test sẽ tự quyết lúc nào một request được trả kết quả.

```kotlin
import kotlinx.coroutines.CompletableDeferred
import java.io.IOException

class ControlledSearchGateway : SearchGateway {
    private val pending = mutableMapOf<
        Pair<String, String>,
        CompletableDeferred<List<NoteHit>>
    >()

    private fun gateFor(
        accountId: String,
        query: String
    ): CompletableDeferred<List<NoteHit>> =
        pending.getOrPut(accountId to query) {
            CompletableDeferred()
        }

    override suspend fun fetch(
        accountId: String,
        query: String
    ): List<NoteHit> =
        gateFor(accountId, query).await()

    fun succeed(
        accountId: String,
        query: String,
        items: List<NoteHit>
    ) {
        check(gateFor(accountId, query).complete(items)) {
            "Response đã được hoàn tất một lần"
        }
    }

    fun fail(
        accountId: String,
        query: String
    ) {
        check(
            gateFor(accountId, query)
                .completeExceptionally(IOException("test failure"))
        )
    }
}
```

**Giới hạn của fake:** một `(accountId, query)` có đúng **một** deferred. Nếu cần test **hai lần cùng query** (ví dụ refresh `room` hai lần) hãy nâng fake thành một hàng đợi deferred theo `requestId`; không tái dùng `CompletableDeferred` đã hoàn thành và nghĩ đó là response mới.

Trong test với `runTest`, mọi truy cập map của fake được thực hiện sau `runCurrent()` trên cùng test scheduler; nếu fake dùng từ nhiều real threads thì cần `ConcurrentHashMap` hoặc khóa đồng bộ.

## 14. Unit test: query mới thắng dù query cũ hoàn tất cuối cùng

Đây là test trung tâm, không cần Android emulator hay Internet:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchCoordinatorOrderTest {

    @Test
    fun lateFlowResponseMustNotOverwriteRoom() = runTest {
        val fake = ControlledSearchGateway()
        val search = SearchCoordinator(
            gateway = fake,
            scope = backgroundScope
        )

        search.activateAccount("A")

        // Request 1 được tạo trước, nhưng bị giữ lại.
        search.submit("flow")
        runCurrent()

        assertEquals(
            SearchUiState.Loading("A", "flow"),
            search.state.value
        )

        // Request 2 là ý định mới nhất.
        search.submit("room")
        runCurrent()

        assertEquals(
            SearchUiState.Loading("A", "room"),
            search.state.value
        )

        fake.succeed(
            "A",
            "room",
            listOf(NoteHit("N02", "Room database"))
        )
        runCurrent()

        val expected = SearchUiState.Content(
            accountId = "A",
            query = "room",
            items = listOf(NoteHit("N02", "Room database"))
        )

        assertEquals(expected, search.state.value)

        // Giải phóng response "flow" sau response "room".
        fake.succeed(
            "A",
            "flow",
            listOf(NoteHit("N01", "Flow và coroutine"))
        )
        runCurrent()

        // N01 cũ không được phép đè N02.
        assertEquals(expected, search.state.value)
    }
}
```

**Vì sao test deterministic?** Không có `Thread.sleep()`. `runCurrent()` điều khiển lúc các coroutine đã được lên lịch bắt đầu/resume. `CompletableDeferred.complete()` điều khiển thời điểm response của từng query. Test thực sự ép `room` hoàn tất trước `flow`.

### Chạy cùng test với BrokenSearchController

Nếu thay class điều phối bằng `BrokenSearchController` ở mục 10, assertion cuối sẽ thấy `Content("flow", [N01])` và **thất bại**. Đây là kiểm thử hồi quy có giá trị: nó chứng minh test có khả năng phát hiện lỗi mong muốn.

### Không nhầm `runCurrent()` và `advanceUntilIdle()`

- `runCurrent()` chạy các coroutine đang được xếp lịch ở **thời điểm ảo hiện tại**.
- `advanceUntilIdle()` chạy đến khi scheduler không còn việc pending theo logic test; nó có thể tự tiến qua những `delay()`.
- Khi fake còn một `CompletableDeferred` chưa hoàn thành, không có timer nào có thể “tự biến” nó thành response. Test phải gọi `succeed()` rõ ràng.
- Dùng một `TestCoroutineScheduler` chung cho các `TestDispatcher` trong cùng test.

## 15. Unit test: Error cũ không che Content mới

Sai thứ tự không chỉ với response 200. Một HTTP 503 hoặc timeout của query cũ có thể khiến UI hiển thị lỗi mặc dù query mới đã có kết quả.

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchErrorOrderTest {

    @Test
    fun staleFlowErrorDoesNotReplaceRoomContent() = runTest {
        val fake = ControlledSearchGateway()
        val search = SearchCoordinator(fake, backgroundScope)

        search.activateAccount("A")
        search.submit("flow")
        runCurrent()

        search.submit("room")
        runCurrent()

        fake.succeed(
            "A", "room",
            listOf(NoteHit("N02", "Room database"))
        )
        runCurrent()

        val roomState = search.state.value

        // Request cũ về bằng lỗi.
        fake.fail("A", "flow")
        runCurrent()

        assertEquals(roomState, search.state.value)
    }
}
```

Thử tương tự với:

- `flow` trả **danh sách rỗng** sau `room`: không chuyển UI thành Empty(flow).
- `flow` trả **401** sau B đã login: không hiển thị lỗi chứa thông tin phiên A hoặc tự logout B.
- `flow` trả response sau khi người dùng đã xóa ô tìm kiếm: UI vẫn Idle.
- Hai response của cùng từ khóa nhưng filter khác: phải so generation/filter, không chỉ query.

## 16. Test account switch: response của A đến sau khi B đăng nhập

Ứng dụng sổ tay có thể cho phép A và B lần lượt đăng nhập trên cùng máy. Server response thuộc A không được hiện khi ViewModel của B còn sống.

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchAccountSwitchTest {

    @Test
    fun aResponseCannotEnterBSignedInScreen() = runTest {
        val fake = ControlledSearchGateway()
        val search = SearchCoordinator(fake, backgroundScope)

        search.activateAccount("A")
        search.submit("room")
        runCurrent()

        // A rời phiên, B đăng nhập và tìm cùng từ khóa.
        search.activateAccount("B")
        search.submit("room")
        runCurrent()

        fake.succeed(
            "B", "room",
            listOf(NoteHit("B-N02", "Room của B"))
        )
        runCurrent()

        val expected = SearchUiState.Content(
            "B",
            "room",
            listOf(NoteHit("B-N02", "Room của B"))
        )
        assertEquals(expected, search.state.value)

        fake.succeed(
            "A", "room",
            listOf(NoteHit("N02", "Room database của A"))
        )
        runCurrent()

        assertEquals(expected, search.state.value)
    }

    @Test
    fun signedOutInvalidatesAllOldResponses() = runTest {
        val fake = ControlledSearchGateway()
        val search = SearchCoordinator(fake, backgroundScope)

        search.activateAccount("A")
        search.submit("flow")
        runCurrent()

        search.activateAccount(null)
        assertEquals(SearchUiState.SignedOut, search.state.value)

        fake.succeed("A", "flow", listOf(NoteHit("N01", "Flow")))
        runCurrent()

        assertEquals(SearchUiState.SignedOut, search.state.value)
    }
}
```

**Điều test chứng minh:** khóa account + generation ngăn kết quả A ghi vào StateFlow của B. Nó **chưa** chứng minh backend đã chặn B đọc N01 của A; API server vẫn cần xác thực token B và filter dữ liệu theo account.

## 17. MockWebServer Dispatcher: trả JSON dựa trên query

Ở tầng HTTP, chọn API **MockWebServer 4.x** với `okhttp3.mockwebserver.Dispatcher` và `RecordedRequest`.

```kotlin
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.RecordedRequest
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class ReverseSearchDispatcher : Dispatcher() {
    val oldArrived = CountDownLatch(1)
    val releaseOld = CountDownLatch(1)
    val newArrived = CountDownLatch(1)

    override fun dispatch(
        request: RecordedRequest
    ): MockResponse {
        if (
            request.method != "GET" ||
            request.requestUrl?.encodedPath != "/v1/notes/search"
        ) {
            return MockResponse().setResponseCode(404)
        }

        return when (request.requestUrl?.queryParameter("q")) {
            "flow" -> {
                oldArrived.countDown()

                val released = releaseOld.await(
                    10,
                    TimeUnit.SECONDS
                )

                if (!released) {
                    MockResponse()
                        .setResponseCode(504)
                        .setBody("""{"error":"test timeout"}""")
                } else {
                    jsonOk(
                        """{"items":[{"id":"N01","title":"Flow và coroutine"}]}"""
                    )
                }
            }

            "room" -> {
                newArrived.countDown()
                jsonOk(
                    """{"items":[{"id":"N02","title":"Room database"}]}"""
                )
            }

            else -> MockResponse()
                .setResponseCode(400)
                .setBody("""{"error":"unknown query"}""")
        }
    }

    private fun jsonOk(body: String): MockResponse =
        MockResponse()
            .setResponseCode(200)
            .setHeader(
                "Content-Type",
                "application/json; charset=utf-8"
            )
            .setBody(body)
}
```

### Tại sao dùng latch?

- `oldArrived.countDown()` xác nhận server **đã nhận** request flow.
- `releaseOld.await()` giữ response flow cho đến khi test cho phép.
- Request room không chờ flow và trả JSON N02.
- Sau khi client đã nhận room, test gọi `releaseOld.countDown()`; server mới trả JSON N01.

**Không dùng `Thread.sleep()` để chọn thứ tự.** Latch là một cổng đồng bộ, không phải đoán “máy server chắc xử lý xong sau 300ms”.

### Vì sao timeout trong latch?

Một test bị lỗi trước khi release có thể khiến server giữ thread và `shutdown()` treo. `await(10, SECONDS)` và khối `finally` ở test giúp tránh giữ server vô hạn. Các con số timeout là **giới hạn an toàn thực**, không phải timing dùng để chứng minh thứ tự.

### Không dùng FIFO khi có request song song

Nếu chỉ:

```kotlin
server.enqueue(responseForFlow)
server.enqueue(responseForRoom)
```

thì response được gán theo thứ tự request **đến server**, chưa chắc theo ý định người dùng. `Dispatcher` nhận `RecordedRequest` nên có thể chọn response từ **query thực**, giữ case test ổn định khi thread scheduling thay đổi.

## 18. HTTP test: chứng minh response room tới trước response flow

Tầng này dùng **Retrofit thật** gọi server cục bộ, nhưng không cần Android UI:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class ReverseOrderHttpTest {

    @Test
    fun serverDeliversNewResponseBeforeOldResponse() = runBlocking {
        val server = MockWebServer()
        val dispatcher = ReverseSearchDispatcher()

        server.dispatcher = dispatcher
        server.start()

        try {
            val api = Retrofit.Builder()
                .baseUrl(server.url("/"))
                .addConverterFactory(GsonConverterFactory.create())
                .build()
                .create(NotesSearchApi::class.java)

            val old = async(Dispatchers.IO) {
                api.search("flow")
            }

            // Chắc chắn flow đã đến server và đang bị giữ.
            assertTrue(
                dispatcher.oldArrived.await(
                    5, TimeUnit.SECONDS
                )
            )

            val newest = async(Dispatchers.IO) {
                api.search("room")
            }

            assertTrue(
                dispatcher.newArrived.await(
                    5, TimeUnit.SECONDS
                )
            )

            val room = withTimeout(5_000) {
                newest.await()
            }
            assertEquals("N02", room.items.single().id)

            // Chưa release flow nên không thể hoàn tất trước room.
            assertFalse(old.isCompleted)

            dispatcher.releaseOld.countDown()

            val flow = withTimeout(5_000) {
                old.await()
            }
            assertEquals("N01", flow.items.single().id)

            // Kiểm request đã thực sự gửi đúng query.
            val first = server.takeRequest(
                5, TimeUnit.SECONDS
            )
            val second = server.takeRequest(
                5, TimeUnit.SECONDS
            )
            assertNotNull(first)
            assertNotNull(second)

            val queries = listOfNotNull(
                first?.requestUrl?.queryParameter("q"),
                second?.requestUrl?.queryParameter("q")
            )
            assertEquals(
                setOf("flow", "room"),
                queries.toSet()
            )
        } finally {
            // Kể cả assertion lỗi, phải mở latch để server
            // không giữ thread khi shutdown.
            dispatcher.releaseOld.countDown()
            server.shutdown()
        }
    }
}
```

**Test này chứng minh HTTP server thật có thể trả response cho query mới trước query cũ.** Nó **không tự chứng minh** UI latest-query-wins; test ở mục 14–16 kiểm điều đó. Hai lớp bổ sung nhau.

### Vì sao dùng `runBlocking` mà không phải `runTest` ở test HTTP?

OkHttp/Retrofit thực dùng **socket và thread pool ngoài TestCoroutineScheduler**. `runTest` chỉ điều khiển các coroutine dùng TestDispatcher và delay ảo; nó **không làm socket nhanh hơn** hoặc tự giải phóng CountDownLatch. Test HTTP dùng `runBlocking`, `Dispatchers.IO` và timeout thực giới hạn, rồi chủ động mở latch.

Đặc biệt **không gọi `advanceUntilIdle()` để chờ response HTTP mà server đang giữ**: scheduler ảo không mở được `releaseOld`.

## 19. Thêm một integration test từ HTTP đến SearchCoordinator

Nếu muốn một test đầy đủ hơn, dùng cùng `ReverseSearchDispatcher`:

1. Tạo Retrofit `NotesSearchApi` trỏ vào `server.url("/")`.
2. Dựng `RetrofitSearchGateway(api)` và `SearchCoordinator(gateway, scope)`.
3. `activateAccount("A")`, `submit("flow")`, đợi `oldArrived`.
4. `submit("room")`, đợi `newArrived`.
5. Dùng `state.first { it is Content && it.query == "room" }` trong một coroutine có timeout, assert N02.
6. Mở `releaseOld`, đợi đường HTTP cũ thực sự hoàn tất rồi assert state **vẫn** Content(room, N02).
7. `finally` hủy test scope, mở latch và shutdown server.

### Cảnh báo race trong chính bài test

Nếu test mở latch rồi **assert ngay lập tức**, nó có thể đọc state trước khi coroutine cũ kịp chạy. Để test đáng tin, cần một tín hiệu completion ở **ranh giới bạn đang muốn quan sát**.

Ví dụ thêm một gateway decorator test-only đếm các call đã hoàn tất và `CompletableDeferred<Unit>` báo khi `fetch("flow")` đã trả; tuy nhiên completion của fetch vẫn có thể xảy ra **trước** `commitIfCurrent()` của coordinator. Muốn khẳng định “commit attempt đã xử lý xong”, nên có một hook/test observer tại điểm commit/discard hoặc chạy coordinator trên một dispatcher tuần tự đã kiểm soát, thay vì chỉ nhìn completion của network callback.

**Không đánh đổi độ tin cậy test bằng `delay(100)` rồi hy vọng coroutine đã chạy.** Hai test tách biệt (HTTP ordering và deterministic state) thường dễ duy trì và ít flaky hơn một test mọi thứ cùng lúc.

## 20. FlatMapLatest: phương án xử lý query bằng Flow

Trong ứng dụng Compose dùng StateFlow, có thể biểu diễn mọi truy vấn dưới dạng `Flow<String>` và dùng `flatMapLatest` để **hủy tìm kiếm trước** khi truy vấn mới có hiệu lực.

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
fun searchStates(
    queries: Flow<String>,
    accountId: String,
    gateway: SearchGateway
): Flow<SearchUiState> =
    queries
        .map { it.trim() }
        .debounce(250)
        .distinctUntilChanged()
        .flatMapLatest { query ->
            if (query.isBlank()) {
                flowOf<SearchUiState>(SearchUiState.Idle)
            } else {
                flow<SearchUiState> {
                    emit(SearchUiState.Loading(accountId, query))

                    val hits = gateway.fetch(accountId, query)
                    emit(
                        if (hits.isEmpty()) {
                            SearchUiState.Empty(accountId, query)
                        } else {
                            SearchUiState.Content(
                                accountId,
                                query,
                                hits
                            )
                        }
                    )
                }.catch { error ->
                    if (error is CancellationException) {
                        throw error
                    }
                    emit(
                        SearchUiState.Error(
                            accountId,
                            query,
                            SearchErrorKind.NETWORK
                        )
                    )
                }
            }
        }
```

**Cơ chế:** khi Flow phát query mới, `flatMapLatest` hủy block tìm kiếm query cũ rồi collect block mới. Với Retrofit suspend API chuẩn, cancellation thường truyền xuống OkHttp call, giúp tránh request thừa.

### Giới hạn cần hiểu

- Một HTTP request đã nhận ở server có thể vẫn xử lý dù client hủy, tùy giao thức và backend.
- Callback adapter do lập trình viên tự tạo có thể **không tuân thủ cancellation** hoặc ghi DB ngoài scope đã hủy.
- `flatMapLatest` chỉ ngăn emission đến downstream Flow được collect đúng cấu trúc; nó không tự rollback side effect ghi Room/analytics xảy ra trước đó ở một coroutine khác.
- Khi account đổi, phải **đổi Flow owner/session**, không chỉ `flatMapLatest` trên query; kết quả A không được rơi vào StateFlow của B.
- Debounce cố ý trì hoãn phát query mới. Trong 250ms đang chờ, UI có thể còn hiển thị dữ liệu query trước **nếu không tự che theo ô input hiện tại**.

### Chọn một chiến lược chính cho project

- Với luồng query chuẩn, `debounce + distinctUntilChanged + flatMapLatest` là mô hình gọn.
- Với callback không hủy được, nhiều nguồn cùng ghi cache hoặc cần chứng minh **stale completion không commit**, dùng **request generation guard** ở điểm side effect.
- Có thể phối hợp cả hai: cancellation để tiết kiệm mạng, generation/owner guard để giữ đúng dữ liệu.

## 21. Unit test debounce bằng đồng hồ ảo

Thao tác gõ nhanh nên không làm backend nhận một request cho mỗi ký tự. Test với `kotlinx-coroutines-test` có thể điều khiển debounce mà không chờ thời gian thật:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class, FlowPreview::class)
class DebounceSearchTest {

    @Test
    fun rapidInputTriggersOnlyLatestAfter250ms() = runTest {
        val input = MutableStateFlow("")
        val observed = mutableListOf<String>()

        val job = backgroundScope.launch {
            input
                .debounce(250)
                .collect { observed += it }
        }
        runCurrent()

        input.value = "f"
        runCurrent()
        advanceTimeBy(100)
        runCurrent()

        input.value = "fl"
        runCurrent()
        advanceTimeBy(100)
        runCurrent()

        input.value = "flow"
        runCurrent()
        advanceTimeBy(249)
        runCurrent()

        assertEquals(emptyList<String>(), observed)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("flow"), observed)

        job.cancel()
    }
}
```

**Chú ý:** trong ví dụ, state input ban đầu là chuỗi rỗng, nhưng emission đầu tiên cũng qua debounce và bị “f” thay thế khi test gọi `runCurrent()` kịp thời. Nếu dự án đặt `filter { it.isNotBlank() }` hoặc dùng SharedFlow thay StateFlow, timeline sẽ khác; viết assertion theo contract đã chọn.

### Debounce không giải quyết việc server trả sai thứ tự

Nếu network call đã bắt đầu trước khi user nhập lại (ví dụ sau 250ms), response cũ vẫn có thể về muộn. Cần `flatMapLatest` hoặc generation guard. **Debounce giảm số request, không phải cơ chế chống mọi stale response.**

## 22. Compose UI: không hiển thị kết quả không khớp text mới

Một sai sót UX khác: user đã gõ “room”, debounce chưa phát, nhưng Composable vẫn đang hiển thị Content("flow"). Có thể che ngay dữ liệu cũ khi input khác query của state.

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SearchNotesContent(
    input: String,
    onInputChange: (String) -> Unit,
    currentAccountId: String?,
    state: SearchUiState
) {
    val normalized = input.trim()

    Column {
        OutlinedTextField(
            value = input,
            onValueChange = onInputChange,
            label = { Text("Tìm ghi chú") }
        )

        val stateAccount = when (state) {
            is SearchUiState.Loading -> state.accountId
            is SearchUiState.Content -> state.accountId
            is SearchUiState.Empty -> state.accountId
            is SearchUiState.Error -> state.accountId
            else -> null
        }

        val stateQuery = when (state) {
            is SearchUiState.Loading -> state.query
            is SearchUiState.Content -> state.query
            is SearchUiState.Empty -> state.query
            is SearchUiState.Error -> state.query
            else -> null
        }

        if (currentAccountId == null) {
            Text("Đăng nhập để tìm ghi chú.")
        } else if (normalized.isEmpty()) {
            // Không hiện kết quả cũ khi user vừa xóa hết input,
            // ngay cả trước khi debounce phát query rỗng.
            Text("Nhập từ khóa để tìm.")
        } else if (
            stateAccount != currentAccountId ||
            stateQuery != normalized
        ) {
            Text("Đang cập nhật kết quả…")
        } else {
            when (state) {
                is SearchUiState.Content -> {
                    LazyColumn {
                        items(
                            items = state.items,
                            key = { it.id }
                        ) { note ->
                            Text(note.title)
                        }
                    }
                }

                is SearchUiState.Loading ->
                    Text("Đang tìm kiếm…")

                is SearchUiState.Empty ->
                    Text("Không tìm thấy ghi chú.")

                is SearchUiState.Error ->
                    Text("Chưa tải được kết quả. Thử lại.")

                SearchUiState.Idle ->
                    Text("Nhập từ khóa để tìm.")

                SearchUiState.SignedOut ->
                    Text("Đăng nhập để tiếp tục.")
            }
        }
    }
}
```

**Điểm quan trọng:** UI che Content của query trước ngay khi input thay đổi, không phụ thuộc debounce đã xong. Nhưng **UI guard không thay tầng Repository/backend**: nếu response cũ ghi đè bảng Room dùng chung, một màn khác vẫn có thể đọc dữ liệu lỗi.

## 23. Room cache: response sai thứ tự không được làm bẩn state toàn cục

Một lỗi hay gặp:

```kotlin
// SAI: hai request khác nhau xóa/chèn cùng bảng kết quả.
// Response flow về sau sẽ xóa mất danh sách room.
suspend fun replaceSearchResults(items: List<NoteHit>) {
    dao.deleteAllSearchRows()
    dao.insertAll(items)
}
```

Nếu đồng thời có A/B, lỗi còn nghiêm trọng hơn: response A có thể xóa cache search của B.

### Gắn kết quả với account + query + generation

Một mô hình lưu cache tìm kiếm theo namespace rõ ràng:

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "search_hits",
    primaryKeys = [
        "accountId",
        "query",
        "requestGeneration",
        "noteId"
    ]
)
data class SearchHitCacheEntity(
    val accountId: String,
    val query: String,
    val requestGeneration: Long,
    val noteId: String,
    val title: String
)
```

Với mô hình này, response `flow` generation 10 không thể ghi đè các row `room` generation 11 chỉ vì chúng có chung bảng. Route của UI chỉ đọc `(accountId=A, query=room, generation=11)` đang có hiệu lực.

**Lưu ý:** đây là một mô hình cache minh họa, không phải chỉ cần thêm cột generation là xong. Production cần cleanup dữ liệu cũ, TTL, phân trang, thay quyền, encryption/retention và isolation của account. `requestGeneration` thường chỉ có ý nghĩa trong một session/process; nếu persist xuống Room qua lần khởi động mới, cần một ID bền/epoch để không trùng với generation mới bắt đầu lại từ 1.

### Cách khác: chỉ commit response hiện hành

Nếu không muốn lưu nhiều bộ kết quả, đặt một record “current query request” theo account; khi ghi cache, sử dụng transaction/CAS (compare-and-set) để chỉ nhận response có request ID còn trùng record đang active.

**Không kiểm generation ở bộ nhớ rồi suspend để ghi Room mà không ràng buộc transaction**: giữa lần kiểm và commit, query/account có thể đã đổi. Điểm cập nhật bền phải có guard phù hợp.

## 24. Search không đồng nghĩa thay thế dữ liệu ghi chú canonical

Trong ứng dụng offline-first, Room notes là dữ liệu đã lưu theo quy tắc đồng bộ. Search API trả `NoteHit` (ID/title/preview) có thể là một **projection tạm thời**, không nên biến nó thành quyền overwrite full note:

- Không update `NoteEntity.body` chỉ vì search result có title mới.
- Không đánh dấu local note đã SYNCED chỉ vì Search HTTP 200.
- Không xóa ghi chú cục bộ khi một search query trả `items=[]`.
- Không dùng kết quả search mới nhất làm bằng chứng backend đã ACK lệnh sửa từ WorkManager.
- Nếu có `lastModifiedRevision`, chỉ merge canonical theo server version/conflict policy riêng; query arrival order không đủ.
- Kiểm `ownerAccountId` và grant trên server cho từng note trong results, tránh lộ title của tài khoản khác.

**“Latest query wins” là policy của một màn tìm kiếm**, không phải quy tắc ghi đè dữ liệu ghi chú offline-first.

## 25. Khi người dùng đổi filter, sort hoặc trang

Truy vấn `room` có thể còn các biến:

```text
query = "room"
filter = "FAVORITES"
sort = "UPDATED_DESC"
page = 1
account = "A"
```

Nếu user đổi filter sang ALL trước khi response FAVORITES về, thì dù query string vẫn là “room”, response filter cũ **không còn phù hợp**.

### Request identity đầy đủ

```kotlin
data class SearchSpec(
    val accountId: String,
    val query: String,
    val filter: String,
    val sort: String,
    val page: Int
)

data class SearchRequestKey(
    val spec: SearchSpec,
    val generation: Long
)
```

Đổi bất kỳ field nào có ảnh hưởng danh sách (query/filter/sort/account) phải tạo **logical search generation** mới; còn tải trang kế tiếp thuộc cùng logical search có thể mang **page request ID** riêng. Nếu user quay lại query cũ, generation giúp phân biệt request cũ với lần tải mới.

### Không làm mất pagination hợp lệ

Với `loadMore()`, response trang 2 và trang 3 đến đảo thứ tự **không nhất thiết loại trang 2**: chúng có thể là hai phần hợp lệ của cùng query generation. Cần merge theo page/cursor/sequence và deduplicate ID, không áp latest-query-wins mù quáng lên mọi network call. Chính sách phải khác nhau giữa “tìm lại theo query mới” và “lấy thêm trang của cùng query”.

## 26. Những phản hồi giả khác nên đưa vào bộ test

Ngoài 200/N01/N02, dùng `Dispatcher` để điều khiển:

| Phản hồi cũ | Phản hồi mới | Điều phải kiểm |
| --- | --- | --- |
| 200 N01 về sau | 200 N02 về trước | UI vẫn N02 |
| 503 về sau | 200 N02 về trước | Error cũ không che N02 |
| 200 `items=[]` về sau | 200 N02 về trước | Empty cũ không che N02 |
| 200 N01 về sau | 200 `items=[]` mới | UI là Empty(room), không hiện N01 |
| 401 của A về sau | 200 của B về trước | Không logout B/không lộ A |
| 200 N01 về sau | User xóa text search | UI Idle |
| 200 N01 về sau | User rời màn | Không cập nhật màn không còn active |
| 200 N01 về sau | Filter/search sort đổi | Không áp response filter cũ |
| Timeout request cũ | Request mới thành công | Không hiển thị lỗi cũ |
| 200 response cũ | Token auth/permission đã đổi | Không persist/cache sai account |

**Không lạm dụng HTTP 200 trong fixture:** sản phẩm thật có 401/403/429/500/503 và timeout. Error mapping cũng cần generation guard như success mapping.


## 27. Kiểm thử giao thức: xác nhận request đúng, không chỉ response đúng

Một HTTP fixture có thể trả hai JSON chính xác nhưng client gọi sai URL hoặc quên tham số filter. Vì vậy ở `MockWebServer` cần kiểm request độc lập:

```kotlin
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import java.util.concurrent.TimeUnit

// Giả định server đã start và client gửi đúng hai request.
fun assertTwoSearchRequests(server: MockWebServer) {
    val one = server.takeRequest(5, TimeUnit.SECONDS)
    val two = server.takeRequest(5, TimeUnit.SECONDS)

    assertNotNull(one)
    assertNotNull(two)

    val requests = listOfNotNull(one, two)
    assertEquals(2, requests.size)

    assertEquals(
        setOf("flow", "room"),
        requests.map {
            it.requestUrl?.queryParameter("q")
        }.toSet()
    )

    requests.forEach { request ->
        assertEquals("GET", request.method)
        assertEquals(
            "/v1/notes/search",
            request.requestUrl?.encodedPath
        )
    }
}
```

**Lưu ý:** `takeRequest(timeout, unit)` có thể trả `null` khi không có request. Dùng timeout hữu hạn; không gọi `takeRequest()` không timeout trong một bài test có khả năng hỏng trước khi gửi request.

### Test với ký tự đặc biệt và tiếng Việt

Thử query:

```text
"Room & Kotlin"
"ghi chú"
"100% offline"
"flow?state"
```

Sau khi Retrofit encode, lấy `request.requestUrl?.queryParameter("q")` phải trả **đúng giá trị ban đầu**. Đừng assert raw query URL luôn bằng chuỗi tự nối vì encoding có thể thay đổi cách biểu diễn.

### Chứng minh có hai response độc lập

Nếu server trả `room` trước mà response `flow` chưa từng được đọc, test chưa chứng minh stale commit. Trong test HTTP, cần đợi cả hai deferred/API calls hoàn tất và assert body tương ứng. Trong test state, cần hoàn thành cả hai `CompletableDeferred` và cho scheduler chạy trước assertion cuối.

## 28. Thử Empty mới và Content cũ

Một trường hợp thường bị bỏ qua: truy vấn mới hợp lệ nhưng không tìm thấy gì; kết quả cũ không được “hồi sinh” chỉ vì nó có item.

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchEmptyOrderTest {

    @Test
    fun newEmptyIsNotOverwrittenByOldContent() = runTest {
        val fake = ControlledSearchGateway()
        val search = SearchCoordinator(fake, backgroundScope)
        search.activateAccount("A")

        search.submit("flow")
        runCurrent()

        search.submit("khong-co-ghi-chu")
        runCurrent()

        fake.succeed("A", "khong-co-ghi-chu", emptyList())
        runCurrent()

        assertEquals(
            SearchUiState.Empty("A", "khong-co-ghi-chu"),
            search.state.value
        )

        fake.succeed(
            "A",
            "flow",
            listOf(NoteHit("N01", "Flow và coroutine"))
        )
        runCurrent()

        assertEquals(
            SearchUiState.Empty("A", "khong-co-ghi-chu"),
            search.state.value
        )
    }
}
```

**Điều đúng:** Empty mới thắng Content cũ. Chính sách latest-query-wins không phải “giữ lại kết quả có dữ liệu gần nhất”. Nó có nghĩa **giữ kết quả của ý định tìm kiếm mới nhất**, dù đó là rỗng, lỗi hoặc loading.

## 29. Xóa ô tìm kiếm và rời màn

Khi user xóa hết text, `submit("")` phải **tăng generation** và chuyển `Idle`. Nếu response cũ vẫn trả về sau, nó không được tái hiện danh sách.

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchClearTest {

    @Test
    fun clearingInputDiscardsPreviousResponse() = runTest {
        val fake = ControlledSearchGateway()
        val search = SearchCoordinator(fake, backgroundScope)
        search.activateAccount("A")

        search.submit("flow")
        runCurrent()

        search.submit("    ")
        assertEquals(SearchUiState.Idle, search.state.value)

        fake.succeed(
            "A", "flow",
            listOf(NoteHit("N01", "Flow và coroutine"))
        )
        runCurrent()

        assertEquals(SearchUiState.Idle, search.state.value)
    }
}
```

### Rời màn khác với xóa ô tìm kiếm

Nếu `SearchCoordinator` thuộc `viewModelScope` của Search ViewModel, khi ViewModel bị clear, scope sẽ bị hủy. Điều đó giúp ngăn cập nhật sau khi rời Nav destination. Tuy nhiên nếu ViewModel được **scope chung ở Activity/NavGraph**, hoặc callback/Repository viết Room ở phạm vi application, request có thể tiếp tục.

**Phòng vệ:**

- Cần chính sách rõ khi rời màn: hủy search, giữ kết quả theo navigation back stack hay reset.
- Hủy request khi không còn cần, nhưng vẫn guard mọi side effect phát từ request cũ.
- Không emit dữ liệu của account A vào UI B khi NavGraph được tái sử dụng.
- Không khởi tạo HTTP call trong thân Composable mỗi lần recomposition.

## 30. Thử retry, timeout và cancellation

Một request cũ có thể **retry sau lỗi mạng**. Nếu retry `flow` hoàn tất sau `room`, nó phải giữ generation **của flow cũ**, không tự nhận generation mới chỉ vì retry ở thời điểm sau.

### Sai lầm

```text
request flow gen=10 -> timeout
request room gen=11 -> Content N02
retry flow -> code tạo gen=12 mới dù user không chọn flow
response flow -> Content N01   // SAI
```

Retry là công việc của request generation cũ, không phải một ý định tìm kiếm mới. Nếu request đã không còn active, có thể **bỏ retry**; nếu vẫn cần đối soát cache, kết quả không được áp lên state hiện hành.

### Cancellation không phải bảo đảm tuyệt đối

`flatMapLatest` và `Job.cancel()` có ích để tiết kiệm mạng. Nhưng một adapter callback không hủy được, một HTTP response đã vào queue hoặc một coroutine chạy trong scope khác vẫn có thể tạo hiệu ứng muộn.

Bởi vậy:

- Nếu chỉ **emit Flow trong scope đã bị hủy**, cancellation thường đủ cho UI.
- Nếu có **write Room/analytics/cross-scope callbacks**, dùng generation/account guard ở ranh giới side effect.
- Trong test, cố tình để response cũ đến rồi assert bị bỏ; **không chỉ assert old request đã bị cancel**.

### Timeout trong kiểm thử HTTP

`withTimeout(5_000)` ở test HTTP chỉ chặn treo vô hạn; số giây timeout có thể điều chỉnh theo CI. Bằng chứng thứ tự đến từ **latch + await + assertion**, không đến từ việc chọn `5000ms` “đủ lâu”.

## 31. Bài thực hành: tìm kiếm “flow” và “room” về sai thứ tự

### Dữ kiện dùng chung

Ứng dụng sổ tay Android có người dùng **A** đang đăng nhập. Tìm kiếm gửi qua Retrofit tới `/v1/notes/search`; backend kiểm quyền và chỉ trả note của A.

| Mục | Giá trị |
| --- | --- |
| Tài khoản A | Đang đăng nhập và có quyền với N01/N02 |
| `N01` | “Flow và coroutine” |
| `N02` | “Room database” |
| Query cũ Q1 | `flow` |
| Query mới Q2 | `room` |
| Response Q1 | `200 {"items":[{"id":"N01","title":"Flow và coroutine"}]}` |
| Response Q2 | `200 {"items":[{"id":"N02","title":"Room database"}]}` |
| Thứ tự gửi | **Q1 trước Q2** |
| Thứ tự trả | **Q2 trước Q1** |
| Policy UI | **Latest-query-wins**, theo generation + account |
| Máy chủ test | MockWebServer Dispatcher với latch giữ Q1 |
| Account B | Một user khác trên cùng thiết bị, không có quyền thấy dữ liệu A |

**Các câu A–L là những ca độc lập.** Trừ khi đề tự nêu khác, mỗi câu bắt đầu với dữ kiện chung; không cộng dồn logout, timeout, filter hay cancellation giữa các câu.

### Câu A — server phải giữ response nào?

Muốn kiểm race trên, cần giữ response `flow` hay `room`? Vì sao không nên chỉ dùng `Thread.sleep(300)`?

### Câu B — phản hồi mới đến trước

Sau khi response `room` về và Q1 vẫn đang chờ, state UI chính xác là gì?

### Câu C — phản hồi cũ đến sau

Mở latch để trả response `flow`. UI phải hiện N01 hay N02? Generation nào được phép commit?

### Câu D — chỉ dùng enqueue

Một test gọi `server.enqueue(responseFlow)` rồi `server.enqueue(responseRoom)` trước khi gửi hai request song song. Có bảo đảm response được gán theo query thực không? Vì sao?

### Câu E — lỗi cũ

Q2 `room` đã trả N02. Q1 `flow` cuối cùng trả HTTP 503. UI có được chuyển sang “Lỗi tìm kiếm flow” không?

### Câu F — query mới rỗng

Q1 `flow` đang chờ. User xóa toàn bộ ô tìm kiếm, rồi Q1 trả N01. State sau cùng phải là gì?

### Câu G — response mới là empty

Q2 là từ khóa `khong-co-ghi-chu`, trả `items=[]` trước. Q1 `flow` trả N01 sau. UI có nên khôi phục N01 vì nó có dữ liệu không?

### Câu H — account A sang B

A gửi `flow` rồi logout. B đăng nhập và tìm `room`; response của A đến sau response B. Cần kiểm những điều gì trước khi render hoặc ghi cache?

### Câu I — runTest và HTTP

Một unit test dùng `advanceUntilIdle()` mong MockWebServer đang chặn `CountDownLatch.await()` tự mở. Có đúng không? Phải thay bằng gì?

### Câu J — debounce

User gõ “f” → “fl” → “flow” trong tổng thời gian dưới 250ms, pipeline có `debounce(250)`. Debounce có giúp giảm request không? Có tự bảo đảm response cũ không ghi đè response mới không?

### Câu K — ghi cache sai

Q1 response đến muộn gọi `dao.deleteAllSearchRows()` rồi insert N01, dù UI đang là Q2 N02. Chỉ có generation guard trong Composable có đủ an toàn không?

### Câu L — phân trang

User đang xem `room` generation 11; hai request trang 2 và 3 của **cùng query** trả sai thứ tự. Có nên loại trang 2 chỉ vì trang 3 về trước không?

## 32. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | Giữ **Q1 flow** bằng latch cho tới khi Q2 room đã nhận response. `Thread.sleep()` phụ thuộc tải máy/CI, không bảo đảm thứ tự. |
| **B** | `Content(account=A, query=room, items=[N02])`. |
| **C** | **Vẫn N02**. Q1 generation cũ phải bị discard; chỉ generation mới Q2 được commit. |
| **D** | **Không**. `enqueue()` cấp response theo request arrival, không match query. Dùng `Dispatcher` và `RecordedRequest.requestUrl`. |
| **E** | **Không**. Error của Q1 là stale; giữ Content(room, N02). |
| **F** | `Idle`. Việc xóa input làm generation tăng và vô hiệu hóa Q1. |
| **G** | **Không**. Kết quả đúng là `Empty(query=khong-co-ghi-chu)`; Content(flow) đã lỗi thời. |
| **H** | Kiểm account từ session đã xác thực, generation hiện tại, query/filter, scope Room/cache và quyền backend. Không nhận response hoặc token của A trong B. |
| **I** | **Sai**. TestScheduler không điều khiển socket hoặc CountDownLatch. Dùng test HTTP với latch release thật, và test coroutine riêng bằng `CompletableDeferred/runTest`. |
| **J** | **Có** giảm request (nếu pipeline đúng), nhưng **không** tự chống stale result từ request đã gửi; cần `flatMapLatest` hoặc generation guard. |
| **K** | **Không đủ**. Cache đã bị response cũ làm bẩn. Scope bảng/cache theo account+query+request ID hoặc guard commit trong transaction. |
| **L** | **Không** áp latest-query-wins lên mọi page. Hai trang cùng query generation có thể merge theo page/cursor và deduplicate ID. |

### Bài tập lập trình tự kiểm

Hãy viết/tùy biến hai test chính:

1. **HTTP test:** dùng `ReverseSearchDispatcher` giữ `flow`, trả `room` trước rồi mới mở `flow`; assert hai body đúng và thứ tự hoàn tất được điều khiển.
2. **State test:** dùng `ControlledSearchGateway` + `SearchCoordinator`, cho `room` về trước `flow` rồi assert state cuối chỉ chứa N02.

Sau đó mở rộng ca **503 cũ**, **empty mới**, **xóa input**, **A → B**, **retry** và **cache Room**. Dùng dữ liệu giả và không gọi backend production.

**Tiêu chí đạt:** test không dựa vào ngẫu nhiên, có bằng chứng hai request đã chạy, phản hồi về đảo thứ tự, và không có ghi đè stale ở UI hoặc dữ liệu lưu bền.

## 33. Cách giảm flaky test trong CI

Một test có vẻ đúng khi chạy riêng có thể thất bại lúc chạy 100 lần song song trên CI. Kiểm các điểm sau:

| Nguyên nhân flaky | Triệu chứng | Cách sửa |
| --- | --- | --- |
| `Thread.sleep()` để ép thứ tự | Pass/fail theo tốc độ máy | Latch/gate và assertion |
| Dùng queue `enqueue()` với request song song | JSON gán nhầm query | Dispatcher match query |
| Không chờ request cũ đến server | Test không thực sự gây race | `oldArrived.await(timeout)` |
| Không chờ response mới hoàn tất | Release cũ quá sớm | `newest.await()` rồi release |
| Assert ngay sau release | Coroutine cũ chưa commit/discard | TestScheduler/hook ở ranh giới cần quan sát |
| Không release latch khi assert lỗi | Test shutdown treo | `finally { releaseOld.countDown() }` |
| Không shutdown server/retrofit calls | Rò thread/port giữa tests | Cleanup bằng try/finally |
| `runTest` để đợi mạng thật | Virtual time không điều khiển socket | Chia tầng HTTP và coroutine |
| Fake mutable map dùng từ nhiều thread | Race nội bộ fixture | Dùng single TestScheduler hoặc concurrent-safe map |
| Timeout vô hạn | CI treo | `withTimeout` / timed `await` |
| Test assert state trước khi chạy scheduler | Loading chưa cập nhật | `runCurrent()` ở đúng mốc |
| Dùng `advanceUntilIdle()` vô điều kiện | Delay/debounce bị tự bỏ qua không theo mốc | `advanceTimeBy()` + `runCurrent()` |
| Test dùng response của production | Dữ liệu/mạng không xác định | MockWebServer local |
| Chỉ assert item list, không assert query | N01/N02 có thể vô tình trùng | Assert query + account + IDs |
| Chỉ test 200 success | Error/Empty cũ vẫn có thể phá UI | Ma trận state |
| Không kiểm session switch | Lộ dữ liệu A sang B | Generation và account test |
| Dùng same query trong fake one-shot | Deferred cũ được tái dùng | Gắn requestId/queue per request |

### Kết thúc HTTP test có trách nhiệm

Để tránh giữ tài nguyên: `server.shutdown()` trong `finally`, release mọi latch nếu có assertion fail và hủy request/scope test phù hợp. Khi chạy nhiều ca, **mỗi test có server, dispatcher và fake riêng**, không dùng singleton mutable response queue chung giữa các test song song.

## 34. Checklist nghiệm thu kỹ thuật

- [ ] Có dữ kiện cố định Q1 flow/N01 và Q2 room/N02, cùng tài khoản A.
- [ ] Có ghi rõ Q1 gửi trước, Q2 gửi sau, **Q2 hoàn tất trước Q1**.
- [ ] MockWebServer dùng Dispatcher match request theo `q`.
- [ ] Server latch giữ response cũ mà không block request mới.
- [ ] Có điều kiện đợi `oldArrived` trước khi tạo Q2.
- [ ] Test chỉ release Q1 sau khi response Q2 đã hoàn tất.
- [ ] Cả hai response body được assert theo ID note, không chỉ status 200.
- [ ] Đã assert request method/path/query bằng RecordedRequest.
- [ ] Có cleanup latch/server trong finally, không phụ thuộc sleep.
- [ ] Logic StateFlow gắn result với query/account/generation.
- [ ] Response cũ success không ghi đè Content mới.
- [ ] Response cũ error không ghi đè Content mới.
- [ ] Response cũ Empty không ghi đè Content/Empty mới.
- [ ] Xóa input và sign out đều invalidate generation cũ.
- [ ] Khi B login, response của A không render/cache ở B.
- [ ] Mọi chỗ ghi cache/search projection có scope và guard phù hợp.
- [ ] Ghi chú Room canonical không bị xóa do search Empty.
- [ ] Pipeline có hủy/debounce hợp lý, không nhầm chúng với idempotency.
- [ ] Coroutine unit tests dùng TestScheduler thống nhất.
- [ ] HTTP tests dùng timeout thực và có release latch chủ động.
- [ ] UI che Content cũ ngay khi input khác query state.
- [ ] Filter/sort/page/account thuộc request identity khi cần.
- [ ] Pagination cùng query được merge đúng thay vì loại tất cả old pages.
- [ ] Không có raw token/error body/ghi chú riêng tư trong logs.
- [ ] Backend thật vẫn cần authorization theo account.
- [ ] Test dùng mock data, không gọi API production.
- [ ] Có test red/green khi thay BrokenSearchController bằng SearchCoordinator.
- [ ] Kết quả test ghi nhận cả thứ tự completion lẫn state cuối.
- [ ] Chưa đánh đồng bài STEP 4 với chạy Gradle hoặc QA chuyên môn STEP 6.

## 35. Ghi nhớ

- **Tìm kiếm mới nhất phải thắng theo ý định người dùng**, không phải response nào về cuối thắng.
- **MockWebServer Dispatcher + latch** cho phép chủ động giữ Q1 và trả Q2 trước, kiểm HTTP không ngẫu nhiên.
- **Dùng hai tầng test:** HTTP thực để chứng minh đảo thứ tự; `CompletableDeferred` với `runTest` để chứng minh state stale bị bỏ.
- **Request generation và account scope** phải được kiểm **ngay tại điểm commit**, không chỉ lúc gửi request.
- **Response lỗi hoặc Empty cũ cũng cần bị bỏ** như Content cũ.
- **Debounce giảm request, flatMapLatest hủy tác vụ trước**; không tự bảo vệ các side effects ở scope khác hoặc ghi cache đã xảy ra.
- **TestScheduler không điều khiển mạng/socket**, còn CountDownLatch không thay virtual time; chọn đúng công cụ.
- **Room cache phải có scope account/query/request** hoặc transaction guard để response sai thứ tự không xóa/ghi đè dữ liệu mới.
- **Khi A → B**, hủy/invalid toàn bộ kết quả A; backend vẫn phải kiểm quyền account.
- **Pagination khác search generation**: các trang cùng truy vấn có thể về sai thứ tự mà vẫn phải merge đầy đủ.
- **Test đáng tin là test có bằng chứng thứ tự rõ ràng**, assertions hữu ích và cleanup không treo CI.

### Tài liệu tham khảo

- [Android Developers — Testing Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines/test): `runTest`, TestDispatcher, `runCurrent()`, `advanceTimeBy()` và test scheduler.
- [Android Developers — Coroutines best practices](https://developer.android.com/kotlin/coroutines/coroutines-best-practices): dispatcher injection, xử lý cancellation và cấu trúc scope.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): HTTP server trong test, response queues, RecordedRequest và Dispatcher; kiểm version 4.x/5.x.
- [OkHttp — MockWebServer README](https://github.com/square/okhttp/tree/master/mockwebserver): điều khiển network behavior và kiểm request.
- [Kotlin Coroutines — Flow flatMapLatest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html): hủy flow trước khi query mới đến.
- [Kotlin Coroutines — Flow debounce](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/debounce.html): chờ input ngừng biến đổi trước khi tìm.
- [Kotlin Coroutines — CompletableDeferred](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/-completable-deferred/): chủ động hoàn tất kết quả fake trong test.
- [Android Developers — UI layer architecture](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và state holder.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): quan sát trạng thái và vòng đời.
- [Android Developers — Collect Flow safely in Compose](https://developer.android.com/develop/ui/compose/state): State và lifecycle.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO, Flow và transaction.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): xử lý nền, không trộn với lifecycle search UI.
