# Bảo vệ thao tác cập nhật dùng chung khỏi tranh chấp

Trong ứng dụng Android xây dựng bằng **Kotlin và Jetpack Compose**, nhiều coroutine có thể chạy gần như đồng thời: người dùng nhấn thêm ghi chú, một tác vụ nền đồng bộ ghi chú, một luồng đọc dữ liệu từ Room phát kết quả mới và một thao tác cập nhật trạng thái trong `ViewModel`. Nếu các tác vụ cùng **đọc rồi sửa một vùng dữ liệu dùng chung** mà không có cơ chế phối hợp, kết quả cuối có thể không đúng dù từng câu lệnh trông hoàn toàn hợp lý.

Bài học thuộc chương **Coroutine** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Bạn sẽ thực hành nhận diện *race condition* (tranh chấp), hiểu lỗi **lost update** (mất cập nhật) và chọn cách bảo vệ phù hợp: `Mutex`, `MutableStateFlow.update`, biến nguyên tử, sở hữu dữ liệu theo một luồng hoặc **giao dịch Room**. Phần cuối liên hệ trực tiếp đến việc đồng bộ khi mất mạng bằng **WorkManager**, kiểm thử trên thiết bị và tránh ghi dữ liệu sai khi nhiều nguồn cùng tác động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao `counter++` hoặc `state.value = state.value.copy(...)` có thể gây mất cập nhật khi nhiều coroutine cùng thực hiện.
- Xác định **tài nguyên dùng chung**, **bất biến cần bảo vệ** (*invariant*) và phạm vi của một **critical section**.
- Dùng `Mutex.withLock` để bảo vệ một cụm thao tác đọc–sửa–ghi trong bộ nhớ.
- Dùng `MutableStateFlow.update` hoặc `AtomicInteger` cho phép cập nhật nguyên tử đơn giản.
- Phân biệt an toàn trong **một tiến trình** với tính nhất quán **trong cơ sở dữ liệu Room** và trên máy chủ đồng bộ.
- Nhận ra tác động của suspension, cancellation và side effect đối với đoạn mã được bảo vệ.
- Viết kiểm thử có nhiều coroutine để xác minh bất biến vẫn đúng.

## 2. Tranh chấp xảy ra như thế nào?

Giả sử màn hình ghi chú có bộ đếm số bản nháp đã tạo:

```kotlin
class DraftCounter {
    var count: Int = 0

    fun increment() {
        count = count + 1
    }
}
```

Một lệnh như `count = count + 1` thực chất gồm ba bước logic: **đọc giá trị hiện tại → cộng một → ghi lại giá trị mới**. Hai coroutine có thể xen kẽ như sau:

| Thời điểm | Coroutine A | Coroutine B | Giá trị `count` |
| --- | --- | --- | --- |
| Ban đầu | — | — | 0 |
| 1 | Đọc `count = 0` | — | 0 |
| 2 | — | Đọc `count = 0` | 0 |
| 3 | Tính và ghi `0 + 1` | — | 1 |
| 4 | — | Tính và ghi `0 + 1` | 1 |

Cả hai thao tác đều đã chạy nhưng kết quả cuối bằng **1** thay vì **2**: một cập nhật bị mất.

Đây là ví dụ của **race condition**: tính đúng đắn phụ thuộc vào thứ tự thực thi của nhiều công việc. Khi nhiều luồng truy cập biến thường mà không đồng bộ đúng, còn có thể phát sinh vấn đề về **tầm nhìn bộ nhớ** (*visibility*), không chỉ thứ tự thao tác.

### Minh họa lỗi trong coroutine

Đoạn Kotlin sau cố ý có lỗi để quan sát; có thể chạy trong một hàm `suspend` hoặc ví dụ console dùng `runBlocking`:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.yield

suspend fun demonstrateUnsafeCounter(): Int {
    var count = 0

    coroutineScope {
        repeat(1_000) {
            launch(Dispatchers.Default) {
                val oldValue = count
                yield() // Tạo cơ hội để coroutine khác xen vào
                count = oldValue + 1
            }
        }
    }

    return count
}
```

Kết quả **được kỳ vọng về mặt nghiệp vụ** là `1_000`, nhưng trong một lần chạy thực tế có thể nhỏ hơn. `yield()` làm cơ hội xen kẽ dễ quan sát hơn, **không bảo đảm** tái hiện lỗi ở mọi lần chạy. Một lần chạy ra `1_000` không chứng minh đoạn mã an toàn.

`Dispatchers.Default` cho phép chạy trên nhiều luồng, nhưng ngay cả khi chỉ có một luồng, các coroutine **vẫn có thể xen kẽ** tại điểm tạm dừng. Cần phân tích **vòng đời và ranh giới của mỗi thao tác**, không chỉ đếm số luồng.

## 3. Xác định dữ liệu và bất biến cần bảo vệ

Trước khi chọn `Mutex` hay một công cụ khác, hãy đặt ba câu hỏi:

1. **Dữ liệu nào được chia sẻ?** Ví dụ `MutableList<Note>`, bộ đếm ID trong repository hoặc `MutableStateFlow<NotesUiState>`.
2. **Những đường code nào có quyền thay đổi dữ liệu?** Ví dụ nút Thêm, thao tác sửa, coroutine đồng bộ hoặc callback từ repository.
3. **Bất biến nào phải luôn đúng?** Ví dụ mỗi bản nháp có ID riêng, số lượng ghi chú phản ánh mọi thao tác đã thành công, hoặc trạng thái `isSaving` không cho phép gửi trùng một yêu cầu.

Một **critical section** là đoạn code phải được thực hiện như một đơn vị đối với những công việc đang cạnh tranh cùng tài nguyên.

```mermaid
flowchart TD
    A["Coroutine A"] --> C{"Cơ chế đồng bộ"}
    B["Coroutine B"] --> C
    C --> D["Đọc trạng thái dùng chung"]
    D --> E["Tính trạng thái mới"]
    E --> F["Ghi lại trạng thái"]
    F --> G["Bất biến được giữ"]
```

Điều quan trọng là **mọi** đường truy cập gây thay đổi bất biến phải tuân theo cùng một cơ chế. Khóa chỉ một hàm `addNote()` trong khi `removeNote()` sửa trực tiếp cùng danh sách vẫn để lại đường dẫn tranh chấp.

## 4. Dùng `Mutex` cho nhiều thao tác cần đi cùng nhau

`Mutex` trong `kotlinx.coroutines.sync` giúp coroutine **chờ đến lượt** mà không chặn một luồng hệ điều hành trong khi đợi khóa. Hàm mở rộng `withLock` lấy khóa, chạy khối thao tác, sau đó nhả khóa kể cả khi khối ném ngoại lệ.

Ví dụ một bộ lưu bản nháp **chỉ nằm trong bộ nhớ**:

```kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class Draft(
    val id: Long,
    val text: String
)

class DraftStore {
    private val mutex = Mutex()
    private val drafts = mutableListOf<Draft>()
    private var nextId = 1L

    suspend fun add(text: String): Draft? {
        val content = text.trim()
        if (content.isEmpty()) return null

        return mutex.withLock {
            val newDraft = Draft(
                id = nextId++,
                text = content
            )
            drafts.add(newDraft)
            newDraft
        }
    }

    suspend fun remove(id: Long): Boolean = mutex.withLock {
        drafts.removeAll { it.id == id }
    }

    suspend fun snapshot(): List<Draft> = mutex.withLock {
        drafts.toList()
    }
}
```

Ở đây, **hai giá trị liên quan** là `nextId` và `drafts` cùng nằm trong critical section. Nhờ đó, hai coroutine gọi `add()` không thể cùng nhận một ID do đọc `nextId` trước khi có cập nhật.

Hàm `snapshot()` trả về **bản sao của danh sách**, tránh việc code bên ngoài giữ tham chiếu đến chính `MutableList` đang được bảo vệ.

### Những điều kiện để khóa có tác dụng

- `mutex` phải được **chia sẻ bởi các coroutine cùng truy cập dữ liệu**. Mỗi lời gọi tự tạo một `Mutex()` mới thì không đồng bộ được gì.
- Mọi thao tác đọc–ghi có ảnh hưởng đến bất biến phải dùng đúng mutex đó. Không công khai tham chiếu `MutableList` để tầng khác sửa trực tiếp.
- Giữ critical section **ngắn** và không đặt thao tác chậm, xử lý giao diện hoặc truy cập mạng bên trong nếu không cần thiết.
- `Mutex` **không reentrant**: một coroutine đang giữ khóa rồi tìm cách lấy lại cùng khóa có thể tự chờ vô hạn. Tránh gọi hàm có `withLock` cùng mutex từ bên trong một khối đã giữ mutex.
- Khóa trên một đối tượng `DraftStore` chỉ bảo vệ bộ nhớ của **đối tượng đó trong tiến trình hiện tại**. Hai instance repository có hai mutex khác nhau không tự bảo vệ chung một tài nguyên, và mutex không thay thế transaction của Room.

### Không giữ khóa trong lúc gọi tác vụ mạng hoặc database dài

Nếu cần gọi hàm `suspend` truy cập Room hoặc mạng, hãy xác định lại **đơn vị công việc cần được bảo vệ**. `withLock` nhận một khối thao tác dùng để bảo vệ trạng thái trong bộ nhớ; cách an toàn, dễ kiểm tra là giữ phép tính/nghiệp vụ đồng bộ thật ngắn bên trong nó, còn I/O được tổ chức riêng bằng transaction, hàng đợi hoặc cơ chế xác nhận thích hợp.

Ví dụ, không nên lấy khóa cho toàn bộ chuỗi: tạo bản nháp → chờ mạng nhiều giây → đồng bộ lên máy chủ. Việc chờ mạng có thể làm mọi thao tác thêm/xóa bản nháp khác bị trì hoãn.

## 5. `MutableStateFlow.update`: cập nhật nguyên tử trạng thái UI

Trong mô hình Compose + ViewModel, dữ liệu màn hình thường đi qua `StateFlow`:

```kotlin
data class Note(
    val id: String,
    val text: String
)

data class NotesUiState(
    val notes: List<Note> = emptyList(),
    val isSaving: Boolean = false
)
```

Cách cập nhật dễ gây tranh chấp:

```kotlin
// Không an toàn khi nhiều coroutine cùng đọc–sửa–ghi giá trị cũ:
_uiState.value = _uiState.value.copy(
    notes = _uiState.value.notes + newNote
)
```

Hai coroutine có thể cùng đọc một danh sách cũ, mỗi coroutine thêm một ghi chú riêng, rồi coroutine ghi sau **ghi đè** kết quả trước.

Thay bằng `MutableStateFlow.update`:

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import java.util.UUID

class NotesViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(NotesUiState())
    val uiState: StateFlow<NotesUiState> = _uiState.asStateFlow()

    fun addLocalNote(text: String) {
        val content = text.trim()
        if (content.isEmpty()) return

        val newNote = Note(
            id = UUID.randomUUID().toString(),
            text = content
        )

        _uiState.update { oldState ->
            oldState.copy(
                notes = oldState.notes + newNote
            )
        }
    }
}
```

`update` thực hiện cập nhật dựa trên trạng thái hiện tại bằng một cơ chế **so sánh và cập nhật nguyên tử** (compare-and-set). Nếu có thao tác khác thay đổi `StateFlow` ngay lúc đó, lambda có thể **được thực hiện lại** với giá trị mới nhất. Điều này tránh lost update cho thay đổi **nằm hoàn toàn trong cùng một `StateFlow`**.

### Lambda của `update` phải không có side effect

Hãy phân biệt hai cách:

```kotlin
// KHÔNG NÊN: biểu thức sinh ID có thể chạy nhiều lần.
_uiState.update { old ->
    old.copy(
        notes = old.notes + Note(
            id = UUID.randomUUID().toString(),
            text = "Mua sữa"
        )
    )
}
```

`UUID.randomUUID()` có thể bị gọi lại nếu lambda được thử lại do tranh chấp. Kết quả cuối vẫn có thể chỉ gồm một ghi chú, nhưng việc thực thi lại side effect có thể gây hệ quả ngoài ý muốn. Nguy hiểm hơn nếu lambda gọi API, ghi file, phát sự kiện hoặc tăng một bộ đếm bên ngoài.

Trong ví dụ an toàn ở trên, ID được tạo **trước** `update`, còn lambda chỉ tạo bản sao dữ liệu mới từ `oldState`.

**Nguyên tắc:** Lambda cập nhật phải ngắn, không chặn luồng, không gọi I/O và không tạo tác dụng phụ. Dùng cấu trúc dữ liệu bất biến ở cấp phần tử nếu các phần tử cũng bị chia sẻ; `List` kiểu chỉ đọc không biến một `MutableList` bị chia sẻ thành cấu trúc bất biến thực sự.

### Giới hạn của `update`

`update` chỉ bảo đảm phép cập nhật trên **một `MutableStateFlow` cụ thể**. Nó không tự bảo đảm rằng:

- Một cập nhật sang `MutableStateFlow` khác xảy ra cùng lúc.
- Ghi chú tương ứng đã được commit vào Room.
- Yêu cầu đồng bộ đến máy chủ chỉ được gửi một lần.
- Danh sách chứa một đối tượng có thuộc tính mutable ở bên trong sẽ luôn an toàn.

Nếu có nhiều trường trạng thái UI liên quan chặt chẽ, hãy cân nhắc gom chúng trong **một data class `UiState`** và cập nhật bằng một phép `update`. Nếu bất biến kéo dài sang database, dùng transaction tại nơi ghi dữ liệu thực tế.

## 6. Biến nguyên tử cho một giá trị đơn giản

Nếu chỉ cần tăng bộ đếm, `AtomicInteger` hoặc `AtomicLong` của JVM thường ngắn gọn hơn `Mutex`:

```kotlin
import java.util.concurrent.atomic.AtomicInteger

class AttemptCounter {
    private val attempts = AtomicInteger(0)

    fun increment(): Int {
        return attempts.incrementAndGet()
    }

    fun current(): Int {
        return attempts.get()
    }
}
```

`incrementAndGet()` là một phép tăng nguyên tử: nhiều coroutine hoặc thread cùng gọi sẽ không làm mất lần tăng.

Tuy nhiên, hai biến nguyên tử riêng biệt **không tạo thành một giao dịch chung**. Ví dụ, nếu phải đồng thời thay đổi `pendingCount` và `totalCount` để giữ bất biến giữa chúng, mỗi biến có `AtomicInteger` vẫn có thể khiến code khác đọc thấy trạng thái kết hợp không nhất quán. Khi đó, cần một đối tượng trạng thái chung với `update`, một `Mutex` hoặc transaction tùy phạm vi dữ liệu.

`@Volatile` cũng **không biến `count++` thành phép tăng nguyên tử**. Nó giải quyết một số yêu cầu về nhìn thấy giá trị giữa thread, nhưng không bảo vệ toàn bộ chuỗi đọc–sửa–ghi.

## 7. Có thể tránh khóa bằng cách chỉ có một nơi được phép ghi

Một chiến lược khác là **single writer**: một thành phần sở hữu trạng thái, các coroutine khác gửi lệnh yêu cầu thay đổi. Có thể dùng `Channel` hoặc một hàng đợi để một coroutine xử lý lệnh tuần tự.

Ý tưởng:

```mermaid
flowchart LR
    A["Sự kiện từ Compose"] --> Q["Channel lệnh"]
    B["Yêu cầu từ tác vụ khác"] --> Q
    Q --> O["Một coroutine sở hữu trạng thái"]
    O --> S["Danh sách / StateFlow"]
```

Ví dụ tối giản với một hàng đợi lệnh tăng bộ đếm:

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

class CounterProcessor(scope: CoroutineScope) {
    private val commands = Channel<Unit>(Channel.BUFFERED)

    private val _count = MutableStateFlow(0)
    val count = _count.asStateFlow()

    init {
        scope.launch {
            for (ignored in commands) {
                _count.value = _count.value + 1
            }
        }
    }

    suspend fun increment() {
        commands.send(Unit)
    }

    fun close() {
        commands.close()
    }
}
```

Ở đây **chỉ coroutine nhận lệnh** được phép sửa `_count`, nên chuỗi đọc–sửa–ghi bên trong nó không bị các thao tác ghi khác xen vào. Điều kiện này chỉ đúng nếu không có nơi nào khác trực tiếp ghi `_count.value`. `send()` có thể tạm dừng khi bộ đệm đầy; nó không bảo đảm lệnh đã được xử lý xong trước khi hàm trả về. Với mã sản xuất, cần quyết định vòng đời `scope`, đóng channel và cách xác nhận xử lý theo yêu cầu.

Chiến lược này hữu ích cho luồng sự kiện có thứ tự; với thay đổi `StateFlow` đơn giản, `update` thường dễ dùng hơn.

## 8. Chỉ dùng `Dispatchers.Main` có đủ an toàn không?

Trong Android, thao tác sự kiện UI thường chạy trên main thread. Nếu toàn bộ chuỗi đọc–sửa–ghi **không có điểm tạm dừng** và mọi thao tác truy cập chỉ diễn ra trên main thread, chúng được thực hiện tuần tự theo vòng lặp xử lý sự kiện.

Nhưng không thể suy ra “dùng `viewModelScope` thì không có race condition”:

```kotlin
viewModelScope.launch {
    val old = state.value
    delay(100) // Coroutine tạm dừng, việc khác có thể chạy.
    state.value = old.copy(count = old.count + 1)
}
```

Hai coroutine trên **cùng main thread** vẫn có thể cùng đọc `old` trước `delay` và sau đó ghi đè nhau. Cách khắc phục là dùng `state.update { old -> ... }` cho một giá trị trạng thái, hoặc tái cấu trúc luồng xử lý để bất biến được cập nhật trong một critical section đúng nghĩa.

`withContext(Dispatchers.IO)` chỉ chuyển ngữ cảnh thực thi cho công việc thích hợp, **không tự tạo khóa**. `Dispatchers.IO` cũng không bảo đảm một thao tác dài gồm nhiều bước là nguyên tử.

Đừng dùng `runBlocking` trên main thread để “đợi cho xong” một thao tác: nó có thể làm đơ UI và không giải quyết được bản chất thiết kế dữ liệu chia sẻ.

## 9. Cancellation, ngoại lệ và critical section

Trong coroutine, hủy là một phần bình thường của vòng đời: người dùng rời màn hình, `viewModelScope` bị hủy hoặc công việc nền được dừng. Cơ chế đồng bộ phải bảo toàn khả năng hủy và không để khóa mắc kẹt.

`Mutex.withLock` tự nhả khóa khi khối thao tác kết thúc hoặc ném ngoại lệ:

```kotlin
suspend fun safeChange(storeMutex: Mutex, state: MutableList<String>) {
    storeMutex.withLock {
        state.add("Đang xử lý")
        // Nếu logic đồng bộ tại đây ném ngoại lệ,
        // withLock vẫn giải phóng khóa.
    }
}
```

Một coroutine **đang chờ lấy `Mutex`** có thể bị hủy khi chờ; việc chờ lấy khóa của coroutine là cancellable. Trong critical section ngắn không có suspension, thay đổi trạng thái có thể hoàn tất trước khi coroutine xử lý tín hiệu hủy tiếp theo. Điều này thường tốt cho việc giữ một cập nhật trong bộ nhớ nhất quán.

Nếu quản lý khóa bằng `lock()`/`unlock()` thủ công, luôn đặt `unlock()` trong `finally` sau khi đã lấy được khóa:

```kotlin
mutex.lock()
try {
    // Chỉ truy cập trạng thái dùng chung trong phần được bảo vệ.
    value += 1
} finally {
    mutex.unlock()
}
```

Không dùng `try { ... } catch (e: Exception) { /* bỏ qua */ }` để nuốt `CancellationException` trong coroutine. Nếu cần bắt ngoại lệ khác để phản hồi UI, hãy **ném tiếp `CancellationException`** trước nhánh bắt tổng quát.

### Tránh deadlock và giữ khóa quá lâu

- Không gọi lại một hàm sẽ cố lấy **cùng mutex** trong lúc khóa đã được giữ.
- Nếu có nhiều mutex, thiết kế thứ tự lấy khóa nhất quán hoặc gom trách nhiệm để hạn chế khóa lồng nhau.
- Không chờ người dùng, mạng hoặc tác vụ chưa biết thời gian hoàn thành khi đang giữ khóa dữ liệu UI.
- Giữ phần thay đổi trạng thái bất biến càng ngắn và dễ kiểm tra càng tốt.

## 10. Dùng transaction của Room khi nguồn sự thật nằm trong database

`Mutex` chỉ phối hợp những coroutine đang dùng **cùng mutex trong tiến trình**. Khi nguồn dữ liệu thật nằm trong **Room**, bạn phải xử lý tính nhất quán ở tầng database; khóa trong một `ViewModel` không bảo vệ được mọi repository, worker hoặc tiến trình khác.

### Tránh đọc rồi ghi lại một giá trị mà không có transaction

Ví dụ, hai tác vụ cùng muốn tăng `retryCount` của một ghi chú đang chờ đồng bộ:

```kotlin
// Dễ gây lost update khi hai thao tác này chạy cạnh tranh:
val current = dao.getRetryCount(id)
dao.setRetryCount(id, current + 1)
```

Một cách tốt hơn là dùng **một câu lệnh SQL cập nhật nguyên tử**:

```kotlin
@Dao
interface RetryDao {
    @Query(
        "UPDATE notes SET retry_count = retry_count + 1 WHERE id = :id"
    )
    suspend fun incrementRetryCount(id: Long): Int
}
```

Giá trị `Int` trả về là số hàng bị cập nhật. Câu `UPDATE` thực hiện phép cộng dựa trên giá trị hiện thời trong database, tránh kiểu hai coroutine tự đọc cùng số cũ rồi ghi lại.

Mẫu này giả định bảng `notes` thực sự có cột `retry_count` và `id`, kiểu dữ liệu tương ứng; khai báo schema cần khớp với truy vấn.

### Nhiều bước ghi phải nhất quán: `@Transaction`

Giả sử khi lưu một ghi chú, ứng dụng phải **thêm bản ghi và đánh dấu cần đồng bộ**. Hai việc cần đi cùng nhau: không được có trường hợp đã thêm bản ghi nhưng chưa đánh dấu pending do lỗi giữa chừng.

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Transaction

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val text: String,
    val pendingSync: Boolean = false
)

@Dao
abstract class NotesDao {
    @Insert
    abstract suspend fun insert(note: NoteEntity): Long

    @Query("UPDATE notes SET pendingSync = 1 WHERE id = :id")
    abstract suspend fun markPending(id: Long): Int

    @Transaction
    open suspend fun insertPending(text: String): Long {
        val id = insert(NoteEntity(text = text))
        check(markPending(id) == 1) {
            "Ghi chú không tồn tại để đánh dấu đồng bộ"
        }
        return id
    }
}
```

Trong đoạn mã này:

- `@Insert` và `@Query` được Room triển khai dựa trên schema.
- `@Transaction` yêu cầu hai thao tác thuộc cùng một transaction trong phương thức DAO. Nếu có ngoại lệ khiến transaction thất bại, các thay đổi của transaction được rollback.
- Cột `pendingSync` là một thuộc tính của `NoteEntity`; Room sử dụng tên cột mặc định từ thuộc tính Kotlin nếu không có `@ColumnInfo` thay đổi.
- Việc một transaction thành công **không** chứng minh dữ liệu đã được đồng bộ lên máy chủ; đó là mốc nghiệp vụ riêng.

Đây là ví dụ minh họa cách giữ bất biến trong database. Trong ứng dụng offline-first hoàn chỉnh, có thể dùng một bảng **outbox** riêng chứa yêu cầu đồng bộ và ghi bản ghi/outbox trong cùng transaction.

### Vì sao Room transaction quan trọng hơn Mutex ở đây?

Một mutex của `ViewModel` không ngăn một `CoroutineWorker` khác hoặc một đường code repository riêng ghi vào cùng database. Room/SQLite đảm bảo tính nguyên tử và cô lập transaction ở tầng database phù hợp hơn cho các thao tác ghi liên quan. Nếu còn có **máy chủ từ xa**, phải bổ sung ràng buộc nghiệp vụ và cơ chế chống lặp ở API/server; transaction trong Room không thể tự bảo vệ giao dịch phân tán.

## 11. Nút Lưu trong Compose và yêu cầu gửi trùng

Giả sử người dùng nhấn liên tiếp **Lưu** rất nhanh. Trạng thái Compose có thể chưa kịp cập nhật để vô hiệu hóa nút trước khi sự kiện thứ hai được xử lý. Ngoài ra, retry khi mất mạng cũng có thể gửi cùng yêu cầu lần nữa.

Một giao diện có thể dùng:

```kotlin
Button(
    onClick = { viewModel.saveNote() },
    enabled = !uiState.isSaving
) {
    Text(if (uiState.isSaving) "Đang lưu..." else "Lưu")
}
```

Đây là **phản hồi UI hữu ích**, nhưng không phải cơ chế bảo vệ duy nhất. Trong `ViewModel`, cần có chính sách rõ ràng cho các lệnh trùng: bỏ qua khi đang lưu, đưa vào hàng đợi, hay xử lý một yêu cầu mới sau khi yêu cầu trước kết thúc.

Ví dụ dùng một cờ nguyên tử để **không khởi động hai tác vụ lưu cùng lúc**:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

class SaveNoteViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val saving = AtomicBoolean(false)

    fun save(text: String) {
        if (!saving.compareAndSet(false, true)) return

        viewModelScope.launch {
            try {
                repository.insert(text)
                // Phát trạng thái đã lưu thành công.
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // Phát trạng thái lỗi phù hợp cho UI.
            } finally {
                saving.set(false)
            }
        }
    }
}

interface NotesRepository {
    suspend fun insert(text: String)
}
```

`compareAndSet(false, true)` đảm bảo chỉ một lời gọi đổi cờ từ `false` sang `true` thành công tại thời điểm đó, kể cả khi hàm `save()` được gọi từ nhiều thread. Đoạn mã là **mẫu chống khởi động trùng trong một instance ViewModel**, không phải bảo đảm “lưu chính xác một lần” trên toàn hệ thống.

Lưu ý kỹ thuật: việc phát trạng thái UI phải đặt trong cơ chế state riêng (ví dụ `MutableStateFlow.update`) để Compose quan sát. Cờ `saving` chỉ là cổng điều phối. Nếu ViewModel bị hủy, tác vụ lưu có thể không hoàn thành; không nên dựa vào cờ này để thay thế bản ghi bền vững hoặc WorkManager.

### Retry qua WorkManager không có nghĩa yêu cầu chỉ chạy một lần

Khi mạng bị gián đoạn, WorkManager có thể **thực thi lại** một work request đang chờ. Hai công việc trùng cũng có thể được enqueue từ các đường nghiệp vụ khác nhau nếu không có chính sách thích hợp.

Với đồng bộ ghi chú:

1. Ghi thay đổi cục bộ vào Room.
2. Ghi dấu pending/outbox bằng transaction phù hợp.
3. Lên lịch worker để gửi thay đổi khi có kết nối.
4. Khi máy chủ xác nhận, cập nhật trạng thái đồng bộ trong database.
5. Đảm bảo thao tác từ phía máy chủ **idempotent** khi retry, ví dụ dùng ID yêu cầu ổn định và ràng buộc duy nhất thích hợp.

`enqueueUniqueWork` của WorkManager có thể giúp quản lý **các yêu cầu công việc** trùng tên theo một chính sách xác định, nhưng không thay thế khóa ở database hoặc idempotency ở phía máy chủ.

## 12. Chọn công cụ nào cho từng vấn đề?

| Tình huống | Công cụ thường phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Tăng một bộ đếm dùng chung trong JVM | `AtomicInteger.incrementAndGet()` | Chỉ bảo vệ phép toán trên biến đó |
| Nối phần tử vào một `UiState` bất biến do ViewModel quản lý | `MutableStateFlow.update` | Lambda có thể chạy lại; không được có side effect |
| Cập nhật đồng thời danh sách và bộ cấp ID trong một object | `Mutex.withLock` | Tất cả nơi truy cập phải dùng cùng mutex; chỉ trong tiến trình |
| Nhận nhiều sự kiện nhưng yêu cầu xử lý theo đúng một thứ tự | Một coroutine sở hữu trạng thái + `Channel` | Phải quản lý vòng đời, backpressure và xác nhận xử lý |
| Nhiều lệnh SQL phải thành công hoặc thất bại cùng nhau | Room `@Transaction` | Chỉ bảo vệ ở phạm vi giao dịch database |
| Tăng giá trị ngay trong một hàng SQL | `UPDATE ... SET value = value + 1` | Chỉ đảm bảo điều kiện cập nhật ở DB; kiểm tra số hàng bị đổi |
| Ngăn nhiều yêu cầu lưu chạy đồng thời trong ViewModel | Cờ nguyên tử hoặc điều phối tác vụ phù hợp | Không bảo đảm đúng một lần trên máy chủ |
| Đồng bộ offline-first và retry | Room/outbox + WorkManager + idempotency | Các lần chạy có thể bị lặp hoặc trì hoãn |
| Chuyển việc nặng khỏi main thread | `withContext(Dispatchers.IO)` | Không tự giải quyết race condition |

**Quy tắc chọn:** Đặt cơ chế đồng bộ ở **nơi sở hữu nguồn sự thật**. Với trạng thái UI, bảo vệ phép cập nhật trong ViewModel; với bản ghi Room, để database bảo vệ transaction; với thao tác server, thiết kế API để xử lý yêu cầu lặp an toàn.

## 13. Kiểm thử đồng thời: đừng chỉ chạy thử một lần

Một bài kiểm thử nên chứng minh **bất biến** sau khi nhiều coroutine cạnh tranh. Ví dụ, kiểm tra bộ đếm có mutex:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class SafeCounter {
    private val mutex = Mutex()
    private var count = 0

    suspend fun increment() {
        mutex.withLock {
            count += 1
        }
    }

    suspend fun current(): Int = mutex.withLock { count }
}
```

Một kiểm thử bằng JUnit và `kotlinx-coroutines-test`:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class SafeCounterTest {
    @Test
    fun concurrentIncrementsAreNotLost() = runTest {
        val counter = SafeCounter()

        coroutineScope {
            repeat(1_000) {
                launch(Dispatchers.Default) {
                    counter.increment()
                }
            }
        }

        assertEquals(1_000, counter.current())
    }
}
```

`coroutineScope` chờ các coroutine con hoàn thành trước khi kiểm tra. `Dispatchers.Default` trong ví dụ tạo cơ hội chạy đồng thời trên nhiều luồng; phép kiểm thử xác nhận tổng cuối phải đúng. Trên môi trường tích hợp, cũng nên kiểm thử theo điều kiện thực tế khi nhiều sự kiện UI và worker cùng cập nhật dữ liệu.

**Giới hạn:** Một kiểm thử thành công chỉ là bằng chứng cho các tình huống đã chạy, không chứng minh mọi thứ tự xen kẽ. Với lỗi khó tái hiện, dùng công cụ stress test, kiểm thử độc lập bất biến và thiết kế API không cho phép truy cập trái phép vào trạng thái mutable.

### Kiểm tra hành vi hủy

Nếu bạn tự dùng `lock()` và `unlock()`, thêm kiểm thử ném ngoại lệ hoặc hủy sau khi đã giữ khóa, sau đó xác minh coroutine khác vẫn lấy được khóa. Với `withLock`, cơ chế nhả khóa nằm trong cấu trúc API; việc dùng đúng API giúp tránh lỗi quên `finally`.

### Kiểm thử với Room

Với một DAO tăng bộ đếm retry, hãy tạo bản ghi ban đầu có `retryCount = 0`, gọi cập nhật từ nhiều coroutine, đợi tất cả hoàn thành rồi truy vấn lại giá trị. Kiểm thử cần dùng Room/database thật hoặc một database test phù hợp; một mock DAO chỉ ghi nhận số lần gọi chưa chứng minh được SQL/transaction có tránh lost update hay không.

## 14. Bài thực hành

### Bài 1 — Tìm lỗi lost update

Giả sử một màn hình Compose có trạng thái:

```kotlin
data class UiState(val completedNotes: Int = 0)

private val _state = MutableStateFlow(UiState())

fun onNoteCompleted() {
    _state.value = _state.value.copy(
        completedNotes = _state.value.completedNotes + 1
    )
}
```

Hai coroutine gọi `onNoteCompleted()` gần như đồng thời. Hãy mô tả thứ tự đọc–ghi tạo ra kết quả `1` dù hai ghi chú đã hoàn thành. Sửa hàm bằng công cụ phù hợp và giải thích vì sao không cần một mutex riêng cho chính thao tác cập nhật đơn giản này.

### Bài 2 — Bảo vệ danh sách và bộ cấp ID

Một repository tạm thời giữ `mutableListOf<Draft>()` cùng biến `nextId`, được gọi từ cả sự kiện UI và một tác vụ nhập dữ liệu. Hãy triển khai `addDraft(text)` và `snapshot()` để mọi ghi chú có ID không trùng, không cho code ngoài sửa danh sách dùng chung. Giải thích vì sao không nên tạo `Mutex()` mới bên trong từng hàm.

### Bài 3 — Đặt ranh giới nguyên tử

Ứng dụng đã dùng `Mutex` trong ViewModel để bảo vệ nút Lưu, nhưng có hai đường khác cùng cập nhật cột `retry_count` trong Room: một Worker và một repository đồng bộ. Cả hai đọc số cũ rồi ghi số mới.

Hãy giải thích vì sao mutex của ViewModel không đủ. Viết câu SQL cập nhật phù hợp, và nêu khi nào cần `@Transaction`.

### Bài 4 — Nhận biết side effect bị chạy lại

Đoạn code sau có thể gặp vấn đề gì nếu hai coroutine cập nhật cùng `MutableStateFlow`?

```kotlin
_uiState.update { old ->
    analytics.track("note_added")
    old.copy(notes = old.notes + newNote)
}
```

Hãy đề xuất vị trí gọi `analytics.track(...)` và nêu giới hạn của cách làm nếu cần bảo đảm gửi sự kiện analytics **chính xác một lần** ngay cả khi ứng dụng khởi động lại.

### Tự đối chiếu

- **Bài 1:** Hai lời gọi cùng đọc `completedNotes = 0` rồi cùng ghi `1`. Đổi thành `_state.update { old -> old.copy(completedNotes = old.completedNotes + 1) }`. Một phép cập nhật nguyên tử trên StateFlow là đủ khi không có side effect hoặc bất biến ở tài nguyên khác.
- **Bài 2:** Dùng **một mutex là thuộc tính của repository** để bảo vệ cả `nextId++`, `drafts.add(...)` và `snapshot()`; trả `drafts.toList()` để không lộ list mutable. Mọi đường sửa `drafts` phải đi qua khóa.
- **Bài 3:** Mutex của ViewModel không điều phối Worker/repository khác. Dùng một câu SQL như `UPDATE notes SET retry_count = retry_count + 1 WHERE id = :id`; với nhiều thay đổi bảng/hàng cùng một bất biến, dùng transaction ở tầng Room.
- **Bài 4:** Lambda của `update` có thể chạy lại khi có tranh chấp, khiến `track` bị gọi nhiều lần. Hãy để lambda **thuần**, phát sự kiện bên ngoài phép cập nhật theo luồng nghiệp vụ. Nếu cần bảo đảm sự kiện gửi đúng một lần xuyên qua process death/retry, cần một cơ chế sự kiện bền vững, ID duy nhất và xử lý idempotent; chỉ di chuyển lời gọi ra ngoài lambda chưa đủ tạo bảo đảm đó.

## 15. Ghi nhớ

Khi nhiều coroutine cùng cập nhật một giá trị, **đọc–sửa–ghi** không mặc nhiên là một thao tác nguyên tử. Chọn cách bảo vệ theo nơi dữ liệu thực sự được sở hữu: **`Mutex`** cho critical section trong bộ nhớ, **`MutableStateFlow.update`** cho trạng thái UI bất biến, **biến nguyên tử** cho phép toán nhỏ, **Room transaction/SQL update** cho dữ liệu bền vững và **idempotency** cho đồng bộ máy chủ.

Trong ứng dụng Android bằng Kotlin và Jetpack Compose, việc hạn chế race condition giúp màn hình hiển thị nhất quán, Room không làm mất cập nhật và WorkManager có thể retry mà không khiến dữ liệu bị nhân đôi. Khi kiểm thử, hãy chứng minh bất biến đúng dưới tải đồng thời và luôn phân biệt **an toàn trong một tiến trình** với **tính nhất quán xuyên tiến trình và qua mạng**.
