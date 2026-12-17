# Giữ sửa đổi mới khi bản tải cũ được ghi về cục bộ

**Chương:** Sổ tay ngoại tuyến  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — ứng dụng Android với Kotlin và Jetpack Compose; ViewModel/StateFlow, Room, đồng bộ offline và WorkManager.  
**Trọng tâm:** Ngăn một **bản ghi chú tải từ server trước đó** đến muộn rồi **ghi đè sửa đổi mới được người dùng lưu vào Room**. Giải pháp là kiểm tra trạng thái sửa local, phiên bản server và hàng đợi ghi **ngay trong transaction ghi database** — không chỉ kiểm tra từ trước khi gọi mạng.

Một lỗi dễ gặp trong ứng dụng ghi chú ngoại tuyến: màn hình bắt đầu tải ghi chú từ server; trong lúc chờ, người dùng sửa nội dung và lưu vào Room. Khi response cũ trở về, hàm đồng bộ gọi `@Upsert` vô điều kiện. UI lập tức hiển thị lại chữ cũ, dù người dùng đã nhìn thấy thông báo “Đã lưu”.

Bài học trình bày một **hợp đồng xử lý xung đột cục bộ**: **khi có chỉnh sửa đang chờ gửi lên server, bản tải về không được ghi đè nội dung local**; khi không có chỉnh sửa pending, chỉ áp dụng phiên bản server thật sự mới hơn; sau đó WorkManager mới lo upload thao tác pending. Đề bài không cung cấp schema, ID hay lịch sự kiện cụ thể, vì vậy toàn bộ mã note, revision và timestamp dưới đây **là tình huống minh họa tự chọn**, không phải dữ kiện của hệ thống có sẵn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tái hiện **race condition** giữa một HTTP GET đã bắt đầu và một thay đổi local vừa được lưu.
2. Phân biệt thứ tự **response đến thiết bị** với thứ tự **dữ liệu được chỉnh sửa**.
3. Giải thích vì sao `@Upsert` hoặc `INSERT OR REPLACE` vô điều kiện có thể làm mất sửa đổi mới.
4. Thiết kế Room là **nguồn dữ liệu duy nhất cho UI**, không render xen kẽ response HTTP trực tiếp với Room Flow.
5. Tách **serverRevision** (phiên bản do backend cấp) và **localChangeSeq** (lần sửa cục bộ), không dựa vào đồng hồ của hai thiết bị để quyết định độ mới.
6. Lưu **bản sửa mới + operation outbox** trong **một Room transaction** để không mất ý định gửi sau crash.
7. Áp dụng một bản tải server chỉ khi **không có pending edit** và revision server mới hơn bản đã áp dụng.
8. Đặt **điều kiện kiểm tra và ghi trong cùng transaction** để không còn khoảng hở kiểm tra-trước/ghi-sau.
9. Xử lý trường hợp **HTTP ACK cho bản sửa cũ đến sau khi người dùng đã sửa thêm một lần nữa**.
10. Giữ tombstone khi xóa và không để một snapshot cũ “làm sống lại” ghi chú đã xóa.
11. Dùng WorkManager gửi operation theo đúng tài khoản và xử lý retry, conflict và mất ACK.
12. Viết kiểm thử Room với những interleaving khác nhau và xác nhận dữ liệu mới không bị ghi đè.
13. Phân biệt việc **giữ bản local an toàn** với việc **giải quyết xung đột trên server**; không tuyên bố “đã đồng bộ” khi mới chỉ lưu local.
14. Nhận diện các trường hợp toàn bộ snapshot, phân trang, cursor và tài khoản đòi hỏi quy tắc bổ sung.

**Yêu cầu trước:** Biết Kotlin coroutine, Room `@Entity`/`@Dao`, `RoomDatabase.withTransaction`, `Flow`, ViewModel và HTTP cơ bản. Bài dùng Room namespace `androidx.room` và API Coroutine/WorkManager thông thường; khi ghép mã cần dependency, plugin KSP và cấu hình Android phù hợp với project.

## 2. Kịch bản lỗi: bản GET cũ ghi đè một sửa đổi mới

Giả sử một tài khoản **A** có ghi chú **N01**. Lúc bắt đầu, Room và server đều có nội dung “Học Room cơ bản”, **serverRevision = 10**.

| Thứ tự | Điều xảy ra | Trạng thái |
| --- | --- | --- |
| T0 | Room lưu A/N01, nội dung “Học Room cơ bản”, `serverRevision=10` | `SYNCED`, `localChangeSeq=0` |
| T1 | Repository bắt đầu `GET /notes/N01` | Server chuẩn bị trả bản `revision=10` |
| T2 | Người dùng sửa nội dung thành **“Học Room transaction”** và bấm Lưu | Room đổi nội dung, `localChangeSeq=1`, `syncState=PENDING`, outbox có operation **R1** |
| T3 | Response của GET tại T1 đến muộn | Nội dung cũ `revision=10` |
| T4 | Code sai gọi `dao.upsert(downloadedNote)` | Room mất chữ “transaction”, dù R1 chưa được gửi |

Điều cần giữ là:

```text
T0                 T1                         T2                T3
|------------------|--------------------------|-----------------|---->
Room N01 rev10     GET rev10 bắt đầu          Người dùng sửa   GET rev10 đến
title cũ                                       local seq1         muộn
                                              outbox R1
                                              PENDING

Giải pháp sai:
 GET rev10 đến ----> UPSERT vô điều kiện ----> Room trở về nội dung cũ

Giải pháp đúng:
 GET rev10 đến ----> Room transaction:
                         thấy N01 đang PENDING / có R1
                         KHÔNG thay nội dung local
                         giữ nguyên operation R1
                                              |
                                              v
                                 WorkManager gửi R1 khi có mạng
```

**Quan trọng về thuật ngữ:** Sau T2, **serverRevision vẫn bằng 10** vì server chưa nhận/ACK sửa đổi mới. Chỉ **localChangeSeq** tăng lên 1. Không đặt tên bản local ở T2 là “server revision 11”, vì điều đó chưa xảy ra.

### 2.1. Vì sao phản hồi đến sau không có nghĩa dữ liệu mới hơn?

Mạng có độ trễ và request có thể được xử lý theo thứ tự khác thời gian nhận response. Một response được tải tại thời điểm cũ vẫn có thể đến sau khi người dùng chỉnh sửa. Ngược lại, hai request GET có thể trả bản revision 11 và 12, nhưng response 11 đến sau response 12.

```text
GET #A -> server rev11 ---------------------> response A (đến cuối)
GET #B -> server rev12 ----------> response B (đến trước)
```

Nếu app cứ ghi response nào đến cuối, bản rev11 sẽ đè rev12. Vì vậy cần **kiểm tra revision server trên database hiện tại**.

### 2.2. Các lỗi khác cùng một gốc

| Dấu hiệu | Nguyên nhân có thể |
| --- | --- |
| Bấm Lưu, vài giây sau nội dung quay lại bản cũ | GET cũ được upsert sau local edit |
| Ghi chú vừa xóa lại xuất hiện | Snapshot cũ upsert bản ghi đã có local tombstone |
| Một trang Room load mới làm mất bản nháp | Đồng bộ xử lý theo cách xóa sạch/ghi lại toàn bảng |
| App hiện “Đã đồng bộ” dù còn operation offline | Nhầm local write thành server ACK |
| Bản sửa thứ hai biến mất khi ACK bản thứ nhất đến | Xử lý ACK không kiểm tra thế hệ local edit |
| Response của tài khoản B bị ghi lên note A/N01 | Chỉ dùng noteId làm khóa, thiếu account scope |

## 3. Những bất biến cần giữ

Một giải pháp có thể kiểm thử cần làm rõ điều gì **không bao giờ được phá**.

| Mã | Bất biến | Bằng chứng |
| --- | --- | --- |
| **I1 — Local first** | Sau khi người dùng bấm Lưu, Room chứa nội dung mới trước khi UI báo “Đã lưu trên thiết bị” | Đọc Room/Flow sau local transaction |
| **I2 — Durable intent** | Nội dung local và operation outbox cùng commit hoặc cùng rollback | Room `withTransaction` |
| **I3 — Dirty protection** | Nếu note có sửa đổi pending/in-flight/conflict, response GET không ghi đè nội dung note | Test response đến sau local edit |
| **I4 — Server monotonic** | Khi note sạch, server revision thấp hơn hoặc bằng revision đã lưu không ghi đè dữ liệu | Test tải rev12 rồi rev11 |
| **I5 — Account isolation** | A/N01 và B/N01 là hai bản ghi riêng; response B không được áp lên A | Query theo `(accountId,noteId)` |
| **I6 — Atomic check/write** | Không có khoảng hở giữa kiểm tra dirty/revision và update row | Cùng một Room transaction |
| **I7 — No stale ACK** | ACK của R1 không xóa nội dung bản sửa R2 mới hơn | So sánh `localChangeSeq` và operation ID |
| **I8 — No resurrection** | Xóa local pending không bị bản snapshot cũ tạo lại | Giữ tombstone và outbox |
| **I9 — Replay safe** | Apply lại cùng response không tạo thay đổi mới; retry cùng operation ID | Idempotency theo revision và server contract |
| **I10 — Source of truth** | Compose đọc từ Room qua Flow, không đồng thời lấy trực tiếp nội dung từ GET | Luồng Repository → ViewModel → UI |

Các bất biến này mô tả **tính an toàn của dữ liệu local**, không hứa app sẽ không bao giờ có conflict. Một phiên bản server mới hơn trong khi local đang dirty phải được **hòa giải**, chứ không im lặng đè lên local.

## 4. Kiến trúc offline-first đúng vai trò

```text
                     SERVER
                GET /notes/N01
                PATCH /notes/N01
                       |
                       v
                 Retrofit / API
                       |
                       v
              NotesRepository
              /              \
             v                v
    applyDownloaded()    saveLocalEdit()
          \                  /
           \                /
            v              v
               ROOM DATABASE
          +----------------------+
          | notes                |
          |  A/N01 title, body   |
          |  serverRevision      |
          |  localChangeSeq      |
          |  syncState           |
          +----------------------+
          | pending_note_edits   |
          |  R1, R2 ...          |
          +----------------------+
                   |
              Room Flow
                   |
                ViewModel
                   |
               Compose UI

    WorkManager -> Repository -> pending_note_edits
                            -> PATCH server -> ACK Room
```

**Room là nguồn dữ liệu hiển thị**. Người dùng đọc và chỉnh sửa từ dữ liệu ở Room; response mạng đi qua Repository, nơi có quyết định **áp dụng, bỏ qua hoặc ghi nhận xung đột**. Không để ViewModel sửa một StateFlow nội dung lấy từ HTTP rồi ghi Room ở một đường khác mà không có kiểm tra.

### 4.1. Phân biệt ba loại phiên bản

| Thuộc tính | Ai cấp? | Dùng làm gì? | So sánh được với gì? |
| --- | --- | --- | --- |
| `serverRevision` | Server, **được contract xác nhận tăng đơn điệu theo note** | Chống response server cũ | Revision server của **cùng tài khoản + cùng note** |
| `localChangeSeq` | Room/repository trên một thiết bị | Phát hiện bản sửa local mới hơn operation/ACK cũ | Seq local của **cùng database + cùng note** |
| `updatedAtEpochMs` | Đồng hồ thiết bị hoặc server, tùy định nghĩa | Hiển thị hoặc gợi ý sắp xếp | **Không** nên thay phiên bản nếu đồng hồ khác nhau |

**Giả định quan trọng của ví dụ:** Backend trả một trường `revision: Long` **tăng đơn điệu cho mỗi note** và không tái sử dụng theo cùng namespace tài khoản. Nếu API chỉ trả **ETag dạng chuỗi opaque** như `"v10"`, không được tự tách số và so sánh chuỗi: dùng precondition `If-Match`, thứ tự change feed/server sequence có hợp đồng, hoặc một version số rõ ràng do backend cung cấp.

Không lấy `updatedAtEpochMs` từ hai thiết bị để quyết định “bản nào mới nhất” nếu không có chính sách xác định nguồn giờ đáng tin. Bản mới về *thời gian hiển thị* vẫn có thể là bản cũ về *phiên bản nghiệp vụ*.

### 4.2. Ba trạng thái đồng bộ tối thiểu

| `syncState` | Nghĩa | GET server có được ghi đè nội dung không? |
| --- | --- | --- |
| `SYNCED` | Không còn sửa local chưa giải quyết | **Chỉ khi** revision server mới hơn |
| `PENDING` | Có thay đổi local cần gửi hoặc đang gửi | **Không** |
| `CONFLICT` | Server có thay đổi không tương thích, cần hòa giải | **Không**, trừ thao tác resolve rõ ràng |

Outbox có các trạng thái `PENDING`, `IN_FLIGHT`, `CONFLICT` và `ACKED`. Dùng **hai nguồn bằng chứng** cho dirty: trạng thái note và operation chưa giải quyết. Nếu chúng lệch do dữ liệu cũ hoặc lỗi, chọn hướng **bảo toàn sửa đổi** thay vì cho phép ghi đè.

### 4.3. Quyền sở hữu của bản ghi

Trong ví dụ, account A và B có thể cùng một `noteId=N01`. Chúng phải được phân biệt bằng cặp khóa:

```text
(A, N01)  ≠  (B, N01)
```

Tất cả DAO/Repository và operation outbox phải có `accountId`. Response API chỉ được xử lý trong phạm vi tài khoản đã được xác thực; không tin một chuỗi ID truyền từ UI nếu nó không khớp session.

## 5. Mô hình Room: note và operation chờ đồng bộ

### 5.1. Entity của ghi chú

Tạo file `NoteEntity.kt` trong package minh họa `com.example.learning.offline`:

```kotlin
package com.example.learning.offline

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "updatedAtEpochMs"])]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val serverRevision: Long?,
    val localChangeSeq: Long,
    val syncState: String, // SYNCED / PENDING / CONFLICT
    val isDeleted: Boolean,
    val updatedAtEpochMs: Long
)
```

Ý nghĩa:
- `serverRevision=10`: bản server mới nhất được xác nhận/đã quan sát; **không** tăng khi người dùng vừa sửa offline.
- `localChangeSeq=1`: thiết bị đã có một lần sửa local; mỗi thao tác lưu hợp lệ tăng thêm một đơn vị.
- `syncState=PENDING`: chưa thể để download ghi đè nội dung.
- `isDeleted` giữ dấu xóa local thay vì hard delete trước khi sync, tránh bản GET cũ làm sống lại.
- `updatedAtEpochMs` phục vụ UI/sort; không dùng làm chứng cứ phiên bản server.

`serverRevision` cho phép `null` để biểu diễn ghi chú chưa từng được server xác nhận; bài chính tập trung vào **note đã sync lần đầu**. Với note tạo offline, cần thêm operation CREATE/outbox và quy tắc không tải snapshot cũ đè lên note local chưa được server biết.

### 5.2. Entity của hàng đợi chỉnh sửa

```kotlin
package com.example.learning.offline

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "pending_note_edits",
    indices = [
        Index(value = ["accountId", "noteId", "localChangeSeq"])
    ]
)
data class PendingNoteEditEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val localChangeSeq: Long,
    val baseServerRevision: Long?,
    val title: String,
    val body: String,
    val createdAtEpochMs: Long,
    val state: String = "PENDING"
)
```

Ví dụ:
 
```text
notes:
account A, note N01
title="Ôn tập"
body="Học Room transaction"
serverRevision=10
localChangeSeq=1
syncState=PENDING
isDeleted=false

pending_note_edits:
operationId=R1
accountId=A
noteId=N01
localChangeSeq=1
baseServerRevision=10
title="Ôn tập"
body="Học Room transaction"
state=PENDING
```

Outbox lưu **bản snapshot nội dung của thao tác đó** để có thể gửi lại sau restart. Nếu người dùng sửa thêm thành `localChangeSeq=2`, operation R1 vẫn mô tả lần sửa thứ nhất, còn R2 mô tả lần sửa mới; việc gửi hai operation cần được **tuần tự hóa và hòa giải version** ở coordinator. Không được gửi hai request cùng `If-Match=10` một cách song song rồi tự coi request về cuối là đúng.

### 5.3. Tránh lưu bản ghi nhạy cảm không cần thiết

Trong sản phẩm thật, outbox chứa nội dung ghi chú của người dùng, nên cần:
- database/private app storage và bảo vệ thiết bị phù hợp;
- chính sách xóa operation đã ACK/retention rõ ràng;
- không ghi title/body/token vào log debug/analytics;
- không truyền payload ghi chú vào `WorkManager Data` nếu Worker có thể đọc trực tiếp từ Room;
- kiểm soát logout/chuyển tài khoản để không gửi operation A dưới token B.

## 6. DAO: đọc trạng thái hiện hành và thao tác outbox

Tạo `OfflineNotesDao.kt`:

```kotlin
package com.example.learning.offline

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface OfflineNotesDao {

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND isDeleted = 0 " +
        "ORDER BY updatedAtEpochMs DESC, noteId ASC"
    )
    fun observeVisibleNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNote(note: NoteEntity)

    @Update
    suspend fun updateNote(note: NoteEntity): Int

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertEdit(operation: PendingNoteEditEntity)

    @Query(
        "SELECT COUNT(*) FROM pending_note_edits " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND state IN ('PENDING','IN_FLIGHT','CONFLICT')"
    )
    suspend fun countUnresolvedEdits(
        accountId: String,
        noteId: String
    ): Int

    @Query(
        "SELECT * FROM pending_note_edits " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND state IN ('PENDING','IN_FLIGHT','CONFLICT') " +
        "ORDER BY localChangeSeq ASC"
    )
    suspend fun unresolvedEdits(
        accountId: String,
        noteId: String
    ): List<PendingNoteEditEntity>

    @Query(
        "SELECT * FROM pending_note_edits " +
        "WHERE operationId = :operationId AND accountId = :accountId " +
        "LIMIT 1"
    )
    suspend fun getEdit(
        accountId: String,
        operationId: String
    ): PendingNoteEditEntity?

    @Query(
        "UPDATE pending_note_edits SET state = 'ACKED' " +
        "WHERE accountId = :accountId AND operationId = :operationId " +
        "AND state IN ('PENDING','IN_FLIGHT')"
    )
    suspend fun markEditAcked(
        accountId: String,
        operationId: String
    ): Int
}
```

**Đặc điểm cần chú ý:**

- Mọi query note đều có **`accountId` + `noteId`** khi đọc một note.
- `@Update` ở đây không tự bảo vệ khỏi stale content. Nó chỉ được dùng **bên trong Room transaction** của repository với các điều kiện kiểm tra đầy đủ.
- `countUnresolvedEdits` không coi `ACKED` là pending; `CONFLICT` vẫn được bảo vệ để tránh bị GET ghi đè.
- `insertEdit` dùng ABORT: một operationId trùng là lỗi cần rollback, không `REPLACE` một ý định của người dùng.
- Không có `@Upsert` cho response download vì **phải kiểm tra dirty/revision trước khi ghi**.
- `observeVisibleNotes` dùng Flow để Compose tự phản ánh database; không cần UI tự thêm/xóa row trong một danh sách riêng.

### 6.1. RoomDatabase

Tạo `OfflineNotesDatabase.kt`:

```kotlin
package com.example.learning.offline

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        PendingNoteEditEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class OfflineNotesDatabase : RoomDatabase() {
    abstract fun notesDao(): OfflineNotesDao
}
```

Trong ứng dụng demo mới, có thể tạo database:

```kotlin
import android.content.Context
import androidx.room.Room

fun createOfflineNotesDatabase(
    context: Context
): OfflineNotesDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        OfflineNotesDatabase::class.java,
        "offline-notes.db"
    ).build()
```

**Không tạo database trong thân composable.** Dùng application-scoped provider/Hilt singleton để cả Worker và UI có cùng nguồn dữ liệu. `version=1` chỉ phù hợp **demo mới**; nếu app đã có dữ liệu Room và version lớn hơn, phải giữ đường migration thật. Không dùng destructive fallback để “đơn giản hóa” vì nó có thể xóa sửa đổi local và outbox chưa gửi.

### 6.2. Vì sao không dùng trực tiếp @Upsert?

Ví dụ nguy hiểm:

```kotlin
// SAI khi nhận snapshot server cũ:
@Upsert
suspend fun upsertDownloadedNote(note: NoteEntity)
```

`@Upsert` quyết định insert hay update theo khóa, **không biết** rằng note đang có `syncState=PENDING` hoặc một outbox operation mới. Bản GET cũ có thể thay toàn bộ hàng, xóa dấu dirty và nội dung vừa sửa. Cần **quy tắc merge**, không chỉ một annotation.

`@Upsert` vẫn hữu ích trong những trường hợp rõ hợp đồng (cache dữ liệu không có local edits hoặc đã validate version trước). Sai là **dùng nó vô điều kiện ở ranh giới mạng → Room**.

## 7. Repository: lưu sửa đổi local và outbox trong một transaction

### 7.1. Vì sao “sửa trước, tạo outbox sau” là nguy hiểm?

```text
UPDATE notes SET body="mới", syncState=PENDING;
    |
    |  app bị kill ở đây
    v
INSERT pending_note_edits(R1)  <-- chưa chạy
```

Sau restart, app có nội dung mới nhưng **không có operation R1** để gửi. Người dùng tưởng đã lưu hoàn tất. Ngược lại, nếu ghi R1 trước và crash trước sửa note, UI có thể đọc nội dung cũ khi Worker gửi nội dung mới.

Dùng `RoomDatabase.withTransaction` để cả hai thao tác **cùng commit hoặc cùng rollback**.

### 7.2. Kiểu kết quả

```kotlin
package com.example.learning.offline

sealed interface LocalEditResult {
    data class SavedLocally(
        val operationId: String,
        val newLocalSeq: Long
    ) : LocalEditResult

    data object Missing : LocalEditResult
    data object StaleEditor : LocalEditResult
}
```

- `SavedLocally` nghĩa là nội dung **đã được lưu bền vững trên thiết bị** và outbox đã có ý định gửi.
- `Missing` nghĩa note không còn hoặc đã xóa.
- `StaleEditor` nghĩa UI đã mở một phiên nội dung cũ, trong lúc ghi chú đổi localChangeSeq **hoặc serverRevision**; đừng âm thầm đè sửa của một form khác hay bản server mới được áp dụng khi form còn mở.

### 7.3. Hàm lưu local có kiểm tra bản người dùng đã mở

Tạo `OfflineNotesRepository.kt`, phần đầu:

```kotlin
package com.example.learning.offline

import androidx.room.withTransaction
import java.util.UUID

class OfflineNotesRepository(
    private val db: OfflineNotesDatabase,
    private val nowMillis: () -> Long = System::currentTimeMillis,
    private val newOperationId: () -> String = {
        UUID.randomUUID().toString()
    }
) {
    private val dao: OfflineNotesDao = db.notesDao()

    fun observeNotes(accountId: String) =
        dao.observeVisibleNotes(accountId)

    suspend fun saveLocalEdit(
        accountId: String,
        noteId: String,
        expectedLocalSeq: Long,
        expectedServerRevision: Long?,
        newTitle: String,
        newBody: String
    ): LocalEditResult {
        require(accountId.isNotBlank())
        val operationId = newOperationId()
        val now = nowMillis()

        return db.withTransaction {
            val current = dao.getNote(accountId, noteId)
                ?: return@withTransaction LocalEditResult.Missing

            if (current.isDeleted) {
                return@withTransaction LocalEditResult.Missing
            }

            if (current.localChangeSeq != expectedLocalSeq ||
                current.serverRevision != expectedServerRevision
            ) {
                return@withTransaction LocalEditResult.StaleEditor
            }

            val nextSeq = current.localChangeSeq + 1L
            val changed = current.copy(
                title = newTitle,
                body = newBody,
                localChangeSeq = nextSeq,
                syncState = "PENDING",
                updatedAtEpochMs = now
                // KHÔNG sửa serverRevision ở thao tác local.
            )

            check(dao.updateNote(changed) == 1)

            dao.insertEdit(
                PendingNoteEditEntity(
                    operationId = operationId,
                    accountId = accountId,
                    noteId = noteId,
                    localChangeSeq = nextSeq,
                    baseServerRevision = current.serverRevision,
                    title = newTitle,
                    body = newBody,
                    createdAtEpochMs = now
                )
            )

            LocalEditResult.SavedLocally(
                operationId = operationId,
                newLocalSeq = nextSeq
            )
        }
    }
}
```

**Đây là phần đầu của class Repository**. Các hàm `applyDownloaded` và `acknowledgeEdit` ở các mục kế tiếp được **thêm vào cùng class** khi tích hợp, không định nghĩa lại `class OfflineNotesRepository` lần nữa.

### 7.4. Những điều transaction bảo đảm

Giả sử trước khi lưu:
 
```text
A/N01:
  body="Học Room cơ bản"
  serverRevision=10
  localChangeSeq=0
  syncState=SYNCED
  outbox chưa có R1
```

Sau khi `saveLocalEdit(A,N01, expectedLocalSeq=0, ... )` trả `SavedLocally`:

```text
A/N01:
  body="Học Room transaction"
  serverRevision=10           <-- KHÔNG tự tăng
  localChangeSeq=1           <-- TĂNG
  syncState=PENDING

pending_note_edits:
  R1: account=A, note=N01, localChangeSeq=1,
      baseServerRevision=10, state=PENDING
```

Một coroutine khác chỉ có thể quan sát trạng thái đã commit nhất quán. Nếu insert outbox thất bại do trùng ID, transaction rollback cả UPDATE note; không để nội dung mới bị tách khỏi ý định gửi.

**Giới hạn:** Mẫu **cho phép nhiều local edits liên tiếp**, mỗi edit là một operation có `localChangeSeq` tăng. Upload coordinator phải gửi/merge những operation cùng note **đúng thứ tự**, không gửi song song R1/R2 cùng base version rồi tự cho kết quả nào đến cuối là mới nhất. Bài chính tập trung vào bảo vệ download; chính sách coalesce/serialize upload cần thiết kế riêng trước khi phát hành sản phẩm.

### 7.5. Không giữ HTTP trong transaction

Sai:
 
```kotlin
db.withTransaction {
    val current = dao.getNote("A", "N01")
    val downloaded = api.getNote("N01") // SAI: mạng trong transaction!
    dao.updateNote(convert(downloaded))
}
```

Đúng: **gọi mạng trước**, sau đó kiểm tra lại dữ liệu **hiện tại** và ghi trong transaction:
 
```text
GET response ở ngoài transaction
           |
           v
Room.withTransaction:
    đọc current + outbox
    kiểm tra điều kiện áp dụng
    ghi hoặc bỏ qua
COMMIT
```

Kể cả GET mất 30 giây, Room transaction chỉ chạy trong thời gian ngắn cần thiết để kiểm tra và ghi.

## 8. Áp dụng bản tải về: kiểm tra dirty và version ngay khi ghi Room

Đây là **phần cốt lõi** của bài. Không quyết định ghi response ngay lúc request bắt đầu, vì dữ liệu ở Room có thể đổi trong thời gian mạng trả kết quả.

### 8.1. DTO bản server

Trong ví dụ, một bản trả về server có revision số tăng theo **cùng tài khoản và cùng note**:

```kotlin
package com.example.learning.offline

data class RemoteNoteSnapshot(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val serverRevision: Long,
    val serverUpdatedAtEpochMs: Long
)

enum class ApplyDownloadResult {
    INSERTED,
    UPDATED,
    IGNORED_LOCAL_PENDING,
    IGNORED_STALE_OR_DUPLICATE,
    RESTORE_REQUIRES_EXPLICIT_EVENT
}
```

**Giới hạn:** `RemoteNoteSnapshot` mô tả một **note đang tồn tại** có payload đầy đủ. Sự kiện **xóa** có thể chỉ mang ID, revision và thời điểm xóa; sẽ được xử lý riêng trong mục 11. Không giả định tombstone từ server cũng chứa title/body.

### 8.2. Thêm hàm applyDownloaded vào Repository

Đoạn sau được **thêm bên trong `class OfflineNotesRepository` ở mục 7**, không tạo class trùng. Nó sử dụng `db` và `dao` đã có trong class:

```kotlin
suspend fun applyDownloaded(
    expectedAccountId: String,
    incoming: RemoteNoteSnapshot
): ApplyDownloadResult {
    require(expectedAccountId.isNotBlank())
    require(incoming.accountId == expectedAccountId) {
        "Response không thuộc tài khoản đang đồng bộ"
    }
    require(incoming.serverRevision >= 0L)

    return db.withTransaction {
        val current = dao.getNote(
            expectedAccountId,
            incoming.noteId
        )
        val hasPending = dao.countUnresolvedEdits(
            expectedAccountId,
            incoming.noteId
        ) > 0

        // Ưu tiên không làm mất dữ liệu local, kể cả khi
        // trạng thái note và outbox tạm lệch nhau do dữ liệu cũ.
        if (hasPending ||
            (current != null && current.syncState != "SYNCED")
        ) {
            return@withTransaction ApplyDownloadResult.IGNORED_LOCAL_PENDING
        }

        if (current == null) {
            // Chỉ an toàn khi không có tombstone cần giữ cho
            // ID này; xem mục 11 về chống resurrect.
            dao.insertNote(
                NoteEntity(
                    accountId = expectedAccountId,
                    noteId = incoming.noteId,
                    title = incoming.title,
                    body = incoming.body,
                    serverRevision = incoming.serverRevision,
                    localChangeSeq = 0L,
                    syncState = "SYNCED",
                    isDeleted = false,
                    updatedAtEpochMs = incoming.serverUpdatedAtEpochMs
                )
            )
            return@withTransaction ApplyDownloadResult.INSERTED
        }

        // Không dùng upsert bản "còn sống" làm sống lại
        // note đã có tombstone local/server.
        if (current.isDeleted) {
            return@withTransaction ApplyDownloadResult.RESTORE_REQUIRES_EXPLICIT_EVENT
        }

        val storedRevision = current.serverRevision
        if (storedRevision != null &&
            incoming.serverRevision <= storedRevision
        ) {
            return@withTransaction ApplyDownloadResult.IGNORED_STALE_OR_DUPLICATE
        }

        check(
            dao.updateNote(
                current.copy(
                    title = incoming.title,
                    body = incoming.body,
                    serverRevision = incoming.serverRevision,
                    syncState = "SYNCED",
                    updatedAtEpochMs = incoming.serverUpdatedAtEpochMs
                    // Giữ nguyên localChangeSeq.
                )
            ) == 1
        )

        ApplyDownloadResult.UPDATED
    }
}
```

### 8.3. Phân tích từng nhánh

| Điều kiện tại **thời điểm transaction ghi** | Hành động | Tác dụng |
| --- | --- | --- |
| Có operation PENDING/IN_FLIGHT/CONFLICT | Bỏ qua việc ghi content server | Giữ sửa local và metadata outbox |
| `syncState != SYNCED` kể cả chưa tìm thấy outbox | Bỏ qua và cảnh báo để kiểm tra dữ liệu | Fail-safe thay vì chấp nhận overwrite |
| Chưa có note, không có tombstone/operation | Insert bản server | Tạo cache local lần đầu |
| Note có `isDeleted=true` | Không upsert bản sống | Tránh “resurrect” nếu chưa có sự kiện restore hợp lệ |
| Snapshot version **nhỏ hơn** bản local đã thấy | Bỏ qua | Chống response cũ đến muộn |
| Snapshot version **bằng** bản local đã thấy | Bỏ qua | Replay không làm thay đổi UI |
| Snapshot version **lớn hơn**, note sạch | Ghi nội dung/version mới | Đồng bộ một bản server mới thật sự |

**Điểm quan trọng nhất:** Hàm **đọc current note, đọc outbox và UPDATE** đều nằm trong **một `withTransaction`**. Nếu một local edit hoàn tất trước transaction apply, apply sẽ thấy dirty/pending và bỏ qua. Nếu transaction apply hoàn tất trước local edit, local edit sẽ sửa trên phiên bản mới đã được lưu; không có write thứ ba lấy dữ liệu đọc trước đó rồi ghi đè thiếu điều kiện.

### 8.4. Không kiểm tra bên ngoài transaction rồi mới UPDATE

Mẫu sai:

```kotlin
// SAI: điều kiện có thể đổi sau dòng kiểm tra.
val current = dao.getNote(accountId, noteId)

if (current?.syncState == "SYNCED") {
    // Người dùng có thể sửa ghi chú ngay ở khoảng hở này.
    dao.updateNote(
        current.copy(body = downloaded.body)
    )
}
```

Đây là lỗi **time-of-check to time-of-use (TOCTOU)**. Giữa SELECT và UPDATE, một coroutine khác có thể lưu bản mới, làm điều kiện đã đọc không còn đúng.

Đối với một số luồng ghi phức tạp, có thể dùng một câu `UPDATE ... WHERE syncState='SYNCED' AND serverRevision < :incomingVersion AND NOT EXISTS (...)` như thao tác **compare-and-set** trong SQL. Nhưng nếu còn cần insert khi row chưa tồn tại, đánh dấu conflict và cập nhật cursor, transaction vẫn là ranh giới tự nhiên và dễ kiểm thử.

### 8.5. Version bằng nhau nhưng payload khác nhau?

Ví dụ Room đang giữ `serverRevision=10`, `body="X"`; response trả `revision=10` nhưng `body="Y"`. Nếu backend đã **cam kết revision đổi khi nội dung đổi**, đây là một dấu hiệu **vi phạm contract/cache không nhất quán**. Không coi “response đến muộn” là lý do để thay X bằng Y mà không kiểm tra.

Có thể:
- bỏ qua bản bằng version như code;
- ghi metadata chẩn đoán không chứa nội dung nhạy cảm;
- yêu cầu full re-fetch khi không có local pending;
- điều tra server có thực sự tăng revision cho mọi thay đổi cần đồng bộ không.

Không dùng `updatedAtEpochMs` để lách một revision đã bằng nhau nếu contract nói revision là nguồn so sánh chính.

### 8.6. Ghi chú chưa có ở local: điều kiện của insert

Nhánh `current == null` **chỉ an toàn** khi note chưa từng được biết đến trên thiết bị **hoặc** quá trình rebootstrap đã được xác nhận hợp lệ. Nếu ứng dụng đã xóa local một note và **purge cả tombstone**, một response cũ có thể làm note sống lại vì Room không còn bằng chứng xóa.

Vì thế không purge tombstone tùy tiện. Khi thiết kế sync theo delta/cursor, phải giữ đủ tombstone/version hoặc dùng snapshot đầy đủ có quy tắc đồng bộ cho đến khi những response cũ không thể được áp dụng nữa. Bài chính giữ record đã xóa bằng `isDeleted=true`.

## 9. Ba thứ tự sự kiện và kết quả đúng

### 9.1. Case A: GET cũ về sau local edit

```text
T0 Room: A/N01 body="Cũ", serverRevision=10,
          localChangeSeq=0, SYNCED

T1 GET A/N01 -> snapshot rev10 (chưa trả đến app)

T2 saveLocalEdit:
     body="Mới"
     localChangeSeq=1
     syncState=PENDING
     INSERT R1(baseServerRevision=10, seq=1)
   COMMIT

T3 response GET rev10 đến -> applyDownloaded:
     current.syncState=PENDING
     outbox có R1
     -> IGNORED_LOCAL_PENDING

Kết quả: body="Mới", R1 vẫn PENDING.
```

Việc version server vẫn bằng 10 không gây nhầm: chính **dirty/outbox** bảo vệ nội dung local.

### 9.2. Case B: hai GET đến ngược thứ tự phiên bản

```text
T0 Room: A/N01 rev10, SYNCED, không outbox
T1 GET #A lấy rev11 nhưng response chậm
T2 GET #B lấy rev12 và trả đến trước
T3 applyDownloaded(rev12) -> UPDATED, Room rev12
T4 applyDownloaded(rev11) -> IGNORED_STALE_OR_DUPLICATE

Kết quả: Room rev12, không lùi về rev11.
```

Một hàng không có sửa local vẫn cần **server revision guard**. Chỉ guard dirty thì case này vẫn bị mất bản mới hơn trên server.

### 9.3. Case C: GET mới đến trước khi người dùng sửa

```text
T0 Room: rev10, SYNCED
T1 GET rev11 -> applyDownloaded -> Room rev11
T2 Form người dùng mở từ rev11, lưu nội dung mới
   -> localChangeSeq=1
   -> serverRevision vẫn là 11
   -> outbox R1 baseServerRevision=11
```

Đây là thứ tự hợp lệ: local edit được tạo từ version mới đã biết. Nếu form người dùng **đã mở từ rev10** trước T1, Repository cần so sánh cả `expectedServerRevision=10` từ form với `current.serverRevision=11`. Code `saveLocalEdit` của mục 7 làm điều đó và trả `StaleEditor` để không âm thầm ghi đè bản vừa tải.

### 9.4. Case D: hai thao tác Room tranh nhau ghi

Nếu hai coroutine cùng:
- `applyDownloaded(rev11)` và
- `saveLocalEdit(... expectedServerRevision=10)`,

các transaction được Room sắp xếp; chỉ một transaction ghi trước. Những kết quả hợp lệ:

| Ai commit trước? | Transaction sau nhìn thấy | Kết quả |
| --- | --- | --- |
| Local edit | Note PENDING, có outbox | Download bỏ qua; giữ sửa local |
| Download | serverRevision=11, note SYNCED | Form dựa rev10 nhận StaleEditor, giữ bản nháp ở UI |

Không có kết quả hợp lệ “người dùng lưu thành công rồi sau đó GET cũ ghi đè nội dung”.

## 10. ACK cũ về sau một lần sửa mới: bảo vệ localChangeSeq

Chặn stale **download** chưa đủ. Ứng dụng có thể có **HTTP PATCH đã gửi** đang chờ response, trong lúc người dùng tiếp tục sửa note.

### 10.1. Kịch bản ACK lỗi nếu không kiểm tra

```text
T0 A/N01 serverRevision=10, localChangeSeq=0

T1 Người dùng lưu "Bản 1":
   Room localChangeSeq=1, outbox R1, syncState=PENDING

T2 Worker gửi R1 lên server (base rev10)

T3 Người dùng lưu tiếp "Bản 2":
   Room localChangeSeq=2, outbox R2, syncState=PENDING

T4 Server xử lý R1 -> serverRevision=11
   ACK R1 đến muộn

Sai:
   Room.replace(noteFromAckR1)
   hoặc syncState=SYNCED chỉ vì R1 được ACK
   -> "Bản 2" biến mất/được đánh dấu đồng bộ sai

Đúng:
   ACK R1 nhưng current.localChangeSeq=2 > R1.localChangeSeq=1
   -> KHÔNG thay nội dung Bản 2
   -> giữ note PENDING vì còn R2
   -> chỉ cập nhật metadata version server có bằng chứng
```

### 10.2. Hàm ACK kiểm tra operation và bản local hiện tại

Giả sử server đã xác nhận R1 thành công và trả `newServerRevision=11`. Thêm hàm vào **cùng Repository**:

```kotlin
suspend fun acknowledgeEdit(
    accountId: String,
    operationId: String,
    newServerRevision: Long
): Boolean {
    require(accountId.isNotBlank())
    require(newServerRevision >= 0L)

    return db.withTransaction {
        val operation = dao.getEdit(accountId, operationId)
            ?: return@withTransaction false

        if (operation.state == "ACKED") {
            // ACK trùng; operation đã được ghi nhận.
            return@withTransaction true
        }

        val acked = dao.markEditAcked(accountId, operationId)
        if (acked != 1) {
            // Ví dụ operation đang CONFLICT, không tự đánh dấu đã ACK.
            return@withTransaction false
        }

        val current = checkNotNull(
            dao.getNote(accountId, operation.noteId)
        ) {
            "ACK hợp lệ nhưng không còn note: phải rollback để đối chiếu"
        }

        val stillUnresolved = dao.countUnresolvedEdits(
            accountId, operation.noteId
        ) > 0

        val thisIsLatestEdit =
            current.localChangeSeq == operation.localChangeSeq

        val canMarkSynced =
            thisIsLatestEdit &&
            !stillUnresolved &&
            current.syncState != "CONFLICT"

        val lastKnown = current.serverRevision ?: -1L
        val highestKnownRevision =
            maxOf(lastKnown, newServerRevision)

        check(
            dao.updateNote(
                current.copy(
                    // KHÔNG thay title/body bằng payload R1.
                    serverRevision = highestKnownRevision,
                    syncState = when {
                        canMarkSynced -> "SYNCED"
                        current.syncState == "CONFLICT" -> "CONFLICT"
                        else -> "PENDING"
                    }
                )
            ) == 1
        )
        true
    }
}
```

**Cảnh báo ranh giới:** Code trên minh họa việc **không ghi đè nội dung mới khi ACK bản cũ**. Nó không tự tính lại `baseServerRevision` cho R2. Nếu R2 được tạo khi serverRevision còn 10 mà R1 đã làm server lên 11, coordinator phải **tuần tự hóa uploads** và chuẩn bị điều kiện gửi tiếp dựa trên ACK R1 theo contract. Không gửi R2 với `If-Match` cũ nếu backend yêu cầu version mới, và không tự sửa fingerprint/idempotency key của một request đã từng phát đi.

Nếu server canonicalize nội dung khi xử lý R1 (ví dụ chuẩn hóa markdown), chỉ có thể áp dụng nội dung từ response ACK khi **R1 vẫn là bản edit mới nhất, không còn pending khác, account/version hợp lệ**; không để ACK bản cũ đổi body của R2.

### 10.3. ACK duplicate phải idempotent

Nếu HTTP response R1 bị mất sau server commit:
- R1 vẫn PENDING hoặc IN_FLIGHT trong Room.
- WorkManager retry **cùng operationId R1**.
- Backend cần contract idempotent, không tạo update mới không kiểm soát.
- Khi app nhận ACK đúng, `acknowledgeEdit` đánh dấu R1 đã xử lý.
- Nếu cùng ACK đến thêm lần nữa, hàm thấy trạng thái ACKED và không làm note lùi phiên bản.

**Không tạo operation ID mới mỗi lần Worker chạy**, vì thế backend không thể nhận ra đó là retry cùng một yêu cầu cũ.

### 10.4. Vì sao chỉ so sánh serverRevision ở ACK chưa đủ?

R1 ACK v11 có thể là một phiên bản server **mới** so với revision 10 đang lưu. Nhưng nội dung **localChangeSeq=2** trên thiết bị vẫn mới hơn phần nội dung đã gửi trong R1. Không có phép so sánh số `11 > 2` nào có ý nghĩa, vì một số là version **server**, số còn lại là version **local**.

Phải so sánh **localChangeSeq của operation được ACK** với **localChangeSeq hiện hành của note**; đó là lý do cần cả hai trường và operation snapshot.

## 11. Bản tải là tombstone, bản local là xóa hoặc bản sửa pending

### 11.1. Xóa mềm không phải biến mất khỏi toàn bộ hệ thống

Nếu người dùng xóa note offline:
- Room giữ một bản ghi `isDeleted=true`;
- cùng transaction phải ghi operation `DELETE` trong outbox (bài chính chỉ minh họa entity outbox UPDATE);
- UI lọc `isDeleted = 0` nên note biến khỏi danh sách ngay;
- WorkManager gửi yêu cầu xóa khi có mạng;
- server ghi tombstone/change event để thiết bị khác biết việc xóa.

**Không** dùng `DELETE FROM notes WHERE noteId=...` rồi không lưu thông tin nào khác: một snapshot tải cũ có thể insert lại note vì Room không còn biết nó đã bị xóa.

### 11.2. Khi server gửi sự kiện xóa

Khác `RemoteNoteSnapshot`, một event xóa có thể là:

```kotlin
data class RemoteDeleteEvent(
    val accountId: String,
    val noteId: String,
    val serverRevision: Long,
    val deletedAtEpochMs: Long
)
```

Quy tắc apply an toàn:
1. Kiểm tra accountId được xác thực.
2. Trong **Room transaction**, đọc note và outbox.
3. Nếu local có sửa/xóa pending, **không xóa nội dung local**. Ghi nhận event cần hòa giải hoặc phiên bản remote shadow theo hợp đồng đồng bộ.
4. Nếu note sạch và server revision của tombstone lớn hơn revision đã lưu, cập nhật `isDeleted=true`, `serverRevision` và tùy chính sách xóa/scrub nội dung nhạy cảm.
5. Nếu chưa có note, lưu một tombstone tối thiểu để một snapshot cũ không insert lại cùng ID sau đó.
6. Không dùng sự vắng mặt trong **một trang GET** làm bằng chứng note đã xóa.

Có thể dùng bảng `note_tombstones(accountId,noteId,serverRevision)` tách biệt nếu sản phẩm muốn purge nội dung nhưng giữ metadata đồng bộ. Ví dụ bài chính chọn giữ note row với `isDeleted` để đơn giản.

### 11.3. Nếu server gửi UPSERT rev12 cho note local đã xóa?

Giả sử:
- local A/N01 `isDeleted=true`, `syncState=PENDING` với operation DELETE chưa gửi;
- API GET trả UPSERT `rev12`.

Quy tắc bảo toàn local:
- **không** xóa tombstone local hay hiển thị lại note;
- giữ operation DELETE;
- server có thể từ chối DELETE theo `If-Match` nếu note đã được sửa trên thiết bị khác;
- lúc đó chuyển sang conflict/merge theo chính sách đã công bố, không tự quyết định rằng UPSERT mới hơn phải thắng.

Nếu note **đã xóa và đồng bộ thành công** rồi server có một sự kiện **RESTORE** hợp lệ, ứng dụng có thể khôi phục theo contract riêng. Một UPSERT bất kỳ từ response cũ **không** đủ bằng chứng để tự phục hồi note đã xóa.

### 11.4. Không xóa sạch bảng rồi tải lại

Mẫu sai khi full refresh:
 
```kotlin
db.withTransaction {
    dao.deleteAllNotesForAccount(accountId)
    dao.insertAll(downloadedSnapshots)
}
```

Đoạn này là **anti-pattern minh họa** (hai method chưa khai báo trong DAO demo). Dù chạy atomic, nó vẫn có thể **xóa nội dung local mới và outbox** nếu chỉ dựa vào snapshot server. Atomic không đồng nghĩa **đúng nghiệp vụ**.

Thay vào đó, cần:
- phân biệt tập dữ liệu server **có đầy đủ thật hay không**;
- merge từng note theo trạng thái pending/revision;
- giữ pending local creates/updates/deletes;
- xử lý tombstone server và full snapshot theo cursor/sequence;
- chỉ dọn note server không còn tồn tại khi có bằng chứng snapshot authoritative và không có local pending.

## 12. Delta sync, cursor và trường hợp bỏ qua download

### 12.1. Bỏ qua nội dung không có nghĩa được quên sự kiện

Trong phần `applyDownloaded`, khi note đang PENDING, hàm trả `IGNORED_LOCAL_PENDING` để **không ghi đè nội dung**. Với một GET đơn lẻ, app có thể tải lại sau khi xử lý pending. Nhưng với **change feed theo cursor**, cần cẩn thận hơn:

```text
GET /changes?cursor=c10
  -> nhận UPSERT A/N01 serverRevision=12
  -> local A/N01 đang PENDING, giữ nội dung mới
  -> client tiến cursor đến c12
```

Nếu chỉ bỏ qua UPSERT rồi **vẫn tiến cursor** mà không lưu bằng chứng về sự kiện đã thấy hoặc không có cơ chế reconciliation tiếp theo, sự kiện rev12 có thể **không bao giờ được nhìn lại** qua feed.

Giải pháp thiết kế:
- **staging remote shadow:** lưu version/payload hoặc metadata conflict tối thiểu của event bị giữ lại, cùng transaction với cursor;
- **mark NEEDS_RECONCILE:** ghi trạng thái bắt buộc re-fetch riêng note đó sau khi local pending xử lý, trước khi coi sync hoàn chỉnh;
- **không tiến cursor** nếu chưa có cách bảo đảm event sẽ được xử lý lại;
- nếu API có snapshot authoritative/re-fetch-on-conflict và `If-Match`, định nghĩa rõ lộ trình hòa giải trước khi ACK cursor.

### 12.2. Transaction cho một trang change feed

```text
fetch page ngoài transaction
  changes=[upsert N01, deleted N02, ...]
  nextCursor=c12

Room.withTransaction {
  assert storedCursor == requestedCursor
  for event in page:
    if note is clean and event is newer:
       apply event
    else if local pending:
       persist remoteShadow/NEEDS_RECONCILE (không đổi content)
  write cursor=c12
}

COMMIT -> mọi thay đổi hoặc staging + cursor cùng bền vững
```

Các operation trên phải dùng **cùng RoomDatabase**. Nếu fetch từ mạng bên trong transaction, transaction có thể giữ khóa quá lâu. Nếu apply event rồi ghi cursor trong **hai transaction**, crash ở giữa có thể khiến re-play; re-play phải idempotent, nhưng ngược lại ghi cursor trước khi apply thì có thể bỏ sót sự kiện.

### 12.3. Nếu hai sync worker chạy song song?

Giả sử worker 1 đọc cursor c10 và đang apply page, worker 2 cũng đọc c10:
- transaction cần kiểm tra cursor hiện tại bằng giá trị đã đọc trước đó;
- nếu cursor đã đổi, một worker nên hủy apply page và tải lại từ cursor mới;
- note revision guard vẫn tránh lùi phiên bản, nhưng cursor race cần checkpoint riêng;
- serialize sync theo account bằng unique work hoặc mutex/DB protocol phù hợp; không chỉ dùng một mutex trong RAM nếu WorkManager có thể restart/process chết.

### 12.4. Khi cursor hết hạn

Nếu server chỉ giữ change log một khoảng thời gian, thiết bị offline rất lâu có thể nhận lỗi như `410 SYNC_CURSOR_EXPIRED` theo API contract cụ thể. Khi đó cần full rebootstrap:
1. Giữ các operation local đang pending.
2. Lấy snapshot **đầy đủ, được chứng minh nhất quán** theo hợp đồng server.
3. Merge snapshot với local dirty/tombstone thay vì xóa toàn bảng.
4. Ghi cursor snapshot mới cùng transaction áp dụng/staging dữ liệu.
5. Tái khởi động upload/reconciliation còn tồn đọng.

**Không** coi “GET không trả note N01” ở một trang hoặc trong một lần lỗi timeout là bằng chứng N01 cần xóa local.

## 13. Upload outbox qua WorkManager và giải quyết xung đột server

### 13.1. Ghi local trước, lên lịch gửi sau

Sau khi `saveLocalEdit` trả `SavedLocally`, app có thể kích hoạt WorkManager để gửi những operation đang chờ. **Trình tự an toàn**:

```text
Người dùng nhấn Lưu
        |
        v
Repository.saveLocalEdit()
  Room transaction:
    UPDATE note -> PENDING
    INSERT outbox R1
        |
        v
COMMIT thành công
        |
        v
Thông báo "Đã lưu trên thiết bị"
        |
        v
WorkManager được lập lịch
        |
        v
Worker đọc outbox từ Room, gửi R1
        |
        +-- Server ACK -> acknowledgeEdit()
        +-- Timeout    -> giữ R1, retry cùng operationId
        +-- 412/409    -> giữ R1, đánh dấu conflict
        +-- 401        -> chờ auth phù hợp, không gửi nhầm account
```

**Không đợi HTTP mới lưu vào Room.** Điều đó phá trải nghiệm offline và có thể làm mất sửa đổi khi mạng không hoạt động.

### 13.2. Lập lịch khi có mạng

Ví dụ dùng một Worker đã được đăng ký dependency đúng:

```kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun schedulePendingNoteSync(context: Context) {
    val request = OneTimeWorkRequestBuilder<NoteSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "pending-note-sync",
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
}
```

`NoteSyncWorker` là class phải được tạo riêng ở module WorkManager. Đoạn trên là **hàm lập lịch minh họa**, không phải class Worker hoàn chỉnh. `APPEND_OR_REPLACE` giúp trigger mới được xếp sau work đang chạy, tránh mất cơ hội drain queue khi một operation mới được insert vào lúc Worker gần kết thúc. Với tần suất thao tác cao, cần coalesce trigger và kiểm soát độ dài work chain. `KEEP` cũng có thể dùng nếu bạn thiết kế được cách đánh thức Worker lại khi queue có phần tử mới đúng thời điểm Worker chuẩn bị trả success.

### 13.3. Lựa chọn trạng thái của operation

Một outbox có thể có:

| State | Khi nào dùng | Có được GET ghi đè content local không? |
| --- | --- | --- |
| `PENDING` | Operation đã lưu, chưa gửi hoặc chuẩn bị retry | Không |
| `IN_FLIGHT` | Worker đã nhận quyền gửi operation này | Không |
| `CONFLICT` | Server trả 409/412 hoặc cần hòa giải | Không |
| `ACKED` | Đã nhận ACK đúng contract và commit local | Có thể, **nếu note không còn operation khác và revision mới hơn** |

Khi WorkManager retry hoặc process bị kill, một operation `IN_FLIGHT` bị bỏ dở cần chính sách **lease/recovery** để có thể gửi lại. Không cho operation mắc kẹt vĩnh viễn chỉ vì state trong Room là IN_FLIGHT. Một cơ chế thường dùng là `claimedAt`/`leaseExpiresAt` cùng owner Worker, rồi cho phép tái nhận công việc khi lease hết hạn.

### 13.4. Gửi theo thứ tự cho cùng note

Hãy xem R1 và R2:
 
```text
R1: localChangeSeq=1, baseServerRevision=10
R2: localChangeSeq=2, baseServerRevision=10
```

Nếu gửi đồng thời:
- R1 có thể tạo server rev11;
- R2 vẫn `If-Match rev10`, có thể bị 412;
- hoặc nếu server không kiểm tra version, response đến cuối có thể đảo ý định người dùng.

Vì vậy:
1. Chọn operations theo **(accountId,noteId,localChangeSeq)**.
2. Với cùng note, **chỉ có một mutation in-flight tại một thời điểm**.
3. Khi R1 ACK thành rev11, R2 **chưa từng được gửi** có thể được chuẩn bị từ base rev11 nếu không có thay đổi khác trên server và contract cho phép.
4. Nếu có thay đổi mới từ thiết bị khác, rebase tự động có thể gây mất dữ liệu; **không** âm thầm sửa precondition của một operation đã gửi.
5. Khi retry R1 do timeout, giữ cùng ID, payload và fingerprint, để server biết đây là **cùng operation**.
6. Nếu sản phẩm chọn coalesce nhiều edits thành một operation cuối, chỉ thay/xóa operations **chắc chắn chưa dispatch**; operations đã có thể được server nhận phải được xử lý/đối chiếu trước.

Bài mẫu chỉ hiện thực **phần lưu outbox và ACK được bảo vệ**. Không xem một vòng `for (op in pending) api.patch(op)` là thuật toán sync production đầy đủ khi có concurrency, nhiều account và network failures.

### 13.5. Dùng If-Match và 412 để ngăn lost update trên server

Nếu backend có ETag strong:
 
```http
PATCH /v1/notes/N01 HTTP/1.1
Authorization: Bearer <token-cua-account-A>
If-Match: "s10"
Idempotency-Key: R1
Content-Type: application/json

{"title":"Ôn tập","body":"Học Room transaction"}
```

Giá trị `"s10"` là **ETag string** đã được backend cung cấp, không phải giá trị Long của ví dụ `serverRevision=10`. Trong triển khai thật, DTO/entity/outbox phải giữ riêng `serverEtag` hoặc ánh xạ theo contract nếu API dùng ETag. **Không** tự chế `If-Match: "s10"` từ `Long 10` trừ khi backend định nghĩa cách tạo ETag như vậy.

Theo HTTP semantics, `If-Match` bảo vệ một mutation khỏi ghi đè representation đã đổi; nếu không khớp, server thường trả `412 Precondition Failed`. Một server cũng có thể dùng một field `baseRevision` trong body thay cho precondition HTTP, nếu contract đã được thiết kế phù hợp.

Khi 412:
- **không** thay Room bằng nội dung server và mất local edit;
- giữ operation/payload để người dùng giải quyết;
- có thể lưu bản server hiện tại vào bảng **remote shadow**;
- chỉ sau quyết định merge/giữ một bản hoặc tạo bản sao mới mới gửi mutation mới.

### 13.6. Bảng kết quả HTTP và hành động

| Kết quả | Hành động với outbox | Hành động với note |
| --- | --- | --- |
| 200/204 đã commit theo contract | ACK đúng operation ID trong transaction | Chỉ đánh SYNCED nếu không có sửa mới hơn |
| 202 Accepted | Chờ xác nhận hoàn tất theo contract | Giữ PENDING/IN_FLIGHT |
| 401 | Đăng nhập/refresh token, giữ operation | Không thay content |
| 403 | Không tự retry vô hạn, báo lỗi quyền | Bảo toàn bản nháp local |
| 404 | Xử lý theo API contract; không tự coi success | Bảo toàn state cho tới khi rõ |
| 409/412 | Ghi conflict, chờ hòa giải | Giữ local content |
| 429 | Retry với `Retry-After`/backoff | Giữ content và outbox |
| 5xx hoặc timeout | Retry cùng operationId | Không kết luận server chưa commit |
| Network unavailable | Worker dời việc | UI vẫn đọc Room |

WorkManager **có thể chạy lại**. Nó giúp lập lịch bền vững, **không đảm bảo chính xác một lần gọi HTTP**. API phải xử lý retry idempotently hoặc có nghiệp vụ an toàn với request lặp.

### 13.7. Auth và chuyển tài khoản

Nếu tài khoản **A** có R1 pending, nhưng người dùng chuyển sang tài khoản B:
- Worker không được lấy access token của B để gửi R1;
- query outbox phải lọc `accountId=A` và kiểm tra token thực sự thuộc A;
- UI B chỉ đọc note B; noteId N01 có thể trùng giữa hai tài khoản;
- khi logout, lưu trữ operation A ở vùng dữ liệu đã được phân tách/bảo vệ hoặc xử lý theo chính sách tài khoản, không trộn và không phát tán payload A.

Không xóa những sửa đổi của A chỉ vì app đang hiển thị B sau đổi tài khoản.

## 14. ViewModel và Compose: “lưu trên máy” khác “đã đồng bộ”

### 14.1. UI đọc một nguồn sự thật

DAO có:

```kotlin
fun observeVisibleNotes(accountId: String): Flow<List<NoteEntity>>
```

ViewModel nên công bố luồng đó thay vì trộn một danh sách API vào UI rồi ghi Room sau. Ví dụ:

```kotlin
package com.example.learning.offline

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class OfflineNotesViewModel(
    private val accountId: String,
    private val repository: OfflineNotesRepository,
    private val scheduleSync: () -> Unit
) : ViewModel() {

    val notes: StateFlow<List<NoteEntity>> =
        repository.observeNotes(accountId).stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            emptyList()
        )

    private val _saveMessage = MutableStateFlow<String?>(null)
    val saveMessage: StateFlow<String?> = _saveMessage.asStateFlow()

    fun save(
        noteId: String,
        expectedLocalSeq: Long,
        expectedServerRevision: Long?,
        title: String,
        body: String
    ) {
        viewModelScope.launch {
            val result = repository.saveLocalEdit(
                accountId = accountId,
                noteId = noteId,
                expectedLocalSeq = expectedLocalSeq,
                expectedServerRevision = expectedServerRevision,
                newTitle = title,
                newBody = body
            )

            _saveMessage.value = when (result) {
                is LocalEditResult.SavedLocally -> {
                    scheduleSync()
                    "Đã lưu trên thiết bị. Đang chờ đồng bộ."
                }
                LocalEditResult.Missing ->
                    "Ghi chú không còn tồn tại."
                LocalEditResult.StaleEditor ->
                    "Ghi chú đã thay đổi. Giữ bản nháp và xem lại."
            }
        }
    }
}
```

**Cảnh báo:** Đây là ViewModel ví dụ với dependencies cung cấp qua constructor; khi chạy cần ViewModel factory hoặc Hilt. Không tự tạo database/Repository trong mỗi composable. Nếu Room ném `SQLiteException` (hết bộ nhớ, migration sai...), UI production cần một luồng error rõ ràng và không được tuyên bố đã lưu khi transaction thất bại.

### 14.2. Form không được tự thay text người dùng đang gõ từ Flow

Một bẫy UX khác: response cũ thay state upstream, TextField đang bind trực tiếp vào entity:
 
```kotlin
// SAI trong form sửa:
OutlinedTextField(
    value = note.body,
    onValueChange = { /* chỉ cập nhật đâu đó */ }
)
```

Nếu `note.body` thay đổi do Room Flow khi người dùng đang gõ, nội dung bản nháp có thể bị thay đột ngột. Form cần có **draft riêng** và chụp version khi mở; khi bấm Lưu, Repository kiểm tra liệu dữ liệu gốc có đổi không.

Ví dụ Composable có state bản nháp:

```kotlin
package com.example.learning.offline

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun NoteEditForm(
    note: NoteEntity,
    onSave: (
        noteId: String,
        expectedLocalSeq: Long,
        expectedServerRevision: Long?,
        title: String,
        body: String
    ) -> Unit
) {
    var title by rememberSaveable(note.accountId, note.noteId) {
        mutableStateOf(note.title)
    }
    var body by rememberSaveable(note.accountId, note.noteId) {
        mutableStateOf(note.body)
    }

    // Phiên bản tại thời điểm mở form, giữ nguyên qua recomposition.
    val openedLocalSeq =
        rememberSaveable(note.accountId, note.noteId) {
            note.localChangeSeq
        }
    val openedServerRevision =
        rememberSaveable(note.accountId, note.noteId) {
            note.serverRevision
        }

    Column {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") }
        )
        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Nội dung") }
        )
        Button(
            enabled = title.isNotBlank(),
            onClick = {
                onSave(
                    note.noteId,
                    openedLocalSeq,
                    openedServerRevision,
                    title,
                    body
                )
            }
        ) {
            Text("Lưu trên thiết bị")
        }
    }
}
```

**Đọc đúng hành vi:**
- `rememberSaveable` giữ text người dùng đang gõ trong phiên form.
- Hai version được **chụp khi form khởi tạo**; nếu Room nhận một download mới trong lúc form mở, Repository phát hiện mismatch và trả `StaleEditor`.
- Khi nhận `StaleEditor`, không xóa bản nháp; cho người dùng so sánh/lưu thành bản sao hoặc quyết định merge.
- Sau khi lưu thành công, **đóng phiên editor hoặc tạo phiên mới với version mới**. Nếu giữ mãi openedLocalSeq cũ thì lần lưu tiếp theo sẽ bị từ chối; đây là hành vi bảo vệ đúng nhưng UX cần điều phối.
- Khi đổi account/note, key của `rememberSaveable` khiến draft được khởi tạo cho tài nguyên mới; trong sản phẩm nhiều cửa sổ nên đặt form state theo navigation entry/session rõ ràng.

### 14.3. Danh sách đọc Room Flow trong Compose

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun OfflineNotesList(viewModel: OfflineNotesViewModel) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()
    LazyColumn {
        items(
            items = notes,
            key = { note ->
                note.accountId + "/" + note.noteId
            }
        ) { note ->
            Text(note.title)
        }
    }
}
```

Room commit local edit → Flow phát entity mới → ViewModel cập nhật → Compose recompose. Không cần chờ GET/PATCH thành công để nội dung local xuất hiện.

**Đừng dùng** `LaunchedEffect(Unit)` để gọi `saveLocalEdit` tự động chỉ vì form được hiển thị, vì effect có thể chạy lại khi composition được tạo mới. Lưu phải bắt nguồn từ event người dùng hoặc một quy tắc autosave được thiết kế/throttle rõ.

### 14.4. Ba nhãn cần khác nhau

| Trạng thái thật | Thông báo đúng |
| --- | --- |
| Room transaction mới commit, R1 pending | “Đã lưu trên thiết bị — chờ đồng bộ” |
| Worker đang gửi R1 | “Đang đồng bộ thay đổi…” |
| Server ACK R1 và không có local edit mới hơn | “Đã đồng bộ lên server” |
| Server 412, R1 chưa được chấp nhận | “Có thay đổi khác cần đối chiếu” |
| Download cũ bị bỏ qua | UI vẫn giữ bản local; không coi đó là lỗi người dùng |
| Database transaction thất bại | “Chưa lưu được trên thiết bị; thử lại” |

Nếu UX dùng một biểu tượng “đã lưu” cho cả local và server, người dùng có thể hiểu sai tình trạng của một bản ghi cần đồng bộ giữa nhiều thiết bị.

## 15. Ma trận tình huống xung đột cần thử

Mỗi hàng trong bảng là **một ca độc lập**, không cộng dồn kết quả giữa các ca trừ khi mô tả rõ.

| Ca | Thứ tự sự kiện | Mong đợi |
| --- | --- | --- |
| 1 | GET rev10 bắt đầu → local edit seq1 → GET rev10 đến | Giữ local seq1, outbox R1 |
| 2 | Room sạch rev10 → GET rev12 đến → GET rev11 đến | Cuối cùng Room rev12 |
| 3 | Room sạch rev10 → GET rev11 đến → mở form sửa | Form dựa trên rev11 |
| 4 | Form đã mở rev10 → GET rev11 áp thành công → form bấm Lưu | `StaleEditor`, không ghi đè rev11 |
| 5 | Hai form cùng mở localSeq=0 → form A lưu → form B lưu | Form B nhận `StaleEditor` |
| 6 | Local R1 seq1 → gửi R1 → local R2 seq2 → ACK R1 | Không thay nội dung R2; vẫn PENDING |
| 7 | ACK R1 được xử lý hai lần | Không đổi nội dung/lùi revision |
| 8 | Local DELETE pending → nhận UPSERT server cũ | Giữ tombstone và operation DELETE |
| 9 | Room sạch rev10 → nhận tombstone server rev11 | Mark deleted theo contract |
| 10 | A/N01 dirty, nhận response B/N01 | Không trộn dữ liệu tài khoản |
| 11 | Crash trước commit local edit + outbox | Cả hai rollback |
| 12 | Crash sau commit nhưng trước schedule worker | Outbox vẫn còn; app phải quét/schedule lại |
| 13 | 412 khi upload | Giữ bản local, đánh conflict |
| 14 | GET change feed có pending note, cursor tiến | Phải stage/shadow hoặc có cơ chế không mất event |
| 15 | Full snapshot không chứa note N01 | Không xóa note pending chỉ vì vắng mặt trong snapshot thiếu bảo đảm |
| 16 | Recreate Activity hoặc process kill | Đọc nội dung/outbox từ Room; không dựa vào StateFlow RAM |
| 17 | Server canonicalize ACK của R1, local đã có R2 | Không áp body canonicalized của R1 lên R2 |
| 18 | Tải rev10 đến hai lần | Apply lần hai là no-op nếu dữ liệu sạch đã lưu rev10 |
| 19 | Server trả revision bằng nhưng content khác | Không tự overwrite; điều tra contract |
| 20 | App chuyển account khi Worker đang chạy | Kiểm tra credential/owner trước mỗi request |

## 16. Kiểm thử Room: bảo vệ sửa mới ngay cả khi response đến muộn

### 16.1. Chuẩn bị Android instrumented tests

Các test dưới đây dùng **Room in-memory** trên emulator/thiết bị. Thêm dependency theo cấu hình project:
- Room runtime + compiler qua KSP;
- `androidx.room:room-testing`;
- `androidx.test:core` và `androidx.test.ext:junit`;
- JUnit 4;
- `kotlinx-coroutines-test` nếu dùng `runTest`.

Chạy test dưới `src/androidTest` giúp sử dụng SQLite và code do Room sinh thật, thay vì mock `@Dao` rồi bỏ qua SQL/transaction. Ví dụ không yêu cầu backend sống: `RemoteNoteSnapshot` được tạo trong test để giả lập response tải về.

### 16.2. Bộ test tái hiện đúng thứ tự sự kiện

Tạo `OfflineNotesRepositoryTest.kt`:

```kotlin
package com.example.learning.offline

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OfflineNotesRepositoryTest {
    private lateinit var db: OfflineNotesDatabase
    private lateinit var dao: OfflineNotesDao
    private lateinit var repository: OfflineNotesRepository
    private var nextOperation = 0

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            OfflineNotesDatabase::class.java
        ).build()
        dao = db.notesDao()
        nextOperation = 0
        repository = OfflineNotesRepository(
            db = db,
            nowMillis = { 9_000L },
            newOperationId = { "R" + (++nextOperation) }
        )
    }

    @After
    fun tearDown() {
        db.close()
    }

    private fun note(
        account: String = "A",
        id: String = "N01",
        body: String = "Học Room cơ bản",
        serverRevision: Long = 10L,
        localSeq: Long = 0L,
        syncState: String = "SYNCED",
        isDeleted: Boolean = false
    ) = NoteEntity(
        accountId = account,
        noteId = id,
        title = "Ôn tập",
        body = body,
        serverRevision = serverRevision,
        localChangeSeq = localSeq,
        syncState = syncState,
        isDeleted = isDeleted,
        updatedAtEpochMs = 1_000L
    )

    private fun remote(
        account: String = "A",
        id: String = "N01",
        revision: Long = 10L,
        body: String = "Học Room cơ bản"
    ) = RemoteNoteSnapshot(
        accountId = account,
        noteId = id,
        title = "Ôn tập",
        body = body,
        serverRevision = revision,
        serverUpdatedAtEpochMs = 2_000L
    )

    @Test
    fun oldDownloadCannotOverwriteNewLocalEdit() = runTest {
        dao.insertNote(note())
        val oldResponse = remote(revision = 10L)

        val saved = repository.saveLocalEdit(
            accountId = "A",
            noteId = "N01",
            expectedLocalSeq = 0L,
            expectedServerRevision = 10L,
            newTitle = "Ôn tập",
            newBody = "Học Room transaction"
        )
        assertTrue(saved is LocalEditResult.SavedLocally)

        val apply = repository.applyDownloaded(
            expectedAccountId = "A",
            incoming = oldResponse
        )
        assertEquals(
            ApplyDownloadResult.IGNORED_LOCAL_PENDING,
            apply
        )

        val current = dao.getNote("A", "N01")
        assertNotNull(current)
        assertEquals("Học Room transaction", current?.body)
        assertEquals(10L, current?.serverRevision)
        assertEquals(1L, current?.localChangeSeq)
        assertEquals("PENDING", current?.syncState)

        val pending = dao.unresolvedEdits("A", "N01")
        assertEquals(1, pending.size)
        assertEquals("R1", pending.single().operationId)
        assertEquals(10L, pending.single().baseServerRevision)
    }

    @Test
    fun laterResponseWithOlderRevisionDoesNotRollbackCleanNote() = runTest {
        dao.insertNote(note())

        assertEquals(
            ApplyDownloadResult.UPDATED,
            repository.applyDownloaded(
                "A", remote(revision = 12L, body = "Bản 12")
            )
        )
        assertEquals(
            ApplyDownloadResult.IGNORED_STALE_OR_DUPLICATE,
            repository.applyDownloaded(
                "A", remote(revision = 11L, body = "Bản 11")
            )
        )

        val current = dao.getNote("A", "N01")
        assertEquals("Bản 12", current?.body)
        assertEquals(12L, current?.serverRevision)
    }

    @Test
    fun formOpenedBeforeNewServerRevisionCannotOverwriteIt() = runTest {
        dao.insertNote(note(serverRevision = 10L))
        repository.applyDownloaded(
            "A", remote(revision = 11L, body = "Từ server")
        )

        val save = repository.saveLocalEdit(
            accountId = "A",
            noteId = "N01",
            expectedLocalSeq = 0L,
            expectedServerRevision = 10L, // form mở từ bản cũ
            newTitle = "Ôn tập",
            newBody = "Bản nháp trong form"
        )

        assertEquals(LocalEditResult.StaleEditor, save)
        assertEquals("Từ server", dao.getNote("A", "N01")?.body)
        assertTrue(dao.unresolvedEdits("A", "N01").isEmpty())
    }

    @Test
    fun staleAckDoesNotOverwriteSecondLocalEdit() = runTest {
        dao.insertNote(note())

        val first = repository.saveLocalEdit(
            "A", "N01", 0L, 10L, "Ôn tập", "Bản 1"
        )
        val second = repository.saveLocalEdit(
            "A", "N01", 1L, 10L, "Ôn tập", "Bản 2"
        )
        assertTrue(first is LocalEditResult.SavedLocally)
        assertTrue(second is LocalEditResult.SavedLocally)

        assertTrue(
            repository.acknowledgeEdit(
                accountId = "A",
                operationId = "R1",
                newServerRevision = 11L
            )
        )

        val current = dao.getNote("A", "N01")
        assertEquals("Bản 2", current?.body)
        assertEquals(2L, current?.localChangeSeq)
        assertEquals("PENDING", current?.syncState)
        assertEquals(11L, current?.serverRevision)

        val pending = dao.unresolvedEdits("A", "N01")
        assertEquals(1, pending.size)
        assertEquals("R2", pending.single().operationId)
        assertEquals(
            "ACKED",
            dao.getEdit("A", "R1")?.state
        )
    }

    @Test
    fun deletedNoteIsNotResurrectedByOldUpsert() = runTest {
        dao.insertNote(
            note(isDeleted = true, serverRevision = 11L)
        )

        val result = repository.applyDownloaded(
            "A", remote(revision = 10L, body = "Bản cũ")
        )
        assertEquals(
            ApplyDownloadResult.RESTORE_REQUIRES_EXPLICIT_EVENT,
            result
        )
        assertTrue(dao.getNote("A", "N01")?.isDeleted == true)
    }

    @Test
    fun oneAccountCannotReplaceAnotherAccountsNote() = runTest {
        dao.insertNote(note(account = "A", body = "Riêng A"))
        dao.insertNote(note(account = "B", body = "Riêng B"))

        repository.saveLocalEdit(
            "A", "N01", 0L, 10L, "Ôn tập", "Bản A mới"
        )

        val result = repository.applyDownloaded(
            "B", remote(
                account = "B",
                revision = 11L,
                body = "Bản B mới"
            )
        )
        assertEquals(ApplyDownloadResult.UPDATED, result)

        assertEquals(
            "Bản A mới",
            dao.getNote("A", "N01")?.body
        )
        assertEquals(
            "Bản B mới",
            dao.getNote("B", "N01")?.body
        )
        assertEquals(
            1, dao.unresolvedEdits("A", "N01").size
        )
        assertTrue(dao.unresolvedEdits("B", "N01").isEmpty())
    }

    @Test
    fun duplicateServerRevisionDoesNotOverwritePayload() = runTest {
        dao.insertNote(note(body = "Đã xác nhận rev10"))
        val result = repository.applyDownloaded(
            "A",
            remote(revision = 10L, body = "Payload khác")
        )

        assertEquals(
            ApplyDownloadResult.IGNORED_STALE_OR_DUPLICATE,
            result
        )
        assertEquals(
            "Đã xác nhận rev10",
            dao.getNote("A", "N01")?.body
        )
    }
}
```

**Điểm test quan trọng nhất:** `oldDownloadCannotOverwriteNewLocalEdit` **không cần delay hoặc HTTP thật**. Nó chủ động tạo một bản response cũ, commit local edit trước, rồi gọi apply cũ sau — đây chính xác là thứ tự lỗi cần chống.

**Tính độc lập:** Mỗi `@Test` có database in-memory mới ở `@Before` và đóng ở `@After`. Những số revision của case A không được tự cộng dồn với case B. Các ca cùng ID N01 **chỉ trùng trong từng database riêng** của test.

### 16.3. Những test còn cần bổ sung trước production

- **Concurrent transactions thật:** Dùng `CompletableDeferred` hoặc một test hook để buộc hai coroutine interleave, xác nhận check+write được Room serialize đúng. Đừng chỉ test tuần tự rồi tuyên bố đã chứng minh mọi race.
- **Atomic outbox:** Cố làm `insertEdit` thất bại (ví dụ operation ID trùng) và xác nhận update note rollback; không cho note PENDING mà outbox thiếu.
- **Process death:** Dùng database **trên file**, commit local edit, đóng/mở database, kiểm tra content + outbox còn nguyên. In-memory test **không** chứng minh dữ liệu sống sau process death.
- **ACK R1 twice:** Kiểm tra `acknowledgeEdit` idempotent với duplicate ACK; bản R2 vẫn không bị thay.
- **Delete tombstone:** Xóa mềm pending rồi nhận UPSERT cũ; note vẫn ẩn.
- **Cursor:** Event bị giữ do local pending phải được staged hoặc có cơ chế tải lại, không được mất khi tiến cursor.
- **2 account cùng note ID:** Verify token/account routing ở API integration test, không chỉ Room query.
- **Worker bị dừng:** R1 `IN_FLIGHT` có lease timeout/retry và cùng idempotency key.
- **409/412:** Mock server trả conflict, assert local body giữ nguyên và operation không bị xóa.
- **Response khác thứ tự:** Rev12 đến trước rev11; kết quả cuối rev12 (đã có ví dụ tuần tự mô phỏng).
- **Edit form:** Local draft không bị tự reset khi Flow phát note từ server; expected version stale ngăn ghi đè.

### 16.4. Test giao diện Compose

Một UI test có thể:
1. Mở màn hình hiển thị body “Học Room cơ bản”.
2. Giữ một response GET rev10 chưa apply.
3. Người dùng nhập “Học Room transaction”, bấm Lưu.
4. Kiểm tra nhãn “Đã lưu trên thiết bị”.
5. Áp response GET rev10.
6. Kiểm tra giao diện **vẫn** hiển thị “Học Room transaction” và không hiện thông báo “Đã đồng bộ”.
7. Cho server ACK R1, xác nhận chuyển trạng thái chỉ khi không có local edits mới hơn.

Bài tập này cần injection fake API/repository và Compose testing APIs của project. Mục 16.2 ưu tiên kiểm thử **quy tắc lõi** ở Room; UI test kiểm tra người dùng thật nhìn thấy điều gì.

## 17. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Lưu xong vài giây thì nội dung quay lại bản cũ | GET snapshot cũ được `@Upsert` vô điều kiện | Check dirty/outbox + revision trong `withTransaction` |
| Code có `if (isDirty) return` nhưng thỉnh thoảng vẫn mất chữ | Kiểm tra dirty **ngoài** transaction, rồi UPDATE sau | Đưa SELECT/check/UPDATE vào cùng transaction hoặc CAS SQL |
| Server revision thấp hơn vẫn thay nội dung sạch | Ghi response theo **thứ tự đến** | Bỏ qua incoming.serverRevision không cao hơn stored revision |
| Bản nháp trong TextField biến mất khi Room Flow phát | TextField đọc trực tiếp note entity thay vì draft state | Dùng state form riêng, lưu với expected version |
| ACK R1 làm mất nội dung R2 | Áp payload ACK cũ lên note không kiểm tra local sequence | So sánh `operation.localChangeSeq` với note hiện tại |
| R1 ACK thì UI nói SYNCED dù R2 còn | Chỉ kiểm tra ACK hiện tại, không đếm outbox khác | Mark SYNCED khi thật sự không còn unresolved ops |
| Sau restart note bị đánh PENDING nhưng không sync nữa | Chỉ lưu note, quên outbox do không chung transaction | Transaction note+operation; startup scan outbox |
| Có outbox nhưng note chưa đổi | Ghi outbox và note trong hai transaction | Dùng cùng RoomDatabase transaction |
| GET xóa sạch DB rồi insert snapshot làm mất local edits | Full refresh kiểu replace-all không xét pending | Merge theo note/account/version, giữ outbox/tombstone |
| Xóa note rồi GET cũ làm nó sống lại | Hard delete không giữ tombstone | Giữ tombstone/sequence đủ lâu, explicit restore event |
| Đồng bộ bị treo khi mạng yếu | HTTP bị gọi trong Room transaction | Gọi mạng trước, transaction chỉ đọc/ghi local |
| Người dùng A thấy nội dung B/N01 | Query dùng noteId đơn lẻ | Khóa/query theo `(accountId,noteId)` |
| Version "v9" bị coi mới hơn "v10" | So sánh ETag như string | ETag opaque; chỉ dùng numeric revision nếu server contract có |
| Đồng hồ máy nhanh/chậm làm dữ liệu mới bị xem là cũ | Lấy timestamp local làm concurrency ordering | Server revision + local change sequence |
| R2 bị 412 sau khi R1 đã ACK | Hai operation cùng base revision cũ | Serialize upload, prepare next base theo contract; không tự rebase request đã dispatch |
| Conflict 412 làm note local bị ghi đè | Đồng bộ tự tải bản server và `REPLACE` | Giữ local, stage remote, resolve theo chính sách |
| Change feed cursor tiến nhưng event bị bỏ qua | Local pending bị ignore mà không lưu shadow/marker | Stage event hoặc re-fetch có bảo đảm trước checkpoint |
| Room Flow không đổi sau lưu | Query sai account, write ngoài Room không báo invalidation, UI subscribe sai | Kiểm tra database instance, DAO query, lifecycle và invalidation |
| UI nói “Đã đồng bộ” khi offline | Nhầm Room commit với server ACK | Tách nhãn saved locally/pending/synced/conflict |
| Worker chạy lại gửi mutation hai lần khác nhau | Tạo operation ID mới mỗi lần retry | Giữ idempotency key/operation ID ổn định |
| Sau logout Worker gửi R1 bằng token khác account | Outbox không scope theo account | Recheck owner và auth trước mỗi request |
| App crash khi nâng cấp Room làm mất dữ liệu | Destructive migration fallback | Test migration, giữ schema và outbox, không xóa dữ liệu chưa gửi |
| Test xanh nhưng race vẫn còn | Test chỉ chạy GET trước edit, không mô phỏng GET đến sau | Chủ động tạo thứ tự response cũ đến muộn và test concurrency |
| Body cùng server revision nhưng khác nội dung | Vi phạm giả định monotonic revision/normalization | Bỏ qua và điều tra contract/cache, không chọn tùy tiện |

### 17.1. Quy trình debug trong Android Studio

1. **Xác định chủ sở hữu**: `accountId`, `noteId`, session hiện tại.
2. **Ghi log metadata an toàn**: operationId, localChangeSeq, serverRevision, syncState, kết quả apply. Không log title/body, access token hoặc nội dung nhạy cảm.
3. **Tái hiện order**: tách GET response khỏi thời điểm áp vào Room để dễ test response đến muộn.
4. **Đọc bảng notes và pending_note_edits** bằng Database Inspector trên bản test. Đảm bảo sau local edit có **cả** nội dung mới **và** operation pending.
5. **Xem transaction boundaries**: GET không nằm trong transaction; dirty guard và UPDATE thì có.
6. **Xem luồng UI**: Flow đang được collect từ Room, không phải một state HTTP riêng.
7. **Xem ACK**: chỉ ACK đúng operation; có local edit mới hơn hay không?
8. **Xem sync cursor**: những event bị giữ do pending local có marker/shadow để hòa giải không?
9. **Xem worker**: credential thuộc đúng account; R1 được retry cùng key.
10. **Kiểm tra schema version/migration** nếu lỗi chỉ xuất hiện sau khi nâng cấp app.

### 17.2. Truy vấn SQL hỗ trợ kiểm tra

Ví dụ kiểm tra nội dung metadata của A/N01:

```sql
SELECT accountId, noteId, serverRevision,
       localChangeSeq, syncState, isDeleted
FROM notes
WHERE accountId = 'A' AND noteId = 'N01';
```

Kiểm tra outbox của note:

```sql
SELECT operationId, accountId, noteId,
       localChangeSeq, baseServerRevision, state
FROM pending_note_edits
WHERE accountId = 'A' AND noteId = 'N01'
ORDER BY localChangeSeq ASC;
```

Trong tình huống GET cũ về sau local edit, bản ghi kỳ vọng:

```text
notes:             A | N01 | serverRev=10 | localSeq=1 | PENDING | 0
pending_note_edits: R1 | A | N01 | seq=1 | baseRev=10 | PENDING
```

Nếu không có R1, cần điều tra đường ghi outbox và lịch sử migration; nếu `notes.syncState=SYNCED` nhưng R1 PENDING, cần xử lý inconsistency và bảo vệ nội dung thay vì upsert.

## 18. Bài thực hành: bản tải cũ không được xóa bản mới

### 18.1. Bối cảnh và dữ kiện

Ứng dụng *Sổ tay học Android* dùng Room làm nguồn dữ liệu UI, Retrofit lấy ghi chú từ server, WorkManager gửi những thao tác lưu khi có mạng. Người dùng đang đăng nhập tài khoản **A** và mở ghi chú **N01**.

**Dữ kiện cho bài tập chính** — các ký hiệu và mốc thời gian dưới đây được định nghĩa **riêng cho bài**, không liên hệ với hệ thống nào khác:

| Thuộc tính | Giá trị trước thao tác |
| --- | --- |
| `accountId` | `A` |
| `noteId` | `N01` |
| `title` | `Ôn tập` |
| `body` | `Học Room cơ bản` |
| `serverRevision` | **10** |
| `localChangeSeq` | **0** |
| `syncState` | `SYNCED` |
| `isDeleted` | `false` |
| Operation outbox | **Chưa có** |
| HTTP GET bắt đầu | **T1** |
| Người dùng bấm Lưu | **T2**, sau khi GET bắt đầu |
| HTTP GET cũ trả về | **T3**, sau khi lưu local |
| Nội dung mới của người dùng | `Học Room transaction` |
| Operation mới | `R1`, dựa trên serverRevision **10**, localChangeSeq **1** |

Không có timestamp đồng hồ tuyệt đối trong đề; T1/T2/T3 chỉ diễn tả **thứ tự sự kiện**, không phải số milliseconds.

### 18.2. Yêu cầu phần A — mô hình và transaction

1. Vẽ timeline T1 → T2 → T3, chỉ rõ **khi nào GET được lấy** và **khi nào dữ liệu được ghi vào Room**.
2. Tạo `NoteEntity` có `accountId`, `noteId`, body, serverRevision, localChangeSeq, syncState và isDeleted.
3. Tạo bảng `pending_note_edits` có operationId và bản snapshot của edit.
4. Khai báo DAO để lấy một note theo **(accountId,noteId)** và đếm operation chưa giải quyết của note đó.
5. Viết `saveLocalEdit` cập nhật body mới, tăng localChangeSeq từ 0 lên 1, đặt PENDING và chèn R1 **trong cùng transaction**.
6. Đảm bảo **serverRevision vẫn là 10** sau khi lưu local; không tự tăng lên 11.
7. Chỉ thông báo “Đã lưu trên thiết bị” **sau khi transaction commit thành công**.

### 18.3. Yêu cầu phần B — response đến muộn

8. Mô phỏng server trả `RemoteNoteSnapshot` với body cũ và serverRevision 10.
9. Viết `applyDownloaded` đọc current note, outbox và kiểm tra revision **trong một transaction**.
10. Xác minh response cũ trả `IGNORED_LOCAL_PENDING`, không thay body.
11. Kiểm tra Room còn nội dung “Học Room transaction” và pending operation R1.
12. Viết một test riêng khi Room sạch revision 10, nhận revision 12 rồi nhận revision 11: kết quả cuối **12**.
13. Viết một test form đang mở revision 10, server đã áp revision 11 trước khi form lưu: repository phải trả `StaleEditor` và không xóa bản nháp.

### 18.4. Yêu cầu phần C — ACK muộn

Một ca **độc lập** khác bắt đầu từ trạng thái Room sạch revision 10:

- Người dùng lưu “Bản 1” → R1, localSeq 1.
- Worker bắt đầu gửi R1.
- Người dùng lưu “Bản 2” → R2, localSeq 2.
- Server ACK R1, cấp serverRevision 11.

14. Viết hàm ACK theo accountId/operationId.
15. Khi ACK R1, đánh R1 đã xử lý nhưng **không** ghi body của R1 lên note đang ở seq2.
16. Đảm bảo note còn `syncState=PENDING` do R2 chưa được ACK.
17. Nêu cách Worker xử lý baseServerRevision của R2 theo hợp đồng: serialize operations, không gửi song song với stale precondition.
18. Giả lập ACK R1 được nhận hai lần, kiểm tra state/content không lùi.

**Không cộng dồn** dữ kiện “GET rev12 rồi rev11” của phần B vào dữ kiện ACK R1 của phần C trừ khi bạn chủ động thiết kế một test liên hợp mới có version hợp lệ.

### 18.5. Yêu cầu phần D — mở rộng

19. Người dùng xóa N01 offline trong lúc GET cũ đang bay. Hãy mô tả tombstone + outbox DELETE trong cùng transaction, và chứng minh GET cũ không làm note xuất hiện lại.
20. Một page delta có UPSERT N01 mới hơn nhưng local N01 PENDING. Nêu cách giữ nội dung local **mà vẫn không mất event** khi tiến cursor.
21. Thiết kế trạng thái Compose cho saved locally / syncing / synced / conflict.
22. Giả lập chuyển tài khoản A → B trong lúc R1 còn pending; bảo đảm Worker không gửi R1 với token B.
23. Tạo một test database trên file: commit edit + outbox rồi đóng/mở database để kiểm tra độ bền sau restart.
24. Nêu điều kiện cần từ server để so sánh revision. Nếu API chỉ có ETag opaque, giải thích vì sao không so sánh `"v9"` và `"v10"` như số.

### 18.6. Bảng tự đánh giá

| Kiểm tra | Đạt khi |
| --- | --- |
| Timeline | Phân biệt thời điểm GET bắt đầu, local commit và GET về |
| Local save | Room có body mới + R1 trong cùng transaction |
| Revision | localSeq tăng, serverRevision **không tự tăng** |
| Download guard | Dirty/outbox ngăn snapshot cũ ghi đè |
| Server version guard | Rev11 không ghi đè rev12 đã áp |
| Atomicity | Check + UPDATE trong cùng Room transaction |
| Form draft | Stale form không tự ghi đè phiên bản mới |
| ACK guard | ACK R1 không làm mất R2 |
| Replay | Gửi lại cùng snapshot/ACK không tạo hiệu ứng mới |
| Tombstone | Xóa local không bị GET cũ resurrect |
| Cursor | Event bị skip có đường reconciliation trước checkpoint |
| Multi-account | Không áp B/N01 vào A/N01 |
| WorkManager | Retry cùng operation, phân biệt 412/401/5xx |
| UI | Chỉ báo synced sau server ACK hợp lệ |
| Test | Có Room test mô phỏng chính xác race, không dựa sleep |

### 18.7. Gợi ý tự đối chiếu

Sau local edit và trước server ACK, Room phải giống về mặt logic:

```text
note A/N01
  body                = "Học Room transaction"
  serverRevision      = 10
  localChangeSeq      = 1
  syncState           = "PENDING"

pending_note_edits
  operationId         = "R1"
  accountId           = "A"
  noteId              = "N01"
  localChangeSeq      = 1
  baseServerRevision  = 10
  state               = "PENDING"
```

Khi áp snapshot cũ revision 10:
- Hàm trả `IGNORED_LOCAL_PENDING`.
- Không thay `body` hay `localChangeSeq`.
- Không xóa R1.
- Không báo người dùng rằng server đã đồng bộ.

Nếu kết quả khác, hãy đọc lại ranh giới transaction: điều kiện phải được kiểm tra **sau khi đã nhận response nhưng ngay trước khi UPDATE**, không phải một giá trị chụp từ T1.

## 19. Câu hỏi tự kiểm tra

**1. Vì sao một GET đến sau không có nghĩa là dữ liệu mới hơn?**  
Vì request có thể được bắt đầu/đọc dữ liệu trước khi người dùng sửa và có độ trễ mạng khác nhau. Phải dùng version và trạng thái local.

**2. Lỗi cốt lõi khi dùng `@Upsert(downloadedNote)` là gì?**  
Không kiểm tra nội dung trong Room có sửa local đang pending hay server revision mới hơn không.

**3. Sau khi người dùng sửa local, serverRevision có tự tăng không?**  
Không. Server chưa ACK, chỉ `localChangeSeq` tăng và outbox được lưu.

**4. Tại sao phải có outbox ngoài `syncState=PENDING`?**  
Để giữ operation/payload/ID có thể gửi sau restart; một cờ trạng thái đơn lẻ không đủ để tái tạo yêu cầu HTTP.

**5. Vì sao cần Room transaction cho saveLocalEdit?**  
Để content mới và operation cùng commit/rollback, tránh một bên được lưu còn bên kia mất vì crash.

**6. Vì sao cần Room transaction cho applyDownloaded?**  
Để kiểm tra dirty/version và ghi note không bị một local edit chèn vào khoảng giữa.

**7. Với GET rev10 cũ, note đang PENDING có R1, phải làm gì?**  
Bỏ qua việc thay content; giữ note mới và R1.

**8. Note sạch rev12 nhận lại response rev11, kết quả?**  
Bỏ qua rev11, giữ rev12.

**9. Vì sao không so sánh ETag như số hoặc chuỗi theo thứ tự chữ cái?**  
ETag là token opaque theo HTTP; chỉ so sánh numeric version khi server định nghĩa rõ trường đó.

**10. Nếu form mở ở serverRev10 nhưng Room đã được cập nhật lên serverRev11 thì sao?**  
Lưu form phải phát hiện stale version và cho người dùng đối chiếu; không âm thầm ghi đè rev11.

**11. ACK R1 localSeq1 đến khi note đã có localSeq2 có được thay body không?**  
Không. ACK chỉ có thể đánh dấu R1, giữ body của R2 và trạng thái pending.

**12. Nếu R1 ACK và R2 vẫn pending, note có được đánh SYNCED chưa?**  
Chưa; vẫn còn thay đổi local chưa được server xác nhận.

**13. Nếu Worker bị kill sau server commit nhưng trước ACK?**  
Outbox vẫn giữ operation, retry cùng ID với backend idempotency.

**14. Vì sao full refresh DELETE toàn bộ bảng rồi INSERT snapshot là nguy hiểm?**  
Nó có thể xóa/sửa bản local pending hoặc tombstone mà snapshot chưa biết.

**15. Nếu local note đã bị xóa mềm thì một GET cũ có thể tạo lại không?**  
Không. Cần giữ tombstone và chỉ khôi phục khi có sự kiện restore hợp lệ.

**16. Nếu bỏ qua event do local pending mà vẫn tiến change cursor, rủi ro gì?**  
Có thể không còn đọc lại event và làm mất thông tin server. Phải stage event/marker hoặc bảo đảm re-fetch.

**17. Room có thể làm nguồn dữ liệu cho Compose khi offline không?**  
Có. UI đọc Room Flow; server sync là quy trình riêng.

**18. Có nên dùng đồng hồ thiết bị A và B để quyết định bản nào mới hơn?**  
Không mặc định. Đồng hồ có thể lệch; cần server version/conflict policy.

**19. WorkManager đảm bảo HTTP exactly-once không?**  
Không. Cần outbox, operation ID ổn định, retry và xử lý idempotency phía backend.

**20. Vì sao query cần accountId khi hai tài khoản có thể cùng noteId?**  
Để không đọc/ghi nhầm dữ liệu của người khác.

**21. `IGNORED_LOCAL_PENDING` có nghĩa event không cần xử lý nữa trong mọi kiến trúc không?**  
Không. Với change feed, phải stage conflict hoặc có cơ chế reconciliation trước khi checkpoint cursor.

**22. Khi nào UI được nói “Đã đồng bộ”?**  
Khi server ACK đúng operation theo contract và không còn local edit mới hơn chưa được xác nhận.

## 20. Tài liệu tham khảo chính thức

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, queued writes, synchronization, conflict resolution và WorkManager.
- [Android Developers — Data layer and repositories](https://developer.android.com/topic/architecture/data-layer): trách nhiệm của repository, nguồn dữ liệu duy nhất và tính main-safe.
- [Android Developers — Room overview](https://developer.android.com/training/data-storage/room): entity, DAO, database và API truy cập SQLite.
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): `@Query`, `@Insert`, `@Update` và kiểu kết quả DAO.
- [Android Developers — RoomDatabase.withTransaction](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase): transaction coroutine, atomicity, rollback khi exception/cancellation.
- [Android Developers — Room observable queries](https://developer.android.com/training/data-storage/room/async-queries): `Flow` và cập nhật dữ liệu từ Room.
- [Android Developers — UI layer architecture](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state, unidirectional data flow.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): `rememberSaveable` và giữ bản nháp giao diện.
- [Android Developers — Task scheduling with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): tác vụ bền vững qua restart, retry và constraints.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): network constraints, backoff policy và WorkRequest.
- [Android Developers — Test Room databases](https://developer.android.com/training/data-storage/room/testing-db): database in-memory/instrumented tests.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ dữ liệu người dùng và thông tin xác thực.
- [RFC 9110 — HTTP Semantics, If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1): conditional requests, ETag strong comparison và Precondition Failed.
- [RFC 9110 — ETag](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3): entity tags là định danh phiên bản representation, không phải đồng hồ số có thể tự diễn giải.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): atomicity và thứ tự giao dịch dữ liệu.

**Điều cần ghi nhớ:** **Bản tải về không được quyết định ghi đè chỉ vì response vừa đến.** Trong ứng dụng sổ tay ngoại tuyến, người dùng lưu vào **Room cùng outbox trong một transaction**; mỗi lần server trả dữ liệu, Repository **đọc trạng thái dirty/outbox và so sánh server revision ngay trong transaction áp dụng**. Khi local đã có sửa mới, giữ nguyên nội dung và ý định gửi; khi note sạch, chỉ áp phiên bản server thật sự mới hơn. Khi ACK của operation cũ đến muộn, kiểm tra `localChangeSeq` để không mất lần sửa kế tiếp. Đồng bộ server, tombstone, cursor, WorkManager và UX phải tôn trọng những quy tắc đó để không biến một lần “làm mới” thành **mất dữ liệu người dùng**.







