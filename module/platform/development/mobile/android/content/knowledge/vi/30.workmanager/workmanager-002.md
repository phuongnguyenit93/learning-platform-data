# Viết CoroutineWorker đọc lệnh chờ từ nguồn bền vững

Khi người dùng tạo hoặc sửa ghi chú trong lúc offline, ứng dụng Android cần **lưu thay đổi ngay trên thiết bị** và gửi lên server sau khi có mạng. Nếu chỉ giữ lệnh trong một `MutableList` của ViewModel hoặc một `Channel` trong RAM, hệ điều hành có thể kết thúc process trước khi đồng bộ; các thao tác chưa gửi sẽ biến mất. **WorkManager** giúp thực thi công việc nền bền vững, nhưng WorkManager **không tự lưu hàng đợi nghiệp vụ** và không tự hiểu cần gửi lệnh nào trước lệnh nào.

Bài **“Viết CoroutineWorker đọc lệnh chờ từ nguồn bền vững”** thuộc chương **WorkManager** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta thiết kế ứng dụng ghi chú với **Kotlin**, **Jetpack Compose**, **ViewModel/StateFlow**, **Room** và **WorkManager**. Room giữ ghi chú và **outbox** gồm các mutation đã được người dùng xác nhận; `CoroutineWorker` thức dậy, truy vấn các mutation đủ điều kiện, claim một lệnh, gọi API, rồi **ghi lại ACK hoặc lỗi vào Room**. Nếu Worker bị dừng, dữ liệu chưa ACK vẫn nằm trên đĩa.

> **Bất biến:** Một thao tác đã được chấp nhận cục bộ phải được lưu cùng mutation trong **Room transaction** trước khi đề nghị chạy Worker. `CoroutineWorker` chỉ là người **tiêu thụ** hàng đợi bền vững, không phải chủ sở hữu duy nhất của dữ liệu. Chỉ coi mutation đã đồng bộ khi có xác nhận nghiệp vụ hợp lệ từ server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu khác biệt giữa một coroutine sống theo màn hình, một WorkRequest bền vững và một **outbox bền vững** trong Room.
2. Chọn `CoroutineWorker` cho công việc đồng bộ dựa trên API `suspend` và tránh chặn luồng bằng `Thread.sleep`.
3. Thiết kế bảng ghi chú, bảng con trỏ đồng bộ và bảng lệnh chờ có `accountId`, `noteId`, `sequence`, `mutationId`, payload và state.
4. Ghi local note + outbox + sequence trong một `RoomDatabase.withTransaction`.
5. Đọc **lệnh đủ điều kiện**, không quét mọi bản ghi hay lấy dữ liệu từ UI đang mở.
6. Dùng claim và lease để giảm rủi ro hai Worker cùng gửi một mutation.
7. Phân biệt `PENDING`, `IN_FLIGHT`, `NEEDS_AUTH`, `CONFLICT`, `UNCERTAIN` và trạng thái đã ACK.
8. Giữ thứ tự `CREATE → UPDATE → DELETE` trên **cùng ghi chú**, nhưng không chặn ghi chú độc lập.
9. Gửi lại đúng `mutationId` và snapshot payload khi server hỗ trợ cơ chế idempotency.
10. Xử lý timeout, lỗi HTTP, cancellation, process death và ACK đến muộn.
11. Sử dụng `Constraints`, `enqueueUniqueWork` và backoff của WorkManager đúng phạm vi.
12. Hiểu khác nhau giữa `Result.success()`, `Result.retry()`, `Result.failure()` và kết quả đồng bộ của **từng mutation**.
13. Giữ một lần đánh thức sau khi đã defer lệnh vì `Retry-After` hoặc offline.
14. Đưa trạng thái Room lên `ViewModel/StateFlow` để Compose hiển thị “đã lưu cục bộ”, “đang gửi” và “đã đồng bộ” chính xác.
15. Thiết kế test Room in-memory, fake API, worker testing và bài thực hành với tình huống bị ngắt giữa chừng.

## 2. Tình huống: ba lệnh được tạo trước khi có mạng

Giả sử tài khoản **A** đang dùng ứng dụng ghi chú. Người dùng lần lượt:

1. Tạo ghi chú `N01` với tiêu đề “Kotlin”.
2. Sửa tiêu đề `N01` thành “Compose”.
3. Đánh dấu xóa `N01`.

Tất cả diễn ra **offline**. Tầng repository chấp nhận từng thao tác cục bộ và ghi ba lệnh:

| Account | Note | Seq | Mutation | Loại | Payload snapshot | Trạng thái |
| --- | --- | ---: | --- | --- | --- | --- |
| A | N01 | 1 | `m-101` | CREATE | “Kotlin” | PENDING |
| A | N01 | 2 | `m-102` | UPDATE | “Compose” | PENDING |
| A | N01 | 3 | `m-103` | DELETE | ID N01 | PENDING |

Tài khoản A còn có `N02` với lệnh `m-201` độc lập. Tài khoản **B** cũng có `N01` nhưng phải nằm trong hàng đợi riêng: khóa của một note là **`(accountId, noteId)`**, không phải mỗi `noteId`.

Hành vi mong muốn:

- Mở màn hình khi offline: người dùng thấy kết quả local và trạng thái **“Chờ đồng bộ”**.
- WorkManager chạy khi điều kiện cho phép.
- Worker đọc **`m-101`** trước; sau ACK mới được gửi **`m-102`** và **`m-103`**.
- `m-201` của N02 có thể được xử lý dù N01 đang chờ retry, vì hai note không phụ thuộc nhau.
- Nếu Android dừng process, outbox vẫn tồn tại.
- Nếu server đã nhận m-102 nhưng client timeout, không tạo một mutation ID mới hoặc cho m-103 vượt lệnh chưa xác minh.
- Khi người dùng chuyển sang B, Worker của A không được dùng token B để gửi A:N01.

### 2.1. Phân biệt “đã lưu”, “đã enqueue” và “đã đồng bộ”

```text
Người dùng nhấn Lưu
    |
    v
Room transaction:
  - cập nhật ghi chú local
  - cấp sequence
  - INSERT mutation vào outbox
    |
    v
"Đã lưu trên thiết bị, chờ đồng bộ"
    |
    v
WorkManager enqueue / chạy khi đủ điều kiện
    |
    v
CoroutineWorker:
  - claim mutation từ Room
  - gửi API
  - kiểm tra ACK
  - commit trạng thái ACK vào Room
    |
    v
"Đã đồng bộ" (nếu không còn thay đổi mới hơn)
```

**`enqueue` thành công không nghĩa server đã đồng bộ.** Ngay cả `Result.success()` của Worker cũng chỉ mô tả **WorkRequest**; trạng thái note phải dựa trên bảng Room và ACK phù hợp.

## 3. Kiến trúc: WorkManager là bộ thực thi, Room là nguồn sự thật

```mermaid
flowchart TD
    UI[Compose: người dùng tạo/sửa/xóa] --> VM[ViewModel]
    VM --> REP[NotesRepository]
    REP --> TX[Room transaction]
    TX --> NOTE[(local_notes)]
    TX --> HEAD[(note_queue_heads)]
    TX --> QUEUE[(sync_outbox)]
    REP --> SCHED[SyncScheduler]
    SCHED --> WM[WorkManager]
    WM --> WORKER[CoroutineWorker]
    WORKER --> CLAIM[Room: claim mutation đủ điều kiện]
    CLAIM --> GATEWAY[API qua Retrofit/HTTP]
    GATEWAY --> DECIDE{Kết quả}
    DECIDE -- ACK --> ACKTX[Room transaction: xác nhận mutation]
    DECIDE -- Retryable --> DEFER[Room: lưu thời điểm thử lại]
    DECIDE -- Auth/conflict/uncertain --> BLOCK[Room: giữ lỗi cần xử lý]
    ACKTX --> QUEUE
    DEFER --> QUEUE
    BLOCK --> QUEUE
    NOTE --> FLOW[Room Flow → ViewModel/StateFlow]
    QUEUE --> FLOW
    FLOW --> UI
```

Một thiết kế tách lớp rõ:

| Tầng | Nhiệm vụ chính | Không nên làm |
| --- | --- | --- |
| Compose | Hiển thị trạng thái; gửi sự kiện | Gọi DAO/HTTP trực tiếp trong composition |
| ViewModel | Nhận ý định, quan sát Flow từ Repository | Giữ outbox duy nhất trong RAM |
| Repository | Transaction local, enqueue mutation và expose trạng thái | Chỉ cập nhật UI state mà không lưu Room |
| Room | Lưu notes, sequence, mutation, lease và ACK | Gọi HTTP trong transaction |
| SyncScheduler | Yêu cầu WorkManager chạy/đánh thức khi cần | Coi enqueue là đã đồng bộ |
| CoroutineWorker | Đọc mutation có sẵn, thực thi và ghi kết quả | Tin rằng `InputData` chứa cả queue |
| API/server | Thực thi nghiệp vụ, authorization, idempotency/revision | Suy quyền từ accountId do client tự điền |

### 3.1. Vì sao không đặt queue trong WorkManager InputData?

`Data` của WorkManager là **bộ key-value nhỏ dùng truyền tham số công việc**, có giới hạn kích thước. Nó không phù hợp để mang toàn bộ danh sách mutation, body ghi chú hoặc file đính kèm.

Một WorkRequest chỉ cần thông tin định tuyến tối thiểu, ví dụ `accountId` của job đã được xác thực:

```kotlin
val input = workDataOf(
    "accountId" to accountId
)
```

Khi Worker chạy, nó hỏi **Room hiện tại** để lấy các lệnh **chưa ACK và đã đến hạn**. Nếu trong lúc chờ hệ thống chạy có lệnh mới, Worker nhìn thấy trạng thái bền vững mới thay vì snapshot cũ trong InputData.

**Lưu ý:** `accountId` trong InputData không tự cấp quyền truy cập server; Worker vẫn phải lấy credential hợp lệ đúng account từ tầng xác thực.

## 4. Lựa chọn CoroutineWorker thay vì launch từ ViewModel

Một cách làm dễ nhưng sai:

```kotlin
// PHẢN VÍ DỤ: đồng bộ chỉ sống trong ViewModel.
class BadNotesViewModel(
    private val api: NotesApi
) : ViewModel() {

    fun save(note: Note) {
        viewModelScope.launch {
            api.saveNote(note)
        }
    }
}
```

Nếu user đóng màn, app bị kill hoặc mất mạng giữa request:

- Không có bằng chứng chắc note đã được lưu trên thiết bị.
- Không có outbox để gửi tiếp sau restart.
- Kết quả timeout có thể bất định.
- Một lần mở app sau đó không biết phải gửi lại cái gì.

**Cách đúng:** ViewModel gọi Repository để ghi Room trước. Repository mới yêu cầu `SyncScheduler` đánh thức Worker. Worker được WorkManager lên lịch, có thể tiếp tục khi UI không còn.

### 4.1. Không phải công việc nền nào cũng cần WorkManager

| Trường hợp | Công cụ thường phù hợp |
| --- | --- |
| Tải dữ liệu chỉ để vẽ màn hình đang mở | Coroutine trong ViewModel/repository, theo lifecycle |
| Một thao tác bắt buộc lưu bền và có thể tiếp tục sau khi UI đóng | Room outbox + WorkManager |
| Tác vụ định kỳ có thể bị trì hoãn | WorkManager periodic work nếu phù hợp |
| Tương tác thời gian thực/truyền liên tục khi người dùng đang chủ động | Chọn API lifecycle/foreground service phù hợp với chính sách Android; không mặc định WorkManager |
| Công việc phải chạy đúng một thời điểm cứng | WorkManager **không bảo đảm chạy chính xác thời điểm**; xem yêu cầu và cơ chế hệ thống chuyên biệt |

### 4.2. CoroutineWorker khác với một coroutine thông thường

`CoroutineWorker.doWork()` là **suspend**. Bạn có thể gọi DAO và Retrofit `suspend`, dùng `coroutineScope` và xử lý cancellation. WorkManager sở hữu lifecycle công việc và có thể dừng Worker khi constraints không còn đáp ứng, hệ thống cần tài nguyên hoặc công việc bị cancel.

**Không tự khởi chạy một `GlobalScope.launch` trong `doWork()` rồi trả `Result.success()` ngay**: công việc HTTP có thể vẫn chạy ngoài sự quản lý của WorkManager, còn WorkRequest đã được đánh dấu xong.

## 5. Thiết kế hợp đồng mutation trước khi viết Worker

### 5.1. Một mutation là một thao tác logic bền vững

```text
accountId           = "A"
noteId              = "N01"
sequence            = 2
mutationId          = "m-102"
kind                = "UPDATE"
payloadJson         = {"title":"Compose"}
state               = "PENDING"
attemptCount        = 0
notBeforeMillis     = 0
leaseId             = null
leaseUntilMillis    = 0
```

Những trường quan trọng:

- **`accountId + noteId`:** khóa lane theo note.
- **`sequence`:** thứ tự thao tác của **cùng note**, tăng liên tục khi enqueue.
- **`mutationId`:** định danh thao tác logic, **giữ nguyên khi retry**; có thể dùng làm idempotency key **nếu server hỗ trợ**.
- **`kind`:** phân biệt CREATE, UPDATE, DELETE.
- **`payloadJson`:** snapshot bất biến của dữ liệu được gửi; không thay bằng state mới khi retry.
- **`state`:** pending, đang gửi, chờ đăng nhập, conflict, kết quả chưa rõ...
- **`notBeforeMillis`:** thời điểm sớm nhất lệnh được phép gửi lại.
- **`leaseId`:** quyền sở hữu của Worker đang xử lý mutation; dùng để kiểm tra ACK cũ.
- **`attemptCount`:** số lần lệnh đã được claim/gửi, bền vững qua những lần Worker chạy khác nhau.

**Hai điều kiện độc lập:** Lệnh có thể retry do lỗi tạm thời **và** phải được phát lại an toàn. Timeout của POST/UPDATE không chứng minh server chưa thực thi.

### 5.2. ACK đúng nghĩa là gì?

Trong bài này, `ACK` nghĩa server đã **xác nhận nghiệp vụ** cho đúng mutation theo hợp đồng API, cùng identity/version nếu cần. Một response `202 Accepted` chỉ cho biết hệ thống có thể đã **nhận yêu cầu để xử lý**, chưa chắc đã commit; client có thể cần truy vấn kết quả mutation trước khi coi ACK.

### 5.3. Thứ tự một note và tính độc lập của note khác

```text
(A,N01): CREATE m-101 → ACK → UPDATE m-102 → ACK → DELETE m-103
(A,N02): UPDATE m-201 → ACK
(B,N01): UPDATE m-301 → ACK    (credential B)
```

Với mỗi lane, không gửi seq `n+1` khi seq `n` chưa ACK. Nhưng khi A:N01 bị defer, có thể tiếp tục A:N02. Nếu có nghiệp vụ **phụ thuộc chéo** như CREATE notebook rồi CREATE note, cần thêm dependency graph; per-note FIFO chưa bao phủ ràng buộc đó.

## 6. Room Entity cho dữ liệu local và outbox

Ví dụ dùng Room với schema **được tạo mới**. Một sản phẩm đã phát hành phải viết migration, không tự đổi version hay xóa dữ liệu offline đang pending.

### 6.1. Bảng ghi chú local

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "local_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class LocalNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val dirty: Boolean,
    val deletedLocally: Boolean
)
```

Với DELETE offline, `deletedLocally = true` giúp UI ẩn ghi chú **nhưng vẫn giữ thông tin cần đồng bộ**. Không xóa mất cả note và lệnh khi chưa gửi DELETE.

### 6.2. Bảng head cho sequence và ACK

```kotlin
@Entity(
    tableName = "note_queue_heads",
    primaryKeys = ["accountId", "noteId"]
)
data class QueueHeadEntity(
    val accountId: String,
    val noteId: String,
    val lastAllocatedSequence: Long,
    val lastAckedSequence: Long,
    val remoteId: String?,
    val serverRevision: Long?
)
```

Ví dụ:

```text
A:N01:
  lastAllocatedSequence = 3
  lastAckedSequence     = 1

Lệnh eligible tiếp theo: seq = 2
Không được gửi seq = 3 trước ACK của seq = 2.
```

### 6.3. Bảng outbox có mutation bất biến

```kotlin
import androidx.room.Index

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "noteId", "sequence"],
    indices = [
        Index(value = ["mutationId"], unique = true),
        Index(
            value = [
                "accountId",
                "state",
                "notBeforeMillis"
            ]
        )
    ]
)
data class OutboxEntity(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val kind: String,
    val payloadJson: String,
    val localRevision: Long,
    val createdAtMillis: Long,
    val state: String = "PENDING",
    val attemptCount: Int = 0,
    val notBeforeMillis: Long = 0L,
    val leaseId: String? = null,
    val leaseUntilMillis: Long = 0L
)
```

Một mutation đã vào hàng đợi **không được đổi payload** sau khi đã gửi hoặc có thể đã tới server. Nếu user sửa tiếp, tạo mutation mới với sequence, mutation ID và payload snapshot mới.

**Sử dụng chuỗi state trong bài để dễ đọc SQL.** Trong ứng dụng thật, cân nhắc enum + TypeConverter/điều kiện kiểm tra, dữ liệu nhạy cảm, giới hạn payload, mã hóa storage theo threat model và chính sách retention.

### 6.4. RoomDatabase

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        LocalNoteEntity::class,
        QueueHeadEntity::class,
        OutboxEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun localNoteDao(): LocalNoteDao
    abstract fun queueHeadDao(): QueueHeadDao
    abstract fun outboxDao(): OutboxDao
}
```

`version = 1` chỉ để trình bày schema mới. Không sử dụng `fallbackToDestructiveMigration()` cho dữ liệu ghi chú/outbox quan trọng chỉ để tránh viết migration khi phát hành phiên bản mới.

## 7. DAO: query phải phục vụ một luồng xử lý đúng

### 7.1. DAO ghi chú

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface LocalNoteDao {
    @Query(
        "SELECT * FROM local_notes " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): LocalNoteEntity?

    @Upsert
    suspend fun upsert(note: LocalNoteEntity)

    @Query(
        "UPDATE local_notes SET dirty = 0 " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun markClean(
        accountId: String,
        noteId: String
    ): Int

    @Query(
        "SELECT * FROM local_notes " +
        "WHERE accountId = :accountId " +
        "AND deletedLocally = 0"
    )
    fun observeVisible(
        accountId: String
    ): Flow<List<LocalNoteEntity>>
}
```

`markClean` chỉ được gọi **trong transaction ACK** sau khi kiểm tra không còn mutation mới hơn đang chờ; không được dùng nó khi đơn giản thấy HTTP trả `200` cho một mutation cũ.

### 7.2. DAO head

```kotlin
@Dao
interface QueueHeadDao {
    @Query(
        "SELECT * FROM note_queue_heads " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): QueueHeadEntity?

    @Upsert
    suspend fun upsert(head: QueueHeadEntity)
}
```

### 7.3. DAO outbox — insert và xem từng lệnh

```kotlin
import androidx.room.Insert

@Dao
interface OutboxDao {
    @Insert
    suspend fun insert(mutation: OutboxEntity)

    @Query(
        "SELECT * FROM sync_outbox " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND sequence = :sequence LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String,
        sequence: Long
    ): OutboxEntity?

    @Query(
        "SELECT * FROM sync_outbox " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "ORDER BY sequence ASC"
    )
    suspend fun listForNote(
        accountId: String,
        noteId: String
    ): List<OutboxEntity>

    @Query(
        "DELETE FROM sync_outbox " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND sequence = :sequence"
    )
    suspend fun deleteExact(
        accountId: String,
        noteId: String,
        sequence: Long
    ): Int
}
```

Các đoạn mã DAO là các thành phần để **ghép vào một interface `OutboxDao` trong dự án**, không khai báo nhiều interface trùng tên. Trong phần tiếp theo ta sẽ thêm query chọn lệnh và claim.

## 8. Ghi thay đổi và enqueue mutation trong một transaction

**Thứ tự phải là “persist trước, schedule sau”.** Nếu schedule Worker rồi mới ghi mutation, Worker có thể chạy sớm hơn và thấy queue rỗng; sau đó không có lần đánh thức khác.

### 8.1. Không tính sequence ngoài transaction

Phản ví dụ:

```kotlin
// SAI: hai coroutine có thể cùng đọc head=4
// rồi đều tính seq=5.
val head = headDao.find("A", "N01")
val next = (head?.lastAllocatedSequence ?: 0L) + 1L
outboxDao.insert(mutation.copy(sequence = next))
```

SQL primary key có thể phát hiện trùng seq, nhưng **không tự bảo đảm lệnh thứ hai được lưu**. Đọc-sửa-ghi phải nằm trong transaction của một Room database.

### 8.2. Repository cập nhật ghi chú và enqueue

Ví dụ cập nhật một ghi chú đã tồn tại:

```kotlin
import androidx.room.withTransaction
import java.util.UUID

interface ActiveAccount {
    suspend fun requireAccountId(): String
}

interface MutationEncoder {
    fun encodeUpdate(
        title: String,
        body: String
    ): String
}

interface SyncScheduler {
    fun requestSync(accountId: String)
}

class NotesRepository(
    private val database: NotesDatabase,
    private val session: ActiveAccount,
    private val encoder: MutationEncoder,
    private val scheduler: SyncScheduler,
    private val clockMillis: () -> Long =
        { System.currentTimeMillis() },
    private val newMutationId: () -> String =
        { UUID.randomUUID().toString() }
) {
    suspend fun updateNote(
        noteId: String,
        title: String,
        body: String
    ): String {
        require(noteId.isNotBlank())

        val accountId = session.requireAccountId()
        val payload = encoder.encodeUpdate(title, body)
        val mutationId = newMutationId()
        val now = clockMillis()

        database.withTransaction {
            val note = database.localNoteDao()
                .find(accountId, noteId)
                ?: error("Không tìm thấy ghi chú local")

            check(!note.deletedLocally)

            val previous = database.queueHeadDao()
                .find(accountId, noteId)
                ?: QueueHeadEntity(
                    accountId = accountId,
                    noteId = noteId,
                    lastAllocatedSequence = 0L,
                    lastAckedSequence = 0L,
                    remoteId = null,
                    serverRevision = null
                )

            check(
                previous.lastAllocatedSequence < Long.MAX_VALUE
            )
            check(note.localRevision < Long.MAX_VALUE)

            val nextSequence =
                previous.lastAllocatedSequence + 1L

            val newRevision = note.localRevision + 1L

            database.localNoteDao().upsert(
                note.copy(
                    title = title,
                    body = body,
                    localRevision = newRevision,
                    dirty = true
                )
            )

            database.queueHeadDao().upsert(
                previous.copy(
                    lastAllocatedSequence = nextSequence
                )
            )

            database.outboxDao().insert(
                OutboxEntity(
                    accountId = accountId,
                    noteId = noteId,
                    sequence = nextSequence,
                    mutationId = mutationId,
                    kind = "UPDATE",
                    payloadJson = payload,
                    localRevision = newRevision,
                    createdAtMillis = now
                )
            )
        }

        // Sau COMMIT, yêu cầu WorkManager đánh thức.
        scheduler.requestSync(accountId)
        return mutationId
    }
}
```

**Điều gì được bảo vệ?** Nếu insert outbox thất bại, transaction rollback cả note và sequence, tránh mất lệnh. Khi hai cuộc gọi `updateNote` chạy đồng thời, Room serializes transaction; sequence được cấp không trùng nhau. Tuy nhiên, thứ tự commit có thể khác thứ tự click của hai coroutine được tạo độc lập: nếu muốn bảo đảm **thứ tự ý định UI**, ViewModel phải điều phối event trước khi enqueue.

### 8.3. Nếu schedule không thành công thì sao?

Trường hợp Room đã commit nhưng `enqueueUniqueWork`/`enqueue` thất bại do vấn đề scheduling hoặc app bị kill giữa commit và schedule:

- Mutation **không mất**, vì outbox đã ghi.
- Sản phẩm phải có **đường kích hoạt bổ sung**: quét pending khi app khởi động/đăng nhập, một reconciliation worker phù hợp hoặc scheduler khôi phục khác.
- Không được tuyên bố “đã đồng bộ” hoặc xóa mutation chỉ vì enqueue lỗi.
- Trong mã production, cân nhắc trả về kết quả “đã lưu local, chưa schedule được” cho tầng điều phối, và theo dõi lỗi mà không làm người dùng tưởng dữ liệu local bị mất.

**Mục tiêu tính bền vững gồm hai phần**: lưu mutation trong Room **và** bảo đảm có cơ chế đánh thức phù hợp trong tương lai. WorkManager không tự theo dõi mọi row vừa được thêm vào Room.

### 8.4. CREATE và DELETE dùng mẫu tương tự

- **CREATE:** tạo note local, head và mutation `CREATE` trong một transaction. Nếu server cấp remote ID, các UPDATE sau phải đợi ACK CREATE để biết mapping.
- **DELETE:** đánh dấu `deletedLocally = true` và thêm mutation `DELETE` trong một transaction; **không** xóa tombstone/outbox trước ACK.
- **UPDATE:** giữ payload snapshot đã lưu, không tự lấy body mới hơn từ Room khi retry một mutation cũ.

## 9. Chọn đúng lệnh có thể gửi: theo ACK liên tục

Một Worker không nên chỉ làm:

```kotlin
val pending = outboxDao.allPending()
pending.forEach { api.send(it) }
```

Cách này có thể gửi UPDATE/DELETE trước CREATE, gửi cả các row chưa đến hạn retry, hoặc trộn mutation giữa tài khoản A và B.

### 9.1. Query chọn một candidate đủ điều kiện

Thêm vào `OutboxDao`:

```kotlin
@Query(
    """
    SELECT m.*
    FROM sync_outbox AS m
    INNER JOIN note_queue_heads AS h
      ON h.accountId = m.accountId
     AND h.noteId = m.noteId
    WHERE m.accountId = :accountId
      AND m.sequence = h.lastAckedSequence + 1
      AND m.state = 'PENDING'
      AND m.notBeforeMillis <= :nowMillis
    ORDER BY m.createdAtMillis ASC,
             m.noteId ASC
    LIMIT 1
    """
)
suspend fun findNextEligible(
    accountId: String,
    nowMillis: Long
): OutboxEntity?
```

Hai điều kiện quan trọng nhất:

\[
\text{mutation.sequence} =
\text{head.lastAckedSequence} + 1
\]

và:

\[
\text{mutation.notBeforeMillis} \le \text{nowMillis}
\]

Ví dụ N01 có seq 1 ACK, seq 2 PENDING và seq 3 PENDING: **chỉ seq 2 được chọn**. Nếu N01 seq 2 bị trì hoãn vì rate limit, một mutation ready của N02 vẫn có thể được chọn.

### 9.2. Queue rỗng khác với không có lệnh đủ điều kiện

Một lần `findNextEligible(...) == null` có thể có nhiều nghĩa:

- Thật sự **không còn mutation**.
- Còn mutation PENDING nhưng `notBeforeMillis` nằm trong tương lai.
- Có mutation `IN_FLIGHT` từ lần chạy trước chưa phục hồi.
- Có lệnh `NEEDS_AUTH`, `CONFLICT` hoặc `UNCERTAIN`.
- Có lệnh bị chặn bởi mutation trước cùng note.

Do đó **không xóa toàn bộ queue** hoặc mặc nhiên báo “đã sync” khi không tìm thấy candidate. `SyncScheduler` cần xem trạng thái pending và thời điểm eligible tiếp theo để bảo đảm không bỏ quên việc.

## 10. Claim nguyên tử để tránh hai Worker gửi cùng một row

`findNextEligible` chỉ là `SELECT`. Hai Worker có thể cùng thấy m-102 PENDING. Ta cần **conditional UPDATE** xác nhận chỉ một Worker chuyển row thành `IN_FLIGHT`.

### 10.1. Query claim

Thêm vào `OutboxDao`:

```kotlin
@Query(
    """
    UPDATE sync_outbox
    SET state = 'IN_FLIGHT',
        leaseId = :leaseId,
        leaseUntilMillis = :leaseUntilMillis,
        attemptCount = attemptCount + 1
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND sequence = :sequence
      AND state = 'PENDING'
      AND notBeforeMillis <= :nowMillis
    """
)
suspend fun tryClaim(
    accountId: String,
    noteId: String,
    sequence: Long,
    leaseId: String,
    leaseUntilMillis: Long,
    nowMillis: Long
): Int
```

**`1`** row bị đổi nghĩa đã claim thành công; **`0`** nghĩa candidate không còn phù hợp, phải đọc lại/để lần sau, **không gửi HTTP**.

### 10.2. Đọc và claim trong một Room transaction

```kotlin
data class ClaimedMutation(
    val mutation: OutboxEntity,
    val leaseId: String
)

suspend fun claimNext(
    database: NotesDatabase,
    accountId: String,
    nowMillis: Long,
    newLeaseId: () -> String =
        { UUID.randomUUID().toString() }
): ClaimedMutation? =
    database.withTransaction {
        val dao = database.outboxDao()
        val selected = dao.findNextEligible(
            accountId, nowMillis
        ) ?: return@withTransaction null

        val lease = newLeaseId()
        val changed = dao.tryClaim(
            accountId = selected.accountId,
            noteId = selected.noteId,
            sequence = selected.sequence,
            leaseId = lease,
            leaseUntilMillis = nowMillis + 60_000L,
            nowMillis = nowMillis
        )

        if (changed == 1) {
            ClaimedMutation(
                mutation = selected,
                leaseId = lease
            )
        } else {
            null
        }
    }
```

**`60_000L` là lease minh họa**, không phải thời hạn mặc định bắt buộc. Trong production, tránh overflow khi cộng timestamp, xét thời gian request, thiết bị đổi giờ, cơ chế gia hạn lease và khả năng server vẫn xử lý sau khi lease local hết hạn.

Không gọi network bên trong `withTransaction`. Luồng đúng là:

```text
Room claim transaction → COMMIT
          ↓
API request (ngoài transaction)
          ↓
Room ACK/defer/block transaction → COMMIT
```

### 10.3. Claim không bảo đảm exactly-once phía server

Lease giúp phân biệt Worker đang xử lý một row **trong Room**. Nếu server đã commit nhưng response bị mất, một Worker sau có thể gửi lại mutation. Muốn tránh side effect trùng, phải có **idempotency contract** hoặc **đối soát kết quả theo mutation ID** ở phía server.

## 11. Kết quả API cần được phân loại thành kết quả nghiệp vụ

Đừng để toàn bộ lỗi API thành một Boolean `success=false` rồi trả `Result.retry()` cho mọi thứ. Định nghĩa kết quả có nghĩa:

```kotlin
sealed interface DeliveryOutcome {
    data class Ack(
        val mutationId: String,
        val remoteId: String?,
        val serverRevision: Long?
    ) : DeliveryOutcome

    data class Transient(
        val retryAfterMillis: Long? = null
    ) : DeliveryOutcome

    data object NeedsAuth : DeliveryOutcome
    data object Forbidden : DeliveryOutcome
    data object Conflict : DeliveryOutcome
    data object UnknownOutcome : DeliveryOutcome
}

interface MutationGateway {
    suspend fun deliver(
        mutation: OutboxEntity,
        remoteId: String?,
        expectedRevision: Long?
    ): DeliveryOutcome
}
```

`MutationGateway` là adapter network chịu trách nhiệm chọn endpoint CREATE/UPDATE/DELETE, giải mã response, kiểm tra account và chuyển lỗi đúng loại. Nó cần:

- Gửi **`mutation.mutationId` và `mutation.payloadJson` bất biến** theo hợp đồng server.
- Dùng đúng credential `mutation.accountId`.
- Nếu UPDATE/DELETE cần `remoteId` hoặc `serverRevision`, lấy từ queue head đã ACK trước đó.
- Phân biệt 401/403/409/412/429/5xx và timeout không rõ kết quả.
- Không tự tạo mutation ID mới cho mỗi HTTP attempt.
- Không đánh đồng mọi `IOException` với request “chưa tới server”.
- Không bắt/nuốt `CancellationException`.
- Không coi `202 Accepted` là ACK cuối nếu contract cần xử lý tiếp.

**Hợp đồng giữa Gateway và Engine:** `DeliveryOutcome.Transient` chỉ được trả về khi **chính mutation hiện tại có thể phát lại an toàn** theo API server và thời hạn idempotency; khi request ghi gặp lỗi mà chưa biết server đã commit và không có bảo vệ replay, phải trả `UnknownOutcome`, không phải `Transient`. Nhờ đó nhánh `recordDeferred` trong engine mới không vô tình thử lại một thao tác ghi không an toàn.

### 11.1. Retryability và replay safety là hai trục khác nhau

| Kết quả | Có thể tạm thời? | Có tự gửi lại ngay không? |
| --- | --- | --- |
| Offline/connect error | Có thể | Chỉ nếu việc phát lại an toàn và còn ngân sách |
| Timeout sau khi gửi body | Có thể | **Kết quả bất định**; cần idempotency hoặc đối soát |
| HTTP `503` | Có thể | Retry có kiểm soát khi replay an toàn |
| HTTP `429` | Có thể | Tuân `Retry-After`, không retry sớm |
| HTTP `401` | Cần auth | Xử lý credential, không retry mù |
| HTTP `403` | Thiếu quyền | Không retry |
| HTTP `409`/`412` | Conflict/version | Đối soát, không tự gửi lặp |
| HTTP `400`/`422` | Dữ liệu sai | Sửa payload/luồng nghiệp vụ, không retry nguyên request |

**Không thiết lập `PROTECTED_BY_KEY` theo mong muốn của client.** Server phải thật sự bảo đảm chống trùng cho cùng mutation ID/payload trong phạm vi và thời hạn được công bố.

## 12. ACK phải được lưu vào Room cùng con trỏ sequence

Một API call thành công nhưng app bị kill **trước Room ACK** nghĩa queue vẫn không có bằng chứng hoàn tất. Đây là tình huống bình thường của hệ thống phân tán; cùng mutation phải có cách retry/đối soát an toàn.

### 12.1. Transaction ghi ACK

```kotlin
import androidx.room.withTransaction

suspend fun acknowledge(
    database: NotesDatabase,
    claim: ClaimedMutation,
    ack: DeliveryOutcome.Ack
): Boolean =
    database.withTransaction {
        val m = claim.mutation
        val dao = database.outboxDao()

        val stored = dao.find(
            m.accountId,
            m.noteId,
            m.sequence
        ) ?: return@withTransaction false

        val head = database.queueHeadDao().find(
            m.accountId, m.noteId
        ) ?: error("Thiếu queue head")

        if (
            stored.state != "IN_FLIGHT" ||
            stored.leaseId != claim.leaseId ||
            stored.mutationId != ack.mutationId ||
            m.sequence != head.lastAckedSequence + 1L
        ) {
            return@withTransaction false
        }

        database.queueHeadDao().upsert(
            head.copy(
                lastAckedSequence = m.sequence,
                remoteId = ack.remoteId
                    ?: head.remoteId,
                serverRevision = ack.serverRevision
                    ?: head.serverRevision
            )
        )

        // Một transaction: ACK liên tục + dọn row.
        check(
            dao.deleteExact(
                m.accountId,
                m.noteId,
                m.sequence
            ) == 1
        )

        // Không đánh dấu sạch nếu user đã sửa thêm.
        if (head.lastAllocatedSequence == m.sequence) {
            database.localNoteDao().markClean(
                m.accountId, m.noteId
            )
        }

        true
    }
```

Giả định tầng gateway đã xác thực ACK đúng account/note/endpoint và trạng thái nghiệp vụ. Đoạn code giữ server ID/revision nhưng **không ghi đè nội dung local** bằng response cũ. Khi seq 2 ACK mà seq 3 đã được enqueue, `lastAllocatedSequence == 3` nên note vẫn dirty.

### 12.2. Tại sao phải so leaseId?

Nếu Worker cũ bị dừng, lease của nó hết hạn và Worker mới claim lại, response cũ có thể về muộn. ACK từ Worker cũ **không được xóa row đang thuộc Worker mới**. `leaseId` hỗ trợ kiểm tra quyền sở hữu trước khi commit.

**Cẩn trọng:** Lease không bảo đảm request cũ **không** được server thực thi; hai request cùng mutation có thể cùng đến server. Tính an toàn đến từ idempotency/đối soát, không phải lease.

### 12.3. Xử lý tombstone sau ACK DELETE

Trong ví dụ, `markClean` chỉ xóa dirty flag. Với `DELETE`, Repository nên có một bước cleanup tombstone khi đã có ACK DELETE và không còn mutation phụ thuộc, hoặc giữ tombstone theo retention/undo policy. Không xóa note local chỉ vì đã **enqueue** DELETE.

## 13. Khi gửi thất bại: persist trạng thái rồi mới kết thúc pass

Mỗi kết quả cần được ghi vào Room trước khi Worker kết thúc hoặc chuyển sang note khác.

### 13.1. Defer một mutation

Thêm method vào `OutboxDao`:

```kotlin
@Query(
    """
    UPDATE sync_outbox
    SET state = 'PENDING',
        notBeforeMillis = :nextEligibleAtMillis,
        leaseId = NULL,
        leaseUntilMillis = 0
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND sequence = :sequence
      AND state = 'IN_FLIGHT'
      AND leaseId = :leaseId
    """
)
suspend fun deferClaim(
    accountId: String,
    noteId: String,
    sequence: Long,
    leaseId: String,
    nextEligibleAtMillis: Long
): Int
```

**Đừng bỏ điều kiện `leaseId`**: nếu một Worker cũ defer sau khi row đã được Worker mới claim, nó có thể ghi đè trạng thái của Worker mới.

Giá trị `nextEligibleAtMillis` nên được tính từ backoff có jitter và **thời điểm sớm nhất máy chủ cho phép theo `Retry-After`**. Không giảm chờ 10 phút của server thành 30 giây chỉ để phù hợp một timer foreground ngắn.

### 13.2. Block khi cần xử lý ngoài retry

```kotlin
@Query(
    """
    UPDATE sync_outbox
    SET state = :newState,
        leaseId = NULL,
        leaseUntilMillis = 0
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND sequence = :sequence
      AND state = 'IN_FLIGHT'
      AND leaseId = :leaseId
    """
)
suspend fun blockClaim(
    accountId: String,
    noteId: String,
    sequence: Long,
    leaseId: String,
    newState: String
): Int
```

Các state được phép trong bài:

| State | Ý nghĩa | Điều kiện để quay lại PENDING |
| --- | --- | --- |
| `PENDING` | Chưa gửi hoặc được phép gửi lại sau thời điểm chờ | Đợi `notBeforeMillis` |
| `IN_FLIGHT` | Worker đã claim, request có thể đang chạy | Phục hồi/đối soát khi Worker bị dừng |
| `NEEDS_AUTH` | Thiếu credential hợp lệ | Đăng nhập/refresh thành công và xác minh quyền |
| `FORBIDDEN` | Không được phép | Quyền/flow nghiệp vụ được giải quyết |
| `CONFLICT` | Version/ETag không khớp | Merge/rebase theo hợp đồng, có thể tạo mutation mới |
| `UNCERTAIN` | Chưa rõ server đã commit chưa | Đối soát, hoặc replay đúng contract |

Không đặt tất cả lệnh lỗi thành PENDING ngay lập tức. Nếu state vẫn pending với `notBeforeMillis = 0`, Worker có thể gửi lại liên tục và hao pin/băng thông.

### 13.3. Backoff theo từng mutation, không chỉ WorkRequest

`WorkManager.runAttemptCount` là số lần chạy lại của **WorkRequest**, không phải số lần đã gửi riêng từng mutation. Một Worker có thể xử lý 10 lệnh, trong đó chỉ một lệnh gặp lỗi.

Vì vậy `OutboxEntity.attemptCount` được persist theo từng mutation. Retry budget nên xem loại API, idempotency retention, độ tuổi lệnh và lỗi đã xảy ra, không chỉ `runAttemptCount`.

## 14. Worker bị dừng hoặc process chết trong lúc gửi

Đây là bài kiểm tra quan trọng nhất cho ý tưởng “nguồn bền vững”. Giả sử:

1. Worker claim `m-102`, state thành `IN_FLIGHT`.
2. Server đã commit UPDATE N01.
3. Process Android bị kết thúc trước khi ACK được ghi vào Room.
4. App mở lại: `m-102` vẫn tồn tại, `lastAckedSequence` chưa tăng.

**Không xóa mutation, không đánh dấu ACK và không tự gửi DELETE seq 3.**

### 14.1. Quarantine lease hết hạn trước khi quyết định retry

Thêm vào `OutboxDao`:

```kotlin
@Query(
    """
    UPDATE sync_outbox
    SET state = 'UNCERTAIN',
        leaseId = NULL,
        leaseUntilMillis = 0
    WHERE accountId = :accountId
      AND state = 'IN_FLIGHT'
      AND leaseUntilMillis <= :nowMillis
    """
)
suspend fun quarantineExpiredLeases(
    accountId: String,
    nowMillis: Long
): Int
```

Đây là **chính sách an toàn mặc định** trong ví dụ: lease hết hạn chỉ cho thấy quyền sở hữu local không còn tin cậy; nó không chứng minh request chưa tới server.

Sau đó Repository/gateway quyết định:

- Nếu server hỗ trợ **idempotency key** cho mutation, retention còn hiệu lực và cùng payload được phép replay: có thể đặt lại PENDING để gửi cùng `mutationId`.
- Nếu API có endpoint `GET /mutations/{mutationId}`: đối soát; nếu server đã ACK, commit ACK local.
- Nếu endpoint có side effect không thể replay hoặc đối soát: giữ `UNCERTAIN`, thông báo cần xác minh; không gửi mù.
- Nếu session/tài khoản đã đổi hoặc hết quyền: không gửi bằng credential sai.

### 14.2. Coroutine cancellation phải được tôn trọng

```kotlin
import kotlinx.coroutines.CancellationException

suspend fun safeCall(
    gateway: MutationGateway,
    mutation: OutboxEntity,
    remoteId: String?,
    revision: Long?
): DeliveryOutcome {
    return try {
        gateway.deliver(
            mutation,
            remoteId,
            revision
        )
    } catch (cancelled: CancellationException) {
        // WorkManager đã dừng/cancel coroutine.
        // Không biến thành Result.retry() ngay,
        // vì server có thể vẫn đã commit.
        throw cancelled
    }
}
```

**Không** bắt mọi `Exception` rồi retry/catch cancellation. Khi Worker bị dừng, không nên kéo dài công việc HTTP bằng `NonCancellable` hay `GlobalScope` chỉ để cố ghi ACK. Hãy để mutation bền vững và cơ chế recovery xử lý kết quả chưa rõ.

### 14.3. WorkManager dừng và trạng thái mạng

WorkManager có thể ngừng Worker khi constraints không còn thỏa mãn hoặc bị cancel/replace. `CoroutineWorker` phải xử lý cancellation thay vì chặn bằng `Thread.sleep`. Nếu coroutine đang trong request ghi, việc hủy phía client **không tự rollback transaction của server**. Vì vậy phục hồi phải luôn xem xét idempotency và trạng thái `IN_FLIGHT/UNCERTAIN`.


## 15. Viết SyncEngine tiêu thụ Room outbox

`CoroutineWorker` nên **mỏng**: nhận tham số, gọi một SyncEngine có thể kiểm thử và ánh xạ kết quả thành `Result`. SyncEngine là nơi biết cách claim, gửi, ghi ACK, defer và block theo loại lỗi.

### 15.1. Hợp đồng của một lần xử lý có giới hạn

```kotlin
sealed interface SyncPassResult {
    // Không còn candidate có thể chạy ngay.
    // Có thể vẫn còn row defer/blocked.
    data object NoReadyItem : SyncPassResult

    // Đã xử lý đủ budget của lượt chạy.
    data object BudgetReached : SyncPassResult

    // Có vấn đề tạm thời ở cấp WorkRequest
    // mà scheduler muốn WorkManager retry.
    data object RetryWork : SyncPassResult

    // Trạng thái nghiệp vụ đã lưu, cần người dùng.
    data object NeedsUserAction : SyncPassResult
}

interface OutboxSyncEngine {
    suspend fun runPass(
        accountId: String,
        maxCommands: Int
    ): SyncPassResult

    // Ghi/đánh dấu hết ngân sách retry WorkRequest,
    // không xóa mutation còn chưa ACK.
    suspend fun onWorkRetryBudgetExceeded(
        accountId: String
    )
}
```

**Hợp đồng quan trọng:** `runPass` phải ghi **mọi kết quả đã biết** vào Room trước khi trả; với mutation có `notBeforeMillis` tương lai, phải bảo đảm một scheduler/reconciliation path tiếp tục kiểm tra khi đến hạn. Nếu gặp `NeedsUserAction`, repository đã giữ trạng thái `NEEDS_AUTH`/`CONFLICT`/`UNCERTAIN`; không được xóa queue.

### 15.2. Thuật toán một lượt drain

Pseudocode có thể được chuyển thành code ứng dụng:

```text
runPass(accountId, maxCommands):

  kiểm tra session/credential hợp lệ với account
  thực hiện phục hồi expired leases theo policy
  processed = 0

  while processed < maxCommands và coroutine chưa bị hủy:
    claimNext từ Room với accountId và now

    nếu không có claim:
      kiểm tra trạng thái pending/deferred
      bảo đảm một lần đánh thức tương lai nếu cần
      return NoReadyItem

    đọc head đã ACK để lấy remoteId/version
    gọi MutationGateway với payload snapshot
    phân loại outcome:

      ACK:
        Room transaction kiểm tra mutationId+leaseId+seq
        cập nhật head.lastAckedSequence
        xóa đúng outbox row
        nếu còn command mới hơn -> giữ dirty

      Transient, và replay thật sự an toàn:
        Room update state=PENDING, notBefore theo policy
        giữ nguyên mutationId/payload
        tiếp tục xử lý lane khác

      NeedsAuth:
        Room update state=NEEDS_AUTH
        tiếp tục những lane được phép khác

      Conflict:
        Room update state=CONFLICT
        không gửi seq sau cùng note

      UnknownOutcome:
        Room update state=UNCERTAIN
        chờ đối soát/idempotency, không retry mù

    processed++

  nếu đạt maxCommands:
    ghi nhận/điều phối lượt tiếp theo từ outbox
    return BudgetReached
```

Thuật toán này có điểm **kết thúc**, không vòng `while(true)` vô hạn. `maxCommands` là giới hạn số mutation cho một pass, **không phải retry budget của một mutation**.

### 15.3. Mã điều phối thực thi tối giản

Dưới đây là skeleton của bộ điều phối, sử dụng các thao tác Room ở phần 10–13. Các hàm `recordDeferred`, `recordBlocked` và `ensureNextWakeup` là các phương thức repository/scheduler cần được hiện thực theo policy của ứng dụng.

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

interface OutboxStateWriter {
    suspend fun recordDeferred(
        claim: ClaimedMutation,
        retryAfterMillis: Long?
    )

    suspend fun recordBlocked(
        claim: ClaimedMutation,
        state: String
    )

    // Phải đảm bảo outbox còn pending sẽ có đường
    // được đánh thức lại, kể cả khi KEEP bỏ enqueue.
    suspend fun ensureNextWakeup(accountId: String)
}

class RoomOutboxSyncEngine(
    private val database: NotesDatabase,
    private val gateway: MutationGateway,
    private val stateWriter: OutboxStateWriter,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() }
) : OutboxSyncEngine {

    override suspend fun runPass(
        accountId: String,
        maxCommands: Int
    ): SyncPassResult {
        require(accountId.isNotBlank())
        require(maxCommands in 1..100)

        repeat(maxCommands) {
            currentCoroutineContext().ensureActive()

            val claim = claimNext(
                database = database,
                accountId = accountId,
                nowMillis = nowMillis()
            ) ?: run {
                stateWriter.ensureNextWakeup(accountId)
                return SyncPassResult.NoReadyItem
            }

            val head = database.queueHeadDao().find(
                claim.mutation.accountId,
                claim.mutation.noteId
            ) ?: error("Thiếu queue head")

            // Gateway phải có contract idempotency và auth.
            val outcome = try {
                gateway.deliver(
                    mutation = claim.mutation,
                    remoteId = head.remoteId,
                    expectedRevision = head.serverRevision
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: java.io.IOException) {
                // Với request ghi, không khẳng định server
                // chưa commit chỉ vì IOException.
                DeliveryOutcome.UnknownOutcome
            }

            when (outcome) {
                is DeliveryOutcome.Ack -> {
                    val applied = acknowledge(
                        database = database,
                        claim = claim,
                        ack = outcome
                    )
                    if (!applied) {
                        // Lease có thể đã đổi. Không
                        // tuyên bố mutation đã ACK local.
                        stateWriter.ensureNextWakeup(accountId)
                    }
                }

                is DeliveryOutcome.Transient ->
                    stateWriter.recordDeferred(
                        claim,
                        outcome.retryAfterMillis
                    )

                DeliveryOutcome.NeedsAuth ->
                    stateWriter.recordBlocked(
                        claim, "NEEDS_AUTH"
                    )

                DeliveryOutcome.Forbidden ->
                    stateWriter.recordBlocked(
                        claim, "FORBIDDEN"
                    )

                DeliveryOutcome.Conflict ->
                    stateWriter.recordBlocked(
                        claim, "CONFLICT"
                    )

                DeliveryOutcome.UnknownOutcome ->
                    stateWriter.recordBlocked(
                        claim, "UNCERTAIN"
                    )
            }
        }

        stateWriter.ensureNextWakeup(accountId)
        return SyncPassResult.BudgetReached
    }

    override suspend fun onWorkRetryBudgetExceeded(
        accountId: String
    ) {
        // Không xóa outbox. Trong ứng dụng thật,
        // ghi telemetry và chuyển sang lịch reconcile.
        stateWriter.ensureNextWakeup(accountId)
    }
}
```

**Đọc kỹ giới hạn:** `RoomOutboxSyncEngine` này là một **skeleton orchestration**, không phải toàn bộ production sync engine. `OutboxStateWriter` phải triển khai `deferClaim`/`blockClaim` bằng cập nhật có `leaseId`, phân loại Retry-After và tính độ trễ không tràn số. Trước `gateway.deliver`, production cũng cần kiểm tra credential đúng account, kiểu endpoint, replay safety, giới hạn attempt và trạng thái current session. Hàm `ensureNextWakeup` phải có chiến lược bền vững thay vì chỉ gọi `enqueueUniqueWork(KEEP)` rồi tin rằng sẽ luôn có lượt sau.

### 15.4. Vì sao lệnh của N02 không bị chặn khi N01 lỗi?

Khi m-102 của N01 được defer:

```text
N01 seq 2: PENDING, notBefore = tương lai
N01 seq 3: PENDING, nhưng seq 2 chưa ACK
N02 seq 1: PENDING, notBefore = 0
```

Lượt gọi `claimNext` kế tiếp không chọn seq 3 của N01, nhưng **có thể chọn seq 1 của N02**. Đó là lợi ích của outbox query theo `lastAckedSequence + 1` thay vì một `forEach` cố gắng xử lý tất cả lệnh bất kể phụ thuộc.

## 16. CoroutineWorker thực sự: nhận account và gọi engine

### 16.1. Dùng constructor injection có cấu hình rõ

Với Hilt WorkManager integration, một Worker có thể viết:

```kotlin
import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

@HiltWorker
class NoteOutboxWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted workerParams: WorkerParameters,
    private val engine: OutboxSyncEngine
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            KEY_ACCOUNT_ID
        ) ?: return Result.failure()

        // Không cần Thread.sleep, GlobalScope hay
        // launch ngoài lifecycle WorkManager.
        val outcome = engine.runPass(
            accountId = accountId,
            maxCommands = 20
        )

        return when (outcome) {
            SyncPassResult.NoReadyItem,
            SyncPassResult.BudgetReached,
            SyncPassResult.NeedsUserAction ->
                Result.success()

            SyncPassResult.RetryWork ->
                if (runAttemptCount < 3) {
                    Result.retry()
                } else {
                    engine.onWorkRetryBudgetExceeded(
                        accountId
                    )
                    Result.failure()
                }
        }
    }

    companion object {
        const val KEY_ACCOUNT_ID = "accountId"
    }
}
```

**Giải thích việc trả `Result`:**

- `Result.success()`: **lượt WorkRequest đã hoàn thành**, không chứng minh tất cả mutation đã ACK. Có thể còn PENDING chưa tới hạn, `NEEDS_AUTH`, `CONFLICT` hay `UNCERTAIN`.
- `Result.retry()`: WorkManager sắp xếp chạy lại **cùng WorkRequest** theo backoff policy; không tự biết `Retry-After` từng mutation hoặc thứ tự note.
- `Result.failure()`: WorkRequest được đánh dấu thất bại; **outbox vẫn còn** và scheduler/recovery phải có kế hoạch xử lý, không xóa dữ liệu local.
- `runAttemptCount` của WorkManager bắt đầu từ **0** ở lần chạy đầu. Nhánh `< 3` cho phép các lượt tiếp theo đến khi gặp giới hạn sau ba lần retry; đây chỉ là **ngân sách của WorkRequest**, không thay cho `OutboxEntity.attemptCount`.

### 16.2. Kết nối HiltWorkerFactory là điều kiện bắt buộc

`@HiltWorker` và `@AssistedInject` **không tự đủ** nếu WorkManager không được cấu hình dùng `HiltWorkerFactory`. Cần:

1. Khai báo dependencies Hilt, Hilt WorkManager và annotation processor/KSP tương thích.
2. Đăng ký `HiltWorkerFactory` với WorkManager `Configuration.Provider` của Application theo API phiên bản dùng.
3. Xử lý đúng cấu hình khởi tạo mặc định của WorkManager khi cung cấp configuration tùy biến.
4. Bind `OutboxSyncEngine` và các dependencies (Room, gateway, credentials) qua DI với scope phù hợp.
5. Kiểm tra Worker có thể khởi tạo khi **process được khôi phục ở background**, không cần Activity đang mở.

Hilt-injected Worker cần tuân giới hạn scope do Hilt WorkManager hỗ trợ, thường sử dụng các dependencies có scope phù hợp với vòng đời Worker hoặc singleton. Không tiêm trực tiếp một `ViewModel` hoặc instance gắn với màn hình.

**Nếu không dùng Hilt**, cung cấp một `WorkerFactory` riêng có khả năng tạo Worker với dependency phù hợp. Đừng thêm tham số repository vào constructor của Worker rồi mặc định WorkManager có thể tự khởi tạo nó.

### 16.3. CoroutineWorker và cancellation

`doWork()` là suspend, nên có thể gọi DAO/Retrofit `suspend`. Khi WorkManager dừng Worker, coroutine có thể bị cancel. Đừng viết:

```kotlin
// PHẢN VÍ DỤ:
override suspend fun doWork(): Result {
    GlobalScope.launch {
        syncAllNotes()
    }
    return Result.success() // Công việc chưa hoàn tất.
}
```

Không nên khắc phục bằng `runBlocking` hoặc `Thread.sleep` trên main thread. Việc hủy request ghi có kết quả chưa rõ phải được xử lý qua outbox/reconciliation, không bằng cách ép coroutine chạy sau khi WorkManager đã dừng.

## 17. Tạo WorkRequest có điều kiện mạng và unique name

Một `SyncScheduler` có thể yêu cầu chạy một lượt đồng bộ cho account được phép.

### 17.1. Mã enqueue one-time work

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class WorkManagerSyncScheduler(
    private val workManager: WorkManager
) : SyncScheduler {

    override fun requestSync(accountId: String) {
        require(accountId.isNotBlank())

        val request =
            OneTimeWorkRequestBuilder<NoteOutboxWorker>()
                .setInputData(
                    workDataOf(
                        NoteOutboxWorker.KEY_ACCOUNT_ID
                            to accountId
                    )
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30L,
                    TimeUnit.SECONDS
                )
                .addTag("notes-outbox-sync")
                .build()

        workManager.enqueueUniqueWork(
            "notes-outbox-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**Giải thích:**

- `OneTimeWorkRequest`: một lần chạy được WorkManager quản lý; nếu cần nhiều lần, engine/scheduler phải tiếp tục kích hoạt.
- `NetworkType.CONNECTED`: hệ điều hành báo có mạng, **không bảo đảm** API truy cập được hoặc token còn hợp lệ.
- `BackoffPolicy.EXPONENTIAL`: WorkManager tính backoff cho **cùng WorkRequest** sau `Result.retry()`. Giá trị 30 giây là **ví dụ**.
- `ExistingWorkPolicy.KEEP`: nếu **unique work cùng tên chưa kết thúc**, yêu cầu mới không thay thế work cũ.
- `accountId` trong tên unique work giúp tách phạm vi tài khoản; không đưa token hoặc payload nhạy cảm vào tên/tag/InputData.

### 17.2. Tại sao không tạo một WorkRequest cho từng ký tự người dùng gõ?

Nếu người dùng gõ nhanh 100 ký tự, việc enqueue 100 WorkRequests có thể gây overhead và khó kiểm soát thứ tự. Một WorkRequest xử lý **nhiều mutation đủ điều kiện** trong một lượt; dữ liệu gốc nằm ở Room. Sự kiện autosave cần được điều phối trước khi tạo mutation (debounce hoặc save snapshot đúng nghĩa), không biến mỗi recomposition thành một lệnh mạng.

### 17.3. Vì sao tránh REPLACE khi Worker đang gửi?

Nếu dùng `ExistingWorkPolicy.REPLACE` mỗi lần có mutation mới, WorkManager có thể **hủy WorkRequest hiện tại**. Nhưng HTTP của mutation đang gửi có thể đã được server xử lý, làm tăng số trường hợp kết quả không rõ.

`KEEP` giúp hạn chế việc hủy không cần thiết, **nhưng có một race quan trọng ở lúc Worker sắp kết thúc**; phần 18 trình bày cách xử lý. Không có một policy unique work duy nhất thay thế hoàn toàn việc kiểm soát outbox và scheduler.

## 18. Cửa sổ race giữa enqueue và Worker hoàn tất

Giả sử:

1. Worker đang chạy, tìm `findNextEligible() == null`.
2. Người dùng lưu ghi chú mới, transaction Room ghi mutation thành công.
3. Scheduler gọi `enqueueUniqueWork(KEEP)`.
4. WorkManager thấy work cũ **vẫn RUNNING**, nên không enqueue work mới.
5. Worker cũ trả `Result.success()`; mutation mới **có thể còn pending**.

Đây là lý do **unique work không phải một database trigger**.

### 18.1. Nguyên tắc bảo đảm có lần đánh thức

Cần một chiến lược tương thích với yêu cầu sản phẩm, ví dụ phối hợp:

- **Recheck queue** trước khi Worker kết thúc, với cơ chế điều phối không tạo vòng lặp vô hạn.
- Duy trì một lịch **reconciliation** bền vững quét các account/mutation đủ quyền, đặc biệt khi app khởi động/đăng nhập hoặc mạng trở lại.
- Khi có mutation deferred, lưu `notBeforeMillis` và hẹn một công việc tương lai; kiểm tra lại eligibility trong Room ngay trước khi gửi.
- Theo dõi những trường hợp vẫn còn PENDING khi không có work được lên lịch, thay vì chỉ tin lệnh enqueue đã gọi.
- Với hệ thống cần yêu cầu liveness chặt, thiết kế **scheduler state** bền vững và cơ chế so khớp trạng thái WorkManager, hoặc một chuỗi công việc có semantics phù hợp với phiên bản API đang dùng.

Không được kết luận `KEEP` đảm bảo “mọi mutation mới sẽ chạy ngay sau work đang RUNNING”. **Một cơ chế đánh thức phụ trợ** là cần thiết nếu không có giao thức chặt hơn để đóng cửa sổ race.

### 18.2. Lịch deferred riêng và kiểm tra trước khi gửi

Nếu server yêu cầu `Retry-After: 600`, repository có thể lưu:

```text
mutation m-102:
state = PENDING
notBeforeMillis = 1_600_000

nowMillis = 1_000_000
minimum delay = 600_000 ms
```

Một WorkRequest deferred có thể dùng:

```kotlin
val delayMillis =
    (notBeforeMillis - nowMillis)
        .coerceAtLeast(0L)

val deferredRequest =
    OneTimeWorkRequestBuilder<NoteOutboxWorker>()
        .setInputData(
            workDataOf(
                NoteOutboxWorker.KEY_ACCOUNT_ID
                    to accountId
            )
        )
        .setInitialDelay(
            delayMillis,
            TimeUnit.MILLISECONDS
        )
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()
```

Mã này mới **tạo WorkRequest**, chưa enqueue. Để đưa vào sản phẩm cần chính sách unique work hoặc lịch quét đủ tin cậy; nếu dùng `KEEP` trùng tên với Worker đang chạy thì yêu cầu deferred có thể bị bỏ qua. Nếu chạy `REPLACE`, có thể hủy Worker đang gửi. Hãy chọn chiến lược scheduling hoàn chỉnh dựa trên điều kiện thực tế, không chỉ copy một builder.

**Cốt lõi:** WorkManager có thể chạy **muộn** hơn `initialDelay` do constraints/Doze/chính sách hệ thống. Nếu chạy **sớm** hơn mốc server cho phép do bug/sai lệch clock hoặc cơ chế backoff khác, **DAO vẫn không cho claim trước `notBeforeMillis`**.

### 18.3. Không dùng exact-time assumption

`setInitialDelay(600_000)` không cam kết Worker chạy **đúng từng milliseconds** sau 10 phút. Nếu use case yêu cầu chính xác thời điểm, WorkManager không phải cơ chế bảo đảm deadline cứng. Với đồng bộ ghi chú, “khi có điều kiện và không sớm hơn thời điểm được phép” thường phù hợp hơn “chạy đúng 10:00:00”.

## 19. Chính sách retry: WorkManager và từng mutation không giống nhau

Cần phân biệt hai cấp:

| Cấp | Đối tượng | Nguồn đếm | Dùng khi |
| --- | --- | --- | --- |
| Retry của WorkRequest | Một lượt Worker | `runAttemptCount` | Lượt chạy không hoàn thành vì điều kiện có thể phục hồi |
| Retry của mutation | Một CREATE/UPDATE/DELETE | `OutboxEntity.attemptCount` trong Room | Lỗi của chính lệnh, có thể qua nhiều WorkRequests |

### 19.1. Retry không nên vô hạn

Ví dụ ngân sách:

```text
Một Worker:
  maxCommandsPerPass = 20
  tối đa 3 lần Result.retry() sau lần đầu

Một mutation:
  maxAttempts = 5 (minh họa)
  backoff = exponential + jitter
  tôn trọng Retry-After
  sau giới hạn: giữ pending cần xử lý / reconciliation
```

Giới hạn này là tham số học tập. Một endpoint không có idempotency contract không được tự retry chỉ vì `attemptCount < 5`.

### 19.2. Tránh retry lồng nhau

Nếu một request đã bị OkHttp/repository thử lại ngầm và Worker tiếp tục `Result.retry()`, số lần mạng thực tế có thể lớn hơn đếm ở outbox. Cần biết retry/recovery nội tại của client HTTP, cấu hình timeout và **một chủ sở hữu chính sách retry** cho mỗi đường gửi.

### 19.3. Không trả retry với mọi IOException

`IOException` có thể xảy ra sau khi server **đã commit**. Với lệnh CREATE/UPDATE/DELETE, hãy dựa vào khả năng replay đúng contract. Nếu không đủ bằng chứng, lưu `UNCERTAIN` và đối soát; không tự hứa rằng Worker gửi lại luôn an toàn.

### 19.4. 429 và Retry-After

Nếu server trả `429` với `Retry-After` dài hơn backoff WorkManager, **không cho WorkManager tự gửi lệnh sớm hơn**. Persist `notBeforeMillis`, để truy vấn eligible chặn; lịch đánh thức được điều phối phù hợp mốc này.

## 20. Tài khoản, token, bảo mật và logout

Trong ứng dụng có nhiều account, `(A,N01)` và `(B,N01)` là hai lane độc lập. Một Worker của A không nên đọc hoặc gửi outbox của B.

### 20.1. Lấy account từ nguồn đáng tin

`InputData.accountId` là tham số định tuyến, không thay thế authorization. Trước khi gọi API:

1. Xác định mutation thực thuộc account nào từ Room.
2. Xác minh hệ thống auth còn credential **hợp lệ cho account đó**.
3. Nếu A đã logout mà token chỉ dành cho B, giữ mutation A ở `NEEDS_AUTH` hoặc chính sách không gửi, không dùng token B.
4. Khi auth trở lại, chỉ mở các mutation mà account có quyền.
5. Sau server ACK, cập nhật đúng khóa `accountId + noteId + sequence`.

### 20.2. Chuyển tài khoản khi Worker đang chạy

Người dùng có thể chuyển A → B trong lúc Worker A đang gọi API. Việc xóa token A hoặc hủy work không chứng minh server chưa xử lý mutation trước đó.

Dự án cần một chính sách rõ về:

- Có cho phép sync account A ở background khi UI đang hiện B không?
- Token A được lưu và quản lý với scope nào?
- Khi logout, dữ liệu cache/outbox của A được giữ, mã hóa, xóa hay chặn?
- Nếu dữ liệu local A cần xóa vì quyền riêng tư nhưng còn mutation chưa ACK, ai chịu trách nhiệm xử lý phần pending?
- Có cần giới hạn WorkManager theo account và dọn work khi tài khoản bị gỡ khỏi thiết bị không?

Không dùng `accountId` do deep link tùy ý truyền vào để cho phép đọc dữ liệu của tài khoản khác.

### 20.3. Bảo vệ dữ liệu khi log

Được phép log/telemetry các trạng thái kỹ thuật ở mức cần thiết, nhưng tránh ghi:

- Access token/refresh token;
- Toàn bộ `payloadJson` ghi chú;
- Nội dung note riêng tư hoặc tệp đính kèm;
- Thông tin định danh không cần thiết.

Ưu tiên mã lỗi, số attempt, độ trễ, số lệnh pending và mutation ID đã ẩn danh/giới hạn theo chính sách.

## 21. ViewModel và Compose hiển thị trạng thái từ Room

Màn ghi chú nên phản ánh **nguồn dữ liệu local** để người dùng tiếp tục làm việc khi offline. Đồng thời, trạng thái đồng bộ phải được suy từ outbox + head, không phải chỉ từ việc Worker đã enqueue.

### 21.1. UI state có nghĩa

```kotlin
sealed interface NoteSyncUiState {
    data object Loading : NoteSyncUiState

    data object Synced : NoteSyncUiState

    data class Waiting(
        val pendingCount: Int
    ) : NoteSyncUiState

    data class Sending(
        val mutationSequence: Long
    ) : NoteSyncUiState

    data object NeedsLogin : NoteSyncUiState
    data object Conflict : NoteSyncUiState
    data object Uncertain : NoteSyncUiState

    data class Failed(
        val message: String
    ) : NoteSyncUiState
}
```

| Room/outbox trạng thái | Thông điệp cho người dùng |
| --- | --- |
| Local note đã lưu, mutation chưa ACK | “Đã lưu trên thiết bị, chờ đồng bộ” |
| Lệnh đang IN_FLIGHT | “Đang đồng bộ” |
| NotBefore còn xa | “Sẽ thử lại khi có thể” |
| NEEDS_AUTH | “Đăng nhập lại để đồng bộ” |
| CONFLICT | “Có thay đổi xung đột cần xem lại” |
| UNCERTAIN | “Cần xác minh kết quả đồng bộ” |
| Không còn mutation liên quan và server ACK hợp lệ | “Đã đồng bộ” |

**Đặc biệt:** Khi chỉ đọc Room chưa xong, dùng `Loading` chứ không mặc định `Synced`. Khi ACK seq 2 mà seq 3 mới hơn còn pending, phải giữ `Waiting/Sending`, không báo đã đồng bộ toàn bộ.

### 21.2. Repository quan sát từ các bảng Room

```kotlin
import kotlinx.coroutines.flow.Flow

interface NoteSyncStatusRepository {
    fun observeStatus(
        accountId: String,
        noteId: String
    ): Flow<NoteSyncUiState>

    suspend fun requestRetry(
        accountId: String,
        noteId: String
    )
}
```

Implementation có thể dùng DAO `Flow` từ `sync_outbox`, `note_queue_heads` và `local_notes` để tính số mutation còn chờ, trạng thái blocked và ACK. Khi UI bấm “Thử lại”, repository **không tạo một UPDATE mới**; nó đánh giá policy đối với mutation hiện hữu rồi yêu cầu scheduler khi hợp lệ.

### 21.3. ViewModel

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteSyncViewModel(
    private val repository: NoteSyncStatusRepository,
    private val accountId: String,
    private val noteId: String
) : ViewModel() {

    val uiState: StateFlow<NoteSyncUiState> =
        repository.observeStatus(
            accountId, noteId
        ).stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NoteSyncUiState.Loading
        )

    fun retry() {
        viewModelScope.launch {
            repository.requestRetry(
                accountId, noteId
            )
        }
    }
}
```

Constructor ID là ví dụ của state holder **đã được ràng buộc với session hợp lệ**; trong production phải kiểm tra account từ nguồn xác thực và thay/vô hiệu hóa ViewModel khi đổi phiên, tránh render trạng thái A dưới B.

### 21.4. Composable

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable

@Composable
fun NoteSyncStatusContent(
    state: NoteSyncUiState,
    onRetry: () -> Unit
) {
    Column {
        when (state) {
            NoteSyncUiState.Loading ->
                Text("Đang đọc trạng thái")

            NoteSyncUiState.Synced ->
                Text("Đã đồng bộ")

            is NoteSyncUiState.Waiting ->
                Text(
                    "Đã lưu trên thiết bị. " +
                        state.pendingCount +
                        " thay đổi đang chờ."
                )

            is NoteSyncUiState.Sending ->
                Text(
                    "Đang gửi thay đổi thứ " +
                        state.mutationSequence
                )

            NoteSyncUiState.NeedsLogin ->
                Text("Cần đăng nhập lại")

            NoteSyncUiState.Conflict ->
                Text("Cần giải quyết xung đột")

            NoteSyncUiState.Uncertain ->
                Text("Đang cần xác minh kết quả")

            is NoteSyncUiState.Failed -> {
                Text(state.message)
                TextButton(onClick = onRetry) {
                    Text("Thử lại")
                }
            }
        }
    }
}
```

Compose chỉ nhận state và callback. Không gọi `WorkManager.enqueue(...)` trong thân Composable vì recomposition có thể lặp lại. Dùng string resources, kiểm tra TalkBack, font lớn, dark mode và thông báo có nghĩa trong ứng dụng thật.

## 22. Kiểm thử cấp độ DAO: Room in-memory

Một fake `MutableList` có thể giúp test algorithm nhưng **không kiểm tra SQL, primary key và Room transaction thật**. Với bài này, dùng **Room in-memory** trong instrumentation test trên thiết bị/emulator.

### 22.1. Setup một database mới cho mỗi test

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OutboxRoomTest {
    private lateinit var database: NotesDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        database.close()
    }

    // Thêm các test bên dưới vào cùng class này.
}
```

Test chạy với AndroidJUnit4, androidx.test core/runner, Room, coroutine test và các dependency tương thích. **Không** dùng cùng database in-memory cho nhiều test nếu muốn tránh trạng thái rò giữa các test.

### 22.2. Fixture helper

```kotlin
private suspend fun seedLane(
    accountId: String,
    noteId: String,
    allocated: Long,
    acked: Long
) {
    database.queueHeadDao().upsert(
        QueueHeadEntity(
            accountId = accountId,
            noteId = noteId,
            lastAllocatedSequence = allocated,
            lastAckedSequence = acked,
            remoteId = "srv-" + noteId,
            serverRevision = acked
        )
    )
}

private suspend fun putCommand(
    accountId: String,
    noteId: String,
    seq: Long,
    state: String = "PENDING",
    notBeforeMillis: Long = 0L
) {
    database.outboxDao().insert(
        OutboxEntity(
            accountId = accountId,
            noteId = noteId,
            sequence = seq,
            mutationId =
                accountId + "-" + noteId + "-" + seq,
            kind = "UPDATE",
            payloadJson = """{"title":"Tình huống test"}""",
            localRevision = seq,
            createdAtMillis = seq * 100L,
            state = state,
            notBeforeMillis = notBeforeMillis
        )
    )
}
```

Dữ liệu test có mutation ID riêng biệt. `serverRevision = acked` chỉ là giá trị minh họa; production phải dùng revision do server xác nhận, không suy trực tiếp từ local sequence.

### 22.3. Test không cho lệnh sau vượt lệnh trước

```kotlin
@Test
fun onlyNextUnackedSequenceIsEligible() = runTest {
    seedLane("A", "N01", allocated = 3, acked = 1)

    putCommand("A", "N01", seq = 2)
    putCommand("A", "N01", seq = 3)

    val candidate =
        database.outboxDao().findNextEligible(
            "A",
            nowMillis = 1_000L
        )

    assertEquals(2L, candidate?.sequence)
    assertEquals(
        "A-N01-2",
        candidate?.mutationId
    )
}
```

Nếu query chọn `seq3` dù `seq2` chưa ACK, test phải thất bại. Test này trực tiếp bảo vệ thứ tự `CREATE → UPDATE → DELETE`.

### 22.4. Test note khác có thể tiến khi N01 chưa đến hạn

```kotlin
@Test
fun deferredN01DoesNotBlockN02() = runTest {
    seedLane("A", "N01", allocated = 1, acked = 0)
    seedLane("A", "N02", allocated = 1, acked = 0)

    putCommand(
        "A", "N01", seq = 1,
        notBeforeMillis = 50_000L
    )
    putCommand("A", "N02", seq = 1)

    val candidate =
        database.outboxDao().findNextEligible(
            "A",
            nowMillis = 1_000L
        )

    assertEquals("N02", candidate?.noteId)
}
```

### 22.5. Test hai lần claim không cùng thành công

```kotlin
@Test
fun claimingSameRowTwiceOnlyFirstSucceeds() =
    runTest {
        seedLane("A", "N01", allocated = 1, acked = 0)
        putCommand("A", "N01", seq = 1)

        val first = database.outboxDao().tryClaim(
            accountId = "A",
            noteId = "N01",
            sequence = 1L,
            leaseId = "lease-one",
            leaseUntilMillis = 60_000L,
            nowMillis = 1_000L
        )

        val second = database.outboxDao().tryClaim(
            accountId = "A",
            noteId = "N01",
            sequence = 1L,
            leaseId = "lease-two",
            leaseUntilMillis = 60_000L,
            nowMillis = 1_000L
        )

        assertEquals(1, first)
        assertEquals(0, second)
    }
```

Lệnh `tryClaim` chỉ xác nhận trạng thái SQL. Để bảo đảm khi **hai Worker thực sự chạy đồng thời**, cần test orchestration có interleaving cùng database và fake gateway.

## 23. Kiểm thử ACK, lỗi và phục hồi process

### 23.1. ACK cũ không được xóa bản sửa mới

Giả sử:

```text
A:N01:
  lastAllocated=3
  lastAcked=1
  seq 2 IN_FLIGHT (lease=lease-2)
  seq 3 PENDING
  local note dirty=true, localRevision=3
```

Khi ACK seq 2:

- `lastAckedSequence` tăng thành 2.
- Chỉ xóa row seq 2.
- Row seq 3 vẫn PENDING.
- Local note vẫn `dirty=true`, vì bản sửa mới chưa ACK.

Để kiểm chứng, hãy dùng `tryClaim(...)` chuyển mutation seq 2 từ PENDING sang IN_FLIGHT với lease thật, sau đó gọi `acknowledge(...)` và kiểm tra cả queue head, note local lẫn row seq 3. Test đầy đủ dưới đây không dừng ở bước dựng fixture:

```kotlin
@Test
fun ackForSecondMutationKeepsThirdPending() =
    runTest {
        database.localNoteDao().upsert(
            LocalNoteEntity(
                "A", "N01", "Bản 3", "Body 3",
                localRevision = 3L,
                dirty = true,
                deletedLocally = false
            )
        )

        seedLane("A", "N01", allocated = 3, acked = 1)
        putCommand("A", "N01", seq = 2)
        putCommand("A", "N01", seq = 3)

        val claimed = claimNext(
            database,
            accountId = "A",
            nowMillis = 1_000L,
            newLeaseId = { "lease-2" }
        )
        assertNotNull(claimed)

        val result = acknowledge(
            database,
            claim = checkNotNull(claimed),
            ack = DeliveryOutcome.Ack(
                mutationId = "A-N01-2",
                remoteId = null,
                serverRevision = 2L
            )
        )

        assertTrue(result)
        val head = database.queueHeadDao()
            .find("A", "N01")

        assertEquals(2L, head?.lastAckedSequence)
        assertEquals(3L, head?.lastAllocatedSequence)

        val local = database.localNoteDao()
            .find("A", "N01")

        assertTrue(local?.dirty == true)
        assertEquals("Body 3", local?.body)

        assertNull(
            database.outboxDao().find(
                "A", "N01", 2L
            )
        )
        assertNotNull(
            database.outboxDao().find(
                "A", "N01", 3L
            )
        )
    }
```

### 23.2. Test stale lease

Một test bổ sung:

1. Claim seq 2 với `lease-old`.
2. Giả lập lease hết hạn; chuyển row sang `UNCERTAIN`.
3. Theo hợp đồng server đã được xác minh, cho phép replay cùng mutation; chuyển row về PENDING.
4. Worker mới claim bằng `lease-new`.
5. Gọi `acknowledge(... lease-old ...)` → kỳ vọng `false`, không nâng head.
6. ACK của `lease-new` → hợp lệ và cập nhật head.

**Không** giả định lease hết hạn nghĩa request cũ chưa commit server.

### 23.3. Test idempotency khi server commit rồi mất response

Fake server có map `mutationId → ACK`:

```text
Lần 1 gửi m-102:
  server ghi UPDATE một lần
  response bị giả lập mất
  client giữ UNCERTAIN, seq 3 chưa chạy

Lần 2 gửi lại m-102 sau khi policy xác nhận an toàn:
  server thấy mutationId cũ
  server trả lại ACK cũ (không UPDATE thêm lần nữa)
  client ghi ACK m-102
  lúc này mới được claim seq 3
```

Hai assertion khác nhau:

- **Số HTTP attempts = 2**.
- **Số lần side effect server của m-102 = 1**.

Nếu fake chỉ kiểm tra số attempt mà không theo dõi side effect, test chưa chứng minh khả năng chống trùng.

### 23.4. Test restart mà outbox vẫn tồn tại

Room **in-memory** giúp test transaction, nhưng không chứng minh tồn tại qua process death vì chính database in-memory sẽ biến mất. Để test persistence, dùng **Room file-backed test database** ở một đường dẫn riêng:

1. Tạo DB test file và enqueue mutation.
2. Đóng DB.
3. Tạo instance Room mới trỏ cùng file.
4. Xác nhận mutation, head, state và notBefore còn nguyên.
5. Không tạo mutation ID mới khi tiếp tục sync.

Không giết process thật trong unit test đơn giản rồi giả định đã kiểm chứng được hành vi WorkManager restart; có thể làm instrumentation/end-to-end test riêng nếu yêu cầu.

## 24. Kiểm thử CoroutineWorker và WorkManager

### 24.1. Tách logic để test nhanh

Vì SyncEngine chịu trách nhiệm quyết định/lưu Room, phần lớn tình huống nên test:

- Fake `MutationGateway` trả ACK/Transient/NeedsAuth/Conflict/Unknown.
- Room in-memory giữ outbox/head.
- Fake clock điều khiển thời điểm retry.
- Fake `OutboxStateWriter` hoặc implementation test kiểm tra defer/block/schedule.
- Test thứ tự request và trạng thái Room sau mỗi pass.

Sau đó mới test rằng `CoroutineWorker.doWork()` chuyển đúng `SyncPassResult` sang `Result`.

### 24.2. WorkManager testing APIs

AndroidX có `work-testing` hỗ trợ xây dựng Worker/test WorkManager và điều khiển constraints/scheduling. Tùy phiên bản thư viện:

- Dùng builder test Worker phù hợp với `CoroutineWorker` và `WorkerFactory`/dependency injection.
- Dùng WorkManager test initialization và `TestDriver` nếu muốn kiểm tra constraints, delay hoặc lịch enqueue.
- Kiểm tra `WorkInfo.State`, attempt count và việc work được enqueue.
- Tránh test phụ thuộc mạng thật hoặc thời gian chờ thực vài phút.

Không tự khởi tạo `NoteOutboxWorker(Context, WorkerParameters, engine)` trong test production mà không cấp `WorkerParameters` hợp lệ; dùng công cụ work-testing/factory phù hợp.

### 24.3. Những assertion cần có cho Worker

| Kịch bản | Kết quả WorkRequest | Kết quả outbox |
| --- | --- | --- |
| Không có lệnh nào đủ điều kiện | `success` | Có thể vẫn còn deferred/blocked; giữ nguyên |
| Một lệnh ACK thành công | `success` nếu lượt hoàn tất | Xóa đúng mutation và tăng head |
| Một lệnh bị 401 | Thường kết thúc pass/success theo policy | Row NEEDS_AUTH, không mất |
| Một lệnh bị conflict | Không blind retry | Row CONFLICT, lệnh sau cùng note bị chặn |
| Timeout chưa rõ | Không tự coi thành công | Row UNCERTAIN, chờ đối soát |
| Worker cần retry do lỗi tạm cấp work | `retry` nếu policy cho phép | Trạng thái mutation đã persist |
| Worker đã hết WorkRequest retry budget | `failure` hoặc chiến lược khác | Không xóa queue |
| WorkManager bị dừng khi gửi | Cancellation/stop | IN_FLIGHT cần recovery; không tự ACK |
| Lệnh m-102 defer 10 phút | Lượt hiện tại có thể success | Hẹn wake-up không sớm hơn hạn; Room gate vẫn kiểm tra |

### 24.4. Không test bằng `Thread.sleep` tùy tiện

Sử dụng coroutine test/fake clock cho logic delay, mock API và công cụ WorkManager test. Test dựa vào wall clock thật hoặc mạng di động có thể chậm và không ổn định trên CI.

## 25. Các lỗi thiết kế dễ gặp

### 25.1. Lấy queue từ ViewModel thay vì Room

Nếu Worker chỉ truy cập một singleton `MutableList` đang sống trong process, khi process được khởi động lại để chạy Worker, singleton mới không có các lệnh cũ. **Đây là lỗi cốt lõi mà bài học cần ngăn.**

### 25.2. Đặt toàn bộ payload trong InputData

InputData nhỏ và không thay thế outbox có query/transaction. Worker chỉ cần tham số định tuyến; nội dung mutation đọc lại từ Room.

### 25.3. Trả success ngay sau khi launch coroutine

WorkManager nghĩ đã xong, nhưng network đang chạy bên ngoài lifecycle. `doWork()` phải chờ các suspend call hoặc trả kết quả có chủ đích.

### 25.4. Dùng Result.retry() cho mọi lỗi

`401`, `403`, `409`, `412` và kết quả không rõ của POST có side effect không tự được chữa bằng retry. Phải xử lý theo contract.

### 25.5. Chỉ nhìn runAttemptCount để dừng mutation

Một mutation có thể trải qua nhiều WorkRequests; số attempt riêng trong Room phải được theo dõi nếu policy đặt giới hạn theo mutation.

### 25.6. Tạo WorkRequest mới cho mỗi mutation nhưng không bảo vệ thứ tự

Cùng note có CREATE/UPDATE/DELETE có thể chạy song song. WorkManager **không tự biết** thứ tự dependency; Room selection theo head là điều bắt buộc.

### 25.7. Xóa outbox trước API hoặc trước ACK

Dữ liệu có thể mất nếu app bị kill. Hãy chỉ dọn mutation sau ACK được xác minh và commit bền vững.

### 25.8. Không kiểm tra leaseId khi ACK

Response cũ có thể xóa row đã được Worker mới claim. Dùng CAS/transaction theo token và sequence.

### 25.9. Không có wake-up cho lệnh deferred

Worker trả `success` khi không có item ready, nhưng lệnh còn chờ `notBeforeMillis`; nếu không có scheduler/reconciliation, lệnh sẽ nằm mãi trong Room.

### 25.10. Nhầm constraints CONNECTED với API reachable

Có Internet theo hệ thống không chứng minh DNS, TLS, authentication hoặc backend vẫn hoạt động. Vẫn cần error classification.

### 25.11. Worker A gửi bằng credential của B

Sau khi đổi account, Worker phải xác minh đúng scope token; không dùng tài khoản foreground như “tài khoản mặc định” cho mọi mutation đã lưu.

### 25.12. Trả Result.success() nghĩa “mọi ghi chú đã đồng bộ”

`Result.success()` chỉ đánh dấu WorkRequest kết thúc. Một app có thể còn mutation deferred, blocked hoặc conflict. UI phải quan sát trạng thái Room, không quan sát WorkInfo rồi suy tất cả note đã ACK.

## 26. Ma trận nghiệm thu

| Mã | Đầu vào / hành động | Kỳ vọng |
| --- | --- | --- |
| W01 | User lưu offline | Room note + outbox trong một transaction |
| W02 | Kill app trước enqueue WorkManager | Outbox vẫn còn; recovery phát hiện |
| W03 | WorkManager chạy sau process recreation | Đọc mutation từ Room, không phụ thuộc ViewModel |
| W04 | A:N01 CREATE, UPDATE, DELETE | Chỉ seq kế sau ACK được gửi |
| W05 | A:N02 có candidate khi N01 deferred | N02 vẫn xử lý được |
| W06 | A:N01 và B:N01 | Worker A không đọc/sử dụng credential B |
| W07 | Hai Worker cùng claim | Một conditional UPDATE thành công |
| W08 | ACK đúng mutation/lease/sequence | Head tăng một đơn vị, chỉ row đó bị dọn |
| W09 | ACK seq 2 khi seq 3 pending | Local note vẫn dirty |
| W10 | Timeout sau server commit | Không tự nhận success; đối soát/idempotency |
| W11 | Lease hết hạn | Chuyển UNCERTAIN theo policy, không retry unsafe |
| W12 | API 401 | NEEDS_AUTH, không vòng retry vô hạn |
| W13 | API 409/412 | CONFLICT, không vượt lệnh |
| W14 | API 429 Retry-After 600 s | Lưu notBefore, không gửi trước hạn |
| W15 | WorkRequest hết retry budget | Mutation chưa ACK không mất |
| W16 | Enqueue mới ngay trước khi Worker success | Có cơ chế đánh thức lại ngoài KEEP |
| W17 | Worker bị cancel giữa HTTP | Không nuốt cancellation; recovery vẫn hoạt động |
| W18 | Room persistent file reopen | Queue và head còn nguyên |
| W19 | UI có cached local note nhưng offline | Hiển thị “Đã lưu trên thiết bị” |
| W20 | Worker success nhưng còn blocked row | UI không báo “Đã đồng bộ” |
| W21 | User logout hoặc đổi account | Không đọc/gửi outbox trái quyền |
| W22 | Refresh danh sách qua Paging | Không xóa mutation pending |
| W23 | Hilt Worker chạy khi Activity không tồn tại | Factory/DI khởi tạo được |
| W24 | Test large font/TalkBack | Trạng thái sync có text mô tả rõ |

**PASS** khi trạng thái **Room**, thứ tự **request thực sự gửi** và **ACK server** nhất quán. Một test chỉ kiểm tra WorkManager đã được enqueue không chứng minh dữ liệu của người dùng đã đồng bộ an toàn.

## 27. Bài thực hành: CoroutineWorker xử lý ba lệnh và một lệnh độc lập

### 27.1. Dữ kiện

Ứng dụng **Notes Offline** có các mutation **đã được lưu bền vững trong Room**, tất cả thuộc schema phần 6.

| Account | Note | Seq | Mutation ID | Loại | Payload snapshot | State |
| --- | --- | ---: | --- | --- | --- | --- |
| A | N01 | 1 | `m-101` | CREATE | “Kotlin” | PENDING |
| A | N01 | 2 | `m-102` | UPDATE | “Compose” | PENDING |
| A | N01 | 3 | `m-103` | DELETE | Xóa N01 | PENDING |
| A | N02 | 1 | `m-201` | UPDATE | “Room v2” | PENDING |
| B | N01 | 1 | `m-301` | UPDATE | “B riêng” | PENDING |

Đầu hàng đợi ban đầu:

```text
Head(A,N01): lastAllocated=3; lastAcked=0
Head(A,N02): lastAllocated=1; lastAcked=0
Head(B,N01): lastAllocated=1; lastAcked=0
```

Giả định:

- Worker A được phép dùng credential A; Worker B dùng credential B.
- Server hỗ trợ idempotency **được xác minh** theo mutation ID và snapshot payload của tất cả mutation trong phần thực hành.
- Trong phần A, không tạo mutation mới, không gộp lệnh.
- Clock test là **milliseconds tuyệt đối**; `nowMillis = 1_000` lúc bắt đầu.
- Outbox selection dùng `lastAckedSequence + 1`, PENDING và `notBeforeMillis <= nowMillis`.
- `maxCommandsPerPass` đủ để xử lý mọi candidate sẵn sàng trong các bước cho trước.

### 27.2. Phần A: chuỗi xử lý tuần tự của Worker A

1. Tại `nowMillis=1_000`, Worker A claim m-101 và API trả ACK thành công.
2. Worker A claim m-102. Server **đã commit UPDATE** nhưng response bị mất. Client nhận timeout, **chưa ghi ACK**.
3. Vì server có idempotency contract, policy cho phép replay **cùng m-102** và persist `state=PENDING`, `notBeforeMillis=6_000`. (Giả định các bước đối soát/cấu hình replay an toàn đã được kiểm chứng.)
4. Tại `nowMillis=2_000`, Worker A tìm mutation eligible khác.
5. Worker A gửi m-201 thuộc N02 và nhận ACK.
6. Tại `nowMillis=6_000`, Worker A gửi lại m-102 **cùng mutationId, cùng snapshot payload**; server trả lại ACK cho mutation đã xử lý.
7. Worker A commit ACK m-102 rồi claim/gửi m-103; server ACK DELETE.

### 27.3. Phần B: tình huống độc lập

Bắt đầu lại **từ trạng thái đầu phần 27.1**, **không dùng kết quả phần A**:

1. Worker A claim m-101 nhưng server trả `401` vì credential A hết hiệu lực.
2. User chưa thể đăng nhập lại A.
3. Worker B có credential B hợp lệ và được lên lịch xử lý B:N01.
4. WorkRequest của Worker A kết thúc sau khi lưu state NEEDS_AUTH cho m-101.

### 27.4. Phần C: tình huống lỗi scheduling độc lập

Bắt đầu với một Worker A đang RUNNING và queue vừa được xử lý hết candidate:

1. Worker đọc `findNextEligible() == null`.
2. User tạo thêm một mutation A:N03, lưu Room transaction thành công.
3. Scheduler gọi `enqueueUniqueWork(KEEP)` cùng tên với Worker A.
4. Worker A trả `Result.success()` ngay sau đó.

### 27.5. Câu hỏi

1. Vì sao WorkRequest không cần mang toàn bộ payload của năm mutation?
2. Ở trạng thái đầu phần A, Worker A được phép claim những mutation nào? Vì sao m-102/m-103 chưa eligible?
3. Sau bước A1, head A:N01 có giá trị `lastAckedSequence` nào?
4. Sau timeout ở A2, có được gửi m-103 không? Server đã commit m-102 thì client có được tự ghi ACK không?
5. Tại `now=2_000`, mutation nào của A được phép tiến? M-102 đã đến hạn chưa?
6. Ở `now=6_000`, Worker retry m-102 dùng mutationId và payload nào?
7. Sau A7, head A:N01 và A:N02 có lastAckedSequence nào? Trạng thái nghiệp vụ cuối của A:N01 trên server là gì?
8. Nếu ACK của m-102 về nhưng user đã thêm seq 4 của N01, có được đánh dấu N01 Synced không?
9. Trong phần B, m-102/m-103 của A có được chạy không? Worker A có thể dùng token B để gửi m-201 không?
10. Worker B có thể gửi m-301 không? Vì sao cùng `noteId=N01` không có nghĩa chung lane?
11. Sau phần B, `Result.success()` của Worker A có chứng minh A:N01 đã đồng bộ không?
12. Trong phần C, `ExistingWorkPolicy.KEEP` có bảo đảm mutation mới được chạy không? Cần chiến lược nào để khôi phục liveness?
13. Nếu WorkManager chạy trước `notBeforeMillis` vì một lịch khác, tầng nào phải chặn HTTP?
14. Nếu server không hỗ trợ idempotency hoặc endpoint đối soát, có được tự gửi lại m-102 sau timeout không?
15. Viết ít nhất sáu test DAO/engine/Worker để xác minh các kết quả trên.
16. Nêu khác nhau giữa `runAttemptCount` và `OutboxEntity.attemptCount` trong trường hợp một Worker gửi nhiều mutation.

### 27.6. Tự đối chiếu

<details>
<summary>Đáp án tham khảo và giải thích</summary>

**1.** WorkRequest chỉ cần tham số điều phối như accountId. Mutation, payload và thứ tự được lưu trong Room; khi WorkManager chạy sau process recreation, nó đọc nguồn bền vững mới nhất. `InputData` nhỏ và không phải database nghiệp vụ.

**2.** Worker A có thể chọn candidate `m-101 (A,N01,seq1)` hoặc `m-201 (A,N02,seq1)`. M-102 và m-103 chưa được chọn vì A:N01 `lastAcked=0`; m-301 thuộc B.

**3.** Sau ACK m-101, `Head(A,N01).lastAckedSequence=1`; `lastAllocatedSequence=3`.

**4.** Chưa được gửi m-103 vì m-102 **chưa có ACK bền vững ở client**. Việc client biết một request timeout không cung cấp bằng chứng đủ để tự ghi ACK; nếu đã biết server commit qua endpoint đối soát trả xác nhận hợp lệ, khi đó mới commit ACK.

**5.** M-102 có `notBeforeMillis=6_000` nên tại 2.000 ms chưa eligible. M-201 thuộc A:N02 độc lập và vẫn có thể gửi.

**6.** Gửi lại **m-102**, với snapshot UPDATE “Compose” và cùng mutation ID; không sinh UUID khác hay thay payload thành DELETE. Server idempotency xử lý duplicate attempt.

**7.** `Head(A,N01).lastAckedSequence=3`; `Head(A,N02).lastAckedSequence=1`. Kết quả nghiệp vụ A:N01 là **đã bị xóa**, vì CREATE → UPDATE → DELETE đều ACK. Tombstone local được dọn theo chính sách sau ACK DELETE.

**8.** Không. Nếu có seq4 chưa ACK, local dirty vẫn true và UI không được báo Synced.

**9.** M-102/m-103 chưa được gửi vì CREATE seq1 của A:N01 chưa ACK. Worker A không thể dùng token B để gửi m-201 thuộc A:N02, dù N02 độc lập với N01. Nếu toàn bộ account A thiếu auth, mọi lệnh A cần auth hợp lệ trước khi gửi.

**10.** Worker B có thể gửi m-301 khi credential B hợp lệ. `(A,N01)` và `(B,N01)` là hai lane khác nhau nhờ accountId.

**11.** Không. `Result.success()` chỉ nói lượt WorkRequest hiện tại không tiếp tục retry tự động; m-101 đang NEEDS_AUTH, các lệnh sau cùng note vẫn pending. UI phải đọc Room và báo cần đăng nhập.

**12.** Không bảo đảm. KEEP có thể bỏ WorkRequest mới khi work cũ còn RUNNING, rồi work cũ kết thúc. Cần cơ chế đánh thức/reconciliation bền vững hoặc scheduler state/chuỗi công việc phù hợp để mutation A:N03 không bị bỏ lại.

**13.** Query Room `findNextEligible` (hoặc kiểm tra eligibility tương đương trong transaction claim) phải chặn mutation chưa đến `notBeforeMillis`. WorkManager scheduling không thay quy tắc nghiệp vụ.

**14.** Không. Timeout có thể xảy ra sau khi server đã commit. Không có contract chống trùng/đối soát thì cần giữ `UNCERTAIN` và xử lý kết quả không rõ, không tự retry mù.

**15.** Ví dụ test: transaction ghi note+outbox; chọn next seq theo head; N02 tiến khi N01 defer; claim hai Worker chỉ một thắng; ACK cũ không clear dirty mới; timeout sau commit vẫn giữ mutation và idempotent retry; đổi account không dùng token sai; process death/reopen Room file; scheduler KEEP race và deferred wake-up.

**16.** `runAttemptCount` là số lần WorkManager chạy lại một WorkRequest; một work có thể chứa nhiều lệnh. `attemptCount` trong Room theo từng mutation và sống qua nhiều WorkRequests, cần để giới hạn retry đúng nghiệp vụ.

</details>

## 28. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Lưu outbox trong ViewModel singleton | Process death làm mất mutation | Ghi Room trước khi schedule |
| Đặt toàn bộ queue vào InputData | Giới hạn size, snapshot cũ, không có transaction | InputData chỉ định tuyến, queue ở Room |
| Tạo WorkRequest trước khi insert Room | Worker chạy thấy queue rỗng | Transaction local xong mới enqueue |
| Nghĩ enqueue thành công = server ACK | UI báo đã sync sai | State từ outbox/head/ACK |
| Một Worker cho một mutation nhưng không kiểm soát order | CREATE/UPDATE/DELETE chạy đảo | Chọn seq=lastAcked+1 |
| Gửi mọi row có state PENDING | Bỏ qua notBefore/sequence | Query eligible có đủ điều kiện |
| Chỉ SELECT mà không claim | Hai Worker gửi trùng | CAS UPDATE + lease |
| Lease hết hạn -> xóa row | Có thể mất mutation đã gửi hoặc chưa ACK | Quarantine/đối soát |
| Lease hết hạn -> tự retry unsafe | Side effect có thể bị lặp | Server idempotency/reconciliation |
| Bắt IOException rồi retry mọi POST | Timeout không chứng minh chưa commit | Phân loại replay safety |
| Ghi ACK không kiểm tra mutationId/leaseId | ACK muộn ghi đè trạng thái mới | Transaction ACK có validation |
| ACK seq 2 đánh dấu note sạch khi seq 3 pending | Mất trạng thái bản sửa mới | So head.lastAllocated với ACK seq |
| Worker trả success sau GlobalScope.launch | WorkRequest xong trong khi request đang chạy | Await suspend API trong doWork |
| Nuốt CancellationException | Worker vẫn làm sau khi bị dừng | Propagate cancellation |
| Gọi API trong Room transaction | Lock kéo dài, ảnh hưởng toàn app | Claim → HTTP → ACK transaction ngắn |
| Result.retry cho 401/403/409 | Retry vô ích, tốn pin | Auth/conflict flow riêng |
| Dùng runAttemptCount thay attempt per mutation | Một lệnh bị retry không kiểm soát | Count trong Room |
| Chỉ dùng KEEP cho liveness | Bỏ lỡ mutation mới gần lúc Worker kết thúc | Durable scheduling/reconciliation |
| Rút Retry-After dài xuống delay nhỏ | Vi phạm server minimum | Persist notBefore, chặn trong DAO |
| Worker A dùng token B sau account switch | Rò dữ liệu giữa account | Credential scoped theo mutation/account |
| Không có migration cho schema outbox | Mất cache/lệnh khi nâng version | Room migration và test |
| WorkInfo SUCCEEDED => tất cả note Synced | UI nói sai khi còn blocked/deferred | Quan sát trạng thái Room |
| Test chỉ fake list | Không kiểm tra SQL/transactions | Room in-memory instrumentation |
| Test chỉ in-memory mà tuyên bố qua process death | Không kiểm chứng persisted file | Room file-backed reopen test |

## 29. Checklist trước khi phát hành

- [ ] Có quy tắc **Room là nguồn mutation bền vững**; không dùng RAM làm queue duy nhất.
- [ ] `CoroutineWorker` chỉ lấy tham số nhỏ từ InputData và đọc queue từ Room.
- [ ] Có schema note, outbox, sequence/head và migration phù hợp.
- [ ] Ghi local note + mutation + sequence trong Room transaction.
- [ ] Cơ chế schedule xảy ra sau commit và có recovery khi schedule thất bại.
- [ ] Lệnh same-note có sequence và không vượt lastAckedSequence.
- [ ] Lệnh khác note/account được tách lane đúng quyền.
- [ ] Payload snapshot và mutationId không đổi khi retry.
- [ ] Server có idempotency/đối soát cho thao tác replay, không tin header tự tạo.
- [ ] DAO query đúng account, state, next sequence và notBeforeMillis.
- [ ] Claim nguyên tử với lease; Worker mất claim không gửi HTTP.
- [ ] Không gọi mạng trong Room transaction.
- [ ] ACK được commit trong transaction, kiểm tra mutation ID, lease ID, sequence và server contract.
- [ ] ACK cũ không đánh dấu bản sửa mới là đã đồng bộ.
- [ ] DELETE dùng tombstone cho tới ACK và cleanup theo policy.
- [ ] Process death giữ mutation và có recovery cho IN_FLIGHT.
- [ ] Lease hết hạn không bị coi là server chắc chắn chưa làm gì.
- [ ] Coroutine cancellation không bị nuốt; không dùng GlobalScope trong doWork.
- [ ] HiltWorkerFactory/custom WorkerFactory đã được cấu hình và test khởi tạo background.
- [ ] WorkManager constraints phù hợp nhưng không bị coi là bảo đảm API reachable.
- [ ] Unique work policy đã được xem xét với race khi Worker vừa kết thúc.
- [ ] Có durable wake-up/reconciliation cho mutation mới hoặc deferred.
- [ ] Retry budget theo mutation và theo WorkRequest được tách bạch.
- [ ] 429/503/Retry-After có delay phù hợp, chặn trước khi gửi.
- [ ] 401/403/409/412/UNCERTAIN có state riêng và đường xử lý.
- [ ] Worker không dùng credential sai khi logout/đổi account.
- [ ] UI chỉ báo Synced sau khi xác nhận ACK tất cả thay đổi có liên quan.
- [ ] Test Room in-memory cho transaction, query eligible, claim và ACK.
- [ ] Test Room file-backed reopen để chứng minh persistence.
- [ ] Test fake server commit rồi mất response, same mutation replay.
- [ ] Test WorkManager runner/constraints/Result mapping bằng work-testing.
- [ ] Test thiết bị offline/online, process recreation, app background, auth hết hạn và font lớn.
- [ ] Không log token hoặc payload ghi chú nhạy cảm.
- [ ] Đã xem xét time budget, giới hạn số lệnh mỗi pass, đo pin/băng thông trước Google Play.

## 30. Tài liệu tham khảo chính thức

- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): InputData, constraints, backoff và unique work.
- [Android Developers — Threading in WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/threading): Worker và coroutine.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker): `doWork()`, `Result`, cơ chế dừng.
- [Android Developers — WorkManager integration with Hilt](https://developer.android.com/training/dependency-injection/hilt-jetpack): tiêm dependency cho Worker.
- [Android Developers — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): work-testing và TestDriver.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO, entity, Flow và database.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): cập nhật nhiều bảng nguyên tử.
- [Android Developers — Test Room database](https://developer.android.com/training/data-storage/room/testing-db): Room in-memory/file-backed tests.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): outbox, nguồn sự thật local và đồng bộ.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): Repository, ViewModel và UI state.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state-driven UI.
- [Kotlin Coroutines — Cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): `CancellationException` và structured concurrency.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): idempotent methods, HTTP status và `Retry-After`.

**Ghi nhớ:** Viết `CoroutineWorker` không có nghĩa đẩy danh sách lệnh vào `doWork()` hoặc `InputData`. Hãy lưu mọi thao tác trong **Room outbox trước**, dùng **WorkManager** đánh thức Worker khi phù hợp, và để Worker **claim đúng mutation tiếp theo**, gửi snapshot ổn định, rồi **ACK/defer/block trong Room**. Lệnh chưa ACK phải tồn tại qua offline, process death và retry; lệnh sau cùng ghi chú không được vượt lệnh trước. Chỉ cho Compose hiển thị **“Đã đồng bộ”** khi tất cả mutation liên quan thực sự được server xác nhận, không phải chỉ vì một WorkRequest đã trả `Result.success()`.

