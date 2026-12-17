# Thiết kế lệnh chờ có tài khoản, mã lệnh và phiên bản cơ sở

Khi người học sửa một ghi chú Android trong lúc không có Internet, ứng dụng cần lưu nội dung mới ngay vào **Room** nhưng chưa thể bảo đảm máy chủ đã nhận thay đổi. Công việc gửi dữ liệu phải có thể tiếp tục sau khi ứng dụng rời màn hình, mạng gián đoạn hoặc tiến trình bị hệ thống dừng. Nếu chỉ gọi API ngay sau khi người dùng nhấn Lưu, một lỗi mạng có thể khiến bản ghi đã lưu ở thiết bị không bao giờ được gửi.

**Hàng đợi đồng bộ bền vững** (*persistent sync queue* hoặc *outbox*) giải quyết vấn đề này: cùng một transaction Room, ứng dụng lưu thay đổi và một **lệnh chờ**; WorkManager được dùng để xử lý lệnh khi điều kiện cho phép. Nhưng bản thân việc có hàng đợi vẫn chưa đủ. Mỗi lệnh cần gắn với tài khoản, một mã lệnh phục vụ chống xử lý lặp và một phiên bản cơ sở để tránh ghi đè những thay đổi của thiết bị khác.

Bài học thuộc chương **Hàng đợi đồng bộ** trong lộ trình **xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**. Ví dụ xuyên suốt là người học sửa ghi chú offline, theo dõi qua ViewModel/StateFlow, lưu ở Room, đồng bộ qua WorkManager và xử lý xung đột với server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `accountId`, `noteId`, `commandId`, `baseRevision` và `localRevision`.
2. Phân biệt định danh ghi chú với định danh **ý định đồng bộ**.
3. Thiết kế Room entity cho note và outbox, cùng ràng buộc unique và thứ tự.
4. Lưu bản nháp và enqueue lệnh **nguyên tử** bằng `withTransaction`.
5. Thiết kế luồng trạng thái PENDING, IN_FLIGHT, ACKED, CONFLICT, WAITING_AUTH và các trạng thái phụ thuộc.
6. Hiểu *at-least-once delivery*, idempotency ledger của server và optimistic concurrency.
7. Xử lý một ghi chú được sửa nhiều lần trước khi lệnh cũ được ACK.
8. Phân loại lỗi có thể retry và lỗi cần xác thực, sửa dữ liệu hoặc giải quyết xung đột.
9. Tạo WorkManager dispatcher cho outbox nhưng không xem WorkRequest là nguồn sự thật nghiệp vụ.
10. Ngăn lệnh của tài khoản A dùng token tài khoản B sau khi đăng xuất/đổi phiên.
11. Giữ dữ liệu người học khi ACK bị mất, Worker bị hủy hoặc app bị hệ thống đóng.
12. Kiểm thử claim, thứ tự per-note, idempotency, revision, rollback và crash recovery.

## 2. Tình huống gốc: A/N42 ở revision 7

Giả sử máy chủ lưu một ghi chú:

| Thuộc tính | Giá trị |
|---|---|
| Tài khoản sở hữu | A |
| Mã ghi chú | N42 |
| Tiêu đề ban đầu | Coroutine cơ bản |
| Phiên bản máy chủ | 7 |
| Trạng thái mạng | Offline |

Điện thoại đã có bản sao revision 7 trong Room. Người học sửa tiêu đề thành “Coroutine và Flow”. Ứng dụng lưu bản mới ở Room rồi tạo một lệnh chờ C101.

~~~text
NoteKey:       (accountId=A, noteId=N42)
CommandKey:    (accountId=A, commandId=C101)
Kind:          UPDATE
BaseRevision:  7
LocalRevision: 12
Payload:       title="Coroutine và Flow"
State:         PENDING
~~~

Khi mạng trở lại, WorkManager gửi C101.

Nếu server đã có revision 8 do thiết bị khác chỉnh sửa, server phải **phát hiện xung đột**, không tự ghi đè. Nếu server đã nhận C101 nhưng ACK bị mất, lần retry **vẫn là C101**, không phải một lệnh mới.

Ba giá trị account, command ID và base revision giải quyết ba vấn đề khác nhau: **đúng chủ sở hữu**, **không áp dụng lặp cùng ý định**, và **không ghi đè bản server sai phiên bản**.

## 3. Mã ghi chú không phải mã lệnh

Trong hệ thống nhiều tài khoản, A/N42 và B/N42 có thể là hai ghi chú hoàn toàn khác nhau. Trong mỗi ghi chú, người học có thể tạo nhiều thay đổi liên tiếp:

~~~text
(A,N42) -> C101: sửa tiêu đề
(A,N42) -> C102: sửa nội dung
(A,N42) -> C103: ghim ghi chú
(B,N42) -> C201: sửa ghi chú của B
~~~

Vì vậy:

- `(accountId, noteId)` định danh **tài nguyên** cần sửa.
- `(accountId, commandId)` định danh **một thao tác nghiệp vụ**.
- `baseRevision` là **tiền điều kiện phiên bản** của thao tác.

Không dùng `noteId` làm `commandId` vì một ghi chú không chỉ được sửa một lần. Không dùng một UUID mới mỗi lần retry nếu đó vẫn là cùng ý định.

Một value object Kotlin:

~~~kotlin
data class NoteKey(
    val accountId: String,
    val noteId: String
)

data class CommandKey(
    val accountId: String,
    val commandId: String
)

check(NoteKey("A", "N42") != NoteKey("B", "N42"))
check(CommandKey("A", "C101") != CommandKey("A", "C102"))
~~~

Nếu backend quy định `commandId` duy nhất toàn cầu, ràng buộc có thể mạnh hơn, nhưng **lệnh vẫn phải mang accountId để kiểm tra phạm vi**.

### 3.1. AccountId không phải bằng chứng quyền truy cập

Client có thể sửa URL, WorkManager Data hoặc một bản ghi trong database cục bộ. Máy chủ phải xác thực token và kiểm tra người gọi có quyền thao tác trên account/note. Một lệnh chứa `accountId="A"` không có nghĩa nó được phép sửa dữ liệu A.

## 4. Phiên bản cơ sở khác phiên bản cục bộ

`baseRevision` mô tả bản server mà người học đã nhìn thấy **trước khi tạo thay đổi**. Ví dụ nếu tải revision 7, bản sửa dựa trên revision 7 có baseRevision 7.

`localRevision` là số phiên bản hoặc sequence cục bộ giúp nhận diện **đúng bản nháp đã được đưa vào lệnh**. Hai số này không dùng chung đồng hồ hay hệ đếm.

~~~text
Server remoteRevision = 7
Phone localRevision  = 11

Sửa lần 1:
  localRevision = 12
  commandId=C101
  baseRevision=7

Sửa lần 2:
  localRevision = 13
  commandId=C102
  baseRevision có thể chưa biết vì C101 chưa ACK
~~~

Không được tính remote revision bằng phép `baseRevision + 1` trên client rồi coi đó là sự thật. Server có thể dùng số tăng, UUID hoặc ETag opaque; chỉ kết quả do server trả mới là phiên bản được xác nhận.

### 4.1. UPDATE/DELETE cần một base hợp lệ

Một lệnh UPDATE/DELETE không biết base **không nên mặc định bỏ qua điều kiện phiên bản**. Nếu chưa biết phiên bản do còn phụ thuộc lệnh trước, dùng trạng thái `WAITING_BASE` và chờ. CREATE có thể dùng base null theo hợp đồng “tài nguyên chưa tồn tại” hoặc tiền điều kiện riêng.

## 5. Các invariant mà hàng đợi phải bảo vệ

Một thiết kế đáng tin cần những quy tắc sau:

1. Mọi note và command đều có phạm vi chủ sở hữu rõ ràng.
2. Cùng một commandId dùng để retry **cùng một ý định**, không đổi payload sau khi có khả năng đã gửi.
3. Cùng `(accountId,commandId)` không được enqueue hai bản ghi nghiệp vụ độc lập.
4. Note và command phải được ghi trong cùng transaction cục bộ.
5. Các lệnh phụ thuộc trên cùng note không được gửi sai thứ tự.
6. ACK cho revision cũ không được làm mất cờ pending của revision mới.
7. Retry sau timeout không được gây hai hiệu ứng trên server.
8. Sai base phải thành conflict thay vì ghi đè mù.
9. Worker bị dừng không làm lệnh mất khỏi Room hoặc kẹt vĩnh viễn.
10. Tài khoản B không được xem hay đồng bộ nội dung của A nếu không có quyền.
11. WorkManager Success không đồng nghĩa mọi command đã ACK.
12. Xóa, tạo mới và cập nhật có semantics khác nhau, không thể áp chung mọi quy tắc.

Nếu thiếu một trong những invariant quan trọng này, ứng dụng có thể hoạt động trong demo một thiết bị nhưng sai khi offline nhiều giờ hoặc dùng hai tài khoản.

## 6. Outbox là gì và vì sao không chỉ dùng coroutine?

Một cách triển khai đơn giản:

~~~kotlin
fun onSave() {
    viewModelScope.launch {
        noteDao.update(note)
        api.send(note)
    }
}
~~~

Nếu DAO cập nhật thành công nhưng API lỗi mạng, dữ liệu đã lưu mà không có bản ghi bền vững nói **cần đồng bộ tiếp**. Nếu tiến trình bị hủy, coroutine trong ViewModel không tồn tại mãi mãi.

Với outbox:

~~~mermaid
flowchart TD
    User["Người học nhấn Lưu"] --> Tx["Room transaction"]
    Tx --> Note["Ghi note với pendingSync=true"]
    Tx --> Queue["Chèn command PENDING"]
    Queue --> Scheduler["Đánh thức WorkManager"]
    Scheduler --> Claim["Claim một command hợp lệ"]
    Claim --> API["Gửi request idempotent"]
    API -->|ACK| Commit["Cập nhật ACK + revision trong Room"]
    API -->|Lỗi tạm| Retry["Để lệnh chờ và retry"]
    API -->|Base conflict| Conflict["CONFLICT, bảo vệ draft local"]
    Commit --> UI["Room Flow -> ViewModel -> Compose"]
    Retry --> UI
    Conflict --> UI
~~~

**Room outbox** là nơi lưu trạng thái thực tế của các ý định nghiệp vụ. **WorkManager** là cơ chế thực thi khi điều kiện cho phép, có thể chạy nhiều lần và bị hệ thống trì hoãn. Không giả định một command phải tương ứng đúng một WorkRequest.

## 7. Dữ liệu của một lệnh chờ

Một mô hình khái niệm:

~~~kotlin
enum class CommandKind {
    CREATE,
    UPDATE,
    DELETE
}

enum class CommandState {
    WAITING_BASE,
    PENDING,
    IN_FLIGHT,
    ACKED,
    CONFLICT,
    WAITING_AUTH,
    FAILED_PERMANENT,
    CANCELLED
}

data class SyncCommand(
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val kind: CommandKind,
    val baseRevision: Long?,
    val localRevision: Long,
    val payloadJson: String,
    val state: CommandState
)
~~~

### 7.1. Các trường bổ sung thường cần

| Trường | Công dụng |
|---|---|
| `queueId` | Thứ tự chèn trong SQLite, độc lập commandId |
| `createdAtMillis` | Audit và đo tuổi backlog |
| `attemptCount` | Theo dõi retry/cảnh báo |
| `leaseUntilMillis` | Phục hồi IN_FLIGHT khi Worker chết |
| `lastErrorCode` | Phân loại nguyên nhân an toàn cho UI/log |
| `payloadSchemaVersion` | Đọc payload cũ khi app đã nâng cấp |
| `dependencyCommandId` | Chỉ rõ command phải ACK trước nếu cần |
| `nextAttemptAtMillis` | Lịch retry nếu ứng dụng dùng scheduler riêng |

Không bắt buộc mọi hệ thống có đầy đủ những trường này. Tuy nhiên khi chọn retry theo thời điểm tự lưu, phải bảo đảm có **lịch đánh thức lại**; không lưu nextAttemptAt trong tương lai rồi trả Worker Success mà không còn tác vụ nào sẽ chạy.

### 7.2. Payload nên là snapshot của ý định

Với UPDATE, payload có thể giữ một snapshot title/content cần gửi. Nếu đọc “giá trị mới nhất” từ Room ở thời điểm retry, ý nghĩa của cùng commandId có thể thay đổi khi người dùng tiếp tục sửa, phá hợp đồng idempotency.

Một lựa chọn khác là lưu tham chiếu immutable tới một local revision và dựng payload từ snapshot lịch sử của revision đó. Điều quan trọng là **cùng commandId luôn mô tả cùng hiệu ứng**.

## 8. Room entity cho ghi chú và hàng đợi

Ví dụ entity đủ thể hiện chủ sở hữu, identity và trạng thái cục bộ:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val content: String,
    val remoteRevision: Long?,
    val localRevision: Long,
    val pendingSync: Boolean,
    val locallyDeleted: Boolean
)

@Entity(
    tableName = "sync_commands",
    indices = [
        Index(
            value = ["accountId", "commandId"],
            unique = true
        ),
        Index(value = ["accountId", "noteId", "queueId"])
    ]
)
data class SyncCommandEntity(
    @PrimaryKey(autoGenerate = true)
    val queueId: Long = 0L,
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val kind: String,
    val baseRevision: Long?,
    val localRevision: Long,
    val payloadJson: String,
    val state: String,
    val attemptCount: Int = 0,
    val leaseUntilMillis: Long? = null,
    val createdAtMillis: Long
)
~~~

Mô hình dùng chuỗi cho `kind`/`state` để đọc SQL đơn giản. Trong sản phẩm thật nên có enum hoặc mapper được kiểm soát, cùng quy tắc tương thích khi schema thay đổi. `payloadJson` chứa dữ liệu riêng tư, cần chính sách bảo vệ lưu trữ và không log thô.

### 8.1. Khác biệt giữa queueId và commandId

`queueId` tự tăng theo database, hữu ích để sắp thứ tự lệnh được chèn **trên thiết bị**. Nó không phải định danh nghiệp vụ trao đổi với server.

`commandId` nên được sinh ổn định, ví dụ UUID, và được gửi lên server. Cùng commandId được giữ nguyên khi retry, kể cả app khởi động lại.

Không dùng timestamp làm thứ tự duy nhất: hai lệnh có thể được tạo cùng mili giây và đồng hồ thiết bị có thể không chính xác.

### 8.2. Composite key của Note là bắt buộc khi noteId chỉ unique theo account

Nếu A và B đều có N42, bảng notes với khóa chỉ `noteId` sẽ đụng độ. Dùng khóa ghép `(accountId,noteId)` hoặc một ID toàn cục thật sự được backend bảo đảm, nhưng vẫn kiểm tra quyền truy cập.

## 9. DAO chọn lệnh theo thứ tự và phạm vi tài khoản

Một DAO có thể lấy lệnh PENDING mà không vượt qua lệnh chưa giải quyết trước đó trên cùng note:

~~~kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface SyncCommandDao {

    @Query(
        """
        SELECT * FROM sync_commands AS c
        WHERE c.accountId = :accountId
          AND c.state = 'PENDING'
          AND NOT EXISTS (
              SELECT 1 FROM sync_commands AS e
              WHERE e.accountId = c.accountId
                AND e.noteId = c.noteId
                AND e.queueId < c.queueId
                AND e.state NOT IN ('ACKED', 'CANCELLED')
          )
        ORDER BY c.queueId ASC
        LIMIT 1
        """
    )
    suspend fun findNextRunnable(
        accountId: String
    ): SyncCommandEntity?

    @Query(
        """
        UPDATE sync_commands
        SET state = 'IN_FLIGHT',
            leaseUntilMillis = :untilMillis
        WHERE queueId = :queueId
          AND state = 'PENDING'
        """
    )
    suspend fun claim(
        queueId: Long,
        untilMillis: Long
    ): Int
}
~~~

Trong implementation thật phải phối hợp `findNextRunnable()` và `claim()` trong một transaction hoặc dùng thao tác claim nguyên tử; kiểm tra kết quả UPDATE bằng 1 mới được xem là claim thành công.

Không gửi HTTP bên trong transaction. Transaction chỉ chọn, đánh dấu và commit; sau đó Worker mới thực hiện network.

### 9.1. Tại sao CONFLICT chặn lệnh cùng note?

Nếu C101 xung đột, C102 được tạo sau C101 có thể đã dựa vào tác dụng dự kiến của C101. Gửi C102 vượt trước khi giải quyết C101 có thể ghi đè sai dữ liệu. Query ở trên cố tình xem CONFLICT, WAITING_BASE, WAITING_AUTH và FAILED_PERMANENT là **chưa giải quyết**.

N42 bị chặn không nhất thiết làm N43 bị chặn. Đây là lý do **thứ tự theo ghi chú** có thể hiệu quả hơn FIFO toàn tài khoản.

### 9.2. Claim không bảo đảm exactly-once delivery

Ngay cả khi chỉ một Worker claim tại một thời điểm, Worker có thể chết sau khi server commit nhưng trước khi ghi ACK. Một Worker khác sau recovery vẫn phải gửi lại **cùng commandId**. Do đó claim trên thiết bị và idempotency phía server giải quyết **hai loại race khác nhau**.

## 10. Lưu ghi chú và enqueue trong transaction Room

Không viết hai cập nhật không liên kết:

~~~kotlin
noteDao.updateTitle(...)
commandDao.insert(...)
~~~

Nếu app chết giữa hai thao tác, note có thể đã đổi nhưng không có lệnh chờ tương ứng. Cần dùng `RoomDatabase.withTransaction`:

~~~kotlin
class NotesEditorRepository(
    private val database: AppDatabase,
    private val noteDao: NoteDao,
    private val commandDao: CommandDao,
    private val scheduler: SyncScheduler
) {
    suspend fun saveTitle(
        accountId: String,
        noteId: String,
        newTitle: String
    ): String {
        val commandId =
            java.util.UUID.randomUUID().toString()

        database.withTransaction {
            val current = requireNotNull(
                noteDao.find(accountId, noteId)
            )

            val nextLocal =
                current.localRevision + 1

            val earlierCommands =
                commandDao.hasUnfinished(
                    accountId,
                    noteId
                )

            val base =
                if (earlierCommands) null
                else requireNotNull(current.remoteRevision)

            noteDao.upsert(
                current.copy(
                    title = newTitle,
                    localRevision = nextLocal,
                    pendingSync = true
                )
            )

            commandDao.insert(
                SyncCommandEntity(
                    accountId = accountId,
                    commandId = commandId,
                    noteId = noteId,
                    kind = "UPDATE",
                    baseRevision = base,
                    localRevision = nextLocal,
                    payloadJson = encodeTitle(newTitle),
                    state = if (base == null) {
                        "WAITING_BASE"
                    } else {
                        "PENDING"
                    },
                    createdAtMillis = clockMillis()
                )
            )
        }

        scheduler.requestSync(accountId)
        return commandId
    }
}
~~~

Đây là **khung minh họa**, không phải file Kotlin độc lập: `AppDatabase`, các DAO, `SyncScheduler`, `encodeTitle()` và `clockMillis()` cần được định nghĩa; cũng phải thêm các import và DI phù hợp. Ví dụ dành cho ghi chú đã có trên server. Với note mới chưa có remoteRevision, cần tạo lệnh CREATE đúng hợp đồng.

### 10.1. Nếu transaction rollback

Khi insert command lỗi, cả cập nhật Note phải rollback. UI không được báo “đã lưu trên thiết bị” khi Room không commit. Bản nháp ở ô nhập cần được giữ để người học thử lại.

### 10.2. Schedule sau commit còn một race

Nếu Room commit thành công rồi app chết **trước** `requestSync()`, outbox đã có lệnh nhưng không có WorkRequest. Cần cơ chế **reconciliation** phát hiện command còn nợ và lên lịch lại khi app khởi động, đăng nhập, kết nối thay đổi hoặc theo một chu kỳ phù hợp.

Nên xem outbox là nguồn sự thật; WorkManager có thể được dựng lại từ những gì Room đang lưu.

## 11. Mô hình vòng đời lệnh

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Đã đủ base
    [*] --> WAITING_BASE: Cần ACK lệnh trước
    WAITING_BASE --> PENDING: Gắn base xác nhận
    PENDING --> IN_FLIGHT: Claim thành công
    IN_FLIGHT --> ACKED: Server xác nhận
    IN_FLIGHT --> PENDING: Lỗi tạm thời
    IN_FLIGHT --> CONFLICT: Base không khớp
    IN_FLIGHT --> WAITING_AUTH: Thiếu phiên hợp lệ
    IN_FLIGHT --> FAILED_PERMANENT: Payload bị từ chối
    WAITING_AUTH --> PENDING: Được xác thực lại
    PENDING --> CANCELLED: Hủy ý định chưa gửi
    ACKED --> [*]
    CANCELLED --> [*]
~~~

Lưu ý: giải quyết CONFLICT thường tạo **một command mới** có base mới, không sửa payload và tái sử dụng commandId cũ. Hành vi chuyển state cụ thể cần được thiết kế cùng backend.

### 11.1. Ý nghĩa những trạng thái chính

| State | Có thể gửi? | Ghi chú |
|---|---|---|
| PENDING | Có, nếu điều kiện và quyền hợp lệ | Chờ claim |
| WAITING_BASE | Chưa | Chờ lệnh phụ thuộc |
| IN_FLIGHT | Không claim đồng thời | Có thể đã tới server |
| ACKED | Không | Đã xác nhận |
| CONFLICT | Không retry mù | Cần giải quyết |
| WAITING_AUTH | Không | Không dùng token account khác |
| FAILED_PERMANENT | Không retry mù | Giữ lý do, bảo vệ dữ liệu |
| CANCELLED | Không | Chỉ hủy khi semantics cho phép |

### 11.2. IN_FLIGHT không có nghĩa server đang xử lý

Nếu worker đã đổi state sang IN_FLIGHT nhưng chết trước HTTP request, server chưa biết gì. Nếu HTTP đã commit nhưng response mất, server đã hoàn tất. Từ riêng trạng thái IN_FLIGHT client không thể biết trường hợp nào đã xảy ra.

Đây là lý do retry và idempotency phải được thiết kế cùng nhau.

## 12. commandId và idempotency ở server

Giả sử WorkManager gửi C101:

~~~text
1. Client gửi C101 UPDATE A/N42 base=7.
2. Server kiểm tra và commit thay đổi thành revision 8.
3. ACK bị mất vì mạng ngắt.
4. Client không biết request đã hoàn tất.
5. Client retry C101.
~~~

Nếu server không có idempotency, một request tạo ghi chú có thể tạo hai bản ghi, hoặc một thao tác tăng số lượng có thể chạy hai lần.

Server nên có một **idempotency ledger** theo khóa `(accountId, commandId)`:

~~~text
Nếu commandId chưa có:
  Xác thực + kiểm tra quyền.
  Kiểm tra revision và dữ liệu.
  Commit thay đổi và record idempotency trong một transaction.
  Trả kết quả.

Nếu commandId đã có và fingerprint request giống:
  Trả lại kết quả đã commit (hoặc kết quả tương đương).

Nếu commandId đã có nhưng payload khác:
  Từ chối vi phạm hợp đồng.
~~~

Dấu vân tay request cần bao gồm dữ liệu có ý nghĩa như account, note, kind, base và payload. Một server không được trả ACK cũ cho C101 mới có nội dung khác chỉ vì ID trùng.

### 12.1. At-least-once delivery và exactly-once effect

Hệ thống có thể **gửi cùng một request nhiều lần** sau timeout/crash. Điều này là cách hoạt động thường gặp của *at-least-once delivery*.

Muốn hiệu ứng nghiệp vụ chỉ được áp dụng một lần, server phải có deduplication và transaction bền vững. Chỉ ghi `commandId` trong HTTP body mà server không lưu hoặc kiểm tra thì **không mang lại bảo đảm idempotency**.

### 12.2. Thời gian giữ ledger cũng là một phần hợp đồng

Nếu server xóa ledger sau một ngày nhưng app có thể offline và retry sau một tuần, một command cũ có thể bị xem là mới. Cần thỏa thuận thời hạn idempotency, policy query kết quả và thời điểm client có thể kết thúc retry.

## 13. baseRevision và optimistic concurrency

Một thiết bị khác có thể đã cập nhật A/N42 từ revision 7 lên revision 8. Khi C101 được gửi với baseRevision 7, server không được âm thầm ghi đè revision 8.

Ví dụ hợp đồng giả định:

~~~http
PUT /v1/accounts/A/notes/N42 HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: C101
Content-Type: application/json

{
  "title": "Coroutine và Flow",
  "baseRevision": 7
}
~~~

Server:

~~~text
currentRevision == baseRevision:
  Thỏa tiền điều kiện -> áp dụng nếu caller có quyền.

currentRevision != baseRevision:
  Không áp dụng -> trả conflict.
~~~

### 13.1. Số phiên bản và ETag không phải một

Một API khác có thể dùng:

~~~http
PUT /v1/accounts/A/notes/N42 HTTP/1.1
If-Match: "revision-7"
Idempotency-Key: C101
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Coroutine và Flow"}
~~~

`If-Match` làm việc với ETag của server. ETag có thể là opaque string, không bắt buộc là số đếm. Nếu API chọn ETag, outbox nên lưu `baseEtag` hoặc một đại diện tương đương **theo đúng hợp đồng server**, không tự chuyển Long 7 thành `"revision-7"` nếu server chưa quy định như vậy.

### 13.2. Mã lỗi

`409 Conflict` có thể biểu diễn xung đột nghiệp vụ. `412 Precondition Failed` phù hợp khi điều kiện HTTP If-Match không được thỏa. Khi nhận những phản hồi này, ứng dụng cần so sánh phiên bản remote và local rồi giải quyết theo policy, **không retry vô hạn**.

## 14. Hai lần sửa offline cần chiến lược phụ thuộc

Giả sử server đang revision 7:

~~~text
Offline edit 1:
  C101, localRevision=12, base=7
  title="Coroutine"

Offline edit 2:
  C102, localRevision=13
  title="Coroutine và Flow"
~~~

Nếu C101 đã được gửi hoặc có thể đã tới server, C102 không được dùng base 7 một cách mù quáng; khi C101 ACK, server revision có thể thay đổi.

### 14.1. Lựa chọn A — gom các UPDATE chưa gửi

Nếu C101 **chắc chắn chưa từng được gửi**, có thể trong transaction:

~~~text
Hủy C101 chưa gửi.
Tạo C102 mới, snapshot mới, base=7.
Cập nhật NoteEntity localRevision=13.
~~~

Phải giữ tính nguyên tử và phát commandId mới nếu payload/ý định thay đổi. Không áp dụng gom tùy tiện cho CREATE/DELETE hoặc các thao tác không giao hoán.

### 14.2. Lựa chọn B — chuỗi lệnh chờ base

Nếu C101 có thể đã được gửi:

~~~text
C101: UPDATE, base=7, localRevision=12, PENDING/IN_FLIGHT
C102: UPDATE, base=null, localRevision=13, WAITING_BASE
~~~

Khi C101 được ACK với serverRevision 8:

~~~text
C101 -> ACKED
C102 -> baseRevision=8, PENDING
~~~

Trong sản phẩm thật, `8` phải lấy từ response thật của server, **không tự tính 7 + 1**. `baseRevision` chỉ được gắn cho C102 khi C102 chưa gửi và đã thỏa các invariant phụ thuộc.

Nếu C101 CONFLICT, C102 tiếp tục bị chặn cho đến khi xung đột được giải quyết. Không gửi C102 để “đi tắt” qua một ý định chưa được chấp nhận.

### 14.3. Không sửa base của lệnh đã gửi rồi retry cùng ID

C101 đã gửi với base 7 thì retry phải giữ base 7 và payload cũ. Nếu muốn đặt thay đổi lên revision 8, tạo **ý định mới** có commandId mới sau khi xác định kết quả C101 và kiểm tra thay đổi trên server.

## 15. Thứ tự per-note và khả năng xử lý song song

Một queue:

~~~text
A/N42: C101 -> C102 -> C103
A/N43: C201
A/N44: C301 -> C302
~~~

Các lệnh trên cùng N42 có thể phụ thuộc nhau nên cần xử lý tuần tự. Nhưng C201 của N43 có thể chạy khi C101 bị conflict nếu chính sách cho phép.

FIFO toàn tài khoản có thể gây *head-of-line blocking*: một note xung đột chặn tất cả những note khác. Một thiết kế tốt có thể:

- Giữ thứ tự cục bộ theo `(accountId, noteId)`.
- Giới hạn số request đồng thời theo account.
- Đánh dấu conflict để chặn những lệnh thực sự phụ thuộc.
- Vẫn cho phép note độc lập tiếp tục.
- Dừng rộng hơn khi có nghiệp vụ account-level như xóa tài khoản.

`queueId` chỉ cho biết thứ tự chèn trên **một thiết bị**; concurrent edits từ hai thiết bị khác nhau phải được server điều phối bằng revision và quy tắc xung đột.

## 16. Claim và lease để phục hồi khi Worker bị hủy

Nếu Worker chuyển C101 sang IN_FLIGHT rồi hệ điều hành dừng tiến trình, C101 có thể bị kẹt nếu không có cơ chế phục hồi.

Một chính sách claim:

~~~text
Trong Room transaction:
  Tìm PENDING đủ điều kiện, không bị command cũ cùng note chặn.
  UPDATE state=PENDING -> IN_FLIGHT, gắn lease.
  Chỉ khi số hàng UPDATE = 1 thì coi là claim thành công.
Commit transaction.
Ngoài transaction:
  Gửi HTTP.
~~~

Nếu quá hạn lease và worker cũ không còn hợp lệ, một lần chạy mới có thể reclaim C101 để retry **cùng commandId**.

### 16.1. Lease không chứng minh server chưa commit

Thời hạn lease ở thiết bị có thể hết khi server vẫn đang xử lý request cũ. Vì vậy recovery có thể dẫn tới hai lần gửi cùng command. Server idempotency phải bảo đảm không có hai hiệu ứng.

Nếu có nhiều Worker, cân nhắc **lease generation/owner token** để response của Worker cũ không thể ghi đè trạng thái mới sau khi một Worker khác đã reclaim. Việc kiểm tra lease và ACK cần có transaction/điều kiện phù hợp, không chỉ dựa vào Boolean.

### 16.2. Đừng giữ transaction trong khi gọi API

Network call có thể mất nhiều giây. Transaction Room chỉ nên chứa các thao tác đọc/ghi nguyên tử cần thiết; việc giữ transaction xuyên qua HTTP khiến truy vấn khác chậm và dễ gây tắc nghẽn.

## 17. Hợp đồng REST chứa account, command và base

Một API command-oriented giả định:

~~~http
POST /v1/accounts/A/sync-commands HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: C101
Content-Type: application/json

{
  "commandId": "C101",
  "noteId": "N42",
  "kind": "UPDATE",
  "baseRevision": 7,
  "payload": {
    "title": "Coroutine và Flow"
  }
}
~~~

Response thành công:

~~~json
{
  "accountId": "A",
  "commandId": "C101",
  "noteId": "N42",
  "result": "APPLIED",
  "serverRevision": 8
}
~~~

Response conflict giả định:

~~~json
{
  "code": "BASE_REVISION_MISMATCH",
  "accountId": "A",
  "commandId": "C101",
  "noteId": "N42",
  "expectedRevision": 7,
  "currentRevision": 8
}
~~~

Các endpoint, DTO và status trong mục này **là ví dụ thiết kế**, không phải API tự có của Android. Dự án cũng có thể dùng PUT/PATCH trên tài nguyên với Idempotency-Key + If-Match. Quan trọng là giữ thông tin owner, command identity và base được kiểm tra thống nhất.

### 17.1. Server phải xác thực từng lệnh

Một quy trình an toàn:

1. Xác thực principal từ access token.
2. Kiểm tra principal có quyền trên account A.
3. Kiểm tra quyền thao tác trên note N42.
4. Tra ledger idempotency theo account/commandId.
5. Kiểm tra payload fingerprint và base revision.
6. Commit note + kết quả idempotency nguyên tử.
7. Trả ACK tương ứng.

`accountId` trong URL không phải bằng chứng user là A. Đây là yêu cầu bảo vệ chống **Broken Object Level Authorization (BOLA)**.

## 18. Retry theo nguyên nhân, không bắt mọi lỗi làm Result.retry

| Tình huống | Xử lý phù hợp |
|---|---|
| Mất kết nối, timeout, DNS | Retry **cùng commandId**, dùng backoff |
| HTTP 5xx, 503 | Có thể retry theo policy |
| HTTP 429 | Dùng backoff; xem `Retry-After` nếu áp dụng |
| HTTP 401 | Kiểm tra/refresh phiên hợp lệ; không đổi sang token account khác |
| HTTP 403 | Dừng và phân loại quyền; không retry mù |
| HTTP 409 hoặc 412 | CONFLICT, cần giải quyết base |
| HTTP 400 hoặc 422 | Lỗi payload/hợp đồng; có thể FAILED_PERMANENT |
| HTTP 404 | Theo contract: không tồn tại hoặc không được tiết lộ |
| ACK hợp lệ | ACKED và cập nhật revision/pending nguyên tử |

Không xóa bản nháp của người học chỉ vì retry nhiều lần. Khi lỗi mạng kéo dài, nên giữ outbox và hiển thị rằng dữ liệu đã lưu cục bộ nhưng chưa được xác nhận trên server.

### 18.1. Retry-After và lịch đánh thức

Nếu hệ thống tự lưu `nextAttemptAtMillis`, Worker phải biết khi nào cần chạy lại; nếu chỉ trả Success và không tạo lịch, lệnh có thể nằm im mãi. Nếu dùng cơ chế backoff WorkManager, cần nhất quán với số lần thử của command và giới hạn xử lý một lần chạy.

### 18.2. CancellationException không phải lỗi mạng

Khi WorkManager dừng coroutine, không chuyển `CancellationException` thành lỗi tạm thời tùy tiện hoặc nuốt exception để tiếp tục network. Cần cho cancellation lan truyền, đồng thời bảo đảm state IN_FLIGHT có cơ chế phục hồi.

## 19. WorkManager: lập lịch xử lý outbox

Một WorkRequest xử lý các lệnh của account A:

~~~kotlin
fun scheduleSync(
    manager: WorkManager,
    accountId: String
) {
    val request =
        OneTimeWorkRequestBuilder<SyncQueueWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setInputData(
                workDataOf("account_id" to accountId)
            )
            .build()

    manager.enqueueUniqueWork(
        "sync:" + accountId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

Ví dụ cần import WorkManager và một `SyncQueueWorker` do ứng dụng xây dựng. Data chỉ mang account scope, không mang token hoặc toàn bộ payload.

### 19.1. KEEP giúp giảm job trùng, không bảo đảm không mất wakeup

Một race:

~~~text
Worker đang chạy, vừa quét thấy queue rỗng.
UI commit lệnh C102.
Scheduler enqueueUniqueWork(... KEEP ...).
WorkManager thấy Worker cũ chưa kết thúc, không thêm job mới.
Worker cũ trả Success.
C102 có thể còn trong Room mà chưa có Worker được lịch.
~~~

Vì vậy cần **reconciliation**: quét outbox khi app khởi động, khi tài khoản đăng nhập, khi điều kiện mạng/phiên thay đổi hoặc theo một lần kiểm tra định kỳ phù hợp; đồng thời thiết kế scheduler để việc xuất hiện lệnh mới trong khi Worker sắp kết thúc không bị quên.

Dùng policy khác như APPEND_OR_REPLACE cũng có hệ quả, ví dụ tạo chuỗi quá nhiều WorkRequest. Không có một enum WorkManager nào thay thế hoàn toàn việc thiết kế tín hiệu đánh thức và nguồn sự thật Room.

### 19.2. CONNECTED không đồng nghĩa request sẽ thành công

Thiết bị có mạng nhưng DNS, TLS, captive portal hoặc server có thể lỗi. Worker phải kiểm tra phản hồi thực tế và phân loại lỗi. Không báo “đồng bộ xong” chỉ vì network constraint đạt.

### 19.3. Giới hạn số lệnh mỗi lần chạy

Một Worker không nhất thiết xử lý vô hạn command trong một lần chạy; hệ điều hành có thể dừng worker. Chọn batch size/thời gian phù hợp và bảo đảm có cơ chế lên lịch tiếp nếu vẫn còn lệnh. Đừng giữ một vòng while vô hạn làm cạn pin hoặc giữ database bận.

## 20. Khung CoroutineWorker và processor

Ví dụ hướng tổ chức:

~~~kotlin
enum class ProcessResult {
    ACKED,
    CONFLICT_RECORDED,
    RETRY_LATER,
    WAITING_FOR_AUTH,
    PERMANENT_ERROR_RECORDED,
    NO_MORE_WORK
}

class SyncQueueWorker(
    context: Context,
    params: WorkerParameters,
    private val processor: SyncCommandProcessor
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val owner = inputData.getString("account_id")
            ?: return Result.failure()

        try {
            while (!isStopped) {
                when (processor.processNext(owner)) {
                    ProcessResult.ACKED,
                    ProcessResult.CONFLICT_RECORDED,
                    ProcessResult.PERMANENT_ERROR_RECORDED ->
                        continue

                    ProcessResult.RETRY_LATER ->
                        return Result.retry()

                    ProcessResult.WAITING_FOR_AUTH,
                    ProcessResult.NO_MORE_WORK ->
                        return Result.success()
                }
            }
            return Result.retry()
        } catch (error: CancellationException) {
            throw error
        }
    }
}
~~~

Đây là **khung thuật toán**, chưa phải file build độc lập: `SyncCommandProcessor` cần khai báo; các import và DI/WorkerFactory phải được cấu hình. Một Worker với constructor thêm `processor` không thể được WorkManager tạo mặc định nếu không có factory phù hợp.

`Result.success()` ở nhánh WAITING_FOR_AUTH chỉ có nghĩa **lần chạy Worker đã kết thúc**, không có nghĩa lệnh trong Room đã ACK. Khi phiên A được xác thực lại, ứng dụng phải có đường kích hoạt đồng bộ tiếp.

## 21. ACK nguyên tử và race với bản sửa mới

Giả sử:

~~~text
T0: A/N42 remoteRevision=7, localRevision=12, pending=true.
T1: C101 localRevision=12 đang IN_FLIGHT.
T2: Người dùng sửa tiếp -> localRevision=13, pending=true.
T3: Server ACK C101, serverRevision=8.
~~~

Sau ACK, điều đúng là:

- C101 được đánh dấu `ACKED`.
- `remoteRevision` phản ánh revision server đã xác nhận theo contract.
- `localRevision` vẫn là 13.
- `pendingSync` **vẫn true**, vì bản localRevision 13 chưa được xác nhận.
- C102, nếu tồn tại và chưa gửi, được xử lý base phụ thuộc phù hợp.

Một câu SQL sai:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = 'A'
  AND noteId = 'N42';
~~~

Câu này xóa pending ngay cả khi note vừa được sửa sau lúc C101 gửi đi.

### 21.1. Cách bảo vệ

Trong transaction ACK, kiểm tra `note.localRevision == command.localRevision`, trạng thái các command phụ thuộc và owner trước khi bỏ pending. Hoặc tính pending từ trạng thái outbox thay vì một cột Boolean.

Nếu vẫn lưu cột `pendingSync` để tối ưu UI, cần cập nhật nó transactionally cùng outbox; có thể bổ sung reconciliation khi dữ liệu bị lệch sau migration/crash.

### 21.2. Không phát lại payload cũ lên Room khi ACK

Nếu localRevision đã thành 13, không dùng response C101 chứa title của revision 12 để ghi đè title đang nhập. ACK C101 có thể cập nhật metadata serverRevision, nhưng không được thay thế nội dung local mới hơn nếu chưa có chính sách merge.

## 22. Mất phản hồi sau khi server đã commit

Một timeout có thể xảy ra:

1. Trước khi request rời điện thoại.
2. Trong lúc server đang xử lý.
3. Sau khi server đã commit, nhưng trước khi response đến client.

Client không thể chỉ nhìn exception để biết trường hợp nào đã xảy ra. Vì vậy **retry cùng commandId và cùng payload** là lựa chọn quan trọng.

~~~text
C101 gửi lần 1 -> server commit revision 8 -> response mất.
C101 gửi lần 2 -> server nhận diện (A,C101) đã xử lý.
Server trả ACK cũ hoặc kết quả idempotent tương đương.
Client đánh dấu ACKED.
~~~

Nếu tạo C102 chỉ để retry, server có thể xem đó là ý định khác và tăng revision hoặc sinh side effect một lần nữa.

### 22.1. API truy vấn trạng thái lệnh

Một backend có thể bổ sung:

~~~http
GET /v1/accounts/A/sync-commands/C101
Authorization: Bearer <access-token>
~~~

API này giúp hỏi kết quả của command đã gửi, nhưng không phải thiết kế bắt buộc. Nó vẫn phải kiểm tra quyền xem trạng thái lệnh, có hợp đồng lưu ledger và trả kết quả phù hợp khi không biết ID.

## 23. Xử lý xung đột thay vì client-wins mù

Nếu server đã ở revision 8 trước khi nhận C101 base 7, C101 không được áp dụng.

Quy trình:

~~~mermaid
flowchart TD
    Error["C101 conflict: base 7, remote 8"] --> Fetch["Tải bản remote hiện tại<br/>với quyền hợp lệ"]
    Fetch --> Compare["So sánh base/local/remote"]
    Compare --> Choice{"Có thể merge an toàn?"}
    Choice -->|Có| Merge["Tạo nội dung hợp nhất"]
    Choice -->|Không| User["Cho người học chọn phiên bản"]
    Merge --> New["Tạo command mới, base hiện tại"]
    User --> New
    User --> Discard["Chọn bỏ bản local theo policy"]
    New --> Tx["Room transaction + outbox"]
~~~

Nếu hai thiết bị sửa **cùng đoạn văn**, không có một quy tắc merge tự động luôn giữ được ý định của cả hai. Có thể trình bày ba phiên bản: base, local và remote, sau đó cho người học chọn hoặc kết hợp.

Không đổi base của C101 thành 8 rồi retry cùng commandId. Hãy tạo một command mới có base thật của server và payload sau giải quyết.

### 23.1. Lệnh phụ thuộc phải chờ

Nếu C102 đang WAITING_BASE sau C101, khi C101 conflict thì C102 **không được tự gửi**. Một note khác như A/N43 có thể tiếp tục nếu độc lập và account vẫn có quyền.

### 23.2. Revision không nhất thiết tăng một

Ví dụ server trả revision 8 chỉ là số minh họa. Ở hệ thống thực, dùng revision hoặc ETag do API trả; không tự đoán server sẽ luôn dùng 7→8→9.

## 24. CREATE offline và DELETE offline

### 24.1. CREATE

Một ghi chú mới tạo khi offline có thể có:

~~~text
accountId=A
noteId=UUID do client cấp (nếu server cho phép)
commandId=C501
kind=CREATE
baseRevision=null
payload=note snapshot
~~~

Server cần idempotency để retry CREATE không tạo hai ghi chú. Nếu server cấp note ID, lưu `localNoteId` bất biến và mapping `remoteNoteId` khi ACK thay vì đổi tất cả khóa cục bộ một cách không kiểm soát.

### 24.2. DELETE

Một note xóa offline có thể dùng tombstone `locallyDeleted=true`. Giữ dữ liệu cần thiết cho DELETE command đến khi server ACK. Nếu xóa vật lý note và toàn bộ outbox trước khi mạng trở lại, server sẽ không biết phải xóa gì.

DELETE cũng có thể conflict nếu revision đã đổi. Chính sách “xóa luôn thắng” không nên được tự áp dụng nếu sản phẩm chưa quy định.

### 24.3. Không tái sử dụng ID tùy tiện

Nếu note N42 đã xóa rồi server tạo một note mới cũng mang N42, command cũ có thể vô tình chạm note mới. Hợp đồng cần identity generation hoặc quy định ID không tái sử dụng, cùng revision/tombstone semantics đủ chống vấn đề ABA.

## 25. Đổi tài khoản, phân quyền và bảo mật outbox

Một lỗi nguy hiểm:

~~~text
1. A lưu ghi chú A/N42; outbox có C101.
2. Người học đăng xuất A, đăng nhập B.
3. WorkManager chạy job cũ của A.
4. Worker lấy token global hiện tại là token B.
5. Worker gửi payload A/N42 bằng quyền B.
~~~

Dù backend chuẩn phải từ chối, ứng dụng không nên tạo request sai phiên. Cần:

- Account scope rõ trong từng lệnh, DAO và trạng thái WorkManager.
- Lấy credential phù hợp với account đã được cấp quyền.
- Dừng/hoãn/hủy lệnh A theo chính sách khi account A không còn quyền.
- Không dùng token B thay thế token A.
- Backend kiểm tra principal, account và note ở mọi thao tác.
- Khi B đăng nhập, root UI không hiển thị snapshot A do cached StateFlow/back stack.
- Có chính sách giữ/xóa dữ liệu offline của account đăng xuất, đặc biệt với bản nháp chưa sync.

### 25.1. Không lưu token trong Room command

Outbox có thể sống nhiều ngày. Không đưa access token vào `payloadJson`, WorkManager Data, unique work name hoặc log. Worker lấy token qua tầng bảo mật khi thực thi; nếu không có phiên hợp lệ, giữ command ở trạng thái chờ.

### 25.2. Outbox chứa dữ liệu riêng tư

Payload có thể là nội dung ghi chú học tập. Cần xem xét mã hóa lưu trữ theo threat model, backup, chính sách xóa, thời hạn giữ ACKED payload và không ghi nội dung nhạy cảm vào crash report/analytics.

Nếu có tệp đính kèm lớn, không nhét toàn bộ bytes vào WorkManager Data hoặc một JSON không kiểm soát. Lưu tham chiếu bền vững tới dữ liệu được quản lý an toàn và bảo đảm Worker có quyền đọc tệp khi chạy về sau.

## 26. ViewModel và Jetpack Compose quan sát trạng thái hàng đợi

UI nên nhận trạng thái từ Room, không tự giữ một Boolean `isSynced` trong Composable:

~~~kotlin
data class SyncSummaryUiState(
    val pendingCount: Int = 0,
    val inFlightCount: Int = 0,
    val conflictCount: Int = 0,
    val waitingAuthCount: Int = 0
)

interface SyncQueueRepository {
    fun observeSummary(
        accountId: String
    ): Flow<SyncSummaryUiState>
}
~~~

ViewModel:

~~~kotlin
class SyncStatusViewModel(
    repository: SyncQueueRepository,
    accountId: String
) : ViewModel() {

    val summary: StateFlow<SyncSummaryUiState> =
        repository.observeSummary(accountId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = SyncSummaryUiState()
            )
}
~~~

Một Composable trình bày:

~~~kotlin
@Composable
fun SyncStatusPanel(
    state: SyncSummaryUiState
) {
    when {
        state.conflictCount > 0 ->
            Text("Có thay đổi cần xử lý xung đột")

        state.waitingAuthCount > 0 ->
            Text("Cần đăng nhập lại để đồng bộ")

        state.inFlightCount > 0 ->
            Text("Đang đồng bộ")

        state.pendingCount > 0 ->
            Text("Đã lưu trên thiết bị, chờ đồng bộ")

        else ->
            Text("Không có thay đổi đang chờ")
    }
}
~~~

Các chuỗi trên minh họa trạng thái; ứng dụng đa ngôn ngữ nên dùng `stringResource()` và `pluralStringResource()` khi có số lượng.

**Lưu ý:** nếu `pendingCount=0` nhưng còn command CONFLICT hoặc FAILED_PERMANENT, không được báo “Đã đồng bộ hết”. Trạng thái “đã đồng bộ” phải dựa trên tất cả command chưa giải quyết, không chỉ PENDING.

### 26.1. Room và Paging là nguồn hiển thị

Khi một note cập nhật `pendingSync`, Room Flow hoặc PagingSource phát thay đổi để Compose cập nhật badge. Không cần Worker trực tiếp điều khiển UI hay `NavController`; việc đóng màn hình không làm lệnh biến mất.

## 27. Migration từ pendingSync Boolean sang outbox

Ứng dụng cũ có thể chỉ lưu:

~~~kotlin
data class OldNote(
    val accountId: String,
    val noteId: String,
    val content: String,
    val pendingSync: Boolean
)
~~~

Khi thêm bảng outbox, những note cũ `pendingSync=true` sẽ không tự có command. Migration phải:

1. Kiểm tra owner có đáng tin hay không.
2. Xác định loại lệnh CREATE/UPDATE/DELETE và snapshot cần gửi.
3. Phân biệt local ID với remote ID nếu đã từng tạo offline.
4. Tìm baseRevision thật hoặc có cơ chế hòa giải, **không gán 0 tùy tiện**.
5. Backfill commandId ổn định và tránh tạo trùng khi bootstrap chạy lại.
6. Cập nhật foreign keys/indices và transaction Room.
7. Khởi động reconciliation để phát hiện hàng đợi cần gửi.
8. Test nâng cấp từ database thực tế cũ.

Nếu schema cũ **không lưu baseRevision**, không thể suy ra an toàn phiên bản mà note được sửa dựa vào chỉ từ cờ pending. Có thể cần policy xác minh server/giải quyết xung đột trước khi gửi thay vì giả vờ đó là version 0.

## 28. Quan sát vận hành và hiệu năng

Một outbox đang hoạt động lâu dài cần số liệu chẩn đoán mà không làm lộ dữ liệu:

| Chỉ số | Tại sao cần |
|---|---|
| Số command chưa ACK theo account | Theo dõi backlog |
| Tuổi command cũ nhất | Phát hiện bị kẹt |
| Số CONFLICT | Biết mức độ cần giải quyết |
| Số WAITING_AUTH | Phát hiện thiếu phiên |
| Tỷ lệ retry thành công | Đánh giá độ ổn định mạng |
| Số lease hết hạn | Phát hiện crash/recovery bất thường |
| Duplicate commandId khác payload | Phát hiện vi phạm idempotency |
| Account mismatch bị chặn | Tìm lỗi scope và bảo mật |

Không gửi toàn bộ nội dung ghi chú, token hoặc command payload lên analytics. Thống kê tổng hợp và mã lỗi đã redacted thường hữu ích hơn log thô.

### 28.1. Không đồng nhất Worker Success với queue đã xử lý xong

`Result.success()` chỉ nói lần chạy Worker kết thúc theo logic đã viết. Nó có thể kết thúc khi không có lệnh **chạy được ngay**, dù còn WAITING_AUTH, WAITING_BASE hoặc CONFLICT. Màn hình phải đọc trạng thái nghiệp vụ từ Room, không suy “đã đồng bộ” chỉ từ WorkInfo SUCCEEDED.

### 28.2. Giữ queue vừa đủ nhỏ

Nếu autosave mỗi ký tự tạo một UPDATE riêng, queue có thể tăng mạnh. Cân nhắc debounce autosave và gom những UPDATE **chưa từng được gửi** theo quy tắc an toàn, nhưng không sửa payload của command đã IN_FLIGHT để giảm số lượng row.

## 29. Ma trận kiểm thử quan trọng

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Lưu offline | Ghi note và command trong transaction | Cả hai còn sau restart |
| Insert command lỗi | Gây unique constraint | Note rollback, không báo đã lưu |
| Trùng commandId | Insert A/C101 lần hai | Unique constraint chặn |
| Note ID trùng giữa account | A/N42 và B/N42 | Không đọc/ghi lẫn |
| ACK thành công | Base đúng, quyền đúng | Command ACKED, remoteRevision cập nhật |
| Mất ACK sau commit | Server đã áp dụng C101 | Retry cùng ID, không có hiệu ứng lần hai |
| Cùng commandId khác payload | Server đã thấy C101 | Từ chối vi phạm idempotency |
| Base 7, server 8 | Gửi C101 | CONFLICT, giữ bản nháp |
| Hai sửa offline | C101 rồi C102 | C102 không vượt C101 |
| Lệnh note khác | N42 xung đột, N43 chờ | N43 vẫn xử lý theo policy |
| ACK localRev12 sau edit localRev13 | Server trả ACK cũ | pending vẫn true |
| Worker chết IN_FLIGHT | Lease hết hạn | Reclaim và retry an toàn |
| Logout A, login B | Queue A vẫn có lệnh | Không dùng token B gửi note A |
| API 401/403 | Phiên thiếu quyền | Chờ auth hoặc lỗi; không retry mù |
| API 429/503 | Lỗi tạm | Backoff/retry an toàn |
| API 409/412 | Xung đột | Không lặp retry vô hạn |
| Tạo ghi chú offline | CREATE retry | Không tạo hai note |
| Xóa ghi chú offline | Tombstone chưa ACK | Không mất dữ liệu cần đồng bộ |
| Crash sau Room commit | Chưa schedule worker | Reconciliation vẫn tìm được |
| Lost wakeup với KEEP | Lệnh đến khi worker sắp Success | Lệnh mới vẫn được schedule về sau |
| Đổi phiên khi request đang chạy | A -> B | Không ghi dữ liệu A vào UI B |
| WorkManager bị hệ thống dừng | Worker chưa ACK | Lệnh không mất và có recovery |

## 30. Unit test và database transaction test

Test định danh lệnh:

~~~kotlin
data class CommandKey(
    val accountId: String,
    val commandId: String
)

@Test
fun commandKeyContainsAccountScope() {
    val a = CommandKey("A", "C101")
    val b = CommandKey("B", "C101")
    assertNotEquals(a, b)
}
~~~

Test transaction với Room in-memory:

~~~kotlin
@Test
fun noteAndOutboxCommitTogether() = runTest {
    // Chuẩn bị A/N42 đã tồn tại.
    // Ép commandDao.insert() bị lỗi unique constraint
    // trong database.withTransaction { ... }.

    val before = noteDao.find("A", "N42")

    // Thực hiện save qua repository, kỳ vọng lỗi.
    // Đọc lại note và bảng command.

    val after = noteDao.find("A", "N42")
    assertEquals(before, after)
    // Không xuất hiện một bản nháp chỉ ghi một nửa.
}
~~~

Đây là dàn ý test, cần DAO và fixture Room đầy đủ; thứ tự `before`/thao tác lỗi phải được đặt chính xác trong file test thực tế.

### 30.1. Test revision race

~~~text
Given:
  Note A/N42 remoteRevision=7, localRevision=12.
  C101 localRevision=12, base=7 đang IN_FLIGHT.

When:
  Người học sửa tiếp -> localRevision=13.
  Server ACK C101 với serverRevision=8.

Then:
  C101 = ACKED.
  Note.localRevision = 13.
  Note.pendingSync = true.
  Lệnh cho revision 13 vẫn cần được gửi.
~~~

### 30.2. Test thứ tự

~~~text
Queue:
  q1 A/N42 C101 PENDING
  q2 A/N42 C102 WAITING_BASE
  q3 A/N43 C201 PENDING

Expected:
  C101 có thể claim.
  C102 chưa thể gửi.
  Nếu C101 CONFLICT, C102 vẫn chờ.
  C201 được xử lý độc lập.
~~~

### 30.3. Test lost ACK với fake server

~~~text
1. C101 được gửi, fake server commit và lưu ledger.
2. Fake network ném IOException trước response.
3. WorkManager retry cùng C101.
4. Fake server tìm thấy ledger, trả kết quả đã commit.
5. Assert server chỉ áp dụng một hiệu ứng nghiệp vụ.
6. Assert command cuối cùng ACKED.
~~~

Nếu test chỉ đếm số HTTP requests, không thể kết luận lệnh có bị áp dụng hai lần hay không. Phải kiểm tra **số lần thay đổi nghiệp vụ được commit** trong fake server.

### 30.4. Test crash/lease recovery

~~~text
1. Worker claim C101 và ghi lease.
2. Worker gửi HTTP; giả lập tiến trình dừng.
3. Khởi tạo lại processor.
4. Reclaim C101 sau điều kiện lease.
5. Retry với cùng commandId.
6. Server dedupe hoặc thực thi một lần.
7. Outbox không kẹt IN_FLIGHT mãi.
~~~

Cũng cần test race khi worker cũ có thể hoàn tất request sau khi worker mới reclaim. Trạng thái ACK trên client phải được điều kiện hóa theo owner token/generation hoặc cơ chế tương đương để tránh ghi đè sai.

## 31. Bài thực hành: đồng bộ ghi chú đa tài khoản

**Bối cảnh giả định:** ứng dụng học tập Android dùng Kotlin, Compose, ViewModel, Room và WorkManager, có nhiều tài khoản trên cùng thiết bị. Backend kiểm tra quyền theo account, hỗ trợ idempotency bằng `(accountId, commandId)` và revision cho cập nhật ghi chú.

Dữ liệu ban đầu:

| Thông tin | Giá trị |
|---|---|
| Account đang sử dụng | A |
| Ghi chú | N42 |
| Revision server | 7 |
| Revision local | 11 |
| Tiêu đề ban đầu | “Kotlin Coroutine” |
| Trạng thái mạng | Offline |

Người học lưu tiêu đề “Coroutine cơ bản”, tạo **C101** với localRevision 12. Tiếp đó sửa thành “Coroutine và Flow”, tạo ý định **C102** với localRevision 13, khi C101 vẫn chưa ACK.

### Phần A — Mô hình dữ liệu

1. Tạo `NoteKey` và `CommandKey`; giải thích tại sao chúng khác nhau.
2. Khai báo Room `NoteEntity` và `SyncCommandEntity` có account, noteId, commandId, baseRevision, localRevision, payload và state.
3. Thiết kế transaction lưu ghi chú và command cùng lúc.
4. Mô tả cách khôi phục khi app chết sau commit nhưng trước schedule WorkManager.

### Phần B — Xử lý phụ thuộc và xung đột

1. Xác định base của C101.
2. Chọn chính sách gom C101 chưa gửi hoặc giữ C102 WAITING_BASE.
3. Nếu C101 được ACK với serverRevision 8, C102 dùng base nào?
4. Nếu C101 conflict vì server đã lên revision 8 trước khi nhận, C102 có được gửi không?
5. Nêu vì sao không sửa payload/base của C101 rồi retry cùng commandId.

### Phần C — WorkManager và API

1. Viết cấu trúc JSON gửi `accountId`, `commandId`, `noteId`, `kind`, `baseRevision` và payload.
2. Mô tả ledger server để chống áp dụng lặp khi ACK bị mất.
3. Thiết kế claim có điều kiện và recovery cho IN_FLIGHT.
4. Xử lý các lỗi: timeout, 401, 403, 409/412 và 5xx.
5. Khi A đăng xuất và B đăng nhập, làm thế nào để lệnh A không dùng token B?
6. Đề xuất reconciliation cho trường hợp lost wakeup dùng KEEP.

### Phần D — UI và kiểm thử

1. Hiển thị “Đã lưu trên thiết bị” sau transaction.
2. Phân biệt PENDING, IN_FLIGHT, CONFLICT và WAITING_AUTH.
3. Test ACK cũ sau khi localRevision đã tăng.
4. Test hai tài khoản có cùng noteId nhưng payload khác nhau.
5. Test server commit trước khi ACK bị mất.
6. Test app bị dừng khi lệnh IN_FLIGHT và quay lại sau đó.

### Gợi ý tự đối chiếu

~~~text
NoteKey = (A, N42)
CommandKey C101 = (A, C101)
C101: UPDATE, base=7, localRevision=12

Nếu giữ chuỗi phụ thuộc:
  C102: UPDATE, base=null, localRevision=13, WAITING_BASE

Sau khi C101 ACK với serverRevision=8:
  C101 = ACKED
  C102 được gắn base=8 trước khi gửi
  Note còn pending cho đến khi C102 ACK

Nếu C101 CONFLICT:
  Giữ bản nháp local.
  C102 vẫn chờ.
  Tải remote revision hiện tại theo quyền hợp lệ.
  Giải quyết xung đột, tạo command mới nếu cần.
~~~

Các bài kiểm thử **server đã sửa thành revision 8 trước C101** và **server đã áp dụng C101 nhưng ACK bị mất** là **hai ca độc lập**. Đừng cộng dồn như thể cả hai luôn xảy ra trong cùng một request.

## 32. Checklist triển khai

- [ ] Lệnh được lưu bền vững trong Room.
- [ ] Mỗi lệnh chứa accountId, commandId, noteId và base theo hợp đồng.
- [ ] Có localRevision hoặc cơ chế theo dõi snapshot đã gửi.
- [ ] commandId không thay khi retry cùng ý định.
- [ ] Server dedupe idempotency theo phạm vi chính xác và kiểm tra fingerprint.
- [ ] Note và command được ghi trong cùng transaction.
- [ ] UPDATE/DELETE chưa có base hợp lệ không được ghi đè mù.
- [ ] Lệnh phụ thuộc trên cùng note giữ đúng thứ tự.
- [ ] Có claim nguyên tử và recovery cho IN_FLIGHT.
- [ ] Lỗi timeout retry cùng commandId; 409/412 không retry mù.
- [ ] ACK chỉ xóa pending của bản đã được xác nhận.
- [ ] WorkManager Data không chứa token hoặc payload lớn.
- [ ] Scheduler không làm mất lệnh do commit-trước-schedule hoặc lost wakeup.
- [ ] Đổi account không khiến lệnh A gửi bằng credential B.
- [ ] CREATE, UPDATE, DELETE có semantics/idempotency thích hợp.
- [ ] UI không coi Worker Success là mọi bản nháp đã sync.
- [ ] Migration dữ liệu cũ không tự bịa baseRevision.
- [ ] Đã kiểm thử rollback, duplicate, conflict, crash và retry.
- [ ] Có chính sách bảo mật, xóa và giữ dữ liệu outbox.
- [ ] Đã kiểm tra dung lượng backlog, pin và hiệu năng trên thiết bị.

## 33. Tài liệu tham khảo

- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững, constraints và retry.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, enqueue policy và theo dõi công việc.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/androidx/work/CoroutineWorker): xử lý công việc bằng Kotlin coroutine.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu cục bộ và transaction.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): bảo đảm nguyên tử khi cập nhật nhiều bảng.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn sự thật cục bộ và chiến lược đồng bộ.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): phát trạng thái qua ViewModel.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): `If-Match`, HTTP conditions và status codes.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): kiểm tra quyền theo object.
- [IETF — Idempotency-Key header draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/): tham khảo semantics idempotency key; kiểm tra phiên bản đặc tả khi triển khai.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): xử lý hủy coroutine chính xác.

**Ghi nhớ:** lệnh chờ đồng bộ là **một ý định nghiệp vụ bền vững**. `accountId` giữ phạm vi chủ sở hữu, `commandId` giúp server nhận diện retry của cùng ý định và `baseRevision` bảo vệ khỏi ghi đè dữ liệu mới hơn. Hãy lưu note cùng outbox trong **một transaction Room**, để **WorkManager** xử lý khi điều kiện cho phép, kiểm tra quyền và idempotency ở server, không làm mất bản nháp khi conflict và chỉ đánh dấu đồng bộ xong sau **ACK đúng command và đúng phiên bản**.
