# Phân biệt main thread, background thread và tác vụ bất đồng bộ

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **main thread**, **background thread**, **tác vụ bất đồng bộ**, **concurrency** và **parallelism**, đồng thời chỉ ra vì sao chúng không phải những tên gọi thay thế nhau.
2. Phân biệt **không chặn main thread** với **chuyển việc tính toán sang thread nền**, và nhận diện một hàm `suspend`/`async` vẫn có thể làm UI đứng nếu bên trong thực hiện thao tác blocking.
3. Dùng **Kotlin coroutines** trên Android với `Dispatchers.Main`, `Dispatchers.IO`, `Dispatchers.Default`, `withContext`, `viewModelScope` và lifecycle-aware collection đúng trách nhiệm.
4. Dùng **Swift Concurrency** trên iOS với `async/await`, `Task`, `@MainActor`, `actor`, cancellation và phân biệt UI isolation với thực thi thực tế trên thread.
5. Thiết kế một luồng tải dữ liệu, xử lý ảnh và đồng bộ offline sao cho UI phản hồi tốt, kết quả cũ không ghi đè kết quả mới và tác vụ không sống sai vòng đời.
6. Phân biệt **background thread** với **background execution của hệ điều hành** (Android WorkManager, các API nền của iOS), xây dựng ca kiểm thử, trace và tiêu chí nghiệm thu trên thiết bị thật.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android và iOS vừa phải vẽ giao diện, vừa gọi mạng, truy vấn dữ liệu, xử lý ảnh camera, kiểm tra quyền, lưu nội dung ngoại tuyến và phối hợp đồng bộ khi có mạng. Nếu những hoạt động này nằm sai nơi, người dùng sẽ thấy nút bấm chậm phản hồi, cuộn giật, spinner đứng mãi hoặc phiếu vừa sửa bị dữ liệu cũ ghi đè.

Điểm khó không phải chỉ là “đưa việc nặng xuống background”. Cần hiểu **điều gì chạy trên thread nào, điều gì chỉ đang đợi bất đồng bộ, ai sở hữu kết quả, ai hủy được tác vụ và kết quả nào vẫn hợp lệ khi quay lại màn hình**.

**Tóm tắt tư duy:** *main thread chịu trách nhiệm tương tác/UI; background thread là nguồn thực thi cho một số việc không nên chặn UI; tác vụ bất đồng bộ là mô hình điều phối công việc có thể chờ mà không cần chiếm một thread trong suốt thời gian chờ*. Đây là ba khái niệm có liên quan nhưng **không đồng nhất**.

## 1. Năm khái niệm cần tách bạch

### 1.1. Thread — luồng thực thi

**Thread** là đơn vị thực thi của hệ điều hành trong tiến trình. Một tiến trình ứng dụng thường có nhiều thread: main thread, thread của thư viện mạng, thread pool xử lý file, camera capture queue hoặc các thread hệ thống.

Một thread tại một thời điểm thực hiện một chuỗi lệnh. Khi thread **bị chặn** bởi `Thread.sleep`, I/O đồng bộ hoặc khóa đang chờ, thread đó không thể làm công việc khác cho tới khi thoát trạng thái chặn.

**Main thread** trên Android/iOS gắn với vòng lặp xử lý sự kiện giao diện. Nó nhận tương tác và thực hiện nhiều công việc UI. Nếu chặn main thread, ứng dụng có thể không đáp ứng thao tác hoặc không vẽ khung hình đúng nhịp.

**Background thread** là thread khác main thread, có thể dùng cho công việc I/O chặn hoặc CPU nặng. Tên “background” ở đây chỉ **vị trí thực thi trong tiến trình**, không có nghĩa ứng dụng được quyền tiếp tục chạy sau khi người dùng đưa app vào nền.

### 1.2. Đồng bộ và bất đồng bộ — cách chờ kết quả

Trong lời gọi **đồng bộ**, bên gọi thường không đi tiếp cho tới khi thao tác kết thúc hoặc trả kết quả/lỗi. Nếu thao tác làm I/O chặn trên main thread, giao diện bị kẹt.

Trong mô hình **bất đồng bộ**, công việc có thể được khởi tạo rồi **tạm dừng**, callback trả kết quả sau hoặc coroutine/Task được resume khi sẵn sàng. Trong thời gian chờ I/O, không nhất thiết phải chiếm một thread.

**Cực kỳ quan trọng:** hàm có chữ `async` hoặc `suspend` **không tự động** biến tất cả câu lệnh bên trong thành non-blocking và không tự chuyển mọi tính toán sang background thread.

### 1.3. Concurrency và parallelism

- **Concurrency (đồng thời):** nhiều nhiệm vụ có tiến độ đan xen nhau, ví dụ tải danh sách, đợi người dùng thao tác và kiểm tra quyền.
- **Parallelism (song song):** hai hay nhiều thao tác thực sự chạy cùng thời điểm trên các tài nguyên xử lý khác nhau, ví dụ hai lõi CPU tính toán hai phần dữ liệu.
- Một chương trình có thể **concurrent mà không parallel**: nhiều coroutine thay phiên xử lý trên một thread.
- Một chương trình parallel thường liên quan concurrency, nhưng parallel không bảo đảm kết quả nhanh hơn nếu tranh chấp tài nguyên hoặc việc chia nhỏ quá tốn chi phí.

### 1.4. “Background task” có hai nghĩa khác nhau

| Thuật ngữ | Ý nghĩa | Ví dụ | Không được suy ra |
| --- | --- | --- | --- |
| **Background thread** | Thread không phải main thread của tiến trình đang chạy. | `Dispatchers.IO`, hàng đợi xử lý ảnh. | Không bảo đảm chạy sau khi app bị đình chỉ. |
| **Async task** | Một đơn vị công việc bất đồng bộ, có thể suspend/resume. | Kotlin `Job`, Swift `Task`. | Không nhất thiết có thread riêng. |
| **OS background execution** | Hệ điều hành cho ứng dụng cơ hội làm một số loại việc khi không ở foreground. | WorkManager trên Android; `BGTaskScheduler` hoặc background `URLSession` trên iOS tùy trường hợp. | Không bảo đảm chạy ngay, vô hạn hay đúng giờ. |
| **Long-running operation** | Việc kéo dài nhiều giây/phút, có thể cần tiến trình/điều kiện riêng. | Upload ảnh lớn, xử lý video, đồng bộ hàng đợi. | Không nhất thiết được giữ bằng một UI coroutine/Task. |

**Câu hỏi kiểm tra nhanh:** `Dispatchers.IO` có thay `WorkManager` khi ứng dụng Android bị hệ thống chấm dứt không? **Không.** `Dispatchers.IO` chỉ xác định context thực thi của coroutine trong tiến trình còn chạy; WorkManager điều phối công việc có thể cần khởi chạy lại theo điều kiện hệ thống.

## 2. So sánh một thao tác chặn với một thao tác bất đồng bộ

Giả sử màn hình phiếu cần lấy dữ liệu mạng. Một lời gọi HTTP giả định mất 800 ms.

### 2.1. Phản mẫu: chặn main thread

```text
Main thread:
  [nhấn Tải] [HTTP đồng bộ, bị chặn ~800 ms] [cập nhật UI]
              ^ trong khoảng này UI khó xử lý chạm/khung hình
```

Nếu SDK dùng API blocking như `execute()` và bạn gọi trực tiếp trên main thread, giao diện có thể đứng hoặc Android báo lỗi truy cập mạng trên main thread. Không giải quyết bằng cách tắt kiểm tra StrictMode rồi tiếp tục chặn.

### 2.2. Non-blocking async có thể bắt đầu từ main thread

```text
Main thread:
  [nhấn Tải] [khởi tạo request] [UI tiếp tục vẽ và nhận chạm] [nhận kết quả]
                    |                                             ^
                    v                                             |
            request chờ I/O bất đồng bộ ----------- kết quả sẵn sàng
```

Trong lúc chờ, thread không phải đứng yên. Khi kết quả sẵn sàng, hàm bất đồng bộ có thể được resume trong **execution context** phù hợp để cập nhật state UI.

### 2.3. CPU-bound khác I/O-bound

| Công việc | Thường là | Điều cần quan tâm |
| --- | --- | --- |
| Gọi API bằng client hỗ trợ `suspend`/`async` thật sự | I/O bất đồng bộ | Có timeout, cancellation, xử lý lỗi và dispatch phù hợp; không mặc định cần thread riêng cho mỗi request. |
| Đọc file bằng API blocking | I/O blocking | Tránh main thread; dùng dispatcher/queue phù hợp nếu API không hỗ trợ async. |
| Giải mã/tạo thumbnail ảnh lớn | CPU + có thể có I/O | Hạn chế song song, tránh tạo bản sao ảnh lớn, chuyển xử lý nặng khỏi main. |
| Parse JSON rất lớn | CPU-bound | Xử lý ở context phù hợp; không parse payload lớn đồng bộ trong lúc render. |
| Thay đổi màu/text của view | UI | Thực hiện theo quy tắc main thread/main actor. |
| Ghi Room bằng `suspend` DAO | I/O do Room quản lý | Không chặn UI; tránh bọc một cách máy móc trong nhiều tầng dispatcher. |
| Ghi dữ liệu giao dịch qua API đồng bộ của thư viện legacy | I/O blocking | Bọc bằng dispatcher/queue thích hợp và bảo vệ transaction. |

**Sai lầm thường gặp:** dùng thêm thread cho mọi việc “chậm”. Với các API mạng bất đồng bộ, việc chờ không cần tạo một thread đứng đợi response; với CPU-heavy work, nhiều thread quá mức lại gây tranh chấp và tiêu tốn pin.

## 3. Vì sao main thread phải phản hồi nhanh?

### 3.1. Vòng lặp xử lý UI

Main thread thường tham gia:

1. Nhận touch, keyboard, accessibility events và một số callback vòng đời.
2. Cập nhật state/view hierarchy, layout, animation và giao diện.
3. Phối hợp công việc trước khi khung hình được trình bày.

Ở màn hình 60 Hz, một khung hình có khoảng **16,7 ms**; ở 120 Hz, khoảng **8,3 ms**. Đây là thời gian cho **toàn bộ chu trình liên quan**, không phải hạn mức độc lập dành cho hàm của riêng bạn. I/O 200–800 ms trên main thread có thể làm bỏ nhiều khung hình. Ngay cả tác vụ CPU 15 ms lặp đi lặp lại cũng gây giật nếu cộng với các công việc UI khác.

### 3.2. Dấu hiệu khi main bị chặn

- Bấm nút nhưng spinner xuất hiện muộn; nút không nhận thao tác tiếp theo.
- Cuộn danh sách bị khựng trong lúc giải mã hình hoặc đọc database.
- Bàn phím mở chậm, điều hướng Back bị trễ.
- Android có thể xuất hiện **ANR** (*Application Not Responding*) khi ứng dụng không đáp ứng trong những ngưỡng hệ thống áp dụng.
- iOS có thể ghi nhận hang hoặc chấm dứt ứng dụng trong một số tình huống watchdog/lifecycle; **không có một ngưỡng chung áp cho mọi tình huống**.

Không khẳng định “mọi thao tác lâu hơn 16,7 ms chắc chắn ANR”. Giật khung hình và ANR là hai hiện tượng khác nhau. Đo trên thiết bị và theo loại thao tác.

### 3.3. Không phải mọi callback trên main đều nhẹ

Một callback nhận kết quả mạng có thể được gọi trên main, nhưng sau đó lại:

- Sắp xếp 20.000 phiếu.
- Giải mã ảnh gốc của camera.
- Tính hash của file lớn.
- Ghi file đồng bộ.

Tác vụ ban đầu là async nhưng **phần hậu xử lý trên main vẫn chặn UI**. Cần phân tích toàn bộ đường dữ liệu, không chỉ điểm gửi request.

## 4. Android: thread, Looper và Kotlin Coroutines

### 4.1. Main thread và UI toolkit

Trên Android, `Activity`, `View` và phần lớn thao tác UI tuân theo quy tắc main thread. Compose cũng cần state/UI được điều phối nhất quán theo cơ chế snapshot và lifecycle, không tùy ý sửa `View` từ một callback thread nền.

`Looper`/`MessageQueue` cùng `Handler` là nền tảng quen thuộc trong Android Views cũ. Với ứng dụng Kotlin hiện đại, coroutines giúp mô tả luồng công việc và cancellation rõ hơn, nhưng chúng **không thay thế** hiểu biết về thread và vòng đời.

### 4.2. Các dispatcher quan trọng

| Dispatcher | Mục đích thường dùng | Không dùng để |
| --- | --- | --- |
| `Dispatchers.Main` | Điều phối UI state, callback cần main thread; `viewModelScope` thường bắt đầu ở main. | Chạy vòng lặp CPU lớn hoặc I/O blocking. |
| `Dispatchers.Main.immediate` | Khi đang ở main context có thể tiếp tục ngay thay vì luôn dispatch thêm, theo semantics dispatcher. | “Tăng tốc” mọi việc; không làm blocking trở nên an toàn. |
| `Dispatchers.IO` | Các API blocking I/O như đọc file đồng bộ, legacy DB/socket blocking. | Cơ chế chạy bền vững khi tiến trình bị giết; không cần thiết cho mọi suspend API. |
| `Dispatchers.Default` | Công việc CPU-bound như tính toán, transform dữ liệu lớn. | Chạy UI updates trực tiếp; gửi mạng chỉ vì muốn “khác main”. |
| Dispatcher riêng | Giới hạn concurrency, cô lập SDK hoặc bảo đảm serialization theo hợp đồng. | Tạo thread pool vô hạn hoặc tách owner khó kiểm soát. |

Khi coroutine suspend trên một dispatcher, nó **không phải sở hữu một thread cố định suốt vòng đời**. Sau khi resume, nó chạy theo dispatcher/context hiện hành và có thể dùng thread khác trong pool. Đừng lấy `Thread.currentThread().name` làm khóa định danh nghiệp vụ.

### 4.3. launch, async và withContext không giống nhau

| Kotlin API | Ý nghĩa | Kết quả |
| --- | --- | --- |
| `launch { ... }` | Khởi tạo coroutine cho một công việc, trả về `Job`. | Theo dõi, chờ/hủy; không trực tiếp trả một giá trị. |
| `async { ... }` | Khởi tạo coroutine có giá trị kết quả. | Trả `Deferred<T>`; lấy kết quả bằng `await()`. |
| `withContext(dispatcher) { ... }` | Chạy một đoạn trong context/dispatcher khác rồi trả kết quả về caller. | Cấu trúc tuyến tính; hợp cho offload I/O blocking hoặc CPU-bound. |
| `suspend fun` | Hàm có thể suspend khi gặp điểm tạm dừng. | **Không tự tạo thread hay coroutine mới** và không bảo đảm non-blocking ở mọi dòng. |
| `delay(...)` | Tạm dừng coroutine theo thời gian mà không chặn thread đang chờ. | Khác với `Thread.sleep(...)`. |

### 4.4. Một minh họa rất nhỏ

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

suspend fun calculateAndWait(): Int {
    delay(100) // Suspend; không giữ một thread ngủ 100 ms.
    return withContext(Dispatchers.Default) {
        // Giả lập việc CPU nhỏ; thực tế dùng cho biến đổi tốn CPU.
        (1..100_000).sumOf { it % 7 }
    }
}
```

Đoạn này chỉ thể hiện **hai loại hành vi**. Nó được gọi từ coroutine scope do owner quản lý. Nếu thay `delay(100)` bằng `Thread.sleep(100)` ngay trong `viewModelScope.launch`, main thread có thể bị chặn dù hàm bên ngoài khai báo `suspend`.

## 5. Android: ví dụ ViewModel đọc local và làm mới giao diện

### 5.1. Thiết kế hợp đồng theo loại công việc

Giả định ứng dụng kiểm kê có:

- Repository đọc số phiếu chờ đồng bộ từ local database.
- Một thư viện legacy cung cấp **hàm đọc file blocking**.
- ViewModel giữ **presentation state** cho màn hình.
- Nút Refresh có thể được nhấn nhiều lần.

Không cần đưa logic giao dịch vào composable; UI phát event, ViewModel điều phối, repository sở hữu dữ liệu bền vững.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class PendingUiState(
    val pendingCount: Int = 0,
    val loading: Boolean = false,
    val message: String? = null
)

// Giả định implementation này gọi một API blocking I/O.
interface BlockingPendingStore {
    fun readPendingCountBlocking(): Int
}

class PendingViewModel(
    private val store: BlockingPendingStore
) : ViewModel() {
    private val _state = MutableStateFlow(PendingUiState())
    val state: StateFlow<PendingUiState> = _state.asStateFlow()

    private var refreshJob: Job? = null
    private var generation = 0L

    fun refresh() {
        refreshJob?.cancel()
        val current = ++generation

        refreshJob = viewModelScope.launch {
            _state.value = _state.value.copy(
                loading = true,
                message = null
            )
            try {
                val count = withContext(Dispatchers.IO) {
                    store.readPendingCountBlocking()
                }
                if (isActive && current == generation) {
                    _state.value = _state.value.copy(
                        pendingCount = count
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                if (current == generation) {
                    _state.value = _state.value.copy(
                        message = "Chưa đọc được phiếu chờ."
                    )
                }
            } finally {
                if (current == generation) {
                    _state.value = _state.value.copy(
                        loading = false
                    )
                }
            }
        }
    }
}
```

**Đọc mẫu đúng cách:**

1. `viewModelScope.launch` thường bắt đầu ở main dispatcher, giúp cập nhật UI state hợp lệ.
2. Chỉ **hàm blocking** của repository được đưa vào `withContext(Dispatchers.IO)`; khi hoàn tất, execution context quay về scope của ViewModel.
3. `generation` bảo vệ màn hình trước kết quả cũ của lần Refresh trước. `refreshJob?.cancel()` yêu cầu hủy nhưng không bảo đảm mọi blocking API ngừng ngay.
4. Trạng thái loading được xóa trong `finally` nếu operation vẫn là lần mới nhất.
5. Lỗi hiển thị là thông báo an toàn, không in exception/đường dẫn nội bộ ra màn hình.

**Giới hạn mẫu:** lớp trên giả định các event `refresh()` được gọi trên main thread/owner đã tuần tự hóa; nếu có thể gọi từ nhiều thread, cần áp mô hình thread confinement hoặc đồng bộ riêng. Dùng dependency injection/Factory để cấp `store`. Nếu repository dùng Room DAO `suspend` hoặc `Flow`, **ưu tiên dùng API đó** thay vì tự tạo một blocking wrapper. `CancellationException` phải được tái ném để duy trì cancellation của coroutine.

### 5.2. Compose nhận state, không tự gửi I/O trong body

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun PendingScreen(model: PendingViewModel) {
    val state by model.state.collectAsStateWithLifecycle()

    Column {
        Text("Phiếu chờ đồng bộ: " + state.pendingCount)
        if (state.loading) CircularProgressIndicator()
        state.message?.let { Text(it) }
        Button(
            enabled = !state.loading,
            onClick = model::refresh
        ) {
            Text("Kiểm tra lại")
        }
    }
}
```

`collectAsStateWithLifecycle` giúp collect Flow phù hợp lifecycle màn hình; khi UI không còn hiển thị, việc collection có thể tạm dừng. **Nó không tự bảo đảm repository ngừng mọi công việc hoặc biến một in-memory Job thành tác vụ nền bền vững.**

**Phản mẫu:**

```kotlin
@Composable
fun WrongScreen(model: PendingViewModel) {
    // Không gọi trực tiếp trong thân composable:
    // model.refresh()
    // Recomposition có thể kích hoạt nhiều lần ngoài ý muốn.
}
```

Nếu cần load khi màn hình lần đầu được vào, dùng ViewModel initialization hoặc `LaunchedEffect` với key/vòng đời rõ. Đừng khởi chạy tác vụ nghiệp vụ khi người dùng chỉ đổi dark mode hoặc tăng cỡ chữ.

## 6. Android: suspend API tốt khác với API blocking I/O

Một API hỗ trợ suspension đúng nghĩa thường tự điều phối I/O. Ví dụ Room DAO có thể khai báo:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface PendingDao {
    @Query("SELECT COUNT(*) FROM outbox WHERE status = 'PENDING'")
    fun observePendingCount(): Flow<Int>

    @Query("SELECT COUNT(*) FROM outbox WHERE status = 'PENDING'")
    suspend fun readPendingCount(): Int
}
```

Đây là ví dụ SQL cho **bảng outbox giả định**, không phải schema tạo sẵn. Cần khai báo entity, database, migration và giao dịch tương ứng trong dự án thật.

Một `Flow<Int>` từ database có thể phát số lượng khi bảng thay đổi. Cần collect theo lifecycle trong presentation layer; **không** dùng vòng lặp đọc SQL blocking trên main chỉ để hiển thị một nhãn pending.

### 6.1. Vì sao không bọc mọi suspend function trong Dispatchers.IO?

Với API non-blocking hoặc Room suspend API được thư viện điều phối I/O nội bộ, bọc thêm `withContext(IO)` ở UI layer có thể không mang lợi ích và làm khó hiểu ranh giới trách nhiệm. Hãy thiết kế tầng **data layer an toàn khi gọi từ main**:

- Hàm blocking tự chuyển sang executor/dispatcher phù hợp ở data layer.
- Hàm suspend non-blocking không cần một thread đứng đợi.
- Biến đổi CPU lớn có thể dùng `Dispatchers.Default`.
- UI layer không phải nhớ thread chi tiết của từng implementation repository.

**Tính đúng quan trọng hơn một quy tắc máy móc “mọi mạng đều IO, mọi DB đều IO”**. Hãy đọc hợp đồng thư viện đang dùng.

### 6.2. Coroutine không thay transaction

Hai coroutine có thể cùng yêu cầu tăng số lượng phiếu. Nếu mỗi coroutine **đọc giá trị → cộng 1 → ghi lại** mà không có transaction/atomic operation, kết quả có thể mất cập nhật. Đưa thao tác sang `Dispatchers.IO` không giải quyết race này.

Phải dùng **transaction, unique constraint hoặc thao tác cập nhật nguyên tử** ở repository/database phù hợp với quy tắc nghiệp vụ.

## 7. Android legacy: Handler, Executor và tương thích Views

Dự án Android lâu năm có thể dùng Java `Executor`, `Handler(Looper.getMainLooper())` hoặc callback SDK thay vì coroutines.

```kotlin
import android.os.Handler
import android.os.Looper
import java.util.concurrent.Executors

// Phác thảo cho một owner có vòng đời và cleanup riêng.
val executor = Executors.newSingleThreadExecutor()
val mainHandler = Handler(Looper.getMainLooper())

fun loadLegacyFile(
    readBlocking: () -> String,
    onResult: (String) -> Unit
) {
    executor.execute {
        val result = readBlocking()
        mainHandler.post {
            onResult(result)
        }
    }
}

// Khi owner kết thúc: ngừng nhận kết quả nếu đã đóng;
// quản lý executor.shutdown() tại nơi sở hữu nó.
```

Ví dụ chỉ để nhận diện **background executor → main callback**, không phải adapter production: cần xử lý exception, ownership, result đến muộn, cancellation và shutdown phù hợp. Nếu executor bị tạo mỗi lần render hoặc `onResult` giữ tham chiếu Activity, có thể gây leak. Với API SDK mới hỗ trợ `suspend`/Flow, nên ưu tiên mô hình phù hợp dự án thay vì chồng nhiều lớp callback/thread.

## 8. iOS: main thread, run loop và Swift Concurrency

### 8.1. UIKit, SwiftUI và yêu cầu UI isolation

UIKit yêu cầu hầu hết thao tác view/controller trên main thread. SwiftUI hiện đại sử dụng actor isolation và cơ chế framework để điều phối state/render. Với Swift Concurrency, `@MainActor` là **global actor** thường được dùng để bảo vệ state trình bày và thao tác UI.

`@MainActor` **không có nghĩa mọi dòng chạy đồng thời vô hạn**: những đoạn actor-isolated phải được thực thi tuần tự theo actor, và code CPU/IO blocking trong một hàm `@MainActor` vẫn có thể chặn giao diện.

### 8.2. async/await và Task

| Swift API | Vai trò | Điều cần phân biệt |
| --- | --- | --- |
| `async func` | Hàm có thể tạm dừng tại `await`. | Không bảo đảm thread riêng, không làm blocking code tự non-blocking. |
| `await` | Chờ kết quả bất đồng bộ, cho phép suspension khi cần. | Không bảo đảm hàm thực sự suspend ở mọi lần gọi. |
| `Task { ... }` | Tạo unstructured task; có thể kế thừa actor context tại vị trí tạo. | Không tự gắn với SwiftUI view lifecycle hoặc OS background scheduler. |
| `Task.detached { ... }` | Tạo task tách khỏi actor context của nơi gọi. | Không tự động an toàn; phải quản lý Sendable, cancellation, priority, owner. |
| `@MainActor` | Cô lập thao tác/UI state theo main actor. | Không thay thế CPU executor hoặc giao dịch dữ liệu. |
| `actor` | Cô lập mutable state, loại bỏ nhiều data race trên state actor-isolated. | Không tự giải quyết mọi race về thứ tự tác vụ khi có `await`. |
| `withTaskGroup` | Structured child tasks để xử lý nhiều tác vụ theo scope. | Không dùng để tạo task tồn tại ngoài scope vô hạn. |

**Đừng viết** `Task { blockingParseLargeFile() }` trong một phương thức `@MainActor` và cho rằng parser sẽ tự chạy nền. Task tạo ở ngữ cảnh actor-isolated có thể kế thừa actor isolation; phần code blocking vẫn tác động UI.

### 8.3. Ví dụ async URLSession và @MainActor

```swift
import Foundation
import SwiftUI

struct PendingResponse: Decodable {
    let pendingCount: Int
}

struct InventoryAPI: Sendable {
    let endpoint: URL

    func fetchPendingCount() async throws -> Int {
        let (data, response) = try await URLSession.shared.data(from: endpoint)
        guard let http = response as? HTTPURLResponse,
              (200...299).contains(http.statusCode) else {
            throw URLError(.badServerResponse)
        }
        return try JSONDecoder().decode(PendingResponse.self, from: data)
            .pendingCount
    }
}

@MainActor
final class PendingScreenModel: ObservableObject {
    @Published private(set) var pendingCount = 0
    @Published private(set) var isLoading = false
    @Published private(set) var errorText: String?

    private let api: InventoryAPI
    private var refreshTask: Task<Void, Never>?
    private var generation = 0

    init(api: InventoryAPI) {
        self.api = api
    }

    func refresh() {
        refreshTask?.cancel()
        generation += 1
        let current = generation
        isLoading = true
        errorText = nil

        refreshTask = Task { [weak self] in
            guard let self else { return }
            defer {
                if self.generation == current {
                    self.isLoading = false
                    self.refreshTask = nil
                }
            }
            do {
                let count = try await self.api.fetchPendingCount()
                guard !Task.isCancelled,
                      self.generation == current else { return }
                self.pendingCount = count
            } catch is CancellationError {
                // Hủy có chủ đích không phải lỗi mạng cần báo.
            } catch {
                guard !Task.isCancelled,
                      self.generation == current else { return }
                self.errorText = "Chưa thể tải số phiếu chờ."
            }
        }
    }

    func stopVisibleRefresh() {
        generation += 1
        refreshTask?.cancel()
        refreshTask = nil
        isLoading = false
    }
}
```

Trong ví dụ:

1. `PendingScreenModel` được cô lập bằng `@MainActor`, thuận tiện cho việc cập nhật `@Published` liên quan UI.
2. `URLSession.shared.data(from:)` là API bất đồng bộ hỗ trợ suspension; `await` **không bắt main thread đứng đợi response**.
3. `Task` ở đây được tạo trong phương thức của `@MainActor`, nên có actor context phù hợp khi tiếp tục thao tác state; **không phải một worker thread luôn luôn riêng**.
4. Hủy task và kiểm tra `generation` giúp ngăn response cũ ghi đè kết quả mới.
5. `defer` xóa loading **chỉ cho request còn hiện hành**, kể cả khi gặp lỗi.

**Phạm vi mẫu:** endpoint phải là URL HTTPS hợp lệ được cấu hình của ứng dụng; mã ví dụ chưa có auth token, cache, retry, model đầy đủ và chưa tích hợp DB. `URLSession` có thể hoàn thành request ở phía server dù client hủy; cancellation **không phải rollback giao dịch**. `[weak self]` không có nghĩa model chắc chắn được giải phóng trong lúc `await`: sau `guard let self`, task có thể giữ model cho đến khi kết thúc; quản lý task theo owner là bắt buộc.

### 8.4. SwiftUI chỉ render trạng thái đã tính

```swift
import SwiftUI

struct PendingDocumentsScreen: View {
    @StateObject private var model: PendingScreenModel

    init(api: InventoryAPI) {
        _model = StateObject(
            wrappedValue: PendingScreenModel(api: api)
        )
    }

    var body: some View {
        VStack(spacing: 12) {
            Text("Phiếu chờ: \(model.pendingCount)")
            if model.isLoading {
                ProgressView("Đang kiểm tra…")
            }
            if let message = model.errorText {
                Text(message)
            }
            Button("Kiểm tra lại") {
                model.refresh()
            }
        }
        .task {
            model.refresh()
        }
        .onDisappear {
            model.stopVisibleRefresh()
        }
    }
}
```

`.task` gắn với identity/vòng đời của view, nhưng `model.refresh()` tạo một **unstructured Task do model giữ**. Vì vậy `onDisappear` phải thông báo owner hủy việc chỉ phục vụ màn hình; một lựa chọn khác là để `.task` **await trực tiếp** một hàm async của model và dựa vào structured cancellation. Đừng hiểu nhầm `.task { model.refresh() }` tự hủy mọi Task bên trong `refresh()`.

Trong production, dữ liệu pending nên được lấy từ **repository/outbox** theo nguồn sự thật thay vì dùng một response mạng đơn thuần có thể làm mất trạng thái chưa gửi. Ví dụ trên cố tình tách phần giải thích concurrency khỏi triển khai offline.

## 9. MainActor khác thread nền, và actor khác khóa toàn bộ nghiệp vụ

### 9.1. Actor bảo vệ mutable state như thế nào?

```swift
actor PendingCounter {
    private var count = 0

    func add(_ amount: Int) {
        count += amount
    }

    func currentValue() -> Int {
        count
    }
}

func updateCounter(_ counter: PendingCounter) async -> Int {
    await counter.add(1)
    return await counter.currentValue()
}
```

Các thao tác lên state cô lập của actor được điều phối theo quy tắc actor isolation. Tuy nhiên `add(1)` và `currentValue()` là **hai lời gọi riêng**; một task khác có thể thêm giá trị giữa chúng. Nếu nghiệp vụ cần một thao tác “cộng rồi lấy kết quả” có tính nguyên tử theo actor, hãy định nghĩa **một phương thức** làm cả hai trước điểm `await`:

```swift
actor AtomicCounter {
    private var value = 0

    func incrementAndRead() -> Int {
        value += 1
        return value
    }
}
```

### 9.2. Actor reentrancy sau await

Một phương thức actor có thể suspend tại `await`; trong khoảng đó, actor có thể xử lý công việc khác. Vì vậy:

```text
Task A: đọc revision = 3
Task A: await gọi mạng ──────┐
Task B: cập nhật revision = 4|
Task A: resume, định ghi với revision = 3
                             └── nguy cơ stale assumption
```

Actor có thể giúp tránh **data race trên biến cô lập**, nhưng vẫn có **logical race** do giả định không còn đúng sau suspension. Phải đối chiếu lại revision/identity sau `await`; giao dịch bền vững cần DB/transaction/server concurrency control phù hợp.

### 9.3. MainActor.run dành cho cập nhật ngắn

Với code đang ở non-main actor context, khi cần cập nhật state UI ngắn gọn:

```swift
await MainActor.run {
    // Thao tác UI/state nhỏ, an toàn theo main actor.
    // ví dụ: viewModel.apply(snapshot)
}
```

Không đặt vòng lặp CPU lớn trong `MainActor.run`. Không dùng `DispatchQueue.main.async` một cách tùy tiện bên trong mô hình Swift Concurrency khi có thể thể hiện actor isolation rõ ràng; nếu đang làm việc với SDK callback/legacy GCD, phải bảo đảm đúng threading contract và tránh gửi kết quả đến màn hình đã đóng.

## 10. Thực thi CPU nặng: vì sao async chưa đủ?

Một ứng dụng có thể tải ảnh bằng `URLSession` async nhưng sau đó giải mã hàng chục ảnh gốc, resize và nén trên main actor. Cú pháp async vẫn không ngăn UI bị giật.

### 10.1. Android: dùng Default cho tính toán

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class LineItem(val quantity: Int, val unitPriceMinor: Long)

suspend fun totalInMinorUnits(items: List<LineItem>): Long =
    withContext(Dispatchers.Default) {
        items.sumOf { item ->
            item.unitPriceMinor * item.quantity.toLong()
        }
    }
```

Ví dụ biểu diễn **offload CPU**; với tiền tệ thật cần kiểm soát tràn số, đơn vị tiền, quy tắc làm tròn và giới hạn tập dữ liệu. Với danh sách rất nhỏ, chi phí chuyển context có thể không đáng; **đo trước khi tối ưu**.

### 10.2. iOS: tách xử lý CPU khỏi MainActor

```swift
import Foundation

struct Item: Sendable {
    let quantity: Int
    let priceMinor: Int64
}

// Hàm không gắn @MainActor; caller chịu trách nhiệm không sửa
// cùng một vùng dữ liệu mutable khi công việc chạy.
func calculateTotal(_ items: [Item]) -> Int64 {
    items.reduce(0) { total, item in
        total + Int64(item.quantity) * item.priceMinor
    }
}
```

**Cần hiểu:** một hàm synchronous không gắn `@MainActor` mà được gọi trực tiếp **từ MainActor** vẫn chạy đồng bộ trên caller lúc đó; việc “không đánh dấu @MainActor” **không tự chuyển nó sang nền**.

Để offload CPU, đặt thuật toán vào một service/actor context thích hợp hoặc thực thi qua cơ chế concurrency được quản lý đúng, truyền dữ liệu `Sendable` và chỉ gửi **kết quả gọn** về main actor. Ví dụ với GCD cho tác vụ CPU độc lập:

```swift
import Foundation

func calculateOffMain(
    items: [Item],
    completion: @escaping @Sendable (Int64) -> Void
) {
    DispatchQueue.global(qos: .userInitiated).async {
        let result = calculateTotal(items)
        completion(result)
    }
}
```

`completion` của ví dụ có thể chạy trên **background queue**; caller bắt buộc chuyển kết quả về main actor nếu dùng để cập nhật UI. Với Swift strict concurrency, code gọi và dữ liệu phải thỏa các quy tắc `Sendable`/actor isolation. Với pipeline hiện đại, có thể bọc công việc trong async service phù hợp thay vì dùng GCD trực tiếp; đừng trộn hai mô hình vô tội vạ.

### 10.3. Đặt giới hạn song song

Nếu người dùng chọn 100 ảnh:

- Không nên tạo 100 bộ giải mã ảnh độ phân giải gốc cùng lúc.
- Giới hạn số job xử lý CPU và số file/network operation đồng thời.
- Ưu tiên thumbnail/stream/chunk để giảm peak memory.
- Hủy công việc chỉ phục vụ màn hình đã đóng.
- Với upload thực hiện độc lập màn hình, dùng outbox và cơ chế nền phù hợp thay vì gắn tất cả vào UI task.

Một pipeline “đã chuyển ra background” vẫn có thể làm app chậm hoặc bị hệ thống thu hồi do dùng quá nhiều RAM/CPU.

## 11. SDK camera, quyền truy cập và callback không chắc ở main thread

Trong ứng dụng mobile, callback từ camera, GPS, Bluetooth, barcode scanner, microphone hoặc một thư viện bên thứ ba có thể đến từ **queue/thread do SDK định nghĩa**.

### 11.1. Mẫu đường đi an toàn

```mermaid
sequenceDiagram
    participant UI as Main / UI
    participant SDK as Camera SDK / callback queue
    participant P as Processing worker
    participant R as Repository
    UI->>SDK: Start session (đúng permission)
    SDK-->>P: Khung hình / mã quét
    P->>P: Kiểm tra, decode hoặc tính toán nhẹ
    P->>UI: Kết quả đã chuẩn hóa
    UI->>R: Save command khi user xác nhận
    R-->>UI: Local commit hoặc lỗi
    UI->>UI: Hiện pending / lỗi
```

Đây là **mô hình khái niệm**, không quy định mọi SDK luôn cho xử lý trên một queue riêng. Hãy đọc hợp đồng callback của SDK cụ thể và tách trạng thái thiết bị khỏi trạng thái nghiệp vụ.

### 11.2. iOS: AVCaptureSession và delegate

Với AVFoundation, thao tác `AVCaptureSession.startRunning()` có thể gây chặn đáng kể và không nên gọi trực tiếp trên main thread. Cần một **session queue/actor phù hợp** với quy tắc threading của cấu hình capture; nhiều API cấu hình session cần được tuần tự hóa để tránh race giữa start/stop/configuration. Callback sample buffer thường được gửi tới **dispatch queue được cấu hình** khi set sample buffer delegate.

Khi cần cập nhật UI theo kết quả mã quét:

```swift
// Pseudocode bên trong một callback của SDK:
Task { @MainActor in
    // Xác minh phiên quét còn hiệu lực,
    // sau đó mới gọi model.applyScannedCode(...)
}
```

Không đưa toàn bộ ảnh thô vào main actor chỉ để hiển thị một dòng text; giữ xử lý nặng ở adapter thích hợp. Nếu scanner sheet đã đóng, một callback muộn cần bị bỏ qua bằng **session ID/generation** thay vì tự tạo phiếu mới.

### 11.3. Android: camera callbacks và UI thread

CameraX, Camera2 hoặc SDK barcode có thể cung cấp executor/callback thread riêng. Khi dùng `ImageAnalysis`, cần xử lý khung hình kịp, đóng tài nguyên `ImageProxy` theo hợp đồng API và giới hạn tốc độ xử lý khi không theo kịp camera. Nếu không, pipeline có thể bị nghẽn hoặc tiêu tốn bộ nhớ.

Thông báo kết quả về Compose/ViewModel qua một channel/state holder được điều phối thích hợp; **không gọi API thao tác Android View từ analyzer thread**. Quyền camera phải được OS xác nhận và session phải dừng khi đúng lifecycle.

## 12. Structured concurrency và ownership của Task

### 12.1. Tác vụ này thuộc về ai?

Không nên nghĩ “mỗi `launch`/`Task` là công việc tự chạy tới hết”. Cần phân biệt:

| Loại công việc | Owner phù hợp | Khi owner kết thúc |
| --- | --- | --- |
| Animation/loading chỉ của một màn hình | SwiftUI `.task`, Compose `LaunchedEffect` hoặc screen ViewModel. | Hủy/không chấp nhận kết quả muộn. |
| Đọc dữ liệu cho một feature | ViewModel/service theo scope và repository. | Có thể hủy collection; repository dữ liệu vẫn tồn tại. |
| Lưu phiếu local khi user nhấn Lưu | Use case/repository với transaction. | Không được xem việc đóng màn hình là rollback dữ liệu đã commit. |
| Đồng bộ outbox nhiều giờ | Sync engine + cơ chế OS/background theo policy. | Tồn tại bằng DB/outbox; không phụ thuộc view còn sống. |
| Camera preview | Scene/feature SDK adapter. | Stop session, observer/callback đúng mốc, không chỉ trông chờ `deinit`. |

### 12.2. Android scopes

`viewModelScope` thường được hủy khi ViewModel bị clear. `lifecycleScope` gắn với `LifecycleOwner`. `LaunchedEffect` có coroutine scope phụ thuộc vị trí/keys của composition.

Nếu cần collect Flow chỉ khi UI ở trạng thái phù hợp, có thể dùng `repeatOnLifecycle` hoặc `collectAsStateWithLifecycle`. Nhưng **hủy collection của UI không đồng nghĩa xóa một hàng đợi offline**, và **viewModelScope không sống qua process death**.

Tránh dùng `GlobalScope` chỉ để “tác vụ không bị hủy”. Nó làm mất ranh giới owner và xử lý lỗi, có thể khiến callback cố cập nhật Activity/ViewModel đã biến mất.

### 12.3. Swift structured task và unstructured task

Với `async let` và task group, các child tasks được ràng buộc theo một scope bất đồng bộ; đó là **structured concurrency**. `Task { ... }` do bạn tạo trong một hàm thường là **unstructured task** cần giữ handle nếu muốn hủy theo UI. `Task.detached` tách mạnh hơn khỏi actor context và không tự biến thành một OS background job.

Ví dụ hai lời gọi độc lập bằng structured concurrency:

```swift
struct HeaderData: Sendable {
    let userLabel: String
    let pendingCount: Int
}

protocol HeaderService: Sendable {
    func loadUserLabel() async throws -> String
    func loadPendingCount() async throws -> Int
}

func loadHeader(_ service: any HeaderService) async throws -> HeaderData {
    async let label = service.loadUserLabel()
    async let count = service.loadPendingCount()
    let (userLabel, pendingCount) = try await (label, count)
    return HeaderData(userLabel: userLabel, pendingCount: pendingCount)
}
```

Hai lời gọi có thể **đồng thời** trong phạm vi của hàm; điều đó không có nghĩa chúng luôn chạy song song trên hai core. Nếu một child thất bại, cần hiểu quy tắc lỗi/cancellation của cấu trúc và cách resource được dọn. Chỉ làm concurrent với công việc **độc lập**, không gửi hai thao tác có thứ tự nghiệp vụ bắt buộc cùng lúc.

## 13. Cancellation không phải “hủy mọi tác động”

### 13.1. Cooperative cancellation

Trong Kotlin coroutines và Swift Concurrency, cancellation thường là **yêu cầu hợp tác**. Tác vụ cần kiểm tra trạng thái và API được gọi phải có cơ chế phản ứng.

- Kotlin: `Job.cancel()`, `isActive`, `ensureActive()`; `CancellationException` thường phải được tái ném.
- Swift: `Task.cancel()`, `Task.isCancelled`, `Task.checkCancellation()`; tùy API, `CancellationError` có thể được ném.
- Với thư viện blocking/callback không hỗ trợ hủy, result có thể vẫn đến; **kiểm tra generation/session ID** trước khi cập nhật UI.

### 13.2. Những gì cancellation không đảm bảo

Nếu client đã gửi POST tạo phiếu:

1. Người dùng đóng màn hình.
2. UI task bị cancel.
3. Backend có thể vẫn xử lý và commit phiếu.
4. Client không nhận response và chưa biết kết quả.
5. Retry bằng POST không có idempotency có thể tạo bản ghi trùng.

Vì vậy, cancellation **không phải rollback** của tác động mạng hoặc giao dịch đã commit. Giao thức cần `operationId`, idempotency key, trạng thái chờ đối soát và kiểm tra kết quả khi trở lại.

### 13.3. Bảng lỗi phổ biến

| Phản mẫu | Hậu quả | Hướng sửa |
| --- | --- | --- |
| `Thread.sleep(...)` trong UI coroutine/actor. | Chặn main thread. | Dùng suspend delay nếu chỉ chờ; offload blocking work. |
| `catch (Exception) { ... }` nuốt cancellation trên Kotlin. | Task đã hủy vẫn tiếp tục/hiển thị lỗi giả. | Bắt `CancellationException` và tái ném khi phù hợp. |
| Dùng `Task.detached` để “chạy nền lâu”. | Mất ownership, vấn đề actor isolation và tiến trình bị đình chỉ. | Dùng structured/owned task; OS background API nếu cần. |
| Một view đóng thì xóa mọi pending operations. | Mất dữ liệu chưa đồng bộ. | Outbox/repository bền vững độc lập UI. |
| Chỉ cancel request A, không kiểm tra phiên bản. | SDK callback A muộn có thể ghi đè B. | Cancellation + generation/identity guard. |
| Không tắt loading khi error/cancel. | Spinner vĩnh viễn. | Đường kết thúc rõ, `finally/defer` chỉ cho operation hiện hành. |

## 14. Data race, race condition và stale results

**Data race** là nhiều execution contexts truy cập cùng mutable memory mà không có đồng bộ thích hợp, ít nhất một bên ghi. **Race condition** rộng hơn: kết quả phụ thuộc thứ tự sự kiện, ngay cả khi không có data race (ví dụ actor bảo vệ biến nhưng response cũ được chấp nhận sau response mới).

### 14.1. Timeline kết quả cũ ghi đè mới

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as Màn hình
    participant A as Request A
    participant B as Request B
    U->>V: Tìm "phiếu 4"
    V->>A: Query A
    U->>V: Sửa thành "phiếu 42"
    V->>B: Query B
    B-->>V: Kết quả B đến trước
    V->>V: Render B
    A-->>V: Kết quả A đến muộn
    Note over V: Nếu áp A vô điều kiện, UI bị lùi dữ liệu
```

Giải pháp:

- Gắn **request ID/generation** và chỉ nhận kết quả thuộc input hiện tại.
- Hủy A khi có B nếu transport có thể cancel; nhưng vẫn kiểm tra generation.
- Đối với repository, dùng revision/version và chính sách merge để không làm mất dữ liệu đã lưu local.
- Với debounce, không coi “ít request hơn” là đồng nghĩa không có race.

### 14.2. Shared mutable state

Giả sử hai background workers cùng cập nhật bộ đếm: cả hai đọc 5, rồi ghi 6. Giá trị đúng có thể phải là 7. Chỉ chuyển cả hai sang IO thread pool không làm thao tác nguyên tử.

Các lựa chọn hợp lý:

- Kotlin `Mutex`, actor-like state holder, immutable snapshots hoặc thao tác nguyên tử khi thích hợp.
- Swift `actor`/actor isolation với kiểm tra reentrancy qua `await`.
- Transaction/database constraint để bảo vệ dữ liệu lưu bền.
- Server concurrency control cho giao dịch nhiều thiết bị.

**Đừng giữ mutex/lock xuyên một thao tác network dài** nếu có thể tránh; thiết kế lại theo snapshot/version sẽ giảm tranh chấp, deadlock và chậm UI.

## 15. Ứng dụng vào offline sync và tác vụ nền

### 15.1. Thread nền không cứu được dữ liệu khi process chết

```text
Người dùng bấm Lưu
  -> UI gửi command
  -> Repository transaction: ghi phiếu + outbox
  -> UI báo: "Đã lưu trên thiết bị · Chờ đồng bộ"
  -> Sync engine dùng cơ chế chạy phù hợp khi có điều kiện
  -> API trả xác nhận đúng operation/version
  -> Repository đánh dấu Synced
  -> Mọi màn hình quan sát trạng thái mới
```

Nếu chỉ `launch(Dispatchers.IO) { upload() }` rồi tin rằng nó sẽ tiếp tục sau khi app bị chấm dứt, dữ liệu có thể mất hoặc trạng thái “đang gửi” kéo dài vô hạn. Phải **ghi outbox trước**, sau đó worker thực hiện theo cơ hội do hệ điều hành cho phép.

### 15.2. Android WorkManager

WorkManager là công cụ Android cho **công việc có thể trì hoãn và cần tiếp tục/được lập lịch lại theo điều kiện**. Nó có thể thực hiện tác vụ sau khi tiến trình app trước đó không còn sống, theo các điều kiện và hạn chế hệ thống.

- Cấu hình điều kiện mạng/pin theo yêu cầu.
- Dùng `CoroutineWorker` hoặc loại Worker thích hợp.
- Worker đọc operation từ database, không chỉ nhận payload lớn trong `Data`.
- Dùng unique work hoặc deduplication khi nhiều màn hình yêu cầu cùng một lượt sync.
- Không bảo đảm chạy ngay hoặc chạy đúng giờ; chính sách background của Android còn phụ thuộc loại công việc, pin và thiết bị.

**Không** coi WorkManager là database nghiệp vụ. Outbox và trạng thái retry cần được quản lý rõ trong repository.

### 15.3. iOS BGTaskScheduler và background URLSession

iOS có chính sách thực thi nền nghiêm ngặt. `BGTaskScheduler` cho phép đăng ký loại công việc phù hợp để hệ thống xem xét thời điểm chạy; background `URLSession` hỗ trợ một số luồng upload/download với cấu hình phù hợp. Không API nào là lời hứa “mỗi lần vào nền, app sẽ có 30 phút để upload”.

- Khai báo capability/identifier theo yêu cầu API thực tế.
- Lưu operation ở database trước khi lập lịch.
- Thiết lập expiration/cancellation và bảo đảm worker có thể **tiếp tục an toàn**.
- Dùng task/URLSession phù hợp với dạng upload; không kỳ vọng một Swift `Task { ... }` sống xuyên process death.
- Khi người dùng mở lại, đọc state bền vững và đối chiếu với kết quả server, không báo đồng bộ chỉ vì đã lập lịch.

### 15.4. Idempotency và retry

Một operation có thể đã được server commit nhưng client mất response. Mọi retry cần dựa trên **operation ID/idempotency key** hoặc giao thức tương đương để không nhân đôi phiếu. Version/ETag giải quyết thay đổi đồng thời ở phiếu, **khác mục đích** với idempotency.

Không dùng event `onResume`, `sceneDidBecomeActive` hoặc SwiftUI `.task` làm cơ chế duy nhất đảm bảo đồng bộ; chúng là cơ hội để kích hoạt/đối chiếu, không phải nguồn sự thật.

## 16. Thiết kế với đa cửa sổ, điều hướng và quyền truy cập

### 16.1. State scope

| Loại state | Owner | Ví dụ |
| --- | --- | --- |
| UI tạm thời | Component/view trong scene/Activity. | Menu đang mở, focus, spinner. |
| Screen state | ViewModel/presentation model. | Kết quả tìm kiếm, loading, lỗi màn hình. |
| Navigation/scene state | Navigation owner theo window/scene. | ID phiếu đang xem, back stack. |
| Dữ liệu bền | Repository/DB/file/outbox. | Phiếu đã lưu, ảnh, trạng thái sync. |
| Quyền đăng nhập và truy cập | Auth/domain/OS permission service phù hợp. | Token, quyền kho, quyền camera. |

Một iPad có thể có nhiều scene. Scene A đóng không có nghĩa phải hủy upload của **repository dùng chung**; scene B cũng không được nhận kết quả của một session quét mã đã đóng ở scene A. Trên Android multi-window, không giữ Activity/Context cũ trong singleton chỉ vì background worker muốn cập nhật UI.

### 16.2. Permission và session có thể thay đổi khi chờ

Trong thời gian `await`/suspend:

- Người dùng có thể thu hồi quyền camera trong Settings.
- Session đăng nhập có thể hết hạn/đổi tài khoản.
- Màn hình có thể không còn hiển thị.
- Phiếu có thể bị sửa ở scene khác.

Sau khi nhận kết quả, **xác minh lại các giả định cần thiết** trước khi áp UI hoặc commit nghiệp vụ. Quyền thực tế thuộc API OS/domain; không dùng cờ `hasCameraPermission` lưu trước lúc background như bằng chứng vĩnh viễn.

## 17. Performance và năng lượng: đo trước khi tối ưu

### 17.1. Chỉ số nên quan sát

- **UI responsiveness:** thời gian phản hồi chạm, frame drops/jank, main-thread hangs.
- **I/O latency:** thời gian truy vấn DB, số request, timeout và kích thước payload.
- **Concurrency load:** số task/Job đang chạy, mức song song và queue backlog.
- **Memory:** peak RAM khi decode ảnh, giữ controller/Task sau khi rời màn hình.
- **Battery/network:** polling quá thường xuyên, retry dồn dập, xử lý ảnh lặp.
- **Correctness:** trạng thái pending/synced thực tế, số request trùng, số callback đến muộn.

### 17.2. Công cụ

| Android | iOS | Dùng để điều tra |
| --- | --- | --- |
| Android Studio Profiler | Instruments – Time Profiler | CPU và điểm nghẽn khi thao tác. |
| System Trace/Perfetto | Instruments – Hangs/Animation tools tùy phiên bản Xcode | Độ mượt, lịch thực thi, main thread bị chặn. |
| StrictMode, logs, trace sections | Main Thread Checker, Thread Sanitizer khi khả dụng | Sai thread và một số loại data race. |
| Memory Profiler/LeakCanary theo dự án | Memory Graph/Allocations/Leaks | Resource/Task/observer bị giữ lâu. |
| Network Profiler/logs an toàn | Network instruments/logs an toàn | Trùng request, timeout, retry, lượng dữ liệu. |
| Unit/coroutine test | XCTest/Swift Concurrency tests | Thứ tự tác vụ, cancellation và kết quả bất đồng bộ. |

Các công cụ có khả năng và giới hạn khác nhau theo phiên bản IDE/OS; không lấy “không thấy cảnh báo” làm chứng minh không có race. Phải tái hiện với dữ liệu/thiết bị đại diện và kiểm thử bản Release.

### 17.3. Tránh tối ưu sai

- Không chuyển mọi UI update sang thread nền để “giảm main”: UI vẫn phải được cập nhật theo main/actor contract.
- Không tạo thread cho mỗi request HTTP async.
- Không dùng polling mỗi 100 ms chỉ để hỏi DB có phiếu mới không khi repository có Flow/observer phù hợp.
- Không dùng CPU tối đa khi hệ thống/battery muốn giới hạn, đặc biệt với tác vụ nền.
- Không chạy 100 tác vụ ảnh đồng thời chỉ vì máy có nhiều core.

## 18. Kiểm thử hành vi bất đồng bộ có thể lặp lại

### 18.1. Test doubles và lịch thực thi kiểm soát được

Các lỗi concurrency khó tái hiện vì tốc độ mạng/CPU thay đổi. Thay vì dùng `sleep(2)` rồi hy vọng đúng thứ tự, hãy xây **fake repository** có thể điều khiển lúc request A/B hoàn tất.

Ví dụ kiểm thử:

1. Màn hình gửi request A cho mã tìm kiếm cũ.
2. Người dùng đổi input; gửi request B.
3. Fake hoàn tất B với 12 kết quả.
4. Fake hoàn tất A sau đó với 9 kết quả, dù A đã bị yêu cầu hủy.
5. Xác nhận màn hình giữ 12, không quay về 9.

Kotlin có công cụ `kotlinx-coroutines-test` để điều khiển dispatcher/scheduler trong unit test; iOS có thể dùng XCTest với async tests và fake service/continuation điều khiển kết quả. **Không phụ thuộc vào thời gian thực** nếu có thể kiểm tra thứ tự bằng tín hiệu rõ.

### 18.2. Kiểm tra hủy và lifetime

- Vào màn hình, bắt đầu tải, nhấn Back: UI task được hủy/không cập nhật view đã đóng.
- Đổi scene active → inactive: camera preview dừng theo contract; dữ liệu đã lưu vẫn còn.
- Mở/đóng màn hình 20 lần: không tăng số observer/Task/camera session không kiểm soát.
- Hủy network sau khi server đã commit: app không tự tạo lại phiếu khi retry.
- Hệ thống chấm dứt tiến trình: DB/outbox vẫn bảo toàn dữ liệu đã commit.
- Lỗi/timeout/cancellation: spinner có đường kết thúc đúng, không báo lỗi giả.

### 18.3. Test matrix

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Một request network suspend chậm 2 giây | UI vẫn nhận touch/scroll, spinner xuất hiện đúng lúc. |
| Một hàm parse ảnh CPU nặng | Không chạy trên main; giới hạn memory và song song. |
| Hai request sai thứ tự A/B | Kết quả cũ không ghi đè kết quả mới. |
| Coroutine/Task bị cancel | Không cập nhật UI trái owner; tài nguyên được dọn theo contract. |
| Lỗi I/O blocking trong worker | UI không freeze; lỗi được báo đúng. |
| App rời foreground rồi quay lại | State hiển thị hợp lệ; không tạo request trùng vô ích. |
| Chụp ảnh trong lúc callback đến muộn | Session ID bảo vệ, không tạo phiếu hai lần. |
| Offline và app bị hệ thống chấm dứt | Phiếu và outbox vẫn còn, chưa báo synced sai. |
| Timeout sau server commit | Retry idempotent, cuối cùng reconcile đúng. |
| Hai scene sửa cùng phiếu | Version/conflict policy, không mất cập nhật. |
| Đăng xuất khi request đang chạy | Không render dữ liệu tài khoản trước vào phiên mới. |
| VoiceOver/TalkBack và chữ lớn | Progress/Cancel/Error được đọc rõ, nút vẫn thao tác được. |
| Debug vs Release trên máy thật | Threading/permission/SDK/background behavior tương thích. |

## 19. Tình huống xuyên suốt: app kiểm kê có camera và đồng bộ offline

### 19.1. Bối cảnh giả định

Nhân viên mở ứng dụng kiểm kê trên Android hoặc iPhone:

1. Màn hình danh sách đọc số phiếu `LocalPending` từ DB.
2. Người dùng mở camera quét mã và chụp một ảnh dung lượng lớn.
3. Ứng dụng cần tạo thumbnail, xác thực dữ liệu rồi lưu phiếu cùng ảnh vào kho cục bộ.
4. Người dùng chuyển ứng dụng sang nền khi mạng chập chờn.
5. Khi máy chủ nhận và xác nhận phiên bản hiện hành, UI đổi từ **“Chờ đồng bộ”** thành **“Đã đồng bộ”**.

### 19.2. Thiết kế luồng

```mermaid
flowchart TD
    U["Touch / UI main thread"] --> E["UI Event: Scan/Save"]
    E --> C["Camera SDK queue + quyền"]
    C --> P["Worker: decode/thumbnail có giới hạn"]
    P --> D["Use case + Repository transaction"]
    D --> F["File + DB + outbox bền vững"]
    F --> S["Sync engine / OS scheduler"]
    S --> N["Server: quyền + revision + idempotency"]
    N -->|Ack| F
    F --> O["Observed screen state"]
    O --> U
```

### 19.3. Ba lỗi không liên quan nhưng dễ bị gọi chung là “lỗi bất đồng bộ”

| Lỗi | Nguồn chính | Cách phân biệt |
| --- | --- | --- |
| Bấm nút Chụp nhưng UI đứng 1 giây. | Giải mã ảnh/blocking I/O trên main thread. | Trace main thread và thời gian frame, chuyển xử lý nặng khỏi main. |
| Danh sách từ 5 phiếu mới quay về 8 phiếu cũ. | Request/callback đến sai thứ tự. | Request ID/generation, đối chiếu repository snapshot. |
| Đóng app rồi phiếu biến mất. | Phiếu chỉ nằm trong UI Job/Task, chưa commit local. | Kiểm tra transaction DB/file/outbox, process death test. |

Chúng cần **ba cách sửa khác nhau**: offload đúng việc, kiểm soát stale response và lưu bền vững trước khi hứa đã lưu. Chỉ thêm `Dispatchers.IO` hoặc `Task.detached` vào mọi nơi không giải quyết được cả ba.

### 19.4. Hợp đồng trạng thái

```text
UI: editing / loading / saving / error
Repository: LOCAL_PENDING / SYNCING / SYNCED / NEEDS_CORRECTION
OS: foreground / background / suspended / process restarted
Device: camera authorized / denied / interrupted
```

Đây là bốn **trục trạng thái khác nhau**. Người dùng chuyển app về nền không tự biến một phiếu pending thành synced; camera có quyền không bảo đảm session đang chạy; network request hoàn tất không chứng minh dữ liệu phiên bản hiện hành đã được ghi. Mỗi trục có owner và nguồn xác nhận riêng.

## 20. Bài tập thực hành

**Đề bài:** một ứng dụng giao hàng dùng Jetpack Compose trên Android và SwiftUI trên iOS. Người dùng có thể chụp ảnh, lưu biên nhận offline, đồng bộ sau và xem số phiếu chờ trên danh sách.

QA ghi nhận:

1. Khi nhấn “Tải phiếu”, ứng dụng đứng khoảng 1 giây dù network request gọi từ một hàm `suspend`/`async`.
2. Khi tìm kiếm liên tục, kết quả query trước có thể ghi đè query mới.
3. Khi đóng màn hình quét, callback SDK đến muộn tạo thêm một bản ghi.
4. Khi chuyển app sang nền trong lúc upload, tiến trình bị chấm dứt và ảnh chưa gửi không còn trong hàng đợi.
5. Khi timeout, người dùng bấm lại và server tạo hai biên nhận.

### 20.1. Yêu cầu

1. Phân biệt cụ thể **thread**, **coroutine/Task**, **async operation**, **concurrency** và **OS background execution** trong năm lỗi.
2. Vẽ một timeline cho request A/B, đánh dấu điểm cần cancellation và generation check.
3. Đề xuất cách tìm thao tác blocking trong một hàm `suspend`/`async`; giải thích nơi phù hợp dùng `Dispatchers.IO`, `Dispatchers.Default`, `@MainActor` hoặc executor/service.
4. Viết skeleton Android `ViewModel` dùng `viewModelScope`, `withContext` và `StateFlow`; không gọi repository blocking từ thân composable.
5. Viết skeleton iOS `@MainActor ObservableObject` dùng `Task`, `async/await`, cancellation và kiểm tra kết quả còn hiện hành.
6. Thiết kế owner của camera adapter, session ID và callback chuyển về main/UI đúng nơi; nêu cleanup khi scene inactive hoặc sheet đóng.
7. Thiết kế transaction local DB/file/outbox cùng retry idempotent và cách hiển thị pending/synced trung thực.
8. Đưa ra ít nhất mười ca kiểm thử, gồm main-thread hang, sai thứ tự A/B, process death, mạng offline, callback sau hủy, đa scene, quyền camera thay đổi, accessibility và Release.

### 20.2. Gợi ý tự đối chiếu

- `suspend`/`async` **không tự di chuyển toàn bộ hàm sang thread nền**; tìm I/O đồng bộ hoặc CPU xử lý hậu kỳ trên main.
- `delay` là suspend, `Thread.sleep` là blocking; kiểm tra từng API thật sự được gọi.
- Kotlin `Dispatchers.IO` thích hợp cho blocking I/O, `Default` cho CPU; Swift `@MainActor` bảo vệ UI state và không nên giữ công việc nặng.
- Response A đến sau B cần bị loại ngay cả khi A đã nhận lệnh hủy.
- SDK callback cần đúng thread, đúng session/owner; đóng sheet không phải cam kết backend đã hủy tác động nghiệp vụ.
- Outbox cần sống trên đĩa, không phải một `Job`/`Task` của màn hình. OS scheduler không bảo đảm chạy ngay.
- Khi mất phản hồi sau server commit, **idempotency** chống tạo phiếu trùng; **versioning** giải quyết xung đột sửa cùng phiếu.

## 21. Checklist trước khi phát hành

- [ ] Đã phân biệt main thread, background thread, async task, concurrency và parallelism đúng ngữ nghĩa.
- [ ] Không có I/O blocking, `Thread.sleep` hoặc xử lý CPU lớn trong đường tương tác UI.
- [ ] Kotlin `suspend` và Swift `async` được hiểu là khả năng suspension, không phải lệnh tự tạo thread.
- [ ] Đã chọn dispatcher/executor/actor theo loại công việc và hợp đồng của thư viện.
- [ ] Android Compose/ViewModel sử dụng state holder/lifecycle rõ, không gửi request từ thân composable.
- [ ] iOS SwiftUI/UIViewController cập nhật UI theo MainActor/main thread, không tạo unstructured task mất owner.
- [ ] SDK camera/permission có queue, threading contract, session ID và cleanup phù hợp.
- [ ] Có chính sách cancellation, xử lý lỗi/hủy và bảo vệ kết quả cũ bằng generation/revision khi cần.
- [ ] Dữ liệu chia sẻ mutable có actor/mutex/transaction/atomic operation phù hợp, không chỉ đặt trên IO thread pool.
- [ ] Loading/progress/error có đường kết thúc rõ và accessible trên VoiceOver/TalkBack.
- [ ] Không hủy/copy dữ liệu bền chỉ vì một màn hình đóng hoặc scene inactive.
- [ ] Phiếu/ảnh/outbox được commit đúng cách trước khi báo đã lưu trên thiết bị.
- [ ] Đồng bộ được điều phối theo chính sách OS, không dựa vào một coroutine/Task trong RAM khi process chết.
- [ ] Server xử lý quyền, version/conflict và idempotency cho retry/timeout.
- [ ] Không ghi token, nội dung ảnh riêng tư hoặc thông tin phiếu nhạy cảm vào logs.
- [ ] Đã kiểm thử sai thứ tự A/B, cancellation, process death, nhiều cửa sổ và permission thay đổi.
- [ ] Đã đo frame drops, main-thread hangs, CPU/RAM và số task/retry trên thiết bị thật.
- [ ] Bản Release được thử với SDK và điều kiện nền/mạng thực tế.

**Ghi nhớ:** **main thread** là nơi cần bảo vệ khả năng phản hồi của giao diện; **background thread** là tài nguyên để thực thi một số việc blocking hoặc tính toán nặng; **tác vụ bất đồng bộ** giúp mô tả tiến trình công việc có thể chờ mà không chiếm một thread suốt thời gian chờ. Cả ba phải được phối hợp với **owner, vòng đời, cancellation, quản lý dữ liệu và cơ chế nền của hệ điều hành**. Trên Android/iOS, ứng dụng đúng không chỉ là ứng dụng “không giật”, mà còn phải **không chấp nhận kết quả lỗi thời, không mất phiếu offline và không nhân đôi giao dịch khi retry**.
