# Phân biệt luồng dữ liệu cold với StateFlow và SharedFlow

Một ứng dụng Android viết bằng **Kotlin và Jetpack Compose** thường có nhiều nguồn thay đổi theo thời gian: Room phát danh sách ghi chú khi cơ sở dữ liệu thay đổi, ViewModel giữ trạng thái màn hình, còn thao tác lưu thành công có thể phát tín hiệu hiển thị Snackbar. Kotlin Coroutines cung cấp **Flow**, **StateFlow** và **SharedFlow** để mô tả các luồng này, nhưng chúng có quy tắc khởi chạy, chia sẻ và phát lại khác nhau.

Bài thuộc chương **Flow** trong lộ trình **Android Application Development**. Ta sẽ phân biệt **cold Flow** với hai kiểu **hot Flow**, sau đó áp dụng vào kiến trúc **Compose → ViewModel → Repository/Room** và liên hệ đến ứng dụng offline-first dùng WorkManager.

> **Quy tắc chọn nhanh:** Cold Flow phù hợp khi mỗi collector chủ động chạy một pipeline dữ liệu; StateFlow dành cho **trạng thái hiện tại**; SharedFlow dành cho **phát nhiều giá trị đến những collector theo dõi**, với chính sách phát lại và bộ đệm tùy chọn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thời điểm bắt đầu và số lần thực thi upstream của cold Flow.
2. Phân biệt giá trị hiện tại của StateFlow với các giá trị được SharedFlow phát cho subscriber.
3. Hiểu cách `replay`, `extraBufferCapacity`, `onBufferOverflow` và tốc độ collector ảnh hưởng việc nhận dữ liệu.
4. Biết khi nào cần `stateIn` hoặc `shareIn` để chia sẻ một nguồn cold Flow.
5. Chuyển dữ liệu Room thành `StateFlow` ở ViewModel và quan sát bằng Compose theo vòng đời.
6. Không dùng một luồng sự kiện tạm thời làm kho lưu trữ dữ liệu nghiệp vụ.
7. Viết kiểm thử chứng minh sự khác nhau giữa cold, StateFlow và SharedFlow.

## 2. Khái niệm cơ bản: Flow và collector

`Flow<T>` là giao diện mô tả chuỗi giá trị bất đồng bộ kiểu `T`. Một Flow có thể phát một, nhiều hoặc không có giá trị. Nơi gửi được gọi là **producer/upstream**, nơi nhận gọi là **collector/downstream**.

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.runBlocking

fun numbers(): Flow<Int> = flow {
    emit(1)
    emit(2)
    emit(3)
}

fun main() = runBlocking {
    numbers().collect { number ->
        println(number)
    }
}
```

Kết quả:

```text
1
2
3
```

- `flow { ... }` tạo một **cold Flow**.
- `emit(...)` đưa giá trị mới vào pipeline.
- `collect { ... }` là terminal operator bắt đầu thu thập và xử lý các giá trị.
- `collect` là hàm suspend, phải gọi trong coroutine hoặc hàm suspend.
- Các operator như `map`, `filter`, `combine` thường chỉ mô tả cách xử lý; công việc nguồn cold Flow thực sự bắt đầu khi có terminal operator.

**Điều cần nhớ:** `StateFlow<T>` và `SharedFlow<T>` đều kế thừa `Flow<T>`. Vì vậy, một biến được khai báo là `Flow<T>` có thể trỏ đến luồng cold **hoặc hot**; muốn biết hành vi phải nhìn cách luồng được tạo và chia sẻ.

## 3. Cold Flow: upstream chạy riêng cho mỗi collection

Cold Flow thường hoạt động theo nguyên tắc **lazy**: việc tạo đối tượng Flow chưa chạy code bên trong builder. Mỗi lần `collect` sẽ thực thi pipeline nguồn mới.

```kotlin
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking

fun main() = runBlocking {
    var startCount = 0

    val source = flow {
        startCount++
        println("Bắt đầu upstream: " + startCount)
        emit("Ghi chú A")
        emit("Ghi chú B")
    }

    println("Sau khi tạo Flow: " + startCount)

    println("Collector 1: " + source.toList())
    println("Collector 2: " + source.toList())
}
```

Kết quả dự kiến:

```text
Sau khi tạo Flow: 0
Bắt đầu upstream: 1
Collector 1: [Ghi chú A, Ghi chú B]
Bắt đầu upstream: 2
Collector 2: [Ghi chú A, Ghi chú B]
```

Hai lần `toList()` là hai lần thu thập riêng biệt. Dù `source` chỉ được tạo một lần, code nguồn chạy **hai lần**.

```mermaid
sequenceDiagram
    participant A as Collector A
    participant S as Cold Flow
    participant B as Collector B
    A->>S: collect()
    S-->>A: Chạy upstream riêng, phát A và B
    B->>S: collect()
    S-->>B: Chạy upstream mới, phát A và B
```

Với nguồn thực hiện HTTP request hoặc tính toán tốn kém, hai collector độc lập có thể gây hai lần làm việc. Tuy vậy, đây không phải lỗi: khi muốn mỗi người gọi có một phiên làm việc riêng, cold Flow rất hợp lý.

### 3.1. Cold không có nghĩa “phát một lần”

Một cold Flow có thể phát dữ liệu liên tục:

```kotlin
fun ticker(): Flow<Long> = flow {
    var tick = 0L

    while (true) {
        emit(tick++)
        delay(1_000)
    }
}
```

Ví dụ cần import `delay` của Kotlin Coroutines. Mỗi collector có bộ đếm riêng bắt đầu từ 0. Cold Flow còn có thể quan sát thay đổi từ một nguồn bên ngoài và phát nhiều lần khi collector vẫn hoạt động.

### 3.2. Flow do Room DAO trả về thường là cold

```kotlin
@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>
}
```

Một truy vấn quan sát Room thường trả **cold Flow**: khi một collector bắt đầu thu thập, Room quan sát truy vấn và có thể phát lại danh sách khi bảng thay đổi. Nếu hai màn hình cùng collect nguồn này độc lập, có thể tồn tại hai pipeline thu thập riêng.

Đừng nhầm “có nhiều emission khi database cập nhật” với “hot”. **Cold/hot nói về quan hệ giữa nguồn và collector**, không nói về số lần dữ liệu thay đổi.

### 3.3. Khi nào nên giữ cold Flow?

- Mỗi lần gọi phải thực hiện một tác vụ hoặc truy vấn riêng.
- Kết quả phụ thuộc tham số của một người gọi cụ thể.
- Pipeline dễ tái sử dụng và có thể hủy cùng coroutine gọi nó.
- Repository cung cấp một nguồn dữ liệu, để tầng sở hữu màn hình quyết định chia sẻ hay không.

Nếu nhiều collector cần quan sát cùng một upstream đắt đỏ, hãy cân nhắc chuyển luồng thành dạng chia sẻ ở ViewModel hoặc phạm vi phù hợp.

## 4. Hot Flow: nguồn được chia sẻ tồn tại độc lập với từng collector

Khác cold Flow, **hot Flow** được điều khiển bởi một nguồn phát hoặc một coroutine chia sẻ. Một collector mới đến không nhất thiết khiến toàn bộ producer chạy lại từ đầu.

```mermaid
flowchart TD
    P[Producer / nguồn dữ liệu được chia sẻ] --> H[Hot Flow]
    H --> A[Collector A]
    H --> B[Collector B]
    H --> C[Collector C]
```

`StateFlow` và `SharedFlow` là hai hot Flow phổ biến trong Kotlin Coroutines. Điểm khác nhau chính là **giá trị hiện tại** so với **cách phát và phát lại các emission**.

Cần phân biệt thêm: một hot Flow tạo từ `stateIn`/`shareIn` vẫn có thể **dừng rồi khởi động lại việc collect upstream** theo chiến lược `SharingStarted`. Bản thân đối tượng hot Flow còn tồn tại trong scope; chính upstream của nó được bật/tắt tùy số subscriber.

## 5. StateFlow: một giá trị trạng thái hiện tại

`StateFlow<T>` luôn có một **giá trị hiện tại**. Bất cứ lúc nào, bạn có thể đọc giá trị đó qua `value`. Một collector mới có thể nhận giá trị hiện hành mà không phải chờ sự kiện mới.

### 5.1. Tạo StateFlow và chỉ cho UI quyền đọc

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class CounterUiState(
    val count: Int = 0,
    val isLoading: Boolean = false
)

class CounterStore {
    private val _uiState = MutableStateFlow(CounterUiState())

    val uiState: StateFlow<CounterUiState> =
        _uiState.asStateFlow()

    fun increment() {
        _uiState.update { current ->
            current.copy(count = current.count + 1)
        }
    }
}
```

`MutableStateFlow` cung cấp quyền cập nhật; `StateFlow` là bản chỉ đọc. `update` tạo state mới theo giá trị hiện có, thích hợp khi nhiều coroutine cùng có khả năng thay đổi state.

Nhờ `CounterUiState()`, luồng có giá trị khởi đầu ngay từ lúc tạo. Đây là khác biệt quan trọng với `SharedFlow`, vốn không bắt buộc phải có giá trị.

### 5.2. Collector mới nhận trạng thái mới nhất

Giả sử:

```text
t0: state.value = 0
t1: state.value = 1
t2: state.value = 2
t3: Collector B mới bắt đầu collect
```

Collector B nhận **2** như giá trị hiện tại, thay vì bắt đầu đọc lại lịch sử `0`, `1` rồi `2`.

`StateFlow` giữ một state mới nhất trong bộ nhớ. Nó không phải database, không bảo đảm trạng thái còn sau khi tiến trình bị hủy, và không có kho lưu các sự kiện đã xảy ra.

### 5.3. Equality-based conflation và collector chậm

`StateFlow` dùng so sánh `Any.equals` để gộp các cập nhật bằng nhau. Nếu liên tục gán cùng một đối tượng giá trị:

```kotlin
val message = MutableStateFlow("Sẵn sàng")

message.value = "Sẵn sàng" // Giá trị bằng nhau.
message.value = "Đang tải"
message.value = "Hoàn tất"
```

Collector có thể không nhận một emission mới cho lần gán chuỗi `"Sẵn sàng"` thứ hai. Nếu producer cập nhật `"Đang tải"` rồi `"Hoàn tất"` rất nhanh, collector chậm có thể chỉ thấy trạng thái cuối cùng. Đây là cách tối ưu phù hợp với **trạng thái hiện tại**, nhưng không phù hợp với nhu cầu “xử lý từng sự kiện đúng một lần”.

Đừng sửa dữ liệu bất biến giả bằng cách mutate `MutableList` trong cùng đối tượng state rồi gán lại object cũ. Hãy dùng `data class`, `copy` và collection mới để tránh cập nhật bị bỏ qua.

### 5.4. Khi nào dùng StateFlow?

- Trạng thái `Loading / Content / Error` của màn hình.
- Danh sách hiện được chọn/lọc.
- Trạng thái đăng nhập, bộ lọc hoặc tab mà người quan sát cần biết giá trị **hiện thời**.
- Kết quả tính từ repository/Room, được ViewModel chia sẻ với UI.

Nếu muốn gửi “Hiện Snackbar” hai lần với cùng văn bản hoặc “Điều hướng đến màn hình X” như hai thao tác độc lập, dùng StateFlow chỉ chứa một chuỗi có thể làm mất thao tác thứ hai do phép so sánh bằng nhau.

## 6. SharedFlow: phát giá trị đến nhiều collector

`SharedFlow<T>` là hot Flow cho phép nhiều collector theo dõi cùng một nguồn phát. Khác StateFlow, SharedFlow:

- Không bắt buộc có giá trị ban đầu.
- Có thể đặt `replay = 0` để **không phát lại emission cũ** cho collector mới.
- Có thể phát nhiều giá trị trùng nhau mà không tự gộp theo `equals`.
- Hỗ trợ bộ đệm và chính sách xử lý collector chậm.

Ví dụ ViewModel muốn phát thông báo phụ trợ:

```kotlin
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow

class MessageBus {
    private val _messages = MutableSharedFlow<String>(
        replay = 0,
        extraBufferCapacity = 1
    )

    val messages: SharedFlow<String> =
        _messages.asSharedFlow()

    suspend fun publish(text: String) {
        _messages.emit(text)
    }
}
```

Nếu hai collector đang thu thập, cả hai có thể nhận `publish("Đã lưu")`. Nếu gọi hai lần, mỗi lần là một emission riêng, kể cả văn bản giống nhau.

**Điều kiện quan trọng:** Với `replay = 0`, collector đăng ký **sau khi đã phát** không nhận lại thông báo cũ. Điều này thường mong muốn với Snackbar tạm thời.

### 6.1. Ba tham số quyết định hành vi

```kotlin
import kotlinx.coroutines.channels.BufferOverflow

val events = MutableSharedFlow<String>(
    replay = 0,
    extraBufferCapacity = 1,
    onBufferOverflow = BufferOverflow.DROP_OLDEST
)
```

| Tham số | Công dụng | Lưu ý |
| --- | --- | --- |
| `replay` | Số giá trị gần nhất được phát lại cho collector mới. | `0` không phát lại; `1` giữ một giá trị lịch sử. |
| `extraBufferCapacity` | Vùng đệm bổ sung cho subscriber đang hoạt động nhưng chậm. | Không lưu sự kiện để chuyển cho subscriber chưa đăng ký. |
| `onBufferOverflow` | Quy tắc khi buffer đầy. | Mặc định `SUSPEND`; chính sách drop yêu cầu có vùng đệm/replay. |

Các chính sách tràn bộ đệm:

- `SUSPEND`: producer có thể phải chờ subscriber chậm.
- `DROP_OLDEST`: bỏ giá trị cũ để có chỗ cho giá trị mới.
- `DROP_LATEST`: bỏ giá trị đang đến nếu bộ đệm đã đầy.

`MutableSharedFlow()` mặc định dùng `replay = 0`, `extraBufferCapacity = 0`, `onBufferOverflow = SUSPEND`. Khi có subscriber nhưng subscriber chưa sẵn sàng, `emit` có thể phải suspend; khi **không có subscriber**, chỉ những giá trị nằm trong replay cache mới có cơ hội được nhận sau này.

### 6.2. Có `extraBufferCapacity` vẫn có thể mất sự kiện

```kotlin
val events = MutableSharedFlow<String>(
    replay = 0,
    extraBufferCapacity = 10
)

events.emit("Đã lưu")
```

Nếu dòng `emit` chạy **trước khi có collector**, thông điệp không nằm trong replay cache vì `replay = 0`. Collector xuất hiện sau đó sẽ không nhận lại `"Đã lưu"`. `extraBufferCapacity = 10` phục vụ xử lý subscriber chậm khi đang hoạt động, không biến SharedFlow thành hàng đợi lưu lâu dài.

### 6.3. Phân biệt `emit` và `tryEmit`

- `emit(value)` là hàm suspend, có thể đợi khi chính sách buffer là `SUSPEND`.
- `tryEmit(value)` thử phát ngay và trả `Boolean`, không suspend.

Một trường hợp dễ hiểu sai:

```kotlin
val signal = MutableSharedFlow<Int>() // replay = 0

val ok = signal.tryEmit(42)
println(ok) // Có thể là true khi không có subscriber.
```

Nếu **không có subscriber**, `tryEmit` có thể trả `true` dù giá trị `42` bị loại ngay. Giá trị trả về **không chứng minh đã có người xử lý**.

Khi nghiệp vụ yêu cầu mọi thao tác đều phải được tiếp nhận, cần thiết kế trạng thái chờ xác nhận hoặc hàng đợi lưu bền vững. Không nên coi `SharedFlow` trong RAM là giao hàng đáng tin cậy sau crash.

### 6.4. Replay cho collector mới

```kotlin
val announcements = MutableSharedFlow<String>(replay = 2)

announcements.emit("Khởi động")
announcements.emit("Đang tải")
announcements.emit("Sẵn sàng")
```

Collector mới sẽ có thể nhận `"Đang tải"` và `"Sẵn sàng"` từ replay cache trước khi nhận giá trị tiếp theo. Nếu đây là luồng thông báo Snackbar, phát lại có thể làm UI hiển thị thông báo cũ khi xoay màn hình; vì vậy, hãy chọn replay theo yêu cầu thực tế.

## 7. Bảng so sánh cold Flow, StateFlow và SharedFlow

| Tiêu chí | Cold Flow tạo bởi `flow { }` | StateFlow | SharedFlow |
| --- | --- | --- | --- |
| Bắt đầu nguồn | Mỗi lần collect thường chạy upstream riêng. | Giá trị state tồn tại độc lập với collector. | Producer/luồng chia sẻ tồn tại độc lập với từng collector. |
| Cần giá trị ban đầu | Không. | **Có.** | Không. |
| Có `value` | Không trong API Flow chung. | **Có.** | Không; có `replayCache`. |
| Collector mới | Chạy nguồn của riêng mình. | Nhận state mới nhất. | Nhận tối đa `replay` giá trị đã giữ. |
| Emission trùng nhau | Tùy nguồn. | Cập nhật bằng nhau theo `equals` bị gộp. | Có thể phát các giá trị trùng nhau. |
| Collector chậm | Theo suspension/buffering của pipeline. | Có thể bỏ trạng thái trung gian. | Theo buffer, overflow và replay. |
| `collect` kết thúc bình thường | Có thể, nếu nguồn hoàn tất. | Không tự hoàn tất bình thường. | Không tự hoàn tất bình thường. |
| Lỗi | Nguồn có thể ném lỗi cho collector. | Không có trạng thái hoàn tất/lỗi tích hợp; nên biểu diễn lỗi bằng state. | Không có trạng thái hoàn tất/lỗi tích hợp; nên biểu diễn lỗi bằng dữ liệu hoặc logic phù hợp. |
| Vai trò Android | DAO Room, truy vấn, pipeline lấy dữ liệu. | `ViewModel.uiState` được Compose quan sát. | Tín hiệu broadcast/tác dụng phụ tạm thời. |

### 7.1. Dòng thời gian hai collector

Giả sử producer phát `A`, `B`, `C`; collector thứ hai bắt đầu sau khi `B` đã được phát.

| Loại luồng | Collector thứ hai nhận gì khi đến muộn? |
| --- | --- |
| Cold Flow | Nguồn riêng bắt đầu; thường nhận giá trị từ đầu theo pipeline của collector đó. |
| StateFlow, state đang là `B` | Nhận `B` là giá trị hiện tại; sau đó có thể nhận `C`. |
| SharedFlow với `replay = 0` | Không nhận lại `A/B`; chờ `C` hoặc giá trị mới. |
| SharedFlow với `replay = 1` | Có thể nhận `B` là giá trị cuối trong replay cache, sau đó nhận `C`. |

Khi nói “nhận `C`”, cần hiểu đây là kịch bản minh họa; collector chậm, hủy coroutine hoặc chính sách overflow có thể làm thay đổi lịch trình nhận thực tế.

## 8. Chuyển cold Flow thành hot bằng `stateIn` và `shareIn`

Một repository có thể cung cấp cold Flow, còn màn hình chỉ muốn một state đang được chia sẻ. Hai operator thường dùng:

- `stateIn(scope, started, initialValue)` → tạo **StateFlow** từ upstream.
- `shareIn(scope, started, replay)` → tạo **SharedFlow** từ upstream.

### 8.1. StateFlow từ dữ liệu repository

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val notes: StateFlow<List<Note>> =
        repository.observeNotes()
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )
}
```

Giả sử `repository.observeNotes()` là cold Flow từ Room. Với `stateIn`, nhiều thành phần cùng quan sát `notes` trong ViewModel nhận dữ liệu từ **một pipeline chia sẻ**, thay vì vô tình tạo nhiều collector độc lập ở repository.

`initialValue = emptyList()` có thể là ví dụ tốt cho màn hình đơn giản; nếu cần phân biệt **đang tải** và **danh sách thực sự rỗng**, dùng một kiểu `UiState.Loading/Ready/Error`.

### 8.2. SharedFlow từ dữ liệu nguồn

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.shareIn

fun shareUpdates(
    updates: Flow<String>,
    scope: CoroutineScope
): SharedFlow<String> =
    updates.shareIn(
        scope = scope,
        started = SharingStarted.WhileSubscribed(5_000),
        replay = 0
    )
```

`shareIn` hữu ích nếu nhiều collector cần cùng một nguồn cập nhật nhưng không cần `value` và giá trị ban đầu của StateFlow. Scope cần có chủ sở hữu rõ ràng để tránh producer chạy không đúng vòng đời.

### 8.3. Các chiến lược `SharingStarted`

| Chiến lược | Hành vi upstream |
| --- | --- |
| `SharingStarted.Eagerly` | Bắt đầu thu thập upstream ngay khi tạo luồng chia sẻ trong scope. |
| `SharingStarted.Lazily` | Bắt đầu khi subscriber đầu tiên xuất hiện, sau đó tiếp tục khi scope còn. |
| `SharingStarted.WhileSubscribed(5_000)` | Thu thập khi có subscriber; sau khi không còn subscriber khoảng **5 giây**, dừng upstream. |

Cần hiểu đúng:

1. `WhileSubscribed` **không xóa đối tượng StateFlow** khi không còn subscriber; state có thể giữ giá trị gần nhất.
2. Khi subscriber mới đến, upstream cold Flow có thể **bắt đầu lại**; không mặc định “chỉ truy vấn một lần cho cả đời ứng dụng”.
3. `WhileSubscribed` có chính sách `replayExpirationMillis`. Nếu replay hết hạn, `stateIn` có thể trở về `initialValue`.
4. Nếu upstream ném lỗi, coroutine chia sẻ có thể bị ảnh hưởng; phải xử lý lỗi theo chính sách ứng dụng, thường bằng `catch` trước `stateIn` hoặc `shareIn`.

Lựa chọn 5 giây giúp tránh ngừng/khởi động lại liên tục trong một số thay đổi vòng đời nhanh; đây là **tham số thiết kế**, không phải quy tắc bắt buộc cho mọi ứng dụng.

## 9. Ví dụ Android: Room Flow → ViewModel StateFlow → Compose

Ta xây một màn hình danh sách ghi chú theo hướng offline-first, trong đó Room giữ nguồn dữ liệu bền vững. Ví dụ ngắn tập trung vào cách tổ chức Flow; ứng dụng thật còn cần cấu hình `RoomDatabase`, dependency, DAO ghi/xóa, KSP và dependency injection.

### 9.1. DAO và Repository trả cold Flow

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>
}

data class Note(val id: Long, val title: String)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
}
```

Adapter repository chuyển Room entity thành model cho UI:

```kotlin
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<Note>> =
        dao.observeNotes().map { entities ->
            entities.map { entity ->
                Note(id = entity.id, title = entity.title)
            }
        }
}
```

`RoomNotesRepository.observeNotes()` vẫn có thể trả cold Flow. Repository không bắt buộc phải tạo `MutableStateFlow` riêng chỉ để đổi tên luồng.

### 9.2. ViewModel tạo StateFlow với trạng thái rõ ràng

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

sealed interface NotesUiState {
    data object Loading : NotesUiState
    data class Ready(val notes: List<Note>) : NotesUiState
    data class Error(val message: String) : NotesUiState
}

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val uiState: StateFlow<NotesUiState> =
        repository.observeNotes()
            .map<List<Note>, NotesUiState> { notes ->
                NotesUiState.Ready(notes)
            }
            .catch { error ->
                emit(
                    NotesUiState.Error(
                        error.message ?: "Không thể đọc ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState.Loading
            )
}
```

Trong đó:

- `map` chuyển danh sách từ repository thành trạng thái giao diện.
- `catch` bắt lỗi từ **upstream** tương ứng. Khi nguồn đã lỗi và kết thúc, `catch` không tự retry; tính năng thực tế có thể cần chính sách thử lại riêng.
- `stateIn` tạo StateFlow với giá trị ban đầu `Loading`.
- Mọi collector của `uiState` đang cùng sử dụng pipeline chia sẻ của ViewModel.

Ví dụ dùng `data object`, phù hợp với Kotlin hiện đại; nếu dự án dùng Kotlin cũ hơn, có thể thay bằng `object Loading : NotesUiState`.

### 9.3. Compose quan sát theo vòng đời Android

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesScreen(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        NotesUiState.Loading -> CircularProgressIndicator()

        is NotesUiState.Ready -> LazyColumn {
            items(current.notes, key = { it.id }) { note ->
                Text(note.title)
            }
        }

        is NotesUiState.Error -> Text(current.message)
    }
}
```

`collectAsStateWithLifecycle()` nhận state cho Compose và thu thập theo vòng đời Android. Khi Activity xuống dưới trạng thái lifecycle được cấu hình (thường là `STARTED` theo mặc định), việc thu thập tạm dừng; khi màn hình hoạt động trở lại, collection có thể tiếp tục.

Kết hợp với `SharingStarted.WhileSubscribed(5_000)`, việc quan sát nguồn ở ViewModel có thể dừng khi không còn người đăng ký đủ lâu, giúp tránh làm việc nền không cần thiết.

Không tạo ViewModel mới bằng constructor trong mỗi lần recomposition; hãy dùng factory/Hilt hoặc cơ chế Android ViewModel phù hợp với đúng `ViewModelStoreOwner`.

## 10. SharedFlow cho tín hiệu UI và giới hạn của sự kiện “một lần”

Ví dụ một ViewModel phát tín hiệu khi lưu ghi chú:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.launch

sealed interface NotesEvent {
    data class ShowMessage(val text: String) : NotesEvent
}

class NotesEditorViewModel(
    private val saveNote: suspend (String) -> Unit
) : ViewModel() {

    private val _events = MutableSharedFlow<NotesEvent>(
        replay = 0,
        extraBufferCapacity = 1
    )

    val events: SharedFlow<NotesEvent> = _events.asSharedFlow()

    fun save(title: String) {
        viewModelScope.launch {
            saveNote(title)
            _events.emit(NotesEvent.ShowMessage("Đã lưu ghi chú"))
        }
    }
}
```

Màn hình có thể thu thập những sự kiện phụ trợ trong `LaunchedEffect`:

```kotlin
@Composable
fun EditorScreen(viewModel: NotesEditorViewModel) {
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(viewModel, snackbarHostState) {
        viewModel.events.collect { event ->
            when (event) {
                is NotesEvent.ShowMessage ->
                    snackbarHostState.showSnackbar(event.text)
            }
        }
    }

    Scaffold(
        snackbarHost = {
            SnackbarHost(hostState = snackbarHostState)
        }
    ) { innerPadding ->
        // Bố trí nội dung và áp dụng innerPadding.
    }
}
```

Đoạn Compose dùng các API Material 3 và runtime tương ứng; cần import và bố trí nội dung theo dự án. `LaunchedEffect` được hủy khi Composable rời composition. Vì vậy, với `replay = 0`, một sự kiện phát trong lúc màn hình không thu thập có thể bị **mất**, kể cả khi `extraBufferCapacity` dương.

**Đây là hành vi phù hợp nếu thông báo chỉ là phụ trợ và được phép bỏ qua.** Nếu thông báo rất quan trọng và phải được người dùng xác nhận, hãy biểu diễn nó như **trạng thái đang chờ xử lý** trong `UiState`, có hành động xác nhận; hoặc lưu trạng thái nghiệp vụ trong Room nếu phải sống qua process death.

Không nên chọn `replay = 1` cho mọi tín hiệu điều hướng/Snackbar: collector mới có thể xử lý lại sự kiện cũ sau xoay màn hình. Mặt khác, không thể trông đợi `replay = 0` bảo đảm giao hàng. Cần quyết định dựa trên yêu cầu sản phẩm.

## 11. Phân vai Flow với Room, WorkManager và offline-first

```mermaid
flowchart LR
    UI[Jetpack Compose] --> VM[ViewModel: StateFlow UI state]
    VM --> REPO[Repository]
    REPO --> DB[(Room / SQLite)]
    DB -- Cold Flow --> REPO
    WM[WorkManager / SyncWorker] --> REPO
    REPO --> API[API từ xa]
    REPO -- Dữ liệu quan sát --> VM
```

- **Room Flow** cung cấp danh sách dữ liệu cục bộ cho người quan sát; Room thường là nguồn đáng tin cậy của màn hình offline-first.
- **StateFlow của ViewModel** giữ trạng thái mới nhất cho Compose.
- **SharedFlow** có thể gửi các thông báo/tín hiệu tạm thời.
- **WorkManager** lên lịch công việc cần được hệ thống quản lý khi ứng dụng không còn foreground, ví dụ đồng bộ khi có mạng.

Một `SharedFlow` đang tồn tại trong RAM không thay thế được việc lưu thay đổi chưa đồng bộ vào Room. Nếu tiến trình bị hủy, `StateFlow`/`SharedFlow` cũ cũng biến mất. Khi ứng dụng được tạo lại, tầng dữ liệu phải phục hồi từ lưu trữ bền vững, còn ViewModel dựng `StateFlow` mới.

WorkManager giúp duy trì/cố gắng thực hiện tác vụ theo chính sách đã thiết lập; nó không tự giải quyết xung đột dữ liệu, idempotency hay retry logic của nghiệp vụ. Những phần này cần được repository và tầng đồng bộ thiết kế rõ ràng.

## 12. Backpressure, hủy collection và xử lý lỗi

### 12.1. Collector của hot Flow thường không tự kết thúc

`StateFlow.collect` và `SharedFlow.collect` thông thường không hoàn tất bình thường. Nếu tự launch một coroutine để collect, hãy quản lý đúng scope và hủy nó khi cần.

```kotlin
viewModelScope.launch {
    someSharedFlow.collect { value ->
        // Xử lý emission khi ViewModel còn tồn tại.
    }
}
```

Không tạo thêm collector trong mỗi lần Compose recomposition. Với UI state, ưu tiên `collectAsStateWithLifecycle`; với tác dụng phụ, dùng collector có vòng đời rõ ràng và cân nhắc việc ngừng quan sát.

### 12.2. StateFlow gộp trạng thái, SharedFlow có buffer

Một UI chỉ cần trạng thái mới nhất thường phù hợp `StateFlow`. Một luồng cần phát từng giá trị riêng biệt thì `SharedFlow` linh hoạt hơn, nhưng vẫn phụ thuộc buffer, subscriber và vòng đời. **Không có bảo đảm mọi emission đều được xử lý đúng một lần** chỉ vì ta chọn SharedFlow.

Với cold Flow, operator `buffer` hoặc `conflate` cũng có thể thay đổi mối quan hệ producer/collector. Vì vậy, hãy đọc ngữ nghĩa operator trong pipeline thay vì giả định mọi Flow đều phân phối giống nhau.

### 12.3. Flow không tự chạy trên thread nền

`flow { ... }` mặc định chạy trong ngữ cảnh coroutine collector, trừ khi pipeline thay đổi context bằng operator như `flowOn`.

```kotlin
val output = flow {
    emit(loadFromBlockingSource())
}
    .map { data -> transform(data) }
    .flowOn(Dispatchers.IO)
```

Ví dụ dùng `kotlinx.coroutines.Dispatchers`, `flow`, `map` và `flowOn`. `flowOn` ảnh hưởng **upstream** của nó, không tự chuyển UI collector sang background. Nếu có API `suspend` không chặn thread, hãy ưu tiên dùng; Room cũng đã tổ chức cơ chế chạy truy vấn của nó.

### 12.4. Phân biệt lỗi nguồn và lỗi phía collector

```kotlin
val uiState: StateFlow<LoadState> =
    repository.observe()
        .map<Data, LoadState> { value ->
            LoadState.Success(value)
        }
        .catch { error ->
            emit(LoadState.Failure(error.message ?: "Lỗi dữ liệu"))
        }
        .stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            LoadState.Loading
        )
```

Giả sử `Data` và `LoadState` đã định nghĩa trong ứng dụng. `catch` xử lý exception xảy ra ở **upstream** phía trước nó; nó không bắt lỗi trong mọi đoạn code phía downstream. Khi dùng `try/catch` thủ công với coroutine, tránh nuốt `CancellationException` vì cancellation là tín hiệu điều khiển vòng đời.

## 13. Những hiểu lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Tất cả `Flow` đều cold.” | `StateFlow` và `SharedFlow` cũng là `Flow` nhưng hot. |
| “Cold Flow chỉ phát một lần.” | Cold Flow có thể phát nhiều giá trị; nó được khởi chạy theo collection. |
| “Hai collector của cold Flow tự chia sẻ nguồn.” | Thông thường mỗi collector chạy pipeline nguồn riêng. |
| “StateFlow lưu toàn bộ lịch sử.” | Nó giữ trạng thái mới nhất, có thể bỏ qua trạng thái trung gian. |
| “Gán cùng state hai lần luôn tạo hai emission.” | StateFlow gộp giá trị bằng nhau theo `equals`. |
| “SharedFlow với buffer giữ event cho màn hình chưa đăng ký.” | Khi không có subscriber, `replay` mới là vùng giữ giá trị cho subscriber đến sau. |
| “`tryEmit` trả `true` là đã có UI xử lý.” | Có thể true dù không có subscriber và giá trị bị bỏ. |
| “`stateIn` khiến upstream chạy mãi.” | Phụ thuộc `SharingStarted`, scope và subscriber. |
| “`replay = 1` luôn tốt cho Snackbar.” | Collector mới có thể hiển thị lại thông báo cũ. |
| “StateFlow thay thế database.” | StateFlow chỉ giữ dữ liệu trong bộ nhớ; Room mới là tầng lưu dữ liệu bền vững. |
| “Collect trong ViewModel là đủ để đồng bộ nền.” | Công việc nền bền vững cần cơ chế như WorkManager. |
| “Compose cứ gọi `collect` trực tiếp trong body.” | Cần thu thập theo vòng đời, tránh sinh collector qua mỗi recomposition. |

## 14. Kiểm thử sự khác nhau giữa cold và hot Flow

Ví dụ sau dùng `kotlinx.coroutines.test.runTest` và JUnit. Đây là unit test logic coroutine; không cần thiết bị Android.

### 14.1. Cold Flow chạy lại upstream

```kotlin
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FlowKindsTest {
    @Test
    fun coldFlowRunsForEachCollector() = runTest {
        var starts = 0

        val source = flow {
            starts++
            emit(starts)
        }

        assertEquals(listOf(1), source.toList())
        assertEquals(listOf(2), source.toList())
        assertEquals(2, starts)
    }
}
```

`toList()` gọi hai lần nên khối `flow { ... }` chạy hai lần.

### 14.2. StateFlow có giá trị mới nhất

```kotlin
@Test
fun stateFlowExposesLatestValue() = runTest {
    val state = MutableStateFlow(0)

    state.value = 1
    state.value = 2

    assertEquals(2, state.value)
    assertEquals(2, state.first())
}
```

Cần import `MutableStateFlow` và `kotlinx.coroutines.flow.first`. Bài kiểm tra xác nhận **giá trị hiện tại**, không khẳng định một collector chậm sẽ nhận mọi giá trị trung gian.

### 14.3. SharedFlow replay đúng một phần tử

```kotlin
@Test
fun sharedFlowReplaysLatestValue() = runTest {
    val events = MutableSharedFlow<String>(replay = 1)

    events.emit("A")
    events.emit("B")

    assertEquals(listOf("B"), events.replayCache)
    assertEquals("B", events.first())
}
```

Test cần import `MutableSharedFlow` và `first`. Nếu `replay = 0` và đã phát trước khi có subscriber, `events.first()` sẽ chờ **emission mới** và có thể không hoàn tất. Đó là một khác biệt cần kiểm tra, không phải lỗi của API.

Với `shareIn`, `stateIn` và `SharingStarted.WhileSubscribed`, hãy sử dụng công cụ thời gian ảo trong `runTest` như `advanceTimeBy` và `runCurrent`, kiểm soát subscriber và hủy collector bằng `backgroundScope` khi phù hợp. Tránh `Thread.sleep` để chứng minh hành vi bất đồng bộ.

### 14.4. Kiểm thử trên Android

Khi tích hợp thật với Compose, Room và WorkManager, nên kiểm tra:

1. Màn hình nhận dữ liệu Room cập nhật trong lúc nó đang STARTED.
2. Chuyển ứng dụng vào nền: collector Compose ngừng theo lifecycle và `WhileSubscribed` có thể ngừng upstream sau timeout.
3. Quay lại màn hình: StateFlow phát state gần nhất, hoặc pipeline khởi động lại và nhận dữ liệu mới.
4. Hai UI collector cùng quan sát một ViewModel không gây hai request đắt đỏ ngoài ý muốn.
5. Snackbar tạm thời được phép mất khi UI không active; kết quả lưu dữ liệu vẫn phải còn trong Room.
6. Sau process death, StateFlow cũ không còn, nhưng dữ liệu đã commit vào Room vẫn có thể được đọc để dựng state mới.

## 15. Bài tập thực hành: chọn và giải thích loại luồng

Giả sử ứng dụng ghi chú có bốn yêu cầu độc lập:

| Yêu cầu | Dữ kiện |
| --- | --- |
| A. Nguồn dữ liệu | Room trả `Flow<List<Note>>` và phát khi bảng thay đổi. |
| B. Trạng thái màn hình | Màn hình cần đọc ngay `Loading`/`Ready` và quan sát danh sách mới. |
| C. Thông báo tạm thời | Sau khi lưu, UI hiện Snackbar “Đã lưu”; được phép mất nếu người dùng đã rời màn hình. |
| D. Đồng bộ nền | Khi có mạng, hệ thống cần gửi thay đổi đã lưu, kể cả khi màn hình không còn hoạt động. |

**Yêu cầu:**

1. Với A, giải thích vì sao nguồn Room có thể cold dù phát nhiều emission.
2. Với B, chọn StateFlow hoặc SharedFlow và giải thích nhu cầu có giá trị ban đầu.
3. Với C, chọn `replay` thích hợp cho SharedFlow và nêu trường hợp sự kiện có thể bị mất.
4. Nếu thông báo C trở thành thông tin nghiệp vụ **bắt buộc phải xử lý**, bạn thay đổi thiết kế ra sao?
5. Với D, giải thích vì sao collector trong `viewModelScope` chưa đủ và WorkManager có vai trò gì.
6. Nếu hai collector cùng dùng một upstream đắt đỏ, `stateIn`/`shareIn` cải thiện điều gì? Khi nào upstream có thể bắt đầu lại?
7. Dự đoán: `MutableSharedFlow<Int>(replay = 0)`, gọi `tryEmit(10)` lúc **chưa có subscriber**, sau đó collector gọi `first()`. Nó có nhận `10` không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **A:** Mỗi collection của Room có thể đăng ký quan sát truy vấn riêng; sau đó nguồn phát nhiều lần khi dữ liệu đổi.
2. **B:** Dùng `StateFlow` trong ViewModel, chuyển từ repository Flow bằng `stateIn`; `Loading` là state ban đầu để UI không nhầm “đang tải” với “không có dữ liệu”.
3. **C:** Với Snackbar tạm thời, `SharedFlow(replay = 0)` thường phù hợp. Nếu không có subscriber khi phát, event có thể biến mất.
4. **Thông tin quan trọng:** Biểu diễn một trạng thái **đang chờ xác nhận** trong UiState hoặc lưu bền vững theo nghiệp vụ; không dựa vào SharedFlow trong bộ nhớ.
5. **D:** `viewModelScope` bị hủy khi ViewModel bị xóa. WorkManager tổ chức công việc nền theo điều kiện và chính sách retry, còn repository/Room giữ thay đổi chưa đồng bộ.
6. **Chia sẻ upstream:** Nhiều collector cùng quan sát một pipeline trong scope; với `WhileSubscribed`, upstream có thể ngừng khi không còn subscriber và khởi động lại khi có subscriber mới.
7. **`tryEmit(10)`:** Có thể trả `true` nhưng `10` không được giữ vì `replay = 0`. Collector bắt đầu sau đó sẽ đợi emission tiếp theo, không nhận lại `10`.

</details>

## 16. Checklist trước khi dùng Flow

- [ ] Đã xác định công việc nguồn có nên chạy **mỗi lần collect** hay cần chia sẻ?
- [ ] Đã xác định UI cần **giá trị hiện tại**, hay cần **nhận mỗi emission như một tín hiệu**?
- [ ] Nếu dùng StateFlow, đã có initial value và state bất biến?
- [ ] Nếu dùng SharedFlow, đã hiểu tác dụng của `replay` và buffer khi không có subscriber?
- [ ] Có chấp nhận collector chậm bỏ qua state trung gian không?
- [ ] Có cần bảo đảm sự kiện được xử lý sau khi ứng dụng thoát không? Nếu có, đã thiết kế nơi lưu bền vững?
- [ ] Với `stateIn/shareIn`, đã chọn scope và `SharingStarted` phù hợp?
- [ ] Compose đang thu thập theo lifecycle?
- [ ] Lỗi upstream và cancellation được xử lý có chủ đích?
- [ ] Luồng Room/Repository và công việc WorkManager được phân vai rõ?
- [ ] Đã kiểm thử ít nhất hành vi cold, giá trị StateFlow mới nhất và replay của SharedFlow?

## 17. Tài liệu tham khảo

- [Kotlin Flow — hướng dẫn chính thức](https://kotlinlang.org/docs/flow.html): builder, collector, operator, cancellation và lỗi.
- [`Flow` API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-flow/): hợp đồng Flow.
- [`StateFlow` API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/): current value, equality conflation.
- [`SharedFlow` API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-shared-flow/): replay, buffer, overflow và subscriber.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): dùng hot Flow với ViewModel.
- [Android Developers — Coroutines and lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines): `repeatOnLifecycle` và việc thu thập theo vòng đời.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): đọc trạng thái trong Compose.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): nguồn dữ liệu có cấu trúc và Flow từ DAO.

**Ghi nhớ:** Cold Flow thực thi pipeline riêng khi có collection; StateFlow giữ **trạng thái mới nhất**; SharedFlow chia sẻ emission theo chính sách phát lại và đệm được cấu hình. Trong ứng dụng Android, một cách tổ chức phổ biến là **Room/repository trả cold Flow**, **ViewModel chuyển thành StateFlow để Compose quan sát**, và **SharedFlow chỉ phục vụ tín hiệu tạm thời khi phù hợp**. Dữ liệu quan trọng phải nằm trong nơi lưu trữ bền vững, còn công việc đồng bộ nền thuộc về WorkManager và logic repository.
