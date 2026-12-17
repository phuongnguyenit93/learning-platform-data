# Phản ánh trạng thái đồng bộ mà không chặn thao tác soạn

> **Chương:** Sổ tay ngoại tuyến  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình bằng ViewModel và Flow, lưu ghi chú trong Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị và phát hành Google Play.

Hãy hình dung người dùng đang soạn ghi chú “Kế hoạch học Android” trên tàu. Mạng chập chờn, nhưng họ vẫn cần tiếp tục gõ, sửa tiêu đề và lưu ghi chú ngay trên thiết bị. Đến khi có mạng, ứng dụng mới đồng bộ nội dung lên máy chủ. Nếu màn hình khóa ô nhập và nút lưu trong suốt thời gian tải lên, chỉ một request chậm cũng có thể khiến người dùng không thể tiếp tục làm việc.

**Bài học này giải quyết hai việc phải tách biệt:**

1. **Lưu cục bộ (local save):** bảo đảm thay đổi đã được ghi bền vững vào Room trên thiết bị.
2. **Đồng bộ (remote sync):** gửi thay đổi đã lưu lên server và nhận xác nhận hợp lệ, có thể xảy ra sau vài giây, vài phút hoặc muộn hơn.

Ứng dụng phải thể hiện hai trạng thái đó một cách **trung thực** nhưng **không chặn thao tác soạn** chỉ vì công việc đồng bộ chưa xong. Ta sẽ thiết kế trạng thái cho Jetpack Compose, lưu thay đổi bằng Room và outbox, xếp tác vụ đồng bộ với WorkManager, xử lý retry/xung đột và kiểm tra ca đặc biệt: **server xác nhận bản cũ trong khi người dùng đã sửa bản mới**.

> **Phạm vi ví dụ:** App ghi chú minh họa có ID local `String` (UUID), ID server riêng, revision local/server và một backend giả định hỗ trợ **idempotency key** cùng kiểm tra phiên bản khi ghi. Các trạng thái, mã lỗi và API là thiết kế học tập, không phải hợp đồng server đã tồn tại. Mã được chia theo tầng; một vài đoạn Worker/remote API là khung tích hợp cần kết nối với backend, DI và phiên bản Room/WorkManager thực tế. Không sao chép entity trong bài để thay thế schema của dự án đã có dữ liệu mà không lập migration.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt rõ **đang soạn**, **chưa lưu local**, **đã lưu local**, **đang gửi**, **đã đồng bộ** và **cần người dùng xử lý**.
2. Giải thích vì sao không nên dùng một cờ `isLoading` cho cả việc ghi Room và gọi HTTP.
3. Thiết kế màn Compose luôn cho phép sửa văn bản khi WorkManager đồng bộ ở nền, nhưng không báo “Đã đồng bộ” trước khi có xác nhận server.
4. Lưu thay đổi ghi chú và **pending operation/outbox** trong cùng Room transaction.
5. Gắn mỗi thao tác đồng bộ với **operation ID và revision**, tránh một ACK của bản cũ xóa trạng thái pending của bản mới.
6. Dùng `Flow`/`StateFlow` và `collectAsStateWithLifecycle()` để hiển thị trạng thái được suy từ dữ liệu bền vững, thay vì chỉ dựa vào một Snackbar.
7. Phân loại retry được (mất mạng, 503, 429) và không retry mù (401, 409, 422).
8. Viết kiểm thử cho offline, thao tác soạn khi đang gửi, ACK đến muộn, process death và WorkManager retry.
9. Liên hệ Local-first UX với Room, API contract, tính toàn vẹn dữ liệu, hiệu năng và phát hành Android.

## 1. Kịch bản: người dùng vẫn soạn khi máy chủ chưa trả lời

Giả sử người dùng vừa lưu ghi chú lần thứ nhất, sau đó sửa lần thứ hai trong lúc lần đầu đang được tải lên:

```text
Thời gian ──────────────────────────────────────────────────►

Người dùng   Soạn nội dung A ─ Nhấn lưu ─ Sửa thành B ─ Nhấn lưu ─ Sửa tiếp C
Room         lưu A, rev=1     │          lưu B, rev=2 │    (C chưa lưu local)
Outbox       op-1 chờ gửi ───┼─ op-1 đang gửi         └── op-2 chờ gửi
Mạng         offline → online          POST/PATCH op-1 ─────► ACK rev 1
UI           Đã lưu máy, chờ sync     Đang sync A | B vẫn soạn được
UI đúng      Đã lưu máy, còn thay đổi mới chưa sync; C chưa lưu local
UI sai       Khóa TextField hoặc báo "Đã đồng bộ B/C" khi mới ACK op-1
```

Ba khái niệm khác nhau xuất hiện cùng lúc:

- **Bản nháp đang hiển thị:** có thể là C, chưa chắc được ghi Room.
- **Bản cục bộ bền vững:** B đã được Room ghi và có `localRevision = 2`.
- **Bản server xác nhận:** có thể mới là A (`revision local đã ACK = 1`).

ACK op-1 là tin tốt vì server đã xác nhận một thao tác, **nhưng chưa chứng minh B hay C đã được đồng bộ**. Nếu code cứ thấy HTTP 200/201 rồi đặt `syncState = SYNCED` cho toàn bộ ghi chú, UI sẽ nói sai.

### Bảng kỳ vọng hành vi

| Hoàn cảnh | Có được tiếp tục gõ? | Nhãn trạng thái phù hợp |
| --- | --- | --- |
| Vừa mở một ghi chú đã đồng bộ, chưa sửa | Có | “Đã đồng bộ”. |
| Đang sửa trong ô nhập nhưng chưa lưu vào Room | Có | “Có thay đổi chưa lưu trên thiết bị”. |
| Room vừa ghi thành công, không có mạng | Có | “Đã lưu trên thiết bị · Chờ đồng bộ”. |
| WorkManager đang gửi bản đã lưu | **Có** | “Đang đồng bộ” và vẫn cho sửa/nhấn Lưu trên máy. |
| Server trả 503 hoặc timeout | Có | “Đã lưu trên thiết bị · Sẽ thử lại”. |
| Server yêu cầu đăng nhập hoặc xảy ra conflict | Có | “Đã lưu trên thiết bị · Cần xử lý đồng bộ”. |
| Server ACK đúng **bản mới nhất** và không còn outbox | Có | “Đã đồng bộ”. |
| Ghi Room thất bại (ổ đĩa đầy/lỗi DB) | Có thể vẫn sửa bản nháp trên màn, **nhưng chưa an toàn để rời màn** | “Chưa lưu trên thiết bị” với hành động thử lưu lại. |

“Không chặn soạn” **không có nghĩa bỏ qua lỗi lưu local**. Khi Room không ghi được, dữ liệu mới có thể chỉ còn trong RAM; cần hiển thị cảnh báo rõ và tránh hứa rằng ghi chú an toàn. Đừng áp quy tắc “mọi lỗi đều để người dùng tiếp tục rồi tự động thành công”.

## 2. Quy tắc UX: đồng bộ nền không được khóa màn soạn

Với local-first, giao diện cần tuân những nguyên tắc này:

1. **Phản hồi gõ phím là tức thời.** `OutlinedTextField` cập nhật từ trạng thái bản nháp; không đợi HTTP response mới thay đổi văn bản.
2. **Nút lưu có nghĩa là lưu trên thiết bị.** Sau khi Room transaction thành công, báo “Đã lưu trên thiết bị”, kể cả khi WorkManager chưa chạy.
3. **Tình trạng server là một nhãn riêng.** Có thể hiện icon + text ở góc màn soạn hoặc hàng cuối: “Chờ đồng bộ”, “Đang đồng bộ”, “Cần đăng nhập”, “Có xung đột”.
4. **Chưa đồng bộ ≠ chưa lưu.** Thông báo “Mất kết nối” không được làm mất niềm tin vào bản ghi Room đã lưu.
5. **Không khóa TextField chỉ vì `isSyncing`.** Nếu muốn vô hiệu hóa nút nào, chỉ vô hiệu hóa thao tác ngắn đang xung đột trực tiếp (ví dụ hai lần commit local trùng nhau), không vô hiệu hóa nhập liệu.
6. **Lỗi có thể xử lý phải có đường giải quyết.** 401 yêu cầu đăng nhập, 409 cho xem hai phiên bản, 422 gợi ý sửa dữ liệu; tránh nút “Thử lại” cho mọi mã lỗi.
7. **Trạng thái bền vững phải sống qua restart.** Snackbar “Đang đồng bộ” biến mất sau khi đổi màn; ghi chú còn pending phải được thể hiện khi mở lại ứng dụng.
8. **Hỗ trợ khả năng tiếp cận.** Đừng chỉ tô một chấm màu; thêm nhãn chữ và cập nhật semantics phù hợp để TalkBack hiểu trạng thái.

### Không dùng một boolean cho cả hai công việc

Phản mẫu:

```kotlin
data class WrongEditorState(
    val isLoading: Boolean = false
)

// Dùng isLoading để disabled cả ô nhập khi đang upload.
OutlinedTextField(
    value = title,
    onValueChange = onTitleChange,
    enabled = !state.isLoading
)
```

Một `isLoading` duy nhất không nói đó là **đang đọc Room**, **đang commit local**, **đang chờ mạng** hay **đang gửi**. Đặc biệt WorkManager có thể retry rất lâu, nên khóa nhập vì `isLoading` là lỗi trải nghiệm nghiêm trọng.

Tốt hơn, tách:

- **`EditorDraftState`:** văn bản đang gõ, có thay đổi chưa lưu local, local commit đang chạy và lỗi ghi local.
- **`SyncStatus`:** trạng thái đồng bộ của **bản đã được lưu**: chờ gửi, đang gửi, retry, đã ACK, cần đăng nhập hoặc conflict.
- **`WorkInfo`:** thông tin công việc nền đang enqueue/running/retrying; dùng để bổ sung trải nghiệm, **không phải nguồn sự thật duy nhất cho từng ghi chú**.

## 3. Mô hình trạng thái: mỗi nhãn phải có ý nghĩa kiểm chứng được

Ta định nghĩa trạng thái đồng bộ ở tầng trình bày:

```kotlin
// ui/SyncStatus.kt
enum class SyncPhase {
    SYNCED,          // Bản local mới nhất đã được ACK.
    PENDING,         // Đã lưu Room, đang đợi gửi.
    SENDING,         // Có thao tác của ghi chú đang được gửi.
    RETRY_WAIT,      // Lỗi tạm thời, sẽ thử lại.
    NEEDS_SIGN_IN,   // Cần xác thực lại.
    CONFLICT,        // Bản server đã được sửa từ nơi khác.
    INVALID_DATA     // Dữ liệu bị server từ chối, phải sửa.
}

data class SyncStatus(
    val phase: SyncPhase,
    val pendingCount: Int,
    val lastSyncedAtMillis: Long?
)
```

| Phase | Thông điệp UI | Có retry tự động? | Có chặn soạn? |
| --- | --- | --- | --- |
| `SYNCED` | “Đã đồng bộ”. | Không cần. | Không. |
| `PENDING` | “Đã lưu trên thiết bị · Chờ đồng bộ”. | Scheduler chạy khi phù hợp. | Không. |
| `SENDING` | “Đang đồng bộ...”. | Đang có request. | Không. |
| `RETRY_WAIT` | “Đã lưu trên thiết bị · Sẽ thử lại”. | Có, theo backoff/điều kiện. | Không. |
| `NEEDS_SIGN_IN` | “Cần đăng nhập để đồng bộ”. | Không retry cùng token hỏng vô hạn. | Không. |
| `CONFLICT` | “Có thay đổi ở thiết bị khác · Xem lại”. | Không tự ghi đè. | Không. |
| `INVALID_DATA` | “Cần chỉnh sửa trước khi đồng bộ”. | Không gửi lặp payload sai. | Không. |

**Nguồn xác nhận `SYNCED` không phải là trạng thái WorkManager `SUCCEEDED` một cách đơn lẻ.** Một Worker có thể hoàn thành một số ghi chú nhưng những ghi chú khác vẫn pending; thậm chí một Worker hoàn tất thành công khi đã đánh dấu một thao tác lỗi cần người dùng giải quyết. `SYNCED` nên có nghĩa **local revision mới nhất đã được server xác nhận và không còn thao tác chưa xử lý**.

### Chỉ đọc trạng thái mạng chưa đủ

Thiết bị có Wi-Fi không đồng nghĩa backend sẵn sàng; không có Wi-Fi cũng không đồng nghĩa không có mạng di động. Kết nối hệ thống chỉ là tín hiệu hỗ trợ. **HTTP status, outbox, thời điểm ACK và retry state** mới quyết định câu chữ của trạng thái đồng bộ. Nếu `WorkManager` đang ở `ENQUEUED`, điều đó không chứng minh server đã nhận dữ liệu.

### Trạng thái “đang gửi” sau khi process bị hủy

Một cờ `SENDING` bền vững có thể còn trong Room nếu app bị kill khi upload. Khi chạy lại, Worker cần nhận diện thao tác đã bị gián đoạn và đưa nó về trạng thái **có thể thử lại** theo chính sách, thay vì để UI hiển thị “Đang đồng bộ...” vĩnh viễn. Nếu có nhiều Worker hoặc process, phải có quy tắc lease/ownership tránh hai worker cùng gửi một operation.

## 4. Kiến trúc: Room là nguồn sự thật, outbox giữ thao tác chưa ACK

```mermaid
flowchart TD
    UI["Compose: TextField + nhãn sync"] --> VM["ViewModel: Draft + SyncStatus"]
    VM --> REP["NotesRepository"]
    REP --> DB["Room: notes + pending_note_ops"]
    DB --> FLOW["DAO Flow"]
    FLOW --> VM
    REP --> WM["WorkManager: yêu cầu chạy sync"]
    WM --> WORKER["NotesSyncWorker"]
    WORKER --> API["Backend API"]
    API --> WORKER
    WORKER --> DB
```

Một thao tác “Lưu trên thiết bị” cần ghi **hai thứ trong cùng Room transaction**:

1. Bản ghi `notes` có nội dung mới và tăng `localRevision`.
2. Một **outbox operation** có `operationId` và **snapshot bất biến** của dữ liệu cần đồng bộ.

Nếu chỉ cập nhật `notes` rồi app chết trước khi thêm outbox, Worker sẽ không biết phải gửi gì. Nếu chỉ thêm outbox mà không cập nhật nội dung, UI không thấy chỉnh sửa của người dùng. **Transaction** làm hai thay đổi cùng thành công hoặc cùng rollback trong Room.

**WorkManager và Room không cùng một transaction.** Sau khi commit local, app mới enqueue một Worker. Nếu tiến trình chết giữa hai bước, outbox vẫn còn nhưng lịch WorkManager có thể chưa được ghi. Vì vậy một ứng dụng bền vững cần có **lượt quét/catch-up** các outbox còn pending lúc khởi động hoặc một cơ chế lập lịch định kỳ phụ trợ; không dựa duy nhất vào callback sau commit.

### Một snapshot cho mỗi thao tác đã lưu

Ví dụ:

| Dữ kiện | Lưu local lần 1 | Lưu local lần 2 |
| --- | --- | --- |
| `localRevision` | 1 | 2 |
| `operationId` | `op-1` | `op-2` |
| `titleSnapshot` | “Ghi chú A” | “Ghi chú B” |
| `contentSnapshot` | “Nội dung A” | “Nội dung B” |
| `serverRevision` tại lúc gửi | Có thể null nếu tạo mới | Phải theo revision đã được ACK ở thao tác trước |
| Mỗi retry của cùng thao tác | Dùng lại `op-1` và payload A. | Dùng lại `op-2` và payload B. |

Snapshot giữ **ý nghĩa của một operation** ổn định qua nhiều lần thử. Nếu Worker chỉ lấy “nội dung mới nhất ở Room” trong mọi lần retry op-1, cùng một idempotency key lại đi cùng payload đã thay đổi; backend có thể báo conflict hoặc tạo hành vi không xác định.

Khi người dùng gõ nhiều, app thực tế có thể **debounce việc lưu local hoặc gộp các operation chưa gửi**, nhưng **không được thay payload của một operation đã bắt đầu gửi** mà vẫn giữ cùng idempotency key. Bài chọn mỗi lần bấm “Lưu trên thiết bị” tạo một operation để người học nhìn rõ quan hệ revision.

## 5. Thiết kế schema Room để không lẫn bản cũ với bản mới

Dưới đây là schema cho **một dự án minh họa mới**, không phải migration cho database hiện hữu. Nếu ứng dụng đang có Room `@Database(version=...)` và dữ liệu người dùng, phải thêm các cột/bảng qua migration được kiểm thử, không sửa version về 1 hoặc dùng destructive fallback để tiện chạy ví dụ.

### 5.1. Entity ghi chú

```kotlin
// data/local/NoteEntity.kt
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val localId: String,
    val remoteId: String?,
    val title: String,
    val content: String,
    val localRevision: Long,
    val acknowledgedRevision: Long,
    val remoteRevision: Long?,
    val syncIssue: String?,
    val lastLocalSaveAtMillis: Long,
    val lastSyncedAtMillis: Long?
)
```

- `localId` là ID ổn định trên thiết bị, ví dụ UUID; `remoteId` do server cấp, có thể null trước lần tạo thành công.
- `localRevision` tăng mỗi lần **lưu local**, không tăng theo mỗi request retry.
- `acknowledgedRevision` là số phiên bản **local** mới nhất mà client đã nhận ACK hợp lệ từ server.
- `remoteRevision` là version/concurrency token do backend cung cấp; đây là **loại revision khác**, không được gộp với `localRevision`.
- `syncIssue` lưu mã ngắn như `CONFLICT`, `NEEDS_SIGN_IN`, `INVALID_DATA` để người dùng vẫn thấy vấn đề sau khi mở lại màn hình; không lưu toàn bộ HTTP error body chứa dữ liệu nhạy cảm.

**Bất biến cần giữ:** `acknowledgedRevision <= localRevision`. Khi `acknowledgedRevision < localRevision`, chắc chắn vẫn có thay đổi local chưa được server xác nhận. Ngay cả khi hai số bằng nhau, vẫn phải kiểm tra còn outbox hay không trước khi nói `SYNCED`.

### 5.2. Entity outbox

```kotlin
// data/local/PendingNoteOpEntity.kt
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "pending_note_ops",
    indices = [
        Index(value = ["operationId"], unique = true),
        Index(value = ["noteLocalId"])
    ]
)
data class PendingNoteOpEntity(
    @PrimaryKey(autoGenerate = true)
    val queueId: Long = 0L,
    val operationId: String,
    val noteLocalId: String,
    val targetLocalRevision: Long,
    val titleSnapshot: String,
    val contentSnapshot: String,
    val createdAtMillis: Long,
    val state: String = "PENDING"
)
```

`queueId` là số thứ tự do Room cấp để dễ xử lý tuần tự; `operationId` là ID **bền vững của thao tác logic** được gửi như idempotency key. `targetLocalRevision` cho biết thao tác này xác nhận đến bản nào. `titleSnapshot`/`contentSnapshot` giữ payload không đổi khi retry.

`state` ở đây là một mã được giới hạn vào `PENDING`, `SENDING`, `RETRY_WAIT` hoặc `BLOCKED` trong ví dụ. Code thực tế nên tạo enum/converter hoặc sealed type để tránh chuỗi sai; chọn String trong database minh họa để người học đọc được bằng SQL.

### 5.3. Database và DAO

```kotlin
// data/local/NotesDatabase.kt
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        PendingNoteOpEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

```kotlin
// data/local/NotesDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query("SELECT * FROM notes WHERE localId = :id LIMIT 1")
    fun observeNote(id: String): Flow<NoteEntity?>

    @Query("SELECT * FROM notes WHERE localId = :id LIMIT 1")
    suspend fun getNote(id: String): NoteEntity?

    @Upsert
    suspend fun upsertNote(note: NoteEntity)

    @Insert
    suspend fun insertOperation(operation: PendingNoteOpEntity)

    @Query(
        "SELECT * FROM pending_note_ops " +
            "WHERE noteLocalId = :noteId ORDER BY queueId"
    )
    fun observeOperations(
        noteId: String
    ): Flow<List<PendingNoteOpEntity>>

    @Query(
        "SELECT op.* FROM pending_note_ops AS op " +
            "INNER JOIN notes AS n ON n.localId = op.noteLocalId " +
            "WHERE op.state != 'BLOCKED' " +
            "AND n.syncIssue IS NULL " +
            "ORDER BY op.queueId LIMIT 1"
    )
    suspend fun nextProcessableOperation(): PendingNoteOpEntity?

    @Query(
        "SELECT * FROM pending_note_ops " +
            "WHERE operationId = :operationId LIMIT 1"
    )
    suspend fun getOperation(
        operationId: String
    ): PendingNoteOpEntity?

    @Query(
        "UPDATE pending_note_ops SET state = :state " +
            "WHERE operationId = :operationId"
    )
    suspend fun updateOperationState(
        operationId: String,
        state: String
    )

    @Query(
        "DELETE FROM pending_note_ops " +
            "WHERE operationId = :operationId"
    )
    suspend fun deleteOperation(operationId: String)
}
```

Ở DAO này, **thứ tự gửi** được lấy từ `queueId`. Với một ghi chú, các operation cần được gửi **tuần tự**, vì op-2 thường phụ thuộc revision server mà op-1 tạo ra. Nếu có nhiều Worker, cần bảo đảm không cùng xử lý một operation ở hai nơi; idempotency của backend là tuyến bảo vệ cuối cùng trước retry.

Truy vấn `nextProcessableOperation()` dùng `JOIN` để **bỏ qua note có `syncIssue` chưa được giải quyết**. Nếu chưa thể đăng nhập/giải quyết conflict, operation vẫn ở Room nhưng không được gửi lại mù quáng. Bản production còn phải có chính sách xử lý operation của note đã xóa, transaction claim/lease khi nhiều Worker cùng chạy, chỉ mục và cơ chế cho nhiều tài khoản.

## 6. Lưu tại Room trước, xếp đồng bộ sau

Repository là nơi quyết định ý nghĩa của nút “Lưu trên thiết bị”. Nó **không gọi Retrofit đồng bộ** trên đường ghi local; thời gian mạng không được quyết định lúc nào người dùng được tiếp tục gõ.

### 6.1. Tạo operation ngay trong transaction

```kotlin
// data/NotesLocalRepository.kt
import androidx.room.withTransaction
import java.util.UUID

data class LocalSaveReceipt(
    val revision: Long,
    val syncScheduleRequested: Boolean
)

interface SyncScheduler {
    fun requestSync()
}

class NotesLocalRepository(
    private val database: NotesDatabase,
    private val dao: NotesDao,
    private val scheduler: SyncScheduler,
    private val nowMillis: () -> Long = System::currentTimeMillis,
    private val newOperationId: () -> String = {
        UUID.randomUUID().toString()
    }
) {
    suspend fun saveLocal(
        localId: String,
        title: String,
        content: String
    ): LocalSaveReceipt {
        require(title.isNotBlank()) {
            "Tiêu đề không được để trống"
        }

        val nextRevision = database.withTransaction {
            val current = requireNotNull(dao.getNote(localId)) {
                "Không tìm thấy ghi chú"
            }
            val revision = current.localRevision + 1L

            dao.upsertNote(
                current.copy(
                    title = title,
                    content = content,
                    localRevision = revision,
                    lastLocalSaveAtMillis = nowMillis()
                    // Không sửa remoteRevision và acknowledgedRevision.
                    // Không xóa syncIssue cũ khi chưa giải quyết.
                )
            )

            dao.insertOperation(
                PendingNoteOpEntity(
                    operationId = newOperationId(),
                    noteLocalId = localId,
                    targetLocalRevision = revision,
                    titleSnapshot = title,
                    contentSnapshot = content,
                    createdAtMillis = nowMillis()
                )
            )
            revision
        }

        // Room đã commit; lịch Worker là công việc tách biệt.
        // Nếu scheduler có lỗi đồng bộ, vẫn phải trả rằng Room
        // đã lưu được, không nói sai là ghi chú biến mất.
        val scheduleRequested = runCatching {
            scheduler.requestSync()
        }.isSuccess

        return LocalSaveReceipt(
            revision = nextRevision,
            syncScheduleRequested = scheduleRequested
        )
    }
}
```

Code trên dành cho **ghi chú đã tồn tại**: `requireNotNull(dao.getNote(localId))` yêu cầu bản ghi local có sẵn. Khi tạo ghi chú mới, repository sẽ tạo UUID `localId` và chèn `NoteEntity(localRevision=1, acknowledgedRevision=0, remoteId=null, ...)` **cùng pending operation đầu tiên trong một transaction**; các quy tắc ở đây giữ nguyên. Không dùng ID Room của thiết bị thay cho ID server mà chưa có hợp đồng nhận dạng rõ.

Với sản phẩm thật, giới hạn độ dài trường và các quy tắc nghiệp vụ (nếu có) phải được kiểm tra trước commit; server vẫn phải kiểm tra lại khi đồng bộ. Trên thiết bị, có thể so sánh snapshot mới với snapshot đang lưu để **không tạo operation khi người dùng bấm Lưu mà không thay đổi gì**.

### 6.2. Vì sao không báo lỗi lưu local khi chỉ enqueue WorkManager lỗi?

`database.withTransaction` đã commit thành công thì **nội dung người dùng đã được lưu trên thiết bị**. `scheduler.requestSync()` có thể lỗi hoặc tiến trình bị hủy trước khi kịp chạy. Nếu ném lỗi “Không lưu được ghi chú” sau khi Room đã ghi xong, người dùng có thể bấm lại và tạo những bản sao thao tác không cần thiết.

Phần nhận biết chưa lên lịch ở ví dụ là `LocalSaveReceipt.syncScheduleRequested`. Nó nói lệnh enqueue đã **được yêu cầu mà không ném lỗi đồng bộ**, **không** phải WorkManager chắc chắn chạy hoặc server đã ACK. UI vẫn nên hiện `PENDING`, không phải `SYNCED`.

Để đảm bảo eventual sync sau khi app bị kill giữa commit và enqueue:

- Mỗi lần app khởi động/đăng nhập phù hợp, repository hoặc startup coordinator kiểm tra **outbox còn pending** rồi yêu cầu enqueue lại.
- Có thể có một công việc quét theo lịch nếu sản phẩm cần; cấu hình WorkManager tôn trọng giới hạn hệ thống và backoff.
- Không xóa outbox khi chỉ enqueue thành công; **chỉ xóa đúng operation khi server ACK hợp lệ**.
- Không dùng volatile `var isPending = true` trong ViewModel làm nguồn duy nhất; trạng thái đó mất khi process chết.

### 6.3. Nhiều thao tác local không được mất thứ tự

Ví dụ một ghi chú qua ba lần bấm “Lưu trên thiết bị”:

```text
notes:
  localId: note-local-7
  title: Bản C
  localRevision: 3
  acknowledgedRevision: 1

pending_note_ops:
  queueId: 20, op-2, targetLocalRevision: 2, titleSnapshot: Bản B
  queueId: 21, op-3, targetLocalRevision: 3, titleSnapshot: Bản C
```

Nội dung mà UI hiển thị là **Bản C**; server mới xác nhận **Bản A** (revision local 1). Worker phải gửi các operation theo **thứ tự được định nghĩa** và dùng điều kiện revision server thích hợp. Nó **không được** gửi op-3 đồng thời với op-2 nếu server yêu cầu cập nhật tuần tự cùng một bản ghi.

Với nhu cầu thực tế, outbox append mỗi lần lưu có thể sinh quá nhiều operation nếu người dùng lưu từng ký tự. Có thể giảm bằng debounce hợp lý, gộp **các operation chưa từng gửi**, hoặc chọn chiến lược lưu snapshot cuối. Nhưng phải giữ một quy tắc cứng: **operation đã gửi phải có ID và payload ổn định qua retry**.

## 7. Lấy SyncStatus từ Room Flow, không đoán từ Snackbar

Compose cần xem **trạng thái của bản ghi bền vững**. Không nên vẽ “Đã đồng bộ” chỉ vì một callback trong Activity đặt boolean thành true.

### 7.1. Ánh xạ note và outbox thành trạng thái

Để một màn chỉ quan sát ghi chú của nó, kết hợp hai `Flow`:

```kotlin
// data/ObserveSyncStatus.kt
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

class ObserveSyncStatus(
    private val dao: NotesDao
) {
    fun forNote(localId: String): Flow<SyncStatus> =
        combine(
            dao.observeNote(localId),
            dao.observeOperations(localId)
        ) { note, operations ->
            if (note == null) {
                // Route editor chỉ mở với note đã tồn tại.
                // Tầng điều hướng cần xử lý "không tìm thấy".
                error("Ghi chú không tồn tại")
            }

            val issue = note.syncIssue
            val phase = when {
                issue == "NEEDS_SIGN_IN" ->
                    SyncPhase.NEEDS_SIGN_IN

                issue == "CONFLICT" ->
                    SyncPhase.CONFLICT

                issue == "INVALID_DATA" ->
                    SyncPhase.INVALID_DATA

                operations.any { it.state == "SENDING" } ->
                    SyncPhase.SENDING

                operations.any { it.state == "RETRY_WAIT" } ->
                    SyncPhase.RETRY_WAIT

                operations.isNotEmpty() ||
                    note.acknowledgedRevision <
                    note.localRevision ->
                    SyncPhase.PENDING

                else -> SyncPhase.SYNCED
            }

            SyncStatus(
                phase = phase,
                pendingCount = operations.size,
                lastSyncedAtMillis = note.lastSyncedAtMillis
            )
        }
}
```

Đây là mapper tối giản cho route **đã mở một note hợp lệ**. Ứng dụng thật nên mô hình hóa `NoteNotFound`/`Loading` riêng thay vì ném lỗi nếu note bị xóa trong lúc đang xem. `syncIssue` là mã bền vững được Worker lưu; khi người dùng tiếp tục chỉnh sửa một note đang conflict, bài **không tự xóa trạng thái CONFLICT** chỉ vì có local edit mới. Người dùng phải giải quyết xung đột trước khi những thay đổi của note đó được gửi lại.

**Vì sao vừa kiểm tra số revision vừa kiểm tra outbox?**

- `acknowledgedRevision == localRevision` nhưng outbox còn operation: có thể trạng thái đồng bộ chưa được xác nhận sạch sẽ hoặc một thao tác nghiệp vụ khác còn chờ; đừng nói đã xong.
- `acknowledgedRevision < localRevision` nhưng outbox rỗng: có thể công việc bị mất hoặc DB đang ở trạng thái bất thường; nên vẫn thể hiện Pending và có cơ chế tái tạo/reconciliation có kiểm soát.
- `SYNCED` chỉ khi không có issue, không còn operation và bản local mới nhất đã ACK.

### 7.2. Nhãn dễ hiểu, không che hành động soạn

Một mapper tiếng Việt đơn giản:

```kotlin
fun SyncPhase.displayLabel(): String = when (this) {
    SyncPhase.SYNCED -> "Đã đồng bộ"
    SyncPhase.PENDING -> "Đã lưu trên thiết bị · Chờ đồng bộ"
    SyncPhase.SENDING -> "Đang đồng bộ · Vẫn có thể soạn"
    SyncPhase.RETRY_WAIT -> "Chưa đồng bộ · Sẽ thử lại"
    SyncPhase.NEEDS_SIGN_IN -> "Cần đăng nhập để đồng bộ"
    SyncPhase.CONFLICT -> "Có xung đột · Xem lại"
    SyncPhase.INVALID_DATA -> "Cần sửa dữ liệu để đồng bộ"
}
```

Đây là chuỗi minh họa; sản phẩm thực tế dùng `stringResource`/resources để bản địa hóa. **Không gắn “Đã đồng bộ” cho giá trị `SYNCED` nếu người dùng đang có chỉnh sửa chưa lưu vào Room**; lúc đó bản local vừa ACK nhưng **bản nháp trên màn** vẫn có thay đổi. Route Compose ở phần sau sẽ hiển thị thêm nhãn “Có thay đổi chưa lưu trên thiết bị”.

### 7.3. Nhãn SENDING cần được khôi phục nếu process chết

Code dùng `operations.state == "SENDING"` để vẽ trạng thái đang gửi. Khi Worker bắt đầu xử lý lại sau process death, cần đưa những operation `SENDING` **bị bỏ dở** về `PENDING`/`RETRY_WAIT`, hoặc dùng lease có thời hạn. Nếu không, một icon quay có thể tồn tại mãi dù không còn network request nào chạy. Do request có thể đã được server xử lý trước khi process chết, retry phải **giữ operationId và payload**; không tạo key mới để “bắt đầu lại”.

## 8. WorkManager lên lịch gửi, nhưng không điều khiển ô nhập

Một `SyncScheduler` có thể được triển khai bằng WorkManager:

```kotlin
// data/sync/WorkManagerSyncScheduler.kt
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class WorkManagerSyncScheduler(
    private val workManager: WorkManager
) : SyncScheduler {

    override fun requestSync() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setConstraints(constraints)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-sync",
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
```

**Lý do chọn `APPEND_OR_REPLACE` trong ví dụ:** khi đã có một Worker đang chạy, việc lưu local lần nữa vẫn yêu cầu một lượt kiểm tra outbox **sau chuỗi công việc hiện tại**, thay vì dễ bị bỏ qua vì `KEEP` trong tình huống worker đã kiểm tra thấy hàng đợi trống đúng lúc thao tác mới được thêm.

Đây chỉ là **một chính sách minh họa cho số thao tác lưu vừa phải**, không phải lựa chọn tối ưu cho mọi sản phẩm. `APPEND_OR_REPLACE` có thể làm chuỗi WorkRequest tăng lên khi người dùng lưu rất nhiều lần; nên **debounce/coalesce việc enqueue** và bảo đảm Worker xử lý batch hữu hạn. Nếu dùng `KEEP`, cần một cơ chế drain/re-enqueue/catch-up khác để không bỏ sót operation được thêm đúng lúc Worker kết thúc. Không dùng `REPLACE` bừa bãi khiến việc đồng bộ đang làm bị hủy liên tục mỗi lần người dùng nhấn lưu.

**Ý nghĩa `NetworkType.CONNECTED`:** WorkManager cố chạy khi có kết nối phù hợp, nhưng không chứng minh backend có thể truy cập, token còn hợp lệ hoặc request thành công. `Result.retry()` kích hoạt retry theo backoff khi lỗi tạm thời; `Result.success()` chỉ nói Worker đã xử lý công việc theo logic của nó, **không thay thế trạng thái ACK của từng note trong Room**.

### Ba điều khác nhau không được đánh đồng

| Sự kiện | Điều được xác nhận | Điều **chưa** được xác nhận |
| --- | --- | --- |
| Room transaction commit | Nội dung và operation được ghi local. | Server đã nhận. |
| `WorkManager.enqueueUniqueWork(...)` được gọi | Yêu cầu lên lịch đã được gửi tới WorkManager. | Worker chạy ngay, có mạng, có ACK. |
| Server ACK hợp lệ và repository transaction cập nhật DB | Một operation cụ thể được ACK. | Các local edit xuất hiện **sau** operation ấy đều đã đồng bộ. |

Khi UI có mạng nhưng WorkManager đang retry, người dùng **vẫn phải chỉnh sửa được**. Không tạo màn hình modal spinner chỉ để chờ đến khi outbox rỗng.

## 9. Xử lý ACK theo revision: không xóa mất bản chỉnh sửa mới

Đây là tình huống quan trọng nhất của bài. Khi server phản hồi cho **op-1 (revision local 1)**, note trên thiết bị có thể đã là **revision local 2**. Nếu Worker thay cả `NoteEntity` bằng body của op-1 rồi đánh dấu Synced, nó sẽ xóa bản B mà người dùng vừa lưu.

### 9.1. Hợp đồng remote cho một operation

Tầng remote phải chuyển HTTP thành kết quả đã phân loại, không trả trực tiếp `Response<NoteDto>` cho Composable:

```kotlin
// data/sync/PushResult.kt
sealed interface PushResult {
    data class Ack(
        val remoteId: String,
        val newServerRevision: Long
    ) : PushResult

    data object TemporaryFailure : PushResult

    data class RequiresAction(
        val issueCode: String
    ) : PushResult
}

interface NotesRemoteDataSource {
    suspend fun push(
        operation: PendingNoteOpEntity,
        note: NoteEntity
    ): PushResult
}
```

`push` gửi snapshot bất biến của operation, không đọc một title mới rồi thay payload của thao tác cũ:

- Nếu `note.remoteId == null`, dùng **create endpoint** với client-generated note ID và `operationId` làm idempotency key **nếu server hỗ trợ**.
- Nếu `note.remoteId != null`, dùng **update endpoint** với `remoteRevision` hiện đã được ACK làm điều kiện cập nhật (ví dụ expectedRevision hoặc `If-Match`, đúng hợp đồng backend).
- Với cùng `operationId` sau timeout, gửi lại **cùng payload snapshot**. Không sinh key mới trong `doWork()`.
- `Ack` chỉ được tạo khi HTTP status, body, ID, revision và quy tắc nghiệp vụ đều hợp lệ; `202 Accepted` thường chưa phải ACK hoàn thành.
- Map timeout/`IOException`, 429, 502/503/504 thành lỗi **có thể retry** theo chính sách. Map `401`, `409`, `422` thành vấn đề cần xử lý, không thử lại vô hạn cùng dữ liệu.

Ví dụ server giả định cam kết **same logical operation ID + same request payload → cùng kết quả**, giúp retry an toàn nếu server đã xử lý trước khi mạng đứt. Một header tên `Idempotency-Key` **không đủ** nếu backend không thực thi quy tắc đó.

### 9.2. Worker lấy từng operation và cập nhật kết quả an toàn

```kotlin
// data/sync/NotesSyncProcessor.kt
import androidx.room.withTransaction
import java.io.IOException
import kotlinx.coroutines.CancellationException

enum class SyncStep {
    DRAINED,
    PROCESSED,
    RETRY_LATER
}

// Hàm thuần có thể unit test: ACK bản cũ chỉ thay metadata.
fun NoteEntity.mergeAckMetadata(
    operation: PendingNoteOpEntity,
    ack: PushResult.Ack,
    atMillis: Long
): NoteEntity {
    require(localId == operation.noteLocalId)
    require(operation.targetLocalRevision <= localRevision)
    require(ack.remoteId.isNotBlank())
    require(ack.newServerRevision > 0L)

    return copy(
        remoteId = ack.remoteId,
        remoteRevision = maxOf(
            remoteRevision ?: 0L,
            ack.newServerRevision
        ),
        acknowledgedRevision = maxOf(
            acknowledgedRevision,
            operation.targetLocalRevision
        ),
        lastSyncedAtMillis = atMillis
        // title, content, localRevision và syncIssue giữ nguyên.
    )
}

class NotesSyncProcessor(
    private val database: NotesDatabase,
    private val dao: NotesDao,
    private val remote: NotesRemoteDataSource,
    private val nowMillis: () -> Long = System::currentTimeMillis
) {
    suspend fun processOne(): SyncStep {
        // Snapshot operation và note ở thời điểm lấy hàng đợi.
        // WorkManager dùng một unique work chain ở ví dụ này.
        val next = database.withTransaction {
            val op = dao.nextProcessableOperation()
                ?: return@withTransaction null
            val note = requireNotNull(dao.getNote(op.noteLocalId))
            dao.updateOperationState(op.operationId, "SENDING")
            op to note
        } ?: return SyncStep.DRAINED

        val (operation, sentNote) = next

        val outcome = try {
            remote.push(operation, sentNote)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            PushResult.TemporaryFailure
        }

        return when (outcome) {
            is PushResult.Ack -> {
                database.withTransaction {
                    // Có thể đã được xử lý ở một lượt khác.
                    val stillExists = dao.getOperation(
                        operation.operationId
                    ) != null

                    if (stillExists) {
                        val current = requireNotNull(
                            dao.getNote(operation.noteLocalId)
                        )

                        dao.upsertNote(
                            current.mergeAckMetadata(
                                operation = operation,
                                ack = outcome,
                                atMillis = nowMillis()
                            )
                        )
                        dao.deleteOperation(operation.operationId)
                    }
                }
                SyncStep.PROCESSED
            }

            PushResult.TemporaryFailure -> {
                dao.updateOperationState(
                    operation.operationId,
                    "RETRY_WAIT"
                )
                SyncStep.RETRY_LATER
            }

            is PushResult.RequiresAction -> {
                database.withTransaction {
                    val current = requireNotNull(
                        dao.getNote(operation.noteLocalId)
                    )
                    dao.upsertNote(
                        current.copy(
                            syncIssue = outcome.issueCode
                        )
                    )
                    dao.updateOperationState(
                        operation.operationId,
                        "BLOCKED"
                    )
                }
                // Operation vẫn tồn tại cho luồng xử lý sau.
                SyncStep.PROCESSED
            }
        }
    }
}
```

**Bất biến khi ACK op-1 trong lúc note đang ở localRevision 2:**

```text
Trước ACK:
  notes: title=B, localRevision=2, acknowledgedRevision=0
  outbox: op-1 (A, rev1), op-2 (B, rev2)

Sau ACK op-1:
  notes: title=B, localRevision=2, acknowledgedRevision=1
  outbox: op-2 (B, rev2) vẫn còn

SyncStatus: PENDING (hoặc SENDING nếu op-2 đã bắt đầu)
TUYỆT ĐỐI KHÔNG: title=A, localRevision=1, trạng thái SYNCED
```

`current.copy(...)` trong nhánh ACK chỉ cập nhật **metadata đồng bộ** trên entity vừa đọc lại **trong transaction**, không thay `title`/`content`. Bởi vậy việc người dùng sửa B trong khi A đang gửi không bị ACK A ghi đè. Chỉ sau khi op-2 cũng được xác nhận và outbox rỗng mới có thể phát `SYNCED`.

**Các ranh giới cần lưu ý khi đưa vào sản phẩm:**

1. `SyncStep.PROCESSED` với một lỗi 401/409/422 chỉ nói Worker **đã phân loại và ghi lại vấn đề**, không có nghĩa ghi chú đã sync. `syncIssue` và operation `BLOCKED` vẫn tồn tại.
2. Ví dụ dùng `maxOf` để không giảm remote revision/ack revision; server vẫn phải có **quy tắc revision và thứ tự thao tác** đúng. Không chấp nhận ACK thiếu version hoặc ACK từ một tài khoản khác.
3. `RequiresAction.issueCode` phải được giới hạn về mã biết trước như `NEEDS_SIGN_IN`, `CONFLICT`, `INVALID_DATA`. Không lấy nguyên `error.message` tùy ý làm giá trị cần so sánh ở UI.
4. Code minh họa chưa giải quyết xóa note trong lúc đang sync, phân quyền nhiều tài khoản, cập nhật đồng thời từ nhiều thiết bị, hoặc hai process cùng claim operation. Các trường hợp đó cần transaction/lease, tombstone, retry policy và contract test riêng.
5. Nếu process chết ngay sau server ACK nhưng trước transaction Room, operation vẫn còn với **cùng `operationId` và payload**. Lần chạy lại phải được server xử lý idempotent; không tạo operation ID mới.
6. Với `SENDING` còn sót sau process death, lần WorkManager chạy lại có thể thử lại operation có trạng thái đó với key cũ; UI nên hiển thị “đang thử lại”/reconcile thay vì một spinner vĩnh viễn. Hệ thống nhiều Worker cần cơ chế lease, không chỉ điều kiện String.

### 9.3. CoroutineWorker xử lý hàng đợi

```kotlin
// data/sync/NotesSyncWorker.kt
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class NotesSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val processor: NotesSyncProcessor
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        // Giới hạn một lượt để không giữ Worker mãi mãi.
        repeat(50) {
            when (processor.processOne()) {
                SyncStep.DRAINED ->
                    return Result.success()

                SyncStep.PROCESSED ->
                    Unit

                SyncStep.RETRY_LATER ->
                    return Result.retry()
            }
        }

        // Còn việc quá 50 operations:
        // backoff và thử tiếp, không báo SYNCED.
        return Result.retry()
    }
}
```

Đây là **khung Worker có inject dependency**, cần `WorkerFactory` hoặc cơ chế như Hilt WorkManager integration để tạo `NotesSyncWorker` với `NotesSyncProcessor`. WorkManager mặc định không tự truyền tham số thứ ba qua constructor này. Với mỗi batch và chính sách retry, ứng dụng thực còn phải xử lý lỗi bất ngờ, timeout, mất quyền đăng nhập, cancel, giới hạn thời gian Worker và quy trình recovery khi gặp lỗi database.

**Nếu lỗi là conflict/401:** Processor đánh dấu vấn đề và tiếp tục operation khác còn xử lý được. Truy vấn `JOIN ... n.syncIssue IS NULL` ngăn các operation còn lại của note đó gửi đi khi conflict/auth chưa được giải quyết. Không tạo vòng lặp retry vô hạn cho note có dữ liệu lỗi.

**Nếu lỗi mạng tạm thời:** `Result.retry()` để WorkManager backoff với constraints. Request được retry **không đổi ID/payload**. Hệ thống có thể đình hoãn tác vụ do Doze, quota, pin, battery saver hoặc mất mạng; UI phải giữ nhãn Pending/Retry thay vì khẳng định một thời hạn đồng bộ.

## 10. Compose editor: luôn sửa được nội dung, dù SENDING

Đến đây dữ liệu đồng bộ đã được giữ trong Room. Ta xây ViewModel cho **bản nháp màn soạn**, tách khỏi SyncStatus.

### 10.1. EditorDraftState

```kotlin
// ui/EditorDraftState.kt
data class EditorDraftState(
    val title: String = "",
    val content: String = "",
    val hasUnsavedLocalChanges: Boolean = false,
    val savingLocal: Boolean = false,
    val localSaveError: String? = null
)
```

**Vì sao có `hasUnsavedLocalChanges`?** Khi người dùng đang gõ chữ C sau lần lưu local B, nhãn sync có thể vẫn là `PENDING` cho B. Nhưng phải có một nhãn **riêng** “Có thay đổi chưa lưu trên thiết bị” cho C. Nếu không, người dùng đọc “Đã lưu trên thiết bị” có thể tưởng mọi ký tự đang nhìn thấy đã được Room ghi.

### 10.2. ViewModel: local save không đợi HTTP

```kotlin
// ui/NoteEditorViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val noteId: String,
    private val repository: NotesLocalRepository,
    private val syncStatusSource: ObserveSyncStatus
) : ViewModel() {

    private val _draft = MutableStateFlow(EditorDraftState())
    val draft: StateFlow<EditorDraftState> = _draft.asStateFlow()

    val syncStatus = syncStatusSource.forNote(noteId)

    // Giả sử route đã tải note vào draft khi mở màn hình.
    // Hàm này nên chỉ gọi khi khởi tạo bản nháp, không gọi
    // mỗi lần Room Flow phát ACK (tránh ghi đè chữ đang gõ).
    fun initializeFromNote(note: NoteEntity) {
        if (!_draft.value.hasUnsavedLocalChanges) {
            _draft.value = EditorDraftState(
                title = note.title,
                content = note.content
            )
        }
    }

    fun onTitleChanged(value: String) {
        _draft.value = _draft.value.copy(
            title = value,
            hasUnsavedLocalChanges = true,
            localSaveError = null
        )
    }

    fun onContentChanged(value: String) {
        _draft.value = _draft.value.copy(
            content = value,
            hasUnsavedLocalChanges = true,
            localSaveError = null
        )
    }

    fun saveLocally() {
        val snapshot = _draft.value
        if (snapshot.savingLocal ||
            !snapshot.hasUnsavedLocalChanges
        ) return

        _draft.value = snapshot.copy(
            savingLocal = true,
            localSaveError = null
        )

        viewModelScope.launch {
            try {
                repository.saveLocal(
                    localId = noteId,
                    title = snapshot.title,
                    content = snapshot.content
                )

                // Người dùng có thể vẫn đang gõ trong lúc
                // Room commit. Không xóa dirty nếu đã gõ thêm.
                val latest = _draft.value
                val stillDirty =
                    latest.title != snapshot.title ||
                        latest.content != snapshot.content
                _draft.value = latest.copy(
                    hasUnsavedLocalChanges = stillDirty
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _draft.value = _draft.value.copy(
                    hasUnsavedLocalChanges = true,
                    localSaveError =
                        "Chưa lưu được trên thiết bị, hãy thử lại"
                )
            } finally {
                _draft.value = _draft.value.copy(
                    savingLocal = false
                )
            }
        }
    }
}
```

Phần `initializeFromNote` là ví dụ luồng mở ghi chú: route/ViewModel thực tế cần quan sát/tải note ban đầu có trạng thái loading/not-found, sau đó **không tự gán lại văn bản khi Room chỉ thay metadata ACK**. Nếu người dùng đã chỉnh sửa, một bản ghi Room mới đến từ worker không được phép ghi đè bản nháp không có xác nhận. Với sản phẩm nhiều màn/đa thiết bị, cần thêm chính sách giải quyết thay đổi thật sự của nội dung.

**Trong code này, `savingLocal` có thể vô hiệu hóa thao tác “Lưu trên thiết bị” đang chạy để tránh hai transaction trùng, nhưng `TextField` luôn enabled.** Nếu người dùng gõ thêm trong khi local save đang chạy, so sánh `snapshot` với bản nháp mới nhất giữ `hasUnsavedLocalChanges=true`. Không có network await trong đường lưu này.

**Quan trọng khi rời màn hình:** vì demo dùng nút Lưu tường minh, người dùng phải thấy trạng thái chưa lưu local và nhận xác nhận trước khi bỏ bản nháp. Nếu sản phẩm yêu cầu tự động lưu từng thay đổi, cần debounce/throttle write và **flush bản cuối** khi điều hướng/rời màn, hoặc dùng cơ chế draft bền vững (ví dụ SavedStateHandle cho text nhỏ với giới hạn phù hợp nhưng **không thay Room**) để không mất vài ký tự cuối chưa commit.

### 10.3. Màn hình Compose và nhãn trạng thái

```kotlin
// ui/NoteEditorScreen.kt
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorScreen(
    draft: EditorDraftState,
    sync: SyncStatus,
    onTitleChange: (String) -> Unit,
    onContentChange: (String) -> Unit,
    onSaveLocal: () -> Unit,
    onResolveSyncIssue: () -> Unit
) {
    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = draft.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
            // KHÔNG disabled theo sync.phase.
        )

        OutlinedTextField(
            value = draft.content,
            onValueChange = onContentChange,
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth()
            // Vẫn nhập được khi WorkManager đang SENDING.
        )

        if (draft.hasUnsavedLocalChanges) {
            Text("Có thay đổi chưa lưu trên thiết bị")
        } else {
            Text("Bản nháp đang hiển thị đã được lưu trên thiết bị")
        }

        draft.localSaveError?.let { Text(it) }

        Button(
            enabled = !draft.savingLocal &&
                draft.hasUnsavedLocalChanges,
            onClick = onSaveLocal
        ) {
            Text(
                if (draft.savingLocal) {
                    "Đang lưu trên thiết bị..."
                } else {
                    "Lưu trên thiết bị"
                }
            )
        }

        Text(sync.phase.displayLabel())

        if (sync.phase == SyncPhase.CONFLICT ||
            sync.phase == SyncPhase.NEEDS_SIGN_IN ||
            sync.phase == SyncPhase.INVALID_DATA
        ) {
            Button(onClick = onResolveSyncIssue) {
                Text("Xử lý vấn đề đồng bộ")
            }
        }
    }
}
```

`onResolveSyncIssue` thuộc luồng điều hướng/xác thực/giải quyết xung đột cụ thể của ứng dụng. Không cho nút này gọi lại `retry()` mù quáng khi backend đang báo 409/422 hoặc chưa có token hợp lệ.

Màn hình rõ ràng có **hai loại nhãn**: một nhãn mô tả **nội dung đang soạn đã lưu local chưa**, và một nhãn mô tả **bản đã lưu local đã đồng bộ chưa**. Chúng có thể cùng hiển thị “Có thay đổi chưa lưu trên thiết bị” và “Đang đồng bộ”, đó **không phải mâu thuẫn** — Worker đang gửi bản cũ, người dùng đang gõ bản mới.

### 10.4. Thu thập Flow theo vòng đời

Ở route, dùng `collectAsStateWithLifecycle` cho cả hai dữ liệu:

```kotlin
// Bên trong một @Composable route đã nhận ViewModel.
val draft by viewModel.draft.collectAsStateWithLifecycle()

val sync by viewModel.syncStatus.collectAsStateWithLifecycle(
    initialValue = SyncStatus(
        phase = SyncPhase.PENDING,
        pendingCount = 0,
        lastSyncedAtMillis = null
    )
)

NoteEditorScreen(
    draft = draft,
    sync = sync,
    onTitleChange = viewModel::onTitleChanged,
    onContentChange = viewModel::onContentChanged,
    onSaveLocal = viewModel::saveLocally,
    onResolveSyncIssue = { /* navigate to resolution flow */ }
)
```

Đây là **phần thân route**, không phải file đầy đủ. Cần `import androidx.compose.runtime.getValue` và `import androidx.lifecycle.compose.collectAsStateWithLifecycle`, cùng ViewModel/DI/Navigation. Giá trị `PENDING` ban đầu ở đây là **placeholder khi chưa đọc Room**, không phải kết luận thật sự note đang pending; sản phẩm nên dùng `Loading/Unknown` đến khi Flow phát kết quả đầu tiên.

Không gọi `repository.saveLocal` ngay trong thân composable khi recomposition; chỉ kích hoạt qua callback người dùng hoặc một hiệu ứng có khóa và vòng đời rõ. Đừng tạo Room database mới trong Composable.

## 11. Phân biệt lỗi mạng, lỗi xác thực và xung đột

Không phải lỗi đồng bộ nào cũng nên được WorkManager tự thử lại. Một chính sách cụ thể giúp UI trả lời đúng câu hỏi: **“Ghi chú đã được lưu ở đâu và cần làm gì tiếp?”**

| Tình huống | Bản Room | Outbox | Trạng thái UI | Bước tiếp theo |
| --- | --- | --- | --- | --- |
| Máy mất mạng | Giữ dữ liệu mới nhất | Giữ pending | “Đã lưu máy · Chờ mạng”. | Worker đợi constraints và retry có kiểm soát. |
| Timeout khi gửi | Giữ dữ liệu mới nhất | Giữ **cùng operation ID** | “Chưa đồng bộ · Sẽ thử lại”. | Retry cùng payload và key, vì server có thể đã xử lý. |
| HTTP 503 / 502 / 504 | Giữ dữ liệu mới nhất | Giữ pending | “Máy chủ đang bận”. | Backoff với giới hạn hợp lý. |
| HTTP 429 | Giữ dữ liệu mới nhất | Giữ pending | “Tạm giới hạn đồng bộ”. | Theo `Retry-After`/quota và backoff. |
| HTTP 401 | Giữ dữ liệu mới nhất | Giữ blocked op | “Cần đăng nhập”. | Refresh token có giới hạn, hoặc người dùng đăng nhập lại. |
| HTTP 403 | Giữ dữ liệu mới nhất | Giữ trạng thái cần xử lý | “Không có quyền đồng bộ”. | Không retry cùng quyền không hợp lệ. |
| HTTP 409/412 | Giữ **bản nháp local** | Giữ blocked op | “Có phiên bản khác · Giải quyết xung đột”. | Tải bản server, xem khác biệt, merge/chọn phiên bản. |
| HTTP 422 | Giữ bản nháp local | Giữ blocked op | “Dữ liệu chưa hợp lệ”. | Sửa input hoặc xử lý lỗi field, rồi lập operation hợp lệ. |
| ACK 200/201 cho bản cũ | Giữ bản local mới | Xóa **đúng op đã ACK**, giữ op sau | “Chờ đồng bộ” nếu còn thay đổi. | Tiếp tục các op tiếp theo. |
| Room transaction thất bại | **Chưa ghi được bản mới** | Không tạo op mới | “Chưa lưu trên thiết bị”. | Giữ draft trong UI, báo lỗi và cho lưu lại. |

### 11.1. Xung đột không giải quyết bằng retry vô hạn

Ví dụ cùng một ghi chú có `remoteRevision=5` trên thiết bị, nhưng server đã ở revision 6 do thiết bị khác sửa. Request PATCH mang điều kiện revision 5 nhận `409 Conflict` hoặc `412 Precondition Failed` theo contract.

**Không làm:** tự bỏ `expectedRevision` rồi gửi bản local lên lại, ghi đè phiên bản server mà người dùng chưa biết.

**Nên làm:**

1. Giữ cả bản local chưa sync và outbox bền vững; không xóa ghi chú khỏi Room.
2. Ghi `syncIssue="CONFLICT"`, hiện nút “Xem thay đổi” mà **không vô hiệu hóa TextField**.
3. Lấy bản server mới nhất và cho người dùng xem khác biệt/áp quy tắc merge đã thiết kế.
4. Khi người dùng xác nhận cách giải quyết, tạo một **operation ID/payload mới** và revision server mới phù hợp; xử lý/supersede operation cũ bị block theo chính sách.
5. Bỏ trạng thái conflict **chỉ sau khi đã lưu quyết định giải quyết**, không tự bỏ vì người dùng vừa gõ thêm một ký tự.

Nếu cần auto-merge các trường độc lập, phải có logic và kiểm thử rõ ràng, đặc biệt với nội dung văn bản dài. Không dùng “last response wins” hoặc timestamp thiết bị không đáng tin để ghi đè một thay đổi khác.

### 11.2. Khi đăng nhập lại hoặc sửa lỗi dữ liệu

Với `NEEDS_SIGN_IN`, sau khi xác thực lại thành công, ứng dụng có thể chuyển những operation `BLOCKED` phù hợp trở về `PENDING` và schedule sync. Cần bảo đảm chúng **vẫn thuộc đúng tài khoản**; không gửi ghi chú của tài khoản A bằng token của tài khoản B.

Với `INVALID_DATA`, người dùng sửa một trường không hợp lệ; không retry cùng operation cũ có payload sai. Repository cần **đóng/supersede operation lỗi** và tạo operation mới với snapshot hợp lệ trong một transaction. Không xóa outbox cũ trước khi có kế hoạch bảo toàn phiên bản và khả năng khôi phục.

### 11.3. Bảo vệ dữ liệu và thông tin chẩn đoán

- Dữ liệu ghi chú có thể nhạy cảm. Không ghi toàn bộ `title/content`, access token, payload outbox hay HTTP body vào Logcat bản release.
- Log phục vụ chẩn đoán có thể chứa `operationId` đã rút gọn/redact, HTTP status, mã lỗi và revision không định danh nhạy cảm, theo chính sách privacy của sản phẩm.
- Không hiển thị thông điệp kỹ thuật chưa kiểm soát từ server trực tiếp trong Compose. Map error code sang resource tiếng Việt.
- WorkManager không thay thế xác thực và quyền sở hữu ghi chú ở backend. Mọi PATCH/POST phải được server kiểm tra quyền.
- Nếu dùng nhiều tài khoản, outbox cần được phân vùng theo chủ sở hữu; khi đăng xuất, không gửi nhầm thao tác của tài khoản trước.

## 12. Kiểm thử tình huống “đang sync vẫn soạn được”

Cốt lõi cần kiểm thử là **trạng thái cuối cùng không phụ thuộc thời điểm network trả kết quả**. Không dùng mạng thật và `Thread.sleep` để mong race xuất hiện ngẫu nhiên. Có thể kiểm tra hàm merge ACK thuần Kotlin, rồi kiểm tra Room/Worker bằng fake server điều khiển kết quả.

### 12.1. Unit test: ACK của revision 1 không ghi đè revision 2

```kotlin
// test/NoteAckTest.kt
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteAckTest {
    @Test
    fun oldAckDoesNotOverwriteNewerLocalText() {
        val note = NoteEntity(
            localId = "local-7",
            remoteId = null,
            title = "Bản B",
            content = "Nội dung B mới hơn",
            localRevision = 2L,
            acknowledgedRevision = 0L,
            remoteRevision = null,
            syncIssue = null,
            lastLocalSaveAtMillis = 2000L,
            lastSyncedAtMillis = null
        )

        val oldOperation = PendingNoteOpEntity(
            operationId = "op-1",
            noteLocalId = "local-7",
            targetLocalRevision = 1L,
            titleSnapshot = "Bản A",
            contentSnapshot = "Nội dung A",
            createdAtMillis = 1000L
        )

        val afterAck = note.mergeAckMetadata(
            operation = oldOperation,
            ack = PushResult.Ack(
                remoteId = "server-7",
                newServerRevision = 11L
            ),
            atMillis = 3000L
        )

        assertEquals("Bản B", afterAck.title)
        assertEquals(
            "Nội dung B mới hơn",
            afterAck.content
        )
        assertEquals(2L, afterAck.localRevision)
        assertEquals(1L, afterAck.acknowledgedRevision)
        assertEquals(11L, afterAck.remoteRevision)
        assertEquals("server-7", afterAck.remoteId)
    }
}
```

Đây là **JUnit4 unit test chạy không cần network hay Android UI**, dùng đúng hàm `mergeAckMetadata` từ mục 9. Việc hàm giữ nguyên title/content và localRevision mới nhất là bất biến quan trọng nhất. Test này chưa chứng minh outbox xóa đúng operation; cần thêm test database transaction.

### 12.2. Kiểm thử tích hợp Room với fake remote có thể điều khiển

Để kiểm tra cả outbox, hãy tạo một DB Room **riêng cho test** và fake `NotesRemoteDataSource` với một `CompletableDeferred<PushResult>` cho op-1:

```kotlin
// Fake dùng trong test; dùng cùng interface của mục 9.
import kotlinx.coroutines.CompletableDeferred

class ControlledRemote : NotesRemoteDataSource {
    val op1Reply = CompletableDeferred<PushResult>()
    val calls = mutableListOf<String>()

    override suspend fun push(
        operation: PendingNoteOpEntity,
        note: NoteEntity
    ): PushResult {
        calls += operation.operationId
        return if (operation.operationId == "op-1") {
            op1Reply.await()
        } else {
            PushResult.Ack(
                remoteId = "server-7",
                newServerRevision = 12L
            )
        }
    }
}
```

**Kịch bản test tích hợp cần làm theo đúng thứ tự:**

1. Tạo note local `localId="local-7"` ở `revision=1`, title A, `acknowledgedRevision=0`, chèn op-1 trong cùng Room transaction.
2. Khởi chạy `processor.processOne()` trên coroutine test; fake giữ op-1 **đang chờ** tại `op1Reply.await()`.
3. Trong khi network chưa có ACK, gọi `repository.saveLocal("local-7", "Bản B", ...)`. Kiểm tra Room **đã có B**, `localRevision=2` và outbox có thêm op-2, mà không phải đợi op-1 trả kết quả.
4. Fake hoàn tất op-1 bằng `op1Reply.complete(PushResult.Ack("server-7", 11L))`.
5. Sau khi xử lý transaction ACK, kiểm tra note **vẫn là B**, `acknowledgedRevision=1`; outbox **đã xóa op-1 nhưng còn op-2**, UI mapper trả `PENDING`.
6. Tiếp tục xử lý op-2, fake ACK revision server 12; kiểm tra outbox rỗng và `acknowledgedRevision=localRevision=2`, UI mapper trả `SYNCED`.

Dùng `Room.inMemoryDatabaseBuilder` (hoặc DB file cách ly cho persistence test), Kotlin coroutines-test `runTest` và các coroutine scheduler/fake phù hợp. **Không dựa vào `delay(500)` thực** để tạo thứ tự; đợi fake xác nhận op-1 đã bắt đầu trước khi lưu B rồi chủ động `complete()` khi cần. Kiểm thử này phải dùng cùng schema DAO, transaction và processor; một test chỉ gọi `mergeAckMetadata` chưa đủ để chứng minh operation xóa đúng.

### 12.3. Compose UI test: không khóa TextField khi SENDING

Màn `NoteEditorScreen` nhận state/callback nên có thể test trực tiếp bằng Compose UI test:

```kotlin
// androidTest/NoteEditorScreenTest.kt
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.performTextInput
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class NoteEditorScreenTest {
    @get:Rule val rule = createComposeRule()

    @Test
    fun editorAllowsTypingWhileSyncIsSending() {
        val received = mutableListOf<String>()

        rule.setContent {
            MaterialTheme {
                NoteEditorScreen(
                    draft = EditorDraftState(
                        title = "A",
                        content = "Nội dung",
                        hasUnsavedLocalChanges = true
                    ),
                    sync = SyncStatus(
                        phase = SyncPhase.SENDING,
                        pendingCount = 1,
                        lastSyncedAtMillis = null
                    ),
                    onTitleChange = { received += it },
                    onContentChange = {},
                    onSaveLocal = {},
                    onResolveSyncIssue = {}
                )
            }
        }

        rule.onAllNodes(hasSetTextAction())[0]
            .performTextInput("B")
        rule.runOnIdle {
            assertTrue(received.isNotEmpty())
        }
    }
}
```

Đây là **instrumentation test** yêu cầu Compose UI test dependency và runner. Test truyền `SENDING` có chủ đích rồi thử gõ vào ô đầu tiên. Nếu trước đó code đặt `enabled = sync.phase != SENDING`, thao tác nhập sẽ không hoạt động như yêu cầu. Có thể thêm assertion nhãn “Đang đồng bộ” được hiển thị, nhưng test chính là **input vẫn nhận được callback**.

### 12.4. Các trường hợp bổ sung

| Ca kiểm thử | Dữ kiện | Kết quả đúng |
| --- | --- | --- |
| Lưu local khi offline | Network disconnected, Room còn hoạt động. | Nội dung được commit; UI “Đã lưu máy · Chờ đồng bộ”. |
| User sửa B trong lúc gửi A | A in-flight, B được commit. | Không chờ A để lưu B; TextField luôn enabled. |
| ACK A đến sau B | ACK op-1 khi localRevision=2. | B giữ nguyên; acknowledgedRevision=1; op-2 vẫn pending. |
| ACK B hợp lệ | Backend xác nhận op-2. | Outbox rỗng, latest revision được ACK → `SYNCED`. |
| Timeout sau khi server nhận | Client không đọc được ACK op-1. | Retry **cùng operationId/payload**, server không tạo trùng. |
| HTTP 503 | Server lỗi tạm thời. | `RETRY_WAIT`, WorkManager retry/backoff, dữ liệu Room vẫn giữ. |
| HTTP 401 | Token hết hạn. | `NEEDS_SIGN_IN`, không lặp vô hạn cùng token. |
| HTTP 409 | Revision khác máy chủ. | `CONFLICT`, giữ bản nháp local, không tự ghi đè. |
| HTTP 422 | Nội dung không hợp lệ theo contract. | `INVALID_DATA`, cần sửa; không retry payload cũ. |
| Room đầy hoặc lỗi transaction | Commit local thất bại. | Draft vẫn còn ở UI, nhãn **chưa lưu trên thiết bị**. |
| Gõ khi local save đang chạy | Snapshot A đang commit, người dùng gõ B. | Không khóa nhập; sau A commit, bản nháp B vẫn dirty. |
| Process bị kill sau Room commit trước enqueue | Outbox có op; WorkManager chưa được lên lịch. | Startup/catch-up quét outbox rồi schedule lại. |
| Process bị kill sau server ACK trước Room ACK | Server xử lý op nhưng Room còn pending. | Retry cùng op ID và snapshot; ACK idempotent. |
| WorkManager báo SUCCEEDED khi note còn blocked | Worker đã xử lý lỗi vĩnh viễn. | Note vẫn ở `NEEDS_SIGN_IN`/`CONFLICT`, không hiển thị SYNCED. |
| Offline nhiều giờ | Thiết bị không có mạng đủ điều kiện. | Nội dung soạn/lưu Room bình thường, outbox giữ trạng thái. |
| Đổi tài khoản khi outbox còn | Nhiều account trên một thiết bị. | Không gửi op của tài khoản trước bằng token mới. |
| Thiết bị xoay màn hình | ViewModel theo owner phù hợp còn sống. | Không tạo operation mới chỉ vì recomposition. |
| App bị khôi phục sau process death | Room/outbox còn, in-flight cũ chưa xác nhận. | Khôi phục trạng thái bền vững và thử lại có kiểm soát. |

Đối với test WorkManager, dùng WorkManager testing utilities để điều khiển constraints/trạng thái công việc; test server giả để kiểm tra header idempotency, revision và xử lý response thực. Test UI trên thiết bị cần thử TalkBack, cỡ chữ lớn, dark theme và trạng thái không có kết nối. Đừng chỉ nhìn icon spinner để kết luận đồng bộ an toàn.

## 13. Những lỗi thường gặp khi phản ánh trạng thái đồng bộ

| Dấu hiệu hoặc cách làm | Vì sao không đúng | Cách xử lý |
| --- | --- | --- |
| `enabled = !isSyncing` cho mọi TextField | Một request chậm có thể khóa toàn màn soạn. | Chỉ khóa thao tác local xung đột ngắn nếu cần; **vẫn cho gõ khi sync**. |
| Hiện “Đã lưu” ngay khi nhấn nút | Room transaction có thể thất bại. | Chỉ báo đã lưu local sau khi transaction commit; hiển thị lỗi local nếu thất bại. |
| Hiện “Đã đồng bộ” ngay sau `enqueueUniqueWork` | Enqueue chưa có nghĩa đã upload. | Đợi ACK hợp lệ được ghi vào Room. |
| Một `isLoading` dùng cho cả Room và HTTP | Không phân biệt local save, retry và upload. | Tách `EditorDraftState` với `SyncStatus`. |
| `WorkInfo.state == SUCCEEDED` thì mọi note thành SYNCED | Worker có thể bỏ qua note conflict/auth hoặc chỉ xử lý một phần. | Dựa trên ACK revision, outbox và issue của từng note. |
| ACK của op-1 đặt `syncState=SYNCED` khi op-2 còn chờ | Bản B mới hơn chưa có ACK. | Kiểm tra `acknowledgedRevision == localRevision` **và** outbox rỗng. |
| ACK của op-1 ghi cả title/content cũ vào Room | Ghi đè bản mới người dùng vừa sửa. | ACK chỉ cập nhật metadata sync của **bản ghi mới nhất được đọc lại trong transaction**. |
| Timeout → tạo operation ID mới để retry POST | Server có thể đã tạo note trước khi mất response. | Retry cùng idempotency key và payload, server phải hỗ trợ dedup. |
| Thay payload op-1 bằng nội dung mới B nhưng giữ `operationId=op-1` | Một key đi với hai payload khác nhau. | Operation đã gửi là snapshot bất biến; tạo op-2 hoặc coalesce khi **chưa gửi** có quy tắc. |
| WorkManager gửi nhiều operation cùng note song song | Có thể dùng remoteRevision cũ và sinh conflict không cần thiết. | Serialize thứ tự từng note, hoặc có concurrency contract phù hợp. |
| Room có note mới nhưng không có pending op | Process chết giữa hai bước ghi riêng rẽ. | Ghi note + outbox trong cùng Room transaction. |
| Room commit xong nhưng enqueue WorkManager chưa kịp | Outbox bền vững vẫn còn nhưng không ai gọi sync. | Startup/catch-up quét outbox rồi enqueue; có lịch bổ trợ nếu cần. |
| App dừng ở nhãn “Đang đồng bộ” mãi sau crash | Cờ SENDING tồn tại nhưng Worker cũ không còn. | Khôi phục abandoned in-flight, giữ op ID/payload, retry an toàn. |
| 401, 409, 422 đều retry vô hạn | Những lỗi này cần hành động hoặc dữ liệu mới. | Ghi issue bền vững và cung cấp hành động đăng nhập/merge/sửa. |
| Có conflict là vô hiệu hóa mọi thao tác gõ | Người dùng mất quyền soạn bản local. | Giữ draft local; chặn **ghi đè server không được phép**, không chặn soạn. |
| Chỉnh sửa mới tự xóa `syncIssue="CONFLICT"` | Không có hành động giải quyết conflict thực sự. | Chỉ xóa issue sau khi người dùng/chính sách đã giải quyết và cập nhật outbox. |
| API 202 Accepted được coi là ACK hoàn tất | Server mới nhận để xử lý, chưa hoàn tất. | Chỉ ACK theo hợp đồng trạng thái hoàn thành rõ ràng. |
| Gọi Retrofit trực tiếp trong Composable | Recomposition có thể kích hoạt lại side effect, khó kiểm soát vòng đời. | Composable phát callback; Repository/Worker chịu trách nhiệm I/O. |
| Chỉ hiện Snackbar “Mất mạng” | Mở lại app không còn biết note pending. | Sync status từ Room Flow/outbox, Snackbar chỉ là phản hồi bổ sung. |
| Lưu tạm trong ViewModel rồi báo “đã lưu thiết bị” | ViewModel có thể mất khi process death. | Chỉ dùng từ “đã lưu thiết bị” khi Room commit thành công. |
| `collect { ... }` trong Fragment không theo viewLifecycle | Cập nhật View đã hủy khi chuyển màn. | Dùng `viewLifecycleOwner.repeatOnLifecycle(STARTED)`; Compose dùng lifecycle-aware collection. |
| Thay thế database bằng destructive migration | Có thể xóa note/outbox chưa sync. | Viết migration bảo toàn dữ liệu; test nâng cấp trước release. |
| Ghi full note/token vào Logcat | Rò rỉ dữ liệu cá nhân. | Redact, log mã lỗi/revision/operation ID theo policy. |
| Test mạng bằng `Thread.sleep` rồi nhìn spinner | Thứ tự response không xác định, test dễ flake. | Dùng fake/deferred, assert trạng thái sau từng sự kiện. |

## 14. Bài thực hành: tiếp tục soạn khi op-1 đang gửi

**Bối cảnh:** Bạn đang xây ứng dụng sổ tay ngoại tuyến bằng Kotlin, Room, ViewModel, Jetpack Compose và WorkManager. Giao diện có hai ô `title`/`content` và nút **Lưu trên thiết bị**. Repository ghi note cùng pending operation trong một Room transaction. Worker gửi từng operation theo `queueId`, server hỗ trợ idempotency key và revision.

Bản ghi ban đầu của ghi chú `local-7`:

```text
localId = local-7
remoteId = null
title = "Bản A"
content = "Nội dung A"
localRevision = 1
acknowledgedRevision = 0
remoteRevision = null
syncIssue = null

Outbox:
  op-1, targetLocalRevision=1,
  titleSnapshot="Bản A", contentSnapshot="Nội dung A"
```

Người dùng tiếp tục làm việc theo kịch bản chính:

| Mốc giả định | Sự kiện |
| --- | --- |
| `t0` | Không có mạng, op-1 đang chờ. |
| `t1` | Có mạng, WorkManager bắt đầu gửi op-1. |
| `t2` | Khi op-1 còn đang gửi, người dùng đổi thành title “Bản B” và content “Nội dung B”, nhấn **Lưu trên thiết bị**. Room lưu `localRevision=2` và tạo op-2. |
| `t3` | Server trả ACK cho op-1 với `remoteId="server-7"`, `newServerRevision=11`. |
| `t4` | Worker gửi op-2, server trả ACK với `newServerRevision=12`. |

Trong bài, ACK chỉ có ý nghĩa **khi operation ID/payload và revision hợp lệ**. Giả định các bước t0–t4 thuộc **một kịch bản duy nhất**; những ca phụ như 401, timeout, conflict ở câu hỏi sau là **độc lập**, không cộng dồn nếu không nói rõ.

### Đề bài

1. Ở `t0`, người dùng có được mở ghi chú và sửa không? Nhãn trạng thái nào đúng, và vì sao không nên khóa TextField?
2. Ở `t1`, `sync.phase = SENDING`. Viết một dòng logic `enabled` cho ô nhập và một dòng logic `enabled` phù hợp cho nút **Lưu trên thiết bị**. Trạng thái đồng bộ có được dùng để khóa cả hai không?
3. Sau `t2`, điền giá trị `title`, `content`, `localRevision`, `acknowledgedRevision`, và liệt kê các operation đang chờ. Server đã có bản B chưa?
4. Khi ACK op-1 tới ở `t3`, cần cập nhật field nào trong `NoteEntity`? Field nào **phải giữ nguyên** để không mất bản B?
5. Sau `t3`, liệu UI có được hiện “Đã đồng bộ” không? Tính `pendingCount` và giải thích bất biến revision.
6. Sau `t4`, giả sử không có operation khác và không có lỗi đồng bộ, viết điều kiện để `SyncPhase.SYNCED` đúng.
7. Giả sử `t3` xảy ra timeout thay vì ACK, nhưng server thật sự đã xử lý op-1. Worker nên gửi lại payload/key nào? Nếu tạo key mới, nguy cơ gì?
8. Nếu server trả `409 Conflict` cho op-2, người dùng có được tiếp tục sửa nội dung local không? Có được tự bỏ revision condition và ghi đè server không?
9. Nếu Room không thể lưu B ở `t2` do lỗi database, UI có được báo “Đã lưu trên thiết bị” đối với B không? Cần bảo vệ bản nháp thế nào?
10. Nếu process chết **ngay sau khi Room commit op-2 nhưng trước khi WorkManager được enqueue**, app cần cơ chế nào để sau khi mở lại vẫn đồng bộ?
11. Viết một test thuần Kotlin chứng minh ACK op-1 **không đổi title B, content B và localRevision=2**.
12. Nêu ít nhất **tám test cases** gồm offline, retry sau timeout, 401, conflict, process death, UI gõ trong SENDING và việc ACK A về sau khi B đã lưu.
13. Cân nhắc một app tự lưu sau khi người dùng ngừng gõ 500 ms. Vì sao phải bảo đảm lưu/flush thay đổi cuối cùng khi người dùng rời màn? Vì sao không nên tạo một operation mới cho **mỗi ký tự** vô điều kiện?
14. Phân biệt ba dòng trạng thái: `Room commit thành công`, `WorkManager ENQUEUED`, `server ACK hợp lệ`. Sự kiện nào mới cho phép khẳng định bản local mới nhất đã đồng bộ?

### Tự đối chiếu

**1. Ở t0:** vẫn sửa và lưu được vì Room không cần mạng để ghi note. UI nói “Đã lưu trên thiết bị · Chờ đồng bộ”. Không cho network latency quyết định việc nhập.

**2. Trong khi đang gửi:** với `OutlinedTextField`, giữ `enabled = true` (hoặc bỏ thuộc tính enabled vì mặc định true); nút local save có thể dùng `enabled = !draft.savingLocal && draft.hasUnsavedLocalChanges`, **không dùng `sync.phase != SENDING`** để khóa toàn bộ thao tác.

**3. Sau t2:**

```text
notes:
  title = "Bản B"
  content = "Nội dung B"
  localRevision = 2
  acknowledgedRevision = 0

outbox:
  op-1 (A, revision 1) — SENDING
  op-2 (B, revision 2) — PENDING
```

Server chưa xác nhận B; bản mới đã được Room lưu, nhưng đó không phải ACK từ mạng.

**4. ACK op-1:** cập nhật `remoteId="server-7"`, `remoteRevision=11`, `acknowledgedRevision=1`, `lastSyncedAtMillis`. **Giữ nguyên** `title="Bản B"`, `content="Nội dung B"`, `localRevision=2`. Xóa **đúng op-1**, không xóa op-2. Nên đọc lại note và ghi metadata trong cùng transaction.

**5. Sau t3:** `pendingCount=1` (chỉ op-2). `acknowledgedRevision=1 < localRevision=2` nên trạng thái là `PENDING` (hoặc `SENDING` nếu op-2 đã bắt đầu). Không được nói đã đồng bộ B.

**6. Sau t4:** khi `acknowledgedRevision == localRevision == 2`, outbox của note rỗng và `syncIssue == null`, UI có thể hiện `SYNCED`. Sự kiện WorkManager finish chưa đủ nếu các điều kiện này chưa đúng.

**7. Timeout sau khi server đã nhận:** retry **cùng `operationId=op-1` và đúng payload A**. Server hỗ trợ idempotency sẽ trả lại kết quả cũ/đảm bảo không tạo trùng. Tạo key mới có thể khiến backend coi đó là một lệnh tạo khác, gây ghi chú trùng.

**8. Conflict:** vẫn có thể soạn bản local; giữ operation và dữ liệu chưa sync. Hiện hành động xem/giải quyết xung đột; không bỏ điều kiện revision rồi ghi đè phiên bản từ thiết bị khác mà không có quyết định.

**9. Lỗi Room:** bản B **chưa được lưu bền vững**, dù vẫn thấy trong TextField. Hiện thông báo “Chưa lưu trên thiết bị”, giữ bản nháp trong UI, cho thử lại; không chuyển nó thành `PENDING` nếu transaction chưa commit.

**10. Process death giữa commit/enqueue:** outbox bền vững vẫn còn, nên có cơ chế **quét pending khi khởi động/catch-up** rồi enqueue Worker lại. Room và WorkManager không có một transaction chung.

**11. Test ACK cũ:** dùng `NoteEntity.mergeAckMetadata(op-1, Ack("server-7", 11), ...)` với note hiện tại revision 2/title B; assert title B, content B, localRevision 2, acknowledgedRevision 1. Xem unit test ở mục 12.1. Thêm test tích hợp Room để xác nhận xóa op-1 **không xóa op-2**.

**12. Tập ca kiểm thử:** offline vẫn lưu được; gửi op-1 trong lúc lưu B; ACK op-1 đến muộn; server ACK B; timeout sau server xử lý; HTTP 503/429; HTTP 401 cần đăng nhập; HTTP 409 cần giải quyết; local save thất bại; process chết sau commit trước enqueue; process chết sau server ACK trước Room ACK; Compose vẫn nhận input khi `SENDING`. Test theo từng tầng, điều khiển network fake thay vì ngủ chờ.

**13. Autosave:** debounce làm giảm số transaction/operation khi người dùng gõ liên tục, nhưng nếu màn đóng trước khi debounce hết mà không flush, những ký tự cuối có thể chỉ tồn tại trong RAM. Nên có chiến lược flush/persist draft và kiểm thử rời màn. Tạo một operation mỗi ký tự làm outbox/phía server quá tải, dễ conflict và tốn pin; có thể coalesce **trước khi gửi**, nhưng không đổi payload operation đã in-flight.

**14. Ba sự kiện:** Room commit → “Đã lưu trên thiết bị”; WorkManager ENQUEUED → chỉ mới yêu cầu chạy; server ACK cho **local revision hiện tại**, được ghi lại trong Room và hết outbox/issue → mới được báo “Đã đồng bộ”.

## 15. Checklist triển khai và phát hành

Trước khi phát hành tính năng đồng bộ nền cho người dùng Google Play, kiểm tra:

- **Dữ liệu:** note + outbox được commit cùng transaction; không có code xóa pending khi vừa enqueue.
- **Thứ tự:** các operation cùng note có thứ tự ổn định, snapshot bất biến và operation ID bền vững qua retry.
- **Xác nhận:** một ACK cũ chỉ cập nhật metadata cần thiết, không ghi đè title/content/revision local mới.
- **Ngữ nghĩa:** local save, sync pending, sending, retry, action-required và synced được biểu diễn riêng; khi local save lỗi phải có cảnh báo khác.
- **UX:** TextField vẫn nhập được trong SENDING/RETRY_WAIT/CONFLICT; không dùng overlay spinner khóa toàn màn.
- **Mạng:** thử mất Wi-Fi, có mạng nhưng backend lỗi, timeout trước/sau khi server xử lý và thay đổi trạng thái đăng nhập.
- **Recovery:** xử lý process death trước enqueue, giữa request, sau server ACK; khôi phục in-flight cũ và outbox.
- **Bảo mật:** không log nội dung ghi chú, token hoặc payload; kiểm tra quyền sở hữu dữ liệu ở server.
- **Migration:** nếu thêm bảng outbox/cột revision vào app có sẵn, dùng Room migration bảo toàn ghi chú và dữ liệu pending; không destructive fallback.
- **Kiểm thử:** unit test merge ACK; Room integration test; Worker constraints/retry; Compose UI test; thử màn hình nhỏ/TalkBack/font scale lớn.
- **Quan sát lỗi:** ghi mã trạng thái hợp lệ, request/operation ID có redaction; đo số note còn pending và tỷ lệ lỗi để biết đồng bộ có bị kẹt hay không.
- **Rollback:** khi dừng rollout hoặc phát hành bản sửa, giữ dữ liệu Room/outbox; đừng kỳ vọng cài bản APK cũ tự phục hồi schema đã nâng.

## Ghi nhớ

**Đồng bộ không được là điều kiện để người dùng tiếp tục soạn.** Tầng UI lưu bản nháp tức thời; Room lưu bền vững và tạo outbox bằng một transaction; WorkManager đồng bộ khi điều kiện cho phép. Hãy thể hiện riêng **“chưa lưu trên thiết bị”**, **“đã lưu trên thiết bị nhưng chưa đồng bộ”** và **“đã đồng bộ”**, vì ba câu đó có ý nghĩa khác nhau với người dùng.

Mỗi operation phải có ID/payload ổn định, revision riêng và được ACK có điều kiện. Khi ACK op-1 đến sau khi người dùng đã lưu op-2, **không ghi đè nội dung mới**, **không xóa op-2** và **không báo SYNCED**. Lỗi có thể retry thì dùng backoff/idempotency; xung đột, lỗi xác thực và dữ liệu không hợp lệ cần đường giải quyết rõ, nhưng vẫn giữ bản local cho người dùng tiếp tục làm việc.

### Tài liệu tham khảo chính thức

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): chiến lược local-first, read/write offline, data source và sync.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): repository, nguồn sự thật và ranh giới lưu trữ.
- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): DAO, transaction, Flow và schema.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ bền vững, constraints, enqueue và retry.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): backoff, unique work và chính sách enqueue.
- [Android Developers — UI state production](https://developer.android.com/topic/architecture/ui-layer): ViewModel, state holder và unidirectional data flow.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): state holder, Flow và thu thập theo vòng đời.
- [Android Developers — Lifecycle-aware Compose state](https://developer.android.com/develop/ui/compose/state): `collectAsStateWithLifecycle` và trạng thái Compose.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): `CancellationException`, coroutine cancellation và retry.
- [Android Developers — Test your app's architecture components](https://developer.android.com/topic/libraries/architecture/workmanager/how-to/testing): WorkManager test utilities, Worker và trạng thái công việc.
- [Android Developers — Testing Jetpack Compose](https://developer.android.com/develop/ui/compose/testing): test nhập liệu, semantics và trạng thái UI.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): status 200/201/202, 4xx/5xx và ngữ nghĩa request.
