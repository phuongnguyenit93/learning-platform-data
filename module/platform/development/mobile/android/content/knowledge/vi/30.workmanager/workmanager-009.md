# Quan sát tiến độ và trạng thái công việc trên giao diện với WorkManager

## Mục tiêu học tập

Một ứng dụng **Android viết bằng Kotlin và Jetpack Compose** có thể lưu ghi chú vào **Room** ngay cả khi không có mạng, rồi nhờ **WorkManager** tải những thay đổi đang chờ lên server. Khi người dùng nhấn **Đồng bộ ngay**, giao diện nên cho biết: yêu cầu đã được xếp hàng chưa, đang chờ điều kiện nào, đã xử lý bao nhiêu ghi chú, có lỗi và retry không, và thao tác cuối cùng có thành công hay chưa.

Bài học thuộc chương **WorkManager**, trực tiếp giải quyết đề bài **“Quan sát tiến độ và trạng thái công việc trên giao diện”**. Trọng tâm là phân biệt ba nguồn thông tin:

- **WorkInfo.state** biểu diễn vòng đời của một WorkRequest.
- **WorkInfo.progress** mang những số liệu tạm thời do Worker công bố trong khi chạy.
- **WorkInfo.outputData** mang kết quả cuối của một lần thực thi đã kết thúc phù hợp với Result.success/Result.failure.

Bên cạnh đó, **Room/Repository** là nơi giữ sự thật nghiệp vụ lâu dài: ghi chú nào đã được server xác nhận, còn bao nhiêu operation trong outbox, khi nào đồng bộ thành công gần nhất.

Sau bài, bạn có thể:

1. Diễn giải chính xác các trạng thái **ENQUEUED, RUNNING, BLOCKED, SUCCEEDED, FAILED, CANCELLED**.
2. Thiết kế **Data** tiến độ gồm pha, số đơn vị đã hoàn thành, tổng số và kết quả.
3. Dùng **CoroutineWorker.setProgress(...)** với tần suất hợp lý, không nhầm 100% với trạng thái thành công.
4. Quan sát work qua **getWorkInfoByIdFlow(UUID)** hoặc **getWorkInfosForUniqueWorkFlow(name)**.
5. Ánh xạ WorkInfo thành **SyncUiState** trong ViewModel và render qua Compose.
6. Phân biệt **retry**, **cancel**, **enqueue lại**, **constraint** và **WorkRequest ID**.
7. Giữ liên kết đúng work sau xoay màn hình, process recreation và khi có nhiều lần nhấn.
8. Biết khi nào WorkInfo không đủ và cần bảng **Room sync status/history**.
9. Kiểm thử Worker, ViewModel/Flow, UI và các ca mất mạng, chạy lại hoặc chuyển tài khoản.

> **Bối cảnh:** Một ứng dụng ghi chú offline-first: Room lưu outbox và bản ghi, WorkManager upload khi có mạng, ViewModel/StateFlow nối trạng thái với Compose. Các class/ID trong bài là ví dụ để học; code cần import, DI, plugin/dependency và cấu hình phiên bản thư viện phù hợp. Đây chưa phải một dự án Gradle hoàn chỉnh.

## 1. Luồng tương tác: từ một cú nhấn tới kết quả cuối

Giả sử Room có **20 ghi chú đang chờ upload**.

~~~text
T0: Người dùng nhấn Đồng bộ
T1: Request được enqueue, đang chờ mạng
T2: Mạng xuất hiện, Worker bắt đầu RUNNING
T3: Worker công bố 4/20 rồi 8/20 rồi 15/20
T4: Có thể gặp timeout; WorkManager retry/backoff
T5: Worker chạy tiếp hoặc quay lại ENQUEUED
T6: Server đã xác nhận đủ 20, Worker trả Result.success
T7: WorkInfo.state trở thành SUCCEEDED
~~~

**20** ở đây là tổng của **batch được chọn tại đầu lượt chạy**, không nhất thiết là tổng mọi ghi chú còn pending của tài khoản. Nếu người dùng tạo thêm 5 ghi chú khi Worker đang chạy, đợt này có thể thành công đối với 20 ghi chú ban đầu mà outbox vẫn còn 5 bản mới.

Sơ đồ kiến trúc:

~~~mermaid
flowchart TD
    USER["Compose: Đồng bộ"] --> VM["SyncViewModel"]
    VM --> SCHED["Scheduler: enqueue WorkRequest"]
    SCHED --> WM["WorkManager database/scheduler"]
    WM --> WORKER["CoroutineWorker"]
    WORKER --> REPO["NotesRepository + Room outbox"]
    REPO --> API["Server API"]
    WORKER --> PROGRESS["setProgress(Data)"]
    PROGRESS --> WM
    WM --> FLOW["getWorkInfoByIdFlow"]
    FLOW --> VM
    VM --> STATE["StateFlow SyncUiState"]
    STATE --> UI["Compose progress / trạng thái"]
    REPO --> ROOM["Room: pending / ack / conflict"]
    ROOM --> VM
~~~

**WorkInfo không phải toàn bộ trạng thái đồng bộ của tài khoản**. Một WorkRequest có thể kết thúc, bị thay thế hoặc được WorkManager prune khỏi cơ sở dữ liệu lịch sử. Nếu muốn hiển thị số operation pending một cách bền vững, hãy quan sát **Room**.

## 2. Sáu trạng thái WorkInfo.State

| State | Ý nghĩa | Thông điệp UI gợi ý |
|---|---|---|
| **ENQUEUED** | Đã xếp hàng; chờ constraint, thời điểm, tài nguyên hoặc chuẩn bị chạy lại | “Đang chờ thực hiện” |
| **RUNNING** | Worker đang thực thi | “Đang đồng bộ”, progress nếu có |
| **BLOCKED** | Work phụ thuộc vào prerequisite trong một work chain | “Đang chờ bước trước” |
| **SUCCEEDED** | One-time work đã kết thúc bằng Result.success | “Đã hoàn tất lượt đồng bộ” |
| **FAILED** | One-time work kết thúc thất bại | “Đồng bộ thất bại” |
| **CANCELLED** | Work bị hủy, không tiếp tục chạy | “Đã hủy tác vụ” |

**SUCCEEDED, FAILED, CANCELLED** là **terminal states** đối với **OneTimeWorkRequest**. Nếu Worker trả **Result.retry()**, WorkManager thường đưa request về **ENQUEUED** để xếp lịch lại, **không** chuyển nó thành FAILED.

~~~mermaid
stateDiagram-v2
    [*] --> ENQUEUED
    ENQUEUED --> RUNNING: điều kiện/scheduler cho phép
    ENQUEUED --> CANCELLED: user hủy
    RUNNING --> SUCCEEDED: Result.success()
    RUNNING --> FAILED: Result.failure()
    RUNNING --> ENQUEUED: Result.retry() / hệ thống dừng
    RUNNING --> CANCELLED: yêu cầu hủy
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

**BLOCKED** áp dụng khi có work chain cần prerequisite; không dùng nó để suy đoán rằng điện thoại đang mất mạng. **ENQUEUED** cũng không tự chứng minh chính xác nguyên nhân chờ: có thể là network constraint, initial delay, retry backoff, quota hoặc lịch hệ thống.

### PeriodicWorkRequest không giống one-time work

Periodic work chạy nhiều lượt trong vòng đời dài và không chuyển sang **SUCCEEDED** sau mỗi kỳ như one-time work. Nếu cần hiển thị **“Đồng bộ lần cuối lúc 14:30”**, hãy lưu thời điểm server ack tại Room/repository chứ không chờ một terminal SUCCEEDED của periodic request.

### runAttemptCount khác số item đã xử lý

**WorkInfo.runAttemptCount** là thông tin số lần thực thi/attempt liên quan WorkManager, không phải 3/20 ghi chú đã đồng bộ. Khi ENQUEUED sau một lần RUNNING, nguyên nhân có thể do retry hoặc do hệ thống dừng; không tự dùng runAttemptCount để khẳng định một lỗi mạng cụ thể.

## 3. WorkInfo: thông tin nào để đọc và thông tin nào không nên suy đoán?

**WorkInfo** có các thuộc tính quan trọng:

- **id: UUID** định danh một WorkRequest cụ thể.
- **state: WorkInfo.State** là vòng đời.
- **progress: Data** là tiến độ được Worker lưu trong khi chạy.
- **outputData: Data** là kết quả do Worker trả khi thành công/thất bại.
- **tags: Set<String>** dùng để nhóm/truy vấn work.
- **runAttemptCount** và các thuộc tính bổ sung tùy API/version giúp chẩn đoán.

Ví dụ:

~~~text
Khi đang RUNNING:
  progress = {
    phase: "UPLOAD",
    processed: 8,
    total: 20
  }

Sau SUCCEEDED:
  outputData = {
    synced_count: 20
  }
~~~

**Progress chỉ có ý nghĩa khi work đang chạy**. Đừng cố lấy progress từ WorkInfo của job đã kết thúc rồi xem đó là lịch sử lâu dài. **outputData** là summary cuối của WorkRequest; nếu cần lịch sử nghiệp vụ nhiều ngày, hãy lưu trong Room.

### Data không phải một kho dữ liệu tùy ý

**Data** hỗ trợ các giá trị primitive, String, những mảng được API hỗ trợ; WorkManager giới hạn Data đã được serialize ở **10.240 byte**. Không đưa ảnh, nội dung ghi chú, danh sách 10.000 ID, access token hoặc JSON lớn vào progress/outputData. Thay vào đó lưu dữ liệu lớn trong Room/file và chỉ gửi số đo ngắn, mã trạng thái không nhạy cảm.

### WorkInfo có thể null

**getWorkInfoByIdFlow(id)** có thể phát **null** khi ID chưa tồn tại trong WorkManager (chưa enqueue hoàn tất, bị prune, nhầm ID). Null **không có nghĩa là thành công hoặc thất bại**. UI nên hiển thị “Đang tìm/đăng ký công việc” hoặc “Không còn thông tin về tác vụ” theo nguồn trạng thái có sẵn.

## 4. Định nghĩa hợp đồng Data và số đo tiến độ

Worker và ViewModel nên dùng chung khóa, tránh mỗi nơi viết một tên:

~~~kotlin
object SyncKeys {
    const val PHASE = "phase"
    const val PROCESSED = "processed"
    const val TOTAL = "total"
    const val SYNCED_COUNT = "synced_count"
    const val ERROR_CODE = "error_code"

    const val PHASE_PREPARE = "PREPARE"
    const val PHASE_UPLOAD = "UPLOAD"
}
~~~

Trong ví dụ:

- **PROCESSED** đếm các ghi chú server đã ack và Room đã ghi nhận.
- **TOTAL** là số ghi chú của **snapshot batch** đang chạy.
- **PHASE** là mã giai đoạn được UI map thành chuỗi dịch được.
- **SYNCED_COUNT** là kết quả cuối sau thành công.
- **ERROR_CODE** là mã lỗi được kiểm soát, không phải raw exception/token.

| Dữ kiện | Cách trình bày |
|---|---|
| Chưa biết tổng số | Progress bar không xác định |
| 4 trên 20 item | 20%, nhãn “4/20 ghi chú” |
| total=0 | Không chia 0; có thể kết thúc ngay |
| total đang thay đổi | Cần snapshot ổn định hoặc nhãn rõ phạm vi |
| processed=total nhưng Worker vẫn chạy | Chưa hiện “Hoàn tất” trước SUCCEEDED |
| Request bị retry, progress quay lại 0 | Trạng thái hiện hành của attempt mới; số thực tế bền vững lấy từ Room |

### Tiến độ theo items, bytes hay phases?

**8/20 notes** không chắc bằng 40% thời gian nếu 1 note có ảnh đính kèm 100 MB. Với upload files, có thể dùng **uploadedBytes/totalBytes**, nhưng chỉ gọi hoàn tất sau server ack. Nếu không thể có mẫu số đáng tin, hiển thị “Đang chuẩn bị” hoặc “Đang tải…” bằng **indeterminate progress**; độ chính xác quan trọng hơn một con số phần trăm đẹp.

## 5. CoroutineWorker báo cáo tiến độ bằng setProgress

Worker sau minh họa một lần upload **20 pending note IDs** đã có trong Room. Repository chịu trách nhiệm đảm bảo idempotency, conflict, session và acknowledgment.

~~~kotlin
interface PendingNotesRepository {
    suspend fun pendingNoteIds(): List<String>

    // Hoàn tất sau khi server đã ack và Room
    // commit trạng thái tương ứng.
    suspend fun uploadOneIdempotently(noteId: String)
}

class NotesSyncWorker(
    appContext: Context,
    workerParams: WorkerParameters,
    private val repository: PendingNotesRepository
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        return try {
            setProgress(
                workDataOf(
                    SyncKeys.PHASE to SyncKeys.PHASE_PREPARE
                )
            )

            val ids = repository.pendingNoteIds()
            val total = ids.size

            setProgress(
                workDataOf(
                    SyncKeys.PHASE to SyncKeys.PHASE_UPLOAD,
                    SyncKeys.PROCESSED to 0,
                    SyncKeys.TOTAL to total
                )
            )

            var processed = 0
            for (id in ids) {
                currentCoroutineContext().ensureActive()
                repository.uploadOneIdempotently(id)
                processed++

                setProgress(
                    workDataOf(
                        SyncKeys.PHASE to SyncKeys.PHASE_UPLOAD,
                        SyncKeys.PROCESSED to processed,
                        SyncKeys.TOTAL to total
                    )
                )
            }

            Result.success(
                workDataOf(
                    SyncKeys.SYNCED_COUNT to processed
                )
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            Result.retry()
        } catch (unexpected: Exception) {
            Result.failure(
                workDataOf(
                    SyncKeys.ERROR_CODE to "SYNC_FAILED"
                )
            )
        }
    }
}
~~~

**Điều kiện áp dụng:**

- **PendingNotesRepository** là interface của dự án. WorkManager không mặc định inject dependency vào Worker constructor; cần **WorkerFactory** hoặc **Hilt assisted injection**.
- **setProgress(Data)** là API suspending trong CoroutineWorker; các kiểu Worker khác có **setProgressAsync(...)**.
- **CancellationException** phải được ném tiếp; không đổi cancellation thành Result.failure.
- Đoạn catch IOException chỉ minh họa retry lỗi I/O. **401/403** không nên retry vô hạn, **409/412** cần conflict resolution, **429** cần backoff. Repository nên phân loại rõ những tình huống ấy.
- **Result.success** chỉ chứng minh snapshot batch đã xong. Nếu người dùng tạo thêm note mới lúc work đang chạy, outbox có thể vẫn còn pending.
- Nếu server đã commit nhưng response bị mất, retry phải giữ **operation ID idempotent**; WorkManager không tự chống tạo bản ghi trùng trên server.

### Trạng thái chạy và cập nhật progress có thể bị dừng

WorkManager có quyền stop/reschedule Worker theo ràng buộc hệ thống. Khi bị hủy hoặc stop, code phải hợp tác với coroutine cancellation và lưu checkpoint nghiệp vụ ở Room. **setProgress** không phải transaction thay thế cho việc đánh dấu operation đã ack.

## 6. Giới hạn tần suất cập nhật để không gây tải phụ

WorkManager phải lưu và thông báo progress. Đừng gọi setProgress **mỗi byte upload** hoặc mỗi frame; điều đó có thể tạo rất nhiều thao tác database.

Một chính sách mẫu: chỉ cập nhật khi phần trăm nguyên tăng hoặc đã xử lý hết batch.

~~~kotlin
fun shouldReport(
    processed: Int,
    total: Int,
    previousPercent: Int
): Boolean {
    if (total <= 0) return false

    val percent = processed.toLong() * 100 / total
    return (
        processed == total ||
        percent > previousPercent
    )
}
~~~

**Đây không phải quy tắc bắt buộc**. Với task dài có nhiều phase/bytes, có thể giới hạn thêm theo thời gian và luôn gửi khi chuyển phase. Không giảm tần suất đến mức người dùng không biết tác vụ còn hoạt động.

### Tại sao 100% chưa phải SUCCEEDED?

**processed == total** có thể xảy ra ngay trước khi Worker finalize checksum, ghi snapshot Room hoặc trả Result.success. UI chỉ nên nói **“Đã xử lý 20/20 · Đang hoàn tất”** nếu state vẫn RUNNING. Chỉ khi **WorkInfo.state == SUCCEEDED** mới hiện kết quả cuối của WorkRequest.

## 7. Enqueue một WorkRequest và giữ UUID

Ví dụ one-time work **không dùng unique work** để minh họa quan sát chính xác một request:

~~~kotlin
class NotesSyncScheduler(
    private val workManager: WorkManager
) {
    fun enqueueOneShot(): UUID {
        val request =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .addTag("notes-sync")
                .build()

        workManager.enqueue(request)
        return request.id
    }

    fun cancel(workId: UUID) {
        workManager.cancelWorkById(workId)
    }
}
~~~

**enqueue trả Operation bất đồng bộ**; một UUID vừa sinh ra chưa tự chứng minh WorkRequest đã được ghi thành công trong WorkManager. Có thể quan sát **Operation** để phân biệt đăng ký thành công/thất bại hoặc theo dõi WorkInfo xuất hiện.

**Quan trọng:** một request mới được enqueue sau mỗi lần nhấn có thể làm nhiều Workers upload cùng outbox. Đoạn này dành cho một thao tác one-shot được UI chặn double-tap; production cần **unique work**, claim/lease trong Room hoặc cơ chế ownership thích hợp như mục 13. **WorkRequest ID** không tự bảo vệ khỏi gửi trùng nghiệp vụ.

**Cancel** chỉ yêu cầu WorkManager ngừng thực thi; nó không rollback HTTP upload đã được server commit. Khi người dùng bấm Hủy, UI nên chờ WorkInfo xác nhận trạng thái hoặc thông báo rằng “Đang yêu cầu hủy”, không tuyên bố đã thu hồi remote data.

## 8. Ánh xạ WorkInfo sang UI state có kiểu

Compose không nên trực tiếp biết tên Data keys và enum WorkInfo.State. ViewModel chuyển dữ liệu WorkManager thành một model bất biến:

~~~kotlin
sealed interface SyncUiState {
    data object Idle : SyncUiState
    data object LookingUp : SyncUiState

    data class Queued(
        val runAttemptCount: Int
    ) : SyncUiState

    data object Blocked : SyncUiState

    data class Running(
        val processed: Int?,
        val total: Int?,
        val phase: String?
    ) : SyncUiState

    data class Succeeded(
        val syncedCount: Int
    ) : SyncUiState

    data class Failed(
        val errorCode: String
    ) : SyncUiState

    data object Cancelled : SyncUiState
    data object Unavailable : SyncUiState
}
~~~

Mapping thuần Kotlin:

~~~kotlin
fun WorkInfo?.toSyncUiState(): SyncUiState {
    val info = this ?: return SyncUiState.LookingUp

    return when (info.state) {
        WorkInfo.State.ENQUEUED ->
            SyncUiState.Queued(info.runAttemptCount)

        WorkInfo.State.BLOCKED ->
            SyncUiState.Blocked

        WorkInfo.State.RUNNING -> {
            val done = info.progress.getInt(
                SyncKeys.PROCESSED,
                -1
            )
            val total = info.progress.getInt(
                SyncKeys.TOTAL,
                -1
            )

            SyncUiState.Running(
                processed = done.takeIf { it >= 0 },
                total = total.takeIf { it >= 0 },
                phase = info.progress.getString(
                    SyncKeys.PHASE
                )
            )
        }

        WorkInfo.State.SUCCEEDED ->
            SyncUiState.Succeeded(
                syncedCount = info.outputData.getInt(
                    SyncKeys.SYNCED_COUNT,
                    0
                )
            )

        WorkInfo.State.FAILED ->
            SyncUiState.Failed(
                errorCode = info.outputData.getString(
                    SyncKeys.ERROR_CODE
                ) ?: "UNKNOWN"
            )

        WorkInfo.State.CANCELLED ->
            SyncUiState.Cancelled
    }
}
~~~

**LookingUp** là trạng thái của ứng dụng khi WorkInfo null, không phải WorkInfo.State. Nếu ID không hợp lệ hoặc quá hạn quan sát, có thể chuyển **Unavailable** theo chính sách recovery riêng. Không kết luận null nghĩa là công việc đã thành công.

**Không mặc định processed=0 khi Worker chưa báo tổng số**. Null có ý nghĩa “không biết”, phù hợp với progress bar không xác định. **Succeeded** lấy số kết quả từ outputData, không lấy progress sau khi Worker kết thúc.

### Mã trạng thái không phải văn bản người dùng

~~~kotlin
fun statusMessage(state: SyncUiState): String =
    when (state) {
        SyncUiState.Idle -> "Chưa đồng bộ"
        SyncUiState.LookingUp -> "Đang xác định tác vụ"
        is SyncUiState.Queued -> "Đang chờ thực hiện"
        SyncUiState.Blocked -> "Chờ bước trước"
        is SyncUiState.Running -> "Đang đồng bộ"
        is SyncUiState.Succeeded -> "Lượt đồng bộ hoàn tất"
        is SyncUiState.Failed -> "Không thể đồng bộ"
        SyncUiState.Cancelled -> "Đã hủy"
        SyncUiState.Unavailable ->
            "Không tìm thấy lịch sử công việc"
    }
~~~

Trong app thật, đặt thông điệp trong **strings.xml** (kể cả plurals), map mã lỗi sang thông điệp phù hợp và không hiển thị raw stack trace, HTTP headers hoặc bearer token.

## 9. getWorkInfoByIdFlow trong ViewModel

WorkManager **2.9.0+** cung cấp **getWorkInfoByIdFlow(UUID): Flow<WorkInfo?>**. Tầng ViewModel có thể giữ UUID trong **SavedStateHandle** và đổi nguồn quan sát khi ID thay đổi.

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class SyncViewModel(
    private val workManager: WorkManager,
    private val scheduler: NotesSyncScheduler,
    private val savedState: SavedStateHandle
) : ViewModel() {

    private val selectedWorkId: StateFlow<String> =
        savedState.getStateFlow(
            "sync_work_id",
            ""
        )

    val uiState: StateFlow<SyncUiState> =
        selectedWorkId
            .flatMapLatest { text ->
                if (text.isBlank()) {
                    flowOf(SyncUiState.Idle)
                } else {
                    val id = runCatching {
                        UUID.fromString(text)
                    }.getOrNull()

                    if (id == null) {
                        flowOf(SyncUiState.Unavailable)
                    } else {
                        workManager
                            .getWorkInfoByIdFlow(id)
                            .map { info ->
                                info.toSyncUiState()
                            }
                    }
                }
            }
            .stateIn(
                scope = viewModelScope,
                started =
                    SharingStarted.WhileSubscribed(5_000),
                initialValue = SyncUiState.Idle
            )

    fun startOneShot() {
        // Bản demo: một work mỗi lần cho màn hình.
        if (selectedWorkId.value.isNotBlank()) return

        val requestId = scheduler.enqueueOneShot()
        savedState["sync_work_id"] =
            requestId.toString()
    }

    fun cancelSelected() {
        val id = runCatching {
            UUID.fromString(selectedWorkId.value)
        }.getOrNull() ?: return

        scheduler.cancel(id)
    }

    fun clearFinishedSelection() {
        when (uiState.value) {
            is SyncUiState.Succeeded,
            is SyncUiState.Failed,
            SyncUiState.Cancelled,
            SyncUiState.Unavailable ->
                savedState["sync_work_id"] = ""

            else -> Unit
        }
    }
}
~~~

**Cần import:** **androidx.lifecycle.ViewModel**, **SavedStateHandle**, **viewModelScope**, **kotlinx.coroutines.flow.StateFlow/flowOf/flatMapLatest/map/stateIn/SharingStarted**, **androidx.work.WorkManager**, **java.util.UUID**, **ExperimentalCoroutinesApi**.

**Đây là ví dụ quan sát một request**, không phải khóa tạo work ở cấp hệ thống. Nếu có hai màn hình/process tạo đồng bộ, điều kiện selectedWorkId ở ViewModel không đủ chống duplicate. Cần **unique work hoặc claim outbox trong Room** theo mục 12 và 13.

### flatMapLatest chỉ đổi observer

Khi selectedWorkId đổi từ A sang B, flatMapLatest dừng thu thập **WorkInfo A** rồi bắt đầu **WorkInfo B**. **WorkRequest A không bị hủy**; để hủy A cần gọi cancelWorkById(A) rõ ràng.

### stateIn giúp Compose nhận state hiện tại

**stateIn(viewModelScope, WhileSubscribed)** chia sẻ stream cho những composable đang quan sát. Khi UI đi nền, collectAsStateWithLifecycle có thể dừng collect nhưng WorkManager vẫn tiếp tục thực thi; sau khi quay lại, UI đọc WorkInfo mới nhất.

**SavedStateHandle chỉ giữ UUID nhỏ**, không nên lưu toàn bộ WorkInfo, progress history hoặc nội dung ghi chú ở đó. Nó có cơ chế restoration qua một số lần process recreation, nhưng không thay kho lịch sử bền vững; nếu ID đã bị prune, dùng Room/unique name theo yêu cầu.

## 10. Compose hiển thị tiến độ xác định và không xác định

Route Compose lấy state theo lifecycle:

~~~kotlin
@Composable
fun NotesSyncRoute(
    viewModel: SyncViewModel
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    NotesSyncPanel(
        state = state,
        onStart = viewModel::startOneShot,
        onCancel = viewModel::cancelSelected,
        onNewRun = viewModel::clearFinishedSelection
    )
}
~~~

Composable nhận trạng thái và callbacks, không gọi WorkManager mỗi lần render:

~~~kotlin
@Composable
fun NotesSyncPanel(
    state: SyncUiState,
    onStart: () -> Unit,
    onCancel: () -> Unit,
    onNewRun: () -> Unit
) {
    Column {
        Text(statusMessage(state))

        when (state) {
            SyncUiState.Idle -> {
                Button(onClick = onStart) {
                    Text("Đồng bộ ngay")
                }
            }

            SyncUiState.LookingUp -> {
                CircularProgressIndicator()
            }

            is SyncUiState.Queued,
            SyncUiState.Blocked -> {
                CircularProgressIndicator()
                Text("Tác vụ đang chờ")
                OutlinedButton(onClick = onCancel) {
                    Text("Yêu cầu hủy")
                }
            }

            is SyncUiState.Running -> {
                val done = state.processed
                val total = state.total

                if (
                    done != null &&
                    total != null &&
                    total > 0 &&
                    done in 0..total
                ) {
                    LinearProgressIndicator(
                        progress = {
                            done.toFloat() / total
                        },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Text(
                        done.toString() + "/" +
                            total.toString() + " ghi chú"
                    )
                } else {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                OutlinedButton(onClick = onCancel) {
                    Text("Yêu cầu hủy")
                }
            }

            is SyncUiState.Succeeded -> {
                Text(
                    "Đã xử lý " +
                        state.syncedCount + " ghi chú"
                )
                Button(onClick = onNewRun) {
                    Text("Đồng bộ lượt khác")
                }
            }

            is SyncUiState.Failed -> {
                Text("Đồng bộ không hoàn tất")
                Button(onClick = onNewRun) {
                    Text("Bắt đầu lượt mới")
                }
            }

            SyncUiState.Cancelled -> {
                Text("Công việc đã hủy")
                Button(onClick = onNewRun) {
                    Text("Bắt đầu lượt mới")
                }
            }

            SyncUiState.Unavailable -> {
                Text("Không còn WorkInfo tương ứng")
                Button(onClick = onNewRun) {
                    Text("Chọn lượt khác")
                }
            }
        }
    }
}
~~~

**Tùy phiên bản Compose Material3**, overload **LinearProgressIndicator(progress = { fraction })** có thể khác signature cũ nhận Float. Kiểm tra dependency đang dùng, import Compose Material3, Foundation, Lifecycle Compose.

**Tránh chia 0:** Khi total=null hoặc 0, UI hiển thị thanh indeterminate. **100% progress chưa phải SUCCEEDED** nếu WorkInfo.state vẫn RUNNING; UX có thể hiển thị “Đang hoàn tất” trong lúc chờ ack/commit cuối.

### Accessibility và trạng thái

Progress nên có nhãn bằng chữ, hỗ trợ semantics/TalkBack và không đọc loa mỗi 1% quá dày. Mã **PHASE** nên map thành nhãn như “Đang chuẩn bị” / “Đang tải ghi chú” thay vì hiển thị nguyên tên enum kỹ thuật. Khi bấm Hủy, UI chỉ yêu cầu WorkManager cancel và chờ state xác nhận, không tuyên bố rollback server.

### Không collect trực tiếp không kiểm soát trong Composable

Gọi collectAsStateWithLifecycle với StateFlow từ ViewModel giúp tránh khởi tạo nhiều collectors sau mỗi recomposition. Với app Fragment/View truyền thống, có thể dùng **getWorkInfoByIdLiveData(id).observe(viewLifecycleOwner)** và ánh xạ WorkInfo tương tự.

## 11. Quan sát không đồng nghĩa điều khiển công việc

Ba hành động cần tách:

~~~text
UI collect WorkInfo     → biết trạng thái
UI ngừng collect        → Worker vẫn có thể chạy
UI cancelWorkById       → yêu cầu hủy Worker
UI đổi workId           → đổi tác vụ đang quan sát
~~~

**Dừng quan sát không hủy Worker.** **Hủy Worker không đồng nghĩa dữ liệu server vừa tải lên được hoàn tác.** Một HTTP request có thể đã commit trước khi WorkManager dừng. Repository cần idempotency key, checkpoint Room và policy riêng nếu người dùng muốn hoàn tác nghiệp vụ.

Khi vào background, **WorkManager** có thể bị hoãn hoặc stop/reschedule do hệ thống; UI không được suy đoán rằng một request ENQUEUED có lịch chạy chính xác. Work constraints và scheduler quyết định thời điểm phù hợp.

## 12. Quan sát theo unique work name hoặc tag

Khi UI không có sẵn WorkRequest UUID, WorkManager hỗ trợ các API quan sát khác:

| Cách tìm | API Flow (WorkManager 2.9.0+) | Kết quả |
|---|---|---|
| Theo ID | **getWorkInfoByIdFlow(id)** | Một WorkInfo? |
| Theo unique name | **getWorkInfosForUniqueWorkFlow(name)** | List<WorkInfo> của work chain |
| Theo tag | **getWorkInfosByTagFlow(tag)** | List<WorkInfo> cùng tag |
| Theo WorkQuery | **getWorkInfosFlow(query)** | List<WorkInfo> được lọc |

~~~kotlin
fun observeUniqueSync(
    wm: WorkManager,
    uniqueName: String
): Flow<List<WorkInfo>> =
    wm.getWorkInfosForUniqueWorkFlow(
        uniqueName
    )

fun observeByTag(
    wm: WorkManager
): Flow<List<WorkInfo>> =
    wm.getWorkInfosByTagFlow("notes-sync")
~~~

**Quan trọng:** các API theo tên/tag trả **danh sách**, không tự chọn một work duy nhất. Chain có thể chứa work đã SUCCEEDED, BLOCKED, RUNNING và nhiều nhánh khác nhau. **Không tùy tiện lấy phần tử cuối** rồi kết luận đó là “work mới nhất”; API không mặc nhiên bảo đảm thứ tự phù hợp với nghiệp vụ.

Lọc work chưa kết thúc:

~~~kotlin
fun activeWorkInfos(
    infos: List<WorkInfo>
): List<WorkInfo> =
    infos.filter { info ->
        !info.state.isFinished
    }
~~~

Với một active work, có thể render nó. Nếu nhiều active work, hãy hiển thị tổng quan hoặc xác định đúng UUID theo **syncSessionId** của một job registry trong Room. Nếu không có active nhưng có nhiều terminal records, cần định nghĩa cách chọn lượt cuối (ví dụ theo session record), không suy đoán từ thứ tự list.

### Tên unique work phải gắn với tài khoản

Một ví dụ là **notes-sync:<account-key>**. Với nhiều workspace, tên còn cần scope workspace; account-key không nên là secret xuất hiện nguyên dạng trong log/analytics. Đừng reuse WorkInfo tài khoản A khi user đã chuyển sang B.

## 13. KEEP và bẫy ID của request vừa tạo

Ví dụ:

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .build()

workManager.enqueueUniqueWork(
    "notes-sync-account-A",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Khi đã có một unique work **chưa kết thúc** cùng tên, **KEEP có thể giữ work cũ và bỏ qua request mới**.

~~~text
Work thật: UUID A, RUNNING, progress=8/20
User nhấn Đồng bộ thêm lần nữa
Ứng dụng tạo request UUID B và enqueueUniqueWork KEEP
B không được enqueue
UI quan sát getWorkInfoByIdFlow(B) -> null
A vẫn đang chạy, nhưng UI lại hiện không có công việc
~~~

**Giải pháp:** quan sát bằng **unique name**, chọn đúng WorkInfo đang hoạt động theo chính sách rõ, hoặc dùng work UUID thật đã persist trong một job registry. **Không theo dõi request.id mới nếu nó có khả năng bị KEEP bỏ qua**.

### So sánh các chính sách

| Policy | Ý nghĩa cơ bản | Ảnh hưởng UI |
|---|---|---|
| **KEEP** | Không thay công việc chưa hoàn tất cùng tên | Tiếp tục theo dõi work hiện hành |
| **REPLACE/CANCEL_AND_REENQUEUE** | Hủy/thay work đang tồn tại theo API/version | Work cũ có thể CANCELLED, WorkRequest ID đổi |
| **APPEND** | Nối work vào chain | Có thể quan sát nhiều trạng thái BLOCKED/RUNNING |
| **APPEND_OR_REPLACE** | Append hoặc tạo chuỗi mới khi chain lỗi theo semantics API | Cần test dependency/terminal states |

**Không chọn REPLACE chỉ để xóa progress cũ và chạy lại từ 0**. Một HTTP request server đã commit có thể không rollback khi work bị cancel; đồng bộ bắt buộc phải idempotent.

**KEEP có thể bỏ một trigger mới** khi work cùng tên đang chạy. Nếu outbox nhận thêm ghi chú trong lúc worker đang xử lý snapshot, cần cơ chế drain/continuation hoặc một trigger khác sau khi công việc hiện tại kết thúc.

### WorkRequest ID không phải outbox operation ID

**WorkRequest UUID** chỉ định danh một lần lên lịch. **Outbox operationId** xác định một intent cập nhật/xóa gửi server, phải giữ bền vững qua retry và có thể được xử lý bởi những WorkRequests khác nhau khi khôi phục. Không coi WorkRequest thành công là bằng chứng mọi thay đổi mọi thời điểm đều đã đồng bộ.

## 14. Retry, backoff và progress qua các attempt

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Compose
    participant WM as WorkManager
    participant W as Worker
    participant API as Server
    User->>UI: Đồng bộ
    UI->>WM: enqueue
    WM-->>UI: ENQUEUED
    WM->>W: RUNNING attempt 1
    W-->>UI: Progress 4/20
    W->>API: Upload tiếp
    API-->>W: Timeout
    W-->>WM: Result.retry()
    WM-->>UI: ENQUEUED
    WM->>W: RUNNING attempt 2
    W-->>UI: Progress batch mới
    W->>API: Upload pending
    API-->>W: ACK
    W-->>WM: Result.success()
    WM-->>UI: SUCCEEDED
~~~

**Progress của attempt 1 không chắc là baseline của attempt 2**. Sau retry, Worker có thể lấy snapshot số pending mới và số processed bắt đầu từ 0. Muốn hiển thị tổng số đã ACK xuyên qua nhiều attempt/process, nên truy vấn Room outbox thay vì trông vào WorkInfo.progress cũ.

### ENQUEUED không tự nói vì sao đang chờ

Một ENQUEUED sau RUNNING có thể do retry, bị hệ thống dừng hoặc constraint không còn thỏa. **runAttemptCount > 0 chưa đủ** để hiện thông điệp chính xác “Mất mạng”. Nếu cần lý do cụ thể, Worker/repository phải ghi lastRetryReason bền vững và bảo vệ privacy, hoặc chẩn đoán stopReason trên API/version hỗ trợ.

**Thời gian backoff không phải ETA chính xác**: WorkManager chịu constraint, scheduler, Doze và quota. Không hứa “sẽ chạy đúng sau 30 giây” chỉ vì backoff đã được cấu hình 30 giây.

### Lỗi nào retry và lỗi nào cần người dùng xử lý?

| Lỗi | Hướng xử lý | UI |
|---|---|---|
| IOException/timeout/5xx tạm thời | Result.retry với operation ID cũ | Sẽ thử lại |
| 429 | Tôn trọng Retry-After/backoff | Chờ theo policy |
| 401 | Refresh auth hoặc yêu cầu login | Cần đăng nhập |
| 403 | Dừng vì không có quyền | Không đủ quyền |
| 409/412 | Ghi conflict trong Room, không retry mù | Cần giải quyết xung đột |
| 400/422 payload sai | Result.failure với error code | Không thể gửi dữ liệu sai |
| Room ACK transaction lỗi | Không tuyên bố đã sync, recovery | Lỗi lưu trạng thái đồng bộ |

**WorkInfo.outputData có thể mang errorCode ngắn**, nhưng thông tin chi tiết, draft và operation IDs phải ở kho an toàn, không đưa token/nội dung cá nhân vào Data.

### HTTP side effects không tự idempotent

Nếu server commit note rồi response mất, Worker retry **cùng outbox operation ID/payload** để lấy lại receipt; nếu backend không hỗ trợ receipts, repository cần reconcile từ server. WorkManager không cung cấp distributed transaction giữa mạng và Room.

## 15. Hủy công việc không phải hoàn tác đồng bộ

Có thể hủy một WorkRequest đang được quan sát:

~~~kotlin
fun requestCancelSync(
    workManager: WorkManager,
    workId: UUID
) {
    workManager.cancelWorkById(workId)
}
~~~

Khi người dùng bấm **Hủy**, UI nên cho biết **đang yêu cầu hủy** cho tới khi WorkInfo phản ánh trạng thái mới. Không tuyên bố rằng server sẽ hoàn tác các thao tác đã xác nhận.

Ví dụ Worker đã gửi được 8/20 note rồi nhận cancellation:

- 8 note đã nhận ACK giữ nguyên trạng thái đồng bộ trong Room.
- 12 note còn chờ được giữ trong outbox.
- Một lần sync sau có thể tiếp tục pending notes.
- Nếu user muốn xóa một thay đổi đã commit, cần nghiệp vụ undo/revision riêng.

### Coroutine cancellation phải hợp tác

~~~kotlin
for (noteId in pendingIds) {
    currentCoroutineContext().ensureActive()
    repository.uploadOneIdempotently(noteId)
}
~~~

Không bắt CancellationException rồi trả Result.success nếu công việc chưa thực sự hoàn tất. Tuy vậy, **một HTTP request có thể đã đến server trước khi coroutine bị hủy**, nên lần retry tiếp theo phải idempotent và reconcile.

**Không phải mọi tác vụ đều nên có nút Hủy**. Một migration dữ liệu đang commit hoặc một bước security cleanup bắt buộc có thể cần policy khác. Nếu cho hủy, hãy giải thích rõ đó là dừng phần công việc còn lại.

## 16. Room lưu tiến độ nghiệp vụ dài hạn

WorkInfo chỉ mô tả một WorkRequest. Với ứng dụng offline-first, câu hỏi **“Ghi chú của tôi đã lên server chưa?”** không thể trả lời bền vững chỉ từ một thanh progress của Worker.

Một bảng lịch sử đồng bộ có thể có:

~~~kotlin
@Entity(
    tableName = "sync_sessions",
    indices = [Index(value = ["accountId"])]
)
data class SyncSessionEntity(
    @PrimaryKey val sessionId: String,
    val accountId: String,
    val workId: String?,
    val startedAt: Long,
    val lastUpdatedAt: Long,
    val acknowledgedCount: Int,
    val pendingCount: Int,
    val lastSuccessfulAt: Long?,
    val lastErrorCode: String?
)
~~~

**Đây là lựa chọn kiến trúc, không bắt buộc cho app nhỏ**. Ứng dụng chỉ có một lượt sync tại một thời điểm có thể lưu **lastSuccessfulSyncAt** và query outbox pending; không nhất thiết cần bảng sessions.

### Kết hợp WorkInfo Flow với Room Flow

~~~text
WorkInfo:
  Worker đang RUNNING, progress 8/20

Room:
  8 operation đã ack
  12 pending
  1 conflict cần giải quyết
  Lần sync thành công gần nhất: ngày X

ViewModel:
  combine/work mapping → SyncScreenUiState

Compose:
  Status kỹ thuật + tiến độ tạm
  Số pending và conflict nghiệp vụ bền vững
~~~

Một màn hình có thể hiển thị **“Lượt đồng bộ vừa xong; còn 3 ghi chú mới đang chờ”** nếu Worker SUCCEEDED nhưng người dùng đã tạo thêm thao tác trong lúc nó chạy. Điều đó chính xác hơn “Tất cả dữ liệu đã đồng bộ”.

**WorkManager progress và transaction Room không atomic với nhau**. Nếu crash sau Room ACK nhưng trước setProgress, progress có thể tụt sau state thật. Room mới là căn cứ xác nhận ghi chú đã được server xử lý.

### Không lưu dữ liệu nhạy cảm vào WorkManager Data

WorkInfo, tags và outputData có thể tồn tại trong WorkManager database và đi qua công cụ chẩn đoán. Dùng ID không nhạy cảm/opaque, mã lỗi ngắn, số đếm. Tránh raw token, nội dung ghi chú, tên file riêng tư và payload lớn.

## 17. Process recreation, navigation và phạm vi tài khoản

### Khi xoay màn hình

ViewModel thường sống qua configuration change, **StateFlow** tiếp tục phản ánh WorkInfo và **collectAsStateWithLifecycle** được thu thập lại. Worker không bị tạo lại chỉ vì Composable recompose.

### Khi app process bị hệ thống kết thúc

WorkManager thiết kế cho **deferrable, persistent work** và có thể lên lịch lại theo chính sách. Tuy nhiên, **SavedStateHandle không phải sổ lưu job IDs vĩnh viễn**. Nếu muốn quay lại đúng tác vụ sau nhiều phiên, cần:

- Unique work name có scope rõ và truy vấn lại.
- Hoặc lưu **syncSessionId/workId** ở Room nếu là một nghiệp vụ có lịch sử.
- Xử lý WorkInfo null nếu work đã bị prune/không còn được biết.
- Không tự tạo work mới mỗi lần màn hình mở chỉ vì ViewModel được tạo lại.

### Khi đăng xuất hoặc đổi tài khoản

Với tài khoản A đang sync, user chuyển sang B:

1. UI ngừng hiển thị status/progress/dữ liệu của A ngay.
2. ViewModel và source Flow phải được scope theo account/session hiện hành.
3. Unique name/tag/Room outbox theo account, không trộn work A và B.
4. Worker phải kiểm tra session và backend authorization trước khi ghi state; response A không được commit vào projection B.
5. Quyết định cancel/tiếp tục sync A theo chính sách sản phẩm, không tùy tiện mất bản nháp pending.
6. WorkInfo ID của A không tự cấp quyền để xem nội dung của A từ tài khoản B.

**Quan sát WorkInfo đúng ID cũng chưa đủ bảo vệ dữ liệu nếu ViewModel/Repository không được tách theo account**.

## 18. Công việc dài, foreground notification và progress ngoài màn hình

Progress bar Compose chỉ có ích khi app đang hiển thị. Nếu người dùng cần thấy công việc quan trọng kéo dài ngoài ứng dụng, cân nhắc **notification** và foreground theo API Android tương ứng.

WorkManager hỗ trợ **CoroutineWorker.setForeground(ForegroundInfo)** cho một số long-running workers; dưới nền nó có thể sử dụng foreground service để hiển thị notification phù hợp.

Không được suy ra:

- Có progress bar thì mọi công việc đều cần foreground service.
- Foreground work chạy vô thời hạn không bị hạn chế.
- Tạo notification luôn tự đáp ứng permission/foreground service type trên mọi phiên bản Android.
- Expedited work luôn chạy ngay lập tức: nó còn chịu quota và fallback policy.

Với **Android 14+**, cấu hình foreground service type/permission phải khớp loại tác vụ và các quy định hệ thống. Với các phiên bản Android mới hơn, tiếp tục xem tài liệu nền tảng đang dùng vì quota và chính sách nền có thể thay đổi.

**Phân biệt UI và notification:** Có thể dùng một nguồn trạng thái nghiệp vụ/progress để cập nhật cả Compose và notification, nhưng đó là **hai bề mặt hiển thị riêng**. Không gửi tiêu đề/nội dung ghi chú bí mật lên notification màn hình khóa nếu không phù hợp.

### Khi nào không cần WorkManager?

Đổi một cờ theme trong DataStore hoặc ghi một ghi chú vào Room bằng DAO suspend là thao tác ngắn người dùng cần phản hồi ngay. Không enqueue Worker chỉ để thay một Boolean. WorkManager dành cho tác vụ nền cần bền vững qua vòng đời UI, constraint/retry/scheduling rõ ràng.

## 19. Kiểm thử Worker và UI quan sát tiến độ

Một màn hình hiện số 8/20 khi demo không chứng minh rằng logic đúng trong trường hợp mất mạng, request được enqueue lại, WorkInfo null hoặc người dùng logout. Nên chia kiểm thử theo tầng:

| Tầng | Cách kiểm thử | Bất biến cần chứng minh |
|---|---|---|
| **Hàm thuần Kotlin** | JUnit test | Đổi Data/progress sang phần trăm an toàn, không chia 0 |
| **Repository** | Fake API/Room integration | Chỉ tăng số đã ACK sau server ack và local commit |
| **CoroutineWorker** | WorkManager testing + fake repo/WorkerFactory | setProgress phù hợp, Result.success/retry/failure |
| **WorkManager lifecycle** | WorkManagerTestInitHelper/TestDriver | State khi constraint chưa thỏa, chạy khi được mở constraint |
| **ViewModel** | Coroutines TestDispatcher + fake WorkInfo stream | Map đúng state, đổi UUID, ngừng collector cũ |
| **Compose UI** | ComposeTestRule với SyncUiState giả | Spinner/percentage/nút Retry/Cancel và label |
| **End-to-end** | Emulator/thiết bị + mạng yếu | UI theo WorkManager thực, process recreation, offline/online |

### Hàm tính tiến độ độc lập

~~~kotlin
fun progressRatio(
    processed: Int?,
    total: Int?
): Float? {
    if (
        processed == null ||
        total == null ||
        total <= 0 ||
        processed !in 0..total
    ) return null

    return processed.toFloat() / total
}
~~~

Unit test:

~~~kotlin
class ProgressRatioTest {

    @Test
    fun calculatesQuarter() {
        assertEquals(
            0.25f,
            progressRatio(3, 12)
        )
    }

    @Test
    fun noTotalMeansIndeterminate() {
        assertNull(progressRatio(3, null))
        assertNull(progressRatio(0, 0))
        assertNull(progressRatio(15, 12))
    }

    @Test
    fun fullRatioDoesNotImplySuccess() {
        assertEquals(
            1.0f,
            progressRatio(12, 12)
        )
        // WorkInfo.State phải là SUCCEEDED
        // mới được nói job thành công.
    }
}
~~~

**Cần import JUnit @Test/assertEquals/assertNull**. Test cuối chứng minh được một tỷ lệ 100% hợp lệ về số học, không chứng minh Worker đã hoàn tất nghiệp vụ.

### Test Worker dùng fake repository

Ví dụ fake trả đúng ID:

~~~kotlin
class FakePendingNotesRepository(
    private val ids: List<String>
) : PendingNotesRepository {

    val uploaded = mutableListOf<String>()

    override suspend fun pendingNoteIds(): List<String> =
        ids

    override suspend fun uploadOneIdempotently(
        noteId: String
    ) {
        uploaded += noteId
    }
}
~~~

Trong Worker test, dùng một **WorkerFactory/test builder** được cấu hình để inject fake và chạy doWork. Kiểm tra:

1. Batch rỗng trả success với synced_count=0.
2. Batch 12 item upload đủ 12, kết quả cuối synced_count=12.
3. Fake ném IOException giữa chừng: Worker trả retry, những note đã ACK vẫn phải bền vững trong repository thật.
4. Fake ném lỗi permanent: Worker trả failure có error_code.
5. Cancellation giữa vòng lặp: Worker không nói success.
6. setProgress trước khi có TOTAL cho phase PREPARE và sau đó có PROCESSED/TOTAL khi UPLOAD.

**Fake in-memory không chứng minh Room/HTTP idempotency**. Thêm integration test có Room transaction và fake server để kiểm chứng ACK/retry thực tế.

### WorkManagerTestInitHelper và constraints

Với AndroidX WorkManager testing, có thể khởi tạo một **test WorkManager** cùng WorkerFactory, cấu hình TestDriver, enqueue request có network constraint rồi dùng **setAllConstraintsMet(id)** khi test muốn cho Work chạy. Hành vi phụ thuộc test executor/clock và worker coroutine dispatcher; cần đặt các thành phần phù hợp phiên bản WorkManager đang dùng.

Kịch bản:

~~~text
Given:
  Request có NetworkType.CONNECTED
  TestDriver chưa đánh dấu constraints met

Expect:
  Work được đăng ký nhưng chưa bắt đầu upload

When:
  TestDriver.setAllConstraintsMet(request.id)

Expect:
  Worker được phép chạy
  WorkInfo tiến tới trạng thái tương ứng
  Worker fake ghi nhận các thao tác
~~~

**Không giả định WorkManager test lập tức hoàn thành sau enqueue**; test cần chờ luồng WorkInfo hoặc driver đúng cách. Nếu ứng dụng có Hilt WorkerFactory, test phải cấp cùng cấu hình DI.

### ViewModel và Compose test

Dùng fake Flow phát:

~~~text
null
→ WorkInfo ENQUEUED
→ WorkInfo RUNNING(progress=3/12)
→ WorkInfo RUNNING(progress=9/12)
→ WorkInfo SUCCEEDED(outputData synced_count=12)
~~~

Xác minh từng lần mapping sang **LookingUp, Queued, Running(3,12), Running(9,12), Succeeded(12)**. Khi đổi UUID, ViewModel không tiếp tục đọc trạng thái của request cũ.

Trong Compose UI test, thay thế WorkInfo/WorkManager bằng các **SyncUiState** được đưa thẳng vào NotesSyncPanel; kiểm:

- Idle hiện nút Đồng bộ.
- Running(3,12) hiển thị **3/12 ghi chú** và nút Yêu cầu hủy.
- Running(null,null) hiển thị progress không xác định.
- Succeeded(12) hiển thị kết quả và hành động bắt đầu lượt mới.
- Failed hiển thị lỗi thay vì spinner vĩnh viễn.
- Cancelled hiển thị rõ rằng công việc bị hủy, không nói server đã rollback.

## 20. Ma trận 26 ca độc lập cần nghiệm thu

| Mã | Điều kiện độc lập | Kết quả mong đợi |
|---|---|---|
| W01 | Enqueue one-shot request thành công | Có UUID, sau khi đăng ký có WorkInfo |
| W02 | Quan sát UUID trước khi enqueue hoàn tất | WorkInfo null được hiểu là LookingUp |
| W03 | ENQUEUED đang chờ network | UI hiện chờ, không tự suy đoán chính xác ETA |
| W04 | Chain prerequisite chưa xong | WorkInfo BLOCKED, UI đúng thông điệp |
| W05 | RUNNING trước khi có TOTAL | Progress không xác định |
| W06 | RUNNING với processed=3,total=12 | Hiển thị 25%, 3/12 |
| W07 | RUNNING với processed=9,total=12 | Hiển thị 75%, 9/12 |
| W08 | RUNNING với processed=12,total=12 | Progress 100%, chưa nói SUCCEEDED |
| W09 | Worker trả Result.success synced_count=12 | WorkInfo SUCCEEDED, UI báo xong lượt |
| W10 | Worker trả Result.failure có error_code | WorkInfo FAILED, hiển thị lỗi phù hợp |
| W11 | Worker trả Result.retry vì IOException | ENQUEUED/backoff, không bị hiểu là FAILED |
| W12 | Worker attempt 2 có batch mới chỉ còn 3 ID | Progress attempt mới có TOTAL=3 |
| W13 | TOTAL=0 hoặc không xác định | Không chia 0, progress indeterminate hoặc success 0 |
| W14 | User bấm Hủy trong RUNNING | Yêu cầu hủy và quan sát state, không báo server rollback |
| W15 | Worker đã upload 8 trước khi hủy | 8 ACK còn trong Room, phần còn lại pending |
| W16 | Compose recompose nhiều lần | Không enqueue WorkRequest mới ngoài ý định |
| W17 | Fragment/Compose ra nền rồi quay lại | Observer nối lại, Worker vẫn chạy |
| W18 | Xoay màn hình | ViewModel/WorkInfo state được giữ hợp lý |
| W19 | Process death trong Work | WorkManager/repository phục hồi theo policy, UI tra lại ID |
| W20 | WorkInfo đã bị prune/ID sai | Null không được coi success |
| W21 | KEEP gặp work A đang RUNNING, request B bị bỏ | Không quan sát nhầm UUID B |
| W22 | Query unique name trả nhiều WorkInfo | UI chọn/hiển thị theo policy, không dựa thứ tự ngẫu nhiên |
| W23 | User tạo note mới lúc worker upload snapshot | Lượt hiện tại có thể SUCCEEDED nhưng outbox còn pending |
| W24 | Logout A khi status Flow A đang phát | Không hiển thị dữ liệu/progress A ở UI B |
| W25 | HTTP commit thành công nhưng response mất | Retry operation idempotent, không tạo bản ghi server trùng |
| W26 | Periodic work chạy hết một chu kỳ | Không chờ SUCCEEDED để ghi “lần sync vừa xong” |

Mỗi hàng có **trạng thái ban đầu độc lập**. W08 và W09 cố tình tách ra để phân biệt 100% với terminal state; W11 và W12 mô tả hai khía cạnh của retry nhưng khi test cần thiết lập batch/attempt riêng theo giả định của từng ca.

## 21. Bài thực hành: theo dõi 12 ghi chú đang đồng bộ

### Bối cảnh

Ứng dụng ghi chú có **12 operation chờ upload** trong Room. Người dùng mở màn hình Đồng bộ bằng Compose. WorkManager được cấu hình network constraint và một OneTimeWorkRequest có ID tượng trưng **work-01**. Để dễ tính, mỗi operation tương đương một đơn vị tiến độ và server ACK lần lượt.

Kịch bản chính:

| Thời điểm | WorkInfo.state | progress/output | Tình huống |
|---|---|---|---|
| T0 | ENQUEUED | Chưa có progress | Máy chưa có mạng |
| T1 | RUNNING | phase=PREPARE, chưa có total | Mạng đã kết nối |
| T2 | RUNNING | processed=3, total=12 | Ba note đã ACK |
| T3 | RUNNING | processed=9, total=12 | Chín note đã ACK |
| T4 | RUNNING | processed=12, total=12 | Đã gửi batch, đang finalize |
| T5 | SUCCEEDED | outputData.synced_count=12 | Worker đã trả Result.success |

**Các giá trị work-01 và T0–T5 chỉ là ký hiệu học tập**, không phải UUID thực được phép truyền thẳng vào WorkManager.

### Phần A — Ánh xạ giao diện

1. Ở T0, người dùng nhìn thấy gì? Có được báo “đã mất mạng” chỉ vì ENQUEUED không?
2. Ở T1, dùng indicator xác định hay không xác định?
3. Tính tỷ lệ phần trăm ở T2, T3 và T4.
4. Vì sao T4 không được thông báo “Đồng bộ hoàn tất” dù progress đầy?
5. Ở T5, dùng progress hay outputData để lấy số ghi chú đã xử lý?
6. Nếu WorkInfo bị null do ID sai, UI nên hiển thị gì?

### Phần B — Retry và hủy

Giả sử **một ca độc lập khác**: tại T3, request gặp timeout. WorkManager nhận Result.retry và đưa work về ENQUEUED. Trong Room đã có **9 operation ACK bền vững**, còn **3 operation pending**. Khi lần chạy tiếp theo lấy snapshot mới, Worker thấy total=3.

7. UI nên hiển thị trạng thái WorkManager nào khi đang chờ backoff?
8. Progress 9/12 ở attempt đầu có bắt buộc được giữ nguyên trong WorkInfo.progress của attempt hai không?
9. Vì sao tiến độ attempt hai có thể bắt đầu lại từ 0/3?
10. Khi attempt hai thành công với 3/3, WorkInfo.outputData có thể ghi giá trị nào và UI cần tránh diễn đạt nhầm điều gì?
11. Nếu user bấm Hủy sau khi 9 note đã ACK, những note ấy có bị rollback từ server không?

### Phần C — Unique work và khôi phục

12. Có work A đang RUNNING. User bấm Đồng bộ, app tạo work B với KEEP. UI có nên quan sát B.id không?
13. Nếu WorkInfo A đã bị WorkManager prune nhưng Room còn bảng session/ACK, đâu là nguồn lịch sử nghiệp vụ?
14. Nếu user-A logout và user-B login, phải xử lý Flow, unique name và Room scope thế nào?
15. Nêu tối thiểu ba test để xác nhận progress không làm sai trạng thái nghiệp vụ.

### Tự đối chiếu kết quả

| Thời điểm | UI đúng | Phần trăm |
|---|---|---|
| T0 | Đang chờ thực hiện | Không đủ dữ liệu |
| T1 | Đang chuẩn bị | Không xác định |
| T2 | Đang đồng bộ 3/12 | **25%** |
| T3 | Đang đồng bộ 9/12 | **75%** |
| T4 | Đã xử lý 12/12, đang hoàn tất | **100%** nhưng chưa SUCCEEDED |
| T5 | Lượt đồng bộ hoàn tất, 12 ghi chú | Kết quả lấy từ **outputData** |

**Đối với ca retry độc lập:** ENQUEUED biểu thị đang chờ được lên lịch lại, không nhất thiết cho biết ETA; lần chạy tiếp theo **0/3 → 3/3** là progress của batch pending mới. Nếu outputData.synced_count=3, đó là số item được xử lý **trong lần thực thi vừa hoàn tất** theo mẫu Worker của bài; tổng đã ACK qua các attempt là **12** nếu Room đã commit 9 ở attempt trước. Đừng đọc outputData=3 rồi kết luận chỉ có 3/12 ghi chú đã đồng bộ.

**Đối với KEEP:** nếu B bị bỏ qua, theo dõi A qua unique name hoặc UUID thật. Với **cancel**, 9 note đã ACK không bị hủy ngược. Với **account change**, che ngay trạng thái riêng tư của A, không quan sát nhầm Worker A từ B.

### Tự kiểm

1. WorkInfo.progress có phù hợp để lưu lịch sử đã đồng bộ 6 tháng trước không?
2. Điều gì xảy ra nếu Worker trả Result.retry sau khi progress đạt 90%?
3. Tại sao cần map WorkInfo sang UiState ở ViewModel thay vì đọc Data keys trong mọi Composable?
4. WorkRequest UUID và outbox operationId khác nhau thế nào?
5. Vì sao query unique work trả về danh sách thay vì một WorkInfo?
6. Tại sao UI không được hiển thị thất bại khi WorkInfo.state còn ENQUEUED?
7. WorkManager có đảm bảo một request xếp hàng chạy đúng một ETA cứng không?
8. Kết quả 100% bytes có chứng minh server đã commit payload không?
9. Khi nào một progress không xác định tốt hơn tỷ lệ phần trăm?
10. Làm sao đảm bảo worker mới không bỏ quên những operation xuất hiện trong lúc KEEP work đang chạy?

**Gợi ý:** Progress tạm thời; retry không terminal; ViewModel giảm coupling; UUID định danh scheduler, operationId định danh intent nghiệp vụ; chain có nhiều work; constraints/backoff không có ETA chắc chắn; ACK mới xác nhận server; cần snapshot/durable outbox và continuation.

## 22. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Hướng sửa |
|---|---|---|
| Hiển thị “Thành công” khi progress=100 | Worker có thể vẫn finalize hoặc trả retry/failure | Chỉ báo success khi WorkInfo.SUCCEEDED |
| Dùng WorkInfo.progress làm lịch sử vài tháng | WorkInfo có thể bị prune; progress chỉ dành khi RUNNING | Lưu kết quả nghiệp vụ trong Room |
| Dùng WorkInfo.outputData để cập nhật từng item khi RUNNING | Output không phải kênh progress | setProgress cho tiến độ, outputData cho kết quả |
| total=0 vẫn chia processed/total | Lỗi chia 0/NaN | Indeterminate hoặc success 0 khi phù hợp |
| Coi ENQUEUED luôn là mất mạng | Có thể do backoff/initial delay/quota | Hiển thị “Đang chờ”, ghi reason riêng nếu biết |
| Coi ENQUEUED sau RUNNING là FAILED | Retry chưa kết thúc | Xem WorkInfo.State đúng |
| Đọc runAttemptCount như số note đã gửi | Mô tả sai tiến độ | PROCESSED/TOTAL từ Worker, ACK từ Room |
| Gọi setProgress trên từng byte hoặc mỗi frame | Nhiều writes/notifications, tốn tài nguyên | Throttle theo percent/time/phase |
| Ghi payload note/ảnh/token vào Data | Vượt Data limit, lộ thông tin | Lưu Room/file, progress chỉ số nhỏ |
| Tạo WorkRequest trong Composable body | Recomposition enqueue lặp | Scheduler/ViewModel xử lý event rõ |
| Collect Flow mới không theo lifecycle | Nhiều observers, lãng phí | ViewModel StateFlow và collectAsStateWithLifecycle |
| Lưu mỗi UUID trong bộ nhớ Composable rồi mất sau process | Không tìm được work đang chạy | SavedStateHandle/unique name/Room job registry |
| Với KEEP, quan sát ID của request bị bỏ qua | WorkInfo null dù work cũ RUNNING | Tra cứu work đang chạy theo name/ID thực |
| Chọn infos.last() tùy tiện | Có thể lấy công việc sai trong chain | Chọn bằng ID/session hoặc aggregate rõ |
| Cancel work và coi server đã rollback | Dữ liệu remote có thể đã commit | Outbox idempotency và undo nghiệp vụ riêng |
| HTTP ACK rồi crash trước local commit | Retry có thể gửi trùng | Operation ID bất biến, reconcile server |
| Retry tạo lại outbox operation ID mỗi attempt | Trùng side effect | Giữ operation ID và payload |
| Kết quả WorkRequest SUCCEEDED = toàn bộ account synced | Có thể có note mới pending | Query Room outbox |
| Giữ tiến độ 9/12 ở attempt mới một cách mặc định | Mẫu số đã thay đổi hoặc batch khác | Hiển thị theo batch, Room giữ aggregate |
| Không phân biệt FAILED với 409/412 cần conflict | Retry lặp vô hạn | Lưu conflict, yêu cầu quyết định |
| Dùng periodic work và chờ SUCCEEDED mỗi kỳ | Periodic không có terminal SUCCEEDED như one-time | Lưu lastSuccessfulAt trong Room |
| Đổi account nhưng giữ observer WorkInfo cũ | Rò thông tin tiến độ sai scope | Scope ViewModel, name, Room và session |
| Không kiểm tra network constraints trong test | Dễ bỏ sót UI ENQUEUED | TestDriver và device offline |
| Không kiểm null WorkInfo | Crash hoặc hiển thị success giả | LookingUp/Unavailable/recovery |
| Chỉ test worker trả success | Không thấy retry, hủy, process death | Ma trận unit/integration/E2E |

## 23. Checklist nghiệm thu

- [ ] Đã tách **WorkInfo.state**, **progress**, **outputData** và **Room business state**.
- [ ] Tất cả ENQUEUED/RUNNING/BLOCKED/SUCCEEDED/FAILED/CANCELLED được map đúng.
- [ ] UI không tự gọi ENQUEUED là “không có mạng” nếu chưa có chứng cứ.
- [ ] One-time và periodic work được trình bày theo vòng đời khác nhau.
- [ ] Worker công bố tiến độ bằng **setProgress(Data)** khi RUNNING.
- [ ] Các khóa Data là hằng số chung, không chứa payload/secret quá lớn.
- [ ] PROCESSED/TOTAL có ý nghĩa rõ (item ACK, bytes, hoặc phase), total hợp lệ.
- [ ] Tỷ lệ 0–1 được tính an toàn; total=0/unknown dùng indeterminate.
- [ ] **100% progress** không được dùng thay **SUCCEEDED**.
- [ ] Khi kết thúc, UI đọc **outputData** cho kết quả của work và Room cho kết quả nghiệp vụ lâu dài.
- [ ] Progress có throttling để tránh write quá dày.
- [ ] Có một strategy lấy đúng UUID hoặc unique work name cho tác vụ đang quan sát.
- [ ] Với KEEP, không giả định request.id mới chính là ID work đang chạy.
- [ ] Với work chain/tag trả List, xác định selection/aggregation thay vì chọn phần tử ngẫu nhiên.
- [ ] getWorkInfoByIdFlow thuộc phiên bản WorkManager hỗ trợ; có phương án LiveData khi cần.
- [ ] ViewModel dùng Flow/StateFlow; Compose dùng collectAsStateWithLifecycle.
- [ ] Composable không enqueue work trong thân render/recomposition.
- [ ] Nút Retry/Start New chỉ tạo work mới theo policy, không nhân bản outbox vô ý.
- [ ] Nút Hủy thể hiện yêu cầu hủy, không hứa hoàn tác những HTTP side effects đã commit.
- [ ] Worker hợp tác với coroutine cancellation và retry/idempotency.
- [ ] WorkManager constraints/backoff được xử lý đúng, UI không đưa ETA thiếu căn cứ.
- [ ] Room lưu ACK/pending/conflict hoặc sync history khi cần trạng thái bền vững.
- [ ] WorkRequest ID được phục hồi qua SavedStateHandle/Room/unique name theo vòng đời mong muốn.
- [ ] Account/workspace isolation bảo đảm không quan sát hoặc commit sai scope.
- [ ] Có test null, ENQUEUED do network, RUNNING indeterminate/determinate, FAILED/SUCCEEDED/CANCELLED.
- [ ] Có test retry hai attempt, KEEP bỏ request mới, work chain nhiều WorkInfo và process recreation.
- [ ] Đã kiểm tra trên thiết bị/emulator trong điều kiện online/offline và ở nền.
- [ ] Văn bản UI có localization/accessibility và không làm lộ dữ liệu riêng tư.

## 24. Tổng kết

**Quan sát công việc WorkManager trên giao diện** không phải chỉ đọc một phần trăm. Mỗi **WorkRequest** có vòng đời riêng qua **WorkInfo.State**, có thể xếp hàng khi chưa đủ constraint, đang chạy, cần retry, bị hủy hoặc kết thúc. **CoroutineWorker.setProgress(Data)** là kênh báo tiến độ tạm thời; **Result.success/outputData** là kết quả cuối cho lượt work. Không suy ra trạng thái thành công chỉ từ progress=100 hay từ một ID mới vừa được tạo.

Trong ứng dụng ghi chú offline-first, **WorkManager** xử lý lịch chạy nền, **Room/repository** giữ operation pending và server ACK, **ViewModel** chuyển WorkInfo Flow thành **SyncUiState**, **Compose** quan sát qua **collectAsStateWithLifecycle()** để hiển thị thanh xác định/không xác định, loading, error và các hành động. **Unique work** cần đặc biệt cẩn trọng: với **KEEP**, request mới có thể bị bỏ qua nên UI phải quan sát đúng UUID hiện hành hoặc unique name thay vì UUID vừa tạo.

Những ranh giới quan trọng nhất là **số tiến độ của một attempt khác lịch sử đồng bộ**, **cancel khác hoàn tác server**, **observer khác executor**, và **WorkInfo khác trạng thái nghiệp vụ lâu dài**. Khi ứng dụng kiểm thử được mất mạng, retry, process recreation, WorkInfo null, duplicate enqueue, account switching và cập nhật outbox mới trong lúc Worker đang chạy, giao diện sẽ truyền đạt tiến độ đáng tin hơn và tránh báo thành công sai cho người dùng.

### Tài liệu tham khảo chính thức

- [Android Developers — Observe intermediate worker progress](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe)
- [Android Developers — Work states](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/states)
- [Android Developers — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — WorkManager reference](https://developer.android.com/reference/androidx/work/WorkManager)
- [Android Developers — WorkInfo reference](https://developer.android.com/reference/androidx/work/WorkInfo)
- [Android Developers — WorkInfo.State reference](https://developer.android.com/reference/androidx/work/WorkInfo.State)
- [Android Developers — Data reference](https://developer.android.com/reference/androidx/work/Data)
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing)
- [Android Developers — Long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running)
- [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow)
- [Android Developers — Lifecycle-aware Flow collection](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Compose progress indicators](https://developer.android.com/develop/ui/compose/components/progress)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Now in Android sample](https://github.com/android/nowinandroid)



