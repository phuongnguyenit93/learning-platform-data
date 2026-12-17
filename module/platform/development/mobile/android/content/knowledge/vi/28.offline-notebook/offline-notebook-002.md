# Lưu thao tác trước khi yêu cầu đồng bộ

> **Chương:** Sổ tay ngoại tuyến  
> **Bối cảnh:** Ứng dụng ghi chú Android viết bằng Kotlin và Jetpack Compose phải cho người dùng sửa ghi chú ngay cả khi không có mạng. ViewModel phát UI state qua StateFlow, Room lưu dữ liệu, WorkManager đưa công việc lên lịch và API máy chủ nhận các thay đổi khi có kết nối. Một thao tác **Lưu** phải được ghi nhận bền vững **trước khi** ứng dụng yêu cầu đồng bộ. Nếu làm ngược lại, sự cố mạng hoặc process bị kết thúc có thể khiến một thay đổi của người dùng bị mất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **lưu cục bộ thành công** và **đồng bộ máy chủ thành công** là hai sự kiện khác nhau.
2. Thiết kế **transactional outbox**: ghi dữ liệu ghi chú và một bản ghi thao tác chờ gửi trong **cùng một Room transaction**.
3. Bảo đảm thứ tự **local commit → enqueue WorkManager**, không gọi API rồi mới tìm cách lưu ý định.
4. Nhận diện các “cửa sổ lỗi” khi mạng đứt, HTTP timeout, process chết giữa lưu và enqueue, hoặc server đã xử lý nhưng phản hồi bị mất.
5. Tạo **operationId** một lần cho mỗi thao tác, giữ nguyên ID và payload qua mọi lần retry; phối hợp với idempotency contract của server.
6. Giữ đúng thứ tự các thay đổi của **cùng một ghi chú**, tránh một kết quả đồng bộ cũ đánh dấu nhầm bản ghi mới là đã đồng bộ.
7. Dùng Room Flow, ViewModel và Compose để hiển thị trạng thái **đã lưu trên thiết bị / chờ đồng bộ / bị chặn / đã đồng bộ**.
8. Thiết kế cơ chế **khôi phục công việc chờ gửi**, kiểm thử tính nguyên tử và đối soát dữ liệu sau khi khởi động lại.

**Tình huống xuyên suốt:** Người dùng mở ghi chú ID **note-42**, sửa nội dung thành **“Kế hoạch học Kotlin”** khi đang offline rồi nhấn **Lưu**. Ứng dụng phải giữ được thay đổi đó trong Room. Khi có mạng, WorkManager gửi đúng thao tác đã ghi. Nếu gửi lại hai lần do mất phản hồi, server không được tạo hoặc áp dụng lệnh trùng theo phạm vi hợp đồng đã định nghĩa.

## 2. Quy tắc đầu tiên: commit local trước, đồng bộ sau

Hãy so sánh hai thiết kế.

### 2.1. Thiết kế dễ mất dữ liệu

~~~text
Người dùng nhấn Lưu
       │
       ▼
Gọi HTTP lên server trước
       │
       ├── Có mạng, server trả 200 → ghi Room?
       │
       └── Không có mạng / timeout / process chết
                  │
                  ▼
             Thao tác chưa được ghi vào kho bền vững
             → có nguy cơ mất thay đổi của người dùng
~~~

Trong thiết kế này, bản ghi do người dùng vừa nhập có thể chỉ nằm ở TextField hoặc biến ViewModel. Nếu tiến trình bị hệ thống hủy, ViewModel không phải cơ chế lưu bền vững; một yêu cầu mạng còn đang chờ cũng không bảo đảm hoàn thành.

### 2.2. Thiết kế offline-first có outbox

~~~text
Người dùng nhấn Lưu
       │
       ▼
Repository tạo operationId và snapshot payload
       │
       ▼
Room transaction
  ├── Ghi nội dung mới vào notes
  └── Ghi một operation PENDING vào outbox
       │
       ▼
COMMIT thành công
       │
       ├── UI: "Đã lưu trên thiết bị; chờ đồng bộ"
       │
       └── Yêu cầu WorkManager đồng bộ
                  │
                  ▼
          Worker đọc operation từ Room
                  │
                  ▼
          Gửi API với operationId cố định
                  │
                  ├── Thất bại tạm thời → retry cùng ID
                  ├── Xung đột → giữ lại để xử lý
                  └── Server xác nhận → đánh dấu/loại outbox
~~~

**Điểm quyết định:** Thành công của việc lưu local không phụ thuộc vào việc máy chủ đang trực tuyến. Người dùng có thể đóng màn hình ngay sau khi local commit thành công, còn hoạt động đồng bộ tiếp tục theo chính sách nền.

## 3. Khái niệm phải phân biệt

| Khái niệm | Định nghĩa trong bài | Có bảo đảm điều gì? |
| --- | --- | --- |
| **NoteEntity** | Bản ghi ghi chú mà giao diện đọc từ Room. | Nội dung có thể được đọc lại cục bộ sau commit. |
| **Outbox operation** | Bản ghi thao tác bất biến đang chờ được gửi lên server. | Cho phép ứng dụng biết **phải gửi gì** sau khi process khởi động lại. |
| **operationId** | ID duy nhất của một lần người dùng xác nhận thay đổi. | Là khóa ổn định để retry và đối soát, **nếu server hỗ trợ**. |
| **localSequence** | Số thứ tự tăng do Room gán cho thao tác trong outbox. | Giúp xử lý các lần sửa theo đúng thứ tự ở thiết bị này. |
| **PENDING** | Thao tác đã lưu trong outbox nhưng chưa được xác nhận hoàn tất. | Không suy ra server chưa nhận. |
| **BLOCKED** | Có lỗi cần xử lý, ví dụ payload không hợp lệ hoặc xung đột phiên bản. | Không được tự bỏ lệnh và báo “đã đồng bộ”. |
| **SYNCED** | Không còn thao tác chưa giải quyết của ghi chú và server đã xác nhận các thay đổi tương ứng. | Chỉ đúng nếu code cập nhật trạng thái sau xác nhận và không có thao tác mới hơn. |
| **WorkRequest** | Công việc WorkManager đã được lên lịch để đọc và gửi outbox. | Không tự biến việc gọi API thành exactly-once. |

**Operation ID khác Note ID:** một ghi chú có một ID ổn định, nhưng có thể được chỉnh sửa nhiều lần. Mỗi lần sửa được chấp nhận tạo một **operationId mới** và một snapshot nội dung mới. Việc gửi lại **chính thao tác cũ** phải giữ **cùng operationId và payload**.

### 3.1. Ví dụ hai lần sửa

~~~text
noteId = note-42

T1: Lưu "Kế hoạch học Kotlin"
    operationId = op-A
    localSequence = 11
    snapshot = "Kế hoạch học Kotlin"

T2: Sửa thành "Kế hoạch học Kotlin và Room"
    operationId = op-B
    localSequence = 12
    snapshot = "Kế hoạch học Kotlin và Room"

Worker phải xử lý op-A rồi op-B đối với note-42.
Nếu op-A thành công nhưng op-B vẫn PENDING,
giao diện không được báo bản ghi mới nhất đã SYNCED.
~~~

Các số **11** và **12** chỉ là dữ liệu minh họa thứ tự local; chúng **không phải** phiên bản ghi chú do server cấp.

### 3.2. Vì sao không chỉ lưu bản ghi ghi chú?

Nếu chỉ lưu **notes** rồi dựa vào **syncState = PENDING**, ứng dụng biết một ghi chú cần đồng bộ nhưng không phải lúc nào cũng biết **những thao tác cụ thể** cần gửi theo thứ tự, đặc biệt khi có tạo, sửa, xóa, đổi trạng thái hoặc khi server yêu cầu idempotency key.

Một outbox riêng cung cấp thông tin:

- **Ai** tạo lệnh: account/tenant scope.
- **Lệnh nào**: operationId, loại thao tác và noteId.
- **Nội dung cố định của lệnh**: snapshot payload.
- **Thứ tự nào**: localSequence được tạo trong database.
- **Trạng thái gửi**: PENDING, BLOCKED và mã lỗi chẩn đoán.

Không bắt buộc mọi ứng dụng nhỏ đều cần outbox; nhưng khi yêu cầu là **không làm mất thao tác khi offline và có retry**, thiết kế này giúp kiểm soát các tình huống lỗi rõ ràng hơn.

## 4. Tại sao phải ghi ghi chú và outbox trong cùng transaction?

Nếu hai câu lệnh Room được thực hiện riêng:

~~~text
Bước 1: UPDATE notes thành nội dung mới      → COMMIT
Bước 2: INSERT operation vào outbox         → process chết

Kết quả: UI có ghi chú mới, nhưng không có
         bản ghi hướng dẫn đồng bộ dữ liệu mới.
~~~

Hoặc làm ngược lại:

~~~text
Bước 1: INSERT operation vào outbox         → COMMIT
Bước 2: UPDATE notes thành nội dung mới     → thất bại

Kết quả: Worker có thể gửi nội dung mà local note
         chưa thực sự được lưu thành công.
~~~

**Giải pháp:** dùng **RoomDatabase.withTransaction** để cả hai thao tác **cùng commit hoặc cùng rollback**:

~~~text
BEGIN TRANSACTION
    UPDATE hoặc INSERT notes
    INSERT outbox(operationId, payload, PENDING)
COMMIT
~~~

Nếu một phần lỗi, transaction rollback cả hai. Điều này đảm bảo **đồng nhất local** giữa ghi chú và ý định đồng bộ. Nó **không** tạo một transaction bao trùm cả SQLite và server từ xa.

### 4.1. Cửa sổ lỗi giữa commit local và enqueue WorkManager

Ngay cả khi Room transaction đã đúng, còn một khoảng:

~~~text
Room COMMIT thành công
       │
       │  ← process có thể chết ngay tại đây
       ▼
WorkManager được enqueue
~~~

Room và cơ sở dữ liệu nội bộ của WorkManager là **hai nơi ghi khác nhau**; không thể giả định một lời gọi thông thường khiến commit của cả hai là nguyên tử.

**Outbox chính là cơ chế khôi phục khoảng trống này:** khi ứng dụng bắt đầu lại hoặc chạy một đợt hòa giải (*reconciliation*) phù hợp, nó tìm thao tác PENDING trong Room và yêu cầu WorkManager chạy lại. Nếu một thao tác được lên lịch hai lần, worker vẫn phải đọc cùng operationId để retry an toàn.

Không xóa outbox chỉ vì **enqueue() đã được gọi**. Đó chưa phải xác nhận máy chủ đã hoàn tất lệnh.

## 5. Thiết kế hợp đồng API trước khi viết Worker

Để trình bày cụ thể, ta giả định server hỗ trợ **noteId do client sinh ra (UUID string)** và endpoint upsert:

~~~http
PUT /v1/notes/8d08f984-12d1-4815-bf07-cba2a73e0b6c HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: 98ba6de7-5693-41b7-b13b-df8b81cb54ce

{
  "title": "Kế hoạch",
  "body": "Kế hoạch học Kotlin và Room"
}
~~~

Ở ví dụ này:

- **noteId** xác định tài nguyên ghi chú.
- **Idempotency-Key** dùng **operationId**, tạo một lần khi lưu vào outbox.
- Cùng operationId phải đi với **cùng payload**, kể cả sau khi Worker bị khởi động lại.
- Server xác thực tài khoản và kiểm tra quyền trên noteId; không dùng operationId thay cho token.
- Sau khi xử lý, server trả một phản hồi có **noteId, operationId** đã xác nhận và (nếu có) **phiên bản server**.
- Khi nhận lại cùng operationId và payload, server trả kết quả của lệnh đã xử lý, **không áp dụng lại side effect** theo hợp đồng và thời gian giữ khóa.
- Nếu cùng khóa nhưng payload khác, server trả lỗi xung đột có thể nhận diện.

**Quan trọng:** Đây là **hợp đồng ví dụ** cho bài học, không phải hành vi tự động của mọi REST API. Nếu backend chỉ cho phép server cấp ID, client cần một **client request ID/operationId** và lưu ánh xạ giữa ID cục bộ với ID server; không tự thay đổi định danh sau mỗi retry.

### 5.1. HTTP timeout không khẳng định lệnh thất bại

~~~text
Android                     Server
   │ op-A + payload A         │
   ├─────────────────────────►│
   │                          │ Commit thành công
   │    response bị mất       │
   │◄- - - - - - - - - - - - -┤
   │                          │
   │ Timeout                  │
   │ Retry op-A + payload A   │
   ├─────────────────────────►│
   │                          │ Tìm receipt op-A
   │◄─────────────────────────┤ Trả lại kết quả cũ
   │                          │
   ▼                          ▼
Không tạo/ap dụng op-A lần thứ hai.
~~~

Chỉ client giữ cùng operationId là chưa đủ: **server phải triển khai cơ chế idempotency bền vững**, kiểm soát đồng thời và thời gian lưu khóa. Với hành vi có nhiều side effect ngoài một database, có thể cần outbox/idempotent consumer ở phía server.

### 5.2. Retry và lệnh mới không được trộn lẫn

**Retry** sau timeout của **op-A** luôn dùng **op-A + payload A**. Người dùng nhấn Lưu lần nữa với nội dung mới tạo **op-B**, không sửa payload của op-A rồi gửi dưới ID cũ. Ngược lại, hai ý định tạo hai ghi chú giống nội dung vẫn có thể là **hai thao tác hợp lệ**, không được gộp chỉ vì text bằng nhau.

## 6. Room schema: ghi chú và hàng đợi thao tác

Trong ứng dụng thực tế, Room có thể quản lý nhiều bảng. Bài này dùng hai bảng:

~~~text
notes
  accountId         chủ sở hữu
  noteId            ID ghi chú ổn định
  title, body       nội dung mới nhất ở local
  updatedAtMillis   thời điểm local ghi
  syncStatus        PENDING hoặc SYNCED

note_outbox
  localSequence     số thứ tự tăng, do SQLite gán
  operationId       UUID cố định cho thao tác
  accountId         tài khoản sở hữu
  noteId            ghi chú được thay đổi
  kind              UPSERT trong ví dụ
  title, body       snapshot bất biến để gửi
  state             PENDING hoặc BLOCKED
  errorCode         lỗi cần xử lý nếu có
  createdAtMillis   thời điểm hình thành thao tác
~~~

**Vì sao lưu snapshot title/body vào outbox?** Nếu Worker đọc *nội dung hiện tại* từ bảng notes cho một operation cũ, rồi người dùng đã sửa tiếp, operation cũ sẽ vô tình được gửi với payload mới. Khi retry, cùng operationId có thể lại gắn với nội dung khác. Snapshot biến mỗi lệnh thành một yêu cầu có nội dung cố định.

### 6.1. Entity

~~~kotlin
package com.example.offlinenotebook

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
    val body: String,
    val updatedAtMillis: Long,
    val syncStatus: String = "PENDING"
)

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(value = ["operationId"], unique = true),
        Index(value = ["accountId", "state", "localSequence"])
    ]
)
data class OutboxOperationEntity(
    @PrimaryKey(autoGenerate = true)
    val localSequence: Long = 0L,
    val operationId: String,
    val accountId: String,
    val noteId: String,
    val kind: String = "UPSERT",
    val title: String,
    val body: String,
    val state: String = "PENDING",
    val errorCode: String? = null,
    val createdAtMillis: Long
)
~~~

**Hai khóa khác nhau:**

- **localSequence** xác định thứ tự thao tác trong database cục bộ; mỗi INSERT mới nhận một số theo trình tự ghi.
- **operationId** là khóa do ứng dụng tạo để server deduplicate. Ràng buộc unique không cho cùng operationId được chèn nhiều lần trong một database.

**accountId** phải lấy từ phiên đã xác thực trong ứng dụng, không tin một ô nhập tùy ý rồi gửi nội dung của người khác. Với hệ thống nhiều tài khoản, mọi DAO query và lệnh gửi cần dùng đúng account scope.

### 6.2. NoteDao

~~~kotlin
package com.example.offlinenotebook

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query(
        "UPDATE notes SET syncStatus = 'SYNCED' " +
            "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun markSynced(
        accountId: String,
        noteId: String
    ): Int
}
~~~

**@Upsert** chèn khi chưa có bản ghi và cập nhật khi đã tồn tại theo khóa chính. Bài dùng API Room hỗ trợ @Upsert; cần cấu hình phiên bản Room/KSP tương thích trong dự án. Với ứng dụng có quan hệ/phân quyền phức tạp, phải kiểm tra các giá trị nào được phép cập nhật và quy tắc xung đột thay vì upsert mọi trường một cách vô điều kiện.

### 6.3. OutboxDao và quy tắc thứ tự

~~~kotlin
package com.example.offlinenotebook

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: OutboxOperationEntity)

    @Query(
        """
        SELECT o.* FROM note_outbox AS o
        WHERE o.accountId = :accountId
          AND o.state = 'PENDING'
          AND NOT EXISTS (
              SELECT 1 FROM note_outbox AS earlier
              WHERE earlier.accountId = o.accountId
                AND earlier.noteId = o.noteId
                AND earlier.localSequence < o.localSequence
          )
        ORDER BY o.localSequence ASC
        LIMIT 1
        """
    )
    suspend fun nextRunnable(accountId: String):
        OutboxOperationEntity?

    @Query(
        "DELETE FROM note_outbox " +
            "WHERE localSequence = :sequence AND operationId = :operationId"
    )
    suspend fun deleteAcknowledged(
        sequence: Long,
        operationId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
            "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun unresolvedCount(
        accountId: String,
        noteId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
            "WHERE accountId = :accountId AND state = 'PENDING'"
    )
    suspend fun pendingCount(accountId: String): Int

    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "AND state = 'BLOCKED'"
    )
    fun observeBlockedCount(
        accountId: String,
        noteId: String
    ): Flow<Int>

    @Query(
        "UPDATE note_outbox SET state = 'BLOCKED', " +
            "errorCode = :errorCode " +
            "WHERE localSequence = :sequence AND state = 'PENDING'"
    )
    suspend fun block(
        sequence: Long,
        errorCode: String
    ): Int
}
~~~

**Phần NOT EXISTS là chi tiết quan trọng.** Nếu một ghi chú có operation số 11 bị **BLOCKED**, operation số 12 của **cùng noteId** không được gửi vượt trước số 11. Truy vấn chỉ chọn operation không có bất kỳ thao tác **cũ hơn chưa được giải quyết** cho cùng ghi chú. Một thao tác của **ghi chú khác** có thể tiếp tục được xử lý nếu phù hợp.

Vì bảng không xóa các thao tác đang BLOCKED, những thao tác mới hơn của ghi chú đó phải được giữ ở trạng thái PENDING chờ quyết định xử lý xung đột. Không tự động “bỏ qua lệnh cũ” chỉ để khiến hàng đợi chạy nhanh.

**Giới hạn:** Ví dụ chỉ có một Worker tuần tự cho mỗi tài khoản. Nếu có nhiều tiến trình/worker độc lập cùng đọc outbox, cần thêm cơ chế **claim/lease nguyên tử** tại database để hai worker không đồng thời xử lý cùng một thao tác. Semaphore hoặc unique work local không thay thế unique constraint và idempotency phía server.

### 6.4. RoomDatabase

~~~kotlin
package com.example.offlinenotebook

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

Trong dự án, cấu hình **Room KSP**, nơi xuất schema và migration cho các phiên bản tiếp theo. Đừng sử dụng **fallbackToDestructiveMigration()** như cách né lỗi schema với ghi chú của người dùng: xóa database có thể xóa cả nội dung offline và outbox chưa đồng bộ.

### 6.5. Đặt file database tại một chỗ có vòng đời phù hợp

Ví dụ khởi tạo ở application/repository scope:

~~~kotlin
import android.content.Context
import androidx.room.Room

fun createNotebookDatabase(context: Context): NotebookDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotebookDatabase::class.java,
        "offline_notebook.db"
    ).build()
~~~

**Không** gọi createNotebookDatabase mỗi lần một composable recompose, mỗi lần nhấn Lưu hoặc mỗi lần WorkManager chạy. Ứng dụng nên có **một instance database được quản lý theo process** thông qua dependency injection hoặc provider phù hợp; Worker và Repository dùng cùng file database và cùng account scope, không tự tạo database in-memory riêng.

## 7. Repository: local transaction trước, enqueue sau

Repository nhận sự kiện Lưu từ ViewModel, tạo operationId **một lần**, lưu snapshot của lệnh và cập nhật bản ghi notes trong cùng transaction.

### 7.1. Interface để tách việc lên lịch khỏi thao tác lưu

~~~kotlin
package com.example.offlinenotebook

interface OutboxScheduler {
    fun requestSync(accountId: String)
}
~~~

Interface này giúp kiểm thử repository mà không phải thực sự chạy WorkManager trong mỗi unit test. Nó cũng làm rõ rằng **lên lịch** chỉ là một bước xảy ra **sau local commit**, không phải chính bản ghi thao tác.

### 7.2. SaveReceipt tách hai kết quả

~~~kotlin
data class LocalSaveReceipt(
    val operationId: String,
    val locallyCommitted: Boolean,
    val syncSchedulingRequested: Boolean
)
~~~

Trong mẫu này, **locallyCommitted** chỉ có thể bằng true khi transaction đã hoàn tất; nếu transaction ném lỗi, hàm save ném ngoại lệ thay vì trả receipt thành công. **syncSchedulingRequested** cho biết repository đã yêu cầu lên lịch mà không gặp exception ngay tại lời gọi, **không bảo đảm WorkRequest đã được hệ thống thực thi**.

### 7.3. Repository lưu hai bảng trong một transaction

~~~kotlin
package com.example.offlinenotebook

import androidx.room.withTransaction
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow

class NotebookRepository(
    private val database: NotebookDatabase,
    private val scheduler: OutboxScheduler
) {
    private val notes = database.noteDao()
    private val outbox = database.outboxDao()

    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?> =
        notes.observeNote(accountId, noteId)

    fun observeBlockedCount(
        accountId: String,
        noteId: String
    ): Flow<Int> =
        outbox.observeBlockedCount(accountId, noteId)

    suspend fun saveLocallyThenSchedule(
        accountId: String,
        noteId: String,
        title: String,
        body: String
    ): LocalSaveReceipt {
        require(accountId.isNotBlank())
        require(noteId.isNotBlank())
        require(title.length <= 200)
        require(body.length <= 100_000)

        val operationId = UUID.randomUUID().toString()
        val timestamp = System.currentTimeMillis()

        val note = NoteEntity(
            accountId = accountId,
            noteId = noteId,
            title = title,
            body = body,
            updatedAtMillis = timestamp,
            syncStatus = "PENDING"
        )
        val operation = OutboxOperationEntity(
            operationId = operationId,
            accountId = accountId,
            noteId = noteId,
            kind = "UPSERT",
            title = title,
            body = body,
            state = "PENDING",
            createdAtMillis = timestamp
        )

        // Cả nội dung ghi chú và ý định đồng bộ được commit cùng nhau.
        database.withTransaction {
            notes.upsert(note)
            outbox.insert(operation)
        }

        // Chỉ khi Room commit thành công mới yêu cầu đồng bộ.
        val requested = try {
            scheduler.requestSync(accountId)
            true
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            // Không rollback dữ liệu đã COMMIT chỉ vì không enqueue được.
            // Sẽ có một lượt reconcile để tìm lại PENDING.
            false
        }

        return LocalSaveReceipt(
            operationId = operationId,
            locallyCommitted = true,
            syncSchedulingRequested = requested
        )
    }

    suspend fun reconcilePending(accountId: String) {
        if (outbox.pendingCount(accountId) > 0) {
            scheduler.requestSync(accountId)
        }
    }
}
~~~

**Điểm cốt lõi không thể đổi thứ tự:** **withTransaction { note + outbox }** kết thúc trước **scheduler.requestSync()**. Nếu quá trình ghi Room lỗi hoặc rollback, Worker không được yêu cầu gửi một operation chỉ tồn tại trên UI.

**Không đặt UUID.randomUUID() vào Retrofit interceptor hoặc Worker** cho mỗi lần thử lại. ID được sinh khi thao tác mới được hình thành, trước transaction. Sau đó, Worker chỉ đọc lại operationId từ bản ghi outbox.

### 7.4. Nếu việc enqueue lỗi thì sao?

Giả sử:

~~~text
Room: notes đã commit, outbox có op-A PENDING
WorkManager: không nhận được yêu cầu enqueue do lỗi tạm thời
~~~

Đây là một tình huống **local save thành công, yêu cầu đồng bộ chưa được lập lịch đáng tin cậy**. Không được xóa nội dung người dùng, trả thao tác như chưa lưu, hoặc tự tạo một operationId khác cho cùng lần Lưu.

Ứng dụng có thể thông báo **“Đã lưu trên thiết bị, đang chờ gửi”**. Khi hoạt động trở lại, một lộ trình khôi phục gọi **reconcilePending(accountId)**, tìm operation PENDING đã lưu và yêu cầu worker xử lý.

**Lưu ý kỹ thuật:** Nếu coroutine bị hủy đúng giữa **Room commit** và gọi scheduler, repository có thể không có cơ hội trả kết quả; operation vẫn ở Room. Chính cơ chế reconcile, không phải giá trị trả về của lần gọi trước, giúp khôi phục.

### 7.5. Không ghi chú nhiều lần chỉ vì UI recompose

~~~text
Compose TextField thay đổi
       │
       └── ViewModel giữ draft

Người dùng nhấn Lưu
       │
       └── ViewModel gọi repository.saveLocallyThenSchedule(...)
                  │
                  └── Một operationId mới được hình thành
~~~

**Không gọi saveLocallyThenSchedule() trong thân composable** hoặc trong collector đọc Room Flow; việc UI render lại không phải một ý định lưu mới. Nếu có autosave theo debounce, mỗi lần ghi thật cần một chính sách rõ ràng về việc gộp thao tác local, phiên bản, snapshot và thứ tự.

## 8. Lên lịch WorkManager để gửi outbox

WorkManager thích hợp với công việc có thể trì hoãn, cần chạy khi ứng dụng không còn ở foreground và có thể được thử lại sau lỗi tạm thời.

### 8.1. Scheduler với ràng buộc có mạng

~~~kotlin
package com.example.offlinenotebook

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class WorkManagerOutboxScheduler(
    private val context: Context
) : OutboxScheduler {

    override fun requestSync(accountId: String) {
        require(accountId.isNotBlank())

        val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
            .setInputData(workDataOf("accountId" to accountId))
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30L,
                TimeUnit.SECONDS
            )
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "outbox-" + accountId,
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
~~~

**Vì sao chọn APPEND_OR_REPLACE trong ví dụ?**

Nếu một Worker đang chạy và vừa kiểm tra **outbox rỗng** đúng lúc một transaction mới commit, dùng **KEEP** đơn thuần có thể khiến lần enqueue bị bỏ qua vì Worker cũ vẫn đang RUNNING; Worker sau đó kết thúc và thao tác mới nằm lại. **APPEND_OR_REPLACE** thêm một lượt work tiếp theo vào chuỗi unique work, tạo cơ hội quét lại sau lượt đang chạy. Nếu chuỗi trước đã thất bại/hủy, chính sách có thể tạo chuỗi tiếp tục theo semantics của WorkManager.

**Đánh đổi:** Mỗi lần Lưu có thể thêm một WorkRequest, thậm chí nhiều lượt cuối chỉ thấy outbox rỗng. Đây là phương án dễ giải thích tính đúng. Trong ứng dụng có tần suất autosave cao, cần **coalesce tín hiệu đánh thức**, batch thao tác và reconcile để tránh chuỗi WorkManager quá dài. Không biến một lần gõ ký tự thành một WorkRequest nếu người dùng chưa có yêu cầu lưu rõ ràng.

**NetworkType.CONNECTED không bảo đảm API thật sự có thể truy cập.** Worker vẫn phải xử lý DNS, kết nối bị ngắt, timeout, 429/503 và trạng thái server.

### 8.2. Không nhầm việc enqueue với gửi thành công

~~~text
WorkManager.enqueueUniqueWork(...)
            │
            ▼
WorkRequest đang chờ điều kiện
            │
            ▼
Worker có thể chạy sau, hoặc chạy lại
            │
            ▼
Chỉ API xác nhận thành công mới cho phép ACK operation
~~~

WorkManager đảm nhận **lịch chạy local**. Nó không tự cung cấp idempotency phía server, không bảo đảm một lần HTTP duy nhất và cũng không bảo đảm hoạt động tức thì sau lời gọi enqueue.

### 8.3. Cơ chế reconcile lệnh tồn đọng

Sau khi đăng nhập đúng tài khoản hoặc khi ứng dụng bắt đầu một phiên hoạt động hợp lệ:

~~~kotlin
// Gọi từ một coordinator khởi động có lifecycle thích hợp.
suspend fun onAccountReady(
    accountId: String,
    repository: NotebookRepository
) {
    repository.reconcilePending(accountId)
}
~~~

Không cần tạo operationId mới khi reconcile; chỉ cần WorkManager đọc những operation **đã được lưu**. Nếu muốn kiểm tra theo lịch khi ứng dụng không mở, có thể bổ sung một cơ chế periodic reconciliation với điều kiện và chi phí pin phù hợp; không tuyên bố một lượt reconcile lúc app startup sẽ bảo đảm đồng bộ khi người dùng không bao giờ mở app trở lại.

**Tránh gửi lệnh của tài khoản A bằng credential của B.** Scheduler mang accountId làm định danh scope, còn Worker vẫn phải kiểm tra phiên, quyền và token thực tế ngay trước khi gửi.

## 9. Worker đọc operation đã lưu, không tự dựng lại lệnh

Trách nhiệm của Worker:

1. Kiểm tra accountId từ WorkRequest và phiên đăng nhập hiện tại.
2. Truy vấn **operation sớm nhất có thể gửi** từ Room.
3. Chụp dữ liệu từ **outbox**, không đọc TextField hay content mới nhất ở notes để thay payload.
4. Gửi API với **operationId cố định**.
5. Nếu server xác nhận thành công và khớp ID, xóa operation trong transaction local.
6. Chỉ đánh dấu note **SYNCED** khi không còn thao tác chưa giải quyết cho note đó.
7. Khi timeout, giữ operation và retry cùng ID; khi xung đột cần can thiệp, giữ operation ở trạng thái BLOCKED.

### 9.1. Retrofit contract cho ví dụ

~~~kotlin
package com.example.offlinenotebook

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class UpsertNotePayload(
    val title: String,
    val body: String
)

data class UpsertNoteAck(
    val noteId: String,
    val operationId: String,
    val serverVersion: String?
)

interface NotebookSyncApi {
    @PUT("v1/notes/{noteId}")
    suspend fun upsertNote(
        @Path("noteId") noteId: String,
        @Header("Idempotency-Key") operationId: String,
        @Body body: UpsertNotePayload
    ): Response<UpsertNoteAck>
}
~~~

**Yêu cầu hợp đồng:** server trả **200** hoặc **201** kèm cả **noteId** lẫn **operationId** tương ứng với yêu cầu. HTTP **202** nghĩa là server đã chấp nhận nhưng chưa xác nhận hoàn tất, nên Worker **chưa được xóa outbox**. Những API có quy tắc phản hồi khác phải điều chỉnh code theo tài liệu API thực tế.

### 9.2. Các dependency thuộc scope tài khoản

~~~kotlin
interface AccountApiFactory {
    // Trả API client với credential thuộc chính accountId,
    // hoặc null nếu không còn phiên có thể sử dụng.
    fun forAccount(accountId: String): NotebookSyncApi?
}

interface SessionAccess {
    fun maySendFor(accountId: String): Boolean
}
~~~

Trong sản phẩm thực, hai interface này được cung cấp bởi tầng xác thực. **Không dùng token của người vừa đăng nhập B** để gửi outbox được ghi bởi tài khoản A. Một WorkRequest cũ có thể chạy sau khi ứng dụng đổi tài khoản; Worker phải xác thực lại ngay lúc thực thi.

### 9.3. CoroutineWorker gửi theo thứ tự, xác nhận sau commit

~~~kotlin
package com.example.offlinenotebook

import android.content.Context
import androidx.room.withTransaction
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.io.IOException
import kotlinx.coroutines.CancellationException

class OutboxSyncWorker(
    appContext: Context,
    parameters: WorkerParameters,
    private val database: NotebookDatabase,
    private val apiFactory: AccountApiFactory,
    private val sessions: SessionAccess
) : CoroutineWorker(appContext, parameters) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        if (!sessions.maySendFor(accountId)) {
            // Đợi người dùng đăng nhập lại rồi reconcile.
            return Result.failure()
        }

        val api = apiFactory.forAccount(accountId)
            ?: return Result.failure()
        val outbox = database.outboxDao()
        val notes = database.noteDao()

        while (true) {
            if (!sessions.maySendFor(accountId)) {
                return Result.failure()
            }

            // Không có operation có thể gửi -> không còn việc cho lượt này.
            val operation = outbox.nextRunnable(accountId)
                ?: return Result.success()

            val response = try {
                api.upsertNote(
                    noteId = operation.noteId,
                    operationId = operation.operationId,
                    body = UpsertNotePayload(
                        title = operation.title,
                        body = operation.body
                    )
                )
            } catch (cancel: CancellationException) {
                // Hủy Worker không có nghĩa server đã hủy HTTP request.
                throw cancel
            } catch (network: IOException) {
                // Không biết server đã commit hay chưa.
                return retryWithLimit()
            }

            when (response.code()) {
                200, 201 -> {
                    val ack = response.body()
                        ?: return retryWithLimit()

                    if (
                        ack.noteId != operation.noteId ||
                        ack.operationId != operation.operationId
                    ) {
                        // Phản hồi không đáp ứng contract: chưa ACK.
                        return Result.failure()
                    }

                    try {
                        database.withTransaction {
                            val deleted = outbox.deleteAcknowledged(
                                sequence = operation.localSequence,
                                operationId = operation.operationId
                            )
                            if (deleted != 1) {
                                error("Không tìm thấy operation để ACK.")
                            }

                            // Có sửa mới hơn đang PENDING/BLOCKED không?
                            val unresolved = outbox.unresolvedCount(
                                accountId = accountId,
                                noteId = operation.noteId
                            )
                            if (unresolved == 0) {
                                notes.markSynced(
                                    accountId,
                                    operation.noteId
                                )
                            }
                        }
                    } catch (cancel: CancellationException) {
                        throw cancel
                    } catch (localError: Exception) {
                        // Server có thể đã commit, nhưng ACK local chưa bền.
                        // Retry operation ID cũ; cần server idempotency.
                        return retryWithLimit()
                    }
                }

                202, 408, 429, 500, 502, 503, 504 -> {
                    // Đang xử lý/timeout/rate-limit/lỗi tạm thời.
                    // Giữ operation ở PENDING.
                    return retryWithLimit()
                }

                400, 409, 422 -> {
                    // Theo hợp đồng ví dụ: validation/version conflict.
                    // Không tự ý loại thao tác hoặc đổi operationId.
                    outbox.block(
                        sequence = operation.localSequence,
                        errorCode = "HTTP_" + response.code()
                    )
                    return Result.failure()
                }

                401, 403 -> {
                    // Không đổi account/token rồi gửi tiếp.
                    return Result.failure()
                }

                else -> {
                    // Cần ghi nhận chẩn đoán và phân loại theo API thật.
                    return Result.failure()
                }
            }
        }
    }

    private fun retryWithLimit(): Result =
        if (runAttemptCount < 8) {
            Result.retry()
        } else {
            // Outbox vẫn nằm trong Room để người dùng sửa sự cố
            // hoặc để reconcile sau theo chính sách ứng dụng.
            Result.failure()
        }
}
~~~

**Đây là ví dụ tích hợp có dependency injection**, chưa thể khởi tạo qua WorkerFactory mặc định của WorkManager vì constructor có thêm database, apiFactory và sessions. Trong ứng dụng, cần một **WorkerFactory tùy chỉnh hoặc Hilt Worker** để cung cấp các dependency từ application scope; các snippet entity, DAO, repository và worker được ghép vào cấu hình đó. Không giữ một Activity hoặc ViewModel trong Worker.

### 9.4. Vì sao ACK phải là một transaction Room?

Giả sử:

~~~text
T1: Worker gửi op-A, server xác nhận.
T2: Người dùng sửa ghi chú và commit op-B.
T3: Worker xác nhận op-A tại local.
~~~

Nếu Worker cứ đặt notes.syncStatus = SYNCED khi op-A hoàn tất, UI có thể hiện **đã đồng bộ** dù op-B vẫn đang PENDING. Trong ví dụ:

~~~text
Room transaction ACK op-A:
  Xóa op-A khỏi outbox.
  Đếm số operation chưa giải quyết của note-42.
  Chỉ khi số đó bằng 0 mới cập nhật notes.syncStatus = SYNCED.
~~~

Room **serialize các transaction** trên cùng database. Nếu thao tác sửa mới chèn op-B trước hoặc sau transaction ACK, kết quả sau cùng vẫn phải phản ánh đúng trạng thái: khi op-B tồn tại, local note được đặt PENDING; khi không còn thao tác, có thể đánh dấu SYNCED.

**Không xóa operation trước khi API xác nhận.** Nếu server trả 202 hoặc timeout, outbox phải còn để lần sau gửi đúng payload. Ngược lại, nếu server đã xử lý nhưng DB local lỗi trong lúc ACK, việc retry cùng operationId cần được server xử lý idempotently.

### 9.5. Giới hạn kỹ thuật của ví dụ

- Một Worker tuần tự theo từng **accountId** là giả định để xử lý đúng thứ tự local. Với nhiều process, nhiều chuỗi WorkManager hoặc scheduler ngoài ứng dụng, phải có **claim/lease** cho mỗi operation và cơ chế phục hồi lease hết hạn.
- **Room transaction không bao trùm HTTP**. Không thể rollback một server request đã hoàn tất nếu local ACK thất bại.
- **Retry-After** từ 429/503 và mã lỗi chi tiết chưa được parse; production cần tuân theo contract API, không chỉ dùng backoff mặc định.
- **runAttemptCount** giới hạn số lần thử của **một WorkRequest**, không giới hạn vĩnh viễn số lần reconcile có thể tạo request mới. Phải quan sát hàng đợi kẹt và có chính sách hỗ trợ.
- Một phản hồi **409** có thể là **lệnh còn đang xử lý** hoặc **version conflict**, tùy API. Code minh họa quy ước 409 là xung đột cần xử lý; nếu API trả 409 IN_PROGRESS, phải parse mã lỗi và **retry cùng ID**, không đánh dấu BLOCKED.
- Ví dụ chưa thực hiện **DELETE** và chưa lưu serverVersion vào Room. Phần tiếp theo giải thích cách mở rộng.

### 9.6. Lưu ý về ưu tiên và thời hạn gửi

WorkManager có thể trì hoãn công việc vì pin, Doze, ràng buộc mạng hoặc lịch hệ thống; **enqueue không có nghĩa chạy ngay lập tức**. Đừng dùng một tác vụ nền kiểu “fire and forget” trong Activity làm thay cho hàng đợi bền vững.

Nếu người dùng thực sự cần kết quả remote ngay (ví dụ xác nhận thanh toán), phải thiết kế UI và nghiệp vụ tương ứng; một notebook offline có thể cho phép lưu local trước và hiển thị **đang chờ đồng bộ** một cách chính xác.

## 10. Compose và ViewModel: thông báo đúng trạng thái

Người dùng cần thấy sự khác biệt giữa:

1. **Đang ghi vào Room**.
2. **Đã lưu trên thiết bị, chờ đồng bộ**.
3. **Không đồng bộ được vì lỗi cần xử lý**.
4. **Đã được server xác nhận và không còn operation chưa giải quyết**.

Không dùng một biến boolean **isSaved** cho cả local save và remote sync. Nó làm mất thông tin cần thiết khi không có mạng.

### 10.1. ViewModel điều phối tương tác

Ví dụ dưới đây giả định **accountId** và **noteId** đã được cung cấp từ nguồn tin cậy khi tạo ViewModel (ví dụ phiên đăng nhập và tham số điều hướng đã kiểm tra), không lấy accountId từ TextField.

~~~kotlin
package com.example.offlinenotebook

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class EditorDraft(
    val title: String = "",
    val body: String = ""
)

class OfflineEditorViewModel(
    private val accountId: String,
    private val noteId: String,
    private val repository: NotebookRepository
) : ViewModel() {

    private var userEdited = false

    private val _draft = MutableStateFlow(EditorDraft())
    val draft = _draft.asStateFlow()

    private val _savingLocally = MutableStateFlow(false)
    val savingLocally = _savingLocally.asStateFlow()

    private val _message = MutableStateFlow(
        "Bạn có thể chỉnh sửa ghi chú khi không có mạng."
    )
    val message = _message.asStateFlow()

    val savedNote = repository
        .observeNote(accountId, noteId)
        .stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000L),
            null
        )

    val blockedCount = repository
        .observeBlockedCount(accountId, noteId)
        .stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000L),
            0
        )

    init {
        viewModelScope.launch {
            val existing = repository
                .observeNote(accountId, noteId)
                .first()
            // Không ghi đè dữ liệu người dùng vừa nhập trong lúc đọc Room.
            if (existing != null && !userEdited) {
                _draft.value = EditorDraft(
                    title = existing.title,
                    body = existing.body
                )
            }
        }
    }

    fun updateTitle(value: String) {
        userEdited = true
        _draft.value = _draft.value.copy(title = value)
    }

    fun updateBody(value: String) {
        userEdited = true
        _draft.value = _draft.value.copy(body = value)
    }

    fun save() {
        if (_savingLocally.value) return
        _savingLocally.value = true

        // Snapshot một lần khi người dùng nhấn Lưu.
        val current = _draft.value

        viewModelScope.launch {
            try {
                val receipt = repository.saveLocallyThenSchedule(
                    accountId = accountId,
                    noteId = noteId,
                    title = current.title,
                    body = current.body
                )
                _message.value = if (receipt.syncSchedulingRequested) {
                    "Đã lưu trên thiết bị. Đang chờ đồng bộ."
                } else {
                    "Đã lưu trên thiết bị. Chưa yêu cầu được " +
                        "công việc đồng bộ; sẽ thử lại."
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _message.value =
                    "Không lưu được trên thiết bị. Hãy thử lại."
            } finally {
                _savingLocally.value = false
            }
        }
    }
}
~~~

**Hai ranh giới quan trọng:**

- ViewModel chỉ báo **đã lưu cục bộ** sau khi **saveLocallyThenSchedule()** xác nhận local transaction đã commit.
- Khi màn hình nhận **Room Flow** và thấy notes.syncStatus = PENDING, đó là **trạng thái chờ đồng bộ**, không phải lỗi lưu.

Nếu ứng dụng thực sự cần giữ **nội dung chưa nhấn Lưu** sau khi process bị kết thúc, phải có cơ chế **autosave draft** riêng và được mô tả với người dùng. Một ViewModel hoặc rememberSaveable không thay thế dữ liệu đã commit trong Room.

### 10.2. Màn hình Compose đọc dữ liệu từ Room

~~~kotlin
package com.example.offlinenotebook

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun OfflineEditorScreen(viewModel: OfflineEditorViewModel) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()
    val saving by viewModel.savingLocally.collectAsStateWithLifecycle()
    val note by viewModel.savedNote.collectAsStateWithLifecycle()
    val blocked by viewModel.blockedCount.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Sổ tay ngoại tuyến",
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = draft.title,
            onValueChange = viewModel::updateTitle,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )
        OutlinedTextField(
            value = draft.body,
            onValueChange = viewModel::updateBody,
            label = { Text("Nội dung") },
            minLines = 4,
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = viewModel::save,
            enabled = !saving,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(if (saving) "Đang lưu..." else "Lưu trên thiết bị")
        }

        if (saving) CircularProgressIndicator()
        Text(message)

        val syncMessage = when {
            blocked > 0 ->
                "Đồng bộ đang bị chặn; cần xử lý lỗi hoặc xung đột."
            note?.syncStatus == "SYNCED" ->
                "Đã đồng bộ: không còn thay đổi chờ gửi."
            note?.syncStatus == "PENDING" ->
                "Đã lưu cục bộ; đang chờ xác nhận máy chủ."
            else ->
                "Chưa có bản ghi đã lưu tại Room."
        }
        Text(syncMessage)
    }
}
~~~

**Không tự khởi chạy đồng bộ trong thân hàm @Composable.** Compose có thể recompose bất cứ khi nào state thay đổi. Người dùng gửi sự kiện **Lưu** một lần; ViewModel/Repository quyết định transaction và lịch gửi. Flow từ Room dùng để hiển thị **state đã lưu**.

### 10.3. Kết nối màn hình với ViewModel trong ứng dụng

Trong Activity hoặc Navigation host, tạo ViewModel bằng **ViewModelProvider.Factory** hoặc dependency injection, truyền **accountId, noteId và NotebookRepository** đã được khởi tạo từ application scope. Không viết:

~~~kotlin
@Composable
fun BadEditor() {
    // Sai: tạo database/repository/VM mới mỗi lần recompose,
    // dễ mất state và khởi động tác vụ lặp lại.
    val db = createNotebookDatabase(LocalContext.current)
    // ...
}
~~~

Đoạn trên là ví dụ lỗi, không phải một route cần chạy. Với màn hình thật, dùng scope ViewModel của navigation destination hoặc Activity phù hợp. **noteId phải ổn định** cho cùng ghi chú: tạo một UUID một lần khi tạo ghi chú, lưu nó cùng bản ghi local, không tạo UUID mỗi khi recomposition.

### 10.4. Nếu người dùng đóng màn hình ngay sau khi nhấn Lưu?

Nếu Room transaction đã commit, cả note và operation nằm trong database; không cần giữ TextField/Compose còn sống để gửi. WorkManager đọc Room về sau. Nếu người dùng rời màn hình **trong khi transaction chưa hoàn tất** và coroutine lưu nằm trong ViewModel bị hủy, thao tác có thể bị hủy và không commit; UI không được báo **đã lưu** trước khi nhận kết quả.

Với thao tác lưu có yêu cầu bảo đảm rất cao, ứng dụng có thể dùng một repository/application-scope coordinator với quy tắc hoàn tất rõ ràng hoặc chặn điều hướng cho tới khi local commit kết thúc. Bất kể chọn cách nào, **trạng thái “đã lưu cục bộ” chỉ phát sau khi Room commit thành công**.

## 11. Bốn cửa sổ lỗi phải kiểm tra

### Cửa sổ A — Crash trước transaction commit

~~~text
Người dùng nhấn Lưu
    └── Room bắt đầu transaction
          └── process chết trước COMMIT
~~~

**Kỳ vọng:** SQLite rollback transaction chưa hoàn tất; không xuất hiện trạng thái **chỉ có note mới mà không có outbox tương ứng**. UI không được tự khẳng định đã lưu khi thao tác chưa xác nhận.

### Cửa sổ B — Crash sau commit nhưng trước enqueue

~~~text
Room COMMIT note + op-A
    └── process chết
          └── Chưa enqueue WorkManager
~~~

**Kỳ vọng:** note và op-A vẫn nằm trong Room. Sau khi mở lại app hoặc một cơ chế reconcile chạy, ứng dụng phát hiện op-A còn PENDING và yêu cầu đồng bộ. **Không sinh op-B chỉ để gửi lại op-A**.

### Cửa sổ C — Server commit nhưng response bị mất

~~~text
Worker gửi op-A
    └── Server commit
          └── HTTP response bị mất
                └── Worker retry op-A
~~~

**Kỳ vọng:** Worker không xóa outbox dựa trên timeout và không đổi operationId/payload. Server nhận diện lệnh trùng qua Idempotency-Key và trả kết quả đã xử lý; không phát sinh tác dụng phụ trùng theo hợp đồng.

### Cửa sổ D — Server xác nhận nhưng local ACK lỗi

~~~text
Server xác nhận op-A
    └── Worker bắt đầu local transaction ACK
          └── ghi Room lỗi hoặc process chết
~~~

**Kỳ vọng:** operation vẫn còn nếu ACK rollback. Worker retry bằng op-A; server trả lại kết quả cũ. **Xóa outbox chỉ sau khi đã có xác nhận hợp lệ**, đồng thời xóa operation và cập nhật trạng thái note trong transaction local.

### 11.1. Ma trận dự đoán trạng thái

| Thời điểm sự cố | notes local | outbox local | Hành động khôi phục |
| --- | --- | --- | --- |
| Trước local commit | Không có thay đổi mới được commit. | Không có operation mới được commit. | Người dùng cần thử lưu lại nếu chưa có xác nhận. |
| Sau local commit, trước enqueue | Nội dung mới có trong Room. | op-A PENDING. | Reconcile rồi enqueue để gửi op-A. |
| HTTP lỗi trước/sau khi server xử lý | Nội dung mới vẫn còn. | op-A PENDING. | Retry cùng op-A, không suy đoán server chưa làm gì. |
| API xác nhận, local ACK lỗi | Nội dung mới vẫn còn. | op-A chưa được xóa. | Retry cùng op-A; ACK lại an toàn nhờ server idempotency. |
| ACK hoàn tất, không có thao tác khác | Nội dung mới, syncStatus SYNCED. | Không còn operation của note. | Không cần gửi lại op-A. |
| ACK op-A nhưng đã có op-B | Note chứa nội dung mới của op-B, trạng thái PENDING. | op-B còn PENDING. | Tiếp tục gửi op-B theo thứ tự. |

Các trạng thái trong bảng là **kỳ vọng thiết kế**, không phải kết quả đã chạy trên thiết bị. Muốn xác nhận, cần unit/instrumented test và kiểm tra database hoặc log server phù hợp.

## 12. Xóa ghi chú offline: cần lưu thao tác xóa, không chỉ xóa hàng

Giả sử người dùng xóa note-42 khi ngoại tuyến. Nếu ứng dụng chỉ xóa hàng trong Room:

~~~text
DELETE FROM notes WHERE noteId = note-42
       │
       ▼
UI không còn thấy ghi chú
       │
       ▼
Mạng trở lại nhưng không có dấu vết thao tác xóa
       │
       ▼
Server vẫn giữ ghi chú → lần tải sau ghi chú xuất hiện lại
~~~

**Cách xử lý:** Trong cùng Room transaction, ghi một thao tác **DELETE** vào outbox trước hoặc cùng lúc với thay đổi local. Có thể:

- Dùng **soft-delete/tombstone** trong bảng notes (ví dụ **isDeleted = true**) và ẩn nó khỏi danh sách người dùng, rồi chỉ xóa vật lý sau khi server xác nhận.
- Hoặc xóa hàng notes nhưng **giữ một outbox DELETE** có noteId/operationId và metadata cần thiết. Phải giữ đủ thông tin để Worker vẫn gửi được lệnh xóa.

### 12.1. Minh họa dữ liệu

~~~text
notes:
  accountId=A, noteId=note-42, isDeleted=true, syncStatus=PENDING

note_outbox:
  operationId=op-DELETE-9
  noteId=note-42
  kind=DELETE
  state=PENDING
  localSequence=13
~~~

**Đây là mở rộng thiết kế, không phải schema đầy đủ trong mục 6**; muốn chạy phải thêm cột **isDeleted**, migration và nhánh Worker cho DELETE. Đừng chỉ đổi một giá trị kind rồi gửi đến endpoint PUT.

### 12.2. Hợp đồng API cho DELETE

~~~http
DELETE /v1/notes/8d08f984-12d1-4815-bf07-cba2a73e0b6c HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: 707cc9ba-8868-4f21-a6b9-d5322db87d61
~~~

Server cần định nghĩa **DELETE lặp** được hiểu thế nào: có thể trả kết quả thành công đã lưu, hoặc trả một trạng thái như 404 mà client được phép coi là “đã không còn tài nguyên” **chỉ khi hợp đồng bảo đảm điều đó**. Không tự động coi mọi 404 là thành công nếu note có thể bị ẩn do phân quyền.

**Mấu chốt:** Lưu thay đổi mà người dùng muốn tạo **và** bằng chứng cần thiết để truyền thay đổi đó. Với thao tác xóa, bằng chứng trong outbox đặc biệt quan trọng vì bản ghi nghiệp vụ có thể đã biến mất khỏi danh sách local.

## 13. Nhiều lần sửa, thứ tự và giải quyết xung đột

### 13.1. Hai thay đổi cùng ghi chú

~~~text
T1: op-11 → body = A
T2: op-12 → body = B

Nếu mạng gửi op-12 trước op-11:
  server có thể lưu B rồi ghi đè A.

Nếu xử lý theo localSequence:
  server nhận A trước, sau đó B.
~~~

Truy vấn **nextRunnable** của bài giữ thứ tự trong phạm vi **một tài khoản, một ghi chú**. Tuy nhiên, các thiết bị khác vẫn có thể gửi lệnh song song; **localSequence trên thiết bị A không thể thay thế phiên bản toàn cục** của server.

### 13.2. Version/ETag tránh ghi đè chỉnh sửa từ thiết bị khác

Nếu server trả **serverVersion** hoặc **ETag**, một lệnh cập nhật có thể gửi **expectedVersion**. Server áp dụng lệnh khi phiên bản hiện tại khớp, hoặc trả conflict khi ghi chú đã được sửa nơi khác.

Ví dụ hợp đồng:

~~~http
PUT /v1/notes/8d08f984-12d1-4815-bf07-cba2a73e0b6c HTTP/1.1
Idempotency-Key: 98ba6de7-5693-41b7-b13b-df8b81cb54ce
If-Match: "version-7"
Content-Type: application/json

{"title":"Kế hoạch","body":"Nội dung mới"}
~~~

**Idempotency-Key** bảo đảm retry **một lệnh** không tạo thêm side effect; **If-Match** kiểm soát việc lệnh đó có được phép ghi đè phiên bản đã biết hay không. Hai cơ chế giải quyết hai loại rủi ro khác nhau.

Nếu outbox op-A được gửi và server xử lý thành công, sau đó tài nguyên đã lên phiên bản cao hơn khi client retry, server cần **tìm receipt của op-A và trả kết quả đã lưu** theo hợp đồng, thay vì đánh giá op-A như một thay đổi mới và gây conflict giả.

### 13.3. Khi có xung đột thật

Ví dụ:

~~~text
Thiết bị A offline sửa note-42 từ phiên bản 7 thành nội dung A.
Thiết bị B đã cập nhật note-42 lên phiên bản 8 trên server.

A lên mạng gửi thao tác mong đợi version 7.
Server trả 409/412 theo hợp đồng.
~~~

Hệ thống không nên xóa outbox rồi báo **đã đồng bộ**. Có thể chuyển operation sang **BLOCKED**, cho người dùng so sánh hai phiên bản và lựa chọn **giữ bản local, giữ bản server hoặc tạo bản sao hợp nhất**. Một quyết định mới của người dùng có thể tạo **operationId mới** với expectedVersion phù hợp.

**Không sửa payload của operation bị từ chối rồi gửi lại cùng operationId.** Điều đó vi phạm hợp đồng idempotency mà ta đã định nghĩa. Operation cũ cần được giải quyết/đóng trạng thái theo quy trình có kiểm soát, không bị xóa im lặng để lệnh mới vượt hàng đợi.

### 13.4. Có nên gộp nhiều thao tác trước khi gửi?

Nếu người dùng tự động lưu mỗi vài giây, một ghi chú có thể tạo hàng trăm operation PENDING. Có thể cân nhắc **coalescing** những thay đổi chưa từng được gửi để chỉ gửi trạng thái mới nhất, nhưng không được gộp một cách tùy tiện:

- Không được sửa payload của operation đã có thể được server nhận.
- Không được bỏ qua **DELETE**, thao tác chuyển quyền hoặc lệnh có side effect nghiệp vụ riêng.
- Phải giữ thứ tự có ý nghĩa và tính nhất quán giữa notes/outbox trong transaction.
- Cần biết chắc một operation chưa được gửi hay chưa. Trạng thái **PENDING** không đủ chứng minh điều này nếu trước đó đã timeout.
- Phải định nghĩa cách đối soát receipt, idempotency key và audit log khi gộp.

**Mẫu đơn giản trong bài ưu tiên giữ mọi operation** để dễ chứng minh tính đúng. Tối ưu số lượng bằng batching/coalescing là bước tiếp theo sau khi hợp đồng dữ liệu đã rõ.

## 14. Quản lý tài khoản, dữ liệu nhạy cảm và trạng thái đồng bộ

### 14.1. Không gửi outbox của tài khoản khác

Một lỗi nghiêm trọng có thể xảy ra:

~~~text
Tài khoản A đang offline → lưu operation của A.
Người dùng đăng xuất A.
Người dùng đăng nhập B.
WorkManager chạy lại với token của B.
Outbox của A bị gửi dưới quyền B.  ← SAI
~~~

Để tránh:

1. Mỗi note/outbox operation có **accountId** thuộc phiên tạo ra nó.
2. WorkRequest được scope theo account, không dùng một tên work chung cho mọi người dùng.
3. Khi thực thi, Worker kiểm tra **phiên hiện tại** và lấy client/credential dành cho đúng tài khoản.
4. Nếu tài khoản không còn hợp lệ, không cố gửi bằng token đang có của tài khoản khác.
5. Quy định rõ hành vi logout: giữ hàng đợi đã mã hóa, xóa theo yêu cầu hay tạm dừng chờ đăng nhập lại.

**Không coi accountId do client gửi là bằng chứng phân quyền.** Server vẫn phải xác thực token và kiểm tra quyền truy cập đối với từng ghi chú.

### 14.2. Room là kho dữ liệu người dùng, không phải bộ nhớ tạm có thể xóa tùy ý

Ghi chú ngoại tuyến và outbox có thể là **bản sao duy nhất** của một thay đổi chưa bao giờ lên server. Vì vậy:

- Không gọi **clearAllTables()** khi chỉ muốn dọn cache mạng.
- Không dùng **destructive migration** trên database chứa outbox cần đồng bộ.
- Không xóa PENDING sau khi mới enqueue mà chưa có server ACK.
- Khi thay đổi schema, viết và kiểm thử migration giữ dữ liệu notes/outbox.
- Khi người dùng yêu cầu xóa dữ liệu, cần giải thích rõ phạm vi: xóa local có thể khiến thay đổi chưa đồng bộ mất hẳn.

Nếu dữ liệu ghi chú chứa thông tin nhạy cảm, cân nhắc mã hóa tại chỗ theo mô hình đe dọa, khóa truy cập, sao lưu và chính sách xóa. **Không log payload ghi chú**, token hoặc toàn bộ nội dung operation vào analytics/crash report.

### 14.3. Backup/restore và phiên bản cài đặt

Khôi phục dữ liệu ứng dụng từ bản sao lưu có thể mang theo outbox cũ. Server có thể đã xử lý những operation trước khi bản backup được tạo nhưng local chưa ghi ACK.

**Vì vậy idempotency key cần được giữ ổn định trong dữ liệu backup**, và server phải có chính sách giữ khóa/đối soát tương ứng. Nếu receipt server đã hết hạn, retry operation cũ có nguy cơ thực hiện lại; cần dùng ID tài nguyên/version hoặc endpoint tra cứu trạng thái theo hợp đồng thay vì tin rằng dedup tồn tại vĩnh viễn.

Đừng tự đánh dấu tất cả operation là SYNCED chỉ vì thiết bị vừa được restore hoặc có mạng.

### 14.4. Outbox không phải hệ thống log không giới hạn

Các operation đã được ACK có thể được xóa sau khi local transaction hoàn tất; với nghiệp vụ cần audit, nên có kho lịch sử riêng và chính sách giữ dữ liệu rõ. Các operation BLOCKED/PENDING cũ cần được theo dõi để tránh hàng đợi tăng mãi hoặc người dùng tưởng dữ liệu đã được gửi.

Một số chỉ số hữu ích:

| Chỉ số | Diễn giải |
| --- | --- |
| **pendingOperations** | Số thao tác đang chờ retry/đồng bộ. |
| **blockedOperations** | Số thao tác cần xử lý lỗi hoặc xung đột. |
| **oldestPendingAge** | Tuổi của thao tác đang chờ lâu nhất. |
| **attemptsPerOperation** | Số lần gửi cho cùng operationId; nhiều request không đồng nghĩa nhiều thao tác. |
| **timeToRemoteAck** | Từ local commit đến server ACK + local ACK. |
| **localSaveFailures** | Lỗi Room/đầy bộ nhớ/migration trong bước commit local. |
| **scheduleOrReconcileFailures** | Lỗi yêu cầu WorkManager hoặc lỗi khôi phục hàng đợi. |
| **idempotencyReplayCount** | Số lần server nhận lại operation đã xử lý. |

**Không hiển thị “đã đồng bộ” dựa trên số work đang chạy bằng 0.** Một WorkRequest có thể hoàn tất hoặc thất bại trong khi outbox còn PENDING/BLOCKED. Nguồn sự thật của trạng thái đồng bộ cần gắn với dữ liệu operation và xác nhận server.

## 15. Kiểm thử transaction Room: không có thao tác “mồ côi”

Một bộ kiểm thử tốt không chỉ kiểm tra UI thấy nội dung mới. Nó phải xác nhận **note và outbox được lưu cùng nhau**.

### 15.1. Instrumented test: lưu note tạo đúng operation

Ví dụ sau dùng Room in-memory để tránh sửa dữ liệu thật. Dự án cần cấu hình **androidTest**, Room, AndroidX Test và Kotlin Coroutines Test. Những đoạn test này là mẫu để người học chạy sau khi tích hợp đúng package/dependencies, **không phải kết quả đã chạy trong bài**.

~~~kotlin
package com.example.offlinenotebook

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookRepositoryTest {

    @Test
    fun saveCommitsNoteAndOutboxBeforeReturning() = runTest {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()

        try {
            var scheduleCalls = 0
            val scheduler = object : OutboxScheduler {
                override fun requestSync(accountId: String) {
                    assertEquals("account-A", accountId)
                    scheduleCalls += 1
                }
            }

            val repo = NotebookRepository(db, scheduler)
            val receipt = repo.saveLocallyThenSchedule(
                accountId = "account-A",
                noteId = "stable-note-id",
                title = "Kế hoạch",
                body = "Kế hoạch học Kotlin"
            )

            assertTrue(receipt.locallyCommitted)
            assertTrue(receipt.syncSchedulingRequested)
            assertEquals(1, scheduleCalls)

            val note = db.noteDao()
                .observeNote("account-A", "stable-note-id")
                .first()
            val operation = db.outboxDao()
                .nextRunnable("account-A")

            assertNotNull(note)
            assertNotNull(operation)
            assertEquals("Kế hoạch học Kotlin", note?.body)
            assertEquals("PENDING", note?.syncStatus)
            assertEquals(
                receipt.operationId,
                operation?.operationId
            )
            assertEquals(note?.body, operation?.body)
            assertEquals(1, db.outboxDao().pendingCount("account-A"))
        } finally {
            db.close()
        }
    }
}
~~~

**Điều được chứng minh:** sau khi repository trả LocalSaveReceipt thành công, cả bản ghi ghi chú và operation đã có trong Room. Test dùng một scheduler giả để không cần chạy WorkManager. **Điều chưa được chứng minh:** server đã nhận lệnh, WorkManager đã chạy hoặc không có lỗi mạng; những việc đó cần test riêng.

### 15.2. Test rollback khi INSERT outbox bị lỗi

Tạo hai operation có **cùng operationId** trong một Room transaction, khiến ràng buộc unique của bảng outbox từ chối operation thứ hai. Kiểm tra rằng bản ghi notes đã upsert trước đó **cũng bị rollback**:

~~~kotlin
import androidx.room.withTransaction
import kotlinx.coroutines.flow.first
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue

// Đoạn thân instrumented test, giả định db là in-memory
// NotebookDatabase vừa được tạo và chưa có bản ghi nào.
val note = NoteEntity(
    accountId = "account-A",
    noteId = "note-rollback",
    title = "Thử rollback",
    body = "Không được lưu nửa chừng",
    updatedAtMillis = 1L
)
val operation = OutboxOperationEntity(
    operationId = "duplicate-operation-id",
    accountId = "account-A",
    noteId = "note-rollback",
    title = note.title,
    body = note.body,
    createdAtMillis = 1L
)

var transactionFailed = false
try {
    db.withTransaction {
        db.noteDao().upsert(note)
        db.outboxDao().insert(operation)
        // Cùng operationId: phải vi phạm unique constraint.
        db.outboxDao().insert(operation.copy(localSequence = 0L))
    }
} catch (expected: Exception) {
    transactionFailed = true
}

assertTrue(transactionFailed)
assertNull(
    db.noteDao()
        .observeNote("account-A", "note-rollback")
        .first()
)
assertEquals(0, db.outboxDao().pendingCount("account-A"))
~~~

Đoạn này minh họa phần **thân bài test** và cần được đặt trong một hàm suspend/test coroutine với database test sạch. Trong bài test production, nên kiểm tra loại lỗi constraint cụ thể thay vì bắt mọi Exception và coi đó là lỗi mong đợi. **Mục tiêu:** không có trạng thái chỉ ghi thành công một bảng khi bảng còn lại thất bại.

### 15.3. Test server đã commit nhưng client timeout

Dùng MockWebServer hoặc fake API có khả năng mô phỏng:

~~~text
1. Worker gửi operationId = op-A, payload A.
2. Fake server lưu note và receipt cho op-A.
3. Fake server cố tình làm mất response.
4. Worker nhận IOException; outbox vẫn có op-A.
5. Worker được chạy lại.
6. API nhận operationId = op-A và payload A lần nữa.
7. Server trả ACK cũ, không tạo/tác động tài nguyên lần hai.
8. Worker xóa op-A và đánh dấu note SYNCED khi không còn lệnh khác.
~~~

**Hai con số cần đo:** số HTTP attempts có thể bằng **2**, nhưng số side effect nghiệp vụ được commit phải bằng **1**. Nếu test chỉ mô phỏng mạng đứt **trước khi server nhận request**, chưa chứng minh hệ thống chống được tình huống phản hồi mất sau commit.

### 15.4. Test commit → enqueue bị gián đoạn

Thiết kế một test có thể chặn scheduler hoặc ném một lỗi có kiểm soát ngay sau Room commit:

~~~text
Repository: COMMIT notes + outbox thành công
Scheduler: ném lỗi trước khi tạo WorkRequest

Kiểm tra:
  notes: nội dung mới đã lưu
  outbox: op-A còn PENDING
  UI: không nói "đã đồng bộ"

Tiếp theo:
  Gọi reconcilePending(account-A)
  Scheduler nhận yêu cầu gửi lại
  Không tạo operationId mới
~~~

Với WorkManager thật, enqueue có thể xử lý bất đồng bộ. Test ở mức repository chỉ chứng minh **quy tắc thứ tự và khôi phục khi requestSync lỗi**; test tích hợp Worker/WorkManager cần kiểm tra thêm trạng thái work đã được persist và hành vi sau khi process restart.

## 16. Ma trận kiểm thử trên thiết bị

| Ca | Điều kiện/đầu vào | Kết quả bắt buộc |
| --- | --- | --- |
| 01 | Online, người dùng nhấn Lưu một lần. | Room commit note và outbox trước khi yêu cầu đồng bộ. |
| 02 | Offline, người dùng nhấn Lưu. | UI báo **đã lưu cục bộ**, notes mới và operation PENDING tồn tại. |
| 03 | Đóng màn hình ngay sau local commit. | Không mất operation đã commit; Worker/reconcile xử lý sau. |
| 04 | Process chết trước local commit. | Không có trạng thái note mới nhưng thiếu outbox do transaction nửa chừng. |
| 05 | Process chết sau commit, trước enqueue. | Lần mở lại phát hiện PENDING; không sinh operationId mới. |
| 06 | WorkManager có mạng nhưng API timeout. | Outbox giữ PENDING và retry cùng operationId/payload. |
| 07 | Server đã commit nhưng response bị mất. | Retry cùng operationId, server không thực hiện trùng. |
| 08 | Server ACK nhưng Room local ACK lỗi. | Operation còn trong outbox, retry an toàn. |
| 09 | Người dùng sửa A rồi B rất nhanh trên cùng note. | Hai operation có thứ tự ổn định, không gửi B trước A. |
| 10 | ACK của A trong khi B vẫn PENDING. | Note vẫn ở trạng thái PENDING, không báo SYNCED sớm. |
| 11 | API trả 400/422 validation theo contract. | Operation bị giữ để sửa sự cố, không xóa lặng lẽ. |
| 12 | API trả version conflict 409/412 theo contract. | Giữ bản local, UI báo cần xử lý; không tự ghi đè server. |
| 13 | API trả 401 khi token hết hạn. | Worker không gửi bằng tài khoản khác; chờ phiên hợp lệ. |
| 14 | Người dùng A logout, B login. | Không dùng token B cho outbox A; dữ liệu UI B không lẫn A. |
| 15 | WorkManager bị enqueue hai lần. | Không tạo hai thao tác mới; phía server chống retry trùng. |
| 16 | Cùng account có hai Worker thực sự chạy đồng thời. | Có claim/lease hoặc scheduler đảm bảo tuần tự; không xử lý sai thứ tự. |
| 17 | Một operation bị BLOCKED, operation sau cùng note còn PENDING. | Không vượt qua operation bị chặn; operation của note khác vẫn có thể xử lý. |
| 18 | Xóa ghi chú offline (mở rộng tombstone). | Lưu thao tác DELETE trước khi xóa/ẩn local; server nhận xóa sau. |
| 19 | Xoay màn hình khi lưu. | Không tạo thao tác mới vì recompose/rotation; Room giữ bản đã commit. |
| 20 | App được khôi phục từ backup có outbox cũ. | Đối soát theo operationId và thời hạn server, không mặc định SYNCED. |
| 21 | Storage gần đầy hoặc Room ghi lỗi. | Không báo đã lưu khi local transaction rollback. |
| 22 | WorkRequest bị thất bại sau giới hạn retry. | Outbox còn; UI không báo đã đồng bộ; có hướng khắc phục/đối soát. |
| 23 | Có 100 thao tác chờ cho nhiều ghi chú. | Không enqueue 100 request không kiểm soát; thứ tự theo note và ngân sách nền hợp lý. |
| 24 | Mạng có lại sau nhiều giờ offline. | Worker tiếp tục đọc outbox bền vững, không cần ViewModel cũ. |

### 16.1. Kiểm tra Room bằng Database Inspector

Trong bản debug trên thiết bị được hỗ trợ, dùng **Android Studio → App Inspection → Database Inspector** xem database **offline_notebook.db**.

Trước khi bấm Lưu, có thể kiểm tra:

~~~sql
SELECT accountId, noteId, title, body, syncStatus
FROM notes
WHERE accountId = 'account-A'
  AND noteId = 'note-42';
~~~

Và:

~~~sql
SELECT localSequence, operationId, accountId, noteId,
       kind, title, body, state, errorCode
FROM note_outbox
WHERE accountId = 'account-A'
ORDER BY localSequence ASC;
~~~

Sau khi nhấn Lưu khi offline, truy vấn thứ nhất phải cho thấy nội dung mới; truy vấn thứ hai phải có ít nhất một thao tác PENDING tương ứng. Sau khi Worker nhận ACK và cập nhật Room thành công, thao tác đã ACK được xóa khỏi outbox; nếu đó là thao tác cuối của ghi chú, notes.syncStatus trở thành SYNCED.

**Đây là truy vấn minh họa trên dữ liệu giả.** Nếu mã triển khai thật dùng noteId là UUID, hãy điền đúng ID đã được lưu trong bản debug; không hardcode **note-42** rồi kết luận database lỗi chỉ vì không có hàng mang nickname đó.

### 16.2. Đừng nhầm kết quả UI và kết quả database

Một TextField có thể hiển thị nội dung mà chưa qua Room. Một Snackbar **“Đang đồng bộ”** không chứng minh WorkManager đã chạy. Một WorkManager task đã hoàn tất không bảo đảm server đã cập nhật đúng ghi chú nếu không đối chiếu ACK.

**Bằng chứng nên có:** snapshot notes/outbox trong Room, operationId trong request, kết quả server/receipt và trạng thái UI sau khi Room Flow phát. Các tầng cần khớp nhau trước khi kết luận đồng bộ an toàn.

## 17. Lỗi triển khai thường gặp

### Lỗi 1 — Gọi API trước rồi mới lưu

Nếu không có mạng hoặc process chết trong lúc gọi API, thay đổi có thể chỉ tồn tại ở RAM.

**Sửa:** lưu note và outbox trong Room transaction trước, chỉ sau đó yêu cầu WorkManager.

### Lỗi 2 — Ghi note và outbox bằng hai transaction riêng

Crash giữa hai lần ghi tạo trạng thái không nhất quán: dữ liệu mới không có dấu vết đồng bộ hoặc outbox không có dữ liệu local tương ứng.

**Sửa:** dùng **database.withTransaction { notes.upsert(...); outbox.insert(...) }**.

### Lỗi 3 — Enqueue WorkManager trước khi commit

Worker có thể chạy khi operation chưa có trong Room hoặc chưa ghi đủ dữ liệu.

**Sửa:** commit trước enqueue; thêm **reconcilePending** để khôi phục khoảng crash giữa hai hành động.

### Lỗi 4 — Chỉ dùng WorkManager làm hàng đợi

WorkManager giữ WorkRequest nhưng nếu nội dung thao tác chỉ ở TextField/ViewModel, khi process chết có thể không còn payload cần gửi. Nhét mọi nội dung lớn vào WorkData cũng không thay thế một kho dữ liệu nghiệp vụ có transaction.

**Sửa:** outbox bền vững trong Room giữ operationId, payload và account scope; WorkManager chỉ nhận tín hiệu/ID để đọc lại.

### Lỗi 5 — Sinh UUID trong Worker khi retry

Mỗi lượt retry có operationId mới, khiến server hiểu đó là nhiều lệnh khác nhau.

**Sửa:** sinh operationId đúng lúc người dùng tạo lệnh rồi lưu trong outbox. Worker không tự tạo lại ID.

### Lỗi 6 — Gửi nội dung mới nhất của note cho operation cũ

Operation op-A vốn là body A, nhưng note đã được sửa thành B và Worker đọc body từ notes. Khi retry cùng op-A, payload thay đổi.

**Sửa:** lưu **snapshot bất biến** trong outbox và gửi đúng snapshot của operation.

### Lỗi 7 — Xóa outbox sau khi vừa gọi HTTP

Request đã được gửi nhưng server chưa xác nhận hoặc trả timeout. Operation bị xóa khiến không còn cách retry/đối soát.

**Sửa:** chỉ ACK/xóa outbox sau phản hồi hợp lệ theo API contract, không dựa vào việc hàm gửi đã bắt đầu.

### Lỗi 8 — Nhầm timeout với thất bại chắc chắn

Server có thể đã commit trước khi mất phản hồi.

**Sửa:** giữ operation PENDING và retry **cùng ID**; server phải có idempotency và thời hạn giữ khóa rõ ràng.

### Lỗi 9 — Đánh dấu note SYNCED sau ACK một operation cũ

Một operation mới hơn vẫn đang PENDING, nhưng UI báo đồng bộ hoàn tất.

**Sửa:** trong cùng transaction ACK, kiểm tra còn operation chưa giải quyết cho note hay không rồi mới đổi trạng thái.

### Lỗi 10 — Gửi thao tác mới vượt qua thao tác BLOCKED cùng ghi chú

Operation A bị xung đột nhưng operation B sửa tiếp cùng ghi chú vẫn được gửi; server có thể có thứ tự trạng thái không mong muốn.

**Sửa:** truy vấn nextRunnable phải chặn operation có predecessor chưa được giải quyết cho cùng noteId, và cung cấp quy trình xử lý conflict.

### Lỗi 11 — Dùng một tên unique work cho mọi tài khoản

Work của tài khoản A có thể bị gộp hoặc chạy với ngữ cảnh của B.

**Sửa:** scope work, outbox, session và API client theo account/tenant; xác minh quyền ở Worker và server.

### Lỗi 12 — Dùng ExistingWorkPolicy.KEEP mà không xét cuộc đua khi Worker kết thúc

Một lệnh mới được commit ngay lúc Worker cũ đã thấy hàng đợi rỗng nhưng vẫn đang RUNNING; KEEP có thể bỏ lần enqueue mới.

**Sửa:** thiết kế tín hiệu đánh thức đáng tin cậy như **APPEND_OR_REPLACE**, hoặc dùng KEEP với cơ chế reconcile/wakeup được chứng minh giải quyết race. Dù chọn cách nào, outbox mới vẫn bền vững.

### Lỗi 13 — Tin rằng APPEND_OR_REPLACE là không có chi phí

Mỗi thao tác nhỏ thêm một WorkRequest vào chain, có thể tạo nhiều lượt chạy vô ích.

**Sửa:** dùng batching/coalescing tín hiệu, quản lý số lượng WorkRequest và đo năng lượng, nhưng **không bỏ mất thao tác đã commit**.

### Lỗi 14 — Xóa bản ghi ngay khi người dùng bấm Xóa

Không lưu tombstone/outbox DELETE, nên khi đồng bộ lại ghi chú bị tải xuống như chưa từng xóa.

**Sửa:** tạo DELETE operation trong cùng transaction với hành động ẩn/xóa local, giữ đủ thông tin tới khi ACK.

### Lỗi 15 — Coi Room syncState là bằng chứng server

Một lập trình viên có thể tự đặt **syncStatus = SYNCED** trong UI hoặc thao tác local mà chưa có xác nhận remote.

**Sửa:** chỉ cho Worker/repository đổi SYNCED theo hợp đồng ACK; đo thêm server receipt nếu cần.

### Lỗi 16 — Nuốt CancellationException

Coroutine bị hủy nhưng code catch mọi Exception và tiếp tục chạy, làm sai vòng đời/cleanup.

**Sửa:** truyền lại **CancellationException**, giải quyết lỗi I/O và lỗi dữ liệu riêng biệt; Worker bị hủy không được coi là server rollback.

### Lỗi 17 — Retry vô hạn khi cần đăng nhập hoặc dữ liệu xung đột

401/403 hoặc version conflict không được giải quyết chỉ bằng nhiều request giống nhau.

**Sửa:** dừng work đúng lúc, giữ operation trong Room, thông báo cần xác thực/chọn cách giải quyết, rồi lên lịch lại sau khi điều kiện được khắc phục.

### Lỗi 18 — Xóa DB khi migration thất bại

Với notebook ngoại tuyến, đây có thể là bản duy nhất của dữ liệu người dùng chưa gửi.

**Sửa:** giữ schema version, export schema, kiểm thử migration và có phương án phục hồi. Không dùng destructive migration như một “bản sửa nhanh” cho dữ liệu quan trọng.

## 18. Bài tập thực hành

### Bài 1 — Phân biệt hai trạng thái thành công

Người dùng đang offline, nhấn Lưu một ghi chú. Room commit thành công nhưng chưa có HTTP request nào được gửi. Hãy quyết định những câu nào đúng:

1. “Đã lưu trên thiết bị.”
2. “Đã đồng bộ với máy chủ.”
3. “Có thể đóng màn hình sau khi local commit, nếu outbox/reconcile được thiết kế đúng.”
4. “Có thể xóa outbox vì WorkManager đã được enqueue.”

Giải thích cho từng câu.

### Bài 2 — Điền thứ tự xử lý

Sắp xếp các bước sau theo thứ tự phù hợp:

~~~text
A. Gọi WorkManager.enqueueUniqueWork.
B. Sinh operationId và snapshot.
C. Bắt đầu Room transaction.
D. Ghi bản ghi notes.
E. Ghi bản ghi outbox.
F. COMMIT transaction.
G. Worker đọc outbox và gọi API.
H. Server xác nhận và Worker ACK operation.
~~~

Điều gì phải xảy ra nếu E lỗi? Nếu process chết giữa F và A thì sao?

### Bài 3 — Lỗi mất dữ liệu do hai transaction

Code giả:

~~~kotlin
suspend fun badSave(
    note: NoteEntity,
    operation: OutboxOperationEntity
) {
    noteDao.upsert(note)
    outboxDao.insert(operation)
}
~~~

Hãy sửa bằng **database.withTransaction**. Sau khi sửa, giải thích hai khả năng khi app bị kết thúc: **commit toàn bộ** hoặc **rollback toàn bộ**, thay vì nửa bảng này khác nửa bảng kia.

### Bài 4 — Một ghi chú sửa hai lần

Ghi chú có các operation:

~~~text
localSequence=11, operationId=op-A, body="A", state=PENDING
localSequence=12, operationId=op-B, body="B", state=PENDING
~~~

Worker gửi op-A thành công. Bây giờ được phép đánh dấu ghi chú SYNCED chưa? Được xóa op-A chưa? Op-B phải được gửi theo thứ tự nào? Nếu op-A bị BLOCKED, có nên gửi op-B trước không?

### Bài 5 — Timeout sau khi server đã commit

Server đã áp dụng **op-X**, nhưng HTTP response không tới Android. WorkManager chạy lại. Hãy nêu:

1. OperationId gửi lại là gì?
2. Payload có được phép thay đổi không?
3. Server cần lưu và trả dữ liệu gì để client không thực hiện trùng?
4. Khi nào Worker được xóa op-X khỏi outbox?

### Bài 6 — Race giữa commit và enqueue

Worker cũ vừa thấy outbox rỗng và chuẩn bị kết thúc. Trong lúc đó, Repository commit op-Y mới. Nếu scheduler dùng **ExistingWorkPolicy.KEEP**, điều gì có thể xảy ra? Đề xuất hai cách giúp op-Y cuối cùng được xử lý.

### Bài 7 — Xóa offline

Một ghi chú đã được đồng bộ đang xuất hiện trên thiết bị. Người dùng bấm Xóa khi không có mạng, nhưng app xóa hàng notes ngay mà không ghi outbox.

Giải thích tại sao ghi chú có thể xuất hiện lại. Thiết kế một transaction với **tombstone hoặc outbox DELETE** và các trường tối thiểu để retry.

### Bài 8 — Đồng bộ khi đổi tài khoản

A lưu một ghi chú khi offline, sau đó logout. B đăng nhập và WorkManager chạy. Những kiểm tra nào phải xảy ra trước khi Worker gửi operation? Có nên lấy bearer token của B để gửi bản ghi A không?

### Bài 9 — Kiểm thử rollback

Với hai bảng notes và note_outbox, cố tình làm **outbox.insert()** ném lỗi unique constraint bên trong một **withTransaction** sau khi notes.upsert() đã được gọi. Hãy viết các assertion cần kiểm tra và giải thích vì sao không được chỉ kiểm tra exception.

### Bài 10 — Server version conflict

Thiết bị A offline sửa ghi chú ở version 7, thiết bị B đã cập nhật server lên version 8. Khi A gửi, server trả xung đột. Hãy mô tả UI state, trạng thái operation trong outbox và cách một quyết định hợp nhất hợp lệ tạo operation mới.

### Bài 11 — Thứ tự và timestamp

Hai thao tác được lưu trong cùng mili giây. Nếu chỉ **ORDER BY createdAtMillis**, có bảo đảm đúng thứ tự ghi không? Giải thích vì sao **localSequence** auto-increment phù hợp hơn trong ví dụ này, đồng thời nêu giới hạn của nó khi có nhiều thiết bị.

### Bài 12 — Lập kế hoạch kiểm thử toàn diện

Thiết kế một ma trận có ít nhất **10 ca** cho ứng dụng ngoại tuyến với Room, ViewModel/Compose, WorkManager và API. Bắt buộc bao gồm offline lưu, crash trước/sau commit, HTTP timeout sau server commit, local ACK lỗi, hai lần sửa liên tiếp, xung đột server, logout và migration.

### Gợi ý tự đối chiếu

- **Bài 1:** (1) đúng nếu Room commit thành công; (2) sai vì chưa có server ACK; (3) đúng sau local commit nếu có outbox và cơ chế liveness/reconcile; (4) sai vì enqueue không xác nhận đồng bộ.
- **Bài 2:** B → C → D/E trong cùng transaction → F → A → G → H. Nếu E lỗi, rollback cả D; nếu crash giữa F và A, reconcile đọc operation đã commit.
- **Bài 3:** dùng database.withTransaction bao quanh cả notes.upsert và outbox.insert. Khi một trong hai câu lệnh lỗi, cả hai không được commit nửa chừng.
- **Bài 4:** sau ACK op-A, có thể xóa op-A trong transaction; **không** đánh dấu note SYNCED vì op-B vẫn PENDING. Gửi op-B sau op-A; nếu op-A BLOCKED thì không vượt qua nó.
- **Bài 5:** gửi lại **op-X + snapshot cũ**. Server cần receipt/idempotency cho operation; Worker xóa op-X chỉ sau xác nhận hợp lệ và transaction local ACK thành công.
- **Bài 6:** KEEP có thể bỏ wake-up mới khi work cũ vẫn chạy. Dùng APPEND_OR_REPLACE hoặc một cơ chế reconcile/wakeup đáng tin cậy để quét outbox về sau.
- **Bài 7:** không có lệnh DELETE nên server vẫn giữ note và có thể tải lại. Cần tombstone hoặc record DELETE trong transaction, gồm noteId, operationId, accountId, thứ tự và trạng thái.
- **Bài 8:** phải kiểm tra accountId, phiên và quyền, token/ApiClient đúng tài khoản. Không dùng token B cho operation A.
- **Bài 9:** sau lỗi unique constraint, note mới **không** xuất hiện, outbox operation vừa thêm không còn; nếu có bất kỳ hàng nào mới, transaction chưa được bao đúng.
- **Bài 10:** giữ bản local, đánh dấu BLOCKED, hiển thị cách giải quyết. Nếu người dùng chọn merge, tạo lệnh mới với payload/version và ID mới; không tự sửa operation cũ đã gửi.
- **Bài 11:** timestamp có thể trùng; localSequence dùng để sắp xếp các operation local theo thứ tự INSERT. Nó không tạo thứ tự toàn cục giữa thiết bị A và B.
- **Bài 12:** đối chiếu **trạng thái Room**, **lịch WorkManager**, **số request/operationId**, **kết quả server** và **UI**; không coi một HTTP attempt bằng một ý định nghiệp vụ hoặc một lần hoàn tất.

## 19. Checklist trước khi triển khai trên thiết bị thật

- [ ] Tên và scope của noteId/operationId được định nghĩa trong hợp đồng với server.
- [ ] Mỗi lần Lưu được chấp nhận tạo **một operationId mới** và một payload snapshot.
- [ ] Retry luôn dùng **cùng operationId, cùng payload** với thao tác đã lưu.
- [ ] note và outbox được ghi **trong cùng một Room transaction**.
- [ ] Khi transaction rollback, không có trạng thái note đã lưu nhưng operation bị thiếu.
- [ ] Chỉ gọi WorkManager **sau** khi local commit đã thành công.
- [ ] Có phương án **reconcilePending** nếu crash xảy ra giữa commit và enqueue.
- [ ] Không đánh dấu ghi chú SYNCED chỉ vì enqueue hoặc request HTTP đã bắt đầu.
- [ ] Worker đọc outbox trong Room, không lấy payload từ TextField/ViewModel.
- [ ] Worker giới hạn phạm vi tài khoản và không dùng token tài khoản khác.
- [ ] Các operation của cùng ghi chú có thứ tự ổn định và không vượt qua tiền nhiệm BLOCKED.
- [ ] Server kiểm tra idempotency key, payload và quyền truy cập.
- [ ] Server có quy tắc rõ cho timeout, 202, 409/412, 429 và 5xx.
- [ ] Xóa operation và cập nhật trạng thái note trong **cùng transaction ACK**.
- [ ] Nếu còn operation mới hơn, note vẫn PENDING sau ACK của lệnh cũ.
- [ ] Dữ liệu PENDING/BLOCKED được giữ khi WorkManager hết số lần thử.
- [ ] Có UI phân biệt **đã lưu cục bộ**, **chờ đồng bộ**, **bị chặn** và **đã đồng bộ**.
- [ ] Thao tác DELETE offline có tombstone hoặc outbox DELETE, không mất dấu vết.
- [ ] Có chính sách xung đột phiên bản giữa nhiều thiết bị.
- [ ] Không bật destructive migration đối với dữ liệu người dùng chưa đồng bộ.
- [ ] Có test rollback, test timeout sau server commit và test crash sau local commit.
- [ ] Khi logout hoặc restore backup, outbox được xử lý theo đúng account/retention policy.
- [ ] Có metric số operation tồn đọng, tuổi operation và số lỗi đồng bộ.

### 19.1. Những đoạn code còn cần tích hợp trong dự án thật

Các ví dụ được tách theo lớp để tập trung vào thứ tự thao tác. Trước khi chạy một dự án Android đầy đủ, cần:

1. Cấu hình plugin **KSP** và dependency Room/runtime/ktx cùng schema export cho **@Upsert**, **withTransaction** và các Entity/DAO.
2. Khai báo dependency **WorkManager KTX**, Lifecycle ViewModel, Kotlin Coroutines, Compose Material 3, Activity Compose và Lifecycle Runtime Compose tương thích.
3. Tạo **NotebookDatabase** duy nhất cho application process và inject vào Repository/Worker.
4. Tạo Retrofit client, JSON converter, HTTPS base URL và adapter xác thực gắn với đúng **accountId**.
5. Cấu hình **WorkerFactory hoặc Hilt Worker** cho OutboxSyncWorker có constructor thêm dependencies; không yêu cầu WorkManager tự suy đoán ba dependency bổ sung.
6. Tạo ViewModel qua factory/DI có **accountId**, noteId và repository được truyền đúng một lần cho destination hiện tại.
7. Bổ sung chính sách migration, bảo vệ dữ liệu người dùng, refresh authentication và UI xử lý conflict.

Không chạy DAO blocking trên main thread; các hàm Room **suspend** trong ví dụ được gọi từ coroutine. Không có kết quả benchmark hoặc chạy Gradle nào được giả định ở bước soạn bài.

### 19.2. Nếu muốn gửi expectedVersion cùng một lệnh

Mẫu UPSERT của bài không mang serverVersion trong payload; đó là thiết kế tối giản. Nếu thêm **If-Match/expectedVersion** để xử lý xung đột, cần lưu **phiên bản mong đợi của chính operation** một cách nhất quán. Với op-B được tạo trước khi op-A nhận ACK, version phù hợp cho op-B có thể chưa biết:

~~~text
op-A đang chờ gửi → serverVersion hiện biết là 7
op-B đã được ghi local sau op-A → chưa biết phiên bản sau op-A

Khi op-A ACK và trả version 8:
  Worker có thể chuẩn bị expectedVersion=8 cho op-B,
  ghi giá trị đó bền vững TRƯỚC lượt gửi op-B đầu tiên.

Retry op-B:
  Dùng lại đúng expectedVersion=8, operationId và payload.
~~~

**Đừng tính lại expectedVersion tùy ý sau timeout** vì server có thể đã áp dụng op-B rồi. Những trường ảnh hưởng tới quyết định server phải được giữ ổn định trong cùng commandId. Với nhiều thiết bị, server có thể trả conflict cần giải quyết dù thứ tự local đã đúng.

## 20. Tài liệu tham khảo

- **Android Developers — Save data in a local database using Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — Transactions trong Room:** https://developer.android.com/reference/androidx/room/RoomDatabaseKt
- **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Define your work requests:** https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work
- **Android Developers — Observe data with Flow/StateFlow in Compose:** https://developer.android.com/develop/ui/compose/state

Các API của Room, WorkManager, Kotlin và Compose có thể thay đổi giữa phiên bản thư viện; khi cấu hình dự án thực tế, đối chiếu tài liệu chính thức và dependency đang sử dụng. Các mã trạng thái HTTP/idempotency nêu ở đây là **hợp đồng minh họa**; luôn ưu tiên hợp đồng của server mà ứng dụng kết nối.

## 21. Ghi nhớ

**“Lưu thao tác trước khi yêu cầu đồng bộ” là một bất biến về thứ tự, không phải một nút bấm trong UI.** Khi người dùng nhấn Lưu, ứng dụng cần **commit đồng thời nội dung ghi chú và dấu vết thao tác trong Room**, rồi mới enqueue WorkManager. Nếu mạng lỗi, Activity bị hủy hoặc process chết, outbox vẫn mô tả chính xác thay đổi nào cần được gửi lại.

**Room cung cấp tính nguyên tử của dữ liệu local. WorkManager cung cấp lịch chạy có thể retry. Idempotency contract của server giúp chống tác dụng phụ trùng khi HTTP request đến nhiều lần.** Ba cơ chế này bổ trợ cho nhau nhưng không thay thế nhau. Đặc biệt, **timeout không chứng minh server chưa xử lý**, và **enqueue thành công không chứng minh dữ liệu đã đồng bộ**.

Với Kotlin và Jetpack Compose, hãy để ViewModel nhận ý định người dùng, Repository ghi local bằng transaction, Room Flow phát state để UI cập nhật và Worker đọc lại những thao tác bền vững. Bảo vệ account scope, giữ đúng thứ tự sửa/xóa, xử lý conflict và đối soát những lệnh tồn đọng. Kiểm thử các điểm crash và rollback trước khi đo hiệu năng hoặc phát hành ứng dụng ngoại tuyến qua Google Play.
