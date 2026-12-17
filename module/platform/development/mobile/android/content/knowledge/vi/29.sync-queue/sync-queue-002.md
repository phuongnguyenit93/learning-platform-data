# Chọn thứ tự gửi khi nhiều lệnh tác động cùng ghi chú

Một ứng dụng ghi chú Android theo mô hình **offline-first** cho phép người dùng tạo, sửa và xóa ghi chú ngay cả khi không có mạng. Mỗi thao tác được lưu trong **Room** rồi **WorkManager** gửi lên server khi có thể. Vấn đề xuất hiện khi người dùng thực hiện nhiều thay đổi liên tiếp lên **cùng một ghi chú**: nếu gửi sai thứ tự, server có thể lưu phiên bản cũ, tạo lại ghi chú đã xóa hoặc trả lỗi vì đối tượng chưa được tạo.

Bài **“Chọn thứ tự gửi khi nhiều lệnh tác động cùng ghi chú”** thuộc chương **Hàng đợi đồng bộ** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Chúng ta thiết kế hàng đợi lệnh bằng **Kotlin**, **Room**, **WorkManager**, **ViewModel/StateFlow** và **Jetpack Compose**. Trọng tâm là xác định **quan hệ phụ thuộc giữa các lệnh**, cấp **sequence** bền vững theo từng ghi chú, bảo đảm **lệnh sau không vượt lệnh trước**, đồng thời cho phép đồng bộ các ghi chú không phụ thuộc nhau.

> **Nguyên tắc:** Với cùng một ghi chú, chỉ gửi lệnh thứ `n+1` sau khi lệnh thứ `n` đã được server xác nhận hoặc được giải quyết theo một quy tắc tương đương có chứng cứ. Với các ghi chú khác nhau, có thể xử lý độc lập nếu không tồn tại ràng buộc nghiệp vụ chung. **Room transaction bảo vệ hàng đợi cục bộ; idempotency, revision và hợp đồng server bảo vệ kết quả từ xa.**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **FIFO toàn cục** và **FIFO theo ghi chú** là hai chính sách khác nhau.
2. Xác định thứ tự nhân quả giữa `CREATE`, `UPDATE`, `DELETE` và thay đổi metadata của cùng note.
3. Phân biệt thứ tự **người dùng tạo lệnh**, **Worker bắt đầu gửi**, **server commit** và **client nhận ACK**.
4. Thiết kế Room outbox có `accountId`, `noteId`, `sequence`, `mutationId` và payload **bất biến**.
5. Cấp sequence và ghi local note + outbox trong **một Room transaction**.
6. Chỉ chọn lệnh có sequence kế tiếp sau **ACK liên tục gần nhất** của ghi chú đó.
7. Không cho phép một lệnh `DELETE` vượt một lệnh `UPDATE` đang chờ/đang gửi.
8. Phân biệt lỗi tạm thời, kết quả không rõ, lỗi xác thực và xung đột dữ liệu.
9. Dùng lease/claim để tránh hai Worker cùng gửi một mutation, và phục hồi sau process death.
10. Dùng idempotency key và version/ETag để đối soát lần gửi bị timeout.
11. Biết khi nào có thể **gộp lệnh chưa gửi**, và khi nào tuyệt đối không được gộp.
12. Tách đồng bộ lệnh khỏi việc phân trang dữ liệu với Paging/RemoteMediator.
13. Kiểm thử thứ tự gửi bằng fake transport và Room in-memory.
14. Hiển thị trạng thái đồng bộ trung thực trong Compose qua ViewModel và Flow.

## 2. Tình huống: người dùng sửa một ghi chú ba lần khi offline

Giả sử người dùng đang đăng nhập **tài khoản A**. Họ tạo ghi chú có `noteId = "N01"` và thực hiện ba hành động:

| Thời điểm logic | Lệnh | Dữ liệu | Mutation ID |
| --- | --- | --- | --- |
| `t1` | `CREATE(A,N01)` | Tiêu đề “Học Kotlin” | `m-101` |
| `t2` | `UPDATE(A,N01)` | Đổi thành “Học Compose” | `m-102` |
| `t3` | `DELETE(A,N01)` | Xóa ghi chú | `m-103` |

Các thao tác đều được **ghi vào Room thành công** dù mạng đang offline.

**Thứ tự đúng:**

```text
A / N01:
  seq=1  CREATE  m-101  (Học Kotlin)
  seq=2  UPDATE  m-102  (Học Compose)
  seq=3  DELETE  m-103  (xóa)

   CREATE ACK
       ↓
   UPDATE ACK
       ↓
   DELETE ACK
```

Nếu `DELETE` được server thực hiện trước `CREATE`, server có thể trả 404 rồi sau đó CREATE lại ghi chú mà người dùng tưởng đã xóa. Nếu `UPDATE` về muộn sau `DELETE`, server có thể tạo lại dữ liệu hoặc báo lỗi tùy API. **Không thể suy thứ tự server commit chỉ từ thời điểm app gọi các coroutine.**

### 2.1. Một ghi chú khác không nhất thiết phải đợi

Trong khi N01 có UPDATE đang chờ, người dùng cũng sửa `(A,N02)`:

```text
(A,N01): CREATE ── ACK ── UPDATE ── ACK ── DELETE
(A,N02):           UPDATE ──────────── ACK
```

`UPDATE(A,N02)` không cần đợi `UPDATE(A,N01)` nếu hai ghi chú độc lập. Chặn toàn bộ hàng đợi vì N01 đang lỗi sẽ khiến một ghi chú lỗi làm tất cả ghi chú khác không đồng bộ được.

**Điều kiện:** Nếu nghiệp vụ có phụ thuộc chéo, chẳng hạn “tạo notebook trước rồi mới tạo note nằm trong notebook”, phải bổ sung dependency giữa các đối tượng. “Độc lập” phải do mô hình dữ liệu xác nhận, không chỉ do `noteId` khác nhau.

### 2.2. Có thêm tài khoản B

Giả sử B cũng có ghi chú `N01`. Hai khóa:

```text
(A, N01)
(B, N01)
```

là **hai hàng đợi độc lập**. Không được dùng một sequence cho mọi ghi chú tên N01, hoặc gửi mutation A bằng token B khi người dùng vừa đổi tài khoản.

## 3. Vì sao “gửi song song để nhanh hơn” có thể sai?

Phản ví dụ:

```kotlin
// PHẢN VÍ DỤ: ba request cùng note được chạy đồng thời.
coroutineScope {
    launch { api.createNote(createPayload) }
    launch { api.updateNote("N01", updatePayload) }
    launch { api.deleteNote("N01") }
}
```

`launch` tạo ba coroutine nhưng **không bảo đảm** server nhận, xử lý hoặc commit theo thứ tự trong source code. Thời gian mạng khác nhau:

```mermaid
sequenceDiagram
    participant App as Android Sync
    participant Server as API Server
    App->>Server: CREATE(N01) [m-101]
    App->>Server: UPDATE(N01) [m-102]
    App->>Server: DELETE(N01) [m-103]
    Server-->>App: DELETE: 404 (note chưa được tạo)
    Server->>Server: CREATE commit
    Server-->>App: CREATE: 201
    Server->>Server: UPDATE commit
    Server-->>App: UPDATE: 200
    Note over Server: Sai: N01 còn tồn tại dù user đã xóa
```

Đây là tình huống **có thể xảy ra**, không phải một cam kết rằng mọi server sẽ trả đúng status như sơ đồ. API có thể xử lý xóa-tồn tại khác nhau. Điểm cần nhớ là **client gửi gần như đồng thời không tạo ràng buộc nhân quả**.

### 3.1. “Đợi coroutine hoàn thành” cũng chưa đủ khi lỗi

Nếu client gửi CREATE rồi gặp timeout, có thể server **đã tạo** ghi chú nhưng response thất lạc. Gửi UPDATE tiếp khi không biết CREATE đã commit chưa có thể tạo lỗi khác. Vì vậy **điểm cho phép lệnh sau chạy** không chỉ là “coroutine trước đã kết thúc”; đó phải là **ACK đúng mutation** hoặc **kết quả đã được đối soát hợp lệ**.

### 3.2. Distinguish bốn mốc thời gian

| Mốc | Ý nghĩa | Có đủ để mở lệnh sau? |
| --- | --- | --- |
| Lệnh được người dùng tạo | Ghi vào local Room/outbox | **Chưa.** |
| Worker bắt đầu gửi | Request được chuyển tới HTTP client | **Chưa.** |
| Server thực hiện side effect | Có thể đã commit, nhưng client chưa biết | **Chưa**, nếu chưa xác minh. |
| Client xác minh ACK đúng mutation | Có thể cập nhật cursor ACK trong Room | **Có**, theo hợp đồng server và version. |

**ACK** trong bài là xác nhận nghiệp vụ của server cho đúng mutation, không chỉ là “không ném exception”. Nếu API trả `202 Accepted` mà công việc còn đang xử lý, cần tiếp tục truy vấn/trông chờ trạng thái hoàn tất theo contract trước khi coi lệnh đã ACK.

## 4. FIFO toàn cục, FIFO theo ghi chú và thứ tự phụ thuộc

### 4.1. FIFO toàn cục

```text
m-101 (A,N01) → m-102 (A,N01) → m-201 (A,N02) → m-103 (A,N01)
```

Một Worker chỉ gửi lệnh tiếp theo khi lệnh trước đó ACK. Cách này đơn giản nhưng **khả năng thông qua kém**: N01 bị lỗi kéo theo N02 bị chặn, dù hai note độc lập.

### 4.2. FIFO theo từng ghi chú (*per-note FIFO*)

```text
(A,N01): m-101 → m-102 → m-103
(A,N02): m-201 → m-202
(B,N01): m-301 → m-302
```

Cần đảm bảo **thứ tự trong từng lane**, nhưng các lane khác nhau có thể cùng tiến hành. Khóa lane:

\[
\mathrm{LaneKey} = (\mathrm{accountId},\mathrm{noteId})
\]

Trong sản phẩm có nhiều workspace hoặc user theo tổ chức, khóa có thể còn chứa `tenantId`/`workspaceId` nếu định danh và ràng buộc nghiệp vụ yêu cầu.

### 4.3. Dependency graph khi có lệnh chéo đối tượng

Nếu note được tạo trong notebook mới:

```mermaid
flowchart TD
    A[CREATE notebook B01] --> B[CREATE note N01 thuộc B01]
    B --> C[UPDATE note N01]
    C --> D[DELETE note N01]
    E[UPDATE note N02 độc lập]
```

Cần một **quan hệ phụ thuộc** giữa lệnh trên notebook và note, không chỉ FIFO theo note. Có thể mô hình hóa `dependsOnMutationId` hoặc một dependency graph rõ ràng.

**Giới hạn bài:** Mã triển khai chính giả định **các note độc lập**, và server cho phép gửi lệnh theo thứ tự từng note. Những phụ thuộc chéo được thảo luận như phần mở rộng, không lén coi chúng đã được giải quyết bằng query cơ bản.

## 5. Các bất biến cần giữ trong mọi lần đồng bộ

Ta đặt các bất biến để code và test đều có tiêu chí rõ.

1. **I1 — Local persistence:** Một thao tác người dùng đã được chấp nhận cục bộ phải có ghi chú/bản nháp phù hợp **và** mutation trong outbox được ghi nguyên tử khi nghiệp vụ yêu cầu đồng bộ.
2. **I2 — Stable identity:** Một mutation có `mutationId` bất biến và payload snapshot bất biến sau khi đã đủ điều kiện gửi.
3. **I3 — Monotonic order:** Mỗi lane có sequence `1,2,3,...` được cấp **bền vững**; sequence mới lớn hơn sequence đã cấp trước.
4. **I4 — Contiguous ACK:** `lastAckedSequence` chỉ tăng khi đã xác nhận đúng lệnh kế tiếp, không nhảy từ 1 sang 3 bỏ qua 2.
5. **I5 — One active command per lane:** Tại một thời điểm, không cho hai mutation chưa ACK của cùng note tự do gửi song song.
6. **I6 — Isolation:** `(A,N01)` không bao giờ lấy mutation/cache hoặc credential của `(B,N01)`.
7. **I7 — No silent loss:** Retry/hủy Worker không xóa hoặc thay payload mutation đang có kết quả chưa rõ.
8. **I8 — No stale ACK overwrite:** ACK của phiên bản cũ không đánh dấu bản sửa mới là đã đồng bộ.
9. **I9 — Progress:** Nếu N01 bị chặn, các lane độc lập khác vẫn được phép tiến khi đủ điều kiện.
10. **I10 — Recovery:** Khi process chết sau server commit nhưng trước Room ACK, hệ thống có cách thử lại **an toàn** hoặc đối soát kết quả.

Phần sau sẽ thiết kế Room schema và Worker để tiến gần các bất biến này.

## 6. Chọn biểu diễn lệnh: intent, snapshot và version

Không nên lưu mỗi chuỗi `"SAVE"` rồi khi Worker chạy lại mới lấy **nội dung hiện tại** trong màn hình. Nếu người dùng đã sửa tiếp, lệnh cũ sẽ bị thay payload, phá thứ tự.

### 6.1. Payload snapshot theo thời điểm tạo mutation

Ví dụ:

```text
m-101 / seq 1 / CREATE:
  {"title":"Học Kotlin","body":"Bản 1"}

m-102 / seq 2 / UPDATE:
  {"title":"Học Compose","body":"Bản 2"}

m-103 / seq 3 / DELETE:
  {"noteId":"N01"}
```

Các snapshot này không đổi sau khi được ghi. Nếu Worker thất bại và thử lại m-102, **vẫn gửi bản 2**, không tự thay bằng một bản 3 được sửa sau đó rồi giữ mutation ID cũ.

### 6.2. Những trường quan trọng

| Trường | Vai trò |
| --- | --- |
| `accountId` | Phạm vi tài khoản/credential. |
| `noteId` | Khóa ghi chú **ổn định tại client**. |
| `sequence` | Thứ tự tăng trong **cùng lane**. |
| `mutationId` | Định danh thao tác logic, dùng làm idempotency key nếu server hỗ trợ. |
| `kind` | `CREATE`, `UPDATE` hoặc `DELETE`. |
| `payloadJson` | Snapshot đã chuẩn hóa, không thay khi retry. |
| `state` | `PENDING`, `IN_FLIGHT`, `BLOCKED`... |
| `notBeforeMillis` | Không được gửi trước thời điểm hợp lệ theo retry policy. |
| `leaseId` / `leaseUntilMillis` | Quyền đang xử lý tạm thời để phục hồi Worker. |
| `lastAckedSequence` | Con trỏ ACK liên tục theo note. |
| `serverRevision` | Phiên bản server đã biết, để kiểm tra xung đột. |

### 6.3. Mutation ID và sequence khác nhau

`sequence` trả lời “mutation này đứng thứ mấy trong lane?”. `mutationId` trả lời “đây là **cùng** một thao tác logic khi thử lại hay không?”.

```text
(A,N01) seq 2, mutationId m-102
Retry lần 1 -> mutationId vẫn m-102
Retry lần 2 -> mutationId vẫn m-102
```

Không sinh mutation ID mới sau timeout. Nếu server **không hỗ trợ** hợp đồng idempotency hoặc endpoint tra cứu kết quả theo client mutation ID, **không thể hứa exactly-once effect** chỉ bằng sequence trong Room.

## 7. Phân biệt lệnh CREATE, UPDATE và DELETE

### 7.1. CREATE phải được xác nhận trước UPDATE

Một ghi chú mới có thể chưa có remote ID. Có hai kiểu hợp đồng API:

- **Client-generated ID:** server chấp nhận `N01` là ID chuẩn, dùng cùng ID khi tạo và cập nhật.
- **Server-generated ID:** CREATE trả `remoteId`, các lệnh UPDATE/DELETE phía sau phải đợi và dùng mapping đó.

Ở kiểu thứ hai, không thể gửi UPDATE trước ACK CREATE vì chưa biết `remoteId`.

### 7.2. UPDATE phải tôn trọng server revision

Giả sử CREATE ACK trả `serverRevision = 1`. Khi gửi UPDATE seq 2, client có thể dùng `If-Match`/ETag hoặc `expectedRevision=1`. Nếu thành công, server trả revision 2. Nếu server có thay đổi từ một thiết bị khác, API có thể trả `409` hoặc `412`. Khi đó:

- Không gửi DELETE seq 3 tiếp một cách mù quáng.
- Đối soát/giải quyết conflict theo chính sách.
- Chỉ mở seq 3 khi seq 2 đã được xác nhận hoặc được giải quyết bằng một biến đổi có chứng cứ.

**Lưu ý:** `sequence` do một thiết bị cấp **không thay thế** version do server quản lý. Hai thiết bị cùng sửa một note có thể có các sequence nội bộ trùng nhau.

### 7.3. DELETE là một lệnh có thứ tự, không phải một câu xóa cục bộ

Khi người dùng xóa note offline:

- UI có thể ẩn note ngay để đáp ứng trải nghiệm.
- Room ghi một **tombstone/flag deletedLocally** và một mutation DELETE.
- Không xóa mất thông tin giúp Worker biết cần xóa trên server.
- Khi DELETE được ACK và không còn phụ thuộc, mới dọn tombstone/outbox theo chính sách.

**Không dùng `DELETE FROM notes` rồi quên ghi outbox**, vì sau process death hệ thống có thể không còn biết phải gửi thao tác xóa.

## 8. Mô hình Room: ghi chú, đầu hàng đợi và các mutation

Ví dụ tập trung vào một ứng dụng ghi chú local-first, có một database Room. Mỗi account có thể có cùng noteId; mọi khóa đều dùng `accountId + noteId`.

### 8.1. Entity ghi chú cục bộ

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

`dirty` chỉ báo có thay đổi local chưa được server xác nhận đầy đủ. `localRevision` tăng theo chỉnh sửa người dùng. Đây là model nhỏ để dạy sequence; sản phẩm thật có thể cần thêm `createdAt`, remote ID, server revision và xung đột nội dung.

### 8.2. Entity con trỏ ACK cho mỗi lane

```kotlin
@Entity(
    tableName = "note_queue_heads",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteQueueHeadEntity(
    val accountId: String,
    val noteId: String,
    val lastAllocatedSequence: Long,
    val lastAckedSequence: Long,
    val serverRevision: Long?,
    val remoteId: String?
)
```

Hai số thứ tự có ý nghĩa khác nhau:

- `lastAllocatedSequence`: sequence lớn nhất **đã cấp** cho note.
- `lastAckedSequence`: sequence lớn nhất **đã xác nhận liên tục** từ 1.

Với queue `1 ACK, 2 PENDING, 3 PENDING`:

```text
lastAllocatedSequence = 3
lastAckedSequence     = 1
next eligible        = 2
```

Không nhảy `lastAckedSequence = 3` chỉ vì lệnh 3 được ưu tiên bởi UI. Một sequence chưa ACK là một **dependency chưa được giải quyết**.

### 8.3. Entity outbox

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "note_outbox",
    primaryKeys = [
        "accountId",
        "noteId",
        "sequence"
    ],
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
data class NoteMutationEntity(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val kind: String,
    val payloadJson: String,
    val createdAtMillis: Long,
    val notBeforeMillis: Long = 0L,
    val attempts: Int = 0,
    val state: String = "PENDING",
    val leaseId: String? = null,
    val leaseUntilMillis: Long = 0L
)
```

**Trong production**, nên dùng enum với Room TypeConverter hoặc một ràng buộc schema cho `kind/state`, giới hạn độ lớn payload, bảo vệ dữ liệu nhạy cảm và thêm index theo truy vấn thực tế. Ở đây dùng chuỗi để nhìn được điều kiện SQL của bài học.

`mutationId` được xem là duy nhất trong database thiết bị. Nếu backend scoped idempotency key theo account/endpoint, phải tuân hợp đồng đó dù ID được sinh toàn cục bằng UUID.

### 8.4. Một database sở hữu cả ba bảng

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        LocalNoteEntity::class,
        NoteQueueHeadEntity::class,
        NoteMutationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun localNoteDao(): LocalNoteDao
    abstract fun queueHeadDao(): NoteQueueHeadDao
    abstract fun noteOutboxDao(): NoteOutboxDao
}
```

`version = 1` là **schema ví dụ tạo mới**. Nếu ứng dụng đã phát hành, phải làm migration theo database thật; không dùng destructive migration để xóa queue chưa đồng bộ.

## 9. DAO: các thao tác cốt lõi

### 9.1. Local note DAO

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
        "SELECT * FROM local_notes " +
        "WHERE accountId = :accountId " +
        "AND deletedLocally = 0 " +
        "ORDER BY noteId ASC"
    )
    fun observeVisibleNotes(
        accountId: String
    ): Flow<List<LocalNoteEntity>>

    @Query(
        "UPDATE local_notes SET dirty = 0 " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun markClean(
        accountId: String,
        noteId: String
    ): Int
}
```

`markClean` **chỉ được gọi sau khi kiểm tra trong transaction rằng không còn mutation mới hơn đang pending**. Nếu ACK seq 2 về nhưng seq 3 đã được tạo, không đánh dấu note sạch.

### 9.2. Head DAO

```kotlin
@Dao
interface NoteQueueHeadDao {
    @Query(
        "SELECT * FROM note_queue_heads " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteQueueHeadEntity?

    @Upsert
    suspend fun upsert(head: NoteQueueHeadEntity)
}
```

### 9.3. Outbox DAO: thêm và xem lệnh

```kotlin
import androidx.room.Insert

@Dao
interface NoteOutboxDao {
    @Insert
    suspend fun insert(command: NoteMutationEntity)

    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "ORDER BY sequence ASC"
    )
    suspend fun listForNote(
        accountId: String,
        noteId: String
    ): List<NoteMutationEntity>

    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND sequence = :sequence LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String,
        sequence: Long
    ): NoteMutationEntity?

    @Query(
        "DELETE FROM note_outbox " +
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

Các DAO này là **các đoạn cấu thành ví dụ**; trong file Kotlin thật, gộp các method vào đúng **một interface tương ứng**, thêm import Room chuẩn và không khai báo các class trùng tên.

## 10. Cấp sequence và lưu mutation phải nguyên tử

Giả sử hai sự kiện sửa `N01` đến rất gần nhau. Nếu caller tự lấy `max(sequence)` ngoài transaction rồi tính `+1`, cả hai có thể cùng nhận sequence 5.

### 10.1. Phản ví dụ đọc sequence ở ngoài transaction

```kotlin
// PHẢN VÍ DỤ — không nên tách hai thao tác.
val oldHead = headDao.find(accountId, noteId)
val next = (oldHead?.lastAllocatedSequence ?: 0L) + 1L

// Một coroutine khác có thể đã cấp cùng next.
outboxDao.insert(
    command.copy(sequence = next)
)
```

Đây là race condition trong **read-modify-write**. Unique primary key của outbox có thể làm một lần insert thất bại, nhưng nó không tự cung cấp thứ tự đúng cho hai hành động.

### 10.2. API phiên đăng nhập đáng tin

```kotlin
interface ActiveAccount {
    suspend fun requireSignedInAccountId(): String
}
```

Không nhận `accountId` trực tiếp từ deep link hoặc trường nhập tùy ý rồi mặc định cho quyền ghi. Repository phải dùng session hoặc quyền workspace đã được xác minh.

### 10.3. Ghi local update + đầu hàng đợi + outbox một transaction

Ví dụ cập nhật tiêu đề/nội dung của **note đã tồn tại**. JSON serializer và ID generator được đưa vào qua constructor để dễ test.

```kotlin
import androidx.room.withTransaction
import java.util.UUID

interface MutationPayloadEncoder {
    fun encodeUpdate(
        title: String,
        body: String
    ): String
}

class NoteCommandQueue(
    private val database: NotesDatabase,
    private val activeAccount: ActiveAccount,
    private val encoder: MutationPayloadEncoder,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() },
    private val newMutationId: () -> String =
        { UUID.randomUUID().toString() }
) {
    suspend fun enqueueUpdate(
        noteId: String,
        newTitle: String,
        newBody: String
    ): String {
        require(noteId.isNotBlank())
        val accountId =
            activeAccount.requireSignedInAccountId()

        // Snapshot và ID được chuẩn bị một lần.
        val payload = encoder.encodeUpdate(
            title = newTitle,
            body = newBody
        )
        val mutationId = newMutationId()
        val createdAt = nowMillis()

        database.withTransaction {
            val local =
                database.localNoteDao().find(
                    accountId,
                    noteId
                ) ?: error("Ghi chú không tồn tại")

            check(!local.deletedLocally) {
                "Không thể sửa ghi chú đã đánh dấu xóa"
            }

            val previous =
                database.queueHeadDao().find(
                    accountId,
                    noteId
                ) ?: NoteQueueHeadEntity(
                    accountId = accountId,
                    noteId = noteId,
                    lastAllocatedSequence = 0L,
                    lastAckedSequence = 0L,
                    serverRevision = null,
                    remoteId = null
                )

            check(
                previous.lastAllocatedSequence < Long.MAX_VALUE
            )

            val sequence =
                previous.lastAllocatedSequence + 1L

            database.localNoteDao().upsert(
                local.copy(
                    title = newTitle,
                    body = newBody,
                    localRevision =
                        local.localRevision + 1L,
                    dirty = true
                )
            )

            database.queueHeadDao().upsert(
                previous.copy(
                    lastAllocatedSequence = sequence
                )
            )

            database.noteOutboxDao().insert(
                NoteMutationEntity(
                    accountId = accountId,
                    noteId = noteId,
                    sequence = sequence,
                    mutationId = mutationId,
                    kind = "UPDATE",
                    payloadJson = payload,
                    createdAtMillis = createdAt
                )
            )
        }

        // Sau transaction thành công mới lên lịch sync.
        return mutationId
    }
}
```

**Điểm chính:** `withTransaction` bảo vệ cùng lúc:

1. Nội dung local người dùng vừa sửa.
2. Sequence tiếp theo của lane.
3. Mutation snapshot trong outbox.

Nếu thao tác insert outbox lỗi, transaction rollback; không có trạng thái **đã sửa local nhưng mất lệnh cần đồng bộ** do chính transaction này gây ra.

### 10.4. CREATE và DELETE áp dụng cùng nguyên tắc

- **CREATE:** tạo một `noteId` local bền vững và hàng local; cấp seq 1 và thêm mutation CREATE trong transaction.
- **UPDATE:** kiểm tra note chưa bị tombstone; cập nhật nội dung local và thêm mutation theo seq mới.
- **DELETE:** đánh dấu `deletedLocally = true`, tăng local revision và thêm mutation DELETE trong transaction; không làm rơi outbox.

Khi triển khai CREATE/DELETE thực tế, nên có các method nghiệp vụ riêng để kiểm tra quy tắc tương ứng. Đoạn `enqueueUpdate` ở trên **không phải một API cho mọi kind**.

### 10.5. Cẩn trọng lúc đổi tài khoản

Nếu user đổi account trong khi thao tác đang được chuẩn bị, đối tượng hàng đợi vẫn được gắn `accountId` đã lấy ở đầu. Ứng dụng nhạy cảm cần ràng buộc thao tác với **session generation** và kiểm tra phiên còn hợp lệ tại boundary trước commit hoặc vô hiệu hóa form cũ khi đổi phiên.

Một mutation đã tạo cho A **không được sửa thành B** chỉ vì B đăng nhập sau đó.

### 10.6. Sequence phản ánh thứ tự ghi vào Room, chưa chắc là thứ tự sự kiện UI

`withTransaction` bảo vệ việc **cấp sequence không trùng và không bị mất lệnh**, nhưng nếu hai sự kiện chỉnh sửa được gửi bằng hai coroutine không được điều phối, coroutine xử lý sự kiện xảy ra sau có thể đến transaction trước. Khi đó sequence phản ánh **thứ tự commit enqueue**, không nhất thiết là thứ tự người dùng nhấn nút.

Nếu sản phẩm yêu cầu chính xác thứ tự ý định trên UI, hãy **tuần tự hóa việc nhận và persist sự kiện theo một luồng xử lý rõ ràng** (ví dụ một event processor xử lý lần lượt), hoặc chỉ phát mutation khi hành động “Lưu” hoàn chỉnh được xác nhận. Đừng giữ toàn bộ sự kiện quan trọng chỉ trong một `Channel` RAM mà không sớm ghi vào Room: process death có thể làm mất những sự kiện chưa persist.

Với một form có nhiều lần nhập ký tự, thông thường nên lưu bản nháp local theo chính sách và tạo các mutation snapshot có ý nghĩa (lưu/autosave có điều phối), thay vì coi từng recomposition là một mutation mạng.

## 11. Chọn đúng lệnh kế tiếp: lastAckedSequence + 1

Không chỉ viết:

```sql
-- SAI: có thể chọn DELETE seq 3 khi UPDATE seq 2 đang lỗi.
SELECT *
FROM note_outbox
WHERE state = 'PENDING'
ORDER BY createdAtMillis
LIMIT 1;
```

Thời gian tạo không thể diễn đạt trạng thái phụ thuộc của từng note. Hãy dùng con trỏ ACK.

### 11.1. Truy vấn chọn candidate

Thêm vào `NoteOutboxDao`:

```kotlin
@Query(
    """
    SELECT m.*
    FROM note_outbox AS m
    INNER JOIN note_queue_heads AS h
        ON h.accountId = m.accountId
       AND h.noteId = m.noteId
    WHERE m.accountId = :accountId
      AND m.sequence = h.lastAckedSequence + 1
      AND m.state = 'PENDING'
      AND m.notBeforeMillis <= :nowMillis
    ORDER BY m.createdAtMillis ASC, m.noteId ASC
    LIMIT 1
    """
)
suspend fun findNextEligible(
    accountId: String,
    nowMillis: Long
): NoteMutationEntity?
```

Ý nghĩa:

- Chỉ lấy lệnh **ngay sau ACK liên tục cuối cùng** của lane.
- Lệnh thứ ba không được chọn nếu lệnh thứ hai chưa ACK.
- Nếu N01 chưa đến hạn retry nhưng N02 có lệnh sẵn sàng, **N02 vẫn có thể được chọn**.
- Hạn retry `notBeforeMillis` được đọc từ Room, không chỉ nằm trong timer của ViewModel.

### 11.2. Mô phỏng

Giả sử:

| Lane | lastAckedSequence | Outbox | Lệnh đủ điều kiện |
| --- | ---: | --- | --- |
| A:N01 | 1 | seq 2 PENDING; seq 3 PENDING | **seq 2** |
| A:N02 | 0 | seq 1 PENDING | **seq 1** |
| B:N01 | 0 | seq 1 PENDING | **Không thuộc worker A** |
| A:N03 | 0 | seq 1 BLOCKED | Chưa có lệnh ready |

Nếu A:N01 seq 2 gặp `503` và được defer 30 giây, worker A có thể xử lý A:N02 seq 1 **trong thời gian chờ**, không cần khóa toàn bộ account.

### 11.3. Truy vấn không tự bảo vệ hai Worker cùng claim

Hai Worker có thể cùng đọc một row PENDING trước khi một Worker sửa state. Vì vậy cần **claim nguyên tử** trong transaction với điều kiện state vẫn PENDING. Phần tiếp theo giải quyết race này.

## 12. Claim và lease: chỉ một Worker sở hữu một mutation tại một thời điểm

### 12.1. Trạng thái đề xuất

```mermaid
stateDiagram-v2
    [*] --> PENDING: enqueue trong Room
    PENDING --> IN_FLIGHT: claim có lease
    IN_FLIGHT --> ACKED: server ACK + commit local
    IN_FLIGHT --> PENDING: transient / lease hết hạn
    IN_FLIGHT --> BLOCKED: 401, conflict, kết quả unsafe chưa rõ
    BLOCKED --> PENDING: đã giải quyết và được phép gửi
    ACKED --> [*]: cleanup theo policy
```

`ACKED` trong sơ đồ là trạng thái logic. Mã ví dụ sau có thể **xóa outbox row đã ACK ngay trong transaction** sau khi đã nâng `lastAckedSequence`. Vì vậy không bắt buộc phải lưu một hàng vật lý ở state ACKED mãi mãi.

### 12.2. Một lệnh SQL claim có điều kiện

Thêm vào `NoteOutboxDao`:

```kotlin
@Query(
    """
    UPDATE note_outbox
    SET state = 'IN_FLIGHT',
        leaseId = :leaseId,
        leaseUntilMillis = :leaseUntilMillis,
        attempts = attempts + 1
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

`tryClaim(...) == 1` nghĩa một row PENDING đã được claim. `0` nghĩa row không còn phù hợp, ví dụ Worker khác đã claim trước; **không được gửi network** trong trường hợp đó.

### 12.3. Claim bên trong Room transaction

```kotlin
data class ClaimedMutation(
    val command: NoteMutationEntity,
    val leaseId: String
)

suspend fun claimNext(
    database: NotesDatabase,
    accountId: String,
    nowMillis: Long,
    newLeaseId: () -> String
): ClaimedMutation? =
    database.withTransaction {
        val dao = database.noteOutboxDao()

        val candidate = dao.findNextEligible(
            accountId,
            nowMillis
        ) ?: return@withTransaction null

        val leaseId = newLeaseId()

        val changed = dao.tryClaim(
            accountId = candidate.accountId,
            noteId = candidate.noteId,
            sequence = candidate.sequence,
            leaseId = leaseId,
            leaseUntilMillis =
                nowMillis + 60_000L,
            nowMillis = nowMillis
        )

        if (changed == 1) {
            ClaimedMutation(
                command = candidate,
                leaseId = leaseId
            )
        } else {
            null
        }
    }
```

**Điểm cần lưu ý:** `60_000 ms` là lease ví dụ, không phải thời gian chuẩn cho mọi API. Cần xét timeout request, retry, clock và độ dài công việc thực. Với thao tác quá lâu, lease có thể cần được gia hạn có kiểm soát; không gia hạn vô hạn khi Worker đã bị dừng.

### 12.4. Không gọi HTTP bên trong transaction claim

Flow đúng:

```text
Room transaction: claim + lease
        ↓ COMMIT
HTTP: gửi mutation
        ↓
Room transaction: ACK hoặc release/defer/block
```

Không giữ Room transaction mở trong lúc chờ HTTP; có thể khóa các writer khác, tăng nguy cơ ANR và làm chậm cả app.

## 13. Worker bị dừng giữa lúc gửi: phục hồi IN_FLIGHT

Giả sử seq 2 đã được claim, server thực hiện UPDATE thành công, nhưng Android dừng process trước khi client kịp ghi ACK vào Room.

Khi khởi động lại, row vẫn có:

```text
state = IN_FLIGHT
leaseId = old-lease
leaseUntilMillis = 1000000
lastAckedSequence = 1
```

Không được xóa row hoặc tự đánh dấu ACK vì client **chưa có xác nhận bền vững**.

### 13.1. Thu hồi lease hết hạn

Thêm vào DAO:

```kotlin
@Query(
    """
    UPDATE note_outbox
    SET state = 'PENDING',
        leaseId = NULL,
        leaseUntilMillis = 0
    WHERE accountId = :accountId
      AND state = 'IN_FLIGHT'
      AND leaseUntilMillis <= :nowMillis
    """
)
suspend fun releaseExpiredLeases(
    accountId: String,
    nowMillis: Long
): Int
```

Worker có thể chạy bước này trước khi chọn mutation mới. Nếu lease đã hết hạn, mutation được phép **đánh giá lại**. Nhưng việc gửi lại vẫn phải an toàn.

### 13.2. Lease không bảo đảm exactly once

Một request cũ có thể vẫn được server xử lý sau khi lease hết hạn và Worker mới gửi lại. Vì vậy:

- Server phải hỗ trợ **idempotency key** cho mutation có side effect, hoặc API đối soát trạng thái.
- Cả hai lần gửi đều dùng **cùng `mutationId` và payload**.
- Khi ACK về, Room phải xác nhận **lease token đang sở hữu** để tránh một Worker cũ xóa row mà Worker mới vừa claim.
- Nếu không có cơ chế phát lại an toàn, chuyển sang **NEEDS_RECONCILIATION** thay vì gửi lại mù quáng.

**Không coi lease là distributed transaction giữa điện thoại và server.** Nó chỉ là một cơ chế sở hữu tạm thời ở phía client.

### 13.3. Đồng hồ và trạng thái lease

`leaseUntilMillis` trong ví dụ dựa vào wall-clock của thiết bị, có thể bị thay đổi khi người dùng chỉnh giờ. Trong production cần xem lease là tín hiệu **cần phục hồi/đối soát** chứ không là bằng chứng request trước đã thất bại. Có thể phối hợp thời gian monotonic khi cùng process đang chạy và timestamp persisted cho restart, cùng khoảng an toàn trước khi reclaim.

## 14. ACK đúng thứ tự và không đánh dấu bản sửa mới là sạch

ACK được ghi **sau khi server xác nhận nghiệp vụ**. Nếu mạng thành công nhưng Room commit ACK thất bại, lần chạy sau phải đối soát/retry bằng **cùng mutationId**, không bỏ row.

### 14.1. Transaction ACK

Ví dụ server ACK trả `serverRevision` và `remoteId` có thể null nếu đã biết từ trước:

```kotlin
data class ServerAck(
    val mutationId: String,
    val serverRevision: Long?,
    val remoteId: String?
)

suspend fun acknowledgeMutation(
    database: NotesDatabase,
    claimed: ClaimedMutation,
    ack: ServerAck
): Boolean =
    database.withTransaction {
        val m = claimed.command
        val dao = database.noteOutboxDao()

        val stored = dao.find(
            m.accountId,
            m.noteId,
            m.sequence
        ) ?: return@withTransaction false

        val head = database.queueHeadDao().find(
            m.accountId,
            m.noteId
        ) ?: error("Thiếu queue head")

        if (
            stored.state != "IN_FLIGHT" ||
            stored.leaseId != claimed.leaseId ||
            stored.mutationId != ack.mutationId ||
            m.sequence != head.lastAckedSequence + 1L
        ) {
            return@withTransaction false
        }

        database.queueHeadDao().upsert(
            head.copy(
                lastAckedSequence = m.sequence,
                serverRevision =
                    ack.serverRevision
                        ?: head.serverRevision,
                remoteId =
                    ack.remoteId ?: head.remoteId
            )
        )

        // Đã lưu ACK liên tục vào head trong
        // cùng transaction, nên có thể dọn row này.
        check(
            dao.deleteExact(
                m.accountId,
                m.noteId,
                m.sequence
            ) == 1
        )

        // Chỉ sạch khi không còn command mới hơn.
        if (head.lastAllocatedSequence == m.sequence) {
            database.localNoteDao().markClean(
                m.accountId,
                m.noteId
            )
        }

        true
    }
```

**Giả định:** ServerAck đã được adapter tầng network xác thực đúng scope account/note và contract của endpoint. Trong code production, ACK nên chứa đủ các định danh server có thể xác minh để không lấy ACK của lệnh khác, và việc cập nhật/tombstone cần theo policy dữ liệu.

### 14.2. Khi ACK cũ về muộn

Giả sử:

```text
seq 1  CREATE     ACK
seq 2  UPDATE A   đang gửi
seq 3  UPDATE B   vừa thêm vào outbox
```

Khi seq 2 ACK, `lastAllocatedSequence == 3` nên **không** gọi `markClean`. UI vẫn phải báo “Có thay đổi chờ đồng bộ” vì bản B còn pending.

**Không gán trực tiếp snapshot A từ response vào local note** khi A đã được sửa thành B. Có thể cập nhật server revision/remote ID đã xác minh mà không ghi đè nội dung local mới.

### 14.3. ACK không được nhảy cóc

Nếu phát hiện một ACK giả định cho seq 3 trong khi `lastAckedSequence = 1`, đó là tín hiệu cần kiểm tra invariant, không được lưu `lastAckedSequence = 3`. Có thể ACK đến không theo thứ tự do lỗi đồng thời hoặc server callback; tầng xử lý phải giữ/đối soát theo đúng thứ tự.

## 15. Idempotency và kết quả bất định

### 15.1. Timeout của lệnh ghi không chứng minh server chưa làm gì

```mermaid
sequenceDiagram
    participant W as WorkManager
    participant S as Server
    W->>S: UPDATE N01 [m-102]
    S->>S: Commit revision 2
    S--xW: Response bị mất
    Note over W: Timeout, chưa biết kết quả
    W->>S: Retry SAME m-102 / SAME payload
    S-->>W: Kết quả của m-102 đã xử lý
    Note over W: ACK m-102, mở seq 3
```

Sơ đồ trên **chỉ an toàn khi server hỗ trợ idempotency tương ứng**. Tự gắn header `Idempotency-Key` không đủ nếu server không lưu và đối chiếu key một cách đáng tin.

### 15.2. Các lựa chọn khi kết quả chưa rõ

| Endpoint/hợp đồng | Hành động sau timeout |
| --- | --- |
| Server idempotency theo mutationId và payload | Có thể gửi lại **cùng mutation** theo retry policy. |
| API có endpoint tra cứu trạng thái `mutationId` | Đối soát trước; nếu đã ACK thì ghi ACK local. |
| Server dùng revision/ETag và có GET current state | Đối chiếu phiên bản, side effect và khả năng đã commit trước khi quyết định. |
| Không thể xác minh, thao tác không idempotent | Chuyển `BLOCKED/NEEDS_RECONCILIATION`; không tự retry mù. |

**Sequence bảo vệ thứ tự lệnh**, còn **idempotency bảo vệ việc lặp một lệnh**. Đó là **hai thuộc tính khác nhau**, đều cần nếu muốn đồng bộ đáng tin qua mất mạng/process death.

### 15.3. Server revision bảo vệ việc sửa từ nhiều thiết bị

Nếu máy A gửi UPDATE dựa trên revision 3, nhưng máy B đã commit revision 4, server có thể từ chối bằng `409`/`412`. Local FIFO của máy A vẫn đúng, nhưng xung đột xuyên thiết bị chưa được giải quyết.

Không âm thầm đổi `If-Match` sang revision mới rồi gửi snapshot cũ nếu điều đó có thể ghi đè bản sửa của người khác. Cần một chính sách merge/rebase hoặc xác nhận từ người dùng.

## 16. Lỗi mạng, retry và tác động lên thứ tự

Một retry policy nên phân biệt **tạm thời**, **chưa rõ kết quả** và **không thể giải quyết bằng retry nguyên request**.

| Kết quả của lệnh đầu lane | Chính sách | Có được gửi lệnh sau cùng note? |
| --- | --- | --- |
| Server ACK đúng mutation/revision | Advance `lastAckedSequence` | **Có** |
| `IOException`/offline, retry an toàn | Persist PENDING + `notBeforeMillis` | **Chưa** |
| `503` hoặc `429` với `Retry-After` | Chờ ít nhất thời điểm server yêu cầu | **Chưa** |
| `401` cần đăng nhập lại | Mark BLOCKED/NEEDS_AUTH | **Chưa** |
| `403` bị thu hồi quyền | Stop/mark forbidden theo contract | **Chưa**, trừ khi nghiệp vụ có cách giải quyết hợp lệ |
| `409`/`412` conflict | Đối soát/giải quyết | **Chưa** |
| Timeout unsafe, kết quả chưa rõ | NEEDS_RECONCILIATION | **Chưa** |
| Đã hết số lần retry tự động | Đánh dấu pending cần can thiệp/lần chạy sau theo policy | **Chưa** |
| Lỗi của N01, còn N02 độc lập | Giữ N01 pending | **Có thể** gửi N02 |

### 16.1. Retry-After là thời điểm sớm nhất

Nếu server trả `Retry-After: 120` cho m-102, lưu `notBeforeMillis` tương ứng (có cân nhắc thời gian server/clock) và **không chọn lại m-102 trước hạn**.

Vì m-103 có seq 3, nó **không được vượt** m-102 chỉ vì m-102 đang chờ 120 giây.

### 16.2. Backoff có jitter và ngân sách

Một quy tắc ví dụ:

\[
d_n = \min(d_{\max}, d_0 \cdot 2^{n-1})
\]

Sau đó áp dụng jitter và không gửi trước `Retry-After`:

\[
d_{\mathrm{wait}} \ge
\max(d_{\mathrm{jitter}}, d_{\mathrm{server\ minimum}})
\]

Ví dụ `d0 = 2 s`, `dmax = 60 s`. Đây là tham số học tập, không là mặc định cho mọi API. Giới hạn lượt gửi, tổng thời gian, số mutation và thời gian giữ outbox phải được quyết định theo rủi ro nghiệp vụ.

### 16.3. Không lồng nhiều tầng retry không kiểm soát

Nếu OkHttp, Repository và WorkManager đều tự lặp, một mutation có thể được gửi nhiều lần hơn dự kiến. Quy định **ai sở hữu retry của một lần gửi**, ai quyết định Worker chạy lại, và ngân sách cộng dồn ra sao.

Không dùng một vòng `while(true)` bận chờ trong Worker, không `Thread.sleep` trên main thread, và không bắt rồi nuốt `CancellationException`.

## 17. WorkManager: điều phối bền vững, không tự tạo thứ tự

WorkManager giúp công việc tiếp tục khi app không còn foreground, có constraints mạng, backoff và unique work. Nhưng **WorkManager không hiểu phụ thuộc `seq 2` của N01 phải đợi `seq 1`**, trừ khi app tự hiện thực quy tắc này trong Room/repository.

### 17.1. Đặt unique work theo account khi phù hợp

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun requestNoteSync(
    workManager: WorkManager,
    accountId: String
) {
    val request =
        OneTimeWorkRequestBuilder<NoteSyncWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setInputData(
                androidx.work.workDataOf(
                    "accountId" to accountId
                )
            )
            .build()

    workManager.enqueueUniqueWork(
        "note-sync-" + accountId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`KEEP` tránh tạo thêm một WorkRequest cùng tên khi việc cũ còn pending/running. Nhưng nó **không cấp sequence**, **không đối soát ACK** và **không loại bỏ hoàn toàn race** giữa một thao tác enqueue mới và thời điểm Worker vừa kết thúc.

### 17.2. Đừng cho Worker dùng credential của tài khoản foreground một cách mù

Giả sử m-102 thuộc A, nhưng trong lúc Worker thức dậy người dùng đã đăng nhập B. Worker phải:

1. Đọc `accountId=A` từ mutation/WorkRequest đáng tin.
2. Xác minh session/token có quyền **thực hiện công việc cho A**.
3. Nếu không có credential phù hợp, đánh dấu cần đăng nhập/đợi đúng account, **không gửi bằng token B**.
4. Chỉ cập nhật outbox A bằng ACK thuộc A.

`WorkManager` có thể chạy khi màn hình Compose hiện account khác, nên không dựa vào UI hiện tại làm nguồn quyền.

### 17.3. Khung Worker minh họa

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

enum class PassOutcome {
    NO_READY_ITEMS,
    MADE_PROGRESS,
    TEMPORARY_FAILURE,
    WAITING_FOR_LOGIN,
    NEEDS_RECONCILIATION
}

interface SyncEngine {
    suspend fun flushReady(
        accountId: String
    ): PassOutcome
}

class NoteSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: SyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId =
            inputData.getString("accountId")
                ?: return Result.failure()

        return when (engine.flushReady(accountId)) {
            PassOutcome.NO_READY_ITEMS,
            PassOutcome.MADE_PROGRESS,
            PassOutcome.WAITING_FOR_LOGIN,
            PassOutcome.NEEDS_RECONCILIATION ->
                Result.success()

            PassOutcome.TEMPORARY_FAILURE ->
                Result.retry()
        }
    }
}
```

**Giới hạn rõ ràng của skeleton:** Đây là ví dụ cách **ánh xạ kết quả engine sang WorkManager**, chưa phải scheduler hoàn chỉnh. Constructor có `engine` đòi hỏi custom `WorkerFactory` hoặc Hilt integration. Engine phải ghi trạng thái từng mutation vào Room. `Result.success()` ở `WAITING_FOR_LOGIN` **chỉ có nghĩa WorkRequest kết thúc**, không có nghĩa mọi note đã sync. Khi đăng nhập xong, cần một trigger mới để xử lý pending.

**Đặc biệt:** `NO_READY_ITEMS` có thể nghĩa còn mutation đang defer tới tương lai, không có nghĩa queue rỗng. Một scheduler phải lưu và bảo đảm có **lần đánh thức sau `notBeforeMillis`** hoặc cơ chế reconciliation phù hợp. Không chỉ trả `success()` rồi bỏ mặc outbox mãi.

### 17.4. Giải quyết race khi KEEP trùng lúc Worker kết thúc

Một tình huống:

1. Worker kiểm tra và nghĩ không còn item ready.
2. Người dùng enqueue lệnh mới.
3. Lệnh gọi `enqueueUniqueWork(KEEP)` thấy Worker cũ vẫn RUNNING nên không thêm WorkRequest.
4. Worker cũ kết thúc; mutation mới có thể bị bỏ lại nếu không có lần đánh thức khác.

Trong production cần **cơ chế kích hoạt lại bền vững**, ví dụ điều phối enqueue sau transaction với chính sách unique chain phù hợp, kiểm tra lại outbox quanh điểm kết thúc, ứng dụng khởi động quét pending, hoặc lịch reconciliation riêng. Không tuyên bố `KEEP` tự loại bỏ mọi cửa sổ race.

### 17.5. Lỗi N01 không nên chặn N02

Engine tốt xử lý lần lượt **candidate đầu mỗi lane**, nhưng sau khi defer/block một lệnh N01 nó tiếp tục chọn một candidate đủ điều kiện của N02 nếu còn ngân sách.

Không để một `Result.retry()` đầu tiên ở N01 luôn thoát Worker trước khi chạm N02, nếu yêu cầu sản phẩm cần các note độc lập tiến hành. Có thể thiết kế `flushReady` xử lý nhiều note trong một pass với số thao tác và thời gian giới hạn.

## 18. Một lượt flush có giới hạn và không bỏ qua phụ thuộc

Pseudocode ở tầng Repository/SyncEngine:

```text
flushReady(accountId):
  khôi phục lease hết hạn có kiểm soát

  lặp tối đa K mutation hoặc trong time budget:
    claim một mutation eligible:
      sequence == lastAckedSequence + 1
      state == PENDING
      notBefore <= now

    nếu không có:
      kết thúc pass và hẹn lần chạy sau nếu còn pending

    gửi snapshot + mutationId + version hợp lệ tới server

    nếu ACK:
      transaction cập nhật ACK và xóa đúng row
      tiếp tục; seq kế tiếp của note đó nay có thể eligible

    nếu transient:
      transaction trả về PENDING và lưu notBefore
      tiếp tục thử lane độc lập khác

    nếu auth/conflict/uncertain:
      transaction chuyển BLOCKED hoặc NEEDS_RECONCILIATION
      tiếp tục lane độc lập khác khi phù hợp

  kết thúc pass, duy trì wake-up theo outbox
```

### 18.1. Vì sao giới hạn K?

Không để một Worker chạy không ngừng vì mỗi lệnh mới lại xuất hiện. Giới hạn, ví dụ **tối đa 50 lệnh hoặc một ngân sách thời gian hợp lý**, giúp công việc có điểm kiểm soát, nhường CPU và bảo đảm retry/scheduling theo hệ thống.

Đây là giá trị **minh họa**, không có “K chuẩn” cho mọi ứng dụng. Mỗi call HTTP có thời gian khác nhau và Worker có thể bị OS dừng.

### 18.2. Kiểm tra leaseId khi ghi kết quả

Nếu Worker cũ hoàn tất network sau khi lease của nó hết hạn, transaction ACK/release phải dùng `leaseId` để biết row vẫn thuộc quyền xử lý của mình. Một ACK trễ không hợp lệ không được xóa mutation của Worker mới.

**Server vẫn cần idempotency:** leaseId chỉ ngăn hai writer local cùng commit trạng thái sai, không ngăn hai HTTP request đến server.

### 18.3. Không phát lại một command bằng cách tái tạo payload

Khi Worker đọc `m-102`, nó phải dùng `payloadJson` đã lưu, không đọc `local_notes` rồi tự xây một body mới theo trạng thái hiện tại. Nếu note đã bị DELETE ở seq 3, dựng payload UPDATE từ local note mới có thể tạo nội dung rỗng hoặc sai ý định gốc.

## 19. Có thể gộp lệnh trước khi gửi không?

Một câu hỏi thực tế: Người dùng gõ 20 ký tự, có cần 20 UPDATE mạng?

**Không nhất thiết.** Nhưng tối ưu này phải phân biệt **lệnh chưa từng gửi** và **lệnh có thể đã tới server**.

### 19.1. Những trường hợp có thể gộp

Giả sử:

```text
UPDATE title="A"  (chưa gửi)
UPDATE title="AB" (chưa gửi)
UPDATE title="ABC" (chưa gửi)
```

Nếu các UPDATE là **thay thế toàn bộ nội dung** và **không có side effect riêng**, có thể gộp thành snapshot cuối `"ABC"` theo chính sách rõ.

Nhưng cần bảo đảm:

- Không lệnh nào trong nhóm đã `IN_FLIGHT` hoặc được server nhìn thấy.
- Không có lệnh khác phụ thuộc vào từng bước trung gian.
- Cấu trúc sequence/`lastAckedSequence` vẫn liên tục (không xóa row tạo khoảng trống một cách tùy tiện).
- Server revision hoặc precondition sau khi gộp vẫn có nghĩa.
- Mutation ID được cấp/giữ phù hợp với một thao tác logic mới.

### 19.2. Không được gộp tùy tiện lệnh đã gửi

```text
seq 1 UPDATE "A"  IN_FLIGHT, chưa rõ ACK
seq 2 UPDATE "AB" PENDING
```

Không sửa payload của seq 1 thành `"AB"` trong khi giữ `mutationId` cũ. Server có thể đã xử lý `"A"`; retry với cùng key nhưng payload khác thường vi phạm hợp đồng idempotency.

An toàn hơn là chờ/đối soát ACK seq 1, rồi xử lý seq 2.

### 19.3. CREATE rồi DELETE trước khi gửi: có thể bỏ cả hai?

Nếu CREATE chưa từng được gửi và DELETE cũng chưa gửi, đôi khi có thể **hủy cả hai** thay vì tạo rồi xóa trên server. Nhưng chỉ khi:

- Không có side effect ngoài việc tạo tài nguyên (notification, analytics, chia sẻ, cấp ID).
- Không mutation nào phụ thuộc giữa chúng đã gửi.
- Không có attachment, liên kết hoặc đồng bộ từ thiết bị khác cần ID đó.
- Có transaction dọn local note, outbox và head/sequence **nhất quán**.

**Đây là optimization có điều kiện**, không là quy tắc chung. Bài học sử dụng **không gộp lệnh** trong đường thực thi chính để giữ logic và kỳ vọng test rõ ràng.

### 19.4. Debounce UI khác với compaction outbox

Một ô nhập có thể debounce trước khi tạo mỗi mutation, giúp giảm số UPDATE. Debounce **không thay thế** việc lưu bản nháp quan trọng để tránh mất dữ liệu khi process death. Khi một mutation đã được enqueue, sự an toàn của nó do **outbox** và hợp đồng sync bảo đảm, không phải do timer Compose.

## 20. Xóa ghi chú: tombstone và chống hồi sinh

Một lỗi đặc trưng của sync queue là **resurrection**: note đã bị người dùng xóa nhưng lại xuất hiện do server response hoặc một lệnh UPDATE cũ.

### 20.1. Quy tắc local

Khi enqueue DELETE:

1. Room đặt `deletedLocally = true`.
2. UI lọc note này khỏi danh sách thường.
3. Outbox giữ mutation DELETE có sequence kế tiếp.
4. Response của những mutation trước **không tự xóa tombstone**.
5. Sau ACK DELETE, repository dọn dữ liệu local theo retention/undo policy.

### 20.2. Thứ tự API

```text
CREATE seq1  → ACK remoteId
UPDATE seq2  → ACK revision
DELETE seq3  → ACK deleted
```

Nếu server trả `404` khi DELETE, không tự suy rằng xóa đã thành công theo mọi trường hợp. Có thể server đã xóa trước đó, hoặc note không thuộc quyền; cách diễn giải phải dựa vào API contract.

### 20.3. Undo DELETE

Nếu người dùng bấm **Hoàn tác** khi DELETE còn PENDING chưa gửi, có thể hủy/biến đổi lệnh theo transaction **nếu chưa có side effect** và không làm hỏng chuỗi sequence. Nếu DELETE đã IN_FLIGHT hoặc ACK, “Hoàn tác” có thể phải là một **lệnh nghiệp vụ mới**, không chỉ xóa row DELETE khỏi outbox.

Nếu sản phẩm cho phép tái tạo note cùng ID sau DELETE, cần một **generation/incarnation ID** hoặc ID note mới để phân biệt “note đã xóa” với “note mới”, tránh ACK cũ áp nhầm lên bản thể mới.

## 21. Song song giữa các ghi chú nhưng không vượt quá giới hạn

### 21.1. Chọn kiểu thực thi

Có hai cách phổ biến:

**A. Một Worker, xử lý các lane lần lượt.**

- Dễ triển khai, ít race.
- Có thể chuyển sang note khác khi N01 bị defer.
- Tổng throughput bị giới hạn ở một request network tại một thời điểm.

**B. Một bộ điều phối với một số lane chạy song song.**

- N01 và N02 có thể gửi đồng thời.
- Trong mỗi lane vẫn chỉ có **một mutation đang gửi**.
- Cần atomic claim, giới hạn đồng thời và cách xử lý bị dừng.

Đối với ứng dụng ghi chú vừa và nhỏ, bắt đầu từ **A** thường dễ kiểm chứng hơn. Chỉ tăng mức song song khi đo được giới hạn hiệu năng thực tế.

### 21.2. Một semaphore toàn cục không đủ bảo vệ per-note FIFO

Giả sử semaphore cho phép hai request đồng thời. Nếu ta lấy hai row PENDING theo thứ tự tạo mà không kiểm tra head, có thể lấy **seq 2 và seq 3 của N01** cùng lúc. Semaphore chỉ giới hạn **số request**, không biết **phụ thuộc**.

Phải chọn **candidate theo head**, claim nguyên tử và chỉ mở seq kế tiếp sau ACK. Khi đó mới cân nhắc nâng throughput bằng concurrency.

### 21.3. Fairness giữa các lane

Nếu N01 liên tục nhận lệnh mới, một query chọn `createdAtMillis` cũ nhất có thể khiến N02 ít được phục vụ. Có thể điều chỉnh bằng round-robin account/note, giới hạn số lệnh liên tiếp một lane hoặc priority có thời hạn.

Không nên ưu tiên một lệnh `DELETE seq 9` chỉ vì “xóa là hành động quan trọng”: nó vẫn phụ thuộc seq 8 trừ khi toàn bộ chuỗi trước được **gộp/giải quyết hợp lệ**.

## 22. ViewModel/StateFlow/Compose: trình bày đúng trạng thái

UI nên hiển thị nội dung local từ Room mà không đợi server, đồng thời nói rõ tiến độ sync. “Đã lưu trên thiết bị” **khác** “Đã đồng bộ”.

### 22.1. Model trạng thái

```kotlin
sealed interface NoteSyncUiState {
    data object Loading : NoteSyncUiState
    data object Synced : NoteSyncUiState

    data class Waiting(
        val pendingCount: Int,
        val reason: String
    ) : NoteSyncUiState

    data class Sending(
        val sequence: Long,
        val pendingCount: Int
    ) : NoteSyncUiState

    data object NeedsLogin : NoteSyncUiState
    data object Conflict : NoteSyncUiState
    data object NeedsReconciliation : NoteSyncUiState

    data class Failed(
        val message: String
    ) : NoteSyncUiState
}
```

### 22.2. Repository cung cấp Flow theo note và account

```kotlin
interface NoteSyncStatusRepository {
    fun observeStatus(
        accountId: String,
        noteId: String
    ): kotlinx.coroutines.flow.Flow<NoteSyncUiState>

    suspend fun requestSync(
        accountId: String,
        noteId: String
    )
}
```

Implementation đọc **Room outbox + head + local note** để suy trạng thái. `requestSync` chỉ gọi sync scheduler khi lệnh được phép thử và session phù hợp, không tạo mutation UPDATE mới chỉ vì người dùng bấm “Thử lại”.

### 22.3. ViewModel không trực tiếp phát HTTP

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
        repository.observeStatus(accountId, noteId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NoteSyncUiState.Loading
            )

    fun onRetryClicked() {
        viewModelScope.launch {
            repository.requestSync(accountId, noteId)
        }
    }
}
```

**Cảnh báo:** Hai ID constructor là ví dụ state holder đã được **ràng buộc với phiên đăng nhập hợp lệ**. Trong app thật không cho một deep link tùy ý truyền accountId khác để đọc/sync dữ liệu. ViewModel được tạo qua factory/DI phù hợp và bị vô hiệu hóa hoặc thay thế khi session đổi.

### 22.4. Composable hiển thị trạng thái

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
                Text("Đang kiểm tra trạng thái")

            NoteSyncUiState.Synced ->
                Text("Đã đồng bộ")

            is NoteSyncUiState.Waiting -> {
                Text(
                    "Đã lưu trên thiết bị. " +
                        state.pendingCount +
                        " thay đổi đang chờ."
                )
                Text(state.reason)
            }

            is NoteSyncUiState.Sending ->
                Text(
                    "Đang gửi thay đổi thứ " +
                        state.sequence +
                        " (" +
                        state.pendingCount +
                        " còn chờ)"
                )

            NoteSyncUiState.NeedsLogin ->
                Text("Đăng nhập lại để đồng bộ")

            NoteSyncUiState.Conflict ->
                Text("Có xung đột cần giải quyết")

            NoteSyncUiState.NeedsReconciliation ->
                Text("Đang cần xác minh kết quả gửi")

            is NoteSyncUiState.Failed -> {
                Text(state.message)
                TextButton(onClick = onRetry) {
                    Text("Thử đồng bộ lại")
                }
            }
        }
    }
}
```

Trong sản phẩm thật, các chuỗi nên dùng string resources để hỗ trợ bản địa hóa; thông báo không chỉ dựa vào màu/icon. Không gọi `WorkManager.enqueue` trực tiếp trong thân Composable hay mỗi lần recompose.

### 22.5. Không báo Synced sau ACK cũ

Nếu note có `lastAllocatedSequence=3` nhưng `lastAckedSequence=2`, UI vẫn có pending dù Worker vừa nhận ACK seq 2. Trạng thái `Synced` chỉ hợp lý khi không còn mutation chưa giải quyết và chính sách server xác nhận phiên bản tương ứng.

## 23. Kiểm thử DAO và cấp sequence trên Room thật

Một fake `MutableList` giúp test một số thuật toán, nhưng **không** chứng minh transaction Room và ràng buộc primary key được thực thi. Đối với queue có sequence, cần dùng **Room in-memory** trong Android instrumentation test.

### 23.1. Bộ khung test

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteSyncQueueTest {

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

    // Thêm test ở các phần dưới vào class này.
}
```

Cần dependencies Room, KSP, androidx.test runner/core/ext-junit và kotlinx-coroutines-test tương thích. Test này chạy trên emulator/thiết bị Android. Không chạy Gradle trong phạm vi bước viết bài.

### 23.2. Test thứ tự lệnh theo một ghi chú

Giả sử fixture helper thêm trực tiếp head và outbox trong transaction:

```kotlin
@Test
fun sameNoteOnlyExposesNextUnackedSequence() =
    runTest {
        database.queueHeadDao().upsert(
            NoteQueueHeadEntity(
                accountId = "A",
                noteId = "N01",
                lastAllocatedSequence = 3L,
                lastAckedSequence = 1L,
                serverRevision = 1L,
                remoteId = "srv-1"
            )
        )

        val commands = listOf(
            NoteMutationEntity(
                "A", "N01", 2L, "m-102",
                "UPDATE", """{"title":"Compose"}""",
                200L
            ),
            NoteMutationEntity(
                "A", "N01", 3L, "m-103",
                "DELETE", """{"id":"N01"}""",
                300L
            )
        )

        commands.forEach {
            database.noteOutboxDao().insert(it)
        }

        val candidate =
            database.noteOutboxDao().findNextEligible(
                accountId = "A",
                nowMillis = 1_000L
            )

        assertEquals(2L, candidate?.sequence)
        assertEquals("m-102", candidate?.mutationId)
    }
```

Test này phải thất bại nếu query vô tình chọn `seq 3` thay vì `lastAckedSequence + 1`.

### 23.3. Test N02 không bị chặn bởi N01 defer

```kotlin
@Test
fun deferredN01DoesNotBlockIndependentN02() =
    runTest {
        database.queueHeadDao().upsert(
            NoteQueueHeadEntity(
                "A", "N01",
                1L, 0L, null, null
            )
        )
        database.queueHeadDao().upsert(
            NoteQueueHeadEntity(
                "A", "N02",
                1L, 0L, null, null
            )
        )

        database.noteOutboxDao().insert(
            NoteMutationEntity(
                accountId = "A",
                noteId = "N01",
                sequence = 1L,
                mutationId = "m-n01",
                kind = "UPDATE",
                payloadJson = "{}",
                createdAtMillis = 100L,
                notBeforeMillis = 10_000L
            )
        )
        database.noteOutboxDao().insert(
            NoteMutationEntity(
                accountId = "A",
                noteId = "N02",
                sequence = 1L,
                mutationId = "m-n02",
                kind = "UPDATE",
                payloadJson = "{}",
                createdAtMillis = 200L
            )
        )

        val candidate =
            database.noteOutboxDao().findNextEligible(
                accountId = "A",
                nowMillis = 1_000L
            )

        assertEquals("N02", candidate?.noteId)
    }
```

`N01` có `notBeforeMillis=10_000` nên tại `now=1_000` chưa được gửi. `N02` độc lập vẫn ready.

### 23.4. Test claim chống xử lý trùng

```kotlin
@Test
fun secondClaimOfSameMutationFails() = runTest {
    database.queueHeadDao().upsert(
        NoteQueueHeadEntity(
            "A", "N01", 1L, 0L, null, null
        )
    )

    database.noteOutboxDao().insert(
        NoteMutationEntity(
            "A", "N01", 1L, "m-1",
            "UPDATE", "{}", 100L
        )
    )

    val first = database.noteOutboxDao().tryClaim(
        "A", "N01", 1L,
        leaseId = "lease-one",
        leaseUntilMillis = 60_000L,
        nowMillis = 1_000L
    )

    val second = database.noteOutboxDao().tryClaim(
        "A", "N01", 1L,
        leaseId = "lease-two",
        leaseUntilMillis = 60_000L,
        nowMillis = 1_000L
    )

    assertEquals(1, first)
    assertEquals(0, second)
}
```

Đây là kiểm thử **trạng thái claim trong SQL**, không tự chứng minh HTTP đã được gửi đúng một lần trong cả hệ thống phân tán.

### 23.5. Test hai mươi lần enqueue đồng thời không cấp trùng sequence

Đặt thêm trong `NoteSyncQueueTest` cùng với các fixture/DAO ở trên:

```kotlin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import java.util.UUID

@Test
fun concurrentEnqueueAllocatesDistinctSequences() = runTest {
    database.localNoteDao().upsert(
        LocalNoteEntity(
            accountId = "A",
            noteId = "N01",
            title = "Ban đầu",
            body = "",
            localRevision = 0L,
            dirty = false,
            deletedLocally = false
        )
    )

    val queue = NoteCommandQueue(
        database = database,
        activeAccount = object : ActiveAccount {
            override suspend fun requireSignedInAccountId() =
                "A"
        },
        encoder = object : MutationPayloadEncoder {
            override fun encodeUpdate(
                title: String,
                body: String
            ) = title + ":" + body
        },
        nowMillis = { 1_000L },
        newMutationId = { UUID.randomUUID().toString() }
    )

    coroutineScope {
        repeat(20) { index ->
            launch {
                queue.enqueueUpdate(
                    noteId = "N01",
                    newTitle = "Lần " + index,
                    newBody = "Bản " + index
                )
            }
        }
    }

    val commands = database.noteOutboxDao()
        .listForNote("A", "N01")

    assertEquals(
        (1L..20L).toList(),
        commands.map { it.sequence }
    )
    assertEquals(
        20L,
        database.queueHeadDao()
            .find("A", "N01")
            ?.lastAllocatedSequence
    )
    assertEquals(
        20L,
        database.localNoteDao()
            .find("A", "N01")
            ?.localRevision
    )
}
```

Test này chứng minh hai mươi transaction thành công đã nhận **hai mươi sequence khác nhau** và không làm mất lượt tăng local revision. Nó **không chứng minh thứ tự tiêu đề “Lần 0” đến “Lần 19” đúng ý định UI**, bởi hai mươi coroutine được khởi chạy đồng thời; muốn bảo đảm thứ tự ý định phải có bộ nhận sự kiện tuần tự như phần 10.6.

## 24. Test ACK và bản chỉnh sửa mới

Một test quan trọng: khi ACK seq 2 về mà seq 3 đã được enqueue, ghi chú vẫn phải **dirty**.

### 24.1. Fixture và ACK

```kotlin
@Test
fun ackOldSequenceDoesNotClearNewPendingEdit() =
    runTest {
        database.localNoteDao().upsert(
            LocalNoteEntity(
                accountId = "A",
                noteId = "N01",
                title = "Bản mới",
                body = "Nội dung seq 3",
                localRevision = 3L,
                dirty = true,
                deletedLocally = false
            )
        )

        database.queueHeadDao().upsert(
            NoteQueueHeadEntity(
                "A", "N01", 3L, 1L,
                serverRevision = 1L,
                remoteId = "srv-1"
            )
        )

        database.noteOutboxDao().insert(
            NoteMutationEntity(
                "A", "N01", 2L, "m-102",
                "UPDATE", """{"body":"seq 2"}""",
                200L,
                state = "IN_FLIGHT",
                leaseId = "lease-2",
                leaseUntilMillis = 99_999L
            )
        )

        database.noteOutboxDao().insert(
            NoteMutationEntity(
                "A", "N01", 3L, "m-103",
                "UPDATE", """{"body":"seq 3"}""",
                300L
            )
        )

        val acked = acknowledgeMutation(
            database = database,
            claimed = ClaimedMutation(
                command = checkNotNull(
                    database.noteOutboxDao().find(
                        "A", "N01", 2L
                    )
                ),
                leaseId = "lease-2"
            ),
            ack = ServerAck(
                mutationId = "m-102",
                serverRevision = 2L,
                remoteId = null
            )
        )

        assertTrue(acked)

        val note = database.localNoteDao().find(
            "A", "N01"
        )

        assertEquals("Nội dung seq 3", note?.body)
        assertTrue(note?.dirty == true)

        val head = database.queueHeadDao().find(
            "A", "N01"
        )
        assertEquals(2L, head?.lastAckedSequence)
        assertEquals(3L, head?.lastAllocatedSequence)
    }
```

Khi ACK seq 2, transaction chỉ cập nhật head và dọn mutation seq 2. Nó không ghi lại snapshot cũ vào `local_notes`, không bỏ flag dirty của seq 3.

### 24.2. Test stale lease không được ACK

Một test nữa nên:

1. Claim seq 2 bằng `lease-old`.
2. Giả lập lease hết hạn, release và claim lại bằng `lease-new`.
3. Gọi `acknowledgeMutation(... lease-old ...)`.
4. Kỳ vọng trả `false`, head không tăng, row mới vẫn đang IN_FLIGHT.
5. Sau đó xác minh ACK của lease-new theo contract.

Mục tiêu là tránh **Worker cũ** ghi trạng thái queue sau khi quyền sở hữu của nó đã bị thu hồi. Server-side idempotency vẫn phải xử lý khả năng hai request đã tới backend.

## 25. Test fake server: thứ tự gửi và lỗi giữa chuỗi

Test DAO mới bảo vệ thứ tự **chọn candidate**. Cần thêm test tích hợp `SyncEngine` với fake transport để chứng minh thứ tự **HTTP được gửi**.

### 25.1. Fake transport ghi log

Một transport tối giản:

```kotlin
data class SentMutation(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String
)

interface MutationTransport {
    suspend fun send(
        mutation: NoteMutationEntity
    ): ServerAck
}

class RecordingTransport : MutationTransport {
    val sent = mutableListOf<SentMutation>()

    override suspend fun send(
        mutation: NoteMutationEntity
    ): ServerAck {
        sent += SentMutation(
            accountId = mutation.accountId,
            noteId = mutation.noteId,
            sequence = mutation.sequence,
            mutationId = mutation.mutationId
        )

        return ServerAck(
            mutationId = mutation.mutationId,
            serverRevision = mutation.sequence,
            remoteId = "srv-" + mutation.noteId
        )
    }
}
```

**Giới hạn:** Fake luôn ACK và không mô phỏng auth/revision thật; nó chỉ giúp test thứ tự. Với lỗi timeout/idempotency, dùng fake có khả năng lưu mutation đã commit và trả lỗi ở lần đầu nhưng không tạo side effect lần thứ hai.

### 25.2. Các assertion cần có

Với A:N01 chứa `CREATE seq1`, `UPDATE seq2`, `DELETE seq3`, sau một lượt flush thành công, log phải theo đúng thứ tự:

```text
(A, N01, 1, m-101)
(A, N01, 2, m-102)
(A, N01, 3, m-103)
```

Khi giả lập m-102 lỗi mạng:

```text
Được gửi: m-101, m-102
Chưa được gửi: m-103
Được phép xử lý: lệnh thuộc A:N02 nếu độc lập
```

Sau khi m-102 retry thành công **với cùng mutationId/payload**, m-103 mới đủ điều kiện. Đừng chỉ test ba mutation được gửi “đủ số lượng”; test **thứ tự và không vượt lệnh**.

### 25.3. Fake server commit rồi mất response

Một test giá trị cao:

1. Fake server nhận m-102, commit nhưng client nhận `IOException`.
2. Queue không ghi ACK và vẫn chặn seq 3.
3. Sau thời hạn cho phép, Worker gửi lại **m-102**, không sinh key khác.
4. Fake idempotency store trả lại kết quả m-102 đã xử lý.
5. Client commit ACK seq 2, rồi mới gửi seq 3.
6. Server chỉ có **một side effect của m-102**, dù có hai HTTP attempts.

Điều này kiểm tra cả hai yêu cầu: **cùng một lệnh không bị thực thi hai lần** và **lệnh sau không vượt lệnh trước**.

## 26. Ma trận kiểm thử trước khi phát hành

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Q01 | CREATE → UPDATE → DELETE trên A:N01 | Sequence 1,2,3 theo thứ tự. |
| Q02 | CREATE chưa ACK, UPDATE đã pending | UPDATE không được gửi. |
| Q03 | UPDATE seq 2 timeout | DELETE seq 3 vẫn chờ. |
| Q04 | UPDATE seq 2 retry với key cũ | Payload và mutationId không đổi. |
| Q05 | Server ACK seq 2, seq 3 pending | `lastAcked=2`, note vẫn dirty. |
| Q06 | ACK seq 3 đến khi lastAcked=1 | Không nhảy ACK qua seq 2. |
| Q07 | Hai coroutine cùng enqueue cho N01 | Sequence khác nhau, không mất mutation. |
| Q08 | Hai Worker cùng claim m-102 | Chỉ một claim SQL thành công. |
| Q09 | Lease hết hạn | Được đánh giá lại, không tự coi ACK. |
| Q10 | ACK từ lease cũ | Không xóa row đang thuộc lease mới. |
| Q11 | N01 bị defer vì `503` | N02 độc lập vẫn được xử lý. |
| Q12 | N01 bị `401` | Không gửi tiếp N01, chờ đúng auth. |
| Q13 | N01 bị `409`/`412` | Đối soát conflict trước lệnh sau. |
| Q14 | User đổi từ A sang B | Mutation A không dùng token B. |
| Q15 | A:N01 và B:N01 cùng tồn tại | Hai lane tách biệt. |
| Q16 | Process death sau server commit trước ACK | Retry/đối soát cùng mutation, không mất lệnh. |
| Q17 | Xóa note offline | Tombstone + outbox vẫn còn. |
| Q18 | ACK UPDATE cũ sau bản sửa mới | Không ghi đè nội dung mới. |
| Q19 | Tối ưu gộp UPDATE | Chỉ gộp những lệnh chưa gửi theo policy. |
| Q20 | Retry-After 120 giây | Không gửi trước hạn, lệnh sau cùng note vẫn chờ. |
| Q21 | Worker không có item ready nhưng còn defer | Có lần đánh thức phù hợp về sau. |
| Q22 | WorkRequest kết thúc thành công | Không báo tất cả note đã sync nếu outbox còn BLOCKED. |
| Q23 | Refresh danh sách qua Paging | Không xóa outbox/dirty draft. |
| Q24 | Test TalkBack / UX offline | Phân biệt lưu local và đã đồng bộ server. |

**Đạt** là khi cả **trạng thái Room** và **log request/ACK** đáp ứng quy tắc. Việc UI hiển thị “Đã đồng bộ” không đủ nếu server còn dữ liệu sai thứ tự.

## 27. Bài thực hành: xếp lịch gửi theo từng ghi chú

### 27.1. Dữ kiện ban đầu

Ứng dụng ghi chú cho phép hai tài khoản A và B trên cùng thiết bị. Room outbox có:

| Account | Note | Seq | Mutation | Loại | Nội dung tóm tắt | State ban đầu |
| --- | --- | ---: | --- | --- | --- | --- |
| A | N01 | 1 | `m-101` | CREATE | “Kotlin” | PENDING |
| A | N01 | 2 | `m-102` | UPDATE | “Compose” | PENDING |
| A | N01 | 3 | `m-103` | DELETE | Xóa N01 | PENDING |
| A | N02 | 1 | `m-201` | UPDATE | “Room v2” | PENDING |
| B | N01 | 1 | `m-301` | UPDATE | “B riêng” | PENDING |

Đầu hàng đợi:

```text
Head(A,N01): lastAllocated=3, lastAcked=0
Head(A,N02): lastAllocated=1, lastAcked=0
Head(B,N01): lastAllocated=1, lastAcked=0
```

Mỗi account có **đúng credential tương ứng**; Worker A không có quyền gửi lệnh của B. Server giả định có hợp đồng idempotency theo `mutationId` và trả ACK đúng mutation, mỗi UPDATE có revision hợp lệ trừ khi đề bài nói lỗi.

**Quy tắc thực hành:** Trong cùng note, phải ACK seq trước khi gửi seq sau. Giữa A:N01 và A:N02 **không có phụ thuộc**. Không gộp mutation nào trong bài.

### 27.2. Phần A — các bước tuần tự trong một lượt Worker A

1. Worker A claim và gửi `m-101` của N01; server ACK thành công.
2. Worker A gửi `m-102` của N01; server đã commit UPDATE nhưng **response bị mất**, client nhận timeout. Queue vẫn chưa ghi ACK seq 2.
3. Chính sách retry đánh dấu m-102 PENDING với `notBeforeMillis = 120_000` (đơn vị ms trên cùng trục thời gian test).
4. Tại `nowMillis = 10_000`, Worker A tiếp tục chọn lệnh khác đủ điều kiện.
5. `m-201` của N02 được server ACK.
6. Tại `nowMillis = 120_000`, Worker A gửi lại **m-102 cùng payload**; server deduplicate và trả ACK tương ứng.
7. Sau khi ACK seq 2 được commit, Worker A gửi `m-103` và được ACK.

**Giả định để tính:** Không có thay đổi tài khoản hay lệnh mới trong phần A; mọi mutation khác không bị lỗi. `notBeforeMillis` là mốc tuyệt đối trong bộ clock của bài thực hành, không phải khoảng thời gian cần cộng thêm vào thời điểm trước đó.

### 27.3. Phần B — tình huống độc lập

Bắt đầu lại từ **trạng thái đầu phần 27.1**, không cộng dồn kết quả phần A:

1. `m-101` CREATE của A:N01 trả `401 Unauthorized` trước khi có ACK.
2. Session A chưa thể làm mới.
3. `m-201` của A:N02 và `m-301` của B:N01 vẫn đang pending.
4. Worker B có credential B hợp lệ và có thể chạy riêng.

### 27.4. Nhiệm vụ

1. Ở trạng thái đầu, Worker A có thể chọn những mutation nào theo **per-note dependency**? Mutation nào chưa thể chọn?
2. Sau phần A bước 1, giá trị `lastAckedSequence` của A:N01 là bao nhiêu?
3. Sau timeout của m-102, có được gửi m-103 ngay không? Vì sao?
4. Ở `now=10_000`, có thể gửi m-201 không? Việc m-102 bị defer có chặn A:N02 không?
5. Ở `now=120_000`, retry m-102 dùng mutation ID nào? Payload có đổi sang nội dung DELETE không?
6. Sau phần A bước 7, liệt kê `lastAckedSequence` của A:N01 và A:N02; trạng thái logic của N01 trên server.
7. Nếu khi m-102 ACK, một thay đổi mới seq 4 vừa được enqueue, UI có được báo “Đã đồng bộ hết” không?
8. Ở phần B, m-102/m-103 của A:N01 có được gửi không? M-201 của A:N02 có được gửi ngay bằng credential B không?
9. Worker B có thể gửi m-301 thuộc B:N01 không? Vì sao cùng `noteId` không có nghĩa chung lane?
10. Nếu server không hỗ trợ idempotency, bước A6 có an toàn để retry m-102 sau timeout không? Cần giải quyết thế nào?
11. Vì sao queue cần `lastAllocatedSequence` và `lastAckedSequence` khác nhau?
12. Viết điều kiện SQL bắt buộc trong truy vấn chọn lệnh kế tiếp theo note.
13. Đề xuất tối thiểu sáu test để tự động kiểm chứng các tình huống này.
14. Nếu muốn gộp UPDATE khi người dùng gõ liên tục, nêu tối thiểu ba điều kiện an toàn cần kiểm tra.

### 27.5. Tự đối chiếu

<details>
<summary>Đáp án và giải thích từng bước</summary>

**1.** Với Worker A, candidate của từng lane là `m-101 (A,N01,seq1)` và `m-201 (A,N02,seq1)`. `m-102`/`m-103` chưa thể chọn vì N01 `lastAcked=0`. `m-301` thuộc B, không nằm trong phạm vi Worker A.

**2.** Sau ACK m-101: `Head(A,N01).lastAckedSequence = 1`. `lastAllocatedSequence` vẫn bằng 3.

**3.** Không. M-102 đã có kết quả chưa rõ và **chưa ACK trong Room**; m-103 là seq3 phụ thuộc seq2. Gửi DELETE ngay có thể gây sai thứ tự.

**4.** Có. M-102 chưa đến hạn `notBefore=120_000`, nhưng m-201 của **lane A:N02** độc lập. Nếu Worker có ngân sách và credential A hợp lệ, nó có thể gửi m-201.

**5.** Gửi lại **m-102** với payload snapshot “Compose”, **không** dùng m-103 hay payload DELETE và **không sinh mutationId mới**. Server deduplicate side effect theo contract.

**6.** Sau phần A: `Head(A,N01).lastAckedSequence = 3`, `Head(A,N02).lastAckedSequence = 1`. Trạng thái nghiệp vụ cuối trên server đối với A:N01 là **đã xóa**, vì CREATE → UPDATE → DELETE đều được ACK đúng thứ tự. Trong local Room, tombstone có thể được dọn theo policy sau ACK DELETE.

**7.** Không. Nếu seq4 đã được cấp/đang pending, `lastAllocatedSequence=4`, ACK cũ không làm note sạch. UI chỉ báo Synced khi không còn mutation chưa giải quyết.

**8.** M-102/m-103 chưa được gửi vì CREATE seq1 chưa được ACK. `401` yêu cầu xử lý auth cho A. Không dùng credential B để gửi m-201 thuộc A, dù m-201 độc lập với N01; worker A phải có quyền hợp lệ riêng.

**9.** Có, Worker B có thể gửi m-301 nếu credential B hợp lệ và m-301 là seq kế tiếp của **(B,N01)**. `(A,N01)` và `(B,N01)` là hai lane khác nhau.

**10.** Không thể tự coi an toàn. Timeout không chứng minh server chưa UPDATE. Cần tra cứu trạng thái mutation/revision, đối soát từ server hoặc chuyển trạng thái cần xử lý; không retry mù.

**11.** `lastAllocated` cho biết lệnh mới tiếp theo được cấp số mấy; `lastAcked` cho biết lệnh nào đã được server xác nhận **liên tục**. Khi có pending, hai giá trị khác nhau là bình thường.

**12.** Điều kiện cốt lõi:

```sql
m.accountId = h.accountId
AND m.noteId = h.noteId
AND m.sequence = h.lastAckedSequence + 1
AND m.state = 'PENDING'
AND m.notBeforeMillis <= :nowMillis
```

**13.** Test enqueue atomic sequence; select next ACK; không gửi seq3 khi seq2 timeout; N02 tiến khi N01 defer; retry giữ mutationId/payload; 401 không dùng token account khác; claim race; lease stale ACK; ACK cũ không clear dirty mới; process death và idempotent retry.

**14.** Chỉ gộp khi các UPDATE liên quan **chưa từng được gửi**, thay đổi là snapshot thay thế có thể gộp về mặt nghiệp vụ, không có dependency trung gian cần giữ và sequence/head không bị tạo gap. Không sửa payload của mutation đang IN_FLIGHT hoặc có kết quả chưa rõ.

</details>

## 28. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Gửi tất cả lệnh cùng note bằng `launch` song song | Server commit sai thứ tự. | Chọn theo sequence và ACK liên tục. |
| Dùng FIFO toàn cục cho mọi note | Một note lỗi chặn các note độc lập. | FIFO theo lane, bổ sung dependency khi cần. |
| Dùng thứ tự `createdAtMillis` thay cho sequence | Trùng timestamp, đổi clock, không phản ánh ACK. | Sequence bền vững trong Room transaction. |
| Cấp sequence ngoài transaction | Hai coroutine có thể cấp cùng số. | Read-modify-write trong Room `withTransaction`. |
| Xóa local note trước khi ghi outbox DELETE | Mất ý định xóa khi app bị dừng. | Tombstone + mutation trong transaction. |
| Chọn seq3 khi seq2 PENDING/BLOCKED | Lệnh sau vượt lệnh trước. | `sequence = lastAcked + 1`. |
| Ghi ACK seq3 khi seq2 chưa ACK | Bỏ qua thay đổi chưa xác nhận. | Chỉ tăng ACK liên tục. |
| Sinh UUID mới mỗi retry | Có thể lặp side effect. | Giữ mutationId ổn định. |
| Rebuild payload từ local note lúc retry | Snapshot cũ bị đổi sau khi user sửa tiếp. | Lưu payload bất biến cùng mutation. |
| Dùng lease như bảo đảm exactly-once server | Request cũ vẫn có thể đã commit. | Idempotency/đối soát phía server. |
| Hai Worker cùng claim do chỉ SELECT | Gửi lệnh trùng. | Conditional UPDATE claim + transaction. |
| ACK không kiểm tra lease token | Worker cũ xóa row của Worker mới. | CAS theo leaseId, sequence, mutationId. |
| Gọi HTTP trong Room transaction | Giữ lock lâu, khó phục hồi. | Claim → HTTP → ACK, mỗi DB phase ngắn. |
| Retry `401`/`409` mù | Lặp lỗi auth/conflict. | Luồng giải quyết riêng. |
| Bỏ qua `Retry-After` | Gửi quá sớm, có thể bị chặn tiếp. | Persist notBefore và scheduler phù hợp. |
| Worker chuyển account nhưng dùng token foreground | Gửi dữ liệu A vào B. | Credential scoped theo account. |
| Xóa outbox khi WorkRequest `success()` | Mất các mutation đang BLOCKED/pending. | ACK từng mutation; WorkRequest ≠ server ACK. |
| Chỉ dùng `KEEP` và quên race cuối Worker | Một mutation mới có thể không được đánh thức. | Scheduler/reconciliation bền vững. |
| Gộp lệnh IN_FLIGHT với lệnh mới | Vi phạm idempotency payload. | Chỉ gộp chưa gửi, theo transaction policy. |
| ACK cũ ghi đè note mới | Mất bản sửa chưa đồng bộ. | Tách local state và server ACK/revision. |
| Refresh Paging xóa toàn bộ local_notes/outbox | Mất bản nháp, resurrect note. | Tách mirror feed khỏi dữ liệu dirty. |
| UI báo “Đã đồng bộ” sau khi lưu Room | Người dùng tưởng server đã có dữ liệu. | UI state từ outbox/ACK thật. |

## 29. Checklist triển khai

- [ ] Lệnh cùng note có thứ tự nhân quả được mô tả rõ.
- [ ] Chọn **per-note FIFO** thay vì FIFO toàn cục khi các note độc lập.
- [ ] Có dependency riêng nếu lệnh phụ thuộc notebook, attachment hoặc đối tượng khác.
- [ ] Khóa lane gồm `accountId` và `noteId` đúng phạm vi.
- [ ] Một mutation có `sequence`, `mutationId`, kind và payload snapshot ổn định.
- [ ] Không sinh mutationId mới khi retry cùng thao tác.
- [ ] Tạo local note + head + outbox trong một Room transaction.
- [ ] Không cấp sequence bằng read ngoài transaction.
- [ ] Head lưu cả `lastAllocatedSequence` lẫn `lastAckedSequence`.
- [ ] Chỉ chọn `sequence == lastAckedSequence + 1`.
- [ ] Row đang PENDING nhưng chưa đến `notBeforeMillis` không được chọn.
- [ ] Lệnh BLOCKED chặn những lệnh sau **cùng note**.
- [ ] Lane khác có thể tiến nếu không có dependency chung.
- [ ] Claim có CAS state, leaseId và leaseUntil; kiểm tra row count.
- [ ] Không gọi HTTP khi Room transaction đang mở.
- [ ] Có cơ chế recover IN_FLIGHT sau crash.
- [ ] Có idempotency/đối soát cho kết quả timeout không rõ.
- [ ] ACK kiểm tra mutationId, lease token và sequence.
- [ ] Không đánh dấu local note sạch khi vẫn còn mutation mới hơn.
- [ ] CREATE nhận remoteId/ACK trước khi UPDATE cần remoteId.
- [ ] DELETE giữ tombstone và không bị response cũ hồi sinh note.
- [ ] Lỗi `401`, `403`, `409`, `412` và `429` có chính sách riêng.
- [ ] Retry/backoff có jitter, ngân sách và tôn trọng `Retry-After`.
- [ ] WorkManager có constraints, trigger phục hồi và kế hoạch cho queue deferred.
- [ ] `Result.success()` của Worker không bị nhầm với server ACK tất cả lệnh.
- [ ] Không dùng credential B cho mutation A khi đổi session.
- [ ] Nếu gộp lệnh, chỉ gộp các mutation đủ điều kiện an toàn và không tạo gap.
- [ ] ViewModel/Compose hiển thị lưu local, đang gửi, chờ, conflict và synced đúng.
- [ ] Test Room in-memory cho thứ tự, cạnh tranh enqueue, claim và ACK.
- [ ] Test fake server cho timeout sau commit, same-key retry và không vượt seq.
- [ ] Test process death, offline/online, logout, thay đổi nhanh và xóa khi pending.
- [ ] Đã xem xét migration/retention, log an toàn và dữ liệu nhạy cảm trước khi phát hành Google Play.

## 30. Tài liệu tham khảo chính thức

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn sự thật cục bộ, đồng bộ và hàng đợi thay đổi.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): ranh giới UI/data, repository và luồng dữ liệu.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): `withTransaction` và cập nhật nhiều bảng nhất quán.
- [Android Developers — Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): `@Query`, `@Insert`, `@Upsert`.
- [Android Developers — Test Room database](https://developer.android.com/training/data-storage/room/testing-db): Room in-memory và instrumentation tests.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền có thể tiếp tục.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, retry và unique work.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): render theo state và lifecycle.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý state qua cấu hình và thao tác UI.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe/idempotent methods, HTTP status và `Retry-After`.
- [Kotlin Coroutines — Cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): ngừng công việc đúng cách, không nuốt `CancellationException`.
- [SQLite — CREATE TABLE](https://www.sqlite.org/lang_createtable.html): primary key ghép và tính duy nhất.

**Ghi nhớ:** Một hàng đợi đồng bộ đúng **không chỉ lưu lệnh theo thời điểm tạo**. Nó phải bảo vệ quan hệ **CREATE → UPDATE → DELETE** của cùng ghi chú, cấp sequence trong Room transaction, chỉ gửi lệnh kế tiếp khi lệnh trước đã ACK, và giữ mutation ID/payload ổn định qua retry. **Lệnh của các ghi chú độc lập có thể tiến riêng**, còn timeout, process death và đổi tài khoản cần được xử lý bằng lease, idempotency/đối soát và kiểm tra quyền. Với Compose, hiển thị dữ liệu đã lưu cục bộ ngay nhưng chỉ báo “Đã đồng bộ” sau khi server thực sự xác nhận những mutation liên quan.
