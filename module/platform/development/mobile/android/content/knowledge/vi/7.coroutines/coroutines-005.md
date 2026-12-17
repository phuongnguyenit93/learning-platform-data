# Tải đồng thời dữ liệu độc lập mà vẫn kiểm soát lỗi từng phần

## 1. Bài toán: ba nguồn dữ liệu trên cùng một màn hình

Giả sử màn hình **Tổng quan học tập** của ứng dụng Android viết bằng **Kotlin và Jetpack Compose** cần hiển thị ba khối:

1. **Danh sách bài học** từ dịch vụ nội dung.
2. **Tiến độ học tập** từ dịch vụ hồ sơ.
3. **Thông báo mới** từ dịch vụ thông báo.

Ba yêu cầu không phụ thuộc dữ liệu trả về của nhau. Nếu lấy lần lượt, giao diện phải chờ mỗi thao tác hoàn tất mới bắt đầu thao tác tiếp theo. Nếu tải đồng thời, tổng thời gian chờ có thể giảm rõ rệt.

| Nguồn | Thời gian giả định | Kết quả lần tải ví dụ |
| --- | ---: | --- |
| Bài học | 600 ms | Thành công, trả 5 bài |
| Tiến độ | 400 ms | Thất bại do dịch vụ tạm thời không phản hồi |
| Thông báo | 200 ms | Thành công, trả 2 thông báo |

Nếu tải **tuần tự**, thời gian của ba yêu cầu khi mỗi lỗi đều được xử lý để tiếp tục là xấp xỉ **600 + 400 + 200 = 1.200 ms**. Nếu bắt đầu **đồng thời**, tổng thời gian đến khi cả ba có kết quả có thể gần **600 ms**, cộng chi phí thực tế của lập lịch, mạng và xử lý. Các con số là **dữ liệu minh họa**, không phải phép đo trên thiết bị thật.

Tuy nhiên, giảm thời gian chờ chỉ là một nửa bài toán. Khi dịch vụ tiến độ trả lỗi, ứng dụng cần vẫn hiển thị **danh sách bài học và thông báo** đã tải được, đồng thời cho biết phần tiến độ đang lỗi và có thể thử lại. Người học không nên mất toàn bộ màn hình chỉ vì một phần dữ liệu không sẵn sàng.

Đây là nội dung của chương **Coroutine** thuộc mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android với Kotlin/Compose, ViewModel và luồng dữ liệu; dùng Room cho lưu trữ, WorkManager cho đồng bộ khi mất mạng, kiểm thử trên thiết bị và quan sát hiệu năng.

**Sau bài này, bạn có thể** phân biệt `async/await` với `launch`, lựa chọn `coroutineScope` hay `supervisorScope`, giới hạn lỗi ở từng yêu cầu, bảo toàn cơ chế hủy coroutine, cập nhật giao diện từng phần qua StateFlow và viết bài kiểm thử chứng minh tính đồng thời.

## 2. Điều kiện để tải đồng thời: dữ liệu thật sự độc lập

**Độc lập** nghĩa là yêu cầu thứ hai không cần kết quả của yêu cầu thứ nhất để xác định tham số hoặc thực hiện công việc. Ví dụ lấy danh sách bài học, tiến độ tổng thể của tài khoản và thông báo từ ba endpoint độc lập thường có thể bắt đầu cùng lúc.

Ngược lại, nếu cần tải danh sách bài học để lấy `lessonId` rồi mới truy vấn điểm của từng bài, thao tác lấy điểm **phụ thuộc** danh sách:

~~~text
Đúng:   lấy danh sách bài -> lấy các lessonId -> lấy điểm theo ID

Sai:    khởi chạy lấy điểm theo ID khi còn chưa có ID
~~~

Trong một quy trình có cả phần độc lập và phụ thuộc, hãy chỉ song song hóa những **nhánh có thể khởi chạy mà không cần chờ nhau**. Không cố gắng dùng `async` để bỏ qua phụ thuộc dữ liệu.

Ví dụ ở phần tiếp theo giả định ba hàm repository sau đã độc lập:

~~~kotlin
suspend fun loadLessons(): List<Lesson>
suspend fun loadProgress(): ProgressSummary
suspend fun loadAnnouncements(): List<Announcement>
~~~

Mỗi lời gọi có thể thất bại riêng; một kết quả thất bại không khiến hai dữ liệu còn lại mất ý nghĩa.

## 3. Ba công cụ cốt lõi: suspend, async/await và cấu trúc coroutine

### Hàm `suspend` không đồng nghĩa “chạy ở luồng nền”

Một hàm `suspend` có thể **tạm dừng coroutine mà không chặn luồng** khi đợi I/O bất đồng bộ, chẳng hạn lời gọi Retrofit kiểu suspend. Nhưng từ khóa `suspend` **không tự chuyển đoạn xử lý blocking sang luồng I/O**. Nếu hàm vẫn gọi API đồng bộ chặn luồng hoặc tính toán CPU nặng, cần chọn dispatcher/cách triển khai phù hợp.

Ví dụ:

~~~kotlin
suspend fun fetchLessons(): List<Lesson> {
    return api.getLessons() // Giả sử API hỗ trợ suspend.
}
~~~

Khi `api.getLessons()` là API suspend không chặn, việc gọi nó từ coroutine ở Main dispatcher không tự chặn main thread trong suốt thời gian đợi mạng. Nếu đang dùng thư viện đọc tệp đồng bộ chặn luồng, hãy cân nhắc `withContext(Dispatchers.IO)` tại ranh giới repository.

### `launch` dành cho công việc, `async` dành cho kết quả

- `launch { ... }` tạo **`Job`**, thích hợp với công việc không cần trả giá trị qua `await`: thu thập Flow, cập nhật StateFlow, gửi sự kiện.
- `async { ... }` tạo **`Deferred<T>`**, đại diện cho một công việc có **kết quả `T`** hoặc có thể hoàn tất bằng exception. Dùng `await()` để nhận kết quả.

Ví dụ:

~~~kotlin
suspend fun loadTwoValues(): Pair<Int, Int> = coroutineScope {
    val first = async {
        delay(600)
        10
    }

    val second = async {
        delay(200)
        20
    }

    first.await() to second.await()
}
~~~

Hai coroutine được **khởi chạy trước khi await**, nên các khoảng `delay` có thể chồng lên nhau. Nếu viết:

~~~kotlin
val first = firstCall()
val second = secondCall()
~~~

trong đó hai hàm đều là suspend function, nhưng không được `async` hoặc chủ động khởi chạy qua cơ chế khác, chúng sẽ được gọi **lần lượt** trong coroutine hiện tại.

**Đồng thời (concurrency) không phải lúc nào cũng là song song trên hai CPU core.** Với network I/O, lợi ích chủ yếu đến từ việc chồng lấp các khoảng chờ; việc thực thi lệnh CPU có song song thật sự hay không phụ thuộc dispatcher, luồng và thiết bị.

### Structured concurrency giữ trách nhiệm quản lý vòng đời

Trong **structured concurrency**, các coroutine con nằm trong một phạm vi xác định; phạm vi thường chờ các con hoàn tất, và khi công việc cha bị hủy thì các con liên quan cũng được hủy.

~~~mermaid
flowchart TD
    A["ViewModel: viewModelScope"] --> B["Job tải dashboard"]
    B --> C["Scope tải đồng thời"]
    C --> D["Tải danh sách bài"]
    C --> E["Tải tiến độ"]
    C --> F["Tải thông báo"]
    D --> G["Các kết quả từng phần"]
    E --> G
    F --> G
    B --> H["Hủy khi ViewModel được clear<br/>hoặc yêu cầu mới thay thế"]
~~~

Tránh mở công việc bằng `GlobalScope.launch` chỉ để “cho chạy song song”: công việc như vậy dễ vượt khỏi vòng đời ViewModel, gây rò rỉ tài nguyên, lỗi cập nhật UI cũ hoặc khó quản lý hủy.

## 4. Hai phạm vi quan trọng: `coroutineScope` và `supervisorScope`

Kotlin coroutines thường áp dụng **quan hệ lỗi cha–con**. Khác biệt nổi bật:

| Cấu trúc | Khi một coroutine con thất bại bằng exception chưa được xử lý bên trong nó | Dùng khi nào? |
| --- | --- | --- |
| `coroutineScope { ... }` | Lỗi của con thường làm hủy scope và các coroutine anh em; sau đó lỗi được truyền ra ngoài | Các bước gắn chặt nhau, cần **thành công toàn bộ** |
| `supervisorScope { ... }` | Lỗi của một con không **tự động** hủy các con khác chỉ vì quan hệ anh em | Những công việc độc lập, có thể **thành công một phần** |

**Chú ý đặc biệt:** `supervisorScope` **không tự biến lỗi thành dữ liệu**. Nếu gọi `await()` trên một `Deferred` đã thất bại, `await()` vẫn ném exception. Nếu exception này thoát khỏi block `supervisorScope`, scope có thể kết thúc bằng lỗi và hủy các công việc đang chạy.

Vì vậy, đối với yêu cầu “mỗi nguồn được xử lý độc lập”, cần kết hợp:

1. Một **phạm vi giám sát** hợp lý.
2. Bắt lỗi **bên trong từng tác vụ**, chuyển lỗi dự kiến thành trạng thái dữ liệu rõ ràng.
3. Không bắt rồi nuốt `CancellationException`; hủy là tín hiệu điều khiển của coroutine.

### Lỗi của `async` không nên để rơi vào `awaitAll` thô

Ví dụ dễ gặp:

~~~kotlin
suspend fun wrongApproach(repo: DashboardRepository) = coroutineScope {
    val lessons = async { repo.loadLessons() }
    val progress = async { repo.loadProgress() }
    val notices = async { repo.loadAnnouncements() }

    // Nếu một child thất bại, coroutineScope có thể hủy các child khác.
    awaitAll(lessons, progress, notices)
}
~~~

`awaitAll` có thể ném lỗi sớm khi một deferred thất bại. Quan trọng hơn, trong `coroutineScope`, **lỗi chưa được xử lý của chính child đã có thể làm hủy scope**; đặt `try/catch` bên ngoài `awaitAll` không bảo đảm giữ được dữ liệu của các child anh em.

Ngược lại, `awaitAll` **có thể dùng an toàn** nếu từng child đã được thiết kế để trả một kiểu kết quả thành công/thất bại và không ném những lỗi nghiệp vụ dự kiến ra ngoài. Mấu chốt nằm ở **ranh giới xử lý lỗi**, không chỉ ở tên API chờ kết quả.

## 5. Thiết kế kiểu dữ liệu biểu diễn thành công hoặc thất bại

Đừng gộp “không tải được tiến độ” với “tiến độ bằng 0”. Nếu dùng `0` để thay cho thất bại, UI có thể khiến người học tưởng mình chưa hoàn thành bài nào dù thực tế dữ liệu chưa được tải.

Ta cần biểu diễn **từng phần** với ba trạng thái: đang tải, thành công, hoặc thất bại.

~~~kotlin
sealed interface Part<out T> {
    data object Loading : Part<Nothing>

    data class Success<T>(
        val value: T
    ) : Part<T>

    data class Failure(
        val cause: Exception
    ) : Part<Nothing>
}

data class Lesson(
    val id: Long,
    val title: String
)

data class ProgressSummary(
    val completed: Int,
    val total: Int
)

data class Announcement(
    val message: String
)

interface DashboardRepository {
    suspend fun loadLessons(): List<Lesson>
    suspend fun loadProgress(): ProgressSummary
    suspend fun loadAnnouncements(): List<Announcement>
}
~~~

**`Part.Success(emptyList())` khác `Part.Failure(...)`:** trường hợp đầu là một câu trả lời hợp lệ nhưng danh sách rỗng; trường hợp sau không có dữ liệu đáng tin để hiển thị.

Đặt `Failure(cause)` ở tầng nội bộ giúp giữ dấu vết lỗi để phân loại hoặc log. Ở UI, không nên hiển thị trực tiếp `cause.message` vì có thể làm lộ URL, token hoặc chi tiết kỹ thuật; nên ánh xạ sang thông báo phù hợp với người dùng.

Các ví dụ dùng `data object`, phù hợp với các phiên bản Kotlin hiện đại. Với dự án Kotlin cũ hơn không hỗ trợ cú pháp này, có thể dùng `object Loading : Part<Nothing>`.

## 6. Mẫu chuẩn: tải ba nguồn đồng thời, trả kết quả từng phần

Viết một hàm xử lý lỗi **bên trong từng coroutine con**. Đặc biệt giữ nguyên tín hiệu hủy:

~~~kotlin
import kotlinx.coroutines.CancellationException

internal suspend fun <T> capturePart(
    operation: suspend () -> T
): Part<T> {
    return try {
        Part.Success(operation())
    } catch (cancel: CancellationException) {
        // Hủy do ViewModel/task bị dừng: để coroutine thực sự hủy.
        throw cancel
    } catch (error: Exception) {
        // Lỗi truy vấn hoặc dữ liệu dự kiến: chỉ thất bại một phần.
        Part.Failure(error)
    }
}
~~~

Nếu chỉ dùng `runCatching { ... }` mà không kiểm tra loại lỗi, bạn có nguy cơ vô tình **gói `CancellationException` thành Result.failure**. Điều đó khiến một yêu cầu bị hủy trông giống một thao tác vẫn hoàn tất bình thường, đồng thời làm phức tạp việc hủy và quản lý state.

Bây giờ ta khởi chạy cả ba nhánh:

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.supervisorScope

data class DashboardSnapshot(
    val lessons: Part<List<Lesson>>,
    val progress: Part<ProgressSummary>,
    val announcements: Part<List<Announcement>>
)

suspend fun loadDashboard(
    repository: DashboardRepository
): DashboardSnapshot = supervisorScope {
    val lessonsTask = async {
        capturePart { repository.loadLessons() }
    }

    val progressTask = async {
        capturePart { repository.loadProgress() }
    }

    val announcementsTask = async {
        capturePart { repository.loadAnnouncements() }
    }

    DashboardSnapshot(
        lessons = lessonsTask.await(),
        progress = progressTask.await(),
        announcements = announcementsTask.await()
    )
}
~~~

**Tại sao cách này đáp ứng bài toán?**

1. Cả ba `async` được khởi chạy trước khi chờ kết quả.
2. `capturePart` chuyển exception thông thường của **từng nguồn** thành `Part.Failure`, không làm mất kết quả của nguồn khác.
3. `supervisorScope` biểu diễn rõ ý định giám sát các nhánh độc lập.
4. `await()` bây giờ nhận các đối tượng `Part`; với lỗi dự kiến đã được bắt trong con, lỗi của một dịch vụ không còn làm quá trình tổng hợp thất bại.
5. Nếu coroutine cha bị hủy, `CancellationException` được truyền tiếp; các child vẫn tuân theo structured concurrency.

**Lưu ý:** không phải mọi sự cố đều nên chuyển thành `Part.Failure`. Ví dụ `OutOfMemoryError` là loại lỗi nghiêm trọng thuộc `Error`, không được khối `catch (Exception)` này bắt. Một số lỗi lập trình cũng có thể cần được báo cáo và sửa thay vì ẩn thành lỗi dịch vụ; ở môi trường production hãy phân loại lỗi rõ ràng.

### Trạng thái kết quả khi một dịch vụ thất bại

Với dữ kiện ví dụ ở mục 1, `DashboardSnapshot` có thể nhận:

~~~text
lessons       = Success([5 bài học])
progress      = Failure(lỗi dịch vụ tiến độ)
announcements = Success([2 thông báo])
~~~

Một phép tổng hợp thất bại toàn cục sẽ khiến người dùng không thấy gì. Với mô hình này, UI có thể:

- Hiển thị 5 bài học.
- Hiển thị “Chưa tải được tiến độ” và nút “Thử lại”.
- Vẫn hiển thị 2 thông báo.

Đây là **partial success**, không phải “cả màn hình thành công”. Phần thất bại cần được đánh dấu rõ để người dùng không hiểu nhầm dữ liệu thiếu.

## 7. Khi nào hiển thị tất cả một lần, khi nào cập nhật từng phần?

Hàm `loadDashboard()` ở trên **tải đồng thời** nhưng chỉ trả về `DashboardSnapshot` khi **tất cả ba coroutine con** đã kết thúc. Nếu bài học cần 600 ms, thông báo chỉ cần 200 ms, thì UI dùng duy nhất snapshot cuối sẽ chưa thấy thông báo trong 200 ms đầu.

Có hai chiến lược khác nhau:

| Chiến lược | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| **Tổng hợp cuối cùng** | Chạy đồng thời rồi chờ đủ `Part`, cập nhật UI một lần | Cần hiển thị bộ kết quả nhất quán tại một thời điểm |
| **Cập nhật lũy tiến** | Mỗi child cập nhật đúng phần UI của nó ngay khi hoàn tất | Dashboard gồm các khối độc lập, muốn thấy nội dung sớm |

Nếu yêu cầu là **“bài học hiện sớm, tiến độ lỗi vẫn không làm gián đoạn thông báo”**, cập nhật lũy tiến thường đem lại trải nghiệm tốt hơn.

### ViewModel với `StateFlow` cập nhật từng phần

Dùng chung `Part`, `capturePart` và `DashboardRepository` ở các phần trước:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.supervisorScope

data class DashboardUiState(
    val lessons: Part<List<Lesson>> = Part.Loading,
    val progress: Part<ProgressSummary> = Part.Loading,
    val announcements: Part<List<Announcement>> = Part.Loading
)

class DashboardViewModel(
    private val repository: DashboardRepository
) : ViewModel() {

    private val _state = MutableStateFlow(DashboardUiState())
    val state = _state.asStateFlow()

    private var refreshJob: Job? = null

    init {
        refresh()
    }

    fun refresh() {
        // Lượt tải cũ không được ghi đè kết quả lượt mới.
        refreshJob?.cancel()

        refreshJob = viewModelScope.launch {
            _state.value = DashboardUiState()

            supervisorScope {
                launch {
                    val part = capturePart {
                        repository.loadLessons()
                    }
                    _state.update { old ->
                        old.copy(lessons = part)
                    }
                }

                launch {
                    val part = capturePart {
                        repository.loadProgress()
                    }
                    _state.update { old ->
                        old.copy(progress = part)
                    }
                }

                launch {
                    val part = capturePart {
                        repository.loadAnnouncements()
                    }
                    _state.update { old ->
                        old.copy(announcements = part)
                    }
                }
            }
        }
    }
}
~~~

Giải thích:

- `MutableStateFlow` giữ một `DashboardUiState` với **ba trạng thái riêng**.
- Mỗi `launch` gọi `capturePart` và cập nhật đúng trường của mình bằng `update { old.copy(...) }`. Hàm `update` hỗ trợ cập nhật nguyên tử, hạn chế mất bản cập nhật khi nhiều tác vụ hoàn tất gần nhau.
- `refreshJob?.cancel()` yêu cầu hủy lượt tải trước. Vì `capturePart` không nuốt cancellation, những lời gọi **hợp tác hủy** sẽ dừng theo yêu cầu. Trong hệ thống thực, các lệnh blocking không hợp tác hủy cần được xử lý riêng.
- Khi một nhánh lỗi, hai nhánh còn lại vẫn tiếp tục.
- `viewModelScope` tự bị hủy khi ViewModel được clear. Việc Activity tạm xuống nền **không mặc nhiên** khiến ViewModel bị clear; nếu cần dừng tải lúc UI không hiển thị thì phải có chính sách lifecycle thích hợp.

Trong ứng dụng nhiều màn hình, ViewModel thường được tạo bằng cơ chế dependency injection hoặc `ViewModelProvider.Factory`; ví dụ trên giả sử repository được cung cấp qua constructor. Không cần tạo `DashboardViewModel(repository)` trực tiếp mỗi lần composable recomposition.

### Hiển thị ba trạng thái trong Compose

Một composable có thể nhận ViewModel đã được cung cấp theo cơ chế của ứng dụng:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DashboardScreen(vm: DashboardViewModel) {
    val state by vm.state.collectAsStateWithLifecycle()

    Column {
        when (val lessons = state.lessons) {
            Part.Loading -> Text("Đang tải bài học...")
            is Part.Success ->
                Text("Số bài học: " + lessons.value.size)
            is Part.Failure ->
                Text("Chưa tải được danh sách bài học.")
        }

        when (val progress = state.progress) {
            Part.Loading -> Text("Đang tải tiến độ...")
            is Part.Success ->
                Text(
                    "Tiến độ: " +
                        progress.value.completed +
                        "/" +
                        progress.value.total
                )
            is Part.Failure ->
                Text("Chưa tải được tiến độ, hãy thử lại.")
        }

        when (val news = state.announcements) {
            Part.Loading -> Text("Đang tải thông báo...")
            is Part.Success ->
                Text("Thông báo mới: " + news.value.size)
            is Part.Failure ->
                Text("Chưa tải được thông báo.")
        }

        Button(onClick = vm::refresh) {
            Text("Tải lại")
        }
    }
}
~~~

**`collectAsStateWithLifecycle()`** là cách phổ biến để thu thập `StateFlow` trong Compose theo vòng đời phù hợp. Chức năng này thuộc dependency `lifecycle-runtime-compose`, không phải một lời gọi tự có trong Kotlin chuẩn.

UI trên chỉ hiển thị lỗi thân thiện, **không đưa trực tiếp exception kỹ thuật lên màn hình**. Trong sản phẩm thực tế nên bổ sung nút thử lại **từng khối** để tránh tải lại nguồn đã thành công, phân biệt trạng thái rỗng/thất bại, và kiểm soát trạng thái đang tải trong quá trình refresh.

## 8. Vì sao không được nuốt `CancellationException`?

Coroutine Android thường bị hủy vì những lý do **bình thường**:

- Người dùng mở tìm kiếm mới khiến kết quả lần tìm cũ không còn cần thiết.
- ViewModel bị clear khi người dùng rời màn hình.
- Coroutine cha bị hủy vì điều hướng hoặc quy tắc lifecycle.
- Một thao tác có timeout do ứng dụng chủ động đặt giới hạn thời gian.

Một `CancellationException` trong các tình huống này là **tín hiệu quản lý vòng đời**, không nên hiển thị “máy chủ lỗi”.

### Cách làm dễ sai

~~~kotlin
suspend fun <T> badCapture(
    block: suspend () -> T
): Part<T> {
    return try {
        Part.Success(block())
    } catch (error: Exception) {
        // Bắt luôn CancellationException: sai ý nghĩa hủy.
        Part.Failure(error)
    }
}
~~~

Vì `CancellationException` là một dạng `Exception`, khối bắt rộng ở trên có thể chuyển trạng thái “đã hủy” thành “lỗi tải”. Sau đó code có thể ghi state không còn hợp lệ, retry không cần thiết hoặc che mất nguyên nhân tác vụ bị dừng.

### Cách làm đúng

~~~kotlin
suspend fun <T> safeCapture(
    block: suspend () -> T
): Part<T> = try {
    Part.Success(block())
} catch (cancel: CancellationException) {
    throw cancel
} catch (error: Exception) {
    Part.Failure(error)
}
~~~

Trong một số trường hợp bạn cần bắt lỗi **sau `await()`**, vẫn cần tách `CancellationException` trước khi xử lý lỗi nghiệp vụ. Với `withTimeout`, hết hạn có thể sinh `TimeoutCancellationException`, vốn thuộc họ cancellation: không nên vô tình coi timeout của **toàn bộ scope cha** là lỗi mạng bình thường. Nếu cần timeout cho **từng nguồn** và muốn hiển thị trạng thái lỗi riêng, có thể dùng `withTimeoutOrNull` bên trong nhánh, ánh xạ kết quả `null` thành thất bại có kiểm soát, đồng thời giữ nguyên cancellation từ cha. Hãy chọn kiểu kết quả khác `null` nếu `null` vốn là giá trị thành công hợp lệ.

**Nguyên tắc:** sự cố dịch vụ là **dữ liệu lỗi cần hiển thị/ghi nhận**; cancellation là **lệnh ngừng công việc**.

## 9. Chọn chính sách thất bại từng phần cho đúng nghiệp vụ

Không phải dịch vụ nào cũng quan trọng ngang nhau. Giả sử màn hình có ba nguồn:

| Nguồn | Nếu lỗi, UI nên làm gì? | Có thể dùng cache? |
| --- | --- | --- |
| Danh sách bài học | Hiển thị lỗi khối bài học; có thể dùng dữ liệu cũ nếu gắn nhãn | Có, nếu Room lưu bản đã đồng bộ |
| Tiến độ | Hiển thị “Chưa xác định tiến độ”; tránh thay bằng 0% | Có, nếu giá trị đã lưu là nguồn dữ liệu tin cậy hoặc được ghi nhãn “đã lưu trước đó” |
| Thông báo | Hiển thị lỗi nhỏ hoặc ẩn phần thông báo nếu nghiệp vụ cho phép | Có thể, tùy thời gian hiệu lực |
| Thông tin xác thực (nếu có) | Có thể yêu cầu đăng nhập lại hoặc chặn những thao tác cần quyền | Không nên coi 401 là một lỗi từng phần có thể bỏ qua mọi nơi |

### Ba kiểu xử lý cần phân biệt

**1. Partial success thật sự:** bài học và thông báo thành công, tiến độ lỗi. UI hiển thị chính xác phần thành công, giữ thông báo lỗi ở phần còn lại.

**2. Fallback từ cache:** dịch vụ lỗi nhưng Room còn dữ liệu trước đó. UI có thể dùng cache, miễn là thể hiện trạng thái **dữ liệu lưu trước đó** hoặc thời điểm đồng bộ, tránh giả làm dữ liệu mới nhất.

**3. Lỗi không thể phục hồi cục bộ:** phiên đăng nhập hết hạn hoặc dữ liệu nền tảng không còn hợp lệ, khiến nhiều nguồn bị ảnh hưởng. Lúc đó tầng repository/feature có thể cần phát một **trạng thái cấp màn hình hoặc cấp tài khoản**. Không áp dụng “mỗi lỗi đều có thể bỏ qua” cho mọi loại sự cố.

Nếu cần retry, nên giới hạn số lần, có khoảng lùi (**backoff**), và chỉ retry lỗi có khả năng hồi phục. Không retry liên tục trong `while(true)` trên Main dispatcher, cũng không tự động khởi chạy lại mọi yêu cầu sau **mỗi lần recomposition** của Compose.

### WorkManager liên quan ở đâu?

Màn hình dashboard đang mở có thể dùng **`viewModelScope`** để tải dữ liệu cho UI vì công việc gắn với nhu cầu hiện tại của màn hình. Nhưng việc **đồng bộ dữ liệu đã được lưu vào Room khi có mạng**, dù người dùng rời app, nên giao cho **WorkManager** với network constraints và cơ chế retry phù hợp.

Hai loại công việc có vòng đời khác nhau:

- **Tải tức thời để hiển thị UI:** có thể hủy khi người dùng rời màn hình hoặc thay đổi yêu cầu; không mặc nhiên cần WorkManager.
- **Đồng bộ nền bền vững:** có thể hoãn, tiếp tục theo hệ thống và ràng buộc mạng; WorkManager thích hợp hơn.

**Tránh** đưa mọi yêu cầu tải màn hình vào WorkManager chỉ vì muốn “chạy bất đồng bộ”. WorkManager không phải công cụ thay thế `async` cho tương tác UI thời gian thực.

## 10. Dispatcher, số lượng request và hiệu năng

### Có cần `async(Dispatchers.IO)` cho mọi API?

Không. Nếu một client mạng cung cấp **suspend API không chặn luồng**, bạn có thể gọi từ coroutine của ViewModel; lớp mạng tự xử lý I/O theo cơ chế của nó.

Nếu repository dùng API blocking:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun readLocalReport(
    blockingReader: () -> String
): String = withContext(Dispatchers.IO) {
    blockingReader()
}
~~~

`Dispatchers.IO` phù hợp với thao tác **chặn luồng** như đọc tệp đồng bộ. Với tính toán CPU nặng, thường cân nhắc `Dispatchers.Default` và cách chia việc thích hợp. Không dùng `Dispatchers.IO` để che việc gọi hàm blocking sai chỗ mà không hiểu hợp đồng của thư viện.

### Bắt đầu cùng lúc không có nghĩa tăng vô hạn request

Với ba nguồn độc lập, ba coroutine tương đối dễ quản lý. Nhưng nếu người học có **2.000 bài** và ứng dụng muốn gọi API riêng cho từng bài, việc mở 2.000 request cùng lúc có thể làm quá tải server hoặc thiết bị.

Một cách giới hạn số yêu cầu đang thực thi:

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit

suspend fun <T, R> loadInBatches(
    items: List<T>,
    maxConcurrent: Int = 4,
    fetch: suspend (T) -> R
): List<Part<R>> = coroutineScope {
    require(maxConcurrent > 0)

    val permits = Semaphore(maxConcurrent)

    items.map { item ->
        async {
            permits.withPermit {
                capturePart { fetch(item) }
            }
        }
    }.awaitAll()
}
~~~

Ví dụ này dùng `Semaphore` để giới hạn **số request đang ở trong vùng fetch**. Nó vẫn tạo một coroutine cho mỗi item; với danh sách rất lớn, có thể cần kiến trúc worker pool, phân trang hoặc batch request để giới hạn cả số coroutine và bộ nhớ.

Dù ở `coroutineScope`, lỗi dịch vụ thông thường **đã được `capturePart` xử lý bên trong child**, nên các lỗi dự kiến không tự động kéo sập công việc khác. Nếu cần bảo vệ trước các lỗi không được xử lý của từng child, cân nhắc thêm `supervisorScope` theo chính sách nghiệp vụ.

### Đo đồng thời trên thiết bị

Một phép đo công bằng cần:

- Dùng cùng dataset, thiết bị, loại mạng và server.
- Phân biệt **độ trễ I/O** với thời gian xử lý UI.
- So sánh tuần tự và đồng thời nhiều lần, có warm-up khi cần.
- Quan sát **Logcat, Android Studio Profiler hoặc trace**; không kết luận từ một lần `delay` giả lập.
- Tránh bỏ qua giới hạn kết nối HTTP, retry của SDK, cache và rate limit của server.

Những bài toán liên quan mạng có thể tăng tốc nhờ chồng lấp thời gian chờ, nhưng không bảo đảm phép đo thực tế bằng đúng `max(600, 400, 200)`.

## 11. Kiểm thử: chứng minh đồng thời và lỗi từng phần

Mục tiêu kiểm thử không chỉ là “hàm trả về được” mà cần chứng minh **một nhánh lỗi không làm mất kết quả hai nhánh còn lại**, đồng thời các nhánh thực sự khởi chạy chồng lấp.

Với `kotlinx-coroutines-test`, `runTest` và `delay` trong test có thể dùng **thời gian ảo**. Đoạn kiểm thử dưới đây giả sử các model và `loadDashboard` ở mục 5–6 đã có trong module, cùng JUnit 4 và dependency `kotlinx-coroutines-test` phù hợp.

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class DashboardLoaderTest {

    @Test
    fun oneSourceFailsOthersStillSucceed() = runTest {
        val repository = object : DashboardRepository {
            override suspend fun loadLessons(): List<Lesson> {
                delay(600)
                return listOf(Lesson(1L, "Coroutine"))
            }

            override suspend fun loadProgress(): ProgressSummary {
                delay(400)
                throw IOException("Temporary service outage")
            }

            override suspend fun loadAnnouncements(): List<Announcement> {
                delay(200)
                return listOf(
                    Announcement("Thông báo A"),
                    Announcement("Thông báo B")
                )
            }
        }

        val result = loadDashboard(repository)

        assertTrue(result.lessons is Part.Success)
        assertTrue(result.progress is Part.Failure)
        assertTrue(result.announcements is Part.Success)

        // Các delay chồng lên nhau, không cộng 600 + 400 + 200.
        assertEquals(600L, testScheduler.currentTime)
    }
}
~~~

### Đọc kết quả kiểm thử

- Nếu dùng triển khai tuần tự với ba `delay` ở trên, tổng thời gian ảo có thể lên tới **1.200 ms**.
- Với ba `async` khởi chạy cùng lúc, tổng thời gian ảo là **600 ms**, giả sử không có tác vụ/phụ thuộc khác làm tăng thời gian.
- `ProgressSummary` bị lỗi nhưng các phần bài học và thông báo vẫn là `Part.Success`.

**`runTest` đo thời gian ảo của coroutine test, không đo tốc độ mạng hay CPU thực.** Khi code sử dụng dispatcher thật không được nối với test scheduler, cần tiêm dispatcher hoặc giả lập hợp lý; đừng suy diễn rằng mọi `withContext(Dispatchers.IO)` đều được điều khiển bởi cùng test scheduler.

### Các ca bổ sung nên kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Tất cả dịch vụ thành công | Cả ba phần `Part.Success` |
| Một dịch vụ thất bại | Chỉ phần đó `Part.Failure`; hai phần khác giữ kết quả |
| Hai dịch vụ thất bại | Phần còn lại vẫn có thể thành công |
| Dịch vụ trả danh sách rỗng hợp lệ | `Part.Success(emptyList())`, không thành lỗi |
| Hủy yêu cầu cha khi các con đang đợi | Các coroutine con hợp tác hủy; không phát trạng thái lỗi giả |
| Bấm tải lại hai lần nhanh | Lượt cũ bị hủy hoặc không được phép ghi đè kết quả mới |
| Có dữ liệu cache khi offline | Hiển thị dữ liệu cũ với nhãn/trạng thái đúng, không giả dữ liệu mới |
| Một nhánh trả 401 | Chính sách xác thực cấp màn hình/tài khoản được xử lý đúng |

Khi test **progressive ViewModel**, nên dùng fake repository có `delay` khác nhau và quan sát các giá trị trung gian của `StateFlow`: thông báo có thể chuyển sang Success trước bài học, tiến độ chuyển sang Failure mà phần khác không bị reset.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Gọi ba `suspend` function lần lượt | Chậm vì đợi tuần tự | Khởi chạy nhánh độc lập bằng `async` trước khi `await` |
| Dùng `coroutineScope` với ba child ném exception trực tiếp | Một lỗi có thể hủy cả nhóm | Xử lý lỗi trong từng child; cân nhắc `supervisorScope` |
| Cho rằng `supervisorScope` tự bắt mọi lỗi | `await` vẫn ném exception; `launch` chưa xử lý lỗi vẫn có thể làm app crash | Chuyển lỗi dự kiến thành `Part.Failure` trong nhánh và log/phân loại |
| Dùng `runCatching` và bỏ qua cancellation | Công việc bị hủy trông như lỗi dữ liệu | Tách và ném lại `CancellationException` |
| Dùng `0` hoặc `emptyList()` cho mọi lỗi tải | UI hiển thị dữ liệu sai hoặc mất thông tin lỗi | Dùng `Loading/Success/Failure` riêng |
| Cập nhật `MutableStateFlow.value` từ nhiều nhánh bằng read–modify–write không nguyên tử | Có thể mất cập nhật giữa các nhánh | Dùng `update { it.copy(...) }` |
| Tạo coroutine tải lại mỗi lần Compose recomposition | Request lặp, tốn mạng, kết quả cũ ghi đè mới | ViewModel quản lý yêu cầu, có hủy/throttle rõ ràng |
| Mở hàng nghìn request cùng lúc | Quá tải mạng/server, tốn bộ nhớ | Giới hạn mức đồng thời hoặc dùng batch/pagination |
| Dùng `GlobalScope` cho việc tải UI | Khó quản lý vòng đời, lỗi rò rỉ | Sử dụng `viewModelScope` và structured concurrency |
| Chuyển mọi lời gọi sang `Dispatchers.IO` | Thêm chuyển dispatcher không cần thiết, che khuất blocking thật | Hiểu hợp đồng suspend/blocking và chọn dispatcher đúng |
| Đồng bộ dữ liệu offline chỉ khi màn hình đang mở | Công việc có thể bị bỏ dở khi app rời foreground | Dùng Room/WorkManager cho phần bền vững, có thể trì hoãn |

## 13. Bài thực hành tự giải

### Đề bài

Ứng dụng học tập cần tải ba nguồn độc lập:

- **Danh sách khóa học:** `delay(500)`, trả `["Android", "Kotlin"]`.
- **Tiến độ cá nhân:** `delay(300)`, sau đó ném `IOException("503")`.
- **Thông báo:** `delay(100)`, trả `["Có bài mới"]`.

Yêu cầu:

1. Thiết kế ba trạng thái riêng **`Loading/Success/Failure`**.
2. Viết một hàm suspend tải ba nguồn **đồng thời** với `async`, `supervisorScope` và `await`.
3. Khi nguồn tiến độ lỗi, dữ liệu khóa học và thông báo phải còn nguyên.
4. Nếu cả ba là các suspend function chỉ dùng `delay`, hãy dự đoán thời gian ảo khi chạy tuần tự và đồng thời.
5. Giải thích tại sao **không** được bắt rồi nuốt `CancellationException`.
6. Thiết kế UI cho trường hợp progress lỗi nhưng courses và notices thành công.
7. Nếu người dùng nhấn “Tải lại” hai lần liên tiếp, làm sao tránh kết quả lần cũ ghi đè lần mới?

Hãy tự viết code hoặc sửa ví dụ ở mục 6 trước khi đọc đáp án.

### Tự đối chiếu

1. Dùng kiểu `Part<T>` như mục 5, mỗi nguồn có một `Part` riêng.
2. Khởi chạy ba `async { capturePart { ... } }` **trước** các lời gọi `await()`; dùng `supervisorScope` để thể hiện quan hệ giám sát.
3. `capturePart` trả `Part.Failure` cho nguồn tiến độ; hai nguồn kia trả `Part.Success`.
4. **Tuần tự: 500 + 300 + 100 = 900 ms** nếu lỗi ở nguồn tiến độ được bắt để tiếp tục. **Đồng thời: khoảng 500 ms** theo thời gian ảo, vì ba `delay` chồng lên nhau.
5. Cancellation là tín hiệu hủy công việc; nuốt nó khiến ứng dụng xử lý một yêu cầu đã không còn hợp lệ như lỗi dữ liệu thông thường.
6. UI hiện 2 khóa học và 1 thông báo; riêng tiến độ hiện trạng thái lỗi/nút thử lại. Không hiển thị tiến độ 0% nếu chưa có dữ liệu thật.
7. Giữ `Job` của lần tải trong ViewModel, yêu cầu hủy trước khi chạy mới; bảo đảm các thao tác hợp tác cancellation. Nếu có nguồn không hủy được, bổ sung cơ chế nhận diện request mới nhất trước khi áp dụng kết quả.

## 14. Kết luận và tài liệu đọc thêm

**Công thức thực hành:**

~~~text
Nguồn dữ liệu độc lập
    -> khởi chạy đồng thời bằng async/launch trong scope có cấu trúc
    -> bắt lỗi dự kiến bên trong từng nhánh
    -> giữ nguyên CancellationException
    -> biểu diễn kết quả bằng Loading / Success / Failure
    -> cập nhật từng phần trên StateFlow hoặc gộp kết quả cuối cùng
    -> UI hiển thị dữ liệu có thật và lỗi đúng từng khối
~~~

Trong Android:

- **`viewModelScope`** phù hợp với yêu cầu tải UI gắn với màn hình.
- **`supervisorScope`** phù hợp khi các tác vụ độc lập không cần thất bại cùng nhau.
- **`capturePart`** là ranh giới chuyển exception dự kiến thành dữ liệu dễ xử lý.
- **`StateFlow`** và `collectAsStateWithLifecycle()` giúp Compose nhận từng cập nhật theo vòng đời phù hợp.
- **Room** có thể cung cấp cache hoặc dữ liệu bền vững; **WorkManager** đảm nhiệm đồng bộ có thể trì hoãn khi người dùng rời màn hình.

Nguồn tham khảo chính thức:

1. [Kotlin — Composing suspending functions](https://kotlinlang.org/docs/composing-suspending-functions.html): sự khác nhau giữa gọi tuần tự và `async/await`.
2. [Kotlin — Exception handling in coroutines](https://kotlinlang.org/docs/exception-handling.html): quan hệ lỗi cha–con, supervision và `CancellationException`.
3. [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines): sử dụng coroutine với Android, scope và dispatcher.
4. [Android Developers — Best practices for coroutines](https://developer.android.com/kotlin/coroutines/coroutines-best-practices): dispatcher, ViewModel, xử lý lỗi và kiểm thử.
5. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): trạng thái Compose và thu thập Flow.
6. [Kotlin — Testing coroutines](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest` và bộ lập lịch thời gian ảo.
7. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): công việc nền cần tiếp tục theo ràng buộc và chính sách hệ thống.

*Ghi chú:* các code block là ví dụ sư phạm dùng model và repository đơn giản; khi tích hợp vào dự án thực, cần có dependency Kotlin coroutines, AndroidX Lifecycle Compose/ViewModel, Retrofit/Room (nếu dùng) và cấu hình test phù hợp. Các số thời gian chỉ là giả định và kết quả thời gian ảo, chưa phải benchmark Android thực tế.
