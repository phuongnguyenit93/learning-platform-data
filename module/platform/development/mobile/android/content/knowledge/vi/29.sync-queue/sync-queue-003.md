# Gửi lại lệnh R1 khi máy chủ đã lưu ghi chú nhưng phản hồi bị mất

Một ứng dụng sổ tay Android cần hoạt động khi mất mạng: người học sửa ghi chú trên **Jetpack Compose**, ứng dụng lưu thay đổi vào **Room** và đặt lệnh đồng bộ trong **outbox**; **WorkManager** sẽ gửi lệnh khi đủ điều kiện. Điều khó không phải chỉ là xử lý trường hợp máy chủ trả HTTP 503. Một tình huống nguy hiểm hơn là **máy chủ đã lưu thành công nhưng phản hồi xác nhận không về tới điện thoại**.

Nếu ứng dụng nhìn thấy `IOException` hoặc timeout rồi kết luận “server chưa làm gì” và tạo một lệnh mới, nó có thể làm tăng revision hai lần, tạo hai bản ghi, gửi hai thông báo hoặc thực thi một tác động nghiệp vụ lặp lại. Nếu ngược lại xóa lệnh khỏi hàng đợi ngay khi gửi, một lỗi mạng trước khi server commit có thể làm **mất thay đổi của người dùng**.

Bài thuộc chương **Hàng đợi đồng bộ** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel và luồng dữ liệu**, lưu trữ bằng **Room**, đồng bộ khi mất mạng và xử lý tác vụ nền với **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Trọng tâm là **gửi lại đúng lệnh R1 khi kết quả ban đầu không chắc chắn**; từ đó hiểu *idempotency key*, hóa đơn xác nhận ở server (*receipt*), giao dịch, retry và cách UI vẫn đọc dữ liệu cục bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **“chưa nhận phản hồi”** với **“máy chủ chưa lưu”**, hiểu vì sao timeout không đủ để kết luận kết quả nghiệp vụ.
2. Mô tả tình huống một lệnh **R1** đã commit ở server nhưng ACK bị mất, và chọn hành động đúng khi Worker gửi lại.
3. Định nghĩa **operationId/idempotency key**, payload bất biến, phạm vi tài khoản và **receipt bền vững ở server**.
4. Lưu lệnh R1 trong **Room outbox** cùng thao tác chỉnh sửa ghi chú bằng transaction; không sinh ID mới mỗi lần retry.
5. Giải thích cách server bảo đảm **một tác động nghiệp vụ** cho nhiều lần truyền cùng R1, kể cả khi có hai request đồng thời.
6. Viết luồng **Retrofit/OkHttp → SyncEngine → WorkManager** nhận ACK, phân loại retry/auth/conflict và cập nhật Room đúng revision.
7. Nhận diện race: R1 đã gửi nhưng người dùng tiếp tục sửa ghi chú thành R2; ACK của R1 **không được đánh dấu R2 là đã đồng bộ**.
8. Kiểm thử có chủ đích **“server commit, response bị mất, client retry”**; kiểm tra số lần gửi có thể là hai nhưng số lần áp dụng nghiệp vụ chỉ **một**.

## 2. Ca R1: máy chủ đã ghi nhưng phản hồi bị mất

Để cả bài nhất quán, ta dùng các dữ kiện **giả định cho thực hành**, không phải dữ liệu từ hệ thống thật:

| Dữ kiện | Giá trị |
| --- | --- |
| Tài khoản đang đăng nhập | `account-A` |
| Ghi chú cần sửa | `note-17` |
| Revision server trước thao tác | `4` |
| Local revision được lưu trên máy | `7` |
| Lệnh chỉnh sửa | `R1` |
| Loại thao tác | `SET_CONTENT` |
| Nội dung mới minh họa | `"Ôn tập Kotlin Flow"` |
| Server revision sau khi áp dụng R1 | `5` |
| Hành vi mạng | Server commit, nhưng ACK/HTTP response bị mất |
| Trạng thái outbox sau lần gửi đầu | `R1 vẫn PENDING` vì chưa có ACK được xác thực |

Timeline:

~~~text
09:00  Người học nhấn Lưu note-17.
       Room transaction: lưu localRevision=7, enqueue R1.
       UI: "Đã lưu trên thiết bị, chờ đồng bộ".

09:01  WorkManager gửi POST command R1.
       Server kiểm tra account-A + R1:
         - chưa thấy R1;
         - baseServerRevision=4 đúng;
         - cập nhật note-17 lên revision 5;
         - lưu receipt cho R1;
         - COMMIT cả ghi chú và receipt.

09:01+ Server gửi HTTP 200 + receipt, nhưng kết nối bị ngắt.
       Client nhận IOException / timeout; KHÔNG nhận ACK.
       Room vẫn giữ R1=PENDING, ghi chú localRevision=7.

09:03  WorkManager chạy lại, gửi NGUYÊN R1.
       Server tìm receipt của account-A + R1.
       Trả lại kết quả đã commit: APPLIED, serverRevision=5.
       KHÔNG sửa ghi chú lần thứ hai.

09:03+ Client nhận receipt phù hợp.
       Room transaction: xác nhận R1, bỏ khỏi outbox;
       chỉ đánh dấu bản ghi đã đồng bộ nếu localRevision
       vẫn là revision 7 đã gửi.
       UI: "Đã đồng bộ" nếu không có sửa mới.
~~~

**Số request HTTP có thể là 2; số lần áp dụng thay đổi ở server phải là 1.** Đó là mục tiêu của thiết kế. Client không có cách biết server đã commit ở 09:01 chỉ dựa vào một timeout; nó cần một **giao thức retry an toàn**.

~~~mermaid
sequenceDiagram
    participant U as Compose UI
    participant D as Room / Outbox
    participant W as WorkManager
    participant S as API + DB server

    U->>D: Save note-17 + enqueue R1
    D-->>U: Flow: localRevision 7, pending
    W->>D: Lấy lệnh R1
    W->>S: POST R1, cùng idempotency key
    S->>S: Commit note revision 5 + receipt R1
    S--xW: HTTP 200/ACK bị mất
    W->>D: Giữ R1 PENDING, retry sau
    W->>D: Đọc lại R1 không thay payload
    W->>S: POST lại R1 (cùng key + body)
    S->>S: Tìm receipt, không áp dụng lại
    S-->>W: Receipt R1, revision 5
    W->>D: ACK R1 có kiểm tra local revision
    D-->>U: Flow: đồng bộ nếu không còn dirty
~~~

## 3. Phản hồi bị mất không cho biết server đã làm hay chưa

Giả sử WorkManager gọi Retrofit và nhận `IOException`. Có ít nhất ba khả năng:

| Diễn biến phía server | Client quan sát | Nếu retry đúng R1 |
| --- | --- | --- |
| Request chưa tới server | Timeout/IO error | Server nhận R1 lần đầu, áp dụng một lần |
| Request tới nhưng transaction server rollback | Timeout/IO error | Server nhận R1 lần sau, áp dụng một lần |
| **Server commit cả note và receipt nhưng ACK mất** | **Cùng timeout/IO error** | Server thấy receipt, trả kết quả cũ, **không áp dụng lại** |

Từ góc nhìn client, ba trường hợp có thể **không phân biệt được**. Chúng tạo nên **ambiguous outcome**: lệnh đã được yêu cầu nhưng kết quả cuối chưa được quan sát.

**Không nên:**

~~~kotlin
// PHẢN VÍ DỤ: một lần retry của cùng hành động
// lại sinh operationId khác.
catch (error: IOException) {
    val retry = oldCommand.copy(
        operationId = randomNewId() // R1 -> R2: SAI
    )
    upload(retry)
}
~~~

Nếu R1 đã commit, gửi R2 có thể được hiểu là **một hành động mới** và áp dụng thêm lần nữa. Với một lệnh chỉ “gán content” thì kết quả text có thể giống nhau, nhưng version, audit log, quota, notification hoặc side effect khác vẫn có thể bị nhân đôi.

**Cần làm:** giữ R1 bền vững trong outbox, gửi lại **cùng định danh lệnh và cùng payload**, để server dựa vào receipt nhận diện retry.

## 4. Ba khái niệm: retry, idempotency và ACK

### Retry (gửi lại)

Mạng di động có thể chập chờn; WorkManager có thể gọi lại `doWork()` sau lỗi hoặc khi tiến trình bị kết thúc. Vì thế, hệ thống phải chấp nhận **một lệnh được truyền nhiều lần**.

### Idempotency (tính an toàn khi gọi lặp)

Với lệnh có idempotency key `R1`, **nhiều lần gửi cùng lệnh** được server xử lý như **một yêu cầu logic**. Server lưu một receipt hoặc dấu vết kết quả để nhận biết lệnh đã xử lý.

- Lần đầu: `(account-A, R1)` chưa có → kiểm tra tiền điều kiện → áp dụng thay đổi → lưu receipt → commit.
- Lần hai: `(account-A, R1)` đã có → kiểm tra payload trùng → trả lại receipt → **không áp dụng**.
- Một lệnh khác `R2`: đó là một hành động logic mới; được xem xét riêng, không được giả nhận là retry của R1.

“Gán cùng nội dung hai lần” không bảo đảm toàn bộ hệ thống an toàn với retry: một operation còn có thể cập nhật revision, số lần thao tác và phát event. **Idempotency phải bao phủ các side effect thuộc hợp đồng nghiệp vụ**, không chỉ một câu SQL cập nhật nội dung.

### ACK / receipt (xác nhận)

Receipt là bằng chứng server đã xử lý **lệnh có định danh xác định**. Ví dụ:

~~~json
{
  "operationId": "R1",
  "noteId": "note-17",
  "outcome": "APPLIED",
  "appliedServerRevision": 5
}
~~~

Client chỉ được ACK R1 trong Room khi đã **nhận và xác minh** kết quả tương ứng với đúng lệnh và đúng tài khoản. Không ACK chỉ vì:

- request đã được enqueue vào WorkManager;
- thư viện HTTP bắt đầu gửi bytes;
- kết nối báo đã chuyển request;
- một retry timer kết thúc;
- một status code được suy luận từ exception message;
- server trả receipt của **một operation khác**.

Khi cần đối chiếu an toàn hơn, receipt có thể chứa request digest hoặc opaque command reference đã được server lưu, để client so đúng operation/payload đã gửi. Không log token hoặc nội dung ghi chú để xác minh.

## 5. At-least-once delivery không đồng nghĩa at-most-once effect

Đây là điểm rất quan trọng khi nói về WorkManager và giao thức HTTP:

| Khái niệm | Mục tiêu | Cơ chế |
| --- | --- | --- |
| **At-least-once attempt/delivery** | Có thể thử gửi lại lệnh chưa được xác nhận | Outbox bền vững, WorkManager retry, recovery |
| **At-most-once business effect** | Cùng key R1 không bị áp dụng hai lần | Server dedup/receipt cùng transaction với mutation |
| **Effectively-once outcome** | Người dùng nhận một kết quả nghiệp vụ duy nhất dù request được gửi lại | Kết hợp hai cơ chế trên, với giả định về retention, server atomicity và availability |
| **Exactly-once network delivery** | Chỉ có đúng một lần truyền HTTP | **Không thể dựa vào điều này** khi có response loss/retry |

Khi tài liệu thiết kế nói “exactly-once” cho đồng bộ HTTP, cần hỏi: **chính xác một lần ở tầng nào và theo giả định gì?** Giao thức trên hướng tới **một tác động nghiệp vụ** cho một operation, không hứa rằng request chỉ chạy một lần trên dây.

**Giả định bắt buộc:** Server và client phải thống nhất phạm vi, thời gian lưu receipt, cùng payload và cách xử lý lệnh trùng. Nếu receipt bị xóa sau 24 giờ nhưng thiết bị offline hai tuần rồi retry R1, server có thể quên R1; dedup không còn được bảo đảm trừ khi có cơ chế xác minh khác.

## 6. Hợp đồng API cho lệnh R1

Để minh họa, sử dụng một endpoint nhận **command** thay vì gửi cả danh sách ghi chú mà không có định danh thao tác.

~~~http
POST /v1/note-commands
Authorization: Bearer <test-token>
Idempotency-Key: R1
Content-Type: application/json

{
  "operationId": "R1",
  "noteId": "note-17",
  "kind": "SET_CONTENT",
  "expectedServerRevision": 4,
  "targetLocalRevision": 7,
  "content": "Ôn tập Kotlin Flow"
}
~~~

Đây là **request minh họa**, không phải API thật. `<test-token>` chỉ là placeholder; **không ghi token thực hoặc body ghi chú vào Logcat, crash report hoặc tài liệu test công khai**. Trong sản phẩm thật, idempotency key nên là định danh đủ duy nhất, ví dụ UUID ngẫu nhiên cho mỗi thao tác mới; tên ngắn `R1` được dùng để học dễ hơn.

Phản hồi sau lần xử lý đầu và lần retry cùng R1:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "R1",
  "noteId": "note-17",
  "outcome": "APPLIED",
  "appliedServerRevision": 5
}
~~~

**Lưu ý khi replay:** Receipt có thể phản ánh **revision 5 do R1 tạo**, không nhất thiết là revision **hiện tại** nếu có người khác đã sửa note sau đó. Vì vậy client không được lấy response replay làm cớ ghi đè dữ liệu local mới hơn; hãy reconcile/pull theo revision sau ACK nếu cần.

### Phạm vi định danh không phải toàn cầu không ngữ cảnh

Một backend nên xác định idempotency theo cặp/triple như:

~~~text
(accountId, operationId)
hoặc
(tenantId, authenticatedPrincipal, operationId)
~~~

Không chỉ dùng chuỗi `R1` trên toàn hệ thống mà bỏ qua tài khoản, vì hai tài khoản có thể vô tình cùng tạo ID, và kết quả của người dùng này không được tiết lộ cho người dùng khác.

**Token xác thực có thể được refresh khi retry**, nhưng `operationId` và payload có ý nghĩa nghiệp vụ vẫn phải giống nhau. Server scope dedup theo **principal đã xác thực**, không dựa vào chuỗi bearer token (có thể thay đổi giữa các lần gửi). Nếu một request có cùng key nhưng đổi tài khoản, nó không được nhận receipt của tài khoản cũ.

### R1 và R2 phải phân biệt dứt khoát

- Người dùng **nhấn Lưu một lần**: tạo `R1` và giữ nó tới khi có kết quả cuối.
- Network lỗi: gửi lại **`R1`**, không tạo `R2`.
- Người dùng **sửa nội dung lần nữa** sau đó: đây là thao tác mới `R2` với payload/revision riêng.
- Server thấy `R1` với **body khác**: trả lỗi *idempotency key reuse with different payload*, không áp dụng như lệnh mới.

## 7. Bất biến của payload: giữ cùng command bytes qua retry

Outbox không nên chỉ chứa một `operationId` rồi mỗi lần retry lại dựng body từ **nội dung ghi chú hiện tại**. Giả sử:

~~~text
R1 tạo lúc localRevision=7:
  content = "Ôn tập Kotlin Flow"

Người học sửa tiếp thành localRevision=8:
  content = "Ôn tập Kotlin Flow và Room"

Worker retry R1:
  Nếu đọc notes.content mới nhất -> R1 đổi body!
  Server không thể dùng receipt của R1 một cách an toàn.
~~~

**Hai cách tổ chức hợp lệ, phải chọn rõ:**

1. **Immutable command snapshot:** outbox R1 lưu nội dung/payload dự kiến, base server revision, target local revision và operation ID. Retry giữ cùng payload. **Đây là cách bài học dùng.**
2. **Coalescing/snapshot mới nhất:** khi người dùng sửa tiếp, data layer có chính sách hủy/thay operation cũ *trước khi gửi*, tạo key mới cho snapshot mới. Nhưng **không được sửa nội dung R1 sau khi đã có khả năng server nhận nó**. Nếu R1 có thể đã commit, phải reconcile R1 trước khi xử lý snapshot mới.

### Digest để ngăn tái sử dụng key với body khác

Server có thể lưu **dấu băm** của payload chuẩn hóa (ví dụ SHA-256) bên cạnh receipt. Khi nhận lại `(account-A, R1)`:

- Digest trùng → đây là retry của cùng command, trả receipt.
- Digest khác → từ chối với lỗi **key đã được dùng cho payload khác**, không áp dụng thay đổi mới.

Digest không thay thế xác thực/ủy quyền, không nên coi nó là bằng chứng người gửi có quyền, và không đưa digest/ID nhạy cảm vào telemetry nếu không có mục đích được phép. Hai bên phải thống nhất cách canonicalize request: thứ tự JSON fields, whitespace và chuỗi Unicode có thể ảnh hưởng đến băm nếu tính trên bytes khác nhau. Cách đơn giản nhất ở client là **lưu đúng payload đã serialize để gửi lại cùng bytes**, còn server dùng phép kiểm digest/canonical payload theo hợp đồng của API.

## 8. State machine của lệnh trong outbox

Đối với ca R1, có thể thiết kế trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Save local + enqueue R1
    PENDING --> PENDING: timeout / HTTP 5xx / retry
    PENDING --> ACKNOWLEDGED: server receipt hợp lệ
    PENDING --> NEEDS_USER_ACTION: 401/409 tùy hợp đồng
    NEEDS_USER_ACTION --> PENDING: người dùng giải quyết, command được tiếp tục theo policy
    ACKNOWLEDGED --> [*]: xóa outbox hoặc lưu audit có giới hạn
~~~

Từ góc độ dữ liệu:

| State | Có lệnh trong Room? | UI có được coi là synced? | Được retry tự động? |
| --- | --- | --- | --- |
| `PENDING` trước lần gửi | Có | Không | Có nếu đủ điều kiện |
| `PENDING` sau timeout/ACK mất | **Có** | **Không** | Có, **cùng R1** |
| `PENDING` sau HTTP 5xx/429 | Có | Không | Theo backoff/Retry-After |
| `NEEDS_USER_ACTION` vì auth/conflict | Có | Không | Không retry mù; cần xử lý |
| `ACKNOWLEDGED` sau receipt hợp lệ | Có thể xóa sau khi cập nhật state | Có **nếu local revision được ACK vẫn là mới nhất** | Không gửi lại R1 |

Để bài dễ theo dõi, ta **không persist trạng thái IN_FLIGHT**. Worker đọc hàng `PENDING` và thử gửi. Nếu tiến trình bị giết giữa chừng, hàng vẫn `PENDING` nên lần tới có thể retry. Nếu hệ thống thực cần tránh hai worker đồng thời lấy cùng hàng, có thể bổ sung **lease có hạn và cơ chế thu hồi sau crash**; không tạo `IN_FLIGHT` vĩnh viễn vì lệnh có thể mắc kẹt.

**ACKNOWLEDGED** trong sơ đồ là **trạng thái logic**. Trong triển khai tối giản, một transaction xóa hàng R1 khỏi outbox sau khi xác nhận hợp lệ, thay vì giữ row có state ACKED mãi mãi. Sản phẩm có yêu cầu audit có thể lưu một receipt record đã giảm dữ liệu nhạy cảm, với chính sách retention.

## 9. Room Entity: nội dung ghi chú và lệnh R1 bền vững

Đặt dữ liệu vào hai bảng trong Room: **notes** là nguồn đọc của giao diện, **note_outbox** lưu thao tác chưa được server xác nhận.

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val accountId: String,
    val content: String,
    val localRevision: Long,
    val syncedLocalRevision: Long,
    val serverRevision: Long?
)

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(value = ["noteId"]),
        Index(value = ["state", "createdAtMillis"])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val commandKind: String,
    val payloadJson: String,
    val payloadSha256: String,
    val expectedServerRevision: Long?,
    val targetLocalRevision: Long,
    val state: String, // "PENDING" hoặc "NEEDS_USER_ACTION"
    val attemptCount: Int,
    val createdAtMillis: Long
)
~~~

**Ý nghĩa các trường quan trọng:**

- `localRevision` tăng mỗi khi người học Save một thay đổi mới. Ở ca R1, giá trị là `7`.
- `syncedLocalRevision` là revision cục bộ mới nhất đã được xác nhận, ví dụ `6` trước khi R1 hoàn tất. UI có thể xem `localRevision > syncedLocalRevision` là *còn thay đổi local chưa sync*.
- `serverRevision` ghi revision server liên quan tới bản local đã đồng bộ gần nhất, ví dụ `4` trước R1.
- `payloadJson` chứa **snapshot bất biến** của command R1, được giữ nguyên qua retry. Nội dung này là **dữ liệu riêng tư**: không log, không đặt vào cache hay WorkManager InputData.
- `payloadSha256` dùng so sánh payload nhất quán; không phải chứng thực và không phải khóa bảo mật.
- `state` phân biệt pending/retry và cần hành động người dùng. Bản production có thể dùng enum + TypeConverter, state machine/validation và metadata thời gian retry.
- `accountId` giúp gắn lệnh với đúng phiên đăng nhập; không gửi R1 của account-A với credential của account-B.

Với sản phẩm thật, schema phải có các index/foreign keys cần thiết, quy tắc xác thực account và có thể thêm local revision vào bảng outbox. **Đừng tự động xóa cả outbox khi logout hoặc nâng cấp schema** nếu sản phẩm còn phải giữ những thay đổi chưa được server nhận; cần chính sách quyền riêng tư/tài khoản rõ ràng.

### DAO và đường quan sát cục bộ

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes WHERE id = :noteId AND accountId = :accountId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes WHERE id = :noteId AND accountId = :accountId LIMIT 1"
    )
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Update
    suspend fun update(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET syncedLocalRevision = :revision,
            serverRevision = :serverRevision
        WHERE id = :noteId
          AND accountId = :accountId
          AND localRevision = :revision
          AND syncedLocalRevision <= :revision
        """
    )
    suspend fun confirmIfCurrent(
        accountId: String,
        noteId: String,
        revision: Long,
        serverRevision: Long
    ): Int
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun enqueue(command: OutboxCommandEntity)

    @Query(
        """
        SELECT * FROM note_outbox
        WHERE accountId = :accountId
          AND state = 'PENDING'
        ORDER BY createdAtMillis, operationId
        LIMIT 1
        """
    )
    suspend fun nextPending(accountId: String): OutboxCommandEntity?

    @Query(
        "SELECT * FROM note_outbox WHERE operationId = :id LIMIT 1"
    )
    suspend fun find(id: String): OutboxCommandEntity?

    @Query(
        "DELETE FROM note_outbox WHERE operationId = :id"
    )
    suspend fun deleteById(id: String): Int

    @Query(
        """
        UPDATE note_outbox
        SET attemptCount = attemptCount + 1
        WHERE operationId = :id AND state = 'PENDING'
        """
    )
    suspend fun recordAttempt(id: String): Int

    @Query(
        """
        UPDATE note_outbox SET state = 'NEEDS_USER_ACTION'
        WHERE operationId = :id
        """
    )
    suspend fun markNeedsAction(id: String): Int

    @Query(
        "SELECT COUNT(*) FROM note_outbox WHERE accountId = :accountId"
    )
    fun observeOutstandingCount(accountId: String): Flow<Int>
}
~~~

**Lưu ý về bất biến:** `OutboxDao.find(id)` trong ví dụ trả bản ghi theo operation ID giả định **ID toàn ứng dụng là duy nhất**; khi ứng dụng có nhiều tài khoản, thao tác bên ngoài phải luôn kiểm tra `row.accountId` với tài khoản đang được phép xử lý. Thiết kế production có thể dùng khóa chính kép `(accountId, operationId)` hoặc truy vấn có cả accountId để tránh lộ dữ liệu chéo tài khoản.

Các đường đọc có `Flow` giúp màn Compose phản ánh việc chỉnh sửa và ACK sau commit Room, không phụ thuộc trực tiếp response HTTP.

Database của ví dụ liên kết hai Entity và DAO trong cùng một Room instance để có thể dùng `withTransaction` cho cả hai bảng:

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxCommandEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
    abstract fun outboxDao(): OutboxDao
}
~~~

`version = 1` ở đây dành cho **database mẫu mới**. Với ứng dụng đã phát hành, phải tăng version và viết Room migration để bảo toàn notes/outbox; không hạ version hoặc bật destructive fallback khi có lệnh R1 chưa được ACK.

## 10. Transaction cục bộ: lưu ghi chú và enqueue R1 cùng lúc

Một lệnh mới R1 phải được tạo **một lần cho hành động Save**, không phải mỗi lần Worker retry. Trong transaction, cập nhật nội dung ghi chú và chèn operation vào outbox.

~~~kotlin
import androidx.room.withTransaction

class NotebookCommandsRepository(
    private val db: NotebookDatabase,
    private val notesDao: NotesDao,
    private val outboxDao: OutboxDao,
    private val newOperationId: () -> String,
    private val nowMillis: () -> Long,
    private val encodeCommand: (SetContentCommand) -> String,
    private val sha256: (String) -> String
) {
    suspend fun saveContent(
        accountId: String,
        noteId: String,
        newContent: String
    ): String {
        val operationId = newOperationId()

        db.withTransaction {
            val old = checkNotNull(
                notesDao.find(accountId, noteId)
            )
            val newRevision = old.localRevision + 1

            val command = SetContentCommand(
                operationId = operationId,
                noteId = noteId,
                kind = "SET_CONTENT",
                expectedServerRevision = old.serverRevision,
                targetLocalRevision = newRevision,
                content = newContent
            )

            val json = encodeCommand(command)
            val digest = sha256(json)

            notesDao.update(
                old.copy(
                    content = newContent,
                    localRevision = newRevision
                )
            )
            outboxDao.enqueue(
                OutboxCommandEntity(
                    operationId = operationId,
                    accountId = accountId,
                    noteId = noteId,
                    commandKind = command.kind,
                    payloadJson = json,
                    payloadSha256 = digest,
                    expectedServerRevision =
                        command.expectedServerRevision,
                    targetLocalRevision =
                        command.targetLocalRevision,
                    state = "PENDING",
                    attemptCount = 0,
                    createdAtMillis = nowMillis()
                )
            )
        }
        return operationId
    }
}

data class SetContentCommand(
    val operationId: String,
    val noteId: String,
    val kind: String,
    val expectedServerRevision: Long?,
    val targetLocalRevision: Long,
    val content: String
)
~~~

`NotebookDatabase` phải được định nghĩa với cả `NoteEntity` và `OutboxCommandEntity`, hai DAO tương ứng và cấu hình Room thích hợp. `encodeCommand` là serializer ổn định (chẳng hạn kotlinx.serialization/Moshi) do tầng khởi tạo cung cấp; `sha256` là hàm tính digest của payload đã serialize. Đây là các dependency minh họa, **không phải các API Room có sẵn**.

Sau commit:

~~~text
notes(note-17):
  content = "Ôn tập Kotlin Flow"
  localRevision = 7
  syncedLocalRevision = 6
  serverRevision = 4

note_outbox:
  operationId = "R1"
  noteId = "note-17"
  expectedServerRevision = 4
  targetLocalRevision = 7
  payloadJson = snapshot bất biến của R1
  state = "PENDING"
~~~

Nếu ghi `notes` thành công nhưng chèn outbox thất bại trong **cùng transaction**, Room rollback cả hai. Không báo “Đã lưu trên thiết bị” trước khi transaction thành công. Nếu lưu xong nhưng app bị tắt **trước khi enqueue WorkManager**, outbox R1 vẫn tồn tại để khởi động lại có thể rà soát và lập lịch gửi bù.

### Đừng đưa payload vào WorkManager Data

`WorkManager.Data` là nơi chứa tham số nhỏ với giới hạn kích thước, không phải kho lưu nội dung ghi chú. Worker nên đọc row `R1` từ Room qua Repository theo account/session thích hợp. Nếu truyền trực tiếp payload vào WorkRequest, lần retry có thể dùng body khác với dữ liệu Room, khó triển khai bảo vệ quyền riêng tư và không có nguồn sự thật bền vững duy nhất.

## 11. Server phải xử lý lệnh trùng cùng giao dịch với dữ liệu

Đây là **nửa quan trọng nhất của bài**. Client có thể gửi đúng R1 hai lần, nhưng nếu server chỉ kiểm tra “R1 đã xử lý chưa?” trong bộ nhớ một process, sau khi process crash hoặc khi request vào hai server instances, kết quả vẫn có thể bị áp dụng lặp.

Server cần một **receipt table bền vững** với ràng buộc duy nhất trên phạm vi nhận dạng lệnh, ví dụ:

~~~sql
-- SQL minh họa ý tưởng relational database trên server.
CREATE TABLE command_receipts (
    account_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    outcome TEXT NOT NULL,
    applied_revision BIGINT,
    PRIMARY KEY (account_id, operation_id)
);
~~~

Bản ghi `command_receipts` nên được commit **trong cùng transaction** với việc thay đổi ghi chú và các side effect cần bao phủ. Một thiết kế server có thể xử lý R1 theo trình tự:

~~~text
BEGIN DATABASE TRANSACTION

1. Xác thực user/tenant và kiểm tra quyền sửa note-17.
2. Kiểm tra / giành quyền xử lý key (account-A, R1)
   bằng UNIQUE constraint và lock/transaction isolation.
3. Nếu receipt đã commit:
     a. So request_digest:
        - khác -> KEY_REUSED_WITH_DIFFERENT_PAYLOAD, không áp dụng;
        - giống -> trả receipt đã lưu, không sửa note.
4. Nếu key chưa xử lý:
     a. Kiểm tra expectedServerRevision = 4.
     b. Cập nhật note-17 từ serverRevision 4 lên 5.
     c. Lưu receipt R1: APPLIED, appliedRevision 5.
     d. Commit cả note và receipt nguyên tử.

COMMIT

5. Chỉ sau commit, xây HTTP response từ receipt.
~~~

**Bắt buộc làm đúng cạnh tranh:** Nếu hai bản R1 đến **đồng thời**, thao tác kiểm tra và giành key phải được bảo vệ bằng database unique constraint/lock phù hợp. Không dùng:

~~~text
if (!inMemorySet.contains("R1")) {
    updateNote();           // Sai khi hai instance cùng chạy.
    inMemorySet.add("R1");
}
~~~

Cũng không đủ nếu server ghi note trước, rồi **lưu receipt trong transaction thứ hai**. Server có thể crash giữa hai bước; lần retry không tìm thấy receipt và áp dụng lại.

### Lưu kết quả, không chỉ cờ “đã thấy”

Một receipt tốt cần đủ thông tin để trả **cùng kết quả logic** khi replay:

~~~json
{
  "operationId": "R1",
  "outcome": "APPLIED",
  "noteId": "note-17",
  "appliedServerRevision": 5
}
~~~

Nếu chỉ lưu một boolean `processed=true` mà không lưu revision/kết quả, lần retry rất khó cung cấp ACK đúng. Khi có response chứa dữ liệu cá nhân, receipt storage phải có chính sách bảo vệ và lưu những trường tối thiểu; không phải giữ nguyên toàn bộ nội dung ghi chú trong log.

### Bên cạnh database còn có side effect khác

Nếu một command còn tạo thông báo, email hoặc event ra hệ thống khác, **transaction database không tự làm atomically mọi HTTP call bên ngoài**. Khi cần at-most-once business effect mở rộng, server có thể cần **transactional outbox**, event ID ổn định và consumer dedup; không gửi email không idempotent từ giữa transaction rồi cho rằng receipt đã che tất cả.

### Thời gian giữ receipt phải phù hợp retry thực tế

Một thiết bị có thể offline nhiều ngày. Nếu server xóa receipt trước khi client nhận ACK, **R1 được gửi lại sau thời hạn đó có nguy cơ được áp dụng như lệnh mới**. Để bảo đảm tác động một lần cần chính sách retention >= thời gian replay tối đa, một cơ chế tra cứu trạng thái lệnh bền vững, hoặc quy tắc domain bảo đảm không thể áp dụng lại. Không quảng cáo “exactly once mãi mãi” nếu idempotency store có TTL ngắn.

## 12. Retrofit: gửi lại cùng payload đã lưu của R1

Lớp HTTP không được tự tạo `operationId` mỗi khi gửi request. Nó nhận command đã được lưu trong Room và chuyển nguyên payload tới API. Bản minh họa dùng `RequestBody` để làm rõ payload **được lấy từ `OutboxCommandEntity.payloadJson`**, không phải một DTO vừa được dựng lại từ ghi chú hiện tại.

~~~kotlin
import okhttp3.RequestBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

data class CommandReceiptDto(
    val operationId: String,
    val noteId: String,
    val outcome: String,
    val appliedServerRevision: Long
)

interface NoteCommandsApi {
    @POST("v1/note-commands")
    suspend fun submit(
        @Header("Idempotency-Key") operationId: String,
        @Body body: RequestBody
    ): Response<CommandReceiptDto>
}
~~~

Hàm gửi:

~~~kotlin
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody

suspend fun sendStoredCommand(
    api: NoteCommandsApi,
    command: OutboxCommandEntity
): Response<CommandReceiptDto> {
    val bytes = command.payloadJson.toRequestBody(
        "application/json; charset=utf-8".toMediaType()
    )
    return api.submit(
        operationId = command.operationId,
        body = bytes
    )
}
~~~

**Hai tình huống hoàn toàn khác nhau:**

- **Retry R1:** đọc lại đúng `payloadJson`, giữ `operationId = R1`, `expectedServerRevision = 4`, `targetLocalRevision = 7`.
- **Thao tác mới R2:** người học sửa ghi chú lần nữa; Repository ghi revision mới và tạo một **lệnh mới**. R2 không được dùng ID R1.

Token xác thực có thể được refresh giữa hai lần gửi, nhưng **dữ liệu định danh nghiệp vụ và payload R1 phải bất biến**. Backend nên scope receipt theo principal/tài khoản đã xác thực, không dùng chính giá trị bearer token như định danh duy nhất của lệnh.

### Hợp đồng phải rõ giữa client và server

1. Nếu `Idempotency-Key` có trong header và `operationId` trong JSON, chúng phải **khớp**, nếu không server từ chối.
2. Response 2xx phải chứa receipt tương ứng đúng `operationId`, `noteId` và kết quả nghiệp vụ, không chỉ một chuỗi “OK”.
3. Replay cùng key/payload trả **cùng kết quả logic**, không bắt đầu một mutation mới.
4. Replay cùng key nhưng payload khác phải bị từ chối, không âm thầm chuyển thành “lệnh mới”.
5. Nếu server có API hỏi trạng thái command, ví dụ `GET /commands/{operationId}`, endpoint đó cũng cần xác thực, phân vùng tài khoản và quy tắc hết hạn receipt.
6. Nếu server lưu receipt có TTL, client cần biết giới hạn đó; sau khi quá hạn **không retry mù** khi trạng thái commit vẫn không chắc chắn.

## 13. Xác nhận R1 có điều kiện trong Room

Sau khi client nhận receipt của R1, cần hoàn thành **một transaction ACK**:

1. Kiểm receipt đúng `R1`, `note-17` và outcome `APPLIED`.
2. Kiểm trong outbox vẫn có R1 với cùng account, digest và `targetLocalRevision = 7`.
3. Nếu ghi chú **hiện vẫn ở local revision 7**, cập nhật `syncedLocalRevision = 7` và server revision đã xác nhận.
4. Nếu người dùng **đã sửa thành local revision 8**, không đánh dấu revision 8 là synced; vẫn có thể ghi nhận đã ACK **riêng R1**.
5. Xóa hàng R1 khỏi outbox **cùng transaction** với thông tin ACK.

~~~kotlin
import androidx.room.withTransaction

class CommandAcknowledger(
    private val db: NotebookDatabase,
    private val notesDao: NotesDao,
    private val outboxDao: OutboxDao
) {
    suspend fun acknowledge(
        sent: OutboxCommandEntity,
        receipt: CommandReceiptDto
    ) {
        require(receipt.operationId == sent.operationId)
        require(receipt.noteId == sent.noteId)
        require(receipt.outcome == "APPLIED")
        require(receipt.appliedServerRevision > 0)

        db.withTransaction {
            val stored = outboxDao.find(sent.operationId)
                ?: return@withTransaction

            check(stored.accountId == sent.accountId)
            check(stored.payloadSha256 == sent.payloadSha256)
            check(
                stored.targetLocalRevision ==
                    sent.targetLocalRevision
            )

            // Chỉ đồng bộ note nếu bản hiện tại VẪN là
            // revision R1 đã gửi, không ghi đè R2.
            notesDao.confirmIfCurrent(
                accountId = sent.accountId,
                noteId = sent.noteId,
                revision = sent.targetLocalRevision,
                serverRevision = receipt.appliedServerRevision
            )

            // Xóa đúng lệnh đã có receipt hợp lệ.
            outboxDao.deleteById(sent.operationId)
        }
    }
}
~~~

Trong mã trên, `NotebookDatabase` được tạo với hai DAO ở mục 9. `confirmIfCurrent` là câu `UPDATE ... WHERE localRevision = :revision`: nếu note đã tăng revision thành 8, kết quả UPDATE bằng 0 và nội dung mới vẫn **pending**. Đây là lớp bảo vệ trước lỗi ACK tới trễ.

**Giới hạn cần bổ sung ở production:** Nếu R2 còn chờ, server revision đã xác nhận bởi R1 cần được lưu và dùng trong chính sách **rebase/đường đi revision của R2**. Đoạn trên không cập nhật `serverRevision` của note khi local revision đã là 8, nhằm tránh hiểu sai bản local revision 8 đã được server xác nhận. Một triển khai đầy đủ có thể lưu metadata ACK theo từng operation, đồng thời quyết định base revision hợp lệ cho lệnh mới.

Ngoài ra, cần bảo đảm rằng việc ACK một receipt cũ không làm **lùi** server revision đã biết. Với nhiều lệnh đồng thời, nên lưu thứ tự/quan hệ phụ thuộc hoặc đảm bảo mỗi note được xử lý tuần tự.

## 14. Phân loại lỗi trước khi retry

Tầng đồng bộ không nên coi mọi HTTP code là một lý do để thử lại vô hạn.

| Tình huống | Kết quả R1 chắc chắn chưa commit? | Cách xử lý |
| --- | --- | --- |
| Không có kết nối | Không thể kết luận cho một lần gửi đã bắt đầu | Giữ R1, đợi điều kiện mạng |
| Socket reset sau upload | **Không** | Retry **R1** với cùng key/body |
| Timeout chờ response | **Không** | Retry R1, dùng receipt để dedup |
| HTTP 408/429 | Phụ thuộc hợp đồng | Backoff, xét `Retry-After` |
| HTTP 500–599 | Không chắc đã commit | Retry R1 an toàn nhờ idempotency |
| HTTP 401 | Không tự retry vô hạn cùng token hỏng | Xác thực lại đúng account; giữ R1 |
| HTTP 403 | Quyền bị từ chối | Giữ dữ liệu local, dừng để xử lý quyền |
| HTTP 409 (revision conflict) | Cần kiểm tra server state | Giữ R1, xử lý conflict theo contract |
| HTTP 409 (key reuse khác payload) | Vi phạm bất biến retry | Block, điều tra client/serializer |
| HTTP 422 | Payload không hợp lệ | Dừng và xử lý dữ liệu, không tạo key mới |
| HTTP 2xx + receipt hợp lệ | Có xác nhận R1 | Room ACK transaction rồi bỏ R1 |
| HTTP 2xx thiếu/sai receipt | Chưa có bằng chứng theo hợp đồng | Không xóa R1; reconcile |
| Room ACK transaction lỗi | Server có thể đã commit | R1 còn trong DB, retry R1 |

**Một status 409 không đủ để biết nguyên nhân.** Server cần mã lỗi nghiệp vụ rõ ràng như `REVISION_CONFLICT` hoặc `IDEMPOTENCY_KEY_REUSED`, client phân loại bằng schema đã xác minh nhưng không log nguyên error body chứa dữ liệu riêng tư.

### Khung SyncEngine cho một lệnh

~~~kotlin
import java.io.IOException

enum class AttemptResult {
    NO_PENDING,
    ACKNOWLEDGED_ONE,
    RETRY_LATER,
    NEEDS_USER_ACTION
}

class SyncCommandEngine(
    private val outboxDao: OutboxDao,
    private val api: NoteCommandsApi,
    private val acknowledger: CommandAcknowledger
) {
    suspend fun attemptOne(accountId: String): AttemptResult {
        val command = outboxDao.nextPending(accountId)
            ?: return AttemptResult.NO_PENDING

        outboxDao.recordAttempt(command.operationId)

        val response = try {
            sendStoredCommand(api, command)
        } catch (_: IOException) {
            // Có thể server đã commit! KHÔNG xóa R1.
            return AttemptResult.RETRY_LATER
        }

        if (response.isSuccessful) {
            val receipt = response.body()
                ?: return AttemptResult.RETRY_LATER

            if (
                receipt.operationId != command.operationId ||
                receipt.noteId != command.noteId ||
                receipt.outcome != "APPLIED" ||
                receipt.appliedServerRevision <= 0
            ) {
                // Không xác minh được ACK.
                return AttemptResult.NEEDS_USER_ACTION
            }

            acknowledger.acknowledge(command, receipt)
            return AttemptResult.ACKNOWLEDGED_ONE
        }

        return when (response.code()) {
            401, 403, 409, 422 -> {
                // Bản thật cần phân loại lỗi nghiệp vụ chi tiết,
                // persist trạng thái cần xử lý để UX biết.
                outboxDao.markNeedsAction(command.operationId)
                AttemptResult.NEEDS_USER_ACTION
            }
            408, 429, in 500..599 ->
                AttemptResult.RETRY_LATER
            else ->
                AttemptResult.NEEDS_USER_ACTION
        }
    }
}
~~~

**Mã này là khung minh họa, không phải toàn bộ engine production.** Những nhánh trả `NEEDS_USER_ACTION` vì response body bất thường hoặc status khác cần **persist** trạng thái và lý do an toàn vào Room; nếu không, R1 sẽ tiếp tục PENDING và có thể được lấy lại ngoài ý muốn. Ứng dụng thực cũng cần xử lý lỗi DAO, kiểm soát account, retry limit, concurrency, TTL receipt, backoff và worker scheduling.

Quan trọng: `IOException` từ Retrofit có thể được ném **sau server commit**; client **giữ R1**. Nếu Room ACK lỗi sau khi nhận 200, transaction rollback nên outbox vẫn có R1 và có thể retry.

## 15. WorkManager giúp retry, không bảo đảm exactly-once

WorkManager có thể retry theo điều kiện mạng, backoff và tồn tại qua process restart theo hợp đồng của Android. Nó **không tự dedup nghiệp vụ trên server**; server vẫn cần receipt table.

Một scheduler minh họa:

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class SyncScheduler(private val workManager: WorkManager) {
    fun requestSync(accountId: String) {
        val request = OneTimeWorkRequestBuilder<CommandsWorker>()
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

        workManager.enqueueUniqueWork(
            "sync-commands-$accountId",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

Tên work trong code minh họa được scope theo account để hạn chế lẫn công việc, nhưng trong sản phẩm cần tránh dùng định danh tài khoản nhạy cảm trong tên/tag được log hoặc báo cáo. Worker cũng phải xác thực **account hiện tại phù hợp với outbox owner**; không gửi thao tác của account-A bằng session của account-B.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class CommandsWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: SyncCommandEngine,
    private val currentAccountId: () -> String
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = currentAccountId()

        return try {
            // Xử lý hữu hạn trong một lượt.
            repeat(20) {
                when (engine.attemptOne(accountId)) {
                    AttemptResult.NO_PENDING ->
                        return Result.success()

                    AttemptResult.ACKNOWLEDGED_ONE -> {
                        // Tiếp tục lệnh còn pending.
                    }

                    AttemptResult.RETRY_LATER ->
                        return Result.retry()

                    AttemptResult.NEEDS_USER_ACTION ->
                        return Result.success()
                }
            }
            // Còn nhiều lệnh; triển khai thật nên có
            // continuation/scheduling rõ, không bỏ hàng đợi.
            Result.retry()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            Result.retry()
        }
    }
}
~~~

**Lưu ý thực tế:**

- Do constructor nhận dependency tùy biến, `CommandsWorker` cần **WorkerFactory/DI**, không thể mặc định WorkManager tự tạo đủ tham số.
- `Result.success()` sau `NEEDS_USER_ACTION` chỉ có nghĩa **lượt Worker kết thúc**, không phải server đã đồng bộ; outbox cần giữ trạng thái blocked và UI hiển thị.
- `NetworkType.CONNECTED` không bảo đảm server reachable, TLS/HTTP và xác thực vẫn có thể lỗi.
- `ExistingWorkPolicy.KEEP` tránh enqueue nhiều work đang active nhưng không loại bỏ hoàn toàn **race scheduling**: một command mới có thể được enqueue ngay lúc worker chuẩn bị kết thúc và WorkManager vẫn thấy work cũ active. Cần cơ chế **reread outbox/schedule bù** sau commit, sau một lượt work và khi app/session khởi động lại, hoặc một coordinator được thiết kế bảo đảm không bỏ sót.
- Khi cần giới hạn số lệnh mỗi lượt để tránh Worker giữ tài nguyên quá lâu, dùng lịch tiếp tục đúng policy; `Result.retry()` có backoff nên có thể không phù hợp để xử lý nhanh một backlog lớn.
- **Không sinh Worker trong thân `@Composable`**: recomposition có thể xảy ra nhiều lần. Schedule ở tầng use case/coordinator sau khi Room đã commit.
- Các item trong outbox phải có khả năng khôi phục khi process chết; không lưu lệnh duy nhất trong RAM của ViewModel hoặc `WorkManager.Data`.

### Điều gì cho phép UI nói “Đã đồng bộ”?

Không phải việc gọi `enqueueUniqueWork`, không phải Worker đã được kích hoạt, cũng không phải request đã rời thiết bị. Đó là việc **client có receipt hợp lệ và đã commit ACK trong Room**, đồng thời không còn revision mới hơn chưa được xác nhận.

## 16. Khi nào dừng retry R1?

**Backoff không thay thế idempotency:** chờ lâu hơn chỉ giảm tải, không ngăn duplicate effect. **Idempotency không thay thế backoff:** retry liên tục dù an toàn vẫn gây tốn pin, dữ liệu mạng và quota.

Một chính sách thực tế cần có:

- Exponential backoff và ràng buộc mạng cho lỗi có thể hồi phục.
- `Retry-After` khi server cung cấp hợp lệ, kèm giới hạn và fallback.
- Phân loại auth/permission/validation/conflict thành **cần hành động**, không retry mù.
- Khi vượt giới hạn thử lại, lưu tình trạng pending/blocked **chứ không tự xóa lệnh**.
- Đối chiếu với **thời gian giữ receipt** ở server. Nếu lệnh đã cũ quá hạn bảo đảm idempotency, không đơn giản tạo key mới; trước tiên phải hỏi trạng thái hoặc reconcile theo giao thức server.
- Chẩn đoán bằng **operation category và nhóm lỗi**, không đưa Bearer token, request body, nội dung ghi chú hay raw URL vào Logcat.

Một lệnh R1 **chưa có ACK** có thể cần được giữ trong outbox dù WorkManager không còn tự retry, để người dùng có thể xử lý tình trạng đồng bộ mà không mất dữ liệu.

## 17. Crash tại nhiều cửa sổ khác nhau

~~~mermaid
flowchart TD
    A["Room: lưu note + enqueue R1"] --> B["Worker gửi R1"]
    B --> C{"Server commit note + receipt?"}
    C -->|Chưa| D["Retry R1, server có thể áp dụng lần đầu"]
    C -->|Rồi| E{"ACK đến client?"}
    E -->|Không| F["R1 vẫn PENDING"]
    F --> G["Gửi lại R1, server replay receipt"]
    E -->|Có| G
    G --> H{"Room ACK transaction thành công?"}
    H -->|Không| I["R1 vẫn PENDING, retry"]
    H -->|Có| J["R1 được ACK, xóa khỏi outbox"]
    J --> K["Room Flow → ViewModel → Compose"]
    D --> B
    I --> B
~~~

| Điểm bị dừng | Có gì được giữ bền vững? | Cách khôi phục |
| --- | --- | --- |
| Trước commit Room ban đầu | Room rollback nếu transaction chưa commit | Không báo Save thành công |
| Sau commit Room nhưng trước WorkManager enqueue | R1 PENDING | Rà soát outbox và schedule bù |
| Sau Worker lấy R1, trước HTTP | R1 PENDING | Gửi lại R1 |
| Sau server commit, trước khi nhận response | **Receipt server có**, **R1 local còn** | Retry R1, nhận receipt cũ |
| Sau client nhận 200 nhưng trước ACK Room | R1 PENDING | Retry R1, nhận lại receipt |
| Giữa transaction ACK Room | Commit trọn hoặc rollback | Dựa vào trạng thái Room sau restart |
| Sau ACK Room, trước khi UI hiển thị | R1 đã xác nhận | Room Flow giúp UI phản ánh trạng thái |

**Đừng dùng một cờ `isSending = true` trong ViewModel làm nguồn chân lý.** ViewModel có thể mất khi process chết; server receipt và Room outbox mới là dữ liệu cần sống qua crash.

## 18. R1 được gửi lại không phải lệnh mới R2

Giả sử lúc server nhận R1, người dùng đã sửa tiếp trên điện thoại:

~~~text
R1: operationId=R1, localRevision=7,
    content="Ôn tập Kotlin Flow"
R2: operationId=R2, localRevision=8,
    content="Ôn tập Kotlin Flow và Room"

Server ACK R1:
    appliedServerRevision=5
~~~

Bất biến:

1. Retry R1 **vẫn gửi content của revision 7**, không đọc snapshot revision 8 rồi dùng lại ID R1.
2. ACK R1 chỉ xác nhận revision 7; **R2 vẫn phải chờ**.
3. Nếu R2 đã hình thành với `expectedServerRevision=4`, tiền điều kiện có thể **cũ** sau khi R1 commit revision 5. Data layer phải có chính sách **xếp thứ tự theo note, rebase trước khi gửi lệnh chưa từng được gửi hoặc giải quyết conflict**.
4. Nếu R2 đã được gửi với một payload nào đó, không tự sửa payload R2 dưới cùng key khi retry R2.
5. Server có thể đã lên revision 6 vì một thiết bị khác. Receipt của R1 vẫn phản ánh **revision 5 do R1 tạo**, không đồng nghĩa snapshot hiện tại là revision 5. Khi pull/merge phải xét revision và dirty state.

Đừng dùng chỉ `updatedAtMillis` từ đồng hồ thiết bị để chọn bản “mới nhất”: đồng hồ có thể lệch. Cần revision/ETag hoặc chính sách merge có thể giải thích được.

## 19. UI Compose: đọc Room, không đọc trạng thái HTTP thô

Màn ghi chú vẫn hiển thị **nội dung đã commit local**, kể cả khi mạng lỗi và R1 chưa ACK. Một mô hình UI hợp lý:

~~~kotlin
sealed interface NoteSyncUiState {
    data object SavingLocally : NoteSyncUiState
    data object SavedPendingSync : NoteSyncUiState
    data object RetryScheduled : NoteSyncUiState
    data object NeedsUserAction : NoteSyncUiState
    data object Synced : NoteSyncUiState
    data object LocalSaveFailed : NoteSyncUiState
}

data class NoteDetailUiState(
    val noteId: String,
    val content: String,
    val syncState: NoteSyncUiState
)
~~~

ViewModel quan sát Room DAO/Repository qua `StateFlow<NoteDetailUiState>`; Compose thu thập theo vòng đời:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(viewModel: NoteDetailViewModel) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()

    Text(ui.content) // Nguồn: Room, không phải response HTTP.

    val label = when (ui.syncState) {
        NoteSyncUiState.SavingLocally ->
            "Đang lưu trên thiết bị"
        NoteSyncUiState.SavedPendingSync ->
            "Đã lưu trên thiết bị, chờ đồng bộ"
        NoteSyncUiState.RetryScheduled ->
            "Mạng gián đoạn, sẽ thử gửi lại"
        NoteSyncUiState.NeedsUserAction ->
            "Cần xử lý để tiếp tục đồng bộ"
        NoteSyncUiState.Synced ->
            "Đã đồng bộ"
        NoteSyncUiState.LocalSaveFailed ->
            "Không thể lưu trên thiết bị"
    }
    Text(label)
}
~~~

`NoteDetailViewModel` và `uiState` trong snippet là hợp đồng màn hình cần được dự án triển khai dựa trên Room; ví dụ này tập trung vào cách render, không tạo ViewModel/DI đầy đủ. Bản production cần chuyển chuỗi vào resources `stringResource`, bổ sung khả năng thử lại/đăng nhập/giải quyết conflict, test accessibility và không render nhầm loading thành danh sách rỗng.

**Thông điệp đúng theo mốc:**

- Room commit R1 → **Đã lưu trên thiết bị, chờ đồng bộ**.
- Response của R1 mất → **Sẽ thử lại**, không kết luận server thất bại.
- Replay receipt R1 và ACK Room thành công → **Đã đồng bộ** nếu không còn revision pending.
- ACK R1 nhưng R2 vẫn pending → **Vẫn chờ đồng bộ**.
- Room transaction Save lỗi → **Không thể lưu trên thiết bị**, khác với timeout mạng.

Không gọi `requestSync()` trong thân Composable mỗi lần recomposition. UI gửi action rõ ràng; coordinator/WorkManager quyết định việc gửi nền.

## 20. Kiểm thử trọng tâm: server đã commit nhưng client mất ACK

Bài kiểm thử quan trọng nhất không phải “timeout rồi gọi lại API”. Nó phải khẳng định được:

- Server đã **lưu ghi chú** trong lần thử đầu tiên.
- Response đầu tiên **không đến client**.
- Client **giữ R1** và thử lại với **cùng key/payload**.
- Server **không chạy mutation lần thứ hai** mà trả receipt đã lưu.
- Client chỉ ACK R1 **sau lần nhận receipt thành công**.

### Pure Kotlin test với fake server bền vững theo lifetime của test

Ví dụ sau là unit test JUnit 4 có thể chạy trên JVM. Fake server có map receipt để minh họa hành vi; **không thay thế test transaction/UNIQUE constraint ở database server thật**.

~~~kotlin
import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

private data class TestCommand(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val content: String,
    val expectedServerRevision: Long
)

private data class TestReceipt(
    val operationId: String,
    val noteId: String,
    val appliedServerRevision: Long
)

private class FakeIdempotentServer {
    private val receipts =
        mutableMapOf<Pair<String, String>, Pair<TestCommand, TestReceipt>>()

    var noteContent: String = "Nội dung cũ"
        private set
    var serverRevision: Long = 4
        private set
    var appliedCount: Int = 0
        private set

    @Synchronized
    fun execute(command: TestCommand): TestReceipt {
        val key = command.accountId to command.operationId
        val saved = receipts[key]

        if (saved != null) {
            // Payload cùng key không được phép thay đổi.
            check(saved.first == command)
            return saved.second
        }

        check(command.expectedServerRevision == serverRevision)
        noteContent = command.content
        serverRevision += 1
        appliedCount += 1

        val receipt = TestReceipt(
            operationId = command.operationId,
            noteId = command.noteId,
            appliedServerRevision = serverRevision
        )
        receipts[key] = command to receipt
        return receipt
    }
}

private class DropFirstReplyTransport(
    private val server: FakeIdempotentServer
) {
    var mustDrop = true
    val sentCommands = mutableListOf<TestCommand>()

    fun post(command: TestCommand): TestReceipt {
        sentCommands.add(command)
        // Server hoàn tất mutation và lưu receipt TRƯỚC.
        val receipt = server.execute(command)

        if (mustDrop) {
            mustDrop = false
            // Client chỉ thấy IOException, không có ACK.
            throw IOException("Simulated response lost")
        }

        return receipt
    }
}

class LostReplyRetryTest {
    @Test
    fun sameR1IsRetriedButAppliedOnce() {
        val server = FakeIdempotentServer()
        val transport = DropFirstReplyTransport(server)
        val command = TestCommand(
            accountId = "account-A",
            operationId = "R1",
            noteId = "note-17",
            content = "Ôn tập Kotlin Flow",
            expectedServerRevision = 4L
        )

        // Giả lập Room outbox chưa có ACK.
        var r1Pending = true

        try {
            transport.post(command)
            // Không chạy tới đây trong lần gửi đầu.
            r1Pending = false
        } catch (_: IOException) {
            // Ambiguous: giữ R1 trong outbox.
        }

        assertTrue(r1Pending)
        assertEquals("Ôn tập Kotlin Flow", server.noteContent)
        assertEquals(5L, server.serverRevision)
        assertEquals(1, server.appliedCount)

        // Worker retry CHÍNH command, không tạo R2.
        val receipt = transport.post(command)
        assertEquals("R1", receipt.operationId)
        assertEquals("note-17", receipt.noteId)
        assertEquals(5L, receipt.appliedServerRevision)

        // Giả lập Room ACK transaction thành công.
        r1Pending = false

        assertFalse(r1Pending)
        assertEquals(2, transport.sentCommands.size)
        assertEquals("R1", transport.sentCommands[0].operationId)
        assertEquals("R1", transport.sentCommands[1].operationId)
        assertEquals(
            transport.sentCommands[0],
            transport.sentCommands[1]
        )
        assertEquals(1, server.appliedCount)
        assertEquals(5L, server.serverRevision)
    }

    @Test
    fun sameKeyWithChangedPayloadMustNotBeApplied() {
        val server = FakeIdempotentServer()

        val r1 = TestCommand(
            "account-A", "R1", "note-17",
            "Ôn tập Kotlin Flow", 4L
        )
        server.execute(r1)

        var rejected = false
        try {
            server.execute(
                r1.copy(content = "Nội dung đã thay đổi")
            )
        } catch (_: IllegalStateException) {
            rejected = true
        }

        assertTrue(rejected)
        assertEquals(1, server.appliedCount)
        assertEquals("Ôn tập Kotlin Flow", server.noteContent)
    }
}
~~~

**Ý nghĩa:** Trong test đầu, biến `r1Pending` vẫn true sau `IOException` dù server đã commit. Chỉ khi lần gọi thứ hai nhận receipt tương ứng thì giả lập client mới xóa pending. `sentCommands.size = 2` **không phải bug**, nhưng `appliedCount = 1` mới là bất biến cần bảo vệ.

**Giới hạn cố ý của fake:** `FakeIdempotentServer` lưu receipt trong RAM và chỉ có một instance. Nó chỉ mô phỏng semantics, **không chứng minh dữ liệu sống qua server crash, hai replica đồng thời hoặc database transaction đúng**. Những điều đó phải có integration test backend riêng sử dụng database thật, unique constraint và fault injection.

### Test integration với MockWebServer và Room

Đối với ứng dụng Android, có thể dùng **MockWebServer** để thử tầng OkHttp/Retrofit, ví dụ server test nhận request lần đầu rồi **ngắt socket sau khi request đã đến** mà không gửi response đến client. Kết hợp nó với một fake server state giữ receipt để mô phỏng “commit trước khi socket drop”.

Test end-to-end cấp app cần:

1. Tạo **Room test database** với note-17 ở local revision 6 và server revision 4.
2. Gọi Repository Save để nhận local revision 7 và outbox R1.
3. Đặt endpoint test ở tình huống request R1 lần đầu đã ghi vào fake server nhưng không trả HTTP response.
4. Chạy `SyncCommandEngine` hoặc Worker với test scheduler; assert client **không xóa R1** sau `IOException`.
5. Cho lần gửi kế tiếp trả receipt `R1/revision 5` từ fake server.
6. Assert outbox R1 không còn, local revision 7 được đồng bộ, note content giữ nguyên.
7. Assert server counter cho *application of command* bằng **1**, request counter bằng **2**.
8. Chạy một case riêng với R2 local revision 8 xuất hiện trước ACK R1 và assert revision 8 **không bị đánh dấu synced**.

API socket fault injection của MockWebServer khác nhau theo phiên bản thư viện; chọn đúng behavior được phiên bản test hỗ trợ, không phụ thuộc vào một delay ngẫu nhiên rồi cho rằng đã giả lập chính xác thời điểm “server commit trước khi mất response”.

**Test Room cần chạy dưới instrumentation hoặc môi trường tương thích**, dùng `runTest` và dispatcher điều khiển khi cần; **không cần gọi mạng thật** hoặc dùng tài khoản người dùng thật. `WorkManagerTestInitHelper`/test driver có thể điều khiển ràng buộc trong test theo API tương ứng. Nếu test chỉ kiểm HTTP request mà không kiểm Room ACK transaction thì chưa chứng minh yêu cầu cuối bài.

## 21. Ma trận kiểm thử cho lệnh R1

| Mã | Dữ kiện/tình huống | Bất biến cần đạt |
| --- | --- | --- |
| T01 | R1 vừa được tạo từ action Save | Room có note local revision 7 và outbox R1 cùng commit |
| T02 | Thêm outbox lỗi trong transaction | Cập nhật note phải rollback; không báo Save thành công |
| T03 | App crash sau commit Room, trước enqueue Worker | Khi phục hồi, R1 vẫn PENDING và được schedule bù |
| T04 | Request chưa đến server, socket lỗi | Retry R1 áp dụng lần đầu đúng một lần |
| T05 | Server rollback trước commit, client timeout | Retry R1 có thể commit một lần |
| T06 | **Server commit, ACK mất** | **Hai request R1, một mutation, ACK sau receipt** |
| T07 | HTTP 200 về, client crash trước Room ACK | R1 còn pending; replay receipt an toàn |
| T08 | Room ACK transaction lỗi | Không xóa R1; retry nhận receipt cũ |
| T09 | Server nhận hai R1 đồng thời | UNIQUE key + transaction bảo đảm một mutation |
| T10 | Hai server replicas nhận cùng R1 | Dedup nằm ở storage chung bền vững, không in-memory |
| T11 | R1 gửi lại với body khác | Server từ chối key reuse, không áp dụng |
| T12 | account-B cũng có key “R1” | Receipt account-A không bị trả cho account-B |
| T13 | Token refresh rồi retry R1 đúng account | Command ID/body không đổi, dedup hoạt động |
| T14 | Một endpoint trả HTTP 2xx nhưng thiếu receipt | Client không ACK, giữ để reconcile |
| T15 | Receipt trả sai operationId | Không xóa lệnh nào |
| T16 | R2 local revision 8 sinh trước ACK R1 | ACK revision 7 không làm synced revision 8 |
| T17 | Server đã lên revision 6 do thiết bị B | Receipt R1 revision 5 không ghi đè dữ liệu mới |
| T18 | HTTP 429 có Retry-After | R1 giữ nguyên, retry theo policy |
| T19 | HTTP 503 sau commit R1 | Retry vẫn dựa vào idempotency, không tạo R2 |
| T20 | 401 hoặc 403 kéo dài | Không retry vô hạn hoặc xóa dữ liệu local |
| T21 | 409 revision conflict | Giữ bản local, lưu trạng thái cần giải quyết |
| T22 | R1 tồn tại lâu hơn TTL receipt | Không gửi mù như lệnh mới; reconcile theo contract |
| T23 | Nhiều R1/R2 backlog khi Worker sắp kết thúc | Không mất lệnh do scheduling race |
| T24 | Xóa dữ liệu ViewModel/process | Room outbox vẫn sống, UI đọc lại dữ liệu đã commit |
| T25 | Room schema được nâng cấp | Outbox còn operationId, payload, revision, state |
| T26 | Người dùng đổi tài khoản đang đăng nhập | Không gửi lệnh account-A bằng token account-B |
| T27 | Ghi chú có nội dung riêng tư | Không log payload, token, raw URL, receipt nhạy cảm |
| T28 | Font scale lớn, TalkBack, mạng offline | UI nói rõ chờ đồng bộ, không ẩn ghi chú đã lưu |

### Kiểm thử theo lớp

- **Domain test:** R1 không bị thay payload, ACK gắn đúng revision, R2 là operation mới.
- **DAO/Repository test:** Save + outbox transaction, ACK transaction, đọc Flow và migration.
- **HTTP/client test:** Retrofit gửi đúng header/body nhiều lần, nhận timeout và vẫn giữ row PENDING.
- **Backend integration test:** unique constraint, transaction receipt + mutation, hai bản trùng đồng thời, restart server và thời gian giữ receipt.
- **Worker test:** retry/backoff, account scope, recovery sau restart, trường hợp pending phát sinh lúc worker hoàn tất.
- **Compose UI test:** hiển thị đúng “đã lưu trên thiết bị”, “chờ đồng bộ”, “cần xử lý” và “đã đồng bộ”.

**Không dùng một test “POST trả 200” làm bằng chứng cho ca response loss.** Ca này chỉ được kiểm chứng khi server **đã áp dụng** mà client **chưa nhận receipt**, rồi client **gửi lại đúng R1**.

## 22. Checklist thiết kế khi phát hành Android offline-first

| Hạng mục | Câu hỏi review | Kết quả mong muốn |
| --- | --- | --- |
| Operation identity | Mỗi action mới có key đủ duy nhất? | Có, ví dụ UUID |
| Retry identity | Retry giữ đúng key R1? | Có |
| Immutable payload | Retry giữ cùng body/revision đã gửi? | Có |
| Outbox | Command được lưu bền vững cùng thay đổi note? | Room transaction |
| Server scope | Receipt được scope theo principal/tenant? | Không lộ chéo tài khoản |
| Server dedup | Có unique constraint bền vững? | Có |
| Atomicity | Mutation và receipt commit cùng transaction? | Có |
| Concurrency | Hai R1 đồng thời chỉ có một tác động? | Integration test PASS |
| External side effects | Có transactional outbox/idempotent consumer nếu gửi event? | Có theo nhu cầu |
| Receipt TTL | Có bao phủ offline retry hoặc cách reconcile? | Có |
| Client ACK | Kiểm receipt R1/note-17 trước khi xóa? | Có |
| Revision guard | ACK R1 không đánh dấu R2 synced? | Có |
| HTTP errors | Timeout, 429, 5xx được retry an toàn? | Có |
| Conflict/auth | 401, 403, 409 có đường xử lý riêng? | Có |
| Worker schedule | Có recovery khi enqueue race/app crash? | Có |
| Security | Không log token, note content, command body? | Có |
| Schema upgrade | Outbox sống qua Room migration? | Có |
| Release | Có test trên thiết bị, DB lớn, mạng gián đoạn? | Có |

### Chẩn đoán production mà không log ghi chú

Một số metric theo nhãn cố định có thể hữu ích:

~~~text
operation_type=SET_CONTENT
transport_outcome=TIMEOUT
retry_attempt_count=2
receipt_status=REPLAYED
business_apply_count=1
~~~

Các giá trị trên chỉ minh họa. Trong sản phẩm thật, tránh gửi raw `operationId`, `noteId`, Bearer token hoặc content vào analytics/traces nếu không có mục đích và chính sách phù hợp. Phân tích theo **nhóm** và thời lượng/số lần retry có thể đủ để xác định lỗi mạng mà không nhân bản dữ liệu của người học.

**Đừng phân tích `retry_attempt_count=2` như bằng chứng server đã xử lý hai lần.** Client có thể thử gửi lại; receipt dedup bảo đảm server ghi nhận **một tác động nghiệp vụ** theo hợp đồng.

## 23. Bài thực hành: giải cứu R1 sau khi phản hồi bị mất

**Dữ kiện bài tập** (chỉ một tình huống cơ sở):

| Biến | Giá trị |
| --- | --- |
| Account | `account-A` |
| Note | `note-17` |
| Trước Save | Server revision **4**, local revision **6** đã đồng bộ |
| Hành động lúc 09:00 | Sửa content thành “Ôn tập Kotlin Flow” |
| Sau Save Room | Local revision **7**, synced local revision **6** |
| Command trong outbox | `R1`, `expectedServerRevision=4`, `targetLocalRevision=7` |
| Kết quả server lúc 09:01 | R1 đã commit: server revision **5**, receipt R1 được ghi |
| Sự cố lúc 09:01 | HTTP response bị mất, client chỉ nhận IOException |
| Lần thử lại 09:03 | WorkManager gửi lại R1; server replay receipt revision **5** |
| Sửa mới trong ca cơ sở | **Không có** |
| Điều kiện | Server dedup theo `(account-A, R1)` và lưu receipt cùng transaction |

### Đề bài

1. Ở 09:00, ứng dụng được phép hiển thị “Đã đồng bộ” chưa? Trạng thái Room/outbox phải là gì?
2. Sau 09:01, client có bằng chứng server đã xử lý R1 không? **Có nên tạo R2 để retry?**
3. Nếu retry 09:03 là **cùng R1/cùng payload**, server phải làm gì?
4. Đếm **số HTTP attempts**, **số business mutations** và **server revision cuối** ở 09:03.
5. Khi nào client được xóa R1 khỏi outbox? ACK cần kiểm những trường nào?
6. Nếu client bị kill sau HTTP 200 nhưng trước khi cập nhật Room ACK, lần khởi động tiếp theo nên làm gì?
7. Nếu một retry R1 vô tình chứa content mới, server phải trả kết quả thế nào?
8. Nếu HTTP 429 hoặc 503 xuất hiện, chính sách retry nào phù hợp? Có được xóa R1 không?
9. Thiết kế một JUnit test giả lập server commit rồi mất response và kiểm `appliedCount`.
10. Nêu thêm cách kiểm **hai server replicas nhận R1 cùng lúc** trong integration test.
11. Giải thích vì sao chỉ bật WorkManager `ExistingWorkPolicy.KEEP` không đủ để bảo đảm server áp dụng đúng một lần.
12. Chỉ ra dữ liệu nào **không được log** trong tình huống R1, nhất là Bearer token và content.

### Tự đối chiếu: lời giải tình huống cơ sở

| Thời điểm | Room note | Outbox | Server | UI |
| --- | --- | --- | --- | --- |
| Trước 09:00 | local=6, synced=6 | Trống | revision 4 | Đã đồng bộ |
| **09:00** | local=7, synced=6; content mới | **R1 PENDING** | Chưa áp dụng R1 | Đã lưu trên thiết bị, chờ đồng bộ |
| **09:01** | local=7, synced=6 | **R1 PENDING** | **Đã commit R1, rev 5** | Tiếp tục báo chờ/retry vì client chưa có ACK |
| **09:03, trước ACK Room** | local=7, synced=6 | R1 PENDING | Replay receipt rev 5, không mutate | Chờ hoàn tất xác nhận local |
| **09:03, sau ACK Room** | local=7, synced=7; serverRev=5 | R1 được xóa | Vẫn revision 5 | Đã đồng bộ |

**Câu trả lời trọng tâm:**

- **09:01:** Timeout là một kết quả không chắc chắn. Client **không được giả định server chưa commit** và không tạo R2 cho cùng action. R1 vẫn PENDING.
- **09:03:** Gửi lại đúng R1; server kiểm key/payload và trả receipt cũ. Có thể có **2 HTTP attempts**, nhưng **1 mutation**, server revision cuối vẫn **5**, không phải 6.
- **ACK:** Chỉ sau receipt R1 đúng account/note/outcome/revision và transaction Room thành công mới xóa lệnh. Nếu app crash trước ACK local, Room còn R1, retry vẫn an toàn.
- **Payload khác:** Server từ chối reuse key sai, không tự sửa nội dung đã commit.
- **429/503:** Retry có backoff và điều kiện phù hợp, **giữ R1**; không dựa vào lỗi mạng để xóa dữ liệu local.
- **Concurrent server requests:** Dùng unique constraint trên `(accountId, operationId)`, transaction/locking và test chạy hai request đồng thời, không chỉ một `Set` trong RAM.
- **WorkManager:** Nó điều phối attempts/retry, nhưng không có quyền kiểm soát transaction trên backend; muốn một tác động phải có server-side dedup.

### Bài mở rộng độc lập: người học sửa tiếp thành R2

**Chỉ trong bài mở rộng**, giả sử trước khi ACK R1 về, người học sửa note-17 tiếp thành `"Ôn tập Kotlin Flow và Room"`:

~~~text
R1: targetLocalRevision=7; content="Ôn tập Kotlin Flow"
R2: targetLocalRevision=8; content="Ôn tập Kotlin Flow và Room"

09:03: client nhận receipt R1, appliedServerRevision=5.
~~~

Hỏi: **Có được đánh dấu local revision 8 là synced?** Không. ACK R1 chỉ xác nhận revision 7, còn R2 cần được gửi/ACK theo thứ tự và base revision hợp lệ. Không thay R1 thành nội dung của R2 rồi gửi dưới key cũ. Nếu R2 đã được tạo với expected server revision cũ, phải có chính sách **rebase hoặc giải quyết conflict** trước khi gửi; không tự ý đổi payload của một command đã từng gửi.

### Thử thêm một sự cố khó

Giả sử server đã áp dụng R1 ở 09:01 nhưng **receipt bị xóa sau một TTL ngắn**, còn client chỉ có mạng sau vài ngày. Nếu gửi R1 lúc đó, liệu server còn bảo đảm dedup được không? **Không**, trừ khi còn một nguồn bền vững khác để nhận diện tác động. Cần một API hỏi trạng thái/cách đối chiếu revision hoặc chính sách bảo đảm receipt tồn tại đủ lâu. **Không giải bài bằng việc sinh R2**.

## 24. Tài liệu chính thức

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): lưu cục bộ làm nguồn đọc chính, đồng bộ khi mạng trở lại.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững, retry và constraints.
- [Android Developers — WorkManager persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent): làm việc bền vững ở nền.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): Entity, DAO, database và quan sát Flow.
- [Android Developers — Room transactions](https://developer.android.com/reference/kotlin/androidx/room/package-summary): `withTransaction`, transaction ứng dụng.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): state chung giữa repository và giao diện.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel và trạng thái hiển thị.
- [Android Developers — Migrate Room DB](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo toàn outbox qua schema change.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/): vòng đời request, lỗi truyền tải và response.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): test các tình huống HTTP bằng server giả.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): unique constraints trên key nghiệp vụ.
- [PostgreSQL — Transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html): những điều cần hiểu khi xử lý đồng thời.

**Tổng kết:** Khi server đã lưu ghi chú nhưng ACK bị mất, client **không thể suy ra trạng thái server chỉ từ timeout**. Hãy giữ **R1 và payload bất biến trong Room outbox**, để WorkManager gửi lại **chính R1**. Phía server phải nhận diện `(account, operationId)`, kiểm payload và lưu **mutation cùng receipt trong một transaction bền vững**, nhờ đó hai HTTP attempts chỉ tạo **một tác động nghiệp vụ**. Phía client chỉ xóa R1 sau receipt hợp lệ và **chỉ xác nhận đúng local revision đã gửi**, không đánh dấu R2 là synced. Giao diện **ViewModel/Compose** tiếp tục đọc Room, hiển thị rõ “đã lưu trên thiết bị, chờ đồng bộ” trong lúc kết quả mạng còn không chắc chắn.




