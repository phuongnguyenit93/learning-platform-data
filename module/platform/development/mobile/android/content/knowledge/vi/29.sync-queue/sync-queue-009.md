# Khôi phục hàng đợi sau khi tiến trình bị hủy giữa lần gửi

## Mục tiêu học tập

Trong chương **Hàng đợi đồng bộ** của chương trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài này giải quyết một sự cố thực tế của ứng dụng **offline-first**: **tiến trình Android bị hệ điều hành hủy đúng lúc một thay đổi đang được gửi lên server**. Khi ứng dụng chạy lại, hàng đợi phải tiếp tục xử lý mà không mất bản nháp, không đánh dấu nhầm đã đồng bộ và không tạo hai bản cập nhật vì gửi lại một yêu cầu đã thành công.

Sau bài học, bạn có thể:

1. Phân biệt **hủy Activity**, **process death**, **hủy CoroutineWorker**, **force-stop**, mất mạng và lỗi HTTP; biết điều nào WorkManager hỗ trợ nhưng không hứa chạy ngay tức thì.
2. Giải thích vì sao một HTTP request bị ngắt không chứng minh server chưa áp dụng thay đổi.
3. Thiết kế **transactional outbox** trong Room để thao tác lưu ghi chú và ghi mutation vào hàng đợi được commit **nguyên tử**.
4. Sử dụng **operationId/idempotency key** bất biến giữa các lần thử lại; phân biệt *at-least-once attempt*, *idempotent effect* và “exactly once”.
5. Mô hình hóa `PENDING`, `IN_FLIGHT`, `CONFLICT`, `PAUSED_AUTH` và `BLOCKED`; dùng **lease có thời hạn + claim token** để nhận lại việc gửi dở dang sau process death.
6. Đảm bảo mỗi ghi chú được gửi đúng **thứ tự mutation** và ràng buộc `If-Match`/ETag khi server kiểm tra cập nhật đồng thời.
7. Thiết lập WorkManager có điều kiện mạng, retry/backoff và cơ chế **re-arm** sau khi Room đã commit nhưng chưa kịp enqueue WorkRequest.
8. Xử lý ACK đến muộn khi người học đã chỉnh sửa tiếp, không xóa mutation mới hoặc ghi đè bản nháp mới hơn.
9. Hiển thị trạng thái đồng bộ từ Room qua ViewModel/Compose mà không coi `ENQUEUED`/`RUNNING` của WorkManager là server ACK.
10. Kiểm thử theo **các cửa sổ crash**, bao gồm server đã ghi nhưng client chưa biết, lease quá hạn, đổi tài khoản và khôi phục sau khi app được mở lại.

**Ngữ cảnh xuyên suốt:** ứng dụng **Sổ tay học tập** có một ghi chú số `42` trên thiết bị. Người học sửa nó khi mất mạng, Room lưu ngay để Compose tiếp tục hiển thị. WorkManager gửi cập nhật khi kết nối được khôi phục. Hệ điều hành có thể kết thúc tiến trình trong lúc request `PUT /v1/notes/42` đang bay, vì vậy phải có phương án khởi động lại **không mất dữ liệu**.

> **Phạm vi ví dụ:** các đoạn cập nhật HTTP bên dưới tập trung vào **ghi chú đã từng tồn tại trên server**, có `serverEtag` để gửi `If-Match`. Tạo ghi chú offline lần đầu và xóa ghi chú có thể dùng cùng outbox nhưng **cần hợp đồng CREATE/DELETE riêng**, ID ổn định, tombstone hoặc idempotency tương ứng. Không lấy ví dụ PUT để tự suy ra mọi thao tác mạng khác đều an toàn.

---

## 1. Chuyện gì xảy ra nếu tiến trình chết giữa lần gửi?

### 1.1. Dòng thời gian nguy hiểm

Giả sử server đang lưu ghi chú `42` với ETag `"note-42-r12"`:

~~~text
T0  Người dùng sửa body ghi chú 42.
T1  Room commit nội dung mới + outbox operation op-abc.
T2  WorkManager gọi Worker khi thiết bị có mạng.
T3  Worker claim op-abc, đánh dấu IN_FLIGHT.
T4  HTTP PUT op-abc, If-Match "note-42-r12" bắt đầu gửi.
T5  Server nhận request, có thể đã ghi revision 13.
T6  Tiến trình Android bị hủy, không còn callback response.
T7  App được mở lại/WorkManager có cơ hội chạy lại.
T8  Phải xác định op-abc còn chờ hay đã được server xử lý.
~~~

**Bài toán ở T8:** server có thể đã áp dụng `op-abc` hoặc chưa. Cả hai trường hợp đều hợp lệ nếu chỉ biết rằng process bị hủy ở T6.

Nếu app đơn giản ghi `pendingSync = false` ngay khi **bắt đầu** gửi, nó có thể làm mất thay đổi chưa tới server. Nếu app tạo **operation mới** mỗi khi Worker chạy lại, server có thể áp dụng lặp một thay đổi.

### 1.2. Các cửa sổ crash và điều chắc chắn biết

| Điểm bị hủy | Room đã có gì? | Server có thể đã ghi? | Hành động an toàn khi phục hồi |
|---|---|---|---|
| Trước transaction lưu note/outbox commit | Không có mutation đã commit; ghi chú vẫn bản trước | Chưa gửi từ mutation đó | Không tự tạo “đã lưu” giả |
| Sau Room commit, **trước enqueue WorkManager** | Mutation `PENDING` bền vững | Chưa gửi | Re-arm công việc từ Room khi app khởi động |
| Sau enqueue, trước Worker claim | Mutation `PENDING` | Chưa gửi | Worker có thể claim khi có lịch chạy |
| Sau claim, trước HTTP | Mutation `IN_FLIGHT` với lease | Chưa gửi | Thu hồi lease hết hạn; thử lại cùng operationId |
| HTTP đang gửi, trước khi rõ server đã nhận | Mutation `IN_FLIGHT` | **Chưa biết** | Thử lại cùng operationId với idempotency |
| Server đã commit, trước khi response tới | Mutation `IN_FLIGHT` | **Có** | Retry có idempotency hoặc reconcile; không tạo operation mới |
| Response đã nhận, trước transaction ACK Room | Mutation `IN_FLIGHT` | **Có** | Retry cùng operationId; lấy lại ACK an toàn |
| Transaction ACK Room đã commit, trước Worker báo `success` | Mutation đã được ACK/xóa khỏi outbox | **Có** | Lần chạy lại thấy không còn việc, không gửi lại |
| Người học sửa tiếp khi request cũ đang gửi | Mutation mới + local revision mới | Chưa rõ cho mutation mới | ACK cũ không clear pending của bản mới |

**Kết luận quan trọng:** *một tác vụ mạng không có response* khác *một tác vụ được chứng minh chưa xảy ra*. Kết nối bị ngắt hoặc process death có thể làm mất **phản hồi**, không nhất thiết làm mất **tác dụng trên server**.

### 1.3. “WorkManager sẽ chạy lại” chưa đủ

WorkManager lưu trạng thái công việc bền vững và có cơ chế lập lịch/khôi phục khi tiến trình bị chấm dứt thông thường. Tuy nhiên:

- Nó **không biết** server đã commit request của bạn.
- Nó **không giữ nguyên đối tượng Kotlin trong RAM** sau process death.
- Nó **không tự phục hồi mutation** nếu bạn chỉ giữ dữ liệu trong biến `MutableList`/`ViewModel`.
- Nó chạy theo scheduler, constraints và giới hạn hệ thống; **không bảo đảm thời điểm chạy chính xác**.
- **Force-stop** do người dùng/hệ thống quản lý ứng dụng là trường hợp riêng; không hứa WorkManager được chạy lại ngay khi ứng dụng vẫn bị force-stop. Cơ chế recovery có thể hoạt động khi ứng dụng được khởi chạy trở lại.
- WorkManager **không cung cấp exactly-once network effect**. App/server phải có giao thức idempotency và đối soát.

Do đó kiến trúc đúng cần **Room durable outbox + WorkManager wake-up + HTTP contract**, không chỉ một Worker chứa payload tạm trong RAM.

---

## 2. Bốn tầng trạng thái phải tách biệt

~~~mermaid
flowchart TD
    UI[Compose editor] --> Repo[Repository save transaction]
    Repo --> Notes[(Room notes)]
    Repo --> Outbox[(Room sync_outbox)]
    Outbox --> Scheduler[WorkManager scheduler]
    Scheduler --> Worker[CoroutineWorker]
    Worker --> Claim[Room claim + lease]
    Claim --> API[HTTP PUT idempotency + If-Match]
    API --> Server[(Server DB)]
    API --> Ack[ACK / conflict / retryable error]
    Ack --> RoomTx[Room transaction reconciliation]
    RoomTx --> Notes
    RoomTx --> Outbox
    Notes --> VM[ViewModel StateFlow/Flow]
    Outbox --> VM
    VM --> UI
~~~

### 2.1. Phân biệt trạng thái

| Tầng | Ví dụ | Chứng minh điều gì? | Không chứng minh |
|---|---|---|---|
| Room `notes` | Body mới, `localRevision=6` | Ghi chú đã được lưu trên thiết bị | Server đã chấp nhận body |
| Room `sync_outbox` | `PENDING` hoặc `IN_FLIGHT` | Có mutation đang chờ/đang được thử gửi | Request đã tới server |
| WorkManager `WorkInfo.State` | `ENQUEUED`/`RUNNING` | Scheduler có/đang chạy một WorkRequest | Một mutation cụ thể đã ACK |
| HTTP/server ACK | `200` + server ETag mới, cùng operation ID | Server đã xác nhận mutation theo contract | Local đã được cập nhật xong nếu Room ACK chưa commit |

**Nguồn sự thật cho việc chưa đồng bộ là Room**, không phải mỗi `WorkInfo`. Worker là bộ xử lý, có thể được tạo lại nhiều lần; mutation phải tồn tại độc lập với vòng đời Worker.

### 2.2. Các phiên bản khác nhau

- **`localRevision`:** tăng mỗi lần người dùng chỉnh sửa ghi chú cục bộ.
- **`serverEtag`:** strong ETag của bản server gần nhất đã được client xác nhận.
- **`operationId`:** ID duy nhất của **một mutation cụ thể**, giữ nguyên qua retry.
- **`sequenceId`:** thứ tự lưu mutation cục bộ để giữ thứ tự gửi mỗi note.
- **`leaseToken`:** ID của **một lần Worker claim**, thay đổi mỗi lần một worker nhận lại mutation đã hết lease.
- **WorkManager `WorkRequest.id`:** ID scheduler, **không đồng nhất** với operationId.

Đừng sử dụng `localRevision` như server version hoặc `leaseToken` như idempotency key. Chúng giải các bài toán khác nhau.

---

## 3. Trạng thái của một outbox operation

### 3.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Room commit edit + operation
    PENDING --> IN_FLIGHT: Worker claim + lease
    IN_FLIGHT --> ACKED: Server confirms + Room ACK transaction
    ACKED --> [*]: Có thể xóa row đã hoàn tất
    IN_FLIGHT --> PENDING: Mạng lỗi / 503 / 429, backoff
    IN_FLIGHT --> IN_FLIGHT: Lease hết hạn, worker mới claim
    IN_FLIGHT --> CONFLICT: HTTP 412, cần đối soát
    IN_FLIGHT --> PAUSED_AUTH: 401 / session không còn hợp lệ
    IN_FLIGHT --> BLOCKED: Payload lỗi không retry được
    CONFLICT --> PENDING: Người dùng hòa giải, tạo mutation hợp lệ mới
    PAUSED_AUTH --> PENDING: Xác thực lại và kiểm tra tài khoản
    BLOCKED --> PENDING: Sửa dữ liệu hoặc xử lý nghiệp vụ
~~~

Sơ đồ biểu diễn chuyển trạng thái khái niệm. Với `CONFLICT`/`BLOCKED`, app thường giữ operation và payload cũ để audit/hòa giải, rồi **tạo một operation mới** từ quyết định của người dùng, chứ không âm thầm thay nội dung của operationId đã gửi và tái sử dụng khóa idempotency.

### 3.2. Ý nghĩa các state

| State | Có thể gửi không? | Data được giữ ở đâu? | Hướng xử lý |
|---|---|---|---|
| `PENDING` | Khi tới `nextAttemptAtMillis` và không có op trước của cùng note chưa giải quyết | Room | Claim + gửi |
| `IN_FLIGHT` | Đã được Worker nhận; chỉ claim lại khi lease hết hạn | Room | Chờ ACK hoặc phục hồi lease |
| `CONFLICT` | **Không retry mù** | Room + snapshot hòa giải | GET server, ba-way merge hoặc người dùng chọn |
| `PAUSED_AUTH` | Không gửi bằng token hết hạn/sai account | Room | Đăng nhập lại hoặc làm mới credential hợp lệ |
| `BLOCKED` | Không retry lỗi validation cố định | Room | Sửa input/điều kiện, hiển thị lý do |
| `ACKED` | Không | Tùy policy, có thể xóa outbox row | Đã nhận ACK và đã commit Room |

### 3.3. Lease là gì?

Một worker claim mutation có thể lưu:

~~~text
operationId = op-abc
status = IN_FLIGHT
leaseToken = claim-001
leaseUntilMillis = 173... (thời điểm hết hạn)
~~~

Nếu process chết, không có code nào thực thi `finally` để đưa row về PENDING. Lease cho phép một worker ở lần chạy sau thấy `leaseUntilMillis <= now` và **nhận lại việc**.

- Lease phải có giới hạn thời gian.
- Lease đủ dài so với timeout mạng bình thường, hoặc có cơ chế gia hạn nếu tác vụ dài.
- Khi claim lại, **leaseToken đổi**, nhưng **operationId giữ nguyên**.
- Chỉ worker còn giữ leaseToken hiện tại được ghi ACK/lỗi lên row.
- Dùng thời gian lưu bền vững qua process death/reboot (ví dụ epoch millis) có chính sách xử lý đồng hồ thiết bị thay đổi. Không giả định đồng hồ máy luôn chính xác tuyệt đối.

Lease không ngăn một HTTP request **đã tới server** trước khi worker chết. Đó là lý do vẫn cần idempotency phía server.

---

## 4. Hợp đồng server bắt buộc để retry an toàn

### 4.1. Một mutation có ID bất biến

Đối với ghi chú đã tồn tại:

~~~http
PUT /v1/notes/42 HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 53e9e0c9-8ea3-4f3d-b5bd-2ce55bb7438c
If-Match: "note-42-r12"
Content-Type: application/json

{
  "title": "Ôn Kotlin",
  "body": "ViewModel, Room và WorkManager"
}
~~~

Quy ước:

- `Idempotency-Key` được tạo **một lần khi enqueue** operation.
- Khi retry **chính operation đó**, gửi lại **cùng ID, cùng payload, cùng điều kiện ETag**.
- Mutation mới của người dùng → operationId mới.
- Backend giới hạn phạm vi key theo user/account/endpoint; **cùng key nhưng payload khác** phải bị từ chối.
- Backend giữ hồ sơ operation đã xử lý đủ lâu theo hợp đồng; không mặc định tự có chỉ vì client gửi header.

**Lưu ý:** `Idempotency-Key` trong ví dụ là một lựa chọn hợp đồng API cụ thể. Đừng giả định mọi server, thư viện HTTP hay proxy tự triển khai deduplication chỉ nhờ tên header.

### 4.2. Server xử lý idempotency và ETag thế nào?

Một quy trình server phù hợp:

1. Xác thực và kiểm tra quyền ghi chú của người gọi.
2. Tra bảng idempotency theo **account + operationId** (và phương thức/resource theo hợp đồng).
3. Nếu cùng ID + **cùng payload đã commit**, trả lại ACK tương ứng **mà không tăng revision lần nữa**.
4. Nếu cùng ID nhưng payload khác, trả lỗi protocol/idempotency conflict.
5. Nếu chưa xử lý, kiểm tra `If-Match` bằng **strong comparison** với representation hiện hành.
6. Nếu ETag đã cũ: trả `412 Precondition Failed`, **không ghi đè**.
7. Nếu ETag đúng, ghi thay đổi và lưu kết quả idempotency trong transaction hoặc cơ chế nhất quán thích hợp.
8. Trả `200 OK` + representation/ETag mới (hoặc status khác đã được định nghĩa rõ).

**Điểm rất quan trọng:** nếu request đầu đã thành công và server revision tăng r12 → r13, retry cùng `If-Match: r12` không được vô cớ bị coi là một mutation mới. Khi có bảng idempotency, server phải nhận ra operation cũ và trả kết quả đã ghi nhận **theo quy tắc đã công bố**, sau khi kiểm tra quyền. Nếu backend thiếu idempotency, client phải GET/reconcile, không thể kết luận mọi `412` đều do thiết bị khác sửa.

### 4.3. Bảng mã HTTP và quyết định retry

| Kết quả | Hành động |
|---|---|
| `200`/`204` thành công theo contract | ACK đúng operationId, lưu server ETag mới trong Room transaction |
| Timeout, socket reset, `IOException` | **Không biết server đã ghi hay chưa**; retry **cùng operationId** |
| `429` | Backoff; tôn trọng `Retry-After` nếu backend có |
| `500`/`502`/`503`/`504` | Retry có giới hạn với idempotency |
| `401` | Tạm dừng, refresh credential hợp lệ/đăng nhập; không dùng token account khác |
| `403` | Không có quyền; block và hướng xử lý theo policy |
| `400`/`422` payload không hợp lệ | Không retry vô hạn; cần sửa input |
| `412` từ `If-Match` | Không ghi đè; kiểm tra idempotency/reconcile, nếu thật sự conflict thì dừng chờ giải quyết |
| `409` | Theo `error.code` của backend: conflict nghiệp vụ hoặc idempotency-key misuse |
| `404`/`410` | Bản ghi không còn/đã xóa theo contract; không giả thành success |
| Server trả 200 nhưng body/ETag không hợp lệ | **Không đánh dấu clean**; lỗi giao thức cần điều tra/đối soát |

Server và client phải cùng thống nhất **acknowledgment format**, phạm vi ETag, TTL của idempotency key và cách truy vấn trạng thái operation nếu có.

### 4.4. Nếu server không hỗ trợ Idempotency-Key?

Không thể hứa “gửi đúng một lần” chỉ với WorkManager/Room. Có thể thiết kế endpoint `GET /operations/{operationId}`, hoặc GET note hiện hành rồi đối chiếu revision/giá trị mutation khi kết quả không rõ. Tuy nhiên, **so sánh body giống nhau không luôn chứng minh thao tác đã thực sự được xử lý** (người khác có thể tạo cùng nội dung).

Đối với thao tác có tác dụng không idempotent như gửi thông báo, cộng điểm, chuyển tiền, tạo bản ghi trùng, cần một hợp đồng server mạnh hơn. Bài này giả định backend **có idempotency bền vững** cho cập nhật ghi chú; nếu chưa có, hãy ghi nhận giới hạn và cải thiện API trước khi khẳng định khôi phục tuyệt đối an toàn.

---

## 5. Entity Room lưu dữ liệu và hàng đợi bền vững

Ví dụ dùng Room 2.x với `withTransaction` và entity Kotlin. Cấu trúc được viết để học kiến trúc và cần ghép với dependency/database/DI/Retrofit thực của ứng dụng.

### 5.1. NoteEntity: dữ liệu người dùng giữ nguyên khi offline

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: Long,
    val title: String,
    val body: String,

    // Mỗi lần người học commit bản local tăng một lần.
    val localRevision: Long,

    // Strong ETag server gần nhất đã được ACK vào Room.
    val serverEtag: String,

    // LOCAL_PENDING, SYNCED, hoặc NEEDS_ATTENTION.
    val syncState: String
)
~~~

Đây là ví dụ cho note đã có server ID và ETag. Ghi chú tạo mới lúc offline có thể cần local ID/UUID và trạng thái `LOCAL_ONLY`, không yêu cầu ETag từ server trước khi tạo.

### 5.2. OutboxOperationEntity: snapshot của một mutation

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "sync_outbox",
    indices = [
        Index(value = ["operationId"], unique = true),
        Index(value = ["accountId", "status", "nextAttemptAtMillis"]),
        Index(value = ["accountId", "noteId", "sequenceId"])
    ]
)
data class OutboxOperationEntity(
    @PrimaryKey(autoGenerate = true)
    val sequenceId: Long = 0,

    // Ổn định qua mọi lần retry.
    val operationId: String,
    val accountId: String,
    val noteId: Long,

    // Snapshot payload bất biến của thao tác đã enqueue.
    val payloadTitle: String,
    val payloadBody: String,
    val localRevision: Long,

    // Chỉ được gán lần đầu operation được claim.
    // Retry cùng operation giữ nguyên điều kiện này.
    val sendEtag: String? = null,

    val status: String = "PENDING",
    val attemptCount: Int = 0,
    val nextAttemptAtMillis: Long = 0,

    // Nhận diện worker đang sở hữu mutation.
    val leaseToken: String? = null,
    val leaseUntilMillis: Long? = null,

    val createdAtMillis: Long,
    val lastErrorCode: String? = null
)
~~~

**Lý do dùng `sequenceId` tăng dần:** nếu hai lần sửa cùng rơi vào một mili giây, `createdAtMillis` không đủ để sắp thứ tự. `sequenceId` phân biệt thao tác trước/sau của **cùng ghi chú**.

**Lý do lưu payload snapshot thay vì chỉ note ID:** khi người học sửa tiếp trong lúc Worker gửi, operation A phải tiếp tục gửi nội dung của A, không bị tự biến thành payload B. Nếu thiết kế **coalescing** các thay đổi chưa gửi, phải thực hiện có transaction và chỉ hợp nhất những operation **chưa được gửi lần nào**, không thay payload của operationId đã có thể tồn tại trên server.

### 5.3. Database và DAO

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxOperationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
~~~

`version=1` là **schema tối giản mới tinh của ví dụ**, không phải version thật của ứng dụng Sổ tay đã phát hành. Nếu thêm outbox vào app có Room cũ, phải tăng schema version và cung cấp migration bảo toàn notes/bản nháp/pending; **không dùng `fallbackToDestructiveMigration()`** để làm mất dữ liệu khi thiếu migration.

### 5.4. NoteDao

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        noteId: Long
    ): NoteEntity?

    @Update
    suspend fun update(note: NoteEntity): Int

    @Query(
        """
        UPDATE notes
        SET serverEtag = :newEtag,
            syncState = CASE
                WHEN localRevision = :sentLocalRevision
                    THEN 'SYNCED'
                ELSE 'LOCAL_PENDING'
            END
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND serverEtag = :expectedEtag
        """
    )
    suspend fun recordServerAck(
        accountId: String,
        noteId: Long,
        expectedEtag: String,
        newEtag: String,
        sentLocalRevision: Long
    ): Int
}
~~~

**Ý nghĩa của `recordServerAck`:**

- Cập nhật base ETag từ server **chỉ nếu** note vẫn cùng lineage `expectedEtag`.
- Nếu `localRevision` hiện tại **bằng** bản đã gửi, có thể đánh dấu `SYNCED`.
- Nếu người học đã sửa thêm (revision mới hơn), chỉ cập nhật `serverEtag` nền; giữ nguyên title/body hiện tại và `LOCAL_PENDING`.
- Số hàng được cập nhật phải là **1** mới coi ACK reconciliation thành công; 0 hàng đòi hỏi điều tra state/lineage, không âm thầm xóa outbox row.

Trường `syncState` của note phản ánh trạng thái tổng quan trong ví dụ. Với nhiều loại mutation, conflict, local-only create và transaction phức tạp, UI có thể suy ra trạng thái từ `sync_outbox` bằng query tổng hợp thay vì cố nhét mọi chi tiết vào một cột.

---

## 6. Lưu nội dung và enqueue mutation trong một transaction

### 6.1. Cách làm sai

~~~kotlin
// SAI: hai lời gọi độc lập, process có thể chết ở giữa.
noteDao.update(newNote)
outboxDao.insert(op)
~~~

Nếu process chết sau `update` nhưng trước `insert`, bản nháp mới đã hiện trên UI nhưng **không có mutation** để WorkManager biết cần gửi. Ngược lại, nếu enqueue trước rồi update note lỗi, worker có thể gửi payload không cùng trạng thái local.

### 6.2. Cách làm đúng với Room.withTransaction

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

class NotebookEditorRepository(
    private val db: NotebookDatabase,
    private val scheduler: OutboxScheduler,
    private val clock: () -> Long
) {
    suspend fun saveEdit(
        accountId: String,
        noteId: Long,
        title: String,
        body: String
    ): String {
        val operationId = UUID.randomUUID().toString()

        db.withTransaction {
            val note = requireNotNull(
                db.noteDao().find(accountId, noteId)
            ) { "Existing note not found" }

            val revision = note.localRevision + 1

            check(
                db.noteDao().update(
                    note.copy(
                        title = title,
                        body = body,
                        localRevision = revision,
                        syncState = "LOCAL_PENDING"
                    )
                ) == 1
            )

            db.outboxDao().insert(
                OutboxOperationEntity(
                    operationId = operationId,
                    accountId = accountId,
                    noteId = noteId,
                    payloadTitle = title,
                    payloadBody = body,
                    localRevision = revision,
                    createdAtMillis = clock(),
                    nextAttemptAtMillis = clock()
                )
            )
        }

        // Sau commit: enqueue WorkManager.
        // Nếu process chết ngay lúc này, Room vẫn có outbox row.
        try {
            scheduler.enqueueAccountSync(accountId)
        } catch (error: RuntimeException) {
            // Local save đã commit, không báo sai rằng ghi chú mất.
            // Production: ghi telemetry an toàn; re-arm lúc startup.
        }

        return operationId
    }
}
~~~

**Đảm bảo đạt được:** Room commit **cả ghi chú lẫn operation**, hoặc rollback cả hai khi transaction lỗi. API của scheduler ở đây là abstraction: `OutboxScheduler.enqueueAccountSync` được triển khai ở phần sau.

### 6.3. Cửa sổ crash giữa commit và WorkManager enqueue

Vẫn có một khoảng nhỏ:

~~~text
Room transaction COMMIT (ghi chú + outbox PENDING)
     ↓
process bị hủy
     ↓
chưa kịp enqueue WorkRequest
~~~

Không thể giải quyết chỉ bằng cách “đặt scheduler ngay sau commit”, vì đây là **hai hệ thống lưu trữ/giao dịch khác nhau**. Cách bảo vệ:

- Outbox row `PENDING` tồn tại bền vững trong Room.
- App **re-arm** WorkManager khi khởi động/đăng nhập trở lại bằng cách kiểm tra còn outbox cần gửi.
- Có thể có tín hiệu quan sát Room (lúc app đang hoạt động) và cơ chế scheduled recovery phù hợp.
- Có thể enqueue một unique WorkRequest **mỗi lần commit** để giảm khoảng trống nhưng vẫn không hứa zero-gap.
- Kiểm thử kill process đúng điểm sau commit trước scheduler.

**Room là nguồn sự thật.** Nếu WorkManager bị hủy/canceled, hoạt động tiếp theo của app có thể dựa vào outbox còn pending để lập lịch lại.

**Lỗi scheduler không đồng nghĩa lỗi lưu ghi chú.** Trong ví dụ `saveEdit`, nếu `enqueueAccountSync` ném lỗi sau khi transaction đã commit, phương thức vẫn giữ kết quả lưu local; thao tác lập lịch được thử lại qua cơ chế re-arm. Nhánh `catch` được rút gọn để minh họa: bản production phải ghi nhận lỗi an toàn (không log body/token) và có theo dõi tình trạng hàng đợi, không chỉ im lặng vô thời hạn.

### 6.4. Nếu app tắt ngay sau lưu?

Vẫn phải hiển thị **“Đã lưu trên thiết bị, chờ đồng bộ”**, không hiển thị “Đã đồng bộ”. Khi app chạy lại có cơ hội xử lý, scheduled worker hoặc startup reconciliation sẽ nhận lại mutation đã commit.

---

## 7. Claim operation an toàn với lease và thứ tự mỗi ghi chú

### 7.1. Vì sao không gửi đồng thời hai mutation của cùng note?

Giả sử người học sửa note 42 hai lần:

~~~text
Operation A: localRevision=5, body="Ôn ViewModel"
Operation B: localRevision=6, body="Ôn ViewModel và Room"
~~~

Cả A và B được enqueue khi server còn `ETag r12`. Nếu gửi **đồng thời**, B có thể được chấp nhận trước A, rồi A nhận 412 hoặc ghi đè không đúng khi API thiếu kiểm tra. Mỗi note cần **thứ tự mutation** hoặc một thuật toán coalescing được chứng minh an toàn.

Bài này dùng **mỗi note chỉ có một operation unresolved được gửi tại một thời điểm**. Những note khác (ID 43, 44) vẫn có thể đồng bộ độc lập.

### 7.2. OutboxDao: chọn ứng viên có thể claim

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface OutboxDao {

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(op: OutboxOperationEntity)

    @Query(
        """
        SELECT candidate.*
        FROM sync_outbox AS candidate
        WHERE candidate.accountId = :accountId
          AND (
                (
                    candidate.status = 'PENDING'
                    AND candidate.nextAttemptAtMillis <= :nowMillis
                )
                OR (
                    candidate.status = 'IN_FLIGHT'
                    AND candidate.leaseUntilMillis IS NOT NULL
                    AND candidate.leaseUntilMillis <= :nowMillis
                )
          )
          AND NOT EXISTS (
                SELECT 1
                FROM sync_outbox AS earlier
                WHERE earlier.accountId = candidate.accountId
                  AND earlier.noteId = candidate.noteId
                  AND earlier.sequenceId < candidate.sequenceId
                  AND earlier.status IN (
                      'PENDING', 'IN_FLIGHT',
                      'CONFLICT', 'PAUSED_AUTH', 'BLOCKED'
                  )
          )
        ORDER BY candidate.sequenceId ASC
        LIMIT 1
        """
    )
    suspend fun findClaimable(
        accountId: String,
        nowMillis: Long
    ): OutboxOperationEntity?

    @Query(
        """
        UPDATE sync_outbox
        SET status = 'IN_FLIGHT',
            leaseToken = :token,
            leaseUntilMillis = :leaseUntil,
            sendEtag = COALESCE(sendEtag, :confirmedServerEtag),
            attemptCount = attemptCount + 1
        WHERE operationId = :operationId
          AND (
                (status = 'PENDING' AND nextAttemptAtMillis <= :nowMillis)
                OR
                (status = 'IN_FLIGHT' AND leaseUntilMillis <= :nowMillis)
          )
        """
    )
    suspend fun tryClaim(
        operationId: String,
        token: String,
        leaseUntil: Long,
        confirmedServerEtag: String,
        nowMillis: Long
    ): Int

    @Query(
        """
        SELECT * FROM sync_outbox
        WHERE operationId = :operationId
        LIMIT 1
        """
    )
    suspend fun findById(
        operationId: String
    ): OutboxOperationEntity?

    @Query(
        """
        DELETE FROM sync_outbox
        WHERE operationId = :operationId
          AND status = 'IN_FLIGHT'
          AND leaseToken = :token
        """
    )
    suspend fun deleteClaimed(
        operationId: String,
        token: String
    ): Int
}
~~~

**Đọc kỹ `NOT EXISTS`:** một operation B của note 42 **không được** lên mạng khi operation A cũ hơn còn `PENDING`, `IN_FLIGHT`, `CONFLICT`, `PAUSED_AUTH` hoặc `BLOCKED`. Nếu A đang lỗi cần người dùng hòa giải, B không tự vượt qua để ghi đè server.

Các operation của note khác vẫn có thể được chọn. `sequenceId` là thứ tự Room lưu, không phụ thuộc hai lần chỉnh sửa có cùng timestamp.

### 7.3. Atomic claim transaction

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

data class ClaimedMutation(
    val operation: OutboxOperationEntity,
    val token: String
)

class OutboxClaims(
    private val db: NotebookDatabase,
    private val clock: () -> Long
) {
    suspend fun claimNext(
        accountId: String
    ): ClaimedMutation? = db.withTransaction {
        val now = clock()
        val dao = db.outboxDao()

        val candidate = dao.findClaimable(accountId, now)
            ?: return@withTransaction null

        val note = requireNotNull(
            db.noteDao().find(
                candidate.accountId,
                candidate.noteId
            )
        ) { "Note for outbox operation not found" }

        // Khi operation chưa từng được gửi, lấy ETag server
        // đã xác nhận SAU ACK của operation trước.
        val etagToBind = candidate.sendEtag
            ?: note.serverEtag

        val token = UUID.randomUUID().toString()
        val leaseUntil = now + 120_000L

        val claimed = dao.tryClaim(
            operationId = candidate.operationId,
            token = token,
            leaseUntil = leaseUntil,
            confirmedServerEtag = etagToBind,
            nowMillis = now
        )

        if (claimed != 1) {
            return@withTransaction null
        }

        val current = requireNotNull(
            dao.findById(candidate.operationId)
        )

        ClaimedMutation(
            operation = current,
            token = token
        )
    }
}
~~~

**Hai bất biến quan trọng:**

1. `sendEtag` được gán khi claim **lần đầu** bằng server ETag lúc đó. Nếu A đã ACK r12→r13 trước khi B được phép gửi, B lần đầu sẽ lấy **r13**, không dùng bản r12 cũ khi người dùng đang chỉnh sửa.
2. Khi operation đã gửi một phần và lease hết hạn, `sendEtag` **không đổi**. Retry operation A dùng chính ETag/điều kiện của A trước đó, kèm cùng idempotency key, để backend nhận ra cùng request.

Ví dụ chọn lease 120 giây. Đây là **giá trị minh họa**, phải cân đối với timeout HTTP, thời gian server xử lý, jitter/backoff và giới hạn Worker. Nếu request có thể kéo dài hơn lease, cần gia hạn hoặc giới hạn timeout để tránh hai worker cùng gửi. Dù hạn chế được race ở client, idempotency vẫn phải là lớp bảo vệ server.

### 7.4. Vì sao check claim token khi ACK?

Giả sử worker W1 claim `op-abc` với token `t1`. W1 bị chậm, lease hết hạn; W2 claim lại cùng op với token `t2`. Nếu W1 cuối cùng nhận được response và dùng lệnh `DELETE WHERE operationId='op-abc'`, nó có thể xóa mutation W2 đang xử lý dù W1 không còn sở hữu lease.

Do đó hoàn tất operation **phải đối chiếu cả `operationId` và `leaseToken` hiện hành**, và cập nhật note/outbox trong transaction. Claim token không được gửi lên server như idempotency key.

---

## 8. Ghi ACK trong Room mà không xóa bản nháp mới

### 8.1. Vấn đề ACK cũ

~~~text
T0  serverEtag=r12; note localRevision=4
T1  Edit A -> localRevision=5; outbox op-A
T2  W1 gửi op-A với If-Match r12
T3  Người học edit B -> localRevision=6; outbox op-B
T4  Server ACK op-A, ETag mới r13
T5  Room reconcile ACK op-A
~~~

Nếu T5 đặt `syncState='SYNCED'` theo note ID mà **không kiểm tra localRevision**, app sẽ báo sai: B vẫn chưa lên server.

**Kết quả đúng:** note hiện tại giữ nội dung B, `localRevision=6`, base `serverEtag=r13` và `syncState='LOCAL_PENDING'`. Operation B sau đó gửi với `If-Match: r13` và payload B bất biến.

### 8.2. Hàm ACK theo operationId + leaseToken + lineage

~~~kotlin
import androidx.room.withTransaction

class OutboxReconciler(
    private val db: NotebookDatabase
) {
    suspend fun applyServerAck(
        claimed: ClaimedMutation,
        returnedEtag: String
    ): Boolean = db.withTransaction {
        val op = claimed.operation
        val live = db.outboxDao().findById(op.operationId)
            ?: return@withTransaction false

        if (
            live.status != "IN_FLIGHT" ||
            live.leaseToken != claimed.token
        ) {
            // Worker cũ đã mất lease, không còn quyền ACK.
            return@withTransaction false
        }

        val sentEtag = requireNotNull(live.sendEtag)

        val updated = db.noteDao().recordServerAck(
            accountId = live.accountId,
            noteId = live.noteId,
            expectedEtag = sentEtag,
            newEtag = returnedEtag,
            sentLocalRevision = live.localRevision
        )

        check(updated == 1) {
            "ACK lineage mismatch; do not erase outbox"
        }

        check(
            db.outboxDao().deleteClaimed(
                live.operationId,
                claimed.token
            ) == 1
        )

        true
    }
}
~~~

**Điều gì bảo đảm?**

- Đọc operation hiện hành, không tin một object `ClaimedMutation` giữ trong RAM đã lâu.
- Chỉ ACK nếu lease token vẫn đúng.
- Chỉ cập nhật note khi `serverEtag` hiện tại khớp `sendEtag` đã gửi. Nếu state bị một luồng khác đổi, transaction không âm thầm ghi lùi version.
- Chỉ xóa outbox row sau khi cập nhật note thành công; Room transaction bảo đảm cả hai cùng commit hoặc rollback.
- Nếu `localRevision` của note đã tăng, query DAO giữ `LOCAL_PENDING`.
- Bản note title/body **không được** thay bằng bản payload của operation A khi người dùng đã chỉnh sửa B.

Ví dụ giả định response server có **strong ETag** hợp lệ và operation ID đã được backend xác nhận. App thực còn cần parse/validate body, quyền và tình huống server chuẩn hóa nội dung. Không coi `HTTP 200` với body thiếu/ETag không hợp lệ là ACK chắc chắn.

### 8.3. Process chết trong transaction ACK

Room/SQLite transaction là đơn vị nguyên tử: nếu tiến trình bị hủy **trước commit**, lần sau vẫn thấy mutation chưa ACK và thử lại; nếu đã commit, mutation không còn và note đã lưu serverEtag mới. Không nên có trạng thái “xóa outbox rồi mới cập nhật note ở transaction riêng”.

**Hệ quả:** Worker có thể báo `Result.success()` muộn hoặc chết trước khi báo, nhưng kết quả đồng bộ được xác định bởi Room, không bởi callback UI hay biến cờ trong RAM.

---

## 9. Nếu HTTP lỗi: đưa operation trở lại trạng thái phù hợp

### 9.1. Retry kỹ thuật phải giữ nguyên snapshot

Một request bị timeout không được tạo operation ID mới. Nếu lỗi kỹ thuật có thể thử lại, Worker release lease của operation:

~~~kotlin
@Query(
    """
    UPDATE sync_outbox
    SET status = 'PENDING',
        leaseToken = NULL,
        leaseUntilMillis = NULL,
        nextAttemptAtMillis = :retryAtMillis,
        lastErrorCode = :reason
    WHERE operationId = :operationId
      AND status = 'IN_FLIGHT'
      AND leaseToken = :token
    """
)
suspend fun releaseForRetry(
    operationId: String,
    token: String,
    retryAtMillis: Long,
    reason: String
): Int
~~~

Đoạn DAO method đặt trong `OutboxDao` đã khai báo. Câu `WHERE ... leaseToken=:token` ngăn W1 đã hết lease ghi đè trạng thái mà W2 đang sở hữu.

### 9.2. Không phải lỗi nào cũng retry

~~~text
IOException / 503 / 429
    → PENDING, backoff, giữ operationId/payload/sendEtag

412 (thật sự ETag conflict)
    → CONFLICT, giữ snapshot, tải remote để hòa giải
    → Không retry mù cùng stale version

401 / hết phiên đăng nhập
    → PAUSED_AUTH, giữ payload
    → Đăng nhập đúng account mới cho phép gửi

403 / 422 cố định
    → BLOCKED (hoặc chính sách lỗi tương ứng)
    → Báo UI, không retry vô hạn
~~~

Khi đánh dấu `CONFLICT`/`PAUSED_AUTH`/`BLOCKED`, cập nhật **chỉ hàng của đúng operationId và claim token**. Hàng mới hơn cùng note vẫn được giữ, nhưng `NOT EXISTS earlier unresolved` của claim query sẽ chặn chúng cho tới khi thao tác cũ được hòa giải.

### 9.3. Phân biệt lỗi server với kết quả không rõ

- `IOException` **không có HTTP response**: trạng thái server có thể chưa biết.
- `503` có response nhưng không nhất thiết chứng minh server đã làm gì trước khi gửi lỗi; vẫn áp dụng idempotency.
- `412` có nghĩa precondition không đạt theo quy tắc server **trừ các trường hợp replay idempotent đã được backend xác định**; cần kiểm tra contract.
- `200` đúng schema/ETag là ACK, nhưng nếu process chết trước Room commit thì app vẫn phải khôi phục được.

---

## 10. WorkManager: đánh thức và chạy lại bộ xử lý outbox

### 10.1. WorkManager không phải nơi giữ payload duy nhất

Không nên chỉ làm:

~~~kotlin
// SAI nếu WorkRequest là nơi duy nhất chứa dữ liệu nghiệp vụ.
// Process có thể chết trước khi công việc được enqueue.
val payload = UpdateNoteRequest(title, body)
workManager.enqueue(/* payload tạm trong Data */)
~~~

`Data` của WorkManager thích hợp với input **nhỏ**, như account ID hoặc ID operation cần quét, không nên nhồi toàn bộ nội dung ghi chú dài, attachment hoặc token nhạy cảm. Nội dung và thứ tự mutation thuộc Room `sync_outbox`.

### 10.2. Cấu hình scheduling

Ví dụ tạo một WorkRequest cho mỗi lần có thay đổi đã commit, dùng unique work theo account để không có hai chuỗi hoạt động tùy tiện:

~~~kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

private const val KEY_ACCOUNT_ID = "account_id"

class OutboxScheduler(
    private val context: Context
) {
    fun enqueueAccountSync(accountId: String) {
        val request = OneTimeWorkRequestBuilder<OutboxDrainWorker>()
            .setInputData(
                workDataOf(KEY_ACCOUNT_ID to accountId)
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
            .addTag("notebook-outbox")
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "notebook-outbox-$accountId",
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
~~~

**Vì sao `APPEND_OR_REPLACE` trong ví dụ?**

- Một thay đổi mới cần có một lượt quét outbox *sau* lượt đang chạy, kể cả khi WorkRequest cũ đang tồn tại.
- Nếu chuỗi trước đã fail/cancel, policy không nhất thiết biến công việc mới thành hậu duệ thất bại vĩnh viễn.
- Không dùng `REPLACE` để liên tục hủy một request PUT đang bay; cancellation không thể thu hồi HTTP effect đã commit trên server.
- `KEEP` có thể đủ trong một kiến trúc re-arm chặt, nhưng có race: người dùng thêm mutation khi Worker gần kết thúc, `KEEP` thấy công việc cũ đang RUNNING nên bỏ qua WorkRequest mới; nếu Worker vừa quyết định “hết hàng” rồi kết thúc, mutation mới có thể nằm lại không ai đánh thức. `APPEND_OR_REPLACE` giảm rủi ro đó bằng cách nối một lần quét mới.

**Đánh đổi:** nếu người dùng sửa rất thường xuyên, enqueue WorkRequest mỗi lần có thể tạo **chuỗi nhiều WorkRequest thừa**. Sản phẩm cần debounce scheduling phù hợp, coalesce những mutation chưa gửi khi an toàn, hoặc duy trì cơ chế re-arm bền vững; **không tối ưu bằng cách bỏ thao tác lưu outbox nguyên tử**.

**Không đưa token vào WorkManager inputData**. Worker tra credential hiện hành từ session/auth repository khi chạy; `accountId` chỉ là phạm vi cần xử lý, không phải giấy phép truy cập. Unique work name trong DB local cũng nên dùng định danh account ổn định, không dùng email/PII nếu không cần.

### 10.3. NetworkType.CONNECTED có đủ không?

Không. Constraint mạng chỉ cho biết điều kiện kết nối theo hệ thống; DNS, server, auth và retry policy vẫn có thể làm request thất bại.

- HTTP timeout, `503`: `Result.retry()` với backoff/giới hạn thích hợp.
- `429`: xử lý `Retry-After` hợp lệ và chống spam.
- `401`: không retry mãi bằng token hết hạn; đưa op sang `PAUSED_AUTH` và yêu cầu auth.
- `412`: không retry mãi; đưa vào `CONFLICT` theo backend contract.
- `422`: block payload lỗi; không dùng Worker làm vòng lặp tốn pin.

### 10.4. Re-arm khi khởi động lại

Nếu app chết giữa Room commit và `enqueueUniqueWork(...)`, outbox còn `PENDING` nhưng có thể **không có WorkRequest nào**.

Trên startup hoặc khi có phiên đăng nhập hợp lệ:

~~~text
Application / session initialization
    ↓
Read active account ID
    ↓
Room: còn PENDING/IN_FLIGHT có thể phục hồi?
    ├── Không → không cần enqueue
    └── Có   → enqueueAccountSync(activeAccountId)
                   ↓
             WorkManager xử lý khi đủ điều kiện
~~~

**Không nhất thiết phải đọc/đẩy toàn bộ outbox trong `Application.onCreate()` trên main thread**. Phần này chạy ở repository/scope coroutine phù hợp sau khi session và DB sẵn sàng.

Khi app ở foreground, có thể quan sát thay đổi Room để đánh thức scheduler; khi người dùng login lại sau `PAUSED_AUTH`, một hành động nghiệp vụ đưa operation hợp lệ về `PENDING` và enqueue lại. Nếu recovery duy nhất là “mở app”, cần nói rõ người dùng có thể phải mở app sau force-stop; WorkManager **không bảo đảm tự chạy ngay khi hệ thống còn chặn ứng dụng**.

### 10.5. WorkManager cancellation, process death và stopReason

`CoroutineWorker` có thể bị dừng do constraints, quota, timeout hoặc scheduler. Trường hợp coroutine bị hủy:

- Ném tiếp `CancellationException`; không âm thầm báo `Result.success()`.
- Không dựa vào `finally` để bảo đảm request vẫn hoàn tất hoặc cập nhật Room: process có thể bị hủy không có callback.
- Lease lưu Room đảm nhiệm việc nhận lại operation `IN_FLIGHT` sau timeout.
- Server idempotency bảo đảm retry cùng operation không áp dụng thêm một tác dụng mới.
- Worker nên làm việc **theo lô hữu hạn**, không giữ một coroutine chạy vô hạn để quét mọi bản nháp.

---

## 11. CoroutineWorker: một lượt xử lý bounded, không gửi lặp vô hạn

### 11.1. Tách engine khỏi Worker

Để test dễ dàng, Worker chỉ đọc input, gọi engine và map outcome:

~~~kotlin
enum class DrainResult {
    COMPLETED,
    RETRY_LATER,
    PAUSED
}

interface OutboxSyncEngine {
    suspend fun drain(
        accountId: String,
        maxOperations: Int = 20
    ): DrainResult
}
~~~

Ví dụ Worker với constructor injection. Dự án cần cấu hình `WorkerFactory`/DI cho tham số `engine`; mặc định WorkManager không tự cung cấp dependency tùy ý.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class OutboxDrainWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: OutboxSyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(KEY_ACCOUNT_ID)
            ?: return Result.failure()

        return when (
            engine.drain(
                accountId = accountId,
                maxOperations = 20
            )
        ) {
            DrainResult.COMPLETED -> Result.success()
            DrainResult.RETRY_LATER -> Result.retry()
            DrainResult.PAUSED -> Result.success()
        }
    }
}
~~~

`PAUSED` không có nghĩa mọi mutation đã đồng bộ. Nó có nghĩa các operation chưa được phép/thích hợp để tự retry đã được **giữ trong Room**, chờ auth hoặc người dùng giải quyết; sau sự kiện đó app enqueue work mới.

### 11.2. Engine quyết định xử lý dựa trên kết quả mạng

Một interface dễ test cho tầng HTTP:

~~~kotlin
sealed interface SendOutcome {
    data class Accepted(
        val newEtag: String
    ) : SendOutcome

    data object VersionConflict : SendOutcome
    data object AuthRequired : SendOutcome

    data class PermanentError(
        val code: String
    ) : SendOutcome

    data class Retryable(
        val code: String,
        val retryAtMillis: Long? = null
    ) : SendOutcome
}

interface OutboxHttpSender {
    suspend fun send(
        operation: OutboxOperationEntity
    ): SendOutcome
}
~~~

`OutboxHttpSender.send` phải sử dụng:

- `operation.operationId` làm idempotency key.
- `operation.sendEtag` **đã được gán ở claim** làm `If-Match`.
- `operation.payloadTitle`/`payloadBody`, không lấy title/body mới nhất của note.
- Credential thuộc **đúng account/session** hiện hành.
- HTTP response validation. Nếu server trả 200 thiếu ETag, không trả `Accepted`.

Một vòng drain theo logic (pseudocode cố ý dùng các phương thức repository mang ý nghĩa rõ, không phải class độc lập có thể biên dịch ngay):

~~~text
drain(accountId, maxOperations=20):
    if accountId không còn session hợp lệ:
        return PAUSED

    repeat tối đa 20 lần:
        claimed = Room.claimNext(accountId)

        if claimed == null:
            if còn operation có thể retry sau delay/lease:
                return RETRY_LATER
            else:
                return COMPLETED

        try:
            outcome = HTTP.send(
                operationId = claimed.operationId,
                payload = claimed.snapshot,
                If-Match = claimed.sendEtag
            )

        catch CancellationException:
            throw        // không nuốt sự kiện hủy

        catch IOException:
            Room.releaseForRetryIfTokenMatches(claimed)
            return RETRY_LATER

        when outcome:
            Accepted:
                Room.applyServerAckIfTokenAndEtagMatch(claimed)
                // tiếp tục thử operation kế tiếp trong lô

            Retryable:
                Room.releaseForRetryIfTokenMatches(claimed)
                return RETRY_LATER

            VersionConflict:
                Room.markConflictIfTokenMatches(claimed)
                // các note khác vẫn có thể xử lý;
                // không retry vô hạn note xung đột

            AuthRequired:
                Room.pauseAuthIfTokenMatches(claimed)
                return PAUSED

            PermanentError:
                Room.markBlockedIfTokenMatches(claimed)
                // không spam retry payload đã bị từ chối

    return RETRY_LATER  // còn có thể có operation mới.
~~~

**Hai lưu ý cho implementation thật:**

1. Lúc không có candidate hiện tại, nên phân biệt: outbox **đã hết**; còn work `PENDING` có `nextAttemptAtMillis` ở tương lai; `IN_FLIGHT` đang chờ lease hết hạn; hay chỉ còn `CONFLICT/PAUSED_AUTH/BLOCKED`. `RETRY_LATER` phù hợp nếu còn công việc có thể phục hồi tự động theo thời gian. Nếu chỉ còn conflict cần người dùng xử lý, kết thúc lượt và **enqueue lại khi conflict được giải quyết**. Không gọi retry vô hạn cho hàng bị block.
2. `RETRY_LATER` khi xử lý hết giới hạn 20 item giúp scheduler tiếp tục đợt sau thay vì chạy một Worker không giới hạn. WorkManager áp dụng backoff theo chính sách; với hàng đợi lớn có thể thiết kế một lần quét kế tiếp riêng để tối ưu thông lượng, nhưng không bỏ giới hạn thời gian thực thi công việc nền.

### 11.3. Retrofit ví dụ cho request bất biến

~~~kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class PutNoteRequest(
    val title: String,
    val body: String
)

data class PutNoteResponse(
    val id: Long,
    val revision: Long
)

interface NotesSyncApi {
    @PUT("v1/notes/{id}")
    suspend fun putNote(
        @Path("id") noteId: Long,
        @Header("Idempotency-Key") operationId: String,
        @Header("If-Match") expectedEtag: String,
        @Body payload: PutNoteRequest
    ): Response<PutNoteResponse>
}
~~~

Khi gửi:

~~~kotlin
suspend fun sendClaimed(
    api: NotesSyncApi,
    op: OutboxOperationEntity
): Response<PutNoteResponse> {
    val expectedEtag = requireNotNull(op.sendEtag) {
        "Cannot send before claim binds server ETag"
    }

    return api.putNote(
        noteId = op.noteId,
        operationId = op.operationId,
        expectedEtag = expectedEtag,
        payload = PutNoteRequest(
            title = op.payloadTitle,
            body = op.payloadBody
        )
    )
}
~~~

**Điều kiện chạy:** ví dụ Retrofit cần JSON converter và authentication interceptor được cấu hình ở DI. `ExpectedEtag` là opaque strong ETag **bao gồm dấu ngoặc kép** server đã trả, không được tự parse hay cắt sửa.

### 11.4. Không dùng runCatching bừa bãi trong coroutine

~~~kotlin
// Không nên nếu không xử lý CancellationException:
val result = runCatching { api.putNote(...) }
~~~

`runCatching` bắt cả `CancellationException` dưới dạng `Throwable`. Nếu đổi cancellation thành `SendOutcome.Retryable`, Worker có thể tiếp tục làm việc trong lúc scheduler yêu cầu dừng. Dùng `try/catch` riêng:

~~~kotlin
try {
    val response = sendClaimed(api, operation)
    // Parse status, body/ETag, map sang SendOutcome.
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (io: IOException) {
    // Operation còn ở Room, retry theo idempotency contract.
}
~~~

Import `kotlinx.coroutines.CancellationException` và `java.io.IOException`. Nếu request bị hủy trước khi release lease, không có vấn đề mất dữ liệu: worker khác có thể claim sau khi lease hết hạn. **Không dựa vào catch/finally được gọi trước process death**.

---

## 12. Tình huống kinh điển: server đã lưu, Android chưa nhận ACK

### 12.1. Lần gửi đầu

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant DB as Room
    participant W as Worker W1
    participant S as Server

    UI->>DB: Save note 42 rev5 + op-A(PENDING)
    W->>DB: Claim op-A, token t1
    DB-->>W: IN_FLIGHT, If-Match r12
    W->>S: PUT op-A, r12, payload A
    S->>S: CAS r12→r13, lưu op-A ACK
    Note over W: Android process bị hủy
    Note over S: Đã commit r13, phản hồi bị mất
~~~

Ở đây server đã xử lý, nhưng Room chỉ biết `op-A.status=IN_FLIGHT`. Không có bằng chứng local nào cho phép đánh dấu `SYNCED`.

### 12.2. Khôi phục

~~~mermaid
sequenceDiagram
    participant W2 as Worker W2
    participant DB as Room
    participant S as Server

    W2->>DB: Lease t1 đã hết hạn?
    DB-->>W2: Có; claim op-A với token t2
    DB-->>W2: Giữ operationId op-A, If-Match r12
    W2->>S: PUT op-A, r12, payload A
    S->>S: Idempotency lookup op-A đã commit
    S-->>W2: ACK cũ của op-A, ETag r13
    W2->>DB: Transaction ACK nếu token=t2
    DB->>DB: serverEtag=r13, xóa op-A
    Note over W2: Không có bản sửa bị nhân đôi
~~~

**Quan trọng:** lần thứ hai có `If-Match r12` dù server đang r13. Server phải ưu tiên **nhận diện replay của operation đã xử lý** theo contract, sau khi xác thực, thay vì tính đó là mutation mới; nếu backend luôn kiểm tra ETag trước idempotency, cần giao thức reconcile riêng để phân biệt replay với conflict thật.

### 12.3. Trường hợp W1 có ACK muộn

Nếu W1 chưa thật sự chết mà chỉ chậm, W2 có thể claim sau lease expiry:

~~~text
W1: token t1 (cũ)
W2: token t2 (hiện hành)
W1: nhận response, muốn ghi ACK
Room: WHERE operationId=op-A AND leaseToken=t1
      -> 0 row; W1 không có quyền mutate state.

W2: nhận ACK, WHERE token=t2
      -> 1 row; transaction reconcile hợp lệ.
~~~

Nhờ token, W1 không xóa operation W2 đang xử lý. Nhờ **operationId ổn định**, server không áp dụng mutation hai lần.

### 12.4. Nếu idempotency TTL đã hết

Nếu app ngoại tuyến rất lâu, backend có thể không còn bản ghi operation deduplication theo `operationId`. Khi retry cùng payload:

- ETag cũ r12 có thể thất bại với 412.
- Client phải **GET/reconcile hoặc truy vấn trạng thái operation** theo API, không tự kết luận “server chắc chắn chưa ghi”.
- Dự án cần thiết kế thời hạn idempotency đủ cho khoảng gián đoạn offline mong đợi, hoặc API có cơ chế lookup/history đáng tin hơn.
- Đối với thao tác có hậu quả không thể đảo ngược, không nên tuyên bố exactly-once nếu thiếu thỏa thuận này.

---

## 13. ACK operation A khi người học đã lưu operation B

### 13.1. Theo dõi hai bộ đếm

| Mốc | Server | Room content hiện tại | localRevision | Outbox |
|---|---|---|---:|---|
| Ban đầu | r12, nội dung cũ | Nội dung cũ | 4 | Trống |
| Edit A | r12 | A | 5 | op-A PENDING |
| Worker gửi A | Chưa rõ | A | 5 | op-A IN_FLIGHT |
| Edit B khi A đang gửi | Chưa rõ | **B** | **6** | op-A IN_FLIGHT, op-B PENDING |
| Server ACK A | **r13, A** | **B** | 6 | op-A IN_FLIGHT, op-B PENDING |
| Room ACK A | r13 | **B** | 6 | op-B PENDING, baseEtag=r13 |
| Worker gửi B | r13 | B | 6 | op-B IN_FLIGHT, `sendEtag=r13` |
| Server ACK B | **r14, B** | B | 6 | op-B → được xóa, note SYNCED |

Nếu Worker cho B chạy **trước** ACK A, cả hai có thể dùng ETag r12 và gây conflict do chính hai mutation của một thiết bị. Vì vậy `OutboxDao.findClaimable` chặn B khi A còn unresolved.

### 13.2. Đừng mutate payload khi retry

Sau khi người dùng sửa B, operation A vẫn phải gửi:

~~~text
operationId = op-A
payload = A
localRevision = 5
sendEtag = r12
~~~

Không được đổi `payload=A` thành B nhưng giữ `operationId=op-A`: backend đã có thể lưu hash/request body của op-A trước đó; cùng key mà payload khác là vi phạm idempotency.

Nếu muốn tránh gửi nhiều bản chỉnh sửa liên tiếp, có thể **gộp các operation `PENDING` chưa từng được gửi** theo policy, rồi đặt một operationId/payload mới; không được gộp một operation đã `IN_FLIGHT` hoặc có `attemptCount>0` nếu không có giao thức phục hồi an toàn rõ ràng.

### 13.3. Xung đột thật từ thiết bị khác

Nếu thiết bị C sửa note 42 từ r13 thành r14 **trước khi B gửi**, B với `If-Match: r13` có thể nhận `412`:

- Giữ payload B.
- Lấy remote r14 và base r13.
- Hiển thị lựa chọn merge hoặc ba-way merge nếu quy tắc an toàn.
- Chỉ tạo mutation hòa giải mới khi đã quyết định, dùng ETag phù hợp từ remote mới.
- Không tự đặt `If-Match:r14` cho payload B rồi gửi ép để tránh màn hình conflict.

---

## 14. Tách lỗi đồng bộ khỏi trạng thái hiển thị Compose

### 14.1. UI quan sát Room, không tin WorkInfo là ACK

Một model hiển thị tối thiểu:

~~~kotlin
sealed interface NoteSyncUiState {
    data object SavedOnDevice : NoteSyncUiState
    data object Uploading : NoteSyncUiState
    data object Synced : NoteSyncUiState
    data object NeedsConflictResolution : NoteSyncUiState
    data object AuthenticationRequired : NoteSyncUiState
    data object NeedsAttention : NoteSyncUiState
}
~~~

Cách ánh xạ từ note và outbox:

| Điều kiện trong Room | Dòng UI |
|---|---|
| Có `PENDING` cho note | “Đã lưu trên máy, chờ đồng bộ” |
| Có `IN_FLIGHT` | “Đang thử đồng bộ…” |
| Có `CONFLICT` | “Có phiên bản khác trên máy chủ — cần xử lý” |
| Có `PAUSED_AUTH` | “Cần đăng nhập để tiếp tục đồng bộ” |
| Có `BLOCKED` | “Chưa thể đồng bộ — cần kiểm tra dữ liệu” |
| Không còn unresolved op và note đã nhận ACK đúng localRevision | “Đã đồng bộ” |

Không phải mọi mutation của một note đều có cùng state tại mọi thời điểm. Nếu một operation cũ `IN_FLIGHT` và một bản mới `PENDING`, UI nên ưu tiên thông điệp **“Đang đồng bộ; còn thay đổi đang chờ”** thay vì khẳng định tất cả đã lên server.

### 14.2. Compose component trạng thái

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NoteSyncIndicator(
    state: NoteSyncUiState,
    onResolveConflict: () -> Unit,
    onSignIn: () -> Unit
) {
    Column {
        when (state) {
            NoteSyncUiState.SavedOnDevice -> {
                Text("Đã lưu trên máy. Chờ đồng bộ.")
            }
            NoteSyncUiState.Uploading -> {
                Text("Đang gửi thay đổi lên máy chủ…")
            }
            NoteSyncUiState.Synced -> {
                Text("Đã đồng bộ.")
            }
            NoteSyncUiState.NeedsConflictResolution -> {
                Text(
                    "Máy chủ có bản mới. " +
                        "Bản ghi chú trên máy vẫn được giữ."
                )
                Button(onClick = onResolveConflict) {
                    Text("Xem và hợp nhất")
                }
            }
            NoteSyncUiState.AuthenticationRequired -> {
                Text("Cần đăng nhập để tiếp tục đồng bộ.")
                Button(onClick = onSignIn) {
                    Text("Đăng nhập")
                }
            }
            NoteSyncUiState.NeedsAttention -> {
                Text("Chưa thể đồng bộ ghi chú này.")
            }
        }
    }
}
~~~

Đây là UI giảng dạy; app sản xuất cần strings resources, TalkBack, vùng chạm phù hợp và trạng thái lỗi có hướng xử lý. Compose không nên gọi enqueue WorkManager trong thân Composable: để ViewModel/repository đáp lại sự kiện người dùng và quan sát Room qua `Flow`/`collectAsStateWithLifecycle()`.

### 14.3. Không xóa local khi gặp conflict

`HTTP 412` không phải “nội dung của thiết bị sai”. Nó chỉ nói server không còn ở phiên bản mà client đã đọc. Không dùng response conflict làm lý do:

~~~kotlin
// SAI:
noteDao.delete(noteId)
outboxDao.deleteAllFor(noteId)
~~~

Hãy giữ base/local/remote và lựa chọn hòa giải. Không ép last-write-wins chỉ vì một thao tác tự động cần “hoàn tất”.

---

## 15. Kiểm thử: tạo fake server idempotent

### 15.1. Fake server mô phỏng revision và operationId

Một fake nhỏ giúp chứng minh cùng operation không làm revision tăng hai lần:

~~~kotlin
data class FakeAck(
    val revision: Long,
    val etag: String
)

sealed interface FakePutResult {
    data class Accepted(val ack: FakeAck) : FakePutResult
    data object StaleVersion : FakePutResult
    data object SameKeyDifferentBody : FakePutResult
}

class FakeIdempotentNoteServer {
    private var revision = 12L
    private var body = "Bản cũ"

    private val acceptedByKey =
        mutableMapOf<String, Pair<String, FakeAck>>()

    @Synchronized
    fun put(
        operationId: String,
        ifMatch: String,
        newBody: String
    ): FakePutResult {
        acceptedByKey[operationId]?.let { (savedBody, ack) ->
            return if (savedBody == newBody) {
                FakePutResult.Accepted(ack)
            } else {
                FakePutResult.SameKeyDifferentBody
            }
        }

        if (ifMatch != "\"note-42-r$revision\"") {
            return FakePutResult.StaleVersion
        }

        body = newBody
        revision += 1

        val ack = FakeAck(
            revision = revision,
            etag = "\"note-42-r$revision\""
        )
        acceptedByKey[operationId] = newBody to ack
        return FakePutResult.Accepted(ack)
    }

    @Synchronized
    fun currentRevision(): Long = revision

    @Synchronized
    fun currentBody(): String = body
}
~~~

`@Synchronized` ở đây chỉ bảo vệ fake trong **một JVM process**, không thay transaction/idempotency store trên backend đa instance. Backend thật còn cần account/tenant, authentication, payload hash, TTL, durable operation record và kiểm tra quyền.

### 15.2. JUnit test: reply bị mất nhưng retry cùng key

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class IdempotentRetryTest {
    @Test
    fun retrySameOperationDoesNotIncrementRevisionTwice() {
        val server = FakeIdempotentNoteServer()

        val first = server.put(
            operationId = "op-A",
            ifMatch = "\"note-42-r12\"",
            newBody = "A"
        )

        // Mô phỏng server đã commit nhưng client bị mất ACK.
        assertTrue(first is FakePutResult.Accepted)
        assertEquals(13L, server.currentRevision())

        val retried = server.put(
            operationId = "op-A",
            ifMatch = "\"note-42-r12\"",
            newBody = "A"
        )

        assertTrue(retried is FakePutResult.Accepted)
        assertEquals(13L, server.currentRevision())
        assertEquals("A", server.currentBody())
    }

    @Test
    fun sameIdWithDifferentPayloadMustBeRejected() {
        val server = FakeIdempotentNoteServer()

        server.put(
            "op-A", "\"note-42-r12\"", "A"
        )
        val wrong = server.put(
            "op-A", "\"note-42-r12\"", "B"
        )

        assertTrue(
            wrong is FakePutResult.SameKeyDifferentBody
        )
        assertEquals(13L, server.currentRevision())
    }
}
~~~

Test chứng minh **logic server fake**, không chứng minh WorkManager thật có thể hồi phục process. Nó là một lớp trong bộ test đa tầng.

### 15.3. Test local ACK không ghi đè bản sửa mới

Giả lập:

~~~text
Note 42:
  localRevision=4
  serverEtag=r12

Enqueue op-A, localRevision=5, payload=A
Claim op-A, sendEtag=r12

Enqueue op-B, localRevision=6, payload=B

ACK op-A, newEtag=r13
→ Note vẫn payload=B, localRevision=6,
  serverEtag=r13, syncState=LOCAL_PENDING.
→ op-A đã xóa, op-B vẫn PENDING.

Claim op-B
→ sendEtag được gán r13 (không phải r12).
~~~

Trong instrumented Room test, thực hiện đúng các transaction và assert **nội dung note, localRevision, serverEtag và số outbox rows**. Chỉ assert `Result.success()` của Worker là không đủ.

### 15.4. Test lease token

~~~text
Worker W1:
  claim op-A, token=t1
  gửi request rồi treo

Clock test advance qua leaseUntil

Worker W2:
  claim op-A, token=t2
  operationId vẫn op-A, payload và sendEtag không đổi

W1 gọi applyServerAck(token=t1)
  -> false; không xóa row

W2 gọi applyServerAck(token=t2)
  -> true; note và outbox commit cùng transaction
~~~

Dùng **fake clock** thay vì đợi 120 giây thật. Kiểm tra thao tác của worker cũ không có quyền thay state sau khi lease bị chiếm lại.

---

## 16. Kiểm thử process death thực sự: phải dùng lưu trữ bền vững

### 16.1. In-memory Room không kiểm chứng khôi phục

`Room.inMemoryDatabaseBuilder(...)` hữu ích cho unit/integration test DAO/transaction, nhưng database **mất khi process kết thúc**. Vì vậy không thể dùng nó để kết luận hàng đợi được phục hồi sau process death.

Để test recovery:

1. Dùng **Room database trên file test** (và môi trường app/test tách biệt).
2. Lưu note và outbox operation, xác nhận Room đã commit.
3. Kết thúc tiến trình theo cơ chế test phù hợp **không xóa dữ liệu ứng dụng**.
4. Khởi động process mới và mở **cùng database file**.
5. Xác nhận note, outbox, lease/operation ID vẫn còn.
6. Kích hoạt WorkManager hoặc recovery coordinator, kiểm tra gửi lại cùng operationId và cuối cùng ACK Room.
7. Không dùng uninstall/clear storage: chúng có thể xóa chính file cần kiểm thử.

### 16.2. “Don't keep activities” chưa phải process death

Tùy chọn Developer Options “Don't keep activities” chủ yếu làm Activity bị hủy khi rời màn hình; nó **không thay thế** phép thử process chết giữa HTTP request. Cần kịch bản thực sự kết thúc tiến trình (test harness/OS), giữ nguyên database và kiểm tra lại sau khi app có cơ hội khởi chạy.

`am force-stop` là tình huống đặc biệt vì hệ thống có thể chặn background scheduling cho tới khi người dùng mở ứng dụng lại; nên **tách test ordinary process death và force-stop** để tránh kết luận sai “WorkManager không chạy được”.

### 16.3. Crash injection có kiểm soát

Trong môi trường test hoặc debug-only build, có thể chèn các điểm cắt ở nhiều bước:

~~~text
CRASH_POINT_A = afterRoomCommitBeforeEnqueue
CRASH_POINT_B = afterClaimBeforeHttp
CRASH_POINT_C = afterServerCommitBeforeClientAck
CRASH_POINT_D = afterHttpAckBeforeRoomTransaction
CRASH_POINT_E = afterRoomAckCommitBeforeWorkerSuccess
~~~

Không đưa cơ chế `killProcess()` theo test flag vào bản phát hành thật. Khi test với server giả, dùng endpoint có thể ghi nhận operationId và giả lập response bị rơi để biết server có thực sự commit.

### 16.4. Ma trận trạng thái sau khởi động lại

| Điểm crash | Outbox sau restart | Cần gửi lại? | Kiểm tra |
|---|---|---|---|
| A: sau commit trước enqueue | PENDING | Có, khi re-arm | Không mất row |
| B: sau claim trước HTTP | IN_FLIGHT, lease cũ | Sau lease expiry | Cùng operationId |
| C: server commit, ACK bị mất | IN_FLIGHT | Có, idempotent retry | Server revision chỉ tăng một lần |
| D: ACK tới trước Room transaction | IN_FLIGHT | Có, idempotent retry | Room chưa tự clear |
| E: Room ACK commit, Worker chưa success | Không còn unresolved op | Không | Retry quét thấy hàng rỗng |
| Trong lúc người dùng sửa B | op-A + op-B | Theo thứ tự note | ACK A không xóa B |
| 412 thật | CONFLICT | Không tự retry mù | Chờ resolve |
| 401 | PAUSED_AUTH | Sau auth đúng account | Không dùng token khác |

---

## 17. Ma trận nghiệm thu toàn bộ hàng đợi

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| SQ-01 | Save edit khi mất mạng | Room có note mới và một outbox row trong một transaction |
| SQ-02 | Crash trước Room commit | Không có trạng thái lưu nửa vời |
| SQ-03 | Crash sau commit trước enqueue | Startup re-arm tìm thấy op PENDING |
| SQ-04 | Crash sau claim trước HTTP | Lease hết hạn cho phép claim lại |
| SQ-05 | Crash khi HTTP đang bay | Giữ operationId/payload/sendEtag |
| SQ-06 | Server commit nhưng client mất ACK | Retry idempotent, server không tăng revision lần hai |
| SQ-07 | ACK nhận trước Room commit rồi process chết | Op còn; retry lấy ACK trước đó |
| SQ-08 | Room ACK đã commit nhưng Worker chết | Không phát request trùng do outbox đã xóa |
| SQ-09 | Worker cũ token t1, worker mới t2 | t1 không được update/delete row |
| SQ-10 | Edit B trong lúc A đang gửi | ACK A giữ body B và pending B |
| SQ-11 | Hai edits một note | Operation B không gửi vượt A |
| SQ-12 | Hai notes khác nhau | Một note conflict không chặn vĩnh viễn note khác |
| SQ-13 | ETag cũ, server thật sự đổi | 412 → CONFLICT, không overwrite |
| SQ-14 | HTTP 503/timeout | Backoff, không xóa payload |
| SQ-15 | HTTP 429 | Tôn trọng Retry-After, không spam |
| SQ-16 | HTTP 401 | PAUSED_AUTH, chờ credential đúng account |
| SQ-17 | HTTP 422 | BLOCKED, UI báo action cụ thể |
| SQ-18 | Process death khi offline | Room rows còn; WorkManager retry theo constraints |
| SQ-19 | Force-stop app | Không hứa tự chạy trước khi người dùng mở lại |
| SQ-20 | Logout A, login B | Không gửi op A bằng token B |
| SQ-21 | Logout/login lại A epoch mới | Stale response từ session cũ bị cô lập |
| SQ-22 | Hai lần enqueue WorkManager nhanh | Không mất trigger; worker quét outbox idempotent |
| SQ-23 | Pending có nextAttempt tương lai | Không busy loop; retry theo backoff |
| SQ-24 | Lease hết hạn nhưng server còn xử lý | Server idempotency ngăn double effect |
| SQ-25 | App nâng cấp Room schema | Migration giữ notes và outbox |
| SQ-26 | DB có hàng nghìn operation | Worker xử lý lô hữu hạn, không giữ job vô hạn |
| SQ-27 | Idempotency record server hết hạn | Reconcile, không nói chắc exactly once |
| SQ-28 | UI hiển thị `ENQUEUED` | Không coi là đã đồng bộ |
| SQ-29 | Room lỗi trong ACK transaction | Rollback cả note/base ETag và outbox deletion |
| SQ-30 | Tạo ghi chú offline lần đầu | Luồng CREATE riêng có ID/idempotency phù hợp |

**Tầng test gợi ý:**

- **Unit:** fake server idempotent; tính giờ lease/backoff; phân loại HTTP outcome; thứ tự mutation.
- **Room instrumented:** transaction note/outbox, claim/lease token, ACK conditional, multi-account.
- **WorkManager test:** WorkerFactory injection, constraints, mapping `DrainResult` sang `Result`.
- **HTTP integration:** MockWebServer/fake backend ghi request ID và giả lập mất response.
- **Process recreation/e2e:** file Room thật, process bị hủy, khởi động lại, verify server revision và dữ liệu local.
- **Compose UI Test:** trạng thái saved/uploading/conflict/synced, retry/resolve, thông báo TalkBack.

---

## 18. Bài thực hành: process chết giữa lần gửi của ghi chú 42

### 18.1. Dữ kiện cố định

Thiết bị Android của tài khoản A lưu ghi chú `42`.

Ban đầu:

~~~text
Server:
  noteId=42
  body="Bản cũ"
  revision=12
  ETag="note-42-r12"

Room:
  noteId=42
  body="Bản cũ"
  localRevision=4
  serverEtag="note-42-r12"
  syncState=SYNCED

Outbox: trống
~~~

Các bước:

1. **T1:** Người học sửa body thành `"Bản A"`. Repository lưu Room và enqueue operation **`op-A`**, localRevision thành **5**.
2. **T2:** Tiến trình bị hủy **ngay sau Room transaction commit nhưng trước `enqueueUniqueWork`**.
3. **T3:** Người học mở lại app; recovery coordinator lập lịch WorkManager. Worker W1 claim op-A với **leaseToken `t1`**, gửi `If-Match:"note-42-r12"` và `Idempotency-Key:op-A`.
4. **T4:** Server chấp nhận op-A, tăng revision lên **13**, ETag mới `"note-42-r13"`, lưu idempotency record; nhưng **response bị mất và tiến trình chết**.
5. **T5:** Người học mở lại app, sửa tiếp nội dung thành `"Bản B"`; repository lưu **op-B**, localRevision lên **6**.
6. **T6:** Sau khi lease của op-A hết hạn, W2 claim lại op-A với **token `t2`**. W2 gửi lại **cùng operationId, payload A, If-Match r12**. Backend nhận diện replay và trả ACK gốc **r13**, không áp dụng lần hai.
7. **T7:** Room ACK op-A bằng transaction có `leaseToken=t2`. Sau đó Worker xử lý tiếp op-B.
8. **T8:** Khi op-B được gửi lần đầu, server vẫn ở r13 và chấp nhận B; ETag thành **r14**. Room ACK op-B.

### 18.2. Câu hỏi tự làm

1. Sau T2, ghi chú đã được lưu cục bộ chưa? Outbox chứa gì?
2. Vì sao recovery phải đọc Room thay vì chỉ hỏi WorkManager có WorkRequest nào còn không?
3. Sau T4, Room có thể tự khẳng định `SYNCED` không? Server đang revision mấy?
4. Ở T5, payload của op-A có được đổi thành `"Bản B"` không? Vì sao?
5. W2 ở T6 có được tạo operationId mới `op-A-retry` không?
6. W2 dùng `If-Match` nào: r12 hay r13? Vì sao?
7. Server nên trả gì khi nhận replay op-A sau T4 nếu có idempotency contract?
8. Khi op-A ACK thành công ở T7, note Room phải có body, localRevision, serverEtag và syncState gì?
9. Vì sao W1 với token t1 không được quyền xóa outbox row khi W2 đã claim t2?
10. Lần đầu op-B được claim sau T7, `sendEtag` phải lấy r12 hay r13?
11. Sau T8, trạng thái server, note local và outbox thế nào?
12. Nếu thiết bị C cập nhật server r13→r14 trước khi op-B gửi, op-B nên có kết quả gì?
13. Nếu app bị force-stop rồi người dùng không mở lại, có thể hứa background work sẽ chạy ngay không?
14. Nêu năm ca test quan trọng cần viết cho chuỗi này.

### 18.3. Đáp án trạng thái

| Mốc | Server revision | Room body | localRevision | serverEtag ở Room | Outbox |
|---|---:|---|---:|---|---|
| Ban đầu | 12 | Bản cũ | 4 | r12 | Trống |
| Sau T1/T2 | 12 | **Bản A** | **5** | r12 | op-A PENDING |
| Sau T4 | **13** | Bản A | 5 | **r12** (ACK bị mất) | op-A IN_FLIGHT |
| Sau T5 | 13 | **Bản B** | **6** | r12 | op-A IN_FLIGHT, op-B PENDING |
| Sau T6/T7 | 13 | **Bản B** | 6 | **r13** | op-A đã xóa, op-B PENDING |
| Sau T8 | **14** | **Bản B** | 6 | **r14** | Trống, note SYNCED |

**T2:** Room transaction đã commit, nên op-A và bản A vẫn còn dù WorkManager chưa được enqueue. Re-arm khi app mở lại sẽ phát hiện chúng.

**T4:** server đã r13 nhưng Room chưa có ACK; app chỉ được báo đang chờ/không rõ kết quả, không báo đã đồng bộ.

**T5:** op-A là **snapshot bất biến của A**, không sửa thành B. Op-B là mutation mới với operationId riêng.

**T6:** retry op-A với **cùng key và `sendEtag=r12`** đã lưu từ lần claim đầu. Server tra idempotency, trả ACK đã ghi r13, không thực hiện ghi lần nữa.

**T7:** lease token t2 mới có quyền ACK; W1/t1 không còn quyền tác động. `recordServerAck` cập nhật base ETag r13 nhưng không thay body B hay `localRevision=6`. Note còn `LOCAL_PENDING`.

**T8:** op-B lần đầu được claim **sau ACK A** nên bind `sendEtag=r13`; nếu không có thay đổi từ nơi khác, server ghi B thành r14, Room ACK rồi đánh dấu SYNCED.

**Nếu C chen vào:** op-B gửi với r13 khi server ở r14 sẽ nhận `412` theo contract; giữ bản B, tải bản server mới và hòa giải, không ép ghi đè bằng ETag r14.

**Force-stop:** là trường hợp riêng không có bảo đảm tác vụ nền được đánh thức ngay; hãy kiểm tra lại khi app được khởi chạy và kết nối/chính sách hệ thống cho phép.

### 18.4. Năm test tối thiểu từ bài thực hành

1. **Atomic save:** Room commit note A và op-A cùng nhau.
2. **Crash gap:** T2 bị hủy sau commit trước enqueue; khởi động lại vẫn có op-A và re-arm thành công.
3. **Lost ACK:** server chỉ tăng revision **12→13 một lần** sau retry op-A.
4. **Late local edit:** ACK op-A không xóa bản B hoặc op-B, giữ `localRevision=6`.
5. **Lease fencing:** token t1 không xóa row mà token t2 đang sở hữu.

Nên thêm test 412, auth/account switch, pause/backoff, Room transaction rollback và forced-stop separately.

### 18.5. Thử thách nâng cao: kết quả server không rõ

Giả sử backend **không có idempotency store**, và sau T4 client chỉ thấy `IOException`. Ở T6 retry cùng `If-Match:r12` nhận `412` vì server hiện ở r13.

**Câu hỏi:** Có thể kết luận 412 chắc chắn là xung đột do thiết bị C sửa không?

**Đáp án:** **không**. Server có thể đã áp dụng **chính op-A** từ lần đầu, nhưng ACK bị mất. Nếu chưa có operation status endpoint/idempotency record, app không đủ bằng chứng để phân biệt thao tác trước đã thành công với thay đổi của client khác. Cần GET/reconcile có chủ đích, có thể phải để người dùng giải quyết. Không tự tạo op mới rồi gửi ép với ETag mới chỉ để xóa cảnh báo.

---

## 19. Sai lầm điển hình

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ lưu pending trong biến ViewModel | Process death làm mất mutation | Durable Room outbox |
| Lưu note rồi enqueue outbox ở hai transaction | Chết giữa chừng, note không có mutation | Một `withTransaction` |
| Xóa outbox ngay khi bắt đầu HTTP | Gửi thất bại mất dữ liệu | Chỉ ACK/xóa sau server response hợp lệ và Room commit |
| Coi `WorkInfo.RUNNING` là đã gửi xong | UI báo sai | State UI từ Room/ACK |
| Mỗi lần retry tạo operationId mới | Có thể server ghi lặp | ID bất biến mỗi mutation |
| Retry thay payload A bằng nội dung B | Vi phạm idempotency, sai thứ tự | Immutable snapshot mỗi op |
| Dùng leaseToken làm Idempotency-Key | Mỗi lần claim khác key, ghi lặp | operationId cho server; leaseToken cho Room |
| Lease không có thời hạn | Process chết, row IN_FLIGHT kẹt mãi | Lease expiry và reclaim |
| ACK chỉ WHERE operationId, bỏ token | Worker cũ xóa job mới | Fencing bằng lease token |
| ACK cũ đặt mọi note SYNCED | Mất dấu bản nháp mới | So sánh localRevision |
| Gửi op B khi op A chưa ACK | Tự gây 412/mất thứ tự | Per-note sequence |
| Mọi 412 được retry như 503 | Vòng lặp vô hạn | Conflict/reconcile |
| IOException được coi “server chắc chắn chưa ghi” | Gửi lặp không an toàn | Idempotency hoặc operation status |
| Dùng token account B cho op A | Rò rỉ/sai quyền | Auth scope theo account |
| App chỉ re-arm khi người dùng bấm Sync | Crash gap có thể để lâu | Startup/session/observer recovery |
| Enqueue KEEP không có cơ chế chống race worker kết thúc | Mutation mới có thể không được đánh thức | Policy/re-arm bền vững, kiểm thử |
| Một Worker vòng lặp vô hạn | Bị dừng do giới hạn chạy nền | Bounded batches và backoff |
| Retry 401/403/422 vô hạn | Tốn pin, log spam | Pause/block và hành động rõ |
| Chỉ test Room in-memory cho process death | Không chứng minh persistence | File-backed Room và process restart |
| Gỡ cài đặt để test restart | Xóa dữ liệu cần phục hồi | Kill process không clear storage |
| Dùng destructive migration khi thêm outbox | Mất toàn bộ pending | Migration + test giữ dữ liệu |
| Hứa “đúng một lần” chỉ nhờ WorkManager | Không đúng với HTTP effect mơ hồ | Dedupe server + idempotency |
| UI xóa local khi 412 | Mất bản nháp | Giữ base/local/remote và resolve |

---

## 20. Checklist nghiệm thu

- [ ] Người học sửa ghi chú → note và outbox được ghi **cùng Room transaction**.
- [ ] Mutation có `operationId` ổn định, payload snapshot và `localRevision`.
- [ ] WorkManager `Data` chỉ mang thông tin định tuyến nhỏ, không giữ toàn bộ nội dung quan trọng.
- [ ] Room là nguồn sự thật về pending/ACK; không coi `RUNNING` là đã đồng bộ.
- [ ] Có re-arm sau crash giữa Room commit và enqueue WorkRequest.
- [ ] Worker claim bằng transaction, tạo `leaseToken` riêng và `leaseUntilMillis`.
- [ ] Lease hết hạn cho phép nhận lại `IN_FLIGHT`, không tạo operationId mới.
- [ ] ACK/error chỉ cập nhật outbox row nếu claim token còn đúng.
- [ ] Cùng ghi chú chỉ gửi operation theo thứ tự; note khác không bị chặn không cần thiết.
- [ ] `sendEtag` chỉ bind lần đầu operation được claim, giữ nguyên khi retry.
- [ ] Server xác thực và hỗ trợ idempotency theo operationId/account/payload.
- [ ] Timeout/process death được coi **kết quả không rõ**, không mặc định thất bại ở server.
- [ ] Server ETag/precondition được kiểm tra nguyên tử; 412 có luồng reconcile.
- [ ] ACK cập nhật serverEtag và xóa outbox trong transaction.
- [ ] ACK cũ không ghi đè title/body hoặc đánh dấu clean localRevision mới.
- [ ] `401`/`403`, `429`, `5xx`, `412`, `422` có quyết định retry khác nhau.
- [ ] Worker bảo toàn `CancellationException`, xử lý theo lô hữu hạn và backoff.
- [ ] Logout/đổi account hủy job cũ, cô lập credential và payload đúng account.
- [ ] UI phân biệt “Đã lưu trên máy”, “Đang đồng bộ”, “Cần xử lý” và “Đã đồng bộ”.
- [ ] Room migration giữ note/outbox cũ; không destructive fallback.
- [ ] Có test crash trước HTTP, sau server commit, trước Room ACK và sau Room ACK commit.
- [ ] Có test lease token cũ, local edit mới, duplicate mutation, xung đột và auth.
- [ ] Có test Room file thật sau process restart, không chỉ in-memory Room.
- [ ] Chính sách force-stop, idempotency TTL và thời điểm scheduler chạy được mô tả chính xác.
- [ ] Không ghi credential hoặc nội dung ghi chú nhạy cảm vào log/WorkManager tag.

**Kết luận:** hàng đợi đồng bộ bền vững không phải một danh sách trong RAM hay một WorkRequest duy nhất. Để phục hồi sau khi Android bị hủy giữa lần gửi, ứng dụng cần **Room transactional outbox**, **WorkManager làm bộ lập lịch**, **lease và claim token chống ACK muộn**, **operationId bất biến để backend dedupe**, và **ACK transaction chỉ đánh dấu đúng phiên bản local đã được xác nhận**. Cách này cho phép mất phản hồi, gián đoạn mạng, khởi động lại và người dùng sửa tiếp mà vẫn bảo toàn ghi chú chưa đồng bộ.

---

## Tài liệu tham khảo chính thức

- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — Observe work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe)
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Threading in CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker)
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Data layer architecture](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Test persistent work with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent)
- [Android Developers — WorkManager release notes](https://developer.android.com/jetpack/androidx/releases/work)
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [IETF RFC 9110 — HTTP Semantics, If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1)
- [IETF RFC 9110 — 412 Precondition Failed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13)
- [Retrofit — HTTP API declarations](https://square.github.io/retrofit/)
