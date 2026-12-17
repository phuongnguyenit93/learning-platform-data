# Xử lý lệnh của A còn chờ khi người dùng chuyển sang B

Một ứng dụng ghi chú Android có thể cho phép đăng nhập nhiều tài khoản trên cùng thiết bị. Tài khoản **A** sửa ghi chú khi offline; các thay đổi được lưu trong **Room outbox** và **WorkManager** sẽ gửi sau. Trước khi mạng trở lại, người dùng chuyển sang tài khoản **B**. Lúc này màn hình đã hiển thị dữ liệu B, nhưng hàng đợi của A vẫn còn trên đĩa.

Nếu `CoroutineWorker` lấy mutation từ A mà dùng **access token của B** vì B đang ở foreground, ứng dụng có thể gửi dữ liệu sai phạm vi, làm lộ thông tin hoặc ghi nhầm dữ liệu. Nếu đổi tài khoản rồi **xóa outbox A** mà không xử lý các lệnh chưa gửi, người dùng có thể mất bản sửa. Nếu chỉ hủy Worker A, request gửi trước đó có thể **đã commit trên server**, nên cancellation cũng không phải bằng chứng đã rollback.

Bài **“Xử lý lệnh của A còn chờ khi người dùng chuyển sang B”** thuộc chương **Phiên và tài khoản** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta xây dựng cách xử lý bằng **Kotlin**, **Room**, **WorkManager**, **ViewModel/StateFlow** và **Jetpack Compose**, áp dụng cho ứng dụng ghi chú có đồng bộ khi mất mạng. Bài tập trung vào ba ranh giới: **dữ liệu thuộc tài khoản nào**, **credential nào được phép dùng**, và **lệnh chưa được xác nhận phải sống thế nào qua chuyển phiên**.

> **Bất biến xuyên suốt:** Mutation của `(A,N01)` không bao giờ được đổi chủ sở hữu thành `(B,N01)`, không được gửi bằng credential B, không được xóa âm thầm chỉ vì màn hình đang hiện B, và không được coi đã đồng bộ cho tới khi server xác nhận đúng mutation. Trạng thái hiển thị của B cũng không được tái sử dụng nội dung A.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tài khoản đang hiển thị**, **tài khoản sở hữu mutation**, **credential dùng gửi request** và **trạng thái xác nhận server**.
2. Giải thích những gì xảy ra khi A còn lệnh PENDING/IN_FLIGHT rồi người dùng chuyển sang B.
3. Chọn giữa chính sách **chỉ đồng bộ tài khoản đang hoạt động** và **cho phép nhiều phiên đồng bộ nền** dựa trên sản phẩm.
4. Thiết kế Entity/DAO Room với khóa `(accountId,noteId)`, và queue với khóa `(accountId,noteId,sequence)`.
5. Ghi một thay đổi local cùng outbox trong **Room transaction**, giữ nguyên accountId của mutation.
6. Kiểm tra session generation khi người dùng bấm Lưu gần thời điểm chuyển tài khoản.
7. Đưa accountId tối thiểu vào `WorkRequest` mà **không đưa token hoặc payload nhạy cảm vào InputData**.
8. Thiết kế `CoroutineWorker` lấy credential **riêng cho account được giao**, không lấy token mặc định của màn hình.
9. Xử lý Worker đang chạy khi A logout hoặc chuyển sang B: hủy, chặn, đợi, hoặc tiếp tục có điều kiện.
10. Nhận biết timeout/stop sau khi server đã commit và sử dụng `mutationId`, idempotency hoặc reconciliation.
11. Giữ **thứ tự lệnh theo từng ghi chú** trong cùng account, cho phép lane độc lập khi phù hợp.
12. Không hiển thị state cũ của A dưới UI B khi `StateFlow`/Paging/Room vẫn đang chuyển nguồn.
13. Kiểm thử account isolation ở DAO, Repository, SyncEngine, WorkManager và Compose.
14. Đánh giá chính sách giữ/xóa cache và outbox khi logout mà không ngầm làm mất dữ liệu người dùng.

## 2. Dữ kiện chính: A đang có lệnh chờ, người dùng chuyển sang B

Giả sử app có hai tài khoản đã từng đăng nhập trên cùng thiết bị:

| Tài khoản | noteId | Nội dung ghi chú | Trạng thái |
| --- | --- | --- | --- |
| `A` | `N01` | “Kotlin Coroutines” | Đã sửa offline, chưa sync |
| `A` | `N02` | “Room cache” | Đã sync |
| `B` | `N01` | “Compose layouts” | Dữ liệu của B, không liên quan A |

Hai ghi chú `(A,N01)` và `(B,N01)` là **hai bản ghi khác nhau**; `N01` chỉ duy nhất **trong mỗi tài khoản**.

Outbox của A:

| Account | Note | Seq | Mutation | Loại | Payload | State |
| --- | --- | ---: | --- | --- | --- | --- |
| A | N01 | 1 | `a-m-101` | UPDATE | “Kotlin Coroutines v2” | PENDING |
| A | N01 | 2 | `a-m-102` | DELETE | Xóa N01 | PENDING |

Outbox của B, nếu có, được quản lý riêng:

| Account | Note | Seq | Mutation | Loại | Payload | State |
| --- | --- | ---: | --- | --- | --- | --- |
| B | N01 | 1 | `b-m-201` | UPDATE | “Compose layouts v2” | PENDING |

Các mốc sự kiện:

```text
t0  A đang hoạt động; không có Internet
t1  A tạo local mutation a-m-101, a-m-102 trong Room
t2  WorkManager đã được yêu cầu sync cho A
t3  Người dùng chuyển phiên đang hiển thị sang B
t4  Internet trở lại; Worker được WorkManager đánh thức
t5  Worker phải quyết định có quyền gửi mutation A hay không
t6  UI B vẫn chỉ được đọc dữ liệu của B
```

### 2.1. Những điều không được làm tại t4

- Dùng `session.currentAccessToken()` không kiểm tra account rồi gửi mutation A: token có thể đã thuộc B.
- Đổi `mutation.accountId` từ `A` thành `B` vì B là tài khoản hiện tại.
- Xóa hàng đợi A ngay lập tức chỉ vì WorkManager của A bị hủy.
- Gửi `DELETE seq 2` của A:N01 khi `UPDATE seq 1` chưa ACK.
- Đưa dữ liệu A vào `StateFlow`/danh sách B trong lúc UI đang chuyển phiên.
- Coi request A đã rollback chỉ vì Worker A nhận cancellation.

### 2.2. Những điều có thể làm

**Tùy chính sách sản phẩm**, có hai quyết định hợp lệ:

- **Chỉ active account được sync:** Sau khi chuyển sang B, Worker A **không gửi** các mutation A; để chúng ở Room theo trạng thái phù hợp cho đến khi A được kích hoạt/xác thực lại.
- **Đa tài khoản được sync nền:** Worker A có thể tiếp tục dùng **credential riêng của A** nếu A vẫn còn được phép truy cập nền, token hợp lệ, server xác minh quyền và chính sách bảo mật của sản phẩm cho phép.

Không có lý do chính đáng để gửi mutation A **bằng credential B** trong cả hai trường hợp.

## 3. Bốn danh tính và trạng thái dễ bị nhầm

Một ứng dụng đa tài khoản có ít nhất bốn khái niệm khác nhau.

| Khái niệm | Ví dụ tại t4 | Nguồn sự thật |
| --- | --- | --- |
| Tài khoản foreground của UI | `B` | Session manager / active session state |
| Chủ sở hữu mutation | `A` | `sync_outbox.accountId`, được lưu lúc tạo lệnh |
| Credential thực tế dùng gửi request | Token A hoặc không có token | Account-scoped credential provider + server authorization |
| Trạng thái đồng bộ | `PENDING/IN_FLIGHT/ACKED` | Room outbox/head + ACK từ server |

Một lỗi phổ biến là gộp tất cả thành một biến toàn cục:

```kotlin
// PHẢN VÍ DỤ.
object CurrentUser {
    var accountId: String = ""
    var accessToken: String = ""
}
```

Nếu Worker xử lý lệnh A đọc `CurrentUser.accessToken` **sau khi user chuyển sang B**, token đã đổi. Lệnh A bị trộn với phiên B.

**Định nghĩa cần giữ:** Tài khoản sở hữu mutation được gắn **khi enqueue** và không thay đổi. Việc chọn credential phải được kiểm tra **độc lập** với biến giao diện.

## 4. Hai chính sách đồng bộ khi chuyển tài khoản

### 4.1. Chính sách S1 — chỉ đồng bộ tài khoản đang hoạt động

Quy tắc:

1. Khi màn đang ở A và credential A hợp lệ: có thể gửi mutation A.
2. Khi chuyển sang B: **không bắt đầu request A mới**.
3. Lệnh A chưa ACK vẫn nằm trong Room, chờ A được xác thực và được phép sync lại.
4. Khi trở lại A: đánh thức SyncScheduler cho A, đọc lại queue bền vững.
5. Nếu request A đã khởi chạy trước chuyển phiên: xem kết quả là **có thể đã commit**, đối soát theo `mutationId`; không tự coi đã hủy ở server.

Ưu điểm: chính sách đơn giản, giảm xử lý nền của tài khoản không được hiển thị, dễ giải thích trong sản phẩm yêu cầu privacy cao. Nhược điểm: dữ liệu A có thể tồn tại ở trạng thái “chưa sync” lâu hơn.

### 4.2. Chính sách S2 — cho phép đồng bộ nhiều tài khoản ở nền

Quy tắc:

1. Mutation A tiếp tục thuộc A dù UI đang ở B.
2. Worker của A lấy **credential A từ account-scoped provider**, không từ current token của B.
3. B vẫn có Worker, token, Room query và UI của B riêng.
4. Nếu A logout, token A bị thu hồi hoặc chính sách background access thay đổi, Worker A phải dừng gửi request mới.
5. Việc server cho phép token A là điều kiện cần; client không tự cấp quyền bằng accountId trong URL.

Ưu điểm: giữ dữ liệu nhiều tài khoản được cập nhật. Nhược điểm: tăng yêu cầu bảo mật, quản lý token, logout, điện năng và giải thích quyền đồng bộ nền.

### 4.3. Bảng quyết định

| Điều kiện | S1: active-only | S2: multi-account background |
| --- | --- | --- |
| UI đã chuyển A → B | A không gửi request mới | A có thể tiếp tục |
| Token B còn hiệu lực | **Không dùng cho A** | **Không dùng cho A** |
| Token A vẫn hợp lệ | Đợi khi A active | Có thể gửi A nếu được phép |
| Token A đã logout/thu hồi | Chặn/đợi đúng policy | Chặn/đợi đúng policy |
| A có mutation PENDING | Giữ bền trong Room | Giữ bền trong Room đến ACK |
| A có mutation IN_FLIGHT | Đối soát nếu bị gián đoạn | Đối soát nếu bị gián đoạn |
| UI B | Chỉ hiển thị B | Chỉ hiển thị B |
| WorkRequest A báo success | Không suy mọi mutation A đã ACK | Không suy mọi mutation A đã ACK |

**Lộ trình code chính trong bài chọn S1** để làm rõ ranh giới phiên và nguy cơ lộ token. Các chỗ khác biệt khi dùng S2 được chỉ ra rõ để người học không áp dụng chính sách ngầm.

## 5. Bất biến kỹ thuật trước khi viết code

1. **I1 — Account ownership:** `OutboxEntity.accountId` bất biến sau khi tạo mutation.
2. **I2 — Scoped keys:** Mọi lệnh ghi/đọc/xóa note và outbox phải lọc theo accountId; không chỉ `noteId`.
3. **I3 — Local atomicity:** Khi người dùng sửa note, ghi note + head + outbox trong một Room transaction.
4. **I4 — Per-note order:** Gửi sequence `n+1` chỉ sau ACK liên tục của sequence `n` cùng `(accountId,noteId)`.
5. **I5 — Correct credential:** Gửi request cho A chỉ với credential có quyền của A; tuyệt đối không tự thay token B.
6. **I6 — Explicit policy:** Worker A chỉ được hoạt động khi chính sách S1/S2 cho phép.
7. **I7 — No silent deletion:** Đổi account, logout hoặc cancel WorkRequest không tự xóa mutation chưa giải quyết.
8. **I8 — Unknown remote outcome:** Dừng/hủy request HTTP không chứng minh server chưa commit.
9. **I9 — Idempotency:** Retry giữ nguyên `mutationId`/payload; chỉ replay khi server contract cho phép hoặc đã đối soát.
10. **I10 — UI separation:** Không render nội dung có `state.accountId=A` khi active UI account là B.
11. **I11 — Auth separation:** Token không chứa trong `WorkManager.InputData`, file log hoặc tên unique work.
12. **I12 — Recovery:** Khi A được phép sync lại, cơ chế đánh thức phải tìm được mutation A còn chờ trong Room.

## 6. Sơ đồ luồng chuyển tài khoản và lệnh đang chờ

```mermaid
flowchart TD
    A[UI A: sửa N01 khi offline] --> TX[Room transaction: note A + mutation A]
    TX --> Q[(Room outbox A)]
    TX --> W[WorkManager: sync-A]
    B[Người dùng chuyển A sang B] --> S[Active session = B]
    S --> UI[Compose chỉ observe Room B]
    W --> G{Chính sách cho phép gửi A?}
    G -- S1 active-only: không --> P[Giữ mutation A; chờ A active]
    G -- S2 đa tài khoản: có --> C{Credential riêng A còn hợp lệ?}
    C -- Không --> P
    C -- Có --> R[Gửi mutation A bằng token A]
    R --> K{Kết quả server}
    K -- ACK --> ACK[Room ACK đúng account + mutation]
    K -- Không rõ --> U[UNCERTAIN / đối soát]
    ACK --> Q
    U --> Q
    P --> Q
```

**Lưu ý:** `WorkManager` và `Room` chạy ở những thời điểm không gắn với việc màn hình A có đang tồn tại hay không. Mỗi công đoạn phải tự mang account identity và kiểm tra policy; không dựa vào “lúc enqueue thì chắc đang ở A” để suy về “lúc Worker chạy cũng ở A”.

## 7. Room: tách dữ liệu hai tài khoản bằng khóa ghép

### 7.1. Ghi chú local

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

Với Entity này, `(A,N01)` và `(B,N01)` cùng tồn tại. `localRevision` là revision của client, không tự đồng nghĩa với server revision của nhiều thiết bị.

### 7.2. Head của queue theo tài khoản + ghi chú

```kotlin
@Entity(
    tableName = "sync_heads",
    primaryKeys = ["accountId", "noteId"]
)
data class SyncHeadEntity(
    val accountId: String,
    val noteId: String,
    val lastAllocatedSequence: Long,
    val lastAckedSequence: Long,
    val remoteId: String?,
    val serverRevision: Long?
)
```

Hai con trỏ:

- `lastAllocatedSequence`: sequence lớn nhất đã cấp cho local mutation.
- `lastAckedSequence`: sequence lớn nhất đã **ACK liên tục** từ phía server.

Ví dụ A:N01 có 2 mutation chưa gửi:

```text
lastAllocatedSequence = 2
lastAckedSequence     = 0
nextEligibleSequence  = 1
```

B:N01 có head và sequence **riêng**, không chia sẻ với A chỉ vì cùng `noteId=N01`.

### 7.3. Outbox bền vững

```kotlin
import androidx.room.Index

@Entity(
    tableName = "sync_outbox",
    primaryKeys = [
        "accountId",
        "noteId",
        "sequence"
    ],
    indices = [
        Index(value = ["mutationId"], unique = true),
        Index(value = [
            "accountId",
            "state",
            "notBeforeMillis"
        ])
    ]
)
data class SyncMutationEntity(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val kind: String,
    val payloadJson: String,
    val localRevision: Long,
    val createdAtMillis: Long,
    val state: String = "PENDING",
    val attempts: Int = 0,
    val notBeforeMillis: Long = 0L,
    val leaseId: String? = null,
    val leaseUntilMillis: Long = 0L
)
```

**Đừng** đặt token hoặc refresh token ở `SyncMutationEntity`; nếu có payload nhạy cảm, phải có chính sách lưu trữ/backup/mã hóa phù hợp với threat model và quy định sản phẩm. DataStore mặc định **không** tự mã hóa nội dung lưu.

### 7.4. RoomDatabase

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        LocalNoteEntity::class,
        SyncHeadEntity::class,
        SyncMutationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): LocalNoteDao
    abstract fun headDao(): SyncHeadDao
    abstract fun mutationDao(): SyncMutationDao
}
```

`version = 1` chỉ là schema ví dụ **tạo mới**. Ứng dụng đã phát hành phải dùng migration để bổ sung account scope, không hạ version hoặc dùng destructive migration khiến outbox offline bị xóa.

## 8. DAO: mọi truy vấn theo đúng phạm vi

### 8.1. LocalNoteDao

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface LocalNoteDao {

    @Query(
        "SELECT * FROM local_notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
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
    fun observeByAccount(
        accountId: String
    ): Flow<List<LocalNoteEntity>>

    @Query(
        "UPDATE local_notes SET dirty = 0 " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId"
    )
    suspend fun markClean(
        accountId: String,
        noteId: String
    ): Int
}
```

`markClean` phải được gọi **trong transaction ACK** sau khi xác minh không có mutation mới hơn; một ACK cũ không được đánh dấu sạch bản sửa mới.

### 8.2. SyncHeadDao

```kotlin
@Dao
interface SyncHeadDao {

    @Query(
        "SELECT * FROM sync_heads " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): SyncHeadEntity?

    @Upsert
    suspend fun upsert(head: SyncHeadEntity)
}
```

### 8.3. SyncMutationDao

```kotlin
import androidx.room.Insert

@Dao
interface SyncMutationDao {

    @Insert
    suspend fun insert(mutation: SyncMutationEntity)

    @Query(
        "SELECT * FROM sync_outbox " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId " +
        "AND sequence = :sequence LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String,
        sequence: Long
    ): SyncMutationEntity?

    @Query(
        "SELECT * FROM sync_outbox " +
        "WHERE accountId = :accountId " +
        "ORDER BY createdAtMillis, noteId, sequence"
    )
    suspend fun snapshotForAccount(
        accountId: String
    ): List<SyncMutationEntity>

    @Query(
        "DELETE FROM sync_outbox " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId " +
        "AND sequence = :sequence"
    )
    suspend fun deleteExact(
        accountId: String,
        noteId: String,
        sequence: Long
    ): Int
}
```

**Giới hạn code:** Các DAO bên trên là phần nền. Những method query eligibility, claim, ACK được bổ sung vào **cùng interface `SyncMutationDao`** ở phần 10–12; không tạo interface trùng tên trong dự án.

### 8.4. Một câu SQL sai có thể làm gì?

```sql
-- PHẢN VÍ DỤ: xóa lệnh N01 của cả A và B.
DELETE FROM sync_outbox
WHERE noteId = 'N01';
```

Ngay cả khi danh sách UI B đã đúng, một lệnh dọn cache/queue thiếu account vẫn có thể xóa pending mutation A. Phải kiểm thử **đọc, update, delete và cleanup** đều scoped đúng account.

## 9. Session manager: giữ danh tính foreground và thế hệ phiên

Session của UI cần đủ thông tin để nhận ra lần đổi tài khoản, nhưng **không lộ token vào Compose state**.

### 9.1. SessionSnapshot

```kotlin
data class SessionSnapshot(
    val activeAccountId: String?,
    val generation: Long
)
```

Ví dụ:

```text
Session(activeAccountId=A, generation=7)
       ↓ switchTo(B)
Session(activeAccountId=B, generation=8)
       ↓ logout
Session(activeAccountId=null, generation=9)
```

`generation` là **phiên bản thay đổi của session foreground**, không phải server revision hoặc mutation sequence. Nó giúp phát hiện callback của màn A đến chậm sau khi màn đã chuyển sang B.

### 9.2. SessionController có vùng chuyển phiên được tuần tự hóa

Ví dụ tối thiểu dùng `Mutex` để tránh một thao tác local quan trọng bị chuyển account **giữa lúc đã xác định account và commit transaction**:

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.sync.Mutex

class SessionController(
    initial: SessionSnapshot
) {
    private val mutex = Mutex()
    private val mutableSession =
        MutableStateFlow(initial)

    val session: StateFlow<SessionSnapshot> =
        mutableSession

    suspend fun <T> withActiveAccount(
        block: suspend (SessionSnapshot) -> T
    ): T {
        mutex.lock()
        try {
            val snapshot = mutableSession.value
            check(snapshot.activeAccountId != null) {
                "Chưa đăng nhập"
            }
            return block(snapshot)
        } finally {
            mutex.unlock()
        }
    }

    suspend fun switchTo(
        accountId: String?
    ) {
        mutex.lock()
        try {
            val previous = mutableSession.value
            check(previous.generation < Long.MAX_VALUE)

            mutableSession.value = SessionSnapshot(
                activeAccountId = accountId,
                generation = previous.generation + 1L
            )
        } finally {
            mutex.unlock()
        }
    }
}
```

**Ý nghĩa:** Nếu Repository dùng `withActiveAccount { ... }` khi làm một **Room transaction ngắn**, việc switch foreground qua `switchTo` sẽ **đợi transaction đó hoàn tất**, nhờ vậy một thao tác đã bắt đầu với account A không bị âm thầm gắn nhãn B giữa transaction.

**Giới hạn quan trọng:**

- Không giữ `mutex` này trong request mạng dài; session switch không nên phải đợi HTTP vô thời hạn.
- Tất cả đường có thể đổi session phải đi qua cùng bộ điều phối. Nếu một service khác sửa trực tiếp biến session, mutex không còn bảo đảm.
- Trong production, session có thể cần được phục hồi từ auth storage; khôi phục không đồng nghĩa tự mở lại nội dung nhạy cảm trước khi xác minh quyền.
- Mutex ở **một process** không phải bảo đảm atomic liên process; nếu app có nhiều process, cần ranh giới concurrency bổ sung.

### 9.3. Bản ghi đã commit cho A vẫn là A sau khi chuyển sang B

Khi `withActiveAccount` giữ snapshot A trong transaction, mutation có `accountId = "A"`. Kể cả khi UI chuyển sang B ngay sau commit, **không đổi accountId đã persist**. Nếu WorkManager schedule chạy muộn, nó sẽ tìm mutation A theo account A, không theo `session.activeAccountId` mới.

## 10. Enqueue một lệnh cho A trước khi chuyển B

### 10.1. Mutation snapshot bất biến

`payloadJson` phải là dữ liệu đúng tại thời điểm enqueue. Nếu A sửa N01 lần nữa sau khi đã tạo m-a-1, Worker retry m-a-1 vẫn gửi payload của **m-a-1**, không lấy body mới của A hoặc B rồi dựng lại.

### 10.2. Repository lưu note + head + mutation nguyên tử

```kotlin
import androidx.room.withTransaction
import java.util.UUID

interface MutationEncoder {
    fun updatePayload(
        title: String,
        body: String
    ): String
}

interface SyncScheduler {
    fun requestSync(accountId: String)
}

class NotesRepository(
    private val database: NotesDatabase,
    private val session: SessionController,
    private val encoder: MutationEncoder,
    private val scheduler: SyncScheduler,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() },
    private val newMutationId: () -> String =
        { UUID.randomUUID().toString() }
) {

    suspend fun editCurrentNote(
        noteId: String,
        title: String,
        body: String
    ): String {
        require(noteId.isNotBlank())

        val payload = encoder.updatePayload(
            title = title,
            body = body
        )
        val mutationId = newMutationId()
        val now = nowMillis()

        val accountId = session.withActiveAccount {
            snapshot ->
            val currentAccount =
                checkNotNull(snapshot.activeAccountId)

            database.withTransaction {
                val note = database.noteDao().find(
                    currentAccount, noteId
                ) ?: error("Không tìm thấy ghi chú")

                check(!note.deletedLocally)
                check(note.localRevision < Long.MAX_VALUE)

                val head = database.headDao().find(
                    currentAccount, noteId
                ) ?: SyncHeadEntity(
                    accountId = currentAccount,
                    noteId = noteId,
                    lastAllocatedSequence = 0L,
                    lastAckedSequence = 0L,
                    remoteId = null,
                    serverRevision = null
                )

                check(
                    head.lastAllocatedSequence < Long.MAX_VALUE
                )
                val next = head.lastAllocatedSequence + 1L
                val newRevision = note.localRevision + 1L

                database.noteDao().upsert(
                    note.copy(
                        title = title,
                        body = body,
                        localRevision = newRevision,
                        dirty = true
                    )
                )

                database.headDao().upsert(
                    head.copy(
                        lastAllocatedSequence = next
                    )
                )

                database.mutationDao().insert(
                    SyncMutationEntity(
                        accountId = currentAccount,
                        noteId = noteId,
                        sequence = next,
                        mutationId = mutationId,
                        kind = "UPDATE",
                        payloadJson = payload,
                        localRevision = newRevision,
                        createdAtMillis = now
                    )
                )
            }
            currentAccount
        }

        // WorkManager được yêu cầu sau COMMIT,
        // nhưng request mang accountId gốc.
        scheduler.requestSync(accountId)
        return mutationId
    }
}
```

**Bảo đảm của ví dụ:**

- Nếu update note thành công về mặt local, mutation cùng account được ghi trong transaction.
- Hai thao tác cùng note cấp sequence không trùng nhờ Room transaction.
- `switchTo(B)` không chen vào giữa `withActiveAccount(A)` và Room commit vì cùng mutex.
- `scheduler.requestSync(accountId)` được gọi với **A**, kể cả khi user vừa chuyển màn sang B.
- Nếu scheduling thất bại sau commit, mutation vẫn ở Room; ứng dụng phải có cơ chế tái đánh thức/reconciliation.

**Giới hạn:** Nếu hai callback chỉnh sửa được chạy bằng coroutine độc lập, thứ tự commit enqueue không nhất thiết giống thứ tự người dùng bấm. Muốn giữ thứ tự ý định UI, hãy tuần tự hóa việc nhận sự kiện hoặc điều phối autosave. Mutex trên chỉ tuần tự hóa **ranh giới session**, không tự sắp xếp event UI theo thời gian người dùng thấy.

### 10.3. Gọi code sau switch không được sửa nhầm A

Sau khi `switchTo("B")` hoàn tất, một action “Lưu” phát sinh từ màn cũ của A có thể còn trong event queue UI. Màn hình cần bị dispose/vô hiệu hóa khi switch; repository nên nhận một **session generation token** gắn với form, và từ chối callback cũ nếu token khác active session. Code ở trên chỉ minh họa ranh giới account khi thao tác bắt đầu, **chưa** bao gồm token của form.

Một API chặt hơn:

```kotlin
data class EditRequest(
    val originatingGeneration: Long,
    val noteId: String,
    val title: String,
    val body: String
)

suspend fun <T> SessionController.runFromScreen(
    originatingGeneration: Long,
    block: suspend (String) -> T
): T = withActiveAccount { current ->
    check(current.generation == originatingGeneration) {
        "Sự kiện đến từ phiên màn hình cũ"
    }
    block(checkNotNull(current.activeAccountId))
}
```

Trong ứng dụng thật, gọi `runFromScreen(...)` **trước/bao quanh transaction của action UI**. Không lấy account từ một `Intent`/deep link chưa được xác minh để thay thế session identity.

## 11. Worker không được lấy token của foreground session một cách mù

Phản ví dụ nguy hiểm:

```kotlin
// PHẢN VÍ DỤ.
suspend fun uploadWrong(
    mutation: SyncMutationEntity,
    auth: AuthStore,
    api: NotesApi
) {
    val token = auth.currentForegroundToken()
    api.send(
        accountId = mutation.accountId,
        bearerToken = token,
        payload = mutation.payloadJson
    )
}
```

Sau khi A → B:

```text
mutation.accountId  = A
currentForegroundToken() = token(B)
```

Request có accountId A nhưng token B. Server đúng phải từ chối nếu B không có quyền; nếu server kiểm tra thiếu hoặc API có hành vi đặc biệt, rủi ro càng nghiêm trọng.

### 11.1. AccountScopedCredentialProvider

```kotlin
data class ScopedCredential(
    val accountId: String,
    val accessToken: String
)

interface AccountScopedCredentialProvider {
    suspend fun credentialFor(
        accountId: String
    ): ScopedCredential?
}
```

Triển khai phải ánh xạ account → credential theo hệ thống auth đáng tin, không đọc token mặc định của foreground rồi gắn accountId mong muốn vào struct.

### 11.2. Chính sách S1: chỉ active account được phép gửi

```kotlin
sealed interface SendPermission {
    data class Allowed(
        val credential: ScopedCredential
    ) : SendPermission

    data object NotActive : SendPermission
    data object NeedsAuth : SendPermission
}

class ActiveOnlySendPolicy(
    private val session: SessionController,
    private val credentialProvider:
        AccountScopedCredentialProvider
) {
    suspend fun evaluate(
        ownerAccountId: String
    ): SendPermission {
        val current = session.session.value

        if (current.activeAccountId != ownerAccountId) {
            return SendPermission.NotActive
        }

        val credential = credentialProvider
            .credentialFor(ownerAccountId)
            ?: return SendPermission.NeedsAuth

        check(credential.accountId == ownerAccountId) {
            "Credential sai phạm vi account"
        }

        // Đọc lại session trước khi quyết định.
        if (
            session.session.value.activeAccountId
                != ownerAccountId
        ) {
            return SendPermission.NotActive
        }

        return SendPermission.Allowed(credential)
    }
}
```

**Đây là kiểm tra best-effort**, không phải transaction atomic cùng HTTP: người dùng vẫn có thể switch ngay **sau** lần kiểm tra cuối. Để bảo vệ hoàn chỉnh, cần chính sách request đang gửi rõ ràng (phần 14), ràng buộc token với account A ngay trong request, và backend xác minh account/permission. Với S1, khi switch nên ngăn **khởi tạo request mới** ở gateway với session generation/authorization gate đã được điều phối, không dựa vào hai lần đọc StateFlow rồi khẳng định đã loại trừ mọi race.

### 11.3. Chính sách S2: cho phép gửi A ở nền

Với S2, bỏ điều kiện active foreground nhưng **không** bỏ kiểm tra credential account:

```kotlin
suspend fun credentialForBackgroundAccount(
    ownerAccountId: String,
    provider: AccountScopedCredentialProvider
): ScopedCredential? {
    val credential =
        provider.credentialFor(ownerAccountId)
            ?: return null

    check(credential.accountId == ownerAccountId)
    return credential
}
```

Chỉ dùng nếu A vẫn được phép lưu credential và đồng bộ nền theo chính sách. Nếu logout A có nghĩa revoke token A, `credentialFor(A)` phải trả null và Worker A không gửi.

**Backend phải phân quyền request thật**, không tin client chỉ vì `credential.accountId` được điền là A.

## 12. WorkManager: yêu cầu công việc theo account gốc

### 12.1. OneTimeWorkRequest mang route tối thiểu

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

class WorkManagerSyncScheduler(
    private val workManager: WorkManager
) : SyncScheduler {

    override fun requestSync(accountId: String) {
        require(accountId.isNotBlank())

        val request =
            OneTimeWorkRequestBuilder<NoteSyncWorker>()
                .setInputData(
                    workDataOf(
                        NoteSyncWorker.KEY_ACCOUNT_ID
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
                .build()

        workManager.enqueueUniqueWork(
            "note-sync-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

- `accountId` chỉ định **phạm vi queue** để đọc, không cấp quyền truy cập tài khoản.
- `InputData` không chứa token, mật khẩu hay payload ghi chú.
- `KEEP` hạn chế tạo thêm WorkRequest cùng account khi một work chưa kết thúc; nó **không** thay per-note sequence và cũng **không bảo đảm** mọi mutation mới được xử lý nếu enqueue rơi đúng lúc Worker cũ sắp kết thúc.
- `CONNECTED` không bảo đảm API reachable, token hợp lệ hay server khỏe.

### 12.2. Cẩn trọng với cancelUniqueWork khi switch

Ở S1, có thể cân nhắc hủy work A khi chuyển sang B để **không khởi tạo request mới**. Nhưng:

- Cancellation có thể đến sau khi request đã gửi.
- WorkManager dừng coroutine **không hoàn tác** tác động server.
- Nếu outbox row vẫn `IN_FLIGHT` sau stop, lần chạy sau cần recovery.
- Nếu WorkRequest bị hủy, phải có đường lên lịch lại khi user trở về A.

Vì vậy **không coi cancel là thao tác dọn outbox**. Có thể đơn giản để Worker A thức dậy, kiểm tra policy và hoàn tất lượt `Result.success()` mà không gửi lệnh; queue vẫn trong Room.

### 12.3. WorkManager không phải kho lệnh

Không tạo một WorkRequest cho từng ký tự được gõ, rồi giả định thời điểm WorkManager chạy sẽ giữ đúng thứ tự CREATE/UPDATE/DELETE. Worker có thể được sắp xếp lại, retry hoặc chạy sau process recreation. **Thứ tự nghiệp vụ** đến từ outbox sequence và ACK, không từ thời điểm enqueue WorkRequest.

## 13. Chọn lệnh đúng account và đúng thứ tự

Thêm vào `SyncMutationDao` truy vấn chọn mutation eligible:

```kotlin
@Query(
    """
    SELECT m.*
    FROM sync_outbox AS m
    INNER JOIN sync_heads AS h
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
suspend fun nextEligible(
    accountId: String,
    nowMillis: Long
): SyncMutationEntity?
```

Đây là điều kiện cơ bản của **per-note FIFO**. Với A:N01 có seq 1,2 đều PENDING, chỉ seq 1 được phép chọn; với B:N01 có seq 1 cũng PENDING, Worker A **không thấy mutation B** vì `m.accountId = "A"`.

### 13.1. Không chọn B dù A đang bị chặn

Nếu A có `NEEDS_AUTH` hoặc `notBeforeMillis` tương lai, query của Worker A sẽ trả null (hoặc mutation A khác nếu có). **Không** thay thế bằng cách truy vấn “bất kỳ tài khoản nào có lệnh ready” rồi gửi với token foreground B.

Worker B chạy dưới phạm vi B sẽ có request riêng và credential B riêng. **Không** tự biến Worker A thành một global sync job không có account isolation.

### 13.2. Đừng lấy payload mới từ Room khi retry

`mutation.payloadJson` là snapshot cố định; không làm:

```kotlin
// PHẢN VÍ DỤ: đọc current note có thể
// đã thuộc revision mới hơn mutation đang gửi.
val currentNote = noteDao.find(
    mutation.accountId,
    mutation.noteId
)
api.update(currentNote)
```

Nếu A sửa N01 tiếp hoặc xóa N01 sau UPDATE đầu tiên, payload hiện tại có thể không còn là nội dung ứng với `mutationId` cũ.

## 14. Chuyển phiên khi request A đang IN_FLIGHT

Đây là tình huống phức tạp nhất:

```mermaid
sequenceDiagram
    participant UI as UI foreground
    participant W as Worker A
    participant S as Server A
    participant DB as Room A
    W->>DB: Claim A:m-101, state=IN_FLIGHT
    W->>S: UPDATE A:N01 với token A
    UI->>UI: Switch active A → B
    Note over UI: B chỉ hiển thị dữ liệu B
    S->>S: Có thể đã commit m-101
    S--xW: Response lỗi/đến muộn
    Note over DB: A:m-101 vẫn chưa có ACK bền vững
```

**Hai chính sách có cùng yêu cầu:** Nếu request A đã lên đường, token không được đổi sang B giữa request; Worker không tự cho rằng server chưa commit khi bị hủy/timeout.

### 14.1. S1 active-only: không bắt đầu request A mới sau switch

Khi switch được quan sát:

- Không claim mutation A tiếp theo nếu chưa có quyền.
- Nếu đã claim nhưng chưa gọi HTTP: có thể trả mutation về PENDING bằng conditional update/lease token, hoặc giữ một trạng thái để recovery; tránh bỏ sót wake-up.
- Nếu HTTP đã bắt đầu: cancellation không biết chắc server đã commit. Giữ `IN_FLIGHT`/đưa về `UNCERTAIN` theo policy, đối soát sau.
- Không gửi tiếp seq 2 cùng note trước khi seq 1 đã được ACK/đối soát.
- Không dùng token B để “hoàn tất hộ” mutation A.

### 14.2. S2 multi-account background: chỉ tiếp tục với token A hợp lệ

Nếu A còn credential hợp lệ và chính sách cho phép, request A có thể hoàn tất sau khi UI đổi sang B. ACK của A phải được commit vào **row A**; không phát item A vào màn B. Khi A bị logout/revoke, không khởi tạo request mới; request đã gửi được xử lý như kết quả không chắc chắn nếu không có ACK.

### 14.3. Session generation không thay server idempotency

`generation` giúp phân biệt sự kiện từ màn A và B. Nó **không thể khóa server** hoặc hoàn tác một request đã gửi. Cần **mutation ID ổn định**, server idempotency/đối soát và transaction ACK trong Room để giải quyết kết quả gửi chồng với account switch.


## 15. Claim mutation theo account và lease

Một `SELECT` lấy mutation PENDING không tự bảo đảm chỉ một Worker xử lý nó. Hai Worker có thể cùng thấy một row, nên sau khi chọn candidate cần một **conditional UPDATE**.

### 15.1. Method claim vào SyncMutationDao

```kotlin
@Query(
    """
    UPDATE sync_outbox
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

Trả về `1` nghĩa một row đã được claim; `0` nghĩa không có row phù hợp, không được gửi HTTP. Điều kiện `accountId` phải hiện diện ở cả bước chọn và claim.

### 15.2. Claim trong Room transaction

```kotlin
import androidx.room.withTransaction
import java.util.UUID

data class ClaimedMutation(
    val mutation: SyncMutationEntity,
    val leaseId: String
)

suspend fun claimNextMutation(
    database: NotesDatabase,
    accountId: String,
    nowMillis: Long,
    newLeaseId: () -> String =
        { UUID.randomUUID().toString() }
): ClaimedMutation? =
    database.withTransaction {
        val dao = database.mutationDao()
        val candidate = dao.nextEligible(
            accountId, nowMillis
        ) ?: return@withTransaction null

        val leaseId = newLeaseId()

        val updated = dao.tryClaim(
            accountId = candidate.accountId,
            noteId = candidate.noteId,
            sequence = candidate.sequence,
            leaseId = leaseId,
            leaseUntilMillis = nowMillis + 60_000L,
            nowMillis = nowMillis
        )

        if (updated == 1) {
            ClaimedMutation(candidate, leaseId)
        } else {
            null
        }
    }
```

`60_000 ms` là **giá trị minh họa**, không phải hằng số cho mọi app. Nếu request dài hơn lease, Worker cũ có thể vẫn gửi khi Worker mới giành quyền. Lease **không** thay thế server idempotency. Đối với thời gian thực tế, cần xét timeout mạng, sai lệch đồng hồ, recovery, overflow và cơ chế gia hạn lease có điều kiện.

### 15.3. Nếu session đổi sau claim nhưng trước HTTP

Ở S1, một Worker có thể claim row A rồi nhìn thấy session đã chuyển sang B. Không được dùng token B để tiếp tục. Hãy trả row về PENDING **bằng lease token đang sở hữu**, không xóa row.

Thêm vào `SyncMutationDao`:

```kotlin
@Query(
    """
    UPDATE sync_outbox
    SET state = 'PENDING',
        leaseId = NULL,
        leaseUntilMillis = 0
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND sequence = :sequence
      AND state = 'IN_FLIGHT'
      AND leaseId = :leaseId
    """
)
suspend fun releaseClaim(
    accountId: String,
    noteId: String,
    sequence: Long,
    leaseId: String
): Int
```

Chỉ dùng `releaseClaim` khi **chưa khởi tạo request có side effect** hoặc khi đã có bằng chứng rằng replay được phép. Nếu request đã bắt đầu mà kết quả không rõ, việc chuyển thẳng PENDING có thể dẫn tới gửi lặp khi token A trở lại; xử lý `UNCERTAIN`/đối soát như phần 19.

### 15.4. Khóa lease là quyền sửa trạng thái local, không là quyền server

`leaseId` giúp chặn Worker cũ ghi kết quả lên row đã thuộc Worker mới. Nó không bảo đảm Worker cũ chưa làm side effect trên server. Do đó:

- **Local claim safety:** Room transaction và conditional UPDATE.
- **Remote replay safety:** API idempotency/đối soát đúng mutation ID.
- **Account safety:** token A cho A, token B cho B, authorization phía server.
- **UI safety:** state gắn account và guard khi render.

Không dùng một trong bốn cơ chế để thay thế ba cơ chế còn lại.

## 16. Gửi API: không bao giờ lấy nhầm credential B

Một gateway mạng nên nhận **credential đã được xác minh thuộc cùng account với mutation**, không tự đọc token foreground.

### 16.1. Network gateway có boundary kiểm tra scope

```kotlin
data class MutationAck(
    val accountId: String,
    val noteId: String,
    val mutationId: String,
    val serverRevision: Long?,
    val remoteId: String?
)

sealed interface SendResult {
    data class Ack(
        val value: MutationAck
    ) : SendResult

    data class Retryable(
        val notBeforeMillis: Long
    ) : SendResult

    data object NeedsAuth : SendResult
    data object Conflict : SendResult
    data object UnknownOutcome : SendResult
}

interface ScopedMutationGateway {
    suspend fun send(
        mutation: SyncMutationEntity,
        credential: ScopedCredential,
        head: SyncHeadEntity
    ): SendResult
}
```

Ở adapter Retrofit/HTTP thực tế:

```kotlin
suspend fun guardCredential(
    mutation: SyncMutationEntity,
    credential: ScopedCredential
) {
    check(
        credential.accountId == mutation.accountId
    ) {
        "Không được dùng credential khác account"
    }
}
```

Hàm trên chỉ minh họa **defense-in-depth phía client**. Một object `ScopedCredential` do app tự tạo không chứng minh token bên trong có quyền của account đó. `AccountScopedCredentialProvider` cần mapping đáng tin; **server** phải xác thực token và kiểm tra quyền với tài nguyên được yêu cầu.

### 16.2. Gửi payload snapshot và mutation ID bất biến

```kotlin
// Pseudocode adapter:
// request.accountId  = mutation.accountId
// request.noteId     = mutation.noteId
// request.body       = mutation.payloadJson
// request.idempotencyKey = mutation.mutationId
// request.authorization = credential.accessToken
```

Không viết:

```kotlin
// PHẢN VÍ DỤ: accountId và token không cùng phạm vi.
request.accountId = mutation.accountId  // A
request.token = auth.currentToken()      // B
```

Với API có server-generated remote ID, `UPDATE` hoặc `DELETE` của A:N01 phải đợi `CREATE` được ACK và mapping `remoteId` được lưu trong head của **A:N01**. Không dùng remote ID của B:N01 dù cùng local noteId.

### 16.3. Trường hợp server cấp quyền chia sẻ liên tài khoản

Một sản phẩm có thể cho phép một người dùng truy cập tài nguyên của một workspace khác khi đã được **ủy quyền**. Khi đó không đơn giản cấm mọi accountId khác active. Nhưng quy tắc vẫn phải rõ: credential/request phải có quyền với tài nguyên **theo server contract**, và mutation phải giữ **owner/resource scope** ban đầu. Không tự gắn nhãn mutation của A thành mutation của B để qua một bước kiểm tra.

## 17. ACK đúng tài khoản, đúng mutation, đúng lease và thứ tự

ACK từ server không được cập nhật một hàng khác chỉ vì cùng `noteId=N01`.

### 17.1. Transaction ghi ACK vào Room

```kotlin
suspend fun persistAck(
    database: NotesDatabase,
    claim: ClaimedMutation,
    ack: MutationAck
): Boolean =
    database.withTransaction {
        val mutation = claim.mutation
        val dao = database.mutationDao()

        val current = dao.find(
            mutation.accountId,
            mutation.noteId,
            mutation.sequence
        ) ?: return@withTransaction false

        val head = database.headDao().find(
            mutation.accountId,
            mutation.noteId
        ) ?: error("Thiếu sync head")

        if (
            current.state != "IN_FLIGHT" ||
            current.leaseId != claim.leaseId ||
            current.mutationId != mutation.mutationId ||
            ack.accountId != mutation.accountId ||
            ack.noteId != mutation.noteId ||
            ack.mutationId != mutation.mutationId ||
            mutation.sequence !=
                head.lastAckedSequence + 1L
        ) {
            return@withTransaction false
        }

        database.headDao().upsert(
            head.copy(
                lastAckedSequence = mutation.sequence,
                remoteId = ack.remoteId ?: head.remoteId,
                serverRevision =
                    ack.serverRevision ?: head.serverRevision
            )
        )

        check(
            dao.deleteExact(
                mutation.accountId,
                mutation.noteId,
                mutation.sequence
            ) == 1
        )

        if (
            head.lastAllocatedSequence ==
                mutation.sequence
        ) {
            database.noteDao().markClean(
                mutation.accountId,
                mutation.noteId
            )
        }

        true
    }
```

**Trong production**, tầng gateway phải đảm bảo ACK có ý nghĩa nghiệp vụ (server đã commit mutation hoặc trả lại kết quả của idempotency key đã xử lý), không chỉ JSON tự điền từ client. Nếu API trả `202 Accepted`, cần xác minh kết quả hoàn tất theo hợp đồng trước khi gọi `persistAck`.

### 17.2. Khi ACK A đến sau khi UI đã chuyển B

ACK hợp lệ vẫn có thể được ghi vào **head/outbox A**, nếu chính sách và quyền lưu cache cho phép. Điều này không đồng nghĩa hiển thị nội dung A trên màn B. UI B chỉ observe các truy vấn B. Đối với S1, điểm cấm chính là **khởi tạo request A mới khi không còn được phép**, không phải xóa mọi kết quả hợp lệ của request A đã gửi trước switch.

### 17.3. ACK cũ không làm note A sạch nếu còn lệnh mới

Ví dụ A:N01:

```text
lastAllocatedSequence = 3
lastAckedSequence = 1

ACK seq 2 đến:
  lastAckedSequence = 2
  seq 3 còn PENDING
  dirty vẫn true
```

Không báo “A đã đồng bộ” khi server mới xác nhận một snapshot cũ. Nếu local note đã sửa lần nữa, đừng ghi body cũ từ ACK vào note hiện tại.

## 18. CoroutineWorker có account policy rõ ràng

### 18.1. Tầng engine chịu trách nhiệm một lượt sync

Một Worker có thể gọi engine test được. Giao diện:

```kotlin
sealed interface AccountSyncPass {
    data object NoReadyCommands : AccountSyncPass
    data object ProgressMade : AccountSyncPass
    data object PausedForAccount : AccountSyncPass
    data object NeedsAuthentication : AccountSyncPass
    data object RetryWork : AccountSyncPass
}

interface AccountSyncEngine {
    suspend fun runAccount(
        accountId: String,
        maxCommands: Int
    ): AccountSyncPass
}
```

**Hợp đồng của `runAccount`:**

- Chỉ đọc queue có `mutation.accountId == accountId`.
- Trước khi gửi request, xác minh policy S1/S2 và credential **của accountId**.
- Claim theo sequence trong Room.
- Gọi API **ngoài transaction**.
- Sau ACK, defer, block hoặc unknown outcome: persist trạng thái trước khi Worker kết thúc.
- Không xóa lệnh chưa ACK khi bị pause.
- Có giới hạn số command/thời gian và **đường đánh thức mới** cho queue còn pending.

### 18.2. Ví dụ điều phối một mutation

```kotlin
class AccountSyncCoordinator(
    private val database: NotesDatabase,
    private val policy: ActiveOnlySendPolicy,
    private val gateway: ScopedMutationGateway,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() }
) {

    suspend fun processOne(
        accountId: String
    ): Boolean {
        // Chính sách S1 được kiểm tra TRƯỚC claim.
        val before = policy.evaluate(accountId)
        if (before !is SendPermission.Allowed) {
            return false
        }

        val claim = claimNextMutation(
            database = database,
            accountId = accountId,
            nowMillis = nowMillis()
        ) ?: return false

        // Chính sách có thể đổi trong lúc claim.
        val after = policy.evaluate(accountId)

        if (after !is SendPermission.Allowed) {
            database.mutationDao().releaseClaim(
                accountId = claim.mutation.accountId,
                noteId = claim.mutation.noteId,
                sequence = claim.mutation.sequence,
                leaseId = claim.leaseId
            )
            return false
        }

        check(
            after.credential.accountId ==
                claim.mutation.accountId
        )

        val head = database.headDao().find(
            claim.mutation.accountId,
            claim.mutation.noteId
        ) ?: error("Thiếu head")

        val outcome = try {
            gateway.send(
                mutation = claim.mutation,
                credential = after.credential,
                head = head
            )
        } catch (
            cancelled: kotlinx.coroutines.CancellationException
        ) {
            throw cancelled
        } catch (error: java.io.IOException) {
            // Timeout có thể xảy ra SAU server commit.
            SendResult.UnknownOutcome
        }

        when (outcome) {
            is SendResult.Ack ->
                persistAck(
                    database,
                    claim,
                    outcome.value
                )

            is SendResult.Retryable ->
                database.mutationDao().deferClaim(
                    claim.mutation.accountId,
                    claim.mutation.noteId,
                    claim.mutation.sequence,
                    claim.leaseId,
                    outcome.notBeforeMillis
                )

            SendResult.NeedsAuth ->
                database.mutationDao().blockClaim(
                    claim.mutation.accountId,
                    claim.mutation.noteId,
                    claim.mutation.sequence,
                    claim.leaseId,
                    "NEEDS_AUTH"
                )

            SendResult.Conflict ->
                database.mutationDao().blockClaim(
                    claim.mutation.accountId,
                    claim.mutation.noteId,
                    claim.mutation.sequence,
                    claim.leaseId,
                    "CONFLICT"
                )

            SendResult.UnknownOutcome ->
                database.mutationDao().blockClaim(
                    claim.mutation.accountId,
                    claim.mutation.noteId,
                    claim.mutation.sequence,
                    claim.leaseId,
                    "UNCERTAIN"
                )
        }

        return true
    }
}
```

Thêm các method vào `SyncMutationDao`:

```kotlin
@Query(
    """
    UPDATE sync_outbox
    SET state = 'PENDING',
        notBeforeMillis = :nextTime,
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
    nextTime: Long
): Int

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

**Phạm vi của skeleton:** `processOne` diễn tả cách xử lý **một mutation**. App thật phải kiểm tra row count của `release/defer/block` và xử lý lỗi commit Room, phục hồi lease, giới hạn retry, backend idempotency và thời điểm scheduling. `SendResult.Retryable` chỉ được dùng khi gateway đã xác minh replay cùng mutation **an toàn** theo contract. `UnknownOutcome` phải được đối soát trước khi requeue nếu không bảo đảm idempotency.

**Race còn tồn tại:** Session có thể đổi ngay sau `policy.evaluate` lần hai. Gateway vẫn chỉ nhận **token A đã được chọn cho mutation A**, không thay sang token B. Để S1 không khởi tạo HTTP request mới sau switch theo một ranh giới chặt, cần một request gate/cancellation protocol được đồng bộ với session switch; không giữ mutex session xuyên một HTTP call dài rồi làm UI không chuyển được tài khoản. Xem phần 19.

### 18.3. CoroutineWorker thật với DI

```kotlin
import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

@HiltWorker
class NoteSyncWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val engine: AccountSyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            KEY_ACCOUNT_ID
        ) ?: return Result.failure()

        return when (
            engine.runAccount(
                accountId = accountId,
                maxCommands = 20
            )
        ) {
            AccountSyncPass.NoReadyCommands,
            AccountSyncPass.ProgressMade,
            AccountSyncPass.PausedForAccount,
            AccountSyncPass.NeedsAuthentication ->
                Result.success()

            AccountSyncPass.RetryWork ->
                Result.retry()
        }
    }

    companion object {
        const val KEY_ACCOUNT_ID = "accountId"
    }
}
```

**Để đoạn Hilt Worker chạy thực tế**, cần Hilt WorkManager dependencies/annotation processing đúng version, đăng ký `HiltWorkerFactory` qua WorkManager configuration và bind `AccountSyncEngine`. Không tạo Worker với dependency riêng rồi kỳ vọng WorkManager tự gọi constructor đó. Nếu không dùng Hilt, dùng custom `WorkerFactory` phù hợp.

**`Result.success()`** ở `PausedForAccount` chỉ là kết thúc **lượt xử lý** hiện tại; mutation A vẫn PENDING trong Room. Khi người dùng trở về A, một cơ chế kích hoạt lại Worker là bắt buộc. Không dùng `Result.success()` để suy “A đã sync”.

### 18.4. Một engine cần kiểm tra trạng thái của mỗi mutation

Nếu N01 bị defer do lỗi tạm thời, engine có thể tiếp tục N02 độc lập khi được phép. Đừng thoát toàn bộ Worker ngay với `Result.retry()` chỉ vì mutation đầu tiên gặp một lỗi có thể được persist và defer; làm vậy dễ khiến N02 bị chặn không cần thiết. Một pass nên có giới hạn số mutation và thời gian, không chạy vô hạn.

## 19. Cơ chế cấm request sau switch mà không gửi nhầm token

Có ba mốc khác nhau:

1. Worker **đang cân nhắc** gửi mutation A.
2. Request A **đã bắt đầu** với token A.
3. Server A **đã commit** mutation.

### 19.1. Ranh giới nào có thể khóa ở client?

Client có thể điều phối **quyền bắt đầu request** với session switch, ví dụ:

- Một actor/queue điều phối các quyết định `BeginRequest(accountId, generation)` và `SwitchTo(accountId)` theo thứ tự.
- Khi `SwitchTo(B)` được chấp nhận, không cấp quyền `BeginRequest(A)` mới trong chính sách S1.
- Những request A **đã được cấp phép và bắt đầu** phải được quản lý như in-flight, không đổi token sang B.
- Không khóa UI chờ request mạng kết thúc: thông báo ngay session B, phần đồng bộ A xử lý kết quả muộn/không chắc chắn ở tầng queue.

Một giản đồ:

```text
BeginRequest(A) được cho phép trước switch
     -> A request có thể đang IN_FLIGHT
SwitchTo(B) được chấp nhận
     -> UI chỉ B
     -> BeginRequest(A) sau đó bị từ chối
     -> response A cũ nếu hợp lệ: ACK vào Room A
     -> nếu timeout: UNCERTAIN A, chờ đối soát
```

Đây là **giao thức điều phối**, không phải một flag đọc một lần. Nếu yêu cầu cấm tuyệt đối request A mới sau sự kiện switch, cần kiểm thử thứ tự begin/switch dưới tải đồng thời và bảo đảm mọi đường HTTP đều qua gate đó.

### 19.2. Không coi cancel là server rollback

Một lần `WorkManager.cancelUniqueWork("note-sync-A")` có thể dừng coroutine client. Server có thể đã nhận và hoàn tất request trước khi cancellation lan tới. Vì thế:

- Không xóa mutation A chỉ vì work CANCELLED.
- Không kết luận “sửa A chưa hề lên server”.
- Không cho mutation A seq 2 vượt seq 1 chưa ACK.
- Giữ mutation ID/payload cũ để đối soát hoặc replay an toàn.
- Nếu người dùng chọn “xóa dữ liệu A khỏi thiết bị”, phải giải thích giới hạn đối với request đã gửi (phần 21).

### 19.3. Khi server hỗ trợ idempotency

Nếu server bảo đảm `mutationId` là idempotency key trong một phạm vi/thời hạn được xác minh:

```text
Client gửi A:a-m-101 với payload P
Server commit nhưng response mất
Client quay lại A
Client retry CÙNG a-m-101 và payload P
Server trả kết quả đã commit
Client commit ACK A:a-m-101
Mới mở seq 2
```

Nếu server **không** có idempotency/tra cứu kết quả, timeout gửi mutation có side effect là `UNCERTAIN`; không tự tạo key mới rồi gửi tiếp.

## 20. Recovery khi A quay lại

Theo chính sách S1:

1. User xác thực lại A thành công.
2. Session foreground trở thành A với `generation` mới.
3. Repository/scheduler đánh thức sync của A.
4. Worker đọc lại outbox **A**, không dựa vào một list RAM cũ.
5. Với PENDING đủ điều kiện: claim/gửi theo thứ tự.
6. Với `NEEDS_AUTH`: xác minh account đã đủ quyền rồi chuyển về PENDING theo policy.
7. Với `UNCERTAIN`: đối soát server hoặc replay cùng mutation ID khi an toàn.
8. Với IN_FLIGHT còn sót sau process death: kiểm tra lease và quyết định phục hồi có chủ đích.
9. Sau ACK, UI A nhận cập nhật từ Room.

### 20.1. Không làm mất lệnh do race của ExistingWorkPolicy.KEEP

Một cửa sổ race thường gặp:

```text
Worker A tìm không có command ready
    ↓
Repository enqueue mutation A mới
    ↓
enqueueUniqueWork(KEEP) thấy Worker A còn RUNNING
    ↓
WorkRequest mới bị bỏ
    ↓
Worker A trả success
    ↓
Mutation A mới có thể nằm mãi trong Room
```

Do đó cần **đường đánh thức bền vững** ngoài mỗi lần `enqueueUniqueWork(KEEP)`, như reconciliation job, quét pending khi active account thay đổi, hoặc giao thức scheduler state có khả năng đảm bảo không bỏ sót. Không tuyên bố `KEEP` tự đóng hoàn toàn race này.

### 20.2. notBeforeMillis và lệnh đang defer

Nếu API yêu cầu retry sau một thời điểm, lưu `notBeforeMillis` ở outbox. Một WorkRequest có thể được hẹn bằng `initialDelay` thích hợp, nhưng WorkManager không bảo đảm chạy chính xác thời điểm; DAO vẫn phải chặn gửi trước hạn. Nếu người dùng chuyển account trong lúc chờ, S1 tiếp tục giữ mutation và đánh thức khi A active + đã đến hạn.

### 20.3. Lease hết hạn sau process death

Thêm vào `SyncMutationDao`:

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
suspend fun quarantineExpiredLease(
    accountId: String,
    nowMillis: Long
): Int
```

Chuyển IN_FLIGHT hết hạn sang UNCERTAIN không có nghĩa “server chắc chắn đã nhận” hoặc “server chắc chắn chưa nhận”; nó có nghĩa **client không có bằng chứng đáng tin để tự ACK**. Tùy hợp đồng server, có thể đối soát theo mutation ID trước khi requeue.

## 21. Logout, giữ cache, xóa tài khoản và quyền riêng tư

**Switch A → B** không nhất thiết là **logout A**. Hai thao tác này cần quy tắc riêng.

### 21.1. Switch: foreground thay đổi, outbox chưa chắc phải đổi

Với chính sách S1, khi chuyển sang B:

- Session foreground đổi sang B.
- Room outbox của A giữ nguyên.
- WorkRequest của A có thể kết thúc lượt do policy, hoặc bị cancel theo kế hoạch phục hồi.
- UI B chỉ đọc/cache B.
- Khi trở về A, pending A được xử lý theo quyền mới.

Với S2, outbox A có thể tiếp tục sync nền nếu credential A còn hợp lệ và người dùng đã cho phép; UI B vẫn tách biệt.

### 21.2. Logout: credential và local data là hai quyết định khác nhau

Một chính sách logout nên định nghĩa:

| Câu hỏi | Các lựa chọn hợp lệ tùy sản phẩm |
| --- | --- |
| Thu hồi token A? | Xóa local token, revoke server session nếu có API phù hợp |
| Giữ pending A? | Giữ mã hóa/khóa truy cập chờ login lại, hoặc xử lý quy trình xuất/xóa rõ ràng |
| Xóa cache A? | Theo chính sách retention/privacy, không xóa B |
| Có mutation A chưa ACK? | Cảnh báo “Các thay đổi này chưa được đồng bộ” |
| Có request A IN_FLIGHT? | Không thể hứa đã rollback server; đối soát khi cần |
| Khi login lại A? | Tải lại session và tiếp tục outbox theo policy |
| Khi xóa tài khoản vĩnh viễn? | Thực hiện quy trình xóa theo backend/chính sách; không coi xóa local cache là xóa tài khoản server |

Không áp dụng một `DELETE FROM local_notes`/`sync_outbox` không có `WHERE accountId` để dọn A; có thể xóa luôn dữ liệu B.

### 21.3. Dọn dữ liệu A chưa ACK có thể là mất dữ liệu

Nếu người dùng cố ý chọn **“Xóa dữ liệu chưa đồng bộ trên thiết bị”**, hệ thống cần trình bày rõ hậu quả:

- Những thay đổi chỉ tồn tại local có thể mất vĩnh viễn.
- Một vài request đã gửi có thể vẫn đã commit server, dù local đã được xóa.
- Nếu có bản sao lưu/export cho phép, cân nhắc cung cấp trước khi xóa.
- Xóa cache/outbox cục bộ **không đồng nghĩa** xóa nội dung từ server.
- Dữ liệu nhạy cảm có thể đòi hỏi xóa/mã hóa khóa và điều phối chính sách retention chuyên biệt.

Không tự thực hiện lựa chọn có tính mất dữ liệu chỉ vì user chạm nút **“Chuyển tài khoản”**.

### 21.4. Đăng xuất khi Worker đã có token A trong RAM

Thu hồi token A ở local không chắc tự chặn một HTTP request đã được tạo với token đó. Nếu yêu cầu nghiêm về access revocation, phải phối hợp server-side session revocation và giao thức request gate; không chỉ set `currentToken = null` rồi coi mọi request cũ vô hiệu.

## 22. UI: không để StateFlow của A lóe lên dưới màn B

Khi UI thu thập Room Flow của A, đổi tài khoản sang B không đảm bảo nội dung A biến mất khỏi state **ngay trong mọi frame**. `StateFlow` có replay; một giá trị A có thể còn trong biến nhớ khi luồng B chưa phát.

### 22.1. Dùng UI state gắn accountId

```kotlin
sealed interface NotesUiState {
    data object SignedOut : NotesUiState

    data class Loading(
        val accountId: String
    ) : NotesUiState

    data class Content(
        val accountId: String,
        val items: List<LocalNoteEntity>,
        val outstandingMutations: Int
    ) : NotesUiState
}
```

### 22.2. DAO quan sát mutation count theo tài khoản

Thêm vào `SyncMutationDao`:

```kotlin
@Query(
    "SELECT COUNT(*) FROM sync_outbox " +
    "WHERE accountId = :accountId"
)
fun observeOutstandingCount(
    accountId: String
): kotlinx.coroutines.flow.Flow<Int>
```

Số này bao gồm PENDING, IN_FLIGHT, NEEDS_AUTH, CONFLICT, UNCERTAIN nếu chưa dọn. Không dùng chỉ `state='PENDING'` để kết luận đã đồng bộ: một mutation bị block vẫn là thay đổi chưa xác nhận.

### 22.3. ViewModel chuyển nguồn theo active session

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    private val database: NotesDatabase,
    private val session: SessionController
) : ViewModel() {

    @OptIn(ExperimentalCoroutinesApi::class)
    val uiState: StateFlow<NotesUiState> =
        session.session
            .flatMapLatest { snapshot ->
                val accountId =
                    snapshot.activeAccountId

                if (accountId == null) {
                    flowOf(NotesUiState.SignedOut)
                } else {
                    combine(
                        database.noteDao()
                            .observeByAccount(accountId),
                        database.mutationDao()
                            .observeOutstandingCount(accountId)
                    ) { notes, outstanding ->
                        NotesUiState.Content(
                            accountId = accountId,
                            items = notes,
                            outstandingMutations = outstanding
                        ) as NotesUiState
                    }.onStart {
                        emit(
                            NotesUiState.Loading(accountId)
                        )
                    }
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    5_000
                ),
                initialValue = NotesUiState.SignedOut
            )
}
```

`flatMapLatest` hủy collection nguồn A khi session đổi và bắt đầu collect Room của B. `Loading(B)` giúp không diễn giải dữ liệu cũ là dữ liệu mới. Tuy nhiên, `stateIn` có thể giữ `Content(A)` trong một khoảng rất ngắn; vì vậy **UI còn cần guard account** ở bước render.

### 22.4. Compose guard trước khi render Content

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(
    session: SessionController,
    viewModel: NotesViewModel
) {
    val active by session.session
        .collectAsStateWithLifecycle()

    val notesState by viewModel.uiState
        .collectAsStateWithLifecycle()

    when (val state = notesState) {
        NotesUiState.SignedOut -> {
            if (active.activeAccountId == null) {
                Text("Đăng nhập để xem ghi chú")
            } else {
                Text("Đang chuyển tài khoản")
            }
        }

        is NotesUiState.Loading -> {
            Text("Đang tải ghi chú")
        }

        is NotesUiState.Content -> {
            if (
                state.accountId != active.activeAccountId
            ) {
                Text("Đang chuyển tài khoản")
            } else {
                Column {
                    Text(
                        "Ghi chú tài khoản: " +
                            state.accountId
                    )
                    Text(
                        "Thay đổi chưa đồng bộ: " +
                            state.outstandingMutations
                    )
                    state.items.forEach { note ->
                        Text(note.title)
                    }
                }
            }
        }
    }
}
```

Trong production, dùng `LazyColumn`/Paging cho danh sách dài thay vì `forEach` trong Compose, hiển thị nút/thông báo lỗi đồng bộ và string resources. Điều bắt buộc ở đây là **không render `Content(A)` dưới `active=B`**, kể cả một frame.

### 22.5. Không tin noteId từ navigation khi đã switch

Một deep link `/notes/N01` không nói rõ note thuộc account nào khi A và B đều có N01. Route nên lấy account **từ session được xác thực**, rồi Repository tìm đúng `(accountId,N01)`. Nếu có chia sẻ workspace hoặc resource liên tài khoản, cần xác minh permission với server, không tự dùng accountId URL để đọc cache nhạy cảm.

## 23. Chuyển phiên và màn chi tiết đang sửa

Một tình huống khác: người dùng mở editor của A:N01, nhấn Lưu, rồi ngay lập tức chuyển sang B. Một callback bất đồng bộ của editor A đến muộn sau khi màn B đã được tạo.

### 23.1. Session generation của form

Khi editor A được mở:

```kotlin
data class EditorOrigin(
    val accountId: String,
    val sessionGeneration: Long,
    val noteId: String
)
```

Khi nhấn Lưu, event mang `sessionGeneration` đã nhận lúc mở form. Repository so với active session tại thời điểm enqueue trong một ranh giới được tuần tự hóa (như `runFromScreen` ở phần 10.3). Nếu đã đổi A → B:

- Từ chối callback cũ hoặc hướng dẫn người dùng lưu dưới A theo một luồng **được xác thực lại**.
- Không lấy nội dung form A rồi tự lưu thành B:N01 chỉ vì noteId giống nhau.
- Nếu local transaction A đã commit trước switch, đó là thay đổi A hợp lệ và queue A tiếp tục giữ mutation.

### 23.2. Đổi account không làm một thao tác đã commit thành “thuộc B”

**Hai tình huống khác nhau:**

**Tình huống 1:** Edit A được Room commit trước switch B. Khi đó mutation A tồn tại; scheduler có thể chạy muộn nhưng vẫn phải dùng account A.

**Tình huống 2:** Editor A gửi event sau khi switch B đã được chấp nhận. Nếu policy không cho chỉnh note A khi B foreground, event bị từ chối; không gọi `editCurrentNote` lấy B theo active session rồi sửa B:N01 vô tình.

### 23.3. Trạng thái pending không được tự ẩn

Khi A đang có mutation PENDING nhưng UI đã ở B, giao diện B có thể không cần hiển thị chi tiết pending A vì privacy. Tuy nhiên, khi quay lại A, màn nên hiển thị rõ **“Đã lưu trên thiết bị, chưa đồng bộ”**. Một thông báo tổng hợp “Có dữ liệu tài khoản khác chưa đồng bộ” có thể được cân nhắc nếu không lộ metadata nhạy cảm và người dùng đã cho phép.


## 24. Kiểm thử Room: A và B cùng có N01 nhưng queue độc lập

Một fake DAO trên `MutableList` có thể giúp test thuật toán, nhưng **không kiểm tra** composite primary key, câu `WHERE` hoặc Room transaction thật. Để test đúng dữ liệu cục bộ, dùng **Room in-memory database** trong `androidTest`.

### 24.1. Tạo database test mới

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
class AccountSwitchOutboxTest {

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

    private suspend fun seedNote(
        accountId: String,
        noteId: String,
        title: String
    ) {
        database.noteDao().upsert(
            LocalNoteEntity(
                accountId = accountId,
                noteId = noteId,
                title = title,
                body = "Nội dung " + accountId,
                localRevision = 1L,
                dirty = false,
                deletedLocally = false
            )
        )
    }

    private suspend fun seedPendingUpdate(
        accountId: String,
        noteId: String,
        mutationId: String
    ) {
        database.headDao().upsert(
            SyncHeadEntity(
                accountId = accountId,
                noteId = noteId,
                lastAllocatedSequence = 1L,
                lastAckedSequence = 0L,
                remoteId = "remote-" + accountId,
                serverRevision = 0L
            )
        )

        database.mutationDao().insert(
            SyncMutationEntity(
                accountId = accountId,
                noteId = noteId,
                sequence = 1L,
                mutationId = mutationId,
                kind = "UPDATE",
                payloadJson =
                    """{"title":"Bản cập nhật"}""",
                localRevision = 2L,
                createdAtMillis = 100L
            )
        )
    }

    // Các test sau đặt trong cùng class.
}
```

Test chạy với `AndroidJUnit4`, Room, KSP, androidx.test, coroutines-test và Android emulator/thiết bị. Mỗi test có database mới, tránh chia sẻ trạng thái giữa các ca. `remoteId` trong fixture chỉ là placeholder thuộc account, không suy remote ID thật từ tên account trong sản phẩm.

### 24.2. Test hai tài khoản trùng N01

```kotlin
@Test
fun sameNoteIdInDifferentAccountsIsIndependent() =
    runTest {
        seedNote("A", "N01", "Kotlin của A")
        seedNote("B", "N01", "Compose của B")

        seedPendingUpdate("A", "N01", "a-m-101")
        seedPendingUpdate("B", "N01", "b-m-201")

        assertEquals(
            "Kotlin của A",
            database.noteDao()
                .find("A", "N01")?.title
        )
        assertEquals(
            "Compose của B",
            database.noteDao()
                .find("B", "N01")?.title
        )

        assertEquals(
            "a-m-101",
            database.mutationDao()
                .nextEligible("A", 1_000L)
                ?.mutationId
        )
        assertEquals(
            "b-m-201",
            database.mutationDao()
                .nextEligible("B", 1_000L)
                ?.mutationId
        )
    }
```

Nếu query quên `accountId` hoặc key chỉ là `noteId`, test sẽ phát hiện lệnh A/B bị trộn. Đồng thời cần test các lệnh cleanup/logout chỉ xóa đúng dữ liệu tài khoản có chủ đích.

## 25. Test Repository: đã enqueue A, rồi switch sang B

Mục tiêu: chứng minh mutation đã được tạo dưới account A **không bị đổi thành B** sau switch.

### 25.1. Fake scheduler và encoder

```kotlin
class RecordingScheduler : SyncScheduler {
    val requestedAccounts =
        mutableListOf<String>()

    override fun requestSync(accountId: String) {
        requestedAccounts += accountId
    }
}

class FixedEncoder : MutationEncoder {
    override fun updatePayload(
        title: String,
        body: String
    ): String = title + "|" + body
}
```

### 25.2. Test enqueue và switch

```kotlin
@Test
fun switchingToBDoesNotReassignPendingMutationA() =
    runTest {
        seedNote("A", "N01", "Kotlin A")
        seedNote("B", "N01", "Compose B")

        val session = SessionController(
            SessionSnapshot(
                activeAccountId = "A",
                generation = 7L
            )
        )

        val scheduler = RecordingScheduler()
        val repository = NotesRepository(
            database = database,
            session = session,
            encoder = FixedEncoder(),
            scheduler = scheduler,
            nowMillis = { 100L },
            newMutationId = { "a-m-101" }
        )

        repository.editCurrentNote(
            noteId = "N01",
            title = "Kotlin A mới",
            body = "Bản sửa offline của A"
        )

        session.switchTo("B")

        val a = database.mutationDao()
            .snapshotForAccount("A")
        val b = database.mutationDao()
            .snapshotForAccount("B")

        assertEquals(1, a.size)
        assertEquals("a-m-101", a.single().mutationId)
        assertEquals("A", a.single().accountId)
        assertEquals(
            "Kotlin A mới|Bản sửa offline của A",
            a.single().payloadJson
        )
        assertTrue(b.isEmpty())

        assertEquals(
            listOf("A"),
            scheduler.requestedAccounts
        )

        assertEquals(
            "Compose B",
            database.noteDao()
                .find("B", "N01")?.title
        )
    }
```

Đây là test trọng tâm: scheduler nhận **A** dù UI đã switch sang B trước khi kiểm tra kết quả. Lệnh A vẫn tồn tại với payload snapshot và mutation ID gốc; bản ghi B:N01 không đổi.

### 25.3. Test stale editor generation

```kotlin
@Test
fun staleEditorEventIsRejectedAfterSwitch() =
    runTest {
        val session = SessionController(
            SessionSnapshot("A", generation = 7L)
        )

        val editorGeneration = 7L
        session.switchTo("B")

        var didWrite = false

        var rejected = false
        try {
            session.runFromScreen(
                originatingGeneration =
                    editorGeneration
            ) {
                didWrite = true
            }
        } catch (expected: IllegalStateException) {
            rejected = true
        }

        assertTrue(rejected)
        assertFalse(didWrite)
    }
```

Test chỉ chứng minh check generation ở session boundary. Để test toàn luồng lưu ghi chú, đưa `originatingGeneration` vào API repository thực, rồi xác minh không có bất kỳ row B:N01 nào bị sửa bởi callback editor A.

## 26. Test Worker: chuyển sang B không gửi mutation A bằng token B

### 26.1. Fake credential provider có scope rõ

```kotlin
class FakeCredentialProvider :
    AccountScopedCredentialProvider {

    private val map = mapOf(
        "A" to ScopedCredential(
            accountId = "A",
            accessToken = "token-A"
        ),
        "B" to ScopedCredential(
            accountId = "B",
            accessToken = "token-B"
        )
    )

    override suspend fun credentialFor(
        accountId: String
    ): ScopedCredential? = map[accountId]
}
```

### 26.2. Fake gateway ghi lại account và token được dùng

```kotlin
data class GatewayCall(
    val ownerAccountId: String,
    val tokenAccountId: String,
    val token: String,
    val mutationId: String
)

class RecordingGateway : ScopedMutationGateway {
    val calls = mutableListOf<GatewayCall>()

    override suspend fun send(
        mutation: SyncMutationEntity,
        credential: ScopedCredential,
        head: SyncHeadEntity
    ): SendResult {
        calls += GatewayCall(
            ownerAccountId = mutation.accountId,
            tokenAccountId = credential.accountId,
            token = credential.accessToken,
            mutationId = mutation.mutationId
        )

        return SendResult.Ack(
            MutationAck(
                accountId = mutation.accountId,
                noteId = mutation.noteId,
                mutationId = mutation.mutationId,
                serverRevision = 1L,
                remoteId = head.remoteId
            )
        )
    }
}
```

**Cảnh báo:** Fake test giữ token giả trong RAM để assertion. Với production, **không log token thật** vào Room, analytics hoặc logcat. Server phải xác minh token thực sự thuộc account được khai báo.

### 26.3. Test chính sách S1: Worker A bị pause khi B active

```kotlin
@Test
fun workerForAAfterSwitchToBDoesNotSend() =
    runTest {
        seedNote("A", "N01", "Nội dung A")
        seedPendingUpdate("A", "N01", "a-m-101")

        val session = SessionController(
            SessionSnapshot("A", 1L)
        )
        session.switchTo("B")

        val policy = ActiveOnlySendPolicy(
            session,
            FakeCredentialProvider()
        )
        val gateway = RecordingGateway()
        val coordinator = AccountSyncCoordinator(
            database = database,
            policy = policy,
            gateway = gateway,
            nowMillis = { 1_000L }
        )

        val processed = coordinator.processOne("A")

        assertFalse(processed)
        assertTrue(gateway.calls.isEmpty())
        assertEquals(
            "PENDING",
            database.mutationDao().find(
                "A", "N01", 1L
            )?.state
        )
    }
```

**Kết luận test:** Khi B active, policy S1 **không gọi network cho A**, mutation của A không mất. Không có thao tác nào ở đây dùng token B cho mutation A.

### 26.4. Test Worker B chỉ dùng credential B

```kotlin
@Test
fun workerForBUsesBTokenAndKeepsAQueue() =
    runTest {
        seedNote("A", "N01", "Kotlin A")
        seedNote("B", "N01", "Compose B")

        seedPendingUpdate("A", "N01", "a-m-101")
        seedPendingUpdate("B", "N01", "b-m-201")

        val session = SessionController(
            SessionSnapshot("B", 8L)
        )
        val gateway = RecordingGateway()

        val coordinator = AccountSyncCoordinator(
            database = database,
            policy = ActiveOnlySendPolicy(
                session,
                FakeCredentialProvider()
            ),
            gateway = gateway,
            nowMillis = { 1_000L }
        )

        val processed = coordinator.processOne("B")

        assertTrue(processed)
        assertEquals(1, gateway.calls.size)
        assertEquals(
            "B",
            gateway.calls.single().ownerAccountId
        )
        assertEquals(
            "B",
            gateway.calls.single().tokenAccountId
        )
        assertEquals(
            "token-B",
            gateway.calls.single().token
        )

        assertNotNull(
            database.mutationDao().find(
                "A", "N01", 1L
            )
        )
        assertNull(
            database.mutationDao().find(
                "B", "N01", 1L
            )
        )
    }
```

**Lưu ý fixture:** `seedPendingUpdate` tạo một mutation B nhưng `LocalNoteEntity.dirty` ban đầu là false; test trên tập trung kiểm tra **scope của gateway và outbox**, không kiểm tra UI dirty. Test đồng bộ thực tế cần fixture dirty=true khi có pending mutation.

### 26.5. Test A active lại: dùng token A, không dùng token B

Một test nối tiếp:

1. Từ test S1, A còn PENDING và B active.
2. Gọi `session.switchTo("A")` khi A đã xác thực thành công.
3. Gọi `coordinator.processOne("A")`.
4. Assert fake gateway nhận `owner=A`, `tokenAccount=A`, `mutationId=a-m-101`.
5. Assert outbox A seq1 được xóa **chỉ sau ACK**, head A có `lastAckedSequence=1`.
6. Assert cache/mutation B không đổi.

Nếu fake credential A trả `null` sau logout, policy phải trả `NeedsAuth`, **không** fallback sang credential B.

## 27. Test request A đã gửi trước switch và ACK về muộn

Một tình huống độc lập:

```text
t1  Worker A claim a-m-101, lease=lease-A
t2  Worker A gửi UPDATE(A,N01) bằng token-A
t3  User switch UI từ A sang B
t4  Server đã commit a-m-101
t5  Client nhận ACK hợp lệ của A
```

Một ACK hợp lệ, đúng mutation/lease và thứ tự có thể được persist trong **Room A**, dù UI đang B. Nó **không** là lý do chuyển UI về A hoặc cập nhật B:N01.

### 27.1. Test transaction ACK từ A không thay đổi B

```kotlin
@Test
fun lateAckFromAChangesOnlyAQueue() = runTest {
    seedNote("A", "N01", "A draft")
    seedNote("B", "N01", "B unchanged")
    seedPendingUpdate("A", "N01", "a-m-101")
    seedPendingUpdate("B", "N01", "b-m-201")

    val claimed = claimNextMutation(
        database,
        accountId = "A",
        nowMillis = 1_000L,
        newLeaseId = { "lease-A" }
    )
    assertNotNull(claimed)

    val session = SessionController(
        SessionSnapshot("A", 7L)
    )
    session.switchTo("B")

    val acked = persistAck(
        database,
        claim = checkNotNull(claimed),
        ack = MutationAck(
            accountId = "A",
            noteId = "N01",
            mutationId = "a-m-101",
            serverRevision = 5L,
            remoteId = "remote-A"
        )
    )

    assertTrue(acked)
    assertNull(
        database.mutationDao()
            .find("A", "N01", 1L)
    )
    assertNotNull(
        database.mutationDao()
            .find("B", "N01", 1L)
    )
    assertEquals(
        "B unchanged",
        database.noteDao()
            .find("B", "N01")?.title
    )
    assertEquals(
        1L,
        database.headDao()
            .find("A", "N01")?.lastAckedSequence
    )
    assertEquals(
        0L,
        database.headDao()
            .find("B", "N01")?.lastAckedSequence
    )
}
```

### 27.2. Test ACK sai account không được áp dụng

Thêm một test có row A đang IN_FLIGHT, nhưng đưa vào `persistAck` một `MutationAck(accountId="B", noteId="N01", mutationId="a-m-101", ...)`. Kết quả phải **false**, head A không tăng và mutation A không bị xóa. Đây là lớp kiểm tra dữ liệu response phòng vệ; backend vẫn phải phân quyền đúng.

### 27.3. Test bị dừng giữa lúc gửi

Cần fake gateway có thể giả lập:

- Server commit một mutation A;
- Client không nhận response do timeout/cancellation;
- Row A vẫn `IN_FLIGHT/UNCERTAIN`, không tự ACK;
- Khi A được phép sync lại, cùng mutationId/payload được đối soát hoặc retry theo idempotency contract;
- Chỉ sau ACK seq1 mới gửi seq2.

**Không thể chứng minh tình huống này chỉ bằng test Room in-memory**; cần fake transport có log server-side effect và test SyncEngine/recovery.

## 28. Ma trận kiểm thử toàn luồng

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| AS01 | A và B đều có N01 | Hai Entity/queue theo composite key độc lập |
| AS02 | Enqueue A offline | Note A + head A + mutation A trong một transaction |
| AS03 | Switch A → B sau enqueue | `mutation.accountId=A`, payload không đổi |
| AS04 | S1: Worker A thức khi B active | Không gửi A; A pending giữ nguyên |
| AS05 | S2: Worker A khi B active, token A hợp lệ | Có thể gửi A **bằng token A** theo policy |
| AS06 | Token A không có, token B có | Không dùng B để gửi A |
| AS07 | Worker B gửi B:N01 | Gateway dùng token B; outbox A không đổi |
| AS08 | Editor A callback sau switch B | Từ chối stale generation; không sửa B:N01 |
| AS09 | ACK A về sau switch B | Chỉ commit head/queue A |
| AS10 | ACK sai account hoặc mutationId | Không commit, không xóa row |
| AS11 | ACK seq1 khi seq2 còn pending | A vẫn dirty, không báo Synced |
| AS12 | Worker A timeout sau server commit | UNCERTAIN/đối soát; không gửi seq2 vượt |
| AS13 | Retry A với idempotency | Giữ cùng mutationId/payload; side effect chỉ một lần |
| AS14 | Logout A | Credential A không được dùng cho request mới |
| AS15 | Logout A khi còn pending | Chính sách retention minh bạch, không xóa vô tình |
| AS16 | Xóa cache A theo policy | Không xóa B hoặc dữ liệu khác scope |
| AS17 | UI vừa đổi A → B, StateFlow còn Content A | Không render dữ liệu A dưới session B |
| AS18 | B có N01 giống A | Navigation tìm B:N01, không đọc A:N01 |
| AS19 | WorkManager KEEP race gần lúc kết thúc | Mutation mới vẫn có đường wake-up |
| AS20 | App restart | Room file-backed còn outbox/account scope |
| AS21 | A đăng nhập lại | SyncScheduler đánh thức A, giải quyết pending/uncertain |
| AS22 | Request A đã gửi và WorkManager bị hủy | Không giả định remote rollback |
| AS23 | Server trả 401/403/409/429 | Chính sách auth/conflict/rate limit riêng, không retry mù |
| AS24 | Test thiết bị TalkBack/font lớn | Trạng thái sync/đổi account được thông báo rõ |

### 28.1. Unit test, integration test và UI test không thay thế nhau

- **Unit:** kiểm tra `SessionController`, policy S1/S2, generation token, gateway scope.
- **Room instrumentation:** kiểm tra composite keys, SQL query, transaction enqueue/claim/ACK.
- **SyncEngine integration:** fake server commit/timeout, idempotency, race giữa switch và gửi.
- **WorkManager test:** WorkerFactory/Hilt, InputData, unique work, Result/constraints.
- **Compose UI test:** đổi A → B trong lúc Flow A còn giá trị và xác nhận tiêu đề A **không** xuất hiện dưới session B.
- **Server authorization test:** token A không đọc/ghi B trái quyền, token B không thể ghi A nếu không có quyền hợp lệ.

Test chỉ xác nhận UI trông đúng **không chứng minh** không gửi nhầm token. Test chỉ chứng minh query Room đúng **không chứng minh** worker và server có quyền. Các lớp bảo vệ cần test riêng.

## 29. Bài thực hành: A còn hai lệnh khi B đăng nhập

### 29.1. Dữ kiện dùng chung

Ứng dụng ghi chú có hai account, cả hai đều có ghi chú `N01`. Bảng Room ở đầu tình huống:

| Account | Note | Tiêu đề local | Outbox | Head |
| --- | --- | --- | --- | --- |
| A | N01 | “Kotlin v2” | `a-m-101` UPDATE seq1; `a-m-102` DELETE seq2 | allocated=2; acked=0 |
| B | N01 | “Compose v1” | `b-m-201` UPDATE seq1 | allocated=1; acked=0 |

`a-m-101` có payload snapshot “Kotlin v2”, `a-m-102` có payload DELETE. `b-m-201` có payload snapshot “Compose v2”.

**Giả định chung:**

- Các mutations đã được ghi bền vững vào Room; cả ba ban đầu `PENDING`.
- `(A,N01)` và `(B,N01)` là hai lane độc lập; không có dependency chéo.
- WorkManager có unique work riêng theo account.
- Backend xác thực token đúng scope và hỗ trợ idempotency cho `mutationId` trong những trường hợp retry được nêu.
- Một lệnh chỉ được coi ACK khi server xác nhận đúng mutation và client commit ACK vào Room.
- Không tự gộp mutation, không có người dùng tạo lệnh mới trong các bước bài thực hành.
- Các phần A, B, C, D **độc lập**, mỗi phần bắt đầu lại từ trạng thái đầu ở bảng trên trừ phần đó nêu khác.

### 29.2. Phần A — chính sách S1: chỉ active account được đồng bộ

1. Ban đầu A active, rồi user chuyển sang B trước khi Worker A gửi request.
2. Mạng trở lại; Worker A thức dậy.
3. Worker B cũng thức dậy và có credential B hợp lệ; server ACK `b-m-201`.
4. User trở lại A, credential A được xác minh hợp lệ.
5. Worker A gửi `a-m-101`, nhận ACK và commit head A.
6. Sau đó Worker A gửi `a-m-102` DELETE, nhận ACK.

### 29.3. Phần B — chính sách S2: đa tài khoản được đồng bộ nền

1. A còn pending; user chuyển sang B.
2. Credential A vẫn hợp lệ cho background sync và người dùng đã cho phép.
3. Worker A gửi `a-m-101` và `a-m-102` bằng **credential A**, nhận đủ ACK.
4. Worker B gửi `b-m-201` bằng **credential B**, nhận ACK.
5. UI vẫn ở B trong suốt quá trình.

### 29.4. Phần C — request A đang gửi khi người dùng switch

1. Khi A active, Worker A claim `a-m-101` với lease `lease-A1`.
2. Request UPDATE A:N01 được gửi bằng token A.
3. Người dùng switch sang B.
4. Server đã commit `a-m-101` nhưng response bị mất; client không có ACK bền vững.
5. Worker A bị dừng; row có thể còn IN_FLIGHT cho đến khi recovery.
6. User trở lại A. Server cho phép đối soát hoặc retry **cùng a-m-101** theo idempotency contract.
7. Client xác minh ACK của `a-m-101`, commit head A; rồi mới được gửi `a-m-102`.

### 29.5. Phần D — logout A với lệnh chưa gửi

1. A có `a-m-101` và `a-m-102` chưa ACK.
2. User chọn **Đăng xuất A** trong khi B vẫn đăng nhập.
3. Chính sách sản phẩm chưa xác nhận có được hủy vĩnh viễn thay đổi chưa sync hay không.
4. Một request A đã có thể được gửi trước thời điểm logout.

### 29.6. Câu hỏi

1. Ở phần A bước 2, Worker A có được gửi `a-m-101` không? Vì sao?
2. `b-m-201` của B có phải đợi queue A hay không?
3. Sau phần A bước 3, head B:N01 là bao nhiêu và queue A thế nào?
4. Khi A trở lại ở bước 4, lệnh nào của A phải gửi trước? Vì sao không gửi DELETE trước?
5. Sau phần A bước 6, head A:N01 và B:N01 ra sao? Trạng thái server A:N01 thế nào?
6. Trong S2, Worker A có được dùng token B vì B đang foreground không?
7. Khi S2 đã ACK A nhưng UI vẫn B, có được hiển thị tiêu đề “Kotlin v2” của A trên màn B không?
8. Trong phần C sau response mất, có được xóa `a-m-101` khỏi outbox và gửi `a-m-102` ngay không?
9. Tại phần C bước 6, retry cần giữ ID và payload nào? Nếu server không hỗ trợ idempotency/đối soát thì sao?
10. Khi ACK cũ của A về sau switch B, ACK được commit vào account nào? Cần kiểm tra những trường gì?
11. Nếu màn editor A phát callback khi foreground đã B, cần so sánh thông tin nào để tránh sửa nhầm B:N01?
12. Ở phần D, có được xóa ngay toàn bộ outbox A mà không có chính sách retention và thông tin cho người dùng không?
13. Hủy WorkRequest A lúc logout có chứng minh request A đã gửi trước đó không tới server không?
14. Vì sao chỉ dùng `ExistingWorkPolicy.KEEP` không đảm bảo một mutation mới được đồng bộ?
15. Viết tối thiểu tám test DAO/Repository/Worker/UI cho các tình huống trên.
16. Khi A và B cùng có `noteId=N01`, khóa SQL tối thiểu để tìm đúng một mutation có sequence là gì?

### 29.7. Đáp án tham khảo

<details>
<summary>Xem kết quả và lời giải từng phần</summary>

**1.** Với S1, Worker A **không được bắt đầu request A mới** khi B active. Mutation `a-m-101` vẫn nằm PENDING trong Room, không chuyển thành B.

**2.** Không. B:N01 độc lập với A:N01; Worker B có credential B hợp lệ và có thể gửi `b-m-201`.

**3.** Sau ACK B, `Head(B,N01).lastAckedSequence=1`, allocated=1. Head A vẫn `acked=0`, allocated=2; A có hai mutation chưa ACK.

**4.** Phải gửi `a-m-101` UPDATE seq1 trước, rồi mới `a-m-102` DELETE seq2. Per-note FIFO yêu cầu seq sau chỉ mở khi seq trước ACK.

**5.** Sau A: `Head(A,N01).lastAckedSequence=2`, allocated=2; `Head(B,N01).lastAckedSequence=1`, allocated=1. Server A:N01 đã bị xóa (giả định DELETE ACK theo contract), server B:N01 giữ nội dung “Compose v2”.

**6.** Tuyệt đối không dùng token B cho mutation A. Với S2, chỉ token A có quyền theo contract được dùng để gửi A.

**7.** Không. Ack A có thể cập nhật Room A trong background, nhưng UI B chỉ được render dữ liệu/queue B. `StateFlow` cũ Content(A) phải bị guard theo activeAccountId B.

**8.** Không. Timeout không chứng minh server chưa commit; local chưa có ACK nên `a-m-101` phải được giữ để đối soát. `a-m-102` chưa eligible.

**9.** Dùng lại **`a-m-101` và payload “Kotlin v2”**, không sinh mutation ID hoặc payload mới. Nếu thiếu hợp đồng idempotency/đối soát thì giữ trạng thái `UNCERTAIN` và giải quyết riêng, không retry mù.

**10.** ACK hợp lệ của A được commit vào head/outbox **A:N01**, dù foreground là B. Cần kiểm tra accountId, noteId, mutationId, leaseId/state, sequence bằng `lastAcked+1`, cùng xác nhận nghiệp vụ server.

**11.** So sánh `originatingGeneration` của editor với `session.generation` hiện tại, xác thực account nguồn và điều phối local transaction với session switch. Không lấy active B rồi ghi lại nội dung form A vào B:N01.

**12.** Không. Logout token và xóa pending local là hai quyết định độc lập. Cần retention/privacy policy và giải thích hậu quả mất thay đổi chưa sync; nếu có quyền xóa, chỉ xóa đúng scope A.

**13.** Không. Cancel client có thể xảy ra sau khi server nhận và commit request. Cần idempotency/đối soát để biết kết quả.

**14.** Nếu enqueue WorkRequest mới đúng khi Worker cũ RUNNING và gần trả success, KEEP có thể bỏ work mới. Cần cơ chế wake-up/reconciliation bền vững hoặc giao thức scheduler chặt hơn.

**15.** Ví dụ: composite key A/B N01; enqueue A rồi switch B; Worker A bị pause S1; Worker B dùng token B; S2 Worker A dùng token A; stale editor generation bị từ chối; ACK A đến muộn không sửa B; timeout giữ mutation và retry same key; logout giữ pending; Room file-backed reopen; UI không lóe Content A khi B active; KEEP scheduling race.

**16.** Khóa định danh một mutation là **`(accountId,noteId,sequence)`**. Chỉ `noteId` hoặc chỉ `(noteId,sequence)` có thể trùng giữa A/B và dẫn tới đọc/sửa/xóa nhầm.

</details>

## 30. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Worker dùng `currentForegroundToken()` | Gửi mutation A bằng token B | Credential provider scoped theo account |
| Thay `mutation.accountId` lúc switch | Mutation đổi chủ sở hữu sai | Giữ accountId bất biến từ khi enqueue |
| Key Room chỉ có `noteId` | A/B N01 có thể ghi đè nhau | Composite key `(accountId,noteId)` |
| Outbox query thiếu `accountId` | Worker A lấy lệnh của B | Query, claim, ACK, delete đều scoped |
| Xóa outbox A ngay khi switch B | Mất thay đổi offline chưa ACK | Giữ queue theo policy |
| Coi cancel WorkManager là server rollback | Có thể retry sai hoặc mất ACK | UNCERTAIN/idempotency/reconciliation |
| Gửi DELETE seq 2 trước UPDATE seq 1 | Sai trạng thái cuối server | Per-note FIFO, ACK liên tục |
| Retry bằng mutationId mới | Server có thể xử lý lệnh lặp | Giữ ID và payload snapshot |
| ACK A được dùng cập nhật B:N01 | Rò/sai dữ liệu account B | Validate account, note, lease, sequence |
| Dùng token A ngay sau logout A | Gửi trái policy | Scope credential + request gate/revocation |
| UI B vẫn render Content(A) sau switch | Lộ ghi chú A | Guard `state.accountId == activeAccountId` |
| Editor A callback muộn và sửa B | Ghi nhầm note B:N01 | Session generation và form origin |
| Dùng `StateFlow.value` như khóa nguyên tử cho HTTP | Race chuyển session sau check | Điều phối begin-request/switch, token scoped |
| Gọi HTTP trong Room transaction hoặc session mutex | Giữ lock lâu, treo chuyển phiên | Transaction ngắn, request ngoài lock |
| Worker success = mọi mutation synced | Báo trạng thái sai | UI quan sát Room head/outbox |
| Token lưu trong WorkManager InputData | Rủi ro lộ bí mật và token stale | InputData chỉ route account, credential provider an toàn |
| Đặt chung cursor/WorkRequest key cho A/B | Trộn lịch và dữ liệu | Unique work và remote key scoped |
| Chỉ dùng KEEP và quên wake-up | Mutation có thể bị bỏ lại | Durable reconciliation/trigger |
| Test chỉ có một account | Không phát hiện lỗi cross-account | Fixture A:N01 và B:N01 khác nội dung |
| Test chỉ fake DAO | Không kiểm tra khóa SQL/transaction | Room in-memory + file-backed test |
| Dùng Room cache còn tồn tại như chứng cứ được phép xem | Có thể lộ dữ liệu đã bị thu hồi | Authorization và data retention policy |
| Logout A đồng nghĩa xóa server A | Dữ liệu server có thể vẫn còn | Tách logout, local purge và account deletion |

## 31. Checklist trước khi phát hành

- [ ] Đã quyết định rõ chính sách **S1 active-only** hoặc **S2 multi-account background**.
- [ ] Switch account, logout, revoke token và xóa local data có quy trình riêng.
- [ ] Owner của mutation được persist lúc enqueue và không thay đổi.
- [ ] Entity local và outbox có composite key đúng phạm vi.
- [ ] DAO SELECT/UPDATE/DELETE/ACK/cleanup đều scoped theo account.
- [ ] Note + sequence + mutation được ghi nguyên tử trong Room.
- [ ] WorkRequest không mang token/payload, chỉ route tối thiểu.
- [ ] Worker lấy credential đúng account, không dùng token foreground làm mặc định.
- [ ] Server xác minh tài khoản và authorization ở mỗi request.
- [ ] Với S1, không bắt đầu request A mới sau khi chính sách chuyển B có hiệu lực.
- [ ] Với S2, account A còn đủ quyền và credential riêng trước khi sync nền.
- [ ] Request đã IN_FLIGHT trước switch có đường ACK/UNCERTAIN rõ ràng.
- [ ] Cancellation không được hiểu là remote rollback.
- [ ] Mutation ID/payload giữ ổn định khi retry.
- [ ] Seq sau cùng note chỉ gửi sau ACK của seq trước.
- [ ] ACK kiểm tra account, noteId, mutationId, leaseId và thứ tự.
- [ ] ACK cũ không ghi đè bản sửa mới hoặc đánh dấu sạch sai.
- [ ] WorkManager có lịch khôi phục khi user trở về account.
- [ ] Có đường reconciliation cho queue bị deferred/blocked/uncertain.
- [ ] Có giải pháp cho race khi enqueue gần Worker success với KEEP.
- [ ] Logout không xóa pending local thiếu chính sách/UX rõ.
- [ ] Nếu xóa local A, không xóa B ngoài ý muốn.
- [ ] Cache dữ liệu nhạy cảm và credential được lưu theo threat model.
- [ ] ViewModel chuyển source theo session và UI guard account trước render.
- [ ] Deep link/Intent không được tự cấp quyền account.
- [ ] Editor callback cũ được chặn bằng generation/origin.
- [ ] Test Room composite key A/B N01 và transaction enqueue.
- [ ] Test S1 pause A khi B active; S2 gửi A bằng token A.
- [ ] Test Worker B không chạm outbox A.
- [ ] Test late ACK, timeout, cancel và idempotency.
- [ ] Test Room file-backed reopen khi process được tạo lại.
- [ ] Test Compose không hiển thị nội dung A trong frame chuyển sang B.
- [ ] Test 401/403/409/429 và quyền server.
- [ ] Trước phát hành qua Google Play, kiểm tra lifecycle, offline/online, Doze, app restart, thiết bị thật, font lớn và TalkBack.

## 32. Tài liệu tham khảo

- [Android Developers — App architecture](https://developer.android.com/topic/architecture): UI/data layers, repository và nguồn trạng thái.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): dữ liệu local, queue và đồng bộ.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): SQLite entities, DAO, Flow.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): transaction nhiều bảng và tính nhất quán.
- [Android Developers — Test Room database](https://developer.android.com/training/data-storage/room/testing-db): in-memory và persistent test.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work, constraints và scheduling.
- [Android Developers — Define WorkRequests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): InputData, unique work, retry.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker): suspend doWork và cancellation.
- [Android Developers — Hilt + WorkManager](https://developer.android.com/training/dependency-injection/hilt-jetpack): WorkerFactory và injection.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): xử lý lifecycle của UI state.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): quan sát state và rendering.
- [Kotlin Coroutines — Cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): structured concurrency và cancellation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status, retry semantics.

**Ghi nhớ:** Khi người dùng chuyển từ **A sang B**, lệnh đang chờ của A **vẫn thuộc A**. Với chính sách chỉ-active, giữ lệnh trong Room và đợi A trở lại; với chính sách đa tài khoản nền, chỉ gửi A bằng **credential A hợp lệ**. Không dùng token B, không tự xóa queue A, không coi hủy Worker là rollback server và không hiển thị nội dung A trên màn B. **Room outbox + sequence + ACK/idempotency + account-scoped credential + UI state guard** là các lớp cần phối hợp để đồng bộ đúng, an toàn và có thể phục hồi.
