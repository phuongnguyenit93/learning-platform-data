# Đặt timeout và phân biệt hết thời gian với mất kết nối

> **Chương:** Coroutine  
> **Ngữ cảnh:** Khi xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, màn hình ghi chú có thể phải chờ dữ liệu từ API, Room hoặc một tác vụ đồng bộ. Coroutine giúp quản lý công việc bất đồng bộ theo vòng đời, còn timeout giúp giới hạn thời gian chờ. Bài này tập trung vào cách đặt timeout, phân loại kết quả và thiết kế phản hồi phù hợp khi mạng gặp sự cố.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Giải thích **timeout của coroutine**, **timeout của HTTP client** và **lỗi kết nối** khác nhau như thế nào.
2. Sử dụng **withTimeout** và **withTimeoutOrNull** với đơn vị thời gian rõ ràng.
3. Nhận biết **TimeoutCancellationException**, **CancellationException** và một số lỗi I/O như **UnknownHostException**, **ConnectException**, **SocketTimeoutException**.
4. Phân biệt **hết thời hạn chờ** với **bằng chứng về mất kết nối**, tránh suy luận nguyên nhân vượt quá tín hiệu có được.
5. Xây dựng hàm tải ghi chú trả về trạng thái có cấu trúc, tích hợp vào ViewModel và ứng dụng dùng Room/WorkManager.
6. Kiểm thử các tình huống phản hồi nhanh, phản hồi chậm, DNS lỗi, lỗi HTTP và hủy coroutine từ màn hình.

**Tình huống xuyên suốt:** ứng dụng sổ tay có danh sách ghi chú trên máy, đồng thời tải bản cập nhật từ máy chủ. Khi mở màn hình, người dùng không nên chờ vô hạn. Nếu quá hạn, ứng dụng cần thông báo hợp lý và vẫn cho phép xem dữ liệu ngoại tuyến. Nếu lỗi DNS, đứt kết nối, lỗi HTTP hoặc màn hình bị đóng, ứng dụng phải xử lý đúng loại sự kiện.

## 2. Timeout không đồng nghĩa với mất kết nối

**Timeout** là việc một thao tác vượt quá thời hạn mà một thành phần đã đặt ra. Ví dụ: màn hình chỉ chấp nhận chờ tải ghi chú từ xa tối đa 5 giây. Sau 5 giây, coroutine dừng chờ và giao diện có thể chuyển sang trạng thái “Tải quá lâu”.

**Mất kết nối** là một tình trạng của đường truyền hoặc một kết nối đang sử dụng. Nó có thể biểu hiện thành nhiều lỗi: không phân giải được tên miền, không mở được kết nối, kết nối bị đóng bất thường hoặc không nhận được dữ liệu. Đôi khi mất kết nối chỉ biểu hiện thành **timeout** vì ứng dụng không nhận đủ thông tin để nhận ra nguyên nhân sớm hơn.

Hai khái niệm **không loại trừ nhau**:

- Mạng vẫn hoạt động nhưng máy chủ xử lý quá chậm → có thể **timeout**.
- Thiết bị mất mạng trước khi phân giải DNS → có thể nhận **UnknownHostException** nhanh chóng.
- Đường truyền ngắt mà socket chưa nhận được tín hiệu đóng → có thể chờ đến **SocketTimeoutException** hoặc timeout của coroutine.
- Máy chủ trả HTTP 503 trong 100 ms → có **phản hồi HTTP** và lỗi dịch vụ, nhưng **không phải timeout**, cũng không đủ căn cứ kết luận thiết bị mất mạng.
- Người dùng rời màn hình làm coroutine bị hủy → đó là **hủy theo vòng đời**, không tự động là lỗi mạng.

| Tín hiệu quan sát | Ý nghĩa có thể khẳng định | Điều chưa thể khẳng định |
| --- | --- | --- |
| Hết thời hạn do **withTimeout** đặt | Công việc không hoàn thành trước deadline ứng dụng quy định. | Thiết bị chắc chắn không có Internet. |
| **SocketTimeoutException** | Một thao tác socket đã vượt timeout của tầng mạng/client. | Chính xác do Wi-Fi, mạng di động hay máy chủ gây ra. |
| **UnknownHostException** | Không phân giải được hostname theo cơ chế đang sử dụng. | Thiết bị chắc chắn ở chế độ máy bay; tên miền hoặc DNS cũng có thể sai/lỗi. |
| **ConnectException** | Thiết lập kết nối thất bại, chẳng hạn từ chối kết nối. | Mọi dịch vụ trên Internet đều không hoạt động. |
| **SocketException** | Có sự cố socket, chẳng hạn kết nối bị reset. | Lỗi chỉ nằm ở phía người dùng hoặc ở phía máy chủ. |
| HTTP **401/404/503** | Máy chủ hoặc một thành phần HTTP trả về mã trạng thái đó. | Đây là lỗi timeout của coroutine. |
| **CancellationException** do cha hủy | Coroutine không còn được phép tiếp tục công việc hiện tại. | Yêu cầu HTTP thất bại vì mất mạng. |

**Nguyên tắc:** phân loại theo điều bạn **biết chắc từ kết quả**, không gắn nhãn “Mất mạng” cho mọi lỗi xảy ra trong lúc tải.

## 3. Đặt thời hạn với withTimeout và withTimeoutOrNull

Các hàm dưới đây thuộc thư viện **kotlinx.coroutines**. Chúng làm việc với coroutine có khả năng hợp tác hủy, không đơn thuần chặn một luồng trong khoảng thời gian cố định.

### 3.1. withTimeout: ném ngoại lệ khi vượt thời hạn

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.TimeoutCancellationException

fun main() = runBlocking {
    try {
        val value = withTimeout(1_000L) {
            delay(2_000L)
            "Đã tải xong"
        }
        println(value)
    } catch (error: TimeoutCancellationException) {
        println("Tác vụ vượt quá thời hạn 1 giây")
    }
}
~~~

**withTimeout(1_000L)** đặt giới hạn **1.000 mili giây**, tương đương 1 giây. Trong ví dụ, **delay(2_000L)** là thao tác có thể bị hủy, nên khối không kịp trả về chuỗi.

Khi hết hạn, **withTimeout** hủy phạm vi của khối và báo **TimeoutCancellationException**. Đây là một lớp con của **CancellationException**. Điều đó có ý nghĩa quan trọng: hệ thống coroutine xem timeout này là một kiểu hủy công việc trong phạm vi, không phải bằng chứng rằng đường truyền đã mất.

> **Lưu ý:** Ví dụ **runBlocking** chỉ dùng để chạy một chương trình Kotlin nhỏ trong bài học. Trong mã Android, không gọi **runBlocking** trên Main thread để chờ mạng; hãy sử dụng coroutine trong **viewModelScope**, một scope thích hợp hoặc các API suspend.

### 3.2. withTimeoutOrNull: trả về null khi chính khối hết hạn

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull

fun main() = runBlocking {
    val answer: String? = withTimeoutOrNull(500L) {
        delay(1_200L)
        "Kết quả"
    }

    println(answer ?: "Quá 500 ms, chưa có kết quả")
}
~~~

Với **withTimeoutOrNull**, nếu chính deadline của khối hết hạn, kết quả là **null**. Khi đang tải qua API, điều này thường giúp diễn đạt việc quá thời gian mà không cần biến một lần chờ lâu thành ngoại lệ ở tầng UI.

**Chú ý thiết kế:** nếu API cũng có thể trả về **null** như một kết quả hợp lệ, bạn không thể dùng một giá trị null duy nhất để phân biệt “không có dữ liệu” với “hết hạn”. Hãy tạo kiểu kết quả riêng hoặc bảo đảm khối timeout trả về một kiểu **không nullable**, như trong ví dụ hoàn chỉnh ở mục 5.

### 3.3. Hủy từ bên ngoài khác với hết hạn bên trong

Nếu ViewModel hoặc coroutine cha bị hủy trước thời hạn, coroutine con phải dừng theo vòng đời. **withTimeoutOrNull** chỉ chuyển việc **hết deadline của chính nó** thành null; nó không có nghĩa là nuốt mọi lần hủy từ bên ngoài.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.withTimeoutOrNull

suspend fun fetchTemporarily(): String? {
    return try {
        withTimeoutOrNull(3_000L) {
            delay(1_000L)
            "Dữ liệu"
        }
    } catch (cancel: CancellationException) {
        // Không chuyển việc màn hình bị hủy thành thông báo "mất mạng".
        throw cancel
    }
}
~~~

Khi có **catch (Exception)** hoặc dùng **runCatching** để phân loại lỗi, phải đặc biệt cẩn thận: chúng có thể bắt cả **CancellationException**. Nếu nuốt ngoại lệ hủy, coroutine có thể xử lý sai trạng thái màn hình hoặc tiếp tục một luồng công việc đã không còn cần thiết.

## 4. Phân biệt các lớp timeout trong một yêu cầu mạng

Một yêu cầu HTTP có thể chịu nhiều giới hạn thời gian cùng lúc:

~~~text
Người dùng nhấn Làm mới
          │
          ▼
ViewModel / repository
  deadline cho toàn thao tác: ví dụ 5.000 ms
          │
          ▼
HTTP client
  ├── connect timeout: chờ thiết lập kết nối
  ├── read timeout: chờ đọc dữ liệu trên socket
  ├── write timeout: chờ gửi dữ liệu
  └── call timeout: giới hạn tổng thời gian một call
          │
          ▼
DNS / mạng / máy chủ / phản hồi
~~~

| Giới hạn | Do ai đặt? | Khi vượt giới hạn |
| --- | --- | --- |
| **Coroutine deadline** | Kotlin **withTimeout/withTimeoutOrNull** ở tầng ứng dụng. | Khối coroutine bị hủy; **withTimeoutOrNull** trả null nếu deadline của nó hết hạn. |
| **Connect timeout** | HTTP client, ví dụ OkHttp. | Client có thể báo lỗi socket/I/O tùy tình huống. |
| **Read timeout** | HTTP client. | Client có thể báo timeout khi không đọc được dữ liệu đúng hạn. |
| **Call timeout** | HTTP client. | Giới hạn thời gian của HTTP call theo chính sách client. |
| **Deadline của server/gateway** | Hạ tầng máy chủ. | Có thể trả mã HTTP như 504 hoặc đóng kết nối, tùy triển khai. |

Các con số trong bảng và sơ đồ **chỉ là ví dụ**, không phải mặc định của Android. Khi nhiều deadline cùng tồn tại, cơ chế gặp giới hạn trước và mức độ hỗ trợ hủy của thư viện sẽ ảnh hưởng tới lỗi quan sát được. Chẳng hạn API hoàn toàn có thể trả **SocketTimeoutException** ở giây thứ ba dù deadline coroutine là năm giây.

Không nên đặt mọi timeout quá ngắn để “tăng tốc ứng dụng”; kết nối di động có độ trễ lớn có thể bị cắt sớm. Cũng không nên chỉ đặt timeout ở UI rồi mặc định mọi thư viện I/O đang dùng đều hủy được ngay lập tức. Hãy cấu hình timeout phù hợp trong HTTP client và dùng một API mạng hỗ trợ cancellation.

## 5. Ví dụ hoàn chỉnh: kết quả tải ghi chú có phân loại

Ví dụ dưới đây dùng Kotlin Coroutines và các ngoại lệ mạng chuẩn của JVM. Nó **không phụ thuộc Android SDK**, nên bạn có thể thử trong dự án Kotlin có thư viện Coroutines. Trong ứng dụng thực, lớp **RemoteNotesApi** sẽ được triển khai bằng Retrofit, OkHttp hoặc HTTP client khác.

Ta quy định adapter HTTP có hợp đồng rõ:

- Nếu nhận được phản hồi **thành công**, trả **ApiReply.Ok**.
- Nếu nhận được phản hồi HTTP không thành công, trả **ApiReply.HttpError** với mã trạng thái.
- Nếu không thể hoàn thành yêu cầu ở tầng truyền tải, để lỗi **IOException** tương ứng được báo lên.

Nếu dùng Retrofit, bạn phải chuyển HTTP response/HttpException về hợp đồng này trong adapter; không giả định mọi thư viện tự trả đúng kiểu **ApiReply**.

~~~kotlin
import java.io.IOException
import java.net.ConnectException
import java.net.SocketException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull

data class RemoteNote(
    val id: Long,
    val content: String
)

sealed class ApiReply {
    data class Ok(val notes: List<RemoteNote>) : ApiReply()
    data class HttpError(val statusCode: Int) : ApiReply()
}

interface RemoteNotesApi {
    // Hợp đồng: trả về ApiReply không-null; lỗi I/O có thể ném ngoại lệ.
    suspend fun fetchNotes(): ApiReply
}

enum class NetworkIssue {
    NAME_RESOLUTION,
    CONNECTION_FAILED,
    SOCKET_TIMEOUT,
    CONNECTION_INTERRUPTED,
    TLS_FAILURE,
    OTHER_IO
}

sealed class LoadResult {
    data class Success(val notes: List<RemoteNote>) : LoadResult()
    object DeadlineExceeded : LoadResult()
    data class HttpFailure(val statusCode: Int) : LoadResult()
    data class NetworkFailure(val issue: NetworkIssue) : LoadResult()
}

suspend fun loadNotesWithDeadline(
    api: RemoteNotesApi,
    deadlineMillis: Long = 5_000L
): LoadResult {
    require(deadlineMillis > 0L) {
        "deadlineMillis phải lớn hơn 0"
    }

    return try {
        when (
            val reply = withTimeoutOrNull(deadlineMillis) {
                api.fetchNotes()
            }
        ) {
            null -> LoadResult.DeadlineExceeded
            is ApiReply.Ok -> LoadResult.Success(reply.notes)
            is ApiReply.HttpError ->
                LoadResult.HttpFailure(reply.statusCode)
        }
    } catch (cancel: CancellationException) {
        // Cha hủy (ví dụ ViewModel hết vòng đời):
        // phải giữ nguyên tín hiệu hủy.
        throw cancel
    } catch (error: UnknownHostException) {
        LoadResult.NetworkFailure(NetworkIssue.NAME_RESOLUTION)
    } catch (error: ConnectException) {
        LoadResult.NetworkFailure(NetworkIssue.CONNECTION_FAILED)
    } catch (error: SocketTimeoutException) {
        LoadResult.NetworkFailure(NetworkIssue.SOCKET_TIMEOUT)
    } catch (error: SocketException) {
        LoadResult.NetworkFailure(NetworkIssue.CONNECTION_INTERRUPTED)
    } catch (error: SSLException) {
        LoadResult.NetworkFailure(NetworkIssue.TLS_FAILURE)
    } catch (error: IOException) {
        LoadResult.NetworkFailure(NetworkIssue.OTHER_IO)
    }
}
~~~

### Tại sao thứ tự xử lý như vậy?

1. **withTimeoutOrNull** bao quanh thao tác bất đồng bộ; vì **RemoteNotesApi.fetchNotes()** trả **ApiReply không nullable**, giá trị null ở đây biểu thị deadline của khối đã hết.
2. **CancellationException** được **ném lại**; nếu người dùng rời màn hình, ứng dụng không báo nhầm “mất mạng”.
3. **UnknownHostException** nhận nhãn **NAME_RESOLUTION**, không gán nhãn chắc chắn “OFFLINE”.
4. **ConnectException**, **SocketTimeoutException**, **SocketException** và **SSLException** được tách để hỗ trợ thông báo phù hợp, ghi log và điều tra lỗi.
5. **IOException** còn lại được gom vào **OTHER_IO**; một lỗi I/O chưa rõ nguyên nhân không tự động chứng minh thiết bị mất Internet.
6. HTTP **401/404/503** là phản hồi có mã trạng thái, được giữ dưới dạng **HttpFailure**; ứng dụng không nên xử lý giống timeout.
7. Không bắt ngoại lệ lập trình tùy tiện rồi hiển thị như lỗi mạng. Ví dụ **IllegalArgumentException** do tham số không hợp lệ cần được sửa theo nguyên nhân thật.

**Lưu ý nâng cao:** nếu bên trong API tự dùng một **withTimeout** khác và ném **TimeoutCancellationException**, đó là tín hiệu hủy từ phạm vi bên trong. Ví dụ này cố ý không đổi mọi ngoại lệ hủy thành **DeadlineExceeded**. Khi cần phân loại chính xác timeout ở từng tầng, hãy để adapter chuyển tín hiệu của tầng đó thành một kết quả riêng, thay vì đoán từ một ngoại lệ được bắt ở quá xa nguồn.

## 6. Chạy thử với API giả lập

Để tự kiểm tra mà không phụ thuộc máy chủ, thêm đoạn sau vào cùng tệp Kotlin với các kiểu và hàm ở mục 5. Thư viện **kotlinx.coroutines** cần được khai báo trong dự án Kotlin/JVM.

~~~kotlin
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import java.net.UnknownHostException

fun main() = runBlocking {
    val fastApi = object : RemoteNotesApi {
        override suspend fun fetchNotes(): ApiReply {
            delay(20L)
            return ApiReply.Ok(
                listOf(RemoteNote(1L, "Học Coroutine"))
            )
        }
    }

    val slowApi = object : RemoteNotesApi {
        override suspend fun fetchNotes(): ApiReply {
            delay(3_000L)
            return ApiReply.Ok(emptyList())
        }
    }

    val dnsErrorApi = object : RemoteNotesApi {
        override suspend fun fetchNotes(): ApiReply {
            throw UnknownHostException("example.invalid")
        }
    }

    val serverErrorApi = object : RemoteNotesApi {
        override suspend fun fetchNotes(): ApiReply =
            ApiReply.HttpError(503)
    }

    val success = loadNotesWithDeadline(fastApi, 2_000L)
    val timeout = loadNotesWithDeadline(slowApi, 100L)
    val dns = loadNotesWithDeadline(dnsErrorApi, 2_000L)
    val http = loadNotesWithDeadline(serverErrorApi, 2_000L)

    println(success)
    println(timeout)
    println(dns)
    println(http)

    check(success is LoadResult.Success)
    check(timeout === LoadResult.DeadlineExceeded)
    check(
        dns == LoadResult.NetworkFailure(
            NetworkIssue.NAME_RESOLUTION
        )
    )
    check(http == LoadResult.HttpFailure(503))

    // Kiểm tra cha hủy: hàm không được trả về NetworkFailure.
    var returnedNormally = false
    val parent = launch {
        loadNotesWithDeadline(slowApi, 10_000L)
        returnedNormally = true
    }
    delay(30L)
    parent.cancelAndJoin()
    check(!returnedNormally)
}
~~~

Kết quả cần kiểm tra là **bốn loại kết quả khác nhau**, không phải mọi trường hợp đều báo “Không có Internet”:

| API giả lập | Kết quả dự kiến |
| --- | --- |
| **fastApi** trả ghi chú nhanh | **LoadResult.Success** |
| **slowApi** vượt giới hạn 100 ms | **LoadResult.DeadlineExceeded** |
| **dnsErrorApi** ném UnknownHostException | **NetworkFailure(NAME_RESOLUTION)** |
| **serverErrorApi** trả HTTP 503 | **HttpFailure(503)** |
| Coroutine cha bị hủy | Hủy lan truyền; **không trả** kết quả lỗi mạng giả |

Các con số thời gian giúp bạn hình dung cơ chế; phép thử dựa vào đồng hồ thực có thể dao động trên máy đang quá tải. Với bộ kiểm thử tự động nghiêm túc, nên dùng **kotlinx-coroutines-test** để điều khiển thời gian ảo và kiểm chứng cancellation một cách ổn định. Không dùng **Thread.sleep** làm giả tác vụ suspend vì nó chặn luồng và không hợp tác hủy như **delay**.

## 7. Tích hợp với ViewModel và giao diện Jetpack Compose

Trong Android, ViewModel có thể quyết định trạng thái hiển thị theo **LoadResult**. Ví dụ sau sử dụng lại **RemoteNote**, **RemoteNotesApi** và **loadNotesWithDeadline** ở mục 5; cần các thư viện AndroidX Lifecycle ViewModel, Kotlin Coroutines và Flow:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed class NotesUiState {
    object Idle : NotesUiState()
    object Loading : NotesUiState()
    data class Content(val notes: List<RemoteNote>) : NotesUiState()
    data class Message(val text: String) : NotesUiState()
}

class NotesViewModel(
    private val remoteApi: RemoteNotesApi
) : ViewModel() {

    private val _uiState =
        MutableStateFlow<NotesUiState>(NotesUiState.Idle)

    val uiState: StateFlow<NotesUiState> = _uiState.asStateFlow()

    fun reload() {
        viewModelScope.launch {
            _uiState.value = NotesUiState.Loading

            val result = loadNotesWithDeadline(
                api = remoteApi,
                deadlineMillis = 5_000L
            )

            _uiState.value = when (result) {
                is LoadResult.Success ->
                    NotesUiState.Content(result.notes)
                LoadResult.DeadlineExceeded ->
                    NotesUiState.Message(
                        "Máy chủ chưa phản hồi trong 5 giây. Thử lại."
                    )
                is LoadResult.HttpFailure ->
                    NotesUiState.Message(
                        "Máy chủ trả mã HTTP " + result.statusCode
                    )
                is LoadResult.NetworkFailure ->
                    NotesUiState.Message(
                        messageFor(result.issue)
                    )
            }
        }
    }
}

private fun messageFor(issue: NetworkIssue): String =
    when (issue) {
        NetworkIssue.NAME_RESOLUTION ->
            "Không phân giải được tên máy chủ. Kiểm tra kết nối hoặc DNS."
        NetworkIssue.CONNECTION_FAILED ->
            "Không mở được kết nối đến máy chủ. Hãy thử lại."
        NetworkIssue.SOCKET_TIMEOUT ->
            "Kết nối phản hồi quá chậm. Hãy thử lại."
        NetworkIssue.CONNECTION_INTERRUPTED ->
            "Kết nối bị gián đoạn. Hãy thử lại."
        NetworkIssue.TLS_FAILURE ->
            "Không thiết lập được kết nối bảo mật."
        NetworkIssue.OTHER_IO ->
            "Có lỗi truyền dữ liệu. Hãy thử lại."
    }
~~~

Đây là ví dụ ngắn về **chuyển kết quả thành UI state**. Trong ứng dụng đầy đủ, cần bổ sung dependency injection/tạo ViewModel, xử lý lỗi chưa dự kiến, chính sách tránh nhiều yêu cầu làm mới chạy chồng nhau và trạng thái nội dung đã có từ Room.

Composable nên **quan sát state và gửi sự kiện**, thay vì tự gọi mạng mỗi lần tái hợp thành (*recomposition*). Có thể thu thập Flow thành Compose state theo vòng đời bằng **collectAsStateWithLifecycle()** của thư viện Lifecycle Compose, sau đó render **Loading**, **Content** hoặc **Message**. Khi ViewModel bị hủy, **viewModelScope** hủy các coroutine con: logic tại mục 5 sẽ tiếp tục truyền cancellation, không hiện một cảnh báo “mất kết nối” sai nguyên nhân.

Một rủi ro khác là người dùng nhấn **Làm mới** nhiều lần: phản hồi cũ có thể đến sau phản hồi mới và ghi đè UI state. Với yêu cầu chỉ cho phép một lần tải chủ động, ViewModel có thể giữ **Job** của lần tải hiện tại, hủy nó trước khi tạo lần mới; hoặc dùng toán tử Flow phù hợp khi xử lý luồng tìm kiếm. Đây là vấn đề điều phối công việc, không được giải quyết tự động chỉ bằng timeout.

## 8. Kết hợp Room để ứng dụng dùng được khi mất mạng

Với ứng dụng sổ tay cần hoạt động ngoại tuyến, dữ liệu đã lưu trong **Room** nên là nguồn hiển thị ổn định. Một yêu cầu mạng chỉ bổ sung hoặc đồng bộ dữ liệu; timeout không được làm mất danh sách ghi chú đã có trong cơ sở dữ liệu.

~~~text
Mở màn hình ghi chú
          │
          ▼
ViewModel quan sát Room Flow ─────────► Compose hiển thị cache cục bộ
          │                                        │
          └── Yêu cầu làm mới từ xa                │
                      │                            │
            ┌─────────┴──────────┐                 │
            ▼                    ▼                 │
        Thành công          Lỗi / timeout          │
            │                    │                 │
     Kiểm tra, cập nhật     Giữ dữ liệu cũ         │
        Room an toàn        + báo trạng thái       │
            │                    │                 │
            └──────────┬─────────┘                 │
                       ▼                           ▼
                  Room Flow phát danh sách mới nếu có thay đổi
~~~

Một chiến lược trải nghiệm người dùng phù hợp:

1. Hiển thị ghi chú từ Room ngay cả khi chưa có kết quả mạng.
2. Khi người dùng làm mới, hiển thị trạng thái đang đồng bộ mà vẫn giữ dữ liệu cũ.
3. Nếu thành công, cập nhật Room qua repository; Flow phát dữ liệu mới.
4. Nếu timeout hoặc lỗi mạng, giữ dữ liệu cục bộ và thông báo chính xác mức độ chắc chắn, ví dụ “Không tải được bản mới; đang hiển thị ghi chú trên thiết bị”.
5. Nếu server trả lỗi xác thực **401**, cần xử lý phiên đăng nhập; không tự động retry như lỗi mạng thoáng qua.

**Lưu ý:** Room lưu bền vững nhưng không tự đồng bộ với Internet. **WorkManager** có thể chạy công việc đồng bộ bền vững khi ràng buộc mạng phù hợp, hỗ trợ retry/backoff. Một WorkRequest không đảm bảo chạy ngay khi người dùng vừa nhấn nút; phần tải chủ động có thể do ViewModel điều phối, phần đồng bộ nền có thể giao cho WorkManager qua repository.

## 9. Kiểm tra khả năng kết nối mà không suy diễn quá mức

Android có **ConnectivityManager** và **NetworkCapabilities** để quan sát tình trạng mạng theo góc nhìn hệ thống. Chẳng hạn khả năng **NET_CAPABILITY_INTERNET** cho biết mạng có cấu hình/công bố khả năng truy cập Internet; **NET_CAPABILITY_VALIDATED** thường phản ánh hệ thống đã xác thực khả năng truy cập Internet theo cách kiểm tra của Android.

Tuy nhiên:

- Có mạng Wi-Fi không có nghĩa API của bạn có thể truy cập; captive portal, VPN, DNS, firewall hoặc server có thể cản trở.
- Trạng thái mạng thay đổi rất nhanh; kết quả kiểm tra tại thời điểm A không bảo đảm kết nối lúc yêu cầu thực sự chạy tại thời điểm B.
- Một **UnknownHostException** có thể đến từ hostname sai hoặc DNS lỗi, dù thiết bị vẫn truy cập các dịch vụ khác.
- Một **SocketTimeoutException** có thể xảy ra do server chậm hoặc đường truyền gặp vấn đề. Nó không chứng minh chắc chắn thiết bị đã mất mạng.

Vì vậy, dùng trạng thái mạng như **tín hiệu bổ sung để quyết định cách hiển thị hoặc lên lịch**, còn kết quả thật của request vẫn phải được xử lý. Khi cần chẩn đoán, hãy ghi **loại lỗi**, thời gian chờ cấu hình, thời điểm yêu cầu và mã HTTP (nếu có). Tránh ghi thẳng token truy cập, dữ liệu ghi chú riêng tư hoặc thông tin nhạy cảm vào Logcat.

## 10. Timeout, retry và tính an toàn của thao tác ghi

### 10.1. Khi nào nên thử lại?

| Trường hợp | Hướng xử lý điển hình |
| --- | --- |
| Timeout khi **GET** dữ liệu | Có thể cho người dùng thử lại hoặc retry giới hạn, có backoff nếu phù hợp. |
| DNS/đứt kết nối tạm thời | Có thể chờ trạng thái mạng tốt hơn và retry có kiểm soát. |
| HTTP **401** | Yêu cầu xác thực hoặc làm mới phiên theo cơ chế phù hợp; không retry vô hạn. |
| HTTP **404** | Kiểm tra URL/tài nguyên không tồn tại; retry mù quáng thường không giúp. |
| HTTP **429/503** | Cân nhắc retry có giới hạn, backoff và tuân thủ **Retry-After** nếu server cung cấp. |
| Coroutine bị hủy vì rời màn hình | Tôn trọng cancellation; không tự sinh retry UI ngoài vòng đời màn hình. |

**Backoff** là tăng khoảng chờ giữa các lần thử; thường kết hợp độ ngẫu nhiên (*jitter*) để nhiều thiết bị không thử lại cùng lúc. Cần giới hạn số lần thử, ghi nhận lỗi và cho người dùng kiểm soát khi phù hợp.

### 10.2. Deadline không chứng minh server chưa xử lý yêu cầu

Đặc biệt với thao tác **POST** tạo ghi chú hoặc gửi đơn hàng, app có thể timeout **sau khi server đã nhận và xử lý** yêu cầu nhưng **trước khi phản hồi về đến thiết bị**:

~~~text
Client gửi thao tác tạo ghi chú
             │
             ▼
         Server lưu thành công
             │
         phản hồi bị chậm / mất
             │
             ▼
       Client vượt deadline
~~~

Nếu cứ retry một thao tác tạo mới mà không có cơ chế nhận diện yêu cầu, bạn có thể tạo **bản ghi trùng**. Với nghiệp vụ cần bảo đảm, hãy dùng khóa idempotency hoặc mã yêu cầu duy nhất, khóa chính phù hợp, quy tắc đối soát trạng thái từ server và retry được thiết kế cho thao tác đó.

Khi coroutine bị hủy, một tác dụng phụ ở phía server **không tự động được hoàn tác**. Đây là lý do cần tách **hết thời gian chờ của client** khỏi **kết quả nghiệp vụ ở phía server**.

## 11. Những sai lầm thường gặp

### Sai lầm 1 — Bắt mọi Exception rồi báo “Mất mạng”

~~~kotlin
// Cách xử lý sai về mặt ngữ nghĩa:
try {
    doSomething()
} catch (error: Exception) {
    showMessage("Mất mạng")
}
~~~

Đoạn này có thể nuốt **CancellationException**, biến lỗi parse dữ liệu hoặc lỗi lập trình thành thông báo mạng. Hãy bắt những loại lỗi có thể xử lý được theo tầng, ưu tiên truyền lại cancellation và để lỗi bất ngờ được quan sát, báo cáo đúng nguyên nhân.

### Sai lầm 2 — Nhầm thời gian giới hạn với thời gian thực thi chính xác

**withTimeout(2_000L)** không phải một bộ hẹn giờ bảo đảm mọi thao tác kết thúc vật lý đúng tại mốc 2.000 ms. Cancellation có tính hợp tác; một thư viện chặn luồng, không hỗ trợ hủy hoặc xử lý nặng có thể vẫn giữ tài nguyên lâu hơn. Với I/O thực tế, chọn API suspend/cancellable hoặc thiết lập giới hạn ở tầng HTTP client.

### Sai lầm 3 — Xem null là “không có ghi chú”

Nếu **withTimeoutOrNull** trả null, hãy đặt tên kết quả là **DeadlineExceeded**; nó khác với kết quả thành công trả về một danh sách rỗng **emptyList()**. Hai trạng thái này mang ý nghĩa sản phẩm khác nhau.

### Sai lầm 4 — Đặt timeout quanh toàn bộ luồng rồi che giấu lỗi tầng dưới

Nếu code lồng nhiều **withTimeout** mà ở tầng ngoài bắt tất cả **TimeoutCancellationException** thành “hết hạn 5 giây”, bạn có thể nhầm với deadline 1 giây của tầng trong. Đặt một ranh giới rõ ràng, chọn kiểu kết quả rõ nghĩa và ghi nhận tầng phát sinh lỗi.

### Sai lầm 5 — Retry ngay liên tục hoặc retry thao tác không an toàn

Thử lại không giới hạn có thể tiêu hao pin, dữ liệu di động và tăng tải server. Với thao tác ghi, cần xem xét idempotency, tính nhất quán và tình trạng yêu cầu trước đó.

## 12. Bài tập thực hành

### Bài 1 — Phân loại

Cho các tình huống độc lập:

1. API trả danh sách ghi chú sau **300 ms**, deadline coroutine là **2.000 ms**.
2. API vẫn đang chờ sau **2.000 ms**, deadline coroutine là **1.000 ms**.
3. Yêu cầu báo **UnknownHostException** sau **100 ms**.
4. Máy chủ trả **HTTP 503** sau **250 ms**.
5. ViewModel bị hủy ở **200 ms**, trước khi tải hoàn tất.

Hãy điền loại kết quả: **Success**, **DeadlineExceeded**, **NetworkFailure(NAME_RESOLUTION)**, **HttpFailure(503)** hoặc **hủy lan truyền**. Nêu rõ tình huống nào thực sự chứng minh thiết bị mất toàn bộ kết nối Internet.

### Bài 2 — Hoàn thiện giao diện offline-first

Ứng dụng có 12 ghi chú trong Room. Người dùng nhấn “Làm mới”, request quá hạn sau 5 giây.

Hãy mô tả cách giao diện cập nhật khi bắt đầu tải, khi timeout, và khi người dùng nhấn “Thử lại”. Giải thích tại sao không xóa 12 ghi chú chỉ vì request mạng thất bại.

### Bài 3 — Phân biệt các timeout

Cho ứng dụng đặt deadline coroutine **5 giây** và HTTP client đặt read timeout **2 giây**. Máy chủ chấp nhận kết nối nhưng không gửi dữ liệu mới trong quá 2 giây. Kết quả nào có thể xuất hiện trước? Vì sao không nên gắn mọi lỗi loại này thành “thiết bị ngoại tuyến”?

### Bài 4 — Kiểm tra cancellation

Sửa API giả lập để dùng **delay(10_000L)**. Tạo coroutine con với deadline **20_000L**, sau đó hủy coroutine cha ở giây thứ nhất. Hãy kiểm tra hàm tải không trả về **NetworkFailure** và không tiếp tục cập nhật UI state khi cha đã hủy.

### Bài 5 — Retry thao tác ghi

Ứng dụng gửi yêu cầu tạo ghi chú, sau 3 giây client timeout. Server có thể đã lưu ghi chú. Thiết kế một cách retry tránh tạo bản ghi trùng, nêu thông tin nào phải giữ lại trên thiết bị và điều kiện nào cho phép xác nhận ghi chú đã được đồng bộ.

### Gợi ý tự đối chiếu

| Bài 1 | Kết quả đúng |
| --- | --- |
| Tình huống 1 | **Success** |
| Tình huống 2 | **DeadlineExceeded** nếu API hợp tác hủy theo deadline coroutine |
| Tình huống 3 | **NetworkFailure(NAME_RESOLUTION)** |
| Tình huống 4 | **HttpFailure(503)** |
| Tình huống 5 | **Hủy lan truyền**, không phải lỗi mạng |

Không tình huống nào trong năm tình huống trên **một mình nó** chứng minh thiết bị đã mất toàn bộ kết nối Internet.

Ở **bài 2**, giữ nguyên 12 ghi chú trong Room, hiển thị thông báo tải bản mới thất bại và cho phép thử lại. Ở **bài 3**, read timeout của HTTP client có thể phát sinh trước deadline coroutine; cần nhận diện đây là giới hạn của tầng socket/client. Ở **bài 4**, **CancellationException** phải được truyền lại. Ở **bài 5**, lưu định danh yêu cầu/idempotency key và trạng thái đồng bộ, hỏi lại server hoặc đối soát theo hợp đồng API trước khi tự tạo một yêu cầu mới độc lập.

## 13. Ghi nhớ để ứng dụng đúng trong dự án Android

**Timeout trả lời câu hỏi “đã chờ quá thời hạn chưa?”, còn lỗi kết nối phản ánh sự cố quan sát được ở tầng truyền tải.** Một lần timeout không đủ để kết luận thiết bị đã mất Internet; mất mạng cũng không nhất thiết tạo cùng một loại ngoại lệ. Coroutine còn có tín hiệu **cancellation** để quản lý công việc theo vòng đời, cần giữ riêng với các loại lỗi này.

Trong ứng dụng Android bằng Kotlin và Jetpack Compose, hãy đặt timeout tại tầng thích hợp, chuyển kết quả thành UI state rõ nghĩa trong ViewModel, giữ ghi chú bền vững qua Room và Flow, và dùng WorkManager cho tác vụ nền cần lập lịch/lặp lại theo điều kiện mạng. Khi kiểm thử trên thiết bị, đo thời gian phản hồi và chuẩn bị phát hành qua Google Play, hãy thử cả mạng tốt, mạng chậm, DNS lỗi, offline, server trả lỗi và hủy màn hình; xác minh từng trường hợp bằng dữ liệu cùng log có kiểm soát.
