# Chia sẻ nguồn dữ liệu bằng stateIn và chính sách đăng ký phù hợp

> **Học phần:** Flow  
> **Phạm vi:** Phát triển ứng dụng Android bằng Kotlin và Jetpack Compose. Bài giải thích cách chuyển một `Flow` thành `StateFlow` dùng chung trong ViewModel, lựa chọn `SharingStarted` theo vòng đời màn hình, và kết hợp với Room, công việc đồng bộ offline qua WorkManager, kiểm thử và đo hiệu năng.

## 1. Tình huống: một nguồn dữ liệu, nhiều nơi quan sát

Một ứng dụng học tập hiển thị danh sách bài học, số bài đã hoàn thành và trạng thái đồng bộ. Cùng một danh sách bài học có thể được sử dụng bởi thanh thống kê, danh sách chính và nút tìm kiếm. Nếu mỗi nơi gọi `collect` trực tiếp trên một **cold Flow** mà upstream chứa công việc tốn kém, upstream có thể chạy lại cho mỗi collector.

Ví dụ, repository cung cấp một Flow đọc dữ liệu từ máy chủ:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

interface LessonApi {
    suspend fun loadLessons(): List<Lesson>
}

data class Lesson(val id: Long, val title: String)

fun lessonsFromNetwork(api: LessonApi): Flow<List<Lesson>> = flow {
    // Mỗi lần collect một cold Flow sẽ thực hiện lại phần thân này.
    emit(api.loadLessons())
}
```

Nếu ba collector độc lập cùng thu thập `lessonsFromNetwork(api)`, có thể phát sinh **ba lời gọi API**. Khi màn hình bị dừng và quay lại, các collector mới còn có thể gây thêm lời gọi. Đây là đặc tính *cold* (mỗi lần collect kích hoạt upstream), không phải lỗi của coroutine.

Mục tiêu của bài:

1. Hiểu vì sao và khi nào cần dùng `stateIn`.
2. Chọn `SharingStarted.Eagerly`, `Lazily` hoặc `WhileSubscribed` dựa trên nhu cầu thực tế.
3. Điều chỉnh `stopTimeoutMillis`, `replayExpirationMillis` và `initialValue`.
4. Đặt `stateIn` đúng tầng và scope để chia sẻ upstream mà vẫn tôn trọng vòng đời.
5. Quan sát đúng bằng Jetpack Compose, kết hợp dữ liệu Room và đồng bộ WorkManager.
6. Kiểm thử việc khởi chạy, dừng, khởi động lại và lưu trạng thái.

## 2. Từ cold Flow đến hot StateFlow

### Cold Flow

Cold Flow thường chạy upstream **riêng cho mỗi collector**. Ví dụ:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

fun numbers(): Flow<Int> = flow {
    println("Upstream bắt đầu")
    emit(1)
    emit(2)
}
```

Thu thập `numbers()` hai lần sẽ in dòng “Upstream bắt đầu” hai lần. Các phép biến đổi như `map`, `filter` và `combine` không tự biến cold Flow thành nguồn chia sẻ chung.

### Hot StateFlow

`StateFlow<T>` là một luồng trạng thái *hot*:

- Luôn có **giá trị hiện tại**, có thể đọc đồng bộ bằng `value`.
- Collector mới nhận **giá trị hiện tại gần nhất** rồi tiếp tục nhận thay đổi.
- Khi một giá trị mới **bằng** giá trị cũ theo `equals`, thông báo thay đổi thường được gộp lại; collector chậm cũng có thể bỏ qua các trạng thái trung gian.
- Mô hình hóa **trạng thái mới nhất**, không phải nhật ký đầy đủ của mọi sự kiện.

`stateIn` là toán tử chuyển `Flow<T>` thành `StateFlow<T>`, **chia sẻ một lần thu thập upstream** trong một scope xác định cho các collector cùng quan sát **một instance StateFlow**.

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

fun sharedLessons(
    api: LessonApi,
    scope: CoroutineScope
): StateFlow<List<Lesson>> =
    lessonsFromNetwork(api).stateIn(
        scope = scope,
        started = SharingStarted.WhileSubscribed(stopTimeoutMillis = 5_000),
        initialValue = emptyList()
    )
```

Các collector dùng **cùng đối tượng** trả về từ `sharedLessons(...)` để chia sẻ upstream. Nếu mỗi collector **gọi lại** `sharedLessons(...)` và tạo một StateFlow riêng, chúng vẫn có thể kích hoạt nhiều upstream.

> `emptyList()` ở đây chỉ đơn giản hóa ví dụ API. Trong màn hình thực tế, danh sách rỗng chưa chắc có nghĩa là “đã tải thành công nhưng không có bài học”; thường nên dùng kiểu trạng thái phân biệt `Loading`, `Ready` và `Error`.

## 3. Chữ ký và ý nghĩa các tham số của stateIn

Dạng phổ biến nhất:

```kotlin
val state: StateFlow<T> = source.stateIn(
    scope = someCoroutineScope,
    started = SharingStarted.WhileSubscribed(stopTimeoutMillis = 5_000),
    initialValue = initialState
)
```

| Tham số | Ý nghĩa | Câu hỏi cần quyết định |
|---|---|---|
| `scope` | Nơi vận hành coroutine thu thập upstream chia sẻ. | Khi nào nguồn chia sẻ phải hết vòng đời? |
| `started` | Chính sách bắt đầu/dừng thu thập upstream. | Có cần dữ liệu khi chưa có collector không? |
| `initialValue` | Giá trị sẵn có ngay lúc tạo StateFlow, trước khi upstream phát lần đầu. | UI hiển thị gì khi chưa có dữ liệu? |

Với overload ba tham số, `stateIn` trả về **ngay** một `StateFlow` chứa `initialValue`. Upstream được khởi động hoặc chờ theo `SharingStarted`; không bảo đảm lời gọi API đã hoàn tất trước khi đọc `state.value`.

Dạng overload thứ hai là `suspend fun Flow<T>.stateIn(scope)`: hàm **chờ đến khi upstream phát phần tử đầu tiên** rồi trả về StateFlow đã khởi chạy trong scope. Nó phù hợp khi bên gọi thật sự cần một giá trị đầu tiên trước khi tiếp tục, nhưng sẽ phải chờ nếu upstream chưa phát; nếu upstream hoàn thành mà không phát, lời gọi thất bại thay vì tạo ra giá trị mặc định. Trong ViewModel có thuộc tính state cần dùng ngay lúc tạo màn hình, dạng ba tham số với `initialValue` thường dễ tổ chức hơn.

`stateIn` không biến lời gọi đồng bộ thành bất đồng bộ. Nếu upstream thực hiện I/O chặn hoặc tính toán lớn trên dispatcher không phù hợp, vẫn phải bố trí việc đó theo hợp đồng API, chẳng hạn `withContext(Dispatchers.IO)` cho I/O chặn hoặc `Dispatchers.Default` cho CPU.

## 4. Ba chính sách SharingStarted

`SharingStarted` quyết định **khi nào coroutine chia sẻ bắt đầu thu thập upstream** và **khi nào nó ngừng**.

| Chính sách | Khi bắt đầu upstream | Khi không còn collector | Phù hợp khi |
|---|---|---|---|
| `SharingStarted.Eagerly` | Ngay khi tạo StateFlow trong scope (được scheduler sắp chạy). | Tiếp tục chạy cho đến khi scope bị hủy hoặc upstream kết thúc. | Nguồn cần được làm nóng/chủ động cập nhật trong suốt vòng đời scope. |
| `SharingStarted.Lazily` | Khi xuất hiện collector đầu tiên. | Tiếp tục chạy, kể cả sau khi mọi collector rời đi. | Chưa muốn khởi động trước lần sử dụng đầu nhưng cần giữ nguồn sống sau đó. |
| `SharingStarted.WhileSubscribed(...)` | Khi có ít nhất một collector. | Sau khi collector cuối rời đi, có thể dừng sau khoảng chờ cấu hình. | Nguồn phục vụ màn hình, không cần quan sát liên tục khi UI không hiển thị. |

Các chính sách tác động tới **việc thu thập upstream**, không làm StateFlow biến mất. `state.value` vẫn tồn tại và có thể đọc trong suốt vòng đời đối tượng StateFlow.

### 4.1. Eagerly: bắt đầu khi tạo

```kotlin
val state = source.stateIn(
    scope = viewModelScope,
    started = SharingStarted.Eagerly,
    initialValue = UiState.Loading
)
```

Ngay cả khi chưa có UI nào collect, việc thu thập upstream đã được lên lịch. Cách này có thể phù hợp với dữ liệu cần theo dõi liên tục trong vòng đời ViewModel, nhưng có thể gây truy vấn, giữ kết nối hoặc tính toán không cần thiết khi màn hình không được quan sát.

### 4.2. Lazily: chờ collector đầu tiên

```kotlin
val state = source.stateIn(
    scope = viewModelScope,
    started = SharingStarted.Lazily,
    initialValue = UiState.Loading
)
```

Chưa có collector thì upstream chưa chạy. Khi đã có collector lần đầu, upstream tiếp tục hoạt động dù các collector sau đó đều dừng, cho đến khi scope bị hủy hoặc upstream kết thúc.

**Lazily không đồng nghĩa tự dừng khi màn hình ẩn.** Đây là điểm dễ nhầm khi dùng với Compose.

### 4.3. WhileSubscribed: theo số lượng collector

```kotlin
val state = source.stateIn(
    scope = viewModelScope,
    started = SharingStarted.WhileSubscribed(
        stopTimeoutMillis = 5_000,
        replayExpirationMillis = Long.MAX_VALUE
    ),
    initialValue = UiState.Loading
)
```

- Có collector đầu tiên: upstream bắt đầu (hoặc khởi động lại nếu trước đó đã dừng).
- Có thêm collector: vẫn dùng upstream chia sẻ đó, **không chạy lại riêng** cho từng collector.
- Collector cuối cùng rời đi: đếm thời gian `stopTimeoutMillis`; nếu có collector trở lại trước khi hết thời gian, thường không cần dừng và khởi chạy lại upstream.
- Hết khoảng chờ mà vẫn không có collector: hủy việc thu thập upstream.
- `replayExpirationMillis` quyết định khoảng thời gian giữ dữ liệu phát lại **sau khi upstream đã dừng**; hết hạn thì `stateIn` đặt lại trạng thái về `initialValue`.

Cả hai thời gian đo bằng **mili giây** và phải không âm. Mặc định của `WhileSubscribed` là `stopTimeoutMillis = 0` và `replayExpirationMillis = Long.MAX_VALUE`. Như vậy, mặc định dừng upstream ngay khi hết collector nhưng vẫn giữ giá trị mới nhất vô thời hạn trong StateFlow, cho tới khi có thay đổi hoặc scope/đối tượng không còn.

## 5. Ví dụ vòng đời khi sử dụng WhileSubscribed(5_000)

Giả sử người dùng đang xem màn hình và ứng dụng chỉ có một ViewModel cùng một StateFlow, dùng `WhileSubscribed(stopTimeoutMillis = 5_000)`:

| Thời điểm giả định | Collector UI | Hoạt động upstream |
|---|---|---|
| Tạo ViewModel, chưa hiển thị | 0 | Chưa bắt đầu; `value` là `Loading`. |
| Mở màn hình | 1 | Bắt đầu thu thập Flow nguồn. |
| Thanh thống kê cũng quan sát | 2 | Dùng chung upstream đang hoạt động. |
| Mở màn hình khác | 0 | Bắt đầu khoảng chờ 5 giây. |
| Quay lại sau 2 giây | 1 | Khoảng dừng bị hủy, thường không cần chạy lại upstream. |
| Rời màn hình hơn 5 giây | 0 | Upstream ngừng thu thập. |
| Quay lại sau đó | 1 | Upstream được thu thập lại; giá trị cũ vẫn sẵn có nếu chưa hết thời gian replay. |

Đây là **dòng thời gian minh họa logic**, không phải cam kết thời điểm chính xác của scheduler. Giá trị được cache có thể đã cũ khi collector quay lại. Với Room, việc thu thập lại thường giúp nhận dữ liệu hiện tại; với Flow gọi mạng một lần, phải có chiến lược làm mới và báo trạng thái phù hợp.

`stopTimeoutMillis = 5_000` là một lựa chọn thường dùng để tránh khởi động lại nguồn liên tục khi UI tạm mất collector do chuyển màn hình ngắn hoặc tái tạo thành phần. Không phải mọi ứng dụng đều cần đúng 5 giây; cần cân đối độ nhạy cập nhật với chi phí giữ upstream.

## 6. Cách dùng stateIn trong ViewModel với Room

Giả sử ứng dụng học tập có Room lưu bài học, các bản ghi có thể được cập nhật sau khi đồng bộ offline.

### 6.1. DAO quan sát dữ liệu

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "lessons")
data class LessonEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val completed: Boolean
)

@Dao
interface LessonDao {
    @Query("SELECT * FROM lessons ORDER BY id")
    fun observeLessons(): Flow<List<LessonEntity>>
}
```

Flow của Room phát danh sách ban đầu và cập nhật khi những bảng liên quan bị vô hiệu hóa theo cơ chế quan sát của Room. Việc quan sát này hoạt động khi có collector; không cần mở một vòng polling thủ công.

### 6.2. State UI phân biệt đang tải, thành công và lỗi

```kotlin
sealed interface LessonsUiState {
    object Loading : LessonsUiState
    data class Ready(val lessons: List<LessonEntity>) : LessonsUiState
    data class Error(val message: String) : LessonsUiState
}
```

`Loading` khác với `Ready(emptyList())`: trường hợp thứ hai xác nhận đã có một kết quả hợp lệ nhưng không có bài học.

### 6.3. Chia sẻ trong ViewModel

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class LessonsViewModel(
    private val lessonDao: LessonDao
) : ViewModel() {

    private val states: Flow<LessonsUiState> =
        lessonDao.observeLessons()
            .map<List<LessonEntity>, LessonsUiState> { lessons ->
                LessonsUiState.Ready(lessons)
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(LessonsUiState.Error("Không thể tải bài học"))
            }

    val uiState: StateFlow<LessonsUiState> = states.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(
            stopTimeoutMillis = 5_000
        ),
        initialValue = LessonsUiState.Loading
    )
}
```

**Phân tích các quyết định:**

1. DAO xuất **cold Flow** đại diện cho dữ liệu Room.
2. `map` chuyển dữ liệu thành trạng thái UI, `catch` xử lý lỗi ở upstream theo hợp đồng sản phẩm.
3. `stateIn` nằm **sau** các phép biến đổi, nên chúng cũng được thực hiện chung trong lần thu thập upstream, tránh lặp công việc cho mỗi collector.
4. `viewModelScope` sở hữu coroutine chia sẻ; khi ViewModel bị hủy, coroutine liên quan được hủy.
5. `WhileSubscribed(5_000)` tránh duy trì query observer khi màn hình không còn ai quan sát lâu hơn khoảng chờ.
6. `uiState.value` luôn có giá trị. Compose có thể hiển thị `Loading` trước khi Room phát danh sách đầu tiên.

Nếu DAO phát lỗi liên tục, `catch` ở đây phát `Error` và upstream có thể kết thúc; `stateIn` không tự tạo chính sách retry. Với nghiệp vụ yêu cầu khôi phục tự động, hãy cân nhắc `retryWhen` có điều kiện và giới hạn phù hợp **trước** `stateIn`, hoặc khởi tạo lại nguồn khi có yêu cầu mới. Không dùng retry vô hạn cho mọi ngoại lệ.

### 6.4. Compose quan sát có xét vòng đời

```kotlin
@Composable
fun LessonsScreen(viewModel: LessonsViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        LessonsUiState.Loading -> CircularProgressIndicator()
        is LessonsUiState.Error -> Text(current.message)
        is LessonsUiState.Ready -> {
            Column {
                Text("Có " + current.lessons.size + " bài học")
                Text(
                    "Đã hoàn thành: " +
                        current.lessons.count { it.completed }
                )
            }
        }
    }
}
```

Giả sử project đã có Material 3, `lifecycle-runtime-compose` và các import Compose cần thiết. `collectAsStateWithLifecycle()` thu thập theo lifecycle của UI (mặc định khi lifecycle đạt ít nhất `STARTED`). Khi màn hình xuống dưới trạng thái đó, việc thu thập dừng; `WhileSubscribed` nhìn thấy thay đổi số collector và có thể dừng upstream sau timeout.

Nếu dùng `collectAsState()` thông thường ở một trường hợp không được điều khiển bằng lifecycle, nguồn có thể vẫn bị quan sát lâu hơn nhu cầu. Trong UI Android, nên cân nhắc API quan sát có xét vòng đời.

## 7. Đặt stateIn ở đâu để thật sự chia sẻ?

`stateIn` không phải bộ nhớ cache dùng chung toàn ứng dụng theo tên biến. Nó tạo **một StateFlow trên mỗi lần gọi**. Cần giữ lại instance đó trong một chủ sở hữu ổn định.

**Không nên tạo StateFlow trong thân Composable:**

```kotlin
// Minh họa điều cần tránh:
interface LessonsRepository {
    fun observeLessons(): Flow<List<Lesson>>
}

@Composable
fun BadScreen(repository: LessonsRepository, scope: CoroutineScope) {
    val state = repository.observeLessons().stateIn(
        scope,
        SharingStarted.WhileSubscribed(),
        emptyList()
    )
    // Mỗi lần composable chạy lại có thể tạo một StateFlow mới.
}
```

Các lần recomposition có thể tạo thêm nguồn chia sẻ, gây truy vấn lặp và khó hủy. Thay vào đó, khai báo `val uiState = ...stateIn(...)` một lần ở ViewModel như mục 6, rồi truyền cùng instance đến những thành phần cần quan sát.

**Phạm vi chia sẻ quyết định thời gian sống:**

- `viewModelScope`: phù hợp với trạng thái phục vụ một màn hình/nhóm màn hình có cùng ViewModel.
- Scope ứng dụng do kiến trúc quản lý: cân nhắc cho dữ liệu thực sự cần chia sẻ giữa nhiều ViewModel, có quy tắc hủy và giới hạn tài nguyên riêng.
- Scope chỉ sống trong một composable: phù hợp với việc thu thập cục bộ, nhưng thường không phải nơi giữ StateFlow cần được dùng ở nhiều màn hình.

Nếu mỗi màn hình có **ViewModel riêng** và mỗi ViewModel tự gọi `stateIn` trên cùng một cold Flow của repository, chúng vẫn tạo hai lần chia sẻ khác nhau. Nếu thật sự cần chia sẻ ở cấp repository, hãy xây dựng một StateFlow ổn định tại repository với scope có vòng đời rõ ràng, và xác định ai sở hữu scope ấy. Không tạo một scope không bao giờ hủy chỉ để tránh vài lời gọi lại.

## 8. replayExpirationMillis: giữ state hay đặt lại initialValue?

`WhileSubscribed` điều khiển riêng **dừng upstream** và **thời gian giữ giá trị gần nhất** sau khi đã dừng.

Ví dụ giữ trạng thái cũ sau khi rời màn hình:

```kotlin
val uiState = source.stateIn(
    scope = viewModelScope,
    started = SharingStarted.WhileSubscribed(
        stopTimeoutMillis = 5_000,
        replayExpirationMillis = Long.MAX_VALUE
    ),
    initialValue = LessonsUiState.Loading
)
```

Khi upstream dừng, `uiState.value` tiếp tục giữ trạng thái sau cùng. Khi có collector trở lại, UI có thể hiển thị nội dung cũ **ngay lập tức** trong lúc upstream đang phát giá trị mới. Điều này hữu ích khi dữ liệu cũ vẫn tạm chấp nhận được, nhưng không chứng minh rằng nội dung còn mới.

Ví dụ **đặt lại trạng thái** sau khi không còn ai quan sát:

```kotlin
val uiState = source.stateIn(
    scope = viewModelScope,
    started = SharingStarted.WhileSubscribed(
        stopTimeoutMillis = 5_000,
        replayExpirationMillis = 0
    ),
    initialValue = LessonsUiState.Loading
)
```

Sau khi hết 5 giây để dừng upstream, giá trị phát lại được reset về `Loading`. Khi có collector trở lại sau thời điểm đó, UI nhận trạng thái tải ban đầu và đợi upstream phát dữ liệu. Phương án này phù hợp nếu không muốn hiển thị dữ liệu được giữ lại sau lần ngừng quan sát; đổi lại có thể tạo cảm giác tải lại thường xuyên hơn.

Có thể chọn một khoảng giữ lại hữu hạn, ví dụ `replayExpirationMillis = 60_000` để reset sau khi upstream đã dừng thêm một phút. Thông số này **không** phải TTL của cache Room hay thời hạn dữ liệu trên server; nó chỉ chi phối trạng thái phát lại của StateFlow chia sẻ. Nếu cần xác định dữ liệu hết hạn theo thời điểm tải, hãy lưu thông tin như `lastUpdatedAt` và triển khai quy tắc làm mới tại tầng dữ liệu.

## 9. stateIn với combine: một state chung từ nhiều nguồn

Màn hình có thể cần phối hợp hai cold Flow: dữ liệu bài học trong Room và cài đặt “chỉ hiện bài chưa hoàn thành”. Thay vì mỗi widget tự thu thập và lọc, có thể kết hợp upstream **trước khi stateIn**:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

interface LessonSettings {
    fun observeOnlyIncomplete(): Flow<Boolean>
}

fun visibleLessonsFlow(
    dao: LessonDao,
    settings: LessonSettings
): Flow<List<LessonEntity>> =
    combine(
        dao.observeLessons(),
        settings.observeOnlyIncomplete()
    ) { lessons, onlyIncomplete ->
        if (onlyIncomplete) {
            lessons.filterNot { it.completed }
        } else {
            lessons
        }
    }
```

Tại ViewModel:

```kotlin
val visibleLessons: StateFlow<List<LessonEntity>> =
    visibleLessonsFlow(lessonDao, settings).stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = emptyList()
    )
```

Ở đây có một StateFlow chung cho kết quả đã lọc; mỗi collector chỉ nhìn thấy danh sách sau khi `combine` xử lý. Khi một trong hai nguồn phát giá trị mới, `combine` có thể tạo kết quả mới dựa trên các giá trị mới nhất đã nhận từ cả hai nguồn.

**Lưu ý:** Ví dụ này dùng `emptyList()` làm giá trị ban đầu để ngắn gọn. Nếu cần phân biệt “đang tải” với “không có dữ liệu”, hãy dùng kiểu UiState như mục 6. `combine` cần nhận được phát xạ đầu tiên từ **cả hai** upstream mới có thể tạo giá trị kết hợp ban đầu.

## 10. stateIn và shareIn: công cụ nào phù hợp?

Cả hai đều chia sẻ một cold Flow qua một scope nhưng có hợp đồng đầu ra khác nhau:

| Tiêu chí | `stateIn` | `shareIn` |
|---|---|---|
| Kiểu trả về | `StateFlow<T>` | `SharedFlow<T>` |
| Có `value` đọc đồng bộ | Có | Không có trên giao diện `SharedFlow` thông thường |
| Giá trị ban đầu | Có ở overload thường dùng | Không bắt buộc có; phụ thuộc upstream và `replay` |
| Giá trị phát lại | Một state mới nhất | Có thể cấu hình `replay = 0, 1, ...` |
| Các giá trị bằng nhau | Có cơ chế gộp theo `equals` | Không tự gộp theo nghĩa của StateFlow |
| Mục đích điển hình | Trạng thái màn hình hiện tại | Phát xạ chia sẻ không nhất thiết là state hiện tại |

**Chọn `stateIn`** khi UI cần biết trạng thái hiện tại ngay lúc đăng ký: danh sách đang hiển thị, tiến độ, kết quả tải, trạng thái kết nối.

**Cân nhắc `shareIn`** khi muốn chia sẻ phát xạ với cấu hình replay riêng. Một chuỗi sự kiện như “hiển thị snackbar” không tự động phù hợp để đưa vào StateFlow: nếu sự kiện mới bằng giá trị cũ, StateFlow có thể không phát lại, và collector mới có thể nhận trạng thái cũ. Hãy chọn cơ chế sự kiện dựa trên yêu cầu phân phối và vòng đời người nhận, tránh sử dụng StateFlow như hàng đợi sự kiện.

## 11. Dữ liệu offline và WorkManager: stateIn làm được gì?

Trong kiến trúc offline-first, **Room là nguồn dữ liệu lưu bền vững**, còn WorkManager dùng để lên lịch đồng bộ và thử lại khi điều kiện mạng phù hợp. `stateIn` có thể chia sẻ Flow quan sát Room cho UI:

```mermaid
flowchart LR
    A["Người dùng sửa bài học"] --> B["Repository lưu vào Room"]
    B --> C["Room Flow"]
    C --> D["map / combine / catch"]
    D --> E["stateIn tại ViewModel"]
    E --> F["Compose: collectAsStateWithLifecycle"]
    B --> G["WorkManager đồng bộ khi có mạng"]
    G --> H["Cập nhật kết quả vào Room"]
    H --> C
```

Trong luồng này:

1. Khi offline, ghi thay đổi vào Room; UI tiếp tục quan sát bản ghi cục bộ.
2. WorkManager xử lý tác vụ đồng bộ với ràng buộc mạng và chính sách thử lại do repository/worker xác định.
3. Khi kết quả đồng bộ cập nhật Room, Flow đang được collect phát dữ liệu mới; `stateIn` chuyển cho UI theo state mới.
4. Khi không có collector, `WhileSubscribed` có thể dừng quan sát; Room vẫn giữ dữ liệu, WorkManager vẫn được điều phối độc lập theo chính sách công việc đã lên lịch.

`stateIn` **không** lưu dữ liệu sang đĩa, không làm yêu cầu mạng tiếp tục sau khi tiến trình bị kết thúc, không tự tạo retry và không thay thế WorkManager. `viewModelScope` cũng không bảo đảm công việc tồn tại sau process death. Nếu ứng dụng cần phát hành lên Google Play và hoạt động tin cậy trên thiết bị nhiều cấu hình, phải kiểm thử các tình huống offline, bị hệ thống kết thúc, cấp lại kết nối và cập nhật màn hình.

## 12. Tối ưu hiệu năng mà không làm mất dữ liệu

`stateIn` có thể giảm việc thực hiện trùng upstream **khi cùng một instance được nhiều collector dùng chung**. Tuy nhiên, việc tạo StateFlow không tự giảm số lần gọi API khi nhiều ViewModel khác nhau tạo những StateFlow độc lập; cũng không tự giải quyết các phép tính nặng trên Main.

Một số điểm cần đánh giá:

- **Vị trí đặt phép biến đổi:** `map`, `combine`, `catch` trước `stateIn` được chia sẻ trong upstream; phép `map` đặt sau `stateIn` sẽ hoạt động riêng với từng collector nếu mỗi collector tự gọi.
- **Khối lượng state:** StateFlow luôn giữ một giá trị mới nhất; tránh nhét bộ dữ liệu rất lớn hoặc đối tượng giữ tài nguyên không cần thiết vào `value`.
- **Bình đẳng dữ liệu:** StateFlow gộp giá trị bằng nhau theo `equals`. Nếu sửa một `MutableList` tại chỗ rồi gán lại cùng đối tượng, UI có thể không nhận thông báo như mong đợi. Ưu tiên phát ra cấu trúc state bất biến mới.
- **Số collector:** Dù upstream được chia sẻ, mỗi collector vẫn phải nhận/cập nhật trạng thái của riêng mình; tránh quan sát lặp lại một StateFlow trong nhiều vị trí không cần thiết.
- **Chi phí làm nóng:** `Eagerly` có thể tốn mạng/CPU ngay cả khi chưa hiển thị. `WhileSubscribed` giảm tài nguyên nhàn rỗi, nhưng có thể khởi chạy lại upstream sau timeout.
- **Dữ liệu cũ:** Giữ replay không đồng nghĩa dữ liệu còn mới; UI có thể cần cờ đang làm mới, timestamp hoặc hành động refresh riêng.

### Bảng quyết định nhanh

| Tình huống sản phẩm | Chính sách khởi đầu nên cân nhắc | Lý do |
|---|---|---|
| State một màn hình Compose, chỉ cần cập nhật khi người dùng xem | `WhileSubscribed(5_000)` | Tránh duy trì observer khi UI không hoạt động lâu; giảm restart do ngắt quãng ngắn. |
| Dữ liệu phải liên tục được theo dõi trong toàn bộ vòng đời scope | `Eagerly` | Khởi chạy nguồn dù chưa có collector. |
| Chỉ muốn tải sau lần mở đầu tiên nhưng giữ nguồn đến khi scope bị hủy | `Lazily` | Trì hoãn lần bắt đầu, sau đó duy trì. |
| Nội dung cũ được phép hiển thị khi quay lại | `WhileSubscribed` với replay mặc định | StateFlow giữ giá trị sau cùng khi upstream dừng. |
| Muốn bắt đầu lại từ Loading khi quay lại sau một lần dừng | `WhileSubscribed(..., replayExpirationMillis = 0)` | Đặt lại state về initial sau khi upstream dừng. |

Các lựa chọn trên là điểm khởi đầu để thiết kế. Hãy đo số lần upstream chạy, thời gian cần cập nhật, chi phí giữ observer và nhu cầu tươi mới của dữ liệu trên thiết bị thực tế.

## 13. Kiểm thử hành vi chia sẻ và chính sách đăng ký

Một phép kiểm thử có ý nghĩa là xác nhận **hai collector trên cùng StateFlow chỉ khởi động upstream một lần**. Dùng `kotlinx-coroutines-test` để điều khiển lịch thực thi. Ví dụ minh họa cho project có `kotlinx-coroutines-test` và JUnit:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SharingTest {
    @Test
    fun twoCollectorsUseOneUpstream() = runTest {
        var starts = 0
        val upstream = flow {
            starts += 1
            emit(42)
            awaitCancellation() // Giữ nguồn còn hoạt động.
        }

        val state = upstream.stateIn(
            scope = backgroundScope,
            started = SharingStarted.WhileSubscribed(),
            initialValue = 0
        )

        val first = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) { state.collect() }

        val second = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) { state.collect() }

        runCurrent()
        assertEquals(1, starts)
        assertEquals(42, state.value)

        first.cancel()
        second.cancel()
    }
}
```

`backgroundScope` được dọn dẹp khi `runTest` kết thúc, thích hợp để giữ các collector liên tục. `UnconfinedTestDispatcher` giúp khởi động collector trong test một cách chủ động; không nên suy ra thứ tự thực thi tương tự trên app sản xuất.

Để kiểm thử timeout, có thể xây dựng test riêng với `advanceTimeBy(...)` và `runCurrent()` nhằm kiểm tra khi collector cuối rời đi thì upstream chưa dừng trước `stopTimeoutMillis` và dừng sau đó. Nếu dùng `replayExpirationMillis = 0`, xác minh `state.value` trở về `initialValue` sau khi nguồn đã dừng. Tránh kiểm tra thời gian thật bằng `Thread.sleep` vì làm test chậm và khó ổn định.

Ngoài unit test, trên thiết bị/emulator có thể quan sát Logcat và Android Studio Profiler khi chuyển màn hình, xoay thiết bị và trở lại ứng dụng. Dùng log tại vị trí bắt đầu upstream hoặc metric của repository để phát hiện truy vấn/lời gọi mạng phát sinh ngoài dự kiến. Khi đo hiệu năng, tách thời gian load thật khỏi thời gian UI nhận và vẽ state.

## 14. Lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Nhiều widget làm phát sinh nhiều request | Mỗi widget tạo StateFlow riêng hoặc collect trực tiếp cold Flow. | Giữ một StateFlow tại ViewModel/repository phù hợp và chia sẻ instance. |
| UI không được cập nhật khi màn hình ẩn | `WhileSubscribed` đã dừng upstream do hết collector. | Xem lại nhu cầu; nếu cần theo dõi liên tục, chọn scope/chính sách thích hợp. |
| Quay lại màn hình thấy dữ liệu cũ rồi mới dữ liệu mới | Replay của StateFlow được giữ sau khi upstream dừng. | Chấp nhận cache có chủ đích, thêm trạng thái làm mới hoặc chọn replay expiration phù hợp. |
| Lần mở lại luôn thấy Loading | `replayExpirationMillis = 0` đặt lại initialValue. | Xem xét giữ replay hoặc hiển thị loading nhẹ hơn. |
| Eagerly gọi mạng ngay cả khi chưa mở màn hình | Chính sách bắt đầu upstream ngay trong scope. | Chuyển sang Lazily/WhileSubscribed nếu nhu cầu chỉ theo collector. |
| Sau khi rời màn hình dữ liệu vẫn được thu thập | `Lazily` không dừng sau lần đăng ký đầu tiên, hoặc scope sống lâu. | Dùng WhileSubscribed hoặc điều chỉnh scope cho đúng vòng đời. |
| Thay đổi thuộc tính nhưng Compose không vẽ lại | Dùng đối tượng mutable và phát state bằng giá trị được coi là bằng nhau. | Tạo state bất biến mới; kiểm tra `equals`. |
| Bắt lỗi trước stateIn nhưng không tự phục hồi | Upstream lỗi và kết thúc sau `catch`. | Thiết kế retry/restart có chủ đích, kiểm tra lỗi tạm thời. |
| Có stateIn nhưng UI vẫn giật | Đoạn upstream blocking/CPU lớn vẫn chạy trên Main. | Chọn dispatcher/API bất đồng bộ phù hợp. |
| App bị kill thì “mất cache” | StateFlow giữ state trong RAM của tiến trình. | Room/DataStore cho dữ liệu bền vững; WorkManager cho công việc nền phù hợp. |

## 15. Bài tập tự thực hành

### Bài 1 — Đọc chính sách

Một ViewModel có nguồn `Flow<List<Lesson>>` và tạo state với `SharingStarted.WhileSubscribed(stopTimeoutMillis = 5_000)`. Có hai collector đang hoạt động. Khi cả hai dừng rồi một collector quay lại sau 3 giây, upstream có cần khởi động lại hay không? Nếu quay lại sau 10 giây thì sao? Giả sử replay giữ mặc định, state hiện tại còn được đọc ngay không?

### Bài 2 — Chọn chính sách

Chọn một trong ba chính sách `Eagerly`, `Lazily` và `WhileSubscribed` cho mỗi trường hợp, kèm lý do:

1. Màn hình danh sách ghi chú chỉ quan sát Room khi người dùng xem.
2. Bộ theo dõi cần hoạt động trong toàn bộ thời gian của một scope ứng dụng có chủ sở hữu, kể cả chưa có UI quan sát.
3. Nguồn nặng chỉ được bật sau lần đăng ký đầu tiên, nhưng một khi bật phải tiếp tục đến hết vòng đời scope.

### Bài 3 — Phát hiện lỗi chia sẻ

Hàm sau được gọi trực tiếp từ hai composable khác nhau:

```kotlin
fun createState(
    repository: LessonsRepository,
    scope: CoroutineScope
): StateFlow<List<Lesson>> =
    repository.observeLessons().stateIn(
        scope,
        SharingStarted.WhileSubscribed(5_000),
        emptyList()
    )
```

Vì sao hai composable có thể vẫn kích hoạt hai upstream? Hãy đề xuất vị trí khai báo và cách truyền state.

### Bài 4 — Dữ liệu cũ và dữ liệu mới

Một ứng dụng cần hiển thị ngay dữ liệu gần nhất sau khi quay về màn hình, đồng thời làm mới từ Room. Bạn sẽ chọn `replayExpirationMillis` mặc định hay `0`? Nếu yêu cầu sản phẩm thay đổi thành “không được hiển thị state cũ khi quay lại sau khi upstream dừng”, bạn sẽ đổi cấu hình thế nào?

### Bài 5 — Kiến trúc offline-first

Thiết kế luồng dữ liệu cho ứng dụng ghi chú: người dùng chỉnh sửa, dữ liệu lưu Room, WorkManager đồng bộ khi có mạng, Compose quan sát UI. Chỉ ra vị trí của `Flow`, `stateIn`, `viewModelScope` và vì sao `stateIn` không đủ để bảo đảm đồng bộ khi ứng dụng bị kết thúc.

### Tự đối chiếu

**Bài 1.** Khi quay lại sau 3 giây, vẫn trong cửa sổ 5 giây nên nguồn thường tiếp tục mà không restart. Sau 10 giây, upstream đã được yêu cầu dừng và sẽ thu thập lại khi có collector mới. Với replay mặc định của `WhileSubscribed`, StateFlow giữ giá trị gần nhất trong RAM và collector mới nhận ngay giá trị ấy, trước khi nguồn phát dữ liệu mới.

**Bài 2.** (1) `WhileSubscribed` (thường với stop timeout ngắn); (2) `Eagerly` nếu thật sự phải theo dõi liên tục trong scope được quản lý; (3) `Lazily`. Cần chắc chắn scope có vòng đời/hủy đúng trong mọi trường hợp.

**Bài 3.** Mỗi lời gọi `stateIn` tạo một StateFlow chia sẻ riêng. Nên đặt một thuộc tính `val uiState` tại ViewModel hoặc repository có scope quản lý, rồi truyền cùng instance tới các composable.

**Bài 4.** Giữ replay mặc định để hiển thị state gần nhất. Nếu muốn reset sau khi nguồn dừng, dùng `replayExpirationMillis = 0`, với `initialValue` là trạng thái khởi đầu có nghĩa (ví dụ `Loading`). Việc reset không xóa dữ liệu trong Room và không tự quyết định dữ liệu server còn mới hay không.

**Bài 5.** DAO phát `Flow` từ Room; repository xử lý lưu và đồng bộ; ViewModel dùng `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...), initialValue)` để cung cấp một StateFlow cho Compose. WorkManager được lên lịch với ràng buộc/retry phù hợp; dữ liệu/cờ chờ đồng bộ phải lưu bền vững trong Room. StateFlow chỉ giữ trạng thái trong bộ nhớ, không thay thế lưu trữ hay lập lịch công việc.

## 16. Ghi nhớ

- **`stateIn`** chia sẻ một upstream trong **một scope và một instance StateFlow**, giúp nhiều collector dùng chung trạng thái hiện tại.
- **`Eagerly`** bắt đầu ngay; **`Lazily`** bắt đầu khi có collector đầu tiên rồi tiếp tục; **`WhileSubscribed`** bắt đầu/dừng theo số lượng collector cùng các khoảng timeout.
- **`stopTimeoutMillis`** quyết định bao lâu sau collector cuối rời đi thì upstream ngừng; **`replayExpirationMillis`** quyết định giữ giá trị đã phát sau khi ngừng bao lâu.
- **`initialValue`** phải mang ý nghĩa rõ ràng; dùng trạng thái `Loading` riêng khi cần phân biệt chưa tải với kết quả rỗng.
- Trong Android, **ViewModel + stateIn + collectAsStateWithLifecycle** là cách phổ biến để trình bày trạng thái màn hình; **Room** lưu dữ liệu bền vững, còn **WorkManager** xử lý công việc đồng bộ nền theo chính sách lập lịch riêng.

Lựa chọn chính sách chia sẻ phải bắt nguồn từ yêu cầu sản phẩm: dữ liệu có cần cập nhật khi không có người xem không, có được phép hiển thị giá trị cũ không, việc khởi chạy upstream tốn bao nhiêu tài nguyên, và phạm vi nào sở hữu luồng đó. Khi trả lời rõ các câu hỏi này, `stateIn` vừa giúp tránh làm lại công việc, vừa giữ hành vi giao diện có thể dự đoán khi người dùng di chuyển giữa các màn hình.
