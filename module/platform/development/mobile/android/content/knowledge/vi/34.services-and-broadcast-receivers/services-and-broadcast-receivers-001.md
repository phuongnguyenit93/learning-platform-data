# Chọn coroutine, WorkManager hoặc foreground service theo yêu cầu

> **Chương:** Service và receiver  
> **Ngữ cảnh:** Ứng dụng Android phát triển bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** quản lý giao diện, **Room** lưu ghi chú, **WorkManager** đồng bộ khi mất mạng rồi có mạng trở lại. Khi cần xử lý tác vụ ngoài màn hình, câu hỏi không chỉ là “chạy trong luồng nào?” mà còn là **“tác vụ phải sống bao lâu, có cần bền vững qua process death, cần mạng hay cần tiếp tục ngay trước mắt người dùng?”**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Kotlin coroutine**, **WorkManager** và **foreground service (FGS)** theo chức năng, vòng đời, độ bền công việc và mức độ người dùng nhận biết.
2. Chọn cơ chế phù hợp cho tải dữ liệu màn hình, ghi ghi chú vào Room, đồng bộ offline-first, phát âm thanh và tác vụ chuyển dữ liệu dài.
3. Giải thích vì sao coroutine trong `viewModelScope` **không** bảo đảm hoàn tất sau khi process bị hệ thống kết thúc, và vì sao WorkManager **không** hứa chạy ngay tức thì.
4. Thiết kế luồng **Room transaction → WorkManager enqueue**, có khả năng phục hồi khi app chết giữa hai bước.
5. Cấu hình **CoroutineWorker**, constraints mạng, retry/backoff, unique work và trạng thái UI bằng Flow.
6. Nhận diện khi nào cần **foreground service có notification**, loại dịch vụ (`foregroundServiceType`) và các hạn chế theo phiên bản Android.
7. Không lạm dụng FGS cho công việc có thể hoãn, không dùng BroadcastReceiver để thực hiện tác vụ mạng dài hoặc chạy vô hạn.
8. Lập ma trận kiểm thử cho xoay màn hình, rời màn hình, force-stop, Doze, mất/kết nối lại mạng, permission, quota và thay đổi phiên tài khoản.

**Kết luận cần nhớ ngay:** Đây không phải ba “thư viện chạy nền tương đương”. **Coroutine** là cơ chế thực thi bất đồng bộ gắn với một scope; **WorkManager** quản lý công việc nền cần được lưu lịch và có thể retry; **foreground service** là một Android component cho công việc đang diễn ra, được người dùng nhận biết và đáp ứng điều kiện hệ thống. Một ứng dụng có thể **dùng coroutine bên trong Worker hoặc service**, chứ không nhất thiết chọn một trong ba theo nghĩa loại trừ hoàn toàn.

## 2. Tình huống xuyên suốt của ứng dụng sổ tay

Ứng dụng có những yêu cầu:

- **A — Gõ tìm kiếm:** khi người dùng nhập từ khóa `Room`, tìm ghi chú trong Room, chỉ hiển thị kết quả mới nhất.
- **B — Nhấn Lưu:** ghi tiêu đề/nội dung vào Room, phản hồi nhanh rằng đã lưu trên thiết bị.
- **C — Đang offline:** thao tác lưu vẫn thành công, được ghi vào hàng đợi và đồng bộ khi có mạng.
- **D — Nhấn Đồng bộ ngay:** người dùng muốn đẩy thay đổi lên sớm nếu có thể, nhưng không yêu cầu chạy liên tục ngay lúc thiết bị không đáp ứng điều kiện.
- **E — Nghe bài ghi âm:** người dùng chủ động phát audio và muốn tiếp tục nghe khi chuyển sang app khác.
- **F — Xuất tệp lớn:** người dùng bắt đầu một lần chuyển dữ liệu đáng kể và muốn theo dõi tiến độ/hủy.
- **G — Nhận sự kiện mạng/khởi động:** hệ thống đánh thức ứng dụng qua receiver phù hợp; app cần quyết định việc nào phải hoãn và lên lịch.

### 2.1. Chọn nhanh theo từng yêu cầu

| Yêu cầu | Cơ chế chính | Vì sao? |
| --- | --- | --- |
| A. Tìm kiếm Room khi màn hình mở | **Coroutine/Flow trong ViewModel** | Kết quả gắn vòng đời màn hình; khi rời màn hình có thể hủy. |
| B. Ghi local ngắn vào Room | **Coroutine ở repository/ViewModel**, transaction Room | Cần commit nhanh và phản hồi chính xác; nếu cần chống mất thao tác, không báo đã lưu trước commit. |
| C. Gửi outbox khi có mạng | **WorkManager + Room outbox** | Có ràng buộc mạng, retry và tồn tại qua việc app không còn foreground. |
| D. Người dùng bấm Đồng bộ ngay | **WorkManager**, có thể yêu cầu expedited nếu đủ điều kiện | Độ ưu tiên tăng nhưng vẫn chịu quota/điều kiện; không dùng FGS chỉ để “chạy nhanh hơn”. |
| E. Phát media liên tục | **Media3/MediaSessionService hoặc FGS loại mediaPlayback** | Tác vụ kéo dài, user-visible, có notification/media controls. |
| F. Truyền dữ liệu lớn do người dùng khởi phát | **Cân nhắc user-initiated data transfer job (UIDT)**, DownloadManager hoặc giải pháp phù hợp; đôi khi FGS | Không mặc định mọi transfer dài là FGS; phụ thuộc API, chính sách nền, nhu cầu giám sát/hủy. |
| G. Nhận broadcast ngắn | **BroadcastReceiver xử lý nhanh**, hoặc enqueue WorkManager | Receiver không phải nơi chạy HTTP/loop dài; chú ý giới hạn broadcast nền. |

### 2.2. Sơ đồ quyết định thực dụng

~~~text
Bạn có một công việc trên Android
            │
            ▼
Công việc chỉ hữu ích trong vòng đời màn hình/interaction?
            ├── Có → coroutine trong lifecycle-aware scope
            │         (viewModelScope / lifecycleScope)
            │
            └── Không
                 │
                 ▼
Có cần tiếp tục/khôi phục khi UI đóng hoặc process bị kill?
                 ├── Không → coroutine trong scope được quản lý phù hợp
                 │
                 └── Có
                      │
                      ▼
Có thể hoãn, chạy khi đủ điều kiện, cần retry?
                      ├── Có → WorkManager
                      │           + Room nếu cần snapshot/dữ liệu bền
                      │
                      └── Không: đang diễn ra, người dùng nhận biết
                               │
                               ▼
Có use case FGS được nền tảng/chính sách cho phép?
                      ├── Có → foreground service đúng loại
                      │         + notification, stop/cancel đúng
                      └── Không → xem API chuyên biệt
                                 (media, UIDT, DownloadManager,
                                  exact alarm/location, v.v.)
~~~

**Sơ đồ trên là gợi ý lựa chọn**, không thay cho điều kiện bắt buộc của Android theo API level, loại dịch vụ và trạng thái app. Ví dụ một lần chuyển dữ liệu do người dùng yêu cầu có thể phù hợp UIDT trên phiên bản hỗ trợ hơn là FGS, dù người dùng thấy tác vụ đang chạy.

## 3. Ba cơ chế: so sánh không nhầm khái niệm

| Tiêu chí | Coroutine theo scope | WorkManager | Foreground service |
| --- | --- | --- | --- |
| Bản chất | Kotlin concurrency/cancellation primitive. | Jetpack scheduler cho công việc nền **deferrable, persistent**. | Android component chạy công việc user-visible đang diễn ra. |
| Gắn với UI | Thường gắn `viewModelScope` hoặc `lifecycleScope`. | Không phụ thuộc màn hình; Worker riêng. | Có thể tiếp tục khi Activity không hiển thị, nếu đáp ứng quy tắc hệ thống. |
| Sau rotation | ViewModel scope còn nếu ViewModel được giữ. | Lịch work còn. | Service có vòng đời riêng, không gắn Activity. |
| Sau process death | Coroutine đang chạy mất; chỉ dữ liệu đã commit còn. | Work được persist và hệ thống có thể chạy lại theo chính sách. | Process/service có thể bị dừng; không mặc định restart tức thì, cần chính sách thích hợp. |
| Sau force-stop của người dùng | Không chạy. | Bị chặn trong khi app ở trạng thái force-stopped; không bảo đảm tự tiếp tục trước khi có điều kiện khôi phục. | Bị dừng/chặn theo hệ thống. |
| Ràng buộc mạng/pin | Tự xử lý bằng code. | Constraints, retry, backoff. | Tự xử lý; không thay thế cơ chế quota/permissions. |
| Yêu cầu notification | Không do coroutine tự yêu cầu. | Thường không cần; long-running/foreground worker có quy tắc riêng. | Phải có notification và foreground service type phù hợp. |
| Khi nên hủy | Rời scope hoặc user hủy. | Theo chính sách/cancel work; quản lý trạng thái và retry. | Người dùng dừng, công việc kết thúc hoặc điều kiện hệ thống; phải `stopSelf`/giải phóng tài nguyên. |
| Bảo đảm chính | Structured concurrency trong scope. | Lịch công việc bền vững và thử lại có điều kiện. | Thực thi tác vụ user-visible có mức ưu tiên phù hợp khi hợp lệ. |
| Không tự bảo đảm | Persist công việc, giao dịch remote. | Chạy tức thì, exactly-once HTTP, không bị quota. | Không bị kill, chạy vô hạn, được phép start từ mọi trạng thái. |

**Hệ quả thiết kế:** Không có giải pháp nào tự bảo đảm HTTP được thực hiện đúng một lần. Nếu gửi dữ liệu quan trọng, cần **operationId/idempotency contract** và trạng thái Room bền vững để đối soát retry.

## 4. Coroutine: dùng khi thao tác thuộc vòng đời của một scope

Coroutine thích hợp cho:

- Lấy dữ liệu và hiển thị lên màn hình đang mở.
- Xử lý `Flow` từ Room và state UI.
- Validate form, xử lý click, tìm kiếm có debounce và `collectLatest`.
- Ghi database cục bộ bằng hàm `suspend` rồi hiển thị kết quả commit.
- Thực thi phần xử lý bất đồng bộ **bên trong Worker/service**.

### 4.1. `viewModelScope` gắn công việc với ViewModel

~~~kotlin
package com.example.notes

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class EditorState(
    val text: String = "",
    val saving: Boolean = false,
    val message: String = ""
)

interface NoteLocalRepository {
    /** Chỉ hoàn tất khi Room đã commit hoặc ném lỗi. */
    suspend fun saveDraft(noteId: String, body: String)
}

class EditorViewModel(
    private val noteId: String,
    private val repository: NoteLocalRepository
) : ViewModel() {
    private val _state = MutableStateFlow(EditorState())
    val state: StateFlow<EditorState> = _state.asStateFlow()

    fun updateText(value: String) {
        _state.value = _state.value.copy(text = value)
    }

    fun save() {
        if (_state.value.saving) return

        val snapshot = _state.value.text
        _state.value = _state.value.copy(saving = true)

        viewModelScope.launch {
            try {
                repository.saveDraft(noteId, snapshot)
                _state.value = _state.value.copy(
                    saving = false,
                    message = "Đã lưu trên thiết bị."
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _state.value = _state.value.copy(
                    saving = false,
                    message = "Không lưu được. Hãy thử lại."
                )
            }
        }
    }
}
~~~

Trong ví dụ, **chỉ sau khi `saveDraft` hoàn tất thành công** mới báo đã lưu. Dòng đó không nói server đã đồng bộ. `viewModelScope` bị hủy khi ViewModel được clear; **không** hứa một lần Lưu đang chạy sẽ tiếp tục sau khi process chết.

Nếu sản phẩm yêu cầu một lần Lưu vẫn phải hoàn tất sau khi màn hình đóng, cần **coordinator/repository có vòng đời được quản lý** hoặc chiến lược lưu nháp khác. Dù chọn cách nào, không báo “đã lưu” trước local commit; không lấy `GlobalScope.launch` làm cách tạo durability.

### 4.2. Compose đọc StateFlow theo vòng đời

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun EditorScreen(vm: EditorViewModel) {
    val ui by vm.state.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = ui.text,
            onValueChange = vm::updateText,
            label = { Text("Nội dung ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = vm::save,
            enabled = !ui.saving
        ) {
            Text(if (ui.saving) "Đang lưu..." else "Lưu")
        }
        Text(ui.message)
    }
}
~~~

**Không gọi `vm.save()` trực tiếp trong thân composable**: recomposition có thể lặp thao tác. Chỉ gọi từ sự kiện như `Button.onClick`, một intent được quản lý hoặc chính sách autosave được thiết kế cụ thể.

### 4.3. `collectLatest`, `debounce` và tìm kiếm

~~~kotlin
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch

@OptIn(FlowPreview::class)
fun observeSearch(
    scope: kotlinx.coroutines.CoroutineScope,
    queries: MutableStateFlow<String>,
    onSearch: suspend (String) -> Unit
) {
    scope.launch {
        queries
            .debounce(300L)
            .distinctUntilChanged()
            .collectLatest { term ->
                onSearch(term)
            }
    }
}
~~~

Nếu người dùng gõ thêm ký tự, `collectLatest` hủy khối xử lý kết quả cũ và xử lý truy vấn mới theo khả năng cooperative cancellation của các hàm suspend. **Đó là hành vi mong muốn cho search UI**, nhưng có thể rất sai khi áp dụng cho một operation đã gửi server có side effect. Không dùng việc hủy coroutine như bằng chứng backend đã hủy yêu cầu.

### 4.4. Chọn dispatcher đúng

- **Room suspend DAO**: Room quản lý executor/dispatcher cho thao tác database; không cần bật `allowMainThreadQueries()`.
- **Blocking file I/O/JCA mã hóa lớn**: `withContext(Dispatchers.IO)` hoặc dispatcher chuyên dụng.
- **CPU-bound xử lý nặng**: cân nhắc `Dispatchers.Default`, nhưng kiểm soát CPU, bộ nhớ và cancellation.
- **UI state/Compose**: cập nhật từ `viewModelScope` theo mô hình flow; không dùng `runBlocking` trên main thread.

**Coroutine không tương đương thread mới.** `launch` có thể bắt đầu ở Main dispatcher; gọi trực tiếp một hàm blocking dài trong đó vẫn có thể làm đóng băng UI.

## 5. WorkManager: công việc cần giữ lịch và thử lại

Chọn **WorkManager** khi công việc có thể bị trì hoãn nhưng vẫn cần được thực hiện khi đủ điều kiện, ngay cả khi người dùng đã rời màn hình hoặc tiến trình ứng dụng bị kết thúc thông thường. Ví dụ:

- Gửi các thao tác ghi chú đã lưu trong Room khi có mạng.
- Tải metadata định kỳ không đòi hỏi thời điểm chính xác tuyệt đối.
- Làm sạch dữ liệu/chuẩn bị bản sao theo chính sách, không cần hoàn thành ngay tại thời điểm bấm.
- Thử lại một công việc quan trọng sau lỗi mạng tạm thời.

**WorkManager là scheduler, không phải cơ sở dữ liệu nghiệp vụ.** WorkRequest có thể được lưu bền và chạy lại, nhưng nội dung nghiệp vụ cần được bảo vệ trong Room/DB/file tương ứng. Không nên nhét toàn bộ ghi chú lớn, tệp, bearer token hay secret vào `Data` của WorkManager.

### 5.1. Điều kiện mạng và retry

~~~text
Room đã commit thao tác PENDING
             │
             ▼
WorkManager nhận OneTimeWorkRequest
             │
             ├── Không có mạng → WAIT
             │
             └── Có kết nối đáp ứng constraint
                        │
                        ▼
                   CoroutineWorker
                        │
                        ├── Thành công → Result.success()
                        ├── Lỗi tạm thời → Result.retry()
                        └── Lỗi không thể retry → Result.failure()
~~~

**NetworkType.CONNECTED không bảo đảm Internet thực sự hoạt động** hoặc server đích đang truy cập được. Worker phải bắt `IOException`, timeout, HTTP 429/5xx theo contract, đưa ra giới hạn thử lại và tôn trọng thông tin `Retry-After` khi API cung cấp.

**WorkManager không bảo đảm chạy ngay**. Doze, App Standby, điều kiện nguồn/mạng, hạn mức của hệ điều hành và chính sách ứng dụng có thể làm trì hoãn công việc. Periodic work cũng không phải cron có thời điểm chính xác từng phút.

### 5.2. Dependency và AndroidManifest

Ở mức module ứng dụng, cần bộ thư viện WorkManager tương thích phiên bản Android/Kotlin đang dùng, ví dụ:

~~~kotlin
dependencies {
    // Ký hiệu: thay <work-version> bằng phiên bản tương thích
    // mà dự án đã kiểm tra từ Android Developers.
    implementation("androidx.work:work-runtime-ktx:<work-version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<lifecycle-version>")
    implementation("androidx.room:room-runtime:<room-version>")
    implementation("androidx.room:room-ktx:<room-version>")
}
~~~

Nếu dùng Room compiler qua KSP, thêm plugin/dependency KSP tương thích; những ký hiệu version trên là **placeholder minh họa**, không dùng nguyên văn làm dependency production. Với Hilt Worker cần các dependency và WorkerFactory riêng.

### 5.3. Scheduler cho đồng bộ ghi chú

~~~kotlin
package com.example.notes.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class NotebookSyncScheduler(
    private val context: Context
) {
    fun requestSync(accountId: String) {
        require(accountId.isNotBlank())

        val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
            .setInputData(workDataOf("accountId" to accountId))
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30L,
                TimeUnit.SECONDS
            )
            .addTag("notes-sync")
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "sync-outbox-" + accountId,
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
~~~

**Tại sao dùng APPEND_OR_REPLACE trong ví dụ?** Giả sử Worker cũ vừa đọc thấy hàng đợi rỗng nhưng vẫn còn trạng thái RUNNING; một thao tác mới được commit và enqueue. Nếu dùng `KEEP` một cách đơn giản, yêu cầu mới có thể bị bỏ qua đúng thời điểm đó. `APPEND_OR_REPLACE` đưa thêm một lượt chạy sau lượt hiện tại, để quét lại outbox. Tuy nhiên, nó có thể tạo **chuỗi WorkRequest dài** nếu người dùng lưu hàng trăm lần. Với sản phẩm có autosave, cần đo/điều tiết wake-up, dùng batching và reconciliation đáng tin cậy. **Không bỏ outbox chỉ để giảm WorkRequests.**

**Tách account scope:** unique work name nên gắn phạm vi account/tenant để không lấy công việc của tài khoản A đưa vào cùng một chuỗi work của B. `accountId` trong WorkData chỉ là định danh dùng tra cứu, **không phải bằng chứng đăng nhập**. Worker vẫn phải xác thực account và credential trước khi gửi.

### 5.4. CoroutineWorker và dependency injection

Worker nên đọc operation đã được lưu từ Room, gửi đúng snapshot qua API và cập nhật ACK sau xác nhận. Bài này dùng một interface để nhấn mạnh ranh giới:

~~~kotlin
package com.example.notes.sync

sealed interface SyncBatchResult {
    data object Done : SyncBatchResult
    data object TemporaryFailure : SyncBatchResult
    data object NeedsAttention : SyncBatchResult
}

interface SyncRepository {
    suspend fun flushPending(accountId: String): SyncBatchResult
}
~~~

Nếu dùng **Hilt Worker**:

~~~kotlin
package com.example.notes.sync

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException
import kotlinx.coroutines.CancellationException

@HiltWorker
class SyncNotesWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val repository: SyncRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        return try {
            when (repository.flushPending(accountId)) {
                SyncBatchResult.Done -> Result.success()
                SyncBatchResult.TemporaryFailure -> Result.retry()
                SyncBatchResult.NeedsAttention -> Result.failure()
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
~~~

**Để chạy được mẫu Hilt:** cấu hình Hilt, `hilt-work`, compiler và WorkManager `Configuration.Provider`/WorkerFactory theo tài liệu phiên bản dự án; bind `SyncRepository` vào DI. Nếu không dùng Hilt, cần **WorkerFactory tùy chỉnh** hoặc triển khai Worker chỉ với constructor mặc định và một application-scoped dependency container. **Không để WorkManager mặc định tự suy ra `repository` từ constructor có thêm tham số.**

**Quan trọng:** `Result.failure()` chỉ kết thúc WorkRequest, không tự xóa những operation Room đang bị BLOCKED. Repository cần lưu lại dữ liệu chưa được xác nhận, để người dùng khắc phục lỗi và yêu cầu reconcile; `Result.retry()` không nên dùng vô hạn với lỗi xác thực hoặc payload không hợp lệ.

### 5.5. Bền vững về lịch khác bền vững về dữ liệu

Trong ứng dụng offline-first, một lần người dùng bấm **Lưu** tạo hai sự kiện:

1. **Local commit:** ghi chú và bản ghi outbox PENDING tồn tại trong Room.
2. **Schedule:** yêu cầu WorkManager xử lý các bản ghi outbox.

WorkManager và Room có cơ sở dữ liệu/quy trình commit riêng; **không thể giả định một giao dịch nguyên tử chung cho cả hai**. Nếu process chết sau khi Room commit nhưng trước khi enqueue, outbox vẫn phải được phát hiện khi khởi động lại hoặc qua một cơ chế reconcile đã được thiết kế.

## 6. Transactional outbox: nối coroutine với WorkManager

Nếu ứng dụng gửi API trước khi lưu Room, người dùng đang offline có nguy cơ mất thao tác. Nếu ghi note mới và outbox ở hai transaction riêng, app có thể chết giữa hai lần ghi. Cách đúng là **local-first + transaction**:

~~~text
Compose Button "Lưu"
         │
         ▼
ViewModel coroutine
         │
         ▼
Repository tạo operationId + snapshot
         │
         ▼
Room.withTransaction
    ├── UPSERT notes(noteId, nội dung mới, PENDING)
    └── INSERT outbox(operationId, accountId, snapshot, PENDING)
         │
         ▼
COMMIT thành công
         │
         ▼
Scheduler.requestSync(accountId)
         │
         ▼
WorkManager chờ điều kiện → Worker đọc outbox → HTTP
         │
         ├── Network timeout → retry cùng operationId/payload
         └── Server ACK → cập nhật/xóa outbox trong Room transaction
~~~

### 6.1. Entity tối giản cho ghi chú và outbox

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val body: String,
    val syncStatus: String = "PENDING"
)

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(value = ["operationId"], unique = true),
        Index(value = ["accountId", "localSequence"])
    ]
)
data class OutboxEntity(
    @PrimaryKey(autoGenerate = true)
    val localSequence: Long = 0L,
    val operationId: String,
    val accountId: String,
    val noteId: String,
    val bodySnapshot: String,
    val state: String = "PENDING"
)
~~~

Trong sản phẩm thật, bảo vệ payload nhạy cảm (ví dụ mã hóa khi lưu), quản lý schema/migration, xóa/tombstone, version/conflict và thứ tự operation theo từng ghi chú. Đừng dùng cột outbox `bodySnapshot` plaintext nếu ghi chú yêu cầu bảo mật at-rest.

### 6.2. DAO và Repository commit trước enqueue

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Upsert
import androidx.room.RoomDatabase
import androidx.room.withTransaction
import java.util.UUID

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(item: OutboxEntity)

    @androidx.room.Query(
        "SELECT COUNT(*) FROM note_outbox " +
            "WHERE accountId = :accountId AND state = 'PENDING'"
    )
    suspend fun countPending(accountId: String): Int
}

class NotebookRepository(
    private val db: RoomDatabase,
    private val notes: NoteDao,
    private val outbox: OutboxDao,
    private val scheduler: NotebookSyncScheduler
) {
    suspend fun saveOffline(
        accountId: String,
        noteId: String,
        body: String
    ): String {
        val operationId = UUID.randomUUID().toString()
        db.withTransaction {
            notes.upsert(
                NoteEntity(accountId, noteId, body, "PENDING")
            )
            outbox.insert(
                OutboxEntity(
                    operationId = operationId,
                    accountId = accountId,
                    noteId = noteId,
                    bodySnapshot = body
                )
            )
        }

        // Không đưa scheduler vào cùng Room transaction.
        // Cần reconcile nếu enqueue thất bại hoặc process chết ở đây.
        scheduler.requestSync(accountId)
        return operationId
    }

    suspend fun reconcile(accountId: String) {
        if (outbox.countPending(accountId) > 0) {
            scheduler.requestSync(accountId)
        }
    }
}
~~~

**Chú ý về API ví dụ:** `db` phải là RoomDatabase chứa chính hai DAO được inject. Nếu `scheduler.requestSync()` ném lỗi sau commit, UI **không nên báo rằng ghi chú chưa được lưu** vì dữ liệu đã bền vững trong Room. Production nên tách **receipt local commit** và **schedule result** (hoặc bắt lỗi enqueue riêng), hiển thị “Đã lưu trên thiết bị; đồng bộ sẽ được thử lại” và chạy reconcile phù hợp. Nếu coroutine bị hủy sau commit, outbox vẫn còn, nên reconciliation là thành phần bắt buộc của độ tin cậy.

### 6.3. Trường hợp server đã xử lý nhưng response bị mất

~~~text
Worker gửi operationId = op-77, snapshot = "Học Compose"
             │
             ▼
Server commit thành công → response bị mất
             │
             ▼
Worker thấy IOException/timeout → không xóa outbox
             │
             ▼
WorkManager retry op-77 + CÙNG snapshot
             │
             ▼
Server nhận diện operationId đã xử lý → replay kết quả
             │
             ▼
Worker ACK local, không tạo side effect hai lần
~~~

**WorkManager chỉ cung cấp at-least-once-style retry khi công việc được thực thi và điều kiện cho phép; nó không biến POST thường thành exactly-once.** Backend phải hỗ trợ idempotency/đối soát theo contract, còn Repository cần giữ operationId và payload bất biến qua các lần retry.

## 7. Foreground service: công việc đang diễn ra, được người dùng nhận biết

**Foreground service (FGS)** là một Android `Service` đáp ứng các điều kiện hệ thống để thực hiện công việc có tính tiếp diễn và quan trọng với người dùng khi app không còn hiển thị giao diện. Một FGS phải cung cấp **notification** và khai báo **loại dịch vụ** phù hợp. Nó **không** cho phép ứng dụng vô hạn định phớt lờ giới hạn chạy nền của Android.

### 7.1. Những trường hợp thường liên quan tới FGS

- Người dùng đang **phát audio** và muốn tiếp tục nghe khi tắt màn hình/chuyển app.
- Người dùng chủ động **ghi âm** bằng microphone với quyền và điều kiện khởi chạy thích hợp.
- Một phiên **định vị/navigation** thực sự đang diễn ra, có quyền vị trí và lý do sử dụng foreground service rõ ràng.
- Một số tác vụ **truyền dữ liệu do người dùng trực tiếp khởi phát** được hệ điều hành/chính sách cho phép, sau khi xem xét API chuyên biệt.

**Không nên chọn FGS** chỉ vì một request HTTP mất vài giây, muốn vượt quota WorkManager, muốn chạy polling mỗi phút hoặc muốn nhận broadcast liên tục. Những nhu cầu này thường phải được thiết kế lại bằng API phù hợp hơn.

### 7.2. Các nghĩa khác nhau của “foreground”

| Khái niệm | Ý nghĩa |
| --- | --- |
| Activity đang foreground | Người dùng đang nhìn/tương tác trực tiếp với màn hình ứng dụng. |
| Foreground service | Service có trạng thái foreground/notification theo quy tắc Android; Activity có thể không hiển thị. |
| Foreground worker trong WorkManager | Worker được nâng mức ưu tiên bằng cơ chế foreground/notification khi công việc dài cần như vậy, **nhưng vẫn chịu chính sách WorkManager và hệ điều hành**. |
| App process ưu tiên cao hơn | Chi tiết quản lý tiến trình của Android, không phải cam kết bất tử hoặc quyền chạy không giới hạn. |

**Đừng đánh đồng** “đưa `Service` lên foreground” với “ứng dụng đang ở màn hình chính”. FGS không cho phép app tự ý hiển thị Activity từ background, và Android có các hạn chế riêng với khởi chạy FGS khi app không đang foreground.

## 8. Quy định FGS cần kiểm tra theo Android version

Các thay đổi quan trọng mà lập trình viên Android hiện đại phải kiểm tra:

| Phiên bản / điều kiện | Tác động đến thiết kế |
| --- | --- |
| **Android 8.0 (API 26+)** | Giới hạn background service; khi gọi `startForegroundService()`, service phải chuyển thành foreground với notification trong thời gian ngắn theo quy tắc hệ thống. |
| **Android 9 (API 28+)** | Ứng dụng dùng FGS cần quyền `FOREGROUND_SERVICE`. |
| **Android 12 (API 31+)** | Bị hạn chế khởi chạy foreground service từ background; chỉ một số ngoại lệ được phép. Có thể ném `ForegroundServiceStartNotAllowedException`. |
| **Android 13 (API 33+)** | Quyền thông báo runtime `POST_NOTIFICATIONS` ảnh hưởng việc hiển thị notification; việc không được cấp quyền không đồng nghĩa được bỏ yêu cầu notification của FGS. |
| **Android 14 (API 34+ khi target phù hợp)** | Phải chỉ định `foregroundServiceType`, khai báo quyền FGS tương ứng với loại và đáp ứng điều kiện/permission runtime thích hợp. Loại `microphone`, `camera`, `location` có quy tắc nhạy cảm với quyền “while-in-use”. |
| **Android 15+** | Một số loại như `dataSync` và `mediaProcessing` có giới hạn tổng thời gian nền; thêm hạn chế khởi chạy từ `BOOT_COMPLETED` đối với một số loại FGS. |
| **Android 16+** | Kiểm tra quota công việc `JobScheduler`/WorkManager, kể cả trường hợp long-running worker được chạy foreground; không dùng foreground worker để mặc định né quota. |

**Chú ý:** Chi tiết giới hạn còn phụ thuộc **targetSdkVersion, loại FGS, quyền đã cấp, trạng thái ứng dụng và bản Android thực tế**. Trước khi triển khai phải đối chiếu tài liệu nền tảng cho API mục tiêu. Không viết một nhánh `if (SDK_INT >= 26)` rồi tuyên bố đã đáp ứng mọi giới hạn Android 12–16.

### 8.1. Foreground service type là bắt buộc ở use case thích hợp

Các loại quen thuộc gồm `mediaPlayback`, `microphone`, `location`, `camera`, `connectedDevice`, `dataSync`, `mediaProcessing` và những loại chuyên biệt khác. Chọn loại theo **hoạt động thực tế** mà người dùng được thông báo và theo quy tắc Android/Google Play.

**Không khai báo `specialUse` như lối thoát chung** cho mọi công việc không khớp một loại. Một loại đặc biệt có yêu cầu khai báo, giải thích và điều kiện đánh giá riêng, và có thể không phù hợp với công việc nền thông thường.

### 8.2. Không khởi động FGS tùy tiện từ receiver

Một `BroadcastReceiver` nhận `BOOT_COMPLETED` hoặc sự kiện mạng không mặc nhiên được quyền tạo mọi loại FGS. Android có hạn chế **background start**, **while-in-use permission** và quy tắc riêng đối với khởi động từ boot.

Nếu công việc có thể trì hoãn và chỉ cần gửi khi đủ điều kiện, **WorkManager** thường phù hợp hơn. Cần dùng FGS từ một ngoại lệ hợp lệ thì phải kiểm tra đúng loại, quyền, target/API và điều kiện exemption; không coi một broadcast như “quyền chạy nền vô hạn”.

### 8.3. Android 13: notification runtime permission

Với ứng dụng target Android 13+, việc đăng notification thông thường thường yêu cầu `POST_NOTIFICATIONS` runtime permission. Foreground service **vẫn phải cung cấp notification** theo hợp đồng FGS, kể cả khi người dùng từ chối quyền thông báo; cách notification hiện diện có thể khác giữa notification drawer và các vùng UI hệ thống.

**Không** hiểu “người dùng tắt notification” là lý do có thể bỏ `startForeground`, giấu trạng thái chạy dài hoặc tiếp tục hoạt động không thể dừng.

## 9. Ví dụ FGS đúng mục đích: người dùng phát audio và rời ứng dụng

Trong sổ tay học tập, giả sử mỗi ghi chú có một đoạn **audio mẫu được đóng gói trong ứng dụng**. Người dùng bấm **Phát bài nghe**, muốn âm thanh tiếp tục khi chuyển sang app khác. Đây là use case phù hợp để nghiên cứu một media playback service.

**Khuyến nghị production:** ứng dụng media nên xem xét **Jetpack Media3 + MediaSessionService** để tích hợp transport controls, audio focus, notification, session và các thiết bị/phụ kiện. Ví dụ dưới đây dùng `Service + MediaPlayer` tối giản nhằm làm rõ **vòng đời FGS**, không phải bản triển khai media player production hoàn chỉnh.

### 9.1. Manifest và permissions

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE" />

    <!-- Android 14+ khi dùng foreground service type mediaPlayback. -->
    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />

    <!-- Xử lý runtime permission khi target Android 13+ thích hợp. -->
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application>
        <service
            android:name=".playback.AudioPlaybackService"
            android:exported="false"
            android:foregroundServiceType="mediaPlayback" />
    </application>
</manifest>
~~~

Đây là **đoạn manifest chuyên đề**, cần ghép vào Manifest thực của app (không ghi đè các thành phần khác). Với ứng dụng API 34+ phải khai báo đúng quyền FGS type. Nếu sử dụng **microphone/location/camera** thay vì media playback, không thể dùng permission/type của `mediaPlayback` để thay thế quyền/điều kiện chuyên biệt.

### 9.2. Service với notification và thao tác dừng

~~~kotlin
package com.example.notes.playback

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.MediaPlayer
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import com.example.notes.R

class AudioPlaybackService : Service() {
    companion object {
        const val ACTION_PLAY = "com.example.notes.PLAY_AUDIO"
        const val ACTION_STOP = "com.example.notes.STOP_AUDIO"
        private const val CHANNEL_ID = "audio_playback"
        private const val NOTIFICATION_ID = 1001
    }

    private var player: MediaPlayer? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        when (intent?.action) {
            ACTION_PLAY -> {
                // Chuyển foreground nhanh trước khi khởi động công việc dài.
                createNotificationChannel()
                promoteToForeground()
                startBundledAudio()
            }

            ACTION_STOP -> {
                stopPlaybackAndService()
            }

            else -> stopSelf(startId)
        }
        return START_NOT_STICKY
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Đang phát bài nghe",
                NotificationManager.IMPORTANCE_LOW
            )
            getSystemService(NotificationManager::class.java)
                .createNotificationChannel(channel)
        }
    }

    private fun createNotification(): Notification {
        val stopIntent = Intent(
            this, AudioPlaybackService::class.java
        ).setAction(ACTION_STOP)

        val stopAction = PendingIntent.getService(
            this,
            0,
            stopIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle("Sổ tay đang phát âm thanh")
            .setContentText("Chạm Dừng khi muốn kết thúc.")
            .setOngoing(true)
            .addAction(
                android.R.drawable.ic_media_pause,
                "Dừng",
                stopAction
            )
            .build()
    }

    private fun promoteToForeground() {
        val type = if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
        ) {
            ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
        } else {
            0
        }
        ServiceCompat.startForeground(
            this,
            NOTIFICATION_ID,
            createNotification(),
            type
        )
    }

    private fun startBundledAudio() {
        player?.release()
        // Bạn cần thêm res/raw/sample_audio.mp3 vào dự án thực tế.
        val created = MediaPlayer.create(this, R.raw.sample_audio)
        if (created == null) {
            stopPlaybackAndService()
            return
        }
        player = created
        created.setOnCompletionListener {
            stopPlaybackAndService()
        }
        created.start()
    }

    private fun stopPlaybackAndService() {
        player?.release()
        player = null
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onDestroy() {
        player?.release()
        player = null
        super.onDestroy()
    }
}
~~~

**Cần chuẩn bị:** Một tài nguyên audio mẫu do bạn sở hữu/quyền sử dụng tại `res/raw/sample_audio.mp3`, dependency AndroidX Core phù hợp và Manifest trong mục 9.1. Không gọi mẫu này như code “chạy ngay” nếu chưa bổ sung tài nguyên. `MediaPlayer.create` tải tài nguyên đóng gói nhanh để minh họa; media player production nên quản lý audio focus, noisy audio, interruption, media session, error callbacks và không thực hiện I/O dài trên main thread của `Service`.

**Điều được minh họa:** service tạo notification channel, chuyển foreground sớm, bắt đầu một tác vụ user-visible, cung cấp nút **Dừng**, giải phóng `MediaPlayer` và tự kết thúc khi phát xong. `START_NOT_STICKY` cố ý không yêu cầu tự restart service sau khi process bị kill; ứng dụng không mặc định giả vờ audio vẫn đang phát.

### 9.3. Bắt đầu service từ hành động foreground của người dùng

~~~kotlin
import android.content.Context
import android.content.Intent
import androidx.core.content.ContextCompat
import com.example.notes.playback.AudioPlaybackService

fun startAudioFromVisibleScreen(context: Context) {
    val intent = Intent(
        context,
        AudioPlaybackService::class.java
    ).setAction(AudioPlaybackService.ACTION_PLAY)

    // Chỉ gọi khi app có quyền start FGS theo trạng thái hiện tại.
    ContextCompat.startForegroundService(context, intent)
}
~~~

Trong Compose:

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun AudioPlayButton() {
    val context = LocalContext.current
    Button(
        onClick = {
            startAudioFromVisibleScreen(context)
        }
    ) {
        Text("Phát bài nghe")
    }
}
~~~

**Không khởi chạy trong thân composable**: phải là một hành động đã được người dùng yêu cầu, không phải side effect lặp sau recomposition. Khi Android hạn chế background start, lời gọi có thể ném ngoại lệ hoặc bị từ chối; giao diện cần xử lý lỗi có kiểm soát, không âm thầm dùng `startService` từ background làm đường vòng.

### 9.4. Service vẫn chạy `onStartCommand` trên main thread

`Service` **không tạo một worker thread riêng** chỉ vì là service. Callback `onCreate`/`onStartCommand` chạy trên main thread mặc định. Nếu công việc bên trong dài hoặc blocking, hãy dùng coroutine scope do service sở hữu và hủy ở `onDestroy()`, hoặc dùng API media/background chuyên biệt.

Một service có thể sử dụng coroutine:

~~~kotlin
private val serviceJob = kotlinx.coroutines.SupervisorJob()
private val serviceScope = kotlinx.coroutines.CoroutineScope(
    serviceJob + kotlinx.coroutines.Dispatchers.IO
)

// Trong onDestroy của service:
serviceJob.cancel()
~~~

**Đây chỉ là đoạn minh họa scope**, không phải một service hoàn chỉnh; khai báo trong lớp service có import/cancellation đúng. `serviceScope` cho phép hủy các job khi service dừng, **không** biến coroutine thành durable work sau process death.

## 10. Công việc dài: foreground worker, FGS và API chuyển dữ liệu chuyên biệt

Một lỗi tư duy thường gặp: **“Tệp lớn thì cứ bật foreground service.”** Trên Android hiện đại, bạn phải xét **ai khởi phát**, **có yêu cầu bắt đầu ngay hay không**, **người dùng có theo dõi tiến độ/hủy không**, **tác vụ có thể hoãn** và **API level**.

### 10.1. WorkManager long-running worker

WorkManager hỗ trợ **long-running worker** có thể chuyển sang foreground bằng `setForeground` và `ForegroundInfo`. Tuy nhiên:

- Dù dùng notification, nó vẫn là một WorkManager task, phải tuân theo điều kiện và giới hạn nền.
- Khi được nâng foreground, WorkManager sử dụng cơ chế foreground service bên dưới ở những phiên bản liên quan; cần khai báo service type, permissions và notification phù hợp.
- Quota `JobScheduler`/WorkManager vẫn có thể ảnh hưởng; đặc biệt phải kiểm tra Android 16+ cho công việc dài.
- Không dùng một Worker dài vô hạn để giữ connection socket liên tục hoặc stream media thay cho Media3/Service phù hợp.

Ví dụ minh họa API tiến độ:

~~~kotlin
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import android.content.Context

class ShortExportWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        for (step in 1..10) {
            if (isStopped) return Result.failure()

            // Thay bằng một chunk export được giới hạn,
            // lưu checkpoint khi yêu cầu độ bền thật.
            setProgress(
                workDataOf("percent" to (step * 10))
            )
        }
        return Result.success()
    }
}
~~~

Đoạn này chỉ minh họa **progress của Worker ngắn**, **không phải** ví dụ long-running foreground worker đã cấu hình notification/foreground service type. `setProgress()` không tự biến Worker thành FGS và không bảo đảm dữ liệu đã được export. Với công việc dài cần foreground, phải thêm `setForeground(ForegroundInfo(...))` và manifest/permissions đúng theo API. Trong sản phẩm thật, vòng lặp phải xử lý công việc thực tế, cancellation và trạng thái lưu; không dùng loop để giả vờ đã xử lý dữ liệu.

### 10.2. Expedited work

Nếu người dùng bấm **Đồng bộ ngay** và việc ngắn nhưng cần ưu tiên, có thể cân nhắc expedited work:

~~~kotlin
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy

val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setExpedited(
        OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST
    )
    .build()
~~~

**Expedited không hứa chạy ngay tức thì** và có quota riêng. Khi hết quota, với `RUN_AS_NON_EXPEDITED_WORK_REQUEST`, work tiếp tục như regular work. Ở những phiên bản Android/WorkManager phù hợp, foreground notification có thể còn liên quan tới yêu cầu expedited/long-running work; cần theo tài liệu phiên bản sử dụng.

Đừng gọi expedited cho mọi autosave hay polling. Lượng công việc cao có thể tiêu hết quota và làm ảnh hưởng những tác vụ thực sự quan trọng với người dùng.

### 10.3. User-initiated data transfer jobs và DownloadManager

Android 14/API 34+ có cơ chế **user-initiated data transfer job (UIDT)** phục vụ những lần chuyển dữ liệu đáng kể do người dùng yêu cầu, đáp ứng điều kiện giao diện/quyền/công việc. Một số lần upload/download nên xem xét UIDT thay vì FGS `dataSync`, nhất là khi việc phải tiếp tục ngay và người dùng cần theo dõi/hủy.

**DownloadManager** là một API khác cho một số nhu cầu tải tệp qua HTTP mà nền tảng có thể quản lý. Nhưng không phải mọi upload, yêu cầu xác thực tùy biến hoặc giao thức đồng bộ phức tạp đều thích hợp với DownloadManager.

| Trường hợp | Ưu tiên xem xét | Lý do |
| --- | --- | --- |
| Gửi 5 thay đổi ghi chú nhỏ khi có mạng | WorkManager | Có thể hoãn và retry. |
| Đồng bộ vài nghìn operations từ outbox | WorkManager theo batch/giới hạn, hoặc API chuyên biệt nếu đủ điều kiện | Cần bền vững, theo dõi quota, tránh work chạy vô hạn. |
| Người dùng tải xuống một tài liệu lớn qua URL | DownloadManager hoặc UIDT/giải pháp được nền tảng hỗ trợ | Hệ thống có thể quản lý thời gian, notification và tiến độ. |
| Người dùng chủ động upload một video lớn | Cân nhắc UIDT trên thiết bị hỗ trợ; quyết định theo yêu cầu thực | Chú ý resume/cancel, quyền và giới hạn truyền tải. |
| Phát nhạc liên tục trong khi app ở background | Media3/MediaSessionService/FGS mediaPlayback | User-visible, playback controls, audio focus. |
| Thiết bị ghi âm trong một phiên rõ ràng | FGS microphone khi hợp lệ | Quyền microphone, điều kiện while-in-use và notification. |

**Không chọn cơ chế chỉ vì tên “foreground”.** Điều kiện sử dụng UIDT/FGS và policy Google Play có thể thay đổi theo API/target; xác minh tài liệu chính thức của phiên bản bạn phát hành.

### 10.4. Một bảng quyết định bằng SLA

Để giảm cảm tính, viết yêu cầu dưới dạng:

| SLA sản phẩm | Có thể hoãn? | Phải sống qua kill? | Người dùng đang theo dõi? | Cơ chế nên bắt đầu xem xét |
| --- | --- | --- | --- | --- |
| “Hiển thị kết quả search trong lúc màn hình mở” | Không cần sống sau rời màn | Không | Có | ViewModel coroutine |
| “Lưu cục bộ khi nhấn nút, xác nhận sau DB commit” | Không hoãn việc local commit | Dữ liệu đã commit phải bền | Có | Coroutine + Room |
| “Khi có mạng hãy gửi thao tác đã commit” | Có | Có | Không nhất thiết | WorkManager + outbox |
| “Cho nghe audio đến khi người dùng dừng” | Không theo nghĩa deferrable | Không cần tự restart sau process kill, nhưng tiếp tục khi Activity ẩn | Có | Media playback service |
| “Xuất tệp 1 GB người dùng vừa yêu cầu, có nút Hủy” | Không muốn hoãn tùy ý | Cần khả năng resume nếu product yêu cầu | Có | UIDT/DownloadManager/thiết kế transfer phù hợp |

**SLA** là yêu cầu hành vi, không phải tên API: đặt câu hỏi “nếu process chết ở giây thứ 30 thì điều gì phải còn?” thường hữu ích hơn hỏi “nên dùng coroutine hay service?”

## 11. BroadcastReceiver: tiếp nhận sự kiện nhanh, không phải trình quản lý công việc dài

**BroadcastReceiver** nhận một số sự kiện của hệ thống hoặc của ứng dụng. `onReceive()` có thời gian thực thi hạn chế và thường chạy trên main thread. Nó không được dùng để chạy đồng bộ HTTP dài, export tệp, polling mãi hoặc chặn đến khi người dùng tương tác.

### 11.1. Phân biệt receiver và Worker

~~~text
Sự kiện hệ thống hoặc ứng dụng
            │
            ▼
     BroadcastReceiver
            │
            ├── Việc rất ngắn → cập nhật tín hiệu hoặc trạng thái
            │
            └── Việc có thể hoãn / cần retry
                         │
                         ▼
                   WorkManager
                         │
                         ▼
                   CoroutineWorker
                         │
                         ▼
                Room / API / kết quả
~~~

Không nên chờ HTTP request hoàn tất bên trong `onReceive`. Lời gọi `goAsync()` chỉ giúp xử lý một thao tác bất đồng bộ **ngắn và có thời hạn** rồi gọi `PendingResult.finish()`; nó **không biến receiver thành service** hoặc tạo quyền chạy vô hạn.

### 11.2. Ví dụ receiver nội bộ chỉ yêu cầu đồng bộ

~~~kotlin
package com.example.notes.broadcast

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.example.notes.sync.NotebookSyncScheduler

class SyncRequestReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != ACTION_SYNC_REQUESTED) return

        // Không làm HTTP trong receiver.
        // Account scope phải do thành phần tin cậy xác định.
        val accountId = intent.getStringExtra("accountId")
            ?: return

        NotebookSyncScheduler(
            context.applicationContext
        ).requestSync(accountId)
    }

    companion object {
        const val ACTION_SYNC_REQUESTED =
            "com.example.notes.internal.SYNC_REQUESTED"
    }
}
~~~

**Điều kiện an toàn bắt buộc nếu dùng thực tế:** Receiver này chỉ được dùng **nội bộ** qua đăng ký/chính sách bảo vệ phù hợp, ví dụ `android:exported="false"` nếu khai báo tĩnh. Một Intent do bên ngoài gửi có thể giả mạo `accountId` nếu receiver export sai; ngay cả khi nhận một accountId, Worker/repository vẫn phải kiểm tra session và quyền trước khi gửi dữ liệu.

**Đây là ví dụ về đường truyền tín hiệu**, không phải lý do bắt buộc phải tạo receiver cho nút “Đồng bộ ngay”. Nếu ViewModel hoặc app coordinator đã có thể gọi scheduler trực tiếp, **không cần thêm receiver**.

### 11.3. Có nên theo dõi CONNECTIVITY_ACTION để tự đồng bộ?

Với WorkManager đã có `NetworkType.CONNECTED`, đa số ứng dụng **không cần** receiver riêng để “nghe mạng trở lại”. Android hạn chế các implicit broadcast trong manifest theo phiên bản; `CONNECTIVITY_ACTION` đăng ký manifest không còn phù hợp cho nhiều ứng dụng hiện đại.

**Cách thực dụng:** để WorkManager quản lý constraint. Nếu màn hình foreground muốn hiển thị trạng thái mạng **để hỗ trợ UI**, có thể dùng `ConnectivityManager.NetworkCallback` theo vòng đời phù hợp; callback mạng **không** bảo đảm API đích thành công và không nên thay thế cơ chế retry/bền vững của Worker.

### 11.4. BOOT_COMPLETED có phải bắt buộc để giữ lịch WorkManager?

WorkManager có cơ chế quản lý và reschedule công việc đã lưu theo các tín hiệu hệ thống mà nó hỗ trợ. Thông thường **không cần tự viết một BOOT_COMPLETED receiver chỉ để khôi phục WorkManager**.

Nếu ứng dụng thực sự có yêu cầu boot riêng, xem xét quyền `RECEIVE_BOOT_COMPLETED`, giới hạn broadcast/FGS và API/target. `BOOT_COMPLETED` không cho phép mở Activity tùy ý hoặc start mọi loại foreground service trong background.

### 11.5. Manifest receiver không export nếu chỉ dùng nội bộ

~~~xml
<receiver
    android:name=".broadcast.SyncRequestReceiver"
    android:exported="false" />
~~~

**Không tự quảng bá một receiver nhạy cảm** bằng `android:exported="true"` mà không có kiểm tra quyền. Nếu receiver cần nhận broadcast của hệ thống, xác minh action/permission/registration tương ứng thay vì dùng manifest mẫu nội bộ một cách máy móc.

## 12. Vòng đời, cancellation và tiến độ

### 12.1. Ba “chết” khác nhau

| Sự kiện | Coroutine trong ViewModel | WorkManager | Foreground service |
| --- | --- | --- | --- |
| Xoay màn hình | ViewModel thường còn; coroutine vẫn chạy nếu chưa bị clear. | Lịch work không đổi. | Service độc lập Activity. |
| Người dùng chuyển app | ViewModel có thể còn nhưng không bảo đảm process vĩnh viễn; UI lifecycle có thể ngừng collect. | Có thể chạy khi đủ điều kiện. | Có thể tiếp tục nếu FGS hợp lệ và còn tài nguyên. |
| Process bị hệ thống kill | Coroutine đang chạy mất. | Work được lưu có thể được scheduling lại. | Service/process có thể dừng; hành vi restart phụ thuộc loại `START_*` và giới hạn hệ thống. |
| Người dùng force-stop app | Mọi execution bị dừng. | Không hứa tiếp tục trong trạng thái force-stopped; có thể được xử lý lại khi app trở lại theo cơ chế nền tảng. | Bị dừng; không được lách force-stop. |
| Reboot | Coroutine cũ không còn. | Work đã lưu có thể được reschedule. | Service đang chạy mất; không tự được quyền start lại mọi FGS từ boot. |

**Force-stop khác process death thông thường.** Không viết acceptance test “force-stop rồi chờ Worker tự chạy ngay dù chưa mở app lại” và coi đó là yêu cầu mà WorkManager bắt buộc đáp ứng.

### 12.2. Hủy coroutine phải cooperative

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ensureActive
import kotlin.coroutines.coroutineContext

suspend fun processChunks(chunks: List<ByteArray>) {
    for (chunk in chunks) {
        coroutineContext.ensureActive()
        try {
            processOneChunk(chunk)
        } catch (cancel: CancellationException) {
            throw cancel
        }
    }
}

suspend fun processOneChunk(chunk: ByteArray) {
    // Minh họa: thay bằng phần việc cụ thể.
    require(chunk.isNotEmpty())
}
~~~

Trong Worker hoặc service, nếu có vòng lặp xử lý nhiều chunk, kiểm tra `isStopped`/cancellation, đóng stream, giải phóng resource và để lại **checkpoint bền vững** nếu công việc cần tiếp tục. **Cancellation không đồng nghĩa rollback một request đã được server commit**; đồng bộ ghi chú vẫn cần idempotency.

### 12.3. Progress không phải nguồn sự thật của dữ liệu

WorkManager hỗ trợ báo `setProgress()`/observe `WorkInfo`, nhưng trạng thái “Đã đồng bộ” nên dựa trên **Room outbox đã ACK**, không chỉ `WorkInfo.State.SUCCEEDED`.

~~~text
WorkInfo SUCCEEDED có thể nghĩa:
  Worker đã kết thúc lượt chạy của mình.

Room outbox PENDING vẫn có thể tồn tại vì:
  - Có operation mới được tạo sau khi Worker quét.
  - Lệnh bị BLOCKED cần người dùng giải quyết.
  - Một WorkRequest không có nhiệm vụ gửi mọi account.

UI phải đọc trạng thái nghiệp vụ từ Room/Repository.
~~~

### 12.4. Chuẩn bị cho app bị hủy trong lúc lưu

Nếu người dùng nhấn **Lưu**, app đặt `isSaving = true` nhưng bị kill ngay trước local commit, không có cơ chế nào có thể suy ra thao tác đã thành công. Để đạt UX tin cậy:

1. Chụp snapshot draft ở thời điểm nhấn.
2. Ghi Room transaction với outbox.
3. Chỉ sau commit mới hiển thị “Đã lưu trên thiết bị”.
4. Reconcile work PENDING nếu crash xảy ra giữa commit và enqueue.
5. Nếu có yêu cầu giữ draft **chưa nhấn Lưu**, thiết kế autosave riêng.

Không đánh đồng `rememberSaveable` hay biến ViewModel với một giao dịch bền vững trong Room.

## 13. Những nhu cầu không nên ép vào ba lựa chọn

Một yêu cầu có thể liên quan tới cơ chế chuyên biệt của Android. Trước khi quyết định, kiểm tra các tình huống dưới đây.

### 13.1. Tác vụ phải chạy đúng một giờ cụ thể

Nếu người dùng muốn **báo thức đúng 07:00**, WorkManager periodic work **không** được thiết kế để bảo đảm chính xác giờ đó. Những yêu cầu thời điểm nghiêm ngặt có thể cần `AlarmManager` với quyền/chính sách **exact alarm** tương ứng và giải pháp hiển thị phù hợp; Android giới hạn các exact alarm theo API/target và mục đích.

Với yêu cầu **“nhắc trong ngày khi thuận tiện”**, WorkManager có thể phù hợp. Đừng bật exact alarm chỉ vì muốn chạy một tác vụ background sớm hơn vài giây.

### 13.2. Duy trì kết nối real-time

Một sổ tay có thể cần nhận cập nhật tức thời khi user đang nhìn màn hình:

~~~text
Compose screen đang mở
         │
         ▼
ViewModel coroutine → WebSocket/stream với lifecycle
         │
         ▼
Người dùng rời màn hình → đóng subscription khi phù hợp
~~~

Đây thường là một công việc theo màn hình, không cần FGS. Nếu muốn cập nhật khi app không mở, cân nhắc **push notification** có quyền phù hợp và **WorkManager** để lấy dữ liệu sau tín hiệu, thay vì duy trì socket vô hạn trong background.

**FCM không tự là một phiên đăng nhập:** token push phục vụ định tuyến thông báo, không thay access token, không thay kiểm tra quyền từ backend.

### 13.3. Bluetooth và thiết bị được kết nối

Một phiên kết nối tới thiết bị ngoại vi có thể có quyền/nền tảng chuyên biệt (ví dụ Companion Device Manager, BLE scan/connect và foreground service `connectedDevice`). Đừng áp đặt `dataSync` hay `mediaPlayback` cho mọi loại kết nối.

Đề bài phải nêu rõ: thiết bị nào, người dùng đang làm gì, quyền Bluetooth/location liên quan, khi nào được dừng, có cần kết nối sống khi màn hình tắt không, và hệ điều hành có API nào được thiết kế cho companion device.

### 13.4. Bound service không phải foreground service

**Bound service** cung cấp giao diện IPC/binding cho các client trong cùng hoặc khác process khi có thiết kế phù hợp. Nó tồn tại theo binding/lifecycle được quản lý; **binding không tự đưa service lên foreground**, không tạo notification hay ngoại lệ cho background execution.

Nếu toàn bộ công việc nằm trong một Activity và chỉ cần một repository chung, không cần viết bound service chỉ để gọi một hàm Kotlin. Nếu cần IPC giữa process hay một component theo vòng đời service thì bound service có thể là kiến trúc đúng, nhưng phải giải thích rõ vì sao.

### 13.5. Công việc cần bắt đầu ngay và có kết quả trước khi rời trang

Ví dụ một thao tác **đăng nhập**, **lưu ghi chú local** hoặc **kiểm tra một mã OTP** khi màn hình đang chờ kết quả: dùng coroutine trong ViewModel/repository với timeout và error state phù hợp. Chuyển mọi click sang WorkManager sẽ làm UI khó biết kết quả tức thì, tạo độ trễ không cần thiết và có thể chạy lại một thao tác không idempotent.

Nếu công việc cần tồn tại sau rời trang **và** có phản hồi nhanh tại thời điểm nhấn, hãy tách:

~~~text
Phần bắt buộc đồng bộ với UI: validate và local commit
Phần có thể hoãn: upload/sync/retry bằng WorkManager
~~~

### 13.6. Quyền hạn không thể “mượn” bằng một Service

FGS không tự cấp `RECORD_AUDIO`, `ACCESS_FINE_LOCATION`, quyền camera, Bluetooth hoặc quyền truy cập tệp riêng tư. Việc chạy FGS còn phải đáp ứng quy tắc **while-in-use permission** trên Android hiện đại. Nếu một API không được cấp quyền ở trạng thái đó, không dùng WorkManager/receiver để “lách”.

## 14. Ưu tiên và quyết định khi yêu cầu có nhiều điều kiện

Giả sử sản phẩm đưa ra một yêu cầu dài:

> “Người dùng nhấn **Lưu** một ghi chú kèm audio. Ghi chú phải lưu được khi offline. Âm thanh đang phát phải tiếp tục khi người dùng chuyển ứng dụng. Khi có mạng, ghi chú cần được đồng bộ. Người dùng có thể thấy tiến độ đồng bộ và dừng phát audio.”

Không có lý do để chọn **một** cơ chế cho toàn bộ yêu cầu. Hãy tách nhiệm vụ:

| Phần việc | Cơ chế | Nguồn sự thật | Điều kiện kết thúc |
| --- | --- | --- | --- |
| Ghi nội dung note và ID audio đã chọn | Repository coroutine + Room transaction | Room | Local COMMIT. |
| Lưu thao tác cần gửi | Room outbox trong cùng transaction | Room | Server ACK/đối soát. |
| Yêu cầu đồng bộ có mạng | WorkManager | Room outbox/receipt | Không còn pending thuộc batch, hoặc chờ retry. |
| Phát audio đang diễn ra | Media playback service/Media3 | Playback session | User dừng, audio kết thúc hoặc service bị dừng. |
| Giao diện hiển thị nội dung | ViewModel/Flow + Compose | Room/VM state | Theo lifecycle màn hình. |
| Giao diện tiến độ upload | Room operation state và WorkInfo (bổ trợ) | Repository; không chỉ WorkInfo | Dữ liệu được ACK hoặc báo lỗi cần xử lý. |

### 14.1. Chọn một “owner” cho mỗi vòng đời

- **ViewModel** sở hữu công việc gắn UI, không sở hữu lịch chạy nền sống qua app restart.
- **Room/repository** sở hữu dữ liệu nghiệp vụ và trạng thái sync bền vững.
- **WorkManager** sở hữu lịch/tác vụ deferrable, chứ không quyết định tài khoản nào có quyền trên server.
- **Media service** sở hữu playback đang diễn ra, tự dọn khi kết thúc và cung cấp notification/controls.
- **BroadcastReceiver** chỉ chuyển tín hiệu ngắn khi thật sự cần.

Chủ sở hữu vòng đời rõ giúp tránh tạo **cùng một HTTP request** từ cả `viewModelScope.launch`, Worker và receiver khi người dùng nhấn Lưu.

### 14.2. Một bảng “Có / Không” để quyết định

| Câu hỏi cần hỏi | Nếu câu trả lời là “Có” |
| --- | --- |
| Rời màn hình có khiến kết quả không còn hữu ích? | Coroutine gắn màn hình; hủy khi không còn cần. |
| Kết quả phải có ngay trước khi báo thành công cho user? | Coroutine + repository, chỉ báo sau commit/server ACK tương ứng. |
| Task có thể hoãn đến khi có mạng/đủ pin? | WorkManager. |
| Task cần được nhớ sau restart/process death? | WorkManager hoặc hệ thống lịch chuyên biệt **và** kho dữ liệu bền vững. |
| User đang chủ động nghe/ghi/định vị liên tục? | Xem FGS chuyên biệt/Media3 và quyền tương ứng. |
| User khởi phát chuyển dữ liệu lớn, cần theo dõi/hủy? | Xem UIDT/DownloadManager/long-running worker theo API và use case. |
| Event đến từ broadcast và xử lý mất nhiều giây? | Receiver chuyển tín hiệu sang WorkManager, không làm việc nặng tại `onReceive`. |
| Cần chạy đúng một thời điểm tuyệt đối? | Kiểm tra AlarmManager/exact alarm và quyền/chính sách, không mặc định WorkManager. |
| Cần request chính xác chỉ một lần trên server? | Thiết kế idempotency/transaction/đối soát; **không** tính năng nào trong ba tự bảo đảm. |

### 14.3. Khi nào nên dùng cả coroutine và WorkManager?

Đây là mô hình rất thường gặp, không phải dấu hiệu thiết kế “trùng”:

~~~text
ViewModel coroutine:
  - nhận click
  - validate
  - commit Room
  - yêu cầu enqueue

WorkManager:
  - chờ mạng
  - dùng coroutine trong CoroutineWorker
  - đọc outbox
  - gửi API
  - ghi receipt/trạng thái Room

Compose:
  - collect Flow từ Room/Repository
  - hiển thị "Đã lưu local" vs "Chờ đồng bộ" vs "Đã đồng bộ"
~~~

**Phân công vai trò, không trùng nguồn sự thật:** UI có thể yêu cầu work ngay sau commit nhưng không đồng thời gọi HTTP trực tiếp bằng một coroutine không có idempotency với cùng operation.

## 15. Hạn chế hệ thống và xử lý lỗi trong thực tế

### 15.1. Mạng và nguồn

- **Mạng tắt:** WorkManager giữ work chờ constraint hoặc retry khi có cơ hội.
- **Mạng có nhưng server lỗi:** Worker kiểm tra HTTP/exception; `NetworkType.CONNECTED` không thay xử lý lỗi.
- **Doze/App Standby:** công việc nền có thể bị hoãn; UI không hứa hoàn tất tại một giây cụ thể.
- **Battery Saver:** ràng buộc hệ thống có thể ảnh hưởng lịch chạy; không yêu cầu user tắt tối ưu pin chỉ vì app viết WorkManager chưa đúng.

### 15.2. Quota

- **Expedited quota:** không đủ hạn mức thì công việc chạy như regular nếu chọn fallback, hoặc xử lý theo OutOfQuotaPolicy khác.
- **Periodic work:** có chu kỳ tối thiểu/khung thực thi do hệ thống điều khiển; không dùng để polling từng giây.
- **Foreground worker:** vẫn phải kiểm tra giới hạn/FGS type; không được mặc định nó vượt mọi quota.
- **FGS dataSync:** có thể chịu giới hạn thời gian nền trên Android 15+ và các quy tắc start riêng, nên phù hợp hơn khi thực sự là công việc user-visible được nền tảng chấp nhận.

### 15.3. Notification và permission

Một FGS đúng phải:

1. Có loại FGS khai báo phù hợp với hoạt động thật.
2. Có các quyền manifest/runtime mà loại FGS yêu cầu.
3. Có đường khởi chạy được phép từ trạng thái app hiện tại.
4. Cung cấp notification phù hợp và vào foreground đúng thời hạn.
5. Có đường **stop/cancel** dễ hiểu, dừng khi công việc kết thúc, giải phóng tài nguyên.

**Notification không phải chi tiết trang trí.** Người dùng cần biết app đang làm gì và có khả năng dừng một hoạt động kéo dài theo use case.

### 15.4. Error taxonomy giúp chọn retry đúng

| Tín hiệu lỗi | WorkManager / UI nên xử lý |
| --- | --- |
| IOException, timeout, DNS, HTTP 503 tạm thời | Retry với backoff; giữ operationId/payload. |
| HTTP 429 có Retry-After | Tôn trọng chính sách server/hệ thống, hạn chế bão retry. |
| HTTP 401 credential không thể refresh | Giữ outbox, yêu cầu login lại; không gửi bằng token account khác. |
| HTTP 403 thiếu quyền | Dừng gửi trái quyền; báo cần giải quyết, không tự retry vô hạn. |
| HTTP 409 version conflict | Giữ operation, xử lý xung đột theo contract. |
| Payload 400/422 không hợp lệ | Mark BLOCKED/NeedsAttention; không xóa lặng lẽ. |
| FGS start bị từ chối | Cập nhật UI, không giả sử service đã chạy; tìm giải pháp được nền tảng cho phép. |
| User cancel audio | Dừng playback, notification và giải phóng resource. |
| Device force-stop | Không giả định app tự hoạt động trở lại trước điều kiện hệ thống. |

Không catch `CancellationException` rồi chuyển thành `Result.retry()` vô điều kiện hoặc nuốt hủy coroutine; cần bảo toàn nguyên tắc structured concurrency và cleanup.

## 16. Kiểm thử: chọn cơ chế đúng không chỉ bằng một lần bấm nút

Một bài test “mở app và thấy sync thành công khi có Wi-Fi” quá yếu để chứng minh WorkManager, coroutine hoặc FGS được chọn đúng. Hãy kiểm tra:

- **Vòng đời**: rotation, rời màn hình, process death, app bị force-stop.
- **Độ bền**: note/outbox còn trong Room sau commit, work được lên lịch và reconcile khi thiếu lịch.
- **Điều kiện**: mạng, quyền notification/FGS, thời điểm gọi service.
- **Hành vi người dùng**: có notification, stop/cancel, audio tiếp tục khi Activity ẩn.
- **Tính chính xác**: server nhận đúng account/operation, không tạo side effect trùng khi retry.

### 16.1. Ma trận kiểm thử trên thiết bị/emulator

| Ca | Điều kiện/thao tác | Kỳ vọng |
| --- | --- | --- |
| 01 | Gõ từ khóa vào màn tìm kiếm | Coroutine/Flow cập nhật kết quả; không enqueue WorkManager. |
| 02 | Gõ nhanh 5 từ khóa, kết quả cũ về muộn | `collectLatest`/generation không hiển thị kết quả cũ sai ngữ cảnh. |
| 03 | Rời màn tìm kiếm | Job UI không cần thiết được hủy theo scope; không để loop chạy mãi. |
| 04 | Xoay màn hình khi ViewModel vẫn sống | State/Flow phù hợp, không khởi tạo thêm operation do recomposition. |
| 05 | Nhấn Lưu ở trạng thái offline | Room commit note+outbox, UI báo “Đã lưu trên thiết bị”. |
| 06 | Room transaction lỗi giữa note và outbox | Cả hai rollback; UI không báo đã lưu. |
| 07 | Process chết sau local commit trước enqueue | Outbox còn, reconcile yêu cầu WorkManager lại. |
| 08 | User nhấn Đồng bộ ngay khi offline | Worker chờ network constraint; không block giao diện. |
| 09 | Có lại mạng | Worker có thể được lên lịch theo ràng buộc, gửi các operation PENDING. |
| 10 | `NetworkType.CONNECTED` nhưng server mất kết nối | Bắt timeout/IOException và retry theo backoff. |
| 11 | Server commit nhưng response bị mất | Retry cùng operationId; server không tạo side effect trùng. |
| 12 | HTTP 400/422 do payload | Operation BLOCKED; không retry vô hạn và không xóa lệnh. |
| 13 | HTTP 401 vì session hết hạn | Không lấy token tài khoản khác, giữ outbox để xử lý login. |
| 14 | User A logout, B login khi WorkManager A còn chờ | Worker A không gửi bằng credential B. |
| 15 | WorkManager enqueue nhiều lần liên tiếp | Không làm trùng note server; kiểm soát WorkRequest chain. |
| 16 | App chỉ có coroutine UI để sync, rồi process bị kill | Test cho thấy coroutine không tự khôi phục; cần outbox+WorkManager. |
| 17 | Nhấn Phát audio khi Activity đang visible | Service promotion, notification và playback bắt đầu khi được phép. |
| 18 | Chuyển sang app khác khi phát | Playback tiếp tục theo media service khi hệ thống cho phép. |
| 19 | Nhấn Dừng trong notification | Service dừng, audio được release, foreground notification kết thúc. |
| 20 | Audio tự kết thúc | Service tự cleanup, không giữ foreground vô hạn. |
| 21 | Thiết bị từ chối notification runtime permission | App xử lý đúng UI/notification semantics; FGS không bỏ `startForeground`. |
| 22 | Android 12+ thử start FGS từ background không hợp lệ | Không crash âm thầm; app xử lý giới hạn, không lách hệ thống. |
| 23 | Android 14+ dùng FGS type/permission không khớp | Test phát hiện lỗi trước phát hành, chọn đúng type/perms. |
| 24 | Thiết bị không hỗ trợ permission/use case của loại FGS | Không hứa FGS sẽ chạy; có nhánh UX phù hợp. |
| 25 | Nhận broadcast nội bộ yêu cầu sync | Receiver xử lý ngắn và enqueue; không gọi HTTP trong `onReceive`. |
| 26 | Broadcast external giả mạo accountId | Receiver không export hoặc có bảo vệ; Worker xác minh account. |
| 27 | Bật Doze/App Standby/Battery Saver | Work deferrable có thể trì hoãn, không mất outbox. |
| 28 | Force-stop ứng dụng rồi không mở lại | Không khẳng định WorkManager/FGS phải tự chạy khi app vẫn force-stopped. |
| 29 | Reboot khi work đã được enqueue | WorkManager xử lý reschedule theo điều kiện, không cần receiver tùy tiện. |
| 30 | Expedited work hết quota | Fallback/non-expedited đúng chính sách, không báo là đã chạy ngay. |
| 31 | Export dài bị hủy | Cleanup/checkpoint đúng, không để file tạm bị coi là hoàn tất. |
| 32 | Work hoàn tất nhưng outbox có operation mới | UI vẫn báo pending; không dựa riêng vào WorkInfo.SUCCEEDED. |

**Không cộng dồn kết quả của các ca độc lập** nếu chúng cần trạng thái server/database khác nhau. Mỗi test phải ghi setup, Android API level, target SDK, trạng thái mạng/quyền và account trước khi thao tác.

### 16.2. Unit test kiểm tra “lưu local trước enqueue”

Sử dụng một fake scheduler và fake database/repository có khả năng ghi lại thứ tự sự kiện:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SaveOrderingTest {
    @Test
    fun commitMustHappenBeforeSchedule() {
        val events = mutableListOf<String>()

        // Đây là fake flow mô tả contract, không phải Room thật.
        fun saveNoteAndOutboxInOneTransaction() {
            events += "BEGIN"
            events += "WRITE_NOTE"
            events += "WRITE_OUTBOX"
            events += "COMMIT"
        }

        fun enqueue() {
            events += "SCHEDULE"
        }

        saveNoteAndOutboxInOneTransaction()
        enqueue()

        assertEquals(
            listOf(
                "BEGIN",
                "WRITE_NOTE",
                "WRITE_OUTBOX",
                "COMMIT",
                "SCHEDULE"
            ),
            events
        )
    }
}
~~~

**Giới hạn:** Fake event test chỉ kiểm tra thứ tự của kịch bản mô phỏng; **không** chứng minh Room `withTransaction` thật rollback đúng. Với dữ liệu quan trọng, thêm instrumented test dùng Room in-memory database và cố tình làm outbox.insert ném lỗi unique constraint rồi kiểm tra note cũng rollback.

### 16.3. Test WorkManager có ràng buộc

Với bộ kiểm thử WorkManager chính thức (ví dụ `work-testing`):

1. Khởi tạo test WorkManager với `Configuration` và `WorkerFactory` tương thích DI.
2. Enqueue một `OneTimeWorkRequest` có `NetworkType.CONNECTED`.
3. Dùng `TestDriver` để điều khiển constraints trên môi trường test phù hợp.
4. Kiểm tra Worker chỉ bắt đầu khi constraint được đáp ứng.
5. Fake repository trả lần lượt `TemporaryFailure` rồi `Done`; kiểm tra chiến lược retry và số lần gọi.
6. Xác minh accountId truyền vào Worker đúng và outbox không bị xóa trước server ACK.

**TestDriver không mô phỏng hết Doze, quota của hệ điều hành, force-stop hoặc permissions FGS**. Các vấn đề đó phải được kiểm tra bổ sung trên thiết bị thật/emulator và bằng công cụ Android thích hợp.

### 16.4. Kiểm thử service mà không để audio lạ phát ra

Dùng một tài nguyên audio mẫu ngắn do nhóm tự tạo, điều chỉnh âm lượng trên máy test và không dùng ghi âm/nhạc có bản quyền khi chưa có quyền sử dụng. Khi kiểm thử:

- Nhấn Phát và kiểm tra notification của service.
- Chuyển app về background, kiểm tra audio tiếp tục trong điều kiện hợp lệ.
- Dùng nút Dừng trên notification, xác nhận service dừng và không còn MediaPlayer.
- Bấm Phát–Dừng lặp lại, kiểm tra không leak tài nguyên.
- Thu hồi quyền/thiết lập notification theo API mục tiêu và kiểm tra fallback.
- Thử thiết bị không cho phép start FGS từ background; kiểm tra ứng dụng không crash vì exception không xử lý.

**Không dùng một FGS giả chỉ chạy `while(true)` để chứng minh có thể sống vô hạn**. Đó không phải use case phù hợp và có thể vi phạm chính sách chạy nền.

### 16.5. Truy vết nguyên nhân lỗi

Khi “đồng bộ không chạy”, hãy phân biệt:

~~~text
Có outbox trong Room không?
  ├── Không → lỗi transaction/luồng lưu local
  └── Có
       │
       ▼
Có WorkRequest được enqueue không?
  ├── Không → thiếu scheduler/reconcile
  └── Có
       │
       ▼
Constraints/quota cho phép chạy chưa?
  ├── Chưa → chờ hệ thống, không phải mất dữ liệu
  └── Có
       │
       ▼
Worker chạy và đọc đúng account không?
  ├── Không → DI/session/scope/cancellation
  └── Có
       │
       ▼
Server xác nhận hay trả lỗi?
  ├── Timeout → giữ operation, retry cùng ID
  ├── 401/403/409 → xử lý đúng loại lỗi
  └── ACK → cập nhật Room để UI phản ánh trạng thái
~~~

**Không kết luận “WorkManager lỗi”** chỉ vì server không nhận một request. Chẩn đoán phải đi từ dữ liệu Room tới scheduler, constraints, Worker, HTTP và ACK.

## 17. Những sai lầm phổ biến

### Lỗi 1 — Dùng `viewModelScope` để chạy đồng bộ hàng giờ

ViewModel có thể bị clear, coroutine bị hủy và process bị kill. **Sửa:** dữ liệu bền vững trong Room; WorkManager xử lý sync có thể hoãn.

### Lỗi 2 — Dùng `GlobalScope.launch` để công việc “sống mãi”

GlobalScope làm mất quyền sở hữu vòng đời/cancellation và **không tồn tại qua process death**. **Sửa:** dùng structured concurrency trong scope phù hợp; với công việc nền bền vững, dùng WorkManager.

### Lỗi 3 — Gọi `launch` rồi chạy blocking I/O trên main thread

Coroutine không tự tạo thread nền. **Sửa:** dùng API suspend hoặc chuyển blocking I/O sang `Dispatchers.IO`.

### Lỗi 4 — Dùng WorkManager cho mọi click cần kết quả tức thì

Worker có thể bị trì hoãn, khiến UI chờ không xác định. **Sửa:** tách phần bắt buộc ngay (validate/local commit) với phần sync cần bền vững.

### Lỗi 5 — Cho rằng `NetworkType.CONNECTED` nghĩa là server đang hoạt động

Có kết nối mạng nhưng DNS, TLS hoặc API vẫn có thể lỗi. **Sửa:** Worker xử lý exception/HTTP status và retry theo hợp đồng.

### Lỗi 6 — Enqueue trước khi Room commit

Worker có thể chạy khi operation chưa tồn tại; process chết có thể mất ý định. **Sửa:** commit note+outbox trong transaction trước enqueue và có reconcile.

### Lỗi 7 — Dùng `KEEP` mà không xét cuộc đua Worker sắp kết thúc

Một lần enqueue mới có thể bị bỏ vì WorkRequest cũ vẫn RUNNING nhưng vừa quét thấy outbox rỗng. **Sửa:** dùng chính sách wake-up/reconcile được chứng minh đúng hoặc `APPEND_OR_REPLACE` phù hợp, kèm batching.

### Lỗi 8 — Xóa operation khi WorkManager vừa enqueue

Enqueue không đồng nghĩa server ACK. **Sửa:** outbox chỉ được cập nhật sau xác nhận hợp lệ.

### Lỗi 9 — Sinh operationId mới trong Worker mỗi lần retry

Server hiểu thành nhiều lệnh. **Sửa:** tạo ID khi local commit, giữ snapshot bất biến.

### Lỗi 10 — Dùng FGS chỉ để “chạy chắc chắn” một HTTP request

FGS có hạn chế khởi chạy, type, notification, time limit và chính sách riêng. **Sửa:** công việc có thể hoãn nên dùng WorkManager; FGS dùng khi thật sự cần user-visible ongoing activity.

### Lỗi 11 — Khởi động FGS từ BOOT_COMPLETED theo thói quen

Android giới hạn start FGS từ boot/background, tùy loại và target. **Sửa:** dùng WorkManager để reschedule công việc deferrable, chỉ dùng boot receiver/FGS khi use case và điều kiện được phép.

### Lỗi 12 — Quên service type/permission trên Android 14+

Service có thể crash/bị từ chối và ứng dụng không đạt yêu cầu nền tảng. **Sửa:** khai báo đúng `foregroundServiceType`, quyền manifest/runtime, kiểm tra type/SDK và notification.

### Lỗi 13 — Không dừng FGS khi việc đã xong

Notification và service còn chạy dù audio đã kết thúc, tiêu thụ pin và gây hiểu nhầm. **Sửa:** `stopForeground`, `stopSelf`, release tài nguyên trong onDestroy và có nút hủy.

### Lỗi 14 — Chạy HTTP blocking trong `BroadcastReceiver.onReceive`

Receiver có giới hạn thời gian và có thể gây ANR. **Sửa:** xử lý ngắn hoặc enqueue WorkManager; `goAsync` chỉ cho thao tác ngắn có deadline.

### Lỗi 15 — Nhận broadcast rồi tin accountId từ external Intent

Receiver export nhầm có thể bị giả mạo, gây sync sai tài khoản. **Sửa:** đặt `exported=false` khi nội bộ, kiểm tra nguồn và Worker xác thực account.

### Lỗi 16 — Coi WorkInfo.SUCCEEDED là server đã cập nhật mọi ghi chú

WorkRequest thành công không tự bảo đảm outbox của account đã rỗng; vẫn có thể có operation mới. **Sửa:** UI dựa vào trạng thái Room/ACK thực tế.

### Lỗi 17 — Force-stop rồi kỳ vọng work tự chạy trong khi app vẫn force-stopped

Force-stop là hành động người dùng/hệ thống đặt app vào trạng thái khác process death thường. **Sửa:** xây test theo hành vi chính thức, không cố lách force-stop.

### Lỗi 18 — Coi foreground worker là cách né quota JobScheduler

Vẫn có thể chịu quota và giới hạn liên quan trên Android mới. **Sửa:** cân nhắc UIDT/API chuyên biệt và thiết kế công việc theo batch, checkpoint, thời hạn thực tế.

### Lỗi 19 — Không kiểm tra cancellation trong vòng lặp dài

User hủy nhưng Worker/service tiếp tục xử lý. **Sửa:** kiểm tra cancellation/isStopped, đóng resource và giữ trạng thái bền nếu cần resume.

### Lỗi 20 — Dùng receiver làm “polling engine”

Implicit broadcast có thể bị hạn chế; receiver không có vòng đời phù hợp cho polling liên tục. **Sửa:** dùng WorkManager theo lịch hợp lý hoặc push/foreground connection theo nhu cầu thật.

## 18. Bài tập chọn cơ chế theo yêu cầu

**Hướng dẫn:** Với mỗi tình huống, hãy nêu **cơ chế chính**, **vì sao chọn**, **điều gì xảy ra khi người dùng rời màn hình/process bị kill** và **dữ liệu cần lưu bền vững ở đâu**. Một tình huống có thể cần **nhiều cơ chế phối hợp**; không cố chọn một nhãn duy nhất khi yêu cầu gồm nhiều giai đoạn.

### Bài 1 — Tìm ghi chú khi người dùng gõ

Người dùng nhập lần lượt:

~~~text
K
Ko
Kot
Kotl
Kotlin
~~~

App truy vấn Room để hiện kết quả tìm kiếm của ký tự mới nhất. Hãy chọn giữa `viewModelScope + Flow.collectLatest`, WorkManager và FGS. Điều gì nên xảy ra với truy vấn `Kot` nếu người dùng đã gõ `Kotlin` trước khi truy vấn cũ trả về?

### Bài 2 — Lưu ghi chú khi offline

Người dùng nhấn Lưu lúc không có mạng. Sản phẩm yêu cầu:

1. UI thông báo đã lưu **chỉ sau khi Room commit**.
2. Nội dung phải còn sau app restart.
3. Khi có mạng, app tự thử đồng bộ.
4. HTTP timeout không làm mất thao tác hoặc tạo ghi chú trùng.

Hãy vẽ chuỗi thao tác từ Compose tới ViewModel, Room outbox, WorkManager và server. Nếu process chết sau commit nhưng trước enqueue thì phục hồi bằng cơ chế nào?

### Bài 3 — Có nên dùng một FGS cho đồng bộ 20 ghi chú?

App có 20 operation PENDING, mỗi operation nhỏ, có thể đợi tới khi có mạng. Người dùng không yêu cầu theo dõi tiến độ trực tiếp.

Một lập trình viên muốn start một `dataSync` FGS ngay ở `BOOT_COMPLETED` để “bảo đảm chắc chắn”. Hãy nêu ít nhất bốn vấn đề và đưa ra phương án phù hợp.

### Bài 4 — Phát audio rồi khóa màn hình

Người dùng mở ghi chú có một đoạn audio 3 phút, nhấn Phát rồi chuyển sang ứng dụng khác. Họ cần nút Dừng trong notification.

Chọn cơ chế thực thi, loại foreground service cần khai báo nếu dùng Service trực tiếp và trách nhiệm giải phóng tài nguyên. Tại sao không chỉ chạy `MediaPlayer` trong `viewModelScope` của màn hình?

### Bài 5 — Đồng bộ ngay và expedited quota

Người dùng nhấn “Đồng bộ ngay” khi có mạng. Lệnh ngắn nhưng một số thiết bị đã hết expedited quota.

Nếu bạn dùng `OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST`, điều gì xảy ra? UI nên mô tả thế nào để không hứa tác vụ chắc chắn bắt đầu ngay? Khi nào vẫn nên dùng regular WorkManager thay vì expedited?

### Bài 6 — Request A hoàn tất sau khi người dùng đổi tài khoản

09:00 tài khoản A khởi chạy Worker đồng bộ. 09:01 user logout A, login B. 09:02 HTTP response của A tới.

Hãy chỉ ra những điều kiện Worker/repository phải kiểm tra **trước khi gửi** và **trước khi cập nhật Room**, và giải thích vì sao chỉ kiểm tra `selectedAccountId` khi màn hình Compose render là chưa đủ.

### Bài 7 — Receiver nghe mạng trở lại

App đã có WorkRequest `NetworkType.CONNECTED` cho outbox. Một lập trình viên muốn thêm receiver manifest `CONNECTIVITY_ACTION` để tự khởi động FGS mỗi lần mạng thay đổi.

Hãy đánh giá tính cần thiết, hạn chế của implicit broadcast và giải pháp gọn hơn. Nếu UI foreground cần biết trạng thái mạng để hiển thị, nên dùng loại API nào theo lifecycle?

### Bài 8 — Xuất một video 1 GB

Người dùng chủ động chọn một tệp 1 GB cần tải lên tài khoản riêng, muốn thấy tiến độ và có thể hủy. Thiết bị chạy phiên bản Android mới.

So sánh WorkManager, UIDT, DownloadManager và FGS. Đề xuất những câu hỏi phải xác minh trước khi chọn giải pháp cuối (API level, trigger, đường truyền, khả năng resume, yêu cầu notification, quyền và quota).

### Bài 9 — Muốn chạy đúng 07:00

Yêu cầu A: nhắc người dùng “uống nước trong buổi sáng” khi hệ thống thuận tiện.  
Yêu cầu B: phát báo thức đúng **07:00** theo kỳ vọng nghiêm ngặt.

Cả hai có nên dùng periodic WorkManager không? Nếu dùng exact alarm cho B, cần kiểm tra điều kiện/quyền nào?

### Bài 10 — Timeout nhưng server đã commit

Room outbox có:

~~~text
operationId = op-77
accountId = acct-A
noteId = note-8
bodySnapshot = "Học Jetpack Compose"
state = PENDING
~~~

Worker gửi `op-77`, server đã commit nhưng response bị mất. Lần sau Worker nên gửi lại ID/payload nào? Vì sao không thể kết luận server đã hủy lệnh chỉ vì coroutine được cancel?

### Bài 11 — Thử lỗi commit → enqueue

Thiết kế test khi:

~~~text
Room transaction đã commit note + outbox.
Scheduler.requestSync() ném lỗi ngay sau đó.
~~~

UI được phép hiển thị gì? Những hàng nào phải còn trong Room? Lần khởi động sau phải thực hiện bước nào? Có được tạo operationId mới để thay cho thao tác trước không?

### Bài 12 — FGS start bị từ chối

Ứng dụng target Android mới, đang ở background và cố khởi động một FGS `mediaPlayback` không xuất phát từ tương tác user hợp lệ.

Những lý do nào có thể khiến việc khởi chạy bị từ chối? Nêu cách xử lý UI/sự kiện, và vì sao không nên dùng receiver hoặc một permission khác để lách hạn chế.

### Bài 13 — Một thao tác ngắn trong receiver

Receiver nhận một Intent yêu cầu kiểm tra outbox. Cần truy vấn Room rồi thực hiện hàng chục HTTP requests.

Có nên làm trực tiếp trong `onReceive()`? Nếu dùng `goAsync()`, receiver được phép chạy vô hạn không? Thiết kế đường đi phù hợp từ receiver tới scheduler/Worker.

### Bài 14 — Tiến độ vs đồng bộ hoàn tất

Worker đã báo `percent=100` và WorkInfo ở trạng thái `SUCCEEDED`, nhưng Room còn một operation `BLOCKED` do xung đột phiên bản và một thao tác PENDING mới.

UI có được hiện “Đã đồng bộ tất cả” không? Nguồn sự thật cho trạng thái đồng bộ nên ở đâu, và WorkInfo có vai trò gì?

### Bài 15 — Chọn cơ chế theo bảng yêu cầu

Điền bảng sau:

| Tính năng | Cơ chế chính | Cần bền qua process death? | Có notification user-visible? |
| --- | --- | --- | --- |
| Tìm ghi chú trong Room | ? | ? | ? |
| Nhấn Lưu local | ? | ? | ? |
| Đồng bộ offline với server | ? | ? | ? |
| Nghe audio khi app ẩn | ? | ? | ? |
| Nhận broadcast yêu cầu sync nội bộ | ? | ? | ? |
| Upload video lớn do người dùng chủ động yêu cầu | ? | ? | ? |

Lưu ý upload video lớn có thể phụ thuộc thiết bị/Android version và loại dữ liệu; không bắt buộc một API duy nhất.

### Bài 16 — Viết kế hoạch kiểm thử

Hãy thiết kế ma trận ít nhất **10 ca**, có đủ:

1. Coroutine bị hủy khi rời scope.
2. Room transaction rollback.
3. Process chết giữa commit và enqueue.
4. WorkManager chờ network constraint.
5. Timeout sau server commit.
6. Force-stop.
7. FGS notification/nút dừng.
8. FGS start restriction Android 12+.
9. Runtime notification permission Android 13+.
10. Receiver không xử lý HTTP dài.
11. Logout A/login B khi Worker còn chạy.
12. Outbox chưa rỗng dù WorkInfo.SUCCEEDED.

Ghi rõ setup và expected state của **UI, Room, WorkManager/Service và server**; không chỉ viết “PASS nếu app không crash”.

### Bài 17 — Phân tích một thiết kế sai

Nhóm lập trình viết:

~~~kotlin
@Composable
fun BadSyncScreen() {
    // Pseudocode minh họa cách làm SAI.
    // Lệnh này được gọi trong thân composable:
    GlobalScope.launch { sendAllNotesToServer() }
    Text("Đã đồng bộ")
}
~~~

Hãy tìm ít nhất **sáu lỗi** liên quan recomposition, scope/cancellation, durability, account/auth, kết quả HTTP và UX. Đề xuất thiết kế bằng ViewModel/Repository, Room outbox và WorkManager.

### Bài 18 — Hai tác vụ khác vòng đời

Khi người dùng mở màn hình, app phải:

- Tải danh sách ghi chú từ Room và hiển thị ngay.
- Tiếp tục phát audio đã được user yêu cầu trước đó.
- Đồng bộ mọi operation chờ gửi khi có mạng.

Hãy chỉ ra chủ sở hữu vòng đời của từng phần và vì sao dùng một `viewModelScope` chung cho cả ba là không hợp lý.

## 19. Gợi ý tự đối chiếu

- **Bài 1:** `viewModelScope` với Flow/debounce/`collectLatest` phù hợp vì tác vụ gắn màn hình. Kết quả `Kot` đã lỗi thời phải được hủy/bỏ qua; không tạo một WorkRequest cho mỗi phím gõ.
- **Bài 2:** User click → ViewModel coroutine → Repository tạo operationId/snapshot → Room transaction note+outbox → commit → scheduler enqueue → Worker khi có mạng → HTTP idempotent → ACK local. Nếu crash giữa commit và enqueue, `reconcilePending` phát hiện operation còn trong Room và enqueue lại, giữ ID cũ.
- **Bài 3:** 20 ghi chú nhỏ có thể hoãn nên WorkManager + network constraint/outbox là phù hợp. FGS có start/type/notification/time limits, boot restriction, pin và Play policy. Không cần tự nhận `BOOT_COMPLETED` chỉ để giữ WorkManager.
- **Bài 4:** Media3/MediaSessionService hoặc FGS `mediaPlayback` với notification/stop, đúng quyền và loại. Playback cần độc lập vòng đời màn hình; service dừng và release khi xong hoặc user hủy.
- **Bài 5:** Hết expedited quota thì fallback thành regular work theo policy đã chọn; không bảo đảm chạy ngay. UI có thể hiện “Đã yêu cầu đồng bộ; đang chờ điều kiện”. Công việc thông thường dùng regular WorkManager để tránh lạm dụng quota.
- **Bài 6:** Operation, token và ACK phải thuộc account A; nếu phiên A không còn hợp lệ, không gửi bằng B. Response cũ không ghi UI/Room của B; account scope/epoch/transaction ở repository quan trọng hơn một check chỉ ở Compose.
- **Bài 7:** WorkManager đã quản lý network constraint. Manifest implicit broadcast bị hạn chế và thêm receiver/FGS thường không cần. Khi UI foreground cần hiển thị trạng thái mạng, dùng `ConnectivityManager.NetworkCallback` theo lifecycle, nhưng API đích vẫn có thể lỗi.
- **Bài 8:** Cân nhắc UIDT trên Android 14+ khi phù hợp use case do user khởi phát, DownloadManager cho một số download HTTP, WorkManager cho dữ liệu có thể hoãn và retry; FGS chỉ khi nền tảng cho phép user-visible ongoing activity. Kiểm tra file size, resumable upload, quota, target SDK, permissions/notification và policy.
- **Bài 9:** Nhắc mềm có thể dùng WorkManager. Báo thức đúng giờ yêu cầu phân tích `AlarmManager`/exact alarm, quyền theo API/target và phân loại use case; không dùng periodic WorkManager như cron chính xác.
- **Bài 10:** Retry `op-77` với nguyên `bodySnapshot`; timeout/cancellation không chứng minh server chưa commit. Server cần idempotency/đối soát, Worker chỉ ACK khi nhận xác nhận.
- **Bài 11:** Local save đã commit nên UI có thể nói “Đã lưu trên thiết bị; chờ đồng bộ”, không nói “chưa lưu”. Room vẫn có note+outbox, lần sau reconcile; không tạo ID mới cho cùng ý định.
- **Bài 12:** Background start restrictions, loại/permission không hợp lệ, user action không đáp ứng ngoại lệ hoặc yêu cầu while-in-use có thể khiến bị từ chối. Xử lý lỗi, yêu cầu người dùng khởi phát hợp lệ hoặc chọn API khác; không lách bằng receiver.
- **Bài 13:** Receiver xử lý ngắn hoặc chuyển tín hiệu tới scheduler/Worker. `goAsync()` có thời hạn và phải finish, không dành cho hàng chục HTTP dài.
- **Bài 14:** Không. WorkInfo chỉ phản ánh lượt WorkRequest; Room outbox/receipt phản ánh trạng thái nghiệp vụ. UI phải hiện pending/blocked cho đến khi các operation được giải quyết.
- **Bài 15:** Search: coroutine; local save: coroutine + Room (bền sau commit); offline sync: WorkManager + outbox (bền và retry); playback: FGS/media session (notification); receiver: BroadcastReceiver enqueue nhanh; transfer lớn: UIDT/DownloadManager/giải pháp phù hợp API. Cần phân biệt thực thi bền với dữ liệu đã commit.
- **Bài 16:** Mỗi ca ghi bốn lớp UI/Room/work hoặc service/server. Test cần có điều kiện mạng, API/target, quyền, trạng thái account và lúc process chết; không chỉ đo thời gian chờ.
- **Bài 17:** Recomposition lặp request; GlobalScope không có owner; không persist operation; có thể mất khi process kill; không có idempotency; không kiểm tra token/account; UI khẳng định “đã sync” khi chưa có ACK; chạy network từ composable. Sửa bằng intent ViewModel, Room transaction, WorkManager và Flow.
- **Bài 18:** Room Flow/ViewModel sở hữu hiển thị; media playback service sở hữu audio; WorkManager sở hữu lịch đồng bộ và Room giữ outbox. `viewModelScope` không nên giữ playback hoặc sync cần tiếp tục sau khi màn hình biến mất.

## 20. Checklist trước khi triển khai và phát hành

### Định nghĩa yêu cầu

- [ ] Đã viết rõ công việc có thể hoãn hay phải xảy ra tức thì.
- [ ] Đã nêu kết quả có còn cần thiết sau khi người dùng rời màn hình hay không.
- [ ] Đã xác định điều gì phải tồn tại sau process death, reboot và force-stop.
- [ ] Đã phân biệt local commit, work scheduled, worker running và remote ACK.
- [ ] Đã xem API chuyên biệt như Media3, UIDT, DownloadManager hoặc AlarmManager khi phù hợp.

### Coroutine và UI

- [ ] Các coroutine thuộc `viewModelScope`, `lifecycleScope` hoặc scope có owner rõ.
- [ ] Không dùng `GlobalScope` để giả tạo công việc bền vững.
- [ ] Không chạy blocking network/file/database query trên main thread.
- [ ] Hủy/loại kết quả search cũ khi người dùng nhập dữ liệu mới.
- [ ] Không khởi chạy side effect trong thân composable khiến recomposition lặp thao tác.
- [ ] `CancellationException` được truyền đúng, resource được giải phóng.
- [ ] UI chỉ nói “Đã lưu” sau local commit và “Đã đồng bộ” sau ACK tương ứng.

### WorkManager và outbox

- [ ] Note + outbox operation được commit trong cùng Room transaction.
- [ ] Operation ID và snapshot payload giữ nguyên qua retry.
- [ ] Enqueue sau local commit; có reconcile nếu process chết giữa commit và enqueue.
- [ ] Chỉ đưa định danh không nhạy cảm vào WorkData; không đưa token hoặc payload lớn.
- [ ] Constraints, backoff và quota được thiết kế theo nhu cầu thực.
- [ ] Có lựa chọn unique work và cơ chế chống missed wake-up/lặp work phù hợp.
- [ ] WorkerFactory/Hilt cấu hình đúng với các dependency được inject.
- [ ] Không biến WorkInfo.SUCCEEDED thành bằng chứng mọi ghi chú đã đồng bộ.
- [ ] Có phân loại retryable vs permanent errors và trạng thái BLOCKED.
- [ ] Account/session scope được kiểm tra trước khi gửi và khi ACK.
- [ ] Không coi force-stop, Doze hoặc Battery Saver là lỗi WorkManager phải né bằng hack.

### Foreground service và notification

- [ ] Use case thực sự cần ongoing, user-visible work.
- [ ] Đã xem Media3/MediaSessionService cho playback thay vì Service tự chế.
- [ ] `foregroundServiceType` đúng công việc và quyền manifest/permission khớp.
- [ ] Có điều kiện start FGS hợp lệ theo API/target và trạng thái app.
- [ ] Khi target Android 13+, luồng notification permission được xử lý đúng.
- [ ] Service chuyển foreground đúng thời hạn và tạo notification/channel phù hợp.
- [ ] Notification có thông tin có ý nghĩa và có khả năng dừng/hủy khi cần.
- [ ] Sau hoàn tất/cancel, service dừng, notification/resource được giải phóng.
- [ ] Không dùng FGS để chạy polling hoặc để né quota của một công việc deferrable.
- [ ] Đã kiểm tra thay đổi FGS type/time limits/boot restrictions theo Android mục tiêu.

### BroadcastReceiver và hệ thống

- [ ] `onReceive()` chỉ xử lý việc ngắn, không block hàng chục request mạng.
- [ ] Nếu dùng `goAsync()`, hoàn tất nhanh và gọi `PendingResult.finish()` đúng.
- [ ] Receiver nội bộ không export hoặc có permission/auth validation thích hợp.
- [ ] Không đăng ký implicit broadcast đã bị hạn chế theo cách cũ rồi kỳ vọng luôn nhận.
- [ ] Không tự tạo boot receiver chỉ để làm lại việc WorkManager đã quản lý.
- [ ] Không start FGS từ background/boot khi thiếu ngoại lệ, quyền hoặc type hợp lệ.

### Thử nghiệm và đo lường

- [ ] Đã thử rotation, điều hướng, process death, force-stop và reboot theo khả năng.
- [ ] Đã thử mạng mất và khôi phục, server timeout, 401/403/409 và quota.
- [ ] Đã thử audio foreground từ tương tác user và dừng từ notification.
- [ ] Đã thử API 31+, 33+, 34+ với target SDK tương ứng và thiết bị mục tiêu.
- [ ] Đã kiểm tra thời gian, pin, lượng WorkRequest và hàng đợi pending/blocked.
- [ ] Đã kiểm tra không lộ token/ghi chú trong WorkData, notification và log.
- [ ] Đã đối chiếu Google Play policy cho loại foreground service đang khai báo.

## 21. Tài liệu tham khảo

Các đường dẫn dưới đây giúp đối chiếu hành vi nền tảng theo phiên bản Android, đặc biệt trước khi chỉnh `targetSdkVersion` hoặc khai báo FGS:

- **Android Developers — Background work overview:** https://developer.android.com/develop/background-work
- **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Define work requests:** https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work
- **Android Developers — Long-running workers:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running
- **Android Developers — Foreground services overview:** https://developer.android.com/develop/background-work/services/fgs
- **Android Developers — Foreground service types:** https://developer.android.com/develop/background-work/services/fgs/service-types
- **Android Developers — Restrictions on starting foreground services from the background:** https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start
- **Android Developers — Broadcasts overview:** https://developer.android.com/develop/background-work/background-tasks/broadcasts
- **Android Developers — User-initiated data transfer jobs:** https://developer.android.com/develop/background-work/background-tasks/uidt
- **Android Developers — Media3 background playback:** https://developer.android.com/media/media3/session/background-playback
- **Android Developers — Android notification runtime permission:** https://developer.android.com/develop/ui/views/notifications/notification-permission
- **Android Developers — Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — Coroutines best practices:** https://developer.android.com/kotlin/coroutines/coroutines-best-practices

**Cách sử dụng:** Đối chiếu **API level, target SDK, AndroidX version, loại công việc và permission** của ứng dụng thật. Những snippet của bài phục vụ việc học và có thể cần dependency injection, tài nguyên media và cấu hình project trước khi biên dịch. Bài soạn không phải kết quả build/test trên thiết bị.

## 22. Ghi nhớ

**Coroutine** là công cụ bất đồng bộ giúp ứng dụng Kotlin xử lý dữ liệu và tương tác UI trong một scope có vòng đời rõ. Nó **không** khiến một tác vụ tự sống qua process death. **WorkManager** phù hợp với công việc nền có thể hoãn, có điều kiện và cần được lưu lịch/retry. **Foreground service** phù hợp với một số hoạt động **đang diễn ra, người dùng nhận biết**, có notification, type, permissions và giới hạn riêng. **BroadcastReceiver** chỉ nhận sự kiện nhanh hoặc chuyển tín hiệu tới scheduler thích hợp.

Trong một sổ tay offline-first, lựa chọn tốt thường là **kết hợp**: ViewModel coroutine nhận thao tác, Room transaction lưu ghi chú và outbox, WorkManager gửi khi có mạng, Compose đọc Flow để phản ánh trạng thái thật. Nếu người dùng phát audio liên tục, media playback service có vòng đời riêng và khả năng dừng. Không vì một nhiệm vụ có thể hoãn mà khởi chạy FGS, cũng không vì một nhiệm vụ cần tiếp tục sau khi đóng màn hình mà dùng `GlobalScope`.

Hãy quyết định từ **SLA, vòng đời, độ bền, quyền hệ thống và sự hiện diện của người dùng**, sau đó kiểm chứng bằng test khi mạng mất, process chết, app bị dừng và Android áp dụng quota/FGS restrictions. Một kiến trúc đúng không hứa chạy vô hạn; nó **lưu đúng dữ liệu, tiếp tục khi được phép và báo đúng trạng thái**. Đây là nền tảng để kiểm thử trên thiết bị, đo hiệu năng và phát hành ứng dụng Android qua Google Play một cách đáng tin cậy.
