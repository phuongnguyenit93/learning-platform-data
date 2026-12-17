# Thêm use case khi logic cần được dùng lại hoặc phối hợp

## Mục tiêu học tập

Trong chương **Kiến trúc ứng dụng** của lộ trình phát triển Android bằng Kotlin và Jetpack Compose, bài học này trả lời câu hỏi thực tế: **khi nào nên thêm một lớp use case (trong domain layer) thay vì để ViewModel gọi repository trực tiếp?**

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của **Composable**, **ViewModel**, **use case**, **repository** và **data source**.
2. Nhận diện hai lý do chính để thêm use case: **logic nghiệp vụ được tái sử dụng** và **một thao tác cần phối hợp nhiều dependency/bước**.
3. Biết khi nào **không cần** use case; tránh tạo hàng loạt lớp `GetNoteUseCase` chỉ chuyển tiếp nguyên một lời gọi repository.
4. Viết use case Kotlin với `suspend operator fun invoke(...)`, tham số rõ ràng, kết quả có kiểu và xử lý lỗi/cancellation phù hợp.
5. Triển khai tình huống **lưu bản nháp ở Room, đánh dấu pending rồi yêu cầu WorkManager đồng bộ**, không nhầm “đã lưu trên máy” với “đã đồng bộ lên máy chủ”.
6. Viết use case kết hợp hai luồng `Flow`, kết nối từ ViewModel sang Compose và kiểm thử use case bằng fake không cần emulator.
7. Đánh giá các rủi ro về tính nhất quán dữ liệu, retry, thứ tự thực thi, idempotency, scope và khả năng kiểm thử.

**Tình huống xuyên suốt:** ứng dụng học Android ngoại tuyến có **Sổ tay học tập**. Người học soạn ghi chú, có thể xem lại khi mất mạng, đánh dấu tiến độ học và đồng bộ các thay đổi lên server khi mạng trở lại. Màn hình viết bằng Compose, state được ViewModel quản lý, ghi chú nằm trong Room và công việc đồng bộ do WorkManager điều phối.

---

## 1. Use case nằm ở đâu trong kiến trúc Android?

Hướng dẫn kiến trúc Android phân chia trách nhiệm thành:

- **UI layer:** hiển thị trạng thái và nhận sự kiện. Trong bài này gồm Compose và ViewModel.
- **Data layer:** quản lý dữ liệu, che giấu Room/network và phối hợp nguồn dữ liệu qua các repository.
- **Domain layer (tùy chọn):** chứa các **use case** để đóng gói một hành vi nghiệp vụ cần tái sử dụng hoặc logic phức tạp khiến ViewModel khó hiểu.

~~~mermaid
flowchart TD
    User[Người học nhấn Lưu] --> Compose[Compose: NoteEditorScreen]
    Compose --> VM[NoteEditorViewModel]
    VM --> UC[SaveNoteDraftUseCase]
    UC --> Repo[NotesRepository]
    UC --> Scheduler[PendingNoteSyncScheduler]
    Repo --> Room[(Room: notes và pending flag)]
    Scheduler --> WM[WorkManager: xếp lịch sync]
    WM --> Worker[SyncPendingNotesWorker]
    Worker --> Repo
    Repo --> API[Remote API khi có mạng]
~~~

Luồng này là **một thiết kế có use case**, không có nghĩa mọi ứng dụng phải có đủ mọi ô trong sơ đồ. Nếu một màn hình chỉ cần đọc danh sách ghi chú trực tiếp từ repository mà không có logic phối hợp, ViewModel gọi repository **là hoàn toàn hợp lý**.

### 1.1. Bảng trách nhiệm

| Thành phần | Câu hỏi mà thành phần trả lời | Ví dụ trong ứng dụng |
|---|---|---|
| Composable | Hiển thị gì, người dùng có thể nhấn gì? | `TextField`, nút Lưu, banner trạng thái |
| ViewModel | State màn hình và sự kiện UI được quản lý thế nào? | `isSaving`, thông báo lỗi, khởi chạy coroutine theo sự kiện Lưu |
| Use case | Một hành vi nghiệp vụ cụ thể có quy tắc gì, cần phối hợp những ai? | Chuẩn hóa/kiểm tra bản nháp, lưu local, yêu cầu đồng bộ |
| Repository | Đọc/ghi dữ liệu nào, từ nguồn nào, giữ nhất quán ra sao? | Transaction Room, nguồn sự thật local, ánh xạ entity |
| Data source / DAO | Thao tác kỹ thuật trên một nguồn dữ liệu cụ thể | `NoteDao.upsert`, HTTP client |
| Scheduler / Worker | Công việc bền vững được lên lịch và chạy lại ra sao? | Yêu cầu WorkManager, Worker đẩy các bản pending |

**Không đồng nhất repository với “lớp chỉ gọi DAO”.** Repository có thể sở hữu quy tắc nhất quán giữa nhiều nguồn dữ liệu và phần lớn business logic liên quan dữ liệu. **Không đồng nhất use case với “mỗi nút bấm một lớp”.** Use case được thêm vì một ranh giới nghiệp vụ hữu ích.

### 1.2. Cách nhìn bằng luồng dữ liệu một chiều

~~~text
Dữ liệu/Trạng thái: Room → Repository → Use case (khi cần) → ViewModel → Compose
Sự kiện:           Compose → ViewModel → Use case (khi cần) → Repository
                                                ↓
                                         Sync scheduler / WorkManager
~~~

UI không cần biết thao tác lưu được viết thành một transaction hay nhiều bảng Room. Domain không cần biết nút của Compose có màu gì, navigation route là gì hay Activity đang RESUMED.

---

## 2. Khi nào thực sự nên tạo use case?

Theo hướng dẫn kiến trúc Android, domain layer **không bắt buộc**. Hai tín hiệu đáng chú ý là **tính tái sử dụng** và **độ phức tạp**.

### 2.1. Tín hiệu A — cùng quy tắc nghiệp vụ xuất hiện ở nhiều nơi

Giả sử ứng dụng cho phép lưu ghi chú từ:

- `NoteEditorViewModel`: màn hình soạn thảo đầy đủ.
- `QuickNoteViewModel`: cửa sổ thêm ghi chú nhanh.
- `ImportNotesViewModel`: nhập ghi chú từ tệp.

Cả ba nơi đều cần quy tắc **tiêu đề không rỗng sau khi trim, giới hạn độ dài, ghi pending đồng bộ**. Nếu copy đoạn xử lý vào ba ViewModel, mỗi nơi có thể xử lý khác nhau khi thay đổi giới hạn hoặc gặp lỗi.

~~~text
KHÔNG TỐT
EditorViewModel  ── tự validate + lưu + queue
QuickNoteVM      ── tự validate + lưu + queue
ImportNotesVM    ── tự validate + lưu + queue

TỐT HƠN KHI CÙNG MỘT HÀNH VI
EditorViewModel ─┐
QuickNoteVM     ─┼── SaveNoteDraftUseCase
ImportNotesVM   ─┘           │
                       Repository + Scheduler
~~~

Ưu điểm: **một nơi định nghĩa quy tắc**, các caller sử dụng cùng hợp đồng và unit test bảo vệ hành vi dùng chung.

### 2.2. Tín hiệu B — một hành vi phối hợp nhiều dependency hoặc nhiều bước

Ví dụ người học nhấn **Lưu bản nháp**:

1. Kiểm tra và chuẩn hóa đầu vào.
2. Lưu bản nháp vào Room.
3. **Trong cùng thao tác dữ liệu local**, đánh dấu bản ghi cần đồng bộ.
4. Yêu cầu bộ lập lịch đảm bảo có một công việc xử lý pending.
5. Trả kết quả phân biệt **lưu local thất bại**, **local thành công nhưng chưa xếp lịch được**, và **local đã lưu + đã yêu cầu lịch thành công**.

Nếu ViewModel tự điều phối tất cả, màn hình có thể chứa quá nhiều chi tiết. Một use case mô tả **hành vi hoàn chỉnh** như `SaveNoteDraftUseCase` giúp ranh giới rõ ràng hơn.

### 2.3. Tín hiệu C — cần unit test nghiệp vụ tách khỏi UI

Một use case thuần Kotlin, nhận repository/scheduler qua constructor, có thể được kiểm tra bằng fake để xác minh:

- Tiêu đề không hợp lệ không phát sinh ghi Room.
- Nếu Room ghi thất bại thì không yêu cầu sync.
- Khi Room đã lưu nhưng scheduler gặp lỗi, kết quả phải nói **local còn dữ liệu**, không báo “chưa lưu”.
- WorkManager chỉ được yêu cầu sau khi dữ liệu local đã được ghi.
- Coroutine cancellation không bị biến thành lỗi nghiệp vụ giả.

Các test này không cần mở Android Studio Preview hoặc chạy Compose UI test để kiểm tra logic nghiệp vụ.

### 2.4. Không cần use case trong mọi trường hợp

| Nhu cầu | Có cần use case? | Lý do |
|---|---|---|
| ViewModel hiển thị `repository.observeNotes()`, không thêm quy tắc | **Thường không** | Gọi repository trực tiếp rõ và ngắn hơn |
| Composable đổi màu nút theo `isSaving` | **Không** | Logic trình bày thuộc UI |
| Màn hình duy nhất thêm một nút gọi `repository.deleteNote(id)` | **Chưa chắc** | Nếu chỉ chuyển tiếp, lớp mới có thể không thêm giá trị |
| Quy tắc kiểm tra ghi chú dùng ở ba ViewModel | **Nên cân nhắc** | Tránh trùng logic nghiệp vụ |
| Hoàn thành bài học vừa cập nhật tiến độ, vừa mở khóa phần tiếp theo theo quy tắc | **Nên cân nhắc** | Hành vi phối hợp nhiều quy tắc |
| Lưu local + đánh dấu pending + yêu cầu sync | **Nên cân nhắc** | Có thứ tự, lỗi từng bước và phối hợp |
| Một repository cần giải quyết xung đột local/remote | **Không tự động** | Tính nhất quán dữ liệu thường thuộc data layer |
| Đồng bộ phải tồn tại khi ứng dụng đóng | **Không thay bằng use case** | Dùng WorkManager/repository; use case có thể yêu cầu lịch |

**Câu hỏi quyết định:** “Nếu bỏ lớp use case này, logic bị lặp hoặc ViewModel trở nên khó hiểu/khó kiểm thử không?” Nếu trả lời **không**, thường chưa cần tạo lớp.

---

## 3. Đặt tên và thiết kế hợp đồng use case

Một convention phổ biến là **động từ + đối tượng + UseCase**:

- `SaveNoteDraftUseCase`: lưu một bản nháp theo quy tắc.
- `ObserveNotebookHighlightsUseCase`: quan sát danh sách ghi chú nổi bật tổng hợp từ nhiều nguồn.
- `CompleteLessonUseCase`: hoàn thành bài học theo chính sách tiến độ.
- `GetLearningSummaryUseCase`: lấy/tính tóm tắt tiến độ học.

Use case nên tập trung **một chức năng nghiệp vụ**. Có thể gồm nhiều bước, nhưng những bước đó phải phục vụ cùng một mục đích.

### 3.1. Dùng `operator fun invoke`

~~~kotlin
class ValidateNoteTitleUseCase {
    operator fun invoke(title: String): Boolean {
        return title.trim().isNotEmpty() &&
            title.trim().length <= 80
    }
}
~~~

Caller:

~~~kotlin
val validateTitle = ValidateNoteTitleUseCase()
val isValid = validateTitle("  Ôn Android  ")
~~~

`invoke` giúp gọi instance như một hàm. Đây là **quy ước thuận tiện**, không phải annotation hoặc tính năng đặc biệt bắt buộc của Android. Một phương thức `execute(...)` với tên rõ ràng vẫn dùng được.

### 3.2. Đầu vào và kết quả phải rõ nghĩa

Tránh chữ ký mơ hồ:

~~~kotlin
// Không khuyến khích: ai đọc cũng phải đoán hai Boolean biểu thị gì.
suspend fun save(text: String, flag1: Boolean, flag2: Boolean): Boolean
~~~

Ưu tiên data class đầu vào và sealed outcome:

~~~kotlin
data class NoteDraftInput(
    val noteId: Long,
    val title: String,
    val body: String
)

enum class DraftValidationError {
    INVALID_ID,
    BLANK_TITLE,
    TITLE_TOO_LONG,
    BODY_TOO_LONG
}

sealed interface SaveDraftOutcome {
    data object SavedAndSyncRequested : SaveDraftOutcome

    // Đã ghi Room, nhưng chưa xác nhận xếp lịch công việc thành công.
    data object SavedLocallySyncNotQueued : SaveDraftOutcome

    data class InvalidInput(
        val reason: DraftValidationError
    ) : SaveDraftOutcome

    data object LocalSaveFailed : SaveDraftOutcome
}
~~~

Mẫu dùng `data object` phù hợp các dự án dùng Kotlin hiện đại (Kotlin 1.9+). Nếu dự án cũ hơn, thay bằng `object` tương ứng. Outcome không để UI phải bóc một exception của SQLite hoặc đoán trạng thái từ `Boolean`.

### 3.3. Tránh mang tầng Android vào domain

Một use case có thể là Kotlin class thông thường. Không nhất thiết kế thừa `ViewModel`, `Activity` hoặc nhận `Context`, `NavController`, `RoomDatabase`, `WorkManager` trực tiếp. Tùy nhu cầu thực tế, domain có thể phụ thuộc vào **interface** thể hiện năng lực của data layer hoặc lịch công việc.

Trong ví dụ:

- `NotesRepository` biểu thị **lưu bản nháp và cờ pending**.
- `PendingNoteSyncScheduler` biểu thị **yêu cầu xử lý pending**.
- Phần triển khai thứ nhất có thể dùng Room; thứ hai có thể dùng WorkManager.
- Use case không cần biết tên DAO/table/worker class.

Đây là một cách thiết kế tách trách nhiệm, **không phải yêu cầu phải có interface cho mọi lớp**. Khi chi phí abstraction vượt lợi ích, dùng implementation cụ thể được inject cũng có thể chấp nhận trong một module nhỏ.

---

## 4. Ví dụ chính: SaveNoteDraftUseCase phối hợp lưu và đồng bộ

### 4.1. Định nghĩa ranh giới dependency

~~~kotlin
interface NotesRepository {
    /**
     * Chỉ trả về khi ghi local thành công.
     * Bản nháp và cờ pendingSync phải được cập nhật nhất quán,
     * ví dụ trong một Room transaction.
     */
    suspend fun saveDraftAndMarkPending(input: NoteDraftInput)
}

interface PendingNoteSyncScheduler {
    /**
     * Trả về sau khi yêu cầu lịch đã được hệ thống chấp nhận.
     * Không có nghĩa ghi chú đã được gửi hoặc server xác nhận.
     */
    suspend fun enqueuePendingNotesSync()
}
~~~

Hai interface mô tả **hợp đồng**, không phải implementation. Khi dùng WorkManager, adapter thực tế cần hoàn thành thao tác enqueue theo contract (không chỉ gọi hàm rồi lập tức tự nhận là thành công nếu kết quả enqueue còn bất đồng bộ).

Vì Room là nguồn dữ liệu local của app ngoại tuyến, `saveDraftAndMarkPending` cần làm hai việc **nhất quán**: cập nhật ghi chú và đánh dấu pending. Nếu hai bước dùng transaction riêng, mất điện hoặc crash ở giữa có thể lưu được ghi chú nhưng quên đánh dấu pending.

### 4.2. Triển khai use case đầy đủ

~~~kotlin
import kotlinx.coroutines.CancellationException

class SaveNoteDraftUseCase(
    private val notesRepository: NotesRepository,
    private val syncScheduler: PendingNoteSyncScheduler
) {
    suspend operator fun invoke(
        input: NoteDraftInput
    ): SaveDraftOutcome {
        val normalized = input.copy(
            title = input.title.trim()
        )

        validate(normalized)?.let { error ->
            return SaveDraftOutcome.InvalidInput(error)
        }

        // BƯỚC 1: ưu tiên lưu dữ liệu trên thiết bị.
        try {
            notesRepository.saveDraftAndMarkPending(normalized)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            return SaveDraftOutcome.LocalSaveFailed
        }

        // BƯỚC 2: yêu cầu chạy công việc đồng bộ.
        return try {
            syncScheduler.enqueuePendingNotesSync()
            SaveDraftOutcome.SavedAndSyncRequested
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            SaveDraftOutcome.SavedLocallySyncNotQueued
        }
    }

    private fun validate(
        input: NoteDraftInput
    ): DraftValidationError? = when {
        input.noteId <= 0L ->
            DraftValidationError.INVALID_ID

        input.title.isBlank() ->
            DraftValidationError.BLANK_TITLE

        input.title.length > 80 ->
            DraftValidationError.TITLE_TOO_LONG

        input.body.length > 20_000 ->
            DraftValidationError.BODY_TOO_LONG

        else -> null
    }
}
~~~

**Ý nghĩa thứ tự:**

1. `validate(...)` chạy trước, từ chối dữ liệu không hợp lệ mà không đụng database hoặc lịch công việc.
2. `notesRepository.saveDraftAndMarkPending(...)` hoàn tất thì mới có quyền nói “**Đã lưu trên máy**”.
3. `syncScheduler.enqueuePendingNotesSync()` là yêu cầu lên lịch, **không phải đồng bộ đã hoàn tất**.
4. Nếu scheduler gặp lỗi sau khi Room ghi xong, outcome `SavedLocallySyncNotQueued` cho UI báo rõ **bản nháp vẫn có trên máy**, đồng thời app cần cơ chế tìm lại pending và yêu cầu lịch tiếp.
5. Nếu Room ghi lỗi, **không** enqueue công việc cho nội dung chưa được lưu.
6. `CancellationException` được ném tiếp thay vì nuốt thành lỗi UI. Coroutine cancellation là tín hiệu điều khiển vòng đời, cần được bảo toàn.

**Quan trọng:** giới hạn `80` và `20_000` là **quy tắc ví dụ** cho app này, không phải giới hạn Android/Room. Việc `String.length` đếm đơn vị mã UTF-16 có thể khác cách đếm ký tự người dùng nhìn thấy; nếu sản phẩm giới hạn theo grapheme hoặc byte, cần quy tắc đo phù hợp và test với Unicode.

### 4.3. Outcome dành cho người dùng

| Outcome | Dữ liệu local | Công việc sync | Thông điệp UI phù hợp |
|---|---|---|---|
| `InvalidInput` | Chưa ghi | Chưa yêu cầu | Lỗi cụ thể tại trường nhập |
| `LocalSaveFailed` | Chưa xác nhận ghi thành công | Chưa yêu cầu | “Chưa lưu được bản nháp trên máy” |
| `SavedLocallySyncNotQueued` | **Đã ghi** | Chưa xác nhận enqueue | “Đã lưu trên máy, chưa lên lịch đồng bộ. Sẽ thử lại.” nếu app có cơ chế retry |
| `SavedAndSyncRequested` | **Đã ghi** | Yêu cầu lịch được chấp nhận | “Đã lưu trên máy. Đang chờ đồng bộ” |

**Không outcome nào ở bảng trên đồng nghĩa `SYNCED`.** Chỉ sau khi Worker và API thực sự xác nhận server chấp nhận phiên bản dữ liệu đúng thì UI mới được báo “Đã đồng bộ”.

### 4.4. Một hành vi, không phải “god use case”

Use case trên có hai bước bởi vì **cùng một hành động** “lưu bản nháp để sau đó đồng bộ”. Nó không nên kiêm luôn:

- Điều hướng tới màn hình danh sách.
- Hiển thị Snackbar.
- Tự quyết định màu Compose.
- Chụp ảnh UI hoặc đo frame time.
- Lấy `Context` và tạo notification tùy tiện.
- Chạy request mạng dài ngay trong coroutine của nút Lưu, làm người học phải chờ server.

Nếu yêu cầu lớn lên, có thể tách validation thành use case/validator dùng chung, hoặc chuyển orchestration đáng tin cậy hơn xuống repository/application service có hợp đồng transaction phù hợp. Tên use case không phải lý do để nhét mọi trách nhiệm vào một lớp.

---

## 5. Repository và Room: giữ nguồn sự thật local

Một triển khai dữ liệu có thể dùng `Room` như sau. Đây là phần minh họa cách thực hiện hợp đồng của `NotesRepository`; schema thực tế còn có version, migrations và cấu hình database.

### 5.1. Entity và DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert

@Entity(tableName = "note_drafts")
data class NoteDraftEntity(
    @PrimaryKey val noteId: Long,
    val title: String,
    val body: String,
    val pendingSync: Boolean
)

@Dao
interface NoteDraftDao {
    @Upsert
    suspend fun upsert(entity: NoteDraftEntity)

    @Query(
        "SELECT * FROM note_drafts " +
            "WHERE pendingSync = 1 ORDER BY noteId ASC"
    )
    suspend fun getPending(): List<NoteDraftEntity>

    @Query(
        "SELECT * FROM note_drafts WHERE noteId = :id LIMIT 1"
    )
    suspend fun findById(id: Long): NoteDraftEntity?
}
~~~

Một triển khai repository cho trường hợp chỉ cần **upsert một hàng**:

~~~kotlin
class RoomNotesRepository(
    private val dao: NoteDraftDao
) : NotesRepository {

    override suspend fun saveDraftAndMarkPending(
        input: NoteDraftInput
    ) {
        dao.upsert(
            NoteDraftEntity(
                noteId = input.noteId,
                title = input.title,
                body = input.body,
                pendingSync = true
            )
        )
    }
}
~~~

Một `@Upsert` đơn lẻ là một thao tác DB nguyên tử đối với hàng này. Nếu thực tế phải vừa lưu bảng note vừa thêm một hàng **outbox** ở bảng khác, đặt toàn bộ cập nhật vào một **Room transaction** (ví dụ một phương thức repository dùng `RoomDatabase.withTransaction { ... }`). Không giả định hai lệnh DAO gọi nối tiếp luôn nguyên tử khi crash.

### 5.2. Tránh gửi đè bản mới bằng một bản đồng bộ cũ

Giả sử Worker đọc `pendingSync=true` cho ghi chú `42`, gửi body phiên bản A; trong lúc request đang bay, người dùng sửa tiếp thành phiên bản B và app ghi Room. Nếu Worker sau đó đặt `pendingSync=false` **chỉ theo noteId**, B có thể bị coi nhầm đã đồng bộ.

Vì vậy, trong sản phẩm thực nên có **revision/version** hoặc dấu định danh thay đổi phù hợp:

~~~text
Room note 42: revision 7, body A, pending=true
Worker gửi revision 7
Người dùng sửa: revision 8, body B, pending=true
Server xác nhận revision 7
Worker chỉ được đánh dấu revision 7 là đã sync
Room hiện revision 8 → vẫn phải pending
~~~

Cần thiết kế transaction/conditional update cho trạng thái đồng bộ và API idempotent. Bài này tập trung vào việc **đặt ranh giới use case**, nhưng không thể coi “thêm một lớp use case” tự giải quyết được race condition hay tính đúng đắn dữ liệu.

### 5.3. Đừng biến use case thành nguồn sự thật

Use case **không giữ bản ghi pending trong một `mutableListOf` riêng** rồi mong dữ liệu còn sau khi app bị hủy. Nguồn sự thật local vẫn là Room. Use case chỉ điều phối một yêu cầu nghiệp vụ và trả outcome; sau đó ViewModel đọc trạng thái cập nhật từ repository nếu cần.

---

## 6. WorkManager và trách nhiệm lên lịch

Use case gọi `PendingNoteSyncScheduler` nhưng **không cần import WorkManager**. Adapter trong data/infrastructure layer mới biết về Android scheduling.

### 6.1. Khung triển khai scheduler

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import kotlinx.coroutines.guava.await

class WorkManagerNoteSyncScheduler(
    private val workManager: WorkManager
) : PendingNoteSyncScheduler {

    override suspend fun enqueuePendingNotesSync() {
        val request =
            OneTimeWorkRequestBuilder<SyncPendingNotesWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()

        workManager.enqueueUniqueWork(
            "sync_pending_notes",
            ExistingWorkPolicy.KEEP,
            request
        ).result.await()
    }
}
~~~

**Điều kiện dùng mẫu:**

- `SyncPendingNotesWorker` phải là lớp `ListenableWorker`/`CoroutineWorker` hợp lệ do dự án triển khai và có DI/WorkManager factory tương ứng.
- `.result.await()` ở đây dùng extension `kotlinx.coroutines.guava.await`; cần dependency coroutine–Guava phù hợp cùng `ListenableFuture`. Tùy phiên bản AndroidX, có thể chọn cơ chế await khác đã được thư viện hỗ trợ, nhưng **không gọi `get()` blocking trên main thread**.
- Chỉ sau khi kết quả enqueue hoàn thành thành công mới coi là đã yêu cầu lịch được chấp nhận.
- `NetworkType.CONNECTED` là ràng buộc **kết nối** để Worker được phép chạy, không khẳng định máy chủ có thể truy cập hoặc giao dịch sẽ thành công.
- `ExistingWorkPolicy.KEEP` giảm lịch work trùng khi cùng một unique work đang tồn tại. Nó **không** thay thế một queue/outbox bền vững, không bảo đảm dữ liệu được gửi đúng một lần hay tự giải quyết race giữa Worker đang kết thúc và một ghi chú mới được lưu.

Một kiến trúc đáng tin cậy phải có **cách kiểm tra các hàng pending còn lại và yêu cầu lịch lại khi cần**, chẳng hạn lúc app khởi động, sau thay đổi có pending, hoặc qua các trigger phù hợp. Đặc biệt, khi dùng `KEEP`, một yêu cầu enqueue mới có thể bị bỏ qua vì work cũ còn chạy; nếu work cũ kết thúc ngay trước khi nhìn thấy hàng pending mới, hàng mới không được gửi cho tới một trigger tiếp theo. Đây là tình huống cần test và thiết kế retry/queue kỹ lưỡng.

### 6.2. Worker chỉ phối hợp dữ liệu pending

Pseudo-flow cho Worker:

~~~text
CoroutineWorker.doWork()
  ├─ Đọc các bản ghi pending từ Room qua repository
  ├─ Gửi từng bản lên remote API theo hợp đồng idempotent
  ├─ Với từng xác nhận thành công:
  │    └─ Cập nhật trạng thái sync có điều kiện theo revision
  ├─ Nếu lỗi tạm thời:
  │    └─ Result.retry() với backoff do WorkManager quản lý
  └─ Nếu tất cả bản pending đã được xử lý đúng:
       └─ Result.success()
~~~

Worker phải tuân theo ràng buộc mạng, chính sách retry và giới hạn tác vụ nền. **Không đặt vòng lặp network vô hạn trong ViewModel** rồi kỳ vọng nó tiếp tục sau khi Activity bị đóng.

### 6.3. Có nên Worker gọi chính use case SaveNoteDraftUseCase?

**Thường không**, vì Worker đang xử lý hành vi **đồng bộ các bản pending**, không phải sự kiện **người dùng lưu bản nháp**. Nếu Worker gọi `SaveNoteDraftUseCase` cho các bản ghi đã lưu:

- Có thể ghi lại pending vô ích.
- Có thể enqueue thêm work ngay trong work.
- Trộn hai hướng dữ liệu local → remote và UI → local.

Nên tách **hành vi lưu local** và **hành vi đẩy pending lên server**. Nếu cả hai cần chung một quy tắc nghiệp vụ (ví dụ chuẩn hóa ID hoặc xử lý xung đột), đặt quy tắc đó ở abstraction có ranh giới phù hợp, tránh vòng gọi nhau.

---

## 7. Dùng lại use case từ nhiều ViewModel

Ví dụ màn hình soạn thảo và thêm nhanh cùng gọi use case:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class SaveUiState(
    val saving: Boolean = false,
    val message: String? = null
)

class NoteEditorViewModel(
    private val saveDraft: SaveNoteDraftUseCase
) : ViewModel() {

    private val _saveUi = MutableStateFlow(SaveUiState())
    val saveUi: StateFlow<SaveUiState> =
        _saveUi.asStateFlow()

    fun save(noteId: Long, title: String, body: String) {
        if (_saveUi.value.saving) return

        viewModelScope.launch {
            _saveUi.value = SaveUiState(saving = true)

            val outcome = saveDraft(
                NoteDraftInput(noteId, title, body)
            )

            val message = when (outcome) {
                SaveDraftOutcome.SavedAndSyncRequested ->
                    "Đã lưu trên máy. Đang chờ đồng bộ."

                SaveDraftOutcome.SavedLocallySyncNotQueued ->
                    "Đã lưu trên máy, chưa lên lịch đồng bộ."

                SaveDraftOutcome.LocalSaveFailed ->
                    "Chưa lưu được bản nháp. Hãy thử lại."

                is SaveDraftOutcome.InvalidInput ->
                    when (outcome.reason) {
                        DraftValidationError.INVALID_ID ->
                            "Mã ghi chú không hợp lệ."

                        DraftValidationError.BLANK_TITLE ->
                            "Hãy nhập tiêu đề ghi chú."

                        DraftValidationError.TITLE_TOO_LONG ->
                            "Tiêu đề vượt quá giới hạn."

                        DraftValidationError.BODY_TOO_LONG ->
                            "Nội dung quá dài."
                    }
            }

            _saveUi.value = SaveUiState(message = message)
        }
    }
}
~~~

Đây là ví dụ rút gọn. Với sản phẩm thực, nên biểu diễn lỗi trường nhập bằng state có mã lỗi và bản địa hóa qua `stringResource`/resources ở UI, thay vì đặt chuỗi giao diện trong ViewModel. `SaveUiState` chỉ nói về **lần bấm Lưu**, không mô tả trạng thái sync mới nhất; muốn hiển thị tiến độ WorkManager chính xác, ViewModel cần quan sát Flow của trạng thái pending/sync riêng.

Một `QuickNoteViewModel` có thể dùng đúng `SaveNoteDraftUseCase` và cùng quy tắc validation mà không phải copy code. Trong DI (Hilt/Koin/factory), use case nhận dependency qua constructor; ViewModel nhận use case thay vì tự tạo repository hay WorkManager trong hàm `save()`.

### 7.1. Compose chỉ phát sự kiện và vẽ state

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteSaveSection(
    viewModel: NoteEditorViewModel,
    noteId: Long,
    title: String,
    body: String
) {
    val state by viewModel.saveUi.collectAsStateWithLifecycle()

    Button(
        onClick = {
            viewModel.save(noteId, title, body)
        },
        enabled = !state.saving
    ) {
        Text(if (state.saving) "Đang lưu..." else "Lưu")
    }

    state.message?.let { message ->
        Text(message)
    }
}
~~~

`NoteSaveSection` không có dòng nào gọi Room, không biết `WorkRequest` hay HTTP. Compose có thể recompose nhiều lần mà **không làm lại thao tác lưu**, vì lưu chỉ diễn ra khi nút phát sự kiện.

**Cần nhớ:** nếu người dùng rời màn hình khi coroutine `viewModelScope` đang ghi, nó có thể bị hủy. Hợp đồng điều hướng phải xử lý trạng thái đang lưu thích hợp (chờ hoàn tất, cảnh báo, hoặc chính sách lưu khác). Việc có use case **không làm thay đổi** quy tắc vòng đời này.

### 7.2. Sơ đồ trình tự

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant C as Compose
    participant V as ViewModel
    participant UC as SaveNoteDraftUseCase
    participant R as NotesRepository/Room
    participant S as SyncScheduler/WorkManager

    U->>C: Bấm Lưu
    C->>V: save(id, title, body)
    V->>UC: invoke(NoteDraftInput)
    UC->>UC: Validate + chuẩn hóa
    alt Input không hợp lệ
        UC-->>V: InvalidInput
    else Input hợp lệ
        UC->>R: saveDraftAndMarkPending
        alt Room ghi lỗi
            R-->>UC: Exception
            UC-->>V: LocalSaveFailed
        else Room ghi thành công
            R-->>UC: Hoàn tất
            UC->>S: enqueuePendingNotesSync
            alt Enqueue thất bại
                S-->>UC: Exception
                UC-->>V: SavedLocallySyncNotQueued
            else Enqueue thành công
                S-->>UC: Chấp nhận lịch
                UC-->>V: SavedAndSyncRequested
            end
        end
    end
    V-->>C: SaveUiState mới
    C-->>U: Nhãn trạng thái phù hợp
~~~

Sơ đồ cố ý **không** vẽ server xác nhận trong nhánh `SavedAndSyncRequested`, vì lúc đó chỉ biết lịch công việc đã được chấp nhận.

---

## 8. Một use case khác: phối hợp hai nguồn Flow

Không phải use case nào cũng là một thao tác ghi. Có use case dùng để **kết hợp thông tin** cho nhiều màn hình.

Ví dụ màn hình **Ghi chú đã ghim** và **Tổng quan học tập** cùng cần hiển thị một danh sách ghi chú ghim kèm việc bài học liên kết đã hoàn thành hay chưa. Hai nguồn dữ liệu:

- `NotesReadRepository`: ghi chú từ Room.
- `ProgressRepository`: ID bài học đã hoàn thành.

### 8.1. Hợp đồng và model

~~~kotlin
import kotlinx.coroutines.flow.Flow

data class LearningNote(
    val id: Long,
    val title: String,
    val linkedLessonId: Long?,
    val isPinned: Boolean
)

data class NotebookHighlight(
    val noteId: Long,
    val title: String,
    val lessonCompleted: Boolean
)

interface NotesReadRepository {
    fun observeNotes(): Flow<List<LearningNote>>
}

interface ProgressRepository {
    fun observeCompletedLessonIds(): Flow<Set<Long>>
}
~~~

### 8.2. Use case kết hợp Flow

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

class ObserveNotebookHighlightsUseCase(
    private val notesRepository: NotesReadRepository,
    private val progressRepository: ProgressRepository
) {
    operator fun invoke(): Flow<List<NotebookHighlight>> {
        return combine(
            notesRepository.observeNotes(),
            progressRepository.observeCompletedLessonIds()
        ) { notes, completedLessonIds ->
            notes.asSequence()
                .filter { it.isPinned }
                .map { note ->
                    NotebookHighlight(
                        noteId = note.id,
                        title = note.title,
                        lessonCompleted =
                            note.linkedLessonId != null &&
                            note.linkedLessonId in completedLessonIds
                    )
                }
                .toList()
        }
    }
}
~~~

Hàm `combine` phát ra kết quả mới khi một trong hai nguồn Flow phát giá trị mới **sau khi cả hai đã có ít nhất một emission**. Nếu người học hoàn thành một bài ở màn hình khác, `ProgressRepository` phát danh sách ID mới và kết quả hiển thị tự cập nhật mà không bắt UI gọi refresh thủ công.

**Vì sao use case hợp lý ở đây?** Hai màn hình có thể dùng cùng quy tắc “chỉ ghi chú được ghim” + “bài liên kết đã hoàn thành”. Không nên để mỗi ViewModel tự `combine` hai repository rồi viết cùng một phép map.

**Giới hạn:** với dữ liệu lớn, mapping nặng và kết hợp hàng nghìn bản ghi, cần cân nhắc tối ưu trong data layer/truy vấn Room hoặc dispatcher phù hợp. Không chạy tính toán tốn CPU lâu trên main thread chỉ vì phép biến đổi nằm trong use case.

### 8.3. ViewModel quan sát Flow use case

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class HighlightsViewModel(
    observeHighlights: ObserveNotebookHighlightsUseCase
) : ViewModel() {

    val highlights: StateFlow<List<NotebookHighlight>> =
        observeHighlights().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
~~~

Compose thu thập `highlights` bằng `collectAsStateWithLifecycle()`. Tách domain Flow khỏi vòng đời Compose như vậy giúp cùng một use case phục vụ nhiều caller.

Lưu ý `initialValue = emptyList()` trong ví dụ không phân biệt “đang tải” và “đã tải thành công nhưng rỗng”; một UI sản phẩm cần model loading/error nếu người dùng phải thấy sự khác biệt.

---

## 9. Kiểm thử Use Case bằng fake, không cần thiết bị

Unit test bảo vệ ranh giới nghiệp vụ. Với dependency được inject qua constructor, không phải khởi động WorkManager thật hoặc tạo Room database trên thiết bị để kiểm tra **thứ tự** và **nhánh kết quả** của use case.

### 9.1. Fake có nhật ký hành động

~~~kotlin
class FakeNotesRepository(
    private val events: MutableList<String>
) : NotesRepository {
    var shouldFail = false
    var lastSaved: NoteDraftInput? = null

    override suspend fun saveDraftAndMarkPending(
        input: NoteDraftInput
    ) {
        events += "save"
        if (shouldFail) error("Room write failed")
        lastSaved = input
    }
}

class FakeNoteSyncScheduler(
    private val events: MutableList<String>
) : PendingNoteSyncScheduler {
    var shouldFail = false
    var calls = 0

    override suspend fun enqueuePendingNotesSync() {
        events += "enqueue"
        calls++
        if (shouldFail) error("Scheduling failed")
    }
}
~~~

Fake này **chỉ** mô phỏng các dependency theo contract để kiểm tra logic use case. Nó không chứng minh transaction Room, network constraint, WorkManager retry hay server idempotency. Những phần đó cần test tầng dữ liệu/tích hợp riêng.

### 9.2. Test dữ liệu không hợp lệ không đụng repository

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SaveNoteDraftUseCaseTest {
    @Test
    fun blankTitle_doesNotSaveOrSchedule() = runTest {
        val events = mutableListOf<String>()
        val repo = FakeNotesRepository(events)
        val scheduler = FakeNoteSyncScheduler(events)
        val useCase = SaveNoteDraftUseCase(repo, scheduler)

        val result = useCase(
            NoteDraftInput(
                noteId = 42L,
                title = "    ",
                body = "Ôn Android"
            )
        )

        assertEquals(
            SaveDraftOutcome.InvalidInput(
                DraftValidationError.BLANK_TITLE
            ),
            result
        )
        assertNull(repo.lastSaved)
        assertEquals(0, scheduler.calls)
        assertEquals(emptyList<String>(), events)
    }
}
~~~

Test chạy trên JVM với `kotlinx-coroutines-test` và JUnit phù hợp. Các phương thức tiếp theo đặt trong **cùng lớp** `SaveNoteDraftUseCaseTest`.

### 9.3. Test lưu thành công thì mới yêu cầu sync

~~~kotlin
@Test
fun success_savesNormalizedDraftBeforeScheduling() = runTest {
    val events = mutableListOf<String>()
    val repo = FakeNotesRepository(events)
    val scheduler = FakeNoteSyncScheduler(events)
    val useCase = SaveNoteDraftUseCase(repo, scheduler)

    val result = useCase(
        NoteDraftInput(
            noteId = 42L,
            title = "  Ôn Compose  ",
            body = "Giữ state qua rotation"
        )
    )

    assertEquals(
        SaveDraftOutcome.SavedAndSyncRequested,
        result
    )
    assertEquals(
        "Ôn Compose",
        repo.lastSaved?.title
    )
    assertEquals(listOf("save", "enqueue"), events)
    assertEquals(1, scheduler.calls)
}
~~~

Lưu ý kiểm tra **thứ tự** thay vì chỉ kiểm tra hai hàm đã được gọi. Nếu scheduler chạy trước Room, Worker có thể không thấy bản ghi pending hoặc nhận dữ liệu chưa nhất quán.

### 9.4. Test lỗi local không enqueue

~~~kotlin
@Test
fun localWriteFailure_doesNotRequestSync() = runTest {
    val events = mutableListOf<String>()
    val repo = FakeNotesRepository(events).apply {
        shouldFail = true
    }
    val scheduler = FakeNoteSyncScheduler(events)
    val useCase = SaveNoteDraftUseCase(repo, scheduler)

    val result = useCase(
        NoteDraftInput(42L, "Ôn Room", "Ghi chú")
    )

    assertEquals(SaveDraftOutcome.LocalSaveFailed, result)
    assertEquals(listOf("save"), events)
    assertEquals(0, scheduler.calls)
}
~~~

Nếu Room ghi lỗi, không có bằng chứng dữ liệu local đã bền vững; UI cần giữ text chưa ghi và cho phép thử lại theo hợp đồng sản phẩm.

### 9.5. Test scheduler lỗi nhưng không làm mất kết quả lưu

~~~kotlin
@Test
fun schedulingFailure_preservesLocalSuccess() = runTest {
    val events = mutableListOf<String>()
    val repo = FakeNotesRepository(events)
    val scheduler = FakeNoteSyncScheduler(events).apply {
        shouldFail = true
    }
    val useCase = SaveNoteDraftUseCase(repo, scheduler)

    val result = useCase(
        NoteDraftInput(42L, "Ôn WorkManager", "Nhắc đồng bộ")
    )

    assertEquals(
        SaveDraftOutcome.SavedLocallySyncNotQueued,
        result
    )
    assertEquals("Ôn WorkManager", repo.lastSaved?.title)
    assertEquals(listOf("save", "enqueue"), events)
}
~~~

Test này rất quan trọng: **scheduler thất bại không biến một thao tác Room thành thất bại**. Nếu UI chỉ hiển thị “Lưu thất bại” cho cả hai trường hợp, người học có thể bấm Lưu nhiều lần hoặc lo rằng dữ liệu đã bị mất.

### 9.6. Test cancellation và các đường lỗi khác

Use case phải để `CancellationException` lan truyền. Có thể kiểm tra bằng fake ném `CancellationException("cancel")` và `assertFailsWith` tương ứng trong môi trường test. Các ca nên bổ sung:

| Test | Kỳ vọng |
|---|---|
| `noteId <= 0` | `INVALID_ID`, không ghi, không queue |
| Title dài quá giới hạn | `TITLE_TOO_LONG`, không ghi |
| Body dài quá giới hạn | `BODY_TOO_LONG`, không ghi |
| Repo ném `CancellationException` | Cancellation được ném tiếp, không đổi thành `LocalSaveFailed` |
| Scheduler ném `CancellationException` sau khi đã ghi | Cancellation được ném tiếp; bản pending vẫn cần cơ chế khôi phục/lập lịch lại |
| Hai yêu cầu lưu cùng note đến sát nhau | Trạng thái cuối/phiên bản phụ thuộc quy tắc đồng bộ và transaction thật, cần integration test |
| Worker đang chạy khi ghi chú mới được lưu | Hàng pending không bị bỏ quên, cần scheduler/queue test |
| Worker gửi bản A rồi người dùng tạo bản B | Không đánh dấu B đã đồng bộ theo ACK của A |

Những test cuối là **bài toán tính nhất quán ở data/infrastructure layer**. Một use case unit test không thể xác nhận toàn bộ hành vi khi process death, network retry hoặc Room transaction thực.

---

## 10. Use case có cần giữ state và coroutine scope riêng?

**Thông thường không.** Một use case là class nhẹ, có dependency và phương thức thực hiện một hành vi. Nó không cần giữ `mutableStateOf`, `MutableStateFlow` cho UI, hoặc tự tạo `CoroutineScope(Dispatchers.IO)` sống vô hạn.

Trong kiến trúc ví dụ:

- ViewModel có `viewModelScope` để thực thi hành động đang phục vụ màn hình.
- Repository/data layer bảo đảm API **main-safe**, tự chuyển dispatcher nếu cần xử lý blocking dài.
- Use case với `suspend invoke` có thể được gọi trên main thread mà không block giao diện, nếu các dependency tuân theo contract main-safe.
- WorkManager chịu trách nhiệm công việc bền vững vượt vòng đời màn hình.
- Room giữ nguồn sự thật local và dấu pending.

### 10.1. Phân biệt main-safe và tự tạo thread

Một use case gọi `suspend fun` của Room và scheduler bất đồng bộ **không nhất thiết** phải bọc tất cả trong `withContext(Dispatchers.IO)`. API suspend của Room đã cung cấp cách thực thi phù hợp; data layer phải bảo đảm những đoạn blocking thật không chạy trên main.

Nếu use case thực hiện một phép tính CPU dài, có thể dùng `withContext(defaultDispatcher)` với dispatcher inject để test, nhưng trước hết hãy kiểm tra phép tính đó thuộc domain hay data layer và có cần cache/SQL tối ưu hay không.

### 10.2. Không chạy công việc dài sau khi caller biến mất

Một thao tác save local phải có chiến lược khi người dùng rời trang; việc inject use case **không tự bảo đảm** coroutine `viewModelScope` tiếp tục sau khi ViewModel bị clear. Nếu cần tác vụ bền vững qua process death, chuyển đúng phần công việc sang WorkManager; nếu cần bảo toàn bản nhập chưa kịp ghi, UI phải kiểm soát thời điểm rời editor và xác nhận local write thành công.

### 10.3. Không che lỗi bằng ngoại lệ chung

Use case trong ví dụ bắt `Exception` để ánh xạ lỗi dependency sang outcome, nhưng ném tiếp `CancellationException`. Trong sản phẩm cần phân loại lỗi có chủ đích hơn:

- Lỗi validation: chỉ rõ trường và quy tắc.
- Lỗi local persistence: còn text chưa được xác nhận lưu, có thể retry.
- Lỗi scheduling: local đã an toàn, cần cơ chế request lại.
- Lỗi xác thực/quyền server: thuộc sync worker/domain remote, cần hành động phù hợp.
- Lỗi xung đột phiên bản: không âm thầm ghi đè.

Không log nội dung ghi chú/token vào log lỗi nhạy cảm chỉ để debug.

---

## 11. Bẫy thiết kế khi thêm domain layer

| Dấu hiệu | Vấn đề | Cách sửa |
|---|---|---|
| Mỗi lời gọi repository có một use case một dòng, không logic | Abstraction dư thừa | ViewModel gọi repository trực tiếp khi phù hợp |
| ViewModel có 200 dòng validate, save, sync, mapping | Trùng và khó test | Tách hành vi nghiệp vụ thành use case có ranh giới |
| Use case import `NavController`, `Toast` hoặc Composable | Trộn domain với UI | Trả outcome; ViewModel/UI quyết định trình bày |
| Use case import Room DAO và HTTP client cùng lúc | Lộ data source, khó fake | Dùng repository làm cửa vào data layer |
| WorkManager được enqueue mỗi recomposition | Side effect gắn sai nơi | Chỉ enqueue theo sự kiện nghiệp vụ/trigger phù hợp |
| Room đã lưu nhưng scheduler lỗi, UI báo “mất bản nháp” | Sai ngữ nghĩa kết quả | Dùng outcome local-success/schedule-failure riêng |
| WorkManager enqueue xong báo “đã đồng bộ” | Đồng nhất lịch với xác nhận server | Chỉ báo synced sau ACK đúng phiên bản |
| Sử dụng `KEEP` rồi tin chắc pending không bao giờ bị bỏ quên | Race giữa work cũ và write mới | Outbox bền vững, trigger/reconcile và integration test |
| Use case tự giữ dữ liệu pending trong RAM | Mất khi process death | Room hoặc lưu trữ bền vững tương đương |
| Bắt mọi exception, kể cả cancellation | Làm sai vòng đời coroutine | Ném tiếp `CancellationException` |
| Use case gọi use case khác tạo vòng phụ thuộc | Phối hợp không rõ trách nhiệm | Thiết kế dependency DAG, tránh vòng gọi nhau |
| Interface cho mọi class dù không cần fake/thay thế | Quá nhiều file, khó điều hướng | Tạo abstraction khi thực sự có lợi ích |
| Quy tắc nghiệp vụ sao chép ở UI, Worker và repository | Kết quả khác nhau theo điểm vào | Chọn một nơi sở hữu quy tắc, tái dùng qua API rõ |
| Test chỉ có mock xác nhận “đã gọi” | Không bảo vệ outcome/thứ tự | Assert giá trị, lỗi từng bước, thứ tự và giới hạn |
| Save use case bị dùng cả để sync remote | Logic vòng/lẫn nhiệm vụ | Tách lưu local và xử lý pending remote |

### 11.1. Dùng domain layer không đồng nghĩa phải xây “Clean Architecture” đầy đủ

Hướng dẫn Android nói domain layer là tầng **tùy chọn**. Nó không buộc dự án phải tách thành hàng chục Gradle modules, dùng một framework DI hoặc đặt tên interface cho mọi phép biến đổi. Có thể bắt đầu trong cùng module `app` với package rõ ràng:

~~~text
com.example.learning/
  ui/
    notes/
      NoteEditorScreen.kt
      NoteEditorViewModel.kt
  domain/
    notes/
      SaveNoteDraftUseCase.kt
      ObserveNotebookHighlightsUseCase.kt
  data/
    notes/
      RoomNotesRepository.kt
      NoteDraftDao.kt
    sync/
      WorkManagerNoteSyncScheduler.kt
      SyncPendingNotesWorker.kt
~~~

Đây là **sơ đồ tổ chức gợi ý**, không phải yêu cầu tạo những file ngoài bài học này. Khi app lớn lên, mới cân nhắc module boundary tùy hướng dependency và thời gian build.

### 11.2. Không có một quy tắc “số dòng” bắt buộc

Một use case dài 15 dòng nhưng tái dùng ở năm màn hình có thể rất có giá trị. Ngược lại, một use case 100 dòng cho một nút có thể là dấu hiệu cần chia nhỏ trách nhiệm hoặc đặt logic vào repository. Đánh giá qua **ý nghĩa nghiệp vụ, khả năng thay đổi và tính test**, không qua số lượng lớp hoặc độ dài code một cách máy móc.

---

## 12. Bài thực hành: quyết định thêm use case cho sổ tay học tập

### 12.1. Đề bài

Ứng dụng học ngoại tuyến có các chức năng:

| Tình huống | Mô tả |
|---|---|
| A | Màn hình danh sách chỉ cần quan sát danh sách ghi chú từ `NotesRepository.observeNotes()` |
| B | Màn hình thêm nhanh và màn hình editor cùng có quy tắc validate title/body trước khi lưu |
| C | Người học bấm “Hoàn thành bài học”: lưu tiến độ, mở khóa bài kế tiếp theo điều kiện, đánh dấu thay đổi cần sync |
| D | Ghi chú đã lưu Room, UI chỉ cần đổi nhãn “Đã lưu trên máy” |
| E | Khi có Internet, phải gửi các bản pending, retry và duy trì công việc sau khi app bị đóng |
| F | Hai màn hình cần danh sách ghi chú được ghim kèm trạng thái hoàn thành của bài học liên kết |
| G | Một nút mở trang chi tiết bằng Navigation Compose |
| H | Repository cần xử lý xung đột revision giữa Room và server |

**Yêu cầu 1:** với mỗi tình huống, chọn một trong các hướng:

- ViewModel/Composable trực tiếp xử lý UI, có thể gọi repository.
- Thêm use case.
- Data layer/WorkManager chịu trách nhiệm chính.

Nêu **lý do**, không chỉ gắn tên lớp.

**Yêu cầu 2:** dựa trên `SaveNoteDraftUseCase` ở phần 4, giả sử:

- ID ghi chú: `42L`.
- Title nhập: `"  Ôn Kotlin  "`.
- Body: `"ViewModel và Room"`.
- Repository local ghi thành công.
- Scheduler ném lỗi khi enqueue.

Hãy tính:

1. Title thực sự được lưu là gì?
2. Repository có được gọi trước scheduler không?
3. Outcome nào phải trả về?
4. Có được hiển thị “Đã đồng bộ” không?
5. Làm sao app vẫn có cơ hội đồng bộ ghi chú này khi chạy lại?

**Yêu cầu 3:** thiết kế ít nhất bốn unit test cho use case, trong đó bắt buộc có một test về **scheduler lỗi sau khi Room ghi thành công**.

### 12.2. Tự đối chiếu cho yêu cầu 1

| Tình huống | Hướng hợp lý | Giải thích |
|---|---|---|
| A | ViewModel gọi repository trực tiếp | Không có logic phối hợp hoặc quy tắc riêng |
| B | **Cân nhắc use case/validator dùng chung** | Tránh trùng quy tắc khi nhiều màn hình lưu |
| C | **Cân nhắc use case** phối hợp hành vi hoàn thành bài | Quy tắc có ý nghĩa nghiệp vụ; repository đảm bảo transaction cần thiết |
| D | ViewModel/UI | Đây là cách biểu diễn kết quả, không phải hành vi domain mới |
| E | **WorkManager + data layer** | Có retry, constraints, độ bền vượt vòng đời UI |
| F | **Use case kết hợp Flow** | Tái sử dụng logic tổng hợp từ nhiều repository |
| G | UI/navigation | Không thêm domain use case chỉ để gọi NavController |
| H | Data layer/repository | Tính nhất quán giữa nguồn dữ liệu thuộc trách nhiệm repository |

Lưu ý C có thể cần **transaction** trong repository nếu tiến độ và trạng thái unlock phải cập nhật nguyên tử. Use case điều phối hành vi không tự biến nhiều thao tác trên các bảng thành một transaction.

### 12.3. Tự đối chiếu cho yêu cầu 2

- Title được chuẩn hóa thành `"Ôn Kotlin"`.
- `notesRepository.saveDraftAndMarkPending(...)` được gọi **trước** `syncScheduler.enqueuePendingNotesSync()`.
- Scheduler lỗi sau khi Room lưu xong → `SaveDraftOutcome.SavedLocallySyncNotQueued`.
- **Không** được nói “Đã đồng bộ”; thậm chí chưa xác nhận enqueue thành công.
- Room phải giữ bản pending. App cần cơ chế reconciliation/trigger khác phát hiện những bản pending và yêu cầu WorkManager lên lịch lại khi phù hợp, không trông chờ một coroutine của màn hình luôn còn sống.

### 12.4. Gợi ý bộ unit test

Có thể dùng các test ở phần 9:

1. Title rỗng → `InvalidInput(BLANK_TITLE)`, không ghi, không schedule.
2. Local write thành công → title trim, thứ tự `["save", "enqueue"]`, outcome `SavedAndSyncRequested`.
3. Local write thất bại → `LocalSaveFailed`, scheduler chưa được gọi.
4. Scheduler lỗi → `SavedLocallySyncNotQueued`, repository đã lưu.
5. Bonus: cancellation được ném tiếp, giới hạn ký tự được áp dụng.
6. Bonus: use case được gọi từ hai ViewModel có cùng hành vi validation.

### 12.5. Câu hỏi củng cố

1. Domain layer theo hướng dẫn Android là bắt buộc hay tùy chọn?
2. Một use case có thể gọi hai repository không? Khi nào phù hợp?
3. Vì sao một use case không nên nhận `NavController` để tự mở màn hình chi tiết?
4. `WorkInfo.State.ENQUEUED` có chứng minh ghi chú đã sync với server không?
5. Nếu chỉ có một thao tác đọc `repository.observeNotes()`, thêm use case pass-through có ích gì?
6. Vì sao `Room` nên giữ bản pending thay vì use case giữ nó trong RAM?
7. Nếu callback ở UI thay đổi do recomposition, có nên chạy lại lưu Room không?
8. Nếu scheduler lỗi sau local success, tại sao không trả `LocalSaveFailed`?
9. Kịch bản nào cần integration test chứ unit test use case là chưa đủ?
10. Khi nhiều ViewModel cùng dùng một use case, use case có cần giữ UI state toàn cục không?

**Đáp án ngắn:** (1) tùy chọn; (2) có, để phối hợp một hành vi nghiệp vụ rõ; (3) navigation thuộc UI; (4) không; (5) thường không nhiều; (6) cần bền vững qua process death; (7) không, chỉ xử lý sự kiện thực; (8) vì Room đã lưu; (9) transaction, WorkManager race/retry, API ACK, process death; (10) không, state thuộc owner phù hợp và nguồn dữ liệu.

---

## 13. Checklist trước khi thêm một use case thật

- [ ] Xác định **hành vi nghiệp vụ** cần đóng gói bằng một câu ngắn.
- [ ] Chỉ rõ lý do: **tái sử dụng**, **phối hợp** hay **độ phức tạp/testability**, không tạo lớp theo thói quen.
- [ ] Kiểm tra có đang lặp logic ở nhiều ViewModel hay không.
- [ ] Đặt tên theo động từ + đối tượng + `UseCase`.
- [ ] Trách nhiệm của use case chỉ xoay quanh **một chức năng**.
- [ ] Use case không sở hữu Compose UI state, điều hướng hay lifecycle của màn hình.
- [ ] Các data source Room/network đi qua repository; không truy cập trực tiếp từ Composable/ViewModel.
- [ ] Input và output rõ; người đọc phân biệt kết quả local, scheduling và remote sync.
- [ ] Xử lý cancellation đúng; không nuốt `CancellationException`.
- [ ] Repository bảo đảm main-safe và transaction khi có nhiều thay đổi cần nguyên tử.
- [ ] Pending dữ liệu sync được lưu bền vững; không trông chờ RAM của use case.
- [ ] WorkManager làm công việc bền vững với constraints/retry; không enqueue ở thân Composable.
- [ ] Xử lý idempotency và race revision khi dữ liệu có thể được sửa trong lúc upload.
- [ ] Có unit test cho input không hợp lệ, thành công, lỗi từng bước và thứ tự.
- [ ] Có integration test cho Room/WorkManager/process death khi cần.
- [ ] Nếu lớp mới chỉ chuyển tiếp một dòng repository, đã cân nhắc bỏ nó.

**Kết luận:** Thêm use case **khi nó làm hành vi nghiệp vụ rõ hơn, dễ tái sử dụng hoặc cần phối hợp**, không phải vì mọi ứng dụng Android đều buộc có domain layer. Trong luồng sổ tay ngoại tuyến, `SaveNoteDraftUseCase` mô tả thứ tự **kiểm tra → ghi Room và đánh dấu pending → yêu cầu WorkManager**; repository bảo đảm dữ liệu local nhất quán, Worker xử lý đồng bộ bền vững, ViewModel quản lý state màn hình và Compose chỉ hiển thị/cung cấp sự kiện. Ranh giới rõ giúp ứng dụng lớn lên mà không phải sao chép logic hoặc đánh đổi tính đúng đắn của dữ liệu.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Domain layer: use cases](https://developer.android.com/topic/architecture/domain-layer)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Recommendations for Android architecture](https://developer.android.com/topic/architecture/recommendations)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — State holders and UI state](https://developer.android.com/topic/architecture/ui-layer/stateholders)
- [Android Developers — Coroutines best practices](https://developer.android.com/kotlin/coroutines/coroutines-best-practices)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Define work requests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state)
