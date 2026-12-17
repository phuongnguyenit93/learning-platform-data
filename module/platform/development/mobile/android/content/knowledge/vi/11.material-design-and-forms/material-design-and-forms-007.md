# Thiết kế xóa ghi chú cùng cơ hội hoàn tác

Trong một ứng dụng ghi chú Android xây dựng bằng **Kotlin và Jetpack Compose**, người dùng thường muốn xóa nhanh ghi chú không còn cần thiết. Tuy nhiên, thao tác xóa có thể xảy ra do chạm nhầm. Material Design gợi ý cách phản hồi nhẹ nhàng: sau khi người dùng xóa, giao diện cập nhật ngay và hiển thị một **Snackbar có hành động “Hoàn tác”** trong một khoảng thời gian phù hợp.

Điểm khó nằm sau nút bấm: nếu ghi chú đã bị xóa vĩnh viễn khỏi Room, hoặc lệnh xóa đã gửi tới máy chủ, liệu nút Hoàn tác còn làm đúng điều người dùng kỳ vọng? Bài học trong chương **Material và biểu mẫu** hướng dẫn thiết kế trải nghiệm xóa và hoàn tác từ thông điệp trên UI đến trạng thái dữ liệu. Ví dụ sử dụng **Material 3, Compose, ViewModel, StateFlow, Room** và, khi cần đồng bộ sau lúc mất mạng, **WorkManager**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Quyết định khi nào dùng **Snackbar có Hoàn tác** và khi nào cần **hộp thoại xác nhận** trước một thao tác phá hủy.
2. Dùng `Scaffold`, `SnackbarHostState.showSnackbar()` và `SnackbarResult` để nhận hành động Hoàn tác từ Material 3.
3. Phân biệt **ẩn ghi chú khỏi danh sách**, **đánh dấu chờ xóa**, **xóa dữ liệu cục bộ** và **xóa trên máy chủ**.
4. Thiết kế luồng **UI event → ViewModel → repository/Room → UI state**, xử lý nhiều lần chạm, hết hạn hoàn tác và khôi phục sau process death.
5. Kiểm thử các tình huống xóa/hoàn tác khi app ở nền, offline hoặc thao tác đồng bộ đã bắt đầu.

**Giả định:** ứng dụng có danh sách ghi chú, mỗi ghi chú có ID ổn định, dữ liệu lưu cục bộ bằng Room. Trong ví dụ mở rộng, máy chủ hỗ trợ đồng bộ xóa với một `operationId` duy nhất cho thao tác. Đây là một hợp đồng cần do sản phẩm/backend triển khai, không phải tính năng tự có của Compose hay WorkManager.

## 2. Trải nghiệm người dùng: xóa và cho cơ hội sửa sai

Với ghi chú thông thường, luồng tương tác đề xuất:

```text
Người dùng nhấn Xóa ở ghi chú #42
             │
             ▼
App ghi nhận yêu cầu xóa, ẩn ghi chú khỏi danh sách
             │
             ▼
Snackbar: “Đã chuyển ghi chú vào danh sách chờ xóa” [Hoàn tác]
       │                                │
       │ Không chọn Hoàn tác             │ Chọn Hoàn tác kịp thời
       ▼                                ▼
Hết cơ hội hoàn tác               Hủy trạng thái chờ xóa
       │                                │
       ▼                                ▼
Tiếp tục quy trình xóa            Ghi chú xuất hiện lại
```

**Thông điệp UI cần đúng với trạng thái thật.** Khi ứng dụng chỉ mới *đánh dấu chờ xóa*, có thể dùng câu ngắn “Đã đưa ghi chú vào danh sách chờ xóa” hoặc “Đã xóa khỏi danh sách” cùng nút “Hoàn tác”. Nếu chọn chính sách xóa ngay nhưng có khả năng khôi phục dữ liệu, thông điệp “Đã xóa ghi chú” cần đi kèm hành động khôi phục thực sự. Đừng hiển thị “Đã xóa trên mọi thiết bị” trước khi máy chủ xác nhận đồng bộ.

### 2.1. Snackbar và hộp thoại xác nhận không có cùng mục đích

| Cách tương tác | Thích hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| **Snackbar + Hoàn tác** | Thao tác thường xuyên, tác động có thể đảo ngược rõ ràng; muốn giữ luồng làm việc nhanh. | Phải xây dựng cơ chế khôi phục thực sự; không phụ thuộc duy nhất vào callback khi Snackbar biến mất. |
| **AlertDialog xác nhận** | Xóa vĩnh viễn, dữ liệu quan trọng, ảnh hưởng người khác hoặc hậu quả khó đảo ngược. | Nút hành động rõ nghĩa (“Xóa vĩnh viễn”), nút Hủy; không ép xác nhận nhiều lớp vô ích. |
| **Thùng rác/Khôi phục** | Sản phẩm cần cơ hội phục hồi dài hơn vài giây hoặc sau khi app khởi động lại. | Cần lưu dữ liệu/metadata bền vững và chính sách thời hạn lưu. |

Không phải mọi thao tác có tên “Xóa” đều là xóa vĩnh viễn: một ứng dụng có thể dùng **soft delete** (đánh dấu bản ghi đã xóa), cho phép khôi phục trong một thời hạn, rồi mới xóa vật lý. Nếu dữ liệu quan trọng hoặc quy trình phải đồng bộ qua thiết bị, mô hình này thường dễ giải thích và kiểm tra hơn so với xóa vật lý ngay khi nhấn nút.

## 3. Các trạng thái dữ liệu cần phân biệt

Trước khi viết Compose, cần định nghĩa **ngữ nghĩa nghiệp vụ** của thao tác xóa. Một mô hình đơn giản cho ghi chú cục bộ:

| Trạng thái | Có trong danh sách mặc định? | Có thể hoàn tác? | Ý nghĩa |
| --- | --- | --- | --- |
| `ACTIVE` | Có | Không cần | Ghi chú hoạt động bình thường. |
| `PENDING_DELETE` | Không | Có, nếu còn trong thời hạn và chưa bắt đầu commit xóa. | Người dùng đã yêu cầu xóa, nhưng ứng dụng đang dành cơ hội Hoàn tác. |
| `COMMITTING_DELETE` | Không | Không qua nút Hoàn tác thông thường | Quy trình xóa đã được nhận để thực hiện; có thể cần đồng bộ server. |
| `DELETED` | Không | Chỉ qua chức năng khôi phục riêng nếu có | Dữ liệu được coi là đã xóa theo chính sách hệ thống. |

```text
ACTIVE ──nhấn Xóa──► PENDING_DELETE ──hết hạn/claim──► COMMITTING_DELETE ──thành công──► DELETED
                         │
                         └──Hoàn tác hợp lệ──► ACTIVE
```

Điểm then chốt là **Hoàn tác cạnh tranh với tiến trình commit**: nếu tiến trình xóa đã được nhận trước, callback từ Snackbar không được tự ý khôi phục một ghi chú mà máy chủ có thể đang xóa. Cần một kiểm tra **nguyên tử** ở lớp dữ liệu để chỉ một trong hai nhánh thắng. Với sản phẩm muốn hỗ trợ khôi phục *sau khi* xóa đã commit, đó là nghiệp vụ khác, cần API và chính sách riêng.

### 3.1. Vì sao không thể chỉ gọi `DELETE` rồi hiển thị Hoàn tác?

Một lệnh HTTP `DELETE /notes/42` có thể đã được máy chủ xử lý trước khi người dùng chạm “Hoàn tác”. Hủy coroutine, hủy WorkManager hay hủy lời gọi HTTP ở client **không tự hoàn tác thay đổi đã commit ở server**. Nếu hệ thống cho phép khôi phục, phải có thao tác như `POST /notes/42/restore` hoặc cơ chế soft delete được backend hỗ trợ; ví dụ URL chỉ mang tính minh họa.

Tương tự, `DELETE` ở Room xóa vật lý có thể làm mất thông tin cần khôi phục. Muốn hoàn tác một cách đáng tin cậy, hãy **giữ bản ghi hoặc một snapshot bền vững** cho đến khi cơ hội hoàn tác kết thúc; với ứng dụng chỉ hoạt động cục bộ, có thể xóa vật lý *sau* khoảng chờ.

## 4. Material 3 Snackbar: nhận kết quả Hoàn tác

Compose Material 3 cung cấp `SnackbarHostState` và `Scaffold`. `showSnackbar()` là hàm `suspend`: nó đưa Snackbar vào hàng đợi hiển thị và **chỉ trả về khi Snackbar bị đóng**. Kết quả:

- `SnackbarResult.ActionPerformed`: người dùng kích hoạt nút hành động.
- `SnackbarResult.Dismissed`: Snackbar đóng mà không kích hoạt hành động (có thể do hết thời lượng, bấm đóng hoặc lý do đóng khác).

Ví dụ tối giản sau **chỉ quản lý phản hồi giao diện**, chưa động tới Room:

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import kotlinx.coroutines.launch

@Composable
fun DeleteSnackbarDemo() {
    val hostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(snackbarHost = { SnackbarHost(hostState) }) { padding ->
        Box(Modifier.padding(padding)) {
            Button(onClick = {
                scope.launch {
                    val result = hostState.showSnackbar(
                        message = "Đã xóa khỏi danh sách",
                        actionLabel = "Hoàn tác",
                        withDismissAction = true,
                        duration = SnackbarDuration.Long
                    )

                    when (result) {
                        SnackbarResult.ActionPerformed -> {
                            // Demo: gửi yêu cầu khôi phục tới nơi sở hữu state.
                        }
                        SnackbarResult.Dismissed -> {
                            // Không chọn Hoàn tác. Không giả định ở đây server đã xóa.
                        }
                    }
                }
            }) {
                Text("Thử xóa ghi chú")
            }
        }
    }
}
```

Trong ứng dụng thực, `Button` nên gọi **ViewModel.requestDelete(noteId)**; phần nhận kết quả Snackbar sẽ gọi **ViewModel.undoDelete(operationId)**. Tránh đặt lệnh xóa Room hoặc HTTP trực tiếp bên trong Composable. `Scaffold` cung cấp padding cho content; phần snackbar host sẽ hiển thị đúng vùng do `Scaffold` quản lý.

**Thời lượng Snackbar không phải đồng hồ giao dịch:** `SnackbarDuration.Short` và `Long` mang ý nghĩa hiển thị, thời gian thực tế có thể được hệ thống/Accessibility điều chỉnh. Không dùng sự kiện `Dismissed` như bằng chứng chắc chắn đã hết hạn xóa hoặc đã được server xác nhận. Nếu chính sách yêu cầu thời hạn hoàn tác, cần lưu **deadline** và kiểm tra ở repository; giao diện cũng phải báo rõ khi người dùng thử hoàn tác quá hạn.

## 5. Chia trách nhiệm giữa Composable, ViewModel và repository

Với ứng dụng dùng Jetpack Compose và ViewModel, một luồng hợp lý là:

```text
Ghi chú đang hiển thị trong LazyColumn
       │ user nhấn Xóa (#42)
       ▼
NotesViewModel.requestDelete(42)
       │
       ▼
NotesRepository.markPendingDelete(42, operationId, deadline)
       │
       ├── Room cập nhật → Flow danh sách chỉ còn ACTIVE → UI ẩn ghi chú #42
       │
       └── Lập lịch xóa tiếp theo + phát UI effect OfferUndo(operationId)
                                                  │
                                                  ▼
                                     SnackbarHostState.showSnackbar()
                                      │                      │
                             ActionPerformed             Dismissed
                                      │                      │
                                      ▼                      ▼
                            viewModel.undoDelete()        Không tự commit
                                      │                      │
                                      ▼                      ▼
                            Repository kiểm tra       Scheduler/Worker xử lý
                            deadline + state         sau deadline
```

Ở mô hình này, **UI không quyết định ghi chú đã bị xóa bền vững hay chưa**. UI chỉ gửi ý định và quan sát dữ liệu từ Room. ViewModel điều phối yêu cầu và thông điệp. Repository bảo vệ quy tắc trạng thái dữ liệu; WorkManager có thể thực thi giai đoạn xóa tiếp theo khi ứng dụng offline hoặc ở nền.

### 5.1. UI state liên tục khác hiệu ứng Snackbar một lần

Danh sách ghi chú là **state liên tục**, phù hợp với `Flow` từ Room → `StateFlow` của ViewModel → `collectAsStateWithLifecycle()` trong Compose. Snackbar là **hiệu ứng giao diện một lần**, phù hợp với kênh sự kiện riêng hoặc cơ chế effect có kiểm soát.

Nếu viết trong body của Composable:

```kotlin
// Không làm: recomposition có thể gọi lại và hiển thị nhiều Snackbar.
if (uiState.justDeleted) {
    // snackbarHostState.showSnackbar(...) không được gọi trực tiếp ở đây.
}
```

thì bạn đang trộn trạng thái “đã có xóa” với lệnh UI “hãy mở Snackbar đúng một lần”. Hãy thu thập UI effect qua `LaunchedEffect` (hoặc cơ chế phù hợp với lifecycle), không gọi `showSnackbar()` trực tiếp trong body Composable. Hiệu ứng tạm thời **có thể mất khi màn hình/tiến trình bị hủy**, nên trạng thái pending delete và công việc xóa không được chỉ lưu trong kênh Snackbar.

## 6. Room: đánh dấu chờ xóa và hoàn tác bằng cập nhật có điều kiện

Ví dụ schema minh họa giữ một ghi chú đến khi việc xóa được hoàn tất. `deletionState` là chuỗi trạng thái để đơn giản hóa đoạn mã; dự án thực có thể dùng enum kết hợp TypeConverter hoặc mô hình dữ liệu riêng.

```kotlin
// NoteEntity.kt
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val deletionState: String = "ACTIVE",
    val deleteOperationId: String? = null,
    val undoDeadlineMillis: Long? = null
)
```

DAO lấy danh sách chỉ gồm ghi chú đang hoạt động và thực hiện các chuyển trạng thái nguyên tử:

```kotlin
// NoteDao.kt
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE deletionState = 'ACTIVE' ORDER BY id DESC")
    fun observeVisibleNotes(): Flow<List<NoteEntity>>

    @Query("""
        UPDATE notes
        SET deletionState = 'PENDING_DELETE',
            deleteOperationId = :operationId,
            undoDeadlineMillis = :deadlineMillis
        WHERE id = :noteId AND deletionState = 'ACTIVE'
    """)
    suspend fun markPendingDelete(
        noteId: Long,
        operationId: String,
        deadlineMillis: Long
    ): Int

    @Query("""
        UPDATE notes
        SET deletionState = 'ACTIVE',
            deleteOperationId = NULL,
            undoDeadlineMillis = NULL
        WHERE deleteOperationId = :operationId
          AND deletionState = 'PENDING_DELETE'
          AND undoDeadlineMillis > :nowMillis
    """)
    suspend fun undoIfPending(operationId: String, nowMillis: Long): Int

    @Query("""
        UPDATE notes
        SET deletionState = 'COMMITTING_DELETE'
        WHERE deleteOperationId = :operationId
          AND deletionState = 'PENDING_DELETE'
          AND undoDeadlineMillis <= :nowMillis
    """)
    suspend fun claimExpiredDelete(operationId: String, nowMillis: Long): Int
}
```

Room cho phép phương thức `UPDATE` trả về số hàng bị thay đổi. Trong quy tắc này, **1 hàng** nghĩa thao tác hợp lệ đã thắng cuộc đua trạng thái; **0 hàng** có thể nghĩa đã Hoàn tác, đã quá hạn hoặc đã được worker nhận xử lý. Không suy luận cụ thể chỉ từ `0`: cần đọc lại trạng thái hoặc trả về một kết quả domain rõ nghĩa.

Hai câu lệnh `undoIfPending` và `claimExpiredDelete` cập nhật có **điều kiện trên trạng thái**, nên trong một database SQLite cục bộ, chúng không cùng chuyển thành công từ `PENDING_DELETE` cho một thao tác. Điều này hạn chế lỗi cạnh tranh khi người dùng vừa nhấn Hoàn tác đúng lúc worker bắt đầu xóa. Nếu thao tác đồng thời cập nhật nhiều bảng (chẳng hạn ghi chú và bảng outbox đồng bộ), cần đưa các thay đổi liên quan vào **cùng transaction Room**.

`System.currentTimeMillis()` có thể dùng làm deadline minh họa nhưng **đồng hồ thiết bị có thể bị chỉnh**. Nếu thời hạn có ý nghĩa bảo mật, tài chính hoặc dùng xuyên thiết bị, quy tắc hết hạn phải do hệ thống có thẩm quyền (thường là backend) quyết định; không tin duy nhất vào đồng hồ client.

### 6.1. Trạng thái pending phải sống qua đóng màn hình

Nếu giữ một `deletedNote: Note?` chỉ trong ViewModel hoặc Compose rồi xóa hẳn bản ghi khỏi Room, khi Activity hoặc process bị hủy, snapshot có thể mất. Với yêu cầu phục hồi đáng tin cậy, hãy giữ bản ghi cùng `operationId`/deadline trong **Room** đến lúc commit, hoặc lưu snapshot cần thiết trong kho bền vững. Khi trở lại ứng dụng, repository vẫn biết thao tác nào còn chờ.

Đừng dùng `rememberSaveable` làm nơi lưu duy nhất cho một ghi chú cần hoàn tác: saved instance state dành cho UI state nhỏ, không bảo đảm giữ dữ liệu trong mọi trường hợp kết thúc task/tiến trình.

## 7. ViewModel: xử lý xóa và yêu cầu hoàn tác

Ví dụ dưới đây cho thấy **giao diện hợp đồng** giữa ViewModel, repository và bộ lập lịch xóa. Các interface là mô hình minh họa; dự án thực phải triển khai bằng Room/WorkManager và quy tắc backend của mình.

```kotlin
// NotesDeleteContracts.kt
import kotlinx.coroutines.flow.Flow

data class NoteRow(val id: Long, val title: String)

data class PendingDeletion(
    val operationId: String,
    val deadlineMillis: Long
)

interface NotesDeleteRepository {
    val visibleNotes: Flow<List<NoteRow>>

    // null nếu ghi chú không ACTIVE hoặc không thể đánh dấu.
    suspend fun requestDelete(
        noteId: Long,
        operationId: String,
        deadlineMillis: Long
    ): PendingDeletion?

    // true chỉ khi còn trong hạn và chuyển được PENDING_DELETE -> ACTIVE.
    suspend fun undoDelete(operationId: String, nowMillis: Long): Boolean
}

interface DeleteScheduler {
    suspend fun schedule(operationId: String, delayMillis: Long)
    suspend fun cancel(operationId: String)
}
```

```kotlin
// NotesViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.util.UUID
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

private const val UNDO_WINDOW_MS = 15_000L // minh họa chính sách 15 giây

sealed interface DeleteUiEffect {
    data class OfferUndo(
        val operationId: String,
        val deadlineMillis: Long
    ) : DeleteUiEffect

    data class Message(val text: String) : DeleteUiEffect
}

class NotesViewModel(
    private val repository: NotesDeleteRepository,
    private val scheduler: DeleteScheduler
) : ViewModel() {
    val notes = repository.visibleNotes.stateIn(
        viewModelScope,
        SharingStarted.WhileSubscribed(5_000),
        emptyList()
    )

    private val effectChannel = Channel<DeleteUiEffect>(Channel.BUFFERED)
    val effects = effectChannel.receiveAsFlow()

    fun requestDelete(noteId: Long) {
        viewModelScope.launch {
            val operationId = UUID.randomUUID().toString()
            val deadline = System.currentTimeMillis() + UNDO_WINDOW_MS

            val pending = repository.requestDelete(noteId, operationId, deadline)
            if (pending == null) {
                effectChannel.send(DeleteUiEffect.Message("Không thể xóa ghi chú"))
                return@launch
            }

            // Scheduler chịu trách nhiệm lập lịch bền vững và phục hồi công việc còn thiếu.
            scheduler.schedule(operationId, UNDO_WINDOW_MS)
            effectChannel.send(
                DeleteUiEffect.OfferUndo(pending.operationId, pending.deadlineMillis)
            )
        }
    }

    fun undoDelete(operationId: String) {
        viewModelScope.launch {
            val restored = repository.undoDelete(operationId, System.currentTimeMillis())
            if (restored) {
                scheduler.cancel(operationId)
                effectChannel.send(DeleteUiEffect.Message("Đã hoàn tác"))
            } else {
                effectChannel.send(
                    DeleteUiEffect.Message("Cơ hội hoàn tác đã hết hoặc thao tác đã được xử lý")
                )
            }
        }
    }
}
```

`requestDelete` phải tạo **một `operationId` cho một ý định xóa**. Việc `UPDATE ... WHERE deletionState = 'ACTIVE'` trả `0` giúp tránh tạo hai pending delete trên cùng ghi chú nếu người dùng chạm Xóa liên tiếp. `Channel` mang **hiệu ứng một lần**; khi collector tạm dừng, effect có thể được nhận muộn hoặc mất nếu process bị hủy. Repository phải xác định hiệu lực của thao tác bằng deadline và trạng thái thực tế, không dựa vào việc Snackbar đã hiện.

**Giới hạn của mã minh họa:** lệnh đánh dấu pending trong Room và việc lập lịch WorkManager là **hai hành động khác nhau**, không phải transaction phân tán. Nếu tiến trình bị hủy giữa chúng, một pending delete có thể chưa có công việc được enqueue. Khi xây dựng sản phẩm, cần cơ chế quét/phục hồi các pending operation lúc khởi động hoặc một outbox bền vững kết hợp scheduler để bảo đảm có thể xử lý tiếp. Cần xử lý lỗi từ repository/scheduler và công khai trạng thái lỗi rõ ràng; code trên tập trung vào hợp đồng state/event.

## 8. Route Compose: hiển thị danh sách và nghe một hiệu ứng Snackbar

Composable cấp một `SnackbarHostState` ổn định cho `Scaffold`. `LaunchedEffect` thu thập effect từ ViewModel và gọi `showSnackbar()`; khi người dùng nhấn **Hoàn tác**, route phát lệnh ngược về ViewModel:

```kotlin
// NotesRoute.kt
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.IconButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.collect

@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(viewModel, snackbarHostState) {
        viewModel.effects.collect { effect ->
            when (effect) {
                is DeleteUiEffect.OfferUndo -> {
                    // Bỏ effect đến muộn; deadline ở repository vẫn là nguồn quyết định.
                    if (System.currentTimeMillis() >= effect.deadlineMillis) {
                        return@collect
                    }

                    val result = snackbarHostState.showSnackbar(
                        message = "Đã đưa ghi chú vào danh sách chờ xóa",
                        actionLabel = "Hoàn tác",
                        withDismissAction = true,
                        duration = SnackbarDuration.Long
                    )
                    if (result == SnackbarResult.ActionPerformed) {
                        viewModel.undoDelete(effect.operationId)
                    }
                }

                is DeleteUiEffect.Message -> {
                    snackbarHostState.showSnackbar(effect.text)
                }
            }
        }
    }

    Scaffold(snackbarHost = { SnackbarHost(snackbarHostState) }) { innerPadding ->
        LazyColumn(modifier = Modifier.padding(innerPadding)) {
            items(notes, key = { it.id }) { note ->
                androidx.compose.foundation.layout.Row {
                    Text(note.title, modifier = Modifier.weight(1f))
                    IconButton(onClick = { viewModel.requestDelete(note.id) }) {
                        Text("Xóa") // Demo; sản phẩm thật dùng biểu tượng + contentDescription.
                    }
                }
            }
        }
    }
}
```

Trong ứng dụng thật, dùng `Icon` với `contentDescription = "Xóa ghi chú"`, hoặc `TextButton` có nhãn hiển thị rõ ràng thay cho `IconButton { Text("Xóa") }` của demo. Nút xóa nằm cạnh mỗi ghi chú nên phải đủ vùng chạm và không bị che bởi Snackbar.

**Giới hạn khi xóa nhiều ghi chú liên tiếp:** `showSnackbar()` xếp hàng đợi; nếu người dùng xóa ba ghi chú nhanh, effect thứ ba có thể chỉ xuất hiện khi deadline đã gần hết. Đừng để mỗi Snackbar chờ lần lượt tạo “cơ hội hoàn tác ảo”. Có thể thiết kế **hoàn tác theo lô**, hiển thị một Snackbar đại diện cho thao tác mới nhất và theo dõi nhiều ID, hoặc vô hiệu hóa các thao tác xóa tiếp theo cho đến khi trạng thái hiện tại được xử lý. Nếu UI effect đến muộn, repository vẫn phải từ chối Hoàn tác đã hết hạn; muốn UX chính xác hơn, đồng bộ cơ chế hiển thị và quy tắc deadline theo một chính sách rõ ràng.

**Lưu ý accessibility:** thời gian hiển thị Snackbar có thể được hệ thống kéo dài để người dùng sử dụng công nghệ hỗ trợ. Một deadline nghiệp vụ cố định có thể hết trước khi Snackbar biến mất. Với dữ liệu quan trọng, nên ưu tiên thùng rác/khôi phục dài hạn hoặc hộp thoại xác nhận; nếu giới hạn hoàn tác ngắn là yêu cầu sản phẩm, cần thông báo thời hạn rõ và kiểm thử với TalkBack/điều hướng bàn phím.

## 9. WorkManager thực thi xóa sau khi hết thời hạn

Nếu thao tác xóa phải được đồng bộ khi ứng dụng ở nền, lưu bản ghi `PENDING_DELETE` trong Room, rồi enqueue một **OneTimeWorkRequest** để xử lý sau khoảng chờ. WorkManager có thể trì hoãn việc chạy do điều kiện hệ thống, pin, mạng hoặc lịch thực thi; `setInitialDelay(...)` là **khoảng chờ tối thiểu**, không phải giờ chạy chính xác.

Ví dụ cấu hình yêu cầu chạy khi có mạng:

```kotlin
// Đoạn trong lớp DeleteScheduler sử dụng WorkManager
val request = OneTimeWorkRequestBuilder<DeleteNoteWorker>()
    .setInputData(workDataOf("operationId" to operationId))
    .setInitialDelay(delayMillis, TimeUnit.MILLISECONDS)
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "delete-note-$operationId",
    ExistingWorkPolicy.KEEP,
    request
)
```

Các kiểu dùng ở đây thuộc `androidx.work` (`OneTimeWorkRequestBuilder`, `workDataOf`, `Constraints`, `NetworkType`, `ExistingWorkPolicy`, `WorkManager`) và `java.util.concurrent.TimeUnit`. Với xóa **chỉ trên thiết bị**, không cần ràng buộc mạng.

Khi Worker bắt đầu, quy trình dữ liệu nên là:

1. Đọc `operationId`, tải pending operation từ Room. Nếu đã `ACTIVE` do Hoàn tác hoặc đã `DELETED` thì kết thúc theo hướng **idempotent**.
2. Nếu vẫn `PENDING_DELETE` và `now < deadline`, chưa được commit; chờ/lập lịch lại. Không coi một WorkManager request chạy sớm hay một đồng hồ thay đổi là quyền xóa ngay.
3. Khi quá hạn, dùng một chuyển trạng thái **nguyên tử** như `claimExpiredDelete` để nhận quyền xử lý. Chỉ một worker/Undo được thắng.
4. Nếu cần xóa trên server, gửi yêu cầu với **operationId ổn định**, để backend chống xử lý trùng theo hợp đồng; khi chưa rõ server đã nhận/commit chưa, đối soát thay vì gửi yêu cầu mới với ID mới.
5. Khi backend xác nhận, đánh dấu `DELETED` trong Room hoặc giữ tombstone/outbox theo chính sách đồng bộ. Khi lỗi mạng tạm thời, retry phù hợp; khi lỗi vĩnh viễn, lưu trạng thái lỗi để người dùng hoặc quy trình khắc phục xử lý.

**Chú ý về retry:** nếu worker đã chuyển bản ghi sang `COMMITTING_DELETE` rồi bị dừng, lần chạy tiếp theo phải biết **tiếp tục/đối soát từ `COMMITTING_DELETE`**, không chỉ thử `claimExpiredDelete` lần nữa rồi kết luận không còn việc. Muốn hỗ trợ xử lý đúng qua process death, cần lưu cả `operationId`, trạng thái và kết quả cần thiết trong Room. Lệnh `cancelUniqueWork` chỉ có thể ngừng/làm không chạy tiếp công việc ở thiết bị; **không đảm bảo rollback request server đã gửi**. Điều kiện cập nhật có trạng thái mới là hàng rào bảo vệ chính khi Undo và Worker chạy đồng thời.

## 10. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhấn Xóa → xóa vật lý ở Room ngay, chỉ giữ bản sao trong `remember`. | Bản sao mất khi màn hình/tiến trình bị hủy, không thể hoàn tác đáng tin cậy. | Soft delete hoặc snapshot bền vững trong Room. |
| Chỉ đợi `SnackbarResult.Dismissed` rồi mới ghi dữ liệu cần xóa. | Nếu app bị hủy trước khi Snackbar kết thúc, công việc có thể không được thực thi. | Ghi pending operation + deadline và lập lịch xử lý bền vững. |
| Gọi HTTP `DELETE` ngay rồi giả định nút Hoàn tác sẽ hủy nó. | Server có thể đã commit dù client hủy request. | Dùng giai đoạn chờ trước khi đồng bộ hoặc API khôi phục/bù trừ được backend hỗ trợ. |
| Hiển thị “Đã xóa vĩnh viễn” trước khi backend xác nhận. | UI thông báo sai sự thật khi offline hoặc timeout. | Phân biệt xóa khỏi UI, chờ đồng bộ, đã xóa từ server. |
| Dùng boolean `isDeleted` trong Composable làm nguồn dữ liệu chính. | Dữ liệu UI lệch Room, khó khôi phục qua restart và khi nhiều màn hình cùng sửa. | Repository/Room là nguồn dữ liệu, Compose collect StateFlow. |
| Không kiểm tra deadline khi user nhấn Undo. | Có thể khôi phục đồng thời với worker đang commit; state mất nhất quán. | UPDATE có điều kiện `PENDING_DELETE` + deadline; worker cũng claim nguyên tử. |
| Mỗi lần worker retry xóa lại phát operation ID mới. | Backend có thể thực hiện side effect trùng hoặc không đối soát được. | Giữ ID ổn định và hợp đồng idempotency. |
| Xóa liên tục nhiều mục khiến Snackbar xếp hàng dài. | Hiển thị nút Hoàn tác khi cơ hội đã hết. | Gom thao tác theo lô, giới hạn thao tác đồng thời hoặc điều phối UI effect và deadline. |
| Snackbar không có nhãn hành động rõ ràng. | Người dùng khó biết có thể khôi phục; TalkBack khó thông báo mục đích. | Dùng “Hoàn tác”, thông điệp ngắn, vùng chạm đủ lớn và thử accessibility. |
| Lỗi `enqueue` hoặc process chết giữa ghi Room và enqueue. | Pending operation có thể không bao giờ được commit. | Quét phục hồi pending/outbox từ Room và lập lịch lại khi app khởi động hoặc Worker kiểm tra. |

## 11. Kiểm thử hành vi xóa và hoàn tác

Đừng chỉ kiểm tra rằng Snackbar hiện và nút “Hoàn tác” gọi callback. Cần kiểm thử **trạng thái ở Room, danh sách UI và phía máy chủ** để chứng minh dữ liệu đúng.

| Ca | Thao tác | Kết quả cần xác minh |
| --- | --- | --- |
| A — Xóa, hoàn tác kịp thời | Xóa một ghi chú ACTIVE, nhấn Hoàn tác khi chưa hết hạn. | Ghi chú trở về danh sách; Room trở lại ACTIVE; worker không commit xóa. |
| B — Không hoàn tác | Xóa, để hết hạn, chờ scheduler/worker chạy. | Room chuyển sang trạng thái commit/deleted; nếu có server thì xác nhận đúng khi mạng khả dụng. |
| C — Chạm Xóa hai lần | Phát hai yêu cầu xóa cùng ID nhanh liên tiếp. | Chỉ một operation được chấp nhận; không có hai pending delete cho một ghi chú. |
| D — Hoàn tác sát deadline | Tạo cuộc đua giữa callback Hoàn tác và worker claim. | Chỉ một nhánh thắng; UI báo kết quả chính xác; không tồn tại state mâu thuẫn. |
| E — Process chết sau khi đánh dấu pending | Lưu trạng thái pending, đưa app về nền, mô phỏng hệ thống thu hồi tiến trình. | Room vẫn có pending; cơ chế phục hồi lập lịch/xử lý tiếp, không phụ thuộc Snackbar còn sống. |
| F — Offline khi đến hạn | Xóa ghi chú, tắt mạng, chờ qua deadline. | Ghi chú không hiện trong danh sách; pending/committing được giữ bền, WorkManager chờ mạng và retry. |
| G — Mất phản hồi server | Server nhận DELETE và commit nhưng response bị mất. | Client không gửi thao tác mới với ID mới; retry/đối soát theo hợp đồng để tránh xử lý trùng. |
| H — Chữ lớn, TalkBack | Bật font scale lớn, TalkBack, điều hướng bằng bàn phím. | Hành động Xóa/Hoàn tác dễ nhận diện; Snackbar không che khả năng điều hướng; chính sách hết hạn không gây hiểu nhầm. |

Khi kiểm thử bằng **fake repository**, có thể mô phỏng chính xác thời điểm `undoIfPending` và `claimExpiredDelete` tranh nhau. Khi kiểm thử tích hợp với Room, cần xác minh số hàng UPDATE thực tế và danh sách quan sát qua Flow. Với backend thử nghiệm, lưu `operationId` và trạng thái server; không ghi nội dung ghi chú riêng tư vào log để phục vụ test.

### 11.1. Kiểm tra API của component độc lập

Một nút xóa trong `NoteRow` lý tưởng chỉ cần:

```kotlin
@Composable
fun NoteRow(
    title: String,
    onDeleteRequested: () -> Unit
) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(title, modifier = Modifier.weight(1f))
        TextButton(onClick = onDeleteRequested) {
            Text("Xóa")
        }
    }
}
```

Trong file thực, import `Row` và `Alignment` từ Compose Foundation/UI, `TextButton` và `Text` từ Material 3; `weight` dùng trong `RowScope`. Component này **không tự xóa dữ liệu**; nó thông báo yêu cầu. Khi cần xác nhận hoặc hoàn tác, tầng màn hình/ViewModel vẫn có quyền quyết định. Thiết kế callback giúp test component bằng cách ghi nhận số lần `onDeleteRequested` được gọi, không phải mở Room hoặc mạng.

## 12. Bài thực hành và gợi ý tự đối chiếu

**Đề bài.** Ứng dụng ghi chú Compose hiển thị danh sách từ `StateFlow` của ViewModel; Room là nguồn dữ liệu cục bộ. Người dùng nhấn Xóa trên ghi chú `id = 42`. Ứng dụng cần ẩn ghi chú ngay, cho phép Hoàn tác ngắn hạn, tiếp tục đồng bộ xóa khi có mạng và không được tạo thao tác xóa trùng khi retry.

1. Vẽ luồng từ `NoteRow(onDeleteRequested)` tới `ViewModel`, `Room`, `SnackbarHostState` và Worker; chỉ ra thành phần nào **sở hữu trạng thái** tại từng bước.
2. Đề xuất ít nhất ba trạng thái dữ liệu cho ghi chú (ví dụ `ACTIVE`, `PENDING_DELETE`, `COMMITTING_DELETE`), và mô tả điều kiện chuyển trạng thái khi Hoàn tác hoặc hết hạn.
3. Viết lệnh `showSnackbar` có `actionLabel = "Hoàn tác"`, xử lý `SnackbarResult.ActionPerformed` bằng callback tới ViewModel. Giải thích vì sao `Dismissed` không nên trực tiếp quyết định một thao tác xóa bền vững.
4. Giải thích vì sao repository cần kiểm tra `operationId`, trạng thái và deadline khi người dùng nhấn Hoàn tác, nhất là khi WorkManager bắt đầu xử lý gần đồng thời.
5. Trình bày hai kịch bản: (a) app bị hủy ngay sau khi Room ghi pending nhưng trước khi enqueue worker; (b) server đã xóa nhưng phản hồi bị mất. Nêu cơ chế khôi phục hoặc đối soát thích hợp cho từng kịch bản.
6. Đề xuất cách thay thế Snackbar ngắn nếu yêu cầu cho phép người dùng khôi phục ghi chú **sau một ngày**; mô tả dữ liệu cần giữ và cách giải thích chính sách trên UI.

**Gợi ý tự đối chiếu:**

| Yêu cầu | Kết quả kỳ vọng |
| --- | --- |
| Phân chia UI và nghiệp vụ | `NoteRow` phát sự kiện; ViewModel điều phối; repository/Room giữ trạng thái; Snackbar chỉ nhận phản hồi người dùng. |
| Hoàn tác đúng cách | Chỉ chuyển `PENDING_DELETE → ACTIVE` khi operation đúng, còn hạn, và worker chưa nhận commit. |
| Không chọn Hoàn tác | Pending vẫn ở Room; scheduler/Worker xử lý khi đến hạn, không cần Snackbar còn hoạt động. |
| Hủy đồng bộ | Hủy Worker hoặc HTTP request không mặc định hoàn tác kết quả server đã commit. |
| Process death | Pending operation và deadline được lưu bền; hệ thống phục hồi/schedule lại việc còn thiếu. |
| Retry an toàn | Dùng lại `operationId`, có idempotency/đối soát phía backend theo hợp đồng. |
| Khôi phục dài hạn | Dùng thùng rác/soft delete với chính sách lưu và API restore, thay vì chỉ tăng thời lượng Snackbar. |

**Điều cần nhớ:** Snackbar của Material 3 cung cấp **cơ hội để người dùng yêu cầu Hoàn tác**; nó không phải cơ chế bảo đảm nhất quán dữ liệu. Một luồng xóa tốt phải có ranh giới rõ: Compose hiển thị và phát sự kiện, ViewModel điều phối, Room lưu trạng thái pending, WorkManager xử lý nền và backend quyết định tác động cuối cùng trên server. Khi tách các trách nhiệm đó, thao tác xóa ghi chú vừa nhanh và dễ hiểu trên giao diện, vừa có thể phục hồi và kiểm thử đúng ngay cả khi mất mạng hoặc ứng dụng bị hủy.
