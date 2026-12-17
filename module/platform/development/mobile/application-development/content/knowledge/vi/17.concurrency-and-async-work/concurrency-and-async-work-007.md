# Chuyển callback thành API bất đồng bộ có thể hủy

> **Chương:** Đồng thời và bất đồng bộ  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt callback một lần, callback nhiều lần, hàm suspend/async, Flow/AsyncSequence và tác vụ có khả năng hủy.
2. Giải thích vì sao chỉ bọc callback bằng một hàm suspend/async **chưa đủ** để hủy đúng, xử lý lỗi và giải phóng tài nguyên.
3. Viết bridge Kotlin bằng **suspendCancellableCoroutine**, hủy request bên dưới, không resume continuation nhiều lần và xử lý callback đến sau.
4. Phân tích race: hủy trước khi đăng ký hoàn tất, callback đồng bộ trong lúc đăng ký, hủy và callback cùng lúc, và SDK ném lỗi khi tạo request.
5. Dùng **callbackFlow** và **awaitClose** cho nguồn nhiều sự kiện; hiểu buffer, backpressure và lifecycle collector.
6. Dùng **withCheckedThrowingContinuation** kết hợp **withTaskCancellationHandler** trong Swift, xử lý race bằng một trạng thái đồng bộ an toàn.
7. Phân biệt hủy tác vụ đọc để hiển thị với công việc ghi local và đồng bộ server cần bền vững qua lifecycle màn hình.
8. Thiết kế timeout/retry, idempotency, kiểm thử và logging để xác minh hủy hoạt động đúng.

## 1. Bài toán: màn hình đã đóng nhưng callback vẫn về

Ứng dụng bảo trì có màn hình **Chi tiết phiếu #42**. Một SDK cũ cung cấp API:

~~~kotlin
legacyClient.fetchTicket("42") { result ->
    // Callback trả về sau khi network hoặc SDK hoàn tất.
}
~~~

Người dùng mở phiếu #42, lập tức quay lại rồi mở phiếu #43. Nếu request cũ chưa bị hủy hoặc callback cũ vẫn được xử lý, ứng dụng có thể gặp:

- Nội dung của phiếu #42 hiện nhầm trên màn hình #43.
- Callback giữ Activity/Fragment/View đã bị hủy gây memory leak.
- Kết nối và pin bị sử dụng cho tác vụ không ai còn cần.
- Snackbar lỗi từ màn hình cũ xuất hiện ở màn hình mới.
- UI hiển thị **Đã lưu/Đã đồng bộ** mặc dù tác vụ bên dưới chưa được xác nhận.

**Câu hỏi chính:** ai sở hữu request, ai hủy nó, hủy có đến được SDK thật không, và callback sau hủy phải được xử lý thế nào?

Trong bài, ví dụ xuyên suốt là **đọc chi tiết phiếu từ SDK cũ**. Một thao tác đọc chỉ để hiển thị thường có thể hủy khi màn hình rời đi. Ngược lại, ghi bản nháp người dùng đã xác nhận hoặc đồng bộ offline cần một kiến trúc bền vững riêng.

## 2. Bốn khái niệm không nên đánh đồng

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| **Callback** | Hàm được SDK gọi khi có kết quả/sự kiện | onSuccess, onError |
| **Suspension** | Coroutine/Task chờ kết quả mà không phải block một thread | suspend fun, async throws |
| **Cancellation** | Caller báo không còn muốn tiếp tục; nơi nhận phải hợp tác | Job.cancel, Task.cancel |
| **Underlying cancellation** | SDK dừng/hủy operation hoặc unregister observer thật | requestHandle.cancel, token.invalidate |

**Không nhầm suspension với blocking.** Một hàm có từ khóa suspend không tự động khiến lời gọi blocking bên trong thành non-blocking; một Swift async function cũng không làm cho SDK callback cũ tự hủy khi Task bị cancel.

### Hủy có nhiều cấp độ

1. **Ngừng chờ kết quả ở caller.**
2. **Ngừng cập nhật màn hình** đã rời đi.
3. **Yêu cầu SDK hủy kết nối hoặc bỏ observer.**
4. **Giải phóng tài nguyên thiết bị** theo đúng thread/executor.
5. **Hoàn tác giao dịch trên backend**, nếu backend hỗ trợ.

Bốn cấp đầu có thể phối hợp từ phía app; cấp cuối **không tự được bảo đảm**. Hủy HTTP request sau khi server đã nhận dữ liệu không chứng minh server chưa ghi.

## 3. Chọn bridge theo loại callback

| API cũ | API mới thường hợp lý | Rủi ro chính |
|---|---|---|
| Một callback success hoặc failure | Kotlin suspend / Swift async throws | Resume trùng, race cancellation |
| Nhiều callback cập nhật sensor, location, progress | Kotlin Flow / Swift AsyncStream | Leak observer, buffer/backpressure |
| Callback có data, error và terminal completion | Flow / AsyncThrowingStream | Phân biệt terminal và sự kiện phục hồi |
| API đã cung cấp suspend/async native | **Dùng API native** | Bọc dư gây rối scope/cancel |
| API chỉ blocking không có cancel | Dispatch phù hợp hoặc thay API | Cancel không làm dừng blocking I/O |
| Tác vụ phải chạy qua process death | Durable queue / scheduler của OS | ViewModel/Task không bền vững |

Trước khi viết bridge, cần xác minh contract SDK:

- Callback có **đúng một lần** hay có thể nhiều lần?
- Callback có thể chạy **ngay trong hàm đăng ký** hay chỉ sau khi trả về?
- Callback được gọi từ thread/executor nào?
- Hàm đăng ký có thể ném exception không?
- Request handle trả về bằng cách nào, có cho cancel/unregister không?
- Cancel có được gọi từ thread bất kỳ, có idempotent và non-throwing không?
- Callback có thể tới **sau cancel** không?
- Kết quả có chứa resource phải close nếu caller đã hủy không?

Không giả định các hành vi này khi chưa có tài liệu hoặc thử nghiệm.

## 4. State machine và bốn lịch race

Một request một kết quả cần trạng thái terminal rõ ràng:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Success: callback thành công
    Pending --> Failure: callback/đăng ký báo lỗi
    Pending --> Cancelled: caller hủy
    Success --> [*]
    Failure --> [*]
    Cancelled --> [*]
~~~

**Bất biến quan trọng:** một continuation chỉ được resume tối đa **một lần**. Sau khi đã terminal, callback trùng hoặc đến muộn không được gây cập nhật sai.

~~~text
A. Bình thường:
   đăng ký → nhận handle → callback → resume

B. Hủy sau đăng ký:
   đăng ký → nhận handle → cancel → handle.cancel()
   callback đến muộn → bỏ qua kết quả

C. Hủy TRƯỚC KHI đăng ký trả handle:
   bắt đầu đăng ký → cancel → đăng ký trả handle
                             → handle.cancel() ngay

D. SDK gọi callback ngay lúc đăng ký:
   bắt đầu đăng ký → callback success → resume
                   → SDK mới trả handle
~~~

Trường hợp **C** là lỗi kinh điển: nếu cancellation handler chỉ gọi handle?.cancel() khi handle vẫn đang null, request bị bỏ sót. Phải **ghi nhớ đã hủy** để xử lý handle được trả về sau đó.

Trường hợp **D** yêu cầu bridge không phụ thuộc vào việc đã lưu handle thì mới được nhận callback.

### Exactly-once ở các cấp độ khác nhau

- **Continuation:** tối đa một lần resume.
- **SDK:** có thể vi phạm hợp đồng, gọi callback nhiều lần; bridge phải tự bảo vệ.
- **Coroutine/Task:** cancellation cạnh tranh với callback; outcome tùy ngữ nghĩa runtime.
- **Backend:** hủy client không có nghĩa transaction server exactly once hoặc đã rollback.

## 5. Mô hình SDK callback giả định trong Kotlin

~~~kotlin
data class Ticket(
    val id: String,
    val title: String
)

interface RequestHandle {
    // Hợp đồng ví dụ: idempotent, non-throwing,
    // gọi được từ thread phù hợp với SDK.
    fun cancel()
}

interface LegacyTicketClient {
    // Callback có thể chạy từ thread khác hoặc ngay khi đăng ký.
    fun fetchTicket(
        id: String,
        callback: (Result<Ticket>) -> Unit
    ): RequestHandle
}
~~~

Đây là **API phục vụ học tập**, không phải một SDK cụ thể. Khi dùng API thật, cần theo đúng thread policy và contract của thư viện.

Mục tiêu chuyển thành:

~~~kotlin
suspend fun LegacyTicketClient.awaitTicket(
    id: String
): Ticket
~~~

Khi đã bridge đúng, caller có thể dùng try/catch và Job cancellation tự nhiên.

## 6. Phản ví dụ: suspendCoroutine nhưng không hủy SDK

~~~kotlin
// PHẢN VÍ DỤ: chỉ biến callback thành điểm chờ.
suspend fun LegacyTicketClient.awaitUnsafe(
    id: String
): Ticket = suspendCoroutine { continuation ->
    fetchTicket(id) { result ->
        result.fold(
            onSuccess = { continuation.resume(it) },
            onFailure = {
                continuation.resumeWithException(it)
            }
        )
    }
}
~~~

Vấn đề:

- Không có đường gửi cancel tới SDK.
- Callback sau khi màn hình biến mất vẫn có thể được kích hoạt.
- Callback gọi lặp có thể resume trùng.
- Không xử lý hủy trước khi hàm đăng ký trả handle.
- Nếu callback trả một resource, không có cleanup khi caller không còn nhận.
- Nếu SDK ném lỗi đồng bộ khi đăng ký, exception chưa được xử lý theo contract bridge.

**suspendCoroutine không phải thay thế trực tiếp cho một API có hủy.** Hãy dùng **suspendCancellableCoroutine** và tự nối cleanup.

## 7. Kotlin: bridge một kết quả có cancellation

~~~kotlin
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.suspendCancellableCoroutine

suspend fun LegacyTicketClient.awaitTicket(
    id: String
): Ticket = suspendCancellableCoroutine { continuation ->

    val lock = Any()
    var cancelled = false
    var request: RequestHandle? = null
    val callbackConsumed = AtomicBoolean(false)

    continuation.invokeOnCancellation {
        val toCancel = synchronized(lock) {
            cancelled = true
            val old = request
            request = null
            old
        }

        // Tránh gọi code ngoại lai trong lock.
        toCancel?.cancel()
    }

    try {
        val returnedHandle = fetchTicket(id) { result ->
            if (callbackConsumed.compareAndSet(false, true)) {
                synchronized(lock) {
                    request = null
                }

                result.fold(
                    onSuccess = { continuation.resume(it) },
                    onFailure = {
                        continuation.resumeWithException(it)
                    }
                )
            }
        }

        // Nếu bị hủy trong khi fetchTicket chưa trả về,
        // handle phải được hủy ngay khi vừa nhận.
        val cancelImmediately = synchronized(lock) {
            if (cancelled) {
                true
            } else {
                if (!callbackConsumed.get()) {
                    request = returnedHandle
                }
                false
            }
        }

        if (cancelImmediately) {
            returnedHandle.cancel()
        }
    } catch (error: Exception) {
        if (callbackConsumed.compareAndSet(false, true)) {
            continuation.resumeWithException(error)
        }
    }
}
~~~

### Giải thích từng lớp bảo vệ

| Cơ chế | Vấn đề xử lý |
|---|---|
| **suspendCancellableCoroutine** | Liên kết chờ kết quả với Job cancellation |
| **invokeOnCancellation** | Yêu cầu SDK hủy request bên dưới |
| **synchronized(lock)** | Không đọc/ghi trạng thái cancelled/handle theo cách race |
| **cancelImmediately** | Hủy request nếu handle được trả về **sau cancellation** |
| **AtomicBoolean** | Chỉ cho callback SDK đầu tiên được resume continuation |
| **resumeWithException** | Đưa lỗi callback hoặc đăng ký vào đường try/catch |
| **Gọi cancel ngoài lock** | Tránh deadlock khi cancel phát callback đồng bộ |
| **Không giữ handle khi đã callback** | Giảm reference còn sót sau kết thúc |

### Giả định quan trọng

RequestHandle.cancel() trong ví dụ phải **không ném exception**, an toàn khi gọi lặp và được phép gọi từ ngữ cảnh cancellation. Nếu SDK yêu cầu cancel ở main thread hoặc executor riêng, cần một lớp adapter chuyển việc cancel tới đúng nơi. Nếu cancel có thể ném lỗi, phải xử lý/log nó mà **không để exception từ cleanup phá hủy đường hủy**.

Một số SDK vẫn gọi callback sau khi cancel. Bridge cần bỏ qua callback trùng và không dùng callback muộn để cập nhật màn hình đã rời đi.

**AtomicBoolean chỉ bảo vệ callback resume-once; cancellation do coroutine runtime xử lý riêng.** Khi Job đã bị hủy, việc callback success tới sau không được biến kết quả thành một thành công có thể tiếp tục xử lý.

## 8. Tại sao kiểm tra isActive rồi resume chưa đủ?

Một cách viết dễ sai:

~~~kotlin
// PHẢN VÍ DỤ khi callback có thể gọi từ nhiều thread.
if (continuation.isActive) {
    continuation.resume(ticket)
}
~~~

Hai callback có thể cùng quan sát isActive = true rồi cả hai đều cố resume, vì check và resume không phải một thao tác nguyên tử. Nếu SDK thực sự bảo đảm callback một lần, bridge đơn giản hơn có thể đủ; nếu không, dùng gate atomic/lock đúng như ví dụ.

### Prompt cancellation trong Kotlin

Một callback có thể phát success trước khi coroutine thực sự được scheduler cho chạy lại:

~~~text
SDK callback success
     ↓
continuation.resume(ticket)
     ↓
Job bị hủy trước khi coroutine chạy lại trên dispatcher
     ↓
Caller có thể nhận CancellationException
thay vì tiếp tục xử lý ticket.
~~~

Ngữ nghĩa này giúp tránh cập nhật UI từ Job đã hủy. Tuy nhiên nó **không hoàn tác** request đã tới server hoặc resource SDK đã hoàn thành.

### Resource có thể đóng

Nếu kết quả là một stream/file descriptor/camera handle, phải giải quyết trường hợp continuation được resume bằng resource nhưng caller bị cancel trước khi sở hữu và close resource. Các overload resume có **onCancellation** hoặc cơ chế chuyển ownership/cleanup phù hợp theo phiên bản kotlinx.coroutines có thể cần thiết. Ví dụ Ticket immutable ở đây không có tài nguyên phải đóng.

## 9. Lỗi và CancellationException

Khi wrapper trả kết quả lỗi, repository/ViewModel cần phân biệt:

- Lỗi nghiệp vụ không tìm thấy phiếu.
- Không có quyền hoặc chưa đăng nhập.
- Network timeout/service unavailable.
- SDK không đăng ký request được.
- **CancellationException** khi Job bị hủy vì lifecycle/user interaction.

Không chuyển CancellationException thành snackbar **“Mạng lỗi”** như một lỗi bình thường.

~~~kotlin
viewModelScope.launch {
    try {
        val ticket = client.awaitTicket("42")
        // Cập nhật UiState nếu task vẫn thuộc màn hình hiện tại.
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        // Map lỗi sang domain error rồi hiện UI phù hợp.
    }
}
~~~

Cần imports Kotlin coroutines và AndroidX ViewModel. Không hiện nguyên stack trace hoặc token trong thông báo UI.

## 10. Structured concurrency: owner phải rõ ràng

Cùng một bridge có thể được gọi trong các scope khác nhau:

| Owner | Tuổi thọ | Dùng cho |
|---|---|---|
| **viewModelScope** | Cho đến khi ViewModel bị clear | Đọc detail, tìm kiếm, UI state |
| **lifecycleScope** | Gắn LifecycleOwner | Thao tác UI ngắn |
| **viewLifecycleOwner.lifecycleScope** | Vòng đời View của Fragment | Thu thập Flow để render View |
| **repeatOnLifecycle** | Chạy collector tại trạng thái lifecycle đã chọn | Event stream cần dừng khi UI không active |
| **coroutineScope** | Cấu trúc cha–con, hủy có lan truyền | Nhiều tác vụ liên quan |
| **WorkManager** | Công việc có persistence/conditions ở Android | Đồng bộ nền không phụ thuộc một màn hình |

**Không dùng GlobalScope** làm cách né cancellation chỉ để request “cứ chạy cho xong”. Nếu tác vụ phải chạy bền vững, hãy thiết kế queue/durable storage và scheduler đúng.

### Ví dụ ViewModel hủy request của phiếu cũ

~~~kotlin
sealed interface DetailState {
    data object Idle : DetailState
    data class Loading(val id: String) : DetailState
    data class Ready(val ticket: Ticket) : DetailState
    data class Error(
        val id: String,
        val message: String
    ) : DetailState
}

class TicketDetailViewModel(
    private val client: LegacyTicketClient
) : ViewModel() {

    private val _state = MutableStateFlow<DetailState>(
        DetailState.Idle
    )
    val state: StateFlow<DetailState> =
        _state.asStateFlow()

    private var loadJob: Job? = null

    fun showTicket(id: String) {
        loadJob?.cancel()

        loadJob = viewModelScope.launch {
            _state.value = DetailState.Loading(id)

            try {
                val ticket = client.awaitTicket(id)
                _state.value = DetailState.Ready(ticket)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _state.value = DetailState.Error(
                    id,
                    "Chưa tải được phiếu. Thử lại."
                )
            }
        }
    }
}
~~~

Đoạn này giả định event showTicket được điều phối trên UI/main thread, ViewModel có factory/DI cấp client và Kotlin hỗ trợ data object. Nếu nhiều nguồn có thể cập nhật state ngoài Job, cần thêm guard request ID/version tại owner.

**Khi chuyển từ #42 sang #43**, loadJob của #42 bị hủy; callback cũ không còn quyền ghi đè state cho phiếu mới.

## 11. Timeout và underlying cancellation

~~~kotlin
val ticket = withTimeout(8_000L) {
    client.awaitTicket("42")
}
~~~

Timeout hủy coroutine đang chờ. Nếu bridge nối cancel đúng, SDK cũng nhận tín hiệu. Nhưng:

- Timeout của caller khác timeout socket/HTTP.
- Request có thể đã tới server và vẫn tiếp tục ở đó.
- Timeout không là bằng chứng rollback.
- Mốc 8 giây chỉ là dữ liệu minh họa; sản phẩm cần đo theo loại mạng và tác vụ.
- Không nên retry vô hạn một hành động có side effect mà thiếu idempotency.

**Nếu chỉ withTimeout mà bridge không hủy underlying request**, caller ngừng chờ nhưng I/O có thể vẫn tiêu tốn tài nguyên.

## 12. Một continuation không dành cho nhiều callback

API sensor, định vị, progress download hoặc connectivity có thể phát nhiều lần:

~~~text
onConnected
onProgress 10%
onProgress 60%
onProgress 100%
onDisconnected
~~~

Không thể gọi continuation.resume cho mọi event. Một continuation là **một lần trả kết quả**; với nhiều giá trị, dùng **Flow** hoặc **AsyncSequence** và có contract rõ cho completion/error.

## 13. Kotlin callbackFlow với awaitClose

SDK sensor giả định:

~~~kotlin
data class SensorReading(
    val temperatureC: Double,
    val timestampMillis: Long
)

interface SensorSubscription {
    fun cancel()
}

interface LegacySensor {
    fun subscribe(
        listener: (SensorReading) -> Unit
    ): SensorSubscription
}
~~~

Bridge:

~~~kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

fun LegacySensor.readings(): Flow<SensorReading> =
    callbackFlow {
        val subscription = subscribe { reading ->
            // Có thể được gọi từ thread khác.
            trySend(reading)
        }

        awaitClose {
            subscription.cancel()
        }
    }
~~~

**Điểm chính:**

1. Collector bắt đầu → callbackFlow đăng ký listener.
2. SDK phát nhiều lần → callback đẩy từng dữ liệu vào channel bằng trySend.
3. Collector hủy hoặc channel đóng → awaitClose dọn subscription.
4. Collector mới thường đăng ký một listener mới vì Flow này là **cold**.

**Không bỏ awaitClose** nếu SDK vẫn giữ listener. callbackFlow yêu cầu logic cleanup để tránh giữ observer khi downstream đã ngừng.

### Backpressure và mất sự kiện

trySend không suspend, có thể thất bại khi channel đóng/buffer đầy. Ví dụ đơn giản bỏ qua kết quả để tập trung vào cancellation; sản phẩm thật phải quyết định chiến lược.

- Nhiệt độ mới nhất → có thể bỏ qua mẫu trung gian.
- Thanh toán, audit hoặc event nghiệp vụ bắt buộc → **không** chấp nhận bỏ event vô điều kiện.
- Nguồn quá nhanh → cân nhắc buffer có giới hạn, throttle, coalesce hoặc giao thức hỗ trợ backpressure.

Ví dụ chỉ giữ cập nhật mới nhất khi collector chậm:

~~~kotlin
import kotlinx.coroutines.flow.conflate

val newestOnly: Flow<SensorReading> =
    sensor.readings().conflate()
~~~

Chỉ dùng **conflate** khi nghiệp vụ chấp nhận mất các giá trị trung gian.

### Error và completion của stream

Nếu SDK có callback onError/onComplete, bridge cần dùng close(cause)/close() hoặc event có kiểu theo hợp đồng nguồn. Khi channel đóng, awaitClose vẫn phải dọn listener. Không đặt thao tác unregister vào onViewRecycled của một row hoặc chờ Activity onDestroy mới dọn.

## 14. Nhiều collector có thể tạo nhiều đăng ký

~~~text
Collector A ── subscribe() → Listener A
Collector B ── subscribe() → Listener B
~~~

Flow tạo bởi callbackFlow là **cold**; mỗi collection thường chạy lại block. Với sensor/location tốn pin, có thể dùng **shareIn** hoặc **stateIn** cùng scope và chính sách SharingStarted phù hợp.

Cần trả lời:

- Có thực sự cần chia sẻ cùng nguồn?
- Nguồn cần bật khi ứng dụng foreground hay chỉ khi màn hình quan sát?
- Có muốn replay giá trị cuối cùng cho subscriber mới?
- Khi không còn subscriber, subscription có được dừng?
- Có quyền camera/vị trí cần xác thực lại khi mở?

Không biến mọi nguồn callback thành một singleton sống suốt quá trình app hoạt động.

## 15. So sánh một-shot bridge và event stream

| Nội dung | suspendCancellableCoroutine | callbackFlow |
|---|---|---|
| Số kết quả | Một kết quả terminal | Nhiều giá trị |
| Cleanup | invokeOnCancellation | awaitClose |
| Success | resume(value) | trySend(value) |
| Error | resumeWithException | close(cause) hoặc error event |
| Duplicate callback | Gate resume-once | Có thể là nhiều giá trị hợp lệ |
| Buffer | Không phải stream | Cần quyết định backpressure |
| Nhiều caller/collector | Mỗi invocation tạo request | Mỗi collection thường tạo subscription |
| Use case | Đọc chi tiết phiếu | Sensor, progress, trạng thái kết nối |

**Quy tắc lựa chọn:** không tạo Flow cho một callback one-shot chỉ để có cú pháp mới; cũng không ép một callback nhiều lần vào continuation một lần.
## 16. Swift: checked continuation chuyển completion handler thành async

Một SDK iOS cũ có thể trả kết quả qua completion handler. Swift Concurrency cung cấp:

- **withCheckedContinuation** cho một kết quả không ném lỗi.
- **withCheckedThrowingContinuation** cho một kết quả hoặc Error.
- **withTaskCancellationHandler** để nhận tín hiệu Task cancellation.
- **Task.checkCancellation()** để chủ động kiểm tra và ném CancellationError.
- **AsyncStream/AsyncThrowingStream** cho nhiều sự kiện liên tiếp.

**Checked continuation không tự hủy request SDK.** Nó không thay thế việc quản lý request token, ownership và race với cancellation.

### Mô hình SDK giả định

~~~swift
import Foundation

struct Ticket: Sendable {
    let id: String
    let title: String
}

protocol LegacyRequest: Sendable {
    // Contract minh họa: cancel() non-throwing, idempotent,
    // có thread policy rõ ràng.
    func cancel()
}

protocol LegacyTicketClient: Sendable {
    func fetchTicket(
        id: String,
        completion: @escaping @Sendable
            (Result<Ticket, Error>) -> Void
    ) throws -> any LegacyRequest
}
~~~

Đây là protocol **giả định phục vụ bài học**. Một SDK Objective-C cũ có thể không Sendable hoặc yêu cầu callback/cancel trên executor riêng. Không tự thêm Sendable/@unchecked Sendable cho SDK nếu chưa kiểm chứng an toàn giữa các thread.

## 17. Swift: phản ví dụ chỉ dùng continuation

~~~swift
// PHẢN VÍ DỤ: bỏ qua lỗi đăng ký và không nối Task cancellation.
func fetchUnsafe(
    id: String,
    client: any LegacyTicketClient
) async throws -> Ticket {
    try await withCheckedThrowingContinuation { continuation in
        _ = try? client.fetchTicket(id: id) { result in
            continuation.resume(with: result)
        }
    }
}
~~~

Đoạn trên có nhiều vấn đề:

1. **try?** nuốt lỗi đăng ký; continuation có thể không bao giờ được resume.
2. Callback SDK gọi trùng → resume hai lần, vi phạm checked continuation.
3. Task.cancel không gọi request.cancel.
4. Cancellation có thể đến trước khi fetchTicket trả handle.
5. Không có cơ chế loại bỏ callback đến muộn.
6. Nếu API chỉ cho cancel trên main thread, wrapper không biết điều đó.

Không chỉ thêm một onCancel callback và một biến Boolean thường: callback và cancellation có thể chạy đồng thời trên hai thread, nên cần một cơ chế bảo vệ trạng thái terminal.

## 18. Swift: bridge an toàn với NSLock và cancellation handler

### 18.1. State holder bảo đảm một outcome terminal

Dùng một object có lock, quản lý continuation, request handle và trạng thái cancelled/finished. **Cancel và resume được gọi ngoài lock** để tránh deadlock khi SDK có thể gọi callback đồng bộ.

~~~swift
import Foundation

final class TicketContinuationBridge: @unchecked Sendable {
    private let lock = NSLock()

    private var continuation:
        CheckedContinuation<Ticket, Error>?
    private var request: (any LegacyRequest)?

    private var cancelled = false
    private var finished = false

    // Nếu bị cancel trước khi cài continuation,
    // resume CancellationError và không đăng ký request.
    func install(
        _ newContinuation: CheckedContinuation<Ticket, Error>
    ) -> Bool {
        lock.lock()
        let wasCancelled = cancelled

        if !wasCancelled {
            continuation = newContinuation
        }
        lock.unlock()

        if wasCancelled {
            newContinuation.resume(
                throwing: CancellationError()
            )
        }
        return !wasCancelled
    }

    // Handle có thể tới sau khi cancellation đã xảy ra.
    func installHandle(_ newRequest: any LegacyRequest) {
        lock.lock()
        let cancelNow = cancelled

        if !finished {
            request = newRequest
        }
        lock.unlock()

        if cancelNow {
            newRequest.cancel()
        }
    }

    // Callback success/failure đầu tiên thắng.
    func finish(_ result: Result<Ticket, Error>) {
        lock.lock()

        guard !finished else {
            lock.unlock()
            return
        }

        finished = true
        let toResume = continuation
        continuation = nil
        request = nil
        lock.unlock()

        toResume?.resume(with: result)
    }

    // Task cancellation thắng nếu chưa terminal.
    func cancel() {
        lock.lock()

        guard !finished else {
            lock.unlock()
            return
        }

        finished = true
        cancelled = true

        let toCancel = request
        let toResume = continuation
        request = nil
        continuation = nil
        lock.unlock()

        toCancel?.cancel()
        toResume?.resume(
            throwing: CancellationError()
        )
    }
}
~~~

### 18.2. Hàm async throws dùng state holder

~~~swift
func awaitTicket(
    _ id: String,
    client: any LegacyTicketClient
) async throws -> Ticket {
    let bridge = TicketContinuationBridge()

    let ticket: Ticket = try await withTaskCancellationHandler(
        operation: {
            try await withCheckedThrowingContinuation {
                (continuation: CheckedContinuation<Ticket, Error>) in

                guard bridge.install(continuation) else {
                    return
                }

                do {
                    let handle = try client.fetchTicket(
                        id: id
                    ) { result in
                        bridge.finish(result)
                    }

                    bridge.installHandle(handle)
                } catch {
                    bridge.finish(.failure(error))
                }
            }
        },
        onCancel: {
            bridge.cancel()
        }
    )

    try Task.checkCancellation()
    return ticket
}
~~~

**Điều kiện:** Ticket, LegacyRequest, LegacyTicketClient đã khai báo ở phần 16. Compiler và deployment target phải hỗ trợ Swift Concurrency APIs; áp dụng import/availability theo project.

### 18.3. Tại sao bridge không bị resume hai lần?

| Lịch thứ tự | Cách xử lý |
|---|---|
| Cancel trước khi install continuation | install thấy cancelled, resume CancellationError; không khởi tạo request |
| Cancel sau install nhưng trước khi nhận handle | cancel đánh dấu terminal; installHandle sau đó hủy handle |
| Callback đồng bộ ngay trong fetchTicket | finish resume; installHandle không giữ handle sau terminal |
| Callback và cancel cùng lúc | NSLock cho một nhánh terminal thắng |
| Callback hai lần | finish lần sau bỏ qua |
| Đăng ký ném lỗi | catch gọi finish với failure |
| Cancel gọi callback đồng bộ | finished đã true trước khi gọi token.cancel; callback bỏ qua |
| Callback sau cancel | finished đã true, không resume trùng |

**@unchecked Sendable là một cam kết cần được kiểm toán**, không phải cách tắt kiểm tra compiler tùy tiện. Lock bảo vệ mutable fields trong Bridge; nó **không** chứng minh RequestHandle và SDK là thread-safe. Nếu API yêu cầu main queue/actor, phải thiết kế adapter thực thi đăng ký/cancel đúng executor.

### 18.4. Swift cancellation mang tính hợp tác

Nếu callback thắng lock trước onCancel, bridge có thể resume thành công; **Task.checkCancellation()** ngay sau await giúp caller phát hiện việc Task đã bị hủy trước khi dùng kết quả.

Kết quả đã được caller xử lý xong trước một cancellation đến muộn không thể bị đảo ngược. Ngược lại, Swift checked continuation **không tự có prompt cancellation guarantee giống Kotlin CancellableContinuation**; phải chủ động dùng handler/checkpoint và quản lý state.

### 18.5. SDK trả resource phải đóng

Nếu callback trả file descriptor, camera session hoặc stream thay vì Ticket bất biến, cần policy dọn tài nguyên nếu cancellation thắng nhưng callback vẫn phát resource. Bridge mẫu ở đây chỉ xử lý Ticket là giá trị đơn giản; với resource, phải xác định **ai sở hữu sau callback**, nơi close thích hợp, và cleanup khi caller không thể nhận.

## 19. Swift AsyncStream cho callback nhiều sự kiện

Giả sử SDK liên tục phát tiến độ tải ảnh:

~~~swift
import Foundation

protocol LegacyProgressClient: Sendable {
    func observeProgress(
        _ callback: @escaping @Sendable (Double) -> Void
    ) -> any LegacyRequest
}

func progressUpdates(
    from client: any LegacyProgressClient
) -> AsyncStream<Double> {
    AsyncStream(
        bufferingPolicy: .bufferingNewest(1)
    ) { continuation in

        let token = client.observeProgress { value in
            continuation.yield(value)
        }

        continuation.onTermination = { @Sendable _ in
            token.cancel()
        }
    }
}
~~~

Dùng bằng for await:

~~~swift
func observeProgress(
    from client: any LegacyProgressClient
) async {
    for await progress in progressUpdates(from: client) {
        // Chuyển dữ liệu về state owner trên actor phù hợp.
        print("Progress:", progress)
    }
}
~~~

**bufferingNewest(1)** chỉ giữ giá trị mới nhất nếu consumer chậm, hợp lý với progress/sensor state không cần phát lại từng bước. Với những sự kiện không được phép mất, không dùng chính sách bỏ qua giá trị trung gian.

Khi AsyncStream bị hủy/kết thúc theo contract, **onTermination** dọn token. Với SDK phát lỗi và terminal completion, cân nhắc **AsyncThrowingStream** và gọi finish(throwing:) hoặc finish() tương ứng.

**Tương tự callbackFlow của Kotlin:** phải biết một collector có tạo một subscription mới không, handle được dọn khi nào và có cần chia sẻ một nguồn tốn pin cho nhiều consumer không.

## 20. SwiftUI .task(id:) và vòng đời màn hình

Trong SwiftUI, modifier **.task(id:)** giúp tạo task theo View và ID liên quan. Khi ID thay đổi hoặc View rời khỏi hierarchy theo lifecycle tương ứng, task cũ nhận cancellation.

~~~swift
import SwiftUI

struct TicketDetailView: View {
    let id: String
    let client: any LegacyTicketClient

    @State private var ticket: Ticket?
    @State private var errorMessage: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let ticket {
                Text(ticket.title)
                    .font(.headline)
            } else if let errorMessage {
                Text(errorMessage)
            } else {
                ProgressView("Đang tải phiếu...")
            }
        }
        .task(id: id) {
            ticket = nil
            errorMessage = nil

            do {
                let value = try await awaitTicket(
                    id,
                    client: client
                )

                try Task.checkCancellation()
                ticket = value
            } catch is CancellationError {
                // Rời màn hình không phải lỗi mạng.
            } catch {
                if !Task.isCancelled {
                    errorMessage =
                        "Chưa tải được phiếu. Thử lại."
                }
            }
        }
    }
}
~~~

**Điều kiện:** project SwiftUI hỗ trợ concurrency và Ticket/awaitTicket đã được định nghĩa. UI state phải được cập nhật trong actor context hợp lệ theo phiên bản Swift/SwiftUI; các tác vụ UI cần tuân thủ main-actor isolation.

### Kết quả thực tế

- Chọn #42 rồi chuyển #43 → task #42 bị hủy; bridge gửi cancel tới SDK.
- Callback #42 đến muộn → không được dùng để ghi đè state của #43.
- Cancellation không tự biến thành banner “Không có mạng”.
- Lỗi thật được chuyển thành thông điệp có ích, không lộ stack trace.

Nếu tác vụ phải tồn tại sau khi màn hình đóng, đừng gắn nó duy nhất vào .task(id:); cần owner/repository/scheduler có lifecycle phù hợp.
## 21. Đối chiếu cancellation giữa Kotlin và Swift

| Khía cạnh | Kotlin coroutines | Swift Concurrency |
|---|---|---|
| One-shot bridge | suspendCancellableCoroutine | withCheckedThrowingContinuation |
| Nối cancel xuống SDK | invokeOnCancellation | withTaskCancellationHandler |
| Quan sát cancellation | Job.isActive, ensureActive | Task.isCancelled, Task.checkCancellation |
| Lỗi do hủy | CancellationException | CancellationError |
| Nhiều callback | callbackFlow, awaitClose | AsyncStream/AsyncThrowingStream, onTermination |
| Task owner thường gặp | CoroutineScope/Job, ViewModel | Task tree, SwiftUI .task, actor/model |
| Dừng collector khi màn hình không active | repeatOnLifecycle hoặc lifecycle-aware collection | .task lifecycle hoặc model/scene owner |
| Background work bền vững | WorkManager và Android APIs phù hợp | BGTaskScheduler/background URLSession theo tác vụ |
| Hủy request có hoàn tác server? | **Không tự bảo đảm** | **Không tự bảo đảm** |

**Khác biệt trọng tâm:** Kotlin CancellableContinuation hỗ trợ prompt cancellation theo ngữ nghĩa của coroutine dispatcher; Swift checked continuation không tự liên kết với Task cancellation. Khi bridge một SDK cũ, Swift cần tự thiết kế cancellation handler/state và kiểm tra cancellation ở các checkpoint hợp lý.

Đừng biến bảng này thành khẳng định các API tương đương tuyệt đối về scheduler, actor, exception hay resource cleanup. Đây là bản đồ **nguyên tắc**, không phải bản dịch cú pháp 1:1.

## 22. Hủy công việc của UI không đồng nghĩa hủy dữ liệu nghiệp vụ

Trong ứng dụng bảo trì, ít nhất hai loại công việc có yêu cầu sống còn khác nhau.

### 22.1. Đọc phiếu để hiển thị

Người dùng mở phiếu #42 rồi quay lại ngay:

- Chỉ cần dữ liệu cho màn hình hiện tại.
- Có thể hủy request khi người dùng rời màn hình hoặc chọn phiếu khác.
- Response cũ không có quyền ghi đè state của phiếu mới.
- Nếu mở lại, repository có thể trả cache hoặc tải lại theo chính sách.

### 22.2. Ghi bản nháp và đồng bộ offline

Người dùng bấm **Lưu trên thiết bị** rồi chuyển màn hình:

1. Validate và chốt phiên bản dữ liệu cần ghi.
2. Repository ghi bản nháp vào database/file local theo transaction.
3. Chỉ sau commit mới báo **Đã lưu trên thiết bị — chờ đồng bộ**.
4. Ghi một operation ID cùng payload/hàng đợi nếu cần đồng bộ sau.
5. Background worker/scheduler thử gửi khi điều kiện cho phép.
6. Khi server xác nhận đáng tin cậy mới chuyển **Đã đồng bộ**.

Nếu người dùng rời màn hình trong lúc local save đang ghi, app cần xác định hợp đồng: hoàn tất transaction độc lập với UI, hoặc có hành vi hủy và thông báo dữ liệu chưa lưu. Không âm thầm coi một thao tác đang chờ là thành công.

### Android

**WorkManager** phù hợp cho nhiều dạng công việc nền có điều kiện, có cơ chế lập lịch lại và trạng thái bền vững. Nó không có nghĩa chạy ngay tức thì hoặc không bị giới hạn bởi Android. Room/database là nguồn sự thật cho bản nháp và queue theo kiến trúc offline-first.

### iOS

**BGTaskScheduler** phù hợp một số công việc được hệ điều hành lựa chọn thời điểm; **background URLSession** hỗ trợ những hoạt động upload/download theo contract iOS. Swift Task.detached không trở thành công việc bền vững qua process death chỉ vì không gắn vào một View.

### Không được đồng nhất các nút Cancel

| Nút/ý định | Ý nghĩa đề xuất |
|---|---|
| **Đóng chi tiết** | Hủy request đọc không còn cần |
| **Hủy tải ảnh đang xem** | Dừng download nếu SDK hỗ trợ, dọn temp resource |
| **Hủy đồng bộ đang chờ** | Phải có policy dừng queue operation, đối soát server |
| **Hủy sửa phiếu** | Hủy thay đổi chưa commit, giữ phiên bản đã lưu |
| **Xóa phiếu đã lưu** | Giao dịch nghiệp vụ có quyền/confirmation, không chỉ Job.cancel |

Một API bridge tốt phải đi kèm **định nghĩa hành vi hủy của nghiệp vụ**, nếu không người dùng có thể mất dữ liệu vì một cancellation không được phân biệt.

## 23. Permission, camera, Bluetooth và callback nhiều sự kiện

Bridge cho SDK nền tảng phải tôn trọng các điều kiện riêng:

- **Camera:** thường có session, capture requests và tài nguyên cần close đúng thread; bỏ callback chưa đủ.
- **Location:** cần unregister location updates khi không còn observer hoặc quyền.
- **Bluetooth scan:** cần stop scan, không chỉ ngừng render kết quả.
- **Photo picker:** có quyền URI/tệp theo API; một resource nhận được sau cancel có thể cần cleanup.
- **Permission prompt:** không thể coi Task.cancel là đã thu hồi quyền mà hệ điều hành vừa cấp.

### Ví dụ race quyền truy cập

~~~text
T0: Người dùng chọn Chụp ảnh
T1: App mở yêu cầu quyền Camera
T2: Người dùng rời màn hình
T3: Coroutine/Task của màn hình bị hủy
T4: Permission callback trả về granted
~~~

Nếu callback tại T4 tự khởi động camera mà không kiểm tra owner/lifecycle, camera có thể mở ngoài ý định hiện tại.

**Cần phân biệt:** quyền được cấp cho ứng dụng, nhưng tính năng cụ thể không còn active. Bridge/state holder phải kiểm tra cancellation/owner trước khi bắt đầu thao tác tiếp.

### Thread policy không thể bỏ qua

Nếu SDK yêu cầu register/unregister trên main thread, không được hủy từ một cancellation handler chạy ở thread bất kỳ. Cần một lớp thích ứng chuyển lệnh cleanup đến đúng executor, vẫn bảo đảm cancellation được ghi nhớ và resource dọn khi handle xuất hiện.

## 24. Timeout, retry và idempotency

Một request bị hủy hoặc timeout ở client **có thể đã hoàn tất ở server**. Ví dụ:

~~~text
T0: Client gửi SaveTicket(operationId=op-42)
T1: Server commit thành công
T2: Response bị mất, client timeout
T3: Client tự động gửi request mới, khác operationId
T4: Server có thể tạo phiếu trùng
~~~

Để an toàn:

1. Định danh thao tác bằng **operation ID/idempotency key** khi backend hỗ trợ.
2. Retry **cùng operation ID** cho cùng hành động logic.
3. Khi chưa có xác nhận, dùng trạng thái **Chờ xác nhận/Không rõ kết quả**.
4. Có API đối soát nếu backend hỗ trợ.
5. Chỉ báo **Đã đồng bộ** khi nhận kết quả có căn cứ.
6. Dùng backoff và tôn trọng Retry-After khi phù hợp.
7. Không retry vô hạn cho lỗi quyền hoặc input không hợp lệ.
8. Không block main thread trong thời gian chờ retry.

**Thông điệp cho người dùng:**

> **Chưa xác nhận được kết quả đồng bộ.** Bản nháp đã lưu trên thiết bị vẫn còn; hệ thống sẽ đối soát hoặc thử lại an toàn khi có kết nối.

Câu cuối chỉ đúng nếu local repository đã commit dữ liệu và hệ thống thực sự có cơ chế đối soát/retry. Không hứa tính năng chưa được triển khai.

## 25. Kotlin: fake SDK kiểm thử cancellation có kiểm soát

Không dùng mạng thật và Thread.sleep ngẫu nhiên để thử các race khó. Một fake SDK nên cho phép điều khiển lúc callback chạy, lúc cancel xảy ra và lúc registration trả handle.

### 25.1. Fake đơn giản cho một request

~~~kotlin
class FakeLegacyTicketClient : LegacyTicketClient {
    lateinit var callback: (Result<Ticket>) -> Unit

    var cancelled = false
        private set

    override fun fetchTicket(
        id: String,
        callback: (Result<Ticket>) -> Unit
    ): RequestHandle {
        this.callback = callback

        return object : RequestHandle {
            override fun cancel() {
                cancelled = true
            }
        }
    }

    fun succeed(id: String) {
        callback(
            Result.success(
                Ticket(id, "Phiếu $id")
            )
        )
    }

    fun fail(error: Throwable) {
        callback(Result.failure(error))
    }
}
~~~

Fake này chỉ phục vụ **test một thread** để hiểu bridge. Khi test concurrent callbacks thực, fake phải có đồng bộ thread-safe thay vì sử dụng var thường như trên.

### 25.2. Test hủy request sau khi đăng ký

~~~kotlin
@Test
fun cancelCoroutineCancelsSdkHandle() = runTest {
    val fake = FakeLegacyTicketClient()

    val requestJob = async(
        start = CoroutineStart.UNDISPATCHED
    ) {
        fake.awaitTicket("42")
    }

    requestJob.cancelAndJoin()

    assertTrue(fake.cancelled)

    // Callback muộn không làm Job thành công.
    fake.succeed("42")
    assertTrue(requestJob.isCancelled)
}
~~~

**Yêu cầu:** JUnit hoặc framework test tương ứng, kotlinx.coroutines-test, imports runTest/CoroutineStart/async/cancelAndJoin và assertions. Đây là test cấu trúc cần chạy trong project có dependencies chính xác.

### 25.3. Test hủy trước khi nhận handle

Đây là trường hợp mà test happy path dễ bỏ sót:

~~~text
Thread A: bắt đầu client.awaitTicket
Thread A: fake.fetchTicket đăng ký callback rồi chờ barrier
Thread B: cancel Job
Thread A: barrier được thả, trả RequestHandle
Kỳ vọng: handle.cancel() được gọi ngay khi handle xuất hiện
~~~

Cần test fake dùng barrier/executor riêng để không deadlock. Không block coroutine-test dispatcher duy nhất bằng CountDownLatch mà lại chờ chính dispatcher đó thả barrier.

### 25.4. Test callback đồng bộ

Fake gọi callback ngay trong fetchTicket, rồi mới trả handle. Kỳ vọng bridge trả Ticket đúng, không cần request handle có sẵn trước mới xử lý callback.

### 25.5. Test callback trùng

Fake gọi success hai lần từ hai nguồn; kết quả đầu thắng, không có IllegalStateException do resume trùng. Đồng thời kiểm tra failure sau success hoặc success sau failure không được ghi đè terminal state.

## 26. Swift: test continuation và onTermination

Swift có thể dùng XCTest hoặc framework test khác. Controlled fake nên cung cấp:

- Lưu completion để gọi khi test muốn.
- Token ghi nhận số lần cancel.
- Khả năng callback đồng bộ ngay trong registration.
- Khả năng chặn trước khi trả token.
- Khả năng phát success/error trùng hoặc sau cancel.
- State thread-safe và Sendable phù hợp khi chạy race test.

Cấu trúc XCTest minh họa:

~~~swift
func testCancelledTaskCancelsLegacyToken() async {
    // ControlledFakeTicketClient là fake do test tự xây,
    // hỗ trợ awaitRegistration() và cancelCount.
    let fake = ControlledFakeTicketClient()

    let task = Task {
        try await awaitTicket("42", client: fake)
    }

    await fake.awaitRegistration()
    task.cancel()

    do {
        _ = try await task.value
        XCTFail("Expected CancellationError")
    } catch is CancellationError {
        // Task đã quan sát cancellation.
    } catch {
        XCTFail("Unexpected error: \(error)")
    }

    XCTAssertEqual(fake.cancelCount, 1)
}
~~~

Đây là **mảnh code có cú pháp XCTest**, không chạy độc lập cho tới khi có ControlledFakeTicketClient với đồng bộ đúng, import XCTest và thiết lập test target.

### Những assertions cần có

- Checked continuation không resume hai lần.
- Không bị treo vì continuation thiếu resume.
- cancel trước khi install continuation vẫn được giải quyết.
- cancel trước khi nhận handle vẫn hủy handle sau khi nó xuất hiện.
- callback sau hủy không sửa một màn hình khác.
- AsyncStream onTermination dọn token.
- Task của SwiftUI được hủy khi view/ID thay đổi theo lifecycle phù hợp.
- SDK cancel theo thread/executor contract.

## 27. Ma trận kiểm thử race, lifecycle và dữ liệu

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| CA-01 | Callback success một lần | await trả Ticket đúng |
| CA-02 | Callback failure | Caller nhận error thích hợp |
| CA-03 | SDK success hai lần | Không double resume |
| CA-04 | SDK success rồi failure | Outcome đầu tiên giữ nguyên |
| CA-05 | Registration ném exception | Caller nhận lỗi, không treo |
| CA-06 | Callback đồng bộ trước khi trả handle | Không crash, không bỏ sót |
| CA-07 | Cancel sau khi có handle | SDK cancel được gọi |
| CA-08 | Cancel trước khi có handle | Handle được hủy sau khi xuất hiện |
| CA-09 | Swift Task cancel trước khi continuation install | Nhận CancellationError, không tạo request mới |
| CA-10 | Cancel và callback cùng lúc | Chỉ một terminal outcome |
| CA-11 | Callback sau cancel | Không cập nhật UI |
| CA-12 | Kotlin resume rồi Job cancel trước dispatch | Tôn trọng prompt cancellation |
| CA-13 | Swift cancel gần lúc success | Checkpoint Task.checkCancellation phù hợp |
| CA-14 | SDK.cancel gọi callback ngay | Không deadlock/resume trùng |
| CA-15 | SDK chỉ cho cancel ở main executor | Wrapper tuân contract |
| CA-16 | Callback trả resource sau cancel | Resource được cleanup |
| CA-17 | callbackFlow collector cancel | awaitClose hủy listener |
| CA-18 | Hai collector Flow | Biết số subscription và sharing policy |
| CA-19 | Buffer đầy | Không làm mất dữ liệu quan trọng vô điều kiện |
| CA-20 | AsyncStream terminate | onTermination dọn token |
| CA-21 | Stream SDK phát error/completion | Channel/stream đóng chính xác |
| CA-22 | Android chọn #42 rồi #43 | Request #42 hủy; UI chỉ hiện #43 |
| CA-23 | SwiftUI .task(id:) đổi ID | Task cũ không ghi đè state |
| CA-24 | Fragment onDestroyView | Không giữ View/collector cũ |
| CA-25 | Work đã enqueue rồi người dùng rời screen | Durable operation vẫn được quản lý |
| CA-26 | Server commit nhưng client timeout | Retry không tạo trùng |
| CA-27 | Mất mạng sau local commit | Local saved, pending sync |
| CA-28 | Server chưa xác nhận | Không hiện Đã đồng bộ |
| CA-29 | Hủy upload đang có I/O | Cleanup đúng; trạng thái server được đối soát |
| CA-30 | Process bị kill rồi app khởi động lại | Durable queue được khôi phục theo policy |

**Không tự đánh dấu PASS khi chưa chạy.** Mỗi test race cần ghi thời điểm barrier, thread/executor, số lần callback/cancel, kết quả cuối và trạng thái resource. Chạy nhiều lịch thứ tự để tránh chỉ xác minh một happy path.

## 28. Debug và theo dõi lifecycle của request

Trace giả định khi user chuyển phiếu:

~~~text
requestId=req-42 event=REGISTER_STARTED owner=TicketDetail#42
requestId=req-42 event=CANCEL_REQUESTED reason=Open#43
requestId=req-42 event=HANDLE_INSTALLED_AFTER_CANCEL
requestId=req-42 event=SDK_CANCEL_DISPATCHED
requestId=req-42 event=CALLBACK_AFTER_CANCEL_IGNORED
requestId=req-43 event=RESULT_SUCCESS owner=TicketDetail#43
~~~

Không log token, ảnh khách hàng, ghi chú thật hoặc thông tin nhận dạng cá nhân chỉ để debug cancellation.

### Những chỉ số hữu ích

- Số request đang mở theo màn hình.
- Số lần cancel được yêu cầu và số lần SDK nhận cancel.
- Callback xuất hiện sau cancel.
- Subscription còn sống sau khi rời màn hình.
- Số request trùng cùng operation ID.
- Số kết quả bị loại vì ID/revision đã thay.
- Memory leak/resource leak khi chuyển màn hình.
- Thời gian kết thúc cleanup.

Cancellation rate cao không mặc định là bug: người dùng cuộn nhanh hoặc gõ tìm kiếm có thể hủy nhiều request hợp lệ. Điều cần đo là **đúng owner, dọn resource và không cập nhật sai UI**.

## 29. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ bọc bằng suspendCoroutine | Không hủy underlying SDK | suspendCancellableCoroutine + cleanup |
| Chỉ check isActive rồi resume | Race check-then-act | Atomic gate hoặc lock |
| Lưu handle bằng var không đồng bộ | Hủy trước handle bị bỏ sót | Nhớ cancelled, xử lý handle đến sau |
| Gọi SDK cancel trong lock | Có thể deadlock nếu callback đồng bộ | Gọi cancel ngoài lock |
| Coi callback luôn ở main thread | UI update sai executor | Đưa về state owner/actor |
| Nuốt CancellationException | Hủy bị coi như lỗi mạng | Xử lý riêng, rethrow khi thích hợp |
| Bỏ qua lỗi registration | Continuation có thể treo | Chuyển thành terminal failure |
| Resume checked continuation hai lần | Vi phạm contract runtime | State machine terminal một lần |
| Nghĩ checked continuation tự hủy request | SDK còn chạy sau Task.cancel | withTaskCancellationHandler |
| Không awaitClose/onTermination | Observer leak | Cleanup theo vòng đời stream |
| Conflate event không được mất | Mất dữ liệu nghiệp vụ | Buffer/backpressure hoặc durable queue |
| Mỗi subscriber tạo scan mới | Tăng pin và I/O | Sharing khi cần, scope phù hợp |
| Đặt buffer vô hạn | Memory tăng không kiểm soát | Bounded buffering và policy rõ |
| Để View task sở hữu sync lâu dài | Mất việc khi view bị hủy | Repository + background scheduler |
| Coi cancel client là rollback server | Kết quả nghiệp vụ sai | Operation ID, đối soát |
| Dùng Task.detached thay BG APIs | Không bền vững qua process death | BGTaskScheduler/background URLSession |
| Retry sau timeout với ID mới | Có thể tạo phiếu trùng | Idempotency key ổn định |
| Callback cũ cập nhật phiếu mới | UI sai dữ liệu | Cancellation + guard ID/revision |
| Callback giữ Activity sau onDestroy | Memory leak | Scope, unregister, không giữ View dài hạn |
| Test race bằng sleep ngẫu nhiên | Flaky và khó tái hiện | Barrier/scheduler có kiểm soát |
## 30. Bài thực hành: hủy request đọc, nhưng không làm mất phiếu đã lưu

**Tình huống giả định:** Ứng dụng bảo trì có một SDK cũ để đọc chi tiết phiếu từ mạng, một repository local để lưu bản nháp và một worker để đồng bộ. Người dùng thao tác trên điện thoại Android hoặc iPhone. Đây là dữ kiện học tập, không phải một hệ thống server đã được triển khai.

### Pha A — Đọc chi tiết phiếu qua callback

SDK đọc có hợp đồng:

~~~text
fetchTicket(id, callback) -> RequestHandle

- Callback cung cấp Result<Ticket>.
- Callback có thể tới trên background thread.
- Callback có thể chạy đồng bộ trong lúc đăng ký.
- RequestHandle.cancel() được phép gọi lặp và không ném lỗi.
- SDK có thể gọi callback ngay cả sau khi cancel.
- Hàm đăng ký có thể bị giữ trước khi trả handle.
~~~

Timeline:

| Thời điểm | Sự kiện |
|---|---|
| A0 | Người dùng mở phiếu **#42**, app bắt đầu request R42 |
| A1 | SDK đã đăng ký callback nhưng **chưa trả RequestHandle** |
| A2 | Người dùng quay lại danh sách; Job/Task của R42 nhận cancel |
| A3 | SDK trả handle H42 cho wrapper |
| A4 | SDK vẫn phát callback success chứa phiếu #42 |
| A5 | Người dùng mở phiếu **#43**, request R43 trả thành công |

**Mục tiêu:** không giữ request R42 vô ích, không crash, và không hiển thị phiếu #42 lên màn hình #43.

### Pha B — Lưu local và đồng bộ

Sau khi người dùng đã mở phiếu #43, họ sửa ghi chú rồi bấm **Lưu trên thiết bị**.

| Thời điểm | Sự kiện |
|---|---|
| B0 | Repository commit bản nháp local của #43 thành công |
| B1 | Hàng đợi có operation ID **op-43-v1** để đồng bộ |
| B2 | Người dùng rời màn hình |
| B3 | Worker gửi operation op-43-v1 |
| B4 | Server commit thành công nhưng response bị mất, client timeout |
| B5 | Worker thực hiện retry/đối soát an toàn với **cùng operation ID** |
| B6 | Backend xác nhận operation đã hoàn thành |

**Mục tiêu:** dù UI task bị hủy khi B2, dữ liệu đã lưu local vẫn còn và trạng thái server không bị suy diễn từ timeout.

### Yêu cầu thực hành

1. Viết lại contract API callback cũ và đề xuất chữ ký suspend cho Kotlin cùng async throws cho Swift.
2. Giải thích tại A2 vì sao một biến request handle nullable thiếu đồng bộ có thể bỏ sót cancellation.
3. Đối với A3, wrapper phải làm gì ngay khi nhận H42?
4. Đối với A4, continuation/state holder được phép làm gì và không được phép làm gì?
5. Nếu R42 callback success **hai lần đồng thời**, cần cơ chế nào để không resume trùng?
6. Nếu SDK gọi callback success **ngay trong fetchTicket trước khi trả H42**, bridge có hoạt động không? Mô tả logic cần có.
7. Với Swift, cho biết vai trò của NSLock, vớiTaskCancellationHandler (tên API đúng: **withTaskCancellationHandler**) và Task.checkCancellation.
8. Nếu SDK thay vì một kết quả lại phát tiến độ 0–100% nhiều lần, chọn callbackFlow/AsyncStream và nêu cách cleanup. Có được dùng conflation cho mọi loại event không?
9. Ở B0, UI phải hiển thị trạng thái gì? Ở B4, có được kết luận **Đã đồng bộ** hoặc **Chắc chắn thất bại** không?
10. Tại B5, vì sao phải giữ operation ID và tránh gửi tạo phiếu mới tùy ý?
11. Vẽ đường sở hữu tác vụ từ màn hình → Job/Task → SDK handle cho pha A, và repository → durable queue → scheduler → server cho pha B.
12. Viết ít nhất **tám test case** gồm cancel trước handle, callback đồng bộ, callback trùng, callback muộn, stream cleanup, process death, timeout và retry idempotent.

### Tự đối chiếu sau khi làm

<details>
<summary>Mở đáp án gợi ý khi đã hoàn thành</summary>

**1.** Kotlin dùng một hàm suspend trả Ticket/throw error; Swift dùng async throws trả Ticket. Wrapper phải nối cancellation với RequestHandle.cancel().

**2.** Tại A2, handle chưa được trả nên handle nullable đang null. Nếu cancellation handler chỉ gọi handle?.cancel(), nó sẽ bỏ qua H42. Phải ghi nhận đã cancel và kiểm tra lại khi handle xuất hiện.

**3.** Ở A3, hủy H42 ngay nếu state đã cancelled; không đợi callback. Gọi cancel ngoài lock và đúng executor của SDK.

**4.** Ở A4, callback đến sau cancel không được sửa UI #43 hay resume continuation lần nữa. Dữ liệu resource nếu có cần cleanup riêng.

**5.** Gate atomics hoặc lock với terminal state để chỉ callback đầu được resume.

**6.** Có, nếu bridge cài continuation trước khi gọi SDK và xử lý callback đồng bộ; khi H42 xuất hiện sau kết quả đã hoàn tất, không tiếp tục giữ handle vô nghĩa.

**7.** NSLock bảo vệ trạng thái terminal/handle/continuation; withTaskCancellationHandler nhận cancellation; Task.checkCancellation chủ động kiểm tra hủy trước khi dùng kết quả. Không gọi code ngoại lai khi giữ lock.

**8.** Dùng callbackFlow với awaitClose hoặc AsyncStream với onTermination. Có thể chỉ giữ progress mới nhất, nhưng không tùy ý làm mất các sự kiện phải xử lý đầy đủ.

**9.** Ở B0: **Đã lưu trên thiết bị — chờ đồng bộ**. Ở B4: **Chưa xác nhận được kết quả đồng bộ**, không tự kết luận server chưa ghi.

**10.** Giữ operation ID để backend có thể xử lý idempotently hoặc đối soát một giao dịch logic; ID mới có thể khiến tạo bản ghi trùng.

**11.** Pha A có lifecycle UI sở hữu Job/Task và SDK handle; pha B có repository/durable queue sở hữu công việc mà worker xử lý theo chính sách hệ điều hành, không phụ thuộc màn hình.

**12.** Có thể chọn CA-03, CA-06, CA-08, CA-10, CA-11, CA-17, CA-25, CA-26 và CA-30. Ghi kết quả thật, không tự đánh dấu PASS.

</details>

## 31. Checklist khi thiết kế callback bridge

### Contract và kết quả

- [ ] Biết API nguồn có callback một lần hay nhiều lần.
- [ ] Biết callback có thể chạy đồng bộ khi đăng ký hay không.
- [ ] Biết thread/executor mà SDK gọi callback và yêu cầu cho cancel.
- [ ] Đăng ký lỗi đồng bộ được chuyển thành outcome lỗi, không treo.
- [ ] Continuation chỉ resume **tối đa một lần**.
- [ ] Lỗi nghiệp vụ và cancellation được phân biệt.
- [ ] Kết quả cũ không ghi đè state của request/ID mới.

### Cancellation và cleanup

- [ ] Hủy Job/Task được nối xuống request handle thật.
- [ ] Hủy **trước khi handle được trả về** vẫn xử lý đúng.
- [ ] Callback có thể đến sau hủy mà không gây crash hoặc cập nhật sai.
- [ ] Không gọi SDK cancel dưới lock có thể làm deadlock.
- [ ] Nếu SDK cancel phải chạy đúng executor, wrapper tuân thủ.
- [ ] Nếu cancel có thể ném lỗi, cleanup xử lý và log phù hợp.
- [ ] Resource trả về sau cancellation không bị leak.
- [ ] Với stream, awaitClose/onTermination dọn đúng listener.
- [ ] Buffer/backpressure phù hợp, không làm mất event nghiệp vụ quan trọng.

### Vòng đời và kiến trúc

- [ ] Request đọc gắn owner UI đúng; không dùng GlobalScope không kiểm soát.
- [ ] ViewModel/SwiftUI .task không được thay thế durable queue.
- [ ] Fragment dùng View lifecycle owner khi thu thập dữ liệu cho View.
- [ ] Một source tốn pin không bị đăng ký nhiều lần ngoài ý muốn.
- [ ] Không đưa Activity/View hoặc secrets vào callback sống lâu.
- [ ] API native đã có async/suspend thì không bọc continuation thừa.
- [ ] Công việc nền chọn WorkManager/BG APIs theo đặc tính nền tảng.
- [ ] Lưu local chỉ được báo thành công sau repository commit.
- [ ] Đồng bộ server chỉ được xác nhận sau kết quả đáng tin cậy.
- [ ] Retry có operation ID/idempotency hoặc đối soát khi cần.

### Kiểm thử và vận hành

- [ ] Test callback đồng bộ trong registration.
- [ ] Test callback trùng và lỗi đăng ký.
- [ ] Test cancel trước/sau khi có handle.
- [ ] Test callback và cancel từ hai thread đồng thời.
- [ ] Test stream bị hủy và listener được dọn.
- [ ] Test chuyển #42 sang #43 khi #42 chưa hoàn thành.
- [ ] Test timeout và server commit nhưng response bị mất.
- [ ] Test process death với công việc bền vững.
- [ ] Không ghi token hoặc dữ liệu riêng tư trong log test.
- [ ] Ca chưa chạy được đánh dấu NOT RUN; không báo PASS theo suy đoán.

## 32. Tài liệu chính thức để tham khảo

Các API và chữ ký có thể thay đổi theo phiên bản Kotlin coroutines, AndroidX, Swift và SDK; cần đối chiếu với dependencies cụ thể của dự án.

### Kotlin và Android

- [Kotlinx.coroutines — suspendCancellableCoroutine](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/suspend-cancellable-coroutine.html): bridge one-shot, cancellation và prompt cancellation guarantee.
- [Kotlinx.coroutines — callbackFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/callback-flow.html): chuyển callback nhiều lần thành Flow.
- [Kotlinx.coroutines — awaitClose](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.channels/await-close.html): cleanup subscription.
- [Kotlinx.coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cooperative cancellation, finally và timeout.
- [Android Developers — Coroutines on Android](https://developer.android.com/kotlin/coroutines): lựa chọn coroutine scope và lifecycle.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UI state/ViewModel và event.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có điều kiện và cần bền vững.

### Swift và iOS

- [Apple Developer — withCheckedThrowingContinuation](https://developer.apple.com/documentation/swift/withcheckedthrowingcontinuation(isolation:function:_:)): checked continuation cho callback một lần.
- [Apple Developer — withTaskCancellationHandler](https://developer.apple.com/documentation/swift/withtaskcancellationhandler(operation:oncancel:isolation:)): xử lý cancellation của Task.
- [Apple Developer — Task](https://developer.apple.com/documentation/swift/task): kiểm tra trạng thái hủy và task ownership.
- [Apple Developer — AsyncStream](https://developer.apple.com/documentation/swift/asyncstream): nhiều giá trị bất đồng bộ.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): các công việc nền do hệ thống lên lịch.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): ưu tiên native async APIs và cơ chế background transfers khi phù hợp.

## 33. Kết luận

Chuyển callback thành API bất đồng bộ có thể hủy **không chỉ là đổi cách chờ kết quả**. Một bridge đúng phải bảo đảm:

1. Kết quả terminal được xử lý **một lần**.
2. Cancellation tới được **request/observer thực sự**, kể cả khi handle xuất hiện muộn.
3. Callback đến sau cancellation **không làm sai UI**, không resume trùng hoặc rò rỉ tài nguyên.
4. Tác vụ có **owner và lifecycle** rõ; stream có cleanup và buffering phù hợp.
5. Hủy ở client **không được đánh đồng với hoàn tác phía server**.
6. Công việc cần bền vững được đặt ở repository/durable queue và nền tảng background APIs, không phụ thuộc vào một màn hình đang mở.

Trên Android, **suspendCancellableCoroutine** và **callbackFlow/awaitClose** là các công cụ quan trọng để chuyển API callback cũ sang Kotlin coroutines. Trên iOS, **checked continuation**, **withTaskCancellationHandler** và **AsyncStream** phục vụ mục tiêu tương tự nhưng khác ở chi tiết cancellation/actor semantics. Cả hai nền tảng chỉ an toàn khi ta kiểm thử các lịch race, thực hiện cleanup đúng contract của SDK và trung thực về trạng thái dữ liệu đã lưu hoặc đồng bộ.

