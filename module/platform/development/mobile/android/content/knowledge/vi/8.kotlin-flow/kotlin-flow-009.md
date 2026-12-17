# Kiểm tra chuỗi phát giá trị và tình huống không còn người thu thập

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, dữ liệu có thể đi từ **Room → Repository → ViewModel → StateFlow → màn hình**. Người học mở ghi chú, chỉnh sửa hoặc lưu tiến độ; dữ liệu thay đổi dù màn hình đang hiển thị hay đã rời nền. Kiểm thử Flow vì vậy phải trả lời hai câu hỏi: **các giá trị được quan sát theo thứ tự nào?** và **điều gì xảy ra khi không có coroutine nào đang thu thập?**

Bài học thuộc chương **Flow** trong mô-đun phát triển ứng dụng Android, có liên hệ với ViewModel, Room, đồng bộ ngoại tuyến qua WorkManager và kiểm thử trên thiết bị. Ta sẽ dùng các phép thử có lịch chạy xác định bằng `runTest`, phân biệt *cold Flow*, `StateFlow`, `SharedFlow` và cơ chế chia sẻ `stateIn/shareIn`.

## 1. Phát, nhận và xử lý là ba sự kiện khác nhau

- **Producer** tạo giá trị, chẳng hạn `emit(10)` hoặc `state.value = 10`.
- **Collector** bắt đầu đăng ký và nhận giá trị bằng `collect`, `first`, `toList` hoặc một terminal operator khác.
- **Consumer** thực hiện xử lý sau khi nhận, chẳng hạn hiển thị UI hoặc lưu dữ liệu.

Một lời gọi phát thành công **không bảo đảm** màn hình đã vẽ xong, có người đang thu thập, hoặc dữ liệu đã được lưu vào Room.

| Loại Flow | Trước khi có collector | Collector mới nhận gì? | Phù hợp cho |
| --- | --- | --- | --- |
| **Cold Flow** từ `flow { }` | Code nguồn chưa chạy chỉ vì Flow được tạo | Một lượt chạy mới của nguồn khi collect | Truy vấn, pipeline biến đổi, đọc nguồn theo yêu cầu |
| **StateFlow** | Giữ giá trị hiện tại; không bắt buộc có ai nghe | Giá trị hiện tại, rồi các cập nhật mới | Trạng thái màn hình, tiến độ và dữ liệu mới nhất |
| **SharedFlow(replay = 0)** | Giá trị phát lúc không có subscriber bị bỏ | Chỉ các giá trị phát sau khi đăng ký | Tín hiệu thời gian thực không cần nhớ lịch sử |
| **SharedFlow(replay = n)** | Giữ tối đa `n` giá trị gần nhất | Replay cache rồi những giá trị mới | Chia sẻ giá trị với chính sách phát lại có chủ đích |

Với ứng dụng ghi chú, danh sách đã lưu nên nằm trong **Room** để có thể đọc lại. `StateFlow` phù hợp cho `NotesUiState` hiện tại. `SharedFlow` có thể dùng cho tín hiệu tạm như gợi ý snackbar, nhưng không phải hàng đợi bền vững cho việc đồng bộ.

## 2. Kiểm tra đúng thứ tự của cold Flow

Cold Flow chưa thực thi khối phát cho tới khi được thu thập:

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

fun progressFlow(): Flow<Int> = flow {
    emit(10)
    delay(100)
    emit(50)
    delay(100)
    emit(100)
}
~~~

Trong một coroutine, gọi `progressFlow().toList()` sẽ nhận `[10, 50, 100]`. Gọi `progressFlow()` mà không có terminal operator sẽ **không chạy khối flow**.

~~~kotlin
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList

var startCount = 0

val source = flow {
    startCount++
    emit("loading")
    emit("cached")
    emit("synced")
}

// Các câu sau nằm bên trong coroutine, ví dụ runTest.
check(startCount == 0)
check(source.toList() == listOf("loading", "cached", "synced"))
check(startCount == 1)
check(source.toList() == listOf("loading", "cached", "synced"))
check(startCount == 2)
~~~

Mỗi lần thu thập cold Flow ở ví dụ tạo một **lượt chạy riêng**. Biến `startCount` chỉ phục vụ minh họa trong ngữ cảnh tuần tự; khi có nhiều coroutine chạy song song thực sự, dùng công cụ đồng bộ thích hợp để đếm.

### Các operator có thể làm chuỗi quan sát khác chuỗi phát

| Operator | Tác dụng | Lưu ý khi assert |
| --- | --- | --- |
| `map` | Biến đổi từng giá trị | Kiểm tra cả thứ tự lẫn kết quả chuyển đổi |
| `filter` | Bỏ giá trị không thỏa điều kiện | Đầu ra ít phần tử hơn đầu vào |
| `distinctUntilChanged` | Bỏ hai giá trị liên tiếp bằng nhau | Đừng kỳ vọng nhận lại giá trị bằng nhau |
| `debounce` | Chờ khoảng tạm ngừng phát | Các giá trị nhập liên tiếp có thể bị bỏ |
| `buffer` | Cho producer và collector hoạt động khác nhịp | Phát xong chưa chắc xử lý xong |
| `conflate` | Ưu tiên giá trị mới nhất khi collector chậm | Có thể bỏ trạng thái trung gian |
| `collectLatest` | Hủy xử lý giá trị cũ khi giá trị mới đến | Không phù hợp nếu mọi tác vụ cũ đều phải hoàn thành |
| `take(n)` | Thu tối đa `n` giá trị rồi kết thúc | Thích hợp để giới hạn test của hot Flow |
| `first()` | Nhận giá trị đầu tiên rồi ngừng | Không kiểm chứng các giá trị sau |

Ví dụ kiểm tra một pipeline hữu hạn:

~~~kotlin
import kotlinx.coroutines.flow.filter
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.toList

// Trong coroutine:
val messages = flowOf(10, 20, 30, 40)
    .filter { it >= 20 }
    .map { "Tiến độ $it%" }
    .toList()

check(messages == listOf(
    "Tiến độ 20%",
    "Tiến độ 30%",
    "Tiến độ 40%"
))
~~~

Không dùng `toList()` không giới hạn trên `StateFlow` hay `SharedFlow` đang hoạt động liên tục; test có thể chờ vô hạn. Các loại Flow này thường không hoàn tất tự nhiên.

## 3. StateFlow chỉ bảo đảm trạng thái hiện tại

`MutableStateFlow` luôn có giá trị ban đầu và tiếp tục giữ giá trị mới nhất kể cả không có collector.

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow

val state = MutableStateFlow("Idle")

// Không có collector nào:
state.value = "Loading"
state.value = "Ready"

check(state.value == "Ready")
~~~

Một collector đến sau sẽ nhận `"Ready"` trước; nó không được phát lại toàn bộ `Idle → Loading → Ready`. Khi producer thay đổi quá nhanh, collector chậm có thể không nhìn thấy từng giá trị trung gian. Điều này gọi là **conflation**.

`StateFlow` còn dùng `Any.equals` để loại cập nhật có giá trị bằng nhau:

~~~kotlin
data class NotesUiState(
    val count: Int,
    val loading: Boolean
)

val notes = MutableStateFlow(NotesUiState(0, true))

notes.value = NotesUiState(2, false)
notes.value = NotesUiState(2, false) // Bằng giá trị trước.
notes.value = NotesUiState(3, false)
~~~

Trong kiểm thử, cần phân biệt **xác nhận kết quả cuối** bằng `notes.value` và **xác nhận mọi giá trị collector thực nhận** bằng một collector đã sẵn sàng trước khi phát. Không dùng lịch sử StateFlow như bằng chứng rằng mọi thao tác nghiệp vụ đã được xử lý.

**Lưu ý về tính bất biến:** Nếu `NotesUiState` chứa danh sách mutable được sửa ngay trên cùng một đối tượng, phép so sánh giá trị có thể không phát hiện thay đổi đúng như mong đợi. Ưu tiên `data class` với thuộc tính `val`, dùng `copy()` và tạo snapshot collection mới phù hợp.

## 4. SharedFlow khi không còn subscriber

Một `MutableSharedFlow` có hai tham số dễ nhầm:

- `replay` quyết định số giá trị cũ được đưa cho collector đến sau.
- `extraBufferCapacity` hỗ trợ **collector đang hoạt động nhưng nhận chậm**, không tạo bộ lưu bền vững cho thời gian không có subscriber.

~~~kotlin
import kotlinx.coroutines.flow.MutableSharedFlow

val events = MutableSharedFlow<String>(
    replay = 0,
    extraBufferCapacity = 2
)

val recent = MutableSharedFlow<String>(replay = 1)
~~~

Giả sử chưa có người nào thu thập, các câu sau chạy bên trong coroutine:

~~~kotlin
events.emit("Show snackbar")
recent.emit("Last result")

check(events.replayCache.isEmpty())
check(recent.replayCache == listOf("Last result"))
~~~

`events` không lưu `"Show snackbar"` cho collector đến sau, dù có `extraBufferCapacity = 2`. Với `recent`, một collector mới nhận `"Last result"` từ replay cache.

### tryEmit() trả về true nhưng vẫn có thể mất giá trị

~~~kotlin
val navigation = MutableSharedFlow<String>(replay = 0)

// Chưa có subscriber:
val emittedWithoutSuspension = navigation.tryEmit("open-note-17")

check(emittedWithoutSuspension) // true
check(navigation.replayCache.isEmpty())
~~~

`tryEmit` cho biết lời gọi có thể phát **mà không suspend** theo điều kiện lúc gọi. Nó **không phải xác nhận** có người nhận. Không có subscriber và `replay = 0` thì sự kiện bị bỏ nhưng `tryEmit` vẫn trả về `true`. Khi có subscriber và hết chỗ đệm theo chính sách `BufferOverflow.SUSPEND`, `tryEmit` có thể trả về `false`.

Không nên kiểm tra `subscriptionCount.value > 0` rồi xem lần phát kế tiếp chắc chắn được nhận: subscriber có thể hủy ngay giữa hai thao tác. Nếu một lệnh **bắt buộc** phải xử lý, cần giao thức xác nhận hoặc kho dữ liệu bền vững như Room/outbox.

### replay = 1 có phải cách sửa mọi sự kiện bị mất?

Không. Đặt `replay = 1` cho sự kiện điều hướng có thể khiến màn mới được tạo lại **mở trang thêm lần nữa** do nhận lại sự kiện cũ. Nếu chỉ cần hiển thị kết quả “đã lưu”, biểu diễn kết quả này thành **trạng thái hiện tại** hoặc đọc từ Room thường rõ ràng hơn. Dùng SharedFlow với replay có chủ đích và hợp đồng tiêu thụ sự kiện phù hợp.

## 5. stateIn/shareIn và thời gian không có người thu thập

Một cold Flow có thể được chuyển thành hot Flow bằng `stateIn` hoặc `shareIn`. Khi đó nguồn upstream hoạt động tùy theo chính sách `SharingStarted`, không nhất thiết luôn chạy.

| Chính sách | Bắt đầu upstream | Khi collector cuối rời đi |
| --- | --- | --- |
| `SharingStarted.Eagerly` | Bắt đầu ngay trong scope chia sẻ | Thường tiếp tục đến khi scope/upstream kết thúc |
| `SharingStarted.Lazily` | Bắt đầu khi có subscriber đầu tiên | Sau khi đã bắt đầu, vẫn tiếp tục dù không còn subscriber |
| `SharingStarted.WhileSubscribed()` | Bắt đầu khi có subscriber đầu tiên | Dừng sau `stopTimeoutMillis`; mặc định dừng ngay |

Với `WhileSubscribed(stopTimeoutMillis = 5_000)`, upstream chỉ bị dừng sau khi **không còn subscriber đủ 5 giây**. Một collector quay lại sớm có thể ngăn lần dừng đang chờ.

Theo mặc định, `replayExpirationMillis = Long.MAX_VALUE` nên các giá trị cache được giữ khi upstream dừng. Nếu đặt `replayExpirationMillis = 0`, cache bị reset sau khi upstream đã dừng: `shareIn` xóa replay cache còn `stateIn` quay về `initialValue`. **Việc reset không xóa bất kỳ bản ghi Room nào.**

Ví dụ ViewModel quan sát danh sách ghi chú:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class NoteListState(
    val titles: List<String> = emptyList(),
    val loaded: Boolean = false
)

interface NoteRepository {
    fun observeTitles(): Flow<List<String>>
}

class NotesViewModel(private val repository: NoteRepository) : ViewModel() {
    val uiState: StateFlow<NoteListState> =
        repository.observeTitles()
            .map { titles -> NoteListState(titles, loaded = true) }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 5_000
                ),
                initialValue = NoteListState()
            )
}
~~~

`repository.observeTitles()` có thể đọc Room bằng DAO trả về `Flow<List<NoteEntity>>` rồi ánh xạ sang tên ghi chú. Khi màn hình ngừng thu thập, `uiState` vẫn giữ bản snapshot gần nhất theo cấu hình cache. Khi màn quay lại, upstream đọc Room tiếp để nhận tình trạng dữ liệu hiện tại; collector có thể thấy snapshot cache trước, rồi mới thấy snapshot mới.

**Điểm dễ sai trong test:** Nếu chỉ tạo ViewModel rồi assert `uiState.value` mà không đăng ký collector, với `WhileSubscribed` upstream có thể **chưa chạy**, khiến kết quả mãi là `initialValue`. Phải tạo một collector đang hoạt động mới có thể kiểm tra công việc upstream.

## 6. Collector của Compose biến mất lúc nào?

Android khuyến nghị thu thập `StateFlow` bằng `collectAsStateWithLifecycle()`:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesScreen(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    if (!state.loaded) {
        Text("Đang tải ghi chú")
    } else {
        Text("Số ghi chú: " + state.titles.size)
    }
}
~~~

Thư viện cần có là `androidx.lifecycle:lifecycle-runtime-compose`. Mặc định, API thu thập khi lifecycle ít nhất ở `STARTED` và ngừng khi xuống thấp hơn trạng thái đó. Khi người dùng chuyển app ra nền, collector UI có thể dừng; quay lại foreground thì tiếp tục bằng một subscription mới. Với `WhileSubscribed`, đó cũng có thể làm upstream tạm dừng sau thời gian chờ cấu hình.

~~~mermaid
sequenceDiagram
    participant R as Room/Repository
    participant V as ViewModel StateFlow
    participant U as Compose
    U->>V: Subscribe khi STARTED
    V->>R: Bắt đầu collect upstream
    R-->>V: Danh sách A
    V-->>U: State A
    U--xV: Hủy collect khi STOPPED
    Note over V,R: Hết stopTimeout thì dừng upstream
    Note over R: Room vẫn lưu dữ liệu
    U->>V: Subscribe lại khi STARTED
    V-->>U: Giá trị cache nếu còn
    V->>R: Đọc lại qua Flow
    R-->>V: Danh sách mới B
    V-->>U: State B
~~~

**Thời gian không có collector không đồng nghĩa mất dữ liệu cục bộ.** Room lưu dữ liệu đã commit độc lập với vòng đời Compose. Khi cần giữ công việc đồng bộ trong thời gian UI biến mất, lưu outbox ở tầng dữ liệu rồi dùng WorkManager; không dựa vào một sự kiện SharedFlow tạm thời.

## 7. Chuẩn bị bộ kiểm thử Flow bằng runTest

Thư viện `kotlinx-coroutines-test` có `runTest`, `TestCoroutineScheduler`, `UnconfinedTestDispatcher`, `runCurrent` và `advanceTimeBy`. Chúng giúp kiểm soát thời điểm coroutine bắt đầu và **thời gian ảo** cho `delay` hoặc `debounce`; không cần `Thread.sleep`.

Ví dụ phụ thuộc Kotlin DSL (điền phiên bản phù hợp với dependency catalog của dự án):

~~~kotlin
dependencies {
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:<version>")
    testImplementation("junit:junit:<version>")
}
~~~

Dấu `<version>` chỉ là placeholder trong tài liệu; không phải version thật để copy nguyên vào Gradle. Các ví dụ tiếp theo dùng **JUnit4**. Mỗi đoạn kiểm thử là một test độc lập; import được nêu để có thể di chuyển vào file test phù hợp.

### Test 1: Cold Flow phát theo thứ tự, mỗi collect chạy lại

~~~kotlin
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class ColdFlowTest {
    @Test
    fun emitsValuesInOrder() = runTest {
        var starts = 0
        val source = flow {
            starts++
            emit("Loading")
            emit("Cached")
            emit("Updated")
        }

        assertEquals(0, starts)
        assertEquals(
            listOf("Loading", "Cached", "Updated"),
            source.toList()
        )
        assertEquals(1, starts)

        source.toList()
        assertEquals(2, starts)
    }
}
~~~

Test xác minh cả **chuỗi đầy đủ** lẫn việc nguồn chỉ chạy khi collect, không dùng `first()` để suy đoán phần còn lại.

### Test 2: StateFlow nhớ giá trị mới nhất khi không có collector

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class LatestStateTest {
    @Test
    fun collectorArrivesLate() = runTest {
        val state = MutableStateFlow("Idle")

        state.value = "Loading"
        state.value = "Ready"

        assertEquals("Ready", state.value)
        assertEquals("Ready", state.first())
    }
}
~~~

Ở đây `first()` đăng ký collector khi giá trị hiện tại đã là `Ready`. Test không khẳng định đã có collector nhận `Idle` hoặc `Loading`.

### Test 3: StateFlow với collector sẵn sàng nhận các cập nhật khác nhau

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class StateSequenceTest {
    @Test
    fun activeCollectorSeesDistinctStates() = runTest {
        val state = MutableStateFlow(0)
        val actual = mutableListOf<Int>()

        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
            state.take(3).toList(actual)
        }

        state.value = 1
        state.value = 1 // Không tạo trạng thái mới theo equals.
        state.value = 2

        assertEquals(listOf(0, 1, 2), actual)
    }
}
~~~

`UnconfinedTestDispatcher(testScheduler)` bắt đầu collector sớm và xử lý các lần cập nhật một cách xác định trong ví dụ này. Trên thiết bị, một collector chậm vẫn có thể bỏ qua trạng thái trung gian; **đừng biến test có lịch điều khiển thành giả định về mọi lịch chạy thực tế**.

### Test 4: SharedFlow phát lúc vắng subscriber và khi có replay

~~~kotlin
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeoutOrNull
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SharedReplayTest {
    @Test
    fun noSubscriberDropsNonReplayedEvent() = runTest {
        val events = MutableSharedFlow<String>(
            replay = 0,
            extraBufferCapacity = 2
        )

        assertTrue(events.tryEmit("Show snackbar"))
        assertTrue(events.replayCache.isEmpty())

        val lateValue = withTimeoutOrNull(100) {
            events.first()
        }
        assertNull(lateValue)

        val replayed = MutableSharedFlow<String>(replay = 1)
        replayed.emit("Saved")
        assertEquals("Saved", replayed.first())
    }
}
~~~

Đoạn này kiểm tra trực tiếp sự khác biệt giữa `replay` và `extraBufferCapacity`. Trong `runTest`, timeout trên test dispatcher dùng thời gian ảo, không làm test chờ thật theo `Thread.sleep`.

### Test 5: SharedFlow giữ đúng thứ tự khi collector đã đăng ký

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ActiveSharedFlowTest {
    @Test
    fun seesBothEmissions() = runTest {
        val events = MutableSharedFlow<String>()
        val actual = mutableListOf<String>()

        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
            events.take(2).toList(actual)
        }

        events.emit("Note saved")
        events.emit("Sync queued")

        assertEquals(listOf("Note saved", "Sync queued"), actual)
    }
}
~~~

Khi SharedFlow không có replay và buffer, cần **đăng ký collector trước khi phát**. `backgroundScope` giúp test quản lý coroutine thu thập luồng có thể không kết thúc; tránh tạo một collector vô hạn trong `runTest` rồi không hủy nó.

## 8. Test tình huống WhileSubscribed không còn người thu thập

Test sau đo số lần bắt đầu và kết thúc upstream. Điểm quan trọng là `stateIn` được tạo trước nhưng chưa thu thập upstream khi chưa có subscriber:

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class WhileSubscribedFlowTest {
    @Test
    fun upstreamStopsAfterLastCollector() = runTest {
        var starts = 0
        var stops = 0

        val upstream = flow {
            starts++
            try {
                emit(42)
                awaitCancellation()
            } finally {
                stops++
            }
        }

        val state = upstream.stateIn(
            scope = backgroundScope,
            started = SharingStarted.WhileSubscribed(
                stopTimeoutMillis = 0
            ),
            initialValue = 0
        )

        runCurrent()
        assertEquals(0, starts)

        val collector = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            state.collect()
        }

        runCurrent()
        assertEquals(1, starts)
        assertEquals(42, state.value)

        collector.cancel()
        runCurrent()
        assertEquals(1, stops)

        // Cache mặc định vẫn giữ giá trị cuối.
        assertEquals(42, state.value)
    }
}
~~~

`runCurrent()` thúc đẩy các tác vụ đã lên lịch tại thời gian ảo hiện tại. Nếu cấu hình `stopTimeoutMillis = 5_000`, tiến thời gian ảo bằng `advanceTimeBy(5_000)` và tiếp theo là `runCurrent()`. Collector quay lại trước thời hạn có thể ngăn upstream bị dừng. Muốn xác nhận cache reset, thử `replayExpirationMillis = 0` và so sánh state với `initialValue` sau khi upstream dừng.

**Lưu ý:** Với `stateIn(..., WhileSubscribed)` mà chưa có collector, test chỉ đọc `state.value` có thể mãi thấy giá trị khởi tạo. Để kiểm thử dữ liệu đã truyền qua upstream, phải duy trì một collector trong quá trình phát; hướng dẫn Android cũng khuyến nghị tạo collector nền khi test trường hợp này.

## 9. Kiểm thử toán tử thời gian mà không sleep

Giả sử màn tìm ghi chú chỉ xử lý truy vấn mới khi người học ngừng gõ 300 ms. Có thể kiểm tra `debounce` với cùng một test scheduler:

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class, FlowPreview::class)
class DebounceTest {
    @Test
    fun onlyLastQueryAfterPause() = runTest {
        val queries = MutableSharedFlow<String>()
        val received = mutableListOf<String>()

        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
            queries.debounce(300).toList(received)
        }

        queries.emit("r")
        advanceTimeBy(100)
        queries.emit("ro")

        advanceTimeBy(299)
        runCurrent()
        assertEquals(emptyList<String>(), received)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("ro"), received)
    }
}
~~~

`debounce` có thể bỏ các giá trị trung gian theo thiết kế. Điều này hợp lý với từ khóa tìm kiếm nhưng có thể nguy hiểm khi mỗi thao tác **Save** phải được thực hiện. Dữ liệu quan trọng cần cơ chế commit vào Room hoặc outbox, không chỉ một luồng tìm kiếm đã debounce.

## 10. Room và WorkManager khi màn không còn collector

Ví dụ một DAO quan sát ghi chú đã lưu:

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY updatedAtMillis DESC")
    fun observeAll(): Flow<List<NoteEntity>>
}
~~~

`NoteEntity` và bảng `notes` là những thành phần giả định đã được định nghĩa trong dự án thực. Room có thể phát danh sách hiện tại cho một collector vừa đăng ký, rồi phát lại khi dữ liệu truy vấn thay đổi. **Room không hứa phát lại mọi phiên bản lịch sử khi trước đó không có collector**, nhưng bản ghi đã commit vẫn tồn tại để truy vấn.

Với ứng dụng offline-first:

1. Repository lưu tiến độ học/ghi chú vào Room.
2. Cùng logic lưu, ứng dụng ghi nhận trạng thái cần đồng bộ hoặc outbox bền vững.
3. WorkManager thực hiện đồng bộ khi ràng buộc mạng và lịch hệ thống cho phép; Worker đọc dữ liệu đã lưu thay vì đợi một sự kiện UI.
4. Khi màn quay lại, Repository và ViewModel phát state mới từ Room. Không cần phát lại tất cả tín hiệu SharedFlow đã xảy ra trong lúc ứng dụng ở nền.

Nếu tiến trình kết thúc, `StateFlow` và `SharedFlow` trong bộ nhớ cũng biến mất. Replay cache không thay thế được Room, và WorkManager không bảo đảm tác vụ chạy ngay khi có mạng. Khi cần không mất tiến độ, hãy thiết kế giao dịch lưu, idempotency, retry và giải quyết xung đột ở tầng dữ liệu.

## 11. Ma trận kiểm thử đề xuất

| Bối cảnh | Kịch bản | Kết quả cần xác nhận |
| --- | --- | --- |
| Cold Flow | Tạo Flow nhưng không collect | Khối nguồn chưa chạy |
| Cold Flow | Thu thập hai lần | Hai lượt chạy nguồn, mỗi lượt đúng thứ tự |
| StateFlow | Không có collector, gán A rồi B | `value` bằng B; collector mới nhận B |
| StateFlow | Gán hai snapshot bằng nhau | Không cần có hai lượt phát riêng |
| StateFlow | Producer nhanh, collector chậm | Không giả định nhận đủ mọi giá trị trung gian |
| SharedFlow replay 0 | Phát khi không ai nghe | Giá trị không được phát lại cho collector đến sau |
| SharedFlow replay 1 | Phát A, rồi B trước khi có collector | Collector mới nhận B |
| SharedFlow không buffer | Collector đã hoạt động rồi phát A, B | Nhận A và B theo lịch test xác định |
| WhileSubscribed | Chưa có subscriber | Upstream chưa chạy |
| WhileSubscribed | Subscriber cuối hủy, quá stop timeout | Upstream ngừng, cache theo cấu hình |
| Compose | App xuống dưới STARTED | Thu thập UI ngừng; mở lại thì thu thập tiếp |
| Room | Ghi bản ghi khi UI không thu thập | Khi quay lại đọc được dữ liệu đã commit |
| WorkManager | Màn đóng trong lúc chờ mạng | Đồng bộ dựa vào dữ liệu bền vững, không đợi UI |

Trước khi assert chuỗi giá trị của hot Flow, hãy đảm bảo thứ tự **khởi động collector → phát → chạy scheduler → assert**. Với `StandardTestDispatcher`, đôi khi cần `runCurrent()` hoặc `yield()` cho collector bắt đầu; với `UnconfinedTestDispatcher`, collector mới thường khởi động sớm, phù hợp cho một số test tuần tự. Cả hai phải dùng **cùng test scheduler** nếu cần kết luận về thời điểm.

## 12. Những lỗi thường gặp

- **Nhầm phát thành nhận:** `emit` trả về không chứng minh UI đã hiển thị.
- **Xem StateFlow là nhật ký sự kiện:** StateFlow giữ trạng thái mới nhất và có conflation.
- **Cho rằng buffer giữ sự kiện khi không ai thu thập:** `extraBufferCapacity` không thay thế `replay` khi thiếu subscriber.
- **Dùng replay 1 cho mọi hành động điều hướng:** có thể điều hướng lặp khi màn thu thập lại.
- **Chỉ assert giá trị `stateIn` khởi tạo:** `WhileSubscribed` chưa có collector nên upstream chưa chạy.
- **Dùng `toList()` trên hot Flow vô hạn:** test không kết thúc nếu không hủy hoặc dùng `take(n)`.
- **Dùng `Thread.sleep` trong unit test:** test chậm và phụ thuộc lịch CPU; dùng thời gian ảo.
- **Dùng SharedFlow để giữ công việc đồng bộ:** sự kiện trong bộ nhớ có thể bị mất khi màn không collect hoặc tiến trình bị kết thúc.
- **Nhầm trạng thái của UI với dữ liệu Room:** hủy collector chỉ ngừng việc quan sát, không xóa bản ghi đã commit.
- **Gọi `collectLatest` để lưu mọi sự kiện:** xử lý cũ có thể bị hủy; cần thiết kế hàng đợi công việc phù hợp.

## 13. Bài thực hành: dự đoán timeline không còn người thu thập

Ứng dụng có:

~~~kotlin
val screenState = MutableStateFlow("Idle")
val events = MutableSharedFlow<String>(
    replay = 0,
    extraBufferCapacity = 1
)
~~~

Các bước diễn ra đúng thứ tự:

| Thời điểm | Hành động |
| --- | --- |
| `t0` | Chưa có collector nào |
| `t1` | `screenState.value = "Loading"` |
| `t2` | `screenState.value = "Ready: 2 notes"` |
| `t3` | `events.tryEmit("Show success")` |
| `t4` | Collector của hai luồng bắt đầu hoạt động |
| `t5` | `screenState.value = "Ready: 3 notes"` và `events.emit("Sync queued")` |
| `t6` | Màn STOPPED, collector UI bị hủy |
| `t7` | Room ghi thêm một ghi chú |
| `t8` | Màn STARTED trở lại và ViewModel quan sát Room qua `WhileSubscribed(5_000)` |

**Yêu cầu:**

1. Collector của `screenState` ở `t4` thấy giá trị nào đầu tiên? Có nhận lại `Loading` không?
2. Sự kiện `Show success` có được giao lại ở `t4` không? Vì sao `tryEmit` có thể trả về `true`?
3. Ở `t5`, mỗi luồng có thể cung cấp giá trị gì?
4. Ở `t8`, làm thế nào màn cập nhật số ghi chú sau khi Room đã thay đổi?
5. Nếu `Sync queued` nghĩa là một công việc phải tiếp tục dù màn đóng, cần lưu dữ liệu gì và ở đâu?
6. Viết hai test: kiểm tra SharedFlow replay 0 khi không có collector; kiểm tra `WhileSubscribed` dừng upstream sau subscriber cuối.

### Đáp án tự đối chiếu

1. `"Ready: 2 notes"`; StateFlow cho người đến sau giá trị mới nhất, không phát lại toàn bộ chuỗi.
2. **Không**. Khi không có subscriber và `replay = 0`, sự kiện bị bỏ, `extraBufferCapacity` không cứu giá trị này. `tryEmit` chỉ báo phát không cần suspend.
3. Collector đã hoạt động có thể nhận `"Ready: 3 notes"` và `"Sync queued"`; dùng test scheduler để xác định thứ tự quan sát chi tiết.
4. Repository/Room phát snapshot hiện tại khi collector đăng ký lại; ViewModel cập nhật StateFlow, Compose đọc state. Cache cũ có thể hiển thị tạm trước khi dữ liệu Room mới đến.
5. Thay đổi ghi chú và trạng thái/outbox chờ đồng bộ phải lưu bền vững trong Room; WorkManager được lên lịch theo ràng buộc phù hợp, có retry và idempotency.
6. Có thể dùng **Test 4** và **Test WhileSubscribed** ở trên, bổ sung kiểm tra `starts`/`stops` và thời điểm đăng ký collector.

**Tự mở rộng:** Nếu `events` chuyển sang `replay = 1`, collector mới đến sau `t5` sẽ nhận tín hiệu gần nhất nào? Nếu `WhileSubscribed` có `replayExpirationMillis = 0`, `stateIn` quay về giá trị nào sau khi upstream đã ngừng? Giải thích vì sao cả hai thay đổi đều **không xóa bản ghi trong Room**.

## 14. Tài liệu chính thức

- [Kotlin — Flow](https://kotlinlang.org/docs/flow.html): cold Flow, operator, collect và hủy coroutine.
- [Kotlin — StateFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/): giá trị hiện tại và conflation theo `equals`.
- [Kotlin — SharedFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-shared-flow/): replay, buffer và subscriber đến sau.
- [Kotlin — MutableSharedFlow.tryEmit](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-mutable-shared-flow/try-emit.html): trường hợp `true` nhưng không có người nhận.
- [Kotlin — SharingStarted.WhileSubscribed](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-sharing-started/-companion/-while-subscribed.html): timeout, reset replay cache.
- [Android — Testing Kotlin flows](https://developer.android.com/kotlin/flow/test): `runTest`, StateFlow, collector nền và chiến lược test.
- [Android — Testing coroutines](https://developer.android.com/kotlin/coroutines/test): thời gian ảo và test dispatcher.
- [Android — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): kiến trúc producer/consumer Android.
- [Android — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): thu thập theo vòng đời trong Compose.
- [Android — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room và đồng bộ nền.

**Điểm cần ghi nhớ:** Muốn kiểm tra **chuỗi phát**, chủ động đặt collector đúng thời điểm và dùng `runTest` để điều khiển lịch chạy. Muốn hiểu **khi không có collector**, phân biệt cold Flow (nguồn chưa chạy), StateFlow (nhớ giá trị hiện tại), SharedFlow (chỉ replay theo cấu hình) và `stateIn/shareIn` (chạy upstream theo `SharingStarted`). Dữ liệu ghi chú/tiến độ cần tồn tại lâu dài phải được **lưu vào Room**; công việc đồng bộ được tổ chức bằng **WorkManager**.
