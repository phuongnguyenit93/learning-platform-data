# Xử lý lỗi và thử lại mà không kết thúc luồng giao diện ngoài ý muốn

## 1. Bài toán trong ứng dụng Android

Giả sử ứng dụng học Android có màn hình **Tiến độ học tập**. Mỗi lần mở màn hình, ViewModel yêu cầu repository lấy tiến độ mới nhất từ dịch vụ mạng. Màn hình được viết bằng Jetpack Compose và thu thập trạng thái qua `StateFlow`. Khi kết nối chập chờn, request có thể thất bại; người học cần thấy dữ liệu cũ (nếu có), nhận thông báo phù hợp và bấm **Thử lại** mà không phải đóng rồi mở ứng dụng.

Một thiết kế dễ lỗi là đặt `flow { emit(repository.fetchProgress()) }` trực tiếp vào UI. Nếu repository ném exception, luồng thu thập có thể kết thúc bằng lỗi; giao diện không còn nhận các sự kiện tải mới. Một lỗi khác là bắt mọi exception, kể cả `CancellationException`, khiến thao tác hủy yêu cầu cũ bị nhầm thành lỗi mạng.

Bài này thuộc chương **Flow** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, trong bối cảnh phát triển Kotlin và Jetpack Compose, ViewModel/luồng dữ liệu, lưu Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và theo dõi hiệu năng. Trọng tâm là **xử lý lỗi có ranh giới rõ ràng, thử lại có giới hạn và giữ luồng UI tiếp tục lắng nghe sự kiện mới**.

**Kết quả học tập:** Sau bài học, bạn có thể:

1. Phân biệt lỗi từ **upstream**, **downstream** và việc hủy coroutine.
2. Dùng `catch` và `retryWhen` đúng thứ tự, với điều kiện thử lại có kiểm soát.
3. Biểu diễn `Loading / Content / Error` thay vì dùng giá trị dữ liệu giả để che lỗi.
4. Dùng `StateFlow` trong ViewModel và `flatMapLatest` để yêu cầu mới thay thế yêu cầu cũ.
5. Giải thích vì sao `catch` có thể hoàn tất một luồng con, nhưng **UI vẫn có thể nhận yêu cầu thử lại mới**.
6. Phân biệt tải dữ liệu cho UI với đồng bộ bền vững bằng Room và WorkManager; kiểm thử bằng thời gian ảo.

## 2. Mô hình tư duy: Flow, collector và lỗi

Kotlin `Flow<T>` mô tả một nguồn dữ liệu bất đồng bộ phát ra các giá trị kiểu `T`. Phần lớn Flow tạo từ `flow { ... }`, `map`, DAO Room hoặc nguồn mạng được **thu thập (collect)** khi có coroutine lắng nghe.

Một **cold Flow** như `flow { repository.fetchProgress() }` thông thường bắt đầu lại phần mã tạo dữ liệu mỗi lần có collector mới. Một **hot Flow** như `StateFlow` tồn tại độc lập với từng collector và cung cấp trạng thái hiện tại cho người đăng ký.

### Hướng truyền dữ liệu và exception

~~~mermaid
flowchart TD
    A["Repository / network / Room"] --> B["flow builder"]
    B --> C["map / transform"]
    C --> D["retryWhen"]
    D --> E["catch"]
    E --> F["stateIn / StateFlow"]
    F --> G["Compose collectAsStateWithLifecycle"]
    A -. "lỗi từ upstream" .-> D
    D -. "không retry được hoặc vượt giới hạn" .-> E
    E -. "phát UiState.Error" .-> F
    G -. "người dùng nhấn Thử lại" .-> H["Trigger tải mới ở ViewModel"]
    H --> B
~~~

Mô hình này tách **hai loại quyết định**:

- **Tải hiện tại thất bại:** retry tự động nếu điều kiện cho phép, sau đó chuyển lỗi còn lại thành `UiState.Error`.
- **Người dùng yêu cầu một lượt tải mới:** nguồn trigger khởi tạo **Flow tải mới**, kể cả sau khi lượt tải trước đã kết thúc vì phát lỗi.

**Điểm then chốt:** `catch { emit(Error) }` thường khiến **cold Flow của lượt tải đó hoàn tất bình thường sau khi phát Error**. Nó **không tự biến một lượt tải hữu hạn thành luồng sống mãi**. Muốn bấm thử lại trong cùng màn hình, phải thiết kế thêm **nguồn kích hoạt mới**, chẳng hạn một `MutableStateFlow` hoặc `SharedFlow` trong ViewModel.

### Lỗi có thể xuất hiện ở đâu?

| Nơi lỗi xuất hiện | Ví dụ | Phản ứng mong muốn |
| --- | --- | --- |
| Nguồn dữ liệu upstream | Mất mạng, timeout, truy vấn Room thất bại | Phân loại, retry nếu có khả năng hồi phục, sau đó phát trạng thái Error |
| Phép biến đổi upstream | Dữ liệu JSON không hợp lệ, ánh xạ sai cấu trúc | Báo lỗi hợp lý; không thử lại vô hạn nếu cùng dữ liệu luôn lỗi |
| Phần xử lý downstream | `collect { render(value) }` ném exception | Sửa lỗi collector; `catch` đặt **trước collect** không bắt lỗi phát sinh trong chính collector |
| Hủy coroutine | ViewModel bị clear, người dùng yêu cầu tải mới | Truyền tiếp cancellation, tránh hiện thông báo lỗi mạng giả |
| Nguồn phát giá trị rỗng hợp lệ | Danh sách bài học `emptyList()` | Trạng thái Content rỗng, không đánh đồng với lỗi |
| Công việc nền theo chính sách | Worker đợi ràng buộc mạng | Có thể là trạng thái chờ hợp lệ, không phải crash màn hình |

## 3. Điều gì xảy ra khi một Flow ném exception?

Xét ví dụ Kotlin:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import java.io.IOException

fun progressSource(): Flow<Int> = flow {
    emit(20)
    throw IOException("Network unavailable")
    // emit(30) sẽ không được thực thi.
}
~~~

Nếu gọi:

~~~kotlin
progressSource().collect { value ->
    println(value)
}
~~~

Collector nhận giá trị `20`, sau đó exception được truyền ra ngoài lời gọi `collect` (trừ khi có xử lý ở một lớp khác). Trong một coroutine không có cơ chế xử lý phù hợp, điều này có thể khiến công việc thu thập thất bại và gây hậu quả lên scope.

### Sử dụng `catch` để chuyển lỗi thành dữ liệu

~~~kotlin
progressSource()
    .catch { cause ->
        emit(-1)
    }
    .collect { value ->
        println(value)
    }
~~~

Kết quả ví dụ là **`20`, sau đó `-1`**, rồi Flow **kết thúc bình thường**. Nhưng `-1` là một quy ước không tốt trong ứng dụng thực tế: nó có thể bị hiểu nhầm thành dữ liệu tiến độ.

Thay vào đó, dùng kiểu trạng thái rõ ràng:

~~~kotlin
sealed interface LoadState<out T> {
    data object Loading : LoadState<Nothing>
    data class Content<T>(val data: T) : LoadState<T>
    data class Error(val message: String) : LoadState<Nothing>
}
~~~

`LoadState.Error("Không tải được tiến độ")` cho UI biết đó là **lỗi tải**, không phải một giá trị tiến độ thực.

### `catch` bắt phần nào?

Trong pipeline:

~~~kotlin
sourceFlow
    .map { transform(it) }
    .catch { error ->
        emit(fallbackValue)
    }
    .collect { value ->
        render(value)
    }
~~~

`catch` có thể bắt exception từ `sourceFlow` và `map` nằm **upstream**, nhưng **không bắt exception do `render(value)` trong collector**. Tương tự, nếu đặt `catch` trước một phép `map` có lỗi ở downstream, `catch` đó không bảo vệ `map` nằm sau nó.

Đây là cách giữ tính minh bạch của Flow: operator xử lý các lỗi của **phần nguồn đứng trước**, không bí mật nuốt lỗi của code tiêu thụ dữ liệu.

### Cancellation khác failure

Flow và coroutine dùng `CancellationException` để yêu cầu dừng hợp tác. Việc hủy có thể xảy ra khi người dùng chuyển màn hình, ViewModel bị clear hoặc `flatMapLatest` thay nguồn cũ bằng nguồn mới.

Khi chủ động xử lý exception, cần giữ tín hiệu này:

~~~kotlin
import kotlinx.coroutines.CancellationException

fun logOrDisplayError(cause: Throwable) {
    if (cause is CancellationException) throw cause
    // Chỉ ghi nhận và phân loại lỗi thật sự.
}
~~~

Thông thường `catch` và `retryWhen` đã được thiết kế tôn trọng cancellation của Flow. Dù vậy, kiểm tra và ném lại `CancellationException` là quy tắc hữu ích khi viết helper riêng hoặc bắt `Exception` ở repository, vì việc “nuốt” cancellation khiến công việc cũ có thể tiếp tục sau khi người dùng không còn cần nó.

## 4. Dùng `retryWhen` đúng cách

`retryWhen` nhận một `cause` và số lần đã thử lại `attempt` (bắt đầu từ **0**). Nếu trả về `true`, operator **thu thập lại upstream từ đầu**. Nếu trả về `false`, lỗi tiếp tục đi xuống downstream để `catch` hoặc collector xử lý.

Ví dụ có giới hạn **tối đa hai lần thử lại sau lần gọi đầu**:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.retryWhen

fun <T> Flow<T>.retryTransientNetwork(): Flow<T> =
    retryWhen { cause, attempt ->
        if (cause is CancellationException) throw cause

        if (cause is IOException && attempt < 2L) {
            delay(500L * (attempt + 1L))
            true
        } else {
            false
        }
    }
~~~

Phép tính thời gian:

| Lượt gọi | `attempt` khi xét lỗi | Chờ trước khi gọi lại | Kết quả |
| --- | ---: | ---: | --- |
| Gọi đầu tiên | 0 | 500 ms nếu IOException | Có thể thử lại lần 1 |
| Thử lại lần 1 | 1 | 1.000 ms nếu IOException | Có thể thử lại lần 2 |
| Thử lại lần 2 | 2 | Không, vì `attempt < 2` sai | Lỗi được chuyển xuống `catch` |

Tổng cộng **tối đa ba lần thực thi nguồn**. Các độ trễ là **chính sách minh họa**, không phải mức cố định cho mọi ứng dụng.

Trong sản phẩm thực tế, thường dùng **exponential backoff có giới hạn**, đôi khi thêm **jitter** để tránh nhiều thiết bị đồng loạt gọi lại. Không thử lại vô hạn với dữ liệu đầu vào luôn sai hoặc lỗi không thể phục hồi.

### Khi nào nên retry?

- **Có thể retry:** lỗi I/O tạm thời, kết nối mạng chập chờn, một số lỗi máy chủ như 503, hoặc 429 theo chính sách `Retry-After` nếu API cung cấp.
- **Không nên tự retry:** sai thông tin đăng nhập 401, thiếu quyền 403, dữ liệu yêu cầu không hợp lệ 400, ánh xạ JSON sai do bug lập trình, lỗi không thể phục hồi hoặc tác vụ đã bị hủy.
- **Cần cân nhắc đặc biệt:** gửi yêu cầu ghi dữ liệu. Một request đã tới server nhưng client không nhận phản hồi có thể bị gửi **lặp** khi retry. Chỉ retry mù các thao tác có tác dụng phụ khi đã có cơ chế idempotency hoặc khử trùng lặp thích hợp.

Lưu ý rằng một số client HTTP (như Retrofit) biểu diễn lỗi status bằng exception riêng, **không phải luôn là `IOException`**. Helper minh họa ở trên chỉ thử lại cho loại `IOException`. Nếu muốn retry HTTP 429/503, repository cần phân loại lỗi rõ và tuân theo chính sách API.

### `retryWhen` khác `retry`

`retry(predicate = ...)` phù hợp khi cần kiểm tra điều kiện retry đơn giản. `retryWhen` thuận tiện hơn khi cần `delay`, dùng biến `attempt` hoặc quyết định dựa trên thời gian và loại lỗi. Cả hai đều **khởi chạy lại upstream**, không tiếp tục ngay tại lệnh đã ném exception.

## 5. Thứ tự operator quyết định hành vi

Đây là pipeline khuyến nghị khi muốn **thử lại trước, sau đó chuyển lỗi thành UI state**:

~~~kotlin
sourceFlow
    .retryWhen { cause, attempt ->
        cause is IOException && attempt < 2L
    }
    .catch { cause ->
        emit(fallbackValue)
    }
    .collect { value ->
        render(value)
    }
~~~

Trong ví dụ cực ngắn trên, chưa có backoff để dễ đọc; trên thiết bị nên giới hạn tốc độ retry.

Nếu đảo thứ tự:

~~~kotlin
sourceFlow
    .catch { cause ->
        emit(fallbackValue)
    }
    .retryWhen { cause, attempt ->
        cause is IOException && attempt < 2L
    }
    .collect { value ->
        render(value)
    }
~~~

`catch` đã biến lỗi dự kiến của upstream thành một giá trị fallback và **hoàn tất bình thường**, nên `retryWhen` đứng sau sẽ **không thấy exception đó** để tự động retry. Thứ tự toán tử vì vậy phải phản ánh mục tiêu nghiệp vụ.

### `onStart`, `onCompletion` không thay `catch`

- `onStart { emit(Loading) }`: đưa trạng thái tải trước khi upstream phát giá trị; thích hợp với một lượt tải hữu hạn.
- `onEach { ... }`: chạy side effect khi có giá trị, không phải cơ chế thay thế đầy đủ cho khâu chuyển lỗi thành state.
- `onCompletion { cause -> ... }`: chạy khi Flow hoàn tất, kể cả kết thúc do lỗi hoặc cancellation; dùng để dọn dẹp/log, không nên xem là `finally` có quyền phát fallback bất kể mọi tình huống.
- `catch { emit(Error) }`: xử lý lỗi upstream còn lại bằng cách phát trạng thái lỗi.

Ví dụ:

~~~kotlin
flow<LoadState<Int>> {
    emit(LoadState.Content(repository.fetchCount()))
}
    .retryTransientNetwork()
    .onStart { emit(LoadState.Loading) }
    .catch { cause ->
        if (cause is CancellationException) throw cause
        emit(LoadState.Error("Không tải được số lượng bài học"))
    }
~~~

Với vị trí `onStart` như trên, trạng thái `Loading` được phát **một lần cho lượt thu thập của pipeline**, không nhất thiết lặp lại trước mỗi lần retry của nguồn. Nếu chuyển `onStart` vào bên trong vùng upstream của `retryWhen`, nó có thể được gọi lại khi retry.

## 6. Mã mẫu: màn hình tiến độ có lỗi và nút Thử lại

Chúng ta sẽ xây dựng một luồng ViewModel **có thể tải mới nhiều lần**, với kiểu kết quả minh bạch. Code minh họa giả sử dự án đã bật Kotlin coroutines, AndroidX Lifecycle ViewModel và Compose; repository được tạo/inject bởi ứng dụng.

### 6.1. Mô hình và repository

~~~kotlin
data class ProgressSummary(
    val completedLessons: Int,
    val totalLessons: Int
)

interface ProgressRepository {
    suspend fun fetchLatestProgress(): ProgressSummary
}
~~~

`fetchLatestProgress()` là một **suspend function cho một lượt tải**. Đây có thể là lời gọi API mạng. Khi dịch vụ bị gián đoạn, hàm có thể ném `IOException`; khi server từ chối yêu cầu, tầng mạng có thể ném loại exception khác.

Không đặt code mạng thật trực tiếp trong composable. Repository nên chịu trách nhiệm thực hiện yêu cầu, định nghĩa hợp đồng lỗi và lựa chọn dispatcher phù hợp với thư viện sử dụng.

### 6.2. Kiểu trạng thái UI

~~~kotlin
sealed interface ProgressUiState {
    data object Loading : ProgressUiState

    data class Content(
        val value: ProgressSummary
    ) : ProgressUiState

    data class Error(
        val message: String
    ) : ProgressUiState
}
~~~

`ProgressUiState.Error` mô tả **không tải được dữ liệu**, khác với `Content(ProgressSummary(0, 0))`, vốn có thể là dữ liệu hợp lệ tùy nghiệp vụ.

Ví dụ dùng `data object` của Kotlin hiện đại. Với compiler Kotlin cũ hơn không hỗ trợ, thay bằng `object Loading : ProgressUiState`.

### 6.3. Một lượt tải: retry hữu hạn, rồi chuyển lỗi thành state

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.retryWhen

fun loadProgressFlow(
    repository: ProgressRepository
): Flow<ProgressUiState> =
    flow<ProgressUiState> {
        emit(ProgressUiState.Loading)
        val progress = repository.fetchLatestProgress()
        emit(ProgressUiState.Content(progress))
    }
        .retryWhen { cause, attempt ->
            if (cause is CancellationException) throw cause

            if (cause is IOException && attempt < 2L) {
                delay(500L * (attempt + 1L))
                true
            } else {
                false
            }
        }
        .catch { cause ->
            if (cause is CancellationException) throw cause
            emit(
                ProgressUiState.Error(
                    message = "Chưa tải được tiến độ. Hãy thử lại."
                )
            )
        }
~~~

Diễn giải:

1. Mỗi lượt thu thập phát **Loading** rồi gọi repository.
2. Nếu gặp `IOException`, `retryWhen` có thể khởi chạy lại nguồn tối đa hai lần theo giới hạn.
3. Nếu hết lượt thử hoặc lỗi không thuộc nhóm được retry, `catch` phát **Error** để màn hình có thể thông báo rõ.
4. Nếu thành công, phát **Content**; lượt Flow một lần này hoàn tất sau khi phát nội dung.
5. Nếu coroutine bị hủy, tín hiệu hủy được truyền ra ngoài. ViewModel không coi một tải đã bị hủy là yêu cầu bị lỗi để hiển thị.

**Lưu ý về Loading khi retry:** ở đây `emit(Loading)` nằm trong `flow { ... }`, tức **upstream của `retryWhen`**, nên mỗi lần retry có thể phát lại Loading. Vì `StateFlow` không phát lại giá trị bằng nhau theo `equals`, UI có thể không quan sát mọi sự kiện Loading lặp. Nếu muốn hiển thị “Đang thử lại lần 2/3”, hãy tạo trạng thái chứa số lượt thử; không suy số lần retry từ số lần recomposition.

### 6.4. ViewModel giữ một luồng UI có thể nhận yêu cầu mới

Nếu chỉ dùng `loadProgressFlow(...).stateIn(...)`, Flow nguồn có thể kết thúc sau khi phát **Content** hoặc **Error** và không tự khởi chạy lại khi người dùng nhấn nút. Cần **trigger có thể phát nhiều lần**.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update

@OptIn(ExperimentalCoroutinesApi::class)
class ProgressViewModel(
    private val repository: ProgressRepository
) : ViewModel() {

    private val refreshVersion = MutableStateFlow(0L)

    val uiState: StateFlow<ProgressUiState> =
        refreshVersion
            .flatMapLatest {
                loadProgressFlow(repository)
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 5_000
                ),
                initialValue = ProgressUiState.Loading
            )

    fun retry() {
        refreshVersion.update { previous ->
            previous + 1L
        }
    }
}
~~~

**Giải thích ranh giới vòng đời:**

- `refreshVersion` là **StateFlow nóng** sống cùng ViewModel, khởi đầu bằng 0 nên có thể kích hoạt lượt tải đầu tiên khi có collector và chính sách `stateIn` bắt đầu thu thập.
- Mỗi lần nhấn **Thử lại**, `retry()` làm giá trị thay đổi; `flatMapLatest` **hủy Flow tải cũ** và thu thập Flow tải mới. Đây là lý do phải tôn trọng `CancellationException`.
- `loadProgressFlow` có thể hoàn tất sau khi phát Error, nhưng **Flow ngoài đang quan sát `refreshVersion` vẫn tồn tại**. Do đó lần bấm retry sau vẫn mở được lượt tải khác.
- `stateIn` tạo `StateFlow` nóng cung cấp **trạng thái mới nhất**, phù hợp để Compose quan sát. `SharingStarted.WhileSubscribed(5_000)` có thể dừng thu thập upstream sau khi không còn subscriber trong khoảng thời gian cấu hình; khi lại có subscriber, upstream có thể khởi chạy lại. Không mặc định cho rằng request mạng tiếp tục vĩnh viễn ở nền.
- Vì `flatMapLatest` hiện được đánh dấu experimental ở một số phiên bản thư viện, `@OptIn(ExperimentalCoroutinesApi::class)` giúp ví dụ rõ ràng về yêu cầu phiên bản API.

Đây là **mô hình tải lại khi người dùng yêu cầu**, không phải công việc đồng bộ cần sống qua process death. Nếu cần tiếp tục gửi tiến độ khi app đóng, dùng cơ chế lưu bền vững và WorkManager ở phần sau.

### 6.5. Compose chỉ hiển thị state và gửi sự kiện

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ProgressScreen(vm: ProgressViewModel) {
    val state by vm.uiState.collectAsStateWithLifecycle()

    Column {
        when (val value = state) {
            ProgressUiState.Loading -> {
                Text("Đang tải tiến độ...")
            }

            is ProgressUiState.Content -> {
                val progress = value.value
                Text(
                    "Đã hoàn thành " +
                        progress.completedLessons +
                        "/" +
                        progress.totalLessons +
                        " bài học"
                )

                Button(onClick = vm::retry) {
                    Text("Làm mới")
                }
            }

            is ProgressUiState.Error -> {
                Text(value.message)
                Button(onClick = vm::retry) {
                    Text("Thử lại")
                }
            }
        }
    }
}
~~~

`collectAsStateWithLifecycle()` thu thập theo trạng thái lifecycle phù hợp của màn hình Android. Nó **không tự biến lỗi mạng thành UI state**: trách nhiệm đó nằm trong `loadProgressFlow`. Composable nhận `StateFlow` và hiển thị các trạng thái đã được quyết định trong ViewModel.

**Không gọi `vm.retry()` ngay trong thân composable** để “tự tải khi vẽ”: Compose có thể recomposition nhiều lần và gây các request lặp ngoài ý muốn. Khởi tạo luồng trong ViewModel như ví dụ hoặc dùng `LaunchedEffect` với key thích hợp nếu thật sự cần effect gắn với UI.

## 7. Phân tích trường hợp lỗi rồi người dùng thử lại

Giả sử mạng bị mất khi mở màn hình, sau đó người dùng bật mạng và bấm **Thử lại**. Với giới hạn hai lần retry tự động:

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel StateFlow
    participant Repo as Repository
    UI->>VM: collectAsStateWithLifecycle
    VM->>Repo: fetchLatestProgress (lần đầu)
    Repo-->>VM: IOException
    Note over VM: retryWhen chờ rồi thử lại tối đa 2 lần
    VM->>Repo: fetchLatestProgress (lần 2)
    Repo-->>VM: IOException
    VM->>Repo: fetchLatestProgress (lần 3)
    Repo-->>VM: IOException
    VM-->>UI: ProgressUiState.Error
    UI->>VM: retry() khi người dùng nhấn
    VM->>Repo: fetchLatestProgress (lượt tải mới)
    Repo-->>VM: ProgressSummary(3,5)
    VM-->>UI: ProgressUiState.Content(3/5)
~~~

Các điều kiện trong ví dụ:

- Lỗi chỉ đến từ lời gọi mạng; code không phát exception từ phần render UI.
- `IOException` được phép retry; lỗi khác có thể đi thẳng tới `catch`.
- Màn hình vẫn được tạo và `StateFlow` vẫn còn trong ViewModel khi người dùng nhấn nút.
- Việc chờ retry tự động có thể cộng thêm độ trễ. Vì vậy cần tránh thời gian chờ quá dài gây cảm giác màn hình “đứng”.

### Nếu người dùng nhấn thử lại khi request cũ còn chạy?

`flatMapLatest` **yêu cầu hủy upstream cũ** rồi chuyển sang lượt tải mới. Với suspend API hợp tác hủy (ví dụ nhiều HTTP client hỗ trợ cancellation), request cũ sẽ dừng. Nếu repository dùng một API blocking không hợp tác hủy, nó có thể còn tiêu thụ tài nguyên và làm chậm việc chuyển sang request mới; cần xử lý việc blocking ở tầng repository bằng công cụ phù hợp.

Mục tiêu của UI là **giá trị từ lượt tải mới nhất** được chọn để hiển thị. Tuy nhiên, để đảm bảo không có tác dụng phụ ngoài ý muốn, repository cũng phải tuân thủ cancellation, nhất là với lời gọi ghi dữ liệu.

### Sau `Error`, Flow nào “kết thúc”?

Phân biệt hai tầng:

- **Flow con của một lượt `loadProgressFlow`:** phát Error rồi hoàn tất.
- **Flow ngoài `refreshVersion.flatMapLatest { ... }`:** vẫn lắng nghe trigger của ViewModel. Khi `refreshVersion` thay đổi, nó tạo Flow con mới.
- **`uiState` từ `stateIn`:** giữ giá trị gần nhất cho UI và tiếp tục nhận update theo chính sách sharing.

Vì vậy, “không kết thúc luồng giao diện ngoài ý muốn” nghĩa là **không làm chết đường nhận trạng thái và sự kiện thử lại**; không có nghĩa một Flow dùng cho một HTTP request bắt buộc tồn tại mãi mãi.

## 8. Các bẫy thường gặp với `catch`, `retryWhen` và `stateIn`

| Cách làm dễ sai | Vì sao sai hoặc thiếu? | Cách sửa |
| --- | --- | --- |
| `source.catch { emit(Error) }.retryWhen { ... }` | Error đã chuyển thành giá trị, retry không còn nhìn thấy exception | Đặt `retryWhen` trước `catch` cho cùng upstream |
| `catch` nằm trước `map` dễ ném exception | `catch` không bắt lỗi ở downstream | Chuyển phép biến đổi vào phía upstream của `catch` |
| `catch` nằm trước `collect { render(...) }` và kỳ vọng bắt lỗi render | Exception do collector phát ra nằm downstream | Xử lý lỗi render ở đúng nơi hoặc sửa logic collector |
| `catch { emit(Error) }` rồi kỳ vọng HTTP tự được gọi lại khi mạng có | Cold Flow thường hoàn tất sau khi emit fallback | Thêm trigger mới, retry chính sách, hoặc cơ chế theo dõi kết nối rõ ràng |
| `retryWhen { _, _ -> true }` | Có thể retry vô hạn, tốn pin/mạng và spam server | Giới hạn số lần, backoff, phân loại lỗi |
| Dùng `catch (Exception)` ở helper rồi nuốt CancellationException | Yêu cầu bị hủy trông như lỗi mạng và có thể tiếp tục sai vòng đời | Ném lại cancellation trước khi map các lỗi khác |
| `catch` chuyển lỗi thành `emptyList()` hoặc 0 | Không phân biệt dữ liệu hợp lệ và thất bại | Dùng `LoadState.Error` hoặc kiểu result rõ ràng |
| Chỉ `stateIn` cho một Flow hữu hạn và nghĩ nút retry tự khởi động nguồn | `StateFlow` lưu trạng thái, không tự sinh trigger nghiệp vụ | Kết hợp trigger `StateFlow/SharedFlow` và `flatMapLatest` |
| Gọi repository từ thân composable | Có thể lặp request theo recomposition | Đưa vòng đời tải vào ViewModel |
| Dùng `GlobalScope.launch` để giữ luồng chạy | Mất cấu trúc vòng đời, khó hủy và xử lý lỗi | Dùng `viewModelScope` hoặc scope có chủ sở hữu phù hợp |
| Thử lại mọi HTTP status, mọi lần ghi dữ liệu | Có thể tăng tải, ghi trùng hoặc che lỗi quyền | Chính sách lỗi theo loại, idempotency và giới hạn |
| `onCompletion { emit(Error) }` cho mọi nguyên nhân | Có thể gộp hoàn tất bình thường và cancellation thành lỗi; phát khi hủy không hợp lệ | Dùng `catch` cho upstream error, `onCompletion` để quan sát/dọn phù hợp |

### Một lỗi khó thấy: `catch` không sửa được collector đã lỗi

~~~kotlin
flowOf(1, 2, 3)
    .catch { cause ->
        println("Không bắt được lỗi từ collector đứng sau")
    }
    .collect { value ->
        if (value == 2) {
            error("Lỗi do collector")
        }
    }
~~~

Exception ở `collect` vẫn được ném ra caller. Bạn không nên thêm `catch` khắp nơi để che lỗi code; phải sửa nguyên nhân và đặt ranh giới lỗi đúng tầng.

### Lỗi trong `onCompletion` và phép biến đổi sau `catch`

Tương tự, nếu một operator downstream sau `catch` ném exception, `catch` phía trước không bảo vệ nó. Hãy đọc pipeline **từ trái sang phải**, đánh dấu vị trí từng phép biến đổi và vùng được operator bắt lỗi bao phủ.

## 9. Flow dài hạn từ Room và ứng dụng offline

Flow của Room khác một request HTTP duy nhất. DAO có thể cung cấp **Flow dài hạn**: phát dữ liệu hiện tại và phát giá trị mới khi bảng liên quan bị thay đổi.

Ví dụ DAO:

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

data class LessonProgressRow(
    val lessonId: Long,
    val completed: Boolean
)

@Dao
interface ProgressDao {
    @Query("SELECT lessonId, completed FROM lesson_progress")
    fun observeProgressRows(): Flow<List<LessonProgressRow>>
}
~~~

**Lưu ý:** đoạn DAO trên minh họa kiểu dữ liệu trả về. Khi tích hợp thật, hãy bảo đảm bảng `lesson_progress` đã được định nghĩa bởi entity/schema Room phù hợp, tên cột hợp lệ và quá trình migration được xử lý nếu schema thay đổi.

Giả sử repository lấy Room làm **nguồn dữ liệu hiển thị**, còn API mạng cập nhật Room khi đồng bộ:

~~~mermaid
flowchart LR
    A["Room Flow: tiến độ đã lưu"] --> B["Repository"]
    B --> C["ViewModel StateFlow"]
    C --> D["Compose UI"]
    E["API mạng"] --> F["Đồng bộ / ghi vào Room"]
    F --> A
    G["WorkManager khi có mạng"] --> F
~~~

Cách tiếp cận này cho phép app **hiển thị dữ liệu đã lưu ngay cả khi offline**. Lỗi mạng nên được thể hiện qua một **trạng thái đồng bộ riêng** (ví dụ `SyncStatus.Offline` hoặc `SyncStatus.Failed`), thay vì làm kết thúc luồng dữ liệu Room đang có ích.

### Nếu Room Flow tự ném exception?

Với một Flow liên tục như Room:

~~~kotlin
dao.observeProgressRows()
    .catch { cause ->
        emit(emptyList())
    }
~~~

Sau khi phát `emptyList()` để thay cho lỗi, **Flow nguồn đó thường đã kết thúc**. Nó không mặc nhiên tiếp tục lắng nghe thay đổi database. Cách này còn làm người học hiểu nhầm “không có tiến độ nào” với “không đọc được DB”.

Thay thế bằng một thiết kế có kiểm soát:

1. Xác định lỗi DB có thể phục hồi hay không; không retry vô hạn một schema sai hoặc migration thiếu.
2. Phát **trạng thái lỗi** rõ ràng thay vì dữ liệu giả.
3. Nếu thực sự cần tái kết nối/lắng nghe lại, tạo **cơ chế restart nguồn có điều kiện** hoặc policy retry có giới hạn.
4. Giữ một **trạng thái mới nhất đáng tin cậy** riêng nếu cần hiển thị cached/stale data, có nhãn cho người dùng.
5. Để Room làm nơi lưu bền vững; với tác vụ mạng cần tiếp tục khi app rời foreground, dùng WorkManager.

### WorkManager không thay cho nút Thử lại của màn hình

`retryWhen` phù hợp với một lượt tải trong coroutine hiện hành. **WorkManager** dùng cho công việc cần tồn tại bền vững, trì hoãn được, chẳng hạn gửi hàng đợi tiến độ offline khi có mạng.

Khi Worker trả `Result.retry()`, WorkManager dùng chính sách backoff của **work request**; đó không phải operator `retryWhen` của Kotlin Flow. Hai cơ chế hoạt động ở hai cấp khác nhau. Với thao tác ghi server, cần xử lý **idempotency** để retry không tạo bản ghi trùng.

## 10. Chính sách lỗi và trải nghiệm UI

Đừng biến mọi exception thành cùng một câu “Đã xảy ra lỗi”. Với ứng dụng học tập, có thể phân loại:

| Loại lỗi | Chính sách retry | Gợi ý UX |
| --- | --- | --- |
| Mạng tạm mất, lỗi I/O | Thử lại có giới hạn; có thể cho người dùng bấm thử lại sau | “Không có kết nối. Đang hiển thị dữ liệu đã lưu.” |
| HTTP 503 / 429 | Retry theo chính sách API; dùng backoff và Retry-After nếu có | “Máy chủ đang bận. Hãy thử lại sau.” |
| HTTP 401 / 403 | Không retry cùng yêu cầu với token/quyền sai | Hướng tới đăng nhập lại hoặc thông báo thiếu quyền |
| HTTP 400 / dữ liệu yêu cầu sai | Không retry tự động | Yêu cầu sửa dữ liệu hoặc xử lý bug |
| Không tìm thấy bài học | Tùy hợp đồng API; có thể là kết quả nghiệp vụ hợp lệ (404) | Trạng thái “Bài học không tồn tại” |
| DB migration lỗi | Không retry liên tục | Báo cáo lỗi kỹ thuật và sửa schema/migration |
| Coroutine bị hủy | Không hiển thị Error cho cancellation | Giữ UI theo hành động mới nhất |
| Danh sách bài học rỗng hợp lệ | Không retry chỉ vì rỗng | Hiển thị Empty state |
| API timeout kéo dài | Retry giới hạn và có nút hủy/thử lại | Không khóa UI vô thời hạn |

Trong UI, lỗi nên là **dữ liệu trạng thái**. Không cần gắn một lỗi network vào crash toàn màn hình nếu màn hình vẫn có dữ liệu hữu ích. Nhưng những lỗi nghiêm trọng như thiếu quyền hoặc hỏng dữ liệu có thể yêu cầu thay đổi trạng thái ở cấp tính năng/tài khoản.

### Có giữ dữ liệu cũ khi refresh lỗi không?

Ví dụ ViewModel đơn giản ở phần 6 sẽ phát `Loading` rồi `Error`, nên không giữ `Content` cũ trên màn hình khi tải lại. Điều đó đúng cho bài toán minh họa tối giản, nhưng với UI thực tế, người học thường muốn giữ nội dung đã xem.

Bạn có thể mở rộng state:

~~~kotlin
data class ProgressScreenState(
    val lastKnown: ProgressSummary? = null,
    val isRefreshing: Boolean = false,
    val errorMessage: String? = null
)
~~~

Khi refresh:

- Đặt `isRefreshing = true`, **không xóa `lastKnown`**.
- Khi thành công, cập nhật `lastKnown`, xóa lỗi, dừng refreshing.
- Khi lỗi, giữ `lastKnown`, đặt `errorMessage` thích hợp và dừng refreshing.
- Nếu `lastKnown` đến từ cache Room, có thể hiển thị thời điểm đồng bộ cuối hoặc nhãn “Dữ liệu đã lưu”.

Để cập nhật từ nhiều nguồn đồng thời, có thể dùng `MutableStateFlow.update { old -> old.copy(...) }` nhằm tránh ghi đè state không liên quan. Không ghi nguyên cả state về mặc định sau mỗi request nếu dữ liệu đã có vẫn hữu ích.

## 11. Kiểm thử `retryWhen` và đường hồi phục

Để kiểm tra thực sự **retry có giới hạn**, có thể dùng `kotlinx-coroutines-test` với `runTest`. Thời gian `delay` trong test được mô phỏng bằng **thời gian ảo**, giúp test nhanh và có tính xác định khi các coroutine dùng scheduler của test.

Giả sử module có JUnit 4, `kotlinx-coroutines-core` và `kotlinx-coroutines-test`:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.retryWhen
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class RetryWhenTest {

    @Test
    fun retriesTwiceThenSucceeds() = runTest {
        var calls = 0

        val emitted = flow {
            calls++
            if (calls < 3) {
                throw IOException("Temporary network failure")
            }
            emit("done")
        }
            .retryWhen { cause, attempt ->
                if (cause is IOException && attempt < 2L) {
                    delay(100L)
                    true
                } else {
                    false
                }
            }
            .toList()

        assertEquals(listOf("done"), emitted)
        assertEquals(3, calls)
        assertEquals(200L, testScheduler.currentTime)
    }
}
~~~

Phân tích:

- Gọi đầu thất bại; `attempt = 0` cho phép thử lại lần 1.
- Gọi lần 2 thất bại; `attempt = 1` cho phép thử lại lần 2.
- Gọi lần 3 trả `"done"`; tổng số lần gọi là **3**.
- Hai lần `delay(100)` tạo tổng **200 ms thời gian ảo**. Đây **không phải** phép đo tốc độ mạng thực.

### Test chuyển lỗi thành UI state sau khi hết retry

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.retryWhen
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class ErrorHandlingTest {
    @Test
    fun emitsErrorAfterRetryLimit() = runTest {
        var calls = 0

        val states = flow<ProgressUiState> {
            calls++
            throw IOException("Offline")
        }
            .retryWhen { cause, attempt ->
                cause is IOException && attempt < 2L
            }
            .catch {
                emit(ProgressUiState.Error("Không tải được tiến độ"))
            }
            .toList()

        assertEquals(3, calls)
        assertEquals(1, states.size)
        assertEquals(
            ProgressUiState.Error("Không tải được tiến độ"),
            states.single()
        )
    }
}
~~~

Đoạn thứ hai không dùng delay để tập trung vào số lần gọi. Test thực tế nên xác nhận cả **cancellation** và khả năng nhận **lượt tải mới**: sau khi Flow con phát Error, thay đổi refresh trigger và chứng minh `StateFlow` nhận được Content của yêu cầu mới.

### Những ca kiểm thử cần có

| Ca | Kỳ vọng |
| --- | --- |
| Request thành công lần đầu | Một lượt gọi repository, UI phát Content |
| IOException tạm thời rồi thành công | Retry đúng số lần và có Content cuối |
| IOException liên tục vượt giới hạn | UI phát Error, không tiếp tục gọi vô hạn |
| HTTP 401/403 hoặc lỗi không retry được | Không lặp request tự động |
| Người dùng bấm Thử lại sau Error | Flow ngoài vẫn nhận trigger, gọi lại repository |
| Người dùng bấm Thử lại khi request cũ chưa xong | Yêu cầu cũ được hủy theo cơ chế `flatMapLatest`; UI nhận kết quả hợp lệ của lượt mới |
| ViewModel bị clear | Các tác vụ liên quan bị hủy, không cập nhật state lỗi giả |
| Room có dữ liệu cũ khi offline | UI hiển thị cached data với trạng thái đồng bộ riêng |
| Collector UI gặp lỗi logic | Lỗi được kiểm soát ở code tiêu thụ, không bị hiểu nhầm thành lỗi mạng upstream |

**Lưu ý về kiểm thử ViewModel:** `viewModelScope` dùng Main dispatcher, nên local unit test phải thay thế Main dispatcher bằng test dispatcher theo setup/teardown phù hợp. Với `SharingStarted.WhileSubscribed`, cần có collector chủ động trong test để bắt đầu upstream; chỉ đọc `uiState.value` khi chưa có subscriber có thể chưa khởi động yêu cầu. Các chi tiết test này cần được tính đến khi kiểm tra hành vi thực tế của mẫu ở mục 6.

## 12. Bài tập tự thực hành

### Đề bài

Ứng dụng có ba tình huống độc lập:

**Tình huống A — Tải danh sách bài học**

- Lượt đầu ném `IOException`.
- Lượt thứ hai trả danh sách gồm **4 bài**.
- Giới hạn **tối đa 2 lần retry sau lần đầu**.
- Hiển thị danh sách nếu tải thành công; không trả về `emptyList()` chỉ vì một lỗi trước đó.

**Tình huống B — Lỗi kéo dài rồi nhấn thử lại**

- Lượt đầu của một thao tác tải tiến độ luôn ném `IOException` đủ để hết số retry.
- UI cần phát trạng thái **Error** với nút **Thử lại**.
- Sau khi người dùng nhấn nút, repository trả `ProgressSummary(completedLessons = 3, totalLessons = 5)`.
- Không được tạo lại Activity chỉ để chạy lần tải mới.

**Tình huống C — Hủy yêu cầu cũ**

- Người dùng nhấn **Làm mới**.
- Trước khi request hoàn tất, người dùng nhấn **Làm mới** lần nữa.
- Request cũ bị hủy hợp tác; không được hiện Error do cancellation.
- UI cuối cùng hiển thị kết quả của yêu cầu mới.

Hãy trả lời:

1. Với A, liệu `retryWhen` có cần được đặt trước `catch` không? Vì sao?
2. Nếu A thành công ở lượt thứ hai, repository được gọi mấy lần và có phát Error không?
3. Với B, thành phần nào giữ **trigger** để màn hình tiếp tục nhận lần tải mới sau khi Flow con hoàn tất?
4. Với B, có nên để toàn bộ Flow nguồn ném exception thoát ra khỏi `stateIn` không?
5. Với C, `flatMapLatest` thực hiện nhiệm vụ gì?
6. Vì sao `CancellationException` không được ánh xạ thành thông báo “Mất kết nối”?
7. Nếu có dữ liệu tiến độ đã lưu trong Room, nên dùng `emptyList()` hoặc 0% làm fallback cho lỗi mạng không?
8. Một tác vụ đồng bộ tiến độ cần tiếp tục khi người dùng rời app nên dùng `retryWhen` trong màn hình hay cơ chế khác?

### Tự đối chiếu

1. **Có** cho pipeline minh họa. `retryWhen` cần quan sát exception của upstream trước khi `catch` chuyển nó thành trạng thái Error.
2. **Hai lần**: lượt đầu thất bại, lượt retry đầu tiên thành công. Không phát Error vì lỗi đã được phục hồi.
3. **ViewModel** giữ `MutableStateFlow` hoặc một nguồn trigger khác; `flatMapLatest` tạo Flow con mới khi trigger thay đổi.
4. **Không nên** cho các lỗi nghiệp vụ dự kiến thoát không xử lý. Tầng tải cần chuyển lỗi thành trạng thái UI có thể hiển thị, trong khi việc hủy vẫn phải được truyền tiếp.
5. **Hủy thu thập nguồn cũ và chuyển sang nguồn mới nhất**. Repository phải hợp tác cancellation để tránh công việc cũ kéo dài không cần thiết.
6. Vì cancellation là **quyết định hủy**, không phải chứng cứ mạng thất bại. Hiển thị nó như lỗi sẽ đánh lừa người dùng.
7. **Không.** Tách dữ liệu cache với trạng thái đồng bộ; hiển thị dữ liệu cũ và nhãn phù hợp, không giả lập giá trị hợp lệ.
8. **WorkManager** cho đồng bộ bền vững, có ràng buộc mạng và chính sách retry; Room giữ dữ liệu đã lưu. `retryWhen` dùng cho Flow đang chạy trong coroutine hiện hành.

## 13. Tổng kết và nguồn đọc thêm

Hãy ghi nhớ luồng xử lý:

~~~text
Màn hình cần dữ liệu
    -> ViewModel phát trigger
    -> flatMapLatest tạo Flow tải
    -> retryWhen thử lại lỗi tạm thời, có giới hạn
    -> catch phát UiState.Error nếu vẫn thất bại
    -> StateFlow giữ trạng thái cho Compose
    -> người dùng có thể nhấn Thử lại để phát trigger mới

Hủy yêu cầu cũ -> CancellationException -> truyền tiếp, không báo lỗi giả
~~~

Ba nguyên tắc quan trọng:

1. **Đặt ranh giới lỗi đúng:** `retryWhen` và `catch` chỉ bảo vệ upstream theo thứ tự pipeline, không bắt lỗi collector downstream.
2. **Để trạng thái UI là dữ liệu:** `Loading`, `Content` và `Error` cần rõ nghĩa; không dùng dữ liệu giả làm fallback vô điều kiện.
3. **Giữ khả năng yêu cầu mới:** một Flow tải hữu hạn có thể hoàn tất, nhưng Flow quan sát trigger và `StateFlow` của ViewModel vẫn cho phép người dùng thử lại khi phù hợp.

Kết hợp với kiến trúc Android: Compose dùng `collectAsStateWithLifecycle()` để nhận state, Room có thể làm nguồn dữ liệu bền vững khi offline, WorkManager đảm nhận đồng bộ lâu dài. Không đồng nhất Flow dùng cho mạng một lần với công việc nền bền vững cần được hệ thống điều phối.

Tài liệu chính thức để đọc thêm:

1. [Kotlin — Flow](https://kotlinlang.org/docs/flow.html): khái niệm Flow, cancellation, `catch`, xử lý lỗi và các phép biến đổi.
2. [Kotlin — Flow operators](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/): `catch`, `retryWhen`, `flatMapLatest` và `stateIn`.
3. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): trạng thái nóng và vòng đời.
4. [Android Developers — Kotlin Flow on Android](https://developer.android.com/kotlin/flow): cách kết nối Flow với Android.
5. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): thu thập Flow theo lifecycle và mô hình state trong Compose.
6. [Kotlin — Testing coroutines](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest` và test scheduler.
7. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): công việc nền có ràng buộc và retry.

*Ghi chú thực hành:* Những ví dụ trên là các phần mã sư phạm, yêu cầu dependency coroutine, Lifecycle ViewModel, Lifecycle Compose và Compose Material tương ứng trong dự án Android. Khi tích hợp HTTP client, Room hoặc WorkManager thật, cần điều chỉnh phân loại lỗi, cơ chế hủy, retry, logging và kiểm thử theo hợp đồng thư viện và môi trường triển khai.
