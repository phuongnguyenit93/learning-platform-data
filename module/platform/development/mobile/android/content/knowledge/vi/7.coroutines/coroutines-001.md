# Gọi và phối hợp tác vụ bất đồng bộ bằng hàm suspend

> **Học phần:** Coroutine  
> **Phạm vi:** Phát triển Android bằng Kotlin và Jetpack Compose. Bài tập trung vào cách gọi hàm `suspend`, tổ chức những tác vụ phụ thuộc hoặc độc lập, chuyển dispatcher, xử lý hủy và lỗi; ví dụ liên hệ với ViewModel, Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và chuẩn bị phát hành.

## 1. Bài toán: tải dữ liệu mà giao diện vẫn phản hồi

Trong màn hình khóa học, ứng dụng cần lấy **danh sách bài học** và **tiến độ học tập** để hiển thị. Cả hai thao tác có thể cần đọc Room hoặc gọi máy chủ. Nếu một callback UI trực tiếp chờ I/O đồng bộ, người dùng sẽ thấy ứng dụng khựng, thậm chí gặp tình trạng **Application Not Responding (ANR)**. Nếu tự tạo các thread rời rạc, lập trình viên còn phải phối hợp kết quả, báo lỗi và dọn dẹp khi người dùng rời màn hình.

Kotlin coroutine cho phép diễn đạt luồng xử lý theo thứ tự dễ đọc:

```kotlin
suspend fun loadOverview(repository: CourseRepository): Overview {
    val courses = repository.loadCourses()
    val progress = repository.loadProgress()
    return Overview(courses, progress)
}
```

Ở đây, `loadOverview` **gọi lần lượt** hai hàm suspend. Khi một hàm tạm dừng để đợi kết quả, coroutine có thể nhường thread cho công việc khác; điều này không bắt buộc tạo thread mới. Nếu hai lần tải độc lập, ta còn có thể chạy chúng **đồng thời** bằng `async` trong một scope có quản lý vòng đời.

Mục tiêu của bài: phân biệt **tạm dừng** với **chặn thread**, gọi hàm `suspend` đúng ngữ cảnh, phối hợp tác vụ tuần tự/song song, kiểm soát hủy và lỗi, rồi nối kết quả với state của ViewModel và giao diện Compose.

## 2. `suspend fun` có nghĩa gì?

Một hàm có từ khóa `suspend` có thể **tạm dừng coroutine đang gọi** và tiếp tục về sau. Tính chất này giúp viết mã bất đồng bộ theo cú pháp gần giống mã tuần tự.

```kotlin
import kotlinx.coroutines.delay

suspend fun fetchTitle(): String {
    delay(500) // Tạm dừng 500 ms; không chiếm thread chỉ để chờ.
    return "Kotlin trên Android"
}
```

`suspend` **không tự động** đồng nghĩa với:

- Chạy trên thread nền hoặc dispatcher I/O.
- Chạy đồng thời với hàm gọi.
- Hoàn thành trong một thời gian xác định.
- Có thể tiếp tục sau khi tiến trình ứng dụng bị hệ thống kết thúc.

Hàm suspend còn có thể thực thi đoạn mã đồng bộ tốn CPU. Nếu chạy đoạn đó trên `Dispatchers.Main` và không nhường quyền, UI vẫn bị chặn.

```kotlin
// Chỉ để minh họa một lỗi thiết kế:
suspend fun calculateSlowly(): Long {
    var sum = 0L
    repeat(20_000_000) { sum += it }
    return sum // Không có suspension point trong vòng lặp này.
}
```

Cần chuyển tính toán đáng kể sang `Dispatchers.Default`. Ngược lại, một API suspend đã dùng I/O bất đồng bộ hoặc được thư viện điều phối thread phù hợp không cần tự động bọc thêm `Dispatchers.IO`.

### So sánh ba khái niệm dễ nhầm

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| `suspend fun` | Khai báo một thao tác có thể tạm dừng khi được gọi trong coroutine. | `suspend fun loadCourses()` |
| Coroutine | Đơn vị công việc có thể tạm dừng và tiếp tục, thuộc một scope/Job. | `viewModelScope.launch { ... }` |
| Dispatcher | Quyết định thread hoặc nhóm thread thực thi một đoạn coroutine. | `Dispatchers.Main`, `IO`, `Default` |

Sự khác biệt này quan trọng khi chẩn đoán việc tải dữ liệu: thêm `suspend` vào chữ ký không tự chuyển một lời gọi mạng đồng bộ ra khỏi main thread.

## 3. Gọi hàm suspend từ đâu?

Hàm suspend thông thường được gọi từ **một hàm suspend khác** hoặc từ **khối coroutine** như `launch`, `async`, `withContext`. Không gọi trực tiếp hàm suspend từ một callback thông thường chỉ bằng cách thêm từ khóa vào chỗ gọi.

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

fun onRefreshClicked(scope: CoroutineScope) {
    scope.launch {
        val title = fetchTitle()
        println(title)
    }
}
```

Đoạn `scope.launch` khởi động coroutine con. `launch` trả về `Job` để theo dõi hoặc hủy; nó không trả về kết quả `String`. Nếu callback thuộc màn hình Android, nên sử dụng scope gắn với vòng đời phù hợp thay cho việc tạo scope không có chủ sở hữu.

**Một số scope thường gặp trên Android:**

| Nơi điều phối | Scope nên cân nhắc | Khi nào kết thúc? |
|---|---|---|
| ViewModel xử lý sự kiện và state màn hình | `viewModelScope` | Bị hủy khi ViewModel được `clear`. |
| `Activity`/`Fragment` | `lifecycleScope` | Theo vòng đời `LifecycleOwner`. |
| Tác vụ gắn với một composable | `LaunchedEffect` | Bị hủy khi effect rời composition hoặc khóa thay đổi. |
| Hành động UI cần khởi chạy từ callback Compose | `rememberCoroutineScope()` | Bị hủy khi scope rời composition. |
| Công việc nền được lên lịch bền vững | `CoroutineWorker.doWork()` | WorkManager điều phối vòng đời và xử lý dừng/hủy công việc. |

Không sử dụng `GlobalScope.launch` như lựa chọn mặc định cho yêu cầu của màn hình: công việc mất mối quan hệ rõ ràng với vòng đời người gọi, dễ tồn tại quá nhu cầu và khó quản lý lỗi.

### Vì sao `runBlocking` không phù hợp trong callback Android?

`runBlocking` tạo cầu nối từ mã đồng bộ sang coroutine bằng cách **chặn thread gọi** đến khi khối hoàn tất. Nó hữu ích ở một số điểm vào đồng bộ ngoài Android UI hoặc ví dụ đơn giản, nhưng gọi `runBlocking { ... }` từ `onClick` hay main thread có thể làm đứng giao diện. Với ViewModel và Compose, dùng scope vòng đời tương ứng.

## 4. Gọi tuần tự khi tác vụ phụ thuộc nhau

Nếu phải có **mã bài học** trước khi tải nội dung bài, các bước có quan hệ phụ thuộc nên gọi tuần tự:

```kotlin
interface LessonRepository {
    suspend fun findLessonId(slug: String): Long?
    suspend fun loadLesson(id: Long): Lesson?
}

data class Lesson(val id: Long, val title: String)

suspend fun openLesson(
    repository: LessonRepository,
    slug: String
): Lesson? {
    val id = repository.findLessonId(slug) ?: return null
    return repository.loadLesson(id)
}
```

Lời gọi `loadLesson(id)` chỉ bắt đầu sau khi `findLessonId(slug)` hoàn tất với một ID hợp lệ. Cả hai hàm suspend vẫn nằm trong **cùng luồng logic**; không cần `async` vì bước sau phụ thuộc kết quả bước trước.

```mermaid
flowchart LR
    A["Nhận slug"] --> B["findLessonId(slug)"]
    B --> C{"Có ID?"}
    C -->|Không| D["Trả null"]
    C -->|Có| E["loadLesson(id)"]
    E --> F["Trả Lesson?"]
```

Khi một bước thất bại, nên quyết định rõ có trả trạng thái thiếu dữ liệu, ném lỗi để tầng gọi xử lý hay áp dụng chính sách thử lại. Không tự động biến mọi lỗi mạng thành `null`, vì `null` có thể mang ý nghĩa “không tìm thấy”.

## 5. Chạy đồng thời các tác vụ độc lập với `coroutineScope` và `async`

Giả sử một màn hình cần tải **danh sách khóa học** và **tiến độ cá nhân** từ hai nguồn độc lập. Khi không cần kết quả của nhau, có thể khởi động cùng lúc:

```kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

data class Course(val id: Long, val name: String)
data class Progress(val completed: Int, val total: Int)
data class Overview(
    val courses: List<Course>,
    val progress: Progress
)

interface CourseRepository {
    suspend fun loadCourses(): List<Course>
    suspend fun loadProgress(): Progress
}

suspend fun loadOverviewInParallel(
    repository: CourseRepository
): Overview = coroutineScope {
    val coursesDeferred = async { repository.loadCourses() }
    val progressDeferred = async { repository.loadProgress() }

    Overview(
        courses = coursesDeferred.await(),
        progress = progressDeferred.await()
    )
}
```

Ở ví dụ này:

1. `coroutineScope` cung cấp **structured concurrency**: các coroutine con thuộc scope và scope không trả về trước khi công việc con hoàn tất.
2. Hai `async { ... }` được **khởi động** (theo lịch dispatcher); mỗi lời gọi trả về `Deferred<T>`.
3. `await()` **tạm dừng coroutine gọi** cho đến khi có kết quả hoặc ngoại lệ; nó không chặn thread như `Thread.join()`.
4. Nếu một coroutine con của `coroutineScope` thất bại bằng ngoại lệ không phải hủy thông thường, scope hủy các công việc anh em và báo lỗi lên người gọi.

Không có bảo đảm rằng hai công việc dùng hai thread riêng biệt. Lợi ích của `async` là cho phép **chồng lấp thời gian chờ** khi các thao tác hỗ trợ bất đồng bộ và dispatcher có năng lực xử lý tương ứng.

### Tuần tự hay đồng thời nhanh hơn?

Giả sử `loadCourses()` chờ khoảng 700 ms và `loadProgress()` chờ khoảng 500 ms, cả hai độc lập, chưa tính chi phí khác:

| Cách phối hợp | Thời gian chờ lý tưởng | Vì sao |
|---|---:|---|
| Gọi tuần tự | Xấp xỉ 1.200 ms | Phải đợi bước đầu xong mới bắt đầu bước sau. |
| Hai `async` rồi `await` | Xấp xỉ 700 ms | Hai khoảng chờ có thể chồng lên nhau. |

Đây là **giả định minh họa**, không phải số đo thực tế. Độ trễ máy chủ, giới hạn kết nối, chi phí thread, cơ chế khóa cơ sở dữ liệu và số lượng tác vụ có thể khiến lợi ích khác đi. Đừng dùng `async` cho tác vụ vốn phụ thuộc nhau hoặc khởi động hàng nghìn thao tác không có giới hạn.

### Những lỗi phối hợp thường gặp

```kotlin
// Gọi hai hàm trực tiếp: tuần tự, dù chúng đều là suspend.
val a = repository.loadCourses()
val b = repository.loadProgress()

// Lỗi thiết kế: chờ ngay sau async đầu tiên => hầu như tuần tự.
val first = async { repository.loadCourses() }.await()
val second = async { repository.loadProgress() }.await()
```

Đoạn thứ hai chỉ hợp lệ **bên trong một `CoroutineScope`**; nó minh họa sai lầm về trình tự `await`: chờ task đầu trước khi tạo task thứ hai thì không có sự chồng lấp. Muốn chạy đồng thời, hãy **tạo cả hai `Deferred` trước**, rồi mới chờ.

Nếu cần xử lý danh sách tác vụ với số lượng vừa phải, `awaitAll()` có thể đợi nhiều `Deferred`:

```kotlin
import kotlinx.coroutines.awaitAll

suspend fun loadTitles(ids: List<Long>, repository: TitleRepository): List<String> =
    coroutineScope {
        ids.map { id -> async { repository.loadTitle(id) } }.awaitAll()
    }

interface TitleRepository {
    suspend fun loadTitle(id: Long): String
}
```

Với đầu vào lớn, phải cân nhắc **giới hạn số lượng yêu cầu đồng thời**, phân trang hoặc batch; `map { async { ... } }` tạo một coroutine cho mỗi phần tử. Đồng thời cũng không phải lý do để gọi hàng loạt mạng không giới hạn.

## 6. `launch`, `async`, `withContext` và `coroutineScope` khác nhau thế nào?

| Công cụ | Giá trị trả về | Cách dùng chủ yếu |
|---|---|---|
| `launch { ... }` | `Job` | Khởi chạy công việc không cần trả một giá trị qua `await`. |
| `async { ... }` | `Deferred<T>` | Khởi chạy công việc có kết quả để chờ bằng `await()`. |
| `withContext(dispatcher) { ... }` | `T` | Chuyển ngữ cảnh thực thi cho một khối rồi chờ kết quả. |
| `coroutineScope { ... }` | `T` | Nhóm các coroutine con thành một công việc có vòng đời chung. |
| `supervisorScope { ... }` | `T` | Tổ chức các con mà lỗi của một con không tự động hủy các con còn lại. |

`launch` và `async` là phần mở rộng trên `CoroutineScope`. `withContext`, `coroutineScope` và `supervisorScope` là các hàm suspend nên có thể sử dụng khi bạn đã ở trong một hàm suspend.

**Chọn theo mục đích:** cập nhật trạng thái ViewModel từ một sự kiện UI thường dùng `viewModelScope.launch`; chuyển đoạn phân tích dữ liệu sang CPU pool dùng `withContext(Dispatchers.Default)`; tải song song hai nguồn độc lập dùng `coroutineScope + async`. Tất cả đều phải xử lý đúng hủy và lỗi.

## 7. Chuyển dispatcher cho công việc có thể chặn

Coroutine có thể **tạm dừng**, nhưng thư viện vẫn có thể cung cấp API đồng bộ **chặn thread**. Chọn dispatcher theo bản chất đoạn mã:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

suspend fun readLegacyText(file: File): String =
    withContext(Dispatchers.IO) {
        file.readText() // API đồng bộ có thể chặn thread.
    }

suspend fun countKeywords(text: String, keyword: String): Int =
    withContext(Dispatchers.Default) {
        text.lineSequence().count { line ->
            keyword.isNotEmpty() && line.contains(keyword, ignoreCase = true)
        }
    }
```

- `Dispatchers.Main`: tiếp nhận callback và điều phối state giao diện; tránh I/O chặn hoặc tính toán dài.
- `Dispatchers.IO`: dành cho các tác vụ I/O đồng bộ có thể chặn, chẳng hạn đọc file legacy hoặc gọi API chặn.
- `Dispatchers.Default`: cho phép tính toán CPU đáng kể ngoài main thread.

Ví dụ phối hợp:

```kotlin
suspend fun countKeywordsInFile(file: File, keyword: String): Int {
    val text = readLegacyText(file)
    return countKeywords(text, keyword)
}
```

Hai bước trên **tuần tự** vì cần đọc nội dung trước khi đếm. Sau `withContext`, coroutine tiếp tục trên ngữ cảnh gọi ban đầu nếu chưa bị hủy. Chuyển dispatcher không đồng nghĩa tạo tiến trình mới.

**Room và API mạng suspend:** DAO `suspend` của Room có cơ chế thực thi query riêng phù hợp; nhiều client mạng dùng API suspend bất đồng bộ cũng tự xử lý chờ I/O. Không áp dụng `withContext(IO)` một cách máy móc cho mọi lời gọi đã là suspend; kiểm tra hợp đồng của từng thư viện.

## 8. Structured concurrency và quản lý vòng đời

Một nhóm tác vụ nên có quan hệ cha–con rõ ràng:

```mermaid
flowchart TD
    A["viewModelScope / Job cha"] --> B["launch tải màn hình"]
    B --> C["coroutineScope"]
    C --> D["async tải khóa học"]
    C --> E["async tải tiến độ"]
    D --> F["await kết quả"]
    E --> F
    F --> G["Cập nhật UI state"]
```

Khi ViewModel bị xóa, `viewModelScope` bị hủy, kéo theo những coroutine con còn hoạt động theo cơ chế hủy có cấu trúc. Khi một tác vụ thất bại trong `coroutineScope`, các tác vụ còn lại thuộc scope cũng bị hủy để tránh cập nhật dữ liệu không nhất quán.

Vì thế, nên tránh mẫu khởi chạy một `CoroutineScope(Dispatchers.IO).launch` mới không quản lý trong mỗi lần nhấn nút: nó tách công việc khỏi vòng đời màn hình và khiến lỗi/hủy khó dự đoán.

**Hủy coroutine là hợp tác (cooperative):** các suspension point như `delay` thường phản hồi việc hủy; một vòng lặp CPU dài không có suspension point có thể tiếp tục chạy dù đã yêu cầu hủy. Cần kiểm tra trạng thái hủy tại các đoạn lặp thích hợp.

## 9. Hủy đúng cách, tránh cập nhật kết quả cũ

Trong màn hình tìm kiếm, người dùng gõ nhanh nhiều từ khóa. Nếu yêu cầu mới bắt đầu, thường cần hủy yêu cầu cũ và chỉ hiển thị kết quả hiện hành.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

interface SearchRepository {
    suspend fun search(query: String): List<Course>
}

sealed interface SearchState {
    object Idle : SearchState
    object Loading : SearchState
    data class Ready(val courses: List<Course>) : SearchState
    data class Error(val message: String) : SearchState
}

class SearchViewModel(private val repository: SearchRepository) : ViewModel() {
    private val _state = MutableStateFlow<SearchState>(SearchState.Idle)
    val state = _state.asStateFlow()
    private var searchJob: Job? = null

    fun search(query: String) {
        searchJob?.cancel() // Yêu cầu cũ không còn cần thiết.
        searchJob = viewModelScope.launch {
            _state.value = SearchState.Loading
            try {
                val results = repository.search(query.trim())
                _state.value = SearchState.Ready(results)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                _state.value = SearchState.Error("Không thể tìm kiếm lúc này")
            }
        }
    }
}
```

Điểm cần nhớ: `cancel()` gửi **yêu cầu hủy**, không cưỡng bức dừng mọi lệnh đang chặn. Repository và thư viện bên dưới cần hỗ trợ hủy hợp tác để phương pháp này hiệu quả. Với các kết quả có thể về không đúng thứ tự từ API không hỗ trợ hủy, có thể bổ sung **mã phiên yêu cầu** để bỏ qua kết quả cũ.

Với tính toán CPU dài, kiểm tra hủy định kỳ:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext

suspend fun computeScores(items: List<Int>): Long =
    withContext(Dispatchers.Default) {
        var total = 0L
        for ((index, value) in items.withIndex()) {
            if (index % 512 == 0) ensureActive()
            total += value.toLong() * value
        }
        total
    }
```

`ensureActive()` ném `CancellationException` khi coroutine đã bị hủy. Không bắt rồi “nuốt” ngoại lệ này chỉ để trả kết quả thành công.

## 10. Xử lý ngoại lệ, lỗi một nhánh và `supervisorScope`

### Khi mọi kết quả đều bắt buộc

Trong `loadOverviewInParallel`, cả khóa học lẫn tiến độ đều là dữ liệu cần thiết. Nếu một tác vụ thất bại, để lỗi lan lên người gọi và hủy công việc anh em là hành vi hợp lý. ViewModel bắt lỗi để phát một `Error` cho UI, nhưng phải ném lại `CancellationException`.

```kotlin
suspend fun loadOrExplain(repository: CourseRepository): Overview {
    return try {
        loadOverviewInParallel(repository)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (failure: Exception) {
        // Tùy ứng dụng: ghi log an toàn, biến thành domain error hoặc ném tiếp.
        throw IllegalStateException("Tải tổng quan thất bại", failure)
    }
}
```

Không nên dùng `runCatching { ... }.getOrNull()` bừa bãi quanh hàm suspend: `runCatching` bắt cả `CancellationException`, dễ vô tình che giấu tín hiệu hủy. Nếu chọn `runCatching`, phải xử lý riêng việc hủy.

### Khi một kết quả là tùy chọn

Giả sử **nội dung chính** là bắt buộc, còn **gợi ý học thêm** có thể bị lỗi mà màn hình vẫn dùng được. `supervisorScope` cho phép một child thất bại mà không tự động hủy child khác:

```kotlin
import kotlinx.coroutines.supervisorScope

data class LearningPage(
    val courses: List<Course>,
    val suggestions: List<String>
)

interface LearningRepository {
    suspend fun loadCourses(): List<Course>
    suspend fun loadSuggestions(): List<String>
}

suspend fun loadLearningPage(repository: LearningRepository): LearningPage =
    supervisorScope {
        val courses = async { repository.loadCourses() }
        val suggestions = async { repository.loadSuggestions() }

        val mainCourses = courses.await() // Dữ liệu bắt buộc: lỗi thì báo lỗi.
        val extras = try {
            suggestions.await()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (failure: Exception) {
            emptyList() // Gợi ý là tùy chọn; có thể dùng dữ liệu mặc định.
        }
        LearningPage(mainCourses, extras)
    }
```

`supervisorScope` **không tự động xử lý ngoại lệ**: ở ví dụ trên, lỗi của `suggestions` vẫn được nhận ở `await()` và xử lý có chủ đích. Nếu `courses.await()` thất bại, toàn bộ hàm vẫn thất bại và công việc thuộc scope bị kết thúc/hủy phù hợp. Đây không phải lựa chọn mặc định cho hai dữ liệu bắt buộc phải nhất quán.

### Phân loại lỗi theo quyết định tiếp theo

| Tình huống | Xử lý thường phù hợp |
|---|---|
| Người dùng rời màn hình, ViewModel bị xóa | Để cancellation lan truyền, không hiển thị lỗi giả. |
| HTTP/network tạm lỗi khi đang mở màn hình | Hiển thị lỗi và cho người dùng thử lại; cân nhắc chính sách retry giới hạn. |
| Dữ liệu không tồn tại trong Room | Trả kiểu nullable/kết quả miền rõ nghĩa, hiển thị trạng thái không tìm thấy. |
| Gợi ý tùy chọn không tải được | Có thể trả danh sách rỗng, nếu nghiệp vụ chấp nhận. |
| Cần đồng bộ dữ liệu ngay cả khi người dùng rời màn hình | Lưu thông tin cần đồng bộ và dùng WorkManager khi phù hợp. |

## 11. Giới hạn thời gian chờ: `withTimeout` và `withTimeoutOrNull`

Khi một thao tác cần ngân sách thời gian, coroutine có thể dùng timeout:

```kotlin
import kotlinx.coroutines.withTimeoutOrNull

suspend fun loadSuggestionsQuickly(
    repository: LearningRepository
): List<String> {
    return withTimeoutOrNull(2_000L) {
        repository.loadSuggestions()
    } ?: emptyList()
}
```

`withTimeoutOrNull` trả về `null` khi khối của nó quá thời gian cho phép; `withTimeout` ném `TimeoutCancellationException`. Cả hai dựa trên **hủy hợp tác**, nên không thể cưỡng bức chấm dứt một lời gọi đồng bộ bị treo mà không kiểm tra hủy. Nếu bản thân API có thể trả `null`, nên dùng kiểu kết quả rõ nghĩa để phân biệt **timeout** với **không có dữ liệu**.

Không đặt timeout quá ngắn theo cảm giác. Trong kiểm thử thiết bị thật, cần xem mạng chậm, quá trình khôi phục sau offline và hành vi retry của thư viện.

## 12. Tích hợp với ViewModel, StateFlow và Compose

Đoạn ViewModel bên dưới dùng `loadOverviewInParallel` đã định nghĩa ở mục 5. Giả sử `CourseRepository` được cung cấp qua cơ chế khởi tạo hoặc dependency injection của dự án:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface OverviewUiState {
    object Loading : OverviewUiState
    data class Success(val data: Overview) : OverviewUiState
    data class Error(val message: String) : OverviewUiState
}

class OverviewViewModel(
    private val repository: CourseRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow<OverviewUiState>(OverviewUiState.Loading)
    val uiState = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.value = OverviewUiState.Loading
            try {
                val overview = loadOverviewInParallel(repository)
                _uiState.value = OverviewUiState.Success(overview)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                _uiState.value = OverviewUiState.Error("Tải tổng quan thất bại")
            }
        }
    }
}
```

Ví dụ màn hình Compose dưới đây giả định project có Material 3, `lifecycle-runtime-compose` và instance ViewModel được tầng ngoài cấp; các import giao diện được lược bỏ:

```kotlin
@Composable
fun OverviewScreen(vm: OverviewViewModel) {
    val state by vm.uiState.collectAsStateWithLifecycle()

    Column {
        Button(onClick = vm::refresh) {
            Text("Tải lại")
        }
        when (val current = state) {
            OverviewUiState.Loading -> CircularProgressIndicator()
            is OverviewUiState.Error -> Text(current.message)
            is OverviewUiState.Success -> {
                Text("Số khóa học: " + current.data.courses.size)
                Text("Đã hoàn tất: " + current.data.progress.completed)
            }
        }
    }
}
```

Luồng thực thi:

1. ViewModel khởi chạy coroutine trong `viewModelScope`, theo cấu hình thông thường thực thi phần điều phối trên Main.
2. `loadOverviewInParallel` tạo hai coroutine con trong `coroutineScope` và chờ kết quả.
3. Trong thời gian các API suspend chờ I/O, main thread vẫn có cơ hội xử lý sự kiện và dựng frame.
4. Khi dữ liệu sẵn sàng, ViewModel cập nhật `StateFlow`; Compose quan sát và vẽ giao diện theo trạng thái mới.

**Lưu ý về nhấn Tải lại liên tục:** ví dụ tối giản trên cho phép nhiều `refresh()` chạy cùng lúc, khiến kết quả cũ có thể đến sau kết quả mới. Với sản phẩm thực tế, nên có một `Job` để hủy lần tải trước hoặc triển khai luồng yêu cầu có chính sách “chỉ lấy kết quả mới nhất” tương tự mục 9.

Không gọi một hàm tải dữ liệu trực tiếp trong thân `@Composable` ở mỗi lần recomposition. Nếu cần tác vụ gắn với sự xuất hiện hoặc sự thay đổi khóa của composable, dùng `LaunchedEffect(key)`; nếu phục vụ trạng thái màn hình lâu hơn, thường dùng ViewModel.

## 13. Liên hệ với Room và dữ liệu offline-first

Room hỗ trợ DAO suspend cho các thao tác dữ liệu cần kết quả đơn:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val body: String,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findById(id: Long): NoteEntity?

    @Upsert
    suspend fun save(note: NoteEntity)
}
```

Một repository có thể thực hiện hai bước **phụ thuộc**: lưu thay đổi vào Room rồi lên lịch đồng bộ. Về mặt thiết kế, phải lưu trạng thái đủ bền vững để sau khi tiến trình chết vẫn biết bản ghi nào cần đồng bộ.

```kotlin
interface NotesRepository {
    suspend fun saveLocally(note: NoteEntity)
    suspend fun scheduleSync()
}

suspend fun saveNoteOfflineFirst(
    repository: NotesRepository,
    note: NoteEntity
) {
    repository.saveLocally(note.copy(pendingSync = true))
    repository.scheduleSync()
}
```

Đoạn mã này minh họa **thứ tự thao tác**. Tính bền vững thực sự đòi hỏi repository triển khai lưu và lên lịch có cơ chế phục hồi nếu ứng dụng bị kết thúc giữa hai bước; ví dụ dựa trên cờ `pendingSync` trong Room và lập lịch đồng bộ lại khi phù hợp. Không giả định rằng hai thao tác suspend liên tiếp tạo thành một giao dịch nguyên tử xuyên Room và WorkManager.

Nếu UI cần quan sát thay đổi liên tục trong Room, DAO có thể trả `Flow<List<NoteEntity>>` thay vì chỉ một kết quả suspend. `Flow` là luồng phát nhiều giá trị; `suspend fun` thường trả một kết quả sau khi hoàn tất. Có thể thu thập Flow trong coroutine của tầng phù hợp hoặc chuyển thành StateFlow cho màn hình.

## 14. Công việc nền với `CoroutineWorker`: thời gian sống khác ViewModel

`viewModelScope` phù hợp với công việc phục vụ màn hình. Khi cần đồng bộ được lên lịch, có ràng buộc mạng và có thể tiếp tục được tổ chức sau khi người dùng rời UI, **WorkManager** phù hợp hơn. `CoroutineWorker` cung cấp `suspend fun doWork()` để gọi các hàm suspend trong repository.

Đoạn sau là **phần thân minh họa** của `CoroutineWorker.doWork` (giả sử worker được cấp repository qua một `WorkerFactory` hoặc cơ chế DI thích hợp):

```kotlin
// Bên trong một CoroutineWorker đã được cấu hình đúng:
override suspend fun doWork(): Result {
    return try {
        repository.syncPendingNotes() // suspend, idempotent nếu có retry.
        Result.success()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (network: java.io.IOException) {
        Result.retry() // Lỗi tạm thời; WorkManager quản lý lịch retry.
    } catch (invalidInput: IllegalArgumentException) {
        Result.failure() // Lỗi đầu vào không khắc phục bằng cùng dữ liệu.
    }
}
```

Không phải mọi `Exception` đều nên `Result.retry()`: lỗi xác thực, dữ liệu sai hoặc logic sai có thể cần xử lý khác. Với đồng bộ offline, cần idempotency, lưu trạng thái hàng đợi trong Room, ràng buộc kết nối phù hợp và chính sách thử lại. Việc dùng coroutine **không thay thế** các bảo đảm này.

Mặt khác, WorkManager không hứa chạy tức thì hoặc đúng một thời điểm tuyệt đối. `CoroutineWorker` có hỗ trợ hủy khi công việc bị dừng, song đoạn mã có lời gọi blocking hoặc thư viện không hỗ trợ hủy vẫn cần được thiết kế cẩn thận.

## 15. Kiểm thử và quan sát coroutine

Trong module Android, có thể kiểm tra tác vụ suspend ở hai lớp:

**Kiểm thử logic Kotlin:** Với thư viện `kotlinx-coroutines-test`, dùng `runTest` để kiểm tra hàm suspend và điều khiển thời gian ảo đối với `delay` khi thích hợp.

```kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class TitleTest {
    @Test
    fun loadsTitle() = runTest {
        suspend fun load() : String {
            delay(1_000)
            return "Android"
        }
        assertEquals("Android", load())
    }
}
```

Nếu kiểm thử ViewModel có `Dispatchers.Main`, cần cấu hình dispatcher kiểm thử phù hợp trước khi chạy; `runTest` không tự thay thế Main trong mọi môi trường JVM. Các dispatcher được tạo bên ngoài môi trường kiểm thử và các API I/O thật cũng không nhất thiết dùng cùng đồng hồ ảo.

**Kiểm thử Android trên thiết bị/emulator:** Bấm tải lại, chuyển màn hình, xoay thiết bị, tắt mạng và khôi phục mạng. Quan sát Logcat, Android Studio Profiler và các trạng thái Loading/Success/Error; xác nhận main thread không bị chặn, coroutine bị hủy khi đúng vòng đời và kết quả cũ không ghi đè mới. Với WorkManager, kiểm tra cả ràng buộc mạng, retry và khôi phục dữ liệu khi tiến trình bị kết thúc. Không suy luận hành vi khi process death chỉ từ việc xoay màn hình.

Để theo dõi thời gian, nên đo riêng độ trễ API, thời gian tính toán và thời gian cập nhật giao diện. Kết quả tải song song nhanh hơn hay chậm hơn phải được kiểm chứng trên cấu hình thực tế, không chỉ dựa trên sơ đồ.

## 16. Các lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| `Suspend function ... should be called only from a coroutine...` | Gọi hàm suspend từ callback thường không có coroutine. | Dùng `viewModelScope.launch`, `LaunchedEffect` hoặc gọi từ suspend khác. |
| UI vẫn giật dù dùng `suspend` | Có phép tính lớn hoặc API blocking chạy trên Main. | Phân loại CPU/I/O; chuyển phần blocking bằng `withContext(Default/IO)`. |
| Hai API không chạy đồng thời | Chờ `await()` ngay sau khi tạo mỗi `async`. | Khởi động cả hai `Deferred` trước rồi chờ. |
| Công việc vẫn chạy sau khi đóng màn hình | Khởi tạo scope không gắn vòng đời hoặc thư viện không phản hồi hủy. | Dùng scope có chủ sở hữu và hủy hợp tác. |
| Đóng màn hình lại thấy thông báo “Tải thất bại” | Bắt `CancellationException` như lỗi thông thường. | Ném lại cancellation; phân biệt lỗi nghiệp vụ. |
| Một lỗi gợi ý làm hủy cả dữ liệu chính | Dùng `coroutineScope` khi yêu cầu các nhánh thất bại độc lập. | Cân nhắc `supervisorScope` và xử lý lỗi từng kết quả. |
| Kết quả tìm kiếm cũ ghi đè kết quả mới | Nhiều coroutine cập nhật state không có chính sách latest-only. | Hủy job trước hoặc gắn mã phiên yêu cầu. |
| Đồng bộ mất khi app bị hệ thống tắt | Chỉ dùng `viewModelScope` và giữ queue trong RAM. | Lưu bền vững bằng Room, lên lịch bằng WorkManager. |
| Dùng `runBlocking` trong `onClick` | Thread UI bị chặn đến khi hàm kết thúc. | Chạy coroutine bất đồng bộ trong scope vòng đời. |

## 17. Bài tập tự thực hành

### Bài 1 — Tuần tự hay đồng thời?

Ứng dụng có ba hàm suspend:

```kotlin
suspend fun getToken(): String
suspend fun loadCourses(token: String): List<Course>
suspend fun loadCategories(): List<String>
```

`loadCourses` bắt buộc có token, còn `loadCategories` không cần token. Hãy viết hàm trả `Pair<List<Course>, List<String>>` sao cho `getToken() -> loadCourses(token)` đúng thứ tự nhưng việc tải danh mục có thể chạy đồng thời với nhánh còn lại. Nếu một nhánh lỗi, cả kết quả không thể dùng.

### Bài 2 — Nhận diện lỗi UI

Giải thích vì sao đoạn sau có thể làm đứng UI và sửa bằng coroutine đúng dispatcher:

```kotlin
fun onButtonClick() {
    runBlocking {
        Thread.sleep(1_500)
        println("Xong")
    }
}
```

### Bài 3 — Hủy và xử lý lỗi

Trong `viewModelScope.launch`, một hàm `repository.fetch()` bị hủy vì người dùng chuyển sang màn hình khác. Vì sao không nên biến `CancellationException` thành `UiState.Error`? Viết cấu trúc `try/catch` phù hợp khi còn có lỗi mạng thông thường.

### Bài 4 — Đồng bộ ngoại tuyến

Ứng dụng ghi chú lưu dữ liệu trong Room. Yêu cầu: nhấn **Lưu** phải cập nhật giao diện nhanh; khi mạng trở lại, thay đổi cần được đồng bộ kể cả khi người dùng đã rời màn hình. Hãy chỉ ra vai trò của hàm DAO suspend, `viewModelScope`, cờ pending trong Room và `CoroutineWorker`.

### Bài 5 — Ước lượng thời gian chờ

Giả sử ba API độc lập có độ trễ lần lượt 350 ms, 600 ms và 400 ms. Nếu mọi API hỗ trợ hoạt động đồng thời và bỏ qua overhead, hãy ước lượng thời gian hoàn tất khi gọi tuần tự và khi khởi chạy ba `async` trước rồi `awaitAll()`. Nêu hai lý do khiến kết quả đo thật khác ước lượng.

### Gợi ý tự đối chiếu

**Bài 1 —** Một cách tổ chức:

```kotlin
suspend fun loadBoth(): Pair<List<Course>, List<String>> = coroutineScope {
    val courses = async {
        val token = getToken()
        loadCourses(token)
    }
    val categories = async { loadCategories() }
    courses.await() to categories.await()
}
```

Hai nhánh độc lập được khởi động đồng thời; riêng bên trong nhánh `courses`, bước lấy token phải xong trước khi gọi API cần token. Ngoại lệ của child trong `coroutineScope` làm toàn khối thất bại và hủy các child còn lại.

**Bài 2 —** `runBlocking` và `Thread.sleep` đều chặn thread gọi; nếu callback chạy trên main thread, UI có thể đứng. Trong ViewModel, dùng `viewModelScope.launch { delay(1_500); ... }` nếu mục đích là chờ bất đồng bộ. Nếu mục đích là I/O blocking thật, thay bằng `withContext(Dispatchers.IO) { blockingCall() }`.

**Bài 3 —** Cancellation là điều khiển vòng đời, thường không phải lỗi cần hiển thị. Bắt `CancellationException` trước và ném lại; các ngoại lệ khác được chuyển thành trạng thái lỗi nếu hợp lý. Không bắt `Throwable` chỉ để bỏ qua mọi loại lỗi.

**Bài 4 —** DAO suspend đảm nhiệm thao tác Room; ViewModel xử lý tương tác và state của màn hình; Room lưu ghi chú/cờ pending bền vững; WorkManager sắp lịch retry và thực thi đồng bộ khi điều kiện mạng phù hợp. Việc lưu và lên lịch cần có chiến lược phục hồi nếu tiến trình bị kết thúc giữa các bước.

**Bài 5 —** Tuần tự xấp xỉ `350 + 600 + 400 = 1.350 ms`, chạy đồng thời lý tưởng xấp xỉ `max(350, 600, 400) = 600 ms`. Mạng, giới hạn kết nối, tài nguyên CPU và việc các request dùng chung khóa hoặc máy chủ đều có thể làm thời gian thực tế thay đổi.

## 18. Ghi nhớ khi viết ứng dụng Android

Một hàm `suspend` là **điểm ghép nối** thuận tiện giữa các thao tác bất đồng bộ. Dùng lời gọi tuần tự cho phụ thuộc dữ liệu; dùng `coroutineScope + async/await` cho các kết quả độc lập nhưng phải cùng thành công; dùng `supervisorScope` khi có nhánh tùy chọn được phép thất bại. Dispatcher cần phù hợp công việc thực tế, scope phải có vòng đời rõ ràng, và cancellation phải được lan truyền đúng.

Trong ứng dụng Kotlin/Compose, ViewModel tổ chức tác vụ phục vụ màn hình và phát `StateFlow`; Room lưu dữ liệu bền vững; WorkManager phù hợp với đồng bộ trì hoãn được và cần được lên lịch qua nhiều thay đổi vòng đời. Kết hợp những công cụ này giúp code dễ đọc, UI phản hồi tốt và xử lý được tình huống offline hoặc lỗi một phần có chủ đích.
