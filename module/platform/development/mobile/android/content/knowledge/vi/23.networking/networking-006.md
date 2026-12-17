# Giới hạn số request đồng thời và tránh tải lặp không cần thiết

> **Chương:** Kết nối mạng  
> **Ngữ cảnh:** Trong ứng dụng Android viết bằng Kotlin và Jetpack Compose, màn hình danh sách ghi chú lấy dữ liệu từ Room/Flow rồi đồng bộ với API qua Retrofit/OkHttp. Khi người dùng cuộn nhanh, nhập từ khóa, mở lại màn hình hoặc khi WorkManager chạy đồng bộ nền, nhiều yêu cầu có thể xuất hiện gần như đồng thời. Nếu thiếu giới hạn và cơ chế nhận diện công việc đã chạy, ứng dụng có thể tạo quá nhiều kết nối, tải lặp cùng nội dung, tốn pin/dữ liệu di động và gây nghẽn máy chủ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **số request đồng thời**, **tổng số request**, **request trùng đang chạy**, **tải lại theo chính sách cache** và **retry**.
2. Dùng **kotlinx.coroutines.sync.Semaphore** để giới hạn số lời gọi mạng đang thực thi trong một phạm vi xác định.
3. Dùng cơ chế **single-flight** để các caller đồng thời cần cùng dữ liệu chờ **một** lời gọi thực tế, thay vì tự gửi những request giống nhau.
4. Thiết kế **khóa nhận diện request** gồm phương thức, resource ID, tham số lọc và phạm vi tài khoản; không gộp nhầm các yêu cầu có ý nghĩa khác nhau.
5. Tránh tạo request ngoài ý muốn vì **recomposition**, thay đổi trạng thái nhập liệu, thao tác cuộn hoặc nhiều collector quan sát cùng một luồng.
6. Phối hợp giới hạn request với **ViewModel, StateFlow, collectAsStateWithLifecycle(), Room, Retrofit/OkHttp và WorkManager**.
7. Phân biệt **single-flight trong lúc đang chạy** với **cache sau khi có kết quả**, cũng như chống gửi trùng **GET** với idempotency dành cho thao tác **ghi**.
8. Kiểm thử được **số lần gọi API thực sự**, **đỉnh số request đồng thời**, xử lý lỗi, hủy coroutine và hành vi khi người dùng đổi tài khoản.

**Sản phẩm thực hành:** một ứng dụng Compose mô phỏng 12 nhu cầu tải chi tiết ghi chú, trong đó chỉ có 8 ID khác nhau. Coordinator dùng Semaphore tối đa **3** request mạng đồng thời và single-flight để không tải cùng ID nhiều lần nếu các yêu cầu còn đang chạy. Các chỉ số giúp người học **quan sát bằng dữ liệu**, thay vì kết luận hiệu năng chỉ vì số coroutine ít hơn.

## 2. Tại sao giới hạn concurrency và chống tải lặp là hai vấn đề khác nhau?

Xét màn hình sổ tay:

~~~text
Người dùng mở danh sách
       │
       ├── Ghi chú #1 cần chi tiết
       ├── Ghi chú #2 cần chi tiết
       ├── Ghi chú #2 cần chi tiết (một thành phần khác hỏi lại)
       ├── Ghi chú #3 cần chi tiết
       ├── Ghi chú #4 cần chi tiết
       ├── Ghi chú #4 cần chi tiết (yêu cầu lặp)
       ├── ...
       └── Có 12 nhu cầu lấy dữ liệu, nhưng chỉ 8 ID khác nhau
~~~

Nếu ứng dụng lập tức tạo 12 lời gọi HTTP, có hai nhóm công việc không cần thiết:

- **Đồng thời quá nhiều:** ví dụ 12 request cùng hoạt động gây áp lực lên connection pool, băng thông, CPU, RAM và giới hạn API.
- **Cùng dữ liệu được hỏi nhiều lần:** hai request **GET /notes/2** cùng tài khoản, cùng tham số, cùng lúc có thể trả cùng kết quả; một request là đủ để nhiều caller dùng chung.

Hai giải pháp giải quyết hai vấn đề riêng:

| Cơ chế | Trả lời câu hỏi | Điều nó không tự làm |
| --- | --- | --- |
| **Semaphore, tối đa N permits** | Tại một thời điểm có nhiều nhất N công việc đi vào vùng gọi API được bảo vệ. | Không nhận ra hai request cùng ID; chúng vẫn có thể chạy tuần tự. |
| **Single-flight theo khóa** | Có công việc lấy đúng dữ liệu này đang chạy chưa? Nếu có, dùng chung kết quả. | Không ngăn 100 khóa **khác nhau** cùng gửi API nếu không có giới hạn bổ sung. |
| **Cache/Room** | Kết quả đã có và còn phù hợp để dùng lại chưa? | Không tự đảm bảo nhiều lần cache miss đồng thời chỉ tạo một request. |
| **Debounce/distinctUntilChanged** | Những thay đổi liên tiếp của một nguồn có nên tạo request ngay không? | Không tự giới hạn tổng concurrency của nhiều màn hình hoặc nhiều nguồn. |
| **WorkManager unique work** | Có nên enqueue thêm cùng công việc local chưa hoàn tất không? | Không thay thế cơ chế dedup tại API/server và không tự chặn GET trùng từ UI. |

Mô hình kết hợp:

~~~text
12 yêu cầu logic từ UI
        │
        ▼
Single-flight theo key
        │
        ├── key #2: hai caller chờ một Deferred
        ├── key #4: hai caller chờ một Deferred
        └── ... tổng cộng 8 key khác nhau
        │
        ▼
Semaphore(3)
        │
        ├── Tối đa 3 GET đang thực thi
        └── Các GET khác chờ permit
        │
        ▼
API server
~~~

**Lưu ý:** số request giới hạn bởi một Semaphore chỉ có ý nghĩa trong **phạm vi cùng dùng đối tượng Semaphore đó**. Nếu mỗi item tự tạo Semaphore(3), tổng số request của cả màn hình vẫn có thể rất lớn. Phải đặt bộ giới hạn ở đúng nơi chia sẻ, ví dụ repository, coordinator hoặc tầng kết nối chung được quản lý theo scope rõ ràng.

## 3. Đếm đúng: coroutine không đồng nghĩa request mạng

Một coroutine có thể đang chờ Semaphore mà **chưa gửi HTTP**. Một request đang chờ phản hồi có thể sử dụng kết nối do OkHttp điều phối, nhưng không nhất thiết tương đương một luồng hệ điều hành. HTTP/2 còn có thể dùng nhiều stream trên một kết nối.

Vì vậy, trong báo cáo hiệu năng phải phân biệt:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Logical demands** | Số nơi trong code hoặc số lượt người dùng cần cùng dữ liệu. |
| **Actual API calls** | Số lần lời gọi đến API client thực sự bắt đầu. |
| **Active API calls** | Số request đang trong vùng gọi mạng tại một thời điểm. |
| **Peak active** | Mức đồng thời cao nhất quan sát được trong một lượt thử. |
| **Queue wait** | Thời gian chờ permit hoặc chờ công việc dùng chung trước khi lấy kết quả. |
| **End-to-end latency** | Từ lúc có nhu cầu tới khi UI nhận dữ liệu/hiển thị lỗi. |
| **Cache hit ratio** | Tỷ lệ yêu cầu lấy được từ cache có hiệu lực mà không cần network. |

Mục tiêu không phải đơn thuần “số request càng ít càng tốt”. Nếu giới hạn quá thấp, màn hình có thể tải chậm đáng kể; nếu cache quá lâu, dữ liệu có thể cũ. Hãy chọn ngân sách đồng thời và chính sách dữ liệu dựa trên kết quả đo, đặc tính API và trải nghiệm.

## 4. Giới hạn request mạng bằng Coroutine Semaphore

**Semaphore** cung cấp số lượng permit. Một coroutine phải nhận được permit trước khi vào vùng được bảo vệ; khi xong, permit được trả lại. Trong Kotlin Coroutines, **withPermit** giúp trả permit khi khối hoàn tất hoặc bị hủy bằng exception.

~~~kotlin
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit

class LimitedNoteGateway(
    private val api: NotesApi
) {
    private val permits = Semaphore(permits = 3)

    suspend fun fetchNote(id: Long): NoteDto {
        require(id > 0L)
        return permits.withPermit {
            api.getNote(id)
        }
    }
}
~~~

Ví dụ giả định **NotesApi.getNote(id)** là lời gọi suspend của Retrofit và **NoteDto** là dữ liệu được trả về. Khi nhiều caller đồng thời dùng **cùng một** LimitedNoteGateway, tối đa ba lời gọi **api.getNote()** ở bên trong vùng bảo vệ có thể hoạt động cùng thời điểm.

**Tại sao dùng withPermit thay vì acquire/release thủ công?**

~~~kotlin
// Dễ quên release nếu có throw/cancel:
permits.acquire()
val note = api.getNote(id)
permits.release()
~~~

Nếu API ném IOException hoặc coroutine bị hủy trong khi đang giữ permit, đoạn trên có thể **không chạy release()**, khiến các request sau chờ vô hạn. Có thể sửa bằng **try/finally**, nhưng **withPermit** dễ đọc và an toàn hơn cho ví dụ thông thường.

### 4.1. Chỉ giữ permit quanh công việc thực sự cần giới hạn

~~~kotlin
suspend fun loadAndDisplay(id: Long): NoteUiModel {
    val dto = permits.withPermit {
        api.getNote(id)  // Vùng cần giới hạn lời gọi network.
    }
    return mapDtoToUiModel(dto)
}
~~~

Không cần giữ permit trong suốt quá trình UI render, chờ người dùng thao tác hoặc ghi Room dài không liên quan đến ngân sách request mạng. Nếu một số bước cũng tiêu thụ tài nguyên có giới hạn khác, hãy thiết kế **bộ giới hạn riêng**.

### 4.2. Giới hạn 3 có phải cấu hình tối ưu?

**Không.** Số **3** là giá trị thử nghiệm. Một API cho phép 2 request đồng thời/tài khoản, một API khác cho phép 10, và HTTP/2/độ trễ mạng có thể khiến lựa chọn tốt thay đổi. Bắt đầu bằng giá trị thận trọng, đo tốc độ tải, thời gian chờ và lỗi **429/503**, rồi chỉnh theo hợp đồng dịch vụ và kết quả thực.

Một Semaphore(3) cũng **không phải rate limiter 3 request/giây**: nếu mỗi request chỉ mất 10 ms, hệ thống có thể gửi nhiều hơn 3 request mỗi giây. **Concurrency limit** và **rate limit** là hai ràng buộc khác nhau.

## 5. Single-flight: nhiều caller dùng chung một request đang chạy

**Single-flight** là cách phối hợp để những yêu cầu đồng thời có cùng key sử dụng chung một công việc đang thực hiện. Trong coroutine Kotlin, một triển khai có thể giữ **Map<Key, Deferred<Result>>**:

~~~text
Caller A muốn GET note 42 ──► Map chưa có key 42
                                    │
                                    ▼
                              Tạo Deferred X
                                    │
Caller B muốn GET note 42 ──► Map có key 42
                                    │
                                    ▼
                         Cả A và B await X
                                    │
                                    ▼
                           Một request API
                                    │
                                    ▼
                          Cùng nhận kết quả
~~~

Điểm then chốt là thao tác **kiểm tra map và tạo Deferred** phải được đồng bộ. Nếu hai caller cùng đọc map trống trước khi ai kịp ghi, chúng có thể cùng tạo hai request. Dùng **Mutex.withLock** để bảo vệ thao tác đó.

### 5.1. Một Coordinator có Semaphore và single-flight

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit

class NoteRequestCoordinator(
    private val api: NoteApi,
    private val ownerScope: CoroutineScope,
    parallelism: Int = 3
) {
    init {
        require(parallelism > 0)
    }

    private val permits = Semaphore(parallelism)
    private val mutex = Mutex()
    private val inFlight = mutableMapOf<Long, Deferred<NoteDto>>()

    suspend fun getNote(id: Long): NoteDto {
        require(id > 0L)

        val deferred = mutex.withLock {
            val existing = inFlight[id]
            if (existing != null && existing.isActive) {
                existing
            } else {
                // Công việc dùng chung gắn với ownerScope rõ ràng,
                // không bị hủy chỉ vì một caller thôi chờ.
                val created = ownerScope.async(
                    start = CoroutineStart.LAZY
                ) {
                    permits.withPermit {
                        api.getNote(id)
                    }
                }

                inFlight[id] = created
                created.invokeOnCompletion {
                    ownerScope.launch {
                        mutex.withLock {
                            // Không xóa nhầm request mới của cùng ID.
                            if (inFlight[id] === created) {
                                inFlight.remove(id)
                            }
                        }
                    }
                }
                created.start()
                created
            }
        }

        return deferred.await()
    }
}
~~~

**Các bất biến của code:**

1. **mutex** giữ vùng tìm/thêm Deferred vào map; khi hai coroutine gọi cùng ID gần nhau, chúng thường nhận cùng Deferred đang hoạt động.
2. **Semaphore(3)** chỉ được lấy khi Deferred thật sự đi vào **api.getNote()**, không tốn permit riêng cho từng caller chờ kết quả.
3. **ownerScope** quyết định vòng đời công việc dùng chung. Một caller hủy việc **await()** không tự hủy request của những caller khác.
4. **invokeOnCompletion** lên lịch gỡ phần tử map sau khi công việc kết thúc. Khi map đã chứa một Deferred mới của cùng ID, kiểm tra **===** tránh xóa nhầm công việc mới.
5. Khi công việc đã kết thúc, lần gọi tiếp theo có thể tạo request mới: đây là **single-flight trong lúc đang chạy**, **không phải cache có TTL**.

**Giới hạn thiết kế:** Code mẫu dành cho một coordinator có scope sở hữu rõ ràng (ở demo là **viewModelScope**). Nếu scope bị hủy, các công việc dùng chung bị hủy, và đoạn cleanup được lên lịch trong scope đó cũng có thể không chạy; coordinator khi ấy không nên được dùng tiếp. Với singleton repository sống lâu trong ứng dụng, cần một scope có lifecycle thích hợp, chính sách hủy khi không còn người chờ, cleanup khi kết thúc scope và tách cache/account rõ ràng.

### 5.2. Vì sao không đặt coroutine dùng chung trong scope của caller đầu tiên?

Nếu dùng child coroutine trực tiếp của **caller A**, khi A bị hủy vì người dùng đổi màn hình, request chung có thể bị hủy dù caller B vẫn cần nó. **Single-flight** cần chỉ rõ **ai sở hữu công việc**, chính sách hủy và chia sẻ.

Ở demo, **ownerScope=viewModelScope**: nếu một lần gọi **getNote()** bị hủy nhưng ViewModel còn, request dùng chung vẫn có thể chạy. Khi ViewModel bị clear, scope bị hủy và request được hủy theo cơ chế coroutine. Nếu ứng dụng muốn hủy request khi **không còn bất kỳ consumer nào**, phải thiết kế đếm consumer và vòng đời khác; đừng giả định single-flight tự làm điều đó.

### 5.3. Single-flight không phải cache

~~~text
T=0 ms: caller A gọi GET #42 → request X bắt đầu.
T=5 ms: caller B gọi GET #42 → await X.
T=300 ms: X hoàn tất → A và B nhận kết quả.
T=900 ms: caller C gọi GET #42 → có thể tạo request Y mới.
~~~

Nếu dữ liệu ít thay đổi và muốn tránh Y, cần một **cache** (ví dụ Room là nguồn dữ liệu chính, memory cache có TTL hoặc HTTP cache với ETag/Cache-Control) và **chính sách dữ liệu còn mới**. Single-flight giúp chống các **cache miss trùng đồng thời**, không giữ kết quả lâu dài.

## 6. Ví dụ hoàn chỉnh: đo request trùng và số request đồng thời trong Compose

Ví dụ sau dùng **FakeNoteApi** mô phỏng một API có độ trễ để chạy mà không cần server, token hoặc quyền INTERNET. Mục tiêu là **kiểm chứng concurrency/single-flight** bằng số đếm, không giả định rằng đếm coroutine tương đương HTTP request thật.

Tạo dự án **Empty Activity** bằng Kotlin + Jetpack Compose Material 3. Bảo đảm có Lifecycle ViewModel, **Lifecycle Runtime Compose** và Kotlin Coroutines tương thích với cấu hình dự án. Đặt các lớp sau trong **MainActivity.kt**, thay package đúng với dự án.

~~~kotlin
package com.example.networkingdemo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit

data class NoteDto(
    val id: Long,
    val title: String
)

interface NoteApi {
    suspend fun getNote(id: Long): NoteDto
}

// Fake API: delay không chặn main thread.
// AtomicInteger giúp đếm an toàn khi các coroutine chạy đồng thời.
class FakeNoteApi : NoteApi {
    private val active = AtomicInteger(0)
    private val peak = AtomicInteger(0)
    private val attempts = AtomicInteger(0)

    val requestCount: Int get() = attempts.get()
    val maxConcurrent: Int get() = peak.get()

    override suspend fun getNote(id: Long): NoteDto {
        val nowActive = active.incrementAndGet()
        attempts.incrementAndGet()

        // Atomic maximum dùng CAS, không giả định đang ở một thread.
        while (true) {
            val previous = peak.get()
            if (nowActive <= previous ||
                peak.compareAndSet(previous, nowActive)
            ) {
                break
            }
        }

        return try {
            delay(600L)
            NoteDto(id, "Ghi chú " + id)
        } finally {
            active.decrementAndGet()
        }
    }
}

class NoteRequestCoordinator(
    private val api: NoteApi,
    private val ownerScope: CoroutineScope,
    parallelism: Int = 3
) {
    init {
        require(parallelism > 0)
    }

    private val permits = Semaphore(parallelism)
    private val mutex = Mutex()
    private val inFlight = mutableMapOf<Long, Deferred<NoteDto>>()

    suspend fun getNote(id: Long): NoteDto {
        require(id > 0L)
        val task = mutex.withLock {
            val running = inFlight[id]
            if (running != null && running.isActive) {
                running
            } else {
                val newTask = ownerScope.async(
                    start = CoroutineStart.LAZY
                ) {
                    permits.withPermit {
                        api.getNote(id)
                    }
                }
                inFlight[id] = newTask
                newTask.invokeOnCompletion {
                    ownerScope.launch {
                        mutex.withLock {
                            if (inFlight[id] === newTask) {
                                inFlight.remove(id)
                            }
                        }
                    }
                }
                newTask.start()
                newTask
            }
        }
        return task.await()
    }
}

data class DemoUiState(
    val running: Boolean = false,
    val logicalCalls: Int = 0,
    val uniqueIds: Int = 0,
    val actualCalls: Int = 0,
    val peakActive: Int = 0,
    val noteTitles: List<String> = emptyList(),
    val message: String = "Nhấn Chạy thử để bắt đầu."
)

class DemoViewModel : ViewModel() {
    private val fakeApi = FakeNoteApi()
    private val coordinator = NoteRequestCoordinator(
        api = fakeApi,
        ownerScope = viewModelScope,
        parallelism = 3
    )

    private val _uiState = MutableStateFlow(DemoUiState())
    val uiState = _uiState.asStateFlow()

    fun runBatch() {
        if (_uiState.value.running) return

        val ids = listOf(
            1L, 2L, 2L, 3L, 4L, 4L,
            5L, 6L, 7L, 8L, 7L, 8L
        )
        val callsBefore = fakeApi.requestCount
        _uiState.update {
            it.copy(
                running = true,
                logicalCalls = ids.size,
                uniqueIds = ids.distinct().size,
                noteTitles = emptyList(),
                message = "Đang tải mô phỏng..."
            )
        }

        viewModelScope.launch {
            try {
                val fetched = coroutineScope {
                    ids.map { id ->
                        async { coordinator.getNote(id) }
                    }.awaitAll()
                }
                _uiState.update {
                    it.copy(
                        running = false,
                        actualCalls = fakeApi.requestCount - callsBefore,
                        peakActive = fakeApi.maxConcurrent,
                        noteTitles = fetched
                            .distinctBy { note -> note.id }
                            .map { note -> note.title },
                        message = "Hoàn thành lượt thử."
                    )
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        running = false,
                        message = "Tải thất bại: " +
                            (error.message ?: "Không rõ nguyên nhân")
                    )
                }
            }
        }
    }
}

class MainActivity : ComponentActivity() {
    private val demoViewModel: DemoViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                DemoScreen(demoViewModel)
            }
        }
    }
}

@Composable
private fun DemoScreen(viewModel: DemoViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Giới hạn tải ghi chú",
                style = MaterialTheme.typography.headlineSmall
            )
            Text(
                "12 nhu cầu tải, 8 ID; tối đa 3 API calls đồng thời."
            )
            Button(
                enabled = !state.running,
                onClick = viewModel::runBatch
            ) {
                Text("Chạy thử")
            }
            if (state.running) {
                CircularProgressIndicator()
            }
            Text(state.message)
            Text("Yêu cầu logic: " + state.logicalCalls)
            Text("Số ID khác nhau: " + state.uniqueIds)
            Text("API calls thực tế: " + state.actualCalls)
            Text("Đỉnh API calls đồng thời: " + state.peakActive)
            Text("Kết quả: " + state.noteTitles.joinToString())
        }
    }
}
~~~

### 6.1. Cách chạy và đọc kết quả

1. Chạy app trên một emulator hoặc điện thoại.
2. Nhấn **Chạy thử** một lần; trong khi đang chạy nút bị vô hiệu hóa.
3. Khi hoàn tất, so sánh **yêu cầu logic**, **số ID**, **số API calls thực tế** và **đỉnh đồng thời**.
4. Trong một lượt chạy mới với ViewModel mới, dữ liệu mẫu gồm **12 nhu cầu**, **8 ID khác nhau**. Nếu các request trùng đều cùng đến trong lúc nhiệm vụ của ID đó chưa kết thúc, single-flight sẽ khiến lượt thử chỉ thực thi **8 lời gọi API giả**.
5. Vì Semaphore có 3 permit, **đỉnh số lời gọi giả đang chạy không thể vượt 3** trong coordinator này. Số đỉnh đo thực tế có thể là 1, 2 hoặc 3 tùy lịch thực thi, dù với 8 ID và mỗi call có delay 600 ms thường sẽ thấy 3.

**Kết quả dự kiến để tự đối chiếu (không phải benchmark trên thiết bị của bạn):**

| Chỉ số | Giá trị suy ra từ dữ liệu demo |
| --- | ---: |
| Số nhu cầu lấy chi tiết | 12 |
| Số ID khác nhau | 8 |
| Số API calls tối ưu khi mọi bản trùng overlap | 8 |
| Mức đồng thời tối đa theo Semaphore | 3 |

**Đừng đánh đồng FakeNoteApi với đo mạng thực.** Hàm **delay(600)** mô phỏng chờ không khóa luồng, không có DNS, TCP/TLS, HTTP/2, timeout server, giới hạn rate, bộ nhớ cache HTTP hoặc kết nối thật. Mã giúp kiểm tra **thuật toán điều phối**, không chứng minh kết quả latency/FPS khi chạy production.

### 6.2. Vì sao chỉ số có thể khác khi thử lần thứ hai?

**FakeNoteApi.requestCount** là tổng số lệnh API giả trong cả vòng đời ViewModel, còn UI lấy chênh lệch **requestCount - callsBefore** để đo số lần của một batch. Chỉ số **maxConcurrent** trong code là đỉnh tích lũy kể từ khi ViewModel tạo ra, không được reset ở mỗi lượt; nếu cần phân tích riêng từng batch, hãy tạo một phiên đo riêng, có counter/per-run metrics và bảo đảm không có request từ batch trước còn chạy.

Nếu các yêu cầu trùng được đưa đến **sau khi** Deferred cũ hoàn tất, single-flight có thể tạo lượt tải mới; đó là hành vi đúng của cơ chế *in-flight only*. Muốn bảo đảm lần gọi sau dùng dữ liệu cũ trong một khoảng thời gian, cần cache/Room và thời hạn hiệu lực rõ ràng.

### 6.3. Tại sao mã demo vẫn tạo 12 coroutine?

Mỗi nhu cầu sinh một coroutine **await** kết quả. Chúng không nhất thiết tạo 12 request API vì single-flight dùng chung Deferred và Semaphore giới hạn lời gọi mạng. Nhưng nếu màn hình tạo **hàng chục nghìn coroutine**, bộ nhớ và chi phí quản lý hàng đợi vẫn tăng.

Với số lượng rất lớn, cần **giới hạn cả số nhiệm vụ được đưa vào hàng đợi**: dùng Paging 3 cho danh sách dài, batch API, xử lý theo nhóm hoặc pipeline có capacity/backpressure phù hợp. Semaphore chỉ giới hạn **số đang vào vùng API**, không giới hạn tổng số caller đang chờ.

## 7. Chọn khóa single-flight như thế nào cho đúng?

Ví dụ demo chỉ dùng **id: Long** làm khóa vì có **một loại GET**, **một API giả** và **không có tài khoản**. Trong ứng dụng thật, khóa quá đơn giản có thể gộp nhầm những yêu cầu khác nhau.

Giả sử hai màn hình đều gọi **GET /v1/notes/42**:

- Màn hình A đang đăng nhập **tài khoản A**.
- Màn hình B hoặc phiên sau đang đăng nhập **tài khoản B**.

Nếu coordinator dùng khóa duy nhất là **42**, một kết quả của tài khoản A có nguy cơ được chia sẻ cho B. Đây không chỉ là lỗi giao diện mà có thể là **rò rỉ dữ liệu riêng tư**.

Một kiểu khóa rõ nghĩa hơn:

~~~kotlin
data class NoteRequestKey(
    val accountId: String,
    val resourceId: Long,
    val representation: String,
    val localeTag: String
)
~~~

Với API tổng quát, có thể cần phân biệt thêm:

| Thành phần khóa | Khi nào quan trọng? | Ví dụ |
| --- | --- | --- |
| **Tài khoản / tenant / authorization scope** | Dữ liệu có quyền truy cập theo người dùng hoặc tổ chức. | Ghi chú 42 của A khác ghi chú 42 của B. |
| **HTTP method và loại thao tác** | Cùng đường dẫn nhưng GET và thao tác sửa có ý nghĩa khác nhau. | GET /notes/42 khác PATCH /notes/42. |
| **Đường dẫn/tài nguyên** | Các endpoint trả dữ liệu khác nhau. | /notes/42 khác /notes/43. |
| **Query/filter/sort/page** | Cùng endpoint nhưng bộ dữ liệu trả về khác. | page=1 khác page=2; sort=asc khác sort=desc. |
| **Locale hoặc định dạng phản hồi** | Máy chủ trả văn bản/đơn vị khác theo ngôn ngữ hoặc Accept. | Accept-Language=vi khác ar. |
| **Phân vùng cache hoặc dữ liệu nhạy cảm** | Nội dung phụ thuộc quyền hoặc tính năng. | Chỉ xem ghi chú được chia sẻ vs riêng tư. |
| **Chính sách refresh** | Một yêu cầu force-refresh có cần vượt cache đang có không? | Reload chủ động vs đọc cache hợp lệ. |

**Quy tắc:** Hai request chỉ được dùng chung công việc nếu **cùng lời gọi đó được phép trả cùng một kết quả cho cả hai caller** theo hợp đồng API. Không tạo khóa bằng một phần URL nếu bỏ sót filter, token scope hoặc representation.

### 7.1. Khóa cho URL có query

~~~text
GET /notes?tag=android&page=1&sort=recent
GET /notes?page=1&sort=recent&tag=android
~~~

Hai URL này có thể cùng ý nghĩa nếu backend không quan tâm thứ tự query, nhưng **không được tự giả định mọi tham số đều commutative**. Nếu chuẩn hóa, hãy xây dựng từ **cấu trúc tham số đã parse** theo quy tắc được API cam kết, không chỉ sắp xếp chuỗi URL một cách mù quáng.

Đối với những nguồn dữ liệu có **ETag** hoặc phiên bản khác, dữ liệu và chính sách kiểm tra mới/cũ cũng cần được tính đến.

### 7.2. Đổi tài khoản: hủy/cô lập công việc cũ

Khi đăng xuất:

1. Ngừng khởi tạo request mới trong phạm vi phiên cũ.
2. Hủy hoặc cô lập các request đang chạy theo thiết kế.
3. Xóa cache riêng tư thuộc tài khoản cũ nếu chính sách bảo mật yêu cầu.
4. Dùng coordinator/cache key mang thông tin **tài khoản mới**.
5. Không dùng callback của request cũ để cập nhật UI của tài khoản mới.

Chỉ dùng **accountId** trong key vẫn chưa đủ nếu một kết quả cũ được áp dụng vào state hiện tại sau khi user đã chuyển phiên. ViewModel/repository phải kiểm tra **phiên dữ liệu mà kết quả thuộc về**, hoặc hủy scope cũ để không cập nhật nhầm.

## 8. Tránh tải lại vì Compose recomposition

Compose có thể chạy lại hàm composable khi state thay đổi. Không đặt lời gọi mạng trong **thân hàm composable**:

~~~kotlin
@Composable
fun BadNoteScreen(repository: NoteRepository) {
    // Sai: recomposition có thể kích hoạt lại công việc.
    repository.launchFetchNote(42L)
}
~~~

Một composable nên mô tả UI từ state và phát **sự kiện** khi người dùng thao tác, thay vì trực tiếp thực hiện side effect mỗi lần được gọi.

### 8.1. Ưu tiên ViewModel giữ yêu cầu gắn với màn hình

~~~text
Compose UI
   │ đọc UI state
   ▼
ViewModel StateFlow
   │ nhận onOpenNote(42), onRefresh(), onQueryChanged(...)
   ▼
Repository / Coordinator
   │
   ├── Room cache/Flow
   └── Single-flight + Semaphore + API
~~~

Trong màn hình chi tiết, ViewModel có thể lấy **noteId** từ **SavedStateHandle**, khởi động tải dữ liệu theo id một lần ở logic thích hợp, rồi biến kết quả thành **StateFlow<NoteUiState>**. Màn hình Compose dùng **collectAsStateWithLifecycle()** để quan sát. Khi xoay màn hình, collector mới nhận state hiện tại; việc tạo lại composition không nhất thiết tạo một request mới.

**Tránh gọi refresh trong mỗi lần collect StateFlow**, vì một màn hình quay lại STARTED có thể được tạo collector mới để đọc giá trị hiện tại. Hãy định nghĩa sự kiện refresh hoặc chính sách freshness rõ ràng.

### 8.2. LaunchedEffect không phải nút “chỉ chạy đúng một lần mãi mãi”

~~~kotlin
@Composable
fun NoteRoute(
    noteId: Long,
    onLoad: (Long) -> Unit
) {
    LaunchedEffect(noteId) {
        onLoad(noteId)
    }
}
~~~

**LaunchedEffect(noteId)** chạy khi đi vào composition và khi key đổi. Nếu composable rời composition rồi được tạo lại, effect có thể chạy lại dù noteId vẫn là 42. Nó hữu ích cho một số tác vụ gắn với composition nhưng **không tự tạo cache, idempotency hoặc khôi phục state qua process**.

Nếu mỗi lần mở màn hình cần kiểm tra freshness, việc effect chạy lại có thể là có chủ đích. Hãy để repository quyết định có cần gọi mạng hay không theo cache timestamp, ETag hoặc trạng thái lệnh đã tải. Không dùng **remember { ... }** để thay thế quản lý dữ liệu bền vững.

### 8.3. Nhiều collector quan sát cùng một nguồn

Một repository trả **cold Flow** từ network có thể bắt đầu lời gọi mới khi mỗi collector thu thập:

~~~kotlin
// Ý tưởng cần chú ý: mỗi collect có thể thực hiện lại block flow.
fun observeNoteFromNetwork(id: Long) = flow {
    emit(api.getNote(id))
}
~~~

Khi hai composable cùng collect flow này độc lập, có thể sinh hai request. Tùy nhu cầu:

- Tạo **StateFlow** hoặc **SharedFlow** có scope và chính sách **stateIn/shareIn** rõ ràng ở ViewModel/repository.
- Ưu tiên **Room Flow** làm nguồn state ổn định; một job refresh làm mới dữ liệu trong Room.
- Dùng single-flight tại tầng API/repository cho những cache miss đồng thời.

**stateIn/shareIn không tự giới hạn số kết nối tới mọi endpoint**. Nó chia sẻ một upstream cụ thể theo scope và chính sách đã cấu hình; nhiều upstream khác nhau vẫn cần budget nếu hệ thống yêu cầu.

## 9. Tìm kiếm: debounce, distinctUntilChanged và hủy yêu cầu cũ

Một ô tìm kiếm được gõ từng ký tự:

~~~text
"a" → "an" → "and" → "andr" → "andro" → "android"
~~~

Nếu mỗi lần **onValueChange** gọi server ngay, người dùng gõ 7 ký tự có thể gây nhiều request mà chỉ quan tâm kết quả của từ khóa cuối.

Đối với tìm kiếm tức thời, thường kết hợp:

1. **debounce**: chỉ tiếp tục khi người dùng tạm ngừng nhập một khoảng phù hợp.
2. **distinctUntilChanged**: bỏ những truy vấn liên tiếp tương đương sau khi chuẩn hóa theo chính sách sản phẩm.
3. **flatMapLatest** hoặc cơ chế hủy job cũ: khi truy vấn mới đến, ngừng quan tâm kết quả cũ.
4. **StateFlow** cho UI state và thu thập theo lifecycle.
5. Giới hạn request trên repository để nhiều màn hình/tìm kiếm khác nhau không vượt ngân sách.

### 9.1. Ví dụ ViewModel cho tìm kiếm

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.SharingStarted

sealed interface SearchUiState {
    data object Empty : SearchUiState
    data object Loading : SearchUiState
    data class Content(val notes: List<NoteDto>) : SearchUiState
    data class Error(val message: String) : SearchUiState
}

interface NoteSearchRepository {
    suspend fun search(keyword: String): List<NoteDto>
}

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class SearchViewModel(
    private val repository: NoteSearchRepository
) : ViewModel() {
    private val query = MutableStateFlow("")

    fun onQueryChanged(value: String) {
        query.value = value
    }

    val results: StateFlow<SearchUiState> = query
        .map { it.trim() }
        .debounce(300L)
        .distinctUntilChanged()
        .flatMapLatest { keyword ->
            if (keyword.isBlank()) {
                flowOf(SearchUiState.Empty)
            } else {
                flow<SearchUiState> {
                    emit(SearchUiState.Loading)
                    val notes = repository.search(keyword)
                    emit(SearchUiState.Content(notes))
                }.catch { error ->
                    if (error is CancellationException) throw error
                    emit(
                        SearchUiState.Error(
                            "Không tìm kiếm được, hãy thử lại."
                        )
                    )
                }
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = SearchUiState.Empty
        )
}
~~~

**Giả định:** đoạn code dùng cú pháp **data object** được hỗ trợ bởi phiên bản Kotlin của dự án; nếu không, dùng **object**. Để đưa ViewModel có constructor parameter vào ứng dụng thật cần ViewModel factory hoặc dependency injection. **NoteSearchRepository** phải được triển khai với Retrofit/Room và chính sách xử lý lỗi phù hợp.

**Vì sao flatMapLatest quan trọng?** Khi người dùng gõ **android** sau **andro**, kết quả từ **andro** không nên đến sau và ghi đè kết quả mới. Khi upstream phát từ khóa mới, việc collect flow con cũ bị hủy. Với Retrofit suspend có hỗ trợ cancellation, việc hủy có thể khiến HTTP call được hủy; dù vậy, server có thể đã nhận request trước khi hủy.

**Không dùng cách này để hủy mù quáng một lệnh ghi quan trọng.** GET tìm kiếm và POST tạo ghi chú có chính sách xử lý khác nhau. Một POST có thể đã commit dù coroutine client bị hủy, nên cần commandId/idempotency ở API.

### 9.2. Từ khóa được chuẩn hóa ở đâu?

Trong ví dụ dùng **trim()**. Tùy ứng dụng, có thể chuẩn hóa khoảng trắng hoặc khác biệt chữ hoa/thường, nhưng không tự áp dụng quy tắc phá vỡ ý nghĩa truy vấn. Với tiếng Việt có dấu hoặc các ngôn ngữ khác, một phép chuẩn hóa quá mạnh có thể làm kết quả khác dự kiến.

Nếu **“ a ”** và **“a”** được backend xem là khác nhau, bạn không được coi chúng là cùng key. Cần thống nhất giữa cách chuẩn hóa ở UI, repository, cache và API.

### 9.3. Làm gì khi người dùng gõ mà mạng yếu?

Thay vì tạo request cho mọi ký tự, ứng dụng có thể:

- Hiển thị kết quả cục bộ từ **Room** ngay nếu phù hợp.
- Sau khoảng debounce, gửi truy vấn cập nhật từ server khi có mạng.
- Gắn kết quả với từ khóa thực tế đã truy vấn; không áp dụng response cũ vào truy vấn mới.
- Hiển thị loading/error rõ ràng, không để kết quả rỗng bị hiểu nhầm là API không có dữ liệu khi thật ra đang offline.

**Debounce(300 ms)** là cấu hình khởi điểm cho bài học, không phải hằng số bắt buộc. Với tìm kiếm tốn tài nguyên, có thể cần đợi lâu hơn hoặc chỉ tìm khi bấm nút; đo độ trễ cảm nhận và tải server trước khi chọn.

## 10. Room và cache: tránh GET lặp sau khi request đã hoàn tất

Single-flight kết thúc khi request không còn chạy. Nếu người dùng mở lại ghi chú #42 sau vài giây, tải mới có thể vẫn hợp lệ, nhưng không phải lúc nào cũng cần.

Với ứng dụng **offline-first**, lựa chọn thường được khuyến nghị là:

~~~text
Room (nguồn dữ liệu cục bộ)
       │
       ├── Flow<NoteEntity> → ViewModel StateFlow → Compose
       │
       └── Khi cần refresh:
               │
               ▼
           Cache freshness check
               │
               ├── Còn mới → không gọi mạng
               │
               └── Cần refresh
                       │
                       ▼
                  Single-flight
                       │
                       ▼
                   Semaphore
                       │
                       ▼
                     Retrofit
                       │
                       ▼
                  Ghi lại Room
                       │
                       ▼
                 Flow tự phát state mới
~~~

**Lợi ích:** nhiều thành phần UI có thể quan sát cùng một bảng Room mà không cần mỗi thành phần tự làm một HTTP GET. UI vẫn hiển thị nội dung offline có sẵn trong khi một công việc refresh nền lấy dữ liệu mới.

### 10.1. Cache có ba câu hỏi

1. **Tài nguyên nào?** Key gồm account, ID, locale, bộ lọc và các yếu tố làm khác response.
2. **Dữ liệu có còn được phép sử dụng?** Kiểm tra quyền và phiên hiện tại; không dùng cache của tài khoản cũ.
3. **Dữ liệu còn mới tới mức nào?** Định nghĩa TTL, bản sửa gần nhất, ETag hoặc tín hiệu invalidation.

Một bản ghi cache trong Room có thể lưu:

~~~kotlin
data class CachedNote(
    val accountId: String,
    val noteId: Long,
    val title: String,
    val body: String,
    val fetchedAtMillis: Long,
    val serverVersion: String?
)
~~~

Đoạn này chỉ là **mô hình dữ liệu minh họa**, chưa phải Room Entity/DAO đầy đủ. Đối với ghi chú nhạy cảm, còn phải có chính sách bảo vệ dữ liệu tại chỗ và dọn theo tài khoản.

### 10.2. TTL và ETag có vai trò khác nhau

- **TTL:** client quyết định dữ liệu có đủ mới để không gọi server hay không trong một khoảng thời gian.
- **ETag/If-None-Match:** client hỏi server một cách có điều kiện; nếu tài nguyên chưa thay đổi, server có thể trả **304 Not Modified**, giúp không tải lại toàn body.

**304 vẫn là một lượt request mạng**, nên ETag thường giảm băng thông hơn là triệt tiêu hoàn toàn số request. Một HTTP cache được cấu hình đúng có thể tự xử lý nhiều cơ chế theo header hợp lệ; đừng tự viết cache key/TTL chồng chéo nếu không có lý do rõ ràng.

### 10.3. Tách lỗi offline khỏi trạng thái “không có dữ liệu”

Khi refresh thất bại:

- Nếu Room có bản cache còn được phép sử dụng, có thể giữ nội dung và hiện dòng **“Đang xem bản lưu trên thiết bị”**.
- Nếu chưa có cache, hiển thị **chưa tải được do kết nối**, không tự kết luận ghi chú không tồn tại.
- Nếu người dùng chủ động **kéo để làm mới**, thông báo về lỗi refresh không nên xóa mất danh sách đang có.

Quy tắc này phù hợp hơn việc mỗi màn hình gọi một GET độc lập rồi thay danh sách bằng trạng thái rỗng khi timeout.

## 11. Retrofit và OkHttp: giới hạn ở tầng HTTP có gì khác?

Trong một ứng dụng Android, Retrofit thường là lớp ánh xạ endpoint thành hàm Kotlin, còn OkHttp xử lý kết nối và request HTTP bên dưới.

Ví dụ Retrofit:

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Path

data class NoteDto(
    val id: Long,
    val title: String
)

interface NotesApi {
    @GET("v1/notes/{id}")
    suspend fun getNote(
        @Path("id") id: Long
    ): NoteDto
}
~~~

Đây là một ví dụ **riêng** cho ứng dụng thật, có cùng ý nghĩa với interface **NoteApi** của demo nhưng không được đặt trùng tên **NoteDto** trong cùng file nếu bạn đã giữ toàn bộ mã demo. Cần cấu hình Retrofit base URL, JSON converter, quyền INTERNET và HTTPS phù hợp.

### 11.1. Dispatcher của OkHttp

OkHttp có **Dispatcher** với giới hạn lời gọi **bất đồng bộ** đang chạy và giới hạn theo host:

~~~kotlin
import okhttp3.Dispatcher
import okhttp3.OkHttpClient

val dispatcher = Dispatcher().apply {
    maxRequests = 16
    maxRequestsPerHost = 4
}

val client = OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .build()
~~~

Trong ứng dụng dùng cùng **OkHttpClient**, các lời gọi HTTP được enqueue bất đồng bộ được Dispatcher điều phối theo các giới hạn này. Với Retrofit suspend sử dụng OkHttp async call, đây có thể là một tầng bảo vệ hữu ích.

**Nhưng cần phân biệt:**

- **Dispatcher** điều phối HTTP call ở tầng OkHttp; nó không biết hai request cùng noteId có thể dùng chung kết quả.
- **Semaphore** tại repository/coordinator có thể đặt ngân sách logic riêng cho một API hoặc nhóm công việc, trước khi đi vào OkHttp.
- Nếu ứng dụng tạo nhiều **OkHttpClient/Dispatcher** độc lập, giới hạn của một client không phải giới hạn toàn cục cho mọi client.
- Giới hạn của Dispatcher chủ yếu liên quan tới **asynchronous calls**; không được suy luận nó điều khiển toàn bộ công việc mạng tùy ý hoặc những lời gọi đồng bộ thực hiện qua cơ chế khác.
- HTTP/2 có thể chia sẻ kết nối; số request đang chạy không đồng nhất với số kết nối TCP.

**Không mặc định gộp hai cơ chế thành một.** Nếu bạn đặt Semaphore(2) quanh toàn bộ API mà Dispatcher đã cho tối đa 4, giới hạn hiệu dụng cho vùng đó vẫn là 2. Điều này có thể hợp lý để bảo vệ API đắt tiền, nhưng nếu chỉ làm theo thói quen sẽ tăng thời gian chờ không cần thiết.

### 11.2. Đặt giới hạn ở đâu?

| Nhu cầu | Vị trí phù hợp để cân nhắc |
| --- | --- |
| Ngăn toàn ứng dụng mở quá nhiều HTTP call cùng client | **OkHttp Dispatcher** chia sẻ. |
| Giới hạn riêng các yêu cầu tải ảnh/chi tiết ghi chú tốn kém | **Coroutine Semaphore** trong repository/coordinator chia sẻ. |
| Tránh GET cùng noteId đang chạy bị gửi hai lần | **Single-flight** theo request key. |
| Tránh tải tài nguyên đã có và còn mới | **Room/HTTP cache**, ETag/TTL. |
| Giảm spam API từ nhập tìm kiếm | **Flow debounce + distinctUntilChanged + cancellation**. |
| Giới hạn số request mỗi giây theo hợp đồng server | **Rate limiter** hoặc chính sách quota/backoff, không chỉ Semaphore. |

### 11.3. Cache HTTP của OkHttp

OkHttp có cơ chế HTTP cache khi bạn cấu hình cache và server gửi directive cho phép. Ví dụ cấu hình tổng quát:

~~~kotlin
import okhttp3.Cache
import okhttp3.OkHttpClient
import java.io.File

fun newCachedClient(cacheDir: File): OkHttpClient {
    val httpCache = Cache(
        directory = File(cacheDir, "notes_http_cache"),
        maxSize = 20L * 1024L * 1024L
    )
    return OkHttpClient.Builder()
        .cache(httpCache)
        .build()
}
~~~

Đây là đoạn cấu hình minh họa, **không phải lời khuyên cache mọi API**. Việc một response thực sự được cache còn phụ thuộc **Cache-Control**, request headers, trạng thái response và quy tắc HTTP. Với ghi chú riêng tư có Authorization, cần thiết kế chính sách **private/no-store, phân tách người dùng, logout và xóa cache** cẩn thận; không tự bật cache chung cho mọi dữ liệu nhạy cảm.

**Room không phải cache HTTP**: Room lưu mô hình dữ liệu nghiệp vụ và có thể quan sát bằng Flow; HTTP cache lưu representation và tuân theo quy tắc HTTP. Hai tầng có thể bổ trợ nhau nhưng không nên cùng duy trì những quy tắc freshness mâu thuẫn.

## 12. WorkManager và những request mạng chạy nền

Người dùng có thể rời màn hình khi một công việc đồng bộ còn cần xử lý. Với công việc bền vững có thể trì hoãn, **WorkManager** thường phù hợp hơn việc giữ coroutine sống vô hạn theo Activity.

Ví dụ đồng bộ danh sách ghi chú khi có mạng:

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueNotesRefresh(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<RefreshNotesWorker>()
        .setConstraints(constraints)
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "refresh-notes",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

Đoạn này giả định có **RefreshNotesWorker : CoroutineWorker** được cấu hình qua dependency injection/WorkerFactory hoặc cơ chế xây dựng worker thích hợp. **ExistingWorkPolicy.KEEP** tránh enqueue thêm một unique work cùng tên khi công việc cũ vẫn có trạng thái mà chính sách KEEP sẽ giữ lại.

**Giới hạn của unique work:**

- Nó giảm việc **lên lịch trùng công việc local**, không bảo đảm server chưa nhận request trước đó.
- Nó không cản **Compose** hoặc một repository khác tạo GET cùng endpoint bên ngoài Worker.
- Nếu app có nhiều tài khoản, tên work cần bao gồm phạm vi phù hợp hoặc có chiến lược hủy/cô lập theo phiên.
- Một work hoàn tất có thể được enqueue lại theo chính sách; không coi tên unique là cache vĩnh viễn.
- Worker có thể chạy lại theo chính sách retry và điều kiện hệ thống, vì vậy cần code chịu được việc thực hiện lại.

### 12.1. Dùng chung nguồn dữ liệu nhưng tránh chia sẻ lifecycle sai

~~~text
UI cần dữ liệu ngay ─────┐
                        ├── Repository/Room
WorkManager đồng bộ ─────┤        │
                        │        ├── Flow → ViewModel → Compose
                        └───────►└── API qua coordinator phù hợp
~~~

Với refresh GET, có thể dùng một API coordinator chia sẻ trong **application/repository scope** nếu cả UI và Worker thật sự cần dùng chung logic; phải thiết kế cẩn thận việc hủy, login/logout và vòng đời process. Tuy nhiên **ViewModel.viewModelScope không phù hợp làm owner cho Worker**: Worker có thể tiếp tục sau khi màn hình và ViewModel đã bị hủy.

Một cấu trúc thường dễ quản lý hơn là:

- **Room** làm nguồn dữ liệu cho UI và Worker.
- **Repository** quyết định freshness, cache và quy tắc gọi API.
- **Worker** dùng repository để lấy/lưu dữ liệu mà không gọi trực tiếp một composable hay giữ ViewModel.
- Các lệnh ghi có mã lệnh/idempotency riêng được quản lý bền vững; không áp dụng single-flight GET như bảo đảm chống thực hiện trùng POST.

### 12.2. GET trùng và POST trùng không giống nhau

| Trường hợp | Giải pháp chính |
| --- | --- |
| Hai vùng UI cùng GET ghi chú 42 | Single-flight và cache nếu kết quả có thể chia sẻ. |
| Người dùng mở lại danh sách đã có Room cache | Đọc cache, refresh theo TTL/version. |
| WorkManager retry POST tạo ghi chú sau timeout | Giữ **commandId/Idempotency-Key** đã lưu bền vững và cần dedup phía server. |
| Hai lần người dùng chủ động tạo hai ghi chú giống hệt | Hai **ý định nghiệp vụ khác nhau**, không gộp nhầm chỉ vì payload giống nhau. |
| Hai tác vụ cập nhật ghi chú đến ngược thứ tự | Cần version/ETag/If-Match hoặc chính sách xung đột, không chỉ single-flight. |

Nếu lấy **payload hash** để gộp mọi POST, hai yêu cầu hợp lệ có cùng nội dung có thể bị từ chối nhầm. Bài học này tập trung **giảm tải GET và request dữ liệu trùng**, không thay thế hợp đồng idempotency phía server cho các lệnh thay đổi trạng thái.

## 13. Concurrency limit khác rate limit và backpressure

Ba kỹ thuật nghe tương tự nhưng xử lý những giới hạn khác nhau:

### 13.1. Concurrency limit

Giới hạn số thao tác **đang thực hiện đồng thời**:

~~~text
Semaphore(3):
  Request A ──────┐
  Request B ────┐ │  Tối đa 3 công việc bên trong vùng bảo vệ
  Request C ──┐ │ │
  Request D   └─┴─┴── chờ permit
~~~

Đơn vị là **số request đang chạy**, không phải request/giây.

### 13.2. Rate limit

Giới hạn số yêu cầu trong **một khoảng thời gian**, ví dụ server chỉ cho phép 60 request/phút cho một API key. Với request chạy rất nhanh, Semaphore(3) vẫn có thể tạo hơn 60 request/phút.

Nếu server trả **HTTP 429 Too Many Requests**, client nên đọc chính sách API, tôn trọng **Retry-After** khi có, thực hiện backoff thích hợp và không tự động tạo hàng loạt retry cùng lúc.

### 13.3. Backpressure và giới hạn hàng đợi

Semaphore có thể khiến nhiều coroutine **đợi** nhưng không giới hạn số coroutine **đã được khởi tạo**. Nếu một danh sách 100.000 ghi chú lập tức tạo 100.000 task để xin 3 permit, bộ nhớ, độ ưu tiên và khả năng hủy sẽ trở thành vấn đề.

Các lựa chọn tùy bài toán:

- **Paging 3**: chỉ tải phần dữ liệu cần thiết khi người dùng cuộn danh sách.
- **Batch endpoint**: yêu cầu nhiều ID trong một request nếu server hỗ trợ, thay vì tạo N+1 GET.
- **Flow buffer/conflate/mapLatest**: xử lý dữ liệu cập nhật nhanh theo chính sách giữ/hủy kết quả cũ, khi bản chất cho phép.
- **Channel có capacity**, hàng đợi công việc có kích thước giới hạn hoặc worker pool: kiểm soát số tác vụ chờ và chính sách khi đầy.
- **Ưu tiên dữ liệu đang nhìn thấy**: không để prefetch hàng trăm mục làm chậm việc người dùng chủ động mở một ghi chú.

**Đừng dùng conflate cho dữ liệu bắt buộc phải xử lý từng sự kiện** như lệnh thanh toán hoặc thay đổi nghiệp vụ. Conflate cho phép bỏ giá trị trung gian; chỉ phù hợp nơi điều cần nhất là trạng thái mới nhất.

### 13.4. Vấn đề N+1 request

Giả sử API danh sách trả 100 ID, rồi UI gửi thêm 100 GET chỉ để biết tiêu đề từng ghi chú. Dù Semaphore(3) tránh 100 request cùng hoạt động, ứng dụng vẫn thực hiện **100 request**.

Tốt hơn có thể là đổi hợp đồng API:

~~~text
GET /notes?fields=id,title,updatedAt&page=1
    → trả các trường đủ để hiển thị danh sách

GET /notes/42
    → chỉ khi người dùng mở chi tiết cần body đầy đủ
~~~

Hoặc cung cấp endpoint batch nếu domain phù hợp. **Giảm tổng số round-trip** có thể quan trọng hơn chỉ giảm concurrency. Đây là quyết định thiết kế dữ liệu/API, không thể giải quyết hoàn toàn trong tầng coroutine.

## 14. Hủy request, lỗi mạng và chính sách retry

### 14.1. Hủy đúng theo vòng đời

Với Retrofit suspend và coroutine hợp tác hủy, khi ViewModel bị clear, **viewModelScope** bị hủy và lời gọi có thể được hủy. Trong demo, coordinator cũng được sở hữu bởi scope đó, vì thế không giữ công việc vô hạn sau khi màn hình kết thúc.

Một caller đang **await** Deferred có thể bị hủy mà công việc dùng chung vẫn chạy nếu **ownerScope** còn sống. Điều này bảo vệ caller khác, nhưng cũng có thể tạo **download không còn ai cần**. Phải chọn rõ chính sách:

| Phạm vi | Chính sách thường hợp lý |
| --- | --- |
| Tải chi tiết chỉ dành cho một màn hình | Scope theo ViewModel màn hình; hủy khi màn hình không còn cần. |
| Cùng dữ liệu được nhiều màn hình dùng chung | Repository scope có lifetime rõ, có thể cân nhắc đếm consumer và TTL. |
| Đồng bộ ghi chú phải tiếp tục dù UI đóng | WorkManager/đường đi bền vững, không phụ thuộc ViewModel scope. |

**Không lưu CoroutineScope vô hạn vào singleton chỉ để tránh request bị hủy** nếu không có chính sách account, cancellation và cleanup.

### 14.2. Khi một request thất bại, các caller dùng chung nhận gì?

Với single-flight:

~~~text
A cần GET #42 ──┐
B cần GET #42 ──┴── Shared Deferred X
                            │
                            ├── Thành công → A và B nhận cùng NoteDto
                            └── Lỗi IOException → A và B cùng nhận lỗi
~~~

Mỗi caller có thể quyết định cách trình bày lỗi, nhưng **không nên để cả hai đồng thời khởi tạo retry riêng ngay lập tức** rồi lại tạo thành một đợt request trùng mới. Chính sách retry nên được đặt ở tầng dùng chung hoặc được điều phối rõ ràng, có giới hạn số lần và điều kiện dừng.

Một lỗi cần được phân loại:

- **IOException/timeout** có thể do mạng, DNS hoặc kết nối, nhưng không phải mọi IOException đều nên retry vô hạn.
- **401/403** thường yêu cầu xử lý phiên/đăng nhập/quyền; đừng retry vô hạn với credential sai.
- **404** có thể là tài nguyên không tồn tại hoặc không được công bố; theo hợp đồng API và chính sách bảo mật.
- **429/503** thường cho biết cần giảm tải/chờ, có thể dùng backoff và **Retry-After**.
- **5xx** cần chính sách retry giới hạn và cân nhắc khả năng server quá tải.

### 14.3. Tránh “retry storm”

Nếu 100 request cùng nhận 503 và tất cả đều retry sau đúng **1 giây**, đợt retry lại tạo 100 request cùng lúc. Có thể áp dụng:

~~~text
Lần 1: thất bại
Lần 2: chờ backoff + jitter
Lần 3: chờ backoff lớn hơn + jitter
Hết ngân sách: trả lỗi có thể thử lại
~~~

**Jitter** là khoảng ngẫu nhiên nhỏ bổ sung vào thời gian chờ, tránh mọi thiết bị retry cùng một thời điểm. Cần tôn trọng Retry-After theo hợp đồng và giới hạn tổng thời gian hoặc số lượt; không dùng một vòng lặp vô hạn.

Ngay cả khi retry được điều phối tốt, **Semaphore** vẫn hữu ích để giới hạn số lượt API đang diễn ra tại một thời điểm. Nhưng retry của thao tác **ghi** phải còn đáp ứng điều kiện **idempotency**, không đơn thuần copy logic của GET.

### 14.4. Refresh token cũng có thể bị gọi trùng

Nếu 10 request nhận **401** cùng lúc, cả 10 tự làm refresh token có thể gây lỗi phiên hoặc tải thừa. Một chiến lược là cho tầng xác thực phối hợp **một lượt refresh đang chạy** rồi để các request khác chờ kết quả.

Tuy nhiên, khóa ở đây phải gắn với **phiên tài khoản**, đảm bảo không lộ token, xử lý token bị thu hồi và tránh vòng lặp 401 → refresh → 401 vô hạn. Không dùng cùng một khóa single-flight toàn cục để ghép token refresh của những tài khoản khác nhau.

## 15. Kiểm thử giới hạn request và tránh tải trùng

Không thể kết luận single-flight hoạt động chỉ vì màn hình hiển thị đúng 8 ghi chú. Cần đo **số request API thật** và **số request đang hoạt động đồng thời**.

### 15.1. Bộ ca kiểm thử tối thiểu

| Ca | Đầu vào / điều kiện | Kết quả cần kiểm chứng |
| --- | --- | --- |
| 01 | 12 nhu cầu, 8 ID, bắt đầu gần như đồng thời | Có thể gom các lời gọi trùng đang chạy; trong điều kiện demo, khoảng 8 API calls. |
| 02 | 10 ID khác nhau cùng lúc, Semaphore(3) | Đỉnh các lệnh API trong vùng bảo vệ **không vượt 3**. |
| 03 | 20 caller cùng hỏi ID 42 trong khi request chưa xong | Một request API cho ID 42; các caller nhận kết quả tương ứng. |
| 04 | Hai caller cùng ID nhưng **khác tài khoản** | Không chia sẻ kết quả riêng tư giữa hai tài khoản. |
| 05 | Hai request cùng endpoint nhưng **khác page/filter** | Không gộp nhầm; hai key có ý nghĩa khác nhau. |
| 06 | Caller A hủy await, caller B vẫn chờ cùng Deferred | B nhận kết quả nếu scope sở hữu còn hoạt động; kiểm tra chính sách cancel. |
| 07 | Tất cả caller hủy nhưng ownerScope còn sống | Kiểm tra request có tiếp tục chạy theo thiết kế hay không; không giả định tự hủy. |
| 08 | API GET gặp IOException | Permit được trả; các request khác không bị kẹt vĩnh viễn. |
| 09 | API GET trả lỗi 429/503 | Có giới hạn retry, backoff, không sinh bão retry. |
| 10 | Request ID 42 đã hoàn tất rồi caller mới đến | Có thể tạo GET mới nếu không có cache hợp lệ; đây không phải lỗi single-flight. |
| 11 | Room có cache còn mới | UI đọc cache, không tạo network refresh không cần thiết. |
| 12 | Room có cache cũ, nhiều màn hình cùng refresh | Chỉ một refresh có ý nghĩa theo chính sách; UI vẫn thấy dữ liệu đã lưu khi phù hợp. |
| 13 | Người dùng gõ nhanh “android” | Debounce/distinctUntilChanged giảm các truy vấn trung gian; kết quả cũ không ghi đè kết quả mới. |
| 14 | Người dùng xoay thiết bị khi đang tải | Không tạo request mới chỉ vì composition tái tạo nếu ViewModel/repository còn quản lý cùng công việc. |
| 15 | Người dùng chuyển tài khoản khi request cũ chưa xong | Không áp dụng dữ liệu của A vào UI/cache của B. |
| 16 | WorkManager retry hoặc chạy lại sau process restart | Không tạo lệnh ghi trùng tại server; lệnh POST dùng commandId đã lưu nếu contract yêu cầu. |
| 17 | Danh sách rất dài, hàng chục nghìn ID | Không khởi tạo vô hạn caller/coroutine; Paging/batch/backpressure được sử dụng. |
| 18 | Hai collector quan sát cùng một cold Flow có gọi HTTP | Xác minh có/không có hai request; sử dụng sharing/Room nếu việc tải lặp là không cần thiết. |

### 15.2. Unit test với coroutine test và FakeNoteApi

Các lớp **FakeNoteApi**, **NoteRequestCoordinator**, **NoteDto** đã được định nghĩa trong ví dụ mục 6. Với dependency **kotlinx-coroutines-test**, có thể viết một kiểm thử về hành vi:

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.test.runTest

class NoteCoordinatorTest {
    @Test
    fun duplicateCallsShareTheSameInFlightRequest() = runTest {
        val api = FakeNoteApi()
        val gateway = NoteRequestCoordinator(
            api = api,
            ownerScope = backgroundScope,
            parallelism = 3
        )
        val ids = listOf(
            1L, 2L, 2L, 3L, 4L, 4L,
            5L, 6L, 7L, 8L, 7L, 8L
        )

        val results = coroutineScope {
            ids.map { id ->
                async { gateway.getNote(id) }
            }.awaitAll()
        }

        assertEquals(12, results.size)
        assertEquals(8, results.distinctBy { it.id }.size)
        assertEquals(8, api.requestCount)
        assertTrue(api.maxConcurrent <= 3)
    }
}
~~~

**Giới hạn kiểm thử:** đoạn này phụ thuộc phiên bản **kotlinx-coroutines-test** tương thích và cách scheduler chạy child coroutine. Với **runTest** và FakeNoteApi dùng **delay**, scheduler ảo giúp test nhanh, không cần chờ thời gian mạng thật. Assertion **requestCount = 8** dựa trên giả định các caller trùng cùng bắt đầu trước khi request ID tương ứng hoàn tất; khi viết hệ thống scheduling khác, cần chủ động tạo barrier hoặc điều khiển scheduler để test đúng tình huống overlap.

**Không dùng test này để khẳng định tăng hiệu năng production.** Nó kiểm tra logic đồng thời và chia sẻ nhiệm vụ, không kiểm tra DNS, TLS, HTTP cache, server rate limits hoặc băng thông thật.

### 15.3. Test có hai request đồng thời cùng key

Một phép kiểm chứng single-flight rõ ràng hơn là giữ API giả **chưa hoàn thành** cho tới khi cả hai caller đều có cơ hội đăng ký:

~~~text
1. Caller A gọi getNote(42).
2. Fake API giữ request #42 ở trạng thái chờ.
3. Caller B gọi getNote(42).
4. Kiểm tra fake API chỉ bắt đầu đúng một request #42.
5. Giải phóng fake API, trả NoteDto(42, ...).
6. Cả A và B nhận cùng kết quả thành công.
7. Gọi getNote(42) sau khi request đầu kết thúc;
   kiểm tra chính sách tải mới hoặc cache (nếu có).
~~~

Có thể sử dụng **CompletableDeferred**, **Channel** hoặc barrier trong test để điều khiển chính xác thời điểm. Test này quan trọng vì nếu API giả hoàn tất quá nhanh, hai caller có thể đến **không chồng lấn** và single-flight không có lý do để chia sẻ.

### 15.4. Kiểm tra server thật bằng MockWebServer hoặc API staging

Với Retrofit/OkHttp, có thể dùng **MockWebServer** để trả dữ liệu và quan sát các HTTP request được gửi. Các yếu tố cần kiểm tra:

- Số lượt HTTP đến server giả **cho từng request key**, không chỉ số lần gọi hàm ViewModel.
- Thời điểm request bắt đầu/kết thúc và số request đồng thời.
- Header xác thực, query, account scope và cache control có đúng hay không.
- Hành vi khi phản hồi bị trễ, 429/503 hoặc mất kết nối.
- Số lượt API sau khi **recomposition**, xoay màn hình, nhấn Home/quay lại hoặc khi dữ liệu Room thay đổi.

Đối với máy chủ thật hoặc môi trường staging, nên so sánh **client metrics** với access logs/server metrics khi được phép. OkHttp EventListener giúp quan sát một số sự kiện trong vòng đời call; nhưng số sự kiện call, số lượt exchange do retry/redirect và số lần backend thực sự xử lý có thể khác nhau. **Không lấy mỗi con số log từ một tầng làm chân lý cho mọi tầng.**

### 15.5. Đo trải nghiệm, không chỉ đo ít request

Trên thiết bị/emulator có mạng thật, ghi:

| Chỉ số | Tại sao cần? |
| --- | --- |
| Số request thực / số logical demands | Xác định mức tải lặp. |
| Peak active requests | Xác định giới hạn concurrency hoạt động. |
| P50/P95 thời gian hoàn tất tải | Xem giới hạn có làm các yêu cầu quan trọng chậm hơn không. |
| Thời gian chờ permit | Phát hiện hàng đợi nghẽn hoặc ưu tiên sai. |
| 429, 503, timeout, retry count | Đánh giá tác động tới server và mạng. |
| Băng thông tải xuống, số byte bỏ qua từ cache | Xác định tiết kiệm dữ liệu thực tế. |
| Khung hình chậm khi danh sách tải | Tránh làm UI jank do xử lý/cập nhật state quá nhiều. |
| Khả năng xem ghi chú offline | Xác định cache và Room phục vụ đúng nhu cầu. |

Giảm **12 xuống 8 request** trong bài demo là một kết quả tính toán từ dữ liệu; trong production cần đo bằng thiết bị, server và dữ liệu thực tế. Một giới hạn quá chặt có thể giảm tải server nhưng làm thời gian chờ lâu hơn. Cần cân bằng mục tiêu.

## 16. Những lỗi thường gặp

### Lỗi A — Tạo Semaphore trong từng lời gọi

~~~kotlin
suspend fun getNoteWrong(id: Long): NoteDto {
    val semaphore = Semaphore(3)
    return semaphore.withPermit { api.getNote(id) }
}
~~~

Mỗi request có Semaphore riêng và gần như luôn lấy permit ngay. Không có giới hạn tổng giữa nhiều lời gọi.

**Cách sửa:** giữ **một Semaphore được chia sẻ** trong repository/coordinator có scope phù hợp.

### Lỗi B — Giới hạn đồng thời rồi nghĩ đã chống trùng

Hai GET #42 vẫn đi qua Semaphore(3) lần lượt. Nếu không có single-flight/cache, cùng dữ liệu có thể tải hai lần.

**Cách sửa:** tách **giới hạn active calls** với **gộp request cùng key**.

### Lỗi C — Tạo request trong thân composable

Recomposition có thể thực hiện lại thân hàm, kích hoạt API mỗi lần state đổi.

**Cách sửa:** ViewModel điều phối theo sự kiện/ID; Compose đọc StateFlow, repository quyết định freshness.

### Lỗi D — Dùng khóa quá đơn giản

Key chỉ chứa noteId, bỏ qua tài khoản, filter và locale, khiến kết quả của một người/ngữ cảnh bị dùng cho người khác/ngữ cảnh khác.

**Cách sửa:** key phải mô tả đầy đủ những thuộc tính làm thay đổi quyền và kết quả.

### Lỗi E — Giữ kết quả lỗi trong inFlight vĩnh viễn

Map lưu một Deferred đã thất bại rồi dùng lại nó mãi mãi; mọi lần thử lại đều nhận lỗi cũ, không tạo request mới.

**Cách sửa:** single-flight chỉ giữ **công việc đang chạy**, dọn map khi hoàn tất hoặc có chính sách cache lỗi ngắn hạn thật rõ ràng.

### Lỗi F — Hủy request chung khi một caller rời màn hình

Nếu Deferred thuộc scope của caller A, việc A hủy có thể khiến caller B không lấy được dữ liệu.

**Cách sửa:** có scope sở hữu công việc dùng chung và chính sách hủy khi không còn consumer.

### Lỗi G — Nuốt CancellationException

~~~kotlin
try {
    api.getNote(id)
} catch (error: Exception) {
    // Bỏ qua tất cả, kể cả cancellation?
}
~~~

Nếu biến cancellation thành lỗi bình thường hoặc nuốt hoàn toàn, coroutine có thể không dừng theo ý định của owner. **Cách sửa:** truyền lại **CancellationException**, chỉ xử lý các lỗi có thể phục hồi phù hợp.

### Lỗi H — Dùng Semaphore làm rate limiter

Semaphore(3) không bảo đảm 3 request/giây. **Cách sửa:** thêm bộ giới hạn tần suất/quota và xử lý 429/Retry-After theo hợp đồng API.

### Lỗi I — Để hàng đợi tăng vô hạn

10.000 task xin 3 permit vẫn tốn RAM và tài nguyên lập lịch. **Cách sửa:** dùng Paging, batch request, giới hạn hàng đợi và chính sách ưu tiên.

### Lỗi J — Tăng retry khi thấy server chậm

Server đang quá tải, client lại đồng loạt retry lập tức, khiến vấn đề nặng thêm.

**Cách sửa:** backoff có jitter, ngân sách retry và tôn trọng Retry-After.

### Lỗi K — Đồng nhất single-flight GET với idempotency POST

Ứng dụng nghĩ hai lệnh tạo ghi chú cùng payload là một ý định, hoặc tin WorkManager unique work đủ để server không tạo trùng sau timeout.

**Cách sửa:** với thao tác ghi, dùng commandId và idempotency hợp đồng phía server; với GET, dùng khóa chia sẻ/cache nếu dữ liệu và quyền tương đương.

### Lỗi L — Dùng cache của tài khoản cũ sau logout

Cache/Deferred của tài khoản A có thể chứa nội dung riêng tư nhưng app đã chuyển sang B.

**Cách sửa:** tách cache và in-flight map theo tài khoản, hủy/loại kết quả cũ và kiểm tra phiên trước khi áp dụng lên UI.

### Lỗi M — Giới hạn quá thấp nhưng không đo latency

Một Semaphore(1) có thể làm mọi request xếp hàng, khiến màn hình mất nhiều giây để tải.

**Cách sửa:** đánh giá peak concurrency cùng P95 latency, queue wait và lỗi API; chọn cấu hình dựa trên số đo.

## 17. Bài tập thực hành

### Bài 1 — Tính số request có thể gộp

Ứng dụng có 12 nhu cầu tải chi tiết với ID:

~~~text
1, 2, 2, 3, 4, 4, 5, 6, 7, 8, 7, 8
~~~

Giả sử tất cả yêu cầu trùng đến khi nhiệm vụ của ID đó vẫn chạy, cùng tài khoản, cùng endpoint và cùng representation:

1. Có bao nhiêu nhu cầu tải?
2. Có bao nhiêu ID khác nhau?
3. Với single-flight, có bao nhiêu lượt API thật tối thiểu?
4. Với Semaphore(3), có tối đa bao nhiêu lượt API đang hoạt động?
5. Nếu sau khi tất cả hoàn thành, người dùng mở lại ID 2 mà không có cache, điều gì xảy ra?

### Bài 2 — Sửa lỗi Semaphore

Đoạn code nào thực sự giới hạn nhiều request chung một coordinator?

~~~kotlin
// A: tạo riêng trong mỗi lần gọi.
suspend fun loadA(id: Long): NoteDto {
    val permits = Semaphore(2)
    return permits.withPermit { api.getNote(id) }
}

// B: tạo một lần ở repository.
class Gateway(private val api: NoteApi) {
    private val permits = Semaphore(2)

    suspend fun loadB(id: Long): NoteDto =
        permits.withPermit { api.getNote(id) }
}
~~~

Giải thích vì sao cả hai cách vẫn cần single-flight hoặc cache để tránh tải cùng ID hai lần.

### Bài 3 — Xác định request key

Hai người dùng A và B cùng có ghi chú ID 42. Người A yêu cầu bản tiếng Việt, người B yêu cầu bản tiếng Ả Rập. Hai request có thể dùng chung Deferred chỉ vì cùng noteId hay không?

Hãy đề xuất một **RequestKey** đủ rõ để tránh trộn dữ liệu, và nêu điều gì phải làm khi user A logout trong lúc request còn chạy.

### Bài 4 — Gõ tìm kiếm

Người dùng gõ từ khóa theo chuỗi:

~~~text
"a" → "an" → "and" → "andr" → "android"
~~~

Các ký tự được nhập gần nhau trong 100 ms, còn debounce được đặt 300 ms. Hãy dự đoán số lần tìm kiếm phát sinh **nếu không có giá trị nào khác xen vào và người dùng dừng nhập đủ lâu**. Thay đổi kết quả nếu người dùng dừng 500 ms sau “and” rồi mới gõ tiếp.

### Bài 5 — Tìm bug khi xoay màn hình

Màn hình Compose gọi API trong thân composable hoặc trong **LaunchedEffect(Unit)**; sau xoay người dùng thấy hai lượt GET. Nêu vì sao hai cách có rủi ro khác nhau và cách dùng ViewModel, repository, StateFlow/single-flight hoặc cache để xử lý.

### Bài 6 — Phân biệt giới hạn đồng thời và tần suất

API yêu cầu tối đa **60 request/phút**. Client chỉ có **Semaphore(3)**, mỗi request hoàn tất sau 10 ms.

Hãy giải thích vì sao client vẫn có thể vượt 60 request/phút và đề xuất bổ sung chính sách rate limiting/backoff.

### Bài 7 — Test hai caller cùng key

Viết test dùng fake API có thể giữ request chưa hoàn tất. Caller A và B cùng gọi **getNote(42)**. Xác minh chỉ một call đi tới FakeApi, cả hai caller nhận dữ liệu sau khi API hoàn tất; sau đó hủy riêng A và kiểm tra B còn nhận kết quả theo chính sách scope.

### Bài 8 — Offline-first và WorkManager

Một ghi chú đã có trong Room, nhưng sau 5 phút cần làm mới từ server. Cùng lúc, ViewModel của màn hình chi tiết và Worker đồng bộ đều cần dữ liệu. Hãy đề xuất:

- Nguồn dữ liệu hiển thị cho UI khi không có mạng.
- Nơi tính freshness và quyết định refresh.
- Scope hợp lý của coordinator nếu cần dùng chung giữa UI và Worker.
- Cách xử lý tài khoản, lỗi mạng, WorkManager retry và một lệnh POST tạo ghi chú.

### Bài 9 — Tối ưu danh sách 1000 ghi chú

Một endpoint danh sách trả 1000 ID; UI tạo 1000 GET chỉ để lấy tiêu đề, rồi thêm Semaphore(3) để “tối ưu”. Tại sao tổng số request vẫn quá lớn? Đề xuất sửa hợp đồng API hoặc dùng Paging 3/batch endpoint trước khi cân nhắc con số permits.

### Bài 10 — Đọc kết quả profiling

Cho hai cấu hình thử nghiệm độc lập trên **cùng thiết bị và dữ liệu**:

| Chỉ số | A: không giới hạn coordinator | B: single-flight + Semaphore(3) |
| --- | ---: | ---: |
| Logical demands | 12 | 12 |
| Actual API calls | 12 | 8 |
| Peak active calls | 12 | 3 |
| P95 latency | 350 ms | 510 ms |
| HTTP 429 | 4 | 0 |

Hãy đánh giá ưu/nhược của B. Có thể kết luận B luôn nhanh hơn không? Nếu sản phẩm ưu tiên mở ghi chú đang được chọn, cần đo hoặc thay đổi gì thêm?

### Gợi ý tự đối chiếu

- **Bài 1:** 12 nhu cầu, 8 ID, tối thiểu 8 API calls khi các request trùng overlap; tối đa 3 API calls đồng thời; sau khi hoàn tất mà không cache, ID 2 có thể tạo request mới.
- **Bài 2:** B mới giới hạn các call dùng cùng instance Gateway; A mỗi lượt có permit riêng nên không giới hạn chung. Cả hai vẫn có thể gọi cùng ID hai lần nếu không gộp/cache.
- **Bài 3:** không chia sẻ chỉ dựa trên ID; key cần account/tenant, ID, endpoint, locale và các tham số khác ảnh hưởng response. Khi logout cần hủy/cô lập request và cache thuộc A.
- **Bài 4:** nếu mọi lần gõ cách nhau 100 ms và sau cùng mới dừng, chỉ từ khóa cuối có thể được phát sau debounce (một search). Nếu dừng đủ 500 ms sau “and”, có thể có thêm một search cho “and” trước khi search “android”; số thực tế còn phụ thuộc nguồn phát và scheduling.
- **Bài 5:** lời gọi trong thân composable có thể tái chạy khi recomposition; LaunchedEffect(Unit) chạy khi vào composition mới, nên xoay vẫn có thể chạy lại. Đưa dữ liệu và quy tắc freshness vào ViewModel/repository, quan sát state theo lifecycle, gộp request đang chạy khi cần.
- **Bài 6:** request có thể hoàn tất rất nhanh và tạo nhiều lượt mỗi giây dù chỉ 3 đồng thời. Cần rate limiter theo thời gian/quota và xử lý Retry-After, không chỉ Semaphore.
- **Bài 7:** fake API có barrier để hai caller thật sự overlap, đếm số API calls và kết quả; hủy A không được làm mất kết quả của B khi shared work còn ownerScope hợp lệ.
- **Bài 8:** Room là nguồn UI, repository kiểm tra freshness và gọi mạng theo chính sách; Worker không dùng viewModelScope làm owner. GET có thể gộp nếu key/scope phù hợp, còn POST phải dùng idempotency với commandId bền vững.
- **Bài 9:** Semaphore(3) chỉ giảm số request đang chạy, không giảm tổng 1000 GET. Nên để endpoint danh sách trả trường cần thiết, hỗ trợ Paging 3, hoặc dùng batch GET theo ID.
- **Bài 10:** B giảm số API calls, peak concurrency và lỗi 429, nhưng P95 latency tăng từ 350 lên 510 ms. Không thể khẳng định B nhanh hơn cho mọi tác vụ; cần đo thời gian của request người dùng ưu tiên và cân nhắc hàng đợi riêng/ưu tiên, cache, tăng permits nếu server cho phép.

## 18. Checklist áp dụng trong dự án Android

- [ ] Xác định rõ **số request đồng thời mục tiêu**, phạm vi áp dụng và căn cứ đo.
- [ ] Không tạo một Semaphore mới trong từng request nếu muốn giới hạn toàn bộ coordinator.
- [ ] Dùng **withPermit** hoặc try/finally để tránh mất permit khi lỗi/hủy.
- [ ] Chỉ gộp những request có cùng ngữ nghĩa, account và quyền truy cập.
- [ ] Bảo vệ map **inFlight** bằng Mutex hoặc primitive nguyên tử thích hợp.
- [ ] Làm rõ ownerScope, chính sách hủy khi một/mọi caller dừng và cleanup.
- [ ] Phân biệt single-flight trong lúc chạy với cache sau khi tải xong.
- [ ] Không gọi mạng trong thân composable; dùng state và sự kiện rõ ràng.
- [ ] Với tìm kiếm, cân nhắc debounce/distinctUntilChanged/flatMapLatest theo hành vi mong muốn.
- [ ] Dùng **Room/Flow** làm nguồn dữ liệu ổn định và có chính sách freshness.
- [ ] Cấu hình OkHttp Dispatcher và HTTP cache phù hợp, không nhầm với Semaphore.
- [ ] Tách rate limiting/quota khỏi concurrency limit; có backoff cho 429/503.
- [ ] Giới hạn tổng số task chờ; dùng Paging/batch để tránh hàng đợi không giới hạn.
- [ ] WorkManager chỉ cho tác vụ nền bền vững; phân biệt unique work với chống trùng API server.
- [ ] Với lệnh POST/PUT/PATCH quan trọng, áp dụng idempotency/concurrency contract tương ứng.
- [ ] Khi logout/chuyển tài khoản, hủy hoặc cô lập request/cache/worker đúng chủ thể.
- [ ] Kiểm thử request trùng đồng thời, timeout, cancellation, xoay màn hình và offline.
- [ ] Đo số API calls **và** latency/queue wait/error rate trên thiết bị thật.

## 19. Ghi nhớ

**Giới hạn số request đồng thời** và **tránh tải lặp không cần thiết** là hai bước tối ưu khác nhau nhưng bổ trợ cho nhau. **Semaphore** giới hạn số lời gọi API đang chạy trong một phạm vi chia sẻ; **single-flight** cho các caller có cùng request key chờ chung một công việc đang chạy. Hai cơ chế không tự giải quyết **cache sau khi có kết quả**, **giới hạn request mỗi giây**, **hàng đợi quá lớn**, **thứ tự ưu tiên** hoặc **quyền truy cập dữ liệu**.

Trong ứng dụng Kotlin và Jetpack Compose, hãy giữ công việc mạng trong **ViewModel/repository** có vòng đời rõ ràng, để **Room/Flow** cung cấp dữ liệu cho UI và dùng **WorkManager** khi cần đồng bộ offline lâu dài. Tránh request do recomposition, dùng debounce cho tìm kiếm, chọn đúng key theo tài khoản/tham số, xử lý lỗi/cancellation và tôn trọng giới hạn của API. Với các thao tác ghi có thể retry, đừng dùng single-flight GET thay cho **commandId/idempotency** ở server.

Cuối cùng, **đo trước và sau**: số request, peak đồng thời, thời gian chờ, tỷ lệ lỗi 429/503, P95 latency và trải nghiệm khi mất mạng. Mục tiêu là giao diện nhanh, dữ liệu đúng, server không bị tải thừa và ứng dụng tiết kiệm tài nguyên trên thiết bị trước khi kiểm thử hiệu năng toàn diện và phát hành qua Google Play.
