# Dùng withContext để chuyển thao tác chặn sang dispatcher phù hợp

Một màn hình ứng dụng Android phải phản hồi thao tác chạm, cuộn danh sách và vẽ khung hình đều đặn. Nếu mã Kotlin thực hiện đọc tệp lớn, truy vấn SDK cũ hoặc xử lý ảnh nặng trực tiếp trên **main thread**, giao diện có thể giật, đứng hoặc dẫn đến lỗi **Application Not Responding (ANR)**. Kotlin coroutines giúp viết mã bất đồng bộ theo trình tự dễ đọc, nhưng chỉ thêm từ khóa `suspend` không tự biến lời gọi chặn thành không chặn.

Trong chương **Coroutine** của lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**, `withContext` là công cụ quan trọng để đưa một đoạn công việc đến **dispatcher phù hợp**, chờ kết quả rồi trở lại coroutine gọi nó. Khi xây dựng màn hình bằng ViewModel và StateFlow, đọc/ghi Room, đồng bộ khi mất mạng và lập lịch bằng WorkManager, cách chọn dispatcher ảnh hưởng trực tiếp đến độ mượt, tính đúng đắn và khả năng hủy công việc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao `suspend fun` **không đồng nghĩa** với việc chạy trên luồng nền.
2. Phân biệt công việc **chặn I/O**, tính toán **CPU-bound** và cập nhật trạng thái **UI**.
3. Viết `withContext(Dispatchers.IO)` để bao quanh phần gọi API đồng bộ có thể chặn luồng.
4. Dùng `withContext(Dispatchers.Default)` cho xử lý tính toán nặng và biết khi nào không cần đổi dispatcher.
5. Hiểu quan hệ giữa `withContext`, structured concurrency, cancellation và xử lý ngoại lệ.
6. Thiết kế tầng repository **main-safe**, để ViewModel/Compose không phải biết chi tiết I/O.
7. Nhận diện những tình huống Room, Retrofit hoặc WorkManager đã xử lý bất đồng bộ, tránh chuyển dispatcher thừa.
8. Đề xuất cách đo, kiểm thử và sửa một màn hình bị giật do thao tác chặn.

## 2. Vấn đề: main thread phải rảnh để xử lý giao diện

Trên Android, main thread phụ trách phần lớn công việc giao diện: nhận input, thực thi callback, phối hợp vòng đời và các bước liên quan đến vẽ UI. Khi một đoạn mã trên main thread **chiếm luồng quá lâu**, giao diện không thể đáp ứng đúng thời điểm.

Ví dụ không nên làm trong callback của màn hình:

~~~kotlin
fun onOpenLessonClicked() {
    val content = File(lessonPath).readText()
    // Hiển thị nội dung sau khi đọc tệp.
}
~~~

`File.readText()` là thao tác I/O đồng bộ; nếu dữ liệu lớn hoặc bộ nhớ chậm, lời gọi có thể chiếm main thread đáng kể. Bọc đoạn này vào một hàm `suspend` mà không đổi cơ chế thực thi vẫn có thể chặn UI:

~~~kotlin
suspend fun loadLessonText(path: String): String {
    return File(path).readText() // Vẫn chặn luồng đang thực thi.
}
~~~

**Điểm mấu chốt:** `suspend` cho phép một hàm *có khả năng tạm dừng coroutine*, nhưng không tự chuyển mọi lời gọi đồng bộ sang luồng nền. Nếu đoạn mã thực hiện API chặn, lập trình viên phải chọn cách thực thi không làm tắc main thread.

Ví dụ sửa:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

suspend fun loadLessonText(path: String): String =
    withContext(Dispatchers.IO) {
        File(path).readText()
    }
~~~

Khi gọi từ một coroutine ở main thread, khối `withContext(Dispatchers.IO)` được thực thi với dispatcher dành cho I/O chặn. Coroutine gọi được tạm dừng trong khi chờ kết quả; sau khi khối hoàn tất, mã tiếp tục theo context ban đầu nếu coroutine còn hoạt động.

Không nên diễn đạt “`withContext` tạo một luồng mới”. Dispatcher điều phối việc chạy trên tài nguyên luồng phù hợp; nó có thể tái sử dụng luồng, thậm chí không cần đổi luồng vật lý trong một số trường hợp.

## 3. Phân biệt coroutine, thread và dispatcher

| Khái niệm | Vai trò | Cần nhớ |
|---|---|---|
| **Thread** | Luồng thực thi của hệ điều hành/JVM | Có thể bị chặn bởi I/O đồng bộ hoặc `Thread.sleep()` |
| **Coroutine** | Đơn vị công việc nhẹ có thể tạm dừng và tiếp tục | Không tự bảo đảm mọi mã đều không chặn |
| **CoroutineContext** | Tập thông tin môi trường chạy coroutine | Có thể chứa `Job`, dispatcher, tên coroutine và thành phần khác |
| **CoroutineDispatcher** | Quyết định cách phân phối coroutine đến luồng thực thi | Ảnh hưởng công việc chạy ở đâu và khả năng song song |
| **`withContext(context)`** | Chạy một khối trong context được chỉ định, trả về kết quả | Là hàm `suspend`; chờ khối hoàn tất, không trả về `Job` riêng |

Tưởng tượng người dùng bấm “Mở bài học”. ViewModel phát lệnh tải; repository cần đọc tệp; sau khi hoàn thành, màn hình hiển thị nội dung. Toàn bộ vẫn là **một luồng công việc logic** dù việc đọc tệp thực thi trên dispatcher khác:

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel (Main)
    participant Repo as Repository
    participant IO as Dispatchers.IO
    UI->>VM: onOpenLesson()
    VM->>Repo: loadLessonText()
    Repo->>IO: withContext(IO) { readText() }
    Note over VM,IO: Coroutine gọi tạm dừng chờ kết quả
    IO-->>Repo: Nội dung bài học
    Repo-->>VM: String
    VM-->>UI: Cập nhật UiState
~~~

**`withContext` không khởi chạy một tác vụ độc lập** theo kiểu “bắn đi rồi bỏ đó”. Khối chạy như một phần công việc của coroutine gọi và lời gọi chỉ hoàn thành sau khi có giá trị hoặc lỗi.

## 4. Chọn dispatcher theo bản chất công việc

Kotlin coroutines cung cấp các dispatcher thường dùng sau:

| Dispatcher | Phù hợp với | Không phù hợp với |
|---|---|---|
| `Dispatchers.Main` | Điều phối trạng thái UI, callback liên quan giao diện, công việc nhẹ | Đọc/ghi tệp đồng bộ lâu, truy vấn blocking, xử lý ảnh lớn |
| `Dispatchers.IO` | I/O đồng bộ có thể **chặn luồng**: tệp, socket/SDK blocking, cơ sở dữ liệu đồng bộ cũ | Tính toán CPU rất nặng cần kiểm soát số luồng |
| `Dispatchers.Default` | Tính toán CPU-bound: xử lý dữ liệu lớn, thuật toán, biến đổi ảnh | Dồn nhiều lời gọi blocking dài hạn khiến các tính toán khác thiếu tài nguyên |
| Dispatcher được **inject** | Kiểm thử có kiểm soát; chính sách điều phối riêng của ứng dụng | Dùng mà không xác định trách nhiệm và vòng đời |
| `Dispatchers.Unconfined` | Một số tình huống đặc biệt hiểu rõ semantics | Dispatcher mặc định cho mã giao diện và ứng dụng Android thông thường |

### 4.1. IO-bound: đang chờ tài nguyên bên ngoài

Các thao tác như `File.readText()`, `InputStream.read()`, API JDBC đồng bộ hoặc SDK thứ ba có phương thức blocking có thể chiếm luồng trong lúc chờ dữ liệu. Với những lời gọi đồng bộ này, `Dispatchers.IO` là lựa chọn thông dụng.

~~~kotlin
suspend fun readDraft(file: File): String =
    withContext(Dispatchers.IO) {
        file.readText()
    }
~~~

Dispatcher IO được thiết kế với khả năng phục vụ I/O chặn, nhưng **không có nghĩa vô hạn luồng** hay có thể tạo hàng nghìn kết nối cùng lúc. Nếu API có giới hạn kết nối hoặc cơ sở dữ liệu không chịu được quá nhiều truy vấn đồng thời, vẫn phải dùng giới hạn song song/queue phù hợp.

### 4.2. CPU-bound: đang dùng CPU để tính toán

Giả sử cần biến đổi hàng chục nghìn bản ghi thành dữ liệu thống kê trước khi hiển thị:

~~~kotlin
data class LessonProgress(
    val lessonId: Long,
    val completedUnits: Int,
    val totalUnits: Int
)

data class ProgressSummary(
    val completedUnits: Long,
    val totalUnits: Long
)

suspend fun calculateSummary(
    progress: List<LessonProgress>
): ProgressSummary = withContext(Dispatchers.Default) {
    val completed = progress.sumOf { it.completedUnits.toLong() }
    val total = progress.sumOf { it.totalUnits.toLong() }
    ProgressSummary(completed, total)
}
~~~

Ví dụ sử dụng `Dispatchers.Default` để minh họa CPU-bound. Với vài phần tử, phép cộng đơn giản đến mức việc đổi dispatcher có thể tốn nhiều hơn tính toán; chỉ chuyển khi khối xử lý thực sự đáng kể về hiệu năng.

Khác với I/O chặn, tính toán CPU có thể chạy lâu mà không tự xuất hiện điểm tạm dừng. Nếu xử lý dữ liệu rất lớn, hãy kiểm tra cancellation theo chu kỳ; xem mục 10.

### 4.3. Main: điều phối UI nhưng không làm nặng UI

Trong ứng dụng sử dụng `viewModelScope`, coroutine thường bắt đầu ở `Dispatchers.Main.immediate` theo cấu hình AndroidX mặc định. ViewModel có thể chuyển một việc nặng xuống repository và tiếp tục cập nhật `StateFlow` sau khi nhận kết quả.

Không nên thêm `withContext(Dispatchers.Main)` chỉ để gán `MutableStateFlow.value` khi bạn đã trở về coroutine của ViewModel trên Main. Việc cập nhật StateFlow bản thân là thread-safe, nhưng bảo toàn luồng trạng thái dễ đọc vẫn là cách tổ chức tốt.

## 5. Cú pháp và luồng chạy của `withContext`

Ví dụ đơn giản nhất:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun readCache(file: File): String {
    val result: String = withContext(Dispatchers.IO) {
        file.readText()
    }
    return result
}
~~~

Các điểm cần nắm:

1. `withContext` là **suspending function** nên phải gọi từ hàm `suspend` hoặc coroutine đang chạy; không gọi từ hàm thường nếu không có một coroutine hợp lệ.
2. Giá trị trả về của `withContext` là giá trị của biểu thức cuối cùng trong khối.
3. Nếu khối ném exception, exception được truyền ngược về nơi gọi, trừ khi bạn xử lý nó.
4. Khi context chứa dispatcher khác, coroutine có thể được điều phối qua dispatcher đó rồi quay lại context ban đầu.
5. `withContext` duy trì quan hệ cha–con và cancellation của coroutine đang gọi; không được dùng nó như một cơ chế chạy nền vượt ngoài vòng đời.
6. Khi cùng dispatcher/nguồn luồng được dùng, việc “đổi” context không nhất thiết dẫn tới một thread hop vật lý.

### 5.1. Phân biệt với `launch` và `async`

~~~kotlin
// Chạy khối và chờ nhận giá trị.
val text: String = withContext(Dispatchers.IO) {
    file.readText()
}

// Khởi chạy coroutine con, nhận Job để quản lý.
val job: Job = scope.launch(Dispatchers.IO) {
    saveDraft()
}

// Khởi chạy coroutine con trả về Deferred.
val deferred: Deferred<String> = scope.async(Dispatchers.IO) {
    file.readText()
}
val value = deferred.await()
~~~

Những đoạn trên là ví dụ độc lập; các biến `file`, `scope` và hàm `saveDraft()` phải được cung cấp phù hợp khi đưa vào ứng dụng.

| Nhu cầu | Công cụ thường phù hợp |
|---|---|
| Gọi một hàm blocking trên IO rồi cần kết quả trước khi đi tiếp | `withContext(Dispatchers.IO)` |
| Thực hiện công việc gắn với vòng đời scope và không cần trả giá trị trực tiếp | `launch` |
| Chạy các công việc độc lập đồng thời và cần kết hợp kết quả | `async` + `await` trong scope có cấu trúc |
| Cung cấp chuỗi giá trị bất đồng bộ theo thời gian | `Flow` hoặc API stream phù hợp |
| Công việc bền vững khi app thoát/tiến trình bị hủy | WorkManager, thay vì chỉ `launch` |

**`withContext` không tự song song hóa các câu lệnh trong cùng block.** Hai lời gọi chặn bên trong `withContext(Dispatchers.IO)` vẫn diễn ra tuần tự trừ khi chính block khởi chạy thêm công việc đồng thời có cấu trúc.

## 6. Đặt `withContext` ở đâu để tạo API main-safe?

**Main-safe** nghĩa là lời gọi một hàm từ main thread không tự gây công việc dài làm tắc main thread. Trong kiến trúc Android, tầng chứa thao tác chặn nên chịu trách nhiệm chuyển nó sang dispatcher thích hợp.

Ví dụ lớp đọc bài học từ tệp trên bộ nhớ ứng dụng:

~~~kotlin
import java.io.File
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class LessonFileDataSource(
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) {
    suspend fun readLesson(file: File): String =
        withContext(ioDispatcher) {
            file.readText()
        }

    suspend fun saveLesson(
        file: File,
        content: String
    ) = withContext(ioDispatcher) {
        file.writeText(content)
    }
}
~~~

`readLesson()` và `saveLesson()` có thể được gọi từ ViewModel ở Main mà không thực hiện `File.readText()` hoặc `File.writeText()` trên main thread.

Điều này tốt hơn cách bắt ViewModel nhớ rằng **mỗi lời gọi** tới data source phải được bọc trong `withContext(IO)`:

~~~kotlin
// Không nên để mọi nơi gọi phải tự biết điều kiện I/O:
viewModelScope.launch {
    val text = withContext(Dispatchers.IO) {
        dataSource.readLessonBlocking()
    }
}
~~~

Cách trên vẫn có thể chạy đúng, nhưng chi tiết triển khai I/O đã rò rỉ vào tầng ViewModel. Khi thêm người gọi mới, nguy cơ quên bọc dispatcher sẽ tăng.

### 6.1. Vì sao nên inject dispatcher?

Ví dụ `ioDispatcher: CoroutineDispatcher` là tham số constructor. Trong sản phẩm thật, đối tượng này có thể được cung cấp bằng dependency injection (Hilt/Koin hoặc cơ chế nội bộ), giúp:

- Tránh lặp lại `Dispatchers.IO` ở nhiều lớp.
- Cho phép kiểm thử coroutine với dispatcher do test kiểm soát.
- Dễ thay chính sách điều phối với một số SDK/blocking operation đặc biệt.
- Làm rõ trách nhiệm của tầng data source.

Không có nghĩa mọi hàm chỉ cộng hai số đều cần constructor chứa dispatcher. Chỉ inject ở nơi thực sự quản lý việc chuyển ngữ cảnh hoặc xử lý công việc bất đồng bộ.

### 6.2. Giao diện Compose/StateFlow có thể đơn giản

Một ViewModel nhận API main-safe:

~~~kotlin
sealed interface LessonUiState {
    object Idle : LessonUiState
    object Loading : LessonUiState
    data class Content(val text: String) : LessonUiState
    data class Error(val message: String) : LessonUiState
}

class LessonViewModel(
    private val fileDataSource: LessonFileDataSource
) : ViewModel() {
    private val _state = MutableStateFlow<LessonUiState>(LessonUiState.Idle)
    val state: StateFlow<LessonUiState> = _state.asStateFlow()

    fun openLesson(file: File) {
        viewModelScope.launch {
            _state.value = LessonUiState.Loading
            try {
                val text = fileDataSource.readLesson(file)
                _state.value = LessonUiState.Content(text)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: IOException) {
                _state.value = LessonUiState.Error("Không đọc được bài học")
            }
        }
    }
}
~~~

Đây là mẫu đơn giản lược bỏ các import ViewModel, coroutine và Flow. Ví dụ chỉ xử lý `IOException` từ thao tác tệp; dự án thực tế cần phân loại lỗi phù hợp với yêu cầu sản phẩm, nhật ký kỹ thuật và chính sách hiển thị thông báo. ViewModel không cần biết phương thức nào đọc dữ liệu bằng API blocking; việc chuyển sang IO đã nằm trong `LessonFileDataSource`.

Trong Compose, có thể dùng `collectAsStateWithLifecycle()` để nhận trạng thái theo vòng đời và hiển thị từng nhánh `Idle`/`Loading`/`Content`/`Error`. Khi thay đổi cấu hình, ViewModel và luồng trạng thái tiếp tục vận hành theo vòng đời AndroidX; không khởi chạy đọc file trực tiếp trong thân Composable mỗi lần recomposition.

## 7. Không phải hàm bất đồng bộ nào cũng cần `withContext(IO)`

Một trong những nhầm lẫn phổ biến nhất là **bao quanh mọi hàm `suspend` bằng `withContext(Dispatchers.IO)`**.

Xét ba ví dụ:

~~~kotlin
suspend fun readFromFile(file: File): String =
    withContext(Dispatchers.IO) {
        file.readText()                // API đồng bộ có thể chặn luồng.
    }
~~~

~~~kotlin
interface LessonsApi {
    @GET("lessons")
    suspend fun getLessons(): List<LessonDto>
}

// Retrofit suspend API thường đã có cơ chế bất đồng bộ.
suspend fun loadFromApi(api: LessonsApi): List<LessonDto> {
    return api.getLessons()
}
~~~

~~~kotlin
@Dao
interface LessonDao {
    @Query("SELECT * FROM lessons ORDER BY id")
    suspend fun getAll(): List<LessonEntity>
}

// Room xử lý việc thực thi truy vấn suspend theo cơ chế riêng.
suspend fun loadFromRoom(dao: LessonDao): List<LessonEntity> {
    return dao.getAll()
}
~~~

Hai ví dụ sau giả định dự án sử dụng Retrofit với converter và Room phù hợp, các kiểu dữ liệu và import đã được khai báo. Một **Retrofit suspend service method** sử dụng cơ chế bất đồng bộ của Retrofit, còn **Room suspend DAO** điều phối truy vấn qua cơ chế thực thi riêng của Room. Thông thường không cần bắt buộc thêm `withContext(IO)` quanh chúng chỉ vì chúng liên quan tới mạng hoặc cơ sở dữ liệu.

Phải đọc **hợp đồng của thư viện**:

- Nếu API mạng là đồng bộ, như một phương thức `execute()` chặn luồng, cần cơ chế đưa lời gọi chặn ra khỏi Main và giải quyết cancellation.
- Nếu API mạng là `suspend` hoặc bất đồng bộ thật sự, nó có thể đã tránh chặn luồng gọi.
- Nếu DAO là Room `suspend`, Room đảm nhiệm phần lớn việc điều phối truy vấn.
- Nếu bạn thêm **xử lý CPU nặng sau khi nhận dữ liệu**, riêng đoạn xử lý đó có thể cần `Dispatchers.Default`.

Ví dụ:

~~~kotlin
suspend fun getDisplayLessons(
    api: LessonsApi
): List<LessonCard> {
    val lessons = api.getLessons() // Bất đồng bộ từ Retrofit.
    return withContext(Dispatchers.Default) {
        lessons.map { dto ->
            createExpensiveLessonCard(dto)
        }
    }
}
~~~

`createExpensiveLessonCard()` trong ví dụ tượng trưng cho phép biến đổi CPU tốn đáng kể; với một phép `map` rất nhỏ, việc đổi dispatcher có thể không cần thiết.

**Nguyên tắc:** chuyển **đoạn mã có khả năng chiếm luồng** hoặc công việc tính toán dài sang dispatcher phù hợp; không đưa cả pipeline lên IO theo thói quen.

## 8. Kết hợp nhiều giai đoạn I/O và CPU

Một thao tác “nhập tài liệu bài học” có thể gồm:

1. Đọc tệp nén từ bộ nhớ — I/O đồng bộ.
2. Giải mã và xử lý số lượng lớn bản ghi — CPU-bound.
3. Ghi dữ liệu xuống nguồn lưu trữ — I/O hoặc lời gọi DAO `suspend`.
4. Cập nhật trạng thái trên giao diện — ViewModel/StateFlow.

Cách tổ chức rõ ràng:

~~~kotlin
class ImportLessonRepository(
    private val ioDispatcher: CoroutineDispatcher,
    private val defaultDispatcher: CoroutineDispatcher,
    private val dao: LessonDao
) {
    suspend fun import(file: File) {
        val raw = withContext(ioDispatcher) {
            file.readText()
        }

        val records = withContext(defaultDispatcher) {
            parseLargeLessonDocument(raw)
        }

        dao.insertAll(records)
    }
}
~~~

Đây là mẫu kiến trúc minh họa, chưa phải ví dụ hoàn chỉnh: `parseLargeLessonDocument()`, `LessonDao.insertAll()` và kiểu bản ghi phải do dự án định nghĩa; `insertAll` ở đây được giả định là một hàm DAO `suspend` của Room.

Không ép mọi công việc vào duy nhất `Dispatchers.IO`. Nếu `parseLargeLessonDocument()` cần CPU nhiều, `Default` đúng mục đích hơn. Nếu việc ghi database thông qua Room suspend DAO, để Room thực hiện điều phối truy vấn thay vì bọc bất chấp bằng IO.

### 8.1. Đừng đổi dispatcher quá nhiều cho tác vụ nhỏ

Mỗi lần chuyển context có chi phí lập lịch. Với một vài phép cộng hoặc định dạng chuỗi ngắn, tính toán trên context hiện tại có thể nhanh và dễ đọc hơn.

Có thể đặt câu hỏi:

- API bên trong có **blocking** hay đã hỗ trợ coroutine?
- Có thể làm mất độ phản hồi của main thread nếu để nguyên không?
- Công việc chủ yếu **chờ I/O** hay **chiếm CPU**?
- Một lời gọi có thể kéo dài đáng kể hoặc xử lý nhiều dữ liệu không?
- Đã có dispatcher/executor riêng từ Room, thư viện mạng hoặc WorkManager chưa?

Không suy ra cần `IO` chỉ từ tên hàm `fetch...()`, và không suy ra cần `Default` chỉ từ việc hàm chứa một vòng lặp.

## 9. Structured concurrency và thời điểm trả kết quả

`withContext` phối hợp với coroutine đang gọi. Khi ViewModel bị hủy, công việc trong `withContext` nhận cancellation qua coroutine context. Tuy nhiên, kết quả thực tế còn phụ thuộc mã bên trong có **hợp tác với cancellation** hay không.

Ví dụ:

~~~kotlin
viewModelScope.launch {
    _state.value = LessonUiState.Loading

    val result = withContext(Dispatchers.IO) {
        file.readText()
    }

    _state.value = LessonUiState.Content(result)
}
~~~

Nếu ViewModel bị xóa và scope bị hủy trong lúc đọc:

- Coroutine nhận yêu cầu hủy theo cơ chế structured concurrency.
- Đối với các thao tác suspending hợp tác cancellation, công việc có thể dừng sớm.
- Nhưng `File.readText()` là mã đồng bộ; nó **không tự động ngừng ngay** chỉ vì coroutine bị hủy. Việc gọi blocking có thể tiếp tục đến khi trả về hoặc bị cơ chế I/O khác chấm dứt.
- Khi dispatcher đã thay đổi, kết quả có thể bị bỏ nếu coroutine ban đầu đã bị hủy trước khi quay lại tiếp tục.

Do đó, `withContext(IO)` là giải pháp **bảo vệ main thread khỏi blocking I/O**, không phải cơ chế bảo đảm mọi I/O chặn đều có thể hủy tức thì.

### 9.1. Không nuốt `CancellationException`

Sai lầm hay gặp:

~~~kotlin
suspend fun unsafeLoad(file: File): String? =
    try {
        withContext(Dispatchers.IO) { file.readText() }
    } catch (error: Exception) {
        null // Nuốt cả CancellationException.
    }
~~~

Nếu `CancellationException` bị bắt và chuyển thành kết quả nghiệp vụ thông thường, mã gọi có thể tiếp tục không đúng với chủ ý hủy. Cách rõ hơn:

~~~kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

suspend fun safeLoad(file: File): Result<String> =
    try {
        Result.success(
            withContext(Dispatchers.IO) { file.readText() }
        )
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: IOException) {
        Result.failure(error)
    }
~~~

Đây là ví dụ trả về `kotlin.Result<String>`. Với ứng dụng lớn, có thể dùng sealed result riêng để phân loại lỗi nghiệp vụ. Dù chọn kiểu kết quả nào, vẫn cần để cancellation lan truyền đúng cách.

### 9.2. `withTimeout` không tự ngắt API chặn

~~~kotlin
withTimeout(2_000) {
    withContext(Dispatchers.IO) {
        legacyBlockingCall()
    }
}
~~~

`withTimeout` yêu cầu hủy coroutine khi quá thời hạn, nhưng nếu `legacyBlockingCall()` là lời gọi blocking không hợp tác cancellation thì luồng thực thi có thể tiếp tục bận. Timeout của coroutine **không đồng nghĩa** với timeout mạng, timeout socket hoặc cơ chế hủy riêng của SDK.

Với API blocking, cần cấu hình timeout tại API/HTTP client khi có hỗ trợ, đóng tài nguyên đúng cách, hoặc dùng API bất đồng bộ có cơ chế cancel thực sự. Không dùng `withContext(IO)` như biện pháp bảo đảm chấm dứt mọi lệnh chặn.

### 9.3. Không khởi chạy scope tùy tiện trong repository

Không nên dùng:

~~~kotlin
suspend fun saveBad(file: File, text: String) {
    GlobalScope.launch(Dispatchers.IO) {
        file.writeText(text)
    }
}
~~~

Điều này biến thao tác ghi thành công việc tách khỏi lời gọi, khó biết khi nào xong và dễ mất liên hệ với vòng đời. Đây chỉ là ví dụ **cách làm không nên áp dụng**; đoạn mã cũng cần import để biên dịch và `GlobalScope` bị cảnh báo dùng API nhạy cảm trong Kotlin coroutines.

Với thao tác ghi có kết quả được người gọi chờ, dùng:

~~~kotlin
suspend fun saveGood(file: File, text: String) {
    withContext(Dispatchers.IO) {
        file.writeText(text)
    }
}
~~~

Nếu công việc cần sống sau khi màn hình thoát hoặc tiến trình có thể bị hủy, cân nhắc WorkManager thay vì tự tạo global coroutine.

## 10. Cancellation trong tác vụ CPU dài

Dispatcher `Default` phục vụ việc tính toán, nhưng một vòng lặp CPU dài không có điểm suspension có thể tiếp tục chạy sau khi coroutine đã nhận cancellation. Với các phép tính có thể chia thành nhiều bước, kiểm tra trạng thái coroutine:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlin.coroutines.coroutineContext

suspend fun computeScore(
    answers: List<Answer>
): Long = withContext(Dispatchers.Default) {
    var total = 0L

    for ((index, answer) in answers.withIndex()) {
        if (index % 256 == 0) {
            coroutineContext.ensureActive()
        }
        total += expensiveScore(answer)
    }

    total
}
~~~

Ví dụ giả định `Answer` và `expensiveScore()` do dự án định nghĩa. Số `256` chỉ minh họa một chu kỳ kiểm tra hợp lý; nên đo chi phí thực tế để lựa chọn.

Có thể dùng `yield()` khi cần vừa kiểm tra cancellation vừa nhường cơ hội cho coroutine khác, nhưng không phải vòng lặp nào cũng cần liên tục `yield()`. Chọn một chiến lược tương ứng thời gian chạy và cách phân phối tác vụ.

**Phân biệt:** kiểm tra cancellation trong vòng lặp CPU tự viết thường khả thi. Với SDK blocking không cung cấp điểm kiểm tra, cần cơ chế hủy/timeout của chính SDK hoặc thay đổi cách tích hợp.

## 11. Gắn với Flow và StateFlow

Trong Android, dữ liệu bài học từ Room thường được quan sát qua `Flow`. Khi muốn chuyển công việc **phát upstream** của Flow sang dispatcher khác, `flowOn` thường phù hợp hơn việc bọc `emit()` trong `withContext`.

Ví dụ một Flow tự tạo từ API blocking:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn

fun observeLegacyStatus(): Flow<LegacyStatus> =
    flow {
        emit(legacySdk.readStatusBlocking())
    }.flowOn(Dispatchers.IO)
~~~

`flowOn(Dispatchers.IO)` thay đổi context thực thi của phần **upstream** trong Flow, còn collector có thể ở Main. Các API `LegacyStatus` và `legacySdk` chỉ là giả định.

Tránh cách sau:

~~~kotlin
// Không nên: emit từ context khác với context của flow builder.
flow {
    withContext(Dispatchers.IO) {
        emit(legacySdk.readStatusBlocking())
    }
}
~~~

Với `flow { ... }`, việc chuyển context cho `emit()` theo cách trên vi phạm quy tắc context của Flow và có thể dẫn đến lỗi runtime. Dùng `flowOn` để điều phối phần upstream; hoặc thực hiện `withContext` trong một hàm suspend trả giá trị rồi `emit` ở context của builder nếu thiết kế phù hợp.

### 11.1. Room Flow thường đã bất đồng bộ

~~~kotlin
@Dao
interface LessonDao {
    @Query("SELECT * FROM lesson ORDER BY id")
    fun observeLessons(): Flow<List<LessonEntity>>
}
~~~

Room hỗ trợ chạy truy vấn observable theo cơ chế thực thi của Room. Bạn có thể thu thập qua repository:

~~~kotlin
val lessons: Flow<List<LessonEntity>> = dao.observeLessons()
~~~

Không nhất thiết gọi `flowOn(Dispatchers.IO)` cho mọi DAO Flow. Nếu thực hiện chuyển đổi dữ liệu **nặng** sau khi nhận kết quả, có thể cân nhắc:

~~~kotlin
val cards: Flow<List<LessonCard>> =
    dao.observeLessons()
        .map { items -> expensiveMapToCards(items) }
        .flowOn(Dispatchers.Default)
~~~

Lưu ý `flowOn` tác động lên các toán tử ở **upstream**, không chỉ `map` gần nhất, và không tự thay đổi context của downstream collector. Tổ chức pipeline theo hợp đồng của các nguồn phát và đo hiệu năng trước khi tối ưu.

## 12. Dùng `withContext` trong Room và WorkManager

### 12.1. Room: phân biệt DAO suspend và SDK đồng bộ cũ

Một số mã Android cũ sử dụng SQLite API đồng bộ trực tiếp. Khi gọi từ coroutine, có thể chuyển đoạn blocking sang IO:

~~~kotlin
suspend fun countLegacyRows(
    legacyDatabase: LegacyDatabase,
    dispatcher: CoroutineDispatcher
): Int = withContext(dispatcher) {
    legacyDatabase.countRowsBlocking()
}
~~~

Đây là ví dụ giả định có `LegacyDatabase` với phương thức blocking và dispatcher được inject (thường là `Dispatchers.IO`). Nếu chuyển sang Room suspend DAO, không nên thêm lớp chuyển context vô nghĩa quanh mỗi `@Query`.

Lưu ý rằng thao tác nhiều bước yêu cầu **transaction** để bảo đảm tính toàn vẹn dữ liệu. Chuyển sang IO chỉ ảnh hưởng luồng thực thi, không biến nhiều truy vấn riêng lẻ thành giao dịch nguyên tử.

### 12.2. WorkManager: dispatcher của Worker không thay thế phân loại công việc

Trong ứng dụng học tập, WorkManager có thể được dùng để tải tệp bài học và đồng bộ tiến độ khi mạng sẵn có. `CoroutineWorker.doWork()` là hàm `suspend` và WorkManager thực thi công việc theo context/cơ chế điều phối của nó.

Nếu Worker gọi **repository main-safe** đã tự dùng IO cho phần đồng bộ chặn, Worker không cần bọc toàn bộ repository vào `withContext(Dispatchers.IO)` một lần nữa. Nếu Worker tự gọi một SDK blocking không được bao bọc sẵn, hãy chuyển **đoạn chặn** tới dispatcher thích hợp.

Ví dụ lõi của một Worker:

~~~kotlin
class SyncProgressWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: ProgressRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result =
        try {
            repository.syncPendingProgress()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (temporary: IOException) {
            Result.retry()
        } catch (permanent: InvalidProgressException) {
            Result.failure()
        }
}
~~~

Đoạn mã là ví dụ kiến trúc: cần import WorkManager/Android/coroutines, cung cấp dependency qua `WorkerFactory` tùy chỉnh hoặc cơ chế DI tương ứng; `ProgressRepository` và `InvalidProgressException` do dự án định nghĩa. Không thể đăng ký Worker có constructor phụ thuộc `ProgressRepository` như trên nếu chưa cấu hình cơ chế tạo Worker.

Nên phân loại rõ lỗi **tạm thời** và **vĩnh viễn**, và chỉ đánh dấu bản ghi Room đã đồng bộ sau khi server xác nhận. `Result.retry()` phải đi kèm thiết kế idempotent để lần chạy lại không tạo dữ liệu trùng. WorkManager cung cấp cơ chế công việc bền vững và ràng buộc thực thi; `withContext` chỉ chọn context cho một đoạn thực thi và không thay thế WorkManager.

**Không dùng `withContext(IO)` làm cách “cho tác vụ sống sau khi đóng màn hình”.** Công việc trong `viewModelScope` vẫn thuộc vòng đời ViewModel dù đang chạy trên IO.

## 13. Ví dụ hoàn chỉnh theo tầng: mở bài học đã tải

Giả sử màn hình Compose cho phép mở bài học đã lưu trên thiết bị. Tệp có thể lớn và đọc bằng API blocking. Một thiết kế có trách nhiệm rõ ràng:

~~~mermaid
flowchart TD
    A["Compose: bấm Mở bài"] --> B["ViewModel: uiState = Loading"]
    B --> C["Repository: suspend openLocalLesson()"]
    C --> D["withContext(IO): đọc tệp đồng bộ"]
    D --> E["Trả về nội dung hoặc exception"]
    E --> F["ViewModel: phân loại kết quả"]
    F --> G["StateFlow phát Content / Error"]
    G --> H["Compose vẽ nội dung phù hợp"]
~~~

### 13.1. Tầng đọc file

~~~kotlin
class LocalLessonRepository(
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) {
    suspend fun loadFile(file: File): String =
        withContext(ioDispatcher) {
            file.readText()
        }
}
~~~

### 13.2. Tầng ViewModel

~~~kotlin
sealed interface LocalLessonState {
    object Idle : LocalLessonState
    object Loading : LocalLessonState
    data class Ready(val content: String) : LocalLessonState
    object LoadFailed : LocalLessonState
}

class LocalLessonViewModel(
    private val repository: LocalLessonRepository
) : ViewModel() {
    private val _state = MutableStateFlow<LocalLessonState>(
        LocalLessonState.Idle
    )
    val state = _state.asStateFlow()

    private var readJob: Job? = null

    fun open(file: File) {
        readJob?.cancel()

        readJob = viewModelScope.launch {
            _state.value = LocalLessonState.Loading
            try {
                val text = repository.loadFile(file)
                _state.value = LocalLessonState.Ready(text)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: IOException) {
                _state.value = LocalLessonState.LoadFailed
            }
        }
    }
}
~~~

Những đoạn mã này cần các import và cơ chế tạo ViewModel theo dự án thực tế. `readJob?.cancel()` giúp yêu cầu mở bài mới tránh cập nhật từ yêu cầu cũ đã nhận cancellation; repository sử dụng `withContext` tương thích với cơ chế hủy coroutine nhưng đọc file blocking có thể chưa dừng tức thì.

### 13.3. Tầng Compose

~~~kotlin
@Composable
fun LocalLessonScreen(
    state: LocalLessonState,
    onRetry: () -> Unit
) {
    when (state) {
        LocalLessonState.Idle ->
            Text("Chọn bài học để mở")

        LocalLessonState.Loading ->
            CircularProgressIndicator()

        is LocalLessonState.Ready ->
            Text(state.content)

        LocalLessonState.LoadFailed -> {
            Column {
                Text("Không đọc được nội dung đã tải")
                Button(onClick = onRetry) {
                    Text("Thử lại")
                }
            }
        }
    }
}
~~~

Đây là mã UI minh họa, chưa gồm import và callback chọn tệp. Nếu `state.content` rất lớn, không nên đưa toàn bộ vào một `Text` không giới hạn. Cần phân trang, giới hạn kích thước hoặc sử dụng thành phần hiển thị phù hợp để giảm chi phí bố cục. Việc chuyển đọc file sang IO **không giải quyết** chi phí dựng giao diện sau khi file được đọc xong.

## 14. Sai lầm thường gặp

### 14.1. Tưởng `suspend` đồng nghĩa “chạy nền”

~~~kotlin
suspend fun badRead(file: File): String = file.readText()
~~~

Khi gọi từ Main, lời gọi blocking vẫn có thể làm giật UI. Đặt `withContext(IO)` tại nơi thao tác chặn được triển khai.

### 14.2. Dùng IO cho mọi hàm, kể cả tác vụ CPU nặng

~~~kotlin
withContext(Dispatchers.IO) {
    parseAndIndexMillionsOfTokens()
}
~~~

Nếu đây là phép tính CPU-bound thuần túy, dùng `Dispatchers.Default` thích hợp hơn. IO được thiết kế với mục tiêu chờ I/O và có thể cho phép nhiều luồng hơn phục vụ blocking; nhồi phép tính nặng vào đó có thể làm tăng cạnh tranh CPU.

### 14.3. Đặt `withContext(IO)` ở toàn bộ ViewModel

~~~kotlin
viewModelScope.launch {
    withContext(Dispatchers.IO) {
        val text = repository.load()
        updateUiState(text)
    }
}
~~~

Đoạn này làm ViewModel phải biết chính sách dispatcher của repository và đưa cả việc điều phối UI vào IO dù không cần. Trong thiết kế tốt, repository chịu trách nhiệm main-safety của lời gọi blocking; ViewModel cập nhật state sau khi chờ kết quả.

### 14.4. Bọc `Retrofit suspend` hoặc `Room suspend` trong IO theo thói quen

Nếu thư viện đã điều phối bất đồng bộ, thêm `withContext(IO)` thường không giúp mạng nhanh hơn. Phần xử lý bổ sung mới là nơi cần đánh giá việc chuyển context.

### 14.5. Dùng `Thread.sleep()` để “đợi bất đồng bộ”

`Thread.sleep()` chặn luồng. Nếu chỉ cần trì hoãn coroutine, dùng `delay()`, là thao tác suspending hợp tác cancellation:

~~~kotlin
delay(500) // Không giữ một thread bận chỉ để chờ.
~~~

`delay()` không giải quyết việc chờ kết quả HTTP hoặc I/O; hãy dùng API bất đồng bộ/suspending thực sự.

### 14.6. Nuốt cancellation bằng `catch (Exception)` hoặc `runCatching`

`CancellationException` có thể bị bắt bởi các cơ chế bắt exception tổng quát. Cần cho cancellation lan truyền; đừng trả về “lỗi mạng” khi tác vụ chỉ bị hủy do người dùng rời màn hình.

### 14.7. Tin rằng chuyển sang IO tự xử lý timeout

Một lời gọi blocking có thể tiếp tục chiếm luồng dù coroutine đã bị hủy. Nếu SDK có API cancel, timeout ở transport hoặc cơ chế bất đồng bộ, hãy sử dụng đúng hợp đồng của nó.

### 14.8. Gọi `runBlocking` trên main thread

`runBlocking` chặn luồng gọi cho tới khi block coroutine hoàn thành. Không dùng nó để “đổi hàm suspend thành đồng bộ” trong callback UI Android. Trong code ứng dụng, ưu tiên `viewModelScope.launch`, `lifecycleScope.launch` và API suspend phù hợp.

### 14.9. Tạo `CoroutineScope(Dispatchers.IO)` tùy ý rồi bỏ quên

Scope độc lập cần được quản lý vòng đời và cancellation. Với màn hình dùng `viewModelScope`; với công việc bền vững dùng WorkManager. Chuyển context không phải lý do tạo scope toàn cục mới.

## 15. Đo và kiểm thử: xác minh hiệu quả thật

Một bản sửa chỉ đáng tin khi xác định được thao tác blocking không còn làm chậm main thread và dữ liệu vẫn đúng sau cancellation hoặc lỗi.

### 15.1. Tình huống kiểm thử

| Tình huống | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Đọc tệp lớn | Mở tài liệu đã lưu có kích thước đủ lớn để lộ chậm | Cuộn/chạm UI vẫn phản hồi trong lúc I/O |
| I/O thất bại | Tệp không tồn tại, thiếu quyền truy cập hoặc lỗi đọc | Giao diện phát `Error` phù hợp, không crash vì exception chưa xử lý |
| Mở liên tiếp hai bài | Chọn bài A rồi nhanh chóng chọn bài B | Kết quả B không bị ghi đè bởi yêu cầu cũ |
| Rời màn hình khi đang tải | Điều hướng hoặc hủy scope | Không cập nhật UI bằng kết quả lỗi thời; xử lý tài nguyên đúng |
| Xử lý dữ liệu nặng | Tạo bộ dữ liệu đủ lớn, chạy `Default` | Tác vụ không chiếm main thread; có thể hủy theo cơ chế hợp tác |
| Đồng bộ ngoại tuyến | Tắt mạng và yêu cầu đồng bộ | Dữ liệu lưu Room vẫn nguyên; WorkManager retry theo chính sách khi phù hợp |
| Nhiều yêu cầu đồng thời | Phát sinh số lượng yêu cầu hợp lý theo nghiệp vụ | Không làm cạn tài nguyên, không vượt giới hạn kết nối của dịch vụ |
| Thiết bị RAM thấp | Mở nội dung lớn trên thiết bị thật/giả lập phù hợp | Không phát sinh OOM từ việc đọc toàn bộ vào bộ nhớ |

### 15.2. Dùng công cụ Android để quan sát main thread

- **Android Studio Profiler / System Trace** giúp xem luồng thực thi, công việc kéo dài và hiện tượng giật khung hình.
- **StrictMode** có thể hỗ trợ phát hiện một số thao tác đĩa/mạng trên main thread trong cấu hình phát triển. Nó không phát hiện mọi nguyên nhân gây giật và không thay thế profiler.
- **Macrobenchmark** và các phép đo trên thiết bị có thể xác minh tác động đến thời gian khởi động và tương tác quan trọng. Đo lại trong điều kiện tương đương trước/sau thay đổi.
- **Log có thời gian** có thể chỉ ra bước chậm, nhưng không đủ để khẳng định một API blocking đã trở thành non-blocking.

Chỉ in tên luồng ở hai đầu `withContext` không phải bằng chứng hiệu năng: dispatcher được phép tái sử dụng luồng, và vấn đề chính là **main thread còn bị chiếm bởi công việc nặng không**.

### 15.3. Kiểm thử coroutine với dispatcher inject

Thay vì phụ thuộc cứng vào `Dispatchers.IO`, lớp repository ở mục 6 nhận dispatcher:

~~~kotlin
class LessonFileDataSource(
    private val ioDispatcher: CoroutineDispatcher
) {
    suspend fun readLesson(file: File): String =
        withContext(ioDispatcher) {
            file.readText()
        }
}
~~~

Trong unit test, có thể truyền một test dispatcher từ `kotlinx-coroutines-test` để kiểm soát việc lập lịch coroutine. Ví dụ:

~~~kotlin
@Test
fun loadLessonReturnsContents() = runTest {
    val testFile = createTemporaryLessonFile("Nội dung bài học")
    val source = LessonFileDataSource(
        ioDispatcher = StandardTestDispatcher(testScheduler)
    )

    val actual = source.readLesson(testFile)

    assertEquals("Nội dung bài học", actual)
}
~~~

Đoạn test minh họa cần import `Test`, `assertEquals`, các API coroutines-test và hàm fixture `createTemporaryLessonFile()`. Đối với test dùng I/O file thật, cần tạo/dọn tệp trong thư mục test phù hợp.

**Giới hạn của test này:** dispatcher giả lập giúp kiểm tra trình tự/cancellation của coroutine, nhưng không tái hiện đầy đủ độ chậm ổ đĩa hoặc lỗi phân phối thread trên thiết bị. Để kiểm chứng main-safety với API blocking, vẫn cần instrumentation/performance test trên Android và có thể dùng fake chặn có kiểm soát để quan sát việc main thread có còn đáp ứng.

### 15.4. Kiểm tra các nhánh exception

Nên có test cho:

1. Trả về dữ liệu đúng khi I/O thành công.
2. Exception I/O được chuyển thành lỗi nghiệp vụ đúng cách.
3. `CancellationException` không bị chuyển thành thành công hoặc lỗi nghiệp vụ giả.
4. Kết quả một yêu cầu cũ không ghi đè yêu cầu mới sau khi hủy.
5. Tác vụ CPU dài có điểm kiểm tra cancellation nếu thiết kế yêu cầu.

Không cần viết test chỉ để xác nhận mã chứa từ khóa `withContext`; hãy kiểm tra **hành vi** mà người dùng và hệ thống cần.

## 16. Bài thực hành: sửa màn hình đọc bài học bị đứng

**Bối cảnh giả định.** Ứng dụng học tập Kotlin/Compose có nút “Mở bài đã tải”. Người dùng bấm nút, ViewModel đọc tệp Markdown để hiển thị. Bài học lớn làm màn hình đứng vài giây. Sau đó ứng dụng tính chỉ số tiến độ từ danh sách hàng chục nghìn sự kiện; tiến độ được lưu bằng Room suspend DAO. Khi có mạng, WorkManager gửi tiến độ chờ đồng bộ.

Mã ban đầu:

~~~kotlin
class LessonRepository(
    private val dao: LessonDao
) {
    suspend fun openLesson(file: File): String =
        file.readText()

    suspend fun calculateProgress(
        events: List<ProgressEvent>
    ): ProgressReport =
        expensiveProgressCalculation(events)

    suspend fun saveProgress(progress: ProgressEntity) {
        dao.insert(progress)
    }
}
~~~

`ProgressEvent`, `ProgressReport`, `ProgressEntity`, `expensiveProgressCalculation()` và `LessonDao.insert()` trong ví dụ là kiểu/hàm do dự án định nghĩa. `insert` được giả định là một hàm DAO `suspend`.

**Nhiệm vụ:**

1. Chỉ ra lời gọi nào có thể chặn main thread, lời gọi nào chủ yếu dùng CPU và lời gọi nào có thể đã được Room điều phối đúng.
2. Đặt `withContext` vào tầng thích hợp; chọn dispatcher cho từng phần dựa trên bản chất công việc.
3. Inject dispatcher để repository có thể kiểm thử.
4. Giải thích vì sao ViewModel có thể gọi ba hàm của repository từ `viewModelScope.launch` mà không cần chuyển toàn bộ scope sang IO.
5. Nêu cách ngăn coroutine bị hủy vẫn cập nhật nội dung cũ vào UI.
6. Xây dựng ít nhất bốn ca kiểm thử, gồm hủy thao tác và lỗi I/O.
7. Trả lời: có cần bao quanh `dao.insert(progress)` bằng `withContext(Dispatchers.IO)` chỉ vì đó là truy vấn database không?

### Tự đối chiếu

Một phương án triển khai:

~~~kotlin
class LessonRepository(
    private val dao: LessonDao,
    private val ioDispatcher: CoroutineDispatcher,
    private val defaultDispatcher: CoroutineDispatcher
) {
    suspend fun openLesson(file: File): String =
        withContext(ioDispatcher) {
            file.readText()
        }

    suspend fun calculateProgress(
        events: List<ProgressEvent>
    ): ProgressReport = withContext(defaultDispatcher) {
        expensiveProgressCalculation(events)
    }

    suspend fun saveProgress(progress: ProgressEntity) {
        dao.insert(progress)
    }
}
~~~

- `openLesson()` chuyển lời gọi đọc tệp đồng bộ sang dispatcher dành cho I/O chặn.
- `calculateProgress()` chuyển phần tính toán nặng sang dispatcher CPU. Nếu có vòng lặp dài, nên cho phép cancellation hợp tác.
- `saveProgress()` sử dụng DAO suspend của Room; không cần tự bọc IO theo thói quen.
- Trong ViewModel, `viewModelScope.launch` có thể gọi cả ba API main-safe; mỗi API chịu trách nhiệm với phần công việc riêng.
- Khi mở một bài mới, hủy yêu cầu mở bài cũ và bảo đảm chỉ kết quả của yêu cầu hiện hành được phép hiện ra theo thiết kế của app.
- Không biến lỗi/hủy thành dữ liệu trống nếu như vậy gây nhầm với bài hợp lệ rỗng.

Nếu việc xử lý tiến độ trở nên rất lớn, lưu ý số lượng `ProgressEvent` được giữ trong bộ nhớ và xem xét xử lý theo lô hoặc query tổng hợp trong Room khi phù hợp. `withContext(Default)` giúp bố trí công việc CPU, **không tự giảm số byte cần lưu trữ**.

### Câu hỏi mở rộng

Một SDK đồng bộ cũ để gửi tiến độ có phương thức `uploadBlocking()`, không hỗ trợ hủy trực tiếp và đôi khi đợi mạng lâu. Đưa lời gọi vào `withContext(IO)` đã giải quyết phần nào? Bạn còn cần tìm hiểu timeout, hủy kết nối, giới hạn số yêu cầu đồng thời và idempotency ra sao trước khi dùng SDK này trong WorkManager?

## 17. Checklist áp dụng vào dự án

Trước khi đánh dấu hoàn thành một tính năng bất đồng bộ trong Android, hãy tự rà soát:

- [ ] Tôi đã xác định phần nào **blocking I/O**, phần nào là tính toán CPU và phần nào phải liên quan đến UI.
- [ ] Những API synchronous blocking không chạy trực tiếp trên main thread.
- [ ] Repository hoặc data source chịu trách nhiệm main-safety thay vì yêu cầu mọi người gọi tự chuyển dispatcher.
- [ ] API `suspend` của Room/Retrofit được dùng theo hợp đồng thư viện; không bọc IO máy móc.
- [ ] Tôi không nhầm `withContext` với việc chạy tác vụ độc lập hay tác vụ bền vững.
- [ ] Cancellation được truyền tiếp; các thao tác blocking có timeout/hủy riêng nếu cần.
- [ ] Công việc CPU lâu có khả năng hợp tác cancellation.
- [ ] `Flow` dùng `flowOn` đúng khi cần chuyển upstream; không phát `emit()` sai context.
- [ ] Dữ liệu quan trọng lưu trong Room; WorkManager quản lý đồng bộ nền khi phù hợp.
- [ ] Đã đo/kiểm tra trên thiết bị hoặc môi trường đại diện, bao gồm lỗi I/O và thao tác hủy.

## 18. Tài liệu tham khảo

- [Kotlin Coroutines — Coroutine context and dispatchers](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html): mô hình dispatcher, context và các kiểu chạy coroutine.
- [kotlinx.coroutines — withContext](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/with-context.html): hợp đồng, context và cancellation.
- [kotlinx.coroutines — Dispatchers.IO](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/-dispatchers/-i-o.html): dispatcher cho I/O chặn.
- [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cơ chế hủy có hợp tác và timeout.
- [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines): hướng dẫn coroutines và main-safety.
- [Android Developers — ViewModel and coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): scope theo lifecycle và ViewModel.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): quản lý trạng thái bất đồng bộ.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): API DAO suspend và Flow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có ràng buộc và retry.
- [Android Developers — Diagnose performance issues](https://developer.android.com/topic/performance): công cụ và hướng dẫn đo hiệu năng Android.

**Ghi nhớ:** `withContext` là cách *chạy một khối trong dispatcher phù hợp và chờ kết quả*, đồng thời giữ nó thuộc coroutine đang gọi. Hãy chuyển **I/O đồng bộ có khả năng chặn** sang `Dispatchers.IO`, chuyển **tính toán CPU thực sự nặng** sang `Dispatchers.Default` và để ViewModel/Compose tập trung điều phối trạng thái UI. Kiểm tra hợp đồng của Room, Retrofit và WorkManager trước khi thêm chuyển context; đo hiệu năng và bảo toàn cancellation để giải pháp đúng cả khi người dùng rời màn hình hoặc điều kiện mạng thay đổi.
