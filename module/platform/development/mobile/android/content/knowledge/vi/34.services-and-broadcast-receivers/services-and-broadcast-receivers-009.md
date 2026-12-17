# Kiểm tra hàng đợi khi tác vụ nền dừng sau R1 rồi tiếp tục với R3

Một ứng dụng sổ tay Android lưu thay đổi vào **Room** và gửi lệnh đồng bộ qua **WorkManager** khi có kết nối. Tại 09:00, hàng đợi có ba lệnh: **R1** đang chờ gửi, **R2** đã bị chặn do xung đột cần người dùng xử lý, **R3** vẫn chờ và có thể gửi độc lập. Worker gửi R1, nhận xác nhận server và cập nhật Room thành công. Đúng lúc đó, điện thoại mất mạng và hệ thống dừng tác vụ nền. Khi có mạng trở lại, ứng dụng phải **đọc lại hàng đợi bền vững**, không giả định mọi lệnh đã xử lý xong và không khởi đầu lại từ một biến đếm trong RAM. Lệnh hợp lệ kế tiếp là **R3**; R2 vẫn cần xử lý riêng.

Tình huống này xuất hiện trong chương **Service và receiver** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin, Jetpack Compose, ViewModel/luồng dữ liệu, Room, WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Bài tập trung vào kiểm tra hàng đợi trước và sau khi một tác vụ nền bị dừng, phân biệt vai trò của **Service, BroadcastReceiver, WorkManager và Room**, rồi xây dựng khả năng phục hồi dựa vào trạng thái đã commit thay vì trạng thái của một coroutine đang chạy.

**Nguyên tắc xuyên suốt:** *Worker có thể bị dừng; lệnh chưa được xác nhận thì không được mất. Sau khi chạy lại, việc chọn lệnh tiếp theo phải dựa trên dữ liệu Room và quan hệ phụ thuộc thật, không dựa vào “đã chạy tới index mấy” trong bộ nhớ.*

## 1. Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Giải thích vì sao hệ điều hành có thể dừng một `CoroutineWorker` khi ràng buộc không còn thỏa, tiến trình bị kết thúc hoặc hệ thống quản lý tài nguyên.
2. Phân biệt **WorkManager**, **Service**, **Foreground Service** và **BroadcastReceiver**; chọn đúng cơ chế cho đồng bộ hàng đợi ghi chú có thể trì hoãn.
3. Thiết kế Room outbox với trạng thái `PENDING`, `NEEDS_USER_ACTION` và kết quả ACK; không lưu con trỏ tiến độ duy nhất trong RAM.
4. Dựng timeline **R1 đã ACK → Worker dừng → R3 tiếp tục**, trong khi **R2 bị chặn hợp lệ và không bị xóa**.
5. Xác định trường hợp khác **server đã lưu R1 nhưng client chưa commit ACK**: phải gửi lại **R1**, không được nhảy thẳng tới R3.
6. Hiểu vì sao retry HTTP cần **operation ID bất biến/idempotency** và vì sao ACK phải được commit trong Room transaction.
7. Viết scheduler có ràng buộc mạng, unique work theo account, Worker giới hạn lô và phân biệt `Result.success()` với “toàn bộ queue đã đồng bộ”.
8. Dùng receiver cho tín hiệu ngắn khi thật cần, không thực hiện upload/database scan kéo dài trong `onReceive()`.
9. Kiểm thử các điểm dừng bằng fake repository, coroutine cancellation, Room transaction, WorkManager test tools và mô phỏng response loss.
10. Đặt ra kế hoạch quét lại pending outbox sau crash/khởi động lại, xử lý lỗi tài khoản, conflict và các rủi ro bảo mật.

## 2. Dữ kiện cơ sở: R1, R2, R3 thuộc cùng một tài khoản

Các số liệu và thời điểm dưới đây là **dữ liệu giả lập cho bài**, không phải log của một ứng dụng thật.

| Thuộc tính | Giá trị |
| --- | --- |
| Tài khoản chủ sở hữu hàng đợi | `scope-A`, principal server `account-A` |
| Room outbox | Ba operation: `R1`, `R2`, `R3` |
| R1 | `SET_CONTENT(note-17)`, targetLocalRevision **7**, `PENDING` |
| R2 | `SET_CONTENT(note-18)`, targetLocalRevision **3**, `NEEDS_USER_ACTION` |
| Lý do R2 bị chặn | Một lần đồng bộ trước đó phát hiện xung đột revision cho `note-18` |
| R3 | `SET_CONTENT(note-19)`, targetLocalRevision **4**, `PENDING` |
| Quan hệ phụ thuộc | **R1, R2, R3 chỉnh các ghi chú khác nhau**, không có dependency bắt buộc giữa chúng |
| Thứ tự tạo | R1 trước R2, R2 trước R3 |
| Tại 09:01 | Server ACK R1, client đã commit ACK R1 trong Room |
| Tại 09:02 | Mạng mất; WorkManager dừng worker trước khi bắt đầu R3 |
| Tại 09:10 | Mạng trở lại, có một lượt Worker mới được lên lịch/thực thi |
| Kết quả cần có | Worker đọc Room, chọn **R3**, giữ **R2** bị chặn cho người dùng |

### Vì sao phải nói rõ R2?

Không thể khẳng định “sau R1 thì gửi R3” chỉ từ tên operation. Nếu **R2 vẫn PENDING và đủ điều kiện**, việc bỏ qua R2 có thể làm sai thứ tự hoặc gây mất dữ liệu. Trong tình huống cơ sở, R2 đã được đánh dấu **NEEDS_USER_ACTION** *trước* khi Worker gửi R1, và nó thuộc một ghi chú độc lập, nên hệ thống có thể tiếp tục các lệnh PENDING khác.

**Nếu R2 có phụ thuộc với R3 trên cùng ghi chú**, không được tự bỏ qua chỉ vì R2 bị conflict. Cần chính sách dừng chuỗi phụ thuộc, resolve/rebase rồi mới gửi R3. Chúng ta sẽ tách tình huống đó thành một **biến thể riêng**, không ghép vào ca cơ sở.

## 3. Timeline: dừng sau R1 nhưng tiếp tục được với R3

~~~text
08:55  Repository có R1(PENDING), R2(NEEDS_USER_ACTION),
       R3(PENDING). Mỗi lệnh có operationId/payload riêng,
       thuộc scope-A, Room đã commit.

09:00  WorkManager bắt đầu CommandsSyncWorker(scope-A).
       Worker SELECT eligible:
         state='PENDING' ORDER BY createdAt → R1.
       R2 không eligible; R3 còn PENDING.

09:01  Worker gửi R1, nhận receipt từ server.
       Room transaction:
         - xác nhận đúng R1 và local revision đã gửi;
         - xóa R1 khỏi outbox (hoặc ghi ACKED theo policy).
       Commit thành công.
       R1 KHÔNG còn là pending.

09:02  Mạng mất → điều kiện mạng không còn thỏa.
       Hệ thống yêu cầu dừng Work; coroutine bị hủy.
       Worker chưa bắt đầu upload R3.
       Outbox vẫn giữ R2(NEEDS_USER_ACTION), R3(PENDING).

09:10  Mạng trở lại; WorkManager/coordinator khởi chạy
       một lượt xử lý phù hợp với chính sách.
       Worker KHÔNG dùng con trỏ RAM "nextIndex".
       Nó đọc Room:
         nextEligible(scope-A) → R3.

09:11  Server nhận R3, trả receipt hợp lệ.
       Room ACK R3; R2 vẫn NEEDS_USER_ACTION.
       UI: R1 và R3 đã đồng bộ, R2 cần xử lý riêng.
~~~

**Điểm mấu chốt của timeline:** Có hai commit bền vững: lưu lệnh vào Room khi tạo và ACK R1 vào Room lúc 09:01. Nếu chưa commit ACK R1, lệnh đó vẫn phải được xem là chưa xác nhận.

~~~mermaid
sequenceDiagram
    participant U as Compose UI
    participant D as Room outbox
    participant W as WorkManager
    participant API as Server

    U->>D: Lưu các thay đổi, enqueue R1/R3
    Note over D: R2 đã NEEDS_USER_ACTION
    W->>D: SELECT PENDING(scope-A)
    D-->>W: R1
    W->>API: Gửi R1
    API-->>W: Receipt R1
    W->>D: Commit ACK R1
    Note over W: Network constraint mất, Worker stop/cancel
    Note over D: R2 BLOCKED, R3 PENDING
    W->>D: Lượt sau: SELECT PENDING(scope-A)
    D-->>W: R3
    W->>API: Gửi R3
    API-->>W: Receipt R3
    W->>D: Commit ACK R3
    D-->>U: Room Flow cập nhật trạng thái
~~~

**Kết luận ca cơ sở:** R1 đã xử lý xong, R2 chưa được giải quyết, R3 được phép gửi vì độc lập. `Result.success()` của một lượt WorkManager có thể xuất hiện sau khi hết hàng **PENDING** dù R2 vẫn **NEEDS_USER_ACTION**; không được suy ra tất cả ghi chú đều đồng bộ.

## 4. WorkManager, Service và BroadcastReceiver khác nhau như thế nào?

| Thành phần | Trách nhiệm phù hợp | Có nên giữ hàng đợi ghi chú trong RAM của nó? |
| --- | --- | --- |
| **Room/Repository** | Lưu note, outbox, ACK, conflict và cho UI quan sát | **Không**; dữ liệu thật nằm trong Room |
| **WorkManager** | Lập lịch công việc trì hoãn, ràng buộc mạng, retry và phục hồi theo hợp đồng của Android | Không; Worker mỗi lượt đọc Room |
| **CoroutineWorker** | Thực hiện một lượt xử lý với coroutine, tôn trọng cancellation | Không; chỉ giữ biến tạm |
| **Service** | Thành phần Android chạy thao tác khi ứng dụng không trực tiếp tương tác với UI, theo các quy tắc vòng đời/khởi chạy | Không; service vẫn có thể bị dừng/process chết |
| **Foreground Service** | Công việc đang diễn ra, có ý nghĩa trực tiếp với người dùng và cần thông báo/loại dịch vụ hợp lệ | Không nên dùng chỉ để né giới hạn nền |
| **BroadcastReceiver** | Nhận một tín hiệu/sự kiện ngắn rồi chuyển việc sang cơ chế thích hợp | Không; không upload nhiều tệp trong onReceive |
| **ViewModel/Compose** | Hiển thị Room Flow và nhận hành động người dùng | Không; không là nguồn bền vững của sync |

Trong ví dụ đồng bộ ghi chú, **WorkManager + Room** thường phù hợp vì mạng có thể mất, quá trình gửi có thể chờ, và lệnh phải sống qua việc màn hình đóng. Một `Service` thường **không cho bảo đảm công việc bền vững tự động** như WorkManager. Foreground Service cũng không tự biến một HTTP request thành at-most-once effect, và chịu các điều kiện khởi chạy, type, permission, thông báo và giới hạn theo phiên bản Android.

**Không cần viết `BootReceiver`, `ConnectivityReceiver` và `ForegroundService` chỉ để “làm cho WorkManager chạy chắc hơn”.** WorkManager được thiết kế để phối hợp scheduler hệ thống theo điều kiện; chỉ thêm receiver/service khi có yêu cầu cụ thể và nắm rõ ràng buộc nền của Android.

### Khi nào Service vẫn có thể hợp lý?

Ví dụ người dùng chủ động bắt đầu một hoạt động **liên tục, dễ nhận thấy** như phát âm thanh hoặc phiên ghi âm, cần bảo đảm UX đang tiến hành với một foreground service hợp lệ theo chính sách Android. Đó khác với đồng bộ ghi chú nhỏ có thể trì hoãn. Với đồng bộ lâu, có thể xem xét WorkManager long-running worker/foreground configuration theo ràng buộc phiên bản/loại công việc, nhưng **không phải giải pháp mặc định cho trường hợp R1 → R3**.

## 5. Vì sao Worker bị dừng và có thể còn việc?

Worker có thể bị dừng vì:

- **Constraints không còn thỏa**, chẳng hạn yêu cầu mạng `NetworkType.CONNECTED` nhưng kết nối biến mất.
- Hệ thống quản lý tài nguyên, thời gian thực thi hoặc các điều kiện scheduler thay đổi.
- Process ứng dụng bị kết thúc do tài nguyên; callback cleanup trong process **không được bảo đảm sẽ chạy** sau một process kill.
- WorkRequest bị hủy/thay thế bởi thao tác của ứng dụng hoặc người dùng.
- Ứng dụng chuyển tài khoản, logout hoặc thay policy sync; coordinator quyết định dừng theo phạm vi tài khoản.

**Điều không nên suy luận:** “`doWork()` đã bắt đầu thì chắc chắn sẽ chạy tới `return Result.success()`.” Thực tế coroutine có thể bị hủy. Khi WorkManager stop Worker, giá trị `Result` được trả sau khi worker đã bị đánh dấu dừng không nên được coi là cam kết scheduler chấp nhận kết quả; WorkManager xử lý trạng thái/lịch chạy lại theo hợp đồng của nó.

Phân biệt:

| Sự kiện | Server có thể đã lưu R1? | Room có thể còn R1? | Hướng xử lý |
| --- | --- | --- | --- |
| Stop trước khi gửi HTTP | Chưa qua request đó | Có | Lượt sau chọn R1 |
| HTTP gửi, response mất | **Có thể** | Có | Retry **cùng R1**, server idempotency |
| Server ACK đến, Room ACK chưa commit | Có | Có | Retry R1, nhận receipt cũ |
| **Room ACK R1 đã commit**, rồi Worker stop | **Có, đã xác nhận** | **Không còn pending R1** | Lượt sau chọn R3 trong ca cơ sở |
| Process chết giữa transaction ACK | Có thể | Commit trọn hoặc rollback | Đọc lại Room, không đoán |
| Worker bị cancel do logout A | Có thể đã có request đang bay | Có thể còn hàng A | Không gửi bằng B; reconcile A theo policy |

**Trong ca cơ sở, việc stop xảy ra *sau* commit ACK R1.** Đó là lý do có thể chuyển sang R3. Nếu đổi thứ tự hai mốc, đáp án cũng thay đổi.

## 6. State machine outbox: không dùng chỉ một Boolean

Một hàng đợi an toàn cần phân biệt lệnh còn đủ điều kiện gửi với lệnh cần người dùng xử lý:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Local Save + enqueue
    PENDING --> PENDING: Timeout / transient error / Worker stop
    PENDING --> ACKNOWLEDGED: Receipt hợp lệ + Room ACK commit
    PENDING --> NEEDS_USER_ACTION: Conflict / auth policy / permanent validation
    NEEDS_USER_ACTION --> PENDING: Resolve + command hợp lệ
    ACKNOWLEDGED --> [*]: Xóa khỏi outbox hoặc lưu receipt theo retention
~~~

| State | Có nên chọn để gửi tự động? | Có được xóa? | UI |
| --- | --- | --- | --- |
| `PENDING` | Có, nếu đủ constraint/dependency/account | Chỉ sau receipt/terminal policy hợp lệ | Chờ đồng bộ |
| `NEEDS_USER_ACTION` | **Không** retry mù | Không tự xóa để “làm sạch queue” | Cần giải quyết |
| `ACKNOWLEDGED` | Không | Có thể prune theo chính sách | Lệnh đã ACK |
| `IN_FLIGHT` (nếu dùng) | Có lease/timeout recovery riêng | Không xóa chỉ vì bắt đầu gửi | Đang thử gửi |
| `CANCELLED_BY_USER` (nếu policy hỗ trợ) | Không | Theo quyết định/retention rõ ràng | Người dùng hủy |

Trong bài dùng **PENDING** và **NEEDS_USER_ACTION** lưu ở Room, còn **ACKNOWLEDGED** là trạng thái logic được thực hiện bằng **xóa row trong transaction ACK**. Không persist `IN_FLIGHT` để tránh cấu hình lease dài và crash recovery chưa cần thiết; Worker có thể gửi trùng một lệnh, nên phía server vẫn phải idempotent.

Một lỗi phổ biến là đặt trạng thái `PROCESSING` khi bắt đầu gửi rồi không có cơ chế thu hồi lease sau crash. Khi process chết, hàng đợi có thể bị kẹt vĩnh viễn vì query chỉ lấy PENDING. Nếu cần `IN_FLIGHT`, phải có **lease hết hạn + requeue** kiểm thử được.

## 7. Trạng thái của R2 phải rõ ràng và không xóa ngầm

R2 thuộc `note-18`, đã có trạng thái `NEEDS_USER_ACTION` vì server xác định xung đột revision. Điều đó không chứng minh dữ liệu R2 “vô giá trị”. Nó chỉ nói **không được gửi mù lệnh cũ cho đến khi người dùng hoặc quy tắc merge giải quyết xong**.

Cho phép R3 tiếp tục trong ca cơ sở vì:

1. `R3` nằm trên `note-19`, không cùng note với R2.
2. Server API không có tiền điều kiện “mọi operation trước phải ACK”.
3. Repository có chính sách **per-note order**: chặn các lệnh phụ thuộc trên note-18, nhưng cho phép note-19 tiếp tục.
4. UI vẫn thể hiện R2 đang cần xử lý, không báo cả tài khoản “đã đồng bộ hết”.

Nếu hệ thống có một **total-order queue** mà mọi operation phải chạy chính xác theo thứ tự, chính sách “bỏ qua blocked để gửi R3” **không hợp lệ** cho đến khi thay đổi hợp đồng. Đừng sao chép query lọc PENDING mà bỏ qua quan hệ phụ thuộc thực tế.

### R1 và R3 không phải retry của cùng một hành động

- `R1`: thao tác sửa `note-17`, có operationId riêng; chỉ retry R1 khi ACK chưa chắc chắn.
- `R2`: thao tác sửa `note-18`, conflict cần xử lý.
- `R3`: thao tác sửa `note-19`, có operationId riêng, được gửi mới **sau khi Worker được khởi động lại**.

Khi R1 đã ACK, gửi R3 **không phải “gửi lại R1”**. Khi R1 chưa ACK, phải retry R1 (cùng ID/body), không đổi R1 thành R3 để né lỗi.

## 8. Room Entity: lệnh và ghi chú bền vững theo tài khoản

Thiết kế dùng **Room** với khóa kép theo scope vì nhiều tài khoản có thể cùng `noteId`/`operationId` trong bộ dữ liệu giả.

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountScopeKey", "noteId"]
)
data class NoteEntity(
    val accountScopeKey: String,
    val noteId: String,
    val content: String,
    val localRevision: Long,
    val syncedLocalRevision: Long,
    val serverRevision: Long?
)

@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountScopeKey", "operationId"],
    indices = [
        Index(value = ["accountScopeKey", "state", "createdAtMillis"]),
        Index(value = ["accountScopeKey", "noteId"])
    ]
)
data class OutboxCommandEntity(
    val accountScopeKey: String,
    val operationId: String,
    val noteId: String,
    val payloadJson: String,
    val targetLocalRevision: Long,
    val expectedServerRevision: Long?,
    val state: String, // PENDING, NEEDS_USER_ACTION
    val createdAtMillis: Long,
    val attemptCount: Int
)
~~~

**Quy tắc:**

- `payloadJson` là **snapshot bất biến** của lệnh. Retry phải giữ nguyên operationId, payload và version điều kiện đã gửi; không đọc content note mới nhất để sửa body R1.
- `targetLocalRevision` là revision local mà lệnh định xác nhận, không phải “revision mới nhất của toàn database”.
- `syncedLocalRevision` giúp UI biết bản ghi đã được server xác nhận đến revision local nào.
- `accountScopeKey` gắn công việc và dữ liệu với tài khoản đã tạo lệnh; không lấy tài khoản UI đang mở lúc Worker chạy.
- Đừng đưa token hoặc toàn bộ nội dung ghi chú vào WorkManager `Data`; snapshot command ở Room với chính sách bảo vệ dữ liệu tương ứng.
- `state` nên dùng enum/TypeConverter hoặc schema có validation ở production. Chuỗi trong bài chỉ giúp nhìn rõ SQL.

### DAO chọn lệnh đủ điều kiện

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NotebookDao {

    @Query(
        """
        SELECT * FROM note_outbox
        WHERE accountScopeKey = :scope
          AND state = 'PENDING'
        ORDER BY createdAtMillis ASC, operationId ASC
        LIMIT 1
        """
    )
    suspend fun nextEligible(scope: String): OutboxCommandEntity?

    @Query(
        """
        SELECT * FROM note_outbox
        WHERE accountScopeKey = :scope
          AND operationId = :operationId
        LIMIT 1
        """
    )
    suspend fun getCommand(
        scope: String,
        operationId: String
    ): OutboxCommandEntity?

    @Query(
        """
        UPDATE note_outbox
        SET attemptCount = attemptCount + 1
        WHERE accountScopeKey = :scope
          AND operationId = :operationId
          AND state = 'PENDING'
        """
    )
    suspend fun recordAttempt(
        scope: String,
        operationId: String
    ): Int

    @Query(
        """
        UPDATE note_outbox SET state = 'NEEDS_USER_ACTION'
        WHERE accountScopeKey = :scope AND operationId = :operationId
        """
    )
    suspend fun markNeedsAction(
        scope: String,
        operationId: String
    ): Int

    @Query(
        """
        SELECT * FROM notes
        WHERE accountScopeKey = :scope AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun getNote(
        scope: String,
        noteId: String
    ): NoteEntity?

    @Update
    suspend fun updateNote(note: NoteEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertCommand(command: OutboxCommandEntity)

    @Query(
        """
        UPDATE notes
        SET syncedLocalRevision = :localRevision,
            serverRevision = :serverRevision
        WHERE accountScopeKey = :scope
          AND noteId = :noteId
          AND localRevision = :localRevision
          AND syncedLocalRevision <= :localRevision
        """
    )
    suspend fun confirmIfCurrent(
        scope: String,
        noteId: String,
        localRevision: Long,
        serverRevision: Long
    ): Int

    @Query(
        """
        DELETE FROM note_outbox
        WHERE accountScopeKey = :scope AND operationId = :operationId
        """
    )
    suspend fun deleteCommand(
        scope: String,
        operationId: String
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM note_outbox
        WHERE accountScopeKey = :scope AND state = 'PENDING'
        """
    )
    fun observePendingCount(scope: String): Flow<Int>

    @Query(
        """
        SELECT COUNT(*) FROM note_outbox
        WHERE accountScopeKey = :scope
          AND state = 'NEEDS_USER_ACTION'
        """
    )
    fun observeBlockedCount(scope: String): Flow<Int>
}
~~~

**Quan trọng:** `nextEligible(scope)` chỉ lọc **state và account**; ví dụ dựa trên **giả định ba operation độc lập**. Ở app có dependency phức tạp, query hoặc use case phải thêm điều kiện không có predecessor chưa được giải quyết trên cùng ghi chú/nhóm giao dịch. Không mặc nhiên dùng nó để bảo toàn total ordering cho toàn tài khoản.

## 9. Một transaction xác nhận R1 trước khi Worker bị dừng

Để sau khi resume có thể chọn R3, phải bảo đảm ACK R1 **đã được commit** vào Room. Một phần dữ liệu phục hồi cần là nguyên tử: xóa R1 outbox và đánh dấu local revision tương ứng nếu còn là bản hiện tại.

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.withTransaction

@Database(
    entities = [
        NoteEntity::class,
        OutboxCommandEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notebookDao(): NotebookDao
}

data class ServerReceipt(
    val operationId: String,
    val noteId: String,
    val accountPrincipalId: String,
    val appliedServerRevision: Long
)

class ScopedAcknowledger(
    private val db: NotebookDatabase,
    private val dao: NotebookDao
) {
    suspend fun acknowledge(
        scopeKey: String,
        expectedPrincipal: String,
        sent: OutboxCommandEntity,
        receipt: ServerReceipt
    ) {
        require(sent.accountScopeKey == scopeKey)
        require(receipt.operationId == sent.operationId)
        require(receipt.noteId == sent.noteId)
        require(receipt.accountPrincipalId == expectedPrincipal)
        require(receipt.appliedServerRevision > 0L)

        db.withTransaction {
            val stored = dao.getCommand(
                scopeKey,
                sent.operationId
            ) ?: return@withTransaction

            check(stored.accountScopeKey == scopeKey)
            check(stored.payloadJson == sent.payloadJson)
            check(stored.targetLocalRevision ==
                sent.targetLocalRevision)

            // Chỉ ACK note nếu revision HIỆN TẠI còn là
            // bản của command đã gửi. Không ACK bản sửa mới.
            dao.confirmIfCurrent(
                scope = scopeKey,
                noteId = sent.noteId,
                localRevision = sent.targetLocalRevision,
                serverRevision = receipt.appliedServerRevision
            )

            // Xóa R1 khỏi pending cùng transaction với
            // những metadata ACK có thể cập nhật.
            dao.deleteCommand(scopeKey, sent.operationId)
        }
    }
}
~~~

**Các giới hạn của code minh họa:**

1. `NotebookDatabase` được tạo riêng cho schema bài học; không tự hạ schema app đang phát hành xuống `version = 1`. Cần migration bảo toàn notes/outbox.
2. Nếu user sửa tiếp một revision mới sau khi R1 đang gửi, `confirmIfCurrent` trả 0, không đánh dấu bản mới đồng bộ. Production còn cần metadata ACK R1 để rebase R4/R5 và giải quyết conflict.
3. Nếu hai worker cùng xử lý một operation, transaction ACK phải chịu được việc row đã được một worker khác xóa. Server vẫn cần **idempotency key + receipt bền vững** để không áp dụng cùng command hai lần.
4. `accountPrincipalId` trong receipt phải được backend xác thực theo token; client không tự tin một chuỗi “account-A” do endpoint bất kỳ trả về.
5. Chỉ xóa row sau khi có receipt đúng operation; HTTP timeout/IOException không đủ chứng minh thất bại, càng không phải lý do xóa pending.

**Quy tắc quyết định R3:** *Chỉ khi transaction trên commit ACK R1 thành công và `nextEligible(scope-A)` không còn R1*, Worker mới có thể chọn R3 (bỏ qua R2 đã blocked theo policy).

## 10. Lớp gửi lệnh và kết quả một lần thử

Worker không nên tự kết hợp Retrofit, kiểm phiên, SQL và UI. Tách logic thành **SyncEngine**, để kiểm thử tình huống “dừng sau R1” mà không cần cho Android thật kill process.

Một hợp đồng ví dụ:

~~~kotlin
sealed interface UploadResult {
    data class Accepted(val receipt: ServerReceipt) : UploadResult
    data object Retryable : UploadResult
    data object RevisionConflict : UploadResult
    data object NeedsAuth : UploadResult
    data object PermanentError : UploadResult
}

interface CommandTransport {
    suspend fun send(
        scopeKey: String,
        command: OutboxCommandEntity
    ): UploadResult
}

sealed interface SyncStep {
    data object NothingEligible : SyncStep
    data object AcknowledgedOne : SyncStep
    data object BlockedOne : SyncStep
    data object RetryLater : SyncStep
    data object NeedsAuthentication : SyncStep
}
~~~

`CommandTransport` của dự án thực cần:

- Lấy **access token đúng `scopeKey`** từ credential resolver; không lấy token của tài khoản UI đang chọn.
- Gửi `operationId` như **idempotency key** và giữ nguyên `payloadJson` qua retry.
- Dùng timeout hợp lý; phân loại `IOException`, HTTP 408/429/5xx là lỗi có thể thử lại theo hợp đồng server.
- Phân biệt HTTP 409 **revision conflict** với idempotency key sai payload qua error code rõ ràng; không coi mọi 409 giống nhau.
- Không xóa hoặc đánh dấu ACK outbox chỉ vì đã gửi bytes ra socket.
- Không nuốt `CancellationException`; cho coroutine hủy đúng và để lượt sau đọc lại Room.
- Trả receipt đúng account/operation/note từ một backend có authentication và authorization thực.

### SyncEngine xử lý một hàng mỗi lần

~~~kotlin
class SyncEngine(
    private val dao: NotebookDao,
    private val transport: CommandTransport,
    private val acknowledger: ScopedAcknowledger,
    private val principalForScope: suspend (String) -> String?,
    private val isSyncAllowed: suspend (String) -> Boolean
) {
    suspend fun processNext(scope: String): SyncStep {
        if (!isSyncAllowed(scope)) {
            return SyncStep.NeedsAuthentication
        }

        val principal = principalForScope(scope)
            ?: return SyncStep.NeedsAuthentication

        val command = dao.nextEligible(scope)
            ?: return SyncStep.NothingEligible

        check(command.accountScopeKey == scope)

        dao.recordAttempt(scope, command.operationId)

        return when (val upload = transport.send(scope, command)) {
            is UploadResult.Accepted -> {
                acknowledger.acknowledge(
                    scopeKey = scope,
                    expectedPrincipal = principal,
                    sent = command,
                    receipt = upload.receipt
                )
                SyncStep.AcknowledgedOne
            }

            UploadResult.Retryable ->
                SyncStep.RetryLater

            UploadResult.RevisionConflict,
            UploadResult.PermanentError -> {
                // Block đúng operation hiện tại; không xóa
                // outbox để né lỗi. R3 có thể được xử lý
                // nếu độc lập với operation vừa blocked.
                dao.markNeedsAction(scope, command.operationId)
                SyncStep.BlockedOne
            }

            UploadResult.NeedsAuth ->
                SyncStep.NeedsAuthentication
        }
    }
}
~~~

**Tại sao trả `BlockedOne` thay vì `RetryLater` cho conflict?** Một revision conflict không tự biến mất chỉ vì thử lại cùng payload; nếu cứ retry R2, Worker có thể kẹt ở R2 và R3 không được gửi. Theo giả định R3 độc lập, repository ghi R2 `NEEDS_USER_ACTION` và tiếp tục chọn PENDING khác ở lượt kế tiếp.

**Giới hạn chủ đích của ví dụ:** Nhánh `NeedsAuthentication` chỉ trả kết quả, **chưa persist NEEDS_AUTH** hay một trạng thái tài khoản chi tiết. Bản production phải ghi trạng thái account-scoped phù hợp và tạm dừng retry có kiểm soát, giữ pending operation. `principalForScope` và `isSyncAllowed` là abstraction; implementation phải dựa account registry/credential store có kiểm chứng, không dựa selected account từ Compose.

Lưu ý: `dao.recordAttempt`, `transport.send` và transaction ACK có thể ném lỗi ngoài mạng. **Không bắt tất cả Exception rồi xóa hàng**. Khi lỗi không chắc chắn, giữ command trong Room và xác minh idempotency khi gửi lại.

## 11. Lập lịch WorkManager có điều kiện mạng

Với sync có thể trì hoãn, WorkManager phù hợp hơn một `Service` tự chạy vô hạn. Scheduler chỉ cần một **scope key ổn định**; câu lệnh cụ thể được Worker truy vấn từ Room.

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

private const val INPUT_SCOPE_KEY = "scope_key"

class SyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync(scope: String) {
        require(scope.isNotBlank())

        val request =
            OneTimeWorkRequestBuilder<CommandsSyncWorker>()
                .setInputData(
                    workDataOf(INPUT_SCOPE_KEY to scope)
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
                    30,
                    TimeUnit.SECONDS
                )
                .build()

        workManager.enqueueUniqueWork(
            "sync-commands-$scope",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

Giải thích:

- `NetworkType.CONNECTED` là ràng buộc kết nối cơ bản, không bảo đảm Internet thực sự tới backend hoặc credential hợp lệ.
- `setBackoffCriteria` giúp tránh retry dồn dập sau lỗi có thể hồi phục. Giá trị 30 giây là **cấu hình minh họa**, không phải lịch chính xác hệ thống cam kết chạy tại giây thứ 30.
- `inputData` chỉ chứa **scope opaque**. Không truyền access token, toàn bộ payload ghi chú hay danh sách hàng nghìn lệnh qua WorkManager Data.
- `enqueueUniqueWork` theo từng scope hạn chế trùng lịch cho A/B; trong sản phẩm cần chính sách quản lý profile, không dùng email hoặc thông tin cá nhân trực tiếp trong work name.
- `ExistingWorkPolicy.KEEP` giữ work hiện có khi đang pending/running; **không chứng minh mọi lệnh mới đều sẽ được chạy**.
- WorkManager hoạt động theo điều kiện và chính sách scheduler của Android. Không hứa công việc bắt đầu chính xác lúc `09:10`; thời gian bài chỉ mô tả thứ tự sự kiện đã giả định.

### Bẫy KEEP khi Worker chuẩn bị kết thúc

~~~text
1. Worker A query nextEligible() → null.
2. Repository commit R4(A) và gọi requestSync(A).
3. Unique work A vẫn đang RUNNING.
4. KEEP không tạo một work thứ hai.
5. Worker cũ kết thúc → R4(A) vẫn PENDING.
~~~

Một hệ thống an toàn cần **đường quét lại outbox và scheduling bù**, ví dụ khi app khởi động, khi account có phiên hợp lệ, sau một đợt đồng bộ hoặc qua một coordinator có thuật toán tránh lost wake-up. Không đặt kỳ vọng `KEEP` tự làm giao dịch nguyên tử với Room.

Đây là **race enqueue/scheduler**, khác với **server ACK loss**; cần xử lý cả hai.

## 12. CoroutineWorker: vòng lặp giới hạn, stop và cancellation

Worker có thể xử lý một số lệnh trong một lượt, nhưng không giữ một danh sách lệnh trong RAM như “R1, R2, R3 từ lần đầu enqueue” rồi dùng index tiếp tục sau crash.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class CommandsSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: SyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val scope = inputData.getString(INPUT_SCOPE_KEY)
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        return try {
            repeat(20) {
                // Mỗi lượt gọi truy vấn nextEligible trong Room.
                // Sau crash, worker mới không cần biết index cũ.
                when (engine.processNext(scope)) {
                    SyncStep.AcknowledgedOne,
                    SyncStep.BlockedOne -> {
                        // Chuyển sang PENDING tiếp theo, nếu có.
                    }

                    SyncStep.NothingEligible ->
                        return Result.success()

                    SyncStep.RetryLater ->
                        return Result.retry()

                    SyncStep.NeedsAuthentication ->
                        return Result.success()
                }
            }

            // Đã xử lý 20 lệnh trong lượt này.
            // Bản thật nên có continuation/reconciliation.
            Result.retry()
        } catch (cancelled: CancellationException) {
            // WorkManager có thể dừng worker khi constraint mất.
            // Không nuốt cancellation, không báo success giả.
            throw cancelled
        } catch (_: IOException) {
            // I/O chưa có ACK; dữ liệu Room vẫn còn.
            Result.retry()
        }
    }
}
~~~

**Phần cần hiểu kỹ:**

1. `CommandsSyncWorker` có constructor thêm `SyncEngine`; cần **WorkerFactory/DI** phù hợp. WorkManager mặc định không tự truyền argument này.
2. `Result.success()` khi `NothingEligible` có nghĩa **không còn lệnh đủ điều kiện trong lượt hiện tại**, không phải **không còn lệnh bị chặn**. R2 `NEEDS_USER_ACTION` có thể vẫn tồn tại.
3. `Result.success()` khi `NeedsAuthentication` chỉ dừng một lượt retry vô ích; trạng thái cần đăng nhập lại phải được lưu ở Repository/account state và UI hiển thị. Không xóa pending vì Worker kết thúc success.
4. `Result.retry()` yêu cầu WorkManager lên lịch thử lại theo chính sách, **không buộc worker chạy ngay**. Nếu lô quá lớn, cần coordinator continuation phù hợp thay vì dùng retry backoff làm cơ chế throughput chính.
5. Nếu ràng buộc mạng mất và WorkManager đã **stop/cancel coroutine**, nó có thể bỏ qua một `Result` được trả quá muộn; đừng dùng `return Result.retry()` như cách duy nhất lưu checkpoint.
6. **Checkpoint là transaction ACK trong Room**, không phải dòng cuối cùng của `doWork()`.
7. Nếu Worker stop ngay sau transaction ACK R1, lần sau query Room sẽ không còn R1. Nếu stop trước commit ACK, R1 vẫn hiện trong query và phải retry R1.
8. Không dùng `CoroutineScope(Dispatchers.IO).launch { ... }` không được quản lý trong `doWork()` rồi return success. Coroutine đó có thể sống lệch vòng đời Worker; ACK có thể xảy ra sau khi scheduler coi việc đã hoàn tất.
9. Nếu có nhiều worker đồng thời theo những đường khác nhau, có thể cùng gửi R1. Cần điều phối claim/lease nếu muốn giảm duplicate attempts; backend **vẫn cần idempotency**.

### Có cần ghi tiến độ vào `WorkManager.setProgress` không?

`setProgress` phù hợp với **thông tin hiển thị tiến độ tạm** của một WorkRequest, không thay thế bảng outbox/ACK bền vững của nghiệp vụ. Nếu WorkInfo thấy 50% nhưng Room chưa có receipt, không được xóa hàng. Nếu worker bị chạy lại, phần trăm có thể được tính lại; trạng thái cuối cùng của từng operation nằm trong Room.

## 13. Không dùng Service tự chạy vô hạn để thay WorkManager

Một lỗi thường gặp là tạo service như sau:

~~~kotlin
// PHẢN VÍ DỤ: ý tưởng không bền vững.
class EndlessSyncService : Service() {
    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        Thread {
            while (true) {
                uploadNextUsingRamQueue()
            }
        }.start()
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
~~~

Mã trên **không phải implementation chạy được độc lập**; các hàm `uploadNextUsingRamQueue` và lifecycle cleanup chưa được định nghĩa. Nó minh họa thiết kế cần tránh:

- `START_STICKY` **không bảo đảm** app và thao tác đang chạy được phục hồi đúng từ transaction đã dở.
- Một vòng lặp vô hạn có thể làm tốn pin/network, vi phạm điều kiện chạy nền và khó bảo đảm cancellation.
- RAM queue mất khi process chết. Sau restart không biết R1 đã được ACK hay chưa.
- Service không tự có server-side idempotency; có thể gửi R1 hai lần sau mất ACK.
- Nếu tự tạo Thread, phải kiểm soát dừng, lỗi và tài nguyên; trong ví dụ này mọi thứ đều thiếu.
- Việc tự đẩy một Service lên foreground không bỏ qua các ràng buộc khởi chạy/loại công việc/thông báo trên Android hiện đại.

**Thay bằng:** Repository lưu outbox trong Room, WorkManager quyết định khi đủ điều kiện, Worker xử lý một lượng có giới hạn và kiểm lại Room mỗi lượt. Foreground Service chỉ khi **nghiệp vụ thực sự đòi hoạt động đang diễn ra và được người dùng nhận biết**, với toàn bộ cấu hình/giới hạn theo targetSdk tương ứng.

### Service có thể dùng để làm gì trong app ghi chú?

Nếu có một chức năng riêng **ghi âm liên tục cho ghi chú** do người dùng bắt đầu, một foreground service với loại và permission đúng có thể phù hợp theo phiên bản Android. Tuy nhiên đó là một bài toán khác: không được lấy nhu cầu ghi âm để biện minh mở foreground service cho upload vài lệnh nhỏ của outbox.

## 14. BroadcastReceiver: chỉ chuyển tín hiệu, không upload trong onReceive

Một receiver có thể nhận **một tín hiệu app-internal rõ ràng** rồi yêu cầu lập lịch sync. Không dùng receiver làm nơi xử lý toàn bộ R1/R2/R3.

Ví dụ receiver nhận một action **nội bộ của app**:

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.work.WorkManager

class SyncHintReceiver : BroadcastReceiver() {

    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (
            intent.action !=
            "com.example.studynotes.ACTION_REQUEST_SYNC"
        ) return

        // Không gọi Retrofit/DAO network dài trong onReceive.
        // Không đọc account đang hiển thị để suy owner của
        // một command cũ. Bên gửi action phải gắn scope
        // đã xác thực và được receiver kiểm ở tầng coordinator.
        val scope = intent.getStringExtra("scope_key")
            ?.takeIf { it.isNotBlank() }
            ?: return

        SyncScheduler(
            WorkManager.getInstance(context)
        ).requestSync(scope)
    }
}
~~~

Manifest khi receiver chỉ dùng nội bộ:

~~~xml
<receiver
    android:name=".sync.SyncHintReceiver"
    android:exported="false">
    <intent-filter>
        <action android:name="com.example.studynotes.ACTION_REQUEST_SYNC" />
    </intent-filter>
</receiver>
~~~

**Giới hạn bảo mật:** `android:exported="false"` hạn chế việc ứng dụng khác gọi receiver. Tuy vậy, receiver vẫn nên kiểm **scope có tồn tại và được phép lập lịch** trong coordinator; đoạn code chỉ kiểm chuỗi không rỗng để minh họa. Với ứng dụng có nhiều account, không chấp nhận extras tùy ý từ nguồn không đáng tin để schedule dữ liệu người khác. Truyền một scope cho scheduler không tự cấp credential: Worker vẫn phải kiểm registry/auth theo scope.

**Thực tế thường không cần receiver như trên.** Use case sau khi Room transaction Save thành công có thể gọi thẳng `SyncScheduler.requestSync(scope)`. Chỉ dùng `BroadcastReceiver` nếu có **một sự kiện hệ thống/app phù hợp** và lý do thực tế để tách cơ chế.

### Vì sao không upload trực tiếp trong receiver?

`BroadcastReceiver.onReceive` có vòng đời ngắn và hạn chế thời gian. Bắt đầu một coroutine `GlobalScope.launch` hay một Thread upload trong đó rồi trả về **không bảo đảm** công việc tiếp tục sau khi receiver hết vòng đời. `goAsync()` cho phép hoàn thành xử lý receiver bất đồng bộ trong một khoảng thời gian có hạn, **không biến receiver thành worker đồng bộ nhiều phút**.

Nếu nhận một sự kiện cần upload, receiver nên làm việc nhanh: xác minh action/input, lên lịch WorkManager, trả về. Hàng đợi/ACK phải ở Room.

## 15. Có nên nghe CONNECTIVITY_CHANGE hoặc BOOT_COMPLETED?

### Không tạo receiver mạng để “bắt đúng giây có Internet”

Không nên xây một manifest receiver `CONNECTIVITY_CHANGE` rồi dựa hoàn toàn vào nó để gửi hàng đợi khi Android báo có mạng:

- Các giới hạn broadcast ẩn và API mạng đã thay đổi qua phiên bản Android.
- Có kết nối không đồng nghĩa backend reachable; captive portal/VPN/timeout vẫn có thể tồn tại.
- Nếu receiver lỡ tín hiệu, lệnh R3 có thể bị kẹt.
- Upload trong `onReceive` không phù hợp.

**Giải pháp phù hợp hơn:** gắn `NetworkType.CONNECTED` cho WorkManager, xử lý lỗi mạng bằng retry/backoff, và có bước **reconciliation outbox** khi ứng dụng/phiên khởi động lại. Nếu có tính năng cần theo dõi mạng khi foreground, có thể dùng các API connectivity callbacks phù hợp, nhưng callback vẫn nên yêu cầu coordinator chứ không thay thế lưu lệnh bền vững.

### Không tự thêm BootReceiver chỉ vì muốn WorkManager phục hồi

WorkManager đã thiết kế để quản lý việc lên lịch lại công việc bền vững theo cơ chế hệ thống. Một `BOOT_COMPLETED` receiver tự viết để chạy tất cả HTTP requests không cần thiết và có thể chịu các hạn chế receiver/background start theo Android version.

Nếu ứng dụng có lý do **riêng** cần xử lý khi boot (không phải chỉ lặp lại WorkManager), hãy kiểm các quyền/sự kiện hỗ trợ và thực hiện xử lý ngắn. Với ca R1 → R3, quan trọng hơn là **Room outbox còn dữ liệu** và có scheduler/reconciliation khi môi trường cho phép. Không hứa mọi WorkRequest luôn chạy ngay sau boot, đặc biệt trong các trạng thái hạn chế hệ thống hoặc hành vi force-stop của người dùng.

## 16. Kiểm tra queue sau khi Work bị dừng

Câu hỏi cần trả lời sau crash/stop không phải “Worker cũ chạy được bao nhiêu bước?”, mà là:

1. **Có account scope nào được phép sync?** Không lấy current UI account thay cho owner lệnh cũ.
2. **Trong Room còn những hàng nào PENDING?**
3. **Hàng nào đang NEEDS_USER_ACTION?** Chúng có chặn phụ thuộc của lệnh khác không?
4. **Receipt nào đã được commit vào Room?** R1 đã bị xóa/ACK hay chưa?
5. **Có WorkRequest phù hợp đang ENQUEUED/RUNNING không?** Nếu chưa, cần scheduling bù.
6. **Có credential hợp lệ cho đúng scope không?** Nếu không, giữ pending và hiển thị NeedsAuth.
7. **Có lệnh đã gửi nhưng outcome chưa chắc chắn không?** Retry cùng operation ID/payload, backend dedup.
8. **Có sửa mới R4 sau khi Worker vừa kết thúc không?** Đảm bảo không lost wake-up do KEEP race.

Một snapshot cơ sở tại 09:02:

~~~text
scope-A:
  notes(note-17): syncedLocalRevision=7
  note_outbox:
    R1: KHÔNG CÒN (ACK đã commit)
    R2: NEEDS_USER_ACTION (note-18)
    R3: PENDING (note-19)

Worker cũ: stopped / không còn thực thi
UI chọn tài khoản A hay B: không quyết định nextEligible của scope-A
~~~

Đến 09:10, query `nextEligible("scope-A")` phải trả **R3**.

### WorkInfo khác với trạng thái nghiệp vụ

| WorkInfo | Room outbox | Được kết luận |
| --- | --- | --- |
| RUNNING | R3 PENDING | Worker đang thử xử lý, chưa ACK |
| ENQUEUED | R3 PENDING | Đã có yêu cầu chạy trong tương lai, chưa xong |
| STOPPED/ENQUEUED lại theo lịch | R3 PENDING | Tiếp tục phụ thuộc scheduler/constraints |
| SUCCEEDED | R2 NEEDS_USER_ACTION | Lượt work hoàn tất, **không có nghĩa toàn bộ note đã đồng bộ** |
| CANCELLED | R3 PENDING | Work bị hủy, **R3 không bị xóa**; cần chính sách schedule lại |
| FAILED | R3 PENDING | Lượt work thất bại, cần chẩn đoán/schedule theo policy |

Bảng trên dùng từ **STOPPED/ENQUEUED** để mô tả diễn biến quan sát scheduler; đừng giả định một enum `WorkInfo.State.STOPPED` có sẵn. Các trạng thái public tiêu biểu của `WorkInfo.State` gồm `ENQUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `BLOCKED` và `CANCELLED`; “stopped” là sự kiện/vòng đời Worker, không phải một state enum được app ghi vào outbox.

## 17. Reconcile/schedule bù mà không nhân bản R1

Sau Room commit của một lệnh mới, `SyncScheduler.requestSync(scope)` được gọi. Nhưng process có thể chết **giữa commit Room và enqueue WorkManager**. Vì vậy ứng dụng cần một nguồn để tìm lệnh bị bỏ quên: **Room**.

Mẫu kiến trúc:

~~~text
Event tạo pending command:
  Room transaction: note + outbox
  → SyncScheduler.requestSync(scope) best effort

Khi app/session phù hợp bắt đầu:
  Account registry → danh sách scope được phép sync
  → Room query scope nào có PENDING eligible
  → requestSync(scope) cho mỗi scope đó

Sau Worker hoàn thành / đến lượt duy trì:
  Coordinator rà lại pending theo policy
  → nếu không còn worker phù hợp thì schedule tiếp

Khi account đăng nhập lại:
  xử lý NEEDS_AUTH đúng account
  → resume eligible theo policy
  → requestSync(scope)
~~~

**Điều phối cần tránh vòng lặp CPU**: đừng poll Room mỗi vài mili giây; dùng tín hiệu từ transaction, Flow được thu thập có giới hạn, sự kiện phiên và các điểm recovery hợp lý. Nếu scheduler thực hiện quét từ app start, không nhất thiết một app hoàn toàn không được mở sẽ tự tạo work mới khi trước đó WorkRequest chưa từng được enqueue — đây là giới hạn cần tính vào SLO sản phẩm.

### Một DAO để tìm scope có pending

~~~kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface QueueRecoveryDao {
    @Query(
        """
        SELECT DISTINCT accountScopeKey
        FROM note_outbox
        WHERE state = 'PENDING'
        """
    )
    suspend fun scopesWithPending(): List<String>
}
~~~

Đây là danh sách **các scope có pending**, không phải danh sách mọi scope được phép sync. Coordinator phải giao với **account registry/credential policy**, không dùng token của tài khoản UI đang mở để gửi toàn bộ rows.

**Quan trọng:** nếu `R2` đang `NEEDS_USER_ACTION` thì query trên **không chọn R2**. Đó không phải mất R2: UI cần observe riêng blocked count và cung cấp giải quyết xung đột. Khi R2 được xử lý hợp lệ, repository sẽ có thao tác tiếp tục/tạo command mới đúng policy, không tự đổi payload dưới một operation ID đã gửi.

## 18. UI Compose: hàng đợi còn R2 dù Worker đã xử lý R3

Giao diện nên đọc **Room** qua Repository/`Flow` để phân biệt số lệnh **PENDING** và số lệnh **NEEDS_USER_ACTION**. `WorkInfo` có thể thông báo tiến độ scheduler nhưng không phải bằng chứng server đã ACK mọi operation.

~~~kotlin
data class QueueUiState(
    val accountScopeKey: String,
    val pendingCount: Int,
    val blockedCount: Int,
    val workerRunning: Boolean
) {
    val allOperationsSettled: Boolean
        get() = pendingCount == 0 && blockedCount == 0
}
~~~

Những lệnh đang **IN_FLIGHT** hoặc trạng thái khác trong production cũng phải được xét theo state machine thật; `allOperationsSettled` chỉ tổng hợp hai loại row của bài học.

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

class QueueStatusRepository(
    private val dao: NotebookDao
) {
    fun observeQueue(
        scope: String,
        observeWorkerRunning: Flow<Boolean>
    ): Flow<QueueUiState> = combine(
        dao.observePendingCount(scope),
        dao.observeBlockedCount(scope),
        observeWorkerRunning
    ) { pending, blocked, running ->
        QueueUiState(
            accountScopeKey = scope,
            pendingCount = pending,
            blockedCount = blocked,
            workerRunning = running
        )
    }
}
~~~

`observeWorkerRunning` là một abstraction do lớp theo dõi WorkInfo cung cấp nếu UI cần; nó **không** phải API được Room định nghĩa. Đường quan sát thực tế thường được ViewModel đưa vào `StateFlow` và Compose dùng `collectAsStateWithLifecycle`.

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun QueueStatusContent(state: QueueUiState) {
    val label = when {
        state.blockedCount > 0 ->
            "Có ${state.blockedCount} thay đổi cần xử lý"

        state.pendingCount > 0 && state.workerRunning ->
            "Đang thử gửi ${state.pendingCount} thay đổi"

        state.pendingCount > 0 ->
            "Còn ${state.pendingCount} thay đổi chờ đồng bộ"

        else ->
            "Không còn thay đổi đang chờ"
    }
    Text(label)
}
~~~

**Tại 09:02:** R1 đã ACK nên `pendingCount=1` (R3), `blockedCount=1` (R2). **Tại 09:11:** R3 đã ACK nên `pendingCount=0`, `blockedCount=1`. UI vẫn phải cho người dùng biết R2 cần giải quyết. Bởi ví dụ trên chỉ render **một dòng ưu tiên blocked**, sản phẩm thật nên hiển thị **cả số pending lẫn số blocked** để tránh che trạng thái R3.

**Không tự đặt mọi row NEEDS_USER_ACTION về PENDING khi người dùng nhấn “Thử lại”.** Nếu R2 bị revision conflict, cần giao diện xử lý xung đột/nội dung mới rồi mới tạo một command có hiệu lực theo contract. Nếu account A chưa xác thực, nút Retry không được dùng credential B.

## 19. Unit test: dừng sau ACK R1, lượt kế tiếp chọn R3

Test không cần thiết bị thật để chứng minh thuật toán chọn eligible. Một fake outbox trong RAM mô phỏng **các state đã commit vào Room**; nó không tự chứng minh SQLite sống qua process kill.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

private enum class TestState {
    PENDING,
    NEEDS_USER_ACTION
}

private data class TestRow(
    val id: String,
    val scope: String,
    val noteId: String,
    val order: Int,
    val state: TestState
)

private class FakeCommittedQueue {
    val rows = mutableListOf(
        TestRow("R1", "scope-A", "note-17", 1, TestState.PENDING),
        TestRow(
            "R2", "scope-A", "note-18", 2,
            TestState.NEEDS_USER_ACTION
        ),
        TestRow("R3", "scope-A", "note-19", 3, TestState.PENDING)
    )

    fun next(scope: String): TestRow? =
        rows.asSequence()
            .filter {
                it.scope == scope &&
                    it.state == TestState.PENDING
            }
            .minWithOrNull(
                compareBy<TestRow> { it.order }.thenBy { it.id }
            )

    fun acknowledge(scope: String, operationId: String) {
        val row = rows.single {
            it.scope == scope && it.id == operationId
        }
        check(row.state == TestState.PENDING)
        rows.remove(row)
    }
}

class SyncQueueResumeTest {

    @Test
    fun stoppedAfterR1AckThenResumesWithR3() {
        val db = FakeCommittedQueue()

        // Lượt Worker đầu: R1 được gửi và ACK commit.
        assertEquals("R1", db.next("scope-A")?.id)
        db.acknowledge("scope-A", "R1")

        // Mô phỏng worker dừng: không giữ cursor RAM.
        // Tạo lượt mới bằng cách query lại state đã lưu.
        val nextAfterStop = db.next("scope-A")
        assertEquals("R3", nextAfterStop?.id)
        db.acknowledge("scope-A", "R3")

        assertEquals(null, db.next("scope-A"))
        assertEquals(1, db.rows.size)
        assertEquals("R2", db.rows.single().id)
        assertEquals(
            TestState.NEEDS_USER_ACTION,
            db.rows.single().state
        )
    }

    @Test
    fun ifR1AckWasNotCommittedResumeMustRetryR1() {
        val db = FakeCommittedQueue()

        // Server có thể đã áp dụng R1, client vẫn PENDING.
        assertEquals("R1", db.next("scope-A")?.id)

        // Không gọi acknowledge: crash trước ACK Room.
        val nextAfterStop = db.next("scope-A")
        assertEquals("R1", nextAfterStop?.id)
        assertFalse(nextAfterStop?.id == "R3")
    }

    @Test
    fun acknowledgingR1AndR3DoesNotDeleteBlockedR2() {
        val db = FakeCommittedQueue()
        db.acknowledge("scope-A", "R1")
        db.acknowledge("scope-A", "R3")

        assertTrue(
            db.rows.any {
                it.id == "R2" &&
                    it.state == TestState.NEEDS_USER_ACTION
            }
        )
    }

    @Test
    fun accountScopeCannotBeReplacedBySelectedUiAccount() {
        val db = FakeCommittedQueue()
        db.rows.add(
            TestRow(
                "B1", "scope-B", "note-17", 0,
                TestState.PENDING
            )
        )
        assertEquals("R1", db.next("scope-A")?.id)
        assertEquals("B1", db.next("scope-B")?.id)
    }
}
~~~

**Hai nhánh có đáp án khác nhau:**

- **ACK R1 đã commit:** query sau stop **chọn R3**, R2 vẫn blocked.
- **ACK R1 chưa commit:** query sau stop **chọn R1**; không được “nhảy tới R3” vì có thể làm mất một operation chưa xác nhận.

Fake trên chỉ mô phỏng selection. Với ứng dụng thật, test Room trên đĩa phải chứng minh `withTransaction` commit/rollback và việc đóng/mở DB không làm mất trạng thái. Test backend cần chứng minh retry R1 idempotent.

### Test duplicate HTTP không phải duplicate business effect

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

private class FakeIdempotencyStore {
    private val keys = mutableSetOf<Pair<String, String>>()

    var businessApplyCount: Int = 0
        private set

    fun apply(scope: String, operationId: String) {
        if (keys.add(scope to operationId)) {
            businessApplyCount++
        }
    }
}

class ServerReplaySemanticsTest {

    @Test
    fun replayOfSameR1HasOnlyOneBusinessEffect() {
        val server = FakeIdempotencyStore()

        server.apply("scope-A", "R1")
        server.apply("scope-A", "R1")

        assertEquals(1, server.businessApplyCount)
    }
}
~~~

Fake RAM này **không thay thế** receipt bền vững + unique constraint/transaction thực trên backend, và mới so ID chứ chưa kiểm **payload bất biến**; production phải kiểm cả scope, operation ID, digest payload và side effects. Test được bổ sung để người học không hiểu “R1 được gửi hai HTTP requests” là lỗi cần giải bằng việc xóa lệnh trước ACK.

## 20. Integration test: dừng WorkManager, đóng/mở Room rồi chạy lại

Unit test ở trên chỉ chứng minh thuật toán. Để xác nhận bài toán Android thật, cần ba lớp kiểm thử: **Room transaction**, **WorkManager lifecycle/constraints** và **API idempotency**.

### A. Room trên đĩa thay vì chỉ in-memory

Thiết lập một database test trên đĩa với các row:

~~~text
notes:
  (scope-A, note-17): localRevision=7, syncedLocalRevision=6
  (scope-A, note-19): localRevision=4, syncedLocalRevision=3

note_outbox:
  R1: PENDING, note-17
  R2: NEEDS_USER_ACTION, note-18
  R3: PENDING, note-19
~~~

Quy trình kiểm thử:

1. Tạo database test có `NoteEntity` và `OutboxCommandEntity` đúng schema.
2. Fake API trả receipt R1 hợp lệ; gọi `ScopedAcknowledger.acknowledge`.
3. Assert trong transaction: R1 không còn, note-17 `syncedLocalRevision=7`, R2 blocked và R3 pending.
4. Đóng DB, bỏ các object Repository/Worker cũ.
5. Mở lại chính database file bằng Room.
6. Assert `nextEligible("scope-A") == R3`; không phụ thuộc biến `lastProcessedIndex`.
7. Fake API trả receipt R3, gọi ACK; assert pending count 0 và blocked count 1.
8. Kiểm một scope-B có ID note/op giống A không bị thay đổi.

**Nếu ACK Room thất bại trong bước 2:** Test phải kiểm R1 còn PENDING sau khi mở lại DB. Room transaction không được để trạng thái “đã xóa R1 nhưng `syncedLocalRevision` chưa ghi” hoặc ngược lại mà không có chính sách hồi phục.

### B. WorkManager test với điểm dừng điều khiển được

Dùng công cụ test của phiên bản AndroidX WorkManager đang dùng như `WorkManagerTestInitHelper`, test driver và WorkerFactory/DI giả. Kịch bản:

~~~text
Setup:
  WorkRequest input scope-A, NetworkType.CONNECTED.
  Room có R1(PENDING), R2(BLOCKED), R3(PENDING).

Test phase 1:
  Cho constraint mạng thỏa.
  Worker gửi R1 và commit ACK Room.
  Fake engine báo test checkpoint "R1 ACK đã commit".
  Giữ worker ở checkpoint trước lệnh kế.

Stop:
  Test driver/coordinator yêu cầu dừng/cancel worker.
  Đợi coroutine thỏa điều kiện cancellation.
  Không fake một process kill bằng Thread.sleep tùy ý.

Test phase 2:
  Recreate Worker/engine, đặt constraint hợp lệ.
  Đọc Room → R3.
  Gửi R3 và ACK.
  Assert R2 vẫn BLOCKED, không có upload R2.

Verify:
  Server mock nhận đúng R1 rồi R3.
  Queue không còn eligible; blockedCount vẫn = 1.
~~~

**Cảnh báo:** Việc `cancelUniqueWork` có thể đưa WorkRequest vào trạng thái `CANCELLED`, không tự lên lịch lại. Đối với mô phỏng mất mạng, kiểm behavior tương ứng khi WorkManager dừng vì constraint; đối với **cancel do người dùng**, test thêm yêu cầu **schedule lại theo policy**. Đừng trộn “bị stop tạm thời” với “work đã bị hủy vĩnh viễn” thành một sự kiện.

API cụ thể của `TestDriver`, `TestWorkerBuilder` và cách khởi tạo WorkManager test thay đổi theo dependency. Đây là **test plan**, không tự nhận là code chạy được khi chưa có phiên bản/WorkerFactory dự án. Không cần thử bằng cách kill tiến trình thật liên tục nếu có thể inject checkpoint và kiểm state quyết định; nhưng vẫn nên có smoke test process death/reboot trên thiết bị trước release.

### C. Server commit R1 nhưng mất response

Đây là **nhánh khác tình huống cơ sở**, cần có test riêng:

~~~text
1. Gửi R1 lần đầu, server commit note-17 + receipt.
2. Response bị mất, client nhận IOException.
3. Client CHƯA commit Room ACK R1.
4. Worker bị dừng.
5. Lượt mới query nextEligible → R1, KHÔNG phải R3.
6. Retry cùng operationId=R1, cùng payload.
7. Server tìm receipt R1, không áp dụng lần nữa.
8. Client nhận receipt và ACK R1 trong Room.
9. Lượt kế chọn R3; R2 vẫn blocked.
~~~

Test API nên assert **số HTTP attempts có thể là 2 cho R1** nhưng **business mutation R1 chỉ là 1**. Không tạo R4 để “thử lại” hành động R1; server phải có **idempotency scope + unique constraint + receipt trong cùng giao dịch**.

### D. Concurrent workers và hàng đợi có dependency

Hai worker cùng scope có thể gửi cùng một lệnh nếu coordinator bị lập lịch từ nhiều nguồn. WorkManager unique work chỉ giảm khả năng trùng lịch, không thay thế:

- claim/lease với expiration khi cần giảm duplicate attempts;
- server idempotency theo principal + operation ID;
- transaction ACK kiểm outbox row/revision;
- dependency guard nếu nhiều command sửa **cùng ghi chú**.

Nếu R3 phụ thuộc vào R2 đang conflict, hệ thống phải chặn R3 dù `state='PENDING'`. Tình huống đó cần một test đảo thứ tự: **R2 vẫn blocked → R3 không eligible**. Đây là một ca nghiệp vụ khác, không phải lỗi test của ca cơ sở.

### E. Receiver không phải bộ lập lịch duy nhất

Nếu sản phẩm triển khai `SyncHintReceiver`, test chỉ cần xác nhận receiver phân loại action hợp lệ, không tự upload HTTP và lên lịch đúng account. Không viết test phải dựa vào broadcast `CONNECTIVITY_CHANGE` hoặc `BOOT_COMPLETED` được gửi đúng thời điểm trên mọi Android version; WorkManager constraints và Room recovery mới là cơ chế chính.

## 21. Ma trận kiểm thử đầy đủ

| Mã | Tình huống | Bất biến cần kiểm |
| --- | --- | --- |
| T01 | Tạo R1/R3 local | Room note + outbox cùng transaction; không mất command |
| T02 | R2 conflict trước khi worker chạy | R2 là NEEDS_USER_ACTION và không bị retry mù |
| T03 | Query đầu của Worker lúc 09:00 | Chọn R1, không chọn R2 blocked |
| T04 | Server ACK R1 và Room ACK commit | R1 không còn pending, note-17 ACK đúng revision |
| T05 | Worker stop **sau** commit ACK R1 | Room còn R2 blocked và R3 pending |
| T06 | Có mạng trở lại và có lượt Worker mới | Query lại Room, chọn **R3** |
| T07 | Server ACK R3 | Outbox R3 được xóa, R2 vẫn blocked |
| T08 | WorkInfo SUCCEEDED sau R3 | Không báo toàn bộ ghi chú đã sync khi R2 còn blocked |
| T09 | Worker stop trước khi gửi R1 | R1 vẫn PENDING, lượt sau chọn R1 |
| T10 | Server commit R1, response bị mất | R1 vẫn pending local, retry **R1** |
| T11 | R1 HTTP gửi lại cùng key/payload | Server không apply nghiệp vụ lần hai |
| T12 | ACK Room R1 bị lỗi | Rollback, R1 vẫn có để retry |
| T13 | Process chết giữa ACK transaction | Không có trạng thái ACK nửa chừng |
| T14 | DB được đóng và mở lại | R3 còn PENDING, R2 NEEDS_USER_ACTION |
| T15 | Dùng `IN_FLIGHT` và process bị kill | Lease hết hạn có đường phục hồi |
| T16 | R2 vẫn PENDING thay vì blocked | FIFO chọn R2, không tự nhảy R3 |
| T17 | R3 phụ thuộc vào R2 cùng note | Không được gửi R3 trước khi giải quyết R2 |
| T18 | R3 thuộc note độc lập với R2 | Có thể gửi R3 dù R2 bị chặn |
| T19 | R2 được người dùng resolve | Có đường tạo/resume command hợp lệ riêng |
| T20 | Worker bị dừng do mất network constraint | Không nuốt cancellation, giữ pending |
| T21 | User `cancelUniqueWork` | Không giả định WorkManager tự retry work CANCELLED |
| T22 | `Result.retry()` sau HTTP 503 | Giữ operation và backoff |
| T23 | HTTP 401 của account A | Không dùng token B, giữ outbox theo policy |
| T24 | UI chọn B khi Worker A chạy | Owner WorkData vẫn A |
| T25 | R1/R3 note IDs trùng với B | DAO/ACK scope A không sửa B |
| T26 | `KEEP` race với R4 được enqueue | R4 còn Room và có scheduling bù |
| T27 | Room commit outbox rồi app kill trước enqueue work | Quét pending để schedule lại |
| T28 | Worker xử lý 20 items rồi return | Phần còn lại không bị bỏ quên |
| T29 | Receiver nhận action nội bộ | Lên lịch nhanh, không xử lý HTTP trong `onReceive` |
| T30 | Receiver nhận action sai | Không schedule công việc |
| T31 | Receiver nhận scope không hợp lệ | Coordinator từ chối, không thay owner |
| T32 | Boot sau khi có pending work | Rehydrate hợp lệ khi scheduler/OS cho phép, không hứa giờ chạy |
| T33 | Không có mạng nhưng Room có note | UI vẫn hiển thị dữ liệu local theo policy |
| T34 | WorkInfo RUNNING nhưng R3 chưa ACK | UI không báo synced |
| T35 | R3 ACK xong nhưng R2 blocked | UI hiển thị trạng thái cần giải quyết |
| T36 | Hai worker đồng thời gửi R1 | Server idempotency ngăn duplicate effect |
| T37 | Migration Room đang có R2 blocked/R3 pending | Không destructive reset outbox |
| T38 | WorkData chứa Bearer token/payload note | Test/review phát hiện vi phạm |
| T39 | UI font scale lớn/TalkBack | Phân biệt pending và lỗi cần xử lý |
| T40 | Test thiết bị thật bị process kill/network flap | Không mất thay đổi hoặc lẫn account |

### Phân lớp kiểm thử

**Domain/Unit:** mô hình trạng thái, nextEligible, retry cùng operation ID, blocked/dependency. **Room integration:** commit/rollback ACK, lưu lại qua database close/reopen, account-scoped DAO. **HTTP/backend:** response loss, duplicate request, receipt và conflict. **WorkManager:** constraints, retry, stop/cancel, WorkerFactory và continuation. **Receiver:** action routing ngắn, không làm mạng trong onReceive. **Compose:** quan sát Room Flow và không báo “tất cả đã sync” khi R2 còn blocked.

Chỉ khi có các kiểm thử trên mới đánh giá được đúng trường hợp **Worker dừng sau R1 rồi tiếp tục R3**; một test “Worker trả success” không đủ.

## 22. Bài thực hành: Worker bị dừng sau R1, lần sau xử lý R3

**Tình huống cơ sở**: ứng dụng Study Notes đang đồng bộ outbox của `scope-A`. Các dữ kiện sau chỉ áp dụng cho ca cơ sở; các biến thể cuối mục thay đổi đúng một giả định mỗi lần.

### Đề bài và dữ kiện đầu vào

| Dữ kiện | Giá trị |
| --- | --- |
| Chủ hàng đợi | `scope-A`, remote principal `account-A` |
| R1 | `note-17`, expected server revision **4**, local revision **7**, `PENDING` |
| R2 | `note-18`, expected server revision **2**, nhưng server đã lên revision **4** |
| R2 từ 08:55 | Đã lưu trạng thái `NEEDS_USER_ACTION` vì revision conflict |
| R3 | `note-19`, expected server revision **9**, local revision **4**, `PENDING` |
| Quan hệ | R1/R2/R3 sửa ba note **khác nhau**, không có dependency |
| Thứ tự tạo | R1 trước R2 trước R3 |
| Trạng thái local trước sync | note-17 syncedLocalRevision=6, note-19 syncedLocalRevision=3 |
| Worker | `CommandsSyncWorker` với WorkData `scope-A`, yêu cầu `NetworkType.CONNECTED` |
| 09:01 | Server áp dụng R1, trả receipt revision **5**, Room ACK **commit** |
| 09:02 | Mạng mất; WorkManager **dừng** Worker trước khi R3 được upload |
| 09:10 | Mạng trở lại, có một lượt Worker mới chạy và query Room |
| 09:11 | Server áp dụng R3, trả receipt revision **10**, Room ACK commit |
| Tài khoản B | Không có thao tác trong ca cơ sở |

Để dễ giải, giả định server idempotency có hiệu lực, mọi receipt được xác minh đúng account/note/operation, R3 chưa từng được gửi trước 09:10 và thao tác ACK Room tại 09:01/09:11 đều thành công. Không giả định WorkManager **bắt buộc** bắt đầu chính xác theo đồng hồ thực; thời điểm là dữ kiện kịch bản.

**Timeline:**

~~~text
08:55 Room:
      R1 = PENDING           (note-17)
      R2 = NEEDS_USER_ACTION (note-18, revision conflict)
      R3 = PENDING           (note-19)

09:00 WorkManager chạy Worker(scope-A).
      nextEligible(scope-A) → R1.

09:01 Server ACK R1, appliedServerRevision=5.
      Room transaction ACK R1 COMMIT.
      R1 không còn trong outbox.

09:02 Constraint mạng mất, Worker bị stop.
      R2 vẫn blocked; R3 vẫn pending.

09:10 Mạng khôi phục, lượt Worker mới.
      nextEligible(scope-A) → R3.

09:11 Server ACK R3, appliedServerRevision=10.
      Room transaction ACK R3 COMMIT.
      R2 vẫn NEEDS_USER_ACTION.
~~~

### Nhiệm vụ

1. **09:00:** Tại sao query `WHERE state='PENDING' ORDER BY createdAtMillis` trả R1 mà không trả R2? Quy tắc đó cần thêm gì nếu có dependency?
2. **09:01:** Vì sao phải commit ACK R1 trước khi xóa khỏi hàng đợi? Nêu điều kiện kiểm receipt và local revision.
3. **09:02:** Khi Worker bị stop, những lệnh nào vẫn còn trong Room? Có được xóa R3 vì WorkManager đã chạy một phần không?
4. **09:10:** Lệnh eligible tiếp theo là R1, R2 hay R3? Giải thích theo state chứ không theo bộ đếm RAM.
5. **09:11:** Tính số lệnh PENDING, NEEDS_USER_ACTION và số note đã ACK trong ba note của bài.
6. Vì sao UI **không được** nói “Toàn bộ ghi chú đã đồng bộ” dù lượt Work mới `Result.success()`?
7. Với `scope-A` của Worker, nếu UI đang mở scope-B, có được dùng credential B để gửi R3 không?
8. Viết một đoạn DAO Query chọn lệnh eligible và một transaction ACK cho đúng operation.
9. Vì sao không nên bắt `CancellationException` rồi `return Result.success()` sau khi Worker bị stop?
10. Trong cùng ca cơ sở, có cần đăng ký `CONNECTIVITY_CHANGE` receiver tự upload khi mạng trở lại không?
11. Nếu tạo `BootReceiver` rồi chạy network trong `onReceive()`, những rủi ro nào xuất hiện?
12. Viết hai unit tests: “ACK R1 rồi stop → R3” và “ACK R1 chưa commit → retry R1”.
13. Thiết kế cách phát hiện R4 vừa được Room commit nhưng `ExistingWorkPolicy.KEEP` bỏ qua request do work cũ còn RUNNING.
14. Phân biệt trạng thái `WorkInfo.State.BLOCKED` của dependency work với một outbox row `NEEDS_USER_ACTION`.
15. Nêu ít nhất ba thông tin nhạy cảm không đưa vào WorkManager Data/log.
16. Chọn trường hợp nào thật sự phù hợp với Foreground Service, thay vì mặc định dùng nó cho ba command sync nhỏ.

### Tự đối chiếu: đáp án ca cơ sở

| Thời điểm | R1 | R2 | R3 | Lệnh chọn tiếp |
| --- | --- | --- | --- | --- |
| 08:55 | PENDING | NEEDS_USER_ACTION | PENDING | R1 |
| 09:00 | Đang thử gửi | NEEDS_USER_ACTION | PENDING | Đang xử lý R1 |
| **09:01** | **ACK Room đã commit, không còn pending** | NEEDS_USER_ACTION | PENDING | Nếu có lượt tiếp, R3 |
| **09:02** | Đã ACK | NEEDS_USER_ACTION | **PENDING** | Worker bị stop |
| **09:10** | Đã ACK | NEEDS_USER_ACTION | PENDING | **R3** |
| **09:11** | Đã ACK | NEEDS_USER_ACTION | **ACK Room đã commit** | Không còn eligible |

Sau 09:11, **pending = 0, blocked = 1, hai lệnh R1 và R3 được xác nhận**. Note-17 có `syncedLocalRevision=7`, server revision 5; note-19 có `syncedLocalRevision=4`, server revision 10, theo dữ kiện ca cơ sở. Note-18 còn conflict, không được đánh dấu synced.

Các câu trả lời cần nêu:

- **Câu 1–2:** R2 đã blocked trước Work, nên không eligible. Worker gửi R1, chỉ ACK sau receipt tương ứng đúng scope/operation/note và Room transaction commit. Query đơn giản cần thêm dependency guard nếu nghiệp vụ có quan hệ.
- **Câu 3–5:** Stop không làm mất hàng đợi Room. Vì R1 đã ACK bền vững, lượt sau chọn R3; R2 vẫn chờ xử lý. Không xóa R3 chỉ vì WorkManager từng chạy.
- **Câu 6:** `Result.success()` chỉ nói một lượt Worker không còn việc eligible hoặc đã hoàn tất theo hợp đồng Worker. R2 vẫn cần người dùng xử lý.
- **Câu 7:** WorkInput `scope-A` là owner bất biến; credential phải là A. Token B không thay thế A.
- **Câu 8:** DAO lọc `accountScopeKey=:scope AND state='PENDING'`; transaction ACK kiểm receipt và revision rồi xóa đúng `(scope, operationId)`.
- **Câu 9:** Cancellation có thể là cơ chế hệ thống dừng Worker; nuốt nó làm scheduler nhận tín hiệu sai và không bảo đảm công việc tiếp theo.
- **Câu 10–11:** Không cần receiver mạng/boot riêng để upload. WorkManager constraints/scheduler và Room recovery giải quyết trường hợp thường gặp. Receiver có vòng đời ngắn, giới hạn và không nên thực hiện network dài.
- **Câu 12:** Test unit và kế hoạch instrumentation đã nêu ở mục 19–20; phải kiểm cả hai nhánh ACK commit/chưa commit.
- **Câu 13:** R4 còn trong Room; một coordinator quét pending/schedule bù ở những điểm khôi phục phù hợp. Không coi KEEP là giao dịch nguyên tử với Room.
- **Câu 14:** `WorkInfo.State.BLOCKED` là trạng thái **công việc bị chặn bởi prerequisite work** trong WorkManager; `NEEDS_USER_ACTION` là trạng thái **command nghiệp vụ** được ứng dụng tự lưu trong Room. Hai state ở hai hệ thống khác nhau.
- **Câu 15:** Không đưa access/refresh token, nội dung note, payload/outbox JSON đầy đủ, dữ liệu account nhạy cảm hoặc raw URL có secret vào WorkData/log.
- **Câu 16:** Chức năng có tác vụ **liên tục, nhận biết rõ bởi người dùng**, như ghi âm theo thao tác người dùng, có thể yêu cầu service foreground với cấu hình và chính sách phiên bản phù hợp. Đồng bộ vài ghi chú trì hoãn dùng WorkManager.

### Biến thể độc lập A — Server đã commit R1, phản hồi bị mất

**Thay duy nhất dữ kiện 09:01:** Server đã ghi R1 thành công, nhưng HTTP response/ACK bị mất. **Room chưa ACK** R1 trước khi Worker bị dừng.

~~~text
09:02  Room: R1 PENDING, R2 NEEDS_USER_ACTION, R3 PENDING.
09:10  Worker mới query → R1.
       Retry ĐÚNG R1 với cùng operationId/payload.
       Server replay receipt R1 revision 5, không apply lần hai.
       Client ACK Room R1 rồi mới chọn R3.
~~~

**Đáp án:** Không được nhảy thẳng tới R3. Có thể có hai attempts HTTP cho R1 nhưng chỉ **một business effect** nhờ server idempotency/receipt. Khi server nhận R1 với payload khác dưới cùng key, nó phải từ chối thay vì hiểu như lệnh mới.

### Biến thể độc lập B — R2 vẫn PENDING

**Thay một dữ kiện đầu bài:** Tại 08:55, R2 **chưa bị blocked**; nó vẫn `PENDING` và đủ điều kiện. Giữ thứ tự tạo R1 → R2 → R3.

**Đáp án:** Sau ACK R1, `nextEligible(scope-A)` trả **R2**, không phải R3. Không có quyền “bỏ qua R2 vì bài đang hỏi R3”. Nếu R2 sau đó gặp conflict, cập nhật trạng thái có nguyên nhân rõ rồi mới xét R3 theo policy.

### Biến thể độc lập C — R3 phụ thuộc R2

Giữ R2 `NEEDS_USER_ACTION`, nhưng **thay quan hệ phụ thuộc**: R3 là một thay đổi sau R2 **trên cùng note-18**, phải được gửi theo thứ tự có version dependency.

**Đáp án:** Không gửi R3 trong lúc R2 chưa giải quyết, dù R3 có `state='PENDING'`. `nextEligible` phải xét dependency, hoặc hệ thống phải đánh dấu R3 chờ predecessor. Cần giải quyết conflict/rebase theo giao thức server, không bỏ qua predecessor.

### Biến thể độc lập D — Người dùng hủy Work thay vì constraint mất

**Thay nguyên nhân dừng:** Tại 09:02 người dùng hoặc ứng dụng gọi `cancelUniqueWork` cho work A, không phải WorkManager dừng vì mất mạng.

**Đáp án:** Row R3 vẫn PENDING, R2 vẫn NEEDS_USER_ACTION, nhưng WorkRequest bị **CANCELLED** sẽ không tự được coi là đang chờ retry. Khi chính sách cho phép sync lại, coordinator phải **enqueue work mới**. Không được xóa R3 vì cancel work cũng không phải ACK server.

## 23. Checklist kiến trúc và lỗi thường gặp

| Câu hỏi review | Dấu hiệu đúng |
| --- | --- |
| Hàng đợi nằm ở đâu? | Room bền vững, không chỉ RAM của Service/Worker |
| R1 được đánh dấu hoàn tất khi nào? | Sau receipt hợp lệ và Room ACK transaction |
| Worker stop trước ACK thì sao? | R1 còn pending, retry R1 |
| Worker stop sau ACK thì sao? | Lượt sau đọc Room, không còn R1 |
| Vì sao đi từ R1 sang R3? | R2 blocked hợp lệ và R3 độc lập |
| R2 còn ở đâu? | Trong Room NEEDS_USER_ACTION, có UX xử lý |
| R3 có dependency R2 không? | Được kiểm tường minh, không suy từ tên lệnh |
| Có phân biệt WorkInfo với outbox? | Có; scheduler state khác business state |
| Xử lý cancellation đúng? | Không nuốt CancellationException |
| Retry có backoff/constraints? | Có và không giả định thời gian tuyệt đối |
| Service có chạy vô hạn không? | Không, WorkManager xử lý sync trì hoãn |
| Receiver có upload HTTP trực tiếp không? | Không, chỉ schedule tín hiệu ngắn khi cần |
| Có cần custom CONNECTIVITY_CHANGE receiver? | Không cho trường hợp thông thường |
| Có cần custom BOOT_COMPLETED receiver? | Không chỉ để lặp lại WorkManager |
| Owner account được gắn khi enqueue? | Có, Worker không đọc selected account |
| R1 retry được server dedup không? | Có idempotency key, receipt bền vững |
| Có cơ chế schedule bù nếu KEEP bỏ sót? | Có, reconcile Room outbox |
| Có tránh IN_FLIGHT kẹt sau crash? | Có lease recovery hoặc không persist IN_FLIGHT |
| UI báo đúng sau ACK R3? | Vẫn thể hiện R2 cần xử lý |
| Migration giữ outbox? | Có, không destructive reset lệnh chưa ACK |
| Test trên thiết bị thật? | Có network flap, process death, nhiều API |
| Có bảo vệ dữ liệu? | Không log token, body ghi chú, dữ liệu account khác |

### Các phản ví dụ cần nhận diện trong code review

- `var nextIndex = 2` trong RAM rồi resume ở R3 dù Room chưa ACK R1.
- `outbox.clear()` khi `doWork()` trả success hoặc khi WorkManager được cancel.
- `catch(CancellationException) { Result.success() }` khiến Worker báo sai kết quả.
- `START_STICKY` của Service bị xem là bảo đảm “đã gửi xong mọi lệnh”.
- `BroadcastReceiver.onReceive` thực hiện vòng upload HTTP nhiều phút.
- Query chỉ lọc `state='PENDING'` nhưng không xét dependency thực của R2/R3.
- Dùng `currentAccount` lúc Worker chạy thay cho account owner đã gắn lúc enqueue.
- Bỏ qua error receipt và xóa R1 chỉ vì request đã rời điện thoại.
- Gặp `IOException` rồi đổi operationId R1 thành một ID mới để retry.
- Xem `WorkInfo.State.SUCCEEDED` tương đương mọi note `syncedLocalRevision == localRevision`.

**Nguyên tắc khắc phục chung:** xác định dữ liệu nào đã commit trong Room, dữ liệu nào chưa có receipt server và lệnh nào thực sự đủ điều kiện — **không suy tiến độ từ vòng đời của một Worker/Service đang chạy**.

## 24. Tài liệu chính thức

- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): vai trò của công việc nền bền vững.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, input data và backoff.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, hủy và WorkInfo.
- [Android Developers — Threading in WorkManager / CoroutineWorker](https://developer.android.com/topic/libraries/architecture/workmanager/advanced/coroutineworker): coroutine và cancellation.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): kiểm thử Worker/constraints.
- [Android Developers — Services overview](https://developer.android.com/develop/background-work/services): vòng đời Service và use cases.
- [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs): hạn chế, type và cách sử dụng đúng.
- [Android Developers — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts): receiver và những hạn chế broadcast.
- [Android Developers — Background execution limits](https://developer.android.com/about/versions/oreo/background): các hạn chế cơ chế chạy nền.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): Entity, DAO, truy vấn Flow và database.
- [Android Developers — Room transactions](https://developer.android.com/reference/kotlin/androidx/room/package-summary): `withTransaction` và tính nguyên tử ACK.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn đọc local, xử lý mất mạng và outbox.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel và trạng thái màn.
- [Android Developers — Test your app](https://developer.android.com/training/testing): unit/instrumented/UI tests.

**Tổng kết:** Với **R1 đã được server xác nhận và Room đã commit ACK**, việc WorkManager bị dừng **không xóa R3**. Khi công việc có thể chạy trở lại, Worker đọc **Room outbox của đúng tài khoản**: R1 không còn pending, R2 vẫn `NEEDS_USER_ACTION` và **R3 được chọn** vì độc lập. Nếu ACK R1 chưa commit, lần sau phải **retry chính R1**, dựa vào idempotency server để tránh áp dụng hai lần. **Service và BroadcastReceiver không thay thế checkpoint bền vững**; WorkManager đảm nhiệm lập lịch/constraints/retry, Room lưu trạng thái nghiệp vụ, ViewModel/Compose hiển thị đúng hàng chờ. Cơ chế này giúp ứng dụng Android tiếp tục đồng bộ sau dừng tác vụ mà không làm mất lệnh, bỏ qua conflict hoặc trộn dữ liệu giữa các tài khoản.








