# Lưu ghi chú và lệnh chờ trong cùng một giao dịch Room

Người dùng mở ứng dụng ghi chú Android, sửa tiêu đề từ “Mua sữa” thành “Mua sữa và bánh”, rồi nhấn **Lưu** trong lúc điện thoại không có mạng. Ứng dụng phải làm được hai việc:

1. **Giữ thay đổi trên thiết bị** để người dùng thấy nội dung mới ngay và không mất dữ liệu khi rời màn hình.
2. **Ghi nhận một lệnh đồng bộ bền vững** để gửi thay đổi lên máy chủ khi có mạng.

Nếu hai việc này được ghi ở **hai bước độc lập**, hệ thống có thể bị dừng giữa chừng: ghi chú đã được sửa trong Room nhưng không có lệnh đồng bộ, hoặc có lệnh đồng bộ mà dữ liệu tương ứng chưa được lưu. Đó là lý do cần một **giao dịch Room (transaction)** chứa **cả bản ghi ghi chú và bản ghi lệnh chờ**.

Mẫu thiết kế này thường được gọi là **transactional outbox**. Nó không bảo đảm yêu cầu mạng chỉ được gửi đúng một lần; thay vào đó, nó bảo đảm **ý định gửi** được lưu cùng dữ liệu cục bộ, rồi một cơ chế nền như **WorkManager** có thể xử lý lại một cách an toàn.

Bài thuộc chương **Room** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức UI với **ViewModel và StateFlow**, lưu bằng **Room**, hỗ trợ offline-first và tác vụ nền với **WorkManager**, sau đó kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **ranh giới giao dịch cục bộ, tính nguyên tử, phục hồi lệnh chờ và phối hợp dữ liệu với đồng bộ nền**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích lỗi xảy ra nếu lưu ghi chú và enqueue lệnh đồng bộ thành **hai thao tác không nguyên tử**.
2. Phân biệt **transaction Room**, **outbox trong database** và **WorkManager work request**.
3. Thiết kế hai bảng `notes` và `outbox_commands` có khóa, revision và trạng thái phù hợp.
4. Dùng `RoomDatabase.withTransaction { ... }` để ghi nội dung ghi chú và lệnh outbox trong **một commit**.
5. Hiểu vì sao **rollback** phải bảo toàn trạng thái trước giao dịch khi một câu lệnh ghi thất bại.
6. Đặt việc gọi WorkManager **sau commit**, đồng thời có đường phục hồi nếu ứng dụng bị dừng trước khi enqueue.
7. Biết cách Worker đọc lệnh chờ, gửi với **idempotency key**, đánh dấu đã xử lý và retry có kiểm soát.
8. Tránh ghi đè trạng thái ghi chú mới khi lệnh của **revision cũ** được máy chủ xác nhận muộn.
9. Giải thích giới hạn của giao dịch cục bộ: nó **không bao trùm HTTP request hoặc database máy chủ**.
10. Viết kiểm thử về rollback, offline, lưu liên tiếp, crash window và lỗi mạng.

## 2. Tại sao hai thao tác lưu riêng lẻ chưa đủ?

Giả sử ứng dụng có code:

```kotlin
suspend fun saveNoteBad(note: NoteEntity) {
    noteDao.upsert(note)           // Bước A
    outboxDao.insert(command)      // Bước B
}
```

`command` trong ví dụ chỉ là một bản ghi outbox giả định. Nếu không có transaction bọc cả hai, mỗi câu lệnh SQL có thể được commit độc lập.

### Những trạng thái không mong muốn

| Thời điểm lỗi | `notes` | `outbox_commands` | Hậu quả |
| --- | --- | --- | --- |
| Trước bước A | Chưa đổi | Chưa có lệnh | Có thể thử lưu lại, chưa báo thành công |
| Sau A, trước B | **Đã đổi** | **Thiếu lệnh** | Thay đổi cục bộ có thể không bao giờ được đồng bộ |
| B ghi lỗi sau A | **Đã đổi** | **Thiếu lệnh** | UI dễ báo lỗi dù ghi chú thực tế đã đổi |
| Sau A và B | Đã đổi | Có lệnh | Trạng thái mong muốn |

Một ứng dụng offline-first không thể xem “đã sửa note” và “đã ghi ý định sync” là hai cam kết không liên quan, nếu nghiệp vụ yêu cầu **mọi sửa đổi cục bộ đều phải được đồng bộ về sau**.

### Transaction giải quyết phần nào?

```mermaid
flowchart TD
    A["Người dùng nhấn Lưu"] --> B["Bắt đầu Room transaction"]
    B --> C["Ghi NoteEntity"]
    C --> D["Ghi OutboxCommandEntity"]
    D --> E{"Cả hai ghi thành công?"}
    E -- "Có" --> F["COMMIT: note + outbox cùng tồn tại"]
    E -- "Không / exception" --> G["ROLLBACK: cả hai giữ trạng thái trước"]
    F --> H["Báo đã lưu cục bộ"]
    H --> I["Đề nghị WorkManager xử lý outbox"]
```

**Tính nguyên tử (atomicity)** ở đây có nghĩa: những thay đổi được thực hiện trong một transaction có thể được commit cùng nhau, hoặc được rollback nếu transaction kết thúc bằng lỗi. Không có trạng thái “note đã commit nhưng outbox chưa commit” **do chính hai câu lệnh trong cùng transaction**.

Đây là bảo đảm của **database cục bộ**, không phải giao dịch hai pha giữa Android và server.

## 3. Phân biệt ba đối tượng dễ nhầm

| Đối tượng | Nằm ở đâu? | Vai trò | Có chung transaction với `notes` được không? |
| --- | --- | --- | --- |
| `NoteEntity` | Database Room của ứng dụng | Nội dung ghi chú người dùng | Có |
| `OutboxCommandEntity` | **Cùng database Room** | Lệnh cần gửi, bền vững qua mất mạng/crash | **Có**, nếu cùng transaction |
| `OneTimeWorkRequest` | WorkManager quản lý bằng cơ chế riêng | Yêu cầu Android chạy code nền khi có điều kiện | **Không tự động** nằm trong transaction Room của ứng dụng |

Điểm then chốt: **outbox row không phải một WorkRequest**. Row outbox là **nguồn sự thật về việc gì còn cần đồng bộ**; WorkManager chỉ là **cơ chế đánh thức và chạy người xử lý**.

Nếu WorkManager chạy nhiều lần, mỗi lần Worker đọc outbox để xác định lệnh còn thiếu. Nếu việc enqueue WorkManager bị gián đoạn nhưng outbox vẫn có hàng chờ, một đường quét phục hồi có thể đánh thức lại Worker.

### “Đã lưu” khác “Đã đồng bộ”

- **Đã lưu cục bộ**: transaction ghi note + outbox thành công trong Room.
- **Chờ đồng bộ**: đã có outbox nhưng chưa có xác nhận tương ứng từ server.
- **Đang gửi**: Worker đã chọn một lệnh và đang cố giao tiếp với server.
- **Đã đồng bộ**: server đã xác nhận và app cập nhật lại trạng thái cục bộ phù hợp.
- **Cần xử lý**: ví dụ xác thực hết hạn, HTTP 409 hoặc dữ liệu bị server từ chối.

Không hiển thị “Đã đồng bộ” chỉ vì `workManager.enqueue(...)` trả về hoặc vì thiết bị đang có Wi-Fi.

## 4. Xác định yêu cầu nghiệp vụ trước khi viết bảng

Ta xây dựng một ứng dụng ghi chú với các giả định sau:

1. Một ghi chú có **ID ổn định** do client tạo; ví dụ UUID dạng chuỗi.
2. Người dùng được phép tạo/sửa ghi chú **khi không có mạng**.
3. Mỗi lần người dùng nhấn **Lưu** là một **ý định chỉnh sửa cục bộ**.
4. Server hỗ trợ xử lý lặp an toàn thông qua **`commandId`/idempotency key** hoặc một cơ chế tương đương.
5. Dữ liệu ghi chú và lệnh chờ nằm trong **cùng một Room database**.
6. **WorkManager** đọc lệnh còn chờ, thử gửi và cập nhật trạng thái.
7. Nếu cùng một ghi chú được sửa nhiều lần trước khi đồng bộ, ta cần giữ **revision** hoặc quy tắc gộp lệnh.
8. Nếu xóa ghi chú trước khi lệnh xóa được gửi, phải giữ **tombstone/outbox delete**, không xóa sạch mọi dấu vết đồng bộ.
9. Trong ví dụ chính, ta chỉ thực hành lệnh **UPSERT**; xóa và conflict được phân tích riêng.
10. Tên trạng thái trong Room là **mã kỹ thuật ổn định**, không phải chuỗi đã dịch như “Chờ đồng bộ”.

Những giả định này là **mô hình học tập**. API thật có thể quy định server ID, ETag, revision hoặc format payload khác; cần điều chỉnh hợp đồng đồng bộ nhưng **không bỏ yêu cầu atomic note + outbox**.

## 5. Thiết kế bảng `notes`

Một model Room tối giản:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val updatedAtEpochMillis: Long,
    val syncStatus: String
)
```

Ý nghĩa các trường:

| Trường | Vai trò |
| --- | --- |
| `id` | ID ghi chú ổn định qua tạo/sửa, có thể dùng UUID do client tạo |
| `title`, `body` | Nội dung đã commit vào database cục bộ |
| `localRevision` | Số phiên bản cục bộ tăng theo lần lưu |
| `updatedAtEpochMillis` | Thời điểm ghi nhận sửa đổi theo clock của client; hữu ích cho UI/trace, không thay thế kiểm soát xung đột server |
| `syncStatus` | Mã như `PENDING` hoặc `SYNCED` để UI biết tiến độ |

**Không dùng `updatedAtEpochMillis` làm cơ chế chống ghi đè tuyệt đối.** Đồng hồ thiết bị có thể sai hoặc bị chỉnh; version/revision/ETag theo hợp đồng server thường cần thiết để kiểm soát cập nhật cạnh tranh.

### Vì sao dùng `localRevision`?

Giả sử:

```text
Revision 1: title = "Mua sữa"
Revision 2: title = "Mua sữa và bánh"
```

Nếu request revision 1 được server xác nhận **sau khi** người dùng đã lưu revision 2 vào Room, UI **không được đổi note thành SYNCED** nếu revision 2 vẫn chưa được server chấp nhận. Một trường revision và câu lệnh SQL có điều kiện giúp giữ đúng trạng thái.

`localRevision` là phiên bản **của thiết bị/database cục bộ**, không mặc nhiên là server revision. Nếu cần đồng bộ nhiều thiết bị và conflict resolution, phải có thêm hợp đồng về phiên bản server.

## 6. Thiết kế bảng lệnh chờ `outbox_commands`

Trong ví dụ, mỗi lệnh UPSERT giữ **snapshot** của nội dung tại thời điểm người dùng nhấn Lưu.

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = ["noteId", "localRevision"]),
        Index(value = ["status", "createdAtEpochMillis"])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val noteId: String,
    val localRevision: Long,
    val commandType: String,
    val titleSnapshot: String,
    val bodySnapshot: String,
    val status: String,
    val attemptCount: Int,
    val createdAtEpochMillis: Long
)
```

### Vì sao copy title/body vào outbox?

Có hai hướng thiết kế hợp lệ:

1. **Snapshot command:** outbox giữ nội dung đúng của lần lưu. Khi worker xử lý lệnh revision 1, nó gửi snapshot revision 1 dù người dùng đã tiếp tục sửa thành revision 2.
2. **Pointer-to-current-state:** outbox giữ note ID, còn worker đọc bản note hiện tại khi gửi. Cách này phù hợp khi nghiệp vụ cho phép gộp nhiều thay đổi, nhưng phải thiết kế kỹ việc đánh dấu revision nào đã được server nhận.

Bài dùng **snapshot command** để mỗi lệnh biểu đạt một sự kiện rõ ràng, dễ kiểm thử **atomicity** và **idempotency**. Nó tăng dung lượng vì lưu bản sao nội dung; với ghi chú rất dài hoặc có attachment, nên cân nhắc mô hình snapshot/reference/delta khác và chi phí bảo mật/lưu trữ tương ứng.

### Vì sao cần `commandId`?

`commandId` là định danh ổn định của **một lệnh logic**, không phải ID của **mỗi lần thử gửi HTTP**.

- Gửi lần 1 timeout → dùng lại **cùng commandId** ở lần retry.
- Worker bị dừng sau khi server đã chấp nhận → dùng lại **cùng commandId**.
- Ứng dụng khởi động lại và đọc outbox → dùng lại **cùng commandId**.

Đổi `commandId` mỗi lần retry sẽ làm mất khả năng khử trùng lệnh ở server.

### `status` và trạng thái đồng bộ của note không giống nhau

`OutboxCommandEntity.status` mô tả **trạng thái thực thi một lệnh**: `PENDING`, `IN_FLIGHT`, `BLOCKED`...

`NoteEntity.syncStatus` mô tả **tình trạng ghi chú mà UI cần biết**: `PENDING`, `SYNCED`, `NEEDS_ATTENTION`...

Một note có thể có nhiều command chưa hoàn thành. Vì vậy không nên suy luận “đã xong lệnh cũ” là “mọi thay đổi của note đã đồng bộ”.

## 7. DAO đọc và ghi hai bảng

Dùng `@Dao`, `@Upsert` và `@Insert` để thao tác với Room.

### `NoteDao`

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id")
    suspend fun findById(id: String): NoteEntity?

    @Query(
        "SELECT * FROM notes " +
        "ORDER BY updatedAtEpochMillis DESC"
    )
    fun observeNotes(): Flow<List<NoteEntity>>

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "UPDATE notes SET syncStatus = 'SYNCED' " +
        "WHERE id = :id AND localRevision = :revision"
    )
    suspend fun markSyncedIfCurrent(
        id: String,
        revision: Long
    ): Int
}
```

Câu `markSyncedIfCurrent` trả số hàng được cập nhật. Nếu note đã lên revision mới, điều kiện revision cũ không khớp và hàm trả `0`; lúc đó **không đánh dấu sai revision mới là SYNCED**.

### `OutboxDao`

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: OutboxCommandEntity)

    @Query(
        "SELECT * FROM outbox_commands " +
        "WHERE status = 'PENDING' " +
        "ORDER BY createdAtEpochMillis, commandId " +
        "LIMIT 1"
    )
    suspend fun findFirstPending(): OutboxCommandEntity?

    @Query(
        "DELETE FROM outbox_commands WHERE commandId = :id"
    )
    suspend fun deleteById(id: String): Int

    @Query(
        "SELECT COUNT(*) FROM outbox_commands " +
        "WHERE status = 'PENDING'"
    )
    suspend fun countPending(): Int

    @Query("SELECT COUNT(*) FROM outbox_commands")
    suspend fun countAll(): Int
}
```

**Lưu ý:** `findFirstPending()` ở đây là bản tối giản phục vụ demo. Trong sản phẩm có nhiều Worker hoặc một lệnh có thể bị gửi dở khi tiến trình chết, phải có cơ chế **claim/lease/recovery**, được phân tích ở mục sau. Không nên hiểu câu query đơn giản này tự đảm bảo chỉ một worker có thể gửi một command.

### Vì sao `ABORT` thay vì `REPLACE` cho lệnh outbox?

`commandId` phải nhận diện duy nhất một hành động. Nếu vô tình insert lặp cùng ID, `ABORT` khiến câu lệnh thất bại; trong một transaction, lỗi đó có thể làm **rollback cả note update**.

Dùng `REPLACE` không kiểm soát có thể ghi đè lệnh đang chờ, thay snapshot/attempt count và phá tính idempotent. `IGNORE` cũng có thể che lỗi logic khi một bản ghi note mới được commit nhưng lệnh tương ứng không được thêm. Chọn conflict strategy theo **bất biến nghiệp vụ** chứ không theo cách làm code “không ném exception”.

## 8. Khai báo RoomDatabase

Database chứa cả hai entity:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxCommandEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
```

**Điểm bắt buộc:** note và outbox phải thuộc **cùng một instance Room database** nếu bạn muốn `withTransaction` bảo vệ hai thao tác như một đơn vị. Hai database SQLite khác nhau, hoặc một Room DB và một Preferences/DataStore riêng, **không tự tạo transaction chung**.

### Tạo database trong ứng dụng

```kotlin
import androidx.room.Room

val db = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
).build()
```

Đoạn này minh họa cách tạo database. Thực tế, nên cấp **một instance** theo phạm vi ứng dụng (qua dependency injection/singleton phù hợp), không tạo database mới trong mỗi composable hoặc mỗi lần người dùng nhấn Lưu.

### Phụ thuộc thư viện

Một module Android thông thường cần Room runtime, compiler (KSP hoặc cấu hình annotation processor tương ứng), và các API Kotlin/coroutines cần thiết cho cách truy cập đã chọn. Khi dùng `RoomDatabase.withTransaction`, cần có extension tương ứng trong version Room đang sử dụng (thường nằm trong `androidx.room:room-ktx` ở nhiều cấu hình Room). Không sao chép version catalog alias nếu dự án chưa định nghĩa chúng.

Ví dụ minh họa khi dùng KSP:

```kotlin
dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
}
```

Tên alias `libs.androidx.room.*` cần có trong version catalog của dự án. Kiểm tra phiên bản Room, Kotlin, KSP và các artifact theo cấu hình thật, đặc biệt khi nâng cấp các phiên bản major.

## 9. Lưu note và outbox trong một `withTransaction`

Đây là **phần code cốt lõi** của bài học.

### Hợp đồng đầu vào và kết quả

```kotlin
data class SaveNoteInput(
    val noteId: String,
    val title: String,
    val body: String
)

data class LocalSaveReceipt(
    val noteId: String,
    val localRevision: Long,
    val commandId: String
)
```

`LocalSaveReceipt` là bằng chứng **giao dịch cục bộ đã thành công** theo kết quả hàm repository. Nó chưa chứng minh server đã nhận dữ liệu.

### Repository ghi cả hai bảng

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class NotesRepository(
    private val db: NotesDatabase,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() },
    private val newCommandId: () -> String =
        { UUID.randomUUID().toString() }
) {
    private val notes = db.noteDao()
    private val outbox = db.outboxDao()

    suspend fun saveLocally(
        input: SaveNoteInput
    ): LocalSaveReceipt {
        require(input.noteId.isNotBlank())
        require(input.title.isNotBlank())

        val commandId = newCommandId()
        val timestamp = nowMillis()

        return db.withTransaction {
            val previous = notes.findById(input.noteId)
            val nextRevision =
                (previous?.localRevision ?: 0L) + 1L

            val note = NoteEntity(
                id = input.noteId,
                title = input.title,
                body = input.body,
                localRevision = nextRevision,
                updatedAtEpochMillis = timestamp,
                syncStatus = "PENDING"
            )

            val command = OutboxCommandEntity(
                commandId = commandId,
                noteId = input.noteId,
                localRevision = nextRevision,
                commandType = "UPSERT",
                titleSnapshot = input.title,
                bodySnapshot = input.body,
                status = "PENDING",
                attemptCount = 0,
                createdAtEpochMillis = timestamp
            )

            notes.upsert(note)
            outbox.insert(command)

            LocalSaveReceipt(
                noteId = input.noteId,
                localRevision = nextRevision,
                commandId = commandId
            )
        }
    }
}
```

### Điểm quyết định là cặp lệnh bên trong block

```kotlin
return db.withTransaction {
    // Đọc phiên bản hiện tại.
    // Tính phiên bản mới.
    notes.upsert(note)
    outbox.insert(command)
    LocalSaveReceipt(...)
}
```

Mỗi thao tác trong block sử dụng cùng database:

1. Room mở transaction phù hợp trước khi chạy block.
2. Đọc ghi chú hiện tại và tính `nextRevision` được thực hiện trong phạm vi transaction.
3. Ghi note phiên bản mới.
4. Ghi lệnh outbox mang **cùng note ID + revision + snapshot**.
5. Nếu block kết thúc thành công, Room commit.
6. Nếu một thao tác ném exception và exception **thoát khỏi block**, transaction rollback.
7. Kết quả `LocalSaveReceipt` chỉ đến tay caller sau khi `withTransaction` hoàn thành thành công.

### Vì sao lấy revision bên trong transaction?

Nếu đọc revision **trước** transaction, hai coroutine lưu cùng một ghi chú có thể cùng đọc `revision = 2`, rồi đều cố ghi revision 3, gây mất thứ tự logic.

Đọc và cập nhật bên trong transaction giúp các lần ghi của cùng Room database được điều phối theo cơ chế transaction của Room/SQLite. Tuy nhiên, đây **không phải bảo đảm đồng bộ đa thiết bị**; server revision và xung đột giữa hai thiết bị vẫn là vấn đề độc lập.

### Vì sao tạo `commandId` trước transaction?

Việc tạo UUID không cần truy cập Room. Đặt trước transaction giúp block SQL ngắn hơn và dễ test với generator cố định. Điều quan trọng không phải vị trí tạo UUID, mà là **không tạo lại ID khi retry cùng command đã được commit**.

### Có thể dùng `@Transaction` không?

Có. Room hỗ trợ `@Transaction` trên những phương thức DAO phù hợp. Một phương thức DAO thực hiện một chuỗi truy vấn có thể được khai báo để Room chạy như một transaction. Ví dụ ý tưởng:

```kotlin
@Dao
interface NoteWriteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertCommand(command: OutboxCommandEntity)

    @Transaction
    suspend fun saveBoth(
        note: NoteEntity,
        command: OutboxCommandEntity
    ) {
        upsert(note)
        insertCommand(command)
    }
}
```

Mẫu DAO này được dùng để **minh họa `@Transaction`**; logic đọc revision và tạo command ID vẫn phải được tổ chức ở ranh giới hợp lý. `db.withTransaction { ... }` thường dễ đọc khi repository cần phối hợp **nhiều DAO**, như trong ví dụ chính.

**Không đặt `@Transaction` lên một hàm Kotlin tùy ý ở ViewModel rồi kỳ vọng Room tự mở transaction**: annotation có ý nghĩa khi Room xử lý đúng phương thức DAO/khả năng được hỗ trợ, còn `withTransaction` được gọi trên RoomDatabase ở tầng repository.

## 10. Điều gì được bảo đảm — và điều gì không?

### Bảo đảm trong phạm vi transaction

| Tình huống | Kết quả mong đợi của transaction |
| --- | --- |
| Upsert note và insert outbox đều thành công | Cả hai cùng commit |
| Insert outbox vi phạm khóa duy nhất | Transaction rollback, note giữ trạng thái cũ |
| Một câu SQL ném lỗi và lỗi thoát khỏi block | Transaction rollback |
| Ứng dụng bị dừng trước commit | Thay đổi chưa commit không được xem là thành công |
| Ứng dụng bị dừng sau commit | Note và outbox đã commit cùng nhau, theo bảo đảm SQLite/Room và điều kiện lưu trữ thông thường |

### Không bảo đảm

- **Không** có transaction nguyên tử giữa Room và máy chủ HTTP.
- **Không** có transaction nguyên tử giữa Room database của ứng dụng và cơ sở dữ liệu nội bộ của WorkManager.
- **Không** tự bảo đảm lệnh chỉ được gửi đúng một lần qua mạng.
- **Không** tự xử lý conflict khi nhiều thiết bị sửa cùng note.
- **Không** chứng minh đã đồng bộ chỉ vì lệnh đã được ghi vào outbox.
- **Không** ngăn mọi kiểu mất dữ liệu do gỡ cài đặt, xóa dữ liệu app, hỏng thiết bị hoặc lỗi lưu trữ bên ngoài giả định bình thường.

**Bất biến chính:** sau một giao dịch lưu thành công, **không thể có note revision mới mà thiếu outbox command tương ứng chỉ vì lỗi xảy ra giữa hai câu ghi của transaction đó**.

## 11. Vì sao không gọi HTTP hoặc WorkManager bên trong transaction?

Một cách triển khai nên tránh:

```kotlin
// Không nên đưa network I/O vào transaction Room.
db.withTransaction {
    notes.upsert(note)
    api.pushNote(note)   // Có thể chờ hàng giây, timeout...
    outbox.insert(command)
}
```

Lý do:

1. Transaction Room/SQLite cần ngắn, không nên giữ tài nguyên/khóa database trong lúc chờ mạng.
2. Server có thể commit dù request client timeout; rollback Room không rollback server.
3. Nếu app bị hủy sau HTTP success nhưng trước Room commit, hai phía lệch nhau.
4. Những thao tác khác cần ghi Room có thể bị chặn hoặc tăng độ trễ.
5. Thêm HTTP vào block không biến nó thành giao dịch phân tán an toàn.

Tương tự, không nên xem:

```kotlin
db.withTransaction {
    notes.upsert(note)
    outbox.insert(command)
    workManager.enqueue(workRequest)
}
```

là “giao dịch ba phần”. `enqueue` không tham gia transaction SQLite của Room ứng dụng. Nếu enqueue thành công nhưng Room rollback, Worker có thể vẫn được lên lịch; nếu enqueue lỗi nhưng Room commit thì state lệch về mặt lịch chạy. **Cần tách việc lưu ý định bền vững khỏi việc đánh thức xử lý nền**.

## 12. Enqueue WorkManager **sau** khi commit

Một mô hình phù hợp:

```mermaid
sequenceDiagram
    participant U as Compose UI
    participant V as ViewModel
    participant R as NotesRepository
    participant DB as Room
    participant WM as WorkManager
    U->>V: Nhấn Lưu
    V->>R: saveLocally(input)
    R->>DB: BEGIN
    R->>DB: upsert note
    R->>DB: insert outbox
    DB-->>R: COMMIT
    R-->>V: LocalSaveReceipt
    V->>U: Đã lưu cục bộ; chờ đồng bộ
    V->>WM: enqueueUniqueWork
    Note over WM: Chạy khi Android cho phép
    WM->>DB: Đọc command PENDING
```

**Chỉ enqueue sau khi đã có transaction commit thành công.** Tránh báo “đã lưu” trước khi repository trả kết quả.

### Một scheduler dành riêng cho outbox

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

class OutboxSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(
                NetworkType.CONNECTED
            )
            .build()

        val work = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
            .setConstraints(constraints)
            .build()

        workManager.enqueueUniqueWork(
            "notes-outbox-sync",
            ExistingWorkPolicy.KEEP,
            work
        )
    }
}
```

`OutboxSyncWorker` sẽ được định nghĩa ở phần xử lý nền. Dùng `ExistingWorkPolicy.KEEP` để không tạo thêm nhiều chuỗi work cùng tên khi người dùng nhấn Lưu liên tiếp. Nhưng điều đó **không phải một lock phân tán** và không bảo đảm mọi lệnh mới đều được xử lý nếu một worker đang gần hoàn tất.

### Race quan trọng với `KEEP`

Giả sử worker A vừa kiểm tra “outbox rỗng” nhưng **chưa kết thúc**. Đúng lúc đó người dùng commit lệnh B và gọi `enqueueUniqueWork(... KEEP ...)`. Vì work A vẫn tồn tại, `KEEP` có thể không tạo work mới; A sau đó hoàn tất và B có thể **chưa được đánh thức ngay**.

Để tránh bỏ quên B, thiết kế cần **recovery/reconciliation**: ví dụ một công việc quét outbox được bảo đảm đã lên lịch, trigger lại khi app foreground/startup, hoặc một cơ chế lên lịch khác có xử lý race rõ ràng. Không tuyên bố `KEEP` tự tạo bảo đảm “mọi commit luôn có worker sau đó”.

### Nếu việc enqueue bị lỗi thì có cần rollback note?

**Không** nên giả vờ rằng có thể rollback transaction đã commit. Nếu `saveLocally` thành công nhưng `requestSync` không thực hiện được, dữ liệu/command đã bền vững trong Room. UI có thể báo “Đã lưu trên thiết bị; đang chờ đồng bộ”, còn cơ chế recovery sẽ đánh thức outbox ở lần thích hợp.

Bọc scheduler trong lớp điều phối riêng để lỗi lập lịch được ghi nhận, không làm caller hiểu nhầm rằng ghi Room thất bại:

```kotlin
suspend fun saveAndSchedule(
    input: SaveNoteInput,
    repository: NotesRepository,
    scheduler: OutboxSyncScheduler
): LocalSaveReceipt {
    val receipt = repository.saveLocally(input)

    try {
        scheduler.requestSync()
    } catch (cancel: kotlinx.coroutines.CancellationException) {
        // Outbox đã commit; công việc phục hồi phải tự quét lại.
        throw cancel
    } catch (error: Exception) {
        // Ghi telemetry an toàn và đánh dấu nhu cầu phục hồi.
        // Không tuyên bố ghi Room thất bại.
    }

    return receipt
}
```

Ví dụ này minh họa ranh giới: một caller bị hủy giữa commit và enqueue có thể không nhận receipt, **nhưng note + outbox vẫn đã commit**. Cơ chế recovery là bắt buộc nếu muốn không bỏ lệnh.

## 13. Phục hồi “crash window” giữa commit và lịch chạy

Giao dịch Room đã giải quyết khoảng hở **giữa ghi note và ghi command**. Nhưng vẫn có một khoảng hở khác:

```text
COMMIT note + outbox thành công
           │
           │ app bị kill/crash tại đây
           ▼
Chưa gọi được WorkManager.enqueueUniqueWork(...)
```

Ở thời điểm đó:

- Note đã được lưu.
- Outbox vẫn chứa `PENDING`.
- **Chưa chắc có WorkRequest nào được tạo.**

Đây **không làm mất lệnh** nếu ta coi **Room outbox** là nguồn sự thật và có đường đánh thức lại.

### Những trigger phục hồi có thể dùng

1. **Khi ứng dụng khởi động hoặc vào foreground:** kiểm tra outbox có lệnh đang chờ rồi đề nghị scheduler chạy.
2. **Sau mỗi giao dịch local save:** enqueue ngay sau commit, như ở mục 12.
3. **Một periodic/reconciliation worker đã được lên lịch từ trước:** định kỳ rà soát outbox theo chính sách WorkManager và Android.
4. **Sau khi người dùng đăng nhập lại:** đánh thức lệnh bị chặn vì authentication.
5. **Sau khi người dùng giải quyết conflict:** chuyển lệnh về trạng thái có thể gửi và trigger tiếp.
6. **Khi dữ liệu đồng bộ mới xuất hiện:** cơ chế điều phối riêng có thể enqueue thêm công việc, nhưng phải giải quyết race khi worker cũ sắp kết thúc.

**Giới hạn:** Nếu app bị kill **trước khi enqueue**, không có periodic/reconciliation work đã được lên lịch và người dùng không mở app nữa, Android **không thể tự đoán** rằng bạn muốn quét outbox. Vì vậy, “chỉ enqueue sau mỗi save” chưa đủ cho yêu cầu phục hồi mạnh; cần ít nhất một **trigger độc lập với thời điểm save**.

### Không đặt `scheduleRecovery()` vào từng composable tùy tiện

Cơ chế khôi phục nên nằm ở ứng dụng/repository/scheduler hoặc lifecycle của app, không trong thân một composable có thể recomposition nhiều lần. Mỗi lần màn hình vẽ lại không được tự tạo một work request mới.

## 14. Worker xử lý lệnh như thế nào?

Một vòng xử lý outbox có các bước logic:

```mermaid
flowchart TD
    A["Worker được đánh thức"] --> B["Tìm lệnh PENDING hoặc lease đã hết hạn"]
    B --> C{"Có lệnh?"}
    C -- "Không" --> D["Success / kết thúc lượt"]
    C -- "Có" --> E["Claim lệnh trong Room transaction"]
    E --> F["Gửi request ra mạng với commandId ổn định"]
    F --> G{"Kết quả?"}
    G -- "Server xác nhận" --> H["Room transaction: ACK command + note status theo revision"]
    G -- "Timeout/transport/5xx có thể retry" --> I["Giữ lệnh để retry, backoff"]
    G -- "401/409/422 cần xử lý" --> J["Giữ lệnh; BLOCKED hoặc Needs attention"]
    H --> B
```

**Một nguyên tắc quan trọng:** HTTP request phải xảy ra **ngoài** transaction Room. Sau khi có response, mở **transaction mới** để xử lý kết quả cục bộ.

### Không coi `Result.success()` của Worker là server sync success

`CoroutineWorker.Result.success()` chỉ báo work request hoàn thành theo logic của Worker. Nếu Worker phát hiện lệnh bị BLOCKED và giao quyền xử lý cho người dùng, nó có thể kết thúc công việc mà note vẫn **chưa đồng bộ**. Trạng thái Room/outbox mới là căn cứ UI hiển thị.

## 15. Tránh hai worker cùng lấy một lệnh: claim/lease

Đoạn `findFirstPending()` ở mục 7 chỉ **đọc** một row. Nếu hai worker chạy song song, cả hai có thể đọc cùng command rồi gửi trùng.

Một chiến lược thường gặp:

- Trạng thái `PENDING`: chưa được worker chiếm.
- Trạng thái `IN_FLIGHT`: worker đang xử lý.
- `leaseUntilEpochMillis`: thời hạn claim; hết hạn thì có thể thu hồi.
- `claimToken`: ID duy nhất của một lần claim, để worker cũ không sửa trạng thái khi worker khác đã nhận lại.

Có thể mở rộng `OutboxCommandEntity` bằng hai trường:

```kotlin
// Thêm vào OutboxCommandEntity khi thiết kế claim:
val leaseUntilEpochMillis: Long = 0L
val claimToken: String? = null
```

Đoạn trên là **phần mở rộng schema**, không phải code đặt ngoài class. Khi áp dụng vào database đã phát hành, cần **Room migration** để thêm cột. Nếu triển khai mới từ đầu, có thể thêm trường ngay vào entity trước khi tạo DB.

### Chọn command có thể claim

Một query minh họa khi đã bổ sung hai trường:

```kotlin
@Query(
    """
    SELECT * FROM outbox_commands AS c
    WHERE (
        c.status = 'PENDING'
        OR (
            c.status = 'IN_FLIGHT'
            AND c.leaseUntilEpochMillis <= :now
        )
    )
    ORDER BY c.createdAtEpochMillis, c.commandId
    LIMIT 1
    """
)
suspend fun findClaimable(now: Long): OutboxCommandEntity?
```

### Claim có điều kiện

```kotlin
@Query(
    """
    UPDATE outbox_commands
    SET status = 'IN_FLIGHT',
        claimToken = :token,
        leaseUntilEpochMillis = :until,
        attemptCount = attemptCount + 1
    WHERE commandId = :commandId
      AND (
          status = 'PENDING'
          OR (
              status = 'IN_FLIGHT'
              AND leaseUntilEpochMillis <= :now
          )
      )
    """
)
suspend fun tryClaim(
    commandId: String,
    token: String,
    now: Long,
    until: Long
): Int
```

### Repository claim trong transaction

```kotlin
data class ClaimedCommand(
    val command: OutboxCommandEntity,
    val token: String
)

suspend fun claimNextCommand(
    db: NotesDatabase,
    nowMillis: Long
): ClaimedCommand? = db.withTransaction {
    val dao = db.outboxDao()
    val candidate = dao.findClaimable(nowMillis)
        ?: return@withTransaction null

    val token = java.util.UUID
        .randomUUID()
        .toString()

    val claimed = dao.tryClaim(
        commandId = candidate.commandId,
        token = token,
        now = nowMillis,
        until = nowMillis + 120_000L
    )

    if (claimed == 1) {
        ClaimedCommand(candidate, token)
    } else {
        null
    }
}
```

Mẫu này dùng **lease 120 giây để minh họa**, không phải giá trị khuyến nghị cố định. Thời gian lease phải xét `callTimeout`, thời gian xử lý mạng và khả năng worker bị dừng. Nếu request còn chạy khi lease hết hạn, một worker khác có thể claim lại và gửi trùng. **Idempotency phía server** vẫn cần thiết.

### Vấn đề thứ tự lệnh trên cùng một ghi chú

Query `findClaimable` đơn giản **chưa áp dụng thứ tự revision theo note**. Nếu có lệnh revision 1 đang `IN_FLIGHT` và revision 2 `PENDING`, một worker khác có thể chọn revision 2 trước. Nếu server yêu cầu xử lý theo thứ tự:

- Chỉ claim revision mới khi mọi command revision cũ của note đã được ACK hoặc đã được giải quyết.
- Hoặc gộp/coalesce những lệnh có thể thay thế nhau theo chính sách được chứng minh an toàn.
- Hoặc đưa revision/ETag vào request để server từ chối ghi đè lạc hậu.

Ví dụ điều kiện lọc bổ sung khi cần tuần tự từng note:

```sql
AND NOT EXISTS (
    SELECT 1
    FROM outbox_commands AS older
    WHERE older.noteId = c.noteId
      AND older.localRevision < c.localRevision
)
```

Điều kiện trên cần được gắn vào query `findClaimable` với cấu trúc `WHERE` hợp lệ và sử dụng trong chiến lược trạng thái nhất quán. Nó ngăn claim revision mới khi bản ghi revision cũ **vẫn còn trong outbox**, kể cả khi lệnh cũ đang BLOCKED. App phải có chính sách giải quyết lệnh BLOCKED, nếu không các revision sau sẽ bị chặn mãi.

## 16. Gửi HTTP với `commandId` ổn định

Một API giả định:

```kotlin
data class UpsertNoteRequest(
    val noteId: String,
    val localRevision: Long,
    val title: String,
    val body: String
)

interface NotesApi {
    @retrofit2.http.PUT("notes/{id}")
    suspend fun upsertNote(
        @retrofit2.http.Path("id") id: String,
        @retrofit2.http.Header("Idempotency-Key")
        commandId: String,
        @retrofit2.http.Body request: UpsertNoteRequest
    ): retrofit2.Response<Unit>
}
```

Khi gửi command:

```kotlin
suspend fun sendCommand(
    api: NotesApi,
    command: OutboxCommandEntity
): retrofit2.Response<Unit> =
    api.upsertNote(
        id = command.noteId,
        commandId = command.commandId,
        request = UpsertNoteRequest(
            noteId = command.noteId,
            localRevision = command.localRevision,
            title = command.titleSnapshot,
            body = command.bodySnapshot
        )
    )
```

Trong ví dụ, server **được giả định** hỗ trợ header `Idempotency-Key` và cách upsert theo ID. **Không có bảo đảm nào chỉ từ việc client gửi header**; server phải thật sự triển khai kiểm tra/trả lại kết quả của lệnh cùng khóa.

### Nếu server không hỗ trợ idempotency?

Bạn vẫn có thể giữ outbox để đảm bảo ý định bền vững, nhưng phải thiết kế cách tránh lặp bằng ID tài nguyên do client định nghĩa, điều kiện version, API reconcile hoặc quy tắc server riêng. Không thể khẳng định **exactly-once delivery** chỉ bằng Room + WorkManager + retry.

### Nếu response bị timeout?

Client không biết chắc server đã apply chưa. Do đó:

- Không xóa outbox khi chỉ nhận timeout.
- Giữ cùng `commandId` cho lần retry.
- Không tạo command mới thay thế chỉ vì lần gửi cũ chưa có response.
- Đọc/đối chiếu trạng thái server theo hợp đồng khi cần.

## 17. ACK command và cập nhật note phải nhất quán

Khi server xác nhận lệnh thành công, Worker cần:

1. Ghi nhận command đã xử lý (có thể **xóa row outbox** hoặc chuyển `ACKED` theo chính sách lưu vết).
2. Đánh dấu ghi chú `SYNCED` **chỉ khi revision hiện tại khớp revision được ACK**.

Hai thao tác này cũng nên nằm **trong một transaction Room**.

### Mẫu xử lý ACK

```kotlin
suspend fun acknowledgeCommand(
    db: NotesDatabase,
    command: OutboxCommandEntity,
    claimToken: String
) {
    db.withTransaction {
        val outbox = db.outboxDao()

        // Bản thực tế cần thêm query lấy command theo ID.
        val current = outbox.findById(command.commandId)
            ?: return@withTransaction

        // Worker đã mất quyền claim thì không thay row.
        if (
            current.status != "IN_FLIGHT" ||
            current.claimToken != claimToken
        ) return@withTransaction

        outbox.deleteById(command.commandId)

        db.noteDao().markSyncedIfCurrent(
            id = command.noteId,
            revision = command.localRevision
        )
    }
}
```

Ví dụ trên dùng phiên bản entity có `claimToken` như ở mục 15. Để chạy được, bổ sung vào `OutboxDao`:

```kotlin
@Query(
    "SELECT * FROM outbox_commands " +
    "WHERE commandId = :id LIMIT 1"
)
suspend fun findById(
    id: String
): OutboxCommandEntity?
```

Với schema thực, nên đặt các query và các kiểu trong những class/package phù hợp; những đoạn `@Query` bổ sung là **phương thức của `OutboxDao`**, không phải top-level function đứng ngoài interface DAO.

### Tình huống revision cũ được ACK muộn

```text
t0: Note revision 1, status PENDING
t1: Worker gửi command revision 1
t2: Người dùng lưu revision 2, note status PENDING
t3: Server ACK command revision 1
t4: Worker xóa command revision 1
    UPDATE notes ... WHERE localRevision = 1 → 0 rows
t5: Note revision 2 vẫn PENDING
```

Vì `markSyncedIfCurrent` có điều kiện revision, ACK cũ không làm UI báo “Đã đồng bộ” sai. Revision 2 còn lệnh riêng trong outbox cho lần gửi tiếp theo.

Nếu sản phẩm muốn giữ lịch sử lệnh và server response, có thể chuyển command sang `ACKED` rồi định kỳ dọn theo chính sách retention, thay vì xóa ngay. Khi đó query “chưa được xử lý” phải loại command ACKED; điều kiện `NOT EXISTS` cho lệnh cũ phải cân nhắc trạng thái ACKED để không khóa các revision sau.

## 18. Xử lý retry và lỗi không thể tự phục hồi

Không phải HTTP error nào cũng nên `Result.retry()`.

| Kết quả mạng | Phản ứng outbox | Gợi ý quyết định |
| --- | --- | --- |
| Timeout hoặc mất kết nối | Giữ command và cho phép retry | Backoff, giữ ID |
| HTTP 408, 429, 502, 503, 504 | Thường có thể retry với giới hạn | Tôn trọng `Retry-After` khi có |
| HTTP 401 | Chặn gửi nếu không refresh token được | Yêu cầu đăng nhập lại |
| HTTP 403 | Có thể cần quyền/trợ giúp | Không retry mù |
| HTTP 409/412 | Conflict cần giải quyết | Giữ snapshot, server/base revision để merge |
| HTTP 422 | Dữ liệu không hợp lệ | Cần sửa payload hoặc hợp đồng |
| Lỗi TLS/chứng chỉ | Không bỏ qua kiểm tra TLS | Chẩn đoán bảo mật |
| Thành công 2xx phù hợp hợp đồng | ACK command trong Room | Cập nhật note theo revision hiện hành |

### Trả về trạng thái `PENDING` sau lỗi có thể retry

Khi đã claim một row thành `IN_FLIGHT`, một lỗi transient cần chuyển row đó về **`PENDING`** (hoặc để lease hết hạn nếu tiến trình bị kill), rồi WorkManager có thể retry.

Cần cập nhật có điều kiện `claimToken` để một worker cũ không vô tình reset claim của worker mới.

```kotlin
@Query(
    """
    UPDATE outbox_commands
    SET status = 'PENDING',
        claimToken = NULL,
        leaseUntilEpochMillis = 0
    WHERE commandId = :id
      AND status = 'IN_FLIGHT'
      AND claimToken = :token
    """
)
suspend fun releaseForRetry(
    id: String,
    token: String
): Int
```

Khi gặp lỗi cần xử lý thủ công, chuyển sang `BLOCKED` và lưu một **mã nguyên nhân ổn định** nếu schema có field phù hợp. UI nên đọc trạng thái này từ Room để hiển thị “Cần đăng nhập lại” hoặc “Có xung đột ghi chú”, thay vì xóa command rồi mất dữ kiện cần giải quyết.

### Không áp dụng retry theo câu thông báo

Các chuỗi “Không thể đồng bộ”, “Chờ thử lại” phụ thuộc ngôn ngữ. **Chính sách retry dựa trên mã HTTP/kiểu lỗi và trạng thái domain**, không dựa trên `error.message` hoặc `stringResource`.

## 19. Worker ví dụ: điều phối từng lệnh, không giữ transaction khi gọi API

Để tránh biến một ví dụ dài thành một worker nửa hoàn chỉnh, ta tách **policy đồng bộ một lệnh** ra khỏi Worker. Cấu trúc:

```kotlin
sealed interface SyncStep {
    data object NoWork : SyncStep
    data object Applied : SyncStep
    data object RetryLater : SyncStep
    data object NeedsAttention : SyncStep
}

interface OutboxSyncService {
    suspend fun syncOne(): SyncStep
}
```

`OutboxSyncService.syncOne` chịu trách nhiệm:

1. Claim một command trong Room transaction (mục 15).
2. Gửi HTTP **ngoài** transaction (mục 16).
3. Theo kết quả, ACK trong transaction (mục 17), trả về PENDING hoặc BLOCKED (mục 18).
4. Giữ nguyên `commandId` cho những lần retry.
5. Không nuốt `CancellationException`; khi bị hủy giữa chừng, lease hoặc cơ chế recovery bảo đảm lệnh chưa ACK còn tồn tại.

### Worker chỉ điều phối các bước

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class OutboxSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val service: OutboxSyncService
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        // Chặn việc chạy vô hạn trong một work request.
        repeat(20) {
            when (service.syncOne()) {
                SyncStep.NoWork ->
                    return Result.success()

                SyncStep.Applied ->
                    Unit

                SyncStep.RetryLater ->
                    return Result.retry()

                SyncStep.NeedsAttention ->
                    return Result.success()
            }
        }

        // Còn lệnh thì WorkManager có thể lên lịch lượt sau
        // theo chính sách điều phối đã thiết kế.
        return Result.retry()
    }
}
```

**Cần cấu hình dependency injection/WorkerFactory.** Worker ví dụ có tham số `service` bổ sung; WorkManager không tự tạo class này bằng constructor hai tham số mặc định. Hãy dùng cơ chế WorkerFactory hoặc Hilt Worker integration tương thích dự án.

**Giới hạn của mẫu:** `NeedsAttention` kết thúc lượt công việc để tránh retry vô ích, nhưng các command của ghi chú khác có thể vẫn chờ. Sản phẩm cần một cơ chế quét/đánh thức lại khi thích hợp, và nên thiết kế dịch vụ có thể bỏ qua các command BLOCKED để tiếp tục những note độc lập. `repeat(20)` là giới hạn minh họa, không phải số bắt buộc.

### `Result.retry()` và dữ liệu bền vững

`Result.retry()` yêu cầu WorkManager lên lịch thử lại theo chính sách; nó **không tự lưu snapshot của ghi chú**. Snapshot vẫn nằm trong Room outbox.

Nếu WorkManager bị dừng, cấu hình công việc thay đổi hoặc ứng dụng cập nhật phiên bản, dữ liệu pending không nên biến mất: **outbox là nguồn dữ liệu cần đồng bộ**, còn WorkRequest là phương tiện chạy.

## 20. Điều phối WorkManager và outbox để không bỏ lệnh

Một mô hình vận hành thực tế có thể gồm:

- **Trực tiếp:** sau mỗi `saveLocally` commit, gọi `requestSync()`.
- **Đầu phiên:** khi app mở, nếu outbox có `PENDING`/lease hết hạn thì trigger Worker.
- **Reconciliation:** một worker định kỳ đã được lên lịch theo chính sách WorkManager để kiểm tra lại lệnh tồn.
- **Sau auth/conflict:** khi điều kiện chặn được sửa, chuyển command phù hợp về PENDING và trigger Worker.
- **Sau worker drain:** xử lý race với command commit đồng thời worker hoàn tất; không chỉ dựa `KEEP`.

### Tại sao scheduler đọc database?

Vì trạng thái WorkManager không biểu diễn đầy đủ **bao nhiêu command nghiệp vụ còn chờ**. Ví dụ một work request thành công có thể đã xử lý 20 lệnh, nhưng còn 30 row pending. Tầng điều phối phải biết có lệnh khác để trigger lượt tiếp theo; tránh để `Result.success()` bị hiểu là “toàn bộ outbox đã trống”.

### Đừng dùng một `WorkRequest` cho từng ký tự gõ

Nếu mỗi lần `TextField.onValueChange` đều insert note + command và enqueue, lượng lệnh có thể quá lớn. Hãy quyết định điểm **commit nghiệp vụ**: khi nhấn Lưu, khi autosave được debounce, hoặc theo chính sách phù hợp. Một giao dịch nên tương ứng với **một thay đổi được công nhận**.

Khi autosave thường xuyên, có thể cần **gộp lệnh** hoặc lưu “dirty snapshot” thay cho chuỗi mọi ký tự, nhưng phải đảm bảo không xóa những tác vụ nghiệp vụ có ngữ nghĩa riêng như chia sẻ, xóa hoặc thay đổi quyền.

## 21. Mỗi lần lưu không nhất thiết phải tạo một command riêng

Mẫu snapshot command rất rõ ràng, nhưng có nhược điểm nếu người dùng lưu nhiều lần khi ngoại tuyến.

### Ví dụ hai lần lưu

```text
10:00  Revision 1: "Mua sữa"
       Outbox C1: UPSERT rev 1

10:02  Revision 2: "Mua sữa và bánh"
       Outbox C2: UPSERT rev 2

10:05  Mạng trở lại.
```

Có ít nhất hai chính sách:

1. **Gửi tuần tự C1 rồi C2**: giữ lịch sử thay đổi cục bộ, cần thứ tự và có thể phát sinh nhiều request.
2. **Gộp snapshot** nếu server chỉ cần trạng thái cuối: giữ lệnh phù hợp với revision 2, nhưng phải cân nhắc command đã gửi dở, idempotency key, conflict và những hành động không thể gộp.

Không được xóa C1 chỉ vì “nội dung rev 2 mới hơn” nếu C1 đã được server xử lý một phần hoặc các lệnh mang ý nghĩa độc lập. **Quy tắc coalescing phải dựa trên nghiệp vụ và trạng thái giao thức**, không chỉ thứ tự timestamp.

### Thứ tự theo từng note

Ngay cả khi các command của hai ghi chú khác nhau có thể xử lý độc lập, những command của cùng `noteId` thường cần quy tắc tuần tự hoặc version check. Không coi `createdAtEpochMillis` từ đồng hồ client là khóa duy nhất cho thứ tự: hai thao tác có thể cùng mili giây, và đồng hồ có thể thay đổi. `localRevision` là một tín hiệu mạnh hơn cho thứ tự **trong cùng note**.

## 22. Xóa ghi chú: vì sao cần tombstone?

Nếu người dùng xóa ghi chú khi offline, cách làm sai thường là:

```kotlin
// Anti-pattern: xóa row và quên ý định xóa trên server.
noteDao.deleteById(noteId)
```

Nếu server vẫn giữ note, lần đồng bộ sau có thể “khôi phục” note bị xóa về thiết bị.

Một cách thiết kế:

- Note có cờ `isDeletedLocally = true` hoặc một tombstone record tương đương.
- Outbox lưu command `DELETE_NOTE` với `commandId` riêng.
- Đặt **tombstone + lệnh DELETE** trong **cùng transaction Room**.
- UI ẩn note theo chính sách, nhưng dữ liệu phục vụ đồng bộ vẫn tồn tại đến khi server xác nhận.
- Khi ACK delete và không còn lệnh phụ thuộc, repository có thể dọn tombstone theo policy.

**Không gửi lệnh xóa với snapshot UPSERT mà chưa đổi `commandType`/payload.** Các hành động khác nhau phải được mô hình hóa rõ để Worker xử lý đúng HTTP method và thứ tự.

### Nếu xóa khi còn command UPSERT chờ?

Cần quyết định:

- Gửi UPSERT trước rồi DELETE.
- Hoặc gộp/thay thế an toàn nếu server chưa nhận bất kỳ lệnh nào và quy tắc idempotency cho phép.
- Hoặc giữ tombstone cho đến khi xác nhận chuỗi lệnh theo thứ tự.

Đừng xóa outbox cũ vô điều kiện, vì command đang `IN_FLIGHT` có thể đã được server xử lý nhưng chưa ACK tại client.

## 23. Chặn ghi đè từ đồng bộ nhiều thiết bị

Giao dịch Room đảm bảo **tính nhất quán cục bộ**, nhưng không tự đảm bảo khi hai thiết bị cùng sửa note.

### Tình huống

- Điện thoại A lưu revision local 3 và chưa đồng bộ.
- Tablet B đồng bộ một thay đổi khác lên server.
- A gửi lệnh của mình sau đó.

Nếu server luôn chấp nhận ghi đè không điều kiện, nội dung từ B có thể bị mất. Giải pháp thường cần:

- Server revision hoặc ETag.
- Điều kiện cập nhật dựa trên phiên bản đã biết (`If-Match` hoặc trường tương đương).
- HTTP 409/412 khi phát hiện xung đột.
- Quy tắc merge hoặc giao diện cho người dùng lựa chọn.
- Giữ snapshot outbox và bản ghi local trong lúc giải quyết.

**`localRevision` không phải global revision.** Hai thiết bị đều có thể có localRevision 3 nhưng nội dung khác nhau; muốn nhận biết xung đột, phải dùng cơ chế phiên bản được chia sẻ hoặc điều phối ở server.

## 24. Cancellation và lỗi giao dịch

Kotlin coroutines thường dùng `suspend` để gọi Room. Nếu một coroutine bị hủy khi transaction đang chạy, phải **để cancellation truyền ra**, không âm thầm bỏ qua rồi tiếp tục báo thành công.

### Ví dụ cần tránh

```kotlin
suspend fun saveBad(input: SaveNoteInput) {
    db.withTransaction {
        try {
            notes.upsert(note)
            outbox.insert(command)
        } catch (e: Exception) {
            // SAI: nuốt lỗi và để transaction kết thúc "thành công".
        }
    }
}
```

Trong ví dụ, nếu `outbox.insert` thất bại **sau khi upsert note**, nhưng exception bị nuốt rồi block kết thúc bình thường, transaction có thể được xem là thành công theo cơ chế transaction ở tầng ứng dụng, khiến việc rollback mong đợi **không xảy ra**.

### Cách đúng

```kotlin
suspend fun saveBothCorrectly(
    db: NotesDatabase,
    note: NoteEntity,
    command: OutboxCommandEntity
) {
    db.withTransaction {
        db.noteDao().upsert(note)
        db.outboxDao().insert(command)
        // Để exception thoát khỏi transaction nếu ghi lỗi.
    }
}
```

Với lỗi nghiệp vụ dự đoán được như tiêu đề rỗng, thường nên validate trước khi mở transaction; nếu phải kiểm tra dựa vào dữ liệu bên trong DB, có thể **ném exception hoặc thiết kế kết quả transaction** sao cho không commit một nửa thay đổi.

### Đừng chạy công việc kéo dài trong transaction

Không đặt trong transaction:

- `delay` chờ mạng.
- Upload ảnh lớn qua HTTP.
- Chờ confirmation từ server.
- UI animation.
- `Thread.sleep`.
- Vòng retry với backoff.
- WorkManager enqueue như thể nó là một câu SQL cùng database.

Transaction nên chỉ bao gồm các **đọc/ghi cục bộ cần nguyên tử**, không giữ connection/lock lâu hơn cần thiết.

## 25. ViewModel và Compose hiển thị trạng thái ghi cục bộ

Repository đã cung cấp `saveLocally(input)`. ViewModel có thể dùng nó theo luồng:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose
    participant VM as ViewModel
    participant Repo as NotesRepository
    participant DB as Room
    participant Sync as Scheduler
    U->>UI: Nhấn Lưu
    UI->>VM: save(draft)
    VM->>Repo: saveLocally(draft)
    Repo->>DB: withTransaction: note + outbox
    DB-->>Repo: COMMIT
    Repo-->>VM: LocalSaveReceipt
    VM->>UI: Đã lưu trên thiết bị
    VM->>Sync: requestSync()
    Note over Sync: Có thể chạy muộn / khi có mạng
```

### UI state đề xuất

```kotlin
enum class LocalSaveState {
    IDLE,
    SAVING,
    SAVED_LOCALLY,
    FAILED
}

data class EditorUiState(
    val noteId: String,
    val title: String = "",
    val body: String = "",
    val saveState: LocalSaveState =
        LocalSaveState.IDLE,
    val syncStatus: String = "PENDING",
    val errorMessage: String? = null
)
```

`saveState` ở đây là trạng thái **thao tác bấm Lưu hiện tại**; `syncStatus` phản ánh tiến độ đồng bộ, thường nên quan sát từ Room. Không đồng nhất hai biến này.

### ViewModel minh họa

```kotlin
class NoteEditorViewModel(
    private val repository: NotesRepository,
    private val scheduler: OutboxSyncScheduler
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        EditorUiState(
            noteId = java.util.UUID
                .randomUUID()
                .toString()
        )
    )
    val uiState: StateFlow<EditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChanged(value: String) {
        _uiState.update {
            it.copy(
                title = value,
                saveState = LocalSaveState.IDLE
            )
        }
    }

    fun onBodyChanged(value: String) {
        _uiState.update {
            it.copy(
                body = value,
                saveState = LocalSaveState.IDLE
            )
        }
    }

    fun save() {
        val current = _uiState.value
        if (current.saveState == LocalSaveState.SAVING) return
        if (current.title.isBlank()) return

        _uiState.update {
            it.copy(
                saveState = LocalSaveState.SAVING,
                errorMessage = null
            )
        }

        viewModelScope.launch {
            try {
                repository.saveLocally(
                    SaveNoteInput(
                        noteId = current.noteId,
                        title = current.title,
                        body = current.body
                    )
                )

                _uiState.update {
                    it.copy(
                        saveState = LocalSaveState.SAVED_LOCALLY
                    )
                }

                // Lịch chạy không thuộc Room transaction.
                try {
                    scheduler.requestSync()
                } catch (error: Exception) {
                    // Log an toàn; outbox còn trong Room.
                    // Nếu coroutine bị hủy, cần rethrow
                    // CancellationException ở code sản phẩm.
                    if (error is CancellationException) throw error
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        saveState = LocalSaveState.FAILED,
                        errorMessage = "Không lưu được ghi chú"
                    )
                }
            }
        }
    }
}
```

Ví dụ yêu cầu import `ViewModel`, `viewModelScope`, `MutableStateFlow`, `StateFlow`, `asStateFlow`, `update`, `launch`, `CancellationException`. Khi dùng constructor nhận dependency, cần một `ViewModelProvider.Factory` hoặc dependency injection để tạo ViewModel.

**Giới hạn của mẫu:** `onTitleChanged`/`onBodyChanged` ở trên cho phép nhập trong lúc `SAVING`; với giao diện thực, cần **khóa input trong lúc saving** hoặc quản lý phiên bản draft để không báo “đã lưu” cho văn bản mới chưa đi vào transaction. Nếu chọn khóa form, guard cả callback ở ViewModel. Với autosave liên tục, dùng mô hình version/snapshot phù hợp hơn. Ví dụ này tập trung vào điểm **lưu Room trước, lên lịch WorkManager sau**.

### Compose đọc trạng thái

```kotlin
@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = state.title,
            onValueChange = viewModel::onTitleChanged,
            label = { Text("Tiêu đề") }
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = viewModel::onBodyChanged,
            label = { Text("Nội dung") }
        )

        Button(
            onClick = viewModel::save,
            enabled = state.saveState != LocalSaveState.SAVING
        ) {
            Text("Lưu ghi chú")
        }

        when (state.saveState) {
            LocalSaveState.SAVING ->
                Text("Đang lưu trên thiết bị...")

            LocalSaveState.SAVED_LOCALLY ->
                Text("Đã lưu trên thiết bị. Chờ đồng bộ.")

            LocalSaveState.FAILED ->
                Text("Lưu thất bại. Hãy thử lại.")

            LocalSaveState.IDLE -> Unit
        }
    }
}
```

Các import Compose Material 3 và layout cần được cung cấp trong module app. Chuỗi hiển thị chỉ là ví dụ; khi phát hành nên dùng `strings.xml` để hỗ trợ đa ngôn ngữ. Việc UI thông báo “chờ đồng bộ” là dựa trên **commit outbox**; việc hiển thị đã đồng bộ cần quan sát ACK thực sự từ Room.

## 26. Kiểm thử transaction rollback: bài test quan trọng nhất

Một transaction tốt cần được chứng minh khi **ghi command thất bại**, note **không bị cập nhật một nửa**.

### Chiến lược tạo lỗi có thể tái hiện

Vì `commandId` là khóa chính và `@Insert(onConflict = ABORT)`, có thể kiểm tra rollback bằng cách:

1. Lưu note với commandId cố định `"cmd-1"` → thành công.
2. Thử lưu note cùng ID nhưng tiêu đề mới, generator vẫn trả `"cmd-1"`.
3. Insert outbox vi phạm khóa duy nhất → exception.
4. Đọc lại note: tiêu đề và revision phải giữ nguyên như lần lưu đầu.
5. Kiểm tra outbox vẫn chỉ có một command `"cmd-1"`.

Trong `NotesRepository` ở mục 9, `newCommandId` là tham số injectable, rất phù hợp để tạo lỗi có kiểm soát trong test.

### Instrumentation test dùng Room in-memory

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OutboxTransactionTest {

    private val context =
        ApplicationProvider.getApplicationContext<Context>()

    private val db = Room.inMemoryDatabaseBuilder(
        context,
        NotesDatabase::class.java
    ).build()

    @After
    fun closeDb() {
        db.close()
    }

    @Test
    fun noteWriteRollsBackWhenOutboxInsertFails() = runTest {
        val repository = NotesRepository(
            db = db,
            nowMillis = { 1_000L },
            newCommandId = { "cmd-1" }
        )

        repository.saveLocally(
            SaveNoteInput(
                noteId = "note-A",
                title = "Mua sữa",
                body = "Hai hộp"
            )
        )

        val before = db.noteDao().findById("note-A")
        assertNotNull(before)
        assertEquals(1L, before!!.localRevision)
        assertEquals(1, db.outboxDao().countAll())

        var failed = false
        try {
            repository.saveLocally(
                SaveNoteInput(
                    noteId = "note-A",
                    title = "Mua sữa và bánh",
                    body = "Ba hộp"
                )
            )
        } catch (error: Exception) {
            // Trùng PK của command -> abort transaction.
            failed = true
        }

        assertEquals(true, failed)

        val after = db.noteDao().findById("note-A")
        assertEquals("Mua sữa", after?.title)
        assertEquals("Hai hộp", after?.body)
        assertEquals(1L, after?.localRevision)
        assertEquals(1, db.outboxDao().countAll())
    }
}
```

Đây là mẫu **instrumentation test** vì sử dụng Room Android runtime và `ApplicationProvider`; cần các test dependencies tương ứng. Code không chạy test trong phạm vi soạn bài. Ở dự án thật nên kiểm tra exception phù hợp với phiên bản Room/SQLite thay vì catch `Exception` quá rộng; mục đích ở đây là chứng minh **rollback bất biến note/outbox** khi cố tình gây lỗi khóa.

### Vì sao phải test bằng DB thật?

Mock DAO có thể xác nhận “hàm insert được gọi”, nhưng không thể chứng minh SQLite thực hiện **rollback** khi một lệnh ở giữa transaction thất bại. Test Room in-memory hoặc DB thử nghiệm thật giúp xác minh cơ chế giao dịch.

**Đừng bật `allowMainThreadQueries()`** chỉ để test suspend DAO; điều đó không phản ánh cách ứng dụng phát hành nên truy cập database. Dùng coroutine test/instrumentation phù hợp.

## 27. Kiểm thử commit: cả hai row phải cùng tồn tại

Một test happy path:

```kotlin
@Test
fun saveCreatesNoteAndPendingCommand() = runTest {
    val repository = NotesRepository(
        db = db,
        nowMillis = { 2_000L },
        newCommandId = { "cmd-2" }
    )

    val receipt = repository.saveLocally(
        SaveNoteInput(
            noteId = "note-B",
            title = "Họp nhóm",
            body = "14:00 thứ Sáu"
        )
    )

    val note = db.noteDao().findById("note-B")
    val command = db.outboxDao().findById("cmd-2")

    assertEquals("note-B", receipt.noteId)
    assertEquals(1L, receipt.localRevision)

    assertEquals("Họp nhóm", note?.title)
    assertEquals("PENDING", note?.syncStatus)
    assertEquals(1L, note?.localRevision)

    assertEquals("note-B", command?.noteId)
    assertEquals(1L, command?.localRevision)
    assertEquals("Họp nhóm", command?.titleSnapshot)
    assertEquals("PENDING", command?.status)
}
```

Đặt test này trong cùng class `OutboxTransactionTest` (hoặc một fixture tương đương) đã khởi tạo `db` và import các hàm assert.

**Điều được kiểm tra:** một lần lưu tạo note với revision 1 và command mang đúng snapshot. **Điều chưa được kiểm tra:** WorkManager được enqueue hay server có nhận request. Đó là các test khác ở tầng scheduler/worker/network.

## 28. Test revision cũ được ACK sau revision mới

Cần test để tránh báo SYNCED sai:

```kotlin
@Test
fun oldAckDoesNotMarkNewRevisionSynced() = runTest {
    val idSequence = ArrayDeque(
        listOf("cmd-rev1", "cmd-rev2")
    )

    val repository = NotesRepository(
        db = db,
        newCommandId = { idSequence.removeFirst() }
    )

    repository.saveLocally(
        SaveNoteInput("note-C", "Bản 1", "Nội dung 1")
    )
    repository.saveLocally(
        SaveNoteInput("note-C", "Bản 2", "Nội dung 2")
    )

    val updated = db.noteDao().markSyncedIfCurrent(
        id = "note-C",
        revision = 1L
    )

    assertEquals(0, updated)

    val current = db.noteDao().findById("note-C")
    assertEquals(2L, current?.localRevision)
    assertEquals("PENDING", current?.syncStatus)
}
```

Test dùng `ArrayDeque` phù hợp với Kotlin/JVM theo cấu hình dự án. Ở code thực, **ACK cũ và xóa command cũ** phải được ghép trong transaction như mục 17; test trên minh họa chính xác điều kiện `localRevision` của câu SQL.

### Các ca khác nên kiểm tra

| Ca | Điều cần xác nhận |
| --- | --- |
| Tạo note mới | Note revision 1 + command revision 1 cùng commit |
| Sửa note đã có | Revision tăng, command snapshot đúng |
| Insert outbox lỗi | Note rollback |
| App bị kill sau commit trước enqueue | Outbox còn, recovery thấy pending |
| Save thành công offline | UI hiện bản Room, trạng thái PENDING |
| Gửi request timeout | Không xóa command; retry dùng cùng ID |
| Server ACK rev 1 nhưng note đã rev 2 | Note vẫn PENDING |
| Server ACK rev 2 | Note có thể được SYNCED nếu không còn thay đổi mới |
| Hai worker chạy đồng thời | Claim/lease không cho cả hai cùng nắm cùng claim hợp lệ |
| Worker chết khi IN_FLIGHT | Lease hết hạn → có thể claim lại |
| HTTP 409 | Không xóa snapshot; chuyển sang NEEDS_ATTENTION |
| Xóa note offline | Tombstone + DELETE command cùng commit |
| Room migration | Dữ liệu note/outbox và chỉ mục không bị mất |
| Đổi cấu hình màn hình | ViewModel/Room giữ trạng thái, không enqueue vô hạn |

## 29. Migration và vận hành lâu dài

Khi thêm outbox vào ứng dụng đã phát hành, bạn không thể chỉ tăng version trong `@Database` rồi bỏ qua dữ liệu cũ.

Ví dụ chuyển từ database chỉ có `notes` sang database có `outbox_commands`:

- Cần tăng database version.
- Viết **Room Migration** tạo bảng outbox với cấu trúc/index phù hợp.
- Quyết định trạng thái sync ban đầu của những note có sẵn.
- Nếu dữ liệu cũ có thay đổi chưa đồng bộ, cần chiến lược tạo command ban đầu hoặc reconcile; không tự coi tất cả đã SYNCED.
- Test migration từ schema phát hành trước sang schema mới.
- Không dùng `fallbackToDestructiveMigration()` cho ứng dụng chứa ghi chú người dùng nếu điều đó có thể xóa dữ liệu thật.

### Dữ liệu outbox cũng cần bảo vệ

Outbox snapshot có thể chứa **nội dung ghi chú cá nhân**, vì vậy cần cùng chính sách bảo mật như bảng notes:

- Không log `titleSnapshot`/`bodySnapshot` nguyên văn.
- Cân nhắc mã hóa dữ liệu lưu trữ khi yêu cầu bảo mật sản phẩm.
- Kiểm tra chính sách sao lưu và phục hồi database.
- Dọn command đã ACK đúng chính sách, tránh tăng dung lượng vô hạn.
- Giới hạn quy mô snapshot/ảnh đính kèm; attachments lớn cần chiến lược riêng.
- Bảo đảm lệnh từ một tài khoản người dùng **không bị gửi sang tài khoản khác** khi app logout/login đổi account; có thể phải thêm `accountId` vào command và xử lý chuyển phiên.

### Nếu người dùng đăng xuất khi còn outbox?

Không nên tự đồng bộ command của tài khoản A bằng token của tài khoản B. Outbox cần gắn với định danh tài khoản hoặc vùng dữ liệu tương ứng, có chính sách tạm dừng/đăng nhập lại/xóa dữ liệu theo lựa chọn và quyền riêng tư.

## 30. Hiệu năng và transaction ngắn

Transaction nên làm đúng phần việc cục bộ cần nguyên tử:

- Đọc note hiện tại.
- Tính revision tiếp theo.
- Upsert note.
- Insert outbox.
- Trả receipt.

Không nên trong transaction:

- Chuyển đổi ảnh lớn hoặc xử lý bitmap.
- Upload network.
- Giải mã JSON khổng lồ nếu có thể chuẩn bị an toàn trước.
- Chờ người dùng xác nhận.
- Chạy backoff/retry.
- Tạo hàng nghìn command không kiểm soát.
- Giữ lock vì công việc của UI.

### Cần đo gì?

Trong quá trình tối ưu, đo:

1. Thời gian `saveLocally` commit trong Room.
2. Số lượng outbox pending theo thời gian.
3. Số command phải retry và thời gian chờ trung bình.
4. Dung lượng outbox khi offline lâu.
5. Thời gian từ commit cục bộ đến ACK server.
6. Số lần tạo WorkRequest và số lần Worker thực sự chạy.
7. Số request trùng command ID được server phát hiện.
8. Tỷ lệ lỗi 401/409/422 cần can thiệp.
9. Độ trễ UI và số frame chậm khi người dùng nhấn Lưu.

**Không chỉ đếm số lần nhấn Lưu** rồi suy ra hiệu quả. Offline-first cần đo cả độ bền dữ liệu, số lệnh tồn và khả năng phục hồi sau crash.

## 31. Những sai lầm thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Note mới đã lưu nhưng không bao giờ đồng bộ | Note và command ghi ở hai transaction riêng | Ghi cả hai trong `withTransaction` |
| Có command nhưng note tương ứng chưa được lưu | Tạo command trước và không atomically commit note | Cùng transaction, cùng snapshot/revision |
| Outbox insert lỗi nhưng note vẫn đổi | Nuốt exception bên trong transaction hoặc không có transaction | Để lỗi làm rollback |
| Enqueue thành công được coi là sync thành công | Nhầm WorkRequest với server ACK | UI phân biệt saved locally và synced |
| Bị crash sau commit trước enqueue thì command “biến mất” khỏi lịch | Chỉ dựa vào enqueue thời điểm save | Quét pending ở startup/reconciliation |
| Dùng `KEEP` mà một lệnh mới bị chờ mãi | Race với worker đang kết thúc | Thiết kế recovery và scheduler xử lý race |
| Worker gửi trùng một command | Hai worker đọc cùng row hoặc retry sau timeout | Claim/lease + idempotency server |
| ACK rev cũ làm note rev mới thành SYNCED | UPDATE status không kiểm tra revision | `WHERE localRevision = :revision` |
| Worker retry 401/409/422 liên tục | Coi mọi lỗi là transient | Phân loại auth/conflict/validation |
| Worker bị kill giữa HTTP và ACK | Outbox còn IN_FLIGHT | Lease expiry + retry cùng command ID |
| Giao diện xóa note offline rồi note xuất hiện lại | Thiếu tombstone và DELETE command | Transaction tombstone + outbox |
| Gửi lệnh revision 2 trước rev 1 không kiểm soát | Outbox không có quy tắc thứ tự | Claim có điều kiện hoặc version/conflict |
| Command bị ghi đè khi trùng PK | Dùng `OnConflictStrategy.REPLACE` bừa bãi | `ABORT` và kiểm thử rollback |
| ViewModel giữ command trong biến RAM | Process death làm mất ý định sync | Ghi outbox Room |
| Sửa dữ liệu ở WorkManager trực tiếp không có transaction | Note/outbox status lệch khi ACK | ACK và cập nhật note cùng Room transaction |
| Chọn `fallbackToDestructiveMigration` | Có thể xóa ghi chú khi cập nhật app | Migration có test |
| WorkManager chờ mạng nhưng mạng API vẫn lỗi | Network constraint không đảm bảo reachable | Retry theo lỗi HTTP/transport thật |
| Log nguyên outbox snapshot | Lộ nội dung người dùng | Redaction và chính sách bảo mật |

## 32. Bài thực hành

### Bài 1 — Tìm khoảng hở trong luồng lưu

Một repository làm:

```kotlin
suspend fun save(input: SaveNoteInput) {
    noteDao.upsert(toEntity(input))
    outboxDao.insert(toCommand(input))
}
```

Giả sử hai DAO dùng cùng database nhưng không có `withTransaction`. Nêu hai thời điểm crash có thể làm state không nhất quán. Viết lại bằng một transaction Room.

### Bài 2 — Phân biệt commit và enqueue

Sau khi ghi note + outbox thành công, ứng dụng bị kill trước khi gọi WorkManager. Người dùng mở lại app sau ba giờ.

Hãy mô tả dữ liệu Room lúc mở lại và cơ chế recovery cần làm để lệnh được gửi. Vì sao việc gọi `enqueueUniqueWork(... KEEP ...)` **không phải bảo đảm đầy đủ** trong mọi race?

### Bài 3 — Kiểm tra rollback bằng khóa trùng

Cho repository dùng `@Insert(onConflict = ABORT)` với `commandId` là khóa chính. Bạn đã lưu một lệnh `cmd-1`.

Hãy thiết kế một lần lưu note mới có command ID cũng là `cmd-1`; dự đoán kết quả của transaction. Những trường nào của note phải giữ giá trị trước đó?

### Bài 4 — Revision cũ được server xác nhận

Room có note `note-42` ở revision 2, status `PENDING`. Server vừa ACK lệnh revision 1. Viết điều kiện SQL để **không** đổi note revision 2 thành `SYNCED`, đồng thời giải thích vì sao ACK vẫn cần dọn/đánh dấu command revision 1.

### Bài 5 — Claim/lease và retry

Hai Worker A/B cùng muốn xử lý command `cmd-9`. A claim trước nhưng bị kill sau khi server nhận request mà trước khi Room được ACK.

Hãy mô tả `status`, `claimToken`, `leaseUntilEpochMillis` và cách B có thể thử lại mà không làm mất command. Vì sao server vẫn cần idempotency?

### Bài 6 — Hai lần lưu ngoại tuyến

Người dùng lưu “Mua sữa” ở revision 1, rồi “Mua sữa và bánh” ở revision 2. Trong outbox có C1 và C2.

Hãy so sánh việc **gửi tuần tự** với **gộp lệnh**. Những điều kiện nào cần được kiểm tra trước khi bỏ C1? Vì sao không dùng `createdAtEpochMillis` như thứ tự tuyệt đối trong mọi tình huống?

### Bài 7 — Xóa offline

Ứng dụng xóa ghi chú khỏi bảng notes ngay khi không có mạng nhưng không tạo DELETE command. Khi kết nối trở lại, server vẫn gửi note cũ và ứng dụng lại hiển thị nó.

Đề xuất thiết kế tombstone + outbox trong một transaction, và cách dọn dữ liệu sau khi server xác nhận.

### Bài 8 — Kịch bản nhiều thiết bị

Hai thiết bị cùng sửa note. Thiết bị A có `localRevision=3`, thiết bị B cũng có `localRevision=3` nhưng nội dung khác nhau.

Hãy giải thích vì sao revision local không đủ giải quyết conflict, và nêu một cơ chế server revision/ETag có thể hỗ trợ phát hiện cập nhật cạnh tranh.

### Bài 9 — Bản nháp dài và autosave

Ứng dụng autosave mỗi ký tự vào Room và tạo một outbox row chứa toàn bộ body của ghi chú. Sau một giờ không có mạng, bảng outbox rất lớn.

Đề xuất thay đổi điểm commit, debounce hoặc chính sách coalescing mà vẫn giữ nguyên tắc **mỗi commit nghiệp vụ phải có ý định đồng bộ bền vững**. Nêu trường hợp nào không được gộp tùy tiện.

### Bài 10 — Thiết kế bộ kiểm thử

Hãy lập bảng test với tối thiểu sáu tình huống, bao gồm:

- Commit note + command thành công.
- Outbox insert thất bại và transaction rollback.
- Crash sau commit trước enqueue.
- Timeout sau khi server đã apply.
- ACK revision cũ khi note đã có revision mới.
- HTTP 409 cần xử lý thủ công.

Với mỗi test, nêu **trạng thái Room trước/sau**, **số lệnh còn chờ**, **hành vi Worker** và **điều người dùng nhìn thấy**.

### Tự đối chiếu

**Bài 1:** Hai câu ghi riêng có thể chỉ commit note hoặc chỉ commit command khi lỗi/race. Dùng `db.withTransaction { noteDao.upsert(note); outboxDao.insert(command) }`; nếu insert lỗi và exception thoát khỏi block, cả hai rollback.

**Bài 2:** Note và outbox đã commit nên vẫn có `PENDING`. Khi mở app, scheduler/recovery quét lệnh và enqueue lại. `KEEP` có thể gặp race khi worker hiện hành sắp kết thúc và lệnh mới vừa commit; cần quét/reconciliation độc lập.

**Bài 3:** Insert trùng PK với `ABORT` ném lỗi; toàn transaction rollback, note giữ title/body/revision/syncStatus của lần commit trước, outbox vẫn có command cũ.

**Bài 4:** `UPDATE notes SET syncStatus='SYNCED' WHERE id=:noteId AND localRevision=:ackRevision`. Với revision 2 và ACK revision 1, số hàng cập nhật bằng 0. Dọn command 1 trong một transaction xử lý ACK nhất quán; revision 2 vẫn PENDING.

**Bài 5:** A claim row với token A và lease. Khi chết, row vẫn tồn tại `IN_FLIGHT`; sau khi lease hết hạn B claim với token B. Retry dùng **cùng commandId**. Server có thể đã apply lần của A nên cần idempotency để không tạo thao tác trùng.

**Bài 6:** Gửi C1→C2 giữ thứ tự rõ, tốn request. Gộp có thể phù hợp nếu chỉ cần trạng thái cuối và chứng minh command cũ chưa có tác dụng không thể đảo; không gộp tùy tiện lệnh xóa/chia sẻ/quyền. Revision theo note đáng tin hơn timestamp máy cho thứ tự cục bộ.

**Bài 7:** Trong cùng transaction, đánh dấu tombstone hoặc trạng thái deleted cùng DELETE outbox command. UI ẩn note nhưng giữ dấu vết chờ. Sau ACK, repository có thể dọn tombstone theo chính sách; tránh “phục sinh” note từ server.

**Bài 8:** Local revision chỉ đánh số trong từng thiết bị; cần server revision, ETag/If-Match hoặc hợp đồng conflict detection. Khi server trả 409/412, giữ snapshot và để người dùng/logic nghiệp vụ xử lý, không retry ghi đè mù.

**Bài 9:** Chọn điểm commit có nghĩa (nhấn Lưu, autosave đã debounce), dùng snapshot/tombstone/coalescing được định nghĩa an toàn để giảm số lệnh và dung lượng. Không làm mất command đã gửi dở hoặc có hiệu ứng nghiệp vụ khác như DELETE.

**Bài 10:** Kiểm tra bằng Room in-memory hoặc DB test thật cho atomicity, fake scheduler cho crash window, fake/mock HTTP server cho timeout/ACK, test version guard và conflict. UI phải phân biệt “Đã lưu cục bộ”, “Chờ đồng bộ” và “Cần xử lý”.

## 33. Ghi nhớ

**Một giao dịch Room phải lưu cùng lúc dữ liệu ghi chú và ý định đồng bộ.** Dùng `db.withTransaction { noteDao.upsert(...); outboxDao.insert(...) }` để bảo đảm **commit cả hai hoặc rollback cả hai**. Mỗi lệnh chờ có `commandId` ổn định, snapshot/revision rõ ràng và trạng thái có thể phục hồi.

**WorkManager không nằm trong transaction Room của ứng dụng.** Hãy enqueue sau commit, đồng thời thiết kế **recovery/quét outbox** để vượt qua khoảng hở crash hoặc race khi lịch chạy bị bỏ qua. Worker gửi HTTP ngoài transaction; sau ACK mở transaction khác để dọn command và chỉ đánh dấu note `SYNCED` khi revision phù hợp. Retry cần **idempotency phía server**, claim/lease và xử lý HTTP theo nghiệp vụ; transaction cục bộ **không bảo đảm exactly-once delivery**.

Trong ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, tách rõ ba lời hứa với người dùng: **đã ghi cục bộ**, **đang chờ đồng bộ** và **server đã xác nhận**. Khi ba trạng thái đó được thể hiện đúng, người dùng có thể tiếp tục tạo và sửa ghi chú khi mất mạng mà hệ thống vẫn giữ được các thay đổi cần gửi về sau.
