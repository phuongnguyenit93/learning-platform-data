# Hủy tác vụ hợp tác và giữ nguyên CancellationException

> **Chương:** Coroutine  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — ứng dụng Android bằng Kotlin và Jetpack Compose, ViewModel và luồng dữ liệu, Room, đồng bộ offline với WorkManager, kiểm thử và phát hành.

Giả sử người dùng mở màn hình tìm kiếm, nhập từ khóa “Kotlin”, rồi ngay lập tức sửa thành “Compose”. Truy vấn cũ cần dừng để không lãng phí tài nguyên hoặc ghi đè kết quả mới. Khi người dùng rời màn hình, công việc gắn với màn hình cũng cần được kết thúc an toàn. Trong Kotlin coroutines, các thao tác này dựa trên **hủy hợp tác** (*cooperative cancellation*).

Điểm dễ mắc lỗi là thấy `CancellationException` trong `catch (e: Exception)` rồi coi nó như lỗi mạng thông thường, trả về dữ liệu mặc định, ghi log mức Error hoặc thử lại. Cách đó có thể khiến mã tiếp tục chạy trong một coroutine đã hủy, tạo trạng thái UI sai và làm chậm quá trình kết thúc tác vụ. Nguyên tắc của bài: **tác vụ phải quan sát yêu cầu hủy; nếu bắt được `CancellationException`, hãy truyền lại nó**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích trạng thái của `Job` và lý do `cancel()` không “giết” ngay mã Kotlin đang thực thi.
2. Nhận biết điểm hủy trong hàm `suspend`, dùng `isActive`, `ensureActive()` hoặc `yield()` cho công việc CPU không có điểm treo.
3. Viết `try/catch/finally` đúng để không nuốt `CancellationException`, kể cả khi dùng `runCatching`.
4. Đặt tác vụ trong phạm vi phù hợp của ViewModel/Compose và tránh công việc cũ cập nhật UI.
5. Phân biệt hủy theo vòng đời với lỗi I/O, timeout, dừng Worker và dọn dẹp tài nguyên.
6. Kiểm tra một tác vụ có thực sự kết thúc theo yêu cầu hủy hay không.

## 1. Hủy là một giao thức hợp tác

Một coroutine được gắn với `Job`. Khi gọi `job.cancel()`, chương trình **yêu cầu hủy**, khiến `Job` chuyển sang trạng thái đang hủy và các điểm kiểm tra phù hợp có thể ném `CancellationException`. Nó không cưỡng bức dừng CPU, không bảo đảm hủy được một lệnh I/O chặn không hợp tác, cũng không thay thế việc đóng các tài nguyên do ứng dụng tạo ra.

Ví dụ đơn giản, có thể chạy trong một chương trình Kotlin đã khai báo `kotlinx-coroutines-core`:

```kotlin
import kotlinx.coroutines.*

fun main() = runBlocking {
    val job = launch {
        try {
            repeat(10) { index ->
                delay(200)
                println("Đã xử lý bước $index")
            }
        } finally {
            println("Dọn dẹp trước khi kết thúc")
        }
    }

    delay(350)
    job.cancelAndJoin()
    println("Đã chờ tác vụ kết thúc; isCancelled = ${job.isCancelled}")
}
```

`delay(200)` là điểm treo có khả năng quan sát hủy. Khi coroutine đang chờ `delay()`, yêu cầu hủy khiến nó thoát qua `finally`. `cancelAndJoin()` vừa yêu cầu hủy vừa **chờ coroutine kết thúc**; `cancel()` đơn lẻ chỉ gửi tín hiệu, không chờ quá trình dọn dẹp hoàn tất. Số bước được in trước khi hủy có thể phụ thuộc lịch thực thi, vì vậy đừng dựa vào số lần in chính xác để chứng minh logic đúng.

| Tín hiệu/thao tác | Ý nghĩa |
| --- | --- |
| `job.cancel()` | Yêu cầu hủy `Job`. |
| `job.isActive` | Kiểm tra công việc còn trong trạng thái hoạt động hay không. |
| `ensureActive()` | Kiểm tra ngay, ném `CancellationException` nếu đã hủy. |
| `yield()` | Nhường lượt thực thi và tạo điểm kiểm tra hủy. |
| `job.join()` | Chờ Job kết thúc; **không tự gửi yêu cầu hủy**. |
| `job.cancelAndJoin()` | Yêu cầu hủy rồi chờ hoàn tất. |
| `finally` | Thực thi khi thoát khỏi khối `try`, kể cả khi hủy; phù hợp để dọn dẹp. |

**Structured concurrency** giúp công việc có chủ sở hữu: coroutine con chịu sự quản lý của scope/Job cha. Thông thường, hủy scope cha sẽ hủy các coroutine con. Hủy một coroutine con theo yêu cầu **không phải lỗi của scope cha** và không tự động hủy cha. Ngược lại, ngoại lệ không phải hủy thoát khỏi coroutine con có thể làm hủy cha và các coroutine anh em, tùy cấu trúc scope, `SupervisorJob` và cách xử lý lỗi. Vì vậy không thể dùng `CancellationException` như một ngoại lệ lỗi thông thường.

## 2. Hủy hợp tác ở đâu?

Hầu hết API treo trong `kotlinx.coroutines`, chẳng hạn `delay()`, `await()`, `withContext()` khi chuyển dispatcher, các thao tác channel và nhiều nguồn Flow, có khả năng nhận biết yêu cầu hủy. Nếu chương trình đang treo tại một điểm như vậy, việc hủy thường nhanh chóng ném `CancellationException` và chuyển sang dọn dẹp.

Tuy nhiên, mã chạy CPU liên tục có thể không gọi hàm treo nào:

```kotlin
// Sai về khả năng đáp ứng hủy nếu danh sách rất lớn:
suspend fun countMatches(items: List<String>): Int =
    withContext(Dispatchers.Default) {
        var count = 0
        for (item in items) {
            if (item.contains("android", ignoreCase = true)) count++
        }
        count
    }
```

`withContext(Dispatchers.Default)` chuyển công việc sang dispatcher phù hợp với CPU, **nhưng không tự chèn điểm kiểm tra hủy vào mọi vòng lặp**. Khi xử lý quá nhiều phần tử, coroutine có thể tiếp tục chiếm CPU dù scope đã bị hủy.

Cách sửa:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext

suspend fun countMatches(items: List<String>): Int =
    withContext(Dispatchers.Default) {
        var count = 0
        for ((index, item) in items.withIndex()) {
            if (index % 128 == 0) ensureActive()
            if (item.contains("android", ignoreCase = true)) count++
        }
        ensureActive()
        count
    }
```

`ensureActive()` ném ngoại lệ hủy khi scope không còn hoạt động, nhờ đó mã thoát khỏi vòng lặp. Với công việc rất nhỏ, không cần kiểm tra từng phần tử; nhịp kiểm tra tùy chi phí một lần xử lý và độ trễ hủy chấp nhận được. Nếu cần cả nhường CPU cho coroutine khác, cân nhắc `yield()` theo nhịp phù hợp. Có thể dùng `while (isActive)` cho vòng lặp có điều kiện dừng, nhưng `ensureActive()` thường rõ ý hơn khi muốn giữ cơ chế ném ngoại lệ hủy.

Không thay `delay()` bằng `Thread.sleep()` bên trong coroutine rồi mong `cancel()` cắt ngay một cuộc gọi ngủ hoặc I/O chặn. Với API blocking không hỗ trợ hủy, phải dùng cơ chế hủy/đóng riêng của thư viện hoặc `runInterruptible` khi phù hợp; ngay cả khi đó, hiệu quả còn tùy API blocking có đáp ứng thread interruption hay không.

## 3. Vì sao phải giữ nguyên CancellationException?

`CancellationException` là tín hiệu điều khiển của coroutine. Nó thường xuất hiện khi:

- Một `Job` hoặc scope bị hủy rõ ràng.
- Người dùng rời màn hình và vòng đời khiến scope bị hủy.
- `collectLatest`/`mapLatest` hủy xử lý kết quả cũ khi có giá trị mới.
- Một tác vụ vượt giới hạn thời gian của `withTimeout()` (ngoại lệ `TimeoutCancellationException`).

Ví dụ **sai**:

```kotlin
suspend fun loadItems(repository: ItemRepository): List<Item> {
    return try {
        repository.fetchItems()
    } catch (e: Exception) {
        // Sai: bắt luôn CancellationException và biến nó thành kết quả bình thường.
        emptyList()
    }
}
```

Trên JVM, `CancellationException` là một dạng `Exception`. Khối `catch (e: Exception)` vì vậy có thể nuốt tín hiệu hủy. Coroutine đã bị hủy vẫn là coroutine đã hủy, nhưng mã này biến một lần thoát do hủy thành giá trị “danh sách rỗng”; các thao tác thuần CPU hoặc cập nhật trạng thái sau đó có thể chạy sai, còn lần treo tiếp theo có thể lại ném ngoại lệ hủy.

**Cách đúng — ưu tiên bắt hủy rồi ném lại:**

```kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

suspend fun loadItems(repository: ItemRepository): List<Item> {
    return try {
        repository.fetchItems()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (e: IOException) {
        // Đây là lỗi đọc dữ liệu/mạng có thể được biểu diễn cho UI.
        emptyList()
    }
}
```

`ItemRepository` và `Item` trong hai đoạn trên là các kiểu minh họa do dự án định nghĩa; khi sử dụng cần thay bằng repository/model thật. Khi làm sản phẩm, trả `emptyList()` cho lỗi I/O có thể gây nhầm “không có dữ liệu”; tốt hơn là có kiểu trạng thái phân biệt thành công, rỗng thật và lỗi.

Nếu cần bắt rộng, luôn đặt `catch (e: CancellationException) { throw e }` **trước** `catch (e: Exception)`. Đừng log hủy vòng đời theo mức Error như một crash; có thể dùng log Debug có chủ đích khi tìm hiểu vòng đời.

### Hủy, lỗi và timeout không giống nhau

| Sự kiện | Xử lý đúng |
| --- | --- |
| Hủy theo vòng đời hoặc yêu cầu người dùng | Tôn trọng hủy, dọn dẹp và để `CancellationException` truyền tiếp. |
| Lỗi mạng tạm thời như `IOException` | Hiển thị lỗi, thử lại theo chính sách phù hợp hoặc trả kết quả lỗi có cấu trúc. |
| Lỗi lập trình như `IndexOutOfBoundsException` | Sửa nguyên nhân, không che bằng danh sách rỗng. |
| Timeout do chính một thao tác đặt ra | Có thể dùng `withTimeoutOrNull` để diễn đạt kết quả hết hạn của **thao tác đó**, nhưng hủy từ bên ngoài vẫn phải truyền tiếp. |
| Lỗi khác thoát khỏi coroutine con | Xem phạm vi ảnh hưởng với parent/sibling, `supervisorScope` hoặc `SupervisorJob`; không đánh đồng với hủy thông thường. |

## 4. Những API dễ vô tình “nuốt” hủy

### 4.1. `runCatching` bắt cả CancellationException

Kotlin `runCatching { ... }` bắt `Throwable` và đóng gói thành `Result.failure`, nên có thể bắt cả `CancellationException`:

```kotlin
// Không an toàn nếu fetchItems() có thể bị hủy:
suspend fun load(repository: ItemRepository): Result<List<Item>> =
    runCatching { repository.fetchItems() }
```

Nếu cần biểu diễn lỗi bằng `Result` mà vẫn tôn trọng hủy:

```kotlin
import kotlinx.coroutines.CancellationException

suspend fun <T> runCatchingCancellable(
    block: suspend () -> T
): Result<T> =
    try {
        Result.success(block())
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (e: Exception) {
        Result.failure(e)
    }
```

Hàm trên cố ý chỉ chuyển các `Exception` **khác hủy** thành `Result.failure`. Trong ứng dụng thực, nên thu hẹp loại lỗi dự kiến (ví dụ `IOException`) thay vì bắt rộng toàn bộ `Exception`, nhằm tránh che lỗi lập trình.

Lưu ý: `Result` không tự lưu thông tin về việc `Job` đã hủy. Không nên tạo một kết quả “Success” hay “Failure” chung cho luồng bị hủy rồi giả vờ tác vụ vẫn tiếp tục bình thường.

### 4.2. `Flow.catch` và xử lý riêng ở nơi collect

Toán tử `catch { ... }` của Kotlin Flow được thiết kế để xử lý ngoại lệ phát sinh **ở upstream** và không bắt ngoại lệ dùng để hủy luồng theo cách thông thường. Nó cũng không bắt ngoại lệ xảy ra trong các toán tử **downstream** được đặt sau `catch`. Ví dụ:

```kotlin
repository.observeItems()  // Flow<List<Item>> từ Room
    .catch { e ->
        // Xử lý lỗi đọc dữ liệu ở upstream (không chuyển hủy thành dữ liệu rỗng).
        emit(emptyList())
    }
    .collect { items ->
        render(items)
    }
```

Đoạn này giả sử `observeItems()` và `render()` là hàm của dự án, chỉ để minh họa vị trí `catch`. Trong UI thực tế, nên phát một trạng thái lỗi riêng thay vì `emptyList()`. Nếu bao toàn bộ `collect` bằng `try/catch`, **vẫn phải truyền tiếp `CancellationException`**.

Khi dùng `collectLatest` hoặc `flatMapLatest`, việc hủy xử lý giá trị trước đó là hành vi có chủ đích; không biến hủy đó thành thông báo lỗi mạng. Nếu mã bên trong không hợp tác hủy (chẳng hạn vòng lặp CPU không có checkpoint), việc chuyển sang kết quả mới có thể bị chậm.

## 5. Ví dụ Android: ViewModel chỉ hiển thị kết quả tìm kiếm mới nhất

Giả sử màn hình Compose có ô tìm kiếm. Mỗi lần từ khóa thay đổi, hủy truy vấn trước rồi thực hiện truy vấn mới trong `viewModelScope`. Scope này tự bị hủy khi ViewModel được clear, nhưng **mã bên trong vẫn phải hợp tác hủy**.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

interface SearchRepository {
    suspend fun search(query: String): List<String>
}

sealed interface SearchUiState {
    data object Idle : SearchUiState
    data object Loading : SearchUiState
    data class Success(val items: List<String>) : SearchUiState
    data class Error(val message: String) : SearchUiState
}

class SearchViewModel(
    private val repository: SearchRepository
) : ViewModel() {
    private var searchJob: Job? = null
    private val _uiState = MutableStateFlow<SearchUiState>(SearchUiState.Idle)
    val uiState = _uiState.asStateFlow()

    fun search(query: String) {
        searchJob?.cancel() // Không chờ; yêu cầu truy vấn cũ dừng.
        searchJob = viewModelScope.launch {
            _uiState.value = SearchUiState.Loading
            try {
                val items = repository.search(query)
                ensureActive() // Phòng trường hợp repository trả về sau khi Job đã hủy.
                _uiState.value = SearchUiState.Success(items)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (e: IOException) {
                _uiState.value = SearchUiState.Error("Không tải được dữ liệu")
            }
        }
    }
}
```

Để tích hợp, màn hình Compose quan sát `uiState` bằng API lifecycle-aware, ví dụ `collectAsStateWithLifecycle()`, rồi gọi `viewModel.search(query)` khi xử lý sự kiện người dùng. Thực tế có thể debounce từ khóa bằng Flow để giảm số request, nhưng debounce **không thay thế việc hủy** truy vấn cũ.

Điểm cần đọc kỹ:

1. `searchJob?.cancel()` **không chờ** truy vấn cũ hoàn tất; hệ thống có thể còn đang dọn dẹp nó khi coroutine mới bắt đầu.
2. `repository.search(query)` nên dùng API suspend/hủy được; nếu nó gọi API blocking không hợp tác, việc hủy có thể không dừng ngay.
3. `ensureActive()` trước khi cập nhật UI giúp ngăn kết quả từ Job cũ không hợp lệ được phát sau khi cancellation đã được gửi.
4. `CancellationException` được ném lại, nên UI không hiển thị “lỗi mạng” chỉ vì người dùng đổi từ khóa hoặc rời màn hình.
5. `IOException` là một lỗi có thể xử lý; cách hiển thị phụ thuộc yêu cầu sản phẩm.

Không tùy tiện đặt `finally { _uiState.value = Idle }` cho mọi Job: phần `finally` của truy vấn cũ có thể chạy **sau** khi truy vấn mới đã đặt trạng thái Loading và ghi đè trạng thái mới. Nếu phải dọn dẹp UI, xác định chính xác Job nào đang sở hữu trạng thái trước khi thay đổi nó.

### Compose tự hủy tác vụ khi key thay đổi

Trong Compose, `LaunchedEffect(key)` tạo coroutine gắn với composition. Khi key đổi, coroutine trước bị hủy và hiệu ứng mới bắt đầu; khi composable ra khỏi composition, hiệu ứng cũng bị hủy.

```kotlin
@Composable
fun SearchEffect(
    query: String,
    onQueryChanged: suspend (String) -> Unit
) {
    LaunchedEffect(query) {
        onQueryChanged(query)
    }
}
```

Ví dụ trên minh họa hành vi vòng đời của `LaunchedEffect`; trong dự án thực tế, nên đặt logic đọc dữ liệu vào ViewModel/repository và cân nhắc tránh gọi đồng thời cả `LaunchedEffect` lẫn cơ chế tự hủy Job trong ViewModel khi không cần. Không được “chữa” việc hiệu ứng bị hủy bằng `GlobalScope.launch` vì sẽ làm tác vụ mất chủ sở hữu vòng đời.

## 6. Dọn dẹp trong finally: khi nào dùng NonCancellable?

Dọn dẹp tài nguyên như đóng file, khóa, socket hoặc kết thúc phiên làm việc phải được xem xét khi công việc bị hủy. Khối `finally` vẫn được thực thi trong quá trình unwind:

```kotlin
val input = openInputStream()
try {
    process(input)
} finally {
    input.close() // Ví dụ đóng đồng bộ, không gọi suspend.
}
```

Đây là mã minh họa với `openInputStream()` và `process()` do ứng dụng định nghĩa. Nếu thao tác dọn dẹp là **hàm suspend** cần tiếp tục treo sau khi Job đã bị hủy, điểm treo đó có thể ném `CancellationException` ngay. Chỉ bao **đoạn dọn dẹp ngắn, thật sự cần thiết** trong `withContext(NonCancellable)`:

```kotlin
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext

suspend fun performSync(session: SyncSession) {
    try {
        session.uploadPendingChanges()
    } finally {
        withContext(NonCancellable) {
            session.closeSuspending() // Cần cho phép hoàn tất bước đóng phiên.
        }
    }
}
```

`SyncSession` là interface minh họa của repository; không phải API có sẵn của Android. `NonCancellable` không phải cách chống hủy cho toàn bộ tác vụ. Nó khiến đoạn được bao **không phản hồi tín hiệu hủy của Job ngoài**, vì vậy nếu dọn dẹp bị treo vô hạn, coroutine có thể kết thúc rất chậm. Giới hạn thời gian cleanup khi cần, ví dụ dùng `withTimeout` **bên trong** phạm vi `NonCancellable`; chú ý timeout hoặc lỗi cleanup có thể che ngoại lệ gốc nếu không được xử lý cẩn thận.

Đừng sử dụng:

```kotlin
// Không nên bao trọn tác vụ dài hạn:
withContext(NonCancellable) {
    uploadAllFiles()
}
```

để “tránh bị hủy giữa chừng”. Nếu tác vụ cần tiếp tục khi UI rời màn hình, hãy chọn chủ sở hữu phù hợp, chẳng hạn WorkManager cho công việc bền vững, cùng khả năng checkpoint và resume; tránh giải quyết bằng cách vô hiệu hóa cơ chế hủy.

## 7. Timeout và hủy bên ngoài

`withTimeout(timeoutMillis) { ... }` hủy **khối công việc được giới hạn thời gian** và ném `TimeoutCancellationException` khi quá hạn. Ngoại lệ này là một dạng `CancellationException`. Nếu timeout là một kết quả nghiệp vụ dự kiến, `withTimeoutOrNull` giúp mô tả nó rõ ràng:

```kotlin
import kotlinx.coroutines.withTimeoutOrNull

suspend fun fetchPreview(repository: SearchRepository): List<String>? =
    withTimeoutOrNull(2_000) {
        repository.search("compose")
    }
```

`null` ở đây biểu thị **deadline của khối** đã hết. Nếu coroutine cha bị hủy từ bên ngoài (chẳng hạn ViewModel bị clear), yêu cầu hủy bên ngoài vẫn truyền tiếp; không nên chuyển mọi `CancellationException` nhận được thành `null` hoặc `Result.retry`.

Khi xử lý timeout ở tầng nghiệp vụ, phải phân biệt timeout **do thao tác hiện tại đặt ra** với timeout/hủy từ một scope ngoài. Không bắt rộng `CancellationException` quanh cả tầng repository chỉ để coi mọi lần hủy là “quá thời gian”.

## 8. Room, Flow và WorkManager trong ứng dụng Android

**Room và Flow:** DAO `suspend`/`Flow` thường được dùng trong scope của ViewModel. Khi UI ngừng thu thập, collection có thể bị hủy; giữ nguyên tín hiệu hủy để Room hoặc coroutine bên dưới dừng theo cơ chế hỗ trợ. Đừng bắt mọi `Exception` trong repository rồi trả danh sách rỗng, vì sẽ làm nhầm dữ liệu rỗng thật, lỗi truy vấn và yêu cầu hủy. Với thao tác ghi dữ liệu, cần xác định ranh giới transaction: hủy một coroutine không tự chứng minh các thay đổi đã commit hay rollback nếu mã đang dùng API blocking hoặc thư viện riêng.

**WorkManager:** `CoroutineWorker` thích hợp với tác vụ nền cần được quản lý ngoài vòng đời màn hình, ví dụ đồng bộ dữ liệu đang chờ. WorkManager có thể dừng Worker do người dùng hủy, constraints không còn thỏa, thay thế unique work hoặc quyết định của hệ thống. Worker phải kết thúc hợp tác và dọn dẹp tài nguyên.

Ví dụ phần thân Worker, giả sử repository được cung cấp qua `WorkerFactory`/dependency injection:

```kotlin
import androidx.work.CoroutineWorker
import java.io.IOException
import kotlinx.coroutines.CancellationException

// Đoạn minh họa thuộc một CoroutineWorker có syncRepository được inject.
override suspend fun doWork(): Result =
    try {
        syncRepository.uploadPendingChanges()
        Result.success()
    } catch (cancelled: CancellationException) {
        // Worker đã bị hủy/dừng: để cơ chế quản lý công việc nhận tín hiệu.
        throw cancelled
    } catch (e: IOException) {
        // Lỗi I/O tạm thời có thể thử lại theo chính sách phù hợp.
        Result.retry()
    }
```

Đây là phần thân phương thức, **không phải lớp Worker hoàn chỉnh**; cần các import `Result`, constructor `CoroutineWorker` và cấu hình inject trong ứng dụng thực tế. `Result.retry()` chỉ dành cho thất bại có khả năng hồi phục, **không dùng cho một yêu cầu hủy**. WorkManager có thể bỏ qua kết quả từ Worker đã bị dừng; cơ chế reschedule phụ thuộc lý do dừng và trạng thái work. Kiểm tra `isStopped` nếu có vòng lặp blocking hoặc công việc dài, đồng thời bảo đảm các hàm suspend bên trong hỗ trợ hủy.

## 9. Kiểm tra và gỡ lỗi hủy tác vụ

Đừng kiểm tra bằng cách chỉ nhìn giao diện đã biến mất; nên quan sát cả **Job**, việc dọn dẹp và số lượng công việc thật sự hoàn tất.

Quy trình ngắn cho tình huống tìm kiếm:

1. Mở màn hình, nhập “Kotlin”, tạo một request cố ý trả kết quả chậm.
2. Trước khi request cũ xong, nhập “Compose”. Ghi nhận Job cũ nhận hủy và request mới bắt đầu.
3. Xác nhận kết quả cuối hiển thị chỉ thuộc từ khóa mới, không bị kết quả cũ ghi đè.
4. Rời màn hình hoặc clear ViewModel; kiểm tra tác vụ liên quan không tiếp tục xử lý tùy ý.
5. Làm request mới gặp `IOException` để xác minh UI hiển thị lỗi thật, không nhầm với hủy.
6. Với vòng lặp CPU, tạo danh sách đủ lớn, gửi `cancel()` và xác nhận nó dừng ở checkpoint thay vì chạy hết.

Một bài kiểm tra thuần Kotlin dùng `kotlinx-coroutines-test`:

```kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertTrue

class CancellationTest {
    @Test
    fun cancelledJobRunsFinally() = runTest {
        val started = CompletableDeferred<Unit>()
        var cleanedUp = false
        val job = launch {
            try {
                started.complete(Unit)
                awaitCancellation()
            } finally {
                cleanedUp = true
            }
        }

        started.await()
        job.cancelAndJoin()

        assertTrue(job.isCancelled)
        assertTrue(cleanedUp)
    }
}
```

Test xác minh `finally` được gọi và Job kết thúc sau khi hủy. Nó **chưa** xác minh repository xử lý đúng mọi dạng lỗi; nên bổ sung test riêng trong đó repository ném `CancellationException` và bảo đảm hàm phía trên **không chuyển** thành dữ liệu rỗng, UI Error hoặc `Result.retry()`.

**Logcat và logging:** hủy bình thường thường không phải crash, vì vậy Logcat không nhất thiết có `FATAL EXCEPTION`. Dùng log Debug để theo dõi điểm bắt đầu/hủy/kết thúc, nhưng tránh ghi thông tin nhạy cảm. Dùng `CoroutineName` khi muốn phân biệt luồng công việc trong log; tên coroutine không thay thế kiểm tra `Job` và kết quả trên thiết bị.

## 10. Lỗi thường gặp

| Hiện tượng | Nguyên nhân nghi vấn | Cách khắc phục |
| --- | --- | --- |
| Đã `cancel()` nhưng vòng lặp vẫn chạy lâu | Vòng lặp CPU không có suspend/checkpoint. | Thêm `ensureActive()` hoặc `yield()` theo nhịp, chia việc thành lô nhỏ. |
| UI hiện “Lỗi tải dữ liệu” khi rời màn hình | `catch (Exception)` bắt cả `CancellationException`. | Bắt hủy trước và `throw` lại; chỉ hiện lỗi thực sự có thể xử lý. |
| Hàm trả về `Result.failure(CancellationException)` | `runCatching` bắt `Throwable`. | Dùng helper có catch hủy rồi ném lại, hoặc viết `try/catch` tường minh. |
| Từ khóa cũ ghi đè dữ liệu mới | Request cũ không hợp tác hủy; kết quả được phát dù Job đã hủy. | Dùng hàm suspend hỗ trợ hủy, `ensureActive()` trước khi phát kết quả, và scope đúng vòng đời. |
| Coroutine không hoàn tất khi dọn dẹp | `finally` gọi hàm suspend trên Job đã hủy hoặc cleanup bị treo. | Ưu tiên cleanup đồng bộ; chỉ bao cleanup suspend cần thiết trong `NonCancellable` với giới hạn phù hợp. |
| Hủy truy vấn mới khiến truy vấn khác cũng dừng | Cấu trúc parent/child/scope không đúng. | Xác định chủ sở hữu Job; dùng một Job riêng cho mỗi tác vụ, không hủy nhầm scope chung. |
| Job đã hủy nhưng thao tác blocking không dừng | API blocking không hỗ trợ cancel/interruption. | Dùng API suspend hỗ trợ hủy hoặc cơ chế đóng/interrupt của thư viện; cân nhắc `runInterruptible`. |
| Hủy Worker lại được báo “retry” | Dùng `catch (Exception)` rồi trả `Result.retry()`. | Ném lại `CancellationException`; phân biệt lỗi I/O với Worker bị dừng. |

## 11. Thực hành: sửa code để hủy hợp tác

**Đề bài:** Màn hình Compose cho phép nhập tên khóa học. Mỗi lần tìm kiếm, ViewModel hủy Job trước rồi chạy Job mới. Repository đôi khi truy vấn chậm và có thể ném `IOException`. Mã hiện tại:

```kotlin
private var job: Job? = null

fun search(query: String) {
    job?.cancel()
    job = viewModelScope.launch {
        try {
            val items = repository.search(query)
            uiState.value = SearchUiState.Success(items)
        } catch (e: Exception) {
            uiState.value = SearchUiState.Error("Không thể tìm kiếm")
        }
    }
}
```

Giả định `repository.search(query)` là hàm `suspend` trả `List<String>`; `uiState` là `MutableStateFlow<SearchUiState>`. Để thực hành, hãy:

1. Chỉ ra dòng có thể nuốt hủy và mô tả tình huống khiến UI hiển thị lỗi sai.
2. Sửa khối `try/catch` để truyền tiếp `CancellationException` và chỉ xử lý lỗi `IOException`. Thêm kiểm tra hợp tác ngay trước khi phát kết quả.
3. Giải thích vì sao chỉ thêm `catch (CancellationException)` mà repository dùng vòng lặp CPU không kiểm tra hủy vẫn chưa đủ.
4. Nếu kết quả cũ được xử lý bằng `runCatching` trong repository, nêu cách sửa để hủy tiếp tục truyền ra ngoài.
5. Viết ba bước kiểm tra cho việc đổi từ khóa, rời màn hình và lỗi I/O.

### Tự đối chiếu

Một cách sửa:

```kotlin
fun search(query: String) {
    job?.cancel()
    job = viewModelScope.launch {
        try {
            val items = repository.search(query)
            ensureActive()
            uiState.value = SearchUiState.Success(items)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (e: IOException) {
            uiState.value = SearchUiState.Error("Không thể tìm kiếm")
        }
    }
}
```

`CancellationException` không bị chuyển thành `SearchUiState.Error`. `ensureActive()` ngăn Job cũ đã nhận hủy phát kết quả. Với repository có vòng lặp CPU dài, thêm checkpoint bên trong repository để nó phản hồi yêu cầu hủy sớm. Nếu dùng `runCatching`, thay bằng `try/catch` hoặc helper bảo toàn hủy như mục 4. 

Ba bước kiểm chứng: (1) nhập hai từ khóa liên tiếp và chỉ thấy kết quả từ khóa mới; (2) rời màn hình giữa truy vấn và không thấy thông báo lỗi giả hoặc tác vụ chạy không cần thiết; (3) giả lập lỗi I/O thực sự và thấy trạng thái lỗi phù hợp. Nếu ứng dụng dùng WorkManager cho đồng bộ nền, kiểm tra riêng hành vi dừng Worker vì nó có vòng đời khác màn hình.

## Ghi nhớ

**Hủy coroutine là hợp tác.** `cancel()` gửi tín hiệu, còn hàm suspend và các checkpoint như `ensureActive()` giúp mã thực sự dừng. `CancellationException` là tín hiệu hủy, cần được **ném lại** nếu bị bắt, kể cả trong repository, ViewModel, coroutine worker hoặc helper `runCatching`. Dùng `finally` để dọn dẹp, `NonCancellable` chỉ cho bước cleanup suspend thật cần thiết. Giữ đúng chủ sở hữu Job giúp UI không nhận dữ liệu cũ và công việc nền phản hồi hợp lý với vòng đời.

### Tài liệu tham khảo chính thức

- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cơ chế hủy hợp tác, `ensureActive`, `yield`, `finally` và `NonCancellable`.
- [Kotlin — Coroutine exception handling](https://kotlinlang.org/docs/exception-handling.html): `CancellationException`, quan hệ hủy giữa coroutine cha và con.
- [Kotlin — ensureActive API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/ensure-active.html): điểm kiểm tra hủy trong công việc không có điểm treo.
- [Android Developers — Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): `viewModelScope`, `LaunchedEffect` và coroutine theo vòng đời.
- [Android Developers — Manage Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): hủy, dừng Worker và `isStopped`.
