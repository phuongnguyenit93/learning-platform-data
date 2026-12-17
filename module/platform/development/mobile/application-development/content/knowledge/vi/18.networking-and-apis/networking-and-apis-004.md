# Thiết lập timeout, hủy yêu cầu và xử lý kết nối thay đổi

## 1. Khi mạng thay đổi, trải nghiệm ứng dụng phải tiếp tục có nghĩa

Một kỹ thuật viên dùng ứng dụng FieldNotes để ghi biên bản bảo trì tại công trường. Anh mở báo cáo A qua Wi-Fi, bắt đầu tải ảnh, rồi đi ra ngoài vùng phủ sóng. Điện thoại chuyển sang mạng di động, yêu cầu cũ có thể chậm hoặc thất bại. Anh bấm Lưu khi đang ngoại tuyến, tiếp tục làm việc và gửi báo cáo khi kết nối hồi phục. Nếu ứng dụng đặt timeout sai, giữ request sau khi đã đổi màn hình hoặc tự gửi lại lệnh tạo báo cáo nhiều lần, kết quả có thể là **giao diện đứng, dữ liệu A hiển thị trên B, nháp bị mất hoặc máy chủ nhận hai bản ghi giống nhau**.

Trong chương **API và kết nối mạng** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, bài học tập trung vào ba năng lực: **thiết lập timeout có chủ đích, hủy yêu cầu đúng vòng đời và phản ứng an toàn khi kết nối thay đổi**. Bối cảnh học phần là thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS, sử dụng SDK gốc, quyền hệ thống, lưu trữ ngoại tuyến và tác vụ nền; từ đó đánh giá giải pháp đa nền tảng khi cần.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **connect, read, write, call/overall timeout** và **ngân sách thời gian nghiệp vụ**.
2. Hiểu sự khác nhau giữa **timeout**, **cancellation**, lỗi transport, HTTP error và việc máy chủ đã/ chưa xử lý lệnh.
3. Cấu hình timeout có giới hạn trên **OkHttp/Retrofit** và **URLSession**.
4. Hủy request Android bằng coroutine/Call.cancel và iOS bằng Task.cancel/URLSessionTask.cancel khi phù hợp.
5. Theo dõi kết nối qua **ConnectivityManager.NetworkCallback** hoặc **NWPathMonitor** mà không nhầm **có mạng** với **API truy cập được**.
6. Thiết kế **retry, exponential backoff, jitter, idempotency và outbox ngoại tuyến**.
7. Phân biệt tác vụ thuộc màn hình với **WorkManager/background URLSession** và scheduler nền của OS.
8. Xây UI state rõ cho offline, đang thử lại, chưa xác nhận, đã lưu cục bộ và đã đồng bộ.
9. Kiểm thử Wi-Fi → mobile, captive portal, timeout, callback muộn, process death và chống gửi trùng.

**Phạm vi mã:** Kotlin/Android với OkHttp, Retrofit, coroutines, WorkManager; Swift/iOS với URLSession, Swift concurrency và Network.framework. Ví dụ minh họa nguyên lý, có interface/domain type giả định; kiểm tra phiên bản SDK, dependency, quyền và chính sách nền trước khi tích hợp. Các giá trị timeout trong bài là **giả định để học tập**, không phải mức mặc định nên dùng cho mọi sản phẩm.

## 2. Bốn lớp sự thật cần tách khi một request gặp sự cố

| Lớp | Câu hỏi | Có thể biết từ đâu? |
|---|---|---|
| **Kết nối của thiết bị** | Thiết bị có một network path thích hợp không? | ConnectivityManager/NWPathMonitor và trạng thái hệ thống. |
| **Vận chuyển dữ liệu** | DNS/TCP/TLS/HTTP request có thành công không? | Network client, IOException/URLError và HTTP response. |
| **Kết quả nghiệp vụ** | Backend đã tạo/cập nhật báo cáo thật chưa? | Response hợp lệ, truy vấn trạng thái hoặc idempotency/reconciliation. |
| **Lưu trữ cục bộ** | Biên bản đã tồn tại trên thiết bị chưa? | Repository/database trả xác nhận ghi thành công. |

Ví dụ Wi-Fi đang kết nối nhưng không có Internet do **captive portal**; hoặc hệ điều hành xác nhận đường mạng có Internet nhưng máy chủ FieldNotes đang lỗi DNS/TLS. Ngược lại, mất response không có nghĩa request gửi chưa đến backend. Vì vậy:

**Network available ≠ backend reachable ≠ command committed ≠ local draft saved.**

### 2.1. Các tình trạng mạng thường gặp

- **No network:** không có mạng mặc định sử dụng được ở thời điểm quan sát.
- **Network present, unvalidated:** có mạng nhưng chưa có bằng chứng hệ điều hành xác minh Internet; captive portal hoặc mạng nội bộ có thể tồn tại.
- **Network validated:** hệ điều hành xác định có đường Internet theo cơ chế của nó; không bảo đảm máy chủ cụ thể hoặc session hiện tại vẫn truy cập được.
- **Backend unreachable:** có Internet chung nhưng lỗi DNS, TLS, proxy/VPN, firewall, máy chủ hoặc route.
- **Request cancelled:** ứng dụng/người dùng/owner yêu cầu kết thúc request; không mặc định là server rollback.
- **Request timed out:** vượt thời hạn áp dụng cho một giai đoạn; không đủ để kết luận backend không nhận giao dịch.

## 3. Vòng đời một yêu cầu HTTP trên mobile

~~~mermaid
sequenceDiagram
    participant U as Giao diện
    participant R as Repository
    participant N as HTTP client
    participant S as Server
    U->>R: Load hoặc Submit(reportID)
    R->>N: Tạo request + timeout policy
    N->>S: DNS, connect, TLS, gửi và nhận dữ liệu
    alt Có phản hồi hợp lệ
        S-->>N: HTTP response
        N-->>R: Parse/validate kết quả
        R-->>U: Dữ liệu hoặc trạng thái đã xác nhận
    else Timeout / mất kết nối
        N-->>R: Transport failure
        R->>R: Phân loại: đọc có thể retry hay ghi cần đối soát?
        R-->>U: Offline / Retry / Pending verification
    else Owner hủy
        U->>R: Cancel theo màn hình/route
        R->>N: Hủy transport nếu được hỗ trợ
        Note over S: Server có thể đã xử lý phần request trước khi cancel
    end
~~~

**Điểm then chốt:** với request **GET** phục vụ một màn hình, việc cancel khi chuyển từ A sang B thường là tối ưu tài nguyên. Với request **POST tạo biên bản**, cancel/timeout ở client không phải lệnh xóa bản ghi đã có trên server. Chính sách phía server và cơ chế định danh nghiệp vụ quyết định cách xác minh lại.

## 4. Timeout có nhiều tầng

“Timeout 10 giây” là diễn đạt thiếu chính xác nếu không xác định **giây nào, cho giai đoạn nào, và khi hết thì điều gì xảy ra**.

| Tầng timeout | Giới hạn gì? | Ví dụ và cạm bẫy |
|---|---|---|
| **DNS/name resolution** | Thời gian phân giải host nếu client/OS có cơ chế giới hạn phù hợp | Không đồng nhất với thời gian kết nối socket. |
| **Connect timeout** | Thiết lập kết nối tới endpoint, chủ yếu giai đoạn connect theo implementation | Không phải giới hạn toàn bộ request/response. |
| **TLS/handshake** | Thiết lập kênh bảo mật trong đường kết nối | Có thể liên quan các deadline/socket operation; kiểm tra client cụ thể. |
| **Read timeout** | Chờ dữ liệu từ socket trong một khoảng không có tiến triển phù hợp | Server gửi từng phần có thể kéo dài tổng thời gian. |
| **Write timeout** | Chờ thao tác ghi request body hoàn thành/tiến triển | Quan trọng với upload ảnh hoặc mạng yếu. |
| **Call/overall timeout** | Ngân sách toàn bộ một HTTP call theo client | Gồm nhiều giai đoạn, chuyển hướng/retry tùy client. |
| **Application deadline** | Thời hạn tổng cho một tác vụ UI hoặc use case | Có thể bao gồm nhiều HTTP call, cache và xử lý. |
| **Background execution budget** | Giới hạn của scheduler và chính sách OS | Không thể tự mở rộng bằng timeout trong code. |

### 4.1. Timeout không phải phép kiểm tra trực tuyến

Nếu read timeout là 15 giây, nó không khẳng định **mọi API hoàn thành trong tối đa 15 giây**. Một server gửi dữ liệu từng phần có thể không vi phạm khoảng chờ đọc mà kéo dài tổng thời gian. Khi sản phẩm cần giới hạn tổng request, dùng **call/overall deadline** phù hợp; khi cần giới hạn cả thao tác nghiệp vụ, thiết kế **deadline xuyên nhiều call**, không cộng bừa các giá trị timeout của thư viện.

### 4.2. Chọn timeout theo loại công việc

| Tác vụ | Ưu tiên UX | Hướng xử lý |
|---|---|---|
| GET danh sách nhỏ đang chờ trên màn hình | Phản hồi sớm, có Retry/cached data | Có timeout hữu hạn và cancel theo owner. |
| GET ảnh nhiều MB | Không từ bỏ quá sớm khi mạng chậm | Chính sách read/overall riêng, cache/streaming. |
| POST lưu biên bản | Đúng nghiệp vụ hơn “nhanh bằng mọi giá” | Deadline + idempotency/đối soát sau timeout. |
| Upload file lớn | Có thể cần resume/background policy | Không dùng timeout GET ngắn cho mọi upload. |
| Kiểm tra trạng thái đồng bộ | Có thể lặp lại có điều kiện | Backoff, lifecycle/scheduler, không polling vô hạn. |
| Tác vụ nền chờ có mạng | Không phụ thuộc màn hình | WorkManager/background URLSession khi phù hợp. |

Không áp một giá trị cố định toàn ứng dụng chỉ vì dễ cấu hình. Thu thập latency thực tế theo loại endpoint và thiết bị trước khi tối ưu.

## 5. Phân biệt lỗi: timeout, offline, HTTP và dữ liệu

~~~mermaid
flowchart TD
    A["Request kết thúc hoặc thất bại"] --> B{"Người dùng/owner đã hủy?"}
    B -- "Có" --> C["Cancelled: không coi như lỗi mạng cần retry"]
    B -- "Không" --> D{"Nhận HTTP response?"}
    D -- "Không" --> E["DNS/TLS/connect/read timeout/offline: lỗi transport"]
    D -- "Có" --> F{"Status và body hợp lệ?"}
    F -- "2xx + dữ liệu hợp lệ" --> G["Success"]
    F -- "401/403" --> H["Authentication/authorization, không blind retry"]
    F -- "408/429/5xx" --> I["Đánh giá retry có điều kiện"]
    F -- "Khác" --> J["Business error / not found / conflict / parse"]
    E --> K["Phân biệt GET và lệnh ghi chưa được xác nhận"]
    I --> K
~~~

| Loại sự cố | Có nên tự thử lại? | Ghi chú |
|---|---|---|
| **User cancel/navigation cancel** | Thường **không** | Tôn trọng ý định và lifetime UI. |
| **DNS/transport tạm thời** | Có thể, nếu tác vụ còn cần | Phân loại lỗi, giới hạn số lần và cân nhắc mạng. |
| **Timeout GET idempotent** | Thường có thể theo ngân sách | Không tạo retry storm mỗi lần mạng nhấp nháy. |
| **Timeout POST tạo bản ghi** | Chỉ khi đã có hợp đồng chống trùng/đối soát | Server có thể đã commit. |
| **HTTP 401** | Thử cơ chế refresh token có kiểm soát nếu hợp đồng cho phép | Không làm vòng đăng nhập vô hạn. |
| **HTTP 403** | Thường không retry nguyên request | Quyền truy cập không hợp lệ; không bỏ qua authorization. |
| **HTTP 404** | Tùy nghiệp vụ | Không mặc định là lỗi mạng tạm. |
| **HTTP 409/412** | Cần conflict/revision handling | Không ghi đè dữ liệu server tùy tiện. |
| **HTTP 408/429/503** | Có thể retry theo policy và Retry-After nếu có | Không retry vô hạn, xem khả năng idempotency. |
| **TLS certificate lỗi** | Không retry vô hạn/không bỏ kiểm tra TLS | Cần xử lý cấu hình/bảo mật. |
| **Decode/validation error** | Thường không retry mù | Xem hợp đồng API và schema. |

**Lưu ý:** HTTP status là một phản hồi máy chủ; timeout/cancellation là hành vi khác tầng. Một request thành công về mặt HTTP có thể mang lỗi nghiệp vụ trong body; cần hợp đồng API để chuyển đúng sang UI state.

## 6. Kiến trúc một nguồn sự thật cho online và offline

~~~mermaid
flowchart TD
    UI["SwiftUI / Compose / UIKit / Android Views"] --> VM["Presentation state + user command"]
    VM --> REPO["Repository: cache, request, conflict policy"]
    REPO --> DB["Database/file: bản nháp và outbox bền vững"]
    REPO --> HTTP["URLSession hoặc OkHttp/Retrofit"]
    HTTP --> API["Backend: version, quyền, idempotency"]
    DB --> SYNC["Sync coordinator theo OS policy"]
    SYNC --> HTTP
    REPO --> VM
~~~

**Tách ba loại công việc:**

1. **Đọc cho màn hình**: GET A/B có thể cancel khi người dùng đổi route, không giữ reference tới View đã bị hủy.
2. **Lưu cục bộ đã cam kết**: repository ghi database/tệp bền vững; UI chỉ báo **Đã lưu trên thiết bị** sau thành công.
3. **Đồng bộ lên server**: outbox + scheduler + idempotency; UI chỉ báo **Đã đồng bộ** khi có xác nhận backend.

Một network callback không được quyền tự chuyển trạng thái **Đang chờ đồng bộ → Đã đồng bộ** chỉ vì hệ điều hành báo kết nối trở lại.

### 6.1. ID ổn định khi mạng thay đổi

Một bản nháp offline cần **localDraftID** giữ ổn định trước và sau khi server cấp **serverReportID**. Một lần gửi tạo báo cáo cần **operationID/idempotency key** được lưu bền vững cùng outbox record; nếu client retry vì mất phản hồi, nó phải gửi **cùng key của cùng thao tác**, không sinh key mới khiến server tưởng có hai lệnh độc lập.

## 7. Android: cấu hình timeout có chủ đích bằng OkHttp

OkHttp cung cấp các mức cấu hình như **connectTimeout, readTimeout, writeTimeout, callTimeout**. Trong dự án dùng Retrofit, thường cấu hình một **OkHttpClient được dùng bởi Retrofit** thay vì tạo client mới cho mỗi màn hình.

~~~kotlin
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient

fun createApiClient(): OkHttpClient =
    OkHttpClient.Builder()
        .connectTimeout(8, TimeUnit.SECONDS)
        .readTimeout(15, TimeUnit.SECONDS)
        .writeTimeout(15, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        .build()
~~~

**Những số 8/15/15/30 chỉ là ví dụ của bài học**, không phải mức khuyến nghị chung. Trong thực tế:

- **connectTimeout** giới hạn giai đoạn kết nối theo cơ chế của client.
- **readTimeout** liên quan thời gian đợi dữ liệu đọc; không nhất thiết là tổng thời gian response.
- **writeTimeout** liên quan thao tác ghi request body.
- **callTimeout** giới hạn toàn bộ HTTP call theo hợp đồng của OkHttp, bao gồm các giai đoạn liên quan và các lần redirect/retry nội bộ nếu diễn ra trong cùng call.
- Giá trị **0** có thể mang ý nghĩa **không timeout** ở một số API OkHttp; không chọn như mặc định cho mọi request di động.

Không nên ghi “connect + read + write = tổng request” vì các giới hạn không được cộng theo cách đó. Với upload tệp lớn, có thể dùng một client/config chuyên biệt hoặc API streaming/background phù hợp, kèm policy rõ.

### 7.1. Tránh tạo một HTTP client cho mỗi lần người dùng nhấn

OkHttpClient quản lý connection pool, dispatcher, cache và các tài nguyên liên quan; tái sử dụng client có cấu hình ổn định giúp quản lý connection hiệu quả. Nếu thay đổi credentials theo account, dùng cơ chế request interceptor/authenticator có quản lý phiên và tránh rò token; không tạo vô số client để “khắc phục” lỗi mạng.

### 7.2. Retrofit kết hợp OkHttp

~~~kotlin
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory

fun createRetrofit(client: OkHttpClient): Retrofit =
    Retrofit.Builder()
        .baseUrl("https://api.example.test/")
        .client(client)
        .addConverterFactory(MoshiConverterFactory.create())
        .build()
~~~

**api.example.test** là host giả định, không phải endpoint hoạt động. Ví dụ yêu cầu Retrofit, converter và OkHttp dependency tương thích. Các client phải dùng HTTPS và kiểm tra TLS đúng; không được tắt certificate validation để “sửa timeout”.

## 8. Android: suspend request và hủy theo coroutine Job

Với Retrofit suspend API hoặc adapter HTTP hỗ trợ cancellation đúng, khi coroutine bị cancel, request nền có thể được hủy theo hợp đồng của adapter. Điều quan trọng là **để cancellation lan truyền**, không bắt nhầm thành IOException rồi tự retry.

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Path

data class ReportDto(
    val id: String,
    val title: String,
    val revision: Long
)

interface ReportApi {
    @GET("reports/{id}")
    suspend fun loadReport(
        @Path("id") reportID: String
    ): ReportDto
}
~~~

**ReportDto** và route do bài tập giả định. API thực tế có thể trả wrapper response, authentication header và status/body lỗi; version hợp đồng phải được phối hợp với backend.

### 8.1. Repository phân loại lỗi và bảo toàn cancellation

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException

sealed interface LoadResult {
    data class Success(val report: ReportDto) : LoadResult
    data class HttpError(val statusCode: Int) : LoadResult
    data class NetworkError(val reason: String) : LoadResult
    data object UnexpectedError : LoadResult
}

class ReportReader(private val api: ReportApi) {
    suspend fun load(id: String): LoadResult =
        try {
            LoadResult.Success(api.loadReport(id))
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (http: HttpException) {
            LoadResult.HttpError(http.code())
        } catch (io: IOException) {
            LoadResult.NetworkError("Transport hoặc timeout")
        } catch (error: Exception) {
            LoadResult.UnexpectedError
        }
}
~~~

**Không gộp mã lỗi thực tế vào chuỗi “mất mạng” rồi retry tất cả.** Ứng dụng thật nên giữ thông tin phân loại an toàn như timeout, DNS, TLS và thông điệp theo policy; ghi log mã lỗi không nhạy cảm. Với request ghi, còn phải phân biệt **chưa xác nhận kết quả** thay vì coi mọi IOException là một thất bại nghiệp vụ cuối cùng.

### 8.2. Cancellation có thể bị vô tình nuốt

~~~kotlin
// Sai: CancellationException kế thừa Exception, code có thể nuốt tín hiệu hủy.
suspend fun unsafeLoad(api: ReportApi): ReportDto? =
    try {
        api.loadReport("A")
    } catch (error: Exception) {
        null
    }
~~~

Thao tác cancel khi rời màn hình có thể bị chuyển thành giá trị null rồi chạy tiếp luồng xử lý lỗi không còn phù hợp. Cách xử lý trong ReportReader ở trên **ném lại CancellationException trước khi bắt lỗi khác**.

### 8.3. Timeout từ coroutine không giống timeout của socket

**withTimeout** đặt một deadline cho block coroutine, có thể bao gồm cả repository, parse, cache và network; **callTimeout** là giới hạn ở tầng OkHttp cho một HTTP call. Hai lớp này có thể cùng tồn tại nhưng không nhất thiết phải đặt trùng nhau:

~~~kotlin
import kotlinx.coroutines.withTimeoutOrNull

suspend fun loadForScreen(
    reader: ReportReader,
    reportID: String
): LoadResult? =
    withTimeoutOrNull(35_000) {
        reader.load(reportID)
    }
~~~

Ví dụ này dùng **null** để biểu thị deadline UI hết trước khi có kết quả. Trong production nên dùng một **sealed state** phân biệt timeout, huỷ của owner và các kết quả nghiệp vụ. Đặc biệt, không dùng withTimeoutOrNull với **POST không idempotent** rồi tự phát lại lệnh mới mỗi lần block trả null.

## 9. Android: scope, cancellation và kết quả đến muộn

Một request thuộc màn hình chi tiết có thể được khởi chạy trong **viewModelScope**. Khi ViewModel bị clear, các Job con nhận cancellation. Khi người dùng đổi từ báo cáo A sang B trong **cùng ViewModel**, phải chủ động hủy request A hoặc dùng cơ chế latest-wins; không mặc định rằng chỉ thay reportID trong UI sẽ hủy yêu cầu đang chạy.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

sealed interface ReportScreenState {
    data object Idle : ReportScreenState
    data class Loading(val id: String) : ReportScreenState
    data class Ready(val report: ReportDto) : ReportScreenState
    data class Failed(val id: String, val message: String) : ReportScreenState
}

class ReportDetailViewModel(
    private val reader: ReportReader
) : ViewModel() {
    private val _state =
        MutableStateFlow<ReportScreenState>(ReportScreenState.Idle)
    val state: StateFlow<ReportScreenState> = _state

    private var selectedID: String? = null
    private var loadJob: Job? = null

    fun selectReport(id: String) {
        selectedID = id
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            _state.value = ReportScreenState.Loading(id)
            val result = try {
                reader.load(id)
            } catch (cancel: CancellationException) {
                throw cancel
            }
            currentCoroutineContext().ensureActive()
            if (selectedID != id) return@launch

            _state.value = when (result) {
                is LoadResult.Success ->
                    ReportScreenState.Ready(result.report)
                is LoadResult.HttpError ->
                    ReportScreenState.Failed(id, "HTTP " + result.statusCode)
                is LoadResult.NetworkError ->
                    ReportScreenState.Failed(id, "Lỗi kết nối; có thể thử lại")
                LoadResult.UnexpectedError ->
                    ReportScreenState.Failed(id, "Không đọc được báo cáo")
            }
        }
    }
}
~~~

**Giả định:** selectReport được gọi từ UI/main thread hoặc được điều phối tuần tự; không gọi đồng thời từ nhiều thread mà không có cơ chế đồng bộ. **Job.cancel() không chờ tác vụ con hoàn tất**, còn transport/SDK bên dưới có thể không hủy ngay. Kiểm tra **selectedID** ngăn kết quả A hiển thị lên B; với nhiều lần load cùng ID, dùng thêm **generation token** khi cần phân biệt lượt cũ/mới.

### 9.1. Phân biệt thao tác hủy

| Ai hủy? | Ví dụ | Cách hiển thị |
|---|---|---|
| Người dùng bấm **Hủy tải** | Không muốn chờ GET nữa | Dừng request; không báo “mất mạng” giả. |
| Người dùng chuyển A → B | Nội dung A không còn phục vụ màn hình | Hủy A, hiển thị B; tránh callback A đến muộn. |
| ViewModel bị clear | Màn hình rời back stack/owner kết thúc | Request UI nhận cancellation, không giữ tham chiếu View. |
| Hệ điều hành kết thúc process | App không còn coroutine sống | Phục hồi từ repository khi khởi chạy lại. |
| Scheduler dừng Worker | Constraints hoặc chính sách nền thay đổi | Công việc phải phản hồi stop/cancel và để lại state có thể retry. |
| Đổi account/đăng xuất | Credentials không còn hợp lệ | Hủy request cũ, loại bỏ cache nhạy cảm đúng scope, xác minh lại quyền. |

### 9.2. Không dùng GlobalScope để giữ request cũ chạy mãi

Nếu dữ liệu chỉ dùng để hiển thị, việc UI rời màn hình thường là lý do chính đáng để cancel. Nếu có một nhiệm vụ **đã cam kết lưu/gửi** phải tồn tại sau khi đóng màn hình, dùng repository và cơ chế nền có owner rõ; **GlobalScope không bảo đảm sống qua process death** và dễ giữ callback/leak.

## 10. Android: hủy OkHttp Call khi dùng callback trực tiếp

Nếu một API cũ dùng **OkHttp Call.enqueue(...)** thay vì Retrofit suspend, giữ **Call** của đúng request để gọi **cancel()** khi owner kết thúc. Không gọi cancel trên một client dùng chung với nhiều request rồi giả định chỉ yêu cầu A bị hủy.

~~~kotlin
import java.io.IOException
import okhttp3.Call
import okhttp3.Callback
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response

fun fetchUsingCallback(
    client: OkHttpClient,
    url: String,
    onSuccess: (String) -> Unit,
    notifyFailure: (IOException) -> Unit
): Call {
    val request = Request.Builder()
        .url(url)
        .get()
        .build()

    val call = client.newCall(request)
    call.enqueue(object : Callback {
        override fun onFailure(call: Call, error: IOException) {
            if (!call.isCanceled()) notifyFailure(error)
        }

        override fun onResponse(call: Call, response: Response) {
            try {
                response.use { result ->
                    if (call.isCanceled()) return
                    if (!result.isSuccessful) {
                        notifyFailure(IOException("HTTP " + result.code))
                        return
                    }
                    onSuccess(result.body?.string().orEmpty())
                }
            } catch (io: IOException) {
                if (!call.isCanceled()) notifyFailure(io)
            }
        }
    })
    return call
}
~~~

**Đây là ví dụ cấp thấp về ownership và giải phóng response**; URL phải hợp lệ/HTTPS, response cần giới hạn kích thước và parse theo schema trước khi đi vào UI. Callback OkHttp thường không chạy trên main thread, nên **không cập nhật Android View trực tiếp trong callback**. Đối với code sản xuất, ưu tiên API suspend/adapter được kiểm thử, marshal state qua scope/dispatcher thích hợp và xử lý race giữa cancel với callback; đoạn kiểm tra isCanceled không phải bằng chứng tuyệt đối rằng callback không thể đến muộn.

### 10.1. Khi chuyển callback sang coroutine

**suspendCancellableCoroutine** có thể bọc một callback một lần. Khi coroutine bị hủy, dùng **invokeOnCancellation** để hủy đúng Call. Tuy nhiên, phải bảo đảm adapter **chỉ resume một lần**, xử lý callback cạnh tranh với cancellation và giải phóng tài nguyên. Nếu thư viện đã cung cấp suspend adapter chính thức, tránh tự viết bridge trừ khi thực sự cần.

### 10.2. Đóng stream/response trong mọi đường đi

Nếu dùng OkHttp callback hoặc streaming thủ công, phải **close Response/ResponseBody** theo contract khi đã đọc hoặc bỏ dữ liệu. Không giữ body mở vì quên cleanup lúc cancel, gây cạn connection pool và tăng lỗi kết nối. Đừng tải ảnh lớn bằng **body.string()** như mẫu text nhỏ; dùng streaming/cache và giới hạn tài nguyên phù hợp.

## 11. Android: phát hiện thay đổi kết nối qua NetworkCallback

**ConnectivityManager** cho phép theo dõi network mặc định và các capabilities. Với app cần biết lúc nào có thể gợi ý thử lại, dùng **registerDefaultNetworkCallback** trong những phiên bản API hỗ trợ, và **unregisterNetworkCallback** khi owner kết thúc. Cần quyền manifest **ACCESS_NETWORK_STATE** (đây là normal permission, không phải runtime prompt kiểu camera).

**Phân biệt quan trọng:** **onAvailable** nghĩa là network phù hợp đã xuất hiện, **không bảo đảm Internet đã được xác minh hoặc backend FieldNotes truy cập được**. Android khuyến nghị lấy capabilities từ **onCapabilitiesChanged** thay vì gọi các phương thức getNetworkCapabilities ngay bên trong callback do nguy cơ race. Trên Android 8.0+ các callback capabilities/link properties theo sau onAvailable có thứ tự được tài liệu hóa.

### 11.1. Kotlin: adapter Flow theo dõi network mặc định

~~~kotlin
import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.os.Build
import androidx.annotation.RequiresApi
import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.distinctUntilChanged

enum class NetworkHint {
    UNKNOWN, UNAVAILABLE, UNVERIFIED, VALIDATED
}

@RequiresApi(Build.VERSION_CODES.O)
fun observeDefaultNetwork(context: Context): Flow<NetworkHint> =
    callbackFlow {
        val cm = context.applicationContext
            .getSystemService(ConnectivityManager::class.java)
        val current = AtomicReference<Network?>(null)

        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                current.set(network)
                trySend(NetworkHint.UNKNOWN)
            }

            override fun onCapabilitiesChanged(
                network: Network,
                capabilities: NetworkCapabilities
            ) {
                if (current.get() != network) return
                val validated = capabilities.hasCapability(
                    NetworkCapabilities.NET_CAPABILITY_VALIDATED
                )
                trySend(
                    if (validated) NetworkHint.VALIDATED
                    else NetworkHint.UNVERIFIED
                )
            }

            override fun onLost(network: Network) {
                if (current.compareAndSet(network, null)) {
                    trySend(NetworkHint.UNAVAILABLE)
                }
            }
        }

        if (cm.activeNetwork == null) {
            trySend(NetworkHint.UNAVAILABLE)
        }
        cm.registerDefaultNetworkCallback(callback)

        awaitClose {
            cm.unregisterNetworkCallback(callback)
        }
    }.distinctUntilChanged()
~~~

**Đây là adapter minh họa dành cho Android 8.0/API 26+**, dùng điều kiện này để dựa vào thứ tự callback đã được tài liệu hóa; nếu app hỗ trợ API thấp hơn, cần adapter tương thích và test riêng. Mẫu snapshot ban đầu **activeNetwork** có thể thay đổi ngay sau khi đọc, nên callback phải được coi là nguồn cập nhật tiếp theo; không dùng snapshot làm kết luận vĩnh viễn. Khi đăng ký thất bại hoặc vượt hạn callback, cần xử lý exception tại tầng caller, không mặc định Flow luôn khởi chạy.

**Giới hạn:** trạng thái **VALIDATED** chỉ là xác nhận Internet theo cơ chế Android; **không chứng minh API riêng, DNS của endpoint, TLS, token hoặc route còn hợp lệ**. Có thể kiểm tra thêm **NET_CAPABILITY_INTERNET, NET_CAPABILITY_NOT_METERED** hay tính chất transport khi có mục đích cụ thể; không suy ra mạng Wi-Fi luôn miễn phí hoặc không giới hạn.

### 11.2. Không tạo NetworkCallback mới mỗi lần recomposition

Nếu mỗi lần Composable render lại tự đăng ký callback mới, app có thể rò listener và chạm giới hạn callback của hệ thống. Đặt monitor trong một repository/service có **owner, lifecycle và sharing policy** rõ; thu thập qua **collectAsStateWithLifecycle** hoặc collector phù hợp.

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.StateFlow

@Composable
fun ConnectivityBanner(networkHint: StateFlow<NetworkHint>) {
    val hint by networkHint.collectAsStateWithLifecycle()

    when (hint) {
        NetworkHint.UNAVAILABLE -> Text("Không thấy kết nối mạng")
        NetworkHint.UNVERIFIED -> Text("Chưa xác minh được Internet")
        NetworkHint.UNKNOWN -> Text("Đang kiểm tra kết nối")
        NetworkHint.VALIDATED -> Text("Có kết nối mạng")
    }
}
~~~

Những dòng chữ trên chỉ phản ánh **network hint**, không nói **server đã đồng bộ**. Với màn hình có bản nháp, trạng thái **Đã lưu trên thiết bị/Chờ đồng bộ/Đã đồng bộ** phải lấy từ repository riêng.

### 11.3. Wi-Fi → mạng di động không phải chỉ một boolean

Trong chuyển mạng, có thể có nhiều event: network cũ mất, network mới xuất hiện, capabilities thay đổi và các socket đang mở bị ảnh hưởng. Một request có thể tiếp tục hoặc thất bại tùy client/OS/transport; **không tự hủy và gửi lại tất cả request** khi bất kỳ callback mạng nào xuất hiện.

Đặt chính sách ở tầng repository/scheduler:

- GET màn hình có thể dùng cache và retry nếu còn cần.
- POST chưa xác nhận phải đối soát bằng operationID.
- Upload lớn cân nhắc dữ liệu di động tốn phí, Low Data Mode/metered network và lựa chọn người dùng.
- Một event kết nối trở lại không được đánh dấu đã sync hoặc tự mở đồng loạt hàng chục request.

## 12. Retry: khi nào, bao nhiêu lần và chờ thế nào?

Retry giúp xử lý sự cố tạm thời, nhưng **không phải mọi lỗi đều được retry**. Một retry policy nên có:

1. **Phân loại** lỗi tạm/không tạm.
2. **Số lần thử tối đa** và/hoặc tổng ngân sách thời gian.
3. **Backoff** tăng dần và **jitter** để tránh nhiều máy cùng gọi lại.
4. **Retry-After** từ server khi HTTP status/hợp đồng cho phép.
5. **Idempotency hoặc đối soát** cho thao tác ghi.
6. **Cancellation** nếu tác vụ không còn hợp lệ; không tiếp tục retry sau khi người dùng hủy.
7. **Quan sát** số lần thử, lỗi cuối, tình trạng pin/mạng và kết quả nghiệp vụ.

### 12.1. Kotlin: retry có giới hạn, bảo toàn cancellation

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

suspend fun <T> retryTransient(
    maxAttempts: Int = 3,
    shouldRetry: (Exception) -> Boolean,
    operation: suspend () -> T
): T {
    require(maxAttempts in 1..5)
    var attempt = 1

    while (true) {
        try {
            return operation()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            if (attempt >= maxAttempts || !shouldRetry(error)) {
                throw error
            }
            val backoffMs = 250L * (1L shl (attempt - 1))
            delay(backoffMs)
            attempt += 1
        }
    }
}
~~~

Đây là **backoff tăng theo lũy thừa 2 nhưng chưa có jitter**, cố ý tách điểm chọn delay để người học bổ sung. Một sản phẩm thật nên điều chỉnh giới hạn, jitter, Retry-After và deadline, không dùng ví dụ này làm thuật toán cho mọi endpoint. Hàm này chưa giới hạn tổng thời gian ngoài số lần; những thao tác không có timeout nội tại vẫn có thể treo quá lâu.

### 12.2. Retry-After và giới hạn phía server

Khi nhận **429 Too Many Requests** hoặc một số phản hồi như **503** có hướng dẫn Retry-After, cần xem định dạng delay-seconds/HTTP-date và policy của server. Không bỏ qua hướng dẫn rate limit rồi tạo một vòng gọi càng lúc càng dày. Đồng thời, nếu request là mutation, phải bảo đảm retry giữ **cùng operationID**.

### 12.3. Không dùng sự kiện “online” làm công tắc gửi ngay mọi thứ

Khi hàng trăm thiết bị cùng có Wi-Fi trở lại, nếu mỗi NetworkCallback kích hoạt upload ngay lập tức, backend có thể nhận **retry storm**. Thay vào đó, enqueue công việc theo owner, điều kiện và backoff, giới hạn concurrency và ưu tiên theo mức quan trọng. Với Android có thể giao WorkManager quản lý constraints; với iOS chọn API nền phù hợp.

## 13. Outbox ngoại tuyến: trạng thái bền vững trước khi thử gửi

Đối với FieldNotes, một báo cáo có thể được tạo khi hoàn toàn không có mạng. Nếu chỉ giữ request trong RAM hoặc một coroutine, dữ liệu/lệnh gửi sẽ biến mất khi app bị hệ điều hành kết thúc. **Outbox pattern** lưu những thao tác cần gửi trong database cùng bản ghi nghiệp vụ; một worker đọc hàng đợi và đồng bộ khi phù hợp.

### 13.1. Mô hình dữ liệu đề xuất

| Trường | Ví dụ | Tại sao cần? |
|---|---|---|
| **localDraftID** | draft-A | Định danh bản nháp ổn định ngay cả khi server chưa cấp ID. |
| **operationID** | op-A-create-001 | Idempotency key giữ nguyên qua các lần retry cùng một lệnh. |
| **operationType** | CreateReport | Phân biệt tạo, cập nhật, xóa hoặc đính kèm. |
| **revision** | 3 | Phát hiện bản nháp đã được sửa trong lúc request cũ đang gửi. |
| **payloadRef** | Bản ghi/tệp trong storage | Không lệ thuộc một object ViewModel còn sống. |
| **syncStatus** | Pending / Sending / AwaitingConfirmation / Synced / NeedsAttention | Phân biệt đã gửi request với đã được server xác nhận. |
| **attemptCount** | 2 | Hỗ trợ retry policy và quan sát lỗi. |
| **serverReportID** | null hoặc report-901 | Gắn bản ghi local với kết quả được backend xác nhận. |

### 13.2. Một state machine bền vững

~~~mermaid
stateDiagram-v2
    [*] --> LocalDraft
    LocalDraft --> Pending: Lưu cục bộ thành công + enqueue
    Pending --> Sending: Worker nhận lệnh
    Sending --> Synced: Backend xác nhận commit
    Sending --> AwaitingConfirmation: Timeout / response mất, commit chưa rõ
    Sending --> Pending: Lỗi tạm trước khi xác nhận, retry có policy
    Sending --> NeedsAttention: Lỗi không retry được
    AwaitingConfirmation --> Synced: Tra cứu operationID và thấy commit
    AwaitingConfirmation --> Pending: Đối soát cho phép retry cùng operationID
    NeedsAttention --> Pending: Người dùng sửa lỗi / cấp quyền lại
~~~

**Điểm thực thi:** trạng thái **Sending** có thể tồn tại sau process death mà không còn worker thật. Khi khởi động, repository phải có chính sách phát hiện lease/timestamp cũ rồi trả về **AwaitingConfirmation/Pending** có kiểm soát, không để hàng đợi kẹt mãi ở Sending. Với revision mới, tránh ghi ACK của payload cũ vào trạng thái của phiên bản đang sửa.

### 13.3. Idempotency không phải số lần gọi HTTP bằng một

Client có thể phát cùng request nhiều lần do retry; chính backend cần hiểu **operationID** theo phạm vi account/endpoint và xử lý lặp như **cùng một thao tác** trong thời hạn hợp đồng. Nếu server không có idempotency, có thể cần một API tra cứu theo client-generated ID trước khi gửi lại. **Không tái tạo operationID mỗi lần Worker chạy**.

### 13.4. Xác nhận lưu cục bộ khác xác nhận đồng bộ

~~~text
Người dùng nhấn Lưu
  → repository validate và ghi database/tệp
  → ghi outbox operation cùng transaction phù hợp
  → xác nhận ghi thành công
  → UI: Đã lưu trên thiết bị, chờ đồng bộ

Worker được scheduler gọi khi đủ điều kiện
  → gửi operationID + payload/revision
  → nhận xác nhận backend hoặc đối soát trạng thái
  → database cập nhật Synced
  → UI: Đã đồng bộ
~~~

Nếu ảnh được lưu ở nơi khác database, phải bảo đảm mối liên kết bản nháp–ảnh vẫn hợp lệ trong thời gian chờ sync, có cleanup/migration/retention phù hợp. Không giữ URI tạm từ picker rồi khẳng định ảnh đã được lưu bền vững.

## 14. Android: WorkManager khi công việc phải vượt khỏi màn hình

**WorkManager** là lựa chọn phù hợp cho nhiều loại công việc nền cần được lên lịch và phục hồi sau khi ứng dụng không còn hiển thị, tuân theo constraints và chính sách của Android. Nó **không bảo đảm chạy ngay khi nhận onAvailable**, không bảo đảm chạy đúng một thời điểm, và không thay backend idempotency.

### 14.1. Tạo yêu cầu đồng bộ có network constraint

~~~kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun enqueueOutboxSync(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
        .setConstraints(constraints)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            10,
            TimeUnit.SECONDS
        )
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "fieldnotes-outbox-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

**OutboxSyncWorker** là kiểu sẽ được dự án định nghĩa. **CONNECTED** chỉ là constraint mạng, không bảo đảm backend có thể liên lạc. **KEEP** tránh enqueue song song nhiều work có cùng tên khi một work chưa kết thúc, nhưng **không** bảo đảm operation trên backend được thực hiện đúng một lần. Khi work cũ đã hoàn tất và xuất hiện dữ liệu mới, hệ thống cần enqueue một lần khác theo policy.

### 14.2. CoroutineWorker phân loại retry và cancellation

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.io.IOException
import kotlinx.coroutines.CancellationException

interface OutboxSynchronizer {
    suspend fun syncPending(): SyncOutcome
}

enum class SyncOutcome {
    COMPLETE, TEMPORARY_FAILURE, NEEDS_USER_ACTION
}

class OutboxSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val synchronizer =
            (applicationContext as FieldNotesApp).outboxSynchronizer

        return try {
            when (synchronizer.syncPending()) {
                SyncOutcome.COMPLETE -> Result.success()
                SyncOutcome.TEMPORARY_FAILURE -> Result.retry()
                SyncOutcome.NEEDS_USER_ACTION -> Result.failure()
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (io: IOException) {
            Result.retry()
        }
    }
}
~~~

**FieldNotesApp** là class giả định của bài; ứng dụng thực nên dùng **dependency injection và WorkerFactory** phù hợp thay vì cast nếu architecture khác. Những lỗi không được bắt sẽ theo hợp đồng WorkManager/CoroutineWorker; production nên có phân loại và xử lý lỗi bảo đảm outbox state được cập nhật nhất quán. **NEEDS_USER_ACTION** không được xóa thao tác khỏi database; nó chỉ nói work hiện tại không thể retry tự động cho tới khi người dùng sửa điều kiện (ví dụ đăng nhập lại).

### 14.3. WorkManager có thể dừng giữa chừng

Khi constraints không còn thỏa mãn hoặc OS thay đổi chính sách, một Worker có thể bị dừng; coroutine phải hợp tác cancellation và **không giữ mutex/file lock vô hạn**. Sau khi chạy lại, đọc outbox từ storage, dùng operationID giống cũ và đối soát các operation có trạng thái không chắc chắn.

**Không dùng onStop/onDestroy của Activity để “gửi nốt một lần”** như cơ chế đảm bảo duy nhất: callback lifecycle không hứa đủ thời gian hoàn tất HTTP trước khi tiến trình kết thúc.

## 15. iOS: URLSessionConfiguration và timeout

**URLSession** là API mạng nền tảng iOS. Với một URLSession dùng cho request thông thường, có thể cấu hình:

- **timeoutIntervalForRequest**: khoảng tối đa chờ **dữ liệu bổ sung**, thường được reset khi dữ liệu mới đến. Không phải giới hạn cứng tổng thời gian một response streaming.
- **timeoutIntervalForResource**: thời gian tối đa resource request được phép thực hiện theo hợp đồng URLSession.
- **waitsForConnectivity**: yêu cầu session có thể chờ khi chưa có kết nối thích hợp thay vì fail ngay, theo policy/loại session.
- **allowsCellularAccess**, **allowsExpensiveNetworkAccess**, **allowsConstrainedNetworkAccess**: cân nhắc chính sách dùng mạng di động/metered/Low Data Mode theo nhu cầu và phiên bản OS.

### 15.1. Swift: URLSession có cấu hình giới hạn

~~~swift
import Foundation

enum TransportError: Error {
    case invalidResponse
    case httpStatus(Int)
}

actor ReportTransport {
    private let session: URLSession

    init() {
        let configuration = URLSessionConfiguration.default
        configuration.timeoutIntervalForRequest = 15
        configuration.timeoutIntervalForResource = 60
        configuration.waitsForConnectivity = true
        session = URLSession(configuration: configuration)
    }

    func getData(from url: URL) async throws -> Data {
        let (data, response) = try await session.data(from: url)
        guard let http = response as? HTTPURLResponse else {
            throw TransportError.invalidResponse
        }
        guard (200...299).contains(http.statusCode) else {
            throw TransportError.httpStatus(http.statusCode)
        }
        return data
    }
}
~~~

**Giả định API:** ví dụ dùng API async **URLSession.data(from:)**, có mặt trên các phiên bản iOS hỗ trợ Swift concurrency/URLSession async APIs (thường chọn iOS 15+ cho mẫu này). 15 và 60 giây **chỉ là giá trị minh họa**, không áp cho mọi endpoint; việc session chờ connectivity vẫn chịu các giới hạn, cancellation và policy OS.

**timeoutIntervalForRequest** là khoảng chờ dữ liệu tiếp theo theo tài liệu Apple, có thể được reset khi nhận dữ liệu; nếu muốn một **deadline nghiệp vụ** xuyên nhiều request, cần thiết kế thêm thay vì coi tham số này đủ dùng.

### 15.2. Không coi 2xx là toàn bộ kết quả nghiệp vụ

Sau khi URLSession trả data/response, code phải:

1. Kiểm tra HTTP status có hợp lệ với endpoint không.
2. Giải mã body theo schema và version có kiểm soát.
3. Kiểm tra ID/revision khớp request đang có hiệu lực.
4. Phân biệt ack của một POST với một response từ cache hoặc lỗi 202 Accepted khi backend xử lý bất đồng bộ.
5. Chỉ phát state “Đã đồng bộ” sau khi hợp đồng server xác nhận thật.

Không log toàn bộ body hay access token khi parse lỗi, đặc biệt với báo cáo hiện trường và ảnh.

## 16. iOS: hủy Task hoặc URLSessionTask đúng owner

Với Swift async/await, **Task.cancel()** gửi yêu cầu cancellation; tác vụ URLSession async có thể phản hồi và ném lỗi theo contract. Trong API callback truyền thống, giữ **URLSessionDataTask** rồi gọi **cancel()** khi không còn cần. Hủy task không đồng nghĩa server rút lại transaction đã commit.

### 16.1. ViewModel theo ID màn hình

~~~swift
import Foundation
import Combine

@MainActor
final class ReportScreenModel: ObservableObject {
    @Published private(set) var text = "Chưa chọn báo cáo"

    private let transport = ReportTransport()
    private var task: Task<Void, Never>?
    private var selectedReportID: String?

    func select(_ id: String, url: URL) {
        task?.cancel()
        selectedReportID = id
        text = "Đang tải"

        task = Task { [weak self] in
            guard let self else { return }

            do {
                let data = try await transport.getData(from: url)
                try Task.checkCancellation()
                guard selectedReportID == id else { return }
                // Chỉ minh họa text; app thật cần decode JSON an toàn.
                text = String(decoding: data, as: UTF8.self)
            } catch is CancellationError {
                // Owner đã hủy: không hiển thị lỗi mạng giả.
            } catch let error as URLError where error.code == .cancelled {
                // URLSession hủy transport.
            } catch {
                if selectedReportID == id && !Task.isCancelled {
                    text = "Không tải được báo cáo"
                }
            }
        }
    }

    func stopLoading() {
        task?.cancel()
        task = nil
    }
}
~~~

**Giới hạn:** class này dùng **Task không có cấu trúc cha trực tiếp với View lifecycle**, nên UI/coordinator cần gọi stopLoading khi không còn cần; không dựa vào deinit để hủy vì Task có thể giữ object trong lúc await. ReportTransport được định nghĩa là **actor** để minh họa cô lập dependency dùng chung; với Swift 6 strict concurrency vẫn cần kiểm tra yêu cầu **Sendable/actor isolation** của các dữ liệu và dependency trong dự án. Mẫu này chỉ minh họa GET; dùng ID và generation nếu nhiều lần chọn cùng bản ghi cần phân biệt request.

### 16.2. URLSessionTask callback

~~~swift
import Foundation

func startLegacyDataTask(
    session: URLSession,
    url: URL,
    onComplete: @escaping (Result<Data, Error>) -> Void
) -> URLSessionDataTask {
    let task = session.dataTask(with: url) { data, response, error in
        if let error {
            onComplete(.failure(error))
            return
        }
        guard let data else {
            onComplete(.failure(TransportError.invalidResponse))
            return
        }
        onComplete(.success(data))
    }
    task.resume()
    return task
}
~~~

Hàm trả **URLSessionDataTask** để caller lưu và gọi **cancel()** theo lifecycle. Callback có thể được gọi với lỗi hủy, nên owner không được coi mọi callback thất bại là “mất mạng”. Ví dụ chưa kiểm HTTP status và body schema, cần bổ sung ở tầng repository; callback không mặc nhiên chạy trên main thread.

## 17. iOS: theo dõi network path qua NWPathMonitor

**NWPathMonitor** của Network.framework giúp quan sát thay đổi của network path: trạng thái **satisfied/unsatisfied**, mạng có thể bị coi là **expensive** hoặc **constrained**. Thông tin này giúp UI biết khi nào nên thông báo offline hoặc điều chỉnh chính sách upload. Nhưng **path satisfied không chứng minh FieldNotes backend truy cập được**.

### 17.1. Swift: adapter có owner và cleanup

~~~swift
import Foundation
import Network

final class PathObserver {
    private let monitor = NWPathMonitor()
    private let queue = DispatchQueue(label: "FieldNotes.PathObserver")

    var onUpdate: ((Bool, Bool, Bool) -> Void)?
    private var started = false
    private var stoppedPermanently = false

    func start() {
        guard !started && !stoppedPermanently else { return }
        started = true

        monitor.pathUpdateHandler = { [weak self] path in
            let available = path.status == .satisfied
            let expensive = path.isExpensive
            let constrained = path.isConstrained

            DispatchQueue.main.async { [weak self] in
                self?.onUpdate?(available, expensive, constrained)
            }
        }
        monitor.start(queue: queue)
    }

    func stop() {
        guard started else { return }
        monitor.cancel()
        monitor.pathUpdateHandler = nil
        started = false
        stoppedPermanently = true
    }
}
~~~

**Giả định:** đoạn mã hướng tới iOS 13+ vì sử dụng **isConstrained**; một NWPathMonitor đã cancel không được xem như object có thể start lại tùy ý, nên khi cần theo dõi một phiên mới hãy tạo monitor/observer mới theo contract API. Với Swift concurrency strict mode, đồng bộ callback và isolation cần được review theo target; ví dụ sử dụng main queue cho callback UI.

### 17.2. Path monitor hỗ trợ chính sách, không thay request

| Tín hiệu | Được làm | Không được suy ra |
|---|---|---|
| **.unsatisfied** | Thông báo không có path, hiển thị cache, chờ scheduler | Chắc chắn dữ liệu trong backend không đổi. |
| **.satisfied** | Cho phép cơ chế retry theo policy xem xét chạy | Server cụ thể đã online/đăng nhập hợp lệ. |
| **isExpensive** | Trì hoãn ảnh dung lượng lớn nếu sản phẩm/người dùng mong muốn | Mọi kết nối expensive đều cấm gửi dữ liệu quan trọng. |
| **isConstrained** | Tối ưu dữ liệu cho Low Data Mode theo yêu cầu | Có thể bỏ qua mọi giới hạn foreground/background OS. |

### 17.3. waitsForConnectivity không phải một hàng đợi nghiệp vụ

Khi **waitsForConnectivity** cho phép URLSession chờ path phù hợp, request vẫn phụ thuộc **timeout, cancellation và session lifetime**. Nó không thay outbox/database cho biên bản đã cam kết, không hứa URLSession thường tiếp tục sau process death, và không tự đối soát một POST khi mất response.

## 18. iOS: background URLSession và những hạn chế của hệ điều hành

Nếu cần **upload/download file dài** được hệ điều hành quản lý, **background URLSession** có cơ chế riêng với identifier, delegate và file-based transfer. Không thay bằng một Task thông thường rồi cho rằng nó sẽ sống sau khi app bị terminate. Đối với xử lý định kỳ/deferrable, có thể dùng **BGTaskScheduler** hoặc background mode phù hợp tính năng; các cơ chế này có quy tắc và điều kiện OS riêng.

~~~swift
import Foundation

func makeBackgroundTransferConfiguration() -> URLSessionConfiguration {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.fieldnotes.upload"
    )
    config.isDiscretionary = true
    return config
}
~~~

**Đây chỉ là cấu hình minh họa**, chưa thể thực thi upload: cần tạo URLSession với **delegate** và session identifier nhất quán, dùng API upload/download và file thích hợp, xử lý callback nền, khôi phục session khi app được hệ thống đánh thức và bảo vệ đường dẫn tệp còn tồn tại. Không tự bật background mode không liên quan hoặc khẳng định hệ điều hành sẽ chạy ngay. Khi user force-quit hoặc policy nền hạn chế, hành vi khác với chuyển app thông thường.

### 18.1. Hủy một background transfer

Người dùng có thể chủ động hủy transfer, nhưng việc **xóa toàn bộ bản nháp cục bộ** là một lệnh nghiệp vụ khác. Nếu server đã nhận một phần hoặc đã commit, cần đối soát trạng thái chứ không hiển thị rằng dữ liệu đã bị thu hồi hoàn toàn chỉ vì client cancel.

### 18.2. So sánh hai nền tảng

| Vấn đề | Android | iOS |
|---|---|---|
| Request HTTP thông thường | OkHttp/Retrofit hoặc client được chọn | URLSession |
| Giới hạn thời gian | connect/read/write/call timeout, coroutine deadline | request inactivity/resource timeout, app deadline |
| Hủy request UI | Coroutine Job/Call.cancel | Task.cancel/URLSessionTask.cancel |
| Theo dõi network | ConnectivityManager.NetworkCallback | NWPathMonitor |
| Kiểm soát mạng metered | NetworkCapabilities và policy | Path expensive/constrained và URLSession config |
| Công việc bền vững | WorkManager và outbox database | Background URLSession/BGTaskScheduler theo loại tác vụ và persistent state |
| Nguồn sự thật của bản nháp | Database/repository | Database/repository |
| Exactly-once ở backend | Idempotency/reconciliation | Idempotency/reconciliation |

Không thể dịch máy móc **callTimeout = timeoutIntervalForRequest**: hai API có **ngữ nghĩa khác nhau**. Khi sản phẩm đa nền tảng muốn hành vi nhất quán, định nghĩa **deadline/UX/error taxonomy chung** ở tầng nghiệp vụ rồi cấu hình từng client theo khả năng nền tảng.

### 18.3. Nếu chọn Flutter, React Native hoặc Kotlin Multiplatform

Một kiến trúc đa nền tảng có thể chia sẻ **error taxonomy, retry policy, deadline nghiệp vụ và outbox state machine**, nhưng vẫn phải kiểm tra cách thư viện/plugin chuyển cancellation tới **native HTTP call**, xử lý chuyển mạng và tuân thủ scheduler của Android/iOS.

| Nội dung có thể dùng chung | Nội dung cần kiểm tra theo nền tảng |
|---|---|
| Phân loại HTTP status, lỗi có thể retry | Loại exception/cancellation thực tế của client/plugin. |
| OperationID/idempotency và revision | Native storage, worker/transfer background, quyền. |
| UI state offline/pending/synced | Connectivity callback, app/scene lifecycle và đường mạng. |
| Ngân sách thời gian theo use case | Socket/request/overall timeout của HTTP implementation. |
| Test fake backend và đối soát nghiệp vụ | Test Wi-Fi/cellular, process death và force-stop/force-quit. |

Không suy ra một **Future/Promise bị bỏ qua** đồng nghĩa socket đã bị hủy; phải xem API hủy của network library và đường đi qua bridge. Khi đánh giá chi phí đa nền tảng, tính cả phần test plugin, background constraints, notification, token storage và bảo trì ứng dụng theo từng OS.

## 19. UI state: nói đúng điều ứng dụng biết

Ứng dụng không chỉ có **Loading** và **Error**. Khi mạng yếu, nhiều trạng thái có giá trị riêng với người dùng:

| Trạng thái | Ý nghĩa đáng tin | Thông điệp gợi ý |
|---|---|---|
| **LoadingRemote** | Đang thử đọc dữ liệu từ backend | “Đang tải thông tin…” |
| **CachedData** | Đang hiển thị dữ liệu có sẵn trong thiết bị, có thể chưa mới | “Đang xem dữ liệu đã lưu” |
| **Offline** | Không có network phù hợp theo tín hiệu hiện tại | “Không có kết nối. Bạn vẫn có thể lưu nháp.” |
| **ReachabilityUnknown** | Có network path nhưng chưa xác minh API | “Chưa kết nối được dịch vụ. Hãy thử lại.” |
| **SavingLocal** | Đang ghi vào database/file | “Đang lưu bản nháp…” |
| **SavedLocal** | Repository xác nhận ghi bền vững | “Đã lưu trên thiết bị” |
| **PendingSync** | Có operation chờ gửi/đối soát | “Đang chờ đồng bộ” |
| **AwaitingConfirmation** | Client chưa biết server có commit hay không | “Đang kiểm tra kết quả gửi” |
| **Synced** | Backend đã xác nhận trạng thái tương ứng | “Đã đồng bộ” |
| **NeedsAttention** | Không thể xử lý tự động, cần sửa quyền/nội dung | “Cần đăng nhập lại để tiếp tục” |

### 19.1. Cập nhật banner không được xóa nội dung

Khi mạng chập chờn, không xóa toàn bộ báo cáo đang được kỹ thuật viên chỉnh sửa chỉ để hiển thị một trang lỗi toàn màn hình. Nếu repository có bản nháp cục bộ hợp lệ, UI có thể **giữ dữ liệu, hiển thị banner offline và cho người dùng tiếp tục công việc**. Nếu một thao tác bắt buộc phải trực tuyến, chỉ khóa thao tác đó và giải thích rõ.

### 19.2. Nút Thử lại phải có ngữ nghĩa

- **Retry GET:** nạp lại nội dung khi màn hình vẫn cần dữ liệu và session còn hợp lệ.
- **Retry upload:** phải giữ operationID và kiểm tra trạng thái nghiệp vụ trước hoặc trong retry.
- **Retry login:** không tự gửi password nhiều lần hoặc che lỗi khóa tài khoản.
- **Retry permission:** quyền hệ điều hành không phải lỗi mạng; phải theo API và UI của OS.
- **Retry cancelled:** nếu người dùng đã chủ động hủy, chỉ bắt đầu lại khi người dùng yêu cầu.

### 19.3. Loading có thể kéo dài mà UI vẫn phải truy cập được

Một spinner vô hạn không phải là chiến lược xử lý mạng. Khi request quá hạn, cần thông báo và đường Retry/Quay lại/Xem dữ liệu offline nếu phù hợp. Với trợ năng, thông tin thay đổi nên có nhãn đọc được bởi **TalkBack/VoiceOver**; không chỉ đổi màu chấm mạng.

## 20. Khi mạng chuyển giữa Wi-Fi, cellular và VPN

Một kết nối có thể thay đổi mà **UI không có sự kiện rõ “offline rồi online”**. Ví dụ hệ điều hành chọn network mặc định mới trước khi network cũ ngắt hoàn toàn. Một HTTP client có thể giữ connection cũ một thời gian, retry nội bộ hoặc ném transport error; ứng dụng không được dự đoán chắc cách xử lý chỉ từ tên Wi-Fi/cellular.

### 20.1. Kịch bản chuyển mạng mẫu

~~~text
T0: Network mặc định Wi-Fi, GET báo cáo A bắt đầu.
T1: Người dùng đi ra khỏi vùng Wi-Fi.
T2: Android/iOS chọn đường cellular phù hợp.
T3: GET A có thể hoàn tất, timeout hoặc bị lỗi connectionLost.
T4: Repository phân loại kết quả; nếu A còn cần thì retry có policy.
T5: Người dùng chuyển sang báo cáo B; request A không được ghi lên B.
T6: Nếu có outbox, scheduler tự xử lý theo constraints, không dựa
    vào một sự kiện connectivity đơn lẻ để quyết định đã đồng bộ.
~~~

### 20.2. VPN, proxy và captive portal

| Hiện tượng | Vì sao quan trọng? | Cách ứng dụng phản hồi |
|---|---|---|
| **Captive portal** | Có Wi-Fi nhưng request HTTPS có thể thất bại/chưa thông Internet | Đừng báo server lỗi dữ liệu; có thể hướng dẫn kết nối mạng. |
| **VPN thay đổi** | Network path, DNS và route có thể đổi giữa chừng | Tôn trọng OS, thử lại có điều kiện và không ghi nhầm kết quả. |
| **Proxy doanh nghiệp** | Có thể hạn chế endpoint hoặc thay chính sách kết nối | Báo mã lỗi hữu ích, không vô hiệu hóa TLS. |
| **DNS tạm lỗi** | Network vẫn present nhưng host không resolve được | Retry giới hạn nếu còn cần; phân biệt với lỗi parse. |
| **Low Data Mode/metered** | Upload ảnh lớn có thể tốn chi phí | Cho phép policy dữ liệu và lựa chọn người dùng. |
| **Mạng liên tục lên/xuống** | Nhiều callback và retry trùng | Debounce/coalesce ở tầng điều phối, concurrency cap. |

**Không triển khai một health-check liên tục 1 giây/lần** chỉ để quyết định có Internet. Việc này tốn pin và dữ liệu, có thể bị chặn bởi mạng doanh nghiệp và vẫn không chứng minh request nghiệp vụ sẽ thành công. Khi cần kiểm tra backend thật, dùng endpoint thích hợp với tần suất và policy rõ.

## 21. Phiên đăng nhập, refresh token và quyền truy cập

Lỗi HTTP **401** có thể liên quan token hết hạn, không phải mất kết nối. Một client có thể thử refresh token theo cơ chế được sản phẩm/backend cho phép; nhưng không nên để mười request đang chạy cùng thực hiện **mười refresh** rồi ghi đè token của nhau.

### 21.1. Refresh có kiểm soát

Một kiến trúc thường có:

1. Credential store bảo vệ token theo quy định OS.
2. Một **refresh coordinator** giới hạn số thao tác refresh đồng thời cho cùng account.
3. Các request có thể chờ refresh hợp lệ thay vì tự tạo refresh trùng.
4. Nếu refresh không thành công vì phiên bị thu hồi, chuyển sang authentication flow.
5. Mọi retry sau refresh vẫn phải kiểm tra quyền, reportID và cancellation của owner.

Đừng tự động retry một **mutation chưa rõ kết quả** với credentials mới nếu không có cơ chế idempotency/đối soát; xác thực là một vấn đề riêng với cam kết backend.

### 21.2. Đăng xuất phải đổi ownership

Khi kỹ thuật viên A đăng xuất và B đăng nhập:

- Hủy request UI còn thuộc account A.
- Không dùng response A đến muộn để hiển thị dữ liệu cho B.
- Tách cache/outbox theo account hoặc áp dụng chính sách mã hóa và cô lập dữ liệu.
- Không xóa bản nháp chưa đồng bộ trái chính sách sản phẩm; bảo vệ nó đúng owner.
- Refresh token và đồng bộ nền cần kiểm tra lại session/authorization trước khi thao tác.

### 21.3. HTTPS và xác thực server

Kết nối HTTPS cần kiểm tra certificate/hostname theo hệ điều hành và client; không tắt xác thực TLS để “vượt lỗi mạng”. Khi triển khai **certificate pinning**, cân nhắc vòng đời certificate/backup pin và quy trình cập nhật để không khóa người dùng ngoài ý muốn. Không gửi token hoặc payload nhạy cảm qua query string/log khi retry.

## 22. Theo dõi chất lượng và vận hành sau phát hành

Timeout quá ngắn có thể tạo lỗi giả; timeout quá dài làm người dùng chờ và tăng tài nguyên tiêu thụ. Chọn timeout dựa vào **đo lường theo endpoint và kiểu mạng**, không chỉ một con số cảm tính.

### 22.1. Những chỉ số nên quan sát

| Chỉ số | Mục đích | Lưu ý an toàn |
|---|---|---|
| **Request latency** theo endpoint family | Xem p50/p95/p99 và độ phân tán | Không log full URL chứa ID/token nhạy cảm. |
| **Connect/read/call timeout rate** | Biết lỗi thuộc tầng nào | Ghi taxonomy an toàn, không body. |
| **Cancellation reason** | Phân biệt navigation, user cancel và timeout | Không coi mọi cancel là lỗi sản phẩm. |
| **Retry attempts** | Phát hiện retry storm và quá nhiều backoff | Phân biệt client retry với OkHttp internal retry. |
| **Outbox age** | Báo cáo đang chờ đồng bộ quá lâu? | Không đưa nội dung bản nháp vào telemetry. |
| **AwaitingConfirmation** | Bao nhiêu lệnh chưa đối soát sau timeout? | Quan trọng với mutation. |
| **Duplicate operation prevention** | Theo dõi idempotency/đối soát | Dùng mã operation test/hệ thống hạn chế lộ dữ liệu. |
| **Battery/mobile data** | Worker có tiêu tốn pin/dữ liệu quá mức? | Theo dõi tổng hợp và tôn trọng privacy. |
| **Task success rate** | Người dùng có lưu/gửi báo cáo hoàn chỉnh không? | Không chỉ tối ưu một chỉ số latency. |

### 22.2. Không đánh đồng lỗi do người dùng với lỗi server

Nếu người dùng bấm Back làm hủy GET, đó không nhất thiết là **network error**. Nếu server trả HTTP 403, đó thường là lỗi quyền cần xử lý, không nên tăng retry. Thống kê cần tách rõ để một thay đổi UX dẫn tới nhiều navigation cancel không bị hiểu nhầm là hệ thống mạng giảm chất lượng.

### 22.3. Kế hoạch rollout an toàn

- Đặt baseline timeout/error/latency trước khi đổi config.
- Thử từng nhóm endpoint hoặc cohort nhỏ thay vì đổi toàn bộ HTTP stack.
- Theo dõi thành công của **tác vụ người dùng**, số retry và battery/data.
- Có cách rollback timeout policy mà không rollback database schema/outbox mất tương thích.
- Nếu phát hiện nhiều bản ghi backend trùng, ưu tiên dừng lệnh mutation retry nguy hiểm trước khi tối ưu tốc độ.

## 23. Chiến lược kiểm thử từ unit đến thiết bị thật

Kiểm thử timeout và đổi mạng cần nhiều lớp. Không một **MockWebServer**, stub URLProtocol, emulator hay test scheduler riêng lẻ đủ chứng minh toàn bộ hành vi ngoài công trường.

| Lớp kiểm thử | Công cụ/ví dụ | Điều cần xác minh |
|---|---|---|
| **Unit test chính sách** | Fake clock/scheduler, giả lập HTTP error | Deadline, retry count, backoff, phân loại lỗi và giữ cancellation. |
| **HTTP integration Android** | OkHttp MockWebServer hoặc server test kiểm soát | Delay headers/body, lỗi kết nối, redirect, timeout/cancel. |
| **HTTP integration iOS** | URLProtocol stub hoặc server test phù hợp | URLSession status, timeout, cancel và decoding. |
| **Repository integration** | Database test + fake backend | Outbox transaction, operationID/revision, retry sau restart. |
| **Android lifecycle** | Fragment/Compose UI & instrumentation | Cancel khi đổi route, unregister NetworkCallback, không rò View. |
| **iOS UI/lifecycle** | XCTest/XCUITest + device | Task cancellation, NWPathMonitor owner, scene và background. |
| **Thiết bị thật** | Wi-Fi/cellular/VPN/captive portal theo môi trường kiểm soát | Chuyển đường mạng, mất sóng, Low Data Mode/metered. |
| **Backend contract** | Idempotency, conflict, authorization tests | Một operationID không tạo hai bản ghi khi retry. |
| **End-to-end offline** | Ngắt mạng, lưu, kill app, mở lại, đồng bộ | Không mất dữ liệu; trạng thái thông báo đúng. |

### 23.1. Mô phỏng timeout đúng tầng

- **Connect timeout:** mô phỏng kết nối không hoàn thành theo môi trường test thích hợp; một server trả chậm sau khi connect không phải connect timeout.
- **Read timeout:** cho server nhận request nhưng trì hoãn dữ liệu cần đọc hoặc gửi từng phần, kiểm tra giới hạn khoảng không có dữ liệu.
- **Write timeout:** kiểm thử upload/request body trong điều kiện đầu đọc chậm, tránh nhầm với server trả response chậm.
- **Overall timeout:** kéo dài nhiều giai đoạn để xác minh giới hạn tổng call, kể cả khi từng read nhỏ vẫn có tiến triển.
- **Business deadline:** cho operation chạy nhiều call/caching, bảo đảm tổng thao tác không vượt chính sách.

**Không dùng Thread.sleep trên main thread** để mô phỏng mạng yếu trong app. Với Android unit test sử dụng **kotlinx-coroutines-test**, chú ý rằng **thời gian ảo của delay không tự điều khiển I/O socket thật của OkHttp**; HTTP test vẫn phải dùng mock server/network control phù hợp.

### 23.2. Cách test cancellation sau khi người dùng đổi màn hình

1. Mở A; fake server trả sau một khoảng trì hoãn có kiểm soát.
2. Đổi sang B trong khi A chưa hoàn tất.
3. Kiểm tra A được yêu cầu hủy.
4. Cho B hoàn tất và hiển thị.
5. Cho callback/kết quả A đến muộn ở fake adapter (nếu mô phỏng SDK không hủy kịp).
6. Xác minh UI vẫn là B, không leak listener hoặc tạo request A mới vô cớ.

Chỉ quan sát B đúng sau một lần test không đủ; cần khẳng định **late result guard** và owner scope hoạt động.

### 23.3. Tác vụ nền và process death

WorkManager test harness có thể kiểm tra logic doWork, nhưng không chứng minh scheduler OS luôn kích hoạt đúng thời gian ở chế độ tiết kiệm pin. Với iOS background URLSession, cần kiểm thử riêng các callback nền, persistence của file và relaunch trong điều kiện được hệ thống hỗ trợ. Dữ liệu báo cáo đã cam kết phải được đọc lại từ repository, không phải từ ViewModel/Task cũ.

## 24. Ma trận kiểm thử timeout, cancellation và kết nối thay đổi

Các kịch bản dưới đây cần được ưu tiên theo rủi ro của FieldNotes. Giá trị timeout cụ thể sẽ do cấu hình sản phẩm và dữ kiện bài thực hành quyết định; đừng sao chép những số trong snippet mà không đo đạc.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| **N01 — Cold offline** | Không có mạng, mở danh sách đã lưu | Hiển thị cache/nháp; không spinner vô hạn. |
| **N02 — Wi-Fi → cellular** | Đang GET A, ra khỏi vùng Wi-Fi | Phân loại kết quả thật, retry nếu còn cần; không xóa UI vô cớ. |
| **N03 — Captive portal** | Kết nối Wi-Fi cần đăng nhập web | Không kết luận API hoạt động chỉ từ network available. |
| **N04 — Validated nhưng backend lỗi** | OS báo Internet, server DNS/TLS lỗi | Báo backend unreachable; không ghi đã đồng bộ. |
| **N05 — DNS failure** | Host không phân giải được | Thông báo phù hợp, retry có điều kiện. |
| **N06 — Connect timeout** | Không thiết lập được kết nối trước deadline | Nhận đúng lỗi connect, không nhầm với response chậm. |
| **N07 — Read timeout** | Server không gửi thêm dữ liệu đủ lâu | Hết read inactivity timeout theo client. |
| **N08 — Slow streaming** | Server gửi nhiều chunk cách nhau dưới read timeout | Kiểm tra có/không có overall timeout đúng cấu hình. |
| **N09 — Write timeout** | Upload/request body gửi chậm | Xử lý timeout ghi; không mất file nguồn. |
| **N10 — Overall deadline** | Nhiều giai đoạn đều chậm | Tổng call kết thúc theo giới hạn phù hợp. |
| **N11 — Hủy GET** | Bấm Hủy khi GET A đang chờ | Job/Call/Task được yêu cầu cancel, không báo mất mạng giả. |
| **N12 — Chuyển A → B** | A chưa xong, chọn B | B hiển thị đúng; response A đến muộn bị loại. |
| **N13 — Reopen A** | Chọn A → B → A trong cùng owner | Generation/ID bảo vệ kết quả của lượt A cũ. |
| **N14 — Lifecycle close** | Pop screen khi đang đọc | Không leak callback/observer hoặc cập nhật View đã hủy. |
| **N15 — Android callback cleanup** | Hủy collector NetworkCallback | unregister một lần; không tạo listener tích lũy. |
| **N16 — Android onAvailable** | Network mới xuất hiện nhưng chưa validated | Không tự ghi Internet=true/backend-ready. |
| **N17 — iOS path satisfied** | NWPathMonitor thấy path phù hợp | Chỉ coi là path hint, request vẫn kiểm tra API thật. |
| **N18 — iOS waits connectivity** | Mở GET khi chưa có path, rồi có mạng | Chờ/thất bại theo cấu hình, timeout và cancellation. |
| **N19 — iOS idle timeout** | Server gửi dữ liệu từng phần | Đối chiếu timeoutIntervalForRequest không phải hard overall limit. |
| **N20 — Permission** | Android thiếu ACCESS_NETWORK_STATE | Adapter có lỗi cấu hình rõ, không crash âm thầm. |
| **N21 — Rate limit** | Backend trả 429 cùng Retry-After | Không retry ngay liên tục; tuân thủ policy. |
| **N22 — Auth expired** | Backend trả 401 | Refresh/auth flow đúng, không retry vô hạn. |
| **N23 — Forbidden** | Backend trả 403 | Không coi là kết nối yếu rồi thử lại mù. |
| **N24 — TLS certificate** | Certificate/hostname không hợp lệ | Kết nối thất bại an toàn; không tắt kiểm tra TLS. |
| **N25 — Retry transient** | Hai lỗi I/O rồi một lần thành công | Số attempt đúng, backoff và cancellation còn hiệu lực. |
| **N26 — Cancel during backoff** | Đóng màn hình giữa delay retry | Không chạy attempt tiếp theo cho GET cũ. |
| **N27 — POST response lost** | Server tạo A nhưng response mất | Cùng operationID được đối soát, không tạo A thứ hai. |
| **N28 — POST timeout unclear** | Không rõ server đã commit hay chưa | State AwaitingConfirmation, không báo thất bại tuyệt đối. |
| **N29 — Offline draft** | Không có mạng, nhấn Lưu | Chỉ báo Đã lưu trên thiết bị sau transaction thành công. |
| **N30 — Storage failure** | Ghi database thất bại | Không báo “Đã lưu”, giữ input và có Retry. |
| **N31 — WorkManager constraint** | Outbox chờ nhưng chưa có mạng | Job được lên lịch/hoãn đúng; không phải vòng poll vô hạn trên UI. |
| **N32 — Worker stopped** | OS dừng Worker giữa upload | Dữ liệu bền vững còn, retry/đối soát được. |
| **N33 — Process death** | Lưu A rồi app nền bị kill | Mở lại đọc A/outbox từ storage, không phụ thuộc Job/Task RAM. |
| **N34 — Force-stop/force-quit** | Người dùng chủ động dừng app | Không hứa công việc chạy ngay; phục hồi theo OS policy. |
| **N35 — Duplicate enqueue** | Network callback phát liên tục | Không enqueue vô số WorkRequest và không tạo lệnh nghiệp vụ trùng. |
| **N36 — Revision race** | Sửa bản nháp khi upload revision cũ | ACK revision cũ không đánh dấu revision mới là synced. |
| **N37 — Account switch** | A đăng xuất, B đăng nhập trong lúc tải | Không hiển thị response/token/cache của A cho B. |
| **N38 — Expensive network** | Chuyển sang mobile metered hoặc Low Data Mode | Upload ảnh theo policy, có đường tiếp tục hợp lệ. |
| **N39 — Accessibility** | Dùng TalkBack/VoiceOver trong offline/error | Trạng thái và nút Retry được đọc và thao tác được. |
| **N40 — Privacy/analytics** | Log một request lỗi | Không lộ token, toàn bộ body hoặc dữ liệu cá nhân. |

### 24.1. Bằng chứng kiểm thử cần thu thập

Không chỉ ghi “test pass”. Với mỗi ca, xác minh **loại lỗi**, HTTP/transport phase, số attempt, operationID/revision, Job cancellation, UI state, trạng thái database và backend. Khi đo thời gian, nêu rõ đồng hồ thời gian thật hay **virtual time**, thiết bị/OS, kiểu mạng và cấu hình timeout.

### 24.2. Cách tạo test ổn định

- Unit test policy retry bằng fake transport, fake clock/test scheduler và injected delay.
- Integration test socket/read timeout bằng server điều khiển được; tránh chờ Internet công cộng.
- Test mất phản hồi sau khi backend commit với backend fake lưu idempotency key.
- Test chuyển A/B bằng fake callback có thể trả **A đến muộn sau B**.
- Test WorkManager bằng test harness và test thiết bị riêng; đừng dùng một test scheduler để “chứng minh” OS luôn cấp mạng.
- Test URLSession với URLProtocol stub khi phù hợp, và thiết bị thật cho NWPathMonitor/background file transfer.

## 25. Kịch bản Gherkin nghiệm thu

~~~gherkin
Feature: Timeout và kết nối thay đổi không làm mất dữ liệu FieldNotes

  Scenario: Có Wi-Fi nhưng không tới được máy chủ
    Given điện thoại đang kết nối một Wi-Fi chưa truy cập được backend
    And hệ điều hành có thể báo mạng hiện diện
    When kỹ thuật viên mở một báo cáo cần lấy dữ liệu mới
    Then ứng dụng không tự kết luận backend đã sẵn sàng
    And hiển thị dữ liệu cache nếu có và thông báo phù hợp
    And không báo Đã đồng bộ khi chưa có xác nhận server

  Scenario: Đổi từ A sang B giữa lúc GET đang chờ
    Given request tải A đang chạy
    When kỹ thuật viên chuyển sang báo cáo B
    And B trả kết quả trước A
    And callback A tới muộn
    Then request A được yêu cầu cancel
    And nội dung B không bị A ghi đè
    And không tạo request mới chỉ vì màn hình render lại

  Scenario: Read timeout khác overall timeout
    Given client có read timeout và overall timeout riêng
    When server gửi một phần dữ liệu rồi tạm dừng
    Then client áp dụng giới hạn chờ dữ liệu theo contract
    And overall timeout vẫn kiểm soát tổng call nếu được cấu hình
    And UI có trạng thái Retry hoặc cache rõ ràng

  Scenario: Người dùng hủy GET
    Given kỹ thuật viên đang đợi GET báo cáo
    When kỹ thuật viên bấm Hủy
    Then coroutine hoặc URLSessionTask nhận cancellation
    And lỗi hủy không bị hiển thị như lỗi mất Internet
    And request cũ không được cập nhật màn hình mới

  Scenario: Retry POST không tạo bản ghi trùng
    Given bản nháp A được lưu cục bộ với operationID ổn định
    And server đã tạo báo cáo nhưng response đầu bị mất
    When worker retry cùng operationID theo chính sách
    Then server hoặc hệ thống đối soát nhận diện cùng một thao tác
    And không tạo thêm bản báo cáo A thứ hai
    And UI chỉ hiển thị Đã đồng bộ sau khi có xác nhận

  Scenario: Lưu nháp khi hoàn toàn không có mạng
    Given kỹ thuật viên đang ngoại tuyến
    And form có dữ liệu hợp lệ
    When kỹ thuật viên chọn Lưu
    And repository xác nhận ghi cục bộ thành công
    Then ứng dụng hiển thị Đã lưu trên thiết bị
    And outbox ghi nhận thao tác chờ đồng bộ
    And không giả định có kết nối để xác nhận backend

  Scenario: Mạng trở lại không gây retry storm
    Given outbox có nhiều operation chưa gửi
    When mạng chuyển trạng thái liên tục giữa available và unavailable
    Then ứng dụng điều phối công việc với concurrency và retry policy
    And không phát hàng loạt request trùng cho cùng operation
    And mỗi operation vẫn được xử lý đúng theo ID và revision

  Scenario: Worker bị dừng trong lúc gửi
    Given một operation trong outbox đang được xử lý
    When hệ điều hành dừng worker do constraints thay đổi
    Then trạng thái bền vững vẫn đủ để phục hồi hoặc đối soát
    And cancellation được xử lý mà không làm mất bản nháp
    And khi chạy lại cùng operationID vẫn chống trùng trên server

  Scenario: Đổi tài khoản khi request cũ chưa hoàn tất
    Given tài khoản A có một yêu cầu tải báo cáo đang chờ
    When người dùng đăng xuất và đăng nhập tài khoản B
    And kết quả của A đến muộn
    Then màn hình của B không nhận dữ liệu hoặc token của A
    And request mới được xác thực và phân quyền theo B

  Scenario: Trợ năng khi đang ngoại tuyến
    Given kỹ thuật viên bật TalkBack hoặc VoiceOver
    And một bản nháp đã lưu đang chờ đồng bộ
    When ứng dụng mất mạng
    Then trạng thái lưu cục bộ vẫn có thể nhận biết bằng text/semantics
    And có thể thao tác nút Thử lại khi hợp lệ
    And không chỉ dùng màu sắc để phân biệt đã lưu và đã đồng bộ
~~~

## 26. Bài thực hành: FieldNotes gửi báo cáo qua mạng bất ổn

### 26.1. Dữ kiện của tình huống

Đây là **dữ liệu học tập giả định**, không phải phép đo thực tế của ứng dụng đã phát hành. FieldNotes hỗ trợ Android bằng **Kotlin/Retrofit/OkHttp/WorkManager** và iOS bằng **Swift/URLSession/Network.framework**. Cả hai cùng dùng hợp đồng backend:

| Tham số | Giá trị của bài tập |
|---|---|
| **Báo cáo** | Local ID **draft-042**, revision **5**. |
| **Operation tạo báo cáo** | **op-042-create-r5**, giữ nguyên qua mọi retry cùng thao tác. |
| **Kết quả sau đồng bộ** | Server có thể cấp ID **report-901**. |
| **API đọc** | GET thông tin báo cáo A hoặc B. |
| **API ghi** | POST tạo báo cáo, chấp nhận idempotency key theo hợp đồng giả định. |
| **OkHttp connect timeout** | **8 giây**. |
| **OkHttp read timeout** | **12 giây**. |
| **OkHttp write timeout** | **12 giây**. |
| **OkHttp call timeout** | **25 giây**. |
| **Android UI deadline cho GET** | **28 giây**, tính cho thao tác đọc màn hình. |
| **URLSession request idle timeout** | **12 giây**. |
| **URLSession resource timeout** | **60 giây**. |
| **Retry GET tạm thời** | Tối đa **3 attempt**; backoff bài tập **250 ms, 500 ms**, chưa jitter để dễ tính. |
| **Upload file** | Một ảnh **18 MB**, có chính sách hỏi trước khi dùng mạng tính phí. |
| **Backend** | Khi nhận cùng operationID, trả kết quả của cùng thao tác hoặc cho phép truy vấn đối soát. |

Hai ca độc lập được dùng để kiểm thử:

**Ca R1 — Tải hai báo cáo:** A bắt đầu ở **t = 0 ms**, phản hồi giả định ở **t = 1.200 ms**. Người dùng chọn B ở **t = 200 ms**, B trả phản hồi sau **150 ms** kể từ lúc yêu cầu B bắt đầu. Kết quả A có thể vẫn được fake adapter phát muộn dù đã nhận cancel. Yêu cầu: **B hiển thị từ khoảng t = 350 ms trong mô phỏng**, A không được ghi đè B. Đây chỉ là ví dụ tính timeline không cộng với thời gian upload.

**Ca R2 — Gửi một báo cáo:** Worker bắt đầu POST của **op-042-create-r5**; backend **đã commit lúc t = 900 ms** và trả hoặc có khả năng tra cứu **report-901**, nhưng đường truyền phản hồi bị ngắt ở **t = 1.100 ms**. Client thấy timeout/connection error và chưa xác nhận kết quả. Yêu cầu: operation vào **AwaitingConfirmation**, worker có thể đối soát hoặc retry **cùng key**, và backend **không tạo thêm** bản ghi thứ hai.

**Ca R3 — Kết nối và ảnh:** Sau khi lưu cục bộ, thiết bị đang trên Wi-Fi không có Internet, rồi chuyển sang cellular được OS xác nhận path phù hợp. Ảnh 18 MB chưa gửi; người dùng có thể trì hoãn upload trên mạng tính phí. Bản nháp và outbox phải còn dù app bị hệ điều hành kết thúc tiến trình.

### 26.2. Nhiệm vụ thiết kế

1. **Vẽ sơ đồ trạng thái** từ local save đến pending, sending, awaiting confirmation, synced và needs attention; chỉ ra nguồn sự thật của từng trạng thái.
2. **Giải thích timeout:** phân biệt connect, read, write, call và URLSession idle/resource; chỉ ra vì sao không thể cộng 8 + 12 + 12 để ra tổng thời gian một request.
3. **Viết OkHttpClient configuration** từ dữ kiện và Retrofit suspend interface cho GET/POST; mô tả xử lý body/status/error.
4. **Viết URLSession configuration** với request/resource timeout, waitsForConnectivity và phương án phân loại URLError.
5. **Thiết kế màn hình A/B:** Android ViewModel và Swift model phải hủy đúng GET khi chuyển màn hình, xử lý callback đến muộn và giữ identity.
6. **Tính timeline R1:** A bắt đầu lúc nào, B bắt đầu/trả lúc nào; tại thời điểm B đã sẵn sàng, UI phải hiển thị bản nào?
7. **Thiết kế idempotency R2:** giữ operationID qua retry, bảo vệ revision 5 và phân biệt timeout với kết quả backend.
8. **Tạo Android NetworkCallback Flow** và iOS NWPathMonitor; nêu ít nhất hai trường hợp path có nhưng backend vẫn không sẵn sàng.
9. **Thiết kế outbox/WorkManager:** network constraint, retry/backoff, hành vi khi worker bị stop và khi process bị kill.
10. **Phân tích ảnh 18 MB:** cân nhắc mạng tính phí/Low Data Mode, background upload và quyền người dùng.
11. **Viết ít nhất 10 test case** từ bảng N01–N40, bao gồm read timeout, POST response lost, late callback, account switch, offline save và accessibility.
12. **Xác định telemetry an toàn:** đo retry, latency, outbox age, trạng thái và tỷ lệ trùng, không ghi token hoặc nội dung báo cáo thật.

### 26.3. Câu hỏi tính toán có thể tự làm

Với bài tập **retry GET** gồm ba attempt thất bại tức thì và backoff cố định theo đề:

- Attempt 1 bắt đầu ở **t = 0 ms**.
- Nếu thất bại ngay, attempt 2 bắt đầu sau **250 ms**.
- Nếu attempt 2 cũng thất bại ngay, attempt 3 bắt đầu sau thêm **500 ms**, tức **t = 750 ms**.

Đây là **lịch giả định không có thời gian mạng và chưa thêm jitter**, không được xem là lịch thực tế khi connect/read timeout mất vài giây hoặc khi WorkManager tự điều chỉnh thời điểm chạy. Không dùng các số này để tính thời điểm tuyệt đối của ca R2, vì R1/R2/R3 là **các ca độc lập**.

### 26.4. Tiêu chí tự đối chiếu

- B hiển thị đúng ở R1, không bị late result A ghi đè.
- Deadline không bị hiểu nhầm thành kết quả nghiệp vụ chắc chắn thất bại.
- HTTP 401/403 và lỗi TLS không bị blind retry.
- GET có thể cancel theo screen; POST có idempotency/đối soát riêng.
- R2 cuối cùng liên kết local **draft-042** với **report-901** nếu backend xác nhận; chỉ có **một thao tác tạo báo cáo**.
- Trạng thái **SavedLocal** phải tồn tại trước khi worker thực thi; khi app bị kill vẫn đọc được từ storage.
- Android NetworkCallback và iOS NWPathMonitor có cleanup, không dùng path hint thay backend ACK.
- Worker bị stop không xóa payload/operationID; retry dùng lại key.
- Upload 18 MB có chính sách mạng tính phí và bảo vệ file nguồn cho đến khi hoàn tất.
- Test cho phép quan sát lỗi, state, số attempt và backend result bằng dữ liệu giả không nhạy cảm.

## 27. Các sai lầm thường gặp và phương án sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một timeout cho tất cả endpoint | GET quá chậm hoặc upload thất bại quá sớm | Phân loại tác vụ, đo latency, đặt deadline có mục đích. |
| Cộng connect + read + write thành tổng timeout | Hiểu sai hành vi client | Dùng overall/call timeout nếu cần giới hạn toàn bộ call. |
| Dùng read timeout để giới hạn streaming hoàn chỉnh | Response có thể kéo dài khi chunk đến liên tục | Có resource/overall deadline theo policy. |
| Trộn URLSession idle timeout với OkHttp callTimeout | Hành vi iOS/Android không tương đương | Xây contract nghiệp vụ chung, cấu hình từng client riêng. |
| Cho rằng cancel() sẽ rollback server | Client tưởng dữ liệu không được tạo, gửi lại trùng | Idempotency và truy vấn/đối soát backend. |
| Xem timeout POST là chắc chắn chưa gửi | Có thể tạo hai báo cáo | AwaitingConfirmation + operationID ổn định. |
| Bắt mọi Exception rồi trả null | Cancellation bị nuốt, UI hiện lỗi giả | Ném lại CancellationException/kiểm tra Task cancel. |
| Không hủy GET A khi chuyển B | Request lãng phí, A có thể ghi đè B | Cancel + ID/generation guard. |
| Chỉ dựa vào cancel mà bỏ late callback guard | SDK không hợp tác vẫn đưa kết quả cũ | Kiểm tra current ID, revision/generation khi phát state. |
| Tạo OkHttpClient mỗi lần nhấn Retry | Tốn connection pool/tài nguyên | Tái sử dụng client do DI/lifetime quản lý. |
| Không đóng ResponseBody | Leak socket/connection, cạn tài nguyên | Đóng response/stream ở mọi đường đi. |
| Dùng NetworkCallback.onAvailable như Internet-ready | Captive portal/DNS/TLS/backend có thể lỗi | Theo dõi capabilities và kết quả request thực. |
| Gọi getNetworkCapabilities đồng bộ ngay trong callback | Race với cập nhật capabilities | Dùng tham số onCapabilitiesChanged theo hướng dẫn Android. |
| Đăng ký callback ở mỗi recomposition | Leak callback, hao pin, vượt hạn OS | Một owner rõ, unregister/awaitClose. |
| Cho rằng network validated nghĩa backend đã sync | UI nói sai trạng thái dữ liệu | Xác nhận từ repository/backend ACK. |
| Cứ online trở lại là upload tất cả ngay | Retry storm, tốn pin/data | WorkManager/queue, backoff và concurrency cap. |
| Retry tất cả HTTP status | 401/403/validation lỗi lặp vô ích | Taxonomy lỗi; chỉ retry cái có thể hồi phục. |
| Retry không giữ operationID | Server có thể tạo bản ghi trùng | Sinh key một lần theo lệnh và lưu trong outbox. |
| Dùng POST retry không có server idempotency | Không có exactly-once qua mạng | Hợp đồng backend hoặc reconciliation. |
| Lưu outbox trong ViewModel hoặc StateFlow | Mất khi process death | Database/file persistent và transaction. |
| Mark Synced khi WorkManager enqueue thành công | Đồng bộ có thể chưa chạy | Đợi backend ACK thật. |
| Coi WorkManager là bộ hẹn giờ chính xác | OS có thể trì hoãn/stop | Đặt constraints, quan sát và recovery, không hứa giờ. |
| Gửi trong Activity.onStop để “chắc chắn” | OS có thể kill trước khi xong | Lưu bền vững khi người dùng xác nhận, dùng scheduler. |
| Nghĩ Task iOS thường sống qua termination | Upload mất khi app bị dừng | Background URLSession/BGTask theo loại việc. |
| Dùng NWPathMonitor như ping tới backend | Path satisfied nhưng service vẫn lỗi | Phân biệt path hint với API reachability. |
| Tắt TLS validation để vượt lỗi chứng chỉ | Nguy cơ MITM, rò token/báo cáo | Sửa cấu hình TLS/chứng chỉ đúng. |
| Ghi full URL/payload/token trong log | Rò rỉ thông tin người dùng | Log mã trạng thái và ID test đã kiểm soát. |
| Không kiểm thử chuyển mạng và session switch | UI sai dữ liệu, request trùng | Ma trận test Wi-Fi/cellular/VPN/account. |
| Chỉ kiểm tra UI online, bỏ qua offline | Nháp mất hoặc trạng thái sync nói sai | Offline-first và process-death test. |
| Chỉ đo latency và crash | Bỏ qua duplicate/mất dữ liệu âm thầm | Theo dõi task success, outbox age, idempotency. |

## 28. Checklist triển khai trước khi phát hành

### 28.1. Hợp đồng API

- Có phân biệt GET idempotent, mutation và file upload.
- Mỗi mutation quan trọng có **operationID/idempotency hoặc reconciliation** theo contract backend.
- Có cách phân biệt 2xx/202, 401/403, 409, 429, 5xx và lỗi transport.
- Retry-After, rate limit, conflict/revision và session refresh được mô tả rõ.
- Mọi dữ liệu nhạy cảm được gửi qua HTTPS với certificate validation đúng.

### 28.2. Client và owner

- OkHttp/Retrofit hoặc URLSession dùng timeout policy theo endpoint/task, không mặc định một số cho tất cả.
- Các request thuộc màn hình có owner/lifecycle và cancellation.
- Kết quả đến muộn bị lọc theo ID/generation/account.
- Không nuốt CancellationException hoặc biến Task cancellation thành một request mới.
- Callback listener, NetworkCallback, NWPathMonitor, stream/response được cleanup.
- HTTP client và kết nối được tái sử dụng/giải phóng theo contract.

### 28.3. Ngoại tuyến và background

- Bản nháp và outbox được ghi bền vững trước khi báo **Đã lưu trên thiết bị**.
- WorkManager/background transfer dùng đúng trường hợp, tôn trọng scheduler và chính sách pin/dữ liệu.
- Khi Worker bị stop hoặc app bị kill, operation có thể khôi phục/đối soát.
- Khi mạng trở lại, retry có giới hạn, backoff/jitter và concurrency cap.
- Trạng thái **Đã đồng bộ** chỉ được phát sau xác nhận server.
- File ảnh lớn có chính sách mạng expensive/constrained, quyền và retention rõ.

### 28.4. Trải nghiệm và chất lượng

- Người dùng có thể xem cache, lưu nháp hoặc quay lại khi offline nếu nghiệp vụ cho phép.
- Có Retry/Cancel/NeedsAttention rõ nghĩa, không spinner vô hạn.
- VoiceOver/TalkBack và font lớn đọc được trạng thái lỗi/sync.
- Đã test Wi-Fi ↔ cellular, captive portal, DNS/TLS lỗi, timeout, callback muộn và process death.
- Có metric latency/timeout/retry/duplicate prevention mà không ghi dữ liệu riêng tư.
- Có cơ chế rollback thay đổi network policy mà không làm mất outbox/schema tương thích.

## 29. Câu hỏi tự kiểm tra

1. **Connect timeout và read timeout khác nhau thế nào?** Connect giới hạn kết nối; read thường giới hạn khoảng chờ dữ liệu, không phải toàn bộ thời gian trả body.
2. **Có nên cộng connect, read và write timeout để ra tổng thời gian request?** Không; cần overall/call timeout theo contract client.
3. **URLSession timeoutIntervalForRequest có phải hard total deadline không?** Không; theo tài liệu nó là thời gian chờ dữ liệu bổ sung và có thể reset khi dữ liệu đến.
4. **Vì sao hủy GET A khi chuyển B vẫn cần kiểm tra ID?** Adapter/transport có thể trả kết quả A muộn hoặc có race.
5. **Timeout POST có chứng minh backend chưa commit?** Không; response có thể đã mất sau khi server xử lý.
6. **Khi nào có thể retry POST?** Khi có idempotency/đối soát đáng tin cậy và retry policy hợp lệ.
7. **NetworkCallback.onAvailable có bảo đảm server truy cập được?** Không; còn capabilities, captive portal, DNS, TLS, auth và backend.
8. **NWPathMonitor.satisfied khác URLSession request thành công ra sao?** Một bên cho biết path, bên kia phản ánh request tới endpoint.
9. **WorkManager có bảo đảm sync chạy đúng lúc có Wi-Fi không?** Không; constraints và scheduler OS quyết định thời điểm.
10. **Khi nào báo “Đã lưu trên thiết bị”?** Sau khi repository xác nhận ghi bền vững.
11. **Khi nào báo “Đã đồng bộ”?** Sau backend ACK/đối soát theo revision và operation.
12. **Vì sao phải giữ operationID qua retry?** Để server nhận diện các attempt thuộc cùng một thao tác.
13. **Có nên retry 401/403 như lỗi mạng tạm?** Không mù quáng; cần auth/permission flow.
14. **Đâu là cách khôi phục sau process death?** Đọc database/outbox và scheduler state; không dựa vào Job hoặc Task RAM.
15. **Kiểm thử timeout bằng runTest đã đủ để kiểm OkHttp socket chưa?** Chưa; virtual scheduler không tự điều khiển socket thật.
16. **Vì sao cần quyền ACCESS_NETWORK_STATE trên Android?** Để sử dụng các API quan sát connectivity yêu cầu quyền này theo platform.
17. **Có nên bật upload ảnh lớn trên mạng tốn phí ngay khi có kết nối?** Phụ thuộc policy, lựa chọn người dùng và network constraints.
18. **Làm gì khi server trả 429 có Retry-After?** Tôn trọng rate-limit/retry policy, không tạo request storm.
19. **Đăng xuất trong lúc request cũ đang chạy có gì nguy hiểm?** Dữ liệu hoặc token tài khoản cũ có thể rò vào UI người mới.
20. **Vì sao không tắt TLS verification để “sửa lỗi kết nối”?** Điều đó phá bảo mật kết nối và không giải quyết nguyên nhân đúng cách.

## 30. Tài liệu chính thức và tài nguyên tham khảo

### 30.1. Android và Kotlin

- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/): vòng đời Call, timeout, hủy và kết nối.
- [OkHttp — API reference](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/-builder/): client configuration và các mức timeout; chọn tài liệu theo phiên bản dependency thực tế.
- [Retrofit — Documentation](https://square.github.io/retrofit/): ánh xạ HTTP interface và client.
- [Android Developers — Reading network state](https://developer.android.com/develop/connectivity/network-ops/reading-network-state): network callback, capabilities và lưu ý race.
- [Android Developers — ConnectivityManager.NetworkCallback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback): onAvailable, onCapabilitiesChanged, onLost.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững và constraints.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker): coroutine trong Worker.
- [Android Developers — Kotlin coroutines](https://developer.android.com/kotlin/coroutines): scope, cancellation và threading Android.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): withTimeout, Job cancellation và cleanup.

### 30.2. iOS và Swift

- [Apple — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration): request/resource timeouts, connectivity waiting và network policy.
- [Apple — timeoutIntervalForRequest](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/timeoutintervalforrequest): khoảng chờ dữ liệu bổ sung.
- [Apple — timeoutIntervalForResource](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/timeoutintervalforresource): thời hạn resource request.
- [Apple — waitsForConnectivity](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/waitsforconnectivity): chờ network path phù hợp.
- [Apple — URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking, async tasks và background transfer.
- [Apple — NWPathMonitor](https://developer.apple.com/documentation/network/nwpathmonitor): quan sát network path.
- [Apple — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency): Task, async/await và cancellation.
- [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): công việc nền theo chính sách iOS.

**Lưu ý:** API/library và chính sách OS có thể được cập nhật. Trước khi triển khai, kiểm tra chính xác **OkHttp/Retrofit version, Android API level, Lifecycle/WorkManager, iOS deployment target, Swift concurrency availability** và hành vi của backend. Những giá trị thời gian cụ thể trong bài phục vụ tình huống học tập; sản phẩm cần lựa chọn bằng đo lường và thử nghiệm.

## 31. Kết luận

**Timeout, cancellation và connectivity phải được thiết kế thành một hợp đồng dữ liệu và vòng đời, không phải ba callback độc lập.** Timeout giúp request không chờ vô hạn nhưng phải phân biệt connect/read/write/overall; cancellation tiết kiệm tài nguyên khi màn hình không còn cần dữ liệu nhưng không hoàn tác giao dịch đã tới server; tín hiệu online/offline giúp điều phối UX và scheduler nhưng không xác nhận backend có thể truy cập hay đã lưu báo cáo. Trên Android, kết hợp OkHttp/Retrofit, coroutine cancellation, NetworkCallback và WorkManager; trên iOS, dùng URLSession, Task/URLSessionTask, NWPathMonitor và cơ chế nền phù hợp. Với cả hai, **repository và outbox bền vững, operationID/idempotency, trạng thái AwaitingConfirmation và việc kiểm tra kết quả đến muộn theo ID** là nền tảng chống mất dữ liệu hoặc gửi trùng. Khi kiểm thử cả Wi-Fi/cellular, offline, timeout, process death và hậu quả nghiệp vụ, FieldNotes mới có thể phục vụ người dùng ổn định trong môi trường mạng di động thay đổi liên tục.
