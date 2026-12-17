# Kiểm tra Room hoàn tác cả ghi chú và lệnh chờ nếu một lần ghi thất bại

Người học sửa nội dung ghi chú trong ứng dụng **Study Notes** khi thiết bị đang **ngoại tuyến**. Một thao tác **Lưu** phải làm hai việc bền vững: ghi phiên bản mới của ghi chú vào **Room** và tạo một lệnh chờ trong **outbox** để **WorkManager** đồng bộ sau. Nếu ứng dụng chỉ ghi ghi chú thành công rồi lỗi trước khi tạo lệnh chờ, giao diện sẽ thấy bản mới nhưng server không bao giờ nhận được thay đổi. Nếu tạo lệnh chờ thành công nhưng phần ghi chú bị lỗi, WorkManager có thể gửi nội dung không tương ứng với trạng thái local. Cả hai đều là lỗi nhất quán dữ liệu.

Bài học này chứng minh cách dùng **Room transaction** để đạt quy tắc **cùng thành công hoặc cùng hoàn tác** và cách **kiểm thử bằng lỗi được chèn có chủ đích** ở giữa những lệnh SQL. Đây là bài thuộc chương **Kiểm thử dữ liệu** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android bằng **Kotlin/Jetpack Compose**, tổ chức **ViewModel và luồng dữ liệu**, lưu bằng **Room**, đồng bộ khi mất mạng bằng **WorkManager**, kiểm thử trên thiết bị và chuẩn bị phát hành qua **Google Play**.

**Bất biến của bài:** Với một hành động Save tạo phiên bản `v5` và lệnh `R5`, **hoặc** Room commit **cả v5 và R5**, **hoặc** giữ nguyên ghi chú `v4` và **không có R5**. Không có trạng thái bền vững “ghi chú v5 nhưng thiếu R5” hay “R5 đã có nhưng ghi chú vẫn v4” do một lần ghi bị thất bại.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn sẽ có thể:

1. Giải thích ý nghĩa **atomicity** của một Room transaction đối với **Note + OutboxCommand**.
2. Phân biệt **lỗi khi cập nhật note**, **lỗi khi thêm command**, **exception được chèn sau một lệnh SQL**, **coroutine cancellation** và **crash sau khi transaction đã commit**.
3. Thiết kế Entity/DAO có **account scope**, **local revision**, **operation ID** và **payload snapshot** để kiểm đúng dữ liệu đã ghi.
4. Sử dụng `RoomDatabase.withTransaction { ... }` hoặc `@Transaction` để buộc hai lệnh ghi thành một giao dịch.
5. Viết test **fail after note update**: xác nhận ghi chú cũ, revision cũ và outbox cũ vẫn nguyên, R5 không xuất hiện.
6. Viết test **fail after outbox insert**: xác nhận cả hai thao tác bị rollback dù đã chạy SQL INSERT.
7. Dùng ràng buộc khóa chính/unique và `OnConflictStrategy.ABORT` để kiểm tình huống insert outbox thất bại thật.
8. Kiểm **success path**: note lên v5, R5 PENDING với snapshot đúng v5 và không làm mất R4 đã tồn tại.
9. Phân biệt **SQLite/Room transaction** với việc lên lịch WorkManager hoặc gọi HTTP server — đây không thể cùng commit trong một SQLite transaction.
10. Thiết kế test ở các mức **unit**, **Room instrumentation/in-memory**, **Room file database**, **Repository**, **ViewModel/Compose** và **WorkManager** theo đúng năng lực từng lớp.
11. Tránh dùng `OnConflictStrategy.REPLACE`, swallow exception, catch `CancellationException`, hoặc “rollback bằng cách tự sửa lại” gây mất dữ liệu.
12. Giải bài thực hành với dữ kiện độc lập, kết quả kỳ vọng và các biến thể riêng.

## 2. Dữ kiện thống nhất: lưu v5 tạo lệnh R5

Dữ liệu dưới đây là **fixture giả lập tự chứa**. Chúng được dùng xuyên suốt bài để mọi assert và lời giải đối chiếu cùng một trạng thái.

| Thành phần | Trước thao tác lúc 09:00 |
| --- | --- |
| Ứng dụng | `com.example.studynotes` |
| Tài khoản đang thao tác | `scope-A` |
| Ghi chú đích | `note-17` |
| Tiêu đề ở Room | “Room cơ bản” |
| Nội dung ở Room | “Ghi chú phiên bản 4.” |
| `localRevision` | **4** |
| `syncedLocalRevision` | **3** |
| `serverRevision` | **12** |
| Thay đổi người dùng vừa nhập | title “Room và Flow”, content “Ghi chú phiên bản 5.” |
| Revision dự định sau Save | **5** |
| Operation ID dự định | `R5` |
| Lệnh dự định | `UPSERT_NOTE`, payload là snapshot của `note-17` revision **5** |
| Outbox đang tồn tại | `R4` PENDING, **thuộc note-16**, không bị Save này thay đổi |
| Tài khoản còn lại | `scope-B` có một `note-17` riêng, localRevision **2** |
| Kết nối | **OFFLINE**; không có HTTP trong transaction |
| Điểm lỗi của ca chính | **Sau UPDATE note-17 A, trước INSERT R5** |
| Kết quả bắt buộc khi thất bại | Note A vẫn v4; **không có R5**; R4 và dữ liệu B vẫn nguyên |

Mọi thao tác `save` trong bài hướng tới một câu lệnh nghiệp vụ: **cập nhật note đang có** và **thêm command**. Trường hợp “tạo note mới” cũng phải có cùng nguyên tắc, nhưng dùng `INSERT note` thay cho `UPDATE note`; xem biến thể cuối bài.

### Hai kết quả có thể chấp nhận

| Sau `save` | `note-17(A)` | `R5` ở outbox | `R4` cũ | Kết luận |
| --- | --- | --- | --- | --- |
| **COMMIT** | v5, title/content mới | Có, PENDING, snapshot v5 | Giữ nguyên | **Đúng** |
| **ROLLBACK** | v4, title/content cũ | **Không** | Giữ nguyên | **Đúng** |
| Ghi v5 nhưng thiếu R5 | v5 | Không | Không liên quan | **Sai — mất lệnh sync** |
| Có R5 nhưng note còn v4 | v4 | Có | Không liên quan | **Sai — lệch local/outbox** |
| R5 ghi vào scope-B | A có thể v5 | Sai owner | Không liên quan | **Sai — rò dữ liệu tài khoản** |
| R4 bị xóa vì Save R5 lỗi | Có thể bất kỳ | Bất kỳ | **Mất** | **Sai — sửa ngoài phạm vi** |

Một test chỉ assert “có exception” **chưa chứng minh rollback**. Cần đọc lại **cả note lẫn outbox** và so sánh trạng thái trước/sau.

## 3. Atomicity không phải “hai lệnh cùng nằm trong một hàm”

### Viết sai: cập nhật note rồi thêm command, không transaction

~~~kotlin
// PHẢN VÍ DỤ: hai thao tác độc lập, không cùng transaction.
suspend fun saveIncorrectly(
    dao: NotebookDao,
    request: EditNoteRequest,
    payload: String
) {
    dao.updateIfCurrent(
        scope = request.scope,
        noteId = request.noteId,
        expectedRevision = request.expectedRevision,
        nextRevision = request.expectedRevision + 1L,
        title = request.newTitle,
        content = request.newContent
    )

    // Process có thể dừng ngay tại đây.
    dao.insertOutbox(
        request.asOutboxCommand(payload)
    )
}
~~~

Một suspending function **không tự động** trở thành SQL transaction. Hai DAO methods riêng có thể mỗi cái đã commit khi method trả về. Nếu lệnh thứ hai bị exception, dữ liệu note đã ghi vẫn tồn tại. Trong ví dụ sai này còn thiếu kiểm `updateIfCurrent` đã sửa đúng một hàng hay chưa.

### Sửa đúng: cùng một ranh giới transaction

~~~text
Start Room transaction
    Read note(scope-A, note-17), kiểm version 4
    UPDATE note v4 → v5    (SQL đã chạy, CHƯA commit)
    INSERT outbox R5       (SQL đã chạy, CHƯA commit)
Commit
    note v5 + R5 cùng bền vững

Nếu lỗi tại bất kỳ bước nào TRƯỚC commit:
    Rollback toàn bộ SQL trong transaction
    note v4 + không R5
~~~

**Điểm phân biệt:** `UPDATE`/`INSERT` có thể thực thi thành công **bên trong** transaction nhưng dữ liệu chưa được commit bền vững. Với lỗi sau `INSERT R5` nhưng trước khi kết thúc transaction, SQLite vẫn phải rollback cả UPDATE và INSERT.

### Điều transaction không bao gồm

- `WorkManager.enqueueUniqueWork`: WorkManager có database/lifecycle riêng.
- HTTP `POST /notes` hay phản hồi ACK server: thuộc hệ thống bên ngoài.
- Ghi tệp `filesDir` hoặc SAF provider: SQLite rollback không tự xóa/hoàn tác bytes ngoài SQLite.
- Gửi thông báo, navigation, haptic feedback, logging hoặc analytics.
- Thay đổi StateFlow/SharedPreferences/Compose state ngoài transaction mà không có cơ chế phù hợp.

**Hợp đồng đúng:** Room transaction chịu trách nhiệm **note + outbox**; việc đánh thức WorkManager chỉ làm **sau** commit, có **reconciliation** nếu app chết giữa hai bước.

## 4. ACID trong đúng phạm vi bài

ACID thường được giải thích là **Atomicity, Consistency, Isolation, Durability**:

| Tính chất | Ý nghĩa đối với Save note |
| --- | --- |
| **Atomicity** | UPDATE note và INSERT outbox cùng commit hoặc cùng rollback |
| **Consistency** | Ràng buộc schema/logic được duy trì; không lưu R5 thiếu note v5 do lỗi giữa transaction |
| **Isolation** | Thao tác SQL đồng thời không được nhìn một kết quả đã commit nửa vời như v5 chưa có R5 |
| **Durability** | Khi transaction được xác nhận commit, DB được thiết kế giữ dữ liệu theo cơ chế SQLite/Android trong điều kiện lưu trữ hợp lệ |

Trong thực tế, **ACID của Room/SQLite không biến một cuộc gọi HTTP thành transaction phân tán**. Khi server ACK mà client crash trước khi ghi nhận, cần **idempotency**, receipt và retry đúng operation ID; không đòi SQLite rollback request mạng đã rời thiết bị.

### Không nhầm isolation với thứ tự mọi sự kiện UI

Một observer Room Flow có thể nhận invalidation sau commit rồi chạy truy vấn khác thời điểm với một observer khác. Nếu ViewModel `combine` hai Flow riêng, UI đôi lúc có thể hiển thị **giá trị mới của một Flow và giá trị cũ của Flow kia** trong lúc cập nhật. Đó là vấn đề **kết hợp luồng/UI snapshot**, không chứng minh SQL transaction chỉ commit nửa chừng. Để kiểm atomicity, đọc cả hai bảng **trong cùng snapshot/transaction kiểm thử**, không suy luận chỉ từ hai Text đổi trước/sau trên Compose.

## 5. Các đường triển khai transaction của Room

| Cách | Dùng khi nào | Bẫy cần tránh |
| --- | --- | --- |
| `db.withTransaction { ... }` | Use case/Repository cần phối hợp nhiều DAO methods | Không gọi mạng/I/O dài; để exception/cancellation truyền ra |
| `@Transaction` trên DAO method | Nhiều query/insert/update tạo thành một nghiệp vụ DAO | Không gắn annotation một nơi nhưng thực tế gọi DAO khác ở ngoài |
| `@Transaction` trên truy vấn quan hệ | Muốn đọc dữ liệu quan hệ nhất quán khi Room cần nhiều query | Không suy đây là transaction cho toàn bộ Save use case khác |
| Không dùng transaction | Chỉ một SQL statement nguyên tử hoặc hai thao tác nghiệp vụ **không** cần nhất quán cùng nhau | Không đúng nếu save note bắt buộc kèm outbox |

Với bài này dùng `RoomDatabase.withTransaction { ... }` vì dễ tạo một ranh giới rõ trong Repository và chèn lỗi kiểm thử ở giữa hai thao tác.

Theo hợp đồng Room, transaction `withTransaction` được đánh dấu thành công khi khối hoàn tất bình thường; nếu **exception ném ra hoặc coroutine bị hủy**, transaction không được commit thành công. Không bắt exception trong khối rồi **tiếp tục trả success**, bởi khi đó Room có thể coi khối đã hoàn thành bình thường.

## 6. Schema Room: khóa theo tài khoản và revision

Schema mẫu dùng **một note hiện hành** và nhiều operation bền vững. Những class dưới đây là code Kotlin cho một **database ví dụ**, không yêu cầu project thực tự hạ phiên bản Room schema về 1.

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
    val title: String,
    val content: String,
    val localRevision: Long,
    val syncedLocalRevision: Long,
    val serverRevision: Long?
)

@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountScopeKey", "operationId"],
    indices = [
        Index(
            value = [
                "accountScopeKey",
                "noteId",
                "targetLocalRevision"
            ],
            unique = true
        ),
        Index(
            value = [
                "accountScopeKey",
                "state",
                "createdAtMillis"
            ]
        )
    ]
)
data class OutboxCommandEntity(
    val accountScopeKey: String,
    val operationId: String,
    val noteId: String,
    val targetLocalRevision: Long,
    val expectedServerRevision: Long?,
    val kind: String,          // UPSERT_NOTE trong ca này
    val payloadJson: String,   // Snapshot bất biến của v5
    val state: String,         // PENDING trong ca này
    val createdAtMillis: Long
)
~~~

**Giải thích ràng buộc:**

- `NoteEntity` khóa chính `(accountScopeKey, noteId)`: A và B có thể cùng dùng ID `note-17` mà không trộn dữ liệu.
- `OutboxCommandEntity` khóa chính `(accountScopeKey, operationId)`: gửi lại operation với cùng ID không tạo thêm hàng mới vô tình.
- Unique index `(accountScopeKey, noteId, targetLocalRevision)` thể hiện giả định **mỗi ghi chú chỉ có một lệnh UPSERT cho mỗi revision** trong ví dụ. Nếu ứng dụng có nhiều loại operation/attachments cho một revision, cần sửa thiết kế index theo hợp đồng thực.
- `payloadJson` là **snapshot cố định của version được lưu**, không phải tham chiếu để Worker lấy “content hiện tại” khi gửi R5; nếu user tạo R6 sau đó, R5 vẫn giữ payload v5.
- `syncedLocalRevision` không được tự đổi thành 5 khi người học chỉ **lưu offline**. Nó chỉ tiến sau receipt/ACK server hợp lệ.
- `serverRevision` là dữ liệu của lần đồng bộ trước; Save offline không đoán server đã lên revision mới.
- `createdAtMillis` chỉ để sắp xếp/diagnostics; không dùng làm idempotency key vì hai event có thể trùng thời điểm.
- `payloadJson` và title/content là dữ liệu riêng tư; không log toàn bản ghi outbox.

## 7. DAO: kiểm optimistic revision và dùng ABORT cho lệnh chờ

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface NotebookDao {

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNote(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountScopeKey = :scope
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun findNote(
        scope: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        UPDATE notes
        SET title = :title,
            content = :content,
            localRevision = :nextRevision
        WHERE accountScopeKey = :scope
          AND noteId = :noteId
          AND localRevision = :expectedRevision
        """
    )
    suspend fun updateIfCurrent(
        scope: String,
        noteId: String,
        expectedRevision: Long,
        nextRevision: Long,
        title: String,
        content: String
    ): Int

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOutbox(command: OutboxCommandEntity)

    @Query(
        """
        SELECT * FROM note_outbox
        WHERE accountScopeKey = :scope
        ORDER BY createdAtMillis, operationId
        """
    )
    suspend fun allCommands(scope: String): List<OutboxCommandEntity>

    @Query(
        """
        SELECT * FROM note_outbox
        WHERE accountScopeKey = :scope
          AND operationId = :operationId
        LIMIT 1
        """
    )
    suspend fun findCommand(
        scope: String,
        operationId: String
    ): OutboxCommandEntity?

    @Query(
        """
        SELECT COUNT(*) FROM note_outbox
        WHERE accountScopeKey = :scope
        """
    )
    suspend fun commandCount(scope: String): Int
}
~~~

**Tại sao `ABORT` mà không `REPLACE`?** Nếu `R5` bị trùng operation ID hoặc vi phạm unique index, ta muốn transaction **thất bại rồi rollback**, không muốn lặng lẽ thay row cũ/receipt cũ. `REPLACE` có thể xóa và thêm lại một row, phá ý nghĩa của một operation đang được Worker xử lý. `IGNORE` có thể khiến Save “thành công” mặc dù không tạo đúng command mới.

**Tại sao UPDATE có `expectedRevision`?** Một bản nháp UI dựa trên v4 có thể trở nên stale nếu thao tác khác đã ghi v5. Thay vì đè v5 bằng nội dung của một editor cũ, `updateIfCurrent` trả 0 và use case xử lý conflict. Việc kiểm phiên bản và thêm outbox phải nằm cùng transaction để tránh concurrent race.

## 8. Database và Repository: một Save nằm trong withTransaction

Định nghĩa kiểu request có owner và operation ID rõ ràng:

~~~kotlin
data class EditNoteRequest(
    val scope: String,
    val noteId: String,
    val expectedRevision: Long,
    val newTitle: String,
    val newContent: String,
    val operationId: String,
    val createdAtMillis: Long
)

data class SaveCommit(
    val scope: String,
    val noteId: String,
    val localRevision: Long,
    val operationId: String
)

enum class SaveStage {
    AFTER_NOTE_UPDATE,
    AFTER_OUTBOX_INSERT
}

interface NotePayloadEncoder {
    fun encode(
        noteId: String,
        title: String,
        content: String,
        localRevision: Long
    ): String
}
~~~

`NotePayloadEncoder` là một abstraction cho Kotlin Serialization/Moshi/JSON encoder của app. Production phải mã hóa/escape JSON đúng, validate payload schema và giữ output ổn định qua retry; **không** nối chuỗi JSON thô từ title/content chứa dấu ngoặc, ký tự xuống dòng hoặc dữ liệu người dùng.

Một helper dùng trong test/sandbox để tạo command từ request:

~~~kotlin
fun EditNoteRequest.asOutboxCommand(
    payload: String
): OutboxCommandEntity = OutboxCommandEntity(
    accountScopeKey = scope,
    operationId = operationId,
    noteId = noteId,
    targetLocalRevision = expectedRevision + 1L,
    expectedServerRevision = null, // Chỉ dùng khi hợp đồng không cần ETag.
    kind = "UPSERT_NOTE",
    payloadJson = payload,
    state = "PENDING",
    createdAtMillis = createdAtMillis
)
~~~

Ở phiên bản production, `expectedServerRevision` nên được điền từ snapshot note hiện tại nếu server dùng revision/ETag để chống ghi đè; trường `null` ở helper chỉ mô tả trường hợp server API cho phép lệnh không yêu cầu precondition. Không áp dụng bỏ điều kiện revision nếu backend thật bắt buộc.

Khai báo RoomDatabase minh họa:

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxCommandEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notebookDao(): NotebookDao
}
~~~

**Một bước rất quan trọng:** Save không gọi network hoặc WorkManager **bên trong** transaction. Đoạn Repository ở phần tiếp theo sẽ làm SQL trước, rồi đánh thức scheduler ở ngoài, sau khi commit.

## 9. Save use case: fail ở giữa thì cả note và outbox cùng rollback

Một seam nhỏ cho kiểm thử nhận tên **điểm sau lệnh ghi**. Trong production nó là no-op; trong instrumentation test, nó có thể ném exception tại một điểm xác định.

~~~kotlin
import androidx.room.withTransaction

class TransactionalSaveNoteRepository(
    private val db: NotebookDatabase,
    private val dao: NotebookDao,
    private val encoder: NotePayloadEncoder,
    private val onStage: suspend (SaveStage) -> Unit = {}
) {

    suspend fun save(request: EditNoteRequest): SaveCommit {
        require(request.scope.isNotBlank())
        require(request.noteId.isNotBlank())
        require(request.operationId.isNotBlank())
        require(
            request.expectedRevision >= 0L &&
                request.expectedRevision < Long.MAX_VALUE
        )

        val nextRevision = request.expectedRevision + 1L

        // Serialize payload từ input của hành động Save.
        // Không gọi network / disk file / WorkManager ở đây.
        val payload = encoder.encode(
            noteId = request.noteId,
            title = request.newTitle,
            content = request.newContent,
            localRevision = nextRevision
        )

        return db.withTransaction {
            val before = requireNotNull(
                dao.findNote(request.scope, request.noteId)
            ) { "Không tìm thấy ghi chú cần sửa" }

            check(before.localRevision == request.expectedRevision) {
                "Bản nháp dùng revision đã cũ"
            }

            val changed = dao.updateIfCurrent(
                scope = request.scope,
                noteId = request.noteId,
                expectedRevision = request.expectedRevision,
                nextRevision = nextRevision,
                title = request.newTitle,
                content = request.newContent
            )
            check(changed == 1) {
                "Ghi chú đã thay đổi bởi một transaction khác"
            }

            // Điểm kiểm thử A:
            // UPDATE đã chạy nhưng transaction chưa commit.
            onStage(SaveStage.AFTER_NOTE_UPDATE)

            // R5 mang snapshot đúng v5, cùng scope.
            dao.insertOutbox(
                request.asOutboxCommand(payload).copy(
                    expectedServerRevision = before.serverRevision
                )
            )

            // Điểm kiểm thử B:
            // Cả UPDATE lẫn INSERT đều đã chạy,
            // nhưng transaction vẫn chưa commit.
            onStage(SaveStage.AFTER_OUTBOX_INSERT)

            SaveCommit(
                scope = request.scope,
                noteId = request.noteId,
                localRevision = nextRevision,
                operationId = request.operationId
            )
        }
    }
}
~~~

**Đặt dấu transaction chính xác:** Toàn bộ `SELECT note → UPDATE note → INSERT outbox` nằm trong một `db.withTransaction { ... }`. Khi `onStage` ném `IllegalStateException` hoặc `CancellationException`, khối không hoàn tất bình thường, nên Room rollback các thay đổi SQL của khối. Nếu khối trả `SaveCommit`, Room kết thúc transaction bình thường và commit, trừ khi có lỗi/huỷ tại thời điểm hoàn tất.

**Không làm trong `catch`:**

~~~kotlin
// PHẢN VÍ DỤ: nuốt lỗi trong transaction.
db.withTransaction {
    dao.updateIfCurrent(/* ... */)
    try {
        dao.insertOutbox(/* ... */)
    } catch (error: Exception) {
        // Sai: không ném lại; transaction có thể commit
        // UPDATE note một mình nếu khối kết thúc bình thường.
    }
}
~~~

Nếu muốn chuyển exception thành một domain result, hãy làm **sau khi đã thoát khỏi transaction**, không biến lỗi insert thành “đã xử lý” trong khối.

### Chú ý với codec và payload

`NotePayloadEncoder` phải tạo được một payload bất biến tương ứng `nextRevision`; không nên đọc `NoteEntity` một lần nữa **sau khi transaction kết thúc** để làm R5 vì user có thể tạo R6 trong khi đó. Ở ví dụ, encode từ request rồi lưu cùng note/outbox dưới transaction.

Nếu payload chứa ảnh/âm thanh ngoài SQLite, **transaction chỉ bảo đảm phần database**, không rollback bytes file; lúc đó cần quy trình tệp tạm/rename/checkpoint riêng.

### Ví dụ encoder JSON cho ứng dụng thật

Nếu dự án đã cấu hình plugin Kotlin Serialization và thư viện `kotlinx-serialization-json`:

~~~kotlin
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

@Serializable
data class NoteUploadPayload(
    val noteId: String,
    val title: String,
    val content: String,
    val localRevision: Long
)

class JsonNotePayloadEncoder(
    private val json: Json = Json
) : NotePayloadEncoder {

    override fun encode(
        noteId: String,
        title: String,
        content: String,
        localRevision: Long
    ): String = json.encodeToString(
        NoteUploadPayload(
            noteId = noteId,
            title = title,
            content = content,
            localRevision = localRevision
        )
    )
}
~~~

Ở production, cần version payload/schema cho migration, validation/giới hạn kích thước, encryption theo policy và idempotency server, nhưng **không đưa Bearer token vào payload**. Nếu server dùng `expectedServerRevision`, giá trị đó đã được lấy từ note ở **trong** transaction và copy vào command.

## 10. Timeline lỗi tại chính điểm giữa UPDATE và INSERT

Dữ kiện ca chính giữ nguyên:

~~~text
09:00:00  Room:
          note-17(A) = v4, title "Room cơ bản",
                       content "Ghi chú phiên bản 4."
          outbox(A) = [R4(note-16, PENDING)]
          outbox không có R5
          note-17(B) = v2, không liên quan.

09:00:01  User A nhấn Lưu:
          EditNoteRequest(expectedRevision=4, operationId=R5).
          BEGIN Room transaction.

09:00:02  UPDATE note-17(A) → v5, title/content mới.
          SQL update thành công NHƯNG CHƯA COMMIT.

09:00:03  onStage(AFTER_NOTE_UPDATE) ném lỗi giả lập.
          INSERT R5 CHƯA ĐƯỢC THỰC THI.

09:00:04  withTransaction kết thúc bằng exception.
          Room/SQLite ROLLBACK.

09:00:05  Query lại Room:
          note-17(A) = v4, title/content cũ.
          outbox(A) chỉ còn R4 cũ, KHÔNG có R5.
          note-17(B) vẫn v2.
          syncedLocalRevision(A) vẫn 3,
          serverRevision(A) vẫn 12.
~~~

**Điểm khác biệt:** Trình gỡ lỗi có thể từng thấy dòng `UPDATE ...` chạy thành công ở 09:00:02. Điều đó **không** có nghĩa người dùng đã lưu v5 bền vững. Thành công nghiệp vụ chỉ khi **transaction commit**.

### Snapshot cần so trước/sau

| Field | Trước Save | Sau injected failure | Kỳ vọng |
| --- | --- | --- | --- |
| A.note-17.title | “Room cơ bản” | “Room cơ bản” | Không đổi |
| A.note-17.content | “Ghi chú phiên bản 4.” | “Ghi chú phiên bản 4.” | Không đổi |
| A.note-17.localRevision | 4 | 4 | Không tăng |
| A.note-17.syncedLocalRevision | 3 | 3 | Không đổi |
| A.note-17.serverRevision | 12 | 12 | Không đổi |
| A.outbox.R5 | Không có | Không có | Không có bản ghi mồ côi |
| A.outbox.R4 | PENDING | PENDING | Không bị xóa |
| B.note-17.localRevision | 2 | 2 | Account khác không ảnh hưởng |
| Backend/WorkManager | Chưa được gọi | Không được gọi bởi transaction này | Không có side effect ngoài SQL |

Một test có `assertFailsWith`/`runCatching` chỉ để xác nhận exception chưa đủ. Sau lỗi phải query lại Room và so đủ các field.

## 11. Kiểm thử ở mức Room instrumentation thay vì chỉ mock DAO

**Mock DAO** có thể chứng minh Repository gọi `update` rồi `insert` đúng thứ tự nhưng không tạo được một transaction SQLite thật để kiểm rollback. Muốn chứng minh Room hoàn tác cả hai thao tác, phải dùng **Room database** thật trong test (thường là Android instrumentation) hoặc cấu hình JVM/driver hỗ trợ đầy đủ theo phiên bản Room.

Ví dụ sau sử dụng **AndroidJUnit4 + AndroidX Test + Room in-memory database**. Đây là code cùng với Entities, DAO và Repository đã định nghĩa ở mục 6–9.

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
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
class AtomicNoteSaveRoomTest {

    private lateinit var db: NotebookDatabase
    private lateinit var dao: NotebookDao

    private val encoder = object : NotePayloadEncoder {
        override fun encode(
            noteId: String,
            title: String,
            content: String,
            localRevision: Long
        ): String = JSONObject()
            .put("noteId", noteId)
            .put("title", title)
            .put("content", content)
            .put("localRevision", localRevision)
            .toString()
    }

    private val request = EditNoteRequest(
        scope = "scope-A",
        noteId = "note-17",
        expectedRevision = 4L,
        newTitle = "Room và Flow",
        newContent = "Ghi chú phiên bản 5.",
        operationId = "R5",
        createdAtMillis = 1_700_000_000_005L
    )

    @Before
    fun setUp() = runBlocking {
        val context = ApplicationProvider
            .getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()
        dao = db.notebookDao()

        dao.insertNote(
            NoteEntity(
                accountScopeKey = "scope-A",
                noteId = "note-17",
                title = "Room cơ bản",
                content = "Ghi chú phiên bản 4.",
                localRevision = 4L,
                syncedLocalRevision = 3L,
                serverRevision = 12L
            )
        )
        dao.insertNote(
            NoteEntity(
                accountScopeKey = "scope-A",
                noteId = "note-16",
                title = "Ghi chú khác",
                content = "Không thuộc Save R5.",
                localRevision = 1L,
                syncedLocalRevision = 0L,
                serverRevision = null
            )
        )
        dao.insertNote(
            NoteEntity(
                accountScopeKey = "scope-B",
                noteId = "note-17",
                title = "Riêng B",
                content = "Không chia sẻ sang A.",
                localRevision = 2L,
                syncedLocalRevision = 2L,
                serverRevision = 9L
            )
        )
        dao.insertOutbox(
            OutboxCommandEntity(
                accountScopeKey = "scope-A",
                operationId = "R4",
                noteId = "note-16",
                targetLocalRevision = 1L,
                expectedServerRevision = null,
                kind = "UPSERT_NOTE",
                payloadJson = "{\"noteId\":\"note-16\"}",
                state = "PENDING",
                createdAtMillis = 1_700_000_000_004L
            )
        )
    }

    @After
    fun tearDown() {
        db.close()
    }

    private fun newRepository(
        onStage: suspend (SaveStage) -> Unit = {}
    ) = TransactionalSaveNoteRepository(
        db = db,
        dao = dao,
        encoder = encoder,
        onStage = onStage
    )

    @Test
    fun failureAfterNoteUpdateRollsBackBothTables() = runBlocking {
        val beforeA = requireNotNull(
            dao.findNote("scope-A", "note-17")
        )
        val beforeB = requireNotNull(
            dao.findNote("scope-B", "note-17")
        )
        val beforeCommands = dao.allCommands("scope-A")

        val repo = newRepository { stage ->
            if (stage == SaveStage.AFTER_NOTE_UPDATE) {
                error("INJECTED_AFTER_NOTE_UPDATE")
            }
        }

        val result = runCatching { repo.save(request) }
        assertTrue(result.isFailure)

        // Quan sát DB SAU transaction đã rollback.
        assertEquals(
            beforeA,
            dao.findNote("scope-A", "note-17")
        )
        assertEquals(
            beforeB,
            dao.findNote("scope-B", "note-17")
        )
        assertEquals(
            beforeCommands,
            dao.allCommands("scope-A")
        )
        assertNull(dao.findCommand("scope-A", "R5"))
        assertNotNull(dao.findCommand("scope-A", "R4"))
    }

    @Test
    fun failureAfterOutboxInsertAlsoRollsBackBothTables() = runBlocking {
        val beforeA = dao.findNote("scope-A", "note-17")
        val beforeCommands = dao.allCommands("scope-A")

        val repo = newRepository { stage ->
            if (stage == SaveStage.AFTER_OUTBOX_INSERT) {
                error("INJECTED_AFTER_OUTBOX_INSERT")
            }
        }

        val result = runCatching { repo.save(request) }
        assertTrue(result.isFailure)
        assertEquals(
            beforeA,
            dao.findNote("scope-A", "note-17")
        )
        assertEquals(beforeCommands, dao.allCommands("scope-A"))
        assertNull(dao.findCommand("scope-A", "R5"))
    }

    @Test
    fun successCommitsNoteAndOutboxTogether() = runBlocking {
        val result = newRepository().save(request)
        assertEquals(5L, result.localRevision)
        assertEquals("R5", result.operationId)

        val note = requireNotNull(
            dao.findNote("scope-A", "note-17")
        )
        assertEquals("Room và Flow", note.title)
        assertEquals("Ghi chú phiên bản 5.", note.content)
        assertEquals(5L, note.localRevision)
        assertEquals(3L, note.syncedLocalRevision)
        assertEquals(12L, note.serverRevision)

        val r5 = requireNotNull(
            dao.findCommand("scope-A", "R5")
        )
        assertEquals("PENDING", r5.state)
        assertEquals("note-17", r5.noteId)
        assertEquals(5L, r5.targetLocalRevision)
        assertEquals(12L, r5.expectedServerRevision)

        val snapshot = JSONObject(r5.payloadJson)
        assertEquals("note-17", snapshot.getString("noteId"))
        assertEquals("Room và Flow", snapshot.getString("title"))
        assertEquals(
            "Ghi chú phiên bản 5.",
            snapshot.getString("content")
        )
        assertEquals(5L, snapshot.getLong("localRevision"))
        assertEquals(2, dao.commandCount("scope-A"))
        assertNotNull(dao.findCommand("scope-A", "R4"))
    }
}
~~~

**Cách đọc kết quả:**

- `failureAfterNoteUpdateRollsBackBothTables` phải **PASS** vì UPDATE chưa commit; tất cả giá trị của A, B và danh sách lệnh của A bằng trước test.
- `failureAfterOutboxInsertAlsoRollsBackBothTables` phải **PASS** dù SQL INSERT đã chạy; commit chưa xảy ra.
- `successCommitsNoteAndOutboxTogether` phải **PASS**: A.note-17 lên v5, R5 có cùng target revision và snapshot; `syncedLocalRevision` vẫn **3** vì server chưa ACK.
- Mỗi test được `@Before` tạo **database riêng**, không dựa vào thứ tự chạy JUnit; `@After` đóng database để không rò kết nối.
- Đây là **instrumented test** chạy trên thiết bị/emulator. Không tự nhận là unit test JVM thuần vì `ApplicationProvider` và SQLite/Android cần runner/config tương ứng.

**Giới hạn:** một database in-memory bị mất khi `db.close()`, vì vậy test trên chỉ chứng minh rollback khi database còn sống, **chưa** chứng minh dữ liệu tồn tại qua process death hoặc migration. Mục 15 sẽ thêm kiểm thử file database.

## 12. Kiểm lỗi thật bằng ràng buộc UNIQUE, không chỉ injector giả lập

Failure injection cho phép kiểm **chính xác** điểm lỗi. Ngoài ra, phải kiểm một lỗi do SQLite/Room thực sự tạo ra: `insertOutbox` vi phạm khóa duy nhất.

Ví dụ trong cùng test fixture `AtomicNoteSaveRoomTest`:

~~~kotlin
@Test
fun outboxPrimaryKeyCollisionRollsBackNoteUpdate() = runBlocking {
    val beforeNote = dao.findNote("scope-A", "note-17")

    // Đặt trước một R5 khác để cố ý gây trùng operationId.
    dao.insertOutbox(
        OutboxCommandEntity(
            accountScopeKey = "scope-A",
            operationId = "R5",
            noteId = "note-16",
            targetLocalRevision = 2L,
            expectedServerRevision = null,
            kind = "UPSERT_NOTE",
            payloadJson = "{\"fixture\":\"already-exists\"}",
            state = "PENDING",
            createdAtMillis = 1_700_000_000_000L
        )
    )
    val beforeCommands = dao.allCommands("scope-A")

    val result = runCatching {
        newRepository().save(request)
    }

    assertTrue(result.isFailure)
    assertEquals(
        beforeNote,
        dao.findNote("scope-A", "note-17")
    )
    assertEquals(beforeCommands, dao.allCommands("scope-A"))
    assertEquals(2, dao.commandCount("scope-A"))
    assertNull(dao.findCommand("scope-B", "R5"))
}
~~~

**Điều này kiểm điều gì?** Lệnh SQL UPDATE note v4→v5 đi trước. Khi `insertOutbox` cố chèn khóa chính `(scope-A,R5)` đã tồn tại, `OnConflictStrategy.ABORT` tạo lỗi, `withTransaction` rollback UPDATE. Hàng R5 cũ phải còn nguyên, không bị `REPLACE`; R4 vẫn tồn tại. Nếu thay `ABORT` thành `IGNORE`, method có thể không ném lỗi và để transaction commit v5 mà không thêm đúng R5 mới — test sẽ phát hiện kết quả sai.

**Không cần phụ thuộc vào message lỗi SQLite:** các phiên bản Room/SQLiteDriver có thể wrap exception khác nhau. Assert **thất bại và ảnh chụp trạng thái DB giữ nguyên** là điều trọng tâm; khi test đúng loại exception ở adapter cụ thể thì thêm assert lớp exception phù hợp.

### Lỗi cập nhật note chưa đúng revision

Nếu UI dùng bản nháp dựa v4 nhưng một Save khác đã commit v5, `updateIfCurrent(... expectedRevision=4)` sẽ trả 0. Repository phải abort transaction, **không** thêm lệnh R5 mới. Nếu có R5 hợp lệ từ Save trước đó, test phải đảm bảo không xóa hoặc ghi đè nó.

## 13. Cancellation và nested transaction: không được nuốt lỗi

### Cancellation là một failure point thật

Khi user rời màn, coroutine có thể bị hủy. Nếu `withTransaction` đang chạy, Room sẽ không đánh dấu transaction thành công khi coroutine bị hủy trong block; vì vậy Save note+outbox phải rollback.

Ví dụ test injector ở điểm giữa:

~~~kotlin
import kotlinx.coroutines.CancellationException

@Test
fun cancellationBeforeOutboxInsertRollsBack() = runBlocking {
    val beforeNote = dao.findNote("scope-A", "note-17")
    val beforeOutbox = dao.allCommands("scope-A")

    val repo = newRepository { stage ->
        if (stage == SaveStage.AFTER_NOTE_UPDATE) {
            throw CancellationException("test cancellation")
        }
    }

    val failure = runCatching { repo.save(request) }
        .exceptionOrNull()

    assertTrue(failure is CancellationException)
    assertEquals(beforeNote, dao.findNote("scope-A", "note-17"))
    assertEquals(beforeOutbox, dao.allCommands("scope-A"))
}
~~~

**Chú ý khi triển khai:** đừng bọc nguyên `withTransaction` trong `catch (Exception) { Result.success() }` hoặc `runCatching { ... }.getOrDefault(success)`, vì `CancellationException` là tín hiệu hủy có thể bị bắt nhầm. Nếu cần catch để chuyển lỗi I/O/SQLite thành domain result, luôn **rethrow CancellationException**. Không mở coroutine `GlobalScope.launch` làm Save tiếp sau khi ViewModel đã báo hủy.

### Nested transaction không phải hai commit độc lập

Nếu một DAO method có `@Transaction` được gọi **bên trong** `db.withTransaction`, không được giả định nó “commit riêng xong rồi thoát được rollback của outer transaction”. Giao dịch bao ngoài mới quyết định tất cả SQL cùng phạm vi. Tuy vậy, API giao dịch lồng nhau/phối hợp transaction dispatcher phụ thuộc Room version/driver, nên tránh lạm dụng nested transactions mà không có lý do; nên có **một boundary** rõ tại use case Save.

### Test mã sai bằng cách bắt exception trong block

Viết một bài test âm tính cho anti-pattern:

~~~kotlin
// PHẢN VÍ DỤ: đừng dùng trong production.
suspend fun badSave(
    db: NotebookDatabase,
    dao: NotebookDao,
    request: EditNoteRequest,
    payload: String
) {
    db.withTransaction {
        dao.updateIfCurrent(
            request.scope,
            request.noteId,
            request.expectedRevision,
            request.expectedRevision + 1L,
            request.newTitle,
            request.newContent
        )
        try {
            dao.insertOutbox(request.asOutboxCommand(payload))
        } catch (_: Exception) {
            // NUỐT lỗi: khối transaction kết thúc bình thường,
            // nên UPDATE note có nguy cơ COMMIT riêng.
        }
    }
}
~~~

Khi gây collision `R5`, badSave có thể commit note v5 nhưng giữ outbox R5 cũ không tương ứng. Cách sửa là **không nuốt lỗi ở trong transaction**. Việc mapping lỗi sang UI (ví dụ `SaveFailed`) làm ở tầng ngoài, sau khi transaction đã rollback.

## 14. Test transaction không đồng nghĩa test mọi điều kiện sync

Khi Save thành công, local note v5 và R5 PENDING là **đúng**, kể cả khi offline. Sau đó **WorkManager** mới xử lý R5 khi đủ điều kiện.

~~~mermaid
sequenceDiagram
    participant U as Compose
    participant V as ViewModel
    participant R as Save Repository
    participant DB as Room
    participant W as WorkManager
    participant API as Server

    U->>V: Save note-17 v5
    V->>R: save(expectedRev=4,R5)
    R->>DB: BEGIN transaction
    R->>DB: UPDATE note-17 v5
    R->>DB: INSERT R5 PENDING
    R->>DB: COMMIT
    DB-->>R: SaveCommit v5/R5
    R-->>V: Đã lưu cục bộ
    V->>W: Lên lịch sync scope-A
    W->>DB: SELECT PENDING (R4, R5)
    W->>API: Gửi command với operationId
    API-->>W: Receipt
    W->>DB: ACK command bằng transaction riêng
    DB-->>V: Room Flow cập nhật synced state
~~~

**Lưu ý:** Trong sơ đồ, việc phát tín hiệu `WorkManager` được đặt **sau commit**. Nếu command `R4` còn đang chờ, Worker thường cần chính sách ordering/dependency. Không được vì Save R5 thành công mà xóa R4 hoặc đánh dấu cả hai đã server ACK.

### Nếu lỗi xảy ra trước commit

~~~text
Save R5:
  BEGIN
  UPDATE note v5
  FAIL injected
  ROLLBACK

Room note vẫn v4; không có R5.
Không cần yêu cầu Worker gửi R5.
UI hiển thị chưa lưu và cho người học thử lại.
~~~

### Nếu transaction commit xong nhưng scheduler lỗi

~~~text
Save R5:
  BEGIN
  UPDATE note v5
  INSERT R5
  COMMIT

WorkManager enqueue thất bại hoặc process chết.
Room VẪN có note v5 + R5 PENDING.
Sau app restart / account reauth:
  coordinator quét pending outbox
  enqueue WorkManager lại khi được phép.
~~~

**Đây không phải rollback của Room.** WorkManager và Room không chia sẻ cùng transaction. Vì vậy cần **outbox durable + recovery** thay vì cố rollback note khi `enqueueUniqueWork` đã bị lỗi sau DB commit.

## 15. Kiểm thử database trên đĩa: đóng, mở lại và đọc snapshot

`Room.inMemoryDatabaseBuilder` kiểm transaction thật, nhưng khi đóng database, toàn bộ nội dung memory biến mất. Để kiểm dữ liệu đã lưu **bền vững qua việc tạo lại Repository/Database**, dùng một **file database riêng của test**; sau khi thất bại, đóng DB, mở lại từ cùng đường dẫn và assert trạng thái nguyên vẹn.

Ví dụ bổ sung, sử dụng các class định nghĩa trong bài và chạy dưới `AndroidJUnit4`:

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class AtomicSaveReopenTest {

    @Test
    fun rollbackSurvivesDatabaseCloseAndReopen() = runBlocking {
        val context = ApplicationProvider
            .getApplicationContext<Context>()

        // Tên file riêng để test này không phụ thuộc test khác.
        val name = "atomic-" + UUID.randomUUID() + ".db"

        val before = NoteEntity(
            accountScopeKey = "scope-A",
            noteId = "note-17",
            title = "Room cơ bản",
            content = "Ghi chú phiên bản 4.",
            localRevision = 4L,
            syncedLocalRevision = 3L,
            serverRevision = 12L
        )
        val existingR4 = OutboxCommandEntity(
            accountScopeKey = "scope-A",
            operationId = "R4",
            noteId = "note-16",
            targetLocalRevision = 1L,
            expectedServerRevision = null,
            kind = "UPSERT_NOTE",
            payloadJson = "{\"noteId\":\"note-16\"}",
            state = "PENDING",
            createdAtMillis = 1_700_000_000_004L
        )
        val edit = EditNoteRequest(
            scope = "scope-A",
            noteId = "note-17",
            expectedRevision = 4L,
            newTitle = "Room và Flow",
            newContent = "Ghi chú phiên bản 5.",
            operationId = "R5",
            createdAtMillis = 1_700_000_000_005L
        )

        val encoder = object : NotePayloadEncoder {
            override fun encode(
                noteId: String,
                title: String,
                content: String,
                localRevision: Long
            ) = JSONObject()
                .put("noteId", noteId)
                .put("title", title)
                .put("content", content)
                .put("localRevision", localRevision)
                .toString()
        }

        val db1 = Room.databaseBuilder(
            context,
            NotebookDatabase::class.java,
            name
        ).build()

        try {
            val dao1 = db1.notebookDao()
            dao1.insertNote(before)
            dao1.insertOutbox(existingR4)

            val repository = TransactionalSaveNoteRepository(
                db1,
                dao1,
                encoder
            ) { stage ->
                if (stage == SaveStage.AFTER_OUTBOX_INSERT) {
                    error("INJECTED_BEFORE_COMMIT")
                }
            }

            val result = runCatching { repository.save(edit) }
            assertTrue(result.isFailure)
        } finally {
            db1.close()
        }

        val db2 = Room.databaseBuilder(
            context,
            NotebookDatabase::class.java,
            name
        ).build()

        try {
            val dao2 = db2.notebookDao()
            assertEquals(
                before,
                dao2.findNote("scope-A", "note-17")
            )
            assertNull(dao2.findCommand("scope-A", "R5"))
            assertEquals(
                existingR4,
                dao2.findCommand("scope-A", "R4")
            )
            assertEquals(1, dao2.commandCount("scope-A"))
            assertNotNull(dao2.findCommand("scope-A", "R4"))
        } finally {
            db2.close()
            context.deleteDatabase(name)
        }
    }
}
~~~

**Phạm vi chứng minh:**

- DB thật trên đĩa đã rollback khi `withTransaction` thất bại, kể cả sau khi close/reopen.
- `R4` có từ trước không bị xóa, `R5` không được ghi và note v4 còn nguyên.
- Test không giết process ở chính thời điểm commit; muốn đánh giá **process death**/disk full/nguồn điện mất bất chợt cần test trên thiết bị và fault injection ở cấp hệ thống phù hợp.
- Nếu test có cách dừng process thật, assert **hoặc nguyên trạng trước Save hoặc đủ hai record sau Save** tùy commit đã hoàn tất; không dựa vào thời điểm sleep tùy ý để đoán transaction commit.

**Vệ sinh test:** dùng database riêng, luôn đóng connection, xóa đúng file test sau khi xác minh. Nếu cần kiểm WAL/journal còn đang được tạo, gọi `context.deleteDatabase(name)` sau khi đóng Room; không tự xóa nguyên thư mục databases của app thật.

### Migration phải giữ note/outbox của user

Để nâng schema đã phát hành, dùng migration có kiểm thử. **Không** dùng `fallbackToDestructiveMigration()` cho một database chứa note và lệnh đồng bộ quan trọng, vì “làm app không crash” bằng cách xóa dữ liệu chính là mất lệnh chưa ACK.

Test MigrationTestHelper nên kiểm:

1. DB version cũ chứa note v4 và R4 PENDING.
2. Migration lên version mới không xóa note, revision hoặc outbox.
3. Sau migration, thử một Save lỗi giữa note/outbox.
4. Dữ liệu version mới vẫn rollback đúng, R4 còn nguyên.
5. Test các ràng buộc unique/foreign key mới không phá dữ liệu hợp lệ cũ.

## 16. Ghi đồng thời và stale revision: hai loại failure khác nhau

Hai màn hoặc hai coroutine có thể cùng sửa `note-17(A)` khi chúng đều đọc revision **4**:

~~~text
09:00:00 Editor X đọc v4.
09:00:01 Editor Y đọc v4.

09:00:02 Editor X save (expected v4 → v5):
          UPDATE affectedRows=1
          INSERT R5-X
          COMMIT.

09:00:03 Editor Y save (expected v4 → v5):
          UPDATE affectedRows=0 hoặc phát hiện bản hiện hành v5
          THROW stale-revision
          ROLLBACK.
          Không được ghi R5-Y.
~~~

`Room.withTransaction` phối hợp việc thực thi transaction; `UPDATE ... WHERE localRevision = :expectedRevision` còn là một **optimistic concurrency guard** làm rõ điều kiện ghi. Nếu phiên bản cũ không khớp, không được tạo command mang snapshot không có note tương ứng.

Đoạn kiểm thử thêm vào fixture của mục 11:

~~~kotlin
@Test
fun secondSaveFromOldRevisionCannotCreateOutbox() = runBlocking {
    val first = newRepository().save(request)
    assertEquals(5L, first.localRevision)

    val secondFromOldEditor = request.copy(
        operationId = "R5-from-old-editor",
        newTitle = "Bản sửa khác từ editor cũ",
        createdAtMillis = 1_700_000_000_010L
    )

    val failed = runCatching {
        newRepository().save(secondFromOldEditor)
    }
    assertTrue(failed.isFailure)

    val note = requireNotNull(
        dao.findNote("scope-A", "note-17")
    )
    assertEquals("Room và Flow", note.title)
    assertEquals(5L, note.localRevision)
    assertNotNull(dao.findCommand("scope-A", "R5"))
    assertNull(
        dao.findCommand("scope-A", "R5-from-old-editor")
    )
}
~~~

Test này chứng minh **lần lưu thứ hai bị từ chối có chủ đích**; nó không tự kiểm hai coroutine thực chạy song song. Nếu cần test concurrency thật, chạy hai tác vụ với barrier/test dispatcher, xác minh chỉ một version thắng và một command khớp version thắng. Không dựa vào `Thread.sleep` để ép thứ tự.

### Nếu client gửi lại cùng Save sau khi đã commit?

Ví dụ UI mất callback sau khi transaction `R5` đã commit, người học nhấn Lưu lần hai với cùng `operationId=R5` và `expectedRevision=4`. Code đơn giản ở mục 9 sẽ phát hiện stale revision rồi trả lỗi, **không gây mất dữ liệu**, nhưng UX có thể khó hiểu.

Nếu sản phẩm cần **idempotent Save request**, có thể bổ sung bước **bên trong cùng transaction**:

~~~text
if outbox already has (scope, operationId):
    verify noteId, targetRevision, payload digest,
           owner and expected request identity all match
    if matched and current note reflects that Save:
        return previous SaveCommit (idempotent)
    else:
        reject reused operationId / conflict

otherwise:
    check note expectedRevision
    UPDATE note + INSERT command
    commit
~~~

Không trả success chỉ vì `operationId` giống nhau nhưng payload khác; như vậy sẽ **che một sửa đổi mới**. Nếu command đã được server ACK và bị xóa khỏi outbox, cần một **idempotency receipt/history** hoặc request table riêng còn giữ đủ lâu để nhận biết lệnh cũ, thay vì chỉ trông vào outbox hiện tại.

### Isolation không làm hai account chung note ID

Một Save của `scope-A/note-17` không được sửa `scope-B/note-17`. Test phải tạo fixture B có ID trùng, sau đó so **toàn bộ NoteEntity của B** trước/sau cả success và failure. Đây là lý do DAO luôn lọc theo `(accountScopeKey, noteId)`.

## 17. WorkManager chỉ được lên lịch sau commit, không là một nửa của transaction

Một coordinator thực tế có thể gọi Save use case rồi phát tín hiệu scheduling. Ví dụ scheduler nhỏ:

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

private const val INPUT_ACCOUNT_SCOPE = "account_scope"

class PendingSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync(scope: String) {
        require(scope.isNotBlank())

        val work = OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .setInputData(
                workDataOf(INPUT_ACCOUNT_SCOPE to scope)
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
            "notes-sync-" + scope,
            ExistingWorkPolicy.KEEP,
            work
        )
    }
}
~~~

`NotesSyncWorker` là **Worker của ứng dụng**, triển khai riêng, đọc Room `PENDING` của đúng scope và xử lý retry/ACK; không được lấy payload/token từ WorkManager Data. API `enqueueUniqueWork` trả **Operation**, vì vậy chỉ gọi method không đảm bảo scheduler đã persist/enqueue thành công ngay lập tức. Khi cần, theo dõi trạng thái Operation và vẫn có cơ chế phục hồi từ Room.

Coordinator sử dụng transaction trước:

~~~kotlin
import kotlinx.coroutines.CancellationException

class SaveAndScheduleNote(
    private val repository: TransactionalSaveNoteRepository,
    private val scheduler: PendingSyncScheduler
) {
    suspend fun run(request: EditNoteRequest): SaveCommit {
        // Thành công ở đây nghĩa là Room đã commit.
        val saved = repository.save(request)

        // Đây là best effort signal bên ngoài transaction.
        // Không được coi scheduler thất bại là rollback DB.
        try {
            scheduler.requestSync(saved.scope)
        } catch (cancelled: CancellationException) {
            // Save có thể ĐÃ COMMIT trước khi caller bị hủy.
            // Re-throw; UI đọc Room để biết trạng thái thật.
            throw cancelled
        } catch (_: Exception) {
            // Ghi nhóm lỗi an toàn / dựa reconciliation.
            // Không nói người dùng "đã mất bản ghi".
        }

        return saved
    }
}
~~~

**Hai điều rất dễ nhầm:**

- Nếu `repository.save` ném exception **trước commit**: không gọi scheduler từ nhánh thành công; note và R5 rollback.
- Nếu `repository.save` trả `SaveCommit` nhưng scheduler/WorkManager lỗi: note và R5 **đã commit**, không nên thực hiện “rollback thủ công” để khôi phục UI. Dữ liệu PENDING còn ở Room để scheduling bù.

### Race khi enqueue và process death

~~~text
09:00:01 Room transaction COMMIT note v5 + R5.
09:00:02 Process chết TRƯỚC khi WorkManager enqueue được lưu.
09:05:00 Người học mở lại app.
         Repository quét Room:
           R4(PENDING), R5(PENDING).
         Coordinator yêu cầu WorkManager xử lý tiếp.
~~~

Một app đang offline **không nên phụ thuộc đúng một callback Save** để cả đời còn đồng bộ được. Thêm recovery khi app start, sau đăng nhập lại, sau network/worker retry theo chính sách, hoặc periodic/scheduled reconciliation phù hợp. Đừng tự tạo một `BroadcastReceiver` mạng làm nguồn duy nhất bảo đảm queue chạy.

### Race của ExistingWorkPolicy.KEEP

Nếu Worker đang RUNNING và vừa kiểm “không còn pending”, một Save mới commit R6 và gọi `enqueueUniqueWork(... KEEP ...)`, KEEP có thể không tạo thêm WorkRequest vì work cũ vẫn RUNNING. Sau khi work cũ kết thúc, R6 vẫn PENDING. **Room vẫn đúng; scheduling mới là phần cần phục hồi**.

Đây là lý do phải có cơ chế quét lại pending và kích hoạt work bù, không viết test “KEEP luôn bảo đảm mọi command mới sẽ được chạy”.

### Vì sao không enqueue trong withTransaction?

~~~kotlin
// PHẢN VÍ DỤ: WorkManager nằm trong transaction Room.
db.withTransaction {
    dao.updateIfCurrent(/* ... */)
    scheduler.requestSync("scope-A")
    dao.insertOutbox(/* ... */)
}
~~~

WorkManager dùng persistence/scheduler riêng, nên nếu `insertOutbox` thất bại sau enqueue, WorkManager có thể thức dậy và tìm thấy **không có command tương ứng**. Ngược lại một network request chạy trong transaction có thể khiến lock DB kéo dài, rồi thất bại/timeout khó phục hồi. **Giữ transaction nhỏ, chỉ SQL cần cùng commit.**

## 18. ViewModel/Compose: hiển thị “đã lưu cục bộ” khác “đã đồng bộ”

Một UI có thể phân biệt ba trạng thái:

| Trạng thái | Room | Ý nghĩa |
| --- | --- | --- |
| `EDITING` | Chưa gọi Save | Nội dung mới ở màn, chưa bền vững |
| `SAVING` | Transaction đang chạy | Không báo thành công trước commit |
| `SAVED_LOCAL` | Note v5 + R5 cùng commit | Đã lưu cục bộ, **chưa chắc server ACK** |
| `SAVE_FAILED` | Transaction rollback | Bản v4 vẫn ở Room, bản v5 ở draft UI |
| `SYNCING` | WorkManager đang xử lý R5 | Đang gửi, chưa ACK |
| `SYNCED` | Server receipt + Room ACK | `syncedLocalRevision` tiến tới 5 |
| `CONFLICT` | Server từ chối do revision | Ghi chú local còn, outbox được chặn/resolve theo policy |

Một ViewModel rút gọn:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

sealed interface NoteSaveUiPhase {
    data object Editing : NoteSaveUiPhase
    data object Saving : NoteSaveUiPhase
    data class SavedLocal(val revision: Long) : NoteSaveUiPhase
    data object Failed : NoteSaveUiPhase
}

class NoteEditorViewModel(
    private val saveAndSchedule: SaveAndScheduleNote
) : ViewModel() {

    private val _savePhase =
        MutableStateFlow<NoteSaveUiPhase>(NoteSaveUiPhase.Editing)

    val savePhase: StateFlow<NoteSaveUiPhase> = _savePhase

    fun onSave(request: EditNoteRequest) {
        viewModelScope.launch {
            _savePhase.value = NoteSaveUiPhase.Saving

            try {
                val commit = saveAndSchedule.run(request)
                _savePhase.value =
                    NoteSaveUiPhase.SavedLocal(
                        commit.localRevision
                    )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                _savePhase.value = NoteSaveUiPhase.Failed
            }
        }
    }
}
~~~

**Giới hạn của đoạn UI:** một app thật cần chống nhấn Save lặp, cập nhật draft/UI bằng `Room Flow`, xử lý stale revision và thông báo lỗi cụ thể. Nếu coroutine bị hủy **sau DB commit** nhưng trước khi update `SavedLocal`, cần **đọc lại Room** để xác nhận kết quả; UI không được suy “không thấy callback” nghĩa transaction chưa commit.

Composable chỉ nhận state và phát sự kiện:

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SaveNoteButton(
    phase: NoteSaveUiPhase,
    onSaveClick: () -> Unit
) {
    Button(
        enabled = phase != NoteSaveUiPhase.Saving,
        onClick = onSaveClick
    ) {
        Text(
            when (phase) {
                NoteSaveUiPhase.Editing -> "Lưu"
                NoteSaveUiPhase.Saving -> "Đang lưu"
                is NoteSaveUiPhase.SavedLocal -> "Đã lưu cục bộ"
                NoteSaveUiPhase.Failed -> "Lưu lại"
            }
        )
    }
}
~~~

Dùng `collectAsStateWithLifecycle()` để nhận `StateFlow` trong Compose khi tích hợp. Không đặt `repository.save` trong thân Composable hoặc `LaunchedEffect(Unit)` mà không có điều kiện và mục đích rõ, vì recomposition/route restoration có thể tạo nhiều Save ngoài ý muốn.

### Flow phát giá trị mới sau commit không phải HTTP ACK

Khi transaction Save R5 commit, Room invalidates bảng note/outbox và UI nhận local v5. Điều đó không chứng minh server đã nhận R5. WorkManager còn phải gửi R5 và lưu receipt riêng; `syncedLocalRevision` **không được tự đổi từ 3 lên 5** trong Save transaction.

## 19. Phân tầng kiểm thử và cách đọc bằng chứng

| Tầng | Nên test | Không thể chứng minh một mình |
| --- | --- | --- |
| **Unit fake Repository** | Chọn Save request/operation ID, không gọi scheduler trước success | Atomicity SQLite thật |
| **Room in-memory instrumentation** | Rollback hai bảng trước/sau exception; unique constraint; success | Dữ liệu sống qua đóng DB/process death |
| **Room file database** | Close/reopen, rollback, metadata bền vững, migration | Server ACK và WorkManager chạy lại |
| **Repository integration** | Payload snapshot, optimistic revision, account owner, callback phase | Scheduler/OS luôn chạy đúng giờ |
| **WorkManager test** | Gọi Worker khi đủ constraint, query outbox pending, backoff và stop | SQL transaction Save đúng nếu đã mock DAO |
| **HTTP/backend test** | R5 retry cùng operation ID, idempotency server, receipt/ACK | Transaction Save khi user nhấn nút |
| **Compose UI test** | Một click một Save, trạng thái Saving/Saved/Failed, draft không mất | Đảm bảo commit nếu chỉ mock Repo |
| **On-device stress** | Offline/network flap, process death, DB disk full, app restart | Mọi lỗi đồng thời nếu thiếu test có kiểm soát |

**Thứ tự đáng tin:** test atomicity **trên Room thật trước**, sau đó mới kiểm UI và WorkManager. Nếu test UI thấy `SAVE_FAILED` nhưng note v5 đã nằm trong database, UI đang che một lỗi nhất quán nguy hiểm.

### Sơ đồ kiểm thử lỗi theo điểm chèn

~~~mermaid
flowchart TD
    A["Fixture: note A v4; R4 tồn tại; R5 vắng"] --> B["BEGIN withTransaction"]
    B --> C["UPDATE note A v5"]
    C --> D{"Điểm lỗi A?"}
    D -->|Có| R["THROW → ROLLBACK"]
    D -->|Không| E["INSERT R5 PENDING"]
    E --> F{"Điểm lỗi B?"}
    F -->|Có| R
    F -->|Không| G["COMMIT"]
    R --> H["Assert note A v4, không R5, R4/B nguyên"]
    G --> I["Assert note A v5 + R5 đúng snapshot"]
    H --> J["Đóng/mở DB để kiểm persistence khi cần"]
    I --> J
~~~

**Đừng dùng `Thread.sleep` để “chờ đúng khoảnh khắc lỗi”**. Việc chèn lỗi tại `onStage` trong cùng transaction bảo đảm test nhắm đúng vị trí. Với process kill hoặc concurrency, dùng barriers/counters/fake dispatcher và lưu checkpoint ở harness test thay vì đoán thời gian.

## 20. Ma trận kiểm thử tối thiểu và mở rộng

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| T01 | Fixture A.note-17 v4, R4 tồn tại, R5 vắng | Test bắt đầu từ trạng thái đã xác nhận |
| T02 | Save R5 success | A.note-17 v5 và R5 PENDING cùng commit |
| T03 | Lỗi trước UPDATE note | Không đổi note/outbox |
| T04 | Lỗi **sau UPDATE**, trước INSERT | **Rollback note v5**, không R5 |
| T05 | Lỗi **sau INSERT**, trước commit | Rollback **cả** note v5 và R5 |
| T06 | INSERT R5 vi phạm PK | ABORT, rollback UPDATE note |
| T07 | INSERT R5 vi phạm unique revision | ABORT, không lặng lẽ thay command |
| T08 | UPDATE expected revision stale | Không tạo R5 mới |
| T09 | UPDATE affectedRows=0 | Throw/rollback thay vì trả SaveCommit |
| T10 | Cancellation trong transaction | Rollback, không nuốt CancellationException |
| T11 | Callback lỗi bị nuốt bên trong transaction | Test âm tính phát hiện v5 thiếu command |
| T12 | Tên title có dấu nháy/Unicode/newline | Encoder tạo JSON an toàn, payload parse đúng |
| T13 | Payload R5 chứa note/revision không đúng | Test phát hiện snapshot sai |
| T14 | Save R5 không thay `syncedLocalRevision` | Vẫn bằng 3 |
| T15 | Save R5 không thay `serverRevision` | Vẫn bằng 12 |
| T16 | R4 của note-16 đã tồn tại | Không bị Save R5 xóa/ghi đè |
| T17 | scope-B có note-17 cùng ID | Không bị Save A cập nhật |
| T18 | Operation ID R5 trùng row khác payload | Từ chối/rollback, không REPLACE |
| T19 | Retry cùng Save đã commit | Không grant duplicate command; idempotency policy |
| T20 | Hai editor dựa cùng v4 | Chỉ bản commit hợp lệ, bản cũ phải conflict |
| T21 | Hai coroutine Save song song | Không có v5 bị ghi hai lần sai |
| T22 | Save lỗi trên in-memory Room | Snapshot cả hai bảng vẫn nguyên |
| T23 | Save lỗi trên file Room, reopen | Note v4/R4 còn, R5 không tồn tại |
| T24 | Migration Room có pending R4/R5 | Không destructive reset, dữ liệu bảo toàn |
| T25 | DB full/lỗi SQLite | Rollback toàn bộ lệnh đã thực thi trước lỗi |
| T26 | App crash trước commit | Sau mở lại không có trạng thái nửa vời |
| T27 | App crash sau commit | Note v5 và R5 vẫn cùng tồn tại |
| T28 | Scheduler lỗi sau commit | R5 vẫn ở Room để retry |
| T29 | Process chết trước WorkManager.enqueue | Reconcile pending khi app/phiên trở lại |
| T30 | ExistingWorkPolicy.KEEP bỏ sót wakeup | R5 vẫn pending, có scheduling bù |
| T31 | Worker gửi R5 nhưng response mất | R5 vẫn pending, retry cùng operation ID |
| T32 | Server ACK R5 | ACK trong transaction riêng, không xóa note local |
| T33 | Server không ACK R5 | Không xóa outbox chỉ vì HTTP request đã gửi |
| T34 | WorkManager đang chạy khi Save R5 | Không sửa payload command đã enqueue |
| T35 | UI click Save một lần | Một transaction Save, không bị recomposition lặp |
| T36 | UI thấy Save lỗi | Không báo SavedLocal, draft vẫn giữ |
| T37 | UI thấy Save success | Báo “Đã lưu cục bộ”, không “Đã đồng bộ” |
| T38 | UI coroutine canceled sau DB commit | Đọc lại Room, không đoán Save rollback |
| T39 | Room Flow note/outbox phát gần nhau | Không coi trạng thái UI tạm là SQL partial commit |
| T40 | Test chạy nhiều lần/thứ tự khác | Fixture cô lập, không phụ thuộc test khác |
| T41 | File test DB đóng/mở lại | Không giữ connection/leak dữ liệu vào test khác |
| T42 | Dữ liệu riêng tư trong outbox | Không log title/content/token nguyên văn |
| T43 | Storage permission/RAM không đủ | Không phát sinh side effect WorkManager trước commit |
| T44 | Account logout khi Save đang chạy | Policy owner vẫn đúng, không ghi sang tài khoản khác |
| T45 | ACK R4 độc lập chạy gần Save R5 | Transaction không xóa nhầm R5 |
| T46 | Producer tạo R6 sau R5 | R5 payload là snapshot v5, không tự đổi thành v6 |

**Điều kiện vượt qua bài học:** Ít nhất T02, T04, T05, T06, T08, T16, T17, T23 và T28 phải được minh họa/test. Các ca khác dùng để mở rộng khi ứng dụng có nhiều account, tải đính kèm, migration và đồng bộ nền.

## 21. Các lỗi thiết kế và lỗi kiểm thử thường gặp

| Sai lầm | Vì sao không an toàn? | Cách sửa |
| --- | --- | --- |
| Gọi `dao.updateNote()` rồi `dao.insertOutbox()` trong một hàm suspend nhưng không transaction | Lệnh đầu có thể đã commit khi lệnh sau lỗi | `db.withTransaction { ... }` bao trọn cả hai |
| Đặt `@Transaction` vào DAO đọc, còn Save ghi ở Repository bên ngoài | Annotation không bao phạm vi Save thực tế | Xác định một transaction boundary thật cho use case |
| Chỉ assert “exception đã được ném” | DB có thể đã ghi note v5 | So snapshot **note và outbox trước/sau** |
| Chỉ kiểm “không có R5” | Note v5 có thể đã commit một mình | Assert title/content/localRevision/syncedRevision |
| Chỉ kiểm note trở về v4 | R5 có thể vẫn bị chèn hoặc một lệnh cũ bị xóa | Assert cả command list và R4 cũ |
| Không tạo dữ liệu B trùng noteId | Không phát hiện query thiếu accountScopeKey | Seed A/B cùng note ID rồi kiểm cả hai |
| Dùng `REPLACE` cho outbox | Có thể ghi đè operation/receipt cũ | `ABORT` + unique constraint + policy idempotent |
| Dùng `IGNORE` rồi báo thành công | UPDATE có thể commit khi INSERT bị bỏ qua | Kiểm số row/constraint và error path |
| Nuốt lỗi trong transaction | Room có thể đánh dấu khối thành công | Để exception thoát khối, map lỗi ở ngoài |
| Catch `CancellationException` rồi trả `SavedLocal` | Báo kết quả sai, phá structured concurrency | Rethrow; quan sát Room nếu commit không rõ |
| UPDATE không kiểm expected revision | Màn cũ có thể ghi đè bản mới | Optimistic locking theo `localRevision` |
| Cập nhật `syncedLocalRevision` ngay lúc Save | Báo server đã ACK dù chưa gửi R5 | Chỉ ACK khi có receipt hợp lệ |
| Outbox payload lấy từ Note hiện tại khi Worker chạy | R5 có thể gửi nhầm nội dung R6 | Snapshot payload bất biến tại Save |
| Dùng Operation ID mới mỗi HTTP retry | Server có thể apply lệnh hai lần | Giữ nguyên operation ID/payload qua retry |
| Gọi HTTP trong transaction SQLite | Lock DB lâu; HTTP không rollback được | Room commit trước, Worker/HTTP sau |
| Gọi WorkManager enqueue trong transaction rồi giả định rollback cùng Room | Hai hệ thống persistence khác nhau | Enqueue sau commit + reconciliation |
| Hết hạn WorkRequest thì xóa outbox | Mất command chưa ACK | Outbox sống độc lập với WorkInfo |
| Dùng WorkManager `Data` làm nguồn chính cho note content | Dữ liệu dễ lệch, hạn chế size và privacy | Chỉ lưu scope/opaque command ID; đọc Room |
| Test rollback chỉ bằng fake DAO | Fake không thực thi SQLite transaction | Test Room in-memory hoặc file database |
| Chạy cùng file database cho nhiều tests không reset | Test phụ thuộc thứ tự, flaky | Database riêng, @Before/@After rõ |
| Dùng `Thread.sleep` để tạo lỗi “ngẫu nhiên” | Không chắc lỗi nằm giữa UPDATE và INSERT | Chèn lỗi tại stage xác định |
| Cho rằng in-memory test chứng minh persistence | In-memory mất khi đóng | Thêm file DB close/reopen test |
| Dùng destructive migration | Xóa note và command đang pending | Viết migration có kiểm tra dữ liệu |
| Kết hợp hai Flow rồi kết luận SQL partial commit từ một frame UI | Observer emissions có thể không đồng bộ từng khung | Kiểm snapshot DB trong transaction |
| Cho UI báo “Đã đồng bộ” sau Save | Save chỉ xác nhận local commit | Hiện “Đã lưu cục bộ”; server ACK riêng |
| Người dùng retry Save vì callback mất mà dùng operationId mới | Có thể tạo lệnh tương đương hai lần | Request identity/idempotency có kiểm chứng |
| Không kiểm ranh giới lỗi sau INSERT | Có thể bỏ sót rollback khi cả hai SQL đã chạy | Inject cả AFTER_NOTE_UPDATE và AFTER_OUTBOX_INSERT |
| Ghi title/content/token vào logs khi test | Lộ dữ liệu ghi chú | Dùng fixture giả và mã lỗi đã giảm dữ liệu |

### Ba phản ví dụ ngắn cần nhận ra ngay

**Phản ví dụ A — hai DAO method tự chạy riêng:**

~~~kotlin
// Sai: không có transaction.
dao.updateIfCurrent(/* ... */)
dao.insertOutbox(/* ... */)
~~~

**Phản ví dụ B — bắt lỗi rồi báo thành công:**

~~~kotlin
// Sai: swallow insert error trong transaction.
db.withTransaction {
    dao.updateIfCurrent(/* ... */)
    try {
        dao.insertOutbox(/* ... */)
    } catch (_: Exception) {
        // bỏ qua
    }
}
~~~

**Phản ví dụ C — coi scheduler đã enqueue là Save thành công:**

~~~kotlin
// Sai: WorkManager.enqueue không chứng minh note+outbox commit.
scheduler.requestSync("scope-A")
uiState.value = "Đã lưu"
~~~

Ba trường hợp này đều không đáp ứng bất biến của bài. **Chỉ đọc snapshot Note+Outbox sau Room transaction thực mới xác minh rollback.**

## 22. Bài thực hành: Save v5 phải hoàn tác cả note và R5 khi lỗi

**Đề bài tự chứa:** Ứng dụng Study Notes đang chạy ở tài khoản `scope-A`, điện thoại **OFFLINE**. Người dùng sửa `note-17` và nhấn **Lưu**. Lệnh sync được tạo trong Room outbox theo mỗi lần Save thành công.

### Dữ liệu khởi đầu

| Dữ liệu | Giá trị |
| --- | --- |
| Note A | `(scope-A, note-17)` |
| A.title | “Room cơ bản” |
| A.content | “Ghi chú phiên bản 4.” |
| A.localRevision | **4** |
| A.syncedLocalRevision | **3** |
| A.serverRevision | **12** |
| Đầu vào Save | title “Room và Flow”, content “Ghi chú phiên bản 5.” |
| Expected revision | **4** |
| Next revision | **5** |
| Operation ID mới | **R5** |
| Payload R5 | Snapshot của `note-17` v5, bao gồm title/content mới |
| Outbox đã có | **R4** PENDING, của `(scope-A, note-16)` |
| Note B để kiểm isolation | `(scope-B, note-17)`, localRevision **2**, nội dung “Riêng B” |
| Lỗi của ca chính | **Ném exception ngay sau UPDATE A.note-17**, trước INSERT R5 |
| Thời điểm | 09:00 (chỉ mô tả thứ tự giả lập, không là giờ thực) |
| Kết nối | OFFLINE, không gọi server trong Save |

### Timeline của ca chính

~~~text
08:59:59  Room đang có:
          A.note-17 v4, synced=3, serverRev=12
          B.note-17 v2
          Outbox(A): [R4(PENDING, note-16)]
          R5: chưa tồn tại.

09:00:00  Người dùng A nhấn Lưu note-17.
          Repository nhận expectedRevision=4,
          operationId=R5, title/content của v5.

09:00:01  BEGIN withTransaction.

09:00:02  UPDATE A.note-17 v4→v5 chạy thành công.
          Transaction CHƯA COMMIT.

09:00:03  Injector ném IllegalStateException
          tại AFTER_NOTE_UPDATE.
          INSERT R5 chưa được gọi.

09:00:04  Room ROLLBACK.

09:00:05  Test đọc lại cả bảng notes và note_outbox.
          UI báo Save không thành công.
          Không lập lịch một lệnh R5 chưa tồn tại.
~~~

### Câu hỏi

1. Nêu **bất biến atomicity** cho một thao tác Save note và enqueue R5. Vì sao chỉ ghi note mà không ghi command là sai?
2. Tại 09:00:02, `UPDATE` đã trả về thành công có nghĩa note v5 đã commit chưa?
3. Tại 09:00:04, Room phải giữ lại **những giá trị nào của A.note-17**?
4. Sau rollback, outbox có R4 không? Có R5 không? Vì sao R4 không được mất?
5. Note `scope-B/note-17` sau rollback phải thế nào?
6. Viết một use case dùng `db.withTransaction { UPDATE note; INSERT R5 }` và kiểm số row UPDATE.
7. Viết test chèn lỗi `AFTER_NOTE_UPDATE`, assert exception và **toàn bộ snapshot trước/sau**.
8. Viết test chèn lỗi `AFTER_OUTBOX_INSERT`, chứng minh R5 cũng bị rollback dù đã INSERT.
9. Viết test khi `insertOutbox` vi phạm khóa chính `(scope-A,R5)`. Vì sao dùng `ABORT`?
10. Viết success test khi không có lỗi. Sau Save, note v5 có những field gì và outbox có mấy lệnh?
11. Khi Save thành công offline, `syncedLocalRevision` có lên **5** không? Vì sao?
12. Nếu `updateIfCurrent` trả **0** vì UI đang dùng revision cũ, có được tạo R5 không?
13. Nếu `CancellationException` xảy ra giữa transaction, code phải xử lý khác gì với việc catch rồi trả success?
14. Nếu Room commit v5+R5 thành công nhưng WorkManager enqueue bị lỗi, có rollback note v5 được không? Cần phục hồi bằng cách nào?
15. Một test Room **in-memory** chứng minh điều gì, và cần thêm test nào để chứng minh sau close/reopen vẫn không có R5?
16. Khi client mất callback sau commit rồi retry cùng request R5, làm sao tránh tạo thêm một command khác dưới ID mới?
17. Vì sao `Room Flow.combine` trong UI đôi lúc hiển thị thay đổi không cùng khung không chứng minh SQL partial commit?
18. Nêu hai dữ liệu không được log khi kiểm lỗi transactional Save.
19. Nếu R5 là một snapshot của v5 nhưng sau đó tạo R6, Worker nên gửi payload nào khi xử lý R5?
20. Chỉ ra **đúng thời điểm** được phát sự kiện “Đã lưu cục bộ” và sự kiện “Đã đồng bộ với server”.

### Tự đối chiếu: đáp án ca lỗi tại AFTER_NOTE_UPDATE

| Quan sát | Trước Save | Sau khi lỗi/rollback | Lý do |
| --- | --- | --- | --- |
| A.note-17.title | “Room cơ bản” | **“Room cơ bản”** | UPDATE bị rollback |
| A.note-17.content | “Ghi chú phiên bản 4.” | **“Ghi chú phiên bản 4.”** | UPDATE bị rollback |
| A.note-17.localRevision | 4 | **4** | Chưa commit v5 |
| A.note-17.syncedLocalRevision | 3 | **3** | Không có server ACK |
| A.note-17.serverRevision | 12 | **12** | Save local không đổi server revision |
| A.outbox.R4 | PENDING | **PENDING** | Command cũ ngoài phạm vi Save R5 |
| A.outbox.R5 | Không có | **Không có** | INSERT chưa chạy; transaction rollback |
| B.note-17.localRevision | 2 | **2** | Không thuộc scope-A |
| Tác vụ sync R5 | Chưa lập lịch | **Không nên lập lịch từ Save thất bại** | Không có R5 hợp lệ |
| UI | Draft v5 đang chỉnh | **Báo chưa lưu; giữ draft để thử lại** | Room chỉ còn v4 |

### Đáp án cho đường thành công

Khi bỏ injector, `withTransaction` commit:

| Field | Giá trị sau Save thành công |
| --- | --- |
| A.note-17.title | “Room và Flow” |
| A.note-17.content | “Ghi chú phiên bản 5.” |
| A.note-17.localRevision | **5** |
| A.note-17.syncedLocalRevision | **3** |
| A.note-17.serverRevision | **12** |
| R4 | Vẫn PENDING |
| R5 | **PENDING**, `targetLocalRevision=5` |
| R5.payload | Snapshot v5, không phải nội dung v4/v6 |
| Outbox của A | **Hai hàng:** R4 và R5 |
| B.note-17 | Giữ nguyên |
| UI sau commit | “Đã lưu cục bộ” |
| UI sau server ACK R5 | Có thể báo “Đã đồng bộ” khi Room ACK hợp lệ |

**Giải thích các câu còn lại:**

- **Câu 1–5:** Atomicity đảm bảo một lần Save không dừng ở giữa; v5 chưa commit dù UPDATE đã chạy, còn R4 và B không bị sửa.
- **Câu 6–10:** Code ở mục 9 và các test mục 11–12 là mẫu đáp án; assert cả note/outbox, không chỉ exception. `ABORT` giữ operation cũ và làm Save rollback khi collision.
- **Câu 11–13:** `syncedLocalRevision` chỉ tăng khi server ACK; revision stale làm Save thất bại; `CancellationException` phải được truyền ra để Room rollback/coroutine kết thúc đúng.
- **Câu 14:** WorkManager không chung transaction với Room. Khi v5+R5 đã commit, scheduler lỗi không được coi là DB rollback; quét pending và enqueue bù.
- **Câu 15:** In-memory kiểm rollback khi DB còn chạy; file DB close/reopen kiểm trạng thái đã lưu lâu hơn và migration, còn process death thật cần test riêng.
- **Câu 16:** Dùng operationId/request ID bất biến và đối chiếu payload/owner trong transaction nếu thiết kế yêu cầu retry Save idempotent.
- **Câu 17:** Hai Flow có thể cập nhật UI tại các thời điểm khác nhau; transaction DB vẫn nguyên tử nếu snapshot đọc sau rollback/commit đúng.
- **Câu 18:** Không log nội dung ghi chú và raw outbox payload (hoặc token/account secret).
- **Câu 19:** R5 gửi **snapshot v5** đã tạo khi Save; không thay bằng v6. R6 là một operation mới.
- **Câu 20:** `SavedLocal` chỉ sau Room commit; `Synced` chỉ sau receipt server và Room ACK tương ứng.

### Biến thể độc lập A — lỗi sau khi INSERT R5

**Thay duy nhất điểm lỗi:** `UPDATE note v5` chạy, `INSERT R5 PENDING` cũng chạy, sau đó injector ném lỗi tại `AFTER_OUTBOX_INSERT` **trước commit**.

**Đáp án:** Room rollback **cả UPDATE và INSERT**. Sau đó A.note-17 vẫn v4, R5 không có, R4 cũ còn. Việc INSERT đã chạy không làm R5 bền vững nếu transaction chưa commit.

### Biến thể độc lập B — R5 trùng khóa đã tồn tại

**Thay nguyên nhân lỗi:** Trước Save, có một row `(scope-A,R5)` khác thuộc note-16. Repository UPDATE note-17 v5 nhưng `INSERT R5` vi phạm khóa chính khi dùng `ABORT`.

**Đáp án:** SQLite báo lỗi constraint, Room rollback UPDATE. Row R5 **cũ** phải còn nguyên và không bị REPLACE; note-17 v4. Đây là test SQL thật, không phải chỉ injector giả.

### Biến thể độc lập C — Save đã COMMIT, WorkManager chưa enqueue

**Thay thời điểm lỗi:** Room transaction đã commit note v5+R5, rồi process chết trước khi yêu cầu WorkManager được persist.

**Đáp án:** Note **v5** và R5 PENDING cùng tồn tại sau khởi động lại. **Không rollback** vì transaction đã kết thúc. Recovery coordinator query Room và lập lịch R5 khi có điều kiện. UI có thể hiển thị “Đã lưu cục bộ, chờ đồng bộ”.

### Biến thể độc lập D — hai editor cùng đọc revision 4

**Thay diễn biến:** Editor X save v4→v5 và commit R5-X trước; sau đó editor Y vẫn muốn save theo `expectedRevision=4`.

**Đáp án:** Y bị stale revision, không tạo R5-Y; v5 của X giữ nguyên. Nếu UI muốn hợp nhất hai sửa đổi, làm merge/domain flow riêng, không ghi đè âm thầm.

### Biến thể độc lập E — tạo ghi chú mới thay vì sửa

**Thay loại thao tác:** Không có `note-17(A)` trước Save; user tạo một note mới v1 và lệnh `R1-create`.

**Đáp án:** Transaction phải chứa **INSERT note v1 + INSERT outbox R1-create**. Nếu một INSERT thất bại, cả hai rollback; không để note mới không sync hoặc command trỏ note chưa tồn tại. Test dùng cùng cách chèn lỗi sau INSERT note và sau INSERT command.

### Biến thể độc lập F — R5 được server ACK sau khi đã có R6

**Thay thời điểm hậu Save:** Sau thành công v5+R5, user tạo thêm v6+R6. WorkManager gửi R5 và nhận receipt hợp lệ trước khi gửi R6.

**Đáp án:** ACK R5 phải gắn với đúng `operationId` và targetLocalRevision=5, không làm note v6 bị đánh dấu đồng bộ hoàn toàn. `syncedLocalRevision` có thể tiến đến 5 theo chính sách nếu không vi phạm phiên bản hiện hành, nhưng **không lên 6** khi R6 còn pending. Hàng R6 và payload v6 vẫn còn để gửi.

## 23. Checklist kỹ thuật trước khi chuyển sang QA nội dung

| Hạng mục | Câu hỏi xác minh | Đạt khi |
| --- | --- | --- |
| Transaction | UPDATE note và INSERT outbox có cùng `withTransaction`? | Có |
| Rollback A | Inject lỗi sau UPDATE làm note trở lại v4? | Có |
| Rollback B | Inject lỗi sau INSERT làm cả hai quay lại? | Có |
| Constraint | PK/unique collision làm transaction abort? | Có |
| Conflict strategy | Có tránh REPLACE/IGNORE không phù hợp? | Có |
| Owner | DAO dùng scope + noteId và R5 gắn đúng account? | Có |
| Revision | UPDATE có expectedRevision/affectedRows check? | Có |
| Snapshot | Command R5 giữ title/content/revision v5? | Có |
| Pre-existing data | R4 và note của B không thay đổi khi lỗi? | Có |
| Synced state | Save offline không tăng syncedLocalRevision? | Có |
| Cancellation | Không nuốt CancellationException? | Có |
| Serialization | JSON encoder xử lý Unicode và ký tự đặc biệt? | Có |
| Test setup | In-memory DB riêng, @Before/@After rõ? | Có |
| File DB | Có test close/reopen sau rollback? | Có |
| Migration | Không destructive reset notes/outbox? | Có |
| Scheduler boundary | Enqueue WorkManager ở ngoài transaction? | Có |
| Recovery | Có quét pending nếu process chết sau commit? | Có |
| Idempotency | Retry R5 không đổi operationId/payload? | Có |
| UI | SavedLocal khác server Synced? | Có |
| Flow | Không dùng thứ tự frame UI để chứng minh SQL atomicity? | Có |
| Privacy | Không log nội dung, token hoặc raw payload nhạy cảm? | Có |
| Stress | Có test offline, crash, stale revision và restart? | Có |
| Release | Chạy test trên emulator/thiết bị hỗ trợ và CI? | Có |

**Cách xác nhận cuối:** Tạo fixture, chụp snapshot hai bảng, chèn lỗi xác định, gọi Save, assert exception, đọc lại note và command, rồi so chính xác với snapshot trước. Chạy thêm test success để tránh một implementation “luôn rollback” vẫn vượt qua toàn bộ test thất bại.

## 24. Tài liệu chính thức và tổng kết

- [Android Developers — Room overview](https://developer.android.com/training/data-storage/room): kiến trúc Room, Entity, DAO, Database.
- [Android Developers — Define data using Room entities](https://developer.android.com/training/data-storage/room/defining-data): primary keys, indices và schema.
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): `@Query`, `@Insert`, affectedRows.
- [Android Developers — Define relationships between objects](https://developer.android.com/training/data-storage/room/relationships): `@Transaction` khi đọc dữ liệu quan hệ.
- [Android Developers — Room transactions](https://developer.android.com/reference/androidx/room/RoomDatabaseKt): `withTransaction`, rollback khi exception hoặc coroutine bị hủy.
- [Android Developers — Test and debug Room databases](https://developer.android.com/training/data-storage/room/testing-db): instrumented testing và in-memory database.
- [Android Developers — Test Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo toàn schema/dữ liệu qua nâng cấp.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, retry và đồng bộ.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững, constraints và retry.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, KEEP và lifecycle của WorkRequest.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): kiểm Worker/constraints.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): Repository và data/UI layers.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel/StateFlow và state.
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state): quản lý state và recomposition.
- [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): structured concurrency và CancellationException.

**Tổng kết:** Khi một lần **Save** trong Android cần sửa **ghi chú Room** và thêm **lệnh chờ WorkManager**, đặt hai thao tác SQL trong **cùng `withTransaction`**. Nếu thất bại trước commit — dù lỗi xảy ra **sau UPDATE** hay **sau INSERT** — Room phải **rollback cả hai**: giữ ghi chú v4, không có R5, không mất R4 cũ và không ảnh hưởng ghi chú tài khoản B. Test đúng phải chạy trên **Room thật**, chèn lỗi ở điểm đã biết, so **toàn bộ snapshot note/outbox trước và sau**, có đường success test và kiểm unique constraint/close-reopen. WorkManager và HTTP không tham gia transaction Room: chỉ schedule sau commit, giữ outbox bền vững và dùng retry/reconciliation khi scheduler hoặc process lỗi. Sự tách bạch này bảo đảm người dùng không bị mất sửa đổi cục bộ, không sinh lệnh đồng bộ mồ côi và có thể khôi phục nhất quán khi mất mạng.






